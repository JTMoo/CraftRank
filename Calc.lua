local _, ns = ...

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

-- ---- Getting a recipe you have not learned (the recipe cost is shown next to the profit, never
-- subtracted from it)

-- The item that teaches a craft (recipeID is the craft's spell ID): bundled map by ID, else by
-- English craft name (other locales only get the ID matches).
function ns.RecipeItem(recipeID, recipe)
  local R = ns.recipeDB
  if not R then return end
  if R.items[recipeID] then return R.items[recipeID] end
  local cd = ns.cooldownDB and ns.cooldownDB.entries[recipeID] -- Transmutes: Alchemy is not in the bundled recipes
  if cd and (cd[10] or 0) ~= 0 then return cd[10] end
  local name = type(recipe) == "table" and recipe.name
  if type(name) == "string" then return R.names[name:lower()] end
end

-- Reverse of RecipeItem: the craft spell ID a recipe item teaches, or nil.
function ns.RecipeSpellOfItem(itemID)
  local R = ns.recipeDB
  if not R then return end
  for spell, item in pairs(R.items) do
    if item == itemID then return spell end
  end
end

-- The trainer for a craft that you can use: { cost, npcID, name, npcs = { usable trainers } } or nil. A trainer of the
-- other faction is never offered; the second return is that faction when trainers are known but none is yours.
-- Sources: what Forever players saw (Data/Recipes.lua, with the price), the classic trainers (Data/Training.lua, a
-- price when nothing else knows it) and an installed TylesserData (asked once per craft).
local liveTrainer = {}
function ns.RecipeTrainer(recipeID)
  local seen
  local t = ns.recipeDB and ns.recipeDB.trainer[recipeID]
  if t then seen = { cost = t[1], skill = t[2], npcID = t[3], name = t[4] } end
  local live = liveTrainer[recipeID]
  if live == nil then
    live = false
    if ns.VendorDB.HasLive() and TylesserData and TylesserData.TrainersTeaching then
      local ok, list = pcall(TylesserData.TrainersTeaching, recipeID)
      if ok and type(list) == "table" then
        for _, e in ipairs(list) do
          if type(e.cost) == "number" and e.cost > 0 and ns.FactionAllows(ns.VendorDB.Npc(e.npc).faction) and (not live or e.cost < live.cost) then
            local okN, npc = pcall(TylesserData.NPC, e.npc)
            live = { cost = e.cost, npcID = e.npc, name = okN and npc and npc.name or "trainer" }
          end
        end
      end
    end
    liveTrainer[recipeID] = live
  end
  return ns.Training.CraftTrainers(recipeID, seen, live or nil)
end

-- Where and for how much an unlearned recipe can be had:
-- { itemID, options = { {kind, cost, ...} }, best = cheapest option or nil, cost = best cost or nil, text, plain,
--   quest = the first quest of your faction that teaches it (ns.Training.Quest), quests, otherFaction }
-- Kinds: "vendor" (limited = true when the stock is limited), "ah" (rare = seen under the limit), "trainer". `drop` (ns.Drops.Get: no price,
-- so never `best`) says where it drops; a named drop counts as a way to get it (not "other faction only"), a world drop does not.
-- Only sources you can use: vendors, trainers and quest givers of the other faction are left out. `otherFaction` is "Alliance"
-- or "Horde" when the recipe has sources but every one belongs to that faction (and the AH does not have it): such a
-- recipe is not learnable for this character. Without a price anywhere (drops, quests) there is no best: the client's
-- source text says what to do.
function ns.RecipeAcquire(recipeID, recipe)
  local res = { options = {}, text = recipe and recipe.src, plain = recipe and recipe.srcPlain }
  if not res.text and type(recipe) == "table" and recipe.bundled and ns.RecipeSourceText then
    -- bundled recipes were never in a window: ask the client for the source text now
    res.text = ns.RecipeSourceText(recipeID)
    res.plain = res.text and ns.PlainText(res.text) or nil
  end
  local itemID = ns.RecipeItem(recipeID, recipe)
  res.itemID = itemID
  local blocked
  if itemID then
    local v = ns.VendorDB.Get(itemID)
    if v and v.unit and v.unit > 0 then
      res.options[#res.options + 1] = { kind = "vendor", cost = v.unit, limited = v.limited and true or false, info = v }
    elseif not v then
      blocked = ns.VendorDB.OtherFactionOnly(itemID)
    end
    local ah = ns.Prices.AH(itemID)
    if ah and ns.Tradable(itemID) and not (v and v.bound) then
      local seen = ns.Prices.AHSeen(itemID)
      res.options[#res.options + 1] = { kind = "ah", cost = ah, seen = seen,
        rare = seen ~= nil and seen < (ns.db.settings.minSeen or 5) }
    end
  end
  local t, tBlocked = ns.RecipeTrainer(recipeID)
  if t and t.cost then
    res.options[#res.options + 1] = { kind = "trainer", cost = t.cost, name = t.name, npcID = t.npcID, npcs = t.npcs }
  elseif t then
    res.trainer = t -- known trainer, no price
  end
  blocked = blocked or tBlocked
  local qBlocked
  res.quests, qBlocked = ns.Training.RecipeQuests(recipeID)
  res.quest = res.quests[1]
  blocked = blocked or qBlocked
  local dBlocked
  if itemID then res.drop, dBlocked = ns.Drops.Get(itemID) end -- mobs, chests and containers that drop it (Data/Drops.lua), world drops
  blocked = blocked or dBlocked
  for _, o in ipairs(res.options) do
    if not res.best or o.cost < res.best.cost then res.best = o end
  end
  res.cost = res.best and res.best.cost
  local named = res.drop and res.drop.class == "named"
  if blocked and #res.options == 0 and not res.quest and not res.trainer and not named then res.otherFaction = blocked end
  return res
end

-- "Alliance" / "Horde" when this recipe can only be learned through the other faction (every vendor, trainer and quest
-- giver that has it belongs to that faction) and the auction house does not have it either; nil otherwise. Such a recipe
-- is not learnable for this character: the Crafts tab leaves it out, the Leveling tab ranks it last with "<faction> only".
-- The NPC part is static and cached; the auction house is asked every time.
local factionStatic = {} -- [faction][recipeID] = false or the faction that blocks
function ns.ClearFactionCache() factionStatic = {} end
function ns.RecipeFactionOnly(recipeID, recipe)
  local fac = ns.PlayerFaction() or "?"
  local cache = factionStatic[fac]
  if not cache then cache = {}; factionStatic[fac] = cache end
  local c = cache[recipeID]
  if c == false then return nil end -- nothing blocks it: the common case needs nothing else
  if recipe == nil then
    local a = ns.recipeDB and ns.recipeDB.all and ns.recipeDB.all[recipeID]
    recipe = a and { name = a[6] } or nil -- bundled recipes: the English name finds the recipe item when the ID does not
  end
  if c == nil then
    c = false
    local itemID = ns.RecipeItem(recipeID, recipe)
    local usableSource, blocked = false, nil
    if itemID then
      if ns.VendorDB.Get(itemID) then usableSource = true else blocked = ns.VendorDB.OtherFactionOnly(itemID) end
    end
    local t, tBlocked = ns.RecipeTrainer(recipeID)
    if t then usableSource = true else blocked = blocked or tBlocked end
    local qs, qBlocked = ns.Training.RecipeQuests(recipeID)
    if #qs > 0 then usableSource = true else blocked = blocked or qBlocked end
    if itemID then
      local d, dBlocked = ns.Drops.Get(itemID)
      if d and d.class == "named" then usableSource = true else blocked = blocked or dBlocked end
    end
    if blocked and not usableSource then c = blocked end
    cache[recipeID] = c
  end
  if not c then return nil end
  local itemID = ns.RecipeItem(recipeID, recipe)
  if itemID and ns.Prices.AH(itemID) and ns.Tradable(itemID) then return nil end
  return c
end

-- "vendor, limited stock", "auction house, rarely seen", "trainer Name": how the cheapest option is bought; for a drop
-- (acq.drop) "Drop: Mob (Zone, 4%)" or "World drop (mob levels 7-20)".
function ns.DescribeAcquire(opt)
  if not opt then return "no price known" end
  if opt.kind == "drop" then return ns.Drops.Text(opt) or "drop" end
  if opt.kind == "vendor" then return opt.limited and "vendor, limited stock" or "vendor" end
  if opt.kind == "ah" then return opt.rare and "auction house, rarely seen" or "auction house" end
  return "trainer" .. (opt.name and (" " .. opt.name) or "")
end

-- "Bob, Elwynn Forest, ~300 yd" for the nearest of a list of map entries (nil when there is none).
local function nearestText(w)
  if not w then return end
  local place = ns.VendorDB.Place(w, ", ")
  return (w.name or "?") .. (place and (", " .. place) or "")
end

-- The recipe lines of a tooltip, as short as they can be: what it costs and where, then where it drops. `acq` is a
-- ns.RecipeAcquire result, `tt` the tooltip, `profit` (optional) the profit per craft for the "pays off" line.
-- Returns the number of lines added.
function ns.AddAcquireLines(tt, acq, profit)
  local n = 0
  local function line(...) tt:AddLine(...); n = n + 1 end
  local function double(...) tt:AddDoubleLine(...); n = n + 1 end
  if acq.otherFaction then
    line(ns.FactionOnlyText(acq.otherFaction), 1, 0.4, 0.4)
    return n
  end
  local best = acq.best
  if best then
    local how = ns.DescribeAcquire(best)
    if best.kind == "vendor" then
      local at = nearestText(ns.VendorDB.Where(best.info)[1])
      if at then how = how .. ", " .. at end
    elseif best.kind == "trainer" then
      local at = nearestText(best.npcs and ns.Training.Where(best.npcs)[1])
      if at then how = "trainer " .. at end
    elseif best.kind == "ah" then
      local m = ns.Market and acq.itemID and ns.Market.Info(acq.itemID)
      if m and m.listed and m.listed > 0 then how = how .. (", %d listed"):format(m.listed) end
    end
    double("Recipe " .. ns.Money(acq.cost), how, 1, 0.82, 0, 0.7, 0.9, 1)
    local pays = ns.PaysOffAfter(acq.cost, profit)
    if pays then line(("Pays off after %d craft%s."):format(pays, pays == 1 and "" or "s"), 0.4, 1, 0.4) end
  end
  if acq.quest then
    line("Quest: " .. (ns.Training.QuestText(acq.quest, ns.Training.Where(acq.quest.npcs)[1]) or "?"), 1, 0.82, 0, true)
  end
  if not best and not acq.quest and acq.trainer then
    line("Trainer: " .. (nearestText(ns.Training.Where(acq.trainer.npcs)[1]) or "?"), 0.7, 0.9, 1, true)
  end
  -- a drop is only worth a line when nothing surer (vendor, trainer, quest) teaches the recipe
  if acq.drop and not acq.quest and not (best and best.kind ~= "ah") then
    for _, text in ipairs(ns.Drops.Lines(acq.drop)) do line(text, 1, 0.82, 0, true) end
    if not best then
      local ah = ns.Drops.AHText(acq.itemID)
      if ah then line(ah, 0.7, 0.7, 0.7) end
    end
  end
  if n == 0 then
    local plain = acq.plain and acq.plain ~= "" and (acq.plain:gsub("\n", ", ")) or nil
    line("Recipe: " .. (plain or "no source known"), 0.7, 0.7, 0.7, true)
  end
  return n
end

-- Crafts needed before the recipe has paid for itself, or nil when the craft makes no profit or the cost is unknown.
function ns.PaysOffAfter(cost, profitPerCraft)
  if not (cost and cost > 0 and profitPerCraft and profitPerCraft > 0) then return end
  return math.ceil(cost / profitPerCraft - 1e-9)
end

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

-- Splits a shopping list into the order you would do it in:
--   { kind = "ah",     title, cost, items = mats }      buy at the auction house
--   { kind = "vendor", title, zone, where, cost, items } one group per vendor (where = pin target)
--   { kind = "craft",  title, items = steps }           sub-crafts, deepest first (ingredients before products)
--   { kind = "owned",  title, items = mats }            already in bags and bank
local function vendorKey(w) return tostring(w.npcID or w.name or "?") .. "|" .. tostring(w.zone) end
ns.VendorKey = vendorKey

-- Heading of a vendor stop: "Vendor, Zone, ~350 yd" for a specific vendor; "Any Trade Supplies vendor (nearest: ~200 yd)"
-- for a stop of common items (any such vendor will do, the pin goes to the nearest one).
function ns.StopText(g)
  if g.any then
    local away = ns.VendorDB.Away(g.where)
    return g.title .. (away and (" (nearest: " .. away .. ")") or "")
  end
  local place = ns.VendorDB.Place(g.where, ", ")
  return g.title .. (place and (", " .. place) or "")
end

-- Distance rank of a vendor entry: same continent (by yards), other continent, unknown spot.
local function routeKey(w)
  if w and w.dist then return 0, w.dist end
  if w and w.continentName then return 1, 0 end
  return 2, 0
end

-- Vendors that could sell this material to you: your faction (or neutral), in distance order. Never a vendor of the
-- other faction (ns.VendorDB.Where already leaves them out; this keeps a list built elsewhere honest too).
local function vendorCandidates(m)
  local list = {}
  for _, w in ipairs(m.where or {}) do
    if ns.FactionAllows(w.faction) then list[#list + 1] = w end
  end
  return list
end

-- One stop per vendor: when a vendor sells several of the needed items, they share one group.
-- Greedy cover: the vendor that covers the most items still open wins, ties go to the nearest.
local function mergeVendors(vmats, add)
  local open = {}
  for _, e in ipairs(vmats) do open[#open + 1] = e end
  while #open > 0 do
    local stats, best = {}, nil
    for _, e in ipairs(open) do
      for pos, w in ipairs(e.cands) do
        local key = vendorKey(w)
        local st = stats[key]
        if not st then st = { key = key, w = w, n = 0, pos = pos }; stats[key] = st
        elseif pos < st.pos then st.pos = pos end
        st.n = st.n + 1
      end
    end
    for _, st in pairs(stats) do
      if not best then best = st
      else
        local ra, da = routeKey(st.w)
        local rb, db = routeKey(best.w)
        local better
        if st.n ~= best.n then better = st.n > best.n
        elseif ra ~= rb then better = ra < rb
        elseif da ~= db then better = da < db
        elseif st.pos ~= best.pos then better = st.pos < best.pos
        else better = st.key < best.key end
        if better then best = st end
      end
    end
    if not best then break end
    local rest = {}
    for _, e in ipairs(open) do
      local sells = false
      for _, w in ipairs(e.cands) do if vendorKey(w) == best.key then sells = true; break end end
      if sells then add(best.w, e.m) else rest[#rest + 1] = e end
    end
    open = rest
  end
  for _, e in ipairs(open) do add(nil, e.m) end
end

-- The "Learn first" entry for a craft nobody on your realm has learned: how to get the recipe.
-- { recipe = true, name, itemID, kind = "vendor"|"ah"|"trainer"|"unknown", cost, plain, acq, need, have, buy, done,
--   mat = the vendor purchase when the recipe item comes from a vendor (it joins the vendor stops) }
local function learnEntry(row)
  local r = row.recipe
  if row.kind ~= "craft" or type(r) ~= "table" or row.learned ~= false then return end
  local acq = ns.RecipeAcquire(row.recipeID, r)
  local best = acq.best
  local L = { recipe = true, recipeID = row.recipeID, name = ns.RecipeName(r), itemID = acq.itemID, acq = acq,
              kind = best and best.kind or "unknown", cost = acq.cost, plain = acq.plain, profession = r.profession,
              drop = acq.drop, need = 0, have = 0, buy = 0 }
  -- where to go: the trainer or quest giver of your faction (a click on the line pins it)
  if best and best.kind == "trainer" and best.npcs then
    L.pin = ns.Training.Where(best.npcs)[1]
  elseif not best then
    if acq.quest then
      L.kind, L.quest = "quest", acq.quest
      L.pin = ns.Training.Where(acq.quest.npcs)[1]
    elseif acq.trainer then
      L.kind = "trainer"
      L.pin = ns.Training.Where(acq.trainer.npcs)[1]
    elseif acq.drop then
      L.kind = "drop"
      local _, w = ns.Drops.PinSource(acq.drop)
      L.pin = w
    elseif acq.otherFaction then
      L.otherFaction = acq.otherFaction
    end
  end
  if acq.itemID and L.kind == "drop" then
    L.have = ownedCount(acq.itemID) -- a dropped recipe has no price to pay: only whether you already hold it
    L.done = L.have >= 1
  end
  if acq.itemID and (L.kind == "vendor" or L.kind == "ah") then
    L.need, L.have = 1, ownedCount(acq.itemID)
    L.done = L.have >= 1 -- the recipe item is already in your bags: just use it
    L.buy = L.done and 0 or 1
    if L.kind == "vendor" and L.buy > 0 then
      L.mat = { itemID = acq.itemID, need = 1, have = 0, buy = 1, unit = acq.cost, cost = acq.cost, source = "Vendor",
                recipe = true, where = ns.VendorDB.Where(best.info) }
    end
  end
  return L
end

local function buildGroups(mats, steps, learns)
  local ah, vendors, order, unknown, owned = { kind = "ah", title = "Auction house", cost = 0, items = {} }, {}, {}, nil, {}
  local vmats, commons = {}, {} -- common items (many vendors sell them) are placed after the specific stops
  for _, learn in ipairs(learns or {}) do
    if learn.mat then vmats[#vmats + 1] = { m = learn.mat, cands = vendorCandidates(learn.mat) } end
  end
  for _, m in ipairs(mats) do
    if m.buy <= 0 then
      if m.need > 0 then owned[#owned + 1] = m end
    elseif m.source == "Vendor" then
      local e = { m = m, cands = vendorCandidates(m) }
      if m.common then commons[#commons + 1] = e else vmats[#vmats + 1] = e end
    else
      ah.items[#ah.items + 1] = m
      ah.cost = ah.cost + m.cost
    end
  end
  table.sort(ah.items, function(a, b)
    if a.cost ~= b.cost then return a.cost > b.cost end
    return a.itemID < b.itemID
  end)
  local function addTo(g, m)
    g.items[#g.items + 1] = m
    g.cost = g.cost + m.cost
  end
  mergeVendors(vmats, function(w, m)
    local g
    if w then
      local key = vendorKey(w)
      g = vendors[key]
      if not g then
        g = { kind = "vendor", title = w.name or "Vendor", zone = w.zone, where = w, cost = 0, items = {} }
        vendors[key] = g
        order[#order + 1] = g
      end
    else
      unknown = unknown or { kind = "vendor", title = "Vendor (location unknown)", cost = 0, items = {} }
      g = unknown
    end
    addTo(g, m)
  end)
  -- Common items: no vendor is forced. One that a planned stop also sells joins that stop (the nearest such
  -- stop); the others are grouped as "Any <kind> vendor" with the pin on the nearest seller.
  local leftovers = {}
  for _, e in ipairs(commons) do
    local sellers, stop = {}, nil
    for _, id in ipairs(e.m.common.sellers) do sellers[id] = true end
    for _, g in ipairs(order) do
      if g.where and g.where.npcID and sellers[g.where.npcID] then
        if not stop then stop = g
        else
          local ra, da = routeKey(g.where)
          local rb, db = routeKey(stop.where)
          if ra < rb or (ra == rb and da < db) then stop = g end
        end
      end
    end
    if stop then addTo(stop, e.m) else leftovers[#leftovers + 1] = e end
  end
  local anyOrder = {}
  mergeVendors(leftovers, function(w, m)
    local g
    if w then
      local key = "any|" .. vendorKey(w)
      g = vendors[key]
      if not g then
        g = { kind = "vendor", any = true, title = "Any vendor", zone = w.zone, where = w, cost = 0, items = {} }
        vendors[key] = g
        order[#order + 1] = g
        anyOrder[#anyOrder + 1] = g
      end
    else
      unknown = unknown or { kind = "vendor", title = "Vendor (location unknown)", cost = 0, items = {} }
      g = unknown
    end
    addTo(g, m)
  end)
  for _, g in ipairs(anyOrder) do -- named after the dearest item's kind of vendor
    local top
    for _, m in ipairs(g.items) do if not top or m.cost > top.cost then top = m end end
    if top and top.common.kind then g.title = "Any " .. top.common.label end
  end
  -- Route: nearest first on your continent, then other continents, then vendors with no known spot.
  local function route(g) return routeKey(g.where) end
  table.sort(order, function(a, b)
    local ra, da = route(a)
    local rb, db = route(b)
    if ra ~= rb then return ra < rb end
    if da ~= db then return da < db end
    if a.cost ~= b.cost then return a.cost > b.cost end
    return a.title < b.title
  end)
  if unknown then order[#order + 1] = unknown end

  local groups = {}
  if learns and #learns > 0 then groups[1] = { kind = "learn", title = "Learn first", items = learns } end
  if #ah.items > 0 then groups[#groups + 1] = ah end
  for _, g in ipairs(order) do groups[#groups + 1] = g end
  if #steps > 0 then
    local craft = {}
    for _, s in ipairs(steps) do
      if s.batches > 0 then
        craft[#craft + 1] = s
      elseif s.need > 0 then
        owned[#owned + 1] = { itemID = s.itemID, need = s.need, have = s.have, buy = 0, cost = 0 } -- made items you already own
      end
    end
    table.sort(craft, function(a, b)
      if a.depth ~= b.depth then return a.depth > b.depth end
      return a.itemID < b.itemID
    end)
    if #craft > 0 then groups[#groups + 1] = { kind = "craft", title = "Craft first", items = craft } end
  end
  if #owned > 0 then groups[#groups + 1] = { kind = "owned", title = "Already in your bags", items = owned } end
  return groups
end

-- Shopping list for `crafts` crafts of a ranked craft row (the same cheapest-source tree).
-- Returns { crafts, makes, mats, steps, buyCost, totalCost, revenue, profit }:
--   buyCost   what you still have to buy
--   totalCost every material at market price, including what you already own
--   profit    revenue minus totalCost (owned materials are not free)
function ns.ShoppingList(row, crafts)
  crafts = math.max(1, math.floor(crafts or 1))
  local mats, steps = expandTree(row.cost.parts, crafts, ownedCount)
  local allMats = expandTree(row.cost.parts, crafts, function() return 0 end)
  local buyCost, totalCost = 0, 0
  for _, m in ipairs(mats) do
    buyCost = buyCost + m.cost
    if m.source == "Vendor" then
      local info = ns.VendorDB.Get(m.itemID)
      m.common = ns.VendorDB.Common(m.itemID, info)
      if m.common then m.where = ns.VendorDB.CommonWhere(m.common) else m.where = info and ns.VendorDB.Where(info) or {} end
    end
  end
  for _, m in ipairs(allMats) do totalCost = totalCost + m.cost end
  local revenue = row.net * crafts
  -- A leveling plan (ns.PlanRow) can need several recipes: row.learnRows lists the unlearned ones.
  local learns = {}
  for _, lr in ipairs(row.learnRows or { row }) do
    local L = learnEntry(lr)
    if L then learns[#learns + 1] = L end
  end
  local learn = learns[1]
  -- The recipe is a one-time cost: reported next to the totals, never part of the profit.
  local recipeCost
  for _, L in ipairs(learns) do
    if not L.done and L.cost then recipeCost = (recipeCost or 0) + L.cost end
  end
  local planned = row.yield * crafts
  return { row = row, crafts = crafts, makes = planned, mats = mats, steps = steps, learn = learn, learns = learns,
           marketInfo = (not row.plan and ns.Market) and ns.Market.Info(row.itemID) or nil,
           groups = buildGroups(mats, steps, learns), buyCost = buyCost, totalCost = totalCost, revenue = revenue, profit = revenue - totalCost,
           recipeCost = recipeCost, payoff = not row.plan and ns.PaysOffAfter(recipeCost, row.profit) or nil }
end

-- "3h 20m", "2d 4h", "5m", "under 1m".
function ns.FormatDuration(sec)
  sec = math.max(0, math.floor(sec))
  local d, h, m = math.floor(sec / 86400), math.floor(sec % 86400 / 3600), math.floor(sec % 3600 / 60)
  if d > 0 then return ("%dd %dh"):format(d, h) end
  if h > 0 then return ("%dh %dm"):format(h, m) end
  if m > 0 then return ("%dm"):format(m) end
  return "under 1m"
end

-- "just now", "5 minutes ago", "3 days ago".
function ns.FormatAge(sec)
  sec = math.max(0, math.floor(sec))
  local function n(v, unit) return ("%d %s%s ago"):format(v, unit, v == 1 and "" or "s") end
  if sec < 60 then return "just now" end
  if sec < 3600 then return n(math.floor(sec / 60), "minute") end
  if sec < 86400 then return n(math.floor(sec / 3600), "hour") end
  return n(math.floor(sec / 86400), "day")
end

-- Cooldown state of a recipe record: "none", "unknown" (cooldown craft, state not known), "ready" or "wait", seconds left.
function ns.CooldownState(cd)
  if not cd then return "none" end
  if cd.guess then return "unknown" end
  local left = (cd.ready or 0) - ns.Now()
  if left > 0 then return "wait", left end
  return "ready", 0
end

-- Whole numbers plain, fractions with two decimals.
function ns.FormatCount(n)
  if type(n) ~= "number" or n ~= n or n == math.huge or n == -math.huge then return "?" end
  if math.abs(n - math.floor(n)) < 0.001 then return tostring(math.floor(n)) end
  return ("%.2f"):format(n)
end

-- Item link for chat when the client knows the item, else the plain name.
local function chatItem(itemID)
  local ok, _, link = pcall(C_Item.GetItemInfo, itemID)
  if ok and type(link) == "string" and link ~= "" then return link end
  return ns.ItemName(itemID)
end
ns.ChatItem = chatItem

-- Print to chat: about five lines. Summary, auction house, one line per vendor stop (three at most), the
-- crafts to make first and, only when the craft is not learned, the recipe.
local MAX_STOPS, MAX_AH_ITEMS = 3, 6
function ns.PrintShoppingList(list)
  if list.row.plan then
    ns.Print(("%s: buy %s, sells %s, profit %s"):format(list.row.planTitle or "Leveling plan", ns.Money(list.buyCost), ns.Money(list.revenue), ns.SignedMoney(list.profit)))
  else
    ns.Print(("%sx %s: buy %s, sells %s, profit %s"):format(ns.FormatCount(list.makes), chatItem(list.row.itemID),
      ns.Money(list.buyCost), ns.Money(list.revenue), ns.SignedMoney(list.profit)))
  end
  local stops, crafts, learns = {}, nil, nil
  for _, g in ipairs(list.groups) do
    if g.kind == "ah" then
      local parts, extra = {}, 0
      for _, m in ipairs(g.items) do
        if m.buy > 0 and not m.done then
          if #parts < MAX_AH_ITEMS then
            parts[#parts + 1] = ("%s %s %s"):format(ns.FormatCount(m.buy), chatItem(m.itemID), ns.Money(m.cost))
          else
            extra = extra + 1
          end
        end
      end
      if #parts > 0 then ns.Print("AH: " .. table.concat(parts, ", ") .. (extra > 0 and (" +" .. extra .. " more") or "")) end
    elseif g.kind == "vendor" then
      stops[#stops + 1] = g
    elseif g.kind == "craft" then
      crafts = g
    elseif g.kind == "learn" then
      learns = g.items
    end
  end
  for i, g in ipairs(stops) do
    if i > MAX_STOPS then
      ns.Print(("+%d more stop%s"):format(#stops - MAX_STOPS, #stops - MAX_STOPS == 1 and "" or "s"))
      break
    end
    local parts = {}
    for _, m in ipairs(g.items) do
      if not m.recipe then
        parts[#parts + 1] = ("%s %s %s"):format(ns.FormatCount(m.buy), chatItem(m.itemID), ns.Money(m.cost))
      end
    end
    if #parts > 0 then
      local at
      if g.any then at = ns.StopText(g) else at = "Vendor " .. g.title .. (g.zone and (" (" .. g.zone .. ")") or "") end
      ns.Print(("%s: %s"):format(at, table.concat(parts, ", ")))
    end
  end
  if crafts then
    local parts = {}
    for _, st in ipairs(crafts.items) do
      local name = st.recipe and ns.RecipeName(st.recipe) or ns.ItemName(st.itemID)
      local who = (not st.mine and st.crafters and st.crafters[1]) and (" (" .. st.crafters[1] .. ")") or ""
      parts[#parts + 1] = ("%sx %s%s"):format(ns.FormatCount(st.batches), name, who)
    end
    ns.Print("Craft first: " .. table.concat(parts, ", "))
  end
  for i, learn in ipairs(learns or {}) do
    if i > 3 then ns.Print(("+%d more recipe%s"):format(#learns - 3, #learns - 3 == 1 and "" or "s")); break end
    if not learn.done then
      ns.Print(("Learn: %s, %s%s"):format(learn.name, learn.cost and (ns.Money(learn.cost) .. " ") or "", ns.LearnHow(learn)))
    end
  end
end

-- How a "Learn first" recipe is had, in a few words: "AH", "vendor Bob", "trainer Bob", "quest Title", "Drop: Mob (Zone, 4%)",
-- "World drop (mob levels 7-20)", "Alliance only". A recipe bought at the AH that also drops says where ("AH; Drop: ...").
function ns.LearnHow(learn)
  local how
  if learn.kind == "vendor" then
    local w = learn.mat and learn.mat.where and learn.mat.where[1]
    how = "vendor " .. (w and w.name or "?")
  elseif learn.kind == "ah" then
    how = "AH"
    if learn.drop then how = how .. "; " .. ns.Drops.Text(learn.drop) end
  elseif learn.kind == "trainer" then how = "trainer" .. ((learn.pin and learn.pin.name) and (" " .. learn.pin.name) or "")
  elseif learn.kind == "quest" then how = "quest " .. ((learn.quest and learn.quest.title) or "?")
  elseif learn.kind == "drop" then how = ns.Drops.Text(learn.drop) or "drop"
  elseif learn.otherFaction then how = ns.FactionOnlyText(learn.otherFaction)
  else how = (learn.plain or ""):match("^[^\n]+") or "source unknown" end
  return how
end

-- Short buying advice for a flip row: the stock when you saw it, else half the sightings (at most 20).
function ns.BuyHint(row)
  local v = row.vendor
  if v and v.limited and v.stock then
    if v.stock <= 0 then return "Sold out when you last visited." end
    return ("Suggested: all %d in stock (your last visit)."):format(v.stock)
  end
  if row.seen then
    return ("Suggested: up to %d (seen %dx)."):format(math.max(1, math.min(20, math.floor(row.seen / 2))), row.seen)
  end
  return "Suggested: buy a few and test."
end

-- Bound items can't go on the AH.
function ns.Tradable(itemID)
  local bind = select(14, C_Item.GetItemInfo(itemID))
  return bind ~= 1 and bind ~= 4 -- 1 = bind on pickup, 4 = quest item
end

-- AH economics of buying an item from a vendor (`v` from ns.VendorDB.Get) and selling it on the AH:
-- returns ah price, net after the AH cut, profit per item, seen count (nil when unknown), or nothing.
function ns.FlipEconomics(itemID, v)
  local ah = v and v.unit and v.unit > 0 and not v.bound and ns.Prices.AH(itemID)
  if not (ah and ns.Tradable(itemID)) then return end
  local net = ah * (1 - ns.AH_CUT)
  return ah, net, net - v.unit, ns.Prices.AHSeen(itemID)
end

-- The vendors of a flip that pass the continent filter of the Vendor flips tab. (The other faction's vendors are
-- never in the list: ns.VendorDB.Where drops them.)
local function filterWhere(where, s)
  if not s.flipContinent then return where end
  local out = {}
  for _, w in ipairs(where) do
    if w.sameContinent ~= false then out[#out + 1] = w end
  end
  return out
end

-- Vendor items that sell for more on the AH than they cost at the vendor.
-- `only` limits the list to these itemIDs (e.g. the merchant that is open right now); the tab filters
-- (continent, min profit, min listed) do not apply then, you are standing at the vendor.
-- Returns rows, skipped (no AH price), hidden (rarely seen) and `cut`, how many the tab filters removed:
-- { away = another continent, profit = under Min profit, listed = under Min listed }.
function ns.RankFlips(only, keepPrices)
  if not keepPrices then ns.Prices.ClearCache() end
  local s = ns.db.settings
  local rows, skipped, hidden = {}, 0, 0
  local cut = { away = 0, profit = 0, listed = 0 }
  local skippedIDs, temp = {}, ns.tempShow or {}
  local minProfit, minListed = s.flipMinProfit or 0, s.flipMinListed or 0
  for _, itemID in ipairs(only or ns.VendorDB.AllItems()) do
    local v = ns.VendorDB.Get(itemID)
    local ah, net, profit, seen = ns.FlipEconomics(itemID, v)
    if ah then
      local wanted = not s.onlyProfitable or profit > 0 or only
      local rare = wanted and tooRare(seen)
      if rare then hidden = hidden + 1 end
      if wanted and (not rare or temp.rare) then
        local common = ns.VendorDB.Common(itemID, v) -- named by its kind of vendor, not by one vendor
        local all = common and ns.VendorDB.CommonWhere(common) or ns.VendorDB.Where(v)
        local where = only and all or filterWhere(all, s)
        local lowProfit = not only and minProfit > 0 and profit < minProfit
        local show = true
        if #where == 0 and #all > 0 then
          cut.away = cut.away + 1
          if temp.away then where = all else show = false end
        elseif lowProfit then
          cut.profit = cut.profit + 1
          show = temp.profit and true or false
        end
        if show then
          local near = where[1]
          local row = {
            kind = "flip", itemID = itemID, vendor = v, where = where, near = near, common = common,
            vendorLabel = common and common.label or nil,
            col3 = common and common.label or (near and near.name) or "?", costTotal = v.unit, seen = seen,
            net = net, via = "AH", profit = profit, margin = profit / v.unit, yield = 1,
            risky = riskyRatio(itemID, ah, seen),
            dist = near and near.dist,
          }
          if v.limited then row.stockSort = v.stock else row.stockSort = math.huge end
          if ns.Market then ns.Market.Annotate(row) end
          if not only and minListed > 0 and row.listed ~= nil and row.listed < minListed then
            cut.listed = cut.listed + 1 -- rows without listing data stay
            if temp.listed then rows[#rows + 1] = row end
          else
            rows[#rows + 1] = row
          end
        end
      end
    elseif v then
      skipped = skipped + 1
      if not only then skippedIDs[#skippedIDs + 1] = itemID end
    end
  end
  ns.SortRows(rows, true)
  if not only then ns.flipSkipped = skippedIDs end
  return rows, skipped, hidden, cut
end

-- The vendor items of the last Vendor flips ranking that have no AH price: up to `limit` lines { name, why }, and the total.
function ns.SkippedFlips(limit)
  local ids, out = ns.flipSkipped or {}, {}
  for i = 1, math.min(limit or 10, #ids) do
    out[#out + 1] = { name = ns.ItemName(ids[i]), why = "no AH price", itemID = ids[i] }
  end
  return out, #ids
end

-- Chat note at login: the best cooldown craft of this character that is ready and profitable.
function ns.AnnounceCooldowns()
  local rows = ns.Rank() -- also warms the ranking the item tooltip reads
  if not ns.db.settings.cooldownNote then return end
  local best
  for _, row in ipairs(rows) do
    if row.mine and row.profit > 0 and ns.CooldownState(row.cd) == "ready"
      and not (ns.cooldownDB and ns.cooldownDB.entries[row.recipeID]) -- those are read by the Cooldowns tab below
      and (not best or row.profit > best.profit) then best = row end
  end
  local cdBest = ns.Cooldowns and ns.Cooldowns.BestReady()
  if cdBest and (not best or cdBest.profit > best.profit) then
    best = { itemID = cdBest.entry.out, profit = cdBest.profit, recipe = { name = cdBest.entry.name } }
  end
  if not best then return end
  local link = select(2, C_Item.GetItemInfo(best.itemID)) or ns.ItemName(best.itemID)
  ns.Print(("Cooldown ready: %s (%s), +%s profit per craft. /crank"):format(link, best.recipe.name or "?", ns.Money(best.profit)))
end

-- Chat note when opening a vendor that has profitable flips.
function ns.AnnounceFlips(itemIDs)
  if not ns.db.settings.announceFlips or not itemIDs or #itemIDs == 0 then return end
  local good = {}
  for _, row in ipairs(ns.RankFlips(itemIDs)) do
    if row.profit > 0 then good[#good + 1] = row end
  end
  if #good == 0 then return end
  local best = good[1]
  local link = select(2, C_Item.GetItemInfo(best.itemID)) or ns.ItemName(best.itemID)
  ns.Print(("%d item(s) here sell for more on the AH. Best: %s, +%s each (%d%%). /crank flips"):format(
    #good, link, ns.Money(best.profit), math.floor(best.margin * 100 + 0.5)))
  if ns.RefreshUI then ns.RefreshUI() end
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
