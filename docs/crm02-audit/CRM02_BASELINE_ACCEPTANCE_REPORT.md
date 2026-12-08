# CRM02 — báo cáo audit và nghiệm thu hiện tại

Ngày 30/11/2026. **Chưa đạt nghiệm thu toàn bộ BPMN CRM02.** Đây là kết quả audit trước lập trình,
không phải bản tuyên bố đã hoàn thiện sáu kịch bản. Không thay source runtime, core, schema, token,
branding, Docker production hoặc dữ liệu giao dịch để ép test Passed. Chưa stage/commit/push.

## Bằng chứng mới

| Kiểm tra | Trạng thái | Kết quả thực tế |
|---|---|---|
| Đọc BPMN nguyên bản | Passed | 16 Task, 5 Gateway, 9 Event, 31 Sequence Flow, 10 Message Flow, 5 lane; mọi Documentation đã đối chiếu; XML không lỗi tham chiếu. |
| Audit schema/config runtime | Passed | Frappe 15.127.1, CRM 1.92.0; 4 App cài; Rule/roles/availability/hooks/notifications/SMTP và fields đã truy vấn chỉ đọc. “Passed” nghĩa audit thực hiện thành công, không nghĩa mọi cấu hình đúng BPMN. |
| Cold Docker site độc lập | Passed — setup/health | `hasaki-final-clean-20261130`, site `hasaki-final.localhost`, Bench mới với DB/volume riêng; marker setup completed, 312 source file, migrate/build/branding/health đã hoàn tất; không dựa vào App cài sẵn trên production. Chưa gọi đây là full CRM02 E2E. |
| UI thật bằng user DEMO | Passed — phạm vi ảnh | Mở Inbox/hộp tiến trình/Tracking từ Docker độc lập, không dùng preview; DEMO Tracking có 1 hội thoại và 1 inbound đúng seed. User không phải Administrator. |
| Quét source và tài liệu mới | Passed | 31 file text thay đổi, đối chiếu 9 giá trị secret/ciphertext/PSID trong bộ nhớ; không có exact match hoặc static token/private-key finding. Bốn ảnh được xem trực tiếp, chỉ có dữ liệu DEMO. |
| Giữ dữ liệu fixture | Passed | 17 bảng site thử được so trước/sau rollback, bằng nhau; không để lại Contact/Lead/Deal/Task/Order/Payment/Message của negative probe. |
| Frozen Dataset production | Passed | 1200 Order / 3663 Item / 1200 Payment khớp reconcile đầy đủ, differences=0. Không chỉ kiểm tra count. |
| Ready to Close không tự Paid | Passed | Probe mới vẫn Payment Pending. |
| Lost bắt buộc lý do | Passed | Native validation từ chối Lost không có reason. |
| Chống trùng lịch cùng nhu cầu | Failed | Hai request ID khác nhau, cùng lead/purpose/due tạo 2 Task Todo. Dedup cùng request đã có nhưng chưa đủ nghiệp vụ một chu kỳ. |
| Reply → Contacted + đóng follow-up | Failed | Inbound mới lưu thành công; Lead vẫn New, cả 2 Task vẫn Todo. |
| Convert giữ đúng chữ status BPMN | Partial | Native chuyển converted=1, giữ Contact/Deal.lead, nhưng status vẫn Qualified; BPMN nói Converted. Không sửa core. |
| Aftercare chỉ sau giao dịch đủ điều kiện | Failed ở kiểm tra precondition | API tạo Task aftercare trước cả Order; không có orchestration tự tạo sau Completed+Paid. Lập lịch sớm có thể là nhu cầu hợp lệ, nhưng không chứng minh bước Aftercare theo F29 đã chạy. Cần chốt gate/lifecycle thay vì chỉ cấm mọi lịch sớm. |
| Chặn Won khi chưa giao/chưa thanh toán | Failed | Probe lưu Deal Won được khi Order Pending, payment Pending. |
| Chặn Completed khi chưa đủ tiền | Failed | Processing→Shipping→Completed vẫn thành công, payment Pending. |
| Timer/due/retry/Nurture | Missing / Not Tested E2E | Không có scheduler/chu kỳ CRM02, counter một lượt hoặc đóng lịch tự động. Native automation engine không khả dụng trên Frappe 15 này. |
| Skin Profile | Missing | Không có DocType source/DB, Custom Field link hoặc consent/budget có cấu trúc; chỉ có ghi chú. Contract chưa định nghĩa schema/owner. |
| Handoff đa phòng ban | Partial / Not Tested | Native ToDo tạo thông báo phân công; chưa có queue CRM02, user/Role Marketing và Kho riêng, handoff Sales→Kho/hậu mãi rõ ràng. |
| A4.8 regression toàn bộ | Not Tested lại trong audit | Không sửa source endpoint/controller/schema A4.8. Các suite đã Passed trước giữ giá trị theo source cũ; không gán thành kết quả mới của BPMN mở rộng. |
| CRM02 KH01–KH06 hoàn chỉnh | Not Tested | Chưa có đủ chức năng/guard và chưa có đủ ảnh từng bước/ngoại lệ đa vai trò. |

