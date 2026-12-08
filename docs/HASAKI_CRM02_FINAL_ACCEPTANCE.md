# CRM02 — Báo cáo nghiệm thu cuối

Ngày 05/12/2026. Repository nhánh `nhi`, HEAD `14f2816`. Chưa stage, commit, push hoặc merge. Không restore database, không đổi token/secret, không tạo DocType hoặc sửa core trong đợt này. Đây là kết quả triển khai kỹ thuật, chưa phải xác nhận hoàn tất lượt Messenger thật mới.

## Kết luận và phạm vi

Đã cập nhật App Social trên `crm.localhost:8000`, build, clear cache và restart thành công. Giữ branding chung, DEMO + LIVE DIRECT, năm bộ phận. Không phát triển LIVE TEAM/OAuth/ngrok/Zalo/BeautyMatch. Các app đã có trên site không bị gỡ hoặc cài lại. Biến thể legacy của runtime được giữ nguyên và áp dụng patch chọn lọc, không chép đè bằng toàn bộ source repo.

Dataset frozen giữ đúng **1.200 Order, 3.663 Item, 1.200 Payment**. Đồ thị TEST CRM02 đã dọn; site chính hiện **0 Conversation, 0 Message Log**, sẵn sàng nhận MID mới cùng PSID. Không tạo dữ liệu giả hoặc gửi tin mới trên site chính sau reset. Lượt kiểm thử Messenger thật mới được chủ site chọn **Chưa kiểm thử**.

**Không báo toàn bộ Passed:** phép so sánh tuyệt đối phát hiện một `Communication.modified` thay đổi, vì vậy mục audit nguyên byte là **Failed (metadata)**. Tất cả trường còn lại của Communication đó không đổi; không có hồ sơ ngoài phạm vi bị mất. Các Order/Item/Payment/Lead/Deal/Contact/Address/Product còn lại đều khớp bản chụp trước. Không sửa DB để ép Passed.

## Chức năng đã hoàn thành

- Báo giá PNG trước Contact/Deal; phiên bản bất biến, ảnh sản phẩm local, giảm giá/phí giao/hiệu lực/tư vấn viên; xem/tải/gửi theo quyền. Retry cùng phiên bản không gửi lại. Giá và giỏ được kiểm lại trước checkout. Không còn ghi chú mặc định, banner thực hành hay footer mặc định trong báo giá; ghi chú Sale chủ động nhập vẫn được giữ.
- Bộ renderer dùng chung cho xác nhận Order/Paid/Completed: PNG và PDF private, snapshot nghiệp vụ, hash kiểm nội dung, lịch sử tải/xem; outbox không gửi trùng. Chứng từ Paid dùng dữ liệu Payment thực. Chứng từ giao dịch/QR TEST vẫn ghi đúng tính chất mô phỏng, không giả hóa đơn VAT.
- Nhận diện thông tin từ nhiều tin inbound bằng rules cục bộ; tên/điện thoại/email/địa chỉ/phường/quận/tỉnh/ghi chú/phương thức. Hiển thị bằng chứng và xung đột; Sale duyệt, sửa tay, không tự ghi đè hoặc tự chốt. Không có gọi AI bên ngoài.
- COD giao được nhưng chưa thu đủ không hoàn tất. Sửa lỗi lần ghi nhận đủ sau lần giao trước chưa đủ: Payment hook không hoàn tất sớm trước khi Delivery mới được ghi trong cùng giao dịch. Banking chỉ bàn giao khi đủ tiền xác nhận; giữ simulator TEST đã có.
- Aftercare được giao đúng một CSKH đang hoạt động/Available; Sale giữ hội thoại. CSKH ghi kết quả từ Home, retry cùng kết quả không tạo trùng. Không mở quyền chat hoặc tài chính cho CSKH/Kho.
- Tracking tính báo giá trước Deal, phân biệt TEST theo signed metadata; không biến khách chưa Contact/Deal thành dữ liệu bị bỏ sót chỉ vì JOIN. Giữ aggregate scope của Marketing.
- Lượt mua mới giữ lịch sử quotation/Order cũ nhưng không dùng quotation cũ hoặc Order đã đóng làm checkout của Lead mới. Download lịch sử cần chứng minh signed PreviousJourney.
- Sửa nút PNG dùng chế độ tải file đúng MIME, tên chứng từ đúng định dạng, mở đúng attachment đã gửi. Hàng nút báo giá xuống dòng để không bị cắt khỏi dialog; không đổi theme chung.

