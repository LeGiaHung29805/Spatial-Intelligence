# Dữ liệu, huấn luyện và dự báo AI

[Trang dự án](../README.md) · [Demo Yagi trực tiếp](yagi-demo.md) · [Kiến trúc](architecture.md) · [Hướng dẫn chạy](quickstart.md)

Guard Bát Xát giải hai bài toán học khác nhau. **LSTM** học diễn biến lũ từ chuỗi ngày. **Random Forest** chấm nguy cơ sạt lở cho từng vị trí từ đặc trưng địa hình và thời tiết. Điểm mô hình, độ sâu ngập và tuyến sơ tán có đơn vị tính và phép đánh giá riêng.

## 1. Chuẩn bị dữ liệu và nhãn

| Lớp dữ liệu | Đặc trưng đưa vào mô hình | Kiểm soát khi ghép |
| --- | --- | --- |
| Mưa ERA5, CHIRPS và số đo trạm đủ điều kiện | Mưa ngày, tích lũy 3–5 ngày, mưa đại diện lưu vực | Giữ giá trị từng nguồn, đơn vị, khoảng thời gian tích lũy và độ phủ. Đối chiếu tổng giờ, tổng ngày và tổng nhiều ngày theo cửa sổ tương thích. |
| Độ ẩm đất và trạng thái lưu vực | Độ ẩm, chỉ báo tương tác mưa–đất, mưa hiệu dụng, dòng chảy mô hình | Phân biệt dữ liệu đo được với đặc trưng suy ra. Bốn tọa độ lấy mưa là điểm đầu vào. Phạm vi tác động GIS được xác định riêng. |
| Bản tin mưa và lưu lượng GloFAS | Mưa dự báo theo hạn và bộ nhớ lưu lượng có độ trễ | Khóa theo ngày phát hành `D`. Mưa dự báo cho `D+1` có thể dùng nếu bản tin đã có ở `D`. Mưa quan trắc xảy ra sau `D` nằm ngoài cửa sổ đầu vào. |
| DEM, lớp phủ, mạng nước và công trình | Cao độ, độ dốc, lớp phủ, khoảng cách tới nước | Ghi hệ tọa độ và độ phân giải, giữ thứ tự cột của artifact, kiểm tra giá trị thiếu trước khi ghép dữ liệu theo vị trí. |

Kiểm toán phát hiện **77,04%** ngày có mưa trong bản ban đầu trùng giá trị ở cả bốn điểm. Nhóm phục hồi từ một nguồn ERA5 nhất quán và bổ sung ngày khuyết. Tỷ lệ trùng còn **0,03%** trong bản phục hồi. Bản gốc, nguồn thay thế, checksum và cờ chất lượng được lưu để truy vết. Đặc trưng tích lũy được tính lại sau khi sửa chuỗi mưa. [Mã hợp nhất dữ liệu lũ](../src/module2_prediction/04_flood_data_fusion.py)

**Định nghĩa nhãn theo đầu ra cần dự đoán.** Với đầu ra khởi phát lũ, `yₖ(D)=1` khi một đợt đã xác minh bắt đầu đúng vào ngày `D+k`. Nếu đợt lũ đang diễn ra, các ngày tiếp theo có thể hữu ích cho mục tiêu trạng thái ngập, còn nhãn khởi phát vẫn gắn với ngày bắt đầu. Ngày thiếu chứng cứ giữ trạng thái chưa xác nhận. Mẫu dương dùng để tập luyện, thời điểm đối chứng và bằng chứng sự kiện có vai trò riêng.

## 2. Stacked LSTM trong báo cáo nghiên cứu

Artifact gốc đã đối chiếu có đầu vào **`[batch, 5, 10]`**. Scaler chứa các nhóm cột về mưa ngày và tích lũy ở Bát Xát, tín hiệu mưa và tương tác có độ trễ ở Y Tý, mưa lưu vực và hai cột `sin_season`, `cos_season`. Cặp sin/cos giữ tính liên tục của mùa ở ranh giới giữa hai năm.

