// Exercise low-contrast embossed dots without storing a student's photo.
// Run from the app directory with node tests/test_grade1_relief.cjs [html].
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2] || 'thai_braille_studio.html', 'utf8');
const app = {window: {addEventListener() {}}, document: {addEventListener() {}},
             URLSearchParams, TextEncoder, TextDecoder, performance, console};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/i)[1], app);

// A fresh page of six-dot writing. Suppress a dot of ภ and one of ฒ.
// In a separate negative control those dots are physically absent.
const words = ['การศึกษา', 'คุณภาพชีวิต', 'พัฒนาโอกาส', 'ประเทศไทย', 'การสอน'];
const lines = words.map(s => app.translateThaiToBraille(s).braille);
const targets = [[1, 5, 4], [2, 3, 2]];
function scan(contrast) {
  const w = 444, h = 300, gray = new Float32Array(w*h);
  for (let i = 0; i < gray.length; i++) gray[i] = 180 + Math.cos(i * 1.13);
  lines.forEach((line, k) => {
    Array.from(line).forEach((ch, j) => {
      for (let q = 0; q < 6; q++) {
        if (!(ch.charCodeAt(0) & (1 << q))) continue;
        const x = 30 + 29*j + 12*Math.floor(q/3), y = 32 + 48*k + 12*(q%3);
        const strength = targets.some(([a,b,c]) => k === a && j === b && q === c) ? contrast : 1;
        for (let v = -6; v <= 6; v++) for (let u = -6; u <= 6; u++) {
          gray[(y+v)*w+x+u] += strength * 30 * u * Math.exp(-(u*u+v*v)/10);
        }
      }
    });
  });
  const result = app.obrReadEmbossedLattice(gray, w, h, false);
  assert.ok(result, 'No lattice');
  return result.braille.split('\n').map(s => s.replace(/⠀+$/g,''));
}
const absent = lines.slice();
for (const [k,j,q] of targets) {
  const original = absent[k].charCodeAt(j);
  assert.ok(original & (1 << q));
  absent[k] = absent[k].slice(0,j) + String.fromCharCode(original & ~(1 << q)) + absent[k].slice(j+1);
}
assert.deepEqual(scan(1), lines);
assert.deepEqual(scan(0), absent);
assert.deepEqual(scan(0.16), lines);
console.log('PASS full contrast, absent dots, faint dots');
