"""V8.1 hazard assessment, learned openings, variant isolation and CLI wiring."""
from copy import deepcopy
from time import perf_counter
import unittest
from unittest.mock import patch

from benchmark_maps import BONUS, MAPS
import bot_v6
import bot_v7
import bot_v8
import bot_v81
import bot_v9
from frontier import STYLES, field, read
from model import CASTLE, POND
from opening_book import key
from python.main import parse_args
from runner import PLAYERS
from test_phase6 import choose, match
from variant_maps import connected, relocate


class GuardTests(unittest.TestCase):
    def test_window(self):
        for t in [59, 60, 79, 87, 88, 99]:
            sim = match()
            sim.turn, sim.turns = t, 100
            with patch.object(bot_v81, "protect", wraps=bot_v81.protect) as guard:
                choose(bot_v81.Guard(), sim)
                self.assertEqual(guard.called, 60 <= t <= 87)

    def test_city_swings_and_land(self):
        sim = match()
        board = sim.get_board_for_team(1)
        board["structures"][0][:2] = [0, CASTLE]
        f = field(board, BONUS)
        s = read(board)._replace(land=3, other=0)
        self.assertEqual(bot_v81.danger(f, s, s), 0)
        self.assertEqual(bot_v81.danger(f, s, s._replace(land=2)), 30)
        self.assertEqual(bot_v81.danger(f, s, s._replace(land=1)), 130)
        self.assertEqual(bot_v81.danger(f, s, s._replace(land=1, other=2)), 230)

    def test_deadline_keeps_incumbent(self):
        sim = match()
        b = sim.get_board_for_team(1)
        base = choose(bot_v8.CounterPlayer("B"), sim)
        self.assertEqual(bot_v81.protect(field(b, BONUS), read(b), b, base, 30, "wall",
                                         perf_counter()-1, {}), base)

    def test_route_and_cache(self):
        for name, cls in (("v8.1", bot_v81.Player), ("v9", bot_v9.Player)):
            self.assertEqual(parse_args(["--bot", name, "--token", "test"]).bot, name)
            self.assertIs(PLAYERS[name], cls)
            sim = match()
            with patch.object(bot_v81, "identify", return_value="C11"):
                player = cls()
                orders = choose(player, sim)
                self.assertIsInstance(player.engine, bot_v6.Player)
                self.assertEqual(orders, choose(bot_v8.Player.routes["C"][1](), sim))
            with patch.object(bot_v81, "identify", return_value="B11"):
                player = cls()
                orders = choose(player, sim)
                self.assertEqual(orders, choose(player, sim))
                player.confirm(0, True)
                self.assertTrue(player.engine.memory.confirmed)

    def test_intervention_only_when_better(self):
        sim = match()
        board = sim.get_board_for_team(1)
        f, s = field(board, BONUS), read(board)
        base = choose(bot_v81.Guard(), sim)
        trial = next(bot_v8.changes(board, f, s, bot_v8.encode(s, f.w, base)))
        for alternative, change in [((40, 60), True), ((40, 90), False), ((25, 30), False),
                                    (None, False)]:
            info = {}
            with patch.object(bot_v8, "changes", return_value=[trial]), \
                 patch.object(bot_v81, "assess", side_effect=[(0,60), alternative]):
                actions = bot_v81.protect(f, s, board, base, 30, "farm", perf_counter()+1, info)
            self.assertEqual(actions != base, change)
            self.assertEqual(bool(info.get("rescue")), change)
            self.assertTrue(all(a["succeeded"] for a in sim.clone().step(actions)["actions"]))


class OpeningTests(unittest.TestCase):
    def test_training_coverage(self):
        self.assertEqual(set(bot_v81.LAYOUTS), set(MAPS))
        self.assertEqual(len(bot_v9.BOOK), 72)
        for row in bot_v9.BOOK.values():
            self.assertEqual(set(row), {"neutral", *bot_v7.RESPONSE})
            self.assertTrue(set(row.values()) <= set(STYLES))

    def test_lookup_limits_and_position(self):
        b = match().get_board_for_team(1)
        g = dict(turns=100, bonus=BONUS)
        with patch.dict(bot_v9.BOOK, {key(b, True): {"neutral": "raid"}}):
            self.assertEqual(bot_v9.lookup(g, b, 0)["neutral"], "raid")
            self.assertIsNone(bot_v9.lookup(g, b, 1))
            self.assertIsNone(bot_v9.lookup(g, b, 2))
            self.assertIsNone(bot_v9.lookup(dict(g, turns=80), b, 0))
            self.assertIsNone(bot_v9.lookup(dict(g, bonus=dict(BONUS, wall=12)), b, 0))

    def test_variant_transfers_only_style(self):
        b = {"width": 5, "height": 5, "structures": [[0]*5 for _ in range(5)],
             "masons": [[1,0,0,0,-1]] + [[0]*5 for _ in range(4)]}
        b["structures"][1][1] = POND
        variant = deepcopy(b)
        relocate(variant, "test")
        self.assertTrue(connected(variant["structures"]))
        self.assertNotEqual(key(b, True), key(variant, True))
        row = {"neutral": "rim"}
        with patch.dict(bot_v81.LAYOUTS, {"B5":bot_v81.layout(b)}), \
             patch.dict(bot_v9.BOOK, {key(b, True):row}):
            self.assertEqual(bot_v81.identify(variant), "B5")
            self.assertEqual(bot_v9.lookup(dict(turns=100, bonus=BONUS), variant, 0), row)
            variant["structures"][0][2] = CASTLE
            self.assertEqual(bot_v81.identify(variant), "unknown")

    def test_requires_robust_gain(self):
        self.assertTrue(bot_v9.supported([(0,-25),(50,150)], 30))
        self.assertFalse(bot_v9.supported([(0,-35),(50,250)], 30))
        self.assertFalse(bot_v9.supported([(0,25),(50,50)], 30))

    def test_model_confidence(self):
        player = bot_v9.Opening()
        info = {"model":"farm"}
        self.assertEqual(player.mode(info), "neutral")
        player.memory.errors["farm"] = -1
        self.assertEqual(player.mode(info), "farm")

    def test_prior_control_waits_for_observations(self):
        sim = match()
        sim.turns = 100
        info = {}
        with patch.object(bot_v9, "lookup", return_value={"neutral":"raid"}):
            choose(bot_v9.Opening("prior"), sim, info)
        self.assertNotIn("adaptive", info)
