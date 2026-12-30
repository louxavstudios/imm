"""Optional UE4SS 4 companion. Exchange switches and validated item requests with the running game."""
from pathlib import Path
import os
import re
import time

KEYS = ('build', 'workshop', 'biolab', 'god', 'wear')


def items(root):
    import json
    def rows(name):
        path=root/'data'/name
        if not path.is_file():
            raise ValueError('Refresh the extracted Icarus game data to load items.')
        return json.loads(path.read_text(encoding='utf-8-sig'))['Rows']
    labels={}
    for row in rows('Traits/D_Itemable.json'):
        label=row.get('DisplayName','')
        if label.startswith('NSLOCTEXT('):
            try:
                label=json.loads('['+label[len('NSLOCTEXT('):-1]+']')[-1]
            except ValueError:
                label=''
        labels[row['Name']]=label
    names={r['Name']:labels.get(r.get('Itemable',{}).get('RowName')) for r in rows('Items/D_ItemsStatic.json')}
    result={}
    for row in rows('Items/D_ItemTemplate.json'):
        key=row['Name']
        if re.fullmatch(r'[A-Za-z0-9_]+',key):
            result[key]=names.get(row.get('ItemStaticData',{}).get('RowName',key)) or key.replace('_',' ')
    return result


def quantity(label):
    import subprocess
    shell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    script="""Add-Type -AssemblyName Microsoft.VisualBasic
    [Microsoft.VisualBasic.Interaction]::InputBox($env:IMM_ITEM, 'Give Item - Quantity (1 to 999)', '1')"""
    value=subprocess.check_output([str(shell),'-NoProfile','-Command',script],
        env={**os.environ,'IMM_ITEM':label},creationflags=subprocess.CREATE_NO_WINDOW,text=True).strip()
    if not value:
        return None
    if not re.fullmatch('[1-9][0-9]{0,2}',value):
        raise ValueError('Enter a whole number from 1 to 999.')
    return int(value)


def give(root,content,key):
    import secrets
    catalog=items(root)
    if key not in catalog:
        raise ValueError('Unknown item template.')
    session=control(content,{}).get('session')
    if not session:
        raise ValueError('Connect the IMM companion first.')
    amount=quantity(catalog[key]+' ('+key+')')
    if amount is None:
        return None
    if control(content,{}).get('session')!=session:
        raise ValueError('Icarus session changed. Choose the item again.')
    folder=content.parent/'Binaries/Win64/ue4ss/Mods/LouxavIMM'
    if (folder/'user-channel.txt').is_file():
        folder=channel()
    token=secrets.token_hex(12)
    temp=folder/(token+'.tmp')
    target=folder/'give.txt'
    temp.write_text(f'{session} {token} {key} {amount}',encoding='ascii')
    try:
        temp.rename(target)
    finally:
        temp.unlink(missing_ok=True)
    for _ in range(80):
        time.sleep(.1)
        try:
            result=(folder/'given.txt').read_text('ascii').split()
        except OSError:
            continue
        if result[:1]==[token] and len(result)==2:
            target.unlink(missing_ok=True)
            if result[1].isdigit():
                added=int(result[1])
                if added==amount:
                    return f'Added {added} × {catalog[key]} to your backpack.'
                if added:
                    return f'Added {added} of {amount} × {catalog[key]}. Check available backpack space.'
                raise ValueError('The backpack count did not increase. Check available slots and the item requirements.')
            reason={
                'host':'Enter a solo prospect or host a local game.',
                'backpack':'The active character has no accessible backpack.',
                'template':'The running game could not load this item template.',
                'create':'Icarus could not create this item from its template.',
                'count':'Could not verify the backpack count. Check inventory before retrying.',
                'place':'Icarus could not place this item in your backpack.',
                'binding':'UE4SS could not prepare the inventory arguments.'
            }.get(result[1],'The companion could not process the request.')
            raise ValueError(f'{catalog[key]} ({key}) — {reason} See UE4SS.log for details.')
    try:
        if target.read_text('ascii').startswith(f'{session} {token} '):
            target.unlink()
    except OSError:
        pass
    raise ValueError('No confirmation from Icarus. Check inventory before retrying.')


def channel():
    return Path(os.environ.get('LOCALAPPDATA',Path.home()))/'Louxav/IMM/Session'


