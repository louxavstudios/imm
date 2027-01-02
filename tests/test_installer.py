from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from installer import enable_relaunch


class InstallerTests(TestCase):
    def test_relaunch(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'installer.iss'
            path.write_text('[Setup]\nAppName=IMM\nDefaultDirName={autopf}\\IMM\n[Icons]\nName: "{group}\\IMM"; Filename: "{app}\\IMM.exe"\nName: "{autodesktop}\\IMM"; Filename: "{app}\\IMM.exe"\n[Run]\nFilename: "runtime.exe"')
            enable_relaunch(path)
            script = path.read_text(encoding='utf-8-sig')
            self.assertIn('Filename: "{app}\\Icarus Launcher.exe"', script)
            self.assertIn(r'DefaultDirName={autopf}\IMM',script)
            self.assertIn(r'Name: "{group}\Icarus Launcher"',script)
            self.assertIn(r'Name: "{autodesktop}\Icarus Launcher"',script)
            self.assertIn('runasoriginaluser', script)
            self.assertIn('WasInstalled := FileExists', script)
            self.assertIn("HasArgument('/RELAUNCH')", script)
            self.assertIn("not HasArgument('/NOLAUNCH')", script)
