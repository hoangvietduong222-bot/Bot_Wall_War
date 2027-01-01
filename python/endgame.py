"""Bounded rollout for the final three own turns, on a normalized board."""
from pathlib import Path
import sys
import time

from model import BUILD, DESTROY, DIRS, MOVE, my_masons
from rules import valid_actions
# The desktop launcher runs from python/, the offline harness from its parent.
ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from simulator import WallWarSimulator


def margin(sim):
    us, them = (sim.get_score_breakdown(team) for team in (1, 2))
    return (us.total - them.total, us.castle - them.castle, us.territory - them.territory)


def options(board, pos, bonus):
    x, y = pos
    for action in valid_actions(board, x, y):
        kind, d = action["type"], action["dir"]
        dx, dy = DIRS[d]
        u, v = x + dx, y + dy
        if kind == BUILD:
            land = board["territories"][v][u]
            value = bonus["wall"] + bonus["territory"] * (bool(land & 2) - bool(land & 1))
        elif kind == DESTROY:
            value = bonus["wall"] if board["walls"][v][u] == 2 else -bonus["wall"]
        else:
            value = 0
        yield value, action, (kind, u, v)


def greedy(rows):
    reserved, actions = set(), []
    for row in rows:
        value, action, target = max((c for c in row if c[2] not in reserved), key=lambda c: c[0])
        reserved.add(target)
        actions.append(action)
    return actions


def variants(board, bonus, base, remaining):
    """Try complete orders, linked pairs, then single changes in round-robin order."""
    men = my_masons(board)
    rows = [list(options(board, p, bonus)) for p in men]
    quick = greedy(rows)
    yield base
    yield quick
    for i, row in enumerate(rows):
        for _, hit, (kind, x, y) in row:
            if kind != DESTROY or board["walls"][y][x] != 2 or board["masons"][y][x]:
                continue
            for j, (mx, my) in enumerate(men):
                if i == j or abs(mx-x) + abs(my-y) != 1:
                    continue
                candidate = base.copy()
                candidate[i] = hit
                candidate[j] = dict(type=BUILD, dir=DIRS.index((x-mx, y-my)))
                yield candidate

    changes = []
    for i, row in enumerate(rows):
        ranked = sorted(row, key=lambda c: -c[0])
        changes.append([a for _, a, _ in ranked if a != base[i]
                        and (remaining > 2 or a["type"] != MOVE)])
    for k in range(max(map(len, changes), default=0)):
        for i, choices in enumerate(changes):
            if k < len(choices):
                candidate = base.copy()
                candidate[i] = choices[k]
                yield candidate


def rollout(root, actions, deadline):
    """Use real game rules for every turn, including a possible last reply."""
    sim = root.clone()
    while not sim.is_finished():
        if time.perf_counter() >= deadline:
            return None
        if sim.turn != root.turn:
            view = sim.get_board_for_team(sim.active_team())
            actions = greedy([list(options(view, p, sim.bonus)) for p in my_masons(view)])
        event = sim.step(actions)
        if not all(a["succeeded"] for a in event["actions"]):
            return None
    return margin(sim)


def improve(game, board, turn, base, deadline, diagnostics):
    remaining = game["turns"] - turn
    if not 1 <= remaining <= 6 or time.perf_counter() >= deadline:
        return base
    root = WallWarSimulator.from_api_board(game, board, turn)
    if root.active_team() != 1:
        return base
    best, best_score = base, None
    seen = set()
    limit = 24 if remaining <= 2 else 10
    for actions in variants(board, game["bonus"], base, remaining):
        if len(seen) >= limit or time.perf_counter() >= deadline:
            break
        key = tuple((a["type"], a["dir"]) for a in actions)
        if key in seen:
            continue
        seen.add(key)
        score = rollout(root, actions, deadline)
        if score is not None and (best_score is None or score > best_score):
            best, best_score = actions, score
    diagnostics.update(endgame=True, changed=best != base)
    return best
