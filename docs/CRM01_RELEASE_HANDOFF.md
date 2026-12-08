# Bàn giao CRM01 / Social Commerce

Trong báo cáo, CRM01 là quy trình tư vấn bán hàng. Các tên kỹ thuật `crm02`, `CRM02_*`, key `hasaki_crm02_*` giữ nguyên để tương thích với dữ liệu và migration đã có.

Phạm vi: branding Hasaki chung, Social Inbox/Messenger, Social Tracking; tự động tạo Lead và phân công Sale; tư vấn, báo giá có revision, trích xuất thông tin nhận hàng, Contact/Lead/Deal/Address; COD chuyển Kho, Banking chờ thanh toán đủ; webhook chống trùng, PNG/PDF/QR TEST; điều kiện Completed/Won và chăm sóc sau mua; năm bộ phận. Marketing chỉ aggregate Tracking, Sale chat, Kho giao nhận/thu COD, CSKH chăm sóc sau mua, Quản lý giám sát. Không khôi phục Thu ngân.

API A4.8 WordPress/WooCommerce và 5 DocType giao dịch dùng lại; dataset V1.0 1.200 Order/3.663 Item/1.200 Payment giữ frozen/idempotent. Source A4.8 đã đối chiếu từng file với App local; không chép các JSON kết quả thực thi hoặc ghi đè cả App. Các bản regression JSON trong repo là bản đã làm sạch.

Không nhận Reporting của Tường, branch QA Reporting, Zalo, BeautyMatch, LIVE TEAM hoặc OAuth. Giữ DEMO + LIVE DIRECT; credentials cấu hình riêng ngoài Git. Pipeline/Role chung được tái sử dụng, không sửa core CRM/Frappe.

## Cài đặt và cập nhật

Theo README, docs/SETUP.md, docs/CONFIGURATION.md và docs/DATASET_HANDOFF.md. Cài App thiếu rồi migrate/build theo installer có backup và kiểm tra source; không chạy seeder master/demo trên site thật. Demo flags phải bật trước migrate nếu muốn nạp dataset; patch đã đánh dấu cần dùng cơ chế retry được tài liệu hóa. Không tạo app/site để thay site hiện hữu.

## Dữ liệu và minh chứng

Chỉ đóng gói source, synthetic test fixtures và dataset chia sẻ được phép. Raw QA JSON, ảnh, browser session, credentials, log, DB và kết quả máy cá nhân không đưa vào commit. Báo cáo lịch sử giữ nguyên Passed/Failed/Partial trong nội dung; minh chứng thực thi được lưu riêng, không biến thành fixture dữ liệu nghiệp vụ.

Riêng `backups/hasaki_site_snapshot.hskenc` đã tồn tại trên main: giữ chính blob main, không giải mã/cập nhật hoặc thêm bản backup mới. `.gitignore` vẫn ngăn backup khác. Đây là artifact bàn giao có sẵn, không dùng để merge hay tự restore database và không khẳng định lịch sử backup đã được làm sạch.

Lệnh test có thể tạo dữ liệu chỉ chạy QA độc lập có marker; không dùng crm.localhost làm đích mặc định khi nghiệm thu. Messenger LIVE/SMTP/ngân hàng thật chỉ kiểm với sự cho phép và credentials hợp lệ; không coi test mock/QR TEST là kết nối thật.

Xem docs/PREPUSH_VALIDATION.md cho kết quả kiểm tra của lần chuẩn bị commit này. Chưa push hoặc merge main trước xác nhận cuối.
