# Hướng dẫn sử dụng Send2All (User Guide)

Send2All là phần mềm miễn phí giúp truyền ảnh, video và tệp **2 chiều qua mạng Wi-Fi nội bộ** giữa **Windows PC**, **iPhone (PWA)**, **Android (PWA)** và giữa nhiều **Windows PC** với nhau — tự động phân loại thư mục theo **Năm - Tháng chụp (`YYYY-MM`)**.

---

## 1. Cài đặt & Gỡ cài đặt trên Windows PC

### Cài đặt (30 giây)
1. Tải tệp `Send2All-vX.Y.Z-Setup.exe` từ trang phát hành chính thức:  
   **https://github.com/max2blend/send2all/releases**
2. Chạy tệp cài đặt ➔ Chọn ngôn ngữ ➔ giữ nguyên các tùy chọn mặc định:
   - Tạo biểu tượng **Send2All** ngoài Desktop.
   - Cho phép qua Tường lửa Windows (TCP `53317` & UDP `53318`).
3. Bấm **Finish** để mở ngay Bảng điều khiển PC tại `http://127.0.0.1:53317/pc`.

### Thiết lập lần đầu trên PC
1. **Chọn ngôn ngữ:** Bấm ô chọn ngôn ngữ góc trên bên phải (VN / US / CN / TH / JP / KR).
2. **Đặt tên máy tính & Thư mục lưu:**
   - Gõ tên dễ nhớ cho máy tính (VD: *PC Anh Tú*) để phân biệt với các máy khác trong mạng Wi-Fi.
   - Bấm **"Chọn thư mục..."** để chỉ định nơi lưu ảnh/video trên ổ cứng.
   - Bật **"Tự động chia thư mục Năm - Tháng chụp (YYYY-MM)"**.
   - Nếu nhiều người dùng chung 1 PC, bật thêm **"Phân thư mục riêng theo từng thiết bị gửi"** để tránh trùng tên tệp.
3. **Mã PIN bảo mật:** Mỗi máy tự sinh 1 mã PIN 6 số riêng ngay khi cài. Bạn có thể bấm **Hiện** để xem, tự đổi sang mã PIN dễ nhớ (4–16 ký tự), hoặc tắt PIN nếu chỉ dùng Wi-Fi riêng ở nhà.

### Gỡ cài đặt sạch
- Vào **Windows Settings ➔ Apps ➔ Installed apps** (hoặc *Control Panel ➔ Programs and Features*) ➔ chọn **Send2All** ➔ bấm **Uninstall**.
- Trình gỡ cài đặt sẽ tự động tắt ứng dụng đang chạy, xóa sạch tệp, Shortcut và quy tắc tường lửa đã tạo.

---

## 2. Kết nối từ iPhone & Android (PWA — Không hết hạn 7 ngày)

1. Đảm bảo điện thoại và PC kết nối **cùng một mạng Wi-Fi**.
2. Mở **Safari (iPhone)** hoặc **Chrome (Android)** và nhập địa chỉ LAN hiển thị ở mục 1 trên màn hình PC (VD: `http://192.168.1.15:53317/mobile`).
3. Đặt tên điện thoại của bạn, nhập **Mã PIN** trên PC ➔ bấm **Kết nối ngay** *(chỉ cần nhập 1 lần)*.
4. **Cài thành App cố định ra màn hình chính:**
   - **iPhone (Safari):** Bấm nút **Chia sẻ (mũi tên lên)** ➔ **Thêm vào MH chính (Add to Home Screen)** ➔ **Thêm**.
   - **Android (Chrome):** Bấm **Menu ⋮** ➔ **Cài đặt ứng dụng / Thêm vào màn hình chính**.

### Cách sử dụng 2 chiều theo Dòng thời gian
- **Tab "Đẩy lên PC":** Bấm **+ Chọn ảnh / video** ➔ Send2All tự đọc ngày chụp thật, gom theo **Năm - Tháng**, tự bỏ tích các ảnh đã có trên PC (chống gửi trùng). Bạn có thể bấm **✓ Chọn cả tháng** rồi bấm **Gửi sang PC**.
- **Tab "Kho trên PC":** Duyệt toàn bộ ảnh/video đang lưu trên PC theo **Năm - Tháng**, bấm **✓ Chọn cả tháng** để tải lẻ hoặc tải gọn thành 1 file `.zip`.
- **Ngắt kết nối:** Bấm nút đỏ **Ngắt kết nối** ở góc trên bên phải màn hình điện thoại bất cứ lúc nào.

---

## 3. Chia sẻ giữa nhiều máy PC trong cùng Wi-Fi

1. Cài và mở `Send2All` trên các máy tính Windows trong cùng mạng Wi-Fi.
2. Trên Bảng điều khiển PC, bấm **"Quét mạng Wi-Fi"** ở cột bên phải.
3. Mỗi máy hiển thị rõ **Tên máy + Mã định danh `#XXXX` + IP** (không bao giờ nhầm máy).
4. Bấm **"Gửi / Mở kho"** ở máy cần kết nối ➔ nhập PIN của máy đó ➔ kéo thả tệp trực tiếp từ máy này sang máy kia hoặc tải về!

---

## 4. Xử lý sự cố thường gặp (FAQ)

| Sự cố | Nguyên nhân & Cách khắc phục |
| :--- | :--- |
| Điện thoại báo **OFFLINE** không vào được địa chỉ PC | 1. Kiểm tra 2 máy có chung Wi-Fi không (tránh 1 máy 4G/5G hoặc Wi-Fi Guest có bật *AP Isolation*).<br>2. Đảm bảo Tường lửa Windows đã cho phép TCP `53317` (cài lại Setup có tick mục Firewall). |
| Bấm **Quét mạng Wi-Fi** không thấy máy PC kia | 1. Đảm bảo máy kia đang chạy `Send2All`.<br>2. Kiểm tra Windows Network Profile đang đặt ở chế độ **Private network** (Mạng riêng tư) thay vì Public, và tường lửa cho phép UDP `53318`. |
| Quên mã PIN của máy PC | Mở `http://127.0.0.1:53317/pc` ngay trên máy PC đó ➔ bấm nút **Hiện** ở mục Mã PIN hoặc đặt lại mã PIN mới. |
| Muốn kiểm tra phiên bản mới | Bấm nút **Cập nhật** trên thanh tiêu đề của Bảng điều khiển PC, hoặc truy cập trực tiếp `https://github.com/max2blend/send2all/releases`. |
