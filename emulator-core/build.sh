#!/usr/bin/env bash
# Builds the "SameBoy (Extra Buttons)" RetroArch core: SameBoy with sameboy-extra-buttons.patch applied.
#
# Usage: emulator-core/build.sh [linux|android|test|all]   (default: all)
# Needs: git, make, clang, rgbds (rgbasm/rgblink/rgbfix/rgbgfx), hexdump;
#        for android: ANDROID_NDK_HOME (or ANDROID_HOME with an NDK installed).
# Output: emulator-core/dist/
set -euo pipefail

SAMEBOY_REPO=https://github.com/LIJI32/SameBoy
SAMEBOY_COMMIT=ea667ad79aa28409f034b1fd6da7304e1844750d

HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$HERE/build"
SRC="$WORK/SameBoy"
DIST="$HERE/dist"
what="${1:-all}"

fetch() {
    if [ ! -d "$SRC/.git" ]; then
        mkdir -p "$WORK"
        git init -q "$SRC"
        git -C "$SRC" remote add origin "$SAMEBOY_REPO"
    fi
    git -C "$SRC" fetch -q --depth 1 origin "$SAMEBOY_COMMIT"
    git -C "$SRC" checkout -q --force "$SAMEBOY_COMMIT"
    git -C "$SRC" clean -qfdx
    git -C "$SRC" apply "$HERE/sameboy-extra-buttons.patch"
}

bootroms() {
    # -j1: SameBoy's boot ROM tools race when built in parallel
    make -C "$SRC" bootroms -j1 >/dev/null 2>&1
    for f in "$SRC"/build/bin/BootROMs/*_boot.bin; do
        n=$(basename "$f" .bin)
        {
            echo "/* AUTO-GENERATED */"
            echo "const unsigned char $n[] = {"
            hexdump -v -e '/1 "0x%02x, "' "$f"
            echo "};"
            echo "const unsigned ${n}_length = sizeof($n);"
        } > "$SRC/libretro/$n.c"
    done
}

linux() {
    bootroms
    make -C "$SRC" libretro -j"$(nproc)" >/dev/null 2>&1
    mkdir -p "$DIST"
    cp "$SRC/build/bin/sameboy_libretro.so" "$DIST/sameboy_extra_buttons_libretro.so"
}

android() {
    local ndk="${ANDROID_NDK_HOME:-}"
    if [ -z "$ndk" ]; then
        ndk=$(ls -d "${ANDROID_HOME:-/opt/android-sdk}"/ndk/* 2>/dev/null | sort -V | tail -1)
    fi
    [ -x "$ndk/ndk-build" ] || { echo "Android NDK not found (set ANDROID_NDK_HOME)" >&2; exit 1; }
    bootroms
    (cd "$SRC/libretro/jni" && "$ndk/ndk-build" -j"$(nproc)" APP_ABI="arm64-v8a armeabi-v7a" APP_PLATFORM=android-21 >/dev/null)
    mkdir -p "$DIST"
    cp "$SRC/libretro/libs/arm64-v8a/libretro.so" "$DIST/sameboy_extra_buttons_libretro_android.so"
    cp "$SRC/libretro/libs/armeabi-v7a/libretro.so" "$DIST/sameboy_extra_buttons_libretro_android_armv7.so"
}

test_core() {
    local t="$HERE/test" out="$WORK/test"
    mkdir -p "$out"
    rgbasm -I "$t" -o "$out/mlt_test.o" "$t/mlt_test.asm"
    rgblink -o "$out/mlt_test.gbc" "$out/mlt_test.o"
    rgbfix -C -v -p 0 -t MLTTEST "$out/mlt_test.gbc"
    cc -O1 -Wall -I "$SRC/libretro" -o "$out/harness" "$t/harness.c" -ldl
    python3 "$t/check.py" "$out/harness" "$DIST/sameboy_extra_buttons_libretro.so" "$out/mlt_test.gbc"
}

fetch
case "$what" in
    linux) linux ;;
    android) android ;;
    test) linux; test_core ;;
    all) linux; test_core; android ;;
    *) echo "unknown target $what" >&2; exit 2 ;;
esac
ls -la "$DIST"
