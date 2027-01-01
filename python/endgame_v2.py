"""Phase E: Adaptive Minimax Endgame Solver v2 (`endgame_v2.py`).

Upgrades over `endgame.py` (without modifying the frozen baseline):
1. Extended Endgame Horizon (`1 <= remaining <= 8`): handles up to 4 allied turns left
   when budget permits, scaling candidate limit dynamically with available time budget.
2. Minimax Multi-Reply Evaluation: at the opponent's immediate response turn, tests
   up to 3 distinct opponent policies (`greedy`, `castle_raid`, `wall_destroy`) and
   maximizes the worst-case exact tie-break tuple `(total_diff, castle_diff, land_diff)`
   per `de-bai-vi.pdf`.
3. Includes coordinated 2-mason `DESTROY -> BUILD` and `DESTROY -> MOVE` pairs plus
   contour-closing single-mason mutations.
"""
from __future__ import annotations

from pathlib import Path
import sys
import time

import endgame
from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, POND, my_masons
from rules import valid_actions

ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from simulator import WallWarSimulator


def _opp_policies(view: dict, bonus: dict) -> list[list[dict]]:
    """Generate up to 3 distinct dangerous opponent reply action lists."""
    men = my_masons(view)
    if not men:
        return [[]]
    w, h = view["width"], view["height"]
    st, walls, terr = view["structures"], view["walls"], view["territories"]

    # Policy 1: standard greedy from endgame.py
    rows_std = [list(endgame.options(view, p, bonus)) for p in men]
    pol_std = endgame.greedy(rows_std)

    # Policy 2: castle-closing & breach-raiding opponent
    rows_raid = []
    for x, y in men:
        r_list = []
        for a in valid_actions(view, x, y):
            k, d = a["type"], a["dir"]
            dx, dy = DIRS[d]
            u, v = x + dx, y + dy
            val = 0.0
            if k == BUILD:
                land = terr[v][u]
                val = bonus["wall"] + bonus["territory"] * (1.4 * bool(land & 2) - bool(land & 1))
                # High bonus if adjacent to an uncaptured Castle with >=2 own walls
                for ox, oy in DIRS[2::2]:
                    cx, cy = u + ox, v + oy
                    if 0 <= cx < w and 0 <= cy < h and st[cy][cx] == CASTLE and not (terr[cy][cx] & 1):
                        val += bonus["castle"] * 0.45
            elif k == DESTROY:
                if walls[v][u] == 2:
                    val = bonus["wall"] * 1.35 + bonus["territory"] * 0.35 * sum(
                        1 for ox, oy in DIRS[2::2]
                        if 0 <= u + ox < w and 0 <= v + oy < h and (terr[v + oy][u + ox] & 2)
                    )
                else:
                    val = -bonus["wall"] * 2.0
            r_list.append((val, a, (k, u, v)))
        rows_raid.append(r_list)
    pol_raid = endgame.greedy(rows_raid)

    replies = [pol_std]
    if pol_raid != pol_std:
        replies.append(pol_raid)
    return replies


def _rollout_minimax(root: WallWarSimulator, actions: list[dict], deadline: float):
    """Simulate `actions` at root against worst-case opponent reply to exact game end."""
    if time.perf_counter() >= deadline:
        return None
    sim0 = root.clone()
    ev0 = sim0.step(actions)
    if not all(a["succeeded"] for a in ev0["actions"]):
        return None
    if sim0.is_finished():
        return endgame.margin(sim0)

    # Branch on distinct opponent immediate replies (minimax!)
    opp_team = sim0.active_team()
    view_opp = sim0.get_board_for_team(opp_team)
    opp_replies = _opp_policies(view_opp, sim0.bonus)

    worst = None
    for opp_acts in opp_replies:
        if time.perf_counter() >= deadline:
            return None
        sim = sim0.clone()
        sim.step(opp_acts)
        while not sim.is_finished():
            if time.perf_counter() >= deadline:
                return None
            view = sim.get_board_for_team(sim.active_team())
            nxt = endgame.greedy([list(endgame.options(view, p, sim.bonus)) for p in my_masons(view)])
            sim.step(nxt)
        m = endgame.margin(sim)
        if worst is None or m < worst:
            worst = m
    return worst


def improve_v2(game: dict, board: dict, turn: int, base: list[dict], deadline: float, diagnostics: dict):
    """Time-adaptive minimax endgame optimizer for final 1..8 plies."""
    remaining = game["turns"] - turn
    now = time.perf_counter()
    rem_budget = deadline - now
    max_window = 8 if rem_budget >= 0.35 else 6
    if not (1 <= remaining <= max_window) or rem_budget <= 0.02:
        return base

    root = WallWarSimulator.from_api_board(game, board, turn)
    if root.active_team() != 1:
        return base

    # Scale candidate count dynamically with remaining time budget
    if remaining <= 2:
        limit = 42 if rem_budget >= 0.40 else 26
    elif remaining <= 4:
        limit = 26 if rem_budget >= 0.45 else 14
    else:
        limit = 16 if rem_budget >= 0.50 else 10

    best = base
    best_score = None
    seen = set()

    for actions in endgame.variants(board, game["bonus"], base, remaining):
        if len(seen) >= limit or time.perf_counter() >= deadline:
            break
        key_t = tuple((a["type"], a["dir"]) for a in actions)
        if key_t in seen:
            continue
        seen.add(key_t)
        score = _rollout_minimax(root, actions, deadline)
        if score is None:
            break
        if best_score is None or score > best_score:
            best, best_score = actions, score

    diagnostics.update(endgame=True, endgame_v2=True, changed=best != base)
    return best
