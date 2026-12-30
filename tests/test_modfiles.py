import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from server import modfiles


class ModFilesTests(unittest.TestCase):
    def test_catalog_and_download(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            url = 'https://github.com/a/b/releases/download/v1/test.pak'
            (root/'mods.json').write_text(json.dumps({'documents':[{'fields':{'files':{'mapValue':{'fields':{'pak':{'stringValue':url}}}}}}]}))
            self.assertEqual(modfiles.catalog_file(root,url,'pak'), ('test.pak',url))
            with self.assertRaises(ValueError):
                modfiles.catalog_file(root,'https://example.com/test.pak','pak')
            body = b'fixture' + bytes.fromhex('e1126f5a') + b'footer'
            response = Mock()
            response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            response.geturl.return_value = url
            response.headers.get.return_value = str(len(body))
            response.headers.get_content_type.return_value = 'application/octet-stream'
            response.read.side_effect = [body,b'']
            with patch.object(modfiles.urllib.request,'build_opener') as opener:
                opener.return_value.open.return_value = response
                game = root/'mods'
                result = modfiles.download(game,'test.pak',url,'pak')
                self.assertTrue(result['installed'])
                self.assertEqual((game/'test.pak').read_bytes(),body)
                with self.assertRaises(FileExistsError):
                    modfiles.download(game,'test.pak',url,'pak')
                recovered = Path(modfiles.remove(game,'test.pak',root/'Recovery'))
                self.assertEqual(recovered.read_bytes(),body)
                self.assertFalse((game/'test.pak').exists())
                with self.assertRaises(ValueError):
                    modfiles.remove(game,'../test.pak',root/'Recovery')
                response.read.side_effect = [b'not a pak',b'']
                response.headers.get.return_value = None
                with self.assertRaises(ValueError):
                    modfiles.download(game,'bad.pak',url,'pak')
                self.assertEqual(list(game.iterdir()),[])

    def test_invalid_hosts(self):
        for url in ('http://github.com/a','https://github.com.evil/a','https://user@github.com/a'):
            with self.assertRaises(ValueError):
                modfiles.trusted(url)
