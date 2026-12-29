import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from server import api


class TestIMM(unittest.TestCase):
    def test_library(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'ExtractedMods.json').write_text('{"mods":[{"fileName":"Example"}]}')
            (root / 'mods.json').write_text('{"documents":[]}')
            folder = root / 'Extracted_Mods' / 'Example'
            folder.mkdir(parents=True)
            (folder / 'Example.EXMOD').write_text('{"Rows":[{"CurrentFile":"Test.json"}]}')
            with patch.object(api, 'locate', return_value=root):
                data = json.loads(api.handle_message('{"action":"library"}'))['result']
                self.assertEqual(data['details']['Example']['Rows'][0]['CurrentFile'], 'Test.json')
                self.assertIn('error', json.loads(api.handle_message('{"action":"invalid"}')))
            with self.assertRaises(ValueError):
                api.mod_folder(root, '../other')

    def test_packages(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / 'Example.pak', root / 'Example.pak.disabled'
            source.write_bytes(b'test')
            api.toggle(root, source.name)
            self.assertEqual(target.read_bytes(), b'test')
            api.toggle(root, target.name)
            target.write_bytes(b'other')
            with self.assertRaises(FileExistsError):
                api.toggle(root, source.name)
            self.assertEqual(source.read_bytes(), b'test')
            self.assertEqual(target.read_bytes(), b'other')
            for name in ('../Example.pak', 'Example.ini'):
                with self.assertRaises(ValueError):
                    api.toggle(root, name)
