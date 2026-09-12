param([int]$WorkerId,[string]$BatchFolder)
$ErrorActionPreference = 'Stop'
$worker = Get-CimInstance Win32_Process -Filter "ProcessId=$WorkerId" -ErrorAction SilentlyContinue
if ($worker -and $worker.CommandLine.Contains('eight_worker.py') -and $worker.CommandLine.Contains($BatchFolder)) {
    taskkill /PID $WorkerId /T /F | Out-Null
}
