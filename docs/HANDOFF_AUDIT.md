# Audit bàn giao Hasaki — 2026-11-29

Bổ sung hiện hành30/11: [DEMO / LIVE DIRECT](DIRECT_DEMO_HANDOFF.md).
Báo cáo dưới đây là baseline đã commit14f2816, không phải staging của thay đổi mới.

Base `nhi`, HEAD trước commit bàn giao `3286354`. Báo cáo được chốt để tạo commit local
sau khi chủ repository cho phép; SHA cuối tra bằng git log. Chưa push. Thay đổi phục vụ source handoff;
không triển khai source mới lên `crm.localhost`. Xem `HANDOFF_FILES.txt` cho danh sách staged.
Không coi báo cáo lịch sử App là kết quả kiểm thử mới.

## Passed

| Phạm vi | Minh chứng / kết quả |
|---|---|
| Source audit | Hai App là thư mục source thường, không nested Git/gitlink. Backend/frontend/DocType/hooks/assets nghiệp vụ khớp baseline runtime; khác biệt ban đầu là tài liệu/contract và JSON audit local không bàn giao. |
| Source coverage | Social có manifest SOURCE_FILES; Integration giữ đủ dataset/seeder/patch/hooks/patches.txt/tests/API schema/plugin. Bổ sung setup, config sample, constraints, version pins, synthetic masters và acceptance. |
| Phiên bản | Frappe15.127.1, CRM1.92.0 đúng commit upstream trong versions.json; App venv Python3.12.15, Node24.21.0/Yarn1.22.22; Frappe và CRM core Git sạch sau build. |
| Setup mới | Initialize-HasakiConfig + Setup-Hasaki Up trên project/Bench/DB/Redis/volumes mới; fetch core release từ source, cài thiếu App, migrate/build/start/health200. Không mượn App/site/database production. |
| Cập nhật | Setup-Hasaki Update và Install-HasakiApps (existing mode) đã chạy trên Bench riêng; backup trước migrate, không install lại App có sẵn, không thay config/provider credentials. |
| Source/config guards | Local App edit bị từ chối, không bị ghi đè; source test khôi phục đúng byte. Initialize config chạy lại từ chối, file password không đổi. |
| Backend/schema | 352 case Passed: inbox/events/settings/provider/commerce/workflow/payments/workspace/branding/tracking/permission và schema A4.8. Fixture thiếu trên site sạch được tạo trong transaction và rollback. |
| A4.8 | 13 Lead HTTP +18 Woo HTTP +6 schema Passed; cleanup đúng run-owned records qua ORM. 6 schema đã nằm trong nhóm352, không cộng thành test độc lập lần nữa. |
| Webhook/Tracking | 13 Messenger signed HTTP +13 Tracking signed HTTP Passed trên loopback thật, out-of-order/replay/receipt/reaction/attachment/unlinked scope; fake secret chỉ trên site riêng, config restore đúng byte; không Graph send. |
| CRM02 UI | 40 case Passed: Contact/Lead/Deal, sản phẩm, báo giá/PDF, Order/Payment, lịch sử, permission, cleanup; provider send bị chặn trong browser acceptance. |
| Branding/native UI | 90 case Passed, native routes/settings/menu, official logo/theme, keyboard, polling và responsive390–1920px; không iframe/core patch. |
| Tracking UI | 19 case Passed, hội thoại không CRM links và bộ lọc Live/Demo/TEST/phạm vi Meta. |
| Gateway | 9 offline cases +6 loopback integration checks Passed: PowerShell launcher dùng site/port riêng, raw GET200/challenge đúng byte, token sai403, signed POST200/tamper403, chặn CRM/API/private. Config test restore đúng byte, gateway probe đã dừng; không mở Internet hoặc đổi tunnel production. |
| Dataset sạch | Chính xác1200 Order /3663 Item /1200 Payment; tổng tiền khớp source,0 link Contact/Product/parent/Payment sai; payment_status1083 Paid/117 Pending; reconcile không drift. |
| Idempotency | Hash toàn bộ Order/Item/Payment/History giữ nguyên sau regression; migrate/seed độc lập không thêm/overwrite. Naming series không reset để ép audit. |
| First install bật demo | Site trống mới, master tổng hợp trước App install, bật hasaki_enable_demo_data trước install Integration; after_install import đầy đủ; migrate/seed lại hash không đổi. |
| Bật flag muộn | Site trống khác migrate khi flag0:0 giao dịch, Patch Log đã đánh dấu; bật flag1/migrate: after_migrate nạp đủ; migrate/seed lại hash không đổi. |
| Staged artifact |214 staged changes (213 source/docs +1 ngừng tracking backup), Social manifest181, Dataset manifest51. Export340 file từ index với core.autocrlf=true: frozen JSON giữ đúng byte, shell LF, không backup/env; Python/JSON parse và explicit-target guard Passed. |
| Stop/start |Setup-Hasaki Stop rồi Up giữ nguyên volumes, HTTP health200 sau rebuild/restart; không reset database. |
| Python package | Build wheel ngoài repository:8 frozen JSON giữ nguyên byte, patch/patches.txt/assets có trong package;97 Social package source/assets giữ nguyên byte. Không cần đường dẫn máy nguồn. |
| HTTP/Socket.IO | Site mới HTTP ping200, Engine.IO handshake200; worker/scheduler/socketio khởi động. Realtime UI qua polling đã kiểm tra riêng. |
| Backup production | Full DB/config/public/private backup mới đã đọc hết gzip/tar/JSON; source ZIP CRC và hash inventory giữ ngoài Git. Chưa restore backup. |
| Bảo toàn production |17 bảng bằng baseline, chỉ loại User.last_active. User.last_login và mọi field khác vẫn được so; Settings Messenger3 secret, site_config exact byte và source runtime giữ nguyên. Tổng Order1260/Item3723/Payment1218, gồm frozen1200/3663/1200 và giao dịch cũ, không bị thay đổi. |
| Privacy | Không có3 secret Meta hiện tại hoặc7 credential values hiện tại được so khớp trong source/lịch sử liên quan. Reports đã bỏ callback/provider ID cũ và audit hash master chi tiết; không có raw webhook/customer database trong gói source mới. |

