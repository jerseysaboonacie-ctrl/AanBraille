# Thai Braille

[Open the Thai Braille Reader](https://jerseysaboonacie-ctrl.github.io/AanBraille/)

| Device | Install ThaiBraille |
|---|---|
| iPhone and iPad | [Open in Safari](https://jerseysaboonacie-ctrl.github.io/AanBraille/?install=ios). Tap **Share → Add to Home Screen**, turn on **Open as Web App** if shown, then tap **Add**. |
| Android phones and tablets | [Download the signed Android app](https://jerseysaboonacie-ctrl.github.io/AanBraille/download/AanBraille.apk) for Android 8.0 or later with an updated System WebView, or [install the web app in Chrome](https://jerseysaboonacie-ctrl.github.io/AanBraille/?install=android). |

For an offline lesson, launch the web app from its icon once online and wait for **✓ พร้อมใช้ออฟไลน์ / Ready offline**. The Android APK already contains the reader. For offline narration, download a Thai voice in your device settings. Saved work and preferences stay in the app or browser where you created them.

The iPhone and iPad link installs the Home Screen web app. The separate [native iOS project](mobile/ios/) still requires Apple signing for distribution. The [Android build instructions](mobile/android/) include the signing certificate fingerprint. You can also [check the APK checksum](https://jerseysaboonacie-ctrl.github.io/AanBraille/download/AanBraille.apk.sha256).

Thai Braille helps teachers and volunteers read embossed Thai braille alongside their students. Take a photo of a page or open a BRF file to get a Thai draft. You can also type Thai to see the braille, look up individual characters, and practise decoding words.

The reader supports uncontracted Thai Braille (Grade 1) and contracted Thai Braille (Grade 2). Start with Auto. If the same dots have two possible readings, switch grades to compare them without scanning again. For a short Thai word that appears in English, select **Thai** in the language menu.

**Check the draft with the student before grading.** Shadows can hide dots, and a single missed dot can change a word or a number. The comparison tool lets you check a second photo taken with the light from another angle.

## Credits

- **เนวี่ / Navie** — Creator and lead engineer
- **Navin** — Co-developer

Thank you to the Bangkok School for the Blind, its principal, and the Thailand Association of the Blind for helping make this project possible.

## Run locally

From the repository folder, run this command with Python 3.

```sh
python3 serve_classroom.py --port 8000
```

Open [Thai Braille on this computer](http://127.0.0.1:8000/). Keep the terminal open while using the server. For offline use, wait for the offline indicator and test a reload without internet. You can also open [the standalone page](thai_braille_studio.html) directly.

## Try a real braille page

Download a photo and choose **เลือกรูปภาพ** in the reader. You can also import the dots detected in the same photo with **เปิดไฟล์เบรลล์ .brf**. Choose **เบรลล์ไทย** for both pages.

| Page | Photograph | Detected braille | Thai draft |
|---|---|---|---|
| 2 · Education and inclusion | [20261216_154908.jpg](examples/20261216_154908.jpg) | [thai.brf](examples/thai.brf) | [Read in Thai](examples/thai.txt) |
| 4 · Project activities | [20261216_163352.jpg](examples/20261216_163352.jpg) | [thai-page-4.brf](examples/thai-page-4.brf) | [Read in Thai](examples/thai-page-4.txt) |

[See the photos and sample readings side by side](examples/README.md). The drafts show what the reader produced and may contain mistakes.

For maths, try the [Nemeth](examples/nemeth.brf) and [UEB](examples/ueb.brf) practice files. Select the matching code when importing each one.

## Student privacy

Photo recognition and translation run on the device. Narration starts in **Offline only** mode and uses an installed voice. Open **เสียงอ่าน** and choose **ทดลองฟัง** to test it. Keep **Offline only** checked for private work. If you turn it off and select an online voice, the browser’s speech provider or Microsoft Azure can receive the text you play. Saved samples can contain identifying details. Only save material you have permission to keep.

See the [classroom guide](CLASSROOM_TOOLS.md) for supported formats, speech, offline use, local storage and testing. Its example commands use a virtual environment in the parent directory. You can use your own Python interpreter instead.

## Repository layout

- `release/` contains the browser app and offline files.
- `thai_braille_studio.html` is the same app as `release/index.html` in a standalone file.
- `serve_classroom.py` serves the app on this computer and handles optional speech requests.
- `tests/` includes checks for both grades, BRF, classroom features, Thai vowels, grid selection and the speech server. The browser checks use Google Chrome on macOS and the Python package `websocket-client`. The optional simulated worksheet tests also use NumPy and OpenCV.

The reader uses the [Liblouis uncontracted Thai table](https://github.com/liblouis/liblouis/blob/v3.40.0/tables/th-g0.utb) and [Grade 2 spelling data](data/grade2/README.md). The app’s **About & Technology** section includes the project credits.
