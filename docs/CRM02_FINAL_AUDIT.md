# CRM02 — audit cuối trên candidate, 02/12/2026

Branch `nhi`, HEAD `14f2816`. Bản sửa chỉ ở repository và Docker độc lập. **Chưa triển khai lên crm.localhost; chưa stage, commit hoặc push.**
Kết luận tổng thể **Partial**: DEMO đã qua các suite dưới đây; LIVE, SMTP và đối chiếu metadata lịch sử còn giới hạn riêng. Không tuyên bố toàn hệ thống đã Passed.
Kết quả máy đọc: CRM02_FINAL_AUDIT_RESULTS.json (minh chứng QA lưu riêng, không đưa vào Git). Các báo cáo cũ giữ nguyên làm lịch sử, không thay kết quả vòng này.

## Môi trường và backup

- Candidate: http://hasaki-crm02-final.localhost:18005/crm/workspace.
- Cold-install nghiệm thu: http://hasaki-audit-acceptance.localhost:18008/crm/workspace; DB/Redis/volume riêng, bind loopback.
- Frappe 15.127.1, CRM 1.92.0; revision và dependency pin tại `deployment/versions.json`.
- Backup trước sửa: source ZIP 429 file đã CRC/SHA; candidate native backup lúc 13:10 ngày 02/12 gồm database gzip, config, public/private files, đã kiểm tra gzip/tar/JSON/SHA. Bằng chứng giữ private ngoài Git.
- Cấu hình JSON riêng tại private root cần backup bổ sung như CONFIGURATION; không coi native files tar là bản sao của mọi file private.
- Không restore, reset naming series, đổi secret hoặc sửa core. Runtime production giữ cờ refactor 0; site/common config đúng byte so bản trước và 359 file App runtime không đổi hash.

## Lỗi đã sửa

| Vấn đề | Cách sửa và phạm vi |
|---|---|
| Kho còn sidebar/menu của role trước | Thay render AppSidebar bằng whitelist capability server. Không chỉ CSS. Đăng xuất native và tải lại app để bỏ state của phiên trước; chặn route trực tiếp, command palette và menu cấu hình ngoài quyền. |
| Nút native vượt workflow | Adapter Button/Dropdown/AssignTo/CustomActions theo route, kể cả header teleport. CSKH không tạo Lead trực tiếp, Sales không tạo Deal trực tiếp, Kho không tạo Task tùy ý. Backend kiểm tra độc lập. |
| Role kế thừa hoặc link lạ mở hồ sơ | Controller/PQC dùng owner, assignment và quan hệ CRM Contacts→Deal→Lead; Conversation pointer không tự cấp quyền. Lead/Contact lạ được bỏ khỏi payload Messenger. Sau bàn giao mất write dù còn lịch sử read phù hợp. |
| API raw/report/auxiliary ngoài phạm vi | Kho bị chặn generic JSON/REST trước handler. Note/Call Log kiểm tra quyền hồ sơ cha; Organization không cấp cho business role. Dashboard native không tách cohort bị chặn cho nhân viên; Quản lý dùng Home/Tracking có scope. |
| Home chỉ có shortcuts, KPI chưa đủ | Metric từ dữ liệu được phép, tách business/thực hành/test; CSKH chờ trả lời theo tin cuối, Kho theo giao nhận, Quản lý tách giá trị đơn/tiền thu/còn thu/doanh thu đủ điều kiện. Không giả số khi DB=0. |
| CSKH thiếu Product/Order, vào Desk lộ menu | Product và hồ sơ da dùng route giới hạn chỉ đọc; Order liên quan qua projection. Giữ branding Hasaki. |
| Currency trống và VND gọi tỷ giá | Migrate opt-in chỉ bổ sung VND khi FCRM Settings trống, ghi audit. VND→VND=1, không gọi mạng; ngoại tệ khác vẫn giao provider native. Không sửa Deal lịch sử. |
| SLA 60 giây bị nhận diện qua tên khách | Chỉ platform Demo dùng timing ngắn; LIVE mặc định chờ 86400 giây, hậu mãi 259200 giây hoặc cấu hình operator. |
| Native save đổi Lead/Contact của Deal CRM02 | Kiểm tra identity với bản trước khi save; chặn relink sau qualification. Không đổi schema. |
| Installer không resume khi tải dependency dở | Kiểm tra revision/core sạch rồi cài đủ Python và locked Yarn kể cả source đã clone; giữ volume/env, không tắt TLS hoặc reset DB. |

