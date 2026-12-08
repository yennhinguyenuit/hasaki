# Cấu hình private và Messenger

`.env.example` chỉ điều khiển stack mới. Không chứa Meta token. `Initialize-HasakiConfig.ps1`
tạo password private trong `.env.local`; không in hoặc thay password của site hiện hữu.

| Biến Compose | Mục đích |
|---|---|
| COMPOSE_PROJECT_NAME | Project `hasaki-*` riêng, không dùng `crm` |
| HASAKI_SITE | Tên site *.localhost riêng |
| HASAKI_HTTP_PORT / HASAKI_SOCKET_PORT | Cổng host loopback riêng |
| HASAKI_DB_ROOT_PASSWORD / HASAKI_ADMIN_PASSWORD | Chỉ tạo mới; private, không dùng password nhóm |
| HASAKI_DEMO_PASSWORD | Mật khẩu User demo riêng, chỉ dùng khi tạo mới |
| HASAKI_DEMO_MASTERS | 1 chỉ trên isolated site do setup tạo: 100 Contact giả, 200 sản phẩm public, 14 category |
| HASAKI_ENABLE_DEMO_DATA | 1 ánh xạ site config `hasaki_enable_demo_data` |
| HASAKI_SOCIAL_DEMO | 1 ánh xạ `hasaki_social_demo_enabled`; demo không gọi Graph |
| HASAKI_ALLOW_TESTS | 1 ánh xạ `allow_tests`, chỉ independent test site |

Installer mới đặt `mute_emails=1`, `developer_mode=0`, `host_name` của site riêng.
`hasaki_handoff_demo_site=1` và `hasaki_handoff_masters_ready=1` là guard/marker synthetic;
không đặt trên site thật để chạy bootstrap. Không tự chép config mới sang `crm.localhost`.

## Hai chế độ được bàn giao: DEMO và LIVE DIRECT

Không triển khai LIVE TEAM, OAuth, GitHub App hoặc ngrok. Không có Gateway dùng chung,
mã nhóm hay relay đồng bộ giữa các database. Gateway hiện có chỉ chuyển tiếp webhook
vào đúng một CRM local, có allowlist endpoint và Host Header cố định.

### DEMO độc lập, không cần Meta

Installer mặc định tạo site/volume riêng, bật `hasaki_social_demo_enabled=1`, tạo hội thoại
Demo cùng Contact/Lead/Deal **TEST - DEMO**. User `demo@hasaki.example` có mật khẩu riêng
`HASAKI_DEMO_PASSWORD` trong `.env.local` do script sinh ngẫu nhiên. Administrator dùng
`HASAKI_ADMIN_PASSWORD`. Hai tài khoản này không dùng mật khẩu chung; ngoại lệ sáu User thực hành CRM02 local được nêu dưới đây.

Vào CRM → Messenger → bộ lọc nguồn → Kiểm thử nội bộ. Trên site demo chưa cấu hình Meta,
Messenger tự chọn nguồn này. Menu Thao tác hội thoại → **Mô phỏng khách nhắn** tạo inbound;
ô soạn tin gửi outbound giả lập. Chọn sản phẩm, báo giá, Order/Pending Payment, PDF và
QR TEST đều lưu trên database local, không gửi tới Meta và không thu tiền/giao hàng thật.
Tracking chọn scope **Demo**; Live và TEST của Live được tách riêng. DEMO không giả lập
bằng chứng Meta Delivered/Read; trạng thái outbound là Sent nội bộ.

Mật khẩu và liên kết mẫu không được reset khi chạy lại setup. Với `.env.local` cũ chưa có
HASAKI_DEMO_PASSWORD, updater sinh mật khẩu riêng trong file private của site. Để lấy file
mà không in mật khẩu vào terminal (ví dụ dùng site mặc định của installer):

```powershell
docker compose --env-file .env.local -f compose.handoff.yaml cp app:/home/frappe/hasaki-bench/sites/hasaki-handoff.localhost/private/hasaki_demo_login.json ./hasaki_demo_login.json
```

