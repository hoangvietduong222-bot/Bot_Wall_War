# WallWar · V8.1 và V9 trên 18 sân

**Chọn V8.1 khi đấu ATLAS.** Theo luật repo, V8.1 thắng **22/36 trận (61,11%)**, tăng hai trận so với V8. Hai trận tăng thêm đều ở B. V9 thắng **21/36 (58,33%)**. Cả hai giữ đúng điểm từng ván của V8 trên C. Với luật cho xây dưới chân đồng minh, V8.1 và V9 vẫn lần lượt thắng 22 và 21 trận, nhưng nhóm B giảm một trận ở cả hai bản.

[Bảng tương tác ngoại tuyến](index.html) · [648 ván chính](games.csv) · [Tổng hợp](summary.csv) · [216 ván đối chứng](control.csv) · [Tổng hợp đối chứng](control_summary.csv) · [144 ván biến thể](variants.csv) · [Tổng hợp biến thể](variant_summary.csv) · [43 kiểm thử](tests.txt)

## 1. Cách đọc kết quả

Một **trận** gồm hai **ván** cùng vị trí xuất phát, đổi bên đi trước. Cộng điểm hai ván, nếu bằng nhau thì xét điểm lâu đài rồi đến điểm lãnh thổ. Mỗi sân có hai trận đổi vị trí xuất phát. Mỗi cặp bot theo một bộ luật có 36 trận, 72 ván. T/H/B là thắng, hòa, bại. Δ là điểm bot bên trái trừ điểm đối phương, lấy trung bình theo ván. Mỗi ván có 100 lượt chung, mỗi bên đi 50 lần. Điểm tường, đất và phần thưởng thêm cho lâu đài lần lượt là 10, 30 và 100.

Đây là phép đo ngoại tuyến trong [simulator của repo](../../simulator.py). Hai bản mới và các bot đối chứng của repo được cấp 1,5 giây mỗi lượt. ATLAS 24 chạy mã do người dùng cung cấp, không có `turnSeconds`, nên xét đủ nhánh như chế độ offline của ATLAS. Mỗi ván khởi tạo bot và bộ nhớ mới. Đã kiểm tra hồ sơ ATLAS tương ứng với từng sân gốc. Không dùng API thi đấu.

- Luật **repo** từ chối xây trên ô đang có thợ. Luật **★** cho phép xây trên ô có đồng minh ở đầu lượt, sau khi phá tường. Chỉ dùng luật ★ khi gặp ATLAS. Hai kết quả giúp đánh giá độ nhạy theo luật, không cộng chúng thành mẫu lớn hơn.
- Hàng V7.1 và V8 gặp ATLAS lấy từ [đợt đo trước](../phase7/games.csv). Các cặp có V8.1 hoặc V9 đều chạy trong đợt này. [19 tệp đối chứng](baselines.sha256) gồm mã V7.1, V8, chiến thuật nền, sách cũ, luật và simulator giữ nguyên từ commit `cac8525`.
- Mục tiêu là thắng từ 60% trước ATLAS, ít nhất 6/12 trên B và 10/12 trên C. V8.1 đạt cả ba theo luật repo. Theo luật ★, V8.1 thiếu một trận trên B. V9 chỉ đạt mốc C theo cả hai luật.

## 2. Kết quả chính

### ATLAS theo luật repo

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm/ván |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V7.1 | 20/0/16 | 55,56% | 38/0/34 | 6 | 4 | 10 | -39,2 |
| V8 | 20/0/16 | 55,56% | 38/0/34 | 6 | 4 | 10 | +16,7 |
| V8.1 | 22/0/14 | 61,11% | 38/0/34 | 6 | 6 | 10 | +39,9 |
| V9 | 21/0/15 | 58,33% | 37/0/35 | 6 | 5 | 10 | +28,8 |

### ATLAS theo luật ★

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm/ván |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V7.1 | 20/0/16 | 55,56% | 36/0/36 | 6 | 3 | 11 | -66,1 |
| V8 | 21/0/15 | 58,33% | 37/0/35 | 6 | 4 | 11 | +33,6 |
| V8.1 | 22/0/14 | 61,11% | 40/0/32 | 6 | 5 | 11 | +77,8 |
| V9 | 21/0/15 | 58,33% | 38/0/34 | 6 | 4 | 11 | +63,3 |

