"""V9: a conditioned opening prior on B, with V8.1 as the safe default."""
import json
from pathlib import Path
from time import perf_counter

import bot_v7
import bot_v8
import bot_v81
import opening_book
from frontier import field, mask, read
from model import CASTLE, POND

PATH = Path(__file__).with_name("openings_v9.json")
BOOK = json.loads(PATH.read_text()) if PATH.exists() else {}


def lookup(game, board, t):
    if t not in (0, 1) or game["turns"] != 100 or game["bonus"] != dict(wall=10, territory=30, castle=100):
        return None
    first = game.get("first", t == 0)
    row = BOOK.get(opening_book.key(board, first))
    if row:
        return row
    # A shifted pond changes movement, so reuse only the style, never orders.
    name = bot_v81.identify(board)
    if name not in bot_v81.LAYOUTS:
        return None
    w, h, cities, ponds = bot_v81.LAYOUTS[name]
    cells = [POND if ponds & (1 << p) else CASTLE if cities & (1 << p) else 0
             for p in range(w*h)]
    original = [cells[y*w:(y+1)*w] for y in range(h)]
    return BOOK.get(opening_book.key(dict(board, structures=original), first))


class Opening(bot_v81.Guard):
    def __init__(self, policy="robust"):
        super().__init__()
        self.row = None
        self.policy = policy

    def mode(self, info):
        errors = sorted(self.memory.errors.values())
        return info["model"] if errors[1] - errors[0] >= 1 else "neutral"

    def plan(self, game, board, t, end, info):
        if t < 2:
            self.row = lookup(game, board, t)
        if self.policy == "prior":
            if not self.row or t < 2 or t >= 20:
                return super().plan(game, board, t, end, info)
            mode = self.mode(info)
            previous = self.opening
            self.opening = self.row[mode]
            info.update(adaptive=mode, opening_change=self.opening != previous)
            return super().plan(game, board, t, end, info)
        base = super().plan(game, board, t, end, info)
        if not self.row or t >= 20 or info.get("reason") or perf_counter() >= end:
            return base
        # Ties and unobserved replies carry no evidence for a specific model.
        mode = self.mode(info)
        style = self.row[mode]
        info.update(book=style, adaptive=mode, opening_change=False)
        if self.policy == "condition" and (style == self.opening or (mode == "neutral" and self.opening)):
            return base
        f, s = field(board, game["bonus"]), read(board)
        recent = 0
        for _, cells in self.history:
            recent |= mask(cells)
        previous = self.history[-1][0] if self.history else ()
        remaining = game["turns"] - t
        trial = f.orders(s, style, (remaining+1)//2, recent, previous)
        incumbent = bot_v8.encode(s, f.w, base)
        if trial == incumbent:
            return base
        reply = bot_v7.RESPONSE[info["model"]]
        current = "settle" if info["style"] == "v6.1" else info["style"]
        baseline = bot_v7.rollout(f, s, incumbent, current, reply, remaining, 7, end)
        candidate = bot_v7.rollout(f, s, trial, style, reply, remaining, 7, end)
        # Decay to zero by ply 20. Do not sacrifice a castle for the book.
        if baseline is None or candidate is None or candidate + (1-t/20)*f.castle <= baseline:
            return base
        if self.policy == "robust":
            # A single generous prior can reverse an otherwise good opening.
            # Require support from independent responses before changing orders.
            scores = [(baseline, candidate)]
            for other in ("raid", "rim", "block"):
                if other == reply:
                    continue
                a = bot_v7.rollout(f, s, incumbent, current, other, remaining, 7, end)
                b = bot_v7.rollout(f, s, trial, style, other, remaining, 7, end)
                if a is None or b is None:
                    return base
                scores.append((a, b))
            if not supported(scores, f.land):
                return base
        info.update(style=style, opening_change=True)
        return [dict(type=k, dir=d) for k, _, d in trial]


def supported(scores, land):
    old, new = zip(*scores)
    return min(new) >= min(old)-land and sum(new)-sum(old) > land*len(scores)


class Player(bot_v81.Player):
    def __init__(self, policy="robust"):
        super().__init__()
        if policy not in ("robust", "single", "condition", "prior"):
            raise ValueError(policy)
        self.routes = {**self.routes, "B": ("v8+guard+book", lambda: Opening(policy))}
