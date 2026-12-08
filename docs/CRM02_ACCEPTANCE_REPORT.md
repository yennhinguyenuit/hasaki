<!-- FINAL_AUDIT_20261202 -->
# Kết quả hiện hành — audit candidate 02/12/2026

Xem [CRM02_FINAL_AUDIT.md](CRM02_FINAL_AUDIT.md) và JSON (minh chứng QA lưu riêng, không đưa vào Git).
49/49 ORM,127 kiểm tra browser trên mỗi site,37/37 A4.8 trên mỗi site; cài sạch và updater đã kiểm tra.
Kết luận tổng thể Partial: LIVE/SMTP chưa nghiệm thu, strict metadata lịch sử còn Failed.
Bản refactor chưa triển khai production. Các mục dưới đây là kết quả lịch sử theo ngày, không ghi đè kết luận mới.

---

<!-- CRM02 REFACTOR 20261202 -->
# CRM02 refactor — báo cáo candidate năm bộ phận

Ngày 02/12/2026; repository nhánh `nhi`, HEAD gốc `14f2816`. Source được sửa trong repository,
**chưa đưa refactor lên crm.localhost, chưa stage/commit/push**. Bản production cũ phía dưới
được giữ làm baseline, không phải kết quả nghiệm thu của bản này.

## Nguyên nhân và thay đổi

Lỗi ban đầu đã tái hiện: Marketing đọc được Conversation nhưng không có quyền đọc CRM Lead
liên kết; summary gọi kiểm tra Lead vô điều kiện làm sập Messenger. Hàng chờ còn bị điều kiện
owner loại bỏ hội thoại mới do Administrator tiếp nhận. Bản sửa áp phạm vi chung, bỏ CRM link
ngoài quyền trước khi trả dữ liệu, giữ hội thoại chưa liên kết và đồng bộ native owner/assignment.

DocShare native có thể cấp lại quyền sau controller denial. Refactor thu hồi shares không còn
phù hợp, kiểm soát native pre-save owner sharing và giữ quyền đọc lịch sử theo giai đoạn.
Không cấp toàn bộ Lead cho Marketing, không sửa core, không bỏ validation A4.8.

Tự động hóa, quyền và thao tác người dùng được mô tả trong [mapping](CRM02_BPMN_MAPPING.md),
[ma trận](CRM02_ROLE_PERMISSION_MATRIX.md), [automation](CRM02_AUTOMATION_FLOW.md),
[UI](CRM02_UI_STANDARDIZATION.md) và [thực hành](CRM02_DEMO_GUIDE.md).

## Kết quả refactor

| Trạng thái | Phạm vi | Bằng chứng/giới hạn |
|---|---|---|
| Passed | Backup production và source trước sửa | Native DB/files/config đủ bốn artifact, gzip/tar/JSON/SHA; ZIP repository + hai runtime CRC; lưu private, không restore |
| Passed | CRM02 backend mới | 35/35 unittest độc lập, rollback fixtures; sáu kịch bản, hai thứ tự Paid/Delivered, consent, revision, chống trùng, permission/share, native Email/Hotline và Woo readonly |
| Passed | Legacy CRM02 flag0 | 36 Passed,2 Skip; các test Thu ngân cũ được thay bằng case bàn giao/Quản lý trong suite mới, không bật lại User đã nghỉ |
| Passed | Provider isolation của unit test | Meta/SMTP/bank không gửi thật; API tỷ giá native được mock riêng; không sửa currency trong DB để ép test |
| Passed | Build/migrate candidate | Installer cập nhật site độc lập, migrate, build Social, clear-cache/restart, health200; compile11 Vue templates |
| Passed | A4.8 actual HTTP | 37/37; không còn fixture, cấu hình tạm phục hồi đúng byte |
| Passed | Browser portable | 45 check; năm native username, đúng sidebar/Home, một menu active, native raw API/Desk guard, chọn hội thoại/đơn, view giao hàng/thanh toán, QR TEST Sales; không page error/provider call |
| Passed | HTTP practice portable | 31 check, gồm năm login và19 negative API cases; đối chiếu sáu kịch bản. KH02 timer và KH05 Lost được tái sử dụng, không báo là một lượt tạo mới/chờ mới |
| Passed | Bảo toàn bộ dữ liệu nền production | Frozen1200 Order/3663 Item/1200 Payment, differences0; 151 Lead cũ (bao gồm32 Lead intake email) không đổi field |
| Passed | Source runtime và credentials | Source social210/integration149 file: không sửa/mất; site_config đúng byte backup, cờ refactor production chưa bật |
| Failed — strict audit | Audit toàn DB cũ | 700 Communication có một bản ghi đổi duy nhất field modified; chưa xác định actor/cause. Không loại field này hoặc chỉnh DB. Các bản ghi giao dịch, Contact, Lead, Deal, Product, User/Role/assignment được đối chiếu không đổi |
| Partial | Tiền tệ native và dịch vụ tỷ giá | FCRM Settings.currency đang trống ở candidate và production, CRM1.92 fallback USD. Báo giá Social VND có thể gọi API tỷ giá; API từng thất bại trong lượt unit chưa cô lập provider. Unit35 mock tỷ giá, không phải proof API thật. Không sửa currency toàn site hoặc hồ sơ cũ để ép Passed |
| Partial | Khiếu nại | Có handoff; chưa tích hợp module Nghi, không xây thay |
| Not Tested | Full Messenger thật của refactor | Candidate không có credential Meta; không dùng xác nhận live của bản cũ thay proof mới |
| Not Tested | SMTP thật/carrier/bank/refund | Không gửi email/thu tiền/giao hàng thật; không tạo voucher |
| Not Tested | Cold install của installer mới nhất | Đã chạy updater/idempotence trên Docker độc lập; chưa coi đó là clone/install từ trắng |
| Not Tested | Reset chuỗi practice mới | Seeder chỉ idempotent, không reset hồ sơ đã hoàn tất hoặc chuỗi production READY |

