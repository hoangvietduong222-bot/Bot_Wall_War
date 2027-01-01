"""V6 creates one Player per side per game. The caller confirms accepted orders."""
import time

import bot_v51
from opponent import Memory


class Player:
    def __init__(self):
        self.memory = Memory()

    def confirm(self, turn, accepted):
        self.memory.confirm(turn, accepted)

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        info = diagnostics if diagnostics is not None else {}
        t = game.get("turn", 0) if turn is None else turn
        end = time.perf_counter() + 0.95 * (1.5 if time_limit is None else min(1.5, time_limit))
        mem = self.memory
        if mem.last_turn == t and mem.cached:
            actions, details = mem.cached
            info.update(details)
            return [a.copy() for a in actions]
        try:
            mem.observe(t, board)
            info.update(mem.metrics)
            info["model"] = min(mem.errors, key=mem.errors.get)
            forecast = mem.forecast(board) if end > time.perf_counter() else None
        except Exception:
            if strict:
                raise
            mem.reset()
            orders = bot_v51.decide(game, board, max(0, end-time.perf_counter()), t,
                                    diagnostics=info)
            info["reason"] = "exception"
            return orders
        actions = bot_v51.decide(game, board, max(0, end-time.perf_counter()), t,
                                diagnostics=info, strict=strict, forecast=forecast)
        if not info.get("reason"):
            try:
                mem.prepare(game, board, t, actions, end)
            except Exception:
                if strict:
                    raise
                mem.pending = None
                info["reason"] = "exception"
        mem.cached = [a.copy() for a in actions], info.copy()
        return actions
