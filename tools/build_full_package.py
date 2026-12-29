"""Create a full installation ZIP from this checkout and supplied FFmpeg binaries.
Only the explicitly listed source files are packaged; local config/state never is.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile


def build(root, ffmpeg, ffprobe, output):
    root=Path(root); installer=root/'installer'
    files=json.loads((installer/'package_files.json').read_text(encoding='utf-8'))
    binaries={'ffmpeg.exe':Path(ffmpeg),'ffprobe.exe':Path(ffprobe)}
    manifest={'files':[]}
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for name in ('install.cmd','install.ps1','win7_tasks.ps1','win7_install_data.py','README.md','README.txt','README.en.md','README.en.txt'):
            z.write(installer/name,name)
        for name,keep in sorted(files.items()):
            src=binaries.get(name,root/name)
            if not src.is_file():raise FileNotFoundError(src)
            h=hashlib.sha256()
            with src.open('rb') as f:
                for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
            manifest['files'].append({'path':name.replace('/','\\'),'sha256':h.hexdigest(),'preserve_existing':keep})
            z.write(src,'HDHRProxy/'+name)
        z.writestr('manifest.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(output) as z:
        if z.testzip():raise RuntimeError('ZIP validation failed')
    return Path(output)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--ffmpeg',required=True);p.add_argument('--ffprobe',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    print(build(Path(__file__).resolve().parents[1],a.ffmpeg,a.ffprobe,a.output))
