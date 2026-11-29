# Cấu hình private và Messenger

`.env.example` chỉ điều khiển stack mới. Không chứa Meta token. `Initialize-HasakiConfig.ps1`
tạo password private trong `.env.local`; không in hoặc thay password của site hiện hữu.

| Biến Compose | Mục đích |
|---|---|
| COMPOSE_PROJECT_NAME | Project `hasaki-*` riêng, không dùng `crm` |
| HASAKI_SITE | Tên site *.localhost riêng |
| HASAKI_HTTP_PORT / HASAKI_SOCKET_PORT | Cổng host loopback riêng |
| HASAKI_DB_ROOT_PASSWORD / HASAKI_ADMIN_PASSWORD | Chỉ tạo mới; private, không dùng password nhóm |
| HASAKI_DEMO_MASTERS | 1 chỉ trên isolated site do setup tạo: 100 Contact giả, 200 sản phẩm public, 14 category |
| HASAKI_ENABLE_DEMO_DATA | 1 ánh xạ site config `hasaki_enable_demo_data` |
| HASAKI_SOCIAL_DEMO | 1 ánh xạ `hasaki_social_demo_enabled`; demo không gọi Graph |
| HASAKI_ALLOW_TESTS | 1 ánh xạ `allow_tests`, chỉ independent test site |

Installer mới đặt `mute_emails=1`, `developer_mode=0`, `host_name` của site riêng.
`hasaki_handoff_demo_site=1` và `hasaki_handoff_masters_ready=1` là guard/marker synthetic;
không đặt trên site thật để chạy bootstrap. Không tự chép config mới sang `crm.localhost`.

## Messenger riêng cho từng thành viên

1. Chạy demo trước tại `/hasaki-messenger` (hoặc Messenger trong `/crm`), chọn Demo.
2. Muốn live, mỗi người sử dụng Page/App được phép của mình. Mở `/hasaki-messenger-settings`
   bằng Administrator/System Manager, nhập Page ID, App ID, Graph version, App Secret và
   Page Access Token tại UI; không qua file source, terminal history hoặc chat.
3. Dùng luồng Page Token dài hạn trong Settings nếu có User Token đúng App/Page/quyền.
   Kiểm tra identity/type/expiry và `pages_messaging`, `pages_manage_metadata`, `pages_show_list`.
   Long-lived không bảo đảm vô hạn; thu hồi/quyền/account có thể làm token hết hiệu lực.
4. Development/Standard Access chỉ nhận những tài khoản Meta cho phép. Admin/Developer/Tester
   phải chấp nhận role. Khách thường có thể xuất hiện ở Business Suite nhưng không được webhook
   chuyển tới App. Không vượt quyền; Advanced Access/App Review/Publish là bước tương lai.
5. Sau chấp thuận công khai **chỉ webhook**, dùng gateway (loopback) với site/cổng riêng:

```powershell
.\apps\hasaki_social_inbox\scripts\Start-MessengerTunnel.ps1 -Site hasaki-handoff.localhost -FrappePort 18000 -GatewayPort 18787
# Chỉ thêm -Expose khi chủ môi trường xác nhận mở endpoint ra Internet.
```

`-Expose` tạo Quick Tunnel tới gateway18787; KHÔNG trỏ cloudflared tới18000/8000.
Chỉ `/webhooks/messenger` cho GET/POST; CRM/login/API/assets/private đều bị chặn.
Callback là hostname HTTPS **mới do tunnel của bạn tạo** + `/webhooks/messenger`, không dùng
callback của Nhi. Lấy Verify Token tại Settings, dán URL thuần vào Meta, Verify and save.
Tunnel Quick đổi hostname khi khởi động lại; callback phải cập nhật cho đúng App của bạn.
Gateway Host + X-Frappe-Site-Name lấy từ `-Site`, không từ caller; POST kiểm tra HMAC SHA256.
Giữ `.env.local`, site encryption_key và file Settings private để giải mã secret sau backup.

Helper kiểm tra callback dùng biến `HSK_TEST_SITE`, `HSK_TEST_CONTAINER`, `HSK_TEST_BENCH`,
`HSK_TEST_BASE_URL` chỉ tới môi trường của bạn; không dùng default máy Nhi.
Stop tunnel bằng `Stop-MessengerTunnel.ps1 -StateDirectory` đúng thư mục trạng thái riêng.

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

Không restart tunnel hoặc thay callback tự động trong quy trình setup/commit. Named Tunnel
hay ngrok là lựa chọn tương lai cần chủ môi trường thống nhất trước khi chuyển dịch vụ.
