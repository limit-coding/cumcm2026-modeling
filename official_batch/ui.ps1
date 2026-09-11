param([ValidateSet('inspect','start','return','confirm')][string]$Action = 'inspect',
      [ValidateSet(3,4)][int]$Problem = 3, [string]$Screenshot)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class BatchNative {
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
 [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
}
'@
[BatchNative]::SetProcessDPIAware() | Out-Null
$processes = @(Get-Process -Name 'jammers-simulator' -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })
if ($processes.Count -ne 1) { throw '请先打开并登录一个官方模拟器窗口。' }
$handle = $processes[0].MainWindowHandle
[BatchNative]::ShowWindow($handle,9) | Out-Null
$window = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
$elements = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
$rows = @()
foreach ($element in $elements) {
    $current = $element.Current
    if ($current.IsPassword -or $current.ControlType.ProgrammaticName -eq 'ControlType.Pane') { continue }
    $rows += [pscustomobject]@{Name=$current.Name; Type=$current.ControlType.ProgrammaticName; Id=$current.AutomationId; Enabled=$current.IsEnabled}
}
$texts = @($rows | Where-Object Type -eq 'ControlType.Text' | ForEach-Object Name)
if ($Action -ne 'inspect') {
    $targetName = $null
    if ($Action -eq 'start') {
        if ($texts -notcontains '演练测试' -or $texts -notcontains "问题${Problem}演练测试" -or $texts -contains '测试已结束' -or $texts -contains '等待机器狗进入') { throw '当前不是演练选择页。' }
        $targetName = "开始问题${Problem}演练测试"
    } else {
        if ($texts -notcontains "问题${Problem} 演练 测试" -or $texts -notcontains '测试已结束') { throw '当前不是指定问题的演练结束页。' }
        if ($Action -eq 'return') { $targetName = '返回演练测试' }
        if ($Action -eq 'confirm') {
            $dialogs = @($elements | Where-Object { $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Window' -and $_.Current.Name -eq "问题${Problem}演练测试完成" })
            if ($dialogs.Count -ne 1) { throw '未找到演练完成提示框。' }
            $elements = $dialogs[0].FindAll([System.Windows.Automation.TreeScope]::Descendants,[System.Windows.Automation.Condition]::TrueCondition)
            $targetName = '确认'
        }
    }
    $matches = @($elements | Where-Object { $_.Current.ControlType.ProgrammaticName -eq 'ControlType.Button' -and $_.Current.Name -eq $targetName -and $_.Current.IsEnabled })
    if ($matches.Count -ne 1) { throw '无法唯一定位可用演练按钮。' }
    $matches[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
    Write-Output '{"ok":true}'
    exit
}
if ($Screenshot) {
    Add-Type -AssemblyName System.Drawing
    [BatchNative]::SetForegroundWindow($handle) | Out-Null
    Start-Sleep -Milliseconds 200
    $rect = $window.Current.BoundingRectangle
    $bitmap = New-Object System.Drawing.Bitmap([int]$rect.Width,[int]$rect.Height)
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    try {
        $graphics.CopyFromScreen([int]$rect.X,[int]$rect.Y,0,0,$bitmap.Size)
        $bitmap.Save($Screenshot)
    } finally { $graphics.Dispose(); $bitmap.Dispose() }
}
[pscustomobject]@{Rows=$rows; ProcessId=$processes[0].Id; Executable=$processes[0].Path} | ConvertTo-Json -Depth 4 -Compress