Lưu ý về coverage cũ: `tests/test_workflow.py::test_full_crm02_backend_scenario_rollback_no_provider_send`
đang khẳng định Order Completed với payment_status Pending rồi chuyển Deal Won. Test đó có thể Passed
theo đặc tả cũ nhưng trái gate giao hàng + đối soát tiền trong BPMN hiện tại. Cần thay tiêu chí test khi sửa
nghiệp vụ; không dùng tổng 360 case Passed trước đây để kết luận gate mới đã được bảo vệ.

Tám probe nghiệp vụ mới: **2 Passed, 5 Failed, 1 Partial**. Harness hoàn tất và rollback;
không đánh đồng một test script chạy xong với quy trình đạt yêu cầu. JSON sanitized nằm ở
crm02-audit-data.json (minh chứng QA lưu riêng, không đưa vào Git).

## Source repository và production

- `hasaki_integration`: 92 file text được so khớp sau chuẩn hóa CRLF/LF; khác ở 3 JSON kết quả đã làm sạch, `demo_regression.py`, `tests/test_integration_http.py`; `handoff.py` chỉ có ở source bàn giao. Các API/Order/Payment controller và dataset không đổi.
- `hasaki_social_inbox`: 114 file text khớp; 25 khác, 5 chưa có trong runtime. Gồm helpers DEMO/installer/tests, comment-permission fix, App dependencies và frontend DEMO có trước; không tự deploy trong audit. `hooks.required_apps` repository có thêm `hasaki_integration`, production hiện chỉ khai `crm` dù App Integration đã cài.
- Negative probe chạy candidate đã được installer cài vào Bench độc lập; production audit xác nhận cơ chế gate/automation thiếu tương ứng trong source đang chạy. Không tuyên bố toàn bộ source hai nơi byte-identical.
- Các báo cáo CRM02 năm trước trong App là bằng chứng phạm vi cũ, có nội dung Zalo/token/time đã lỗi thời. Báo cáo này đánh giá BPMN mới; không sửa kết quả lịch sử để xóa Failed hoặc làm như đã chạy lại.

## Pipeline, Rule, quyền và SMTP

Lead: New, Contacted, Nurture, Qualified, Converted, Unqualified, Junk. Deal: Qualification,
Demo/Making, Proposal/Quotation, Negotiation, Ready to Close, Cho giao hang, Won, Lost.
Giữ đúng tên đã cấu hình. Có 14 CRM Lost Reason và 200 Product; không tạo pipeline/product thay thế.

Rule CRM Lead hiện Round Robin, assign_condition `status == "New"`, 1 người, 0 Available.
Social đọc danh sách người của Rule rồi tự chọn theo lượng ToDo; WordPress dùng Rule native.
Native ToDo `crm.api.todo.after_insert` ghi Lead/Deal owner và tạo CRM Notification. Vì vậy
không được xây một bộ writer owner song song hoặc kết luận “không có thông báo phân công” chỉ vì Notification DocType trống.

Hiện không có Server Script, Client Script hoặc Notification cấu hình riêng cho CRM02.
Job `crm.automation.events.emit_overdue_tasks` xuất hiện hourly nhưng `_enabled()` false vì thiếu
automation engine v16; không đáp ứng demo PT1M. Assignment notification là lúc gán, không phải nhắc đến hạn.

4 staff ngoài Administrator có Sales Manager/Sales User/CSKH, availability trống; chưa có Marketing/Stock/Delivery role riêng.
DEMO installer hiện tạo một user có quyền Sales Manager + CSKH, chưa đáp ứng phân vai toàn luồng.
SMTP: `mute_emails=1`, 1 account outgoing nhưng không default outgoing, 2 Email Template.
App chỉ cho email preview; chưa gửi mail giả hoặc sửa SMTP để ép Passed. Xác nhận trước phân công vẫn thiếu ngay cả khi bật SMTP.

## Messenger và phụ thuộc bên ngoài

