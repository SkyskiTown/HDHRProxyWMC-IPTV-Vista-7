#!/usr/bin/env python3
import urllib.error, functools, difflib, zipfile, subprocess, argparse, collections, copy, csv, datetime as dt, gzip, json, os, pathlib, re, sys, tempfile, time, unicodedata, urllib.request, xml.etree.ElementTree as ET
from legacy_compat import parse_iso
BASE = pathlib.Path(__file__).resolve().parent
REGIONS = ('CN','HK','TW')
EXTRA_URLS = {
 'HOYPLUS': 'https://raw.githubusercontent.com/litiande03/epg/refs/heads/master/pl.xml.gz',
 'LAOBAI': 'https://laobaiepg.laobaitv.net/guide.xml.gz',
 'FMML': 'https://live.fanmingming.com/e.xml',
 '112114': 'https://epg.112114.xyz/pp.xml',
 'APTV': 'https://epg.aptv.app/pp.xml.gz',
 'CA': 'https://epg.pw/xmltv/epg_CA.xml.gz',
 'GB': 'https://epg.pw/xmltv/epg_GB.xml.gz',
 'JP': 'https://epg.pw/xmltv/epg_JP.xml.gz',
 'SG': 'https://epg.pw/xmltv/epg_SG.xml.gz',
 'PH': 'https://epg.pw/xmltv/epg_PH.xml.gz',
 'US': 'https://epg.pw/xmltv/epg_US.xml.gz',
 'IN': 'https://epg.pw/xmltv/epg_IN.xml.gz',
 'SD_SGG': 'https://raw.githubusercontent.com/sggc/SD-EPG/main/EPG/sggc-desc.xml.gz',
 'SD_SUM': 'https://raw.githubusercontent.com/sumingyd/xml/main/epg.xml.gz',
 'SD_PLS': 'https://raw.githubusercontent.com/plsy1/epg/main/e/seven-days.xml.gz',
 'CCSH': 'https://raw.githubusercontent.com/CCSH/IPTV/refs/heads/main/e.xml.gz',
 'FEIYANG': 'https://epg.v1.mk/fy.xml.gz',
 'ZSDC': 'https://epg.zsdc.eu.org/t.xml.gz',
 'ERW': 'https://e.erw.cc/e.xml.gz',
}


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s or '').split()).casefold()

def rows():
    with (BASE/'mapping_1959.csv').open(encoding='utf-8-sig',newline='') as f:
        data=list(csv.DictReader(f))
    assert len(data)==1959, 'Expected 1959 rows'
    assert len({r['原始频道号'] for r in data})==1959, 'Duplicate channel numbers'
    assert all(r['epg.pw地区'] in REGIONS and r['当前分配的EPG名称'] for r in data)
    return data

def atomic(path, writer):
    fd, name=tempfile.mkstemp(dir=path.parent,prefix=path.name+'.',suffix='.tmp'); os.close(fd)
    try:
        writer(pathlib.Path(name)); os.replace(name,path)
    finally:
        if os.path.exists(name): os.remove(name)

def write_csv(path, data, fields):
    def write(p):
        with p.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(data)
    atomic(path,write)

def get_root(region, source_dir):
    if source_dir:
        p=source_dir/f'epg_{region}.xml.gz'
        if not p.exists(): p=source_dir/f'epg_{region}.xml'
        data=p.read_bytes()
    else:
        for attempt in range(2):
            try:
                req=urllib.request.Request(f'https://epg.pw/xmltv/epg_{region}.xml.gz',headers={'User-Agent':'TH67-XMLTV-Updater/17.0'})
                with urllib.request.urlopen(req,timeout=30) as f: data=f.read(100*1024*1024+1)
                if len(data)>100*1024*1024: raise ValueError('Download exceeds limit')
                break
            except Exception:
                if attempt==1: raise
                time.sleep(1)
    if data[:2]==b'\x1f\x8b':
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as f: data=f.read(300*1024*1024+1)
    if len(data)>300*1024*1024: raise ValueError('XML file too large')
    root=ET.fromstring(data)
    if root.tag!='tv' or not root.findall('channel') or not root.findall('programme'):
        raise ValueError(f'{region}: invalid or empty XMLTV')
    return root

@functools.lru_cache(maxsize=65536)
def timestamp(value):
    # XMLTV timestamp without an explicit zone is UTC per XMLTV specification.
    m=re.fullmatch(r'(\d{14})(?:\s*([+-]\d{4}|Z|UTC))?',value or '')
    if not m: return None
    try: return dt.datetime.strptime(m[1]+' '+(m[2] if m[2] not in (None,'Z','UTC') else '+0000'),'%Y%m%d%H%M%S %z')
    except ValueError: return None


# Use the Windows system Chinese mapping API, without pip or an internet dependency.
# On Linux, uconv is used solely for development/testing.
@functools.lru_cache(maxsize=32768)
def simplified(s):
    if not s or not any('\u3400' <= c <= '\u9fff' for c in s): return s
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        api=ctypes.WinDLL('kernel32',use_last_error=True).LCMapStringEx
        api.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.LPCWSTR,ctypes.c_int,wintypes.LPWSTR,ctypes.c_int,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_longlong]
        api.restype=ctypes.c_int
        # -1 uses null-terminated UTF-16, including supplementary characters correctly.
        size=api('zh-CN',0x02000000,s,-1,None,0,None,None,0)
        if not size: raise ctypes.WinError(ctypes.get_last_error())
        out=ctypes.create_unicode_buffer(size)
        if not api('zh-CN',0x02000000,s,-1,out,size,None,None,0): raise ctypes.WinError(ctypes.get_last_error())
        return out.value
    return _linux_simplify(s)

