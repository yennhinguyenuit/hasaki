> Cập nhật sau triển khai 2026-11-28: Meta Verify and Save đã thành công. Nguyên
> nhân lỗi trung gian là gateway giới hạn 3 query fields trong khi Meta gửi 6;
> đã sửa, giữ nguyên token/URL/tunnel. Bản này ghi lịch sử chuẩn bị ban đầu; trạng
> thái hiện hành, quyền còn thiếu và kết quả test xem [Messenger Events Report](MESSENGER_EVENTS_REPORT.md).

# Messenger Webhook và Settings — 2026-11-28

Trạng thái: **local ready, đang chờ Nhi xác nhận mở Internet**.
Chưa khởi chạy cloudflared tunnel, chưa có hostname HTTPS công khai và chưa thử từ bên ngoài.
Không dùng URL localhost để đăng ký Meta. Callback chính xác chỉ có sau khi Quick Tunnel
được khởi chạy và kiểm thử; không tự tạo hoặc đoán hostname.

## Đã triển khai

- App endpoint: `/api/method/hasaki_social_inbox.webhooks.messenger`.
- GET kiểm tra mode=subscribe, verify token, challenge; trả HTTP 200 text/plain với
  challenge nguyên bản, giữ số 0 đầu. Không bọc JSON. Sai/missing token/mode/challenge
  hoặc tham số trùng bị từ chối. Không cần Page ID/App Secret để xác minh GET.
- POST vẫn cần cấu hình Page và App Secret, kiểm tra HMAC-SHA256 raw body bằng
  X-Hub-Signature-256 trước parse/ingest; sai chữ ký/body đổi bị chặn, không ghi dữ liệu.
- Verify Token tạo một lần bằng secrets.token_urlsafe(32); không tự rotate.
- Page ID, App ID, App Secret, Page Access Token, Graph version và flags được quản lý
  tại `http://crm.localhost:8000/hasaki-messenger-settings` hoặc link trong Messenger.
- Chỉ Administrator/System Manager truy cập Settings/API. Secret/token lưu Fernet
  encrypted theo encryption_key của site trong private/hasaki_messenger_settings.json,
  quyền file 0600, ghi atomic. File này không thuộc Git hoặc mount source App.
- GET Settings chỉ trả booleans secret đã lưu; không trả plaintext App Secret/Page Token.
  Trường secret trống khi mở form; bỏ trống khi lưu giữ nguyên secret cũ.
- Lấy Verify Token là POST có CSRF/session, response no-store; input mặc định masked,
  tự ẩn sau 60 giây, có nút copy/ẩn. Không ghi token vào log, report hoặc source.
- Kiểm tra kết nối chỉ GET Graph `/me?fields=id` với Bearer trong header để đối chiếu
  Page ID. Không gửi tin, không đăng ký subscription; chưa chứng minh pages_messaging
  hoặc token thuộc đúng App ID. Gửi thật vẫn tắt mặc định.

## Giới hạn bề mặt công khai

Luồng đã chuẩn bị: Cloudflare Quick Tunnel HTTPS → Windows 127.0.0.1:8787
→ **gateway chỉ một đường dẫn** `/webhooks/messenger`
→ 127.0.0.1:8000 + Host/X-Frappe-Site-Name cố định `crm.localhost`
→ endpoint Messenger của App trong Docker.

Cloudflared không trỏ trực tiếp tới port 8000. Gateway không bind 0.0.0.0; không mở
firewall, router port forwarding, Docker port/mount hoặc database. Các đường dẫn
/crm, /app, /api/resource, API Settings, /private, /assets và webhook Zalo đều bị chặn.
Cookie/Authorization/Host/site headers từ client không được chuyển tiếp. Chỉ GET
với đúng ba hub parameters hoặc POST JSON không query, body <=256 KiB. POST giữ
nguyên raw bytes và signature. Lỗi upstream được thay bằng nội dung tổng quát;
không chuyển traceback hoặc Set-Cookie từ Frappe ra Internet.

Gateway chuyển hub.verify_token từ query công khai sang X-Hasaki-Verify-Token ở
chặng nội bộ, để access log của Frappe không ghi token. Endpoint Frappe vẫn hỗ trợ
chuẩn GET hub.verify_token trực tiếp; không thử token thật bằng URL trực tiếp vào
Frappe hoặc in URL chứa token trong terminal. Gateway không log request URL/query.
Cloudflared dùng loglevel info, không dùng debug/trace chứa header hoặc URL request.

