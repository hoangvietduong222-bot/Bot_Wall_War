"""Vòng chơi — đã nâng cấp: tính ngân sách thời gian (safety margin 500ms), retry khi lỗi mạng, và log toàn bộ trận đấu ra JSONL."""

from datetime import datetime
import json
import os
import threading
import time
import traceback

from model import scores
import strategy
import bot_v5
import bot_v51
import bot_v6
import bot_v61
import bot_v7
import bot_v71
import bot_v8
import bot_v81
import bot_v9
import bot_v10
import bot_v101
import bot_v11
import bot_v12
import bot_v13

PLAYERS = {"v6": bot_v6.Player, "v6.1": bot_v61.Player, "v7": bot_v7.Player,
           "v7.1": bot_v71.Player, "v8": bot_v8.Player,
           "v8.1": bot_v81.Player, "v9": bot_v9.Player, "v10": bot_v10.Player,
           "v10.1": bot_v101.Player, "v11": bot_v11.Player,
           "v12": bot_v12.Player, "v13": bot_v13.Player}
POLICIES = {"v3": strategy.decide, "v5": bot_v5.decide, "v5.1": bot_v51.decide}

SAFETY_MARGIN_SEC = 0.5  # Dành sẵn 500ms cho độ trễ mạng & gửi POST
LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs")


