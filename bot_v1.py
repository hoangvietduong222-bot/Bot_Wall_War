"""Bot WallWar - Bot v1 (Baseline ổn định).

Chiến thuật:
- Đảm bảo 100% nước đi hợp lệ, không va chạm giữa các thợ, giới hạn thời gian < 1.5s/lượt.
- Ưu tiên bao các Lâu đài gần nhất (kể cả cụm Lâu đài kề nhau) bằng vòng tường 8 hướng tối ưu.
- Tối ưu tỷ lệ điểm/lượt dựa trên hệ số (w_W, w_T, w_C) của từng trận.
- Tính chính xác điểm thưởng tức thời khi hoàn thành vùng bao (BFS 4 hướng trên biên).
"""

from __future__ import annotations

from collections import deque
import time

from model import BUILD, CASTLE, DESTROY, DIRS, MOVE, POND, STAY, my_masons
from rules import valid_actions

CARDINAL_DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))
ALL_8_DELTAS = (
    (-1, -1), (0, -1), (1, -1),
    (-1, 0),           (1, 0),
    (-1, 1),  (0, 1),  (1, 1),
)
TIME_LIMIT_SEC = 1.5  # Giới hạn an toàn (yêu cầu <= 2.0s/lượt)


def _compute_closed_territory(w: int, h: int, walls, team_wall: int):
    """BFS 4 hướng từ mép sân để tìm các ô nằm trong vùng bao 8 hướng của `team_wall`."""
    visited = [[False] * w for _ in range(h)]
    q = deque()

    for x in range(w):
        if walls[0][x] != team_wall and not visited[0][x]:
            visited[0][x] = True
            q.append((x, 0))
        if walls[h - 1][x] != team_wall and not visited[h - 1][x]:
            visited[h - 1][x] = True
            q.append((x, h - 1))
    for y in range(h):
        if walls[y][0] != team_wall and not visited[y][0]:
            visited[y][0] = True
            q.append((0, y))
        if walls[y][w - 1] != team_wall and not visited[y][w - 1]:
            visited[y][w - 1] = True
            q.append((w - 1, y))

    while q:
        cx, cy = q.popleft()
        for dx, dy in CARDINAL_DELTAS:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                if walls[ny][nx] != team_wall:
                    visited[ny][nx] = True
                    q.append((nx, ny))

    return visited


def _enclosure_gain_if_build(board, bx: int, by: int, w_T: int, w_C: int) -> int:
    """Tính điểm Lãnh thổ + Lâu đài tăng thêm ngay lập tức nếu xây tường mình tại (bx, by)."""
    w, h = board["width"], board["height"]
    walls = board["walls"]
    terr = board["territories"]
    st = board["structures"]

    old_val = walls[by][bx]
    walls[by][bx] = 1
    visited = _compute_closed_territory(w, h, walls, 1)
    walls[by][bx] = old_val

    gain = 0
    for y in range(h):
        vis_row = visited[y]
        w_row = walls[y]
        t_row = terr[y]
        s_row = st[y]
        for x in range(w):
            if not vis_row[x] and w_row[x] != 1 and (t_row[x] & 1) == 0:
                gain += w_T
                if s_row[x] == CASTLE:
                    gain += w_C
    return gain


def _find_castle_rings(board):
    """Tìm các cụm Lâu đài chưa thuộc lãnh thổ mình và có thể bao kín được.

    Trả về danh sách tuple: (castle_cells, ring_cells)
    trong đó `ring_cells` là tập các ô cần đặt tường (kề cạnh 4 hướng với cụm Lâu đài).
    """
    w, h = board["width"], board["height"]
    st = board["structures"]
    terr = board["territories"]

    seen = [[False] * w for _ in range(h)]
    clusters = []

    for y in range(h):
        for x in range(w):
            if st[y][x] == CASTLE and not seen[y][x]:
                # BFS gom cụm lâu đài kề cạnh 4 hướng
                q = deque([(x, y)])
                seen[y][x] = True
                cells = []
                touches_edge = False
                while q:
                    cx, cy = q.popleft()
                    cells.append((cx, cy))
                    if cx == 0 or cx == w - 1 or cy == 0 or cy == h - 1:
                        touches_edge = True
                    for dx, dy in CARDINAL_DELTAS:
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and not seen[ny][nx] and st[ny][nx] == CASTLE:
                            seen[ny][nx] = True
                            q.append((nx, ny))

                if touches_edge:
                    continue  # Lâu đài ở mép sân không thể bao kín

                # Chỉ xét cụm còn ít nhất 1 lâu đài chưa thuộc lãnh thổ mình
                uncaptured = [c for c in cells if (terr[c[1]][c[0]] & 1) == 0]
                if not uncaptured:
                    continue

                # Vòng tường bao tối thiểu: các ô không phải Lâu đài kề cạnh 4 hướng với cụm
                ring = set()
                for cx, cy in cells:
                    for dx, dy in CARDINAL_DELTAS:
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and st[ny][nx] != CASTLE:
                            ring.add((nx, ny))
                if ring:
                    clusters.append((uncaptured, ring))

    return clusters