## Ma trận kiểm thử

| Phạm vi | Môi trường/phương pháp | Kết quả | Bằng chứng và giới hạn |
|---|---|---|---|
| Bộ commerce cuối, full source repo | Docker QA độc lập; unittest ORM, savepoint rollback; provider/SMTP được mock | **Passed 25/25** | 16 ca sales flow kế thừa + 9 ca quotation/extraction/document/tracking/COD recovery/new journey; không phải Meta thật |
| Cùng bộ commerce, biến thể legacy đang chạy chính | Copy bốn module legacy sang QA trong thời gian test; flag override trong process; cuối cùng trả source QA đầy đủ | **Passed 25/25** | Không thay flag hoặc chạy fixtures vào site chính |
| Sale báo giá V1/V2, PNG bằng nút thật, extraction review, checkout đúng discount/phí, liên kết Contact/Deal/Order, direct-API denial ba vai trò | Trình duyệt Chromium trên QA, không gửi Meta | **Passed 15 kiểm tra** | `browser/results.json`; ảnh thật từ UI QA, không gọi đây là giao dịch live trên site chính |
| Kho Processing/Shipping, COD thiếu→đủ, CSKH lưu kết quả, Manager sáu mục PNG/PDF | Trình duyệt QA | **Passed 6 kiểm tra** | `browser/fulfillment-results.json`, không còn JavaScript page error |
| Năm username login, branding/Home, Messenger rỗng desktop/mobile, CSKH và Tracking | Trình duyệt site chính sau triển khai/reset | **Passed 9 kiểm tra** | `production-final/results.json`, không tạo hồ sơ nghiệp vụ và không gửi tin |
| Giao diện site chính trước reset | Trình duyệt chỉ đọc | **Passed 32 kiểm tra ở lần trước** | Xem dữ liệu TEST cũ, sau đó đã dọn; không dùng thay nghiệm thu live mới |
| A4.8 | HTTP thật trên QA: 13 Lead API + 18 WooCommerce API + 6 schema | **Passed 37/37** | Dữ liệu test còn lại0, config phục hồi nguyên byte; không phải thao tác WordPress browser hoặc giao dịch Woo thật |
| HTTPS public | Request qua Cloudflare đến gateway/backend | **Passed 6 nhóm** | GET raw 123456789/200 với6queryfields; wrongtoken/privatepaths/unsignedPOST/alteredbody bị từ chối; empty signedPOST200, không tạo message |
| Meta webhook registration | Graph read-only | **Passed** | Callback active khớp tunnel đang chạy;12 field; không đổi app/page/token/secret/quyền |
| Render quote nhiều sản phẩm | Local renderer và ảnh từ catalog chính, tên khách giả, không lưu DocType | **Passed** | PNG 1080px, ba ảnhlocal, chữ Việt và tổng VND; kiểm ảnh bằng công cụ xem ảnh. Không phải khách đã mở ảnh trên điện thoại |
| Backup trước/sau, reset đúng phạm vi và tombstone MID | Native backup + gzip/tar/zip/hash + ORM delete | **Passed** | Private manifests; không restore; reset đã xác minh ngay lúc commit |
| Frozen dataset và hồ sơ nghiệp vụ còn lại | Snapshot tất cả cột, không bỏ qua trường nào của các bảng đã chụp | **Passed cho các bảng nêu bên dưới** | Row hash đối chiếu; không sửa dữ liệu để khớp |
| Bảo toàn tuyệt đối mọi cột snapshot | Snapshot trước đến hậu kiểm cuối | **Failed — metadata** | Một Communication chỉ đổi modified; không loại trường này khỏi so sánh |
| Phân quyền role/Assignment Rule ngoài đồ thị reset | Hash tại giao dịch reset, kiểm tra UI/API sau triển khai | **Passed trong phạm vi** | Không tự nhận đã so toàn bộ User table từ đầu đến cuối; login thật có telemetry |
| Inbox/outbound/echo/read/reaction/attachment live mới → Lead → Sale → Tracking | Facebook thật | **Not Tested** | Người dùng chọn Chưa kiểm thử Messenger thật; không tự gửi thay hoặc dùng synthetic webhook làm bằng chứng |
| Banking và simulator thao tác toàn bộ bằng browser sau source cuối | Trình duyệt | **Not Tested** | Các nhánh Banking/partial/full/duplicate được kiểm ORM; tài liệu chỉ tên nút có trong source, chưa xác nhận toàn bộ lượt click mới |
| SMTP thật, ngân hàng thật, giao hàng/thu tiền thật | Provider/hệ thống ngoài | **Not Tested** | Không gửi thử bên ngoài. Simulator không phải ngân hàng thật |
| PNG mới trên điện thoại vật lý | Messenger điện thoại | **Not Tested** | Desktop render và viewport mobile không thay thế điện thoại thật |
| WordPress UI/plugin và WooCommerce UI thật | Trình duyệt dịch vụ ngoài | **Not Tested ở đợt này** | HTTP contract A4.8 đã chạy; không sửa plugin/API đã hoàn thành |
| Module khiếu nại của Nghi | Tích hợp liên bộ phận | **Partial** | Không tạo module nghiệp vụ/voucher thay thành viên khác |
| Installer toàn bộ từ Docker volume trắng cho source cuối | Clean install E2E | **Not Tested** | Đã kiểm trên Docker QA độc lập có sẵn; bổ sung kiểm prerequisite renderer và parse source. Không ghi Passed cài sạch từ đầu |
| Ảnh/report nhị phân cũ có sẵn trong working tree | Privacy review | **Not Tested đầy đủ** | Text được quét, ảnh cũ không tự xóa/sửa; phải duyệt trước stage/push |

