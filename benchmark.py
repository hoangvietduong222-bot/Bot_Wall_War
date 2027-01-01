"""Benchmark tự đấu giữa 2 phiên bản Bot trên 20 bản đồ ngẫu nhiên (11x11 -> 25x25).

Mỗi bản đồ thi đấu đủ 2 ván (đổi bên đi trước/đi sau theo đúng luật đề bài) để loại bỏ
lợi thế đi trước. Thống kê:
- Tỷ lệ thắng theo trận (2 ván) và theo ván lẻ
- Điểm trung bình (Tổng, Tường, Lãnh thổ, Lâu đài)
- Thời gian chạy trung bình & tối đa mỗi lượt (ms)
- Số hành động lỗi / không hợp lệ
"""

from __future__ import annotations

import random
import sys
import time
from typing import Callable, Dict, List

# Đảm bảo import được cả simulator ở thư mục gốc và model/rules trong python/
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "python"))

from simulator import (
    CASTLE,
    POND,
    TEAM_1,
    TEAM_2,
    WallWarSimulator,
    compare_two_game_match,
)
import bot_v2
import strategy as bot_v3


BONUS_PROFILES = [
    {"wall": 10, "territory": 30, "castle": 100},  # Cân bằng chuẩn
    {"wall": 5, "territory": 20, "castle": 100},   # Thiên về Lâu đài
    {"wall": 10, "territory": 80, "castle": 50},   # Thiên về Lãnh thổ
    {"wall": 50, "territory": 20, "castle": 60},   # Thiên về Tường
    {"wall": 15, "territory": 40, "castle": 100},  # Hỗn hợp
]


