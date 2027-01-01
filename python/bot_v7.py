"""V7 ranks multi-turn policy rollouts, with a self-play opening prior."""
from time import perf_counter

import bot_v61
from frontier import STYLES, field, read, mask
from model import DIRS
import opening_book

RESPONSE = {"wall": "spread", "castle": "rim", "attack": "raid", "farm": "settle"}


def rollout(f, start, initial, style, reply, remaining, depth, end):
    """Return a score in our perspective, including an odd final ply."""
    s = start
    value = 0
    length = min(remaining, 2*depth)
    for ply in range(length):
        if perf_counter() >= end:
            return None
        if ply == 0:
            orders = initial
        else:
            policy = style if ply%2 == 0 else reply
            orders = f.orders(s, policy, (remaining-ply+1)//2)
        s = f.apply(s, orders)
        if ply == 3 and length > 4 and length < remaining:
            value = 0.18 * f.score(s)
    return value + f.score(s) * (1 if length%2 == 0 else -1)


class Player(bot_v61.Player):
    def __init__(self, use_book=True):
        super().__init__()
        self.use_book = use_book
        self.opening = None

    def plan(self, game, board, t, end, info):
        remaining = game["turns"] - t
        left = (remaining + 1)//2
        if t < 2:
            self.opening = opening_book.lookup(game, board, t) if self.use_book else None
        prior = self.opening if t < 20 else None
        info["book"] = prior
        # Keep V6.1's coordinated construction and exact terminal checks.
        base = super().plan(game, board, t, end, info)
        if info.get("reason") or remaining <= 6 or perf_counter() >= end:
            return base
        f, s = field(board, game["bonus"]), read(board)
        recent = 0
        for _, cells in self.history:
            recent |= mask(cells)
        previous = self.history[-1][0] if self.history else ()
        reply = RESPONSE[info["model"]]
        depth = min(7, left)
        initial = []
        for p, a in zip(s.men, base):
            dx, dy = DIRS[a["dir"]]
            initial.append((a["type"], p + dx + f.w*dy, a["dir"]))
        options = [("settle", tuple(initial), True)]
        for style in STYLES:
            orders = f.orders(s, style, left, recent, previous)
            options.append((style, orders, False))

        best = float("-inf")
        chosen = base
        info["branches"] = 0
        for style, orders, baseline in options:
            score = rollout(f, s, orders, style, reply, remaining, depth, end)
            if score is None:
                break
            info["branches"] += 1
            if prior == style and not baseline:
                score += f.land * (2 - t/10)
            if baseline:
                score += f.wall
            if score > best:
                best = score
                info["style"] = "v6.1" if baseline else style
                chosen = [dict(type=k, dir=d) for k, _, d in orders]
        return chosen
