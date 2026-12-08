# CRM02 — Hướng dẫn thực hành và nghiệm thu cuối

Cập nhật 05/12/2026. Hướng dẫn này thay phần chăm sóc sau mua trong tài liệu COD cũ: **CSKH nhận chăm sóc; Sale giữ hội thoại**. Không có Thu ngân. Chỉ hỗ trợ DEMO và LIVE DIRECT.

## Trạng thái bắt đầu

Site chính: http://crm.localhost:8000. Dữ liệu Messenger CRM02 cũ đã được backup và dọn theo đồ thị liên kết; còn 0 hội thoại, 0 Message Log. Dataset 1.200/3.663/1.200 và các hồ sơ ngoài phạm vi được giữ nguyên. Không có sáu READY cũ để chọn nữa. Chưa gửi tin thật ở lượt nghiệm thu này theo lựa chọn của chủ site.

Chọn cách tập trước khi thao tác:

- **DEMO độc lập:** dùng installer tạo stack riêng, mở Messenger ở chế độ Demo; tin giả lập không gọi Meta. Đây là môi trường đã dùng để nghiệm thu nghiệp vụ bằng trình duyệt.
- **LIVE DIRECT trên site chính:** bạn chủ động gửi bằng Facebook cá nhân có role được Meta cho phép đến Page **Này Dễ Thương Nè**. Các thao tác gửi từ Sale sẽ đến Messenger thật. Chỉ dùng hội thoại thử của chính bạn; không chuyển tiền hoặc giao hàng thật. Bật dấu giao dịch thực hành khi tạo Order để giữ metadata TEST. Không gửi email thật trong buổi tập: để Email trống.

Không đổi token, secret hoặc reset dữ liệu chỉ để mở lại cửa sổ nhắn tin. Nếu quá cửa sổ Meta cho phép, khách phải chủ động nhắn lại. Callback Quick Tunnel có thể đổi hoặc ngừng hoạt động; xác minh lại trạng thái trước buổi demo. Chỉ endpoint webhook được public.

## Tài khoản và đường dẫn

| Bộ phận | Username trên site chính | Phạm vi | Màn hình |
|---|---|---|---|
| Sale | sale | Tiếp nhận, chat, tư vấn, báo giá, checkout, xem chứng từ và thanh toán thuộc phạm vi được giao | http://crm.localhost:8000/crm/messenger |
| Marketing | mkt | Tracking tổng hợp, không đọc chat hoặc hồ sơ khách trái quyền | http://crm.localhost:8000/crm/social-tracking |
| Kho/Vận chuyển | kho | Xử lý/giao đơn được bàn giao, ghi nhận COD; không đọc chat hoặc tải chứng từ tài chính | http://crm.localhost:8000/crm/orders |
| CSKH | cskh | Công việc chăm sóc sau mua được giao và kết quả chăm sóc | http://crm.localhost:8000/crm/workspace |
| Quản lý | quanly | Giám sát và báo cáo theo quyền hiện tại | http://crm.localhost:8000/crm/social-tracking |
| Quản trị kiểm thử | Administrator | Công cụ webhook thanh toán mô phỏng, không phải một bộ phận kinh doanh | http://crm.localhost:8000/hasaki-payment-simulator |

Mật khẩu dùng bộ được cấp riêng; không lưu mật khẩu vào report/Git. Installer site mới cấp thông tin đăng nhập trong file private của site. Không giả định mật khẩu site mới giống site chính. Dùng các cửa sổ trình duyệt riêng cho từng vai trò; một cửa sổ ẩn danh chung vẫn dùng chung cookie giữa các tab.

## Dữ liệu nhập thống nhất

Giá đã đối chiếu catalog site chính ngày 05/12/2026:

| SKU | Sản phẩm | Đơn giá | Dùng cho |
|---|---|---:|---|
| HSK-183033 | Kem Chống Nắng La Roche-Posay Phổ Rộng, Nâng Tông Kiềm Dầu 50ml | 339.000đ | COD |
| HSK-131652 | Kem Dưỡng La Roche-Posay Cấp Ẩm, Làm Dịu Da Đa Công Dụng 15ml | 173.000đ | Banking |

