# CRM02 — audit và tiến độ refactor

Ngày 01/12/2026, branch nhi, baseline 14f2816. Candidate chưa triển khai lên crm.localhost.
Đọc cùng CRM02_ROLE_PERMISSION_MATRIX.md, CRM02_AUTOMATION_FLOW.md và báo cáo nghiệm thu khi hoàn tất.

## Backup trước thay đổi

Đã kiểm tra full database/public files/private files/site config: 4 artifact, tổng 16.388.834 byte,
đã đọc xác minh gzip/tar/JSON và SHA-256. Backup repo 412 file, runtime Social 210 file,
runtime Integration 149 file; archive có kiểm tra CRC. Backup nằm private ngoài Git.
Hai lượt nén runtime đầu vướng junction node_modules Windows/Docker; archive đầy đủ v2 đã kiểm tra thành công
trước khi chỉnh source. Không restore DB, reset naming series, reset/stash Git hoặc sửa credentials.

## Nguyên nhân lỗi Messenger / Lead

1. Query hội thoại cũ của Marketing chỉ nhận assigned_to=user hoặc assigned_to IS NULL + status New.
Hội thoại do Administrator giữ hoặc đã có trạng thái khác không nằm trong queue đó.
2. Dịch vụ phân công hội thoại chỉ đổi Conversation.assigned_to, chưa điều phối nhất quán quyền Lead/Deal.
3. Controller native crm.permissions.org_hierarchy xét Lead Owner và ToDo; quyền hội thoại không tự cấp quyền Lead.
4. workflow.summary gọi target(...).check_permission(read) cho tất cả liên kết, nên một Lead không đọc được làm lỗi toàn bộ detail.
5. Các role nền Sales User cấp rộng hơn một số hành động CRM02; cần giới hạn ở document/query/API và UI cùng nguồn quy tắc.

Đã tái hiện trên fixture độc lập: conversation_readable=true, linked_lead_readable=false, detail_failed=true.
Fixture rollback, không gọi Meta, không tạo dữ liệu vào site chính.

## Giai đoạn 1 — nền tảng quyền: Passed kiểm tra tập trung

- Thêm business_policy.py: capability theo Role, query/document scope; không dựa username/email.
- Flag hasaki_crm02_refactor_enabled mặc định 0; hiện chỉ bật trên candidate hasaki-crm02-final.localhost.
- Marketing vẫn không đọc được Lead ngoài phạm vi, nhưng mở được detail hội thoại; ID Lead bị loại khỏi
conversation payload, workflow và customer card ở backend. Không dùng ignore_permissions để vượt lỗi đọc.
- Hàng chờ chưa Contact/Lead/Deal vẫn hiển thị cho Marketing.
- Kiểm tra sáu capability trái quyền của Marketing bị từ chối: quote, close_sale, reconcile, fulfill, tracking, configure.
- Kho không có quyền đọc Messenger hoặc Lead.
- Các query/hook transaction giữ tên API/enum/DocType cũ. Dataset safety hash đổi theo source candidate đã review;
manifest/dữ liệu/controller giao dịch frozen không bị sửa.

## Tiến độ tiếp theo — 02/12/2026

Đã hoàn thiện automation intake/ack/Assignment Rule, một hành động chuyển đổi CSKH, một hành động
chốt đơn Sales, chuyển việc Thu ngân sang Quản lý, quyền năm bộ phận, route/sidebar, translation,
đối soát từng phần và điều kiện Completed/Won/hậu mãi. Source nằm trong repository; runtime
production vẫn chưa bật refactor. Xem báo cáo nghiệm thu hiện hành để phân biệt kết quả cuối.

- Backend mới:35/35 Passed, fixture rollback, provider/tỷ giá được cô lập bằng mock.
- Legacy flag0:36 Passed,2 Skip do Thu ngân nghỉ; không bật lại User chỉ để test cũ Passed.
- Build/migrate/update installer trên candidate đã chạy;11 Vue template compile.
- Năm native username login/sidebar/Home đã qua Chrome. Vòng browser sâu tiếp tục kiểm tra
  chọn hội thoại, đơn hàng, native API, QR TEST và direct URLs sau các sửa điều hướng.
- Native global search được override để kiểm tra read từng document trước trả indexed content.
- Runtime source production social210/integration149 file và site_config đối chiếu không đổi.
- Bộ nền frozen1200/3663/1200 không khác;151 Lead cũ không sửa. Audit không được ghi toàn bộ
  Passed vì một Communication đổi riêng modified, chưa chứng minh actor/cause.

Lượt parser backup đầu không hợp lệ đã được loại; kết quả sau có assertion baseline không rỗng.
Không sửa DB, bỏ qua Communication.modified hoặc restore để ép phép đối chiếu Passed.

Chưa stage/commit/push, chưa triển khai candidate lên crm.localhost, chưa đổi credential/callback.
