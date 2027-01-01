"""V12 (Phases C & D): Frontier v2 Multi-Castle Rollouts + Opponent v2 + Asymmetric Wing Strategy.

Upgrades over V11:
1. `frontier_v2.field_v2` on Group B & defensive rollouts: fixes adjacent-Castle blindness,
   evaluates 2x1/shoreline clusters, and enables simultaneous DESTROY->BUILD in rollouts.
2. `opponent_v2.MemoryV2` & `inject_enemy_sabotage`: tracks 6 bonus-aware opponent archetypes
   (`wall`, `castle`, `attack`, `farm`, `encloser`, `blocker`) and proactively blocks/breaches
   imminent 1-wall enemy macro-closures.
3. Map-Agnostic Asymmetric Perimeter/Wing Opening (`_apply_asymmetric_wing_bias`):
   Detects when our masons spawn significantly farther from the board center than enemy
   masons (e.g. Group A Outside!), prioritizing local uncontested wing Castles and river
   choke points instead of walking into the enemy-dominated center early.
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
from frontier import STYLES, mask, read
from frontier_v2 import field_v2
from macro_enclosure import inject_macro_targets
from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, my_masons
import opening_book
from opponent_v2 import MemoryV2, RESPONSE_V2, inject_enemy_sabotage
from targets import Pool


def _apply_asymmetric_wing_bias(pool, board, progress: float) -> bool:
    """If we spawn on the outer perimeter and enemy spawns in the core, secure wing castles first."""
    if progress >= 0.36:
        return False
    w, h = board["width"], board["height"]
    cx, cy = (w - 1) * 0.5, (h - 1) * 0.5
    men = my_masons(board)
    foes = [
        (x, y) for y, row in enumerate(board["masons"])
        for x, v in enumerate(row) if v < 0
    ]
    if not men or not foes:
        return False
    our_d = sum(abs(x - cx) + abs(y - cy) for x, y in men) / len(men)
    opp_d = sum(abs(x - cx) + abs(y - cy) for x, y in foes) / len(foes)
    if our_d <= opp_d + 1.5:
        return False

    # Outer-wing posture: boost local uncontested castles, discount deep enemy-core castles
    for q in range(w * h):
        if pool.value[q] <= 0 or pool.kind[q] != "castle":
            continue
        qx, qy = q % w, q // w
        d_us = min(max(abs(qx - mx), abs(qy - my)) for mx, my in men)
        d_them = min(max(abs(qx - fx), abs(qy - fy)) for fx, fy in foes)
        if d_us <= d_them and d_us <= max(4, w // 4):
            pool.value[q] *= 1.55
        elif d_them + 2 < d_us:
            pool.value[q] *= 0.58
    return True


def _assess_v2(f, s, after, replies, remaining, end, info):
    values, peak = [], 0
    for reply in replies:
        state = after
        cost = 0
        for i, style in enumerate((reply, "settle", reply), 1):
            if perf_counter() >= end:
                return None
            state = f.apply(state, f.orders(state, style, (remaining - i + 1) // 2))
            if i % 2:
                cost = max(cost, bot_v81.danger(f, s, state))
        peak = max(peak, cost)
        values.append(f.score(state) - 0.5 * cost)
        info["scenarios"] = info.get("scenarios", 0) + 1
    return 0.45 * min(values) + 0.35 * sum(values) / len(values) + 0.20 * values[0], peak


def protect_v2(f, s, board, actions, remaining, model, end, info, threshold=None):
    base = bot_v8.encode(s, f.w, actions)
    rep_main = RESPONSE_V2.get(model, "raid")
    replies = tuple(dict.fromkeys((rep_main, "raid", "rim", "block")))
    current = _assess_v2(f, s, bot_v8.apply_root(f, s, base), replies, remaining, end, info)
    thresh = (2 * f.land) if threshold is None else threshold
    if current is None or current[1] < thresh:
        return actions
    info["alert"] = current[1]
    best, choice = current[0] + f.land, base
    for trial in bot_v8.changes(board, f, s, base):
        if perf_counter() >= end:
            return actions
        result = _assess_v2(f, s, bot_v8.apply_root(f, s, trial), replies, remaining, end, info)
        if result is None:
            return actions
        if result[1] <= current[1] and result[0] > best:
            best, choice = result[0], trial
    info["rescue"] = info["override"] = choice != base
    return [dict(type=k, dir=d) for k, _, d in choice]


def defend_v2(f, s, board, actions, remaining, model, end, info, retention=0.45):
    base = bot_v8.encode(s, f.w, actions)
    options = {base: bot_v8.apply_root(f, s, base)}
    for style in ("raid", "block", "rim"):
        if perf_counter() >= end:
            return actions
        trial = f.orders(s, style, (remaining + 1) // 2)
        options[trial] = f.apply(s, trial)
    edits = []
    for trial in bot_v8.changes(board, f, s, base):
        if perf_counter() >= end:
            return actions
        after = bot_v8.apply_root(f, s, trial)
        edits.append((-f.score(after), trial, after))
    for _, trial, after in sorted(edits, reverse=True)[:3]:
        options[trial] = after

    forecast = RESPONSE_V2.get(model, "raid")
    replies = tuple(dict.fromkeys((forecast, "raid", "rim", "block")))
    best, choice = None, base
    info["scenarios"] = info.get("scenarios", 0)
    for orders, after in options.items():
        results = []
        for reply in replies:
            value = bot_v8.estimate(f, after, reply, remaining, end)
            if value is None:
                return actions
            results.append(value)
            info["scenarios"] += 1
        if remaining <= 6:
            wins = sum(x > 0 for x in results)
            value = (wins, min(results), sum(results))
        else:
            risk = 0.50 if f.score(s) > 0 else 0.30
            expected = 0.5 * (results[0] + sum(results) / len(results))
            value = (1 - risk) * expected + risk * min(results) - 0.15 * f.score(after)
            if orders == base:
                value += retention * f.land
        if best is None or value > best:
            best, choice = value, orders
    info["override"] = choice != base
    return [dict(type=k, dir=d) for k, _, d in choice]


class PlayerAG12(bot_v61.Player):
    """Group A & General controller with MemoryV2, Macro-Enclosure, Sabotage & Wing Posture."""

    def __init__(self, family: str = "general"):
        super().__init__()
        self.memory = MemoryV2()
        self.family = family

    def plan(self, game, board, t, end, info):
        men = my_masons(board)
        turns_total = max(1, game.get("turns", 100))
        remaining = turns_total - t
        left = (remaining + 1) // 2
        bonus = game["bonus"]
        pool = Pool(board, bonus, left)
        info["macro_boosted"] = inject_macro_targets(pool, board, bonus)
        info["sabotaged"] = inject_enemy_sabotage(pool, board, bonus)
        if _apply_asymmetric_wing_bias(pool, board, t / turns_total):
            info["wing_posture"] = True

        style = bot_v51.select_style(bonus, board, left)
        info["style"] = style
        bias = bot_v61.Pressure(self.memory.forecast(board, bonus), self.history)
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

        model = info.get("model", "wall")
        if self.family == "A":
            defend_win = min(24, max(12, int(round(turns_total * 0.20))))
            if 1 < remaining <= defend_win and perf_counter() < end:
                return defend_v2(
                    field_v2(board, bonus), read(board), board, actions,
                    remaining, model, end, info, 0.45,
                )
        elif self.family == "general":
            guard_win = max(22, int(round(turns_total * 0.36)))
            if 6 < remaining <= guard_win and perf_counter() < end:
                f2, s = field_v2(board, bonus), read(board)
                return protect_v2(
                    f2, s, board, actions, remaining, model, end, info,
                    threshold=max(2 * f2.land, f2.castle),
                )
        return endgame.improve(game, board, t, actions, end, info)


class GuardB12(PlayerAG12):
    """Group B controller using Frontier v2 multi-castle rollouts + MemoryV2 + Guard."""

    def __init__(self, max_rollout_depth: int = 7):
        super().__init__("B")
        self.opening = None
        self.max_rollout_depth = max_rollout_depth

    def _base_v61_plan(self, game, board, t, end, info):
        return super().plan(game, board, t, end, info)

    def plan(self, game, board, t, end, info):
        turns_total = game.get("turns", 100)
        remaining = turns_total - t
        left = (remaining + 1) // 2
        if t < 2:
            self.opening = opening_book.lookup(game, board, t)
        prior = self.opening if t < 20 else None
        info["book"] = prior

        base = self._base_v61_plan(game, board, t, end, info)
        if info.get("reason") or remaining <= 6 or perf_counter() >= end:
            return base

        f2, s = field_v2(board, game["bonus"]), read(board)
        recent = 0
        for _, cells in self.history:
            recent |= mask(cells)
        previous = self.history[-1][0] if self.history else ()
        model = info.get("model", "wall")
        reply = RESPONSE_V2.get(model, "raid")
        depth = min(self.max_rollout_depth, left)

        initial = []
        for p, a in zip(s.men, base):
            dx, dy = DIRS[a["dir"]]
            initial.append((a["type"], p + dx + f2.w * dy, a["dir"]))
        options = [("settle", tuple(initial), True)]
        for style in STYLES:
            orders = f2.orders(s, style, left, recent, previous)
            options.append((style, orders, False))

        best = float("-inf")
        chosen = base
        info["branches"] = 0
        for style, orders, is_base in options:
            score = bot_v7.rollout(f2, s, orders, style, reply, remaining, depth, end)
            if score is None:
                break
            info["branches"] += 1
            if prior == style and not is_base:
                score += f2.land * (2 - t / 10)
            if is_base:
                score += f2.wall
            if score > best:
                best = score
                info["style"] = "v6.1+macro" if is_base else style
                chosen = [dict(type=k, dir=d) for k, _, d in orders]

        # Late & mid-late Group B defense
        window = 12
        guard_upper = max(40, int(round(turns_total * 0.40)))
        if 1 < remaining <= window and perf_counter() < end:
            return defend_v2(f2, s, board, chosen, remaining, model, end, info, retention=1.5)
        if window < remaining <= guard_upper and perf_counter() < end:
            return protect_v2(f2, s, board, chosen, remaining, model, end, info)
        return chosen


class Player(bot_v81.Player):
    routes = {
        **bot_v81.Player.routes,
        "A": ("v12+A", lambda: PlayerAG12("A")),
        "B": ("v12+B", GuardB12),
    }

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        if self.engine is None:
            name = bot_v81.identify(board)
            self.terrain = name
            if name != "unknown":
                self.route, factory = self.routes[name[0]]
                self.engine = factory()
            else:
                self.route = "v12+general"
                self.engine = PlayerAG12("general")
        info = diagnostics if diagnostics is not None else {}
        actions = self.engine.decide(game, board, time_limit, turn, diagnostics=info, strict=strict)
        info.update(terrain=self.terrain, route=self.route)
        return actions


def decide(game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
    return Player().decide(game, board, time_limit=time_limit, turn=turn,
                           diagnostics=diagnostics, strict=strict)
