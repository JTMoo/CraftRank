local _, ns = ...

-- Vendor knowledge in three layers, most trusted first:
--   1. "you":     what you saw yourself at a vendor (exact, includes your reputation discount)
--   2. "Forever": TylesserData, if installed (player-collected WoW Forever data, updated weekly)
--   3. bundled:   Data/Vendors.lua (classic base prices, with Forever changes as of its build date)
-- Prices from other players and the bundle are base prices: your own may be lower with reputation.

ns.VendorDB = {}

local live          -- [itemID] = { unit, limited, npcs = { npcID, ... } } from TylesserData
local liveTried = false

local function bundled(itemID)
  local e = ns.vendorDB and ns.vendorDB.items[itemID]
  if not e or not e[2] or e[2] <= 0 then return end -- unit price needs a stack size
  local npcs = {}
  for i = 6, #e do npcs[#npcs + 1] = e[i] end
  return { unit = e[1] / e[2], limited = e[3] == 1, bound = e[5] == 1, npcs = npcs,
           source = e[4] == 1 and "Forever" or "classic" }
end

-- Reads TylesserData once. Prices that are only a reputation discount off the bundled base
-- price keep the base price; anything else means Forever changed the item.
local function loadLive()
  if liveTried then return live end
  liveTried = true
  if not (C_AddOns and C_AddOns.LoadAddOn) or InCombatLockdown() then liveTried = false; return end
  local ok = pcall(C_AddOns.LoadAddOn, "TylesserData")
  if not ok or not TylesserData or not TylesserData.Vendor then return end
  live = {}
  for _, npcID in ipairs(ns.vendorDB.vendors or {}) do
    local okV, v = pcall(TylesserData.Vendor, npcID)
    if okV and v and v.items then
      for itemID, e in pairs(v.items) do
        if e.price and e.price > 0 and not e.extended and not e.costs then
          local stack = (e.stack and e.stack > 0) and e.stack or 1
          local unit = e.price / stack
          local base = bundled(itemID)
          if base and base.unit > 0 and unit / base.unit >= 0.79 and unit / base.unit <= 1.0 then
            unit = base.unit
          end
          local cur = live[itemID]
          if not cur then
            live[itemID] = { unit = unit, limited = e.limit ~= nil, npcs = { npcID } }
          else
            if unit < cur.unit then
              cur.unit = unit
              table.insert(cur.npcs, 1, npcID) -- cheapest vendor first
            else
              cur.npcs[#cur.npcs + 1] = npcID
            end
            if not e.limit then cur.limited = false end
          end
        end
      end
    end
  end
  return live
end

function ns.VendorDB.HasLive()
  return loadLive() ~= nil
end

-- Best known vendor info for an item, or nil.
-- { unit, limited, bound, source = "you"|"Forever"|"classic", npcs = {...} or vendor/zone }
-- Vendor info from shared data only (TylesserData or the bundle), ignoring your own visits.
function ns.VendorDB.GetShared(itemID)
  local b = bundled(itemID)
  local l = loadLive() and live[itemID]
  if l then
    return { unit = l.unit, limited = l.limited, bound = b and b.bound, npcs = l.npcs, source = "Forever" }
  end
  return b
end

function ns.VendorDB.Get(itemID)
  local seen = ns.db.vendorItems[itemID]
  if type(seen) == "table" and type(seen.price) == "number" and seen.price > 0 then
    local shared = ns.VendorDB.GetShared(itemID)
    return { itemID = itemID, unit = seen.price, limited = seen.limited, stock = seen.stock, bound = shared and shared.bound,
             source = "you", vendor = seen.vendor, zone = seen.zone,
             npcID = seen.npcID, map = seen.map, x = seen.x, y = seen.y }
  end
  local b = bundled(itemID)
  local l = loadLive() and live[itemID]
  if l then
    return { unit = l.unit, limited = l.limited, bound = b and b.bound, npcs = l.npcs, source = "Forever" }
  end
  return b
end

-- Every itemID any layer knows a vendor for.
function ns.VendorDB.AllItems()
  local set = {}
  for itemID in pairs(ns.vendorDB and ns.vendorDB.items or {}) do set[itemID] = true end
  for itemID in pairs(loadLive() or {}) do set[itemID] = true end
  for itemID, e in pairs(ns.db.vendorItems) do
    if type(e) == "table" and type(e.price) == "number" and e.price > 0 then set[itemID] = true end
  end
  local list = {}
  for itemID in pairs(set) do list[#list + 1] = itemID end
  return list
end

-- World position (classic spawn) -> deepest map at that spot, with 0-1 coordinates.
local function worldToMap(continent, wx, wy)
  if not (C_Map.GetMapPosFromWorldPos and CreateVector2D) then return end
  local vec = CreateVector2D(wx, wy)
  local ok, mapID, pos = pcall(C_Map.GetMapPosFromWorldPos, continent, vec)
  if not ok or not mapID or not pos then return end
  for _ = 1, 4 do -- continent -> zone -> city
    local okI, child = pcall(C_Map.GetMapInfoAtPosition, mapID, pos.x, pos.y)
    if not okI or not child or child.mapID == mapID then break end
    local ok2, _, p2 = pcall(C_Map.GetMapPosFromWorldPos, continent, vec, child.mapID)
    if not ok2 or not p2 or p2.x < 0 or p2.x > 1 or p2.y < 0 or p2.y > 1 then break end
    mapID, pos = child.mapID, p2
  end
  return mapID, pos.x, pos.y
end

-- { npcID, name, faction, map, x, y, zone } with x/y from 0 to 1.
local npcCache = {}
local function npcInfo(npcID)
  if npcCache[npcID] then return npcCache[npcID] end
  local info = { npcID = npcID }
  if TylesserData and TylesserData.NPC then
    local ok, n = pcall(TylesserData.NPC, npcID)
    if ok and n then
      info.name, info.faction = n.name, n.faction
      local spot = n.spots and n.spots[1]
      if spot then info.map, info.x, info.y = spot.map, spot.x / 100, spot.y / 100 end
    end
  end
  local b = ns.vendorDB and ns.vendorDB.npcs and ns.vendorDB.npcs[npcID]
  if b then
    info.name = info.name or b[1]
    info.faction = info.faction or (b[2] == "A" and "Alliance" or b[2] == "H" and "Horde" or nil)
    if not info.map and b[3] then info.map, info.x, info.y = b[3], b[4] / 100, b[5] / 100 end
    if not info.map and b[6] then info.map, info.x, info.y = worldToMap(b[6], b[7], b[8]) end
  end
  info.name = info.name or ("NPC " .. npcID)
  local m = info.map and C_Map.GetMapInfo(info.map)
  info.zone = m and m.name
  npcCache[npcID] = info
  return info
end

local function continentOf(mapID)
  for _ = 1, 6 do
    local m = mapID and C_Map.GetMapInfo(mapID)
    if not m then return end
    if m.mapType == 2 then return m.mapID end
    mapID = m.parentMapID
  end
end

-- World position (continent id, x and y in yards) of a map position. Vendors never move: cached.
local worldCache = {}
local function worldPos(map, x, y)
  if not (map and x and y and C_Map.GetWorldPosFromMapPos and CreateVector2D) then return end
  local key = map .. ":" .. x .. ":" .. y
  local e = worldCache[key]
  if e == nil then
    e = false
    local ok, cont, w = pcall(C_Map.GetWorldPosFromMapPos, map, CreateVector2D(x, y))
    if ok and cont and w then e = { cont, w.x, w.y } end
    worldCache[key] = e
  end
  if e then return e[1], e[2], e[3] end
end

-- Where the player stands in world coordinates (looked up at most every 5 seconds), or nil.
local playerCache = { at = -100 }
local function playerWorld()
  local t = ns.Clock()
  if t - playerCache.at >= 5 or t < playerCache.at then
    playerCache.at, playerCache.pos = t, nil
    pcall(function()
      local map = C_Map.GetBestMapForUnit("player")
      local pos = map and C_Map.GetPlayerMapPosition(map, "player")
      if not pos then return end
      local cont, x, y = worldPos(map, pos.x, pos.y)
      if cont then playerCache.pos = { cont, x, y } end
    end)
  end
  local p = playerCache.pos
  if p then return p[1], p[2], p[3] end
end

-- Adds .dist (yards, same continent) or .continentName (other continent) to each vendor entry and
-- orders them: your faction first, then same continent by distance, other continents, unknown spots.
-- Without a known player position the order stays as given.
local function sortByDistance(list, mine)
  local pc, px, py = playerWorld()
  if not pc then return end
  for _, e in ipairs(list) do
    local c, x, y = worldPos(e.map, e.x, e.y)
    if c == pc then
      e.dist = math.sqrt((x - px) ^ 2 + (y - py) ^ 2)
    elseif c then
      local cm = continentOf(e.map)
      local info = cm and C_Map.GetMapInfo(cm)
      e.continentName = info and info.name or "another continent"
    end
  end
  local function key(e)
    local fac = (e.faction ~= nil and e.faction ~= mine) and 1 or 0
    if e.dist then return fac, 0, e.dist end
    if e.continentName then return fac, 1, 0 end
    return fac, 2, 0
  end
  table.sort(list, function(a, b)
    local fa, ra, da = key(a)
    local fb, rb, db = key(b)
    if fa ~= fb then return fa < fb end
    if ra ~= rb then return ra < rb end
    if da ~= db then return da < db end
    return a.i < b.i
  end)
end

-- "~350 yd" on the player's continent, the continent name elsewhere, or nil when unknown.
function ns.VendorDB.Away(w)
  if not w then return end
  if w.dist then
    if w.dist >= 1000 then return ("~%.1fk yd"):format(w.dist / 1000) end
    return ("~%d yd"):format(math.floor(w.dist / 10 + 0.5) * 10)
  end
  return w.continentName
end

-- "Zone, ~350 yd" (zone and distance or continent, joined by sep), or nil when neither is known.
function ns.VendorDB.Place(w, sep)
  if not w then return end
  local away = ns.VendorDB.Away(w)
  if w.zone and away then return w.zone .. sep .. away end
  return w.zone or away
end

-- Vendors for an item, best first: your faction first, then the same continent by distance (when your
-- position is known; otherwise your own visit, same zone, same continent), then other continents.
-- { { npcID, name, faction, map, x, y, zone, dist or continentName }, ... }
function ns.VendorDB.Where(info)
  local mine = UnitFactionGroup("player")
  local here = C_Map.GetBestMapForUnit("player")
  local hereCont = continentOf(here)
  local list, seenNpc = {}, {}
  if info.source == "you" then
    local vc = info.map and continentOf(info.map)
    local same
    if vc and hereCont then same = vc == hereCont end
    list[1] = { npcID = info.npcID, name = info.vendor, zone = info.zone, map = info.map, x = info.x, y = info.y,
                rank = -1, i = 0, sameContinent = same }
    if info.npcID then seenNpc[info.npcID] = true end
  end
  local npcs = info.npcs
  if info.source == "you" then
    local other = ns.VendorDB.GetShared(info.itemID)
    npcs = other and other.npcs
  end
  for _, npcID in ipairs(npcs or {}) do
    if not seenNpc[npcID] then
      local n = npcInfo(npcID)
      local rank = (n.faction == nil or n.faction == mine) and 0 or 10
      if n.map ~= here then rank = rank + 1 end
      local vc = n.map and continentOf(n.map)
      if not n.map or vc ~= hereCont then rank = rank + 2 end
      -- true / false when both continents are known, nil otherwise (the continent filter keeps those)
      local same
      if vc and hereCont then same = vc == hereCont end
      local e = setmetatable({ rank = rank, i = #list + 1, sameContinent = same }, { __index = n })
      list[#list + 1] = e
    end
  end
  table.sort(list, function(a, b) if a.rank ~= b.rank then return a.rank < b.rank end return a.i < b.i end)
  sortByDistance(list, mine)
  return list
end

-- Converts coordinates to an ancestor map, for maps that don't allow a user pin.
local function toParent(mapID, x, y)
  local m = C_Map.GetMapInfo(mapID)
  if not m or not m.parentMapID or m.parentMapID == 0 then return end
  local ok, minX, maxX, minY, maxY = pcall(C_Map.GetMapRectOnMap, mapID, m.parentMapID)
  if not ok or not minX then return end
  return m.parentMapID, minX + x * (maxX - minX), minY + y * (maxY - minY)
end

-- Puts a map pin (with the on-screen tracking marker) on a vendor. Uses TomTom too if installed.
-- Returns true when a pin was set.
function ns.VendorDB.Pin(w, label)
  if not w or not w.map then
    ns.Print(("No location known for %s."):format(w and w.name or "this vendor"))
    return false
  end
  local name = w.name or "vendor"
  local title = ("%s (%s)"):format(name, label or "CraftRank")
  if TomTom and TomTom.AddWaypoint then
    pcall(TomTom.AddWaypoint, TomTom, w.map, w.x, w.y, { title = title, from = "CraftRank" })
  end
  local pinned = false
  local ok, err = pcall(function()
    local map, x, y = w.map, w.x, w.y
    if not (x and y) then return end
    for _ = 1, 4 do
      if C_Map.CanSetUserWaypointOnMap(map) then break end
      map, x, y = toParent(map, x, y)
      if not map then return end
    end
    if not C_Map.CanSetUserWaypointOnMap(map) then return end
    C_Map.SetUserWaypoint(UiMapPoint.CreateFromCoordinates(map, x, y))
    if C_SuperTrack and C_SuperTrack.SetSuperTrackedUserWaypoint then
      C_SuperTrack.SetSuperTrackedUserWaypoint(true)
    end
    pinned = true
  end)
  if not ok then ns.ReportError("map pin", err) end
  if not pinned and not (TomTom and TomTom.AddWaypoint) then
    ns.Print(("Could not set a map pin for %s here."):format(name))
    return false
  end
  ns.Print(("Map pin set: %s, %s (%.1f, %.1f)"):format(name, w.zone or "?", (w.x or 0) * 100, (w.y or 0) * 100))
  return true
end