Nếu catalog đổi giá, hệ thống yêu cầu xem trước/lập lại báo giá; không sửa DB cho khớp tài liệu. Dữ liệu địa chỉ bên dưới là giả lập, không dùng giao hàng. Tên Facebook, họ tên người mua và người nhận là ba thông tin khác nhau; sửa tên không thay Facebook User ID.

Trong bảng: **NV** là nhân viên bấm; **KH** là người dùng Facebook tự nhắn; **HT** là automation. URL `/crm/orders/<mã vừa tạo>` phải thay bằng mã thật được UI trả về, không gõ mã từ ảnh QA.

## Kịch bản 1 — COD từ tiếp nhận đến chăm sóc sau mua

| Bước/BPMN | Tài khoản | Đường dẫn thực tế | Thao tác theo thứ tự | Dữ liệu nhập | Hội thoại mẫu KH ↔ Sale | HT tự động thực hiện | DocType, trạng thái, giá trị mong đợi | Thời điểm chụp | Tên hình báo cáo | Lời thuyết trình |
|---|---|---|---|---|---|---|---|---|---|---|
| 1. Nhận yêu cầu | KH và sale | http://crm.localhost:8000/crm/messenger | KH mở Messenger cá nhân → Page; Sale mở Messenger → Live → chọn hội thoại mới | KH: Mình muốn tư vấn kem chống nắng | KH: Mình muốn tư vấn kem chống nắng. Sale chưa cần bấm tạo Lead. | Xác thực webhook, chống trùng MID, tìm/tạo hội thoại theo Page + PSID, tìm/tạo Lead và phân công Sale; xác nhận tiếp nhận theo cơ chế hiện có | Một HSK Social Conversation, một inbound HSK Message Log, Lead theo tên Facebook; chưa cần Contact/Deal/Order | Khi tin mới và Lead hiện bên phải | Hình 1. Tiếp nhận và phân công tự động | Khách chưa có hồ sơ vẫn được tiếp nhận; nhân viên không tạo Lead thủ công. |
| 2. Khai thác nhu cầu | sale | http://crm.localhost:8000/crm/messenger | Chọn hội thoại → nhập khung nhắn tin → nút gửi; nếu cần mở menu → Hồ sơ & tiến trình → Hồ sơ da khách hàng | Sale: Da bạn thiên dầu hay khô? Bạn có nhạy cảm với sản phẩm nào không? | KH: Da mình dầu, muốn chống nắng nâng tông nhẹ. Sale: Mình tư vấn sản phẩm phù hợp nhé. | Lưu hai chiều Message Log; delivery/read chỉ cập nhật khi Meta cung cấp | Lịch sử có đúng hướng tin, không nhân đôi | Sau khi khách trả lời | Hình 2. Khai thác nhu cầu | Nội dung chat là thao tác của nhân viên và khách, không phải AI tự trả lời. |
| 3. Đồng ý lưu hồ sơ da | sale | http://crm.localhost:8000/crm/messenger | Hồ sơ & tiến trình → Hồ sơ da khách hàng → chỉ tích Khách đồng ý lưu hồ sơ da khi KH đồng ý → Lưu hồ sơ da; nếu từ chối chọn Tiếp tục không lưu hồ sơ | Loại da: Da dầu (Oily); Tình trạng da: Da dầu theo mô tả khách; Nhu cầu tư vấn: Chống nắng nâng tông; Ngân sách tư vấn (VND): 700000; Lưu ý của khách: Ưu tiên dịu nhẹ; Dị ứng do khách cung cấp: Khách chưa cung cấp | Sale: Bạn đồng ý lưu nhu cầu chăm sóc da để lần sau tư vấn tiếp không? KH: Mình đồng ý. | Lưu hồ sơ có sự đồng ý, liên kết đúng khách; không tự suy đoán bệnh lý | HSK Skin Profile theo quyền/consent; không tạo hồ sơ nếu từ chối | Trước và sau lưu | Hình 3. Đồng ý lưu thông tin tư vấn | Nhân viên xác nhận sự đồng ý trước khi lưu. |
| 4. Tư vấn sản phẩm và ảnh | sale | http://crm.localhost:8000/crm/messenger | Thêm sản phẩm → ô Tìm tên, SKU, thương hiệu, loại da... → nhập SKU → Tìm → Gửi sản phẩm; mở lại catalog → Thêm vào đơn → Đóng | HSK-183033; số lượng 1 | Sale: Mình gửi kem chống nắng La Roche-Posay 50ml, giá 339.000đ. KH: Cho mình xem báo giá. | Tra CRM Product, gửi thông tin/ảnh theo khả năng provider, lưu log và tham chiếu sản phẩm | Giỏ 1 sản phẩm, chưa tạo Order/Contact/Deal chỉ vì chọn sản phẩm | Sau tin sản phẩm có ảnh | Hình 4. Tư vấn từ danh mục CRM | Giá và hình ảnh lấy từ danh mục hiện có. |
| 5. Báo giá lần đầu | sale | http://crm.localhost:8000/crm/messenger | Báo giá → nhập thông số → Lập báo giá từ 1 sản phẩm → Lưu phiên bản báo giá → Xem ảnh báo giá → tích Đã kiểm tra đúng khách hàng và nội dung báo giá → Gửi ảnh báo giá Messenger | Giảm giá (%) 0; Phí giao hàng 20000; Hiệu lực (ngày) 7; Ghi chú báo giá để trống | Sale: Một sản phẩm và phí giao hàng là 359.000đ. KH: Nếu lấy hai sản phẩm có giảm không? | Lưu phiên bản bất biến và PNG riêng tư; gửi một lần cho mỗi phiên bản | V1: 339.000 + 20.000 = 359.000đ; không bắt buộc Deal/Contact | Mở PNG V1 và tin gửi ảnh | Hình 5. Báo giá ảnh phiên bản 1 | Báo giá được lưu trước khi chuyển đổi cơ hội; không gửi PDF báo giá. |
| 6. Thương lượng và V2 | sale | http://crm.localhost:8000/crm/messenger | Đóng báo giá → đổi số lượng giỏ thành 2 → Báo giá → giảm giá 5 → phí 20000 → Lập báo giá từ 1 sản phẩm → Lưu phiên bản báo giá → kiểm tra/gửi PNG | Qty 2, giảm 5%, phí 20000, 7 ngày | Sale: Hai sản phẩm giảm 5%, gồm phí giao là 664.100đ. KH: Mình đồng ý. | Tạo V2, giữ nguyên V1; khóa giá/chiết khấu/ảnh theo phiên bản | Gross 678.000; giảm 33.900; hàng 644.100; tổng 664.100đ | Danh sách có cả V1 và V2; PNG V2 | Hình 6. Thương lượng và lịch sử phiên bản | Mỗi thay đổi tạo phiên bản mới, không sửa chứng từ đã gửi. |
| 7. Thu thập giao nhận | KH và sale | http://crm.localhost:8000/crm/messenger | KH gửi các tin tách biệt; Sale ở V2 → tích xác nhận đúng khách → Xác nhận chốt đơn → Nhận diện thông tin giao nhận → xem từng gợi ý → Áp dụng các mục đã chọn | KH gửi: Người nhận: Nguyễn An; SĐT 0900000099; Địa chỉ: 12 Đường Kiểm Thử, Phường Mẫu, Quận Mẫu, Thành phố Mẫu; Mình thanh toán COD. Ghi chú: gọi trước khi giao | Sale: Bạn gửi người nhận, điện thoại và địa chỉ giúp mình. KH gửi các tin trên. | Rules cục bộ tổng hợp tin inbound, nêu thông tin thiếu/sai/xung đột; không gửi dữ liệu sang AI ngoài và không tự chốt | Gợi ý hiển thị trước khi lưu; trường đã có không tự ghi đè; email để trống | Trước bấm áp dụng, thấy gợi ý và dữ liệu cũ | Hình 7. Nhận diện giao nhận có kiểm duyệt | Hệ thống chỉ gợi ý, Sale chịu trách nhiệm xác nhận. |
| 8. Xác nhận khách và đơn | sale | http://crm.localhost:8000/crm/messenger | Kiểm tra Họ tên khách hàng, Số điện thoại, người nhận, địa chỉ/Phường/Quận/Tỉnh; Phương thức thanh toán COD; chọn đơn thực hành; Kiểm tra thông tin và sản phẩm → tích Khách đồng ý mua... → Xác nhận tạo đơn COD | Người mua Nguyễn An; số 0900000099; người nhận nếu khác: Nguyễn Bình, 0900000088; địa chỉ như trên; Email trống; phí 20000 | Sale: Mình xác nhận hai sản phẩm, nhận COD 664.100đ tại địa chỉ bạn vừa xác nhận. KH: Đúng rồi. | Atomic checkout đồng bộ Contact, Lead, Deal, Address, Order/Item/Payment; giữ liên kết Page + PSID; bàn giao Kho; tạo ảnh/PDF xác nhận đơn qua outbox | 1 Order, 1 Item qty 2, Payment Pending; Order Pending; Deal theo pipeline, chưa Won; liên kết không trùng khi bấm lại | Thành công tạo đơn, mã thật, các liên kết | Hình 8. Tạo đơn và bàn giao COD | Sale xác nhận cuối, hệ thống mới tạo hồ sơ mua hàng và bàn giao Kho. |
| 9. Xem chứng từ tạo đơn | sale | http://crm.localhost:8000/crm/orders/<mã vừa tạo> | Mở đơn từ hội thoại → Chứng từ đơn hàng → Xem chứng từ/Tải xuống; xem lịch sử gửi trong Messenger | Không nhập thêm dữ liệu | Sale: Mình đã gửi phiếu xác nhận đơn hàng, bạn kiểm tra nhé. | PNG/PDF lưu private, gắn Order, kiểm quyền tải; tự gửi theo cấu hình | Hai định dạng xác nhận đơn, tổng 664.100đ; không gọi là hóa đơn VAT | Mở ảnh và PDF, lịch sử gửi | Hình 9. Chứng từ xác nhận đơn hàng | Chứng từ dùng chung nguồn số liệu và được xem lại có phân quyền. |
| 10. Chuẩn bị và giao hàng | kho | http://crm.localhost:8000/crm/orders/<mã vừa tạo> | Xác nhận đơn → dialog Cập nhật đơn hàng → Xác nhận; sau chuẩn bị hàng: Cập nhật trạng thái → Xác nhận | Không sửa giá/khách; chỉ xác nhận nghiệp vụ | Nhân viên kho thuyết trình việc tiếp nhận và giao hàng, không giả là đã giao thật | Chuyển Pending → Processing → Shipping và lưu lịch sử | Payment vẫn Pending; Deal chưa Won; Kho không có chat hoặc chức năng xác nhận thu ngân riêng | Danh sách Kho, sau Processing và Shipping | Hình 10. Kho tiếp nhận và vận chuyển | Với COD, chưa có thanh toán vẫn được chuyển Kho. |
| 11. Giao và thu đủ COD | kho | http://crm.localhost:8000/crm/orders/<mã vừa tạo> | Ghi nhận kết quả giao hàng → Kết quả giao nhận → Kết quả Giao thành công → Đã thu đủ số tiền COD → nhập bàn giao → tích Đã xác nhận kết quả giao nhận → Lưu kết quả giao nhận | Số tiền đủ 664100; Ghi nhận bàn giao: Đã giao và thu đủ trong kịch bản thực hành | KH: Mình đã nhận đủ sản phẩm. Kho xác nhận trong CRM; không phát sinh thu tiền thật | Trong cùng giao dịch: Delivery thành công + đủ COD → Payment Paid → Order Completed → Deal Won; tạo chứng từ Paid/Completed; một Task chăm sóc | Đủ COD mới hoàn tất; không cần Sale/Thu ngân xác nhận thêm | Sau lưu: trạng thái Order/Payment, lịch sử và nhiệm vụ | Hình 11. Hoàn tất COD nguyên tử | Điều kiện giao thành công và thu đủ được kiểm tra cùng nhau. |
| 12. Chăm sóc sau mua | cskh | http://crm.localhost:8000/crm/workspace | Trang chủ → Chăm sóc sau mua → đúng mã đơn → Ghi kết quả chăm sóc → Kết quả chăm sóc → Lưu kết quả chăm sóc | Khách hài lòng; đã hướng dẫn dùng sản phẩm, không phát sinh khiếu nại | CSKH: Bạn dùng sản phẩm có phù hợp không? KH: Mình dùng ổn, cảm ơn. Chỉ ghi kết quả cuộc trao đổi thực tế; lúc tập dùng dữ liệu giả lập đã công bố. | Lưu kết quả trên Task được giao, chuyển Done; retry cùng nội dung không tạo thêm Task | Một Task aftercare, Done; Sale vẫn giữ hội thoại | Dialog trước lưu và danh sách sau lưu | Hình 12. Chăm sóc sau mua theo bộ phận | CSKH xử lý công việc được giao, không được mở toàn bộ chat. |
| 13. Đối chiếu chuyển đổi | mkt, quanly | http://crm.localhost:8000/crm/social-tracking | Chọn khoảng thời gian chứa giao dịch → đúng Live/Demo/TEST; làm mới; Quản lý mở đơn để xem chứng từ | Thời gian ngày thực hành; scope theo metadata, không dựa tên | Không gửi thêm tin | Tính từ dữ liệu thực; Marketing chỉ thấy phạm vi tổng hợp; TEST không cộng vào doanh thu kinh doanh thường | Không đếm trùng MID/hội thoại/Payment; Quản lý thấy sáu mục ảnh/PDF Created/Paid/Completed đã tạo | KPI, bộ lọc, lịch sử sáu chứng từ | Hình 13. Đối chiếu chuyển đổi CRM02 | Báo cáo phản ánh đúng phạm vi dữ liệu được Meta cung cấp và chế độ đã chọn. |

