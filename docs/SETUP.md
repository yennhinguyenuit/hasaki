# Setup và cập nhật Bench

Đường chuẩn: README, Docker Compose v2, Linux amd64. Image/core được pin digest/commit;
Python constraints là danh sách tên/version, không chứa đường dẫn venv của máy nguồn.
Yarn lock của core theo đúng release; App Social có `yarn.lock` riêng.

## Windows, đổi cổng hoặc tên site

```powershell
.\scripts\Initialize-HasakiConfig.ps1 -Project hasaki-member -Site hasaki-member.localhost -HttpPort 18010 -SocketPort 19010
.\scripts\Setup-Hasaki.ps1 -Action Up
```

Không dùng tên project/site/cổng của stack đang chạy. File config đã có sẽ không bị ghi đè.
Sau khi setup, không đổi password/tên site trong config rồi mong volume cũ tự migrate.
Đăng nhập từ host `.localhost` tương ứng; nếu máy không resolve wildcard localhost,
thêm chính tên site bạn chọn tới 127.0.0.1 trong hosts của **máy bạn**.

## Linux Docker

Clone repository như README. Dùng PowerShell 7 `pwsh ./scripts/Initialize-HasakiConfig.ps1`
và `pwsh ./scripts/Setup-Hasaki.ps1 -Action Up`, hoặc tạo `.env.local` từ `.env.example`,
tạo hai mật khẩu ngẫu nhiên bằng password manager rồi chạy:

```sh
docker compose --env-file .env.local -f compose.handoff.yaml config --quiet
docker compose --env-file .env.local -f compose.handoff.yaml up -d --build
docker compose --env-file .env.local -f compose.handoff.yaml ps
```

Không dùng `docker compose config` không có `--quiet`: có thể in mật khẩu.
Linux path đã hỗ trợ bởi Compose/installer; quy trình host Linux riêng chưa nghiệm thu E2E.

## Bench hiện có (không tự tạo site hoặc thay core)

Xác định container, Bench, site và đường dẫn repository **thực tế đã có trong container**.
Các biến dưới đây được nhập từ môi trường của thành viên, không phải đường dẫn giả định:

```powershell
$container=Read-Host 'Container Bench hiện có'
$bench=Read-Host 'Đường dẫn Bench trong container'
$site=Read-Host 'Site hiện có'
$repoInContainer=Read-Host 'Đường dẫn checkout Hasaki đã có trong container'
.\scripts\Install-HasakiApps.ps1 -Container $container -BenchPath $bench -Site $site -RepoPathInContainer $repoInContainer
```

Phải có `bench`, `uv`, `python3.12`, Node/Yarn và core Frappe/CRM đúng commit trong versions.json.
Script kiểm tra source core sạch, backup database/files, sync App với guard chống ghi đè local,
cài editable Python/locked frontend dependencies, install thiếu App, migrate/build/branding/cache/health.
Source App có symlink hoạt động vẫn dùng target đó; không thay symlink. File khác bản source
và chưa được installer quản lý sẽ bị từ chối; review hợp nhất trước, không reset.
Mặc định không rebuild CRM core vì giữ asset đang hoạt động; `-BuildCRM` chỉ build source
CRM đã kiểm tra, không sửa nó. Sau thành công restart bằng service manager hiện có của Bench.

Updater không tạo hoặc thay pipeline, Custom Field hay master của Trâm. Chỉ independent
demo site do `--new` sở hữu mới chạy synthetic bootstrap. Site nhóm muốn seed cần đầy đủ
master/Custom Field đúng contract; chạy preflight tại DATASET_HANDOFF trước bật demo flag.

Mẫu lệnh Bench trong tài liệu còn lại chạy trong đúng Bench và thay tên site bằng site của bạn.
Compose stack mới dùng `/home/frappe/hasaki-bench`, repo readonly `/opt/hasaki`, không phụ thuộc C:\Users.
