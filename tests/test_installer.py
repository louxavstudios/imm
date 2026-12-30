from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from installer import enable_relaunch


class InstallerTests(TestCase):
    def test_relaunch(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'installer.iss'
            path.write_text('[Setup]\nAppName=IMM\n[Run]\nFilename: "runtime.exe"')
            enable_relaunch(path)
            script = path.read_text(encoding='utf-8-sig')
            self.assertIn('Filename: "{app}\\IMM.exe"', script)
            self.assertIn('runasoriginaluser', script)
            self.assertIn('WasInstalled := FileExists', script)
            self.assertIn("HasArgument('/RELAUNCH')", script)
            self.assertIn("not HasArgument('/NOLAUNCH')", script)
