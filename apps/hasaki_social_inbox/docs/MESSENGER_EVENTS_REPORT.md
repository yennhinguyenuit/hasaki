> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

> Cập nhật 28/11/2026: xem [Messenger Live & commerce](MESSENGER_LIVE_COMMERCE_REPORT.md) và [khách ngoài nhóm](MESSENGER_PUBLIC_READINESS.md). Nội dung dưới giữ mốc kiểm thử lịch sử.

# Messenger events và xác minh Meta — 2026-11-28

Callback đã được Meta xác minh thành công; người dùng xác nhận sau bản sửa gateway.
Source nằm ở apps/hasaki_social_inbox trên branch nhi, mirror chạy trong Bench.
Chưa stage, commit, push hoặc merge. Không thay core, Docker config, mount/symlink
đang dùng, controller/schema A4.8 hoặc pipeline CRM.

## Nguyên nhân và bản sửa đã được chứng minh

Meta thực tế gửi 6 query parameters: đủ hub.mode, hub.verify_token, hub.challenge
và 3 tham số bổ sung. Gateway trước đó dùng max_num_fields=3 và yêu cầu đúng bộ
3 key, nên trả HTTP 400 tại query_shape, trước khi request tới Frappe. Không có
bằng chứng Verify Token sai hoặc Cloudflare/DNS/TLS gây lỗi này. Xoay token chỉ
thực hiện một lần theo yêu cầu vì token cũ lộ ảnh; không tiếp tục xoay khi điều tra.

Gateway mới nhận tối đa 32 trường trong URL giới hạn 8 KiB, yêu cầu mỗi trường
xác minh xuất hiện đúng một lần, chặn cmd, bỏ mọi tham số bổ sung. Origin URL cố
định và chỉ nhận mode/challenge; token chuyển bằng header nội bộ để tránh URL log.
Host và X-Frappe-Site-Name cố định crm.localhost. CRM/Desk/Settings/API khác,
private files, assets và Zalo vẫn 404 trên tunnel. Không gửi Cookie/Authorization
của caller vào Frappe. POST không cho query, phải JSON và HMAC đúng raw body.

Bằng chứng thực tế:

| Thời điểm UTC | Request | Kết quả |
|---|---|---|
| 07:55:37 | Meta, 6 fields, gateway query_shape | 400; không tới Frappe |
| 07:57:39 | Meta, cùng 6 fields sau bản sửa | 200; token_match=true; challenge_body_exact=true |
| Trace cuối | 25ccb7a5bc3a48d081be980cab7cb961 | Gateway 31 ms, backend 0,89 ms; text/plain; không redirect |

Challenge Meta thật dài 10 byte, không lưu giá trị; log chỉ lưu length/hash và
kết quả so sánh. Challenge kiểm thử 123456789 trả đúng 9 byte nguyên bản. Người
dùng xác nhận Verify and Save thành công. Meta API sau đó trả Page subscription
active=true và callback_matches=true. Tunnel/process và Verify Token được giữ nguyên.

## Callback và vận hành

`https://historical-tunnel.invalid/webhooks/messenger`

Đây là Quick Tunnel tạm thời. Đóng Windows/Docker/helper hoặc khởi động lại tunnel
có thể làm mất URL; cần lấy URL mới và cập nhật Meta. Không tự đổi sang ngrok/named
tunnel. Backend và gateway chỉ phục vụ endpoint Messenger qua public gateway.

Verify Token: đăng nhập System Manager tại http://crm.localhost:8000/hasaki-messenger-settings,
chọn Lấy Verify Token → Chép token. Không gửi token lên chat/chụp ảnh. Secret/token
lưu mã hóa trong private site file 0600, không nằm trong source hoặc manifest.
Token cũ đã bị vô hiệu hóa; Page Access Token, App Secret, flags gửi và cấu hình
khác được bảo toàn trong lần xoay. GET challenge không phụ thuộc pages_manage_metadata.

