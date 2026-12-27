"""Tap the reader's own controls on the offline test emulator, with no JS bridge."""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path


def adb(*args):
    return subprocess.check_output(["adb", *map(str, args)], timeout=25)


def bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node.get("bounds"))))


def visible(label, match, tap=False):
    # WebView exposes offscreen controls with zero-height bounds. Swipe within
    # the viewport until the target is actually visible below the sticky header.
    for _ in range(8):
        time.sleep(1)
        adb("shell", "uiautomator", "dump", "/sdcard/reader.xml")
        data = adb("exec-out", "cat", "/sdcard/reader.xml")
        try:
            tree = ET.fromstring(data)
        except ET.ParseError:
            continue
        nodes = [n for n in tree.iter("node") if n.get("package") == app]
        web = next((n for n in nodes if n.get("class") == "android.webkit.WebView"), None)
        if web is None:
            continue
        left, top, right, bottom = bounds(web)
        h, x = bottom - top, (left + right) // 2
        for node in nodes:
            if not match(node):
                continue
            x1, y1, x2, y2 = bounds(node)
            if y2 - y1 > 10 and y1 > top + h * .14 and y2 < bottom - 4:
                (proof / (label + ".xml")).write_bytes(data)
                if tap:
                    adb("shell", "input", "tap", (x1 + x2) // 2, (y1 + y2) // 2)
                return
        adb("shell", "input", "swipe", x, top + 3*h//4, x, top + h//3, 520)
    (proof / (label + "-failed.png")).write_bytes(adb("exec-out", "screencap", "-p"))
    raise RuntimeError("Could not reach " + label)


if __name__ == "__main__":
    app, directory = sys.argv[1:]
    proof = Path(directory)
    visible("text-tab", lambda n: n.get("resource-id") == "tabB2TText", tap=True)
    visible("example", lambda n: n.get("clickable") == "true" and
            "สวัสดี" in n.get("text", ""), tap=True)
    expected = "สวัสดีครับ ยินดีที่ได้รู้จัก"
    visible("translation", lambda n: n.get("resource-id") == "mainResultDisplay" and
            n.get("text", "").strip() == expected)
    (proof / "translation.png").write_bytes(adb("exec-out", "screencap", "-p"))
    print("PASS offline digital Braille translation via touchscreen:", expected)
