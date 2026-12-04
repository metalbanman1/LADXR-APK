# SameBoy (Extra Buttons) — RetroArch core

A Game Boy only has 8 buttons, so a ROM cannot see the X/Y/L/R buttons of a modern
controller. This is the [SameBoy](https://github.com/LIJI32/SameBoy) RetroArch core with a
small patch (`sameboy-extra-buttons.patch`) that passes them through:

| Controller 1 | Reaches the game as player 2 |
|---|---|
| X | A |
| Y | B |
| L (L1) | Left |
| R (R1) | Right |
| L2 | Up |
| R2 | Down |
| L3 | Select |
| R3 | Start |

A game reads player 2 the same way it would on a Super Game Boy: it sends the SGB
`MLT_REQ` command, after which the joypad register alternates between the two players.
Normally only Super Game Boy mode supports that; this core also accepts `MLT_REQ` in
Game Boy and Game Boy Color mode, so games keep their full colors (and LADX its Color
Dungeon). Games that never send `MLT_REQ` behave exactly as on stock SameBoy.

The X/Y/L/R → A/B/Left/Right mapping matches Super Awakening, so its ROM works too.

The extra buttons can be switched off in RetroArch: Quick Menu → Core Options → Input →
Extra Buttons.

## Installing on Android (e.g. Anbernic RG405V)

Use RetroArch from retroarch.com (the Play Store version cannot install cores).

1. Download `sameboy_libretro_android.so` from a release to the device (for 32-bit RetroArch:
   `sameboy_libretro_android_armv7.zip`, unzipped).
2. RetroArch → Main Menu → Load Core → **Install or Restore a Core** → pick the file.
3. Load your ROM with the SameBoy core.
4. Leave X/Y/L/R/L2/R2 mapped to RetroPad X/Y/L/R/L2/R2 (the default).

Releases name the core like the official SameBoy core (`sameboy_libretro_android.so`), so
RetroArch's own SameBoy core info applies and it opens .gb/.gbc files without extra setup.
It replaces the official SameBoy core; Online Updater → Update Installed Cores would put the
official one back (install this one again afterwards). If you keep the build's own name
(`sameboy_extra_buttons_libretro_android.so`), RetroArch needs
`sameboy_extra_buttons_libretro.info` in its Core Info folder (Settings → Directory → Core Info).

## Building

```
emulator-core/build.sh all       # Linux core + tests + Android cores, into emulator-core/dist/
emulator-core/build.sh test      # Linux core + tests only
```

Needs git, make, clang, [RGBDS](https://rgbds.gbdev.io) and hexdump; the Android build
also needs the Android NDK (`ANDROID_NDK_HOME`, or an NDK under `ANDROID_HOME`).

`test/mlt_test.asm` is a tiny Game Boy Color ROM that sends `MLT_REQ` and records what it
reads from both players; `test/check.py` runs it through the core with different buttons
held, using the minimal libretro frontend in `test/harness.c`.

SameBoy is MIT licensed (see its repository); the patch is under the same license.
