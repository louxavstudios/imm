import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from server import library, setup_imm


class Updates(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=root=Path(temp.name)
        self.game=root/'game'
        self.game.mkdir()
        self.target=self.game/'old.pak.disabled'
        self.target.write_bytes(b'original')
        self.old=root/'Extracted_Mods'/'old'
        self.old.mkdir(parents=True)
        (self.old/'original.txt').write_text('original')
        library.save_index(root,dict(mods=[dict(fileName='old',name='One',version='1')]))
        url='https://github.com/org/repo/releases/download/v2/new.pak'
        fields=dict(name=dict(stringValue='One'),version=dict(stringValue='2'),
                    files=dict(mapValue=dict(fields=dict(pak=dict(stringValue=url)))))
        self.catalog=dict(documents=[dict(name='mods/one',fields=fields)])
        with patch.object(setup_imm,'catalog',return_value=self.catalog):
            setup_imm.refresh_catalog(root)
        self.request=dict(version='2',origin=dict(id='mods/one',version='2'),key='old',
                          package=self.target.name,size=8,modified=int(self.target.stat().st_mtime*1000),kind='pak',url=url)

    def test_invalid_catalog_keeps_cache(self):
        with patch.object(setup_imm,'catalog',return_value=dict(documents=[])),self.assertRaises(ValueError):
            setup_imm.refresh_catalog(self.root)
        self.assertEqual(library.read(self.root/'mods.json'),self.catalog)

    def update(self):
        def download(folder,name,*args):
            folder.mkdir()
            (folder/name).write_bytes(b'new'+bytes.fromhex('e1126f5a'))
        with patch.object(library.modfiles,'download',download),patch.object(library,'extract_package',lambda r,p,f:f.mkdir()),patch.object(library,'clean_package',lambda r,p,w:p):
            return library.update_mod(self.root,self.game,self.request,self.root/'backups')

    def test_update_both(self):
        self.assertEqual(self.update()['installed_name'],self.target.name)
        self.assertTrue(self.target.read_bytes().startswith(b'new'))
        self.assertEqual(library.index(self.root)['mods'][0]['version'],'2')
        self.assertTrue((self.old.parent/'new'/'new.EXMOD').exists())
        self.assertEqual(next((self.root/'backups').glob('*/old.pak.disabled')).read_bytes(),b'original')

    def test_rollback(self):
        with patch.object(library,'save_index',side_effect=OSError),self.assertRaises(OSError):
            self.update()
        self.assertEqual(self.target.read_bytes(),b'original')
        self.assertTrue((self.old/'original.txt').is_file())
        self.assertFalse((self.old.parent/'new').exists())
