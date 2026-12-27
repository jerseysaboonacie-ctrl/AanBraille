"""Run python tests/test_mobile_layout.py [--screenshots] [--out DIR].

Requires Python Playwright with WebKit and Chrome. Exercises emulated touch
layouts sequentially. Uses a camera preset and an in-memory clipboard.
"""
import argparse
import json
import tempfile
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from test_mobile_install import Handler, RELEASE


PROFILES = {
    "webkit": [
        ("se", "iPhone SE", 320, 568),
        ("iphone", "iPhone 13", 390, 844),
        ("landscape", "iPhone 13 landscape", 844, 390),
        ("ipad", "iPad Pro 11", 834, 1194),
        ("split", "iPad Pro 11", 375, 1024),
    ],
    "chromium": [("pixel", "Pixel 7", 412, 839)],
}

# Measure controls in their normal layout first. Then scroll each into view
# and check the hit target, including fixed headers and nested dialog scrollers.
AUDIT = r"""({root, required}) => {
  const scope = document.querySelector(root);
  const errors = [], small = [], below44 = [], scrollX = [], smallFont = [];
  const name = el => el.id ? '#' + el.id :
    el.getAttribute('onclick') || el.tagName + ' ' + el.innerText.slice(0,30);
  const visible = el => el && el.getClientRects().length &&
    getComputedStyle(el).visibility !== 'hidden' &&
    (!el.closest('details:not([open])') || el.matches('summary'));
  const overflow = document.documentElement.scrollWidth - innerWidth;
  if (overflow > 1) errors.push('page overflow ' + overflow + 'px');
  for (const selector of required) {
    if (!visible(scope.querySelector(selector))) errors.push('missing ' + selector);
  }
  if (scope.matches('[role=dialog]')) {
    const panel = scope.firstElementChild.getBoundingClientRect();
    if (panel.top < -1 || panel.bottom > innerHeight + 1)
      errors.push('panel exceeds viewport ' + Math.round(panel.height) + 'px');
  }
  for (const el of scope.querySelectorAll('#cameraViewfinderBox,#scannerCanvas,#scannerVideo')) {
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect(), p = el.parentElement;
    const box = p.getBoundingClientRect();
    if (r.left < box.left - 1 || r.right > box.left + p.clientWidth + 1)
      errors.push(name(el) + ' image extends outside ' + Math.round(p.clientWidth) + 'px parent');
  }
  const controls = [...scope.querySelectorAll(
    'button, a[href], summary, select, input, textarea, [role=button], [onclick], label:has(input[type=file])'
  )].filter(visible);
  for (let el of controls) {
    const key = name(el);
    if (el.matches('input[type=checkbox],input[type=radio]')) el = el.closest('label') || el;
    const rect = el.getBoundingClientRect();
    const size = key + ' ' + Math.round(rect.width) + 'x' + Math.round(rect.height);
    const side = Math.min(rect.width, rect.height);
    if (side < 24) small.push(size);
    if (side < 44) below44.push(size);
    if (el.matches('textarea,select,input[type=text]') && parseFloat(getComputedStyle(el).fontSize) < 16)
      smallFont.push(key);
    if (rect.left < -1 || rect.right > innerWidth + 1) scrollX.push(key);
    if (el.matches('button,summary') && el.scrollWidth > el.clientWidth + 2)
      errors.push('label overflow ' + size);
    let scrollableX = false, scrollableY = false;
    for (let p = el.parentElement; p; p = p.parentElement) {
      const style = getComputedStyle(p), box = p.getBoundingClientRect();
      if (!scrollableX && ['hidden','clip'].includes(style.overflowX) &&
          (rect.left < box.left - 2 || rect.right > box.right + 2))
        errors.push('clipped horizontally ' + size + ' in ' + name(p));
      if (!scrollableY && ['hidden','clip'].includes(style.overflowY) &&
          (rect.top < box.top - 2 || rect.bottom > box.bottom + 2))
        errors.push('clipped vertically ' + size + ' in ' + name(p));
      if (['auto','scroll'].includes(style.overflowX)) scrollableX = true;
      if (['auto','scroll'].includes(style.overflowY)) scrollableY = true;
    }
  }
  for (const el of controls) {
    if (el.disabled) continue;
    el.scrollIntoView({block:'center',inline:'nearest',behavior:'instant'});
    const b = el.getBoundingClientRect();
    const hit = document.elementFromPoint(b.x+b.width/2,b.y+b.height/2);
    if (!el.contains(hit) && ![...(el.labels || [])].some(label => label.contains(hit)))
      errors.push('blocked ' + name(el) + ' by ' + (hit ? name(hit) : 'viewport'));
  }
  for (const el of scope.querySelectorAll('*')) {
    if (el.scrollLeft) el.scrollLeft = 0;
    if (el.scrollTop) el.scrollTop = 0;
  }
  scope.scrollTop = 0;
  window.scrollTo({top:0,left:0,behavior:'instant'});
  return {controls:controls.length, errors, small, below44, scrollX, smallFont};
}"""


