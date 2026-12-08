# Kết quả Sale Messenger / Marketing Tracking — 2026-12-02

Nhánh `nhi`, HEAD nền `14f2816`. Không stage, commit hoặc push. Chỉ triển khai bản vá có giới hạn trên runtime legacy; không bật toàn bộ CRM02 refactor trên site chính. Branding, schema và core giữ nguyên.

## Đã triển khai

- Xử lý lỗi chat bị chặn bởi CRM Lead/Deal liên kết mà nhân viên chưa có quyền đọc: bỏ hồ sơ không đọc được khỏi projection, không mở rộng quyền CRM để né lỗi.
- Bật `hasaki_social_sales_led=1`: Sale phụ trách chat; Marketing phụ trách aggregate Social Tracking. Kiểm tra cả quyền backend, route và navigation; guard dùng chung cho text, ảnh và PDF. Quản lý/Administrator giữ quyền giám sát.
- Hội thoại Nhi do người dùng cho phép kiểm thử được phân công Sale. Lead và Deal TEST đã liên kết được bàn giao qua owner native, giữ trạng thái; không tạo Contact/Lead/Deal/Order/Payment mới trên site chính.
- Handoff sang Kho giữ người phụ trách chat thuộc Sale. Chăm sóc sau mua định tuyến Sale; đối soát/giao nhận vẫn theo phòng ban hiện có.
- Marketing thống kê webhook đã được CRM nhận, cả hội thoại chưa liên kết, không trả nội dung, peer ID hoặc số tiền. Nguồn Messenger thật không loại nhầm hội thoại thử gửi qua Meta; platform Demo được tách riêng.
- Tắt nguồn Social Demo trên site chính, ẩn lựa chọn đã tắt; không xóa dữ liệu cũ. Không tắt hoặc chỉnh Transaction Demo Dataset.

## Kiểm thử

| Nhóm | Kết quả | Phạm vi / bằng chứng |
|---|---|---|
| CRM02 ORM hiện có | Passed, 50/50 | Site độc lập, rollback; gồm kiểm tra projection của liên kết không đọc được ở cả chế độ cũ/mới |
| Phân công mới | Passed, 2/2 kịch bản nhiều bước | Khách chưa có CRM vẫn chat/thống kê; Marketing bị chặn chat, Sale bị chặn Tracking; chống trùng; Sale intake→qualification→quote→order→Kho→đối soát→aftercare; không network |
| Installer độc lập | Passed | Đồng bộ App nguồn quản lý, migrate, build, health; không tạo lại site hoặc sửa core |
| A4.8 HTTP | Passed, 37/37 | Site độc lập bật cùng key phân công; fixture đã dọn, cấu hình hoàn nguyên đúng bytes, không còn bản ghi test |
| Trình duyệt site chính | Passed, 17 kiểm tra | Hai đăng nhập native riêng Sale/Marketing; menu, route redirect, composer, API denial, aggregate UI, ẩn Demo, không JavaScript error; không gửi tin trong browser test |
| Messenger thật | Passed cho text hai chiều | Nhận duy nhất “NHI SALE LIVE”; Sale đăng nhập native gửi đúng một phản hồi được phép, Meta báo Read; echo hợp nhất, không có bản ghi gửi trùng |
| HTTPS callback | Passed | Public GET 200, body challenge nguyên bản, không redirect; chữ ký POST đúng/sai đã kiểm tra khi khôi phục gateway |
| Credentials Meta | Passed | Ba trường mã hóa Page Token/App Secret/Verify Token trùng backup; không xoay token |
| Dataset nền | Passed | 1.200 Order, 3.663 Item, 1.200 Payment, reconcile 0 khác biệt, hook preflight Passed |
| Giao dịch cũ | Passed | Toàn bộ 1.262 Order, 3.725 Item, 1.221 Payment, 1.281 history đều hash nguyên vẹn; không thêm/xóa bản ghi |
| Contact/Product/Task | Passed | Tất cả bản ghi trước/sau không đổi |

Kiểm tra fingerprint hook lần đầu trên site độc lập đã dừng đúng cơ chế an toàn khi source CRM02 thay đổi. Đã rà soát phạm vi định tuyến và aftercare, giữ nguyên allowlist hook giao dịch, bổ sung hash social_roles.py, rồi migrate/preflight thành công. Không vô hiệu hóa guard.

## Audit thay đổi dự kiến và metadata

Backup native database/files/config, source tar đọc kiểm tra đầy đủ, SHA và baseline hash lưu riêng trước công việc. Không có restore database.

- Thêm đúng 1 inbound và 1 outbound trên site chính cho lượt Messenger thật; 30 outbound cũ được Meta cập nhật timestamp Delivered/Read theo watermark. Không đổi nội dung cũ.
- Một hội thoại đổi assignee sang Sale, status Open, watermark, last_message_at và comment bàn giao. Hai User đổi last_login do các đăng nhập kiểm thử Sale/Marketing; không quy cho thao tác của người dùng.
- Lead/Deal TEST liên kết được đổi owner qua save native theo phân công mới. Trước bước bàn giao owner, audit còn phát hiện idx của đúng hai hồ sơ liên kết thay đổi; chưa kết luận được nguồn gây idx. Không sửa giá trị để ép Passed.
- Một Communication có modified thay đổi trong lúc scheduler email hoạt động; không đổi nội dung. Audit trước đã tái hiện native inbound-email cập nhật modified khi xử lý UID lặp; lượt này chỉ ghi nhận cùng dạng thay đổi, không khẳng định cá nhân gây ra.

Phép so sánh “toàn database không thay đổi” không được ghi Passed: đây là lượt kiểm thử thật có ghi tin, bàn giao và đăng nhập. Chỉ User.last_active được loại trừ khi audit User theo chấp thuận trước; không bỏ các trường khác. Nhật ký đầy đủ và ảnh trình duyệt nằm ngoài Git trong thư mục private của site và thư mục evidence local.

## Partial / Not Tested

- Partial: truy nguyên nguồn hai biến động idx nêu trên; không có sửa hồi tố. Module khiếu nại của thành viên khác giữ kết quả audit cũ.
- Not Tested lại trong lượt này: ảnh inbound/outbound, reaction, PDF/QR LIVE và thao tác đối soát/giao hàng thật; các tính năng được giữ nguyên, không dùng kết quả mô phỏng làm minh chứng Messenger thật.
- Not Tested: khách không có role Meta App dưới Advanced Access, SMTP gửi thật, bảo đảm Quick Tunnel luôn online sau tắt máy, kiểm thử đa máy người dùng đồng thời và cài Docker hoàn toàn mới cho riêng delta này. Không tạo yêu cầu App Review hoặc token mới.

Hướng dẫn vận hành: [SOCIAL_DEPARTMENT_GUIDE.md](SOCIAL_DEPARTMENT_GUIDE.md). Callback Quick Tunnel là cấu hình runtime riêng, không hardcode vào source. Không phát tán backup, credential, PSID hoặc ảnh có khách hàng vào repository.