## Kết quả kiểm thử cuối

| Trạng thái | Phạm vi | Bằng chứng thực tế |
|---|---|---|
| Passed | ORM nghiệp vụ 49/49 | Cả positive/negative, foreign Lead/Contact, quyền sau bàn giao, native link immutable, thu một phần, hai thứ tự giao/thu, offline VND, webhook replay và khách cũ quay lại. Rollback fixture, chặn network trong suite. |
| Passed | Browser candidate 127 kiểm tra | Năm phiên Chrome độc lập; toàn bộ nav đang render, native Create/Import, directory, URL/API/REST/report/export, Quản lý logout→Kho trong cùng browser, Ctrl+K, 0 page error. |
| Passed | Browser cold site 127 kiểm tra | Cùng script portable, dữ liệu và credentials chỉ của site cài mới. |
| Passed | CRM02 thành công qua UI cold site | 8 assertions: Marketing→CSKH→Sales→Kho→Quản lý→Kho→CSKH; tạo Pending Payment, Completed/Won khi đủ điều kiện, hậu mãi ghi bằng nút UI. Đơn mẫu `HSK-ORD-2026-02401`. Không gọi provider. |
| Passed | Sáu kịch bản cold site qua HTTP + scheduler | 31 assertions; KH02 thực sự chờ cron, Follow-up Due→Waiting→Nurture, không backdate hoặc tái dùng terminal case. KH03 Nurture; KH04 Unqualified có lý do; KH05 revision+Lost; KH06 thiếu tiền/giao thất bại không Completed/Won. |
| Passed | Atomicity/concurrency/Tracking 17 assertions | Inject lỗi chỉ trong local test process, rollback DB thật sau Contact/trước Deal và sau Order/trước Payment. Hai HTTP session Sales/Quản lý đồng thời tạo đúng một Order/Pending Payment. PDF thật sinh được; không mock PDF. |
| Passed | KPI theo từng bước | Đơn 314.000: Order +1; giá trị/còn thu +314.000; thu một phần cập nhật cash/balance, chưa tăng revenue; Delivered+Paid mới tăng đúng doanh thu; retry không tăng lần hai. |
| Passed | A4.8 HTTP 37/37 trên cả hai site | Credential tổng hợp đúng scope; master bảo toàn (chỉ User.last_active được loại); config restore đúng byte; bản ghi fixture còn lại=0. |
| Passed / Skip | Legacy flag-off | 36 Passed, 2 Skip do Thu ngân đã vô hiệu hóa; không bật lại để ép test. Luồng thay thế Quản lý nằm trong 49 ca mới. |
| Passed | Signed webhook tổng hợp | 13 Messenger +13 Tracking qua HTTP thật loopback: HMAC, raw acknowledgement, replay, edit/reaction/delivery, hội thoại chưa link CRM. Secret giả tạm, site config restore đúng byte. Đây không phải Meta LIVE. |
| Passed | Cài sạch + chạy lại installer | Stack mới từ volume rỗng, pin core/deps, install/migrate/build/branding/scheduler. 341 source file khớp repo. Lần chạy lại không đổi count Role31, Custom Field21, User12, Lead7, Deal1, Contact111, Conversation7, Message13; toàn bộ hash Order/Item/Payment/History giữ nguyên. |
| Passed | Bảo toàn giao dịch production | Toàn bộ 1262 Order,3725 Item,1221 Payment,1281 History cũ không đổi trường; frozen subset1200/3663/1200 differences0. Contact118, Product200, Call Log100, Task52, Deal34, Message91 không đổi. |
| Failed (tiêu chí strict) | Toàn bộ field cũ phải bằng baseline | Vẫn có ba delta metadata bên dưới; không bỏ qua, không chỉnh DB để làm Passed. |
| Partial | Truy nguyên metadata lịch sử | Xác định cơ chế nhận email; chưa có request trace xác định tác nhân cho User/Lead trước vòng audit. |
| Partial | Khiếu nại | Chỉ bàn giao, chưa tích hợp module của Nghi. Không xây thay. |
| Not Tested | Messenger LIVE của bản mới | Hostname callback hiện tại NXDOMAIN, candidate không có credentials. Token còn valid và Page subscription vẫn có; không đồng nghĩa LIVE nhận/gửi thành công. |
| Not Tested | SMTP/bank/carrier/refund thật | Không gửi email/thu tiền/giao hàng thật. Production mute_emails=1 dù có account outgoing; không suy diễn gửi thành công. |
| Partial / Not Tested | Bề mặt ngoài ma trận đã chạy | Chưa đi hết mọi native dialog, locale, bulk workflow; chưa chạy tấn công WebSocket cross-room. Realtime đã review tĩnh: user-targeted, payload chỉ channel, không body/PSID. Không coi review tĩnh là E2E. |

