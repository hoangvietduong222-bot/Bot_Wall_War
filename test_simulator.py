"""Unit tests for Bot WallWar offline simulator (simulator.py).

Covers:
- Action execution order: STAY -> DESTROY -> BUILD -> MOVE
- Move collisions, previous-turn mason occupancy, ponds, opponent walls
- Build/Destroy validity (cardinal only, pond allowed, castle forbidden)
- 8-directional wall enclosure (cardinal & diagonal) & board-edge exclusion
- Nested enclosures (Vùng bao lồng nhau - Hình 5, 6, 7)
- Breaking wall to open region (Phá tường mở vùng - Hình 8, 9)
- Building/destroying walls on open vs closed territory
- Scoring, castle dual-scoring, tie-breaking, and 2-game match comparison
- Perspective-normalized board API & full offline match execution
"""

import unittest

from simulator import (
    BUILD,
    CASTLE,
    DESTROY,
    MOVE,
    PLAIN,
    POND,
    STAY,
    TEAM_1,
    TEAM_2,
    WallWarSimulator,
    compare_two_game_match,
    run_match,
)


def make_empty_grid(w: int, h: int, fill: int = 0):
    return [[fill] * w for _ in range(h)]


class TestActionOrderAndMovement(unittest.TestCase):
    def test_destroy_then_build_same_cell(self):
        """Mason 1 destroys opponent wall at (2, 1); Mason 2 builds own wall at (2, 1)."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1  # East is (2, 1) -> dir 4
        masons[1][3] = 2  # West is (2, 1) -> dir 8
        walls = make_empty_grid(5, 5)
        walls[1][2] = TEAM_2

        sim = WallWarSimulator(5, 5, st, masons, walls=walls)
        res = sim.step([
            {"type": DESTROY, "dir": 4},
            {"type": BUILD, "dir": 8},
        ])
        self.assertEqual(sim.walls[1][2], TEAM_1)
        self.assertTrue(res["actions"][0]["succeeded"])
        self.assertTrue(res["actions"][1]["succeeded"])

    def test_destroy_then_move_into_same_cell(self):
        """Mason 1 destroys opponent wall at (2, 1); Mason 2 moves into (2, 1)."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1  # East -> (2, 1) dir 4
        masons[1][3] = 2  # West -> (2, 1) dir 8
        walls = make_empty_grid(5, 5)
        walls[1][2] = TEAM_2

        sim = WallWarSimulator(5, 5, st, masons, walls=walls)
        sim.step([
            {"type": DESTROY, "dir": 4},
            {"type": MOVE, "dir": 8},
        ])
        self.assertEqual(sim.walls[1][2], 0)
        self.assertEqual(sim.masons[1][2], 2)
        self.assertEqual(sim.masons[1][3], 0)

    def test_build_before_move_cannot_build_on_vacating_mason(self):
        """Mason 2 moves away from (2, 1), but Mason 1 tries to BUILD on (2, 1).
        Because BUILD runs BEFORE MOVE, (2, 1) still has Mason 2 -> BUILD fails.
        """
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1  # tries to BUILD East (2, 1)
        masons[1][2] = 2  # moves East to (3, 1)

        sim = WallWarSimulator(5, 5, st, masons)
        res = sim.step([
            {"type": BUILD, "dir": 4},
            {"type": MOVE, "dir": 4},
        ])
        self.assertFalse(res["actions"][0]["succeeded"])
        self.assertTrue(res["actions"][1]["succeeded"])
        self.assertEqual(sim.walls[1][2], 0)
        self.assertEqual(sim.masons[1][3], 2)

    def test_move_cannot_enter_prev_turn_mason_cell(self):
        """Mason 1 cannot move into (2, 1) even though Mason 2 is moving out of (2, 1)."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1
        masons[1][2] = 2

        sim = WallWarSimulator(5, 5, st, masons)
        res = sim.step([
            {"type": MOVE, "dir": 4},  # into (2, 1) - occupied last turn
            {"type": MOVE, "dir": 4},  # into (3, 1) - empty
        ])
        self.assertFalse(res["actions"][0]["succeeded"])
        self.assertTrue(res["actions"][1]["succeeded"])
        self.assertEqual(sim.masons[1][1], 1)
        self.assertEqual(sim.masons[1][3], 2)

    def test_move_collision_neither_moves(self):
        """Two masons targeting the same empty cell -> neither moves."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1  # East -> (2, 1)
        masons[1][3] = 2  # West -> (2, 1)

        sim = WallWarSimulator(5, 5, st, masons)
        res = sim.step([
            {"type": MOVE, "dir": 4},
            {"type": MOVE, "dir": 8},
        ])
        self.assertFalse(res["actions"][0]["succeeded"])
        self.assertFalse(res["actions"][1]["succeeded"])
        self.assertEqual(sim.masons[1][1], 1)
        self.assertEqual(sim.masons[1][3], 2)
        self.assertEqual(sim.masons[1][2], 0)

    def test_build_on_pond_allowed_castle_forbidden(self):
        """Building on Pond is allowed; building on Castle is forbidden."""
        st = make_empty_grid(5, 5)
        st[1][2] = POND
        st[2][1] = CASTLE
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1

        sim = WallWarSimulator(5, 5, st, masons, turns=4)
        # Turn 1 (T1): build on Pond (East, dir 4) -> succeeds
        res1 = sim.step([{"type": BUILD, "dir": 4}])
        self.assertTrue(res1["actions"][0]["succeeded"])
        self.assertEqual(sim.walls[1][2], TEAM_1)

        # Turn 2 (T2): stay
        sim.step([])

        # Turn 3 (T1): build on Castle (South, dir 6) -> fails
        res3 = sim.step([{"type": BUILD, "dir": 6}])
        self.assertFalse(res3["actions"][0]["succeeded"])
        self.assertEqual(sim.walls[2][1], 0)


