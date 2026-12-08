# Bàn giao DEMO / LIVE DIRECT — 2026-11-30

Tài liệu này ghi lại giai đoạn đóng gói trước khi bổ sung nghiệp vụ CRM02. Những kết quả
và nhận xét “giữ nguyên” dưới đây chỉ thuộc giai đoạn đó. Candidate CRM02, thay đổi hook/quyền,
khôi phục callback và kết quả mới được ghi tại [CRM02_ACCEPTANCE_REPORT.md](CRM02_ACCEPTANCE_REPORT.md).
Không dùng kết quả 360 case cũ thay cho kiểm thử candidate mới.

Quyết định hiện hành: dừng LIVE TEAM, GitHub App/OAuth và ngrok. Mỗi người giữ CRM,
MariaDB, Redis và dữ liệu nghiệp vụ trên Docker local của mình. Chỉ dùng DEMO hoặc
LIVE DIRECT với Page/App chung được chủ App cho phép; secret chia sẻ riêng ngoài Git.

## Source được giữ và bổ sung

- Commit bàn giao14f2816 giữ nguyên làm baseline; không reset/stash/rewrite hoặc ghi đè source
  chưa commit. Toàn bộ phát triển TEAM được lưu ZIP riêng ngoài repository, không bàn giao,
  không triển khai lên crm.localhost; network thử nghiệm TEAM đã dọn, không đụng network thật.
- Provider DIRECT, webhook HMAC, Messenger Settings, proxy allowlist và tunnel launcher giữ
  nguyên byte so với baseline. Không đổi token, App Secret, Verify Token hoặc callback.
- Installer tái sử dụng Compose/Bench updater; thêm mật khẩu DEMO ngẫu nhiên riêng, user demo,
  Contact/Lead/Deal TEST mẫu. Cấu hình provider lưu mã hóa trong private/site và volume riêng.
- DEMO hỗ trợ inbound/outbound, sản phẩm, báo giá, Order, Pending Payment, PDF/ảnh và QR TEST.
  CRM writes chỉ trên isolated site có marker do installer sở hữu; Contact phải là TEST để tạo đơn.
  Không gửi Meta, không thu tiền/giao hàng thật, không giả lập bằng chứng Meta Delivered/Read.
- Sửa quyền Comment trong App cho tài khoản không phải Administrator: kiểm tra quyền hội thoại
  và hồ sơ tham chiếu trước, dùng get_document_comments native cho query/read; ghi Comment
  nội bộ sau kiểm tra quyền write của hồ sơ, giống cơ chế add_comment native. Không cấp global
  Comment role, không sửa core/DocType/schema. Tracking đọc báo giá theo cùng quyền tham chiếu.
- Giữ nguyên assets/theme branding của Trâm và toàn bộ source Integration/dataset/A4.8.

## Kết quả kiểm thử

| Trạng thái | Phạm vi | Kết quả |
|---|---|---|
| Passed | Backend DIRECT + DEMO | 360 case,0 lỗi; fixtures rollback, không gửi provider thật |
| Passed | Hai CRM độc lập | 47 acceptance HTTP/browser: login demo riêng, inbound unlinked/dedup, outbound/dedup, Contact/Lead/Deal, catalog/Product Card, báo giá/PDF, Order/Payment Pending, PDF đơn/QR TEST/ảnh private, Tracking, nhận/gửi qua UI thật |
| Passed | Cài lần đầu | Site probe mới độc lập, install crm và hai Custom App, bootstrap demo mới rồi chạy lại; file password giữ đúng hash. Mất file login tùy chọn không làm reset mật khẩu, đã kiểm tra hash __Auth và khôi phục đúng file private |
| Passed | Update/build/start | Cả hai stack riêng migrate/build/health200, core Git sạch; cập nhật không install lại App đã có |
| Passed | Wheel | Build ngoài repository, giữ đúng byte helpers DEMO, frontend và test mới; không chứa TEAM |
| Passed | Bảo toàn | Frozen1200 Order/3663 Item/1200 Payment ở hai CRM không drift; hash các giao dịch/message có trước acceptance không đổi |
| Passed | Production |17 bảng giữ nguyên baseline, chỉ loại User.last_active; Settings/site_config exact byte và hai runtime App giữ nguyên; frozen dataset khớp |
| Passed | Secret scan | Không tìm thấy token/secret/PSID production hiện tại trong candidate; không có secret hoặc private backup trong thay đổi mới |
| Failed đã sửa | Quyền Comment | Tài khoản demo gặp403 khi đọc lịch sử, tạo/đọc báo giá và Tracking. Đã sửa bằng quyền native theo hồ sơ và kiểm thử lại bằng user không phải Administrator |
| Failed hiện tại / vận hành LIVE | Gateway/tunnel máy nguồn | Kiểm tra30/11: gateway loopback không truy cập, không có process cloudflared; hostname callback cũ không resolve, log cũ có Unauthorized/Tunnel not found. Không khôi phục/đổi callback trong bước đóng gói |
| Not Tested | Messenger thật sau bản đóng gói | Chưa gửi/nhận Facebook mới, chưa chuyển callback sang máy thành viên; không kiểm tra lại thời hạn/quyền token thật hoặc cấp Meta credentials cho hai CRM thử nghiệm trong lần này |
| Not Tested | Cold install toàn bộ image mới sau delta này | Cold install baseline đã đạt ngày29/11. Lần này kiểm tra Update trên hai stack và fresh-site App/bootstrap probe; không gọi đó là cold Docker clone mới hoàn toàn |
| Not Tested | Thiết bị khác | Chưa nghiệm thu trên máy vật lý thành viên, Linux/macOS/ARM64 hoặc mất Internet trong lần tải dependencies đầu |
| Not Tested | Backup restore | Không restore hoặc reset database hiện tại |

