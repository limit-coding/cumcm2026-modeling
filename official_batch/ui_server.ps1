# One private stdin/stdout channel owned by the continuous runner.
$ErrorActionPreference = 'Stop'
[Console]::InputEncoding = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$uiScript = Join-Path $PSScriptRoot 'ui.ps1'
while ($null -ne ($requestLine = [Console]::ReadLine())) {
    try {
        $request = $requestLine | ConvertFrom-Json
        $uiArgs = @{Action=[string]$request.action; Problem=[int]$request.problem}
        if ($request.screenshot) { $uiArgs.Screenshot = [string]$request.screenshot }
        $state = (& $uiScript @uiArgs) | ConvertFrom-Json
        $response = @{state=$state}
    } catch {
        $response = @{error=$_.Exception.Message}
    }
    [Console]::WriteLine(($response | ConvertTo-Json -Depth 8 -Compress))
}
