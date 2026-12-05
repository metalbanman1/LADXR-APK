; Map notes: a note of up to 2 lines of 15 characters on every cell of the overworld map.
;
; On the map screen (WorldMapInteractiveHandler calls MapNotesHook every frame, through a bank 0 trampoline):
;  - when the cursor rests on a cell with a note, the note is shown in a text box; a direction or Select closes it
;  - Select opens the editor for the cell under the cursor (B still closes the map)
;  - cells with a note get a small dot (up to 32 dots)
; The editor is a screen of its own: a keyboard (lowercase, digits, arrows, symbols, icons), Space/Del/Line/OK.
; A types, B deletes, Start saves, Select cancels. Afterwards the map screen is loaded again.
;
; Notes are kept in cartridge RAM, one bank per save slot (slot n: bank n + 1), next to the item button
; bindings in bank 1. A header with the file name clears the notes when a new file is started in the slot.
; Game Boy Color only.

; RAM ($DE0C-$DFFF is the stack area of the original game; it never grows down this far.
; controls.asm uses $DE20-$DE3E.)
wNoteState      := $DE40    ; 0: map, 1: a note is shown in a text box, 2: editor
wNoteCell       := $DE41    ; editor: cell being edited
wNoteLast       := $DE42    ; cursor cell in the previous frame
wNoteTimer      := $DE43    ; frames the cursor rested on the cell
wNoteShown      := $DE44    ; 1 when the note of this cell was shown already (until the cursor moves)
wNotePending    := $DE46    ; 1: open the editor when the text box has closed
wNoteRestore    := $DE47    ; cursor cell to restore when the map is loaded again after the editor, $FF: none
wNoteKey        := $DE48    ; editor: selected key
wNotePos        := $DE49    ; editor: text cursor (0-30)
wNoteRepeat     := $DE4A    ; editor: frames a direction is held
wNoteTile       := $DE4B    ; 1: the marker tile still has to be uploaded
wNoteCount      := $DE4C    ; number of cells in wNoteList
wNoteDirty      := $DE4D    ; editor: the screen needs an update
wNotePrevKey    := $DE4E    ; editor: key that is highlighted on screen
wNoteMagic      := $DE4F
wNoteBuf        := $DE50    ; editor: 30 characters, 0 = empty
wNoteText       := $DE70    ; text box: the note as text (32 bytes, see mapnotes.py NOTE_TEXT_BUFFER)
wNoteList       := $DE90    ; cells with a note (markers), up to 32
wNoteMagic2     := $DEB0

NOTE_MAGIC      := $4E
NOTE_MAGIC2     := $B1
NOTE_LENGTH     := 2 * LINE_LENGTH
; LINE_LENGTH, TEXT_ROW1, TEXT_ROW2, TEXT_COL: from mapnotes.py
MAX_MARKERS     := 32
HOVER_DELAY     := 12
NOTE_TEXT_LOW   := $4E      ; text id $14E
ATTR_TEXT       := $0D      ; VRAM bank 1 tiles, palette 5
ATTR_HIGHLIGHT  := $0E      ; palette 6
ATTR_KEYS       := $0F      ; palette 7
MARKER_TILE     := $F0      ; sprite tiles $F0/$F1 in VRAM bank 1 (unused in gameplay and on the map)
MARKER_PALETTE  := 0
MARKER_ATTR     := $08 | MARKER_PALETTE

sNoteHeader     := $A0F0    ; magic, file name (5)
sNotes          := $A100    ; 256 notes of 30 bytes

wSaveSlot       := $DBA6
wName           := $DB4F
wCursor         := $DBB4    ; map cursor (cell)
wCursorPrev     := $C1B4
wMapLabelAnim1  := $C1B2
wMapLabelAnim2  := $C1B3
wDialogState    := $C19F
wDialogIndexHi  := $C112
wDialogAnimFrame := $C16F
wTransition     := $C16B
wGameplaySub    := $DB96
wSelectHeld     := $D45F    ; frames select was held in the game (opens the map at 4)
wDrawCommandsSize := $D600
wDrawCommandsVRAM1Size := $DC90
hJoypad         := $FFCC    ; pressed this frame
hPressedMask    := $FFCB    ; held
hFrameCounter   := $FFE7
hJingle         := $FFF2
hIsGBC          := $FFFE
rLCDC           := $FF40
rVBK            := $FF4F
rBCPS           := $FF68
rBCPD           := $FF69
OpenDialogInTable0 := $2385
LCDOff          := $28CF

