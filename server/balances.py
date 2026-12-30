"""Explicit edits to local wallet counts after a clean game exit."""
import json
import os
from pathlib import Path
import re
import tempfile
from datetime import datetime
from server import game

FUNDS = {'Credits':'Ren','Exotic1':'Exotics','Exotic_Red':'Stabilized exotics',
         'Biomass':'Legendary biomass','Exotic_Uranium':'Uranium rods','Licence':'Legendary license'}


def steam_names(accounts, path=None):
    if path is None:
        if os.name != "nt":
            return {}
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:
                root=Path(winreg.QueryValueEx(key,'SteamPath')[0])
        except OSError:
            root=Path(os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Steam'
        path=root/'config/loginusers.vdf'
    try:
        text=path.read_text(encoding='utf-8-sig',errors='replace')
    except OSError:
        return {}
    names={}
    active=None
    for line in text.splitlines():
        header=re.fullmatch(r'\s*"(\d{17})"\s*',line)
        if header:
            active=header[1]
        elif line.strip()=='}':
            active=None
        elif active in accounts:
            entry=re.fullmatch(r'\s*"PersonaName"\s+"((?:\\.|[^"\\])*)"\s*',line,re.I)
            if entry and entry[1].strip():
                names[active]=re.sub(r'\\(["\\])',r'\1',entry[1].strip())
    return names


def profiles(base):
    if not base.exists():
        return []
    return [p.parent.name for p in sorted(base.glob('*/Profile.json'),key=lambda p:p.stat().st_mtime_ns,reverse=True)
            if re.fullmatch('[0-9]{17}',p.parent.name) and not p.is_symlink()]


def read(base,account):
    if account not in profiles(base):
        raise ValueError('Select a valid Steam profile.')
    path=base/account/'Profile.json'
    if path.resolve()!=base.resolve()/account/'Profile.json':
        raise ValueError('Unexpected save path.')
    raw=path.read_bytes()
    data=json.loads(raw.decode('utf-8-sig'))
    if data.get('UserID')!=account or not isinstance(data.get('MetaResources'),list):
        raise ValueError('Unexpected Icarus profile format.')
    rows={}
    for entry in data['MetaResources']:
        key=entry['MetaRow'].lower()
        if key in rows or type(entry.get('Count')) is not int:
            raise ValueError('Invalid or duplicate wallet entry.')
        rows[key]=entry
    return path,raw,data,rows


def apply(base,account,changes,ask,idle):
    if not idle():
        raise ValueError('Wait for Icarus to exit before editing balances.')
    path,raw,data,rows=read(base,account)
    if not isinstance(changes,dict) or not changes:
        raise ValueError('No balances selected.')
    lines=[]
    for key,value in changes.items():
        if key not in FUNDS or type(value) is not int or not 0<=value<=2147483647:
            raise ValueError('Invalid balance.')
        row=rows.get(key.lower())
        if row is None:
            row=dict(MetaRow=key,Count=0)
            data['MetaResources'].append(row)
        lines.append(f"{FUNDS[key]}    {row['Count']:,} → {value:,}")
        row['Count']=value
    if not ask('Update local Icarus profile '+account+'?\n\n'+'\n'.join(lines)+'\n\nIMM will save a backup first.'):
        return 'Cancelled. Your profile was left unchanged.'
    backup=path.parent/'IMM Backups'/datetime.now().strftime('Profile-%Y%m%d-%H%M%S-%f.json')
    backup.parent.mkdir(exist_ok=True)
    with backup.open('xb') as out:
        out.write(raw)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as temp:
        pending=Path(temp.name)
    try:
        pending.write_text(json.dumps(data,ensure_ascii=False,indent='\t',allow_nan=False),encoding='utf8')
        if not idle() or path.read_bytes()!=raw:
            raise ValueError('Icarus restarted or the profile changed. No balances were written.')
        os.replace(pending,path)
    finally:
        pending.unlink(missing_ok=True)
    return 'Balances saved. Backup saved to\n'+str(backup)


def dispatch(request,content,ask):
    base=Path(os.environ['LOCALAPPDATA'])/'Icarus/Saved/PlayerData'
    accounts=profiles(base)
    if not accounts:
        raise ValueError('No local Steam profile found.')
    account=request.get('account') or accounts[0]
    if request['action']=='save_balances':
        return apply(base,request['account'],request['changes'],ask,
                     lambda: game.state(content)=='idle' and not game.any_running())
    _,_,_,rows=read(base,account)
    return dict(accounts=accounts,names=steam_names(accounts),account=account,values={k:rows.get(k.lower(),{}).get('Count',0) for k in FUNDS})
