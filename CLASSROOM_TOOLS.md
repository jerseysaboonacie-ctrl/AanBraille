# ThaiBraille classroom guide

## Read a student's file

1. Choose **เปิดไฟล์เบรลล์ .brf** or drag a BRF file onto the reader. For clipboard text, paste into the dialog. Tick ASCII BRF only if the typing tool exported Braille ASCII.
2. Check the preview. Select **เบรลล์ไทย** for automatic grade detection, **Nemeth** or **UEB** for a math sheet, or **Studio** for the app's own formula presets. Ask which code the notetaker used if uncertain.
3. Confirm and check the result with the student before marking. The selector beside the offline indicator lets you change the reading without changing any dots. Select **ข้อความทั่วไป** for the next ordinary page.

Try [page 2](examples/thai.brf) or [page 4](examples/thai-page-4.brf) in Thai mode. Both files contain cells detected in [these real photos](examples/README.md). The BRF files keep the photographed line breaks and blank cells. The photo reader joins wrapped lines into paragraphs. The separate [Nemeth](examples/nemeth.brf) and [UEB](examples/ueb.brf) practice files both start with 1+2 = 3.

The reader accepts six-dot [Braille ASCII](https://github.com/liblouis/liblouis/blob/master/tables/en-us-brf.dis) in .brf files and UTF-8 Unicode Braille in .brf, .brl or .txt files, up to 64 KiB. It preserves padding, line breaks and form feeds in the source. Export uses uppercase Braille ASCII and CRLF. Eight-dot cells cannot be exported as six-dot BRF. Use a notetaker's BRF export for proprietary file types.

## Read Thai Grade 1 or Grade 2

Start with **เบรลล์ไทย → อัตโนมัติ · ระดับ 1 หรือ 2**. The control above the input works for photos, pasted cells and BRF files. The result shows which grade the reader used. Choose **ระดับ 1 · ไม่ย่อ** for ordinary Thai Braille or **ระดับ 2 · อักษรย่อ** for contracted Thai. Switching grades keeps the original dots. A new photo starts in Auto after a previous page. To choose a grade before scanning, clear the previous page first.

For a BRF with page breaks, Auto checks each page separately. On fixed-width pages, **รวมบรรทัดเป็นย่อหน้า** joins wrapped lines before decoding so a line break can fall inside a word. Switch it off to inspect individual lines. BRF export keeps the original cells and page breaks.

If a faint mark creates an impossible Thai tone placement in Grade 2, the app may propose a reading without that dot. Check the line and cell shown in the warning. Use **แสดงผลอ่านที่นับทุกจุด** to compare. The original scan stays available.

The [offline Grade 2 dictionary](data/grade2/README.md) uses Liblouis spellings. Look for **อัตโนมัติ** when the reader chose the grade or **เลือกเอง** when you selected it. If the result says **ระดับไม่ชัดเจน**, the dots allow more than one reading. For instance, ⠬ can mean ช or เช่นนี้. The reader shows the Grade 1 draft and an alternative to check with the student. A page without distinctive contractions can read identically in both grades. Thai text entry still produces ordinary uncontracted Braille.

For a photo, keep the phone parallel to the sheet and light it from the side. If a hand or phone shadow obscures part of the page, retake it with the light moved to the other side. Check numbers and names carefully. The app cannot recover words from completely obscured dots.

## Math

For a photo, select the code **before scanning**. For a file, choose it in the import dialog. Use one complete expression per line. Choose plain text for normal Thai work. Some Thai letters and math signs share the same dots.

The supported subset covers arithmetic, comparisons, decimals, simple fractions, percent, parentheses, variables, numeric powers and square roots. The readers use [Nemeth 2022](https://www.brailleauthority.org/sites/default/files/2025-01/Nemeth_2022-2.pdf) and [UEB 2024, section 11](https://iceb.org/wp-content/uploads/2025/10/Rules-of-Unified-English-Braille-2024.pdf#page=209). For mixed Thai and Nemeth text in a file or manual entry, surround formulas with ⠸⠩ and ⠸⠱. The original Thai-to-Braille presets use Studio shorthand. In that shorthand / can mean either a fraction or division.

A [?] marks an expression the parser could not read. Check every formula, including ones without that marker. A missed dot can change one valid number into another. Advanced notation, stacked layouts across multiple lines and general mixed worksheets are outside this subset. For embossed math, prefer a direct BRF export. Two clean computer-rendered worksheets passed in testing, but all three simulated embossed worksheets were rejected. Real embossed math sheets and physical notetakers still need classroom testing.

## Use offline

Open **http://127.0.0.1:8000/** in the same browser you will use later. Wait for **✓ พร้อมใช้ออฟไลน์**. The service worker saves only the app, manifest and icons. Test a reload without internet before class. Browser storage can be cleared. Keep a copy of [the standalone HTML](thai_braille_studio.html) as a backup. Direct file opening supports local reading. Camera access, storage, clipboard and available voices depend on the browser. Use the photo picker if needed.

To restart the local app from this folder, run the following command in Terminal. Leave that terminal open. The server listens only on this Mac.

```sh
../.venv/bin/python -B serve_classroom.py --port 8000
```

## Listen in Thai

Open **เสียงอ่าน** and leave **ใช้เสียงในเครื่องเท่านั้น (ออฟไลน์)** checked. This is the default every time the page loads. Choose **ทดลองฟัง** to hear a short Thai sample at **0.9×**. Press **ฟังเสียง · ออฟไลน์** to hear your translation. You can change the speed and voice. This browser remembers those preferences.

The voice panel shows the name of the installed Thai voice. Auto prefers higher-quality local voices, including enhanced versions of Kanya. If no Thai voice appears, download one in the device’s speech settings while connected, then reopen the reader. Before class, turn off Wi-Fi and mobile data, reload the cached reader and try the sample. Offline mode never sends text to a voice service. If playback fails, it tries another installed voice for the current phrase.

To correct a pronunciation, enter one pair per line, such as `พ.ศ. = พุทธศักราช`, then choose **บันทึกคำอ่าน**. These replacements are saved in this browser and apply only to narration. Avoid names and private material. The voice can still mispronounce words.

### Optional online voices

Only with permission, uncheck **ใช้เสียงในเครื่องเท่านั้น (ออฟไลน์)** and select a browser network voice or enable Azure. Listen and Preview can then send text to that provider. Quiz hints, quick lookups and individual cells always use device voices. Rechecking the box, going offline or reloading clears the online selection.

The optional [Microsoft Azure Thai voices](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/language-support?tabs=tts) include Achara, Premwadee and Niwat. Achara is the first choice for online speech. It was among 15 voices in [Microsoft's listener tests](https://techcommunity.microsoft.com/blog/azure-ai-foundry-blog/neural-text-to-speech-extends-support-to-15-more-languages-with-state-of-the-art/1505911). Microsoft reports a group average above 4.1 out of 5 and gives no individual score for Achara.

Azure narration requires a Speech resource, region and key. Azure usage may incur charges. The local Python server sends escaped text to [Azure Speech REST](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech) at the selected speed. Keep the key out of HTML, Git, shared terminals and messages.

To try speech while the original server is running, use this additional command in macOS Terminal from the same folder. It reads the key without displaying it. Open **http://127.0.0.1:8001/**. Use port 8000 instead once that port is free. Different ports have separate browser storage.

```zsh
(
  read "AZURE_SPEECH_REGION?Azure Speech region, for example southeastasia: "
  read -s "AZURE_SPEECH_KEY?Azure Speech key (hidden): "
  echo
  export AZURE_SPEECH_REGION AZURE_SPEECH_KEY
  ../.venv/bin/python -B serve_classroom.py --port 8001
)
```

With Azure enabled, **ทดลองฟัง** sends the fixed preview sentence to Microsoft through the local server. **ฟังเสียง** sends the Thai reading. Photos, logs and saved samples are excluded. If the service fails, the app tries the device voice. If you lose connectivity during online playback, press Listen again to read offline. The automated tests simulate Azure responses. Listen to a sample with your class before using the voice for lessons.

## Diamond Challenge

**สถิติในเครื่อง** shows this browser's latest 2,000 events. Turn recording off, clear statistics or download the CSV there. It contains only input type, status and elapsed milliseconds. No filenames, dates, names, text, pictures or device identifiers are included. Nothing is sent to an analytics service.

- Photo time starts at accepted file selection or camera capture and ends when the result is populated, before browser paint. It includes image decoding. A comparison is a second attempt. Applying a camera result does not count twice.
- A draft is a reading for review. Draft rate does not measure correctness. The average uses only photo attempts that produced drafts. Failed, unreadable and cancelled attempts stay separate.
- Typing is grouped after a one-second pause. Timing measures the last translation in the group. BRF timing covers confirmed translation. Presets and demo cards are excluded.

**เก็บตัวอย่าง** is separate. Only save permitted, de-identified work. Edit a text copy or drag over private areas on the photo copy before confirming each sample. A new JPEG is created without the original file metadata. The page itself may still identify someone. Up to 20 selected samples are kept in this browser's IndexedDB and may be visible to other people using the same computer. Download or delete them separately in **สถิติในเครื่อง**. Clear the input after use. Deleting browser records does not delete files already downloaded.

## Verification

Run these from the project folder with a recent Node.js and Python. The browser tests use temporary Chrome profiles and simulated speech. No live Azure credentials are required.

```sh
node tests/test_thai_grade2.cjs release/index.html
../.venv/bin/python -B tests/test_speech_server.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_brf.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_classroom_tools.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_thai_vowel_order.py
CDP_PORT=9721 ../.venv/bin/python -B tests/test_grid_choice.py
```

The development build passed all 22 Gentle Learning checks, including 200 digital practice pages read as paragraphs. The quiz test now checks each answer format on a fresh question and verifies that submitting again earns no extra points. These checks use known cells. Photos can still have missing or extra dots.