J_RIGHT         := $01
J_LEFT          := $02
J_UP            := $04
J_DOWN          := $08
J_A             := $10
J_B             := $20
J_SELECT        := $40
J_START         := $80
JINGLE_MOVE     := $0A
JINGLE_VALIDATE := $13

; Called at the start of WorldMapInteractiveHandler. Carry: skip the rest of the handler.
MapNotesHook:
    ldh  a, [hIsGBC]
    and  a
    ret  z
    ld   a, [wNoteMagic]
    cp   NOTE_MAGIC
    jr   nz, .init
    ld   a, [wNoteMagic2]
    cp   NOTE_MAGIC2
    jr   z, .initDone
.init:
    call NotesInitRam
.initDone:
    ld   a, [wNoteState]
    cp   $02
    jp   z, EditorFrame

    ; A new visit of the map? The select button counter that opened it is still set
    ; (back in the game it is reset), or the editor set it.
    ld   a, [wSelectHeld]
    and  a
    jr   z, .sameVisit
    xor  a
    ld   [wSelectHeld], a
    call NotesNewSession
.sameVisit:

    ld   a, [wNoteTile]
    and  a
    call nz, UploadMarkerTile

    ld   a, [wDialogState]
    and  a
    jr   nz, .textBoxOpen
    ld   a, [wNoteState]
    and  a
    jr   z, .noBox
    xor  a
    ld   [wNoteState], a    ; our text box was closed
.noBox:
    ld   a, [wNotePending]
    and  a
    jr   nz, .edit
    ldh  a, [hJoypad]
    bit  6, a               ; J_SELECT
    jr   nz, .edit
    bit  5, a               ; J_B closes the map
    jr   nz, .hide
    call HoverLogic
    ld   a, [wDialogState]
    and  a
    jr   nz, .hide
    call DrawMarkers
    and  a
    ret
.hide:
    call HideMarkers
    and  a
    ret
.edit:
    xor  a
    ld   [wNotePending], a
    call EnterEditor
    scf
    ret

.textBoxOpen:
    call HideMarkers
    ld   a, [wNoteState]
    cp   $01
    jr   nz, .done
    ; Our note is shown: a direction or Select closes it, once it is fully open
    ldh  a, [hJoypad]
    and  J_RIGHT | J_LEFT | J_UP | J_DOWN | J_SELECT
    jr   z, .done
    ld   b, a
    ld   a, [wDialogState]
    and  $0F
    cp   $06
    jr   c, .done
    cp   $0D
    jr   nc, .done
    xor  a
    ld   [wDialogAnimFrame], a
    ld   a, [wDialogState]
    and  $F0
    or   $0E                ; closing (like UpdateDialogState)
    ld   [wDialogState], a
    bit  6, b
    jr   z, .done
    ld   a, $01
    ld   [wNotePending], a
.done:
    and  a
    ret

NotesInitRam:
    ld   hl, wNoteState
    ld   b, $10
    xor  a
.clear:
    ldi  [hl], a
    dec  b
    jr   nz, .clear
    ld   a, $FF
    ld   [wNoteRestore], a
    ld   a, NOTE_MAGIC
    ld   [wNoteMagic], a
    ld   a, NOTE_MAGIC2
    ld   [wNoteMagic2], a
    ret

NotesNewSession:
    xor  a
    ld   [wNoteState], a
    ld   [wNotePending], a
    ld   [wNoteTimer], a
    ld   [wNoteShown], a
    ld   a, $FF
    ld   [wNoteLast], a
    ld   a, $01
    ld   [wNoteTile], a
    ld   a, [wNoteRestore]
    cp   $FF
    jr   z, .noRestore
    ; Back from the editor: the cursor stays on the cell, and its note does not pop up again
    ld   [wCursor], a
    ld   [wCursorPrev], a
    ld   [wNoteLast], a
    ld   a, $01
    ld   [wNoteShown], a
    ld   a, $FF
    ld   [wNoteRestore], a
