param(
    [string]$ContainerName = "crm-frappe-1",
    [string]$BenchPath = "/home/frappe/frappe-bench",
    [string]$SiteName = "crm.localhost",
    [switch]$ResetBrandSettings
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$PatchFile = Join-Path $RepoRoot "patches\crm\hasaki-branding.patch"

Write-Host "[1/4] Reverting main.js import patch if applied..."
$hasImport = docker exec -w "$BenchPath/apps/crm" $ContainerName grep -c "hasaki-theme.css" frontend/src/main.js
if ($LASTEXITCODE -eq 0 -and $hasImport -ne "0") {
    Get-Content -Raw $PatchFile | docker exec -i -w "$BenchPath/apps/crm" $ContainerName git apply -R --whitespace=nowarn -
    if ($LASTEXITCODE -ne 0) { throw "Failed to revert $PatchFile." }
}

Write-Host "[2/4] Removing hasaki-theme.css from CRM frontend..."
docker exec -w "$BenchPath/apps/crm" $ContainerName rm -f frontend/src/styles/hasaki-theme.css
if ($LASTEXITCODE -ne 0) { throw "Failed to remove hasaki-theme.css." }

if ($ResetBrandSettings) {
    Write-Host "[3/4] Clearing FCRM Settings brand_name and brand_logo..."
    $PyScript = @"
import frappe
doc = frappe.get_single('FCRM Settings')
doc.brand_name = None
doc.brand_logo = None
doc.save(ignore_permissions=True)
frappe.db.commit()
print('RESET_BRAND_OK')

"@
    $PyScript | docker exec -i -w $BenchPath $ContainerName bench --site $SiteName console
    if ($LASTEXITCODE -ne 0) { throw "Failed to reset FCRM Settings." }
} else {
    Write-Host "[3/4] Keeping FCRM Settings brand fields (pass -ResetBrandSettings to clear)."
}

Write-Host "[4/4] Rebuilding CRM frontend and clearing site cache..."
docker exec -w "$BenchPath/apps/crm/frontend" $ContainerName yarn build
if ($LASTEXITCODE -ne 0) { throw "CRM frontend yarn build failed." }

docker exec -w $BenchPath $ContainerName bench --site $SiteName clear-cache
if ($LASTEXITCODE -ne 0) { throw "bench clear-cache failed." }

Write-Host "Hasaki branding reverted successfully."