1. **Tạo mẫu theo thời gian.** Năm hàng liên tiếp tạo một tensor `5 × 10`. Mẫu được ghép với nhãn của ngày tiếp theo. Quy trình báo cáo chia các cửa sổ **80/20 theo thứ tự thời gian**.
2. **Cân bằng tập huấn luyện.** Chuyển tensor train từ `[N, 5, 10]` thành `[N, 50]` để SMOTE nội suy mẫu dương, rồi đưa về tensor 3D. Phần 20% cuối giữ nguyên dữ liệu thực.
3. **Học diễn biến trong cửa sổ.** LSTM **64 nút** trả chuỗi trạng thái cho tầng **32 nút**. Tầng hai rút cửa sổ thành một vector. Hai lớp dropout **0,30** giảm phụ thuộc vào một số nút. Dense sigmoid xuất một điểm trong khoảng 0–1. Artifact có **31.649 tham số**. Quy trình dùng Adam, binary cross-entropy và early stopping theo `val_loss`.
4. **Đọc kết quả theo thiết kế cũ.** Báo cáo ghi **77% precision**, **81% recall**, **79% F1** và **0,9712 ROC-AUC** trên phần kiểm thử theo mẫu. Script cổ điển công khai khớp Min-Max trước lúc chia cửa sổ và dùng phần cuối cho `validation_data`. Các số trên phù hợp để trích dẫn như kết quả lịch sử theo quy trình đó. Ở nhánh nghiên cứu sau, tách khâu fit scaler, hiệu chuẩn và kiểm thử theo thời gian giúp kiểm soát hai nguồn rò rỉ này. [Mã huấn luyện](../src/module2_prediction/05_train_lstm_flood.py) · [Mã đánh giá](../src/module2_prediction/05b_model_evaluation.py)

## 3. Huấn luyện nhiều hạn trong nhánh nghiên cứu V16

Kiến trúc V16 chia sẻ hai tầng LSTM **64 → 32** và dùng ba đầu ra sigmoid cho **D+1, D+2, D+3**. Cả ba đầu ra đọc chung tensor **`[batch, 5, 21]`**, với hợp đồng đặc trưng sau.

| Nhóm | Số cột | Nội dung |
| --- | ---: | --- |
| Trạng thái tại thời điểm phát | 9 | Mưa ngày, mưa 3 ngày, độ ẩm đất, mưa lưu vực, CN hiệu chỉnh, mưa hiệu dụng, dòng chảy mô hình và hai cột mùa vụ. |
| Bộ nhớ lưu lượng | 4 | Lưu lượng GloFAS ở thượng lưu, hạ lưu, vùng tích lũy và cực đại hạ lưu trong cửa sổ gần. Các cột đều có độ trễ. |
| Mưa dự báo có ngày phát hành | 8 | Mưa Bát Xát và mưa trung bình lưu vực ở ba hạn, cộng tổng và cực đại mưa lưu vực trên ba hạn. |

**Một fold được chạy theo thứ tự sau.**

1. Chọn các năm trước năm hiệu chuẩn làm phần train. Ví dụ train **trước 2022**, hiệu chuẩn **2022**, kiểm thử **2023**. Giữ riêng các giai đoạn sau theo thời gian phát.
2. Fit `RobustScaler` với quantile **10–90** trên các tensor train thực. Áp dụng cùng scaler cho dữ liệu tổng hợp, hiệu chuẩn và kiểm thử.
3. Với từng hạn `k`, lấy hai cửa sổ dương khác nhau của chính fold train và cùng hạn. Nội suy tại từng bước thời gian theo `X_mới=λX_a+(1−λ)X_b`, `λ∈[0,25; 0,75]`. Cấu hình lưu **64 biến thể trên mỗi cửa sổ cha**. Trọng số hiệu dụng của mẫu tổng hợp được chặn theo khối dương thực. Sổ nguồn lưu hai ngày phát của mẫu cha, hạn, hệ số nội suy và trọng số. Mẫu tổng hợp đóng góp **0 sự kiện độc lập** và nằm ngoài hiệu chuẩn, kiểm thử.
4. Huấn luyện với **binary focal loss** (`α=0,95, γ=2` ở cấu hình V16), dropout **0,30**, batch **32**, tối đa **35 epoch**, `shuffle=False` và early stopping patience **5**. Focal loss hạ trọng số tương đối của mẫu dễ để mô hình chú ý hơn đến các mẫu còn dự đoán sai.
5. Fit **Platt calibration theo từng hạn** trên giai đoạn hiệu chuẩn. Lấy điểm lớn nhất giữa ba hạn cho chính sách cảnh báo và kiểm tra cách bật/tắt theo ngưỡng và thời gian. Khóa chính sách trước khi chấm năm kiểm thử. Khi đánh giá vận hành, theo dõi riêng số đợt cảnh báo khớp sự kiện, số lần phát cảnh báo và số ngày báo trước.

