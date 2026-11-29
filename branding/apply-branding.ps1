param(
    [string]$ContainerName = "crm-frappe-1",
    [string]$BenchPath = "/home/frappe/frappe-bench",
    [string]$SiteName = "crm.localhost",
    [string]$BrandName = "Hasaki"
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$ThemeCss = Join-Path $RepoRoot "branding\hasaki-crm-theme.css"
$PatchFile = Join-Path $RepoRoot "patches\crm\hasaki-branding.patch"
$LogoFile = Join-Path $RepoRoot "branding\assets\hasaki-logo.png"

if (-not (Test-Path $ThemeCss)) {
    throw "Missing theme CSS: $ThemeCss"
}
if (-not (Test-Path $PatchFile)) {
    throw "Missing CRM patch: $PatchFile"
}
if (-not (Test-Path $LogoFile)) {
    throw "Missing Hasaki logo: $LogoFile"
}
$PatchText = (Get-Content -Raw $PatchFile) -replace "`r`n", "`n"

# Check compatibility before changing the running CRM or site files.
docker exec -w $BenchPath $ContainerName test -d "sites/$SiteName"
if ($LASTEXITCODE -ne 0) { throw "CRM site not found in container: $SiteName" }

$importCount = docker exec -w "$BenchPath/apps/crm" $ContainerName grep -F -x -c "import './styles/hasaki-theme.css'" frontend/src/main.js 2>&1
$grepExitCode = $LASTEXITCODE
if ($grepExitCode -gt 1) { throw "Could not inspect CRM frontend/src/main.js: $importCount" }
if ([int]($importCount | Select-Object -Last 1) -gt 1) { throw "Duplicate Hasaki theme imports in CRM frontend/src/main.js." }
$needsPatch = ($grepExitCode -eq 1)
if ($needsPatch) {
    $PatchText | docker exec -i -w "$BenchPath/apps/crm" $ContainerName git apply --check --whitespace=nowarn -
    if ($LASTEXITCODE -ne 0) { throw "Branding patch is not compatible with this CRM source. No files changed." }
}

Write-Host "[1/5] Copying Hasaki theme CSS into CRM frontend..."
docker exec -w $BenchPath $ContainerName mkdir -p apps/crm/frontend/src/styles
if ($LASTEXITCODE -ne 0) { throw "Failed to create styles directory in container." }

docker cp $ThemeCss "${ContainerName}:${BenchPath}/apps/crm/frontend/src/styles/hasaki-theme.css"
if ($LASTEXITCODE -ne 0) { throw "Failed to copy hasaki-theme.css into container." }

docker exec -u root $ContainerName chown frappe:frappe "${BenchPath}/apps/crm/frontend/src/styles/hasaki-theme.css"
if ($LASTEXITCODE -ne 0) { throw "Failed to set ownership on hasaki-theme.css." }

Write-Host "[2/5] Checking main.js import patch..."
if ($needsPatch) {
    $PatchText | docker exec -i -w "$BenchPath/apps/crm" $ContainerName git apply --whitespace=nowarn -
    if ($LASTEXITCODE -ne 0) { throw "Failed to apply $PatchFile cleanly." }
    Write-Host "Applied patches/crm/hasaki-branding.patch to frontend/src/main.js."
} else {
    Write-Host "frontend/src/main.js already imports ./styles/hasaki-theme.css."
}

Write-Host "[3/5] Copying Hasaki logo asset..."
$LogoUrl = "/files/hasaki-logo.png"
docker cp $LogoFile "${ContainerName}:${BenchPath}/sites/${SiteName}/public/files/hasaki-logo.png"
if ($LASTEXITCODE -ne 0) { throw "Failed to copy logo into site public/files." }
docker exec -u root $ContainerName chown frappe:frappe "${BenchPath}/sites/${SiteName}/public/files/hasaki-logo.png"
if ($LASTEXITCODE -ne 0) { throw "Failed to set ownership on logo file." }

Write-Host "[4/5] Backing up previous brand settings (first run only) and updating FCRM Settings..."
$BackupPath = "${BenchPath}/sites/${SiteName}/private/hasaki_brand_backup.json"
$PyScript = @"
import json, os, frappe
doc = frappe.get_single('FCRM Settings')
backup_path = '$BackupPath'
if not os.path.exists(backup_path):
    os.makedirs(os.path.dirname(backup_path), exist_ok=True)
    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump({'brand_name': doc.brand_name, 'brand_logo': doc.brand_logo}, f, ensure_ascii=False)
doc.brand_name = '$BrandName'
doc.brand_logo = '$LogoUrl'
doc.save(ignore_permissions=True)
frappe.db.commit()
print('HASAKI_BRAND_APPLY_OK', doc.brand_name, doc.brand_logo)

"@
$consoleOutput = ($PyScript | docker exec -i -w $BenchPath $ContainerName bench --site $SiteName console 2>&1) | Out-String
Write-Host $consoleOutput
if ($LASTEXITCODE -ne 0 -or $consoleOutput -match "Traceback" -or $consoleOutput -notmatch "HASAKI_BRAND_APPLY_OK") {
    throw "Failed to update FCRM Settings cleanly. Check Python console output above."
}

Write-Host "[5/5] Building CRM frontend and clearing site cache..."
docker exec -w "$BenchPath/apps/crm/frontend" $ContainerName yarn build
if ($LASTEXITCODE -ne 0) { throw "CRM frontend yarn build failed." }

docker exec -w $BenchPath $ContainerName bench --site $SiteName clear-cache
if ($LASTEXITCODE -ne 0) { throw "bench clear-cache failed." }

Write-Host "Hasaki branding applied successfully."
