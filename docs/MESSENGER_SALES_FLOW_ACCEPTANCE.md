# Nghiệm thu Messenger → COD / Banking → giao nhận

Cập nhật 03/12/2026. Triển khai trên nhánh `nhi`, HEAD giữ nguyên `14f2816`. Chưa stage, commit hoặc push. Không thay core, DocType JSON/schema, Docker/mount/symlink của site chính; không triển khai thêm module ngoài phạm vi.

## Kết quả nghiệp vụ

- Inbound hợp lệ đã qua xác thực Meta lưu Message Log trước khi tự xử lý Lead trong transaction. Định danh là kênh + Page + PSID. Tái dùng Lead/Deal đang mở hoặc tạo Lead nguồn Facebook, phân công Sale khả dụng; không tự ghép khách theo tên/số điện thoại/email.
- Facebook display name, PSID, avatar và liên kết lưu trong profile hội thoại và bản ghi MessengerIdentity có chữ ký trên Lead; dùng trường image/source có sẵn. Không thêm Custom Field/schema. Chờ API hồ sơ thì dùng nhãn chờ tên Facebook, không tạo thông tin liên hệ giả.
- Sale chỉnh họ tên/thông tin khách ngay trong Messenger; Facebook display name và tên người nhận giữ riêng. Cờ crm_name_edited bảo vệ tên Sale đã xác nhận trước refresh Facebook muộn. Không đổi PSID hay tên khóa của Lead.
- Báo giá trước khi mua dùng xác nhận danh tính của Sale để tạo Contact/Deal qua conversion chuẩn; không bắt buộc điện thoại/email/địa chỉ, chưa tạo Order/Payment. Thao tác lặp lại tái dùng cùng hồ sơ. Đổi tên sau conversion chỉ có quyền ghi các trường liên hệ trong request đồng bộ đã xác thực; quyền ghi trực tiếp Lead đã converted vẫn giữ nguyên.
- Dialog chốt đơn điền sẵn thông tin, kiểm tra giá/giỏ hàng/version, cho sửa người nhận và giao nhận. Một transaction tạo/cập nhật Contact, Address, native conversion sang Deal, Order/Item và Pending Payment; xác nhận đồng thời trả cùng một đơn.
- COD Pending bàn giao Kho ngay bằng native ToDo và một CRM Task. Banking Pending/thiếu tiền không được bàn giao, tạo task hay xử lý giao nhận. Đủ tiền qua processor hợp lệ mới tự release đúng một lần.
- Processor nội bộ kiểm nguồn server, event/transaction ID, reference, số tiền, VND, thời điểm, trạng thái, TEST/LIVE. Không có provider ngân hàng hay endpoint nhận giả lập công khai. Simulator yêu cầu đúng Administrator, cờ thực hành và CheckoutOrder Banking TEST; không áp dụng cho giao dịch thật hoặc dataset nền.
- Thông báo text/PDF/QR/email nằm trong outbox ký, enqueue sau commit. Pending/Unknown không tự gửi lại. Retry lỗi đã xác định có giới hạn. Email Queue chuẩn được giữ để theo dõi gửi thực tế; lỗi gửi không rollback đơn. QR chỉ TEST, không nhận chuyển tiền thật.
- Kho xử lý projection giao nhận riêng, không được xem chat/Tracking/ledger Payment hoặc sửa giá/phương thức thanh toán. Automation sau mua chỉ có quyền đọc nội bộ trong request đã kiểm tra Order khi native task assignment cần; không Share tài liệu CRM cho Kho.
- Delivered + thu đủ mới Completed/Won; COD giao xong nhưng chưa thu tiền vẫn Shipping/Pending. Một aftercare task. TEST Order không vào doanh thu scope business.

## Kiểm thử cuối

