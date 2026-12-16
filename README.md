# Send2All Web Hub v2.3.0

**Free, Ad-Free Cross-Platform LAN Photo & File Transfer Hub**  
*Windows PC Installer + Permanent iOS/Android PWA + Auto Wi-Fi Discovery + Automatic `YYYY-MM` Photo Organization*

[![Release Channel](https://img.shields.io/badge/Release-GitHub%20Releases-0B2545?style=flat-square)](https://github.com/max2blend/send2all/releases)
[![Languages](https://img.shields.io/badge/Languages-VN%20|%20US%20|%20CN%20|%20TH%20|%20JP%20|%20KR-EAB338?style=flat-square)](docs/USER_GUIDE.md)

---

## Kênh phát hành chính thức / Official Release Channel

- **Tải bản cài đặt mới nhất (Windows Setup + Uninstaller):**  
  👉 [https://github.com/max2blend/send2all/releases/latest](https://github.com/max2blend/send2all/releases/latest)
- **Hướng dẫn sử dụng chi tiết:** [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
- **Lịch sử phiên bản:** [CHANGELOG.md](CHANGELOG.md)

---

## Tính năng nổi bật / Key Features

1. **Bộ cài đặt Windows chính quy (`Send2All-v2.3.0-Setup.exe`) & Gỡ cài đặt sạch:**
   - Tự tạo Shortcut **Send2All** ngoài Desktop & Start Menu, chạy ẩn nhẹ, chống lỗi chạy trùng cổng.
   - Tự cấu hình Tường lửa Windows (TCP `53317` / UDP `53318`) khi cài và dọn sạch khi gỡ bỏ.
   - Tích hợp nút **Cập nhật (Check Updates)** trực tiếp tới GitHub Releases.

2. **Đa ngôn ngữ — 6 thứ tiếng tích hợp sẵn (mở rộng dễ dàng):**
   - 🇻🇳 Tiếng Việt (`vi`) • 🇺🇸 English USA (`en`) • 🇨🇳 简体中文 (`zh`) • 🇹🇭 ภาษาไทย (`th`) • 🇯🇵 日本語 (`ja`) • 🇰🇷 한국어 (`ko`).
   - Kiến trúc từ điển mở tại `send2all/web/i18n.js` giúp bổ sung ngôn ngữ mới trong vài phút.

3. **Chống trùng tuyệt đối cho nhiều máy PC & nhiều điện thoại chung Wi-Fi:**
   - Mỗi máy PC có **Mã máy riêng `#XXXX`**, **tên tự đặt** và **mã PIN 6 số riêng biệt** khi cài mới.
   - Mỗi điện thoại có mã định danh bền vững `device_id`, kèm công tắc **Phân thư mục riêng theo từng thiết bị gửi** (`<Thư mục lưu>/<Tên điện thoại>/<YYYY-MM>/`).
   - **Quét mạng Wi-Fi tự động (UDP 53318)** phát hiện mọi máy Send2All đang bật để truyền nhận 2 chiều PC ↔ PC.

4. **PWA vĩnh viễn cho iPhone & Android — Dòng thời gian 2 chiều:**
   - Không cần cài IPA, **không bao giờ hết hạn chứng chỉ 7 ngày** trên iPhone.
   - Tự đọc ngày chụp thật từ EXIF ảnh / metadata video (`.MOV`/`.MP4`) và chia gọn vào thư mục `YYYY-MM`.
   - Gom nhóm theo Năm - Tháng, **1 chạm chọn cả tháng**, tự lọc ảnh đã có trên PC (chống gửi trùng), duyệt kho PC & tải ZIP.
   - Tích hợp API `/api/shortcut/upload` cho **Apple Phím tắt (Shortcuts)** trên iOS.

5. **Miễn phí hoàn toàn & Ủng hộ tác giả (☕ Coffee Donate):**
   - Nút ly cà phê tích hợp sẵn VietQR động chống giả mạo dùng chung hệ sinh thái `max2blend` (`max2blend/Viewdwg`).

---

## Lộ trình nâng cấp / Upgrade Roadmap

- [ ] Tự động tải & chạy bản nâng cấp ngay trong ứng dụng (In-app Auto Updater từ GitHub Releases).
- [ ] Gói cài đặt bản macOS & Linux AppImage dùng chung nhân `send2all`.
- [ ] Mở rộng thêm gói ngôn ngữ (Tiếng Pháp, Đức, Tây Ban Nha, Indonesia) qua từ điển `i18n.js`.
- [ ] Tùy chọn đồng bộ thư mục 2 chiều theo lịch trên PC.

---

## Chạy từ mã nguồn & Đóng gói bộ cài (Developers)

```powershell
pip install -r requirements.txt pyinstaller
python tests/test_hub.py
python build_windows.py
```
Tạo bản phát hành mới lên GitHub Releases tự động:
```powershell
git tag v2.3.0
git push origin main --tags
```
