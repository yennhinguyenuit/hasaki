> Cập nhật logic ghi nhận 29/11/2026: [Social Tracking Data Audit](SOCIAL_TRACKING_DATA_AUDIT.md). Khách chưa liên kết CRM vẫn được thống kê; TEST được nhận diện độc lập quyền mở hồ sơ, có thêm customer_stages/conversion_rates ở API và thông báo phạm vi Meta. Giữ 9 KPI/layout. Công thức cập nhật dưới đây bổ sung định nghĩa mới; các checkpoint cũ không chứng minh toàn bộ khách Page đã được cấp webhook.

> API bổ sung 2026-11-29: xem [Social Commerce API](SOCIAL_COMMERCE_API_CONTRACT.md), [Data Dictionary và KPI](SOCIAL_COMMERCE_DATA_DICTIONARY.md), [CRM02 Payment Guide](CRM02_PAYMENT_GUIDE.md). Nội dung bên dưới mô tả phiên bản trước vòng bổ sung thanh toán/funnel cohort.

# API workspace native CRM

Prefix `/api/method/hasaki_social_inbox.`. GET đọc, POST có session/CSRF cho thao
tác thay đổi. Tất cả kiểm tra Role và quyền document; không trả secret, cost price,
raw provider payload hoặc tự suy ra danh tính khách. API cũ giữ tương thích.

| Module | Method | HTTP / mục đích |
|---|---|---|
| workspace | bootstrap | GET: User, nhân viên, capability và lỗi gửi an toàn |
| workspace | inbox, detail | GET: tìm/lọc, unread, tên/ảnh, chat, CRM, ghi chú và đơn khách |
| workspace | mark_read | POST: chỉ dấu đọc Redis của User, không sửa giao dịch |
| workspace | catalog, product_record, lookup | GET: sản phẩm/hồ sơ có quyền đọc |
| workspace | save_customer | POST: create, create_lead, create_contact, link, edit; identity_confirmed bắt buộc |
| workspace | add_consultation_note | POST: ghi chú có request_id, không bắt tạo Lead |
| workspace | send_product | POST: gửi thông tin sản phẩm và card; request_id chống trùng |
| workspace | checkout | POST: signed preview + request_id; Order + Pending Payment atomic |
| workspace | order_list, order_record, order_detail | GET: quyền HSK Order; đơn cũ không bị liên kết lại |
| tracking | dashboard | GET: start_date, end_date, scope=business/test/demo, assigned_to, status |
| profiles | refresh | POST: conversation, force=0/1; Meta profile, cooldown và cache |
| profiles | set_label | POST: alias của hội thoại, không sửa Contact/Lead |
| attachments | upload | POST multipart: conversation, request_id, file; private ảnh/PDF ≤10 MB |
| attachments | send_quote_pdf | POST: conversation, quote, request_id, identity_confirmed |
| attachments | download_attachment | POST: message; chỉ File private gắn đúng Message có quyền đọc |
| token_lifecycle | connect_long_lived | POST System Manager: User Token tạm trong RAM, chỉ lưu encrypted Page Token đã kiểm tra |

Thay đổi action ghi customer được serialize; tạo mới kiểm tra trùng và yêu cầu
nhân viên xác minh. Edit kiểm tra version; Lead đã converted chỉnh qua Contact/Deal
native thay vì âm thầm ghi lại. Không tạo Contact/Lead tự động từ webhook/profile.
Ghi chú tham chiếu hội thoại hoặc Lead/Deal hiện có, vẫn đọc lại sau conversion.

Checkout ràng buộc giá, hàng, User, hội thoại và CRM links bằng preview HMAC 10 phút.
HSK Order/Payment dùng controller hiện tại; không thay schema A4.8. Retry cùng ID
trả lại chứng từ, không tạo đơn/payment thứ hai. Send tệp reserve Pending và commit
trước provider I/O; timeout không tự gửi lại. Chữ ký echo hợp nhất về Message cũ.

Profile tối thiểu nằm trong một Comment có chữ ký của App cho mỗi Conversation,
không thành CRM identity. Cache thành công 24 giờ, lỗi 1 giờ; manual refresh tối
đa một lần/phút. Queue cho hội thoại mới chỉ thực hiện khi đúng Page, PSID numeric,
provider bật và token không có lỗi đã biết. Avatar lỗi chuyển về chữ cái tên.

Provider health phân biệt token_expired, token_invalid, provider_api_blocked và
provider_permission_denied. API Meta không truy cập được thì quyền/token để chưa
xác định, không suy ra credential sai. Settings/tệp riêng tư không được mở qua
gateway; public chỉ `/webhooks/messenger`, GET raw challenge và POST HMAC.

## Dashboard additions — Social Tracking audit 29/11

`tracking.dashboard` thêm `data_scope` (nguồn received_webhooks, includes_unlinked_customers=true, all_page_customers_verified=false), `current.new_inbound_conversations`, `current.unlinked_conversations`, `customer_stages`, `conversion_rates`; các key cũ không đổi. `recent[].customer_stage` là nhóm current snapshot, không tự gắn CRM links.

`customer_stages` có new/consulting/lead/deal/purchased, các nhóm loại trừ nhau. `conversion_rates` có cohort/ordered_conversations/paid_conversations/to_order/to_paid; distinct hội thoại qua mọi luồng, kể cả direct Contact chưa Lead/Deal. Mẫu số 0 trả null. Không nhầm với funnel Lead→Deal hiện có.

`messenger_settings.get_settings` thêm cùng `data_scope`; các boolean kiểm chứng access level để false khi chưa được xác minh Dashboard, không suy ra từ token scopes. Không trả thêm secret hoặc danh tính người gửi.
