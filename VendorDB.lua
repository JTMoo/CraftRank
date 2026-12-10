local _, ns = ...

-- Vendor knowledge in three layers, most trusted first:
--   1. "you":     what you saw yourself at a vendor (exact, includes your reputation discount)
--   2. "Forever": TylesserData, if installed (player-collected WoW Forever data, updated weekly)
--   3. bundled:   Data/Vendors.lua (classic base prices, with Forever changes as of its build date)
-- Prices from other players and the bundle are base prices: your own may be lower with reputation.

ns.VendorDB = {}

-- Faction. Data/*.lua mark an NPC "A" (Alliance), "H" (Horde) or nil (neutral, or not known: treated as neutral), see
-- tools/factions.py. An NPC of the other faction is never used: no pin, no stop, no suggestion (vendors, trainers,
-- quest givers). `UnitFactionGroup("player")` is "Alliance" or "Horde" (the Forever API documents "Neutral" too, for
-- characters that have not chosen yet: then nothing is filtered).
function ns.PlayerFaction()
  local ok, f = pcall(UnitFactionGroup, "player")
  if ok and (f == "Alliance" or f == "Horde") then return f end
end

-- "Alliance" | "Horde" | nil (neutral or unknown) -> may this character use an NPC of that faction?
function ns.FactionAllows(faction)
  if faction == nil then return true end
  local mine = ns.PlayerFaction()
  return mine == nil or faction == mine
end

-- "Alliance only" / "Horde only" for the faction a source belongs to.
function ns.FactionOnlyText(faction)
  return faction and (faction .. " only") or nil
end

local live          -- [itemID] = { unit, limited, npcs = { npcID, ... } } from TylesserData
local liveTried = false
local npcInfo       -- defined below, the vendor lookups use it to drop the other faction's NPCs

local function bundled(itemID)
  local e = ns.vendorDB and ns.vendorDB.items[itemID]
  if not e or not e[2] or e[2] <= 0 then return end -- unit price needs a stack size
  local npcs = {}
  for i = 6, #e do npcs[#npcs + 1] = e[i] end
  return { itemID = itemID, unit = e[1] / e[2], limited = e[3] == 1, bound = e[5] == 1, npcs = npcs,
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

-- Event vendors (Events.lua, Data/Events.lua): an NPC that only exists during a game event, or sells this item only
-- during one, is there only while the event is on (or when you saw it this session). Same rule as the faction: dropped at
-- the source, nothing falls back to it.
local function npcOn(npcID, itemID)
  if not (ns.Events and npcID) then return true end
  return (ns.Events.NpcOn(npcID, itemID))
end

-- Old visits saved without an NPC id: the name of an event NPC finds it (names of the few event NPCs, built once).
local eventNames
local function eventNpcByName(name)
  if not (ns.Events and ns.eventDB and name) then return end
  if not eventNames then
    eventNames = {}
    for id in pairs(ns.eventDB.npc) do eventNames[npcInfo(id).name] = id end
  end
  return eventNames[name]
end

-- Is the vendor of one of your own visits (ns.db.vendorItems entry) there now?
function ns.VendorDB.VisitOn(seen, itemID)
  if type(seen) ~= "table" then return true end
  return npcOn(seen.npcID or eventNpcByName(seen.vendor), itemID)
end

-- Best known vendor info for an item, or nil.
-- { unit, limited, bound, source = "you"|"Forever"|"classic", npcs = {...} or vendor/zone }
-- Vendor info from shared data only (TylesserData or the bundle), ignoring your own visits.
-- The vendors of your faction (and neutral ones) that are there now in `npcs`; `other` is the faction of the vendors that
-- were dropped when nothing is left ("Alliance" / "Horde"), so a caller can say why.
local function usable(info)
  if not info or not info.npcs then return info end
  local keep, dropped = {}, nil
  for _, id in ipairs(info.npcs) do
    local f = npcInfo(id).faction
    if not ns.FactionAllows(f) then dropped = dropped or f
    elseif npcOn(id, info.itemID) then keep[#keep + 1] = id end
  end
  if #keep == #info.npcs then return info end
  if #keep == 0 then return nil, dropped end
  info.npcs = keep
  return info
end

local function sharedRaw(itemID)
  local b = bundled(itemID)
  local l = loadLive() and live[itemID]
  if l then
    return { itemID = itemID, unit = l.unit, limited = l.limited, bound = b and b.bound, npcs = l.npcs, source = "Forever" }
  end
  return b
end

function ns.VendorDB.GetShared(itemID)
  return (usable(sharedRaw(itemID)))
end

-- "Alliance" / "Horde" when the item is sold only by vendors of that faction and none of yours, else nil.
function ns.VendorDB.OtherFactionOnly(itemID)
  local seen = ns.db and ns.db.vendorItems[itemID]
  if type(seen) == "table" and type(seen.price) == "number" and seen.price > 0 and ns.VendorDB.VisitOn(seen, itemID) then return nil end
  local info, other = usable(sharedRaw(itemID))
  if info then return nil end
  return other
end

-- The event that keeps an item off the shelves right now ("Lunar Festival"): every vendor the data knows for it is an
-- event vendor that is not there. nil for everything else (also when another faction's vendors are the reason).
function ns.VendorDB.EventOnly(itemID)
  local raw = sharedRaw(itemID)
  if not (raw and raw.npcs and ns.Events) then return end
  local mine = {}
  for _, id in ipairs(raw.npcs) do
    if ns.FactionAllows(npcInfo(id).faction) then mine[#mine + 1] = id end
  end
  if #mine == 0 or npcOn(mine[1], itemID) then return end
  local seen = ns.db and ns.db.vendorItems[itemID]
  if type(seen) == "table" and type(seen.price) == "number" and seen.price > 0 and ns.VendorDB.VisitOn(seen, itemID) then return end
  return ns.Events.OffReason(mine, itemID)
end

function ns.VendorDB.Get(itemID)
  local seen = ns.db.vendorItems[itemID]
  if type(seen) == "table" and type(seen.price) == "number" and seen.price > 0 and ns.VendorDB.VisitOn(seen, itemID) then
    local shared = ns.VendorDB.GetShared(itemID)
    return { itemID = itemID, unit = seen.price, limited = seen.limited, stock = seen.stock, bound = shared and shared.bound,
             source = "you", vendor = seen.vendor, zone = seen.zone,
             npcID = seen.npcID, map = seen.map, x = seen.x, y = seen.y }
  end
  return (usable(sharedRaw(itemID)))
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

-- { npcID, name, faction ("Alliance" / "Horde" / nil), map, x, y, zone } with x/y from 0 to 1.
local npcCache = {}
function npcInfo(npcID)
  if npcCache[npcID] then return npcCache[npcID] end
  local info = { npcID = npcID }
  if npcID > 0 and TylesserData and TylesserData.NPC then
    local ok, n = pcall(TylesserData.NPC, npcID)
    if ok and n then
      info.name, info.faction = n.name, n.faction
      local spot = n.spots and n.spots[1]
      if spot then info.map, info.x, info.y = spot.map, spot.x / 100, spot.y / 100 end
    end
  end
  -- Data/Vendors.lua first; sellers of common items that it lacks come from Data/VendorKinds.lua, trainers and quest
  -- givers from Data/Training.lua, mobs and chests from Data/Drops.lua (same fields)
  local b = ns.vendorDB and ns.vendorDB.npcs and ns.vendorDB.npcs[npcID]
  if not b and ns.vendorKinds and ns.vendorKinds.npcs then b = ns.vendorKinds.npcs[npcID] end
  if not b and ns.trainDB and ns.trainDB.npcs then b = ns.trainDB.npcs[npcID] end -- trainers, book sellers and quest givers (Data/Training.lua)
  local fromDrops
  if not b and ns.dropDB and ns.dropDB.mobs then b = ns.dropDB.mobs[npcID]; fromDrops = b end -- mobs and chests that drop recipes (Data/Drops.lua; chests have negative ids)
  if b then
    info.name = info.name or b[1]
    info.faction = info.faction or (b[2] == "A" and "Alliance" or b[2] == "H" and "Horde" or nil)
    if not info.map and b[3] then info.map, info.x, info.y = b[3], b[4] / 100, b[5] / 100 end
    if not info.map and b[6] then info.map, info.x, info.y = worldToMap(b[6], b[7], b[8]) end
  end
  info.name = info.name or ("NPC " .. npcID)
  local m = info.map and C_Map.GetMapInfo(info.map)
  info.zone = m and m.name
  if fromDrops and fromDrops[11] and info.map then info.zone = fromDrops[11] .. " entrance" end -- a dungeon mob is pinned at the entrance
  npcCache[npcID] = info
  return info
end

-- { npcID, name, faction, map, x, y, zone } of any NPC the data knows (trainers and quest givers too), cached.
function ns.VendorDB.Npc(npcID) return npcInfo(npcID) end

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

-- For spots that are no NPC (gathering nodes, Gathering.lua): the deepest map at a classic world position and the same
-- nearest-first ordering the vendors use. Entries need map, x, y and i (their position in the list).
function ns.VendorDB.WorldToMap(continent, wx, wy) return worldToMap(continent, wx, wy) end
function ns.VendorDB.SortNear(list) sortByDistance(list, ns.PlayerFaction()) end

-- Vendors for an item, best first: the same continent by distance (when your position is known; otherwise your own
-- visit, same zone, same continent), then other continents. NPCs of the other faction are left out.
-- { { npcID, name, faction, map, x, y, zone, dist or continentName }, ... }
function ns.VendorDB.Where(info)
  local mine = ns.PlayerFaction()
  local here = C_Map.GetBestMapForUnit("player")
  local hereCont = continentOf(here)
  local list, seenNpc = {}, {}
  if info.source == "you" then
    local vc = info.map and continentOf(info.map)
    local same
    if vc and hereCont then same = vc == hereCont end
    local tag = ns.Events and (ns.Events.Tag(info.npcID) or ns.Events.Tag(eventNpcByName(info.vendor)))
    list[1] = { npcID = info.npcID, name = tag and ((info.vendor or "?") .. " (" .. tag .. ")") or info.vendor, zone = info.zone,
                map = info.map, x = info.x, y = info.y, rank = -1, i = 0, sameContinent = same }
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
      if ns.FactionAllows(n.faction) and npcOn(npcID, info.itemID) then
        local rank = 0
        if n.map ~= here then rank = rank + 1 end
        local vc = n.map and continentOf(n.map)
        if not n.map or vc ~= hereCont then rank = rank + 2 end
        -- true / false when both continents are known, nil otherwise (the continent filter keeps those)
        local same
        if vc and hereCont then same = vc == hereCont end
        local e = setmetatable({ rank = rank, i = #list + 1, sameContinent = same }, { __index = n })
        local tag = ns.Events and ns.Events.Tag(npcID)
        if tag then e.name = n.name .. " (" .. tag .. ")" end -- an event vendor is named with its event
        list[#list + 1] = e
      end
    end
  end
  table.sort(list, function(a, b) if a.rank ~= b.rank then return a.rank < b.rank end return a.i < b.i end)
  sortByDistance(list, mine)
  return list
end

-- Common items: unlimited stock at many vendors (Data/VendorKinds.lua, made by tools/make_vendor_kinds.py).
-- Naming one capital-city vendor for Coarse Thread would be wrong: any Tailoring Supplies vendor sells it.
-- So such an item is named by the kind of vendor, the most frequent subtitle among its sellers
-- (ties: the kind with more sellers on your continent, then alphabetical). Without any subtitle it is
-- "any of 23 vendors". Items seen at a vendor with limited stock are never common.
local KIND_ENDS = { vendor = true, merchant = true, supplier = true, trainer = true, innkeeper = true, master = true, seller = true }

local function kindLabel(kind)
  local last = kind:lower():match("(%a+)%W*$")
  if last and KIND_ENDS[last] then return kind end -- the subtitle already names a seller
  return kind .. " vendor"
end

local commonCache, commonWhereCache = {}, {}
local contOf = {} -- map -> continent, or false (vendors never move)
local function continentOfMap(map)
  local c = contOf[map]
  if c == nil then c = continentOf(map) or false; contOf[map] = c end
  return c or nil
end

-- The continent the player is on, looked up at most every 5 seconds (nil when unknown).
local hereCache = { at = -100 }
local function hereContinent()
  local t = ns.Clock()
  if t - hereCache.at >= 5 or t < hereCache.at then
    hereCache.at = t
    local ok, map = pcall(C_Map.GetBestMapForUnit, "player")
    hereCache.cont = ok and map and continentOf(map) or nil
  end
  return hereCache.cont
end

-- { itemID, kind (nil without a subtitle), label, total, sellers = { npcID, ... } } or nil when the item is not common.
function ns.VendorDB.Common(itemID, info)
  local K = ns.vendorKinds
  local sellers = K and K.common and K.common[itemID]
  if not sellers or #sellers == 0 then return end
  if info and info.limited then return end
  local hc = hereContinent()
  local fac = ns.PlayerFaction() or false
  local evs = ns.Events and ns.Events.Stamp() or 0
  local e = commonCache[itemID]
  if e and e.hc == hc and e.fac == fac and e.evs == evs then return e.c end
  local mine = {}
  for _, n in ipairs(sellers) do
    -- the other faction's vendors are not yours, an event vendor is there only during its event
    if ns.FactionAllows(npcInfo(n).faction) and npcOn(n, itemID) then mine[#mine + 1] = n end
  end
  sellers = mine
  if #sellers == 0 then commonCache[itemID] = { hc = hc, fac = fac, evs = evs }; return end
  local counts, top = {}, 0
  for _, n in ipairs(sellers) do
    local k = K.npcKind[n]
    if k then
      counts[k] = (counts[k] or 0) + 1
      if counts[k] > top then top = counts[k] end
    end
  end
  local best
  if top > 0 then
    local tied = {}
    for k, c in pairs(counts) do if c == top then tied[#tied + 1] = k end end
    table.sort(tied)
    best = tied[1]
    if #tied > 1 and hc then
      local here, bestHere = {}, -1
      for _, n in ipairs(sellers) do
        local k = K.npcKind[n]
        if k and counts[k] == top then
          local map = npcInfo(n).map
          if map and continentOfMap(map) == hc then here[k] = (here[k] or 0) + 1 end
        end
      end
      for _, k in ipairs(tied) do -- tied is sorted, so the alphabetical first wins a second tie
        if (here[k] or 0) > bestHere then best, bestHere = k, here[k] or 0 end
      end
    end
  end
  local kind = best and K.kinds[best] or nil
  local c = { itemID = itemID, kind = kind, total = #sellers, sellers = sellers,
              label = kind and kindLabel(kind) or ("any of %d vendors"):format(#sellers) }
  commonCache[itemID] = { hc = hc, fac = fac, evs = evs, c = c }
  return c
end

-- The sellers of a common item as vendor entries, best first (same order and fields as ns.VendorDB.Where).
-- Kept for the 5 seconds the player position is kept.
function ns.VendorDB.CommonWhere(c)
  playerWorld()
  local e = commonWhereCache[c.itemID]
  local fac = ns.PlayerFaction() or false
  local evs = ns.Events and ns.Events.Stamp() or 0
  if e and e.at == playerCache.at and e.fac == fac and e.evs == evs then return e.list end
  local list = ns.VendorDB.Where({ itemID = c.itemID, source = "Forever", npcs = c.sellers })
  commonWhereCache[c.itemID] = { at = playerCache.at, fac = fac, evs = evs, list = list }
  return list
end

-- "Trade Supplies vendor (nearest: ~200 yd)", or just the label when the distance is not known.
-- `nearest` is the first entry of CommonWhere (or of a filtered list).
function ns.VendorDB.CommonText(c, nearest)
  local away = nearest and ns.VendorDB.Away(nearest)
  if away then return ("%s (nearest: %s)"):format(c.label, away) end
  return c.label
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
  if w and not ns.FactionAllows(w.faction) then
    ns.Print(("%s is %s: no pin for the other faction."):format(w.name or "This NPC", ns.FactionOnlyText(w.faction)))
    return false
  end
  if w and w.npcID and not npcOn(w.npcID) then
    ns.Print(("%s is only there during %s."):format(w.name or "This NPC", ns.Events.Tag(w.npcID) or "an event"))
    return false
  end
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
