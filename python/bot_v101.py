"""V10.1 (Phase A): Dynamic Turn-Horizon Scaling (60..200 turns) on top of V10.

Fixes hardcoded 100-turn assumptions discovered in live server logs (200-turn 25x25 matches)
and 60-turn short games:
- At `turns == 100`, all windows match V10 identically (`40`, `64`, `20`, `50`, `36`).
- At `turns == 200`, mid/late-game hazard protection scales proportionally (`80`, `128`, `72`)
  instead of leaving turns 60..159 unguarded.
- At `turns == 60`, early-game development is protected (`24`, `38`) instead of triggering
  heavy defensive rollouts on Turn 0.
"""
from time import perf_counter

import bot_v4
import bot_v51
import bot_v61
import bot_v8
import bot_v81
import bot_v10
import endgame
from frontier import field, read
from model import BUILD, CASTLE, DESTROY, MOVE, my_masons
from targets import Pool


def horizon_windows_b(turns: int) -> tuple[int, int, int]:
    """Return (terminal_win, mid_guard_win, early_castle_win) for Group B."""
    terminal = 6
    mid_guard = max(24, int(round(turns * 0.40)))
    early_castle = max(mid_guard + 12, int(round(turns * 0.64)))
    return terminal, mid_guard, early_castle


def horizon_windows_a(turns: int) -> tuple[int, int]:
    """Return (defend_win, early_castle_win) for Group A."""
    defend_win = min(24, max(12, int(round(turns * 0.20))))
    early_castle = max(defend_win + 10, int(round(turns * 0.50)))
    return defend_win, early_castle


class GuardB101(bot_v8.CounterPlayer):
    def __init__(self):
        super().__init__("B")
        self.window = 6

    def plan(self, game, board, t, end, info):
        turns = game.get("turns", 100)
        terminal, mid_guard, early_castle = horizon_windows_b(turns)
        self.window = terminal
        base = super().plan(game, board, t, end, info)
        remaining = turns - t
        if info.get("reason") or perf_counter() >= end:
            return base
        if terminal < remaining <= mid_guard:
            f, s = field(board, game["bonus"]), read(board)
            return bot_v10._protect_with_threshold(
                f, s, board, base, remaining, info["model"], end, info,
                threshold=2 * f.land,
            )
        if mid_guard < remaining <= early_castle:
            f, s = field(board, game["bonus"]), read(board)
            return bot_v10._protect_with_threshold(
                f, s, board, base, remaining, info["model"], end, info,
                threshold=max(f.castle, 3 * f.land),
            )
        return base


class GuardA101(bot_v8.CounterPlayer):
    def __init__(self):
        super().__init__("A")

    def plan(self, game, board, t, end, info):
        turns = game.get("turns", 100)
        defend_win, early_castle = horizon_windows_a(turns)
        self.window = defend_win
        base = super().plan(game, board, t, end, info)
        remaining = turns - t
        if defend_win < remaining <= early_castle and not info.get("reason") and perf_counter() < end:
            f, s = field(board, game["bonus"]), read(board)
            return bot_v10._protect_with_threshold(
                f, s, board, base, remaining, info["model"], end, info,
                threshold=max(f.castle, 3 * f.land),
            )
        return base


class GeneralPlayer101(bot_v10.GeneralPlayer):
    def plan(self, game, board, t, end, info):
        men = my_masons(board)
        turns_total = game.get("turns", 100)
        remaining = turns_total - t
        left = (remaining + 1) // 2
        pool = Pool(board, game["bonus"], left)
        style = bot_v51.select_style(game["bonus"], board, left)
        info["style"] = style
        bias = bot_v61.Pressure(self.memory.forecast(board), self.history)
        rows = bot_v10._rank_untracked_closure(board, game["bonus"], men, pool, style, bias, info)

        for i, row in enumerate(rows):
            for j, action in enumerate(row):
                x, y = action.target
                q = x + y * pool.w
                value = action.score
                if action.kind == MOVE:
                    if any(positions[i] == q for positions, _ in self.history):
                        value *= 0.20
                    if pool.st[q] == CASTLE and not pool.terr[q] & 1:
                        value += pool.castle * 0.15
                elif action.kind in (BUILD, DESTROY) and q in pool.danger:
                    repeats = sum(q in cells for _, cells in self.history)
                    if repeats and left > 2:
                        value *= 0.28 ** repeats
                row[j] = action._replace(score=value)

        best, reason = bot_v4.search(rows, board, pool.land, pool.castle, 1, end)
        info["reason"] = reason
        if not best:
            return bot_v4.emergency_plan(board, men).actions()
        actions = best.actions()
        if reason:
            return actions
        guard_win = max(22, int(round(turns_total * 0.36)))
        if 6 < remaining <= guard_win and perf_counter() < end:
            f, s = field(board, game["bonus"]), read(board)
            thresh = max(2 * f.land, f.castle)
            return bot_v10._protect_with_threshold(
                f, s, board, actions, remaining, info.get("model", "wall"), end, info,
                threshold=thresh,
            )
        return endgame.improve(game, board, t, actions, end, info)


class Player(bot_v10.Player):
    routes = {
        **bot_v81.Player.routes,
        "A": ("v10.1+A", GuardA101),
        "B": ("v10.1+B", GuardB101),
    }

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        if self.engine is None:
            name = bot_v81.identify(board)
            self.terrain = name
            if name != "unknown":
                self.route, factory = self.routes[name[0]]
                self.engine = factory()
            else:
                self.route = "v10.1+general"
                self.engine = GeneralPlayer101()
        info = diagnostics if diagnostics is not None else {}
        actions = self.engine.decide(game, board, time_limit, turn, diagnostics=info, strict=strict)
        info.update(terrain=self.terrain, route=self.route)
        return actions


def decide(game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
    return Player().decide(game, board, time_limit=time_limit, turn=turn,
                           diagnostics=diagnostics, strict=strict)
