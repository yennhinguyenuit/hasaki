# Social Commerce API Contract

Namespace: `/api/method/hasaki_social_inbox`. Session authentication + CSRF cho POST; không đưa App Secret/Page Token vào frontend. Response JSON theo Frappe, trừ endpoint webhook và tải binary. Không đổi API WordPress/WooCommerce/A4.8.

## API mới

| Method | Suffix | Input chính | Output / quyền |
|---|---|---|---|
| GET | payments.bank_settings | — | Bank settings riêng của site; quản lý |
| POST | payments.save_bank_settings | bank, account_number, account_holder, enabled, mode=Demo | Atomic private config; không kích hoạt Live |
| GET | payments.summary | conversation, order | total/paid/remaining, payments, requests/proofs/confirmations, can_confirm; ACL hội thoại + Order |
| POST | payments.create_request | conversation, order, method, request_id | Request ký, cập nhật phương thức Pending; không thêm Payment trùng |
| POST | payments.download_qr | conversation, order, request | PNG TEST; không JSON, không URL công khai |
| POST | payments.send_request | conversation, order, request | Message ID/status, idempotent; COD text hoặc PNG TEST qua Meta |
| POST | payments.link_proof | conversation, order, payment, message | Link ảnh inbound đúng hội thoại; Pending giữ nguyên |
| POST | payments.confirm_payment | conversation, order, payment, amount, method, transaction_id, paid_at, request_id, note, verified | Quản lý + quyền write; ledger có người/thời điểm; partial/full Paid theo controller |
| POST | payments.download_receipt | conversation, order, request | PDF có nhãn TEST khi chứng từ TEST |
| POST | payments.send_receipt | conversation, order, request | PDF private + Message Log, cùng request không gửi lại Pending/Sent |
| POST | fulfilment.save | conversation, order, address, method, note, version | Snapshot shipping ký; optimistic concurrency; chỉ Pending/Processing |
| POST | page_engagement.refresh | — | Quản trị; tối đa một Graph read mỗi 15 phút; Not Available khi bị từ chối |

`method`: COD / Bank Transfer. Request ID: 16–64 ký tự ASCII chữ/số/gạch ngang. Mã đối chiếu 6–100 ký tự hợp lệ; TEST bắt đầu `TEST-`. Backend kiểm tra Decimal hữu hạn, chính xác 2 số lẻ, số dư, thời điểm, Payment/order match, trạng thái, quyền và chống trùng mã giao dịch.

Chuyển khoản thật / QR Live chưa được kích hoạt. COD ghi nhận đối chiếu thủ công sau attestation; không khởi tạo tác vụ thu tiền. Không auto Paid từ ảnh, QR hoặc postback.

## Projection và API đã sửa

- `workspace.order_detail/order_record`: paid_total, outstanding_total, payment_confirmations, shipping_address/method/note/version; giá vốn không trả ra.
- `workspace.send_product`: metadata thương hiệu CRM Product cho card; Meta vẫn dùng send API hiện có.
- `tracking.dashboard`: số dư, paid_orders/unpaid_orders, payment_mix, funnel 5 bước cùng cohort, Deal/cash attribution và Page engagement cache. Không tự gọi Page Graph API mỗi lần render.
- `attachments.send_binary`: private payment-request metadata; khóa/reservation/idempotence hiện có giữ nguyên.
- `webhooks.messenger`: opt-in log kỹ thuật gồm trace ID, status, signature_valid, số entry/accepted, bytes, latency và site_matches. Không log query/token/raw body/PSID/nội dung/Authorization.

Webhook GET trả raw challenge HTTP 200. POST kiểm tra raw-body HMAC-SHA256 trước parse; unsupported events ACK phù hợp, không tạo Message/Lead. Chữ ký sai 403; batch/account sai từ chối; lỗi hạ tầng 503 để Meta retry. Gateway không giới hạn nhầm chỉ 3 query fields.

## Lưu ý response và retry

Frappe validation/permission giữ HTTP error chuẩn; client hiển thị thông báo và giữ draft. Binary API yêu cầu kiểm tra Content-Type. Trạng thái gửi Pending không đồng nghĩa thành công; không tạo request_id mới để retry mù. Cùng request trả lịch sử đã lưu. Mã giao dịch/phiếu xác nhận không phải tín hiệu tự giao hàng hoặc đóng Deal.

Order dùng chung từ WooCommerce/dataset không được relink hoặc thu qua API Social. Mọi read/write đi qua Conversation ACL và kiểm tra Contact/prefix đơn; UI generic order giữ quyền xem hiện hành.
