# WallWar · V6.1 và V7 trên 18 bản đồ

**Khuyến nghị** Giữ V5.1 làm mặc định. Trên nhóm B, thử V7 khi gặp các bot nội bộ và so sánh V6.1 với V7 nếu gặp ATLAS. Trên C, V6 có thành tích trước ATLAS tốt nhất trong bốn bản. Khi chưa biết luật xây, đừng suy rộng từ kết quả của một bộ luật.

[Bảng tương tác](index.html) · [1.080 ván](games.csv) · [Tổng hợp theo nhóm và từng sân](summary.csv) · [Kiểm thử](tests.txt) · [Dấu kiểm tra mã đối chứng](baselines.sha256)

Mở `index.html` ở máy cá nhân để chọn đối thủ, luật, nhóm sân và sắp xếp theo chênh điểm. Tệp chứa dữ liệu của lần chạy trong báo cáo, không cần mạng.

## 1. Phương pháp

- Chạy lại toàn bộ sau khi môi trường được khởi tạo lại. Mỗi phép so sánh gồm 18 sân × 2 vị trí × 2 thứ tự đi = 72 ván. Ghép hai ván đổi lượt đi trên cùng vị trí thành một trận, cộng điểm rồi xét điểm thành và đất nếu bằng. Mỗi cặp có 36 trận, trong đó 12 trận mỗi nhóm. Không cộng số liệu thí điểm hay phiên trước vào kết quả.
- 6 cặp giữa 4 phiên bản chính, 1 cặp kiểm tra tác dụng của sách khai cuộc và 4 bot × 2 quy tắc khi gặp ATLAS. Tổng 15 phép so sánh, 540 trận, 1.080 ván. Dùng 100 lượt chung, hệ số tường/đất/thành 10/30/100. Cùng một sân xuất hiện nhiều lần. Kết quả mô tả 18 sân này, chưa đo khả năng tổng quát trên sân lạ.
- T/H/B là thắng/hòa/bại của bot bên trái. Tỷ lệ thắng tính trên tất cả các trận. Các cột A, B, C là số trận thắng trên 12. Δ là trung bình chênh lệch điểm của một ván sau khi áp dụng hệ số. Các cột được làm tròn riêng.
- Dùng lớp Atlas thật với `openings.json`, mã hỗ trợ trong `text.zip` và các sân từ `map.zip`. Phiên mới dùng `core.py` từ lần tải đầu do tệp cùng tên ở lần tải sau không truy cập được. Cả 18 sân được ATLAS nhận dạng. Bot mỗi đội được tạo mới cho từng ván. Mọi phép đo đều offline.
- Sau khi máy khởi động lại từ commit `3ad5b41`, các tệp chưa commit của phiên cũ không còn trong checkout. Đã khôi phục mã V5.1, V6 và các hàm phụ thuộc từ mã hiển thị trong phiên trước, giữ nguyên logic. SHA-256 của V5, `targets.py`, `endgame.py`, V3 và simulator khớp dấu cũ. Chỉ khôi phục phần Beam Search dùng chung của V4. Không còn dấu SHA-256 trước khi khởi động lại để chứng minh V5.1 và V6 giống từng byte. Đã đối chiếu kết quả của hai bản với báo cáo cũ, khớp cả 72 số trận thắng theo sân và luật, cùng 36 chênh điểm trung bình theo sân khi cho xây dưới chân đồng minh. Tệp `baselines.sha256` ghi lại mã dùng cho đợt đo mới.