def _bfs_dist_map(board, targets):
    """BFS 8 hướng từ tập ô đích `targets` để tính khoảng cách di chuyển gần nhất.

    Tránh Ao; đi qua ô tường đối thủ tính chi phí +2 (cần phá rồi đi).
    """
    w, h = board["width"], board["height"]
    st = board["structures"]
    walls = board["walls"]
    INF = 10**9
    dist = [[INF] * w for _ in range(h)]
    q = deque()

    # Để xây/phá ô đích t, thợ cần đứng ở 1 trong 4 ô kề cạnh của t
    for tx, ty in targets:
        for dx, dy in CARDINAL_DELTAS:
            sx, sy = tx + dx, ty + dy
            if 0 <= sx < w and 0 <= sy < h and st[sy][sx] != POND:
                cost = 0 if walls[sy][sx] != 2 else 1
                if cost < dist[sy][sx]:
                    dist[sy][sx] = cost
                    q.append((sx, sy))

    while q:
        cx, cy = q.popleft()
        cd = dist[cy][cx]
        for dx, dy in ALL_8_DELTAS:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and st[ny][nx] != POND:
                step_cost = 1 if walls[ny][nx] != 2 else 2
                nd = cd + step_cost
                if nd < dist[ny][nx]:
                    dist[ny][nx] = nd
                    q.append((nx, ny))
    return dist


def _assign_targets(board, masons, clusters, w_W: int, w_T: int, w_C: int):
    """Gán mục tiêu cụm Lâu đài tối ưu tỷ lệ điểm/lượt cho từng thợ."""
    walls = board["walls"]
    assignments = [None] * len(masons)
    if not clusters:
        return assignments

    # Tính thông tin cho từng cụm
    cluster_info = []
    for uncaptured, ring in clusters:
        missing = [c for c in ring if walls[c[1]][c[0]] != 1]
        if not missing:
            continue
        enemy_on_ring = sum(1 for c in missing if walls[c[1]][c[0]] == 2)
        gain = len(uncaptured) * (w_C + w_T) + len(missing) * w_W
        # Chi phí xây tường: mỗi ô trống ~1.5 lượt, mỗi ô tường địch ~2.5 lượt (phá + xây)
        work_turns = (len(missing) - enemy_on_ring) * 1.5 + enemy_on_ring * 2.5
        dist_map = _bfs_dist_map(board, missing)
        cluster_info.append((uncaptured, set(missing), gain, work_turns, dist_map))

    if not cluster_info:
        return assignments

    # Ưu tiên gán cụm có điểm/lượt cao nhất cho thợ gần nhất
    used_clusters = set()
    for _ in range(len(masons)):
        best = None
        for mi, (mx, my) in enumerate(masons):
            if assignments[mi] is not None:
                continue
            for ci, (uncap, missing, gain, work_turns, dmap) in enumerate(cluster_info):
                d = dmap[my][mx]
                if d >= 10**8:
                    continue
                # Giảm nhẹ ưu tiên nếu đã có thợ khác nhận cụm này (trừ khi cụm lớn)
                penalty = 0.55 if ci in used_clusters else 1.0
                rate = (gain / max(1.0, d + work_turns)) * penalty
                if best is None or rate > best[0]:
                    best = (rate, mi, ci)
        if best is None:
            break
        _, mi, ci = best
        assignments[mi] = cluster_info[ci]
        used_clusters.add(ci)

    return assignments


def _count_adjacent_own_walls(board, x: int, y: int) -> int:
    w, h = board["width"], board["height"]
    walls = board["walls"]
    cnt = 0
    for dx, dy in ALL_8_DELTAS:
        nx, ny = x + dx, y + dy
        if 0 <= nx < w and 0 <= ny < h and walls[ny][nx] == 1:
            cnt += 1
    return cnt