Kết quả 35/35 là unit test, không thay HTTP/browser/Meta thật. Các lượt lỗi ban đầu (fixture Woo sai
integration key, payment request trước đổi method, API tỷ giá ngoài mạng, Home redirect) được ghi
trong lịch sử kiểm thử; không chỉnh dữ liệu thật để chuyển kết quả thành Passed.

Không còn lỗi mở trong các suite chức năng cuối. **Phép đối chiếu toàn bộ DB cũ vẫn Failed**
vì Communication.modified nêu trên; không đổi thành Passed. Không triển khai refactor lên production
khi chưa có nghiệm thu và đánh giá delta này. Các giao dịch nền và toàn bộ Lead cũ có kết luận riêng Passed.

Cần đánh giá cấu hình tiền tệ native và ảnh hưởng lên các Deal cũ trước khi thay đổi toàn site.
Không tự sửa global currency hoặc exchange_rate của hồ sơ cũ trong lượt này.

Not Tested bổ sung: chưa đi hết mọi màn hình native/tìm kiếm UI/bulk action/PDF/translation của năm role.
Không dùng smoke và unit test để khẳng định toàn bộ các bề mặt đó đã được nghiệm thu.

## Bằng chứng và an toàn

Kết quả tổng hợp không nhạy cảm: CRM02_REFACTOR_RESULTS.json (minh chứng QA lưu riêng, không đưa vào Git).
Danh sách source thay đổi của lượt refactor: [CRM02_REFACTOR_FILES.txt](CRM02_REFACTOR_FILES.txt).

Bằng chứng chi tiết/ảnh thật ở thư mục private `HasakiSocialInbox/crm02-refactor-20261201` dưới
LOCALAPPDATA và `site/private` của candidate. Không đóng gói screenshot chứa tài khoản hoặc payload
khách vào Git. Report JSON chỉ ghi số lượng/trạng thái, không credential hoặc PSID thật.

Chỉ loại User.last_active trong audit bảo toàn. Audit so với SQL backup có assertion baseline
không rỗng; lượt parser cũ không hợp lệ đã bị loại khỏi kết luận. Không restore DB hoặc reset series.

Rollback source: giữ runtime production chưa thay đổi. Sau khi chủ site nghiệm thu candidate,
rollout phải backup mới, đồng bộ đúng manifest, bật cờ và migrate/build theo CONFIGURATION.
Rollback cờ/source không tự hoàn tác một bàn giao nghiệp vụ đã commit; cần đối chiếu signed audit,
không restore toàn DB khi chưa được phép.

---


# CRM02 — nghiệm thu triển khai lên crm.localhost

Ngày 01/12/2026, nhánh `nhi`, HEAD `14f2816`. Chủ site đã duyệt candidate Docker độc lập và cho phép triển khai.
**Đã triển khai lên crm.localhost; chưa stage, commit hoặc push.** Không thêm chức năng ngoài CRM02 đã thống nhất.

## Kết quả production

