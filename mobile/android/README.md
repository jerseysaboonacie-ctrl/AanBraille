# AanBraille for Android

The signed APK bundles the [reader](../../release/index.html), its grade dictionaries and dot filter. A current Android System WebView is required. The minimum Android version is 8.0 (API 26). The APK works without an initial connection and does not request Internet access. Installing the website separately creates a separate local store for lessons and examples.

- Use **เลือกรูปภาพ** to pick an image or open the camera control to photograph a page. Camera permission is requested when the reader asks for video. A denied permission leaves file selection available.
- Choose a downloaded Thai voice in Android’s text-to-speech settings before going offline. The native app offers voices that the installed TTS engine identifies as local. It does not use Azure or a browser network voice. Voice quality varies by device and TTS engine.
- BRF, CSV and JSON exports open Android’s document picker. Choose a local folder for private work. The system print service handles A4 worksheets.
- Check each draft with the student before grading. Missing dots or ambiguous contractions can change the result.

## Build and sign

This build uses macOS, JDK 17, Python 3.9+ and curl. Set `JAVA_HOME` to the JDK home. Run the following commands from this folder. The first build fetches four pinned tools from Google Maven and AOSP. Each download is checked against the SHA-256 in [build.py](build.py). Later builds can omit `--download`.

```sh
python3 build.py --download
cd build
shasum -a 256 -c AanBraille.apk.sha256
```

The signing directory defaults to `~/.android/aanbraille`. An existing installation can be updated only with the same application ID and signing key. Keep the release keystore and passphrase protected outside version control and back them up securely. Increment the manifest version code before publishing an update. The signer uses a PKCS#12 key named `aanbraille` in `release.p12` with a single-line passphrase in `release.pass`. For a separate local build, choose a separate private directory with `--signing-dir`. A new key cannot update the published package.

The build checks the APK signature using Android's APK Signature Scheme v2 and v3, checks four-byte alignment of the uncompressed resources table, verifies the embedded reader and prints the certificate fingerprint. The release signing certificate SHA-256 is `cc72637c995d4cbd8324ab9708e359459d6b03951e27021738216c968ddb1c23`.

## Test

Run `python3 tools/test_bundle.py` from this folder with Python Playwright and Chrome. It opens the signed APK's HTML offline, exercises both grades and simulates Android message handling for speech, printing and exports. No student photo is needed.

An Android device test is still needed to validate the native permission prompts, file chooser and installed speech engine. Recommended checks include a first launch in airplane mode, camera denial followed by file import, a fresh camera scan after allowing access, a full Grade 2 reading, a BRF round trip, a long spoken paragraph with Stop, a rotation, printing, and reopening a saved lesson.
