"""A compact encoder for overworld rooms.

RoomEditor.buildObjectList writes every tile that differs from the floor as its own object (or row).
The original rooms are smaller because they draw trees with the 2x2 tree object ($F5), which picks the
right tree tiles for what is under it. This encoder does the same: a base layer of rows/columns, then
tree objects, then single-tile fixes; the result is checked by decoding it again.
"""
from roomEditor import RoomEditor, Object, ObjectHorizontal, ObjectVertical, ObjectWarp

TREE_TILES = {0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x82, 0x83}
TREE_OBJECT = 0xF5


def _size(objects):
    return sum(len(o.export()) for o in objects)


def _decode(rom, room, floor, objects):
    re = RoomEditor(rom, room)
    re.floor_object = floor
    re.objects = objects
    return re.getTileArray()


def _runs(tiles, floor, vertical):
    """Objects for every tile that is not the floor, as horizontal or vertical runs."""
    objects = []
    done = [False] * 80
    for i in range(80):
        x, y = i % 10, i // 10
        if done[i] or tiles[i] == floor:
            continue
        n = 1
        if vertical:
            while y + n < 8 and tiles[x + (y + n) * 10] == tiles[i] and not done[x + (y + n) * 10]:
                n += 1
        else:
            while x + n < 10 and tiles[x + n + y * 10] == tiles[i] and not done[x + n + y * 10]:
                n += 1
        for k in range(n):
            done[(x + k + y * 10) if not vertical else (x + (y + k) * 10)] = True
        if n == 1:
            objects.append(Object(x, y, tiles[i]))
        elif vertical:
            objects.append(ObjectVertical(x, y, tiles[i], n))
        else:
            objects.append(ObjectHorizontal(x, y, tiles[i], n))
    return objects


def _fixes(rom, room, floor, objects, target):
    tiles = _decode(rom, room, floor, objects)
    wrong = [target[i] if tiles[i] != target[i] else None for i in range(80)]
    # runs over the wrong tiles only (None = leave as is)
    fixes = []
    i = 0
    while i < 80:
        x, y = i % 10, i // 10
        if wrong[i] is None:
            i += 1
            continue
        n = 1
        while x + n < 10 and wrong[i + n] == wrong[i]:
            n += 1
        fixes.append(Object(x, y, wrong[i]) if n == 1 else ObjectHorizontal(x, y, wrong[i], n))
        i += n
    return objects + fixes


def encode(rom, room, target, warps):
    """Smallest object list (plus the given warps) that draws target. Returns (floor, objects)."""
    best = None
    counts = {}
    for t in target:
        counts[t] = counts.get(t, 0) + 1
    floors = sorted(counts, key=counts.get, reverse=True)[:3]
    for floor in floors:
        for vertical in (False, True):
            for use_trees in (False, True):
                base_tiles = list(target)
                if use_trees:
                    # Under trees: the raised floor where the tree stands on it, else the floor tile
                    for i, t in enumerate(target):
                        if t in TREE_TILES:
                            base_tiles[i] = 0x90 if t in (0x29, 0x2A, 0x82, 0x83) else floor
                objects = _runs(base_tiles, floor, vertical)
                if use_trees:
                    for y in range(7):
                        for x in range(9):
                            if not all(target[x + dx + (y + dy) * 10] in TREE_TILES for dx in (0, 1) for dy in (0, 1)):
                                continue
                            before = _decode(rom, room, floor, objects)
                            trial = objects + [Object(x, y, TREE_OBJECT)]
                            after = _decode(rom, room, floor, trial)
                            if sum(a != b for a, b in zip(after, target)) < sum(a != b for a, b in zip(before, target)):
                                objects = trial
                objects = _fixes(rom, room, floor, objects, target)
                assert _decode(rom, room, floor, objects) == list(target)
                objects = objects + warps
                if best is None or _size(objects) < _size(best[1]):
                    best = (floor, objects)
    return best


def storeRoom(rom, room, target):
    """Write room tiles with the compact encoder (warps of the room are kept)."""
    re = RoomEditor(rom, room)
    warps = [o for o in re.objects if isinstance(o, ObjectWarp)]
    floor, objects = encode(rom, room, target, warps)
    re.floor_object = floor
    re.objects = objects
    if re.overlay is not None:
        for n in range(80):
            re.overlay[n] = target[n]
    re.store(rom)
    return _size(objects) + 3