class TestEnclosuresAndTerritories(unittest.TestCase):
    def test_diagonal_8dir_enclosure(self):
        """Hình 2: Walls connected only diagonally enclose the interior diamond."""
        # 5x5 board, diamond walls at (2,1), (1,2), (3,2), (2,3) -> encloses (2,2)
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        walls = make_empty_grid(5, 5)
        for x, y in [(2, 1), (1, 2), (3, 2), (2, 3)]:
            walls[y][x] = TEAM_1

        sim = WallWarSimulator(5, 5, st, masons, walls=walls)
        sim.update_territories()

        self.assertEqual(sim.territories[2][2], 1)
        # Walls themselves are NOT territory
        for x, y in [(2, 1), (1, 2), (3, 2), (2, 3)]:
            self.assertEqual(sim.territories[y][x], 0)
        # Outside cells are NOT territory
        self.assertEqual(sim.territories[0][0], 0)
        self.assertEqual(sim.territories[1][1], 0)

    def test_border_touching_not_enclosed(self):
        """A region touching the board edge is NOT enclosed."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        walls = make_empty_grid(5, 5)
        # U-shape open to top border y=0: walls at (1,0), (1,1), (2,1), (3,1), (3,0)
        for x, y in [(1, 0), (1, 1), (2, 1), (3, 1), (3, 0)]:
            walls[y][x] = TEAM_1

        sim = WallWarSimulator(5, 5, st, masons, walls=walls)
        sim.update_territories()
        self.assertEqual(sim.territories[0][2], 0)

    def test_enclosure_includes_castle_pond_and_opponent_wall(self):
        """Hình 3 & 4: Castle, Pond, and opponent wall inside enclosure all become territory."""
        st = make_empty_grid(5, 5)
        st[2][2] = CASTLE
        st[2][1] = POND
        masons = make_empty_grid(5, 5)
        walls = make_empty_grid(5, 5)
        # 5x5 outer border is all Team 1 walls -> encloses 3x3 interior (1..3, 1..3)
        for i in range(5):
            walls[0][i] = TEAM_1
            walls[4][i] = TEAM_1
            walls[i][0] = TEAM_1
            walls[i][4] = TEAM_1
        walls[2][3] = TEAM_2  # opponent wall inside

        sim = WallWarSimulator(5, 5, st, masons, walls=walls)
        sim.update_territories()

        self.assertEqual(sim.territories[2][2], 1)  # Castle
        self.assertEqual(sim.territories[2][1], 1)  # Pond
        self.assertEqual(sim.territories[2][3], 1)  # Opponent wall

    def test_nested_enclosures_and_breaking_outer_wall(self):
        """Hình 5, 6, 7, 8, 9:
        1. Nested enclosures: Red loop inside Blue loop -> Red's interior is BOTH (bitmask 3).
           Castle inside Red's loop awards castle points to BOTH teams.
        2. Breaking Blue's outer wall -> Blue's remaining interior becomes open territory,
           EXCEPT Red's walls and Red's closed territory (which are removed from Blue).
        """
        # 9x9 board:
        # Blue (Team 1) outer loop on ring 1..7 (encloses 2..6 x 2..6)
        # Red (Team 2) inner loop on ring 3..5 (encloses (4, 4))
        # Castle at (4, 4)
        st = make_empty_grid(9, 9)
        st[4][4] = CASTLE
        masons = make_empty_grid(9, 9)
        masons[0][4] = 1  # Team 1 mason above Blue's top wall (4, 1) -> South is (4, 1)
        walls = make_empty_grid(9, 9)

        # Blue outer loop: x in 1..7, y in 1..7 border
        for i in range(1, 8):
            walls[1][i] = TEAM_1
            walls[7][i] = TEAM_1
            walls[i][1] = TEAM_1
            walls[i][7] = TEAM_1

        # Red inner loop: x in 3..5, y in 3..5 border
        for i in range(3, 6):
            walls[3][i] = TEAM_2
            walls[5][i] = TEAM_2
            walls[i][3] = TEAM_2
            walls[i][5] = TEAM_2

        sim = WallWarSimulator(
            9, 9, st, masons, turns=10,
            bonus={"wall": 10, "territory": 30, "castle": 100},
            walls=walls,
        )
        sim.update_territories()

        # Verify Hình 5, 6, 7:
        # (4, 4) is inside both Blue and Red -> territory == 3
        self.assertEqual(sim.territories[4][4], 3)
        # Red wall at (3, 3) is inside Blue's closed region -> Blue's territory (1), NOT Red's
        self.assertEqual(sim.territories[3][3], 1)
        # Cell between loops e.g. (2, 2) -> Blue's territory (1)
        self.assertEqual(sim.territories[2][2], 1)
        # Both teams get Castle score!
        self.assertEqual(sim.get_score_breakdown(TEAM_1).castle, 100)
        self.assertEqual(sim.get_score_breakdown(TEAM_2).castle, 100)

        # Now Team 1 destroys its own wall at (4, 1) -> opens Blue's outer loop (Hình 8 & 9)!
        sim.step([{"type": DESTROY, "dir": 6}])  # (4,0) -> South -> (4,1)

        # Destroyed wall cell (4, 1) becomes Neutral (0)
        self.assertEqual(sim.walls[1][4], 0)
        self.assertEqual(sim.territories[1][4], 0)

        # Cell between loops (2, 2) remains Blue's OPEN territory (1)
        self.assertEqual(sim.territories[2][2], 1)

        # Red's wall at (3, 3) is NO LONGER Blue's territory -> 0
        self.assertEqual(sim.territories[3][3], 0)

        # Red's closed territory at (4, 4) is NO LONGER Blue's territory -> 2 (Red only)
        self.assertEqual(sim.territories[4][4], 2)
        self.assertEqual(sim.get_score_breakdown(TEAM_1).castle, 0)
        self.assertEqual(sim.get_score_breakdown(TEAM_2).castle, 100)

    def test_build_and_destroy_wall_on_open_territory_loses_territory(self):
        """Building a wall on own open territory removes it; destroying it does NOT restore it."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[2][1] = 1  # East is (2, 2)
        territories = make_empty_grid(5, 5)
        territories[2][2] = 1  # existing open territory for Team 1

        sim = WallWarSimulator(5, 5, st, masons, turns=6, territories=territories)

        # Turn 1 (T1): build wall on (2, 2)
        sim.step([{"type": BUILD, "dir": 4}])
        self.assertEqual(sim.walls[2][2], TEAM_1)
        self.assertEqual(sim.territories[2][2], 0)

        # Turn 2 (T2): no masons -> stay
        sim.step([])

        # Turn 3 (T1): destroy wall on (2, 2)
        sim.step([{"type": DESTROY, "dir": 4}])
        self.assertEqual(sim.walls[2][2], 0)
        self.assertEqual(sim.territories[2][2], 0)  # does NOT revert to 1!