Đã có cloudflared 2025.8.1. Script Start-MessengerTunnel.ps1 **không có -Expose**
chỉ chạy gateway localhost. Chỉ chạy -Expose sau xác nhận của Nhi. Script dùng cấu
hình riêng trong LOCALAPPDATA/HasakiSocialInbox, không sửa config tunnel sẵn có;
process chạy hidden, lưu PID/start time để Stop-MessengerTunnel.ps1 chỉ dừng đúng
process do script tạo. Không cài Windows service hoặc tự mở lại khi reboot.
Cloudflare Quick Tunnel miễn phí, không cần account/domain, URL thay đổi khi chạy
lại và chỉ dùng thử nghiệm. Khi đổi hostname phải cập nhật Callback trong Meta.

## Passed / Failed / Not Tested

| Kết quả | Phạm vi |
|---|---|
| Passed 10/10 | Unit Settings: token ngẫu nhiên/mã hóa, idempotence, permission, giữ secret khi trống, GET exact challenge, header token, mock Page check, lỗi storage không lộ secret |
| Passed 7/7 | Gateway offline: chỉ một path, loopback, Host cố định, lọc header, raw bytes/chữ ký, query/method injection bị chặn |
| Passed 32/32 | Bộ test backend Social Inbox đã có |
| Passed 20/20 | HTTP thực + POST Meta/Zalo ký mô phỏng, replay đồng thời, body/signature sai bị từ chối |
| Passed 9/9 | Gateway đang chạy + UI Settings/session/CSRF/no-store/reveal/hide và Sales User bị từ chối |
| Passed | Build hai Vue bundle và đối chiếu 36 bảng; không thêm/xóa/sửa record cũ, chỉ loại User.last_active |
| Failed | Không có ca còn Failed trong lần kiểm thử cuối |
| Not Tested | Callback HTTPS từ Internet và xác minh Meta thật: chưa được phép mở tunnel |
| Not Tested | Page Access Token/permissions/App thật: chưa nhập credential trong Settings |
| Not Tested | Gửi tin thật: vẫn tắt, không có tin gửi đến nhà cung cấp trong đợt kiểm thử này |

UI test dùng session tạm theo cách kiểm thử của App, không reset mật khẩu hoặc đổi
User.last_login/last_ip; xóa SID/cache sau test. Kiểm thử Settings lưu credential giả
chỉ trong file tempfile tách biệt, không ghi đè file cấu hình đang dùng. Config provider
giả của HTTP suite được khôi phục nguyên byte. Hội thoại và tin nhắn bạn đã tạo trước
đợt này vẫn khớp fingerprint. Không chạy lại regression A4.8 gây ghi metadata; source
A4.8 không sửa, số liệu/hash các giao dịch cũ và pipeline được kiểm tra trực tiếp.

Backup được đọc CRC/tar đầy đủ: prefix 20261128_135125-crm_localhost, database
1.255.672 bytes, public files 14.151.680 bytes, private files 10.240 bytes và config
596 bytes. Backup/fingerprint/secret không đưa vào Git. Không migrate/schema change
vì Settings dùng private configuration và trang App, không tạo DocType mới.

## Nhi thao tác tại Settings

1. Đăng nhập Administrator hoặc System Manager; mở Messenger Settings.
2. Điền Page ID và App ID từ Meta App Hasaki CRM Integration. Điền App Secret và
   Page Access Token ở ô password; chọn Graph version được Meta App hỗ trợ rồi Lưu.
3. Giữ “Cho phép gửi tin thật” tắt trong lúc đăng ký webhook.
4. Bấm Lấy Verify Token → Chép token; dán trực tiếp vào ô Verify Token của Meta.
   Không dán token/secret vào chat, issue, ảnh chụp màn hình hoặc repository.
5. Sau khi duyệt mở tunnel, agent cung cấp Callback URL HTTPS chính xác, đã kiểm thử
   challenge từ ngoài và các đường dẫn bị chặn. Dán URL đó vào Meta → Verify and Save.
6. Chọn subscription `messages` cho luồng text mà App đã triển khai. Media/receipts
   và postback chưa xử lý trong bản này. Dùng nút Kiểm tra Page Access Token để
   kiểm tra danh tính Page; đây chưa phải kiểm thử gửi/nhận thật hoặc cấp quyền App.

Nguồn: [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/),
[origin Host header](https://developers.cloudflare.com/tunnel/reference/origin-parameters/),
[Meta Webhooks](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/).

Public HTTPS checker: test_public_messenger_callback.py requires explicit --approved, validates the generated hostname, rejects redirects and never prints token-bearing URLs. It has not been run against the Internet.
