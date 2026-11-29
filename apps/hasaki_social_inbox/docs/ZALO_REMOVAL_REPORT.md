# Gỡ Zalo — 28/11/2026

Theo yêu cầu chủ site, hasaki_social_inbox hiện chỉ phục vụ Messenger.

- Launcher CRM và header Inbox đã bỏ Zalo; browser tự tải launcher mới bằng URL có version.
- Gỡ transport adapters/zalo.py ở source canonical và runtime. Không còn gọi Zalo API.
- Kênh Zalo bị chặn tại service, adapter, transaction, commerce và workflow; cấu hình
  hasaki_zalo cũ cũng không thể bật lại transport.
- /hasaki-zalo trả 404; sáu API cũ trả 403; webhook Zalo cũ GET/POST trả 410,
  không lưu payload hoặc tạo dữ liệu. JSON sai bị lớp Frappe từ chối trước handler (HTTP 500 trên phiên bản hiện tại); không sửa core để thay mã lỗi này. Không mở endpoint Zalo qua tunnel.
- Giữ tên App, DocType/schema và các giá trị Select legacy để bảo toàn lịch sử;
  không chạy migrate, uninstall/reinstall hoặc SQL xóa. Hiện site có 0 hội thoại Zalo.
- Messenger, CRM02, A4.8, Callback/Verify Token và Docker được giữ nguyên.

Backup trước thay đổi: private/backups/20261128_170229-crm_localhost-*. Đã kiểm tra
gzip, tar, JSON và sao lưu bổ sung Messenger Settings mã hóa. Baseline 45 bảng,
chỉ loại User.last_active; không bỏ User.last_login hoặc trường nghiệp vụ khác.

Regression Social/Messenger/Settings/Meta/Commerce/CRM02 và gỡ Zalo: 172 ca; A4.8
schema/controller 6 ca; signed HTTP 13 ca. Kết quả cuối và kiểm thử browser nằm trong
test_zalo_removal_result.json. Browser xác nhận Messenger không còn nút Zalo và các
route/API cũ bị chặn, không tạo hồ sơ thử hoặc gửi tin thật. Unit fixtures rollback;
session browser tạm được xóa. Chỉ đọc dữ liệu để audit, không sửa DB ép Passed.

Chứng từ TEST được giữ: HSK-ORD-2026-02499 / HSK-PAY-2026-02500, Pending,
314.000 VND. Dataset vẫn 1200 Order / 3663 Item / 1200 Payment, không drift.

Meta gửi thật sau khi gỡ: Not Tested, không gửi lại chứng từ đã nghiệm thu. Page Token
đã ghi nhận hết hạn 17:00 ngày 28/11/2026; cần cập nhật Settings nếu thử gửi tiếp.
WebSocket vẫn có lỗi hostname từ trước; Inbox dùng polling 2 giây. Không đổi
cấu hình Bench/Docker để gỡ Zalo. Không stage/commit/push; branch nhi.

Các báo cáo kết quả Zalo trước đó được giữ làm lịch sử; không phải chức năng đang bật.

## Kết quả cuối

Passed: 172 ca Social + 6 ca A4.8 + 13 signed HTTP + 8 kiểm tra browser. Audit 45 bảng không có dòng thêm/xóa hoặc trường thay đổi; site config và Messenger Settings mã hóa không đổi.

Failed còn tồn tại: không có trong các kiểm tra phạm vi gỡ Zalo. Hạn chế framework: malformed JSON trả HTTP 500 trước handler, không lưu dữ liệu. Not Tested: gửi tin/PDF Meta thật thêm sau khi gỡ, Publish/App Review và provider Zalo đã gỡ.
