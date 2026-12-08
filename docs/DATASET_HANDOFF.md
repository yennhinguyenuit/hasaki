# Dataset giao dịch V1 — source import an toàn

Frozen data trong `apps/hasaki_integration/hasaki_integration/demo_data/v1/` được đóng gói
trong Python App: manifest/hash, orders, payments, status_history, cohorts, master_snapshot,
demo_scenarios, safety_policy. Không sử dụng database dump hay snapshot của nhóm.
Định danh khách hàng giả; master portable tạo tên `Demo Customer KH...`, không có email/số điện thoại thật.
Sản phẩm là thông tin catalog công khai; không sao chép Contact thật.

Đích: 1.200 HSK Order, 3.663 HSK Order Item, 1.200 HSK Payment và history đúng frozen source.
Seeder giữ integration_key/external keys để chống trùng, không update/delete giao dịch có sẵn.
Collision hoặc drift được báo lỗi, không ghi đè để ép Passed.

## Site mới qua setup

Ba cờ master/dataset/social trong `.env.local` mặc định1 cho stack demo mới.
Setup tạo synthetic prerequisites trước bật transaction flag rồi `bench migrate` thực thi patch,
reconcile, và tạo một hội thoại Messenger demo không gọi API. Không cần credentials thật.

## Thành viên đã có master của nhóm

Backup database/files/source trước; không bootstrap synthetic masters trên site nhóm.
Kiểm tra Contact.custom_customer_id, Product.product_code/custom_cost_price/category và category
đúng mapping, Custom Field đúng Technical Contract. Chạy từ Bench của mình:

```sh
bench --site YOUR_SITE execute hasaki_integration.seed_demo_data.dry_run
bench --site YOUR_SITE set-config hasaki_enable_demo_data 1
bench --site YOUR_SITE migrate
bench --site YOUR_SITE execute hasaki_integration.seed_demo_data.reconcile
```

`YOUR_SITE` ở đây là tham số site do thành viên chọn, không phải tên site tạo sẵn.
Dry-run cần schema đã migrate nhưng không bật flag để preflight trước import.
Flag chính xác là **hasaki_enable_demo_data**, giá trị integer1 (không phải chuỗi `'true'`).

Patch `hasaki_integration.patches.seed_demo_transactions_v1` ở post_model_sync được ghi nhận
ngay cả khi flag chưa bật. Không xóa Patch Log: hook **after_migrate** gọi lại automatic_seed
khi bật flag sau này, nên chỉ cần bật flag rồi migrate lại. Có thể kiểm tra độc lập:

```sh
bench --site YOUR_SITE execute hasaki_integration.seed_demo_data.seed
bench --site YOUR_SITE execute hasaki_integration.seed_demo_data.reconcile
```

Marker `hasaki_demo_transactions_v1` lưu trạng thái dataset. Migrate lần2 và seed độc lập phải
không tạo thêm bản ghi; thiếu/khác dữ liệu hiện có phải điều tra trước, không sửa frozen hashes.
Seeder kiểm tra hook/controller/active automation để từ chối tác động ngoài ý muốn.

## Rollback

Nếu preflight/validation fail thì dừng. Nếu import fail, seeder rollback transaction import;
kiểm tra evidence/keys rồi review phạm vi tác động. Không reset naming series hoặc sửa timestamps.
Không restore toàn DB hoặc xóa dữ liệu giao dịch cũ tự động. Backup là tài sản private.
Chỉ restore vào site riêng sau chấp thuận của chủ site; mới kiểm thử restore mới được ghi Passed.
