# CRM02 — thực hành năm bộ phận

> Quy trình Messenger hiện hành: [COD và năm bộ phận](COD_FIVE_ROLES_GUIDE.md). Sale phụ trách chat/đối soát đơn được giao; Kho giao và thu đủ COD trong một lần lưu. Thu ngân không còn hoạt động.

> Phân công mới khi `hasaki_social_sales_led=1`: Sale phụ trách toàn bộ Messenger; Marketing phụ trách Social Tracking. Xem [hướng dẫn](SOCIAL_DEPARTMENT_GUIDE.md) và [kết quả kiểm thử](SOCIAL_SALES_MARKETING_REPORT.md). Quy trình cũ bên dưới áp dụng khi key chưa bật.

**crm.localhost đã được cập nhật COD và phân quyền năm bộ phận ngày 05/12/2026.**
Engine refactor đầy đủ vẫn opt-in riêng; luồng Messenger hiện hành theo [hướng dẫn COD](COD_FIVE_ROLES_GUIDE.md).

## Đăng nhập

| Bộ phận | Username native | Công việc |
|---|---|---|
| Marketing | mkt | Hàng chờ và tiếp nhận |
| Chăm sóc khách hàng | cskh | Tư vấn, Follow-up, đủ điều kiện, hậu mãi |
| Kinh doanh | sale | Báo giá và chốt đơn |
| Kho/Vận chuyển | kho | Đơn được giao và kết quả giao nhận |
| Quản lý | quanly | Giám sát, đối soát và báo cáo |

Mật khẩu cấp riêng ngoài Git. Installer tạo ngẫu nhiên, lưu trong `site/private/crm02_demo_logins.json`.
Chạy lại setup không reset mật khẩu đã đổi. Tài khoản local hiện có giữ mật khẩu hiện tại;
không giảm chính sách mật khẩu toàn hệ thống. Email nội bộ vẫn là khóa User của Frappe.
Không dùng lại tài khoản/mật khẩu thực hành khi mở CRM ra Internet.

## Chuẩn bị và mở đúng dữ liệu

Installer site thực hành chạy `crm02_setup.demo_users`, `business_setup.migrate` rồi `crm02_demo.seed`.
Seeder giữ sáu khóa hội thoại ổn định và không reset hồ sơ đã thao tác. Tên hiển thị tự nhiên;
backend vẫn lưu platform Demo. Bật nguồn **Kiểm thử nội bộ** trong bộ lọc Messenger.
Hội thoại mẫu tương ứng KH01–KH06 được lưu trong kết quả seeder; không nhập email/phone giả để tiếp tục.
Các đường dẫn tương đối: `/crm/messenger?mode=Demo`, `/crm/orders`, `/crm/social-tracking`.
Mở bằng URL của site local riêng do installer thông báo, không dùng URL máy cá nhân của người viết.

## Kịch bản thành công

| STT | Bộ phận | Thao tác trực tiếp | Tự động/kết quả cần thấy | Minh chứng |
|---|---|---|---|---|
| 1 | Marketing | Chọn hội thoại khách mới, bấm **Tiếp nhận và phân công CSKH** | Lead nguồn Facebook; xác nhận tiếp nhận trước Assignment Rule; CSKH Available nhận hồ sơ | Hàng chờ, owner và timeline |
| 2 | CSKH | Mở hội thoại được giao, nhập tư vấn và bấm gửi | Tin DEMO lưu Sent, mở timer một phút | Tin nhắn và tiến trình chờ |
| 3 | Administrator công cụ thực hành | Mô phỏng một phản hồi khách trong đúng hội thoại Demo | Lead Contacted, đóng công việc chờ | Tin phản hồi, trạng thái Lead |
| 4 | CSKH | **Thao tác hội thoại → Hồ sơ & tiến trình**; lưu hồ sơ da chỉ khi có consent | Không consent vẫn tư vấn; không bắt buộc profile | Consent và hồ sơ liên quan |
| 5 | CSKH | Đánh dấu **Đã xác nhận danh tính và nhu cầu khách hàng**, bấm **Xác nhận đủ điều kiện và bàn giao Kinh doanh** | Contact + native Deal, liên kết giữ nguyên; Sales Available nhận | Deal/Contact và lịch sử bàn giao |
| 6 | Kinh doanh | **Tạo đơn → Thêm sản phẩm → Thêm vào đơn**, đóng chọn sản phẩm; mở **Báo giá** | Giá từ server; cart theo sản phẩm thực có | Danh sách sản phẩm |
| 7 | Kinh doanh | Xác nhận thông tin; **Lập báo giá từ … sản phẩm → Lưu báo giá vào cơ hội** | Revision và sản phẩm/tổng tiền Deal | Báo giá, PDF và revision |
| 8 | Kinh doanh | **Xác nhận chốt đơn**, xác nhận khách đồng ý | Một Order/Items và Pending Payment; giao việc Kho/Quản lý; bấm lại dùng đơn cũ | Mã đơn, liên kết và chưa thanh toán |
| 9 | Kho | `/crm/orders` → đơn được giao → **Xác nhận đơn → Xác nhận**; **Cập nhật trạng thái → Xác nhận** | Processing rồi Shipping; không thấy Messenger/Lead/Deal/skin | Order và lịch sử |
| 10 | Quản lý | Đơn → **Đối soát thanh toán → Xác nhận thanh toán**, nhập số thực nhận, thời gian, mã `TEST-…`, xác nhận đã đối chiếu | Paid khi đủ; từng phần vẫn còn khoản phải thu | Biên nhận giả lập, số dư |
| 11 | Kho | **Ghi nhận kết quả giao hàng** → Giao thành công; nhập ghi nhận, xác nhận → **Lưu kết quả giao nhận** | Delivered + đủ tiền → Completed/Won; tạo một việc hậu mãi | Trạng thái Order, Deal và Task |
| 12 | CSKH | Mở việc hậu mãi trong **Hồ sơ & tiến trình**, ghi phản hồi, hoàn tất | Task Done, lưu kết quả | Phản hồi/hậu mãi |
| 13 | Quản lý | **Theo dõi hiệu quả**, đúng kỳ và nguồn Demo | Phân biệt giá trị đơn, tiền đã thu, doanh thu đủ điều kiện | Bộ lọc, KPI và công thức |

