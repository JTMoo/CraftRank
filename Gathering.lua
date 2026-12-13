local _, ns = ...

-- Gathering professions (0.22.1): Herbalism and Mining have no crafts to rank (smelting is a craft, the ore is gathered), so the Leveling
-- tab shows their herbs and ores instead: what you can pick at your skill, ranked by what it sells for, which one still gives skill-ups,
-- and where the nodes are. The data is Data/Gathering.lua (tools/make_gather_data.py): per herb or ore the skill its node needs and the
-- hotspots of its spawn points in classic world coordinates. Zones are worked out here with the client's own map functions (the data has
-- no zone names), so they are localized and always match the map.
--
-- Skill-ups from a node (the cMaNGOS rule for Herbalism and Mining, an approximation of the client): orange (100%) up to 25 skill above
-- what the node needs, yellow (75%) up to 50, green (25%) up to 100, gray (0) from there.

local G = {}
ns.Gathering = G

local YELLOW_AT, GREEN_AT, GRAY_AT = 25, 50, 100
local CHANCE = { orange = 1, yellow = 0.75, green = 0.25, gray = 0 }
G.YELLOW_AT, G.GREEN_AT, G.GRAY_AT = YELLOW_AT, GREEN_AT, GRAY_AT

local function db() return ns.gatherDB end

-- True when the skill line has node data (Herbalism, Mining).
function G.Has(line)
  local d = db()
  return d and d.nodes and d.nodes[line] ~= nil or false
end

