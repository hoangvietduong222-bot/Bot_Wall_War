"""V7.1: select once from immutable terrain. Never use turn order or the rival's name."""
from hashlib import sha256
import json
from pathlib import Path

import bot_v51
import bot_v6
import bot_v61
import bot_v7

CATALOG_PATH = Path(__file__).with_name("terrain.json")
CATALOG = json.loads(CATALOG_PATH.read_text(encoding="utf8")) if CATALOG_PATH.exists() else {}


def fingerprint(board):
    terrain = bytes(v for row in board["structures"] for v in row)
    return sha256(bytes([board["width"], board["height"]]) + terrain).hexdigest()


def identify(board):
    return CATALOG.get(fingerprint(board), "unknown")


class Player:
    routes = {
        "A": ("v6.1", bot_v61.Player),
        "B": ("v7", bot_v7.Player),
        "C": ("v6", bot_v6.Player),
    }

    def __init__(self):
        self.terrain = self.route = self.engine = None

    def confirm(self, turn, accepted):
        if hasattr(self.engine, "confirm"):
            self.engine.confirm(turn, accepted)

    def decide(self, game, board, time_limit=None, turn=None, *, diagnostics=None, strict=False):
        if self.engine is None:
            self.terrain = identify(board)
            self.route, factory = self.routes.get(self.terrain[0], ("v5.1", None))
            self.engine = factory() if factory else bot_v51
        info = diagnostics if diagnostics is not None else {}
        actions = self.engine.decide(game, board, time_limit, turn, diagnostics=info, strict=strict)
        info.update(terrain=self.terrain, route=self.route)
        return actions
