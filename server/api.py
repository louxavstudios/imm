"""EDK entry point. No network listener or browser-facing file API."""
import ctypes
import json
from server import updater, sharing, readme, modfiles
import base64
import os
from pathlib import Path
import subprocess
import urllib.request
import urllib.parse

EXE = 'IcarusModManager.exe'
SETTINGS = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Louxav' / 'IMM' / 'folder.txt'
FEED = 'https://raw.githubusercontent.com/Jimk72/Icarus-Mod-Manager-Beta/main/BetaInfo.json'


def locate():
    home = Path.home()
    candidates = [home / 'OneDrive' / 'Apps' / 'Icarus Mod Manager',
                  home / 'Apps' / 'Icarus Mod Manager', home / 'Desktop' / 'Icarus Mod Manager']
    if os.getenv('IMM_HOME'):
        candidates.insert(0, Path(os.environ['IMM_HOME']))
    if SETTINGS.is_file():
        candidates = [Path(SETTINGS.read_text(encoding='utf8'))]
    for folder in candidates:
        if (folder / EXE).is_file():
            return folder
    raise ValueError('Choose your original Icarus Mod Manager folder using Locate IMM.')


def choose():
    from tkinter import Tk, filedialog
    window = Tk()
    window.withdraw()
    window.attributes('-topmost', True)
    try:
        selected = filedialog.askdirectory(parent=window, mustexist=True, title='Select a trusted IMM installation')
    finally:
        window.destroy()
    if selected:
        folder = Path(selected)
        if not (folder / EXE).is_file():
            raise ValueError('That folder does not contain ' + EXE)
        SETTINGS.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS.write_text(str(folder), encoding='utf8')
    return bool(selected)


def game_folder(root):
    for line in (root / 'IcarusModManager.ini').read_text(encoding='utf-8-sig').splitlines():
        key, _, value = line.partition('=')
        if key.lower() == 'icaruscontent':
            folder = Path(value.strip())
            if folder.is_absolute() and folder.name.lower() == 'content' and len(folder.drive) == 2:
                return folder / 'Paks' / 'mods'
    raise ValueError('Check the game content folder in IMM.')


def mod_folder(root, key):
    if not key or key in ('.', '..') or any(c in key for c in '\\/:*?"<>|') or key.endswith(('.', ' ')):
        raise ValueError('Invalid mod folder.')
    base = (root / 'Extracted_Mods').resolve()
    folder = (base / key).resolve()
    if folder.parent != base:
        raise ValueError('Unexpected mod location.')
    return folder


def snapshot(root):
    warnings = []

    def read(path, default, raw=False):
        try:
            contents = path.read_text(encoding='utf-8-sig')
            return contents if raw else json.loads(contents)
        except (ValueError, OSError):
            warnings.append(path.name + ' unavailable')
            return default

    extracted = read(root / 'ExtractedMods.json', {'mods': []})
    details = {}
    for entry in extracted['mods']:
        key = entry['fileName']
        detail = read(mod_folder(root, key) / (key + '.EXMOD'), None)
        if detail:
            details[key] = {field: detail.get(field) for field in ('author', 'version', 'description', 'imageURL', 'readmeURL', 'week')}
            folder = mod_folder(root, key)
            details[key]['localReadme'] = bool(readme.local_file(folder))
            for suffix in ('.png', '.jpg', '.jpeg', '.webp'):
                icon = folder / (key + suffix)
                if icon.is_file() and not icon.is_symlink() and icon.stat().st_size <= 512000:
                    mime = suffix[1:].replace('jpg', 'jpeg')
                    details[key]['art'] = 'data:image/' + mime + ';base64,' + base64.b64encode(icon.read_bytes()).decode('ascii')
                    break
            details[key]['Rows'] = [{'CurrentFile': name} for name in
                                    dict.fromkeys(row.get('CurrentFile') for row in detail.get('Rows') or []) if name]
    packages = []
    try:
        for file in game_folder(root).iterdir():
            if file.is_file() and not file.is_symlink() and file.name.lower().endswith(('.pak', '.pak.disabled')):
                info = file.stat()
                packages.append(dict(name=file.name, disabled=file.name.lower().endswith('.disabled'),
                                     size=info.st_size, modified=int(info.st_mtime * 1000)))
    except (OSError, ValueError):
        warnings.append('Game mods folder unavailable')
    history = root / 'LastMergedMods.txt'
    return dict(extracted=extracted, details=details, packages=packages, warnings=warnings,
                database=read(root / 'mods.json', {'documents': []}),
                history=read(history, '', True) if history.exists() else '')


