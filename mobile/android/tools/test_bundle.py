"""Run with Python + Playwright + Chrome. The Java side of the message port is simulated."""
import json
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PAGE = "https://appassets.androidplatform.net/index.html"
CASES = json.loads((ROOT.parents[1]/"tests"/"grade2-pages.json").read_text(encoding="utf-8"))
with ZipFile(ROOT/"build"/"AanBraille.apk") as apk:
    html = apk.read("assets/index.html")

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(channel="chrome", headless=True, args=["--disable-background-networking"])
    context = browser.new_context(viewport={"width":390, "height":844}, is_mobile=True, offline=True)
    unexpected = []
    errors = []

    def intercept(route):
        if route.request.url == PAGE:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        else:
            unexpected.append(route.request.url)
            route.abort()

    context.route("**/*", intercept)
    page = context.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(PAGE)
    assert page.evaluate("offlineReady && !navigator.onLine && toolEl('offlineSpeech').checked")
    print("PASS packaged document, offline status and speech default")
    scores = page.evaluate("""cases => cases.map(p => {
      const result = readBrailleDocument(p.braille,'auto',true);
      const letters = t => t.replace(/[\\s⠀]/g,'');
      return p.grade===result.grade && letters(p.text)===letters(result.text);
    })""", CASES)
    assert len(scores) == 8 and all(scores), scores
    print("PASS digital Grade 1 and 2 paragraphs", len(scores))
    messages = page.evaluate("""async () => {
      const events = [];
      const ports = new MessageChannel();
      ports.port1.onmessage = event => {
        const message = JSON.parse(event.data);
        events.push(message);
        if (message.action === 'speak') ports.port1.postMessage('end:'+message.id);
      };
      window.postMessage('aan-local',location.origin,[ports.port2]);
      ports.port1.postMessage(JSON.stringify([{lang:'th-TH',name:'Local test',quality:400,localService:true}]));
      await new Promise(r=>setTimeout(r,100));
      await previewVoice();
      await new Promise(r=>setTimeout(r,100));
      if (narration) throw Error('Preview still in progress');
      applyImportedBraille(decodeBrf('SW>SD2',true));
      exportToBrfFile();
      classDownload('diamond-activity.csv','text/csv','sample');
      classDownload('reviewed-samples.json','application/json','[]');
      window.aanPrint();
      await new Promise(r=>setTimeout(r,100));
      return events;
    }""")
    assert any(m["action"]=="speak" and m["voice"]=="Local test" for m in messages), messages
    assert [m["text"] for m in messages if m["action"]=="save"] == ["SW>SD2","sample","[]"], messages
    assert messages[-1]["action"]=="print"
    assert not unexpected and not errors, (unexpected, errors)
    print("PASS simulated Android TTS, BRF, CSV, JSON, print messages, no external requests or JS errors")
    browser.close()
