> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

# Cập nhật nghiệm thu frontend/Messenger — 29/11/2026, sau 14:18

Báo cáo hiện tại: [HASAKI_FRONTEND_MESSENGER_ACCEPTANCE_REPORT.md](HASAKI_FRONTEND_MESSENGER_ACCEPTANCE_REPORT.md).

- 319 backend, 90 browser shell, 40 browser CRM02, 37 A4.8 HTTP/schema, 13 signed HTTP, 14 Guest ACL, 9 gateway và 6 nhóm HTTPS Passed trong phạm vi bộ test.
- Ảnh inbound thật và reaction mới đã Passed; sáu tin/tệp gửi thật đều Read. Emoji inbound thật chưa xác nhận. Không dùng unit test thay nghiệm thu Meta thật.
- Callback hiện tại là `https://historical-tunnel.invalid/webhooks/messenger`; URL unified-cardiac bên dưới là lịch sử, đã NXDOMAIN. Verify Token giữ nguyên.
- Dataset 1200/3663/1200 khớp bản đóng băng. Audit tuyệt đối **Failed** do Assignment Rule.modified và Order TEST 02499._comments thay đổi; không bỏ qua các trường này hoặc chỉnh DB để ép Passed.
- TEST mới giữ lại: Order 02542, Payment 02543, 314.000đ. Lịch sử Administrator đã chuyển Order tới Shipping; không phát sinh giao hàng thực tế. Bộ 02521/02522 và 02499/02500 còn nguyên.
- Manifest hiện tại 168 file; danh sách thay đổi vòng này ở HASAKI_FRONTEND_CHANGED_FILES.txt. Chưa stage/commit/push/merge. UI còn chờ chủ tài khoản nghiệm thu trực quan.

---

## Mốc lịch sử buổi sáng — giữ nguyên verdict tại thời điểm cũ

Các con số, callback, Not Tested và kết luận audit bên dưới chỉ áp dụng checkpoint cũ, được thay thế cho trạng thái hiện tại bởi báo cáo trên. Không dùng chúng để suy ra trạng thái tunnel/token/test hiện nay.

# Hasaki Social Commerce — Báo cáo triển khai 2026-11-29

## Phạm vi và trạng thái

App `hasaki_social_inbox`, site `crm.localhost`, container `crm-frappe-1`, nhánh `nhi`. Đã fetch origin; `origin/main` không có commit mới cần nhập vào branch hiện tại. Không stage, commit, push hoặc merge. Thay đổi Technical Contract A4.8 có sẵn được giữ nguyên, không chỉnh sửa.

Backend, gửi nhận Messenger thật, thanh toán TEST, dữ liệu và kiểm thử kỹ thuật đã được nghiệm thu bằng bằng chứng dưới đây. Người dùng xác nhận mở PDF đúng nhưng phản hồi giao diện ban đầu chưa đẹp; đã thực hiện thêm một vòng redesign lớn và sửa theo screenshot. Bản UI cuối có ảnh để người dùng đánh giá tiếp, chưa ghi nhận chấp thuận thẩm mỹ của chủ tài khoản.

## 1. Nguyên nhân mất chiều nhận

- Token PAGE dài hạn vẫn hợp lệ, expires_at=0, đúng App/Page; data_access_expires_at=1803687063. pages_messaging và pages_manage_metadata đều có. API không còn báo 5258005.
- Page/App subscription đều có 12 fields, đúng v27.0, gồm messages, echoes, deliveries, reads, edits, reactions, postbacks, referrals và các trường Lead/Feedback đã đăng ký.
- Callback cũ `historical-tunnel.invalid` trả NXDOMAIN từ DNS hệ thống và 1.1.1.1.
- Tiến trình cloudflared vẫn tồn tại nhưng log ghi `Unauthorized: Tunnel not found`, `Register tunnel error from server side` và `Connection terminated`. PID sống không tương đương tunnel hoạt động.
- Gateway chưa nhận POST mới ở URL cũ; sau khởi động lại tunnel, Meta POST tới gateway/backend và tin nhắn được lưu. Không có bằng chứng token sai hoặc frontend loại bỏ nhầm inbound trong ca này.

