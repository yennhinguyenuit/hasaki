# Social Commerce — Data Dictionary

Áp dụng cho `hasaki_social_inbox`, Frappe 15 / CRM 1.92, Graph v27.0. Không thêm DocType, Custom Field, trạng thái hoặc đổi schema/controller A4.8.

## Nguồn dữ liệu

| Nghiệp vụ | Nguồn có sẵn | Quy tắc |
|---|---|---|
| Hội thoại / tin nhắn | HSK Social Conversation / HSK Message Log | Page + PSID xác định hội thoại; MID / khóa idempotency hợp nhất retry và echo |
| Sự kiện | HSK Messenger Event | Ledger kỹ thuật, Applied/Pending/Ignored; không biến read/reaction/postback thành tin nhắn hay Lead |
| Danh tính khách | Contact, CRM Lead, CRM Deal | Nhân viên xác minh và liên kết rõ ràng; không ghép theo tên Facebook |
| Sản phẩm / giá | CRM Product | Giá do server đọc và ký preview; không đưa giá vốn vào frontend |
| Đơn / sản phẩm / trạng thái | HSK Order, HSK Order Item, HSK Order Status History | Dùng controller hiện hành; chuyển trạng thái theo workflow, độc lập thanh toán |
| Thanh toán | HSK Payment | `order`, `amount`, `payment_method`, `status`, `transaction_id`, `paid_at`, `payment_proof`, `payment_integration_key` giữ nguyên |
| Tệp CRM | File, is_private=1 | Gắn đúng Message Log; kiểm tra Conversation ACL khi tải; không tạo URL công khai |

## Metadata trên Comment có chữ ký

Subject `HSK Social Payment <kind>`, reference `HSK Order`. Tên xác định `hsk-pay-<hash(kind,key)>`. Nội dung JSON được escape trong `<pre>`, ký HMAC bằng site key, ràng buộc `order`, `record_kind` và `record_key` cùng tên ledger. Request/Confirmation đã tạo trước bước siết binding vẫn đọc được nhờ Order và request_id đã nằm trong chữ ký, không sửa hoặc ký lại dữ liệu cũ. API kiểm tra reference và chữ ký; nhân viên không thể sửa JSON để tạo xác nhận hợp lệ.

| Kind | Trường chính | Ý nghĩa |
|---|---|---|
| Request | request_id, conversation, order, payment, method, amount, reference, mode, created_by/at | Snapshot yêu cầu; gửi lại cùng request không tạo Payment khác |
| Proof | payment, message, conversation, linked_by/at, state | Chỉ tham chiếu ảnh inbound của đúng hội thoại, state `Needs reconciliation`; không đổi status Payment |
| Confirmation | request_id, conversation, order, payment, receipt, amount, method, transaction_id, paid_at, note, confirmed_by/at, remaining, is_test | Bằng chứng người đối chiếu, số tiền và số dư tại thời điểm xác nhận |
| Shipping | conversation, shipping_address, shipping_method, shipping_note, updated_by/at, version | Snapshot địa chỉ cho riêng đơn; giữ lịch sử revision; không sửa Contact/Address chung |

`Proof` là trường tương đương payment_proof trong phạm vi Social: giữ Message ID có ảnh, không sao chép URL CDN hết hạn vào Attach. Ảnh nhận được vẫn hiển thị từ payload Meta đã lọc. Không OCR, không suy luận giao dịch thành công từ ảnh.

## Quy tắc thanh toán