## Kịch bản 2 — Banking và webhook mô phỏng

Hoàn thành chăm sóc của kịch bản COD trước khi bắt đầu lượt tư vấn mới. Khách nhắn nhu cầu mua mới sau Deal Won; hệ thống giữ hội thoại/Contact và lưu liên kết lượt trước, tạo Lead mới phù hợp. Báo giá cũ chỉ xem lại, không dùng chốt cho lượt mới. Nếu cần hoàn toàn trắng để quay video, dùng quy trình reset có kiểm soát bên dưới; không xóa tay từng hồ sơ.

| Bước/BPMN | Tài khoản | Đường dẫn thực tế | Thao tác theo thứ tự | Dữ liệu nhập | Hội thoại mẫu KH ↔ Sale | HT tự động thực hiện | DocType, trạng thái, giá trị mong đợi | Thời điểm chụp | Tên hình báo cáo | Lời thuyết trình |
|---|---|---|---|---|---|---|---|---|---|---|
| B1. Mở lượt mới | KH, sale | http://crm.localhost:8000/crm/messenger | KH nhắn nhu cầu mới → Sale mở đúng hội thoại; kiểm tra Lead mới trước chọn sản phẩm | Mình muốn mua thêm kem dưỡng 15ml và thanh toán chuyển khoản | Sale: Mình tư vấn kem dưỡng 15ml giá 173.000đ. | Ghi inbound mới, giữ identity và lịch sử hành trình trước | Lead lượt mới; không nhân đôi Contact/Messenger identity | Khi thấy lịch sử cũ và Lead mới | Hình 14. Tư vấn mua lần tiếp theo | PSID giữ nguyên khi thay đổi hành trình bán hàng. |
| B2. Báo giá Banking | sale | http://crm.localhost:8000/crm/messenger | Thêm sản phẩm → tìm HSK-131652 → Thêm vào đơn → Báo giá → Lập → Lưu phiên bản → Xem/gửi PNG | Qty1, giảm 0, phí 20000, hiệu lực 7 ngày | KH: Mình đồng ý, chuyển khoản nhé. Sale: Tổng 193.000đ, mình xác nhận thông tin nhận hàng. | Báo giá mới theo Lead hiện tại; giữ phiên bản cũ | 173.000 + 20.000 = 193.000đ | Báo giá mới, tổng tiền | Hình 15. Báo giá Banking | Không tái sử dụng báo giá thuộc lượt tư vấn đã kết thúc. |
| B3. Tạo đơn chờ tiền | sale | http://crm.localhost:8000/crm/messenger | Xác nhận chốt đơn → rà lại dữ liệu được điền sẵn, sửa nếu KH thay đổi → Banking — chờ thanh toán đủ → đánh dấu TEST → Kiểm tra → tích đồng ý → Xác nhận tạo đơn Banking | Thông tin giả lập như COD, Email trống; tổng 193000 | Sale: Đây là QR TEST, không chuyển tiền; buổi thực hành dùng sự kiện mô phỏng. | Tạo Order/Payment Pending; ảnh/PDF đơn và QR TEST theo cơ chế hiện có; chưa bàn giao Kho | Chưa Paid, chưa Completed/Won, Kho chưa nhận để giao | QR TEST và trạng thái chờ | Hình 16. Banking chờ xác nhận đủ tiền | Hệ thống không dựa ảnh chụp chuyển khoản hoặc lời Sale để coi là Paid. |
| B4. Thanh toán thiếu | Administrator | http://crm.localhost:8000/hasaki-payment-simulator | Đơn Banking TEST → chọn mã vừa tạo → Kịch bản Thanh toán thiếu — một nửa số còn thiếu → Tạo sự kiện TEST | Chọn đúng Order tổng 193000 | Không gửi thông báo khách đã trả đủ | Đi qua nghiệp vụ payment webhook mô phỏng có kiểm quyền; ghi khoản đã nhận 96500 | Order chưa đủ tiền; chưa bàn giao Kho; không phát hành chứng từ đủ tiền | Kết quả simulator, Order và Payment | Hình 17. Thanh toán thiếu chưa bàn giao | Đây là mô phỏng có ghi nhận nguồn TEST, không tuyên bố kết nối ngân hàng thật. |
| B5. Thanh toán đủ | Administrator | http://crm.localhost:8000/hasaki-payment-simulator | Làm mới → cùng Order → Thanh toán đủ số còn thiếu → Tạo sự kiện TEST | Phần còn thiếu 96500 | Sale: Hệ thống đã ghi nhận đủ thanh toán trong kịch bản thực hành. | Tổng xác nhận đủ 193000 → Payment Paid → bàn giao Kho → ảnh/PDF thanh toán | Order chưa Completed trước khi giao; Deal chưa Won; chứng từ phản ánh thời gian/số tiền thực của Payment | Hai khoản và tổng đủ, bàn giao Kho | Hình 18. Thanh toán đủ kích hoạt bàn giao | Sự kiện nghiệp vụ xác nhận đủ tiền mới cho Kho xử lý. |
| B6. Retry webhook | Administrator, quanly | http://crm.localhost:8000/hasaki-payment-simulator; http://crm.localhost:8000/crm/orders/<mã vừa tạo> | Chọn Gửi lại sự kiện trước → Tạo sự kiện TEST; kiểm tra lịch sử trước/sau | Giữ nguyên sự kiện vừa xử lý | Không phát sinh lời nhắn mới ngoài cơ chế idempotency | Chống trùng event; không cộng tiền, không tạo Task/chứng từ mới | Tổng vẫn 193000, không thêm Payment trùng | Kết quả duplicate và cùng tổng tiền | Hình 19. Webhook thanh toán chống trùng | Retry hợp lệ không làm sai doanh thu. |
| B7. Giao hàng và sau mua | kho, cskh | http://crm.localhost:8000/crm/orders/<mã vừa tạo>; http://crm.localhost:8000/crm/workspace | Kho Xác nhận đơn → Cập nhật trạng thái → Ghi nhận kết quả giao hàng → Giao thành công → xác nhận/lưu; CSKH ghi kết quả như bước12 | Bàn giao: Đã giao hàng trong kịch bản Banking TEST; kết quả chăm sóc rõ ràng | KH: Mình đã nhận hàng. CSKH hỏi thăm sau mua. | Vì Paid đã đủ, giao thành công mới Completed/Won; đúng một Task aftercare | Bộ 6chứng từ, Payment 193000 Paid, Order Completed, Deal Won, Task Done | Các trạng thái cuối và báo cáo đúng scope | Hình 20. Hoàn tất Banking và chăm sóc | Hai nhánh dùng chung điều kiện kết thúc nhưng khác thời điểm bàn giao Kho. |

