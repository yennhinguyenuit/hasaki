# CRM02 — chuẩn hóa giao diện

Giữ CSS/branding chung của Trâm. Không sửa Frappe/CRM core. Tái sử dụng `/crm/messenger`,
`/crm/orders`, `/crm/social-tracking`, các native CRM routes và Desk DocType hiện có.

- Server trả cùng một capability projection cho boot, bootstrap và chi tiết hội thoại.
- Sidebar dùng capability; nút, tab, card và form cũng kiểm tra capability/giai đoạn/can_write.
- Marketing nhận hàng chờ và thao tác tiếp nhận; không có composer bán hàng, báo giá hoặc chốt đơn.
- CSKH có một hành động đủ điều kiện thay vì ba lần tạo Contact/Deal/bàn giao.
- Sales lập báo giá rồi **Xác nhận chốt đơn**; không nhập lại sản phẩm/giá và không có nút thu tiền.
- Kho mở Order được giao; không gọi API chi tiết hội thoại để dựng giao diện Order.
- Quản lý có đối soát; cấu hình Meta/ngân hàng kỹ thuật dành riêng quản trị viên.
- Trang chủ chỉ có liên kết đúng quyền và công việc cá nhân; các RPC dashboard tổng hợp cũng được bảo vệ.
- Onboarding kỹ thuật và simulator khách nhắn được giấu khỏi nhân viên; simulator vẫn dành riêng Administrator/System Manager.
- Tên tự nhiên cho hồ sơ mẫu là projection; metadata Demo/test, integration keys, audit và phân loại tài chính vẫn giữ.
- Facebook live ưu tiên tên/avatar do API trả; API chưa cấp tên thì ghi **Khách Messenger**, không bịa tên.

`translations/vi.csv` bổ sung 204 mục; component dùng status mapping theo ngữ cảnh. Enum, fieldname,
DocType và API contract không đổi. Riêng PDF, QR và đối soát giả lập vẫn phải giữ dấu hiệu TEST phù hợp.

## Kiểm tra

Build bundle và compile 11 Vue templates đã đạt. Login/sidebar của năm bộ phận đã kiểm tra bằng Chrome thật,
không page error trong lượt smoke hoàn tất. Chưa coi smoke là nghiệm thu mọi dialog/native page/PDF:
phải đối chiếu tiếp ảnh và các ca cuối trong báo cáo nghiệm thu. Không sử dụng ảnh preview làm bằng chứng.

## Route và quyền dữ liệu

Trang chủ Hasaki giữ đích truy cập trước khi native router redirect. Bridge đăng ký route riêng,
không sửa core; subscription route reactive giúp chọn hội thoại, mở đơn từ danh sách và chuyển
Giao hàng/Thanh toán mà không phải reload trang. Onboarding kỹ thuật bị ẩn ở cả native pages.

Kho đọc projection giao nhận của đơn được giao; native Order JSON/REST/Desk được chặn hoặc chuyển
về màn hình này. Đơn WooCommerce được giao chỉ đọc, không nhận các action riêng của CRM02.
Sales có thể tạo yêu cầu thanh toán khi đang giao hàng; thao tác chỉ đổi phương thức của Payment
Pending đúng đơn, không được sửa số tiền/trạng thái hoặc xác nhận thu tiền. QR tài chính giả lập
vẫn có nhãn TEST; biểu mẫu nghiệp vụ còn lại dùng tên tự nhiên.

Browser cuối đã chạy trực tiếp từ script portable trong repository; năm role đều đúng sidebar và
Home, chỉ sáng một menu phù hợp (Messenger khác Báo giá). Chọn hội thoại tải ngay theo route;
chọn Order từ danh sách hiển thị chi tiết, view Giao hàng/Thanh toán dùng bộ lọc riêng. Native JSON
và Desk bị chặn/chuyển hướng cho Kho. Sales có QR TEST mà không có nút đối soát. Ảnh thật giữ
private; chưa tuyên bố hoàn tất kiểm tra mọi native page/PDF hoặc mọi bản dịch.

## Nghiệm thu vòng cuối 02/12/2026

Đã chạy127 kiểm tra Chrome trên candidate và127 trên cold site, có ảnh Home/sidebar đủ năm phiên, native Create/Import và directory. Header teleport được kiểm tra theo route; sidebar/account/command palette ngoài whitelist không render.
Home hiện KPI thực theo role và cohort. Không dùng kết quả này để khẳng định đã dịch/kiểm tra mọi native dialog hoặc mọi locale. Xem audit cuối cho phạm vi và Not Tested.
