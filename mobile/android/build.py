"""Build the public Android app using local JDK 17 and pinned open-source Android tools."""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parent
RELEASE = ROOT.parents[1] / "release"
MAVEN = "https://dl.google.com/dl/android/maven2/com/android/tools/"
TOOLS = {
    "android36.jar": ("https://android.googlesource.com/platform/prebuilts/sdk/+/refs/tags/android-16.0.0_r1/36/public/android.jar?format=TEXT",
                      "738e68485655e955b2703adfdd838f27b62a2f5fc4f95b2ad1be82ca3d7a9f46"),
    "bundletool.jar": ("https://github.com/google/bundletool/releases/download/1.18.3/bundletool-all-1.18.3.jar",
                       "a099cfa1543f55593bc2ed16a70a7c67fe54b1747bb7301f37fdfd6d91028e29"),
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
            if name == "android36.jar":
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
    replace("await navigator.clipboard.writeText(text);", "await window.aanCopy(text);")
    brf = html.index("      const blob = new Blob([brfAscii]")
    end = html.index("\n    }", brf)
    html = html[:brf] + "      window.aanSave(`thaibraille_worksheet_${Date.now()}.brf`, brfAscii);" + html[end:]
    export = html.index("    function classDownload(name, type, data) {")
    end = html.index("\n    }", export)
    html = html[:export] + "    function classDownload(name, type, data) {\n      window.aanSave(name, data);" + html[end:]
    bridge = (ROOT / "src" / "bridge.js").read_text(encoding="utf-8")
    return html.replace("<script>", "<script>\n" + bridge + "\n", 1).encode("utf-8")


def check_signing_dir(directory):
    private = directory.resolve(strict=True)
    if (private.is_relative_to(ROOT.parents[1]) or directory.is_symlink() or not private.is_dir()
            or any((parent/".git").exists() for parent in (private, *private.parents))):
        raise ValueError("Use a private signing directory outside the project")
    for path in (private, private/"release.pass", private/"release.p12"):
        stat = path.lstat()
        if stat.st_uid != os.getuid() or stat.st_mode & 0o077 or path.is_symlink():
            raise ValueError("Only the owner may access the signing files and their directory")
        if path != private and (not path.is_file() or stat.st_nlink != 1):
            raise ValueError("Signing files must be regular files without additional hard links")
    return private


def unsigned_zip(temp, reader):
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
                    reader if name == "assets/index.html" else base.read(name))
            apk.writestr(info, data)