Mở file local bằng trình soạn thảo rồi xóa bản xuất khi đã lưu an toàn. File được gitignore.
Nếu chọn tên site khác, thay đúng tên lấy từ HASAKI_SITE. Nếu User demo đã tồn tại nhưng mất
file login, setup giữ nguyên mật khẩu, không tạo credential thay thế. Dùng mật khẩu đang biết
hoặc chức năng đổi mật khẩu native qua Administrator; file login chỉ ghi mật khẩu lúc cài.
DEMO ghi CRM02 chỉ trên site riêng có marker do installer tạo; không bật marker trên site thật.

### LIVE DIRECT dùng chung Page/App, từng máy cấu hình một lần

Nhóm chia sẻ Page ID, App ID, Graph API version và Page Access Token **qua kênh riêng**.
LIVE DIRECT hiện yêu cầu App Secret khi cấu hình gửi và nhận; chỉ chia sẻ cho thành viên được phép demo. Không đưa secret vào source,
`.env.example`, issue, screenshot hay lệnh terminal. Mỗi thành viên làm một lần:

1. Đăng nhập Administrator/System Manager của CRM local. Mở `/hasaki-messenger-settings`,
   nhập Page ID, App ID, Graph version đúng dashboard, Page Token và App Secret; lưu.
   Settings lưu secret mã hóa tại site/private, sử dụng site encryption_key. Docker volume
   giữ cấu hình qua Stop/Up/Update; không nhập lại sau mỗi khởi động. Không copy encryption_key
   từ máy khác. Setup không ghi đè provider config đã lưu.
2. Kiểm tra identity/type/App/Page, thời hạn và các quyền `pages_messaging`,
   `pages_manage_metadata`; `pages_show_list` phục vụ bước chọn Page khi cấp token.
   Dùng token dài hạn được chủ App cấp phép. Long-lived vẫn có thể bị thu hồi hoặc mất quyền;
   không có cam kết token vĩnh viễn. Không cần tạo Meta App/Page mới.
3. Tạo/lấy **Verify Token riêng của CRM đang nhận callback** tại Settings. Verify Token không
   phải Page Access Token. Không xoay token của máy Nhi, không dùng token chụp trong ảnh.
4. Nếu cần nhận tin thật, chỉ máy đang demo mở gateway và HTTPS Quick Tunnel riêng.
   Windows cần Python và `cloudflared` trên PATH; kiểm tra `python --version` và
   `cloudflared --version`. Xem cài cloudflared từ tài liệu chính thức Cloudflare.

```powershell
.\apps\hasaki_social_inbox\scripts\Start-MessengerTunnel.ps1 -Site hasaki-handoff.localhost -FrappePort 18000 -GatewayPort 18787
# Sau khi chủ máy chấp thuận công khai riêng endpoint webhook:
.\apps\hasaki_social_inbox\scripts\Start-MessengerTunnel.ps1 -Site hasaki-handoff.localhost -FrappePort 18000 -GatewayPort 18787 -Expose
```

Chọn đúng Site/HTTP port từ `.env.local`; GatewayPort là cổng loopback trống trên máy đó.
Không trỏ cloudflared vào18000/8000. Chỉ `/webhooks/messenger` cho GET/POST;
CRM/login/API/assets/private đều bị gateway chặn. Site/Host Header do cấu hình gateway đặt,
không lấy từ caller. Backend GET trả raw challenge, POST kiểm tra `X-Hub-Signature-256`.

### Luân phiên webhook, không nhận đồng thời trên mọi máy

Với một Meta App/Page dùng chung, nhóm thống nhất **một máy nhận webhook tại một thời điểm**.
Mỗi thành viên chạy CRM local độc lập, không tự chia sẻ Contact/Lead/Deal/Order/Payment.

1. Người đang nhận kết thúc lượt; chủ App ghi nhận callback cần khôi phục (chỉ URL).
2. Người tiếp theo bật tunnel chỉ webhook của máy mình. Callback là URL HTTPS mới do tunnel
   sinh + `/webhooks/messenger` (URL thuần, không Markdown).
