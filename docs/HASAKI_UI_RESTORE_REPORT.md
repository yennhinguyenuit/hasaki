# Khôi phục giao diện Hasaki CRM — 06/12/2026

## Bản tham chiếu và phạm vi

Đối chiếu Git `3f3acd3` (branding chung của Trâm), `14f2816` (bản bàn giao tích hợp), backup trước refactor ngày 01/12 và ảnh thực tế `branding-live-20261129/screenshots/actual`. Bản nhóm có sidebar xanh đậm `#254f3c`, header xanh `#326a50`, nhóm Workspace/Social và Dashboard native. Đợt refactor/RBAC sau đó thay bằng sidebar phẳng nền sáng và chuyển root sang Workspace.

Chỉ cập nhật 5 file giao diện; không checkout/reset toàn repository hoặc thay thế backend. Giữ nguyên source chưa commit trước đợt này. Không lấy UI trên Internet hoặc nâng Frappe/CRM.

## Đã triển khai lên crm.localhost

- Khôi phục sidebar/logo/màu/group Workspace–Social theo bản nhóm, có thu gọn nhóm, trạng thái active chính xác theo URL và query. Menu vẫn lấy từ capabilities phía server, không mở thêm quyền.
- Administrator dùng sidebar và Dashboard native, có KPI/biểu đồ như bản trước; các trang Lead, Deal, Contact, Tasks… giữ component native. Tài khoản bộ phận giữ Dashboard/Workspace dữ liệu theo quyền và scope, không gọi API tổng hợp toàn site trái quyền.
- Giữ Messenger/Tracking/Order/Payment và các dialog mới; đồng nhất header/link màu Hasaki, bỏ mã hash kỹ thuật khỏi tiêu đề task aftercare ở lớp hiển thị.
- Sửa startup race: lưu URL ban đầu, chờ `router.isReady()` rồi điều hướng về đúng URL. Giữ native router guards. Deep link Messenger/Dashboard không bị redirect ban đầu sang Leads/Setup/Workspace làm mất trang.
- Giữ escape JSON an toàn của runtime khi đưa capabilities vào HTML; không bỏ bản sửa bảo mật đã có.
- Build, clear cache và restart trên site chính; không migrate, đổi schema, DocType, Role hay Assignment Rule.

## Messenger

Nguyên nhân thực tế: hostname Quick Tunnel cũ lỗi DNS; cloudflared vẫn chạy nhưng log báo “Tunnel not found”. Gateway loopback 8787 phản hồi đúng, Host Header định tuyến crm.localhost. Token PAGE hợp lệ, đúng App/Page, `expires_at=0`, đủ `pages_messaging` và `pages_manage_metadata`; Graph v27.0 đọc được. Không đổi token/App Secret/Verify Token.

Đã restart đúng tunnel sở hữu và cập nhật callback qua Graph API bằng script có sẵn; Meta xác minh thành công, giữ 12 field. URL hiện tại đọc trong Messenger Settings và state vận hành; không hardcode vào App/installer. Gateway chỉ public `/webhooks/messenger`, không public CRM/API/private files.

Kiểm HTTPS xuyên Cloudflare→gateway→Frappe: raw challenge 123456789/HTTP 200, sai token bị từ chối, URL CRM/API/private bị chặn, POST thiếu chữ ký bị từ chối, empty signed POST 200. Empty probe không tạo message.

Sau khi callback khôi phục, runtime thực sự nhận 1 inbound từ hội thoại được phép: đúng Page, MID không trùng, tạo 1 Lead nguồn Facebook, phân công Sale và Lead owner khớp. Xác nhận tiếp nhận của automation hiện có được Meta báo **Delivered**. Tracking live hiển thị 1 hội thoại, 2 tương tác, 1 tin nhận, 1 tin gửi, 1 Lead. Operator không tự gửi tin thay khách hoặc nhấn gửi từ CRM. Sale mở được hội thoại và soạn trả lời, nút gửi khả dụng; draft kiểm tra đã được xóa lại, không được gửi.

Quick Tunnel miễn phí có thể mất hostname; không khẳng định ổn định vĩnh viễn. Khi lỗi DNS/tunnel phải kiểm public thật trước khi restart và xác minh lại callback bằng các script hiện có. Không tạo gateway/Meta App/ngrok/LIVE TEAM mới.

## Kiểm thử và bảo toàn

