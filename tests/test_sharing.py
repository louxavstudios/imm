import json
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from server import sharing


class ShareTests(TestCase):
    def setUp(self):
        self.data = dict(format=sharing.FORMAT, mods=[
            dict(name='Mod à deux', author='A', version='2'),
            dict(name='Other', author='B', version='1')], options=['MergeOption-Test'])

    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(sharing, 'pick', return_value=root / 'config.txt'), patch.dict('os.environ', {'LOCALAPPDATA': tmp}):
                for write, read in [('save', 'open'), ('apply', 'load')]:
                    sharing.transfer(root, dict(mode=write, config=self.data))
                    self.assertEqual(sharing.transfer(root, dict(mode=read)), self.data)
                self.assertIsNone(sharing.transfer(root / 'other', dict(mode='load')))
            with patch.object(sharing, 'clipboard') as clip:
                sharing.transfer(root, dict(mode='copy', config=self.data))
                clip.return_value = clip.call_args.args[0]
                self.assertEqual(sharing.transfer(root, dict(mode='paste')), self.data)

    def test_untrusted_input(self):
        self.data['mods'][0]['download'] = 'untrusted'
        self.assertNotIn('download', sharing.parse(json.dumps(self.data))['mods'][0])
        self.data['mods'] *= 2
        for payload in ['bad data', '{}', json.dumps(self.data), ' ' * (sharing.LIMIT + 1)]:
            with self.assertRaises(ValueError):
                sharing.parse(payload)
