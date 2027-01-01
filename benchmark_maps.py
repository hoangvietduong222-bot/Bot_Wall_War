"""18-map benchmarks. Checkpoint each two-game match and resume by key."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))
from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, my_masons
from simulator import WallWarSimulator, compare_two_game_match

BONUS = dict(wall=10, territory=30, castle=100)
MAPS = [f"{family}{n}" for family in "ABC" for n in (11, 13, 15, 17, 21, 25)]
ROUTED = ("v7.1", "v8", "v8-early", "v8.1", "v9", "v9-single", "v9-condition", "v9-prior")
BOTS = ("v5.1", "v6", "v6.1", "v7", "v7-no-book", *ROUTED)


class AllyBuildSimulator(WallWarSimulator):
    """Resolve builds on starting allied squares after demolition, before scoring."""
    ally_targets = ()

    def step(self, actions):
        men = self.get_masons(self.active_team())
        self.ally_targets = []
        self.accepted = []
        for i, ((x, y), order) in enumerate(zip(men, actions or ())):
            if order["type"] != BUILD or order["dir"] not in (2, 4, 6, 8):
                continue
            dx, dy = DIRS[order["dir"]]
            u, v = x + dx, y + dy
            if (u, v) in men and self.structures[v][u] != CASTLE:
                self.ally_targets.append((i, u, v))
        result = super().step(actions)
        for i in self.accepted:
            result["actions"][i]["succeeded"] = True
        self.ally_targets = ()
        return result

    def update_territories(self):
        # These squares were occupied at turn start and cannot be MOVE targets.
        for i, x, y in self.ally_targets:
            if not self.walls[y][x]:
                self.walls[y][x] = self.active_team()
                self.accepted.append(i)
        super().update_territories()


def player(version, root, initial):
    if version == "atlas":
        folder = str(root/"bot-wallwar-templates"/"python"/"bot")
        if folder not in sys.path:
            sys.path.append(folder)
        from atlas.player import Atlas
        return Atlas(initial)
    if version == "v5.1":
        import bot_v51
        return bot_v51
    if version == "v6":
        import bot_v6
        return bot_v6.Player()
    if version == "v6.1":
        import bot_v61
        return bot_v61.Player()
    if version in ("v7", "v7-no-book"):
        import bot_v7
        return bot_v7.Player(use_book=version == "v7")
    if version == "v7.1":
        import bot_v71
        return bot_v71.Player()
    if version in ("v8", "v8-early"):
        import bot_v8
        return bot_v8.Player() if version == "v8" else bot_v8.EarlyPlayer()
    if version == "v8.1":
        import bot_v81
        return bot_v81.Player()
    if version == "v9" or version.startswith("v9-"):
        import bot_v9
        return bot_v9.Player(version.partition("-")[2] or "robust")
    raise ValueError(version)


def outcome(winner, team):
    return 0 if not winner else 1 if winner == team else -1


def match(task):
    root, name, a, b, side, rule, *variant = task
    maps = variant[0] if variant else root
    engine = AllyBuildSimulator if rule == "ally" else WallWarSimulator
    start = json.loads((maps/"map"/(name+".json")).read_bytes())["board"]
    games, rows = [], []
    for first in (1, 2):
        sim = engine.from_api_board(dict(first=first == 1, turns=100, bonus=BONUS), start)
        games.append(sim)
        rival = 3-side
        players = {i: player(version, root, sim.get_board_for_team(i))
                   for i, version in ((side,a), (rival,b))}
        profile = getattr(players[rival], "key", "")
        if b == "atlas" and (profile != "other" if variant else not profile.startswith(name)):
            raise ValueError((profile, name))
        times = {1: [], 2: []}
        blocked = repeats = moves = branches = book = failures = fallbacks = idle = 0
        checks = overrides = late_changes = alerts = rescues = adaptive = changes = conditioned = 0
        route = ""
        previous = set()
        snapshots = {}
        while not sim.is_finished():
            team, t = sim.active_team(), sim.turn
            game, board = sim.get_game_info_for_team(team), sim.get_board_for_team(team)
            game.pop("turnSeconds")
            game["turn"] = t
            details = {}
            bot = players[team]
            is_atlas = team == rival and b == "atlas"
            begin = perf_counter()
            if is_atlas:
                actions = bot.decide(game, board)
            else:
                actions = bot.decide(game, board, 1.5, t, diagnostics=details, strict=True)
            times[team].append((perf_counter()-begin)*1000)
            if len(actions) != board["mason"]:
                raise ValueError((name, team, t, actions))
            targets = set()
            for (x, y), order in zip(my_masons(board), actions):
                k = order["type"]
                dx, dy = DIRS[order["dir"]]
                if team == side:
                    moves += k == MOVE
                    if k in (BUILD, DESTROY):
                        targets.add((k, x+dx, y+dy))
                elif k == BUILD and board["masons"][y+dy][x+dx] > 0:
                    blocked += 1
            fallbacks += bool(details.get("reason"))
            if team == side:
                if a in ROUTED:
                    if details["terrain"] != name or (route and route != details["route"]):
                        raise ValueError((name, route, details))
                    route = details["route"]
                    alerts += bool(details.get("alert"))
                    rescues += bool(details.get("rescue"))
                    adaptive += bool(details.get("adaptive"))
                    changes += bool(details.get("opening_change"))
                    conditioned += details.get("adaptive", "neutral") != "neutral"
                    checks += details.get("scenarios", 0)
                    overrides += bool(details.get("override"))
                    late_changes += t >= 80 and bool(details.get("override"))
                repeats += len(previous & targets)
                previous = targets
                branches += details.get("branches", 0)
                book += bool(details.get("book"))
                idle += all(o["type"] == 0 for o in actions)
            event = sim.step(actions)
            failed = sum(not r["succeeded"] for r in event["actions"])
            if failed and not is_atlas:
                raise ValueError((name, team, t, event))
            failures += failed
            if hasattr(bot, "confirm"):
                bot.confirm(t, not failed)
            if sim.turn in (20, 50, 60, 80):
                left, right = sim.get_scores()
                snapshots[f"margin_{sim.turn}"] = (left-right)*(1 if side == 1 else -1)
        own, opp = sim.get_score_breakdown(side), sim.get_score_breakdown(rival)
        me, them = times[side], times[rival]
        rows.append(dict(map=name, bot=a, opponent=b, rule=rule, team=side, first=int(first == side),
                         route=route, scenarios=checks, overrides=overrides, late_changes=late_changes,
                         alerts=alerts, rescues=rescues, adaptive=adaptive,
                         opening_changes=changes, conditioned=conditioned,
                         profile=profile, score=own.total, opp_score=opp.total,
                         margin=own.total-opp.total, wall_diff=own.wall-opp.wall,
                         territory_diff=own.territory-opp.territory, castle_diff=own.castle-opp.castle,
                         game_result=outcome(sim.get_winner(), side), **snapshots,
                         repeats=repeats, moves=moves, branches=branches, book_turns=book,
                         failed=0, opp_failed=failures, opp_build_ally=blocked,
                         fallbacks=fallbacks, overtime=sum(t>1500 for t in me),
                         opp_overtime=sum(t>1500 for t in them), idle=idle,
                         opp_max_ms=round(max(them),3), avg_ms=round(sum(me)/len(me),3),
                         max_ms=round(max(me),3), p95_ms=round(sorted(me)[47],3)))
    for row in rows:
        row["match_result"] = outcome(compare_two_game_match(*games), side)
    return rows


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--variants", type=Path, help="Read held-out maps from this root, expecting generic ATLAS")
    ap.add_argument("--maps", nargs="+", choices=MAPS, default=MAPS)
    ap.add_argument("--bots", nargs="+", choices=BOTS, default=["v6.1", "v7"])
    ap.add_argument("--opponents", nargs="+", choices=[*BOTS, "atlas"], default=["v5.1", "v6", "atlas"])
    ap.add_argument("--rules", nargs="+", choices=["repo", "ally"], default=["repo", "ally"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--csv", type=Path, required=True)
    args = ap.parse_args()
    tasks = [(args.root.resolve(), n, a, b, side, rule)
             for b in args.opponents for n in args.maps for a in args.bots if a != b
             for rule in (args.rules if b == "atlas" else ["repo"]) for side in (1, 2)]
    if args.variants:
        tasks = [(*t, args.variants.resolve()) for t in tasks]
    args.csv.parent.mkdir(exist_ok=True, parents=True)
    saved = args.csv.with_suffix(".matches")
    saved.mkdir(exist_ok=True)
    def path(t):
        prefix = "variant_" if args.variants else ""
        return saved/(prefix + "_".join(map(str,t[1:6]))+".json")
    missing = [t for t in tasks if not path(t).exists()]
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (task, rows) in enumerate(zip(missing, pool.map(match, missing)), 1):
            target = path(task)
            temp = target.with_suffix(".tmp")
            temp.write_text(json.dumps(rows))
            temp.replace(target)
            if i%10 == 0:
                print(i, len(missing), flush=True)
    with args.csv.open("w", encoding="utf-8", newline="") as f:
        for i, task in enumerate(tasks):
            rows = json.loads(path(task).read_text())
            if not i:
                writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
                writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    run()
