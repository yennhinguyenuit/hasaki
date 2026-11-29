> Hướng dẫn cập nhật 2026-11-29: xem [Social Commerce API](SOCIAL_COMMERCE_API_CONTRACT.md), [Data Dictionary và KPI](SOCIAL_COMMERCE_DATA_DICTIONARY.md), [CRM02 Payment Guide](CRM02_PAYMENT_GUIDE.md). Nội dung bên dưới mô tả phiên bản trước vòng bổ sung thanh toán/funnel cohort.

# Sử dụng Messenger và CRM02 trong CRM

Đăng nhập CRM bằng User có Role được nhóm cấp. Mở Social → Messenger. Tên và ảnh
Facebook không đồng nghĩa danh tính Contact đã xác minh; panel ghi riêng tên CRM
và tên nhân viên đặt. Không tự ghép hồ sơ vì tên giống nhau.

1. Chọn hội thoại, tìm tên/nội dung/email/điện thoại hoặc lọc chưa đọc, xử lý,
   phụ trách. Tin tự cập nhật mỗi 2 giây; bản nháp và giỏ không bị reset khi poll.
2. Nhắn và ghi chú ngay cả khi chưa có Lead/Contact. Nút sửa tên Facebook cho phép
   đồng bộ lại (giới hạn một phút/lần) hoặc đặt alias; không sửa tên hồ sơ CRM.
3. **Liên kết khách hàng**: xác minh với khách rồi tìm Contact/Lead đã có hoặc chủ
   động tạo Lead, Contact, cả hai. Khách hỏi đơn cũ chỉ cần liên kết Contact; không
   bắt tạo Lead/Deal mới. Lịch sử đơn cũ mở bằng quyền HSK Order hiện có.
4. **Hồ sơ & tiến trình**: chuyển Lead thành Deal theo controller CRM, cập nhật
   pipeline chung, ghi chú và lịch liên hệ. Ghi chú trước chuyển đổi vẫn hiển thị.
   Nhân viên Available chưa được cấu hình thì auto-assignment có thể bị từ chối;
   manager chọn người phụ trách hợp lệ, không chỉnh Role/rule để ép kiểm thử Passed.
5. Chọn CRM Product, xem thông tin, soạn tư vấn hoặc gửi Product Card. Nút gửi thật
   cần token/quyền/cửa sổ Messenger hợp lệ. Không gửi nội dung nếu chưa được phép.
6. Thêm sản phẩm vào giỏ, sửa số lượng/phí vận chuyển. Báo giá cần Contact đã xác
   minh và Deal; giá lấy từ server, snapshot được ký và lưu vào Deal.
7. Tạo đơn: cần Contact và Lead đã xác minh, xem trước giá rồi xác nhận. Order và
   Payment Pending lưu cùng giao dịch; giữ liên kết Deal nếu có. Không tự thu tiền
   hoặc phát sinh giao vận. Discount hiện dùng nghiệp vụ backend sẵn có, chưa có
   giao diện tự nhập chiết khấu tùy ý.
8. Xem/tải báo giá và phiếu xác nhận PDF bằng phiên đăng nhập. Gửi chứng từ chỉ khi
   chủ động xác nhận. Ảnh/PDF tải lên được lưu private, tối đa 10 MB; không nhận
   HTML/SVG/executable. Pending do timeout cần đối soát trước khi tạo yêu cầu mới.
9. Orders → mã đơn để theo dõi trạng thái theo controller A4.8. Thanh toán độc lập
   với giao hàng; giao diện không ép COD phải Paid trước Shipping. Đơn A4.8 cũ vẫn
   mở readonly trong workspace hoặc Desk, không gán sang hội thoại mới.
10. Social → Tracking dùng dữ liệu thật; mặc định không cộng TEST vào nghiệp vụ.
    Xem tooltip và [định nghĩa KPI](SOCIAL_KPI_DEFINITIONS.md) trước khi so sánh số.

Order schema hiện không có snapshot địa chỉ, đơn vị hoặc phương thức vận chuyển.
UI báo chưa có thông tin, không tự lấy địa chỉ của khách khác hoặc dựng COD giả.
Thiết kế thêm nghiệp vụ này cần yêu cầu riêng về schema; đợt này giữ nguyên schema.

WebSocket của môi trường hiện tại chưa được xác nhận hoạt động; polling là cơ chế
cập nhật đã kiểm thử. App Meta giữ Development: chỉ tài khoản có App role phù hợp;
App Review/Publish không cản việc phát triển hoặc kiểm thử CRM local.

Đơn nghiệm thu HSK LIVE TEST 2811 trước đây được giữ trong ledger private để chủ
site nghiệm thu/dọn riêng. Không sửa nhãn TEST – DEMO trên chứng từ của bộ thử.
Script browser tạo bộ tạm khác và dọn chính xác trong finally, không dùng khách thật.
