"""Read local Icarus minimaps and actor locations. No game files are written."""
import base64
import concurrent.futures
import hashlib
import json
import math
import mmap
from pathlib import Path
import re
import struct
import tempfile
from server import library

WORLDS = dict(zip(('', '/styx', '/prometheus', '/elysium', '/arcwood', '/iceholm',
                   '/tecton', '/holdfast', '/everbark', '/cactus', '/arcticus',
                   '/frostfall', '/aquatica-isle'), (16,17,19,21,2,3,4,5,6,7,8,9,12)))
POOL = concurrent.futures.ThreadPoolExecutor(max_workers=1)
jobs = {}
CLASSES = {
    'BP_DeepOreDepositSpawn_C':'ore', 'BP_IcarusMetaSpawn_C':'exotic',
    'BP_IcarusDropShipSpawn_C':'drop','BP_IcarusRespawnShipSpawn_C':'respawn',
    'BP_EdenStationLandingPad_Player_C':'eden', 'BP_EnzymeGeyser_C':'geyser',
    'BP_OilGeyser_C':'oil', 'BP_MetaDeposit_Uranium_C':'uranium',
    'BP_QuestMarker_C':'mission', 'BP_Boss_Spline_Path_C':'boss',
}


def classify(cls, name):
    if cls.startswith('BP_CaveEntrance_') or cls == 'BP_BaseCaveEntrance_C':
        return 'cave'
    if cls in ('BP_Cave_C','BP_CaveInstance_C'):
        return 'cave_parent'
    if cls.startswith('BP_GH_DenEntrance'):
        return 'den'
    if cls.startswith('BP_Crevasse'):
        return 'crevasse'
    if cls=='BP_QuestMarker_C' and (name.startswith('WB_') or 'boss' in name.lower()):
        return 'boss'
    return CLASSES.get(cls)


def entrance_position(origin,rotation,offset):
    # Unreal FRotator stores pitch, yaw, roll in degrees.
    pitch,yaw,roll=map(math.radians,rotation)
    x,y,z=offset
    y,z=y*math.cos(roll)+z*math.sin(roll),z*math.cos(roll)-y*math.sin(roll)
    x,z=x*math.cos(pitch)-z*math.sin(pitch),z*math.cos(pitch)+x*math.sin(pitch)
    return (origin[0]+x*math.cos(yaw)-y*math.sin(yaw),
            origin[1]+x*math.sin(yaw)+y*math.cos(yaw),origin[2]+z)


def actors(file):
    # Cooked UE4 package summary, FName table and FObjectExport records.
    b=file.read_bytes()
    if b[:4]!=b'\xc1\x83\x2a\x9e' or b[32:37]!=b'None\0':
        raise ValueError('Unknown map header')
    nc,pos=struct.unpack_from('<ii',b,41)
    ec,eo,ic,io,end=struct.unpack_from('<5i',b,57)
    if not ec or (end-eo)!=104*ec or (eo-io)!=28*ic or not 0<nc<100000:
        raise ValueError('Unknown level layout')
    names=[]
    for _ in range(nc):
        size=struct.unpack_from('<i',b,pos)[0]
        length=size if size>=0 else -2*size
        names.append(b[pos+4:pos+4+length].decode('utf8' if size>=0 else 'utf-16le','replace').rstrip('\0'))
        pos+=8+length
    if 'RelativeLocation' not in names:
        return
    location=struct.pack('<ii',names.index('RelativeLocation'),0)
    imports=['']+[names[struct.unpack_from('<i',b,io+i*28+20)[0]] for i in range(ic)]
    exports=[None]+list(struct.iter_unpack('<i8xii8xqq60x',b[eo:end]))
    targets={}
    for i,(link,owner,name,_,_) in enumerate(exports[1:],1):
        if link>=0:
            continue
        kind=classify(imports[-link],names[name])
        if kind:
            targets[i]=(kind,names[name])
    found={}
    entrances={}
    rotations={}
    rotation=struct.pack('<ii',names.index('RelativeRotation'),0) if 'RelativeRotation' in names else None
    with file.with_suffix('.uexp').open('rb') as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as body:
        for link,owner,name,size,offset in exports[1:]:
            if owner not in targets:
                continue
            start=offset-len(b)
            k=body.find(location,start,start+min(size,65536))
            if k<0 or k+61>start+size or struct.unpack_from('<i',body,k+16)[0]!=12:
                continue
            x,y,z=struct.unpack_from('<3f',body,k+49)
            if not all(map(math.isfinite,(x,y,z))):
                continue
            if targets[owner][0]=='cave_parent':
                if 'CaveEntranceComponent' in names[name]:
                    entrances.setdefault(owner,[]).append((x,y,z))
                if names[name] in ('DefaultSceneRoot','RootComponent','Root') and rotation:
                    r=body.find(rotation,start,start+size)
                    if r>=0 and r+61<=start+size and struct.unpack_from('<i',body,r+16)[0]==12:
                        rotations[owner]=struct.unpack_from('<3f',body,r+49)
            # Prefer the root over mesh offsets and other attached components.
            rank=(names[name] in ('DefaultSceneRoot','RootComponent','Root'),link<0 and imports[-link]=='SceneComponent',abs(x)+abs(y))
            if owner not in found or rank>found[owner][0]:
                found[owner]=(rank,x,y,z)
    for owner,(_,x,y,z) in found.items():
        kind,name=targets[owner]
        if kind=='cave_parent':
            for offset in entrances.get(owner,[(0,0,0)]):
                yield 'cave_offset',*entrance_position((x,y,z),rotations.get(owner,(0,0,0)),offset),''
            continue
        title=''
        if kind in ('boss','mission','den'):
            title=re.sub(r'^(QM_|WB_|BP_)|_GENERATED$', '', name).replace('_',' ')
        yield kind,x,y,round(z),title


