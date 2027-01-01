"""V8: compare replies to late territorial decisions, preserving V6 on C."""
from time import perf_counter

import bot_v61
import bot_v7
import bot_v71
from frontier import field, read, mask
from model import BUILD, DESTROY, DIRS, MOVE
from rules import valid_actions


def encode(s, w, actions):
    orders = []
    for p, a in zip(s.men, actions):
        dx, dy = DIRS[a["dir"]]
        orders.append((a["type"], p + dx + w*dy, a["dir"]))
    return tuple(orders)


def feasible(s, orders):
    """Changes to one mason must preserve simultaneous demolition dependencies."""
    used = set()
    demolished = mask(q for k,q,_ in orders if k == DESTROY)
    for k, q, _ in orders:
        if (k,q) in used:
            return False
        used.add((k,q))
        if k in (BUILD,MOVE) and (1 << q) & s.enemy & ~demolished:
            return False
    return True


def apply_root(f, s, orders):
    # V6.1's endgame can legally dismantle an allied wall. The fast planner
    # otherwise only proposes enemy demolitions.
    removed = mask(q for k,q,_ in orders if k == DESTROY)
    if removed & s.own:
        s = s._replace(own=s.own & ~removed)
    return f.apply(s, orders)


def exposure(f, s):
    """Points of exposed open land within one build of an enemy mason."""
    danger = 0
    for p in s.rivals:
        danger |= f.near[p]
    open_cells = s.land & ~f.closed(s.own)
    buildable = danger & ~f.cities & ~mask(s.men + s.rivals)
    return ((open_cells & buildable).bit_count() * f.land
            + (open_cells & f.cities & danger).bit_count() * f.castle * 0.35)


def changes(board, f, s, base):
    """One-order repairs, closures and incursions. Keep other workers' jobs."""
    for i, p in enumerate(s.men):
        x, y = p % f.w, p // f.w
        for a in valid_actions(board, x, y):
            k, d = a["type"], a["dir"]
            if k not in (BUILD, DESTROY):
                continue
            dx, dy = DIRS[d]
            q = p + dx + f.w*dy
            if k == DESTROY and f.bit[q] & s.own:
                continue
            if base[i] == (k,q,d):
                continue
            trial = base[:i] + ((k,q,d),) + base[i+1:]
            if feasible(s, trial):
                yield trial


def estimate(f, after, reply, remaining, end):
    """after faces the opponent. Reorient for scoring even on an odd finish."""
    state = after
    horizon = min(remaining, 6)
    for ply in range(1, horizon):
        if perf_counter() >= end:
            return None
        style = reply if ply % 2 else "settle"
        actions = f.orders(state, style, (remaining-ply+1)//2)
        state = f.apply(state, actions)
    if horizon % 2:
        return -f.score(state)
    result = f.score(state)
    if horizon < remaining:
        result -= 0.30 * exposure(f, state)
    return result


def defend(f, s, board, actions, remaining, model, end, info, retention=0.45):
    """Keep the incumbent unless a complete panel of replies favours a change."""
    base = encode(s, f.w, actions)
    options = {base: apply_root(f, s, base)}
    for style in ("raid", "block", "rim"):
        if perf_counter() >= end:
            return actions
        trial = f.orders(s, style, (remaining+1)//2)
        options[trial] = f.apply(s, trial)
    edits = []
    for trial in changes(board, f, s, base):
        if perf_counter() >= end:
            return actions
        after = apply_root(f, s, trial)
        edits.append((-f.score(after), trial, after))
    for _, trial, after in sorted(edits, reverse=True)[:3]:
        options[trial] = after

    forecast = bot_v7.RESPONSE[model]
    replies = tuple(dict.fromkeys((forecast, "raid", "rim", "block")))
    best, choice = None, base
    info["scenarios"] = 0
    for orders, after in options.items():
        results = []
        for reply in replies:
            value = estimate(f, after, reply, remaining, end)
            if value is None:
                return actions
            results.append(value)
            info["scenarios"] += 1
        # Reward the worst response as well as the learned model. When ahead,
        # avoid abandoning a secure position in exchange for speculative points.
        if remaining <= 6:
            wins = sum(x > 0 for x in results)
            value = (wins, min(results), sum(results))
        else:
            risk = 0.50 if f.score(s) > 0 else 0.30
            expected = 0.5 * (results[0] + sum(results)/len(results))
            value = (1-risk)*expected + risk*min(results) - 0.15*f.score(after)
            if orders == base:
                value += retention * f.land
        if best is None or value > best:
            best, choice = value, orders
    info["override"] = choice != base
    return [dict(type=k, dir=d) for k, _, d in choice]


class CounterPlayer(bot_v7.Player):
    def __init__(self, family, early=False):
        super().__init__()
        self.family = family
        self.window = (30 if early else 12) if family == "B" else 20
        self.retention = 1.5 if family == "B" and not early else 0.45

    def plan(self, game, board, t, end, info):
        if self.family == "A":
            base = bot_v61.Player.plan(self, game, board, t, end, info)
        else:
            base = super().plan(game, board, t, end, info)
        remaining = game["turns"] - t
        if remaining > self.window or remaining <= 1 or info.get("reason") or perf_counter() >= end:
            return base
        return defend(field(board, game["bonus"]), read(board), board, base, remaining,
                      info["model"], end, info, self.retention)


class Player(bot_v71.Player):
    routes = {
        **bot_v71.Player.routes,
        "A": ("v6.1+defense", lambda: CounterPlayer("A")),
        "B": ("v7+defense", lambda: CounterPlayer("B")),
    }


class EarlyPlayer(Player):
    """Benchmark control, using the original 30-ply defense window on B."""
    routes = {
        **Player.routes,
        "B": ("v7+defense", lambda: CounterPlayer("B", early=True)),
    }