Mốc nghiên cứu giữ **V16 + nhánh bổ sung Alpha090 đã hiệu chuẩn**. Nhánh bổ sung dùng quy tắc giãn tối thiểu bảy ngày để kiểm soát mật độ cảnh báo. Đây là dòng nghiên cứu cảnh báo nhiều hạn. Xem phần dưới để biết mô hình thực sự được gọi khi chạy giao diện Yagi.

## 4. Random Forest cho nguy cơ sạt lở

**Đầu vào.** Mỗi dòng ứng với một vị trí và một ngữ cảnh thời tiết. Sáu trường của artifact RF6 là **độ dốc, cao độ, khoảng cách tới nước, mưa ba ngày, độ ẩm đất và lớp phủ đất**. Mô hình cây giải quyết được các tương tác phi tuyến trên bảng và hỗ trợ rà soát đặc trưng nào đang chi phối kết quả.

**Tạo nhãn thực nghiệm.** Một thử nghiệm RF6 tái lập giao thức mô phỏng trên **1.000 điểm không gian**, tạo **100.000 kịch bản** từ mưa ba ngày trong khoảng **0–200 mm** và độ ẩm đất **0,3–0,9**. Nhãn theo quy tắc tăng theo độ dốc, mưa, mức gần nguồn nước và nhiễu đã định trước. Biến thể sáu đầu vào giúp pipeline đối chiếu được lớp phủ trong huấn luyện và suy luận. Nhãn mô phỏng được xác định bởi quy tắc, nên mức quan trọng của một cột còn phụ thuộc vào chính cách đặt nhãn.

**Cách hiểu kết quả.** Kết quả tái lập quy trình RF **gốc** là **98,76% accuracy** trên phần kiểm thử và **98,01% trung bình qua 5 fold** trên bộ kịch bản. Để đánh giá khái quát ngoài thực địa cần nhãn sạt lở quan trắc độc lập và chia theo khu vực hoặc sự kiện. Trong Yagi, RF6 nhận mưa ba ngày khoảng **244,60 mm**, vượt miền mô phỏng **0–200 mm** của giao thức trên. Điểm RF ở khung này được đọc như điểm kịch bản ngoài miền đã dùng để mô phỏng huấn luyện. [Mã Random Forest](../src/module2_prediction/02_train_random_forest.py)

## 5. Mô hình nào sinh ra điểm trên ảnh Yagi?

| Phần hiển thị | Nguồn hình thành và ý nghĩa |
| --- | --- |
| **LSTM 99,94/100 cho 10/09/2024** | Artifact runtime **#76** có một đầu ra và nhận **5 ngày × 21 cột**, đọc cửa sổ **05–09/09/2024**. Cột vào gồm mưa và độ ẩm ở Bát Xát, tín hiệu trễ ở ba điểm lân cận, mưa lưu vực, chỉ số nước suy dựng và mùa vụ. Kích thước tensor giống V16, còn tập cột và số đầu ra thuộc hợp đồng runtime riêng. |
| **RF6 #78 trên 17.950 công trình** | Suy luận theo sáu biến, có lớp phủ đất. Điểm cao nhất trong khung là **64,97/100**. Điểm theo nhà và đường phục vụ xếp hạng nguy cơ trong mô phỏng. |
| **307 nhà ngập và 650 đoạn đường bị chặn** | SCS-CN, cao độ mô phỏng **88 m** và phép giao không gian tạo lớp tác động. Cao độ mô phỏng và độ sâu tại một công trình là hai đại lượng riêng. AHP dùng lớp nguy cơ đường để tìm điểm và tuyến cho khung này. |

Ảnh Yagi được chụp khi ứng dụng thực sự chạy qua dữ liệu lịch sử. Snapshot có `trainingEligible=false` và được đánh dấu `DEMO`. Xem [ảnh từng màn hình và cách tái hiện](yagi-demo.md).
