# Kiến trúc và công nghệ

[Trang dự án](../README.md) · [Hướng dẫn chạy](quickstart.md) · [Dữ liệu và huấn luyện](modeling.md)

Guard Bát Xát chuyển dữ liệu khí tượng và địa hình thành thông tin có thể dùng ở cấp công trình và đoạn đường. Repo AI tính nguy cơ và phương án. Backend tích hợp dữ liệu, xác thực và cấp snapshot cho frontend. Frontend trình bày phạm vi tác động, điểm tiếp nhận và các phương án di chuyển.

```mermaid
flowchart LR
    S["Mưa, độ ẩm đất, DEM<br/>Lớp phủ đất và mạng đường"]
    M["LSTM và Random Forest<br/>SCS-CN và HAND"]
    G["Đồ thị giao thông<br/>AHP và Dijkstra"]
    B["Spring Boot<br/>PostGIS và Redis"]
    C["Next.js WebGIS<br/>Bản đồ, tra cứu, tuyến"]
    S --> M
    M -->|"Nguy cơ theo không gian và thời gian"| G
    M -->|"Lớp nguy cơ và tác động"| B
    G -->|"Tuyến, điểm sơ tán, đoạn rủi ro"| B
    B -->|"API và phiên bản dữ liệu"| C

    classDef ai fill:#0F766E,stroke:#0F766E,color:#FFFFFF
    classDef backend fill:#1D4ED8,stroke:#1D4ED8,color:#FFFFFF
    classDef webgis fill:#6D28D9,stroke:#6D28D9,color:#FFFFFF
    class M,G ai
    class B backend
    class C webgis
```

## Công nghệ theo vai trò

| Lớp | Công nghệ | Vai trò |
| --- | --- | --- |
| Xử lý và mô hình học máy | Python, NumPy, pandas, TensorFlow/Keras, scikit-learn | Hợp nhất đặc trưng theo ngày, tạo cửa sổ huấn luyện, chấm điểm nguy cơ lũ và sạt lở. |
| GIS và mạng đường | GeoPandas, Rasterio, OSMnx, NetworkX, PostgreSQL/PostGIS | Lấy cao độ và lớp phủ, truy vấn công trình và điểm sơ tán, biểu diễn cạnh đường và tìm hành lang khả dụng. |
| Phục vụ và tích hợp | FastAPI, Spring Boot, Redis | Cung cấp API tuyến và nơi sơ tán, quản lý quyền truy cập, truyền trạng thái kịch bản tới các màn hình. |
| Giao diện | Next.js và TypeScript | Tra cứu vị trí, hiển thị mức nguy cơ và so sánh phương án định tuyến trên bản đồ. |

## Từ tín hiệu đến quyết định

1. **Khí tượng và địa hình.** Chuỗi mưa và độ ẩm đất mô tả diễn biến theo thời gian. Phép chồng lớp địa không gian gắn cao độ, độ dốc, lớp phủ và khoảng cách đến mạng nước cho các đối tượng trong vùng nghiên cứu.
2. **Nguy cơ và tác động.** LSTM tạo tín hiệu lũ theo thời gian. Random Forest chấm điểm sạt lở theo đặc trưng vị trí và điều kiện thời tiết. Nhánh SCS-CN/HAND dùng giả định thủy văn và địa hình để sàng lọc vùng ảnh hưởng, phục vụ phép giao với công trình và mạng đường.
3. **Điểm đến và tuyến.** Ứng dụng kiểm tra khả năng tiếp cận và sức chứa còn lại của điểm sơ tán. AHP tạo trọng số theo mục tiêu. Dijkstra chạy trên đồ thị đường để đối chiếu tuyến ngắn nhất, ưu tiên an toàn dân sự và ưu tiên cứu hộ. Chỉ số CR cho biết mức nhất quán của ma trận AHP. Nguy cơ thực địa còn cần quan trắc và kiểm chứng riêng.
4. **Kịch bản và giao diện.** Trong kiểm chứng Yagi, một phiên bản `DEMO` được dùng nhất quán cho bản đồ, tra cứu vị trí, điểm sơ tán và tuyến đường. Các lớp có độ phủ khác nhau được diễn giải theo phạm vi dữ liệu của khung mô phỏng.

> [!TIP]
> Khi đọc kết quả định tuyến, xem cả mục tiêu tối ưu và hành lang thực tế. Hai mục tiêu có thể chọn cùng đường đi. Trường hợp thiếu hành lang đạt điều kiện an toàn cần được hiển thị cùng đoạn nguy hiểm còn lại.

## Điểm vào mã nguồn

- **Dữ liệu GIS và mô hình.** [Tiền xử lý GIS](../src/module1_data_prep/) · [Hợp nhất dữ liệu lũ](../src/module2_prediction/04_flood_data_fusion.py) · [Huấn luyện LSTM](../src/module2_prediction/05_train_lstm_flood.py) · [Random Forest](../src/module2_prediction/02_train_random_forest.py)
- **Đồ thị và API.** [Tạo đồ thị đường](../src/module3_routing/07_shp_to_graph.py) · [Trọng số AHP](../src/module3_routing/08_ahp_weighting.py) · [FastAPI sơ tán và định tuyến](../src/api_clients/module3_api/routing_nearest.py)
- **Ứng dụng tích hợp.** [Spring Boot](https://github.com/LeGiaHung29805/GuardBatXat) · [Next.js WebGIS](https://github.com/LeGiaHung29805/GuardBatXat-Client)
