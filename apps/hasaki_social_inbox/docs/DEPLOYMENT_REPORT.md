> Cập nhật 28/11/2026: xem [Messenger Live & commerce](MESSENGER_LIVE_COMMERCE_REPORT.md) và [khách ngoài nhóm](MESSENGER_PUBLIC_READINESS.md). Nội dung dưới giữ mốc kiểm thử lịch sử.

# Social Inbox Deployment Report — 2026-11-28

Đã triển khai App hasaki_social_inbox vào crm.localhost, sau khảo sát repository
nhánh nhi. Đọc handoff A4.2, Technical Contract, Data Dictionary, handover/API/source
A4.8 và tài liệu Demo Dataset. Không restore snapshot, tạo site thay thế, sửa
WordPress, core Frappe/CRM hoặc schema/controller A4.8. Không dùng BeautyMatch.

## Giai đoạn và source

| Giai đoạn | File/phần đã tạo hoặc sửa | Lệnh chính / kết quả |
|---|---|---|
| 1 | Baseline/fingerprint lưu private trên site | docker inspect, list-apps, audit DB/source; backup --with-files; gzip/tar đọc hết thành công |
| 2 | pyproject, modules, hooks, hai thư mục doctype; amendment Technical Contract chung | bench new-app --no-git (chỉ App mới); install-app hasaki_social_inbox thành công |
| 3 | services.py, permissions.py, validation.py, api/messenger.py, api/zalo.py | Permission, chống trùng, status, assignment và CRM link được test |
| 4 | adapters/messenger.py, adapters/zalo.py, webhooks.py | Fixture có chữ ký và callback đồng thời Passed; provider thật tắt |
| 5 | www/hasaki_messenger.py, hasaki_zalo.py, HTML, public/inbox.bundle.js, CSS, website.py, crm_launcher.js | yarn install; bench build --app hasaki_social_inbox Passed; hai URL/launcher CRM có thể mở |
| 6 | Liên kết customer/lead/deal; setup.py optional consultation | Dùng lại dữ liệu/Role/Pipeline, không tạo Contact hoặc đổi Lead/Deal |
| 7 | tests/test_inbox.py, test_http.py; scripts/test_browser.py | 32 + 20 + 12 Passed; A4.8 37 Passed; migrate lặp thành công |
| 8 | README, API_CONTRACT, DATA_DICTIONARY, DEMO_GUIDE, TEST_REPORT, reports JSON, SOURCE_FILES, sync helper | Source kiểm tra đóng gói, wheel đủ file, canonical/runtime hash khớp |

Các lần new-app đầu dừng tại prompt vì CRLF/lựa chọn workflow; lần hoàn tất tạo
một App mới duy nhất. Không chạy new-app hoặc install-app lại cho hasaki_integration.

## Backup và đối chiếu

Backup prefix `20261127_193837-crm_localhost` tại
`/home/frappe/frappe-bench/sites/crm.localhost/private/backups/`:
database.sql.gz 1.254.394 bytes, files.tar 14.151.680 bytes,
private-files.tar 10.240 bytes, site_config_backup.json 562 bytes.
Đã đọc trọn gzip/tar và parse config thành công, không restore.
Backup và fingerprint chi tiết không nằm trong repository.

Đối chiếu 30 bảng / 9.423 record trước cài đặt; toàn bộ dữ liệu nghiệp vụ cũ và
các trường User khác last_active được giữ nguyên. Cài App làm thay một record
DefaultValue có defkey=installed_apps theo yêu cầu. Rule phân công giữ nguyên cấu
hình, nhưng `Assignment Rule.modified` đổi do regression, nên phép so sánh metadata
nghiêm ngặt ghi Failed; không tự sửa dữ liệu để làm Passed.

Dataset: 1.200 HSK Order, 3.663 items, 1.200 Payment, 1.200 integration key duy nhất;
reconcile không sai khác. Tổng giá trị 1.691.883.950 VND; Completed + Paid
1.436.163.950 VND. Toàn site vẫn có 1.257 Order, 3.720 items, 1.215 Payment,
100 Lead, 30 Deal, 108 Contact. Chi tiết status/payment/link ở report JSON.
Không còn social document/deletion feed của test. Session browser tạm được xóa.

Site config chỉ bổ sung `hasaki_social_demo_enabled=1`; các key cũ giữ nguyên.
Provider config giả trong HTTP test đã khôi phục nguyên byte. Không bật gửi thật,
email hoặc scheduler. Không có token, secret, DB backup, file env hoặc log nhạy cảm
trong danh sách source bàn giao.

## Mở trực tiếp

- http://crm.localhost:8000/hasaki-messenger
- http://crm.localhost:8000/hasaki-zalo
- http://crm.localhost:8000/crm (launcher nổi hai mục ở góc dưới phải)
- http://crm.localhost:8000/app/hsk-social-conversation
- http://crm.localhost:8000/app/hsk-message-log

Đăng nhập CRM bằng user được cấp quyền. Không seed social record tự động; thao tác
“Nhận tin mô phỏng” tạo demo có chủ đích. Không có tin nào đã được gửi qua nhà cung cấp.

Git: chỉ bổ sung App mới và amendment Technical Contract trong repository nhóm.
Không stage, commit, push hoặc merge. Core git status sạch; symlink A4.8 không đổi.
Các giới hạn và Not Tested đọc TEST_REPORT.md trước khi bật live.
