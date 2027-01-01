"""V10 (Round 2): Procon 34 Untracked Contour-Closure + Extended Hazard Guard + General Opponent Memory.

Upgrades over V8.1:
1. Group B Late-Game Collapse Fix (B13 turns 88-93) & Mid-Game Castle Guard (B21 turns 36-59):
   - Shrinks CounterPlayer("B") heuristic `defend` window from 12 down to 6 plies
     (where `estimate` reaches exact game end without non-terminal heuristic distortion),
     extending `bot_v81.protect` across turns 60..93 (`6 < remaining <= 40`).
   - Adds high-threshold Castle-swing guard (`danger >= castle`) across turns 36..59
     (`40 < remaining <= 64`) on both Group B and Group A.
2. Zero-Double-Count Multi-Cell Contour Closure (`_rank_untracked_closure`):
   - Rewards single-wall builds that enclose cells NOT already credited by `targets.Pool`
     (i.e. multi-cell Procon 34 contour closures beyond immediate 1x1 diamond rings / castle rings),
     preventing pruning before `bot_v4.search` without double-counting 1x1 rings.
3. General / Unknown Map Upgrade (`GeneralPlayer`):
   - Replaces V8.1's stateless `v5.1` fallback on unseen maps with per-game opponent
     modeling (`opponent.Memory`), untracked multi-cell contour closure, and late-game
     hazard protection (`6 < remaining <= 30`).
"""
from time import perf_counter

import bot_v4
import bot_v51
import bot_v61
import bot_v7
import bot_v8
import bot_v81
import endgame
from frontier import field, read
from model import BUILD, CASTLE, DESTROY, MOVE, my_masons
from targets import Pool


def _protect_with_threshold(f, s, board, actions, remaining, model, end, info, threshold, margin=None):
    """Generalized V8.1 hazard guard with configurable danger threshold."""
    base = bot_v8.encode(s, f.w, actions)
    replies = tuple(dict.fromkeys((bot_v7.RESPONSE.get(model, "raid"), "raid", "rim", "block")))
    current = bot_v81.assess(f, s, bot_v8.apply_root(f, s, base), replies, remaining, end, info)
    if current is None or current[1] < threshold:
        return actions
    info["alert"] = current[1]
    req_gain = f.land if margin is None else margin
    best, choice = current[0] + req_gain, base
    for trial in bot_v8.changes(board, f, s, base):
        if perf_counter() >= end:
            return actions
        result = bot_v81.assess(f, s, bot_v8.apply_root(f, s, trial), replies, remaining, end, info)
        if result is None:
            return actions
        if result[1] <= current[1] and result[0] > best:
            best, choice = result[0], trial
    if choice != base:
        info["rescue"] = info["override"] = True
    return [dict(type=k, dir=d) for k, _, d in choice]


def _rank_untracked_closure(board, bonus, men, pool, style, forecast, info):
    """Augment V5.1 ranking with multi-cell contour closures invisible to `targets.Pool`."""
    rows = bot_v51.rank(board, men, pool, style, forecast, info)
    f = field(board, bonus)
    s = read(board)
    bits = f.bit
    base_closed = f.closed(s.own)

    # Precompute cells already credited by Pool when building at q:
    # 1) Immediate 1x1 non-castle neighbor c whose other 3 sides are already own walls
    # 2) Castle cluster cells when q is the last missing wall of that cluster (`pool.kind[q] == 'castle' and pool.effort[q] == 1`)
    cache = {}
    for row in rows:
        for j, c in enumerate(row):
            if c.kind != BUILD or c.requires_destroy:
                continue
            x, y = c.target
            q = x + y * pool.w
            bit = bits[q]
            if s.own & bit:
                continue
            if q not in cache:
                new_closed = f.closed(s.own | bit)
                gained = (new_closed & ~base_closed) & ~s.land
                if not gained:
                    cache[q] = 0.0
                else:
                    # Mask out immediate 1x1 rings already priced by Pool
                    tracked = 0
                    for nb in pool.side[q]:
                        if pool.st[nb] != CASTLE and all(
                            r == q or pool.walls[r] == 1 for r in pool.side[nb]
                        ) and len(pool.side[nb]) == 4:
                            tracked |= bits[nb]
                    untracked = gained & ~tracked
                    if pool.kind[q] == "castle" and pool.effort[q] == 1:
                        # Castle cluster closure is already credited in Pool + V5.1;
                        # only reward extra non-castle territory swept into the contour!
                        untracked &= ~f.cities
                    if untracked:
                        pts = (
                            untracked.bit_count() * f.land
                            + (untracked & f.cities).bit_count() * f.castle
                        )
                        cache[q] = pts * 0.75
                    else:
                        cache[q] = 0.0
            extra_sc = cache[q]
            if extra_sc:
                row[j] = c._replace(score=c.score + extra_sc)
    return rows


