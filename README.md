# Hasaki CRM — bàn giao source

> Luồng tư vấn bán hàng được gọi **CRM01 trong báo cáo**. Namespace, file và site config `crm02`/`hasaki_crm02_*` được giữ nguyên để tương thích; không đổi tên kỹ thuật hàng loạt. Xem [phạm vi bàn giao CRM01](docs/CRM01_RELEASE_HANDOFF.md).

> Quy trình cập nhật 05/12/2026: [hướng dẫn CRM02 cuối](docs/HASAKI_CRM02_FINAL_DEMO_GUIDE.md), [nghiệm thu và giới hạn](docs/HASAKI_CRM02_FINAL_ACCEPTANCE.md). Báo giá PNG trước Contact/Deal; chứng từ Order/Payment PNG + PDF; CSKH phụ trách chăm sóc sau mua, Sale giữ hội thoại.

> Quy trình Messenger hiện hành: [COD và năm bộ phận](docs/COD_FIVE_ROLES_GUIDE.md). Sale phụ trách chat/đối soát đơn được giao; Kho giao và thu đủ COD trong một lần lưu. Thu ngân không còn hoạt động.

> Phân công mới khi `hasaki_social_sales_led=1`: Sale phụ trách toàn bộ Messenger; Marketing phụ trách Social Tracking. Xem [hướng dẫn](docs/SOCIAL_DEPARTMENT_GUIDE.md) và [kết quả kiểm thử](docs/SOCIAL_SALES_MARKETING_REPORT.md). Quy trình cũ bên dưới áp dụng khi key chưa bật.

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
- `apps/hasaki_social_inbox/`: Social Conversation, Message Log, Messenger Event và Skin Profile, provider adapters, CRM02, Vue assets,
  permissions, realtime, Settings và branding qua App hooks/page renderer; adapter Vue theo phiên bản được pin, không sửa source core.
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
từ file **local** `.env.local`. Tài khoản `demo@hasaki.example` dùng mật khẩu riêng
`HASAKI_DEMO_PASSWORD` được sinh lúc cài mới; năm tài khoản bộ phận CRM02 có thông tin đăng nhập ở phần CRM02 bên dưới. Không gửi file đó vào chat/Git. Trình setup chỉ tạo project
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

1. Đăng nhập bằng tài khoản bộ phận do installer cấp, mở Trang chủ để xem đúng công việc được phân quyền.
2. Marketing mở Messenger → Thực hành/Demo, chọn hội thoại được chuẩn bị và bấm **Tiếp nhận và phân công CSKH**.
3. CSKH xác nhận nhu cầu/danh tính, ghi hồ sơ da khi có consent rồi bàn giao Kinh doanh bằng hành động đủ điều kiện.
4. Kinh doanh chọn sản phẩm, lập báo giá và xác nhận chốt; hệ thống tạo một Order và Payment Pending.
5. Kho xử lý/giao nhận; Quản lý đối soát số tiền. Chỉ khi giao thành công và thu đủ mới Completed/Won, sinh một việc hậu mãi cho CSKH.
6. Quản lý kiểm tra Tracking đúng scope; nhân viên không có menu báo cáo tổng hợp. Công cụ mô phỏng/debug chỉ dành Administrator.

Chi tiết nút/trường và sáu ngoại lệ: [CRM02_DEMO_GUIDE.md](docs/CRM02_DEMO_GUIDE.md).
Lượt thực hành mới dùng `business_demo.prepare(batch=...)` trên site độc lập, không reset các hồ sơ đã hoàn tất.

Demo/mô phỏng không gửi tin tới Facebook. Để nghiệm thu hai chiều thật, cấu hình Messenger
LIVE DIRECT theo tài liệu, dùng chung App/Page và token được chia sẻ riêng;
luân phiên một callback đang hoạt động giữa các máy, dùng tài khoản Meta được cho phép và phối hợp gửi tin/ảnh trên điện thoại;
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

Bản bàn giao chỉ có DEMO và LIVE DIRECT. LIVE TEAM, GitHub App/OAuth và ngrok đã dừng;
không có relay hoặc mã kết nối nhóm. Xem [quy trình luân phiên webhook](docs/CONFIGURATION.md).

## CRM02 liên phòng ban

