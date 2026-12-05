"""Map notes: write a short note on any visited cell of the overworld map (see mapnotes.asm).

The code goes into bank $37 after the extra controls code, together with data generated here:
font glyphs (copied from the ROM's dialog font), the editor screen layout and its keys.
"""
import binascii
import os
from assembler import ASM, Assembler

NOTES_BANK = 0x37
NOTES_ADDR = 0x6C00
NOTES_END = 0x7B00  # $7B00+: instant text, $7C00+: enemy stats ramp, $7E00+: enemy swaps (patches/enemizer.py), $7F00+: the seashell sensor
# Bank 0: free bytes after the rst 8 and rst $18 trampolines (patches/bank3e.py), up to the interrupt vectors.
TRAMPOLINE_ADDR = 0x0027
# Text id (unused phone text) that points at the note buffer in RAM.
NOTE_TEXT_ID = 0x14E
NOTE_TEXT_BUFFER = 0xDE70

FONT_BANK, FONT_ADDR = 0x0F, 0x5000
CODEPOINT_MAP_BANK, CODEPOINT_MAP_ADDR = 0x1C, 0x4641

LINE_LENGTH = 15
ARROWS = "\xf0\xf1\xf2\xf3"  # up, down, left, right in the dialog font
ICONS = "\xdb\xdc\xdd\xde\xda\xed"  # cross, skull, Link, Marin, foot, letter
SYMBOLS = "-.,?!:^()&"
# Characters of the editor. Index = tile id in VRAM bank 1 ($9000 + index * 16); index 0 is the space.
CHARSET = " abcdefghijklmnopqrstuvwxyz0123456789" + ARROWS + SYMBOLS + ICONS

KEY_ROWS = [
    (4, "abcdefghij"),
    (6, "klmnopqrst"),
    (8, "uvwxyz" + ARROWS),
    (10, "0123456789"),
    (12, SYMBOLS),
    (14, ICONS),
]
STAMPS = []
ACTIONS = [(16, [("space", 1, 1), ("del", 7, 2), ("line", 11, 3), ("ok", 17, 4)])]
HINTS = [(17, "start:ok sel:cancel")]
TEXT_ROWS = (1, 2)
TEXT_COL = 2

PAL_TEXT, PAL_HIGHLIGHT, PAL_KEYS = 5, 6, 7
VRAM1 = 0x08
KIND_CHAR, KIND_STAMP, KIND_ACTION = 0, 1, 2


def _encode(text):
    """Editor text to dialog codepoints (the font has ' at ^)."""
    return bytes(ord(c) for c in text.replace("'", "^"))


def _db(data, per_line=16):
    data = list(data)
    return "\n".join("    db   " + ", ".join("$%02X" % b for b in data[i:i + per_line]) for i in range(0, len(data), per_line))


def _neighbours(keys, n):
    """Index of the key reached from key n with up, down, left and right (n itself at the edges)."""
    row, col, width = keys[n][:3]
    center = col * 2 + width
    same_row = [i for i, k in enumerate(keys) if k[0] == row]
    rows = sorted({k[0] for k in keys})

    def nearest(target_row):
        if target_row is None:
            return n
        candidates = [i for i, k in enumerate(keys) if k[0] == target_row]
        return min(candidates, key=lambda i: abs(keys[i][1] * 2 + keys[i][2] - center))

    index = rows.index(row)
    up = nearest(rows[index - 1] if index > 0 else None)
    down = nearest(rows[index + 1] if index + 1 < len(rows) else None)
    position = same_row.index(n)
    left = same_row[position - 1] if position > 0 else n
    right = same_row[position + 1] if position + 1 < len(same_row) else n
    return (up, down, left, right)