DNS Google/Cloudflare cùng xác nhận A và AAAA công khai. TLS được xác minh bình
thường, TLS 1.3; HTTP/1.1 và Chromium HTTP/2 trả 200/raw challenge, không HTML/JSON/
redirect/login. Không tắt kiểm tra chứng chỉ. Cảnh báo cloudflared không tìm thấy
origin cert của named tunnel không phải nguyên nhân: Quick Tunnel đã đăng ký kết
nối HTTP/2 tới Cloudflare và request Meta thật đi tới origin thành công.

## Graph API v27.0 và khả năng kết nối thật

Đối chiếu Page reference v27.0 và các tài liệu webhook chính thức của Meta, kể cả
bản Markdown trực tiếp khi web reader bị 429. Đã kiểm tra API thật, response header
facebook-api-version=v27.0. Token PAGE hợp lệ, khớp App/Page; không xuất credential.

| Mục | Kết quả hiện tại |
|---|---|
| Page identity/token/App/Page match | Passed |
| pages_messaging | Có |
| pages_manage_metadata | Chưa có; đọc Page/subscribed_apps bị 403, Meta code 200 |
| leads_retrieval | Chưa có |
| App Page callback | Active, đúng URL, Meta đã xác minh |
| App Page subscription fields | API đang trả danh sách rỗng sau Verify and Save |
| Page đã subscribe App và field nào | Chưa xác minh được do thiếu pages_manage_metadata |
| App Review/quyền vận hành với người ngoài App | Not Tested |

Vì vậy chưa tuyên bố đã nhận sự kiện kinh doanh thật. Cần chọn và lưu các fields
ở đúng object Page trên Meta, cấp Page Access Token có pages_manage_metadata và
đăng ký App cho Page. Các field ưu tiên: messages, message_echoes,
message_deliveries, message_reads, message_edits, message_reactions,
messaging_postbacks, messaging_referrals, response_feedback. Lead Ads cần thêm
leads_retrieval, quyền truy cập Lead và các quyền liên quan theo cấu hình Meta.
Backend không tự subscribe, gửi tin, nhập Lead hoặc bật scheduler/mail.

## Phân loại sự kiện và dữ liệu

| Subscription field | Wire key | Xử lý đã triển khai |
|---|---|---|
| messages | message | Text và attachment-only; một message theo Page/mid |
| message_echoes | message.is_echo | Outbound từ Page/Business Suite, kể cả standby echo; metadata HMAC gắn với send reservation |
| message_deliveries | delivery | mids/watermark; cho phép không có top-level timestamp; cập nhật outbound Delivered |
| message_reads | read | Watermark theo Page/PSID; chỉ tăng tiến tới Read |
| message_edits | message_edit | mid/text/num_edit; giữ nội dung gốc; áp dụng revision mới nhất |
| message_reactions | reaction | react/unreact theo mid/actor/timestamp; tombstone chống react cũ quay lại |
| messaging_postbacks | postback | Intent nút; payload xác nhận có chữ ký/thời hạn/Page/PSID/Contact; không tự đổi Order/Payment |
| messaging_referrals | referral hoặc message.referral/postback.referral | Source/type/ad ID, hash ref; không tự tạo Lead hoặc đổi Lead Source |
| response_feedback | response_feedback | Good response/Bad response theo mid, chỉ outbound; chống trùng/đến sai thứ tự |
| leadgen | changes[].value | Deferred, chỉ lead/form/ad IDs; không tải field_data hoặc tạo CRM Lead |
| messaging_in_thread_lead_form_submit | Conditional | Deferred, không lưu câu trả lời cá nhân |
| messaging_feedback | Conditional template feedback | Deferred; không suy diễn cấu trúc chưa xác minh |
| Sự kiện khác | Không hỗ trợ | Xác thực → fingerprint/type/state tối thiểu → 200; không lưu raw payload |

