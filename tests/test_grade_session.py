"""Exercise Thai grades together in one Studio tab. Run with python tests/test_grade_session.py [HTML]."""
import json
import sys
from pathlib import Path

from run_studio_bench import open_studio

ROOT = Path(__file__).resolve().parents[1]
SESSION = r"""(async (pages, examples) => {
  const get = id => document.getElementById(id);
  const output = get('mainResultDisplay');
  const compact = text => text.replace(/\s/g, '');
  const equal = (name, actual, expected) => {
    if (actual !== expected) throw Error(name + ': ' + JSON.stringify({actual, expected}));
  };
  function check(name, text, grade, exact = false) {
    equal(name + ' display', output.textContent, readingText);
    equal(name + ' undecoded', /[\u2800-\u28ff…�]|\[\?\]/.test(readingText), false);
    if (grade) equal(name + ' grade', displayedThaiGrade, grade);
    if (exact) equal(name, readingText.trim(), text);
    else equal(name, compact(readingText), compact(text));
  }
  async function importPage(name, raw, text, grade, brf = unicodeBrailleToBrfAscii(raw), exact = false) {
    openBrfImport();
    const file = get('brfFileInput'), apply = get('brfApply');
    const transfer = new DataTransfer();
    transfer.items.add(new File([brf], name + '.brf'));
    file.files = transfer.files;
    file.dispatchEvent(new Event('change', {bubbles:true}));
    for (let i = 0; i < 100 && apply.disabled; i++) await new Promise(r => setTimeout(r, 10));
    if (apply.disabled) throw Error(name + ': ' + get('brfStatus').textContent);
    apply.click();
    equal(name + ' cells', get('mainInputTextarea').value, raw);
    check(name, text, grade, exact);
    const create = URL.createObjectURL, click = HTMLAnchorElement.prototype.click;
    let download;
    try {
      URL.createObjectURL = blob => { download = blob; return 'blob:session-test'; };
      HTMLAnchorElement.prototype.click = () => {};
      get('btnExportBrf').click();
      equal(name + ' ASCII byte count', download?.size, brf.length);
      equal(name + ' export', await download.text(), brf);
    } finally {
      URL.createObjectURL = create;
      HTMLAnchorElement.prototype.click = click;
    }
  }
  for (const p of pages) {
    p.raw = p.braille.match(new RegExp('.{1,' + (p.width || 26) + '}', 'g')).join('\n');
  }
  const first = pages.filter(p => p.grade === 1), second = pages.filter(p => p.grade === 2);
  equal('grade 1 fixture count', first.length, 2);
  equal('grade 2 fixture count', second.length, 6);
  for (const [i, page] of second.entries()) {
    const plain = first[i % first.length];
    await importPage('grade1-' + i, plain.raw, plain.text, 1);
    await importPage('grade2-' + i, page.raw, page.text, 2);
  }
  const a = first[0], b = second[1];
  await importPage('mixed', a.raw + '\f' + b.raw, a.text + '\n' + b.text, 'mixed');
  equal('per-page indication', get('gradeNote').textContent.includes('หน้า 2 ระดับ 2'), true);
  setAppLanguage('en');
  equal('English result', get('outputDetectedLangPill').textContent.includes('Grades 1 and 2'), true);
  equal('English page number', get('gradeNote').textContent.includes('Page 2 Grade 2'), true);
  setAppLanguage('th');
  equal('paragraph switch visible', get('wrapOption').hidden, false);
  get('joinWrappedLines').click();
  equal('physical lines', readingText.includes('\n'), true);
  get('joinWrappedLines').click();
  check('rejoined', a.text + '\n' + b.text, 'mixed');
  await importPage('punctuation', '⠰⠇', 'ฯลฯ', 1);
  await importPage('ambiguous', '⠬', 'ช', 1);
  equal('explain ambiguity', get('gradeNote').textContent.includes('เช่นนี้'), true);
  equal('withhold automatic grade claim', get('outputDetectedLangPill').textContent.includes('ไม่ชัดเจน'), true);
  equal('short text has no wrap control', get('wrapOption').hidden, true);
  setThaiGrade('2');
  check('forced', 'เช่นนี้', 2);
  equal('show manual choice', get('outputDetectedLangPill').textContent.includes('เลือกเอง'), true);
  setThaiGrade('auto');
  check('restored', 'ช', 1);
  const worksheet = '⠼⠁⠲⠀⠯⠧⠝\n⠀⠀⠛⠲⠀⠯⠧⠝\n⠀⠀⠅⠲⠀⠯⠧⠝\n'+'⠤'.repeat(20);
  const dot = worksheet.indexOf('⠯',worksheet.indexOf('⠛⠲'));
  const mask = worksheet.replace(/[⠁-⠿]/g,'⠀');
  applyObrBrailleToStudio(worksheet,'th',{reflow:'th',weakDots:mask.slice(0,dot)+'⠁'+mask.slice(dot+1)});
  check('worksheet', '1. ปัจจุบันนี้\nก. ปัจจุบันนี้\nข. ปัจจุบันนี้', 2, true);
  equal('one word flagged',output.querySelectorAll('mark.scan-check').length,1);
  equal('flag position',output.querySelector('mark.scan-check').textContent,'ปัจจุบันนี้');
  equal('source line number',get('gradeNote').textContent.includes('บรรทัดที่ 2'),true);
  equal('original worksheet cells retained',get('mainInputTextarea').value,worksheet);
  const faint = '⠯⠧⠝⠀⠙⠡⠲⠰⠛';
  applyObrBrailleToStudio(faint,'th',{reflow:'th',weakDots:'⠀⠀⠀⠀⠀⠁⠀⠀⠀'});
  check('weak dot review', 'ปัจจุบันนี้ ด้วยกัน', 2, true);
  equal('visible weak dot review', get('photoDotReview').hidden, false);
  get('photoDotToggle').click();
  equal('literal',readingText.includes('ดา้'),true);
  get('photoDotToggle').click();
  check('suggestion restored', 'ปัจจุบันนี้ ด้วยกัน', 2, true);
  equal('raw dots preserved',get('mainInputTextarea').value,faint);
  setThaiGrade('2');
  setBrailleDecodeLang('auto');
  equal('return to full auto',get('thaiGradeSelect').value,'auto');
  setThaiGrade('1');
  const canvas = document.createElement('canvas');
  canvas.dataset.sampleBraille = b.braille;
  const preview = readCameraPage(canvas);
  equal('camera uses independent grade',preview.grade,2);
  equal('preview matches second document',compact(preview.thaiResult),compact(b.text));
  equal('unchanged on cancel',thaiGradeMode,'1');
  equal('retain previous cells on cancel', get('mainInputTextarea').value, faint);
  clearMainInput();
  get('btnModeThaiToBraille').click();
  const thai = get('thaiInputTextarea');
  thai.value = 'สวัสดี';
  thai.dispatchEvent(new Event('input', {bubbles:true}));
  equal('Thai typing', output.dataset.braille, '⠎⠺⠜⠎⠙⠆');
  get('btnModeBrailleToThai').click();
  for (const [name, brf, text] of examples) {
    await importPage(name, decodeBrf(brf, true), text, 1, brf, true);
  }
  return 'PASS single tab, 8 wrapped fixtures, mixed BRF, punctuation, grade override, typing, exports, ' +
    examples.length + ' exact Thai example transcripts';
})"""


if __name__ == '__main__':
    pages = json.loads((ROOT / 'tests/grade2-pages.json').read_text(encoding='utf-8'))
    directory = ROOT / 'examples'
    if not (directory / 'thai.txt').exists():
        directory = ROOT.parent / 'thai-braille/examples'
    examples = [(p.stem, p.read_bytes().decode('ascii'), p.with_suffix('.txt').read_text(encoding='utf-8').strip())
                for p in sorted(directory.glob('thai*.brf'))]
    proc, cdp = open_studio(sys.argv[1] if len(sys.argv) > 1 else str(ROOT / 'thai_braille_studio.html'))
    try:
        print(cdp.eval(f'{SESSION}({json.dumps(pages)}, {json.dumps(examples)})'))
    finally:
        proc.terminate()
        proc.wait()
