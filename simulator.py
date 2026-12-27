"""Offline Simulator (Game Engine) for Bot WallWar.

Implements 100% of the rules in de-bai-vi.pdf and matches the data format
of the official Bot WallWar API templates.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence, Tuple

# Action types
STAY = 0
MOVE = 1
BUILD = 2
DESTROY = 3

# Directions 0..8 -> (dx, dy):
# 0: none, 1: NW, 2: N, 3: NE, 4: E, 5: SE, 6: S, 7: SW, 8: W
DIRS: Tuple[Tuple[int, int], ...] = (
    (0, 0),
    (-1, -1),
    (0, -1),
    (1, -1),
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
)
CARDINAL_DIRS = (2, 4, 6, 8)
CARDINAL_DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))

# Structures
PLAIN = 0
POND = 1
CASTLE = 2

# Teams
TEAM_1 = 1
TEAM_2 = 2


@dataclass(frozen=True)
class ScoreBreakdown:
    wall: int
    territory: int
    castle: int

    @property
    def total(self) -> int:
        return self.wall + self.territory + self.castle


class WallWarSimulator:
    """Offline game engine for Bot WallWar.

    Canonical internal representation:
    - Team 1: masons +1..+n, walls == 1, territory bit 1 (0b01)
    - Team 2: masons -1..-n, walls == 2, territory bit 2 (0b10)
    - Both teams' territory: 3 (0b11)
    """

    def __init__(
        self,
        width: int,
        height: int,
        structures: Sequence[Sequence[int]],
        masons: Sequence[Sequence[int]],
        turns: int = 100,
        bonus: Optional[Dict[str, int]] = None,
        first_team: int = TEAM_1,
        walls: Optional[Sequence[Sequence[int]]] = None,
        territories: Optional[Sequence[Sequence[int]]] = None,
        turn: int = 0,
    ) -> None:
        if first_team not in (TEAM_1, TEAM_2):
            raise ValueError("first_team must be 1 or 2")
        self.width = int(width)
        self.height = int(height)
        self.turns = int(turns)
        self.first_team = int(first_team)
        self.turn = int(turn)

        default_bonus = {"wall": 10, "territory": 30, "castle": 100}
        self.bonus: Dict[str, int] = dict(default_bonus if bonus is None else bonus)

        self.structures: List[List[int]] = [list(row) for row in structures]
        self.masons: List[List[int]] = [list(row) for row in masons]
        self.walls: List[List[int]] = (
            [list(row) for row in walls]
            if walls is not None
            else [[0] * self.width for _ in range(self.height)]
        )
        self.territories: List[List[int]] = (
            [list(row) for row in territories]
            if territories is not None
            else [[0] * self.width for _ in range(self.height)]
        )
        self.logs: List[Dict] = []

    @classmethod
    def from_api_board(
        cls,
        game_info: Dict,
        board: Dict,
        turn: int = 0,
    ) -> "WallWarSimulator":
        """Create a simulator from official API `game` and `board` dicts.

        Assumes `board` is from Team 1's perspective (own masons > 0, own walls == 1).
        """
        first_team = TEAM_1 if game_info.get("first", True) else TEAM_2
        return cls(
            width=board["width"],
            height=board["height"],
            structures=board["structures"],
            masons=board["masons"],
            turns=game_info.get("turns", 100),
            bonus=game_info.get("bonus"),
            first_team=first_team,
            walls=board.get("walls"),
            territories=board.get("territories"),
            turn=turn,
        )

    def clone(self) -> "WallWarSimulator":
        """Return an independent deep copy of the simulator state."""
        sim = WallWarSimulator(
            width=self.width,
            height=self.height,
            structures=self.structures,
            masons=self.masons,
            turns=self.turns,
            bonus=self.bonus,
            first_team=self.first_team,
            walls=self.walls,
            territories=self.territories,
            turn=self.turn,
        )
        sim.logs = [dict(entry) for entry in self.logs]
        return sim

    def is_finished(self) -> bool:
        return self.turn >= self.turns

    def active_team(self) -> int:
        """Return which team acts on the next turn (self.turn + 1)."""
        next_turn = self.turn + 1
        if next_turn % 2 == 1:
            return self.first_team
        return TEAM_2 if self.first_team == TEAM_1 else TEAM_1

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def get_masons(self, team: int) -> List[Tuple[int, int]]:
        """Return ordered list of (x, y) positions for masons 1..n of `team`."""
        pos: Dict[int, Tuple[int, int]] = {}
        for y in range(self.height):
            row = self.masons[y]
            for x in range(self.width):
                v = row[x]
                if team == TEAM_1 and v > 0:
                    pos[v] = (x, y)
                elif team == TEAM_2 and v < 0:
                    pos[-v] = (x, y)
        return [pos[k] for k in sorted(pos)]

    def valid_actions(self, team: int, x: int, y: int) -> List[Dict[str, int]]:
        """Return all valid single-mason actions for `team` at `(x, y)`."""
        opp = TEAM_2 if team == TEAM_1 else TEAM_1
        acts: List[Dict[str, int]] = [{"type": STAY, "dir": 0}]
        for d in range(1, 9):
            nx, ny = x + DIRS[d][0], y + DIRS[d][1]
            if not self.in_bounds(nx, ny):
                continue
            if (
                self.structures[ny][nx] != POND
                and self.walls[ny][nx] != opp
                and self.masons[ny][nx] == 0
            ):
                acts.append({"type": MOVE, "dir": d})
            if d in CARDINAL_DIRS:
                if (
                    self.structures[ny][nx] != CASTLE
                    and self.walls[ny][nx] == 0
                    and self.masons[ny][nx] == 0
                ):
                    acts.append({"type": BUILD, "dir": d})
                if self.walls[ny][nx] != 0:
                    acts.append({"type": DESTROY, "dir": d})
        return acts

    def step(self, actions: Optional[Sequence[Dict[str, int]]]) -> Dict:
        """Advance the game by 1 turn for the active team.

        Applies actions in the exact order specified by de-bai-vi.pdf:
            STAY -> DESTROY -> BUILD -> MOVE
        Then updates territories and increments `self.turn`.
        """
        if self.is_finished():
            raise RuntimeError("Game is already finished")

        team = self.active_team()
        opp = TEAM_2 if team == TEAM_1 else TEAM_1
        sign = 1 if team == TEAM_1 else -1

        mason_positions = self.get_masons(team)
        n_masons = len(mason_positions)

        # Normalize actions; if missing or wrong length, all masons STAY.
        parsed: List[Tuple[int, int]] = []
        if actions is None or len(actions) != n_masons:
            parsed = [(STAY, 0)] * n_masons
        else:
            for a in actions:
                if not isinstance(a, dict):
                    parsed.append((STAY, 0))
                    continue
                atype = a.get("type", STAY)
                adir = a.get("dir", 0)
                if atype not in (STAY, MOVE, BUILD, DESTROY) or not (
                    isinstance(adir, int) and 0 <= adir <= 8
                ):
                    parsed.append((STAY, 0))
                else:
                    parsed.append((atype, adir))

        # Snapshot of mason positions from previous turn (for BUILD and MOVE checks)
        prev_masons = [row[:] for row in self.masons]

        succeeded = [False] * n_masons

        # 1. STAY
        for i, (atype, adir) in enumerate(parsed):
            if atype == STAY:
                succeeded[i] = adir == 0

        # 2. DESTROY (4 cardinal directions, target must have a wall)
        for i, (atype, adir) in enumerate(parsed):
            if atype != DESTROY:
                continue
            if adir not in CARDINAL_DIRS:
                continue
            x, y = mason_positions[i]
            nx, ny = x + DIRS[adir][0], y + DIRS[adir][1]
            if not self.in_bounds(nx, ny):
                continue
            if self.walls[ny][nx] != 0:
                self.walls[ny][nx] = 0
                succeeded[i] = True

        # 3. BUILD (4 cardinal directions; not on Castle, existing wall, or mason)
        for i, (atype, adir) in enumerate(parsed):
            if atype != BUILD:
                continue
            if adir not in CARDINAL_DIRS:
                continue
            x, y = mason_positions[i]
            nx, ny = x + DIRS[adir][0], y + DIRS[adir][1]
            if not self.in_bounds(nx, ny):
                continue
            if (
                self.structures[ny][nx] != CASTLE
                and self.walls[ny][nx] == 0
                and prev_masons[ny][nx] == 0
            ):
                self.walls[ny][nx] = team
                succeeded[i] = True

        # 4. MOVE (8 directions; not into Pond, opponent wall, or prev-turn mason)
        #    If 2+ masons target the same cell, NONE of them move.
        move_targets: Dict[Tuple[int, int], List[int]] = {}
        for i, (atype, adir) in enumerate(parsed):
            if atype != MOVE:
                continue
            if not (1 <= adir <= 8):
                continue
            x, y = mason_positions[i]
            nx, ny = x + DIRS[adir][0], y + DIRS[adir][1]
            if not self.in_bounds(nx, ny):
                continue
            if (
                self.structures[ny][nx] == POND
                or self.walls[ny][nx] == opp
                or prev_masons[ny][nx] != 0
            ):
                continue
            move_targets.setdefault((nx, ny), []).append(i)

        for (nx, ny), indices in move_targets.items():
            if len(indices) == 1:
                i = indices[0]
                ox, oy = mason_positions[i]
                mason_id = (i + 1) * sign
                self.masons[oy][ox] = 0
                self.masons[ny][nx] = mason_id
                succeeded[i] = True

        # 5. Update territories
        self.update_territories()

        # 6. Advance turn counter & record log
        self.turn += 1
        entry = {
            "turn": self.turn,
            "team": team,
            "actions": [
                {"type": t, "dir": d, "succeeded": s}
                for (t, d), s in zip(parsed, succeeded)
            ],
        }
        self.logs.append(entry)
        return entry

    def compute_closed_territories(self, team: int) -> List[List[bool]]:
        """Compute closed territories (Vùng bao) for `team`.

        Walls of `team` connect in 8 directions, so outside air flood-fills in
        4 cardinal directions from all non-`team`-wall border cells.
        Any cell that is neither a wall of `team` nor reachable from the border
        is inside a closed enclosure of `team`.
        """
        w, h = self.width, self.height
        walls = self.walls
        visited = [[False] * w for _ in range(h)]
        q: deque[Tuple[int, int]] = deque()

        # Seed all border cells that are not walls of `team`
        for x in range(w):
            if walls[0][x] != team and not visited[0][x]:
                visited[0][x] = True
                q.append((x, 0))
            if walls[h - 1][x] != team and not visited[h - 1][x]:
                visited[h - 1][x] = True
                q.append((x, h - 1))
        for y in range(h):
            if walls[y][0] != team and not visited[y][0]:
                visited[y][0] = True
                q.append((0, y))
            if walls[y][w - 1] != team and not visited[y][w - 1]:
                visited[y][w - 1] = True
                q.append((w - 1, y))

        # 4-directional BFS
        while q:
            cx, cy = q.popleft()
            for dx, dy in CARDINAL_DELTAS:
                nx, ny = cx + dx, cy + dy
                if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                    if walls[ny][nx] != team:
                        visited[ny][nx] = True
                        q.append((nx, ny))

        closed = [[False] * w for _ in range(h)]
        for y in range(h):
            for x in range(w):
                if walls[y][x] != team and not visited[y][x]:
                    closed[y][x] = True
        return closed

    def update_territories(self) -> None:
        """Update `self.territories` based on current walls and previous territories.

        Rules (de-bai-vi.pdf):
        - Cells inside `team`'s closed region become `team`'s territory (even if
          they contain opponent's wall, opponent's closed territory, Castle, or Pond).
        - Own wall is never own territory.
        - Previously owned territory not currently enclosed remains open territory
          UNLESS it is now own wall, opponent wall, or opponent's closed territory.
        """
        closed_1 = self.compute_closed_territories(TEAM_1)
        closed_2 = self.compute_closed_territories(TEAM_2)

        w, h = self.width, self.height
        walls = self.walls
        prev = self.territories
        new_terr = [[0] * w for _ in range(h)]

        for y in range(h):
            for x in range(w):
                wall = walls[y][x]
                mask = 0

                # Team 1
                if closed_1[y][x]:
                    mask |= 1
                elif (prev[y][x] & 1) and wall == 0 and not closed_2[y][x]:
                    mask |= 1

                # Team 2
                if closed_2[y][x]:
                    mask |= 2
                elif (prev[y][x] & 2) and wall == 0 and not closed_1[y][x]:
                    mask |= 2

                new_terr[y][x] = mask

        self.territories = new_terr

    def get_score_breakdown(self, team: int) -> ScoreBreakdown:
        """Return ScoreBreakdown(wall, territory, castle) for `team`."""
        bit = 1 if team == TEAM_1 else 2
        w_cnt = 0
        t_cnt = 0
        c_cnt = 0
        for y in range(self.height):
            for x in range(self.width):
                if self.walls[y][x] == team:
                    w_cnt += 1
                if self.territories[y][x] & bit:
                    t_cnt += 1
                    if self.structures[y][x] == CASTLE:
                        c_cnt += 1
        return ScoreBreakdown(
            wall=w_cnt * self.bonus["wall"],
            territory=t_cnt * self.bonus["territory"],
            castle=c_cnt * self.bonus["castle"],
        )

    def get_scores(self) -> Tuple[int, int]:
        """Return (team1_total_score, team2_total_score)."""
        return (
            self.get_score_breakdown(TEAM_1).total,
            self.get_score_breakdown(TEAM_2).total,
        )

    def get_winner(self) -> int:
        """Return 1, 2, or 0 (tie) according to tie-break rules:
        total -> castle -> territory -> 0.
        """
        s1 = self.get_score_breakdown(TEAM_1)
        s2 = self.get_score_breakdown(TEAM_2)
        k1 = (s1.total, s1.castle, s1.territory)
        k2 = (s2.total, s2.castle, s2.territory)
        if k1 > k2:
            return TEAM_1
        if k2 > k1:
            return TEAM_2
        return 0

    def get_board_for_team(self, team: int) -> Dict:
        """Return API-compatible `board` dict from `team`'s perspective."""
        if team == TEAM_1:
            return {
                "width": self.width,
                "height": self.height,
                "mason": len(self.get_masons(TEAM_1)),
                "structures": [row[:] for row in self.structures],
                "masons": [row[:] for row in self.masons],
                "walls": [row[:] for row in self.walls],
                "territories": [row[:] for row in self.territories],
            }

        # Team 2 perspective: flip mason signs, swap walls 1<->2, swap territory bits 1<->2
        swap_wall = {0: 0, 1: 2, 2: 1}
        swap_terr = {0: 0, 1: 2, 2: 1, 3: 3}
        return {
            "width": self.width,
            "height": self.height,
            "mason": len(self.get_masons(TEAM_2)),
            "structures": [row[:] for row in self.structures],
            "masons": [[-v for v in row] for row in self.masons],
            "walls": [[swap_wall[v] for v in row] for row in self.walls],
            "territories": [[swap_terr[v] for v in row] for row in self.territories],
        }

    def get_game_info_for_team(self, team: int) -> Dict:
        """Return API-compatible `game` dict from `team`'s perspective."""
        return {
            "id": 0,
            "turns": self.turns,
            "turnSeconds": 10,
            "bonus": dict(self.bonus),
            "first": self.first_team == team,
        }

    def render_ascii(self) -> str:
        """Return a human-readable ASCII representation of the board."""
        lines = [f"Turn {self.turn}/{self.turns} | Scores: T1={self.get_scores()[0]}, T2={self.get_scores()[1]}"]
        for y in range(self.height):
            cells = []
            for x in range(self.width):
                m = self.masons[y][x]
                w = self.walls[y][x]
                t = self.territories[y][x]
                s = self.structures[y][x]
                if m > 0:
                    ch = f"A{m}"
                elif m < 0:
                    ch = f"B{-m}"
                elif w == 1:
                    ch = "##"
                elif w == 2:
                    ch = "@@"
                elif s == CASTLE:
                    ch = f"C{t}" if t else "CC"
                elif s == POND:
                    ch = f"~{t}" if t else "~~"
                elif t == 1:
                    ch = ".."
                elif t == 2:
                    ch = "::"
                elif t == 3:
                    ch = "++"
                else:
                    ch = "  "
                cells.append(ch)
            lines.append("|" + "|".join(cells) + "|")
        return "\n".join(lines)