def exercise(page, output, screenshots, language):
    results = {}

    def audit(view, *required, root="body", focus=None):
        page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
        if screenshots:
            if focus:
                page.locator(focus).first.evaluate("el => el.scrollIntoView({block:'center'})")
            page.screenshot(path=output / f"{view}.png", scale="css")
        results[view] = page.evaluate(AUDIT, {"root": root, "required": required})

    page.evaluate("switchView('studio'); setTranslationDirection('brailleToThai'); setB2TSubMode('text')")
    audit("reader", "#navAbout", "#mainInputTextarea", "#thaiGradeSelect", "#mathMode")
    page.evaluate("applyImportedBraille('⠬')")
    audit("grade", "#gradeReview", "#thaiGradeSelect", "#btnMainListen", "#btnMainCopy", focus="#gradeReview")
    grade = page.locator("#thaiGradeSelect")
    for mode, expected in (("1", "ช"), ("2", "เช่นนี้"), ("auto", "ช")):
        grade.select_option(mode)
        if page.locator("#mainResultDisplay").inner_text().strip() != expected:
            results["grade"]["errors"].append("grade switch " + mode)
    page.locator("#tabB2TImage").tap()
    audit("photo", "#thaiGradeSelect", 'button[onclick="triggerDirectPhotoSelect()"]',
          '[onclick="openCameraModal()"]', focus='[onclick="openCameraModal()"]')
    page.locator('[onclick="openCameraModal()"]').tap()
    audit("camera", '[onclick="startLiveCamera()"]', 'label:has(#modalFileInput)', root="#cameraModal")
    # A preset exposes the result, flip and capture controls without using hardware.
    page.locator('[onclick^="loadModalSampleCard"]').first.tap()
    audit("camera-preview", "#scannerCanvas", '[onclick="captureAndProcessFrame()"]',
          '[onclick="flipCamera()"]', "#modalTranslatedThai", root="#cameraModal", focus="#cameraControlsBar")
    page.locator('[onclick="closeCameraModal()"]').tap()
    for panel, control in (("voice", "#deviceVoice"), ("stats", "#recordActivity"), ("sample", "#sampleStatus")):
        page.locator(f'''[onclick="openClassTools('{panel}')"]''').tap()
        audit(panel, control, root="#classTools")
        page.evaluate("document.querySelector('#classTools').close()")
    page.locator('[onclick="openBrfImport()"]:visible').first.tap()
    page.locator("#brfPaste").fill("⠎⠺⠜⠎⠙⠆")
    page.locator('[onclick="previewBrfPaste()"]').tap()
    audit("brf", "#brfFileInput", "#brfPaste", "#brfReadingMode", "#brfApply", root="#brfImportDialog")
    page.locator("#brfApply").tap()
    if page.locator("#mainResultDisplay").inner_text().strip() != "สวัสดี":
        results["brf"]["errors"].append("BRF preview/import")
    page.locator('[onclick="openFeedbackModal()"]').first.tap()
    audit("correction", "#fbExpectedResult", "#fbNotes",
          '[onclick="submitFeedbackReport()"]', root="#feedbackModal")
    page.locator("#fbExpectedResult").fill("ทดสอบ")
    page.locator("#fbNotes").fill("หมายเหตุ")
    page.locator('[onclick="submitFeedbackReport()"]').tap()
    page.locator("#feedbackModal").wait_for(state="hidden")
    if page.evaluate("window.copied") != ["ทดสอบ\nหมายเหตุ"]:
        results["correction"]["errors"].append("unexpected clipboard contents")
    page.locator('[onclick="openFeedbackModal()"]').first.tap()
    page.locator('[onclick="closeFeedbackModal()"]').first.tap()
    page.locator("#feedbackModal").wait_for(state="hidden")
    page.locator("#btnModeThaiToBraille").tap()
    audit("write", "#thaiInputTextarea", "#btnExportBrf", focus="#thaiInputTextarea")
    page.locator('[onclick="openImportModal()"]').tap()
    audit("worksheet", "#importDropzone", '[onclick="closeImportModal()"]', root="#importModal")
    page.locator('[onclick="closeImportModal()"]').first.tap()
    page.locator("#navLearning").tap()
    audit("learning", "#quizDiff1", "#quizAnswerInput", "#quickLookupInput", focus="#quizDiff1")
    page.locator("#navChart").tap()
    audit("chart", "#chartSearchInput", "#filterBtnMath", "#chartConsonantsGrid")
    page.locator("#filterBtnMath").tap()
    audit("math", "#chartMathGrid", "#filterBtnAll")
    page.locator("#navAbout").tap()
    audit("about", "#viewAbout")
    page.locator("#viewAbout .policy-button").tap()
    audit("privacy", "#privacyHeading", f'section[lang="{language}"]', "button", root="#privacyGuide")
    if page.locator("#privacyGuide section[lang]:visible").count() != 1:
        results["privacy"]["errors"].append("privacy language mismatch")
    page.locator("#privacyGuide button").tap()
    page.locator("#privacyGuide").wait_for(state="hidden")
    return results


