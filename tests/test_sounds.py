import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from server import api

class Sounds(unittest.TestCase):
    def test_saved_mute(self):
        with tempfile.TemporaryDirectory() as root, patch.object(api,'SETTINGS',Path(root)/'folder.txt'):
            api.save_preferences({'favourites':['one']})
            self.assertFalse(api.dispatch(dict(action='sounds')))
            api.dispatch(dict(action='sounds',muted=True))
            self.assertTrue(api.dispatch(dict(action='sounds')))
            self.assertEqual(api.preferences()['favourites'],['one'])
            with self.assertRaises(ValueError):
                api.dispatch(dict(action='sounds',muted='false'))
            self.assertFalse(api.dispatch(dict(action='sounds',muted=False)))
