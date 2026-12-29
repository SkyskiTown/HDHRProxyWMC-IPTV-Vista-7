"""Job ownership on Windows 7, which cannot nest Job Objects."""
import ctypes
import os
import subprocess
import sys
import threading

KILL_ON_CLOSE = 0x2000
BREAKAWAY_OK = 0x0800
SILENT_BREAKAWAY_OK = 0x1000
CREATE_BREAKAWAY_FROM_JOB = 0x01000000
PARENT_ENV = 'HDHR_WIN7_LAUNCHER_PID'


def policy(flags):
    """None means no current job; never trust an unowned, unprotected tree."""
    if flags is None:
        return 'new'
    if flags & KILL_ON_CLOSE and not flags & SILENT_BREAKAWAY_OK:
        return 'reuse'
    if flags & (BREAKAWAY_OK | SILENT_BREAKAWAY_OK):
        return 'breakaway'
    return 'reject'


def legacy_windows():
    return os.name == 'nt' and tuple(sys.getwindowsversion()[:2]) < (6, 2)


def current_job_flags():
    from ctypes import wintypes as w
    c = ctypes

    class Basic(c.Structure):
        _fields_ = [('PerProcessUserTimeLimit', c.c_longlong),
                    ('PerJobUserTimeLimit', c.c_longlong), ('LimitFlags', w.DWORD),
                    ('MinimumWorkingSetSize', c.c_size_t), ('MaximumWorkingSetSize', c.c_size_t),
                    ('ActiveProcessLimit', w.DWORD), ('Affinity', c.c_size_t),
                    ('PriorityClass', w.DWORD), ('SchedulingClass', w.DWORD)]

    class IO(c.Structure):
        _fields_ = [(n, c.c_ulonglong) for n in ('ReadOperationCount', 'WriteOperationCount',
                    'OtherOperationCount', 'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount')]

    class Extended(c.Structure):
        _fields_ = [('BasicLimitInformation', Basic), ('IoInfo', IO),
                    ('ProcessMemoryLimit', c.c_size_t), ('JobMemoryLimit', c.c_size_t),
                    ('PeakProcessMemoryUsed', c.c_size_t), ('PeakJobMemoryUsed', c.c_size_t)]

    k = c.WinDLL('kernel32', use_last_error=True)
    k.GetCurrentProcess.restype = w.HANDLE
    k.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, c.POINTER(w.BOOL)]
    k.IsProcessInJob.restype = w.BOOL
    k.QueryInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p]
    k.QueryInformationJobObject.restype = w.BOOL
    member = w.BOOL()
    if not k.IsProcessInJob(k.GetCurrentProcess(), None, c.byref(member)):
        raise c.WinError(c.get_last_error())
    if not member.value:
        return None
    info = Extended()
    if not k.QueryInformationJobObject(None, 9, c.byref(info), c.sizeof(info), None):
        raise c.WinError(c.get_last_error())
    return info.BasicLimitInformation.LimitFlags


def legacy_launcher(script, logger):
    """Return None to run locally, or wait for a protected breakaway child."""
    if not legacy_windows():
        return None
    flags = current_job_flags()
    mode = policy(flags)
    logger.info('Windows 7 job ownership: %s', mode)
    if mode in ('new', 'reuse'):
        return None
    if mode == 'reject' or os.environ.get(PARENT_ENV):
        raise RuntimeError('Windows 7 job cannot safely own child processes; no proxy started')
    env = dict(os.environ)
    env[PARENT_ENV] = str(os.getpid())
    creation = subprocess.CREATE_NO_WINDOW
    if not flags & SILENT_BREAKAWAY_OK:
        creation |= CREATE_BREAKAWAY_FROM_JOB
    child = subprocess.Popen([sys.executable, str(script)], cwd=str(script.parent),
                             env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=creation)
    return child.wait()


def watch_launcher(stop_callback):
    """Use a real parent handle; if Scheduler kills the wrapper, request safe stop."""
    if not legacy_windows() or not os.environ.get(PARENT_ENV):
        return
    from ctypes import wintypes as w
    pid = int(os.environ[PARENT_ENV])
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.OpenProcess.restype = w.HANDLE
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.WaitForSingleObject.restype = w.DWORD
    k.CloseHandle.argtypes = [w.HANDLE]
    handle = k.OpenProcess(0x00100000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())

    def wait():
        try:
            # Parent loss or a failed wait both require a safe stop.
            k.WaitForSingleObject(handle, 0xFFFFFFFF)
            stop_callback()
        finally:
            k.CloseHandle(handle)

    threading.Thread(target=wait, daemon=True, name='win7-launcher-watchdog').start()