class MatchLogger:
    """Ghi log toàn bộ diễn biến từng ván ra file JSONL để debug/replay sau trận."""

    def __init__(self, match_id):
        os.makedirs(LOGS_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = os.path.join(LOGS_DIR, f"match_{match_id}_{ts}.jsonl")

    def log(self, record: dict):
        try:
            record.setdefault("ts", datetime.now().isoformat(timespec="milliseconds"))
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass  # Không bao giờ làm crash bot vì lỗi ghi ổ đĩa


class Bot(threading.Thread):
    """Chơi mọi ván của đội (hoặc chỉ ván --match), lần lượt hỏi trạng thái và gửi hành động."""

    def __init__(self, api, only=None, version="v5.1"):
        super().__init__(daemon=True)
        self.api, self.only = api, only
        self.version = version
        self.policy = None if version in PLAYERS else POLICIES[version]
        self.games = {}  # id -> dict trạng thái ván
        self.msg = "Đang kết nối..."

    def run(self):
        last_list = 0.0
        while True:
            active = [g for g in list(self.games.values()) if not g["done"]]
            poll_interval = 3.0 if not active else 15.0
            if not self.games or time.time() - last_list > poll_interval:
                last_list = time.time()
                code, data = self.api.req("GET", "/matches")
                if code == 200 and isinstance(data, dict) and "matches" in data:
                    for g in data["matches"]:
                        if self.only is None or g["id"] == self.only:
                            self.games.setdefault(
                                g["id"],
                                {
                                    "info": g,
                                    "board": g["board"],
                                    "turn": 0,
                                    "last_seen_turn": -1,
                                    "turn_seen_at": time.monotonic(),
                                    "status": "Chờ",
                                    "posted": None,
                                    "done": False,
                                    "log": "",
                                    "logger": MatchLogger(g["id"]),
                                },
                            )
                    self.msg = f"{len(self.games)} ván"
                else:
                    self.msg = f"GET /matches lỗi {code}: {data}"
                active = [g for g in list(self.games.values()) if not g["done"]]
            if not active:
                time.sleep(1.0)
            for g in active:
                try:
                    self.step(g)
                except Exception as e:
                    g["log"] = f"Lỗi: {e!r}"
                    g["logger"].log({"event": "exception", "error": repr(e), "trace": traceback.format_exc()})

    def step(self, g):
        info = g["info"]
        logger: MatchLogger = g["logger"]
        code, data = self.api.req("GET", f"/matches/{info['id']}")
        if code == 403 and "TooEarly" in str(data):
            g["status"] = "Chưa bắt đầu"
            return
        if code != 200 or not isinstance(data, dict):
            g["status"] = f"Lỗi {code}: {data}"
            logger.log({"event": "get_error", "code": code, "data": str(data)})
            return

        board, t, turns = data["board"], data["turn"], info["turns"]
        now_mono = time.monotonic()
        if t != g["last_seen_turn"]:
            g["last_seen_turn"] = t
            g["turn_seen_at"] = now_mono

        g["board"], g["turn"] = board, t
        my_sc, opp_sc = scores(info, board)

        if t >= turns:
            g.pop("player", None)
            g["done"], g["status"] = True, "Kết thúc"
            logger.log({
                "event": "match_end",
                "turn": t,
                "scores": {"me": my_sc, "opp": opp_sc},
            })
            return

        cur = t + 1  # lượt đang diễn ra
        mine = (cur % 2 == 1) == info["first"]  # đội đi trước chơi lượt lẻ
        g["status"] = "Lượt của mình" if mine else "Lượt đối thủ"
        if not mine or cur > turns or g["posted"] == t:
            return
        target = cur

        # Tự động co giãn ngân sách theo turnSeconds thực tế (3s Offline LAN vs 5-15s Online)
        turn_sec = float(info.get("turnSeconds", 5))
        elapsed = time.monotonic() - g["turn_seen_at"]
        rate_wait = self.api.next_slot_wait()
        if turn_sec <= 3.5:
            safety = 0.55
            max_cap = 1.05
        elif turn_sec <= 6.0:
            safety = 0.55
            max_cap = 1.60
        else:
            safety = 0.70
            max_cap = min(2.40, turn_sec * 0.42)
        remaining = turn_sec - elapsed - safety - rate_wait
        budget = max(0.15, min(max_cap, remaining))

        t0 = time.perf_counter()
        diagnostics = {}
        extra = {"diagnostics": diagnostics} if self.version != "v3" else {}
        policy = self.policy
        if self.version in PLAYERS:
            if "player" not in g:
                g["player"] = PLAYERS[self.version]()
            policy = g["player"].decide
        actions = policy(info, board, time_limit=budget, turn=t, **extra)
        decide_ms = (time.perf_counter() - t0) * 1000.0

        post_deadline = g["turn_seen_at"] + turn_sec - 0.1
        code, res = self.api.req(
            "POST",
            f"/matches/{info['id']}",
            {"turn": target, "actions": actions},
            retries=3,
            timeout=max(1.0, turn_sec * 0.5),
            deadline=post_deadline,
        )

        if self.version in PLAYERS:
            g["player"].confirm(t, code == 200)
        # Chỉ đánh dấu đã gửi nếu thành công (200) hoặc lượt đã qua (400); nếu lỗi mạng/5xx thì giữ nguyên để retry!
        if code in (200, 400):
            g["posted"] = t

        g["log"] = f"Lượt {target} ({decide_ms:.0f}ms): {'OK' if code == 200 else f'{code} {res}'}"
        logger.log({
            "event": "turn_post",
            "bot": self.version,
            "style": diagnostics.get("style"),
            "opponent_model": diagnostics.get("model"),
            "opening": diagnostics.get("book"),
            "branches": diagnostics.get("branches"),
            "terrain": diagnostics.get("terrain"),
            "route": diagnostics.get("route"),
            "scenarios": diagnostics.get("scenarios"),
            "override": diagnostics.get("override"),
            "alert": diagnostics.get("alert"),
            "rescue": diagnostics.get("rescue"),
            "adaptive": diagnostics.get("adaptive"),
            "opening_change": diagnostics.get("opening_change"),
            "prediction_loss": diagnostics.get("loss"),
            "fallback_reason": diagnostics.get("reason"),
            "turn": t,
            "target_turn": target,
            "scores": {"me": my_sc, "opp": opp_sc},
            "budget_ms": round(budget * 1000.0, 1),
            "decide_ms": round(decide_ms, 2),
            "actions": actions,
            "post_code": code,
            "post_res": res if isinstance(res, (dict, list)) else str(res),
            "walls": board.get("walls"),
            "territories": board.get("territories"),
            "masons": board.get("masons"),
        })
