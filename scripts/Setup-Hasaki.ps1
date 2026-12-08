param([ValidateSet('Up','Update','Status','Stop')][string]$Action='Up', [string]$ConfigFile='', [int]$TimeoutSeconds=1800)
$ErrorActionPreference='Stop'
$repo=Split-Path -Parent $PSScriptRoot
if (-not $ConfigFile) { $ConfigFile=Join-Path $repo '.env.local' }
if (-not(Test-Path -LiteralPath $ConfigFile)) { throw 'Run scripts/Initialize-HasakiConfig.ps1 first.' }
$values=@{}
foreach ($line in (Get-Content -LiteralPath $ConfigFile)) { if ($line -match '^([A-Z0-9_]+)=(.*)$') { $values[$matches[1]]=$matches[2].Trim() } }
if ($values.COMPOSE_PROJECT_NAME -notmatch '^hasaki-[a-z0-9-]+$' -or $values.HASAKI_SITE -eq 'crm.localhost') { throw 'This script only manages isolated hasaki-* projects, never the crm project.' }
foreach($key in @('HASAKI_DB_ROOT_PASSWORD','HASAKI_ADMIN_PASSWORD')) { if (-not $values[$key] -or $values[$key] -like 'CHANGE_ME*') { throw "Generate a private value for $key." } }
Get-Command docker -ErrorAction Stop|Out-Null
& docker compose version --short
if($LASTEXITCODE -ne 0){throw 'Docker Compose v2 is required.'}
$base=@('compose','--project-name',$values.COMPOSE_PROJECT_NAME,'--env-file',([IO.Path]::GetFullPath($ConfigFile)),'-f',(Join-Path $repo 'compose.handoff.yaml'))
function Invoke-Compose([string[]]$Arguments) { & docker @base @Arguments; if($LASTEXITCODE -ne 0){throw 'Compose operation failed; do not reset or delete volumes. Inspect the setup log.'} }
if($Action -eq 'Stop'){Invoke-Compose @('stop');return}
if($Action -eq 'Status'){Invoke-Compose @('ps');return}
& docker @base config --quiet
if($LASTEXITCODE -ne 0){throw 'Invalid Compose configuration.'}
if($Action -eq 'Update'){
    # setup does the backup before migrate; restart only this isolated app.
    Invoke-Compose @('exec','-T','app','python','/opt/hasaki/scripts/bench_setup.py','--new','--repo','/opt/hasaki','--bench','/home/frappe/hasaki-bench','--site',$values.HASAKI_SITE)
    Invoke-Compose @('restart','app')
} else { Invoke-Compose @('up','-d','--build') }
$deadline=(Get-Date).AddSeconds($TimeoutSeconds)
$url='http://'+$values.HASAKI_SITE+':'+$values.HASAKI_HTTP_PORT+'/api/method/ping'
while((Get-Date) -lt $deadline){
    try { $response=Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 5; if($response.StatusCode -eq 200){Write-Output "Hasaki is ready: http://$($values.HASAKI_SITE):$($values.HASAKI_HTTP_PORT)/crm";return} } catch {}
    $id=& docker @base ps -a -q app
    if($id){$state=& docker inspect --format '{{.State.Status}}' $id; if($state -in @('exited','dead')){throw 'App stopped during setup. Inspect redacted setup logs with docker compose logs app; do not reset the database.'}}
    Start-Sleep -Seconds 5
}
throw 'Health timeout. Services and volumes were kept intact; inspect setup status/logs.'
