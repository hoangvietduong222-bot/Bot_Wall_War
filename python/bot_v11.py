"""V11 (Phase B): Procon 34 Macro-Enclosure & Dynamic Bitboard Wall-Bridge Bot.

Combines:
- Preserved V8.1 100-turn Group B window (`12 < remaining <= max(40, 0.40*turns)`)
  without premature pre-60% disruption, plus verified multi-cell closure jumps.
- `macro_enclosure.inject_macro_targets` (deep-water shoreline castle expansion,
  nearby multi-castle mergers, and 1/2-wall dynamic bitboard bridges) on Group A
  and General/Unseen maps.
"""
from time import perf_counter

import bot_v4
import bot_v51
import bot_v61
import bot_v7
import bot_v8
import bot_v81
import bot_v10
import endgame
from frontier import field, read
from macro_enclosure import inject_macro_targets
from model import BUILD, CASTLE, DESTROY, MOVE, my_masons
from targets import Pool


class GuardB11(bot_v8.CounterPlayer):
    def __init__(self):
        super().__init__("B")

    def plan(self, game, board, t, end, info):
        turns = game.get("turns", 100)
        self.window = 12
        guard_upper = max(40, int(round(turns * 0.40)))
        base = super().plan(game, board, t, end, info)
        remaining = turns - t
        if info.get("reason") or perf_counter() >= end:
            return base
        if self.window < remaining <= guard_upper:
            return bot_v81.protect(
                field(board, game["bonus"]), read(board), board, base,
                remaining, info["model"], end, info,
            )
        return base


class PlayerA11(bot_v61.Player):
    """Group A & General engine augmented with Macro-Enclosure & Horizon-Scaled Defense."""

    def __init__(self, family: str = "general"):
        super().__init__()
        self.family = family

    def plan(self, game, board, t, end, info):
        men = my_masons(board)
        turns_total = game.get("turns", 100)
        remaining = turns_total - t
        left = (remaining + 1) // 2
        bonus = game["bonus"]
        pool = Pool(board, bonus, left)
        info["macro_boosted"] = inject_macro_targets(pool, board, bonus)

        style = bot_v51.select_style(bonus, board, left)
        info["style"] = style
        bias = bot_v61.Pressure(self.memory.forecast(board), self.history)
        rows = bot_v10._rank_untracked_closure(board, bonus, men, pool, style, bias, info)

        for i, row in enumerate(rows):
            for j, action in enumerate(row):
                x, y = action.target
                q = x + y * pool.w
                value = action.score
                if action.kind == MOVE:
                    if any(positions[i] == q for positions, _ in self.history):
                        value *= 0.20
                    if pool.st[q] == CASTLE and not (pool.terr[q] & 1):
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

        if self.family == "A":
            defend_win = min(24, max(12, int(round(turns_total * 0.20))))
            if 1 < remaining <= defend_win and perf_counter() < end:
                return bot_v8.defend(
                    field(board, bonus), read(board), board, actions,
                    remaining, info.get("model", "wall"), end, info, 0.45,
                )
        elif self.family == "general":
            guard_win = max(22, int(round(turns_total * 0.36)))
            if 6 < remaining <= guard_win and perf_counter() < end:
                f, s = field(board, bonus), read(board)
                return bot_v10._protect_with_threshold(
                    f, s, board, actions, remaining, info.get("model", "wall"),
                    end, info, threshold=max(2 * f.land, f.castle),
                )
        return endgame.improve(game, board, t, actions, end, info)


class Player(bot_v81.Player):
    routes = {
        **bot_v81.Player.routes,
        "A": ("v11+A", lambda: PlayerA11("A")),
        "B": ("v11+B", GuardB11),
    }

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        if self.engine is None:
            name = bot_v81.identify(board)
            self.terrain = name
            if name != "unknown":
                self.route, factory = self.routes[name[0]]
                self.engine = factory()
            else:
                self.route = "v11+general"
                self.engine = PlayerA11("general")
        info = diagnostics if diagnostics is not None else {}
        actions = self.engine.decide(game, board, time_limit, turn, diagnostics=info, strict=strict)
        info.update(terrain=self.terrain, route=self.route)
        return actions


def decide(game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
    return Player().decide(game, board, time_limit=time_limit, turn=turn,
                           diagnostics=diagnostics, strict=strict)
