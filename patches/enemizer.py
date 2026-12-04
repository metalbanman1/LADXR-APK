"""Enemizer with control over where enemies change and how strong they are.

Settings: enemies (where: overworld / dungeons = every indoor room / both), enemydifficulty (similar,
easier, harder, random) and annoyingenemies (include / exclude).

Each enemy type in a room is swapped for one random type (all enemies of that type in the room become
the new type), as long as the graphics of everything in the room still fit the room's 4 sprite slots.
Indoors, an enemy only becomes an enemy with the same kill requirement in the logic
(logic/requirements.py enemy_requirements), so the logic never needs other items. Side-view rooms,
the overworld rooms the logic needs, bosses, minibosses and anything not listed below stay as they are.
"""
from roomEditor import RoomEditor, ObjectWarp
from logic.requirements import RequirementsSettings
import entityData
import patches.enemies

WEAK, MEDIUM, STRONG = 0, 1, 2
ENEMIES = {  # entity id: (tier, logic enemy requirement name or None)
    0x09: (WEAK, "OCTOROK"),
    0x19: (WEAK, "KEESE"),
    0x1B: (WEAK, "ZOL"),
    0x1C: (WEAK, "GEL"),
    0x9B: (WEAK, "HIDING_ZOL"),
    0x9F: (WEAK, None),  # GOOMBA
    0xC6: (WEAK, "SAND_CRAB"),
    0xCC: (WEAK, "FISH"),
    0xA1: (WEAK, "SNAKE"),
    0xBB: (WEAK, "BUSH_CRAWLER"),
    0x0B: (MEDIUM, "MOBLIN"),
    0x14: (MEDIUM, "MOBLIN_SWORD"),
    0x0D: (MEDIUM, "TEKTITE"),
    0x99: (MEDIUM, "TEKTITE"),  # WATER_TEKTITE
    0x0E: (MEDIUM, "LEEVER"),
    0x12: (MEDIUM, "GHINI"),
    0x1A: (MEDIUM, "STALFOS_AGGRESSIVE"),
    0x1E: (MEDIUM, "STALFOS_EVASIVE"),
    0xAE: (MEDIUM, "WINGED_OCTOROK"),
    0xA0: (MEDIUM, None),  # PEAHAT
    0xB9: (MEDIUM, "BUZZ_BLOB"),
    0x29: (MEDIUM, "MINI_MOLDORM"),
    0xF3: (MEDIUM, "HOPPER"),
    0xE3: (MEDIUM, "POKEY"),
    0x9C: (MEDIUM, "STAR"),
    0xBA: (MEDIUM, "BOMBER"),
    0x55: (MEDIUM, "BOUNCING_BOMBITE"),
    0x56: (MEDIUM, "TIMER_BOMBITE"),
    0x0F: (STRONG, "ARMOS_STATUE"),
    0x1F: (STRONG, "GIBDO"),
    0x24: (STRONG, "IRON_MASK"),
    0x28: (STRONG, "MIMIC"),
    0x57: (STRONG, "PAIRODD"),
    0x91: (STRONG, "ANTI_KIRBY"),
    0xBD: (STRONG, "VIRE"),
    0xF2: (STRONG, "FLYING_HOPPER_BOMBS"),
    0xEC: (STRONG, "COLOR_GHOUL_RED"),
    0xED: (STRONG, "COLOR_GHOUL_GREEN"),
    0xEE: (STRONG, "COLOR_GHOUL_BLUE"),
    0x23: (STRONG, "LIKE_LIKE"),
    0x21: (STRONG, "WIZROBE"),
    0x18: (STRONG, "POLS_VOICE"),
    0x15: (STRONG, None),  # ANTI_FAIRY
}
ANNOYING = {0x23, 0x15, 0x18, 0x21, 0x55, 0x56}  # Like Like, Anti-Fairy, Pols Voice, Wizrobe, Bombites
WATER = {0x99, 0xCC}  # only in water, and water spots only get these
GOOMBA = 0x9F
OVERWORLD_LOGIC_ROOMS = {0x24, 0xE2, 0xF2, 0x5A, 0x58}  # the logic needs their enemies (as patches.enemies)
ROOM_COUNT = 0x316


INDOOR_SPRITES = None  # set by randomizeEnemies: the original indoor sprite sheets
STRICT_INDOOR = False   # True: also keep unused indoor sprite slots unused


