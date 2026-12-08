# COD và phân quyền năm bộ phận

Áp dụng khi `hasaki_social_sales_led=1` và `hasaki_messenger_sales_flow=1`. Đây là quy trình Messenger hiện hành; các bảng bộ phận cũ chỉ còn là tài liệu lịch sử.

| Bộ phận | Username local | Phạm vi |
|---|---|---|
| Sale | sale | Toàn bộ Messenger, hồ sơ/đơn phụ trách, báo giá, chốt đơn, đối soát COD ngoại lệ |
| Marketing | mkt | Social Tracking tổng hợp; không đọc chat hoặc chi tiết đơn |
| Kho/Vận chuyển | kho | Trang chủ, Đơn hàng, Giao hàng, Công việc; chỉ đơn đủ điều kiện được giao |
| Chăm sóc khách hàng | cskh | Hồ sơ/công việc được phân công; không thu tiền hoặc xác nhận giao nhận |
| Quản lý | quanly | Giám sát, đối soát và xử lý ngoại lệ; không thay Kho xác nhận giao hàng |

Thu ngân bị vô hiệu hóa sau khi bàn giao việc mở sang Sale phụ trách hoặc Quản lý. User/Role và tham chiếu lịch sử vẫn giữ nguyên. Không ghi mật khẩu hoặc cấu hình Meta vào Git.

## COD

1. Sale xác nhận chốt đơn COD. Tự tạo một Order, một Pending Payment có phương thức COD, xếp hàng phiếu xác nhận và bàn giao Kho.
2. Kho vào `/crm/orders`, chọn đơn được phân công. **Xác nhận đơn → Xác nhận**, rồi **Cập nhật trạng thái → Xác nhận** để chuyển Shipping.
3. Bấm **Ghi nhận kết quả giao hàng**. Dialog **Kết quả giao nhận**: chọn **Giao thành công**. Hệ thống hiển thị **COD còn phải thu** và điền sẵn **Số tiền COD đã thu**.
4. Chỉ khi đã giao và thu đủ: đánh dấu **Đã thu đủ số tiền COD**, nhập **Ghi nhận bàn giao**, đánh dấu **Đã xác nhận kết quả giao nhận**, bấm **Lưu kết quả giao nhận** một lần.
5. Cùng transaction: cập nhật Payment hiện có thành Paid, số dư 0, Delivered, Completed, Deal Won; tạo đúng một việc hậu mãi và outbox thông báo hoàn tất. Sale không cần xác nhận thanh toán lần nữa.
6. Thu thiếu/chưa thu: không đánh dấu thu đủ, nhập số thực thu (0 nếu chưa thu) và lý do. Lưu audit ngoại lệ, giữ Pending, không Completed/Won. Giao thất bại không tất toán. Sale/Quản lý tiếp tục xử lý ngoại lệ.

Request ID và khóa thu COD theo Order chống lặp; dùng cùng Request ID với payload khác bị từ chối. Kho không được sửa Payment tùy ý: quyền chỉ có trong hành động giao/thu đủ COD của đúng đơn được giao.

## Banking

Tạo Pending Payment Bank Transfer, phiếu xác nhận và QR TEST. Chưa thanh toán đủ thì không bàn giao Kho. Chỉ sự kiện thanh toán hợp lệ đủ tiền mới Paid và bàn giao Kho; giao thành công sau đó mới Completed/Won. Không dùng checkbox COD, ảnh biên lai hoặc nội dung chat để xác nhận Banking. Simulator chỉ Administrator, chỉ giao dịch TEST. QR TEST không dùng chuyển tiền.

## Tiếp tục đơn hiện tại

Đăng nhập **kho**, mở `/crm/orders/HSK-ORD-2026-02592`. Đơn đã Shipping, COD 314.000đ, Payment `HSK-PAY-2026-02593` đang Pending. Thực hiện bước 3–4 ở trên khi chủ đồ án muốn tiếp tục demo. Người triển khai không xác nhận giao/thu tiền thay chủ đồ án. Không giao hàng hoặc thu tiền thật.

## Quyền, giao diện và thông báo

Sidebar lấy whitelist backend. Sale không có nút hoặc API xác nhận giao nhận. Xem Order không yêu cầu đọc Conversation; Kho chỉ nhận projection giao nhận, không có Contact/Lead/Deal/chat. Native API trái phạm vi bị từ chối.

Tên nhân viên tự nhiên; nguồn hiển thị Messenger, giữ metadata TEST/DEMO để tách cohort/doanh thu. Tiền định dạng VNĐ. Processing/Shipping đủ điều kiện đồng bộ Deal sang enum hiện có `Cho giao hang`; Delivered + Paid mới Won. View Deal native ưu tiên tên khách, deal_value, trạng thái, phụ trách và thông tin liên hệ; không dùng Annual Revenue.

Shipping/Completed dùng outbox chống trùng. Email Queue là đang xếp hàng, không phải SMTP đã gửi thành công. Giữ cảnh báo không giao/thu tiền thật trên thông báo và chứng từ thực hành.

## Cập nhật và rollback

Tái sử dụng installer hiện hữu. Site thực hành mới chỉ tạo năm User; cập nhật giữ User, mật khẩu và lịch sử. Sau backup, đồng bộ source tương thích runtime, chạy migrate, build App, clear-cache và restart theo Bench thực tế. Không sao chép site_config hoặc credentials máy khác. Không bật toàn bộ engine refactor chỉ để sửa sidebar.

Rollback source liên quan từ backup riêng, build/clear-cache/restart. Không tự restore database. Bàn giao đã phát sinh cần bàn giao lại qua nghiệp vụ có audit.

## Kiểm thử

`tests/test_messenger_sales_flow.py`: 16 case rollback-only, chặn provider I/O, gồm COD full/partial/uncollected/failed, Banking, retry, quyền năm bộ phận và webhook dedup.

`scripts/test_sales_flow_acceptance.py`: browser và HTTP trên QA riêng, gồm dialog COD, Banking simulator, xác nhận đơn đồng thời, PDF và năm sidebar. Không tạo fixture trên crm.localhost.

Kết quả triển khai: [COD_FIVE_ROLES_ACCEPTANCE.md](COD_FIVE_ROLES_ACCEPTANCE.md).
