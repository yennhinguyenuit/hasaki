> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

# CRM02 — Messenger, đơn hàng và thanh toán

## Mở ứng dụng

- Messenger: `http://crm.localhost:8000/crm/messenger`
- Tracking: `http://crm.localhost:8000/crm/social-tracking`
- Orders: `http://crm.localhost:8000/crm/orders`
- Messenger Settings: `http://crm.localhost:8000/hasaki-messenger-settings`

Sau khi cập nhật source/build, mở lại trang hoặc Ctrl+F5 một lần để nạp bundle và CSS mới. Không cần cài lại App, không cần đổi Verify Token.

## Kịch bản vận hành

1. Mở hội thoại. Tin đến được lưu trước khi hiển thị; polling khoảng 2 giây hoạt động khi tab mở. Danh sách cập nhật thứ tự và chưa đọc.
2. Xác minh khách. Tạo Lead hoặc tìm/link Contact/Lead phù hợp. Khách chỉ hỏi đơn cũ có thể liên kết Contact và xem lịch sử mà không tạo Lead/Deal mới.
3. Ghi chú nhu cầu; chọn CRM Product, tư vấn và chèn sản phẩm. Tạo/chuyển Deal qua workflow chung. Product Card trong CRM là cách trình bày nội bộ; Meta nhận định dạng API hỗ trợ.
4. Mở panel tạo đơn nhanh, chọn sản phẩm/số lượng, xác minh Contact + Lead, xem preview giá từ server rồi xác nhận tạo Order + Pending Payment. Thêm sản phẩm hoặc mở panel không tự tạo đơn.
5. Lưu báo giá vào Deal, xem/tải PDF hoặc gửi qua Messenger. Gửi tài liệu cần thao tác xác nhận; gửi lỗi không mất bản nháp và không tự retry Pending không rõ kết quả.
6. Mở card Thanh toán → Quản lý, hoặc Order → Yêu cầu thanh toán.
7. COD: tạo yêu cầu. Payment vẫn Pending, không thu tiền. Quản lý chỉ ghi nhận Paid sau khi đối chiếu giao dịch thu tiền hợp lệ. Chứng từ nghiệm thu dùng hồ sơ TEST.
8. QR TEST: chọn chuyển khoản, tạo yêu cầu, xem/tải PNG, sao chép nội dung đối chiếu, xác nhận gửi. Không quét để chuyển tiền. QR không chứa tài khoản ngân hàng hoặc lệnh thanh toán.
9. Ảnh inbound của khách nằm trong Lịch sử & chứng từ. Liên kết vào đúng Pending Payment; chỉ chuyển sang “cần đối chiếu” ở ledger, không đánh dấu Paid.
10. Quản lý mở Xác nhận thanh toán, chọn Payment/số tiền/phương thức/mã giao dịch/thời điểm/ghi chú và xác nhận đã đối chiếu. Thu một phần giữ số dư Pending; không thu vượt. TEST dùng mã `TEST-...`.
11. Lịch sử hiển thị người xác nhận và PDF thanh toán. Xem, tải hoặc gửi trực tiếp qua Messenger. Đây là phiếu xác nhận, không phải hóa đơn VAT.
12. Order → Thông tin giao hàng → Chỉnh sửa để lưu snapshot địa chỉ/phương thức/ghi chú của đơn. Sau Shipping/Completed không sửa tại đây. Chuyển trạng thái đơn theo workflow hiện có, độc lập trạng thái tiền.

Card bên phải có thể thu gọn; lịch sử không lặp đơn đang chọn. Composer giữ trong vùng nhìn, không mất draft khi polling. Tên Facebook, tên do nhân viên đặt và Contact xác minh được phân biệt.

## Dữ liệu nghiệm thu giữ lại

- Bộ TEST CRM02 cũ: Order `HSK-ORD-2026-02499`, Payment `HSK-PAY-2026-02500` vẫn Pending / 314.000đ.
- Thanh toán TEST mới: Order `HSK-ORD-2026-02521`, Payment `HSK-PAY-2026-02522`, Paid giả lập 314.000đ; Order vẫn Pending, không giao hàng.
- QR và PDF thanh toán đã gửi trong hội thoại TEST được chủ tài khoản cho phép, Meta báo Read; chủ tài khoản xác nhận mở PDF được.
- Danh sách chính xác và lịch sử gửi: `private/social_payment_controlled_test_20261129.json`. Không xóa Contact/Lead/Deal/hội thoại chung để dọn bộ TEST.
- Các fixture backend/browser tự rollback hoặc dọn đúng bản ghi do lần chạy sở hữu. Không reset series, không restore database.

## Tunnel và callback

Callback tại lần nghiệm thu: `https://historical-tunnel.invalid/webhooks/messenger`.

Quick Tunnel là URL tạm, không có cam kết uptime. PID còn chạy không chứng minh DNS/đăng ký tunnel còn hợp lệ. Lỗi lần này: NXDOMAIN và Cloudflare `Unauthorized: Tunnel not found`.

Từ PowerShell, trong App, dùng Python đã cài:

```powershell
./scripts/Start-MessengerTunnel.ps1 -Expose -RestartTunnel -PythonExe '<python.exe>'
python ./scripts/repair_messenger_callback.py --approved --url 'https://<hostname-moi>.trycloudflare.com/webhooks/messenger'
```

Chỉ dùng `-RestartTunnel` sau khi xác nhận lỗi. Chỉ dùng `-Expose`/`--approved` khi đã được phép công khai endpoint. Công cụ kiểm thử HTTPS/chữ ký/allowlist trước, rồi cập nhật App subscription, giữ nguyên fields và Verify Token. Không chạy vòng retry khi Meta bị hạn chế.

Gateway cố định `/webhooks/messenger`, Host và X-Frappe-Site-Name=`crm.localhost`; các đường dẫn CRM, Desk, Settings, private, database không được công khai. Không thay cấu hình Docker.

Muốn URL ổn định hơn cần named Cloudflare Tunnel hoặc ngrok và xác nhận riêng; chưa tự triển khai. Meta App tiếp tục Development, chỉ tài khoản có role kiểm thử; chưa Publish/App Review.

## Cài cập nhật cho thành viên

Đồng bộ App source theo `SOURCE_FILES.txt` vào App đã cài, giữ Bench link đang hoạt động. Chạy build App và clear-cache; không new-app/install-app lại. Bản này không đổi schema/patch; không cần migrate để nhận các endpoint và UI mới. Nếu quy trình nhóm yêu cầu migrate, backup site trước và dùng quy trình chung.

Frappe hiện có PyQRCode/Pillow và công cụ PDF đang dùng. Thiết lập ngân hàng, token, tunnel và dữ liệu riêng của site không được copy vào Git. Cần nghiệm thu lại trên Bench thành viên; chưa có site mới trong lần này.
