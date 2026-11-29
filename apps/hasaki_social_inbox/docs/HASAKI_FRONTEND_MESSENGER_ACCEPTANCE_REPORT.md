> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

> Checkpoint logic Tracking sau báo cáo này: [SOCIAL_TRACKING_DATA_AUDIT.md](SOCIAL_TRACKING_DATA_AUDIT.md). Giữ bố cục đã nghiệm thu, chỉ thêm thông báo phạm vi. Manifest và kết quả audit lượt mới nằm trong báo cáo Data Audit; các số liệu dưới đây là checkpoint frontend trước đó.

# Hasaki CRM — Nghiệm thu frontend và Messenger, 29/11/2026

## Kết luận hiện tại

Đã triển khai source trên nhánh `nhi`, đồng bộ với App đang chạy trên `crm.localhost`. Nhận ảnh thật, reaction, nhiều tin liên tiếp và gửi sáu loại tin/tệp thật đều đã có bằng chứng. Backend 319, browser shell 90, browser CRM02 40, A4.8 HTTP/schema 37, signed webhook HTTP 13, Guest ACL 14 và gateway 9 đều Passed trong phạm vi từng bộ test.

**Không kết luận toàn bộ audit Passed.** So sánh từng trường của 17 bảng, chỉ loại `User.last_active`, phát hiện `Assignment Rule.modified` thay đổi khi HTTP Lead thử kích hoạt rule gốc. Đơn TEST cũ `02499` có thêm `_comments` do liên kết ảnh chứng từ được phép. Không sửa database hoặc khôi phục timestamp để ép kết quả khớp. Dataset đóng băng vẫn khớp hoàn toàn, không mất bản ghi cũ. Nghiệm thu thẩm mỹ của người dùng và emoji nhận thật còn chưa xác nhận.

## 1. Branding và giao diện đã triển khai

- Logo Hasaki chính thức từ asset hiện có, xanh lá `#006b44`, tên **Hasaki CRM**. Giữ nguyên nút tài khoản gốc, Administrator và dropdown. Bỏ banner Hasaki trùng và masthead Frappe chèn thêm.
- Branding dùng `FCRM Settings`, `Website Settings`, hooks và extension App. Không sửa core, schema, controller A4.8 hoặc Docker. Giữ logo/favicon người dùng đã chọn tại `/private/files/logo.jpg`; hai asset công khai 512×512 có cùng SHA256, phục vụ login/PWA mà không cần quyền đọc file private. Hook không ghi đè tùy chỉnh có chủ ý.
- Đồng bộ app selector, title theo route, favicon, PWA manifest, login, Messenger Settings. Giữ route và phân quyền của app selector gốc; không thêm App thứ hai trùng chức năng.
- Sidebar desktop 210px, thu gọn 56px; mobile tải mới dùng drawer gốc 260px. Xử lý riêng trường hợp thu cửa sổ desktop xuống mobile để nhãn không bị cắt. Không có thanh cuộn sidebar thừa ở các viewport desktop đã kiểm tra.
- Dùng lại search/command palette, notification và account/Settings gốc. Bổ sung nhãn menu tiếng Việt cho chức năng App; giữ nguyên tên pipeline/native CRM theo cấu hình nhóm.
- Messenger ba cột, composer cố định, panel khách thu gọn/drawer, ảnh/PDF/reaction và trạng thái đọc. Nháp tách theo hội thoại, polling không làm mất nháp hoặc kéo người đang đọc lên/xuống. Có fallback cho ảnh hết hạn. Modal App hỗ trợ focus trap, Escape và trả focus.
- Customer pane dựa vào liên kết thực, không tự tạo Lead/Deal hoặc nhét các card rỗng. Tên Facebook và tên CRM tách riêng; thao tác đồng bộ tên/ảnh vẫn có trong menu **Tên và ảnh Facebook**.
- Tracking dùng số liệu server, 9 KPI chính, chart/status/funnel và phần bán hàng/thanh toán; có bộ lọc ngày, nhân viên, trạng thái và dữ liệu kinh doanh/TEST/nội bộ. Mặc định loại TEST, vì vậy dashboard kinh doanh có thể bằng 0. Ảnh TEST thể hiện số liệu thật, không sửa KPI để giống mockup.
- Order/Payment giữ DocType/controller hiện tại. Hiển thị trạng thái yêu cầu theo Payment thật; yêu cầu của Payment đã Paid không còn được trình bày như đang chờ thanh toán hoặc cho gửi nhầm.

