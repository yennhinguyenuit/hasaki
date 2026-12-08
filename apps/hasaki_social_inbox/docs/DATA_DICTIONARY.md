> **Cập nhật 28/11/2026:** Zalo đã được gỡ theo yêu cầu chủ site. App hiện chỉ dùng Messenger. [Báo cáo gỡ Zalo](ZALO_REMOVAL_REPORT.md). Các kết quả Zalo bên dưới là lịch sử trước khi gỡ.

# Social Inbox Data Dictionary

Owner App duy nhất: hasaki_social_inbox, module Hasaki Social Inbox.
Hai DocType standalone, không child table. Không đổi schema A4.8 hoặc master nhóm.

| HSK Social Conversation | Type / options |
|---|---|
| customer | Link Contact, tùy chọn |
| lead | Link CRM Lead, tùy chọn |
| deal | Link CRM Deal, tùy chọn |
| consultation_request | Custom Field Link HSK Consultation Request, chỉ nếu DocType đích tồn tại |
| platform | Select Facebook / Zalo / Demo, bắt buộc |
| demo_channel | Select Facebook / Zalo; bắt buộc bằng validation khi Demo, rỗng khi live |
| provider_account_id | Data, bắt buộc; Demo chỉ demo-facebook hoặc demo-zalo |
| external_user_id | Data, bắt buộc; PSID/Zalo user ID; không suy ra Contact |
| external_conversation_id | Data, bắt buộc; text inbox 1:1 dùng external user ID |
| conversation_key | Data unique, hidden; digest và primary key |
| assigned_to | Link User; enabled và Role phù hợp |
| status | Select New / Open / Pending / Resolved / Closed |
| last_message_at | Datetime, chỉ tiến lên theo tin nhận; cập nhật khi gửi |

| HSK Message Log | Type / options |
|---|---|
| conversation | Link HSK Social Conversation, bắt buộc |
| external_message_id | Data, bắt buộc; ID provider inbound hoặc request ID outbound |
| message_key | Data unique, hidden; digest và primary key |
| provider_message_id | Data; ID provider trả về khi gửi thành công |
| direction | Select Inbound / Outbound |
| sender | Data; external user inbound hoặc user gửi outbound |
| message_content | Long Text, bắt buộc, tối đa 2.000 ký tự |
| sent_at | Datetime, giờ site, bắt buộc |
| delivery_status | Select Pending / Received / Sent / Failed |
| error_code | Data; mã tổng quát, không có token/payload |

Danh tính provider của hội thoại và nội dung/định danh/direction/sender/time của tin
đã lưu là bất biến. Chỉ service nội bộ được ghi; quyền đọc theo assignee của conversation.
Không export nội dung hội thoại thật hoặc provider IDs thật trong fixtures/reports.
Không có event bus mới. Link CRM cho phép đi tới hồ sơ CRM đã tồn tại;
HSK Order tiếp tục liên kết Contact/Deal qua cơ chế A4.8, không đổi schema đơn hàng.


## Messenger event fields — 2026-11-28

HSK Message Log bổ sung Long Text: attachments_json, edited_content, reactions_json,
feedback_json; Int edit_version; Data edited_at_ms/provider_sent_ms/delivered_at_ms/
read_at_ms/message_origin. Milliseconds lưu chuỗi để không tràn Int32. Nội dung gốc,
sender, direction, sent_at và identity vẫn bất biến. Delivery Status thêm Delivered/Read.

HSK Social Conversation: delivered_watermark/read_watermark (Data), last_referral_json/
last_postback_json (Long Text), referral_at_ms/postback_at_ms (Data). Không sửa field
hoặc pipeline của document CRM liên kết.

HSK Messenger Event (document độc lập, System Manager read-only): event_key unique
làm tên SHA-256; event_type, provider_account_id, external_user_id, occurred_ms,
processing_status (Pending/Applied/Ignored/Deferred/Expired), event_data (Long Text).
Chỉ giữ dữ liệu tối thiểu đã lọc khi cần replay; Applied/Ignored xóa event_data. Leadgen
Deferred giữ remote lead/form IDs, không field_data; không tạo Lead. Feedback tự do,
payload lạ, referral URL/ref text, tên profile và thông tin cá nhân không được lưu.

Index bổ sung: Message(conversation,provider_message_id),
Event(provider_account_id,external_user_id,processing_status). Tạo idempotent trong
after_install/after_migrate. Schema chỉ thuộc hasaki_social_inbox.


## Commerce (28/11/2026)

Không bổ sung schema. HSK Order/Item/Payment và CRM master giữ nguyên controller,
field, quyền và pipeline. Đơn Messenger dùng source_channel Manual, source_store
Messenger và integration_key social:messenger:{conversation_digest}:{request_digest}.
Liên kết Contact/Lead/Deal tái sử dụng field hiện có. Payment chỉ có khi nghiệp vụ
thanh toán riêng ghi nhận, không được suy ra từ PDF, Send API hay postback.

