# WallWar · V7.1 và V8 trên 18 sân

**Kết quả chính.** V7.1 và V8 đều thắng 20/36 trận trước ATLAS theo luật repo. Khi cho xây dưới chân đồng minh, V7.1 thắng 20/36 và V8 thắng 21/36. Cả hai giữ nguyên thành tích của V6 trên C. Trên B, V8 thắng 4/12 trước ATLAS theo mỗi bộ luật. Mục tiêu vượt 60% trước ATLAS trên cả 18 sân vẫn chưa đạt. Cần ít nhất 22/36 trận thắng.

[Bảng tra cứu ngoại tuyến](index.html) · [792 ván chính](games.csv) · [Tổng hợp theo sân](summary.csv) · [144 ván đối chứng trên B](control.csv) · [Tổng hợp đối chứng](control_summary.csv) · [Kiểm thử](tests.txt)

## 1. Cách triển khai

**[V7.1](../../python/bot_v71.py)** nhận dạng sân bằng chiều rộng, chiều cao và lớp địa hình cố định. Mã nhận dạng không phụ thuộc tên đối thủ, vị trí thợ, thứ tự đi hay điểm số. [Danh mục](../../python/terrain.json) chỉ chứa mã địa hình và tên sân. Bot chọn một chiến thuật khi nhận bàn lần đầu, giữ bộ nhớ riêng trong cả ván và chuyển xác nhận POST về đúng bot.

| Địa hình | V7.1 | V8 |
|---|---|---|
| A | V6.1 | V6.1 và kiểm tra phản công trong 20 lượt chung cuối |
| B | V7 có sách khai cuộc | V7 có sách khai cuộc và kiểm tra phản công trong 12 lượt chung cuối |
| C | V6 | V6 nguyên bản |
| Chưa nhận dạng | V5.1 | V5.1 |

**[V8](../../python/bot_v8.py)** so sánh phương án gốc với các phương án chiếm đất, chặn, tranh thành và thay một lệnh xây hoặc phá. Khi đổi lệnh một thợ, bot kiểm tra đích trùng và các lệnh phụ thuộc vào thợ phá tường. Mỗi phương án được thử với dự báo đã học và các kiểu phản công chiếm đất, tranh thành, chặn. Sau khi bỏ kiểu trùng còn ba hoặc bốn kịch bản. Mỗi kịch bản gồm tối đa sáu lượt chung tính cả nước đang xét.

- Khi còn hơn sáu lượt, đánh giá cả kỳ vọng, kịch bản xấu nhất, điểm tức thời và đất hở nằm trong tầm thợ địch. Nếu đang dẫn, trọng số kịch bản xấu nhất tăng từ 30% lên 50%.
- Trong sáu lượt cuối, ưu tiên số kịch bản có chênh điểm dương, sau đó xét mức tệ nhất và tổng chênh điểm. Lượt cuối cùng dùng trực tiếp mô phỏng tàn cuộc của bản nền. Nếu quá ít thời gian để so đủ kịch bản, bot giữ lệnh nền.
- Mô phỏng dùng phản ứng giả định, không truy cập mã chiến thuật hoặc lệnh tương lai của đối thủ. Khi thi đấu, các bot chỉ cần dữ liệu đi kèm trong `python/` và simulator của repo.

## 2. Cách đo

Bốn ván mỗi sân gồm hai vị trí × hai thứ tự đi. Mỗi trận cộng điểm hai ván cùng vị trí rồi phân xử theo điểm thành và đất khi hòa. T/H/B là thắng/hòa/bại theo góc nhìn bot bên trái. A, B, C là số trận thắng trên 12. Δ là chênh lệch điểm trung bình một ván sau khi nhân hệ số. Các cột làm tròn độc lập.

- 11 phép đối đầu × 18 sân × 4 ván = **792 ván chính**. Đo thêm 6 phép đối đầu × 6 sân B × 4 ván = **144 ván đối chứng**. Tổng 936 ván, không tính các lần chạy kiểm thử. Hai bộ luật chỉ áp dụng cho các cặp gặp ATLAS. Đấu nội bộ dùng luật repo.
- Cùng 100 lượt chung, hệ số tường/đất/thành 10/30/100 và ngân sách mềm 1,5 giây cho bot repo. ATLAS 24 dùng mã và sách khai cuộc người dùng cung cấp ở chế độ offline đủ nhánh. Mọi phép đo đều ngoại tuyến. Không đo độ trễ mạng hoặc xác minh luật máy chủ.
- Sân đã dùng để đề xuất cách chọn bot. Nhóm B cũng được dùng để chọn thời điểm phòng thủ. Kết quả là kiểm tra lại trên sân đã biết. Một trận trên 12 tương ứng 8,33 điểm phần trăm, nên tránh suy rộng từ chênh lệch một trận. Hai bộ luật có nhiều ván giống nhau, không cộng dồn để ước lượng tỷ lệ thắng.
- V6, V6.1, V7 và các thành phần nền giữ nguyên, kiểm tra bằng [SHA-256](baselines.sha256). Cả 288 ván V7.1 có đối chứng khác phiên bản tương ứng trong [báo cáo cũ](../phase6/README.md) đều khớp điểm hai bên. 72 ván còn lại của V7.1 là hai phía dùng cùng một chính sách trên cùng sân. Kết quả khi đó vẫn có thể khác giữa hai vị trí.

