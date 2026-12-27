#!/usr/bin/env bash
# For disposable CI emulators only. The proof contains the fresh-install UI.
set -euo pipefail
apk=${1:?Usage: smoke.sh path/to/AanBraille.apk}
app=io.github.jerseysaboonacie_ctrl.aanbraille
proof=${GITHUB_WORKSPACE:-"$PWD"}/android-proof
mkdir -p "$proof"
adb wait-for-device
[[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" == 1 ||
   "$(adb shell getprop ro.boot.qemu | tr -d '\r')" == 1 ]] || {
  echo 'Require a disposable Android emulator' >&2
  exit 1
}
adb shell svc wifi disable
adb shell svc data disable
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb install -r "$apk"
adb shell dumpsys package "$app" >"$proof/package.txt"
grep -F 'targetSdk=36' "$proof/package.txt"
if grep -Eq 'android.permission.(INTERNET|READ_MEDIA_IMAGES|READ_EXTERNAL_STORAGE|RECORD_AUDIO)' "$proof/package.txt"; then
  echo 'Unexpected permission in package' >&2
  exit 1
fi
adb shell wm user-rotation lock 0
trap 'adb shell wm user-rotation free' EXIT
adb shell am start -W -n "$app/.ReaderActivity" | tee "$proof/launch.txt"
grep -F 'Status: ok' "$proof/launch.txt"

capture() {
  local name=$1
  # UIAutomator can take a few seconds to expose a WebView's accessible text.
  for attempt in {1..8}; do
    sleep 2
    adb shell uiautomator dump "/sdcard/aan-$name.xml" >/dev/null || continue
    adb exec-out cat "/sdcard/aan-$name.xml" >"$proof/$name.xml" || continue
    if python3 - "$proof/$name.xml" "$app" <<'PY'
import sys
import xml.etree.ElementTree as ET
try:
    tree = ET.parse(sys.argv[1])
except ET.ParseError:
    sys.exit(1)  # The accessibility service can still be starting.
nodes = [n for n in tree.iter("node") if n.get("package") == sys.argv[2]]
labels = " ".join(n.get(k, "") for n in nodes for k in ("text", "content-desc"))
ready = any("WebView" in n.get("class", "") for n in nodes)
ready &= any(word in labels for word in ("เบรลล์", "Braille to Thai", "Read Braille"))
sys.exit(0 if ready else 1)
PY
    then
      adb exec-out screencap -p >"$proof/$name.png"
      python3 - "$proof/$name.png" "$name" <<'PY' || continue
import struct
import sys
with open(sys.argv[1], "rb") as shot:
    assert shot.read(8) == b"\x89PNG\r\n\x1a\n"
    shot.seek(16)
    w, h = struct.unpack(">II", shot.read(8))
if (w > h) != (sys.argv[2] == "landscape"):
    sys.exit("Waiting for rotation: %s x %s, target %s" % (w, h, sys.argv[2]))
print("Display", w, "x", h)
PY
      adb shell pidof "$app"
      echo "PASS $name, offline reader controls visible"
      return 0
    fi
  done
  adb exec-out screencap -p >"$proof/$name-failed.png"
  echo "Reader controls or screen orientation not ready for $name" >&2
  return 1
}
capture portrait
# Verify a real second cold start before changing the device configuration.
adb shell am force-stop "$app"
adb shell am start -W -n "$app/.ReaderActivity" | tee "$proof/relaunch.txt"
grep -F 'Status: ok' "$proof/relaunch.txt"
capture relaunch
adb shell wm user-rotation lock 1
capture landscape
adb shell wm user-rotation lock 0
capture portrait-restored
python3 "$(dirname "$0")/check_translation.py" "$app" "$proof"
