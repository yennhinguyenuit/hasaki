param(
    [switch]$Expose,
    [switch]$Diagnostics,
    [switch]$RestartTunnel,
    [int]$GatewayPort = 8787,
    [int]$FrappePort = 8000,
    [string]$Site = 'crm.localhost',
    [string]$StateDirectory = '',
    [string]$PythonExe = (Get-Command python -ErrorAction Stop).Source
)
$ErrorActionPreference = 'Stop'
$appRoot = Split-Path -Parent $PSScriptRoot
if ($Site -notmatch '^[a-zA-Z0-9_.-]+$' -or $GatewayPort -lt 1024 -or $GatewayPort -gt 65535 -or $FrappePort -lt 1 -or $FrappePort -gt 65535) { throw 'Invalid site/port' }
if (-not $StateDirectory) {
    $StateDirectory=Join-Path $env:LOCALAPPDATA 'HasakiSocialInbox'
    if ($Site -ne 'crm.localhost' -or $GatewayPort -ne 8787 -or $FrappePort -ne 8000) { $StateDirectory=Join-Path $StateDirectory ($Site+'-'+$GatewayPort) }
}
$stateDir=[IO.Path]::GetFullPath($StateDirectory)
New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
$statePath = Join-Path $stateDir 'messenger-tunnel-state.json'
@{enabled=[bool]$Diagnostics} | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stateDir 'gateway-diagnostics.json') -Encoding ASCII
$state = @{}
if (Test-Path -LiteralPath $statePath) {
    $saved = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    foreach ($prop in $saved.PSObject.Properties) { $state[$prop.Name] = $prop.Value }
}
function Test-OwnedProcess($processId, $startedAt) {
    if (-not $processId -or -not $startedAt) { return $false }
    $process = Get-Process -Id $processId -ErrorAction SilentlyContinue
    return $process -and $process.StartTime.ToUniversalTime().ToString('o') -eq $startedAt
}
if ($state.site -and ($state.site -ne $Site -or $state.frappe_port -ne $FrappePort -or $state.gateway_port -ne $GatewayPort)) { throw 'State belongs to another gateway. Use its original settings or a separate StateDirectory.' }
$state.site=$Site;$state.frappe_port=$FrappePort
if (-not (Test-OwnedProcess $state.gateway_pid $state.gateway_started_at)) {
    $probe = New-Object System.Net.Sockets.TcpClient
    try {
        $task = $probe.ConnectAsync('127.0.0.1', $GatewayPort)
        if ($task.Wait(500) -and $probe.Connected) { throw 'Gateway port is already occupied; inspect the process before continuing.' }
    } catch [System.AggregateException] {
        # Connection refused means the loopback port is available.
    } finally { $probe.Dispose() }
    $gatewayPath = Join-Path $PSScriptRoot 'messenger_gateway.py'
    $gateway = Start-Process -FilePath $PythonExe -ArgumentList @('-u', ('"'+$gatewayPath+'"'), '--port', "$GatewayPort", '--upstream-port', "$FrappePort", '--site', $Site, '--audit-log', ('"'+(Join-Path $stateDir 'gateway-audit.jsonl')+'"')) -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $stateDir 'gateway.out.log') -RedirectStandardError (Join-Path $stateDir 'gateway.err.log')
    $state.gateway_pid=$gateway.Id
    $state.gateway_started_at=$gateway.StartTime.ToUniversalTime().ToString('o')
    $state.gateway_port=$GatewayPort
    $state | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding UTF8
}
if (-not $Expose) {
    Write-Output "Gateway prepared on 127.0.0.1:$GatewayPort; PUBLIC TUNNEL NOT STARTED."
    return
}
# Run -Expose ONLY after the user explicitly approves Internet publication.
if (Test-OwnedProcess $state.tunnel_pid $state.tunnel_started_at) {
    if (-not $RestartTunnel) {
        Write-Output 'The owned process is running. This does not prove public DNS/HTTPS health. Run the callback test; use -RestartTunnel only after a confirmed failure.'
        return
    }
    $owned = Get-Process -Id $state.tunnel_pid -ErrorAction Stop
    if ($owned.ProcessName -ne 'cloudflared') { throw 'Owned process identity mismatch.' }
    Stop-Process -Id $owned.Id -ErrorAction Stop
}
$cloudflared = (Get-Command cloudflared -ErrorAction Stop).Source
$isolatedConfig = Join-Path $stateDir 'messenger-quick-tunnel.yml'
'no-autoupdate: true' | Set-Content -LiteralPath $isolatedConfig -Encoding ASCII
$tunnelLog = Join-Path $stateDir 'messenger-tunnel.log'
$arguments = @('tunnel', '--config', ('"'+$isolatedConfig+'"'), '--no-autoupdate', '--url', "http://127.0.0.1:$GatewayPort", '--http-host-header', $Site, '--no-chunked-encoding', '--protocol', 'http2', '--loglevel', 'info', '--logfile', ('"'+$tunnelLog+'"'))
$tunnel = Start-Process -FilePath $cloudflared -ArgumentList $arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $stateDir 'tunnel.out.log') -RedirectStandardError (Join-Path $stateDir 'tunnel.err.log')
$state.tunnel_pid=$tunnel.Id
$state.tunnel_started_at=$tunnel.StartTime.ToUniversalTime().ToString('o')
$state | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding UTF8
Write-Output 'Tunnel process started. Inspect the generated HTTPS hostname and externally verify the allowlist before sharing the callback.'