## 2. Đấu nội bộ

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 – V5.1 | 18/2/16 | 50,00% | 34/4/34 | 6 | 7 | 5 | +76,2 |
| V6.1 – V5.1 | 20/0/16 | 55,56% | 35/0/37 | 6 | 9 | 5 | +142,8 |
| V6.1 – V6 | 18/0/18 | 50,00% | 37/0/35 | 7 | 7 | 4 | +115,8 |
| V7 – V5.1 | 20/0/16 | 55,56% | 35/0/37 | 6 | 11 | 3 | -95,6 |
| V7 – V6 | 21/0/15 | 58,33% | 41/0/31 | 8 | 10 | 3 | +12,6 |
| V7 – V6.1 | 14/0/22 | 38,89% | 28/0/44 | 4 | 9 | 1 | -310,4 |
| V7 tắt sách – V6 | 21/0/15 | 58,33% | 34/0/38 | 7 | 12 | 2 | -176,5 |

V6.1 và V7 cùng thắng V5.1 ở 20/36 trận. V6.1 có Δ điểm +142,8, còn V7 là −95,6 do một số ván thua đậm. V7 thắng V6 ở 21/36 trận và thua V6.1 ở 22/36 trận. Trên nhóm B, V7 thắng 11/12 trước V5.1, 10/12 trước V6 và 9/12 trước V6.1. Ở nhóm C, V7 chỉ thắng 1/12 khi gặp V6.1.

### Tác dụng của sách khai cuộc

Chỉ thay đổi một yếu tố khi gặp V6. Biến thể tắt sách vẫn mô phỏng sáu phương án. Cả hai bản dùng cùng sân, vị trí, thứ tự đi và mô hình đối thủ.

Khi bật sách, V7 vẫn thắng 21/36 trận nhưng tăng từ 34 lên 41 ván thắng và từ −176,5 lên +12,6 điểm/ván. Theo nhóm A/B/C, số trận thắng đổi từ 7/12/2 sang 8/10/3. Riêng ở B, tắt sách thắng đủ 12 trận. Đây là so sánh trước V6, chưa thử tắt sách với ATLAS. Sách giúp chênh điểm chung, chưa giúp tăng số trận thắng.

## 3. Đấu với ATLAS 24

### Luật gốc của repo

Simulator cấm xây trên ô có thợ ở đầu lượt.

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V5.1 | 15/0/21 | 41,67% | 32/0/40 | 6 | 1 | 8 | -134,0 |
| V6 | 15/0/21 | 41,67% | 30/0/42 | 5 | 0 | 10 | -96,5 |
| V6.1 | 17/0/19 | 47,22% | 30/0/42 | 6 | 3 | 8 | -148,6 |
| V7 | 8/0/28 | 22,22% | 20/0/52 | 3 | 4 | 1 | -499,3 |

V6.1 thắng nhiều trận nhất trước ATLAS theo luật này, nhưng vẫn dưới 50%. V6.1 thắng 30 ván đơn trên 72, bằng V6. Số trận thắng khác nhau do cách cộng điểm hai ván. Trên C, V7 thua 11/12 trận, trung bình kém 440 điểm/ván. Trong đó, điểm thành hụt 237,5 và đất hụt 180.

### Khi cho phép xây dưới chân đồng minh ★

Lớp `AllyBuildSimulator` thay đúng quy tắc thực thi này cho cả hai đội, sau phá và trước cập nhật lãnh thổ. Mã chiến thuật và mô phỏng nội bộ của từng bot giữ nguyên. Chưa xác minh server dùng luật nào.

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V5.1 | 17/0/19 | 47,22% | 34/0/38 | 6 | 1 | 10 | -107,4 |
| V6 | 17/0/19 | 47,22% | 31/0/41 | 5 | 1 | 11 | -95,1 |
| V6.1 | 16/0/20 | 44,44% | 29/0/43 | 6 | 3 | 7 | -169,9 |
| V7 | 7/0/29 | 19,44% | 15/0/57 | 3 | 3 | 1 | -573,3 |

Trong bảng sau, chỉ cột “Trận không lỗi” loại cả trận nếu một trong hai ván có lệnh ATLAS thất bại theo luật repo. Các bot có tập trận còn lại khác nhau. Ba cột cuối dùng đủ 72 ván của từng bot. “Ván đổi điểm” tính khi điểm của ít nhất một bên thay đổi giữa hai bộ luật.

