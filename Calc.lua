local _, ns = ...

-- The ranking core: what a craft costs (the cheapest of AH, vendor or its own sub-crafts), what it earns, the pool of
-- recipes it works on, sorting, Rank and the money and item helpers. Recipe acquisition is in CalcAcquire.lua, the
-- shopping list in CalcShopping.lua and the vendor flips in CalcFlips.lua (all loaded after this file).

-- Items made per craft (never below a tiny positive number: costs are divided by it).
local function yieldOf(r)
  local lo, hi = tonumber(r.qtyMin) or 1, tonumber(r.qtyMax) or 1
  local y = (lo + hi) / 2
  if y ~= y or y <= 0 or y == math.huge then return 1 end
  return y
end

-- A stored recipe the calculations can use (older or damaged saved data may lack parts of it).
local validCache = setmetatable({}, { __mode = "k" })
local function usable(r)
  local v = validCache[r]
  if v ~= nil then return v end
  v = type(r) == "table" and type(r.output) == "number" and type(r.reagents) == "table" and #r.reagents > 0
  if v then
    for _, slot in ipairs(r.reagents) do
      if type(slot) ~= "table" or type(slot.items) ~= "table" or #slot.items == 0 or type(slot.count) ~= "number" then
        v = false
        break
      end
    end
  end
  if type(r) == "table" then validCache[r] = v end
  return v
end

-- Character keys are "Name-Realm". The name of a key is asked for once per crafter of every pooled recipe, so it is
-- remembered.
local charNames = {}
local function charName(key)
  local n = charNames[key]
  if not n then n = key:match("^([^-]+)") or key; charNames[key] = n end
  return n
end
local function charRealm(key) return key:match("^[^-]+%-(.+)$") end