## 3. Đối đầu nội bộ

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V7.1 – V6 | 22/2/12 | 61,11% | 44/4/24 | 7 | 10 | 5 | +286,0 |
| V7.1 – V6.1 | 23/0/13 | 63,89% | 45/0/27 | 6 | 9 | 8 | +167,6 |
| V7.1 – V7 | 23/0/13 | 63,89% | 47/0/25 | 8 | 6 | 9 | +413,6 |
| V8 – V6 | 22/2/12 | 61,11% | 44/4/24 | 7 | 10 | 5 | +311,7 |
| V8 – V6.1 | 23/0/13 | 63,89% | 47/0/25 | 6 | 9 | 8 | +225,8 |
| V8 – V7 | 23/0/13 | 63,89% | 47/0/25 | 8 | 6 | 9 | +419,3 |
| V8 – V7.1 | 17/2/17 | 47,22% | 37/4/31 | 6 | 6 | 5 | +41,4 |

Hai bản mới có cùng số trận thắng, hòa và thua trước từng đối thủ V6, V6.1 và V7. Cả hai thắng V6 ở 10/12 trận trên B và 5/12 trên C. Khi đấu V6 trên C, cả hai phía thực chất dùng V6. Cặp này giúp đo ảnh hưởng của vị trí và không phải bằng chứng một chính sách mạnh hơn chính nó.

Đấu trực tiếp, mỗi bên thắng 17 trận và hòa 2. V8 thắng nhiều ván đơn hơn (37 so với 31) và hơn trung bình 41,4 điểm/ván. Điều này chưa đủ để kết luận V8 mạnh hơn V7.1 theo thể thức cộng hai ván. Mặc định của ứng dụng vẫn là V5.1. Khi chơi trên bộ 18 sân này, ưu tiên thử V8 nếu muốn giảm mức mất điểm cuối ván, hoặc V7.1 để đánh giá bộ chọn nguyên bản.

## 4. Đối đầu ATLAS

Các hàng V6, V6.1 và V7 trong hai bảng sau lấy từ [lần đo trước](../phase6/games.csv), không cộng vào 936 ván mới. V7.1 và V8 được chạy đủ cả 18 sân. Để so sánh riêng các sân B, xem phần 5.

### Luật repo

Cấm xây trên ô có thợ ở đầu lượt.

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 | 15/0/21 | 41,67% | 30/0/42 | 5 | 0 | 10 | -96,5 |
| V6.1 | 17/0/19 | 47,22% | 30/0/42 | 6 | 3 | 8 | -148,6 |
| V7 | 8/0/28 | 22,22% | 20/0/52 | 3 | 4 | 1 | -499,3 |
| V7.1 | 20/0/16 | 55,56% | 38/0/34 | 6 | 4 | 10 | -39,2 |
| V8 | 20/0/16 | 55,56% | 38/0/34 | 6 | 4 | 10 | +16,7 |

### Cho xây dưới chân đồng minh ★

Đổi một quy tắc thực thi lệnh cho cả hai bên, giữ nguyên chiến thuật của từng bot. Ký hiệu ★ được dùng xuyên suốt báo cáo.

| Bot | Trận T/H/B | Thắng | Ván T/H/B | A /12 | B /12 | C /12 | Δ điểm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 | 17/0/19 | 47,22% | 31/0/41 | 5 | 1 | 11 | -95,1 |
| V6.1 | 16/0/20 | 44,44% | 29/0/43 | 6 | 3 | 7 | -169,9 |
| V7 | 7/0/29 | 19,44% | 15/0/57 | 3 | 3 | 1 | -573,3 |
| V7.1 | 20/0/16 | 55,56% | 36/0/36 | 6 | 3 | 11 | -66,1 |
| V8 | 21/0/15 | 58,33% | 37/0/35 | 6 | 4 | 11 | +33,6 |

