param([ValidateSet('inspect','start','return','confirm')][string]$Action = 'inspect',
      [ValidateSet(3,4)][int]$Problem = 3, [string]$Screenshot)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
if (-not ('BatchNative' -as [type])) { Add-Type @'
using System;
using System.Runtime.InteropServices;
public class BatchNative {
 [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
}
'@
}
if (-not ('BatchWindowState' -as [type])) { Add-Type @'
using System;
using System.Runtime.InteropServices;
public class BatchWindowState {
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
}
'@
}
[BatchNative]::SetProcessDPIAware() | Out-Null
 . (Join-Path $PSScriptRoot 'window.ps1')
$processes = @(Get-Process -Name 'jammers-simulator' -ErrorAction SilentlyContinue)
if ($processes.Count -ne 1) { throw '请先打开并登录一个官方模拟器窗口。' }
$handle = [OfficialQuietWindowV2]::Find($processes[0].Id)
if ($handle -eq [IntPtr]::Zero) { throw '找不到官方模拟器主窗口。' }
[OfficialQuietWindowV2]::Quiet($handle)
$window = [System.Windows.Automation.AutomationElement]::FromHandle($handle)
function Get-BatchElements($root) {
    # Fetch visible control properties in one UI Automation cache request.
    # Reading Current repeatedly otherwise crosses processes for every field.
    $cache = New-Object System.Windows.Automation.CacheRequest
    foreach ($property in @(
        [System.Windows.Automation.AutomationElement]::NameProperty,
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.AutomationElement]::AutomationIdProperty,
        [System.Windows.Automation.AutomationElement]::IsEnabledProperty,
        [System.Windows.Automation.AutomationElement]::IsPasswordProperty)) { $cache.Add($property) }
    # Log-table DataItem rows grow throughout a session. Only these control
    # types contribute to menu guards, completion evidence or connection state.
    [System.Windows.Automation.Condition[]]$conditions = @(
        foreach ($kind in @([System.Windows.Automation.ControlType]::Text,
                             [System.Windows.Automation.ControlType]::Button,
                             [System.Windows.Automation.ControlType]::Window,
                             [System.Windows.Automation.ControlType]::StatusBar)) {
            New-Object System.Windows.Automation.PropertyCondition(
                [System.Windows.Automation.AutomationElement]::ControlTypeProperty, $kind)
        }
    )
    $condition = New-Object System.Windows.Automation.OrCondition(,$conditions)
    $activation = $cache.Activate()
    try { $root.FindAll([System.Windows.Automation.TreeScope]::Descendants,$condition) }
    finally { $activation.Dispose() }
}
$elements = @(Get-BatchElements $window)
$rows = @()
foreach ($element in $elements) {
    $current = $element.Cached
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
            $dialogs = @($elements | Where-Object { $_.Cached.ControlType.ProgrammaticName -eq 'ControlType.Window' -and $_.Cached.Name -eq "问题${Problem}演练测试完成" })
            if ($dialogs.Count -ne 1) { throw '未找到演练完成提示框。' }
            $elements = @(Get-BatchElements $dialogs[0])
            $targetName = '确认'
        }
    }
    $matches = @($elements | Where-Object { $_.Cached.ControlType.ProgrammaticName -eq 'ControlType.Button' -and $_.Cached.Name -eq $targetName -and $_.Cached.IsEnabled })
    if ($matches.Count -ne 1) { throw '无法唯一定位可用演练按钮。' }
    if (-not $matches[0].Current.IsEnabled) { throw '演练按钮已变为不可用。' }
    $matches[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
    Write-Output '{"ok":true}'
    return
}
if ($Screenshot) {
    Add-Type -AssemblyName System.Drawing
    if (-not ('BatchBackgroundCapture' -as [type])) { Add-Type @'
using System;
using System.Runtime.InteropServices;
public class BatchBackgroundCapture {
 [StructLayout(LayoutKind.Sequential)] public struct Rect { public int Left, Top, Right, Bottom; }
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out Rect r);
 [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
}
'@
    }
    $rect = New-Object BatchBackgroundCapture+Rect
    if (-not [BatchBackgroundCapture]::GetWindowRect($handle,[ref]$rect)) { throw '无法读取后台窗口尺寸。' }
    $bitmap = New-Object System.Drawing.Bitmap(($rect.Right-$rect.Left),($rect.Bottom-$rect.Top))
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    try {
        $dc = $graphics.GetHdc()
        try { $captured = [BatchBackgroundCapture]::PrintWindow($handle,$dc,2) }
        finally { $graphics.ReleaseHdc($dc) }
        if (-not $captured) { throw '后台窗口截图失败；不会切换前台补拍。' }
        $bitmap.Save($Screenshot)
    } finally { $graphics.Dispose(); $bitmap.Dispose() }
}
[pscustomobject]@{Rows=$rows; ProcessId=$processes[0].Id; Executable=$processes[0].Path} | ConvertTo-Json -Depth 4 -Compress
