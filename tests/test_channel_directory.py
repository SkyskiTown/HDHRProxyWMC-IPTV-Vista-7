import base64
import json
import pathlib
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from unittest.mock import patch

from hdhr_proxy import channel_directory as cd
from hdhr_proxy.m3u_parser import M3UParser, build_lineup


class DirectoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.channels = M3UParser.parse_text('''#EXTM3U
#EXTINF:-1 group-title="新闻 & 财经" tvg-chno="100",新闻台
https://example.invalid/secret?token=not_in_directory
#EXTINF:-1 group-title="综合",CCTV-1 综合
https://example.invalid/b
#EXTINF:-1 group-title="新闻 & 财经",NHK <World>
https://example.invalid/c
#EXTINF:-1,其他频道
https://example.invalid/d
''')
        self.rows, self.cmap = build_lineup(self.channels,'http://127.0.0.1:5004')
        self.folder = self.root / cd.FOLDER; self.folder.mkdir()
        (self.folder/'open_channel_list.ps1').write_text('test')

    def generate(self):
        return cd.generate_directory(self.root,self.rows,self.cmap,self.channels)

    def test_groups_and_actual_number(self):
        groups=cd.grouped_rows(self.rows,self.cmap,self.channels)
        self.assertEqual([g for g,_ in groups],['新闻 & 财经','综合','未分类'])
        self.assertEqual(sum(len(r) for _,r in groups),4)
        first=groups[0][1][0]
        self.assertEqual(first,('2.1','新闻台','100'))

    def test_native_headings_columns_and_privacy(self):
        doc,changed=self.generate(); self.assertTrue(changed)
        with zipfile.ZipFile(doc) as z:
            ns={'w':cd.W}; r=ET.fromstring(z.read('word/document.xml')); styles=ET.fromstring(z.read('word/styles.xml'))
            self.assertEqual(r.find('.//w:cols',ns).get('{'+cd.W+'}num'),'2')
            self.assertEqual(len(r.findall('.//w:pStyle[@w:val="Heading1"]',ns)),3)
            self.assertEqual(styles.find('.//w:style[@w:styleId="Heading1"]/w:pPr/w:outlineLvl',ns).get('{'+cd.W+'}val'),'0')
            self.assertEqual(len(r.findall('.//w:pStyle[@w:val="ChannelEntry"]',ns)),4)
            data=z.read('word/document.xml')
            self.assertNotIn(b'not_in_directory',data); self.assertNotIn(b'example.invalid',data)
            self.assertIn('NHK &lt;World&gt;'.encode(),data)

    def test_numeric_sort_not_lexical(self):
        self.assertEqual(sorted(['2.10','10.1','2.2','2.1'],key=cd.sort_number),['2.1','2.2','2.10','10.1'])

    def test_unchanged_then_change_and_no_overwrite(self):
        a,_=self.generate(); before=a.read_bytes(); mtime=a.stat().st_mtime_ns
        b,changed=self.generate();self.assertFalse(changed);self.assertEqual(a,b);self.assertEqual(mtime,b.stat().st_mtime_ns)
        self.rows[0]['GuideName']='Changed';c,changed=self.generate();self.assertTrue(changed);self.assertNotEqual(a,c);self.assertEqual(a.read_bytes(),before)
        state=json.loads((self.folder/'current.json').read_text());self.assertEqual(state['file'],c.name)

    def test_invalid_and_failed_publish_keeps_previous(self):
        a,_=self.generate(); before=(self.folder/'current.json').read_bytes()
        with self.assertRaises(ValueError):cd.generate_directory(self.root,[],self.cmap)
        self.rows[0]['GuideName']='Changed'
        with patch.object(cd,'write_docx',side_effect=OSError('disk full')):
            with self.assertRaises(OSError):self.generate()
        self.assertEqual((self.folder/'current.json').read_bytes(),before); self.assertTrue(a.exists())

    def test_desktop_launcher_is_absolute_and_not_playlist_controlled(self):
        self.generate()
        for mode in ['View','Print']:
            command=(self.folder/(mode+'_Channel_List.cmd')).read_text().split('-EncodedCommand ')[1].strip()
            decoded=base64.b64decode(command).decode('utf-16le')
            self.assertEqual(decoded,"& '"+str((self.folder/'open_channel_list.ps1').resolve()).replace("'","''")+"' -Mode "+mode)

    def test_2678_channels(self):
        from hdhr_proxy.m3u_parser import M3UChannel
        cs=[]
        for i in range(2678):
            ch=M3UChannel();ch.name='测试频道 '+str(i);ch.group_title='分组 '+str(i%15);ch.url='https://example.invalid/'+str(i);cs.append(ch)
        rows,cmap=build_lineup(cs,'http://127.0.0.1:5004')
        doc,_=cd.generate_directory(self.root,rows,cmap,cs)
        with zipfile.ZipFile(doc) as z:
            r=ET.fromstring(z.read('word/document.xml'));self.assertEqual(len(r.findall('.//{'+cd.W+'}pStyle[@{'+cd.W+'}val="ChannelEntry"]')),2678)
