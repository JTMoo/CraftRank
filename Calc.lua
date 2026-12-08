local _, ns = ...

local function yieldOf(r)
  return ((r.qtyMin or 1) + (r.qtyMax or 1)) / 2
end

-- One calculation run: indexes learned recipes by output and memoizes item costs.
local function newRun()
  local s = ns.db.settings
  local run = { memo = {}, blocked = 0, byOutput = {}, useSub = s.useSubCrafts, maxDepth = s.maxDepth or 4 }
  for id, r in pairs(ns.CharDB().recipes) do
    if r.learned then
      local list = run.byOutput[r.output] or {}
      list[#list + 1] = id
      run.byOutput[r.output] = list
    end
  end
  return run
end

local resolveItem

-- Cost of crafting one batch of a recipe. Returns a result table or nil, missingItemID.
local function craftCost(run, recipe, depth, visiting)
  local total, parts = 0, {}
  for _, slot in ipairs(recipe.reagents) do
    local best
    for _, itemID in ipairs(slot.items) do
      local res = resolveItem(run, itemID, depth + 1, visiting)
      if res and (not best or res.unit < best.unit) then best = res end
    end
    if not best then return nil, slot.items[1] end
    total = total + best.unit * slot.count
    parts[#parts + 1] = { itemID = best.itemID, count = slot.count, unit = best.unit,
                          source = best.source, sub = best.craft }
  end
  local y = yieldOf(recipe)
  return { total = total, perUnit = total / y, yield = y, parts = parts }
end

-- Cheapest way to get one unit of an item: AH, vendor, or crafting it yourself.
function resolveItem(run, itemID, depth, visiting)
  local m = run.memo[itemID]
  if m ~= nil then return m or nil end

  local blockedBefore = run.blocked
  local best
  local ah = ns.Prices.AH(itemID)
  if ah then best = { itemID = itemID, unit = ah, source = "AH" } end
  local vendor = ns.Prices.Vendor(itemID)
  if vendor and (not best or vendor < best.unit) then
    best = { itemID = itemID, unit = vendor, source = "Vendor" }
  end

  if run.useSub and run.byOutput[itemID] and (depth >= run.maxDepth or visiting[itemID]) then
    -- A craft path exists but is hidden at this point; don't cache answers that depend on it.
    run.blocked = run.blocked + 1
  elseif run.useSub and run.byOutput[itemID] then
    visiting[itemID] = true
    for _, recipeID in ipairs(run.byOutput[itemID]) do
      local c = craftCost(run, ns.CharDB().recipes[recipeID], depth, visiting)
      if c and (not best or c.perUnit < best.unit) then
        c.recipeID = recipeID
        best = { itemID = itemID, unit = c.perUnit, source = "Craft", craft = c }
      end
    end
    visiting[itemID] = nil
  end

  if run.blocked == blockedBefore then run.memo[itemID] = best or false end
  return best
end

-- True when the price source has a seen count below the user's limit (unknown counts never hide).
local function tooRare(seen)
  local s = ns.db.settings
  return s.hideRare and seen ~= nil and seen < (s.minSeen or 5)
end

-- Builds the ranked list. Returns rows, number of recipes skipped for missing prices,
-- number hidden as rarely seen.
function ns.Rank()
  ns.Prices.ClearCache()
  local s = ns.db.settings
  local run = newRun()
  local rows, skipped, hidden = {}, 0, 0

  for recipeID, r in pairs(ns.CharDB().recipes) do
    if r.learned or s.includeUnlearned then
      local cost, missing = craftCost(run, r, 0, { [r.output] = true })
      local y = yieldOf(r)
      local ah = ns.Prices.AH(r.output)
      local vs = ns.Prices.VendorSell(r.output)
      local net, via
      if ah then net, via = ah * (1 - ns.AH_CUT) * y, "AH" end
      if vs and (not net or vs * y > net) then net, via = vs * y, "Vendor" end

      if cost and net and cost.total > 0 then
        local profit = net - cost.total
        local seen = via == "AH" and ns.Prices.AHSeen(r.output) or nil
        if s.onlyProfitable and profit <= 0 then
          -- not shown
        elseif tooRare(seen) then
          hidden = hidden + 1
        else
          cost.recipeID = recipeID
          rows[#rows + 1] = {
            kind = "craft", itemID = r.output, col3 = r.profession, costTotal = cost.total,
            recipeID = recipeID, recipe = r, cost = cost, net = net, via = via, seen = seen,
            profit = profit, margin = profit / cost.total, yield = y,
          }
        end
      else
        skipped = skipped + 1
      end
    end
  end

  local key = s.sortBy == "margin" and "margin" or "profit"
  table.sort(rows, function(a, b) return a[key] > b[key] end)
  return rows, skipped, hidden
end

-- Bound items can't go on the AH.
local function tradable(itemID)
  local bind = select(14, C_Item.GetItemInfo(itemID))
  return bind ~= 1 and bind ~= 4 -- 1 = bind on pickup, 4 = quest item
end

-- Vendor items that sell for more on the AH than they cost at the vendor.
-- `only` limits the list to these itemIDs (e.g. the merchant that is open right now).
function ns.RankFlips(only)
  ns.Prices.ClearCache()
  local s = ns.db.settings
  local rows, skipped, hidden = {}, 0, 0
  for _, itemID in ipairs(only or ns.VendorDB.AllItems()) do
    local v = ns.VendorDB.Get(itemID)
    local ah = v and v.unit > 0 and not v.bound and ns.Prices.AH(itemID)
    if ah and tradable(itemID) then
      local net = ah * (1 - ns.AH_CUT)
      local profit = net - v.unit
      local seen = ns.Prices.AHSeen(itemID)
      local wanted = not s.onlyProfitable or profit > 0 or only
      if wanted and tooRare(seen) then
        hidden = hidden + 1
      elseif wanted then
        local where = ns.VendorDB.Where(v)
        rows[#rows + 1] = {
          kind = "flip", itemID = itemID, vendor = v, where = where,
          col3 = where[1] and where[1].name or "?", costTotal = v.unit, seen = seen,
          net = net, via = "AH", profit = profit, margin = profit / v.unit, yield = 1,
        }
      end
    elseif v then
      skipped = skipped + 1
    end
  end
  local key = s.sortBy == "margin" and "margin" or "profit"
  table.sort(rows, function(a, b) return a[key] > b[key] end)
  return rows, skipped, hidden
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

function ns.Money(copper)
  copper = math.floor((copper or 0) + 0.5)
  local sign = copper < 0 and "|cffff4040-|r" or ""
  return sign .. GetMoneyString(math.abs(copper), true)
end

function ns.ItemName(itemID)
  local name = C_Item.GetItemNameByID(itemID)
  if not name then
    C_Item.RequestLoadItemDataByID(itemID)
    return "item:" .. itemID
  end
  return name
end

function ns.PrintTop(n)
  local rows, skipped = ns.Rank()
  if #rows == 0 then
    ns.Print("Nothing to rank. Open your profession windows and scan the AH with Auctioneer first.")
    return
  end
  for i = 1, math.min(n, #rows) do
    local row = rows[i]
    ns.Print(("%d. %s (%s): %s profit, %d%% margin"):format(
      i, ns.ItemName(row.recipe.output), row.recipe.profession,
      ns.Money(row.profit), math.floor(row.margin * 100 + 0.5)))
  end
  if skipped > 0 then ns.Print(("%d recipes skipped (missing prices)"):format(skipped)) end
end

function ns.PrintFlips(n)
  local rows = ns.RankFlips()
  local shown = 0
  for _, row in ipairs(rows) do
    if row.profit > 0 then
      shown = shown + 1
      local w = row.where[1] or {}
      local loc = w.zone and (w.x and (" (%s %.0f, %.0f)"):format(w.zone, w.x * 100, w.y * 100) or (" (" .. w.zone .. ")")) or ""
      ns.Print(("%d. %s: buy %s at %s%s, +%s each, %d%%%s"):format(
        shown, ns.ItemName(row.itemID), ns.Money(row.costTotal), w.name or "?", loc,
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
