# Messenger → COD / Banking → giao nhận

Ngày cập nhật: 03/12/2026. Sale phụ trách hội thoại; Marketing xem Tracking tổng hợp. Giữ nguyên DEMO + LIVE DIRECT, branding chung và Technical Contract A4.8.

## Tiếp nhận và thông tin khách

1. Khách gửi tin mới; webhook hợp lệ lưu HSK Message Log và tìm hội thoại theo kênh + Page + Facebook User ID. Không dùng tên, số điện thoại hoặc email để tự ghép khách.
2. Tự tái sử dụng Lead/Deal đang mở phù hợp hoặc tạo Lead nguồn Facebook và phân công Sale khả dụng. Không cần điện thoại/email/địa chỉ lúc này. Tên và avatar lấy từ hồ sơ Facebook đã được API cho phép; trong lúc chờ API, UI ghi rõ đang chờ tên.
3. Sale mở CRM → Messenger → hội thoại → **Thông tin khách hàng → Chỉnh sửa**. Nhập họ tên khách, điện thoại/email nếu có, người nhận và địa chỉ. **Lưu thông tin** cập nhật Lead và các hồ sơ đã liên kết; không tự ghép Contact của người khác.
4. Tên Facebook/PSID được giữ riêng với tên CRM. Thay tên Lead không thay PSID. Người mua và người nhận là hai trường độc lập.
5. Nếu cần báo giá trước khi khách đồng ý mua: chọn sản phẩm, bấm **Báo giá**, đánh dấu đã xác nhận danh tính rồi xem/lưu báo giá và **Xem PDF**. Hệ thống tạo Contact/Deal qua conversion chuẩn nếu chưa có, không tự tạo Order/Payment; điện thoại/email/địa chỉ chưa bắt buộc. Không bấm **Gửi báo giá Messenger** trong lúc chỉ tập nội bộ.
6. **Thêm sản phẩm → Thêm vào đơn → Đóng → Xác nhận chốt đơn**. Dialog điền sẵn thông tin đã lưu, cho sửa người nhận/địa chỉ/phí vận chuyển; email không bắt buộc. **Kiểm tra thông tin và sản phẩm**, xác nhận khách đồng ý mua, rồi xác nhận tạo đơn.
7. Một transaction tạo/cập nhật Contact, Address, native Lead conversion/Deal, Order/Item và Pending Payment. Giá từ CRM Product; giảm giá hiện theo cơ chế định giá có sẵn (0), không tự tạo chính sách giảm giá. Bấm lại không tạo thêm đơn cho cùng lượt Lead.

## Hai nhánh

| Bước | COD | Banking |
|---|---|---|
| Sale chốt đơn | Chọn COD; Payment Pending | Chọn Banking; Payment Pending, chờ đủ tiền |
| Thông báo sau commit | Xác nhận + PDF, email nếu SMTP có cấu hình | Xác nhận + PDF có QR TEST + ảnh QR TEST, email nếu SMTP có cấu hình |
| Kho | Nhận native assignment và một công việc ngay | Không thấy/nhận đơn hoặc công việc khi còn thiếu tiền |
| Xác nhận tiền | Thu ngân/Quản lý đối soát COD theo quyền hiện có | Chỉ qua processor sự kiện đã xác thực; không sửa Paid thủ công |
| Thực hành | Không giao hàng/thu tiền thật | Administrator mở `/hasaki-payment-simulator`, chọn đúng đơn Banking TEST; thử thiếu, trùng, sai mã, thất bại, đủ tiền |
| Giao nhận | Kho mở Đơn hàng, **Xác nhận đơn**, **Cập nhật trạng thái**, **Ghi nhận kết quả giao hàng** | Tương tự, chỉ sau khi đã thu đủ và tự bàn giao |
| Hoàn tất | Giao thành công + thu đủ mới Completed/Won | Đã đủ tiền + giao thành công mới Completed/Won |
| Sau mua | Đúng một công việc chăm sóc; Tracking theo scope | Tương tự |

QR chỉ là mẫu TEST, không có tài khoản ngân hàng nhận tiền và không dùng chuyển tiền thật. Simulator chỉ Administrator khi operator bật cờ thực hành và chỉ nhận đơn có bản ghi CheckoutOrder TEST của luồng mới; không xác nhận đơn thật/frozen dataset. Chưa có webhook ngân hàng công khai. Provider tương lai phải xác thực chữ ký/nguồn và map contract trước khi gọi processor nội bộ.

## Thông báo và phạm vi

Thông báo chỉ enqueue sau commit, lưu trạng thái thực tế. **Chưa cấu hình SMTP** không có nghĩa đã gửi email. **Chưa rõ kết quả** hoặc Pending không được tự gửi lại. Chỉ lỗi xác định/SMTP chưa cấu hình có nút **Thử lại** (tối đa 5 lần) sau khi đã sửa nguyên nhân. Theo dõi trạng thái trong thẻ **Thông báo đơn hàng**.

Thông tin khách thật vẫn chỉ nằm trên database local; không đưa PSID, hội thoại, token, secret hoặc backup vào Git. TEST không được cộng vào doanh thu scope business. Marketing giữ dashboard tổng hợp theo quyền hiện có.

## Cấu hình và kiểm thử

Xem `CONFIGURATION.md` (cùng thư mục). Installer site DEMO mới do mình quản lý bật Sales-led, luồng mới và simulator nếu các khóa chưa tồn tại; không ghi đè giá trị 0 do operator đặt. Site cũ cần backup, đồng bộ App, migrate/build, kiểm thử độc lập rồi mới bật cờ. Không bật demo transport hoặc thay token LIVE để kiểm thử.

Công cụ nghiệm thu: `apps/hasaki_social_inbox/scripts/test_sales_flow_acceptance.py` chỉ chạy trên site độc lập có marker DEMO, không chạy `crm.localhost`. Cần khai báo HSK_TEST_SITE/CONTAINER/BENCH/BASE_URL của môi trường riêng và `--output` ở thư mục private ngoài Git. Script tạo bốn hội thoại TEST duy nhất và lưu manifest; không reset dataset nền.

Thông tin khách có thể tiếp tục sửa sau conversion trong Messenger; chỉ các trường liên hệ được đồng bộ. Thông tin người nhận trên đơn đã tạo là snapshot giao nhận: dùng thao tác cập nhật giao nhận của đơn nếu cần sửa, không suy diễn đổi tên Lead sẽ viết lại chứng từ cũ.

Không dùng SQL reset chung hoặc restore đè database. Reset hội thoại Facebook Nhi là thao tác bảo trì một lần theo manifest private đã kiểm tra quyền sở hữu, không là chức năng xóa khách hàng đại trà.