Giải pháp: chỉ restart đúng cloudflared có PID + StartTime do App quản lý, giữ gateway và token; xác minh HTTPS/allowlist/chữ ký rồi cập nhật callback App qua Graph API. Đọc lại subscription xác nhận đủ 12 fields, không đổi Verify Token.

Callback mới: `https://historical-tunnel.invalid/webhooks/messenger`.

Cloudflare Quick Tunnel không có cam kết uptime. Chưa chuyển sang ngrok/named Tunnel; việc chuyển cần xác nhận riêng. Có công cụ repair với external preflight và launcher `-RestartTunnel`, không dùng vòng retry liên tục.

## 2. Kiểm thử thật

| Ca | Kết quả | Bằng chứng |
|---|---|---|
| Facebook gửi `HSK INBOUND 2911` | Passed | Meta POST 08:15:28, gateway/backend HTTP 200, đúng hội thoại TEST và Message Log |
| Hiển thị tin đến trên CRM | Passed | Playwright mở trang thật và tìm đúng nội dung inbound |
| CRM phản hồi một tin TEST | Passed | Gửi bằng composer, provider ID có, Meta báo Read |
| Meta gửi lại tin bị chậm lúc tunnel hỏng | Passed | Tin sent_at 07:55 được lưu lúc 08:13 sau phục hồi, không nhân bản MID |
| Gửi QR TEST | Passed | File PNG cục bộ, Message Log private attachment, Meta Read |
| Thu tiền giả lập | Passed | TEST order/payment riêng, Signed Confirmation, Order vẫn Pending |
| Tải và gửi PDF thanh toán thật | Passed | Tải PDF qua UI, gửi Messenger, Meta Read; người dùng xác nhận mở được |
| Ảnh chứng từ inbound thật mới | Not Tested | Chưa ghi nhận ảnh mới trong hội thoại trong lần nghiệm thu này; backend fixture đã kiểm tra link proof và không auto Paid |
| Read / echo / delivery thật | Passed | Webhook cập nhật trạng thái; không thêm bản tin cho read/delivery, echo hợp nhất |
| Reaction mới trên bản gửi lần này | Not Tested | Có dữ liệu reaction cũ, signed HTTP kiểm thử apply/remove/order; chưa có thao tác reaction mới từ người dùng |

Chỉ gửi các tin/chứng từ TEST vào hội thoại chủ tài khoản đã cho phép. Không gửi khách khác, không thanh toán, thu tiền hoặc giao hàng thực tế.

## 3. UI đã triển khai

- Header chung xuyên suốt, chức năng Search/Notifications/account/Settings gốc được tái sử dụng. Native sidebar giữ các workspace hiện có; Social có Messenger/Tracking, có collapse; Orders là route native App. Không iframe, không site giả lập, không Zalo.
- Xanh dương #0866FF cho thao tác và trạng thái chọn; thương hiệu Hasaki xanh lá; nền #F8FAFC, card trắng, border mảnh. Đổi lại typography, spacing và phân cấp, không chỉ thay màu.
- Messenger ba panel có khe/góc bo riêng; header/chat/composer cố định trong cột. Customer pane cuộn độc lập và thành drawer trên màn hình nhỏ. Nội dung không đẩy toàn trang cuộn.
- Không KPI ở đầu Messenger. Tên/avatar Facebook cache giữ nguyên; tên Contact, Facebook và alias không bị nhập nhằng hoặc tự ghép hồ sơ.
- Product Card, composer ảnh/PDF + preview, emoji, mẫu trả lời, quick order mở/thu gọn. Gửi lỗi giữ draft; polling 2 giây không reload trang và không giật vị trí khi người dùng đang cuộn.
- Customer pane động theo Contact/Lead/Deal/Order; card thu gọn, note xem thêm, lịch sử loại đơn đang chọn; bỏ thông tin nghiệp vụ trống khi chưa có dữ liệu.
- Tách tiến trình Order khỏi thanh toán/giao hàng; bổ sung Payment Request, xác nhận, chứng từ và lịch sử.
- Tracking giữ 9 KPI chính bố cục 5+4, chart, donut đủ 5 trạng thái, bảng agent/product/recent. KPI bán hàng bổ sung ở mục chi tiết để không đẩy dashboard chính quá dài. Có empty state thật khi scope không có dữ liệu.
- Order hai cột dùng Order/Payment/controller hiện hữu, có snapshot địa chỉ/phương thức/ghi chú, PDF và hành động phù hợp trạng thái.

