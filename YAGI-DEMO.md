# Yagi tại Bát Xát · Ảnh chụp từ hệ thống đang chạy

[Trang dự án](README.md) · [Dữ liệu và huấn luyện AI](MODELING.md) · [Kiến trúc](ARCHITECTURE.md) · [Hướng dẫn chạy](QUICKSTART.md)

Sáu ảnh dưới đây được chụp trực tiếp từ frontend Next.js, backend Spring Boot và AI FastAPI chạy trên localhost. Khung được chạy là **09/09/2024**. Ứng dụng dùng một snapshot `DEMO` cho phép tái hiện dữ liệu lịch sử trên giao diện người dân. Snapshot không được đưa vào tập huấn luyện.

## 1. Trang tái hiện bão Yagi

Trang trình diễn giải thích từ đầu câu hỏi hệ thống cần trả lời. Dữ liệu mưa đi vào mô hình theo thời gian rồi được gắn với tác động không gian và phương án sơ tán.

![Trang tái hiện bão Yagi tại Bát Xát với luồng giải thích LSTM, GIS, thủy văn và định tuyến](docs/readme-assets/yagi-live/01-yagi-overview.jpg)

## 2. Dòng thời gian và điểm nguy cơ

Dòng thời gian có bốn khung từ **06–09/09/2024**. Chọn khung **09/09** để xem kết quả suy luận và lớp tác động. Điểm hiển thị trên dòng thời gian là điểm mô hình dùng khi minh họa từng khung.

![Dòng thời gian bốn ngày của bão Yagi và nút chạy tìm đường sơ tán](docs/readme-assets/yagi-live/02-yagi-risk-timeline.jpg)

## 3. Bản đồ tác động và tuyến sơ tán

Từ cùng khung, pipeline tạo lớp công trình và đường cần chú ý. Khi chạy tìm tuyến, bản đồ vẽ đường ưu tiên tới điểm sơ tán được chọn. Các thẻ số liệu ở trên bản đồ cho phép nhìn được đầu vào và kết quả của khung mô phỏng.

![Bản đồ nhà và đường chịu tác động, điểm LSTM và tuyến sơ tán tìm được trong mô phỏng Yagi](docs/readme-assets/yagi-live/03-yagi-evacuation-route.jpg)

## 4. Sức chứa tại điểm tiếp nhận

Nhấn điểm đích để xem sức chứa còn lại. Trong lần chạy này, điểm tiếp nhận được chọn hiển thị **82 chỗ**.

![Chi tiết điểm sơ tán trên bản đồ còn 82 chỗ trong kịch bản Yagi](docs/readme-assets/yagi-live/04-yagi-shelter-capacity.jpg)

## 5. Bản đồ cảnh báo người dân

Giao diện người dân nhận cùng snapshot và trình bày hai tín hiệu AI riêng. LSTM cho điểm lũ của cửa sổ thời gian. RF6 cho điểm sạt lở theo công trình và hỗ trợ gắn mức nguy cơ cho đường.

![Giao diện người dân nhận cảnh báo Yagi, điểm LSTM và điểm Random Forest, cùng thống kê công trình và đường](docs/readme-assets/yagi-live/05-citizen-yagi-warning-map.jpg)

## 6. Tra cứu an toàn theo vị trí

Thử tra cứu địa danh **Bát Xát, Lào Cai** để xem đánh giá của công trình được chọn và vùng lân cận **200 m**. Giao diện cho thấy một vị trí không bị ngập theo giả định hiện tại dù điểm nguy cơ lũ của toàn khung rất cao. Kết quả vị trí dựa trên dữ liệu địa hình và lớp tác động cục bộ.

![Tra cứu an toàn một vị trí tại Bát Xát trong cùng snapshot Yagi, với bản đồ công trình quanh vị trí](docs/readme-assets/yagi-live/06-citizen-yagi-safety-check.jpg)

Nền bản đồ ở các màn hình mô phỏng và cảnh báo © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Ảnh nền của trang tra cứu an toàn © Esri.

## Cách đọc kết quả của lần chạy

| Giá trị đã quan sát | Phạm vi diễn giải |
| --- | --- |
| **05–09/09/2024 → 99,94/100 cho 10/09/2024** | Điểm do LSTM #76 tính trên cửa sổ đầu vào. Chỉ dùng để minh họa luồng suy luận. |
| **17.950 công trình, RF tối đa 64,97/100** | Phạm vi chấm điểm RF6 #78 trong vùng nghiên cứu và điểm sạt lở cao nhất trong khung. |
| **88 m, 307 nhà ngập, 4.846 người cần lưu ý, 650 đoạn đường bị chặn** | Cao độ đại diện và thống kê tác động của mô phỏng. Cao độ này chưa hiệu chỉnh bằng mực nước quan trắc tại từng vị trí. |
| **1.857 bản ghi công trình cần chú ý, 800 đoạn đường được tô** | Phạm vi hiển thị của snapshot người dân. Lớp bản đồ có thể gồm cảnh báo ngoài nhóm nhà được tính là ngập. |

Để phát lại trong môi trường đã có bộ dữ liệu và ứng dụng tích hợp, mở `http://127.0.0.1:3000/trinh-dien-lu`, chọn **09/09/2024**, bấm **Bắt đầu tái hiện** rồi **Tìm đường sơ tán an toàn**. Sau khi có kết quả, mở **Bản đồ cảnh báo** và **Tra cứu an toàn**. Các trang hiển thị cùng phiên bản khi snapshot còn hiệu lực. [Điều kiện và lệnh chạy hệ thống](QUICKSTART.md)
