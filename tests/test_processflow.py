import threading, time
import pytest
from simulation.engine import ProcessFlowEngine, validate_config
from app import create_app
from assistant.flowmind import FlowMindError, FlowMind, execute_action

class MockAI:
    def __init__(self,result=None,error=None): self.result=result or {"text":"Semaphores coordinate access.","actions":[]}; self.error=error; self.last=None
    def respond(self,message,history,snapshot,language="en"):
        self.last=(message,history,snapshot,language)
        if self.error: raise self.error
        return self.result

@pytest.fixture
def engine():
    e=ProcessFlowEngine({"producers":2,"consumers":2,"capacity":3,"producer_delay":.2,"consumer_delay":.2})
    yield e; e.close()

def test_step_producer_inserts_and_accounts(engine):
    assert engine.step() is True
    s=engine.snapshot(); assert s['items']==1 and s['produced']==1 and s['full']==1 and s['empty']==2
    assert s['invariant'] and s['buffer'][0]['label']=='Item 1'

def test_step_consumer_removes(engine):
    for _ in range(engine.config['capacity'] + 1): engine.step()
    s=engine.snapshot()
    assert s['consumed']==1 and s['items']==engine.config['capacity']-1 and s['invariant']

def test_empty_consumer_is_not_executed(engine):
    for _ in range(engine.config['capacity'] + 1): assert engine.step() is True
    for _ in range(engine.config['capacity'] - 1): assert engine.step() is True
    s=engine.snapshot(); assert s['consumed']==engine.config['capacity'] and s['items']==0

def test_parallel_producers_and_consumers_preserve_bounds(engine):
    engine.start(); time.sleep(1.5); s=engine.snapshot(); engine.pause()
    assert 0 <= s['items'] <= s['capacity']
    assert s['empty']+s['full']==s['capacity'] and s['invariant']
    assert s['produced']-s['consumed']==s['items']

def test_full_buffer_does_not_overflow(engine):
    for _ in range(engine.config['capacity']): engine.step()
    s=engine.snapshot(); assert s['items']==s['capacity']; assert s['empty']==0

def test_pause_resume_and_reset(engine):
    engine.start(); time.sleep(.35); engine.pause(); time.sleep(.15)
    assert engine.snapshot()['status']=='paused'
    engine.resume(); assert engine.snapshot()['status']=='running'
    engine.reset(); s=engine.snapshot(); assert s['items']==0 and s['produced']==0 and s['status']=='stopped'

def test_step_is_rejected_while_running(engine):
    engine.start()
    with pytest.raises(ValueError): engine.step()

def test_config_validation_and_safe_reconfiguration(engine):
    with pytest.raises(ValueError): validate_config({"capacity":1})
    with pytest.raises(ValueError): validate_config({"producers":99})
    engine.start()
    with pytest.raises(ValueError,match="Pause or reset"):
        engine.configure({"producers":3,"consumers":1,"capacity":4,"producer_delay":.3,"consumer_delay":.4})
    engine.pause(); engine.configure({"producers":3,"consumers":1,"capacity":4,"producer_delay":.3,"consumer_delay":.4})
    s=engine.snapshot(); assert s['status']=='stopped' and s['items']==len(s['buffer']) and s['items']<=s['capacity'] and len(s['states']['producers'])==3 and s['capacity']==4

def test_api_snapshot_controls_and_invalid_input():
    c=create_app({"TESTING":True,"FLOWMIND":MockAI()}).test_client()
    assert c.get('/api/snapshot').status_code==200
    assert c.post('/api/start').json['status']=='running'
    assert c.post('/api/pause').json['status']=='paused'
    assert c.post('/api/resume').json['status']=='running'
    assert c.post('/api/reset').json['status']=='stopped'
    assert c.post('/api/step').json['ok']
    assert c.post('/api/config',json={"capacity":0}).status_code==400
    assert c.post('/api/chat',json={}).status_code==400
    assert c.post('/api/chat',json={"message":"Hi"}).status_code==200

