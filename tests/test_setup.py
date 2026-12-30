import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from server import api, setup_imm


class SetupTests(TestCase):
    def test_first_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            game=root/'Content'
            (game/'Paks').mkdir(parents=True)
            def extract(root,source,flag,dest):
                (dest/'table.json').write_text('{}')
            with patch.object(setup_imm,'catalog',return_value={'documents':[]}), patch.object(setup_imm.library,'unreal',side_effect=extract):
                setup_imm.initialize(root,game)
            self.assertTrue((root/'data/table.json').exists())
            self.assertEqual(api.game_folder(root),game/'Paks/mods')

    def test_favourites(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(api,'SETTINGS',Path(temp)/'folder.txt'):
            api.dispatch(dict(action='favourite',id='mod',on=True))
            self.assertEqual(api.preferences()['favourites'],['mod'])
            api.dispatch(dict(action='favourite',id='mod',on=False))
            self.assertEqual(api.preferences()['favourites'],[])
