"""Text mode Instant: a whole text box appears at once, and the pause after scrolling to the next box
is removed, so A/B goes straight on.

The game draws one letter per frame: the letter's tile and map entry go into the draw command list
(wDrawCommand, $D601) that the vblank handler copies to VRAM. Here, after each letter, the list is
copied to VRAM right away (waiting for the LCD to allow VRAM access) and the next letter is drawn in
the same frame, until the box is full or the text stops.

Hook: the two "call ExecuteDialog" (00:0AA1, 00:101F; bank $0F, the font, is selected there) call a
stub in bank 0 ($0051, unused bytes after the timer interrupt vector), which runs InstantDialog in
bank $37 through FarCall37. ExecuteDialog needs bank $0F as the current bank (it reads the font
through ReloadSavedBank), so it is called through a small trampoline written to WRAM.
"""
import binascii
from assembler import ASM
import patches.controls

BANK, ADDR, END = 0x37, 0x7B00, 0x7C00
STUB = 0x0051
TRAMPOLINE = 0xDEC8  # WRAM, 13 bytes


def instantText(rom):
    trampoline = ASM("""
        ld   a, $0F
        call $080C          ; SwitchBank (also sets wCurrentBank, used to read the font)
        call $2321          ; ExecuteDialog
        ld   a, $37
        jp   $080C
    """, TRAMPOLINE)
    if isinstance(trampoline, bytes):
        trampoline = trampoline.decode()
    size = len(trampoline) // 2
    code = ASM("""
        ld   hl, trampoline
        ld   de, $%(tramp)04X
        ld   c, $%(size)02X
    copyTrampoline:
        ldi  a, [hl]
        ld   [de], a
        inc  de
        dec  c
        jr   nz, copyTrampoline
        call $%(tramp)04X   ; the normal dialog step
        ld   b, 40          ; at most 40 more letters this frame
    letterLoop:
        ld   a, [$C19F]     ; wDialogState
        and  $0F
        cp   $06            ; drawing letters
        ret  nz
        push bc
        call flush
        jr   c, endLoop
        call $%(tramp)04X
        pop  bc
        dec  b
        jr   nz, letterLoop
        ret
    endLoop:
        pop  bc
        ret

    ; Copy the draw command list to VRAM now. Carry: a command we do not handle, left for vblank.
    flush:
        ldh  a, [$FF4F]     ; rVBK
        push af
        xor  a
        ldh  [$FF4F], a
        ld   de, $D601      ; wDrawCommand
    nextCommand:
        ld   a, [de]
        and  a
        jr   z, flushed
        ld   h, a
        inc  de
        ld   a, [de]
        ld   l, a
        inc  de
        ld   a, [de]
        inc  de
        bit  7, a
        jr   nz, unhandled
        bit  6, a
        jr   nz, unhandled
        and  $3F
        inc  a
        ld   c, a
    copyByte:
        ldh  a, [$FF41]     ; rSTAT: wait for mode 0 or 1 (VRAM accessible)
        and  $02
        jr   nz, copyByte
        ld   a, [de]
        ldi  [hl], a
        inc  de
        dec  c
        jr   nz, copyByte
        jr   nextCommand
    flushed:
        xor  a
        ld   [$D600], a    ; wDrawCommandsSize
        ld   [$D601], a
        pop  af
        ldh  [$FF4F], a
        and  a              ; no carry
        ret
    unhandled:
        pop  af
        ldh  [$FF4F], a
        scf
        ret

    trampoline:
        db   %(bytes)s
    """ % {"tramp": TRAMPOLINE, "size": size,
           "bytes": ", ".join("$%s" % trampoline[n:n + 2] for n in range(0, len(trampoline), 2))}, ADDR)
    code = binascii.unhexlify(code)
    start = ADDR - 0x4000
    assert ADDR + len(code) <= END, "instant text code too large"
    assert all(b == 0 for b in rom.banks[BANK][start:start + len(code)])
    rom.banks[BANK][start:start + len(code)] = code
    patches.controls.addFarCall37(rom)

    rom.patch(0x00, STUB, "00" * 6, ASM("ld hl, $%04X\njp $%04X" % (ADDR, patches.controls.FARCALL_ADDR)))
    rom.patch(0x00, 0x0AA1, ASM("call $2321"), ASM("call $%04X" % STUB))
    rom.patch(0x00, 0x101F, ASM("call $2321"), ASM("call $%04X" % STUB))
    # No pause after scrolling to the next box (DialogBeginScrolling)
    rom.patch(0x00, 0x2760, ASM("ld a, $08"), ASM("ld a, $00"))
