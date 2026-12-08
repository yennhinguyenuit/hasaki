param(
 [Parameter(Mandatory=$true)][string]$Container,
 [Parameter(Mandatory=$true)][string]$BenchPath,
 [Parameter(Mandatory=$true)][string]$Site,
 [Parameter(Mandatory=$true)][string]$RepoPathInContainer,
 [switch]$BuildCRM
)
$ErrorActionPreference='Stop'
if($Site -notmatch '^[a-zA-Z0-9_.-]+$' -or $Container -notmatch '^[a-zA-Z0-9_.-]+$'){throw 'Invalid site/container'}
if(-not $BenchPath.StartsWith('/') -or -not $RepoPathInContainer.StartsWith('/')){throw 'Use actual absolute Linux paths already available in the selected container.'}
# No docker mount changes, core replacement, app recreation or database restore.
$arguments=@('exec','-i','-w',$BenchPath,$Container,'python',($RepoPathInContainer+'/scripts/bench_setup.py'),'--repo',$RepoPathInContainer,'--bench',$BenchPath,'--site',$Site)
if($BuildCRM){$arguments+='--build-crm'}
& docker @arguments
if($LASTEXITCODE -ne 0){throw 'Setup stopped. Preserve backup and review the private setup log. No automatic reset/restore.'}
Write-Output 'Source/migrate/build complete. Restart only this Bench using its existing service manager, then verify /api/method/ping and /crm.'