- COD: tạo yêu cầu ghi phương thức, Payment vẫn Pending. Chỉ quản lý có quyền ghi Order/Payment và xác nhận đã đối chiếu mới ghi Paid. API không đặt lệnh thu tiền/giao hàng.
- QR: mặc định TEST – DEMO. PNG được dựng cục bộ từ PyQRCode + Pillow có sẵn trong Frappe. Payload `HASAKI_TEST_DEMO|...|NO_REAL_PAYMENT`, không phải VietQR/EMV ngân hàng và không thể chuyển tiền. QR TEST chỉ dùng đơn TEST.
- Live bank transfer chưa bật: API từ chối cấu hình mode Live và đối chiếu chuyển khoản thật. Cần phê duyệt riêng và triển khai cấu hình ngân hàng hợp lệ trước khi mở.
- Thu đủ: cập nhật đúng Payment Pending hiện có. Thu một phần: giảm Pending thành số dư và thêm Payment Paid riêng có khóa `social:receipt:<request_id>`. Tổng reservation + receipt không vượt giá trị đơn.
- Controller A4.8 tự tổng hợp `HSK Order.payment_status`; còn dư thì Pending, đủ thì Paid. Không tự Completed Order hoặc Won Deal.
- Khóa theo giao dịch và transaction boundary serialize. Kiểm tra transaction_id trùng toàn hệ thống, request_id dùng lại khác nội dung, thời điểm tương lai/trước đơn, NaN/âm/0 và overpayment.
- Refund/PartiallyRefunded: ngừng thu tiếp để đối soát. Chưa tự thực hiện hoàn tiền hoặc suy ra net cash khi thiếu ledger.
- TEST yêu cầu mã giao dịch `TEST-...`, phiếu có nhãn TEST – DEMO. Không reset naming series sau test.

## Cấu hình riêng

`sites/<site>/private/hasaki_social_bank.json`: bank, account_number, account_holder, enabled, mode=Demo, updated_by/at. Quyền quản lý, ghi atomic 0600; không nằm trong source/fixtures/Git. Không dùng tài khoản ngân hàng Hasaki thật. Settings Messenger tiếp tục mã hóa riêng; không đổi Verify Token.

## Quyền và phạm vi

Conversation ACL hiện có tiếp tục giới hạn nhân viên theo phân công; Link Order kiểm tra Contact và prefix `social:messenger:<conversation>:`. Đơn WooCommerce/dataset được xem qua projection có quyền, không dùng API Social để thu hoặc đổi liên kết.

Các endpoint đối chiếu/cấu hình yêu cầu Administrator, System Manager hoặc Sales Manager; vẫn kiểm tra quyền DocType. Quyền ghi HSK Payment trực tiếp trong Desk giữ theo Technical Contract chung, không bị sửa bởi App này. Nếu nhóm muốn chặn ghi Paid ngoài Social ở toàn hệ thống, cần đánh giá riêng controller/permission chung.

## KPI

- 9 KPI chính giữ bố cục 5 + 4. Hội thoại mới/chưa đọc, Deal, giá trị đơn, tiền thu, số dư và đơn Paid/Pending nằm phần chi tiết.
- Tiền thu: tổng Payment Paid theo paid_at trong kỳ, phạm vi Order của hội thoại, loại Cancelled. Không xem Pending là tiền thu.
- Số dư: giá trị đơn đặt trong kỳ trừ tổng Paid hiện tại; không hiển thị số suy đoán nếu có hoàn tiền thiếu ledger.
- Product consultation: Message Log Outbound chứa Product Card, trạng thái Sent/Delivered/Read trong kỳ; đếm sản phẩm rõ ràng, không đọc hiểu văn bản để suy ra nhu cầu.
- Funnel dùng cùng cohort hội thoại có creation trong kỳ, các bước nối tiếp Lead → Deal → Order → Paid trước cuối kỳ. Đơn đi thẳng từ Contact không được trộn vào nhánh Lead→Deal. Liên kết là snapshot hiện tại; chưa có lịch sử relink để tái dựng quá khứ tuyệt đối.
- Agent: Lead/Deal/Order theo owner có bằng chứng; tiền thu chỉ quy cho confirmed_by trong ledger ký. Không gán toàn lịch sử cho assignee hiện tại.
- TEST và Demo bị loại khỏi scope business mặc định. Xem chi tiết định nghĩa trả về trong `tracking.dashboard.formulas` và tài liệu KPI.
- Page Engagement riêng với Messenger. Chỉ snapshot tối đa 10 bài mới nhất nếu API cho phép; không lấy reaction Messenger làm like bài viết. Reach/impressions Not Available khi chưa có read_insights.
