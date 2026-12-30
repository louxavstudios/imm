import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from server import library, api


class LibraryTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base/'imm'
            root.mkdir()
            source = base/'source'
            source.mkdir()
            (source/'One.EXMOD').write_text('{"Rows":[]}')
            (source/'info.txt').write_text('notes')
            pak = b'fixture' + bytes.fromhex('e1126f5a')
            (source/'One.pak').write_bytes(pak)
            library.add(root,[({'fileName':'One'},source)])
            game = base/'mods'
            library.perform(root,game,dict(action='install_saved',key='One'))
            (game/'Unrelated.pak').write_bytes(b'other')
            archive = base/'library.zip'
            self.assertEqual(library.export_zip(root,archive),1)
            with zipfile.ZipFile(archive) as z:
                self.assertNotIn('Unrelated.pak',str(z.namelist()))
            library.remove(root,'One',base/'recovery')
            self.assertEqual((game/'One.pak').read_bytes(),pak)
            self.assertEqual(library.import_zip(root,archive),1)
            self.assertEqual(library.import_zip(root,archive),0)
            self.assertEqual((root/'Extracted_Mods/One/info.txt').read_text(),'notes')
            with zipfile.ZipFile(archive,'w') as z:
                z.writestr('../bad.txt','bad')
            with self.assertRaises(ValueError):
                library.import_zip(root,archive)

    def test_build(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = root/'data/Inventory'
            base.mkdir(parents=True)
            (base/'D_Items.json').write_text('{"Rows":[{"Name":"A","Count":1,"Keep":true}]}')
            folder = root/'sample'
            folder.mkdir()
            (folder/'One.EXMOD').write_text('{"Rows":[{"CurrentFile":"Inventory-D_Items.json","File_Items":[{"Name":"A","Count":5}]}]}')
            with patch.object(library,'unreal') as pack:
                library.build(root,folder,'One',root)
                pack.assert_called_once()
            self.assertEqual(library.read(root/'Content/data/Inventory/D_Items.json')['Rows'][0],dict(Name='A',Count=5,Keep=True))

    def test_elevation(self):
        with patch.object(api.ctypes.windll.shell32,'IsUserAnAdmin',return_value=0):
            self.assertFalse(api.dispatch({'action':'can_open_manager'}))
            with patch.object(api,'locate',return_value=Path.cwd()), self.assertRaises(ValueError):
                api.dispatch({'action':'manager'})