def decide(game, board):
    """Hàm ra quyết định cho Bot v1.

    Đảm bảo:
    - Trả về đúng `len(my_masons(board))` hành động hợp lệ.
    - Không vượt quá TIME_LIMIT_SEC (1.5s < 2.0s).
    """
    t0 = time.perf_counter()
    masons = my_masons(board)
    n = len(masons)
    if n == 0:
        return []

    bonus = game.get("bonus") or {}
    w_W = bonus.get("wall", 10)
    w_T = bonus.get("territory", 30)
    w_C = bonus.get("castle", 100)

    walls = board["walls"]
    terr = board["territories"]
    w, h = board["width"], board["height"]

    # Tìm các cụm Lâu đài có thể bao và gán cho thợ theo tỷ lệ điểm/lượt
    clusters = _find_castle_rings(board)
    assignments = _assign_targets(board, masons, clusters, w_W, w_T, w_C)

    # Nếu không có mục tiêu Lâu đài, chuẩn bị dist_map tới các ô biên tường của mình để mở rộng
    fallback_dmap = None
    if any(a is None for a in assignments):
        expand_targets = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if walls[y][x] == 0 and (terr[y][x] & 1) == 0 and board["structures"][y][x] != CASTLE:
                    if _count_adjacent_own_walls(board, x, y) > 0:
                        expand_targets.append((x, y))
        if expand_targets:
            fallback_dmap = _bfs_dist_map(board, expand_targets)

    reserved_moves = set()     # Tránh 2 thợ cùng đi vào 1 ô
    reserved_builds = set()    # Tránh 2 thợ cùng xây 1 ô
    reserved_destroys = set()  # Tránh 2 thợ cùng phá 1 ô
    actions = [{"type": STAY, "dir": 0} for _ in range(n)]

    for i, (x, y) in enumerate(masons):
        if time.perf_counter() - t0 > TIME_LIMIT_SEC:
            break  # Hết thời gian dự phòng -> các thợ còn lại STAY an toàn

        cands = valid_actions(board, x, y)
        target_info = assignments[i]
        target_missing = target_info[1] if target_info is not None else set()
        target_gain = target_info[2] if target_info is not None else 0
        target_dmap = target_info[4] if target_info is not None else fallback_dmap

        cur_dist = target_dmap[y][x] if target_dmap is not None else 10**9

        best_act = {"type": STAY, "dir": 0}
        best_score = -1e9

        for a in cands:
            atype, adir = a["type"], a["dir"]
            nx, ny = x + DIRS[adir][0], y + DIRS[adir][1]

            if atype == STAY:
                score = -0.01

            elif atype == BUILD:
                if (nx, ny) in reserved_builds:
                    continue
                score = float(w_W)
                # Trừ điểm nếu xây đè lên lãnh thổ mở của chính mình
                if terr[ny][nx] & 1:
                    score -= float(w_T) * 1.1
                # Điểm thưởng tức thời nếu hoàn thành vùng bao
                if time.perf_counter() - t0 < TIME_LIMIT_SEC:
                    enc_gain = _enclosure_gain_if_build(board, nx, ny, w_T, w_C)
                    score += float(enc_gain) * 1.5
                # Ưu tiên cao nếu ô này thuộc vòng bao Lâu đài mục tiêu
                if (nx, ny) in target_missing:
                    ring_bonus = target_gain / max(1.0, len(target_missing))
                    score += ring_bonus * 0.9 + w_W * 0.5
                # Khuyến khích nối tiếp tường đã có để tạo vòng kín
                adj_w = _count_adjacent_own_walls(board, nx, ny)
                if adj_w >= 2:
                    score += w_T * 0.25
                elif adj_w == 1:
                    score += w_T * 0.1
                # Giảm nhẹ ưu tiên xây ngay mép sân (không bao được đất ở mép)
                if nx == 0 or nx == w - 1 or ny == 0 or ny == h - 1:
                    score -= w_W * 0.2

            elif atype == DESTROY:
                if walls[ny][nx] == 1 or (nx, ny) in reserved_destroys:
                    continue  # Không tự phá tường của mình hoặc phá trùng ô thợ khác đã chọn
                # Phá tường đối thủ
                score = float(w_W) * 0.85
                if (nx, ny) in target_missing:
                    ring_bonus = target_gain / max(1.0, len(target_missing))
                    score += ring_bonus * 0.85
                elif terr[ny][nx] & 2:
                    score += float(w_T) * 0.2

            elif atype == MOVE:
                if (nx, ny) in reserved_moves:
                    continue
                score = 0.0
                if target_dmap is not None:
                    nd = target_dmap[ny][nx]
                    if nd < 10**8 and cur_dist < 10**8:
                        # Khuyến khích tiến gần hơn tới mục tiêu (tỷ lệ với giá trị mục tiêu)
                        step_weight = (
                            (target_gain / max(1.0, len(target_missing) + cur_dist))
                            if target_info is not None
                            else max(w_W, w_T) * 0.3
                        )
                        score += (cur_dist - nd) * step_weight * 0.75
                        if nd == 0:
                            score += step_weight * 0.25
                # Tránh di chuyển vô ích ra mép nếu không có mục tiêu
                if nx == 0 or nx == w - 1 or ny == 0 or ny == h - 1:
                    score -= 0.5

            if score > best_score:
                best_score = score
                best_act = a

        actions[i] = best_act
        if best_act["type"] == MOVE:
            d = best_act["dir"]
            reserved_moves.add((x + DIRS[d][0], y + DIRS[d][1]))
        elif best_act["type"] == BUILD:
            d = best_act["dir"]
            reserved_builds.add((x + DIRS[d][0], y + DIRS[d][1]))
        elif best_act["type"] == DESTROY:
            d = best_act["dir"]
            reserved_destroys.add((x + DIRS[d][0], y + DIRS[d][1]))

    return actions