def run(pw, args, url):
    failures = 0
    for engine, profiles in PROFILES.items():
        options = {"channel": "chrome"} if engine == "chromium" else {}
        if args.profile and not set(args.profile).intersection(row[0] for row in profiles):
            continue
        browser = getattr(pw, engine).launch(**options)
        try:
            for profile, device, width, height in profiles:
                if args.profile and profile not in args.profile:
                    continue
                settings = pw.devices[device].copy()
                settings.pop("default_browser_type", None)
                settings.update(viewport=dict(width=width, height=height), device_scale_factor=1)
                for language in ("th", "en"):
                    key = f"{profile}-{language}"
                    output = args.out / key
                    output.mkdir(parents=True, exist_ok=True)
                    context = browser.new_context(**settings)
                    page = context.new_page()
                    page.set_default_timeout(4000)
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.add_init_script("""window.copied = [];
                        Object.defineProperty(navigator, 'clipboard', {
                          value: {writeText: async text => window.copied.push(text)}
                        });""")
                    try:
                        page.goto(url)
                        page.add_style_tag(content="*{animation:none!important;transition:none!important;scroll-behavior:auto!important}")
                        page.locator("#btnLang" + language.upper()).tap()
                        results = exercise(page, output, args.screenshots, language)
                        for view, data in results.items():
                            errors.extend(f"{view}: {issue}" for issue in data["errors"])
                        tiny = {item for data in results.values() for item in data["below44"]}
                        print(key, width, height, len(results), "views,", len(tiny), "targets <44px,",
                              len(errors), "errors", flush=True)
                        (output / "layout.json").write_text(json.dumps(results, ensure_ascii=False, indent=2))
                    except Exception as exc:
                        errors.append(str(exc))
                    finally:
                        context.close()
                    if errors:
                        failures += 1
                        print(*errors[:8], sep="\n", flush=True)
        finally:
            browser.close()
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", type=Path, default=RELEASE)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--profile", action="append", choices=[row[0] for rows in PROFILES.values() for row in rows])
    args = parser.parse_args()
    args.out = args.out or Path(tempfile.mkdtemp(prefix="mobile-layout-"))
    print("Layout measurements", args.out)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(args.release))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                failed = run(playwright, args, f"http://127.0.0.1:{server.server_port}/AanBraille/")
        finally:
            server.shutdown()
    raise SystemExit(bool(failed))
