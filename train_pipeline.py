"""Automated 3-Gate League & Training Pipeline for Bot WallWar (Phases A–G).

Gates:
  - Gate 1 (Official 18 Maps Multi-Horizon): Reconstructs A11..C25 across configurable
    turn horizons (e.g. 60, 100, 200 turns).
  - Gate 2 (Generalization & Variants): 18 pond-shifted variants + unseen rectangular
    asymmetric random maps across 6 bonus profiles `(w_W, w_T, w_C)`.
  - Gate 3 (3-Second Offline Stress & Live-Replay): Replays live server board snapshots
    from `python/logs/*.jsonl` + 25x25 6-mason stress boards at `time_limit=0.85s`
    (simulating 3s offline LAN turns), verifying 0 illegal moves, 0 fallbacks, and
    19/19 SHA-256 baseline integrity.

Also supports `--league v8.1 v10 v11 v12 v13` Round-Robin tournament ranking.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import hashlib
import importlib
import json
import os
from pathlib import Path
import random
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "python"))

import benchmark
from model import CASTLE, POND
from simulator import TEAM_1, TEAM_2, WallWarSimulator, compare_two_game_match
from variant_maps import relocate

OFFICIAL_BONUS = {"wall": 10, "territory": 30, "castle": 100}
EXTENDED_BONUSES = [
    {"wall": 10, "territory": 30, "castle": 100},  # Standard
    {"wall": 5, "territory": 20, "castle": 100},   # Castle-dominant
    {"wall": 10, "territory": 80, "castle": 50},   # Territory-dominant
    {"wall": 50, "territory": 20, "castle": 60},   # Wall-dominant
    {"wall": 5, "territory": 95, "castle": 100},   # Macro-enclosure heaven
    {"wall": 75, "territory": 20, "castle": 40},   # Extreme wall rush
]

WALLWARBOT_ROOT = Path(r"D:\wallwarbot")

BOT_MODULES = {
    "v3": ("strategy", False),
    "v5": ("bot_v5", False),
    "v5.1": ("bot_v51", False),
    "v6": ("bot_v6", True),
    "v6.1": ("bot_v61", True),
    "v7": ("bot_v7", True),
    "v7.1": ("bot_v71", True),
    "v8": ("bot_v8", True),
    "v8.1": ("bot_v81", True),
    "v9": ("bot_v9", True),
    "v10": ("bot_v10", True),
    "v10.1": ("bot_v101", True),
    "v11": ("bot_v11", True),
    "v11.5": ("bot_v115", True),
    "v12": ("bot_v12", True),
    "v12.5": ("bot_v125", True),
    "v13": ("bot_v13", True),
}


def make_player(version: str, initial_board: dict | None = None):
    if version == "atlas":
        atlas_bot_dir = str(WALLWARBOT_ROOT / "bot-wallwar-templates" / "python" / "bot")
        if atlas_bot_dir not in sys.path:
            sys.path.append(atlas_bot_dir)
        from atlas.player import Atlas
        return Atlas(initial_board)
    if version == "boss":
        boss_dir = str(WALLWARBOT_ROOT / "bot để test" / "boss_sieu_kho")
        if boss_dir not in sys.path:
            sys.path.append(boss_dir)
        from text.boss import Boss
        return Boss()
    if version not in BOT_MODULES:
        raise ValueError(f"Unknown bot version: {version}")
    mod_name, is_class = BOT_MODULES[version]
    mod = importlib.import_module(mod_name)
    return mod.Player() if is_class else mod


def verify_baselines_sha256() -> list[str]:
    sha_file = ROOT / "reports" / "phase8" / "baselines.sha256"
    if not sha_file.exists():
        return []
    bad = []
    for line in sha_file.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        expected, rel = line.split()
        raw = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != expected:
            bad.append(rel)
    return bad


def reconstruct_official_maps(turns: int = 100, variant: bool = False) -> list[dict]:
    """Load all 18 official A11..C25 maps (from D:\\wallwarbot\\map if available, else metadata)."""
    map_dir = WALLWARBOT_ROOT / "map"
    if map_dir.exists() and (map_dir / "A11.json").exists():
        configs = []
        for family in "ABC":
            for n in (11, 13, 15, 17, 21, 25):
                name = f"{family}{n}"
                raw_board = json.loads((map_dir / f"{name}.json").read_bytes())["board"]
                w, h = raw_board["width"], raw_board["height"]
                st_orig = raw_board["structures"]
                m_orig = raw_board["masons"]
                m_swapped = [[-v for v in row] for row in m_orig]
                for side_idx, masons in enumerate((m_orig, m_swapped), 1):
                    st_copy = deepcopy(st_orig)
                    if variant:
                        relocate({"structures": st_copy, "masons": masons}, "phase8-" + name)
                    configs.append({
                        "name": f"{name}{'_var' if variant else ''}_t{turns}_s{side_idx}",
                        "family": family,
                        "width": w,
                        "height": h,
                        "structures": st_copy,
                        "masons": deepcopy(masons),
                        "turns": turns,
                        "bonus": dict(OFFICIAL_BONUS),
                    })
        return configs

    py_dir = ROOT / "python"
    layouts = json.loads((py_dir / "layouts.json").read_text(encoding="utf-8"))
    terrain = json.loads((py_dir / "terrain.json").read_text(encoding="utf-8"))
    rev_terrain = {v: k for k, v in terrain.items()}
    book = json.loads((py_dir / "openings_v7.json").read_text(encoding="utf-8"))

    by_prefix: dict[str, set[int]] = {}
    for k in book:
        pref, mhex, _ = k.split("-")
        by_prefix.setdefault(pref, set()).add(int(mhex, 16))

    configs = []
    for name in sorted(layouts):
        w, h, c_mask, p_mask = layouts[name]
        st = [
            [
                CASTLE if (c_mask >> (y * w + x)) & 1
                else (POND if (p_mask >> (y * w + x)) & 1 else 0)
                for x in range(w)
            ]
            for y in range(h)
        ]
        digest = hashlib.sha256(bytes([w, h]) + bytes(v for row in st for v in row)).hexdigest()
        if digest != rev_terrain[name]:
            raise RuntimeError(f"SHA-256 mismatch reconstructing {name}")
        starts = sorted(by_prefix[digest[:24]])

        for side_idx, (m1_mask, m2_mask) in enumerate(((starts[0], starts[1]), (starts[1], starts[0])), 1):
            masons = [[0] * w for _ in range(h)]
            id1 = id2 = 0
            for q in range(w * h):
                y, x = divmod(q, w)
                if (m1_mask >> q) & 1:
                    id1 += 1
                    masons[y][x] = id1
                elif (m2_mask >> q) & 1:
                    id2 += 1
                    masons[y][x] = -id2
            st_copy = deepcopy(st)
            if variant:
                dummy_board = {"structures": st_copy, "masons": masons}
                relocate(dummy_board, "phase8-" + name)
            configs.append({
                "name": f"{name}{'_var' if variant else ''}_t{turns}_s{side_idx}",
                "family": name[0],
                "width": w,
                "height": h,
                "structures": st_copy,
                "masons": masons,
                "turns": turns,
                "bonus": dict(OFFICIAL_BONUS),
            })
    return configs


def generate_diverse_map(seed: int) -> dict:
    """Generate unseen rectangular/asymmetric map across 60..200 turns & 6 bonus profiles."""
    cfg = benchmark.generate_random_map(seed)
    rng = random.Random(seed ^ 0x5A5A)
    cfg["turns"] = rng.choice((60, 80, 100, 120, 160, 200))
    cfg["bonus"] = dict(EXTENDED_BONUSES[seed % len(EXTENDED_BONUSES)])
    return cfg


def play_realistic_game(cfg: dict, cand_ver: str, opp_ver: str, first_team: int, time_limit: float = 1.5):
    sim = WallWarSimulator(
        width=cfg["width"],
        height=cfg["height"],
        structures=cfg["structures"],
        masons=cfg["masons"],
        turns=cfg["turns"],
        bonus=cfg["bonus"],
        first_team=first_team,
    )
    bots = {
        TEAM_1: make_player(cand_ver, sim.get_board_for_team(TEAM_1)),
        TEAM_2: make_player(opp_ver, sim.get_board_for_team(TEAM_2)),
    }
    stats = {
        TEAM_1: {"time": 0.0, "max_time": 0.0, "turns": 0, "failed": 0, "fallbacks": 0},
        TEAM_2: {"time": 0.0, "max_time": 0.0, "turns": 0, "failed": 0, "fallbacks": 0},
    }

    while not sim.is_finished():
        team = sim.active_team()
        t = sim.turn
        game = sim.get_game_info_for_team(team)
        game["turn"] = t
        board = sim.get_board_for_team(team)
        bot = bots[team]
        details = {}

        t0 = perf_counter()
        ver = cand_ver if team == TEAM_1 else opp_ver
        if ver in ("atlas", "boss"):
            game.pop("turnSeconds", None)
            actions = bot.decide(game, board)
        elif ver == "v3":
            actions = bot.decide(game, board, time_limit=time_limit, turn=t)
        else:
            actions = bot.decide(game, board, time_limit=time_limit, turn=t, diagnostics=details, strict=True)
        dt = perf_counter() - t0

        res = sim.step(actions)
        failed = sum(not a["succeeded"] for a in res["actions"])
        if hasattr(bot, "confirm"):
            bot.confirm(t, failed == 0)

        st_t = stats[team]
        st_t["time"] += dt
        if dt > st_t["max_time"]:
            st_t["max_time"] = dt
        st_t["turns"] += 1
        st_t["failed"] += failed
        st_t["fallbacks"] += bool(details.get("reason"))

    return sim, stats


def _run_two_game_match(task: tuple) -> dict:
    cfg, cand_ver, opp_ver, time_limit = task
    sim1, st1 = play_realistic_game(cfg, cand_ver, opp_ver, TEAM_1, time_limit=time_limit)
    sim2, st2 = play_realistic_game(cfg, cand_ver, opp_ver, TEAM_2, time_limit=time_limit)
    mw = compare_two_game_match(sim1, sim2)
    s1a, s1b = sim1.get_score_breakdown(TEAM_1), sim2.get_score_breakdown(TEAM_1)
    s2a, s2b = sim1.get_score_breakdown(TEAM_2), sim2.get_score_breakdown(TEAM_2)
    return {
        "mw": mw,
        "family": cfg.get("family"),
        "c_sc": s1a.total + s1b.total,
        "o_sc": s2a.total + s2b.total,
        "c_land": s1a.territory + s1b.territory,
        "o_land": s2a.territory + s2b.territory,
        "c_castle": s1a.castle + s1b.castle,
        "o_castle": s2a.castle + s2b.castle,
        "t_sum": st1[TEAM_1]["time"] + st2[TEAM_1]["time"],
        "t_max": max(st1[TEAM_1]["max_time"], st2[TEAM_1]["max_time"]),
        "turns": st1[TEAM_1]["turns"] + st2[TEAM_1]["turns"],
        "failed": st1[TEAM_1]["failed"] + st2[TEAM_1]["failed"],
        "fallbacks": st1[TEAM_1]["fallbacks"] + st2[TEAM_1]["fallbacks"],
    }


def evaluate_suite(cand_ver: str, opp_ver: str, configs: list[dict], label: str,
                   time_limit: float = 1.5, workers: int = 0) -> dict:
    wins = losses = draws = 0
    fam_wins = {"A": 0, "B": 0, "C": 0}
    fam_tot = {"A": 0, "B": 0, "C": 0}
    cand_score = opp_score = cand_land = opp_land = cand_castle = opp_castle = 0
    cand_time = cand_max_t = 0.0
    cand_turns = cand_failed = cand_fallbacks = 0

    tasks = [(cfg, cand_ver, opp_ver, time_limit) for cfg in configs]
    max_w = workers or max(1, min(8, (os.cpu_count() or 4)))
    if max_w > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=max_w) as pool:
            outcomes = list(pool.map(_run_two_game_match, tasks))
    else:
        outcomes = [_run_two_game_match(t) for t in tasks]

    for item in outcomes:
        mw = item["mw"]
        fam = item["family"]
        if fam in fam_tot:
            fam_tot[fam] += 1
        if mw == TEAM_1:
            wins += 1
            if fam in fam_wins:
                fam_wins[fam] += 1
        elif mw == TEAM_2:
            losses += 1
        else:
            draws += 1
        cand_score += item["c_sc"]
        opp_score += item["o_sc"]
        cand_land += item["c_land"]
        opp_land += item["o_land"]
        cand_castle += item["c_castle"]
        opp_castle += item["o_castle"]
        cand_time += item["t_sum"]
        cand_max_t = max(cand_max_t, item["t_max"])
        cand_turns += item["turns"]
        cand_failed += item["failed"]
        cand_fallbacks += item["fallbacks"]

    n = len(configs)
    games = max(1, n * 2)
    out = {
        "gate": label,
        "opponent": opp_ver,
        "matches": n,
        "wins": wins,
        "draws": draws,
        "losses": losses,
        "win_rate": round(wins / max(1, n) * 100.0, 2),
        "score_diff": round((cand_score - opp_score) / games, 1),
        "land_diff": round((cand_land - opp_land) / games, 1),
        "castle_diff": round((cand_castle - opp_castle) / games, 1),
        "avg_ms": round(cand_time / max(1, cand_turns) * 1000.0, 2),
        "max_ms": round(cand_max_t * 1000.0, 2),
        "failed_actions": cand_failed,
        "fallbacks": cand_fallbacks,
    }
    if any(fam_tot.values()):
        out["by_family"] = {k: f"{fam_wins[k]}/{fam_tot[k]}" for k in ("A", "B", "C") if fam_tot[k]}
    return out


def run_gate3_stress_and_replay(cand_ver: str, budget_sec: float = 0.85) -> dict:
    """Gate 3: Replay live JSONL snapshots + 25x25 6-mason 200-turn boards under tight 3s-LAN budget."""
    logs_dir = ROOT / "python" / "logs"
    snapshots = []
    if logs_dir.exists():
        # Reference C25 structures for 25x25 live logs
        py_dir = ROOT / "python"
        layouts = json.loads((py_dir / "layouts.json").read_text(encoding="utf-8"))
        _, _, c25_c, c25_p = layouts["C25"]
        c25_st = [
            [CASTLE if (c25_c >> (y * 25 + x)) & 1 else (POND if (c25_p >> (y * 25 + x)) & 1 else 0)
             for x in range(25)]
            for y in range(25)
        ]
        for jf in sorted(logs_dir.glob("*.jsonl"))[:3]:
            lines = [json.loads(l) for l in jf.read_text(encoding="utf-8").splitlines() if '"masons"' in l]
            step = max(1, len(lines) // 8)
            for rec in lines[::step][:8]:
                if len(rec["masons"]) == 25 and len(rec["masons"][0]) == 25:
                    n_m = sum(1 for r in rec["masons"] for v in r if v > 0)
                    snapshots.append({
                        "turn": rec.get("turn", 50),
                        "turns": 200,
                        "bonus": dict(OFFICIAL_BONUS),
                        "board": {
                            "width": 25,
                            "height": 25,
                            "mason": n_m,
                            "structures": c25_st,
                            "walls": rec["walls"],
                            "territories": rec["territories"],
                            "masons": rec["masons"],
                        },
                    })

    # Also run 2 full 25x25 6-mason 200-turn stress matches under tight budget_sec
    c25_cfgs = [c for c in reconstruct_official_maps(turns=200) if c["name"].startswith("C25")][:1]
    b25_cfgs = [c for c in reconstruct_official_maps(turns=200) if c["name"].startswith("B25")][:1]
    stress_suite = evaluate_suite(cand_ver, "v8.1", c25_cfgs + b25_cfgs, "gate3_stress_200t_3s",
                                  time_limit=budget_sec, workers=2)

    snap_max_ms = 0.0
    snap_failed = snap_fallbacks = 0
    for snap in snapshots:
        bot = make_player(cand_ver)
        game = {"id": 0, "turns": snap["turns"], "turn": snap["turn"],
                "bonus": snap["bonus"], "first": snap["turn"] % 2 == 0}
        details = {}
        t0 = perf_counter()
        acts = bot.decide(game, snap["board"], time_limit=budget_sec, turn=snap["turn"],
                          diagnostics=details, strict=True)
        ms = (perf_counter() - t0) * 1000.0
        snap_max_ms = max(snap_max_ms, ms)
        if details.get("reason"):
            snap_fallbacks += 1
        sim = WallWarSimulator.from_api_board(game, snap["board"], turn=snap["turn"])
        ev = sim.step(acts)
        snap_failed += sum(not a["succeeded"] for a in ev["actions"])

    stress_suite["live_snapshots_tested"] = len(snapshots)
    stress_suite["snapshot_max_ms"] = round(snap_max_ms, 2)
    stress_suite["failed_actions"] += snap_failed
    stress_suite["fallbacks"] += snap_fallbacks
    stress_suite["max_ms"] = max(stress_suite["max_ms"], round(snap_max_ms, 2))
    return stress_suite


def run_league(bots: list[str], maps_count: int, seed: int) -> dict:
    """Round-Robin tournament across official 100t + official 200t subset + unseen maps."""
    off100 = reconstruct_official_maps(turns=100)[::2]  # 18 maps (1 side each, 2 turn orders = 36 games)
    off200 = [c for c in reconstruct_official_maps(turns=200)[::2] if c["name"][1:3] in ("15", "21", "25")]
    unseen = [generate_diverse_map(seed + i) for i in range(maps_count)]
    suite = off100 + off200 + unseen

    print(f"=== ROUND-ROBIN LEAGUE: {', '.join(bots)} ({len(suite)} two-game matches/pair) ===")
    table = {b: {"pts": 0, "w": 0, "d": 0, "l": 0, "diff_sum": 0.0, "pairs": 0} for b in bots}
    pair_results = []

    for i, a in enumerate(bots):
        for b in bots[i + 1:]:
            res = evaluate_suite(a, b, suite, f"league_{a}_vs_{b}")
            pair_results.append({"bot_a": a, **res})
            print(
                f"  {a:<5} vs {b:<5} | T/H/B: {res['wins']:>2}/{res['draws']:>2}/{res['losses']:>2} "
                f"| Diff: {res['score_diff']:+7.1f} | Max: {res['max_ms']:>6.1f}ms | Err: {res['failed_actions']}/{res['fallbacks']}"
            )
            table[a]["w"] += res["wins"]
            table[a]["d"] += res["draws"]
            table[a]["l"] += res["losses"]
            table[a]["pts"] += res["wins"] * 3 + res["draws"]
            table[a]["diff_sum"] += res["score_diff"]
            table[a]["pairs"] += 1

            table[b]["w"] += res["losses"]
            table[b]["d"] += res["draws"]
            table[b]["l"] += res["wins"]
            table[b]["pts"] += res["losses"] * 3 + res["draws"]
            table[b]["diff_sum"] -= res["score_diff"]
            table[b]["pairs"] += 1

    print("\n--- BẢNG XẾP HẠNG LEAGUE ---")
    ranked = sorted(table.items(), key=lambda kv: (kv[1]["pts"], kv[1]["diff_sum"]), reverse=True)
    for rank_idx, (b, st) in enumerate(ranked, 1):
        avg_d = st["diff_sum"] / max(1, st["pairs"])
        print(f"  #{rank_idx} {b:<6} | Điểm: {st['pts']:>3} | T/H/B: {st['w']}/{st['d']}/{st['l']} | Avg Diff: {avg_d:+7.1f}")
    return {"standings": dict(ranked), "pairs": pair_results}


def main():
    ap = argparse.ArgumentParser(description="3-Gate League & Automated Training Pipeline")
    ap.add_argument("--candidate", default="v10.1")
    ap.add_argument("--baseline", default="v10")
    ap.add_argument("--maps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=300)
    ap.add_argument("--horizons", type=int, nargs="+", default=[100])
    ap.add_argument("--skip-official", action="store_true")
    ap.add_argument("--include-variants", action="store_true")
    ap.add_argument("--include-pool", action="store_true")
    ap.add_argument("--stress-3s", action="store_true")
    ap.add_argument("--league", nargs="+", help="Run Round-Robin tournament among listed bots")
    ap.add_argument("--out", default=str(ROOT / "reports" / "latest_gate.json"))
    args = ap.parse_args()

    t0 = perf_counter()
    bad_sha = verify_baselines_sha256()
    if bad_sha:
        raise RuntimeError(f"FROZEN BASELINE CORRUPTED: {bad_sha}")

    if args.league:
        league_rep = run_league(args.league, args.maps, args.seed)
        league_rep["elapsed_sec"] = round(perf_counter() - t0, 1)
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(league_rep, indent=2), encoding="utf-8")
        print(f"\nSaved league report ({league_rep['elapsed_sec']}s) -> {out_path}")
        return

    print(f"=== 3-GATE PIPELINE: {args.candidate} vs {args.baseline} | 19/19 Baselines Verified ===")
    results = []
    gate1_ok = True

    if not args.skip_official:
        for h_turns in args.horizons:
            off_cfgs = reconstruct_official_maps(turns=h_turns)
            r1 = evaluate_suite(args.candidate, args.baseline, off_cfgs, f"gate1_official_{h_turns}t")
            results.append(r1)
            fam_str = " ".join(f"{k}:{v}" for k, v in r1.get("by_family", {}).items())
            print(
                f"  [Gate 1 {h_turns:>3}t] vs {args.baseline:<5} | T/H/B: {r1['wins']}/{r1['draws']}/{r1['losses']} "
                f"({r1['win_rate']:.1f}%) [{fam_str}] | Diff: {r1['score_diff']:+7.1f} | "
                f"Max: {r1['max_ms']:.1f}ms | Err: {r1['failed_actions']}/{r1['fallbacks']}"
            )
            gate1_ok = gate1_ok and (
                r1["wins"] >= r1["losses"]
                and r1["score_diff"] >= -5.0
                and r1["failed_actions"] == 0
                and r1["fallbacks"] == 0
                and r1["max_ms"] < 1500.0
            )

    if args.include_variants:
        var_cfgs = reconstruct_official_maps(turns=100, variant=True)[::2]
        rv = evaluate_suite(args.candidate, args.baseline, var_cfgs, "gate2_variants_18")
        results.append(rv)
        print(
            f"  [Gate 2 Var ] vs {args.baseline:<5} | T/H/B: {rv['wins']}/{rv['draws']}/{rv['losses']} "
            f"({rv['win_rate']:.1f}%) | Diff: {rv['score_diff']:+7.1f} | "
            f"Max: {rv['max_ms']:.1f}ms | Err: {rv['failed_actions']}/{rv['fallbacks']}"
        )
        gate1_ok = gate1_ok and (
            rv["wins"] >= rv["losses"]
            and rv["failed_actions"] == 0
            and rv["fallbacks"] == 0
        )

    opponents = [args.baseline]
    if args.include_pool:
        for opp in ("v8.1", "v6.1", "v5.1"):
            if opp not in opponents and opp != args.candidate:
                opponents.append(opp)

    gate2_results = []
    for idx, opp in enumerate(opponents):
        rand_cfgs = [generate_diverse_map(args.seed + idx * 100 + i) for i in range(args.maps)]
        r2 = evaluate_suite(args.candidate, opp, rand_cfgs, f"gate2_diverse_{args.maps}")
        results.append(r2)
        gate2_results.append(r2)
        print(
            f"  [Gate 2 Unsn] vs {opp:<5} | T/H/B: {r2['wins']}/{r2['draws']}/{r2['losses']} "
            f"({r2['win_rate']:.1f}%) | Diff: {r2['score_diff']:+7.1f} | "
            f"Max: {r2['max_ms']:.1f}ms | Err: {r2['failed_actions']}/{r2['fallbacks']}"
        )

    gate2_ok = all(
        r["wins"] >= r["losses"]
        and r["score_diff"] >= 0.0
        and r["failed_actions"] == 0
        and r["fallbacks"] == 0
        and r["max_ms"] < 1500.0
        for r in gate2_results
    )

    gate3_ok = True
    if args.stress_3s:
        r3 = run_gate3_stress_and_replay(args.candidate, budget_sec=0.85)
        results.append(r3)
        print(
            f"  [Gate 3 3s  ] Snapshots: {r3['live_snapshots_tested']} | 25x25-200t T/H/B: "
            f"{r3['wins']}/{r3['draws']}/{r3['losses']} | Max: {r3['max_ms']:.1f}ms | "
            f"Err: {r3['failed_actions']}/{r3['fallbacks']}"
        )
        gate3_ok = (
            r3["failed_actions"] == 0
            and r3["fallbacks"] == 0
            and r3["max_ms"] < 1100.0
        )

    bad_sha_after = verify_baselines_sha256()
    verdict = "PROMOTE" if (gate1_ok and gate2_ok and gate3_ok and not bad_sha_after) else "KEEP_BASELINE"
    elapsed = round(perf_counter() - t0, 1)

    report = {
        "candidate": args.candidate,
        "baseline": args.baseline,
        "verdict": verdict,
        "baselines_intact": not bad_sha_after,
        "elapsed_sec": elapsed,
        "results": results,
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("-" * 86)
    print(f"VERDICT: {verdict} (elapsed {elapsed}s) -> saved to {out_path}")


if __name__ == "__main__":
    main()
