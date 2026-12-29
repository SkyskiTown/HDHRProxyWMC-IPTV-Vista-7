"""Preserve existing EPG123 service identities; use real names only as display call signs."""
import hashlib, json, os, pathlib, re, tempfile, xml.etree.ElementTree as ET

def local(e): return e.tag.rsplit('}',1)[-1]
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def atomic_json(path, data):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name+'.', suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(data,f,ensure_ascii=False,indent=2,sort_keys=True); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def index(root):
    services=[x for g in root.iter() if local(g)=='Services' for x in g if local(x)=='Service']
    ids={x.get('id'):x for x in services}
    if len(ids)!=len(services) or None in ids: raise ValueError('Duplicate/missing service id')
    lines=[x for g in root.iter() if local(g)=='Lineups' for x in g if local(x)=='Lineup']
    slots={}; refs={}; service_slots={}
    for line in lines:
        if line.get('uid')=='!MCLineup!ZZZ-DUMMY-EPG123': continue
        seen=set()
        for g in line:
            if local(g)!='channels': continue
            for ch in g:
                if local(ch)!='Channel': continue
                slot=ch.get('matchName',''); sid=ch.get('service')
                if slot!='OC:'+str(ch.get('number'))+':'+str(ch.get('subNumber')) or not re.fullmatch(r'OC:\d+:\d+',slot): raise ValueError('Invalid virtual channel identity')
                svc=ids.get(sid)
                if svc is None or not re.fullmatch(r'!Service!EPG123_-?\d+',svc.get('uid','')): raise ValueError('Unknown service identity: '+slot)
                if slot in seen or (slot in slots and slots[slot] is not svc) or (sid in service_slots and service_slots[sid]!=slot): raise ValueError('Ambiguous service link: '+slot)
                if not svc.get('name','').strip(): raise ValueError('Empty channel name: '+slot)
                line_uid=line.get('uid','')
                lineup_suffix=line_uid[len('!MCLineup!'):] if line_uid.startswith('!MCLineup!') else line_uid
                expected='!Channel!'+lineup_suffix+'!'+svc.get('uid').split('_')[-1]+'_'+ch.get('number')+'_'+ch.get('subNumber')
                if ch.get('uid')!=expected: raise ValueError('Unexpected channel UID: '+slot)
                seen.add(slot); slots[slot]=svc; service_slots[sid]=slot; refs.setdefault(slot,[]).append(ch)
    if not slots or set(service_slots)!={s.get('id') for s in services if s.get('uid')!='!Service!DUMMY'}: raise ValueError('Incomplete service links')
    if len({s.get('uid') for s in services})!=len(services): raise ValueError('Duplicate service UID')
    return slots,refs

def registry_read(path):
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    if data.get('version')!=1 or not isinstance(data.get('slots'),dict): raise ValueError('Invalid service UID registry')
    slots=data['slots']
    if any(not re.fullmatch(r'OC:\d+:\d+',k) or not isinstance(v,str) or not re.fullmatch(r'!Service!EPG123_-?\d+',v) for k,v in slots.items()) or len(set(slots.values()))!=len(slots): raise ValueError('Invalid/duplicate reserved service identity')
    return slots

def seed_registry(epg):
    path=epg/'mxf_service_ids.json'
    if path.exists(): registry_read(path); return False
    state_path=epg/'auto_epg_state.json'
    state=json.loads(state_path.read_text(encoding='utf-8-sig')) if state_path.exists() else {}
    if not state.get('imported_mxf'): return False
    source=epg/'mce_v20'/'TH67_AutoMatch_V20.mxf'
    summary=json.loads((source.parent/'summary_v20.json').read_text(encoding='utf-8-sig'))
    if not summary.get('mxf_ready') or summary.get('mxf_sha256')!=state['imported_mxf'] or digest(source)!=state['imported_mxf'] or summary.get('lineup_identity_sha256')!=state.get('approved_lineup'): raise ValueError('Cannot seed service IDs: last imported MXF is missing or changed; no patch applied')
    slots,_=index(ET.parse(source).getroot())
    if len(slots)!=summary.get('mxf_services'): raise ValueError('Service count mismatch')
    atomic_json(path,{'version':1,'slots':{k:s.get('uid') for k,s in slots.items()}})
    return True

def apply_names(target, registry):
    tree=ET.parse(target); root=tree.getroot()
    if root.tag.startswith('{'): ET.register_namespace('',root.tag.split('}')[0][1:])
    slots,refs=index(root)
    reserved=registry_read(registry) if registry.exists() else {}
    used=set(reserved.values()); changed_names=changed_ids=0
    # Keep all previously reserved identities; allocate non-colliding IDs for new slots.
    for slot in sorted(slots):
        svc=slots[slot]; old=svc.get('uid'); new=reserved.get(slot)
        if new is None:
            new=old
            if new in used:
                i=0
                while True:
                    number=-2000000000+(int(hashlib.sha256((slot+'|'+str(i)).encode()).hexdigest()[:12],16)%100000000)
                    new='!Service!EPG123_'+str(number)
                    if new not in used: break
                    i+=1
            reserved[slot]=new; used.add(new)
        if svc.get('callSign')!=svc.get('name'): changed_names+=1; svc.set('callSign',svc.get('name'))
        if old!=new:
            changed_ids+=1; svc.set('uid',new)
            for ch in refs[slot]:
                # Channel UID consists of lineup UID, station ID, major and minor.
                prefix=ch.get('uid').rsplit('!',1)[0]
                ch.set('uid',prefix+'!'+new.split('_')[-1]+'_'+ch.get('number')+'_'+ch.get('subNumber'))
    # Check rewritten XML before publication; compare every node against intended edits.
    check,_=index(root)
    if any(s.get('name')!=s.get('callSign') or s.get('uid')!=reserved[k] for k,s in check.items()): raise ValueError('Name/UID validation failed')
    tmp=target.with_name(target.name+'.names.tmp')
    try:
        tree.write(tmp,encoding='utf-8',xml_declaration=True)
        raw=tmp.read_bytes()
        if not raw.startswith(b'\xef\xbb\xbf'): tmp.write_bytes(b'\xef\xbb\xbf'+raw)
        output=ET.parse(tmp).getroot()
        if ET.tostring(root)!=ET.tostring(output): raise ValueError('Serialization validation failed')
        atomic_json(registry,{'version':1,'slots':reserved})
        os.replace(tmp,target)
    finally:
        if tmp.exists(): tmp.unlink()
    return dict(mxf_names_fixed=True,mxf_display_names=len(slots),mxf_changed_names=changed_names,mxf_restored_service_uids=changed_ids,mxf_reserved_service_uids=len(reserved),mxf_bytes=target.stat().st_size,mxf_sha256=digest(target))