| Nhóm | Môi trường/phương pháp | Kết quả |
|---|---|---|
| CRM02 đã có | 50 ORM cases trên site độc lập, luồng mới tắt trong suite cũ | Passed 50/50 |
| Auto intake / COD / Banking | 12 ORM cases, native document validation, rollback; provider/SMTP được mock và chặn mạng | Passed 12/12 trên source cuối; gồm báo giá trước chốt đơn và cập nhật tên sau conversion, cả refactor on/off |
| Dialog, prefill, COD, Banking, giao nhận, partial/full/replay/sai mã/thất bại/sai tiền tệ | Trình duyệt thật + HTTP; source repository trên site độc lập | Passed 42 kiểm tra, gồm luồng báo giá/PDF trước chốt đơn; 0 lỗi JavaScript |
| Tương thích runtime cũ | 36 kiểm tra luồng đơn hàng, runtime base của site chính + bản vá chọn lọc, refactor off; database vẫn độc lập | Passed 36 kiểm tra, 0 lỗi JavaScript |
| Báo giá trước đơn và tên sau conversion | ORM 12/12 có cả refactor on/off; trình duyệt 42 kiểm tra có PDF thật trên site độc lập; quyền ghi Lead trực tiếp sau conversion vẫn bị từ chối | Passed |
| Bản vá báo giá trên site chính | 5 kiểm tra trình duyệt chỉ đọc sau build/restart; mở dialog trước Deal, không tạo hồ sơ/đơn, 0 lỗi JavaScript | Passed |
| Atomicity | Chèn lỗi tạo Payment sau Order insert; transaction thật rollback Lead/Contact/Address/Deal/Order; không chỉnh DB để ép Passed | Passed |
| Concurrent checkout | Hai request HTTP đồng thời cho từng COD/Banking | Passed, cùng Order, không tạo trùng |
| Native API/URL Kho | REST Order, native getdoc, Payment list, trang simulator | Passed, 4/4 trả 403 |
| A4.8 HTTP + schema | 13 Lead + 18 WooCommerce + 6 schema, wrapper cleanup chính các bản ghi của lượt chạy | Passed 37/37; 0 bản ghi test còn lại; config khôi phục đúng bytes |
| Seeder mới | Chạy hai lần trên site DEMO độc lập | Passed, Lead/Conversation/Message/Order/Payment không tăng, không gọi Meta |
| Site chính | Login Sale/Marketing/Kho, Messenger profile dialog, Tracking và API scope, ảnh thực tế | Passed 10 kiểm tra; không ghi nghiệp vụ/gửi tin/tạo đơn |
| Webhook HTTPS | Raw challenge 200, token sai 403, signed POST no-op 200, chữ ký sai 403, /crm ngoài gateway 404 | Passed |
| Meta | Cập nhật callback được xác minh, giữ 12 trường; kiểm tra Page identity | Passed, active, fields không đổi, page_identity_verified |
| SMTP thật | Site chính có 1 Email Account bật outgoing; không gửi thử tới người nhận thật | Not Tested; case Not Configured/error được kiểm thử độc lập |
| Ngân hàng thật | Chưa chọn/tích hợp provider hoặc ký webhook thật | Not Tested / chưa cấu hình, đúng phạm vi |
| Messenger thật sau reset | Hai tin thật được phục hồi từ Graph API rồi Meta retry không trùng; ảnh thật qua webhook; xác nhận tiếp nhận tự động Delivered; Sale hiển thị và Tracking Live cập nhật | Passed phạm vi nhận tin/ack; checkout/PDF LIVE mới vẫn Not Tested |
| API tên/avatar từ Facebook cho một khách hoàn toàn mới | Cache/profile và late refresh được kiểm ORM; chưa có lượt live mới sau reset | Not Tested live mới |
| Khách ngoài role Meta App | Không đổi Development/Standard Access; chỉ xử lý dữ liệu Meta cho phép cung cấp | Hạn chế nền tảng giữ nguyên; không bypass |

Không còn ca Failed trong các lượt kiểm thử cuối ở trên. Các lỗi phát hiện khi phát triển (mandatory product_name, native Task.name dạng số, prefill bất đồng bộ, quyền tạo aftercare của Kho) đã sửa và chạy lại kịch bản liên quan. Không dùng kết quả mô phỏng thay minh chứng Messenger/email thật.

