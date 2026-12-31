import hashlib
import io
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from server import updater


class UpdateTests(TestCase):
    def setUp(self):
        self.body = b'MZfixture'
        self.asset = dict(name='IMM-Setup-0.0.32.exe', size=len(self.body),
                          digest='sha256:' + hashlib.sha256(self.body).hexdigest())
        self.info = dict(tag_name='0.0.32', assets=[self.asset])

    def check(self):
        with patch.object(updater, 'open_public', return_value=io.BytesIO(json.dumps(self.info).encode())) as fetch:
            result = updater.release()
            fetch.assert_called_once_with(updater.API, 'application/vnd.github+json')
            return result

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
        with patch.object(updater, 'open_public', return_value=io.BytesIO(self.body)) as fetch:
            result = updater.download(info)
            fetch.assert_called_once_with(updater.DOWNLOAD + info['tag'] + '/' + info['name'], 'application/octet-stream')
            self.assertEqual(result['path'].read_bytes(), self.body)
            with patch.object(updater.subprocess, 'Popen') as launch:
                updater.launch_installer(result)
                self.assertIn('/RELAUNCH', launch.call_args.args[0])
                result['path'].write_bytes(b'MZtampered')
                with self.assertRaises(ValueError):
                    updater.launch_installer(result)
                launch.assert_called_once()
            result['path'].unlink()
            result['path'].parent.rmdir()
        for body in (b'MZinvalid', b'MZwrong-size-more-data', b'MZ'):
            with patch.object(updater, 'open_public', return_value=io.BytesIO(body)):
                with self.assertRaises(ValueError):
                    updater.download(info)

    def test_cancel(self):
        with patch.object(updater, '_state', self.check()):
            self.assertEqual(updater.update('install', lambda text: False)['status'], 'deferred')

    def test_no_credentials_and_redirects(self):
        with patch.object(updater.urllib.request, 'build_opener') as opener:
            updater.open_public(updater.API, 'application/vnd.github+json')
            request = opener.return_value.open.call_args.args[0]
            self.assertIsNone(request.get_header('Authorization'))
        for url in ('https://github.com.example.com/asset', 'http://github.com/asset', 'https://user@github.com/asset'):
            with self.assertRaises(ValueError):
                updater.trusted_url(url)
        self.assertEqual(updater.trusted_url('https://release-assets.githubusercontent.com/asset'),
                         'https://release-assets.githubusercontent.com/asset')
