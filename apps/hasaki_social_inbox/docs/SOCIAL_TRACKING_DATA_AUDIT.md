# Social Tracking — kiểm tra ghi nhận dữ liệu, 29/11/2026

## Kết luận

Mọi tin Inbound hợp lệ mà Meta chuyển tới endpoint, qua xác minh chữ ký và đúng Page cấu hình, được lưu vào HSK Message Log. HSK Social Conversation được tìm/tạo theo Page ID + PSID, không cần Contact, Lead, Deal hoặc Order. Backend không kiểm tra vai trò Facebook của người gửi để quyết định có lưu hay không. Không có INNER JOIN Contact/Lead/Deal loại bỏ khách chưa liên kết trong truy vấn hội thoại/tin nhắn.

Đã kiểm chứng đường HTTP có chữ ký → Conversation → Message Log → Tracking → giao diện với hồ sơ hoàn toàn chưa liên kết; fixture được dọn đúng phạm vi. Các thay đổi chính là sửa phân loại TEST độc lập quyền mở hồ sơ CRM, thêm số liệu phân loại/chuyển đổi rõ định nghĩa ở API và thông báo về phạm vi dữ liệu. Giữ 9 KPI chính, bố cục, style, menu và quy trình đã nghiệm thu; chỉ thêm dòng thông báo theo yêu cầu, không thêm card hoặc làm lại giao diện.

**Chưa thể tuyên bố đã nghiệm thu ba tài khoản Facebook khác nhau.** Hai mã ADMIN/TESTER nhận được thuộc cùng một Page+PSID. Người dùng xác nhận tài khoản thường có tin trong Business Suite nhưng CRM không nhận. Không có mã PUBLIC trong Message Log, chưa có bằng chứng Tester độc lập đã chấp nhận role. Không giả dùng fixture để đánh dấu các ca thực tế này Passed.

## 1. Bằng chứng Meta và ba loại tài khoản

| Ca | Business Suite | Webhook / DB / Tracking | Kết luận |
|---|---|---|---|
| Tài khoản được người dùng gọi là quản trị | Người dùng xác nhận tài khoản quản trị nhận được tin | `HSK TRACK ADMIN 1509` Inbound đúng 1, sent_at 15:11:24.369, lưu lúc 15:11:24.969; Conversation và Message Log có, thuộc scope TEST | Passed đường nhận tài khoản đang dùng; App role chưa được kiểm tra trong Dashboard |
| Tester Meta App độc lập | Chưa được xác nhận | `HSK TRACK TESTER 1509` nhận đúng 1 lúc 15:12:19.817, lưu lúc 15:12:20.672, nhưng cùng Page+PSID với ADMIN | **Not Tested** bằng tài khoản Tester riêng; không tính thành tài khoản thứ hai |
| Khách không có vai trò App | Người dùng trả lời “Có xuất hiện” trong hộp thư Page/Business Suite | Mã PUBLIC không có ở Message Log; không có hội thoại Page+PSID mới tương ứng trong lượt kiểm tra. Chưa có MID/thời gian của tin khách thường để đối chiếu từng sự kiện một-một | **Blocked bởi phạm vi quyền nền tảng hiện tại / chưa nhận webhook**; không có bằng chứng backend bỏ tin vì thiếu CRM links |

Kiểm tra read-only một lượt lúc **15:17:32 giờ Việt Nam**: Graph v27.0, PAGE token hợp lệ, đúng App/Page, pages_messaging và pages_manage_metadata có, Page/App subscription đầy đủ, active và callback khớp; không API access blocked. Không đổi token, App Secret, Verify Token, subscription hoặc callback. Không ghi lại kết quả kiểm tra vào Settings để giữ nguyên private config.

Gateway hiện tại có 13 POST được nhận dạng user-agent Meta trong cửa sổ kiểm tra, tất cả upstream/response 200; log không có raw body/query/token/IP/PSID. Hai mã thử có timestamp phù hợp POST lúc 15:11:25 và 15:12:20. Message/event ledger có thêm 3 messages Applied, 1 echo Applied, 8 read Applied và 1 delivery Applied ở checkpoint; không invalid/ignored message mới ở checkpoint. Những sự kiện chưa lưu message không được dựng lại từ log rồi tạo Lead.

