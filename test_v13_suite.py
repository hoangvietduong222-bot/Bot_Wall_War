"""Unit tests for Phases A-E (V10.1, V11, V12, V13, Macro-Enclosure, Frontier v2, Opponent v2, Endgame v2)."""
from pathlib import Path
import sys
from time import perf_counter
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "python"))

import bot_v101
import bot_v11
import bot_v12
import bot_v13
import endgame_v2
from frontier import read
from frontier_v2 import field_v2
from macro_enclosure import inject_macro_targets, precompute_macro_regions
from model import BUILD, CASTLE, POND
from opponent_v2 import MODELS_V2, MemoryV2, inject_enemy_sabotage
from simulator import WallWarSimulator
from targets import Pool


def _make_test_sim(w=11, h=11, turns=100):
    st = [[0] * w for _ in range(h)]
    # Adjacent castle pair at center + deep-water pond pocket
    st[5][5] = CASTLE
    st[5][6] = CASTLE
    st[2][2] = POND
    st[1][2] = POND
    st[3][2] = POND
    st[2][1] = POND
    st[2][3] = POND
    masons = [[0] * w for _ in range(h)]
    masons[4][5] = 1
    masons[6][6] = 2
    masons[1][9] = -1
    masons[9][9] = -2
    return WallWarSimulator(w, h, st, masons, turns=turns)


class PhaseAtoETests(unittest.TestCase):
    def test_horizon_scaling_windows(self):
        self.assertEqual(bot_v101.horizon_windows_b(100), (6, 40, 64))
        self.assertEqual(bot_v101.horizon_windows_b(200), (6, 80, 128))
        t60 = bot_v101.horizon_windows_b(60)
        self.assertEqual(t60[0], 6)
        self.assertLess(t60[2], 45)

    def test_macro_enclosure_adjacent_castles_and_deep_pond(self):
        sim = _make_test_sim()
        board = sim.get_board_for_team(1)
        flat_st = tuple(v for row in board["structures"] for v in row)
        regions = precompute_macro_regions(11, 11, flat_st)
        # Adjacent castles (5,5) and (6,5) must appear merged in at least one region
        c1, c2 = 5 + 5 * 11, 6 + 5 * 11
        merged = [r for r in regions if c1 in r[0] and c2 in r[0]]
        self.assertTrue(merged)
        # Deep-water center (2,2) surrounded by 4 ponds must never be on a build rim!
        deep = 2 + 2 * 11
        for _area, rim, _cc, _am, _rm in regions:
            self.assertNotIn(deep, rim)

    def test_dynamic_bridge_injection(self):
        sim = _make_test_sim()
        # Build 7 of 8 walls around a 2x2 bay at (4..5, 7..8), leaving 1 bridge gap
        for x, y in ((4, 6), (5, 6), (3, 7), (3, 8), (6, 7), (6, 8), (4, 9)):
            sim.walls[y][x] = 1
        board = sim.get_board_for_team(1)
        pool = Pool(board, sim.bonus, 20)
        gap_q = 5 + 9 * 11
        old_val = pool.value[gap_q]
        boosted = inject_macro_targets(pool, board, sim.bonus)
        self.assertGreater(boosted, 0)
        self.assertGreater(pool.value[gap_q], old_val + 2 * sim.bonus["territory"])

    def test_frontier_v2_adjacent_castles_and_combo(self):
        sim = _make_test_sim()
        board = sim.get_board_for_team(1)
        f2 = field_v2(board, sim.bonus)
        # Adjacent castle rim tile (4, 5) -> index 4 + 55 = 59 must have cluster entries!
        self.assertTrue(f2.clusters[4 + 5 * 11])
        s = read(board)
        orders = f2.orders(s, "rim", 20)
        self.assertEqual(len(orders), 2)

    def test_opponent_v2_and_sabotage(self):
        sim = _make_test_sim()
        # Enemy is 1 wall away from closing Castle at (5,5)-(6,5): 5 of 6 rim tiles are enemy walls
        for x, y in ((4, 5), (7, 5), (5, 4), (6, 4), (5, 6)):
            sim.walls[y][x] = 2
        board = sim.get_board_for_team(1)
        pool = Pool(board, sim.bonus, 20)
        gap_q = 6 + 6 * 11  # (6,6) has mason 2, test empty gap by moving mason 2
        sim.masons[6][6] = 0
        sim.masons[7][6] = 2
        board = sim.get_board_for_team(1)
        pool = Pool(board, sim.bonus, 20)
        sab = inject_enemy_sabotage(pool, board, sim.bonus)
        self.assertGreater(sab, 0)
        self.assertEqual(pool.kind[gap_q], "block")

        mem = MemoryV2()
        self.assertEqual(len(mem.errors), len(MODELS_V2))
        fc = mem.forecast(board, sim.bonus)
        self.assertIsNotNone(fc)

    def test_endgame_v2_and_all_new_players_legal(self):
        for ver_cls in (bot_v101.Player, bot_v11.Player, bot_v12.Player, bot_v13.Player):
            sim = _make_test_sim(turns=10)
            sim.turn = 6  # remaining = 4 -> exercises endgame!
            p = ver_cls()
            game = sim.get_game_info_for_team(1)
            game["turn"] = 6
            board = sim.get_board_for_team(1)
            info = {}
            acts = p.decide(game, board, time_limit=0.8, turn=6, diagnostics=info, strict=True)
            self.assertIsNone(info.get("reason"))
            ev = sim.step(acts)
            self.assertTrue(all(a["succeeded"] for a in ev["actions"]))

        # Also test Endgame v2 directly at 2 plies left
        sim2 = _make_test_sim(turns=10)
        sim2.turn = 8
        g2 = sim2.get_game_info_for_team(1)
        g2["turn"] = 8
        b2 = sim2.get_board_for_team(1)
        base = [{"type": 0, "dir": 0}, {"type": 0, "dir": 0}]
        improved = endgame_v2.improve_v2(g2, b2, 8, base, perf_counter() + 0.5, {})
        self.assertNotEqual(improved, base)


if __name__ == "__main__":
    unittest.main()
