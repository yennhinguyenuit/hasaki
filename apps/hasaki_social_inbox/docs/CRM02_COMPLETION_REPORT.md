> **Cập nhật 28/11/2026:** Zalo đã được gỡ theo yêu cầu chủ site. App hiện chỉ dùng Messenger. [Báo cáo gỡ Zalo](ZALO_REMOVAL_REPORT.md). Các kết quả Zalo bên dưới là lịch sử trước khi gỡ.

# CRM02 và kiểm thử Messenger thật — 28/11/2026

Đã triển khai trên crm.localhost, container crm-frappe-1, App hasaki_social_inbox,
source bền vững trong apps/hasaki_social_inbox của branch nhi. Không tạo/cài lại App,
không sửa core, schema, Docker, mount, symlink, WooCommerce/WordPress hoặc controller
A4.8. Chưa stage/commit/push. Meta giữ Development theo quyết định của chủ App;
App Review/Publish được hoãn, không phải blocker phát triển.

## Kết quả thực tế

Chủ hội thoại HSK LIVE TEST 2811 cho phép tạo Contact TEST riêng và gửi chứng từ
thật. Đã tạo bằng dữ liệu giả, không liên kết Contact khách hàng khác:

| Bản ghi | ID / trạng thái |
|---|---|
| Contact | TEST - DEMO HSK LIVE 2811 Khach gia lap |
| Lead | CRM-LEAD-2026-00153, native Qualified + converted=1 |
| Deal | CRM-DEAL-2026-00039, Ready to Close |
| Báo giá | hsk-17a93a0c8046a33b263a5893d9594ff465e81659d3de2109 |
| Order | HSK-ORD-2026-02499, Pending/Pending, 314.000 VND |
| Payment | HSK-PAY-2026-02500, Pending, 314.000 VND, paid_at trống |

Đã dùng CRM Product hiện có, server tính giá; chuyển Lead qua controller gốc với
Contact TEST; lưu/gửi báo giá text, xác nhận tạo đơn theo sự cho phép của chủ hội
thoại, tạo Payment Pending, tải PDF private, upload trực tiếp Meta và gửi PDF.
Meta đã báo **Read cho cả báo giá và PDF**. Chủ hội thoại xác nhận **mở PDF trên
điện thoại, đúng nhãn TEST – DEMO, mã đơn và tổng tiền**. Inbox hiển thị đơn và
tham chiếu chứng từ trong lịch sử Message Log. Echo không tạo trùng.

Các lần tiếp tục bộ kiểm thử dùng lại request ID, không gửi lại báo giá đã được
Meta xác nhận và không tạo thêm Order/Payment. Một lần tải PDF trong test driver
thất bại do cách request ngoài phiên trình duyệt; đã sửa driver tải bằng cùng phiên
browser. Không đổi chứng từ/database để sửa lỗi test. Order vẫn Pending, không tạo
giao nhận/thu tiền, không đặt Won hoặc Paid để làm nghiệm thu Passed.

## Chức năng đã bổ sung

- Launcher mở Messenger/Zalo trong dialog ngay tại CRM, giữ route khi đóng.
- Catalog, tư vấn có nhân viên duyệt, giỏ giá server, bản xem trước ký 600 giây.
- Tạo Lead chủ động, kiểm tra trùng thông tin để staff xác minh. Mặc định chọn người
  Available trong Assignment Rule có sẵn; hiện mọi Availability trống. Chỉ manager
  được phân công thủ công, bộ TEST dùng Administrator. Không đổi Rule/User để ép test.
- Chuyển Lead native, tái dùng Contact/Organization có sẵn, không tạo master ngầm.
- Ghi chú nhu cầu có sự đồng ý, pipeline/lost reason native, CRM Task follow-up/aftercare.
- Báo giá dùng CRM Deal.products/total/net_total, revision Comment đã escape và ký,
  không giá vốn; gửi text có lịch sử liên kết bản PDF. PDF báo giá tải riêng trong CRM.
- Đơn Manual thuộc hội thoại, Payment Pending riêng, PDF private có quyền read/print,
  trạng thái vận chuyển hợp lệ, không tự suy ra thanh toán từ gửi file hoặc giao hàng.