3. Chủ App được cấp quyền cập nhật Callback URL và Verify Token tương ứng tại Meta Developer,
   Verify and save. Lưu callback đó vào Messenger Settings local; kiểm tra App/Page subscription.
   Không tự xoay Page Token, App Secret hoặc Verify Token của máy khác.
4. Gửi tin mới từ tài khoản có role App đã chấp nhận. Đối chiếu Webhook → HSK Message Log →
   Conversation → Messenger/Tracking local, rồi trả lời và kiểm tra ảnh/PDF. Không suy ra mọi
   máy đều nhận lịch sử hoặc được backfill khi đổi callback; dữ liệu cũ vẫn nằm ở database đã nhận.
5. Hết lượt, chuyển callback lại cho chủ máy/lượt kế tiếp và xác minh lại. Nếu cần nhường hoàn toàn,
   tắt gửi Live trong Settings máy vừa dùng, dừng tunnel bằng `Stop-MessengerTunnel.ps1` với đúng
   StateDirectory. Bật lại gửi khi được phân lượt; không để nhiều máy cùng trả lời khách.

Quick Tunnel không có hostname bền vững; khởi động lại có thể cần đổi callback. Không đóng gói
URL tunnel hiện tại vào Git. Giữ tunnel của máy Nhi nguyên trạng cho tới khi chủ App đổi lượt.
Development/Standard Access chỉ nhận khách Meta cho phép; Admin/Developer/Tester phải chấp nhận
role. Khách thường có thể hiện ở Business Suite nhưng không được chuyển vào webhook. Tracking
chỉ phản ánh dữ liệu CRM thực nhận, không đại diện toàn Page. Không vượt quyền hoặc tự Publish.
Tin gửi phải tuân thủ cửa sổ và chính sách Meta. DEMO vẫn hoạt động khi không có Internet/Meta.

Helper kiểm tra callback dùng HSK_TEST_SITE, HSK_TEST_CONTAINER, HSK_TEST_BENCH,
HSK_TEST_BASE_URL đúng môi trường của người dùng. Không dùng mặc định máy nguồn.
Giữ `.env.local`, site encryption_key và file Settings private trong backup được bảo vệ.

## Site config, không đưa giá trị thật vào Git

- `hasaki_enable_demo_data`: opt-in transaction dataset; marker không phải quyền restore.
- `hasaki_social_demo_enabled`: cho phép demo provider trong Social.
- `hasaki_messenger`: legacy adapter config. UI lưu Settings mã hóa tại
  `sites/<site>/private/hasaki_messenger_settings.json`, không commit file/site encryption_key.
- `hasaki_woocommerce_stores`: map source URL (không có dấu `/` cuối) → `source_store`, `user`, `secret` theo Technical Contract; tạo riêng trên từng site.
- API WordPress dùng API key/secret của User được phân quyền; không hardcode vào plugin/repo.
- Email Account, Email Template, Assignment Rule và pipeline giữ cấu hình nhóm; stack demo
  dùng account tổng hợp và mute_emails. Không gửi email thật khi regression.

Danh sách khóa Hasaki được trích từ source ở [config-keys.json](../deployment/config-keys.json).
Các khóa diagnostics/test/marker nội bộ không phải lời mời bật trên production.
Chỉ có mẫu giá trị trống; không chuyển credential của máy nguồn.

Các biến backend WordPress: `HASAKI_CRM_BASE_URL`, `HASAKI_CRM_API_KEY`,
`HASAKI_CRM_API_SECRET`, `HASAKI_CRM_SITE`, `HASAKI_WC_WEBHOOK_SECRET`. Đặt trong
server environment hoặc wp-config private; không đưa vào JavaScript/source Git.
Base URL phải truy cập được từ chính PHP WordPress, không dùng loopback của máy khác.
WordPress/WooCommerce là môi trường riêng, không được cài bởi Compose CRM này.

