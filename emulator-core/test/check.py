#!/usr/bin/env python3
"""Runs test/mlt_test.gbc in the core with various inputs and checks what the game reads.

WRAM layout written by the test ROM:
  [0] joypad ID after MLT_REQ, [1] joypad ID after one P15 pulse (changes only in 2-player mode),
  [2],[3] d-pad / buttons of the player selected after the pulse (player 2 when it works),
  [4],[5] d-pad / buttons of the next player (player 1).  Bits are active low: 0=Right/A 1=Left/B 2=Up/Select 3=Down/Start
"""
import subprocess, sys

harness, core, rom = sys.argv[1:4]
A, B, SELECT, START, UP, DOWN, LEFT, RIGHT, X, Y, L, R, L2, R2, L3, R3 = (
    1 << 8, 1 << 0, 1 << 2, 1 << 3, 1 << 4, 1 << 5, 1 << 6, 1 << 7, 1 << 9, 1 << 1, 1 << 10, 1 << 11, 1 << 12, 1 << 13, 1 << 14, 1 << 15)


def run(held, option="enabled"):
    out = subprocess.run([harness, core, rom, str(held), option], capture_output=True, text=True, check=True).stdout
    data = [int(x, 16) for x in out.split()]
    assert data[15] == 0xAA, "test ROM did not finish"
    return data


def low(*bits):
    """Expected active-low nibble with the given bit numbers pressed."""
    v = 0xF
    for b in bits:
        v &= ~(1 << b)
    return v


failures = 0
def check(name, got, expected):
    global failures
    ok = got == expected
    failures += not ok
    print(f"{'ok  ' if ok else 'FAIL'} {name}: got {[hex(x) for x in got]} expected {[hex(x) for x in expected]}")


check("no buttons", run(0)[:6], [0xF, 0xE, 0xF, 0xF, 0xF, 0xF])
check("X Y -> P2 A B, A -> P1 A", run(X | Y | A)[:6], [0xF, 0xE, 0xF, low(0, 1), 0xF, low(0)])
check("L R -> P2 Left Right", run(L | R)[:6], [0xF, 0xE, low(0, 1), 0xF, 0xF, 0xF])
check("L2 R2 -> P2 Up Down", run(L2 | R2)[:6], [0xF, 0xE, low(2, 3), 0xF, 0xF, 0xF])
check("L3 R3 -> P2 Select Start", run(L3 | R3)[:6], [0xF, 0xE, 0xF, low(2, 3), 0xF, 0xF])
check("P1 d-pad unaffected", run(UP | LEFT)[:6], [0xF, 0xE, 0xF, 0xF, low(1, 2), 0xF])
check("option disabled: single player", run(X | A, "disabled")[:6], [0xF, 0xF, 0xF, low(0), 0xF, low(0)])
sys.exit(1 if failures else 0)