### Đối đầu nội bộ theo luật repo

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm/ván |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V8.1 – V7.1 | 19/2/15 | 52,78% | 39/4/29 | 6 | 8 | 5 | +73,6 |
| V9 – V7.1 | 19/2/15 | 52,78% | 38/4/30 | 6 | 8 | 5 | +71,4 |
| V8.1 – V8 | 18/2/16 | 50,00% | 34/4/34 | 6 | 7 | 5 | +15,8 |
| V9 – V8 | 18/2/16 | 50,00% | 33/4/35 | 6 | 7 | 5 | +4,6 |
| V9 – V8.1 | 16/2/18 | 44,44% | 32/4/36 | 6 | 5 | 5 | -21,7 |

V8.1 thắng V9 với 18 trận thắng, 2 hòa và 16 thua. Trên B, V8.1 thắng 7/12, dẫn trung bình 65 điểm mỗi ván. Trên A và C hai bản chia đều kết quả.

Vị trí và quyền đi trước có thể tạo ra người thắng ngay cả khi hai bên chạy cùng thuật toán. Trên A và C, V8.1 và V9 dùng đúng thuật toán của V8. Khi hai bên cùng chiến thuật, hãy xem tổng chênh lệch điểm và cặp trận đổi vị trí trước khi diễn giải số trận thắng.

## 3. Sửa đổi thuật toán

### V8.1 phát hiện mất đất sớm

[Guard](../../python/bot_v81.py) chỉ chạy trên B. Trên ván chuẩn, ở lượt 60–87 tính từ 0, bot lấy kế hoạch V8, mô phỏng đối phương đi, mình đáp rồi đối phương đi tiếp. Bot xét mô hình dự đoán và các cách đánh đột kích, tranh thành và chặn. Các nhánh trùng phong cách được gộp. Chi phí rủi ro tính điểm đất từng thuộc về mình nay đã mất, cộng điểm thành bị mất hoặc vừa rơi vào tay địch. Chuyển trực tiếp một lâu đài từ mình sang địch tương ứng 30 + 100 + 100 điểm rủi ro.

Khi rủi ro dự kiến đạt 60 điểm, bot thử thay một lệnh xây hoặc phá, giữ các lệnh phụ thuộc hợp lệ. Điểm mỗi nhánh trừ nửa chi phí rủi ro. Bot kết hợp 45% nhánh thấp nhất, 35% trung bình và 20% nhánh dự đoán. Chỉ đổi nếu điểm cải thiện hơn 30 và rủi ro lớn nhất không tăng. Không đủ thời gian để đánh giá trọn bộ thì giữ kế hoạch gốc. Từ lượt 88, bot dùng phần phản công cuối ván của V8. Biến `rescues` đếm số lần thay lệnh sớm, không đo số lần thực sự cứu thành.

### V9 thử sách khai cuộc theo đối thủ

[Huấn luyện](../../train_v9.py) tạo [72 khóa](../../python/openings_v9.json) từ 18 địa hình × 2 vị trí × 2 thứ tự đi. Mỗi khóa thử 5 chiến thuật với 5 cách đáp, tổng cộng 1.800 lượt tự đấu ngắn, mỗi lượt 36 nước chung. Biên điểm ở nước 12, 24 và 36 có trọng số 1, 2 và 2. Điểm trung tính cộng thêm một phiếu cho tình huống xấu nhất. Bốn lựa chọn chuyên biệt tăng trọng số cho phản ứng tương ứng với xây tường, tranh thành, tấn công hoặc tích đất. Không đưa mã ATLAS, kết quả thi đấu hay biến thể vào bộ huấn luyện.