Candidate bổ sung consent Skin Profile, ack trước native Available assignment, timer/follow-up,
bàn giao Sales/Kho/Thu ngân/CSKH và aftercare. Completed/Won được chặn ở backend đến khi giao
thành công và đối soát đủ Paid. Bộ cài Docker DEMO local tạo sáu Username native:
`mkt`, `cskh`, `sale`, `kho`, `thungan`, `quanly`; mật khẩu thực hành ban đầu `demo`.
Email nội bộ giữ nguyên. Chỉ bật Allow Login using User Name, không hạ chính sách mật khẩu toàn site.
Administrator và `demo@hasaki.example` vẫn dùng mật khẩu riêng. Installer chạy lại không reset mật khẩu
đã đổi sau lần cấu hình đầu; không dùng tài khoản đơn giản này cho môi trường public/LIVE vận hành.

Đọc [hướng dẫn sáu kịch bản](docs/CRM02_DEMO_GUIDE.md), [mapping BPMN](docs/CRM02_BPMN_MAPPING.md)
và [kết quả/Not Tested](docs/CRM02_ACCEPTANCE_REPORT.md) trước khi triển khai site đang dùng.
Không bật CRM02 WordPress hoặc SMTP thật chỉ để hoàn tất demo; phải cấu hình và kiểm thử riêng.

Ngày 01/12/2026, CRM02 đã được nghiệm thu độc lập và triển khai lên site của chủ dự án; sáu kịch bản, UI thực và A4.8 production đã kiểm tra.
Thành viên vẫn dùng Docker local riêng và installer ở trên; không mang scope nghiệm thu hoặc credentials của chủ site vào máy mình.
Xem hướng dẫn READY/tài khoản và ảnh production trong các tài liệu CRM02. Không có bước stage/commit/push tự động.


## CRM02 năm bộ phận (candidate refactor)

Source bổ sung capability policy thống nhất, intake/qualification/close-sale actions, Kho chỉ nhận snapshot giao nhận,
Quản lý đối soát và nhãn tiếng Việt. Bản này đang nghiệm thu trên Docker độc lập; chưa thay runtime `crm.localhost`.
Đọc [ma trận quyền](docs/CRM02_ROLE_PERMISSION_MATRIX.md), [automation](docs/CRM02_AUTOMATION_FLOW.md),
[hướng dẫn thực hành](docs/CRM02_DEMO_GUIDE.md) và [cấu hình opt-in](docs/CONFIGURATION.md).
Không dùng kết quả baseline production cũ để kết luận refactor mới đã Passed. Chưa stage/commit/push.

## Nghiệm thu refactor CRM02 năm bộ phận

Bản nguồn opt-in và báo cáo hiện hành ở [CRM02_ACCEPTANCE_REPORT.md](docs/CRM02_ACCEPTANCE_REPORT.md).
Đọc [ma trận quyền](docs/CRM02_ROLE_PERMISSION_MATRIX.md), [automation](docs/CRM02_AUTOMATION_FLOW.md),
[mapping BPMN](docs/CRM02_BPMN_MAPPING.md), [UI](docs/CRM02_UI_STANDARDIZATION.md) và
[hướng dẫn thực hành](docs/CRM02_DEMO_GUIDE.md) trước khi bật lên site có dữ liệu.
Installer site DEMO độc lập bật policy mới; site đang dùng giữ mặc định tắt đến khi chủ site nghiệm thu.
Credentials được cấp/lưu private; không có mật khẩu chung trong source. Báo cáo phân biệt unit mock,
HTTP/browser DEMO và Messenger thật; cold install cuối và LIVE flow mới chưa được nghiệm thu.

## Audit candidate ngày 02/12/2026

Xem [báo cáo audit cuối](docs/CRM02_FINAL_AUDIT.md) và [ma trận quyền](docs/CRM02_ROLE_PERMISSION_MATRIX.md).
Bản sửa chỉ nằm ở source/candidate; không tự triển khai lên `crm.localhost`, không stage/commit/push.
VND được đặt mặc định khi cấu hình CRM đang trống trong rollout opt-in; không viết lại các Deal lịch sử.
Sau lỗi tải dependencies, chạy lại cùng installer/project, giữ volume; không tắt kiểm tra TLS hoặc sửa lockfile.

### Messenger tự tiếp nhận và chốt COD / Banking

Luồng opt-in mới tự tạo Lead theo định danh Facebook, cho Sale chỉnh thông tin khách trong Messenger và chốt đơn một transaction. COD chuyển Kho ngay; Banking chờ processor xác nhận đủ tiền. Xem [hướng dẫn thao tác](docs/MESSENGER_COD_BANKING_DEMO_GUIDE.md) và [cấu hình](docs/CONFIGURATION.md). Không thay token/secret hiện có, không tự tích hợp ngân hàng hoặc gửi tiền thật.