def run_match(
    sim: WallWarSimulator,
    bot1: Callable[[Dict, Dict], List[Dict[str, int]]],
    bot2: Callable[[Dict, Dict], List[Dict[str, int]]],
) -> WallWarSimulator:
    """Run a full offline game between `bot1` (Team 1) and `bot2` (Team 2).

    Each bot has signature `decide(game_info, board) -> list[{"type", "dir"}]`,
    matching the official template's `strategy.decide`.
    """
    info1 = sim.get_game_info_for_team(TEAM_1)
    info2 = sim.get_game_info_for_team(TEAM_2)
    while not sim.is_finished():
        team = sim.active_team()
        if team == TEAM_1:
            actions = bot1(info1, sim.get_board_for_team(TEAM_1))
        else:
            actions = bot2(info2, sim.get_board_for_team(TEAM_2))
        sim.step(actions)
    return sim


def compare_two_game_match(sim1: WallWarSimulator, sim2: WallWarSimulator) -> int:
    """Determine overall winner across 2 games (Team 1 vs Team 2) per de-bai-vi.pdf.

    Returns 1 (Team 1 wins), 2 (Team 2 wins), or 0 (exact tie).
    """
    s1_a, s1_b = sim1.get_score_breakdown(TEAM_1), sim2.get_score_breakdown(TEAM_1)
    s2_a, s2_b = sim1.get_score_breakdown(TEAM_2), sim2.get_score_breakdown(TEAM_2)

    k1 = (s1_a.total + s1_b.total, s1_a.castle + s1_b.castle, s1_a.territory + s1_b.territory)
    k2 = (s2_a.total + s2_b.total, s2_a.castle + s2_b.castle, s2_a.territory + s2_b.territory)
    if k1 > k2:
        return TEAM_1
    if k2 > k1:
        return TEAM_2
    return 0
