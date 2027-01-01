# Bot WallWar

[Báo cáo V8.1 và V9](reports/phase8/README.md) · [Bảng tương tác](reports/phase8/index.html) · [648 ván chính](reports/phase8/games.csv) · [144 ván trên sân biến thể](reports/phase8/variants.csv)

[Báo cáo V7.1 và V8](reports/phase7/README.md) · [Bảng kết quả tương tác](reports/phase7/index.html) · [792 ván chính](reports/phase7/games.csv) · [144 ván đối chứng](reports/phase7/control.csv)

[Đọc báo cáo V6.1 và V7](reports/phase6/README.md) · [Mở bảng tra cứu ngoại tuyến](reports/phase6/index.html) · [Tải kết quả từng ván](reports/phase6/games.csv)

Ứng dụng Python dùng V5.1 theo mặc định. Chọn `--bot v8.1` để bật cảnh báo mất đất và lâu đài trên B từ lượt 60. Chọn `--bot v9` để dùng thêm sách khai cuộc theo địa hình, vị trí xuất phát, thứ tự đi và hành vi đối thủ. Cả hai giữ chiến thuật V8 trên A và C. Giữ các tệp JSON trong `python/` khi sao chép bot. Hai phiên bản này cũng nhận dạng được sân có một ao đổi vị trí nếu chỉ khớp với một bố cục gốc.

Chọn `--bot v7.1` để tự động dùng V6.1 cho nhóm A, V7 cho B và V6 cho C. Chọn `--bot v8` để kiểm tra thêm nhiều phương án phản công cuối ván trên A và B. Hai bản đều quay về V5.1 khi gặp sân lạ. Giữ tệp `python/terrain.json` để nhận dạng 18 sân. Bot thi đấu không cần mã nguồn ATLAS hoặc thư mục bản đồ.

## Kiểm tra ngoại tuyến

Dùng Python 3.12, chỉ cần thư viện chuẩn. Chạy ở thư mục gốc repo. Trên Windows có thể thay `python3` bằng `py -3`.

```sh
python3 -B -m unittest discover -v
python3 -B report_maps.py --verify
python3 -B report_phase7.py --verify
python3 -B report_phase8.py --verify
python3 -B python/main.py --help
```

`benchmark_maps.py` dùng các sân người dùng cung cấp. Ví dụ thử riêng B17 khi đã có `map/B17.json` trong thư mục gốc của bộ sân.

```sh
python3 -B benchmark_maps.py --root ../atlas-check --bots v8.1 v9 --opponents v7.1 v8 atlas --maps B17 --csv results/b17.csv
```

Mỗi tệp CSV có thư mục `.matches` cùng tên chứa kết quả từng trận. Chạy lại cùng lệnh để tiếp tục lượt đo bị ngắt. Khi thay đổi mã bot, dữ liệu bản đồ hoặc tham số thi đấu, dùng tên CSV mới để tránh sử dụng kết quả cũ. Xem [hướng dẫn tái lập](reports/phase8/README.md#tai-lap) để chạy đủ 18 sân. `benchmark.py` vẫn dùng lịch V3 gặp V2 trên bản đồ ngẫu nhiên.

## Chạy ứng dụng

Cần Tkinter, màn hình và token hợp lệ. Ứng dụng gửi lệnh thật. Chỉ dùng địa chỉ máy chủ đã xác minh. Thu hồi token cũ từng nằm trong lịch sử Git trước khi thi. Lưu token mới trong biến môi trường `WALLWAR_TOKEN` của phiên làm việc, tránh ghi token vào mã hoặc lịch sử lệnh.

```sh
python3 -B python/main.py --bot v8.1
```

Có thể thêm `--match ID` để chỉ chạy một ván. Đổi sang `--bot v9`, `--bot v8`, `--bot v7.1`, `--bot v7`, `--bot v6.1`, `--bot v6`, `--bot v5.1`, `--bot v5` hoặc `--bot v3` khi cần. Runner khởi tạo bộ nhớ riêng cho từng ván và chỉ xác nhận lệnh sau HTTP 200.