| Trạng thái | Phạm vi | Bằng chứng |
|---|---|---|
| Passed | Backup | Source repository/runtime ZIP đã CRC; backup native database, public/private files và site config đủ 4 file, gzip/tar/JSON/SHA xác minh. Tất cả giữ private ngoài Git. |
| Passed | Triển khai | Đồng bộ 47 file runtime, dùng lại App đã cài và symlink/mount hiện tại; migrate, patch Skin Profile/role, build Social, clear-cache, restart và ping200. Không cài lại App, không sửa core/Docker, không restore database. |
| Passed | Guard TEST | Bổ sung scope private có thời hạn/user/prefix, chặn hội thoại và Contact cũ. Kiểm thử độc lập 404/404 trước triển khai, gồm 6 case guard mới. Không đặt hasaki_handoff_demo_site lên production. |
| Passed | Sáu kịch bản trên site thật | KH01–KH06 qua browser session riêng của 6 bộ phận, HTTP nghiệp vụ và UI native. KH02 hoàn tất bằng cron thật sau sửa cấu hình scheduler; không sửa deadline, không gọi tick thủ công. |
| Passed | UI bổ sung | Consent/skin sau convert, form Kho, chặn Completed/Won, chọn sản phẩm/cart, preview báo giá theo giá server, hai revision, tải PDF qua UI, Payment history, Order timeline, Tracking; không Vue error. |
| Passed | A4.8 | 37/37: Lead13, Woo18, schema6; cleanup chính xác bản ghi của lượt test, remaining=0, config khôi phục đúng byte. Không chạy cùng lượt ORM rollback/fixture khác. |
| Passed | Runtime | System Settings.enable_scheduler=1, site pause_scheduler=0, Bench scheduler_tick_interval=15; cron đăng ký và đã chạy, worker online. Pause cũ là nguyên nhân timeout đầu, đã ghi trong lịch sử. |
| Passed | Gateway/Meta | Giữ callback hiện có và gateway. Sau restart cuối: raw challenge200, token sai403, route CRM/API/private404, POST unsigned/tampered403, signed empty200; 6/6 kiểm tra. Meta v27.0, PAGE token đúng App/Page và quyền; credentials không đổi. |
| User confirmed | Messenger live | Người dùng xác nhận đang dùng bình thường và không yêu cầu thêm tin TEST. Không gửi thêm Meta thật. Không dùng xác nhận này thay bằng chứng fresh inbound/Delivered/Lead transition của lượt triển khai. |
| Passed | Bảo toàn | Snapshot 2026-12-01 09:54:42 +0700: 30 bảng, chỉ loại User.last_active. Không xóa record cũ; Order/Item/Payment/history/Lead/Deal/Contact/Product cũ không sửa. Frozen 1200/3663/1200, differences=0. |
| Passed | Dữ liệu để tự nghiệm thu | 6 hồ sơ đã chạy, 2 Order TEST và 3 Payment TEST; thêm 6 hội thoại READY chưa có Contact/Lead/Deal/Order/Payment. 6 user riêng, không có System Manager, mật khẩu ngoài Git. |
| Partial | Khiếu nại Nghi | Có linked handoff/outcome; module đích chưa tích hợp. |
| Not Tested | SMTP/live mở rộng | Không gửi SMTP thật (mute và không có default outgoing); không test lại tin Messenger mới hoặc Lead chuyển trạng thái qua live theo yêu cầu dừng phối hợp test của người dùng; WordPress CRM02 opt-in=0; carrier/bank/refund thật và stress hai worker. |

Không còn Failed mở trong các suite cuối. Kết quả timeout scheduler và lỗi selector harness ban đầu được giữ trong
JSON production (minh chứng QA lưu riêng, không đưa vào Git), không xóa lịch sử để báo Passed.
Kiểm thử backend độc lập/provider mock, HTTP/browser DEMO và Messenger live được ghi riêng.

## Dữ liệu phát sinh và đối chiếu

Bộ dataset gốc và giao dịch cũ giữ nguyên. Snapshot ghi 6 Lead TEST, 3 Contact khách TEST, 6 Contact nhân viên TEST,
3 Deal, 2 Order, 2 Item, 3 Payment và 2 CRM Task theo kịch bản. Các hội thoại READY chỉ có tin giả lập đầu vào.
Không reset naming series. Các hồ sơ TEST được giữ để chủ site xem lại, không dọn theo wildcard.

Site còn luồng **nhận email native đã cấu hình từ trước**: snapshot ghi thêm 32 Lead liên kết Communication
Email/Received và các File đính kèm email. Đây là dữ liệu nhận của hệ thống đang chạy, **không gắn nhãn TEST, không xuất
nội dung/địa chỉ email vào Git và không xóa để khớp số**. Số có thể tăng khi mail đồng bộ tiếp. Không có kiểm thử gửi email thật.
Assignment Rule cũ chỉ đổi modified/modified_by; nội dung rule/membership không đổi. Một Comment profile Messenger của
hội thoại TEST cập nhật nội dung/modified do đồng bộ tên/ảnh; Contact/Lead/Deal không bị đổi danh tính.

CRM Task có name kiểu số: JSON baseline dùng key chuỗi, nên phép so sánh đầu báo nhầm 50 xóa/50 thêm.
Đã chuẩn hóa **kiểu khóa định danh**, vẫn hash mọi field nguyên bản; cả 50 Task cũ khớp. Không restore hoặc sửa Task.
User cũ không đổi field nào trong snapshot cuối; last_login thật nếu phát sinh sau đó phải được ghi nhận, không reset.

Site config chỉ đổi pause_scheduler, common config chỉ thêm scheduler_tick_interval; bảo toàn Meta/App/Page/Verify Token
và mọi encrypted credential. Core Frappe/CRM Git sạch sau triển khai. Migrate chỉ thêm Skin Profile/permissions; transaction
DocType/controller/schema/API A4.8 giữ nguyên. Không có LIVE TEAM/OAuth/ngrok/Zalo/BeautyMatch/Voucher.

## Ma trận quyền thực tế

| Bộ phận | Tư vấn | Xác nhận tiền CRM02 | Đọc Skin Profile KH01 | Native write frozen theo quyền sẵn có |
|---|---|---|---|---|
| Manager | Có | Có | Có | Có |
| Marketing | Không | Không | Không | Không |
| CSKH | Có | Không | Có | Có |
| Sales | Có | Không | Không sau bàn giao KH01 | Có |
| Kho | Không | Không | Không | Không |
| Thu ngân | Không | Có | Không | Không |

