"""EPG scheduler with live-proxy checks, shared lock and conservative import."""
import argparse,contextlib,datetime as dt,hashlib,json,os,pathlib,subprocess,sys,tempfile,traceback
from legacy_compat import vista_backend
import prepare_mce_v20 as v20
import import_mce_v21 as v21
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent.parent))
from epg_schedule import slot, download_due, reserve_download, defer_download, MAX_DOWNLOAD_ATTEMPTS
BASE=pathlib.Path(__file__).resolve().parent
STATE=BASE/'auto_epg_state.json';LOG=BASE/'auto_epg.log';GUIDE=BASE/'guide.xml';MXF=BASE/'mce_v20'/'TH67_AutoMatch_V20.mxf'
class Busy(Exception): pass
class Deferred(RuntimeError): pass
@contextlib.contextmanager
def job_lock():
    with (BASE/'auto_epg.lock').open('a+b') as f:
        if f.seek(0,2)==0: f.write(b'0');f.flush()
        f.seek(0)
        if os.name=='nt':
            import msvcrt
            try: msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError: raise Busy('Another EPG job is running')
        else:
            import fcntl
            try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except OSError: raise Busy('Another EPG job is running')
        try: yield
        finally:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f,fcntl.LOCK_UN)
def log(message):
    line=dt.datetime.now().isoformat(timespec='seconds')+' '+str(message)
    print(line,flush=True)
    if LOG.exists() and LOG.stat().st_size>5*1024*1024: os.replace(LOG,LOG.with_suffix('.previous.log'))
    with LOG.open('a',encoding='utf-8') as f:f.write(line+'\n')
def read_state():
    return json.loads(STATE.read_text(encoding='utf-8-sig')) if STATE.exists() else {}