## Triển khai và bảo toàn

Backup database/config/public/private files ngày 03/12/2026 đã đọc kiểm tra toàn bộ gzip/tar/JSON và SHA. Có source archive trước thay đổi và manifest rollback từng file, nằm ngoài Git. Không restore database. Native migrate, build App, clear cache và restart thành công; worker online. Branding/CSS của Trâm giữ nguyên.

Site chính nhận 25 file runtime cần thiết, giữ nhánh quy trình/role cũ đang chạy, không bật refactor tổng thể. Repository giữ source refactor đã chuẩn bị từ các lượt trước và có feature opt-in mới; không tuyên bố toàn bộ runtime byte-identical với repository. Cả source repository và bản tương thích runtime được nghiệm thu độc lập trong phạm vi ở bảng trên. Bản sửa báo giá cuối được kiểm ORM cả refactor on/off, trình duyệt trên source repository và smoke chỉ đọc trên runtime chính; không gắn nhãn một lượt end-to-end legacy mới chưa chạy. Không ghi đè các thay đổi source khác của nhóm.

| Phạm vi | Trước | Sau | Đối chiếu |
|---|---:|---:|---|
| Dataset Order | 1.200 | 1.200 | Tất cả trường/link/trạng thái/tổng tiền khớp frozen |
| Dataset Item | 3.663 | 3.663 | Khớp frozen |
| Dataset Payment | 1.200 | 1.200 | Khớp frozen |
| Tất cả Order site | 1.263 | 1.259 | Chỉ xóa 4 TEST riêng của Nhi |
| Tất cả Item site | 3.726 | 3.722 | Chỉ 4 item của các đơn trên |
| Tất cả Payment site | 1.222 | 1.218 | Chỉ 4 TEST trên |
| Lead / Deal / Contact site | 151 / 34 / 118 | 150 / 33 / 117 | Chỉ hồ sơ TEST riêng đã xác minh không dùng chung |
| Address / Product / CRM Task | 100 / 200 / 52 | 100 / 200 / 52 | Không thay đổi bản ghi |
| Message Log | 95 | 34 | Chỉ xóa 61 tin của hội thoại TEST Nhi |
| Email intake Lead có Communication nhận liên kết | 44 | 44 | Tất cả giữ nguyên; bao gồm dữ liệu email đã có trước |
| Has Role / Assignment Rule | 65 / 2 | 65 / 2 | Hash từng bản ghi không đổi |

Tổng frozen dataset 1.691.883.950đ và revenue snapshot 1.436.163.950đ giữ nguyên; không suy diễn đây là doanh thu thực tế của Messenger. Meta App/Page, Page Access Token, App Secret, Verify Token và quyền Meta giữ nguyên. Hostname Quick Tunnel cũ không còn DNS dù process còn chạy; đã giữ nguyên gateway và khởi động lại riêng Quick Tunnel, Meta xác minh callback mới thành công. Callback hiện hành nằm trong Messenger Settings; không đóng gói hostname tạm vào installer/source.

Audit metadata: không bỏ qua cả User hoặc sửa timestamp. Ba tài khoản Sale/Marketing/Kho đổi last_login do login trình duyệt nghiệm thu, last_active được ghi riêng. Một Communication chỉ đổi modified; nội dung, liên kết và trường nghiệp vụ không đổi. Worker nhận mail có hoạt động nhưng chưa quy trách nhiệm chắc chắn cho job cụ thể: **Partial về truy vết metadata**, không gắn nhãn toàn database byte-identical hoặc sửa DB để ép Passed.

## Reset Nhi và trạng thái bàn giao

Đã audit sở hữu, lưu archive/manifest private, dry-run bằng ORM rồi rollback, sau đó áp dụng đúng manifest: 4 Order, 4 Item, 4 Payment, 6 history child, 1 Lead, 1 Deal, 1 Contact và 61 Message; các ToDo/notification/version/comment/file metadata liên quan cũng chỉ trong scope này. Không xóa Customer khác hoặc email intake. Attachment bytes được giữ riêng tư để rollback; không đưa backup/chứng từ vào Git.

