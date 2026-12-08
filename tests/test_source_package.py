import pathlib
import tempfile
import unittest
import zipfile
from tools.package_source import FILES, build

class SourcePackageTests(unittest.TestCase):
    def test_private_data_and_proxy_exe_excluded(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            for name in FILES:
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'fixture')
            (root/'config.example.json').write_text('{"m3u_file":"playlists/channels.m3u"}')
            for name in ['config.json','playlists/private.m3u','epg/mapping_1959.csv','HDHRProxyWMC-IPTV.exe','hdhr_proxy/local_secret.py']:
                p = root / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b'private fixture')
            archive = build(root, root/'out.zip')
            with zipfile.ZipFile(str(archive)) as z:
                self.assertEqual(set(z.namelist()),set(FILES)|{'playlists/README.txt'})
                self.assertEqual([n for n in z.namelist() if n.endswith('.exe')],['vista_helper/bin/HDHRProxyWMC-VistaGuideImport.exe'])
