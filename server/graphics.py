"""Windows hardware detection and reversible Icarus graphics profiles."""
import ctypes as c
import os
import re
import tempfile
import threading
from pathlib import Path
from server import game

SECTION='/Game/BP/Systems/BP_IcarusGameUserSettings.BP_IcarusGameUserSettings_C'
LOCK=threading.Lock()


def adapters():
    # IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1.
    class Desc(c.Structure):
        _fields_=[('name',c.c_wchar*128),('ids',c.c_uint*4),('vram',c.c_size_t),
                  ('system',c.c_size_t),('shared',c.c_size_t),('luid',c.c_uint*2),('flags',c.c_uint)]
    ptr=c.c_void_p
    def method(obj,index,*types):
        address=c.cast(obj,c.POINTER(c.POINTER(ptr))).contents[index]
        return c.WINFUNCTYPE(c.c_long,ptr,*types)(address)
    factory=ptr()
    iid=c.create_string_buffer(bytes.fromhex('78ae0a776ff2ba4da829253c83d1b387'))
    create=c.WinDLL('dxgi').CreateDXGIFactory1
    if create(iid,c.byref(factory))!=0:
        raise OSError('Cannot read graphics adapters.')
    cards=[]
    try:
        for i in range(32):
            card=ptr()
            if method(factory,12,c.c_uint,ptr)(factory,i,c.byref(card))!=0:
                break
            try:
                info=Desc()
                if method(card,10,ptr)(card,c.byref(info))==0 and not info.flags&2:
                    cards.append((info.vram//1048576,info.name))
            finally:
                method(card,2)(card)
    finally:
        method(factory,2)(factory)
    return cards


def detect():
    mode=c.create_string_buffer(220)  # DEVMODEW, current primary display in physical pixels
    c.c_ushort.from_buffer(mode,68).value=220
    if not c.windll.user32.EnumDisplaySettingsW(None,-1,mode):
        raise ValueError('Cannot detect your primary display.')
    width,height,_,hz=(c.c_uint*4).from_buffer(mode,172)
    memory=(c.c_ulonglong*8)()
    memory[0]=64
    if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(memory)):
        raise ValueError('Cannot detect system memory.')
    cards=adapters()
    if not cards or min(width,height)<1:
        raise ValueError('No usable graphics adapter or display detected.')
    vram,gpu=max(cards)
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
        cpu=winreg.QueryValueEx(key,'ProcessorNameString')[0].strip()
    return dict(width=width,height=height,hz=hz if hz>1 else 0,ram=round(memory[1]/2**30),
                threads=os.cpu_count() or 1,cpu=cpu,gpu=gpu,vram=vram)


def profile(width,height,hz,ram,threads,cpu,gpu,vram):
    pixels=width*height
    fast=bool(re.search(r'RTX\s*(?:30[89]0|40[789]0|50[789]0)|RX\s*(?:69|78|79|90)\d0',gpu,re.I))
    strong=fast and vram>=11000 and ram>=24 and threads>=12 and pixels<=3900000
    low=vram<5500 or ram<14 or threads<8 or (pixels>3900000 and not fast)
    cap=min(hz or 60,90 if strong else 60 if low or ram<24 or pixels>2400000 else 75)
    quality=dict(ViewDistance=2 if strong else 1,Shadows=0 if low else 1,
                 PostProcessing=2 if strong else 1,Textures=2 if vram>=7500 and ram>=14 else 1,
                 Effects=1 if strong else 0,Foliage=0 if low else 1,
                 Shading=2 if strong else 1,AntiAliasing=1 if low else 2)
    group={'sg.ResolutionQuality':'100.000000'}
    settings=dict(Overall='Custom',ResolutionScale='100.000000',FrameLimit=f'{cap:.6f}',
                  FrameRateLimit=f'{cap:.6f}',bVolumetricClouds='False',SkyboxQuality='Low',
                  bDisableGrassShadows='True',bLightShadows='False',bContactShadows='False',
                  bUseSimpleBuildingShadows='True',bRTXEnabled='False',bRTShadows='False',
                  bTerrainDeformationExperimental='False',bLimitPoolsizeToVRAM='True',
                  MaxShadowCascades='1.000000' if low else '2.000000')
    for name,value in quality.items():
        token={'Textures':'Texture','PostProcessing':'PostProcess','Shadows':'Shadow'}.get(name,name)
        group['sg.'+token+'Quality']=str(value)
        settings[name]=('Low','Medium','High')[value]
    if vram>=2048:
        settings['TextureStreamingPoolsize']=f'{min(8192,vram*5//(8*256)*256):.6f}'
    if re.search(r'\bRTX\s*\d{4}',gpu,re.I):
        settings['SuperResolution']='Quality' if pixels<=2400000 and not low else 'Balanced'
        settings['FSRMode']='Off'
    return {SECTION:settings,'ScalabilityGroups':group,'RayTracing':{'r.RayTracing.EnableInGame':'False'}}


def edit(raw,values,original=None):
    encoding='utf-16' if raw.startswith(b'\xff\xfe') else 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
    lines=raw.decode(encoding).splitlines(keepends=True)
    section=''
    changed=[]
    found=set()
    for index,line in enumerate(lines):
        if line.strip().startswith('['):
            section=line.strip()[1:-1]
        key,sep,old=line.partition('=')
        value=values.get(section,{}).get(key.strip())
        if not sep or value is None:
            continue
        if original is not None:
            original.setdefault(section,{})[key.strip()]=old.rstrip("\r\n")
        found.add(section)
        old=old.rstrip('\r\n')
        if old!=value:
            changed.append(f'{key.strip()}   {old} → {value}')
            lines[index]=key+'='+value+line[len(key)+1+len(old):]
    if SECTION not in found or 'ScalabilityGroups' not in found:
        raise ValueError('Unrecognized Icarus graphics config. Open the game and save graphics settings first.')
    return ''.join(lines).encode(encoding),changed


def dispatch(operation):
    with LOCK:
        path=Path(os.environ['LOCALAPPDATA'])/'Icarus/Saved/Config/WindowsNoEditor/GameUserSettings.ini'
        backup=path.with_suffix('.ini.imm-backup')
        if not path.is_file():
            raise ValueError('Launch Icarus once and save your graphics settings first.')
        raw=path.read_bytes()
        if operation=='restore':
            original={}
            edit(backup.read_bytes(),profile(**detect()),original)
            data,_=edit(raw,original)
        else:
            specs=detect()
            values=profile(**specs)
            data,changes=edit(raw,values)
            if operation=='preview':
                return dict(specs=specs,changes=changes,backup=backup.is_file(),running=game.any_running(),
                            cap=int(float(values[SECTION]['FrameLimit'])))
            if operation!='apply':
                raise ValueError('Unknown graphics action.')
        if game.any_running():
            raise ValueError('Exit Icarus before changing graphics settings.')
        if data==raw:
            return 'Settings are already up to date.'
        if operation=='apply':
            write(backup,raw)
        if game.any_running() or path.read_bytes()!=raw:
            raise ValueError('Game or settings changed. Reopen Settings and try again.')
        write(path,data)
        return 'Graphics applied. Launch Icarus to use them.' if operation=='apply' else 'Previous settings restored.'


def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as stream:
        temp=Path(stream.name)
        stream.write(data)
    try:
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)

