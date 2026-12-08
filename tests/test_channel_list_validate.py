import hashlib
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'channel_list'))
import validate_current


class ChannelListValidationTests(unittest.TestCase):
    def test_valid_docx_pointer(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            raw = b'PK\\x03\\x04fake-docx'
            digest = hashlib.sha256(raw).hexdigest()
            filename = 'ChannelList-{}-123456789abc.docx'.format(digest)
            (root / filename).write_bytes(raw)
            (root / 'current.json').write_text(
                json.dumps({'version': 1, 'file': filename, 'sha256': digest}),
                encoding='utf-8')
            self.assertTrue(pathlib.Path(validate_current.validate(root)).samefile(root / filename))
            (root / filename).write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'damaged'):
                validate_current.validate(root)

    def test_path_traversal_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / 'current.json').write_text(
                json.dumps({'version': 1, 'file': '../secret.docx',
                            'sha256': 'a' * 64}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'filename'):
                validate_current.validate(root)


if __name__ == '__main__':
    unittest.main()
