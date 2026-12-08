> **Cập nhật 28/11/2026:** Zalo đã được gỡ theo yêu cầu chủ site. App hiện chỉ dùng Messenger. [Báo cáo gỡ Zalo](ZALO_REMOVAL_REPORT.md). Các kết quả Zalo bên dưới là lịch sử trước khi gỡ.

# Social Inbox API contract

Prefix `/api/method/hasaki_social_inbox.api.messenger` cho Facebook;
`/api/method/hasaki_social_inbox.api.zalo` cho Zalo. Không có tham số platform
cho phép client đổi kênh. Response thành công nằm trong `message` theo Frappe.
Session cookie cần CSRF cho POST; tích hợp có thể dùng API token của user được cấp quyền.

| Method | HTTP | Tham số |
|---|---|---|
| options | GET | Không có; trả booleans demo/live/can_assign/consultation, không trả secret |
| conversations | GET | mode=Demo hoặc Live, search theo external_user_id, status tùy chọn |
| history | GET | conversation; 500 tin gần nhất, thứ tự thời gian tăng dần |
| receive_demo | POST | external_user, message_content, event_id; chỉ mô phỏng |
| send | POST | conversation, message_content, request_id; bắt buộc idempotency ID |
| update | POST | conversation; status, assigned_to, customer, lead, deal, consultation_request tùy chọn |

Danh sách tối đa 100; tìm theo mã khách để thu hẹp. Lịch sử đầy đủ/khối lượng lớn
xem Desk HSK Message Log với filter conversation; quyền backend vẫn áp dụng.
Text không rỗng, tối đa 2.000 ký tự. ID ngoài tối đa 140 ký tự.
Giữ nguyên nội dung tin; Vue render text, không render HTML từ khách.

Nhân viên chỉ thấy hội thoại assigned_to chính mình và tin thuộc hội thoại đó.
Manager/System Manager/Administrator thấy toàn bộ và có quyền phân công.
User phân công phải enabled và có Role phù hợp. Chỉ liên kết Lead/Deal/Contact
đã có và user có quyền đọc; không đổi status hoặc field của document CRM đích.
Không tự suy diễn Contact từ PSID/Zalo user ID. Không tự tạo Contact.
API đọc/update/send đều kiểm tra kênh ở backend kể cả khi platform=Demo.
REST/Desk trực tiếp không được tạo/sửa/xóa document, kể cả sửa lịch sử tin.

Khóa conversation: SHA-256 JSON tuple (platform, account_id, external_conversation_id).
Khóa inbound message: SHA-256(platform, account_id, Inbound, external_message_id).
Khóa outbound: SHA-256(platform, account_id, Outbound, conversation, request_id).
Digest là primary key và có unique index. Replay cùng ID/cùng text trả document cũ;
khác text trả lỗi. Callback có distributed lock, transaction mới sau khi lấy lock,
commit trước khi nhả lock; unique index vẫn là lớp bảo vệ cuối cùng.

Gửi live: kiểm tra provider/account, enabled và allow_live_send. Ghi Pending và
commit trước gọi HTTP; cùng request_id không gọi mạng lại. Timeout/malformed reply
giữ Pending với error_code=delivery_unknown. Không tự retry khi chưa đối soát;
không đổi request_id để thử lại Pending vì có thể đã gửi ở provider.
Sent nghĩa API provider đã nhận/cho ID, chưa đồng nghĩa khách đã đọc hay đã nhận.
Messenger cập nhật Delivered/Read bằng receipt, giữ trạng thái tăng tiến. Failed có mã lỗi tổng quát; không log token,
raw body hoặc response provider trong logger của App.

## Webhook riêng

- `/api/method/hasaki_social_inbox.webhooks.messenger`: GET verify token/challenge,
  POST object=page; HMAC-SHA256 raw body với app_secret, header X-Hub-Signature-256.
  Kiểm tra Page/participant; phân loại theo bảng sự kiện v27.0 trong MESSENGER_EVENTS_REPORT.md.
  Nhận text/attachment và Page echo; receipt/edit/reaction/feedback cập nhật message đã có.
- `/api/method/hasaki_social_inbox.webhooks.zalo`: POST user_send_text;
  header X-ZEvent-Signature `mac=` + SHA256(app_id + raw body + timestamp + oa_secret).
  Kiểm tra app_id/recipient OA ID; bỏ event ngoài text.
