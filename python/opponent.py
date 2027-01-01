"""Per-game forecasts on normalized boards. No network or global match state."""
from dataclasses import dataclass
from math import exp
from time import perf_counter

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, STAY, my_masons
from rules import valid_actions
from simulator import WallWarSimulator

MODELS = ("wall", "castle", "attack", "farm")


def enemy_view(board):
    return dict(board,
                masons=[[-n for n in row] for row in board["masons"]],
                walls=[[(0, 2, 1)[n] for n in row] for row in board["walls"]],
                territories=[[(0, 2, 1, 3)[n] for n in row] for row in board["territories"]])


def predict(view):
    """Four inexpensive reply policies, sharing legal moves and local features."""
    w, h = view["width"], view["height"]
    walls, terr, st = view["walls"], view["territories"], view["structures"]
    cities = [(x, y) for y, row in enumerate(st) for x, v in enumerate(row)
              if v == CASTLE and not terr[y][x] & 1]
    answers = {m: [] for m in MODELS}
    reserved = {m: set() for m in MODELS}
    for x, y in my_masons(view):
        choices = []
        for a in valid_actions(view, x, y):
            k, d = a["type"], a["dir"]
            dx, dy = DIRS[d]
            u, v = x+dx, y+dy
            if k == DESTROY and walls[v][u] == 1:
                continue
            if k == STAY:
                scores = (-1,)*4
            elif k == MOVE:
                dist = min((max(abs(cx-u), abs(cy-v)) for cx, cy in cities), default=30)
                scores = (0, 5 - 0.5*dist, 0, 0)
            else:
                near = [(u+ox, v+oy) for ox, oy in DIRS[2::2]
                        if 0 <= u+ox < w and 0 <= v+oy < h]
                city = any(st[j][i] == CASTLE and not terr[j][i] & 1 for i, j in near)
                diagonal = sum(0 <= u+i < w and 0 <= v+j < h and walls[v+j][u+i] == 1
                               for i, j in DIRS[1::2])
                if k == BUILD:
                    land = bool(terr[v][u] & 2) - bool(terr[v][u] & 1)
                    scores = (4 + land, 1 + 10*city, 1 + land, 2 + 2*diagonal + 4*land)
                else:
                    scores = (2, 1 + 8*city, 8, 1 + diagonal)
            choices.append((scores, (k, u, v), a))
        for index, name in enumerate(MODELS):
            _, key, order = max((c for c in choices if c[1] not in reserved[name]),
                                key=lambda c: c[0][index])
            answers[name].append(order)
            reserved[name].add(key)
    return answers


def signature(board):
    return (bytes(v for row in board["walls"] for v in row),
            bytes(v for row in board["territories"] for v in row),
            tuple(sorted((-n, x, y) for y, row in enumerate(board["masons"])
                         for x, n in enumerate(row) if n < 0)))


def misses(predicted, actual):
    return tuple(sum(x != y for x, y in zip(a, b)) + abs(len(a)-len(b))
                 if a != b else 0 for a, b in zip(predicted, actual))


@dataclass
class Forecast:
    builds: dict
    destroys: dict
    attack: float

    def adjust(self, pool):
        # Contest the last free edge before an enemy closure. Do not endlessly
        # replace unimportant walls within reach of a likely demolition.
        for q, probability in self.builds.items():
            if pool.walls[q] or pool.men[q]:
                continue
            value = pool.wall + (pool.land if pool.kind[q] == "block" else 0)
            pool.value[q] += probability * value
        for q in pool.danger:
            if pool.walls[q] == 0 and pool.kind[q] not in ("block", "castle") and pool.effort[q] > 1:
                pool.value[q] *= 1 - 0.55*self.attack
        for q, probability in self.destroys.items():
            for cell in pool.side[q]:
                for other in pool.side[cell]:
                    if pool.kind[other] in ("castle", "farm") and pool.effort[other] == 1:
                        pool.value[other] += probability * pool.land


class Memory:
    def __init__(self):
        self.reset()

    def reset(self):
        self.errors = dict.fromkeys(MODELS, 0.)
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
                self.errors[name] = 0.68*self.errors[name] + loss
                if name == selected:
                    self.metrics.update(wall_miss=wall, land_miss=land, mason_miss=men,
                                        evaluated=1, exact=int(loss == 0), loss=loss)
                if name == "wall":
                    self.metrics["fixed_loss"] = loss
        self.last_turn, self.confirmed, self.pending, self.cached = turn, False, None, None

    def forecast(self, board):
        low = min(self.errors.values())
        weights = {k: exp(-0.45*(v-low)) for k, v in self.errors.items()}
        total = sum(weights.values())
        view = enemy_view(board)
        positions = my_masons(view)
        builds, destroys = {}, {}
        for name, actions in predict(view).items():
            for (x, y), action in zip(positions, actions):
                if action["type"] not in (BUILD, DESTROY):
                    continue
                dx, dy = DIRS[action["dir"]]
                q = x+dx + (y+dy)*board["width"]
                table = builds if action["type"] == BUILD else destroys
                table[q] = table.get(q, 0) + weights[name]/total
        return Forecast(builds, destroys, weights["attack"]/total)

    def prepare(self, game, board, turn, actions, deadline):
        """Predict after our actual orders. Only POST-confirmed turns can train."""
        if turn+2 >= game["turns"] or perf_counter() >= deadline:
            return
        sim = WallWarSimulator.from_api_board(game, board, turn)
        if sim.active_team() != 1:
            return
        sim.step(actions)
        guesses, cache = {}, {}
        for name, orders in predict(sim.get_board_for_team(2)).items():
            if perf_counter() >= deadline:
                return
            key = tuple((a["type"], a["dir"]) for a in orders)
            if key not in cache:
                trial = sim.clone()
                trial.step(orders)
                cache[key] = signature(trial.get_board_for_team(1))
            guesses[name] = cache[key]
        self.pending = guesses, min(self.errors, key=self.errors.get)