Các lần đầu có lỗi thật (foreign-link permission, header teleport, fixture idempotency, tải dependency DNS/TLS) đã sửa rồi chạy lại. Không dùng lượt lỗi làm kết quả Passed; không xóa volume để che lỗi cài đặt.

## Communication và metadata production

Baseline là SQL backup `20261201_215641`; timezone site Asia/Ho_Chi_Minh. Chỉ loại `User.last_active` trong phép so sánh, không loại cả User/Communication/Lead.

- `Communication` document kỹ thuật `oktno6n3hn`: chỉ `modified` đổi. Content, sender, recipients, reference, status, modified_by và UID giữ nguyên. Native `InboundMail.process` gặp UID đã tồn tại vẫn gọi `Communication.update_db(uid=...)`; `db.set_value` mặc định cập nhật modified. Có job pull Complete cùng khoảng thời gian và ca tái hiện bằng email tổng hợp chỉ đổi modified. Không sửa core để chặn việc nhận email, không sửa timestamp. Request trace lịch sử cho đúng lần pull không còn, nên ghi rõ mức bằng chứng này.
- Lead `CRM-LEAD-2026-00174`: `_seen`, `modified`, `modified_by` thay đổi lúc 08:27:49 ngày 02/12, trước backup audit 13:10. Các field nghiệp vụ giữ nguyên. Native add_seen đơn thuần dùng update_modified=False, vì vậy không đủ giải thích cả ba field; tác nhân chưa xác định.
- Một User khác Administrator: chỉ `last_login` đổi lúc 12:58:25 ngày 02/12, trước backup audit. Nhận định ban đầu về Administrator là không chính xác. Activity Log có Login/Success lúc12:58:25.855725 của đúng tài khoản demo nội bộ đó, cùng một Logout trước đó. Bằng chứng này xác nhận đăng nhập native, chưa xác định người hay automation gọi đăng nhập. Chủ site xác nhận không thao tác; không gán thay đổi cho chủ site hoặc sửa DB.
- 151 Lead cũ không thêm/xóa, chỉ một Lead nêu trên có metadata delta. 44 Lead liên kết email nhận không chứa Lead có delta; tập 32 Lead email đã ghi nhận trước đó được bảo toàn trong nhóm này. Không dùng source='Email' để đếm vì cấu hình hiện tại không dùng nhãn đó.

Candidate có delta riêng được giữ trong audit private: FCRM Settings VND/branding như đã cho phép; last_login của năm phiên kiểm thử; Assignment Rule do round-robin; một CRM Product chỉ tăng idx, không đổi modified/giá. Native `model/utils/link_count.py` dùng idx làm bộ đếm link và job cập nhật không đổi modified; đã tái hiện trên Product tổng hợp rồi rollback. Không loại idx khỏi strict comparison.

## Messenger hiện tại và phần còn thiếu

Gateway local phản hồi 403 với Verify Token sai; cloudflared process vẫn tồn tại nhưng hostname callback không còn DNS (resolver Windows và DNS-over-HTTPS trả NXDOMAIN). Page Token kiểm tra read-only là PAGE valid, đúng App, có pages_messaging/pages_manage_metadata; App/Page subscription vẫn 12 trường. Không in token, App Secret, Verify Token hoặc PSID.