Ma trận được đọc trực tiếp qua native permission checks, không ghi thử lên dataset. Manager/Sales/CSKH giữ role chung
đã có theo Technical Contract/A4.8; không âm thầm đổi quyền của các role này. Guard private chỉ giới hạn DEMO API,
không thay thế quyền native Desk. Khi thực hành phải mở đúng hồ sơ READY/TEST; chủ site quản lý hoặc tắt các user sau nghiệm thu.
176 file package runtime đã đối chiếu khớp source; gateway không bị ghi đè. Test harness và tài liệu App cũng đã đồng bộ.

## Ảnh giao diện production và cách tự kiểm tra

| Bước | Ảnh thực tế |
|---|---|
| Ack/Available/owner | Tiếp nhận (minh chứng QA lưu riêng, không đưa vào Git) |
| Reply/consent/convert | Contacted (minh chứng QA lưu riêng, không đưa vào Git), consent (minh chứng QA lưu riêng, không đưa vào Git), convert (minh chứng QA lưu riêng, không đưa vào Git), skin giữ liên kết (minh chứng QA lưu riêng, không đưa vào Git) |
| Sales/product/quote | Sản phẩm (minh chứng QA lưu riêng, không đưa vào Git), preview (minh chứng QA lưu riêng, không đưa vào Git), hai revision (minh chứng QA lưu riêng, không đưa vào Git) |
| Order/Payment/handoff | Pending (minh chứng QA lưu riêng, không đưa vào Git), Thu ngân (minh chứng QA lưu riêng, không đưa vào Git), Paid chờ giao (minh chứng QA lưu riêng, không đưa vào Git), payment history (minh chứng QA lưu riêng, không đưa vào Git) |
| Delivery/Completed/Won/aftercare | Đủ điều kiện (minh chứng QA lưu riêng, không đưa vào Git), Order (minh chứng QA lưu riêng, không đưa vào Git), aftercare (minh chứng QA lưu riêng, không đưa vào Git), đóng outcome (minh chứng QA lưu riêng, không đưa vào Git) |
| Timer/follow-up/exhaustion | Waiting (minh chứng QA lưu riêng, không đưa vào Git), Task due (minh chứng QA lưu riêng, không đưa vào Git), Nurture (minh chứng QA lưu riêng, không đưa vào Git) |
| Các nhánh khác | KH03 (minh chứng QA lưu riêng, không đưa vào Git), KH04 (minh chứng QA lưu riêng, không đưa vào Git), KH05 (minh chứng QA lưu riêng, không đưa vào Git), KH06 (minh chứng QA lưu riêng, không đưa vào Git) |
| Social Tracking | Tracking (minh chứng QA lưu riêng, không đưa vào Git) |

Ảnh chụp trên crm.localhost bằng Playwright, chỉ hiển thị dữ liệu giả. Tracking trong ảnh gồm hội thoại DEMO có trước;
không gọi tổng của ảnh là đúng sáu hồ sơ hoặc toàn bộ khách Facebook Page. Bộ READY được thêm sau lượt chụp cuối.
Mở [hướng dẫn](CRM02_DEMO_GUIDE.md) để lấy tài khoản, Link từng hồ sơ và email giả cần dùng. Mật khẩu chỉ cấp local private.

## Bàn giao và rollback

README, CONFIGURATION, App inventories, DocType JSON/patch/hooks/permissions và installer đã cập nhật.
Thành viên dùng installer DEMO + LIVE DIRECT hiện có; không cần scope production riêng của chủ site để cài site độc lập.
Scope nghiệm thu trên site hiện tại hết hạn 2026-12-08 09:28:17.316286; quá hạn vẫn xem được dữ liệu, thao tác DEMO nghiệp vụ bị chặn.
Không tự gia hạn hoặc ghi secret vào repository. Danh sách thay đổi (minh chứng QA lưu riêng, không đưa vào Git).

Nếu sự cố: dừng đúng chức năng CRM02, dùng source/assets backup của cửa sổ này, migrate/cache/restart theo tình trạng đã rà soát;
giữ Skin Profile và dữ liệu phát sinh để xử lý, không drop schema hoặc restore toàn DB. Không sửa token/history.
Trong lượt này không cần rollback database và không sửa dữ liệu để ép Passed. Chờ chủ site kiểm tra UI trước mọi stage/commit/push.

---

## Hồ sơ Docker độc lập trước triển khai (lịch sử)

Triển khai ngày 30/11/2026, rà soát cuối ngày 01/12/2026 (giờ Việt Nam), nhánh `nhi`, baseline `14f2816`. Source CRM02 đã hoàn thiện và kiểm thử trên
Docker độc lập. **Chưa triển khai candidate lên crm.localhost; chưa stage, commit hoặc push.**
Production tiếp tục dùng source hiện hành và Messenger LIVE DIRECT. Branding Trâm được giữ.

## Kết quả theo lớp kiểm thử

