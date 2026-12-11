"""Rough performance check on a large generated data set (lupa timings are only a guide:
the real client is slower per API call and faster per Lua operation).

Run: python3 tests/bench_mock.py          (prints timings in milliseconds)
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mockenv

L = mockenv.load()
L.execute(r'''
CRAFTRANK_RAISE = true
Fire("ADDON_LOADED", "CraftRank")
math.randomseed(42)
local N_PRICED, N_RECIPES, N_CHARS, PER_CHAR = 3000, 800, 6, 400
-- priced items
for i = 1, N_PRICED do
  local id = 10000 + i
  NAMES[id] = "Item " .. i
  AH[id] = math.random(50, 50000)
  if math.random() < 0.7 then SEEN[id] = math.random(1, 300) end
end
-- vendor items: every bundled one gets a name and an AH price
local vendorIDs = NS.VendorDB.AllItems()
for _, id in ipairs(vendorIDs) do
  NAMES[id] = NAMES[id] or ("Vendor item " .. id)
  local v = NS.VendorDB.Get(id)
  AH[id] = math.floor((v and v.unit or 100) * (0.5 + math.random() * 1.5)) + 1
end
-- recipe universe: outputs are priced items, reagents are priced items or other recipes' outputs
local universe = {}
for r = 1, N_RECIPES do
  local reagents = {}
  for k = 1, math.random(2, 4) do
    local item
    if math.random() < 0.25 and r > 10 then item = universe[math.random(1, r - 1)].output
    else item = 10000 + math.random(1, N_PRICED) end
    reagents[#reagents + 1] = { items = { item }, count = math.random(1, 5) }
  end
  universe[r] = { name = "Recipe " .. r, profession = (r % 2 == 0) and "Alchemy" or "Tailoring",
                  output = 10000 + math.random(1, N_PRICED), qtyMin = 1, qtyMax = math.random(1, 2),
                  learned = true, reagents = reagents }
end
local function copy(r) local c = {}; for k, v in pairs(r) do c[k] = v end return c end
local me = NS.CharKey()
for c = 1, N_CHARS do
  local key = c == 1 and me or ("Alt" .. c .. "-Realm")
  NS.db.chars[key] = NS.db.chars[key] or { recipes = {} }
  local recipes = NS.db.chars[key].recipes
  local n = 0
  for r = 1, N_RECIPES do
    if math.random() < PER_CHAR / N_RECIPES then recipes[r] = copy(universe[r]); n = n + 1 end
  end
end
''')

L.execute(r'''
local function ms(fn, reps)
  reps = reps or 1
  local t = os.clock()
  for _ = 1, reps do fn() end
  return (os.clock() - t) * 1000 / reps
end
local function line(name, v) print(string.format("%-46s %8.1f ms", name, v)) end
local s = NS.db.settings
s.mode = "crafts"
local recipes = 0
for _, c in pairs(NS.db.chars) do for _ in pairs(c.recipes) do recipes = recipes + 1 end end
print(string.format("data: %d characters, %d stored recipes, %d unique pooled, %d vendor items",
  6, recipes, (function() local n = 0 for _ in pairs(NS.PooledRecipes()) do n = n + 1 end return n end)(), #NS.VendorDB.AllItems()))
local rows = NS.Rank()
print("rank rows: " .. #rows)
line("Rank (crafts, alts, sub-crafts)", ms(function() NS.Rank() end, 3))
line("RankFlips (default: your faction, whole world)", ms(function() NS.RankFlips() end, 3))
do
  local f = NS.db.settings
  f.flipContinent, f.flipMinProfit, f.flipMinListed = false, 0, 0
  line("RankFlips, no filters", ms(function() NS.RankFlips() end, 3))
  f.flipContinent, f.flipMinProfit, f.flipMinListed = true, 100, 50
  line("RankFlips, all filters", ms(function() NS.RankFlips() end, 3))
  f.flipContinent, f.flipMinProfit, f.flipMinListed = false, 0, 0
end
s.matsInBags = true
line("Rank with Mats in bags on", ms(function() NS.Rank() end, 3))
s.matsInBags = false
-- main window
if not CraftRankFrame then NS.ToggleUI() end
CraftRankFrame:Show()
line("RefreshUI (crafts)", ms(function() NS.RefreshUI() end, 3))
-- every bundled recipe of every profession ranked next to the scanned ones (the 0.13.0 default).
-- Best of several runs after a full GC, so the numbers show the work and not the collector.
local function best(fn, reps)
  local b = math.huge
  for _ = 1, reps or 8 do
    collectgarbage("collect")
    local t = os.clock(); fn(); local d = (os.clock() - t) * 1000
    if d < b then b = d end
  end
  return b
end
s.includeUnlearned, s.unlearnedAll = false, false
line("Rank, scanned recipes only", best(function() NS.Rank() end))
s.includeUnlearned, s.unlearnedAll = true, true
do
  local n = 0
  for _ in pairs(NS.PooledRecipes()) do n = n + 1 end
  print(string.format("all professions: %d pooled, %d ranked rows", n, #NS.Rank()))
end
line("Rank, all professions, fresh prices", best(function() NS.Rank() end))
line("Rank, all professions, bundled rows cached", best(function() NS.Rank(true) end))
line("RefreshUI(true), all professions", best(function() NS.RefreshUI(true) end))
line("RefreshUI, profession filter set", best(function() s.profFilter = "Tailoring"; NS.RefreshUI(true); s.profFilter = "" end))
s.includeUnlearned, s.unlearnedAll = true, true
-- Leveling: every Tailoring craft evaluated once (candidates), then the ranking and the plan; the tab itself
do
  local cd = NS.db.chars[NS.CharKey()]
  cd.professions = { { line = 197, name = "Tailoring", rank = 118, max = 150 } }
  PROFS = { { name = "Tailoring", line = 197, rank = 118, max = 150 } }
  GetProfessions = function() return 1 end
  GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
  NS.RefreshProfessions(); RunTimers()
  -- price every output and reagent of the bundled Tailoring crafts
  for _, id in ipairs(NS.BundledLine(197)) do
    local a = NS.recipeDB.all[id]
    if a[2] ~= 0 then
      AH[a[2]] = AH[a[2]] or math.random(100, 20000); NAMES[a[2]] = NAMES[a[2]] or a[6]
      for i = 1, #a[7] - 1, 2 do local m = a[7][i]; AH[m] = AH[m] or math.random(10, 3000); NAMES[m] = NAMES[m] or ("Mat " .. m) end
    end
  end
  NS.Prices.ClearCache()
  local st = NS.Leveling.Compute()
  print(string.format("leveling: %d candidates, %d rows, plan %d steps, nodata %d noprice %d", #st.cands, #st.rows, st.plan and #st.plan.steps or 0, st.stats.nodata, st.stats.noprice))
  line("Leveling: candidates + rows + plan, fresh", best(function() NS.Leveling.Forget(); NS.Leveling.Compute() end))
  line("Leveling: rows + plan, candidates kept", best(function() NS.Leveling.Compute(true) end))
  s.mode = "level"
  line("RefreshUI, Leveling tab", best(function() NS.RefreshUI(true) end))
  -- the route map over the whole profession (skill 1 to 300, all four caps): the programme, a hover on a bar, a click
  PROFS[1].rank, PROFS[1].max = 1, 75
  NS.RefreshProfessions(); RunTimers()
  s.levelTarget = 300
  local long = NS.Leveling.Compute(true)
  print(string.format("leveling 1-300: %d windows, %d steps (%d crafts), %d stages, %d lanes", #long.windows, #long.plan.steps, long.plan.crafts, #long.stages, #long.lanes))
  line("Leveling 1-300: grid + route + stages, fresh", best(function() NS.Leveling.Forget(); NS.Leveling.Compute() end))
  line("Leveling 1-300: everything cached", best(function() NS.Leveling.Compute(true) end))
  local leg = long.windows[1]
  local picks = 0
  line("Leveling 1-300: a route with a new leg (hover or click)", best(function()
    picks = picks + 1
    local cs = NS.Leveling.Compute(true)
    cs.planFor(NS.Leveling.LegsWith({}, leg.recipeID, leg.lo, leg.lo + 1 + picks))
  end))
  line("RefreshUI, route map 1-300", best(function() NS.RefreshUI(true) end))
  s.levelTarget = nil
  PROFS[1].rank, PROFS[1].max = 118, 150
  NS.RefreshProfessions(); RunTimers()
  s.mode = "crafts"
end
s.includeUnlearned, s.unlearnedAll = false, false

local box = CraftRankFrame.searchBox
local keys = { "a", "al", "alc", "alch", "alche", "alchem" }
line("search box: 6 keystrokes (total)", ms(function() for _, k in ipairs(keys) do box:SetText(k) end end, 1))
box:SetText("")
line("GET_ITEM_INFO_RECEIVED x100 + timers", ms(function()
  for _ = 1, 100 do Fire("GET_ITEM_INFO_RECEIVED", 12345) end
  RunTimers()
end, 1))
-- tooltip: cold (first hover after a change) and warm
local hook = POSTCALLS[Enum.TooltipDataType.Item]
local sample = rows[1].itemID
line("tooltip hover, cold (cache dropped)", ms(function() NS.InvalidateTipCache(); hook(GameTooltip, { id = sample }) end, 1))
line("tooltip hover, warm", ms(function() hook(GameTooltip, { id = sample }) end, 20))
line("tooltip hover, 50 different items cold", ms(function()
  NS.InvalidateTipCache()
  for i = 1, 50 do hook(GameTooltip, { id = rows[i].itemID }) end
end, 1))
-- events
MERCH = {}
for i = 1, 120 do MERCH[i] = { id = 20000 + i, price = 100 + i, stackCount = 1, numAvailable = -1 } end
line("MERCHANT_UPDATE x10 (120 items) + timers", ms(function() for _ = 1, 10 do Fire("MERCHANT_UPDATE") end RunTimers() end, 1))
for id = 1, 400 do
  RECIPES[1000 + id] = { name = "R" .. id, out = 10000 + id, r = { { 10000 + id + 1, 2 }, { 10000 + id + 2, 1 } } }
end
line("TRADE_SKILL_LIST_UPDATE x20 + scan of 400", ms(function() for _ = 1, 20 do Fire("TRADE_SKILL_LIST_UPDATE") end RunTimers() end, 1))
-- flips window
s.mode = "flips"
line("RefreshUI (flips)", ms(function() NS.RefreshUI() end, 3))
do
  local f = NS.db.settings
  f.flipSortKey, f.flipSortDesc = "dist", false
  line("Refilter, flips sorted by distance", ms(function() f.flipSortDesc = not f.flipSortDesc; NS.Refilter() end, 4))
  f.flipSortKey, f.flipSortDesc = "profit", true
  line("tab switch crafts -> flips -> crafts (prices kept)", ms(function() CraftRankFrameTab1:Click(); CraftRankFrameTab2:Click() end, 3))
end
s.mode = "crafts"

-- market: aggregate a 60k-entry replicate list (CHUNK entries per frame), then rank with market data
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
local M = NS.Market
line("  Rank, AH open, before any scan", ms(function() NS.Rank() end, 3))
local N_ENTRIES, N_PRICED = 60000, 3000
local sellers = {}
for i = 1, 800 do sellers[i] = "Seller" .. i end
local REPL = {}
local setList = {}
for id in pairs(M.Relevant(true)) do setList[#setList + 1] = id end
table.sort(setList)
print(string.format("relevant set: %d items (%d bundled recipe outputs and reagents, recipe items and every vendor item)", #setList, #setList))
for i = 1, N_ENTRIES do
  local id = math.random() < 0.7 and setList[math.random(1, #setList)] or (30000000 + math.random(1, 20000))
  REPL[i] = { "n", 1, math.random(1, 20), 1, true, 1, "", 0, 0, math.random(100, 90000), 0, nil, nil, sellers[math.random(1, 800)], "x", 0, id, true }
end
C_AuctionHouse = {
  ReplicateItems = function() end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i) return table.unpack(REPL[i], 1, 18) end,
  GetReplicateItemTimeLeft = function(i) return (i * 7) % 4 end, -- a time-left band per auction (fingerprints)
}
local pending = {}
C_Timer.After = function(_, fn) pending[#pending + 1] = fn end
local function runFrames()
  local frames, worst, total = 0, 0, 0
  while #pending > 0 do
    local fn = table.remove(pending, 1)
    local t = os.clock(); fn(); local d = (os.clock() - t) * 1000
    frames, total = frames + 1, total + d
    if d > worst then worst = d end
  end
  return frames, worst, total
end
line("  Market.Relevant(force)", ms(function() M.Relevant(true) end, 3))
local realRefresh = NS.RefreshUI
for round = 1, 6 do
  NS.Market.CHUNK = 2500
  SERVERTIME = 1000000 + round * 6 * 3600
  NS.RefreshUI = function() end -- the ranking refresh after a scan is timed separately
  M.StartAggregation("bench")
  local frames, worst, total = runFrames()
  print(string.format("market scan %d: %d entries, %d frames, worst frame %.1f ms, total %.0f ms, tracked %d",
    round, N_ENTRIES, frames, worst, total, (function() local n = 0 for _ in pairs(M.Data().snaps[#M.Data().snaps].items) do n = n + 1 end return n end)()))
end
NS.RefreshUI = realRefresh
line("RefreshUI after a scan (ranking, as its own frame)", ms(function() NS.RefreshUI() end, 3))
line("Rank with market data", ms(function() NS.Rank() end, 3))
local snaps = M.Data().snaps
-- SavedVariables size: serialize like the client does (key = value, nested tables), count the bytes
local function size(v)
  local t = type(v)
  if t == "table" then
    local n = 2
    for k, x in pairs(v) do n = n + size(k) + 1 + size(x) + 1 end
    return n
  elseif t == "string" then return #v + 2
  else return #tostring(v) end
end
local m = M.Data()
print(string.format("saved data after 6 scans of 60k entries: market %d KB (snapshots %d KB, sellers %d KB, fingerprints %d KB, prices+history %d KB, times %d KB), whole CraftRankDB %d KB",
  size(m) // 1024, size(m.snaps) // 1024, size(m.sellers) // 1024, (size(m.auc) + size(m.own)) // 1024, size(m.px) // 1024, size(m.pt) // 1024, size(CraftRankDB) // 1024))
local px, hist = 0, 0
for _, e in pairs(m.px) do px = px + 1; hist = hist + #e.h // 2 end
print(string.format("%d snapshots, last has %d items, %d priced items, %d history points", #snaps, M.Stats().items, px, hist))
''')
print("\n".join(L.eval("PRINTS").values()))
