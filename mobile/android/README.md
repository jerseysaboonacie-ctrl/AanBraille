# AanBraille for Android

The signed Android package and Google Play bundle include the [reader](../../release/index.html), its grade dictionaries and dot filter. Both target Android 16 (API 36) and require Android 8.0 (API 26) or later with a current Android System WebView. The reader works on first launch without an Internet connection. Installing the website separately creates a separate local store for lessons and examples.

- Use **เลือกรูปภาพ** to pick an image or open the camera control to photograph a page. Camera permission is requested when the reader asks for video. A denied permission leaves file selection available.
- Choose a downloaded Thai voice in Android’s text-to-speech settings before going offline. The native app offers voices that the installed TTS engine identifies as local. It does not use Azure or a browser network voice. Voice quality varies by device and TTS engine.
- BRF, CSV and JSON exports open Android’s document picker. Choose a local folder for private work. The system print service handles A4 worksheets.
- The app does not request Internet access. The privacy notice is available offline. Public help links open in the system browser only when tapped. Only copy, print or export work that you intend to share with the chosen service.
- The reader excludes local data from automatic backup and device transfer. On Android 13 or later it hides the recent-apps preview and marks copied content as sensitive to suppress clipboard previews. Clearing app storage deletes local work. Files you export separately remain in their chosen locations.
- Check each draft with the student before grading. Missing dots or ambiguous contractions can change the result.

## Build and sign

This build uses macOS, JDK 17, Python 3.9+ and curl. Set `JAVA_HOME` to the JDK home. Run the following commands from this folder after setting up a signing directory. The first build fetches pinned tools from Google Maven, AOSP and Google's [bundletool releases](https://github.com/google/bundletool/releases). Each download is checked against the SHA-256 in [build.py](build.py). Later builds can omit `--download`.

```sh
python3 build.py --download
cd build
shasum -a 256 -c AanBraille.apk.sha256 AanBraille.aab.sha256
```

The signing directory defaults to `~/.android/aanbraille`. Keep it outside Git, limit access to the owner (directory mode `0700`, files `0600`) and back it up securely. The signer uses a PKCS#12 key named `aanbraille` in `release.p12` with a single-line passphrase in `release.pass`. For a separate local build, choose a private directory with `--signing-dir`. Increment the manifest version code before publishing an update.

The build checks the APK signature using Android's APK Signature Scheme v2 and v3, checks four-byte alignment of the uncompressed resources table, verifies the embedded reader and prints the certificate fingerprint. The release signing certificate SHA-256 is `cc72637c995d4cbd8324ab9708e359459d6b03951e27021738216c968ddb1c23`.

Use `build/AanBraille.apk` for direct installation. Keep `build/AanBraille.aab` for Play Console. The build verifies its JAR signature, runs [bundletool](https://developer.android.com/tools/bundletool) validation, creates a temporary universal APK and compares its offline reader and bytecode with the originals. JAR signing timestamps can change the AAB checksum on rebuild.

## Google Play release checks

- To keep updates compatible with direct installs, enroll the existing app signing key through [Play App Signing](https://developer.android.com/studio/publish/app-signing). Verify the app signing certificate fingerprint before rolling out. Never check signing files into Git or upload them as workflow artifacts.
- Check the [privacy notice](https://jerseysaboonacie-ctrl.github.io/AanBraille/privacy.html) against the release. Complete the [Data safety form](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en) including a review of any user-initiated transfers. Declare the intended audience accurately and review [Families requirements](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en) if children are included.
- Test through Play on a device before release. Follow the [closed testing requirements](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en) applicable to the developer account. A validated bundle alone does not establish Play approval.

## Test

Run `python3 tools/test_bundle.py` from this folder with Python Playwright and Chrome. It compares packaged documents, opens the APK's HTML offline, exercises both grades and simulates Android message handling for speech, corrections, printing and exports. No student photo is needed.

Run `bash tools/smoke.sh build/AanBraille.apk` on a fresh, disposable Android 16 emulator with `adb` on the path. It disables Wi-Fi and mobile data, installs the signed APK and checks the reader's accessible text in portrait, landscape and after a restart. It rotates back to portrait, selects a built-in digital Braille example by touch and checks the full Thai sentence in the output. It saves fresh-install screenshots and diagnostics under `android-proof/` in the GitHub workspace or current directory. Use no student files on that emulator.

An Android device test is still needed to validate the native permission prompts, file chooser and installed speech engine. Recommended checks include a first launch in airplane mode, camera denial followed by file import, a fresh camera scan after allowing access, a full Grade 2 reading, a BRF round trip, a long spoken paragraph with Stop, a rotation, printing, and reopening a saved lesson.
