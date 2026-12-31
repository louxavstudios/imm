import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from server import graphics as g

SPEC=dict(width=1920,height=1080,hz=60,ram=16,threads=16,cpu='Ryzen 7',gpu='RTX 4060 Laptop GPU',vram=7956)

class Graphics(unittest.TestCase):
    def test_profiles(self):
        options=g.profile(**SPEC)[g.SECTION]
        self.assertEqual(options['SuperResolution'],'Quality')
        self.assertEqual(options['Effects'],'Low')
        self.assertEqual(options['FrameLimit'],'60.000000')
        self.assertEqual(options['bVolumetricClouds'],'False')
        self.assertLess(float(options['TextureStreamingPoolsize']),SPEC['vram'])
        weak=g.profile(**dict(SPEC,vram=2048,gpu='Intel',threads=4))[g.SECTION]
        self.assertNotIn('SuperResolution',weak)
        self.assertEqual(weak['Textures'],'Medium')
        self.assertEqual(g.profile(**dict(SPEC,hz=144,ram=32,gpu='RTX 4080',vram=16000))[g.SECTION]['FrameLimit'],'90.000000')
        with self.assertRaises(ValueError):
            g.edit(b'[Unknown]\nFrameLimit=100',g.profile(**SPEC))

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,LOCALAPPDATA=root), patch.object(g,'detect',return_value=SPEC), patch.object(g.game,'any_running',return_value=False) as running:
            path=Path(root)/'Icarus/Saved/Config/WindowsNoEditor/GameUserSettings.ini'
            path.parent.mkdir(parents=True)
            raw=('[ScalabilityGroups]\r\nsg.EffectsQuality=2\r\n['+g.SECTION+']\r\nEffects=High\r\nGamma=2\r\n[Other]\r\nEffects=High\r\n').encode('utf-8-sig')
            path.write_bytes(raw)
            self.assertEqual(len(g.dispatch('preview')['changes']),2)
            self.assertEqual(path.read_bytes(),raw)
            running.return_value=True
            with self.assertRaises(ValueError):
                g.dispatch('apply')
            running.return_value=False
            g.dispatch('apply')
            self.assertFalse(g.dispatch('preview')['changes'])
            self.assertIn(b'Effects=Low',path.read_bytes())
            path.write_bytes(path.read_bytes().replace(b'Gamma=2',b'Gamma=3'))
            g.dispatch('restore')
            self.assertEqual(path.read_bytes(),raw.replace(b'Gamma=2',b'Gamma=3'))
