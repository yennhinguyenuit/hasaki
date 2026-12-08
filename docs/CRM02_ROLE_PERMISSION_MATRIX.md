# CRM02 — quyền năm bộ phận

> Phân công mới khi `hasaki_social_sales_led=1`: Sale phụ trách toàn bộ Messenger; Marketing phụ trách Social Tracking. Xem [hướng dẫn](SOCIAL_DEPARTMENT_GUIDE.md) và [kết quả kiểm thử](SOCIAL_SALES_MARKETING_REPORT.md). Quy trình cũ bên dưới áp dụng khi key chưa bật.

Bản refactor ngày 01/12/2026 đang nghiệm thu trên Docker độc lập. `crm.localhost` chưa bật bản này.
Nguồn thực thi: `hasaki_social_inbox.business_policy`. Quyền không dựa vào username/email.
Username chỉ phục vụ đăng nhập native và tài liệu thực hành; không phải điều kiện cấp quyền.

| Chức năng | Marketing · mkt | CSKH · cskh | Kinh doanh · sale | Kho · kho | Quản lý · quanly |
|---|---|---|---|---|---|
| Hội thoại | Hàng chờ/được giao; lịch sử tiếp nhận chỉ đọc sau bàn giao | Đang phụ trách; lịch sử tư vấn chỉ đọc | Đang phụ trách; lịch sử bán hàng chỉ đọc | Không | Giám sát |
| Khách hàng tiềm năng | Tiếp nhận, bổ sung trong phạm vi hiện tại | Hồ sơ phụ trách, Follow-up, đánh giá nhu cầu | Chỉ dữ liệu liên kết cần cho luồng bán; không menu quản lý Lead | Không | Có |
| Liên hệ | Không quản lý | Liên quan tư vấn | Liên quan Deal | Chỉ snapshot người nhận trên Order | Có |
| Hồ sơ da | Không | Có consent, hồ sơ phụ trách | Không | Không | Có |
| Sản phẩm | Không | Xem danh mục và trong hội thoại | Xem giá master; không sửa master | Tên/SKU/số lượng trong đơn được giao | Xem |
| Báo giá/chốt đơn | Không | Xác nhận đủ điều kiện, không lập báo giá | Báo giá có revision; chốt đơn rõ ràng | Không | Có, theo validation |
| Giao nhận | Không | Xem đơn liên quan | Theo dõi, bàn giao Kho | Đơn được phân công; chỉ thao tác giao nhận | Có |
| Đối soát | Không | Không | Gửi yêu cầu; không xác nhận thu tiền | Không | Nhập số tiền thực nhận và mã đối soát |
| Completed/Won | Không | Không ép trạng thái | Không ép trạng thái | Không ép trạng thái | Không bỏ qua điều kiện |
| Theo dõi hiệu quả/tài chính tổng hợp | Không | Không | Không | Không | Có |
| Meta/bank/cấu hình kỹ thuật | Không | Không | Không | Không | Không; Administrator/System Manager riêng |
| Công việc | Của mình | Của mình | Của mình | Của mình | Giám sát |

Năm nhóm Role hiện có được tái sử dụng: HSK CRM02 Marketing, CSKH Hasaki, Sales User,
HSK CRM02 Warehouse, Sales Manager. Không xóa Role mặc định hoặc Role của module khác.
Thu ngân chỉ bị vô hiệu hóa sau preflight/bàn giao toàn bộ việc đang mở. Lịch sử User/Role giữ nguyên.

## Thực thi ở các lớp

- `permissions.py`: phạm vi Conversation/Message; hội thoại chưa liên kết CRM vẫn hiện.
- `business_policy.py`: capability, native controller permission, permission query conditions và DocShare validation.
- `workspace.py`: bỏ CRM link ngoài quyền trước khi trả payload; Kho nhận projection giao nhận riêng.
- `business_dashboard.py`: chặn cả RPC dashboard native, không chỉ ẩn menu.
- Native Role Permission/hierarchy/Assignment Rule/ToDo vẫn được dùng. Automation có phạm vi nghiệp vụ và audit riêng.
- Native write shares của nhân viên CRM02 được bỏ quyền write/share/submit để không giữ quyền sửa sau bàn giao.
  Controller hiện tại quyết định quyền sửa. Migration chỉ chuẩn hóa shares của hồ sơ CRM02 liên quan.
