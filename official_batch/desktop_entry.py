"""Verify our own Win32 desktop before allowing the practice watchdog to run."""
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import runpy

root = Path(__file__).resolve().parents[1]
out = root/'output/官方八策略持续测试'
verified = False
try:
    native = ctypes.WinDLL('user32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    native.GetThreadDesktop.argtypes = [w.DWORD]
    native.GetThreadDesktop.restype = w.HANDLE
    native.GetUserObjectInformationW.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
    name, needed = ctypes.create_unicode_buffer(256), w.DWORD()
    handle = native.GetThreadDesktop(kernel.GetCurrentThreadId())
    if not native.GetUserObjectInformationW(handle, 2, name, ctypes.sizeof(name), ctypes.byref(needed)):
        raise ctypes.WinError(ctypes.get_last_error())
    if name.value != 'CUMCMOfficialPractice':
        raise RuntimeError('Refusing practice on unexpected desktop: '+name.value)
    verified = True
    (out/'desktop_verified.json').write_text(json.dumps(dict(pid=os.getpid(), actual_desktop=name.value)), encoding='utf-8')
    runpy.run_path(str(Path(__file__).with_name('watch_eight.py')), run_name='__main__')
except Exception:
    import traceback
    with (out/'isolated.log').open('a', encoding='utf-8') as log:
        traceback.print_exc(file=log)
    raise
finally:
    if verified:
        # Also close a replacement simulator started by recovery, on this desktop only.
        callback_type = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        native.EnumWindows.argtypes = [callback_type, w.LPARAM]
        native.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, ctypes.c_int]
        native.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        @callback_type
        def close_simulator(handle, _):
            title = ctypes.create_unicode_buffer(512)
            native.GetWindowTextW(handle, title, len(title))
            if title.value == '无线电干扰源环境模拟器':
                native.PostMessageW(handle, 0x0010, 0, 0)
            return True
        native.EnumWindows(close_simulator, 0)