[V9](../../python/bot_v9.py) bật sách mới trên B trong 10 lượt riêng đầu tiên. Nếu sai số dự đoán của hai mô hình dẫn đầu cách nhau dưới 1, bot tra mục trung tính. Bot so sánh phương án sách với lệnh của V8.1 bằng mô phỏng tối đa 14 nước. Mức ưu tiên ban đầu bằng điểm thưởng một thành, giảm dần về 0. V9 còn yêu cầu lợi thế trung bình trên nhiều cách đáp lớn hơn 30 điểm và kịch bản xấu nhất không giảm quá 30 điểm. Bot tính lại hành động hợp lệ trên bàn hiện tại.

Trên A, cả hai dùng V6.1 và phòng thủ cuối ván của V8. Trên C, cả hai dùng V6 nguyên bản. Trên sân chỉ dời một ao, bot nhận dạng theo kích thước, vị trí lâu đài và tập ao khi chỉ có một kết quả khớp. V9 thử dùng phong cách từ sân gốc nếu vị trí thợ mình và thứ tự đi khớp. Sân không nhận dạng được dùng V5.1.

## 4. Nhóm B gặp ATLAS

| Bot / luật | Trận B | Ván B | Δ tổng | Δ tường | Δ đất | Δ thành | Δ lượt 80 | Δ sau lượt 80 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V7.1 | 4/0/8 | 6/0/18 | -265,0 | +25,4 | -148,8 | -141,7 | -77,9 | -187,1 |
| V8 | 4/0/8 | 7/0/17 | -173,3 | +23,8 | -101,2 | -95,8 | -77,9 | -95,4 |
| V8.1 | 6/0/6 | 7/0/17 | -103,8 | +30,0 | -58,8 | -75,0 | -27,5 | -76,2 |
| V9 | 5/0/7 | 6/0/18 | -137,1 | +27,5 | -56,2 | -108,3 | -52,1 | -85,0 |
| V7.1 ★ | 3/0/9 | 5/0/19 | -315,8 | +21,7 | -162,5 | -175,0 | -107,9 | -207,9 |
| V8 ★ | 4/0/8 | 5/0/19 | -253,8 | +17,5 | -121,2 | -150,0 | -107,9 | -145,8 |
| V8.1 ★ | 5/0/7 | 8/0/16 | -121,2 | +24,2 | -66,2 | -79,2 | -69,2 | -52,1 |
| V9 ★ | 4/0/8 | 6/0/18 | -164,6 | +23,8 | -67,5 | -120,8 | -94,6 | -70,0 |

**Số trận thắng tăng dù số ván thắng giữ nguyên.** Theo luật repo, V8 và V8.1 đều thắng 7/24 ván trên B, nhưng V8.1 chuyển từ 4 lên 6 trận thắng do tổng điểm hai ván. Mức thâm hụt trung bình giảm từ 173,3 xuống 103,8 điểm mỗi ván. Trên B, V8.1 phát cảnh báo 201 lần và đổi lệnh 132 lần trong 24 ván theo luật repo.

### Điểm theo giai đoạn, luật repo

| Sân | Bot | Δ 20 | Δ 60 | Δ 80 | Δ cuối | So với V8 | Δ đất | Δ thành | Cảnh báo/ván | Đổi sớm/ván |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B11 | V8.1 | -27,5 | -202,5 | -202,5 | -100,0 | +10,0 | -52,5 | -50,0 | 6,00 | 4,75 |
| B11 | V9 | -27,5 | -202,5 | -202,5 | -100,0 | +10,0 | -52,5 | -50,0 | 6,00 | 4,75 |
| B13 | V8.1 | -192,5 | +115,0 | +357,5 | -87,5 | +110,0 | -22,5 | -100,0 | 10,25 | 5,75 |
| B13 | V9 | -192,5 | +115,0 | +357,5 | -87,5 | +110,0 | -22,5 | -100,0 | 10,25 | 5,75 |
| B15 | V8.1 | -70,0 | -72,5 | +72,5 | +120,0 | -70,0 | -37,5 | +50,0 | 7,00 | 2,50 |
| B15 | V9 | -70,0 | -72,5 | +72,5 | +120,0 | -70,0 | -37,5 | +50,0 | 7,00 | 2,50 |
| B17 | V8.1 | -170,0 | -350,0 | -130,0 | -157,5 | +117,5 | -82,5 | -125,0 | 8,50 | 6,00 |
| B17 | V9 | -170,0 | -350,0 | -130,0 | -157,5 | +117,5 | -82,5 | -125,0 | 8,50 | 6,00 |
| B21 | V8.1 | -97,5 | -582,5 | -102,5 | -217,5 | +470,0 | -7,5 | -175,0 | 8,25 | 5,75 |
| B21 | V9 | -97,5 | -582,5 | -102,5 | -217,5 | +470,0 | -7,5 | -175,0 | 8,25 | 5,75 |
| B25 | V8.1 | -22,5 | -395,0 | -160,0 | -180,0 | -220,0 | -150,0 | -50,0 | 10,25 | 8,25 |
| B25 | V9 | -100,0 | -250,0 | -307,5 | -380,0 | -420,0 | -135,0 | -250,0 | 11,25 | 8,25 |

