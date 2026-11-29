# Hasaki CRM — bàn giao source

Frappe CRM với shared Hasaki Branding của nhóm, A4.8 WordPress/WooCommerce,
Messenger, Social Tracking và CRM02 (tư vấn → báo giá → đơn hàng → Payment → PDF).
Zalo đã được loại khỏi giao diện và luồng đang hỗ trợ. Không cần Meta credentials để chạy demo.

## Kiến trúc và phiên bản

```text
Facebook → HTTPS tunnel tùy chọn → gateway chỉ /webhooks/messenger
                                      ↓ signature verification
Browser → Frappe CRM + hasaki_social_inbox → Contact / Lead / Deal
                         ↓                         ↓
                HSK Conversation / Message   hasaki_integration
                                                   ↓
                                      HSK Order / Item / Payment
                         MariaDB + Redis + worker + Socket.IO
```

- `apps/hasaki_integration/`: API A4.8, 5 DocType giao dịch, frozen dataset, seeder, patches.
- `apps/hasaki_social_inbox/`: 3 DocType Social, provider adapters, CRM02, Vue assets,
  permissions, realtime, Settings và branding qua App hooks/page renderer; không patch core.
- `branding/`: source branding chung của Trâm. App Social mang bộ assets/theme
  tương ứng vào runtime qua hooks, không cần chép đè CRM core.
- `deployment/`, `requirements/`, `scripts/`, `compose.handoff.yaml`: cài đặt portable.

Baseline được pin trong [versions.json](deployment/versions.json): Frappe 15.127.1,
CRM 1.92.0, Python 3.12.15, Node 24.21.0, Yarn 1.22.22, Bench 5.31.0,
MariaDB 10.8, wkhtmltopdf 0.12.6.1 patched Qt. Không tự nâng core khi setup.
Docker Linux amd64 là target; Windows dùng Docker Desktop Linux containers/WSL2.
Docker Compose v2, Git, PowerShell 5.1+; ít nhất 8 GB RAM dành cho Docker, 15 GB disk,
Internet tới GitHub/PyPI/npm/Docker Hub. ARM64/native Windows Bench chưa được xác minh.

## Clone và cài mới trên Windows

Chạy từ thư mục cha do bạn chọn. Các lệnh sau dùng đúng cấu trúc repository:

```powershell
git clone --branch nhi https://github.com/yennhinguyenuit/hasaki.git hasaki-team-a48
Set-Location hasaki-team-a48
.\scripts\Initialize-HasakiConfig.ps1
.\scripts\Setup-Hasaki.ps1 -Action Up
```

Sau khi PR bàn giao được merge, chọn branch nhóm thống nhất thay cho `nhi`.
Không clone lại nếu đã có checkout: kiểm tra `git status`, bảo toàn thay đổi local,
`git pull --ff-only origin nhi`; nếu diverged/conflict, dừng và review merge.

Mở `http://hasaki-handoff.localhost:18000/crm`, đăng nhập `Administrator`; lấy mật khẩu
từ file **local** `.env.local`. Không gửi file đó vào chat/Git. Trình setup chỉ tạo project
`hasaki-*`, site mới khác `crm.localhost`, volume/network riêng, bind cổng về loopback.
Không mở CRM/database ra Internet, không tự tạo tunnel hoặc gọi Meta.

Setup tự clone core đúng release, tạo Python venv, cài dependencies/locked Yarn,
đồng bộ hai App vào Bench, install App còn thiếu, migrate, build CRM/App, áp dụng branding,
tạo master tổng hợp và seed dataset khi bật flag, khởi động worker/HTTP/Socket.IO rồi health check.
Lần đầu có thể mất 10–30 phút do tải dependencies/build. Không xóa volume khi chờ.

```powershell
.\scripts\Setup-Hasaki.ps1 -Action Status
.\scripts\Setup-Hasaki.ps1 -Action Stop
.\scripts\Setup-Hasaki.ps1 -Action Up
```

## Cập nhật site đã có

Với stack bàn giao này, kiểm tra Git sạch/backup source trước khi pull, giữ `.env.local`:

```powershell
git status --short
git pull --ff-only origin nhi
.\scripts\Setup-Hasaki.ps1 -Action Update
```

Updater backup database + files trước migrate, không install lại App đã có, không sửa token,
không ghi đè master/giao dịch. Nếu App runtime có chỉnh sửa khác lần sync trước, dừng để review.
Không reset/stash tự động. Setup không hỗ trợ tự đổi site/DB password của volume đã khởi tạo.

Bench hiện hữu ngoài stack mới: xem [SETUP.md](docs/SETUP.md). Phải có repository khả dụng
trong container; script không sửa Docker mount hoặc core. Giữ dữ liệu chung của Trâm;
không dùng synthetic bootstrap để thay master của nhóm.

## Cấu hình, dữ liệu và vận hành