Giữ hội thoại, Page/PSID bất biến, profile Facebook và Sale phụ trách; clear các liên kết nghiệp vụ, lịch sử TEST và trạng thái cuộc thử. Giữ technical webhook event ledger chống phát lại. Sau reset: 0 tin/0 Order/0 Lead/Deal/Contact liên kết; trình duyệt site chính đã xác nhận giao diện sẵn sàng. Không gửi Messenger/email hoặc tạo đơn thay người dùng sau reset.

Đăng nhập `sale`, mở Messenger và dùng Facebook cá nhân có role trong App gửi một tin mới. Auto Lead sẽ chạy khi tin mới hợp lệ đến, không chạy chỉ vì mở màn hình. Theo [hướng dẫn COD/Banking](MESSENGER_COD_BANKING_DEMO_GUIDE.md) để thực hành. Administrator dùng `/hasaki-payment-simulator` cho đơn Banking TEST; chưa có đơn thì danh sách trống là đúng.

Ảnh thật và JSON chi tiết nằm private ngoài Git: thư mục tác vụ `messenger-cod-banking-20261202` dưới HasakiSocialInbox trong LOCALAPPDATA và private của site kiểm thử/site chính. Không đưa hình có Facebook/avatar/PSID hoặc archive dữ liệu vào source. Danh sách file của lượt này: [MESSENGER_SALES_FLOW_FILES.txt](MESSENGER_SALES_FLOW_FILES.txt). Chưa stage, commit hoặc push.

## Kiểm tra đóng lượt sau bản vá báo giá

Năm file runtime của bản vá cuối khớp bản tương thích đã chuẩn bị; App build, clear cache và restart xong, worker online. Lặp lại reconcile frozen dataset và so sánh toàn bộ 16 bảng với snapshot: không có thay đổi nghiệp vụ ngoài manifest reset đã nêu; credentials Meta giữ nguyên. HTTPS tiếp tục trả raw challenge 200 và token sai 403. Hội thoại Nhi vẫn không có hồ sơ nghiệp vụ hoặc tin nhắn; không gửi tin/tạo đơn sau reset. Một Communication.modified tiếp tục ghi Partial như trên; metadata đăng nhập Sale mới được ghi nhận, không sửa DB.

## Hạ tầng và an toàn đầu ra chẩn đoán

Quick Tunnel đã có một lần hết hiệu lực trong kiểm tra đóng lượt: DNS không phân giải và cloudflared báo `Unauthorized: Tunnel not found` mặc dù process còn chạy. Đây là lần kiểm tra Failed thực tế; sau khôi phục riêng Quick Tunnel, public preflight và Meta xác minh callback mới thành công, 12 trường đăng ký không đổi. Gateway được giữ nguyên. URL hiện hành xem trong Messenger Settings; không đóng gói hostname tạm vào Git. Quick Tunnel phụ thuộc máy chủ đang bật và không bảo đảm hostname tồn tại lâu dài.

**Partial – sự cố đầu ra chẩn đoán:** một lần kiểm tra HTTP bằng requests để lỗi kết nối thoát ra ngoài đã làm Verify Token xuất hiện trong đầu ra lỗi công cụ. Không đưa token đó vào source, báo cáo hoặc Git. Các lần kiểm tra sau bắt lỗi và chỉ xuất loại lỗi/trạng thái, không xuất exception hoặc URL có query. Không tự xoay Verify Token vì yêu cầu giữ nguyên cấu hình; nên xoay và xác minh lại callback sau khi chủ hệ thống cho phép. Sự cố này không đồng nghĩa Page Access Token hay App Secret đã lộ.

Kiểm tra source cuối: 40 file thuộc tác vụ có đủ trong danh sách bàn giao; 21 Python compile, 6 JavaScript syntax check, 9 source checksum đúng; không có secret/PSID LIVE thực tế, đường dẫn máy cá nhân, hostname tunnel hoặc file backup/log/cache trong phạm vi 40 file. `git diff --check` của phạm vi này đạt; staged rỗng, nhánh nhi và HEAD không đổi. Đây là kiểm tra delta của tác vụ, không thay cho audit toàn bộ lịch sử Git cũ.

