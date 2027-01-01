"""Compact WallWar rollouts. Every state faces the side about to act."""
from functools import lru_cache
from typing import NamedTuple

from model import BUILD, CASTLE, DESTROY, MOVE, POND, STAY
from targets import topology

# Castle reward, value of taking a contested cell, mobility, danger discount.
STYLES = {
    "settle": (1.0, 1.0, 0.56, 0.52),
    "raid": (1.35, 2.7, 0.75, 0.6),
    "rim": (2.6, 1.2, 0.72, 0.7),
    "spread": (0.65, 0.7, 0.48, 0.32),
    "block": (1.5, 2.2, 0.61, 0.94),
}


class State(NamedTuple):
    own: int
    enemy: int
    land: int
    other: int
    men: tuple
    rivals: tuple


def mask(positions):
    return sum(1 << p for p in positions)


def flat(rows):
    return [cell for row in rows for cell in row]


def read(board):
    walls = flat(board["walls"])
    land = flat(board["territories"])
    people = {n: q for q, n in enumerate(flat(board["masons"])) if n}
    ids = range(1, board["mason"]+1)
    return State(*(mask(p for p, v in enumerate(values) if v & side)
                   for values in (walls, land) for side in (1, 2)),
                 tuple(people[i] for i in ids), tuple(people[-i] for i in ids))


class Field:
    def __init__(self, w, h, terrain, wall, land, castle):
        self.w, self.h = w, h
        self.wall, self.land, self.castle = wall, land, castle
        self.all = (1 << (w*h)) - 1
        self.bit = tuple(1 << i for i in range(w*h))
        self.cities = mask(p for p, v in enumerate(terrain) if v == CASTLE)
        side, walk, inside = topology(w, h)
        self.border = self.all ^ mask(inside)
        self.left = mask(range(0, w*h, w))
        self.right = self.left << (w-1)
        self.near = [mask(row) for row in side]
        self.moves = [[(q, d) for q, d in row if terrain[q] != POND] for row in walk]
        self.edges = [[(q, d) for q, d in row if d%2 == 0 and terrain[q] != CASTLE]
                      for row in walk]
        self.rings = [[] for _ in terrain]
        self.diagonal = [mask(q for q, d in row if d%2) for row in walk]
        for center in inside:
            rim = self.near[center]
            if not rim & self.cities:
                for q in side[center]:
                    self.rings[q].append((1 << center, rim, terrain[center] == CASTLE))

    def closed(self, walls):
        free = self.all ^ walls
        outside = self.border & free
        while True:
            reach = outside | ((outside << self.w | outside >> self.w |
                                (outside & ~self.left) >> 1 | (outside & ~self.right) << 1) & free)
            if outside == reach:
                return free ^ reach
            outside = reach

    def apply(self, s, orders):
        # Only for legal plans generated here or by V6.1.
        a, b, men = s.own, s.enemy, list(s.men)
        for i, (kind, q, _) in enumerate(orders):
            if kind == BUILD:
                a |= self.bit[q]
            elif kind == DESTROY:
                b &= ~self.bit[q]
            elif kind == MOVE:
                men[i] = q
        enclosed = self.closed(a)
        theirs = self.closed(b)
        open_own = s.land & ~(a | b | theirs)
        open_other = s.other & ~(a | b | enclosed)
        return State(b, a, theirs | open_other, enclosed | open_own, s.rivals, tuple(men))

    def score(self, s):
        return ((s.own.bit_count()-s.enemy.bit_count())*self.wall +
                (s.land.bit_count()-s.other.bit_count())*self.land +
                ((s.land & self.cities).bit_count()-(s.other & self.cities).bit_count())*self.castle)

    def orders(self, s, style, left, recent=0, previous=()):
        castle, raid, mobility, risk = STYLES[style]
        blocked = mask(s.men + s.rivals)
        danger = 0
        for p in s.rivals:
            danger |= self.near[p]
        used = 0
        orders = []
        own, enemy = s.own, s.enemy
        bits = self.bit
        for i, start in enumerate(s.men):
            best = 0
            choice = (STAY, start, 0)
            seen = 0
            # Search farther only when local jobs are unproductive.
            wave = [(start, 0)]
            visited = blocked | enemy | used
            for depth in range(min(4, left)):
                following = []
                for pos, first in wave:
                    for q, d in self.edges[pos]:
                        bit = bits[q]
                        if bit & (seen | own | used) or (bit & blocked and not bit & enemy):
                            continue
                        seen |= bit
                        hit = bool(bit & enemy)
                        value = self.wall
                        if hit:
                            value += 0.24 * raid * self.land * (self.near[q] & s.other).bit_count()
                        else:
                            value += self.land * (raid * bool(bit & s.other) - bool(bit & s.land))
                            value += 0.19 * self.land * (self.diagonal[q] & own).bit_count()
                        finish = False
                        for c, rim, city in self.rings[q]:
                            reward = self.land + (self.castle*castle if city else 0)
                            if not c & (s.land | own):
                                cost = 4 - (rim & own).bit_count() + (rim & enemy).bit_count()
                                if cost <= left - depth:
                                    value += reward * (1 + bool(c & s.other)) / cost**1.6
                                    finish |= cost == 1
                            if not hit and not c & s.other and (rim & enemy).bit_count() == 3:
                                value += reward * 0.72
                        if bit & danger and not finish and left > 1:
                            value *= risk * (0.15 if bit & recent else 1)
                        if depth:
                            value *= mobility / (1 + (depth-1)*0.9)
                            if previous and pos == previous[i]:
                                value *= 0.24
                            if bits[pos] & self.cities and not bits[pos] & s.land:
                                value += 0.12 * self.castle / depth
                        if value > best:
                            best = value
                            choice = first if depth else (DESTROY if hit else BUILD, q, d)
                    if depth < 3 and depth+1 < left:
                        for q, d in self.moves[pos]:
                            if not bits[q] & visited:
                                visited |= bits[q]
                                following.append((q, first or (MOVE, q, d)))
                if not following or (depth >= 1 and best >= 0.85*self.wall):
                    break
                wave = following
            k, q, _ = choice
            orders.append(choice)
            used |= bits[q]
            if k == BUILD:
                own |= bits[q]
            elif k == DESTROY:
                enemy &= ~bits[q]
        return tuple(orders)


@lru_cache(maxsize=32)
def geometry(w, h, cells, wall, land, castle):
    return Field(w, h, cells, wall, land, castle)


def field(board, bonus):
    return geometry(board["width"], board["height"], tuple(flat(board["structures"])),
                    bonus["wall"], bonus["territory"], bonus["castle"])
