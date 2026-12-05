"""Checks on map: a 2-line bar at the top of the overworld map with the name of the area under the cursor
and how many of its checks are left.

The map is moved down 8 pixels (background scroll and sprites), so the top border row and the row above it
(background rows 0 and 31) show the bar. The bottom border goes off screen.

Each check belongs to the map cell where you go to reach it: outdoor checks to their own cell, indoor checks
to the cell of the door that leads to them (with shuffled entrances too). An area is all cells with the same
name on the map (the names the game shows when you press A). A check is done when its room flag is set; the
flags are the ones the Magpie tracker reads.

Code and data go into the free end of bank $3D. Two bank 0 trampolines (in the unused bytes before $0100) call
it at the start and the end of every frame of the interactive map screen.
"""
import binascii
from assembler import ASM, Assembler
from entranceInfo import ENTRANCE_INFO
from checkMetadata import checkMetadataTable
from locations.keyLocation import KeyLocation

BANK = 0x3D
ADDR = 0x6600
END = 0x8000

FONT_BANK, FONT_ADDR = 0x0F, 0x5000
CODEPOINT_MAP_BANK, CODEPOINT_MAP_ADDR = 0x1C, 0x4641

WIDTH = 20
TRAMPOLINE_ADDR = 0x00CC
BAR_ATTR = 0x08 | 0x01  # VRAM bank 1 tiles, palette 1 (the palette of the map's text box: white on black)

# Names that do not fit in 20 letters (text id -> name)
SHORT_NAMES = {
    0x61: "House O' Bananas",
    0x66: "Marin's House",
    0x6C: "Tal Tal Mountains",
    0x7D: "Madam MeowMeow's",
    0x17D: "Camera Shop",
    0x7E: "Ulrira's House",
    0x80: "Crazy Tracy's Spa",
}

# Flags the game sets when a check is done (see the Magpie tracker): default room status + $10
MASK_OVERRIDES = {
    '0x106': 0x20, '0x12B': 0x20, '0x15A': 0x20, '0x166': 0x20, '0x185': 0x20, '0x1E4': 0x20, '0x1BC': 0x20,
    '0x1E0': 0x20, '0x1E1': 0x20, '0x1E2': 0x20, '0x223': 0x20, '0x234': 0x20, '0x2A3': 0x20, '0x2FD': 0x20,
    '0x1F5': 0x06, '0x301-0': 0x10, '0x301-1': 0x10, '0x2A1-1': 0x20,
}
ADDRESS_OVERRIDES = {
    '0x1F5': 0xDB7D, '0x223': 0xDA2E, '0x169': 0xD97C,
}
ALTERNATE_ADDRESSES = {'0x0F2': 0xD8B2}
UNTRACKED = {'None', '0x2A1-2'}


def checkFlag(name_id):
    """(address, mask, alternate address or 0) of a check, None if it cannot be tracked."""
    if name_id in UNTRACKED or name_id not in checkMetadataTable:
        return None
    room = int(name_id.split('-')[0], 16)
    if room >= 0x300:
        address = 0xDDE0 + room - 0x300  # color dungeon
    else:
        address = 0xD800 + room
    address = ADDRESS_OVERRIDES.get(name_id, address)
    mask = 0x20 if ('Trade' in name_id or 'Owl' in name_id) else 0x10
    mask = MASK_OVERRIDES.get(name_id, mask)
    return address, mask, ALTERNATE_ADDRESSES.get(name_id, 0)


def checkCells(logic):
    """Map cell of every check: where you go on the overworld to reach it."""
    world = logic.world
    entrances = getattr(world, "entrances", {})
    mapping = getattr(logic.world_setup, "entrance_mapping", None) or {}
    outside = {e.location for n, e in entrances.items() if not n.endswith(":inside") and e.location}
    door_of_target = {}  # interior entrance name -> cell of the door that leads to it
    cells = {}
    for source in sorted(mapping, key=lambda s: ENTRANCE_INFO[s].room if s in ENTRANCE_INFO else 999):
        target = mapping[source]
        if source.endswith(":inside") or not target.endswith(":inside") or source not in ENTRANCE_INFO:
            continue
        door = ENTRANCE_INFO[source].room
        door_of_target.setdefault(target[:-7], door)
        start = entrances[target].location if target in entrances else None
        if start is None:
            continue
        seen = {start}
        todo = [start]
        while todo:
            location = todo.pop()
            for item in location.items:
                cells.setdefault(item, door)
            for other, _ in location.connections:
                if other not in seen and other not in outside:
                    seen.add(other)
                    todo.append(other)

    result = {}
    for item in logic.iteminfo_list:
        if isinstance(item, KeyLocation) or item.room is None:
            continue
        if item.room < 0x100:
            result[item] = item.room
        elif item in cells:
            result[item] = cells[item]
        else:
            # Reached in another way (a hole, a jump): the door of the interior with this room
            for name, info in ENTRANCE_INFO.items():
                if info.target == item.room and name in door_of_target:
                    result[item] = door_of_target[name]
                    break
            else:
                for name, info in ENTRANCE_INFO.items():
                    if info.target == item.room:
                        result[item] = info.room
                        break
    return result