- Gateway Python và cloudflared còn tiến trình khi audit; endpoint loopback có phản hồi (request thiếu query trả 400).
- Kiểm tra HTTPS hostname Quick Tunnel hiện tại Failed ở DNS (`gaierror` 11001 / NameResolutionError), chưa đến HTTP/TLS từ phép kiểm tra này. Không kết luận token sai hoặc backend từ chối Meta khi request chưa tới.
- Kiểm tra public callback raw challenge/signed POST đã Passed trước đó trong bước khôi phục; đó là bằng chứng thời điểm trước, không bảo đảm URL còn truy cập được hiện tại. Không nhúng URL tạm vào package.
- Chưa nhận xác nhận thao tác Verify and Save với callback mới từ chủ App; chưa có live hai chiều mới trong audit này. Không xoay Page Token, App Secret, Verify Token hay thay quyền App.
- Capability check trước audit cho token PAGE đúng App/Page, API không blocked, permissions messaging/manage_metadata có và 12 subscribed fields; callback khi kiểm tra chưa trùng URL mới. Đây không phải lần cấp/refresh token mới.
- Meta vẫn Development/Standard Access. Không xem dữ liệu dashboard là toàn bộ khách Page; không vượt quyền để nhận khách ngoài phạm vi App.
- Live text/ảnh/reaction/read/PDF mới, nghiệm thu trên điện thoại, WordPress frontend thật và SMTP thật: **Not Tested trong audit**. Các lần user xác nhận PDF trước đây là bằng chứng lịch sử, không thay nghiệm thu BPMN mới.

## Bảo toàn dữ liệu — không bỏ qua sai khác

Production hiện 1260 Order, 3723 Item, 1218 Payment (gồm frozen 1200/3663/1200); 109 Contact,
101 Lead, 31 Deal, 50 CRM Task, 200 Product. Dataset frozen đối chiếu field/link/item/payment đầy đủ không drift.

Đối chiếu 17 bảng với baseline trước khi khôi phục tunnel: các bảng giao dịch/master/Role/User không có
added/deleted/modified; **HSK Message Log thêm 3 Outbound Sent** trong hội thoại liên kết Contact TEST,
**1 Social Conversation đổi last_message_at**. Các tin này đã hiện diện khi probe audit đầu tiên đếm 52 Message Log.
Không chỉnh hoặc xóa chúng. Metadata không đủ để quy người gửi hoặc chứng minh Delivered/Read;
không đưa nội dung, PSID hoặc ID hội thoại thật vào tài liệu. Vì vậy phép so toàn bộ 17 bảng là
**có sai khác**, không báo “tất cả bất biến”. Các hàng Message cũ không đổi/xóa.

Chỉ loại `User.last_active`; `last_login` và mọi field khác vẫn được so. User không có sai khác trong lần đối chiếu này.
Site config giữ nguyên byte. File Messenger Settings chỉ đổi `public_callback_url`, `last_capability_check`
do bước khôi phục đã được cấp phép trước; mọi field khác, bao gồm ciphertext token/secret/Verify Token, không đổi.
Không restore database, không reset naming, không phát sinh giao hàng/thu tiền thật.

## Ảnh giao diện thực tế

Chụp từ Docker độc lập bằng user DEMO, dữ liệu giả lập; không phải preview/mockup. Ảnh không chứng nhận các bước còn Missing.

- Messenger (minh chứng QA lưu riêng, không đưa vào Git).
- Hồ sơ & tiến trình (minh chứng QA lưu riêng, không đưa vào Git).
- Tracking LIVE trống trên site không credentials (minh chứng QA lưu riêng, không đưa vào Git).
- Tracking DEMO — 1 hội thoại, 1 tin nhận (minh chứng QA lưu riêng, không đưa vào Git).

Lỗi công cụ kiểm thử đã xử lý riêng: Python runner ban đầu chưa trỏ bộ Playwright đã có;
route dùng nhầm `/crm/tracking` đã sửa thành `/crm/social-tracking`; selector label bộ lọc chưa khớp,
kiểm tra riêng bằng select hiện có đã Passed. Không sửa frontend hoặc dữ liệu để xử lý các lỗi test runner này.
Lỗi duyệt tự động Docker do hạn mức xảy ra ở bước trước; những probe audit được nêu ở đây đã thực thi thành công sau đó, không dùng kết quả của lệnh bị từ chối.

## Công việc tiếp theo và phạm vi chưa nghiệm thu

Xem thứ tự sửa cụ thể trong [mapping](../CRM02_BPMN_MAPPING.md) và [sáu kịch bản](../CRM02_DEMO_GUIDE.md).
Ưu tiên gate Completed/Won, intake/assignment, timer/retry, rồi Skin Profile/aftercare/role handoff.
Chưa lập trình/schema/deploy những phần bổ sung CRM02 trong đợt audit; cần chốt schema/owner Skin Profile,
bằng chứng giao thành công và ranh giới module của Nghi trước khi bổ sung. Không làm lại catalog, quote/PDF,
dedup Message, branding hoặc Order/Payment đã có. Không thêm Voucher, Zalo, TEAM, OAuth, ngrok hoặc BeautyMatch.

Index vẫn rỗng, HEAD `14f2816`, nhánh `nhi`; giữ 26 thay đổi bàn giao cũ và thêm tài liệu/ảnh/BPMN của audit.
Không tạo commit, push, rewrite history hoặc xử lý lại backup mã hóa trong lịch sử.