class GuardB10(bot_v8.CounterPlayer):
    """Group B controller: terminal-only `defend` (<=6 plies) + extended `protect` (7..64 plies)."""

    def __init__(self):
        super().__init__("B")
        self.window = 6  # Only use `defend` when `estimate` reaches exact game end!

    def plan(self, game, board, t, end, info):
        base = super().plan(game, board, t, end, info)
        remaining = game["turns"] - t
        if info.get("reason") or perf_counter() >= end:
            return base
        if 6 < remaining <= 40:
            f, s = field(board, game["bonus"]), read(board)
            return _protect_with_threshold(
                f, s, board, base, remaining, info["model"], end, info,
                threshold=2 * f.land,
            )
        if 40 < remaining <= 64:
            f, s = field(board, game["bonus"]), read(board)
            return _protect_with_threshold(
                f, s, board, base, remaining, info["model"], end, info,
                threshold=max(f.castle, 3 * f.land),
            )
        return base


class GuardA10(bot_v8.CounterPlayer):
    """Group A controller: V8 CounterPlayer('A') + mid-game Castle-swing protection."""

    def __init__(self):
        super().__init__("A")

    def plan(self, game, board, t, end, info):
        base = super().plan(game, board, t, end, info)
        remaining = game["turns"] - t
        if 20 < remaining <= 50 and not info.get("reason") and perf_counter() < end:
            f, s = field(board, game["bonus"]), read(board)
            return _protect_with_threshold(
                f, s, board, base, remaining, info["model"], end, info,
                threshold=max(f.castle, 3 * f.land),
            )
        return base


class GeneralPlayer(bot_v61.Player):
    """V6.1 (Memory + Pressure + Anti-Thrashing) + Untracked Contour Closure + Hazard Guard."""

    def plan(self, game, board, t, end, info):
        men = my_masons(board)
        turns_total = game.get("turns", 100)
        remaining = turns_total - t
        left = (remaining + 1) // 2
        pool = Pool(board, game["bonus"], left)
        style = bot_v51.select_style(game["bonus"], board, left)
        info["style"] = style
        bias = bot_v61.Pressure(self.memory.forecast(board), self.history)
        rows = _rank_untracked_closure(board, game["bonus"], men, pool, style, bias, info)

        # Apply V6.1 anti-backtracking and anti-thrashing penalties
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
        if 6 < remaining <= 36 and perf_counter() < end:
            f, s = field(board, game["bonus"]), read(board)
            thresh = max(2 * f.land, f.castle)
            return _protect_with_threshold(
                f, s, board, actions, remaining, info.get("model", "wall"), end, info,
                threshold=thresh,
            )
        return endgame.improve(game, board, t, actions, end, info)


class Player(bot_v81.Player):
    routes = {
        **bot_v81.Player.routes,
        "A": ("v10+A", GuardA10),
        "B": ("v10+B", GuardB10),
    }

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        if self.engine is None:
            name = bot_v81.identify(board)
            self.terrain = name
            if name != "unknown":
                self.route, factory = self.routes[name[0]]
                self.engine = factory()
            else:
                self.route = "v10+general"
                self.engine = GeneralPlayer()
        info = diagnostics if diagnostics is not None else {}
        actions = self.engine.decide(game, board, time_limit, turn, diagnostics=info, strict=strict)
        info.update(terrain=self.terrain, route=self.route)
        return actions


def decide(game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
    return Player().decide(game, board, time_limit=time_limit, turn=turn,
                           diagnostics=diagnostics, strict=strict)
