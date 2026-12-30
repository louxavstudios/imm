"""Download catalog files and remove installed packages without touching IMM's database."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import os
import shutil
import tempfile
import urllib.parse
import urllib.request
import uuid
import re
import zipfile

LIMIT = 1024 ** 3
HOSTS = {'github.com', 'raw.githubusercontent.com', 'release-assets.githubusercontent.com',
         'objects.githubusercontent.com', 'github-releases.githubusercontent.com'}
executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='imm-download')
jobs = {}


def trusted(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc.lower() not in HOSTS:
        raise ValueError('Unsupported mod download address.')
    return parsed


class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        trusted(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def catalog_file(root, url, kind):
    if kind not in ('pak', 'exmod', 'exmodz', 'zip'):
        raise ValueError('Unsupported mod format.')
    data = json.loads((root / 'mods.json').read_text(encoding='utf-8-sig'))
    for entry in data['documents']:
        files = entry.get('fields', {}).get('files', {}).get('mapValue', {}).get('fields', {})
        if files.get(kind, {}).get('stringValue') == url:
            break
    else:
        raise ValueError('Download is not in the original IMM catalog. Refresh first.')
    parsed = trusted(url)
    if parsed.hostname not in ('github.com', 'raw.githubusercontent.com'):
        raise ValueError('Invalid catalog download host.')
    name = urllib.parse.unquote(parsed.path.rsplit('/', 1)[-1])
    if (not name.lower().endswith('.' + kind) or re.search(r'[\\/:*?"<>|\x00-\x1f]', name)
            or name.startswith('.') or name.endswith(('.', ' ')) or len(name) > 180
            or name.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{i}' for i in range(1,10)],*[f'LPT{i}' for i in range(1,10)]}):
        raise ValueError('Invalid mod filename.')
    if parsed.hostname == 'github.com' and re.match(r'^/[^/]+/[^/]+/blob/', parsed.path):
        url = urllib.parse.urlunsplit(('https','raw.githubusercontent.com',parsed.path.replace('/blob/','/',1),'',''))
    return name, url


def download(folder, name, url, kind):
    folder.mkdir(exist_ok=True)
    if folder.is_symlink():
        raise ValueError('Unexpected download destination.')
    path = folder / name
    if path.exists() or path.is_symlink() or (kind == 'pak' and (folder / (name + '.disabled')).exists()):
        raise FileExistsError('This file is already in the destination. Remove the existing file first.')
    request = urllib.request.Request(url, headers={'User-Agent':'Louxav-IMM','Accept':'application/octet-stream'})
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=folder, prefix='.imm-', suffix='.part', delete=False) as stream:
            temp = Path(stream.name)
            with urllib.request.build_opener(Redirect()).open(request, timeout=20) as response:
                trusted(response.geturl())
                content_type = response.headers.get_content_type()
                if content_type in ('text/html', 'application/xhtml+xml'):
                    raise ValueError('Catalog link returned a web page instead of a mod file.')
                declared = response.headers.get('Content-Length')
                expected = int(declared) if declared else None
                if expected is not None and not 0 < expected <= LIMIT:
                    raise ValueError('Invalid download size.')
                size = 0
                while True:
                    block = response.read(256 * 1024)
                    if not block:
                        break
                    size += len(block)
                    if size > LIMIT:
                        raise ValueError('Mod file exceeds 1 GB.')
                    stream.write(block)
                if not size or (expected is not None and expected != size):
                    raise ValueError('Incomplete download.')
        if kind == 'pak':
            with temp.open('rb') as stream:
                stream.seek(max(0, size - 512))
                if bytes.fromhex('e1126f5a') not in stream.read():
                    raise ValueError('Downloaded file is not a recognized Unreal PAK.')
        elif kind in ('zip', 'exmodz') and not zipfile.is_zipfile(temp):
            raise ValueError('Downloaded file is not a recognized ZIP archive.')
        if path.exists() or path.is_symlink() or (kind == 'pak' and (folder / (name + '.disabled')).exists()):
            raise FileExistsError('A file with this name already exists.')
        # On Windows rename does not overwrite an existing target.
        temp.rename(path)
        temp = None
        return dict(name=name, path=str(path), installed=kind=='pak')
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def start(folder, name, url, kind):
    for key in list(jobs):
        if jobs[key].done():
            del jobs[key]
    if jobs:
        raise ValueError('A mod download is already running.')
    key = uuid.uuid4().hex
    jobs[key] = executor.submit(download, folder, name, url, kind)
    return key


def status(key):
    job = jobs.get(key)
    if job is None:
        raise ValueError('Download request expired.')
    if not job.done():
        return None
    del jobs[key]
    return job.result()


def package(folder, name):
    if not isinstance(name,str) or not name.lower().endswith(('.pak','.pak.disabled')):
        raise ValueError('Unsupported mod file.')
    file = next((p for p in folder.iterdir() if p.name == name and p.is_file() and not p.is_symlink()), None)
    if file is None:
        raise ValueError('Mod file changed. Refresh first.')
    return file


def remove(folder, name, backup):
    file = package(folder, name)
    target_folder = backup / uuid.uuid4().hex
    target_folder.mkdir(parents=True, exist_ok=False)
    target = target_folder / file.name
    try:
        shutil.move(str(file), str(target))
    except Exception:
        if not any(target_folder.iterdir()):
            target_folder.rmdir()
        raise
    return str(target)
