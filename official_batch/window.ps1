# Wails has an internal hidden window. MainWindowHandle may select it when
# the real window uses WS_EX_NOACTIVATE, so resolve the largest titled window.
if (-not ('OfficialQuietWindowV2' -as [type])) { Add-Type @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public class OfficialQuietWindowV2 {
 public delegate bool Callback(IntPtr h, IntPtr p);
 [StructLayout(LayoutKind.Sequential)] public struct Rect { public int Left, Top, Right, Bottom; }
 [DllImport("user32.dll")] public static extern bool EnumWindows(Callback c, IntPtr p);
 [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint p);
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
 [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out Rect r);
 [DllImport("user32.dll")] public static extern IntPtr GetWindowLongPtr(IntPtr h, int n);
 [DllImport("user32.dll")] public static extern IntPtr SetWindowLongPtr(IntPtr h, int n, IntPtr v);
 [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
 [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
 [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
 [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
 public static IntPtr Find(uint pid) {
   IntPtr best=IntPtr.Zero; long area=0;
   EnumWindows((h,p)=>{
     uint id; GetWindowThreadProcessId(h,out id); if(id!=pid) return true;
     var name=new StringBuilder(512); GetWindowText(h,name,512);
     if(name.ToString().Contains("wails_hidden")) { if(IsWindowVisible(h)) ShowWindow(h,0); return true; }
     if(name.Length==0) return true;
     Rect r; if(!GetWindowRect(h,out r)) return true;
     long size=(long)(r.Right-r.Left)*(r.Bottom-r.Top);
     if(size>area) {area=size; best=h;} return true;
   },IntPtr.Zero);
   return best;
 }
 public static void Quiet(IntPtr h) {
   long style=GetWindowLongPtr(h,-20).ToInt64();
   if((style & 0x08000000)==0) SetWindowLongPtr(h,-20,new IntPtr(style | 0x08000000));
   if(IsIconic(h) || !IsWindowVisible(h)) {
     ShowWindow(h,4);
     SetWindowPos(h,new IntPtr(1),0,0,0,0,0x0013);
   }
 }
}
'@
}
