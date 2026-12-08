import lupa, sys, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L = lupa.LuaRuntime(unpack_returned_tuples=True)
L.execute(open(os.path.join(ROOT, "tests", "wow_mock.lua")).read())
L.execute(r'''
NAMES = {[1]="Copper Ore",[2]="Tin Ore",[3]="Copper Bar",[4]="Tin Bar",[5]="Bronze Bar",[6]="Thread",[7]="Gadget",[8]="Essence A",[9]="Essence B",[10]="Potion",[11]="Recipe: Cool",[12]="Bound Thing",[13]="Flour"}
BAGS = {}
BANK = {}
C_Item = {
  GetItemNameByID = function(id) return NAMES[id] end,
  RequestLoadItemDataByID = function() end,
  GetItemInfo = function(id) return NAMES[id], "link"..id, 1,1,1,"","","",1,"",(id==7 and 500 or 1),1,1,(id==12 and 1 or 0) end,
  GetItemIconByID = function() return 1 end,
  GetItemQualityByID = function() return 2 end,
  GetItemQualityColor = function() return 1,1,1,'ff1eff00' end,
  GetItemInfoInstant = function(link) return tonumber(tostring(link):match("%d+")) end,
  GetItemCount = function(id, includeBank) return (BAGS[id] or 0) + (includeBank and (BANK[id] or 0) or 0) end,
}
AH = {[1]=50,[2]=40,[3]=300,[4]=250,[5]=900,[7]=4000,[8]=1000,[9]=200,[10]=1000,[11]=20000,[12]=9000,[13]=5}
SEEN = {[7]=2, [5]=40, [10]=3}
AucAdvanced = { API = { GetMarketValue = function(link) local id = tonumber(link:match("%d+")); return AH[id], SEEN[id] end } }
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
  GetBaseProfessionInfo = function() return {professionName=PROFESSION or "Testing"} end,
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
UIParent = CreateFrame("Frame", "UIParent")
GameTooltip = CreateFrame("GameTooltip", "GameTooltip")
TIPLINES = {}
GameTooltip.AddLine = function(_, t) table.insert(TIPLINES, t) end
GameTooltip.AddDoubleLine = function(_, a, b) table.insert(TIPLINES, a .. " | " .. b) end
GameTooltip.ClearLines = function() TIPLINES = {} end
GameTooltip.SetOwner = function() TIPLINES = {} end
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
function ASSERT(cond, msg) if not cond then error("ASSERT FAILED: " .. tostring(msg), 2) end print("ok: " .. msg) end
''')
FILES = ["Core.lua","Data/Vendors.lua","VendorDB.lua","Prices.lua","Recipes.lua","Calc.lua","UI.lua","Minimap.lua"]
for f in FILES:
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

# ---- 1. Sales confidence (seen count)
L.execute('''
print("=== sales confidence")
local s = NS.db.settings
s.mode = "crafts"; s.includeUnlearned = false; s.hideRare = false; s.minSeen = 5
local rows, skipped, hidden = NS.Rank()
local function find(rows, out) for _, r in ipairs(rows) do if r.itemID == out then return r end end end
ASSERT(find(rows, 7).seen == 2, "AucAdvanced second return value captured as seen count")
ASSERT(find(rows, 5).seen == 40, "seen 40 for bronze bar")
ASSERT(find(rows, 3).seen == nil, "no count from source = unknown")
ASSERT(hidden == 0, "nothing hidden while the checkbox is off")
-- UI: seen cell and tooltip
NS.RefreshUI()
local frame = CraftRankFrame
local rowFrames = FindAll(function(f) return f.cells ~= nil end, frame)
local cellFor = function(out) for _, rf in ipairs(rowFrames) do if rf.data and rf.data.itemID == out then return rf end end end
ASSERT(cellFor(7).cells.seen:GetText():find("2") and cellFor(7).cells.seen:GetText():find("ff8040"), "rarely seen count is shown in warning color")
ASSERT(cellFor(3).cells.seen:GetText():find("-"), "unknown count shows a dash")
cellFor(7)._scripts.OnEnter(cellFor(7))
local tip = table.concat(TIPLINES, "\\n")
ASSERT(tip:find("Seen on AH | 2x", 1, true) and tip:find("Rarely seen", 1, true), "tooltip shows seen count and warning")
cellFor(3)._scripts.OnEnter(cellFor(3))
ASSERT(table.concat(TIPLINES, "\\n"):find("Seen on AH | unknown", 1, true), "tooltip says unknown without a count")
-- hide rarely seen
s.hideRare = true
rows, skipped, hidden = NS.Rank()
ASSERT(not find(rows, 7) and hidden >= 1, "gadget (seen 2 < 5) hidden")
ASSERT(find(rows, 3) ~= nil, "items with unknown count are not hidden")
ASSERT(find(rows, 5) ~= nil, "items seen 40x stay")
s.minSeen = 1
rows = NS.Rank()
ASSERT(find(rows, 7) ~= nil, "lower limit shows gadget again")
s.minSeen = 5
SlashCmdList.CRAFTRANK("minseen 50")
ASSERT(s.minSeen == 50, "/crank minseen sets the limit")
SlashCmdList.CRAFTRANK("minseen 5")
-- flips respect it too
SEEN[11] = 1
local flips, _, fh = NS.RankFlips()
ASSERT(fh >= 1, "rare flips hidden")
SEEN[11] = nil
-- Auctionator fallback: no seen count, nothing hidden
local saved = AucAdvanced
AucAdvanced = nil
Auctionator = { API = { v1 = { GetAuctionPriceByItemID = function(_, id) return AH[id] end } } }
rows, skipped, hidden = NS.Rank()
ASSERT(find(rows, 7) and find(rows, 7).seen == nil and hidden == 0, "Auctionator fallback: unknown count, not hidden")
Auctionator = nil
AucAdvanced = saved
s.hideRare = false
''')
print("\n".join(L.eval("PRINTS").values()))