Synthetic bootstrap thiết lập timezone `Asia/Ho_Chi_Minh` và language `en` chỉ khi còn trống;
không ghi đè cài đặt đã có. Tạo 4 tài khoản nội bộ giả `*@hasaki.example`, không gửi welcome
email; chỉ 2 user integration có API credential ngẫu nhiên riêng, không in/commit giá trị.
User mới dùng native Link `CRM Availability Status` tên Available/category Active để phù hợp
quy tắc phân công hiện tại; không đổi trạng thái làm việc của user đã có khi chạy lại.
Nếu tắt synthetic masters, cần tự hoàn thành setup wizard/timezone và cấu hình master của
nhóm trước dùng tư vấn sản phẩm hoặc import dataset; flag tắt không thay thế master data.

## Quick Tunnel còn tiến trình nhưng callback mất DNS

Tiến trình cloudflared đang chạy không chứng minh callback còn hoạt động. Nếu hostname trả
NXDOMAIN và log báo `Unauthorized: Tunnel not found`, Quick Tunnel cũ đã không còn được
Cloudflare chấp nhận; chưa phải bằng chứng Page Token sai. Giữ nguyên các secret.

Phương án khôi phục sau khi chủ môi trường cho phép thay callback:

1. Kiểm tra gateway loopback, upstream Site/Host và raw GET challenge trước; CRM/API/private
   phải bị gateway chặn. Không trỏ tunnel trực tiếp tới cổng Frappe.
2. Dùng Start-MessengerTunnel.ps1 với đúng Site/FrappePort/GatewayPort/StateDirectory của
   môi trường và `-Expose -RestartTunnel`. Script chỉ dừng tiến trình sở hữu có identity khớp.
3. Lấy hostname mới từ trạng thái/log private, kiểm tra DNS/HTTPS, token đúng200/raw challenge,
   token sai403 và route khác404. Không đưa token vào lệnh terminal hoặc copy log thô.
4. Cập nhật Callback URL trong Settings và Meta Developer của đúng App, giữ Verify Token;
   Verify and save rồi đối chiếu App subscription callback. Chỉ gửi tin thử vào hội thoại được phép.

Không restart tunnel hoặc thay callback tự động trong quy trình setup/commit. Không triển khai ngrok hoặc dịch vụ xác thực/relay bổ sung trong bản bàn giao này.

## CRM02 candidate

| Site config | Mặc định | Mục đích |
|---|---|---|
| hasaki_crm02_enabled | 1 | Scheduler và intake mới; dữ liệu cũ không tự enroll. |
| hasaki_crm02_wordpress_enabled | 0 | Chỉ opt-in sau SMTP/Rule/Available đã sẵn sàng; không thay API A4.8. |
| hasaki_crm02_demo_wait_seconds | 60 | Chờ phản hồi và due follow-up cho DEMO/TEST được đánh dấu. |
| hasaki_crm02_wait_seconds | 86400 | Thời gian vận hành LIVE, độc lập PT1M. |
| hasaki_crm02_demo_aftercare_seconds | 60 | Due aftercare DEMO. |
| hasaki_crm02_aftercare_seconds | 259200 | Due aftercare LIVE. |
| hasaki_crm02_ack_email_template | trống | Dùng Email Template có sẵn nếu chủ site cấu hình. |

Giới hạn thời gian 1–31622400 giây. Tài khoản bộ phận DEMO chỉ tạo trên site installer đánh dấu,
không chạy helper demo_users hoặc synthetic bootstrap trên crm.localhost. Installer tạo đủ sáu User DEMO
với Username `mkt`, `cskh`, `sale`, `kho`, `thungan`, `quanly`, mật khẩu thực hành ban đầu `demo`.
Email nội bộ giữ nguyên; private/crm02_demo_logins.json lưu thông tin cấp tài khoản, còn
private/crm02_username_logins.json là marker đã opt-in. Lần cập nhật tiếp theo giữ mật khẩu đã đổi và availability.

