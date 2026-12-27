// node tests/test_thai_grade2.cjs [release/index.html]
// Reverse checks against official *forward* examples. No image recognition here.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const app = {window:{addEventListener(){}}, document:{addEventListener(){},getElementById(){return null}},
  console, URLSearchParams, performance, atob, TextEncoder, TextDecoder};
const html = fs.readFileSync(process.argv[2] || 'thai_braille_studio.html', 'utf8');
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], app, {filename:'studio.js'});
const read = (cells,grade='auto',lang='th') => app.translateBrailleAuto(cells,lang,false,true,grade);
const compact = t => t.replace(/[\s⠀]/g,'');
const encode = text => app.translateThaiToBraille(text).braille;

// Shared spellings are not evidence of a contraction at the end of a word.
assert.equal(read('⠝⠡⠴⠾⠀⠴⠾').text, 'นาธ ธ');
assert.equal(read('⠗⠡⠬⠃⠝⠆⠝⠡⠴⠾').grade, 1);
assert.equal(read('⠗⠡⠬⠃⠝⠆⠝⠡⠴⠾','2').text, 'ราชินีนาธ');
assert.equal(read('⠴⠾⠥⠵').text, 'ทองคำ');
assert.equal(read('⠐⠎⠅⠴⠾⠕⠻').text, 'สังข์ทอง');

// A raised number sign can introduce a bounded run of lowered digits.
const photoText = b => app.readPhotoTranslation(b,'th','th');
assert.equal(photoText('⠼⠂⠆⠀⠼⠆⠲⠒⠢⠀⠠⠼⠆⠲⠒⠢').text,'12 2435 ๒๔๓๕');
assert.equal(photoText('⠼⠴⠂⠆⠒⠲⠢⠖⠶⠦⠔').text,'0123456789');
assert.equal(photoText('⠼⠁⠃⠲⠀⠼⠙⠑').text,'12. 45');
const marks = photoText('⠛'+'⠉'.repeat(10));
assert.ok(marks.unresolved && !marks.text.includes('ุุุ'));

for (const {braille,text} of require('./grade2-worksheets.json')) {
  for (const stop of ['','⠲','⠸⠲']) {
    const sheet = braille.replace(/^([⠛⠅⠥⠻])⠀/gm, '$1'+stop+'⠀');
    const raw = sheet.split('\n').map(s=>s.padEnd(28,'⠀')).join('\n')+
      '\n'+'⠤'.repeat(16)+'⠄⠄⠄⠀⠀'+'⠠'.repeat(7);
    const expected = text.replace(/^([กขคง]) /gm, stop ? '$1. ' : '$1 ');
    for (const orientation of ['normal','rot180','mirrorH','flipV']) {
      const captured = app.obrTransformBraille(raw,orientation,false);
      const oriented = app.obrResolveOrientation(captured,0,'auto','',true);
      assert.equal(oriented.braille,raw);
      const reading = photoText(oriented.braille);
      assert.equal(reading.grade,2);
      assert.equal(reading.unresolved,0);
      assert.equal(reading.text,expected);
    }
  }
}
const labels = photoText('⠼⠁⠲⠀⠯⠧⠝\n⠛⠲⠀⠯⠧⠝\n⠅⠲⠀⠯⠧⠝\n⠥⠢⠀⠯⠧⠝\n⠿⠲⠀⠯⠧⠝\n⠿⠲⠀⠯⠧⠝');
assert.equal(labels.text.split('\n')[3], 'ค. ปัจจุบันนี้');
assert.equal(labels.text.match(/\[ตรวจตัวเลือก\]/g).length,2);
assert.deepEqual([...labels.reviewLines],[4,5,6]);
assert.deepEqual(Array.from(labels.checks, m=>labels.text.slice(m.start,m.end)),
  ['ค.', '[ตรวจตัวเลือก]', '[ตรวจตัวเลือก]']);
const padded = '⠼⠁⠲⠀⠯⠧⠝\n⠀⠀⠛⠲⠀⠯⠧⠝\n⠀⠀⠅⠲⠀⠯⠧⠝';
const weakWorksheet = padded.replace(/[⠁-⠿]/g,'⠀');
const pos = padded.indexOf('⠯',padded.indexOf('⠛⠲'));
const flagged = app.readPhotoTranslation(padded,'th','th',weakWorksheet.slice(0,pos)+'⠁'+weakWorksheet.slice(pos+1));
assert.equal(flagged.text,photoText(padded).text);
assert.deepEqual(Array.from(flagged.checks,m=>flagged.text.slice(m.start,m.end)),['ปัจจุบันนี้']);
assert.deepEqual([...flagged.reviewLines],[2]);
console.log('PASS 3 worksheet texts × 3 label styles × 4 orientations, lowered numbers, dividers and review flags');

