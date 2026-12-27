"""Three *simulated* phone shots of different Grade 2 multiple-choice worksheets.

From thai-braille-obr run
    ../.venv/bin/python -B tests/check_grade2_worksheets.py --out /tmp/sheets
Add --render-only to skip the browser. To independently verify the frozen source
cells, supply --louis LIBRARY TABLES with the Liblouis 3.40.0 shared library and
tables directory. The Thai was written first and each physical line was passed
to th-g2.ctb separately using scripts/build_thai_grade2.py's forward translator.
The decorative bottom border is outside the transcription on each sheet.
Pass --punched to test a second material, perforated card over a cool backing.
Each punched card is checked as a camera JPEG and a scaled, cropped PNG of
that JPEG. Use a separate --out directory to retain each run.
"""
import argparse
import base64
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
cv2.setNumThreads(1)

# Page corners, highlight direction (degrees), shadow depth, grain, focus, JPEG quality.
# The target geometry is a card on a pale desk with 28 cells per line.
SHOTS = {
    'science': ([(111, 204), (1210, 154), (1232, 1775), (92, 1744)], 80, .34, 10, .61, 85),
    'reading': ([(146, 104), (1253, 170), (1189, 1729), (53, 1686)], 125, .46, 8, .77, 80),
    'social': ([(74, 176), (1175, 63), (1280, 1641), (135, 1745)], 38, .26, 11, .69, 82),
}


