# Send2All Web Hub v2.2.0

Ứng dụng cài đặt trên Windows PC kết hợp **PWA trên iPhone / Android** và **Tự động quét mạng Wi-Fi (LAN Auto-Discovery)** — truyền ảnh, video và tệp **2 chiều** theo **Dòng thời gian Năm - Tháng**, tự chia thư mục `YYYY-MM` theo ngày chụp thật và **không bao giờ hết hạn chứng chỉ 7 ngày trên iOS**.

---

## Tính năng chính

1. **Bộ cài đặt Windows chính quy (`Send2All-v2.2.0-Setup.exe`) & Gỡ cài đặt sạch:**
   - Cài đặt nhanh lên bất kỳ máy tính Windows nào, tự tạo **Shortcut `Send2All` ngoài Desktop & Start Menu** và tự động mở tường lửa Windows (TCP `53317` / UDP `53318`) để dùng ngay trong Wi-Fi.
   - Bấm đúp biểu tượng `Send2All` để khởi chạy (nếu đang chạy sẵn sẽ tự mở ngay Bảng điều khiển, không lỗi trùng cổng).
   - Hỗ trợ **Gỡ cài đặt (Uninstall)** hoàn chỉnh qua Windows *Settings ➔ Apps* hoặc *Control Panel*, tự đóng tiến trình và dọn sạch quy tắc tường lửa.

2. **Tự động quét & chia sẻ giữa mọi máy Send2All trong cùng mạng Wi-Fi (UDP 53318):**
   - Cài Send2All trên nhiều máy tính cùng mạng Wi-Fi ➔ bấm **"Quét mạng Wi-Fi"** để tự động phát hiện tất cả các máy đang bật.
   - Bấm **"Gửi / Mở kho"** trên bất kỳ máy nào tìm thấy để kéo thả gửi tệp trực tiếp PC ➔ PC hoặc tải tệp từ máy kia (có bảo vệ bằng mã PIN riêng của từng máy).
   - Ngay trên điện thoại (PWA) cũng có thể quét và chuyển nhanh giữa các máy PC trong Wi-Fi.

3. **PWA trên iPhone & Android — Không cần cài IPA / Không hết hạn 7 ngày:**
   - Mở địa chỉ LAN bằng Safari (iOS) hoặc Chrome (Android) ➔ bấm **Thêm vào màn hình chính** để dùng toàn màn hình với biểu tượng Send2All vĩnh viễn.
   - Ghép đôi 1 lần bằng **mã PIN do bạn tự đặt trên PC** (hoặc tắt PIN), kèm **nút Ngắt kết nối ngay trên điện thoại**.

4. **Tự động chia thư mục Năm - Tháng (`YYYY-MM`) & Dòng thời gian 2 chiều:**
   - Tự đọc ngày chụp thật từ EXIF (`DateTimeOriginal`) / metadata video (`.MOV`/`.MP4`) và lưu gọn vào `<Thư mục bạn chỉ định>\YYYY-MM\`.
   - **Điện thoại ➔ PC:** Dòng thời gian Năm - Tháng, thanh chip lọc tháng, **1 chạm chọn cả tháng**, tự lọc bỏ ảnh đã có trên PC (chống gửi trùng).
   - **PC ➔ Điện thoại:** Duyệt kho PC theo Năm - Tháng với thumbnail nhẹ, **1 chạm chọn cả tháng**, tải lẻ hoặc tải gọn thành 1 file `.zip`.
   - Tích hợp sẵn API `/api/shortcut/upload` cho **Apple Phím tắt (Shortcuts)** trên iOS.

5. **An toàn chống trùng cho nhiều máy PC & nhiều điện thoại chung Wi-Fi:**
   - Mỗi máy PC có **mã định danh riêng `#XXXX`**, **tên hiển thị tự đặt** và **mã PIN 6 số ngẫu nhiên riêng biệt** ngay khi cài đặt (tự do thay đổi sau đó).
   - Mỗi điện thoại có mã định danh `device_id` bền vững không trùng nhau, hỗ trợ công tắc **Phân thư mục riêng theo từng thiết bị gửi** (`<Thư mục lưu>/<Tên điện thoại>/<YYYY-MM>/`).
   - Tích hợp nút **☕ Ủng hộ ly cà phê (VietQR động chống giả mạo)** đồng bộ với hệ sinh thái `max2blend/Viewdwg`.

---

## Chạy từ mã nguồn & Đóng gói bộ cài

```powershell
pip install -r requirements.txt pyinstaller
python tests/test_hub.py
python build_windows.py
```
Bộ cài hoàn chỉnh sẽ được xuất tại `dist/Send2All-v2.2.0-Setup.exe`.
