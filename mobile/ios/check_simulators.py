"""Exercise one debug build on clean iPhone and iPad simulators, sequentially."""
import json
import os
from pathlib import Path
import plistlib
import struct
import subprocess
import sys
import time


def simctl(*args, timeout=60, **options):
    return subprocess.check_output(["xcrun", "simctl", *args], text=True,
                                   timeout=timeout, **options).strip()


def select_model(models, family):
    # Prefer sizes listed by App Store Connect. Ask CoreSimulator which types
    # its installed runtime supports instead of pinning an iOS point release.
    def rank(model):
        name = model["name"]
        if family == "iPhone":
            return ("Pro Max" in name, name)
        return ("Pro 13-inch" in name, "Pro" in name, name)

    candidates = [model for model in models if model["name"].startswith(family)]
    if not candidates:
        raise RuntimeError(f"No {family} simulator installed")
    return max(candidates, key=rank)


def capture(udid, bundle, mode, output):
    # Only a debug simulator build responds to this marker. No access to
    # camera, photo library, personal accounts or network is needed.
    env = dict(os.environ, SIMCTL_CHILD_THAIBRAILLE_CAPTURE=mode)
    print(f"Launching {output.name}", flush=True)
    simctl("launch", "--terminate-running-process", udid, bundle, env=env, timeout=150)
    container = Path(simctl("get_app_container", udid, bundle, "data"))
    marker = container / "Library" / "Caches" / f"reader-{mode}.txt"
    deadline = time.monotonic() + 120
    while not marker.exists():
        if time.monotonic() > deadline:
            simctl("io", udid, "screenshot", "--type=png", str(output.with_suffix(".timeout.png")))
            raise TimeoutError(f"Reader did not finish loading for {output.name}")
        time.sleep(0.25)
    if marker.read_text() != "ready":
        simctl("io", udid, "screenshot", "--type=png", str(output.with_suffix(".failed.png")))
        raise RuntimeError(f"Bundled app failed its {mode} checks")
    time.sleep(1.5)  # Settle WebKit scrolling and the launch animation.
    simctl("io", udid, "screenshot", "--type=png", str(output))
    with output.open("rb") as image:
        header = image.read(24)
    if not header.startswith(b"\x89PNG\r\n\x1a\n") or output.stat().st_size < 15000:
        raise RuntimeError(f"Missing or invalid capture {output.name}")
    w, h = struct.unpack(">II", header[16:24])
    print(f"PASS {output.name} {w}x{h}")


def main(app, destination):
    with (app / "Info.plist").open("rb") as info:
        bundle = plistlib.load(info)["CFBundleIdentifier"]
    destination.mkdir(parents=True, exist_ok=True)
    installed = json.loads(simctl("list", "--json"))
    platforms = [item for item in installed["runtimes"] if item["isAvailable"] and
                 item["identifier"].startswith("com.apple.CoreSimulator.SimRuntime.iOS-")]
    if not platforms:
        raise RuntimeError("Install an iOS runtime in Xcode")
    runtime = max(platforms, key=lambda r: tuple(map(int, r["version"].split("."))))
    models = runtime.get("supportedDeviceTypes")
    if not models:
        # Some simctl versions only expose the types on the devices themselves.
        models = [{"name": d["name"], "identifier": d["deviceTypeIdentifier"]}
                  for d in installed["devices"][runtime["identifier"]] if d["isAvailable"]]
    for family in ("iPhone", "iPad"):
        model = select_model(models, family)
        print(f"Starting {model['name']} on {runtime['name']}")
        udid = simctl("create", f"Reader-{family}", model["identifier"], runtime["identifier"])
        try:
            simctl("bootstatus", udid, "-b", timeout=300)
            # A cold CoreSimulator can finish SpringBoard boot before the
            # installer is responsive. Require a real install and bundle URL.
            print(f"Installing {bundle} on {family}", flush=True)
            simctl("install", udid, str(app), timeout=240)
            simctl("get_app_container", udid, bundle, "app", timeout=90)
            for mode in ("home", "translation"):
                capture(udid, bundle, mode, destination / f"{family}-{mode}.png")
        finally:
            # Never use shutdown all or touch pre-existing simulators.
            for action in ("shutdown", "delete"):
                subprocess.run(["xcrun", "simctl", action, udid], timeout=45, check=False)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: check_simulators.py /path/to/ThaiBraille.app /screenshots")
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