- **B11** đem lại một trận mới cho V8.1. Ở vị trí 1, thua 150 điểm khi đi trước nhưng thắng 420 khi đi sau, nên tổng hơn 270 điểm.
- **B13** là điểm yếu cuối ván. V8.1 dẫn trung bình 357,5 điểm sau 80 nước rồi kết thúc ở −87,5, mất 445 điểm trong 20 nước cuối. Cần đánh giá cách bảo vệ vùng đã khép vòng khi chuyển sang phòng thủ cuối ván.
- **B15** tăng từ 1/2 lên 2/2 trận dù chênh lệch điểm trung bình giảm từ +190 xuống +120. Theo luật ★, vị trí 1 thua tổng cộng 60 điểm.
- **B17** vẫn thắng một trận. Mức thâm hụt giảm từ 275 xuống 157,5 điểm, phần lớn còn lại nằm ở lâu đài.
- **B21** vẫn thua hai trận nhưng mức thâm hụt giảm từ 687,5 xuống 217,5. Vị trí 1 chỉ thua 20 điểm sau hai ván (+850 và −870). Thua trung bình 582,5 ở lượt 60 cho thấy cần thử tranh thành sớm hơn tại đây.
- **B25** là phần đánh đổi lớn. V8 đạt +40 điểm mỗi ván, V8.1 giảm xuống −180 và V9 xuống −380. Phát lại 20 nước đầu ở vị trí 2 cho thấy V9 chuyển từ ưu tiên thành sang chặn ở lượt 4 khi đi trước và lượt 17 khi đi sau. Hai ván này cho tổng −310 thay vì +490 của V8.1. Ở lượt 17 mô hình đối phương còn thiếu chắc chắn nên sách chọn mục trung tính. Đây là một quan sát trên hai ván.

### Biên điểm từng ván B theo luật repo

Mỗi ô ghi vị trí 1 / vị trí 2. Cộng hai cột đi trước và đi sau của cùng một bot theo từng vị trí để tính kết quả trận.

| B gặp ATLAS | V8.1 đi trước | V8.1 đi sau | V9 đi trước | V9 đi sau |
| --- | ---: | ---: | ---: | ---: |
| B11 | -150 / -270 | 420 / -400 | -150 / -270 | 420 / -400 |
| B13 | -530 / -530 | 1090 / -380 | -530 / -530 | 1090 / -380 |
| B15 | -10 / -460 | 190 / 760 | -10 / -460 | 190 / 760 |
| B17 | -150 / -200 | -730 / 450 | -150 / -200 | -730 / 450 |
| B21 | 850 / -560 | -870 / -290 | 850 / -560 | -870 / -290 |
| B25 | -270 / 700 | -940 / -210 | -270 / -70 | -940 / -240 |

## 5. Đối chứng khai cuộc trên B

