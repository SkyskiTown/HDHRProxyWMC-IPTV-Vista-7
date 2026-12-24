import copy, collections, csv, datetime as dt, hashlib, json, logging, os, pathlib, re, sys, traceback, urllib.request, xml.etree.ElementTree as ET, zipfile, tempfile
from legacy_compat import parse_iso, unlink_if_exists, vista_backend
BASE=pathlib.Path(__file__).resolve().parent
PROXY=BASE.parent
OUT=BASE/'mce_v20'
REPORT=BASE/'EPG_V20_Report.zip'

def norm(s): return str(s or '').strip()
def utc_time(s):
    try: return dt.datetime.strptime(s.strip(), '%Y%m%d%H%M%S %z').astimezone(dt.timezone.utc)
    except (ValueError, AttributeError): return None

def rebind(mapping, lineup, root, now):
    expected={norm(r['原始频道号']):r for r in mapping}
    if len(mapping)!=1959 or len(expected)!=1959: raise ValueError('Expected exactly 1959 unique mapping rows')
    ids=[norm(c.get('id')) for c in root.findall('channel')]
    expected_ids={'m3u-'+n for n in expected}
    if root.tag!='tv' or len(ids)!=len(set(ids)) or set(ids)!=expected_ids: raise ValueError('guide.xml channel IDs do not equal the 1959 mapping IDs')
    groups=collections.defaultdict(list)
    for n,r in expected.items(): groups[norm(r['原频道名称'])].append(n)
    programmes=collections.defaultdict(list); future=collections.defaultdict(set); invalid=[]
    for p in root.findall('programme'):
        cid=norm(p.get('channel')); start=utc_time(p.get('start')); stop=utc_time(p.get('stop'))
        reason='unknown_channel' if cid not in expected_ids else 'invalid_time' if not start or not stop else 'nonpositive_duration' if stop<=start else ''
        if reason:
            invalid.append(dict(channel=cid,start=p.get('start',''),stop=p.get('stop',''),title=p.findtext('title',''),reason=reason)); continue
        programmes[cid].append(p)
        if stop>now: future[cid].add((start,stop,norm(p.findtext('title'))))
    if any(x['reason']=='unknown_channel' for x in invalid): raise ValueError('Unexpected programme channel ID in original guide')
    if len(invalid)>max(30, int((sum(map(len,programmes.values()))+len(invalid))*0.01)): raise ValueError('Too many invalid programme records')
    keys=['GuideNumber','GuideName','ScannedCallSign','VirtualMajor','VirtualMinor','PhysicalChannel']
    for r in lineup:
        if not all(norm(r.get(k)) for k in keys): raise ValueError('Incomplete live identity')
    for key in [('GuideNumber',),('ScannedCallSign',),('VirtualMajor','VirtualMinor')]:
        if len({tuple(norm(r[k]) for k in key) for r in lineup})!=len(lineup): raise ValueError('Duplicate live identity: '+str(key))
    out=ET.Element('tv',root.attrib); rows=[]; copied=[]
    for r in lineup:
        n=norm(r['GuideNumber']); name=norm(r['GuideName']); cid='m3u-'+n
        candidates=groups.get(name,[]); assignments={(norm(expected[x]['epg.pw地区']),norm(expected[x]['当前分配的EPG名称'])) for x in candidates}
        valid=[x for x in candidates if future.get('m3u-'+x)]
        chosen=''; status='unknown_name' if not candidates else 'no_current_programmes'
        if len(assignments)>1: status='ambiguous_assignment'
        elif valid:
            # Same exact name AND same assigned EPG; repeated lines must have identical future schedules.
            if any(future['m3u-'+x]!=future['m3u-'+valid[0]] for x in valid[1:]): status='conflicting_schedules'
            else:
                chosen=n if n in valid else max(valid,key=lambda x:len(programmes['m3u-'+x])); status='unchanged_name' if chosen==n else 'rebound_by_exact_name'
        ch=ET.SubElement(out,'channel',id=cid); ET.SubElement(ch,'display-name').text=name
        if chosen:
            for p in programmes['m3u-'+chosen]:
                item=copy.deepcopy(p); item.set('channel',cid); copied.append(item)
        rows.append(dict(channel_number=n,live_name=name,live_callsign=norm(r['ScannedCallSign']),old_channel_number=chosen,old_candidates=' | '.join(candidates),assigned_name=norm(expected[chosen]['当前分配的EPG名称']) if chosen else '',programme_count=len(programmes['m3u-'+chosen]) if chosen else 0,current_future_count=len(future['m3u-'+chosen]) if chosen else 0,status=status))
    out.extend(copied)
    summary=dict(mapping_channels=len(expected),live_channels=len(lineup),original_current_future_channels=len(future),output_channels=len(out.findall('channel')),output_current_future_channels=sum(bool(r['current_future_count']) for r in rows),output_programmes=len(copied),invalid_programmes_excluded=len(invalid),status_counts=dict(collections.Counter(r['status'] for r in rows)))
    if not summary['output_current_future_channels']: raise ValueError('No current/future programmes could be safely rebound')
    return out,rows,summary,invalid

