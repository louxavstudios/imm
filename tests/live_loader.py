"""Check the pinned archive on a disposable game tree. Never execute its contents."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import loader, cheats

with tempfile.TemporaryDirectory() as temp:
    root=Path(temp)
    win=root/'Binaries/Win64'
    win.mkdir(parents=True)
    (win/'Icarus-Win64-Shipping.exe').touch()
    with patch.object(cheats,'channel',return_value=root/'Session'):
        loader.install(root/'Content')
        assert (win/'ue4ss/Mods/shared/UEHelpers/UEHelpers.lua').is_file()
        assert 'already installed' in loader.install(root/'Content')
        print('Verified UE4SS and companion setup')
