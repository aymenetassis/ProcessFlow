"""FlowMind Groq integration with automatic response-language matching and safe actions."""
import json
import os
from groq import Groq

MODEL = "openai/gpt-oss-120b"
LANGUAGES = {"en": "English", "fr": "French", "ar": "Arabic", "ku": "Kurdish (Sorani, written in Sorani script)"}
TOOLS = [{"type":"function", "function":{"name":"simulation_action",
    "description":"Propose one supported simulator control only when the user clearly requests an action or configuration change. For speed, reduce a delay; for slowing a process, increase its delay.",
    "parameters":{"type":"object","properties":{
        "action":{"type":"string","enum":["start","pause","resume","reset","step","configure"]},
        "setting":{"type":"string","enum":["producers","consumers","capacity","producer_delay","consumer_delay"]},
        "value":{"type":"number"}},"required":["action","setting","value"],"additionalProperties":False}}}]
SYSTEM = """You are FlowMind, the integrated Operating Systems tutor in ProcessFlow. Answer naturally, accurately, clearly and concisely, with practical examples when useful. You can discuss general topics, greetings, operating systems, semaphores, mutexes, critical sections, race conditions, deadlocks, synchronization, producers, consumers, and the live simulation. The supplied snapshot is authoritative: never invent values or claim an action happened without backend confirmation. Call simulation_action only for a clear control request. For a configuration change, propose only the setting and value requested. Never propose arbitrary code, shell commands, or unsupported operations. The backend validates and executes at most one action. Configuration changes are rejected while the simulation is actively running; tell the user to pause or reset first. Respond in the same language as the user's current message, using recent conversation context only to resolve ambiguity. Keep that language consistent throughout the response, follow a natural language switch on a later turn, preserve technical terms and code where appropriate, and use the correct writing direction for RTL languages. Do not use a hardcoded language list or ask the user to select a language. Do not claim a control succeeded before the engine confirms it."""

class FlowMindError(Exception):
    def __init__(self, message, code="provider"):
        super().__init__(message)
        if code == "provider" and "timeout" in message.lower(): code="timeout"
        self.code = code


def normalize_language(language):
    return language if isinstance(language,str) and language in LANGUAGES else "en"


