# Bank Notify – Đẩy thông báo biến động số dư từ Android lên Chrome

```
[Điện thoại Android]                         [Máy tính]
 App ngân hàng / SMS hiện thông báo
        │ (NotificationListenerService)
 Bank Notify đọc, tách số tiền ──HTTP (Wi-Fi LAN)──► server.py ──► Chrome: http://localhost:8787
 (mất mạng thì xếp hàng, gửi lại sau)                  │            • danh sách giao dịch, tổng tiền vào hôm nay
                                                      history.jsonl  • thông báo desktop, âm báo, đọc số tiền
```

Điện thoại và máy tính phải **cùng mạng Wi-Fi/LAN**. Không qua máy chủ bên thứ ba nào, dữ liệu chỉ đi trong mạng nội bộ.

## 1. Chạy server trên máy tính

Cần Python 3.8 trở lên (Windows: tải tại python.org, nhớ tick “Add to PATH”). Không cần cài thư viện nào.

```bash
cd pc-server
python server.py
```

Màn hình sẽ in ra **Địa chỉ** (ví dụ `http://192.168.1.10:8787`) và **Mã bí mật**. Mã được lưu ở `token.txt` để lần sau giữ nguyên.

Mở Chrome: **http://localhost:8787**, rồi bấm **“Bật thông báo desktop”** (bấm nút này cũng cho phép trang phát âm thanh).

> **Windows:** lần đầu chạy, Windows Firewall sẽ hỏi; chọn **Allow** cho mạng *Private*. Nếu lỡ chặn: Windows Defender Firewall → Allow an app → Python → tick Private.
> Wi-Fi trên máy tính nên đặt là mạng *Private* (Riêng tư).

## 2. Build và cài app Android

**Cách A, dùng GitHub (không cần cài gì):** đẩy thư mục này lên một repo GitHub. Workflow `.github/workflows/build.yml` tự build; vào tab **Actions** → lần chạy mới nhất → tải **BankNotify-apk**.

**Cách B, dùng Android Studio:** File → Open → chọn thư mục `bank-notify` → chờ Gradle sync → Build → Build APK(s). Hoặc chạy lệnh `./gradlew assembleRelease`; file APK nằm ở `app/build/outputs/apk/release/`.

Chép APK sang điện thoại rồi cài (cho phép “Cài ứng dụng không rõ nguồn gốc”).

## 3. Cài đặt trên điện thoại

1. Mở **Bank Notify** → **“1. Cấp quyền đọc thông báo”** → bật **Bank Notify**.
   - Android 13 trở lên báo *“Cài đặt bị hạn chế”*: vào **Cài đặt → Ứng dụng → Bank Notify → ⋮ (góc trên) → Cho phép cài đặt bị hạn chế**, rồi bật lại.
2. Nhập **Địa chỉ** và **Mã bí mật** như server in ra → **Lưu** → **Gửi thử**. Chrome sẽ hiện giao dịch +123.456 ₫.
3. Kiểm tra danh sách tên gói app ngân hàng. Nếu ngân hàng của bạn chưa có, hoặc báo không về:
   tick **Chế độ dò** → Lưu → chờ app ngân hàng có thông báo → xem nhật ký dòng `[dò] tên.gói (Tên app)` → thêm tên gói đó vào danh sách → bỏ tick Chế độ dò → Lưu.
4. Nếu ngân hàng báo qua **SMS** thì giữ tên gói của app Tin nhắn trong danh sách (đã có sẵn cho Google và Samsung).

### Để app không bị hệ điều hành tắt
- Cài đặt → Ứng dụng → Bank Notify → Pin → **Không hạn chế** (Xiaomi: thêm *Tự khởi động*; Oppo/Realme/Vivo: *Cho phép chạy nền*).
- App ngân hàng phải **bật thông báo đẩy** và hiển thị nội dung, không ẩn trên màn hình khoá.

## Ghi chú
- Số tiền, số dư, nội dung được tách tự động (`Parser.kt`) theo các mẫu phổ biến như `+1,500,000VND`, `GD: -200.000đ`, `SD: ...`, `ND: ...`. Nội dung gốc luôn hiện kèm để đối chiếu.
- Trang web và lịch sử chỉ mở được từ chính máy tính đó (localhost). Điện thoại chỉ gửi được khi có đúng mã bí mật.
- Lịch sử lưu ở `pc-server/history.jsonl` (500 dòng gần nhất hiển thị).
- Đổi cổng: `python server.py --port 9000`, sau đó sửa địa chỉ trong app tương ứng.

## Chạy trên NAS (Docker) và dùng ở mọi nơi

1. Chép toàn bộ thư mục `pc-server` lên NAS, ví dụ `/docker/bank-notify`.
2. Sửa `docker-compose.yml`:
   - `VIEW_PASSWORD`: mật khẩu mở trang xem.
   - Muốn dùng khi điện thoại và máy tính **khác mạng** (4G, ở công ty...): tạo tài khoản miễn phí ở ngrok.com, lấy
     **Authtoken** (dán vào `NGROK_AUTHTOKEN`) và **tên miền cố định** trong mục Domains (thay `ten-cua-ban.ngrok-free.app`
     ở cả `--url=` và `PUBLIC_URL`). Không cần thì xoá khối `ngrok:`.
3. Synology: Container Manager → Project → Create → Path `/docker/bank-notify` → Use existing docker-compose.yml.
4. Mã bí mật: xem Log của container `bank-notify` hoặc file `data/token.txt`.
5. Điện thoại: Địa chỉ = `https://ten-cua-ban.ngrok-free.app` (dùng được mọi nơi) hoặc `http://IP-NAS:8787` (chỉ trong nhà).
   Chrome: mở cùng địa chỉ đó, đăng nhập bằng mật khẩu xem. Qua https thì bật được thông báo desktop.
