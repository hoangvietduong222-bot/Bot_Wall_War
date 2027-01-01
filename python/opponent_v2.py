"""Phase D: Opponent Modeling v2 & Active Enemy Macro-Bottleneck Sabotage.

Upgrades over `opponent.py` (without modifying the frozen baseline):
1. Bonus-Aware 6-Archetype Opponent Predictor (`wall`, `castle`, `attack`, `farm`,
   `encloser`, `blocker`): scales move/build/destroy preferences by actual `(w_W, w_T, w_C)`
   and tracks two advanced Procon/ATLAS archetypes (`encloser` & `blocker`).
2. Active Enemy Macro-Closure Sabotage (`inject_enemy_sabotage`):
   Uses exact bitboard flood-fill (`f.closed(s.enemy | bit)`) to detect 1-wall (and
   imminent 2-wall near enemy masons) enemy macro-closures worth >= max(3*land, castle),
   boosting `block` and adjacent `destroy` targets in `Pool` so the nearest allied mason
   proactively denies the enclosure.
"""
from __future__ import annotations

from math import exp
from time import perf_counter

from frontier import field, read
from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, STAY, my_masons
from opponent import Forecast, enemy_view, misses, signature
from rules import valid_actions
from simulator import WallWarSimulator

MODELS_V2 = ("wall", "castle", "attack", "farm", "encloser", "blocker")
RESPONSE_V2 = {
    "wall": "spread",
    "castle": "rim",
    "attack": "raid",
    "farm": "settle",
    "encloser": "rim",
    "blocker": "block",
}


def predict_v2(view, bonus: dict | None = None):
    """Six inexpensive bonus-aware reply archetypes."""
    b = bonus or {"wall": 10, "territory": 30, "castle": 100}
    w_ratio = max(0.5, min(3.0, b["wall"] / max(1.0, b["territory"])))
    c_ratio = max(0.5, min(4.0, b["castle"] / max(1.0, b["territory"])))

    w, h = view["width"], view["height"]
    walls, terr, st = view["walls"], view["territories"], view["structures"]
    cities = [
        (x, y) for y, row in enumerate(st) for x, v in enumerate(row)
        if v == CASTLE and not terr[y][x] & 1
    ]
    answers = {m: [] for m in MODELS_V2}
    reserved = {m: set() for m in MODELS_V2}

    for x, y in my_masons(view):
        choices = []
        for a in valid_actions(view, x, y):
            k, d = a["type"], a["dir"]
            dx, dy = DIRS[d]
            u, v = x + dx, y + dy
            if k == DESTROY and walls[v][u] == 1:
                continue
            if k == STAY:
                scores = (-1.0,) * 6
            elif k == MOVE:
                dist = min((max(abs(cx - u), abs(cy - v)) for cx, cy in cities), default=30)
                scores = (
                    0.0,
                    (5.0 - 0.5 * dist) * (0.7 + 0.3 * c_ratio),
                    0.2,
                    0.4,
                    (4.2 - 0.4 * dist),
                    (3.5 - 0.35 * dist),
                )
            else:
                near = [
                    (u + ox, v + oy) for ox, oy in DIRS[2::2]
                    if 0 <= u + ox < w and 0 <= v + oy < h
                ]
                city = any(st[j][i] == CASTLE and not terr[j][i] & 1 for i, j in near)
                opp_city_ring = sum(
                    1 for i, j in near
                    if st[j][i] == CASTLE and sum(
                        1 for rx, ry in ((i+1, j), (i-1, j), (i, j+1), (i, j-1))
                        if 0 <= rx < w and 0 <= ry < h and walls[ry][rx] == 2
                    ) >= 2
                )
                diagonal = sum(
                    0 <= u + i < w and 0 <= v + j < h and walls[v + j][u + i] == 1
                    for i, j in DIRS[1::2]
                )
                if k == BUILD:
                    land = bool(terr[v][u] & 2) - bool(terr[v][u] & 1)
                    scores = (
                        4.0 * w_ratio + land,
                        1.0 + 9.5 * c_ratio * city,
                        1.0 + 1.5 * land,
                        2.0 + 2.2 * diagonal + 4.0 * land,
                        2.5 + 3.0 * diagonal + 6.0 * city + 2.5 * land,
                        1.5 + 9.0 * opp_city_ring + 4.0 * city + 2.0 * land,
                    )
                else:
                    scores = (
                        2.0 * w_ratio,
                        1.0 + 7.5 * c_ratio * city,
                        8.5,
                        1.0 + diagonal,
                        2.0 + 5.5 * city + 1.5 * diagonal,
                        5.5 + 8.0 * opp_city_ring + 4.0 * city,
                    )
            choices.append((scores, (k, u, v), a))

        for index, name in enumerate(MODELS_V2):
            _, key_t, order = max(
                (c for c in choices if c[1] not in reserved[name]),
                key=lambda c: c[0][index],
            )
            answers[name].append(order)
            reserved[name].add(key_t)
    return answers