`crm02_setup.configure_demo_logins` là tác vụ quản trị Bench, không phải endpoint đăng nhập mới:
chỉ Administrator, site *.localhost, Messenger DEMO bật và email mute. Site đang dùng còn phải có
scope TEST private do chủ site cấp, hợp lệ cho đúng sáu email CRM02. Hàm không tạo User, không đổi Role/Rule,
không gửi email, không hạ Enable Password Policy hoặc Minimum Password Score. Chỉ bật
System Settings.allow_login_using_user_name. Mật khẩu ngắn được đặt bằng API quản trị native cho đúng sáu User.
Không dùng cơ chế này trên site public. Administrator và demo@hasaki.example giữ mật khẩu riêng.
Chỉ khi có yêu cầu đổi lại mật khẩu của chủ site mới dùng tham số reset_passwords=1; installer không tự gọi tham số này.
Đọc CRM02_DEMO_GUIDE.md trước khi cấp role/bật WordPress CRM02 trên site đang dùng.

## CRM02 trên site đang dùng: cấu hình vận hành đã xác minh

Ngày 01/12/2026, crm.localhost đã migrate CRM02 và dùng System Settings.enable_scheduler=1,
site pause_scheduler=0, common scheduler_tick_interval=15. Có worker và cron job crm02.tick đang chạy.
`bench enable-scheduler` chưa đủ nếu site/common còn pause; kiểm tra doctor và System Settings.
Khi được chủ môi trường duyệt, trong Bench dùng:

```sh
bench --site "$SITE" enable-scheduler
bench --site "$SITE" set-config --parse pause_scheduler 0
bench --site "$SITE" set-config --global --parse scheduler_tick_interval 15
bench --site "$SITE" clear-cache
```

Restart bằng cơ chế dịch vụ đang dùng. Không áp các thay đổi vận hành lên site khác khi chưa được phép;
installer chạy lại giữ lựa chọn pause của người vận hành. Cron một phút có độ trễ tới lượt job, không đổi SLA LIVE thành 60 giây.

Để nghiệm thu DEMO nghiệp vụ trên site có dữ liệu, chủ site đã tạo **private/crm02_acceptance_scope.json**:
site, prefix TEST mới, user allowlist, created_after và expires_at (tối đa 8 ngày). File này không phải secret/token,
nhưng là quyết định cấp phạm vi của operator, không commit hoặc tự tạo bằng installer. Guard chặn CRM link cũ,
user khác, peer khác và scope hết hạn. Không đặt hasaki_handoff_demo_site=1 trên production để thay thế scope.
DEMO của thành viên trên site Docker độc lập do installer quản lý hoạt động như trước, không cần file production này.

Site có email incoming đã cấu hình trước; khi hệ thống/worker đồng bộ có thể phát sinh Communication, Lead và File
ngoài các hồ sơ TEST. Audit phải tách nguồn, không xóa email nhận thật, không xuất nội dung hoặc thông tin người gửi vào Git.
Mute email/no default outgoing không có nghĩa không nhận mail. SMTP gửi thật vẫn chưa được nghiệm thu.
Giữ callback Meta hiện tại nếu kiểm tra HTTPS thành công; không xoay token hoặc start tunnel trong installer.


## CRM02 năm bộ phận — refactor opt-in

`hasaki_crm02_refactor_enabled` mặc định 0 trên site đang sử dụng. Chỉ bật sau backup và nghiệm thu Docker độc lập.
Installer tạo mới site thực hành độc lập bật 1, chuẩn bị năm tài khoản với mật khẩu ngẫu nhiên riêng;
không sửa password hiện có khi cập nhật. Email, Role mặc định và lịch sử vẫn giữ nguyên.

Khi chủ site duyệt triển khai, backup source/DB/files/config; đồng bộ App nguồn được review; bật site config
`hasaki_crm02_refactor_enabled=1` rồi `bench --site <site thực tế> migrate` và build/clear-cache/restart theo README.
Không dùng thao tác này lên production trước nghiệm thu. Migration chuyển việc Thu ngân sang Quản lý rồi mới disable;
nếu phát hiện việc ngoài CRM02 hoặc thiếu Quản lý, dừng để bàn giao có kiểm soát.