Với luật repo, cả hai bản mới hơn V6 năm trận thắng. V7.1 phục hồi lợi thế trên C nhờ chuyển về V6. Khi cho xây dưới chân đồng minh, chênh lệch một trận giữa V8 và V7.1 đến từ B. Không có thêm trận thắng ở A hoặc C.

## 5. Nhóm B và việc bảo toàn nhóm C

| Bot / luật | Trận B | Δ tổng | Δ tường | Δ đất | Δ thành | Δ lượt 80 | Δ sau lượt 80 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 | 0/0/12 | -443,3 | -7,9 | -281,2 | -154,2 | -340,0 | -103,3 |
| V6.1 | 3/0/9 | -442,1 | +18,3 | -418,8 | -41,7 | -155,8 | -286,2 |
| V7 | 4/0/8 | -265,0 | +25,4 | -148,8 | -141,7 | -77,9 | -187,1 |
| V7.1 | 4/0/8 | -265,0 | +25,4 | -148,8 | -141,7 | -77,9 | -187,1 |
| V8 | 4/0/8 | -173,3 | +23,8 | -101,2 | -95,8 | -77,9 | -95,4 |
| V6 ★ | 1/0/11 | -465,4 | -23,3 | -296,2 | -145,8 | -327,5 | -137,9 |
| V6.1 ★ | 3/0/9 | -356,2 | +18,3 | -353,8 | -20,8 | -145,0 | -211,2 |
| V7 ★ | 3/0/9 | -315,8 | +21,7 | -162,5 | -175,0 | -107,9 | -207,9 |
| V7.1 ★ | 3/0/9 | -315,8 | +21,7 | -162,5 | -175,0 | -107,9 | -207,9 |
| V8 ★ | 4/0/8 | -253,8 | +17,5 | -121,2 | -150,0 | -107,9 | -145,8 |

### Diễn biến sáu sân B trước ATLAS theo luật repo

“Cải thiện” bằng Δ cuối V8 trừ Δ cuối V7.1. Lượt 80 là mốc chung trước khi hai bot bắt đầu khác nhau. “Đổi lệnh/ván” đếm số lượt riêng V8 thay bộ lệnh nền sau so sánh phản công.

| Sân | Δ lượt 80 | Δ cuối 7.1 | Δ cuối 8 | Cải thiện | Δ đất 8 | Δ thành 8 | Đổi lệnh/ván |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B11 | -210,0 | -197,5 | -110,0 | +87,5 | -45,0 | -75,0 | 1,50 |
| B13 | +200,0 | -240,0 | -197,5 | +42,5 | -45,0 | -175,0 | 0,75 |
| B15 | +47,5 | +145,0 | +190,0 | +45,0 | -52,5 | +150,0 | 1,75 |
| B17 | -295,0 | -272,5 | -275,0 | -2,5 | -82,5 | -225,0 | 1,00 |
| B21 | -110,0 | -855,0 | -687,5 | +167,5 | -247,5 | -375,0 | 3,75 |
| B25 | -100,0 | -170,0 | +40,0 | +210,0 | -135,0 | +125,0 | 1,50 |

**B25** có cải thiện lớn nhất. Từ cùng mức −100 điểm ở lượt 80, V7.1 kết thúc ở −170 còn V8 đạt +40. Đây cũng là sân đem lại trận thắng tăng thêm của V8 với luật ★. B17 giảm nhẹ 2,5 điểm/ván. Trên B21, V8 giữ được thêm 167,5 điểm nhưng vẫn thua cả hai trận. B11 cũng chưa có trận thắng. B13 từ dẫn 200 điểm chuyển thành kém 197,5 điểm. Ưu tiên kiểm tra việc giữ thành và đất của B13 trước thời điểm V8 bắt đầu can thiệp.

Trên toàn nhóm B theo luật repo, V8 thu hẹp mức hụt 91,7 điểm/ván so với V7.1. Phần lớn đến từ điểm đất và điểm thành, trong khi chênh lệch điểm tường giảm nhẹ. V8 chưa tăng số trận thắng theo luật này. Theo luật ★, V8 cải thiện cả số trận và chênh điểm. Nhóm B vẫn là nhóm yếu nhất trước ATLAS.

### Chọn thời điểm phòng thủ

Hai cấu hình thử cùng đối thủ và vị trí. Bản thử sớm mở kiểm tra khi còn 30 lượt, thưởng cho phương án nền 0,45 lần điểm đất khi còn hơn 6 lượt. Bản chính thức kiểm tra trong 12 lượt cuối và tăng mức thưởng này lên 1,5 lần trên B. Đây là thay đổi kết hợp, chưa tách riêng tác dụng của thời điểm và trọng số.

