"""EDK entry point. No network listener or browser-facing file API."""
import ctypes
from concurrent.futures import ThreadPoolExecutor
catalog_worker=ThreadPoolExecutor(max_workers=1)
catalog_jobs={}
import json
from server import updater, library, readme, modfiles, setup_imm, game as game_control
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
    candidates = [SETTINGS.parent/'Official IMM', home / 'OneDrive' / 'Apps' / 'Icarus Mod Manager',
                  home / 'Apps' / 'Icarus Mod Manager', home / 'Desktop' / 'Icarus Mod Manager']
    if os.getenv('IMM_HOME'):
        candidates.insert(0, Path(os.environ['IMM_HOME']))
    if SETTINGS.is_file():
        candidates.insert(0,Path(SETTINGS.read_text(encoding='utf8')))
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
            details[key]['saved_packages'] = [p.name for p in folder.glob('*.pak') if p.is_file()]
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
    origins = preferences().get('origins',{})
    try:
        for file in game_folder(root).iterdir():
            if file.is_file() and not file.is_symlink() and file.name.lower().endswith(('.pak', '.pak.disabled')):
                info = file.stat()
                packages.append(dict(name=file.name, origin=origins.get(file.name.lower().removesuffix(".disabled")), disabled=file.name.lower().endswith('.disabled'),
                                     size=info.st_size, modified=int(info.st_mtime * 1000)))
    except (OSError, ValueError):
        warnings.append('Game mods folder unavailable')
    history = root / 'LastMergedMods.txt'
    return dict(favourites=preferences().get("favourites",[]), extracted=extracted, details=details, packages=packages, warnings=warnings,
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


def preferences():
    try:
        return json.loads((SETTINGS.parent/'preferences.json').read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def save_preferences(info):
    SETTINGS.parent.mkdir(parents=True,exist_ok=True)
    path=SETTINGS.parent/'preferences.json'
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(info),encoding='utf8')
    temp.replace(path)


def batch(root, folder, install, entries):
    failures=[]
    changes={}
    skipped=0
    for entry in entries:
        name=entry['key'] if install else entry['name']
        try:
            if install:
                result=library.perform(root,folder,dict(action='install_saved',key=name,origin=entry.get('origin')))
                changes[result['installed_name'].lower()]=entry.get('origin')
            else:
                file=modfiles.package(folder,name)
                stat=file.stat()
                if stat.st_size!=entry['size'] or stat.st_mtime_ns!=entry['modified']:
                    raise ValueError('File changed. Refresh and try again.')
                modfiles.remove(folder,name,SETTINGS.parent/'RemovedMods')
                changes[name.lower().removesuffix('.disabled')]=None
        except Exception as error:
            if install and str(error).startswith('Already installed.'):
                skipped+=1
            else:
                failures.append(f'{name}: {error}')
    verb='Installed' if install else 'Uninstalled'
    message=f'{verb} {len(entries)-skipped-len(failures)}. Skipped {skipped}. Failed {len(failures)}.'
    if not install:
        message+='\nRecovery folder: '+str(SETTINGS.parent/'RemovedMods')
    if failures:
        message+='\n\n'+'\n'.join(failures)
    return dict(changes=changes,message=message)


def dispatch(request):
    action = request['action']
    if action in ('favourite','item_favourite'):
        group='item_favourites' if action=='item_favourite' else 'favourites'
        info=preferences()
        favourites=set(info.get(group,[]))
        (favourites.add if request['on'] else favourites.discard)(request['id'])
        info[group]=sorted(favourites)
        save_preferences(info)
        return True
    if action == 'setup':
        try:
            locate()
            return 'ready'
        except ValueError:
            pass
        if not ask('Download and set up Jimk72’s official Icarus Mod Manager and UnrealPak in your local app folder? Choose No to locate an existing copy.'):
            return 'ready' if choose() else 'cancelled'
        content=setup_imm.find_content()
        if not content:
            return 'cancelled'
        modfiles.jobs['setup']=modfiles.executor.submit(setup_imm.install,SETTINGS,content)
        return 'pending'
    if action == 'setup_status':
        return {'done':modfiles.status('setup'),'message':setup_imm.progress}
    if action == 'can_open_manager':
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    if action == 'sounds':
        info=preferences()
        if 'muted' in request:
            if type(request['muted']) is not bool:
                raise ValueError('Invalid sound preference.')
            info['muted']=request['muted']
            save_preferences(info)
        return info.get('muted') is True
    if action == 'graphics':
        from server import graphics
        return graphics.dispatch(request.get('operation','preview'))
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
        result=modfiles.status(request['id'])
        if isinstance(result,dict) and 'changes' in result:
            info=preferences()
            origins=info.setdefault('origins',{})
            for name,origin in result['changes'].items():
                if origin:
                    origins[name]=origin
                else:
                    origins.pop(name,None)
            save_preferences(info)
            return result['message']
        if isinstance(result,dict) and 'installed_name' in result:
            info=preferences()
            info.setdefault('origins',{})[result['installed_name'].lower().removesuffix('.disabled')]=result['origin']
            save_preferences(info)
            return result['message']
        return result
    if action == 'choose':
        return choose()
    root = locate()
    if action in ('map_data','map_tile'):
        from server import atlas
        return atlas.dispatch(root,game_folder(root).parent.parent,SETTINGS.parent/'Maps',request)
    if action in ('balances','save_balances'):
        from server import balances
        return balances.dispatch(request,game_folder(root).parent.parent,ask)
    if action == 'loader_status':
        from server import cheats
        return cheats.control(game_folder(root).parent.parent,{},installation_only=True)
    if action == 'setup_loader':
        from server import loader
        content = game_folder(root).parent.parent
        if any(not job.done() for job in modfiles.jobs.values()):
            raise ValueError('A mod operation is already running.')
        if not ask('Set up UE4SS 4 and the IMM companion for private games?\n\n'+str(content.parent/'Binaries/Win64')+'\n\nExisting installations will be preserved. Launch or restart Icarus after setup.'):
            return None
        modfiles.jobs['loader'] = modfiles.executor.submit(loader.install,content)
        return 'loader'
    if action in ('cheats','items','give_item'):
        from server import cheats
        content = game_folder(root).parent.parent
        if game_control.state(content) != 'running':
            raise ValueError('Launch Icarus to use')
        if action=='items':
            return dict(session=cheats.control(content,{}).get("session"),items=cheats.items(root),favourites=preferences().get('item_favourites',[]))
        if action=='give_item':
            return cheats.give(root,content,request['item'],request.get('amount'),request.get('session'))
        if request.get('toggle')=='guests':
            current=cheats.control(content,{})
            if current.get('states',{}).get('guests')=='off' and not ask(
                    'Allow server clients to request Godmode, Unlimited Carry and items for themselves?\n\n'
                    'Use only in a trusted private game. Commands may appear in chat. '
                    'Items persist in saves. Cheating may lead to bans where prohibited.'):
                return current
        return cheats.control(content, request)
    if action in ('game_status','stop_game','game'):
        content=game_folder(root).parent.parent
        if action=='game_status':
            return game_control.state(content)
        if action=='stop_game':
            return game_control.stop(content,ask)
        return game_control.launch(content)
    if action == 'refresh_catalog':
        if root not in catalog_jobs or catalog_jobs[root].done():
            catalog_jobs[root]=catalog_worker.submit(setup_imm.refresh_catalog,root)
        return True
    if action == 'catalog_status':
        job=catalog_jobs.get(root)
        return job.result() if job and job.done() else (not job)
    if action == 'readme':
        folder = mod_folder(root, request['key']) if request.get('key') else None
        return readme.start(folder, request.get('url', ''))
    if action in ('install_all','uninstall_all'):
        if any(not job.done() for job in modfiles.jobs.values()):
            raise ValueError('Another mod operation is in progress.')
        folder=game_folder(root)
        install=action=='install_all'
        if install:
            selected={item['key']:item for item in request['entries']}
            entries=[selected[e['fileName']] for e in library.index(root)['mods']
                     if e['fileName'] in selected and e['fileName'].casefold()!='imm_merged_mod']
            prompt=f'Install {len(entries)} library mods to Icarus?\n\nExisting packages are kept. Mods that change the same game data may conflict.'
        else:
            entries=[]
            for file in folder.iterdir():
                if file.is_file() and not file.is_symlink() and file.name.lower().endswith(('.pak','.pak.disabled')):
                    stat=file.stat()
                    entries.append(dict(name=file.name,size=stat.st_size,modified=stat.st_mtime_ns))
            prompt=f'Uninstall all {len(entries)} game packages, including disabled and merged PAKs?\n\nFiles will be moved to recovery. Your library stays intact.'
        if not entries:
            raise ValueError('No mods to process. Refresh the list.')
        if not ask(prompt+'\n\nClose Icarus before continuing.'):
            return None
        modfiles.jobs['batch']=modfiles.executor.submit(batch,root,folder,install,entries)
        return 'batch'
    if action in ('update_mod','save_mod','install_mod','install_saved','remove_saved','export_zip','import_zip'):
        if any(not job.done() for job in modfiles.jobs.values()):
            raise ValueError('Another mod operation is in progress.')
        if action=='update_mod':
            game=game_folder(root) if request.get('package') else None
            if game and game_control.state(game.parent.parent)!='idle':
                raise ValueError('Close Icarus before updating installed mods.')
            targets=[v for v in (request.get('key'), request.get('package')) if v]
            if not targets or not ask('Update to version '+request['version']+'?\n\n'+'\n'.join(targets)+'\n\nReplaced files will be backed up.'):
                return None
            task=lambda: library.update_mod(root,game,request,SETTINGS.parent/'Mod Backups')
        elif action == 'remove_saved':
            key = library.component(request['key'])
            if not ask('Remove '+key+' from your library?\n\nInstalled packages will stay in the game.'):
                return None
            task = lambda: 'Recovery copy saved to\n'+library.remove(root,key,SETTINGS.parent/'RemovedLibrary')
        elif action in ('export_zip','import_zip'):
            save = action == 'export_zip'
            path = library.pick(save)
            if not path:
                return None
            if save:
                task = lambda: f'Exported {library.export_zip(root,path)} library mods.'
            else:
                task = lambda: f'Added {library.import_zip(root,path)} mods. Existing entries were kept.'
        else:
            game = None if action == 'save_mod' else game_folder(root)
            if game and not ask('Install this mod to Icarus?\n\nClose Icarus first. Separate packages that edit the same data tables can conflict.'):
                return None
            task = lambda: library.perform(root,game,request)
        modfiles.jobs.clear()
        modfiles.jobs['library'] = modfiles.executor.submit(task)
        return 'library'
    if action == 'remove_package':
        folder = game_folder(root)
        name = modfiles.package(folder, request['name']).name
        warning = '\n\nThis is the merged package; removing it removes all mods bundled in it from the game.' if name.lower().startswith('imm_merged_mod') else ''
        if not ask('Remove ' + name + ' from the game mods folder?\n\nClose Icarus and original IMM first. The file will be moved to a recovery folder.' + warning):
            return None
        path=modfiles.remove(folder, name, SETTINGS.parent / 'RemovedMods')
        info=preferences()
        info.get('origins',{}).pop(name.lower().removesuffix('.disabled'),None)
        save_preferences(info)
        return path
    if action == 'library':
        result = snapshot(root)
        if any(p['name'].lower()=='unlocktechwithoutmission_p.pak' and p['size']==5353832 for p in result['packages']):
            folder = game_folder(root)
            try:
                if game_control.state(folder.parent.parent)=='idle':
                    library.repair(root,folder,SETTINGS.parent/'RemovedMods',ask)
                    return snapshot(root)
                result['warnings'].append('Close Icarus and refresh IMM to check the crafting conflict.')
            except (OSError,ValueError) as error:
                result['warnings'].append('Could not check crafting data. '+str(error))
        return result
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
    elif action == 'manager':
        if not ctypes.windll.shell32.IsUserAnAdmin():
            raise ValueError('Original IMM requires administrator privileges.')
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
