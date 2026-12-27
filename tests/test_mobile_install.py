"""Exercise mobile browsers on a subpath, then turn the HTTP server off.

Run with Python Playwright, WebKit and Chrome. Screen sizes and mobile
user agents are emulated. No camera, voice engine or OS installer is needed.
"""
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "release"
CASES = json.loads((ROOT / "tests/grade2-pages.json").read_text(encoding="utf-8"))
APK = "https://jerseysaboonacie-ctrl.github.io/AanBraille/download/AanBraille.apk"


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def translate_path(self, path):
        return super().translate_path(path.replace("/AanBraille/", "/", 1))


def wait_ready(page):
    # WebKit applies the page's strict script policy to wait_for_function.
    for _ in range(100):
        if page.evaluate("offlineReady && !!navigator.serviceWorker.controller"):
            return
        page.wait_for_timeout(100)
    raise AssertionError("No usable offline copy")


def check(pw, device, engine, target):
    options = pw.devices[device].copy()
    options.pop("default_browser_type", None)
    if engine == "chromium":
        options.update(channel="chrome", args=["--disable-background-networking"])
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(RELEASE)))
    Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/AanBraille/"
    url = base + "?install=" + target
    errors = []
    with TemporaryDirectory() as profile:
        context = getattr(pw, engine).launch_persistent_context(profile, **options)
        context.set_default_timeout(10000)
        context.on("page", lambda tab: tab.on("pageerror", lambda e: errors.append(str(e))))
        try:
            page = context.new_page()
            page.goto(url)
            wait_ready(page)
            assert page.locator("#installGuide").is_visible()
            assert page.locator("#appleInstructions").is_visible() == (target == "ios")
            assert page.locator("#downloadApk").is_visible() == (target == "android")
            assert page.locator("#downloadApk").get_attribute("href") == APK
            if engine == "chromium":
                cdp = context.new_cdp_session(page)
                assert not cdp.send("Page.getInstallabilityErrors")["installabilityErrors"]
            page.locator("#installLang").click()
            assert "Safari" in page.locator("#appleInstructions").text_content()
            assert "Download Android" in page.locator("#downloadApk").text_content()
            page.set_viewport_size({"width": 320, "height": 568})
            for selector in ("#installAndroid", "#installApple"):
                page.locator(selector).click()
                assert page.locator(selector).get_attribute("aria-pressed") == "true"
                assert page.evaluate("installGuide.scrollWidth <= installGuide.clientWidth")
            page.locator("#dismissInstall").click()
            page.wait_for_url(base)
            server.shutdown()
            server.server_close()
            offline = context.new_page()
            # iOS can preserve the full URL when added from an installation guide.
            offline.add_init_script("Object.defineProperty(navigator,'standalone',{value:true})")
            response = offline.goto(url)
            assert response.status == 200 and response.from_service_worker
            wait_ready(offline)
            assert offline.locator("#installGuide").is_hidden()
            assert offline.locator("#installApp").is_hidden()
            results = offline.evaluate(r"""cases => cases.map(c => {
              const r = readBrailleDocument(c.braille, 'auto', true);
              const letters = s => s.replace(/[\s⠀]/g, '');
              return r.grade === c.grade && letters(r.text) === letters(c.text);
            })""", CASES)
            assert len(results) == len(CASES) and results and all(results), results
            offline.locator('button[onclick="openBrfImport()"]:visible').first.click()
            brf = b"SW>SD2\r\nIR]FR2YN\r\nKOVUC,N"
            offline.locator("#brfFileInput").set_input_files(
                {"name": "test.brf", "mimeType": "application/octet-stream", "buffer": brf})
            offline.locator("#brfApply").click()
            assert offline.evaluate("readingText.trim()") == "สวัสดี\nโรงเรียน\nขอบคุณ"
            with offline.expect_download() as download:
                offline.locator("#btnExportBrf").click()
            assert download.value.path().read_bytes().rstrip(b"\r\n") == brf
            assert not errors, errors
            print("PASS", device, engine, "guide, offline launch, BRF round trip,",
                  sum(results), "digital grade and text checks ignoring whitespace")
        finally:
            context.close()
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        check(playwright, "iPhone 13", "webkit", "ios")
        check(playwright, "iPad Pro 11", "webkit", "ios")
        check(playwright, "Pixel 7", "chromium", "android")
