"""Gọi API của hệ thống thi đấu — Keep-Alive, chống mất mạng, retry tự động và tôn trọng rate limit."""

import collections
import http.client
import json
import ssl
import time
import urllib.parse

# Server giới hạn mỗi token tối đa 5 request trong bất kỳ 5 giây nào (gửi dồn được, trung bình 1 request/giây).
MAX_REQUESTS = 5
WINDOW = 5.2  # giây (5 giây + 0,2 giây dự phòng độ trễ mạng)


class Api:
    def __init__(self, server, token):
        self.server = server.rstrip("/")
        self.token = token
        self.sent = collections.deque()  # thời điểm các request gần nhất

        parsed = urllib.parse.urlparse(self.server)
        self._scheme = parsed.scheme or "http"
        self._host = parsed.hostname
        self._port = parsed.port or (443 if self._scheme == "https" else 80)
        self._base_path = parsed.path.rstrip("/")
        self._ssl_ctx = ssl.create_default_context() if self._scheme == "https" else None
        self._conn = None

    def _get_conn(self, timeout: float):
        if self._conn is None:
            if self._scheme == "https":
                self._conn = http.client.HTTPSConnection(
                    self._host, self._port, timeout=timeout, context=self._ssl_ctx
                )
            else:
                self._conn = http.client.HTTPConnection(
                    self._host, self._port, timeout=timeout
                )
        else:
            self._conn.timeout = timeout
            if self._conn.sock is not None:
                self._conn.sock.settimeout(timeout)
        return self._conn

    def _reset_conn(self):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None

    def next_slot_wait(self) -> float:
        """Số giây cần chờ trước khi gửi được request tiếp theo theo giới hạn 5 req / 5.2s."""
        now = time.time()
        while self.sent and now - self.sent[0] >= WINDOW:
            self.sent.popleft()
        if len(self.sent) < MAX_REQUESTS:
            return 0.0
        return max(0.0, self.sent[0] + WINDOW - now)

    def req(self, method, path, body=None, retries=5, timeout=6.0, deadline=None):
        """Trả về (mã HTTP, dữ liệu JSON hoặc chuỗi).

        Tái sử dụng kết nối HTTP/HTTPS (Keep-Alive), tự giãn cách theo rate-limit
        và retry với exponential backoff khi gặp:
        - HTTP 429 (Too Many Requests)
        - HTTP 5xx (Lỗi tạm thời phía server)
        - Mất mạng / timeout / connection reset
        """
        full_path = self._base_path + path
        data = json.dumps(body).encode() if body is not None else None
        headers = {
            "procon-token": self.token,
            "Content-Type": "application/json",
            "User-Agent": "bot-wallwar-hardened",
            "Connection": "keep-alive",
        }

        last_err = (0, "Unknown error")
        for attempt in range(retries):
            if deadline is not None and time.monotonic() >= deadline:
                return 0, "Deadline exceeded before request"

            # Chờ slot rate-limit
            while len(self.sent) >= MAX_REQUESTS:
                wait = self.sent[0] + WINDOW - time.time()
                if wait > 0:
                    if deadline is not None and time.monotonic() + wait >= deadline:
                        return 0, "Deadline exceeded waiting for rate limit"
                    time.sleep(wait)
                self.sent.popleft()

            eff_timeout = timeout
            if deadline is not None:
                rem = deadline - time.monotonic()
                if rem <= 0.1:
                    return 0, "Deadline exceeded"
                eff_timeout = min(timeout, rem)

            self.sent.append(time.time())
            try:
                conn = self._get_conn(eff_timeout)
                conn.request(method, full_path, body=data, headers=headers)
                resp = conn.getresponse()
                raw = resp.read()
                status = resp.status
                if resp.will_close:
                    self._reset_conn()

                if status == 429 or 500 <= status < 600:
                    body_text = raw.decode(errors="replace")
                    last_err = (status, body_text)
                    backoff = min(1.5, 0.4 * (2 ** attempt))
                    if deadline is not None and time.monotonic() + backoff >= deadline:
                        return last_err
                    time.sleep(backoff)
                    continue

                if 200 <= status < 300:
                    return status, json.loads(raw) if raw else None
                return status, raw.decode(errors="replace")
            except (http.client.HTTPException, OSError, TimeoutError) as e:
                self._reset_conn()
                last_err = (0, f"NetworkError: {e}")
                backoff = min(1.5, 0.3 * (2 ** attempt))
                if deadline is not None and time.monotonic() + backoff >= deadline:
                    return last_err
                time.sleep(backoff)
                continue
        return last_err
