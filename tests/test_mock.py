import lupa, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = lupa.LuaRuntime(unpack_returned_tuples=True)
L.execute(r'''
wipe = function(t) for k in pairs(t) do t[k]=nil end return t end
tinsert = table.insert
SlashCmdList = {}
UISpecialFrames = {}
Enum = { CraftingReagentType = { Modifying=0, Basic=1, Finishing=2, Automatic=3 } }
local handlers = {}
function CreateFrame()
  local f = {}
  setmetatable(f, {__index=function(t,k) return function() return t end end})
  f.RegisterEvent = function(self, e) handlers[e] = handlers[e] or {}; table.insert(handlers[e], self) end
  f.SetScript = function(self, s, fn) self["_"..s] = fn end
  f.IsShown = function() return true end
  f.SetText = function(self, t) self.text = t end
  return f
end
function Fire(e, ...) for _, f in ipairs(handlers[e] or {}) do if f._OnEvent then f._OnEvent(f, e, ...) end end end
local timers = {}
C_Timer = { After = function(_, fn) table.insert(timers, fn) end }
function RunTimers() local t = timers; timers = {}; for _, fn in ipairs(t) do fn() end end
function UnitName() return "Jon" end
function GetRealmName() return "Realm" end
function GetBuildInfo() return "1.60.1", "71309", "", 16001 end
function GetMoneyString(c) return string.format("%dg%02ds%02dc", c//10000, (c//100)%100, c%100) end
PRINTS = {}
print = function(...) local t={...}; for i=1,#t do t[i]=tostring(t[i]) end; table.insert(PRINTS, table.concat(t," ")) end
NAMES = {[1]="Copper Ore",[2]="Tin Ore",[3]="Copper Bar",[4]="Tin Bar",[5]="Bronze Bar",[6]="Thread",[7]="Gadget",[8]="Essence A",[9]="Essence B",[10]="Potion",[11]="Recipe: Cool",[12]="Bound Thing",[13]="Flour"}
C_Item = {
  GetItemNameByID = function(id) return NAMES[id] end,
  RequestLoadItemDataByID = function() end,
  GetItemInfo = function(id) return NAMES[id], "link"..id, 1,1,1,"","","",1,"",(id==7 and 500 or 1),1,1,(id==12 and 1 or 0) end,
  GetItemIconByID = function() return 1 end,
  GetItemQualityByID = function() return 2 end,
  GetItemQualityColor = function() return 1,1,1,'ff1eff00' end,
  GetItemInfoInstant = function(link) return tonumber(link:match("%d+")) end,
}
AH = {[1]=50,[2]=40,[3]=300,[4]=250,[5]=900,[7]=4000,[8]=1000,[9]=200,[10]=1000,[11]=20000,[12]=9000,[13]=5}
AucAdvanced = { API = { GetMarketValue = function(link) return AH[tonumber(link:match("%d+"))] end } }
-- Recipes: id -> {output, qty, reagents={{itemID,count}}}
RECIPES = {
  [101] = {name="Smelt Copper", out=3, r={{1,1}}},
  [102] = {name="Smelt Tin", out=4, r={{2,1}}},
  [103] = {name="Smelt Bronze", out=5, qty=2, r={{3,1},{4,1}}},
  [104] = {name="Gadget", out=7, r={{5,2},{6,1}}},
  [105] = {name="A to B", out=9, r={{8,1}}},
  [106] = {name="B to A", out=8, r={{9,1}}},
  [107] = {name="Potion", out=10, r={{8,1}}, learned=false},
}
C_TradeSkillUI = {
  GetAllRecipeIDs = function() local t={} for id in pairs(RECIPES) do t[#t+1]=id end return t end,
  GetBaseProfessionInfo = function() return {professionName="Testing"} end,
  GetRecipeInfo = function(id) local r=RECIPES[id]; return {name=r.name, learned=r.learned ~= false} end,
  GetRecipeSchematic = function(id)
    local r = RECIPES[id]; local slots = {}
    for _, x in ipairs(r.r) do slots[#slots+1] = {required=true, reagentType=1, quantityRequired=x[2], reagents={{itemID=x[1]}}} end
    slots[#slots+1] = {required=false, reagentType=2, quantityRequired=1, reagents={{itemID=999}}}
    return {outputItemID=r.out, quantityMin=r.qty or 1, quantityMax=r.qty or 1, reagentSlotSchematics=slots}
  end,
}
Minimap = CreateFrame()
Minimap.GetWidth = function() return 140 end
Minimap.GetCenter = function() return 100, 100 end
Minimap.GetEffectiveScale = function() return 1 end
function GetCursorPosition() return 100, 200 end
GameTooltip = CreateFrame()
function GetZoneText() return "Ironforge" end
function UnitFactionGroup() return "Alliance" end
function InCombatLockdown() return false end
C_Map = { GetMapInfo = function(m) return {name="Map"..m} end }
C_AddOns = { LoadAddOn = function() return false end }
C_Map.GetBestMapForUnit = function() return nil end
MERCH = { {id=6, price=100, stackCount=5, numAvailable=-1}, {id=11, price=5000, stackCount=1, numAvailable=1}, {id=12, price=1000, stackCount=1, numAvailable=-1}, {id=13, price=10, stackCount=1, numAvailable=-1} }
function GetMerchantNumItems() return #MERCH end
function GetMerchantItemLink(i) return "item:"..MERCH[i].id end
C_MerchantFrame = { GetItemInfo = function(i) local m=MERCH[i]; return {price=m.price, stackCount=m.stackCount, numAvailable=m.numAvailable, hasExtendedCost=false} end }
''')
for f in ["Core.lua","Data/Vendors.lua","VendorDB.lua","Prices.lua","Recipes.lua","Calc.lua","UI.lua","Minimap.lua"]:
    src = open(os.path.join(ROOT, f)).read()
    L.execute("NS = NS or {}; local fn = assert(load(...)); fn('CraftRank', NS)", src)