## Đối chiếu dữ liệu site chính

| Bảng | Trước reset | Sau reset | Đối chiếu phần giữ lại |
|---|---:|---:|---|
| HSK Order | 1260 | 1257 | 1257 hàng không đổi |
| HSK Order Item | 3723 | 3720 | 3720 hàng không đổi |
| HSK Payment | 1219 | 1215 | 1215 hàng không đổi |
| CRM Lead | 151 | 144 | 144 hàng không đổi |
| CRM Deal | 34 | 30 | 30 hàng không đổi |
| Contact | 118 | 114 | 114 hàng không đổi |
| Address | 101 | 100 | 100 hàng không đổi |
| CRM Product | 200 | 200 | 200 hàng không đổi |
| HSK Social Conversation | 14 | 0 | Đã dọn đúng metadata/identity/link |
| HSK Message Log | 55 | 0 | Giữ chống trùng MID riêng, không PSID block |

Tổng site khác frozen cohort: không kết luận1257 là dataset1200 bị nhập trùng. `reconcile()` xác nhận cohort1200/3663/1200 đủ và khớp source. 44 Lead có Communication inbound email được kiểm row hash giữ nguyên, bao gồm nhóm32 Lead cũ phải bảo vệ. Các bảng còn lại khớp:1470 Comment,50 CRM Task,224 ToDo,759 Email Queue,899 File ngoài phạm vi xóa.

