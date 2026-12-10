"""Run independent bounded download workers; preserve original matching order."""
import collections,json,os,pathlib,subprocess,sys,time
from legacy_compat import unlink_if_exists
MAX_WORKERS=3;SOURCE_SECONDS=100;PRIMARY_SECONDS=120;TOTAL_SECONDS=360
HEALTH_NAME='source_health.json'
def atomic_json(path,data):
    tmp=path.with_name(path.name+'.tmp')
    try:tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()
def load_health(path):
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data,dict):return {}
        return {k:v for k,v in data.items() if isinstance(v,dict) and isinstance(v.get('failures'),int) and 0<=v['failures']<=1000 and isinstance(v.get('retry_after'),(int,float))}
    except (OSError,ValueError):return {}
def failure_health(previous,reason,now):
    failures=min(1000,previous.get('failures',0)+1)
    persistent=any(s in reason.lower() for s in ('403','401','404','410','invalid xmltv'))
    delay=(21600 if failures==1 else 86400) if persistent else (1800 if failures==1 else 7200)
    return {'failures':failures,'retry_after':now+delay,'last_error':reason[:500]}
def stop_requested():
    token=os.environ.get('HDHR_RUNTIME_TOKEN')
    if not token:return False
    try:return json.loads((pathlib.Path(__file__).resolve().parent.parent/'unified_stop.json').read_text(encoding='utf-8')).get('token')==token
    except (OSError,ValueError,AttributeError):return False
def fetch_all(primary,optional,directory,health_path,worker_script,max_workers=MAX_WORKERS,total_seconds=TOTAL_SECONDS,source_seconds=SOURCE_SECONDS,primary_seconds=PRIMARY_SECONDS):
    order=list(primary);primary=set(order);directory=pathlib.Path(directory);health_path=pathlib.Path(health_path)
    health=load_health(health_path);errors={};queued=collections.deque();active={};deadline=time.monotonic()+total_seconds;last_log=time.monotonic()
    for code in order+list(optional):
        previous=health.get(code,{})
        if code not in primary and previous.get('retry_after',0)>time.time():
            errors[code]='cooldown: '+previous.get('last_error','previous failure');print(f'Source {code}: skipped ({errors[code]})',flush=True)
        else:queued.append(code)
    def finish(code,reason):
        proc,started,log_path,log_file=active.pop(code)
        if proc.poll() is None:proc.kill();proc.wait()
        log_file.close();raw=log_path.read_bytes()[-16384:];msg=raw.decode('utf-8',errors='replace')
        if msg:print(msg.rstrip(),flush=True)
        target=directory/f'epg_{code}.xml'
        if not reason and (proc.returncode!=0 or not target.is_file()):reason=(msg.strip().splitlines() or ['worker failed'])[-1]
        if reason:
            errors[code]=reason;unlink_if_exists(target);health[code]=failure_health(health.get(code,{}),reason,time.time());print(f'Source {code}: failed after {time.monotonic()-started:.1f}s: {reason}',flush=True)
        else:health.pop(code,None);print(f'Source {code}: ready after {time.monotonic()-started:.1f}s',flush=True)
    try:
        while queued or active:
            if stop_requested():raise RuntimeError('EPG download cancelled by stop request')
            now=time.monotonic()
            for code,(proc,started,_,_) in list(active.items()):
                if proc.poll() is not None:finish(code,None)
                elif now-started>=(primary_seconds if code in primary else source_seconds):finish(code,'source deadline exceeded')
            if now>=deadline:
                for code in list(active):finish(code,'overall download deadline exceeded')
                for code in queued:errors[code]='overall deadline; not attempted'
                queued.clear();break
            if primary.intersection(errors):raise RuntimeError('Required source failed: '+', '.join(f'{c}: {errors[c]}' for c in order if c in errors))
            while queued and len(active)<max_workers and time.monotonic()<deadline:
                code=queued.popleft();log_path=directory/f'{code}.log';log_file=log_path.open('wb')
                try:proc=subprocess.Popen([sys.executable,'-u',str(worker_script),'--fetch-source',code,str(directory)],stdin=subprocess.DEVNULL,stdout=log_file,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONIOENCODING':'utf-8'},creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.environ.get('HDHR_BACKGROUND')=='1' else 0)
                except Exception:log_file.close();raise
                active[code]=(proc,time.monotonic(),log_path,log_file);print(f'Source {code}: started ({len(active)} active, {len(queued)} queued)',flush=True)
            if now-last_log>=15:print(f'Download progress: {len(active)} active, {len(queued)} queued; remaining {max(0,int(deadline-now))}s',flush=True);last_log=now
            if active:time.sleep(.15)
        if primary.intersection(errors):raise RuntimeError('Required source deadline; previous guide retained')
        return errors
    finally:
        for proc,_,_,log_file in active.values():
            if proc.poll() is None:proc.kill()
            proc.wait();log_file.close()
        atomic_json(health_path,health)
