import gzip
import pathlib
import tempfile
import unittest
from epg.align_m3u_generic import run

GUIDE = '<tv><channel id="a"><display-name>Alpha</display-name></channel><channel id="b"><display-name>Same</display-name></channel><channel id="c"><display-name>Same</display-name></channel></tv>'
PLAYLIST = '#EXTM3U\r\n#EXTINF:-1 tvg-id="old" tvg-chno="5",Alpha\r\nhttps://example.invalid/a\r\n#EXTINF:-1 tvg-id="b",Same\r\nhttps://example.invalid/b\r\n#EXTINF:-1,Same\r\nhttps://example.invalid/c\r\n#EXTINF:-1,Unknown\r\nhttps://example.invalid/d\r\n'

class TestAlignment(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.playlist = root / 'input.m3u'
        self.guide = root / 'guide.xml.gz'
        self.output = root / 'output.m3u'
        self.playlist.write_bytes(PLAYLIST.encode('utf-8'))
        self.guide.write_bytes(gzip.compress(GUIDE.encode('utf-8')))

    def tearDown(self):
        self.tmp.cleanup()

    def test_alignment_preserves_order_urls_and_numbers(self):
        stats = run(self.playlist, self.guide, self.output)
        self.assertEqual(dict(stats), {'aligned': 1, 'existing': 1, 'ambiguous': 1, 'unmatched': 1})
        self.assertEqual(self.output.read_bytes(), PLAYLIST.replace('tvg-id="old"', 'tvg-id="a"').encode('utf-8'))
        self.assertEqual(self.playlist.read_bytes(), PLAYLIST.encode('utf-8'))

    def test_strict_does_not_write(self):
        with self.assertRaises(ValueError):
            run(self.playlist, self.guide, self.output, strict=True)
        self.assertFalse(self.output.exists())

    def test_existing_output_is_not_overwritten(self):
        self.output.write_bytes(b'keep')
        with self.assertRaises(ValueError):
            run(self.playlist, self.guide, self.output)
        self.assertEqual(self.output.read_bytes(), b'keep')

    def test_duplicate_guide_ids_fail(self):
        self.guide.write_bytes(b'<tv><channel id="a"/><channel id="a"/></tv>')
        with self.assertRaises(ValueError):
            run(self.playlist, self.guide, self.output)
        self.assertFalse(self.output.exists())

if __name__ == '__main__':
    unittest.main()