Đã rà soát shell trên Messenger, Tracking, Order, Dashboard, Leads, Deals, Contacts, Organizations, Notes và Tasks, cùng dropdown, dialog, biểu mẫu, badge, bảng và responsive. Không tuyên bố đã kiểm thử mọi route/modal native CRM hoặc mọi quyền nhân viên.

## 2. Nguyên nhân thực tế mất chiều nhận và cách khắc phục

Callback cũ `historical-tunnel.invalid` trả NXDOMAIN dù tiến trình cloudflared vẫn tồn tại. Log có `Unauthorized: Tunnel not found` và `Register tunnel error`. URL `wheat-stewart-litigation-eden...` trong yêu cầu là checkpoint cũ đã ngừng hoạt động ở vòng trước. PID sống không chứng minh tunnel còn kết nối.

Đã restart đúng tiến trình cloudflared do launcher quản lý, giữ gateway đã sửa, Host/X-Frappe-Site-Name `crm.localhost` và toàn bộ token/secret. External preflight Passed, sau đó cập nhật và đọc lại App callback qua Graph API. Không cài service/watchdog, không đổi Docker/mount, không tự retry vòng lặp.

Callback tại thời điểm nghiệm thu:

`https://historical-tunnel.invalid/webhooks/messenger`

Chỉ `/webhooks/messenger` được phép. GET đúng token trả HTTP 200, body chính xác `123456789`, text/plain, không redirect/JSON/HTML; token sai 403. POST thiếu/sai chữ ký hoặc sửa raw bytes bị từ chối; POST ký đúng được chấp nhận. CRM, Settings, API tài nguyên, assets, private files và Zalo đều trả 404 qua tunnel. Gateway và launcher không đổi source trong vòng frontend này.

[Cloudflare Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) có URL tạm và không cam kết uptime. Chưa chuyển named Tunnel/ngrok, chưa Publish CRM. URL có thể đổi sau khi restart; không dùng báo cáo này như cam kết callback vĩnh viễn.

## 3. Meta và kiểm thử Messenger thật

Kiểm tra 13:09 giờ site: Graph `v27.0`, token loại PAGE hợp lệ, đúng App `APP_ID_REDACTED` và Page `PAGE_ID_REDACTED`; `expires_at=0`, data access expiry `1803687063`. Có `pages_messaging`, `pages_manage_metadata`, `pages_show_list`, `pages_read_engagement`, `leads_retrieval`, `public_profile`; không còn API access blocked. `expires_at=0` không bảo đảm token không bị thu hồi. Chỉ đọc capability một lượt, không spam API.

Page và App đều đăng ký 12 fields: messages, message_echoes, message_deliveries, message_reads, message_edits, message_reactions, messaging_postbacks, messaging_referrals, leadgen, messaging_in_thread_lead_form_submit, messaging_feedback, response_feedback. Các version webhook Messenger đọc lại khớp v27.0. App giữ Development theo quyết định chủ App; không đăng nhập Dashboard để xác minh Publish/App Review và không thử tài khoản ngoài role.

