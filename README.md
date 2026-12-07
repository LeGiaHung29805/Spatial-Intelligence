# Guard Bát Xát · Spatial Intelligence

**AI và dữ liệu địa không gian hỗ trợ chọn điểm sơ tán và tuyến đường khi mưa lũ tại Bát Xát, Lào Cai.**

**Lê Gia Hưng · Leader kiêm Tech Lead.** Dẫn dắt nhóm và định hướng kỹ thuật cho luồng dữ liệu, huấn luyện mô hình và tích hợp AI với WebGIS. Sinh viên chịu trách nhiệm thực hiện chính và tác giả đứng đầu bài báo của đề tài.

![Mô phỏng Yagi với một điểm A được tra cứu nguy cơ và dùng làm điểm xuất phát tới nơi sơ tán còn chỗ](docs/readme-assets/yagi-demo.gif)

*Mô phỏng Yagi ngày 09/09/2024 · 14 giây.* LSTM dự báo nguy cơ lũ, tra cứu xác định **điểm A có nguy cơ ngập rất cao**, rồi **AHP và Dijkstra** tìm tuyến từ chính A khoảng **430 m** tới **Tòa nhà #2116**, còn **82 chỗ**. [Xem 6 màn hình](#ảnh-chụp-demo-yagi)

[![AI và GIS · Python](https://img.shields.io/badge/AI_%26_GIS-Python-0F766E?style=flat-square&logo=python&logoColor=white)](src)
[![Backend · Spring Boot](https://img.shields.io/badge/Backend-Spring_Boot-1D4ED8?style=flat-square&logo=springboot&logoColor=white)](https://github.com/LeGiaHung29805/GuardBatXat)
[![Frontend · Next.js](https://img.shields.io/badge/Frontend-Next.js-6D28D9?style=flat-square&logo=nextdotjs&logoColor=white)](https://github.com/LeGiaHung29805/GuardBatXat-Client)

[Ảnh chụp demo Yagi](#ảnh-chụp-demo-yagi) · [Dữ liệu và huấn luyện](MODELING.md) · [Kiến trúc](ARCHITECTURE.md) · [Hướng dẫn chạy](QUICKSTART.md) · [Công bố khoa học](#công-bố-khoa-học)

## Bài toán

Mưa lũ sau bão Yagi tháng 9/2024 gây ngập, sạt lở và làm gián đoạn giao thông ở Bát Xát. Một tuyến ngắn có thể đi qua đoạn bị chia cắt. Điểm sơ tán gần nhất cũng có thể khó tiếp cận hoặc đã hết chỗ. Guard Bát Xát kết nối **điểm nguy cơ**, **khả năng lưu thông** và **sức chứa còn lại** để người dân và người điều phối so sánh phương án trên cùng bản đồ. [Ghi nhận của Báo Lào Cai về mưa lũ tại Bát Xát](https://baolaocai.vn/anh-su-tan-pha-khoc-liet-do-mua-lu-gay-ra-tren-dia-ban-huyen-bat-xat-post390875.html)

## Các quyết định kỹ thuật

| Thành phần | Vì sao được chọn |
| --- | --- |
| **ERA5 + CHIRPS và số đo trạm tương thích** | Một nguồn khó phản ánh hết mưa cục bộ miền núi. Nhóm giữ giá trị từng nguồn, thời điểm và cờ chất lượng để đối chiếu. Kiểm toán phát hiện **77,04%** ngày mưa trùng giá trị ở cả bốn điểm. Tỷ lệ giảm còn **0,03%** trong bản phục hồi. |
| **Stacked LSTM · nguy cơ lũ** | Mô hình báo cáo dùng **5 ngày × 10 đặc trưng**, hai tầng **64 → 32** và **31.649 tham số**. Nhánh nghiên cứu nhiều hạn tách theo năm, khớp scaler trên phần train, tạo mẫu chuỗi T-SMOTE theo từng hạn và hiệu chuẩn trên giai đoạn riêng. |
| **Random Forest · nguy cơ sạt lở** | Dữ liệu đầu vào dạng bảng có tương tác phi tuyến giữa địa hình và thời tiết. Nhánh sáu đầu vào dùng độ dốc, cao độ, khoảng cách tới nước, lớp phủ đất, mưa ba ngày và độ ẩm đất. |
| **SCS-CN + HAND · phạm vi ảnh hưởng** | SCS-CN ước tính phần mưa sinh dòng chảy. HAND dùng cao độ tương đối với mạng thoát nước để sàng lọc vùng có khả năng ngập và gắn kết quả với công trình, đoạn đường. |
| **AHP + Dijkstra · tuyến sơ tán** | AHP chuyển các ưu tiên về nguy cơ và đặc tính đường thành trọng số. Dijkstra tìm tuyến chi phí thấp trên đồ thị. Hệ thống giải thích khi các mục tiêu chọn cùng hành lang hoặc còn đoạn nguy hiểm. |

[Đọc hợp đồng đặc trưng, cách gán nhãn và quy trình train](MODELING.md) · [Xem luồng AI đến WebGIS](ARCHITECTURE.md)

## Kết quả có thể đối chiếu

| Phép đánh giá | Kết quả và phạm vi |
| --- | --- |
| **Stacked LSTM** | **77% precision**, **81% recall**, **79% F1** và **0,9712 ROC-AUC** trên tập kiểm thử của báo cáo tổng kết. |
| **Random Forest** | **98,76% accuracy** trên tập kiểm thử và **98,01% trung bình qua 5 fold** khi chạy lại quy trình gốc trên bộ **100.000 kịch bản mô phỏng** có nhãn theo quy tắc. |
| **Demo Yagi chạy trên localhost · 09/09/2024** | LSTM đọc dữ liệu **05–09/09/2024** và xuất **99,94/100** cho ngày **10/09**. RF chấm **17.950 công trình**. Snapshot mô phỏng hiển thị **307 nhà ngập**, **650 đoạn đường bị chặn** và tìm được điểm sơ tán còn **82 chỗ**. Các giá trị này mô tả một khung mô phỏng. |

Chạy phép kiểm tra AHP độc lập với NumPy để tính lại tỷ số nhất quán của hai ma trận. Kết quả là **0,0194** cho Safety và **0,0096** cho Rescue. [Lệnh kiểm tra và hướng dẫn chạy các dịch vụ](QUICKSTART.md)

## Ảnh chụp demo Yagi

Sáu ảnh chụp trực tiếp từ ứng dụng đang chạy với khung mô phỏng **09/09/2024**. Bấm vào ảnh để mở kích thước gốc. [Hướng dẫn phát lại và đọc kết quả](YAGI-DEMO.md)

| Bản đồ tác động và tuyến sơ tán | Bản đồ cảnh báo người dân |
| --- | --- |
| [![Bản đồ mô phỏng Yagi với điểm nguy cơ LSTM, công trình chịu tác động và tuyến sơ tán](docs/readme-assets/yagi-live/03-yagi-evacuation-route.jpg)](docs/readme-assets/yagi-live/03-yagi-evacuation-route.jpg) | [![Bản đồ cảnh báo với điểm LSTM, điểm Random Forest và thống kê tác động](docs/readme-assets/yagi-live/05-citizen-yagi-warning-map.jpg)](docs/readme-assets/yagi-live/05-citizen-yagi-warning-map.jpg) |

| Trang tái hiện bão Yagi | Dòng thời gian và điểm nguy cơ |
| --- | --- |
| [![Tổng quan luồng tái hiện Yagi từ dữ liệu thời gian đến phương án sơ tán](docs/readme-assets/yagi-live/01-yagi-overview.jpg)](docs/readme-assets/yagi-live/01-yagi-overview.jpg) | [![Bốn khung thời gian và điểm nguy cơ hiển thị trên giao diện](docs/readme-assets/yagi-live/02-yagi-risk-timeline.jpg)](docs/readme-assets/yagi-live/02-yagi-risk-timeline.jpg) |

| Sức chứa điểm sơ tán | Tra cứu an toàn theo vị trí |
| --- | --- |
| [![Điểm sơ tán được chọn còn 82 chỗ trong khung mô phỏng](docs/readme-assets/yagi-live/04-yagi-shelter-capacity.jpg)](docs/readme-assets/yagi-live/04-yagi-shelter-capacity.jpg) | [![Màn hình tra cứu an toàn một vị trí theo cùng dữ liệu mô phỏng](docs/readme-assets/yagi-live/06-citizen-yagi-safety-check.jpg)](docs/readme-assets/yagi-live/06-citizen-yagi-safety-check.jpg) |

Màn hình tra cứu vị trí dùng ảnh nền Esri. Các màn hình còn lại dùng dữ liệu bản đồ OpenStreetMap. [Ghi công OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

## Công bố khoa học

> **Nghiên cứu xây dựng hệ thống hỗ trợ tìm kiếm điểm sơ tán và đường thoát hiểm trong điều kiện mưa lũ tại Lào Cai**
>
> **Lê Gia Hưng**, Nguyễn Văn Hiếu, Trần Phương Thảo, Vũ Mạnh Tiến, Nguyễn Văn Tùng, Đào Thị Phương Anh.

Bài báo đã hoàn thành phản biện. Theo giấy xác nhận của Ban Biên tập ngày **12/05/2026**, bài dự kiến đăng trong **số 64, tháng 12/2026** của *Tạp chí Khoa học Tài nguyên và Môi trường*, phát hành ngày **31/12/2026**. Người hướng dẫn khoa học là **ThS. Đào Thị Phương Anh**. [Hồ sơ ISSN 0866-7608](https://portal.issn.org/resource/ISSN/0866-7608)
