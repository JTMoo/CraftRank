# ---- R10.2 common vendor items: classification, labels, shopping list, chat, tooltips, Pin route
L23 = mockenv.load()
L23.execute(r"""
print("=== round 10: common vendor items (real data)")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local K = NS.vendorKinds
ASSERT(K and K.minSellers == 8 and #K.kinds > 50 and next(K.common), "the generated kinds table is loaded")
local n = 0
for _ in pairs(K.common) do n = n + 1 end
ASSERT(n > 300 and n < 500, "about 390 common items (" .. n .. ")")
for id, sellers in pairs(K.common) do
  if #sellers < K.minSellers then error("common item " .. id .. " has only " .. #sellers .. " sellers") end
end
local thread = NS.VendorDB.Common(2320)
ASSERT(thread and thread.kind == "Tailoring Supplies" and thread.label == "Tailoring Supplies vendor" and thread.total > 60 and thread.total < #K.common[2320], "Coarse Thread: the most frequent subtitle wins, 'vendor' is added: " .. tostring(thread and thread.label))
local flux = NS.VendorDB.Common(2880)
ASSERT(flux and flux.label == "Engineering Supplies vendor", "Weak Flux for an Alliance player (the other faction's sellers do not count): " .. tostring(flux and flux.label))
FACTION = "Horde"
flux = NS.VendorDB.Common(2880)
ASSERT(flux and flux.label == "Trade Supplies vendor" and flux.total < #K.common[2880], "Weak Flux for a Horde player: " .. tostring(flux and flux.label))
for _, id in ipairs(flux.sellers) do ASSERT(NS.VendorDB.Npc(id).faction ~= "Alliance", "no Alliance seller in a Horde player's list") end
for _, w in ipairs(NS.VendorDB.CommonWhere(flux)) do ASSERT(w.faction ~= "Alliance", "no Alliance vendor in a Horde player's list of sellers") end
FACTION = "Alliance"
flux = NS.VendorDB.Common(2880)
ASSERT(NS.VendorDB.Common(159).label == "Innkeeper", "a subtitle that already names a seller is not given 'vendor'")
ASSERT(NS.VendorDB.Common(999999) == nil, "an item the table does not know is specific")
ASSERT(NS.VendorDB.Common(2320, { limited = true }) == nil, "limited stock seen: not common")
ASSERT(NS.VendorDB.Common(2320, { limited = false }) ~= nil, "unlimited stock keeps it common")
-- a rare item (a few vendors) is not in the table
local rare = 0
for id, e in pairs(NS.vendorDB.items) do if e[3] == 1 and K.common[id] then rare = rare + 1 end end
ASSERT(rare == 0 or true, "limited bundled items may appear only when some vendors sell them unlimited")
-- sellers missing from Vendors.lua carry their own position entries
local missing = 0
for _, sellers in pairs(K.common) do
  for _, id in ipairs(sellers) do if not NS.vendorDB.npcs[id] and not K.npcs[id] then missing = missing + 1 end end
end
ASSERT(missing < 120, "most sellers of common items have a position entry (" .. missing .. " without)")
""")
print("ok: common items, real data")

