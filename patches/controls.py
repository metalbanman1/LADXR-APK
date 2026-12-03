import os
from assembler import ASM, Assembler

# Bank and address of the extra item buttons code (patches/controls.asm).
# Bank $37 only holds photo album code up to $5CE3 in the original game.
CONTROLS_BANK = 0x37
CONTROLS_ADDR = 0x6000
# Bank 0: free bytes at the end, used for a trampoline into the controls bank.
FARCALL_ADDR = 0x3FEF
# Bank $20: free bytes after the tables that patches.inventory adds (advancedInventorySubscreen uses $7F00+).
HUD_STUB_ADDR = 0x7EA0


def addExtraItemButtons(rom):
    """Lets X/Y/L1/R1/L2/R2 (or Select + A/B/d-pad) each use an item bound on the pause screen."""
    asm = Assembler()
    asm.processFile(os.path.dirname(__file__), "controls.asm", base_address=CONTROLS_ADDR, bank=CONTROLS_BANK)
    asm.link()
    sections = list(asm.getSections())
    assert len(sections) == 1
    code = sections[0].data
    assert len(code) < 0x2000, "controls code too large: %d bytes" % len(code)
    bank = rom.banks[CONTROLS_BANK]
    start = CONTROLS_ADDR - 0x4000
    assert all(b == 0 for b in bank[start:start + len(code)]), "bank $37 space is not free"
    bank[start:start + len(code)] = code

    # FarCall37: call hl in bank $37 and return to the bank in wCurrentBank.
    rom.patch(0x00, FARCALL_ADDR, "00" * 17, ASM("""
        ld   a, [$DBAF]
        push af
        ld   a, $37
        call $080C
        call jumpHL
        pop  af
        jp   $080C
    jumpHL:
        jp   hl
    """, FARCALL_ADDR))

    # ReadJoypadState: replace the joypad reading with the controls code.
    rom.patch(0x00, 0x2852, 0x2887, ASM("""
        ld   hl, $%04X
        call $%04X
        ret
    """ % (CONTROLS_ADDR, FARCALL_ADDR)), fill_nop=True)

    # DrawInventorySlots: in normal gameplay the HUD shows the items bound to Y and X instead of B and A.
    rom.patch(0x20, 0x1C9E, ASM("ld hl, $DB00\nadd hl, bc\nld a, [hl]"), ASM("call $%04X\nnop\nnop" % HUD_STUB_ADDR))
    rom.patch(0x20, HUD_STUB_ADDR - 0x4000, "00" * 30, ASM("""
        ld   hl, $DB00
        add  hl, bc
        ld   a, c
        cp   $02
        jr   nc, normal
        ld   a, [$DB95]
        cp   $0B
        jr   nz, normal
        ld   a, [$DE20]
        cp   $C3
        jr   nz, normal
        ld   hl, $DE2A
        add  hl, bc
    normal:
        ld   a, [hl]
        ret
    """, HUD_STUB_ADDR), fill_nop=True)