def play_bundle(temp, jdk, tools, aapt, signing, reader):
    with ZipFile(temp/"proto.apk") as proto, ZipFile(temp/"base.zip", "w") as base:
        for name in sorted(proto.namelist()):
            target = "manifest/" + name if name == "AndroidManifest.xml" else name
            base.writestr(ZipInfo(target), proto.read(name), ZIP_DEFLATED)
        base.writestr(ZipInfo("dex/classes.dex"), (temp/"classes.dex").read_bytes(), ZIP_DEFLATED)
        base.writestr(ZipInfo("assets/index.html"), reader, ZIP_DEFLATED)
    bundletool = [jdk/"java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-jar", tools/"bundletool.jar"]
    unsigned = temp/"unsigned.aab"
    bundle = temp/"AanBraille.aab"
    run(*bundletool, "build-bundle", f"--modules={temp/'base.zip'}", f"--output={unsigned}")
    key = signing/"release.p12"
    password = signing/"release.pass"
    # Sign the upload bundle with the JAR format. Keep passphrases out of argv.
    signer = [jdk/"jarsigner", "-keystore", key, "-storetype", "PKCS12", "-storepass:file", password]
    run(*signer, "-signedjar", bundle, unsigned, "aanbraille")
    run(*signer, "-verify", "-strict", bundle, "aanbraille")
    run(*bundletool, "validate", f"--bundle={bundle}")
    with ZipFile(bundle) as archive:
        assert archive.testzip() is None
        assert archive.read("base/assets/index.html") == reader
        assert archive.read("base/dex/classes.dex") == (temp/"classes.dex").read_bytes()
    # Confirm Play's packaging tool can construct the installable from the
    # upload artifact, including both our offline document and native bridge.
    apkset = temp/"release.apks"
    run(*bundletool, "build-apks", f"--bundle={bundle}", f"--output={apkset}",
        "--mode=universal", f"--aapt2={aapt}", f"--ks={key}", "--ks-key-alias=aanbraille",
        f"--ks-pass=file:{password}", f"--key-pass=file:{password}")
    with ZipFile(apkset) as archive:
        universal = temp/"universal.apk"
        universal.write_bytes(archive.read("universal.apk"))
    with ZipFile(universal) as archive:
        assert archive.testzip() is None
        assert archive.read("assets/index.html") == reader
        assert archive.read("classes.dex") == (temp/"classes.dex").read_bytes()
    print("Verified assets and bytecode of universal APK generated from bundle")
    return bundle


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization so that artifact checks are active")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, default=ROOT/"build"/"tools")
    parser.add_argument("--download", action="store_true", help="Fetch only missing pinned Android build tools")
    parser.add_argument("--signing-dir", type=Path, default=Path.home()/".android"/"aanbraille")
    args = parser.parse_args()
    signing = check_signing_dir(args.signing_dir)
    tools = args.tools.resolve()
    dependencies(tools, args.download)
    platform = tools/"android36.jar"
    reader = packaged_reader()
    jdk = Path(os.environ["JAVA_HOME"])/"bin"
    out = ROOT/"build"
    out.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out) as work:
        temp = Path(work)
        aapt = temp/"aapt2"
        with ZipFile(tools/"aapt2.jar") as archive:
            aapt.write_bytes(archive.read("aapt2"))
        aapt.chmod(0o700)
        shutil.copytree(ROOT/"res", temp/"res")
        res = temp/"res"/"mipmap-xxxhdpi"
        res.mkdir(parents=True)
        (res/"launcher.png").write_bytes((RELEASE/"icon-192.png").read_bytes())
        run(aapt, "compile", "--dir", temp/"res", "-o", temp/"resources.zip")
        link = [aapt, "link", "-I", platform, "--manifest", ROOT/"AndroidManifest.xml"]
        run(*link, "-o", temp/"base.apk", temp/"resources.zip")
        run(*link, "--proto-format", "-o", temp/"proto.apk", temp/"resources.zip")
        run(jdk/"javac", "--release", "8", "-encoding", "UTF-8", "-classpath", platform,
            "-d", temp/"classes", ROOT/"src"/"ReaderActivity.java")
        run(jdk/"java", "-Xmx512m", "-XX:ActiveProcessorCount=2", "-cp", tools/"r8.jar",
            "com.android.tools.r8.D8", "--min-api", "26", "--release", "--lib", platform,
            "--output", temp, *sorted((temp/"classes").rglob("*.class")))
        unsigned_zip(temp, reader)
        apk = temp/"AanBraille.apk"
        run(jdk/"java", "-cp", tools/"apksig.jar", ROOT/"tools"/"Sign.java",
            signing, temp/"unsigned.apk", apk)
        with ZipFile(apk) as archive:
            assert archive.testzip() is None
            assert archive.read("assets/index.html") == reader
            r = archive.getinfo("resources.arsc")
            assert r.compress_type == ZIP_STORED and (r.header_offset+30+len(r.filename)+len(r.extra))%4 == 0
        run(aapt, "dump", "badging", apk)
        bundle = play_bundle(temp, jdk, tools, aapt, signing, reader)
        for artifact in (bundle, apk):
            sha = hashlib.sha256(artifact.read_bytes()).hexdigest()
            print(artifact.name, "SHA-256:", sha)
            artifact.replace(out/artifact.name)
            (out/(artifact.name+".sha256")).write_text(f"{sha}  {artifact.name}\n", encoding="ascii")


if __name__ == "__main__":
    main()
