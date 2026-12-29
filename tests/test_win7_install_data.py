import contextlib
import hashlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'installer'))
import win7_install_data as bridge


class Win7InstallDataTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.dir.name)
        self.source = base / 'HDHRProxy'
        self.root = base / 'installed'
        self.out = base / 'staging'
        self.source.mkdir()
        self.root.mkdir()
        body = b'proxy'
        (self.source / 'main.py').write_bytes(body)
        (self.source / 'config.example.json').write_text(
            json.dumps({'http_port': 5004, 'm3u_url': None, 'm3u_file': None}),
            encoding='utf-8')
        self.manifest = base / 'manifest.json'
        self.manifest.write_text(json.dumps({'files': [
            {'path': 'main.py', 'sha256': hashlib.sha256(body).hexdigest(),
             'preserve_existing': False}]}), encoding='utf-8')

    def tearDown(self):
        self.dir.cleanup()

    def test_new_config_and_manifest(self):
        with mock.patch('builtins.input', return_value='https://example.invalid/live.m3u'):
            with contextlib.redirect_stdout(io.StringIO()):
                bridge.prepare(self.source, self.root, self.manifest, self.out)
        config = bridge.load_json(self.out / 'config.new.json')
        self.assertEqual(config['m3u_url'], 'https://example.invalid/live.m3u')
        self.assertEqual((self.out / 'port.txt').read_text(), '5004')
        self.assertIn('main.py', (self.out / 'files.tsv').read_text())
        self.assertFalse((self.root / 'config.json').exists())

    def test_existing_configuration_is_preserved(self):
        cfg = {'m3u_url': 'https://example.invalid/preserved', 'http_port': 5005}
        (self.root / 'config.json').write_text(json.dumps(cfg), encoding='utf-8')
        bridge.prepare(self.source, self.root, self.manifest, self.out)
        self.assertFalse((self.out / 'config.new.json').exists())
        self.assertEqual((self.out / 'port.txt').read_text(), '5005')
        self.assertEqual(bridge.load_json(self.root / 'config.json'), cfg)

    def test_hash_failure_prevents_publishing(self):
        (self.source / 'main.py').write_text('tampered', encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'hash mismatch'):
            bridge.prepare(self.source, self.root, self.manifest, self.out)
        self.assertFalse((self.out / 'files.tsv').exists())

    def test_path_traversal_blocked(self):
        entry = bridge.load_json(self.manifest)
        entry['files'][0]['path'] = r'..\\evil'
        self.manifest.write_text(json.dumps(entry), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'Unsafe manifest path'):
            bridge.prepare(self.source, self.root, self.manifest, self.out)

    def test_inflight_epg_import_blocked(self):
        (self.root / 'epg').mkdir()
        (self.root / 'epg' / 'auto_epg_state.json').write_text(
            json.dumps({'inflight': {'phase': 'import'}}), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'Interrupted MXF'):
            bridge.prepare(self.source, self.root, self.manifest, self.out)

    def test_native_powershell_2_0_static_contract(self):
        files = [ROOT / 'installer' / 'install.ps1',
                 ROOT / 'installer' / 'win7_tasks.ps1',
                 ROOT / 'channel_list' / 'open_channel_list.ps1',
                 ROOT / 'epg' / 'install_task.ps1',
                 ROOT / 'epg' / 'install_extra_update_times.ps1']
        forbidden = ('ConvertFrom-Json', 'ConvertTo-Json', 'Get-FileHash',
                     'Get-ScheduledTask', 'Get-CimInstance', '$PSScriptRoot',
                     '[pscustomobject]', ' -in ', ' -Raw ')
        for file in files:
            lines = file.read_text(encoding='utf-8-sig').splitlines()
            code = '\n'.join(line for line in lines if not line.lstrip().startswith('#'))
            for item in forbidden:
                with self.subTest(script=str(file), item=item):
                    self.assertNotIn(item, code)


if __name__ == '__main__':
    unittest.main()
