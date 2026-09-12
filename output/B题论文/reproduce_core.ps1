param(
    [ValidateSet('check', 'geometry', 'full')]
    [string]$Mode = 'check',
    [string]$PythonExe = 'python'
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path

$allScripts = @(
    'output/B题第一问/code/experiments.py',
    'output/B题第二问/code/active_reproduce.py',
    'output/B题第三问/code/verify_geometry3.py',
    'output/B题第三问/code/validate3.py',
    'output/B题第三问/code/stress3.py',
    'output/B题第四问/code/verify4.py',
    'output/B题第四问/code/validate4.py',
    'output/B题第四问/code/stress4.py'
)

foreach ($relativePath in $allScripts) {
    $absolutePath = Join-Path $repoRoot $relativePath
    if (-not (Test-Path -LiteralPath $absolutePath -PathType Leaf)) {
        throw "Missing reproduction script: $relativePath"
    }
}

if ($Mode -eq 'check') {
    Write-Output "Reproduction inputs present under $repoRoot"
    exit 0
}

if ($Mode -eq 'geometry') {
    $selectedScripts = @(
        'output/B题第一问/code/experiments.py',
        'output/B题第三问/code/verify_geometry3.py',
        'output/B题第四问/code/verify4.py'
    )
} else {
    $selectedScripts = $allScripts
}

Push-Location -LiteralPath $repoRoot
try {
    foreach ($relativePath in $selectedScripts) {
        Write-Output "Running $relativePath"
        & $PythonExe $relativePath
        if ($LASTEXITCODE -ne 0) {
            throw "Reproduction step failed with exit code $LASTEXITCODE`: $relativePath"
        }
    }
} finally {
    Pop-Location
}

Write-Output "Local $Mode reproduction completed. No formal-test endpoint was called."
