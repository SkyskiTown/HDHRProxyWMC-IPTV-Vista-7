import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

class PackagePrivacyTest(unittest.TestCase):
    def test_local_playlists_never_packaged(self):
        script = pathlib.Path(__file__).resolve().parent.parent / 'tools' / 'package_build.py'
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root/'playlists').mkdir()
            (root/'playlists'/'private.m3u').write_text('synthetic private playlist')
            (root/'config.json').write_text('synthetic private config')
            (root/'config.example.json').write_text('{}')
            binary = root/'stub.exe'
            binary.write_bytes(b'fixture')
            subprocess.run([sys.executable,str(script),'--binary',str(binary),'--label','test',
                            '--binary-name','proxy.exe','--project-root',str(root),
                            '--output-dir',str(root/'out')],check=True)
            with zipfile.ZipFile(str(root/'out'/'HDHRProxyWMC-IPTV-test.zip')) as z:
                self.assertEqual(set(z.namelist()),{'config.json','proxy.exe','playlists/README.txt'})
                self.assertEqual(json.loads(z.read('config.json').decode('utf-8')),{})

if __name__ == '__main__':
    unittest.main()