MESSAGES = {
    "en": {
        "missing_key":"FlowMind is unavailable. Add a private GROQ_API_KEY to the local .env file.",
        "disabled":"FlowMind is disabled by local configuration.",
        "model":"The configured model must remain openai/gpt-oss-120b.",
        "rate":"FlowMind reached Groq's rate limit. Try again later.",
        "auth":"Groq rejected the configured credential. Check the private local .env value.",
        "timeout":"FlowMind timed out. Check your connection and retry.",
        "provider":"FlowMind could not reach Groq. Check the internet connection and retry.",
        "action_summary":"I submitted one supported control request. The result below comes from the simulation engine.",
        "confirmed":"Confirmed", "not_completed":"Not completed",
        "bad_action":"The action payload was invalid.", "started":"Simulation started.",
        "paused":"Simulation paused.", "resumed":"Simulation resumed.",
        "reset":"Simulation reset; the buffer is empty.", "step_done":"One simulation operation completed.",
        "step_failed":"No operation completed. Check the simulation state.", "unsupported":"That simulation action is not supported.",
        "unsupported_setting":"That setting is not supported.", "numeric":"The requested setting value must be numeric.",
        "must_stop":"Stop or reset the simulation before changing configuration. The buffer will be cleared when the change is applied.",
        "config_done":"Updated {setting}; the configuration was applied and the buffer reset.",
        "invalid_config":"That value is outside the supported range for this setting.",
        "not_confirmed":"The simulation engine did not confirm that operation.",
        "welcome":"Hi, I’m FlowMind. Ask about semaphores, the producer–consumer problem, or what’s happening in this simulation.",
        "placeholder":"Ask a question or control the simulation…", "send":"Send message",
        "thinking":"FlowMind is thinking", "foot":"Live simulation context · Enter to send · Shift+Enter for a new line",
        "retry":"Retry", "error":"FlowMind could not answer. Check your connection and retry.",
        "timeout_browser":"FlowMind timed out. Check your connection and retry.",
        "empty_message":"Enter a message first.", "too_long":"Messages must be 3,000 characters or fewer.",
        "internal":"FlowMind encountered an unexpected error. The simulator is still available.",
    },
    "fr": {
        "missing_key":"FlowMind est indisponible. Ajoutez une clé GROQ_API_KEY privée au fichier .env local.",
        "disabled":"FlowMind est désactivé dans la configuration locale.",
        "model":"Le modèle configuré doit rester openai/gpt-oss-120b.",
        "rate":"FlowMind a atteint la limite de requêtes Groq. Réessayez plus tard.",
        "auth":"Groq a refusé la clé configurée. Vérifiez la valeur privée dans le fichier .env local.",
        "timeout":"FlowMind a dépassé le délai d’attente. Vérifiez la connexion puis réessayez.",
        "provider":"FlowMind n’a pas pu joindre Groq. Vérifiez la connexion Internet puis réessayez.",
        "action_summary":"J’ai transmis une demande de commande prise en charge. Le résultat ci-dessous provient du simulateur.",
        "confirmed":"Confirmé", "not_completed":"Non effectué",
        "bad_action":"La demande d’action est invalide.", "started":"La simulation a démarré.",
        "paused":"La simulation est en pause.", "resumed":"La simulation a repris.",
        "reset":"Simulation réinitialisée ; le tampon est vide.", "step_done":"Une opération de simulation est terminée.",
        "step_failed":"Aucune opération n’a été effectuée. Vérifiez l’état de la simulation.", "unsupported":"Cette action n’est pas prise en charge.",
        "unsupported_setting":"Ce paramètre n’est pas pris en charge.", "numeric":"La valeur demandée doit être numérique.",
        "must_stop":"Arrêtez ou réinitialisez la simulation avant de modifier la configuration. Le tampon sera vidé lors de l’application.",
        "config_done":"Paramètre « {setting} » modifié ; configuration appliquée et tampon réinitialisé.",
        "invalid_config":"Cette valeur dépasse la plage autorisée pour ce paramètre.",
        "not_confirmed":"Le moteur de simulation n’a pas confirmé cette opération.",
        "welcome":"Bonjour, je suis FlowMind. Posez vos questions sur les sémaphores, le problème producteur-consommateur ou l’état de la simulation.",
        "placeholder":"Posez une question ou contrôlez la simulation…", "send":"Envoyer le message",
        "thinking":"FlowMind réfléchit", "foot":"Contexte de simulation en direct · Entrée pour envoyer · Maj+Entrée pour un retour à la ligne",
        "retry":"Réessayer", "error":"FlowMind n’a pas pu répondre. Vérifiez votre connexion puis réessayez.",
        "timeout_browser":"FlowMind a dépassé le délai d’attente. Vérifiez la connexion puis réessayez.",
        "empty_message":"Saisissez un message.", "too_long":"Les messages ne peuvent pas dépasser 3 000 caractères.",
        "internal":"FlowMind a rencontré une erreur. Le simulateur reste disponible.",
    },
    "ar": {
        "missing_key":"FlowMind غير متاح. أضف مفتاح GROQ_API_KEY خاصًا إلى ملف .env المحلي.",
        "disabled":"تم تعطيل FlowMind في الإعدادات المحلية.",
        "model":"يجب أن يبقى النموذج المحدد openai/gpt-oss-120b.",
        "rate":"تم بلوغ حد طلبات Groq. حاول مرة أخرى لاحقًا.",
        "auth":"رفضت Groq بيانات الاعتماد. تحقق من القيمة الخاصة في ملف .env المحلي.",
        "timeout":"انتهت مهلة FlowMind. تحقق من الاتصال ثم أعد المحاولة.",
        "provider":"تعذر على FlowMind الاتصال بـ Groq. تحقق من الإنترنت ثم أعد المحاولة.",
        "action_summary":"أرسلت طلب تحكم مدعومًا. النتيجة أدناه صادرة عن محرك المحاكاة.",
        "confirmed":"تم التأكيد", "not_completed":"لم يكتمل",
        "bad_action":"بيانات الإجراء غير صالحة.", "started":"بدأت المحاكاة.",
        "paused":"تم إيقاف المحاكاة مؤقتًا.", "resumed":"استؤنفت المحاكاة.",
        "reset":"أُعيد ضبط المحاكاة وأصبح المخزن فارغًا.", "step_done":"اكتملت عملية محاكاة واحدة.",
        "step_failed":"لم تكتمل أي عملية. تحقق من حالة المحاكاة.", "unsupported":"إجراء المحاكاة هذا غير مدعوم.",
        "unsupported_setting":"هذا الإعداد غير مدعوم.", "numeric":"يجب أن تكون قيمة الإعداد رقمية.",
        "must_stop":"أوقف المحاكاة أو أعد ضبطها قبل تغيير الإعدادات. سيُفرغ المخزن عند تطبيق التغيير.",
        "config_done":"تم تحديث {setting} وتطبيق الإعدادات وإفراغ المخزن.",
        "invalid_config":"القيمة خارج النطاق المسموح لهذا الإعداد.",
        "not_confirmed":"لم يؤكد محرك المحاكاة تنفيذ العملية.",
        "welcome":"مرحبًا، أنا FlowMind. اسألني عن الإشارات أو مشكلة المنتج والمستهلك أو حالة المحاكاة الحالية.",
        "placeholder":"اكتب سؤالًا أو اطلب التحكم بالمحاكاة…", "send":"إرسال الرسالة",
        "thinking":"يفكر FlowMind", "foot":"سياق المحاكاة المباشر · Enter للإرسال · Shift+Enter لسطر جديد",
        "retry":"إعادة المحاولة", "error":"تعذر على FlowMind الإجابة. تحقق من الاتصال ثم أعد المحاولة.",
        "timeout_browser":"انتهت مهلة FlowMind. تحقق من الاتصال ثم أعد المحاولة.",
        "empty_message":"اكتب رسالة أولًا.", "too_long":"يجب ألا تتجاوز الرسالة ٣٠٠٠ حرف.",
        "internal":"حدث خطأ غير متوقع في FlowMind. لا يزال المحاكي متاحًا.",
    },
    "ku": {
        "missing_key":"FlowMind بەردەست نییە. کلیلی تایبەتی GROQ_API_KEY لە فایلی .envی ناوخۆیی زیاد بکە.",
        "disabled":"FlowMind لە ڕێکخستنی ناوخۆیی ناچالاک کراوە.",
        "model":"مۆدێلی ڕێکخراو دەبێت openai/gpt-oss-120b بمێنێتەوە.",
        "rate":"سنووری داواکارییەکانی Groq پڕ بووە. دواتر هەوڵ بدەوە.",
        "auth":"Groq کلیلی ڕێکخراوی ڕەتکردەوە. نرخی تایبەتی لە .envی ناوخۆیی بپشکنە.",
        "timeout":"ماوەی چاوەڕوانی FlowMind تەواو بوو. پەیوەندی بپشکنە و دووبارە هەوڵ بدەوە.",
        "provider":"FlowMind نەیتوانی پەیوەندی بە Groq بکات. ئینتەرنێت بپشکنە و دووبارە هەوڵ بدەوە.",
        "action_summary":"داواکارییەکی کۆنترۆڵی پشتگیریکراوم نارد. ئەنجامی خوارەوە لە مۆتۆڕی شبیه‌سازییەوەیە.",
        "confirmed":"پشتڕاستکراوە", "not_completed":"تەواو نەبوو",
        "bad_action":"زانیاریی کردارەکە دروست نییە.", "started":"شبیه‌سازی دەستی پێکرد.",
        "paused":"شبیه‌سازی پشووی دا.", "resumed":"شبیه‌سازی بەردەوام بوو.",
        "reset":"شبیه‌سازی نوێ کرایەوە و بافەر بەتاڵە.", "step_done":"یەک کردار لە شبیه‌سازی تەواو بوو.",
        "step_failed":"هیچ کردارێک تەواو نەبوو. دۆخی شبیه‌سازی بپشکنە.", "unsupported":"ئەم کرداری شبیه‌سازییە پشتگیری ناکرێت.",
        "unsupported_setting":"ئەم ڕێکخستنە پشتگیری ناکرێت.", "numeric":"نرخی داواکراوی ڕێکخستن دەبێت ژمارە بێت.",
        "must_stop":"پێش گۆڕینی ڕێکخستن، شبیه‌سازی بوەستێنە یان بیگەڕێنەوە. بافەر لە کاتی جێبەجێکردندا بەتاڵ دەبێتەوە.",
        "config_done":"{setting} نوێ کرایەوە؛ ڕێکخستن جێبەجێ کرا و بافەر بەتاڵ کرایەوە.",
        "invalid_config":"ئەم نرخە لە سنووری ڕێگەپێدراوی ئەم ڕێکخستنە دەرەوەیە.",
        "not_confirmed":"مۆتۆڕی شبیه‌سازی ئەم کردارەی پشتڕاست نەکردەوە.",
        "welcome":"سڵاو، من FlowMindم. لەبارەی سیمافۆر، کێشەی بەرهەمهێنەر-بەکارهێنەر، یان دۆخی ئێستای شبیه‌سازی بپرسە.",
        "placeholder":"پرسیارێک بنووسە یان داوای کۆنترۆڵی شبیه‌سازی بکە…", "send":"ناردنی نامە",
        "thinking":"FlowMind بیر دەکاتەوە", "foot":"کۆنتێکستی زیندووی شبیه‌سازی · Enter بۆ ناردن · Shift+Enter بۆ دێڕی نوێ",
        "retry":"دووبارە هەوڵ بدەوە", "error":"FlowMind نەیتوانی وەڵام بداتەوە. پەیوەندی بپشکنە و دووبارە هەوڵ بدەوە.",
        "timeout_browser":"ماوەی چاوەڕوانی FlowMind تەواو بوو. پەیوەندی بپشکنە و دووبارە هەوڵ بدەوە.",
        "empty_message":"تکایە سەرەتا نامەیەک بنووسە.", "too_long":"درێژی نامە نابێت لە ٣٠٠٠ پیت زیاتر بێت.",
        "internal":"هەڵەیەکی چاوەڕواننەکراو لە FlowMind ڕوویدا. شبیه‌سازەکە هێشتا بەردەستە.",
    },
}