- Email xác nhận preview; chỉ queue khi site cho gửi, Lead có email xác minh và SMTP.
  Site hiện mute_emails=1, không thay cấu hình hoặc gửi thử vào email giả.
- Chống trùng, khóa hội thoại/order, kiểm tra liên kết và quyền ở backend.

Đã tìm nguyên nhân UI báo stale: native crm.utils.on_comment_insert enqueue
update_modified_background khi FCRM Settings.update_timestamp_on_new_communication
bật. App dùng HMAC của mọi cột/child row trừ timestamp modified parent để phân biệt
timestamp-only với sửa nội dung; khóa bản ghi khi ghi và vẫn dùng native save.
Token giả hoặc nội dung đổi bị chặn. Không tắt worker/hook hoặc chỉnh modified DB
để ép Passed. Audit dữ liệu vẫn chỉ loại **User.last_active**.

## Kiểm thử

| Hạng mục | Kết quả |
|---|---|
| Backup DB/config/public/private và bản cấu hình Messenger mã hóa | Passed, đọc kiểm tra gzip/tar/JSON/bytes |
| Social Inbox/Zalo/permissions | Passed 32/32 |
| Messenger events/order/replay/dedup | Passed 44/44 |
| Settings/encryption | Passed 11/11 |
| Meta capability validation | Passed 10/10 |
| Commerce/PDF | Passed 26/26 |
| Workflow CRM02, concurrency, Pending Payment, nhãn TEST | Passed 41/41 |
| A4.8 schema/controller | Passed 6/6, rollback |
| Signed HTTP webhook thực | Passed 13 ca, cleanup exact scope |
| Browser CRM02 Facebook | Passed 13 ca, provider=False, cleanup |
| Browser CRM02 Zalo fixture | Passed 13 ca, provider=False, cleanup |
| Browser draft/polling/catalog/CRM overlay | Passed 11 ca, gồm chặn nháp lẫn giữa khách/chế độ |
| Messenger thật: nhận/trả lời/echo/Delivered/Read | Passed |
| Biểu cảm thật | Passed, 1 reaction từ Meta đã lưu; media UI có suite riêng |
| Báo giá/PDF thật và điện thoại mở file | Passed, chủ hội thoại xác nhận |
| Frozen Dataset V1.0 | Passed 1200 Order / 3663 Item / 1200 Payment, không drift |
| WebSocket end-to-end | Failed: socket auth không truy cập origin crm.localhost trong container |

Tổng ORM/controller: 170 ca; signed HTTP 13 ca riêng. Browser ghi rõ giả lập provider,
không dùng kết quả đó để tuyên bố Zalo API hoặc Meta ngoài App role hoạt động.
WebSocket chưa sửa cấu hình: UI dự phòng tự đồng bộ mỗi 2 giây khi tab hiển thị,
giữ nội dung nháp và field chưa lưu. Media UI 7 ca/Settings UI 9 ca của đợt Messenger
trước được giữ làm bằng chứng lịch sử, không nhận là vừa chạy lại trong đợt CRM02.

Các lỗi phát hiện trong quá trình phát triển (tên CRM Task là integer, stale timestamp
nền, selector test và chọn fixture Contact sau khi tạo Contact TEST) đã sửa trong App/
test rồi chạy lại. Kết quả cuối ở test_crm02_result.json; không che lịch sử lỗi.

## Bảo toàn dữ liệu và bộ TEST

Backup mới trước CRM02: private/backups/20261128_160948-crm_localhost-*. Database
1.259.542 bytes; public tar 14.151.680; private tar 10.240; config 596. Đã đọc toàn bộ
gzip/tar và parse JSON. Bổ sung bản Messenger Settings mã hóa 0600 riêng vì private
root JSON không nằm trong Frappe private/files tar. Không restore.

Baseline 44 bảng lúc 16:10:58.425330, chỉ bỏ User.last_active. Audit trước luồng thật
xác nhận không thay/xóa/thêm bản ghi nào sau dọn fixtures. Audit sau luồng thật ghi
nhận đầy đủ **3 hàng cũ thay đổi có chủ đích**: hội thoại TEST được liên kết Contact/
Lead/Deal/assignee và watermark; hai outbound cũ trong chính hội thoại nhận timestamp
delivery/read mới từ Meta. Nội dung tin không đổi. Không gọi raw comparison là
"mọi hàng cũ nguyên trạng". Mọi thay đổi đều được kiểm tra đúng ID và tập field;
không có thay đổi ngoài phạm vi, không xóa hàng cũ.