def _sideViewRooms(rom):
    rooms = set()
    for room in range(ROOM_COUNT):
        if room == 0x2FF:
            continue
        for obj in RoomEditor(rom, room).objects:
            if isinstance(obj, ObjectWarp) and obj.warp_type == 2:
                rooms.add(obj.room)
    return rooms


def _spriteData(entity, re):
    data = entityData.SPRITE_DATA.get(entity)
    if callable(data):
        data = data(re)
    if data is None:
        return []
    return [(data[m], {data[m + 1]} if isinstance(data[m + 1], int) else set(data[m + 1])) for m in range(0, len(data), 2)]


def _fits(slots, entity, re):
    return all(slots[idx] is None or slots[idx] & value for idx, value in _spriteData(entity, re))


def _use(slots, entity, re):
    for idx, value in _spriteData(entity, re):
        slots[idx] = value if slots[idx] is None else slots[idx] & value


def _tierAllowed(difficulty, original, candidate):
    if difficulty == 'similar':
        return candidate == original
    if difficulty == 'easier':
        return candidate <= original
    if difficulty == 'harder':
        return candidate >= original
    return True


def _fixedSlots(room, re):
    """Sprite slots that patches.aesthetics.updateSpriteData sets for the room whatever its entities.
    Indoors the room keeps the sprite sheets it has (the table of indoor sprite sheets is full), so only
    enemies whose graphics are in those sheets can come in."""
    slots = [None, None, None, None]
    if room >= 0x100 and INDOOR_SPRITES is not None:
        for n, sheet in enumerate(INDOOR_SPRITES[room - 0x100]):
            if sheet != 0xFF or STRICT_INDOOR:
                slots[n] = {sheet}
    if room < 0x100 and any(obj.type_id == 0xC5 for obj in re.objects):  # pushable gravestone
        slots[3] = {0x82}
    if room == 0x00E:  # D7 entrance opening
        slots[2], slots[3] = {0xD6}, {0xD7}
    if 0x211 <= room <= 0x21E:  # D7 ball
        slots[0] = {0x66}
    return slots


def _valid(room, re, types, replacements):
    slots = _fixedSlots(room, re)
    for e in types:
        e = replacements.get(e, e)
        if not _fits(slots, e, re):
            return False
        _use(slots, e, re)
    return True


def _pickRoom(rnd, settings, room, re, types, to_replace, pool, req):
    """Replacements for the enemy types of one room, or {} when nothing fits the sprite slots."""
    def candidatesFor(e, slots, any_tier=False):
        return [c for c in pool
                if (any_tier or _tierAllowed(settings.enemydifficulty, ENEMIES[e][0], ENEMIES[c][0]))
                and (c in WATER) == (e in WATER)
                and (room < 0x100 or (req[e] is not None and req[c] == req[e]))
                and (slots is None or _fits(slots, c, re))]

    for attempt in range(20):
        slots = _fixedSlots(room, re)
        for e in types:
            if e not in ENEMIES:
                _use(slots, e, re)
        order = list(to_replace)
        rnd.shuffle(order)
        # Types without any replacement stay: their graphics first
        stays = [e for e in order if not candidatesFor(e, None)
                 and not (e in ANNOYING and settings.annoyingenemies == 'exclude' and candidatesFor(e, None, True))]
        ok = True
        for e in stays:
            if not _fits(slots, e, re):
                ok = False
                break
            _use(slots, e, re)
        if not ok:
            return {}
        replacements = {}
        for e in order:
            if e in stays:
                continue
            candidates = candidatesFor(e, slots)
            if not candidates and e in ANNOYING and settings.annoyingenemies == 'exclude':
                candidates = candidatesFor(e, slots, True)
            if not candidates:
                if not _fits(slots, e, re):
                    ok = False
                    break
                _use(slots, e, re)  # stays
                continue
            pick = rnd.choice(candidates)
            _use(slots, pick, re)
            replacements[e] = pick
        if ok:
            return replacements
    return {}


