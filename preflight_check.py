"""Pre-Flight Competition Check for Bot WallWar (Online Qualifiers & Offline LAN Finals).

Usage:
    python preflight_check.py
    python preflight_check.py --server http://192.168.1.10:8080 --token YOUR_TOKEN
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "python"))

from api import Api
from main import parse_args
from simulator import WallWarSimulator
import train_pipeline as tp


def run_preflight(server: str | None, token: str | None, bot_ver: str | None) -> int:
    print("=== BOT WALLWAR PRE-FLIGHT COMPETITION CHECK ===")
    errors = []

    # 1. Python version & default CLI bot check
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    default_args = parse_args(["--token", "preflight_dummy_token"])
    target_bot = bot_ver or default_args.bot
    print(f"[1/6] Python {py_ver} | Default CLI bot: {default_args.bot} (testing: {target_bot})")
    if sys.version_info < (3, 10):
        errors.append(f"Python >= 3.10 required, found {py_ver}")

    # 2. Baseline SHA-256 check
    bad_sha = tp.verify_baselines_sha256()
    if bad_sha:
        print(f"[2/6] FAIL: Corrupted baseline files: {bad_sha}")
        errors.append("Baseline SHA-256 mismatch")
    else:
        print("[2/6] OK: 19/19 Baseline SHA-256 hashes verified")

    # 3. Logs directory writability
    logs_dir = ROOT / "python" / "logs"
    try:
        logs_dir.mkdir(parents=True, exist_ok=True)
        probe = logs_dir / ".preflight_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        print(f"[3/6] OK: Logs directory writable ({logs_dir})")
    except OSError as e:
        print(f"[3/6] FAIL: Cannot write logs directory: {e}")
        errors.append(f"Logs dir error: {e}")

    # 4. 25x25 6-mason Online (1.6s) & Offline 3s-Finals (0.90s) CPU latency benchmark
    c25 = [c for c in tp.reconstruct_official_maps(turns=200) if c["name"].startswith("C25")][0]
    for mode_name, budget in (("Online 5-15s", 1.60), ("Offline Finals 3s", 0.90)):
        sim = WallWarSimulator(
            c25["width"], c25["height"], c25["structures"], c25["masons"],
            turns=200, bonus=c25["bonus"], first_team=1,
        )
        bot = tp.make_player(target_bot, sim.get_board_for_team(1))
        times_ms = []
        for step_i in range(6):
            team = sim.active_team()
            t = sim.turn
            game = sim.get_game_info_for_team(team)
            game["turn"] = t
            board = sim.get_board_for_team(team)
            if team == 1:
                info = {}
                t0 = perf_counter()
                acts = bot.decide(game, board, time_limit=budget, turn=t, diagnostics=info, strict=True)
                dt_ms = (perf_counter() - t0) * 1000.0
                times_ms.append(dt_ms)
                if info.get("reason"):
                    errors.append(f"{mode_name} fallback triggered: {info['reason']}")
                ev = sim.step(acts)
                if not all(a["succeeded"] for a in ev["actions"]):
                    errors.append(f"{mode_name} illegal/failed action on turn {t}")
                if hasattr(bot, "confirm"):
                    bot.confirm(t, True)
            else:
                sim.step(None)
        max_ms = max(times_ms)
        avg_ms = sum(times_ms) / len(times_ms)
        print(f"[4/6] OK ({mode_name}): avg {avg_ms:.1f}ms | max {max_ms:.1f}ms (budget {budget*1000:.0f}ms)")
        if max_ms > budget * 1000.0 + 150.0:
            errors.append(f"{mode_name} exceeded budget: {max_ms:.1f}ms")

    # 5. Token presence check
    eff_token = token or os.getenv("WALLWAR_TOKEN")
    if eff_token:
        masked = eff_token[:4] + "..." + eff_token[-4:] if len(eff_token) > 8 else "***"
        print(f"[5/6] OK: Token detected ({masked})")
    else:
        print("[5/6] WARN: WALLWAR_TOKEN env var not set in this shell (remember to set before match!)")

    # 6. Live API connectivity check (only if token is provided)
    eff_server = server or default_args.server
    if eff_token:
        api = Api(eff_server, eff_token)
        code, data = api.req("GET", "/matches", retries=2, timeout=4.0)
        if code == 200 and isinstance(data, dict):
            n_m = len(data.get("matches", []))
            print(f"[6/6] OK: Connected to {eff_server} (HTTP 200, {n_m} matches visible)")
        else:
            print(f"[6/6] WARN: Server {eff_server} returned {code}: {data}")
    else:
        print(f"[6/6] SKIP: Live ping to {eff_server} skipped (no token supplied)")

    print("-" * 64)
    if errors:
        print("PRE-FLIGHT RESULT: FAILED")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("PRE-FLIGHT RESULT: READY FOR COMPETITION (ONLINE & OFFLINE 3s)")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--server", default=None)
    ap.add_argument("--token", default=None)
    ap.add_argument("--bot", default=None)
    a = ap.parse_args()
    raise SystemExit(run_preflight(a.server, a.token, a.bot))
