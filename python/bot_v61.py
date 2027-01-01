"""V6.1: value vulnerable territory, avoid repeated trades and backtracking."""
from time import perf_counter

import bot_v4
import bot_v51
import endgame
from model import BUILD, CASTLE, DESTROY, MOVE, DIRS, my_masons
from opponent import Memory
from targets import Pool


class Pressure:
    def __init__(self, forecast, history):
        self.forecast = forecast
        self.history = history

    def adjust(self, pool):
        # Keep predictions secondary to scoring a nearly finished enclosure.
        before = pool.value.copy()
        self.forecast.adjust(pool)
        for q, old in enumerate(before):
            if old <= 0:
                continue
            v = old + 0.35 * (pool.value[q] - old)
            if pool.terr[q] == 2 and not pool.walls[q]:
                v += 0.9 * pool.land
            if pool.walls[q] == 2:
                # Open up routes through the enemy wall to their claimed cells.
                exposed = sum(pool.terr[r] == 2 for r in pool.side[q])
                v += 0.65 * pool.land * exposed
            if q in pool.danger and pool.effort[q] > 1:
                v *= 0.75
            if pool.kind[q] == "repair":
                v *= 0.55
            pool.value[q] = v
        for _, cells in self.history:
            for q in cells:
                if q in pool.danger:
                    pool.value[q] *= 0.38


class Player:
    def __init__(self):
        self.memory = Memory()
        self.history = []

    def confirm(self, turn, accepted):
        self.memory.confirm(turn, accepted)

    def plan(self, game, board, t, end, info):
        men = my_masons(board)
        left = (game["turns"] - t + 1)//2
        pool = Pool(board, game["bonus"], left)
        style = bot_v51.select_style(game["bonus"], board, left)
        info["style"] = style
        bias = Pressure(self.memory.forecast(board), self.history)
        rows = bot_v51.rank(board, men, pool, style, bias, info)
        for i, row in enumerate(rows):
            for j, action in enumerate(row):
                x, y = action.target
                q = x + y*pool.w
                value = action.score
                if action.kind == MOVE:
                    if any(positions[i] == q for positions, _ in self.history):
                        value *= 0.20
                    if pool.st[q] == CASTLE and not pool.terr[q] & 1:
                        value += pool.castle * 0.15
                elif action.kind in (BUILD, DESTROY) and q in pool.danger:
                    repeats = sum(q in cells for _, cells in self.history)
                    if repeats and left > 2:
                        value *= 0.28**repeats
                row[j] = action._replace(score=value)
        best, reason = bot_v4.search(rows, board, pool.land, pool.castle, 1, end)
        info["reason"] = reason
        if not best:
            return bot_v4.emergency_plan(board, men).actions()
        return endgame.improve(game, board, t, best.actions(), end, info)

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        info = diagnostics if diagnostics is not None else {}
        t = game.get("turn", 0) if turn is None else turn
        end = perf_counter() + 0.94 * (1.5 if time_limit is None else min(time_limit, 1.5))
        mem = self.memory
        if mem.last_turn == t and mem.cached:
            actions, details = mem.cached
            info.update(details)
            return [a.copy() for a in actions]
        try:
            if not mem.confirmed or t != mem.last_turn + 2:
                self.history.clear()
            mem.observe(t, board)
            info.update(mem.metrics)
            info["model"] = min(mem.errors, key=mem.errors.get)
            info["reason"] = None
            if perf_counter() >= end:
                info["reason"] = "deadline"
                actions = bot_v4.emergency_plan(board, my_masons(board)).actions()
            else:
                actions = self.plan(game, board, t, end, info)
            if not info["reason"]:
                mem.prepare(game, board, t, actions, end)
                w = board["width"]
                positions = tuple(x+y*w for x, y in my_masons(board))
                cells = set()
                for p, a in zip(positions, actions):
                    if a["type"] in (BUILD, DESTROY):
                        dx, dy = DIRS[a["dir"]]
                        cells.add(p + dx + w*dy)
                self.history = self.history[-2:] + [(positions, cells)]
        except Exception:
            if strict:
                raise
            self.history.clear()
            mem.pending = None
            info["reason"] = "exception"
            actions = bot_v4.emergency_plan(board, my_masons(board)).actions()
        mem.cached = [a.copy() for a in actions], info.copy()
        return actions