## Các nhánh ngoại lệ

| Bước/BPMN | Tài khoản | Đường dẫn thực tế | Thao tác theo thứ tự | Dữ liệu nhập | Hội thoại mẫu KH ↔ Sale | HT tự động thực hiện | DocType, trạng thái, giá trị mong đợi | Thời điểm chụp | Tên hình báo cáo | Lời thuyết trình |
|---|---|---|---|---|---|---|---|---|---|---|
| E1. COD giao thất bại | kho | http://crm.localhost:8000/crm/orders/<đơn COD Shipping> | Ghi nhận kết quả giao hàng → Giao không thành công → ghi lý do → xác nhận/lưu | Không liên hệ được trong kịch bản thực hành; không ghi thu đủ | KH chưa nhận được; Sale hẹn lại theo liên hệ thực tế | Lưu Delivery thất bại; không đủ điều kiện hoàn tất | Không Paid/Completed/Won, không aftercare thành công | Trước/sau lưu và lịch sử giao | Hình 21. Giao thất bại | Giao thất bại không biến thành thành công chỉ vì bấm lưu. |
| E2. COD giao được nhưng thu thiếu | kho | http://crm.localhost:8000/crm/orders/<đơn COD Shipping> | Ghi nhận kết quả giao hàng → Giao thành công → bỏ Đã thu đủ số tiền COD → nhập số đã thu → xác nhận/lưu | Ví dụ663100 cho tổng 664100 | KH còn thiếu1.000đ trong tình huống giả lập | Lưu kết quả, chưa settle toàn bộ Payment | Shipping/Pending, chưa Won; sau đó chỉ khi ghi nhận đủ thực tế mới dùng thao tác COD đủ | Thiếu1.000đ và trạng thái chưa hoàn tất | Hình 22. Giao nhận chưa đủ COD | Điều kiện thanh toán vẫn được kiểm tra dù giao thành công. |
| E3. Sự kiện ngân hàng sai/thất bại | Administrator | http://crm.localhost:8000/hasaki-payment-simulator | Chọn đúng TEST Order → lần lượt Sai mã đơn hàng/Giao dịch thất bại/Sai tiền tệ → Tạo sự kiện TEST | Giữ theo simulator; không sửa DB | Không thông báo khách đã thanh toán đủ | Từ chối hoặc ghi trạng thái thất bại phù hợp, không gán tiền nhầm Order | Không Paid/bàn giao/Completed từ sự kiện sai | Kết quả validation, tổng Order không đổi | Hình 23. Kiểm tra sự kiện thanh toán không hợp lệ | Các lỗi sự kiện không được bỏ qua để làm test thành công. |
| E4. Dữ liệu giao nhận thiếu/sai | sale | http://crm.localhost:8000/crm/messenger | Nhận diện thông tin giao nhận → kiểm tra cảnh báo → chưa bấm tạo đơn → bổ sung tay từ xác nhận củaKH | Số điện thoại thiếu chữ số hoặc thiếu địa chỉ; sau đó0900000099 và địa chỉ đầy đủ | Sale: Bạn kiểm tra lại số điện thoại và địa chỉ giúp mình. | Báo thiếu/sai, không suy đoán, không tựcheckout | Chưa tạo Order/Payment khi chưa đủ; giữ dữ liệu đã xác nhận | Cảnh báo và dữ liệu đã rà lại | Hình 24. Kiểm duyệt thông tin khách | Rules gợi ý có giới hạn và luôn có phương án nhập tay. |
| E5. API trái bộ phận | mkt hoặc kho | http://crm.localhost:8000/crm/workspace và đường dẫn đơn/hội thoại ngoài quyền | Đăng nhập riêng → kiểm tra sidebar; không dùng Administrator để chứng minh quyền nhân viên | Không nhập credentials vào report | Không gửi tin ngoài quyền | Backend kiểm quyền ngoài việcẩnmenu | Không đọcchat/tạoquote/tríchxuất trái quyền; Kho chỉ hồ sơ được giao | Menu và thông báo từ chối | Hình 25. Phân quyền theo bộ phận | Ẩn nút không thay thế kiểm quyền tại API. |

