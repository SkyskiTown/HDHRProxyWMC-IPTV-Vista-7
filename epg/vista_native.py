"""Vista-native EPG payload validation and explicitly confirmed import."""
import collections
import datetime as dt
import hashlib
import xml.etree.ElementTree as ET
from legacy_compat import parse_iso

def validate_vista_xml(path,lineup,xmltv):
    from prepare_mce_v20 import norm, utc_time
    root=ET.parse(path).getroot()
    if root.tag!='epg_data':
        raise ValueError('Invalid Vista guide root')
    tr=root.findall('./tuneRequests/tr')
    programmes=root.findall('./programs/p')
    expected={(int(r['VirtualMajor']),int(r['VirtualMinor'])):r for r in lineup}
    if len(tr)!=len(expected) or len(expected)!=len(lineup):
        raise ValueError('Vista tune request count mismatch')
    offset={}
    for i,t in enumerate(tr):
        key=(int(t.get('major')),int(t.get('minor')))
        row=expected.pop(key,None)
        service=t.find('s')
        if row is None or service is None or service.get('call_sign')!=norm(row['ScannedCallSign']) or service.get('name')!=norm(row['GuideName']):
            raise ValueError('Vista tune request identity mismatch')
        offset[i]='m3u-'+norm(row['GuideNumber'])
    wanted=collections.Counter()
    for p in xmltv.findall('programme'):
        start,stop=utc_time(p.get('start')),utc_time(p.get('stop'))
        wanted[(p.get('channel'),start,int((stop-start).total_seconds()))]+=1
    actual=collections.Counter()
    for ses in root.findall('./scheduleEntries/ses'):
        cid=offset[int(ses.get('io'))]
        start=parse_iso(ses.get('start'))
        if start.tzinfo is None: start=start.replace(tzinfo=dt.timezone.utc)
        for se in ses.findall('se'):
            index=int(se.get('p')); duration=int(se.get('d'))
            if not 0<=index<len(programmes) or duration<=0:
                raise ValueError('Vista schedule reference invalid')
            actual[(cid,start,duration)]+=1
    if actual!=wanted or not actual:
        raise ValueError('Vista schedule does not equal verified XMLTV')
    return len(programmes)

def import_native(backend,summary,target,cfg,automatic,before_import,result):
    import import_mce_v21 as v21
    import prepare_mce_v20 as v20
    from hdhr_proxy.mxf import import_mxf
    from hdhr_proxy.vista_guide import import_vista_guide_xml, validate_vista_guide_xml
    if automatic:
        raise RuntimeError('Vista native import requires manual review until recording and mapping checks are accepted on real hardware')
    if not summary.get('native_guide_validated') or summary.get('guide_backend')!=backend:
        raise RuntimeError('Prepare a new Vista-native guide for the current OS')
    legacy=target.parent/'TH67_AutoMatch_V20.vista.xml'
    def check_payload():
        v21.validate_inputs(summary,target,v20.fetch_lineup(cfg),dt.datetime.now(dt.timezone.utc))
        if backend=='vista_ehepg':
            if not legacy.is_file() or hashlib.sha256(legacy.read_bytes()).hexdigest()!=summary.get('vista_xml_sha256'):
                raise RuntimeError('Verified Vista XML is missing or changed')
    check_payload()
    if backend=='vista_ehepg':
        validate_vista_guide_xml(str(legacy))
    print('Confirm WMC has scanned the current lineup, no recordings are active or imminent, and guide data is backed up.')
    if input('Type YES to import, or anything else to cancel: ').strip().upper()!='YES':
        raise RuntimeError('Cancelled; no database write attempted')
    v21.check_windows_processes()
    check_payload()
    if before_import is not None: before_import()
    result.update(import_attempted=True,database_may_have_changed=True,guide_backend=backend)
    # No fallback to another format after a database write may have started.
    if backend=='vista_tv_pack':
        import_mxf(str(target),vista_tv_pack=True)
    elif backend=='vista_ehepg':
        import_vista_guide_xml(str(legacy))
    else:
        raise RuntimeError('Unsupported native guide backend')
    if v21.digest_lineup(v20.fetch_lineup(cfg))!=summary['lineup_identity_sha256']:
        raise RuntimeError('Live lineup changed during import; manual review required')
    return dict(result='native_returned_zero_guide_not_yet_verified',lineup_unchanged_after_import=True)