- Signature xác thực trên raw bytes trước khi ghi dữ liệu; body tối đa 256 KiB.
  Timestamp epoch milliseconds đổi UTC sang giờ site rồi lưu datetime không tzinfo.
- Account nguồn chỉ lấy từ config đã cho phép; không tạo channel master hoặc Contact.
- Token OAuth refresh, gửi template/broadcast và phân trang provider chưa triển khai.
  Tệp được lưu metadata/URL Meta CDN cần thiết; không tải tự động hoặc render HTML.
  Admin handoff text, standby inbound/postback và sự kiện ngoài phạm vi được ghi dấu
  kỹ thuật tối thiểu, không biến thành message/Lead.

Config private (không commit site_config): `hasaki_social_demo_enabled` (mặc định 0),
`hasaki_messenger` dictionary: enabled, account_id, app_secret, verify_token,
graph_version, access_token, allow_live_send; `hasaki_zalo` dictionary: enabled,
account_id, app_id, oa_secret, access_token, allow_live_send. Provider mặc định tắt.
Chưa có secrets/API approvals thì chỉ bật demo flag. Khi cấu hình live, dùng
Graph version được Meta hỗ trợ tại thời điểm cấp quyền; không hardcode version cũ.
Live cần HTTPS webhook public, tài khoản Page/OA được cấp quyền và thử với người nhận
được cho phép trước khi vận hành; không tự gửi tin thật khi test.