def randomizeEnemies(rom, rnd, settings, enemy_swaps=None):
    requirements = RequirementsSettings(settings).enemy_requirements
    req = {e: repr(requirements[name]) if name in requirements else None for e, (tier, name) in ENEMIES.items()}
    pool = sorted(e for e in ENEMIES if settings.annoyingenemies != 'exclude' or e not in ANNOYING)
    side_view = _sideViewRooms(rom)
    global INDOOR_SPRITES
    INDOOR_SPRITES = [bytes(rom.room_sprite_data_indoor[n]) for n in range(ROOM_COUNT - 0x100)]

    rooms = []
    if settings.enemies in ('overworld', 'both'):
        rooms += [room for room in range(0x100) if room not in OVERWORLD_LOGIC_ROOMS]
    if settings.enemies in ('dungeons', 'both'):
        rooms += [room for room in range(0x100, ROOM_COUNT) if room != 0x2FF and room not in side_view]

    shared = {}
    dungeon_of = dungeonRooms(rom) if enemy_swaps is not None else {}
    for room in rooms:
        re = RoomEditor(rom, room)
        types = {e for x, y, e in re.entities}
        if room >= 0x100 and GOOMBA in types:
            continue  # Goombas are (almost) only in side-view rooms
        to_replace = sorted(e for e in types if e in ENEMIES)
        if not to_replace:
            continue
        if room in dungeon_of:
            # Enemy item locks: the dungeon's swaps (the logic expects them), where the sprite sheets allow
            swaps = enemy_swaps.get(dungeon_of[room], {})
            slots = [{sheet} for sheet in INDOOR_SPRITES[room - 0x100]]
            replacements = {e: swaps[e] for e in to_replace if e in swaps and _fits(slots, swaps[e], re)}
            if replacements and _valid(room, re, types, replacements):
                re.entities = [(x, y, replacements.get(e, e)) for x, y, e in re.entities]
                re.store(rom)
            continue
        # Rooms with the same entity list share its storage in the ROM: give them the same replacements
        key = (room >= 0x100, tuple(re.entities))
        replacements = shared.get(key)
        if replacements is None or not _valid(room, re, types, replacements):
            replacements = _pickRoom(rnd, settings, room, re, types, to_replace, pool, req)
            shared.setdefault(key, replacements)
        if replacements:
            re.entities = [(x, y, replacements.get(e, e)) for x, y, e in re.entities]
            re.store(rom)
    if enemy_swaps is not None:
        writeSwaps(rom, enemy_swaps)
    patches.enemies.fixGhoulDoorCheck(rom)


# --- Enemy item locks (setting enemylocks) ---------------------------------------------------------
# Each dungeon gets its own swaps ("in D3 every Keese becomes a Pols Voice"), picked with the world setup
# so the logic can follow: in that dungeon an enemy's kill requirement becomes AND(old enemy, new enemy).
# Picking happens before any ROM is loaded, so it uses enemizer_dungeons.json: per dungeon room (from the
# original game) the enemy types in it and the enemies whose graphics fit its sprite sheets.
import json
import os
import random as _random

LAYOUTS_BANK, LAYOUTS_ADDR = 0x14, 0x0220  # MapLayout0..: 8x8 room ids per indoor map
LAYOUT_DUNGEONS = {0: 1, 1: 2, 2: 3, 3: 4, 4: 5, 5: 6, 6: 7, 7: 8, 12: 7}  # layout: dungeon (12: Eagle's Tower collapsed)
DATA_FILE = os.path.join(os.path.dirname(__file__), "enemizer_dungeons.json")
PROTECTED = {0x28, 0x0F}  # Mimic, Armos statue: part of puzzles, never swapped indoors
SWAPS_BANK, SWAPS_ADDR, SWAPS_END = 0x37, 0x7E00, 0x7F00  # the swaps, for the spoiler log: magic, (dungeon, from, to)*, $FF
SWAPS_MAGIC = 0xE5


def dungeonRooms(rom):
    rooms = {}
    for layout, dungeon in LAYOUT_DUNGEONS.items():
        data = rom.banks[LAYOUTS_BANK][LAYOUTS_ADDR + layout * 64:LAYOUTS_ADDR + layout * 64 + 64]
        base = 0x200 if dungeon in (7, 8) else 0x100
        for value in data:
            if value:
                rooms[base + value] = dungeon
    for room in range(0x300, ROOM_COUNT):
        rooms[room] = 0
    return rooms