Điểm khác ảnh tham chiếu: menu Workspace theo các module thực sự được cài; avatar do Meta trả, có thể là ảnh silhouette; chỉ có số hội thoại/dữ liệu thật hiện hữu, không thêm khách/sản phẩm/số KPI từ ảnh mẫu. Bảng agent nhiều chỉ số có cuộn ngang trong card ở màn hình hẹp. Tên người đang đăng nhập/brand core và pipeline thật được giữ theo hệ thống.

## 4. Thanh toán và schema

Không đổi DocType, Custom Field, trạng thái, schema hoặc controller A4.8. Request/Proof/Confirmation/Shipping dùng Comment ký HMAC của App; cấu hình ngân hàng ở private file 0600, không fixture/Git.

COD hỗ trợ đối chiếu thủ công bởi quản lý có quyền Order/Payment sau attestation. QR mặc định TEST – DEMO, payload không phải mã ngân hàng và không thể chuyển tiền. Chuyển khoản Live chưa bật và bị từ chối đến khi có cấu hình/phê duyệt riêng.

Có thu một phần, số dư Pending, kiểm tra overpayment, transaction ID trùng, request retry/different input, thời điểm và quyền. Ảnh không auto Paid. Controller chung tổng hợp payment_status; không tự Completed hoặc Won. Refund chưa có ledger đầy đủ nên dừng đối soát và không suy ra net cash.

Phiếu thanh toán có mã Order/Payment, khách, tiền, phương thức, transaction, thời điểm, người xác nhận, số dư và nhãn TEST khi áp dụng; không phải hóa đơn VAT. Tệp lưu private và gửi qua API Messenger hiện có.

## 5. Kiểm thử kỹ thuật

| Bộ kiểm thử | Passed | Failed | Ghi chú |
|---|---:|---:|---|
| Backend Social hiện có | 250 | 0 | Inbox/events/settings/meta/commerce/workflow/ACL/profile/lifecycle |
| Payment mới | 33 | 0 | COD/QR/partial/idempotence/permission/receipt |
| Commerce extension | 20 | 0 | Shipping/cohort/cash/Page permission/cache/COD branch/binding audit records |
| A4.8 schema/controller | 6 | 0 | Bộ hiện có, không tạo lại Master Data |
| Tổng backend/controller | **309** | **0** | Fixture rollback; không gọi Meta gửi tin trong unit tests |
| Gateway độc lập | 9 | 0 | Host cố định, six-field query, chặn đường dẫn/override/unsigned, loopback |
| Guest HTTP cho API mới | 12 | 0 | Tất cả 12 endpoint mới từ chối Guest bằng HTTP 403 |
| Signed webhook HTTP | 13 | 0 | Replay đồng thời, out-of-order, raw signature, dedup, unsupported |
| Public HTTPS callback | 6 nhóm | 0 | Raw challenge, token sai, path isolation, signed/unsigned/tampered POST |
| Browser nghiệp vụ | 40 | 0 | Lead→Contact→Deal→quote→Order→Payment→shipping/PDF + responsive; cleanup exact |
| Header/layout smoke | 12 | 0 | Native command/account/Settings, no overlap/outer scroll, draft/scroll preserved |

