# Dữ liệu, huấn luyện và đánh giá

[Trang dự án](../README.md) · [Hướng dẫn chạy](quickstart.md) · [Kiến trúc và công nghệ](architecture.md)

Hai mô hình giải quyết hai kiểu tín hiệu. **LSTM** đọc diễn biến của một cửa sổ thời gian để học phản ứng có độ trễ của lưu vực. **Random Forest** ước lượng nguy cơ sạt lở từ đặc trưng vị trí kết hợp với trạng thái mưa và đất.

## Tạo bộ dữ liệu có thể truy vết

| Nguồn | Thông tin dùng | Điều cần giữ khi ghép |
| --- | --- | --- |
| ERA5 qua Open-Meteo, CHIRPS | Mưa tại bốn tọa độ lấy mẫu, tích lũy theo ngày | Nguồn gốc, đơn vị, cửa sổ thời gian, độ phủ và độ chênh giữa các nguồn. |
| Số đo trạm có đối chứng | Ràng buộc cục bộ cho các cửa sổ tương thích | Tổng 24 giờ, tổng nhiều ngày và số đo giờ được xử lý theo đúng cửa sổ. |
| Dữ liệu đất, DEM, lớp phủ, sông suối | Độ ẩm đất, cao độ, độ dốc, lớp phủ, khoảng cách tới nước | Hệ tọa độ, độ phân giải và cách gán giá trị về công trình hoặc vùng nghiên cứu. |
| Bản tin dự báo và GloFAS trong các thử nghiệm | Đầu vào mưa hoặc lưu lượng theo thời gian phát hành | Ngày phát hành, hạn dự báo và độ phủ cần khớp với câu hỏi được đánh giá. |

Nhóm phát hiện **77,04%** ngày có mưa ban đầu trùng giá trị ở bốn điểm. Phục hồi bằng nguồn ERA5 cố định và bù ngày khuyết đưa tỷ lệ trùng xuống **0,03%** trong bản phục hồi. Quy trình giữ bản gốc, checksum, dữ liệu thay thế và cờ chất lượng. Sau phục hồi, các đặc trưng tích lũy mưa và tương tác mưa–đất được tính lại.

Nhãn sự kiện phục vụ một mục đích riêng. Với đợt đã xác minh, thời điểm khởi phát và các ngày duy trì được xử lý theo vai trò của từng mục tiêu. Các ngày thiếu bằng chứng được giữ trạng thái chưa xác nhận. Quy tắc chuẩn hóa mưa được xây từ nguồn và cửa sổ thời gian để giữ tính độc lập với nhãn. [Mã hợp nhất dữ liệu lũ](../src/module2_prediction/04_flood_data_fusion.py)

## Stacked LSTM cho nguy cơ lũ

- **Đầu vào.** Mỗi mẫu là cửa sổ **5 ngày × 10 đặc trưng**. Các ngày gần nhau mang thông tin về mưa tích lũy, độ ẩm đất và phản ứng lưu vực.
- **Kiến trúc.** Hai lớp LSTM **64 và 32** đơn vị, dropout **0,30**, đầu ra sigmoid, tổng **31.649 tham số** trong artifact đã đối chiếu với báo cáo. LSTM phù hợp vì trạng thái bộ nhớ giữ được tác động từ các ngày trước trong cửa sổ.
- **Huấn luyện.** Quy trình báo cáo dùng chia **80/20 theo thời gian** và chỉ tạo mẫu SMOTE trên phần huấn luyện. Trong các thử nghiệm chuỗi sau này, dữ liệu tổng hợp được tạo bên trong từng tập huấn luyện, có nguồn gốc và giới hạn trọng số. Khi đánh giá theo thời điểm ra quyết định, đặc trưng phải có sẵn tại thời điểm phát dự báo.
- **Kết quả trong báo cáo.** Tập kiểm thử theo mẫu đạt **77% precision**, **81% recall**, **79% F1** và **0,9712 ROC-AUC**. Đánh giá khả năng bắt đầu một cảnh báo theo đợt lũ là một phép đo khác, có thêm yêu cầu về mốc phát, hạn dự báo và khớp sự kiện. [Mã huấn luyện LSTM](../src/module2_prediction/05_train_lstm_flood.py) · [Mã đánh giá](../src/module2_prediction/05b_model_evaluation.py)

## Random Forest cho nguy cơ sạt lở

Độ dốc, đất ẩm và mưa tích lũy tương tác theo cách khó biểu diễn bằng một ngưỡng tuyến tính đơn lẻ. Random Forest học các tương tác đó từ đặc trưng dạng bảng. Gộp dự đoán của nhiều cây giảm mức phụ thuộc vào một cây riêng lẻ. Mức đóng góp của đặc trưng giúp rà soát tín hiệu mà mô hình sử dụng.

| Nhóm | Sáu đầu vào của biến thể có lớp phủ |
| --- | --- |
| Địa hình và bề mặt | Độ dốc, cao độ, khoảng cách đến nước, lớp phủ đất |
| Trạng thái khí tượng | Mưa tích lũy ba ngày, độ ẩm đất |

Chạy lại quy trình gốc trên **100.000 kịch bản mô phỏng có nhãn theo quy tắc** cho **98,76% accuracy** trên phần kiểm thử và **98,01% trung bình qua 5 fold**. Số này mô tả hiệu năng trên bộ kịch bản; kiểm chứng ngoài thực địa cần nhãn sạt lở độc lập. [Mã Random Forest](../src/module2_prediction/02_train_random_forest.py)

## Đánh giá tích hợp

Trong lần phát lại khung Yagi **09/09/2024**, pipeline chấm **17.950 công trình** và xét **25.260 cạnh đường**. Kết quả kịch bản được kiểm tra xuyên suốt từ lớp nguy cơ tới tra cứu, điểm sơ tán và tuyến đường. Các số lượng thể hiện độ phủ xử lý của mô phỏng. Chất lượng phân loại được đọc ở đúng tập kiểm thử của từng mô hình. [Xem kiến trúc kết nối mô hình với bản đồ](architecture.md)