def render(case, punched=False):
    """Model the light and dark lips of punched dots, paper grain and a phone shadow.

    Each shot uses a fresh random field, photographic geometry and lighting.
    No image pixels, OCR results or corrections are loaded from the app.
    """
    name = case['name']
    corners, angle, depth, grain, blur, quality = SHOTS[name]
    rng = np.random.default_rng(2600 + list(SHOTS).index(name))
    h, w = 1560, 1110
    y, x = np.ogrid[:h, :w]
    y, x = y.astype('f') / h, x.astype('f') / w
    # Soft shadow cast by the phone and a pool of light to one side.
    offset = rng.uniform(.22, .64)
    shade = np.exp(-((x - offset - .10*y)/.205)**2 - ((y-.93)/.45)**2)
    glare = np.exp(-((x-.83)/.19)**2 - ((y-.56)/.29)**2)
    field = 1 - depth*shade + .15*glare - .07*y
    card = 169*field + rng.standard_normal((h, w), dtype='f')*grain
    card += cv2.resize(rng.standard_normal((90, 70), dtype='f'), (w, h))*2
    # The backing has more even illumination than the reflective card.
    # In the phone shadow, holes appear lighter than the surrounding paper.
    # In glare they can appear darker. Their colour stays relatively cool.
    if punched:
        backing = 187 - 25*x - 8*y
        cool = np.zeros_like(card)
    angle = np.deg2rad(angle)
    yy, xx = np.mgrid[-8:9, -8:9].astype('f')

    def punch(px, py):
        i, j = round(px), round(py)
        dx = (xx + i-px + rng.normal(0, .34))/rng.uniform(3.7, 4.5)
        dy = (yy + j-py + rng.normal(0, .34))/rng.uniform(3.8, 4.5)
        a = angle + rng.normal(0, .08)
        r2 = dx**2 + dy**2
        directional = dx*np.cos(a) + dy*np.sin(a)
        relief = np.clip(2.8*(1.16-r2), 0, 1)*(1.6*directional - .13*r2)
        # Some punctures reveal the bright sheet under the card.
        if not punched and rng.random() < .065:
            relief += .88*np.exp(-2.2*r2)
        patch = card[j-8:j+9, i-8:i+9]
        patch += relief*rng.uniform(53, 72)*field[j, i]
        if punched:
            opening = np.clip((rng.uniform(.40, .72) - r2)*4, 0, 1)
            patch += (backing[j, i] - patch)*opening
            cool[j-8:j+9, i-8:i+9] = opening*rng.uniform(10, 17)

    rows = case['braille'].splitlines()
    for row, line in enumerate(rows + ['⠤'*28]):
        assert len(line) <= 28
        for col, cell in enumerate(line):
            bits = ord(cell) - 0x2800
            assert 0 <= bits < 64
            for d in range(6):
                if bits & (1 << d):
                    punch(102 + col*32.5 + (d//3)*13.5, 41 + row*52 + (d%3)*13.5)
    for row in range(4, len(rows), 4):
        punch(55, 41 + row*52)

    size = (1338, 1784)
    src = np.float32([(0, 0), (w-1, 0), (w-1, h-1), (0, h-1)])
    transform = cv2.getPerspectiveTransform(src, np.float32(corners))
    # Long horizontal grain on the surface behind the page.
    desk = cv2.resize(rng.standard_normal((850, 10), dtype='f'), size)*4 + 210
    cv2.warpPerspective(card, transform, size, dst=desk, borderMode=cv2.BORDER_TRANSPARENT)
    image = cv2.GaussianBlur(desk, (0, 0), blur)
    image += rng.standard_normal(image.shape, dtype='f')*3
    # Slightly warm midtones and cool specular highlights.
    tint = cv2.GaussianBlur(cv2.warpPerspective(cool, transform, size),
                           (0, 0), blur) if punched else 0
    bgr = cv2.merge((image-1+tint, image-4, image+2-tint))
    ok, data = cv2.imencode('.jpg', np.clip(bgr, 0, 255).astype('uint8'),
                            [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError('JPEG encoding failed')
    return data.tobytes()


def compact(s):
    return ''.join(s.replace('⠀', '').split())


def screenshot(jpeg, name):
    """Fit the compressed photo to a smaller viewport and crop to the page."""
    photo = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    w = {'science': 1140, 'reading': 1024, 'social': 960}[name]
    s = w/photo.shape[1]
    screen = cv2.resize(photo, (w, round(photo.shape[0]*s)), interpolation=cv2.INTER_AREA)
    x, y, width, height = cv2.boundingRect(np.int32(SHOTS[name][0]))
    crop = screen[round(y*s):round((y+height)*s), round(x*s):round((x+width)*s)]
    ok, data = cv2.imencode('.png', crop)
    if not ok:
        raise RuntimeError('PNG encoding failed')
    return data.tobytes()


def scan(cases, folder, html, check_rows=False):
    import run_studio_bench as bench
    js = bench.JS_RUN.strip().replace('res.detectedLang);', 'res.detectedLang, res);').replace(
        'shown, ms:', 'grade:res?.grade, reason:res?.reasonCode, shown, ms:')
    proc, tab = bench.open_studio(html)
    passed = True
    try:
        for case in cases:
            name = case['name']
            ext = case.get('ext', '.jpg')
            data = base64.b64encode((folder / (name+ext)).read_bytes()).decode()
            run = js.replace('image/jpeg', 'image/png') if ext == '.png' else js
            for attempt in range(2):
                try:
                    result = json.loads(tab.eval(run + '("' + data + '")'))
                    break
                except Exception:
                    if attempt:
                        raise
                    proc.terminate()
                    proc.wait()
                    proc, tab = bench.open_studio(html)
            (folder / (name+'.scan.json')).write_text(
                json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
            cells, text = compact(case['braille']), compact(case['text'])
            # Ignore the decorative rule only if the scanner returns it intact
            # on its own line. Stray characters count as errors.
            detected = result['braille'].splitlines()
            if detected and compact(detected[-1]) == '⠤'*28:
                detected.pop()
            if check_rows:
                # A compact comparison alone would miss a shifted row,
                # dropped word space or misplaced cell across a line break.
                rows = [row.rstrip('⠀') for row in detected]
                same_rows = rows == case['braille'].splitlines()
                print(name, 'exact cell rows except right padding', same_rows, flush=True)
                passed &= same_rows
            ce = bench.lev(cells, compact(''.join(detected)))
            te = bench.lev(text, compact(result['shown']))
            grade = result.get('grade')
            exact = result['shown'] == case['text']
            print(name, 'grade', grade, 'rejected', result['unrecoverable'],
                  'cell edits', f'{ce}/{len(cells)}', 'Thai edits', f'{te}/{len(text)}',
                  'exact with layout', exact, result['ms'], 'ms', flush=True)
            passed &= not result['unrecoverable'] and str(grade) == '2' and ce == te == 0 and exact
    finally:
        proc.terminate()
        proc.wait()
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--html', type=Path, default=HERE.parent/'thai_braille_studio.html')
    parser.add_argument('--render-only', action='store_true')
    parser.add_argument('--punched', action='store_true')
    parser.add_argument('--louis', type=Path, nargs=2, metavar=('LIBRARY', 'TABLES'))
    args = parser.parse_args()
    if args.render_only and not args.out:
        parser.error('--render-only requires --out')
    cases = json.loads((HERE/'grade2-worksheets.json').read_text(encoding='utf8'))
    if args.louis:
        sys.path.insert(0, str(HERE.parent/'scripts'))
        from build_thai_grade2 import translator
        encode = translator(*args.louis)
        for case in cases:
            rows = case['text'].splitlines()
            if '\n'.join(map(encode, rows)) != case['braille']:
                raise ValueError(f"Liblouis mismatch in {case['name']}")
            print(case['name'], 'verified', len(rows), 'rows, differing from Grade 1 on',
                  sum(encode(row, 1) != encode(row) for row in rows))
    with TemporaryDirectory() as tmp:
        folder = args.out or Path(tmp)
        folder.mkdir(parents=True, exist_ok=True)
        views = []
        for case in cases:
            name = case['name']
            jpeg = render(case, args.punched)
            (folder/(name+'.jpg')).write_bytes(jpeg)
            views.append(case)
            if args.punched:
                crop = name+'-crop'
                (folder/(crop+'.png')).write_bytes(screenshot(jpeg, name))
                views.append(dict(case, name=crop, ext='.png'))
            (folder/(name+'.txt')).write_text(case['text'], encoding='utf8')
            (folder/(name+'.braille.txt')).write_text(case['braille'], encoding='utf8')
        if not args.render_only and not scan(views, folder, args.html.resolve(), args.punched):
            raise SystemExit(1)


if __name__ == '__main__':
    main()