## Đối chiếu dữ liệu, ảnh và tập lại

| Chỉ tiêu | Trước demo trên site chính | Sau một COD thành công theo bảng | Sau Banking lượt mới |
|---|---:|---:|---:|
| Dataset frozen Order/Item/Payment | 1200/3663/1200 | Giữ nguyên | Giữ nguyên |
| Hội thoại khách thử | 0 | 1 theo Page + PSID | Vẫn 1, cùng identity |
| Lead lượt thử | 0 | 1 | Thêm 1 khi có inbound mới sau Won |
| Contact khách thử | 0 | 1 khi checkout | Tái sử dụng đúng khách |
| Deal/Order lượt thử | 0/0 | 1/1 | Thêm 1/1 |
| Item | 0 | Một dòng COD, qty 2 | Thêm một dòng Banking, qty 1 |
| Task chăm sóc | 0 | Một Task, Done sau CSKH | Một Task riêng cho Order Banking |
| Tiền | Chưa có giao dịch thử này | 664.100đ COD mô phỏng | 193.000đ Banking mô phỏng; Payment riêng theo Order |

Số tin nhắn và File phụ thuộc thao tác thực tế; không dùng một con số cố định để ép kết quả. Live inbound chưa có metadata TEST trước checkout nên có thể xuất hiện trong scope Live. Order thực hành và doanh thu phải kiểm tra trong scope TEST. Chuyển Kho không tự đổi nguồn tin nhắn. Khách chưa có Contact/Deal vẫn nằm trong thống kê hội thoại. Dashboard chỉ tính sự kiện Meta thực sự cung cấp, không đại diện toàn bộ Business Suite khi App Development hoặc Standard Access hạn chế người ngoài role.