| Bot | Trận không lỗi | Ván đổi điểm | Trận đổi kết quả | Số lệnh xây vào ô đồng minh ★ |
| --- | ---: | ---: | ---: | ---: |
| V5.1 | 9/0/9 | 20 | 2 | 27 |
| V6 | 11/0/10 | 17 | 2 | 22 |
| V6.1 | 11/0/12 | 16 | 1 | 23 |
| V7 | 3/0/13 | 24 | 1 | 35 |

## 4. Trọng tâm nhóm B

| Bot / luật | Trận | Δ tổng | Δ tường | Δ đất | Δ thành | Lặp/ván | Di chuyển/ván |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V5.1 | 1/0/11 | -545,4 | -31,2 | -347,5 | -166,7 | 58,92 | 56,50 |
| V6 | 0/0/12 | -443,3 | -7,9 | -281,2 | -154,2 | 64,38 | 54,58 |
| V6.1 | 3/0/9 | -442,1 | +18,3 | -418,8 | -41,7 | 0,58 | 73,29 |
| V7 | 4/0/8 | -265,0 | +25,4 | -148,8 | -141,7 | 1,12 | 71,42 |
| V5.1 ★ | 1/0/11 | -523,3 | -36,7 | -345,0 | -141,7 | 58,79 | 56,21 |
| V6 ★ | 1/0/11 | -465,4 | -23,3 | -296,2 | -145,8 | 65,96 | 54,04 |
| V6.1 ★ | 3/0/9 | -356,2 | +18,3 | -353,8 | -20,8 | 0,71 | 72,75 |
| V7 ★ | 3/0/9 | -315,8 | +21,7 | -162,5 | -175,0 | 1,25 | 71,38 |

“Lặp” đếm cặp (loại lệnh xây hoặc phá, ô đích) trùng nhau ở hai lượt riêng liên tiếp của đội. Thợ thực hiện có thể khác nhau. Một số lần lặp là phòng thủ có ích. “Di chuyển” đếm lệnh MOVE của toàn đội mỗi ván.

- **V6.1** giảm số lần lặp từ 64,38 xuống 0,58 so với V6 theo luật repo. Chênh điểm thành cải thiện 112,5 điểm, nhưng điểm đất giảm thêm 137,5. Ba trận thắng mới chỉ đưa chênh lệch trung bình từ −443,3 lên −442,1. Giảm lặp chưa giải quyết được việc giữ đất.
- **V7** tăng số trận thắng trước ATLAS từ 0/12 của V6 lên 4/12 theo luật repo. Điểm đất cải thiện 132,5 điểm và điểm tường cải thiện 33,3. Khi cho xây dưới chân đồng minh, V7 và V6.1 cùng thắng 3/12. Mỗi trận ở một nhóm tương ứng 8,33 điểm phần trăm nên một trận chênh lệch chưa đủ để khẳng định ưu thế ổn định.
- **Diễn biến** Theo luật repo, V7 hụt 352,5 điểm ở lượt 50. Mức hụt giảm xuống 77,9 ở lượt 80 rồi tăng trở lại 265,0 khi kết thúc. Nên thử bảo vệ vùng trong 20 lượt chung cuối và so sánh với phương án hiện tại. Các mốc điểm chỉ cho biết lúc mất lợi thế, chưa xác định được nguyên nhân cụ thể.

| Sân B | V6.1 Δ cuối | V7 Δ lượt 20 | V7 Δ lượt 50 | V7 Δ lượt 80 | V7 Δ cuối | Δ đất V7 | Δ thành V7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B11 | -152,5 | -27,5 | -220,0 | -210,0 | -197,5 | -75,0 | -125,0 |
| B13 | -1037,5 | -192,5 | -140,0 | +200,0 | -240,0 | -112,5 | -150,0 |
| B15 | -830,0 | -70,0 | -337,5 | +47,5 | +145,0 | -45,0 | +100,0 |
| B17 | -147,5 | -170,0 | -662,5 | -295,0 | -272,5 | -60,0 | -250,0 |
| B21 | -347,5 | -97,5 | -345,0 | -110,0 | -855,0 | -397,5 | -400,0 |
| B25 | -137,5 | -22,5 | -410,0 | -100,0 | -170,0 | -202,5 | -25,0 |
| B | -442,1 | -96,7 | -352,5 | -77,9 | -265,0 | -148,8 | -141,7 |

