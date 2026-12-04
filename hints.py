from locations.items import *
import explorer
from utils import formatText


hint_text_ids = [
    # Overworld owl statues
    0x1B6, 0x1B7, 0x1B9, 0x1BA, 0x1BB, 0x1BC, 0x1BD, 0x1BE, 0x22D,

    0x288, 0x280,  # D1
    0x28A, 0x289, 0x281,  # D2
    0x282, 0x28C, 0x28B,  # D3
    0x283,  # D4
    0x28D, 0x284,  # D5
    0x285, 0x28F, 0x28E,  # D6
    0x291, 0x290, 0x286,  # D7
    0x293, 0x287, 0x292,  # D8
    0x263,  # D0

    # Hint books
    0x267,  # color dungeon
    0x201,  # Pre open: 0x200
    0x203,  # Pre open: 0x202
    0x205,  # Pre open: 0x204
    0x207,  # Pre open: 0x206
    0x209,  # Pre open: 0x208
    0x20B,  # Pre open: 0x20A
]

hint_items = {POWER_BRACELET, SHIELD, BOW, HOOKSHOT, MAGIC_ROD, PEGASUS_BOOTS, OCARINA, FEATHER, SHOVEL,
              MAGIC_POWDER, BOMB, SWORD, FLIPPERS, TAIL_KEY, ANGLER_KEY, FACE_KEY,
              BIRD_KEY, SLIME_KEY, GOLD_LEAF, BOOMERANG, BOWWOW, ROOSTER, SONG1, SONG2, SONG3}

hints = [
    "{0} is at {1}",
    "If you want {0} start looking in {1}",
    "{1} holds {0}",
    "They say that {0} is at {1}",
    "You might want to look in {1} for a secret",
]
useless_hint = [
    ("Egg", "Mt. Tamaranch"),
    ("Marin", "Mabe Village"),
    ("Marin", "Mabe Village"),
    ("Witch", "Koholint Prairie"),
    ("Mermaid", "Martha's Bay"),
    ("Nothing", "Tabahl Wasteland"),
    ("Animals", "Animal Village"),
    ("Sand", "Yarna Desert"),
]


def addHints(rom, rnd, spots):
    spots = list(sorted(filter(lambda spot: spot.item in hint_items, spots), key=lambda spot: spot.nameId))
    text_ids = hint_text_ids.copy()
    rnd.shuffle(text_ids)
    for text_id in text_ids:
        if len(spots) > 0:
            spot_index = rnd.randint(0, len(spots) - 1)
            spot = spots.pop(spot_index)
            hint = rnd.choice(hints).format("{%s}" % (spot.item), spot.metadata.area)
        else:
            hint = rnd.choice(hints).format(*rnd.choice(useless_hint))
        rom.texts[text_id] = formatText(hint)

    for text_id in range(0x200, 0x20C, 2):
        rom.texts[text_id] = formatText("Read this book?", ask="YES  NO")


# --- "Way of the hero" hints (OoT style), settings.hints != '' ---

JUNK_ITEMS = {SEASHELL, HEART_PIECE, HEART_CONTAINER, BAD_HEART_CONTAINER, MEDICINE, RED_TUNIC, BLUE_TUNIC,
              ARROWS_10, SINGLE_ARROW, MAX_ARROWS_UPGRADE, MAX_BOMBS_UPGRADE, MAX_POWDER_UPGRADE}
JUNK_PREFIXES = ("RUPEES_", "MAP", "COMPASS", "STONE_BEAK")

# How many hints of each kind (when there are enough candidates), the rest are item hints.
WAY_OF_THE_HERO_HINTS = 10
FOOLISH_HINTS = 8
COUNT_HINTS = 5

AREA_RIDDLES = {
    "Mabe Village": "the dreamer's village",
    "Toronbo Shores": "the shore where the hero woke",
    "Mysterious Woods": "the woods of the raccoon",
    "Koholint Prairie": "the field of the restless dead",
    "Ukuku Prairie": "the field where telephones ring",
    "Goponga Swamp": "the swamp of biting flowers",
    "Tal Tal Heights": "the heights below the egg",
    "Tal Tal Mountains": "the stormy peaks",
    "Kanalet Castle": "the castle of golden leaves",
    "Animal Village": "the village where animals talk",
    "Martha's Bay": "the bay of the mermaid",
    "Yarna Desert": "the sands of the great worm",
    "Donut Plains": "the plains around the pond",
    "Pothole Field": "the field full of holes",
    "Rapids Ride": "the wild river",
    "Southern Face Shrine": "the ruins of the south",
    "Tail Cave": "the cave of the tail",
    "Bottle Grotto": "the grotto of the genie",
    "Key Cavern": "the cavern of keys",
    "Angler's Tunnel": "the tunnel of the fisher",
    "Catfish's Maw": "the belly of the great fish",
    "Face Shrine": "the shrine of faces",
    "Eagle's Tower": "the tower of the bird",
    "Turtle Rock": "the rock that breathes fire",
    "Color Dungeon": "the dungeon of colors",
}

