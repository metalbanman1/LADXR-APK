"""Lost Woods: room $61 of the Mysterious Woods loops until you walk a secret route.

Room $61 is open on all four sides. With this option, leaving it in any direction brings you back
into it, unless the direction is the next step of a random route; after the last step you walk on
into the next room. A wrong step starts the route over. At the start of the route (also after a
wrong step), going down leaves the woods normally, so routes never start with down.

Modes: 'nohint' - no hint, but the compass sound plays after every correct step.
       'hints'  - no sounds at all; per seed one of: the book in the library (the page read with the
                  magnifying lens, with the egg route), an overworld owl statue, or a weathered sign in
                  the room that shows only some of the steps.

The check is done where the game handles getting lost in the Mysterious Woods
(RoomTransitionPrepareHandler, 02:7A6D); that code moved into the stub as well.
"""
import binascii
from assembler import ASM
from utils import formatText
import hints

WOODS_ROOM = 0x61
DIRECTION_RIGHT, DIRECTION_LEFT, DIRECTION_UP, DIRECTION_DOWN = 0, 1, 2, 3
ARROW_NAMES = {DIRECTION_RIGHT: "<arrowR>", DIRECTION_LEFT: "<arrowL>", DIRECTION_UP: "<arrowU>", DIRECTION_DOWN: "<arrowD>"}
ARROW_BYTES = {DIRECTION_RIGHT: 0xF3, DIRECTION_LEFT: 0xF2, DIRECTION_UP: 0xF0, DIRECTION_DOWN: 0xF1}
MIN_STEPS, MAX_STEPS = 4, 10
STUB_ADDR = 0x7F00  # bank 2, free (the egg path stub is at $7E00)
PROGRESS = 0xDEB1   # WRAM, next to the map notes variables
# Room $61 is not symmetric: when looping, put Link where the opposite edge is open.
SAFE_Y_AFTER_RIGHT = 0x80  # enters on the left at row 7
SAFE_Y_AFTER_LEFT = 0x60   # enters on the right at row 5
SAFE_X_VERTICAL = 0x48     # enters at column 4
SIGN_POS = (2, 1)          # dead end in the top left, does not block a path
SIGN_TEXT_ID = 0x14F       # unused phone text (patches.phone blanks it)
EGG_BOOK_TEXT_IDS = [0x217, 0x218, 0x219, 0x21A]
OVERWORLD_OWL_TEXT_IDS = hints.hint_text_ids[:9]


def randomRoute(rnd):
    length = rnd.randint(MIN_STEPS, MAX_STEPS)
    route = [rnd.choice([DIRECTION_RIGHT, DIRECTION_LEFT, DIRECTION_UP])]
    route += [rnd.choice([DIRECTION_RIGHT, DIRECTION_LEFT, DIRECTION_UP, DIRECTION_DOWN]) for _ in range(length - 1)]
    return route


def _arrows(route):
    return " ".join(ARROW_NAMES[d] for d in route)


def _bookText(old, route):
    """The egg book page, with the woods route added as a last page."""
    text = bytes(old).rstrip(b"\xff")
    text += b" " * (-len(text) % 16)
    text += b"Lost in the     woods:          "
    for n in range(0, len(route), 8):
        line = b" ".join(bytes([ARROW_BYTES[d]]) for d in route[n:n + 8])
        text += line + b" " * (16 - len(line))
    return text.rstrip(b" ") + b"\xff"


def addLostWoods(rom, rnd, mode, settings):
    route = randomRoute(rnd)
    sound = mode == 'nohint'
    stub = ASM("""
        ldh  a, [$FFF6]         ; hMapRoom
        cp   $%(room)02X
        jr   nz, notWoods
        ld   a, [$%(progress)04X]   ; progress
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
        ; back into the same room, at a spot where Link is not in a wall
        ld   a, c
        and  a
        jr   nz, notRight
        ld   a, $%(safe_right)02X
        ldh  [$FF99], a         ; hLinkPositionY
        jr   loop
    notRight:
        dec  a
        jr   nz, vertical
        ld   a, $%(safe_left)02X
        ldh  [$FF99], a
        jr   loop
    vertical:
        ld   a, $%(safe_x)02X
        ldh  [$FF98], a         ; hLinkPositionX
    loop:
        ld   a, $%(room)02X
        or   a                  ; nz: go to room a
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
    """ % {
        "room": WOODS_ROOM, "progress": PROGRESS, "length": len(route),
        "sound": "ld a, $08\n        ld [$D462], a" if sound else "",
        "safe_right": SAFE_Y_AFTER_RIGHT, "safe_left": SAFE_Y_AFTER_LEFT, "safe_x": SAFE_X_VERTICAL,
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
                "Hoot! Lost in the woods of the raccoon? Walk this way: " + _arrows(route))
        else:
            shown = [d if rnd.random() < 0.5 else None for d in route]
            if all(d is None for d in shown):
                shown[0] = route[0]
            text = " ".join(ARROW_NAMES[d] if d is not None else "?" for d in shown)
            assert rom.texts[SIGN_TEXT_ID] in (b"", b"\xff"), "text %03X is in use" % SIGN_TEXT_ID
            rom.texts[SIGN_TEXT_ID] = formatText("The words are faded... " + text)
            from roomEditor import RoomEditor, Object
            re = RoomEditor(rom, WOODS_ROOM)
            re.objects.append(Object(SIGN_POS[0], SIGN_POS[1], 0xD4))
            re.store(rom)
            rom.banks[0x14][0x1118 + WOODS_ROOM] = SIGN_TEXT_ID & 0xFF
    else:
        source = None
    return route, source