B15 là sân B duy nhất V7 có Δ cuối dương, +145,0 điểm/ván. Trên B13, V7 từ dẫn 200 điểm ở lượt 80 thành thua 240 điểm. B21 giảm từ −110 xuống −855, trong khi V6.1 vẫn thắng một trong hai trận ở đó. B11 chưa có bản mới nào thắng một trận trước ATLAS.

## 5. Đối chiếu từng sân

Mỗi ô là số trận thắng trên 2 của bot bên trái, ví dụ 7 – 6.1 là V7 gặp V6.1. ★ là luật cho xây dưới chân đồng minh.

| Sân | 6.1 – 5.1 | 6.1 – 6 | 7 – 5.1 | 7 – 6 | 7 – 6.1 | 6.1 – ATLAS | 7 – ATLAS | 6.1 – ATLAS ★ | 7 – ATLAS ★ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A11 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 1 | 0 |
| A13 | 1 | 1 | 1 | 2 | 1 | 1 | 1 | 1 | 1 |
| A15 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A17 | 1 | 2 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
| A21 | 1 | 1 | 0 | 1 | 0 | 2 | 0 | 2 | 0 |
| A25 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B11 | 2 | 1 | 2 | 2 | 1 | 0 | 0 | 0 | 0 |
| B13 | 0 | 0 | 2 | 1 | 2 | 0 | 1 | 0 | 1 |
| B15 | 1 | 0 | 1 | 1 | 1 | 0 | 1 | 0 | 1 |
| B17 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 1 |
| B21 | 2 | 2 | 2 | 2 | 2 | 1 | 0 | 1 | 0 |
| B25 | 2 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 0 |
| C11 | 0 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0 |
| C13 | 2 | 1 | 0 | 0 | 0 | 2 | 0 | 1 | 0 |
| C15 | 0 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 0 |
| C17 | 0 | 0 | 1 | 1 | 1 | 0 | 1 | 0 | 1 |
| C21 | 2 | 1 | 0 | 0 | 0 | 2 | 0 | 2 | 0 |
| C25 | 1 | 2 | 0 | 0 | 0 | 2 | 0 | 2 | 0 |

## 6. Thuật toán và kiểm thử

[V6.1](../../python/bot_v61.py) giữ phân công thợ, Beam Search, dự đoán của V6 và mô phỏng tàn cuộc. Bot lưu ba lượt riêng gần nhất. Lệnh lặp trong vùng nguy hiểm bị giảm trọng số, thợ bớt đi ngược về vị trí cũ, ưu tiên lấy đất địch và mở đường qua tường cạnh đất đối phương. Phần điều chỉnh do dự báo giữ 35% mức tác động ban đầu. Sau lỗi gửi hoặc nhảy lượt, bộ nhớ được đặt lại trước quyết định mới.

[V7](../../python/bot_v7.py) bổ sung các thành phần sau.

