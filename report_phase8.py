"""Check both sides and initiatives, phase 7 baselines and held-out games."""
import argparse
import json
from itertools import product
from pathlib import Path
from statistics import mean

from benchmark_maps import MAPS
from report_maps import check, read, summary, winner, write
from report_phase7 import key

SRC = Path("results/phase8")
DEST = Path("reports/phase8")
BOTS = ("v8.1", "v9")
PAIRS = [(a,b,"repo") for b in ("v7.1", "v8", "v8.1") for a in BOTS if a != b]
PAIRS += [(a,"atlas",w) for w in ("repo","ally") for a in BOTS]
UNSEEN = [(a,"atlas","repo") for a in BOTS]
B_MAPS = [m for m in MAPS if m.startswith("B")]
CONTROL = [("v9-single", b, w) for a,b,w in PAIRS if a == "v9"]
CONTROL += [(a,"atlas",w) for a in ("v9-condition","v9-prior") for w in ("repo","ally")]
METRICS = ("margin_60","alerts","rescues","adaptive","conditioned","opening_changes",
           "scenarios","overrides","late_changes")
SCORES = ("score","opp_score","margin_20","margin_50","margin_80","wall_diff",
          "territory_diff","castle_diff","match_result","game_result")


def validate(rows, pairs, maps=MAPS, unseen=False):
    expected = {(*p,m,t,o) for p,m,t,o in product(pairs, maps, "12", "01")}
    games = {key(r): r for r in rows}
    check(len(games) == len(rows) and games.keys() == expected, expected ^ games.keys())
    for k,r in games.items():
        a,b,w,m,t,o = k
        family = m[0]
        guard = family == "B"
        learned = guard and a != "v8.1"
        route = {"A":"v6.1+defense", "B":"v8+guard", "C":"v6"}[family]
        check(r["route"] == route + ("+book" if learned else ""), k)
        check(int(r["margin"]) == int(r["score"])-int(r["opp_score"]) ==
              sum(int(r[j]) for j in ("wall_diff","territory_diff","castle_diff")), k)
        other = games[(*k[:-1], str(1-int(o)))]
        check(int(r["game_result"]) == winner([r]), k)
        check(int(r["match_result"]) == winner([r, other]), k)
        check(not any(int(r[j]) for j in ("failed", "overtime", "fallbacks")), k)
        check(int(r["branches"]) == (282 if guard else 0), k)
        check((int(r["scenarios"]) > 0) == (family != "C"), k)
        check(0 <= int(r["rescues"]) <= int(r["alerts"]) <= (14 if guard else 0), k)
        late = int(r["late_changes"])
        terminal = int(r["overrides"]) - int(r["rescues"])
        check(0 <= terminal <= (6 if guard else 10 if family=="A" else 0), k)
        check(terminal <= late <= min(10, terminal + min(4, int(r["rescues"]))), k)
        expected = 0 if not learned else 9 if a=="v9-prior" else 10
        check(int(r["adaptive"]) == expected, k)
        check(int(r["book_turns"]) == (10 if guard and (learned or not unseen) else 0), k)
        check(0 <= int(r["conditioned"]) <= int(r["adaptive"]) <= (10 if learned else 0), k)
        check(0 <= int(r["opening_changes"]) <= int(r["adaptive"]), k)
        if b == "atlas":
            check(r["profile"] == "other" if unseen else r["profile"].startswith(m), k)
            check(int(r["opp_failed"]) == (int(r["opp_build_ally"]) if w=="repo" else 0), k)
        else:
            check(not int(r["opp_failed"]) and not int(r["opp_overtime"]), k)
    return games


def compare(games, variants):
    old = {key(r): r for r in read(Path("reports/phase7/games.csv"))}
    for (a,b,w,m,t,o),r in games.items():
        if b in ("atlas","v7.1"):
            ref = old["v8",b,w,m,t,o]
            if m[0] != "B":
                check(all(r[c] == ref[c] for c in SCORES), key(r))
            elif a == "v8.1":
                check(all(r[c] == ref[c] for c in ("margin_20","margin_50")), key(r))
        if a == "v9" and b != "v8.1":
            ref = games["v8.1",b,w,m,t,o]
            if m[0] != "B":
                check(all(r[c] == ref[c] for c in (*SCORES,"margin_60")), key(r))
    for (a,b,w,m,t,o),r in variants.items():
        if a == "v9" and m[0] != "B":
            ref = variants["v8.1",b,w,m,t,o]
            check(all(r[c] == ref[c] for c in (*SCORES,"margin_60")), key(r))


def summarize(rows, pairs=PAIRS, maps=MAPS):
    for p in pairs:
        pair = [r for r in rows if key(r)[:3] == p]
        for group in (["all","A","B","C",*maps] if maps == MAPS else ["B",*maps]):
            sample = [r for r in pair if group == "all" or r["map"].startswith(group)]
            data = summary(sample, group)
            for col in METRICS:
                data[col] = round(mean(int(r[col]) for r in sample), 3)
            yield data


def output(verify, name, label, rows, pairs, maps=MAPS):
    stats = list(summarize(rows, pairs, maps))
    if verify:
        check(read(DEST/label) == [{k:str(v) for k,v in r.items()} for r in stats], label)
    else:
        write(DEST/name, rows)
        write(DEST/label, stats)
    print(len(rows), name)
    for s in stats:
        if s["group"] in ("all","B"):
            print(*(s[k] for k in ("bot","opponent","rule","group","matches","games","margin","avg_ms")))


def dashboard(verify, rows, variants):
    old = read(Path("reports/phase7/games.csv"))
    previous = [summary([r for r in old if key(r)[:3] == (a,"atlas",rule)
                         and (group=="all" or r["map"].startswith(group))], group)
                for a,rule,group in product(("v7.1","v8"), ("repo","ally"), ("all","A","B","C",*MAPS))]
    data = previous + list(summarize(rows))
    data += [dict(s, opponent="variants") for s in summarize(variants,UNSEEN)]
    path = DEST/"index.html"
    head, tail = path.read_text(encoding="utf8").split("const rows=",1)
    payload, tail = tail.split(";\n",1)
    if verify:
        check(json.loads(payload) == data, "dashboard differs from games")
    else:
        compact = json.dumps(data, ensure_ascii=False, separators=(",",":"))
        path.write_text(head+"const rows="+compact+";\n"+tail,encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    verify = parser.parse_args().verify
    if verify:
        rows = read(DEST/"games.csv")
        variants = read(DEST/"variants.csv")
        controls = read(DEST/"control.csv")
    else:
        rows = read(SRC/"v81.csv") + read(SRC/"v9_final.csv")
        variants = read(SRC/"unseen81.csv") + read(SRC/"unseen9.csv")
        controls = read(SRC/"single.csv") + read(SRC/"gated.csv")
    validate(controls, CONTROL, B_MAPS)
    compare(validate(rows, PAIRS), validate(variants, UNSEEN, unseen=True))
    output(verify, "games.csv","summary.csv",rows,PAIRS)
    output(verify, "variants.csv","variant_summary.csv",variants,UNSEEN)
    output(verify, "control.csv","control_summary.csv",controls,CONTROL,B_MAPS)
    dashboard(verify, rows, variants)
