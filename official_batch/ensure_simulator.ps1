param([Parameter(Mandatory=$true)][string]$Executable)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'window.ps1')
$simulators = @(Get-Process -Name 'jammers-simulator' -ErrorAction SilentlyContinue)
if ($simulators.Count -gt 1) { throw 'Multiple simulator processes' }
if ($simulators.Count -eq 0) {
    $sim = Start-Process -FilePath $Executable -WorkingDirectory (Split-Path -Parent $Executable) -WindowStyle Hidden -PassThru
    Start-Sleep -Seconds 3
} else { $sim = $simulators[0] }
$handle = [OfficialQuietWindowV2]::Find($sim.Id)
if ($handle -eq [IntPtr]::Zero) { throw 'Simulator main window unavailable' }
[OfficialQuietWindowV2]::Quiet($handle)
Write-Output 'Simulator ready'