SETTING_NAMES = {
    "en":{"producers":"producers","consumers":"consumers","capacity":"buffer capacity","producer_delay":"producer delay","consumer_delay":"consumer delay"},
    "fr":{"producers":"producteurs","consumers":"consommateurs","capacity":"capacité du tampon","producer_delay":"délai des producteurs","consumer_delay":"délai des consommateurs"},
    "ar":{"producers":"المنتجين","consumers":"المستهلكين","capacity":"سعة المخزن","producer_delay":"تأخير المنتجين","consumer_delay":"تأخير المستهلكين"},
    "ku":{"producers":"بەرهەمهێنەران","consumers":"بەکارهێنەران","capacity":"گنجایشی بافەر","producer_delay":"دواکەوتنی بەرهەمهێنەران","consumer_delay":"دواکەوتنی بەکارهێنەران"},
}

def localized(language, key, **values):
    language=normalize_language(language)
    return MESSAGES[language].get(key, MESSAGES["en"][key]).format(**values)


def localized_error(error, language):
    return localized(language,getattr(error,"code","provider"))

class FlowMind:
    def __init__(self, client=None):
        self.api_key=os.getenv("GROQ_API_KEY","").strip()
        self.enabled=os.getenv("AI_ENABLED","true").lower()=="true"
        self.model=os.getenv("GROQ_MODEL",MODEL)
        self.client=client or (Groq(api_key=self.api_key,timeout=25.0,max_retries=0) if self.api_key and self.enabled else None)

    def respond(self,message,history,snapshot):
        language="en"
        if not self.enabled: raise FlowMindError("FlowMind is disabled",code="disabled")
        if not self.client: raise FlowMindError("GROQ_API_KEY is not configured",code="missing_key")
        if self.model!=MODEL: raise FlowMindError("model mismatch",code="model")
        safe_history=[]
        for item in (history or [])[-12:]:
            if not isinstance(item,dict): continue
            role=item.get("role"); content=item.get("content")
            if role in ("user","assistant") and isinstance(content,str): safe_history.append({"role":role,"content":content[:3000]})
        messages=[{"role":"system","content":SYSTEM+"\nCurrent simulation snapshot (JSON): "+json.dumps(snapshot,ensure_ascii=False)}]+safe_history+[{"role":"user","content":str(message)[:3000]}]
        try:
            result=self.client.chat.completions.create(model=MODEL,messages=messages,tools=TOOLS,tool_choice="auto",temperature=0.3,max_completion_tokens=700)
            choice=result.choices[0].message
            calls=[]
            for call in (choice.tool_calls or []):
                if call.function.name!="simulation_action": continue
                try: args=json.loads(call.function.arguments)
                except Exception: continue
                calls.append(args)
            return {"text":choice.content or localized(language,"action_summary"),"actions":calls}
        except Exception as e:
            status=getattr(e,"status_code",None)
            if status==429: raise FlowMindError("rate limit",code="rate") from None
            if status in (401,403): raise FlowMindError("rejected the configured credential",code="auth") from None
            if "timeout" in str(e).lower(): raise FlowMindError("timed out",code="timeout") from None
            raise FlowMindError("provider unavailable",code="provider") from None


