# Nghiệm thu tích hợp frontend chung Hasaki — 29/11/2026

Đã áp dụng lên `crm.localhost` bằng Custom App hiện hữu, build CRM production và clear cache. Không sửa source core, Docker, mount, symlink hoặc schema; không chạy migrate. Giữ Messenger, Tracking, Order và Payment của Nhi. [Cơ chế tích hợp và rollback](HASAKI_TEAM_THEME_INTEGRATION.md).

## Source và Git

- Theme/logo chung từ main `3f3acd35f2937686b516d24bf9e3eba1e60e4b0c`. Giữ đủ 64 rule, scope vào body CRM, tải đúng một lần qua App renderer. Không chạy thêm apply-branding.ps1 hoặc import theme vào core.
- Tên **Hasaki CRM**, sidebar/header xanh nhóm; các thao tác nghiệp vụ Social giữ màu/bố cục hiện hữu.
- Merge main vào nhi sau nghiệm thu: `32863540cc8f31f275cda9c9c05678ee90d8523a`. Merge commit chỉ có 7 file branding upstream. Custom App và thay đổi Technical Contract cũ vẫn chưa commit. Chưa push.
- Manifest App 179 file. Khi dùng runtime mirror, đồng bộ theo manifest và kiểm tra `scripts/sync_runtime.py --check`; không tạo/cài lại App.

## Kết quả

| Nhóm | Kết quả |
|---|---|
| Build CRM live | Passed, 3332 modules, 16 giây; core Git sạch |
| Backend/schema | Passed 344 |
| Theme/branding | Passed 18; có 10 ca giao với nhóm backend |
| UI thực tại 3 viewport desktop | Passed 87; 30 ảnh trực tiếp từ site |
| Control native thực | Passed 9 |
| Shell, menu/route, polling/unread, focus và mobile/login | Passed 90 |
| CRM02 native browser | Passed 40; fixture được dọn đúng phạm vi |
| Tracking scope browser | Passed 19; gồm khách chưa có Contact/Lead/Deal |
| Signed Messenger/Tracking HTTP | Passed 13 + 13; chống trùng/concurrency/chữ ký/sự kiện |
| A4.8 HTTP/schema | Passed 37 = 13 Lead + 18 WooCommerce + 6 schema; config tạm khôi phục đúng byte, không còn fixture |
| Gateway / HTTPS công khai | Passed 9 + 6; chỉ webhook, CRM/API/settings/assets khác đều chặn |
| Messenger thật trên UI và Tracking Today | Passed 9; text/ảnh inbound, phản hồi CRM, echo không trùng, Delivered/Read và reaction |

Không cộng các nhóm thành tổng test case duy nhất do có phạm vi giao nhau. Không dùng asset/Settings mock để chụp minh chứng sau triển khai. Backup và ảnh riêng tư lưu ngoài repository; không đưa thông tin khách hàng lên Git.

## Dữ liệu và bảo mật

- Dataset đóng băng 1200 Order / 3663 Item / 1200 Payment không drift; đối chiếu từng trường của mọi giao dịch cũ Passed. Tổng live gồm giao dịch cũ và TEST vẫn là 1260 Order / 3723 Item / 1218 Payment.
- So sánh tuyệt đối toàn snapshot **không Passed**: có thay đổi `Assignment Rule.modified` từ A4.8 HTTP, watermark và timestamp đọc/nhận trong hội thoại TEST, cùng 4 message và 13 webhook event thật mới. Không bỏ qua các chênh lệch này. Chỉ loại `User.last_active` khỏi so sánh; `Administrator.last_login` không đổi. Không sửa database để ép audit Passed.
- FCRM Settings đổi logo/favicon được duyệt; native save cập nhật modified của parent và sáu dòng dropdown, nội dung/menu giữ nguyên. Website Settings giữ nguyên.
- Page Access Token, App Secret, Verify Token giữ nguyên; Messenger storage chỉ đổi callback. Meta App/Page readback có cùng 12 fields, Graph v27.0. Giữ Development/quyền hiện có.
- URL Quick Tunnel đang dùng được lưu trong Messenger Settings. Không hardcode URL/credential vào source. Gateway vẫn loopback và chỉ forward `/webhooks/messenger` với Host crm.localhost.

## Phạm vi chưa kiểm thử

- Chưa cài mới/nâng cấp trên máy/site khác, chưa diễn tập restore toàn database.
- Chưa nghiệm thu dark mode/browser khác Chromium hoặc độ ổn định tunnel dài hạn sau reboot.
- Chưa thử lại khách không có role Meta trong đợt theme; App Review/Publish không thuộc phạm vi. Dashboard chỉ thống kê dữ liệu Meta thực sự cấp cho webhook.
- Email thật, thu tiền/giao hàng thật không thực hiện. CRM02 dùng dữ liệu giả lập, QR TEST và PDF tải qua API có đăng nhập; lần này không gửi lại PDF/QR thật vào Messenger.
- Harness standalone cũ dùng selector trước redesign không chạy lại; các chức năng được kiểm tra bằng native browser/signed HTTP hiện hành. Pipeline/task/aftercare có backend regression; thao tác lịch chăm sóc sau bán trên UI chưa chạy lại riêng trong đợt theme.

## Rollback

Chỉ khôi phục file App đã đổi từ backup source có hash guard, cùng đúng các trường branding đã đổi qua ORM; giữ các tin/sự kiện thật và mọi giao dịch. Nếu build live cần rollback, khôi phục built assets/www entry đúng phiên bản. Không reset/clean/stash để bỏ local work, không tự restore database, không phục hồi callback đã chết. Rollback Git merge là thao tác lịch sử riêng. Xem hướng dẫn chi tiết bên trên và evidence riêng tư của chủ site.
