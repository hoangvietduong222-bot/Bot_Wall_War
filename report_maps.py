"""Validate paired games and summarize each bot, opponent, rule and map."""
import argparse
import csv
from itertools import product
from pathlib import Path
from statistics import mean

from benchmark_maps import MAPS

LOCAL = [("v6", "v5.1"), ("v6.1", "v5.1"), ("v6.1", "v6"),
         ("v7", "v5.1"), ("v7", "v6"), ("v7", "v6.1"), ("v7-no-book", "v6")]
PAIRS = [(a,b,"repo") for a,b in LOCAL] + [
    (a, "atlas", rule) for rule in ("repo", "ally") for a in ("v5.1", "v6", "v6.1", "v7")]
SRC = Path("results/phase6")
DEST = Path("reports/phase6")


def read(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open("w", encoding="utf8", newline="") as f:
        out = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def check(test, context):
    if not test:
        raise ValueError(context)


def winner(rows):
    delta = tuple(sum(int(r[k]) for r in rows) for k in ("margin", "castle_diff", "territory_diff"))
    return (delta > (0,0,0)) - (delta < (0,0,0))


def validate(rows):
    groups = {}
    for row in rows:
        a,b,w = (row[k] for k in ("bot","opponent","rule"))
        key = (a,b,w,row["map"],row["team"])
        groups.setdefault(key, []).append(row)
        check(int(row["margin"]) == int(row["score"]) - int(row["opp_score"]) ==
              sum(int(row[k]) for k in ("wall_diff", "territory_diff", "castle_diff")), row)
        check(int(row["game_result"]) == winner([row]), row)
        check(int(row["failed"]) == 0, row)
        check(int(row["book_turns"]) == (10 if a == "v7" else 0), row)
        check(0 <= int(row["branches"]) <= 282, row)
        if b == "atlas":
            check(row["profile"].startswith(row["map"]), row)
            check(int(row["opp_failed"]) == (int(row["opp_build_ally"]) if w == "repo" else 0), row)
        else:
            check(int(row["opp_failed"]) == 0, row)
    keys = {(*p,n,t) for p,n,t in product(PAIRS,MAPS,("1","2"))}
    check(keys == groups.keys(), keys.symmetric_difference(groups.keys()))
    for key, games in groups.items():
        check(sorted(r["first"] for r in games) == ["0","1"], key)
        check(all(int(r["match_result"]) == winner(games) for r in games), key)


def wdl(rows, k):
    return "/".join(str(sum(int(r[k]) == i for r in rows)) for i in (1,0,-1))


def summary(rows, group):
    matches = [r for r in rows if r["first"] == "1"]
    data = {k: rows[0][k] for k in ("bot", "opponent", "rule")}
    data.update(group=group, matches=wdl(matches, "match_result"), games=wdl(rows, "game_result"),
                wins=sum(r["match_result"] == "1" for r in matches),
                team1=wdl([r for r in matches if r["team"] == "1"], "match_result"),
                team2=wdl([r for r in matches if r["team"] == "2"], "match_result"))
    data["win_pct"] = round(data["wins"]*100/len(matches), 2)
    for k in ("margin", "wall_diff", "territory_diff", "castle_diff", "margin_20", "margin_50",
              "margin_80", "repeats", "moves", "avg_ms", "branches", "book_turns"):
        data[k] = round(mean(float(r[k]) for r in rows),3)
    for k in ("max_ms", "opp_max_ms"):
        data[k] = max(float(r[k]) for r in rows)
    for k in ("failed","opp_failed","opp_build_ally","fallbacks","overtime","opp_overtime","idle"):
        data[k] = sum(int(r[k]) for r in rows)
    return data


def summarize(games):
    for a,b,w in PAIRS:
        rows = [r for r in games if (r["bot"],r["opponent"],r["rule"]) == (a,b,w)]
        yield summary(rows, "all")
        for group in ["A","B","C",*MAPS]:
            yield summary([r for r in rows if r["map"].startswith(group)], group)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify", action="store_true", help="Check published CSV files without rerunning bots")
    args = ap.parse_args()
    if args.verify:
        games = read(DEST/"games.csv")
    else:
        games = [r for file in ("base","baselines","v61","v7","nobook") for r in read(SRC/(file+".csv"))]
    validate(games)
    stats = list(summarize(games))
    if args.verify:
        check(read(DEST/"summary.csv") == [{k:str(v) for k,v in s.items()} for s in stats], "summary.csv")
    else:
        DEST.mkdir(parents=True, exist_ok=True)
        write(DEST/"games.csv", games)
        write(DEST/"summary.csv", stats)
    print(len(games), "games")
    for s in stats:
        if s["group"]=="all":
            print(*(s[k] for k in ("bot","opponent","rule","matches","games","margin","avg_ms")))


if __name__ == "__main__":
    main()
