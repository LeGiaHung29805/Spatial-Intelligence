# Mô phỏng lũ sandbox

## Điểm chạy chính

API chính của dự án là `src/api_clients/module3_api/routing_nearest.py`. Dự án hiện chạy trực tiếp bằng Python/Uvicorn; Docker không phải quy trình khởi động chuẩn.

```powershell
.\scripts\start-api.ps1
```

Script trên dùng môi trường Python dùng chung đã cài thư viện nhưng luôn đặt thư mục làm việc và mã nguồn tại dự án này.

## Dữ liệu

- `data/processed/flood_full_history.csv`: lịch sử chuẩn, chỉ đọc đối với tính năng demo.
- `data/processed/flood_full_history_demo.csv`: sandbox được tạo lại từ lịch sử chuẩn; mỗi kịch bản chỉ thay hàng của ngày nền trong file này.
- Mọi lần ghi sandbox đều dùng file tạm rồi thay thế nguyên tử. Sau khi ghi, dữ liệu được kiểm tra lại schema, ngày trùng, ngày thiếu, kiểu số và các trường dẫn xuất.
- Dữ liệu demo được gắn `DEMO_ONLY_NOT_FOR_TRAINING`, trọng số train bằng 0 và không được dùng để phát cảnh báo thật.

## API

- `GET /api/v1/ai/demo/data-quality`: báo cáo chất lượng và ngày nền đề xuất.
- `POST /api/v1/ai/demo/reset`: khôi phục sandbox từ lịch sử chuẩn.
- `POST /api/v1/ai/demo/scenarios`: chạy kịch bản mưa theo bốn trạm, độ bão hòa đất, thời gian mưa và mức điều chỉnh thủ công.

## Phạm vi khoa học

SCS-CN được dùng để chuyển tổng mưa kịch bản thành mưa hiệu dụng/dòng chảy trực tiếp. Cách này hợp lý cho mô phỏng sàng lọc khi có mưa, trạng thái ẩm đất và đặc tính lưu vực, nhưng kết quả hiện chưa được hiệu chỉnh/kiểm định bằng chuỗi lưu lượng quan trắc tại trạm.

Hệ thống **không tuyên bố có rating curve**. Trường `simulatedFloodLevel` là `DEMO_STAGE_PROXY_UNCALIBRATED`: một cầu nối minh bạch từ mưa hiệu dụng sang cao độ để kích hoạt hàm tác động PostGIS hiện có. Nó chỉ phục vụ trình diễn chuỗi mưa → dòng chảy → công trình/đường bị ảnh hưởng. Muốn dùng vận hành thật cần chuỗi mực nước hoặc lưu lượng quan trắc, mặt cắt sông và hiệu chỉnh/kiểm định độc lập.

## Kiểm thử

```powershell
E:\NCKH\GuardBaXat\Spatial-Intelligence\.venv\Scripts\python.exe -m pytest -q
```
