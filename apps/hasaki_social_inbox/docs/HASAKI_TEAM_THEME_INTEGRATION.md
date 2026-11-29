# Tích hợp theme chung Hasaki vào Social Inbox

Đã triển khai ngày 29/11/2026, dựa trên origin/main `3f3acd3`; [báo cáo nghiệm thu](HASAKI_TEAM_THEME_DEPLOYMENT_REPORT.md). Bảy file branding gốc của nhóm giữ nguyên; theme dùng trong App là bản dẫn xuất có phạm vi CRM.

## Cơ chế

- `website.py` thêm class `hasaki-crm-shell` trước khi Vue khởi tạo. Theme chung được tải cả cho người dùng CRM không có quyền Social; quyền API và route Social vẫn do `app_permission()` quyết định.
- `public/team-theme.css` giữ 64 rule và khai báo màu của Trâm, giới hạn selector vào body CRM. Sidebar, header, button/input/list/kanban/filter gốc dùng theme chung.
- Social tải CSS theo thứ tự `social.css`, `team-theme.css`, `branding.css`. File cuối chỉ giữ tương thích bố cục nghiệp vụ và phần nối sidebar/header. Không thêm banner logo thứ hai.
- Icon/favicon lấy nguyên bản PNG 200×200 từ `branding/assets/hasaki-logo.png`. Tên thống nhất là **Hasaki CRM**; cấu hình logo tùy chỉnh của người dùng không bị ghi đè tự động.
- Không thay API, webhook, token, DocType, schema, controller hoặc JavaScript nghiệp vụ. Không cần migrate cho thay đổi này.

## Trước khi áp dụng

1. Xác nhận đúng repository/nhánh và App đã cài; sao lưu source chưa commit, database, public/private files và cấu hình branding. Đọc toàn bộ backup để xác nhận gzip/tar/zip hợp lệ; thử phục hồi trên hệ thống khác là một kiểm tra riêng.
2. Lưu hash các file sẽ sửa, Git status, HEAD và snapshot dữ liệu. Dừng nếu source/cấu hình thay đổi so với bản đã duyệt.
3. Kiểm tra `apps/crm/frontend/src/main.js` và CSS build hiện tại. **Chỉ có một cơ chế tải theme chung**: máy dùng App renderer này không chạy thêm `branding/apply-branding.ps1` hoặc thêm import theme vào core. Nếu core đã được patch, dừng để lập kế hoạch chuyển sang một cơ chế duy nhất; không tự xóa tùy chỉnh core.
4. Đọc danh sách thay đổi và duyệt trước khi sửa site đang chạy. Đồng bộ theo `SOURCE_FILES.txt`; dùng `scripts/sync_runtime.py --check` để phát hiện mirror thiếu file. Không thay Docker, volume hoặc symlink hiện có.

## Áp dụng sau khi được duyệt

1. Chỉ đồng bộ những file App đã duyệt vào source chính và runtime mirror; không chép cả thư mục snapshot đè lên repository.
2. Build frontend CRM trong Bench hiện hữu theo quy trình của máy (`yarn --cwd apps/crm/frontend build`). Source core giữ nguyên. CSS App phục vụ trực tiếp, có fingerprint SHA256 trong URL; không cần build lại JS nếu JS không đổi. Nếu cần build App, dùng quy trình build App hiện có.
3. Cập nhật FCRM Settings qua ORM/native Settings. Site đang dùng logo tùy chỉnh chỉ chuyển sang logo nhóm khi chủ site duyệt riêng. Hàm `hasaki_social_inbox.branding.apply(force=True)` có thể ghi đè cả ba trường nhận diện, vì vậy phải so sánh trước và xác nhận chỉ các trường đã duyệt thay đổi; không dùng như hook tự động bắt buộc cho cả nhóm. Không xóa file logo cũ.
4. Clear cache đúng site, mở lại CRM. Không migrate, không cài lại App, không thay cấu hình Messenger.
5. Kiểm tra Home, Leads, Deals, Contacts, Kanban, Sidebar, Messenger, Tracking, Order, Payment ở 1920×1080, 1440×900 và 1366×768; đối chiếu dữ liệu từng trường. Preview cô lập không thay thế nghiệm thu trên site đã triển khai.
6. Chạy backend, CRM02, A4.8 HTTP và nhận/gửi thật chỉ ở hội thoại TEST được phép. Ghi rõ kiểm tra chưa thực hiện. Assignment Rule có thể đổi metadata do endpoint Lead thật; báo cáo thay đổi thực tế, không sửa database để ép audit Passed.

## Rollback có giới hạn

- Dừng triển khai/gửi thật, lưu snapshot hiện tại và đối chiếu hash. Chỉ khôi phục file App thuộc bản tích hợp nếu hash hiện tại vẫn đúng bản đã áp dụng; dừng khi có sửa đổi mới của người khác. Với file mới, chỉ gỡ đúng file đó sau khi kiểm tra hash và không còn tham chiếu. Không dùng reset/clean hoặc chép toàn bộ backup đè source.
- Khôi phục đúng các trường FCRM Settings đã đổi qua ORM từ backup riêng tư, chỉ khi giá trị hiện tại vẫn là giá trị triển khai. Không khôi phục toàn bộ Settings, site_config, Messenger config hoặc database. Metadata thay đổi do rollback phải được báo cáo.
- Nếu đã build CRM live, khôi phục đúng built assets và `www/crm.html` từ backup tương ứng, có kiểm tra hash; source core vốn không đổi. Clear cache, chạy lại kiểm tra route và audit.
- Không chạy `branding/revert-branding.ps1` một cách tự động: script đó dành cho cách patch core của nhóm và không khôi phục đầy đủ phần mở rộng Social hiện tại.
- Rollback Git merge là thao tác riêng cần phê duyệt; không dùng reset để bỏ công việc chưa commit. Không tự restore database, không thay Verify Token hoặc phục hồi callback tunnel đã hết hiệu lực.

## Kiểm tra sau triển khai

Đã chạy build CRM live, backend/schema 344, theme/branding 18, native UI 87 + 9, shell/polling/mobile 90, CRM02 browser 40, Tracking scope 19, signed Messenger/Tracking HTTP 13 + 13 và A4.8 HTTP/schema 37. Kiểm tra Messenger thật gồm text/ảnh nhận, phản hồi, echo, Read/reaction và Tracking Today; ảnh chụp sau triển khai dùng HTML/assets/API thực. Xem báo cáo nghiệm thu để đọc phạm vi, metadata audit và các mục Not Tested. Không coi snapshot tuyệt đối là Passed khi có thay đổi đã được ghi nhận.
