# ---- R4.3 vendor route by distance
L.execute('''
print("=== round 4: vendor route")
local origC_Map = C_Map
local function copy(t) local o = {} for k, v in pairs(t) do o[k] = v end return o end
local MAPS = {
  [1] = { name = "Eastern Test", mapType = 2 }, [2] = { name = "Kalimdor Test", mapType = 2 },
  [10] = { name = "Zone Ten", mapType = 3, parentMapID = 1 }, [11] = { name = "Zone Eleven", mapType = 3, parentMapID = 1 },
  [20] = { name = "Zone Twenty", mapType = 3, parentMapID = 2 },
}
local ORIGIN = { [10] = { 0, 0, 0 }, [11] = { 0, 1000, 0 }, [20] = { 1, 0, 0 } } -- continent id, x, y in yards at 0,0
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
local npcs = NS.vendorDB.npcs
-- name, faction, map, x%, y%
npcs[900001] = { "Near", "A", 10, 35, 0 }
npcs[900002] = { "Mid", "A", 11, 20, 0 }
npcs[900003] = { "HordeClose", "H", 10, 10, 0 }
npcs[900004] = { "Overseas", "A", 20, 5, 5 }
npcs[900005] = { "Nowhere", "A" }
local function names(list) local o = {} for _, w in ipairs(list) do o[#o + 1] = w.name end return table.concat(o, ",") end
local function where() TIME = (TIME or 0) + 10; return NS.VendorDB.Where({ itemID = 99, source = "Forever", npcs = { 900005, 900004, 900003, 900002, 900001 } }) end
local list = where()
ASSERT(names(list) == "Near,Mid,Overseas,Nowhere", "own faction by distance, other continents, unknown spots, and the other faction's vendor left out: " .. names(list))
ASSERT(math.abs(list[1].dist - 350) < 1 and math.abs(list[2].dist - 1200) < 1, "distances in yards")
ASSERT(list[3].continentName == "Kalimdor Test" and list[3].dist == nil, "other continents are labelled with the continent name")
ASSERT(NS.VendorDB.Away(list[1]) == "~350 yd" and NS.VendorDB.Away(list[2]) == "~1.2k yd" and NS.VendorDB.Away(list[3]) == "Kalimdor Test"
  and NS.VendorDB.Away(list[4]) == nil, "Away wording")
-- moving changes the order (the position is looked up again after a few seconds)
PLAYERPOS = { x = 1, y = 0 } -- 1000 yards east: Mid (1200) is 200 away, Near is 650
list = where()
ASSERT(names(list):find("^Mid,Near,"), "the nearest vendor follows the player: " .. names(list))
-- unknown position: old order (same map first)
PLAYERMAP = nil
list = where()
ASSERT(list[1].dist == nil, "no player position: no distances")
PLAYERMAP, PLAYERPOS = 10, { x = 0, y = 0 }
-- instance maps without a world position
PLAYERMAP = 30 -- a map with no world position (for example an instance)
list = where()
ASSERT(#list == 4 and list[1].dist == nil, "a map without a world position does not break the list")
PLAYERMAP = 10
-- own visit sorts with the others
TIME = TIME + 10
local mine = NS.VendorDB.Where({ itemID = 99, source = "you", vendor = "Visited", zone = "Zone Eleven", map = 11, x = 0.9, y = 0, npcs = nil })
ASSERT(mine[1].name == "Visited" and mine[1].dist and mine[1].dist > 1800, "own visit is listed with its distance")

-- the shopping list orders vendor groups by distance
local origWhere = NS.VendorDB.Where
local origGet = NS.VendorDB.Get
local V = { [6] = { "Far", 5000, nil }, [13] = { "Close", 100, nil }, [9] = { "Overseas", nil, "Kalimdor Test" }, [8] = { "Lost" } }
NS.VendorDB.Get = function(id) if V[id] then return { unit = 10, vendor = V[id][1], zone = "Z" .. V[id][1], npcID = id } end return origGet(id) end
NS.VendorDB.Where = function(info)
  local v
  for _, e in pairs(V) do if e[1] == info.vendor then v = e end end
  return { { name = info.vendor, zone = info.zone, npcID = info.npcID, map = 1, x = 0.5, y = 0.5, dist = v[2], continentName = v[3] } }
end
local row = { kind = "craft", recipeID = 99997, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 6, count = 9, unit = 10, source = "Vendor" },
  { itemID = 13, count = 1, unit = 10, source = "Vendor" },
  { itemID = 9, count = 3, unit = 10, source = "Vendor" },
  { itemID = 8, count = 2, unit = 10, source = "Vendor" },
} } }
BAGS = {}
local gl = NS.ShoppingList(row, 1)
local order = {}
for _, g in ipairs(gl.groups) do order[#order + 1] = g.title end
ASSERT(table.concat(order, ",") == "Close,Far,Overseas,Lost", "vendor groups: nearest first, other continent, unknown last: " .. table.concat(order, ","))
NS.ShowShoppingList(row, CraftRankFrame)
local panel = CraftRankShopFrame
local function header(title)
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if l:IsShown() and l.cells.item:GetText():find(title, 1, true) then return (l.cells.item:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  end
end
ASSERT(header("Close") == "Close, ZClose, ~100 yd" and header("Far") == "Far, ZFar, ~5.0k yd", "panel shows zone and distance: " .. tostring(header("Close")))
ASSERT(header("Overseas") == "Overseas, ZOverseas, Kalimdor Test", "panel shows the continent for other continents")
local before = #PRINTS
NS.PrintShoppingList(gl)
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("Vendor Close (ZClose): ", 1, true) and out:find("Vendor Overseas (ZOverseas): ", 1, true) and out:find("+1 more stop", 1, true), "print: one line per vendor stop, three at most: " .. out)
NS.HideShoppingList()
NS.VendorDB.Where, NS.VendorDB.Get = origWhere, origGet
-- flip tooltip lists the distance
s_ = NS.db.settings
NS.db.settings.mode = "flips"
NS.RefreshUI()
local flipRow
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, CraftRankFrame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.kind == "flip" then flipRow = rf; break end
end
flipRow.data.where = { { name = "Near", faction = "Alliance", zone = "Zone Ten", x = 0.35, y = 0, dist = 350 } }
flipRow._scripts.OnEnter(flipRow)
ASSERT(table.concat(TIPLINES, "\\n"):find("~350 yd", 1, true), "flip tooltip shows the distance")
NS.db.settings.mode = "crafts"
NS.RefreshUI()
C_Map = origC_Map
CreateVector2D = nil
npcs[900001], npcs[900002], npcs[900003], npcs[900004], npcs[900005] = nil, nil, nil, nil, nil
''')
print("\n".join(L.eval("PRINTS").values()))

