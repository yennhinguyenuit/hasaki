> Cập nhật 28/11/2026: xem [Messenger Live & commerce](MESSENGER_LIVE_COMMERCE_REPORT.md) và [khách ngoài nhóm](MESSENGER_PUBLIC_READINESS.md). Nội dung dưới giữ mốc kiểm thử lịch sử.

# Social Inbox Test Report — 2026-11-28

Environment: Frappe 15.127.1 / CRM 1.92.0 / crm.localhost / crm-frappe-1.
Không gửi tin đến Facebook/Zalo thật. Chi tiết ca trong các JSON cùng thư mục.

| Kết quả | Phạm vi | Bằng chứng |
|---|---|---|
| Passed 32/32 | Backend/schema/permission/channel isolation/idempotency/CRM links/immutable history/adapter mock/timestamp | test_unit_result.json |
| Passed 20/20 | HTTP thực, request nhận/gửi đồng thời, webhook Meta/Zalo có chữ ký mô phỏng, sửa body bị chặn, REST/Guest bị chặn | test_http_result.json |
| Passed 12/12 | Hai UI Vue nhận/gửi Demo, status, phân quyền control, tách kênh, launcher CRM | test_browser_result.json |
| Passed 37/37 | A4.8: 13 Lead + 18 WooCommerce + 6 schema | test_a48_regression_result.json |
| Passed | Backup gzip CRC/tar payload, install App lần đầu trên site hiện có, migrate và migrate lặp, build, wheel contents | DEPLOYMENT_REPORT.md |
| Passed | Dữ liệu giao dịch/CRM cũ; dataset đủ 1.200/3.663/1.200; không drift/link/payment/status thay đổi | test_preservation_result.json |
| Passed | Không còn Social Conversation, Message hoặc deletion feed thuộc test; token/config provider giả được dọn | test_preservation_result.json |
| Failed (strict metadata comparison) | Assignment Rule.modified khác backup sau regression; không tự sửa timestamp để đổi kết quả | test_preservation_result.json |

Strict snapshot không Passed tuyệt đối: ngoài User.last_active (duy nhất trường
được loại trừ), còn DefaultValue.installed_apps được thay bằng danh sách có App mới
theo việc cài đặt được cho phép và Assignment Rule.modified thay đổi trong regression.
Đã đọc SQL backup và so sánh từng trường Assignment Rule: chỉ `modified` khác;
điều kiện, users, rule, priority và cấu hình phân công giữ nguyên. Không ghi database
để sửa fingerprint. Hạng mục strict metadata trên vẫn ghi Failed, không bỏ qua.

Browser test dùng session tạm của user tư vấn hiện có để kiểm tra cookie/CSRF và
router CRM đúng cơ chế. Session.start được mock chỉ trong process CLI của test
để tránh ghi last_login/last_ip của User; chỉ tạo record/cache session tạm, xóa đúng
SID sau test. Không reset mật khẩu và không thay source core. Nội dung và user
trong fixture là dữ liệu demo nhóm; SID không xuất ra báo cáo hoặc source.
Unit suite rollback từng ca và rollback transaction cuối để giải phóng lock MariaDB.
HTTP/browser cleanup dùng ORM với for_reload trên đúng record UUID của lần chạy,
tránh tạo Deleted feed mới. 75 feed phát sinh từ các lần chẩn đoán trước đã dọn
đúng phạm vi hai DocType mới; không còn orphan Social Comment sau lần cuối.

## Not Tested end-to-end

- Page/OA thật: đăng ký app/quyền, HTTPS callback public, sự kiện thật và gửi đến người nhận được phép.
- OAuth/token expiry/refresh, rate limit, cửa sổ nhắn tin/chính sách provider; chưa triển khai tự refresh.
- Password login/2FA từ màn hình đăng nhập; browser suite dùng session test tạm, không dùng password của Nhi.
- Cài trên Bench/site sạch của thành viên khác. Đã install lần đầu trên site hiện có và migrate lặp tại đây.
- Nhánh hook tạo consultation_request khi HSK Consultation Request được cài thêm; DocType đích hiện chưa có.
- UI manager phân công và click xuyên sang hồ sơ CRM; quyền/phân công/link đã kiểm tra backend, browser chạy bằng Sales User.
- Load/stress dài hạn, đa worker production, hơn 100 hội thoại/500 tin trong UI; Desk vẫn xem toàn bộ.
- API ngoài text, media, delivery/read receipts, broadcast/template: chưa triển khai, ngoài phạm vi bản này.

Các lỗi tìm được và đã sửa trước lần cuối: autoname hash tự đổi PK khi duplicate;
snapshot MariaDB giữa request đồng thời; datetime còn tzinfo; tên controller website
cần dấu gạch dưới; challenge Meta cần text/plain; API token riêng không thay thế
session/cookie mà router CRM cần. Những lỗi này không còn Failed trong suite cuối.