ITEM_RIDDLES = {
    POWER_BRACELET: "a band of strength", SHIELD: "a sturdy guard", BOW: "a hunter's weapon",
    HOOKSHOT: "a chain that pulls", MAGIC_ROD: "a rod of fire", PEGASUS_BOOTS: "boots of speed",
    OCARINA: "a vessel for songs", FEATHER: "a feather that defies the ground", SHOVEL: "a tool for digging",
    MAGIC_POWDER: "a sprinkle of magic", BOMB: "an explosive surprise", SWORD: "a hero's blade",
    FLIPPERS: "a swimmer's friend", BOOMERANG: "a weapon that returns", BOWWOW: "a hungry friend",
    ROOSTER: "a bird that flies again", TOADSTOOL: "a sleepy mushroom", GOLD_LEAF: "a golden leaf",
    TAIL_KEY: "a key with a tail", ANGLER_KEY: "a key for the fisher", FACE_KEY: "a key with a face",
    BIRD_KEY: "a key with wings", SLIME_KEY: "a slimy key",
    SONG1: "a song of waking", SONG2: "a dance of the frog man", SONG3: "a song of the soul",
    TRADING_ITEM_YOSHI_DOLL: "a dinosaur doll", TRADING_ITEM_RIBBON: "a pretty ribbon",
    TRADING_ITEM_DOG_FOOD: "a meal for a dog", TRADING_ITEM_BANANAS: "a monkey's meal",
    TRADING_ITEM_STICK: "a plain stick", TRADING_ITEM_HONEYCOMB: "something sweet",
    TRADING_ITEM_PINEAPPLE: "a spiky fruit", TRADING_ITEM_HIBISCUS: "a red flower",
    TRADING_ITEM_LETTER: "a letter to someone", TRADING_ITEM_BROOM: "a sweeper's tool",
    TRADING_ITEM_FISHING_HOOK: "a fisher's hook", TRADING_ITEM_NECKLACE: "a lost treasure",
    TRADING_ITEM_SCALE: "a mermaid's scale", TRADING_ITEM_MAGNIFYING_GLASS: "a lens of truth",
}

NUMBERS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]


def _isJunk(item):
    return item in JUNK_ITEMS or item.startswith(JUNK_PREFIXES)


def _itemRiddle(item):
    if item in ITEM_RIDDLES:
        return ITEM_RIDDLES[item]
    if item.startswith("NIGHTMARE_KEY"):
        return "a nightmare's key"
    if item.startswith("KEY"):
        return "a small key"
    if item.startswith("INSTRUMENT"):
        return "an instrument of the sirens"
    return "something useful"


def _ownDungeonKey(spot):
    """A small or nightmare key in its own dungeon (always there, so not a useful hint)."""
    item = spot.item
    if not (item.startswith("KEY") or item.startswith("NIGHTMARE_KEY")) or not item[-1].isdigit():
        return False
    return spot.location.dungeon is not None and spot.location.dungeon == int(item[-1])


def requiredSpots(logic, spots):
    """Spots whose item is needed to beat the game: without it, the Wind Fish can no longer be reached."""
    def beatable():
        e = explorer.Explorer()
        e.visit(logic.start)
        return logic.windfish in e.getAccessableLocations()

    if not beatable():
        return []
    required = []
    for spot in spots:
        if spot.item is None or _isJunk(spot.item):
            continue
        item = spot.item
        spot.item = None
        try:
            if not beatable():
                required.append(spot)
        finally:
            spot.item = item
    return required


def addWayOfTheHeroHints(rom, rnd, logic, style):
    """OoT style hints on the owl statues and library books.
    style: 'plain' (exact names), 'riddle' (riddles for items and areas) or 'mixed' (riddle items, plain areas)."""
    spots = [spot for spot in logic.iteminfo_list
             if spot.item is not None and len(spot.getOptions()) > 1 and spot.metadata.area]
    required = [spot for spot in requiredSpots(logic, spots) if not _ownDungeonKey(spot)]

    def area(name):
        return AREA_RIDDLES.get(name, name) if style == 'riddle' else name

    def item(name):
        return _itemRiddle(name) if style in ('riddle', 'mixed') else "{%s}" % name

    areas = sorted({spot.metadata.area for spot in spots})
    required_count = {name: 0 for name in areas}
    for spot in required:
        required_count[spot.metadata.area] += 1
    useful_areas = {spot.metadata.area for spot in spots if spot.item in hint_items}
    woth_areas = [name for name in areas if required_count[name] > 0]
    foolish_areas = [name for name in areas if required_count[name] == 0 and name not in useful_areas]
    rnd.shuffle(woth_areas)
    rnd.shuffle(foolish_areas)

    texts = []
    for name in woth_areas[:WAY_OF_THE_HERO_HINTS]:
        texts.append("They say that %s is on the way of the hero." % area(name))
    for name in foolish_areas[:FOOLISH_HINTS]:
        texts.append("They say that %s is a foolish choice." % area(name))
    # Counts: prefer areas without a way of the hero hint
    count_areas = woth_areas[WAY_OF_THE_HERO_HINTS:] + woth_areas[:WAY_OF_THE_HERO_HINTS]
    for name in count_areas[:COUNT_HINTS]:
        count = required_count[name]
        texts.append("They say that %s holds %s %s you need." % (
            area(name), NUMBERS[count] if count < len(NUMBERS) else str(count), "thing" if count == 1 else "things"))
    # Items: each required item once, then other important items
    item_spots = required.copy()
    rnd.shuffle(item_spots)
    others = [spot for spot in spots if spot.item in hint_items and spot not in required]
    rnd.shuffle(others)
    seen = set()
    for spot in item_spots + others:
        if len(texts) >= len(hint_text_ids):
            break
        if spot.item in seen:
            continue
        seen.add(spot.item)
        texts.append("They say that %s can be found in %s." % (item(spot.item), area(spot.metadata.area)))
    while len(texts) < len(hint_text_ids):
        texts.append(rnd.choice(hints).format(*rnd.choice(useless_hint)))

    texts = texts[:len(hint_text_ids)]
    rnd.shuffle(texts)
    for text_id, text in zip(hint_text_ids, texts):
        rom.texts[text_id] = formatText(text)
    for text_id in range(0x200, 0x20C, 2):
        rom.texts[text_id] = formatText("Read this book?", ask="YES  NO")
    return texts
