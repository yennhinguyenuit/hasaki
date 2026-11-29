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
$AssetsDir = Join-Path $RepoRoot "branding\assets"

if (-not (Test-Path $ThemeCss)) {
    throw "Missing theme CSS: $ThemeCss"
}
if (-not (Test-Path $PatchFile)) {
    throw "Missing CRM patch: $PatchFile"
}

Write-Host "[1/5] Copying Hasaki theme CSS into CRM frontend..."
docker exec -w $BenchPath $ContainerName mkdir -p apps/crm/frontend/src/styles
if ($LASTEXITCODE -ne 0) { throw "Failed to create styles directory in container." }

docker cp $ThemeCss "${ContainerName}:${BenchPath}/apps/crm/frontend/src/styles/hasaki-theme.css"
if ($LASTEXITCODE -ne 0) { throw "Failed to copy hasaki-theme.css into container." }

docker exec -u root $ContainerName chown frappe:frappe "${BenchPath}/apps/crm/frontend/src/styles/hasaki-theme.css"
if ($LASTEXITCODE -ne 0) { throw "Failed to set ownership on hasaki-theme.css." }

Write-Host "[2/5] Checking main.js import patch..."
$hasImport = docker exec -w "$BenchPath/apps/crm" $ContainerName grep -c "hasaki-theme.css" frontend/src/main.js
if ($LASTEXITCODE -ne 0 -or $hasImport -eq "0") {
    Get-Content -Raw $PatchFile | docker exec -i -w "$BenchPath/apps/crm" $ContainerName git apply --whitespace=nowarn -
    if ($LASTEXITCODE -ne 0) { throw "Failed to apply $PatchFile cleanly." }
    Write-Host "Applied patches/crm/hasaki-branding.patch to frontend/src/main.js."
} else {
    Write-Host "frontend/src/main.js already imports ./styles/hasaki-theme.css."
}

Write-Host "[3/5] Checking Hasaki logo asset..."
$LogoCandidates = @("hasaki-logo.svg", "hasaki-logo.png", "hasaki-logo.jpg", "hasaki-logo.webp")
$SelectedLogo = $null
foreach ($name in $LogoCandidates) {
    $candidate = Join-Path $AssetsDir $name
    if (Test-Path $candidate) {
        $SelectedLogo = $candidate
        break
    }
}

$LogoUrl = ""
if ($SelectedLogo) {
    $LogoFileName = Split-Path -Leaf $SelectedLogo
    docker cp $SelectedLogo "${ContainerName}:${BenchPath}/sites/${SiteName}/public/files/${LogoFileName}"
    if ($LASTEXITCODE -ne 0) { throw "Failed to copy logo into site public/files." }
    docker exec -u root $ContainerName chown frappe:frappe "${BenchPath}/sites/${SiteName}/public/files/${LogoFileName}"
    if ($LASTEXITCODE -ne 0) { throw "Failed to set ownership on logo file." }
    $LogoUrl = "/files/${LogoFileName}"
    Write-Host "Uploaded logo to $LogoUrl."
} else {
    Write-Host "No logo file found in $AssetsDir (expected hasaki-logo.svg or hasaki-logo.png). Keeping existing brand_logo."
}

Write-Host "[4/5] Updating FCRM Settings (brand_name and brand_logo only)..."
$PyScript = @"
import frappe
doc = frappe.get_single('FCRM Settings')
doc.brand_name = '$BrandName'
if '$LogoUrl':
    doc.brand_logo = '$LogoUrl'
doc.save(ignore_permissions=True)
frappe.db.commit()
print('UPDATED_BRAND', doc.brand_name, doc.brand_logo)

"@
$PyScript | docker exec -i -w $BenchPath $ContainerName bench --site $SiteName console
if ($LASTEXITCODE -ne 0) { throw "Failed to update FCRM Settings." }

Write-Host "[5/5] Building CRM frontend and clearing site cache..."
docker exec -w "$BenchPath/apps/crm/frontend" $ContainerName yarn build
if ($LASTEXITCODE -ne 0) { throw "CRM frontend yarn build failed." }

docker exec -w $BenchPath $ContainerName bench --site $SiteName clear-cache
if ($LASTEXITCODE -ne 0) { throw "bench clear-cache failed." }

Write-Host "Hasaki branding applied successfully."
