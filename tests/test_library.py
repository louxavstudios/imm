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

    def test_batch_install_and_recover(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            game=root/'mods'
            game.mkdir()
            for key in ['First','Second']:
                source=root/key
                source.mkdir()
                (source/(key+'.EXMOD')).write_text('{"Rows":[]}')
                (source/(key+'.pak')).write_bytes(bytes.fromhex('e1126f5a'))
                library.add(root,[({'fileName':key},source)])
            (game/'keep.txt').write_text('keep')
            with patch.object(api,'SETTINGS',root/'settings'), patch.object(api,'locate',return_value=root), patch.object(api,'game_folder',return_value=game), patch.object(api,'ask',return_value=True):
                def run(action):
                    job=api.dispatch(dict(action=action,entries=[dict(key='First'),dict(key='Second')]))
                    api.modfiles.jobs[job].result(timeout=10)
                    return api.dispatch(dict(action='download_status',id=job))
                self.assertIn('Installed 2',run('install_all'))
                self.assertIn('Skipped 2',run('install_all'))
                api.toggle(game,'First.pak')
                self.assertIn('Uninstalled 2',run('uninstall_all'))
                self.assertEqual(list(game.iterdir()),[game/'keep.txt'])
                self.assertEqual(len(library.index(root)['mods']),2)
                self.assertEqual(len(list((root/'RemovedMods').rglob('*.pak*'))),2)
                with patch.object(api,'ask',return_value=False):
                    self.assertIsNone(api.dispatch(dict(action='install_all',entries=[dict(key='First')])))

class RecipeConflict(unittest.TestCase):
    def test_only_known_stale_recipes_are_omitted(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            path=folder/library.RECIPES
            path.parent.mkdir(parents=True)
            path.write_bytes(b'x'*3813692)
            doc={'fileName':'UnlockTechWithoutMission','Rows':[{'CurrentFile':'Talents-D_Talents.json'}]}
            self.assertFalse(library.stale_table(folder,doc))
            with patch.object(library,'STALE_RECIPES',library.hashlib.sha256(path.read_bytes()).hexdigest()):
                self.assertTrue(library.stale_table(folder,doc))
                doc['Rows'].append({'CurrentFile':'Crafting-D_ProcessorRecipes.json'})
                self.assertFalse(library.stale_table(folder,doc))
