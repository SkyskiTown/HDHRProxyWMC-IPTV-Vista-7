"""Import the verified V20 MXF without rebuilding the proxy or fetching EPG."""
import ctypes, datetime as dt, hashlib, json, os, pathlib, subprocess, sys, traceback, zipfile, xml.etree.ElementTree as ET, re
from legacy_compat import parse_iso, vista_backend
import prepare_mce_v20 as v20
BASE = pathlib.Path(__file__).resolve().parent
OUT = BASE / 'mce_v21'
V20 = BASE / 'mce_v20'
REPORT = BASE / 'EPG_V21_Report.zip'
UTC = dt.timezone.utc

def digest_file(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''): h.update(chunk)
    return h.hexdigest()

def digest_lineup(lineup):
    return hashlib.sha256(json.dumps(v20.lineup_identity(lineup), ensure_ascii=False).encode('utf-8')).hexdigest()

def validate_inputs(summary, target, lineup, now):
    if summary.get('version') != 20 or summary.get('exit_code') != 0 or not summary.get('mxf_ready'):
        raise RuntimeError('No successfully verified V20 MXF. Run prepare_mce_v20.cmd first.')
    if not (summary.get('mxf_names_fixed') or summary.get('native_guide_validated')): raise RuntimeError('Prepare a new verified MXF before importing.')
    if not target.is_file() or target.stat().st_size != summary.get('mxf_bytes') or digest_file(target) != summary.get('mxf_sha256'):
        raise RuntimeError('V20 MXF missing or modified. Run prepare_mce_v20.cmd again.')
    if digest_lineup(lineup) != summary.get('lineup_identity_sha256'):
        raise RuntimeError('Live tuner lineup changed. Verify MCE scan and run prepare_mce_v20.cmd again.')
    # Read the actual validated MXF, rather than trusting a separate XML file.
    entries = 0; current = set(); service = None
    for event, elem in ET.iterparse(target, events=('start','end')):
        tag = elem.tag.rsplit('}',1)[-1]
        if event == 'start' and tag == 'ScheduleEntries': service = elem.get('service')
        if event == 'end':
            if tag == 'ScheduleEntry':
                entries += 1
                start = parse_iso(elem.get('startTime',''))
                if start.tzinfo is None: raise RuntimeError('Schedule timestamp has no timezone')
                if start + dt.timedelta(seconds=int(elem.get('duration','0'))) > now: current.add(service)
            elif tag == 'ScheduleEntries': service = None
            elem.clear()
    if entries != summary.get('mxf_schedule_entries') or not current:
        raise RuntimeError('MXF schedule count changed or all programmes expired.')
    # Do not import an old guide after some channels have expired since preparation.
    if len(current) != summary.get('output_current_future_channels'):
        raise RuntimeError('Some V20 programmes have expired. Refresh guide if needed and rerun V20.')
    return {'current_future_services':len(current), 'schedule_entries':entries, 'mxf_sha256':summary['mxf_sha256']}