Messages hỗ trợ image/audio/video/file/sticker/reel/ig_reel/post/ig_post/fallback/
template/appointment_booking dưới dạng loại và URL an toàn khi có. Không tải tệp,
không mở URL tùy ý, không lấy profile hoặc lưu tọa độ/booking/form answers. UI hiện
liên kết Meta CDN HTTPS để staff chủ động mở; không inline media hoặc HTML từ khách.
Loại phức tạp không có URL an toàn vẫn hiện nhãn loại. URL provider có thể hết hạn.

Chỉ message/echo tạo message/conversation. Receipt/edit/reaction/feedback/postback/
referral tới trước message được giữ Pending dữ liệu tối thiểu để replay. Applied/
Ignored xóa event_data. user_ref không bị coi là PSID. Standby inbound/postback
không kích hoạt hành động. Hạ tầng lỗi trả 503 để retry, không trả 200 rồi mất event.

HSK Messenger Event chỉ System Manager đọc; staff đọc message theo conversation
được phân công. Không thay role/pipeline/Assignment Rule của nhóm. Manager cấp link
Contact/Lead/Deal đã xác minh; không suy luận khách từ PSID. Cấu trúc và indexes riêng
App được đồng bộ bằng JSON DocType + after_migrate; không tạo lại DocType A4.8.

## Kiểm thử

| Suite/kiểm tra | Kết quả |
|---|---|
| Messenger events ORM, rollback từng ca | 44/44 Passed |
| Social Inbox/Zalo/permission regressions | 32/32 Passed |
| Settings/mã hóa/quyền/rotation | 11/11 Passed |
| Meta capability checker, mocked read-only | 7/7 Passed |
| Signed HTTP với cấu hình hiện tại, không thay provider | 13/13 Passed |
| HTTP legacy Meta/Zalo, trước khi cấu hình provider thật | 20/20 Passed; không chạy lại khi live configured |
| Gateway offline, kể cả 6 params/duplicate/cmd/route isolation | 9/9 Passed |
| Messenger events UI trên App đã build | 7/7 Passed |
| Settings UI/quyền/reveal-no-store | 9/9 Passed |
| Messenger/Zalo Demo UI + CRM launcher | 12/12 Passed |
| HTTPS public/signature/blocked paths | 6/6 Passed, gồm 6-param query |
| HTTP/2 TLS browser + HTTP/1.1 | Passed, 200/raw challenge |
| Meta Verify and Save thật | Passed sau sửa gateway |
| migrate/update hooks/build | Passed trên App đã cài; index tạo idempotent |
| Dataset/transaction reconciliation | Passed: 1.200 orders, 3.663 items, 1.200 payments; 1.691.883.950 VND, khớp frozen dataset |
| Strict preservation chỉ bỏ User.last_active | Failed: Administrator.last_login đổi lúc 14:38:29 do đăng nhập thành công được Activity Log ghi nhận |

Không bỏ qua last_login và không sửa DB để ép Passed. Sau dọn fixture, không thêm/
xóa record trong 37 bảng đối chiếu; mọi trường giao dịch cũ, pipeline/role/Assignment
Rule, Contact/Lead/Deal và hội thoại/tin nhắn hiện hữu được giữ nguyên. Chỉ các cột
Social mới được khởi tạo rỗng/0 theo migration. Site config nguyên vẹn. Social còn
đúng 1 conversation + 1 message gốc, Event fixture đã dọn hết. User.last_active là
ngoại lệ duy nhất của phép so sánh; last_login vẫn được báo khác biệt đúng thực tế.

Các lỗi test ban đầu đã sửa ở code/harness: CA store của Python MSYS (dùng Python
Windows, không tắt TLS), kỳ vọng HTTP 403 cũ cho provider chưa cấu hình (nay 503),
selector select trong browser, nhầm Windows/Docker loopback và giữ for_update khi
gọi HTTP. Lần HTTP timeout để lại 6 technical fixture; đã xác minh lại bằng hash
payload chính xác + marker/thời điểm và dọn riêng chúng, không đụng dữ liệu thật.
Cleanup HTTP hiện được serialize với ingestion và giải phóng read lock trước call.

Not Tested end-to-end:

