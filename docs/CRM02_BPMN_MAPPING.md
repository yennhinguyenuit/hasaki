<!-- REFACTOR_CURRENT_MAPPING -->

> Quy trình Messenger hiện hành: [COD và năm bộ phận](COD_FIVE_ROLES_GUIDE.md). Sale phụ trách chat/đối soát đơn được giao; Kho giao và thu đủ COD trong một lần lưu. Thu ngân không còn hoạt động.
## Mapping bản năm bộ phận (candidate độc lập, 02/12/2026)

| Task/Gateway | Nhân viên thực hiện | Hệ thống tự thực hiện |
|---|---|---|
| Tiếp nhận tư vấn | Marketing bấm Tiếp nhận và phân công CSKH khi cần | Webhook hợp lệ lưu một Message/Conversation, nhận diện tư vấn tạo một Lead; giữ mọi inbound chưa có CRM link |
| Xác nhận trước phân công | Marketing theo dõi/retry rõ lỗi gửi | Xác nhận thành công rồi native Assignment Rule chọn CSKH Available; hết người giữ hàng chờ |
| Liên hệ/chờ phản hồi | CSKH gửi tư vấn, ghi kết quả liên hệ | Timer, đóng việc chờ khi inbound, một follow-up theo cấu hình, Nurture khi hết lượt |
| Đánh giá nhu cầu | CSKH xác nhận danh tính và nhu cầu; consent hồ sơ da riêng | Tìm Contact theo định danh đã có, native Lead→Deal, liên kết profile và bàn giao Sales |
| Báo giá/thương lượng | Sales chọn CRM Product, lập/sửa báo giá; Lost phải có lý do | Snapshot giá server, đồng bộ Deal, giữ revision và PDF |
| Khách đồng ý mua | Sales bấm Xác nhận chốt đơn | Ready to Close, một Order/Items và Pending Payment, giao việc Kho/Quản lý; receipt chống trùng |
| Giao nhận | Kho xác nhận, đang giao, kết quả giao nhận | Lưu audit và đồng bộ trạng thái trong giới hạn đơn được giao |
| Đối soát | Quản lý xác nhận số tiền/mã giao dịch/thời điểm đã kiểm tra | Tính paid/outstanding, hỗ trợ thu từng phần; ảnh/QR không tự tạo Paid |
| Đủ tiền VÀ giao thành công? | Không có nút bỏ qua điều kiện | Cả hai thứ tự sự kiện đều dẫn đến Completed/Won và một Task hậu mãi |
| Chăm sóc sau mua | CSKH liên hệ và ghi kết quả | Phân công lại CSKH, đóng Task đúng scope; khiếu nại là handoff sang Nghi |

Bản gốc BPMN và mapping baseline bên dưới được giữ để đối chiếu. Không có tích hợp tổng đài,
ngân hàng, hãng giao nhận hoặc SMTP thật được suy diễn từ kết quả DEMO.

---

<!-- CRM02 REFACTOR 20261201 -->
# CRM02 refactor — candidate đang kiểm thử

Bản năm bộ phận chưa triển khai lên `crm.localhost`. Xem [quyền](CRM02_ROLE_PERMISSION_MATRIX.md),
[automation](CRM02_AUTOMATION_FLOW.md), [UI](CRM02_UI_STANDARDIZATION.md) và [thực hành](CRM02_DEMO_GUIDE.md).

Các kết quả bên dưới là **baseline production trước refactor**, được giữ nguyên để đối chiếu.
Chúng không chứng minh bản refactor mới đã nghiệm thu toàn bộ.

---

# CRM02 — mapping bản triển khai

Candidate Docker độc lập đã được chủ site nghiệm thu; triển khai lên `crm.localhost` ngày 01/12/2026,
nhánh `nhi`, baseline `14f2816`. Sáu kịch bản đã chạy trên runtime thật; chưa stage/commit/push. Kết quả theo từng lớp kiểm thử nằm ở
[báo cáo nghiệm thu](CRM02_ACCEPTANCE_REPORT.md). Bản [mapping trước sửa](crm02-audit/CRM02_BASELINE_MAPPING.md)
và JSON audit gốc được giữ để đối chiếu các Failed trước đây.

BPMN gốc: [Hasaki-CRM02-Lien-phong-ban-Rut-gon.bpmn](crm02-audit/Hasaki-CRM02-Lien-phong-ban-Rut-gon.bpmn),
SHA-256 `1921e954828559434168d6685849a655c871199446a97ae16003caf5c1660321`.
Giữ 16 Task, 5 Gateway, 9 Event, 31 Sequence Flow, 10 Message Flow; `isExecutable=false`.
Mã thực thi thuộc Custom App, không sửa core hoặc biến file BPMN thành workflow engine.

## Task

