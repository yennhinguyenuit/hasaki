> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

# Hasaki Social UI — Báo cáo triển khai và bàn giao

Ngày chốt: 29/11/2026, giờ Việt Nam. Source nhánh `nhi`, thư mục
`apps/hasaki_social_inbox/`. Chưa stage, commit, push hoặc merge. Các kết quả JSON
đã làm sạch nằm trong [test_social_workspace_result.json](test_social_workspace_result.json).

## Kết quả triển khai

Messenger, Tracking và Order chạy trực tiếp trong shell Frappe CRM với sidebar,
header, phiên đăng nhập và pipeline chung. Màu chủ đạo xanh Hasaki, tin đến xám,
tin đi xanh nhạt. Không dùng iframe, trang trung gian, số liệu hoặc avatar giả.
Không có banner quảng bá Demo/Live; nhãn TEST trên chứng từ nghiệm thu được giữ đúng.

Các route: `/crm/messenger`, `/crm/social-tracking`, `/crm/orders`,
`/crm/orders/MA_DON`. Bookmark cũ chuyển vào Messenger. Hình ảnh, bản nháp, giỏ,
notes, CRM links, trạng thái gửi/đọc và tài liệu lấy từ backend. Giao diện có
loading/empty/error, các vùng cuộn độc lập và bố cục nhỏ với sidebar thu gọn.

Hồ sơ chưa có CRM vẫn chat/ghi chú được, không tự tạo Lead. Cho phép Contact-only,
Lead-only, tạo cả hai hoặc liên kết có xác minh. Ghi chú Lead không mất khỏi panel
sau chuyển Deal. Khách cũ xem lịch sử đơn theo quyền hiện có mà không cần tạo Lead
mới chỉ để hỏi đơn. Checkout mới cần Contact + Lead; giữ Deal nếu có, giá do server
kiểm tra, tạo Order + Payment Pending atomic và chống trùng.

Tư vấn dùng CRM Product, có card sản phẩm, báo giá, PDF và phiếu xác nhận. Ảnh/PDF
tải lên phải xác nhận gửi, lưu File private và kiểm tra quyền khi tải. Timeout giữ
Pending, không tự retry provider. Trạng thái thanh toán không bị gộp với giao hàng.
Các nút không có dữ liệu nghiệp vụ được ẩn hoặc vô hiệu hóa phù hợp.

## Môi trường và cách tích hợp

Frappe 15.127.1, CRM 1.92.0, site `crm.localhost`, container `crm-frappe-1`.
Bench hiện có liên kết App tới `/workspace/hasaki_social_inbox`; giữ nguyên mount,
Docker, core và schema. App đã cài từ trước, không tạo/cài lại App hoặc site.