-- Characters whose recipes count: this one, plus alts on the same realm when "Use alts' recipes" is on.
-- This character comes first, the others sorted by name.
function ns.PoolKeys()
  local me = ns.CharKey()
  local keys = { me }
  if ns.db.settings.useAlts then
    local realm, others = charRealm(me), {}
    for key in pairs(ns.db.chars) do
      if type(key) == "string" and key ~= me and charRealm(key) == realm then others[#others + 1] = key end
    end
    table.sort(others)
    for _, k in ipairs(others) do keys[#keys + 1] = k end
  end
  return keys
end

-- The recipes the ranking works with: [recipeID] = { recipe, learned, mine, crafters = { names } }.
-- If several characters know a recipe, yours is used when you know it, else the first alt's.
function ns.PooledRecipes()
  local pool = {}
  local me = ns.CharKey()
  local keys = ns.PoolKeys()
  for _, key in ipairs(keys) do
    local data = ns.db.chars[key]
    local recipes = type(data) == "table" and type(data.recipes) == "table" and data.recipes or {}
    for id, r in pairs(recipes) do
      if usable(r) then
        local e = pool[id]
        if not e then
          e = { recipe = r, learned = r.learned and true or false, mine = false, crafters = {} }
          pool[id] = e
        elseif not e.learned and r.learned then
          e.recipe, e.learned = r, true
        end
        if r.learned then
          e.crafters[#e.crafters + 1] = charName(key)
          if key == me then e.mine = true end
        end
      end
    end
  end
  if ns.AddBundled then ns.AddBundled(pool, keys, me) end
  return pool
end

-- One calculation run: indexes learned recipes by output and memoizes item costs. `oneShot` runs (one ranking)
-- also memoize vendor prices for their whole length (see vendorPrice).
local function newRun(oneShot)
  local s = ns.db.settings
  local run = { memo = {}, blocked = 0, byOutput = {}, useSub = s.useSubCrafts, maxDepth = s.maxDepth or 4,
                pool = ns.PooledRecipes(), vendor = oneShot and {} or nil }
  for id, e in pairs(run.pool) do
    if e.learned then
      local list = run.byOutput[e.recipe.output] or {}
      list[#list + 1] = id
      run.byOutput[e.recipe.output] = list
    end
  end
  for _, list in pairs(run.byOutput) do table.sort(list) end
  return run
end

local resolveItem

-- The cheapest source of every reagent slot of one batch: returns the total in copper and the chosen result of each
-- slot (an array), or nil and the first item of the slot that has no source. Only the result of the craft that wins
-- is turned into a cost table (costResult), so the losing candidates allocate little.
local function slotCosts(run, recipe, depth, visiting)
  local total, picks = 0, {}
  for i, slot in ipairs(recipe.reagents) do
    local best
    for _, itemID in ipairs(slot.items) do
      local res = resolveItem(run, itemID, depth + 1, visiting)
      if res and (not best or res.unit < best.unit) then best = res end
    end
    if not best then return nil, slot.items[1] end
    total = total + best.unit * slot.count
    picks[i] = best
  end
  return total, picks
end

-- The cost table of one batch from slotCosts: { total, perUnit, yield, parts }.
local function costResult(recipe, total, picks, y)
  local parts = {}
  for i, slot in ipairs(recipe.reagents) do
    local best = picks[i]
    parts[i] = { itemID = best.itemID, count = slot.count, unit = best.unit, source = best.source, sub = best.craft }
  end
  return { total = total, perUnit = total / y, yield = y, parts = parts }
end

-- Cost of crafting one batch of a recipe. Returns a result table or nil, missingItemID.
local function craftCost(run, recipe, depth, visiting)
  local total, picksOrMissing = slotCosts(run, recipe, depth, visiting)
  if not total then return nil, picksOrMissing end
  return costResult(recipe, total, picksOrMissing, yieldOf(recipe))
end

-- The vendor's unit price of an item, or nil. A ranking run (newRun with `oneShot`) keeps its own answers: nothing
-- they read changes while it runs, and the same item is asked for again and again. Other runs ask every time.
local function vendorPrice(run, itemID)
  local memo = run.vendor
  if not memo then return ns.Prices.Vendor(itemID) end
  local v = memo[itemID]
  if v == nil then v = ns.Prices.Vendor(itemID) or false; memo[itemID] = v end
  return v or nil
end

-- Cheapest way to get one unit of an item: AH, vendor, or crafting it yourself.
function resolveItem(run, itemID, depth, visiting)
  local m = run.memo[itemID]
  if m ~= nil then return m or nil end

  local blockedBefore = run.blocked
  local best
  local ah = ns.Prices.AH(itemID)
  if ah then best = { itemID = itemID, unit = ah, source = "AH" } end
  local vendor = vendorPrice(run, itemID)
  if vendor and (not best or vendor < best.unit) then
    best = { itemID = itemID, unit = vendor, source = "Vendor" }
  end

  if run.useSub and run.byOutput[itemID] and (depth >= run.maxDepth or visiting[itemID]) then
    -- A craft path exists but is hidden at this point; don't cache answers that depend on it.
    run.blocked = run.blocked + 1
  elseif run.useSub and run.byOutput[itemID] then
    visiting[itemID] = true
    for _, recipeID in ipairs(run.byOutput[itemID]) do
      local e = run.pool[recipeID]
      local total, picks = slotCosts(run, e.recipe, depth, visiting)
      if total then
        local y = yieldOf(e.recipe)
        local perUnit = total / y
        if not best or perUnit < best.unit then
          local c = costResult(e.recipe, total, picks, y)
          c.recipeID, c.crafters, c.mine, c.recipe = recipeID, e.crafters, e.mine, e.recipe
          best = { itemID = itemID, unit = perUnit, source = "Craft", craft = c }
        end
      end
    end
    visiting[itemID] = nil
  end

  if run.blocked == blockedBefore then run.memo[itemID] = best or false end
  return best
end

-- Sortable columns: row field (or function) per column key, one table per tab.
local SORT_VALUE = {
  item = function(r) return (ns.ItemName(r.itemID) or ""):lower() end,
  prof = function(r) return (r.col3 or ""):lower() end,
  cost = function(r) return r.costTotal end,
  sell = function(r) return r.net end,
  seen = function(r) return r.seen end,
  listed = function(r) return r.listed end,
  profit = function(r) return r.profit end,
  margin = function(r) return r.margin end,
}
local FLIP_SORT_VALUE = {
  item = SORT_VALUE.item,
  vendor = function(r) return (r.vendorLabel or r.col3 or ""):lower() end,
  dist = function(r) return r.dist end, -- unknown distances go last
  cost = SORT_VALUE.cost,
  sell = SORT_VALUE.sell,
  profit = SORT_VALUE.profit,
  margin = SORT_VALUE.margin,
  listed = SORT_VALUE.listed,
  stock = function(r) return r.stockSort end, -- unlimited first, then the known counts
}
ns.SORT_ASC = { item = true, prof = true, vendor = true, dist = true } -- these start ascending (A to Z, nearest first) when first clicked

-- Orders rows by the column and direction in the settings of the tab (Crafts, or Vendor flips with
-- `flips`). Missing values go last, ties by profit.
function ns.SortRows(rows, flips)
  local s = ns.db.settings
  local key, desc
  if flips then key, desc = s.flipSortKey, s.flipSortDesc ~= false else key, desc = s.sortKey, s.sortDesc ~= false end
  local get = (flips and FLIP_SORT_VALUE or SORT_VALUE)[key] or SORT_VALUE.profit
  local keyed = {}
  for i, r in ipairs(rows) do
    local v = get(r)
    if v ~= v then v = nil end -- NaN would break the ordering
    keyed[i] = { r = r, v = v }
  end
  table.sort(keyed, function(a, b)
    local va, vb = a.v, b.v
    if va ~= vb then
      if va == nil then return false end
      if vb == nil then return true end
      if desc then return va > vb end
      return va < vb
    end
    if a.r.profit ~= b.r.profit then return a.r.profit > b.r.profit end
    return (a.r.recipeID or a.r.itemID) < (b.r.recipeID or b.r.itemID)
  end)
  for i, e in ipairs(keyed) do rows[i] = e.r end
end

-- True when the price source has a seen count below the user's limit (unknown counts never hide).
-- A price far above what a vendor pays, backed by few sightings, is often one lonely listing.
-- Returns how many times the AH price exceeds the vendor sell price, or nil when it looks fine.
local RISKY_RATIO = 10
local function riskyRatio(itemID, ah, seen)
  if not (ah and seen and seen < (ns.db.settings.minSeen or 5)) then return end
  local vs = ns.Prices.VendorSell(itemID)
  if vs and vs > 0 and ah > vs * RISKY_RATIO then return ah / vs end
end

local function tooRare(seen)
  local s = ns.db.settings
  return s.hideRare and seen ~= nil and seen < (s.minSeen or 5)
end

-- Prices one recipe of the pool. Returns a row (profit is per craft), or nil when a price is missing.
local function evalRecipe(run, recipeID, e, lenient)
  local r = e.recipe
  local prof = r.profession or "?"
  local cost = craftCost(run, r, 0, { [r.output] = true })
  local y = yieldOf(r)
  local ah = ns.Prices.AH(r.output)
  local vs = ns.Prices.VendorSell(r.output)
  local net, via
  if ah then net, via = ah * (1 - ns.AH_CUT) * y, "AH" end
  if vs and (not net or vs * y > net) then net, via = vs * y, "Vendor" end
  -- lenient (the Leveling tab): a craft whose result nobody buys is still a way to level, it just costs its materials
  if lenient and cost and not net then net, via = 0, nil end
  if not (cost and net and cost.total > 0) then return end
  local profit = net - cost.total
  if profit ~= profit or profit == math.huge or profit == -math.huge then return end
  cost.recipeID, cost.crafters, cost.mine = recipeID, e.crafters, e.mine
  local owner = e.learned and not e.mine and " (Alt)" or ""
  local skill
  if not e.learned then
    -- Unlearned: the skill it takes and what the pooled characters have; the profession's owner is named
    -- when it is not you.
    skill = ns.SkillStatus and ns.SkillStatus(recipeID)
    if skill and skill.who and not skill.mine then owner = " (" .. skill.who .. ")" end
  end
  local row = {
    kind = "craft", itemID = r.output, costTotal = cost.total, profession = prof,
    col3 = prof .. owner, learned = e.learned and true or false, skill = skill,
    crafters = e.crafters, mine = e.mine, cd = r.cd,
    recipeID = recipeID, recipe = r, cost = cost, net = net, via = via,
    seen = via == "AH" and ns.Prices.AHSeen(r.output) or nil,
    profit = profit, margin = profit / cost.total, yield = y, noSale = lenient and via == nil or nil,
  }
  row.risky = via == "AH" and riskyRatio(r.output, ah, row.seen) or nil
  if ns.Market then ns.Market.Annotate(row) end
  return row
end

ns.NewRun = newRun
ns.EvalRecipe = evalRecipe

local canMakeNow -- needs expandTree, defined further down

-- Items with fewer listed on the AH than the Min listed setting (0 = off). Without listing data they stay.
local function belowMinListed(row)
  local min = ns.db.settings.minListed or 0
  return min > 0 and row.listed ~= nil and row.listed < min
end

-- Rows of recipes nobody knows (the bundled ones, over 2000 in all) are priced again only when something they
-- depend on changed: prices, the learned recipes (sub-crafts), the skills of the characters, the pooled
-- characters or the sub-craft settings. A refresh that only moved a filter or the market numbers reuses them
-- (Market.Annotate still runs on every row).
local bundledCache = { sig = nil, rows = {} }

local function bundledSignature(run)
  local s = ns.db.settings
  local n, sum, sq = 0, 0, 0
  for id, e in pairs(run.pool) do
    if e.learned then n = n + 1; sum = sum + id; sq = (sq + id * id) % 2147483647 end
  end
  local parts = { ns.Prices.Epoch(), s.useSubCrafts and 1 or 0, s.maxDepth or 4, n, sum, sq }
  for _, key in ipairs(ns.PoolKeys()) do
    local cd = ns.db.chars[key]
    parts[#parts + 1] = key
    for _, p in ipairs(type(cd) == "table" and type(cd.professions) == "table" and cd.professions or {}) do
      if type(p) == "table" then parts[#parts + 1] = tostring(p.line) .. ":" .. tostring(p.rank) end
    end
  end
  return table.concat(parts, "|")
end

-- Builds the ranked list. Returns rows, number of recipes skipped for missing prices,
-- number hidden as rarely seen, number hidden because their materials are not in your bags, number hidden
-- below Min listed. Prices are looked up fresh unless keepPrices is set (then the
-- price cache of a recent run is reused, which saves the price addon calls).
function ns.Rank(keepPrices)
  if not keepPrices then ns.Prices.ClearCache() end
  local s = ns.db.settings
  local run = newRun(true)
  local rows, skipped, hidden, missing, quiet = {}, 0, 0, 0, 0
  local skippedIDs, temp = {}, ns.tempShow or {}
  local counts = {}
  local sig = bundledSignature(run)
  if not keepPrices or sig ~= bundledCache.sig then bundledCache.sig, bundledCache.rows = sig, {} end
  local cached = bundledCache.rows

  for recipeID, e in pairs(run.pool) do
    if e.learned or s.includeUnlearned then
      local row
      if e.bundled and not e.learned then
        row = cached[recipeID]
        if row == nil then
          row = evalRecipe(run, recipeID, e) or false
          cached[recipeID] = row
        elseif row and ns.Market then
          ns.Market.Annotate(row)
        end
        row = row or nil
      else
        row = evalRecipe(run, recipeID, e)
      end
      if not row then
        skipped = skipped + 1
        skippedIDs[#skippedIDs + 1] = recipeID
      elseif s.onlyProfitable and row.profit <= 0 then
        -- not shown
      elseif tooRare(row.seen) then
        hidden = hidden + 1
        if temp.rare then rows[#rows + 1] = row end -- the status line part "show them" counts them and lets them through
      elseif belowMinListed(row) then
        quiet = quiet + 1
        if temp.quiet then rows[#rows + 1] = row end
      elseif s.matsInBags and not canMakeNow(row, counts) then
        missing = missing + 1
        if temp.missing then rows[#rows + 1] = row end
      else
        rows[#rows + 1] = row
      end
    end
  end

  ns.SortRows(rows)
  ns.rankRows, ns.rankAt = rows, ns.Clock() -- the item tooltip's "Best use" reads these, it never ranks itself
  ns.rankSkipped = skippedIDs -- recipe IDs without a price, for the status line's "skipped" click (ns.SkippedReport)
  return rows, skipped, hidden, missing, quiet
end

-- Why recipes were skipped: up to `limit` lines { name, why } for the recipes the last ranking could not price.
-- Looks at the first ones only, so a click costs little.
function ns.SkippedReport(limit)
  local out = {}
  local ids = ns.rankSkipped or {}
  if #ids == 0 then return out end
  local run = newRun()
  -- recipes a character knows come first, then by id
  table.sort(ids, function(a, b)
    local la, lb = run.pool[a] and run.pool[a].learned, run.pool[b] and run.pool[b].learned
    if la ~= lb then return la and true or false end
    return a < b
  end)
  for i = 1, math.min(limit or 10, #ids) do
    local id = ids[i]
    local e = run.pool[id]
    if e then
      local r = e.recipe
      local name = ns.RecipeName and ns.RecipeName(r) or r.name or "?"
      local why
      local cost, missingID = craftCost(run, r, 0, { [r.output] = true })
      if not cost then
        why = ("no price for %s"):format(ns.ItemName(missingID))
      elseif not (ns.Prices.AH(r.output) or ns.Prices.VendorSell(r.output)) then
        why = ("no price for the result, %s"):format(ns.ItemName(r.output))
      else
        why = "the cost is zero"
      end
      out[#out + 1] = { name = name, why = why, recipeID = id }
    end
  end
  return out, #ids
end

-- How many of an item you own (bags and bank). 0 when the API is unavailable.
local function ownedCount(itemID)
  local ok, n = pcall(C_Item.GetItemCount, itemID, true)
  return ok and type(n) == "number" and n or 0
end

ns.OwnedCount = ownedCount

-- Works out what a number of crafts needs. `have(itemID)` says what you already own.
-- Sub-crafts are rounded up to whole batches, and owned intermediates are used before crafting more.
-- Returns mats (base items to buy) and steps (sub-crafts to make), both as lists.
local function expandTree(parts, crafts, have)
  local nodes, need, base = {}, {}, {}
  local function collect(list, depth)
    for _, p in ipairs(list) do
      if p.sub then
        local e = nodes[p.itemID]
        if not e then nodes[p.itemID] = { sub = p.sub, depth = depth }
        elseif depth > e.depth then e.depth = depth end
        collect(p.sub.parts, depth + 1)
      end
    end
  end
  collect(parts, 1)
  local function add(list, mult)
    for _, p in ipairs(list) do
      need[p.itemID] = (need[p.itemID] or 0) + p.count * mult
      if not p.sub and not base[p.itemID] then base[p.itemID] = p end
    end
  end
  add(parts, crafts)

  -- Deeper crafts only ever feed from shallower ones, so process by depth.
  local order = {}
  for id in pairs(nodes) do order[#order + 1] = id end
  table.sort(order, function(a, b)
    if nodes[a].depth ~= nodes[b].depth then return nodes[a].depth < nodes[b].depth end
    return a < b
  end)
  local steps = {}
  for _, id in ipairs(order) do
    local required = need[id] or 0
    local owned = have(id)
    local remaining = math.max(0, required - owned)
    local batches = math.ceil(remaining / nodes[id].sub.yield - 1e-9)
    steps[#steps + 1] = { itemID = id, need = required, have = owned, make = remaining, batches = batches,
                          output = batches * nodes[id].sub.yield, crafters = nodes[id].sub.crafters,
                          mine = nodes[id].sub.mine, depth = nodes[id].depth, recipe = nodes[id].sub.recipe,
                          recipeID = nodes[id].sub.recipeID }
    add(nodes[id].sub.parts, batches)
  end

  local mats = {}
  for id, qty in pairs(need) do
    if not nodes[id] and base[id] then
      local owned = have(id)
      local buy = math.max(0, qty - owned)
      mats[#mats + 1] = { itemID = id, need = qty, have = owned, buy = buy, unit = base[id].unit,
                          source = base[id].source, cost = buy * base[id].unit }
    end
  end
  table.sort(mats, function(a, b)
    if a.cost ~= b.cost then return a.cost > b.cost end
    return a.itemID < b.itemID
  end)
  return mats, steps
end

-- True when one craft of the row can be made from what is in bags and bank, using the same
-- cheapest-source tree as the shopping list (sub-crafts included, owned intermediates count).
function canMakeNow(row, counts)
  local function have(id)
    local n = counts[id]
    if n == nil then n = ownedCount(id); counts[id] = n end
    return n
  end
  for _, m in ipairs((expandTree(row.cost.parts, 1, have))) do
    if m.buy > 0 then return false end
  end
  return true
end

-- How many crafts of a ranked row the bags and bank can supply (sub-crafts and owned intermediates count), at most `cap`.
function ns.CraftsFromBags(row, cap)
  cap = cap or 99
  local function can(n)
    for _, m in ipairs((expandTree(row.cost.parts, n, ownedCount))) do
      if m.buy > 0 then return false end
    end
    return true
  end
  if not can(1) then return 0 end
  local lo, hi = 1, 2
  while hi <= cap and can(hi) do lo, hi = hi, hi * 2 end
  if hi > cap then
    if can(cap) then return cap end
    hi = cap
  end
  while hi - lo > 1 do
    local mid = math.floor((lo + hi) / 2)
    if can(mid) then lo = mid else hi = mid end
  end
  return lo
end

-- Puts an item link into the chat edit box (Forever has ChatFrameUtil.InsertLink; older clients had ChatEdit_InsertLink).
-- When no edit box takes it the link is printed to chat instead, so the click always shows something.
function ns.InsertLink(itemID)
  local link = select(2, C_Item.GetItemInfo(itemID))
  if not link then
    ns.Print(("The link of %s is not loaded yet. Click again."):format(ns.ItemName(itemID)))
    return false
  end
  local inserted
  if ChatFrameUtil and ChatFrameUtil.InsertLink then
    local ok, r = pcall(ChatFrameUtil.InsertLink, link)
    inserted = ok and r
  elseif ChatEdit_InsertLink then
    local ok, r = pcall(ChatEdit_InsertLink, link)
    inserted = ok and r
  end
  if not inserted then ns.Print(link) end
  return true
end

local MAX_MONEY = 999999999999 -- keeps nonsense prices (inf, 1e300) printable
function ns.Money(copper)
  copper = tonumber(copper) or 0
  if copper ~= copper then copper = 0 end
  copper = math.floor(math.max(-MAX_MONEY, math.min(MAX_MONEY, copper)) + 0.5)
  local sign = copper < 0 and "|cffff4040-|r" or ""
  return sign .. GetMoneyString(math.abs(copper), true)
end

-- Money typed into a box: "1g 50s", "2g", "30c", "1.5g" or a plain number, which counts as SILVER
-- (the Min profit box: "50" is 50 silver, "1g50s" is 1 gold 50 silver). Returns copper, or nil when
-- the text is not money. Empty text is 0.
function ns.ParseMoney(text)
  text = tostring(text or ""):lower():gsub("%s+", "")
  if text == "" then return 0 end
  local total, pos = 0, 1
  local unit = { g = 10000, s = 100, c = 1 }
  while pos <= #text do
    local num, suffix, nextPos = text:match("^(%d*%.?%d+)([gsc]?)()", pos)
    if not num then return nil end
    local n = tonumber(num)
    if not n or n ~= n then return nil end
    total = total + n * (unit[suffix] or 100)
    pos = nextPos
  end
  if total < 0 or total > MAX_MONEY then return nil end
  return math.floor(total + 0.5)
end

-- The reverse for a box: 0 -> "0", 15000 -> "1g 50s", 10001 -> "1g 1c".
function ns.MoneyInput(copper)
  copper = math.floor(math.max(0, tonumber(copper) or 0) + 0.5)
  if copper == 0 then return "0" end
  local parts = {}
  if copper >= 10000 then parts[#parts + 1] = math.floor(copper / 10000) .. "g" end
  if copper % 10000 >= 100 then parts[#parts + 1] = math.floor(copper % 10000 / 100) .. "s" end
  if copper % 100 > 0 then parts[#parts + 1] = (copper % 100) .. "c" end
  return table.concat(parts, " ")
end

-- Every item your stored recipes make or use (own and alts), without duplicates.
function ns.RecipeItems()
  local set, list = {}, {}
  for _, e in pairs(ns.PooledRecipes()) do
    local r = e.recipe
    local out = r.output
    if out and not set[out] then set[out] = true; list[#list + 1] = out end
    for _, slot in ipairs(r.reagents) do
      for _, id in ipairs(slot.items) do
        if id and not set[id] then set[id] = true; list[#list + 1] = id end
      end
    end
  end
  return list
end

-- "ffrrggbb" quality color of an item (white while unknown).
function ns.ItemColor(itemID)
  local q = C_Item.GetItemQualityByID(itemID)
  return q and select(4, C_Item.GetItemQualityColor(q)) or "ffffffff"
end

function ns.ItemName(itemID)
  if type(itemID) ~= "number" then return "?" end
  local name = C_Item.GetItemNameByID(itemID)
  if not name then
    C_Item.RequestLoadItemDataByID(itemID)
    return "item:" .. itemID
  end
  return name
end

function ns.PrintTop(n)
  local rows, skipped = ns.Rank()
  rows = ns.WithoutIgnored(rows)
  if #rows == 0 then
    ns.Print("Nothing to rank. Open your profession windows and scan the AH with Auctioneer first.")
    return
  end
  for i = 1, math.min(n, #rows) do
    local row = rows[i]
    ns.Print(("%d. %s (%s): %s profit, %d%% margin"):format(
      i, ns.ItemName(row.recipe.output), row.profession,
      ns.Money(row.profit), math.floor(row.margin * 100 + 0.5)))
  end
  if skipped > 0 then ns.Print(("%d recipes skipped (missing prices)"):format(skipped)) end
end

function ns.PrintFlips(n)
  local rows = ns.WithoutIgnored(ns.RankFlips())
  local shown = 0
  for _, row in ipairs(rows) do
    if row.profit > 0 then
      shown = shown + 1
      local w = row.where[1] or {}
      local at
      if row.common then
        at = ns.VendorDB.CommonText(row.common, row.where[1]) -- never one capital-city vendor for a common item
      else
        local loc = w.zone and (w.x and (" (%s %.0f, %.0f)"):format(w.zone, w.x * 100, w.y * 100) or (" (" .. w.zone .. ")")) or ""
        at = (w.name or "?") .. loc
      end
      ns.Print(("%d. %s: buy %s at %s, +%s each, %d%%%s"):format(
        shown, ns.ItemName(row.itemID), ns.Money(row.costTotal), at,
        ns.Money(row.profit), math.floor(row.margin * 100 + 0.5), row.vendor.limited and ", limited stock" or ""))
    if shown >= n then break end
    end
  end
  if shown == 0 then
    ns.Print("No profitable vendor flips found. Scan the AH with Auctioneer first.")
  else
    ns.Print("/crank pin <number> puts a map pin on the vendor.")
  end
  ns.lastFlips = rows
end

-- What the files loaded after this one use (CalcShopping.lua, CalcFlips.lua).
ns.CalcPriv = { ownedCount = ownedCount, expandTree = expandTree, tooRare = tooRare, riskyRatio = riskyRatio }