def check_windows_processes():
    r = subprocess.run(['tasklist.exe','/FO','CSV','/NH'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    import csv, io
    names={row[0].lower() for row in csv.reader(io.StringIO(r.stdout.decode('mbcs',errors='replace'))) if row}
    if names.intersection({'ehshell.exe','epg123client.exe','epg123.exe','loadmxf.exe','mcupdate.exe','hdhrproxywmc-vistaguideimport.exe'}):
        raise RuntimeError('Close MCE and EPG123 Client, and wait for any existing import to finish.')

def client_logs(client):
    # EPG123 GUI executable may write nothing to stdout. Look for fresh client log text.
    root = pathlib.Path(os.environ.get('ProgramData', r'C:\ProgramData')) / 'garyan2' / 'epg123'
    locations = (root, root/'logs', root/'log', client.parent, client.parent/'logs')
    files = {}
    for directory in locations:
        if not directory.is_dir(): continue
        for path in directory.glob('*.log'):
            if 'client' not in path.name.lower(): continue
            try: files[path] = (path.stat().st_size, path.stat().st_mtime_ns)
            except OSError: pass
    return files

def fresh_client_log(client, before):
    chunks = []
    for path, (size, stamp) in client_logs(client).items():
        if before.get(path) == (size, stamp): continue
        old_size = before.get(path, (0, 0))[0]
        # Read at most the last 2 MiB of the changed file. Rotation may overwrite.
        offset = old_size if size > old_size else 0
        try:
            with path.open('rb') as f:
                f.seek(max(offset, size-2*1024*1024))
                raw=f.read()
            chunks.append(raw.decode('utf-8-sig',errors='replace').replace('\x00',''))
        except OSError: pass
    return '\n'.join(chunks)

def main(automatic=False, before_import=None, match=True):
    OUT.mkdir(exist_ok=True)
    log = OUT/'import_v21.log'; log.write_text('',encoding='utf-8')
    s={'version':21,'utc':dt.datetime.now(UTC).isoformat(),'import_attempted':False,'client_returncode':None,'mce_guide_verified':False,'database_may_have_changed':False}
    rc=1
    try:
        if os.name != 'nt' or not ctypes.windll.shell32.IsUserAnAdmin():
            raise RuntimeError('Run import_mce_v21.cmd as administrator on the MCE computer.')
        check_windows_processes()
        cfg=json.loads((BASE.parent/'config.json').read_text(encoding='utf-8-sig'))
        summary=json.loads((V20/'summary_v20.json').read_text(encoding='utf-8-sig'))
        target=V20/'TH67_AutoMatch_V20.mxf'
        s.update(validate_inputs(summary,target,v20.fetch_lineup(cfg),dt.datetime.now(UTC)))
        backend=vista_backend()
        if backend:
            from vista_native import import_native
            s.update(import_native(backend,summary,target,cfg,automatic,before_import,s))
            rc=0
            return rc
        if summary.get('guide_backend'):
            raise RuntimeError('Native Vista MXF cannot be imported via EPG123')
        candidates=[pathlib.Path(os.environ.get(k,default))/'epg123'/'epg123Client.exe' for k,default in [('ProgramFiles(x86)',r'C:\Program Files (x86)'),('ProgramFiles',r'C:\Program Files')]]
        client=next((x for x in candidates if x.is_file()),None)
        if client is None: raise FileNotFoundError('EPG123 Client not found in default installation paths.')
        s['client_path']=str(client)
        print('V20 MXF verified. Current/future services:',s['current_future_services'])
        print('Confirm MCE has scanned the CURRENT tuner lineup, no TV recording is running or about to start, and you agree to update the guide database.')
        print('If unsure about the scan, cancel. Back up important MCE settings in EPG123 before import. Do NOT use Clean Start.')
        if not automatic and input('Type YES to import, or anything else to cancel: ').strip().upper()!='YES':
            raise RuntimeError('Cancelled by user; database unchanged by this script.')
        check_windows_processes()
        s.update(validate_inputs(summary,target,v20.fetch_lineup(cfg),dt.datetime.now(UTC)))
        cmd=[str(client),'-I',str(target)] + (['-MATCH'] if match else []) + ['-NOGC','-VERBOSE']
        s['match_requested']=bool(match)
        s['command']=cmd
        previous_logs = client_logs(client)
        if before_import is not None: before_import()
        s['import_attempted']=True; s['database_may_have_changed']=True
        print('EPG123 importing and matching. Do not close this window.')
        with log.open('ab') as f:
            p=subprocess.run(cmd,cwd=str(client.parent),stdout=f,stderr=subprocess.STDOUT,check=False)
        s['client_returncode']=p.returncode
        if p.returncode!=0: raise RuntimeError('EPG123 returned a nonzero exit code; database may be partially modified. Do not retry blindly.')
        client_text=fresh_client_log(client,previous_logs)
        console_text=log.read_bytes().decode('utf-8',errors='replace').replace('\x00','')
        evidence=client_text+'\n'+console_text
        if client_text:
            with log.open('a',encoding='utf-8') as f: f.write('\n--- Fresh EPG123 client log ---\n'+client_text)
        s['client_import_log_success']=bool(re.search(r'Successfully imported.*mxf|ImportMxfFile\(\)\. SUCCESS',evidence,re.I))
        if re.search(r'\[\s*(?:ERROR|FATAL)\s*\]|(?:import|recording).{0,100}(?:skip(?:ped)? import|import skipped|import failed|aborted)',evidence,re.I):
            raise RuntimeError('EPG123 reported an error or skipped import; review the report before retrying.')
        if automatic and not s['client_import_log_success']:
            raise RuntimeError('Client returned zero but fresh successful import log not detected. Review report and MCE; automatic retry blocked.')
        task=subprocess.run(['schtasks.exe','/run','/tn',r'\Microsoft\Windows\Media Center\ReindexSearchRoot'],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        s['reindex_request_returncode']=task.returncode
        with log.open('ab') as f: f.write(b'\n--- Reindex request ---\n'+task.stdout+task.stderr)
        s['lineup_unchanged_after_import']=digest_lineup(v20.fetch_lineup(cfg))==summary['lineup_identity_sha256']
        if not s['lineup_unchanged_after_import']: raise RuntimeError('Live lineup changed during import. Verify guide manually.')
        s['result']='client_returned_zero_guide_not_yet_verified'; rc=0
    except Exception as e:
        s['error']=str(e); s['traceback']=traceback.format_exc(); print('ERROR:',e)
    finally:
        s['exit_code']=rc
        (OUT/'summary_v21.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8')
        tmp=REPORT.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            z.write(OUT/'summary_v21.json','summary_v21.json'); z.write(log,log.name); z.writestr('exit_code.txt',str(rc))
        os.replace(tmp,REPORT)
        print('Send report:',REPORT)
        if rc==0: print('Open MCE and verify programme guide. Exit code alone does not prove mapping.')
    return rc

if __name__=='__main__': sys.exit(main())
