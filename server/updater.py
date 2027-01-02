"""Public GitHub release checks without blocking the EDK window."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request

VERSION = '0.0.44'
REPO = 'louxavstudios/imm'
API = f'https://api.github.com/repos/{REPO}/releases/latest'
DOWNLOAD = f'https://github.com/{REPO}/releases/download/'
MAX_RELEASE = 2 * 1024 * 1024
MAX_INSTALLER = 512 * 1024 * 1024
HOSTS = frozenset(('api.github.com', 'github.com', 'release-assets.githubusercontent.com',
                   'objects.githubusercontent.com', 'github-releases.githubusercontent.com'))
_state = {'status': 'idle'}
_lock = threading.Lock()


def trusted_url(url):
    target = urllib.parse.urlsplit(url)
    if target.scheme != 'https' or target.netloc.lower() not in HOSTS:
        raise ValueError('Unexpected GitHub download location.')
    return url


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        trusted_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def open_public(url, accept):
    # No credentials, GitHub CLI, or user tokens are needed.
    request = urllib.request.Request(trusted_url(url), headers={
        'User-Agent': f'Louxav-IMM/{VERSION}', 'Accept': accept,
    })
    try:
        return urllib.request.build_opener(GitHubRedirect()).open(request, timeout=25)
    except urllib.error.HTTPError as error:
        if error.code in (403, 429):
            raise RuntimeError('GitHub update checks are temporarily limited. Please try again later.') from None
        raise RuntimeError('GitHub release request failed (HTTP %d).' % error.code) from None


def release():
    with open_public(API, 'application/vnd.github+json') as response:
        raw = response.read(MAX_RELEASE + 1)
    if len(raw) > MAX_RELEASE:
        raise ValueError('Release metadata is too large.')
    info = json.loads(raw)
    tag = info['tag_name']
    if not re.fullmatch(r'\d+\.\d+\.\d+', tag) or info.get('draft') or info.get('prerelease'):
        raise ValueError('Unsupported release version.')
    if tuple(map(int, tag.split('.'))) <= tuple(map(int, VERSION.split('.'))):
        return {'status': 'current'}
    name = 'IMM-Setup-' + tag + '.exe'
    asset = next((a for a in info['assets'] if a['name'] == name), None)
    if not asset or not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', asset.get('digest') or ''):
        raise ValueError('Release lacks a verifiable Windows installer.')
    size = asset.get('size')
    if not isinstance(size, int) or not 2 <= size <= MAX_INSTALLER:
        raise ValueError('Invalid installer size.')
    return dict(status='available', tag=tag, name=name, size=size, digest=asset['digest'].lower())


def download(info):
    directory = Path(tempfile.mkdtemp(prefix='Louxav-IMM-'))
    installer = directory / info['name']
    try:
        digest = hashlib.sha256()
        size = 0
        with open_public(DOWNLOAD + info['tag'] + '/' + info['name'], 'application/octet-stream') as response, installer.open('xb') as stream:
            while True:
                block = response.read(256 * 1024)
                if not block:
                    break
                size += len(block)
                if size > info['size']:
                    raise ValueError('Unexpected installer size.')
                digest.update(block)
                stream.write(block)
        if size != info['size'] or 'sha256:' + digest.hexdigest() != info['digest']:
            raise ValueError('Installer checksum or size mismatch.')
        with installer.open('rb') as stream:
            if stream.read(2) != b'MZ':
                raise ValueError('Unexpected installer format.')
        return dict(status='ready', path=installer, digest=info['digest'])
    except Exception:
        installer.unlink(missing_ok=True)
        directory.rmdir()
        raise


def launch_installer(info):
    installer = info['path']
    with installer.open('rb') as stream:
        digest = 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != info['digest']:
        raise ValueError('Installer changed after download.')
    arguments = [str(installer), '/SILENT', '/NORESTART', '/RELAUNCH']
    folder = Path.cwd()
    if any((folder / name).is_file() for name in ('Icarus Launcher.exe','IMM.exe')) and (folder / 'app.pak').is_file():
        arguments.append('/DIR=' + str(folder))
    # Let Inno Setup manage its own elevation so it can relaunch as the
    # original user. The installed app closes after starting setup.
    subprocess.Popen(arguments, cwd=installer.parent)


def run(task):
    global _state
    try:
        result = task()
    except Exception as error:
        result = dict(status='error', error=str(error))
    with _lock:
        _state = result


def update(action, ask):
    global _state
    with _lock:
        status = _state['status']
        if action == 'check' and status not in ('checking', 'downloading', 'ready'):
            _state = dict(status='checking')
            threading.Thread(target=run, args=(release,), daemon=True).start()
        elif action == 'install' and status == 'available':
            info = _state.copy()
            if ask('Download and install Louxav IMM ' + info['tag'] +
                   '?\n\nIMM will close during installation and reopen automatically. Unsaved selections will be lost.'):
                _state = dict(status='downloading')
                threading.Thread(target=run, args=(lambda: download(info),), daemon=True).start()
            else:
                _state = dict(status='deferred')
        elif action == 'launch' and status == 'ready':
            try:
                launch_installer(_state)
            except (OSError, ValueError):
                _state = dict(status='deferred')
                raise
            _state = dict(status='launched')
        return {k: v for k, v in _state.items() if k in ('status', 'tag', 'error')}
