param([string]$Path = '', [string]$Project = 'hasaki-handoff', [string]$Site = 'hasaki-handoff.localhost', [int]$HttpPort = 18000, [int]$SocketPort = 19000)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
if (-not $Path) { $Path = Join-Path $repo '.env.local' }
if (Test-Path -LiteralPath $Path) { throw 'Config already exists; it was not overwritten.' }
if ($Project -notmatch '^hasaki-[a-z0-9-]+$' -or $Site -eq 'crm.localhost' -or $Site -notmatch '^[a-z0-9.-]+\.localhost$') { throw 'Choose an isolated hasaki-* project and a new *.localhost site.' }
if ($HttpPort -eq 8000 -or $SocketPort -eq 9000 -or $HttpPort -lt 1024 -or $HttpPort -gt 65535 -or $SocketPort -lt 1024 -or $SocketPort -gt 65535) { throw 'Choose unused high ports, separate from crm.localhost.' }
function New-PrivatePassword {
    $bytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([BitConverter]::ToString($bytes)).Replace('-', '').ToLowerInvariant()
}
$text = Get-Content -LiteralPath (Join-Path $repo '.env.example') -Raw
$values = @{COMPOSE_PROJECT_NAME=$Project;HASAKI_SITE=$Site;HASAKI_HTTP_PORT=$HttpPort;HASAKI_SOCKET_PORT=$SocketPort;HASAKI_DB_ROOT_PASSWORD=(New-PrivatePassword);HASAKI_ADMIN_PASSWORD=(New-PrivatePassword);HASAKI_DEMO_PASSWORD=(New-PrivatePassword)}
foreach ($key in $values.Keys) { $text = [regex]::Replace($text, '(?m)^'+$key+'=.*$', $key+'='+$values[$key]) }
[IO.File]::WriteAllText([IO.Path]::GetFullPath($Path), $text, (New-Object Text.UTF8Encoding($false)))
Write-Output 'Private config generated. Open this local file to obtain your Administrator password; do not share it.'
