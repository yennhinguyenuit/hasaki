> **Bàn giao portable 2026-11-29:** dùng [README repository](../../README.md) và `docs/SETUP.md` ở root để cài mới/cập nhật. Các mốc kiểm thử và đường dẫn máy nguồn bên dưới là lịch sử; không cần snapshot, không dùng lệnh copy để ghi đè App có chỉnh sửa local.

> Theme chung của Trâm đã triển khai và kiểm thử trên site: [báo cáo nghiệm thu](docs/HASAKI_TEAM_THEME_DEPLOYMENT_REPORT.md), [cơ chế tích hợp và rollback](docs/HASAKI_TEAM_THEME_INTEGRATION.md). Không tải đồng thời theme qua App và patch core.

> Kiểm tra Social Tracking mới nhất: [Data Audit](docs/SOCIAL_TRACKING_DATA_AUDIT.md), [file thay đổi](docs/SOCIAL_TRACKING_CHANGED_FILES.txt). Nhận và đếm khách chưa có CRM links; tách rõ dữ liệu TEST và phạm vi webhook Meta.

> Cập nhật frontend 29/11/2026: [Báo cáo hiện tại](docs/HASAKI_FRONTEND_MESSENGER_ACCEPTANCE_REPORT.md), [file thay đổi](docs/HASAKI_FRONTEND_CHANGED_FILES.txt). Hasaki CRM dùng branding/Settings gốc; giữ tùy chỉnh logo người dùng. Ảnh/reaction và sáu tệp Messenger thật đã kiểm tra. Audit tuyệt đối có chênh lệch metadata được ghi rõ, không tuyên bố mọi kiểm tra Passed. Báo cáo Social Commerce cũ bên dưới là mốc lịch sử.

> Cập nhật Social Commerce 2026-11-29: [Báo cáo nghiệm thu](docs/SOCIAL_COMMERCE_ACCEPTANCE_REPORT.md), [CRM02 và thanh toán](docs/CRM02_PAYMENT_GUIDE.md), [API Contract](docs/SOCIAL_COMMERCE_API_CONTRACT.md), [Data Dictionary](docs/SOCIAL_COMMERCE_DATA_DICTIONARY.md). Báo cáo UI trước đây là mốc lịch sử; bản này có thêm payment/shipping metadata và vòng redesign mới.

# Hasaki Social Inbox

Candidate CRM02 ngày 30/11/2026: [kết quả nghiệm thu](../../docs/CRM02_ACCEPTANCE_REPORT.md),
[mapping BPMN](../../docs/CRM02_BPMN_MAPPING.md), [sáu kịch bản và triển khai](../../docs/CRM02_DEMO_GUIDE.md).
Thêm guard Order/Payment/Deal, follow-up scheduler, HSK Skin Profile có consent và handoff phòng ban.
Source này được kiểm thử trên Docker độc lập; chưa ghi đè runtime crm.localhost. Các báo cáo cũ
bên dưới chỉ xác nhận phạm vi và source tại mốc tương ứng.

Custom App Messenger và CRM02 cho Frappe 15 / Frappe CRM 1.92.0. Giao diện xanh
Hasaki chạy trực tiếp trong CRM, dùng phiên đăng nhập, phân quyền và pipeline hiện
có. Không sửa core, không dùng iframe hoặc BeautyMatch. Zalo đã được gỡ.

| Chức năng | Đường dẫn |
|---|---|
| Messenger | `/crm/messenger` |
| Social Tracking | `/crm/social-tracking` |
| Danh sách đơn | `/crm/orders` |
| Chi tiết đơn | `/crm/orders/MA_DON` |
| Cấu hình bảo mật (System Manager) | `/hasaki-messenger-settings` |

Bookmark `/hasaki-messenger` chuyển đến Messenger trong CRM. Sidebar Social có
Messenger và Tracking; Orders mở trong cùng ứng dụng. Các trang CRM khác giữ
chức năng sẵn có.

## Chức năng

- Messenger nhận text, attachment và Page echo; cập nhật Delivered/Read, chỉnh sửa,
  biểu cảm, postback và referral. Webhook xác minh chữ ký, chống trùng và không tự
  biến sự kiện thành Lead. App Meta hiện giữ Development.
- Tên/ảnh Facebook được lưu riêng với tên Contact/Lead. Đồng bộ cả hội thoại cũ,
  thử đồng bộ khi có hội thoại mới, hỗ trợ tên nhân viên đặt. Không ghép khách theo
  tên hoặc PSID. Profile dùng Comment có chữ ký và cache, không thêm schema.
- Chat/tư vấn không bắt buộc có hồ sơ CRM. Nhân viên chủ động tạo hoặc liên kết
  Contact/Lead, chuyển Deal bằng controller CRM, giữ ghi chú trước/sau chuyển đổi.
- Chọn CRM Product, tư vấn, báo giá PDF, xem trước giá server, tạo HSK Order và
  Payment Pending trong một giao dịch. Thu tiền và giao hàng là hai nghiệp vụ riêng.
- PDF/ảnh gửi đi lưu riêng tư, kiểm tra quyền khi tải. Gửi tệp cần xác nhận; timeout
  giữ Pending để đối soát, không tự gửi lại. Chỉ gửi thật khi quản trị đã bật và Meta
  cho phép.
- Tracking đọc dữ liệu thật, mặc định loại TEST; có lọc ngày, nhân viên, trạng thái,
  bảng tư vấn viên, sản phẩm, loại tương tác và liên kết CRM. Không dựng số liệu giả.

