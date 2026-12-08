# CRM02 — tự động hóa và quyết định của nhân viên

Bản refactor opt-in, kiểm thử độc lập trước production. Giữ nguyên enum và Technical Contract A4.8.

| Bước | Nhân viên quyết định | Hệ thống tự thực hiện |
|---|---|---|
| Webhook | Không nhập lại tin nhắn | Kiểm tra signature, lưu inbound một lần theo Page/PSID/message ID; tìm/tạo Conversation không đòi CRM link |
| Nhận diện tư vấn | Marketing kiểm tra yêu cầu trong hàng chờ | Job chỉ xử lý inbound hợp lệ đã lưu; tạo một Lead cho yêu cầu mới, tên Facebook nếu có; không bịa email/phone, không gộp theo tên |
| Tiếp nhận | Marketing bấm **Tiếp nhận và phân công CSKH** | Xác nhận kênh thành công trước native Assignment Rule; Available CSKH, native ToDo ghi owner; thiếu người/ack thất bại thì queue |
| Tư vấn | CSKH nhắn hoặc ghi nhận cuộc gọi thực sự đã làm | Gửi thành công mới mở timer; phản hồi thật đóng việc chờ và cập nhật Contacted |
| Khách im lặng | CSKH thực hiện liên hệ lại thực tế | Scheduler mở đúng một Follow-up/cycle; hết lượt và vẫn im lặng → Nurture, không Lost |
| Hồ sơ da | CSKH hỏi consent | Chỉ lưu khi đồng ý; không đồng ý vẫn tiếp tục tư vấn |
| Đủ điều kiện | CSKH xác nhận danh tính và nhu cầu | Tìm Contact theo thông tin đã xác minh, không theo tên; tạo Contact nếu cần; native chuyển Deal; giữ hồ sơ da và chuyển Sales |
| Báo giá | Sales chọn sản phẩm/số lượng và lưu báo giá | Giá từ CRM Product, đồng bộ Deal; giữ từng revision và PDF |
| Chốt đơn | Sales xác nhận khách đồng ý và thông tin đúng | Khóa conversation/Deal; tái sử dụng signed Sale; tạo một Order/Items và Pending Payment; giao việc Kho và Quản lý |
| Giao nhận | Kho xác nhận/chuyển đang giao/ghi kết quả | Kiểm tra assignment, transition và optimistic version; lưu lịch sử; không tự nhận đã thu tiền |
| Đối soát | Quản lý xác nhận tiền thực nhận, thời gian, mã đối soát | Chống mã trùng/thu vượt số dư, hỗ trợ từng phần; ảnh chuyển khoản không tự đổi Paid |
| Hoàn tất | Không có thao tác ép Won/Completed | Chỉ khi Delivered và đủ Paid mới Completed/Won; đúng cả hai thứ tự; một Task hậu mãi cho CSKH |
| Hậu mãi | CSKH ghi phản hồi và hoàn tất Task | Ghi kết quả, kết thúc tiến trình; khiếu nại chỉ là handoff sang Nghi |

## Bảo vệ retry và dữ liệu

Webhook/message unique keys, native assignment, signed Intake/Qualification/Sale/Fulfillment/Case/Task records
là các điểm chống trùng khác nhau. Sale dựa trên Conversation + Deal nên request ID mới cũng không tạo đơn thứ hai.
Giá master thay đổi sau báo giá yêu cầu lập lại báo giá. Sau chốt, giá trị đơn được giữ theo báo giá.
Không dùng chuyển trạng thái Lead/Deal trực tiếp để chứng minh khách đã đồng ý mua.

Job hàng chờ chỉ đọc signed CRM02 Case; không tuyển lại 32 email Leads cũ, không enroll lại giao dịch cũ.
A4.8 WordPress/WooCommerce dùng endpoint đã xác thực và giữ validation gốc; không nhận rule trạng thái riêng
của Social trên Order WooCommerce.

Hotline chỉ ghi nhật ký cuộc gọi do nhân viên xác nhận. Chưa tích hợp tổng đài thật. SMTP và LIVE Messenger
cần bằng chứng riêng; DEMO/ORM không được dùng thay cho bằng chứng nhà cung cấp.

## Timing và tiền tệ đã kiểm tra

Chỉ platform Demo dùng timer thực hành 60 giây. LIVE mặc định chờ 86400 giây, hậu mãi259200 giây; tên khách không quyết định SLA. VND→VND=1, không gọi mạng; không đổi currency của Deal cũ.
Kết quả sáu kịch bản bằng scheduler thật và kiểm tra giao dịch ở [audit cuối](CRM02_FINAL_AUDIT.md).