def generate_random_map(seed: int) -> Dict:
    """Tạo 1 bản đồ ngẫu nhiên hợp lệ theo luật (11..25 x 11..25, 2..6 thợ, 60..120 lượt)."""
    rng = random.Random(seed)
    w = rng.randint(11, 25)
    h = rng.randint(11, 25)
    n_masons = rng.randint(2, 6)
    turns = rng.randrange(60, 121, 10)
    bonus = dict(BONUS_PROFILES[seed % len(BONUS_PROFILES)])

    st = [[0] * w for _ in range(h)]
    area = w * h
    n_castles = max(4, min(16, area // 45))
    n_ponds = max(4, min(25, area // 30))

    # Đặt Lâu đài (chủ yếu bên trong sân để bao được)
    for _ in range(n_castles):
        cx = rng.randint(1, w - 2)
        cy = rng.randint(1, h - 2)
        st[cy][cx] = CASTLE

    # Đặt Ao
    for _ in range(n_ponds):
        px = rng.randint(0, w - 1)
        py = rng.randint(0, h - 1)
        if st[py][px] == 0:
            st[py][px] = POND

    # Đặt thợ 2 đội
    masons = [[0] * w for _ in range(h)]
    placed = set()
    for sign in (1, -1):
        for k in range(1, n_masons + 1):
            while True:
                mx = rng.randint(1, w - 2)
                my = rng.randint(1, h - 2)
                if st[my][mx] != POND and (mx, my) not in placed:
                    masons[my][mx] = k * sign
                    placed.add((mx, my))
                    break

    return {
        "width": w,
        "height": h,
        "structures": st,
        "masons": masons,
        "turns": turns,
        "bonus": bonus,
        "n_masons": n_masons,
    }


def play_single_game(
    map_cfg: Dict,
    bot_a: Callable,
    bot_b: Callable,
    first_team: int,
):
    """Chạy 1 ván giữa bot_a (Team 1) và bot_b (Team 2), trả về sim và thống kê timing/lỗi."""
    sim = WallWarSimulator(
        width=map_cfg["width"],
        height=map_cfg["height"],
        structures=map_cfg["structures"],
        masons=map_cfg["masons"],
        turns=map_cfg["turns"],
        bonus=map_cfg["bonus"],
        first_team=first_team,
    )
    info1 = sim.get_game_info_for_team(TEAM_1)
    info2 = sim.get_game_info_for_team(TEAM_2)

    stats = {
        TEAM_1: {"time": 0.0, "max_time": 0.0, "turns": 0, "failed": 0},
        TEAM_2: {"time": 0.0, "max_time": 0.0, "turns": 0, "failed": 0},
    }

    while not sim.is_finished():
        team = sim.active_team()
        board = sim.get_board_for_team(team)
        info = info1 if team == TEAM_1 else info2
        fn = bot_a if team == TEAM_1 else bot_b

        t0 = time.perf_counter()
        acts = fn(info, board)
        dt = time.perf_counter() - t0

        st_t = stats[team]
        st_t["time"] += dt
        if dt > st_t["max_time"]:
            st_t["max_time"] = dt
        st_t["turns"] += 1

        res = sim.step(acts)
        for a in res["actions"]:
            if not a["succeeded"]:
                st_t["failed"] += 1

    return sim, stats


def run_benchmark(num_maps: int = 20, seed_start: int = 100):
    print(f"=== BENCHMARK: Bot v3 (Team 1) vs Bot v2 (Team 2) trên {num_maps} bản đồ (mỗi bản đồ 2 ván) ===")
    print(f"{'Map':>3} | {'Size':>5} | {'M':>1} | {'Turns':>5} | {'Bonus (W,T,C)':>13} | {'v3 Avg':>7} | {'v2 Avg':>7} | {'Match':>6}")
    print("-" * 74)

    match_wins_v3 = match_wins_v2 = match_draws = 0
    game_wins_v3 = game_wins_v2 = game_draws = 0
    total_score_v3 = total_score_v2 = 0
    total_castle_v3 = total_castle_v2 = 0

    time_v3 = time_v2 = 0.0
    max_t_v3 = max_t_v2 = 0.0
    turns_v3 = turns_v2 = 0
    failed_v3 = failed_v2 = 0

    for idx in range(num_maps):
        cfg = generate_random_map(seed_start + idx)
        sim1, st1 = play_single_game(cfg, bot_v3.decide, bot_v2.decide, first_team=TEAM_1)
        sim2, st2 = play_single_game(cfg, bot_v3.decide, bot_v2.decide, first_team=TEAM_2)

        for sim in (sim1, sim2):
            w = sim.get_winner()
            if w == TEAM_1:
                game_wins_v3 += 1
            elif w == TEAM_2:
                game_wins_v2 += 1
            else:
                game_draws += 1

        mw = compare_two_game_match(sim1, sim2)
        if mw == TEAM_1:
            match_wins_v3 += 1
            m_str = "v3 WIN"
        elif mw == TEAM_2:
            match_wins_v2 += 1
            m_str = "v2 WIN"
        else:
            match_draws += 1
            m_str = "DRAW"

        s3_a, s3_b = sim1.get_score_breakdown(TEAM_1), sim2.get_score_breakdown(TEAM_1)
        s2_a, s2_b = sim1.get_score_breakdown(TEAM_2), sim2.get_score_breakdown(TEAM_2)

        avg3 = (s3_a.total + s3_b.total) / 2
        avg2 = (s2_a.total + s2_b.total) / 2
        total_score_v3 += s3_a.total + s3_b.total
        total_score_v2 += s2_a.total + s2_b.total
        total_castle_v3 += s3_a.castle + s3_b.castle
        total_castle_v2 += s2_a.castle + s2_b.castle

        for st in (st1, st2):
            time_v3 += st[TEAM_1]["time"]
            max_t_v3 = max(max_t_v3, st[TEAM_1]["max_time"])
            turns_v3 += st[TEAM_1]["turns"]
            failed_v3 += st[TEAM_1]["failed"]

            time_v2 += st[TEAM_2]["time"]
            max_t_v2 = max(max_t_v2, st[TEAM_2]["max_time"])
            turns_v2 += st[TEAM_2]["turns"]
            failed_v2 += st[TEAM_2]["failed"]

        b = cfg["bonus"]
        b_str = f"({b['wall']},{b['territory']},{b['castle']})"
        print(
            f"{idx+1:>3} | {cfg['width']:>2}x{cfg['height']:<2} | {cfg['n_masons']:>1} | "
            f"{cfg['turns']:>5} | {b_str:>13} | {avg3:>7.1f} | {avg2:>7.1f} | {m_str:>6}"
        )

    total_games = num_maps * 2
    print("-" * 74)
    print(f"TỔNG KẾT ({num_maps} bản đồ = {total_games} ván):")
    print(
        f"  Tỷ lệ thắng theo TRẬN (2 ván): Bot v3 = {match_wins_v3}/{num_maps} ({match_wins_v3/num_maps*100:.1f}%)"
        f" | Bot v2 = {match_wins_v2}/{num_maps} ({match_wins_v2/num_maps*100:.1f}%) | Hòa = {match_draws}"
    )
    print(
        f"  Tỷ lệ thắng theo VÁN LẺ      : Bot v3 = {game_wins_v3}/{total_games} ({game_wins_v3/total_games*100:.1f}%)"
        f" | Bot v2 = {game_wins_v2}/{total_games} ({game_wins_v2/total_games*100:.1f}%) | Hòa = {game_draws}"
    )
    print(
        f"  Điểm trung bình / ván        : Bot v3 = {total_score_v3/total_games:.1f} (Lâu đài: {total_castle_v3/total_games:.1f})"
        f" | Bot v2 = {total_score_v2/total_games:.1f} (Lâu đài: {total_castle_v2/total_games:.1f})"
    )
    print(
        f"  Thời gian trung bình / lượt  : Bot v3 = {time_v3/turns_v3*1000:.2f}ms (max {max_t_v3*1000:.2f}ms)"
        f" | Bot v2 = {time_v2/turns_v2*1000:.2f}ms (max {max_t_v2*1000:.2f}ms)"
    )
    print(
        f"  Số hành động lỗi / va chạm   : Bot v3 = {failed_v3} | Bot v2 = {failed_v2}"
    )


if __name__ == "__main__":
    run_benchmark(20)
