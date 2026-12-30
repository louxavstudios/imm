import tempfile
import unittest
from pathlib import Path
from server import cheats


class Companion(unittest.TestCase):
    def test_install_session_and_acknowledgement(self):
        with tempfile.TemporaryDirectory() as root:
            loader = Path(root)/'Binaries/Win64/ue4ss'
            def check(**args):
                return cheats.control(Path(root)/'Content', args, lambda _: True)
            self.assertFalse(check()['install'])
            loader.mkdir(parents=True)
            (loader/'UE4SS.dll').touch()
            self.assertTrue(check()['install'])
            self.assertFalse(check(install=True)['ready'])
            mod = loader/'Mods/LouxavIMM'
            self.assertTrue((mod/'enabled.txt').is_file())
            self.assertNotIn('@DIR@',(mod/'Scripts/main.lua').read_text(encoding='utf8'))
            status = mod/'status.txt'
            status.write_text('42 00000')
            self.assertEqual(check(toggle='build')['states']['build'],'pending')
            self.assertEqual(check(toggle='wear')['states']['wear'],'pending')
            self.assertEqual((mod/'request.txt').read_text(),'42 10001')
            status.write_text('42 1000E')
            self.assertEqual(check()['states']['build'],'on')
            self.assertEqual(check()['states']['wear'],'error')
            status.write_text('43 00000')
            self.assertEqual(set(check()['states'].values()),{'off'})
            with self.assertRaises(ValueError):
                check(toggle='unexpected')
            status.write_text('bad')
            self.assertFalse(check()['ready'])

    def test_lua_switches(self):
        try:
            from lupa import LuaRuntime
        except ImportError:
            self.skipTest('Lua simulation runs on the Windows builder')
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            lua = LuaRuntime()
            lua.execute("""
                function LoopInGameThreadWithDelay(ms,fn) tick=fn end
                function FName(name) return name end
                local pawn={bCanBeDamaged=true,IsValid=function() return true end,GetAddress=function() return 1 end}
                package.preload.UEHelpers=function() return {GetPlayerController=function()
                    return {IsValid=pawn.IsValid,Pawn=pawn}
                end} end
                local stats={}
                function stats:Contains(k) return self[k.Value]~=nil end
                function stats:Add(k,v) self[k.Value]=v end
                function stats:Find(k) return {get=function() return self[k.Value] end} end
                function stats:Remove(k) self[k.Value]=nil end
                tables={}
                function FindAllOf() return tables end
                for _,name in ipairs({"D_ProcessorRecipes","D_WorkshopItems","D_LivingItemShopItems","D_StaminaActionCosts","D_CharacterStartingStats"}) do
                    local entry={Count=6,Amount=30}
                    local array={ForEach=function(self,fn) fn(1,{get=function() return entry end}) end}
                    local row={Inputs=array,Cost=array,ResearchCost=array,BeginActionCost=5,StatsGranted=stats}
                    table.insert(tables,{item=entry,IsValid=pawn.IsValid,
                        GetFName=function() return {ToString=function() return name end} end,
                        ForEachRow=function(self,fn) fn("sample",row) end,
                        FindRow=function() return row end})
                end
            """)
            lua.execute(cheats.LUA.replace('@DIR@',folder.as_posix()+'/'))
            tick=lua.globals().tick
            tick()
            status=folder/'status.txt'
            session=status.read_text().split()[0]
            for flags,count in [('11111',0),('00000',6)]:
                (folder/'request.txt').write_text(session+' '+flags)
                tick()
                self.assertEqual(status.read_text(),session+' '+flags)
                self.assertEqual(lua.eval('tables[1].item.Count'),count)