| Trạng thái | Phạm vi | Bằng chứng |
|---|---|---|
| Passed | Backend | 398/398 case; gồm 38 case CRM02. ORM, unit và provider mock; fixture rollback, không gọi Meta thật. |
| Passed | Cold install bản cuối | Docker/DB/Bench/volume mới, site hasaki-crm02-final.localhost, HTTP18005. Cài Frappe 15.127.1, CRM 1.92.0 và hai App từ source; migrate, build native/App assets, branding, cron và health. Core Git sạch. |
| Passed | CRM02 trên site cài mới | 38/38 ORM case; đủ DocType, patch, role và guard; frozen reconcile khớp. Không dựa vào App đã cài trên production. |
| Passed | Login và DEMO cold | Mật khẩu private riêng, đăng nhập native, nhận và gửi qua composer UI thật, không có Meta credentials, không Vue error. |
| Passed | Installer chạy lại | So hash toàn bộ record/field của 12 bảng trước/sau Update: không đổi; mật khẩu private giữ nguyên. Migrate/build/restart và scheduler vẫn hoạt động. |
| Passed | A4.8 HTTP/schema | 37/37: Lead13, Woo18, schema6. Chạy trên runtime candidate đã restart. Config khôi phục đúng byte, không còn record do lượt test tạo. |
| Passed | Signed webhook HTTP | 13 Messenger + 13 Tracking: chữ ký sai/tamper403; raw200; receipt/edit/reaction đến trước message; bốn request replay đồng thời chống trùng; inbound chưa có Contact/Lead/Deal vẫn được thống kê. Synthetic provider config khôi phục đúng byte. |
| Passed | KH01–KH06 | Session thật của manager/Marketing/CSKH/Sales/Kho/Thu ngân; HTTP nghiệp vụ + UI native/consent/progress. KH02 chạy cron theo thời gian thật, không backdate DB hoặc gọi tick thủ công để thay bằng chứng. |
| Passed | UI cuối | Native Completed/Won trả ValidationError; Kho gửi form giao thất bại; Order Shipping/Payment Pending giữ đúng; hồ sơ da sau convert hiển thị; Tracking có số liệu DEMO và khách chưa liên kết; task hiển thị mục đích nghiệp vụ thay mã hash; không Vue error. Kiểm tra UI và build lại ngày 01/12 sau thay đổi nhãn. |
| Passed | LIVE DIRECT hiện hành | Nhận đúng một “HSK CRM02 VERIFY 3011” và một ảnh; gửi một tin TEST từ CRM, Meta báo Read, cùng provider ID chỉ có một Message Log. Tracking scope TEST có hội thoại. Đây là transport trên production, chưa chứng minh toàn bộ nghiệp vụ candidate chạy LIVE. |
| Passed | Gateway/HTTPS | Giữ gateway allowlist; tunnel mới đã DNS/HTTPS/raw challenge/aux-query, token sai và POST signature kiểm tra thực tế. Route ngoài webhook bị chặn. Meta xác minh callback mới, giữ 12 trường, không xoay credential. |
| Passed | Dataset production và cold | 1200 Order / 3663 Item / 1200 Payment; đối chiếu từng nội dung/liên kết/tổng/trạng thái với frozen manifest, differences=0. |
| Partial | Bàn giao khiếu nại Nghi | Task/outcome lưu link Lead/Contact/Deal/Order và handoff metadata. Chưa có module đích trên site; người dùng bàn giao theo quy trình nhóm. |
| Not Tested | SMTP/WordPress CRM02 thật | Site mute email, chưa có default outgoing SMTP được nghiệm thu. WordPress CRM02 giữ opt-in=0. Không gọi enqueue là gửi thành công. A4.8 API là suite riêng đã Passed. |
| Not Tested | Phạm vi ngoài đồ án TEST | Giao hàng/thu COD/chuyển khoản/refund thật; khách ngoài quyền Meta; stress race Payment/timer hai worker; mọi nút của mọi form Desk; rollout/restore production. |

JSON đã làm sạch: CRM02_IMPLEMENTATION_RESULTS.json (minh chứng QA lưu riêng, không đưa vào Git).
Các kết quả API mô phỏng, trình duyệt, cron thật và Messenger thật được ghi thành từng lớp riêng.

## Tám kiểm tra audit được chạy lại

| Kiểm tra | Trước sửa | Candidate |
|---|---|---|
| Ready to Close không tự Paid | Passed | Passed; Pending giữ nguyên đến khi đối soát |
| Lost cần lý do | Passed | Passed, giữ native validation |
| Một lịch follow-up/cycle với request ID khác nhau | Failed | Passed, marker xác định + lock Lead |
| Reply → Contacted + đóng task của chu kỳ | Failed | Passed; không mở lại Converted/terminal/Nurture tự ý |
| Native convert giữ Contact/Deal và status Converted | Partial | Passed, hook trong App; không sửa core |
| Aftercare chỉ sau giao dịch đủ điều kiện | Failed | Passed; một task/Order, lưu lại Order không nhân task |
| Won phải có giao nhận và thu đủ | Failed | Passed cả ORM và native HTTP ValidationError |
| Completed khi chưa đủ tiền | Failed | Passed; tổng Paid thực, không dựa cờ payment_status hoặc ảnh chứng từ |