def buildDungeonData(rom):
    """The data file for pickDungeonSwaps, from the original ROM."""
    side_view = _sideViewRooms(rom)
    result = {}
    for room, dungeon in sorted(dungeonRooms(rom).items()):
        if room in side_view:
            continue
        re = RoomEditor(rom, room)
        types = sorted({e for x, y, e in re.entities if e in ENEMIES and e not in PROTECTED})
        if not types or GOOMBA in {e for x, y, e in re.entities}:
            continue
        sheets = bytes(rom.room_sprite_data_indoor[room - 0x100])
        slots = [{sheet} for sheet in sheets]
        fits = sorted(c for c in ENEMIES if _fits(slots, c, re))
        result.setdefault(str(dungeon), {})["%03X" % room] = {"types": types, "fits": fits}
    return result


def pickDungeonSwaps(rnd, settings):
    """Per dungeon {enemy: replacement}; every room of the dungeon with that enemy can show the replacement."""
    if not settings.enemylocks or settings.enemies not in ('dungeons', 'both'):
        return None
    data = json.load(open(DATA_FILE))
    pool = sorted(e for e in ENEMIES if settings.annoyingenemies != 'exclude' or e not in ANNOYING)
    swaps = {}
    for dungeon in sorted(data, key=int):
        rooms = data[dungeon]
        present = sorted({e for room in rooms.values() for e in room["types"]})
        dungeon_swaps = {}
        for e in present:
            if ENEMIES[e][1] is None:
                continue
            candidates = [c for c in pool
                          if c != e and c not in PROTECTED and ENEMIES[c][1] is not None
                          and _tierAllowed(settings.enemydifficulty, ENEMIES[e][0], ENEMIES[c][0])
                          and (c in WATER) == (e in WATER)
                          and all(c in room["fits"] for room in rooms.values() if e in room["types"])]
            if candidates:
                dungeon_swaps[e] = rnd.choice(candidates)
        swaps[int(dungeon)] = dungeon_swaps
    return swaps


def dungeonRequirements(r, swaps, dungeon):
    """A copy of the logic requirements for one dungeon: swapped enemies need what both enemies need."""
    if not swaps or not swaps.get(dungeon):
        return r
    import copy
    from logic.requirements import AND
    result = copy.copy(r)
    result.enemy_requirements = dict(r.enemy_requirements)
    for e, c in swaps[dungeon].items():
        name, new_name = ENEMIES[e][1], ENEMIES[c][1]
        result.enemy_requirements[name] = AND(result.enemy_requirements[name], r.enemy_requirements[new_name])
    return result


def writeSwaps(rom, swaps):
    data = bytearray([SWAPS_MAGIC])
    for dungeon, dungeon_swaps in sorted((swaps or {}).items()):
        for e, c in sorted(dungeon_swaps.items()):
            data += bytes([dungeon, e, c])
    data.append(0xFF)
    start = SWAPS_ADDR - 0x4000
    assert SWAPS_ADDR + len(data) <= SWAPS_END, "too many enemy swaps"
    assert all(b == 0 for b in rom.banks[SWAPS_BANK][start:start + len(data)])
    rom.banks[SWAPS_BANK][start:start + len(data)] = data


def readSwaps(rom):
    bank = rom.banks[SWAPS_BANK]
    n = SWAPS_ADDR - 0x4000
    if bank[n] != SWAPS_MAGIC:
        return None
    n += 1
    swaps = {}
    while n < SWAPS_END - 0x4000 and bank[n] != 0xFF:
        dungeon, e, c = bank[n:n + 3]
        swaps.setdefault(dungeon, {})[e] = c
        n += 3
    return swaps


def _name(e):
    name = {0x99: "WATER_TEKTITE", 0x9F: "GOOMBA", 0xA0: "PEAHAT", 0x15: "ANTI_FAIRY"}.get(e, ENEMIES[e][1])
    return name.replace("_", " ").title()


def spoilerLines(rom):
    swaps = readSwaps(rom)
    if not swaps:
        return []
    lines = []
    for dungeon, dungeon_swaps in sorted(swaps.items()):
        if dungeon_swaps:
            lines.append("Enemy swaps D%d: %s" % (dungeon, ", ".join(
                "%s -> %s" % (_name(e), _name(c)) for e, c in sorted(dungeon_swaps.items()))))
    return lines


if __name__ == "__main__":
    import sys
    from romTables import ROMWithTables
    json.dump(buildDungeonData(ROMWithTables(open(sys.argv[1], "rb"))), open(DATA_FILE, "w"), indent=1, sort_keys=True)
