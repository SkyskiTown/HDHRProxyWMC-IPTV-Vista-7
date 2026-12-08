"""Shared runtime identity and atomic control markers."""
import json,os,pathlib,tempfile

def atomic(path,data):
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(data,f);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def read(path):
    try:
        data=json.loads(path.read_text(encoding='utf-8-sig'));return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}

def pid_live(pid):
    if not isinstance(pid,int) or pid<=0:return False
    if os.name!='nt':
        try:os.kill(pid,0);return True
        except OSError:return False
    import ctypes as c
    from ctypes import wintypes as w
    k=c.WinDLL('kernel32',use_last_error=True)
    k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];k.OpenProcess.restype=w.HANDLE
    k.WaitForSingleObject.argtypes=[w.HANDLE,w.DWORD];k.WaitForSingleObject.restype=w.DWORD
    k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
    h=k.OpenProcess(0x00100000,False,pid)
    if not h:return False
    try:return k.WaitForSingleObject(h,0)==258
    finally:k.CloseHandle(h)

def marker_live(root,token):
    m=read(root/'unified_ready.json');return m.get('token')==token and pid_live(m.get('pid'))