Rollback feature: dừng triển khai, đưa source/config về bản backup tương ứng. Không restore toàn database.
Việc disable Thu ngân và bàn giao là thay đổi dữ liệu có audit; không tự bật lại người dùng hoặc hoàn nguyên owner
khi đã có nghiệp vụ mới. Quản trị viên phải review delta cụ thể; cờ feature không đảo ngược dữ liệu đã phát sinh.
Meta credentials và Callback URL không nằm trong thay đổi refactor này.

### Tiền tệ mặc định VND

Khi bật refactor CRM02 rồi migrate, `business_setup.migrate` chỉ đặt `FCRM Settings.currency=VND`
nếu giá trị đang trống, đồng thời ghi signed audit Configuration. Không đổi giá trị ngoại tệ đã được operator cấu hình;
không sửa currency, exchange_rate, giá hoặc tổng của Deal cũ. Đơn HSK vẫn tuân Contract VND hiện hành.
Báo giá mới VND dùng native controller: cùng tiền tệ thì exchange_rate=1, không gọi dịch vụ ngoài.
RPC `crm.api.exchange_rate.get_exchange_rate` có wrapper identity cho cùng loại tiền; khác loại vẫn dùng provider native.
Test offline phải chặn network và tạo/lưu báo giá thật trong DB, không mock VND thành một tỷ giá giả.

### Timing thực hành và SLA thật

`hasaki_crm02_demo_wait_seconds` / `hasaki_crm02_demo_aftercare_seconds` dùng riêng platform `Demo`.
Mặc định thực hành 60 giây; loại LIVE dùng `hasaki_crm02_wait_seconds` (mặc định 86400) và
`hasaki_crm02_aftercare_seconds` (mặc định 259200). Tên khách có chữ TEST không kích hoạt timing ngắn.
Không giảm SLA LIVE toàn site để làm test Passed. Scheduler cron phút có thể cộng thêm thời gian chờ tới lần tick kế tiếp.

### Backup cấu hình App nằm ngoài private/files

Ngoài `bench backup --with-files`, operator cần bảo quản `site_config.json`, `common_site_config.json`
và các cấu hình App tại `sites/<site>/private/hasaki_messenger_settings.json`,
`hasaki_social_bank.json`, manifest đăng nhập và scope kiểm thử nếu có. Những JSON private này không phải fixtures
và không được đưa vào Git. Giữ encryption key cùng bản backup ở vị trí riêng tư; không giải mã/in secret ra log.
Bản backup native chỉ tự chứa các thư mục files; cần kiểm tra riêng các cấu hình private bổ sung.
Rollback chỉ phần source/config được duyệt; không tự restore toàn database hoặc hoàn nguyên nghiệp vụ đã có giao dịch mới.

### Phạm vi bàn giao hiện tại

Chỉ DEMO + LIVE DIRECT. Không tự khởi động tunnel hoặc nhập credentials qua installer.
Một Meta App/Page chỉ dùng một callback đang đăng ký cho cùng subscription; các thành viên luân phiên nhận Webhook.
Tài khoản Meta ngoài role có thể bị Standard Access/Development chặn; Tracking không đại diện toàn bộ Page.
Khi callback DNS không còn tồn tại, ghi blocker; không tự thay callback/token của site chính trong lượt audit candidate.

## Phân công Social Sale / Marketing

`hasaki_social_sales_led`: 0/vắng giữ quy trình trước; 1 giao toàn bộ Messenger cho Sale và aggregate Tracking cho Marketing. Site chính đã bật sau nghiệm thu độc lập. Không thay role membership, Meta credentials hoặc quyền đối soát/giao nhận. Xem [SOCIAL_DEPARTMENT_GUIDE.md](SOCIAL_DEPARTMENT_GUIDE.md).

## Luồng Messenger COD / Banking (opt-in)