-- The skill line's entries, lowest skill first: { itemID, skill (needed), points (spawn points), spots = { { cont, wx, wy, n }, ... } }.
local lists = {}
function G.List(line)
  local l = lists[line]
  if l then return l end
  l = {}
  for _, e in ipairs(db() and db().nodes and db().nodes[line] or {}) do
    local spots, flat = {}, e[4] or {}
    for i = 1, #flat - 3, 4 do spots[#spots + 1] = { cont = flat[i], wx = flat[i + 1], wy = flat[i + 2], n = flat[i + 3] } end
    l[#l + 1] = { itemID = e[1], skill = e[2], points = e[3], spots = spots }
  end
  lists[line] = l
  return l
end

-- Colour name and the chance that one node raises the skill, or nil when the node needs more skill than you have.
function G.Chance(skill, needs)
  local d = (tonumber(skill) or 0) - (tonumber(needs) or 0)
  if d < 0 then return nil end
  local color = d >= GRAY_AT and "gray" or d >= GREEN_AT and "green" or d >= YELLOW_AT and "yellow" or "orange"
  return CHANCE[color], color
end

-- The skill at which the node stops giving skill-ups.
function G.GrayAt(needs) return needs + GRAY_AT end

-- ---- Where: hotspots to zones (cached per entry; the maps do not change)

-- { { zone, map, x, y (0..1 on map), n, cont, wx, wy, i } } for every hotspot that could be put on a map, densest first.
local spotCache = setmetatable({}, { __mode = "k" })
local function resolved(e)
  local c = spotCache[e]
  if c then return c end
  c = {}
  for i, s in ipairs(e.spots) do
    local map, x, y = ns.VendorDB.WorldToMap(s.cont, s.wx, s.wy)
    if map then
      local info = C_Map and C_Map.GetMapInfo and C_Map.GetMapInfo(map)
      c[#c + 1] = { zone = info and info.name or nil, map = map, x = x, y = y, n = s.n, cont = s.cont, wx = s.wx, wy = s.wy, i = i }
    end
  end
  -- only keep the cache when something resolved (the map functions may not be ready at login)
  if #c > 0 then spotCache[e] = c end
  return c
end

-- The best zones for an entry: { { zone, map, x, y, n, share, spots } } at most `limit` (3), most spawn points first. Hotspots in the same
-- zone are added up; x/y is the densest hotspot of the zone. share = the zone's part of all hotspot points (0..1).
function G.Zones(e, limit)
  local byMap, order, total = {}, {}, 0
  for _, s in ipairs(resolved(e)) do
    total = total + s.n
    local z = byMap[s.map]
    if not z then
      z = { zone = s.zone, map = s.map, x = s.x, y = s.y, n = 0, spots = 0, best = s.n }
      byMap[s.map] = z
      order[#order + 1] = z
    end
    z.n, z.spots = z.n + s.n, z.spots + 1
    if s.n > z.best then z.x, z.y, z.best = s.x, s.y, s.n end
  end
  table.sort(order, function(a, b) if a.n ~= b.n then return a.n > b.n end return a.map < b.map end)
  local out = {}
  for i = 1, math.min(limit or 3, #order) do
    local z = order[i]
    z.share = total > 0 and z.n / total or 0
    out[i] = z
  end
  return out, total
end

-- "Elwynn Forest 31%, Westfall 22%" for tooltips.
function G.ZoneText(e)
  local zones = G.Zones(e, 3)
  local bits = {}
  for _, z in ipairs(zones) do bits[#bits + 1] = ("%s %d%%"):format(z.zone or "?", math.floor(z.share * 100 + 0.5)) end
  return table.concat(bits, ", ")
end

-- The hotspot nearest to the player (same continent), else the densest one: { name, zone, map, x, y, dist, continentName } or nil.
-- Nodes of one entry spread over both continents: the nearest one on your continent wins, then the densest elsewhere.
function G.Nearest(e)
  local list = {}
  for _, s in ipairs(resolved(e)) do
    list[#list + 1] = { name = ns.ItemName(e.itemID), zone = s.zone, map = s.map, x = s.x, y = s.y, i = #list + 1, n = s.n }
  end
  if #list == 0 then return end
  ns.VendorDB.SortNear(list)
  return list[1]
end

-- Pins the nearest hotspot. Returns true when a pin was set, false when there is no place (the caller then falls back to the AH).
function G.Pin(e)
  local w = G.Nearest(e)
  if not w then return false end
  return ns.VendorDB.Pin(w, e.line == 186 and "ore" or "herb") and true or false
end

-- Click on a herb or ore: pin the nearest hotspot when there is one, else put its name in the AH search box.
function G.Go(e)
  if G.Nearest(e) and G.Pin(e) then return end
  ns.AH.Fill(e.itemID)
end

-- ---- What the Leveling tab shows

-- Rows for the profession pick: every herb or ore you can pick at `skill`, with its price and listed count. Ranked by what it sells for
-- (no price last), then the higher skill first.
function G.Rows(line, skill)
  local rows = {}
  for _, e in ipairs(G.List(line)) do
    local chance, color = G.Chance(skill, e.skill)
    if chance then
      e.line = line
      local price = ns.Prices.AH(e.itemID)
      local info = ns.Market and ns.Market.Info(e.itemID)
      rows[#rows + 1] = { gather = true, e = e, itemID = e.itemID, needs = e.skill, chance = chance, color = color, gray = G.GrayAt(e.skill),
                          price = price, listed = info and info.listed or nil }
    end
  end
  table.sort(rows, function(a, b)
    if (a.price ~= nil) ~= (b.price ~= nil) then return a.price ~= nil end
    if a.price ~= b.price then return a.price > b.price end
    if a.needs ~= b.needs then return a.needs > b.needs end
    return a.itemID < b.itemID
  end)
  return rows
end

-- The route from `from` to `target`: at every skill point the node with the best chance of a skill-up (ties: the dearer one, then the
-- more common one), runs of one node merged. Steps = { { e, itemID, from, to, nodes, chance (first), color } }, plus totals.
function G.Plan(line, from, target)
  local steps, nodes, value, valued = {}, 0, 0, 0
  local list = G.List(line)
  local reached = from
  for s = from, target - 1 do
    local best, bestChance, bestPrice
    for _, e in ipairs(list) do
      local chance = G.Chance(s, e.skill)
      if chance and chance > 0 then
        local price = ns.Prices.AH(e.itemID) or 0
        if not best or chance > bestChance or (chance == bestChance and (price > bestPrice
          or (price == bestPrice and e.points > best.points))) then
          best, bestChance, bestPrice = e, chance, price
        end
      end
    end
    if not best then break end
    best.line = line
    local last = steps[#steps]
    if not (last and last.e == best) then
      last = { e = best, itemID = best.itemID, from = s, to = s, nodes = 0, chance = bestChance, color = select(2, G.Chance(s, best.skill)) }
      steps[#steps + 1] = last
    end
    last.to = s + 1
    last.nodes = last.nodes + 1 / bestChance
    nodes = nodes + 1 / bestChance
    local price = ns.Prices.AH(best.itemID)
    if price then value, valued = value + price / bestChance, valued + 1 / bestChance end
    reached = s + 1
  end
  return { steps = steps, nodes = nodes, value = value, valued = valued, from = from, target = target, to = reached, reached = reached >= target }
end

function G.StepText(st)
  return ("%d-%d  %s  (about %d nodes)"):format(st.from, st.to, ns.ItemName(st.itemID), math.ceil(st.nodes - 0.001))
end

-- Leveling.lua's L.Compute for a gathering pick: the same state shape as far as the tab needs it.
function G.Compute(pick, profs, unread)
  local st = { professions = profs, pick = pick, gather = true, unread = unread, rows = {} }
  st.skill = pick.rank
  st.target = ns.Leveling.Target(pick)
  st.rows = G.Rows(pick.line, st.skill)
  if st.target and st.target > st.skill then st.plan = G.Plan(pick.line, st.skill, st.target) end
  -- what comes next: the first node you cannot pick yet
  for _, e in ipairs(G.List(pick.line)) do
    if e.skill > st.skill then st.nextNode = e; break end
  end
  return st
end

-- /crank level print for a gathering pick (one line per step).
function G.PrintPlan(pick, plan)
  ns.Print(("%s %d to %d: about %d nodes%s"):format(pick.name, plan.from, plan.to, math.ceil(plan.nodes - 0.001),
    plan.valued > 0 and (", the herbs sell for about " .. ns.Money(math.floor(plan.value))) or ""))
  for i, st in ipairs(plan.steps) do
    if i > 6 then ns.Print(("  +%d more"):format(#plan.steps - 6)); break end
    ns.Print("  " .. G.StepText(st))
  end
end

-- The note the Crafts tab shows when the profession filter is a profession with nothing to craft (Herbalism).
local NO_CRAFTS = { 182 } -- Skinning has three Forever crafts (camp chair ...); Herbalism has none
function G.CraftsNote(name)
  if type(name) ~= "string" or name == "" then return end
  for _, line in ipairs(NO_CRAFTS) do
    if #ns.BundledLine(line) == 0 and ns.ProfessionName(line) == name then
      if G.Has(line) then
        return ("%s makes nothing to craft. The Leveling tab ranks its herbs and shows where they grow."):format(name)
      end
      return ("%s makes nothing to craft."):format(name)
    end
  end
end
