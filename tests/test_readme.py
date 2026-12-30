import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from server import readme


class TestReadme(unittest.TestCase):
    def test_urls(self):
        for kind in ('blob', 'tree', 'raw'):
            self.assertEqual(readme.raw_url(f'https://github.com/a/b/{kind}/main/README.md?raw=true'),
                             'https://raw.githubusercontent.com/a/b/main/README.md')
        for url in ('file:///C:/secret.txt', 'http://github.com/a/b/blob/main/a.md',
                    'https://raw.githubusercontent.com.evil/a/b/main/a.md', 'https://github.com/a/b'):
            with self.assertRaises(ValueError):
                readme.raw_url(url)

    def test_local(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'Data.txt').write_text('not a readme')
            self.assertIsNone(readme.local_file(folder))
            (folder / 'Readme (old).txt').write_text('old')
            (folder / 'README.md').write_bytes(b'# test')
            self.assertEqual(readme.read(folder, '')['text'], '# test')
            self.assertEqual(readme.local_file(folder).name, 'README.md')

    def test_remote(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.headers.get_content_type.return_value = 'text/plain'
        response.read.return_value = b'# Documentation'
        with patch.object(readme.urllib.request, 'build_opener') as opener:
            opener.return_value.open.return_value = response
            result = readme.read(None, 'https://github.com/a/b/blob/main/README.md')
            self.assertEqual(result['text'], '# Documentation')
            response.headers.get_content_type.return_value = 'text/html'
            with self.assertRaises(ValueError):
                readme.read(None, 'https://github.com/a/b/blob/main/README.md')

    def test_encoding(self):
        self.assertEqual(readme.decode('héllo'.encode('utf-16')), 'héllo')
        for content in (b'\0binary', b'a' * (readme.LIMIT + 1)):
            with self.assertRaises(ValueError):
                readme.decode(content)

    def test_native_session(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            (folder/'README.md').write_text('# Native')
            key=readme.start_window(folder,'','Example')
            self.assertEqual(readme.window_info(),{'id':key,'name':'Example'})
            with self.assertRaises(ValueError):
                readme.start_window(folder,'','Other')
            readme.jobs[key].result(timeout=5)
            self.assertEqual(readme.status(key)['text'],'# Native')
            readme.end_window(key)
            with self.assertRaises(ValueError):
                readme.window_info()
