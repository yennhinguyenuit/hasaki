param(
    [string]$ContainerName = "crm-frappe-1",
    [string]$BenchPath = "/home/frappe/frappe-bench",
    [string]$SiteName = "crm.localhost",
    [switch]$ResetBrandSettings
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$PatchFile = Join-Path $RepoRoot "patches\crm\hasaki-branding.patch"
if (-not (Test-Path $PatchFile)) { throw "Missing CRM patch: $PatchFile" }
$PatchText = (Get-Content -Raw $PatchFile) -replace "`r`n", "`n"

# Validate all reversible inputs before changing the running CRM.
if ($ResetBrandSettings) {
    docker exec -w $BenchPath $ContainerName test -f "sites/$SiteName/private/hasaki_brand_backup.json"
    if ($LASTEXITCODE -ne 0) { throw "Missing Hasaki brand settings backup for site $SiteName. No files changed." }
}

$importCount = docker exec -w "$BenchPath/apps/crm" $ContainerName grep -F -x -c "import './styles/hasaki-theme.css'" frontend/src/main.js 2>&1
$grepExitCode = $LASTEXITCODE
if ($grepExitCode -gt 1) { throw "Could not inspect CRM frontend/src/main.js: $importCount" }
if ([int]($importCount | Select-Object -Last 1) -gt 1) { throw "Duplicate Hasaki theme imports in CRM frontend/src/main.js." }
$hasImport = ($grepExitCode -eq 0)
if ($hasImport) {
    $PatchText | docker exec -i -w "$BenchPath/apps/crm" $ContainerName git apply -R --check --whitespace=nowarn -
    if ($LASTEXITCODE -ne 0) { throw "Branding import cannot be reversed cleanly. No files changed." }
}

Write-Host "[1/4] Reverting main.js import patch if applied..."
if ($hasImport) {
    $PatchText | docker exec -i -w "$BenchPath/apps/crm" $ContainerName git apply -R --whitespace=nowarn -
    if ($LASTEXITCODE -ne 0) { throw "Failed to revert $PatchFile." }
}

Write-Host "[2/4] Removing hasaki-theme.css from CRM frontend..."
docker exec -w "$BenchPath/apps/crm" $ContainerName rm -f frontend/src/styles/hasaki-theme.css
if ($LASTEXITCODE -ne 0) { throw "Failed to remove hasaki-theme.css." }

if ($ResetBrandSettings) {
    Write-Host "[3/4] Restoring previous FCRM Settings brand_name and brand_logo..."
    $BackupPath = "${BenchPath}/sites/${SiteName}/private/hasaki_brand_backup.json"
    $PyScript = @"
import json, os, frappe
doc = frappe.get_single('FCRM Settings')
backup_path = '$BackupPath'
if os.path.exists(backup_path):
    with open(backup_path, 'r', encoding='utf-8') as f:
        prev = json.load(f)
    doc.brand_name = prev.get('brand_name')
    doc.brand_logo = prev.get('brand_logo')
else:
    raise FileNotFoundError('Missing Hasaki brand settings backup: ' + backup_path)
doc.save(ignore_permissions=True)
frappe.db.commit()
print('HASAKI_BRAND_REVERT_OK', doc.brand_name, doc.brand_logo)

"@
    $consoleOutput = ($PyScript | docker exec -i -w $BenchPath $ContainerName bench --site $SiteName console 2>&1) | Out-String
    Write-Host $consoleOutput
    if ($LASTEXITCODE -ne 0 -or $consoleOutput -match "Traceback" -or $consoleOutput -notmatch "HASAKI_BRAND_REVERT_OK") {
        throw "Failed to restore FCRM Settings cleanly. Check Python console output above."
    }
} else {
    Write-Host "[3/4] Keeping FCRM Settings brand fields (pass -ResetBrandSettings to restore)."
}

Write-Host "[4/4] Rebuilding CRM frontend and clearing site cache..."
docker exec -w "$BenchPath/apps/crm/frontend" $ContainerName yarn build
if ($LASTEXITCODE -ne 0) { throw "CRM frontend yarn build failed." }

docker exec -w $BenchPath $ContainerName bench --site $SiteName clear-cache
if ($LASTEXITCODE -ne 0) { throw "bench clear-cache failed." }

Write-Host "Hasaki branding reverted successfully."
