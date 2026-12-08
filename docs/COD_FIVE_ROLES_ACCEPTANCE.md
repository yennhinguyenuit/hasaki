# COD – năm bộ phận: nghiệm thu 05/12/2026

Đã triển khai chọn lọc 23 file runtime trên crm.localhost, migrate, build, clear-cache và restart. Repository giữ nhánh nhi, HEAD 14f2816. Không stage, commit, push, reset hoặc restore database. Không bật toàn bộ engine refactor trên site chính. Giữ branding chung và bản sửa TimestampMismatchError/chống trùng Message ID hiện có.

## Passed

| Phạm vi | Kết quả thực tế |
|---|---|
| Nghiệp vụ legacy runtime | 15 case + 1 case migration Thu ngân, rollback-only, provider I/O bị chặn |
| Full source dành cho thành viên | 16/16 case trên database QA độc lập, rollback-only |
| QA browser + HTTP | 50 checks, 0 JavaScript errors; COD một dialog, Banking, PDF báo giá, retry đồng thời và năm vai trò |
| View Deal bổ sung | Browser QA xác nhận native standard view có tên khách/deal_value, không Annual Revenue |
| A4.8 real HTTP + schema | 37/37: Lead 13, WooCommerce 18, schema 6; test_records_remaining=0 |
| Site chính browser + HTTP | 32 checks, 0 JavaScript errors; đăng nhập đủ năm tài khoản, mở dialog hiện tại nhưng không tick/lưu |
| Gateway offline tests | 9/9; fixed Host header, allowlist và query Meta có tham số phụ |
| HTTPS callback thực tế | 6 nhóm kiểm tra: raw challenge 200, sai token 403, route khác 404, unsigned POST 403, signed empty POST 200, body bị sửa 403 |
| Dataset nền | 1.200 Order / 3.663 Item / 1.200 Payment; reconcile khớp hoàn toàn, differences=[] |
| Bảo toàn nghiệp vụ | Không thêm/xóa Order, Item, Payment, lịch sử đơn, Lead, Deal, Address, Conversation, Message hoặc Event trên site chính |
| Phân quyền | Kho chỉ Trang chủ/Đơn hàng/Giao hàng/Công việc; projection không có chat/CRM links; native Payment API 403. Sale không có nút giao nhận và delivery RPC 403. Marketing chỉ aggregate Tracking |
| Thu ngân | Chuyển 1 assignment mở đúng Sale phụ trách, open ToDo còn 0, User disabled; giữ User/Role và thành viên Role |

## Đơn chủ đồ án đang demo

HSK-ORD-2026-02592 vẫn **Shipping**, tổng **314.000đ**. HSK-PAY-2026-02593 vẫn **Pending**, phương thức **COD**. Không ghi nhận giao hoặc thu tiền thay chủ đồ án. Deal đồng bộ enum có sẵn `Cho giao hang`. Sản phẩm, số tiền, Payment, Lead, Contact, báo giá, hội thoại và tệp hiện có được giữ nguyên.

Đăng nhập **kho**, mở `/crm/orders/HSK-ORD-2026-02592`, bấm **Ghi nhận kết quả giao hàng**. Chọn **Giao thành công**, kiểm tra số tiền 314.000, xác nhận **Đã thu đủ số tiền COD**, nhập ghi nhận và xác nhận kết quả giao nhận, rồi **Lưu kết quả giao nhận**. Chỉ người demo tự thực hiện bước này. Không giao hàng hoặc thu tiền thật.

## Audit thay đổi hợp lệ

