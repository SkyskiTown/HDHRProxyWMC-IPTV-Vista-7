"""Generate a private printable channel directory from the published lineup.

No Word automation, extra Python packages, subscription download or EPG access
on the proxy side. Word is only required for the user's interactive launchers.
"""
import base64
import collections
import datetime as dt
import hashlib
import json
import os
import re
import tempfile
import zipfile
import uuid
from pathlib import Path
from xml.sax.saxutils import escape

VERSION = 1
FOLDER = 'channel_list'
UNGROUPED = '未分类'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PKG = 'http://schemas.openxmlformats.org/package/2006/relationships'
DOC_RE = re.compile(r'ChannelList-[0-9a-f]{64}-[0-9a-f]{12}\.docx\Z')


def clean(value):
    # Remove invalid XML 1.0 code points; normalize line breaks/tabs to spaces.
    value = '' if value is None else str(value)
    return ' '.join(''.join(c if (ord(c) in (9, 10, 13) or 32 <= ord(c) <= 0xD7FF or 0xE000 <= ord(c) <= 0xFFFD or 0x10000 <= ord(c) <= 0x10FFFF) else ' ' for c in value).split())


def sort_number(number):
    if re.fullmatch(r'\d+(?:\.\d+)*', number):
        return (0, tuple(int(x) for x in number.split('.')), number)
    return (1, (), number.casefold(), number)


def group_name(ch):
    return clean(getattr(ch, 'group_title', '')) or UNGROUPED


def grouped_rows(lineup, channel_map, source_channels=(), tuner_type='atsc'):
    """Use actual advertised channels, never reserved/inactive layout slots."""
    order = collections.OrderedDict((group_name(ch), []) for ch in source_channels)
    seen = set()
    for row in lineup:
        guide = clean(row.get('GuideNumber'))
        name = clean(row.get('GuideName'))
        if not guide or not name or guide in seen or guide not in channel_map:
            raise ValueError('Missing or ambiguous advertised channel identity')
        seen.add(guide)
        number = guide
        if str(tuner_type).lower().startswith('atsc'):
            major, minor = row.get('VirtualMajor'), row.get('VirtualMinor')
            if isinstance(major, int) and isinstance(minor, int) and major > 0 and minor > 0:
                number = '{}.{}'.format(major, minor)
        order.setdefault(group_name(channel_map[guide]), []).append((number, name, guide))
    if not seen:
        raise ValueError('Empty advertised lineup; refusing to replace the previous directory')
    if UNGROUPED in order:
        order.move_to_end(UNGROUPED)
    return [(g, sorted(rows, key=lambda x: (sort_number(x[0]), x[1].casefold(), x[2]))) for g, rows in order.items() if rows]


def xml(body):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>' + body).encode('utf-8')


def run(text, props=''):
    return '<w:r>' + ('<w:rPr>'+props+'</w:rPr>' if props else '') + '<w:t xml:space="preserve">'+escape(text)+'</w:t></w:r>'


def p(text, style='Normal'):
    return '<w:p><w:pPr><w:pStyle w:val="'+style+'"/></w:pPr>'+run(text)+'</w:p>'


FONT = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="Microsoft YaHei" w:cs="Arial"/>'
STYLES = '<w:styles xmlns:w="'+W+'">'+'''<w:docDefaults><w:rPrDefault><w:rPr>'''+FONT+'''<w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="zh-CN" w:eastAsia="zh-CN"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0" w:line="260" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:after="0" w:line="260" w:lineRule="auto"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="ChannelEntry"/><w:uiPriority w:val="9"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/><w:pBdr><w:bottom w:val="single" w:sz="4" w:space="2" w:color="A0A0A0"/></w:pBdr><w:spacing w:before="140" w:after="65"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:color w:val="222222"/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="ChannelEntry"><w:name w:val="Channel entry"/><w:basedOn w:val="Normal"/><w:pPr><w:keepLines/><w:tabs><w:tab w:val="left" w:pos="900"/></w:tabs><w:spacing w:after="20" w:line="260" w:lineRule="auto"/><w:ind w:left="900" w:hanging="900"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Header"><w:name w:val="header"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="0"/></w:pPr><w:rPr><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/><w:pPr><w:jc w:val="center"/></w:pPr><w:rPr><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr></w:style></w:styles>'''


