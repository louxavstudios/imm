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
NAME = 'IMM-Setup-0.0.38'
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

# Inline Ecxo's module for WebView2 file origins without changing its source.
pages = SDK / 'ui/pages'
# Bundle the two launcher sounds so the packaged UI can play them offline.
import base64
import urllib.request
sounds=pages/'sounds.js'
script=sounds.read_text(encoding='utf8')
sources=[]
for number in (100026,100027):
    url=f'https://api.louxav.com/cdn/louxav/bucket/assets/{number}.mp3'
    try:
        with urllib.request.urlopen(url,timeout=15) as response:
            audio=response.read(2000001)
        if not 32<len(audio)<=2000000 or not (audio.startswith(b'ID3') or audio[0]==255):
            raise ValueError('Invalid audio')
        sources.append('data:audio/mpeg;base64,'+base64.b64encode(audio).decode('ascii'))
        print('Bundled sound',number,len(audio))
    except (OSError,ValueError) as error:
        print('Using online sound',number,str(error))
        sources.append(url)
script=script.replace("['100026','100027'].map(id=>",repr(sources)+".map(url=>").replace("new Audio('https://api.louxav.com/cdn/louxav/bucket/assets/'+id+'.mp3')","new Audio(url)")
sounds.write_text(script,encoding='utf8')
index = pages / 'index.html'
entry = index.read_text(encoding='utf8')
module = (pages / 'Notification.js').read_text(encoding='utf8')
statement = 'import { Notification } from "./Notification.js";'
assert entry.count(statement) == 1
index.write_text(entry.replace(statement, module), encoding='utf8')

shutil.copyfile(ROOT / 'imm.ico', SDK / 'imm.ico')
shutil.copyfile(ROOT / 'properties.config', SDK / 'properties.config')

# Start Menu shortcuts may start with a different working directory.
main = SDK / 'engine/main.cpp'
source = main.read_text(encoding='utf8')
source = patch_edk(source)
header = SDK / 'engine/webview.h'
engine = header.read_text(encoding='utf8')
from adblock import extend_webview
header.write_text(extend_webview(engine),encoding='utf8')
main.write_text(source, encoding='utf8')
reader = SDK / 'ui/modals/readme.html'
reader.write_text(compile_readme(reader.read_text(encoding='utf8'),
                                 script+'\n'+(ROOT / 'ui/pages/readme.js').read_text(encoding='utf8')), encoding='utf8')
if 'IMM_DESKTOP_STARTUP' not in source:
    source = source.replace('int main() {', r'''int main() {
    // IMM_DESKTOP_STARTUP
    if (!_wgetenv(L"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"))
        SetEnvironmentVariableW(L"WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", L"--autoplay-policy=no-user-gesture-required");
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
    for name in ('server/__init__.py', 'server/api.py', 'server/updater.py', 'server/library.py', 'server/setup_imm.py', 'server/game.py', 'server/graphics.py', 'server/atlas.py', 'server/balances.py', 'server/cheats.py', 'server/loader.py', 'server/official_hashes.py', 'server/readme.py', 'server/modfiles.py', 'ui/pages/missing.jpg', 'ui/pages/sounds.js', 'ui/pages/index.html',
                 'ui/modals/readme.html', 'ui/modals/properties.config', 'ui/pages/icons.js', 'ui/pages/material-license.txt', 'ui/pages/readme.js', 'ui/pages/model.js', 'ui/pages/atlas.js', 'ui/pages/Notification.js', 'ui/pages/app.js', 'ui/pages/style.css'):
        assert pak.read(name), name
    assert b'invokeBridge' in pak.read('ui/pages/app.js')
    assert b'function markdown' in pak.read('ui/modals/readme.html')
subprocess.run([str(dist / 'Standalone/python.exe'), '-c',
                "import sys; sys.path.insert(0,'app.pak'); from server import api, balances, atlas; "
                "assert 'error' in api.handle_message('{}')"], cwd=dist / 'Standalone', check=True)