def toggle(folder, name):
    if not name.lower().endswith(('.pak', '.pak.disabled')):
        raise ValueError('Unsupported file.')
    source = next((p for p in folder.iterdir() if p.name == name and p.is_file() and not p.is_symlink()), None)
    if not source:
        raise ValueError('Package changed. Refresh first.')
    target = source.with_name(name[:-9] if name.lower().endswith('.disabled') else name + '.disabled')
    if target.exists():
        raise FileExistsError('Destination already exists. Inspect the mods folder.')
    # Windows rename fails atomically if the target appears in the meantime.
    source.rename(target)
    return {'message': 'Renamed to ' + target.name}


def powershell(root, script):
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    return subprocess.check_output([str(shell), '-NoProfile', '-NonInteractive', '-Command', script],
                                   cwd=root, creationflags=subprocess.CREATE_NO_WINDOW, timeout=12, text=True).strip()


def message_box(text, flags):
    user = ctypes.windll.user32
    user.GetActiveWindow.restype = ctypes.c_void_p
    owner = ctypes.c_void_p(user.GetActiveWindow())
    return user.MessageBoxW(owner, text, 'IMM • Louxav Studio', flags)


def ask(text):
    return message_box(text, 0x124) == 6


def dispatch(request):
    action = request['action']
    if action == 'report':
        message_box(str(request['text'])[:3000], 0x10 if request.get('error') else 0x40)
        return {}
    if action == 'mirror':
        return updater.update(request['operation'], ask)
    if action == 'readme_window':
        return readme.window_info()
    if action == 'readme_end':
        return readme.end_window(request['id'])
    if action == 'readme_link':
        url = urllib.parse.urlsplit(request['url'])
        if url.scheme != 'https' or not url.hostname or url.username or url.password:
            raise ValueError('Only HTTPS documentation links are supported.')
        os.startfile(url.geturl())
        return {}
    if action == 'readme_status':
        return readme.status(request['id'])
    if action == 'download_status':
        return modfiles.status(request['id'])
    if action == 'choose':
        return choose()
    root = locate()
    if action == 'readme':
        folder = mod_folder(root, request['key']) if request.get('key') else None
        return readme.start_window(folder, request.get('url', ''), request.get('name', 'Readme'))
    if action == 'download':
        kind = request['kind']
        name, url = modfiles.catalog_file(root, request['url'], kind)
        if kind == 'pak':
            folder = game_folder(root)
            if not folder.parent.is_dir():
                raise ValueError('Icarus Paks folder was not found.')
            if not ask('Install ' + name + ' directly in the game mods folder?\n\nClose Icarus and original IMM first. Unmerged PAKs may conflict with other mods.'):
                return None
        else:
            folder = SETTINGS.parent / 'Downloads'
            folder.parent.mkdir(parents=True, exist_ok=True)
        return modfiles.start(folder, name, url, kind)
    if action == 'remove_package':
        folder = game_folder(root)
        name = modfiles.package(folder, request['name']).name
        warning = '\n\nThis is the merged package; removing it removes all mods bundled in it from the game.' if name.lower().startswith('imm_merged_mod') else ''
        if not ask('Remove ' + name + ' from the game mods folder?\n\nClose Icarus and original IMM first. The file will be moved to a recovery folder.' + warning):
            return None
        return modfiles.remove(folder, name, SETTINGS.parent / 'RemovedMods')
    if action == 'config':
        return sharing.transfer(root, request)
    if action == 'library':
        return snapshot(root)
    if action in ('version', 'updates'):
        version = powershell(root, "(Get-Item -LiteralPath '.\\IcarusModManager.exe').VersionInfo.FileVersion")
        result = {'installed': version.removesuffix('.0') if version.count('.') == 3 else version}
        if action == 'updates':
            with urllib.request.urlopen(FEED, timeout=8) as response:
                info = json.load(response)
            result['latest'] = next(item['version'] for item in info['tools'] if item['name'] == 'Icarus Mod Manager Beta')
        return result
    if action == 'toggle':
        name = request['name']
        verb = 'Enable' if name.lower().endswith('.disabled') else 'Disable'
        if not ask(verb + ' ' + name + '?\n\nClose Icarus and the original IMM before renaming this package.'):
            return {'message': 'No changes made.'}
        return toggle(game_folder(root), name)
    if action == 'folder':
        os.startfile(str(mod_folder(root, request['key']) if request.get('key') else game_folder(root)))
    elif action == 'game':
        os.startfile('steam://rungameid/1149460')
    elif action == 'manager':
        if powershell(root, "if (Get-Process IcarusModManager -ErrorAction SilentlyContinue) { 'running' }"):
            raise ValueError('IMM is already running. Switch to its window.')
        subprocess.Popen([str(root / EXE)], cwd=root)
    else:
        raise ValueError('Unknown desktop action.')
    return {}


def handle_message(message):
    try:
        return json.dumps({'result': dispatch(json.loads(message))})
    except Exception as error:
        return json.dumps({'error': str(error)})
