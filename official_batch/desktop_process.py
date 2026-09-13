"""CreateProcessW with an explicit desktop (Python STARTUPINFO omits lpDesktop)."""
import ctypes
from ctypes import wintypes as w
import subprocess


class StartupInfo(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('lpReserved', w.LPWSTR), ('lpDesktop', w.LPWSTR),
                ('lpTitle', w.LPWSTR), ('dwX', w.DWORD), ('dwY', w.DWORD),
                ('dwXSize', w.DWORD), ('dwYSize', w.DWORD), ('dwXCountChars', w.DWORD),
                ('dwYCountChars', w.DWORD), ('dwFillAttribute', w.DWORD), ('dwFlags', w.DWORD),
                ('wShowWindow', w.WORD), ('cbReserved2', w.WORD), ('lpReserved2', ctypes.POINTER(w.BYTE)),
                ('hStdInput', w.HANDLE), ('hStdOutput', w.HANDLE), ('hStdError', w.HANDLE)]


class ProcessInfo(ctypes.Structure):
    _fields_ = [('hProcess', w.HANDLE), ('hThread', w.HANDLE),
                ('dwProcessId', w.DWORD), ('dwThreadId', w.DWORD)]


class DesktopProcess:
    def __init__(self, args, cwd, desktop):
        self.native = ctypes.WinDLL('kernel32', use_last_error=True)
        self.native.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, w.LPVOID, w.LPVOID,
                                               w.BOOL, w.DWORD, w.LPVOID, w.LPCWSTR,
                                               ctypes.POINTER(StartupInfo), ctypes.POINTER(ProcessInfo)]
        self.native.CreateProcessW.restype = w.BOOL
        self.native.CloseHandle.argtypes = [w.HANDLE]
        self.native.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
        self.native.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
        self.native.TerminateProcess.argtypes = [w.HANDLE, w.UINT]
        startup = StartupInfo(cb=ctypes.sizeof(StartupInfo), lpDesktop='winsta0\\'+desktop,
                              dwFlags=1, wShowWindow=4)
        info = ProcessInfo()
        command = ctypes.create_unicode_buffer(subprocess.list2cmdline([str(a) for a in args]))
        if not self.native.CreateProcessW(str(args[0]), command, None, None, False, 0x08000000,
                                          None, str(cwd), ctypes.byref(startup), ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        self.handle, self.pid, self.thread_id = info.hProcess, info.dwProcessId, info.dwThreadId
        self.native.CloseHandle(info.hThread)

    def poll(self):
        code = w.DWORD()
        if not self.native.GetExitCodeProcess(self.handle, ctypes.byref(code)):
            raise ctypes.WinError(ctypes.get_last_error())
        return None if code.value == 259 else code.value

    def wait(self, timeout=None):
        result = self.native.WaitForSingleObject(self.handle, 0xFFFFFFFF if timeout is None else int(timeout*1000))
        if result == 258:
            raise subprocess.TimeoutExpired(str(self.pid), timeout)
        if result != 0:
            raise ctypes.WinError(ctypes.get_last_error())
        return self.poll()

    def terminate(self):
        if not self.native.TerminateProcess(self.handle, 1):
            raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        self.native.CloseHandle(self.handle)
