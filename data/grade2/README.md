# Thai Grade 2 reading data

Liblouis 3.40.0 declares its [Thai Grade 2 table](https://github.com/liblouis/liblouis/blob/v3.40.0/tables/th-g2.ctb) forward-only. The table takes Thai text and produces Braille. The studio uses a separate reverse reader. It compares exact cells against a dictionary of Grade 1 and Grade 2 spellings. Word frequency and coverage help choose between possible readings. Unrecognized spans go through the ordinary Thai reader. Short contractions may be identical to letters or punctuation. Always check a draft with the student.

The app stores the index in the HTML so it works without a network or a Liblouis installation. It does not learn from student files or upload images to build the index.

## Sources

- [th-g2.ctb](th-g2.ctb) is the upstream table. Copyright 2024, Thai braille fund and Foundation for the Blind in Thailand under the Royal Patronage of H.M. the Queen. The contraction data is distributed under [LGPL 2.1 or later](COPYING.LESSER). The complete upstream tables, including the dependencies for Thai and English, are in the [3.40.0 source](https://github.com/liblouis/liblouis/tree/v3.40.0/tables).
- The four [PyThaiNLP corpus files](https://github.com/PyThaiNLP/pythainlp/tree/main/pythainlp/corpus) used for vocabulary and frequencies are `words_th.txt`, `syllables_th.txt`, `tnc_freq.txt` and `ttc_freq.txt`. See [corpus credits and CC0 terms](https://github.com/PyThaiNLP/pythainlp/blob/main/pythainlp/corpus/corpus_license.md). The builder checks input file hashes.
- [th.yaml](th.yaml) is an unchanged copy of the [upstream tests](https://github.com/liblouis/liblouis/blob/v3.40.0/tests/braille-specs/th.yaml). Its authors and permission notice are in the file. The builder does not read this file.

## Rebuild and verify

Build Liblouis 3.40.0 for the local platform. Keep its full tables directory together. Put the four UTF-8 corpus files in a separate folder. From the repository root, use the following commands with the paths for that installation.

```sh
cp thai_braille_studio.html /tmp/studio-grade2.html
python3 scripts/build_thai_grade2.py --library /path/to/liblouis.dylib \
  --tables /path/to/liblouis-3.40.0/tables --corpus /path/to/corpus \
  --output /tmp/grade2.json --embed /tmp/studio-grade2.html
cmp /tmp/studio-grade2.html thai_braille_studio.html
node tests/test_thai_grade2.cjs /tmp/studio-grade2.html
```

The script encodes each word alone and before a space to cover context-dependent forms. It packs the six-dot cells, Thai text and rank for each entry. It also stores delimiter-sensitive phrase signs separately. This is a lexical model. It does not retrain the optical dot detector.

The Node check measures exact Thai letters ignoring whitespace on the forward test rows, including duplicates. The same cells can have multiple meanings. These checks use clean digital input and share the same underlying standard as the builder. They cannot measure classroom photo accuracy. The eight practice cases in `tests/grade2-pages.json` pair two original passages with both Liblouis encodings and include four more Grade 2 passages. Simulated camera images made from these cases guided development of the optical fallback. They are regression checks, and their scores should be reported separately from new classroom photographs.
