"""Build the desktop installer with a clean, pinned EDK checkout."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
from installer import enable_relaunch
from modal import compile_readme, patch_edk

ROOT = Path(__file__).resolve().parent
SDK = ROOT / 'sdk'
REV = 'c0b09d61cab179feecb1cb166ed3cccb740d5ad0'
NAME = 'IMM-Setup-0.0.18'
subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'artwork.ps1')], check=True)
subprocess.run(['pwsh', '-NoProfile', '-File', str(ROOT / 'icon.ps1')], check=True)
if not SDK.exists():
    subprocess.run(['git', 'clone', '--no-checkout', 'https://github.com/ecxogames/edk.git', str(SDK)], check=True)
    subprocess.run(['git', 'checkout', '--detach', REV], cwd=SDK, check=True)
os.chdir(SDK)
if subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != REV:
    raise RuntimeError('Use the pinned EDK checkout in sdk/')
for folder in ('ui', 'server', 'private', 'public'):
    dest = SDK / folder
    if dest.exists():
        if dest.resolve().parent != SDK.resolve():
            raise RuntimeError('Unexpected SDK directory')
        # Keep the upstream samples outside the set of packaged modules.
        backup = SDK / '.edk' / 'samples' / folder
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            dest.rename(backup)
    if (ROOT / folder).exists():
        shutil.copytree(ROOT / folder, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__'))

shutil.copyfile(ROOT / 'imm.ico', SDK / 'imm.ico')
shutil.copyfile(ROOT / 'properties.config', SDK / 'properties.config')

# Start Menu shortcuts may start with a different working directory.
main = SDK / 'engine/main.cpp'
source = main.read_text(encoding='utf8')
source = patch_edk(source)
header = SDK / 'engine/webview.h'
engine = header.read_text(encoding='utf8')
marker = '  virtual ~win32_edge_engine() {'
if 'imm_resize_map' not in engine:
    if engine.count(marker) != 1:
        raise RuntimeError('Unexpected EDK WebView2 controller.')
    engine = engine.replace(marker, """
  bool imm_resize_map(bool visible) {
    if (!m_controller || !m_webview) return false;
    resize_widget();
    m_controller->put_IsVisible(visible);
    return true;
  }
""" + marker)
    engine = engine.replace('    embed(m_window, debug, cb);','    if (!embed(m_window, debug, cb)) return;')
    rule = '      if (web_url && !local_app) {'
    if engine.count(rule) != 1:
        raise RuntimeError('Unexpected EDK navigation policy.')
    engine = engine.replace(rule, """      const bool atlas = GetPropW(m_window,L"IMM_Atlas") != nullptr;
      if (atlas && target.rfind(L"https://pindrop.gg/icarus/", 0) != 0) {
        args->put_Cancel(TRUE);
      } else if (!atlas && web_url && !local_app) {""")
    header.write_text(engine,encoding='utf8')
main.write_text(source, encoding='utf8')
reader = SDK / 'ui/modals/readme.html'
reader.write_text(compile_readme(reader.read_text(encoding='utf8'),
                                 (ROOT / 'ui/pages/readme.js').read_text(encoding='utf8')), encoding='utf8')
if 'IMM_DESKTOP_STARTUP' not in source:
    source = source.replace('int main() {', r'''int main() {
    // IMM_DESKTOP_STARTUP
    wchar_t imagePath[32768] = {};
    if (GetModuleFileNameW(nullptr, imagePath, 32768)) {
        std::wstring image(imagePath);
        SetCurrentDirectoryW(image.substr(0, image.find_last_of(L"\\/")).c_str());
    }
    if (const wchar_t* local = _wgetenv(L"LOCALAPPDATA")) {
        std::wstring profile = std::wstring(local) + L"\\Louxav\\IMM\\WebView2";
        SetEnvironmentVariableW(L"WEBVIEW2_USER_DATA_FOLDER", profile.c_str());
    }
''', 1)
    main.write_text(source, encoding='utf8')

sys.path.insert(0, str(SDK))
from engine.tooling import build, setup, frontend
# This UI uses plain CSS and JS. Keep relative links intact instead of
# compiling the upstream example project's Tailwind bundle.
frontend._tailwind_enabled = lambda: False
frontend.ensure_frontend_dependencies = lambda **kwargs: None
# The backend only imports the standard library.
def install_dependencies(dist, lines):
    if build.has_installable_requirements(lines):
        raise RuntimeError('Review runtime requirements before adding third-party dependencies')
build._install_embedded_requirements = install_dependencies
if not Path('engine/webview2/WebView2.h').exists():
    setup.download_webview2_headers()
if not build.find_inno_setup():
    raise RuntimeError('Install Inno Setup 6 first.')
build.choose_installer_name = lambda title: NAME
build.build_installer()
dist = SDK / 'dist'
enable_relaunch(dist / 'installer.iss')
subprocess.run([build.find_inno_setup(), str(dist / 'installer.iss')], check=True)
assert (dist / (NAME + '.exe')).read_bytes()[:2] == b'MZ'
with zipfile.ZipFile(dist / 'Standalone/app.pak') as pak:
    for name in ('server/__init__.py', 'server/api.py', 'server/updater.py', 'server/library.py', 'server/setup_imm.py', 'server/game.py', 'server/cheats.py', 'server/loader.py', 'server/official_hashes.py', 'server/readme.py', 'server/modfiles.py', 'ui/pages/missing.jpg', 'ui/pages/index.html',
                 'ui/modals/readme.html', 'ui/modals/properties.config', 'ui/pages/icons.js', 'ui/pages/material-license.txt', 'ui/pages/readme.js', 'ui/pages/model.js', 'ui/pages/app.js', 'ui/pages/style.css'):
        assert pak.read(name), name
    assert b'invokeBridge' in pak.read('ui/pages/app.js')
    assert b'function markdown' in pak.read('ui/modals/readme.html')
subprocess.run([str(dist / 'Standalone/python.exe'), '-c',
                "import sys; sys.path.insert(0,'app.pak'); from server import api; "
                "assert 'error' in api.handle_message('{}')"], cwd=dist / 'Standalone', check=True)
