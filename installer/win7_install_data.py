"""Windows 7 / Python 3.8 JSON bridge for the PowerShell 2.0 installer.

Preserves existing config, UID registry, and EPG import state. The bridge only
creates temporary inspection outputs; it does not modify the installation.
"""
import argparse
import csv
import hashlib
import json
import pathlib
import sys

def load_json(path):
    with pathlib.Path(path).open('r', encoding='utf-8-sig') as f:
        return json.load(f)

def file_hash(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024), b''):
            h.update(b)
    return h.hexdigest()

def prepare(source, root, manifest, output):
    source,root,manifest,output=map(pathlib.Path,(source,root,manifest,output))
    if not source.is_dir() or not manifest.is_file():
        raise RuntimeError('Unpacked package and manifest.json required')
    output.mkdir(parents=True,exist_ok=True)
    package=load_json(manifest)
    entries=package.get('files')
    if not isinstance(entries,list) or not entries:
        raise RuntimeError('Empty or malformed manifest')
    seen=set()
    rows=[]
    for item in entries:
        if not isinstance(item,dict):
            raise RuntimeError('Invalid manifest entry')
        relative=item.get('path')
        expected=item.get('sha256')
        if not isinstance(relative,str) or not isinstance(expected,str) or len(expected)!=64:
            raise RuntimeError('Invalid file/hash in manifest')
        # Windows path semantics, without trusting any package file name.
        part=pathlib.PureWindowsPath(relative)
        if part.is_absolute() or part.drive or any(p in ('..','') for p in part.parts):
            raise RuntimeError('Unsafe manifest path: '+relative)
        key=relative.lower().replace('/','\\')
        if key in seen:
            raise RuntimeError('Duplicate manifest path: '+relative)
        seen.add(key)
        local=source.joinpath(*part.parts)
        if not local.is_file() or file_hash(local).lower()!=expected.lower():
            raise RuntimeError('Source file hash mismatch: '+relative)
        rows.append((str(part),expected.lower(),'true' if item.get('preserve_existing') else 'false'))
    state=root/'epg'/'auto_epg_state.json'
    if state.is_file():
        data=load_json(state)
        if data.get('inflight'):
            raise RuntimeError('Interrupted MXF import needs manual review')
        if data.get('imported_mxf') and not (root/'epg'/'mxf_service_ids.json').is_file():
            raise RuntimeError('Imported guide UID registry is missing; restore before upgrade')
    cfgpath=root/'config.json'
    fresh=not cfgpath.is_file()
    cfg=load_json(source/'config.example.json') if fresh else load_json(cfgpath)
    if not isinstance(cfg,dict):
        raise RuntimeError('Configuration must be a JSON object')
    if fresh:
        url=input('M3U subscription URL (empty means an existing local playlists\\channels.m3u): ').strip()
        if url:
            cfg['m3u_url']=url
            cfg['m3u_file']=None
        elif not ((root/'playlists'/'channels.m3u').is_file() or (source/'playlists'/'channels.m3u').is_file()):
            raise RuntimeError('No M3U URL or local playlists/channels.m3u')
    port=int(cfg.get('http_port') or 5004)
    if port<1 or port>65535:
        raise RuntimeError('HTTP port outside 1..65535')
    with (output/'files.tsv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f,delimiter='\t',lineterminator='\n')
        writer.writerow(('path','sha256','preserve_existing'))
        writer.writerows(rows)
    (output/'port.txt').write_text(str(port),encoding='ascii')
    if fresh:
        (output/'config.new.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (output/'fresh.flag').write_text('1' if fresh else '0',encoding='ascii')
    # Never print IPTV subscription URL, credentials, or the config object.
    print('OK: manifest verified; existing EPG state checked; private config staged')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--source',required=True);p.add_argument('--root',required=True)
    p.add_argument('--manifest',required=True);p.add_argument('--output',required=True)
    a=p.parse_args()
    try:
        prepare(a.source,a.root,a.manifest,a.output)
    except Exception as exc:
        print('Windows 7 package preflight failed: '+str(exc),file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':
    sys.exit(main())