Đồ thị đã dọn:14 Conversation,55 Message,3 Order/3 Item/10 Order Status History/4 Payment,7 Lead/4 Deal/4 Contact/1 Address/1 Skin Profile,3CRM Task,2 Communication thuộcTEST,23 ToDo,18 CRM Notification,53 Version,13 DocShare,20 Notification Log,124 Comment,9 File metadata;8 file byte được xóa vì không còn tham chiếu. Không xóa Communication Received. Giữ38 tombstone MID ở phạm vi xử lý,54 event envelope được ẩn danh/đánh dấuIgnored; tombstone cũ có sẵn vẫn giữ. Không giữ payload nhạy cảm không cần thiết và không tạo blocklist PSID.

### Ngoại lệ metadata audit

Một Communication Received/Email tham chiếu CRM Lead ngoài đồ thị TEST có `modified` từ `2026-12-05 13:00:19.730959` sang `2026-12-05 23:00:11.771603`. Các cột còn lại, nội dung, UID, liên kết và Lead tương ứng không đổi. Job native `email_account.pull` chạy khoảng 23:00; source Frappe `email/receive.py:697–704` gặp Message-ID đã tồn tại vẫn gọi `communication.update_db(uid=self.uid)`; `Communication.update_db` gọi `frappe.db.set_value` và mặc định cập nhật modified dù UID không đổi. Đây là **suy luận phù hợp với timestamp/job/code**, chưa có trace từng câu SQL để khẳng định tuyệt đối. Không sửa core/email sync hoặc khôi phục timestamp; giữ kết quả strict Failed.

Đăng nhập browser thật có thể cập nhật User.last_login/last_active, phiên và log truy cập; đây là hành vi xác thực, không chỉnh lại DB. Không bỏ qua toàn bộ User để báo bảo toàn toàn site. Bản chụp business-before không bao phủ mọi bảng hệ thống nên không tuyên bố byte-for-byte toàn database.

## Backup, rollback và trạng thái dịch vụ

Các đường dẫn dưới đây là đường dẫn **private tương đối với site**, không phải artifact đưa GitHub:

- Backup trước: `private/backups/20261205_125938-crm_localhost-*` (DB/files/config); `private/crm02-final-commerce-20261205/source-config-before.tar.gz` lưu source và Settings encrypted riêng.
- Trước reset: `private/backups/20261205_173656-crm_localhost-*`, `source-deployed-before-reset.tar.gz`, `crm02-test-graph-before.zip` (records+filebytes, ZIP/SHA verified).
- Backup cuối: `private/backups/20261205_231029-crm_localhost-*`: DB gzip1.7MiB, public13.5MiB, private430KiB, config; bốn file có hash và kiểm đọc gzip/tar/JSON.
- Source cuối: `private/crm02-final-commerce-20261205/source-final.tar.gz` (source+site config+Settings encrypted; kiểm archive), cùng `deployed-source.json` private trên máy vận hành. Không đưa backup hoặc cấu hình này vào Git.

Rollback source có bản gốc cho cả repo và runtime (`source-before.zip`) và phần tăng cuối (`source-before-last-increment.zip`); phục hồi **chỉ những file thuộc đợt này và đúng biến thể**, build, clear cache/restart rồi kiểm tra. Không reset toàn workingtree, không chép toàn bộrepo đè legacy runtime. Muốn khôi phục đồ thị TEST đã xóa phải được chủ site chấp thuận, dùng archivecó kiểm quan hệ; không restoretoàn DB đểundo mộtđợt TEST. Đợtnày khôngchạymigration/schema nên không có rollback schema.

Main Frappe/web/worker/scheduler đã chạy lại; `bench doctor` có worker online. Public callback chỉ đi qua `/webhooks/messenger`, các đường CRM/API/private bị chặn; callback Meta vẫn active,12 field. QuickTunnel không có SLA/hostname bền vững, không hứa URL sẽhoạt động mãi mãi; không hardcodeURL tronginstaller. Token/secret bytehash Settings không đổi. Không gửi Messenger/email thật sau reset.

