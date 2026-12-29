"""One interactive logon task owns proxy and EPG; do not kill an active import."""
import contextlib,datetime as dt,hashlib,json,logging,os,pathlib,socket,subprocess,sys,time,urllib.request,uuid
from logging.handlers import RotatingFileHandler
from runtime_common import atomic,read,pid_live,marker_live
from epg_schedule import action, slot, PENDING_RETRY_SECONDS
ROOT=pathlib.Path(__file__).resolve().parent
logger=logging.getLogger('unified')
def config():return json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
def addresses(cfg):
    host=cfg.get('listen_ip') or '0.0.0.0';return ['127.0.0.1'] if host in ('0.0.0.0','127.0.0.1') else ['127.0.0.1',host]
def occupied(cfg):
    for host in addresses(cfg):
        try:
            with socket.create_connection((host,int(cfg.get('http_port',5004))),timeout=1):return True
        except OSError:pass
    return False
def readiness(cfg):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for host in addresses(cfg):
        try:
            base='http://%s:%d'%(host,int(cfg.get('http_port',5004)))
            with opener.open(base+'/discover.json',timeout=3) as f:dev=json.load(f)
            if str(dev.get('DeviceID','')).upper()!=str(cfg.get('device_id','104FFFFF')).upper() or int(dev.get('TunerCount',0))!=int(cfg.get('tuner_count',4)):continue
            with opener.open(base+'/lineup.json',timeout=5) as f:rows=json.load(f)
            keys=('GuideNumber','GuideName','ScannedCallSign','VirtualMajor','VirtualMinor','PhysicalChannel','ProgramNumber','Frequency')
            if not isinstance(rows,list) or not rows or not all(isinstance(r,dict) and all(r.get(k) is not None and str(r.get(k)).strip() for k in keys) for r in rows):continue
            if len({str(r['GuideNumber']) for r in rows})!=len(rows):continue
            return hashlib.sha256(json.dumps(sorted(tuple(str(r[k]) for k in keys) for r in rows),ensure_ascii=False).encode()).hexdigest()
        except (OSError,ValueError,TypeError,AttributeError):pass
    return None
@contextlib.contextmanager
def runtime_lock():
    import msvcrt
    with (ROOT/'unified_runtime.lock').open('a+b') as f:
        if not f.seek(0,2):f.write(b'0');f.flush()
        f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