.noRestore:
    jp   BuildMarkerList

; Shows the note of the cell under the cursor after it rested there for a moment.
HoverLogic:
    ld   a, [wCursor]
    ld   hl, wNoteLast
    cp   [hl]
    jr   z, .same
    ld   [hl], a
    xor  a
    ld   [wNoteTimer], a
    ld   [wNoteShown], a
    ret
.same:
    ldh  a, [hPressedMask]
    and  J_RIGHT | J_LEFT | J_UP | J_DOWN | J_A | J_B
    jr   z, .rest
    xor  a
    ld   [wNoteTimer], a
    ret
.rest:
    ld   a, [wNoteShown]
    and  a
    ret  nz
    ld   a, [wMapLabelAnim1]
    ld   hl, wMapLabelAnim2
    or   [hl]
    ret  nz
    ld   hl, wNoteTimer
    inc  [hl]
    ld   a, [hl]
    cp   HOVER_DELAY
    ret  c
    ld   a, $01
    ld   [wNoteShown], a
    ld   a, NOTES_IN_BAR    ; the map bar shows the note (patches/mapbar.py)
    and  a
    ret  nz
    ld   a, [wCursor]
    call BuildNoteText
    ret  z
    ld   a, NOTE_TEXT_LOW
    call OpenDialogInTable0
    ld   a, $01
    ld   [wDialogIndexHi], a
    ; Like the location names: the box goes to the half of the screen without the cursor
    ld   a, [wCursor]
    cp   $70
    ld   a, $01
    jr   nc, .top
    ld   a, $81
.top:
    ld   [wDialogState], a
    ld   a, $01
    ld   [wNoteState], a
    ret

; wNoteText = the note of cell a as text box text. z: the cell has no note.
BuildNoteText:
    call NoteAddress
    ld   de, wNoteText
    ld   b, LINE_LENGTH
    call .copy
    ld   a, $20
    ld   [de], a
    inc  de
    ld   b, LINE_LENGTH
    call .copy
    call SramOff
    ld   b, LINE_LENGTH * 2 + 1
.trim:
    dec  de
    ld   a, [de]
    cp   $20
    jr   nz, .end
    dec  b
    jr   nz, .trim
    ld   a, $FF
    ld   [wNoteText], a
    xor  a
    ret
.end:
    inc  de
    ld   a, $FF
    ld   [de], a
    or   a
    ret
.copy:
    ldi  a, [hl]
    and  a
    jr   nz, .char
    ld   a, $20
.char:
    ld   [de], a
    inc  de
    dec  b
    jr   nz, .copy
    ret

; Selects the cartridge RAM bank of the current save slot (and clears it for a new file).
NotesSram:
    ld   a, $0A
    ld   [$0000], a
    ld   a, [wSaveSlot]
    and  $03
    inc  a
    ld   [$4000], a
    ld   hl, sNoteHeader
    ldi  a, [hl]
    cp   NOTE_MAGIC
    jr   nz, .fresh
    ld   de, wName
    ld   b, 5
.compare:
    ld   a, [de]
    cp   [hl]
    jr   nz, .fresh
    inc  de
    inc  hl
    dec  b
    jr   nz, .compare
    ret
.fresh:
    ld   hl, sNotes
    ld   bc, 256 * NOTE_LENGTH
.clear:
    xor  a
    ldi  [hl], a
    dec  bc
    ld   a, b
    or   c
    jr   nz, .clear
    ld   hl, sNoteHeader
    ld   a, NOTE_MAGIC
    ldi  [hl], a
    ld   de, wName
    ld   b, 5
.copyName:
    ld   a, [de]
    ldi  [hl], a
    inc  de
    dec  b
    jr   nz, .copyName
    ret

SramOff:
    xor  a
    ld   [$4000], a
    ret

