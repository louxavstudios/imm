"""Install the pinned Windows UE4SS distribution and the optional IMM mod."""
import ctypes as c
import hashlib
import io
import os
from pathlib import Path
import shutil
import tempfile
import urllib.request
import uuid
import zipfile
from server import cheats

URL = 'https://github.com/UE4SS-RE/RE-UE4SS/releases/download/v4.0.0/UE4SS_v4.0.0.zip'
DIGEST = '251ad0d1381a241750e036f5918cbf2b5d7ec58ebc608cb2dd09d459d0c81e45'


def download(stage):
    with urllib.request.urlopen(URL, timeout=60) as response:
        data = response.read(10*1024*1024)
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError('UE4SS checksum mismatch. Nothing was installed.')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(stage)


def shell_copy(source, parent):
    """Ask Explorer to copy a staged item. Only Explorer can request elevation."""
    ole = c.OleDLL('ole32')
    shell = c.OleDLL('shell32')
    ptr = c.c_void_p
    def guid(value):
        return c.create_string_buffer(uuid.UUID(value).bytes_le)
    def call(obj, slot, *args):
        table = c.cast(obj,c.POINTER(c.POINTER(ptr))).contents
        method = c.WINFUNCTYPE(c.HRESULT,ptr,*([ptr]*len(args)))(table[slot])
        method(obj,*args)
    objects = []
    ole.CoInitializeEx(None,2)
    try:
        operation = ptr()
        ole.CoCreateInstance(guid('3ad05575-8857-4850-9277-11b85bdb8e09'),None,1,
                             guid('947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8'),c.byref(operation))
        objects.append(operation)
        call(operation,5,0x00040000)  # FOFX_SHOWELEVATIONPROMPT
        for path in (source,parent):
            item = ptr()
            shell.SHCreateItemFromParsingName(str(path),None,
                guid('43826d1e-e718-42ee-bc55-a1e261c37bfe'),c.byref(item))
            objects.append(item)
        call(operation,16,objects[1],objects[2],None,None)
        call(operation,21)
        cancelled = c.c_int()
        call(operation,22,c.byref(cancelled))
        if cancelled.value:
            raise ValueError('Setup cancelled.')
    finally:
        for obj in reversed(objects):
            call(obj,2)
        c.windll.ole32.CoUninitialize()


def place(source, parent):
    target = parent/source.name
    if os.path.lexists(target):
        raise ValueError('Setup will not overwrite '+str(target))
    try:
        staging = tempfile.TemporaryDirectory(dir=parent)
    except PermissionError:
        shell_copy(source,parent)
    else:
        with staging as temp:
            pending = Path(temp)/source.name
            (shutil.copytree if source.is_dir() else shutil.copyfile)(source,pending)
            pending.rename(target)
    if not target.exists():
        raise ValueError('Windows did not complete the installation.')


def install(content):
    win = content.parent/'Binaries/Win64'
    if not (win/'Icarus-Win64-Shipping.exe').is_file():
        raise ValueError('Icarus game executable not found.')
    loader = win/'ue4ss'
    proxy = win/'dwmapi.dll'
    mod = loader/'Mods/LouxavIMM'
    existing = (loader/'UE4SS.dll').is_file()
    if existing and (not proxy.is_file() or not (loader/'Mods').is_dir()):
        raise ValueError('Incomplete or custom UE4SS installation. Check the existing files before setup.')
    if not existing and any(os.path.lexists(p) for p in (loader,proxy,win/'UE4SS.dll')):
        raise ValueError('Another loader or partial installation was found. Existing files were preserved.')
    if mod.exists():
        if (mod/'Scripts/main.lua').is_file() and (mod/'enabled.txt').is_file():
            script_path=mod/'Scripts/main.lua'
            current=script_path.read_text(encoding='utf8')
            if '-- IMM items v10' not in current:
                folder=cheats.channel() if (mod/'user-channel.txt').is_file() else mod
                directory=folder.as_posix()+'/'
                template=current.replace(directory,'@DIR@')
                if hashlib.sha256(template.encode()).hexdigest() not in ('e3d9fa90ba51f597e9dac900df028935abe1afe796a862682b8ff1350272429c',
                        '9b34f87207f32ce084cc56c5ddf1e4c4a63273f51dd6e1febdb030576c70485e',
                        'bb03808c529882cc8de5ceda3a849083338b24d15930c2bf19a6d1fd5e965df5',
                        'fc738420336cda90590d660352a182e5808a0c4f2c8fe23c8c461236e2504e28',
                        '9f7563be50344b191e2a4436714d3c8c57270d3e90fe61a2501fb52a317dc4ad',
                        '883bc30ea9e6ba10aeb89a82d0355f7ff93f01db66ef5d428c8b987c40d5171e',
                        '9e79e558f36ed559b867773bcd7a1a88e3f22e1e64531642099a26aa887ab9af',
                        'a8afc588f4035070a686278efe334f708b34a50c34314cc27457cd424eac2a36',
                        'b7e7baf09414975eaebcc458ab488d2e3b0e9f998865ad1e565a739967b4f065',
                        'e4c8c8c205cc9a4d4a07a63940a2dd5ba49a98ad2a6d2b85555a321c0987f8eb'):
                    raise ValueError('Custom companion detected. Back up and remove LouxavIMM before running Setup.')
                with tempfile.TemporaryDirectory(dir=mod) as temp:
                    updated=Path(temp)/'main.lua'
                    updated.write_text(cheats.LUA.replace('@DIR@',directory),encoding='utf8')
                    with (mod/('main.lua.'+hashlib.sha256(template.encode()).hexdigest()[:12]+'.bak')).open('xb') as backup:
                        backup.write(script_path.read_bytes())
                    os.replace(updated,script_path)
                return 'IMM companion updated. Restart Icarus for Free Upgrades.'
            return 'The IMM companion is already installed. Restart Icarus if it is not connected.'
        raise ValueError('An incomplete LouxavIMM folder already exists. Check it before setup.')
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        if not existing:
            download(stage)
        companion = stage/'ue4ss/Mods/LouxavIMM'
        (companion/'Scripts').mkdir(parents=True)
        channel = cheats.channel()
        channel.mkdir(parents=True,exist_ok=True)
        if ']==]' in str(channel):
            raise ValueError('Unsupported user folder.')
        script = cheats.LUA.replace('@DIR@',channel.as_posix()+'/')
        (companion/'Scripts/main.lua').write_text(script,encoding='utf8')
        (companion/'enabled.txt').touch()
        (companion/'user-channel.txt').touch()
        if existing:
            place(companion,mod.parent)
        else:
            place(stage/'ue4ss',win)
            place(stage/'dwmapi.dll',win)
        if not all(p.is_file() for p in (proxy,loader/'UE4SS.dll',mod/'Scripts/main.lua',mod/'enabled.txt')):
            raise ValueError('Setup incomplete. Check the game folder.')
    return 'Setup complete. Restart Icarus to load the IMM companion.'