def execute_action(engine,action,language="en"):
    """Validate a narrow request, invoke the existing engine, and localize confirmed outcomes."""
    language=normalize_language(language)
    def result(ok,key,**values): return {"ok":ok,"message":localized(language,key,**values)}
    if not isinstance(action,dict): return result(False,"bad_action")
    name=action.get("action")
    try:
        if name=="start": engine.start(); return result(True,"started")
        if name=="pause": engine.pause(); return result(True,"paused")
        if name=="resume": engine.resume(); return result(True,"resumed")
        if name=="reset": engine.reset(); return result(True,"reset")
        if name=="step":
            did=engine.step()
            return result(bool(did),"step_done" if did else "step_failed")
        if name=="configure":
            setting=action.get("setting"); value=action.get("value")
            if setting not in SETTING_NAMES["en"]: return result(False,"unsupported_setting")
            if isinstance(value,bool) or not isinstance(value,(int,float)): return result(False,"numeric")
            if engine.snapshot()["status"]!="stopped": return result(False,"must_stop")
            cfg=engine.snapshot()["config"].copy()
            cfg[setting]=int(value) if setting in ("producers","consumers","capacity") and float(value).is_integer() else value
            engine.configure(cfg)
            return result(True,"config_done",setting=SETTING_NAMES[language][setting])
        return result(False,"unsupported")
    except ValueError:
        return result(False,"invalid_config")
    except Exception:
        return result(False,"not_confirmed")