@functools.lru_cache(maxsize=1)
def _linux_table():
    chars=''.join(chr(i) for i in range(0x3400,0xa000))
    proc=subprocess.run(['uconv','-x','Traditional-Simplified'],input='\n'.join(chars),encoding='utf-8',stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    mapped=proc.stdout.split('\n')
    if len(mapped)!=len(chars): raise RuntimeError('Chinese conversion table length mismatch')
    return {ord(a):b for a,b in zip(chars,mapped) if a!=b}

def _linux_simplify(s): return s.translate(_linux_table())

@functools.lru_cache(maxsize=32768)
def loose(s):
    # Preserve numbers, +, language, region, SD/HD etc. Only remove spacing and hyphens.
    return re.sub(r'[\s\-‐‑‒–—]+','',norm(simplified(s or '')))

# Narrow, explicit name variants only. Never remove arbitrary qualifiers or use a fuzzy hit as a match.
ALIASES={
 'CCTV-16 奥林匹克': ('CCTV-16','CCTV17','CCTV-16 奥运','CCTV-16 奥林匹克频道'),
 'CCTV-17 农业农村': ('CCTV-17','CCTV17','CCTV-17 农业农村频道'),
 'CGTN英语': ('CGTN English','CGTN 英语','CGTN英语频道'),
 '凤凰香港台': ('凤凰卫视香港台','鳳凰衛視香港台','凤凰香港'),
 'HOY 76': ('HOY 76台','HOY國際財經台','香港國際財經台','HOY International Business Channel'),
 'HOY 77': ('HOY 77台','HOY TV','香港开电视','香港開電視'),
 'HOY 78': ('HOY 78台','HOY资讯台','HOY資訊台','HOY Infotainment Channel'),
 '广东珠江': ('广东珠江台','珠江频道'),
 '广东体育': ('广东体育频道',),
 '上海第一财经': ('第一财经',),
 '江苏体育休闲': ('江苏休闲体育',),
 '北京体育休闲': ('BRTV体育休闲',),
}
ALIASES={loose(k):tuple(loose(x) for x in v) for k,v in ALIASES.items()}

def read_records(path):
    if not path.exists(): return []
    with path.open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def load_prior(out):
    prior={}
    for path in (BASE/'initial_matches.csv',out/'published_matches.csv'):
        for r in read_records(path):
            if r.get('source_xmltv_id') and int(r.get('programme_count') or 0)>0:
                # Only stable identities; do not lock one-active-of-many or provisional cross-region results.
                if path.name=='published_matches.csv' and r.get('status') not in ('override','prior_id','website_id_and_name','exact_name','normalized_name','alias_name','equivalent_schedule'):
                    continue
                prior[r['channel_number']]=r
    return prior

def schedule(entries):
    # Compare a common schedule window; allow minor clock differences of up to 2 min.
    return sorted(set((timestamp(p.get('start')), norm(p.findtext('title'))) for p in entries if timestamp(p.get('start')) and p.findtext('title')))

def compare(a,b):
    if not a or not b: return 0,0,0,False
    lo=max(a[0][0],b[0][0]); hi=min(a[-1][0],b[-1][0]); pad=dt.timedelta(minutes=2)
    aa=[(t,loose(title)) for t,title in a if lo-pad<=t<=hi+pad]; bb=[(t,loose(title)) for t,title in b if lo-pad<=t<=hi+pad]
    # Require agreement on at least three distinct time slots and 90% of both overlapping schedules.
    j=0; match=0
    for t,title in aa:
        while j<len(bb) and bb[j][0]<t-pad: j+=1
        k=j
        while k<len(bb) and bb[k][0]<=t+pad:
            if title==bb[k][1]: match+=1; j=k+1; break
            k+=1
    return match,len(aa),len(bb),bool(match>=3 and match>=0.9*max(len(aa),len(bb)))

def extra_targets(target):
    # Explicit feed geography only. Generic ESPN/HBO/Eurosport are not inferred.
    t=loose(target).replace('_','')
    if re.fullmatch(r'tsn[1-5]',t): return {'CA'}, {t}
    if t.startswith('skysports') or t.startswith('sky'):
        if t.startswith('skysports'): tail=t[9:]
        else: tail=t[3:]
        if tail in ('mix','cricket','mainevent','premierleague','racing','sports+','tennis','golf','action','f1','football','news','sport+','plus'):
            return {'GB'}, {loose('Sky Sports '+tail),loose('Sky '+tail), 'skysports'+tail}
    m=re.fullmatch(r'tntsports([1-4])',t)
    if m: return {'GB'},{t}
    m=re.fullmatch(r'jsports([1-4])',t)
    if m: return {'JP'},{t}
    m=re.fullmatch(r'hub(sports|premier)([1-3])',t)
    if m: return {'SG'},{t, 'hub'+m[1]+'channel'+m[2]}
    if t=='nbatvphilippines': return {'PH'},{t,'nbatv'}
    m=re.fullmatch(r'sonysports([1-3])',t)
    if m: return {'IN'},{t,'sonysportsten'+m[1]}
    if t=='espnu':return {'US'},{t}
    if t in ('espn','espn2','espn4','hbo','golfchannel','nba','eurosport1','eurosport2','欧洲体育1','欧洲体育2','spotv1','spotv2','beinsportsxtra','fightsports','ufc','wwe','dazn体育'): return set(),set()
    # Extra sources only use exact names or narrowly defined aliases.
    if t in ('hoy76','hoy77','hoy78'):
        return {'112114','APTV','HOYPLUS'}, {loose(target), *ALIASES.get(loose(target),())}
    names={loose(target), *ALIASES.get(loose(target),())}
    codes={'112114','APTV'}
    if len(t)>=4 and all('\u3400' <= ch <= '\u9fff' or ch.isdigit() for ch in t):
        codes.update(('LAOBAI','FMML'))
    return codes,names

def decode_extra(raw):
    if len(raw)>80*1024*1024: raise ValueError('download exceeds size limit')
    if raw[:2]==b'\x1f\x8b':
        import io
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f: raw=f.read(300*1024*1024+1)
    if len(raw)>300*1024*1024: raise ValueError('XML file too large')
    root=ET.fromstring(raw)
    if root.tag!='tv' or not root.findall('channel') or not root.findall('programme'): raise ValueError('invalid XMLTV')
    return root


def extra_root(code,source_dir):
    if source_dir:
        p=source_dir/f'epg_{code}.xml.gz'
        if not p.exists(): p=source_dir/f'epg_{code}.xml'
        return decode_extra(p.read_bytes())
    urls=[EXTRA_URLS[code]]
    if code=='FEIYANG': urls=['https://epg.v1.mk/fy.xml', EXTRA_URLS[code]]
    if code=='ERW': urls.append('https://e.erw.cc/e.xml')
    attempts=1 if len(urls)>1 else 2
    last=None
    for url in urls:
        for attempt in range(attempts):
            try:
                req=urllib.request.Request(url,headers={'User-Agent':'TH67-XMLTV-Updater/17.0','Accept-Encoding':'identity'})
                with urllib.request.urlopen(req,timeout=30) as f:
                    raw=f.read(80*1024*1024+1)
                    size=f.headers.get('Content-Length')
                    if size and len(raw)!=int(size): raise ValueError('incomplete HTTP body')
                root=decode_extra(raw)  # include decompression, CRC and XML validation in retry
                print(f'Optional {code}: validated {url}',flush=True)
                return root
            except Exception as exc:
                last=exc
                print(f'Optional {code}: {url} attempt {attempt+1}/{attempts}: {exc}',flush=True)
                if isinstance(exc,urllib.error.HTTPError) and exc.code in (401,403,404,410): break
                if attempt+1<attempts: time.sleep(1)
    raise last or ValueError('no usable XMLTV URL')

# Scope: epg.pw CN/HK/TW. V7 anchors verify CN/HK; TW is based on published mirror policy.
# Set a region to "preserve" in timezone_policy.json to opt out.
def zone_policy(root, region, configured):
    policy=configured.get(region,'preserve')
    if policy not in ('preserve','local_clock_0800'): raise ValueError('Invalid time policy: '+region)
    evidence=collections.Counter(); days=collections.defaultdict(set)
    # Detect a provider-side repair for CCTV-1/TVB Jade before applying our own.
    for p in root.findall('programme'):
        if (region,p.get('channel')) not in (('CN','545932'),('HK','368366')):continue
        title=loose(p.findtext('title','')); raw=p.get('start','')
        if region=='CN' and p.get('channel')=='545932' and title=='新闻联播': expected='1900'; utc='1100'
        elif region=='HK' and p.get('channel')=='368366' and title.startswith('六点半新闻报道'): expected='1830'; utc='1030'
        else: continue
        m=re.fullmatch(r'(\d{14})\s*([+-]\d{4})',raw)
        if not m: continue
        hhmm=m[1][8:12]; offset=m[2]; kind=None
        if offset=='+0000' and hhmm==expected:kind='mislabelled_local'
        elif (offset=='+0000' and hhmm==utc) or (offset=='+0800' and hhmm==expected):kind='already_correct'
        if kind: evidence[kind]+=1; days[kind].add(m[1][:8])
    if policy=='local_clock_0800' and evidence['already_correct']:
        # Mixed evidence is not safe to fix as a whole; stop rather than silently publish.
        if evidence['mislabelled_local']:raise ValueError(region+': mixed timezone anchor evidence; previous guide unchanged')
        policy='preserve'
    return policy,dict(evidence)

def normalize_zone(p,policy):
    if policy!='local_clock_0800':return False
    changed=False
    for attr in ('start','stop','pdc-start','vps-start'):
        value=p.get(attr,'')
        if re.fullmatch(r'\d{14}\s*\+0000',value) and timestamp(value):
            p.set(attr,value[:14]+' +0800');changed=True
    return changed

def has_future(p,now):
    start=timestamp(p.get('start'));stop=timestamp(p.get('stop'))
    return bool(start and (stop or start+dt.timedelta(hours=2))>now)

def previous_guide(out, now):
    path=out/'guide.xml'; ids=set(); fresh=collections.defaultdict(list)
    if path.exists():
        root=ET.parse(path).getroot()
        if root.tag!='tv': raise ValueError('Previous guide is not XMLTV')
        for p in root.findall('programme'):
            cid=p.get('channel'); start=timestamp(p.get('start')); stop=timestamp(p.get('stop'))
            if cid: ids.add(cid)
            if cid and start and stop and stop>start and stop>now and start<now+dt.timedelta(days=14) and p.findtext('title'):
                fresh[cid].append(p)
    return ids,fresh


def recover_previous(n, target, region, fixed, old_matches, old_fresh, preferences, overrides):
    # Never attach old listings to a changed manually assigned identity.
    prev=old_matches.get(n,{})
    if prev.get('assigned_name')!=target or prev.get('region')!=region or prev.get('output_xmltv_id')!=fixed:
        return None,[]
    key=(prev.get('source_region'),prev.get('source_xmltv_id'))
    if not all(key): return None,[]
    if n in overrides:
        reg,sid=overrides[n]
        if key!=(reg or region,sid): return None,[]
    # A fixed preference is not a manual override. Keep the still-valid schedule actually published for this unchanged channel identity.
    return key, old_fresh.get(fixed,[])


def main():
    if len(sys.argv)==4 and sys.argv[1]=='--fetch-source':
        code=sys.argv[2]; stage=pathlib.Path(sys.argv[3])
        if code not in REGIONS and code not in EXTRA_URLS: raise ValueError('Unknown EPG source')
        root=get_root(code,None) if code in REGIONS else extra_root(code,None)
        target=stage/f'epg_{code}.xml'; tmp=target.with_suffix('.tmp')
        ET.ElementTree(root).write(tmp,encoding='utf-8',xml_declaration=True)
        os.replace(tmp,target); return
    with tempfile.TemporaryDirectory(prefix='hdhr-epg-download-') as stage:
        run(pathlib.Path(stage))


def run(stage):
    ap=argparse.ArgumentParser(); ap.add_argument('--source-dir',type=pathlib.Path); ap.add_argument('--output-dir',type=pathlib.Path,default=BASE); ap.add_argument('--allow-drop',action='store_true'); ap.add_argument('--as-of',help='UTC ISO test time; only with --source-dir'); args=ap.parse_args()
    if args.as_of and not args.source_dir: ap.error('--as-of requires --source-dir')
    out=args.output_dir.resolve(); out.mkdir(parents=True,exist_ok=True)
    data=rows(); now=parse_iso(args.as_of) if args.as_of else dt.datetime.now(dt.timezone.utc); prior=load_prior(out)
    overrides={}
    for r in read_records(BASE/'id_overrides.csv'):
        n=r['channel_number'].strip(); sid=r['source_xmltv_id'].strip(); reg=r.get('source_region','').strip().upper()
        if not n: continue
        if n in overrides or not sid or (reg and reg not in (*REGIONS,*EXTRA_URLS)): raise ValueError('Invalid override: '+n)
        overrides[n]=(reg,sid)
    if set(overrides)-{r['原始频道号'] for r in data}: raise ValueError('Unknown override channel')
    preferences={r['channel_number']:r for r in read_records(BASE/'source_preferences.csv')}
    verified_backups=json.loads((BASE/'verified_backups.json').read_text(encoding='utf-8'))
    old_ids,old_fresh=previous_guide(out,now)
    old_matches={r['channel_number']:r for r in read_records(out/'published_matches.csv')}
    fallback_rows=[]
    sd_targets=json.loads((BASE/'shandong_targets.json').read_text(encoding='utf-8'))
    sd_codes={'SD_SGG','SD_SUM','SD_PLS'}
    supplement_targets=json.loads((BASE/'supplement_targets.json').read_text(encoding='utf-8'))
    supplement_codes={'CCSH','FEIYANG','ZSDC','ERW','HOYPLUS','LAOBAI','FMML','112114'}
    new_codes={'CCSH','FEIYANG','ZSDC','ERW'}
    short_targets=json.loads((BASE/'short_targets.json').read_text(encoding='utf-8'))
    short_codes=supplement_codes | sd_codes
    short_audit=[]
    comparison_history=collections.defaultdict(list)
    history_names={loose(x) for x in short_targets.values()}
    for n in short_targets:
        history_names.update(loose(x) for x in preferences.get(n,{}).get('expected_display_names','').split(' | ') if x)
    history_cutoff=now-dt.timedelta(hours=48)
    placeholders={'普通节目','精彩节目','暂无节目','暂无节目单','节目待定','待定','节目预告','全天节目','全天播出','电视节目','节目','无节目','未知节目','直播中','请以实际播出为准','no information','no programming','to be announced','tba'}
    config=json.loads((BASE/'timezone_policy.json').read_text(encoding='utf-8'))
    time_diagnostics={}; raw_times={}
    channels={}; programmes=collections.defaultdict(list); exact=collections.defaultdict(set); normalized=collections.defaultdict(set)
    wanted=collections.defaultdict(set)
    for row in data:
        code_set,names=extra_targets(row['当前分配的EPG名称'])
        for code in code_set: wanted[code].update(names)
    for code in sd_codes: wanted[code].update(loose(name) for name in sd_targets.values())
    for code in supplement_codes:
        wanted[code].update(loose(a) for t in supplement_targets.values() for a in t['aliases'])
    for code in short_codes:
        wanted[code].update(loose(name) for name in short_targets.values())
    # Explicit reviewed replacement can also fall back to the old source.
    wanted['112114'].add(loose('广东新闻'))
    preferred_extra=collections.defaultdict(set)
    for p in preferences.values():
        if p['source_region'] in EXTRA_URLS: preferred_extra[p['source_region']].add(p['source_xmltv_id'])
    for p in verified_backups.values():
        if p['source_region'] in EXTRA_URLS: preferred_extra[p['source_region']].add(p['source_xmltv_id'])
    for reg,sid in overrides.values():
        if reg in EXTRA_URLS: preferred_extra[reg].add(sid)
    selected_codes=[code for code in EXTRA_URLS if code in wanted or code in preferred_extra]
    failures={}
    if not args.source_dir:
        from download_sources import fetch_all, HEALTH_NAME
        print('Concurrent EPG downloads: up to 3 sources; network phase limit 360s',flush=True)
        failures=fetch_all(REGIONS,selected_codes,stage,out/HEALTH_NAME,pathlib.Path(__file__).resolve())
        print('Downloads finished; processing XMLTV in original source order',flush=True)
    for region in REGIONS:
        root=get_root(region,args.source_dir) if args.source_dir else ET.parse(stage/f'epg_{region}.xml').getroot(); current=0
        policy, anchors=zone_policy(root,region,config)
        changed=0; fresh=0
        for ch in root.findall('channel'):
            sid=ch.get('id','').strip()
            if not sid: continue
            key=(region,sid); names=channels.setdefault(key,set())
            for name in ch.findall('display-name'):
                raw=(name.text or '').strip()
                if raw:
                    names.add(raw); exact[norm(raw)].add(key); normalized[loose(raw)].add(key)
        for p in root.findall('programme'):
            key=(region,p.get('channel','')); original=(p.get('start',''),p.get('stop',''))
            corrected=normalize_zone(p,policy); changed+=int(corrected)
            start=timestamp(p.get('start')); stop=timestamp(p.get('stop'))
            if (key in channels and start and stop and start<stop and stop>history_cutoff and start<now+dt.timedelta(days=14) and p.findtext('title') and loose(p.findtext('title')) not in placeholders and any(loose(x) in history_names for x in channels[key])):
                comparison_history[key].append(p)
            # Retain the eight-hour historical window ONLY for shifted records, to avoid
            # discarding the old channel identity during transition. Report freshness separately.
            cutoff=now-dt.timedelta(hours=8 if corrected else 0)
            if key in channels and start and (stop or start+dt.timedelta(hours=2))>cutoff and start<now+dt.timedelta(days=14) and p.findtext('title'):
                programmes[key].append(p); current+=1; fresh+=int(has_future(p,now))
                if corrected:raw_times[id(p)]=original
        if not current or not fresh: raise ValueError(f'{region}: no current/future listings; previous guide unchanged')
        time_diagnostics[region]={'policy':policy,'anchor_evidence':anchors,'corrected_input_records':changed,'retained_records':current,'current_future_records':fresh}
        print(f'{region}: {sum(k[0]==region for k in channels)} channels; {current} programmes ({fresh} current/future); timezone {policy}, {changed} corrected; anchors {anchors}')
    extra_index=collections.defaultdict(set); extra_catalog=[]; extra_results={}; extra_keys=set()
    for code in EXTRA_URLS:
        if code not in wanted and code not in preferred_extra: continue
        try:
            if code in failures: raise ValueError(failures[code])
            root=extra_root(code,args.source_dir) if args.source_dir else ET.parse(stage/f'epg_{code}.xml').getroot(); names_by_id={}; counts=collections.Counter(); starts={}; ends={}; keep=set()
            for ch in root.findall('channel'):
                sid=(ch.get('id') or '').strip(); names={(n.text or '').strip() for n in ch.findall('display-name') if (n.text or '').strip()}
                if sid and names: names_by_id.setdefault(sid,set()).update(names)
            for sid,names in names_by_id.items():
                normalized_names={loose(n) for n in names}; key=(code,sid)
                if sid in preferred_extra[code] or normalized_names & wanted[code]:
                    keep.add(sid); extra_keys.add(key); channels[key]=names
                    for n in normalized_names: extra_index[(code,n)].add(key)
            for prog in root.findall('programme'):
                sid=prog.get('channel',''); start=timestamp(prog.get('start')); stop=timestamp(prog.get('stop'))
                if sid not in names_by_id or not start or start>=now+dt.timedelta(days=14) or not prog.findtext('title'):continue
                if sid in keep and stop and start<stop and stop>history_cutoff and loose(prog.findtext('title')) not in placeholders and any(loose(x) in history_names for x in names_by_id[sid]):
                    comparison_history[(code,sid)].append(prog)
                if (stop or start+dt.timedelta(hours=2))<=now:continue
                if code in sd_codes and (not stop or stop<=start or loose(prog.findtext('title','')) in {'普通节目','精彩节目','暂无节目','暂无节目单','节目待定','待定','节目预告','全天节目','全天播出','电视节目','节目','无节目','未知节目','直播中','请以实际播出为准'}): continue
                if code in new_codes and (not stop or stop<=start or not re.search(r'\s[+-]\d{4}$',prog.get('start','')) or not re.search(r'\s[+-]\d{4}$',prog.get('stop','')) or loose(prog.findtext('title','')) in placeholders): continue
                counts[sid]+=1
                if sid not in starts or start<starts[sid][0]:starts[sid]=(start,prog.get('start'))
                if sid not in ends or start>ends[sid][0]:ends[sid]=(start,prog.get('start'))
                if sid in keep: programmes[(code,sid)].append(prog)
            for sid,names in sorted(names_by_id.items()):extra_catalog.append(dict(region=code,source_xmltv_id=sid,display_names=' | '.join(sorted(names)),programme_count=counts[sid],first_start=starts.get(sid,(None,''))[1],last_start=ends.get(sid,(None,''))[1]))
            if not sum(counts.values()): raise ValueError('no current listings')
            extra_results[code]={'status':'ok','channels':len(names_by_id),'programmes':sum(counts.values())}
            print(f'Optional {code}: {len(names_by_id)} channels; {sum(counts.values())} programmes')
            del root
        except Exception as exc:
            extra_results[code]={'status':'failed','error':str(exc)}
            print(f'Optional {code} failed: {exc}; continuing with primary sources')
            for k in [k for k in extra_keys if k[0]==code]: programmes.pop(k,None); comparison_history.pop(k,None); channels.pop(k,None);extra_keys.discard(k)
            for k in [k for k in extra_index if k[0]==code]:extra_index.pop(k,None)
            extra_catalog=[x for x in extra_catalog if x['region']!=code]
    # Stable ordering and de-duplicate programme records before counting/selection.
    for k,pp in programmes.items():
        unique={}
        for p in pp: unique.setdefault((p.get('start'),p.get('stop'),p.findtext('title')),p)
        programmes[k]=sorted(unique.values(),key=lambda p: timestamp(p.get('start')))
    # A source with historical records only cannot win selection.
    for key,items in programmes.items():
        if items and not any(has_future(p,now) for p in items): programmes[key]=[]
    @functools.lru_cache(maxsize=None)
    def sched(k): return schedule(programmes[k])
    @functools.lru_cache(maxsize=None)
    def cmp(a,b): return compare(sched(a),sched(b))
    def describe(k): return f'{k[0]}:{k[1]} ({len(programmes[k])})'
    def select(candidates):
        active=sorted(k for k in candidates if programmes[k]); comparisons=[]
        if not candidates: return None,'name_not_found',comparisons
        if not active: return None,'no_current_programmes',comparisons
        if len(active)==1: return active[0], 'one_active_candidate' if len(candidates)>1 else 'unique', comparisons
        all_equal=True
        for i,a in enumerate(active):
            for b in active[i+1:]:
                m,x,y,ok=cmp(a,b); comparisons.append(f'{a[0]}:{a[1]}~{b[0]}:{b[1]}={m}/{x}/{y}'+(' OK' if ok else ' conflict'))
                all_equal=all_equal and ok
        if all_equal:
            # Prefer more listing records, then a stable key; equivalent on the tested overlap only.
            return sorted(active,key=lambda k:(-len(programmes[k]),k))[0],'equivalent_schedule',comparisons
        return None,'ambiguous_name',comparisons
    result=ET.Element('tv',{'generator-info-name':'TH67 fixed EPG mapping V17'}); report=[]; selected=[]
    catalog=[]
    for k,names in sorted(channels.items()):
        if k in extra_keys: continue
        pp=programmes[k]
        catalog.append(dict(region=k[0],source_xmltv_id=k[1],display_names=' | '.join(sorted(names)),programme_count=len(pp),first_start=pp[0].get('start','') if pp else '',last_start=pp[-1].get('start','') if pp else ''))
    catalog.extend(extra_catalog)
    # Fuzzy suggestions are diagnostics only, never used for publishing programmes.
    name_keys=sorted(normalized)
    @functools.lru_cache(maxsize=4096)
    def suggestions(target):
        if len(target)<3: return ''
        similar=difflib.get_close_matches(target,name_keys,n=4,cutoff=.72)
        return ' | '.join(f'{s}: '+', '.join(describe(k) for k in sorted(normalized[s])[:5]) for s in similar)
    for r in data:
        n=r['原始频道号']; name=r['原频道名称']; region=r['epg.pw地区']; target=r['当前分配的EPG名称']; fixed='m3u-'+n
        literal=set(exact.get(norm(target),())); simple=set(normalized.get(loose(target),())); ali=set()
        for a in ALIASES.get(loose(target),()): ali.update(normalized.get(a,()))
        all_candidates=literal|simple|ali; local={k for k in all_candidates if k[0]==region}; chosen=None; status=''; evidence=[]; method=''; considered=set()
        manual=overrides.get(n) or (('',r['XMLTV_channel_id(待实测)'].strip()) if r['XMLTV_channel_id(待实测)'].strip() else None)
        if manual:
            reg,sid=manual; k=(reg or region,sid); considered={k}
            if k in channels and programmes[k]: chosen=k; status='override'; method='manual ID'
            else: status='no_current_programmes' if k in channels else 'override_id_missing'
        else:
            # V17 policies are explicit source preferences; manual overrides above always win.
            # Require the same assigned target, region and source identity as the reviewed V2 catalog.
            pref=preferences.get(n,{})
            pk=(pref.get('source_region',''),pref.get('source_xmltv_id',''))
            expected={norm(x) for x in pref.get('expected_display_names','').split(' | ') if x}
            if pref.get('assigned_name')==target and pref.get('region')==region and pk in channels and programmes[pk] and expected & {norm(x) for x in channels[pk]}:
                chosen=pk; considered={pk}; status='v17_prior_source' if 'successful source' in pref['reason'] else 'v17_preferred_source'; method=pref['reason']
            # A verified longer schedule may fall back to its previously confirmed source.
            backup=verified_backups.get(n,{})
            bk=(backup.get('source_region',''),backup.get('source_xmltv_id',''))
            bn={norm(x) for x in backup.get('expected_display_names','').split(' | ') if x}
            # Backup must retain its independently reviewed source ID and display name.
            # Never use malformed, placeholder or fully expired listings as evidence of availability.
            backup_fresh = [p for p in programmes.get(bk,()) if timestamp(p.get('start')) and timestamp(p.get('stop')) and timestamp(p.get('start')) < timestamp(p.get('stop')) and has_future(p,now) and loose(p.findtext('title','')) not in placeholders]
            if not chosen and backup.get('assigned_name')==target and backup.get('region')==region and bk in channels and backup_fresh and bn & {norm(x) for x in channels[bk]}:
                chosen=bk; considered={bk}; status='v17_verified_backup'; method=backup.get('reason','Previously verified backup source')
            # Recover a preferred source with expired listings only if historical programmes independently agree with a current exact-name alternative.
            if not chosen and short_targets.get(n)==target and pref.get('assigned_name')==target and pref.get('region')==region and pk in channels and expected & {norm(x) for x in channels[pk]} and comparison_history[pk]:
                alternatives={k for k in normalized.get(loose(target),()) if k[0]==region}
                for code in short_codes: alternatives.update(extra_index.get((code,loose(target)),()))
                approved=[]
                for k in sorted(alternatives-{pk}):
                    current=[p for p in programmes[k] if timestamp(p.get('start')) and timestamp(p.get('stop')) and timestamp(p.get('stop'))>timestamp(p.get('start')) and has_future(p,now) and loose(p.findtext('title','')) not in placeholders]
                    end=max((timestamp(p.get('stop')) for p in current),default=now)
                    if end<now+dt.timedelta(hours=12) or not any(timestamp(p.get('start'))<=now<timestamp(p.get('stop')) for p in current):continue
                    m,x,y,ok=compare(schedule(comparison_history[pk]),schedule(comparison_history[k]+current))
                    if ok: approved.append((end,len(current),k))
                    short_audit.append(dict(channel_number=n,assigned_name=target,original_region=pk[0],original_id=pk[1],candidate_region=k[0],candidate_id=k[1],original_last_stop=max(timestamp(p.get('stop')) for p in comparison_history[pk]).isoformat(),candidate_last_stop=end.isoformat(),matching_slots=m,original_overlap=x,candidate_overlap=y,qualified=ok,selected=False))
                if approved:
                    chosen=max(approved)[2]; considered={chosen}; status='v17_verified_expired_recovery'; method='Expired preferred source, exact name and historical >=90% agreement, candidate covers now and >=12h'
                    for a in short_audit:
                        if a['channel_number']==n and (a['candidate_region'],a['candidate_id'])==chosen: a['selected']=True
            # If a previously published ID still agrees with the manually assigned name and region, preserve it.
            prev=prior.get(n,{})
            pk=(prev.get('source_region') or prev.get('region',''),prev.get('source_xmltv_id',''))
            if not chosen and prev.get('assigned_name')==target and prev.get('region')==region and pk in local and programmes[pk]:
                chosen=pk; status='prior_id'; method='prior same-region ID still name-valid'; considered=local
            # Site ID is not inherently XMLTV ID: only use it when actually present in the regional XMLTV AND the name matches.
            if not chosen:
                site=r.get('epg.pw网站频道ID','').strip(); site=re.sub(r'\.0$','',site); sk=(region,site)
                if site and sk in local and programmes[sk]: chosen=sk; status='website_id_and_name'; method='site ID corroborated by XMLTV name and listings'; considered=local
            if not chosen:
                # Strongest matching tier first; do not let a looser alias override a viable exact regional result.
                tiers=[('exact_name',literal & local),('normalized_name',simple & local),('alias_name',ali & local)]
                if not any(programmes[k] for k in local):
                    # Exact-name cross-region fallback only (including conservative simplified normalization).
                    # Never choose cross-region when an active same-region candidate is ambiguous.
                    tiers += [('cross_region_exact',literal-local),('cross_region_normalized',simple-local)]
                status='no_current_programmes' if all_candidates else 'name_not_found'; considered=all_candidates
                for tier,cands in tiers:
                    if not any(programmes[k] for k in cands): continue
                    # Consider all name-equivalent candidates in the same geography for ambiguity,
                    # unless the exact tier has an active candidate and alternate aliases are merely broader.
                    if tier in ('exact_name','normalized_name'): cands=(literal|simple)&local
                    elif tier.startswith('cross_region'): cands=(literal|simple)-local
                    chosen,decision,evidence=select(cands); considered=cands; method=tier
                    status=tier if decision=='unique' else decision
                    if tier.startswith('cross_region') and chosen: status=tier+'_'+decision if decision!='unique' else tier
                    break
        # Only fill missing data; never replace an existing successful primary selection.
        # A manual override and an unresolved primary ambiguity remain authoritative.
        if not chosen and not manual and status in ('name_not_found','no_current_programmes'):
            codes, extra_names=extra_targets(target); ec=set()
            for code in codes:
                for alias in extra_names:ec.update(extra_index.get((code,alias),()))
            all_candidates.update(ec)
            if any(programmes[k] for k in ec):
                ek, decision, comparison=select(ec); considered=ec; evidence=comparison; method='V17 supplemental exact or explicit alias; region policy'
                if ek:chosen=ek; status='v17_supplemental'
                else:status='supplemental_ambiguous'
        # Only missing Shandong rows from the V8 report may use these new sources.
        if not chosen and not manual and status in ('name_not_found','no_current_programmes') and sd_targets.get(n)==target and region=='CN':
            sc=set()
            for code in sd_codes: sc.update(extra_index.get((code,loose(target)),()))
            all_candidates.update(sc)
            viable={k for k in sc if len({loose(p.findtext('title','')) for p in programmes[k] if has_future(p,now)})>=2}
            if viable:
                # Different providers may have genuinely different schedules; do not guess.
                chosen, decision, evidence=select(viable); considered=viable; method='V17 Shandong exact-name supplement'
                status='v17_shandong_supplemental' if chosen else 'supplemental_ambiguous'
            elif sc:
                considered=sc; status='no_current_programmes'; method='V17 Shandong source empty or insufficient distinct listings'
        # V17: search only preselected, still-missing named broadcasters, never override an established match.
        target_spec=supplement_targets.get(n,{})
        if not chosen and not manual and status in ('name_not_found','no_current_programmes') and target_spec.get('name')==target and target_spec.get('region')==region:
            sc=set()
            for code in supplement_codes:
                for alias in target_spec['aliases']: sc.update(extra_index.get((code,loose(alias)),()))
            all_candidates.update(sc)
            viable={k for k in sc if len({loose(p.findtext('title','')) for p in programmes[k] if timestamp(p.get('stop')) and timestamp(p.get('start')) and timestamp(p.get('stop'))>timestamp(p.get('start')) and has_future(p,now) and loose(p.findtext('title','')) not in placeholders})>=2}
            if viable:
                chosen,decision,evidence=select(viable); considered=viable; method='V17 named-broadcaster exact or explicit alias supplement'
                status='v17_named_supplement' if chosen else 'supplemental_ambiguous'
            elif sc:
                considered=sc; status='no_current_programmes'; method='V17 insufficient current non-placeholder listings'
        # Reviewed same-broadcaster backup only; no generic geographical guessing.
        if not chosen and not manual and n in ('27.32','27.47') and target=='广东新闻' and region=='CN':
            backup=('112114','广东新闻')
            if backup in channels and loose(target) in {loose(x) for x in channels[backup]} and programmes[backup]:
                chosen=backup; considered={backup}; status='v17_reviewed_backup'; method='Reviewed Guangdong News backup'
        # Improve short guides only when the actual overlapping schedule agrees.
        # Do not change explicit manual overrides or infer identity from a similar name.
        if chosen and not manual and short_targets.get(n)==target and region=='CN':
            def usable(k):
                return [p for p in programmes[k] if timestamp(p.get('start')) and timestamp(p.get('stop')) and timestamp(p.get('stop'))>timestamp(p.get('start')) and has_future(p,now) and loose(p.findtext('title','')) not in placeholders]
            def end_of(items):
                return max((timestamp(p.get('stop')) for p in items), default=now)
            original=chosen; old=usable(original); old_end=end_of(old)
            if old_end<now+dt.timedelta(hours=24):
                alternatives={k for k in normalized.get(loose(target),()) if k[0]=='CN'}
                for code in short_codes: alternatives.update(extra_index.get((code,loose(target)),()))
                alternatives.discard(original); approved=[]; attempts=[]
                for k in sorted(alternatives):
                    candidate=usable(k); end=end_of(candidate)
                    if end<old_end+dt.timedelta(hours=12):continue
                    # Past data is comparison evidence only, never published from this cache.
                    m,x,y,ok=compare(schedule(comparison_history[original]+old),schedule(comparison_history[k]+candidate))
                    # Ensure actual usable interval overlaps now or the current schedule;
                    # a later isolated programme is not enough to qualify.
                    overlap=bool(old and candidate and min(timestamp(p.get('start')) for p in candidate)<=old_end)
                    # Avoid switching to a guide that starts after the old guide's next programme.
                    no_initial_gap=bool(old and candidate and min(timestamp(p.get('start')) for p in candidate)<=max(now,min(timestamp(p.get('start')) for p in old))+dt.timedelta(minutes=2))
                    qualified=ok and overlap and no_initial_gap
                    attempts.append((k,end,m,x,y,qualified))
                    if qualified:approved.append((end,len(candidate),k))
                if approved:
                    chosen=max(approved)[2]; considered.add(chosen); status='v17_verified_longer_schedule'; method='Exact name, 48h historical evidence and >=3 overlapping slots with >=90% agreement; >=12h longer'
                for k,end,m,x,y,ok in attempts:
                    short_audit.append(dict(channel_number=n,assigned_name=target,original_region=original[0],original_id=original[1],candidate_region=k[0],candidate_id=k[1],original_last_stop=old_end.isoformat(),candidate_last_stop=end.isoformat(),matching_slots=m,original_overlap=x,candidate_overlap=y,qualified=ok,selected=chosen==k))
        if chosen: all_candidates.add(chosen)
        listing=programmes[chosen] if chosen else []
        if status in ('v17_named_supplement','v17_verified_backup'):
            listing=[p for p in listing if timestamp(p.get('stop')) and timestamp(p.get('start')) and timestamp(p.get('stop'))>timestamp(p.get('start')) and has_future(p,now) and loose(p.findtext('title','')) not in placeholders]
        # Recover only unexpired, previously published records for this exact mapping.
        # If the preferred source is down, keep its still-valid listings rather than
        # silently switch to a potentially different region's feed.
        pk=(preferences.get(n,{}).get('source_region'),preferences.get(n,{}).get('source_xmltv_id'))
        failed_preferred=pk[0] in extra_results and extra_results[pk[0]]['status']!='ok'
        if not listing or (failed_preferred and chosen!=pk and not manual):
            old_key,old_listing=recover_previous(n,target,region,fixed,old_matches,old_fresh,preferences,{**overrides,**({n:manual} if manual else {})})
            if old_listing:
                chosen=old_key; listing=old_listing; all_candidates.add(chosen)
                status='v17_cached_previous'; method='Unexpired previously published listings; original source unavailable or no fresh match'
                fallback_rows.append(dict(channel_number=n,assigned_name=target,source_region=chosen[0],source_xmltv_id=chosen[1],programme_count=len(listing),last_stop=max(timestamp(p.get('stop')) for p in listing).isoformat()))

        ch=ET.SubElement(result,'channel',{'id':fixed}); ET.SubElement(ch,'display-name').text=name; selected.append((fixed,listing))
        report.append(dict(channel_number=n,channel_name=name,callsign=r['扫描呼号'],region=region,assigned_name=target,source_xmltv_id=chosen[1] if chosen else '',output_xmltv_id=fixed,status=status,programme_count=len(listing),current_future_count=sum(has_future(p,now) for p in listing),candidate_ids=' | '.join(sorted(k[1] for k in all_candidates if k[0]==region)),source_region=chosen[0] if chosen else '',match_method=method,all_candidates=' | '.join(describe(k) for k in sorted(all_candidates)),considered_candidates=' | '.join(describe(k) for k in sorted(considered)),schedule_comparison=' | '.join(evidence),possible_names_for_review=suggestions(loose(target)) if status=='name_not_found' else ''))
    samples=[]; seen=set()
    for row,(fixed,listing) in zip(report,selected):
        k=(row['source_region'],row['source_xmltv_id'])
        if not listing or k in seen: continue
        seen.add(k)
        for item in listing[:3]:
            samples.append(dict(channel_number=row['channel_number'],assigned_name=row['assigned_name'],source_region=k[0],source_xmltv_id=k[1],start=item.get('start',''),stop=item.get('stop',''),title=item.findtext('title',''),original_start=raw_times.get(id(item),(item.get('start',''),item.get('stop','')))[0],original_stop=raw_times.get(id(item),(item.get('start',''),item.get('stop','')))[1]))
    if samples: write_csv(out/'programme_time_samples_v17.csv',samples,list(samples[0]))
    # Diagnostic only: source UTC and China local clock, for time-zone and feed conflicts.
    audit=[]; audit_keys=set(); zone=dt.timezone(dt.timedelta(hours=8))
    for row,(_,listing) in zip(report,selected):
        name=loose(row['assigned_name']); keys=set()
        if name in {loose(x) for x in ('CCTV-1 综合','CCTV-13 新闻','翡翠台','HOY 76','HOY 77','HOY 78','CGTN俄语','金鹰纪实')} and listing:
            keys.add((row['source_region'],row['source_xmltv_id']))
        if row['status'] in ('ambiguous_name','supplemental_ambiguous'):
            for k in programmes:
                if describe(k) in row['considered_candidates'].split(' | '): keys.add(k)
        for k in sorted(keys):
            if k in audit_keys: continue
            audit_keys.add(k)
            for p in programmes[k]:
                t=timestamp(p.get('start'))
                if not t or t>now+dt.timedelta(days=3): continue
                audit.append(dict(channel_number=row['channel_number'],assigned_name=row['assigned_name'],source_region=k[0],source_xmltv_id=k[1],start=p.get('start',''),stop=p.get('stop',''),utc=t.astimezone(dt.timezone.utc).isoformat(),china_local=t.astimezone(zone).isoformat(),title=p.findtext('title',''),original_start=raw_times.get(id(p),(p.get('start',''),p.get('stop','')))[0],original_stop=raw_times.get(id(p),(p.get('start',''),p.get('stop','')))[1]))
    write_csv(out/'timezone_and_conflict_audit_v17.csv',audit,['channel_number','assigned_name','source_region','source_xmltv_id','start','stop','utc','china_local','title','original_start','original_stop'])
    sd_audit=[]
    for row in report:
        if row['channel_number'] not in sd_targets:continue
        for code in sorted(sd_codes):
            keys=sorted(extra_index.get((code,loose(row['assigned_name'])),()))
            for key in keys:
                pp=programmes[key]; fresh=[p for p in pp if has_future(p,now)]
                sd_audit.append(dict(channel_number=row['channel_number'],assigned_name=row['assigned_name'],source_region=code,source_xmltv_id=key[1],display_names=' | '.join(sorted(channels[key])),fresh_count=len(fresh),distinct_titles=len({loose(p.findtext('title','')) for p in fresh}),selected=str(row['source_region']==code and row['source_xmltv_id']==key[1]),sample_titles=' | '.join(p.findtext('title','') for p in fresh[:5])))
    write_csv(out/'shandong_candidates_v17.csv',sd_audit,['channel_number','assigned_name','source_region','source_xmltv_id','display_names','fresh_count','distinct_titles','selected','sample_titles'])
    total=0
    for fixed,listing in selected:
        for p in listing:
            element=copy.deepcopy(p); element.set('channel',fixed); result.append(element); total+=1
    coverage=sum(bool(x['programme_count']) for x in report)
    write_csv(out/'match_report.csv',report,list(report[0])); write_csv(out/'source_catalog_v17.csv',catalog,list(catalog[0]))
    write_csv(out/'historical_only_v17.csv',[r for r in report if r['programme_count'] and not r['current_future_count']],list(report[0]))
    previous=out/'guide.xml'; old_count=len(old_ids)
    new_ids={r['output_xmltv_id'] for r in report if r['current_future_count']}; lost=old_ids-new_ids
    # Expired old listings cannot protect coverage. Keep any still-valid old listings
    # through recover_previous; if a still-valid channel would disappear, stop.
    # Also stop on catastrophic loss against the fixed, manually reviewed baseline.
    fixed_baseline={"m3u-"+n for n in preferences}
    still_valid_lost=lost & set(old_fresh)
    expired_lost=lost-set(old_fresh)
    guard_reasons=[]
    if not new_ids: guard_reasons.append('no current or future programmes')
    if not args.allow_drop:
        if still_valid_lost: guard_reasons.append('would discard still-valid previous listings')
        baseline_count=max(len(fixed_baseline),old_count)
        if baseline_count and len(new_ids)<baseline_count*.5:
            guard_reasons.append('catastrophic coverage below 50% of reviewed/previous baseline')
    guard=bool(guard_reasons)
    loss_rows=[]
    for row in report:
        if row['output_xmltv_id'] not in lost: continue
        prev=old_matches.get(row['channel_number'],{}); code=prev.get('source_region','')
        failure=extra_results.get(code,{}).get('status')=='failed'
        loss_rows.append(dict(channel_number=row['channel_number'],assigned_name=row['assigned_name'],previous_source_region=code,previous_source_xmltv_id=prev.get('source_xmltv_id',''),reason='optional_source_failed_no_usable_cache' if failure else 'no_current_matching_listings',status=row['status'],previous_valid_at_run=row['output_xmltv_id'] in still_valid_lost))
    write_csv(out/'cached_channels_v17.csv',fallback_rows,['channel_number','assigned_name','source_region','source_xmltv_id','programme_count','last_stop'])
    write_csv(out/'unavailable_previous_v17.csv',loss_rows,['channel_number','assigned_name','previous_source_region','previous_source_xmltv_id','reason','status','previous_valid_at_run'])
    optional_loss=sum(x['reason']=='optional_source_failed_no_usable_cache' for x in loss_rows)
    summary=dict(named_supplement_target_count=len(supplement_targets),named_supplement_new_matches=sum(r['status']=='v17_named_supplement' for r in report),shandong_target_count=len(sd_targets),shandong_new_matches=sum(r['status']=='v17_shandong_supplemental' for r in report),timezone_policy='epg.pw CN/HK/TW scoped offset correction; other providers unchanged; historical records not counted as fresh',timezone_diagnostics=time_diagnostics,channels_with_current_future_programmes=len(new_ids),historical_only_channels=sum(r['programme_count']>0 and not r['current_future_count'] for r in report),current_future_programmes=sum(r['current_future_count'] for r in report),optional_sources=extra_results,optional_failure_losses=optional_loss,cached_channels=len(fallback_rows),version=17,utc=now.isoformat(),channels=1959,channels_with_programmes=coverage,programmes=total,previous_channels=old_count,previous_channels_lost=len(lost),new_channels=len(new_ids-old_ids),status_counts=dict(collections.Counter(r['status'] for r in report)),published=not guard)
    summary.update(guard_reasons=guard_reasons,expired_previous_channels_lost=len(expired_lost),still_valid_previous_channels_lost=len(still_valid_lost),fixed_baseline_channels=len(fixed_baseline),fixed_baseline_missing=len(fixed_baseline-new_ids),partial_update=bool(fixed_baseline-new_ids))
    horizon=[]
    for r,(_,listing) in zip(report,selected):
        fresh=[p for p in listing if has_future(p,now)]
        stops=[timestamp(p.get('stop')) for p in fresh if timestamp(p.get('stop'))]
        end=max(stops) if stops else None
        hours=round((end-now).total_seconds()/3600,2) if end else None
        horizon.append(dict(channel_number=r['channel_number'],assigned_name=r['assigned_name'],source_region=r['source_region'],source_xmltv_id=r['source_xmltv_id'],current_future_count=len(fresh),last_stop_utc=end.astimezone(dt.timezone.utc).isoformat() if end else '',hours_until_last_stop=hours if hours is not None else ''))
    write_csv(out/'coverage_horizon_v17.csv',horizon,list(horizon[0]))
    write_csv(out/'short_source_audit_v17.csv',short_audit,['channel_number','assigned_name','original_region','original_id','candidate_region','candidate_id','original_last_stop','candidate_last_stop','matching_slots','original_overlap','candidate_overlap','qualified','selected'])
    summary['verified_longer_schedule_channels']=sum(r['status']=='v17_verified_longer_schedule' for r in report)
    summary['verified_expired_recovery_channels']=sum(r['status']=='v17_verified_expired_recovery' for r in report)
    summary['fixed_verified_backup_rules']=len(verified_backups)
    summary['verified_backup_channels']=sum(r['status']=='v17_verified_backup' for r in report)
    summary['short_source_target_count']=len(short_targets)
    summary['historical_comparison_window_hours']=48
    summary['channels_with_last_stop_under_1h']=sum(bool(x['current_future_count']) and x['hours_until_last_stop']!='' and x['hours_until_last_stop']<1 for x in horizon)
    summary['channels_with_last_stop_under_24h']=sum(bool(x['current_future_count']) and x['hours_until_last_stop']!='' and x['hours_until_last_stop']<24 for x in horizon)
    atomic(out/'run_summary_v17.json',lambda p:p.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8'))
    def zip_report(p):
        with zipfile.ZipFile(p,'w',zipfile.ZIP_DEFLATED) as z:
            for f in ('match_report.csv','source_catalog_v17.csv','run_summary_v17.json','programme_time_samples_v17.csv','timezone_and_conflict_audit_v17.csv','historical_only_v17.csv','shandong_candidates_v17.csv','cached_channels_v17.csv','unavailable_previous_v17.csv','coverage_horizon_v17.csv','short_source_audit_v17.csv'):
                if (out/f).exists(): z.write(out/f,f)
    atomic(out/'EPG_V17_Report.zip',zip_report)
    print(f'Matched: {coverage}/1959; programmes: {total}; previously matched channels lost: {len(lost)}')
    from download_sources import stop_requested
    if stop_requested(): raise RuntimeError('Stopped before guide publication')
    if guard: raise ValueError('Coverage guard: previous guide unchanged: '+ '; '.join(guard_reasons))
    if previous.exists(): atomic(out/'guide_previous.xml',lambda p: p.write_bytes(previous.read_bytes()))
    atomic(previous,lambda p: ET.ElementTree(result).write(p,encoding='utf-8',xml_declaration=True))
    write_csv(out/'published_matches.csv',report,list(report[0]))
    atomic(out/'last_success.json',lambda p:p.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8'))
    if expired_lost: print(f'Partial update: {len(expired_lost)} previously listed channels have no still-valid old programmes; fixed rules retained.')
    print('Published:',previous); print('Report:',out/'EPG_V17_Report.zip')

if __name__=='__main__':
    try: main()
    except Exception as exc: print('ERROR:',exc,file=sys.stderr); sys.exit(1)