def test_flowmind_action_executes_and_invalid_is_denied():
    ai=MockAI({"text":"Starting now.","actions":[{"action":"start","setting":"producers","value":0}]})
    c=create_app({"TESTING":True,"FLOWMIND":ai}).test_client()
    d=c.post('/api/chat',json={"message":"Start the simulation","history":[{"role":"user","content":"hello"}]}).json
    assert d['actions'][0]['ok'] and d['snapshot']['status']=='running'
    assert ai.last[1][0]['content']=='hello'
    assert ai.last[2]['status']=='stopped'
    ai.result={"text":"The buffer currently contains the confirmed snapshot value.","actions":[]}
    denied=c.post('/api/chat',json={"message":"unsupported"})
    assert denied.json['reply']=='The buffer currently contains the confirmed snapshot value.'

def test_flowmind_provider_error_is_clear_and_safe():
    c=create_app({"TESTING":True,"FLOWMIND":MockAI(error=FlowMindError('provider timeout'))}).test_client()
    r=c.post('/api/chat',json={"message":"Explain mutex"})
    assert r.status_code==503 and 'timed out' in r.json['error']
    assert c.get('/api/snapshot').status_code==200

def test_config_endpoint_and_reset_endpoint():
    c=create_app({"TESTING":True,"FLOWMIND":MockAI()}).test_client()
    r=c.post('/api/config',json={"producers":1,"consumers":1,"capacity":2,"producer_delay":.3,"consumer_delay":.3})
    assert r.status_code==200 and r.json['capacity']==2
    assert c.post('/api/reset').json['items']==0

def test_missing_groq_key_is_reported_without_crashing(monkeypatch):
    monkeypatch.delenv('GROQ_API_KEY',raising=False)
    ai=FlowMind(client=None)
    with pytest.raises(FlowMindError,match='GROQ_API_KEY'):
        ai.respond('Explain mutex',[],{'items':0})

def test_flowmind_client_uses_fixed_model_history_context_and_tool_schema(monkeypatch):
    from types import SimpleNamespace
    calls=[]
    class FakeCompletions:
        def create(self,**kwargs):
            calls.append(kwargs)
            tool=SimpleNamespace(function=SimpleNamespace(name='simulation_action',arguments='{"action":"pause","setting":"producers","value":0}'))
            message=SimpleNamespace(content='I can pause it.',tool_calls=[tool])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])
    client=SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    monkeypatch.setenv('GROQ_API_KEY','test-key-not-a-real-credential')
    ai=FlowMind(client=client)
    result=ai.respond('Pause now', [{'role':'user','content':str(i)} for i in range(20)], {'items':2})
    assert result['actions'][0]['action']=='pause'
    assert calls[0]['model']=='openai/gpt-oss-120b'
    assert len(calls[0]['messages'])==14
    assert '"items": 2' in calls[0]['messages'][0]['content']
    assert calls[0]['tools'][0]['function']['name']=='simulation_action'

def test_malformed_tool_payload_is_ignored():
    from types import SimpleNamespace
    tool=SimpleNamespace(function=SimpleNamespace(name='simulation_action',arguments='not-json'))
    message=SimpleNamespace(content='No action was proposed.',tool_calls=[tool])
    fake=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw:SimpleNamespace(choices=[SimpleNamespace(message=message)]))))
    ai=FlowMind(client=fake)
    assert ai.respond('Do something',[],{})['actions']==[]

def test_invalid_flowmind_action_cannot_change_engine(engine):
    before=engine.snapshot()
    for action in ({'action':'shell','value':'rm -rf /'}, {'action':'configure','setting':'capacity','value':99}):
        assert execute_action(engine,action)['ok'] is False
    after=engine.snapshot()
    assert after['config']==before['config'] and after['items']==before['items']

@pytest.mark.parametrize(('status','expected'),[(429,'rate limit'),(401,'rejected the configured credential')])
def test_groq_provider_status_errors_are_understandable(status,expected):
    class ProviderError(Exception):
        status_code=status
    class Completion:
        def create(self,**kwargs): raise ProviderError('provider response')
    fake=type('Client',(),{'chat':type('Chat',(),{'completions':Completion()})()})()
    ai=FlowMind(client=fake)
    with pytest.raises(FlowMindError,match=expected): ai.respond('Hello',[],{})

