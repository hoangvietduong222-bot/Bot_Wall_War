"""Index only the fixed structures of the supplied maps. No outcomes or actions."""
import argparse
import json
from pathlib import Path

from benchmark_maps import MAPS
from bot_v71 import fingerprint


def build(root):
    catalog = {}
    for name in MAPS:
        board = json.loads((root / "map" / (name + ".json")).read_bytes())["board"]
        key = fingerprint(board)
        if key in catalog:
            raise ValueError(f"Duplicate terrain: {name} and {catalog[key]}")
        catalog[key] = name
    return catalog


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("python/terrain.json"))
    args = parser.parse_args()
    args.output.write_text(json.dumps(build(args.root), indent=2) + "\n", encoding="utf8")
