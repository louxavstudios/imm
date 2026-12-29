import hashlib
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from server import updater


class UpdateTests(TestCase):
    def setUp(self):
        self.body = b'MZfixture'
        self.asset = dict(name='IMM-Setup-0.0.10.exe', digest='sha256:' + hashlib.sha256(self.body).hexdigest())
        self.info = dict(tag_name='0.0.10', assets=[self.asset])

    def check(self):
        with patch.object(updater, 'github', return_value=json.dumps(self.info)):
            return updater.release()

    def test_versions(self):
        self.assertEqual(self.check()['status'], 'available')
        self.info['tag_name'] = '0.0.1'
        self.assertEqual(self.check()['status'], 'current')
        self.info['tag_name'] = 'bad'
        with self.assertRaises(ValueError):
            self.check()

    def test_invalid_asset(self):
        self.asset['digest'] = None
        with self.assertRaises(ValueError):
            self.check()

    def test_download(self):
        info = self.check()
        def fake(*args):
            (Path(args[-1]) / info['name']).write_bytes(self.body)
        with patch.object(updater, 'github', side_effect=fake):
            result = updater.download(info)
            self.assertEqual(result['path'].read_bytes(), self.body)
            result['path'].unlink()
            result['path'].parent.rmdir()
            self.body += b'changed'
            with self.assertRaises(ValueError):
                updater.download(info)

    def test_cancel(self):
        with patch.object(updater, '_state', self.check()):
            self.assertEqual(updater.update('install', lambda text: False)['status'], 'deferred')