| Cấu hình B | Trận | Δ điểm | Trận ★ | Δ điểm ★ | Lượt tra sách | Theo mô hình | Lượt đổi |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| v8.1 | 6/0/6 | -103,8 | 5/0/7 | -121,2 | 0 | 0 | 0 |
| v9-single | 3/0/9 | -105,0 | 3/0/9 | -178,8 | 480 | 268 | 28 |
| v9-condition | 4/0/8 | -125,0 | 4/0/8 | -162,5 | 480 | 246 | 12 |
| v9-prior | 5/0/7 | -86,2 | 4/0/8 | -123,8 | 432 | 252 | 60 |
| v9 | 5/0/7 | -137,1 | 4/0/8 | -164,6 | 480 | 238 | 6 |

Các cột đếm lượt cộng cả hai luật với ATLAS. `v9-single` chỉ kiểm tra một phản ứng. `v9-condition` bỏ ưu tiên bổ sung khi sách trùng V7 hoặc khi thiếu bằng chứng và đã có sách cũ. `v9-prior` thay trực tiếp ưu tiên của V7 sau lượt riêng đầu. Với cấu hình này, cột đổi đếm thay ưu tiên, các cấu hình khác đếm lượt đổi lệnh. V9 chính dùng nhiều phản ứng và kiểm tra kịch bản xấu nhất.

Cấu hình thay trực tiếp ưu tiên của V7 đạt cùng số trận thắng với V9 chính trên B và có chênh lệch điểm trung bình tốt hơn trong cả hai luật. Cấu hình này chỉ được thử với ATLAS trên sáu sân B gốc, nên cần kiểm tra riêng khả năng chuyển sang đối thủ và sân khác. Bản một phản ứng chỉ thắng 3/12 theo luật repo. V9 chính khôi phục được hai trận nhưng chưa bằng V8.1. Cả ba cấu hình phụ đã đấu đủ sáu sân B với ATLAS theo hai luật (144 ván). Bản một phản ứng còn có 72 ván với V7.1, V8 và V8.1 trong [CSV đối chứng](control.csv). Việc chọn cấu hình đã tham khảo kết quả trên B gốc, nên 18 sân gốc là tập phát triển. Bảng dưới đây dùng các biến thể chưa tham gia huấn luyện.

## 6. Kiểm tra chuyển sang 18 sân biến thể

[Trình tạo biến thể](../../variant_maps.py) di chuyển một ao mỗi sân bằng hạt giống cố định theo tên sân, giữ vị trí thợ, thành và kích thước. Tất cả ô đi được vẫn liên thông theo tám hướng. Mỗi bản đấu 72 ván theo luật repo với ATLAS dùng hồ sơ chung `other`. Đây là phép thử thay đổi nhỏ. Không so trực tiếp tỷ lệ thắng với ATLAS có sách riêng cho sân gốc.

| Sân | Trận V8.1 | Trận V9 | Ván V8.1 | Ván V9 | Δ V8.1 | Δ V9 | Đổi khai cuộc V9 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| all | 19/0/17 | 18/0/18 | 36/0/36 | 35/0/37 | +106,8 | +81,8 | 11 |
| A | 4/0/8 | 4/0/8 | 8/0/16 | 8/0/16 | -185,0 | -185,0 | 0 |
| B | 5/0/7 | 4/0/8 | 9/0/15 | 8/0/16 | -58,8 | -133,8 | 11 |
| C | 10/0/2 | 10/0/2 | 19/0/5 | 19/0/5 | +564,2 | +564,2 | 0 |
| B11 | 1/0/1 | 0/0/2 | 2/0/2 | 1/0/3 | -102,5 | -292,5 | 3 |
| B13 | 1/0/1 | 1/0/1 | 1/0/3 | 1/0/3 | -60,0 | -225,0 | 1 |
| B15 | 1/0/1 | 1/0/1 | 2/0/2 | 2/0/2 | +82,5 | +82,5 | 0 |
| B17 | 0/0/2 | 0/0/2 | 0/0/4 | 1/0/3 | -212,5 | -155,0 | 3 |
| B21 | 0/0/2 | 0/0/2 | 1/0/3 | 1/0/3 | -490,0 | -490,0 | 1 |
| B25 | 2/0/0 | 2/0/0 | 3/0/1 | 2/0/2 | +430,0 | +277,5 | 3 |

