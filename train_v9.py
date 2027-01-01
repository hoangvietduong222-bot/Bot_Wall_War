"""Train V9 by self-play on original terrain alone, with no match logs."""
import argparse
import json
from pathlib import Path

from benchmark_maps import BONUS, MAPS, WallWarSimulator
from bot_v7 import RESPONSE
from bot_v81 import layout
from frontier import STYLES, field, read
from opening_book import key


def evaluate(f, start, first, style, reply):
    state, total = start, 0
    for t in range(36):
        ours = (t % 2 == 0) == first
        state = f.apply(state, f.orders(state, style if ours else reply, 50-t//2))
        if t in (11, 23, 35):
            total += (1 if t == 11 else 2) * f.score(state)
    return total if first else -total


def choose(f, start, first):
    scores = {}
    for style in STYLES:
        results = {reply: evaluate(f, start, first, style, reply) for reply in STYLES}
        # Five opponents plus a second vote for the worst case.
        robust = sum(results.values()) + min(results.values())
        scores[style] = {"neutral": robust}
        for model, reply in RESPONSE.items():
            scores[style][model] = robust + 6*results[reply]
    return {mode: max(STYLES, key=lambda s: scores[s][mode]) for mode in ("neutral", *RESPONSE)}


def train(root, maps):
    book, layouts = {}, {}
    for name in maps:
        initial = json.loads((root/"map"/(name+".json")).read_bytes())["board"]
        layouts[name] = layout(initial)
        sim = WallWarSimulator.from_api_board(dict(turns=100, bonus=BONUS), initial)
        for side in (1, 2):
            board = sim.get_board_for_team(side)
            f = field(board, BONUS)
            for first in (True, False):
                start = read(sim.get_board_for_team(side if first else 3-side))
                book[key(board, first)] = choose(f, start, first)
    return book, layouts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", required=True, type=Path)
    cli.add_argument("--out", type=Path, default=Path("python"))
    args = cli.parse_args()
    book, layouts = train(args.root, MAPS)
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out/"openings_v9.json").write_text(json.dumps(book, sort_keys=True, indent=2)+"\n")
    (args.out/"layouts.json").write_text(json.dumps(layouts, indent=2)+"\n")
    print(len(book), "starts,", len(layouts), "layouts")