class TestScoringAndPerspective(unittest.TestCase):
    def test_tie_breaking_and_two_game_match(self):
        """Tie-break order: total -> castle -> territory -> 0."""
        st = make_empty_grid(3, 3)
        st[1][1] = CASTLE
        masons = make_empty_grid(3, 3)

        # Game 1: T1 has 1 territory + 1 castle = 30 + 100 = 130
        #         T2 has 13 walls = 130 (same total, fewer castle points)
        w1 = make_empty_grid(3, 3)
        t1 = make_empty_grid(3, 3)
        t1[1][1] = 1  # T1 gets 30 + 100 = 130
        # Give T2 130 via bonus: wall=130, territory=30, castle=100, 1 wall for T2
        w1[0][0] = TEAM_2
        sim1 = WallWarSimulator(
            3, 3, st, masons,
            bonus={"wall": 130, "territory": 30, "castle": 100},
            walls=w1, territories=t1,
        )
        self.assertEqual(sim1.get_scores(), (130, 130))
        self.assertEqual(sim1.get_winner(), TEAM_1)  # T1 wins on castle score

        sim2 = sim1.clone()
        self.assertEqual(compare_two_game_match(sim1, sim2), TEAM_1)

    def test_perspective_board_for_team2_and_run_match(self):
        """get_board_for_team(2) flips masons, walls, territories; run_match completes cleanly."""
        st = make_empty_grid(5, 5)
        masons = make_empty_grid(5, 5)
        masons[1][1] = 1
        masons[3][3] = -1
        walls = make_empty_grid(5, 5)
        walls[0][0] = TEAM_1
        walls[4][4] = TEAM_2
        territories = make_empty_grid(5, 5)
        territories[0][1] = 1
        territories[4][3] = 2
        territories[2][2] = 3

        sim = WallWarSimulator(5, 5, st, masons, turns=4, walls=walls, territories=territories)
        b2 = sim.get_board_for_team(TEAM_2)
        self.assertEqual(b2["masons"][3][3], 1)
        self.assertEqual(b2["masons"][1][1], -1)
        self.assertEqual(b2["walls"][4][4], 1)
        self.assertEqual(b2["walls"][0][0], 2)
        self.assertEqual(b2["territories"][4][3], 1)
        self.assertEqual(b2["territories"][0][1], 2)
        self.assertEqual(b2["territories"][2][2], 3)

        # Run a 4-turn match with simple stay bots
        def stay_bot(game, board):
            return [{"type": STAY, "dir": 0} for _ in range(board["mason"])]

        run_match(sim, stay_bot, stay_bot)
        self.assertTrue(sim.is_finished())
        self.assertEqual(sim.turn, 4)


if __name__ == "__main__":
    unittest.main()
