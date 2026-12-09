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
line("RankFlips", ms(function() NS.RankFlips() end, 3))
s.matsInBags = true
line("Rank with Mats in bags on", ms(function() NS.Rank() end, 3))
s.matsInBags = false
-- main window
if not CraftRankFrame then NS.ToggleUI() end
CraftRankFrame:Show()
line("RefreshUI (crafts)", ms(function() NS.RefreshUI() end, 3))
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
s.mode = "crafts"
''')
print("\n".join(L.eval("PRINTS").values()))
