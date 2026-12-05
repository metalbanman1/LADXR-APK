import os
import assembler
from assembler import ASM, Assembler

# Bank and address of the extra item buttons code (patches/controls.asm).
# Bank $37 only holds photo album code up to $5CE3 in the original game.
CONTROLS_BANK = 0x37
CONTROLS_ADDR = 0x6000
# Bank 0: free bytes at the end, used for a trampoline into the controls bank.
FARCALL_ADDR = 0x3FEF
# Bank $20: free bytes after the tables that patches.inventory adds (advancedInventorySubscreen uses $7F00+).
HUD_STUB_ADDR = 0x7EA0


# Bank 2: free bytes after the code of the original game (ends at $7CA0).
LIFT_STUB_ADDR = 0x7D00


def fixShieldDisplay(rom):
    """Link's sprite shows the shield he owns, also when it is not equipped (from Super Awakening)."""
    rom.patch(0x00, 0x1A9A, ASM("ld a, [$C15A]"), ASM("ld a, [$DB44]"))


def setConstants(settings):
    """Assembler constants for controls.asm, and for the bank $3E main loop hook (multiworld.asm)."""
    assembler.const("ITEM_BUTTONS", 1 if settings.itembuttons else 0)
    assembler.const("QUICK_DASH", 1 if settings.quickdash in ('dash', 'both') else 0)
    assembler.const("QUICK_JUMP", 1 if settings.quickdash in ('jump', 'both') else 0)
    assembler.const("QUICK_DOUBLE_TAP", 1 if settings.quickdash != 'none' else 0)
    assembler.const("QUICK_LIFT", 1 if settings.quicklift else 0)
    assembler.const("QUICK_RESTOCK", 1 if settings.quickrestock else 0)
    assembler.const("SEASHELL_SENSOR", 1 if settings.seashellsensor else 0)
    from locations.constants import CHEST_ITEMS
    assembler.const("START_ITEM_1", CHEST_ITEMS[settings.startitem1] if settings.startitem1 else 0xFF)
    assembler.const("START_ITEM_2", CHEST_ITEMS[settings.startitem2] if settings.startitem2 else 0xFF)
    assembler.const("ENEMY_STATS_RAMP", 1 if settings.enemyhealth == 'ramp' or settings.enemydamage == 'ramp' else 0)


def addFarCall37(rom):
    """FarCall37 (bank 0): call hl in bank $37 and return to the bank in wCurrentBank. Installed once."""
    code = ASM("""
        ld   a, [$DBAF]
        push af
        ld   a, $37
        call $080C
        call jumpHL
        pop  af
        jp   $080C
    jumpHL:
        jp   hl
    """, FARCALL_ADDR)
    if rom.banks[0][FARCALL_ADDR:FARCALL_ADDR + 17].hex().upper() == code.upper():
        return
    rom.patch(0x00, FARCALL_ADDR, "00" * 17, code)


def addControls(rom, settings):
    """Extra item buttons and the quick dash/jump/lift/restock options, see controls.asm.
    setConstants() must have been called before."""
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

    addFarCall37(rom)

    # ReadJoypadState: replace the joypad reading with the controls code.
    rom.patch(0x00, 0x2852, 0x2887, ASM("""
        ld   hl, $%04X
        call $%04X
        ret
    """ % (CONTROLS_ADDR, FARCALL_ADDR)), fill_nop=True)

    if settings.quicklift:
        # Where Link pushes against an object and the game checks for a liftable rock (02:72D1), tell the
        # controls code. Keeps the original behaviour, including LADXR's removal of the "heavy" message.
        skip_message = rom.banks[0x02][0x32D3] == 0x18  # patches.aesthetics.removeNagMessages turned the jr nz into a jr
        rom.patch(0x02, 0x32D1, "FE20" + ("18" if skip_message else "20") + "25", ASM("call $%04X\nnop" % LIFT_STUB_ADDR))
        rom.patch(0x02, LIFT_STUB_ADDR - 0x4000, "00" * 24, ASM("""
            cp   $20
            jr   nz, skip
            ld   a, $01
            ld   [$DE36], a
            ld   a, $20
            %s
        skip:
            inc  sp
            inc  sp
            jp   $72FA
        """ % ("jr skip" if skip_message else "ret"), LIFT_STUB_ADDR), fill_nop=True)

    if not settings.itembuttons:
        return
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
