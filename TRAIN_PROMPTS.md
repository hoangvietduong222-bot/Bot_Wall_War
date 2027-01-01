# Lộ trình Train & Bộ Prompt Tự động hóa Toàn diện (02/01 → 08/01)

Tài liệu vận hành hệ thống **3-Gate League** cho cả **Vòng loại Online (5–15s/lượt)** và **Chung kết Offline LAN (3–15s/lượt)**.

---

## 1. Kiến trúc 3-Gate Bắt buộc trước khi `PROMOTE`

Một phiên bản mới chỉ được nâng làm mặc định khi đạt đồng thời:
1. **Gate 1 — Official 18 Maps Multi-Horizon (`A11..C25` @ 100t & 200t):** Thắng **ATLAS 24** (`atlas`), **Boss Siêu Khó** (`boss`) và bản đương nhiệm (`v10` / `v13`), `0` lỗi, `0` fallback.
2. **Gate 2 — Chống Overfit (18 Sân biến thể dời Ao + Sân chữ nhật bất đối xứng 60–200 lượt × 6 bộ hệ số điểm):** Thắng/hòa toàn bộ bể đối thủ (`v8.1`, `v6.1`, `v5.1`, `atlas`), $\Delta \ge 0$.
3. **Gate 3 — Chung kết Offline 3s Stress & Live-Log Replay:** Replay thế cờ thật từ `python/logs/*.jsonl` và đấu `25×25` 6 thợ 200 lượt dưới ngân sách ngặt nghèo `0.85s/lượt`, `max_ms < 1100ms`, `0` lỗi, bảo toàn `19/19` mã SHA-256 trong `reports/phase8/baselines.sha256`.

---

## 2. Lệnh Chạy Nhanh (PowerShell)

```powershell
# 1. Kiểm tra toàn bộ Unit Test + Pre-Flight (Online & Offline 3s)
python -B -m unittest discover -s D:\BotWallWar -v
python D:\BotWallWar\preflight_check.py

# 2. Đấu kiểm định 3-Gate trực tiếp với ATLAS 24 (100t + Biến thể + Sân lạ + Stress 3s)
python -u D:\BotWallWar\train_pipeline.py --candidate v13 --baseline atlas --horizons 100 --include-variants --maps 16 --stress-3s

# 3. Đấu kiểm định với Boss Siêu Khó + Bể đối thủ nội bộ
python -u D:\BotWallWar\train_pipeline.py --candidate v13 --baseline boss --horizons 100 --maps 12 --include-pool

# 4. Giải đấu vòng tròn (Round-Robin League) xếp hạng các phiên bản
python -u D:\BotWallWar\train_pipeline.py --league v13 v12 v11 v10 v8.1 --maps 10
```

---

## 3. Bộ Prompt Tự động theo Từng Ngày (02/01 → 08/01)

Mỗi ngày bạn chỉ cần copy đúng 1 prompt dưới đây gửi vào khung chat:

### Ngày 02/01–03/01 — Phân tích Log Đấu tập Online & Khoét điểm yếu Sân cụ thể
> **"Hãy đọc các file log trận đấu mới nhất trong `D:\BotWallWar\python\logs\`, thống kê tỷ lệ `post_code == 200`, `decide_ms`, `fallback_reason`, và tìm ra 3 thời điểm bot mất điểm hoặc bỏ lỡ vùng bao lớn. Sau đó đề xuất chỉnh sửa vào bản mới và chạy `train_pipeline.py` kiểm chứng với `atlas` và `v13`."**

### Ngày 04/01–05/01 — Đấu Luyện Chuyên sâu với `ATLAS 24` & `Boss Siêu Khó`
> **"Hãy chạy `train_pipeline.py` cho bản đương nhiệm đấu với cả `atlas` và `boss` trên 18 sân `A11..C25` (cả 100 lượt và 200 lượt). Liệt kê các sân đang thua 0/2, phân tích nguyên nhân theo từng nhóm A/B/C và tạo bản nâng cấp để cải thiện các sân đó mà không làm giảm điểm Gate 2 (sân biến thể & sân lạ)."**

### Ngày 06/01 — Tối ưu Giải đấu Vòng tròn (Round-Robin League) & Khai cuộc Đa độ dài ván
> **"Hãy chạy `python -u D:\BotWallWar\train_pipeline.py --league v13 v12 v11 v10 v8.1 --maps 12` để xếp hạng toàn bộ các bản bot. Tinh chỉnh trọng số ROI cầu nối (`macro_enclosure.py`) và ngưỡng phá chốt (`opponent_v2.py`) cho nhà vô địch, đảm bảo đạt hạng #1 tuyệt đối."**

### Ngày 07/01 — Tổng duyệt Chung kết Offline 3 Giây/Lượt (Stress & Chaos Test)
> **"Hãy chạy full unit test và bài Stress Test Chung kết Offline 3s (`--stress-3s` trên các sân `25x25` 6 thợ 200 lượt). Đảm bảo `max_ms < 950ms`, `0` lỗi, `0` fallback và `19/19` baseline SHA-256 nguyên vẹn."**

### Ngày 08/01 — Đóng băng Mã nguồn (Code Freeze) & Pre-Flight Thi đấu
> **"Hãy đóng băng phiên bản mạnh nhất làm mặc định trong `python/main.py` và `start_bot.bat`, chạy `python D:\BotWallWar\preflight_check.py` kiểm tra toàn bộ hệ thống lần cuối trước giờ thi đấu."**

---

## 4. Quy trình Vận hành Ngày Thi Đấu (Online & Chung kết Offline)

1. **Tuyệt đối chỉ mở 1 cửa sổ Bot duy nhất** cho token của đội (mở 2 cửa sổ cùng token sẽ tranh rate-limit 5 req/5s gây lỗi `HTTP 429`).
2. **Khi thi Vòng loại Online:**
   ```powershell
   $env:WALLWAR_TOKEN="TOKEN_CUA_DOI"
   python D:\BotWallWar\preflight_check.py
   D:\BotWallWar\start_bot.bat
   ```
3. **Khi vào Chung kết Offline (Mạng LAN phòng thi):**
   Chỉ cần truyền thêm địa chỉ IP server nội bộ của BTC:
   ```powershell
   $env:WALLWAR_TOKEN="TOKEN_PHONG_THI"
   python D:\BotWallWar\preflight_check.py --server "http://IP_SERVER_BTC"
   D:\BotWallWar\start_bot.bat --server "http://IP_SERVER_BTC"
   ```
   *(Bot sẽ tự động phát hiện `turnSeconds = 3` từ server để bóp ngân sách tìm kiếm xuống `<= 1.05s`, chừa biên an toàn cho mạng LAN và rate-limit).*