; hl = note of cell a in cartridge RAM (selected and enabled; call SramOff afterwards)
NoteAddress:
    push af
    call NotesSram
    pop  af
    ld   l, a
    ld   h, $00
    add  hl, hl
    ld   d, h
    ld   e, l
    add  hl, hl
    add  hl, hl
    add  hl, hl
    add  hl, hl
    ld   a, l
    sub  e
    ld   l, a
    ld   a, h
    sbc  d
    ld   h, a
    ld   de, sNotes
    add  hl, de
    ret

BuildMarkerList:
    xor  a
    ld   [wNoteCount], a
    call NotesSram
    ld   hl, sNotes
    ld   c, $00
.cell:
    ld   b, NOTE_LENGTH
    ld   d, $00
.byte:
    ldi  a, [hl]
    or   d
    ld   d, a
    dec  b
    jr   nz, .byte
    ld   a, d
    and  a
    jr   z, .next
    ld   a, [wNoteCount]
    cp   MAX_MARKERS
    jr   nc, .next
    push hl
    ld   e, a
    ld   d, $00
    ld   hl, wNoteList
    add  hl, de
    ld   [hl], c
    inc  a
    ld   [wNoteCount], a
    pop  hl
.next:
    inc  c
    jr   nz, .cell
    jp   SramOff

; Markers in OAM buffer entries 0-31 (the map uses 32, 33 and 39)
HideMarkers:
    ld   b, $00
    jr   WriteMarkers
DrawMarkers:
    ld   a, [wNoteCount]
    ld   b, a
WriteMarkers:
    ld   hl, $C000
    ld   de, wNoteList
    ld   c, MAX_MARKERS
.loop:
    ld   a, b
    and  a
    jr   z, .hide
    dec  b
    ld   a, [de]
    inc  de
    push af
    and  $F0
    rra
    add  a, 24
    ldi  [hl], a
    pop  af
    and  $0F
    add  a, a
    add  a, a
    add  a, a
    add  a, 24
    ldi  [hl], a
    ld   a, MARKER_TILE
    ldi  [hl], a
    ld   a, MARKER_ATTR
    ldi  [hl], a
    jr   .next
.hide:
    xor  a
    ldi  [hl], a
    inc  hl
    inc  hl
    inc  hl
.next:
    dec  c
    jr   nz, .loop
    ret

UploadMarkerTile:
    ld   a, [wDrawCommandsVRAM1Size]
    and  a
    ret  nz
    ld   hl, wDrawCommandsVRAM1Size + 1
    ld   a, HIGH($8000 + MARKER_TILE * 16)
    ldi  [hl], a
    ld   a, LOW($8000 + MARKER_TILE * 16)
    ldi  [hl], a
    ld   a, 16 - 1
    ldi  [hl], a
    ld   de, MarkerDot
    ld   b, 16
.copy:
    ld   a, [de]
    ldi  [hl], a
    inc  de
    dec  b
    jr   nz, .copy
    xor  a
    ld   [hl], a
    ld   [wNoteTile], a
    ld   a, 3 + 16
    ld   [wDrawCommandsVRAM1Size], a
    ret

; --- Editor ---

EnterEditor:
    ld   a, [wCursor]
    ld   [wNoteCell], a
    call NoteAddress
    ld   de, wNoteBuf
    ld   b, NOTE_LENGTH
.load:
    ldi  a, [hl]
    ld   [de], a
    inc  de
    dec  b
    jr   nz, .load
    call SramOff
    ; text cursor after the last character
    ld   hl, wNoteBuf
    ld   bc, $0000          ; b: position, c: position after the last character
.scan:
    ldi  a, [hl]
    inc  b
    and  a
    jr   z, .empty
    ld   c, b
.empty:
    ld   a, b
    cp   NOTE_LENGTH
    jr   nz, .scan
    ld   a, c
    ld   [wNotePos], a
    xor  a
    ld   [wNoteKey], a
    ld   [wNotePrevKey], a
    ld   [wNoteRepeat], a
    ld   a, $01
    ld   [wNoteDirty], a
    ld   a, $02
    ld   [wNoteState], a
    ld   a, JINGLE_VALIDATE
    ldh  [hJingle], a
    ; no sprites
    ld   hl, $C000
    ld   b, 40