| Site config | Mặc định site cũ | Ý nghĩa |
|---|---:|---|
| `hasaki_social_sales_led` | 0 nếu chưa thiết lập | Sale xử lý chat, Marketing xem Tracking tổng hợp |
| `hasaki_messenger_sales_flow` | 0 | Auto Lead theo Page/PSID, nhập thông tin tại Messenger, checkout COD/Banking và bàn giao có điều kiện |
| `hasaki_social_payment_simulation` | 0 | Chỉ Administrator mô phỏng thanh toán đơn Banking TEST; không thanh toán đơn thật |

Các khóa là số nguyên 0/1 trong site_config do `bench --site SITE set-config KEY 1` quản lý; SITE là site thực tế của thành viên. Không đưa site_config vào repository. Thứ tự site cũ: backup → cập nhật source → migrate/build → kiểm thử → bật hai khóa đầu; khóa simulator chỉ bật khi cần thực hành TEST. Giữ nguyên `hasaki_crm02_refactor_enabled` đang sử dụng, không bật refactor chỉ để dùng checkout. Giữ token, App Secret, Verify Token và tunnel/callback hiện tại. Không cần schema hay provider thanh toán mới.

Contract processor nội bộ: event_id, transaction_id, reference (Order hoặc external_order_id), amount, currency=VND, occurred_at, status=Success, nguồn VerifiedSource và metadata.test. HTTP payload không được tự chọn nguồn đã xác thực. Chưa có adapter ngân hàng đăng ký hoặc endpoint thanh toán công khai.

Hướng dẫn: [COD / Banking](MESSENGER_COD_BANKING_DEMO_GUIDE.md). SMTP thật và thanh toán ngân hàng thật được ghi Not Tested cho tới khi có cấu hình/adapter được cấp phép.

## Chứng từ và CRM02 — cập nhật 05/12/2026

Renderer chạy hoàn toàn cục bộ: cần `wkhtmltopdf` và `wkhtmltoimage` (bản patched Qt tương thích image được pin), Pillow từ dependencies App. Không cần API AI, không tải ảnh sản phẩm từ URL ngoài. Ảnh phải là file local hợp lệ của site; thiếu ảnh thì mẫu vẫn có tên/số lượng/giá. File chứng từ nằm private, download qua API đã kiểm quyền; không expose private/files qua tunnel.

Không có site config mới cho quotation/extraction. Tái sử dụng `hasaki_messenger_sales_flow` và `hasaki_social_sales_led` theo cấu hình hiện hành. `hasaki_crm02_refactor_enabled` là luồng đầy đủ dùng trên site độc lập; site chính vẫn giữ biến thể legacy đã kiểm thử, không được chép đè cả App hoặc bật flag chỉ để khớp QA. Thực hiện updater có kiểm tra xung đột local; không sửa core. Không sửa flag hoặc bật SMTP thật khi chưa được phép.

Ảnh báo giá không còn dòng ghi chú mặc định, banner thực hành hoặc footer mặc định. Ghi chú nghiệp vụ Sale nhập vẫn được giữ. Chứng từ giao dịch và QR TEST giữ mô tả phù hợp với tính chất mô phỏng. Rules giao nhận chỉ gợi ý, Sale duyệt trước checkout. CSKH chỉ nhận Task chăm sóc được giao, không được đọc toàn bộchat.

DEMO không cần Meta. LIVE DIRECT mỗi máy lưu cấu hình Meta một lần trong Messenger Settings; chia sẻtoken/secret ngoàiGit. Luân phiên máy nhận webhook: dừng/đổi callback có phối hợp, giữ xác minh chữký; chỉ một callback active theo cấu hình App hiệnhành, không hứa tất cả site nhận đồng thời. QuickTunnel miễnphí không cóhostname bền vững; sau restart có thể cần chủ App xác minhURLmới. Không LIVE TEAM/OAuth/ngrok/Gatewaychung.

Xem [kịch bản và kiểm soát reset](HASAKI_CRM02_FINAL_DEMO_GUIDE.md), [kết quả kiểm thử](HASAKI_CRM02_FINAL_ACCEPTANCE.md). Không publish backup/config/private credentials/ảnh khách lên GitHub.