| Đối thủ B | 30 lượt | 12 lượt | Δ điểm 30 | Δ điểm 12 | Đổi lệnh 30 | Đổi lệnh 12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V6 | 9/0/3 | 10/0/2 | +574,6 | +635,8 | 6,21 | 1,62 |
| V6.1 | 9/0/3 | 9/0/3 | +155,0 | +332,9 | 4,50 | 1,42 |
| V7 | 6/0/6 | 6/0/6 | +36,7 | -10,8 | 5,88 | 1,54 |
| V7.1 | 6/0/6 | 6/0/6 | +36,7 | -10,8 | 5,88 | 1,54 |
| ATLAS | 2/0/10 | 4/0/8 | -237,5 | -173,3 | 8,88 | 1,71 |
| ATLAS ★ | 2/0/10 | 4/0/8 | -344,6 | -253,8 | 8,71 | 1,67 |

Bản 12 lượt được chọn chung cho cả sáu sân B vì thắng ATLAS nhiều hơn theo cả hai luật. Dữ liệu 12 lượt nằm trong 792 ván chính. Tệp `control.csv` chỉ chứa bản 30 lượt. Không chọn cấu hình riêng theo từng sân hoặc theo tên đối thủ.

### Nhóm C

Cả hai phiên bản thắng ATLAS **10/12** theo luật repo và **11/12** theo luật cho xây. Mỗi ván trên C khi gặp cùng đối thủ, vị trí và thứ tự đi cho cùng tổng điểm và cùng ba thành phần giữa V7.1 và V8. Đây là kết quả tái sử dụng V6. V8 không áp dụng phần mô phỏng phản công trên C.

## 6. Đối chiếu 18 sân

Mỗi ô là số trận thắng trên 2. Ví dụ 8–6.1 là V8 đấu V6.1. AT là ATLAS, ★ là luật cho xây dưới chân đồng minh.

| Sân | 7.1–6 | 8–6 | 7.1–6.1 | 8–6.1 | 7.1–7 | 8–7 | 8–7.1 | 7.1–AT | 8–AT | 7.1–AT ★ | 8–AT ★ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A11 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A13 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A15 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| A17 | 2 | 2 | 1 | 1 | 2 | 2 | 1 | 0 | 0 | 0 | 0 |
| A21 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 2 | 2 | 2 | 2 |
| A25 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B11 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| B13 | 1 | 1 | 2 | 2 | 1 | 0 | 0 | 1 | 1 | 1 | 1 |
| B15 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B17 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| B21 | 2 | 2 | 2 | 2 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| B25 | 2 | 2 | 2 | 2 | 1 | 2 | 2 | 1 | 1 | 0 | 1 |
| C11 | 0 | 0 | 2 | 2 | 1 | 1 | 0 | 2 | 2 | 2 | 2 |
| C13 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 2 | 2 | 2 | 2 |
| C15 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| C17 | 1 | 1 | 2 | 2 | 1 | 1 | 1 | 1 | 1 | 2 | 2 |
| C21 | 1 | 1 | 1 | 1 | 2 | 2 | 1 | 2 | 2 | 2 | 2 |
| C25 | 1 | 1 | 0 | 0 | 2 | 2 | 1 | 2 | 2 | 2 | 2 |

## 7. Thời gian và kiểm tra

| Cặp | Vị trí 1 | Vị trí 2 | TB ms | Max ms | Lỗi ATLAS | ATLAS >1,5 s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V7.1 – V6 | 9/1/8 | 13/1/4 | 27,72 | 254,84 | 0 | 0 |
| V7.1 – V6.1 | 9/0/9 | 14/0/4 | 33,74 | 370,29 | 0 | 0 |
| V7.1 – V7 | 9/0/9 | 14/0/4 | 32,78 | 269,15 | 0 | 0 |
| V8 – V6 | 9/1/8 | 13/1/4 | 25,66 | 432,37 | 0 | 0 |
| V8 – V6.1 | 10/0/8 | 13/0/5 | 25,69 | 269,27 | 0 | 0 |
| V8 – V7 | 9/0/9 | 14/0/4 | 22,49 | 284,39 | 0 | 0 |
| V8 – V7.1 | 7/1/10 | 10/1/7 | 20,55 | 252,53 | 0 | 0 |
| V7.1 – ATLAS | 8/0/10 | 12/0/6 | 14,81 | 163,16 | 42 | 0 |
| V8 – ATLAS | 8/0/10 | 12/0/6 | 35,71 | 312,54 | 40 | 0 |
| V7.1 – ATLAS ★ | 8/0/10 | 12/0/6 | 15,21 | 191,54 | 0 | 0 |
| V8 – ATLAS ★ | 8/0/10 | 13/0/5 | 34,56 | 356,39 | 0 | 1 |

