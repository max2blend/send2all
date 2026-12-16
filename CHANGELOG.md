# Changelog — Send2All Web Hub

## v2.3.0 (2026-12-16)
- **Đa ngôn ngữ (6 thứ tiếng):** Hỗ trợ Việt Nam (`vi`), USA (`en`), China (`zh`), Thailand (`th`), Japan (`ja`), Korean (`ko`) trên cả Bảng điều khiển PC và PWA Mobile, kiến trúc từ điển mở rộng dễ dàng (`i18n.js`).
- **Kênh phát hành & Kiểm tra cập nhật:** Bổ sung nút **Cập nhật** trực tiếp trong Bảng điều khiển PC kết nối tới GitHub Releases (`max2blend/send2all`), tự động tạo Release kèm `SHA256SUMS.txt` khi đẩy tag `v*`.
- **Tài liệu đầy đủ:** Bổ sung `docs/USER_GUIDE.md` và `CHANGELOG.md`.
- **Trình cài đặt đa ngôn ngữ:** Hỗ trợ chọn ngôn ngữ cài đặt trong Inno Setup (English, Japanese, Korean, Thai).

## v2.2.0 (2026-12-16)
- **Chống trùng đa máy PC & đa điện thoại trong cùng Wi-Fi:**
  - Tự sinh mã máy `#XXXX` bền vững và mã PIN 6 số riêng cho từng PC khi cài mới.
  - Cho phép đặt tên hiển thị riêng cho PC và mã định danh `device_id` bền vững cho từng điện thoại.
  - Bổ sung công tắc **Phân thư mục riêng theo từng thiết bị gửi** (`<Thư mục lưu>/<Tên điện thoại>/<YYYY-MM>/`).
- **Tích hợp nút ☕ Donate Coffee (Anti-Tamper VietQR)** dùng chung với `max2blend/Viewdwg`, hoạt động 100% offline.

## v2.1.0 (2026-12-16)
- **Quét mạng Wi-Fi tự động (UDP 53318 Broadcast + Multicast):** Tự động phát hiện các máy Send2All khác trong cùng mạng để gửi nhận 2 chiều PC ↔ PC.
- **Bộ cài đặt Windows chính quy (`Send2All-v2.x-Setup.exe`) & Gỡ cài đặt sạch:** Tự tạo Shortcut Desktop/Start Menu, tự mở tường lửa Windows (TCP 53317 / UDP 53318), chống chạy trùng cổng.

## v2.0.0 (2026-12-16)
- Kiến trúc **Send2All Web Hub (Windows PC + iOS/Android PWA)** không hết hạn chứng chỉ 7 ngày trên iPhone.
- Tự động đọc ngày chụp thật (EXIF ảnh + metadata video `.MOV/.MP4`) và chia thư mục `YYYY-MM`.
- Giao diện Dòng thời gian 2 chiều (1 chạm chọn cả tháng, tự lọc ảnh trùng trên PC, tải ZIP) và API riêng cho Apple Phím tắt (Shortcuts).
