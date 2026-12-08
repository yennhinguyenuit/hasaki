# Phân công Social: Sale và Marketing

> Quy trình Messenger hiện hành: [COD và năm bộ phận](COD_FIVE_ROLES_GUIDE.md). Sale phụ trách chat/đối soát đơn được giao; Kho giao và thu đủ COD trong một lần lưu. Thu ngân không còn hoạt động.

Áp dụng khi site config `hasaki_social_sales_led = 1`. Đây là phân công được chốt sau bản audit năm bộ phận; khi bật, hướng dẫn dưới đây thay phần Marketing tiếp nhận / CSKH chat trong các tài liệu CRM02 cũ.

| Bộ phận | Công việc Social | Giao diện |
|---|---|---|
| Sale | Toàn bộ chat: tiếp nhận, trả lời, hồ sơ tư vấn, chuyển đổi, sản phẩm, báo giá, tạo đơn, gửi chứng từ, chăm sóc sau mua | `/crm/messenger` |
| Marketing | Social Tracking tổng hợp và Page Engagement khi Meta cấp quyền | `/crm/social-tracking` |
| Kho / Vận chuyển | Công việc giao nhận được phân công; không nhận quyền gửi chat | `/crm/orders` |
| Sale / Quản lý | Đối soát đơn phụ trách, giám sát và ngoại lệ; thu đủ COD ghi bởi Kho khi giao thành công | `/crm/orders` |
| Quản lý / Administrator | Giám sát và phân công theo quyền sẵn có | Messenger và Tracking |

Không dùng tên đăng nhập để cấp quyền. Marketing mang cả Sales User vẫn được nhận diện bằng role HSK CRM02 Marketing. Chức năng Frappe username/password hiện có được giữ nguyên; mật khẩu không lưu trong tài liệu này.

## Sử dụng trên site chính

1. Đăng xuất tài khoản cũ, đăng nhập bằng username `sale`, mở `http://crm.localhost:8000/crm/messenger`. Chọn hội thoại Messenger thật đã được phép kiểm thử. Dùng Contact, Lead, Deal hiện có; không tạo lại hồ sơ vì chuyển phòng ban.
2. Sale tiếp tục tư vấn/báo giá/tạo đơn trong hội thoại theo quyền hồ sơ native. Quản lý bàn giao owner hoặc ToDo của đúng Lead/Deal khi cần; việc xem chat không tự cấp quyền xem mọi CRM Lead/Deal.
3. Đăng nhập bằng `mkt`, mở `http://crm.localhost:8000/crm/social-tracking`. Chọn khoảng thời gian và trạng thái. Dashboard Marketing thống kê tất cả hội thoại mà webhook đã chuyển tới CRM, gồm khách chưa có hồ sơ; không trả nội dung chat, PSID, attachment URL hoặc số tiền giao dịch.
4. Phạm vi “Messenger thật” gồm tin truyền qua Meta, kể cả tài khoản/hồ sơ kiểm thử. Không tính dữ liệu platform Demo. Chứng từ TEST vẫn giữ nhãn TEST và không trở thành doanh thu thật.

Meta Development/Standard Access vẫn giới hạn phạm vi dữ liệu được cấp. Dashboard không chứng minh đã thống kê toàn bộ hộp thư của Facebook Page. Page Engagement chỉ dùng API/cached snapshot có quyền, không suy diễn reaction Messenger thành tương tác bài viết.

## Bật trên site khác

Cập nhật source App, cài dependencies/build theo README hiện có. Sau khi sao lưu, chạy trong Bench với tên site thực tế:

```sh
bench --site crm.localhost set-config hasaki_social_sales_led 1
bench build --app hasaki_social_inbox
bench --site crm.localhost clear-cache
```

Thay `crm.localhost` bằng tên site của thành viên; restart App bằng quy trình đang quản lý Bench đó. Không thay core, schema, role membership hoặc Assignment Rule chung. Native CRM02 Assignment Rule dùng danh sách Sale đang Available chỉ trong lần áp dụng cho case CRM02 có xác nhận tiếp nhận; không sửa danh sách lưu của rule. Mặc định key vắng/0 giữ quy trình cũ để cập nhật có kiểm soát.

`hasaki_social_demo_enabled` vẫn quản lý nguồn giả lập riêng. Site chính hiện tắt nguồn này, không xóa bản ghi cũ hay Transaction Demo Dataset. Site luyện tập độc lập có thể bật Demo, không cần Meta.

## Kiểm thử / rollback

- `tests/test_sales_social_roles.py`: chạy trên site độc lập được đánh dấu demo, native ORM, rollback fixture, chặn mạng; kiểm tra khách chưa liên kết CRM, chống trùng, Marketing chỉ có aggregate, Sale từ intake tới chăm sóc sau mua, Kho và đối soát giữ quyền riêng.
- `scripts/test_sales_social_browser.py`: cấu hình HSK_TEST_SITE/CONTAINER/BENCH/BASE_URL theo Bench thật, truyền --output ngoài repository và --conversation của hội thoại được phép. Không gửi tin; cần --allow-live-site nếu đích là site chính. Đọc mật khẩu từ private/crm02_demo_logins.json, không in ra.
- Rollback quyền: sau khi đánh giá, đặt key về 0, clear-cache, restart. Hoặc khôi phục riêng file source đã backup và build lại. Không restore database để rollback UI/quyền. Việc bàn giao owner thực tế phải bàn giao lại qua CRM có audit, không sửa timestamp/idx để ép so sánh Passed.