| Ca thực tế | Trạng thái | Bằng chứng |
|---|---|---|
| `HSK E2E 2911 B` từ khách | Passed | Đúng một inbound, đúng hội thoại TEST, lưu Message Log và hiển thị |
| `KHACH B1`, `KHACH B2`, `KHACH B3` liên tiếp | Passed | Mỗi nội dung đúng một inbound, provider ID không trùng |
| `TEST B1/B2/B3` gửi từ Page | Passed phân loại | Là outbound echo; không giả ghi thành tin khách |
| Ảnh khách gửi 13:38:40.813 | Passed | Webhook → DB → ảnh tải thành công trong CRM; không nhân bản |
| Reaction mới | Passed | Một event `message_reactions:Applied`, reaction được render |
| Delivery/Read/Echo | Passed | Cập nhật đúng tin; không biến receipt thành tin mới |
| CRM gửi văn bản, ảnh, báo giá PDF, phiếu đơn PDF, QR TEST, phiếu thanh toán PDF | Passed | Sáu Message có provider ID, cùng hội thoại được phép, cả sáu Read |
| Ảnh làm chứng từ thanh toán | Passed | Gắn vào đúng Order `02499`/Payment `02500`; retry trả duplicate, Payment vẫn Pending |
| Emoji nhận thật từ điện thoại | Not Tested | Chưa có nội dung emoji inbound; tin một ký tự nhận được là `n`, không được tính là emoji |
| Unicode/emoji trong composer, service, DB và UI | Passed tự động | Fixture Unicode và composer được kiểm tra trong browser suite; không thay thế Meta E2E |
| Edit/Lead Form/Feedback/referral/postback thật mới | Not Tested | Backend/signed HTTP đã kiểm tra; chưa có lượt thao tác Meta thật tương ứng |

Polling fallback 2 giây đã chứng minh tin mới tự xuất hiện, đổi thứ tự hội thoại/chưa đọc, không F5 và không gọi Graph theo mỗi poll. WebSocket end-to-end ổn định chưa được nghiệm thu. Log kỹ thuật không lưu raw payload/query/PSID; không bật lại chẩn đoán chi tiết hoặc xoay Verify Token trong vòng này.

## 4. CRM02, Order và Payment

Browser suite dùng hồ sơ giả riêng đi qua: khách chưa liên kết → Lead → Contact → Deal → sản phẩm có sẵn → báo giá PDF → Order/Payment Pending → COD/QR TEST → xác nhận TEST/PDF → ghi nhận thông tin giao hàng. Provider send bị chặn trong fixture suite và cleanup đúng bản ghi do suite tạo, không reset series.

Sáu lần gửi thật chỉ trong hội thoại TEST được chủ tài khoản cho phép. Dùng lại đúng Contact TEST, Lead `CRM-LEAD-2026-00153`, Deal `CRM-DEAL-2026-00039` và CRM Product có sẵn; không ghép khách khác.

| Bản ghi giữ lại để nghiệm thu | Trạng thái / mục đích |
|---|---|
| Order `HSK-ORD-2026-02542` + 1 Item | 314.000đ; Pending lúc tạo. Lịch sử ghi Administrator chuyển Processing lúc 14:11:31 và Shipping lúc 14:11:53; giữ nguyên, không suy ra đã giao hàng thực tế |
| Payment `HSK-PAY-2026-02543` | Paid giả lập, transaction `TEST-FRONTEND-BRANDING-20261129`; không thu tiền thật |
| Sáu Message / các File private tương ứng | Văn bản, ảnh, báo giá, phiếu đơn, QR TEST và phiếu thanh toán; ledger private ghi chính xác ID để dọn sau nghiệm thu |
| Proof Comment mới trên Order `HSK-ORD-2026-02499` / Payment `HSK-PAY-2026-02500` | Liên kết đúng ảnh inbound, chỉ bổ sung chứng từ, không đổi số tiền/trạng thái Pending |

Bộ cũ `02521/02522` và toàn bộ Transaction Demo Dataset được giữ lại. Không xóa dữ liệu nghiệm thu. QR TEST không phải mã chuyển tiền ngân hàng; không phát sinh thu tiền, giao hàng hoặc gọi đơn vị vận chuyển. Cleanup các bản ghi giữ lại cần quyết định riêng của chủ site, không chạy lệnh xóa theo prefix rộng.

## 5. Kết quả kiểm thử