Audit gốc **2 Passed / 5 Failed / 1 Partial** được giữ tại
[baseline](crm02-audit/CRM02_BASELINE_ACCEPTANCE_REPORT.md) và
JSON audit gốc (minh chứng QA lưu riêng, không đưa vào Git). Không xóa hoặc sửa Failed lịch sử thành Passed.
Mapping bao phủ 16 Task, 5 Gateway, 9 Event, 31 Sequence Flow và 10 Message Flow ở
[CRM02_BPMN_MAPPING.md](CRM02_BPMN_MAPPING.md).

## Sáu kịch bản và ảnh thật

| Mã | Kết quả | Ảnh native CRM trên Docker độc lập |
|---|---|---|
| KH01 | Passed: ack/Available, reply, consent, Contact, convert, Sales, hai báo giá/PDF, Pending, Cashier/Kho, Paid+Delivered, Completed/Won, hậu mãi/outcome | Tư vấn (minh chứng QA lưu riêng, không đưa vào Git), báo giá sửa (minh chứng QA lưu riêng, không đưa vào Git), Paid chờ giao (minh chứng QA lưu riêng, không đưa vào Git), aftercare (minh chứng QA lưu riêng, không đưa vào Git), Skin Profile giữ liên kết (minh chứng QA lưu riêng, không đưa vào Git) |
| KH02 | Passed: contact thật → wait60s → cron tạo một task, due60s/notification → actual retry một lần → cron Nurture/đóng task | Waiting (minh chứng QA lưu riêng, không đưa vào Git), đến hạn (minh chứng QA lưu riêng, không đưa vào Git), Nurture (minh chứng QA lưu riêng, không đưa vào Git) |
| KH03 | Passed: chưa sẵn sàng → Nurture, không Lost | KH03 (minh chứng QA lưu riêng, không đưa vào Git) |
| KH04 | Passed: Unqualified kèm lý do | KH04 (minh chứng QA lưu riêng, không đưa vào Git) |
| KH05 | Passed: quote/Negotiation → từ chối rõ → Lost kèm lý do | KH05 (minh chứng QA lưu riêng, không đưa vào Git) |
| KH06 | Passed: từ chối consent, vẫn tư vấn; thu một phần + giao Failed giữ ngoại lệ; Kho nhập lại kết quả qua UI | KH06 (minh chứng QA lưu riêng, không đưa vào Git) |

Tracking DEMO cuối (minh chứng QA lưu riêng, không đưa vào Git) và
login/gửi DEMO sau cold install (minh chứng QA lưu riêng, không đưa vào Git).
Ảnh chụp trực tiếp bằng Playwright, không dùng preview. Dữ liệu trong ảnh là TEST/synthetic.
Tracking trên site thử có cả fixture các lượt chạy trước; không gọi số tổng của ảnh là chỉ sáu khách.
Ledger từng lượt giữ private, có tên riêng; các case DEMO được giữ để nghiệm thu, không phát tán DB qua Git.

## Bảo toàn production và credentials

Backup source ZIP được kiểm tra CRC; native database+public/private files+config đủ bốn file,
đã đọc kiểm tra gzip/tar/JSON và SHA-256. Backup/config/ledger/credentials chỉ nằm private ngoài Git.

Đối chiếu 17 bảng với baseline trước triển khai, chỉ loại **User.last_active**. Không bỏ cả User hoặc
trường khác. Order/Item/Payment/Status History, Contact, Lead, Deal, Product, Rule, pipeline, Role và User
không thêm/xóa/sửa. Tổng production 1260 Order / 3723 Item / 1218 Payment gồm frozen dataset và giao dịch cũ.

Social có thay đổi được phép: 4 Message mới (marker, ảnh, tin xác nhận ngày 30/11 và một tin TEST sau khôi phục ngày 01/12), 14 Messenger Event,
27 Message cũ cập nhật delivered_at_ms/read_at_ms/modified, một Conversation cập nhật watermark/last_message_at/modified.
Đã xác minh tất cả thuộc đúng hội thoại TEST của chủ site. Không sửa database để xóa những chênh lệch này.
Administrator.last_login trong baseline giai đoạn này không đổi; lịch sử đăng nhập thật ở audit trước được giữ nguyên.

Site config giữ đúng byte. Messenger Settings chỉ đổi public_callback_url và last_capability_check.
Page Token/App Secret/Verify Token và các encrypted fields giữ nguyên. Meta debug xác nhận PAGE token hợp lệ,
App/Page khớp, pages_messaging/pages_manage_metadata có quyền, v27.0/12 fields khớp, API không blocked.
expires_at=0 là Meta không trả thời điểm hết hạn cố định; token vẫn có thể bị thu hồi hoặc mất quyền.
Hostname tunnel hiện hành đọc tại Settings; không hardcode callback nhất thời vào source/installer.

## Lỗi phát hiện trong quá trình kiểm thử đã xử lý

- Cold install đầu tiên chưa bật System Settings.enable_scheduler. Installer hiện gọi enable-scheduler một lần
  cho site DEMO nó quản lý, giữ pause/disable do operator chọn ở các lần sau. Đã dựng lại một stack rỗng bằng bản sửa,
  xác nhận cron active, và chạy đủ chu kỳ theo thời gian thật trên stack nghiệp vụ.
