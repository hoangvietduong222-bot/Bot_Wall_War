"""Validate the 18-map V7.1/V8 tournament and the B-only window experiment."""
import argparse
from itertools import product
from pathlib import Path
from statistics import mean

from benchmark_maps import MAPS
from report_maps import check, read, summary, winner, write

PAIRS = [(a,b,"repo") for a in ("v7.1","v8") for b in ("v6","v6.1","v7")]
PAIRS += [("v8","v7.1","repo")]
PAIRS += [(a,"atlas",rule) for rule in ("repo","ally") for a in ("v7.1","v8")]
CONTROL = [p for p in PAIRS if p[0] == "v8"]
SRC = Path("results/phase7")
DEST = Path("reports/phase7")


def key(row):
    return tuple(row[k] for k in ("bot","opponent","rule","map","team","first"))


def validate(rows, control=False):
    maps = [m for m in MAPS if not control or m.startswith("B")]
    expected = {(*p,m,t,o) for p,m,t,o in product(CONTROL if control else PAIRS, maps, "12", "01")}
    actual = {key(row): row for row in rows}
    check(len(actual) == len(rows) and actual.keys() == expected, expected ^ actual.keys())
    for k,r in actual.items():
        a,b,w,m,t,o = k
        fam = m[0]
        route = {"A":"v6.1", "B":"v7", "C":"v6"}[fam]
        defense = a == "v8" and fam != "C"
        check(r["route"] == route + ("+defense" if defense else ""), k)
        check(int(r["margin"]) == int(r["score"])-int(r["opp_score"]) ==
              sum(int(r[j]) for j in ("wall_diff","territory_diff","castle_diff")), k)
        check(winner([r]) == int(r["game_result"]), k)
        other = actual[(*k[:-1], "1" if o == "0" else "0")]
        check(winner([r,other]) == int(r["match_result"]), k)
        check(int(r["failed"]) == 0, k)
        check(int(r["book_turns"]) == (10 if fam=="B" else 0), k)
        check(int(r["branches"]) == (282 if fam=="B" else 0), k)
        check((int(r["scenarios"]) > 0) == defense, k)
        check(0 <= int(r["late_changes"]) <= int(r["overrides"]) <= 15, k)
        if defense and fam == "B" and not control:
            check(r["overrides"] == r["late_changes"] and int(r["overrides"]) <= 6, k)
        if not defense:
            check(int(r["overrides"]) == 0, k)
        if b == "atlas":
            check(r["profile"].startswith(m), k)
            check(int(r["opp_failed"]) == (int(r["opp_build_ally"]) if w == "repo" else 0), k)
        else:
            check(int(r["opp_failed"]) == 0, k)
    return actual


def verify_paired(games, control, previous):
    # Compare V7.1 to the prior tournament at identical sides/initiative,
    # including pairs previously measured in the other orientation.
    matched = 0
    old = {key(r):r for r in previous}
    for (a,b,w,m,t,o),r in games.items():
        if a == "v7.1":
            policy = r["route"]
            if b == policy:
                continue
            old_key = policy,b,w,m,t,o
            rev = old_key not in old
            if rev:
                old_key = b,policy,w,m,str(3-int(t)),str(1-int(o))
            ref = old[old_key]
            points = (r["score"], r["opp_score"])
            check(points == ((ref["opp_score"],ref["score"]) if rev else
                             (ref["score"],ref["opp_score"])), old_key)
            matched += 1
        elif b != "v7.1":
            ref = games["v7.1",b,w,m,t,o]
            for col in ("margin_20","margin_50"):
                check(r[col] == ref[col], (m,b,col))
            check(r["margin_80"] == ref["margin_80"], (m,b,"margin_80"))
            if m[0] == "C":
                for col in ("score","opp_score","wall_diff","castle_diff","territory_diff"):
                    check(r[col] == ref[col], (m,b,col))
    for k,r in control.items():
        for col in ("margin_20","margin_50"):
            check(games[k][col]==r[col], (k,col))
    print(matched, "V7.1 games matched the earlier baselines")


def summarize(rows, control=False):
    for a,b,w in CONTROL if control else PAIRS:
        pair = [r for r in rows if key(r)[:3] == (a,b,w)]
        groups = ["B", *[m for m in MAPS if m[0]=="B"]] if control else ["all","A","B","C",*MAPS]
        for group in groups:
            sample = [r for r in pair if group=="all" or r["map"].startswith(group)]
            data = summary(sample, group)
            for k in ("scenarios","overrides","late_changes"):
                data[k] = round(mean(int(r[k]) for r in sample),3)
            yield data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if args.verify:
        games = read(DEST/"games.csv")
        control = read(DEST/"control.csv")
    else:
        games = read(SRC/"v71.csv") + read(SRC/"v8_final.csv")
        control = read(SRC/"control.csv")
        for row in control:
            check(row["bot"] == "v8-early",row)
            row["bot"] = "v8"  # same key for pairing, separate control file
    verify_paired(validate(games), validate(control, True), read(Path("reports/phase6/games.csv")))
    for raw,label,rows,trial in [("games","summary",games,False), ("control","control_summary",control,True)]:
        stats = list(summarize(rows,trial))
        if args.verify:
            check(read(DEST/(label+".csv")) == [{k:str(v) for k,v in s.items()} for s in stats], label)
        else:
            DEST.mkdir(parents=True, exist_ok=True)
            write(DEST/(raw+".csv"),rows)
            write(DEST/(label+".csv"),stats)
        print(len(rows), raw)
        for s in stats:
            if s["group"] == ("B" if trial else "all"):
                print(*(s[k] for k in ("bot","opponent","rule","matches","games","margin","avg_ms")))


if __name__ == "__main__":
    main()