| Mục | Kết quả thực tế |
|---|---|
| Trình duyệt site chính: năm bộ phận, sidebar, Workspace, Lead/Deal, Messenger, Tracking, quyền API, native Dashboard, mobile | **Passed 19 kiểm tra**, không JavaScript page error |
| Chụp/đối chiếu lại native Dashboard và hội thoại thật site chính | **Passed 3 kiểm tra**, ảnh thật private |
| QA: năm vai trò, quote PNG, sáu chứng từ PNG/PDF, nhóm menu và các route | Các thao tác kiểm được; **Partial/Failed tổng lượt** do 1 JavaScript TypeError gắn request native `crm.api.dashboard.get_dashboard` |
| Dashboard QA đọc trực tiếp server | Trả 17 widget và serialize JSON được; lỗi browser QA chưa xử lý triệt để. Không tái hiện trên site chính, không sửa core hoặc dữ liệu để ép Passed |
| QA smoke nghiệp vụ sau khôi phục | **Passed 4/4**: quote trước Contact/Deal, discount+checkout; COD/documents/aftercare exactly-once; Banking thiếu/đủ/duplicate/giới hạn Kho; extraction nhiều tin, không ghi đè. Rollback fixtures, mock provider/SMTP |
| Backend nghiệp vụ |95 file Python và 11 component frontend nghiệp vụ so với bản hoàn thành trước: **0 thay đổi**; không rollback quote/PNG/PDF/extraction/COD/Banking/CSKH/permissions |
| Core | Git Frappe và CRM sạch, không nâng phiên bản |
| Dataset | Frozen **1.200 Order / 3.663 Item / 1.200 Payment** vẫn đủ và khớp source |
| Các hàng cũ trong baseline | Không xóa/thay đổi Order 1257, Item 3720, Payment 1215, Lead 144, Deal 30, Contact 114, Address 100, Product 200, Has Role 65, Assignment Rule 2 |
| Thay đổi dữ liệu hợp lệ trong lúc làm | +1 Lead, +1 Conversation, +2 Message từ inbound thật và auto-ack; giữ nguyên, không reset. Vì có dữ liệu mới, snapshot tổng không giống tuyệt đối; hash các hàng cũ vẫn khớp |
| Credentials | Hash plaintext token/App Secret/Verify Token/App ID/Page ID giữ nguyên; chỉ cập nhật public callback URL |
| Gửi trả lời thủ công/ảnh/PDF thật từ CRM, read/reaction thật | **Not Tested** theo yêu cầu không tự gửi tin. Không dùng mock hay empty webhook để tuyên bố live E2E |
| A4.8 HTTP toàn bộ, SMTP/ngân hàng/giao hàng thật | Không chạy lại trong đợt UI này; không sửa API/plugin/backend. Baseline 37/37 A4.8 thuộc báo cáo trước, không tính là test mới |

User/session telemetry thay đổi tự nhiên do kiểm đăng nhập. Không chỉnh DB để làm test Passed. Native QA optional setup đã được Skip qua UI, không cấu hình email hoặc sửa cờ trực tiếp bằng SQL.

## File thay đổi trong đợt này

- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social.bundle.js`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/branding.css`
- `apps/hasaki_social_inbox/hasaki_social_inbox/website.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/header.js`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/home.js`

Thêm báo cáo này. Hai biến thể UI trước đây ở `website.py`/`header.js` đã được đối chiếu và giữ các khác biệt cần thiết (escape JSON, điều hướng và header). Không chép đè các biến thể backend legacy đang hoạt động.

## Backup, ảnh và rollback

- Backup trước: site `private/backups/20261206_111527-crm_localhost-*`, đã kiểm đọc gzip/tar; source+site config+Settings encrypted tại `private/ui-restore-20261206/source-config-before.tar.gz`.
- Backup cuối bảo vệ hội thoại mới: site `private/backups/20261206_115920-crm_localhost-*` (DB/files/config); không restore.
- Backup source host: `%LOCALAPPDATA%/HasakiSocialInbox/ui-restore-20261206/source-before.zip`, có riêng repo/runtime. Source cuối được lưu riêng ngoài Git.
- Ảnh **site chính thực tế**: `%LOCALAPPDATA%/HasakiSocialInbox/ui-restore-20261206/main/`: `administrator-dashboard.png`, `administrator-messenger.png`, `sales-workspace.png`, `sale-leads.png`, `sale-deals.png`, `sale-live-conversation.png`, `marketing-tracking.png`, `manager-tracking.png`, `warehouse-orders.png`, `cskh-workspace.png`, `sale-mobile.png`.
- `qa/` là ảnh môi trường độc lập, không dùng thay ảnh site chính. Ảnh có dữ liệu thật giữ private ngoài Git, không đưa vào repository.
- Rollback nếu cần: phục hồi đúng 5 file UI từ bản repo/runtime tương ứng, build App, clear cache/restart. Không restore database, Settings, token hoặc callback cũ vì sẽ làm hỏng kết nối đã khôi phục. Không reset/stash/ghi đè toàn working tree.

Nhánh vẫn `nhi`, HEAD `14f2816`; index không được thay đổi, không stage/commit/push. Người dùng nhấn Ctrl+F5 ở tab CRM đang mở để nhận bundle mới. Sale mở Messenger và chọn hội thoại đã nhận; Marketing mở Tracking.
