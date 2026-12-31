import tempfile
import unittest
from pathlib import Path
from server import cheats, loader as setup
from unittest.mock import patch


class Companion(unittest.TestCase):
    def test_install_session_and_acknowledgement(self):
        with tempfile.TemporaryDirectory() as root:
            loader = Path(root)/'Binaries/Win64/ue4ss'
            def check(**args):
                return cheats.control(Path(root)/'Content', args)
            self.assertFalse(check()['installed'])
            loader.mkdir(parents=True)
            (loader/'UE4SS.dll').touch()
            self.assertFalse(check()['installed'])
            (loader/'Mods').mkdir()
            (loader.parent/'dwmapi.dll').touch()
            (loader.parent/'Icarus-Win64-Shipping.exe').touch()
            channel=Path(root)/'session'
            mock=patch.object(cheats,'channel',return_value=channel)
            mock.start()
            self.addCleanup(mock.stop)
            setup.install(Path(root)/'Content')
            self.assertTrue(check()['installed'])
            self.assertFalse(check()['ready'])
            mod = loader/'Mods/LouxavIMM'
            self.assertTrue((mod/'enabled.txt').is_file())
            (mod/'enabled.txt').unlink()
            self.assertFalse(check()['installed'])
            (mod/'enabled.txt').touch()
            self.assertNotIn('@DIR@',(mod/'Scripts/main.lua').read_text(encoding='utf8'))
            status = channel/'status.txt'
            status.write_text('42 00000000 items10 host')
            self.assertEqual(check(toggle='build')['states']['build'],'pending')
            self.assertEqual(check(toggle='carry')['states']['carry'],'pending')
            self.assertEqual((channel/'request.txt').read_text(),'42 10001000')
            status.write_text('42 1000E000 items10 host')
            self.assertEqual(check()['states']['build'],'on')
            self.assertEqual(check()['states']['carry'],'error')
            status.write_text('43 00000000 items10 host')
            self.assertEqual(set(check()['states'].values()),{'off'})
            with self.assertRaises(ValueError):
                check(toggle='unexpected')
            status.write_text('43 00000000 items10 client')
            self.assertFalse(check()['can_manage_guests'])
            with self.assertRaisesRegex(ValueError,'Only the host'):
                check(toggle='guests')
            with self.assertRaisesRegex(ValueError,'Only the host'):
                check(toggle='storms')
            with self.assertRaisesRegex(ValueError,'Only the host'):
                check(toggle='upgrades')
            status.write_text('bad')
            self.assertFalse(check()['ready'])

    def test_upgrade_previous_companion(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            win=root/'Binaries/Win64'
            mod=win/'ue4ss/Mods/LouxavIMM'
            scripts=mod/'Scripts'
            scripts.mkdir(parents=True)
            (win/'Icarus-Win64-Shipping.exe').touch()
            (win/'dwmapi.dll').touch()
            (win/'ue4ss/UE4SS.dll').touch()
            (mod/'enabled.txt').touch()
            script=scripts/'main.lua'
            script.write_text('-- IMM items v7\ncustom',encoding='utf8')
            self.assertTrue(cheats.control(root/'Content',{})['upgrade'])
            with self.assertRaisesRegex(ValueError,'Custom companion'):
                setup.install(root/'Content')
            self.assertEqual(script.read_text(encoding='utf8'),'-- IMM items v7\ncustom')

    def test_gift_quantity(self):
        for amount in (True,None,0,1.5,-2,1000,'12'):
            with self.assertRaises(ValueError):
                cheats.give(None,None,'Wood',amount,'42')

    def test_lua_switches(self):
        try:
            from lupa import LuaRuntime
        except ImportError:
            self.skipTest('Lua simulation runs on the Windows builder')
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            lua = LuaRuntime()
            lua.execute("""
                function LoopInGameThreadWithDelay(ms,fn) if ms==100 then maintain=fn else tick=function() fn();maintain() end end end
                local hooks={}
                function RegisterHook(path,fn,post)
                    hooks[path]=post or fn
                    if path:find("ServerSendChatMessage",1,true) then chat=fn end
                end
                function result(path,obj,value)
                    local fn=hooks[path]
                    if fn then
                        local changed=fn({get=function() return obj end})
                        if changed~=nil then return changed end
                    end
                    return value
                end
                function makeInventory(id,weight)
                    return {weight=weight,GetAddress=function() return id end,IsValid=function() return true end,
                      GetTotalWeight=function(self) return result("/Script/Icarus.InventoryComponent:GetTotalWeight",self,self.weight) end,
                      DoInventoryUpdate=function(self) self.updates=(self.updates or 0)+1 end}
                end
                function FName(name) return name end
                pawn={bCanBeDamaged=true,IsValid=function() return true end,GetAddress=function() return 1 end}
                pawn.InventoryComponent=makeInventory(10,250000)
                other=makeInventory(20,987654)
                function pawn:GetInventoryComponent() return self.InventoryComponent end
                function pawn:GetCurrentInventoryWeight()
                    return result("/Game/BP/Player/BP_IcarusPlayerCharacterSurvival.BP_IcarusPlayerCharacterSurvival_C:GetCurrentInventoryWeight",self,self.InventoryComponent:GetTotalWeight())
                end
                function pawn:NotifyInventoryWeightChanged(weight)
                    local fn=hooks["/Script/Icarus.IcarusPlayerCharacterSurvival:NotifyInventoryWeightChanged"]
                    local value=weight
                    if fn then fn({get=function() return self end},{set=function(_,n) value=n end}) end
                    self.displayWeight=value
                end
                gifts=0
                pawn.BackpackInventory={IsValid=pawn.IsValid}
                function pawn.BackpackInventory:FindItemCountByType(kind,option) assert(option==false);return gifts end
                function pawn.BackpackInventory:AutomaticallyPlaceItem(item,location,a,b)
                    assert(type(location)=="table" and a==false and b==true)
                    assert(item.ItemStaticData.RowName:ToString()=="Uranium_Rod")
                    assert(item.ItemDynamicData==nil and item.ItemCustomStats==nil)
                    assert(item.CustomProperties==nil and item.RuntimeTags==nil)
                    gifts=math.min(12,gifts+1)
                end
                weather={IsValid=pawn.IsValid,HasAuthority=function() return true end,CurrentWeather={1},stops=0}
                function weather:ForceStopAllWeatherEvents() self.stops=self.stops+1;self.CurrentWeather={} end
                curves={}
                for i,name in ipairs({"PlayerBlueprint","PlayerTalent","SoloTalent","MountTalent","PetTalent","SettlementTalent"}) do
                    local key={Time=1,Value=i}
                    curves[name]={IsValid=pawn.IsValid,GetAddress=function() return i end,
                        GetFloatValue=function() return key.Value end,
                        FloatCurve={Keys={ForEach=function(self,fn) fn(1,{get=function() return key end}) end}}}
                end
                function StaticFindObject(path)
                    local name=path:match("/Game/Data/Character/C_(%a+)Growth%.")
                    if name then return curves[name] end
                    if path=="/Script/Icarus.Default__IcarusFunctionLibrary" then
                        return {IsValid=pawn.IsValid,GetWeatherController=function(self,context) assert(context==pawn);return weather end}
                    end
                    return {IsValid=pawn.IsValid,CreateItem=function(self,template,controller)
                        assert(template.ItemStaticData.RowName:ToString()=="Uranium_Rod")
                        return {ItemStaticData={RowName={ToString=function() return "Uranium_Rod" end}},
                            ItemDynamicData={},ItemCustomStats={},CustomProperties={Stats={}},RuntimeTags={GameplayTags={}}}
                    end}
                end
                function pawn:HasAuthority() return true end
                refills={}
                for _,name in ipairs({"Food","Oxygen","Health","Water","Stamina"}) do
                    pawn["GetMax"..name]=function() return 100 end
                    pawn["Get"..name]=function() return refills[name] or 5 end
                    pawn["Set"..name]=function(self,n) refills[name]=n end
                end
                station={IsValid=pawn.IsValid,bProcessorActive=true,ProcessingItem={CraftCount=100}}
                function station:GetRecipeSet() return {RowName="Cement_Mixer"} end
                function station:Process(energy)
                    assert(energy==1)
                    self.ProcessingItem.CraftCount=self.ProcessingItem.CraftCount-1
                end
                package.preload.UEHelpers=function() return {GetPlayerController=function()
                    return {IsValid=pawn.IsValid,GetAddress=function() return 2 end,Pawn=pawn,GetNetworkProxyComponent=function() return proxy end}
                end} end
                local stats={}
                function stats:Contains(k) return self[k.Value]~=nil end
                function stats:Add(k,v) self[k.Value]=v end
                function stats:Find(k) return {get=function() return self[k.Value] end} end
                function stats:Remove(k) self[k.Value]=nil end
                tables={}
                tables[1]={IsValid=pawn.IsValid,
                    GetFName=function() return {ToString=function() return "D_ItemTemplate" end} end,
                    FindRow=function(self,key)
                        if key=="Uranium_Rod" then return {ItemStaticData={RowName={ToString=function() return "Uranium_Rod" end}},
                            ItemDynamicData={},ItemCustomStats={},CustomProperties={Stats={}},RuntimeTags={GameplayTags={}}} end
                    end}
                function FindAllOf(kind)
                    if kind=="ProcessingComponent" then return {station} end
                    return tables
                end
                local function sets(name)
                    return {ForEach=function(self,fn) fn(1,{get=function() return {RowName=name} end}) end}
                end
                ore={Count=3}
                local furnace={RecipeSets=sets("Electric_Furnace"),RequiredMillijoules=15000,
                    Inputs={ForEach=function(self,fn) fn(1,{get=function() return ore end}) end}}
                for _,name in ipairs({"D_ProcessorRecipes","D_WorkshopItems","D_LivingItemShopItems","D_StaminaActionCosts","D_CharacterStartingStats"}) do
                    local entry={Count=6,Amount=30}
                    local array={ForEach=function(self,fn) fn(1,{get=function() return entry end}) end}
                    local row={RecipeSets=sets("Cement_Mixer"),Inputs=array,Cost=array,ResearchCost=array,BeginActionCost=5,StatsGranted=stats}
                    table.insert(tables,{item=entry,IsValid=pawn.IsValid,
                        GetFName=function() return {ToString=function() return name end} end,
                        ForEachRow=function(self,fn) fn("sample",row);if name=="D_ProcessorRecipes" then fn("steel",furnace) end end,
                        FindRow=function() return row end,row=row})
                end
            """)
            lua.execute(cheats.LUA.replace('@DIR@',folder.as_posix()+'/'))
            tick=lua.globals().tick
            tick()
            status=folder/'status.txt'
            session=status.read_text().split()[0]
            (folder/'give.txt').write_text(session+' abc Uranium_Rod 12')
            tick()
            tick()
            self.assertEqual(lua.globals().gifts,12)
            self.assertEqual((folder/'given.txt').read_text(),'abc 12')
            (folder/'give.txt').write_text(session+' def Uranium_Rod 2')
            tick()
            self.assertEqual((folder/'given.txt').read_text(),'def 0')
            (folder/'give.txt').write_text(session+' aaa Invalid 1')
            tick()
            self.assertEqual((folder/'given.txt').read_text(),'aaa template')
            for flags,count in [('11111111',0),('00000000',6)]:
                (folder/'request.txt').write_text(session+' '+flags)
                tick()
                tick()
                for stat in ['Health','Food','Water','Oxygen','Stamina']:
                    self.assertEqual(lua.globals().refills[stat],100)
                self.assertEqual(lua.eval('ore.Count'),3)
                self.assertEqual(lua.eval('station.ProcessingItem.CraftCount'),0)
                self.assertEqual(status.read_text(),session+' '+flags+' items10 host')
                self.assertEqual(lua.eval('tables[2].item.Count'),count)
                self.assertEqual(lua.eval('tables[5].row.BeginActionCost'),0 if count==0 else 5)
                self.assertEqual(lua.eval('pawn.InventoryComponent.weight'),250000)
                for i,name in enumerate(['PlayerBlueprint','PlayerTalent','SoloTalent','MountTalent','PetTalent','SettlementTalent'],1):
                    self.assertEqual(lua.eval('curves.'+name+':GetFloatValue(1)'),i+(5000 if count==0 else 0))
                if count==0:
                    lua.execute('assert(weather.stops==1);weather.CurrentWeather={2};maintain();maintain();assert(weather.stops==2)')
                else:
                    lua.execute('weather.CurrentWeather={3};maintain();assert(weather.stops==2)')
                self.assertEqual(lua.eval('pawn:GetCurrentInventoryWeight()'),0 if count==0 else 250000)
                self.assertEqual(lua.eval('pawn.displayWeight'),0 if count==0 else 250000)
                self.assertEqual(lua.eval('other:GetTotalWeight()'),987654)
                if count==0:
                    lua.execute('refills.Stamina=77;maintain();assert(refills.Stamina==77);refills.Stamina=100')
                    lua.execute('pawn:NotifyInventoryWeightChanged(9999999);assert(pawn.displayWeight==0)')
                    lua.execute("""
                        guestPawn=setmetatable({bCanBeDamaged=true,GetInventoryComponent=function() return nil end,InventoryComponent=makeInventory(30,400000),GetAddress=function() return 4 end,BackpackInventory={
                            IsValid=pawn.IsValid,FindItemCountByType=function() return received end,
                            AutomaticallyPlaceItem=function() received=received+1 end
                        }},{__index=pawn})
                        received=0
                        guest={IsValid=pawn.IsValid,Pawn=guestPawn,GetAddress=function() return 3 end}
                        function request(line)
                            chat({get=function() return guest end},{get=function() return line end})
                        end
                        request("!imm god on")
                        request("!imm carry on")
                        request("!imm give Uranium_Rod 1000")
                        request("!imm give Uranium_Rod 2")
                        maintain()
                        assert(not guestPawn.bCanBeDamaged and received==2 and gifts==12)
                        assert(guestPawn:GetCurrentInventoryWeight()==0 and guestPawn.displayWeight==0)
                        assert(guestPawn.InventoryComponent.weight==400000)
                    """)
            lua.execute('curves.PetTalent.GetFloatValue=function() return 0 end')
            (folder/'request.txt').write_text(session+' 00000001')
            tick()
            self.assertIn('0000000E',status.read_text())
            self.assertEqual(lua.eval('curves.PlayerBlueprint:GetFloatValue(1)'),1)
            lua.execute("""
                request("!imm give Uranium_Rod 1")
                maintain()
                assert(guestPawn.bCanBeDamaged and pawn.bCanBeDamaged and received==2)
                assert(guestPawn:GetCurrentInventoryWeight()==400000 and guestPawn.displayWeight==400000)
                function pawn:HasAuthority() return false end
                require("UEHelpers").GetPlayerController=function()
                    return {IsValid=pawn.IsValid,Pawn=pawn,GetAddress=function() return 2 end,
                        ServerSendChatMessage=function(self,line) sent=line end}
                end
            """)
            (folder/'request.txt').write_text(session+' 00000010')
            tick()
            self.assertIn('000000E0',status.read_text())
            self.assertEqual(lua.eval('weather.stops'),2)
            (folder/'request.txt').write_text(session+' 00010000')
            tick()
            self.assertEqual(lua.globals().sent,'!imm god on')
            self.assertIn('requested',status.read_text())
            (folder/'give.txt').write_text(session+' bbb Uranium_Rod 2')
            tick()
            self.assertEqual(lua.globals().sent,'!imm give Uranium_Rod 2')
            self.assertEqual(lua.globals().gifts,12)
            lua.execute('gifts=14')
            tick()
            self.assertEqual((folder/'given.txt').read_text(),'bbb 2')

    def test_setup_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            win=root/'Binaries/Win64'
            win.mkdir(parents=True)
            (win/'Icarus-Win64-Shipping.exe').touch()
            with patch('urllib.request.urlopen',return_value=setup.io.BytesIO(b'invalid')):
                with self.assertRaisesRegex(ValueError,'checksum'):
                    setup.install(root/'Content')
            self.assertFalse((win/'ue4ss').exists())
            (win/'dwmapi.dll').write_bytes(b'existing')
            with self.assertRaisesRegex(ValueError,'preserved'):
                setup.install(root/'Content')
            self.assertEqual((win/'dwmapi.dll').read_bytes(),b'existing')

    def test_windows_copy(self):
        with tempfile.TemporaryDirectory() as temp:
            parent=Path(temp)
            target=parent/'target'
            target.mkdir()
            source=parent/'sample'
            source.write_bytes(b'demo')
            setup.shell_copy(source,target)
            self.assertEqual((target/'sample').read_bytes(),b'demo')
