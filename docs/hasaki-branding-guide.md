# Hướng dẫn áp dụng Hasaki Branding cho Frappe CRM (v1.92.0)

Bộ branding này tách biệt hoàn toàn với `hasaki_loyalty` (CRM04) và không sửa đổi app `hasaki_integration` hay controller nghiệp vụ của Frappe/CRM. Thành viên chỉ cần có `frappe` và `crm` là áp dụng được.

## Thành phần trong repo

- `branding/hasaki-crm-theme.css`: CSS theme giới hạn phạm vi trong `#app` cho các nút của `frappe-ui`:
  - Nút primary (`solid`): nền `#326A50`, chữ trắng, hover `#28563F`, active `#1F4533`.
  - Nút secondary (`outline` và `subtle` dạng nhãn): nền trắng, viền xanh nhạt `#B6D7C7`, chữ `#326A50`.
  - Trạng thái `focus-visible` rõ ràng (`outline: 2px solid #326A50`), `disabled` nền xám nhạt dễ phân biệt, `loading` (`aria-busy="true"`) giữ nguyên màu nút và spinner.
  - Giữ nguyên màu đỏ cảnh báo/nguy hiểm cho nút xóa (`theme="red"`), không tác động tới input, bảng dữ liệu hay trạng thái hệ thống.
- `patches/crm/hasaki-branding.patch`: patch 1 dòng nạp `./styles/hasaki-theme.css` ngay sau `./index.css` trong `apps/crm/frontend/src/main.js`.
- `branding/assets/`: thư mục đặt tệp logo Hasaki (`hasaki-logo.svg` hoặc `hasaki-logo.png`).
- `branding/apply-branding.ps1`: script áp dụng branding trên Windows PowerShell 5.1 + Docker.
- `branding/revert-branding.ps1`: script khôi phục giao diện CRM mặc định.

## Vị trí đặt logo Hasaki

Hiện repo chưa có tệp logo chính thức. Khi có tệp logo, đặt vào:

- `branding/assets/hasaki-logo.svg` (ưu tiên) hoặc `branding/assets/hasaki-logo.png`

`BrandLogo.vue` của CRM 1.92.0 dùng `object-contain` (`h-8 max-w-16`), tự động giữ đúng tỷ lệ logo ở cả sidebar mở và sidebar thu gọn.

## Cách cài đặt / áp dụng trên máy thành viên (từ nhánh `main`)

Mở Windows PowerShell 5.1 tại thư mục repo:

```powershell
powershell -ExecutionPolicy Bypass -File .\branding\apply-branding.ps1
```

Nếu container hoặc site khác mặc định, truyền thêm tham số:

```powershell
powershell -ExecutionPolicy Bypass -File .\branding\apply-branding.ps1 -ContainerName crm-frappe-1 -SiteName crm.localhost
```

Script sẽ thực hiện:
1. Copy `branding/hasaki-crm-theme.css` vào `apps/crm/frontend/src/styles/hasaki-theme.css`.
2. Áp dụng `patches/crm/hasaki-branding.patch` vào `apps/crm/frontend/src/main.js`.
3. Nếu có `branding/assets/hasaki-logo.*`, copy vào `sites/<site>/public/files/` và chỉ cập nhật `brand_name` (`Hasaki`) + `brand_logo` trong `FCRM Settings` (không ghi đè cấu hình khác).
4. Chạy `yarn build` trong `apps/crm/frontend` và `bench --site <site> clear-cache`.

## Cách khôi phục giao diện trước đó

```powershell
powershell -ExecutionPolicy Bypass -File .\branding\revert-branding.ps1 -ResetBrandSettings
```
