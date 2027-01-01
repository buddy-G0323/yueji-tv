#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""悦己TV Android APK 构建脚本（不依赖 Gradle / Android Studio）。

依赖：
- JDK 17（javac / keytool）
- Android SDK：platforms/android-34/android.jar、build-tools/34.0.0（aapt2 / d8 / zipalign / apksigner.jar）

用法：
    python build_apk.py --jdk <JDK目录> --sdk <SDK目录>

未传参数时依次读取 JAVA_HOME / ANDROID_HOME，再回退到仓库外的 android-build/ 目录。
产物：dist/yueji-tv-android-v<versionName>.apk
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
DIST = HERE / "dist"
KEYSTORE = HERE / "keystore" / "yueji-tv.keystore"
KEY_ALIAS = "yueji"
KEY_PASS = "yueji2027"
VERSION_NAME = "0.1.0"


def find_dir(*cands):
    for c in cands:
        if c and Path(c).is_dir():
            return Path(c)
    return None


def locate(args):
    jdk = find_dir(
        args.jdk,
        os.environ.get("JAVA_HOME"),
        *sorted((HERE.parent.parent / "android-build").glob("jdk*"), reverse=True),
    )
    sdk = find_dir(
        args.sdk,
        os.environ.get("ANDROID_HOME"),
        os.environ.get("ANDROID_SDK_ROOT"),
        HERE.parent.parent / "android-build" / "sdk",
    )
    if not jdk:
        sys.exit("找不到 JDK：请用 --jdk 指定，或设置 JAVA_HOME")
    if not sdk:
        sys.exit("找不到 Android SDK：请用 --sdk 指定，或设置 ANDROID_HOME")
    return jdk, sdk


def run(cmd, **kw):
    print(">", " ".join(str(x) for x in cmd[:6]), ("..." if len(cmd) > 6 else ""), flush=True)
    r = subprocess.run(cmd, text=True, encoding="utf-8", errors="replace", capture_output=True, **kw)
    if r.returncode != 0:
        print(r.stdout[-4000:])
        print(r.stderr[-4000:], file=sys.stderr)
        sys.exit("命令失败（exit %d）：%s" % (r.returncode, cmd[0]))
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jdk", default=None)
    ap.add_argument("--sdk", default=None)
    ap.add_argument("--skip-sign", action="store_true")
    a = ap.parse_args()

    jdk, sdk = locate(a)
    java = jdk / "bin" / "java.exe"
    javac = jdk / "bin" / "javac.exe"
    keytool = jdk / "bin" / "keytool.exe"
    bt = sdk / "build-tools" / "34.0.0"
    android_jar = sdk / "platforms" / "android-34" / "android.jar"
    aapt2 = bt / "aapt2.exe"
    d8_jar = bt / "lib" / "d8.jar"
    apksigner_jar = bt / "lib" / "apksigner.jar"
    zipalign = bt / "zipalign.exe"
    for p in (java, javac, android_jar, aapt2, d8_jar, apksigner_jar, zipalign):
        if not p.exists():
            sys.exit("缺少构建组件：%s" % p)

    if BUILD.exists():
        shutil.rmtree(BUILD)
    BUILD.mkdir(parents=True)
    DIST.mkdir(exist_ok=True)

    # 1) 编译资源
    res_zip = BUILD / "res.zip"
    run([str(aapt2), "compile", "--dir", str(HERE / "res"), "-o", str(res_zip)])

    # 2) 链接资源 + 生成 R.java + 基础 APK
    gen = BUILD / "gen"
    base_apk = BUILD / "base.apk"
    run([str(aapt2), "link", "-o", str(base_apk), "-I", str(android_jar),
         "--manifest", str(HERE / "AndroidManifest.xml"), "-R", str(res_zip),
         "--java", str(gen), "--auto-add-overlay",
         "--min-sdk-version", "26", "--target-sdk-version", "34"])

    # 3) 编译 Java
    classes = BUILD / "classes"
    classes.mkdir()
    r_java = gen / "com" / "yueji" / "tv" / "R.java"
    run([str(javac), "-encoding", "UTF-8", "-source", "8", "-target", "8",
         "-Xlint:-options", "-classpath", str(android_jar), "-d", str(classes),
         str(HERE / "src" / "com" / "yueji" / "tv" / "MainActivity.java"), str(r_java)])

    # 4) d8 生成 dex
    dex_dir = BUILD / "dex"
    dex_dir.mkdir()
    class_files = sorted(str(p) for p in classes.rglob("*.class"))
    run([str(java), "-cp", str(d8_jar), "com.android.tools.r8.D8", "--release",
         "--lib", str(android_jar), "--min-api", "26", "--output", str(dex_dir)] + class_files)

    # 5) 把 classes.dex 放进 APK
    unsigned = BUILD / "app-unsigned.apk"
    with zipfile.ZipFile(base_apk) as zin, zipfile.ZipFile(unsigned, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if item.filename.startswith("META-INF/"):
                continue
            zout.writestr(item, zin.read(item.filename))
        zout.write(dex_dir / "classes.dex", "classes.dex")

    # 6) zipalign
    aligned = BUILD / "app-aligned.apk"
    run([str(zipalign), "-f", "-p", "4", str(unsigned), str(aligned)])

    out_apk = DIST / ("yueji-tv-android-v%s.apk" % VERSION_NAME)
    if a.skip_sign:
        shutil.copyfile(aligned, out_apk)
        print("已生成未签名 APK：", out_apk)
        return

    # 7) 签名（keystore 不存在则生成；密码仅用于自签名分发，公开在 README）
    KEYSTORE.parent.mkdir(exist_ok=True)
    if not KEYSTORE.exists():
        run([str(keytool), "-genkeypair", "-v", "-keystore", str(KEYSTORE),
             "-alias", KEY_ALIAS, "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
             "-storepass", KEY_PASS, "-keypass", KEY_PASS,
             "-dname", "CN=Yueji TV, OU=YuejiTV, O=YuejiTV, L=Tianjin, ST=Tianjin, C=CN"])
    run([str(java), "-jar", str(apksigner_jar), "sign", "--ks", str(KEYSTORE),
         "--ks-key-alias", KEY_ALIAS, "--ks-pass", "pass:" + KEY_PASS,
         "--key-pass", "pass:" + KEY_PASS, "--out", str(out_apk), str(aligned)])
    r = run([str(java), "-jar", str(apksigner_jar), "verify", "--verbose", "--print-certs", str(out_apk)])
    info = [ln for ln in r.stdout.splitlines() if ("Verified" in ln or "SHA-256" in ln)]
    print("\n".join(info))
    print("APK：%s  (%.2f MB)" % (out_apk, out_apk.stat().st_size / 1048576))


if __name__ == "__main__":
    main()
