"""Make an evaluation split by relocating one pond on each original map."""
import argparse
import json
from pathlib import Path
from random import Random

from benchmark_maps import MAPS
from model import DIRS, POND


def connected(cells):
    free = {(x,y) for y,row in enumerate(cells) for x,v in enumerate(row) if v != POND}
    queue = [free.pop()]
    while queue:
        x, y = queue.pop()
        for dx, dy in DIRS[1:]:
            q = x+dx, y+dy
            if q in free:
                queue.append(q)
                free.remove(q)
    return not free


def relocate(board, seed):
    rng = Random(seed)
    cells = board["structures"]
    ponds, empty = [], []
    for y,row in enumerate(cells):
        for x,v in enumerate(row):
            if v == POND:
                ponds.append((x,y))
            elif not v and not board["masons"][y][x] and 0 < x < len(row)-1 and 0 < y < len(cells)-1:
                empty.append((x,y))
    rng.shuffle(ponds)
    rng.shuffle(empty)
    for x,y in ponds:
        for u,v in empty:
            cells[y][x], cells[v][u] = 0, POND
            if connected(cells):
                return (x,y), (u,v)
            cells[y][x], cells[v][u] = POND, 0
    raise ValueError("No connected variant")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if (args.out/"map").resolve() == (args.root/"map").resolve():
        parser.error("Choose a separate output directory")
    (args.out/"map").mkdir(parents=True, exist_ok=True)
    for name in MAPS:
        data = json.loads((args.root/"map"/(name+".json")).read_bytes())
        print(name, *relocate(data["board"], "phase8-"+name))
        (args.out/"map"/(name+".json")).write_text(json.dumps(data)+"\n", encoding="utf8")
