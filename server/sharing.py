"""Share ordered mod references only. Never open paths supplied by a configuration."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

LIMIT = 512 * 1024
FORMAT = 'louxav-imm/1'


def parse(text):
    if not isinstance(text, str) or len(text.encode('utf8')) > LIMIT:
        raise ValueError('Configuration exceeds 512 KB.')
    try:
        source = json.loads(text.lstrip('\ufeff'))
    except (ValueError, RecursionError):
        raise ValueError('Choose a text configuration exported by Louxav IMM.') from None
    if not isinstance(source, dict) or source.get('format') != FORMAT:
        raise ValueError('Unsupported configuration format.')
    mods = source.get('mods')
    options = source.get('options', [])
    if not isinstance(mods, list) or not 1 <= len(mods) <= 1000:
        raise ValueError('Choose between 1 and 1,000 mods.')
    if not isinstance(options, list) or len(options) > 100:
        raise ValueError('Invalid merge options.')

    def field(value):
        if not isinstance(value, str) or len(value) > 512 or any(ord(c) < 32 for c in value):
            raise ValueError('Invalid configuration entry.')
        return value.strip()

    cleaned, seen = [], set()
    for entry in mods:
        if not isinstance(entry, dict):
            raise ValueError('Invalid mod entry.')
        item = {k: field(entry.get(k, '')) for k in ('name', 'author', 'version')}
        identity = (item['name'].casefold(), item['author'].casefold())
        if not item['name'] or identity in seen:
            raise ValueError('Empty or duplicate mod name.')
        seen.add(identity)
        cleaned.append(item)
    return dict(format=FORMAT, mods=cleaned, options=[field(v) for v in options])


def profile(root):
    folder = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Louxav' / 'IMM'
    key = hashlib.sha256(str(root.resolve()).casefold().encode()).hexdigest()[:24]
    return folder / (key + '.json')


def read(path):
    with path.open('rb') as stream:
        return parse(stream.read(LIMIT + 1).decode('utf-8-sig'))


def clipboard(text=None):
    # STA is required by the Windows clipboard. Data is never interpreted as code.
    exe = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    script = "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Windows.Forms; "
    if text is None:
        script += ("$s=[Windows.Forms.Clipboard]::GetText(); if($s.Length -gt 524288){exit 2}; "
                   "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); [Console]::Write($s)")
    else:
        script += ("[Console]::InputEncoding=[Text.UTF8Encoding]::new($false); "
                   "[Windows.Forms.Clipboard]::SetText([Console]::In.ReadToEnd())")
    result = subprocess.run([str(exe), '-NoProfile', '-NonInteractive', '-STA', '-Command', script],
                            input=text.encode('utf8') if text else None, capture_output=True,
                            timeout=12, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise ValueError('Cannot access clipboard text. Try a .txt file.')
    return result.stdout.decode('utf-8-sig')


def pick(save):
    from tkinter import Tk, filedialog
    win = Tk()
    win.withdraw()
    win.attributes('-topmost', True)
    try:
        args = dict(parent=win, defaultextension='.txt', filetypes=[('IMM configuration', '*.txt')])
        if save:
            path = filedialog.asksaveasfilename(**args, initialfile='Icarus-mods.txt', title='Export configuration')
        else:
            path = filedialog.askopenfilename(**args, title='Import configuration')
        if not path:
            return None
        if Path(path).suffix.lower() != '.txt':
            raise ValueError('Select a .txt file.')
        return Path(path)
    finally:
        win.destroy()


def transfer(root, request):
    mode = request['mode']
    if mode == 'paste':
        return parse(clipboard())
    if mode == 'open':
        path = pick(False)
        return read(path) if path else None
    if mode == 'load':
        path = profile(root)
        return read(path) if path.exists() else None
    data = parse(json.dumps(request['config'], ensure_ascii=False))
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if len(text.encode('utf8')) > LIMIT:
        raise ValueError('Configuration exceeds 512 KB.')
    if mode == 'copy':
        clipboard(text)
    elif mode == 'save':
        path = pick(True)
        if not path:
            return None
        path.write_bytes(text.encode('utf8'))
    elif mode == 'apply':
        path = profile(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix('.tmp')
        temp.write_bytes(text.encode('utf8'))
        temp.replace(path)
    else:
        raise ValueError('Unknown transfer option.')
    return data
