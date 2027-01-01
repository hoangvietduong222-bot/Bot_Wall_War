"""Phase B (Procon 34): Shoreline-Expanded Regions & Dynamic Bitboard Wall-Bridge Finder.

Discovers high-ROI multi-cell enclosures that `targets.Pool` (1x1 diamonds + raw 4-neighbor
castle rings) misses:
1. Deep-water shoreline expansion: expands Castle contours across unbuildable deep-water
   Pond tiles (`all(neighbors == POND)`) so masons never chase physically impossible rings.
2. Nearby / diagonal Multi-Castle mergers (`Chebyshev dist <= 2`): encloses 2-3 nearby
   Castles in one shared contour using fewer walls.
3. Dynamic 1-wall & 2-wall Bitboard Bridges: finds 1-cell and 2-cell gaps between existing
   allied wall chains whose closure captures multi-cell bays/peninsulas, injecting them
   into `Pool` so BFS + Bitmask DP dispatches masons from up to 6 steps away.
"""
from __future__ import annotations

from functools import lru_cache

from frontier import field, read
from model import CASTLE, POND
from targets import topology


@lru_cache(maxsize=32)
def precompute_macro_regions(w: int, h: int, cells: tuple[int, ...]):
    """Return deduplicated tuple of (inside_tuple, rim_tuple, castle_count, inside_mask, rim_mask)."""
    side, walk, inside_cells = topology(w, h)
    castles = {p for p, v in enumerate(cells) if v == CASTLE}
    # A tile cannot ever have a wall built on it if it is a Castle OR all 4 cardinal
    # neighbors are Ponds (no mason can ever stand adjacent to it).
    unbuildable = {
        p for p in range(w * h)
        if cells[p] == CASTLE or all(cells[r] == POND for r in side[p])
    }

    def expand_seed(seed_set: set[int]):
        area = set(seed_set)
        todo = list(seed_set)
        rim = set()
        while todo:
            p = todo.pop()
            x, y = p % w, p // w
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                return None
            for q in side[p]:
                if q in area or q in rim:
                    continue
                if q in unbuildable:
                    area.add(q)
                    todo.append(q)
                else:
                    rim.add(q)
        if not rim or len(rim) > 16:
            return None
        return frozenset(area), frozenset(rim)

    found: dict[frozenset[int], frozenset[int]] = {}

    # 1. Shoreline-expanded single & adjacent castle clusters
    for c in sorted(castles):
        res = expand_seed({c})
        if res is not None:
            found[res[0]] = res[1]

    # 2. Nearby / diagonal Castle mergers (Chebyshev distance <= 2)
    castle_list = sorted(castles)
    for i, c1 in enumerate(castle_list):
        x1, y1 = c1 % w, c1 // w
        near_group = {c1}
        for c2 in castle_list[i + 1:]:
            x2, y2 = c2 % w, c2 // w
            if max(abs(x1 - x2), abs(y1 - y2)) <= 2:
                # Add midpoint cell if separated by 2 steps so contour merges cleanly
                mx, my = (x1 + x2) // 2, (y1 + y2) // 2
                mid = mx + my * w
                res2 = expand_seed({c1, c2, mid})
                if res2 is not None:
                    found[res2[0]] = res2[1]
                near_group.add(c2)
                near_group.add(mid)
        if len(near_group) > 2:
            res_g = expand_seed(near_group)
            if res_g is not None:
                found[res_g[0]] = res_g[1]

    # 3. Compact 2x1, 1x2, 2x2, and r=1 diamond regions
    for p in inside_cells:
        x, y = p % w, p // w
        shapes = []
        if x + 1 < w - 1:
            shapes.append({p, p + 1})
        if y + 1 < h - 1:
            shapes.append({p, p + w})
        if x + 1 < w - 1 and y + 1 < h - 1:
            shapes.append({p, p + 1, p + w, p + 1 + w})
        if 1 < x < w - 2 and 1 < y < h - 2:
            shapes.append({p, p - 1, p + 1, p - w, p + w})
        for sh in shapes:
            res = expand_seed(sh)
            if res is not None:
                found[res[0]] = res[1]

    out = []
    for area_fs, rim_fs in found.items():
        if len(area_fs) <= 1 and not (area_fs & castles):
            continue
        c_cnt = len(area_fs & castles)
        a_mask = sum(1 << p for p in area_fs)
        r_mask = sum(1 << p for p in rim_fs)
        out.append((tuple(sorted(area_fs)), tuple(sorted(rim_fs)), c_cnt, a_mask, r_mask))
    return tuple(out)