.oam:
    xor  a
    ldi  [hl], a
    inc  hl
    inc  hl
    inc  hl
    dec  b
    jr   nz, .oam

    call LCDOff
    ld   a, $01
    ldh  [rVBK], a
    ld   hl, $9000
    ld   de, NoteGlyphs
    ld   bc, NOTE_GLYPH_BYTES
.glyphs:
    ld   a, [de]
    ldi  [hl], a
    inc  de
    dec  bc
    ld   a, b
    or   c
    jr   nz, .glyphs
    ld   de, NoteScreenAttrs
    call CopyScreen
    xor  a
    ldh  [rVBK], a
    ld   de, NoteScreenTiles
    call CopyScreen
    ld   a, $80 | (5 * 8)
    ldh  [rBCPS], a
    ld   hl, NotePalettes
    ld   b, 3 * 8
.palettes:
    ldi  a, [hl]
    ldh  [rBCPD], a
    dec  b
    jr   nz, .palettes
    ; drop what was queued for the map
    xor  a
    ld   [wDrawCommandsSize], a
    ld   [wDrawCommandsSize + 1], a
    ld   [wDrawCommandsVRAM1Size], a
    ld   [wDrawCommandsVRAM1Size + 1], a
    ldh  a, [rLCDC]
    or   $80
    ldh  [rLCDC], a
    ret

; Copies 20x18 bytes from de to the background map at $9800.
CopyScreen:
    ld   hl, $9800
    ld   c, 18
.row:
    ld   b, 20
.column:
    ld   a, [de]
    ldi  [hl], a
    inc  de
    dec  b
    jr   nz, .column
    push de
    ld   de, 32 - 20
    add  hl, de
    pop  de
    dec  c
    jr   nz, .row
    ret

EditorFrame:
    call ReadEditorInput
    ld   b, a
    bit  7, b               ; Start: save
    jr   z, .noStart
    call SaveExit
    scf
    ret
.noStart:
    bit  6, b               ; Select: cancel
    jr   z, .noSelect
    call ExitEditor
    scf
    ret
.noSelect:
    bit  5, b               ; B: delete
    jr   z, .noB
    push bc
    call Backspace
    pop  bc
    ld   a, $01
    ld   [wNoteDirty], a
.noB:
    bit  4, b               ; A: use the key
    jr   z, .noA
    push bc
    call Activate
    pop  bc
    ld   a, [wNoteState]
    cp   $02
    jr   nz, .exited
    ld   a, $01
    ld   [wNoteDirty], a
.noA:
    ld   a, b
    and  J_RIGHT | J_LEFT | J_UP | J_DOWN
    jr   z, .noMove
    call MoveKey
    ld   a, $01
    ld   [wNoteDirty], a
.noMove:
    ld   a, [wNoteDirty]
    and  a
    jr   z, .exited
    call QueueText
    jr   nz, .exited
    call QueueAttrs
    jr   nz, .exited
    xor  a
    ld   [wNoteDirty], a
.exited:
    scf
    ret

; a = buttons pressed this frame, directions repeat while held
ReadEditorInput:
    ldh  a, [hPressedMask]
    and  J_RIGHT | J_LEFT | J_UP | J_DOWN
    jr   nz, .held
    xor  a
    ld   [wNoteRepeat], a
    ldh  a, [hJoypad]
    ret
.held:
    ld   b, a
    ld   hl, wNoteRepeat
    inc  [hl]
    ld   a, [hl]
    cp   20
    jr   c, .noRepeat
    ld   [hl], 16
    ldh  a, [hJoypad]
    or   b
    ret
.noRepeat:
    ldh  a, [hJoypad]
    ret

; hl = key a (8 bytes: row, column, width | kind << 6, value, up, down, left, right)
KeyPointer:
    ld   l, a
    ld   h, $00
    add  hl, hl
    add  hl, hl
    add  hl, hl
    ld   de, NoteKeys
    add  hl, de
    ret