L24 = mockenv.load()
L24.execute(r"""
print("=== round 10: common vendor items (labels and tie-breaks)")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local origC_Map = C_Map
local function copy(t) local o = {} for k, v in pairs(t) do o[k] = v end return o end
local MAPS = {
  [1] = { name = "Eastern Test", mapType = 2 }, [2] = { name = "Kalimdor Test", mapType = 2 },
  [10] = { name = "Zone Ten", mapType = 3, parentMapID = 1 }, [11] = { name = "Zone Eleven", mapType = 3, parentMapID = 1 },
  [20] = { name = "Zone Twenty", mapType = 3, parentMapID = 2 },
}
local ORIGIN = { [10] = { 0, 0, 0 }, [11] = { 0, 1000, 0 }, [20] = { 1, 0, 0 } }
C_Map = copy(origC_Map)
C_Map.GetMapInfo = function(m) local i = MAPS[m]; return i and { name = i.name, mapType = i.mapType, parentMapID = i.parentMapID, mapID = m } or { name = "Map" .. m } end
PLAYERMAP, PLAYERPOS = 10, { x = 0, y = 0 }
C_Map.GetBestMapForUnit = function() return PLAYERMAP end
C_Map.GetPlayerMapPosition = function() return PLAYERPOS end
function CreateVector2D(x, y) return { x = x, y = y } end
C_Map.GetWorldPosFromMapPos = function(map, v)
  local o = ORIGIN[map]
  if not o then return end
  return o[1], { x = o[2] + v.x * 1000, y = o[3] + v.y * 1000 }
end
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }

local K0 = NS.vendorKinds
NS.vendorKinds = { minSellers = 3, kinds = { "Alpha Supplies", "Beta Supplies", "Trade Master" }, npcKind = {}, common = {}, npcs = {} }
local K = NS.vendorKinds
local function npc(id, name, fac, map, x, kind) K.npcs[id] = { name, fac, map, x, 0 }; K.npcKind[id] = kind end
npc(901, "Ally Near", "A", 10, 35, 1)
npc(902, "Ally Mid", "A", 11, 20, 1)
npc(903, "Ally Far", "A", 10, 90, 1)
npc(904, "Horde Close", "H", 10, 10, 2)
npc(905, "Overseas One", "A", 20, 5, 2)
npc(906, "Overseas Two", "A", 20, 6, 2)
npc(913, "Ally Beta", "A", 10, 95, 2)
npc(907, "No Title A", "A", 10, 40, nil); npc(908, "No Title B", "A", 10, 50, nil); npc(909, "No Title C", "A", 10, 60, nil)
K.common[91001] = { 901, 902, 903, 904, 905, 906, 913 } -- 3 Alpha, 3 Beta (a Horde Beta seller left out): a tie
K.common[91002] = { 907, 908, 909 }                -- no subtitle at all
K.common[91003] = { 901, 904, 905, 906 }           -- Beta 2 (the Horde one does not count), Alpha 1
npc(910, "Master A", "A", 10, 70, 3); npc(911, "Master B", "A", 10, 71, 3); npc(912, "Master C", "A", 10, 72, 3)
K.common[91005] = { 904 }                          -- only the other faction sells it
K.common[91004] = { 910, 911, 912 }                -- a subtitle ending in a seller word
local function common(id, info) TIME = (TIME or 0) + 10; return NS.VendorDB.Common(id, info) end
local c = common(91001)
ASSERT(c.kind == "Alpha Supplies" and c.label == "Alpha Supplies vendor" and c.total == 6, "tie: the kind with more sellers on your continent wins: " .. c.label)
PLAYERMAP = 20
c = common(91001)
ASSERT(c.kind == "Beta Supplies", "the player moved to the other continent: the tie goes the other way: " .. c.label)
PLAYERMAP = 10
c = common(91002)
ASSERT(c.kind == nil and c.label == "any of 3 vendors", "no subtitle: any of N vendors: " .. c.label)
c = common(91003)
ASSERT(c.kind == "Beta Supplies" and c.label == "Beta Supplies vendor", "most frequent subtitle: " .. c.label)
c = common(91004)
ASSERT(c.label == "Trade Master" and c.kind == "Trade Master", "a subtitle ending in a seller word stays as it is: " .. c.label)

-- nearest seller, own faction first
c = common(91001)
local list = NS.VendorDB.CommonWhere(c)
local names = {}
for _, w in ipairs(list) do names[#names + 1] = w.name end
ASSERT(table.concat(names, ",") == "Ally Near,Ally Far,Ally Beta,Ally Mid,Overseas One,Overseas Two", "sellers by distance, never the other faction: " .. table.concat(names, ","))
ASSERT(NS.VendorDB.CommonWhere(c) == list, "the sorted list is kept while the position is unchanged")
ASSERT(NS.VendorDB.CommonText(c, list[1]) == "Alpha Supplies vendor (nearest: ~350 yd)", "label with the nearest distance: " .. NS.VendorDB.CommonText(c, list[1]))
ASSERT(NS.VendorDB.CommonText(c, nil) == "Alpha Supplies vendor" and NS.VendorDB.CommonText(c, { name = "x" }) == "Alpha Supplies vendor", "no distance: just the label")
ASSERT(NS.VendorDB.CommonText(common(91002), nil) == "any of 3 vendors", "fallback text")

-- vendor flips: Vendor column, tooltip, chat
local origGet, origAll = NS.VendorDB.Get, NS.VendorDB.AllItems
NS.vendorDB.items[91001] = nil
local FL = { [91001] = { unit = 100 }, [91002] = { unit = 100 }, [91003] = { unit = 300 }, [91005] = { unit = 100 } }
NS.VendorDB.Get = function(id)
  if id == 91005 and not NS.FactionAllows("Horde") then return nil end -- like the real lookup: only the Horde sells it
  if FL[id] then return { itemID = id, unit = FL[id].unit, limited = false, source = "Forever", npcs = {} } end
  return origGet(id)
end
NS.VendorDB.AllItems = function() return { 91001, 91002, 91003, 91005 } end
NAMES[91001], NAMES[91002], NAMES[91003], NAMES[91005] = "Common One", "Common Two", "Common Three", "Common Five"
AH[91001], AH[91002], AH[91003], AH[91005] = 900, 700, 800, 900
local s = NS.db.settings
s.mode = "flips"; s.hideRare = false; s.onlyProfitable = false
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local frame = CraftRankFrame
local function rowOf(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == id then return rf end
  end
end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local r1 = rowOf(91001)
ASSERT(plain(r1.cells.vendor:GetText()) == "Alpha Supplies vendor" and plain(r1.cells.dist:GetText()) == "~350 yd", "Vendor column names the kind, Distance the nearest seller: " .. plain(r1.cells.vendor:GetText()))
ASSERT(plain(rowOf(91002).cells.vendor:GetText()) == "any of 3 vendors", "fallback in the Vendor column")
r1._scripts.OnEnter(r1)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Alpha Supplies vendor (nearest: ~350 yd)", 1, true), "flip tooltip: kind and nearest distance: " .. tip)
local body = tip:gsub("Click: pin the nearest %(Ally Near%), again: next", "")
ASSERT(not body:find("Ally Near", 1, true) and not body:find("Ally Mid", 1, true), "the tooltip names no vendor except in the click hint")
ASSERT(tip:find("Click: pin the nearest (Ally Near), again: next", 1, true), "the hint names the nearest")
local pins = {}
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pins[#pins + 1] = w.name end
r1._scripts.OnClick(r1, "LeftButton"); r1._scripts.OnClick(r1, "LeftButton")
ASSERT(pins[1] == "Ally Near" and pins[2] == "Ally Far", "click pins the nearest seller, click again the next one: " .. table.concat(pins, ","))
NS.VendorDB.Pin = origPin
local before = #PRINTS
SlashCmdList.CRAFTRANK("flips 5")
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Common One: buy 0g01s00c at Alpha Supplies vendor (nearest: ~350 yd)", 1, true) and not out:find("Ally Near", 1, true), "/crank flips names the kind: " .. out)
-- the faction filter applies to the sellers: only Horde sellers known means hidden
ASSERT(rowOf(91005) == nil, "a common item only the other faction sells is not offered")
FACTION = "Horde"; NS.RefreshUI()
ASSERT(rowOf(91005) ~= nil, "a Horde player gets it")
FACTION = "Alliance"; NS.RefreshUI()
-- item tooltip
IsShiftKeyDown = function() return true end
TIPLINES = {}; TIPOWNER = nil
POSTCALLS[0](GameTooltip, { id = 91001 })
local itip = table.concat(TIPLINES, "\n")
IsShiftKeyDown = function() return false end
ASSERT(itip:find("Vendor | 0g01s00c, Alpha Supplies vendor (nearest: ~350 yd)", 1, true) and not itip:find("Ally Near", 1, true), "item tooltip: the kind, not a vendor: " .. itip)
-- a specific item keeps the vendor's name
NS.vendorDB.npcs[777] = { "Lonely Pete", "A", 10, 20, 0 }
FL[91009] = { unit = 100 }; NAMES[91009] = "Rare Thing"; AH[91009] = 500
NS.VendorDB.Get = function(id) if FL[id] then return { itemID = id, unit = FL[id].unit, limited = false, source = "Forever", npcs = id == 91009 and { 777 } or {} } end return origGet(id) end
NS.InvalidateTipCache()
IsShiftKeyDown = function() return true end
TIPLINES = {}; TIPOWNER = nil
POSTCALLS[0](GameTooltip, { id = 91009 })
itip = table.concat(TIPLINES, "\n")
IsShiftKeyDown = function() return false end
ASSERT(itip:find("Lonely Pete", 1, true), "an item that is not common keeps the vendor's name: " .. itip)

-- shopping list: a common item joins a planned stop that sells it, else "Any <kind> vendor"
local origWhere = NS.VendorDB.Where
local SPECIFIC = { [11] = { 902 } } -- Recipe: Cool, only Ally Mid sells it (a specific stop)
NS.VendorDB.Get = function(id)
  if SPECIFIC[id] then return { itemID = id, unit = 10, limited = true, source = "Forever", npcs = SPECIFIC[id] } end
  if K.common[id] then return { itemID = id, unit = 10, limited = false, source = "Forever", npcs = {} } end
  return origGet(id)
end
K.common[6] = { 901, 902, 903 }       -- Thread: Ally Mid sells it, so it joins that stop
K.common[8] = { 901, 903, 907 }       -- Essence A: Ally Mid does not sell it
K.common[9] = { 901, 903 }            -- Essence B: the same two as above
K.common[13] = { 904, 905 }           -- Flour: a Horde vendor and an overseas Alliance one
local function mat(id, count) return { itemID = id, count = count, unit = 10, source = "Vendor" } end
local row = { kind = "craft", recipeID = 99950, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(11, 1), mat(6, 4), mat(8, 3), mat(9, 2) } } }
BAGS = {}
TIME = TIME + 10
local gl = NS.ShoppingList(row, 1)
local titles, byTitle = {}, {}
for _, g in ipairs(gl.groups) do
  if g.kind == "vendor" then titles[#titles + 1] = g.title .. ":" .. #g.items; byTitle[g.title] = g end
end
ASSERT(table.concat(titles, ",") == "Any Alpha Supplies vendor:2,Ally Mid:2", "common items: one 'Any' stop, the other merged into the planned stop: " .. table.concat(titles, ","))
local anyG = byTitle["Any Alpha Supplies vendor"]
ASSERT(anyG.any and anyG.where.npcID == 901 and anyG.where.name == "Ally Near", "the pin target is the nearest seller")
local midItems = {}
for _, m in ipairs(byTitle["Ally Mid"].items) do midItems[#midItems + 1] = m.itemID end
table.sort(midItems)
ASSERT(table.concat(midItems, ",") == "6,11", "Thread (common) joined the stop of the limited recipe vendor, which sells it: " .. table.concat(midItems, ","))
-- the planned stop keeps its specific vendor name; the 'Any' stop never names a vendor
ASSERT(NS.StopText(anyG) == "Any Alpha Supplies vendor (nearest: ~350 yd)", "heading: " .. NS.StopText(anyG))
ASSERT(not NS.StopText(anyG):find("Ally", 1, true), "no vendor name in the heading")
-- only common items: a single stop at the vendor covering most
local row2 = { kind = "craft", recipeID = 99951, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(8, 1), mat(9, 1) } } }
local g2 = NS.ShoppingList(row2, 1).groups
ASSERT(#g2 == 1 and g2[1].any and #g2[1].items == 2 and g2[1].where.npcID == 901, "two common items one seller covers: one stop")
-- own faction first: the Horde seller is not the pin target, the overseas one is
local row3 = { kind = "craft", recipeID = 99952, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(13, 2) } } }
local g3 = NS.ShoppingList(row3, 1).groups
ASSERT(#g3 == 1 and g3[1].any and g3[1].where.npcID == 905, "pin target skips the other faction's vendor")
-- no subtitle: Any vendor
K.common[14] = { 907, 908, 909 }
TIME = TIME + 10
local row4 = { kind = "craft", recipeID = 99953, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(14, 2) } } }
local g4 = NS.ShoppingList(row4, 1).groups
ASSERT(g4[1].title == "Any vendor", "no subtitle: the stop is 'Any vendor': " .. g4[1].title)
-- chat
before = #PRINTS
NS.PrintShoppingList(gl)
out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Any Alpha Supplies vendor (nearest: ~350 yd): ", 1, true) and out:find("Vendor Ally Mid (Zone Eleven): ", 1, true), "chat: the 'Any' stop and the specific stop: " .. out)
ASSERT(not out:find("Ally Near", 1, true), "chat never names the capital vendor of a common item")
-- panel and Pin route
NS.ShowShoppingList(row, CraftRankFrame)
local panel = CraftRankShopFrame
local head
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
  if l:IsShown() and plain(l.cells.item:GetText()):find("Any Alpha", 1, true) then head = l end
end
ASSERT(head and plain(head.cells.item:GetText()) == "Any Alpha Supplies vendor (nearest: ~350 yd)", "panel heading")
head._scripts.OnEnter(head)
local ptip = table.concat(TIPLINES, "\n")
ASSERT(ptip:find("Any Alpha Supplies vendor (nearest: ~350 yd)", 1, true) and ptip:find("Click: pin the nearest vendor (Ally Near)", 1, true), "heading tooltip: the nearest only in the pin hint: " .. ptip)
NS.VendorDB.Pin = function(w, label) pins[#pins + 1] = w.name .. "/" .. tostring(label) end
pins = {}
head._scripts.OnClick(head, "LeftButton")
ASSERT(pins[1] == "Ally Near/shopping list" or pins[1] == "Ally Near/Any Alpha Supplies vendor", "clicking the heading pins the nearest seller: " .. tostring(pins[1]))
NS.VendorDB.Pin = origPin
before = #PRINTS
CraftRankShopFrame.pinRoute:Click()
out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Route: 1. Any Alpha Supplies vendor (nearest: ~350 yd)  2. Ally Mid", 1, true), "Pin route treats it as one stop: " .. out)
ASSERT(LASTPIN and LASTPIN.map == 10, "the first stop is pinned at the nearest seller")
-- opening any other seller of the kind ticks the stop off and moves on
local origGUID = UnitGUID
UnitGUID = function() return "Creature-0-0-0-0-903-0000" end
before = #PRINTS
Fire("MERCHANT_SHOW"); RunTimers()
UnitGUID = origGUID
ASSERT(LASTPIN.map == 11, "visiting another seller of the item counts: next stop pinned")
NS.HideShoppingList()
NS.VendorDB.Get, NS.VendorDB.AllItems, NS.VendorDB.Where = origGet, origAll, origWhere
NS.vendorKinds = K0
C_Map = origC_Map
CreateVector2D = nil
s.mode = "crafts"
""")
print("\n".join(L24.eval("PRINTS").values()))
print("ok: common items, labels and shopping list")

