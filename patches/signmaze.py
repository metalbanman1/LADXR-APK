"""Random order for the signpost maze south of Animal Village (the way to Mamu's cave).

The 14 signs in rooms $C4, $C5, $D4 and $D5 have to be read in a fixed order; each tells the
direction of the next one ("GO THIS WAY"), the last one opens Mamu's cave. The order is in three
tables of the maze signpost code (bank $18): the sign's tile position, its room and the arrow text.
Here the 14 signs get a new order. Each arrow points clearly towards the next sign. The first sign
stays in room $C4 (the sign before the maze says "down"), the last one stays the sign next to the cave.
"""

SIGNS = [  # (room, tile position yx)
    (0xC4, 0x22), (0xC4, 0x37), (0xC4, 0x57), (0xC4, 0x65),
    (0xC5, 0x22), (0xC5, 0x37), (0xC5, 0x56), (0xC5, 0x64),
    (0xD4, 0x52),
    (0xD5, 0x26), (0xD5, 0x32), (0xD5, 0x37), (0xD5, 0x54),
]
LAST_SIGN = (0xD4, 0x21)
FIRST_ROOM = 0xC4
TEXT_DOWN, TEXT_UP, TEXT_RIGHT, TEXT_LEFT, TEXT_DONE = 0xA9, 0xAA, 0xAB, 0xAC, 0xAE  # texts $1A9-$1AE

POSITION_TABLE = 0x2268  # bank $18 (18:6268)
ROOM_TABLE = 0x2276
TEXT_TABLE = 0x2284


def _coords(sign):
    room, pos = sign
    return (room & 0x0F) * 10 + (pos & 0x0F), (room >> 4) * 8 + (pos >> 4)


def _direction(a, b):
    """Text for 'go from sign a towards sign b', or None when the direction is not clear."""
    ax, ay = _coords(a)
    bx, by = _coords(b)
    dx, dy = bx - ax, by - ay
    if abs(dx) >= 2 and abs(dx) >= 2 * abs(dy):
        return TEXT_RIGHT if dx > 0 else TEXT_LEFT
    if abs(dy) >= 2 and abs(dy) >= 2 * abs(dx):
        return TEXT_DOWN if dy > 0 else TEXT_UP
    return None


def randomOrder(rnd):
    """All 14 signs in an order where every sign points clearly at the next one."""
    for _ in range(1000):
        order = []
        todo = SIGNS.copy()
        rnd.shuffle(todo)

        def extend():
            if not todo:
                return _direction(order[-1], LAST_SIGN) is not None
            candidates = todo.copy()
            rnd.shuffle(candidates)
            for sign in candidates:
                if not order and sign[0] != FIRST_ROOM:
                    continue
                if order and _direction(order[-1], sign) is None:
                    continue
                order.append(sign)
                todo.remove(sign)
                if extend():
                    return True
                todo.append(sign)
                order.pop()
            return False

        if extend():
            return order + [LAST_SIGN]
    raise RuntimeError("no sign maze order found")


def randomizeSignMaze(rom, rnd):
    order = randomOrder(rnd)
    bank = rom.banks[0x18]
    for n, sign in enumerate(order):
        bank[POSITION_TABLE + n] = sign[1]
        bank[ROOM_TABLE + n] = sign[0]
        bank[TEXT_TABLE + n] = _direction(sign, order[n + 1]) if n + 1 < len(order) else TEXT_DONE
    return order
