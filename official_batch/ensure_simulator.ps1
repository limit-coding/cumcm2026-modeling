param([Parameter(Mandatory=$true)][string]$Executable)
$ErrorActionPreference = 'Stop'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class OfficialShow {
 public delegate bool Callback(IntPtr h, IntPtr p);
 [DllImport("user32.dll")] public static extern bool EnumWindows(Callback c, IntPtr p);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
 public static void Show(uint pid) { EnumWindows((h,p)=>{uint id; GetWindowThreadProcessId(h,out id); if(id==pid) ShowWindow(h,9); return true;},IntPtr.Zero); }
}
'@
$simulators = @(Get-Process -Name 'jammers-simulator' -ErrorAction SilentlyContinue)
if ($simulators.Count -gt 1) { throw 'Multiple simulator processes' }
if ($simulators.Count -eq 0) {
    $sim = Start-Process -FilePath $Executable -WorkingDirectory (Split-Path -Parent $Executable) -WindowStyle Hidden -PassThru
    Start-Sleep -Seconds 3
} else { $sim = $simulators[0] }
[OfficialShow]::Show($sim.Id)
Write-Output 'Simulator ready'
