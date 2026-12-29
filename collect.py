"""Collect bounded diagnostic logs, redacting URLs and common credentials."""
import json,pathlib,re,zipfile
root=pathlib.Path(__file__).resolve().parent
files=[root/'unified_runtime.log',root/'runtime_proxy.log',root/'runtime_epg.log',root/'hdhr_proxy_main.log',root/'epg'/'auto_epg.log',root/'epg'/'source_health.json']+list(root.glob('ffmpeg_tuner*.log'))
with zipfile.ZipFile(root/'Runtime_Diagnostics.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in files:
        if not p.is_file():continue
        with p.open('rb') as f:f.seek(max(0,p.stat().st_size-1024*1024));s=f.read().decode('utf-8',errors='replace')
        s=re.sub(r'(?i)(?:https?|rtsp|rtmp|udp|rtp|srt|tcp)://[^\s"\'<>]+','[URL REDACTED]',s)
        s=re.sub(r'(?im)^.*(?:authorization\s*:|cookie\s*:|(?:password|passwd|token|api[_-]?key)\s*[:=]).*$','[POTENTIALLY SENSITIVE LINE REDACTED]',s)
        z.writestr(str(p.relative_to(root)).replace('\\','/'),s)
print('Runtime_Diagnostics.zip created. Review for private data before sharing.')