Theo [Meta Webhooks for Messenger — Prerequisites](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks), Standard Access nhận thông báo từ người có role App; khách ngoài role cần Advanced Access và App Review. [Meta Access Levels](https://developers.facebook.com/documentation/development/graph-api/overview/access-levels) cũng phân biệt quyền Standard và Advanced. Việc token có scope pages_messaging không chứng minh scope đã có Advanced Access. Vai trò quản trị Page và vai trò trong Meta App là hai cấu hình khác nhau.

App giữ Development theo quyết định trước đó của chủ App. Không có phiên đăng nhập Dashboard để kiểm tra trực tiếp access level/App roles, vì vậy báo cáo phân biệt **quan sát thực tế**, **xác nhận người dùng** và **giải thích phù hợp tài liệu nền tảng**. Tin có trong Business Suite nhưng không được chuyển tới App không thể tự xuất hiện trong CRM. Không đọc lách API, không scrape Business Suite, không tự thêm role, không Publish/App Review, không backfill tin khách chưa được cấp quyền.

## 2. Đối chiếu logic backend và truy vấn

| Thành phần | Kết quả |
|---|---|
| Webhook | Guest POST được phép theo thiết kế, phải đúng signature raw bytes, Page và envelope. Lỗi hạ tầng trả 503 để Meta retry, không trả 200 giả khi mất dữ liệu |
| Conversation | Khóa `services.key('Facebook', Page ID, PSID)`; cùng Page+PSID tái dùng, khác Page hoặc PSID tạo riêng; không nối khách theo tên |
| Message Log | MID có khóa deterministic; echo được hợp nhất outbound; replay/timestamp khác không làm tăng message count; attachments-only cũng được lưu |
| CRM links | customer/lead/deal để trống hợp lệ. Chỉ thao tác nhân viên rõ ràng mới tạo/liên kết CRM masters |
| visible_conversations / messages_for | get_list trên Conversation/Message, không INNER JOIN Contact/Lead/Deal; giữ quyền CRM, mode và phân công |
| Quyền nhân viên | Manager đọc toàn scope có quyền; nhân viên thường chỉ hội thoại được phân công. Khách chưa phân công vẫn được lưu, không tự mở cho mọi nhân viên |
| order_scope | Bỏ qua khách chưa Contact chỉ khi tính **Order**, không loại khỏi Conversation/received/interactions; khóa social + Contact ngăn gán đơn của khách khác |
| Lead/Deal | Đếm hồ sơ distinct và có quyền đọc; không yêu cầu hồ sơ này tồn tại mới tính tin nhắn |
| Demo | platform Demo, demo_channel Facebook và demo account đúng hợp đồng; không nhập lẫn Live |
| Business / TEST | Cùng platform Facebook (Live), tách theo hồ sơ đánh dấu TEST. App role Admin/Tester và chữ TEST trong nội dung tin không tự biến một khách thành TEST |

Lỗi phân loại đã sửa: trước đây Tracking dùng `customer_card()['is_test']`, nên nếu nhân viên đọc được Conversation nhưng không được mở Contact thì flag TEST có thể thành False và lọt vào business. Nay xét flag TEST tối thiểu độc lập quyền mở chi tiết Contact; có hỗ trợ Lead-only tên bắt đầu TEST - DEMO / TEST – DEMO. Không trả tên hoặc nội dung CRM không đủ quyền. Khách không có bất kỳ CRM link nào mặc định là Live business, không bị loại vì hồ sơ trống. Không tự suy đoán hoặc lưu role Meta theo PSID.

## 3. KPI, phân loại và chuyển đổi

Giữ công thức hiện có, bổ sung thuộc tính API theo cách tương thích:

| Trường | Định nghĩa |
|---|---|
| current.conversations | Distinct hội thoại có tin trong kỳ hoặc creation trong kỳ, sau các bộ lọc/quyền |
| current.new_conversations | Conversation.creation trong kỳ; không đồng nghĩa khách mới của toàn Page |
| current.new_inbound_conversations | Có inbound đầu tiên trong lịch sử **CRM đã ghi nhận** nằm trong kỳ; không đếm lại các tin liên tiếp cùng khách |
| current.unlinked_conversations | Hội thoại hoạt động chưa gắn Contact/Lead/Deal; vẫn có trong tổng và tin nhận |
| current.received | Inbound theo sent_at trong kỳ |
| current.sent | Outbound Sent/Delivered/Read; gồm echo hợp nhất, loại Pending/Failed |
| current.interactions | Inbound + outbound hợp lệ duy nhất + reaction/postback Applied; receipt/echo/retry không cộng như tin mới |
| response_rate | Lượt inbound liên tiếp đã được trả lời / tổng lượt bắt đầu trong kỳ, không lấy sent/received; không có lượt trả null |
| customer_stages | Mỗi hội thoại hoạt động đúng 1 nhóm: purchased → deal → lead → consulting → new, theo dữ liệu có quyền |
| conversion_rates | Cohort hội thoại tạo trong kỳ; tỷ lệ có đơn/đã thanh toán qua **mọi luồng**, kể cả direct Contact chưa có Lead/Deal; distinct hội thoại, mẫu số rỗng null |
| funnel | Giữ funnel chuỗi Lead → Deal hiện có; đây là luồng cụ thể, không dùng nó để loại direct-order khỏi conversion_rates |

Nhóm `purchased` nghĩa có đơn social không hủy với payment_status Paid, không đồng nghĩa đã giao hàng hoặc doanh thu Completed. Nhóm Deal/Lead dựa hồ sơ đọc được; consulting khi đã có phản hồi outbound hợp lệ/có Contact/status khác New; còn lại new/chưa tư vấn. Các nhóm là snapshot hiện tại, không giả tái dựng lịch sử liên kết. Các trường mới được trả qua API và ghi nhận trong báo cáo, không thêm card hoặc đổi layout đã chốt.

Ngày theo timezone site, cận dưới 00:00 và cận trên loại trừ 00:00 ngày kế tiếp. Bộ lọc nhân viên/trạng thái là snapshot hiện tại. Test cover ngày biên, scope business/test/demo, status, nhân viên có/không được phân công, retry và empty cohort. Không đặt lại creation, order_date hoặc timestamp để làm số liệu khớp.

## 4. Vì sao dashboard mặc định có thể bằng 0

Ở checkpoint ngày 29/11 sau cleanup: business có 0 hội thoại/0 inbound. TEST có 1 hội thoại, 14 inbound, 23 outbound hợp lệ trong ngày, 40 tương tác (gồm reaction/postback), phản hồi 88,9% (8/9 lượt), 2 đơn trong ngày. Hội thoại TEST đã được tạo hôm trước nên new_conversations và cohort conversion trong ngày bằng 0/null; không phải bị JOIN mất dữ liệu.

Hai tin ADMIN/TESTER cùng hội thoại đã gắn Contact TEST nên nằm trong **Kiểm thử Messenger**, không phải mặc định **Hoạt động kinh doanh**. Trong bộ lọc 7 ngày sẽ có số khác vì gồm cả ngày trước. Các giá trị tiền trong TEST là giao dịch giả lập, không phải doanh thu Page thật.

Khách thường chưa có CRM links, nếu Meta gửi webhook, được tính business ngay. Kiểm thử signed HTTP và browser đã chứng minh điều này mà không tạo Contact/Lead/Deal/Order. Không đổi nhãn hoặc xóa Contact TEST hiện có để làm dashboard kinh doanh có số.

## 5. Kiểm thử và bảo toàn

| Bộ kiểm thử | Passed | Failed | Bằng chứng |
|---|---:|---:|---|
| Backend liên quan | 222 | 0 | 25 mới + workspace/events/inbox/settings/meta/commerce/payment/branding |
| Signed HTTP unlinked → Tracking | 13 | 0 | Hai tin, một hội thoại, replay, thống kê, thiếu CRM links, signature sai, không tạo masters |
| Signed webhook HTTP regression | 13 | 0 | Chữ ký, concurrent replay, receipt/edit/reaction out-of-order, unsupported |
| Browser scope / thông báo | 19 | 0 | Khách chưa liên kết hiển thị, 9 KPI giữ nguyên, filter business/TEST, responsive 1920/1440/1366/390, Settings password, 0 JS error |
| HTTPS công khai | 6 nhóm | 0 | Raw challenge 123456789 đúng, token sai, signed/unsigned/tampered POST, cách ly đường dẫn CRM |
| Dataset reconcile | Passed | 0 | 1200 Order / 3663 Item / 1200 Payment, differences=[] |
| Khóa / duplicates | Passed | 0 | 0 nhóm Conversation trùng Page+PSID, 0 MID trùng trong hội thoại |

Các fixture ban đầu dùng Document thay vì dict và demo account không đúng contract; đã sửa fixture, chạy lại 222 ca và giữ validation gốc. Không nới validation hoặc sửa DB để ép Passed. Không dùng synthetic sender để tuyên bố Tester/public Facebook thật Passed.

Backup đầy đủ `20261129_150834-crm_localhost-*`: database gzip, public/private files tar và config JSON đã đọc hết/kiểm tra thành công 4 tệp. Snapshot source ZIP CRC và private config được lưu riêng. Không restore.

Audit 17 bảng theo từng row/field, chỉ loại **User.last_active**. Lượt này Order 1260, Item 3723, Payment 1218, History 1274, Integration Event 258 và toàn bộ Contact/Lead/Deal/Product/User/Role/Assignment/Pipeline giữ nguyên cả số lượng lẫn field cũ. Không có thay đổi last_login. Site config khớp byte-for-byte; private Settings và cả ba credential mã hóa khớp hoàn toàn.

Message 41→45, Event 111→124 là sự kiện Messenger thật phát sinh; 24 message cũ chỉ cập nhật delivery/read timestamps/modified (một delivery_status), một Conversation đổi watermarks/last message/modified. Không xóa message cũ hoặc thay nội dung. Vì vậy **strict_snapshot_identical=false** được báo cáo trung thực; **preexisting_business_unchanged=true** ở baseline mới của lượt này. Không dùng audit này để đổi verdict audit lịch sử buổi trước. Fixture còn 0, orphan Message File 0; không reset naming series.

## 6. Blocked và Not Tested

- **Blocked / giới hạn nền tảng:** nhận tin khách ngoài role khi chưa có Advanced Access; tin người dùng báo thấy trên Business Suite chưa có ở webhook/CRM. Access level và role chính xác vẫn cần Dashboard để xác minh; không tự Publish/App Review hoặc tìm đường vượt quyền.
- **Not Tested:** tài khoản Tester độc lập đã chấp nhận role; đối chiếu trực tiếp Business Suite/Dashboard bằng phiên đăng nhập. Tin PUBLIC chưa có MID/mốc thời gian đủ để trace một-một.
- **Not Tested:** stress ở ngưỡng 10.000 hội thoại/100.000 tin mỗi chunk, mọi event Meta ngoài nội dung và ảnh trong bộ hiện có, HTTP/2 riêng, Firefox/Safari. Full WordPress/Woo HTTP và CRM02 40 không chạy lại trong lượt logic Tracking này; đã có checkpoint riêng trước đó, không sửa API A4.8.
- Không kiểm thử thu tiền/giao hàng thật, không tạo đơn thật mới, không chuyển App Live hoặc công khai thêm endpoint. Không xoay token để thử sửa vấn đề role.

## 7. Source, build và bàn giao

Danh sách [SOCIAL_TRACKING_CHANGED_FILES.txt](SOCIAL_TRACKING_CHANGED_FILES.txt). Manifest 175 file, 16 file khác snapshot đầu lượt này. Source Windows repository và runtime khớp, nhánh nhi. Không schema/controller/core/API A4.8/Docker/gateway/token changes. Bundle đã build: social.bundle.YVVVSYME.js và messenger_settings.bundle.53LEFNVE.js.

```sh
bench --site crm.localhost execute hasaki_social_inbox.tests.test_tracking_signed_http.run
```

```powershell
python scripts/test_tracking_scope_browser.py --browser PATH_TO_CHROMIUM --output LOCAL_RESULT.json
python scripts/sync_runtime.py --target "RUNTIME/hasaki_social_inbox" --check
```

Các bài HTTP/browser là opt-in trên site đã cho phép kiểm thử, tạo đúng fixture giả và cleanup bằng ORM, không gửi Graph hoặc thay cấu hình. Không dùng bench run-tests để tự seed masters trên site dùng chung. Chưa stage, commit hoặc push; thay đổi Technical Contract có sẵn được giữ nguyên.

Bằng chứng ngoài Git: `%LOCALAPPDATA%/HasakiSocialInbox/handoff/social-tracking-20261129`, gồm 4 ảnh Tracking và 1 Settings đã che, kết quả browser, gateway và audit an toàn. Evidence đầy đủ ở `sites/crm.localhost/private/social-tracking-20261129`, directory 0700/file 0600. Không đưa token, raw payload, PSID, tên khách thật, database backup, môi trường hoặc log vào source.