def extract(root,paks,work,pattern,hints):
    # Pak chunk numbers change with game updates. Use the known chunks first.
    for index in hints:
        pak=paks.get(index)
        if pak:
            library.unreal(root,pak,'-Extract',work,'-Filter='+pattern)


def prepare(root,content,cache,number,token,paks):
    folder=cache/token
    metadata=folder/'points.json'
    if metadata.is_file():
        return json.loads(metadata.read_text(encoding='utf8'))
    world=('Terrain_' if number>=16 else 'Outpost_')+f'{number:03}'
    table=library.read(root/'data/World/D_WorldData.json')
    row=next(r for r in table['Rows'] if r['Name']==world)
    bounds=row['MinimapData']
    low,high=bounds['WorldBoundaryMin'],bounds['WorldBoundaryMax']
    size=8 if number>=16 else 2
    tag=row['FileTag']
    if not re.fullmatch(r'(T|OP)\d{3}',tag):
        raise ValueError('Invalid map tag')
    points=[]
    def add(kind,x,y,z,title):
        a=(x-low['X'])/(high['X']-low['X'])
        b=(y-low['Y'])/(high['Y']-low['Y'])
        if 0<=a<=1 and 0<=b<=1:
            points.append([kind,round(a,6),round(b,6),round(z/100),title])
    for group in row.get('DropGroups',{}).values():
        loc=group.get('Locations',[])
        if loc:
            add('zone',*(sum(pt[k] for pt in loc)/len(loc) for k in 'XYZ'),
                re.sub(r'^\d+_','',group.get('GroupName','')))
    main={16:25,17:27,19:29,21:31}.get(number,22 if number<=8 else 23)
    chunks=[main-1,main] if size==8 else [main]
    cache.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        work=Path(temp)
        staging=work/'ready'
        staging.mkdir()
        pattern='*VisualMapTex_'+world+'*.uexp'
        extract(root,paks,work,pattern,[33])
        if not list(work.rglob('*.uexp')):
            for i in sorted(paks,reverse=True):
                if i!=33:
                    extract(root,paks,work,pattern,[i])
                    if list(work.rglob('*.uexp')):
                        break
        tiles={}
        for file in work.rglob('*.uexp'):
            match=re.search(r'_x(\d)_y(\d)\.uexp$',file.name,re.I)
            if not match:
                continue
            x,y=map(int,match.groups())
            data=file.read_bytes()
            pos=data.find(b'PF_DXT1\0')
            if pos<16:
                continue
            width,height=struct.unpack_from('<ii',data,pos-16)
            pixels=data[pos+40:pos+40+width*height//2]
            if width not in (512,1024) or width!=height or len(pixels)!=width*height//2:
                continue
            (staging/f'{x}-{y}.bc1').write_bytes(pixels)
            tiles[x,y]=width
        if len(tiles)!=size*size:
            raise ValueError('Missing map tiles. Update Icarus and refresh the game data.')
        extract(root,paks,work,'*/'+world+'.*',[main])
        extract(root,paks,work,'*'+tag+'_Generated_x*.*',chunks)
        skipped=0
        explicit=[]
        offsets=[]
        for path in work.rglob('*.umap'):
            try:
                for point in actors(path):
                    if point[0]=='cave_offset':
                        offsets.append(point[1:])
                    elif point[0]=='cave':
                        explicit.append(point[1:])
                    else:
                        add(*point)
            except (OSError,struct.error,IndexError,ValueError):
                skipped+=1
        # An entrance mesh can sit several metres from its actual trigger.
        for point in offsets:
            add('cave',*point)
        for x,y,z,title in explicit:
            if not any(math.dist((x,y,z),other[:3])<1000 for other in offsets):
                add('cave',x,y,z,title)
        result=dict(size=size,points=points,token=token,skipped=skipped)
        (staging/'points.json').write_text(json.dumps(result),encoding='utf8')
        staging.rename(folder)
        return result


def dispatch(root,content,cache,request):
    number=WORLDS[request['terrain']]
    if request['action']=='map_tile':
        token=request['token']
        if not re.fullmatch('[a-f0-9]{24}',token):
            raise ValueError('Invalid map cache')
        x,y=int(request['x']),int(request['y'])
        return base64.b64encode((cache/token/f'{x}-{y}.bc1').read_bytes()).decode()
    paks={}
    stamp=["entrances-v2",str(number),str(content)]
    for path in sorted((content/'Paks').glob('pakchunk0_s*-WindowsNoEditor.pak')):
        m=re.fullmatch(r'pakchunk0_s(\d+)-WindowsNoEditor.pak',path.name)
        if m:
            paks[int(m[1])]=path
            stamp.append((path.name,path.stat().st_mtime_ns,path.stat().st_size))
    token=hashlib.sha256(repr(stamp).encode()).hexdigest()[:24]
    if token not in jobs:
        for k in list(jobs):
            if jobs[k].cancel():
                del jobs[k]
        jobs[token]=POOL.submit(prepare,root,content,cache,number,token,paks)
    if not jobs[token].done():
        return None
    try:
        return jobs[token].result()
    except Exception:
        del jobs[token]
        raise