- [Cấu hình và Messenger](docs/CONFIGURATION.md): private config, demo/live, webhook từng người.
- [Dataset V1](docs/DATASET_HANDOFF.md): 1.200 Order, 3.663 Item, 1.200 Payment,
  master tổng hợp, dry-run, retry migration đã đánh dấu và reconcile.
- [Kiểm thử / rollback](docs/TESTING_HANDOFF.md): regression, cleanup, build/restart, audit an toàn.
- [Báo cáo bàn giao](docs/HANDOFF_AUDIT.md): Passed, Failed và Not Tested thực tế.
- [Technical Contract](apps/hasaki_integration/hasaki_integration/TECHNICAL_CONTRACT.md).

Tài liệu lịch sử A4.2/A4.8 nằm trong repository để đối chiếu; hướng dẫn hiện tại tại đây
thay thế quy trình restore snapshot cũ cho cài đặt mới. Không cần database của máy Nhi.

## Sử dụng Social Commerce và kịch bản demo

Hướng dẫn giao diện hiện hành tại [Social Workspace](apps/hasaki_social_inbox/docs/SOCIAL_WORKSPACE_GUIDE.md),
[CRM02](apps/hasaki_social_inbox/docs/CRM02_GUIDE.md) và
[thanh toán/chứng từ](apps/hasaki_social_inbox/docs/CRM02_PAYMENT_GUIDE.md).
Các đoạn Zalo trong báo cáo cũ chỉ là lịch sử; module đang hỗ trợ Messenger.

Kịch bản bàn giao không cần credentials Meta:

1. Đăng nhập CRM, mở Social → Messenger, chọn Demo và hội thoại mẫu do setup tạo.
2. Kiểm tra Contact/Lead/Deal đã liên kết; tạo hồ sơ giả riêng nếu cần thực hành chuyển Lead → Deal.
3. Chọn CRM Product, tư vấn, thêm giỏ và tạo báo giá; xem/tải PDF rồi xác nhận tạo đơn.
4. Tạo HSK Payment Pending; kiểm tra đơn, tổng tiền và lịch sử chứng từ. Không đánh dấu Paid
   nếu chưa thực hiện nghiệp vụ xác nhận thanh toán phù hợp; không chuyển tiền hoặc giao hàng thật.
5. Mở Tracking, chọn đúng thời gian và scope Demo; dữ liệu TEST ở Live nằm trong scope TEST,
   không tự cộng vào số liệu kinh doanh. Kiểm tra lịch sử hội thoại và liên kết Order/Payment.
6. Phân vai: quản lý phân công, tư vấn viên thao tác hội thoại được giao; thành viên khác đối chiếu
   CRM records/Tracking. Giữ mã hồ sơ TEST riêng để nghiệm thu và dọn đúng bản ghi được tạo.

Demo/mô phỏng không gửi tin tới Facebook. Để nghiệm thu hai chiều thật, cấu hình Messenger
riêng theo tài liệu, dùng tài khoản Meta được cho phép và phối hợp gửi tin/ảnh trên điện thoại;
kiểm tra webhook → Message Log → hội thoại → UI/Tracking, rồi thử trả lời và mở PDF nhận được.
Không lấy kết quả browser/mock thay cho nghiệm thu Messenger thật.

## Troubleshooting

- `docker compose ... logs app` chỉ stage/error đã che secret; chi tiết trong
  Bench `logs/hasaki-setup.log`, coi là file private, không commit.
- Health timeout: kiểm tra Docker RAM/disk, network, cổng đang chiếm. Không `down -v`.
- Dependency download lỗi: giữ volumes/logs, sửa kết nối rồi chạy lại; nếu site tạo dở,
  giữ hiện trạng và review, không `--force`, reset hoặc restore chồng lên site.
- `Unmanaged/local App edit`: backup/diff rồi hợp nhất source; không xóa App để ép chạy.
- Mất tên/avatar/tin khách thường: xem phạm vi Meta Development/Standard Access trong Settings;
  dashboard chỉ thống kê dữ liệu webhook thực sự nhận, không đại diện toàn Page.
- UI cũ: build thành công rồi hard refresh, kiểm tra assets/Socket.IO. Không sửa core router.
- Seeder thiếu master/link: chạy dry-run và đối chiếu mapping; không sửa frozen JSON/hashes.

Không commit `.env.local`, site_config, cookies, provider credentials, backup, logs,
`node_modules`, cache hoặc evidence chứa dữ liệu thật. Không có lệnh push tự động.

Lần đăng nhập đầu, CRM có thể mở onboarding email/import/invite: với môi trường local đã
mute email, dùng **Skip setup** trong giao diện native để vào CRM; không cần cấu hình SMTP
để dùng Messenger demo. Không chạy thêm `branding/apply-branding.ps1`: setup đã áp dụng
branding qua App và giữ core sạch.
Nếu Windows chặn script do execution policy, kiểm tra source rồi chạy PowerShell riêng
với `-NoProfile -ExecutionPolicy Bypass -File` trỏ đúng script; không đổi policy toàn máy.
Trên Linux, bảo vệ `.env.local` bằng `chmod 600 .env.local`.
