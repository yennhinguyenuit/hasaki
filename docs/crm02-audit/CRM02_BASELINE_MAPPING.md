# CRM02 — đối chiếu BPMN / source / runtime

Audit ngày 30/11/2026. Đây là kết quả bước audit trước lập trình; chưa nghiệm thu toàn quy trình.
Baseline Git nhánh `nhi`: `14f2816`; 26 thay đổi DEMO/LIVE DIRECT có trước vẫn chưa stage.
Đọc XML gốc [Hasaki-CRM02-Lien-phong-ban-Rut-gon.bpmn](Hasaki-CRM02-Lien-phong-ban-Rut-gon.bpmn)
(SHA-256 `1921e954828559434168d6685849a655c871199446a97ae16003caf5c1660321`): 5 lane, 16 Task, 5 Gateway, 9 Event, 31 Sequence Flow, 10 Message Flow,
21 phần tử có Documentation gồm process; 37 shape và 41 edge. Tham chiếu XML hợp lệ.
File process có `isExecutable=false`: sơ đồ không tự chạy trong Frappe chỉ vì đã có XML.

`Passed` = yêu cầu cụ thể của bước đã có bằng chứng mới ghi rõ; `Partial` = có nền tảng nhưng
chưa đủ Documentation/nhánh; `Missing` = thiếu cơ chế cần thiết; `Not Tested` = chưa có bằng chứng
thực thi. Negative probe Failed được ghi trong báo cáo nghiệm thu, không đổi thành Passed vì endpoint chạy được.

Môi trường chạy thật: Frappe 15.127.1, CRM 1.92.0, Python 3.12.15; site `crm.localhost`.
Probe ghi dữ liệu chỉ chạy trên `hasaki-final.localhost`, container `hasaki-final-clean-20261130-app-1`,
không có Meta credentials, toàn bộ fixture rollback. Source mới trong repository và source runtime
production có khác biệt đã liệt kê trong báo cáo; không tự ghi đè để làm chúng khớp.

## Đối chiếu từng Task, Gateway và Event

Các link source dưới đây trỏ candidate trong repository. Native `crm.*` là App CRM cài trong Bench,
đã đọc trực tiếp nhưng không sửa core. Vai trò trong bảng là lane BPMN, không khẳng định đã có user/permission tương ứng.