Không cộng các suite có overlap để tạo một số tổng gây hiểu nhầm. Backend provider tests dùng
mock theo thiết kế; HTTP/browser acceptance kiểm tra đường thật trong site local, không tuyên bố
đã gửi Messenger thật trên môi trường của thành viên khác.

## Failed đã sửa và kiểm thử lại

- MariaDB client trong image mới yêu cầu TLS mặc định: image bàn giao cấu hình client cho
  database chỉ ở network riêng, không có host DB port. Lần cài sạch PowerShell sau sửa thành công.
- Working tree Windows có CRLF sau ghi file mới: chuẩn hóa LF và pin .gitattributes;
  staged export với autocrlf=true và stop/start sau sửa đều Passed.
- Bootstrap ban đầu giả định sai kiểu User availability và thiếu timezone/language của site
  chưa chạy wizard: dùng Link native và khởi tạo giá trị trống qua ORM trên isolated site.
- Các test phụ thuộc user/Deal/Task cũ: fixture rollback; test Deal dùng contacts child table native.
- Test concurrent lấy site từ thread-local: capture site trước worker; replay concurrency Passed.
- Browser mới đi tới onboarding: hoàn tất Skip setup qua UI native rồi kiểm thử; không sửa DB flags.
- Acceptance pre-install gọi bench execute khi App chưa cài và pre-create Module Def bị conflict:
  chuẩn bị master qua local source import và native Custom module; không giả installed_apps,
  không force install. Hai probe mới cuối đều Passed. Probe lỗi giữ nguyên để audit, không reset.