Minh chứng được lưu **private ngoài Git**: thư mục `HasakiSocialInbox/crm02-final-commerce-20261205` trong LocalAppData của máy triển khai. `browser/` là ảnh thao tác thực tế trên **Docker QA độc lập**; `production-final/` là ảnh site chính sau reset. Không ghi nhãn ảnh QA thành nghiệm thu live trên site chính. Chụp bổ sung Hình 1–25 trong lượt bạn thực hành; không đưa tên, avatar, PSID hoặc tin nhắn thật lên GitHub/report công khai.

### Tập lại an toàn

Không có nút reset toàn quy trình được bàn giao. Để quay lại từ đầu, người quản trị thực hiện theo thứ tự:

1. Dừng gửi tin; backup DB, files và cấu hình; xuất riêng đồ thị dữ liệu của khách thử.
2. Xác minh đúng Page ID, PSID và Conversation ID. Kiểm tra từng hồ sơ có đang dùng chung với dữ liệu nền hoặc module khác không.
3. Chỉ xóa những record TEST được chứng minh bằng metadata và liên kết, bao gồm chứng từ, tasks, notifications và file bytes không còn tham chiếu. Giữ tombstone theo từng MID cũ; không tạo blocklist PSID.
4. So sánh từng hàng ngoài phạm vi xóa; xác nhận frozen dataset vẫn 1.200/3.663/1.200 và nhóm Lead email vẫn nguyên vẹn.
5. Khi kết quả bảo toàn đạt yêu cầu, cho khách chủ động nhắn lại. Không tự gửi thay khách sau reset.

