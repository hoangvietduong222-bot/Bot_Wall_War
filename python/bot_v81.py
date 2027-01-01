"""V8.1: intervene on B only when a simulated reply threatens territory."""
import json
from pathlib import Path
from time import perf_counter

import bot_v7
import bot_v71
import bot_v8
from frontier import field, flat, mask, read
from model import CASTLE, POND

PATH = Path(__file__).with_name("layouts.json")
LAYOUTS = json.loads(PATH.read_text()) if PATH.exists() else {}


def layout(board):
    cells = flat(board["structures"])
    return [board["width"], board["height"],
            mask(p for p, v in enumerate(cells) if v == CASTLE),
            mask(p for p, v in enumerate(cells) if v == POND)]


def identify(board):
    name = bot_v71.identify(board)
    if name != "unknown":
        return name
    w, h, cities, ponds = layout(board)
    # Generalize only to an unambiguous layout with one relocated pond.
    matches = [n for n, (x, y, c, p) in LAYOUTS.items()
               if (w, h, cities) == (x, y, c) and p.bit_count() == ponds.bit_count()
               and (p ^ ponds).bit_count() <= 2]
    return matches[0] if len(matches) == 1 else "unknown"


def danger(f, initial, future):
    lost = initial.land & ~future.land
    gained = future.other & ~initial.other
    return (lost.bit_count() * f.land +
            ((lost & f.cities).bit_count() + (gained & f.cities).bit_count()) * f.castle)


def assess(f, s, after, replies, remaining, end, info):
    # The first reply and its follow-up can capture different parts of a region.
    values, peak = [], 0
    for reply in replies:
        state = after
        cost = 0
        for i, style in enumerate((reply, "settle", reply), 1):
            if perf_counter() >= end:
                return None
            state = f.apply(state, f.orders(state, style, (remaining-i+1)//2))
            if i % 2:
                cost = max(cost, danger(f, s, state))
        peak = max(peak, cost)
        values.append(f.score(state) - 0.5*cost)
        info["scenarios"] = info.get("scenarios", 0) + 1
    return 0.45*min(values) + 0.35*sum(values)/len(values) + 0.20*values[0], peak


def protect(f, s, board, actions, remaining, model, end, info):
    base = bot_v8.encode(s, f.w, actions)
    replies = tuple(dict.fromkeys((bot_v7.RESPONSE[model], "raid", "rim", "block")))
    current = assess(f, s, bot_v8.apply_root(f, s, base), replies, remaining, end, info)
    if current is None or current[1] < 2*f.land:
        return actions
    info["alert"] = current[1]
    best, choice = current[0] + f.land, base
    # Limit intervention to one worker, keeping dependencies of other orders.
    for trial in bot_v8.changes(board, f, s, base):
        result = assess(f, s, bot_v8.apply_root(f, s, trial), replies, remaining, end, info)
        if result is None:
            return actions
        if result[1] <= current[1] and result[0] > best:
            best, choice = result[0], trial
    info["rescue"] = info["override"] = choice != base
    return [dict(type=k, dir=d) for k, _, d in choice]


class Guard(bot_v8.CounterPlayer):
    def __init__(self):
        super().__init__("B")

    def plan(self, game, board, t, end, info):
        base = super().plan(game, board, t, end, info)
        remaining = game["turns"] - t
        if self.window < remaining <= 40 and not info.get("reason") and perf_counter() < end:
            return protect(field(board, game["bonus"]), read(board), board, base, remaining,
                           info["model"], end, info)
        return base


class Player(bot_v8.Player):
    routes = {**bot_v8.Player.routes, "B": ("v8+guard", Guard)}

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        if self.engine is None:
            name = identify(board)
            if name != "unknown":
                self.terrain = name
                self.route, factory = self.routes[name[0]]
                self.engine = factory()
        return super().decide(game, board, time_limit, turn, diagnostics=diagnostics, strict=strict)