| Bộ kiểm thử | Passed | Failed | Phạm vi / cleanup |
|---|---:|---:|---|
| Backend Social + branding + A4.8 schema/controller | 319 | 0 | 303 Social, 10 branding, 6 A4.8; fixture rollback |
| Browser CRM shell / branding / polling | 90 | 0 | 10 trang, command/account, title/logo/hash/favicon/PWA/login, responsive, draft/unread/reorder/Unicode; fixture còn 0 |
| Browser CRM02 nghiệp vụ | 40 | 0 | Lead/Contact/Deal/quote/order/payment/PDF/giao hàng; 0 provider send, 0 fixture còn lại |
| Mobile tải mới sau CSS cuối | 8 | 0 | Drawer gốc, tìm kiếm, chuyển menu, composer, không overflow/JS error |
| A4.8 HTTP Lead / Woo / schema | 37 | 0 | 13 + 18 + 6; entrypoint đóng gói đã chạy; cleanup 6 Lead, 11 Order, 2 Payment, 43 Event; còn 0 |
| Signed webhook HTTP | 13 | 0 | Replay đồng thời, receipt/edit/reaction đến trước, unsupported, chữ ký raw bytes; cleanup peer/event riêng |
| Guest HTTP | 14 | 0 | 12 API commerce/payment + native/overridden app selector đều 403 |
| Gateway | 9 | 0 | Host cố định, six-field query, path/method/header isolation |
| HTTPS công khai | 6 nhóm | 0 | Challenge exact, sai token, path isolation, signed/unsigned/tampered POST |
| Screenshot sau cùng | 15 + 2 TEST | 0 overflow | 1920×1080, 1440×900, 1366×768, 390×844; native lists được che |

Không cộng các hàng thành số ca độc lập: 6 ca A4.8 schema có mặt trong cả 319 và 37; mobile có phần trùng browser 90. Browser 40 được chạy ở vòng UI nghiệp vụ trước các chỉnh sửa shell/title cuối; browser 90 và mobile 8 kiểm tra shell mới, không tuyên bố đã chạy lại toàn bộ 40 sau sửa CSS cuối.

Lỗi trong quá trình hoàn thiện đã sửa: fixture branding thiếu title_prefix khi mô phỏng cấu hình tự chọn; helper A4.8 thiếu import json; fixture polling dùng nhầm external_conversation; các lỗi này được sửa và chạy lại bộ tương ứng. Không sửa database để làm test Passed. Chênh lệch audit dưới đây vẫn được giữ nguyên trong kết luận.

## 6. Backup và audit dữ liệu

Backup đầy đủ `20261129_130623-crm_localhost-*` trong `sites/crm.localhost/private/backups`: database gzip, public/private files tar và site config JSON được đọc/giải nén hết, kiểm tra thành công 4 tệp. Source trước sửa được ZIP/CRC kiểm tra; private settings, site config và branding ban đầu có snapshot riêng. Không restore database.

Baseline 17 bảng theo từng row/field SHA256, **chỉ loại `User.last_active`**. Không bỏ cả User hoặc last_login. Checkpoint audit sau HTTP regression:

| Bảng | Trước | Sau | Đối chiếu |
|---|---:|---:|---|
| HSK Order | 1259 | 1260 | +1 TEST; Order TEST cũ 02499 chỉ đổi `_comments` khi gắn chứng từ |
| HSK Order Item | 3722 | 3723 | +1 Item của TEST mới; row cũ khớp |
| HSK Payment | 1217 | 1218 | +1 Payment TEST; row cũ khớp |
| HSK Order Status History | 1271 | 1274 | +3 lịch sử của TEST mới; row cũ khớp |
| HSK Integration Event | 258 | 258 | Row cũ khớp, fixture HTTP đã dọn |
| Contact / Lead / Deal / Product | 109 / 101 / 31 / 200 | Không đổi | Mọi field row cũ khớp |
| User / Role | 6 / 28 | Không đổi | User.last_login không đổi ở checkpoint; chỉ last_active được loại |
| Assignment Rule | 1 | 1 | **Failed đối chiếu tuyệt đối: modified đổi**, các field còn lại khớp |
| Lead Status / Deal Status | 7 / 8 | Không đổi | Row cũ khớp |
| Conversation | 2 | 2 | Cập nhật watermark/last message do Meta thật |
| Message / Messenger Event | 22 / 65 | 40 / 107 | Tin/sự kiện thật; không xóa tin cũ, không sửa nội dung cũ |

