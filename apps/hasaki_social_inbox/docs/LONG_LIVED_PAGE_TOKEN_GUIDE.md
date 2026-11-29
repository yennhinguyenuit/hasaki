# Kết nối Page Access Token dài hạn

Chỉ Administrator/System Manager thao tác tại `/hasaki-messenger-settings` trên
máy local. Không gửi token hoặc App Secret qua chat, ảnh chụp, Git hay terminal.
Giữ nguyên Verify Token và Callback đã xác minh.

1. Mở Meta Graph API Explorer, chọn **Hasaki CRM Integration**, đúng Graph version
   được App hỗ trợ và tài khoản có vai trò trên Page/App Development.
2. Chọn **Get User Access Token**, cấp `pages_show_list`, `pages_messaging`,
   `pages_manage_metadata`, chọn đúng Page. Cấp thêm quyền Meta yêu cầu cho chức
   năng đang dùng, chẳng hạn `pages_read_engagement`.
3. Mở **Kết nối Page Token dài hạn** trong Settings, nhập User Token vào ô password,
   bấm kết nối. Không dùng Page Token ở bước này.
4. Server đổi User Token bằng `oauth/access_token`, lấy Page Token từ `me/accounts`,
   kiểm tra loại, App, Page, quyền, hạn dùng rồi mới lưu mã hóa. User Token không
   được lưu hoặc trả lại. Nếu lỗi, credential hiện tại giữ nguyên.
5. Bấm **Kiểm tra Page Access Token**. Xem token hợp lệ, App/Page khớp, hai quyền,
   thời hạn, subscription và Callback. `expires_at=0` nghĩa không có mốc hết hạn
   cố định; token vẫn có thể bị thu hồi khi quyền hoặc tài khoản thay đổi.

Theo [Meta](https://developers.facebook.com/documentation/facebook-login/guides/access-tokens/get-long-lived),
quy trình bắt đầu từ User Token còn hiệu lực; đổi ở server vì có App Secret, rồi
lấy Page Token từ User Token dài hạn. Không thể kéo dài token đã hết hạn.

Nếu `200 / 5258005 — API access blocked`, kiểm tra Alerts/Required actions và tài
khoản Developer; không kết luận token hết hạn hoặc xoay Verify Token. Nếu `190 / 463`,
kiểm tra hạn token và cấp lại quyền. Đừng đổi request ID để gửi lại tin Pending:
cần đối soát trước vì provider có thể đã nhận tin.

Helper đã qua kiểm thử mock và bảo mật. Kết nối dài hạn thật chỉ được xác nhận
sau khi quản trị nhập User Token mới và Meta trả kết quả hợp lệ; xem báo cáo hiện tại.