| ID | Thực hiện trong candidate | Dữ liệu / quyền |
|---|---|---|
| Intake | `workflow._create_lead`, WordPress A4.8 giữ nguyên; không tạo Lead cho mọi inbound. | Lead New; Conversation không bắt buộc có CRM link. WordPress CRM02 là opt-in. |
| Ack | `crm02.acknowledge_conversation`, `queue_email_ack`, `record_activity`. | Messenger thực Sent/Delivered/Read hoặc Email Queue Sent mới được nhận là xác nhận. Phone là nhân viên xác nhận đã thực hiện, không phải tích hợp tổng đài. |
| Assign | `crm02_assignment.CRM02AssignmentRule`, `try_assign`. | Native Assignment Rule/ToDo là writer Lead Owner. Available + có quyền tư vấn; chưa ack/không Available thì queue. Không tái phân công Lead đã Converted/kết thúc. |
| Contact | `crm02.message_changed`, `record_activity`, `call_changed`, `email_queue_changed`. | Chỉ contact thực thành công mở chu kỳ chờ; bỏ Failed/Pending/Page echo/ack/replay. |
| Followup | `crm02.tick`, `open_task`. | Một CRM Task/Lead/cycle, không phụ thuộc request ID; Task chưa làm không tăng counter. |
| CloseNoReply | `tick`, `close_followup`, `lead_changed`. | Sau một lần liên hệ lại thực sự và tiếp tục im lặng: Lead Nurture; không Lost/xóa Lead. Chọn Nurture thủ công cũng dừng timer. |
| Needs | `reply_received`, `save_skin_profile`; modal CRM02 trong Messenger. | Reply hợp lệ → Contacted + đóng đúng task. Consent=false không lưu nội dung da. |
| EndLeadTask | Native stage/lost reason + `lead_changed`. | Nurture/Unqualified/Junk giữ lịch sử, hủy follow-up của chính chu kỳ. Muốn mở lại Nurture phải đổi stage có chủ ý. |
| Convert | Native `convert_to_deal`, `converted_links`, `sync_profile_links`. | Giữ Contact đã xác minh; Lead Converted; Deal.lead; Skin Profile giữ Contact/Deal, kể cả Contact được tạo sau hồ sơ da. |
| Advice | Catalog/Product Card hiện có, native CRM Task hỗ trợ. | Tái dùng CRM Product; không bịa thành phần/hướng dẫn còn thiếu. |
| Quote | Quotation snapshot/revision/PDF hiện có. | Sales xử lý Deal, lưu phản hồi/revision; không ghi đè báo giá cũ. |
| Lost | Native Deal validation. | Lost bắt buộc lý do, Other cần ghi chú; im lặng không tự Lost. |
| Ready | Native Deal Ready to Close. | Đồng ý đặt hàng không tự xác nhận thu tiền. |
| Fulfill | Checkout hiện có + `crm02.handoff`. | Order/Payment Pending, Sales → Kho qua ToDo; Deal Cho giao hang. Thu ngân có việc riêng, không chiếm hội thoại của Kho. |
| UpdateDelivery | `record_delivery`, `payment_validate`, `order_validate`, `finalize`. | Kho ghi kết quả giao nhận; thu ngân/manager đối soát Paid. Order Completed chỉ khi Delivered + tổng Paid thực bằng grand_total. |
| Aftercare | `ensure_aftercare`, `remind_aftercare`, `complete_task`. | Một Task/Order, link Lead/Contact/Deal/Order, CSKH + due, kết quả bắt buộc; gửi qua composer/email hiện có. Khiếu nại ghi handoff Nghi; module đích chưa có tại site thử. |

## Gateway

| ID | Điều kiện server |
|---|---|
| WaitReply | Case có actual-contact timestamp/cycle, Message hook và timer cùng khóa Lead/account. Replay không mở lại chu kỳ. |
| Retry | followups < 1; tăng lên 1 tại liên hệ lại thành công, không tăng khi tạo/nhắc Task. |
| Qualified | Nhân viên đánh giá nhu cầu; native convert với Contact đã xác minh, hoặc Nurture/Unqualified. Consent hồ sơ da không phải điều kiện bắt buộc để tư vấn. |
| Decision | Đồng ý → Ready to Close; sửa → revision mới; từ chối rõ → Lost + reason. |
| DeliveryOK | Delivered riêng + sum(HSK Payment Paid) == grand_total > 0, Order không Cancelled. Deal Won yêu cầu mọi Social Order còn hiệu lực của Deal đã Completed và đủ hai bằng chứng. |

## Event

| ID | Xử lý |
|---|---|
| Start | WordPress hiện hữu hoặc Messenger được Meta cho phép; DEMO dùng cùng business service. |
| Reply | Inbound sau actual contact thắng timer đã trễ xử lý; Converted/Unqualified/Junk/Nurture đã đóng chu kỳ không bị đổi tùy tiện. |
| Timeout | Cron mỗi phút, due timestamp theo site config; clock injection chỉ dùng unit test, không backdate DB. |
| Due | Notification native khi đến due, có marker chống nhắc trùng. |
| EndNoReply | Kết thúc lịch, giữ Lead Nurture. |
| EndLead | Giữ kết quả Nurture/Unqualified và history. |
| EndLost | Giữ Deal Lost, reason và quote revision. |
| EndDeliveryException | Giữ trạng thái thực Shipping/Pending, delivery Failed và thông báo xử lý; không tự Cancelled/refund. |
| EndReady | Completed + Paid + Won, Task aftercare có outcome Done; lưu bàn giao khiếu nại nếu có. |