- 32 kiểm thử tự động đạt. [Trình kiểm tra](../../report_phase7.py) xác nhận đủ từng cặp vị trí và lượt đi, tổng điểm và phân xử trận, đường chọn chiến thuật, điểm ở các mốc trước khi V8 can thiệp và tính nhất quán của nhóm C. Đã chạy lại 16 ván trên B11 và B13 với hai cấu hình đóng gói, so sánh điểm số và toàn bộ chỉ số CSV ngoài thời gian. Không lưu chuỗi lệnh từng lượt.
- Trong 936 ván, bot repo không có lệnh lỗi, quyết định quá 1,5 giây hoặc lượt dùng phương án dự phòng. Lượt lâu nhất của hai bot mới ở phía được đo là 432,366 ms. Trong 792 ván chính, V8 thực hiện 38.688 đánh giá kịch bản và thay bộ lệnh nền 993 lượt. Mỗi kịch bản là một cặp phương án và phản ứng, không nhất thiết dẫn đến bàn khác nhau.
- ATLAS có 82 lệnh lỗi trong loạt chính và 17 trong loạt đối chứng, đều theo luật repo. Số lỗi khớp số lệnh xây nhắm vào ô đồng minh ở từng ván. Luật ★ không ghi nhận lỗi. Một lượt ATLAS trên A25 mất 1.686,154 ms, được tính điểm bình thường theo quy ước offline.
- V8 cùng một cấu hình trên A và C trong suốt thí nghiệm. Mọi sân B được đo cả hai cấu hình. Báo cáo chính kết hợp dữ liệu A và C với toàn bộ B của bản 12 lượt. Các hàng B còn lại lưu riêng để kiểm tra. Mã đã đóng gói hỗ trợ tái lập hai cấu hình bằng `v8` và `v8-early` trong benchmark.

<a id="tai-lap"></a>
## 8. Cách tái lập

Chạy ở thư mục gốc repo với Python 3.12. Không cần ATLAS để kiểm tra CSV đã xuất bản. `games.csv` có một dòng mỗi ván theo phía bot bên trái. Lọc cặp bot, luật và `first=1` để đếm mỗi trận đúng một lần. Không cộng dồn dòng tổng, dòng nhóm và dòng từng sân trong bảng tổng hợp. Mở `index.html` trong trình duyệt để xem dữ liệu ngoại tuyến của lần đo này.

```bash
python3 -B -m unittest discover -v
sha256sum -c reports/phase7/baselines.sha256
python3 -B report_phase7.py --verify
```

Để chạy mới, dùng thư mục ATLAS bố trí như [bộ đo giai đoạn trước](../phase6/README.md#tai-lap). Trong ZIP, `Bot_Wall_War/` và `atlas-check/` nằm cạnh nhau. Lệnh sau giả định dùng Bash và thư mục kết quả trống. Nếu bị gián đoạn, chạy lại cùng lệnh để dùng các trận đã lưu. Sau khi sửa bot hay dữ liệu, hãy chuyển thư mục kết quả cũ sang tên khác trước khi chạy.

```bash
root=../atlas-check
out=results/phase7
mkdir -p "$out"
python3 -B index_terrain.py --root "$root" --output "$out/catalog.json"
cmp python/terrain.json "$out/catalog.json"
python3 -B benchmark_maps.py --root "$root" --bots v7.1 --opponents atlas v6 v6.1 v7 --csv "$out/v71.csv"
python3 -B benchmark_maps.py --root "$root" --bots v8 --opponents atlas v6 v6.1 v7 v7.1 --csv "$out/v8_final.csv"
python3 -B benchmark_maps.py --root "$root" --bots v8-early --opponents atlas v6 v6.1 v7 v7.1 \
  --maps B11 B13 B15 B17 B21 B25 --csv "$out/control.csv"
python3 -B report_phase7.py
python3 -B report_phase7.py --verify
```

Các cặp được chạy song song trong phiên đo, thời gian quyết định sẽ dao động theo tải CPU. `scenarios` đếm số kịch bản phản công đã đánh giá, `overrides` đếm lượt đổi bộ lệnh và `late_changes` đếm các lượt đổi từ sau 80 lượt chung. `control.csv` dùng cùng nhãn V8 để ghép các cặp tương ứng với dữ liệu chính.