def write_docx(path, groups, stamp):
    count = sum(len(rows) for _, rows in groups)
    paras = []
    for group, rows in groups:
        paras.append(p('{} ({} 个频道)'.format(group, len(rows)), 'Heading1'))
        for number, name, guide in rows:
            # Channel number is not a freshly generated sequential list index.
            label = name if number == guide else '{} [代理号 {}]'.format(name, guide)
            paras.append('<w:p><w:pPr><w:pStyle w:val="ChannelEntry"/></w:pPr>'+run(number, '<w:b/>')+'<w:r><w:tab/></w:r>'+run(label)+'</w:p>')
    document = '<w:document xmlns:w="'+W+'" xmlns:r="'+R+'"><w:body>'+''.join(paras)+'''<w:sectPr><w:headerReference w:type="default" r:id="rIdHeader"/><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1290" w:right="850" w:bottom="900" w:left="850" w:header="400" w:footer="400" w:gutter="0"/><w:cols w:num="2" w:space="480"/><w:docGrid w:linePitch="260"/></w:sectPr></w:body></w:document>'''
    header = '<w:hdr xmlns:w="'+W+'"><w:p><w:pPr><w:pStyle w:val="Header"/></w:pPr>'+run('HDHRProxy 频道节目单', '<w:b/><w:sz w:val="32"/><w:szCs w:val="32"/>')+'</w:p><w:p><w:pPr><w:pStyle w:val="Header"/><w:pBdr><w:bottom w:val="single" w:sz="5" w:space="5" w:color="777777"/></w:pBdr></w:pPr>'+run('{} 个分类 / {} 个频道  |  生成于 {}'.format(len(groups), count, stamp))+'</w:p></w:hdr>'
    footer = '<w:ftr xmlns:w="'+W+'"><w:p><w:pPr><w:pStyle w:val="Footer"/></w:pPr>'+run('第 ')+'<w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple>'+run(' 页 / 共 ')+'<w:fldSimple w:instr="NUMPAGES"><w:r><w:t>1</w:t></w:r></w:fldSimple>'+run(' 页')+'</w:p></w:ftr>'
    types = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>' + ''.join('<Override PartName="/word/'+name+'.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.'+kind+'+xml"/>' for name,kind in [('document','document.main'),('styles','styles'),('header1','header'),('footer1','footer'),('settings','settings')])+'</Types>'
    rels = '<Relationships xmlns="'+PKG+'"><Relationship Id="rId1" Type="'+R+'/officeDocument" Target="word/document.xml"/></Relationships>'
    doc_rels = '<Relationships xmlns="'+PKG+'">'+''.join('<Relationship Id="'+i+'" Type="'+R+'/'+kind+'" Target="'+name+'.xml"/>' for i,kind,name in [('rIdStyles','styles','styles'),('rIdHeader','header','header1'),('rIdFooter','footer','footer1'),('rIdSettings','settings','settings')])+'</Relationships>'
    settings = '<w:settings xmlns:w="'+W+'"><w:defaultTabStop w:val="720"/><w:updateFields w:val="true"/><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>'
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, content in [('[Content_Types].xml',types),('_rels/.rels',rels),('word/document.xml',document),('word/styles.xml',STYLES),('word/header1.xml',header),('word/footer1.xml',footer),('word/settings.xml',settings),('word/_rels/document.xml.rels',doc_rels)]:
            z.writestr(name, xml(content))


def atomic_write(path, data):
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix='.channel-list-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def launcher(path, mode):
    # Encode a literal path, not a command assembled from the playlist. The
    # desktop copy works from any working directory, including Unicode paths.
    command = "& '" + str(path.resolve()).replace("'", "''") + "' -Mode " + mode
    encoded = base64.b64encode(command.encode('utf-16le')).decode('ascii')
    return ('@echo off\r\nstart "" "%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -NoLogo -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -EncodedCommand '+encoded+'\r\n').encode('ascii')


def ensure_launchers(folder):
    script = folder / 'open_channel_list.ps1'
    if not script.is_file():
        return  # core-only source checkout still generates the document
    for mode in ('View', 'Print'):
        target = folder / (mode + '_Channel_List.cmd')
        data = launcher(script, mode)
        if not target.is_file() or target.read_bytes() != data:
            atomic_write(target, data)


def generate_directory(root, lineup, channel_map, source_channels=(), tuner_type='atsc'):
    groups = grouped_rows(lineup, channel_map, source_channels, tuner_type)
    payload = json.dumps([VERSION, groups], ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    key = hashlib.sha256(payload).hexdigest()
    folder = Path(root) / FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    pointer = folder / 'current.json'
    try:
        prior = json.loads(pointer.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        prior = {}
    # Immutable snapshots avoid sharing violations when Word holds an old file.
    prior_name = prior.get('file', '') if isinstance(prior, dict) else ''
    if isinstance(prior_name, str) and DOC_RE.fullmatch(prior_name) and prior.get('key') == key:
        prior_target = folder / prior_name
        if prior_target.is_file() and hashlib.sha256(prior_target.read_bytes()).hexdigest() == prior.get('sha256'):
            ensure_launchers(folder)
            return prior_target, False
    name = 'ChannelList-'+key+'-'+uuid.uuid4().hex[:12]+'.docx'
    target = folder / name
    stamp = dt.datetime.now().strftime('%Y-%m-%d %H:%M')
    fd, tmp = tempfile.mkstemp(dir=str(folder), prefix='.channel-list-', suffix='.tmp')
    os.close(fd)
    try:
        write_docx(tmp, groups, stamp)
        with zipfile.ZipFile(tmp) as z:
            if z.testzip() is not None: raise ValueError('Invalid generated Word document')
        digest = hashlib.sha256(Path(tmp).read_bytes()).hexdigest()
        os.replace(tmp, str(target))
        atomic_write(pointer, (json.dumps({'version':VERSION,'key':key,'file':name,'sha256':digest,'generated':stamp,'channels':sum(len(rows) for _,rows in groups),'groups':len(groups)}, ensure_ascii=False, indent=2)+'\n').encode('utf-8'))
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    ensure_launchers(folder)
    # Keep the latest and two prior snapshots. Open/locked files are left alone.
    others = [p for p in folder.glob('ChannelList-*.docx') if p != target and DOC_RE.fullmatch(p.name)]
    try:
        for old in sorted(others, key=lambda p:p.stat().st_mtime, reverse=True)[2:]:
            try: old.unlink()
            except OSError: pass
    except OSError: pass
    return target, True