**Passed:** dataset 1200 Order / 3663 Item / 1200 Payment; `matches_frozen_dataset=true`, `differences=[]`, gồm khóa tích hợp, links, tổng tiền, payment_status và lịch sử theo reconcile. Site config khớp byte-for-byte; cả ba credential mã hóa không rỗng và không đổi; orphan Message File 0; các fixture của suite đã dọn.

**Failed:** `strict_snapshot_identical=false` và `preexisting_business_unchanged=false` theo đúng phép so sánh, không đổi tên thành Passed. `_comments` là bổ sung có chủ đích; `Assignment Rule.modified` là tác động metadata của đường HTTP Lead thật. Controller Frappe gốc `AssignmentRule.do_assignment()` gọi `db_set('last_user', user)` và cập nhật modified, kể cả khi user phân công cuối cùng không đổi. Không bỏ qua field này hoặc reset timestamp. Thứ tự chứng từ có khoảng trống sau cleanup, không reset naming series.

Branding được ghi qua API ORM ở các Settings singleton, báo cáo riêng ngoài 17 bảng: FCRM brand name/logo/favicon và Website app_name/title_prefix/app_logo/favicon. Giữ logo/favicon người dùng chọn ở Settings, các field khác không bị ghi đè. Thao tác Administrator trên đơn TEST mới được ghi nhận bằng status history, không tự suy đoán người hoặc phiên đã thao tác. Nếu last_login thay đổi ở lần nghiệm thu sau, cần ghi nhận đăng nhập thực tế, không chỉnh lại DB.

## 7. Blocked, Not Tested và giới hạn

| Trạng thái | Nội dung |
|---|---|
| Failed | Audit tuyệt đối như mục 6; không ảnh hưởng tính khớp dataset, nhưng không đáp ứng tuyên bố “mọi field cũ bất biến” |
| Blocked | Page posts engagement: quyền Meta error 10 ở checkpoint trước, không retry trong vòng này; read_insights chưa xác minh, không bịa reach/impressions |
| Blocked / chưa được phép | QR ngân hàng, chuyển khoản Live; cần cấu hình/phê duyệt riêng |
| Not Tested | Emoji inbound Meta thật; edit/Lead Form/Feedback/postback/referral mới từ thiết bị thật |
| Not Tested | WordPress form trên trình duyệt và checkout WooCommerce thật end-to-end; 37 ca trên là HTTP receiver/controller của Frappe |
| Not Tested | WebSocket ổn định; polling fallback đã Passed |
| Not Tested | Meta Publish/App Review, tài khoản ngoài role; App giữ Development, không chặn phát triển |
| Not Tested | Fresh install/upgrade trên Bench thành viên; after_install/after_migrate branding chỉ có unit coverage, không tạo site hoặc cài lại App |
| Not Tested | Thu tiền COD, ngân hàng, giao hàng thực tế, stress lâu dài, Firefox/Safari, full accessibility, HTTP/2 handshake riêng |
| Pending user review | Nghiệm thu thẩm mỹ UI cuối qua screenshot thật; lời xác nhận mở PDF không được xem là duyệt UI |

## 8. Screenshot và bằng chứng an toàn

Thư mục ngoài Git: `%LOCALAPPDATA%/HasakiSocialInbox/handoff/frontend-branding-20261129`.

| Trường hợp | Ảnh |
|---|---|
| Before Messenger / Tracking | `before/messenger-{1920,1440,1366,390}.png`, `before/tracking-{1920,1440,1366,390}.png` |
| After Messenger / Tracking / Order | `after-final/{messenger,tracking,order}-{1920,1440,1366,390}.png` |
| Tracking có dữ liệu TEST | `after-final/tracking-test-{1440,1920}.png` |
| Native Leads / Deals / Contacts | `after-final/{leads,deals,contacts}-1440.png` — vùng dữ liệu khách được che |
| Mobile tải mới / drawer | `mobile/messenger-cold-390.png`, `mobile/sidebar-cold-390.png` |
| Khách chưa liên kết / Lead / Deal / Order | `native/customer-{unlinked,lead,deal,order}.png` — hồ sơ giả của fixture |
| Payment Request / QR / xác nhận / lịch sử | `native/payment-cod.png`, `payment-qr-test.png`, `payment-confirmation.png`, `payment-receipt-history.png` |
| Ảnh inbound / proof Pending | `live/inbound-image-masked.png`, `live/proof-linked-masked.png` |
| Login | `shell/login-1440.png` |

