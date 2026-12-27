# ThaiBraille for iPhone and iPad

For the Home Screen web app, [open the iOS installer in Safari](https://jerseysaboonacie-ctrl.github.io/AanBraille/?install=ios) and follow the instructions. The Xcode project in this directory is for building a separate native app. Signing and distribution are handled by the developer’s Apple account.

## Build from the repository

1. Open `mobile/ios/ThaiBraille.xcodeproj` in Xcode 26 or newer on macOS. Keep the repository’s `release/` directory in its original location.
2. Choose the shared **ThaiBraille** scheme and an iOS 16 or newer simulator, or select a connected iPhone or iPad. For a physical device, select your team under **Signing & Capabilities** and use a bundle identifier registered to that team.
3. Run the project. The native app packages the reader at build time, so it can open for the first time with no internet connection. Rebuild after changing the reader.

From the repository root, build and test on fresh simulators with an iOS runtime installed. The script creates and removes its own devices.

```sh
work="$(mktemp -d)"
xcodebuild -project mobile/ios/ThaiBraille.xcodeproj \
  -scheme ThaiBraille -configuration Debug \
  -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath "$work/DerivedData" \
  CODE_SIGNING_ALLOWED=NO build
python3 mobile/ios/check_simulators.py \
  "$work/DerivedData/Build/Products/Debug-iphonesimulator/ThaiBraille.app" \
  "$work/screenshots"
echo "$work/screenshots"
```

The **iOS simulator check** workflow repeats these steps on GitHub. It boots an iPhone and iPad in turn, checks the local reader, verifies sample Grade 1 and Grade 2 translations, then captures the home screen and a Grade 1 BRF result on each device. It uses public example text. No camera input is tested. Download **ios-simulator-screenshots** under **Artifacts** on the completed run within three days.

## Device checks before distribution

- Turn on Airplane Mode before first launch. Import the classroom BRF examples from Files, compare both Thai grade settings and try Gentle Learning. The native app has its own storage, separate from the Home Screen version.
- In Files, open an ASCII `.brf` or Unicode `.brl` document in ThaiBraille. Check its preview before applying it and confirm Cancel leaves the current translation intact.
- Open **เสียงอ่าน** and preview a Thai voice. Narration uses the reader’s on-device speech controls. Install a Thai voice in system settings before offline lessons.
- On a physical device, open a photo, capture a new page and compare a second photo. Check both granted and denied camera access. The photo picker is available when live video is unavailable.
- Export BRF and activity CSV files through the system share sheet. Open them in Files. Check printing from the worksheet button and confirm the print preview includes the worksheet.
- Rotate the device and try iPad Split View. Check that alerts, confirmation prompts and the share sheet can be dismissed.
- Inspect the app switcher for worksheet content. Verify the privacy guide opens offline and public links only open after tapping them.

The app loads the signed local reader using [WebKit’s local file API](https://developer.apple.com/documentation/webkit/wkwebview/loadfileurl(_:allowingreadaccessto:)). The website and native builds share the recognition and translation code. The native wrapper handles print, file exports and [camera permissions](https://developer.apple.com/documentation/webkit/wkuidelegate/webview(_:requestmediacapturepermissionfor:initiatedbyframe:type:decisionhandler:)). Native narration uses installed voices only.

## Before App Store submission

Check Apple’s [current SDK requirements](https://developer.apple.com/news/upcoming-requirements/) and [review guidelines](https://developer.apple.com/app-store/review/guidelines/). Review the signed archive’s privacy report against `PrivacyInfo.xcprivacy` and complete [App Privacy](https://developer.apple.com/app-store/app-privacy-details/) separately. Include public support and privacy URLs, the age rating and device screenshots in App Store Connect. In review notes, describe how to try Files import, on-device Braille conversion, camera scanning, AirPrint and export without an account. Verify on physical hardware before submission.