def control(content, request):
    loader = content.parent / 'Binaries/Win64/ue4ss'
    folder = loader / 'Mods/LouxavIMM'
    def offline(message, installed=False):
        return dict(ready=False, message=message, installed=installed)
    if not (loader / 'UE4SS.dll').is_file():
        return offline('Click Setup to install UE4SS 4 and the IMM companion, then restart Icarus.')
    if not (loader.parent/'dwmapi.dll').is_file():
        return offline('UE4SS installation incomplete. Check the game folder for dwmapi.dll.')
    if not (folder/'enabled.txt').is_file() or not (folder/'Scripts/main.lua').is_file():
        return offline('UE4SS detected. Click Setup to install the IMM companion.')
    if '-- IMM items v6' not in (folder/'Scripts/main.lua').read_text(encoding='utf8'):
        return dict(ready=False,installed=False,upgrade=True,message='Update the IMM companion for Give Item and Godmode, then restart Icarus.')
    if (folder/'user-channel.txt').is_file():
        folder = channel()
    status = folder / 'status.txt'
    try:
        if abs(time.time() - status.stat().st_mtime) > 8:
            raise ValueError
        session, flags, *details = status.read_text('ascii').strip().split()
        if 'items6' not in details:
            return offline('Restart Icarus to load the updated companion.', installed=True)
        if not re.fullmatch(r'\d+', session) or not re.fullmatch('[01E]{5}', flags):
            raise ValueError
    except (OSError, ValueError):
        return offline('Waiting for the companion. Restart Icarus after installation and check that UE4SS 4 loaded LouxavIMM.', installed=True)
    path = folder / 'request.txt'
    desired = '00000'
    if path.exists():
        raw = path.read_text('ascii').strip()
        if re.fullmatch(session + ' [01]{5}', raw):
            desired = raw.split()[1]
    if 'toggle' in request:
        i = KEYS.index(request['toggle'])
        desired = desired[:i] + ('1' if desired[i]=='0' else '0') + desired[i+1:]
        tmp = path.with_suffix('.tmp')
        with tmp.open('x',encoding='ascii') as stream:
            stream.write(session + ' ' + desired)
        try:
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    states = {k: 'error' if f=='E' else 'pending' if f!=d else 'on' if f=='1' else 'off'
              for k,f,d in zip(KEYS,flags,desired)}
    message = 'Connected · On confirms a game data change. Reopen crafting or shop screens to refresh costs.'
    if 'batch_error' in details:
        message = 'Free crafting is active but batch processing is unavailable. Check UE4SS.log.'
    if 'refill_error' in details:
        message='Godmode is partial. Live survival refills require a supported solo or host session.'
    if 'E' in flags:
        message = 'Some data could not be changed. Check UE4SS.log and restart Icarus to clear partial changes.'
    return dict(ready=True, session=session, installed=True, states=states, message=message)


