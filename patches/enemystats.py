"""Enemy health and damage (settings enemyhealth, enemydamage).

Easier / Harder / Random: every health group used by regular enemies (patches.enemizer.ENEMIES) gets
its own random multiplier: 50-100%, 100-300% or 50-300% (InitialHealthForGroup and
EntityDamagesForGroup in bank 3; bosses and minibosses have their own groups and stay as they are).

Ramp: multiplied by (4 + instruments) / 4, from normal up to 3x with 8 instruments. Done by RAMP_CODE
in bank $37, called every frame from the bank $3E main loop (multiworld.asm, ENEMY_STATS_RAMP):
- health: an enemy in a newly used entity slot gets its health multiplied once;
- damage: when Link was just hit by an enemy (the invincibility counter went up), the damage that is
  waiting to be subtracted is multiplied.
"""
import binascii
from assembler import ASM
from patches.enemizer import ENEMIES
import patches.controls

HEALTH_GROUP_FOR_ENTITY = 0x01F6  # bank 3
INITIAL_HEALTH = 0x07BC
DAMAGE = 0x07F1
GROUP_COUNT = 0x35
RANGES = {'easier': (0.5, 1.0), 'harder': (1.0, 3.0), 'random': (0.5, 3.0)}
RAMP_BANK, RAMP_ADDR, RAMP_END = 0x37, 0x7C00, 0x7E00
MARKS = 0xDEB4      # 16 bytes: the entity slot's health was scaled
LAST_INVINCIBLE = 0xDEC4
LAST_ROOM = 0xDEC5  # 2 bytes: room and map the marks belong to


def enemyGroups(rom):
    """Health groups of the regular enemies, without groups that other entities with health use too."""
    bank = rom.banks[0x03]
    groups = {bank[HEALTH_GROUP_FOR_ENTITY + e] for e in ENEMIES}
    return sorted(g for g in groups if g < GROUP_COUNT and bank[INITIAL_HEALTH + g] not in (0x00, 0xFF))


def _scaleTable(rom, rnd, table, groups, mode):
    low, high = RANGES[mode]
    bank = rom.banks[0x03]
    for g in groups:
        value = bank[table + g]
        if value in (0, 0xFF):
            continue
        bank[table + g] = max(1, min(0xFE, round(value * rnd.uniform(low, high))))


def needsRamp(settings):
    return settings.enemyhealth == 'ramp' or settings.enemydamage == 'ramp'


def changeEnemyStats(rom, rnd, settings):
    groups = enemyGroups(rom)
    if settings.enemyhealth in RANGES:
        _scaleTable(rom, rnd, INITIAL_HEALTH, groups, settings.enemyhealth)
    if settings.enemydamage in RANGES:
        _scaleTable(rom, rnd, DAMAGE, groups, settings.enemydamage)
    if not needsRamp(settings):
        return
    flags = bytes(1 if g in groups else 0 for g in range(GROUP_COUNT))
    health = """
        ; A new room (or map): forget the marks of the previous one
        ldh  a, [$FFF6]         ; hMapRoom
        ld   hl, $%(lastroom)04X
        cp   [hl]
        jr   nz, newRoom
        inc  hl
        ldh  a, [$FFF7]         ; hMapId
        cp   [hl]
        jr   z, sameRoom
    newRoom:
        ldh  a, [$FFF6]
        ld   hl, $%(lastroom)04X
        ldi  [hl], a
        ldh  a, [$FFF7]
        ld   [hl], a
        ld   hl, $%(marks)04X
        ld   e, $10
        xor  a
    clearLoop:
        ldi  [hl], a
        dec  e
        jr   nz, clearLoop
    sameRoom:
        ld   c, $00
    slotLoop:
        ld   b, $00
        ld   hl, $C280          ; wEntitiesStatusTable
        add  hl, bc
        ld   a, [hl]
        ld   hl, $%(marks)04X
        add  hl, bc
        and  a
        jr   nz, active
        ld   [hl], a            ; free slot: forget the mark
        jr   nextSlot
    active:
        cp   $05                ; only once the entity is set up and active
        jr   nz, nextSlot
        ld   a, [hl]
        and  a
        jr   nz, nextSlot       ; already scaled
        inc  [hl]
        ld   hl, $C4D0          ; wEntitiesHealthGroup
        add  hl, bc
        ld   a, [hl]
        cp   $%(count)02X
        jr   nc, nextSlot
        push bc
        ld   c, a
        ld   hl, groupFlags
        add  hl, bc
        pop  bc
        ld   a, [hl]
        and  a
        jr   z, nextSlot
        ld   hl, $C360          ; wEntitiesHealthTable
        add  hl, bc
        ld   a, [hl]
        call scale
        ld   [hl], a
    nextSlot:
        inc  c
        ld   a, c
        cp   $10
        jr   nz, slotLoop
    """
    damage = """
        ld   hl, $%(last)04X
        ld   a, [$DBC7]         ; wInvincibilityCounter
        ld   e, [hl]
        ld   [hl], a
        cp   e
        ret  z
        ret  c                  ; not just hit
        ld   hl, $DB94          ; wSubtractHealthBuffer
        ld   a, [hl]
        and  a
        ret  z
        call scale
        ld   [hl], a
    """
    code = ASM(("""
        ; d = instruments
        ld   d, $00
        ld   e, $08
        ld   hl, $DB65
    countLoop:
        ldi  a, [hl]
        and  $02
        jr   z, noInstrument
        inc  d
    noInstrument:
        dec  e
        jr   nz, countLoop
    """ + (health if settings.enemyhealth == 'ramp' else "")
        + (damage if settings.enemydamage == 'ramp' else "") + """
        ret

    ; a = a * (4 + d) / 4, at most $FE; keeps hl, bc, d
    scale:
        push hl
        push bc
        ld   c, a
        ld   b, $00
        ld   hl, $0000
        ld   a, d
        add  a, $04
    mulLoop:
        add  hl, bc
        dec  a
        jr   nz, mulLoop
        srl  h
        rr   l
        srl  h
        rr   l
        ld   a, h
        and  a
        ld   a, l
        jr   z, noClamp
        ld   a, $FE
    noClamp:
        cp   $FF
        jr   c, done
        ld   a, $FE
    done:
        pop  bc
        pop  hl
        ret
    groupFlags:
        db   %(flags)s
    """) % {"marks": MARKS, "count": GROUP_COUNT, "last": LAST_INVINCIBLE, "lastroom": LAST_ROOM,
            "flags": ", ".join("$%02X" % f for f in flags)}, RAMP_ADDR)
    code = binascii.unhexlify(code)
    start = RAMP_ADDR - 0x4000
    assert RAMP_ADDR + len(code) <= RAMP_END, "enemy ramp code too large"
    assert all(b == 0 for b in rom.banks[RAMP_BANK][start:start + len(code)])
    rom.banks[RAMP_BANK][start:start + len(code)] = code
    patches.controls.addFarCall37(rom)
