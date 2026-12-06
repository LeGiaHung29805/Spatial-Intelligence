# Hướng dẫn chạy Guard Bát Xát

[Trang dự án](../README.md) · [Kiến trúc và công nghệ](architecture.md) · [Dữ liệu và huấn luyện](modeling.md)

## Kiểm tra nhanh trong repo AI

Phép kiểm tra này tính lại tỷ số nhất quán của hai ma trận AHP. Từ thư mục `Spatial-Intelligence` trên Windows PowerShell, dùng Python và NumPy.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install numpy
.\.venv\Scripts\python.exe -X utf8 .\src\module3_routing\test_ahp_cr.py
```

| Ma trận | Kết quả mong đợi | Ngưỡng chấp nhận |
| --- | ---: | ---: |
| Safety | 0,0194 | CR < 0,1 |
| Rescue | 0,0096 | CR < 0,1 |

Sau khi đã cài NumPy, phép tính chạy offline và không cần PostgreSQL, Redis, khóa API hay checkpoint mô hình. [Mã kiểm tra](../src/module3_routing/test_ahp_cr.py)

## Chuẩn bị môi trường tích hợp

| Thành phần | Môi trường tham chiếu | Nguồn |
| --- | --- | --- |
| Dịch vụ AI | Python 3.13 theo Dockerfile, các phụ thuộc trong `requirements-runtime.txt` | [Repo AI](https://github.com/LeGiaHung29805/Spatial-Intelligence) · [Phụ thuộc runtime](../requirements-runtime.txt) |
| Backend | JDK 17 và Maven Wrapper có sẵn | [Repo và hướng dẫn backend](https://github.com/LeGiaHung29805/GuardBatXat#readme) |
| Frontend | Node.js **20.9 trở lên** theo yêu cầu của phiên bản Next.js đã khóa, npm | [Repo frontend](https://github.com/LeGiaHung29805/GuardBatXat-Client) · [Lockfile](https://github.com/LeGiaHung29805/GuardBatXat-Client/blob/main/package-lock.json) |
| Dữ liệu chạy demo | PostgreSQL có PostGIS và schema tương thích, Redis, đồ thị đường và artifact đã chuẩn bị cho vùng nghiên cứu | [Compose và cấu hình tham chiếu](https://github.com/LeGiaHung29805/GuardBatXat/blob/main/docker-compose.yml) |

Tạo một môi trường phát triển riêng cho PostgreSQL và Redis. Chuẩn bị dữ liệu GIS và bản ghi registry mô hình tương thích với ba repo trước khi thử luồng phân tích. Cấu hình database trống phù hợp để khởi tạo hạ tầng. Các chức năng theo vị trí còn cần dữ liệu công trình, đường, điểm sơ tán và lớp nguy cơ.

> [!NOTE]
> Phần AHP là kiểm tra độc lập. Hướng dẫn tích hợp bên dưới giả định đã có bộ dữ liệu và artifact phù hợp cho Bát Xát. Các giá trị xác thực được nạp tại máy chạy.

## Khởi động từng dịch vụ

### 1. AI API

Từ repo `Spatial-Intelligence`, cấu hình các biến `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` và `DB_PASSWORD` cho database đã chuẩn bị. Đặt `INTERNAL_API_TOKEN` trùng với backend nếu sử dụng giao tiếp nội bộ. Dùng `DB_USER` theo hợp đồng của nhánh `main` công khai.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-runtime.txt
.\.venv\Scripts\python.exe -m uvicorn src.api_clients.module3_api.routing_nearest:app --host 127.0.0.1 --port 5000
```

Mở một terminal khác để kiểm tra HTTP. Kết quả sức khỏe xác nhận tiến trình API trả lời. Thử thêm một yêu cầu với vùng nghiên cứu đã nạp để kiểm tra đồ thị và dữ liệu.

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/v1/health
```

### 2. Spring Boot

Từ repo `GuardBatXat`, cấu hình datasource với `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME` và `SPRING_DATASOURCE_PASSWORD`. Khai báo `SPRING_REDIS_HOST`, `SPRING_REDIS_PORT`, `JWT_SECRET` và `INTERNAL_API_TOKEN`. Trên máy phát triển, đặt `AI_SERVICE_BASE_URL` thành `http://127.0.0.1:5000`. [Các biến cấu hình trong backend](https://github.com/LeGiaHung29805/GuardBatXat/blob/main/src/main/resources/application.yaml)

```powershell
.\mvnw.cmd spring-boot:run
```

### 3. Next.js WebGIS

Từ repo `GuardBatXat-Client`, tạo `.env.local` để trình duyệt gọi backend trên cổng Spring Boot mặc định.

```dotenv
NEXT_PUBLIC_API_URL=http://localhost:8080
NEXT_PUBLIC_USE_MOCK=false
```

```powershell
npm ci
npm run dev
```

Mở `http://localhost:3000`. Sau khi đăng nhập bằng tài khoản thử nghiệm của môi trường, đi qua **Bản đồ nguy cơ**, **Kiểm tra an toàn** và **Tuyến sơ tán**. Dùng kịch bản được gắn nhãn `DEMO` khi trình diễn.

## Khi kết quả trên bản đồ chưa xuất hiện

| Hiện tượng | Kiểm tra trước |
| --- | --- |
| API AI trả lời nhưng chưa tìm được tuyến | Đồ thị đã được nạp đúng vùng chưa, điểm đi–đến có kết nối với đồ thị không và dữ liệu rủi ro có cùng phiên bản với kịch bản không. |
| Backend không gọi được AI | URL AI ở phía backend, cổng dịch vụ và giá trị token nội bộ ở hai phía. |
| Trình duyệt không lấy được kết quả | `NEXT_PUBLIC_API_URL`, cấu hình CORS, tài khoản thử nghiệm và dữ liệu phiên đăng nhập. Khởi động lại Next.js sau khi đổi `.env.local`. |
| Kiểm tra AHP báo thiếu NumPy | Kiểm tra interpreter đang chạy và cài NumPy vào đúng virtual environment. |
