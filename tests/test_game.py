from unittest import TestCase
from unittest.mock import patch
from server import game


class GameTests(TestCase):
    def test_states(self):
        with patch.object(game,'processes',return_value={}) as processes, patch.object(game.os,'startfile') as start:
            self.assertEqual(game.launch(None),'starting')
            start.assert_called_once_with('steam://rungameid/1149460')
            processes.return_value={1:'icarus.exe'}
            self.assertEqual(game.state(None),'starting')
            processes.return_value[2]='icarus-win64-shipping.exe'
            self.assertEqual(game.launch(None),'running')
            self.assertEqual(game.stop(None,lambda _:False),'running')
            start.assert_called_once()