MoveKey:
    ld   c, 7
    bit  0, a
    jr   nz, .go
    ld   c, 6
    bit  1, a
    jr   nz, .go
    ld   c, 4
    bit  2, a
    jr   nz, .go
    ld   c, 5
.go:
    ld   a, [wNoteKey]
    call KeyPointer
    ld   b, $00
    add  hl, bc
    ld   a, [hl]
    ld   [wNoteKey], a
    ld   a, JINGLE_MOVE
    ldh  [hJingle], a
    ret

Activate:
    ld   a, [wNoteKey]
    call KeyPointer
    inc  hl
    inc  hl
    ldi  a, [hl]
    ld   c, [hl]
    and  $C0
    jr   z, .char
    cp   $40
    jr   z, .stamp
    ld   a, c
    cp   1
    jr   z, .space
    cp   2
    jr   z, Backspace
    cp   3
    jr   z, NewLine
    jp   SaveExit
.space:
    ld   a, $20
    jr   TypeChar
.char:
    ld   a, c
    jr   TypeChar
.stamp:
    ld   b, $00
    ld   hl, NoteStampOffsets
    add  hl, bc
    ld   a, [hl]
    ld   hl, NoteStamps
    add  a, l
    ld   l, a
    jr   nc, .stampChar
    inc  h
.stampChar:
    ldi  a, [hl]
    and  a
    ret  z
    push hl
    call TypeChar
    pop  hl
    jr   .stampChar

TypeChar:
    ld   b, a
    ld   a, [wNotePos]
    cp   NOTE_LENGTH
    ret  nc
    ld   e, a
    inc  a
    ld   [wNotePos], a
    ld   d, $00
    ld   hl, wNoteBuf
    add  hl, de
    ld   [hl], b
    ret

NewLine:
    ld   a, [wNotePos]
    cp   LINE_LENGTH
    ret  nc
    ld   a, LINE_LENGTH
    ld   [wNotePos], a
    ret

; Deletes the character before the text cursor. At the start of line 2, deletes the last character of line 1.
Backspace:
    ld   a, [wNotePos]
    and  a
    ret  z
    dec  a
    ld   e, a
    ld   d, $00
    ld   hl, wNoteBuf
    add  hl, de
    cp   LINE_LENGTH - 1
    jr   nz, .delete
.skipEmpty:
    ld   a, [hl]
    and  a
    jr   nz, .delete
    ld   a, e
    and  a
    jr   z, .delete
    dec  e
    dec  hl
    jr   .skipEmpty
.delete:
    xor  a
    ld   [hl], a
    ld   a, e
    ld   [wNotePos], a
    ret

SaveExit:
    ; a note of only spaces is no note
    ld   hl, wNoteBuf
    ld   b, NOTE_LENGTH
    ld   c, $00
.scan:
    ldi  a, [hl]
    and  $DF
    or   c
    ld   c, a
    dec  b
    jr   nz, .scan
    ld   a, c
    and  a
    jr   nz, .write
    ld   hl, wNoteBuf
    ld   b, NOTE_LENGTH
.clear:
    ldi  [hl], a
    dec  b
    jr   nz, .clear
.write:
    ld   a, [wNoteCell]
    call NoteAddress
    ld   de, wNoteBuf
    ld   b, NOTE_LENGTH
.copy:
    ld   a, [de]
    ldi  [hl], a
    inc  de
    dec  b
    jr   nz, .copy
    call SramOff
    ld   a, JINGLE_VALIDATE
    ldh  [hJingle], a
    ; fall through

; Leaves the editor: the map screen is loaded again (like when it is opened) and the cursor put back.
ExitEditor:
    xor  a
    ld   [wNoteState], a
    ld   a, [wNoteCell]
    ld   [wNoteRestore], a
    ld   a, $01
    ld   [wSelectHeld], a   ; makes the next call a new visit of the map
    ld   a, $04
    ld   [wTransition], a
    ld   a, $01
    ld   [wGameplaySub], a
    ret

