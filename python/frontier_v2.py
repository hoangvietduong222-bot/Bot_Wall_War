"""Phase C: Frontier v2 Rollout Engine.

Fixes two structural blind spots in `frontier.py` without modifying the frozen baseline:
1. Multi-Castle Clusters & Deep-Water Shoreline Contours:
   `frontier.py` skipped `center` whenever `rim & self.cities` was non-empty, making
   orthogonally adjacent Castles invisible in rollouts. `FieldV2` precomputes merged
   Castle/shoreline clusters and compact 2x1/1x2 rings.
2. Bonus-Adaptive Rollout Weights & Simultaneous DESTROY->BUILD Combo:
   Scales style weights when wall or land bonuses dominate, and allows a second mason
   in `orders()` to immediately BUILD over an enemy wall scheduled for DESTROY by an
   earlier mason in the same turn.
"""
from __future__ import annotations

from functools import lru_cache

import frontier
from frontier import STYLES, State, flat, mask
from macro_enclosure import precompute_macro_regions
from model import BUILD, CASTLE, DESTROY, MOVE, STAY


class FieldV2(frontier.Field):
    def __init__(self, w, h, terrain, wall, land, castle):
        super().__init__(w, h, terrain, wall, land, castle)
        # Build cluster rings for adjacent/shoreline Castles & compact 2-cell pairs
        self.clusters = [[] for _ in terrain]
        for area, rim, c_cnt, a_mask, r_mask in precompute_macro_regions(w, h, terrain):
            # Include multi-cell / shoreline castle clusters and compact 2-cell rings (6 walls)
            if c_cnt >= 1 or len(rim) <= 6:
                # Skip simple 1x1 single-castle rings already present in `self.rings`
                if len(area) == 1 and len(rim) == 4 and not (r_mask & self.cities):
                    continue
                entry = (a_mask, r_mask, len(area), c_cnt, len(rim))
                for q in rim:
                    self.clusters[q].append(entry)

    def orders(self, s: State, style: str, left: int, recent: int = 0, previous=()):
        castle_w, raid, mobility, risk = STYLES[style]
        # Adapt weights smoothly to extreme scoring profiles
        if self.wall >= 1.5 * self.land:
            mobility *= 0.72
        elif self.land >= self.castle:
            castle_w *= 0.85

        blocked = mask(s.men + s.rivals)
        danger = 0
        for p in s.rivals:
            danger |= self.near[p]

        used_build = 0
        used_destroy = 0
        used_move = 0
        demolished = 0
        orders = []
        own, enemy = s.own, s.enemy
        bits = self.bit

        for i, start in enumerate(s.men):
            best = 0.0
            choice = (STAY, start, 0)
            seen = 0
            wave = [(start, 0)]
            visited = (blocked | enemy | used_move) & ~demolished

            for depth in range(min(4, left)):
                following = []
                for pos, first in wave:
                    for q, d in self.edges[pos]:
                        bit = bits[q]
                        if bit & (seen | own):
                            continue
                        is_enemy = bool(bit & enemy)
                        # Allow combo BUILD on a tile demolished earlier this turn if unoccupied!
                        was_demolished = bool(bit & demolished)
                        if is_enemy:
                            if bit & used_destroy:
                                continue
                        else:
                            if bit & used_build or (bit & blocked):
                                continue
                        if was_demolished and (bit & (used_build | blocked)):
                            continue

                        seen |= bit
                        hit = is_enemy
                        value = float(self.wall)
                        if hit:
                            value += 0.24 * raid * self.land * (self.near[q] & s.other).bit_count()
                        else:
                            value += self.land * (raid * bool(bit & s.other) - bool(bit & s.land))
                            value += 0.19 * self.land * (self.diagonal[q] & own).bit_count()

                        finish = False
                        # 1x1 rings from base Field
                        for c, rim, city in self.rings[q]:
                            reward = self.land + (self.castle * castle_w if city else 0)
                            if not c & (s.land | own):
                                cost = 4 - (rim & own).bit_count() + (rim & enemy).bit_count()
                                if cost <= left - depth:
                                    value += reward * (1 + bool(c & s.other)) / (cost ** 1.6)
                                    finish |= cost == 1
                            if not hit and not c & s.other and (rim & enemy).bit_count() == 3:
                                value += reward * 0.72

                        # Multi-castle / shoreline / 2x1 cluster rings
                        best_cl = 0.0
                        for a_mask, r_mask, a_len, c_cnt, r_len in self.clusters[q]:
                            uncap = a_mask & ~(s.land | own)
                            if not uncap:
                                continue
                            cost = r_len - (r_mask & own).bit_count() + (r_mask & enemy).bit_count()
                            if cost <= 0 or cost > left - depth:
                                continue
                            u_cities = (uncap & self.cities).bit_count()
                            reward = uncap.bit_count() * self.land + u_cities * self.castle * castle_w
                            sc = reward * (1 + 0.5 * bool(uncap & s.other)) / (cost ** 1.55)
                            if sc > best_cl:
                                best_cl = sc
                            if cost == 1:
                                finish = True
                            if not hit and c_cnt and not (a_mask & s.other) and (r_mask & enemy).bit_count() == r_len - 1:
                                best_cl = max(best_cl, reward * 0.72)
                        value += best_cl

                        if bit & danger and not finish and left > 1:
                            value *= risk * (0.15 if bit & recent else 1)
                        if depth:
                            value *= mobility / (1 + (depth - 1) * 0.9)
                            if previous and pos == previous[i]:
                                value *= 0.24
                            if bits[pos] & self.cities and not bits[pos] & s.land:
                                value += 0.12 * self.castle / depth
                        if value > best:
                            best = value
                            choice = first if depth else (DESTROY if hit else BUILD, q, d)

                    if depth < 3 and depth + 1 < left:
                        for q, d in self.moves[pos]:
                            if not bits[q] & visited:
                                visited |= bits[q]
                                following.append((q, first or (MOVE, q, d)))
                if not following or (depth >= 1 and best >= 0.85 * self.wall):
                    break
                wave = following

            k, q, _ = choice
            orders.append(choice)
            bit_q = bits[q]
            if k == MOVE:
                used_move |= bit_q
            elif k == BUILD:
                used_build |= bit_q
                own |= bit_q
            elif k == DESTROY:
                used_destroy |= bit_q
                enemy &= ~bit_q
                demolished |= bit_q
        return tuple(orders)


@lru_cache(maxsize=32)
def geometry_v2(w, h, cells, wall, land, castle):
    return FieldV2(w, h, cells, wall, land, castle)


def field_v2(board, bonus) -> FieldV2:
    return geometry_v2(
        board["width"],
        board["height"],
        tuple(flat(board["structures"])),
        bonus["wall"],
        bonus["territory"],
        bonus["castle"],
    )
