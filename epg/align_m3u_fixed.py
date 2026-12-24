#!/usr/bin/env python3
# Offline, one-time M3U preparation. Never overwrites input.
import argparse, pathlib, re, sys
from update_epg import rows,norm,atomic
p=argparse.ArgumentParser(); p.add_argument('input',type=pathlib.Path); p.add_argument('output',type=pathlib.Path); a=p.parse_args()
if a.input.resolve()==a.output.resolve() or a.output.exists(): sys.exit('Refusing to overwrite input or existing output')
expected={r['原始频道号']:r['原频道名称'] for r in rows()}; seen=set(); errors=[]; result=[]; count=0
attr=re.compile(r'\btvg-id\s*=\s*"[^"]*"',re.I); num=re.compile(r'\btvg-chno\s*=\s*"([^"]+)"',re.I)
for line in a.input.read_text(encoding='utf-8-sig').splitlines():
    if line.startswith('#EXTINF:'):
        # first comma outside double quotes separates attributes and title
        m=re.search(r',(?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)',line)
        if not m: errors.append('Invalid EXTINF'); result.append(line); continue
        head, title=line[:m.start()],line[m.end():]; n=num.search(head)
        if not n: errors.append('Missing explicit tvg-chno: '+title); result.append(line); continue
        number=n[1].strip()
        if not re.fullmatch(r'\d+(?:\.\d+)?',number): errors.append('Invalid tvg-chno: '+number); result.append(line); continue
        if number in seen: errors.append('Duplicate channel: '+number)
        seen.add(number)
        if number in expected:
            if norm(title)!=norm(expected[number]): errors.append(f'{number}: expected {expected[number]!r}, got {title!r}')
            count+=1
        # Re-key all entries to prevent duplicate IDs between selected and unselected stations.
        value=f'tvg-id="m3u-{number}"'; head=attr.sub(value,head) if attr.search(head) else head+' '+value
        line=head+','+title
    result.append(line)
missing=set(expected)-seen
if missing: errors.append(f'{len(missing)} target channel numbers missing: '+', '.join(sorted(missing)[:20]))
if errors:
    print('\n'.join(errors[:50]),file=sys.stderr); sys.exit('No output generated; input not changed')
atomic(a.output,lambda p:p.write_text('\n'.join(result)+'\n',encoding='utf-8'))
print(f'Written {a.output}: {count} target channels; {len(seen)} total. Input unchanged.')
