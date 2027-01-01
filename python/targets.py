"""V5. Each bid is for a specific wall cell (one step of a region project)."""
from collections import deque
from functools import lru_cache
from typing import NamedTuple

from model import CASTLE, DIRS, POND
from strategy import _find_castle_rings


class Bid(NamedTuple):
    value: float
    target: int
    direction: int
    kind: str
    steps: int


@lru_cache(maxsize=32)
def topology(w, h):
    side, walk, inside = [], [], []
    for p in range(w*h):
        y, x = divmod(p, w)
        links = [(p + dx + dy*w, d) for d, (dx, dy) in enumerate(DIRS)
                 if d and 0 <= x+dx < w and 0 <= y+dy < h]
        walk.append(links)
        side.append([q for q, d in links if d % 2 == 0])
        if 0 < x < w-1 and 0 < y < h-1:
            inside.append(p)
    return side, walk, inside


def sequential(rows):
    """Ablation baseline: assign in ID order, still reserving the target."""
    jobs = []
    reserved = set()
    for row in rows:
        best = max((bid for bid in row if bid.target not in reserved),
                   key=lambda bid: bid.value, default=None)
        if best:
            reserved.add(best.target)
        jobs.append(best)
    return jobs


def assign(rows):
    """Maximum-weight matching. Mask bits represent workers, not board cells."""
    jobs = {}
    for i, row in enumerate(rows):
        # With n workers at most n-1 better targets can be taken by others.
        for bid in sorted(row, key=lambda b: -b.value)[:len(rows)]:
            jobs.setdefault(bid.target, []).append((i, bid))
    dp = {0: (0, ())}
    for bids in jobs.values():
        for mask, (score, chosen) in list(dp.items()):
            for i, bid in bids:
                bit = 1 << i
                if mask & bit:
                    continue
                total = score + bid.value
                if total > dp.get(mask | bit, (0,))[0]:
                    dp[mask | bit] = total, chosen + ((i, bid),)
    result = [None] * len(rows)
    for i, bid in max(dp.values(), key=lambda x: x[0])[1]:
        result[i] = bid
    return result


class Pool:
    def __init__(self, board, bonus, left):
        self.w, self.h = board["width"], board["height"]
        self.side, self.walk, inside = topology(self.w, self.h)
        self.left = left
        self.wall, self.land, self.castle = (bonus[k] for k in ("wall", "territory", "castle"))
        self.st, self.walls, self.terr, self.men = (
            [v for row in board[key] for v in row]
            for key in ("structures", "walls", "territories", "masons"))
        size = self.w*self.h
        self.danger = {q for p, m in enumerate(self.men) if m < 0 for q in self.side[p]}
        self.value = [0.] * size
        self.kind = ["wall"] * size
        self.cost = [1] * size
        self.effort = [1] * size
        self.extra = [0.] * size
        for p, wall in enumerate(self.walls):
            if wall == 1 or self.st[p] == CASTLE:
                continue
            if wall == 2:
                self.kind[p] = "destroy"
                self.value[p] = self.wall * (0.55 if p in self.danger else 0.95)
                self.cost[p] = 2
            else:
                self.value[p] = self.wall + self.land * (bool(self.terr[p] & 2) - bool(self.terr[p] & 1))
                if p in self.danger:
                    self.value[p] *= 0.75

        # Diamond farms share diagonal walls. A missing wall can help several
        # distinct centers. Castle clusters are evaluated once as a unit.
        for p in inside:
            if self.st[p] == CASTLE or self.walls[p] == 1:
                continue
            rim = self.side[p]
            if any(self.st[q] == CASTLE for q in rim):
                continue
            self.region([p], rim, "farm")
        for cells, _, _, ring in _find_castle_rings(board):
            self.region([x+y*self.w for x, y in cells], sorted(x+y*self.w for x, y in ring), "castle")

    def region(self, cells, rim, kind):
        missing = [q for q in rim if self.walls[q] != 1]
        if not missing:
            return
        enemy = sum(self.walls[q] == 2 for q in missing)
        effort = len(missing) + enemy
        points = len(cells)*(self.land + (self.castle if kind == "castle" else 0))
        own = all(self.terr[p] & 1 for p in cells)
        theirs = all(self.terr[p] & 2 for p in cells)
        if own:
            # Open land remains ours. Repair a breach only under pressure.
            if len(missing) != 1 or not (enemy or missing[0] in self.danger):
                return
            kind, points = "repair", points*0.32
        elif theirs:
            points *= 1.55
        if enemy == len(rim)-1 and not theirs:
            kind = "block"
            points *= 1.6
        # Marginal contribution, with a discount for incomplete rings.
        if effort > self.left * min(2, len(missing)) and kind != "block":
            return
        share = points / effort**1.35
        for q in missing:
            if self.men[q] < 0 and self.walls[q] != 2:
                continue
            if share > self.extra[q]:
                self.kind[q] = kind
                self.effort[q] = effort
                self.extra[q] = share
            self.value[q] += share

    def bids(self, x, y):
        """BFS to work positions. Water can be built on but cannot be walked on."""
        start = x + self.w*y
        visited = {start}
        queue = deque([(start, 0, 0)])
        best = {}
        while queue:
            p, steps, first = queue.popleft()
            for q in self.side[p]:
                if self.value[q] <= 0 or (self.men[q] and self.walls[q] != 2):
                    continue
                effort = self.effort[q]
                if steps + (effort+1)//2 > self.left and self.kind[q] not in ("block", "destroy"):
                    continue
                delay = steps + self.cost[q] - 1
                risk = 0.75 if steps and q in self.danger else 1
                rate = self.value[q] * risk / (1 + 0.85*delay)
                if q not in best or rate > best[q].value:
                    best[q] = Bid(rate, q, first, self.kind[q], steps)
            if steps >= min(6, self.left-1):
                continue
            for q, direction in self.walk[p]:
                if q in visited or self.st[q] == POND or self.walls[q] == 2 or self.men[q]:
                    continue
                visited.add(q)
                queue.append((q, steps+1, first or direction))
        return list(best.values())