class MemoryV2:
    """Per-game 6-archetype opponent tracker compatible with V6.1/V8.1/V10 interfaces."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.errors = dict.fromkeys(MODELS_V2, 0.0)
        self.pending = None
        self.last_turn = None
        self.cached = None
        self.confirmed = False
        self.metrics = {}

    def confirm(self, turn, accepted):
        if self.last_turn == turn:
            self.confirmed = self.confirmed or accepted

    def observe(self, turn, board):
        if self.last_turn == turn:
            return
        if self.last_turn is not None and (turn != self.last_turn + 2 or not self.confirmed):
            self.reset()
        self.metrics = {}
        if self.pending:
            forecasts, selected = self.pending
            actual = signature(board)
            for name, guess in forecasts.items():
                wall, land, men = misses(guess, actual)
                loss = wall + 0.5 * land + men
                self.errors[name] = 0.68 * self.errors[name] + loss
                if name == selected:
                    self.metrics.update(
                        wall_miss=wall, land_miss=land, mason_miss=men,
                        evaluated=1, exact=int(loss == 0), loss=loss,
                    )
                if name == "wall":
                    self.metrics["fixed_loss"] = loss
        self.last_turn, self.confirmed, self.pending, self.cached = turn, False, None, None

    def forecast(self, board, bonus: dict | None = None) -> Forecast:
        low = min(self.errors.values())
        weights = {k: exp(-0.45 * (v - low)) for k, v in self.errors.items()}
        total = sum(weights.values())
        view = enemy_view(board)
        positions = my_masons(view)
        builds, destroys = {}, {}
        for name, actions in predict_v2(view, bonus).items():
            w_norm = weights[name] / total
            for (x, y), action in zip(positions, actions):
                if action["type"] not in (BUILD, DESTROY):
                    continue
                dx, dy = DIRS[action["dir"]]
                q = x + dx + (y + dy) * board["width"]
                table = builds if action["type"] == BUILD else destroys
                table[q] = table.get(q, 0.0) + w_norm
        atk_prob = (weights["attack"] + 0.6 * weights["blocker"]) / total
        return Forecast(builds, destroys, min(1.0, atk_prob))

    def prepare(self, game, board, turn, actions, deadline):
        if turn + 2 >= game["turns"] or perf_counter() >= deadline:
            return
        sim = WallWarSimulator.from_api_board(game, board, turn)
        if sim.active_team() != 1:
            return
        sim.step(actions)
        guesses, cache = {}, {}
        view2 = sim.get_board_for_team(2)
        for name, orders in predict_v2(view2, game.get("bonus")).items():
            if perf_counter() >= deadline:
                return
            key_t = tuple((a["type"], a["dir"]) for a in orders)
            if key_t not in cache:
                trial = sim.clone()
                trial.step(orders)
                cache[key_t] = signature(trial.get_board_for_team(1))
            guesses[name] = cache[key_t]
        self.pending = guesses, min(self.errors, key=self.errors.get)


def inject_enemy_sabotage(pool, board, bonus) -> int:
    """Detect 1-wall enemy macro-closures and boost blocking/breaching targets in `pool`."""
    f = field(board, bonus)
    s = read(board)
    if not s.enemy:
        return 0
    bits = f.bit
    base_enemy_closed = f.closed(s.enemy)
    # Cells within 2 steps of an enemy mason (imminent closure threat!)
    enemy_reach = 0
    for r_pos in s.rivals:
        enemy_reach |= f.near[r_pos]
        for nb, _ in pool.walk[r_pos]:
            enemy_reach |= f.near[nb]

    min_worth = max(2 * pool.land, pool.castle)
    sabotaged = 0
    for q in range(pool.w * pool.h):
        if pool.walls[q] == 2 or pool.st[q] == CASTLE:
            continue
        bit = bits[q]
        # Must touch >=2 enemy walls in 8-neighborhood to close an enemy contour
        if ((f.near[q] | f.diagonal[q]) & s.enemy).bit_count() < 2:
            continue
        new_enemy_closed = f.closed(s.enemy | bit)
        enemy_gain = (new_enemy_closed & ~base_enemy_closed) & ~s.other
        if not enemy_gain:
            continue
        c_cnt = (enemy_gain & f.cities).bit_count()
        l_cnt = enemy_gain.bit_count()
        # Also count our open land/castles that would be swallowed by enemy closed territory!
        swallowed = (new_enemy_closed & ~base_enemy_closed) & s.land
        worth = (
            l_cnt * pool.land
            + c_cnt * pool.castle
            + swallowed.bit_count() * pool.land * 0.8
            + (swallowed & f.cities).bit_count() * pool.castle * 0.8
        )
        if worth < min_worth:
            continue

        imminent = bool(bit & enemy_reach)
        urgency = 0.82 if imminent else 0.42
        # 1) If q is empty (not our wall yet), block it by building our own wall at q!
        if pool.walls[q] == 0 and pool.men[q] == 0:
            boost = worth * urgency
            if boost > pool.extra[q]:
                pool.value[q] += boost - pool.extra[q]
                pool.kind[q] = "block"
                pool.effort[q] = 1
                pool.extra[q] = boost
                sabotaged += 1
        # 2) Also reward demolishing adjacent enemy contour walls to break the bottleneck!
        for adj_ew in (r for r, _ in pool.walk[q] if pool.walls[r] == 2):
            # Verify demolishing adj_ew actually prevents `q` from closing the region
            still_closed = f.closed((s.enemy & ~bits[adj_ew]) | bit)
            prevented = (new_enemy_closed & ~still_closed)
            if prevented.bit_count() >= max(2, l_cnt // 2):
                d_boost = worth * urgency * 0.58
                if d_boost > pool.extra[adj_ew]:
                    pool.value[adj_ew] += d_boost - pool.extra[adj_ew]
                    pool.kind[adj_ew] = "block"
                    pool.effort[adj_ew] = 1
                    pool.extra[adj_ew] = d_boost
                    sabotaged += 1
    return sabotaged
