> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

> Cập nhật mới nhất: [CRM02 và kiểm thử Messenger thật](CRM02_COMPLETION_REPORT.md).
> Chủ App quyết định giữ **Development**, chưa App Review/Publish; không dùng bước
> Publish làm blocker. Tài liệu public bên dưới chỉ để chuẩn bị tương lai.

# Messenger Live, giao diện CRM và đơn hàng — 28/11/2026

Source: apps/hasaki_social_inbox trong repository nhóm, branch nhi. Site
crm.localhost, container crm-frappe-1. App đã cài được tái sử dụng. Không tạo/cài
lại App, đổi schema, core, Docker, volume, mount hoặc symlink; chưa stage/commit/push.

## Meta và webhook

Token PAGE hợp lệ, đúng App APP_ID_REDACTED và Page PAGE_ID_REDACTED. Graph API
v27.0. Scope đã cấp: pages_show_list, pages_messaging, pages_manage_metadata,
pages_read_engagement, leads_retrieval, public_profile. Tại lần kiểm tra đã ghi
nhận, token hết hạn **17:00 ngày 28/11/2026, giờ Việt Nam**; không phải token không
hết hạn. Hạn data access được ghi riêng trong bằng chứng JSON. Token có thể bị
thu hồi trước hạn. Không lưu giá trị token hoặc secret vào source/báo cáo.

POST App subscriptions và Page subscribed_apps đều HTTP 200 success. Đọc lại
thấy cùng 12 field: messages, message_echoes, message_deliveries, message_reads,
message_edits, message_reactions, messaging_postbacks, messaging_referrals,
response_feedback, messaging_feedback, messaging_in_thread_lead_form_submit,
leadgen. Tám field Messenger chính đều version v27.0. Giữ các field có trước khi
đăng ký, không gọi DELETE subscription.

Callback giữ nguyên:
https://historical-tunnel.invalid/webhooks/messenger

Giữ Verify Token hiện tại và gateway đã sửa giới hạn query Meta. Không xoay token,
không mở thêm endpoint public. Kiểm thử HTTPS 6 ca Passed: raw challenge,
token sai, cách ly CRM/Settings/API/private/assets/Zalo, unsigned POST,
signed POST rỗng, tampered body. Không gửi tin thật bằng bộ kiểm tra này.

## Thay đổi App

- CRM launcher mở Messenger hoặc Zalo trong dialog cùng trang CRM, giữ route và
  giao diện CRM khi đóng; vẫn giữ URL riêng để mở trực tiếp. Không sửa router hoặc
  sidebar core. Phiên bản CRM này chưa có hook sidebar ngoài phù hợp.
- Notifications Socket.IO chỉ gửi invalidation không có nội dung/PSID đến user
  quản lý và assignee, sau commit. API đọc lại vẫn áp dụng quyền hội thoại.
- WebSocket trên môi trường hiện tại **Failed**: auth callback của Socket.IO dùng
  origin crm.localhost, không kết nối được từ container. GET loopback 127.0.0.1:8000
  thành công. Không đổi cấu hình Bench/core/Docker để ép kết quả. Frontend dự phòng
  tự đồng bộ mỗi 2 giây khi tab hiển thị, có trạng thái rõ ràng, không xóa bản nháp
  hoặc trường CRM đang nhập. Đây là polling gần realtime, không báo là WebSocket Passed.
- API và trang Social đặt no-store/private, no-referrer, nosniff. PDF tải về qua
  POST có session/CSRF, không lưu File công khai hoặc thêm route cho tunnel.
- Catalog dùng CRM Product, SKU, giá, thương hiệu, loại da, lợi ích, thành phần và
  cách dùng sẵn có. Nội dung tư vấn đưa vào ô soạn để nhân viên duyệt, không tự gửi.
- Xem trước đơn tính tiền trên server; client chỉ gửi Product/qty và phí giao hàng.
  Bản xem trước ký HMAC, ràng buộc user, hội thoại, Contact/Lead/Deal, giỏ, giá,
  tổng tiền và thời hạn 10 phút. Chặn Contact/Deal hoặc Lead/Deal mâu thuẫn.