App-owned `page_renderer` nạp bundle vào CRM; lookup root Vue lấy router rồi dùng
`router.addRoute`. Header gắn vào slot hiện có, sidebar thêm Social bằng DOM của
App. Root lookup/sidebar selector phụ thuộc phiên bản CRM 1.92.0; đây là điểm cần
kiểm thử lại khi nâng CRM, không phải extension API ổn định do CRM cam kết. Không
patch source core. Dùng [Frappe routing](https://docs.frappe.io/framework/user/en/python-api/routing-and-rendering)
và [Vue Router dynamic routing](https://router.vuejs.org/guide/advanced/dynamic-routing.html).

Source Windows và runtime đối chiếu theo `SOURCE_FILES.txt`. Build App thành công.
Core Frappe/CRM Git sạch; toàn bộ source A4.8 và JSON DocType so với source backup
không đổi. Không sửa WordPress, API A4.8, controller hoặc pipeline/Role của nhóm.

## Meta và webhook hiện tại

- Graph API v27.0; Page `PAGE_ID_REDACTED`, App `APP_ID_REDACTED`.
- Kiểm tra 29/11 lúc 07:14: token **PAGE**, hợp lệ, App/Page khớp, `expires_at=0`,
  có `pages_messaging`, `pages_manage_metadata`, `leads_retrieval`; API không bị block.
- User Token ban đầu được nhập vào trường Page Token đã được nhận diện đúng loại.
  Server đổi và lấy Page Token dài hạn; chỉ lưu Page Token mã hóa. User Token không
  được helper lưu hoặc trả về. Kết nối dài hạn thật đã Passed, không chỉ mock.
- `expires_at=0` không có nghĩa không thể thu hồi. Vẫn theo dõi data-access expiry
  và thay đổi quyền; xem [hướng dẫn token](LONG_LIVED_PAGE_TOKEN_GUIDE.md).
- Token cũ hết hạn 28/11 lúc 17:00 gây hai lần gửi Failed; không sửa lịch sử hoặc
  tự gửi lại. Lỗi `API access blocked` 200/5258005 sau đó đã được chủ App khắc phục.
  Backend phân biệt lỗi block, hết hạn, sai loại/App/Page và không retry liên tục.
- Profile thật của hội thoại cũ đồng bộ thành công tên và ảnh, browser tải ảnh
  thật thành công. Cache và Comment có chữ ký tách biệt với danh tính Contact/Lead.

Gateway và tunnel cũ dừng sau khi môi trường khởi động lại, hostname cũ không còn
DNS. Đã khởi động lại đúng gateway theo phạm vi công khai đã được cho phép. URL mới:

`https://historical-tunnel.invalid/webhooks/messenger`

Đã cập nhật Callback qua App API và Meta xác minh thành công HTTP 200. Đối chiếu
12 fields và version trước/sau giống nhau, subscription active, local Settings khớp.
Giữ nguyên Verify Token. App vẫn theo phạm vi Development của chủ site, không Publish.

Chỉ webhook công khai. Gateway bind loopback, cố định Host/site `crm.localhost`;
`/crm`, `/app`, Settings, API resource, private, assets và Zalo đều bị chặn 404.
GET raw challenge `123456789` HTTP 200 đúng nguyên bản, không JSON/HTML/redirect;
token sai bị 403. POST đúng chữ ký nhận 200, thiếu/sửa body bị từ chối.
Theo [Meta App subscriptions](https://developers.facebook.com/docs/graph-api/reference/app/subscriptions/),
cập nhật Callback là publish operation của subscription, không phải Publish App.

Quick Tunnel không phải dịch vụ tự khởi động; sau reboot có thể đổi hostname và
cần đồng bộ lại Callback. Không đổi sang ngrok/named tunnel hoặc công khai CRM.

## Kiểm thử chốt

| Trạng thái | Phạm vi | Kết quả |
|---|---|---|
| Passed | Backend/controller | 256/256: Inbox 32, events 44, Settings 11, Meta 12, commerce 26, workflow 41, gỡ Zalo 8, workspace 35, health 12, profile/lifecycle/attachment 29, A4.8 schema/controller 6 |
| Passed | Browser native CRM02 | 32/32, fixture riêng: Lead-only → Contact → native Deal → sản phẩm/báo giá → PDF → Order + Payment Pending → đối chiếu liên kết/tổng tiền |
| Passed | Responsive | 1920×1080, 1440×900, 1366×768, 1024×768, 768×900, 390×844; thêm kiểm tra chiều rộng chat thực tế, không chỉ che overflow |
| Passed | Smoke dữ liệu thật | 11/11: tên Facebook, avatar tải được, lịch sử đơn, hết banner lỗi, picker tệp, Tracking và đọc lại đơn nghiệm thu |
| Passed | Signed HTTP local | 13/13: concurrency/replay, out-of-order, edit/read/reaction, chữ ký/body tamper, cleanup peer/event chính xác |
| Passed | Public HTTPS mới | 6/6 nhóm kiểm tra: challenge, token sai, path isolation, chữ ký/POST và sửa body; không tạo Message |
| Passed | Meta thật | Long-lived exchange, Page/App/permissions, callback verify và 12 fields; profile cũ tải thành công |
| Passed | Cleanup | Fixture DB/session còn 0, File orphan còn 0; dọn đúng 5 search-index entry thuộc fixture cũ, suite mới có cleanup index |
| Passed | Bảo toàn giao dịch | 45 bảng đối chiếu từng trường, chỉ bỏ User.last_active; giao dịch/CRM/rule/role/pipeline cũ bảo toàn, frozen dataset không drift |
| Failed — kiểm tra bằng tuyệt đối | Toàn bộ snapshot không thay đổi | Không bằng tuyệt đối vì thay đổi hợp lệ bên dưới; không loại thêm trường hoặc sửa DB để ép Passed |
| Failed chức năng còn mở | Ca chốt đã chạy | Không có ca chức năng còn Failed |
| Blocked | Công việc local đã yêu cầu | Không còn blocker local; Meta API block đã gỡ và token Page đã xác minh |

Các lỗi trung gian đã sửa và kiểm thử lại: notice che nút toolbar, nhãn icon khi
ẩn text, sidebar chiếm gần hết màn hình nhỏ, cache TTL đọc lại giá trị None trong
cùng request Frappe, selector browser chưa phù hợp nhãn/summary, fixture thiếu
SKU/grand_total hoặc so sánh document mới insert với document DB khác kiểu datetime.
Không sửa dữ liệu thật để xử lý các lỗi kiểm thử này.

## Audit dữ liệu

Backup đầy đủ trước đợt UI: database gzip, public/private tar, site config, source
zip và bản encrypted Messenger Settings. Đã kiểm tra đọc hết gzip/tar/JSON/ZIP;
backup nằm private, không đưa vào Git. Baseline giữ trong site private.

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Toàn site HSK Order | 1.258 | 1.258 |
| Toàn site Order Item | 3.721 | 3.721 |
| Toàn site Payment | 1.216 | 1.216 |
| Contact / Lead / Deal | 109 / 101 / 31 | 109 / 101 / 31 |
| Frozen demo Order / Item / Payment | 1.200 / 3.663 / 1.200 | 1.200 / 3.663 / 1.200 |
| Frozen tổng Order / Payment | 1.691.883.950đ | 1.691.883.950đ |
| Frozen Paid / Pending | 1.083 / 117 | 1.083 / 117 |

Frozen reconcile kiểm tra integration keys, Product/Contact links, item/tổng tiền,
Payment/order link, paid_at, payment_status và trường snapshot; không có drift.
Order Status History toàn site giữ 1.270 dòng và fingerprint không đổi. A4.8 Integration
Event giữ 258, HSK Messenger Event 26, Product 200, CRM Task 50. Không có bản ghi cũ bị xóa.

Chênh lệch hợp lệ so với baseline, được giữ trong so sánh:

1. Message Log 6 → 8: hai tin Failed do chủ hội thoại gửi lúc token cũ hết hạn,
   không phải tin sinh từ kiểm thử UI. Nội dung/status các Message cũ không đổi.
2. Một Conversation đổi `last_message_at` do hai tin đó và `_comments` do lưu profile.
3. Comment 867 → 868: một profile metadata có chữ ký; Version 226 → 227 thuộc chính
   Comment đó khi đồng bộ lại avatar (`content`), không thuộc giao dịch cũ.
4. Private Settings đổi token theo chủ site, metadata kiểm tra và Callback mới do
   tunnel cũ dừng; Verify Token giữ nguyên. Không có secret trong báo cáo.

User.last_login vẫn được kiểm tra; đợt baseline UI này không có drift User khác.
Các lần đăng nhập thật trong lịch sử không được reset. Không chỉnh timestamp,
Assignment Rule hoặc database để làm phép so sánh Passed. Naming series có thể
tăng do fixture đã rollback/cleanup; không reset để che hoạt động kiểm thử.

## Not Tested / giới hạn

- Chưa gửi một tin/ảnh/báo giá PDF thật mới bằng token vừa đổi sau lần cập nhật UI;
  các suite đợt này chặn gửi provider. Gửi/echo/delivery/read/PDF mở trên điện thoại
  của bộ TEST trước đó là bằng chứng lịch sử, không gán thành kiểm thử token mới.
- Tự động lấy profile cho PSID hoàn toàn mới chưa kiểm thử bằng người nhắn thật mới;
  đã có hook/queue, cache, permission/cooldown và đồng bộ hội thoại cũ thật.
- Chưa Publish/App Review hoặc kiểm thử khách không có App role; không đổi quyết
  định giữ Development. Lead Ads retrieval không được kích hoạt chỉ vì có scope.
- WebSocket end-to-end vẫn chưa Passed; polling 2 giây đã kiểm thử. Không sửa cấu
  hình socket/Docker để che vấn đề hostname hiện có.
- Chưa chạy full WordPress/Lead/WooCommerce HTTP regression có side effect trong
  đợt UI; A4.8 controller/schema và bảo toàn source/data đã Passed.
- Browser native dùng Administrator; phân quyền Sales User/Guest/cross-conversation
  kiểm tra backend, chưa nghiệm thu đầy đủ UI native bằng từng Role thực tế.
- Chưa cài trên Bench/site thành viên sạch, nâng CRM, stress/đa worker, full a11y,
  Firefox/Safari, đăng nhập password/2FA thật hoặc HTTP/2 challenge mới end-to-end.
- Email site vẫn mute, không gửi SMTP thật. Không có giao vận/thu tiền thật. Schema
  Order chưa có snapshot địa chỉ/carrier nên UI không dựng thông tin này.

## Source và bàn giao

Đọc [README](../README.md), [guide](SOCIAL_WORKSPACE_GUIDE.md),
[API](SOCIAL_WORKSPACE_API.md), [KPI](SOCIAL_KPI_DEFINITIONS.md) và
[token](LONG_LIVED_PAGE_TOKEN_GUIDE.md). Manifest toàn App: `SOURCE_FILES.txt`;
danh sách thay đổi đợt này: `SOCIAL_UI_CHANGED_FILES.txt`.

Không đóng gói token/secret thật, backup, site config, env local, node_modules,
dist build, logs hoặc screenshot khách thật. Kết quả đã làm sạch có thể bàn giao;
ảnh và audit chi tiết chỉ lưu local/private tại thư mục evidence của đợt 29/11.
Vị trí: `private/social-ui-20261129/` trong site và
`%LOCALAPPDATA%/HasakiSocialInbox/handoff/social-ui-20261129/` trên Windows.
File TECHNICAL_CONTRACT.md của A4.8 đã sửa từ trước được giữ nguyên và không stage.
Xem README để đồng bộ runtime/migrate/build trên môi trường nhóm đã có App.
