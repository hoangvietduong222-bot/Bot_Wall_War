"""V7 opening book from self-play, independent of ATLAS or match logs."""
import argparse
import json
from pathlib import Path

from benchmark_maps import BONUS, MAPS, WallWarSimulator
from frontier import STYLES, field, read
from opening_book import key, PATH


def evaluate(f, root, style, reply, first):
    state = root
    for t in range(24):
        ours = (t%2 == 0) == first
        orders = f.orders(state, style if ours else reply, 50-t//2)
        state = f.apply(state, orders)
    return f.score(state) * (1 if first else -1)


def train(root, maps):
    book = {}
    for name in maps:
        initial = json.loads((root/"map"/(name+".json")).read_bytes())["board"]
        sim = WallWarSimulator.from_api_board(dict(turns=100, bonus=BONUS), initial)
        for side in (1, 2):
            board = sim.get_board_for_team(side)
            f = field(board, BONUS)
            for first in (True, False):
                start = read(sim.get_board_for_team(side if first else 3-side))
                scores = {}
                for style in STYLES:
                    margins = [evaluate(f, start, style, opp, first) for opp in STYLES]
                    scores[style] = sum(margins) + min(margins)
                book[key(board, first)] = max(scores, key=scores.get)
    return book


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--output", type=Path, default=PATH)
    args = cli.parse_args()
    book = train(args.root, MAPS)
    args.output.write_text(json.dumps(book, sort_keys=True, indent=2)+"\n", encoding="utf8")
    print(len(book), args.output)
