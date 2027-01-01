"""Terrain selection, reply scoring and offline session integration."""
import unittest
from copy import deepcopy
from unittest.mock import patch, Mock
from time import perf_counter

from benchmark_maps import MAPS, WallWarSimulator
import bot_v51
import bot_v6
import bot_v61
import bot_v7
import bot_v71
import bot_v8
from frontier import read, field
from model import BUILD, DESTROY, MOVE
from python.main import parse_args
from runner import Bot
from test_phase6 import match, choose


class Routing(unittest.TestCase):
    def test_complete_catalog(self):
        self.assertCountEqual(bot_v71.CATALOG.values(), MAPS)
        self.assertEqual(len(bot_v71.CATALOG), 18)

    def test_unknown_terrain(self):
        sim = match()
        for cls in (bot_v71.Player, bot_v8.Player):
            obj = cls()
            info = {}
            self.assertEqual(choose(obj, sim, info), choose(bot_v51, sim))
            self.assertEqual(info['terrain'], 'unknown')
            self.assertEqual(info['route'], 'v5.1')
            obj.confirm(0, True)

    def test_terrain_is_independent_of_side_or_progress(self):
        sim = match()
        board = sim.get_board_for_team(1)
        key = bot_v71.fingerprint(board)
        changed = deepcopy(board)
        changed['structures'][1][1] = (changed['structures'][1][1]+1)%3
        self.assertNotEqual(key, bot_v71.fingerprint(changed))
        with patch.dict(bot_v71.CATALOG, {key:"C11"}):
            for side in (1,2):
                b = sim.get_board_for_team(side)
                b["walls"][0][1] = 2
                self.assertEqual(bot_v71.identify(b), "C11")

    def test_exact_policy_and_isolation(self):
        for name, engine in (("A11", bot_v61.Player), ("B11", bot_v7.Player), ("C11", bot_v6.Player)):
            sim = match()
            sim.turn = 40
            with patch.object(bot_v71, "identify", return_value=name):
                obj = bot_v71.Player()
                self.assertEqual(choose(obj, sim), choose(engine(), sim))
                self.assertIsInstance(obj.engine, engine)
                obj.confirm(sim.turn, True)
                self.assertIsNone(bot_v71.Player().engine)
                if name.startswith('C'):
                    sim.turn = sim.turns - 6
                    self.assertEqual(choose(bot_v8.Player(), sim), choose(bot_v6.Player(), sim))

    def test_runner_retry_and_end(self):
        for name in ("v7.1","v8"):
            args = parse_args(["--token","dummy","--bot",name])
            api = Mock()
            api.next_slot_wait.return_value = 0
            bot = Bot(api, version=args.bot)
            sim = match()
            data = dict(turn=0, board=sim.get_board_for_team(1))
            state = dict(info=sim.get_game_info_for_team(1), last_seen_turn=-1,
                         posted=None, logger=Mock())
            api.req.side_effect = [(200,data), (503,{}), (200,data), (200,{}),
                                   (200,dict(data,turn=sim.turns))]
            with patch.object(bot_v71, "identify", return_value="B11"):
                bot.step(state)
                self.assertFalse(state["player"].engine.memory.confirmed)
                bot.step(state)
                self.assertTrue(state["player"].engine.memory.confirmed)
                self.assertEqual(api.req.call_args_list[1].args[2], api.req.call_args_list[3].args[2])
                bot.step(state)
                self.assertNotIn("player",state)


class Defense(unittest.TestCase):
    def test_window_retry_and_expired_budget(self):
        for name, window in (("A11",20),("B11",12)):
            with patch.object(bot_v71, "identify", return_value=name):
                for left in (window+2, window, 6, 2):
                    sim = match()
                    sim.turn = sim.turns-left
                    p = bot_v8.Player()
                    info = {}
                    actions = choose(p,sim,info)
                    self.assertEqual(info.get("scenarios",0) >= 3, left <= window)
                    self.assertEqual(choose(p,sim), actions)
                    self.assertTrue(all(r['succeeded'] for r in sim.step(actions)['actions']))
                info = {}
                choose(bot_v8.Player(),match(),info,0)
                self.assertEqual(info['reason'], 'deadline')

    def test_control_window(self):
        with patch.object(bot_v71, "identify", return_value="B11"):
            sim = match()
            sim.turn = sim.turns-30
            normal, early = {}, {}
            choose(bot_v8.Player(),sim,normal)
            choose(bot_v8.EarlyPlayer(),sim,early)
            self.assertNotIn("scenarios", normal)
            self.assertGreater(early["scenarios"], 0)

    def test_dependent_actions_and_own_demolition(self):
        sim = WallWarSimulator(5, 3, [[0]*5 for _ in range(3)],
                               [[1, 0, 2, 0, -1], [0]*5, [0]*4+[-2]],
                               walls=[[0,2,0,1,0]] + [[0]*5]*2)
        board = sim.get_board_for_team(1)
        s,f = read(board),field(board,sim.bonus)
        for k in (MOVE,BUILD):
            self.assertFalse(bot_v8.feasible(s, ((k,1,4),(DESTROY,3,4))))
            self.assertTrue(bot_v8.feasible(s, ((k,1,4),(DESTROY,1,8))))
        orders = ((DESTROY,1,4),(DESTROY,3,4))
        sim.step([dict(type=k,dir=d) for k,_,d in orders])
        self.assertEqual(bot_v8.apply_root(f,s,orders),read(sim.get_board_for_team(2)))

    def test_response_perspective_and_timeout(self):
        sim = match()
        b = sim.get_board_for_team(1)
        s,f = read(b), field(b,sim.bonus)
        base = choose(bot_v61.Player(),sim)
        self.assertEqual(bot_v8.defend(f,s,b,base,10,'wall',perf_counter()-1,{}),base)
        after = bot_v8.apply_root(f,s,bot_v8.encode(s,f.w,base))
        for remaining in (2,3,4,5,6):
            trial = after
            for ply in range(1, remaining):
                style = 'raid' if ply%2 else 'settle'
                trial = f.apply(trial, f.orders(trial,style,(remaining-ply+1)//2))
            self.assertEqual(bot_v8.estimate(f, after,'raid',remaining,perf_counter()+1),
                             f.score(trial)*(-1 if remaining%2 else 1))

    def test_changes_remain_legal(self):
        for seed in range(100,105):
            sim = match(seed)
            for _ in range(10):
                side = sim.active_team()
                board = sim.get_board_for_team(side)
                s,f = read(board), field(board,sim.bonus)
                base = f.orders(s,"block",8)
                for trial in bot_v8.changes(board,f,s,base):
                    test = sim.clone()
                    event = test.step([dict(type=k,dir=d) for k,_,d in trial])
                    self.assertTrue(all(x['succeeded'] for x in event['actions']))
                    self.assertEqual(bot_v8.apply_root(f,s,trial),read(test.get_board_for_team(3-side)))
                sim.step([dict(type=k,dir=d) for k,_,d in base])