- Cache hook cũ sau bổ sung permission gây một assertion quyền frozen thất bại. Clear-cache theo quy trình cập nhật,
  kiểm thử lại 38/38 và full398/398. Không sửa record nghiệp vụ để làm Passed.
- Các lỗi selector/ảnh chụp trước khi API xong được sửa trong harness; UI cuối có kiểm tra response và số liệu.
  Bài kiểm tra timer dùng clock injected được giới hạn riêng fixture; bằng chứng real cron chạy riêng không mock thời gian.
- A4.8 cleanup trước đây vướng ToDo/CRM Notification/feed. Helper chỉ thu hồi record tham chiếu thuộc đúng run qua ORM,
  giữ controller/link hooks; 37 case cuối không để lại record và không reset naming series.

Không có Failed còn mở trong các suite cuối nêu trên. Các Partial/Not Tested vẫn giữ nguyên phạm vi.

## Kiểm tra vận hành bổ sung ngày 01/12/2026

Quick Tunnel cũ hết khả năng phân giải sau đêm: DNS local, Cloudflare DoH và Google DoH đều trả NXDOMAIN,
dù tiến trình cũ vẫn còn. Lần tạo lại đầu tiên gặp HTTP 429 / mã Cloudflare 10000; không retry liên tục.
Sau khi chờ, một lần thử có giới hạn đã thành công. Gateway hiện tại và allowlist chỉ webhook được giữ nguyên.
Callback mới đã được Meta xác minh tự động, đọc lại đủ 12 trường và callback_matches=true.
Không cần người dùng cập nhật Dashboard thêm tại thời điểm kiểm tra; URL hiện hành xem ở Messenger Settings.
Quick Tunnel vẫn là dịch vụ tạm thời, không bảo đảm hostname còn dùng được sau khi tiến trình hoặc máy dừng.

Một tin TEST riêng sau khôi phục đã được gửi vào đúng hội thoại đã được chủ site cho phép:
Meta báo **Delivered**, provider ID có đúng một Message Log, echo/receipt được nhận và Tracking ngày 01/12
có 1 hội thoại hoạt động / 0 tin nhận / 1 tin gửi / 1 tương tác. Không có inbound mới nên tỷ lệ phản hồi
ngày này là null, không trình bày thành 100%. Bằng chứng tin khách và ảnh inbound thuộc ngày 30/11;
inbound mới sau lần khôi phục ngày 01/12 là **Not Tested**. Không gửi lặp để tạo bằng chứng.

Meta API v27.0 hiện không blocked; PAGE token hợp lệ, đúng App/Page, có pages_messaging và
pages_manage_metadata; token và thời hạn truy cập dữ liệu chưa hết. Không thay token/secret/quyền App.
Build nhãn task cuối đã đồng bộ trên cả hai stack độc lập; UI kiểm tra lại Passed, không Vue error.
Backend không đổi sau suite 398/398 nên không chạy lại toàn bộ regression chỉ vì thay nhãn hoặc tài liệu.

## Source, bàn giao và triển khai tiếp

App thêm HSK Skin Profile, permissions/patch, CRM02 orchestration và panel dùng CSS hiện có; không thay branding,
không thêm Order/Payment DocType, không sửa controller/schema/API A4.8 hoặc core. Role mới chỉ ghi đơn Social được
bàn giao; Kho không sửa tài chính; không mở quyền ghi frozen/Woo cho role mới. Strict seeder chỉ chấp nhận bốn
hook Order/Payment đã duyệt với source hash; manifest/data frozen không đổi. Không có Zalo/BeautyMatch/TEAM/OAuth/ngrok.

Giữ 26 thay đổi DEMO+DIRECT trước đó bằng backup và đồng bộ source có kiểm tra hash/local edits.
Inventory ở HANDOFF_FILES.txt, App SOURCE_FILES.txt; config keys/migration/setup được đóng gói.
Chưa stage/commit/push; HEAD giữ 14f2816. Không chạm lịch sử backup mã hóa.

Hướng dẫn cài mới/cập nhật và sáu kịch bản: [CRM02_DEMO_GUIDE.md](CRM02_DEMO_GUIDE.md).
Sau nghiệm thu mới thực hiện cửa sổ triển khai lên crm.localhost: xác minh backup/reconcile → đồng bộ source đã duyệt
→ migrate/build/clear-cache/restart → kiểm tra role/Available/scheduler → smoke TEST và A4.8 → so dữ liệu.
Không chạy synthetic bootstrap/demo_users lên production. Chỉ bật WordPress CRM02 sau SMTP/intake riêng đã nghiệm thu.
Nếu lỗi: dừng CRM02, rollback source/assets liên quan về backup; giữ DocType/dữ liệu thêm mới để rà soát,
không drop schema, tự restore toàn DB hoặc xoay token.

## Cập nhật đăng nhập Username DEMO — 01/12/2026