QA sử dụng database/Redis và Bench độc lập của stack `hasaki-crm02-final-20261130`; app gốc của stack này đang dừng, helper tạm `hasaki-final-commerce-qa` phục vụ cùng volume QA ở loopback18005/19005 bằng `bench start`. Không đổi Docker config/mount của stack chính. Đây không phải một lần cài mới từ volume trắng. Có thể xem minh chứng QA trước khi dừng helper; không xóa volume QA hoặc site chính.

Đối chiếu source cuối: 19 file triển khai khớp manifest hash. Bốn module có khác biệt legacy đã có từ trước là `crm02.py`, `workflow.py`, `commerce.py`, `tracking.py`; không tự đồng nhất cả file. Riêng hai khối khác biệt Tracking được so với archive trước và giữ nguyên. CSS branding và `messenger_events.py` khớp byte với backup trước; Git core Frappe/CRM đều không có file dirty. Các file test/đồ thị QA không được chép vào dữ liệu chính.

## Source, installer và Git

- `apps/hasaki_social_inbox/hasaki_social_inbox/aftercare.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/attachments.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/business_policy.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/commerce.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/commerce_notifications.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/crm02.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/documents.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/quotations.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/sales_checkout.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/shipping_extraction.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/social_flow.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/workflow.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/home.js`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/messenger.js`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/order.js`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/sales_checkout.js`
- `apps/hasaki_social_inbox/hasaki_social_inbox/tracking.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/workspace.py`
- `apps/hasaki_social_inbox/hasaki_social_inbox/public/social/customer_panel.js`

Ngoài các file App: `README.md`, `docs/CONFIGURATION.md`, hai tài liệu cuối này, `scripts/bench_setup.py`, `HANDOFF_FILES.txt`, `apps/hasaki_social_inbox/SOURCE_FILES.txt`, và `hasaki_social_inbox/tests/test_final_commerce.py`. Không stage operator scripts, logs, private screenshots, archive, credentials. Installer tái sử dụng quy trình cũ, bổ sung kiểm `wkhtmltopdf`/`wkhtmltoimage`; dependencies Pillow hiện có. Không thêm DocType/fixture/schema hoặc core patch. Chỉ chạy migrate cho site thành viên theo installer; site chính đợt này không cần migrate vì không đổi schema/hooks/patchlist.

137 file text thay đổi/untracked đã quét bằng exact token/secret/config password và PSID/email trong graph reset ngay bên trong Docker: **0 finding** ở lần kiểm cuối bao gồm báo cáo này; kết quả chi tiết lưu private. Pattern kiểm private key/GitHub token/Meta long token không phát hiện. Không xuất các giá trị so sánh ra terminal. Phạm vi này không chứng minh mọi lịch sử Git hoặc ảnh nhị phân cũ an toàn. Chưa stage, chưa yêu cầu commit/push; lịch sử backup mã hóa cũ không xử lý/rewrite.

`git diff --check` đạt (có cảnh báo CRLF/LF đã có từ trước). Nhánh/HEAD giữ nguyên; index rỗng. Workingtree có nhiều thay đổi đã có từ trước, không quy hết cho đợt này. Danh sách source trên mô tả phần triển khai, không phải lệnh cho phép stage toàn repo.

## Bắt đầu demo

Đăng nhập **sale** tại http://crm.localhost:8000/crm/messenger. Khi sẵn sàng, từ Facebook cá nhân được phép chủ động gửi **“Mình muốn tư vấn kem chống nắng”** đến Page. Xem [hướng dẫn từng bước](HASAKI_CRM02_FINAL_DEMO_GUIDE.md) cho COD, Banking, ngoại lệ, đổi bộ phận và thời điểm chụp ảnh. Không cần gửi ngay để hoàn thành việc bàn giao kỹ thuật; Messenger thật hiện vẫn Not Tested theo lựa chọn của bạn.
