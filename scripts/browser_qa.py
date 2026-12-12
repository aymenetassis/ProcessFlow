"""Real-browser smoke tests and screenshots; AI answers are never fabricated."""
import json, shutil, os
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"docs"/"screenshots"
BASE="http://127.0.0.1:5000"
OUT.mkdir(parents=True,exist_ok=True)
errors=[]
with sync_playwright() as p:
    chromium=os.getenv("CHROMIUM_PATH") or shutil.which("chromium") or shutil.which("chromium-browser")
    browser=p.chromium.launch(headless=True,executable_path=chromium,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1920,"height":1080},device_scale_factor=1)
    page.on("pageerror",lambda exc:errors.append(str(exc)))
    page.goto(BASE,wait_until="networkidle")
    page.evaluate("""async()=>{await fetch('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({producers:2,consumers:2,capacity:5,producer_delay:1.2,consumer_delay:1.8})})}""")
    page.wait_for_timeout(450)
    page.wait_for_selector("#bufferSlots .slot")
    page.screenshot(path=str(OUT/"01-main-dashboard.png"),full_page=True)
    page.locator("#startBtn").click(); page.wait_for_timeout(1600)
    page.screenshot(path=str(OUT/"02-running-simulation.png"),full_page=True)
    page.locator("#resetBtn").click(); page.wait_for_timeout(250)
    page.evaluate("""async()=>{await fetch('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({producers:2,consumers:1,capacity:3,producer_delay:.15,consumer_delay:10})})}""")
    page.locator("#startBtn").click(); page.wait_for_timeout(1900)
    page.screenshot(path=str(OUT/"03-synchronization-details.png"),full_page=True)
    page.locator("#chatFab").click()
    page.locator("#chatInput").fill("Explain why the empty semaphore prevents buffer overflow.")
    page.locator("#sendBtn").click(); page.wait_for_selector("#typing",state="hidden",timeout=5000)
    page.screenshot(path=str(OUT/"04-flowmind-chat.png"),full_page=True)
    page.locator("#chatInput").fill("Start the simulation.")
    page.locator("#sendBtn").click(); page.wait_for_selector("#typing",state="hidden",timeout=5000)
    page.screenshot(path=str(OUT/"05-flowmind-control.png"),full_page=True)
    assert page.locator(".message.assistant .action-result").count()==0, "Missing provider must not report a successful action."
    # Confirm the preference persists on reload and manually switched directions apply.
    page.locator("#languageSelect").select_option("ar")
    page.wait_for_function("document.querySelector('#chatWindow').dataset.direction==='rtl'")
    assert page.evaluate("localStorage.getItem('processflow-language')")=="ar"
    page.reload(wait_until="networkidle")
    assert page.locator("#languageSelect").input_value()=="ar"
    assert page.locator("#chatWindow").get_attribute("data-direction")=="rtl"
    page.locator("#chatFab").click()
    locale_results=[]
    for code,expected in (("en","FlowMind"),("fr","FlowMind"),("ar","FlowMind"),("ku","FlowMind")):
        page.locator("#languageSelect").select_option(code)
        for turn in range(2):
            page.locator("#chatInput").fill(f"Turn {turn+1}: explain semaphores.")
            page.locator("#sendBtn").click(); page.wait_for_selector("#typing",state="hidden",timeout=5000)
            latest=page.locator(".message.assistant").last
            assert latest.get_attribute("lang")==("ckb" if code=="ku" else code)
            assert latest.get_attribute("dir")==("rtl" if code in ("ar","ku") else "ltr")
        locale_results.append(code)
    page.locator("#pauseBtn").click(); page.wait_for_function("document.querySelector('#statusText').textContent==='PAUSED'")
    page.locator("#resumeBtn").click(); page.wait_for_function("document.querySelector('#statusText').textContent==='RUNNING'")
    page.locator("#resetBtn").click(); page.wait_for_function("document.querySelector('#statusText').textContent==='STOPPED'")
    page.locator("#stepBtn").click(); page.wait_for_function("document.querySelector('#statProduced').textContent==='1'")
    mobile=browser.new_page(viewport={"width":390,"height":844},device_scale_factor=1)
    mobile.goto(BASE,wait_until="networkidle")
    layout={"mobile_document_width":mobile.locator("body").evaluate("e=>e.scrollWidth"),"mobile_viewport_width":390}
    assert layout["mobile_document_width"]<=layout["mobile_viewport_width"], "Mobile dashboard has horizontal overflow."
    mobile.locator("#chatFab").click()
    box=mobile.locator("#chatWindow").bounding_box()
    assert box and box["x"]>=0 and box["x"]+box["width"]<=390, "Mobile chat window is outside the viewport."
    mobile.locator("#languageSelect").select_option("ku")
    assert mobile.locator("#chatWindow").get_attribute("data-direction")=="rtl"
    mobile.close()
    report_dir=ROOT/"report"
    for image in OUT.glob("*.png"):
        shutil.copy2(image,report_dir/image.name)
    assert len(list(OUT.glob("*.png")))==5
    assert not errors, "Browser runtime errors: "+"; ".join(errors)
    print(json.dumps({"screenshots":[p.name for p in sorted(OUT.glob("*.png"))],"javascript_errors":errors,"mobile_layout":layout,"locales_checked":locale_results,"persistence_and_rtl":"passed","controls_and_chat":"passed; genuine provider unavailable state handled without false action success"},indent=2))
    browser.close()