Nguồn đối chiếu: [Meta webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/),
[Meta Page Messages](https://developers.facebook.com/docs/graph-api/reference/page/messages),
[Zalo signature specification](https://docs.zaloplatforms.com/docs/ZBS/quan-ly-template/template-webhook/su-kien-nguoi-dung-phan-hoi-template-phan-hoi-nhanh),
[Zalo developer hub](https://developers.zalo.me/).
Trang developer OA text/send không đọc được qua công cụ khảo sát tại lần này;
payload user_send_text và endpoint v3.0/oa/message/cs cần xác nhận lại với tài khoản
OA thật trước go-live. Kiểm thử fixture có chữ ký không thay thế xác nhận này.


## Bổ sung Messenger Settings và gateway — 2026-11-28

Cấu hình Messenger mới ưu tiên UI `/hasaki-messenger-settings`: encrypted private
site file, không đưa secret vào source/site_config khi sử dụng UI. Legacy dictionary
hasaki_messenger vẫn được hỗ trợ để tương thích và kiểm thử; nếu tồn tại thì được
ưu tiên, cần kiểm tra legacy config trước vận hành. Zalo giữ cơ chế cũ.
API Settings: hasaki_social_inbox.messenger_settings.get_settings (GET),
save_settings/reveal_verify_token/check_connection (POST), chỉ System Manager.
Token reveal và mọi Settings response đều no-store. Không có API lấy App Secret
hoặc Page Access Token plaintext. Xem MESSENGER_WEBHOOK_SETUP_REPORT.md.

GET webhook không đòi Page ID/App Secret; dùng verify token/flag enabled riêng.
Gateway public chỉ `/webhooks/messenger`, thay token query thành header nội bộ
X-Hasaki-Verify-Token để tránh access logging; Frappe vẫn hỗ trợ chuẩn hub.verify_token.
Không được trỏ tunnel vào toàn bộ CRM hoặc expose Settings route.


## Messenger event contract — 2026-11-28

Phần này cập nhật giới hạn Messenger live: provider mid tối đa 255 ký tự, inbound
text tối đa 20.000 ký tự, metadata attachment tối đa 50 mục/event, body tối đa
256 KiB. API soạn/gửi tay vẫn tối đa 2.000 ký tự, request ID tối đa 140. Zalo/Demo
giữ contract cũ. Message gốc không sửa; bản chỉnh sửa nằm ở edited_content với
edit_version. History trả thêm attachments_json/reactions_json/feedback_json,
delivery/read timing và edit metadata, chỉ trong hội thoại user được phép đọc.

Webhook Messenger trả text/plain EVENT_RECEIVED sau khi commit thành công. Signature
sai trả 403; envelope/JSON không hợp lệ trả 400; thiếu cấu hình hoặc lỗi hạ tầng
trả 503 để retry. Sự kiện đã xác thực nhưng chưa hỗ trợ trả 200 và chỉ lưu fingerprint,
loại và trạng thái Ignored/Deferred. Không lưu raw webhook hoặc câu trả lời Lead Form.

Receipt/edit/reaction/feedback đến trước message nằm Pending trong HSK Messenger
Event, tự replay khi message/echo đến. Delivered/Read chỉ áp dụng outbound; watermark
theo Page+PSID, edit theo num_edit, reaction/feedback theo timestamp với tombstone.
Echo có metadata HMAC do App gửi sẽ gắn với dòng Pending của send API thay vì tạo
tin thứ hai; echo Page/Business Suite không có metadata hợp lệ dùng provider mid.
Standby chỉ đồng bộ echo/receipt/edit/reaction/response_feedback, không xử lý chủ động
inbound/postback khi App chưa sở hữu thread.

`hasaki_social_inbox.messenger_events.order_confirmation_payload` (POST), chỉ manager,
tham số conversation/order; yêu cầu live Facebook và Contact đã xác minh khớp Order.
Trả payload có HMAC, Page/PSID, hạn 1 giờ. Webhook chỉ ghi nhận intent xác nhận để
nhân viên kiểm tra; không đổi Order/Payment/Lead/Deal. Chưa gửi nút/template qua API.
Postback chỉ có sender.user_ref được giữ Deferred dưới dạng hash, không coi là PSID.

`messenger_settings.check_capabilities` (POST), chỉ System Manager: đọc danh tính,
debug token, scoped permissions, App/Page subscriptions và version từng field.
Kết quả không chứa token, secret, User ID hoặc raw provider response. Không tự đăng ký
subscription. `rotate_verify_token` (POST) chỉ khi quản trị viên chủ động yêu cầu;
không trả token, không đổi App Secret/Page Access Token. Reveal vẫn dùng POST no-store.

Trong chẩn đoán được phép, private flag verify_diagnostics_enabled bật log có trace ID,
token_match boolean, số lượng tham số, status, body length/hash và timing. Không lưu
query/token/credential/IP. Tắt flag sau khi xác minh xong. Gateway log ngoài Git dưới
LOCALAPPDATA/HasakiSocialInbox, chỉ metadata tương ứng, xoay tối đa 1 MiB mỗi file.

Pending/Deferred chưa đối soát: quản trị viên định kỳ chạy
`bench --site SITE execute hasaki_social_inbox.messenger_events.expire_pending`
để bỏ nội dung pending quá 30 ngày, giữ fingerprint kỹ thuật. Không tự bật scheduler.
Việc dùng quyền leads_retrieval không tự bật chức năng nhập Lead Ads.


Meta gửi thêm query fields ngoài ba trường xác minh. Gateway chấp nhận tối đa 32
trường, giữ mỗi hub.mode/hub.verify_token/hub.challenge đúng một lần, chặn cmd,
và chỉ chuyển tiếp mode/challenge cùng token header tới origin route cố định.
Không chuyển tiếp tham số bổ sung. Để điều tra tạm thời, Start-MessengerTunnel.ps1
-Expose -Diagnostics bật query-count diagnostics ngoài Git; bỏ -Diagnostics để tắt.
Không thay Verify Token khi không có bằng chứng sai token.


## Messenger commerce API — 28/11/2026

Prefix /api/method/hasaki_social_inbox.commerce. Mọi method cần session/API user
có Social Inbox và quyền đọc hội thoại của kênh Facebook; session POST cần CSRF.
Không whitelist Guest. Không sử dụng các API này từ WordPress/public gateway.

| Method | HTTP | Dữ liệu chính |
|---|---|---|
| products | GET | conversation, search; tối đa 30 Product còn hoạt động, không trả giá vốn |
| preview_order | POST | conversation, items [{product,qty}], shipping_total, identity_confirmed=1 |
| create_order | POST | các mục preview + preview_token + request_id ổn định 16–64 ký tự |
| orders | GET | conversation; chỉ đơn có integration_key thuộc hội thoại và Contact hiện tại |
| download_confirmation | POST | conversation, order; application/pdf có xác thực, no-store |
| send_confirmation | POST | conversation, order, request_id; nhân viên chủ động gửi PDF |

preview_order trả preview giá server và preview_token HMAC hiệu lực 600 giây,
không tạo bản ghi giao dịch. Không nhận giá/giảm giá/tổng tiền tùy ý từ client.
Giỏ tối đa 30 dòng không trùng Product, qty nguyên 1–1000, tiền hữu hạn không âm.
create_order chỉ cho Live sau khi xác minh Contact; chạy trong inbound transaction
và lock, insert HSK Order bằng quyền/controller gốc. Không tạo Payment. Retry cùng
request trả duplicate=true, không update đơn cũ. Chặn giỏ khác dùng lại request ID.

Khóa order: social:messenger:{conversation_digest}:{sha256_request_32}. HSK Order
giữ schema A4.8: source_channel Manual, source_store Messenger, external_order_id
request_id. customer/lead/deal lấy từ conversation trên server, không từ cart.
Không thay source_channel thành Facebook vì Select dùng chung không có giá trị đó.

PDF được sinh trong bộ nhớ, upload multipart qua Graph v27.0 rồi gửi attachment_id.
Không trả token/secret hoặc URL private cho Meta. Quyền read/print và liên kết
order–conversation–Contact được kiểm tra lại. Send API chỉ dùng RESPONSE với
inbound gần nhất trong 24h. Outbound Pending được commit trước network; cùng
request ID không upload/gửi lại khi kết quả chưa rõ. Lỗi HTTP provider dùng category
tổng quát; lỗi PDF bất ngờ được bắt để tránh exception snapshot có credential.

Socket event hasaki_social_changed chỉ gửi {channel} sau commit tới user manager/
assignee, không broadcast Guest, không nội dung/PSID. UI đọc lại API có phân quyền.
Khi socket lỗi, UI polling 2 giây ở tab đang hiển thị; không ghi dữ liệu chỉ để refresh.


## CRM02 mở rộng (28/11/2026)

Commerce nhận `channel=Facebook|Zalo` (mặc định Facebook), áp dụng đúng quyền
hội thoại. Đơn Zalo dùng source_store Zalo OA, khóa social:zalo:..., không đổi Select
source_channel chung. Contact TEST - DEMO tạo chứng từ có nhãn TEST và source_store
đánh dấu. `create_pending_payment` POST nhận conversation, order, identity_confirmed;
khóa parent/current read và payment_integration_key chống trùng. Đây là thao tác riêng,
không gọi thu tiền, không đặt Paid/paid_at. send_confirmation hiện chỉ Facebook.

Prefix workflow: `/api/method/hasaki_social_inbox.workflow.`. Mọi method cần staff
được đọc hội thoại và quyền native của hồ sơ. POST session bắt buộc CSRF.

| Method | HTTP | Công dụng |
|---|---|---|
| summary | GET | Pipeline, version, task, quote, tình trạng Available/email |
| create_lead | POST | first_name, last_name/email/mobile_no tùy chọn; manual_owner chỉ manager; mặc định Available trong rule |
| convert_lead | POST | identity_confirmed=1; native convert, existing Contact, Return Existing |
| set_stage | POST | kind, status, modified, version; lost_reason/lost_notes theo controller |
| add_note | POST | note, request_id; Comment đã escape, chống trùng |
| preview_quote / save_quote | POST | items, identity_confirmed; save thêm preview_token/request_id |
| download_quote | POST | quote ID, private PDF read/print |
| send_quote | POST | quote, request_id, identity_confirmed; gửi text và lưu tham chiếu bản PDF |
| schedule_task / complete_task | POST | purpose followup/aftercare, due_date, request_id; complete nhận task, Done/Canceled |
| track_order | POST | order, status, modified; chỉ Order thuộc hội thoại |
| acknowledgement_preview / send_acknowledgement | POST | Preview không gửi; send cần email thật đã xác minh, SMTP và mute_emails=0 |

Demo chỉ đọc/xem trước; không ghi CRM business records hoặc gửi provider. Không tự
convert từ webhook, không gộp Lead chỉ vì trùng phone/email, không tạo Organization
hoặc Contact qua chuyển đổi. Không sửa Rule/Availability/Role/Pipeline.

Native CRM cập nhật modified nền sau Comment. Version HMAC ràng buộc mọi cột và
child row, trừ timestamp modified của parent, cho phép tiếp tục khi chỉ timestamp đổi.
Nếu nội dung/quyền/liên kết thay đổi vẫn từ chối; token giả bị chặn. Đây là cơ chế
concurrency riêng; audit dữ liệu vẫn chỉ loại User.last_active.