- A4.8 endpoint đã xác thực được ủy quyền về native permission theo HTTP path thực của server;
  REST save không thể tự nhận phạm vi này bằng dữ liệu request.

Không dùng `ignore_permissions` để cho Marketing đọc Lead lạ. Khi Lead lạ liên kết vào hội thoại có quyền,
Messenger vẫn mở; tên/mã hồ sơ bị loại khỏi projection nếu người dùng không có quyền đọc.

## Sidebar thực tế đã kiểm tra

| Bộ phận | Menu |
|---|---|
| Marketing | Trang chủ, Messenger, Khách hàng tiềm năng, Công việc |
| CSKH | Trang chủ, Messenger, Khách hàng tiềm năng, Liên hệ, Hồ sơ da, Sản phẩm, Đơn hàng, Công việc |
| Kinh doanh | Trang chủ, Messenger, Liên hệ, Cơ hội bán hàng, Sản phẩm, Báo giá, Đơn hàng, Công việc |
| Kho | Trang chủ, Đơn hàng, Giao hàng, Công việc |
| Quản lý | Trang chủ, Messenger, Khách hàng tiềm năng, Liên hệ, Cơ hội bán hàng, Hồ sơ da, Sản phẩm, Báo giá, Đơn hàng, Giao hàng, Thanh toán, Công việc, Theo dõi hiệu quả, Báo cáo |

Ảnh browser thật giữ trong thư mục bằng chứng private; kết quả tổng hợp ở báo cáo nghiệm thu.

## Hồ sơ native và thu hồi quyền

Lead từ Email/Hotline không có Social Conversation vẫn sử dụng owner, native conversion và
quan hệ CRM Contacts của Deal. Không áp điều kiện đủ-điều-kiện CRM02 lên Lead chưa được enroll.
Marketing sau bàn giao chỉ giữ lịch sử tiếp nhận; không tiếp tục đọc Lead hoặc tin tư vấn về sau.
CSKH giữ quyền đọc hồ sơ liên quan, mất quyền sửa Deal đã giao Sales. Bàn giao hậu mãi không đổi
Sales Deal owner. Các DocShare cũ được xử lý để không khôi phục write ngoài phạm vi controller.

Quyền tạo yêu cầu thanh toán Sales là phạm vi server tạm thời, chỉ handler được phép thiết lập;
không nhận từ doc.flags/client. Thao tác đối soát vẫn yêu cầu Quản lý. Quản lý không được mở Meta
Settings, bank configuration hoặc simulator, trừ khi được cấp Role kỹ thuật riêng.

Tìm kiếm toàn cục native được lọc read theo từng document trước khi trả nội dung index.
Đối với Kho, không trả raw index Order/Payment; dùng tìm kiếm của màn hình giao nhận có scope.
Trang chủ nghiệp vụ ở `/crm/workspace`; truy cập `/crm/` được đưa tới đó trước khi native SPA
khởi tạo, để Kho không phát sinh request Lead/Deal của trang mặc định.


Cập nhật audit cuối: sidebar native được thay render từ capability server, không chỉ CSS; account menu kỹ thuật
và command palette chưa lọc theo module không render cho nhân viên. Header native được teleport, vì vậy adapter
nút lấy ngữ cảnh từ router. CSKH không tạo Lead trực tiếp; Sales không tạo Deal trực tiếp; Kho không tạo Task tùy ý.
Create/Convert/Export và các options tương ứng vẫn được kiểm tra backend độc lập.

Liên kết Conversation không tự cấp quyền Lead/Deal/Contact. Owner/assignment và quan hệ native CRM Contacts→Deal→Lead
là căn cứ. Foreign link được bỏ khỏi projection; Contact PQC dùng cùng quy tắc với document permission.
Sản phẩm và Hồ sơ da nằm tại `/crm/products` và `/crm/skin-profiles`, danh sách native có scope, chỉ đọc;
nhân viên không chuyển vào Desk đầy đủ để tránh xuất hiện workspace/cấu hình ngoài whitelist.

Audit cuối 02/12: RPC dashboard native không có cohort bị chặn cho cả Quản lý nghiệp vụ; dùng Home/Tracking có scope.
CRM Organization không nằm trong whitelist; Call Log/Note chỉ truy cập khi có quyền hồ sơ cha. Sau handoff, Contact/Deal lịch sử không giữ quyền write của Sales cũ.
