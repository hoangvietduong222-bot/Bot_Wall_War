"""Lookup by terrain, friendly starts and initiative. No match IDs."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from frontier import flat, mask

PATH = Path(__file__).with_name("openings_v7.json")


def key(board, first):
    terrain = bytes([board["width"], board["height"], *flat(board["structures"])])
    start = mask(q for q, v in enumerate(flat(board["masons"])) if v > 0)
    return f"{sha256(terrain).hexdigest()[:24]}-{start:x}-{int(first)}"


@lru_cache(maxsize=1)
def load():
    if PATH.exists():
        return json.loads(PATH.read_text(encoding="utf-8"))
    return {}


def lookup(game, board, turn):
    if turn not in (0, 1) or game["bonus"] != dict(wall=10, territory=30, castle=100):
        return None
    return load().get(key(board, game.get("first", turn == 0)))