Source text repository và hai runtime thử nghiệm khớp sau chuẩn hóa CRLF/LF của Git.
Không loại trừ thêm trường dữ liệu; hash database vẫn so nghiêm ngặt.

Không cộng các suite overlap. Các suite A4.8 HTTP13 Lead +18 Woo, signed Messenger/Tracking
HTTP13+13, CRM02 UI40, branding90, Tracking UI19 và gateway9+6 đã có bằng chứng baseline
ngày29/11, không chạy lại để gán thành kết quả mới. Schema A4.8 nằm trong bộ backend hiện tại.
Bằng chứng riêng (JSON, screenshot UI thực tế, ledger TEST và credential demo) giữ ngoài Git.
Các bản ghi acceptance thuộc site thử riêng, không có dữ liệu thật và không thêm vào production.

## Quy trình cho thành viên

1. Clone/pull nhánh được nhóm duyệt; Initialize-HasakiConfig và Setup-Hasaki Up như README.
2. Đăng nhập Administrator hoặc demo@hasaki.example bằng mật khẩu riêng được sinh local.
   Vào Messenger DEMO dùng độc lập; không cần Meta. Không reset mật khẩu khi cập nhật.
3. Khi muốn LIVE DIRECT, Administrator nhập cấu hình được chủ App chia sẻ riêng vào Messenger
   Settings một lần. Mật khẩu/secret mã hóa trong site/private, giữ qua Stop/Up/Update bằng volume.
4. Chỉ máy được phân lượt mở Quick Tunnel tới gateway allowlist. Chủ App cập nhật đúng callback
   và Verify Token của máy đó; hết lượt trả lại callback và tắt Live trên máy không được phân lượt.
   Đọc [cấu hình và luân phiên webhook](CONFIGURATION.md), không trỏ tunnel tới toàn CRM.
5. Chạy kịch bản DEMO/CRM02 trong README; không chuyển tiền theo QR TEST hoặc đánh dấu Paid
   như bằng chứng ngân hàng thật. Transaction Dataset là synthetic frozen, không restore DB máy Nhi.

## Rủi ro và giới hạn trước bàn giao rộng

Dùng chung Page Token đồng nghĩa các máy được cấp token có cùng quyền của token; không có thu hồi
riêng từng thiết bị hay khóa trả lời xuyên database. Nhóm phải kiểm soát người nhận secret, phân lượt
và tắt gửi trên các máy khác. Nếu token lộ, chủ App xử lý thu hồi/thay token cho cả nhóm; installer không
xoay token tự động. Phân công local không ngăn một CRM khác đã có token gửi tin.

Meta Development/Standard Access giữ nguyên: chỉ tài khoản App cho phép; dashboard không thống kê
khách mà Meta không chuyển webhook. Không Publish/App Review hoặc vượt quyền trong bản này.
Quick Tunnel có URL tạm và không bảo đảm uptime. Không đóng gói hostname hiện tại vào source.
Xem [Meta Page Webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/webhooks-for-pages/)
và [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

**Blocker lịch sử Git:** backups/hasaki_site_snapshot.hskenc vẫn ở các commit cũ dù đã ngừng tracking
và giữ local. Không giải mã/chứng nhận ẩn danh file này; nhóm cần thống nhất retention/chia sẻ trước
publish rộng. Không rewrite history hoặc force-push. Các hit api_key/api_secret lịch sử trong JSON
cũ đã được đối chiếu là field_hashes SHA-256, không phải plaintext; xem audit29/11.

Thay đổi mới để review trong working tree nhánh nhi, chưa stage/commit/push. Không triển khai lên
crm.localhost, không thay source runtime, dữ liệu hoặc credentials đang dùng.