1. [Sách khai cuộc](../../python/openings_v7.json) có 72 mục theo địa hình, vị trí xuất phát của thợ và thứ tự đi. [Huấn luyện](../../train_openings.py) dùng 5 chính sách tự đấu với 5 cách đáp trả trong 24 lượt chung, tổng cộng 1.800 đoạn khai cuộc. Chọn phương án tối đa hóa tổng chênh lệch cộng kết quả xấu nhất. Không dùng nhật ký đấu ATLAS. Mười lượt riêng đầu được thưởng điểm ưu tiên giảm dần. Khi không nhận dạng được bàn hoặc khác hệ số, V7 bỏ ưu tiên này.
2. [Mô phỏng](../../python/frontier.py) biểu diễn các tập ô bằng số nguyên, cập nhật vùng kín và đất tồn tại sau khi hở tường. Bot so sánh lệnh nền V6.1 và năm chính sách triển khai trong tối đa 14 lượt chung, dựa trên kiểu đáp trả dự đoán. Ba lượt riêng cuối vẫn dùng mô phỏng tàn cuộc của V6.1.
3. 22 kiểm thử đạt, gồm 1.000 lượt trên 10 sân ngẫu nhiên so sánh tường, đất, thợ và điểm với simulator gốc, thử hai vị trí, luật đồng minh, lệnh phối hợp, kết thúc ván, lỗi POST, lặp lượt, ván chạy xen kẽ và thiếu khai cuộc. Các kiểm thử mô phỏng xác nhận tính đúng đắn trên những chuỗi đã kiểm tra, không chứng minh chất lượng chiến thuật.

### Thời gian và lỗi

Số liệu thời gian ở phía bot bên trái, chỉ tính hàm quyết định. Mỗi hàng đo 3.600 quyết định. Chạy song song trên máy dùng chung CPU, không gồm mạng. ATLAS được xét đủ nhánh theo chế độ offline bằng cách bỏ `turnSeconds`. Ngưỡng 1.500 ms của ATLAS chỉ dùng để ghi nhận, không trừ điểm.

| Bot – đối thủ | Vị trí 1 | Vị trí 2 | TB (ms) | Max (ms) | Đứng yên | Lỗi ATLAS | ATLAS quá hạn |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 – V5.1 | 7/1/10 | 11/1/6 | 8,62 | 87,65 | 0 | 0 | 0 |
| V6.1 – V5.1 | 8/0/10 | 12/0/6 | 11,08 | 157,69 | 0 | 0 | 0 |
| V6.1 – V6 | 7/0/11 | 11/0/7 | 13,31 | 171,05 | 0 | 0 | 0 |
| V7 – V5.1 | 8/0/10 | 12/0/6 | 21,84 | 147,05 | 0 | 0 | 0 |
| V7 – V6 | 8/0/10 | 13/0/5 | 17,08 | 69,30 | 0 | 0 | 0 |
| V7 – V6.1 | 6/0/12 | 8/0/10 | 17,08 | 68,16 | 0 | 0 | 0 |
| V7 tắt sách – V6 | 10/0/8 | 11/0/7 | 51,49 | 231,95 | 0 | 0 | 0 |
| V5.1 – ATLAS | 7/0/11 | 8/0/10 | 8,76 | 194,23 | 0 | 95 | 0 |
| V6 – ATLAS | 6/0/12 | 9/0/9 | 14,26 | 282,93 | 0 | 44 | 0 |
| V6.1 – ATLAS | 9/0/9 | 8/0/10 | 17,31 | 231,39 | 0 | 32 | 0 |
| V7 – ATLAS | 1/0/17 | 7/0/11 | 49,37 | 276,73 | 0 | 59 | 0 |
| V5.1 – ATLAS ★ | 8/0/10 | 9/0/9 | 8,43 | 195,16 | 0 | 0 | 0 |
| V6 – ATLAS ★ | 6/0/12 | 11/0/7 | 13,92 | 168,82 | 0 | 0 | 0 |
| V6.1 – ATLAS ★ | 8/0/10 | 8/0/10 | 15,73 | 280,71 | 0 | 0 | 0 |
| V7 – ATLAS ★ | 1/0/17 | 6/0/12 | 51,57 | 255,04 | 0 | 0 | 0 |