LUA = r"""
-- IMM items v6
local dir = [==[@DIR@]==]
local session = tostring(os.time())
local states = {"0","0","0","0","0"}
local saved = {}
local function find(name)
    for _,dt in ipairs(FindAllOf("DataTable") or {}) do
        if dt:IsValid() and dt:GetFName():ToString()==name then return dt end
    end
    error("Missing "..name)
end

local function rowName(handle)
    if type(handle)=="string" then return handle end
    local name=handle.RowName or handle.Value or handle
    return type(name)=="string" and name or name:ToString()
end

local function furnace(name)
    name=name:lower()
    return name:find("furnace",1,true) or name:find("smelt",1,true)
end

local function smelting(row)
    local excluded=false
    row.RecipeSets:ForEach(function(_,entry)
        if furnace(rowName(entry:get())) then excluded=true end
    end)
    return excluded
end

-- Store plain numbers, never pointers to game rows across ticks.
local function costs(name, fields, scalars, cache, enable)
    local changed = 0
    find(name):ForEachRow(function(id,row)
        if name=="D_ProcessorRecipes" and smelting(row) then return end
        local function edit(object, field, key)
            local n = object[field]
            if type(n)~="number" then return end
            if enable and n>0 then
                cache[key]=n
                object[field]=0
                assert(object[field]==0)
                changed=changed+1
            elseif not enable and cache[key] and n==0 then
                object[field]=cache[key]
            end
        end
        for field,member in pairs(fields) do
            local entries=row[field]
            if entries then
                entries:ForEach(function(i,value)
                    edit(value:get(),member,id..":"..field..":"..i)
                end)
            end
        end
        for _,field in ipairs(scalars) do edit(row,field,id..":"..field) end
    end)
    if enable then assert(changed>0,"No editable costs in "..name) end
end

local function stats(values, cache, enable)
    local map=find("D_CharacterStartingStats"):FindRow("Base_Stats").StatsGranted
    for name,amount in pairs(values) do
        local key={Value=FName(name)}
        if enable then
            if map:Contains(key) then cache[name]=map:Find(key):get() else cache[name]=false end
            map:Add(key,amount)
            assert(map:Find(key):get()==amount)
        elseif cache[name]~=nil and map:Contains(key) and map:Find(key):get()==amount then
            if cache[name]==false then map:Remove(key) else map:Add(key,cache[name]) end
        end
    end
end

local batchError=false
local function batches()
    -- Only advance an active manual queue. Leave item creation and inventory checks to Icarus.
    local budget=128
    for _,station in ipairs(FindAllOf("ProcessingComponent") or {}) do
        if station:IsValid() and station.bProcessorActive then
            local set=rowName(station:GetRecipeSet())
            if not furnace(set) and (set=="Character" or set=="Cement_Mixer" or
                    set=="Mortar_And_Pestle" or set=="Fabricator" or set=="Manufacturer" or
                    set:find("Bench",1,true) or set:find("Forge",1,true)) then
                local count=station.ProcessingItem.CraftCount
                assert(type(count)=="number","Cannot read batch size")
                while count and count>0 and budget>0 and station.bProcessorActive do
                    budget=budget-1
                    station:Process(1)
                    if not station:IsValid() or not station.bProcessorActive then break end
                    local remaining=station.ProcessingItem.CraftCount
                    if not remaining or remaining>=count then break end
                    count=remaining
                end
            end
        end
    end
end

local function change(i, enable, cache)
    if i==1 then
        batchError=false
        costs("D_ProcessorRecipes",{Inputs="Count",QueryInputs="Count",ResourceInputs="RequiredUnits"},{"RequiredMillijoules"},cache,enable)
    elseif i==2 then
        costs("D_WorkshopItems",{ResearchCost="Amount",ReplicationCost="Amount"},{},cache,enable)
    elseif i==3 then
        costs("D_LivingItemShopItems",{Cost="Amount"},{},cache,enable)
    elseif i==4 then
        stats({["BaseHealthRegenPerMinute_+"]=60000,["BaseHealthRegenDelay_+"]=0,
            ["BaseStaminaRegenPerMinute_+"]=60000,["BaseStaminaRegenDelay_+"]=0,
            ["BaseStaminaRegenFromEmptyDelay_+"]=0,["BaseStaminaConsumed_+%"]=-100,
            ["BaseWaterConsumptionPerHour_+"]=0,["BaseOxygenConsumptionPerHour_+"]=0,
            ["BaseFoodConsumptionPerHour_+"]=0,["BaseOxygenConsumedPerStaminaUsed_+%"]=0,
            ["BaseWaterConsumedPerStaminaUsed_+%"]=0},cache,enable)
        costs("D_StaminaActionCosts",{},{"BeginActionCost","EndActionCost","PerSecondCost"},cache,enable)
    elseif i==5 then
        stats({["BaseItemWear_+%"]=-100,["BaseChanceToNotWearOnUse_%"]=100},cache,enable)
    end
end

local protected
local refillError,reportedRefill=false,false
local function protect(on)
    local controller=require("UEHelpers").GetPlayerController()
    local pawn=controller and controller:IsValid() and controller.Pawn
    if protected and (not on or not pawn or not protected:IsValid() or protected:GetAddress()~=pawn:GetAddress()) then
        if protected:IsValid() then protected.bCanBeDamaged=true end
        protected=nil
    end
    if on and pawn and pawn:IsValid() and pawn.bCanBeDamaged then
        pawn.bCanBeDamaged=false
        protected=pawn
    end
    refillError=false
    if on and pawn and pawn:IsValid() then
        local ok,err=pcall(function()
            assert(pawn:HasAuthority(),"Local host required")
            local proxy=controller:GetNetworkProxyComponent()
            assert(proxy and proxy:IsValid(),"No survival proxy")
            proxy:Cheat_AddHealth(100,true)
            proxy:Cheat_AddFood(100,true)
            proxy:Cheat_AddWater(100,true)
            proxy:Cheat_AddOxygen(100,true)
            proxy:Cheat_AddStamina(100,true)
        end)
        if not ok then
            if not reportedRefill then print("[IMM] "..tostring(err).."\n") end
            refillError=true
        end
        reportedRefill=refillError
    end
end

local giftStage
local function give(key,count)
    giftStage="host"
    local controller=require("UEHelpers").GetPlayerController()
    assert(controller and controller:IsValid() and controller.Pawn:IsValid() and controller.Pawn:HasAuthority(),"Local host required")
    local pawn=controller.Pawn
    giftStage="backpack"
    local bag=pawn.BackpackInventory
    if not bag or not bag:IsValid() then
        bag=pawn.Inventory:GetInventory({Value=FName("Backpack")})
    end
    assert(bag and bag:IsValid(),"No player backpack")
    giftStage="template"
    -- CreateItem expects a complete FItemData, not an FItemTemplateRowHandle.
    local template=find("D_ItemTemplate"):FindRow(key)
    assert(template and template.ItemStaticData,"Missing template "..key)
    local expected=template.ItemStaticData.RowName:ToString()
    assert(expected~="None","Missing static item for "..key)
    giftStage="create"
    local library=StaticFindObject("/Script/Icarus.Default__InventoryItemLibrary")
    assert(library and library:IsValid(),"Inventory library unavailable")
    local function total(kind)
        giftStage="count"
        local n=bag:FindItemCountByType(kind,false)
        assert(type(n)=="number","No backpack count")
        return n
    end
    local added=0
    for i=1,count do
        giftStage="create"
        local item=library:CreateItem(template,controller)
        local kind=item.ItemStaticData
        assert(kind and kind.RowName:ToString()==expected,"Invalid item template")
        local before=total(kind)
        giftStage="place"
        local placedLocation={}
        -- UE4SS 4 reads nested Lua arrays at stack index 1. An empty array
        -- can consume the next out parameter. Keep native arrays/structs
        -- from the template, omitting empty arrays for default construction.
        local data={ItemStaticData=kind,ItemOwnerLookupId=item.ItemOwnerLookupId}
        if #template.ItemDynamicData>0 then data.ItemDynamicData=template.ItemDynamicData end
        if #template.ItemCustomStats>0 then data.ItemCustomStats=template.ItemCustomStats end
        if item.DatabaseGUID and tostring(item.DatabaseGUID)~="" then
            data.DatabaseGUID=item.DatabaseGUID
        end
        -- Do not pass a borrowed data-table row as a writable out parameter.
        bag:AutomaticallyPlaceItem(data,placedLocation,false,true)
        local delta=total(kind)-before
        if delta<=0 then break end
        added=added+delta
        if added>=count or delta>1 then break end
    end
    return added
end

local lastGift
local function processGift()
    local path=dir.."give.txt"
    local file=io.open(path,"r")
    if not file then return end
    local line=file:read("*l") or ""
    file:close()
    if os.remove then pcall(os.remove,path) end
    local id,key,n=line:match("^"..session.." (%x+) ([%w_]+) (%d+)$")
    if not id or id==lastGift or tonumber(n)<1 or tonumber(n)>999 then return end
    lastGift=id
    local ok,err=pcall(give,key,tonumber(n))
    if not ok then
        print("[IMM] "..key.." "..giftStage.." "..tostring(err).."\n")
        if tostring(err):find("Out' parameter",1,true) then giftStage="binding" end
    end
    local reply=io.open(dir.."given.txt","w")
    if reply then reply:write(id.." "..(ok and tostring(err) or giftStage));reply:close() end
end

local last="00000"
LoopInGameThreadWithDelay(750,function()
    local f=io.open(dir.."request.txt","r")
    if f then
        local bits=(f:read("*l") or ""):match("^"..session.." ([01][01][01][01][01])$")
        f:close()
        if bits then
            for i=1,5 do
                local want=bits:sub(i,i)
                if want~=last:sub(i,i) then
                    saved[i]=saved[i] or {}
                    local ok,err=pcall(change,i,want=="1",saved[i])
                    if not ok then print("[IMM] "..tostring(err).."\n") end
                    states[i]=ok and want or "E"
                    if ok and want=="0" then saved[i]=nil end
                end
            end
            last=bits
        end
    end
    if states[4]=="1" or protected then
        local ok,err=pcall(protect,states[4]=="1")
        if not ok then states[4]="E";print("[IMM] "..tostring(err).."\n") end
    end
    processGift()
    if states[1]=="1" and not batchError then
        local ok,err=pcall(batches)
        if not ok then batchError=true;print("[IMM] "..tostring(err).."\n") end
    end
    local out=io.open(dir.."status.txt","w")
    if out then out:write(session.." "..table.concat(states).." items6"..(refillError and " refill_error" or "")..(batchError and " batch_error" or ""));out:close() end
    return false
end)
"""
