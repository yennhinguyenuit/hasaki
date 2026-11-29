> Historical evidence: provider identifiers/callback hostnames redacted for source handoff. Use root docs for current setup.

> Cập nhật mới nhất: [CRM02 và kiểm thử Messenger thật](CRM02_COMPLETION_REPORT.md).
> Chủ App quyết định giữ **Development**, chưa App Review/Publish; không dùng bước
> Publish làm blocker. Tài liệu public bên dưới chỉ để chuẩn bị tương lai.

# Nhận Messenger từ khách ngoài nhóm

Nhu cầu: mọi khách nhắn Facebook Page đều được chuyển vào Social Inbox. Khách
không cần tài khoản Frappe. Chỉ nhân viên được cấp quyền mới đăng nhập CRM để đọc
và trả lời. Không cần công khai giao diện CRM để thực hiện nhu cầu này.

Backend nhận PSID từ webhook có chữ ký hợp lệ của Page đã cấu hình, không có
allowlist chỉ cho quản trị viên. Quyền nhân viên CRM độc lập với role của khách
trong Meta App. Không bỏ xác minh chữ ký hoặc mở Guest quyền đọc Message Log.

Đã xác nhận bằng API v27.0: token PAGE đúng App/Page; pages_messaging,
pages_manage_metadata, pages_show_list và các scope liên quan đã cấp; App/Page
cùng đăng ký 12 field. Các bằng chứng này chưa xác nhận chế độ Published/Live,
Advanced Access hay kết quả App Review cho người không có role trên App.

## Phần cần thao tác trong tài khoản Meta

1. Mở [Hasaki CRM Integration](https://developers.facebook.com/apps/APP_ID_REDACTED/).
2. Kiểm tra **Publish / Check requirements & publish** hoặc **App mode** tùy loại
   App Dashboard. Hoàn thành các mục Meta đang yêu cầu rồi chuyển Published/Live.
3. Kiểm tra use case Messenger và **App Review → Permissions and Features**:
   mức truy cập pages_messaging, pages_manage_metadata và pages_show_list.
   Nếu Dashboard yêu cầu Advanced Access/App Review hoặc Business Verification,
   hoàn thành đúng quy trình Meta. Scope có trong token không chứng minh quyền
   đã được duyệt để phục vụ người ngoài nhóm. Yêu cầu cụ thể phụ thuộc loại App,
   use case và tài sản doanh nghiệp; không suy ra chỉ từ token của quản trị viên.
4. Nếu Meta yêu cầu URL chính sách quyền riêng tư hoặc hướng dẫn xóa dữ liệu,
   dùng trang HTTPS do chủ App quản lý, mô tả đúng việc xử lý dữ liệu thực tế.
   Chưa có URL được chủ App cung cấp/xác nhận trong đợt triển khai này. Không tự
   mở thêm đường dẫn public trên CRM hoặc xuất bản thông tin pháp lý thay chủ App.
5. Ghi lại trạng thái Published/Live, mức truy cập và yêu cầu còn thiếu, không chụp
   token/secret. Codex hiện không có phiên đăng nhập Meta Dashboard của chủ App;
   việc Publish/App Review chưa được thực hiện hoặc xác minh trong phiên này.

## Kiểm chứng bằng người ngoài nhóm

- Dùng một tài khoản Facebook không có App role và không quản trị Page, nhắn mã
  thử riêng đến Page. Không thêm tài khoản này vào App role để làm kết quả Passed.
- Theo dõi gateway chỉ có HTTP metadata; đối chiếu HSK Messenger Event, HSK Message
  Log và Social Inbox Live. Không ghi raw payload hoặc thông tin nhận dạng vào báo cáo.
- Nhân viên trả lời một tin thử trong cửa sổ 24 giờ. Kiểm tra echo không tạo trùng,
  Delivered, Read; thử ảnh và biểu cảm bằng dữ liệu thử đã đồng ý.
- Nếu Meta không chuyển webhook, đối chiếu Published/Live, mức truy cập,
  Page subscription, Page task và hạn token. Không sửa backend thành webhook
  không chữ ký hoặc tự tạo message để giả lập kết quả kiểm thử thật.

Hiện kiểm thử khách không có role: **Not Tested**. Callback hiện tại là Quick
Tunnel tạm thời; máy/tunnel phải đang chạy. Chưa cấu hình tên miền cố định hay
dịch vụ tự khởi động. Chỉ đổi provider/tunnel sau khi chủ App xác nhận.

Nguồn chính thức:

- [Meta Access Levels](https://developers.facebook.com/documentation/development/graph-api/overview/access-levels)
- [Managing development cycles](https://developers.facebook.com/docs/apps/managing-development-cycle)
- [Messenger Get Started](https://developers.facebook.com/documentation/business-messaging/messenger-platform/get-started)
- [Page subscribed_apps v27.0](https://developers.facebook.com/docs/graph-api/reference/page/subscribed_apps/)
