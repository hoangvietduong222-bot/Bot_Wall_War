"""V5 combines global work assignment, V4 joint feasibility and V4.1 endgame."""
import time

import bot_v4 as v4
import endgame
from model import BUILD, DESTROY, DIRS, MOVE, STAY, my_masons
from rules import valid_actions
from targets import Pool, assign, sequential


def candidates(board, men, pool, jobs):
    combos = v4.combo_actions(board, men)
    rows = []
    for i, (x, y) in enumerate(men):
        job = jobs[i]
        options = []
        for a in valid_actions(board, x, y) + combos[i]:
            kind, d = a["type"], a["dir"]
            dx, dy = DIRS[d]
            u, v = x+dx, y+dy
            q = u + pool.w*v
            combo = a.get("_combo", False)
            if kind == STAY:
                score = -0.1
            elif kind == MOVE:
                score = 0
                if job and job.direction == d:
                    score = job.value * 1.3
                # Prefer a productive work position when no immediate job is reachable.
                score += 0.025 * sum(max(0, pool.value[r]) for r in pool.side[q])
            else:
                if kind == DESTROY and pool.walls[q] == 1:
                    continue
                score = pool.value[q]
                if pool.walls[q] == 2:
                    score = pool.wall + 0.55 * pool.extra[q] if combo else score * 0.8
                if job and job.target == q:
                    score += 0.3 * job.value
                if kind == BUILD and pool.terr[q] & 1 and not pool.extra[q]:
                    score = pool.wall - pool.land
            options.append(v4.Choice(score, kind, d, (u, v), combo))
        options.sort(key=lambda c: -c.score)
        rows.append(options[:5] + [c for c in options[5:] if c.kind in (STAY, DESTROY)])
    return rows


def decide(game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False,
           use_endgame=True, use_dp=True):
    info = diagnostics if diagnostics is not None else {}
    start = time.perf_counter()
    budget = 1.5 if time_limit is None else min(time_limit, 1.5)
    deadline = start + budget * 0.95
    t = game.get("turn", 0) if turn is None else turn
    left = (game.get("turns", 100)-t+1)//2
    men = my_masons(board)
    safe = v4.emergency_plan(board, men).actions()
    info["reason"] = "deadline"
    try:
        if time.perf_counter() >= deadline:
            return safe
        pool = Pool(board, game["bonus"], left)
        allocate = assign if use_dp else sequential
        jobs = allocate([pool.bids(x, y) for x, y in men])
        info["jobs"] = [job.kind for job in jobs if job]
        rows = candidates(board, men, pool, jobs)
        best, reason = v4.search(rows, board, pool.land, pool.castle, 1, deadline)
        info["reason"] = reason
        if best:
            safe = best.actions()
        if use_endgame and not reason:
            return endgame.improve(game, board, t, safe, deadline, info)
        return safe
    except Exception:
        if strict:
            raise
        info["reason"] = "exception"
        return safe
