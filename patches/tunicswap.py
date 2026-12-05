"""Tunic swap on the inventory: hold Select (the status window) and press A to switch to the next tunic
you have (green -> red -> blue), every A press cycles on.

InventoryStatusHandler (20:65A8) shows the status window while Select is held; there the A press calls
CycleTunic (bank $3E main.asm, rst 8 $19) through a small routine in free space of bank $20.
"""
from assembler import ASM

STUB_ADDR = 0x7E83  # bank $20: free between the tables of patches/inventory.py ($7E73-$7E82, $7E90-)


def addTunicSwap(rom):
    stub = ASM("""
        ldh  a, [$FFCC]     ; hJoypadState: buttons pressed this frame
        and  $10            ; A
        ret  z
        ld   a, $19         ; CycleTunic
        rst  8
        ret
    """, STUB_ADDR)
    rom.patch(0x20, STUB_ADDR - 0x4000, "00" * (len(stub) // 2), stub)
    # InventoryStatusHandler: Select held -> the stub, else close the status window as before
    rom.patch(0x20, 0x25AE, ASM("""
        ldh  a, [$FFCB]     ; hPressedButtonsMask
        and  $40            ; Select
        jr   nz, $03
        call $6683          ; IncrementGameplaySubtype_20
        ret
    """), ASM("""
        ldh  a, [$FFCB]
        and  $40
        jp   nz, $%04X
        jp   $6683
    """ % STUB_ADDR))
