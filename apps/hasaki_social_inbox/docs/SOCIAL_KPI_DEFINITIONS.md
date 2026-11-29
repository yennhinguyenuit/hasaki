> Cập nhật logic ghi nhận 29/11/2026: [Social Tracking Data Audit](SOCIAL_TRACKING_DATA_AUDIT.md). Khách chưa liên kết CRM vẫn được thống kê; TEST được nhận diện độc lập quyền mở hồ sơ, có thêm customer_stages/conversion_rates ở API và thông báo phạm vi Meta. Giữ 9 KPI/layout. Công thức cập nhật dưới đây bổ sung định nghĩa mới; các checkpoint cũ không chứng minh toàn bộ khách Page đã được cấp webhook.

> KPI cập nhật 2026-11-29: xem [Social Commerce API](SOCIAL_COMMERCE_API_CONTRACT.md), [Data Dictionary và KPI](SOCIAL_COMMERCE_DATA_DICTIONARY.md), [CRM02 Payment Guide](CRM02_PAYMENT_GUIDE.md). Nội dung bên dưới mô tả phiên bản trước vòng bổ sung thanh toán/funnel cohort.

# Social Tracking: nguồn dữ liệu và giới hạn

Tất cả truy vấn chịu quyền đọc hiện tại. Ngày theo timezone của site, từ 00:00
ngày đầu đến trước 00:00 ngày sau ngày cuối; tối đa 366 ngày. Kỳ so sánh có cùng
độ dài ngay trước kỳ đã chọn. Bộ lọc nhân viên/trạng thái là snapshot hiện tại.
Mặc định chỉ hoạt động kinh doanh, loại Contact TEST; chọn TEST hoặc Demo riêng.

| Chỉ số | Công thức / nguồn |
|---|---|
| Tổng hội thoại | Distinct hội thoại có Message trong kỳ hoặc creation trong kỳ |
| Hội thoại mới | Conversation.creation trong kỳ |
| Chưa đọc | Hội thoại hoạt động còn inbound sau dấu đọc của User đang xem; dấu đọc Redis |
| Tin nhận | HSK Message Log Inbound theo sent_at |
| Tin gửi | Outbound Sent/Delivered/Read theo sent_at; loại Failed/Pending |
| Tương tác | Tin duy nhất hợp lệ + reaction/postback Applied của đúng Page/người nhắn; không cộng echo/retry lần nữa |
| Tỷ lệ phản hồi | Lượt yêu cầu đã có phản hồi / tổng lượt bắt đầu trong kỳ; không lấy sent/received |
| Phản hồi TB | Từ inbound đầu một lượt đến outbound hợp lệ tiếp theo; chỉ lượt đã trả lời trong kỳ |
| Lead / Deal | Hồ sơ liên kết rõ, có quyền đọc, creation trong kỳ; distinct hồ sơ |
| Đơn hàng | Khóa social của hội thoại + đúng Contact, order_date trong kỳ, loại Cancelled |
| Giá trị đơn | Tổng grand_total các đơn trên; chưa phải doanh thu hoặc tiền thu |
| Doanh thu | Đơn trên có Completed và Paid tại thời điểm xem; chưa là sổ kế toán khóa kỳ |
| Tiền thu trong kỳ | Payment Paid theo paid_at của đơn thuộc hội thoại, loại đơn Cancelled; không suy ra net refund |
| Trạng thái hội thoại | Snapshot hiện tại của các hội thoại hoạt động trong kỳ |
| Tư vấn viên | Phân công snapshot; thời gian phản hồi theo sender User CRM có bằng chứng; Lead/đơn theo owner |
| Sản phẩm | Báo giá từ snapshot Comment có chữ ký; số lượng đặt từ HSK Order Item |
| Liên kết hồ sơ | Số hội thoại hoạt động hiện có Lead/Deal/đơn không hủy; không phải cohort conversion lịch sử |

Một lượt yêu cầu gộp các inbound liên tiếp trước phản hồi tiếp theo. Tin Failed
hoặc Pending không kết thúc lượt. Lượt chưa trả lời nằm trong mẫu số, không nằm
trong thời gian trung bình. Không có mẫu trả lời thì hiển thị “—”, không dựng số 0.

Chưa có lịch sử phân công theo thời điểm nên tỷ lệ phản hồi từng tư vấn viên để
trống. Lượt tư vấn sản phẩm chưa có ledger độc lập nên để trống; Product Card được
phân loại riêng trong loại tương tác. Không dùng Page Insights, lượt thích bài viết
hoặc gán toàn bộ lịch sử cho người phụ trách hiện tại.

Giới hạn bảo vệ truy vấn: tối đa 10.000 hội thoại trong scope, 100.000 tin mỗi
chunk và 100.000 event trong kỳ; vượt giới hạn báo lỗi. Chưa stress-test giới hạn
này hoặc truy vấn lịch sử dài trong môi trường production nhiều worker.

## Bổ sung phân loại — 29/11/2026

- `new_inbound_conversations`: inbound đầu tiên trong toàn lịch sử CRM đã ghi nhận nằm trong kỳ; khác Conversation.creation.
- `unlinked_conversations`: chưa gắn cả Contact/Lead/Deal; vẫn có trong tổng hội thoại/received/interactions.
- `customer_stages`: purchased (đơn social Paid không hủy) ưu tiên trước Deal đọc được, Lead đọc được, consulting (có Contact/đã trả lời/status khác New), new còn lại. Mỗi hội thoại hoạt động đúng một nhóm; Paid không đồng nghĩa Completed/giao hàng.
- `conversion_rates`: hội thoại tạo trong kỳ là mẫu số; số có đơn hoặc đã thanh toán qua mọi luồng trước cuối kỳ là tử số. Không loại direct-order vì thiếu Lead/Deal; mẫu số rỗng null. Funnel cũ vẫn mô tả riêng chuỗi Lead→Deal.
- Scope business gồm Facebook Live chưa gắn TEST; scope test gồm Live có Contact hoặc Lead đánh dấu TEST - DEMO/TEST – DEMO. Meta role và chữ TEST trong tin không phải tag TEST. Demo là platform riêng. Tính flag TEST không phụ thuộc quyền mở chi tiết Contact, nhưng không mở rộng quyền đọc CRM.

Dashboard chỉ phản ánh webhook CRM đã nhận và quyền/bộ lọc đang chọn; không khẳng định tổng toàn Page. Xem báo cáo Data Audit cho kiểm thử thực tế và giới hạn Standard/Advanced Access.