def save(state):
    fd,path=tempfile.mkstemp(dir=BASE,prefix='auto_epg_state.',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(state,f,indent=2,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(path,STATE)
    finally:
        if os.path.exists(path):os.unlink(path)
def check_stop():
    from download_sources import stop_requested
    if stop_requested(): raise Deferred('Runtime stop requested; no further EPG work')
def run_worker(name):
    cmd=[sys.executable,'-u']
    if os.environ.get('HDHR_BACKGROUND')=='1': cmd.append(str(BASE.parent/'quiet_run.py'))
    cmd.append(str(BASE/name))
    with LOG.open('a',encoding='utf-8') as f:
        result=subprocess.run(cmd,cwd=str(BASE),stdout=f,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONIOENCODING':'utf-8'})
    if result.returncode:raise RuntimeError(name+' failed; see auto_epg.log')
def refresh(state,force=False):
    check_stop();identity()
    current=slot(dt.datetime.now())
    if not force and state.get('download_slot')==current and GUIDE.is_file():return
    # Mark pending before publication, so a crash after publishing cannot lose new data.
    state['pending_import']=True;save(state)
    log('V17 download started for slot '+current);run_worker('update_epg.py')
    if not GUIDE.is_file():raise RuntimeError('V17 did not publish guide.xml')
    summary=json.loads((BASE/'last_success.json').read_text(encoding='utf-8'))
    if not summary.get('published') or not summary.get('channels_with_current_future_programmes'):raise RuntimeError('V17 publish verification failed')
    state['download_slot']=current;save(state)
def identity():
    check_stop()
    expected=os.environ.get('HDHR_EXPECTED_PROXY_TOKEN')
    try:
        from runtime_common import marker_live,read,pid_live
    except ImportError:
        sys.path.insert(0,str(BASE.parent));from runtime_common import marker_live,read,pid_live
    if expected:
        if not marker_live(BASE.parent,expected):raise Deferred('Owned proxy is no longer ready')
    else:
        managed=read(BASE.parent/'unified_runtime.json')
        if pid_live(managed.get('pid')):
            if read(BASE.parent/'unified_stop.json').get('token')==managed.get('token'):raise Deferred('Managed runtime stopping')
            marker=read(BASE.parent/'unified_ready.json')
            if not marker.get('token') or not marker_live(BASE.parent,marker['token']):raise Deferred('Managed proxy not ready')
    cfg=json.loads((BASE.parent/'config.json').read_text(encoding='utf-8-sig'))
    try: return v21.digest_lineup(v20.fetch_lineup(cfg))
    except RuntimeError as e:raise Deferred(str(e)) from e
def input_key(lineup):
    return hashlib.sha256((v21.digest_file(GUIDE)+v21.digest_file(BASE/'mapping_1959.csv')+lineup).encode('ascii')).hexdigest()
def require_admin():
    import ctypes
    if os.name!='nt' or not ctypes.windll.shell32.IsUserAnAdmin():raise RuntimeError('Run on Windows as administrator')
def import_pending(state,manual=False):
    if not manual and (not state.get('enabled') or state.get('inflight')):log('Automatic import not enabled, or previous import needs review');return
    require_admin();lineup=identity()
    if not manual and vista_backend():
        # Native import cannot yet prove recording safety or post-import mapping.
        # Downloads continue at the scheduled slots; actual writes need review.
        state['import_retry_after_slot']=slot(dt.datetime.now());save(state)
        log('Vista native import requires manual confirmation; use import_mce.cmd after reviewing recording schedule')
        return
    if not manual and lineup!=state.get('approved_lineup'):log('Live lineup changed; automatic import paused. Verify MCE lineup and run enable_auto_epg.cmd again.');return
    key=input_key(lineup)
    if not manual and key==state.get('imported_input'):
        state['pending_import']=False;save(state);log('Guide and lineup unchanged; no import');return
    try:v21.check_windows_processes()
    except RuntimeError as exc:
        if manual:raise
        log('Import deferred: '+str(exc));return
    run_worker('prepare_mce_v20.py')
    summary=json.loads((BASE/'mce_v20'/'summary_v20.json').read_text(encoding='utf-8'))
    if not summary.get('mxf_ready') or summary.get('lineup_identity_sha256')!=lineup:raise RuntimeError('MXF preparation did not verify approved lineup')
    if identity()!=lineup or input_key(lineup)!=key:raise Deferred('Input changed while preparing MXF; import skipped')
    digest=v21.digest_file(MXF)
    if not manual and digest==state.get('imported_mxf'):state['imported_input']=key;state['pending_import']=False;save(state);log('MXF identical; import skipped');return
    def mark():
        if identity()!=lineup or input_key(lineup)!=key:raise Deferred('Proxy or input changed before database write')
        state['inflight']={'mxf':digest,'input':key,'started':dt.datetime.now().isoformat()};save(state)
    match=not(state.get('imported_mxf') and state.get('approved_lineup')==lineup)
    log('EPG import mode: '+('initial/changed lineup matching' if match else 'existing service update without MATCH'))
    rc=v21.main(automatic=not manual,before_import=mark,match=match)
    result=json.loads((BASE/'mce_v21'/'summary_v21.json').read_text(encoding='utf-8'))
    if rc or result.get('result') not in ('client_returned_zero_guide_not_yet_verified','native_returned_zero_guide_not_yet_verified'):
        if state.get('inflight'):log('Import outcome uncertain; automatic retries blocked until manual review')
        else:check_stop()
        raise RuntimeError('V21 did not report successful client completion; see EPG_V21_Report.zip')
    if not state.get('inflight') or result.get('mxf_sha256')!=digest:raise RuntimeError('Import result does not match this attempt')
    state.update(imported_input=key,imported_mxf=digest,approved_lineup=lineup,last_import=dt.datetime.now().isoformat(),inflight=None,pending_import=False);state.pop('import_retry_after_slot',None);save(state)
    log('Guide import completed; verify listings in MCE (exit code is not proof of mapping)')
def initialize(state):
    require_admin();identity()
    if state.get('inflight'):
        print('Previous import may have changed the database. Inspect MCE/EPG123 before proceeding.')
        if input('Type REVIEWED to allow one manual import: ').strip().upper()!='REVIEWED':return 1
    state['enabled']=False;save(state)
    try:refresh(state)
    except Deferred:raise
    except Exception as exc:
        if not GUIDE.is_file():raise
        log('Download failed; attempting previously published guide: '+str(exc))
    import_pending(state,manual=True)
    print('Open MCE now and confirm listings, channel match and time. Close MCE after checking.')
    if input('Type OK only if guide is correct: ').strip().upper()!='OK':log('Automatic import remains disabled');return 1
    state['enabled']=True;state.pop('import_retry_after_slot',None);save(state);log('Vista scheduled downloads enabled; native imports require manual review' if vista_backend() else 'Unattended import authorized for current lineup');return 0
def main():
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['tick','pending','update','prepare','manual','initialize','disable']);mode=parser.parse_args().mode
    try:
        with job_lock():
            state=read_state()
            if mode=='disable':state['enabled']=False;save(state);return 0
            if mode=='initialize':return initialize(state)
            if mode=='update':refresh(state,True);return 0
            if mode=='prepare':identity();run_worker('prepare_mce_v20.py');return 0
            if mode=='manual':
                if state.get('inflight'):raise RuntimeError('Prior import needs review; run enable_auto_epg.cmd after checking MCE.')
                if state.get('enabled') and identity()!=state.get('approved_lineup'):raise RuntimeError('Lineup changed; run enable_auto_epg.cmd to verify it again.')
                import_pending(state,manual=True);return 0
            if not state.get('enabled') or state.get('inflight'):return 0
            current=slot(dt.datetime.now())
            if mode=='pending' and (not GUIDE.is_file() or not state.get('pending_import',True) or state.get('import_retry_after_slot')==current):return 0
            if identity()!=state.get('approved_lineup'):
                # Do not loop on an unapproved lineup; retain any pending guide.
                state['import_retry_after_slot']=current
                if mode=='tick':
                    state['last_scheduled_slot']=current;state['download_attempts']=MAX_DOWNLOAD_ATTEMPTS;state['download_retry_at']=None
                save(state);log('Live lineup changed; automatic EPG paused pending review');return 0
            if mode=='tick':
                now=dt.datetime.now()
                if not download_due(state,now,GUIDE.is_file()):return 0
                # Reserve before network access: a crash/restart cannot reset the retry budget.
                attempt=reserve_download(state,now);state.pop('import_retry_after_slot',None);save(state)
                log(f'Scheduled download attempt {attempt}/{MAX_DOWNLOAD_ATTEMPTS} for {current}')
                try:refresh(state)
                except Deferred:raise
                except Exception as exc:
                    defer_download(state,dt.datetime.now());save(state)
                    log('Download failed; previous guide retained if available: '+str(exc))
                    log('Next retry: '+str(state['download_retry_at'] or 'next scheduled slot'))
                else:
                    state['download_retry_at']=None;save(state)
            if GUIDE.is_file() and state.get('pending_import',True):
                try:import_pending(state)
                except Deferred:raise
                except Exception:
                    # Non-busy errors are retried at the next scheduled slot, not every five minutes.
                    state['import_retry_after_slot']=current;save(state);raise
            elif not GUIDE.is_file():
                state['pending_import']=False;save(state)
            return 0
    except (Busy,Deferred) as exc:
        log('Deferred: '+str(exc));return 0 if mode in ('tick','pending') else 1
    except Exception as exc:log('ERROR: '+str(exc));log(traceback.format_exc());return 1
if __name__=='__main__':sys.exit(main())