HSK Message Log dùng message_origin CRM PDF cho phiếu gửi; attachments_json lưu
type=file, order ID, filename nội bộ, không có URL public. Download qua API có quyền.
Preview/giỏ không có DocType mới, không lưu hồ sơ da/PII hoặc master giả lập mới.


## CRM02 không bổ sung DocType/schema

Tái sử dụng CRM Lead/Deal, CRM Products, CRM Contacts, Comment và CRM Task.
Báo giá lưu vào Deal.products theo giá server, total/net_total và trạng thái
Proposal/Quotation. Mỗi revision là Comment có subject HSK Quote + conversation
digest, JSON đã escape và chữ ký; không lưu giá vốn trong snapshot. Các revision
trước không bị ghi đè. CRM Task dùng tên số native; Comment marker chứa khóa
request chống trùng, không đổi schema tên task.

HSK Message Log có origin CRM Quote và tham chiếu quote trong attachments_json,
CRM PDF và tham chiếu order. Tham chiếu này chỉ tải qua API có session/quyền; không
phải URL public. Text báo giá được gửi qua provider, PDF báo giá tải trong CRM.

HSK Payment Pending được tạo riêng bằng quyền/controller A4.8, khóa
social-pending:{order.integration_key}; amount bằng tổng đơn, không paid_at.
Contact TEST dùng tên giả rõ ràng, source_store/Payment method và PDF đánh dấu TEST.
Không có giao nhận/thu tiền thật. Sổ bộ TEST ở private/crm02_controlled_test_20261128.json,
không đưa file private hoặc backup vào Git. Hàm controlled_test.plan chỉ đọc.

## Candidate CRM02 30/11/2026

`HSK Skin Profile` thuộc Custom App này, một hồ sơ duy nhất cho mỗi CRM Lead. Giữ Link tới Contact,
CRM Deal và HSK Social Conversation; có consent, consent_at, consultant, skin_type, skin_condition,
needs, budget, notes, allergies và updated_at. Ngân sách phải hữu hạn, không âm. Chỉ consultant có quyền
hồ sơ hiện hành hoặc manager được đọc/ghi; role Kho, Thu ngân và Marketing không được đọc hồ sơ da.
API consent=false không lưu các nội dung gửi kèm. Native convert giữ liên kết và không tạo lại Contact.

Case, Task, Delivery, Handoff, Outcome và Reconciliation lưu trong Comment theo parent đã xác minh,
khóa xác định và chữ ký HMAC site riêng. API Comment native không được sửa/xóa các record này.
Không có DocType Order/Payment mới. Delivery receipt và đối soát HSK Payment là hai bằng chứng riêng;
ảnh chuyển khoản, QR TEST hoặc trạng thái Ready to Close không phải bằng chứng đã thu tiền.
Task aftercare giữ Link qua signed metadata tới Lead/Contact/Deal/Order, due/assignee/outcome;
bàn giao khiếu nại chỉ ghi metadata cho Nghi khi module đích chưa cài.

Xem [mapping hiện hành](../../../docs/CRM02_BPMN_MAPPING.md) và
[báo cáo phạm vi kiểm thử](../../../docs/CRM02_ACCEPTANCE_REPORT.md).

## Messenger sales flow opt-in (không thêm schema)

- Profile hội thoại: tên/avatar Facebook; MessengerIdentity gắn Lead: platform, Page, PSID, display name/avatar, auto_name và crm_name_edited. MessengerIdentityIndex tra cứu kênh+Page+PSID; không ghép tên/phone. Các nội dung này chỉ ở database có phân quyền, không là fixtures.
- CustomerDetails: tên người mua, liên hệ, người nhận/điện thoại nhận, địa chỉ và version; Address native có Dynamic Link đúng Contact. Shipping snapshot giữ recipient riêng với buyer.
- CheckoutOrder/CheckoutCycle: liên kết bản ghi native, phương thức, cờ TEST và fingerprint idempotency; không thay enum A4.8. WarehouseRelease: native Task/ToDo thuộc Order đủ điều kiện.
- PaymentEvent/PaymentTransaction: event/transaction/ref/amount/source/digest/trạng thái audit; source do adapter server xác thực, không lấy từ payload HTTP. Simulator không xác nhận đơn thật.
- FlowNotice: từng event/channel sau commit, attempt/status và reference Message/Email Queue; không lưu token/secret/payload dư thừa.

Các record ứng dụng trên dùng Comment có chữ ký và key xác định, validation bảo vệ sẵn có. Không được sửa JSON hoặc HMAC qua Desk để đổi trạng thái nghiệp vụ. Facebook display name, họ tên Contact/Lead/Deal và tên người nhận không dùng chung một trường.