def _data(rom):
    codepoint_map = rom.banks[CODEPOINT_MAP_BANK][CODEPOINT_MAP_ADDR - 0x4000:CODEPOINT_MAP_ADDR - 0x4000 + 256]
    font = rom.banks[FONT_BANK][FONT_ADDR - 0x4000:]
    glyphs = b""
    for c in CHARSET:
        tile = codepoint_map[ord(c)]
        glyphs += bytes(font[tile * 16:tile * 16 + 16])
    tile_of = {ord(c): n for n, c in enumerate(CHARSET)}
    codepoint_to_tile = bytes(tile_of.get(cp, 0) for cp in range(256))

    tiles = [[0] * 20 for _ in range(18)]
    attrs = [[VRAM1 | PAL_KEYS] * 20 for _ in range(18)]

    def put(row, col, text):
        for n, c in enumerate(_encode(text)):
            tiles[row][col + n] = tile_of[c]

    keys = []
    for row, chars in KEY_ROWS:
        for n, c in enumerate(chars):
            put(row, 1 + n * 2, c)
            keys.append((row, 1 + n * 2, 1, KIND_CHAR, _encode(c)[0]))
    stamp_strings = []
    for row, words in STAMPS:
        for n, word in enumerate(words):
            put(row, 1 + n * 5, word)
            keys.append((row, 1 + n * 5, len(word), KIND_STAMP, len(stamp_strings)))
            stamp_strings.append(_encode(word + " "))
    for row, actions in ACTIONS:
        for word, col, action in actions:
            put(row, col, word)
            keys.append((row, col, len(word), KIND_ACTION, action))
    for row, text in HINTS:
        put(row, 0, text)
    for row in TEXT_ROWS:
        for col in range(TEXT_COL, TEXT_COL + LINE_LENGTH):
            attrs[row][col] = VRAM1 | PAL_TEXT

    stamps = b""
    stamp_offsets = []
    for s in stamp_strings:
        stamp_offsets.append(len(stamps))
        stamps += s + b"\x00"

    asm = []
    asm.append("NoteGlyphs:\n" + _db(glyphs))
    asm.append("NoteScreenTiles:\n" + _db(sum(tiles, [])))
    asm.append("NoteScreenAttrs:\n" + _db(sum(attrs, [])))
    # Keys: row, column, width | kind << 6, value, then the key reached with up, down, left, right
    asm.append("NoteKeys:\n" + _db(b for n, (row, col, width, kind, value) in enumerate(keys)
                                    for b in (row, col, width | (kind << 6), value) + _neighbours(keys, n)))
    asm.append("NoteStampOffsets:\n" + _db(stamp_offsets))
    asm.append("NoteStamps:\n" + _db(stamps))
    asm.append("NoteCodepointToTile:\n" + _db(codepoint_to_tile))
    constants = "".join("%s := %d\n" % item for item in [
        ("NOTE_KEY_COUNT", len(keys)), ("NOTE_GLYPH_BYTES", len(glyphs)), ("LINE_LENGTH", LINE_LENGTH),
        ("TEXT_ROW1", TEXT_ROWS[0]), ("TEXT_ROW2", TEXT_ROWS[1]), ("TEXT_COL", TEXT_COL)])
    return constants, "\n".join(asm) + "\n"


def addMapNotes(rom, in_bar=False):
    """In-game notes on the overworld map: hover a cell to see its note, Select to edit it."""
    code = open(os.path.join(os.path.dirname(__file__), "mapnotes.asm"), "rt").read()
    asm = Assembler()
    constants, data = _data(rom)
    constants += "NOTES_IN_BAR := %d\n" % (1 if in_bar else 0)
    asm.process(constants + code + data, base_address=NOTES_ADDR, bank=NOTES_BANK)
    asm.link()
    sections = list(asm.getSections())
    assert len(sections) == 1
    data = sections[0].data
    assert NOTES_ADDR + len(data) <= NOTES_END, "map notes code too large: %d bytes" % len(data)
    bank = rom.banks[NOTES_BANK]
    start = NOTES_ADDR - 0x4000
    assert all(b == 0 for b in bank[start:start + len(data)]), "bank $37 space for the map notes is not free"
    bank[start:start + len(data)] = data
    hook, _ = asm.getLabel("MapNotesHook")

    # Trampoline: called from the world map handler in bank 1 instead of "ld a, [wDialogState]".
    # Carry from the hook means: skip the rest of the handler (the editor is open).
    trampoline = binascii.unhexlify(ASM("""
        ld   a, $%02X
        ld   [$2100], a
        call $%04X
        push af
        ld   a, $01
        ld   [$2100], a
        pop  af
        jr   c, skip
        ld   a, [$C19F]
        ret
    skip:
        pop  hl
        ret
    """ % (NOTES_BANK, hook), TRAMPOLINE_ADDR))
    assert TRAMPOLINE_ADDR + len(trampoline) <= 0x0040
    assert all(b == 0 for b in rom.banks[0][TRAMPOLINE_ADDR:TRAMPOLINE_ADDR + len(trampoline)])
    rom.banks[0][TRAMPOLINE_ADDR:TRAMPOLINE_ADDR + len(trampoline)] = trampoline

    # WorldMapInteractiveHandler (01:5731): ld a, [wDialogState] -> call trampoline
    rom.patch(0x01, 0x1731, ASM("ld a, [$C19F]"), ASM("call $%04X" % TRAMPOLINE_ADDR))
    # Select edits a note instead of closing the map; B still closes it.
    rom.patch(0x01, 0x1802, ASM("ld e, $60"), ASM("ld e, $20"))
    rom.patch(0x01, 0x17FA, ASM("ld e, $40"), ASM("ld e, $20"))  # same with the debug flag set

    # The note text box reads its text from RAM.
    assert rom.texts[NOTE_TEXT_ID] in (b"", b"\xff"), "text %03X is in use" % NOTE_TEXT_ID
    rom.texts[NOTE_TEXT_ID] = NOTE_TEXT_BUFFER
