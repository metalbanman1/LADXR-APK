"""Seashell sensor: a sound plays when you enter a room with a seashell spot that has not been found.

Seashell spots are the hidden seashell locations (dug up, under bushes and rocks...), whatever the
randomizer put there. Finding one sets bit 6 of its room status (added to the pickup below), which
silences it; other items in the same room do not.
Rooms with a seashell spot are in a bitmap in bank $37
(overworld, indoor A, indoor B, color dungeon: 4 x 256 rooms). The check is called every frame from
the bank $3E main loop (multiworld.asm, SEASHELL_SENSOR) once no room transition is going on, and
runs once per room: after scrolling into it as well as after a warp.
"""
import binascii
from assembler import ASM
from locations.seashell import Seashell
import patches.controls

SENSOR_BANK = 0x37
SENSOR_ADDR = 0x7F00  # bank $37: free after the map notes code
LAST_ROOM = 0xDEB2  # WRAM, 2 bytes: the room checked last (map type + 1, room)
WAVE_SFX_SEASHELL = 0x01


def seashellRooms(item_list):
    """Rooms with a hidden seashell spot."""
    return {spot.room for spot in item_list if type(spot) is Seashell}


def addSeashellSensor(rom, item_list):
    table = bytearray(128)
    for room in seashellRooms(item_list):
        if 0 <= room < 0x400:
            table[room >> 3] |= 1 << (room & 7)

    code = ASM("""
        ld   d, $00             ; d = overworld, indoor A, indoor B, color dungeon
        ld   a, [$DBA5]         ; wIsIndoor
        and  a
        jr   z, gotMap
        inc  d
        ldh  a, [$FFF7]         ; hMapId
        cp   $FF
        jr   nz, notColor
        ld   d, $03
        jr   gotMap
    notColor:
        cp   $1A
        jr   nc, gotMap
        cp   $06
        jr   c, gotMap
        inc  d
    gotMap:
        ldh  a, [$FFF6]         ; hMapRoom
        ld   e, a
        ld   hl, $%(last)04X     ; once per room
        ld   a, d
        inc  a
        cp   [hl]
        jr   nz, newRoom
        inc  hl
        ld   a, e
        cp   [hl]
        ret  z
        dec  hl
    newRoom:
        ld   a, d
        inc  a
        ldi  [hl], a
        ld   [hl], e
        ldh  a, [$FFF8]         ; hRoomStatus
        and  $40                ; seashell spot found (set by the seashell pickup, see below)
        ret  nz
        ld   a, e
        srl  a
        srl  a
        srl  a
        ld   c, a
        ld   a, d
        swap a
        add  a, a               ; d * 32
        add  a, c
        ld   c, a
        ld   b, $00
        ld   hl, table
        add  hl, bc
        ld   c, [hl]
        ld   a, e
        and  $07
        jr   z, test
    shift:
        srl  c
        dec  a
        jr   nz, shift
    test:
        bit  0, c
        ret  z
        ld   a, $%(sfx)02X
        ldh  [$FFF3], a         ; hWaveSfx
        ret
    table:
        db   %(table)s
    """ % {"last": LAST_ROOM, "sfx": WAVE_SFX_SEASHELL, "table": ", ".join("$%02X" % b for b in table)}, SENSOR_ADDR)
    code = binascii.unhexlify(code)
    start = SENSOR_ADDR - 0x4000
    bank = rom.banks[SENSOR_BANK]
    assert all(b == 0 for b in bank[start:start + len(code)]), "bank $37 space for the seashell sensor is not free"
    bank[start:start + len(code)] = code

    patches.controls.addFarCall37(rom)  # used by the main loop (patches/bank3e.asm/multiworld.asm)

    # The seashell spot's own flag: bit 6 of the room status (other items in the room only set bit 4).
    # Pickup of the secret seashell (patches.seashell.fixSeashell, bank 3 $6368): after "call
    # MarkRoomCompleted" hl still points at the room status.
    region = rom.banks[0x03][0x2368:0x237C]
    at = bytes(region).find(bytes.fromhex("CD2A51C90000"))
    assert at >= 0, "seashell pickup code not found"
    rom.patch(0x03, 0x2368 + at, "CD2A51C90000", "CD2A51CBF6C9")
