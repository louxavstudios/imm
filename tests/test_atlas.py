import tempfile
import json
from pathlib import Path
import unittest
from server import atlas, balances


class AtlasTests(unittest.TestCase):
    def test_steam_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'loginusers.vdf'
            account='12345678901234567'
            path.write_text(f'"{account}"\n{{\n"PersonaName" "Pilot"\n}}')
            self.assertEqual(balances.steam_names([account],path),{account:'Pilot'})
            self.assertEqual(balances.steam_names([],path),{})

    def test_categories(self):
        self.assertEqual(len(atlas.WORLDS),13)
        self.assertEqual(atlas.classify('BP_QuestMarker_C','WB_LavaHunter'),'boss')
        self.assertEqual(atlas.classify('BP_EdenStationLandingPad_Player_C','Eden'),'eden')
        self.assertEqual(atlas.classify('BP_CaveEntrance_AC_C','Entry'),'cave')
        self.assertIsNone(atlas.classify('BP_CaveStaticMesh_C','Cave'))

    def test_cave_entrances(self):
        for cls in ('BP_Cave_C','BP_CaveInstance_C'):
            self.assertEqual(atlas.classify(cls,'Cave'),'cave_parent')
        x,y,z=atlas.entrance_position((200,100,50),(0,90,0),(10,0,3))
        self.assertAlmostEqual(x,200)
        self.assertAlmostEqual(y,110)
        self.assertAlmostEqual(z,53)

    def test_bad_map(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/'test.umap'
            file.write_bytes(b'malformed')
            with self.assertRaises(ValueError):
                list(atlas.actors(file))


class WalletTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.account='12345678912345678'
        self.path=self.base/self.account/'Profile.json'
        self.path.parent.mkdir()
        self.original=json.dumps(dict(UserID=self.account,Talents=[42],MetaResources=[
            dict(MetaRow='Exotic_red',Count=15),dict(MetaRow='Refund',Count=1)])).encode()
        self.path.write_bytes(self.original)

    def apply(self,changes,ask=lambda _:True,idle=lambda:True):
        return balances.apply(self.base,self.account,changes,ask,idle)

    def test_wallet(self):
        self.apply({key:50 for key in balances.FUNDS})
        saved=json.loads(self.path.read_bytes())
        self.assertEqual(saved['Talents'],[42])
        self.assertEqual(len(saved['MetaResources']),7)
        self.assertEqual([r['Count'] for r in saved['MetaResources']],[50,1,50,50,50,50,50])
        self.assertEqual(next((self.path.parent/'IMM Backups').glob('*.json')).read_bytes(),self.original)

    def test_cancel_invalid_or_running(self):
        self.apply({'Credits':0},ask=lambda _:False)
        for invalid in ({'Credits':-1},{'Credits':2**31},{'Credits':True},{'Refund':1}):
            with self.assertRaises(ValueError):
                self.apply(invalid)
        for states in ([False],[True,False]):
            with self.assertRaises(ValueError):
                self.apply({'Credits':1},idle=iter(states).__next__)
        self.assertEqual(self.path.read_bytes(),self.original)

    def test_save_changed_after_confirmation(self):
        def changed(_):
            self.path.write_bytes(b'changed')
            return True
        with self.assertRaises(ValueError):
            self.apply({'Credits':75},ask=changed)
        self.assertEqual(self.path.read_bytes(),b'changed')