Trong 1.080 ván, các bot repo không có lệnh thất bại, lượt dự phòng hoặc quyết định vượt 1,5 giây. Mức cao nhất khi V6.1 và V7 ở bên trái lần lượt là 280,71 và 276,73 ms. ATLAS có tổng cộng 230 lệnh thất bại theo luật gốc, số lượng khớp số lệnh xây nhắm vào ô có đồng minh trong từng ván. Khi cho phép hành động đó, ATLAS không có lệnh thất bại. ATLAS không vượt 1,5 giây trong lần đo lại. V7 chỉ thắng 1/18 trận ở vị trí 1 trước ATLAS theo cả hai luật. Vị trí 1 là phía xuất phát, mỗi trận đã đổi thứ tự đi.

## 7. Đề xuất thử tiếp

- Với B13 và B21, ghi lại tình trạng từng thành ở lượt 80, 90 và 100. So sánh mô phỏng phản công với nhánh bảo vệ thành đang sở hữu. Theo dõi Δ đất và thành riêng.
- Với nhóm C, lấy V6 làm đối chứng. Thử giới hạn việc ghi đè lệnh của V6 khi thợ đã sắp khép thành. Đánh giá riêng từng vị trí, đặc biệt vị trí 1 của V7.
- Không chọn bot theo từng sân rồi coi đó là một chiến thắng đã đo. Nếu xây bộ chọn chiến thuật tự động, cần kiểm tra bộ chọn trên các biến thể địa hình mới.

<a id="tai-lap"></a>

## 8. Tái lập

Chạy từ gốc repo, Python 3.12 và Bash. `report_maps.py --verify` kiểm tra hai CSV đã xuất bản mà không cần tệp của ATLAS. `games.csv` có một dòng mỗi ván theo góc nhìn bot bên trái. Lọc `first=1` khi đếm số trận. Các dòng nhóm, sân và tổng trong `summary.csv` chồng nhau, không cộng dồn. `index.html` lưu ảnh chụp dữ liệu của đợt này.

Thư mục `root` trỏ đến bộ tệp tin cậy do người dùng cung cấp, nằm ngoài Git. Các tệp cần có gồm 18 JSON trong `map/`, mã hỗ trợ trong `bot để test/boss_sieu_kho/text/` và gói `bot-wallwar-templates/python/bot/atlas/` gồm `__init__.py`, `player.py`, `profiles.py`, `commander.py`, `core.py`, `openings.json`.

```bash
root=../atlas-check
out=results/phase6
mkdir -p "$out"
python3 -B -m unittest discover -v
sha256sum -c reports/phase6/baselines.sha256
python3 -B train_openings.py --root "$root" --output "$out/book.json"
cmp python/openings_v7.json "$out/book.json"
python3 -B benchmark_maps.py --root "$root" --bots v5.1 v6 --opponents atlas --csv "$out/baselines.csv"
python3 -B benchmark_maps.py --root "$root" --bots v6.1 --opponents v5.1 v6 atlas --workers 3 --csv "$out/v61.csv"
python3 -B benchmark_maps.py --root "$root" --bots v7 --opponents atlas v5.1 v6 v6.1 \
  --maps B11 B13 B15 B17 B21 B25 A11 A13 A15 A17 A21 A25 C11 C13 C15 C17 C21 C25 --csv "$out/v7.csv"
python3 -B benchmark_maps.py --root "$root" --bots v7-no-book --opponents v6 --workers 1 --csv "$out/nobook.csv"
python3 -B benchmark_maps.py --root "$root" --bots v6 --opponents v5.1 --workers 1 --csv "$out/base.csv"
python3 -B report_maps.py
python3 -B report_maps.py --verify
```

Kết quả tạm từng trận được lưu cạnh CSV trong thư mục có đuôi `.matches`. Dùng lại lệnh khi bị ngắt. Mỗi lần đo mới sau thay đổi mã hoặc dữ liệu cần dùng thư mục kết quả mới hoặc di chuyển bộ cũ sang nơi khác trước khi chạy. Thứ tự chạy và số tiến trình ảnh hưởng đến thời gian đo.
