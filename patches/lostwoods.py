"""Lost Woods: room $70 of the Mysterious Woods becomes a + shaped clearing that loops until you walk
a secret route.

Leaving the clearing in any direction brings you back into it, unless the direction is the next step
of a random route. The last step is always up, into room $60. A wrong step starts the route over. At
the start of the route (also after a wrong step), going down leaves the woods normally (to room $80),
so routes never start with down.

The clearing is symmetric (the path is open at the same places on opposite sides), so looping back in
always puts Link on the path. To make it fit, the bottom right corner of room $60 and the top left
corner of room $71 become raised forest floor as well (no way into the clearing from $71 any more; the
rest of the woods stays reachable).

Modes: 'nohint' - no hint, but the compass sound plays after every correct step.
       'hints'  - no sounds at all; per seed one of: the book in the library (the page read with the
                  magnifying lens, after the egg route), an overworld owl statue, or a faded sign in the
                  clearing that shows only some of the steps.

The check is done where the game handles getting lost in the Mysterious Woods
(RoomTransitionPrepareHandler, 02:7A6D); that check moved into the stub as well.
"""
import binascii
from assembler import ASM
from roomEditor import RoomEditor
from utils import formatText
import hints

WOODS_ROOM = 0x70
DIRECTION_RIGHT, DIRECTION_LEFT, DIRECTION_UP, DIRECTION_DOWN = 0, 1, 2, 3
ARROW_NAMES = {DIRECTION_RIGHT: "<arrowR>", DIRECTION_LEFT: "<arrowL>", DIRECTION_UP: "<arrowU>", DIRECTION_DOWN: "<arrowD>"}
ARROW_BYTES = {DIRECTION_RIGHT: 0xF3, DIRECTION_LEFT: 0xF2, DIRECTION_UP: 0xF0, DIRECTION_DOWN: 0xF1}
MIN_STEPS, MAX_STEPS = 4, 10
STUB_ADDR = 0x7F00  # bank 2, free (the egg path stub is at $7E00)
PROGRESS = 0xDEB1   # WRAM, next to the map notes variables
SIGN_POS = (2, 3)   # in the left arm, the path stays open below it
SIGN_TEXT_ID = 0x14F  # unused phone text (patches.phone blanks it)
EGG_BOOK_TEXT_IDS = [0x217, 0x218, 0x219, 0x21A]
OVERWORLD_OWL_TEXT_IDS = hints.hint_text_ids[:9]

# The clearing, 10 x 8 tiles. Rows 0 and 7 continue the trees of rooms $60 and $80.
# $90 raised forest floor, $84/$85/$86/$87 its bottom/top/left/right edge, $8C/$8D/$8E corners,
# $29 $2A / $82 $83 a tree on the raised floor, $25 $26 / $27 $28 a tree, $04 path, $08/$44 flowers, $0A grass.
CLEARING = [
    [0x37, 0x82, 0x83, 0x87, 0x04, 0x04, 0x04, 0x04, 0x86, 0x90],
    [0x37, 0x90, 0x90, 0x87, 0x04, 0x08, 0x04, 0x04, 0x86, 0x90],
    [0x37, 0x84, 0x84, 0x8C, 0x04, 0x04, 0x04, 0x08, 0x8D, 0x84],
    [0x04, 0x04, 0x44, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04, 0x04],
    [0x04, 0x04, 0x04, 0x04, 0x04, 0x44, 0x04, 0x04, 0x08, 0x04],
    [0x85, 0x85, 0x85, 0x8E, 0x04, 0x04, 0x04, 0x04, 0x25, 0x26],
    [0x90, 0x90, 0x90, 0x87, 0x04, 0x08, 0x04, 0x0A, 0x27, 0x28],
    [0x29, 0x2A, 0x29, 0x26, 0x04, 0x04, 0x04, 0x0A, 0x25, 0x2A],
]
CLEARING_ENEMIES = [(2, 4, 0x0B), (6, 3, 0x0B)]
NEIGHBOUR_EDITS = {
    0x60: {(8, 6): 0x86, (9, 6): 0x90, (8, 7): 0x86, (9, 7): 0x90},
    0x71: {(0, 0): 0x90, (1, 0): 0x87, (0, 1): 0x90, (1, 1): 0x87, (0, 2): 0x84, (1, 2): 0x8C},
}


def randomRoute(rnd):
    length = rnd.randint(MIN_STEPS, MAX_STEPS)
    route = [rnd.choice([DIRECTION_RIGHT, DIRECTION_LEFT, DIRECTION_UP])]
    route += [rnd.choice([DIRECTION_RIGHT, DIRECTION_LEFT, DIRECTION_UP, DIRECTION_DOWN]) for _ in range(length - 2)]
    return route + [DIRECTION_UP]


def _arrows(route):
    return " ".join(ARROW_NAMES[d] for d in route)


