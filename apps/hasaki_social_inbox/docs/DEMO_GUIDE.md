> **Cập nhật 28/11/2026:** Zalo đã được gỡ theo yêu cầu chủ site. App hiện chỉ dùng Messenger. [Báo cáo gỡ Zalo](ZALO_REMOVAL_REPORT.md). Các kết quả Zalo bên dưới là lịch sử trước khi gỡ.

# Demo Messenger và Zalo OA

Đăng nhập bằng tài khoản CRM hiện có. Mở `/crm` và chọn launcher Messenger hoặc
Zalo OA ở góc dưới phải, hoặc mở trực tiếp hai URL App. Site hiện tại đã bật
`hasaki_social_demo_enabled=1`; provider thật vẫn tắt.

1. Chọn Demo; kiểm tra banner ghi rõ mô phỏng.
2. Mở “Nhận tin mô phỏng”, dùng mã khách giả `demo-customer-01` và nội dung tư vấn.
3. Chọn hội thoại, gửi trả lời bằng “Gửi mô phỏng”; tin Outbound hiển thị Sent
   trong Demo và thông báo khẳng định không gửi đến nhà cung cấp.
4. Đổi status Open/Pending/Resolved/Closed. Muốn gửi khi Closed phải mở lại.
5. Với manager, nhập User ID được phân công. Sales User chỉ thấy hội thoại của mình;
   sau khi chuyển cho người khác, danh sách của nhân viên cũ không còn hội thoại đó.
6. Chỉ điền ID Contact/Lead/Deal đã xác minh và có quyền đọc; bấm Mở hồ sơ để kiểm tra.
   Không tự tạo Contact và không thay pipeline của Trâm.
7. Mở Zalo OA, dùng cùng mã khách giả; hội thoại/lịch sử phải tách biệt Messenger.
8. Chọn Live để xem danh sách live riêng; gửi thật bị chặn khi chưa cấu hình.

Kịch bản phân vai: Nhi vận hành hai màn hình và giải thích idempotency/webhook;
Trâm đối chiếu link CRM, Role và pipeline; người đóng vai tư vấn nhận/gửi Demo,
manager phân công; các thành viên khác chỉ dùng hồ sơ demo nhóm đã được xác minh.
Không dùng dữ liệu khách thật cho buổi demo. App không seed social records tự động;
những record do người dùng tạo qua Demo là dữ liệu demo chủ động, không phải tin thật.

Desk: `/app/hsk-social-conversation`, `/app/hsk-message-log`.
UI hiển thị 100 hội thoại theo bộ lọc và 500 tin gần nhất; lịch sử đầy đủ dùng Desk.
Chưa có media, receipts, OAuth refresh hay live provider approval.