- Người thật gửi message/tệp tới Page, echo Business Suite, delivery/read/edit/
  reaction/response_feedback thật từ Meta sau khi fields/Page permission hoàn tất.
- Gửi live text, gửi nút/template xác nhận; backend hiện chỉ chuẩn bị payload và
  ghi nhận intent, không thay trạng thái giao dịch.
- Lead Ads/in-thread Lead Form, Leads Access Manager, template CSAT/NPS feedback.
- App Review/production mode, cửa sổ gửi, retry dài hạn/token expiry/OAuth refresh.
- Fresh install ở site mới; không tạo site/cài lại App để test.
- Full write-based A4.8 regression không chạy lại ở lượt này; 37-table fingerprint
  và full dataset reconciliation được dùng để kiểm tra bảo toàn. Không tuyên bố
  read-only audit thay thế tất cả luồng nghiệp vụ A4.8.
- Expire Pending sau 30 ngày với thời gian thực, restart máy và URL Quick Tunnel.

## Backup, bảo mật và bàn giao

Backup đầy đủ trước migration: prefix 20261128_141302-crm_localhost. Đã đọc kiểm tra
gzip CRC, toàn bộ payload tar và config backup đầy đủ; không restore database.
Backup, fingerprint chi tiết, config encrypted và tunnel state/log ở private hoặc
LOCALAPPDATA ngoài repository. Không chứa trong SOURCE_FILES.txt.

Đã dò exact-match cả Verify Token cũ/mới, App Secret, Page Access Token trong source
manifest và 20 log Frappe: 0 match. Các literal trong test là synthetic. Không đưa
.env/site_config/db backup/private settings/log/token/session vào gói source.

Log chẩn đoán chi tiết backend đã tắt sau Meta xác minh; gateway giữ access metadata
tối thiểu, không query/credential/body/IP. Bằng chứng kỹ thuật đã lọc nằm trong các
test_*.json cùng thư mục docs, không có payload thật hoặc token. Không đổi sang
provider tunnel khác khi chưa có xác nhận của người dùng.

Thành viên đã cài App: đồng bộ source → bench migrate → bench build --app
hasaki_social_inbox → clear-cache/reload worker theo cơ chế Bench hiện có. Không
new-app/install-app lại. Chưa cài App xem README; fresh-install E2E chưa thực hiện.

Kịch bản kiểm tra: System Manager cấu hình/quyền/tunnel; Sales Manager phân công,
liên kết Contact đúng và kiểm tra intent đặt hàng; staff xử lý hội thoại được phân
công, xem edit/reaction/feedback/receipt; tester đối chiếu Demo Facebook/Zalo tách
biệt, retry và replay không trùng. Không tự tạo lead hay đơn để trình diễn receipt.

Mở trực tiếp: /hasaki-messenger, /hasaki-zalo, /hasaki-messenger-settings,
/app/hsk-social-conversation, /app/hsk-message-log, /app/hsk-messenger-event.
Các URL Desk/Settings này chỉ ở http://crm.localhost:8000, không qua tunnel public.

## Tài liệu chính thức đã đối chiếu

- [Page webhook reference v27.0](https://developers.facebook.com/docs/graph-api/webhooks/reference/page/)
- [Messages](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/messages/)
- [Deliveries](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/message-deliveries.md)
- [Echoes](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/message-echoes.md)
- [Edits](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/message-edits.md)
- [Reads](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/message-reads)
- [Reactions](https://developers.facebook.com/docs/messenger-platform/reference/webhook-events/message-reactions)
- [Postbacks](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/messaging_postbacks.md)
- [Referrals](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/messaging_referrals)
- [Response feedback](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/response_feedback.md)
- [Token debug](https://developers.facebook.com/docs/graph-api/reference/debug_token/)
- [Subscriptions](https://developers.facebook.com/docs/graph-api/webhooks/subscriptions-edge)
- [Lead retrieval](https://developers.facebook.com/docs/marketing-api/guides/lead-ads/retrieving/v2.8/)