def _bookText(old, route):
    """The egg book page, with the woods route added at the end."""
    text = bytes(old).rstrip(b"\xff")
    text += b" " * (-len(text) % 16)
    text += b"Lost in the     woods:          "
    for n in range(0, len(route), 8):
        line = b" ".join(bytes([ARROW_BYTES[d]]) for d in route[n:n + 8])
        text += line + b" " * (16 - len(line))
    return text.rstrip(b" ") + b"\xff"


def buildClearing(rom, sign=False):
    tiles = [t for row in CLEARING for t in row]
    if sign:
        tiles[SIGN_POS[0] + SIGN_POS[1] * 10] = 0xD4
    re = RoomEditor(rom, WOODS_ROOM)
    re.buildObjectList(tiles)
    re.entities = CLEARING_ENEMIES.copy()
    re.store(rom)
    for room, changes in NEIGHBOUR_EDITS.items():
        re = RoomEditor(rom, room)
        tiles = re.getTileArray()
        for (x, y), tile in changes.items():
            tiles[x + y * 10] = tile
        re.buildObjectList(tiles)
        re.store(rom)


def addLostWoods(rom, rnd, mode, settings):
    route = randomRoute(rnd)
    sound = "ld a, $08\n        ld [$D462], a  ; wCompassSfxCountdown" if mode == 'nohint' else ""
    stub = ASM("""
        ldh  a, [$FFF6]         ; hMapRoom
        cp   $%(room)02X
        jr   nz, notWoods
        ld   a, [$%(progress)04X]
        ld   e, a
        and  a
        jr   nz, step
        ld   a, c
        cp   $03                ; down at the start: leave the woods
        jr   z, notWoods
    step:
        ld   d, $00
        ld   hl, route
        add  hl, de
        ld   a, c
        cp   [hl]
        jr   nz, wrong
        inc  e
        ld   a, e
        cp   %(length)d
        jr   z, through
        ld   [$%(progress)04X], a
        %(sound)s
        jr   stay
    wrong:
        xor  a
        ld   [$%(progress)04X], a
    stay:
        ld   a, $%(room)02X
        or   a                  ; nz: go to room a (the same room)
        ret
    through:
        %(sound)s
    notWoods:
        xor  a
        ld   [$%(progress)04X], a
        ; The original check: going up past the raccoon gets you lost
        ld   a, [$C10C]         ; wShouldGetLostInMysteriousWoods
        and  a
        ret  z
        ld   a, c
        cp   $02
        jr   z, lost
        xor  a                  ; z: go on normally
        ret
    lost:
        ld   a, $1E             ; JINGLE_FOREST_LOST
        ld   [$C169], a
        ld   a, $63
        or   a
        ret
    route:
        db   %(route)s
    """ % {"room": WOODS_ROOM, "progress": PROGRESS, "length": len(route), "sound": sound,
           "route": ", ".join("$%02X" % d for d in route)}, STUB_ADDR)
    stub = binascii.unhexlify(stub)
    start = STUB_ADDR - 0x4000
    assert all(b == 0 for b in rom.banks[0x02][start:start + len(stub)]), "bank 2 space for the lost woods is not free"
    rom.banks[0x02][start:start + len(stub)] = stub

    # 02:7A6D-7A83: the "lost in the Mysterious Woods" check -> the stub; nz: room in a, z: normal room change.
    rom.patch(0x02, 0x3A6D, "FA0CC1A72811" "79FE02200C" "3E1EEA69C1" "3E6321F6FF1809",
              "CD%02X%02X" % (STUB_ADDR & 0xFF, STUB_ADDR >> 8)  # call stub
              + "2812"       # jr z, $7A84 (normal room change)
              + "21F6FF"     # ld hl, hMapRoom
              + "1816",      # jr $7A8D (.setRoom)
              fill_nop=True)

    source = None
    if mode == 'hints':
        sources = ['book', 'sign']
        if settings.owlstatues not in ('overworld', 'both'):
            sources.append('owl')
        source = rnd.choice(sources)
        if source == 'book':
            for text_id in EGG_BOOK_TEXT_IDS:
                rom.texts[text_id] = _bookText(rom.texts[text_id], route)
        elif source == 'owl':
            rom.texts[rnd.choice(OVERWORLD_OWL_TEXT_IDS)] = formatText(
                "Hoot! Lost in the woods? Walk this way: " + _arrows(route))
        else:
            shown = [d if rnd.random() < 0.5 else None for d in route]
            if all(d is None for d in shown):
                shown[0] = route[0]
            assert rom.texts[SIGN_TEXT_ID] in (b"", b"\xff"), "text %03X is in use" % SIGN_TEXT_ID
            rom.texts[SIGN_TEXT_ID] = formatText("The words are faded... " +
                                                 " ".join(ARROW_NAMES[d] if d is not None else "?" for d in shown))
            rom.banks[0x14][0x1118 + WOODS_ROOM] = SIGN_TEXT_ID & 0xFF
    buildClearing(rom, sign=source == 'sign')
    return route, source
