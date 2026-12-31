"""Bot WallWar - Bot v2 (Nâng cấp AI).

Các nâng cấp so với Bot v1:
1. Heuristic động theo giai đoạn (Đầu - Giữa - Cuối ván):
   - Đầu ván: ưu tiên chiếm nhanh các cụm Lâu đài giá trị cao.
   - Giữa ván: cân bằng chiếm Lâu đài, mở rộng vùng bao lớn và phá tường địch.
   - Cuối ván: chuyển sang tối đa hóa điểm tức thời (xây tường + đóng vùng ngay + phá tường địch).
2. Phối hợp nhiều thợ trong cùng 1 lượt (Joint Coordination):
   - Tận dụng thứ tự Phá -> Xây: 1 thợ phá tường địch tại ô mục tiêu, thợ khác xây tường mình ngay trong cùng lượt.
   - Cập nhật trạng thái tường ảo theo chuỗi để 2+ thợ cùng hợp lực đóng kín vùng bao trong 1 lượt.
3. Phá tường đối thủ chiến thuật (Disruption):
   - Phát hiện tường đối thủ đang bao quanh Lâu đài (sắp đóng vùng) để ưu tiên phá, làm chậm đối thủ.
4. Beam Search tổ hợp hành động toàn đội (Joint Beam Search):
   - Giữ top-K ứng viên mỗi thợ và tìm kiếm chùm (beam width = 6) trên trạng thái tường ảo để chọn tổ hợp hành động tốt nhất cho cả đội.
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
TIME_LIMIT_SEC = 1.5  # Giới hạn an toàn (< 2.0s/lượt)


def _compute_outside_mask(w: int, h: int, walls, team_wall: int):
    """BFS 4 hướng từ mép sân; trả về ma trận bool `visited` (True = bên ngoài vùng bao)."""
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


def _enclosure_gain_with_walls(board, walls, w_T: int, w_C: int) -> int:
    """Tính điểm Lãnh thổ + Lâu đài mới tăng thêm so với `board['territories']` với ma trận `walls`."""
    w, h = board["width"], board["height"]
    terr = board["territories"]
    st = board["structures"]
    visited = _compute_outside_mask(w, h, walls, 1)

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
    """Tìm tất cả cụm Lâu đài có thể bao kín được (không chạm mép sân)."""
    w, h = board["width"], board["height"]
    st = board["structures"]
    terr = board["territories"]

    seen = [[False] * w for _ in range(h)]
    clusters = []

    for y in range(h):
        for x in range(w):
            if st[y][x] == CASTLE and not seen[y][x]:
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
                    continue

                ring = set()
                for cx, cy in cells:
                    for dx, dy in CARDINAL_DELTAS:
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < w and 0 <= ny < h and st[ny][nx] != CASTLE:
                            ring.add((nx, ny))
                if ring:
                    uncap_me = [c for c in cells if (terr[c[1]][c[0]] & 1) == 0]
                    uncap_opp = [c for c in cells if (terr[c[1]][c[0]] & 2) == 0]
                    clusters.append((cells, uncap_me, uncap_opp, ring))
    return clusters


def _find_critical_enemy_walls(board, clusters):
    """Tìm các ô tường địch đang gần đóng kín một cụm Lâu đài (địch còn thiếu 1..2 tường)."""
    walls = board["walls"]
    critical = {}  # (x, y) -> priority_weight
    for cells, _uncap_me, uncap_opp, ring in clusters:
        if not uncap_opp:
            continue
        enemy_walls = [c for c in ring if walls[c[1]][c[0]] == 2]
        missing_for_opp = len(ring) - len(enemy_walls)
        if missing_for_opp == 1 and enemy_walls:
            weight = float(len(uncap_opp))
            for ew in enemy_walls:
                critical[ew] = max(critical.get(ew, 0.0), weight)
    return critical


def _bfs_dist_map(board, targets):
    """BFS 8 hướng từ tập ô đích `targets` tới các ô kề cạnh (tránh Ao)."""
    w, h = board["width"], board["height"]
    st = board["structures"]
    walls = board["walls"]
    INF = 10**9
    dist = [[INF] * w for _ in range(h)]
    q = deque()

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


def _estimate_game_phase(game, board, turn=None) -> float:
    """Tính tiến độ ván đấu trong [0.0, 1.0] (0=đầu ván, 1=cuối ván).

    Ưu tiên dùng `turn` thực tế từ server; chỉ ước lượng theo số tường khi không có `turn`.
    """
    turns = max(1, game.get("turns", 100))
    if turn is not None:
        return min(1.0, max(0.0, float(turn) / turns))
    n_masons = max(1, board.get("mason", 2))
    walls = board["walls"]
    total_walls = sum(1 for row in walls for v in row if v != 0)
    # Mỗi lượt cả 2 đội xây trung bình ~0.45 * n_masons tường
    est_turns = total_walls / max(1.0, 0.45 * n_masons)
    return min(1.0, est_turns / turns)


def _count_adjacent_own_walls(board, walls, x: int, y: int) -> int:
    w, h = board["width"], board["height"]
    cnt = 0
    for dx, dy in ALL_8_DELTAS:
        nx, ny = x + dx, y + dy
        if 0 <= nx < w and 0 <= ny < h and walls[ny][nx] == 1:
            cnt += 1
    return cnt


def _assign_targets(board, masons, clusters, w_W: int, w_T: int, w_C: int, phase: float):
    """Gán mục tiêu cụm Lâu đài cho từng thợ, điều chỉnh theo giai đoạn ván."""
    walls = board["walls"]
    assignments = [None] * len(masons)
    if not clusters:
        return assignments

    cluster_info = []
    for _cells, uncap_me, _uncap_opp, ring in clusters:
        if not uncap_me:
            continue
        missing = [c for c in ring if walls[c[1]][c[0]] != 1]
        if not missing:
            continue
        enemy_on_ring = sum(1 for c in missing if walls[c[1]][c[0]] == 2)
        gain = len(uncap_me) * (w_C + w_T) + len(missing) * w_W
        work_turns = (len(missing) - enemy_on_ring) * 1.4 + enemy_on_ring * 2.4
        dist_map = _bfs_dist_map(board, missing)
        cluster_info.append((uncap_me, set(missing), gain, work_turns, dist_map))

    if not cluster_info:
        return assignments

    # Đầu ván ưu tiên mạnh Lâu đài; cuối ván giảm nhẹ ưu tiên nếu phải đi quá xa
    max_dist_allowed = 10**8 if phase < 0.88 else 8
    used_clusters = set()
    for _ in range(len(masons)):
        best = None
        for mi, (mx, my) in enumerate(masons):
            if assignments[mi] is not None:
                continue
            for ci, (uncap, missing, gain, work_turns, dmap) in enumerate(cluster_info):
                d = dmap[my][mx]
                if d > max_dist_allowed:
                    continue
                # Trải đều thợ ra các cụm Lâu đài khác nhau để chiếm diện tích rộng hơn
                penalty = 0.45 if ci in used_clusters else 1.0
                rate = (gain / max(1.0, d + work_turns)) * penalty
                if best is None or rate > best[0]:
                    best = (rate, mi, ci)
        if best is None:
            break
        _, mi, ci = best
        assignments[mi] = cluster_info[ci]
        used_clusters.add(ci)

    return assignments


def _sanitize_actions(board, masons, actions):
    """Đảm bảo 100% đầu ra đúng định dạng API (đúng số thợ, type 0..3, dir 0..8)."""
    n = len(masons)
    if not isinstance(actions, list) or len(actions) != n:
        return [{"type": STAY, "dir": 0} for _ in range(n)]
    clean = []
    for a in actions:
        if isinstance(a, dict):
            t = a.get("type", STAY)
            d = a.get("dir", 0)
            if t in (STAY, MOVE, BUILD, DESTROY) and isinstance(d, int) and 0 <= d <= 8:
                clean.append({"type": t, "dir": d})
                continue
        clean.append({"type": STAY, "dir": 0})
    return clean


def decide(game, board, time_limit=None, turn=None):
    """Hàm ra quyết định cho Bot v2 (Beam Search phối hợp đa thợ + Heuristic động).

    - Hỗ trợ `time_limit` (giây) từ runner để tự ngắt kịp safety margin 500ms.
    - Hỗ trợ `turn` thực tế từ server để tính chính xác giai đoạn ván đấu.
    - Bọc phòng thủ chống ngoại lệ và chuẩn hóa 100% hành động trước khi trả về.
    """
    t0 = time.perf_counter()
    budget = TIME_LIMIT_SEC if time_limit is None else max(0.05, min(TIME_LIMIT_SEC, float(time_limit)))
    masons = my_masons(board)
    n = len(masons)
    if n == 0:
        return []
    try:
        acts = _decide_core(game, board, masons, t0, budget, turn=turn)
        return _sanitize_actions(board, masons, acts)
    except Exception:
        return [{"type": STAY, "dir": 0} for _ in range(n)]


def _decide_core(game, board, masons, t0, budget, turn=None):
    n = len(masons)

    bonus = game.get("bonus") or {}
    w_W = bonus.get("wall", 10)
    w_T = bonus.get("territory", 30)
    w_C = bonus.get("castle", 100)

    walls = board["walls"]
    terr = board["territories"]
    st = board["structures"]
    w, h = board["width"], board["height"]

    phase = _estimate_game_phase(game, board, turn=turn)
    # Trọng số động theo giai đoạn: cuối ván tăng nhẹ ưu tiên điểm tức thời
    immediate_mult = 1.0 + 0.25 * phase
    move_mult = 1.0 - 0.15 * phase

    clusters = _find_castle_rings(board)
    critical_enemy = _find_critical_enemy_walls(board, clusters)
    assignments = _assign_targets(board, masons, clusters, w_W, w_T, w_C, phase)

    # Bản đồ khoảng cách dự phòng để mở rộng vùng bao quanh tường sẵn có
    fallback_dmap = None
    if any(a is None for a in assignments):
        expand_targets = []
        for y in range(1, h - 1):
            for x in range(1, w - 1):
                if walls[y][x] == 0 and (terr[y][x] & 1) == 0 and st[y][x] != CASTLE:
                    if _count_adjacent_own_walls(board, walls, x, y) > 0:
                        expand_targets.append((x, y))
        if expand_targets:
            fallback_dmap = _bfs_dist_map(board, expand_targets)

    # Phát hiện cặp phối hợp Phá -> Xây trong cùng 1 lượt:
    # Nếu ô (tx, ty) đang có tường địch (walls == 2) và có >= 2 thợ kề cạnh,
    # thợ 1 có thể DESTROY (tx, ty) và thợ 2 có thể BUILD (tx, ty) ngay cùng lượt!
    enemy_adj_masons = {}
    for i, (mx, my) in enumerate(masons):
        for d in (2, 4, 6, 8):
            nx, ny = mx + DIRS[d][0], my + DIRS[d][1]
            if 0 <= nx < w and 0 <= ny < h and walls[ny][nx] == 2 and st[ny][nx] != CASTLE:
                enemy_adj_masons.setdefault((nx, ny), []).append((i, d))

    # Bước 1: Chấm điểm nhanh từng hành động đơn lẻ của từng thợ để chọn top-K ứng viên
    TOP_K = 4
    per_mason_cands = []
    for i, (x, y) in enumerate(masons):
        cands = list(valid_actions(board, x, y))
        # Bổ sung ứng viên BUILD đặc biệt nếu có thợ khác kề cạnh cùng ô tường địch (phối hợp Phá -> Xây)
        for d in (2, 4, 6, 8):
            nx, ny = x + DIRS[d][0], y + DIRS[d][1]
            if (nx, ny) in enemy_adj_masons and len(enemy_adj_masons[(nx, ny)]) >= 2:
                if board["masons"][ny][nx] == 0:
                    cands.append({"type": BUILD, "dir": d, "_combo": True})

        target_info = assignments[i]
        target_missing = target_info[1] if target_info is not None else set()
        target_gain = target_info[2] if target_info is not None else 0
        target_dmap = target_info[4] if target_info is not None else fallback_dmap
        cur_dist = target_dmap[y][x] if target_dmap is not None else 10**9

        scored = []
        for a in cands:
            atype, adir = a["type"], a["dir"]
            nx, ny = x + DIRS[adir][0], y + DIRS[adir][1]
            if atype == STAY:
                sc = -0.05
            elif atype == BUILD:
                sc = float(w_W) * immediate_mult
                if terr[ny][nx] & 1:
                    sc -= float(w_T) * 1.15
                # Tính điểm đóng vùng đơn lẻ ngay ở bước 1 để không bao giờ bị cắt tỉa khỏi TOP_K
                if not a.get("_combo") and time.perf_counter() - t0 < budget * 0.75:
                    old_w = walls[ny][nx]
                    walls[ny][nx] = 1
                    single_enc = _enclosure_gain_with_walls(board, walls, w_T, w_C)
                    walls[ny][nx] = old_w
                    sc += float(single_enc) * 1.65 * immediate_mult
                if (nx, ny) in target_missing:
                    sc += (target_gain / max(1.0, len(target_missing))) * 1.05 + w_W * 0.6
                # Khuyến khích nối cầu giữa các đoạn tường để nhanh chóng khép kín vùng lớn
                adj_w = _count_adjacent_own_walls(board, walls, nx, ny)
                if adj_w >= 2:
                    sc += w_T * 0.45 + w_W * 0.3
                elif adj_w == 1:
                    sc += w_T * 0.15
                if nx == 0 or nx == w - 1 or ny == 0 or ny == h - 1:
                    sc -= w_W * 0.35
            elif atype == DESTROY:
                if walls[ny][nx] == 1:
                    continue
                # Chỉ phá tường địch khi thực sự có lợi (chắn vòng Lâu đài của mình hoặc chặn sát nút)
                sc = float(w_W) * 0.55
                if (nx, ny) in target_missing:
                    sc += (target_gain / max(1.0, len(target_missing))) * 0.85
                elif (nx, ny) in critical_enemy:
                    sc += critical_enemy[(nx, ny)] * (w_C + w_T) * 0.20
            elif atype == MOVE:
                sc = 0.0
                if target_dmap is not None:
                    nd = target_dmap[ny][nx]
                    if nd < 10**8 and cur_dist < 10**8:
                        step_w = (
                            (target_gain / max(1.0, len(target_missing) + cur_dist))
                            if target_info is not None
                            else max(w_W, w_T) * 0.35
                        )
                        sc += (cur_dist - nd) * step_w * 0.8 * move_mult
                        if nd == 0:
                            sc += step_w * 0.3 * move_mult
                if nx == 0 or nx == w - 1 or ny == 0 or ny == h - 1:
                    sc -= 0.5
            else:
                sc = -1e9
            scored.append((sc, a))

        scored.sort(key=lambda item: item[0], reverse=True)
        per_mason_cands.append(scored[:TOP_K])

    # Bước 2: Joint Beam Search trên toàn bộ n thợ (mô phỏng chính xác Phá -> Xây -> Điểm bao vùng)
    BEAM_WIDTH = 6
    # Mỗi trạng thái trong beam: (score, actions_list, destroyed_set, built_set, moved_set, combo_needed)
    beam = [(0.0, [], frozenset(), frozenset(), frozenset(), frozenset())]

    for i in range(n):
        if time.perf_counter() - t0 > budget * 0.85:
            # Hết ngân sách thời gian -> điền nhanh nước tốt nhất không xung đột
            next_beam = []
            for b_score, b_acts, d_set, b_set, m_set, c_need in beam[:1]:
                chosen = {"type": STAY, "dir": 0}
                for _sc, a in per_mason_cands[i]:
                    if a.get("_combo"):
                        continue
                    nx, ny = masons[i][0] + DIRS[a["dir"]][0], masons[i][1] + DIRS[a["dir"]][1]
                    if a["type"] == MOVE and (nx, ny) in m_set:
                        continue
                    if a["type"] == BUILD and (nx, ny) in b_set:
                        continue
                    if a["type"] == DESTROY and (nx, ny) in d_set:
                        continue
                    chosen = {"type": a["type"], "dir": a["dir"]}
                    break
                next_beam.append((b_score, b_acts + [chosen], d_set, b_set, m_set, c_need))
            beam = next_beam
            continue

        x, y = masons[i]
        next_beam = []
        for b_score, b_acts, d_set, b_set, m_set, c_need in beam:
            for sc, a in per_mason_cands[i]:
                atype, adir = a["type"], a["dir"]
                nx, ny = x + DIRS[adir][0], y + DIRS[adir][1]
                nd_set, nb_set, nm_set, nc_need = d_set, b_set, m_set, c_need

                if atype == MOVE:
                    if (nx, ny) in m_set:
                        continue
                    nm_set = m_set | {(nx, ny)}
                elif atype == BUILD:
                    if (nx, ny) in b_set:
                        continue
                    if a.get("_combo"):
                        # Ghi nhận ô cần được thợ khác DESTROY (không phụ thuộc thứ tự index thợ)
                        nc_need = c_need | {(nx, ny)}
                    nb_set = b_set | {(nx, ny)}
                elif atype == DESTROY:
                    if (nx, ny) in d_set:
                        continue
                    nd_set = d_set | {(nx, ny)}

                clean_a = {"type": atype, "dir": adir}
                next_beam.append((b_score + sc, b_acts + [clean_a], nd_set, nb_set, nm_set, nc_need))

        if not next_beam:
            # Fallback an toàn
            beam = [(b_score, b_acts + [{"type": STAY, "dir": 0}], d_set, b_set, m_set, c_need)
                    for b_score, b_acts, d_set, b_set, m_set, c_need in beam[:1]]
        else:
            next_beam.sort(key=lambda item: item[0], reverse=True)
            beam = next_beam[:BEAM_WIDTH]

    # Bước 3: Đánh giá chính xác điểm đóng vùng (BFS 4 hướng) cho các tổ hợp hợp lệ trong beam
    best_final_acts = [{"type": STAY, "dir": 0} for _ in range(n)]
    best_final_score = -1e18

    for b_score, b_acts, d_set, b_set, _m_set, c_need in beam:
        if not (c_need <= d_set):
            continue
        if time.perf_counter() - t0 > budget:
            break

        # Áp dụng ảo DESTROY -> BUILD lên bản sao tường để tính điểm đóng vùng hợp lực
        enc_bonus = 0.0
        if len(b_set) >= 2:
            virt_walls = [row[:] for row in walls]
            for dx, dy in d_set:
                virt_walls[dy][dx] = 0
            for bx, by in b_set:
                virt_walls[by][bx] = 1
            enc_gain = _enclosure_gain_with_walls(board, virt_walls, w_T, w_C)
            enc_bonus = float(enc_gain) * 0.6 * immediate_mult

        total = b_score + enc_bonus
        if total > best_final_score:
            best_final_score = total
            best_final_acts = b_acts

    return best_final_acts