Đọc [hướng dẫn sử dụng](docs/SOCIAL_WORKSPACE_GUIDE.md),
[định nghĩa KPI](docs/SOCIAL_KPI_DEFINITIONS.md),
[API workspace](docs/SOCIAL_WORKSPACE_API.md),
[token dài hạn](docs/LONG_LIVED_PAGE_TOKEN_GUIDE.md) và
[báo cáo triển khai hiện tại](docs/SOCIAL_UI_DEPLOYMENT_REPORT.md).
Các báo cáo ngày 28/11 về cài App, live test, CRM02 và gỡ Zalo được giữ như bằng
chứng lịch sử; không dùng chúng để suy ra trạng thái token hoặc tunnel hiện tại.

## Cập nhật App đã cài

Source bàn giao thuộc `apps/hasaki_social_inbox/` trên nhánh `nhi`. Khi máy có
runtime mirror riêng, đồng bộ theo manifest:

```powershell
python scripts/sync_runtime.py --target "DUONG_DAN_RUNTIME/hasaki_social_inbox"
python scripts/sync_runtime.py --target "DUONG_DAN_RUNTIME/hasaki_social_inbox" --check
```

Trong Bench đang dùng (thay `SITE` bằng site của thành viên):

```sh
bench --site SITE list-apps
yarn --cwd apps/hasaki_social_inbox install --frozen-lockfile
bench --site SITE migrate
bench build --app hasaki_social_inbox
bench --site SITE clear-cache
```

Không `new-app`, không cài lại App đã có, không thay Docker/mount/symlink đang
hoạt động. Production reload worker theo quy trình Bench hiện có. Bản cập nhật UI
này không yêu cầu schema mới; site hiện tại chỉ đồng bộ/build/clear-cache.
Bridge định tuyến được kiểm tra trên CRM 1.92.0: lookup root Vue là điểm phụ thuộc
phiên bản, sau đó dùng API công khai `router.addRoute`; nâng CRM cần kiểm thử lại.

Thành viên chưa có App: quản trị đưa chính thư mục App vào Bench bền vững,
cài editable package và chỉ chạy `install-app hasaki_social_inbox` nếu `list-apps`
chưa có. Cần cài `crm` và `hasaki_integration` trước, cùng Master Data/Role của nhóm.
App không tự tạo lại pipeline, Role hoặc giao dịch A4.8. Cài mới trên Bench khác
chưa được kiểm thử end-to-end trong đợt UI này.

Demo nội bộ là tùy chọn: `bench --site SITE set-config hasaki_social_demo_enabled 1`.
Flag này không cấp quyền gửi Messenger thật hoặc nạp Transaction Dataset A4.8.
Credential của mỗi site nhập riêng qua Settings, không chia sẻ bằng Git. Không
tự đổi Callback của Meta App đang dùng chung khi thành viên chỉ nhận source.

## Kiểm thử

Unit/controller dùng fixture và rollback. Các suite hiện tại:

```sh
bench --site SITE execute hasaki_social_inbox.tests.test_workspace.run
bench --site SITE execute hasaki_social_inbox.tests.test_profile_lifecycle.run
bench --site SITE execute hasaki_social_inbox.tests.test_provider_health.run
bench --site SITE execute hasaki_social_inbox.tests.test_meta_checks.run
bench --site SITE execute hasaki_social_inbox.tests.test_workflow.run
bench --site SITE execute hasaki_social_inbox.tests.test_commerce.run
bench --site SITE execute hasaki_social_inbox.tests.test_messenger_events.run
```

HTTP local có chữ ký: `hasaki_social_inbox.tests.test_messenger_signed_http.run`.
Suite này dùng secret trong bộ nhớ để ký peer giả, không đổi provider config và
không gửi Graph API. Chỉ chạy ở `crm.localhost` khi chủ site đã cho phép kiểm thử.
Suite `test_http` cũ không phù hợp vận hành live: không dùng thay signed_http.

Trình duyệt (Python Playwright + Chromium):

```sh
python scripts/test_social_workspace_browser.py --browser PATH_TO_CHROMIUM --output LOCAL_RESULT.json --screenshots LOCAL_SCREENSHOT_DIR
```

Suite dùng session Administrator tạm, không đổi mật khẩu/last_login/last_ip; tạo
đúng fixture giả, chặn gửi provider và dọn trong `finally`. Sequence chứng từ có
thể tăng và không được reset. Không đưa ảnh inbox thật, SID, kết quả private, backup,
file môi trường hoặc log vào Git. Browser suite cũ thuộc giao diện standalone được
giữ như lịch sử, không phải suite nghiệm thu giao diện native hiện tại.

## Bản bàn giao hiện hành

Chỉ DEMO và LIVE DIRECT; LIVE TEAM/OAuth/ngrok đã dừng. Xem
[cấu hình và luân phiên webhook](../../docs/CONFIGURATION.md) và
[kết quả kiểm thử30/11](../../docs/DIRECT_DEMO_HANDOFF.md).

## Auto Lead và chốt COD / Banking

Feature opt-in dùng định danh Page/PSID, profile và signed records trên các DocType hiện có. Không thêm schema hoặc provider thanh toán. Sale sửa thông tin trong Messenger, checkout native một transaction; COD bàn giao ngay, Banking chỉ khi processor xác nhận đủ tiền. [Thao tác và cấu hình](../../docs/MESSENGER_COD_BANKING_DEMO_GUIDE.md), [kết quả và Not Tested](../../docs/MESSENGER_SALES_FLOW_ACCEPTANCE.md). Simulator chỉ Administrator và đơn Banking TEST, QR không dùng chuyển tiền thật.
