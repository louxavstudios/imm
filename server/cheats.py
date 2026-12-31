"""Optional UE4SS 4 companion. Exchange switches and validated item requests with the running game."""
from pathlib import Path
import os
import re
import time

KEYS = ('build', 'workshop', 'biolab', 'god', 'carry', 'guests', 'storms', 'upgrades')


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


def give(root,content,key,amount,session):
    if type(amount) is not int or not 1 <= amount <= 999:
        raise ValueError('Enter a whole number from 1 to 999.')
    import secrets
    catalog=items(root)
    if key not in catalog:
        raise ValueError('Unknown item template.')
    if not session:
        raise ValueError('Connect the IMM companion first.')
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
                    return dict(complete=True,message=f'Added {added} × {catalog[key]} to your backpack.')
                if added:
                    return dict(complete=False,message=f'Added {added} of {amount} × {catalog[key]}. Check available backpack space.')
                raise ValueError('The backpack count did not increase. Check available slots and the item requirements.')
            reason={
                'host':'Enter a prospect first.',
                'guest':'Delivery unconfirmed. Check inventory and ask your host to enable Allow cheats for server clients.',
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


def control(content, request, *, installation_only=False):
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
    if '-- IMM items v10' not in (folder/'Scripts/main.lua').read_text(encoding='utf8'):
        return dict(ready=False,installed=False,upgrade=True,message='Update the IMM companion for Free Upgrades, then restart Icarus.')
    if installation_only:
        return offline('Launch Icarus to enable cheats.', True)
    if (folder/'user-channel.txt').is_file():
        folder = channel()
    status = folder / 'status.txt'
    try:
        if abs(time.time() - status.stat().st_mtime) > 8:
            raise ValueError
        session, flags, *details = status.read_text('ascii').strip().split()
        if 'items10' not in details:
            return offline('Restart Icarus to load the updated companion.', installed=True)
        if not re.fullmatch(r'\d+', session) or not re.fullmatch('[01E]{8}', flags):
            raise ValueError
    except (OSError, ValueError):
        return offline('Waiting for the companion. Restart Icarus after installation and check that UE4SS 4 loaded LouxavIMM.', installed=True)
    path = folder / 'request.txt'
    desired = '00000000'
    if path.exists():
        raw = path.read_text('ascii').strip()
        if re.fullmatch(session + ' [01]{8}', raw):
            desired = raw.split()[1]
    if 'toggle' in request:
        i = KEYS.index(request['toggle'])
        if request['toggle'] in ('guests','storms','upgrades') and 'host' not in details and desired[i]=='0':
            raise ValueError('Only the host can enable this option.')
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
    if 'requested' in details and states['god']=='on':
        states['god']='requested'
        message='Godmode requested in chat. Your host must enable Allow cheats for server clients.'
    if 'carry_requested' in details and states['carry']=='on':
        states['carry']='requested'
        message='Unlimited Carry requested in chat. Your host must enable Allow cheats for server clients.'
    if 'guest_error' in details:
        message='Could not verify every requested guest cheat. Check UE4SS.log.'
    if 'refill_error' in details:
        if states['god']=='on':
            states['god']='partial'
        message='Could not verify every survival stat. Check UE4SS.log.'
    if 'E' in flags:
        message = 'Some data could not be changed. Check UE4SS.log and restart Icarus to clear partial changes.'
    return dict(ready=True, session=session, installed=True, states=states, message=message,
                can_manage_guests='host' in details)


LUA = r"""
-- IMM items v10
local dir = [==[@DIR@]==]
local session = tostring(os.time())
local states = {"0","0","0","0","0","0","0","0"}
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

-- Match the previous Godmode: prevent stamina expenditure at its source.
local staminaCache={}
local staminaEnabled=false
local function staminaMode(enable)
    if enable==staminaEnabled and (enable or next(staminaCache)==nil) then return end
    local fields={"BeginActionCost","EndActionCost","PerSecondCost"}
    local tableData=find("D_StaminaActionCosts")
    local seen=0
    tableData:ForEachRow(function(id,row)
        for _,field in ipairs(fields) do
            local key=id..":"..field
            local n=row[field]
            if type(n)=="number" then
                seen=seen+1
                if enable and n~=0 then
                    staminaCache[key]=n
                    row[field]=0
                    assert(row[field]==0,"Stamina cost unchanged")
                elseif not enable and staminaCache[key]~=nil and n==0 then
                    row[field]=staminaCache[key]
                end
            end
        end
    end)
    assert(seen>0,"No stamina action costs")
    staminaEnabled=enable
    if not enable then staminaCache={} end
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

local function localPlayer()
    return require("UEHelpers").GetPlayerController()
end
local function valid(obj) return obj and obj:IsValid() end
local function active(c)
    return valid(c) and valid(c.Pawn)
end
local function host(c)
    return active(c) and c.Pawn:HasAuthority()
end

local protected={}
local guests={}
local guestCarry={}
local guestQueue={}
local hookReady=false
local hosting=nil
local refillError=false
local reported={}
local function release(id)
    if not id then return end
    local entry=protected[id]
    if entry and entry.protect and valid(entry.pawn) then entry.pawn.bCanBeDamaged=entry.damage end
    protected[id]=nil
    reported[id]=nil
end
local function refill(c,protect)
    local pawn=c.Pawn
    local id=c:GetAddress()
    if protected[id] and (not valid(protected[id].pawn) or protected[id].pawn:GetAddress()~=pawn:GetAddress()) then release(id) end
    local first=protected[id]==nil
    if first then protected[id]={pawn=pawn,damage=pawn.bCanBeDamaged,protect=protect} end
    if protect then pawn.bCanBeDamaged=false end
    local sources={}
    local function source(fn)
        local ok,obj=pcall(fn)
        if ok and valid(obj) then sources[#sources+1]=obj end
    end
    source(function() return pawn:GetSurvivalCharacterState() end)
    source(function() return pawn:GetPlayerCharacterState() end)
    source(function() return pawn.CharacterState end)
    source(function() return pawn.ActorState end)
    source(function() return pawn end)
    local missing={}
    local stats=protect and {"Health","Oxygen","Water","Food"} or {}
    if first then stats[#stats+1]="Stamina" end
    for _,stat in ipairs(stats) do
        local full=false
        for _,obj in ipairs(sources) do
            local ok,verified=pcall(function()
                local cap=obj["GetMax"..stat](obj)
                local get=obj["Get"..stat]
                if type(cap)~="number" or cap<=0 then return false end
                if get(obj)<cap then
                    local set=obj["Set"..stat]
                    local success,reason=pcall(function() set(obj,cap) end)
                    if not success and tostring(reason):find("expected 2 parameters",1,true) then set(obj,cap,false) end
                end
                return get(obj)>=cap-0.01
            end)
            if ok and verified then full=true;break end
        end
        if not full then missing[#missing+1]=stat end
    end
    if #missing>0 then
        if not reported[id] then reported[id]=true;print("[IMM] Unverified stats: "..table.concat(missing,", ").."\n") end
        return false
    end
    reported[id]=nil
    return true
end

-- The Blueprint queries this inventory component for its total weight.
-- Override only the selected player's reflected queries, not the capacity stat
-- or inventory contents. The game's normal weight update runs on both toggles.
local carryTargets={}
local carryHooks={}
local function selectedWeight(obj,kind)
    if not valid(obj) then return false end
    local address=obj:GetAddress()
    for _,entry in pairs(carryTargets) do
        local target=entry[kind]
        if valid(entry.pawn) and valid(target) and target:GetAddress()==address then return true end
    end
    return false
end
local function carryHooksReady()
    if not carryHooks.inventory then
        RegisterHook("/Script/Icarus.InventoryComponent:GetTotalWeight",function() end,function(context)
            if selectedWeight(context:get(),"inventory") then return 0 end
        end)
        carryHooks.inventory=true
    end
    if not carryHooks.pawn then
        pcall(RegisterHook,"/Game/BP/Player/BP_IcarusPlayerCharacterSurvival.BP_IcarusPlayerCharacterSurvival_C:GetCurrentInventoryWeight",function(context)
            if selectedWeight(context:get(),"pawn") then return 0 end
        end)
        carryHooks.pawn=true
    end
    if not carryHooks.notify then
        RegisterHook("/Script/Icarus.IcarusPlayerCharacterSurvival:NotifyInventoryWeightChanged",function(context,weight)
            if selectedWeight(context:get(),"pawn") then weight:set(0) end
        end)
        carryHooks.notify=true
    end
end
local function refreshWeight(entry)
    if not valid(entry.pawn) or not valid(entry.inventory) then return end
    entry.inventory:DoInventoryUpdate()
    entry.pawn:NotifyInventoryWeightChanged(entry.pawn:GetCurrentInventoryWeight())
end
local function releaseCarry(id)
    local entry=carryTargets[id]
    carryTargets[id]=nil
    if entry then refreshWeight(entry) end
end
local function playerInventory(pawn)
    local ok,component=pcall(function() return pawn:GetInventoryComponent() end)
    if ok and valid(component) then return component end
    return pawn.InventoryComponent
end
local function carryPlayer(c)
    assert(active(c),"Enter a prospect first")
    local id=c:GetAddress()
    local pawn=c.Pawn
    local inventory=playerInventory(pawn)
    assert(valid(inventory),"Player inventory unavailable")
    local entry=carryTargets[id]
    if entry and (not valid(entry.pawn) or entry.pawn:GetAddress()~=pawn:GetAddress() or
                    not valid(entry.inventory) or entry.inventory:GetAddress()~=inventory:GetAddress()) then
        releaseCarry(id)
        entry=nil
    end
    if not entry then
        carryHooksReady()
        entry={pawn=pawn,inventory=inventory}
        carryTargets[id]=entry
        local ok,err=pcall(function()
            refreshWeight(entry)
            assert(inventory:GetTotalWeight()==0 and pawn:GetCurrentInventoryWeight()==0,"Weight override did not register")
        end)
        if not ok then
            pcall(releaseCarry,id)
            error(err)
        end
    else
        assert(pawn:GetCurrentInventoryWeight()==0,"Player weight override lost")
    end
end

local function guestCommand(context,message)
    if not hosting or states[6]~="1" then return end
    local sender=context:get()
    if not host(sender) or not host(hosting) or sender:GetAddress()==hosting:GetAddress() then return end
    local value=message:get()
    local line=type(value)=="string" and value or value:ToString()
    local id=sender:GetAddress()
    if line=="!imm god on" then guests[id]=sender
    elseif line=="!imm god off" then guests[id]=nil;release(id)
    elseif line=="!imm carry on" then guestCarry[id]=sender
    elseif line=="!imm carry off" then guestCarry[id]=nil;releaseCarry(id)
    else
        local key,n=line:match("^!imm give ([%w_]+) (%d+)$")
        if key and #key<=128 and tonumber(n)>=1 and tonumber(n)<=999 and not guestQueue[id] then
            guestQueue[id]={sender,key,tonumber(n)}
        end
    end
end
local function enableGuests()
    local c=localPlayer()
    assert(host(c),"Only the host can allow guests")
    if not hookReady then
        RegisterHook("/Script/Icarus.IcarusPlayerController:ServerSendChatMessage",function(...)
            local ok,err=pcall(guestCommand,...)
            if not ok then print("[IMM] Guest request: "..tostring(err).."\n") end
        end)
        hookReady=true
    end
    hosting=c
end
local function disableGuests()
    hosting=nil
    for id in pairs(guests) do release(id) end
    guests={}
    for id in pairs(guestCarry) do releaseCarry(id) end
    guestCarry={}
    guestQueue={}
end
local function send(c,line)
    assert(active(c),"Enter a prospect first")
    c:ServerSendChatMessage(line)
end
local selfId=nil
local remoteGod=false
local carryId=nil
local remoteCarry=false
local function syncStamina()
    staminaMode(selfId~=nil or next(guests)~=nil)
end
local function god(enable)
    local c=localPlayer()
    if not enable then
        if selfId then release(selfId) end
        selfId=nil
        refillError=false
        if remoteGod and active(c) then send(c,"!imm god off") end
        remoteGod=false
        syncStamina()
        return
    end
    assert(active(c),"Enter a prospect first")
    local ok,err=pcall(staminaMode,true)
    if not ok then pcall(staminaMode,false);error(err) end
    selfId=c:GetAddress()
    remoteGod=not host(c)
    if remoteGod then
        local ok,err=pcall(send,c,"!imm god on")
        if not ok then selfId=nil;remoteGod=false;syncStamina();error(err) end
    end
end
-- Weather is shared across the prospect. Never advance the game clock.
local weatherOwner=nil
local weatherFailures=0
local function clearWeather()
    local c=localPlayer()
    assert(host(c) and c:GetAddress()==weatherOwner,"Weather host changed")
    local library=StaticFindObject("/Script/Icarus.Default__IcarusFunctionLibrary")
    assert(valid(library),"Weather library unavailable")
    local weather=library:GetWeatherController(c.Pawn)
    assert(valid(weather) and weather:HasAuthority(),"Weather controller unavailable")
    if #weather.CurrentWeather==0 then weatherFailures=0;return end
    assert(weatherFailures<10,"Weather did not clear")
    weather:ForceStopAllWeatherEvents()
    weatherFailures=weatherFailures+1
end
local function storms(enable)
    weatherOwner=nil
    weatherFailures=0
    if not enable then return end
    local c=localPlayer()
    assert(host(c),"Only the host can disable storms")
    weatherOwner=c:GetAddress()
    clearWeather()
end
local function carry(enable)
    local c=localPlayer()
    if not enable then
        if carryId then releaseCarry(carryId) end
        carryId=nil
        if remoteCarry and active(c) then send(c,"!imm carry off") end
        remoteCarry=false
        return
    end
    assert(active(c),"Enter a prospect first")
    carryPlayer(c)
    carryId=c:GetAddress()
    remoteCarry=not host(c)
    if remoteCarry then
        local ok,err=pcall(send,c,"!imm carry on")
        if not ok then releaseCarry(carryId);carryId=nil;remoteCarry=false;error(err) end
    end
end

-- D_CharacterGrowth points only. Leave XP, attributes and learned ranks alone.
local growthNames={"PlayerBlueprint","PlayerTalent","SoloTalent","MountTalent","PetTalent","SettlementTalent"}
local function growthAsset(name,load)
    local path="/Game/Data/Character/C_"..name.."Growth"
    path=path..".C_"..name.."Growth"
    local curve=StaticFindObject(path)
    if load and not valid(curve) then
        LoadAsset(path)
        curve=StaticFindObject(path)
    end
    return curve
end
local function restoreGrowth(cache)
    for name,entry in pairs(cache) do
        local curve=growthAsset(name,false)
        if valid(curve) and curve:GetAddress()==entry.address then
            curve.FloatCurve.Keys:ForEach(function(i,ref)
                local old=entry.keys[i]
                local key=ref:get()
                if old and key.Time==old.time and key.Value==old.boost then
                    key.Value=old.value
                    assert(key.Value==old.value,"Could not restore "..name)
                end
            end)
        end
    end
end
local function upgrades(enable,cache)
    if not enable then return restoreGrowth(cache) end
    assert(host(localPlayer()),"Enter a solo or hosted prospect first")
    local ok,err=pcall(function()
        for _,name in ipairs(growthNames) do
            local curve=growthAsset(name,true)
            assert(valid(curve),"Missing point curve "..name)
            local entry={address=curve:GetAddress(),keys={}}
            cache[name]=entry
            curve.FloatCurve.Keys:ForEach(function(i,ref)
                local key=ref:get()
                -- More than the 4,262 rank rewards in the current D_Talents.
                local old={time=key.Time,value=key.Value,boost=key.Value+5000}
                entry.keys[i]=old
                key.Value=old.boost
                assert(key.Value==old.boost,"Cannot edit "..name)
            end)
            local _,sample=next(entry.keys)
            assert(sample and math.abs(curve:GetFloatValue(sample.time)-sample.boost)<0.1,
                   "Point curve verification failed: "..name)
        end
    end)
    if not ok then restoreGrowth(cache);error(err) end
end

local function change(i, enable, cache)
    if i==1 then
        batchError=false
        costs("D_ProcessorRecipes",{Inputs="Count",QueryInputs="Count",ResourceInputs="RequiredUnits"},{"RequiredMillijoules"},cache,enable)
    elseif i==2 then
        costs("D_WorkshopItems",{ResearchCost="Amount",ReplicationCost="Amount"},{},cache,enable)
    elseif i==3 then
        costs("D_LivingItemShopItems",{Cost="Amount"},{},cache,enable)
    elseif i==4 then god(enable)
    elseif i==6 then if enable then enableGuests() else disableGuests();syncStamina() end
    elseif i==5 then carry(enable)
    elseif i==7 then storms(enable)
    elseif i==8 then upgrades(enable,cache)
    end
end

local giftStage
local pending
local function give(key,count,recipient)
    giftStage="host"
    local controller=recipient or localPlayer()
    assert(active(controller),"Enter a prospect first")
    local pawn=controller.Pawn
    giftStage="backpack"
    local bag=pawn.BackpackInventory
    if not bag or not bag:IsValid() then
        bag=playerInventory(pawn):GetInventory({Value=FName("Backpack")})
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
    if not host(controller) then
        assert(not recipient)
        local kind=template.ItemStaticData
        local before=total(kind)
        giftStage="guest"
        send(controller,"!imm give "..key.." "..count)
        pending={read=function()
            assert(valid(bag))
            return total(kind)-before
        end,count=count,expires=os.time()+5}
        return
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
    if pending then
        local ok,delta=pcall(pending.read)
        if ok and delta<pending.count and os.time()<pending.expires then return end
        local reply=io.open(dir.."given.txt","w")
        local result=ok and delta>0 and math.min(delta,pending.count) or "guest"
        if reply then reply:write(pending.id.." "..result);reply:close() end
        pending=nil
        return
    end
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
    if ok and pending then pending.id=id;return end
    if not ok then
        print("[IMM] "..key.." "..giftStage.." "..tostring(err).."\n")
        if tostring(err):find("Out' parameter",1,true) then giftStage="binding" end
    end
    local reply=io.open(dir.."given.txt","w")
    if reply then reply:write(id.." "..(ok and tostring(err) or giftStage));reply:close() end
end

local guestError=false
local function maintain()
    local c=localPlayer()
    if states[4]=="1" then
        if not active(c) or c:GetAddress()~=selfId or host(c)==remoteGod then
            release(selfId)
            selfId=nil
            remoteGod=false
            states[4]="E"
        else
            if not remoteGod then
                local ok,verified=pcall(refill,c,true)
                refillError=not (ok and verified)
            end
        end
    end
    if states[5]=="1" then
        if not active(c) or c:GetAddress()~=carryId or host(c)==remoteCarry then
            if carryId then releaseCarry(carryId) end
            carryId=nil
            remoteCarry=false
            states[5]="E"
        else
            local ok,err=pcall(carryPlayer,c)
            if not ok then
                print("[IMM] Unlimited Carry: "..tostring(err).."\n")
                pcall(releaseCarry,carryId)
                carryId=nil
                remoteCarry=false
                states[5]="E"
            end
        end
    end
    syncStamina()
    if not hosting then return end
    if not host(c) or not host(hosting) or c:GetAddress()~=hosting:GetAddress() then
        disableGuests()
        syncStamina()
        states[6]="E"
        return
    end
    for id,guest in pairs(guests) do
        if host(guest) then
            local ok,verified=pcall(refill,guest,true)
            if not ok or not verified then guestError=true end
        else
            release(id)
            guests[id]=nil
        end
    end
    syncStamina()
    for id,guest in pairs(guestCarry) do
        if host(guest) then
            local ok,err=pcall(carryPlayer,guest)
            if not ok then guestError=true;print("[IMM] Guest Carry: "..tostring(err).."\n");guestCarry[id]=nil;pcall(releaseCarry,id) end
        else
            guestCarry[id]=nil
            releaseCarry(id)
        end
    end
    for id,entry in pairs(guestQueue) do
        guestQueue[id]=nil
        if host(entry[1]) then
            local ok,err=pcall(give,entry[2],entry[3],entry[1])
            if not ok then print("[IMM] Guest gift: "..tostring(err).."\n") end
        end
    end
end
LoopInGameThreadWithDelay(100,function()
    if states[7]=="1" then
        local ok,err=pcall(clearWeather)
        if not ok then
            states[7]="E"
            storms(false)
            print("[IMM] Disable Storms: "..tostring(err).."\n")
        end
    end
    if hosting or states[4]=="1" or states[5]=="1" or staminaEnabled then
        guestError=false
        local ok,err=pcall(maintain)
        if not ok then refillError=true end
    end
    return false
end)

local last="00000000"
LoopInGameThreadWithDelay(750,function()
    local f=io.open(dir.."request.txt","r")
    if f then
        local bits=(f:read("*l") or ""):match("^"..session.." ([01][01][01][01][01][01][01][01])$")
        f:close()
        if bits then
            for i=1,8 do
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
    if states[8]=="1" then
        local ok,err=pcall(function()
            assert(host(localPlayer()),"Upgrade host changed")
            for name,entry in pairs(saved[8]) do
                local curve=growthAsset(name,false)
                assert(valid(curve) and curve:GetAddress()==entry.address,"Point curve changed: "..name)
            end
        end)
        if not ok then
            states[8]="E"
            pcall(restoreGrowth,saved[8])
            print("[IMM] Free Upgrades: "..tostring(err).."\n")
        end
    end
    processGift()
    if states[1]=="1" and not batchError then
        local ok,err=pcall(batches)
        if not ok then batchError=true;print("[IMM] "..tostring(err).."\n") end
    end
    local ok,role=pcall(function()
        local c=localPlayer()
        return host(c) and " host" or (active(c) and " client" or "")
    end)
    if not ok then role="" end
    local out=io.open(dir.."status.txt","w")
    if out then out:write(session.." "..table.concat(states).." items10"..role..(remoteGod and " requested" or "")..(remoteCarry and " carry_requested" or "")..(hosting and guestError and " guest_error" or "")..(refillError and " refill_error" or "")..(batchError and " batch_error" or ""));out:close() end
    return false
end)
"""