Theo yêu cầu chủ site, sáu User hiện có giữ nguyên email và dùng Username native của Frappe:
Marketing `mkt`, CSKH `cskh`, Sales `sale`, Kho `kho`, Thu ngân `thungan`, Quản lý `quanly`.
Mật khẩu thực hành ban đầu `demo` chỉ cho sáu tài khoản DEMO local. Không tạo User mới trên crm.localhost.
Chỉ bật Allow Login using User Name; Enable Password Policy=1 và Minimum Password Score=2 giữ nguyên.
Không sửa core, frontend, Role, Permission, Assignment Rule, availability, Meta config hoặc site_config.json.

| Kết quả | Kiểm tra | Minh chứng |
|---|---|---|
| Passed | HTTP login sáu Username | 6/6 HTTP 200; get_logged_user đúng email của mỗi bộ phận |
| Passed | Form đăng nhập native trên Chrome | 6/6 nhập Username/password trực tiếp tại /login và mở được Messenger Demo |
| Passed | Idempotence trên crm.localhost | Gọi lại cấu hình không đổi Username hoặc hash mật khẩu; không tạo User |
| Passed | Bước tài khoản installer trên Docker độc lập | hasaki-crm02-final.localhost có đủ sáu User; quản lý được tạo khi còn thiếu; chạy lại không trùng |
| Passed | Chốt chỉ dành local DEMO | 6/6 từ chối: DEMO tắt, hostname public, email không mute, người gọi không phải Administrator, site không có grant, Username trùng |
| Passed | Giữ mật khẩu sau lần opt-in | Đổi mật khẩu một User fixture trên site độc lập; chạy lại updater vẫn giữ; rollback transaction test khôi phục fixture |
| Passed | Bảo toàn dữ liệu | 20 bảng đối chiếu: 0 sửa/xóa/thêm bản ghi nghiệp vụ; Contact/Lead/Deal/Order/Payment/Message và Task nguyên vẹn |
| Passed | Dataset frozen | Reconcile 0 khác biệt; 1.200 Order, 3.663 Item, 1.200 Payment |
| Passed | User và quyền | Sáu User giữ Role/Available/email; Administrator không đổi; hash mật khẩu mọi User khác không đổi |
| Passed | Không email, không tin thật | Email Queue phát sinh trong cửa sổ kiểm thử: 0; không thao tác gửi Messenger hoặc SMTP |
| Not Re-run | A4.8/CRM02 nghiệp vụ toàn bộ, full Docker build/install từ đầu | Lượt này chỉ thay cấu hình đăng nhập và installer tài khoản; không đổi controller, schema, frontend hoặc nghiệp vụ; kết quả trước vẫn giữ theo ngày chạy gốc |

Sáu User có last_login/last_active cập nhật do đăng nhập thật để kiểm thử; username/modified đổi do cấu hình được duyệt.
Không chỉnh ngược các trường audit để ép Passed. System Settings thay allow_login_using_user_name và modified.
Runner trình duyệt lần đầu chờ nhầm URL /api/method/login; form native thực POST /login.
Đã sửa runner kiểm thử, không sửa ứng dụng; lượt kiểm tra form cuối 6/6 Passed.
Một negative test đầu trên Docker độc lập thiếu module demo_acceptance trong bản source thử đồng bộ từng file;
đã đồng bộ dependency có sẵn trong gói App và chạy lại đủ sáu chốt: Passed. Không ảnh hưởng site chính.

Hướng dẫn tại CRM02_DEMO_GUIDE.md và CONFIGURATION.md đã cập nhật. Installer vẫn dùng demo_users,
thêm manager và gọi helper configure_demo_logins; helper không whitelist, không tạo hệ thống xác thực mới.
Marker private/crm02_username_logins.json giúp cập nhật sau không tự reset mật khẩu đã đổi.
Mật khẩu Administrator/demo@hasaki.example, Page Token, App Secret, Verify Token giữ nguyên.
Backup cấu hình đăng nhập/hash cũ và bằng chứng chi tiết nằm trong private local ngoài Git.
Chưa stage, commit hoặc push.

## Mở bản candidate để kiểm tra

Bản kiểm thử độc lập: http://hasaki-crm02-final.localhost:18005/crm/workspace.
Đăng nhập lần lượt mkt, cskh, sale, kho, quanly; mật khẩu local hiện có giữ nguyên, không đưa vào Git.
Sáu hồ sơ practice đã có kết quả kiểm thử, không phải sáu hồ sơ mới chưa xử lý. Có thể xem lại quyền,
chứng từ, ngoại lệ và thử retry chống trùng. Không reset chúng bằng tiện ích READY cũ.
Site crm.localhost vẫn chạy source trước refactor; không dùng nó để kết luận bản sửa mới đã live.

## Bổ sung 03/12/2026 — Messenger COD / Banking

Đã triển khai auto Lead theo Page/PSID, profile khách và người nhận riêng, checkout atomic, COD release ngay/Banking đủ tiền mới release, outbox sau commit và simulator chỉ TEST. Xem [biên bản chi tiết](MESSENGER_SALES_FLOW_ACCEPTANCE.md), gồm kết quả độc lập/site chính, reset riêng Nhi, bảo toàn frozen dataset, audit metadata Partial và các mục live/SMTP/ngân hàng Not Tested. Không thay thế kết quả lịch sử trong tài liệu này.