L.execute('''
Fire("ADDON_LOADED","CraftRank")
assert(_G.CraftRankMinimapButton == nil or true)
SlashCmdList.CRAFTRANK("minimap"); assert(NS.db.settings.minimap.hide == true)
SlashCmdList.CRAFTRANK("minimap"); assert(NS.db.settings.minimap.hide == false)
CraftRank_OnAddonCompartmentEnter("CraftRank", GameTooltip)
CraftRank_OnAddonCompartmentLeave()
CraftRank_OnAddonCompartmentClick("CraftRank", "LeftButton")
print("--- minimap and addon menu ok")
Fire("MERCHANT_SHOW")
RunTimers()
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
SlashCmdList.CRAFTRANK("top 10")
SlashCmdList.CRAFTRANK("debug")
NS.db.settings.useSubCrafts = false
print("--- without sub-crafts")
SlashCmdList.CRAFTRANK("top 10")
NS.db.settings.useSubCrafts = true
NS.db.settings.includeUnlearned = true
print("--- incl unlearned, gadget tree:")
local rows = NS.Rank()
for _, row in ipairs(rows) do if row.recipe.output == 7 then
  local function dump(parts, ind) for _, p in ipairs(parts) do print(ind..p.count.." x "..NAMES[p.itemID].." "..p.source.." unit="..p.unit); if p.sub then dump(p.sub.parts, ind.."  ") end end end
  dump(row.cost.parts, "  ")
end end
SlashCmdList.CRAFTRANK("top 10")
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
print('UI status: '..tostring(CraftRankFrameStatus))
print('--- flips'); SlashCmdList.CRAFTRANK('flips'); NS.db.settings.mode='flips'; NS.RefreshUI(); local r=NS.RankFlips(); for _,x in ipairs(r) do print(NAMES[x.itemID], x.profit, x.col3) end; SlashCmdList.CRAFTRANK('debug'); print('UI ok')
''')
print("\n".join(L.eval("PRINTS").values()))
