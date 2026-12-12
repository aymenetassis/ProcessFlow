from pathlib import Path
from flask import Flask, jsonify, render_template, request
from dotenv import load_dotenv
from simulation.engine import ProcessFlowEngine, validate_config
from assistant.flowmind import FlowMind, FlowMindError, execute_action, localized

ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT/".env")

def create_app(test_config=None):
    app=Flask(__name__)
    app.config.update(TESTING=False)
    if test_config: app.config.update(test_config)
    engine=ProcessFlowEngine()
    ai=app.config.get("FLOWMIND") or FlowMind()
    app.extensions["engine"]=engine; app.extensions["flowmind"]=ai
    @app.get("/")
    def index(): return render_template("index.html")
    @app.get("/api/snapshot")
    def snapshot(): return jsonify(engine.snapshot())
    @app.post("/api/start")
    def start(): engine.start(); return jsonify(engine.snapshot())
    @app.post("/api/pause")
    def pause(): engine.pause(); return jsonify(engine.snapshot())
    @app.post("/api/resume")
    def resume(): engine.resume(); return jsonify(engine.snapshot())
    @app.post("/api/reset")
    def reset(): engine.reset(); return jsonify(engine.snapshot())
    @app.post("/api/step")
    def step():
        try:
            done=engine.step()
            return jsonify({"ok":bool(done),"snapshot":engine.snapshot()}),200
        except ValueError as e: return jsonify({"error":str(e)}),409
    @app.post("/api/config")
    def config():
        data=request.get_json(silent=True) or {}
        try:
            cfg=validate_config(data)
            snapshot=engine.configure(cfg)
            return jsonify({"success":True,"message":"Configuration updated","data":snapshot,**snapshot}),200
        except (ValueError,TypeError) as e:
            status=409 if "Pause" in str(e) else 400
            return jsonify({"success":False,"error":str(e)}),status
        except Exception:
            app.logger.exception("Configuration update failed")
            return jsonify({"success":False,"error":"Configuration could not be applied."}),500
    @app.post("/api/chat")
    def chat():
        data=request.get_json(silent=True) or {}
        message=data.get("message")
        history=data.get("history",[])
        if not isinstance(history,list): history=[]
        if not isinstance(message,str) or not message.strip(): return jsonify({"success":False,"error":localized("en","empty_message")}),400
        if len(message)>3000: return jsonify({"success":False,"error":localized("en","too_long")}),400
        try:
            result=ai.respond(message,history,engine.snapshot())
            outcomes=[]
            for action in (result.get("actions",[]) if isinstance(result,dict) else [])[:1]:
                outcomes.append(execute_action(engine,action))
            reply=(result.get("text") if isinstance(result,dict) else None) or localized("en","error")
            return jsonify({"success":True,"reply":reply,"actions":outcomes,"snapshot":engine.snapshot()})
        except FlowMindError as e:
            code=e.code if e.code in {"missing_key","disabled","model","rate","auth","timeout","provider"} else "provider"
            return jsonify({"success":False,"error":localized("en",code)}),503
        except Exception:
            app.logger.exception("FlowMind request failed")
            return jsonify({"success":False,"error":localized("en","internal")}),500
    return app

app=create_app()
if __name__=="__main__": app.run(host="127.0.0.1",port=5000,debug=False,threaded=True)