## Truy vết hai tin thật không hiển thị – 03/12/2026

Phát hiện hai nguyên nhân nối tiếp, không phải blacklist PSID:

1. Cloudflare Quick Tunnel đã mất hiệu lực từ 22:27:42 giờ site, log `Unauthorized: Tunnel not found`, trong khi process vẫn sống. Gateway không nhận POST Meta trong khoảng gián đoạn. Đã tạo Quick Tunnel mới tới cùng loopback gateway, cập nhật callback qua Meta API, giữ nguyên token/secret/quyền và 12 trường đăng ký. Private runtime state được cập nhật đúng tunnel_pid và tunnel_started_at để script nhận diện process hiện tại; không thay Docker/mount hoặc mở CRM ra Internet.
2. Sau khi kết nối trở lại, webhook nhận tin mới của khách chưa có Lead gặp `TimestampMismatchError`: HSK Message Log.after_insert tạo Lead rồi lưu parent Conversation; messenger_events.apply tiếp tục lưu bản Conversation đã đọc trước hook, gây rollback và HTTP503. Đã tái hiện ở context Guest trên site độc lập. Bản sửa chỉ reload parent trong transaction sau hook, trước cập nhật last_message_at; giữ native optimistic version check, không ignore_version hoặc sửa timestamp để ép Passed.

Hai tin text lúc 23:17:37 và 23:18:55 có cùng nội dung nhưng Message ID khác nhau. Đọc đúng hội thoại qua Meta Graph API v27.0, lưu bằng native ingestion với nguyên văn, ID và thời gian gốc; gắn origin Messenger API recovery để phân biệt backfill với webhook. Không tạo envelope hoặc chữ ký giả để làm minh chứng. Sau đó Meta đã retry cả hai và ảnh thật lúc 23:20:14; Event Applied, mỗi Message ID chỉ một row. Không xóa event ledger hoặc reset khách lần nữa.

Đã tự tạo một Lead nguồn Facebook bằng tên profile, liên kết đúng hội thoại và owner username sale. Không yêu cầu thông tin liên hệ giả, không tạo Contact/Deal/Order/Payment. Phiếu xác nhận tiếp nhận do automation hiện có gửi đúng một lần, trạng thái Delivered. Sale đăng nhập thật: 8 kiểm tra API/DOM đạt, nội dung khớp bản gốc, 0 lỗi JavaScript. Tracking bằng quyền Marketing ghi nhận Live: 1 hội thoại, 3 inbound, 1 outbound, 4 tương tác, 1 Lead, 0 Order.

Regression cuối: 12/12 ca luồng mới, gồm Guest + auto Lead cho cả refactor off/on, cùng Message ID phát lại và hai Message ID có cùng nội dung; 44/44 ca Messenger Event cũ với luồng mới tắt. Đều trên site độc lập, chặn provider và rollback fixtures. Sau kiểm thử đã nạp bản vá runtime và restart, worker online. Mười bảng nghiệp vụ bảo vệ trước/sau phục hồi khớp hash; reconcile frozen 1.200/3.663/1.200 khớp; định danh Facebook và credentials Meta không đổi. Không stage, commit hoặc push.

Các lần 503 ban đầu được ghi Failed trong chẩn đoán, đã sửa và kiểm lại. Chưa tạo một khách LIVE hoàn toàn mới khác Nhi để nghiệm thu lại sau bản vá; ca Guest tạo mới được kiểm trên site độc lập. Chưa kiểm lại live checkout/PDF hoặc SMTP/ngân hàng thật. Quick Tunnel vẫn là hạ tầng tạm thời, process sống không đủ kết luận endpoint khỏe; khi demo cần máy chủ, Docker, gateway và tunnel còn online. Không thêm dịch vụ giám sát hoặc kiến trúc mới trong lượt sửa này.