Viewport: 1920×1080, 1440×900, 1366×768; bổ sung 1024, 768 và 390. Ảnh Before/After thật, có ảnh unlinked/Lead/Deal/Order/payment/QR/confirmation/history. Không ảnh AI hoặc mockup thay screenshot.

Lỗi tìm thấy trong quá trình phát triển đã sửa: pyqrcode PNG thiếu pypng (đổi sang render matrix bằng Pillow sẵn có), race chờ bank dialog trong browser test, header fixed chưa giữ chiều cao layout, vị trí native menu portal và chữ bảng agent bị ép dòng. Các ca lỗi đã được chạy lại sau khi sửa code; trạng thái cuối ở bảng trên. Phản hồi thẩm mỹ UI của người dùng vẫn được ghi là chưa nghiệm thu.

## 6. Bảo toàn dữ liệu

Backup DB/files/config `20261129_081330-crm_localhost-*` trong private/backups đã giải nén/đọc gzip, tar và JSON toàn bộ. Source chưa commit được zip trước chỉnh sửa: `social-completion-20261129_011055.zip`, kiểm tra ZIP CRC thành công. Cấu hình mã hóa Messenger có bản sao private riêng.

Baseline field hash trên 16 bảng; chỉ loại `User.last_active`. Không bỏ cả User, không bỏ last_login và không sửa database để ép Passed.

| Bảng | Trước | Sau | Thay đổi bản ghi cũ |
|---|---:|---:|---|
| HSK Order | 1258 | 1259 | 0 |
| HSK Order Item | 3721 | 3722 | 0 |
| HSK Payment | 1216 | 1217 | 0 |
| HSK Order Status History | 1270 | 1271 | 0 |
| Contact / Lead / Deal | 109 / 101 / 31 | 109 / 101 / 31 | 0 |
| CRM Product | 200 | 200 | 0 |
| User / Role / Assignment Rule | 6 / 28 / 1 | 6 / 28 / 1 | 0 |
| Lead / Deal Status | 7 / 8 | 7 / 8 | 0 |

Dataset giữ đủ 1200 Order, 3663 Item, 1200 Payment, `matches_frozen_dataset=true`, differences=[]; gồm khóa tích hợp, liên kết, số tiền, thanh toán và lịch sử theo reconcile. Không thay đổi đơn cũ, Contact/Lead/Deal/Product, pipeline/rule/role.

Strict toàn snapshot **không giống nhau**: có thêm bản ghi TEST và webhook thật. 7 Message cũ đổi delivery/read/provider timestamps/modified; 1 Conversation đổi watermarks, last_message_at/postback metadata do Meta; không đổi nội dung tin cũ. Event ledger tăng 26→60 tại checkpoint. Message 12→18. Đây là thay đổi nghiệp vụ được phép, được đối chiếu riêng, không bị loại khỏi phép so sánh. Không có thay đổi User ngoài last_active ở checkpoint này; last_login vẫn nằm trong kiểm tra.

Một bộ TEST mới giữ lại có ledger: Order `HSK-ORD-2026-02521`, Item 1, Payment `HSK-PAY-2026-02522` Paid giả lập 314.000đ; Order Pending. Contact/Lead/Deal tái dùng đúng hồ sơ TEST được cho phép, không tạo khách khác. Bộ TEST cũ `02499/02500` giữ Pending.

Fixture browser/backend còn lại 0; orphan Message File 0. Không reset series hoặc restore database. Số thứ tự nhảy do các test được ghi nhận bình thường.

## 7. Blocked và Not Tested