- Nhân viên phải lưu Contact đã xác minh và xác nhận danh tính trước khi tạo đơn.
  Demo chỉ xem trước. Live tạo HSK Order hiện có: source_channel Manual,
  source_store Messenger, Pending/Pending. Không tạo Payment hoặc đổi pipeline.
  Dùng controller/quyền A4.8 nguyên bản và integration_key riêng
  social:messenger:{conversation_digest}:{request_digest}. Không sửa đơn WooCommerce.
- Chống trùng bằng request ID, Redis lock, unique integration_key và transaction
  HTTP được commit trước khi nhả lock. Retry cùng request không tạo đơn mới;
  request ID dùng lại với giỏ khác bị từ chối.
- PDF xác nhận tạo trong bộ nhớ bằng wkhtmltopdf từ dữ liệu đã escape; không ảnh,
  URL hoặc local file từ client. Phiếu ghi rõ không phải hóa đơn thuế/xác nhận thu tiền.
  Chỉ tải/gửi đơn có khóa thuộc hội thoại và Contact khớp, với quyền read/print.
- Gửi PDF trực tiếp bằng multipart Attachment Upload API → attachment_id → Send
  API, không cho Meta truy cập private CRM. Gửi text/PDF đòi hỏi inbound trong 24h;
  đây là giới hạn thận trọng, chưa sử dụng cửa sổ quảng cáo 7 ngày hoặc Message Tags.
  Outbound được giữ Pending trước network; timeout không tự gửi lại. Echo dùng
  metadata ký để ghép đúng bản ghi. Lỗi PDF bất ngờ được lọc, không log secret.

## Kiểm thử và minh chứng

| Hạng mục | Kết quả |
|---|---|
| Backup DB/config/public/private files, đọc kiểm tra CRC/tar | Passed |
| Token/App/Page/scopes và subscription App/Page qua Graph v27.0 | Passed |
| HTTPS callback + giới hạn đường dẫn | Passed, 6 ca |
| Social Inbox/Zalo/permissions | Passed, 32 ca |
| Messenger event normalization, replay, thứ tự, chống trùng | Passed, 44 ca |
| Settings/encryption | Passed, 11 ca |
| Meta capabilities, hết hạn/sai loại/sai Page | Passed, 10 ca |
| Commerce/PDF/controller/permissions, rollback fixtures | Passed, 26 ca |
| Signed HTTP actual backend | Passed, 13 ca |
| Browser đồng bộ dự phòng/catalog/preview/CRM overlay, chốt Demo/Live/link/no-store | Passed, 10 ca |
| Browser edit/reaction/receipt/media | Passed, 7 ca |
| Browser Settings | Passed, 9 ca |
| A4.8 schema/controller | Passed, 6 ca, savepoint rollback |
| Dataset reconciliation | Passed, không drift |
| WebSocket end-to-end hiện tại | Failed, callback auth không kết nối hostname nội bộ |
| Thật: điện thoại → webhook → Message Log → Inbox | Passed |
| Thật: CRM UI → Meta Send API → echo/Delivered/Read | Passed; một lần gửi thử có chủ đích |
| Thật: ảnh và biểu cảm | Chưa có bằng chứng sự kiện; Not Tested tại mốc báo cáo |

Đã gửi duy nhất một tin thử theo yêu cầu, chỉ vào hội thoại có marker do chủ App
gửi: HSK LIVE TEST 2811. Chỉ một bản ghi cho nội dung trả lời thử, có provider ID;
echo/receipt không tạo bản sao. Event Read được Meta gửi sau đó. Có thêm một Page
echo khác trong hội thoại; không suy đoán nguồn là Business Suite khi chưa có minh
chứng thao tác. Không gửi đến hội thoại khác, không tự gửi đơn/PDF cho khách thật.

Fixtures của ORM rollback; browser/signed HTTP xóa đúng peer/event/session của lần
chạy. Không tạo Master Data. Giữ lại cuộc thử thật làm bằng chứng, không coi là rác
regression hoặc xóa dữ liệu thật để cân số lượng.

## Backup và audit

