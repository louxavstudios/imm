"""Optional UE4SS 4 companion. Only exchange fixed flags with the running game."""
from pathlib import Path
import os
import re
import time

KEYS = ('build', 'workshop', 'biolab', 'god', 'wear', 'carry')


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
    if 'BaseWeightCapacity_+' not in (folder/'Scripts/main.lua').read_text(encoding='utf8'):
        return dict(ready=False,installed=False,upgrade=True,message='Update the IMM companion for Unlimited Carry, then restart Icarus.')
    if (folder/'user-channel.txt').is_file():
        folder = channel()
    status = folder / 'status.txt'
    try:
        if abs(time.time() - status.stat().st_mtime) > 8:
            raise ValueError
        session, flags = status.read_text('ascii').strip().split()
        if not re.fullmatch(r'\d+', session) or not re.fullmatch('[01E]{6}', flags):
            raise ValueError
    except (OSError, ValueError):
        return offline('Waiting for the companion. Restart Icarus after installation and check that UE4SS 4 loaded LouxavIMM.', installed=True)
    path = folder / 'request.txt'
    desired = '000000'
    if path.exists():
        raw = path.read_text('ascii').strip()
        if re.fullmatch(session + ' [01]{6}', raw):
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
    if 'E' in flags:
        message = 'Some data could not be changed. Check UE4SS.log and restart Icarus to clear partial changes.'
    return dict(ready=True, installed=True, states=states, message=message)


LUA = r"""
local dir = [==[@DIR@]==]
local session = tostring(os.time())
local states = {"0","0","0","0","0","0"}
local saved = {}
local function find(name)
    for _,dt in ipairs(FindAllOf("DataTable") or {}) do
        if dt:IsValid() and dt:GetFName():ToString()==name then return dt end
    end
    error("Missing "..name)
end

-- Store plain numbers, never pointers to game rows across ticks.
local function costs(name, fields, scalars, cache, enable)
    local changed = 0
    find(name):ForEachRow(function(id,row)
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

local function change(i, enable, cache)
    if i==1 then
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
    else
        stats({["BaseWeightCapacity_+"]=1000000},cache,enable)
    end
end

local protected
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
end

local last="000000"
LoopInGameThreadWithDelay(750,function()
    local f=io.open(dir.."request.txt","r")
    if f then
        local bits=(f:read("*l") or ""):match("^"..session.." ([01][01][01][01][01][01])$")
        f:close()
        if bits then
            for i=1,6 do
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
    local out=io.open(dir.."status.txt","w")
    if out then out:write(session.." "..table.concat(states));out:close() end
    return false
end)
"""
