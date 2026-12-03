# LADXR for Android

An Android app that runs the LADXR randomizer fully offline on the device.

It wraps the existing web UI (`../www`) in a WebView. The randomizer's Python code runs
inside the WebView with [Pyodide](https://pyodide.org) (the same way the website does),
but everything — the page, the Python sources, the Pyodide runtime and Pillow — is
bundled in the APK, so no internet connection is needed.

## Getting the APK

The easiest way: the repository's **Releases** page has `LADXR.apk` and the RetroArch core
for each version. To make a release: Actions tab → **Release** → **Run workflow**, enter a
version like `v1.2.0` (or push a tag with that name), see `.github/workflows/release.yml`.

Every push also builds the app:

Every push builds the app with GitHub Actions (`.github/workflows/android-apk.yml`).
Open the workflow run on GitHub, download the `LADXR-apk` artifact, unzip it and install
`LADXR.apk` on the device (allow "install unknown apps" for your browser/file manager).

Using the app: tap **Select input ROM** and pick your Link's Awakening DX v1.0 (English)
`.gbc` file, choose your settings and tap **Randomize!**. The input ROM is remembered
between launches.

Saving: the first time, the app asks whether to pick a folder (for example your emulator's
ROM folder) or save just this file. With a folder picked, every generated ROM and spoiler log
is saved there directly. The bar at the top of the page shows the folder and lets you change
it, or go back to asking each time.

## Signing

New versions only install over an installed app when both are signed with the same key.
CI signs `LADXR.apk` with the key in two repository secrets (Settings → Secrets and
variables → Actions → New repository secret):

* `LADXR_KEYSTORE_BASE64`: the PKCS12 keystore (key alias `ladxr`), base64 encoded
* `LADXR_KEYSTORE_PASSWORD`: its password (same for the key)

Without them the build still works, but is signed with a temporary debug key.
To sign a local build, set `LADXR_KEYSTORE_FILE` (path to the keystore) and
`LADXR_KEYSTORE_PASSWORD`, then run `./gradlew assembleRelease`.

Keep a backup of the keystore: if it's lost, the next app has to be installed after
uninstalling the old one.

## Building locally

Requirements: JDK 17+, the Android SDK (e.g. via Android Studio, with `ANDROID_HOME` set
or a `local.properties` file), and Python 3.

```
cd android
./gradlew assembleRelease      # APK in app/build/outputs/apk/release/ (see Signing)
./gradlew assembleDebug        # debug APK in app/build/outputs/apk/debug/
```

Or open the `android/` folder in Android Studio.

## How it fits together

* `prepare_assets.py` — run automatically before each build. Generates
  `app/src/main/assets/web/` (git-ignored) from `../www`, packs the Python sources into
  `js/ladxr.tar.gz`, downloads Pyodide 0.23.0 (from npm) and Pillow (from the Pyodide
  CDN) into `.cache/` with hash checks, bundles mini.css, and rewrites the pages to use
  those local copies.
* `web-overlay/` — extra files copied over the web UI. `js/android-bridge.js` is injected
  into each page and sends downloads (`<a download>` links) to the app.
* `app/src/main/java/.../MainActivity.java` — the WebView: serves the assets at
  `https://appassets.androidplatform.net/`, opens the system file picker for file inputs,
  saves downloads with the system "save as" dialog, and opens external links in the browser.

Changes to the randomizer (`../*.py`, `../logic`, `../patches`, ...) or to the web UI
(`../www`) are picked up by the next build with no changes needed here.