QR TEST không dùng để chuyển tiền; không tạo vận đơn, không gửi Messenger/email thật khi tập Demo.
Nhân viên không tự bấm simulator; quản trị viên phối hợp phản hồi giả lập khi cần.

## Năm ngoại lệ còn lại

| Hồ sơ | Thao tác chính | Kết quả mong đợi |
|---|---|---|
| KH02 · Không phản hồi | CSKH gửi liên hệ, đợi cron; thực hiện một liên hệ lại thật trong Demo rồi tiếp tục chờ | Một Follow-up/cycle; cuối cùng Nurture, không Lost |
| KH03 · Chưa sẵn sàng | CSKH chọn giai đoạn Nurture trong hồ sơ đang phụ trách | Nuôi dưỡng, dừng timer; chưa có đơn |
| KH04 · Không phù hợp | CSKH chọn Unqualified, nhập lý do và chi tiết | Không cho lưu nếu thiếu lý do; không tự tạo Deal/Order |
| KH05 · Từ chối báo giá | Sales giữ các revision, chọn Lost và nhập lý do | Deal Lost; không tạo Order/Payment |
| KH06 · Thiếu tiền/giao thất bại | Quản lý nhập một phần; Kho ghi Failed và ghi chú | Không Completed/Won, còn phải thu, không tạo hậu mãi thành công |

Không đổi enum nội bộ khi nhập: màn hình dịch nhãn. Phần khiếu nại là handoff sang module Nghi (Partial).
Không khẳng định SMTP đã gửi nếu chưa có kiểm thử gửi thật.

## Tập lại và bảo toàn

Không reset site, restore DB, reset naming series hoặc xóa theo chuỗi TEST/DEMO/READY.
Chạy lại seeder chỉ bảo đảm không trùng, **không đưa hồ sơ đã hoàn tất về ban đầu**.
Dùng site thực hành độc lập/lượt hồ sơ được quản trị viên cấp. Chưa nghiệm thu tiện ích reset riêng cho
chuỗi hồ sơ refactor: ghi Not Tested, không áp dụng hàm reset cũ nếu chưa xác minh signed scope.
Dataset 1200/3663/1200 và 32 Lead email nền không nằm trong phạm vi dọn thực hành.

## Chạy kiểm tra độc lập từ source

Trong terminal đã cài Python requests và Playwright, đặt `HSK_TEST_SITE`, `HSK_TEST_CONTAINER`,
`HSK_TEST_BENCH`, `HSK_TEST_BASE_URL` bằng giá trị Docker thực tế của site thực hành. Các script
không có giá trị mặc định trỏ về production và từ chối `crm.localhost`.

```powershell
python apps/hasaki_social_inbox/scripts/test_crm02_business_browser.py --output "$env:TEMP/hasaki-crm02-browser"
python apps/hasaki_social_inbox/scripts/test_crm02_business_http.py --output "$env:TEMP/hasaki-crm02-http"
```

Browser dùng Chromium đã cài bởi Playwright; có thể truyền `--browser` với đường dẫn trình duyệt
trên máy người chạy. Credential được đọc từ private của site, không truyền mật khẩu qua command line.
Manifest sáu hội thoại nằm ở `private/crm02_practice_scenarios.json`, do seeder tạo sau commit.
Script xác minh hội thoại thuộc Demo trước action. Lượt chạy lại chỉ đối chiếu hồ sơ đã kết thúc;
kết quả ghi cờ tái sử dụng, không được dùng thay bằng chứng tạo mới hoặc timer mới.

Sau happy path và ngoại lệ, chạy `test_crm02_business_smoke.py --output <thư mục bằng chứng riêng>`
với cùng biến HSK_TEST_* để kiểm tra năm sidebar, Home, request native bị từ chối, redirect Desk,
chuyển hội thoại/đơn hàng bằng click, view giao hàng/thanh toán và QR TEST của Sales. Script này
cần KH01 đã hoàn tất, KH06 đang giao/còn phải thu; không tự reset hoặc tạo lại hai chuỗi đó.

## Thực hành lại mà không reset hồ sơ

Trên site Demo độc lập, Administrator có thể gọi `business_demo.prepare(batch="tap-20261202-b")` trong Bench console (import từ hasaki_social_inbox). Batch chỉ gồm chữ thường, số, dấu gạch ngang, tối đa32 ký tự. Gọi lại cùng batch giữ nguyên hồ sơ, không reset trạng thái. Dùng batch mới để có sáu tình huống mới; manifest nằm `private/crm02_practice_scenarios-<batch>.json`.
Không chạy trên crm.localhost, không xóa Lead/Deal/Order/Payment theo tiền tố, không reset naming series. Mọi thao tác provider của lượt thực hành dùng Demo; không gửi Messenger/email thật. Công cụ mô phỏng phản hồi thuộc Administrator, không có trên màn hình nhân viên.