V8.1 thắng 19/36 trận so với 18/36 của V9. Khác biệt nằm ở B11. V9 đổi lệnh khai cuộc 11 lần trên 24 ván B và mất thêm 75 điểm mỗi ván so với V8.1 trên nhóm này. B21 vẫn thua cả hai vị trí. Trên C, cả hai thắng 10/12 và có điểm trùng khớp ở cả 24 ván.

## 7. Số trận thắng trên từng sân

Mỗi ô là số trận thắng trên hai vị trí. AT là ATLAS. Mở [bảng tương tác](index.html) hoặc [CSV tổng hợp](summary.csv) để tra thêm hòa, thua, biên điểm và thời gian.

| Sân | 8.1–7.1 | 9–7.1 | 8.1–8 | 9–8 | 9–8.1 | 8–AT | 8.1–AT | 9–AT | 8–AT ★ | 8.1–AT ★ | 9–AT ★ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A11 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A13 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A15 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A17 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| A21 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 2 | 2 |
| A25 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B11 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 1 | 0 | 1 | 1 |
| B13 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B15 | 2 | 1 | 2 | 1 | 0 | 1 | 2 | 2 | 1 | 1 | 1 |
| B17 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B21 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| B25 | 1 | 2 | 1 | 2 | 1 | 1 | 1 | 0 | 1 | 1 | 0 |
| C11 | 0 | 0 | 0 | 0 | 0 | 2 | 2 | 2 | 2 | 2 | 2 |
| C13 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 2 | 2 |
| C15 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| C17 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 2 |
| C21 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 2 | 2 |
| C25 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 2 | 2 | 2 | 2 |

## 8. Độ tin cậy và thời gian

| Cặp đấu | Vị trí 1 | Vị trí 2 | ms/lượt | ms lớn nhất | Lỗi đối thủ | Đối thủ >1,5 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V8.1 – V7.1 | 9/1/8 | 10/1/7 | 20,31 | 345,44 | 0 | 0 |
| V9 – V7.1 | 8/1/9 | 11/1/6 | 23,63 | 243,49 | 0 | 0 |
| V8.1 – V8 | 9/1/8 | 9/1/8 | 29,16 | 359,31 | 0 | 0 |
| V9 – V8 | 8/1/9 | 10/1/7 | 22,08 | 235,75 | 0 | 0 |
| V9 – V8.1 | 8/1/9 | 8/1/9 | 20,97 | 238,33 | 0 | 0 |
| V8.1 – ATLAS | 10/0/8 | 12/0/6 | 12,74 | 115,92 | 34 | 0 |
| V9 – ATLAS | 10/0/8 | 11/0/7 | 29,84 | 289,07 | 33 | 0 |
| V8.1 – ATLAS ★ | 9/0/9 | 13/0/5 | 13,18 | 108,89 | 0 | 0 |
| V9 – ATLAS ★ | 9/0/9 | 12/0/6 | 28,11 | 297,31 | 0 | 0 |

Đã chạy 43 kiểm thử tự động và kiểm tra 1.008 ván trong ba bộ dữ liệu. [Trình kiểm tra](../../report_phase8.py) đối chiếu từng khóa sân, bot, đối thủ, luật, vị trí và quyền đi trước. Kiểm tra tổng điểm, phân xử, chiến thuật được chọn, số lần đọc sách, số lần can thiệp và dữ liệu bảng tra cứu. Khi gặp ATLAS hoặc V7.1, điểm hai bên trên A và C khớp V8 ở từng ván. Trên B, V8.1 khớp V8 ở mốc 20 và 50 trước khi bật cảnh báo.

Không ghi nhận lệnh lỗi, lần dùng phương án dự phòng hay lượt quá 1,5 giây của bot repo. Lượt lâu nhất ở phía bot được đo trong 1.008 ván là 433,01 ms. ATLAS có 67 lệnh lỗi trong loạt chính, 52 trong đối chứng và 185 trên biến thể. Các lỗi chỉ xuất hiện theo luật repo và số lỗi khớp số lần nhắm vào ô đồng minh ở từng ván. Mọi lượt ATLAS trong đợt đo này đều dưới 1,5 giây.

