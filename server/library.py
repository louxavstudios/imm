"""Extract, store and package mods independently of the original IMM interface."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from server import modfiles

LIMIT = 2 * 1024**3


def component(value):
    if (not isinstance(value, str) or not value or len(value) > 180 or
            value.endswith((' ', '.')) or value.startswith('.') or
            re.search(r'[\\/:*?"<>|\x00-\x1f]', value) or
            re.fullmatch(r'CON|PRN|AUX|NUL|COM\d|LPT\d', value.split('.')[0], re.I)):
        raise ValueError('Invalid archive or mod name.')
    return value


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def index(root):
    path = root / 'ExtractedMods.json'
    return read(path) if path.exists() else {'mods': []}


def save_index(root, info):
    path = root / 'ExtractedMods.json'
    temp = root / (uuid.uuid4().hex + '.tmp')
    try:
        temp.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding='utf8')
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def safe_folder(base, key):
    item = base / component(key)
    if item.resolve().parent != base.resolve() or item.is_symlink() or key.casefold() == 'imm_merged_mod':
        raise ValueError('Invalid library folder.')
    return item


def files(folder):
    for item in folder.rglob('*'):
        if item.is_symlink() or not item.resolve().is_relative_to(folder.resolve()):
            raise ValueError('Unexpected link in mod folder.')
        if item.is_file():
            yield item


def unpack(path, dest):
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > 30000 or sum(i.file_size for i in entries) > LIMIT:
            raise ValueError('Archive exceeds the library limits.')
        for item in entries:
            parts = item.filename.replace('\\','/').removesuffix('/').split('/')
            target = dest.joinpath(*(component(p) for p in parts))
            if item.is_dir():
                continue
            if target.suffix.lower() in ('.exe','.dll','.bat','.cmd','.ps1','.vbs','.js','.lnk','.scr','.com','.msi'):
                raise ValueError('Archive contains an unsupported executable file.')
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as source, target.open('xb') as output:
                shutil.copyfileobj(source, output)


def add(root, entries):
    info = index(root)
    base = root / 'Extracted_Mods'
    base.mkdir(exist_ok=True)
    known = {entry['fileName'].casefold() for entry in info['mods']}
    added = []
    try:
        for entry, source in entries:
            key = entry['fileName']
            dest = safe_folder(base, key)
            if key.casefold() in known or dest.exists():
                continue
            meta = read(source / (key + '.EXMOD'))
            if not isinstance(meta,dict) or not isinstance(meta.get('Rows'), list):
                raise ValueError('Invalid extracted mod.')
            dest.mkdir()
            added.append(dest)
            shutil.copytree(source, dest, dirs_exist_ok=True)
            known.add(key.casefold())
            info['mods'].append(entry)
        if added:
            save_index(root, info)
    except Exception:
        for dest in added:
            shutil.rmtree(dest)
        raise
    return len(added)


def remove(root, key, recovery):
    info = index(root)
    entry = next((item for item in info['mods'] if item['fileName'] == key), None)
    if not entry:
        raise ValueError('Refresh the library first.')
    folder = safe_folder(root/'Extracted_Mods', key)
    backup = recovery / uuid.uuid4().hex
    backup.mkdir(parents=True)
    shutil.move(str(folder), str(backup/key))
    try:
        info['mods'].remove(entry)
        save_index(root, info)
    except Exception:
        shutil.move(str(backup/key), str(folder))
        raise
    return str(backup/key)


def export_zip(root, path):
    info = index(root)
    entries = [e for e in info['mods'] if e['fileName'].casefold() != 'imm_merged_mod']
    if not entries:
        raise ValueError('The library is empty.')
    if path.resolve().is_relative_to((root/'Extracted_Mods').resolve()):
        raise ValueError('Save the ZIP outside the extracted mods folder.')
    temp = path.with_name(uuid.uuid4().hex+'.tmp')
    try:
        with zipfile.ZipFile(temp, 'x', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('library.json', json.dumps({'mods':entries}))
            for entry in entries:
                key = entry['fileName']
                folder = safe_folder(root/'Extracted_Mods',key)
                read(folder/(key+'.EXMOD'))
                for file in files(folder):
                    archive.write(file, Path('mods')/key/file.relative_to(folder))
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return len(entries)


def import_zip(root, path):
    with tempfile.TemporaryDirectory() as temp:
        dest = Path(temp)
        unpack(path, dest)
        entries = read(dest/'library.json')['mods']
        if not isinstance(entries,list) or not entries:
            raise ValueError('Choose a library ZIP exported by IMM.')
        sources = []
        for entry in entries:
            key = component(entry['fileName'])
            if not all(isinstance(entry.get(k,''),str) for k in ('name','displayname','author','version')):
                raise ValueError('Invalid library metadata.')
            sources.append((entry,safe_folder(dest/'mods',key)))
        return add(root, sources)


def pick(save):
    from tkinter import Tk, filedialog
    window = Tk()
    window.withdraw()
    window.attributes('-topmost',True)
    try:
        options = dict(parent=window,defaultextension='.zip',filetypes=[('IMM library','*.zip')])
        path = (filedialog.asksaveasfilename(**options,initialfile='Icarus Library.zip') if save
                else filedialog.askopenfilename(**options))
        if path and Path(path).suffix.lower() != '.zip':
            raise ValueError('Select a ZIP file.')
        return Path(path) if path else None
    finally:
        window.destroy()


def unreal(root, *args):
    exe = root/'UnrealPak/Engine/Binaries/Win64/UnrealPak.exe'
    if not exe.is_file():
        raise ValueError('UnrealPak was not found in the configured IMM tools folder.')
    result = subprocess.run([str(exe), *map(str,args)],cwd=exe.parent, capture_output=True,
                            creationflags=subprocess.CREATE_NO_WINDOW,timeout=180)
    if result.returncode:
        raise ValueError('UnrealPak could not process this mod.')
    return result.stdout.decode('utf8',errors='replace')


def merge(row, changes):
    for key, value in changes.items():
        if isinstance(value,dict) and isinstance(row.get(key),dict):
            merge(row[key],value)
        else:
            row[key] = value


# UnlockTechWithoutMission 1.0 bundled an unrelated 2,163-row recipe snapshot.
# Match its contents, never drop an unknown table or an intentional recipe edit.
STALE_RECIPES = '81fbfd4c629c2c38bbdbbd74404d35f61d4774ac9fa2dfeb05ec413be95bab42'
RECIPES = 'data/Crafting/D_ProcessorRecipes.json'


def stale_table(source, doc):
    recipes = source/RECIPES
    return (doc.get('fileName') == 'UnlockTechWithoutMission'
            and not any('processorrecipes' in p['CurrentFile'].lower() for p in doc['Rows'])
            and recipes.is_file() and recipes.stat().st_size == 3813692
            and hashlib.sha256(recipes.read_bytes()).hexdigest() == STALE_RECIPES)


def repack(root, content, output, work):
    response = work/'pack.txt'
    response.write_text(f'"{content / "*.*"}" "../../../Icarus/Content/*.*"\n',encoding='utf8')
    unreal(root,output,'-Create='+str(response))
    return output


def clean_package(root, pak, work):
    if pak.name.lower() != 'unlocktechwithoutmission_p.pak':
        return pak
    folder = work/'checked'
    extract_package(root,pak,folder)
    document = folder/'UnlockTechWithoutMission.EXMOD'
    if not document.is_file() or not stale_table(folder,read(document)):
        return pak
    (folder/RECIPES).unlink()
    result = repack(root,folder,work/pak.name,work)
    verified = work/'verified'
    extract_package(root,result,verified)
    for item in files(folder):
        if item.read_bytes() != (verified/item.relative_to(folder)).read_bytes():
            raise ValueError('Repair verification failed.')
    if (verified/RECIPES).exists():
        raise ValueError('Stale crafting table still present.')
    return result


def repair(root, folder, recovery, ask):
    pak = folder/'UnlockTechWithoutMission_P.pak'
    if not pak.is_file() or pak.is_symlink() or pak.stat().st_size != 5353832:
        return
    with tempfile.TemporaryDirectory() as temp:
        result = clean_package(root,pak,Path(temp))
        if result == pak or not ask('UnlockTechWithoutMission contains outdated crafting costs that can override FreeBuild. Remove only this stale table? IMM will keep a recovery copy and both mods will stay separate.'):
            return
        recovery.mkdir(parents=True,exist_ok=True)
        shutil.copy2(pak,recovery/(uuid.uuid4().hex+'-'+pak.name))
        with tempfile.TemporaryDirectory(dir=folder) as stage:
            pending = Path(stage)/'repair.part'
            shutil.copyfile(result,pending)
            os.replace(pending,pak)


def build(root, source, key, work):
    doc = read(source/(key+'.EXMOD'))
    skip_recipes = stale_table(source,doc)
    content = work/'Content'
    content.mkdir()
    for item in files(source):
        if item.suffix.lower() in ('.uasset','.uexp','.ubulk','.umap','.json','.locres','.ufont'):
            if skip_recipes and item == source/RECIPES:
                continue
            destination = content/item.relative_to(source)
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(item,destination)
    for patch in doc['Rows']:
        name = patch['CurrentFile']
        if name == 'EndOfMod':
            continue
        relative = Path(*(component(p) for p in name.split('-')))
        if relative.suffix.lower() != '.json':
            raise ValueError('Unsupported mod data table.')
        base = root/'data'/relative
        if not base.is_file():
            raise ValueError('Missing game data table '+name+'. Refresh the game data cache first.')
        table = read(base)
        rows = {row['Name']:row for row in table['Rows']}
        for changes in patch['File_Items']:
            identity = changes['Name']
            if identity not in rows:
                rows[identity] = {'Name':identity}
                table['Rows'].append(rows[identity])
            merge(rows[identity],changes)
        dest = content/'data'/relative
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(table,ensure_ascii=False),encoding='utf8')
    if not any(files(content)):
        raise ValueError('No installable game data in this mod.')
    shutil.copyfile(source/(key+'.EXMOD'),content/(key+'.EXMOD'))
    return repack(root,content,work/(key+'_P.pak'),work)


def extract_package(root, pak, folder):
    listing = unreal(root,pak,'-List')
    entries = re.findall(r'Display: "([^"]+)" offset: \d+, size: (\d+)',listing)
    summary = re.search(r'Display: (\d+) files? \(',listing)
    if not summary or int(summary[1]) != len(entries) or not entries or sum(int(size) for _,size in entries)>LIMIT:
        raise ValueError('Could not verify the PAK file list.')
    for name,_ in entries:
        for part in name.replace('\\','/').split('/'):
            component(part)
    folder.mkdir()
    unreal(root,pak,'-Extract',folder)
    if not any(files(folder)):
        raise ValueError('The PAK did not extract.')


def prepare(root, work, request):
    kind = request['kind']
    name,url = modfiles.catalog_file(root,request['url'],kind)
    raw = work/'raw'
    modfiles.download(raw,name,url,kind)
    package = raw/name
    folder = work/'source'
    folder.mkdir()
    if kind in ('zip','exmodz'):
        unpack(package,folder)
    elif kind == 'exmod':
        shutil.copyfile(package,folder/name)
    else:
        shutil.copyfile(package,folder/name)
    paks = [p for p in files(folder) if p.suffix.lower()=='.pak']
    docs = [p for p in files(folder) if p.suffix.lower()=='.exmod']
    if len(paks)>1 or len(docs)>1 or not (docs or paks):
        raise ValueError('Expected a single mod in this download.')
    if paks and not docs and request['action']=='save_mod':
        expanded = work/'expanded'
        extract_package(root,paks[0],expanded)
        docs = [p for p in files(expanded) if p.suffix.lower()=='.exmod']
        if len(docs)>1:
            raise ValueError('Multiple mod definitions in this PAK.')
        folder = expanded
        shutil.copyfile(paks[0],folder/paks[0].name)
    if docs:
        doc = read(docs[0])
        folder = docs[0].parent
        key = component(doc.get('fileName') or docs[0].stem)
        if docs[0].name.casefold() != (key+'.EXMOD').casefold():
            docs[0].rename(folder/(key+'.EXMOD'))
    else:
        key = component(re.sub('_P$','',paks[0].stem,flags=re.I))
        if request['action']!='save_mod':
            folder = paks[0].parent
        doc = dict(fileName=key,name=key,Rows=[])
        (folder/(key+'.EXMOD')).write_text(json.dumps(doc),encoding='utf8')
    if not docs and request['action']=='save_mod':
        for record in read(root/'mods.json')['documents']:
            fields = record.get('fields',{})
            source = fields.get('files',{}).get('mapValue',{}).get('fields',{}).get(kind,{})
            if source.get('stringValue')==request['url']:
                for field in ('name','author','version','description','imageURL','readmeURL'):
                    doc[field] = fields.get(field,{}).get('stringValue') or doc.get(field,'')
                (folder/(key+'.EXMOD')).write_text(json.dumps(doc),encoding='utf8')
                break
    entry = dict(fileName=key,name=str(doc.get('name') or key),author=str(doc.get('author','')),version=str(doc.get('version','')))
    return entry,folder


def perform(root, game, request):
    action = request['action']
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        if action == 'install_saved':
            key = request['key']
            if not any(e['fileName']==key for e in index(root)['mods']):
                raise ValueError('This mod is no longer in the library.')
            source = safe_folder(root/'Extracted_Mods',key)
        else:
            entry, source = prepare(root,work,request)
            key = entry['fileName']
            if action == 'save_mod':
                count = add(root,[(entry,source)])
                return 'Added to library.' if count else 'Already in the library.'
        packages = [p for p in files(source) if p.suffix.lower()=='.pak']
        if len(packages)>1:
            raise ValueError('Multiple packages in this library entry.')
        pak = clean_package(root,packages[0],work) if packages else build(root,source,key,work)
        with pak.open('rb') as stream:
            stream.seek(max(0,pak.stat().st_size-512))
            if bytes.fromhex('e1126f5a') not in stream.read():
                raise ValueError('Invalid PAK file.')
        if not game.parent.is_dir():
            raise ValueError('Icarus Paks folder was not found.')
        game.mkdir(exist_ok=True)
        dest = game/component(pak.name)
        if dest.exists() or dest.with_name(dest.name+'.disabled').exists():
            raise ValueError('Already installed. Remove the existing package before replacing it.')
        with tempfile.TemporaryDirectory(dir=game) as stage:
            pending = Path(stage)/'install.part'
            shutil.copyfile(pak,pending)
            pending.rename(dest)
        return dict(installed_name=dest.name,origin=request.get('origin'),message='Installed '+dest.name+'.')


def update_mod(root, game, request, recovery):
    """Stage both copies before replacing either. Keep the installed filename and disabled state."""
    from contextlib import ExitStack
    key = request.get('key')
    version = request['version']
    origin = request['origin']
    record = next((row for row in read(root/'mods.json')['documents']
                   if row.get('name') == origin['id']), None)
    fields = record and record['fields']
    if (not fields or fields['version']['stringValue'] != version or
            fields['files']['mapValue']['fields'][request['kind']]['stringValue'] != request['url']):
        raise ValueError('The catalog changed. Refresh before updating.')
    name = fields['name']['stringValue']
    author = fields.get('author',{}).get('stringValue','')
    backup = recovery / uuid.uuid4().hex
    with ExitStack() as stack:
        def temporary(parent):
            return Path(stack.enter_context(tempfile.TemporaryDirectory(dir=parent)))
        if key:
            base = root/'Extracted_Mods'
            old = safe_folder(base,key)
            info = index(root)
            local = next((e for e in info['mods'] if e['fileName']==key),None)
            if not local or not old.is_dir():
                raise ValueError('Library entry changed. Refresh first.')
            list(files(old))
            work = temporary(base)
            entry, source = prepare(root,work,dict(request,action='save_mod'))
            new = safe_folder(base,entry['fileName'])
            if new != old and (new.exists() or any(e['fileName'].casefold()==new.name.casefold() for e in info['mods'])):
                raise ValueError('The new library folder is already in use.')
            if not isinstance(read(source/(new.name+'.EXMOD')).get('Rows'),list):
                raise ValueError('Invalid extracted mod.')
            local.update(entry,name=name,author=author,version=version,displayname=name)
        if game:
            target = modfiles.package(game,request['package'])
            if target.name.lower().startswith('imm_merged_mod'):
                raise ValueError('Merged packages cannot be updated individually.')
            stamp = target.stat()
            stage = temporary(game)
            result = perform(root,stage,dict(request,action='install_mod'))
            pending = stage/result['installed_name']
            if stamp.st_size!=request['size'] or int(stamp.st_mtime*1000)!=request['modified']:
                raise ValueError('Package changed. Refresh first.')
        backup.mkdir(parents=True)
        if key:
            shutil.copytree(old,backup/'library')
            shutil.copy2(root/'ExtractedMods.json',backup)
        if game:
            shutil.copy2(target,backup/target.name)
        with ExitStack() as rollback:
            if key:
                old.rename(work/'previous')
                rollback.callback((work/'previous').rename,old)
                source.rename(new)
                rollback.callback(new.rename,source)
            if game:
                current = target.stat()
                if (current.st_size,current.st_mtime_ns)!=(stamp.st_size,stamp.st_mtime_ns):
                    raise ValueError('Package changed during update.')
                pending.replace(target)
                rollback.callback(shutil.copy2,backup/target.name,target)
            if key:
                save_index(root,info)
            rollback.pop_all()
    message = f'Updated {name} to {version}.\nBackup saved to {backup}'
    if game:
        return dict(installed_name=target.name,origin=origin,message=message)
    return message
