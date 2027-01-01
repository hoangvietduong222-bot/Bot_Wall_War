"""Offline correctness checks. The uploaded ATLAS package is not needed."""
from copy import deepcopy
from time import perf_counter
import unittest
from unittest.mock import Mock, patch

import benchmark
from benchmark_maps import AllyBuildSimulator
from bot_v61 import Player as V61
from bot_v7 import Player as V7, rollout
from frontier import STYLES, field, read
from model import BUILD, DESTROY, DIRS
import opening_book
from simulator import WallWarSimulator


def match(seed=101, first=1):
    data = benchmark.generate_random_map(seed)
    data.pop("n_masons")
    return WallWarSimulator(**data, first_team=first)


def choose(player, sim, details=None, limit=1.5):
    return player.decide(sim.get_game_info_for_team(1), sim.get_board_for_team(1),
                         time_limit=limit, turn=sim.turn, strict=True, diagnostics=details)


class RolloutTests(unittest.TestCase):
    def test_trajectory_matches_simulator(self):
        for seed in range(100, 110):
            sim = match(seed, 1 + seed%2)
            view = sim.get_board_for_team(sim.active_team())
            f, s = field(view, sim.bonus), read(view)
            for turn in range(sim.turns):
                style = list(STYLES)[(turn//10 + turn%2) % len(STYLES)]
                orders = f.orders(s, style, (sim.turns-turn+1)//2)
                event = sim.step([dict(type=k, dir=d) for k, _, d in orders])
                self.assertTrue(all(a["succeeded"] for a in event["actions"]))
                s = f.apply(s, orders)
                team = 3-event["team"]
                self.assertEqual(s, read(sim.get_board_for_team(team)))
                self.assertEqual(f.score(s), sim.get_score_breakdown(team).total
                                 - sim.get_score_breakdown(3-team).total)

    def test_destroy_build_and_persistent_territory(self):
        sim = WallWarSimulator(5, 3, [[0]*5 for _ in range(3)],
                               [[1, 0, 2, 0, -1], [0]*5, [0]*4+[-2]],
                               walls=[[0,2,0,0,0]] + [[0]*5]*2,
                               territories=[[0,0,0,3,0]] + [[0]*5]*2)
        view = sim.get_board_for_team(1)
        f, s = field(view, sim.bonus), read(view)
        actions = [dict(type=BUILD, dir=4), dict(type=DESTROY, dir=8)]
        orders = [(BUILD,1,4), (DESTROY,1,8)]
        sim.step(actions)
        self.assertEqual(f.apply(s, orders), read(sim.get_board_for_team(2)))

    def test_terminal_perspective_and_cutoff(self):
        sim = match(101)
        view = sim.get_board_for_team(1)
        f, s = field(view, sim.bonus), read(view)
        orders = f.orders(s, "raid", 1)
        self.assertIsNone(rollout(f, s, orders, "raid", "block", 1, 7, perf_counter()-1))
        for remaining in (1, 2):
            trial = f.apply(s, orders)
            if remaining == 2:
                trial = f.apply(trial, f.orders(trial, "block", 1))
            expected = f.score(trial) * (-1 if remaining == 1 else 1)
            self.assertEqual(rollout(f, s, orders, "raid", "block", remaining, 7,
                                     perf_counter()+1), expected)

    def test_ally_build_rule_both_sides(self):
        for side in (1, 2):
            for cls in (WallWarSimulator, AllyBuildSimulator):
                sim = cls(5, 3, [[0]*5 for _ in range(3)],
                          [[1, 2, 0, -2, -1]] + [[0]*5 for _ in range(2)], first_team=side)
                event = sim.step([dict(type=2, dir=4 if side == 1 else 8), dict(type=1, dir=6)])
                x = 1 if side == 1 else 3
                self.assertTrue(event["actions"][1]["succeeded"])
                self.assertEqual(sim.masons[0][x], 0)
                self.assertEqual(sim.walls[0][x], side if cls is AllyBuildSimulator else 0)
                self.assertEqual(event["actions"][0]["succeeded"], cls is AllyBuildSimulator)


class NewPlayerTests(unittest.TestCase):
    def test_retry_rejection_and_gap(self):
        for cls in (V61, V7):
            p = cls()
            sim = match()
            frozen = deepcopy(sim.get_board_for_team(1))
            orders = choose(p, sim)
            orders[0]["dir"] = 88
            self.assertNotEqual(choose(p, sim)[0]["dir"], 88)
            self.assertEqual(len(p.history), 1)
            self.assertEqual(frozen, sim.get_board_for_team(1))
            for t, accepted in ((2, False), (4, True), (8, True)):
                p.confirm(sim.turn, accepted)
                sim.turn = t
                details = {}
                choose(p, sim, details)
                self.assertEqual(details.get("evaluated", 0), int(t == 4))
                self.assertEqual(len(p.history), 2 if t == 4 else 1)
            self.assertFalse(cls().history)

    def test_deadline_and_endgame(self):
        for cls in (V61, V7):
            for limit in (0, 1.5):
                sim, details = match(), {}
                sim.turn = sim.turns - 2
                orders = choose(cls(), sim, details, limit)
                self.assertEqual(details["reason"], "deadline" if not limit else None)
                self.assertTrue(all(x["succeeded"] for x in sim.step(orders)["actions"]))
                self.assertEqual(bool(details.get("endgame")), bool(limit))

    def test_book_side_initiative_and_fallback(self):
        sim = match(100)
        game, board = sim.get_game_info_for_team(1), sim.get_board_for_team(1)
        game["bonus"] = sim.bonus = benchmark.BONUS_PROFILES[0]
        k = opening_book.key(board, True)
        self.assertNotEqual(opening_book.key(board, False), k)
        self.assertNotEqual(opening_book.key(sim.get_board_for_team(2), True), k)
        self.assertIsNone(opening_book.lookup(game, board, 0))
        with patch.object(opening_book, "load", return_value={k: "raid"}):
            for enabled in (True, False):
                info = {}
                choose(V7(enabled), sim, info)
                self.assertEqual(info["book"], "raid" if enabled else None)
                self.assertEqual(info["branches"], 6)
            self.assertIsNone(opening_book.lookup(game, board, 10))
            self.assertIsNone(opening_book.lookup(dict(game, bonus=benchmark.BONUS_PROFILES[2]), board, 0))

    def test_trained_openings(self):
        book = opening_book.load()
        self.assertEqual(len(book), 72)
        self.assertTrue(set(book.values()) <= set(STYLES))

    def test_cli_and_interleaved_games(self):
        from python.main import parse_args
        from runner import Bot
        for version, cls in (("v6.1", V61), ("v7", V7)):
            args = parse_args(["--token", "dummy", "--bot", version])
            sim = match()
            api = Mock()
            api.next_slot_wait.return_value = 0
            bot = Bot(api, version=args.bot)
            state = dict(info=sim.get_game_info_for_team(1), posted=None, last_seen_turn=-1, logger=Mock())
            second = dict(state, info=dict(state["info"], id=2))
            data = dict(board=sim.get_board_for_team(1), turn=0)
            api.req.side_effect = [(200, data), (503, {}), (200, data), (400, {}),
                                   (200, data), (200, {}), (200, data)]
            bot.step(state)
            self.assertIsInstance(state["player"], cls)
            self.assertFalse(state["player"].memory.confirmed)
            bot.step(second)
            self.assertFalse(second["player"].memory.confirmed)
            self.assertIsNot(state["player"], second["player"])
            bot.step(state)
            self.assertTrue(state["player"].memory.confirmed)
            self.assertEqual(api.req.call_args_list[1].args[2], api.req.call_args_list[5].args[2])
            bot.step(state)
            self.assertEqual(api.req.call_count, 7)
            api.req.side_effect = [(200, dict(data, turn=sim.turns))]
            bot.step(state)
            self.assertNotIn("player", state)
