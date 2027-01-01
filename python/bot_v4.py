"""Dependency-aware joint beam shared by V5 and later versions."""
from __future__ import annotations
import time
from typing import NamedTuple

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, POND, STAY
from rules import valid_actions
from strategy import _enclosure_gain_with_walls

BEAM_WIDTH = 6


class Choice(NamedTuple):
    score: float
    kind: int
    direction: int
    target: tuple[int, int]
    requires_destroy: bool = False


class Plan(NamedTuple):
    score: float = 0
    choices: tuple = ()
    destroyed: frozenset = frozenset()
    built: frozenset = frozenset()
    moved: frozenset = frozenset()
    pending: frozenset = frozenset()

    def actions(self):
        return [{"type": c.kind, "dir": c.direction} for c in self.choices]

    def add(self, c):
        d, b, m, pending = self.destroyed, self.built, self.moved, self.pending
        p = c.target
        if c.kind == DESTROY:
            if p in d:
                return None
            d = d | {p}
            pending = pending - {p}
        elif c.kind == BUILD:
            if p in b:
                return None
            b = b | {p}
        elif c.kind == MOVE:
            if p in m:
                return None
            m = m | {p}
        if c.requires_destroy and p not in d:
            pending = pending | {p}
        return Plan(self.score + c.score, self.choices + (c,), d, b, m, pending)


def can_finish(pending, remaining):
    """Match each missing demolition to a distinct remaining mason."""
    if not pending:
        return True
    if len(pending) > len(remaining):
        return False
    target = next(iter(pending))
    return any(target in cells and can_finish(pending - {target}, remaining[:i] + remaining[i+1:])
               for i, cells in enumerate(remaining))


def emergency_plan(board, masons):
    """Complete plan before doing any flood fills. Reserve each chosen target."""
    plan = Plan()
    for x, y in masons:
        options = []
        for a in valid_actions(board, x, y):
            kind, direction = a["type"], a["dir"]
            dx, dy = DIRS[direction]
            p = x + dx, y + dy
            if kind == DESTROY and board["walls"][p[1]][p[0]] == 1:
                continue
            if kind == BUILD and board["territories"][p[1]][p[0]] & 1:
                continue
            options.append(Choice((0, 1, 2, 3)[kind], kind, direction, p))
        for option in sorted(options, key=lambda c: -c.score):
            extended = plan.add(option)
            if extended is not None:
                plan = extended
                break
    return plan


def combo_actions(board, masons):
    """Enemy walls may be entered or built over after another mason destroys them."""
    destroyers = {}
    for i, (x, y) in enumerate(masons):
        for d in (2, 4, 6, 8):
            dx, dy = DIRS[d]
            p = x + dx, y + dy
            if (0 <= p[0] < board["width"] and 0 <= p[1] < board["height"]
                    and board["walls"][p[1]][p[0]] == 2):
                destroyers.setdefault(p, set()).add(i)
    result = []
    for i, (x, y) in enumerate(masons):
        actions = []
        for d in range(1, 9):
            dx, dy = DIRS[d]
            nx, ny = x + dx, y + dy
            if not destroyers.get((nx, ny), set()) - {i} or board["masons"][ny][nx]:
                continue
            terrain = board["structures"][ny][nx]
            if d % 2 == 0 and terrain != CASTLE:
                actions.append({"type": BUILD, "dir": d, "_combo": True})
            if terrain != POND:
                actions.append({"type": MOVE, "dir": d, "_combo": True})
        result.append(actions)
    return result


def search(ranked, board, land, castle, mult, deadline):
    available = [{c.target for c in row if c.kind == DESTROY} for row in ranked]
    beam = [Plan()]
    for i, row in enumerate(ranked):
        expanded = []
        for plan in beam:
            if time.perf_counter() >= deadline:
                return None, "deadline"
            for choice in row:
                nxt = plan.add(choice)
                if nxt is not None and can_finish(nxt.pending, available[i+1:]):
                    expanded.append(nxt)
        if not expanded:
            return None, "empty_beam"
        expanded.sort(key=lambda p: -p.score)
        beam = expanded[:BEAM_WIDTH]

    best = None
    best_score = float("-inf")
    for plan in beam:
        if time.perf_counter() >= deadline:
            return best, "deadline"
        score = plan.score
        if len(plan.built) >= 2:
            walls = [row[:] for row in board["walls"]]
            for x, y in plan.destroyed:
                walls[y][x] = 0
            for x, y in plan.built:
                walls[y][x] = 1
            score += _enclosure_gain_with_walls(board, walls, land, castle) * 0.6 * mult
        if score > best_score:
            best_score, best = score, plan
    return best, None
