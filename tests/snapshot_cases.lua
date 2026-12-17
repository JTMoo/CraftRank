-- Characterization snapshots (tests/snapshot_mock.py). Each RUN_* function writes plain text lines into the files of
-- SNAPOUT. Every run is a fresh runtime: RUN_DATA and RUN_LEVELING_TAILORING after tests/bench_data.lua, and
-- RUN_LEVELING_FIXTURE after tests/leveling_fixture.lua. Order matters everywhere (ties included), so keep the loops
-- as they are: a changed order is a changed behaviour.
SNAPOUT = {}

local function put(file, text)
  local t = SNAPOUT[file]
  if not t then t = {}; SNAPOUT[file] = t end
  t[#t + 1] = text
end

function SNAP_TEXT(file)
  return table.concat(SNAPOUT[file] or {}, "\n") .. "\n"
end

-- Scalars: integers as they are, floats with %.6g, strings quoted.
local function scalar(v)
  local t = type(v)
  if t == "number" then
    if v ~= v then return "nan" end
    if v == math.huge then return "inf" end
    if v == -math.huge then return "-inf" end
    if math.type(v) == "integer" then return tostring(v) end
    return string.format("%.6g", v)
  elseif t == "string" then
    return string.format("%q", v)
  elseif t == "boolean" or t == "nil" then
    return tostring(v)
  end
  return "<" .. t .. ">"
end

-- Keys in a fixed order: numbers ascending, then strings ascending.
local function keyLess(a, b)
  local ta, tb = type(a), type(b)
  if ta ~= tb then return ta < tb end
  if ta == "number" or ta == "string" then return a < b end
  return tostring(a) < tostring(b)
end

-- Fields that only point back at recipes or candidates (large, and covered by their IDs).
local SKIP = { recipe = true, c = true, planFor = true, planForLegs = true }

local function dumpInto(out, path, v, depth, seen)
  if type(v) ~= "table" then out[#out + 1] = path .. " = " .. scalar(v); return end
  if seen[v] then out[#out + 1] = path .. " = <cycle>"; return end
  if depth <= 0 then out[#out + 1] = path .. " = {...}"; return end
  local keys = {}
  for k in pairs(v) do
    if not (type(k) == "string" and SKIP[k]) then keys[#keys + 1] = k end
  end
  table.sort(keys, keyLess)
  if #keys == 0 then out[#out + 1] = path .. " = {}"; return end
  seen[v] = true
  for _, k in ipairs(keys) do
    local ks = type(k) == "number" and ("[" .. scalar(k) .. "]") or ("." .. tostring(k))
    dumpInto(out, path .. ks, v[k], depth - 1, seen)
  end
  seen[v] = nil
end

-- One line per value of v (nested tables as dotted paths, sorted keys), `depth` levels deep.
function SNAP_DUMP(file, label, v, depth)
  local out = {}
  dumpInto(out, label, v, depth or 3, {})
  for _, text in ipairs(out) do put(file, text) end
end

local function hash(list)
  local h = 0
  for i, r in ipairs(list) do
    h = (h * 31 + (tonumber(r.recipeID) or 0) * 7 + (tonumber(r.itemID) or 0) + i) % 2147483629
  end
  return h
end

local function firstIDs(list, n)
  local out = {}
  for i = 1, math.min(n, #list) do out[#out + 1] = tostring(list[i].recipeID or list[i].itemID) end
  return table.concat(out, ",")
end

-- ---- settings: the defaults of a fresh install (Core.lua), then the case's changes
local DEFAULT_SETTINGS
-- Must run before tests/bench_data.lua (it resets the saved variables): the defaults of a new install.
function CAPTURE_DEFAULTS()
  CraftRankDB = nil
  Fire("ADDON_LOADED", "CraftRank")
  DEFAULT_SETTINGS = {}
  for k, v in pairs(NS.db.settings) do DEFAULT_SETTINGS[k] = v end
  -- the fixture's market lists 100 to 500 of most items: keep the 0.26.5 Min listed so the cases still show those rows
  DEFAULT_SETTINGS.minListed = 100
end

local function settings(changes)
  local db = NS.db.settings
  for k in pairs(db) do if DEFAULT_SETTINGS[k] == nil then db[k] = nil end end
  for k, v in pairs(DEFAULT_SETTINGS) do db[k] = v end
  for k, v in pairs(changes or {}) do db[k] = v end
end

-- ---- crafts and flips
local F_RANK, F_FLIPS, F_SORT = "rank.txt", "flips.txt", "sort.txt"

local function rankCase(name, changes)
  settings(changes)
  local rows, skipped, hidden, missing, quiet = NS.Rank()
  put(F_RANK, "## " .. name)
  put(F_RANK, ("counts rows=%d skipped=%d hidden=%d missing=%d quiet=%d"):format(#rows, skipped, hidden, missing, quiet))
  for i, r in ipairs(rows) do
    put(F_RANK, ("order[%d] recipe=%s item=%s"):format(i, tostring(r.recipeID), tostring(r.itemID)))
  end
  for i = 1, math.min(#rows, 12) do SNAP_DUMP(F_RANK, "row[" .. i .. "]", rows[i], 5) end
  return rows
end

local function flipCase(name, changes)
  settings(changes)
  local rows, skipped, hidden, cut = NS.RankFlips()
  put(F_FLIPS, "## " .. name)
  put(F_FLIPS, ("counts rows=%d skipped=%d hidden=%d"):format(#rows, skipped or -1, hidden or -1))
  SNAP_DUMP(F_FLIPS, "cut", cut, 2)
  for i, r in ipairs(rows) do
    put(F_FLIPS, ("order[%d] item=%s"):format(i, tostring(r.itemID)))
  end
  for i = 1, math.min(#rows, 12) do SNAP_DUMP(F_FLIPS, "flip[" .. i .. "]", rows[i], 4) end
  return rows
end

local CRAFT_KEYS = { "item", "prof", "cost", "sell", "seen", "listed", "profit", "margin" }
local FLIP_KEYS = { "item", "vendor", "dist", "cost", "sell", "profit", "margin", "listed", "stock" }

-- Every sortable column, both directions: the order of all rows (hash, count, first IDs).
local function sortCases(file, label, rows, flips, keys)
  local db = NS.db.settings
  local saved = flips and { db.flipSortKey, db.flipSortDesc } or { db.sortKey, db.sortDesc }
  for _, key in ipairs(keys) do
    for _, desc in ipairs({ true, false }) do
      local copy = {}
      for i, r in ipairs(rows) do copy[i] = r end
      if flips then db.flipSortKey, db.flipSortDesc = key, desc else db.sortKey, db.sortDesc = key, desc end
      NS.SortRows(copy, flips)
      put(file, ("%s %s desc=%s n=%d hash=%d first=%s"):format(label, key, tostring(desc), #copy, hash(copy), firstIDs(copy, 8)))
    end
  end
  if flips then db.flipSortKey, db.flipSortDesc = saved[1], saved[2] else db.sortKey, db.sortDesc = saved[1], saved[2] end
end

-- ---- shopping lists and chat output
local function shoppingCases(rows)
  for i = 1, math.min(15, #rows) do
    local r = rows[i]
    for _, qty in ipairs({ 1, 5 }) do
      SNAP_DUMP("shopping.txt", ("shop[%s] x%d"):format(tostring(r.recipeID), qty), NS.ShoppingList(r, qty), 5)
    end
  end
  local before = #PRINTS
  NS.PrintShoppingList(NS.ShoppingList(rows[1], 1))
  NS.PrintShoppingList(NS.ShoppingList(rows[2], 5))
  for i = before + 1, #PRINTS do put("shopping.txt", "chat: " .. tostring(PRINTS[i])) end
end

-- ---- colours and acquisition
local function colorCases()
  local ids = {}
  for id in pairs(NS.recipeDB.all) do ids[#ids + 1] = id end
  table.sort(ids)
  for _, id in ipairs(ids) do
    local e = NS.BundledEntry(id)
    local c = NS.SkillColors(id, e and e.recipe or nil)
    if c then
      put("colors.txt", ("[%d] yellow=%s green=%s gray=%s learn=%s quality=%s corrected=%s chance75=%s chance150=%s chance225=%s"):format(
        id, scalar(c.yellow), scalar(c.green), scalar(c.gray), scalar(c.learn), scalar(c.quality), scalar(c.corrected),
        scalar(NS.SkillChance(c, 75)), scalar(NS.SkillChance(c, 150)), scalar(NS.SkillChance(c, 225))))
    else
      put("colors.txt", ("[%d] none"):format(id))
    end
  end
end

local function acquireCases(rows)
  local pool = NS.PooledRecipes()
  local ids, seen = {}, {}
  local function add(id) if not seen[id] then seen[id] = true; ids[#ids + 1] = id end end
  for i = 1, math.min(#rows, 20) do add(rows[i].recipeID) end
  local unlearned = {}
  for id, e in pairs(pool) do if not e.learned then unlearned[#unlearned + 1] = id end end
  table.sort(unlearned)
  for i = 1, math.min(#unlearned, 20) do add(unlearned[i]) end
  for _, id in ipairs(ids) do
    local e = pool[id]
    local recipe = e and e.recipe or (NS.BundledEntry(id) or {}).recipe
    local acq = NS.RecipeAcquire(id, recipe)
    SNAP_DUMP("acquire.txt", "acquire[" .. id .. "]", acq, 3)
    put("acquire.txt", ("describe[%d] %s"):format(id, tostring(NS.DescribeAcquire(acq))))
  end
end

-- ---- item tooltips (the lines CraftRank adds to the game tooltip)
local function tooltipCases(rows)
  local ids, seen = {}, {}
  local function add(id)
    if type(id) == "number" and not seen[id] and #ids < 40 then seen[id] = true; ids[#ids + 1] = id end
  end
  for i = 1, math.min(#rows, 20) do add(rows[i].itemID) end
  for i = 1, math.min(#rows, 10) do for _, p in ipairs(rows[i].cost.parts) do add(p.itemID) end end
  local recipeItems = {}
  for id in pairs(NS.recipeDB.items) do recipeItems[#recipeItems + 1] = id end
  table.sort(recipeItems)
  for i = 1, math.min(#recipeItems, 8) do add(NS.recipeDB.items[recipeItems[i]]) end
  local vendorItems = NS.VendorDB.AllItems()
  table.sort(vendorItems)
  for i = 1, math.min(#vendorItems, 8) do add(vendorItems[i]) end
  local hook = POSTCALLS[Enum.TooltipDataType.Item]
  for _, id in ipairs(ids) do
    NS.InvalidateTipCache()
    TIPLINES = {}
    hook(GameTooltip, { id = id })
    put("tooltips.txt", ("## item %d"):format(id))
    for i, text in ipairs(TIPLINES) do put("tooltips.txt", ("line[%d] = %s"):format(i, tostring(text))) end
    NS.InvalidateTipCache()
    SNAP_DUMP("tooltips.txt", "tip[" .. id .. "]", NS.TipInfo(id), 3)
  end
end

-- ---- market data: two scans of the replicate list, then the numbers the rows show
local function marketCases(file)
  local M = NS.Market
  MARKET_OPEN()
  local tracked = MARKET_PREPARE()
  put(file, ("tracked %d"):format(tracked))
  for round = 1, 2 do MARKET_SCAN(round) end
  put(file, ("snapshots %d"):format(#M.Data().snaps))
  local items = {}
  for id in pairs(M.Relevant(true)) do items[#items + 1] = id end
  table.sort(items)
  for i = 1, math.min(#items, 60) do
    local id = items[i]
    local info = M.Info(id)
    SNAP_DUMP(file, "info[" .. id .. "]", info, 3)
    SNAP_DUMP(file, "price[" .. id .. "]", { M.Price(id) }, 2)
    put(file, ("sell[%d] = %s"):format(id, scalar((M.SellText(info)))))
    put(file, ("summary[%d] = %s"):format(id, scalar((M.Summary(id)))))
  end
  SNAP_DUMP(file, "stats", M.Stats(), 2)
end

-- ---- cooldown crafts: an alchemist who knows the first transmutes (every item of them priced)
local function cooldownCases()
  local me = NS.db.chars[NS.CharKey()]
  me.professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }
  me.cdKnown = {}
  local spells = {}
  for spell in pairs(NS.cooldownDB.entries) do spells[#spells + 1] = spell end
  table.sort(spells)
  for i = 1, math.min(#spells, 6) do
    local e = NS.cooldownDB.entries[spells[i]]
    me.cdKnown[spells[i]] = true
    local items = { e.outItem }
    for _, slot in ipairs(e) do if type(slot) == "table" and slot[1] then items[#items + 1] = slot[1] end end
    for _, item in ipairs(items) do
      if item and item ~= 0 then AH[item] = AH[item] or 500 * (i + 1); NAMES[item] = NAMES[item] or ("Item " .. item) end
    end
  end
  NS.Prices.ClearCache()
  local res = NS.Cooldowns.Compute()
  SNAP_DUMP("cooldowns.txt", "stats", res.stats, 2)
  put("cooldowns.txt", ("rows %d"):format(#res.rows))
  for i, r in ipairs(res.rows) do SNAP_DUMP("cooldowns.txt", "cd[" .. i .. "]", r, 4) end
end

-- ---- the runs
function RUN_DATA()
  math.randomseed(42)
  rankCase("default settings", {})
  local rows = rankCase("default, Mats in bags on", { matsInBags = true })
  rankCase("all professions (unlearned of every profession)", { includeUnlearned = true, unlearnedAll = true })
  rankCase("sub-crafts off", { useSubCrafts = false })
  rankCase("default settings, again after the other configurations", {})
  flipCase("default filters", {})
  flipCase("all filters", { flipContinent = true, flipMinProfit = 100 * 100, flipMinListed = 50 })
  settings({})
  local flips = NS.RankFlips()
  rows = NS.Rank()
  sortCases(F_SORT, "craft", rows, false, CRAFT_KEYS)
  sortCases(F_SORT, "flip", flips, true, FLIP_KEYS)
  shoppingCases(rows)
  acquireCases(rows)
  colorCases()
  settings({ includeUnlearned = true, unlearnedAll = true }) -- the Cooldowns tab lists every entry, learned or not
  cooldownCases()
  settings({})
  tooltipCases(rows)
  marketCases("market.txt")
  rankCase("after two market scans", {})
  tooltipCases(NS.Rank())
end

-- ---- the Leveling tab (a profession with bundled crafts and trainers)
local function setProfession(line, name, rank, max)
  NS.db.chars[NS.CharKey()] = NS.db.chars[NS.CharKey()] or { recipes = {} }
  local cd = NS.db.chars[NS.CharKey()]
  cd.professions = { { line = line, name = name, rank = rank, max = max } }
  PROFS = { { name = name, line = line, rank = rank, max = max } }
  GetProfessions = function() return 1 end
  GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
  NS.RefreshProfessions(); RunTimers()
end

-- Prices for every output and reagent of the bundled crafts of one skill line (what the bench does by hand)
local function priceLine(line)
  for _, id in ipairs(NS.BundledLine(line)) do
    local a = NS.recipeDB.all[id]
    if a[2] ~= 0 then
      AH[a[2]] = AH[a[2]] or math.random(100, 20000); NAMES[a[2]] = NAMES[a[2]] or a[6]
      for i = 1, #a[7] - 1, 2 do
        local m = a[7][i]
        AH[m] = AH[m] or math.random(10, 3000); NAMES[m] = NAMES[m] or ("Mat " .. m)
      end
    end
  end
  NS.Prices.ClearCache()
end

local function levelDump(file, label, st)
  put(file, "## " .. label)
  put(file, ("skill=%s target=%s learnedOnly=%s view=%s cands=%d"):format(scalar(st.skill), scalar(st.target),
    scalar(st.learnedOnly), scalar(st.view), st.cands and #st.cands or -1))
  SNAP_DUMP(file, label .. ".stats", st.stats, 2)
  for i = 1, math.min(#(st.rows or {}), 20) do SNAP_DUMP(file, label .. ".rows[" .. i .. "]", st.rows[i], 2) end
  if st.plan then
    SNAP_DUMP(file, label .. ".plan", st.plan, 4)
  end
  if st.suggested then SNAP_DUMP(file, label .. ".suggested", st.suggested, 2) end
  if st.mine then SNAP_DUMP(file, label .. ".mine", st.mine, 2) end
  SNAP_DUMP(file, label .. ".windows", st.windows, 2)
  SNAP_DUMP(file, label .. ".stages", st.stages, 3)
  SNAP_DUMP(file, label .. ".lanes", st.lanes, 3)
  SNAP_DUMP(file, label .. ".compare", st.compare, 2)
end

-- The first craft step of a route (not a training step)
local function firstCraftStep(plan)
  for _, s in ipairs(plan.steps) do
    if s.recipeID and not s.train then return s end
  end
end

local function levelingCase(file, label, pick, changes, exclude)
  settings(changes)
  NS.Leveling.Forget()
  NS.Leveling.Reset(pick)
  if exclude then NS.Leveling.Exclude(pick, exclude, true) end
  local st = NS.Leveling.Compute()
  levelDump(file, label, st)
  return st
end

function RUN_LEVELING_TAILORING()
  local F = "leveling.txt"
  math.randomseed(42)
  setProfession(197, "Tailoring", 118, 150)
  priceLine(197)
  local pick = NS.Leveling.Pick()
  local st = levelingCase(F, "tailoring 118, default target", pick, {}, nil)
  levelingCase(F, "tailoring 118, cheapest gold-wise", pick, { levelCheapest = true }, nil)
  levelingCase(F, "tailoring 118, learned only", pick, { levelLearnedOnly = true }, nil)
  levelingCase(F, "tailoring 118, target 130", pick, { levelTarget = 130 }, nil)
  -- the route map: skill 1 to 300 with every cap
  setProfession(197, "Tailoring", 1, 75)
  priceLine(197)
  pick = NS.Leveling.Pick()
  st = levelingCase(F, "tailoring 1 to 300, suggested", pick, { levelTarget = 300 }, nil)
  local first = firstCraftStep(st.suggested)
  if first then
    NS.Leveling.Reset(pick)
    NS.Leveling.SetLeg(pick, first.recipeID, first.from, first.to)
    NS.Leveling.Forget()
    local mine = NS.Leveling.Compute(true)
    levelDump(F, "tailoring 1 to 300, with a leg", mine)
    local row = NS.Leveling.PlanRow(mine.plan, "Leg plan")
    SNAP_DUMP(F, "tailoring legs shopping", NS.ShoppingList(row, 1), 5)
    local before = #PRINTS
    NS.Leveling.PrintPlan(mine.plan, "Leg plan", NS.ShoppingList(row, 1))
    for i = before + 1, #PRINTS do put(F, "chat: " .. tostring(PRINTS[i])) end
    NS.Leveling.Reset(pick)
    levelingCase(F, "tailoring 1 to 300, first craft excluded", pick, { levelTarget = 300 }, first.recipeID)
  end
  NS.Leveling.Reset(pick)
end

function RUN_LEVELING_FIXTURE()
  local F = "leveling_fixture.txt"
  math.randomseed(42)
  setProfession(999, "Testing Craft", 60, 150)
  local pick = NS.Leveling.Pick()
  local st = levelingCase(F, "fixture 60, default target", pick, {}, nil)
  levelingCase(F, "fixture 60, cheapest gold-wise", pick, { levelCheapest = true }, nil)
  local first = firstCraftStep(st.suggested or st.plan or { steps = {} })
  if first then
    levelingCase(F, "fixture 60, first craft excluded", pick, {}, first.recipeID)
  end
  NS.Leveling.Reset(pick)
end