Toàn bộ giao dịch/master cũ và 1.200 đơn demo không đổi. Chỉ thêm bộ TEST được phép
và child/history/Comment/ToDo/Version native đi kèm. Site sau test: 1258 Order,
3721 Item, 1216 Payment; Contact 109, Lead 101, Deal 31; CRM Task vẫn 50. Các fixture
ORM rollback, browser/HTTP cleanup, không còn peer regression. Naming sequences có
thể tăng vì test; không reset hoặc tái sử dụng số chứng từ để che hoạt động.

Frozen: 1.691.883.950 VND, Paid 1083/Pending 117, Product/Contact/keys/history đúng
snapshot, reconcile.differences rỗng. Historical Failed do Administrator.last_login
đăng nhập thật lúc 14:38 vẫn giữ trong báo cáo trước; không reset hoặc bỏ trường đó.
Đợt CRM02 dùng session tạm không cập nhật last_login; audit User không có thay đổi
ngoài last_active đã được phép loại.

Giữ bộ TEST để nghiệm thu; sổ private/crm02_controlled_test_20261128.json ghi IDs,
trạng thái, chứng từ và liên kết ban đầu. controlled_test.plan chỉ đọc. Hướng dẫn
kiểm tra/dọn sau nghiệm thu tại CRM02_GUIDE.md. Không đưa sổ private, session, token,
secret, backup, log hoặc PDF local vào Git. Source và runtime phải khớp manifest;
kết quả scan cuối được ghi trong JSON đi kèm.

Scan cuối: manifest 114 file khớp source/runtime, 54 Python parse hợp lệ; không có
credential thật hoặc backup/env/log/PDF local trong source bàn giao. Đã so 5 giá trị
credential hiện tại trong bộ nhớ, không in giá trị; 21 log Frappe không có match.
Log tunnel Windows được kiểm tra riêng trong JSON kết quả. Core CRM/Frappe sạch;
git diff --cached --stat rỗng. File TECHNICAL_CONTRACT.md A4.8 đã modified từ trước,
không bị sửa hoặc stage trong đợt CRM02.

## Not Tested / điều kiện còn thiếu

- Zalo OA live receive/reply/upload/status: chưa có OA/App API hoặc credential.
  Không đăng ký OA, không mở webhook Zalo hay tự thay tunnel.
- Meta Published/Live, App Review/Advanced Access, khách không có App role: chủ App
  chủ động hoãn. Tài liệu MESSENGER_PUBLIC_READINESS.md chỉ là chuẩn bị tương lai.
- Inbound ảnh thật chưa có bản ghi (0 inbound attachment); edit, Lead Ads, feedback,
  referral quảng cáo và postback xác nhận đơn thật chưa đủ bằng chứng thao tác.
  Không giả lập một inbound xác nhận thay khách; đơn TEST dựa trên đồng ý rõ trong chat.
- Email SMTP thực, giao hàng, thu tiền/refund thực không thực hiện. Không gửi email
  giả, không cho Pending thành Paid. Vận chuyển/aftercare test bằng fixture đã dọn.
- Full legacy A4.8 HTTP regression không chạy lại: suite cũ giữ record và có tác động
  Assignment Rule. Đã chạy controller/schema, signed webhook, reconcile/fingerprint.
- Cài mới/cập nhật ở site thành viên khác, stress, refresh token dài hạn, restart
  máy/tunnel và domain cố định chưa test end-to-end.

Token PAGE đã ghi nhận hết hạn **17:00 ngày 28/11/2026, giờ Việt Nam**. Kết quả gửi
thật diễn ra trước hạn. Để tiếp tục gửi sau hạn, cập nhật token an toàn ở Messenger
Settings và kiểm tra kết nối; giữ nguyên Verify Token/gateway. Không tự Publish,
không mở thêm CRM/database ra Internet. Callback Quick Tunnel đang dùng giữ nguyên.