// The same cells can represent ธ or the join between a final ์ and ท.
// Exercise a complete compound, one faint extra dot and one undecidable
// choice. Keep these examples outside the production dictionary.
{
  const prefix=require('./grade2-worksheets.json')[0].braille;
  const clean=prefix+'\n⠛⠲⠀⠯⠧⠝\n⠅⠲⠀'+encode('โรงเรียนมหาดเล็กหลวง')+
    '\n⠥⠲⠀'+encode('สังข์ทอง')+'\n⠻⠲⠀⠝⠳⠏⠎⠟⠉⠛';
  const damaged=clean.replace('⠅⠴⠾⠕⠻','⠇⠴⠾⠕⠻');
  const faint=damaged.replace(/[⠁-⠿]/g,'⠀').split('');
  faint[damaged.lastIndexOf('⠇⠴⠾')]='⠂';
  const recovered=app.readPhotoTranslation(damaged,'th','th',faint.join(''));
  assert.equal(recovered.grade,2);
  assert.equal(recovered.text,photoText(clean).text);
  assert.equal(recovered.dotReview.word,'สังข์ทอง');
  assert.equal(recovered.unresolved,1);
  assert.ok(recovered.text.endsWith('ค. สังข์ทอง\nง. [อ่านไม่ชัด]'));
  assert.equal(recovered.unclear[0].printed,'นตผเสือุก');
  assert.ok(!photoText(damaged).text.includes('ค. สังข์ทอง'));
  assert.match(app.readPhotoTranslation(damaged,'th','th',faint.join(''),true).text,/ค\. สังลธอง/);
  assert.equal(photoText(clean.replace('⠅⠴⠾⠕⠻','⠅⠴⠾⠕⠻⠀⠀⠀⠀⠀⠀⠐')).text,photoText(clean).text);
  const partial=clean.replace('\n⠥⠲⠀'+encode('สังข์ทอง'),'⠠\n⠥⠲⠀'+encode('สังข์ทอง'));
  assert.ok(photoText(partial).text.includes('โรงเรียนมหาดเล็กหลวง…'));
  const fixed=partial.split('\n').map(row=>row.padEnd(32,'⠀')).join('\n');
  const doc=app.readBrailleDocument(fixed+'\f'+fixed,'th',true,true);
  assert.equal(doc.text.split('โรงเรียนมหาดเล็กหลวง').length,3);
  assert.ok(!doc.text.includes('[อ่านไม่ชัด]'));
  console.log('PASS worksheet boundaries, doubtful dot comparison, unclear choice, partial text and BRF');
}

