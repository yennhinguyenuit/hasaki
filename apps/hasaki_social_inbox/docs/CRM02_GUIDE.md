> **Cập nhật 28/11/2026:** Zalo đã được gỡ theo yêu cầu chủ site. App hiện chỉ dùng Messenger. [Báo cáo gỡ Zalo](ZALO_REMOVAL_REPORT.md). Các kết quả Zalo bên dưới là lịch sử trước khi gỡ.

# CRM02 trong Messenger và Zalo OA

Mở CRM → launcher Messenger. Meta giữ Development: thử bằng tài khoản
Administrator/Developer/Tester của Meta App. CRM vẫn cần user/role riêng; không mở
CRM cho khách hoặc tắt xác minh chữ ký. Zalo đã được gỡ theo yêu cầu chủ site.

1. Chọn đúng Demo/Live, mở hội thoại. Quản lý phân công; nhân viên chỉ đọc hội thoại
   được giao. Lưu Contact/Lead/Deal đã xác minh ở phần liên kết CRM.
2. Tạo Lead từ thông tin khách cung cấp. Mặc định chọn người Available nằm trong
   Assignment Rule Lead hiện có. Hiện mọi Availability trống: không coi là Available.
   Quản lý có thể nhập User ID để phân công thủ công; không sửa rule chung.
3. Ghi nhu cầu/loại da có sự đồng ý vào lịch sử tư vấn. Tạo lịch liên hệ CRM Task
   nếu chưa phản hồi; khi đóng không đạt chọn lý do native bắt buộc.
4. Xác minh Contact, đánh dấu xác nhận danh tính, dùng chuyển Lead thành Deal.
   Controller native đặt Lead Qualified + converted=1; không ép sang tên Converted.
5. Tìm CRM Product, đọc lợi ích/cách dùng, soạn tư vấn để duyệt rồi gửi. Thêm giỏ,
   xem trước báo giá, lưu báo giá vào Deal, tải PDF báo giá hoặc gửi báo giá text
   qua kênh. Lịch sử tin giữ tham chiếu phiên bản PDF để nhân viên xem lại.
6. Chuyển Deal Negotiation/Ready to Close khi phù hợp. Xem trước đơn riêng gồm phí
   giao hàng; xác nhận tạo Manual Order. Có thể chủ động tạo Payment Pending.
   Không đặt Paid hoặc paid_at nếu chưa có nghiệp vụ thu tiền hợp lệ.
7. Tải/gửi PDF xác nhận đơn qua Messenger. Phải có inbound trong 24h, token còn hạn,
   quyền gửi và Page khớp. Pending không xác định phải đối soát, không tự gửi lại.
8. Chọn đơn thuộc hội thoại để xem lại/tải chứng từ. Theo dõi trạng thái hợp lệ
   Pending → Processing → Shipping → Completed; Cancellation theo controller.
   Deal Cho giao hang/Won là thao tác riêng, không tự suy ra thanh toán.
9. Tạo lịch aftercare, hoàn tất sau khi liên hệ. Email xác nhận hiện chỉ preview vì
   site mute_emails=1; không bật SMTP hoặc gửi mail giả trong nghiệm thu.

Demo không ghi CRM business records. Regression browser có fixture Live giả lập,
không provider và xóa chính xác sau test; khác với việc tuyên bố Zalo thật hoạt động.
Nhật ký toàn bộ tin có tại HSK Message Log; màn hình hiển thị 500 tin gần nhất.
Socket hiện Failed vì hostname nội bộ; giao diện tự đồng bộ gần realtime mỗi 2 giây.

## Bộ TEST thật được phép giữ để nghiệm thu

- Contact: TEST - DEMO HSK LIVE 2811 Khach gia lap; email thuộc miền example, không số điện thoại thật.
- Lead: CRM-LEAD-2026-00153; Deal: CRM-DEAL-2026-00039.
- Báo giá: hsk-17a93a0c8046a33b263a5893d9594ff465e81659d3de2109.
- Order: HSK-ORD-2026-02499; Payment: HSK-PAY-2026-02500.
- Tổng 314.000 VND, Order Pending, Payment Pending, không paid_at.
- Báo giá text và PDF xác nhận đã gửi vào hội thoại của chủ App; chủ App xác nhận
  mở PDF trên điện thoại, nhãn TEST – DEMO/mã đơn/tổng tiền đúng.

[Mở Order](http://crm.localhost:8000/app/hsk-order/HSK-ORD-2026-02499) ·
[Mở Payment](http://crm.localhost:8000/app/hsk-payment/HSK-PAY-2026-02500) ·
[Mở Lead](http://crm.localhost:8000/crm/leads/CRM-LEAD-2026-00153) ·
[Mở Deal](http://crm.localhost:8000/crm/deals/CRM-DEAL-2026-00039).

Không dọn bộ này lúc triển khai. Sổ private ghi record IDs, khóa gửi, các field liên
kết ban đầu và bằng chứng để dọn sau nghiệm thu. Xem danh sách chỉ đọc:

```sh
bench --site crm.localhost execute hasaki_social_inbox.controlled_test.plan
```

Khi được phép dọn: backup mới, đối chiếu plan/private manifest, kiểm tra không có
giao dịch phát sinh thêm hoặc Paid, gỡ đúng liên kết TEST, xử lý Payment trước Order,
Deal/Lead/Contact và các child/log thuộc TEST. Giữ hội thoại gốc, tin thử trước đó,
không xóa hàng loạt theo chữ TEST hoặc reset sequence. Không full-restore database.
Chứng từ đã gửi đến Messenger không được tự coi là đã thu hồi khi xóa CRM.
