# Kiểm tra trước push — 08/12/2026

## Phạm vi và an toàn

Chuẩn bị commit local trên `nhi`; chưa push, tạo PR hoặc merge main. Luồng tư vấn bán hàng gọi CRM01 trong báo cáo; giữ nguyên namespace kỹ thuật crm02. Không nhận Reporting/branch QA Tường. Hai commit branding chung đã nằm trong ancestry. Origin đã fetch; main tại `3f3acd35f2937686b516d24bf9e3eba1e60e4b0c` là tổ tiên của source ứng viên.

Toàn bộ thay đổi tracked/untracked và cấu hình local cần bảo toàn đã được backup ngoài repository, ZIP kiểm tra CRC thành công. Các file QA bị loại khỏi commit vẫn giữ nguyên local. Không reset/stash, không ghi đè app A4.8 từ thư mục khác.

`backups/hasaki_site_snapshot.hskenc` được khôi phục tracking bằng đúng blob main `8700f0038e0231911be236f0b0cedeaf122b8b99`, 13.429.395 byte. PR không thay đổi/xóa bản bàn giao này. Không giải mã, cập nhật backup, rewrite history hoặc khẳng định nội dung backup đã được kiểm tra. Ignore tiếp tục chặn backup mới.

## Passed trong lần kiểm tra này

| Kiểm tra | Kết quả |
|---|---|
| Đối chiếu A4.8 local và repo | 124 file giống nhau; không có Python/DocType/hooks/patch runtime bị bỏ sót. Chênh lệch README và ba JSON regression đã làm sạch được giữ theo repo. 21 JSON thực thi local không nhập vào Git. |
| Kiểm tra tĩnh ứng viên | 182 Python AST, 76 JSON, 19 JavaScript `node --check`; không có lỗi cú pháp. |
| CRM01/schema, database QA độc lập | 33 test, 0 failed/error/skipped; COD, Banking partial/full/replay, intake/identity, quote revision/tổng tiền, Completed/Won, aftercare, quyền và schema. Hash 11 bảng trước/sau nhóm rollback bằng nhau. |
| A4.8 HTTP trên QA | 13 Lead + 18 WooCommerce, 31/31 passed; master business data bảo toàn theo kiểm tra hiện hữu (chỉ cho phép User.last_active). Credentials tạm và site config QA khôi phục trong finally. Bản ghi test HTTP chỉ lưu trên QA. |
| Dataset QA trước/sau A4.8 | Reconcile khớp frozen dataset; 1.200 Order, 3.663 Item, 1.200 Payment. |
| Hai wheel Custom App | Build bằng flit_core 3.12.0; kiểm tra byte của 57 file Integration và 140 file Social (Python, DocType, patches, assets/templates/dataset). |
| Dataset đóng gói | Đúng 1.200/3.663/1.200, khóa Order/Payment không trùng và Payment.order_key khớp Order.integration_key. |
| Site chính | Đối chiếu bằng SQL transaction READ ONLY; dataset khớp frozen, không có difference. Không chạy seed/migrate/test ghi DB, không đổi credentials/Meta hoặc runtime source. |
| Quét bảo mật | Quét source ứng viên và 191 blob mới trong lịch sử chưa xuất bản. Không phát hiện token nhà cung cấp, private key, email cá nhân, PSID/Page/App ID thật trong các mẫu đã kiểm tra. Credential literal là placeholder hoặc fixture tổng hợp; URL tunnel trong test là synthetic. Số dài là test order ID, SHA-256 và timestamp bound. |

Kiểm thử dùng source candidate gắn read-only trên Bench QA độc lập (Frappe 15.127.1, CRM 1.92.0). Test nghiệp vụ chặn provider I/O; A4.8 dùng HTTP loopback, không publish cổng QA. Không biến kiểm thử mock thành minh chứng Messenger thật.

## Loại khỏi commit và hạn chế

50 raw QA artifacts (JSON thực thi, ảnh, danh sách evidence máy cá nhân) giữ ngoài commit; không đưa dữ liệu QA, cookie, `.env.local`, password/token, cache/log/node_modules hoặc backup mới vào Git. Source fixture giả lập và frozen dataset được phép chia sẻ vẫn được đóng gói. Danh sách file đầy đủ trong HANDOFF_FILES.txt; backup main là ngoại lệ bảo toàn riêng đã nêu.

Quét mẫu và review không phải bảo đảm tuyệt đối không còn dữ liệu nhạy cảm; nội dung backup mã hóa có sẵn chưa giải mã/audit. Nhóm cần thống nhất xử lý lịch sử backup riêng, không xử lý bằng rewrite trong đợt này.

## Not Tested trong lần chuẩn bị commit này

- Messenger/Facebook thật hai chiều, DNS/tunnel/callback, token expiry và quyền Meta hiện tại: không gọi nhà cung cấp hoặc gửi tin thật.
- SMTP thật, webhook ngân hàng thật, giao hàng/thu tiền thật; QR và sự kiện thanh toán trong QA là giả lập.
- Cài Docker từ zero, build lại toàn bộ CRM frontend và browser acceptance: không chạy lại trong lượt này; dùng kết quả lịch sử riêng, không nâng thành Passed mới. Asset source được kiểm tra cú pháp và wheel.
- Tích hợp Reporting của Tường và khiếu nại của thành viên khác: ngoài phạm vi commit này.
- ARM64/native Windows Bench và máy thực của thành viên khác.

Không có lỗi ở các test đã chạy. Trước push cần người dùng duyệt danh sách commit/file và ngoại lệ backup lịch sử. Trước merge cần CI/reviewer theo Technical Contract; nếu main tiếp tục thay đổi phải fetch và kiểm tra lại xung đột. Không push trực tiếp main hoặc force push.
