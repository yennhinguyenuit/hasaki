# Kiểm thử và rollback

Chạy regression trên site độc lập có `hasaki_handoff_demo_site=1`; không dùng Frappe test runner
để seed master vào production. Helpers mới từ chối `crm.localhost`. Không điền token thật trên site test.

Các lệnh trong container `app` của Compose stack bàn giao, cwd `/home/frappe/hasaki-bench`:

```sh
bench --site hasaki-handoff.localhost execute hasaki_social_inbox.handoff_regression.backend
bench --site hasaki-handoff.localhost execute hasaki_social_inbox.tests.test_a48_http_regression.run
bench --site hasaki-handoff.localhost execute hasaki_social_inbox.handoff_regression.signed_http
bench --site hasaki-handoff.localhost execute hasaki_integration.seed_demo_data.reconcile
```

Signed HTTP chỉ dùng secret tổng hợp tạm trên site riêng, restore site_config đúng byte;
không đổi secret live. A4.8 wrapper dùng credential của user tổng hợp, cleanup đúng run-owned
records. Browser tests tạo Contact/Lead/Deal/Order/Payment tạm rồi cleanup IDs thuộc chính run;
không xóa customer khác, không reset sequence/timestamps. Private evidence giữ ngoài source.

Browser: host Python3.12+ và `pip install playwright==1.65.2`; `playwright install chromium`.
Đặt `HSK_TEST_SITE`, `HSK_TEST_CONTAINER`, `HSK_TEST_BENCH`, `HSK_TEST_BASE_URL` theo stack riêng.
Mỗi script `--help` cho biết tham số output/browser; viết outputs ra thư mục private ngoài repository.
Các entrypoint được hỗ trợ: `test_social_workspace_browser.py` (CRM02),
`test_crm_branding_browser.py` (native shell), `test_tracking_scope_browser.py`,
`test_messenger_settings_ui.py`. Test script cũ khác còn giữ để đối chiếu lịch sử;
không chạy default của chúng trên máy/site của người khác.

Gateway: chạy `python -m unittest discover -s apps/hasaki_social_inbox/scripts -p test_messenger_gateway.py`.
Kiểm tra dataset package: `python apps/hasaki_integration/scripts/verify_demo_package.py`.
Full status/limitations thực tế nằm trong HANDOFF_AUDIT; unit test không thay live E2E Meta.

## Rollback an toàn

Trước update, giữ source archive/hash và full backup DB/public/private/config. Kiểm tra gzip/tar,
không chỉ tên file. Khi source/build fail, dừng bước kế tiếp; giữ log private. Đưa source App
về bản đã backup sau review, build lại assets, restart đúng service; giữ core và database hiện tại.
Schema mới không tự downgrade khi lùi source; review compatibility trước. Nếu cần DB restore,
xin chủ site chấp thuận và ưu tiên restore bản sao trên site khác; setup không tự restore.
Không `reset --hard`, `clean -fd`, `stash`, `down -v` hoặc `bench reinstall` để làm test Passed.

## Hai đường cài đặt / bật flag sau patch

Acceptance sau tạo **hai site mới** trong Bench độc lập do setup sở hữu; từ chối site đã có,
không reset/drop/restore. Chỉ chạy khi chủ môi trường đồng ý tạo test sites:

```sh
docker compose --env-file .env.local -f compose.handoff.yaml exec -T app python /opt/hasaki/scripts/verify_install_paths.py --bench /home/frappe/hasaki-bench --prefix hasaki-check
```

Lần1 chuẩn bị master tổng hợp trên site trống, bật flag trước install Integration và kiểm tra
after_install. Lần2 migrate khi flag tắt, chứng minh Patch Log đã đánh dấu nhưng Order=0, rồi
bật flag/migrate để kiểm tra after_migrate retry. Cả hai chạy migrate/seed lại và so toàn bộ hash
Order/Item/Payment/History. Evidence giữ ở site/private. Rerun chọn prefix mới, không xóa probe lỗi.

Browser entrypoints thực hiện Skip setup bằng UI native nếu site mới còn màn hình onboarding;
không chèn flag DB để giả lập UI đã sẵn sàng. Các helper được hỗ trợ bắt buộc đặt đủ 4 biến
HSK_TEST_*; không mặc định tới crm.localhost/container của máy nguồn.

## Phạm vi kiểm thử sau khi dừng LIVE TEAM

Chỉ bàn giao DEMO và LIVE DIRECT. Kết quả hai CRM với provider giả của nhánh nghiên cứu
LIVE TEAM không được dùng làm bằng chứng Messenger thật hoặc đưa relay vào bản bàn giao.
Hai database thử nghiệm riêng giữ nguyên frozen subset1200 Order/3663 Item/1200 Payment.
DEMO tạo chứng từ TEST riêng, giữ ledger ngoài Git; không sửa dữ liệu để ép Passed.
Xem báo cáo [DIRECT/DEMO](DIRECT_DEMO_HANDOFF.md) cho kết quả hiện hành và Not Tested.

## Acceptance năm bộ phận mới nhất

Sau khi đặt đủ HSK_TEST_* của site Demo độc lập, chạy các script dưới `apps/hasaki_social_inbox/scripts`: `test_crm02_final_rbac.py` (toàn menu + denial,127 assertions), `test_crm02_business_browser.py` (happy path bằng UI), `test_crm02_business_http.py` (sáu case và scheduler thật), `test_crm02_transactions.py` (DB rollback, hai HTTP session đồng thời, PDF thật và KPI chính xác). Dùng `--output` trỏ thư mục private ngoài repository; browser script hỗ trợ `--browser`.
Test ORM49 ca: `hasaki_social_inbox.tests.test_business_flow.BusinessFlowTests`, chạy unittest trong Bench đã init/connect trên site Demo; rollback finally. Suite chặn network và dùng fixture tổng hợp. Không dùng helper này lên production hoặc chạy đồng thời browser login với A4.8 snapshot.
Happy path cần case mới; script có thể xác minh hồ sơ cũ nhưng chỉ report `timer_reused_existing=false` chứng minh timer chạy mới. Seeder không reset terminal case. Chọn site/batch mới theo Demo Guide khi cần fresh proof.
Xem [audit cuối](CRM02_FINAL_AUDIT.md) cho Passed/Failed/Partial/Not Tested; không cộng lượt mock vào số live-provider tests.