## Failed / blocker còn tồn tại trước publish

**Lịch sử Git vẫn chứa `backups/hasaki_site_snapshot.hskenc` (snapshot database mã hóa cũ).**
Đã stage ngừng tracking file, thêm ignore và giữ file local; không dùng file này trong setup.
Xóa ở commit mới không xóa blob ở lịch sử: clone đầy đủ vẫn tải được. Không có khóa được cấp
để kiểm chứng nội dung đã ẩn danh; không thể chứng nhận artifact này không có dữ liệu thật.
Chủ repository cần thống nhất xử lý lịch sử/retention với nhóm trước chia sẻ rộng hoặc publish.
Không tự rewrite history, force-push, rotate secret hay xóa backup local.

Secret-pattern scan lịch sử phát hiện12 vị trí api_key/api_secret trong3 JSON audit cũ:
đã đối chiếu là SHA-256 dưới field_hashes, không phải credential plaintext. Bản report mới đã
loại dữ liệu audit chi tiết đó. Scan tự động không giải mã snapshot và không chứng nhận tuyệt
đối mọi bí mật lịch sử; kết luận exact-match chỉ áp dụng các credential hiện tại đã kiểm tra.

## Not Tested / giới hạn

- Restore backup vào một site khác; rollback database/schema dưới lỗi vận hành thật.
- Live Meta OAuth/token/subscription/gửi–nhận thực, PDF/reaction/read từ tài khoản thật trên
  các site mới; không cấp/copy credentials production. Meta App Review/Publish/Advanced Access.
- Storefront WordPress/WooCommerce mới và PHP/XAMPP end-to-end; receiver HTTP A4.8 đã Passed.
- SMTP/email thật; site demo mute_emails và không có thông tin đăng nhập mail.
- Host Linux riêng, macOS/ARM64, native Windows Bench, Frappe/CRM khác versions.json.
- Stress/soak, nhiều máy khách đồng thời, hosting production Internet, named tunnel.
- Clone/pull từ remote của commit bàn giao: chưa commit/push theo yêu cầu; kiểm tra staged
  export/line endings/package là bước kiểm chứng artifact trước khi người dùng duyệt.

Full snapshot cấu hình vận hành/sales hierarchy/email của nhóm không được sao chép vào source.
Site mới có master tổng hợp phục vụ chạy module/dataset; site nhóm giữ master/pipeline đã có.
Các helper WordPress/XAMPP và báo cáo local lịch sử còn tham chiếu máy nguồn không được dùng
bởi setup hiện hành. Các entrypoint hỗ trợ dùng paths tương đối/config và bắt buộc chọn target test.

Source staged cần review cùng Technical Contract. Không stage env, credentials, database,
logs, backups, caches, node_modules hoặc evidence private. Chỉ commit/push nhi khi chủ repository
duyệt báo cáo cuối; không tự push main hoặc merge nhánh thành viên khác.

## Kiểm tra chốt commit local — 29/11/2026, khoảng 23:16 ICT

- Fetch origin thành công, origin/main vẫn3f3acd3, origin/nhi vẫn7ffa426; HEAD trước commit
  là3286354, merge có hai parent7ffa426 và3f3acd3. Hai commit branding444041d/3f3acd3
  đều là ancestor của HEAD. Không merge/fetch vào working tree hoặc đổi branch.
-213 file source/docs khớp chính xác HANDOFF_FILES.txt; thêm1 staged deletion backup =214
  thay đổi. Không có cache/log/database/env private/node_modules/helper tạm trong index.
  Cached diff check sạch. Chỉ bổ sung tài liệu trong bước chốt, không đổi source nghiệp vụ;
  không chạy lại các regression suite đã Passed.
- Quét lại toàn bộ source/staging/lịch sử liên quan, đối chiếu credential và PSID/profile
  đang có chỉ trong bộ nhớ production: không tìm thấy giá trị thật trong source được kiểm tra.
  Literal ngắn còn lại là fixture/wrong-token; số15 chữ số là giới hạn timestamp trong parser,
  không phải PSID. Các lịch sử field_hashes và backup mã hóa có giới hạn audit như phần trên.