def own_process_tree():
    import win7_job
    if win7_job.legacy_windows():
        mode = win7_job.policy(win7_job.current_job_flags())
        if mode == 'reuse':
            logger.info('Using existing protected Windows 7 Job Object')
            return None
        if mode != 'new':
            raise RuntimeError('Windows 7 supervisor lacks a protected process tree')
    import ctypes as c
    from ctypes import wintypes as w
    class Basic(c.Structure):
        _fields_=[('PerProcessUserTimeLimit',c.c_longlong),('PerJobUserTimeLimit',c.c_longlong),('LimitFlags',w.DWORD),('MinimumWorkingSetSize',c.c_size_t),('MaximumWorkingSetSize',c.c_size_t),('ActiveProcessLimit',w.DWORD),('Affinity',c.c_size_t),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
    class IO(c.Structure):_fields_=[(n,c.c_ulonglong) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount')]
    class Extended(c.Structure):_fields_=[('BasicLimitInformation',Basic),('IoInfo',IO),('ProcessMemoryLimit',c.c_size_t),('JobMemoryLimit',c.c_size_t),('PeakProcessMemoryUsed',c.c_size_t),('PeakJobMemoryUsed',c.c_size_t)]
    k=c.WinDLL('kernel32',use_last_error=True);k.CreateJobObjectW.argtypes=[c.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE;k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD];k.SetInformationJobObject.restype=w.BOOL;k.GetCurrentProcess.restype=w.HANDLE;k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];k.AssignProcessToJobObject.restype=w.BOOL;k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
    h=k.CreateJobObjectW(None,None)
    if not h:raise c.WinError(c.get_last_error())
    info=Extended();info.BasicLimitInformation.LimitFlags=0x2000
    if not k.SetInformationJobObject(h,9,c.byref(info),c.sizeof(info)) or not k.AssignProcessToJobObject(h,k.GetCurrentProcess()):
        err=c.get_last_error();k.CloseHandle(h);raise c.WinError(err)
    return h

def spawn(python,target,args,output,runtime_token,proxy_token=None,expected=None):
    if output.exists() and output.stat().st_size>10*1024*1024:os.replace(output,output.with_suffix('.previous.log'))
    env={**os.environ,'PYTHONIOENCODING':'utf-8','HDHR_RUNTIME_TOKEN':runtime_token,'HDHR_BACKGROUND':'1'}
    env.pop('HDHR_READY_TOKEN',None);env.pop('HDHR_EXPECTED_PROXY_TOKEN',None)
    if proxy_token:env['HDHR_READY_TOKEN']=proxy_token
    if expected:env['HDHR_EXPECTED_PROXY_TOKEN']=expected
    with output.open('ab') as f:return subprocess.Popen([str(python),'-u',str(ROOT/'quiet_run.py'),str(target),*args],cwd=str(ROOT),stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=env)

def stopping(token):return read(ROOT/'unified_stop.json').get('token')==token

def main():
    cfg=config();python=pathlib.Path(sys.executable).with_name('python.exe')
    if not python.is_file():raise RuntimeError('python.exe missing beside pythonw.exe')
    if not all((ROOT/x).is_file() for x in ('main.py','ffmpeg.exe','ffprobe.exe','quiet_run.py','epg/auto_epg.py')):raise RuntimeError('Required project files missing')
    runtime_token=uuid.uuid4().hex;atomic(ROOT/'unified_runtime.json',{'pid':os.getpid(),'token':runtime_token})
    import win7_job
    win7_job.watch_launcher(lambda: atomic(ROOT/'unified_stop.json',{'token':runtime_token}))
    proxy=epg=None;previous=proxy_token=None;was_ready=False;retry=0;start_time=wait_logged=0
    last_launch=None; launch_after=0; probe_after=0
    logger.info('Unified runtime started; waiting for owned proxy readiness')
    try:
        while not stopping(runtime_token):
            now=time.monotonic()
            if epg is not None and epg.poll() is not None:
                logger.info('EPG operation exited: %s',epg.returncode);epg=None;launch_after=now+PENDING_RETRY_SECONDS
            if proxy is not None and proxy.poll() is not None:
                logger.warning('Proxy exited: %s; EPG suspended',proxy.returncode);proxy=None;previous=None;was_ready=False;retry=now+30;probe_after=0
            if proxy is None and now>=retry:
                if occupied(cfg):logger.warning('Configured HTTP port occupied; not starting duplicate');retry=now+60
                else:
                    proxy_token=uuid.uuid4().hex;proxy=spawn(python,ROOT/'main.py',['--config',str(ROOT/'config.json'),'--ffmpeg',str(ROOT/'ffmpeg.exe'),'--ffprobe',str(ROOT/'ffprobe.exe')],ROOT/'runtime_proxy.log',runtime_token,proxy_token=proxy_token);start_time=now;previous=None;was_ready=False;probe_after=0;logger.info('Proxy started, PID=%s',proxy.pid)
            if proxy is not None and proxy.poll() is None:
                m=read(ROOT/'unified_ready.json')
                owned=m.get('pid')==proxy.pid and m.get('token')==proxy_token
                if not owned:
                    if was_ready:logger.warning('Proxy readiness marker lost; EPG suspended')
                    was_ready=False;previous=None
                # Two complete probes only at startup/recovery. No full lineup polling when idle.
                if owned and not was_ready and now>=probe_after:
                    current=readiness(cfg)
                    was_ready=bool(current and current==previous and proxy.poll() is None)
                    previous=current;probe_after=now+5
                    if was_ready:logger.info('Proxy ready: verified device and stable nonempty lineup');last_launch=None
                if was_ready and epg is None and not stopping(runtime_token):
                    state=read(ROOT/'epg'/'auto_epg_state.json')
                    wall=dt.datetime.now();mode=action(state,wall,(ROOT/'epg'/'guide.xml').is_file())
                    key=(slot(wall),mode)
                    # A new scheduled slot takes priority over pending-import cooldown.
                    due=mode and (now>=launch_after or (mode=='tick' and key!=last_launch))
                    if due and now>=probe_after:
                        if readiness(cfg) and proxy.poll() is None and not stopping(runtime_token):
                            epg=spawn(python,ROOT/'epg'/'auto_epg.py',[mode],ROOT/'runtime_epg.log',runtime_token,expected=proxy_token)
                            last_launch=key;launch_after=now+PENDING_RETRY_SECONDS
                            logger.info('EPG %s started, PID=%s',mode,epg.pid)
                        else:
                            logger.warning('Live proxy check failed; EPG deferred');was_ready=False;previous=None;probe_after=now+60
                elif not was_ready and now-start_time>120 and now-wait_logged>120:
                    logger.warning('Proxy not ready; EPG deferred');wait_logged=now
            time.sleep(5)
    finally:
        # Never cancel a database write. Signal cancellation to downloads, then wait for EPG.
        atomic(ROOT/'unified_stop.json',{'token':runtime_token});logger.info('Stopping; waiting for EPG work to finish safely')
        if epg is not None:epg.wait()
        # Manual EPG entries also share the lock. Wait for them before proxy shutdown.
        sys.path.insert(0,str(ROOT/'epg'));import auto_epg
        while True:
            try:
                with auto_epg.job_lock():
                    if proxy is not None and proxy.poll() is None:
                        atomic(ROOT/'proxy_stop.json',{'token':proxy_token})
                        try:proxy.wait(timeout=90)
                        except subprocess.TimeoutExpired:
                            # All EPG operations have finished and the user confirmed no recording.
                            logger.warning('Owned proxy did not stop in 90s; terminating only its process')
                            proxy.terminate();proxy.wait(timeout=15)
                    break
            except auto_epg.Busy:time.sleep(2)
        logger.info('Unified runtime stopped')
        (ROOT/'unified_runtime.json').unlink(missing_ok=True)

if __name__=='__main__':
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',handlers=[RotatingFileHandler(ROOT/'unified_runtime.log',maxBytes=2*1024*1024,backupCount=2,encoding='utf-8')])
    try:
        if os.name!='nt':raise RuntimeError('Windows only')
        import win7_job
        launcher_rc=win7_job.legacy_launcher(pathlib.Path(__file__).resolve(),logger)
        if launcher_rc is not None:sys.exit(launcher_rc)
        with runtime_lock():
            job_handle=own_process_tree();main()
    except Exception:logger.exception('Supervisor stopped');sys.exit(1)