Không bàn giao ảnh before Order chưa che đầy đủ hoặc ảnh debug riêng. Ảnh after đã che tên/avatar/preview/ảnh khách và thông tin khách trong Order; giữ nhãn hồ sơ TEST giả để kiểm tra liên kết. Không đưa screenshot, ledger raw, encrypted settings, backup, SID hoặc log vào Git. Ảnh là capture trình duyệt thật, không chỉnh bitmap hoặc dùng mockup thay bằng chứng.

Evidence server: `sites/crm.localhost/private/frontend-branding-20261129` (0700; tệp 0600), gồm baseline/audit, source-before.zip, metadata capability, kết quả tests và live ledger. Không phục vụ các đường dẫn này qua tunnel.

## 9. Bàn giao source và chạy lại

Danh sách chính xác: [HASAKI_FRONTEND_CHANGED_FILES.txt](HASAKI_FRONTEND_CHANGED_FILES.txt). Manifest `SOURCE_FILES.txt` có **168** đường dẫn, Windows repository và runtime khớp nội dung. Phần việc này khác source backup ở **27** file. Không có thay đổi DocType JSON, core Frappe/CRM, A4.8 API, WordPress plugin hoặc gateway. Thay đổi Technical Contract A4.8 có sẵn trước vòng này được giữ nguyên.

Đối với App đã cài, dùng source đúng manifest, không `new-app`/`install-app`. Khi thành viên nâng App bình thường, hook after_migrate gọi branding; không ghi đè logo tùy chỉnh. Nếu chỉ áp dụng branding trên site hiện có:

```sh
bench --site SITE execute hasaki_social_inbox.branding.apply_all
bench --site SITE clear-cache
bench build --app hasaki_social_inbox
```

Không chạy migrate/schema change trên site này trong vòng frontend. Build đã chạy thành công trước chốt UI; CSS dùng hash nội dung trong URL nên cập nhật không bị kẹt cache. JavaScript build `social.bundle.YZEH6D26.js` và `messenger_settings.bundle.SU6DYHMH.js`. Credential nhập riêng tại Settings, không chia sẻ Git và không đổi callback App dùng chung khi chỉ nhận source.

```powershell
python scripts/sync_runtime.py --target "RUNTIME/hasaki_social_inbox"
python scripts/sync_runtime.py --target "RUNTIME/hasaki_social_inbox" --check
python scripts/test_crm_branding_browser.py --browser PATH_TO_CHROMIUM --output LOCAL_RESULT.json
```

Regression HTTP chỉ chạy khi chủ site cho phép, bằng credential tích hợp có sẵn, không xoay token:

```sh
bench --site crm.localhost execute hasaki_social_inbox.tests.test_a48_http_regression.run
bench --site crm.localhost execute hasaki_social_inbox.tests.test_messenger_signed_http.run
```

Runner A4.8 dùng lại cases gốc, dọn exact run-owned records bằng ORM, khôi phục site config byte-for-byte và lưu evidence private. Cases Passed không thay thế audit 17 bảng; Assignment Rule vẫn có thể cập nhật modified theo hành vi core. Không chạy lại tùy tiện trên dữ liệu nghiệm thu hoặc đặt lịch retry. Brand/browser tests không gửi Graph; giữ kết quả ngoài source.

Git kiểm tra chỉ đọc: branch `nhi`, `git diff --cached --stat` rỗng. Chưa stage, commit, push hoặc merge. Source QA không thấy secret thực tế, ciphertext, PSID, backup, môi trường hoặc log trong manifest. Các secret chỉ được so sánh trong bộ nhớ, không in giá trị.