| Trạng thái | Phần việc | Nguyên nhân / giới hạn |
|---|---|---|
| Blocked | Page post engagement thật | Meta error 10 ở lần đọc duy nhất; cache 15 phút, hiển thị Not Available, không retry/App Review |
| Blocked | Reach/impressions | Chưa xác minh read_insights; không gọi metric giả hoặc metric đã lỗi thời |
| Blocked | QR ngân hàng / chuyển khoản Live | Chưa được phép riêng, chưa có tài khoản hợp lệ của nhóm; backend khóa Live |
| Not Tested | Thu tiền COD thực tế, giao hàng thực tế | Theo yêu cầu không phát sinh giao dịch thực; branch và controller kiểm thử bằng fixture |
| Not Tested | Ảnh inbound thật mới và proof thật | Chưa có ảnh được ghi nhận mới trong ca này; synthetic/backend có kiểm thử |
| Not Tested | Reaction mới trên tin vừa gửi | Chưa có thao tác thật mới; HTTP/schema event đã kiểm thử |
| Not Tested | WebSocket end-to-end ổn định | Polling fallback đã kiểm thử; không tuyên bố Socket.IO auth issue trước đây đã được sửa |
| Not Tested | Full WordPress/WooCommerce HTTP suites trong lần này | Runner hiện có giữ transaction TEST và có setup credentials/config; không chạy trên site chung chỉ để redesign Social. 6 schema/controller + snapshot/reconcile Passed |
| Not Tested | Publish/App Review/người ngoài App role | User giữ Development, không đưa vào blocker phát triển |
| Not Tested | Cài trên Bench thành viên mới, CRM upgrade | Chưa có môi trường riêng; không tạo/cài App/site mới |
| Not Tested | Stress lâu dài, Firefox/Safari, full accessibility, HTTP/2 handshake riêng | Chưa có đủ bằng chứng end-to-end |
| Pending user review | Độ giống ảnh và chất lượng thẩm mỹ UI cuối | Đã redesign sau phản hồi, có ảnh thực tế; chưa ghi Passed theo cảm tính thay người dùng |

## 8. Bàn giao

- `SOCIAL_COMMERCE_DATA_DICTIONARY.md`: metadata, quyền và công thức.
- `SOCIAL_COMMERCE_API_CONTRACT.md`: 12 API mới và projection/HTTP đã sửa.
- `CRM02_PAYMENT_GUIDE.md`: vận hành, TEST ledger, tunnel repair và cài cập nhật.
- `SOCIAL_COMMERCE_CHANGED_FILES.txt`: file khác source backup.
- `SOURCE_FILES.txt`: 156 đường dẫn duy nhất để đồng bộ source Windows ↔ runtime.
- `test_social_commerce_result.json`: tổng hợp kết quả không chứa dữ liệu cá nhân/secret.

Bằng chứng ngoài Git: `%LOCALAPPDATA%\HasakiSocialInbox\handoff\social-completion-20261129` và `sites/crm.localhost/private/social-completion-20261129`. Có before, after-final, native-final, design-smoke, live và live-payment. Ảnh có thể chứa tên/avatar thật nên không đưa vào repository.

Đã đối chiếu 64 dòng log kỹ thuật tối thiểu, 58 dòng có chữ ký hợp lệ (gồm fixture và bản ghi trùng giữa logger site/bench), không raw payload/query/PSID/token/secret; đã tắt chẩn đoán chi tiết tạm sau nghiệm thu. Ciphertext App Secret, Page Token và Verify Token khớp bản backup private. Không chia sẻ đường dẫn private qua tunnel.

## Nguồn chính thức

- [Cloudflare Quick Tunnels: temporary URL và không bảo đảm uptime](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).
- [Meta Webhooks for Messenger](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-messenger/).
- [Meta App subscriptions](https://developers.facebook.com/docs/graph-api/reference/app/subscriptions/).
- [Meta Page Published Posts v27.0](https://developers.facebook.com/docs/graph-api/reference/page/published_posts/).
- [Meta Insights permissions](https://developers.facebook.com/docs/insights/get-started/).