def write_csv(path, rows, fields=None):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]) if rows else fields or ['status']); w.writeheader(); w.writerows(rows)

def lineup_identity(lineup):
    keys=('GuideNumber','GuideName','ScannedCallSign','VirtualMajor','VirtualMinor','PhysicalChannel','ProgramNumber','Frequency')
    return sorted(tuple(norm(r.get(k)) for k in keys) for r in lineup)

def fetch_lineup(cfg):
    port=int(cfg.get('http_port',5004)); hosts=['127.0.0.1']; bind=norm(cfg.get('listen_ip'))
    if re.fullmatch(r'\d{1,3}(?:\.\d{1,3}){3}',bind) and bind not in ('0.0.0.0','127.0.0.1'): hosts.append(bind)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for host in hosts:
        try:
            with opener.open('http://%s:%d/lineup.json'%(host,port),timeout=15) as f:
                data=json.load(f)
            if not isinstance(data,list) or not data or not all(isinstance(x,dict) for x in data): raise ValueError('Invalid lineup JSON')
            return data
        except Exception: pass
    raise RuntimeError('Cannot read live lineup. Start HDHRProxy with your normal config and keep it running.')

def generate_mxf(root, lineup, target, backend=None):
    # Use the installed native HDHRProxy MXF writer. Do not start the tuner again.
    from hdhr_proxy.m3u_parser import M3UChannel
    from hdhr_proxy.xmltv import resolve_channel_xmltv_ids
    from hdhr_proxy.guide_match import write_wmc_auto_match_mxf
    cmap={}
    for r in lineup:
        n=norm(r['GuideNumber']); cid='m3u-'+n
        ch=M3UChannel(); ch.name=norm(r['GuideName']); ch.tvg_name=ch.name; ch.tvg_id=cid; ch.tvg_chno=n; cmap[n]=ch
    xml=ET.tostring(root,encoding='unicode')
    resolved=resolve_channel_xmltv_ids(xml,cmap)
    if resolved!={n:'m3u-'+n for n in cmap}: raise RuntimeError('Native XMLTV resolver did not preserve explicit channel IDs')
    result,count=write_wmc_auto_match_mxf(lineup,cmap,xml,output_path=str(target),vista_mode=bool(backend),epg123_mode=not backend,include_unmatched=True)
    if count!=len(lineup): raise RuntimeError('MXF lineup count differs from live lineup')
    result=pathlib.Path(result)
    summary=validate_mxf(result, lineup, root, OUT/'mxf_audit_v20.csv', epg123_mode=not backend)
    if backend:
        # Do not rewrite native service IDs or call signs into EPG123 IDs.
        summary.update(native_guide_validated=True, guide_backend=backend)
        if backend == 'vista_ehepg':
            from hdhr_proxy.vista_guide import write_vista_guide_xml
            from vista_native import validate_vista_xml
            legacy=OUT/'TH67_AutoMatch_V20.vista.xml'
            unlink_if_exists(legacy)
            write_vista_guide_xml(xml,lineup,cmap,str(legacy))
            validate_vista_xml(legacy,lineup,root)
            summary['vista_xml_sha256']=hashlib.sha256(legacy.read_bytes()).hexdigest()
        return summary
    from mxf_names import apply_names
    registry=BASE/'mxf_service_ids.json'
    if not registry.exists() and (BASE/'auto_epg_state.json').exists():
        state=json.loads((BASE/'auto_epg_state.json').read_text(encoding='utf-8-sig'))
        if state.get('imported_mxf'): raise RuntimeError('Existing EPG import has no service UID registry; restore registry before preparing MXF')
    summary.update(apply_names(result,registry))
    return summary