## Sequence Flow

| Flow | Cơ chế / bằng chứng cần đọc |
|---|---|
| F01, F02, F03, F04 | Explicit intake, ack receipt, native Available assignment hoặc queue; ORM + HTTP đa tài khoản. WordPress frontend/SMTP thật tách riêng Not Tested. |
| F05, F06, F07, F14 | Actual outbound → wait → reply hoặc timeout; Message hook giữ Contacted và đóng own task. |
| F08, F09, F10, F11 | Retry budget → một Task/cycle → due notification → actual retry. |
| F12, F13 | Hết lượt → đóng lịch → Nurture, không Lost. |
| F15, F16, F17, F18, F19 | Needs/consent → native convert hoặc kết quả Lead; bảo toàn hồ sơ da/Contact. |
| F20, F21, F22, F23, F24, F25 | Product → quote/revision → Ready hoặc Lost + reason. PDF/transport có lớp kiểm thử riêng. |
| F26, F27 | Order + Payment Pending → ToDo Kho → Processing/Shipping + status history. |
| F28, F29, F30 | Native/API guards hai bằng chứng; partial/overpay/cancelled/failed delivery giữ ngoại lệ, không giả Completed/Won. |
| F31 | Auto aftercare → nội dung liên hệ/phản hồi → outcome bắt buộc → Done. |

## Message Flow

| Flow | Triển khai / giới hạn |
|---|---|
| M1 | Inbound độc lập Contact/Lead/Deal; Message ID + Conversation key chống trùng. Meta Development/Standard chỉ cấp dữ liệu theo quyền. |
| M2 | Acknowledgement Messenger hoặc Email Queue Sent; không gọi enqueue là gửi thành công. |
| M3, M4 | Gửi/nhận qua Message Log; actual contact/cycle/reply guards dùng chung DEMO và LIVE DIRECT. |
| M5 | Product Card và catalog hiện có; thiếu dữ liệu sản phẩm phải xác minh. |
| M6, M7 | PDF báo giá/revision + phản hồi trong history, không suy đoán khách đã chấp nhận. |
| M8 | Phiếu đơn, trạng thái giao nhận và PDF; carrier thật ngoài phạm vi TEST. |
| M9, M10 | CSKH gửi nội dung hậu mãi, lưu phản hồi/outcome; handoff Nghi có link chứng từ, chưa chứng minh module Nghi tiếp nhận tự động. |

## Ranh giới dữ liệu và Technical Contract

- Chỉ thêm DocType **HSK Skin Profile** trong `hasaki_social_inbox`, unique Lead, consent/time/consultant,
  Contact/Deal/Conversation, loại da/tình trạng/nhu cầu/ngân sách/lưu ý/dị ứng. Kho, thu ngân và Marketing không đọc hồ sơ da.
- Case/Task/Delivery/Handoff/Outcome/Reconciliation dùng Comment theo parent, tên xác định và HMAC,
  không tạo thêm DocType Order/Payment hoặc workflow engine. Không cho sửa/xóa ledger bằng native Comment API.
- Bộ phận dùng role nền Sales User do native CRM yêu cầu, cộng role nghiệp vụ và guards Custom App;
  handoff chỉ thêm DocShare **read**, không cấp share/write lên Lead nguồn hoặc chuyển Lead Owner sang Kho.
  Quyền ghi của role Kho/Thu ngân mới chỉ áp cho đơn Social có ToDo bàn giao đang mở;
  không cấp quyền sửa Order/Payment frozen hoặc Woo. Kho không được sửa giá hay số lượng sản phẩm.
- Guard áp cho khóa Social Manual hợp lệ, giữ identity/link và nguồn. WooCommerce/POS/frozen V1 không bị đổi mapping;
  không sửa controller/schema transaction. Paid receipt và mã đối soát được bảo vệ cả khi Desk/REST chạy đồng thời bằng khóa Comment unique.
- Seeder giữ nguyên manifest/data/controller frozen; extension chỉ chấp nhận bốn doc-event method Order/Payment đã duyệt,
  hash source và từ chối hook lạ. Không tắt preflight để migrate.
- Không có Zalo, BeautyMatch, LIVE TEAM, OAuth, ngrok, voucher, module refund/complaint thay thành viên khác.

## Nghiệm thu trên site đang dùng

Scope private TEST có thời hạn chỉ cho 6 user được duyệt và prefix mới; mọi CRM link phải được tạo trong cửa sổ TEST.
Không mở quyền ghi DEMO trên khách cũ hoặc bật handoff demo site flag cho production. Native skin/order/payment permissions giữ nguyên.
KH02 dùng cron thật; scheduler trước đó pause, đã bật System Settings và site flag, poll 15 giây.
Đồng bộ mail native có trước được audit riêng; không enroll Lead email vào CRM02 hoặc coi là TEST.
Bằng chứng từng Task/Gateway/Event xem báo cáo production; SMTP và fresh live reply trong lượt này vẫn Not Tested.