def inject_macro_targets(pool, board, bonus) -> int:
    """Inject high-ROI macro regions & dynamic 1/2-wall bitboard bridges into `pool`.

    Returns the number of cells boosted.
    """
    w, h = pool.w, pool.h
    regions = precompute_macro_regions(w, h, tuple(pool.st))
    boost_map: dict[int, tuple[float, str, int]] = {}

    for area, rim, c_cnt, _a_mask, _r_mask in regions:
        missing = [q for q in rim if pool.walls[q] != 1]
        if not missing:
            continue
        built_cnt = len(rim) - len(missing)
        # Pure territory macro boxes: only pursue when >=2 walls already exist & <=5 missing!
        if c_cnt == 0 and (built_cnt < 2 or len(missing) > 5):
            continue
        if c_cnt > 0 and len(missing) > min(12, max(4, pool.left * 2)):
            continue

        enemy_w = sum(pool.walls[q] == 2 for q in missing)
        effort = len(missing) + enemy_w
        if effort > pool.left * min(3, len(missing)):
            continue

        uncap_land = 0
        uncap_castle = 0
        contested_land = 0
        for p in area:
            if pool.walls[p] == 1:
                continue
            if not (pool.terr[p] & 1):
                uncap_land += 1
                if pool.st[p] == CASTLE:
                    uncap_castle += 1
                if pool.terr[p] & 2:
                    contested_land += 1
        if uncap_land == 0 and uncap_castle == 0:
            continue

        own_lost = sum(1 for q in missing if pool.terr[q] & 1)
        points = (
            uncap_land * pool.land
            + uncap_castle * pool.castle
            + contested_land * pool.land * 0.45
            - own_lost * pool.land
        )
        if points <= 0:
            continue

        kind = "castle" if uncap_castle > 0 else "farm"
        share = points / (effort ** 1.32)
        for q in missing:
            if pool.men[q] < 0 and pool.walls[q] != 2:
                continue
            prev = boost_map.get(q)
            if prev is None or share > prev[0]:
                boost_map[q] = (share, kind, effort)

    # Dynamic 1-wall & 2-wall Bitboard Bridges between existing own wall chains
    f = field(board, bonus)
    s = read(board)
    bits = f.bit
    base_closed = f.closed(s.own)

    # Candidate bridge cells: non-own-wall, buildable, with >=1 own wall in 8-neighborhood
    bridge_cands = []
    for q in range(w * h):
        if pool.walls[q] == 1 or pool.st[q] == CASTLE:
            continue
        if pool.men[q] < 0 and pool.walls[q] != 2:
            continue
        if all(pool.st[r] == POND for r in pool.side[q]):
            continue
        # Check 8-neighborhood own walls
        adj8_own = sum(1 for r, _ in pool.walk[q] if pool.walls[r] == 1)
        if adj8_own >= 1:
            bridge_cands.append((adj8_own, q))

    # 1) Exact 1-wall macro bridges (adjacent to >=2 own walls in 8-dir)
    two_wall_seeds = []
    for adj8_own, q in bridge_cands:
        bit = bits[q]
        if adj8_own >= 2:
            new_closed = f.closed(s.own | bit)
            gained = (new_closed & ~base_closed) & ~s.land
            if gained:
                # Exclude simple 1x1 non-castle rings already priced by Pool
                tracked = 0
                for nb in pool.side[q]:
                    if pool.st[nb] != CASTLE and len(pool.side[nb]) == 4 and all(
                        r == q or pool.walls[r] == 1 for r in pool.side[nb]
                    ):
                        tracked |= bits[nb]
                untracked = gained & ~tracked
                if pool.kind[q] == "castle" and pool.effort[q] == 1:
                    untracked &= ~f.cities
                cnt = untracked.bit_count()
                c_gained = (untracked & f.cities).bit_count()
                if cnt >= 2 or c_gained >= 1:
                    eff = 1 + (pool.walls[q] == 2)
                    pts = cnt * pool.land + c_gained * pool.castle
                    share = pts / (eff ** 1.20)
                    kind = "castle" if c_gained else "farm"
                    prev = boost_map.get(q)
                    if prev is None or share > prev[0]:
                        boost_map[q] = (share, kind, eff)
                    continue
        if adj8_own >= 1 and pool.left >= 2:
            two_wall_seeds.append(q)

    # 2) Exact 2-wall macro bridges (pair of 8-adjacent cells q1, q2 both touching own walls)
    if len(two_wall_seeds) <= 90:
        seed_set = set(two_wall_seeds)
        checked_pairs = set()
        for q1 in two_wall_seeds:
            b1 = bits[q1]
            for q2, _ in pool.walk[q1]:
                if q2 <= q1 or q2 not in seed_set:
                    continue
                pair = (q1, q2)
                if pair in checked_pairs:
                    continue
                checked_pairs.add(pair)
                # Ensure q1 and q2 don't just touch the exact same single wall
                if not ((f.near[q1] | f.diagonal[q1]) & s.own) or not ((f.near[q2] | f.diagonal[q2]) & s.own):
                    continue
                new_closed = f.closed(s.own | b1 | bits[q2])
                gained = (new_closed & ~base_closed) & ~s.land
                cnt = gained.bit_count()
                c_gained = (gained & f.cities).bit_count()
                if cnt >= 3 or c_gained >= 1:
                    eff = 2 + (pool.walls[q1] == 2) + (pool.walls[q2] == 2)
                    if eff <= pool.left * 2:
                        pts = cnt * pool.land + c_gained * pool.castle
                        share = pts / (eff ** 1.30)
                        kind = "castle" if c_gained else "farm"
                        for q in pair:
                            prev = boost_map.get(q)
                            if prev is None or share > prev[0]:
                                boost_map[q] = (share, kind, eff)

    # Apply capped best macro boost to Pool without double-counting Castle clusters already in Pool
    boosted = 0
    for q, (share, kind, eff) in boost_map.items():
        # If Pool already priced this cell for a castle cluster of similar/higher share, only take excess
        excess = max(0.0, share - pool.extra[q])
        if excess > 0:
            pool.value[q] += excess
            pool.kind[q] = kind
            pool.effort[q] = min(pool.effort[q], eff) if pool.extra[q] > 0 else eff
            pool.extra[q] = share
            boosted += 1
    return boosted
