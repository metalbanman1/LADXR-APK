# LADXR for Android

An Android app that runs the LADXR randomizer fully offline on the device.

It wraps the existing web UI (`../www`) in a WebView. The randomizer's Python code runs
inside the WebView with [Pyodide](https://pyodide.org) (the same way the website does),
but everything — the page, the Python sources, the Pyodide runtime and Pillow — is
bundled in the APK, so no internet connection is needed.

## Getting the APK

Every push builds the app with GitHub Actions (`.github/workflows/android-apk.yml`).
Open the workflow run on GitHub, download the `LADXR-apk` artifact, unzip it and install
`app-debug.apk` on the device (allow "install unknown apps" for your browser/file manager).

Using the app: tap **Select input ROM** and pick your Link's Awakening DX v1.0 (English)
`.gbc` file, choose your settings, tap **Randomize!**, then pick where to save the
generated ROM. The input ROM is remembered between launches.

Note: debug APKs built on different CI runs are signed with different keys, so Android
may refuse to install a new build over an old one. Uninstall the old app first, or add a
fixed signing config to `app/build.gradle`.

## Building locally

Requirements: JDK 17+, the Android SDK (e.g. via Android Studio, with `ANDROID_HOME` set
or a `local.properties` file), and Python 3.

```
cd android
./gradlew assembleDebug        # APK in app/build/outputs/apk/debug/
./gradlew installDebug         # build and install on a connected device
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