- Một assignment của Thu ngân đóng, một assignment Sale mở; `_assign` Order thay đổi theo bàn giao. Status/Payment/tổng tiền của Order được bảo toàn.
- Một Deal chuyển từ Ready to Close sang Cho giao hang, có metadata sửa/xem native; không Won khi đơn chưa hoàn tất.
- Năm User đổi tên hiển thị/ngôn ngữ, Thu ngân disabled. Sáu Contact đồng bộ bởi User.save đều là Contact của nhân viên, không phải khách hàng. Nội dung role membership và Available giữ nguyên; metadata Has Role thay đổi theo native save.
- User.last_login/last_active phát sinh do chính bài kiểm thử đăng nhập năm tài khoản. Không quy cho thao tác của chủ đồ án; không chỉnh lại timestamp hoặc dữ liệu để ép Passed.
- Thêm bốn Comment audit/native và một Email Queue do native assignment. Email Queue này còn Not Sent khi kiểm tra; không coi là SMTP thành công. Một Communication có thay đổi metadata modified.
- Tạo/cấu hình hai view Deal native cho Sale và Quản lý. Giữ view cá nhân khác. Không sửa fieldname, enum, controller/schema core.
- Đã sửa một test fixture chưa reload Deal sau conversion; không sửa database để đổi kết quả test. Lượt A4.8 từng bị nhiễu bởi fixture browser chạy đồng thời đã được chạy tuần tự lại và Passed sạch.

## Backup và rollback

Backup mới trước triển khai: `site/private/backups/20261205_121814-crm_localhost-*`, đủ database, public/private files và site config; đã kiểm tra gzip/tar đọc được. Source hai App và config Bench có archive riêng `site/private/cod-five-roles-20261204/runtime-source-before.tar.gz`. Encrypted Messenger Settings còn các bản tham chiếu private trước triển khai; ba encrypted secret và các cờ/App/Page/version khớp nguyên vẹn. Backup/config/screenshot không đưa vào repository.

Rollback chỉ file source liên quan từ archive riêng, build/cache/restart. Các bàn giao/names/view đã phát sinh phải được xử lý qua native API và audit phù hợp. Không tự restore toàn database.

## Messenger

Gateway và cloudflared đã dừng sau khi môi trường khởi động lại. Đã khôi phục theo quyền trước đó và cập nhật Meta callback sang:

`[Callback thay đổi theo tunnel local; lấy URL hiện tại từ công cụ vận hành]`

Meta xác minh thành công, giữ 12 subscription fields. Page Access Token, App Secret, Verify Token, Meta App/Page và cờ gửi thật không đổi; đối chiếu encrypted Settings với hai bản backup private trước đó đều khớp. Chỉ endpoint webhook public; CRM/settings/private/assets/API khác trả 404 từ Internet. Không cần chủ đồ án đổi token hoặc xác minh callback thủ công.

## Failed / Partial / Not Tested

- **Failed còn tồn tại:** không có lỗi trong phạm vi nghiệm thu COD/Banking/quyền này.
- **Not Tested:** gửi Messenger thật hai chiều và gửi SMTP thật sau bản cập nhật này; không tự gửi tin/email đến khách để kiểm thử.
- **Not Tested theo yêu cầu bảo toàn:** chưa bấm hoàn tất chính đơn 02592; bước này dành cho chủ đồ án.
- **Not Tested:** thu tiền Banking thật, giao hàng thật hoặc phát sinh doanh thu kinh doanh thật. Banking được kiểm tra bằng event simulator có xác thực trên QA TEST.
- **Partial:** xử lý khiếu nại/voucher/module của thành viên khác không thuộc thay đổi này; không tạo module thay thế.

## Minh chứng và source

Ảnh thực tế riêng tư tại thư mục `HasakiSocialInbox/cod-five-roles-20261204/production-browser` trong LOCALAPPDATA: dialog COD đúng đơn, sidebar năm bộ phận, Order của Sale, view Deal có giá trị cơ hội. QA có 19 ảnh riêng. Không dùng preview thay ảnh runtime và không copy ảnh có dữ liệu khách vào Git.

Danh sách source: [COD_FIVE_ROLES_FILES.txt](COD_FIVE_ROLES_FILES.txt). Hướng dẫn: [COD_FIVE_ROLES_GUIDE.md](COD_FIVE_ROLES_GUIDE.md). Git chưa stage/commit/push; các thay đổi local trước task được giữ nguyên.