Backup trước thay đổi: prefix 20261128_151413-crm_localhost trong private/backups.
DB 1.257.778 bytes, public tar 14.151.680 bytes, private tar 10.240 bytes,
site config 596 bytes; đã đọc toàn bộ gzip và các file trong tar, parse config.
Không restore. Backup Frappe private-files là thư mục private/files; cấu hình
Messenger mã hóa riêng ở private root không được coi là nằm trong tar này.
Đã sao lưu bổ sung nguyên byte cấu hình Messenger mã hóa sau kiểm thử, lưu riêng
trong private/backups, quyền 0600; không đưa vào Git hoặc xuất credential.

Fingerprint riêng tại 15:16:10 đối chiếu 37 bảng, chỉ loại User.last_active. Lần
đối chiếu 15:40:43: không sửa/xóa bất kỳ hàng có trước, chỉ thêm 1 conversation và
3 message của cuộc thử thật. Event ledger kiểm tra riêng vì không nằm trong danh
sách 37 bảng của baseline cũ. Không còn peer commerce fixture. Counts A4.8 vẫn
1257 Order, 3720 Item, 1215 Payment. Frozen dataset vẫn 1200 Order, 3663 Item,
1200 Payment, không drift. Đối soát cuối và số liệu Social cập nhật ở JSON audit.

Lỗi strict audit ở đợt trước do Administrator.last_login vẫn được giữ nguyên trong
báo cáo lịch sử: Activity Log xác nhận đăng nhập thật ngày 28/11 lúc 14:38:29.
Không loại trường last_login, không sửa DB để ép Passed. Baseline mới của đợt này
được tạo sau đăng nhập đó và trước phát triển commerce; kết quả mới không thay thế
hoặc biến kết quả Failed lịch sử thành Passed.

Source scan: 106 file, 50 Python parse hợp lệ; không có credential thật hoặc file
backup/env/log trong manifest. Git Frappe/CRM core sạch. Quét mở rộng 7 credential
hiện tại/lịch sử trên 21 log phát hiện mật khẩu DB ở 4 file database.log/log.2,
6 lần xuất hiện; timestamp gần trước đó là 22/11 và 06/10/2026. Không phải token
Messenger. Đã che đúng chuỗi bằng ký tự cùng độ dài, không đổi DB/config hoặc xóa
nội dung log khác, không gián đoạn writer đang append. Bản gốc mã hóa và SHA-256
được giữ ở private/backups, quyền 0600, đã decrypt kiểm tra hash. Sau xử lý quét
lại không còn match. Không đưa log gốc, archive mã hóa hay secret vào Git.

## Not Tested end-to-end

- Meta Published/Live, Advanced Access/App Review/Business Verification và tài khoản
  không có App role. Token của quản trị viên không chứng minh quyền phục vụ công chúng.
- Phone image/reaction/edit, CSAT/feedback, Lead Ads thật và Business Suite theo
  kịch bản thao tác xác định. Lead Form/feedback chưa hỗ trợ đầy đủ vẫn Deferred tối thiểu.
- Tạo đơn qua browser/HTTP đồng thời trên giao dịch thật; gửi PDF upload/download
  trên đơn thật qua Meta. Backend tạo đơn/PDF và idempotency đã test rollback/mock;
  không tạo giao dịch thật chỉ để gắn nhãn end-to-end Passed.
- Full A4.8 HTTP regression có ghi dữ liệu không chạy lại trong đợt này: suite cũ
  giữ records và có tác động Assignment Rule. Controller/schema + frozen reconcile
  + fingerprint đã chạy. Không thay rule metadata hoặc credential để làm Passed.
- Cài App lần đầu, cập nhật trên máy/site thành viên khác, tải lớn, token refresh
  dài hạn, restart máy/tunnel và hostname HTTPS cố định.

Yêu cầu cho mọi khách nhắn Page xem [Public readiness](MESSENGER_PUBLIC_READINESS.md).
Chỉ cấu hình trong Meta Dashboard còn cần phiên đăng nhập của chủ App; không mở
CRM ra Internet để thay thế bước Meta Publish/quyền.
