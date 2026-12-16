# Send2All Web Hub v2.0.0

Ứng dụng truyền ảnh, video và tệp **2 chiều qua mạng Wi-Fi nội bộ (LAN)** giữa **iPhone / Android (PWA)** và **Windows PC**, hỗ trợ **Dòng thời gian Năm - Tháng (Timeline)**, **tự động chia thư mục `YYYY-MM` theo ngày chụp thật** và **không bao giờ hết hạn chứng chỉ 7 ngày trên iOS**.

---

## Tính năng chính

1. **PWA trên iPhone & Android — Không cần cài IPA / Không hết hạn 7 ngày:**
   - Mở trực tiếp bằng Safari (iOS) hoặc Chrome (Android), bấm **Thêm vào màn hình chính** để có biểu tượng Send2All toàn màn hình như ứng dụng thật.
   - Trạng thái `ONLINE` / `OFFLINE` thật 100%, không dùng dữ liệu giả.
   - Ghép đôi 1 lần bằng **mã PIN do bạn tự đặt trên PC** (hoặc tắt PIN trong Wi-Fi nhà), kèm **nút Ngắt kết nối ngay trên điện thoại**.

2. **Tự động chia thư mục Năm - Tháng chụp (`YYYY-MM`) trên PC:**
   - Bạn tự chọn bất kỳ thư mục gốc nào trên PC (có nút mở hộp thoại chọn thư mục Windows trực tiếp).
   - Khi nhận ảnh/video, Send2All đọc ngày chụp thật từ **EXIF (`DateTimeOriginal`)** của ảnh (JPEG/PNG/WebP/HEIC) hoặc metadata `mvhd` của video (`.MOV`/`.MP4`) và tự lưu gọn vào `<Thư mục của bạn>\YYYY-MM\`, giữ nguyên mốc thời gian chụp gốc.

3. **Dòng thời gian 2 chiều & 1 chạm chọn cả tháng:**
   - **Điện thoại ➔ PC (Smart Staging Timeline):** Đọc ngày chụp thật ngay trên điện thoại trước khi gửi, nhóm theo **Năm - Tháng**, thanh lọc chip theo tháng, **1 chạm chọn cả tháng**, tự đối chiếu với PC để lọc bỏ ảnh đã sao lưu trước đó (chống gửi trùng), gửi tuần tự chống tràn RAM Safari.
   - **PC ➔ Điện thoại (PC Timeline):** Duyệt toàn bộ kho ảnh/video trên PC theo Dòng thời gian Năm - Tháng với thumbnail nhẹ, **1 chạm chọn cả tháng**, xem trực tiếp hoặc tải gọn thành 1 file `.zip`.

4. **Tích hợp sẵn API cho Apple Phím tắt (Shortcuts) trên iOS:**
   - Endpoint riêng `/api/shortcut/upload` xác thực bằng mã PIN của bạn (`X-Send2All-Pin`), cho phép tạo Phím tắt Apple tự lọc ảnh cả 1 tháng (và xuất kèm video Live Photo `.MOV`) bắn thẳng vào thư mục `YYYY-MM` trên PC.

---

## Cách chạy nhanh trên Windows PC

### Cách 1: Chạy trực tiếp file `.exe` (Không cần cài Python)
Tải và chạy `Send2All-v2.0.0-Windows.exe`. Bảng điều khiển PC sẽ tự mở tại `http://127.0.0.1:53317/pc`.

### Cách 2: Chạy từ mã nguồn Python
```powershell
pip install -r requirements.txt
python run.py
```

Sau khi mở Bảng điều khiển PC:
1. Chọn thư mục lưu bạn muốn trên PC (bật sẵn **Tự động chia thư mục Năm - Tháng `YYYY-MM`**).
2. Đặt mã PIN bạn thích (hoặc tắt PIN nếu dùng mạng nhà).
3. Mở địa chỉ LAN hiển thị trên PC (ví dụ `http://192.168.x.x:53317/mobile`) bằng Safari trên iPhone hoặc Chrome trên Android.
