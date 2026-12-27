"""Build the public Android app using local JDK 17 and pinned open-source Android tools."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parent
RELEASE = ROOT.parents[1] / "release"
MAVEN = "https://dl.google.com/dl/android/maven2/com/android/tools/"
TOOLS = {
    "android.jar": ("https://android.googlesource.com/platform/prebuilts/sdk/+/refs/heads/main/35/public/android.jar?format=TEXT",
                    "ee568219aa3754977207a8fd849fdbf3a299658dd26dd0907d39ca830587f8aa"),
    "aapt2.jar": (MAVEN + "build/aapt2/8.12.1-13700139/aapt2-8.12.1-13700139-osx.jar",
                  "6681f6661f9f10b26248e05747072d466a12341d86d44456ef124f1ec49ab381"),
    "r8.jar": (MAVEN + "r8/8.12.14/r8-8.12.14.jar",
               "2732a57f8c4f11ba02f223c97df91f122e483135d2991830ea5e14175c7d541a"),
    "apksig.jar": (MAVEN + "build/apksig/8.12.1/apksig-8.12.1.jar",
                   "c070ed1394629d74641aa0906f60b2ffa1ee77e6366a1f93437f59717b1aeb89"),
}


def run(*args):
    subprocess.run([str(x) for x in args], check=True)


def dependencies(tools, download):
    tools.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in TOOLS.items():
        path = tools / name
        if download and not path.exists():
            data = subprocess.check_output(["curl", "--proto", "=https", "--proto-redir", "=https",
                                            "-fsSL", "--max-time", "180", url])
            if name == "android.jar":
                data = base64.b64decode(data)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Rejected unexpected download " + name)
            path.write_bytes(data)
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Wrong tool hash " + name)


def packaged_reader():
    html = (RELEASE / "index.html").read_text(encoding="utf-8")
    if "appassets.androidplatform.net" not in html:
        raise ValueError("Reader needs the bundled-app offline mode")
    # Android already has the launcher icon and package metadata.
    html = "".join(line for line in html.splitlines(keepends=True)
                   if not line.strip().startswith(('<link rel="manifest"', '<link rel="apple-touch-icon"', '<link rel="icon"')))
    # Only platform integration changes here. Keep all translation, image
    # detection and grade selection inside the same browser release.
    def replace(old, new, count=1):
        nonlocal html
        if html.count(old) != count:
            raise ValueError("Android integration needs review for " + old)
        html = html.replace(old, new)
    replace("window.speechSynthesis", "window.AanSpeech", 5)
    replace("window.SpeechSynthesisUtterance", "window.AanUtterance")
    replace("new SpeechSynthesisUtterance(", "new AanUtterance(")
    replace("offline.disabled = !navigator.onLine;", "offline.disabled = true;")
    replace("!toolEl('offlineSpeech').checked && navigator.onLine", "false")
    replace("window.print();", "window.aanPrint();")
    brf = html.index("      const blob = new Blob([brfAscii]")
    end = html.index("\n    }", brf)
    html = html[:brf] + "      window.aanSave(`thaibraille_worksheet_${Date.now()}.brf`, brfAscii);" + html[end:]
    export = html.index("    function classDownload(name, type, data) {")
    end = html.index("\n    }", export)
    html = html[:export] + "    function classDownload(name, type, data) {\n      window.aanSave(name, data);" + html[end:]
    bridge = (ROOT / "src" / "bridge.js").read_text(encoding="utf-8")
    return html.replace("<script>", "<script>\n" + bridge + "\n", 1).encode("utf-8")


def unsigned_zip(temp):
    # A stored resources.arsc must start at a four-byte boundary on Android 11+.
    with ZipFile(temp/"base.apk") as base, ZipFile(temp/"unsigned.apk", "w") as apk:
        for name in sorted(base.namelist()) + ["classes.dex", "assets/index.html"]:
            info = ZipInfo(name)
            if name == "resources.arsc":
                info.compress_type = ZIP_STORED
                offset = apk.fp.tell() + 30 + len(name.encode())
                pad = -offset % 4
                if pad:
                    info.extra = b"\xff\xff" + pad.to_bytes(2, "little") + bytes(pad)
            else:
                info.compress_type = ZIP_DEFLATED
            data = ((temp/name).read_bytes() if name == "classes.dex" else
                    packaged_reader() if name == "assets/index.html" else base.read(name))
            apk.writestr(info, data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, default=ROOT/"build"/"tools")
    parser.add_argument("--download", action="store_true", help="Fetch only missing pinned Android build tools")
    parser.add_argument("--signing-dir", type=Path, default=Path.home()/".android"/"aanbraille")
    args = parser.parse_args()
    tools = args.tools.resolve()
    dependencies(tools, args.download)
    jdk = Path(os.environ["JAVA_HOME"])/"bin"
    out = ROOT/"build"
    out.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out) as work:
        temp = Path(work)
        aapt = temp/"aapt2"
        with ZipFile(tools/"aapt2.jar") as archive:
            aapt.write_bytes(archive.read("aapt2"))
        aapt.chmod(0o700)
        res = temp/"res"/"mipmap-xxxhdpi"
        res.mkdir(parents=True)
        (res/"launcher.png").write_bytes((RELEASE/"icon-192.png").read_bytes())
        run(aapt, "compile", "--dir", temp/"res", "-o", temp/"resources.zip")
        run(aapt, "link", "-I", tools/"android.jar", "--manifest", ROOT/"AndroidManifest.xml",
            "-o", temp/"base.apk", temp/"resources.zip")
        run(jdk/"javac", "--release", "8", "-encoding", "UTF-8", "-classpath", tools/"android.jar",
            "-d", temp/"classes", ROOT/"src"/"ReaderActivity.java")
        run(jdk/"java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", tools/"r8.jar",
            "com.android.tools.r8.D8", "--min-api", "26", "--release", "--lib", tools/"android.jar",
            "--output", temp, *sorted((temp/"classes").rglob("*.class")))
        unsigned_zip(temp)
        apk = temp/"AanBraille.apk"
        run(jdk/"java", "-cp", tools/"apksig.jar", ROOT/"tools"/"Sign.java",
            args.signing_dir, temp/"unsigned.apk", apk)
        with ZipFile(apk) as archive:
            assert archive.testzip() is None
            assert archive.read("assets/index.html") == packaged_reader()
            r = archive.getinfo("resources.arsc")
            assert r.compress_type == ZIP_STORED and (r.header_offset+30+len(r.filename)+len(r.extra))%4 == 0
        run(aapt, "dump", "badging", apk)
        sha = hashlib.sha256(apk.read_bytes()).hexdigest()
        print("APK SHA-256:", sha)
        apk.replace(out/apk.name)
        (out/"AanBraille.apk.sha256").write_text(sha + "  AanBraille.apk\n", encoding="ascii")


if __name__ == "__main__":
    main()