| ID — tên | Bộ phận | DocType / field | Source | Thao tác demo hiện có | Trạng thái | Khoảng thiếu / xử lý |
|---|---|---|---|---|---|---|
| `Intake` — Tiếp nhận và ghi Lead [New] | Marketing / Quản lý kênh | CRM Lead.source/status; HSK Integration Event.idempotency_key; Social Conversation.lead | [wordpress.py](../../apps/hasaki_integration/hasaki_integration/wordpress.py) `receive_lead`; [services.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/services.py) `ingest`; [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_create_lead` | WordPress gửi form; Messenger → Liên kết khách hàng → Tạo Lead hoặc liên kết hồ sơ đã xác minh. | Partial | A4.8 chống trùng sự kiện; Messenger giữ hội thoại chưa liên kết. Chưa có orchestration tư vấn Ack→Assign; không tự tạo Lead cho mọi tin nhắn. Consultation Request chưa có, là tùy chọn theo BPMN. |
| `CloseNoReply` — Đóng lịch theo dõi | Hệ thống Frappe CRM | CRM Lead.status=Nurture; CRM Task.status | Chưa có service/scheduler tương ứng. | Hiện chỉ có thể sửa Lead/Task thủ công; không xem đó là tự động theo BPMN. | Missing | Đóng đúng lịch của chu kỳ sau một lần liên hệ lại thực tế, lưu kết quả, giữ Nurture; không xóa Lead hoặc tự Lost. |
| `Needs` — Ghi phản hồi, khai thác nhu cầu và lưu hồ sơ da | CSKH / Tư vấn | CRM Lead.status; Comment; HSK Skin Profile chưa tồn tại | [workspace.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workspace.py) `add_consultation_note`; [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage / _add_note` | Thêm ghi chú nhu cầu; đổi Contacted trong Hồ sơ & tiến trình. | Partial | Inbound chưa tự Contacted/đóng follow-up. Ghi chú tự do chưa phải hồ sơ da có consent/budget/loại da. Khách từ chối hồ sơ vẫn được tư vấn. Xem quyết định schema ở dưới. |
| `EndLeadTask` — Ghi nhận kết quả tư vấn | CSKH / Tư vấn | CRM Lead.status=Nurture/Unqualified; lost_reason/lost_notes; CRM Task | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage / _schedule_task` | Chọn Nurture khi chưa sẵn sàng; Unqualified và lý do khi không phù hợp. | Partial | Trạng thái và kiểm tra lý do native có sẵn. Cần nối phân nhánh, ghi kết quả và lịch tùy nhu cầu; chưa chạy KH03/KH04 bằng vai trò thực. |
| `Convert` — Đánh giá và chuyển đổi Lead | CSKH / Tư vấn | CRM Lead.converted/status; CRM Deal.lead/contacts/status | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_convert_lead`; native `convert_to_deal` | Xác minh đúng Contact rồi Chuyển Lead thành Deal. | Partial | Native giữ Contact/Lead và Deal Qualification; thực tế converted=1 nhưng Lead.status=Qualified, khác chữ Converted trong BPMN. Không sửa core; cần chốt cách thể hiện trạng thái qua App. Chưa có hồ sơ da để giữ liên kết. |
| `Advice` — Lựa chọn và tư vấn sản phẩm | CSKH / Tư vấn | CRM Product.custom_skin_type/custom_benefits/custom_ingredients/custom_usage_instructions/standard_rate; CRM Deal.status; Comment | [commerce.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/commerce.py) `products`; [workspace.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workspace.py) `product_record / send_product` | Thêm sản phẩm → xem thông tin → Soạn tư vấn/Gửi sản phẩm; đổi Demo/Making. | Partial | Tái dùng đủ 200 Product, không cần tạo bộ mới. Một số thông tin sản phẩm thiếu; khi thiếu dùng Task hỗ trợ và ghi trả lời, chưa có handoff chuyên biệt đã nghiệm thu. |
| `Quote` — Báo giá và thương lượng | Sales / Kinh doanh | CRM Deal.products/total/net_total/status; Comment snapshot/revision; HSK Message Log.attachments_json | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_save_quote / download_quote`; [attachments.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/attachments.py) `send_quote_pdf` | Báo giá → xem trước/lưu → gửi PDF; sửa giỏ và tạo revision mới; chuyển Negotiation, ghi phản hồi. | Partial | Có PDF thật và revision có chữ ký, không dùng send_quote text để chứng minh đã gửi file. Nhánh điều chỉnh và theo dõi im lặng cần nghiệm thu đủ KH01/KH05; email thật chưa thử. |
| `Lost` — Ghi lý do thất bại | Sales / Kinh doanh | CRM Deal.status/lost_reason/lost_notes; CRM Lost Reason | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage`; native CRM Deal validation | Chọn Lost, lưu lý do hiện có và ghi chú. | Passed | Probe mới đã từ chối Lost không có lý do. Giữ nguyên cơ chế; UI đa vai trò và gửi phản hồi khách còn Not Tested. |
| `Fulfill` — Lên đơn và giao hàng | Kho / Vận chuyển | HSK Order.customer/lead/deal/integration_key/status; Order Item; Payment; Shipping Comment snapshot | [workspace.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workspace.py) `checkout`; [commerce.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/commerce.py) `_create_order / _create_pending_payment`; [fulfilment.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/fulfilment.py) `save` | Tạo đơn từ hội thoại; xem Pending Payment; nhập giao hàng; đổi Cho giao hang và Shipping. | Partial | Đơn/Payment và snapshot giao hàng đã có. Chưa có handoff/Task/role riêng Kho-Vận chuyển; Deal Cho giao hang hiện cần cập nhật thủ công. Không phát sinh giao hàng thật. |
| `UpdateDelivery` — Cập nhật trạng thái giao hàng | Kho / Vận chuyển | HSK Order.status/payment_status/status_history; HSK Payment.status/amount; CRM Deal.status | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_track_order / _set_stage`; [payments.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/payments.py) `confirm_payment`; [hasaki_integration/doctype/hsk_order/hsk_order.py](../../apps/hasaki_integration/hasaki_integration/hasaki_integration/doctype/hsk_order/hsk_order.py) | Theo dõi trạng thái; manager đối soát COD/QR TEST có mã TEST. | Partial | Probe Failed: Completed vẫn được lưu khi payment Pending, Won vẫn được lưu khi đơn Pending. Chưa có bằng chứng giao thành công riêng và gate hai điều kiện. Không sửa trực tiếp controller A4.8 hoặc dữ liệu cũ để xử lý. |
| `Aftercare` — Chăm sóc khách hàng hậu mãi | CSKH / Tư vấn | CRM Task.assigned_to/due_date/reference_*; Comment; Message/Communication/Call Log | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_schedule_task / _complete_task`; [workspace.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workspace.py) `add_consultation_note` | Lập lịch Chăm sóc sau bán; liên hệ, ghi kết quả và hoàn tất Task. | Partial | Có thao tác thủ công nhưng cho phép tạo trước cả đơn; chưa tự tạo idempotent sau Completed+Paid hoặc bắt buộc kết quả trước khi đóng. Task chỉ Link Lead/Deal, chưa có Link Order rõ ràng. Complaint/Return/Refund chưa cài ở site này: chỉ bàn giao Nghi, không tạo module thay thế. |
| `Ready` — Xác nhận thanh toán | Sales / Kinh doanh | CRM Deal.status=Ready to Close; HSK Payment.status | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage` | Sau khi khách đồng ý giá/sản phẩm, chuyển Ready to Close. | Passed | Probe mới xác nhận Payment vẫn Pending. Tên Task “Xác nhận thanh toán” phải hiểu theo Documentation là đồng ý mua, không phải đã thu tiền. |
| `Ack` — Gửi xác nhận tiếp nhận | Hệ thống Frappe CRM | Communication; CRM Lead.email; Email Template | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `acknowledgement_preview / _send_acknowledgement` | Messenger → Thao tác hội thoại → Email tiếp nhận (preview khi mute). | Partial | Hiện cần Lead đã gán owner trước; không bảo đảm F02→F03. Nội dung viết trong App, chưa dùng hai Email Template hiện có; thiếu fallback xác nhận qua Messenger. SMTP đang mute và chưa có default outgoing. |
| `Assign` — Phân công tư vấn viên | Hệ thống Frappe CRM | Assignment Rule.users/assign_condition; User.crm_availability; CRM Lead.lead_owner; ToDo; CRM Notification | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `eligible_users / available_owner / _create_lead`; native `crm.api.todo` | Kiểm tra Available; tạo Lead tự động phân công hoặc manager chọn thủ công. | Partial | Rule hiện Round Robin, một thành viên, 0 Available. Social chọn ít ToDo nhất rồi ghi owner; WordPress dùng rule native. Social từ chối khi không ai Available, chưa lưu hàng chờ/recheck. Chuẩn hóa một đường điều phối; tái dùng native ToDo/notification, không thêm writer cạnh tranh. |
| `Contact` — Chọn kênh, liên hệ và tư vấn sơ bộ | CSKH / Tư vấn | HSK Message Log; Communication; CRM Call Log | [services.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/services.py) `send`; native CRM Emails/Call Logs | Gửi Messenger; hoặc ghi Call Log/Communication trên Lead. | Partial | Lịch sử và request-id dedup đã có. Chưa phân biệt lần liên hệ đầu/lần liên hệ lại để tăng đúng một lượt; chưa nối vào timer chờ phản hồi. |
| `Followup` — Lập lịch theo dõi | Hệ thống Frappe CRM | CRM Task.reference_doctype/reference_docname/assigned_to/due_date; Comment request marker | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_schedule_task` | Hồ sơ & tiến trình → Lịch liên hệ → Liên hệ lại. | Partial | Có lịch thủ công và dedup cùng request ID; hai request khác nhau cùng nhu cầu tạo hai Task. Thiếu dedup nghiệp vụ một lịch mở/chu kỳ và tự tạo sau Timeout. |
| `WaitReply` — Chờ phản hồi | CSKH / Tư vấn | HSK Message Log.direction/sent_at; CRM Task | [services.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/services.py) `ingest / send`; [hooks.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/hooks.py) | Theo dõi hai nhánh Reply/Timeout sau lần gửi thực tế. | Missing | Chưa có trạng thái chờ/chu kỳ để phân xử reply và timeout; không dùng native SLA thay thế khi chưa nối Social. |
| `Retry` — Còn lượt theo dõi? | Hệ thống Frappe CRM | Bộ đếm lượt liên hệ/chu kỳ chưa có. | Chưa có xử lý tương ứng. | Sau Timeout kiểm tra còn một lượt liên hệ lại. | Missing | Chỉ tăng lượt khi liên hệ được ghi nhận thực sự, không tăng khi lập Task; xử lý đồng thời/replay. |
| `Qualified` — Có cơ hội mua? | CSKH / Tư vấn | CRM Lead.status; CRM Deal.lead | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage / _convert_lead` | Có cơ hội → chuyển đổi; chưa sẵn sàng → Nurture; không phù hợp → Unqualified. | Partial | Có thao tác native nhưng chưa nghiệm thu cả hai nhánh và điều kiện hồ sơ da. Không chuyển mọi Lead sang Deal tự động. |
| `Decision` — Kết quả thương lượng? | Sales / Kinh doanh | CRM Deal.status; quote Comment; lost_reason | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_save_quote / _set_stage` | Đồng ý → Ready to Close; từ chối → Lost + reason; cần sửa → báo giá revision mới. | Partial | Ba thao tác đã có; cần đóng gói luồng demo và lịch theo dõi đúng hội thoại, không Lost vì im lặng. |
| `DeliveryOK` — Đủ điều kiện hoàn tất? | Kho / Vận chuyển | HSK Order.status/payment_status; Payment ledger; CRM Deal.status | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `ORDER_NEXT / _track_order / _set_stage`; [payments.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/payments.py) `totals / confirm_payment` | Chỉ nhánh đã giao và đã đối soát đủ tiền được qua Aftercare; còn lại ngoại lệ. | Missing | Hai negative probe Failed. Cần gate phía server trong App có scope CRM02, bảo vệ cả endpoint Social và native document save; giữ WooCommerce/frozen dataset ngoài tác động ngoài ý muốn. |
| `Start` — Yêu cầu tư vấn | Marketing / Quản lý kênh | Nguồn Web Form/Facebook. | [wordpress.py](../../apps/hasaki_integration/hasaki_integration/wordpress.py) `receive_lead`; [webhooks.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/webhooks.py) | Nhận yêu cầu qua kênh có quyền. | Partial | Không mở lại Zalo dù BPMN lịch sử có nhắc; chỉ DEMO + LIVE DIRECT theo yêu cầu hiện hành. |
| `Reply` — Có phản hồi | CSKH / Tư vấn | Inbound Message Log; CRM Lead.status; CRM Task.status | [services.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/services.py) `ingest`; [messenger_events.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/messenger_events.py) | Khách phản hồi sau lần liên hệ. | Partial | Tin lưu hợp lệ, nhưng probe chưa Contacted và chưa đóng lịch liên quan. |
| `Timeout` — Hết hạn | Hệ thống Frappe CRM | Timer PT1M; scheduler. | [hooks.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/hooks.py); native `crm.automation.events` | Chờ thật một phút trên site thử nghiệm. | Missing | Chưa có scheduler CRM02. Native automation engine không có trên Frappe 15 này; job overdue hourly có trong danh sách không chứng minh timer hoạt động. |
| `EndNoReply` — Không liên hệ được | Hệ thống Frappe CRM | Lead Nurture; Task Done/Canceled. | Phụ thuộc CloseNoReply. | Kiểm tra Lead còn tồn tại và không Lost. | Missing | Chưa có nhánh tự động kết thúc lịch theo dõi. |
| `EndLead` — Dừng tư vấn | CSKH / Tư vấn | Lead Nurture/Unqualified. | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage` | Kiểm tra kết quả tư vấn và lịch tùy nhu cầu. | Partial | Not Tested E2E KH03/KH04; không xóa hồ sơ. |
| `EndLost` — Không chốt | Sales / Kinh doanh | Deal Lost + reason. | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_set_stage` | Kiểm tra lý do thất bại và lịch sử. | Partial | Đã kiểm tra negative validation, chưa nghiệm thu toàn nhánh KH05 trên UI đa vai trò. |
| `EndDeliveryException` — Bàn giao ngoại lệ | Kho / Vận chuyển | Order/Payment trạng thái thực; ghi chú bàn giao. | [workflow.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py) `_track_order`; [fulfilment.py](../../apps/hasaki_social_inbox/hasaki_social_inbox/fulfilment.py) | Giữ Shipping/Pending khi chưa hoàn tất; chuyển quy trình ngoại lệ. | Partial | Chưa có phân loại giao thất bại khác Cancelled hoặc đầu mối Nghi trên site; không xem Cancelled là mọi trường hợp giao thất bại. |
| `EndReady` — Hoàn tất quy trình | CSKH / Tư vấn | Task hậu mãi đã ghi kết quả; Completed/Paid; Won. | Phụ thuộc DeliveryOK và Aftercare. | Đối soát toàn bộ chuỗi và kết thúc Task. | Not Tested | Không tuyên bố hoàn tất CRM02 khi các gate và automation phía trước chưa đạt. |
| `Due` — Đến lịch | Hệ thống Frappe CRM | Timer PT1M; CRM Task.due_date; CRM Notification | Native assignment notification có; nhắc đến hạn CRM02 chưa có. | Đợi đến lịch, kiểm tra thông báo cho đúng người. | Missing | Cần scheduler nhắc đến lịch có dedup, không nhầm thông báo lúc gán Task với thông báo đến hạn. |

## Sequence Flow — kiểm tra đủ mọi đường đi

Nhãn Có/Không trong file là nhãn diễn giải, không có `conditionExpression` thực thi. Cần kiểm tra rule phía server.

| Flow | Từ → đến | Nhánh | Bằng chứng / phần cần nghiệm thu |
|---|---|---|---|
| `F01` | `Start` → `Intake` | — | Intake hiện có API; demo end-to-end WordPress mới chưa chạy. |
| `F02` | `Intake` → `Ack` | — | Có Lead trước bước xác nhận; chưa orchestration. |
| `F03` | `Ack` → `Assign` | — | Chưa đạt thứ tự: owner được gán khi insert Lead, email xác nhận là thao tác sau. |
| `F04` | `Assign` → `Contact` | — | Thiếu queue/recheck khi 0 Available. |
| `F11` | `Due` → `Contact` | — | Chưa tăng lượt tại hành động liên hệ thực sự. |
| `F05` | `Contact` → `WaitReply` | — | Chưa khởi tạo chu kỳ chờ sau actual outbound. |
| `F06` | `WaitReply` → `Reply` | — | Inbound được lưu; chưa phân xử chu kỳ/đóng lịch. |
| `F07` | `WaitReply` → `Timeout` | — | Timer PT1M chưa có. |
| `F14` | `Reply` → `Needs` | — | Probe: Lead vẫn New và còn hai follow-up Todo. |
| `F08` | `Timeout` → `Retry` | — | Chưa nối Timeout với bộ đếm liên hệ thực tế. |
| `F09` | `Retry` → `Followup` | Có | Thiếu kiểm tra còn lượt; Task mới chỉ tạo thủ công. |
| `F12` | `Retry` → `CloseNoReply` | Không | Chưa đóng lịch và giữ Nurture tự động. |
| `F10` | `Followup` → `Due` | — | Có due_date thủ công; chưa nhắc PT1M. |
| `F13` | `CloseNoReply` → `EndNoReply` | — | Chưa kiểm thử nhánh hết lượt. |
| `F15` | `Needs` → `Qualified` | — | Có ghi chú; thiếu consent/hồ sơ da có cấu trúc. |
| `F16` | `Qualified` → `Convert` | Có | Native conversion giữ liên kết nhưng status Qualified + converted=1. |
| `F17` | `Qualified` → `EndLeadTask` | Không | Có lựa chọn Nurture/Unqualified thủ công; chưa full E2E. |
| `F18` | `EndLeadTask` → `EndLead` | — | Chưa nghiệm thu KH03/KH04 đa vai trò. |
| `F19` | `Convert` → `Advice` | — | Giữ Deal Qualification; hồ sơ da chưa có. |
| `F20` | `Advice` → `Quote` | — | Catalog/báo giá có sẵn; chuyển Demo/Making cần thao tác. |
| `F25` | `Decision` → `Quote` | Cần điều chỉnh | Có revision mới; cần kiểm tra gửi lại PDF và lưu phản hồi từng lần. |
| `F21` | `Quote` → `Decision` | — | Có quote revision + ghi chú; chưa full negotiation E2E. |
| `F22` | `Decision` → `Ready` | Đồng ý | Probe Passed: Ready to Close giữ Payment Pending. |
| `F23` | `Decision` → `Lost` | Từ chối | Probe Passed: Lost thiếu lý do bị chặn. |
| `F24` | `Lost` → `EndLost` | — | Lost Reason hiện hữu; chưa full UI KH05. |
| `F26` | `Ready` → `Fulfill` | — | Order/Payment Pending có sẵn; handoff Kho còn thiếu. |
| `F27` | `Fulfill` → `UpdateDelivery` | — | Có Shipping snapshot và history; chưa có người nhận bàn giao riêng. |
| `F28` | `UpdateDelivery` → `DeliveryOK` | — | Probe Failed: Completed vẫn được lưu khi chưa trả đủ tiền. |
| `F29` | `DeliveryOK` → `Aftercare` | Có | Gate hai điều kiện chưa có; không được chứng nhận đi qua bằng đổi trạng thái tay. |
| `F30` | `DeliveryOK` → `EndDeliveryException` | Không | Chưa nghiệm thu giao thất bại/thiếu tiền và handoff ngoại lệ. |
| `F31` | `Aftercare` → `EndReady` | — | Chưa nghiệm thu hậu mãi sau giao dịch đủ điều kiện. |

## Message Flow — dữ liệu trao đổi với khách

| Flow | Từ → đến | Nội dung | Tình trạng |
|---|---|---|---|
| `M1` | `Customer` → `Start` | Yêu cầu | API/Webhook có; lần nhận Facebook mới chưa nghiệm thu vì DNS callback lỗi. |
| `M2` | `Ack` → `Customer` | Xác nhận | Preview có; xác nhận tự động trước assignment còn thiếu, SMTP thực Not Tested. |
| `M3` | `Contact` → `Customer` | Liên hệ | Messenger send/history có; chưa theo dõi lượt liên hệ lại. |
| `M4` | `Customer` → `Reply` | Phản hồi | Inbound lưu được độc lập CRM; chưa nối Contacted/đóng Task. |
| `M5` | `Advice` → `Customer` | Tư vấn | Product Card/tư vấn có; hỗ trợ sản phẩm thiếu thông tin chưa full E2E. |
| `M6` | `Quote` → `Customer` | Báo giá | Gửi PDF qua attachments.send_quote_pdf có; không nhầm với quote text. |
| `M7` | `Customer` → `Quote` | Phản hồi báo giá | Message/Comment lưu phản hồi có; chưa gắn rõ phản hồi với revision báo giá. |
| `M8` | `Fulfill` → `Customer` | Giao hàng | Chỉ thao tác giao hàng TEST/thủ công; không gọi đơn vị vận chuyển thật. |
| `M9` | `Aftercare` → `Customer` | Hỏi thăm | Gửi/ghi cuộc gọi có; lịch hậu mãi tự động còn thiếu. |
| `M10` | `Customer` → `Aftercare` | Phản hồi sau mua | Có lịch sử khách; khiếu nại/đổi trả chuyển Nghi, module đích chưa cài tại site này. |

## Hồ sơ da và quyết định tích hợp cần chốt

- `HSK Skin Profile` không có trong source hai App hoặc DocType database. Không có Custom Field hồ sơ da trên Contact/Lead/Deal.
- Technical Contract v1.1 và amendment hiện hành chưa định nghĩa schema/owner cho Skin Profile; `HSK Consultation Request` cũng chưa cài và chỉ là Link tùy chọn khi có đích.
- Ghi chú tư vấn hiện hữu được giữ; consent gửi form không được coi là consent lưu hồ sơ da. Khách không đồng ý vẫn tư vấn bình thường.
- Đề xuất bước thiết kế tiếp theo: chốt một hồ sơ giao dịch thuộc App phụ trách CRM02 với Link tới Lead/Contact/Deal, needs/budget/skin_type/skin_condition, consent và thời điểm/người ghi nhận. Chỉ tạo/cập nhật khi khách đồng ý; quyền theo hồ sơ tư vấn. Chưa tạo DocType, field hoặc bảng mới trong audit này.
- Convert dùng native; cần xác định cách giữ cùng hồ sơ khi sang Deal và cách biểu diễn `converted=1`/status `Qualified` so với chữ `Converted` trong BPMN. Không sửa core để khớp sơ đồ.
- Tái dùng 200 Product, đủ giá cả 200; skin_type 183, ingredients 126, benefits 194, usage 187 có dữ liệu. Thiếu nội dung thì yêu cầu bộ phận hỗ trợ xác minh, không tạo sản phẩm trùng hoặc tự viết thông tin thành phần.

## Thứ tự bổ sung đề xuất sau audit

1. Bảo vệ gate hoàn tất bằng kiểm tra server cho phạm vi Social CRM02, gồm native save và endpoint Social; xác định bằng chứng giao thành công riêng, đối soát đủ tiền, xử lý nhiều đơn/Deal. Không áp rule hồi tố làm hỏng dataset/WooCommerce.
2. Điều phối Intake→Ack→Assign, tái dùng Rule/native assignment notification, xác nhận được ghi nhận trước assignment; queue khi hết Available. Không thêm writer Lead Owner cạnh tranh với native ToDo hook.
3. Chu kỳ chờ/reply/timeout một phút, một lần liên hệ lại, counter tại actual contact, dedup Task theo nghiệp vụ, due notification, Nurture khi hết lượt. Không dùng automation engine v16 vì runtime là v15.
4. Chốt Skin Profile/consent/liên kết native conversion theo Technical Contract; giữ nguyên ghi chú/catalog/quote/PDF đã làm.
5. Handoff Sales→Kho và hậu mãi sau gate thành công, owner/due/order links/outcome; chuẩn bị user DEMO theo bộ phận với mật khẩu riêng và quyền tối thiểu, không dùng Administrator thay mọi vai trò.
6. Chạy sáu kịch bản trên môi trường độc lập, rồi mới cân nhắc triển khai có backup/rollback. Nhánh complaint/return/refund chỉ bàn giao Nghi; không tự triển khai thay, không thêm Voucher của Tường.

Không thay branding của Trâm, không redesign Messenger/Tracking. BPMN lịch sử có Zalo nhưng phạm vi hiện hành chỉ DEMO + LIVE DIRECT; không phục hồi Zalo, TEAM/OAuth/ngrok hoặc BeautyMatch.
