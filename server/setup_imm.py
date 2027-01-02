"""First-run setup for an isolated, per-user copy of Jimk72's full distribution."""
import hashlib
import json
from pathlib import Path
import os
import re
import shutil
import tempfile
import urllib.parse
import urllib.request
import zipfile
from server import library

REV = '02bf68238165cd917db499eeb0aa6f71aa4751de'
ROOT = 'https://raw.githubusercontent.com/Jimk72/Icarus_Software/' + REV + '/'
FULL = 'Icarus_Mod_Manager_2_4_0.zip'
TOOLS = 'UnrealPak.zip'
CATALOG = 'https://firestore.googleapis.com/v1/projects/projectdaedalus-fb09f/databases/(default)/documents/mods'
TOOL = Path('UnrealPak/Engine/Binaries/Win64/UnrealPak.exe')
EXE = 'IcarusModManager.exe'
progress = ''


def find_content():
    import winreg
    paths = [Path(os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Steam']
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:
            paths.insert(0,Path(winreg.QueryValueEx(key,'SteamPath')[0]))
    except OSError:
        pass
    for root in list(paths):
        manifest = root/'steamapps/libraryfolders.vdf'
        if manifest.is_file():
            paths.extend(Path(value.replace('\\\\','\\')) for value in
                         re.findall(r'"path"\s+"([^"]+)"',manifest.read_text(encoding='utf8',errors='replace'),re.I))
    for root in paths:
        folder = root/'steamapps/common/Icarus/Icarus/Content'
        if (folder/'Data/data.pak').is_file() and (folder/'Paks').is_dir():
            return folder
    from tkinter import Tk, filedialog
    window = Tk()
    window.withdraw()
    window.attributes('-topmost',True)
    try:
        chosen = filedialog.askdirectory(parent=window,mustexist=True,title='Select Icarus or its Content folder')
    finally:
        window.destroy()
    if chosen:
        for suffix in ('','Content','Icarus/Content'):
            folder = Path(chosen)/suffix
            if (folder/'Data/data.pak').is_file() and (folder/'Paks').is_dir():
                return folder
        raise ValueError('Choose the Icarus folder containing Content/Data/data.pak.')
    return None


def fetch(name, folder, expected=None):
    target = folder/name
    digest = hashlib.sha256()
    with urllib.request.urlopen(ROOT+name,timeout=60) as response, target.open('xb') as output:
        while block := response.read(1024*1024):
            if output.tell()+len(block)>512*1024**2:
                raise ValueError('Unexpected IMM download size.')
            digest.update(block)
            output.write(block)
    if expected is not None and digest.hexdigest()!=expected:
        raise ValueError('Official download did not match the verified build. Retry setup.')
    return digest.hexdigest()


def extract(archive, dest):
    with zipfile.ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist())>3*1024**3:
            raise ValueError('Unexpected official archive size.')
        for info in z.infolist():
            if info.is_dir():
                continue
            parts=info.filename.replace('\\','/').split('/')
            if any(p in ('','.','..') or ':' in p for p in parts):
                raise ValueError('Unexpected archive path.')
            target=dest.joinpath(*parts)
            if not target.resolve().is_relative_to(dest.resolve()):
                raise ValueError('Invalid destination.')
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(info) as src,target.open('xb') as out:
                shutil.copyfileobj(src,out)


def distribution(work, hashes=None):
    global progress
    progress='Downloading Jimk72’s Icarus Mod Manager…'
    seen={}
    def get(name):
        seen[name]=fetch(name,work,hashes[name] if hashes is not None else None)
        return work/name
    extract(get(FULL),work/'full')
    root=next((p.parent for p in (work/'full').rglob(EXE)),None)
    if root is None:
        raise ValueError('The official archive is missing IMM.')
    if not (root/TOOL).is_file():
        progress='Setting up UnrealPak…'
        extract(get(TOOLS),work/'tools')
        tool=next((work/'tools').rglob('UnrealPak.exe'))
        shutil.copytree(tool.parents[3],root/'UnrealPak',dirs_exist_ok=True)
    if not (root/TOOL).is_file():
        raise ValueError('UnrealPak setup failed.')
    return root,seen


def catalog():
    docs=[]
    token=''
    for _ in range(50):
        query={'pageSize':300}
        if token:
            query['pageToken']=token
        with urllib.request.urlopen(CATALOG+'?'+urllib.parse.urlencode(query),timeout=30) as response:
            page=json.loads(response.read(16*1024**2))
        docs.extend(page.get('documents',[]))
        token=page.get('nextPageToken')
        if not token:
            break
    if not docs or token:
        raise ValueError('Could not load the complete catalog.')
    return {'documents':docs}


def refresh_catalog(root):
    payload = catalog()
    docs = payload['documents']
    if not docs or not all(isinstance(d,dict) and isinstance(d.get('fields'),dict) for d in docs) or not any(d['fields'].get('name',{}).get('stringValue') for d in docs):
        raise ValueError('Invalid mod catalog.')
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage = Path(temp)/'mods.json'
        stage.write_text(json.dumps(payload),encoding='utf8')
        stage.replace(root/'mods.json')
    return True


def initialize(root,content):
    global progress
    progress='Loading the mod catalog…'
    (root/'mods.json').write_text(json.dumps(catalog()),encoding='utf8')
    progress='Extracting game data…'
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        data=Path(temp)/'data'
        data.mkdir()
        library.unreal(root,content/'Data/data.pak','-Extract',data)
        if not any(data.rglob('*.json')):
            raise ValueError('No game tables found in data.pak.')
        shutil.copytree(data,root/'data',dirs_exist_ok=True)
    (root/'Extracted_Mods').mkdir(exist_ok=True)
    if not (root/'ExtractedMods.json').exists():
        library.save_index(root,{'mods':[]})
    (content/'Paks/mods').mkdir(exist_ok=True)
    import configparser
    ini=root/'IcarusModManager.ini'
    config=configparser.ConfigParser(interpolation=None, strict=False)
    config.optionxform=str
    if ini.exists():
        config.read(ini,encoding='utf-8-sig')
    if not config.has_section('Folder'):
        config.add_section('Folder')
    config['Folder']['IcarusContent']=str(content)
    config['Folder']['UE4PakEXE']=str(root/TOOL)
    with ini.open('w',encoding='utf8') as stream:
        config.write(stream,space_around_delimiters=False)


def install(settings,content):
    from server.official_hashes import HASHES
    parent=settings.parent
    parent.mkdir(parents=True,exist_ok=True)
    dest=parent/'Official IMM'
    with tempfile.TemporaryDirectory(dir=parent) as temp:
        work=Path(temp)
        root,_=distribution(work,HASHES)
        initialize(root,content)
        if dest.exists():
            raise ValueError('Official IMM folder already exists. Use Help → Locate IMM.')
        ini=root/'IcarusModManager.ini'
        ini.write_text(ini.read_text(encoding='utf8').replace(str(root/TOOL),str(dest/TOOL)),encoding='utf8')
        root.rename(dest)
        settings.write_text(str(dest),encoding='utf8')
    return True