; Text lines to the background map. nz: the draw command buffer was busy.
QueueText:
    ld   a, [wDrawCommandsSize]
    and  a
    ret  nz
    ld   hl, wDrawCommandsSize + 1
    ld   de, wNoteBuf
    ld   bc, $9800 + TEXT_ROW1 * 32 + TEXT_COL
    call .line
    ld   bc, $9800 + TEXT_ROW2 * 32 + TEXT_COL
    call .line
    xor  a
    ld   [hl], a
    ld   a, 2 * (3 + LINE_LENGTH)
    ld   [wDrawCommandsSize], a
    xor  a
    ret
.line:
    ld   a, b
    ldi  [hl], a
    ld   a, c
    ldi  [hl], a
    ld   a, LINE_LENGTH - 1
    ldi  [hl], a
    ld   b, LINE_LENGTH
.char:
    ld   a, [de]
    inc  de
    push hl
    ld   hl, NoteCodepointToTile
    add  a, l
    ld   l, a
    jr   nc, .noCarry
    inc  h
.noCarry:
    ld   a, [hl]
    pop  hl
    ldi  [hl], a
    dec  b
    jr   nz, .char
    ret

; Palettes of the text, the text cursor and the selected key. nz: the buffer was busy.
QueueAttrs:
    ld   a, [wDrawCommandsVRAM1Size]
    and  a
    ret  nz
    ld   hl, wDrawCommandsVRAM1Size + 1
    ld   de, $9800 + TEXT_ROW1 * 32 + TEXT_COL
    ld   bc, (LINE_LENGTH << 8) | ATTR_TEXT
    call QueueFill
    ld   de, $9800 + TEXT_ROW2 * 32 + TEXT_COL
    call QueueFill
    ld   a, [wNotePos]
    cp   NOTE_LENGTH
    jr   nc, .noCursor
    ld   de, $9800 + TEXT_ROW1 * 32 + TEXT_COL
    cp   LINE_LENGTH
    jr   c, .line1
    sub  LINE_LENGTH
    ld   de, $9800 + TEXT_ROW2 * 32 + TEXT_COL
.line1:
    add  a, e
    ld   e, a
    ld   bc, $0100 | ATTR_HIGHLIGHT
    call QueueFill
.noCursor:
    ld   a, [wNotePrevKey]
    call KeyAddress
    ld   c, ATTR_KEYS
    call QueueFill
    ld   a, [wNoteKey]
    ld   [wNotePrevKey], a
    call KeyAddress
    ld   c, ATTR_HIGHLIGHT
    call QueueFill
    xor  a
    ld   [hl], a
    ld   a, l
    sub  LOW(wDrawCommandsVRAM1Size + 1)
    ld   [wDrawCommandsVRAM1Size], a
    xor  a
    ret

; Draw command: fill b bytes at de with c. hl = buffer.
QueueFill:
    ld   a, d
    ldi  [hl], a
    ld   a, e
    ldi  [hl], a
    ld   a, b
    dec  a
    or   $40
    ldi  [hl], a
    ld   a, c
    ldi  [hl], a
    ret

; de = background map address of key a, b = its width. Keeps hl.
KeyAddress:
    push hl
    call KeyPointer
    ldi  a, [hl]
    ld   e, a
    ld   d, $00
    sla  e
    rl   d
    sla  e
    rl   d
    sla  e
    rl   d
    sla  e
    rl   d
    sla  e
    rl   d
    ldi  a, [hl]
    add  a, e
    ld   e, a
    ld   a, d
    adc  a, $98
    ld   d, a
    ld   a, [hl]
    and  $3F
    ld   b, a
    pop  hl
    ret

NotePalettes:
    dw   $7FFF, $5294, $294A, $3484     ; 5: text field
    dw   $0000, $294A, $5294, $037F     ; 6: highlight (black on yellow)
    dw   $7FFF, $5294, $294A, $3000     ; 7: keys

; 4x4 dot in the top right corner of the cell: black ring (color 1), pink inside (color 3), cursor palette
MarkerDot:
    db   $00, $00, $0F, $00, $0F, $06, $0F, $06, $0F, $00, $00, $00, $00, $00, $00, $00