def validate_mxf(target, lineup, xmltv, audit_path, epg123_mode=True):
    # EPG123 adds a reserved DUMMY service/lineup; check its exact identity and links.
    r=ET.parse(target).getroot()
    def local(e): return e.tag.rsplit('}',1)[-1]
    def kids(e, name): return [x for x in e if local(x)==name]
    services=[x for group in r.iter() if local(group)=='Services' for x in kids(group,'Service')]
    lines=[x for group in r.iter() if local(group)=='Lineups' for x in kids(group,'Lineup')]
    ids={x.get('id'):x for x in services}
    expected={norm(x['ScannedCallSign']):x for x in lineup}
    dummy=[x for x in services if x.get('id')=='s0' and x.get('uid')=='!Service!DUMMY' and x.get('callSign')=='DUMMY' and x.get('name')=='DUMMY Station']
    real=[x for x in services if x not in dummy]
    actual=collections.Counter(x.get('callSign','') for x in real)
    missing=sorted(set(expected)-set(actual)); extra=sorted(set(actual)-set(expected))
    checks=[]
    def record(kind, key, expected_value, actual_value, ok):
        checks.append(dict(check=kind,key=key,expected=expected_value,actual=actual_value,status='ok' if ok else 'FAIL'))
    record('dummy_service','s0',int(epg123_mode),len(dummy),len(dummy)==int(epg123_mode))
    record('service_count','real',len(lineup),len(real),len(real)==len(lineup))
    record('service_id_unique','all',len(services),len(ids),len(ids)==len(services) and all(ids))
    uids=[x.get('uid','') for x in services]
    record('service_uid_unique','all',len(services),len(set(uids)),len(set(uids))==len(services) and all(uids))
    for c in sorted(set(expected)|set(actual)):
        record('callsign',c,int(c in expected),actual[c],actual[c]==int(c in expected))
    dummy_lines=[x for x in lines if x.get('uid')=='!MCLineup!ZZZ-DUMMY-EPG123']
    record('dummy_lineup','ZZZ-DUMMY-EPG123',int(epg123_mode),len(dummy_lines),len(dummy_lines)==int(epg123_mode))
    real_lines=[x for x in lines if x not in dummy_lines]
    record('real_lineups','count','>=1',len(real_lines),bool(real_lines))
    for line in lines:
        chs=[x for group in kids(line,'channels') for x in kids(group,'Channel')]
        lid=line.get('id','')
        if line in dummy_lines:
            ok=len(chs)==1 and all(x.get('service')=='s0' and x.get('matchName')=='DUMMY' and x.get('number')=='-1' and x.get('subNumber')=='0' and x.get('lineup')==lid for x in chs)
            record('dummy_channel',lid,'s0 / DUMMY / -1.0',len(chs),ok)
            continue
        counts=collections.Counter()
        for ch in chs:
            svc=ids.get(ch.get('service')); c=svc.get('callSign','') if svc is not None else ''
            counts[c]+=1; e=expected.get(c)
            if e:
                major,minor=str(int(e['VirtualMajor'])),str(int(e['VirtualMinor']))
                ok=(ch.get('number')==major and ch.get('subNumber')==minor and ch.get('matchName')==f'OC:{major}:{minor}' and ch.get('lineup')==lid and svc.get('name')==norm(e['GuideName']))
                record('channel_link',lid+':'+c,f'{major}.{minor}',f"{ch.get('number')}.{ch.get('subNumber')}",ok)
            else: record('channel_link',lid+':'+c,'known live service',ch.get('service'),False)
        record('lineup_complete',lid,len(expected),len(chs),counts==collections.Counter(expected.keys()))
    # Compare actual schedule timestamps/durations per service, not just counts.
    wanted=collections.defaultdict(collections.Counter)
    for p in xmltv.findall('programme'):
        start,stop=utc_time(p.get('start')),utc_time(p.get('stop'))
        wanted[p.get('channel')][(start,int((stop-start).total_seconds()))]+=1
    programme_ids=[x.get('id') for group in r.iter() if local(group)=='Programs' for x in kids(group,'Program')]
    pids=set(programme_ids)
    record('programme_ids','all',len(programme_ids),len(pids),len(pids)==len(programme_ids) and None not in pids)
    seen=collections.defaultdict(collections.Counter); badrefs=0; entries=0
    for group in r.iter():
        if local(group)!='ScheduleEntries': continue
        sid=group.get('service'); svc=ids.get(sid); c=svc.get('callSign','') if svc is not None else ''
        for p in kids(group,'ScheduleEntry'):
            entries+=1
            try:
                start=parse_iso(p.get('startTime','')).astimezone(dt.timezone.utc)
                dur=int(p.get('duration',''))
                if c not in expected or p.get('program') not in pids or dur<=0: raise ValueError('bad reference')
                seen[c][(start,dur)]+=1
            except (ValueError,TypeError,OverflowError): badrefs+=1
    record('schedule_references','all',0,badrefs,badrefs==0)
    for c,e in expected.items():
        w=wanted['m3u-'+norm(e['GuideNumber'])]; a=seen[c]
        record('schedule_times',c,sum(w.values()),sum(a.values()),w==a)
    write_csv(audit_path,checks)
    failures=[x for x in checks if x['status']=='FAIL']
    if failures: raise RuntimeError('MXF validation failed: %d checks; first: %s %s; see mxf_audit_v20.csv'%(len(failures),failures[0]['check'],failures[0]['key']))
    return dict(mxf_services=len(real),mxf_dummy_services=len(dummy),mxf_real_lineups=len(real_lines),mxf_schedule_entries=entries,mxf_bytes=target.stat().st_size,mxf_sha256=hashlib.sha256(target.read_bytes()).hexdigest())