for (const ch of 'กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮ') {
  assert.equal(read(encode(ch)).text,ch);
}
for (const text of ['1 + 2 = 3','x² + y² = z²','15 × 4 = 60','H₂O','CO₂','E = mc²','ข้อ1','123,456']) {
  for (const grade of ['1','2','auto']) assert.equal(read(encode(text),grade).text,text);
}
for (const [cells, text] of [['⠧⠼⠙⠡','บรรดา'],['⠧⠼⠚⠉','บรรจุ'],['⠧⠼⠚⠻','บรรจง'],['⠎⠼⠓⠡','สรรหา'],
    ['⠚⠜⠛⠗⠹⠼⠙⠃','จักรพรรดิ'],['⠯⠧⠝','ปัจจุบันนี้'],['⠬','เช่นนี้']]) {
  const r = read(cells,'2');
  assert.equal(r.text,text);
  assert.equal(r.breakdown.map(p=>p.braille).join(''),cells);
}
assert.equal(read('⠬').text,'ช');
for (const word of ['เธอ เห็น มด บน ใบไม้','ตัวอักษร ฃ และ ฅ','โรงเรียนของเรา มด ชก ชน บน เขียนคำ เธอ']) {
  const page = app.readPhotoTranslation(encode(word),'auto','th');
  assert.equal(page.grade,1);
  assert.equal(page.text,word);
}
for (const letter of 'ฃฅฉชดธบ') {
  const cells = encode(letter);
  const page = app.readPhotoTranslation(cells,'auto','th');
  assert.equal(page.gradeChoice.literal,letter);
  assert.equal(page.gradeChoice.expanded,read(cells,'2').text);
}
assert.equal(read('⠬⠀⠙','auto','auto').text,'ช ด');
assert.equal(read('⠬⠛⠀⠬⠝⠀⠬⠺').gradeChoice.expanded,'เช่นกัน');
assert.equal(read('⠰⠇').gradeChoice,undefined);
for (const cells of ['⠯⠧⠝', '⠀⠯⠧⠝⠀', ' ⠯⠧⠝ ']) {
  const result = app.translateBrailleAuto(cells,'auto');
  assert.equal(result.grade,2);
  assert.equal(result.text.trim(),'ปัจจุบันนี้');
}
assert.equal(app.translateBrailleAuto('⠹⠁⠽⠖','auto').text,'พะเยา');
for (const item of ['ฃ 1','ฅ 1','ธ 1']) assert.equal(read(encode(item)).text,item);
assert.equal(read('⠐⠣⠺⠻⠋⠇⠄⠧⠐⠜').text,'(วงเล็บ)');
assert.equal(read('⠐⠣⠓⠑⠇⠇⠕⠐⠜').text,'(hello)');
assert.ok(!read('⠼⠁⠃⠉⠯⠧⠝','2').text.includes('ปัจจุบันนี้'));
assert.equal(read('⠐⠣⠓⠑⠇⠇⠕⠐⠜⠀⠯⠧⠝','2').text,'(hello) ปัจจุบันนี้');
for (const {text,grade,braille,width=26} of require('./grade2-pages.json')) {
  const auto = read(braille,'auto','auto');
  assert.equal(auto.grade,grade);
  assert.equal(compact(auto.text),compact(text));
  assert.equal(auto.breakdown.map(p=>p.braille).join(''),braille);
  assert.equal(compact(read(braille,String(grade)).text),compact(text));
  const photo = app.readPhotoTranslation(braille.match(new RegExp('.{1,'+width+'}','g')).join('\n'),'auto','th');
  assert.equal(photo.grade,grade);
  assert.equal(compact(photo.text),compact(text));
  for (let width = 16; width <= 40; width++) {
    const raw = braille.match(new RegExp('.{1,'+width+'}','g')).join('\n');
    const doc = app.readBrailleDocument(raw,'auto',true);
    assert.equal(doc.grade,grade);
    assert.equal(compact(doc.text),compact(text),'width '+width+': '+doc.text);
    for (const transform of ['normal','rot180','mirrorH','flipV']) {
      const scanned = app.obrTransformBraille(raw,transform,false);
      const oriented = app.obrResolveOrientation(scanned,0,'auto','',true);
      assert.equal(oriented.braille,raw,transform+' at width '+width);
      const result = app.readPhotoTranslation(oriented.braille,oriented.lang,null);
      assert.equal(result.grade,grade);
      assert.equal(compact(result.text),compact(text));
    }
  }
}
// A weak mark alone must never change a valid word. A suspect reading
// requires the optical mask and stays available in the all-dots view.
const source = '⠯⠧⠝⠀⠙⠡⠲⠰⠛';
const mask = '⠀⠀⠀⠀⠀⠁⠀⠀⠀';
const literal = app.readPhotoTranslation(source,'th','th');
const review = app.readPhotoTranslation(source,'th','th',mask);
assert.equal(literal.dotReview,undefined);
assert.equal(review.dotReview.word,'ด้วย');
assert.equal(review.text,'ปัจจุบันนี้ ด้วยกัน');
assert.equal(app.readPhotoTranslation(source,'th','th',mask,true).text,literal.text);
assert.equal(app.readPhotoTranslation(source.replace('⠡','⠠'),'th','th',mask).dotReview,undefined);
console.log('PASS alphabet, math, numbers, รร, punctuation, ambiguous signs, weak dots and 8 paragraphs at 25 widths × 4 orientations');
const upstream = fs.readFileSync(__dirname+'/../data/grade2/th.yaml','utf8');
for (const g of ['1','2']) {
  const section = upstream.split('  __assert-match: th-g'+g+'.')[1].split('\ntable:')[0];
  const tests = section.split('\n').filter(l=>l.startsWith('  - ')).map(l=>JSON.parse(l.slice(4)));
  const scores = {manual:0,auto:0,fullAuto:0,grade1Only:0,regressions:0};
  assert.ok(tests.length > 200);
  for (const [thai,cells] of tests) {
    const expected = compact(thai);
    const hits = [read(cells,g),read(cells),read(cells,'auto','auto'),read(cells,'1')].map(r=>compact(r.text)===expected);
    for (const [i,k] of ['manual','auto','fullAuto','grade1Only'].entries()) scores[k] += hits[i];
    if (hits[3] && !hits[1]) scores.regressions++;
  }
  console.log('Liblouis forward G'+g+' read back (ignore whitespace), rows', tests.length,
    'distinct cell sequences',new Set(tests.map(t=>t[1])).size, JSON.stringify(scores));
}
