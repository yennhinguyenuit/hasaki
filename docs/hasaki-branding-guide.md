# Hasaki branding cho Frappe CRM 1.92.0

Bộ này chỉ gồm giao diện dùng chung: logo, sidebar, header trang, button, thanh lọc, bảng List/Group, Kanban và ô nhập liệu. Nó không cài `hasaki_loyalty`, CRM04 hay menu Hội viên, Quà tích điểm, Lượt đổi quà, Đơn hàng, Sản phẩm. Máy chỉ cài branding giữ nguyên điều hướng CRM gốc.

## Thành phần và thay đổi trong CRM

- `branding/hasaki-crm-theme.css`: CSS giới hạn theo component CRM 1.92.0; popup và modal portal ngoài `#app` cũng được xử lý.
- `branding/assets/hasaki-logo.png`: logo PNG 200 × 200 px, được chép tới `sites/<site>/public/files/hasaki-logo.png`; URL trong `FCRM Settings.brand_logo` là `/files/hasaki-logo.png`.
- `patches/crm/hasaki-branding.patch`: chỉ thêm `import './styles/hasaki-theme.css'` vào `apps/crm/frontend/src/main.js`. Đây là thay đổi frontend CRM có thể đảo ngược; patch không sửa router, sidebar hoặc navigation.
- `branding/apply-branding.ps1` và `branding/revert-branding.ps1`: áp dụng và khôi phục theme. Lần apply đầu lưu `brand_name` và `brand_logo` cũ vào `sites/<site>/private/hasaki_brand_backup.json`; các lần sau không ghi đè backup.

Script kiểm tra site và khả năng áp dụng patch **trước khi chép file vào CRM**. Nó chuẩn hóa CRLF của patch khi truyền từ PowerShell sang Linux. Nếu source CRM không tương thích, script dừng và báo lỗi. Chạy lại không tạo import trùng. Revert chỉ gỡ import/CSS của branding và, khi có `-ResetBrandSettings`, khôi phục brand settings từ backup; không gỡ CRM04. Logo đã chép có thể còn trong `public/files` nhưng không còn được dùng sau khi khôi phục cấu hình.

## Chuẩn bị mã nguồn mà không mất thay đổi riêng

Cần repo nhóm, Docker đang chạy, container có bench, site và Frappe CRM 1.92.0 tương thích. Chạy các lệnh sau trong **Windows PowerShell 5.1** tại repo nhóm.

Nếu nhánh `main` và working tree sạch:

```powershell
git switch main
git pull --ff-only origin main
```

Nếu đang làm dở trên nhánh khác hoặc có file chưa commit, lấy bản `main` vào worktree riêng; không cần reset, stash hay chuyển nhánh công việc:

```powershell
git fetch origin
git worktree add --detach ..\hasaki-branding-main origin/main
Set-Location ..\hasaki-branding-main
```

## Áp dụng

Tại thư mục chứa `branding/` và `patches/`:

```powershell
powershell -ExecutionPolicy Bypass -File .\branding\apply-branding.ps1
```

Đổi tên container, bench, site hoặc brand nếu máy khác mặc định:

```powershell
powershell -ExecutionPolicy Bypass -File .\branding\apply-branding.ps1 -ContainerName crm-frappe-1 -BenchPath /home/frappe/frappe-bench -SiteName crm.localhost -BrandName Hasaki
```

Script tự build và clear-cache, đồng thời báo lỗi nếu Docker, Python/bench hoặc build thất bại. Khi cần chạy lại riêng hai bước cuối:

```powershell
docker exec -w /home/frappe/frappe-bench/apps/crm/frontend crm-frappe-1 yarn build
docker exec -w /home/frappe/frappe-bench crm-frappe-1 bench --site crm.localhost clear-cache
```

Sau khi áp dụng, tải lại `/crm` bằng Ctrl+Shift+R. Nếu vẫn thấy CSS cũ, đóng tab CRM, mở lại hoặc xóa cache của riêng site rồi tải lại. Không cần sao chép database hay cài CRM04.

## Cập nhật và khôi phục

Khi theme trên `main` có bản mới, cập nhật worktree `main` sạch bằng `git pull --ff-only origin main` rồi chạy lại `apply-branding.ps1`. Với worktree tách từ `origin/main`, tạo worktree mới từ `origin/main` đã fetch hoặc cập nhật worktree đó bằng `git fetch origin` và `git switch --detach origin/main` khi không có sửa đổi trong worktree ấy. Việc chạy lại giữ nguyên backup cấu hình gốc.

Khôi phục giao diện và brand settings đã lưu:

```powershell
powershell -ExecutionPolicy Bypass -File .\branding\revert-branding.ps1 -ResetBrandSettings
```

Nếu chỉ muốn gỡ CSS và import, bỏ `-ResetBrandSettings`. Nếu backup thiếu, lệnh có `-ResetBrandSettings` dừng trước khi thay đổi file. Có thể truyền `-ContainerName`, `-BenchPath`, `-SiteName` giống lệnh apply.

## Giới hạn kiểm tra

Patch đã được kiểm tra áp dụng/đảo trên `main.js` sạch. Một bản CRM sạch trong thư mục tạm, chỉ có thêm import và CSS branding, đã build thành công; router/navigation gốc không chứa CRM04. Theme trên máy gốc cũng đã build và kiểm tra computed style bằng Chrome headless trên markup tương ứng component. Người dùng đã xác nhận giao diện đang chạy đạt yêu cầu. Việc chạy script trên máy thành viên và thao tác đăng nhập tại đó cần được kiểm tra sau khi áp dụng; build thành công riêng lẻ không chứng minh các tương tác UI.