Không xóa tay Lead trước Order, không xóa theo tên, không restore toàn database. Các script operator riêng của đợt triển khai chứa inventory private và không phải công cụ reset portable trong repository. Khi cần tập nhiều lần, ưu tiên site DEMO độc lập hoặc nhờ quản trị viên thực hiện quy trình trên. Retry cùng request không tạo đơn trùng; tạo Order mới bằng request mới vẫn là một giao dịch mới, không phải reset.

### Những mục chưa nghiệm thu thực tế

- Lượt Messenger thật mới, tin/ảnh hai chiều, avatar và trạng thái từ Meta: **Not Tested** theo lựa chọn của chủ site.
- SMTP thật, ngân hàng thật, thu tiền và giao hàng thật: **Not Tested**. Banking trong hướng dẫn dùng simulator được phân quyền.
- Mẫu PNG mới trên điện thoại vật lý: **Not Tested**; ảnh desktop và viewport mobile không thay thế bước này.
- Tích hợp module khiếu nại của Nghi: **Partial**.
- Cài đặt từ Docker volume trắng cho source cuối: **Not Tested**. QA được kiểm trên môi trường độc lập đã tồn tại.

Xem [báo cáo nghiệm thu](HASAKI_CRM02_FINAL_ACCEPTANCE.md) để phân biệt kết quả ORM, HTTP, trình duyệt và các giới hạn audit.
