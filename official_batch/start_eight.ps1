$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv\Scripts\pythonw.exe'
$watcherPath = Join-Path $PSScriptRoot 'start_isolated.py'
$stopPath = Join-Path $projectRoot 'output\官方八策略持续测试\STOP'
if (Test-Path -LiteralPath $stopPath) { Remove-Item -LiteralPath $stopPath }
Start-Process -FilePath $pythonPath -ArgumentList @('-B','-X','utf8',('"'+$watcherPath+'"')) -WorkingDirectory $projectRoot -WindowStyle Hidden
Write-Output 'Official practice is starting on a separate background desktop. See the HTML dashboard and isolated.log for status.'
