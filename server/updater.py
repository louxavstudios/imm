"""Check Louxav releases without blocking the EDK window."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading

VERSION = '0.0.3'
REPO = 'louxavstudios/imm'
_state = {'status': 'idle'}
_lock = threading.Lock()


def github(*args):
    gh = shutil.which('gh.exe')
    if not gh:
        raise RuntimeError('Install GitHub CLI and sign in to access private IMM releases.')
    result = subprocess.run([gh, *args], capture_output=True, text=True, encoding='utf8',
                            timeout=150, creationflags=subprocess.CREATE_NO_WINDOW,
                            env={**os.environ, 'GH_PROMPT_DISABLED': '1', 'GH_HOST': 'github.com',
                                 'GH_NO_UPDATE_NOTIFIER': '1'})
    if result.returncode:
        raise RuntimeError('Cannot access private releases. Check your connection and GitHub CLI sign-in.')
    return result.stdout


def release():
    info = json.loads(github('api', 'repos/' + REPO + '/releases/latest'))
    tag = info['tag_name']
    if not re.fullmatch(r'\d+\.\d+\.\d+', tag):
        raise ValueError('Unsupported release version.')
    if tuple(map(int, tag.split('.'))) <= tuple(map(int, VERSION.split('.'))):
        return {'status': 'current'}
    name = 'IMM-Setup-' + tag + '.exe'
    asset = next((a for a in info['assets'] if a['name'] == name), None)
    if not asset or not re.fullmatch(r'sha256:[a-fA-F0-9]{64}', asset.get('digest') or ''):
        raise ValueError('Release lacks a verifiable Windows installer.')
    return dict(status='available', tag=tag, name=name, digest=asset['digest'].lower())


def download(info):
    directory = Path(tempfile.mkdtemp(prefix='Louxav-IMM-'))
    installer = directory / info['name']
    try:
        github('release', 'download', info['tag'], '--repo', REPO, '--pattern', info['name'],
               '--dir', str(directory))
        with installer.open('rb') as stream:
            if stream.read(2) != b'MZ':
                raise ValueError('Unexpected installer format.')
            stream.seek(0)
            if 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest() != info['digest']:
                raise ValueError('Installer checksum mismatch.')
        return dict(status='ready', path=installer)
    except Exception:
        installer.unlink(missing_ok=True)
        directory.rmdir()
        raise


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
                   '?\n\nSetup will close the app. Unsaved merge plans will be lost.'):
                _state = dict(status='downloading')
                threading.Thread(target=run, args=(lambda: download(info),), daemon=True).start()
            else:
                _state = dict(status='deferred')
        elif action == 'launch' and status == 'ready':
            try:
                os.startfile(str(_state['path']), 'runas', '/SILENT /NORESTART')
            except OSError:
                _state = dict(status='deferred')
                raise
            _state = dict(status='launched')
        return {k: v for k, v in _state.items() if k in ('status', 'tag', 'error')}