def main():
    OUT.mkdir(exist_ok=True); target=OUT/'TH67_AutoMatch_V20.mxf'; pending=OUT/'TH67_AutoMatch_V20.pending.mxf'
    # A previous MXF must never be mistaken for this run's output.
    unlink_if_exists(target); unlink_if_exists(pending)
    aligned=OUT/'guide_live_v20.xml'; unlink_if_exists(aligned)
    audit_path=OUT/'mxf_audit_v20.csv'; unlink_if_exists(audit_path)
    summary={'version':20,'utc':dt.datetime.now(dt.timezone.utc).isoformat(),'mce_database_modified':False,'mxf_ready':False}; rows=[]; invalid=[]; rc=1
    try:
        cfg=json.loads((PROXY/'config.json').read_text(encoding='utf-8-sig'))
        sys.path.insert(0,str(PROXY)); os.chdir(PROXY)
        ehome=pathlib.Path(os.environ.get('WINDIR',r'C:\Windows'))/'ehome'
        programdata=pathlib.Path(os.environ.get('ProgramData',r'C:\ProgramData'))/'Microsoft'/'eHome'
        epg=[pathlib.Path(os.environ.get(k,default))/'epg123'/'epg123Client.exe' for k,default in [('ProgramFiles(x86)',r'C:\Program Files (x86)'),('ProgramFiles',r'C:\Program Files')]]
        summary.update(mce_executable=(ehome/'ehshell.exe').is_file(),loadmxf=(ehome/'loadmxf.exe').is_file(),epg123_client_default_path=any(x.is_file() for x in epg),guide_database_file_count=len(list(programdata.glob('mcepg*.db'))))
        with (BASE/'mapping_1959.csv').open(encoding='utf-8-sig',newline='') as f: mapping=list(csv.DictReader(f))
        root=ET.parse(BASE/'guide.xml').getroot(); lineup=fetch_lineup(cfg)
        rebound,rows,a,invalid=rebind(mapping,lineup,root,dt.datetime.now(dt.timezone.utc)); summary.update(a)
        ET.ElementTree(rebound).write(aligned,encoding='utf-8',xml_declaration=True)
        summary.update(generate_mxf(rebound,lineup,pending,backend=vista_backend()))
        if lineup_identity(fetch_lineup(cfg))!=lineup_identity(lineup): raise RuntimeError('Live lineup changed during MXF generation; do not import')
        summary['lineup_identity_sha256']=hashlib.sha256(json.dumps(lineup_identity(lineup),ensure_ascii=False).encode('utf-8')).hexdigest()
        os.replace(pending,target); summary['mxf_ready']=True; rc=0
    except Exception as exc:
        summary['error']=str(exc); summary['traceback']=traceback.format_exc(); traceback.print_exc(); unlink_if_exists(pending)
    finally:
        summary['exit_code']=rc
        (OUT/'summary_v20.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        write_csv(OUT/'channel_audit_v20.csv', rows)
        write_csv(OUT/'invalid_programmes_v20.csv', invalid, ['channel','start','stop','title','reason'])
        tmp=REPORT.with_suffix('.tmp')
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            for name in ('summary_v20.json','channel_audit_v20.csv','invalid_programmes_v20.csv'): z.write(OUT/name,name)
            if audit_path.is_file(): z.write(audit_path,audit_path.name)
            z.writestr('exit_code.txt',str(rc))
        os.replace(tmp,REPORT)
        print(json.dumps(summary,ensure_ascii=False,indent=2)); print('Send report:',REPORT)
    return rc

if __name__=='__main__':
    logging.basicConfig(level=logging.INFO)
    sys.exit(main())
