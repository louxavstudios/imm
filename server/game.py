"""Observe the configured game and request a normal close of its visible windows."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os


class Process(c.Structure):
    _fields_ = [('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),
                ('heap',c.c_size_t),('module',w.DWORD),('threads',w.DWORD),
                ('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),
                ('name',w.WCHAR*260)]


def processes(content, any_path=False):
    kernel=c.WinDLL('kernel32',use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype=w.HANDLE
    kernel.OpenProcess.restype=w.HANDLE
    handle=kernel.CreateToolhelp32Snapshot(2,0)
    if handle == c.c_void_p(-1).value:
        raise c.WinError(c.get_last_error())
    targets={content.parent/'Binaries/Win64/Icarus-Win64-Shipping.exe',content.parent.parent/'Icarus.exe'}
    matches={}
    try:
        entry=Process()
        entry.size=c.sizeof(entry)
        more=kernel.Process32FirstW(w.HANDLE(handle),c.byref(entry))
        while more:
            if entry.name.lower() in ('icarus.exe','icarus-win64-shipping.exe'):
                if any_path:
                    return {entry.pid:entry.name.lower()}
                process=kernel.OpenProcess(0x1000,False,entry.pid)
                if process:
                    try:
                        size=w.DWORD(32768)
                        path=c.create_unicode_buffer(size.value)
                        if kernel.QueryFullProcessImageNameW(w.HANDLE(process),0,path,c.byref(size)) and Path(path.value) in targets:
                            matches[entry.pid]=entry.name.lower()
                    finally:
                        kernel.CloseHandle(w.HANDLE(process))
            more=kernel.Process32NextW(w.HANDLE(handle),c.byref(entry))
    finally:
        kernel.CloseHandle(w.HANDLE(handle))
    return matches


def any_running():
    return bool(processes(Path('.'),any_path=True))


def state(content):
    names=processes(content).values()
    if 'icarus-win64-shipping.exe' in names:
        return 'running'
    return 'starting' if names else 'idle'


def stop(content,ask):
    if not ask('Close Icarus? Save your progress first.'):
        return state(content)
    ids=processes(content)
    if not ids:
        return 'idle'
    user=c.windll.user32
    sent=[]
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def close(hwnd,param):
        pid=w.DWORD()
        window=w.HWND(hwnd)
        user.GetWindowThreadProcessId(window,c.byref(pid))
        if ids.get(pid.value)=='icarus-win64-shipping.exe' and user.IsWindowVisible(window):
            if user.PostMessageW(window,0x0010,0,0):
                sent.append(hwnd)
        return True
    user.EnumWindows(close,0)
    if not sent:
        raise ValueError('Icarus is still starting or Windows could not close its window. Try again or exit in game.')
    return 'stopping'


def launch(content):
    current=state(content)
    if current=='idle':
        os.startfile('steam://rungameid/1149460')
        return 'starting'
    return current