- Backup local giữ nguyên byte, staged deletion đúng; .gitignore đã chặn backups/ và *.hskenc.
  Phương án để nhóm thống nhất: giữ lịch sử hiện có trong phạm vi truy cập hạn chế sau khi
  chủ dữ liệu chấp thuận retention, hoặc chuẩn bị repository bàn giao mới từ source đã review,
  giữ ghi nhận tác giả/nguồn và chỉ đưa các dữ liệu được phép. Đây là phương án, chưa thực hiện;
  không giải mã backup, rewrite history, force push hoặc xóa file local.

### Messenger đang vận hành: có lỗi tunnel, không phải lỗi token

- Page Token kiểm tra trực tiếp Meta API v27.0: valid, loại PAGE, đúng App/Page;
  pages_messaging và pages_manage_metadata đã cấp. expires_at=0, data-access expiry có mốc
  riêng; không coi token là bất biến/vô hạn. Không đổi secret hoặc ghi lại Settings.
- Page subscribed_apps có đúng App và12 subscribed_fields. App Page subscription active,
  callback tại Meta khớp Settings. Đây là đăng ký cấu hình, không chứng minh đường HTTPS đang sống.
- Gateway và cloudflared process identity còn khớp trạng thái. Gateway loopback chặn /crm404;
  backend local GET trả200, body đúng123456789, không JSON/redirect.
- Callback hiện tại mất DNS: máy Windows/container không resolve; DNS-over-HTTPS Cloudflare
  và Google đều trả RCODE3/NXDOMAIN. Log cloudflared: Unauthorized: Tunnel not found.
  Kết luận Quick Tunnel cũ không còn được Cloudflare chấp nhận dù process vẫn retry.
  Kiểm tra HTTPS/token-sai qua callback không thực hiện được do DNS; không ghi Passed.
- Có bằng chứng Messenger thật đã lưu:17 inbound Received,27 outbound Read,2 Sent;
  còn2 Failed lịch sử. Hội thoại Live hiện1; lần inbound gần nhất18:27 ngày29/11.
  Đây là dữ liệu đã nhận trước sự cố, không phải tin gửi/nhận mới tại thời điểm audit.
- Hiện không thể nghiệm thu inbound mới qua Internet khi tunnel mất DNS. Không gửi thử outbound
  mới hoặc yêu cầu người dùng nhắn lại trong bước commit. Khả năng gửi mới qua Send API chưa
  kiểm thử lại; token hợp lệ không thay thế thử tin thật và điều kiện cửa sổ nhắn tin.
- Tracking/backend/browser đã Passed ở suite trước, gồm scope Demo/TEST/Live và khách chưa
  liên kết CRM. Dữ liệu cũ vẫn tồn tại; dashboard không thể cập nhật tin mà webhook chưa chuyển tới.
  Không gọi refresh profile/Graph nền, không sửa record để tạo kết quả Passed.
- Phương án khôi phục tại CONFIGURATION.md: tạo lại Quick Tunnel qua gateway hiện có, kiểm tra
  hostname mới rồi cập nhật Callback URL tại Settings/Meta; giữ tất cả token. Chưa khôi phục trong
  bước commit này để bảo toàn cấu hình runtime; không đổi dịch vụ tunnel.

Phân biệt kết quả: backend/provider mock và signed HTTP là kiểm thử mô phỏng/loopback;
CRM02/branding/tracking browser là tương tác UI thật trên site độc lập nhưng chặn provider send;
các count Read/inbound nêu trên là bằng chứng Messenger thật đã lưu ở site hiện hữu. Không tuyên bố
Messenger thật hiện tại Passed. Chưa push và không sửa lịch sử; blocker lịch sử backup vẫn tồn tại.