def test_groq_timeout_is_reported_without_leaking_provider_error():
    class Completion:
        def create(self,**kwargs): raise TimeoutError('request timeout')
    fake=type('Client',(),{'chat':type('Chat',(),{'completions':Completion()})()})()
    ai=FlowMind(client=fake)
    with pytest.raises(FlowMindError,match='timed out'): ai.respond('Hello',[],{})

@pytest.mark.parametrize(('code','label'), [('en','English'),('fr','French'),('ar','Arabic'),('ku','Kurdish (Sorani')])
def test_chat_language_is_inferred_from_current_message_and_context(code,label):
    from types import SimpleNamespace
    calls=[]
    class Completion:
        def create(self,**kwargs):
            calls.append(kwargs)
            message=SimpleNamespace(content='Selected-language response.',tool_calls=[])
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])
    fake=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=Completion().create)))
    ai=FlowMind(client=fake)
    history=[{'role':'user','content':'Bonjour'}, {'role':'assistant','content':'مرحبًا'}, {'role':'user','content':'سڵاو'}]
    for turn in range(3):
        ai.respond(f'turn {turn}',history,{'items':turn})
    assert len(calls)==3
    for call in calls:
        system=call['messages'][0]['content']
        assert 'same language as the user' in system
        assert 'current message' in system
        assert 'Do not use a hardcoded language list' in system
        assert f'"items": {calls.index(call)}' in system

def test_chat_route_forwards_message_and_context_without_manual_language():
    ai=MockAI({'text':'The model may match old history.','actions':[]})
    c=create_app({'TESTING':True,'FLOWMIND':ai}).test_client()
    r=c.post('/api/chat',json={'message':'Explain this','history':[{'role':'assistant','content':'earlier answer'}],'language':'fr'})
    assert r.status_code==200 and 'language' not in r.json
    assert ai.last[1][0]['content']=='earlier answer'
    c.post('/api/chat',json={'message':'Malformed context','history':{'not':'a list'},'language':'ar'})
    assert ai.last[1]==[]

def test_provider_errors_are_json_and_safe():
    ai=MockAI(error=FlowMindError('GROQ_API_KEY is not configured',code='missing_key'))
    c=create_app({'TESTING':True,'FLOWMIND':ai}).test_client()
    response=c.post('/api/chat',json={'message':'Explain the buffer'})
    assert response.status_code==503 and 'GROQ_API_KEY' in response.json['error']

def test_active_configuration_is_refused_without_changing_live_engine(engine):
    engine.start()
    before=engine.snapshot()['config'].copy()
    outcome=execute_action(engine,{'action':'configure','setting':'capacity','value':8})
    after=engine.snapshot()
    assert outcome['ok'] is False and 'Stop or reset' in outcome['message']
    assert after['status']=='running' and after['config']==before
    engine.pause()

def test_action_confirmation_uses_backend_result():
    ai=MockAI({'text':'The action is already complete.','actions':[{'action':'start','setting':'producers','value':0}]})
    c=create_app({'TESTING':True,'FLOWMIND':ai}).test_client()
    response=c.post('/api/chat',json={'message':'Start'}).json
    assert response['actions'][0]['ok'] is True
    assert response['reply']=='The action is already complete.'
    assert response['actions'][0]['message']=='Simulation started.'
    c.post('/api/reset')

def test_dashboard_has_no_manual_language_picker_and_chat_controls():
    html=create_app({'TESTING':True,'FLOWMIND':MockAI()}).test_client().get('/').get_data(as_text=True)
    assert 'id="languageSelect"' not in html and 'id="chatClose"' in html
    from pathlib import Path
    script=Path('static/app.js').read_text()
    assert 'languageSelect' not in script
    assert "body:JSON.stringify({message:text,history})" in script
