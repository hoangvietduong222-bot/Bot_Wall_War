"""Adaptive WallWar policies, sharing the frozen V5 assignment and V4 beam."""
import time

import bot_v4
import bot_v5
import endgame
from model import BUILD, CASTLE, DESTROY, MOVE, my_masons
from targets import Pool, assign

STYLES = ("castle", "wall", "land", "attack", "balanced")


def select_style(bonus, board, left):
    wall, land, castle = (bonus[k] for k in ("wall", "territory", "castle"))
    if wall >= 1.5 * land:
        return "wall"
    if land >= castle:
        return "land"
    if castle >= 4 * land and left >= 5:
        return "castle"
    if left < 8 and any(2 in row for row in board["walls"]):
        return "attack"
    return "balanced"


def adapt(pool, style):
    """Reward contested castle rims, discount repeated trades near enemy masons."""
    if style not in STYLES:
        raise ValueError(style)
    for q, kind in enumerate(pool.kind):
        if not pool.value[q]:
            continue
        if kind == "castle":
            pool.value[q] *= {"castle": 2.45, "wall": 1.3, "balanced": 1.35}.get(style, 1)
        if kind == "block" and style != "land":
            pool.value[q] *= 1.4
        if pool.walls[q] == 2:
            if style in ("attack", "wall"):
                pool.value[q] += pool.wall * 1.05
            elif q in pool.danger and kind not in ("block", "castle"):
                pool.value[q] *= 0.70
        elif style == "wall" and not pool.men[q]:
            pool.value[q] += 0.1 * pool.wall


def rank(board, men, pool, style, forecast, info):
    adapt(pool, style)
    if forecast:
        forecast.adjust(pool)
    jobs = assign([pool.bids(x, y) for x, y in men])
    info["jobs"] = [job.kind for job in jobs if job]
    rows = bot_v5.candidates(board, men, pool, jobs)
    for row in rows:
        for j, c in enumerate(row):
            x, y = c.target
            q = x + y*pool.w
            score = c.score
            if c.kind == MOVE:
                # Avoid walking onto a future wall. A center that can be
                # enclosed from this square is a better place to spend a move.
                rim = pool.side[q]
                usable = (len(rim) == 4 and pool.walls[q] == 0 and not pool.terr[q] & 1
                          and all(pool.st[r] != CASTLE for r in rim))
                if usable:
                    built = sum(pool.walls[r] == 1 for r in rim)
                    worth = pool.land + (pool.castle if pool.st[q] == CASTLE else 0)
                    score += worth * (0.09 + 0.12*built)
                elif pool.walls[q] == 1:
                    score *= 0.6
                if style == "wall":
                    score *= 0.70
            elif c.kind == BUILD and not pool.terr[q] & 1:
                # Chains of diagonal walls can close two new cells with one order.
                links = sum(pool.walls[r] == 1 for r, d in pool.walk[q] if d % 2)
                score += 0.30 * pool.land * min(2, links)
            if c.kind in (BUILD, DESTROY) and pool.kind[q] == "castle" and pool.effort[q] <= 2:
                score += 0.23 * pool.castle
            row[j] = c._replace(score=score)
    return rows


def decide(game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False,
           style=None, forecast=None):
    info = diagnostics if diagnostics is not None else {}
    budget = 1.5 if time_limit is None else min(time_limit, 1.5)
    deadline = time.perf_counter() + 0.95 * budget
    t = game.get("turn", 0) if turn is None else turn
    left = (game.get("turns", 100)-t+1)//2
    men = my_masons(board)
    safe = bot_v4.emergency_plan(board, men).actions()
    info["reason"] = "deadline"
    try:
        if time.perf_counter() >= deadline:
            return safe
        style = style or select_style(game["bonus"], board, left)
        info["style"] = style
        pool = Pool(board, game["bonus"], left)
        rows = rank(board, men, pool, style, forecast, info)
        best, reason = bot_v4.search(rows, board, pool.land, pool.castle, 1, deadline)
        info["reason"] = reason
        if best:
            safe = best.actions()
        if reason:
            return safe
        return endgame.improve(game, board, t, safe, deadline, info)
    except Exception:
        if strict:
            raise
        info["reason"] = "exception"
        return safe