def _cellNameIds(rom):
    b1 = rom.banks[1]
    names = b1[0x18C9:0x18C9 + 64]
    special = b1[0x1959:0x1959 + 256]
    lookup = b1[0x1909:0x1909 + 0x50]
    result = []
    for cell in range(256):
        s = special[cell]
        if s and (s & 0xF0):
            text_id = lookup[s]
        elif cell in (0x24, 0x34):
            text_id = 0x76
        else:
            text_id = names[((cell >> 1) & 7) | ((cell >> 2) & 0x38)]
        if text_id == 0xA7 or cell == 0x37:
            text_id |= 0x100
        result.append(text_id)
    return result


def _name(rom, text_id):
    if text_id in SHORT_NAMES:
        return SHORT_NAMES[text_id]
    text = rom.texts[text_id]
    if isinstance(text, int):
        return ""
    text = bytes(text).split(b"\xff")[0].decode("latin1").replace("^", "'")
    text = " ".join(text.split())
    while len(text) > WIDTH:
        text = text.rsplit(" ", 1)[0] if " " in text else text[:WIDTH]
    return text


def _db(data, per_line=16):
    data = list(data)
    return "\n".join("    db   " + ", ".join("$%02X" % b for b in data[i:i + per_line]) for i in range(0, len(data), per_line))


def addMapBar(rom, logic):
    name_ids = _cellNameIds(rom)
    groups = sorted(set(name_ids))
    group_of_cell = [groups.index(i) for i in name_ids]
    group_names = [_name(rom, i) for i in groups]

    checks = [[] for _ in groups]
    for item, cell in checkCells(logic).items():
        flag = checkFlag(item.nameId)
        if flag is not None:
            checks[group_of_cell[cell]].append(flag)

    # Glyphs: tile 0 is the space
    line2_texts = [" checks left", " check left"]
    chars = sorted(set("".join(group_names + line2_texts) + "0123456789") - {" "})
    charset = " " + "".join(chars)
    assert len(charset) <= 128
    tile_of = {c: n for n, c in enumerate(charset)}
    codepoint_map = rom.banks[CODEPOINT_MAP_BANK][CODEPOINT_MAP_ADDR - 0x4000:CODEPOINT_MAP_ADDR - 0x4000 + 256]
    font = rom.banks[FONT_BANK][FONT_ADDR - 0x4000:]
    glyphs = b""
    for c in charset:
        tile = codepoint_map[ord(c.replace("'", "^"))]
        glyphs += bytes(font[tile * 16:tile * 16 + 16])

    def tiles(text):
        return [tile_of[c] for c in text]

    def centered(text):
        left = (WIDTH - len(text)) // 2
        return [0] * left + tiles(text) + [0] * (WIDTH - left - len(text))

    data = []
    data.append("GroupOfCell:\n" + _db(group_of_cell))
    data.append("GroupNames:\n" + _db(sum((centered(n) for n in group_names), [])))
    data.append("GroupChecks:\n" + "\n".join("    dw   Checks%d" % n for n in range(len(groups))))
    for n, group in enumerate(checks):
        body = [len(group)]
        for address, mask, alternate in group:
            body += [address & 0xFF, address >> 8, mask, alternate - 0xD800 if alternate else 0]
        data.append("Checks%d:\n" % n + _db(body))
    data.append("TextChecks:\n" + _db(tiles(line2_texts[0])))
    data.append("TextCheck:\n" + _db(tiles(line2_texts[1])))
    data.append("BarGlyphs:\n" + _db(glyphs))
    constants = "".join("%s := %d\n" % item for item in [
        ("TEXT_CHECKS_LEN", len(line2_texts[0])), ("TEXT_CHECK_LEN", len(line2_texts[1])),
        ("DIGIT0", tile_of["0"]), ("GLYPH_BYTES", len(glyphs)), ("BAR_ATTR", BAR_ATTR), ("WIDTH", WIDTH)])

    asm = Assembler()
    asm.process(constants + CODE + "\n".join(data) + "\n", base_address=ADDR, bank=BANK)
    asm.link()
    sections = list(asm.getSections())
    assert len(sections) == 1
    code = sections[0].data
    assert ADDR + len(code) <= END, "map bar too large: %d bytes" % len(code)
    bank = rom.banks[BANK]
    assert all(b == 0 for b in bank[ADDR - 0x4000:ADDR - 0x4000 + len(code)]), "bank $3D space for the map bar is not free"
    bank[ADDR - 0x4000:ADDR - 0x4000 + len(code)] = code
    start_hook, _ = asm.getLabel("MapBarStart")
    end_hook, _ = asm.getLabel("MapBarEnd")

    # Bank 0 trampolines in the unused bytes before $0100 (patches/core.py's frame counter ends at $00CC)
    tramp_addr = TRAMPOLINE_ADDR
    tramp = binascii.unhexlify(ASM("""
    start:
        ld   a, $%(bank)02X
        ld   [$2100], a
        call $%(start)04X
        ld   a, $01
        ld   [$2100], a
        ld   a, [$0005]     ; the instruction the call replaced
        ret
    end:
        call $5C49          ; the call the jump replaced
        ld   a, $%(bank)02X
        ld   [$2100], a
        call $%(end)04X
        ld   a, $01
        ld   [$2100], a
        ret
    """ % {"bank": BANK, "start": start_hook, "end": end_hook}, tramp_addr))
    assert tramp_addr + len(tramp) <= 0x100, "no room for the map bar trampolines"
    assert all(b == 0 for b in rom.banks[0][tramp_addr:tramp_addr + len(tramp)])
    rom.banks[0][tramp_addr:tramp_addr + len(tramp)] = tramp
    end_tramp = tramp_addr + 17

    # WorldMapInteractiveHandler: "ld a, [ROM_DebugTool3]" at the start, "call func_001_5C49" at the end
    rom.patch(0x01, 0x171C, ASM("ld a, [$0005]"), ASM("call $%04X" % tramp_addr))
    rom.patch(0x01, 0x181E, ASM("call $5C49"), ASM("jp $%04X" % end_tramp))