Không tự restart tunnel hoặc đổi callback của production trong lượt audit candidate. Để nghiệm thu LIVE bản mới cần chủ site duyệt endpoint/site nhận, khôi phục một HTTPS callback còn truy cập được rồi dùng tài khoản Meta được phép gửi tin/ảnh và xác minh gửi, Delivered/Read, chống trùng, chuyển bộ phận. Không dùng kết quả signed HTTP thay phần này. Standard Access/Development giới hạn phạm vi dữ liệu theo [Meta Messenger Quick Start](https://developers.facebook.com/docs/messenger-platform/getting-started/quick-start) và [Meta Access FAQ](https://developers.facebook.com/docs/resp-plat-initiatives/individual-processes/data-handling-questions/faqs/). Không suy diễn dashboard là toàn bộ Page.

## Bằng chứng, dữ liệu thực hành và rollback

Ảnh thật, PDF, raw test reports và login manifests giữ private dưới `LOCALAPPDATA/HasakiSocialInbox/crm02-final-audit-20261202`; không đưa credentials hoặc ảnh khách vào Git. Có ảnh Home/sidebar năm bộ phận, native actions, Products/Skin, từng bước happy path. Danh mục ảnh ở `CRM02_FINAL_EVIDENCE.txt` chỉ liệt kê tên file.

Vòng nghiệm thu thêm đúng các bản ghi Demo riêng trên candidate: 9 Lead,6 Deal,6 Contact,4 Order,4 Item,7 Payment,15 History,4 Task và9 Conversation. Ledger chính xác giữ `site/private/final-audit-20261202/created-record-ledger.json`. Không xóa các hồ sơ đang dùng làm minh chứng; unit rollback và A4 fixture cleanup là phạm vi khác. Không xóa theo tên TEST/DEMO hoặc reset series.

Muốn tập lượt mới: Administrator dùng `business_demo.prepare(batch=...)` trên site Demo độc lập, khóa batch mới; không reset hồ sơ đã hoàn tất. Các bước theo CRM02_DEMO_GUIDE. Rollback chỉ source/config candidate đã backup, review managed-source trước khi đồng bộ; không restore database hoặc hoàn nguyên nghiệp vụ đã commit. Production chưa nhận bản refactor này.

## Bàn giao

Chỉ DEMO + LIVE DIRECT. Không thêm LIVE TEAM/OAuth/ngrok/Zalo/BeautyMatch, module Voucher hoặc các chỉ số CAC/ABC/CTS/CLV của thành viên khác. Báo cáo này không thay thế nghiệm thu module hasaki_reporting. Quét55 Python AST và13 JS syntax không lỗi; không thấy token/private key/cookie hoặc literal secret. Đối chiếu fingerprint của credentials và PSID đang có trên production không khớp file thay đổi nào; không xuất plaintext. Không có cache/log/backup/node_modules/file môi trường riêng trong danh sách bàn giao. `git diff --check` Passed, staged=0. Đây là kiểm tra source hiện tại, không rewrite hoặc khẳng định đã làm sạch mọi commit lịch sử.

Các file sửa cuối được liệt kê trong `CRM02_FINAL_FILES.txt`; HANDOFF_FILES là manifest toàn package.

Clone/pull, tạo cấu hình riêng bằng `scripts/Initialize-HasakiConfig.ps1`, chạy `scripts/Setup-Hasaki.ps1 -Action Up`; mật khẩu cấp riêng trong private manifest. Hướng dẫn đầy đủ và lệnh thực tế tại README/CONFIGURATION/TESTING_HANDOFF. Không sửa source core thủ công. Khi tải package lỗi DNS/TLS, sửa kết nối/CA rồi chạy lại trên volume hiện tại; không tắt xác minh TLS, xóa volume hoặc reinstall site.

Git cuối: `nhi`/`14f2816`,102 status entries (55 modified,47 untracked entries),151 file khi bung thư mục; trong đó40 file thay đổi riêng vòng audit này. `staged=0`; JSON có danh sách đầy đủ. Tổng341 file của hai Custom App trên mỗi runtime candidate/cold khớp repository sau updater cuối. Ping hai site và production đều200. Sáu trạng thái cold site vẫn giữ sau updater: KH01 Completed/Paid/Won/Closed; KH02/KH03 Nurture; KH04 Unqualified; KH05 Lost; KH06 Shipping/Pending (đã thu một phần), không Completed/Won.

Hai stack thử tải dependency18006/18007 đã dừng để giảm tài nguyên, giữ nguyên volumes/bằng chứng. Candidate18005 và cold nghiệm thu18008 vẫn chạy để chủ site kiểm tra. Không dừng hoặc đổi container production.
