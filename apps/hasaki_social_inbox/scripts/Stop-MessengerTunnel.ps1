param([switch]$AlsoStopGateway,[string]$StateDirectory='')
$ErrorActionPreference = 'Stop'
if (-not $StateDirectory) { $StateDirectory=Join-Path $env:LOCALAPPDATA 'HasakiSocialInbox' }
$statePath=Join-Path $StateDirectory 'messenger-tunnel-state.json'
if (-not (Test-Path -LiteralPath $statePath)) { Write-Output 'No recorded tunnel.'; return }
$state=Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
foreach ($kind in @('tunnel','gateway')) {
    if ($kind -eq 'gateway' -and -not $AlsoStopGateway) { continue }
    $processId=$state.($kind+'_pid'); $startedAt=$state.($kind+'_started_at')
    if (-not $processId) { continue }
    $process=Get-Process -Id $processId -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().ToString('o') -eq $startedAt) {
        Stop-Process -Id $processId
        Write-Output "Stopped recorded $kind process."
    }
}