CODE = """
wBarShifted     := $DED8    ; 1: the sprites in the OAM buffer were moved down
wBarCell        := $DED9    ; cell shown in the bar, $FF: draw again
wBarLine        := $DEDA    ; 20 tiles
hBaseScrollY    := $FF97
wCursor         := $DBB4
wGameplaySub    := $DB96
rSTAT           := $FF41
rVBK            := $FF4F

; Start of a map frame: take the sprites back up, the game draws them again for this frame.
MapBarStart:
    xor  a
    ldh  [hBaseScrollY], a  ; the end of the frame moves the map down again (not in the note editor)
    ld   a, [wBarShifted]
    and  a
    ret  z
    xor  a
    ld   [wBarShifted], a
    ld   b, $F8
    jp   ShiftSprites

; End of a map frame
MapBarEnd:
    ld   a, [wGameplaySub]
    cp   $05
    jr   z, .open
    xor  a                  ; the map closes
    ldh  [hBaseScrollY], a
    ret
.open:
    ld   a, $F8
    ldh  [hBaseScrollY], a
    ld   a, $01
    ld   [wBarShifted], a
    ld   b, $08
    call ShiftSprites

    ; The bar is set up when row 0 has our attributes (after the map is loaded, it does not)
    ld   a, $01
    ldh  [rVBK], a
    ld   hl, $9800
    call WaitVRAM
    ld   a, [hl]
    cp   BAR_ATTR
    jr   z, .ready
    ld   hl, BarGlyphs
    ld   de, $9000
    ld   bc, GLYPH_BYTES
    call CopyVRAM
    ld   hl, $9800
    call FillAttrs
    ld   hl, $9BE0
    call FillAttrs
    ld   a, $FF
    ld   [wBarCell], a
.ready:
    xor  a
    ldh  [rVBK], a

    ld   a, [wCursor]
    ld   hl, wBarCell
    cp   [hl]
    ret  z
    ld   [hl], a

    ; Line 1: the name of the area
    ld   e, a
    ld   d, $00
    ld   hl, GroupOfCell
    add  hl, de
    ld   a, [hl]
    push af
    ld   l, a
    ld   h, $00
    ld   d, h
    ld   e, l
    add  hl, hl
    add  hl, hl
    add  hl, de             ; * 5
    add  hl, hl
    add  hl, hl             ; * 20
    ld   de, GroupNames
    add  hl, de
    ld   de, $9BE0
    ld   bc, WIDTH
    call CopyVRAM

    ; Line 2: how many checks are left
    pop  af
    ld   l, a
    ld   h, $00
    add  hl, hl
    ld   de, GroupChecks
    add  hl, de
    ldi  a, [hl]
    ld   h, [hl]
    ld   l, a
    ld   b, [hl]            ; checks in the area
    inc  hl
    ld   c, $00             ; left
    ld   a, b
    and  a
    jr   z, .empty
.count:
    ldi  a, [hl]
    ld   e, a
    ldi  a, [hl]
    ld   d, a               ; de: flag address
    ld   a, [de]
    and  [hl]               ; mask
    jr   nz, .isDone
    inc  hl                 ; alternate address
    ld   a, [hl]
    and  a
    jr   z, .notDone
    push hl
    ld   e, a
    ld   d, $D8
    dec  hl
    ld   a, [de]
    and  [hl]
    pop  hl
    jr   nz, .next
.notDone:
    inc  c
    jr   .next
.isDone:
    inc  hl
.next:
    inc  hl
    dec  b
    jr   nz, .count
    call BuildCountLine
    jr   .write
.empty:
    ld   hl, wBarLine
    ld   b, WIDTH
    xor  a
.clear:
    ldi  [hl], a
    dec  b
    jr   nz, .clear
.write:
    ld   hl, wBarLine
    ld   de, $9800
    ld   bc, WIDTH
    jp   CopyVRAM

; c: checks left -> wBarLine: "N checks left", centered
BuildCountLine:
    ld   hl, wBarLine
    ld   b, WIDTH
    xor  a
.clear:
    ldi  [hl], a
    dec  b
    jr   nz, .clear
    ; length: digits + text
    ld   a, c
    cp   10
    ld   d, 1
    jr   c, .oneDigit
    inc  d
.oneDigit:
    ld   a, c
    cp   1
    ld   a, TEXT_CHECKS_LEN
    jr   nz, .plural
    ld   a, TEXT_CHECK_LEN
.plural:
    add  a, d
    ld   e, a               ; total length
    ld   a, WIDTH
    sub  e
    srl  a
    ld   hl, wBarLine
    add  a, l
    ld   l, a
    jr   nc, .noCarry
    inc  h
.noCarry:
    ; digits
    ld   a, c
    cp   10
    jr   c, .units
    ld   b, 0
.tens:
    inc  b
    sub  10
    cp   10
    jr   nc, .tens
    push af
    ld   a, b
    add  a, DIGIT0
    ldi  [hl], a
    pop  af
.units:
    add  a, DIGIT0
    ldi  [hl], a
    ; text
    ld   a, c
    cp   1
    ld   de, TextChecks
    ld   b, TEXT_CHECKS_LEN
    jr   nz, .copy
    ld   de, TextCheck
    ld   b, TEXT_CHECK_LEN
.copy:
    ld   a, [de]
    inc  de
    ldi  [hl], a
    dec  b
    jr   nz, .copy
    ret

; b: $08 down, $F8 up. Sprites at Y 0 are hidden and stay so.
ShiftSprites:
    ld   hl, $C000
    ld   c, 40
.loop:
    ld   a, [hl]
    and  a
    jr   z, .next
    add  a, b
    ld   [hl], a
.next:
    ld   a, l
    add  a, 4
    ld   l, a
    dec  c
    jr   nz, .loop
    ret

; Copy bc bytes from hl to VRAM de while the LCD lets us
CopyVRAM:
.loop:
    ldh  a, [rSTAT]
    and  $02
    jr   nz, .loop
    ldi  a, [hl]
    ld   [de], a
    inc  de
    dec  bc
    ld   a, b
    or   c
    jr   nz, .loop
    ret

; 20 bytes of BAR_ATTR to VRAM hl
FillAttrs:
    ld   b, WIDTH
.loop:
    ldh  a, [rSTAT]
    and  $02
    jr   nz, .loop
    ld   a, BAR_ATTR
    ldi  [hl], a
    dec  b
    jr   nz, .loop
    ret

WaitVRAM:
    ldh  a, [rSTAT]
    and  $02
    jr   nz, WaitVRAM
    ret

"""
