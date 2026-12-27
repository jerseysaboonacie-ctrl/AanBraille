"""Build the self-contained Thai contraction lexicon from forward translations.

Use Liblouis 3.40.0 and PyThaiNLP word lists. No evaluation pages or fixtures
are used here. See data/grade2/README.md for inputs and regeneration.
"""
import argparse
import base64
from collections import Counter
import ctypes as ct
import hashlib
import json
from pathlib import Path
import re

HASHES = {
    'syllables_th.txt': '583db4f1e1244619f4963144b12c610618e44b64b8b7fd04daf753bf9eead412',
    'tnc_freq.txt': '554984d62e8735e2705bb30b06096d5710d0c9011e340ab717134e10d6dd0dda',
    'ttc_freq.txt': 'add82083660baa939f2103f1dfde74f6de90ce48e7fb94965d55fc785121dc89',
    'words_th.txt': '35f65d43ea83b5b981134d5edc3b9afcb64b4ba96146900fc4d312f2940c3265',
    'th-g2.ctb': 'b9c4d5f920f940ead12a0d4dc7269bd17ac793cfde21fa2bdc2c1226103a9b7c'
}


def lines(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != HASHES[path.name]:
        raise ValueError(f'Unrecognized source file {path}')
    return raw.decode('utf-8-sig').splitlines()


def translator(libfile, tables):
    lib = ct.CDLL(str(libfile.resolve()))
    lib.lou_version.restype = ct.c_char_p
    if lib.lou_version() != b'3.40.0':
        raise ValueError('Expected Liblouis 3.40.0')
    wide = {2: ct.c_uint16, 4: ct.c_uint32}[lib.lou_charSize()]
    refs = {n: str((tables / ('th-g2.ctb' if n == 2 else 'th-g1.utb')).resolve()).encode() for n in [1,2]}

    def encode(word, grade=2):
        n = ct.c_int(len(word))
        source = (wide * n.value)(*map(ord, word))
        m = ct.c_int(1024)
        out = (wide * m.value)()
        if not lib.lou_translateString(refs[grade], source, ct.byref(n), out, ct.byref(m), None, None, 4 | 64):
            raise ValueError(word)
        if n.value != len(word) or m.value >= 1024:
            raise ValueError('Truncated: ' + word)
        return ''.join(map(chr, out[:m.value]))
    return encode


def contractions(table):
    # Include lexical overrides, plus whole phrases surrounded by virtual
    # start/end markers. Some multi-pass rules only name the phrase in a comment.
    fixed, phrases = set(), {}
    for rule in lines(table):
        rule = re.sub(r'\\x(0[eE][0-9a-fA-F]{2})', lambda m: chr(int(m[1],16)), rule)
        body, _, comment = rule.partition('#')
        match = re.match(r'noback\s+(?:always|context)\s+"?([ก-๎]+)"?', body)
        word = match[1] if match else ''
        bounded = re.search(r'123456a-0-([1-6-]+)-0-123456b\s*$', body)
        if bounded:
            word = word or comment.strip().split()[0]
            word = re.sub('([่-๋])ั',r'ั\1',word)
            cells = ''.join(chr(0x2800 + sum(1 << (int(d)-1) for d in group))
                            for group in bounded[1].split('-'))
            phrases[cells] = word
        elif word:
            fixed.add(word)
    return fixed, phrases


def build(encode, tables, corpus):
    freq = Counter()
    for name, weight in [('tnc_freq.txt',1), ('ttc_freq.txt',8)]:
        for line in lines(corpus / name):
            word, value = line.rsplit('\t', 1)
            freq[word] += int(value) * weight
    fixed, phrases = contractions(tables / 'th-g2.ctb')
    vocab = set(lines(corpus / 'words_th.txt')) | {w for w,n in freq.items() if n >= 30}
    syllables = set(lines(corpus / 'syllables_th.txt'))
    # Productive syllables cover unseen words. Use only forms that actually
    # contract under the forward table and rank them below real vocabulary.
    forms = set()
    for c in 'กขคงจฉชซดตถทนบปผฝพฟมยรลวศสหอฮ':
        for end in 'าง ัง าน ัน าย อง'.split():
            for tone in ['', '่', '้', '๊', '๋']:
                forms.add(c + (end[0]+tone+end[1] if end.startswith('ั') else tone+end))
        for end in 'ิ่ง ิ้ง ้วง ้วน ้วย ้าม ้าว ัณฑ์ ัฒน์ ันทร์ ันธ์ ินทร์'.split():
            forms.add(c+end)
        for end in '็ก ็ง ็จ ็ด ็น ็บ ็ม ่ง ้ง ่น ้น'.split():
            forms.add('เ'+c+end)
    keys, uncontracted = {}, {}
    for word in sorted(vocab | syllables | forms | fixed):
        if not re.fullmatch(r'[ก-ฮเ-ไ][ก-๎]{1,19}', word):
            continue
        plain = encode(word,1)
        # Liblouis context rules may need a following character. Learn both
        # the end-of-input and continued forms, never the delimiter itself.
        variants = {encode(word), encode(word + ' ').rstrip('⠀')}
        rank = (22 if word in fixed else min(20, 2 + freq[word].bit_length()) if word in vocab
                else 1 if word in syllables else 0)
        for cells in variants:
            contracted = cells != plain
            if rank and contracted:
                uncontracted[plain] = rank
            if (not contracted and not rank) or not re.fullmatch('[⠁-⠿]{2,24}',cells):
                continue
            option = (rank, freq[word], contracted, word)
            if cells not in keys or option > keys[cells]:
                keys[cells] = option
    # Rank (bit 5 flags a contraction), six-dot masks, Thai codepoints.
    # The disjoint ranges let the reader load records without delimiters.
    packed = bytearray()
    for key,(rank,_,changed,word) in sorted(keys.items()):
        packed.append(rank + 32*changed)
        packed.extend(ord(c)-0x2800+64 for c in key)
        packed.extend(ord(c)-0x0e00+128 for c in word)
    # Records without Thai text are alternative Grade 1 parses only.
    for key, rank in sorted(uncontracted.items()):
        if re.fullmatch('[⠁-⠿]{2,24}',key):
            packed.append(rank)
            packed.extend(ord(c)-0x2800+64 for c in key)
    print('keys',len(keys),'changed',sum(v[2] for v in keys.values()),'bounded',len(phrases),'bytes',len(packed))
    return dict(phrases=phrases, words=base64.b64encode(packed).decode('ascii'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('library','tables','corpus','output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--embed', type=Path, help='Replace the index in a copy of the studio HTML')
    args = parser.parse_args()
    model = build(translator(args.library,args.tables), args.tables, args.corpus)
    encoded = json.dumps(model,ensure_ascii=False,separators=(',',':'))
    args.output.write_text(encoded, encoding='utf8')
    if args.embed:
        html = args.embed.read_text(encoding='utf8')
        updated, count = re.subn(r'(?m)^    const THAI_GRADE2 = .*;$',
                                 lambda _: '    const THAI_GRADE2 = ' + encoded + ';', html)
        if count != 1:
            raise ValueError('Expected exactly one embedded Thai Grade 2 index')
        args.embed.write_text(updated, encoding='utf8')