Thời gian đo khi chạy song song trên CPU dùng chung. Không dùng chênh lệch nhỏ về thời gian để xếp hạng bot. Kết quả ghi theo ván, không lưu toàn bộ chuỗi lệnh. Mỗi sân chỉ đóng góp hai trận và không phải mẫu ngẫu nhiên. Một trận tương ứng 8,33 điểm phần trăm của nhóm B.

## 9. Khuyến nghị

Dùng `--bot v8.1` khi mục tiêu chính là thắng ATLAS. V9 phù hợp cho thử nghiệm sách khai cuộc. V5.1 vẫn là mặc định của ứng dụng. Giữ đường xử lý C. Ưu tiên tiếp theo là thử mô phỏng chiếm thành từ lượt 30–60 trên B21 và kiểm tra nguy cơ mất vùng sau lượt 80 trên B13. Với sách V9, nên so sánh cả hiệu quả cuối ván của từng cách đáp thay vì chỉ dựa trên điểm đến lượt 36. Kiểm tra trên các biến thể mới sau khi điều chỉnh để tránh dùng lại tập đánh giá.

<a id="tai-lap"></a>
## 10. Tái lập

Chạy trong thư mục `Bot_Wall_War/` với Python 3.12. Lệnh sau chỉ cần mã trong repo và dữ liệu báo cáo.

```bash
python3 -B -m unittest discover -v
sha256sum -c reports/phase8/baselines.sha256
python3 -B report_phase8.py --verify
```

Để đo lại cần bộ sân và ATLAS gốc. ZIP đặt `atlas-check/` ngang hàng với `Bot_Wall_War/`. Dùng Bash với thư mục kết quả mới. Mỗi lệnh lưu từng trận trong thư mục `.matches`. Có thể chạy lại lệnh nếu bị ngắt. Khi thay mã hoặc dữ liệu, chuyển thư mục kết quả cũ sang tên khác trước khi đo. Lệnh tạo báo cáo sẽ cập nhật các bảng trong `reports/phase8/`.

```bash
root=../atlas-check
out=results/phase8
python3 -B train_v9.py --root "$root" --out "$out/train"
cmp python/layouts.json "$out/train/layouts.json"
cmp python/openings_v9.json "$out/train/openings_v9.json"
python3 -B variant_maps.py --root "$root" --out "$out/variants"

python3 -B benchmark_maps.py --root "$root" --bots v8.1 --opponents atlas v7.1 v8 --csv "$out/v81.csv"
python3 -B benchmark_maps.py --root "$root" --bots v9 --opponents atlas v7.1 v8 v8.1 --csv "$out/v9_final.csv"
python3 -B benchmark_maps.py --root "$root" --bots v9-single --opponents atlas v7.1 v8 v8.1 \
  --maps B11 B13 B15 B17 B21 B25 --csv "$out/single.csv"
python3 -B benchmark_maps.py --root "$root" --bots v9-condition v9-prior --opponents atlas \
  --maps B11 B13 B15 B17 B21 B25 --csv "$out/gated.csv"
python3 -B benchmark_maps.py --root "$root" --variants "$out/variants" --bots v8.1 \
  --opponents atlas --rules repo --csv "$out/unseen81.csv"
python3 -B benchmark_maps.py --root "$root" --variants "$out/variants" --bots v9 \
  --opponents atlas --rules repo --csv "$out/unseen9.csv"
python3 -B report_phase8.py
python3 -B report_phase8.py --verify
```

Trong lần đo này, A và C của V9 được chạy một lần vì mọi cấu hình sách chỉ tác động lên B. Toàn bộ 120 ván B của cấu hình kiểm tra nhiều phản ứng được đưa vào bảng chính. Toàn bộ 120 ván B của cấu hình một phản ứng và 96 ván B của hai cấu hình còn lại đưa vào đối chứng. Hai cột đo riêng sách mới được chuẩn hóa thành 0 cho V8.1. Khi lọc CSV, chọn một bộ luật, một cặp bot và `first=1` để đếm mỗi trận đúng một lần. Không cộng các dòng tổng với dòng nhóm hoặc từng sân.
