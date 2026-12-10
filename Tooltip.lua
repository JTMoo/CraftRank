local _, ns = ...

-- A short CraftRank block on item tooltips (bags, AH, merchants, links, ...).
-- Hooked with TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, ...), the same
-- hook Blizzard's own UI uses. Results are cached per item; the cache is dropped when recipes,
-- vendors or settings change, and after a while because AH scans send no event.

local TTL = 120 -- seconds
local run, runTime, infos = nil, 0, {}

function ns.InvalidateTipCache()
  run, infos = nil, {}
end

local function ensureRun()
  if run and ns.Clock() - runTime > TTL then ns.InvalidateTipCache() end
  if not run then
    ns.Prices.ClearCache()
    run = ns.NewRun()
    runTime = ns.Clock()
  end
  return run
end

local RECIPE_CLASS = (Enum and Enum.ItemClass and Enum.ItemClass.Recipe) or 9

-- Recipe items (Pattern, Plans, Formula...): which of your stored crafts they teach.
-- By the bundled item list first, else by the craft name after the colon of the item name
-- ("Pattern: Fine Leather Boots"), which works in every language.
local function teachesInfo(r, itemID)
  local ok, _, _, _, _, _, classID = pcall(C_Item.GetItemInfoInstant, itemID)
  if not ok or classID ~= RECIPE_CLASS then return end
  local spell = ns.RecipeSpellOfItem(itemID)
  local craftName
  local extra -- bundled recipe outside the pool
  if spell and not r.pool[spell] then extra = ns.BundledEntry(spell) end
  if not (spell and (r.pool[spell] or extra)) then
    spell = nil
    local name = C_Item.GetItemNameByID(itemID)
    craftName = type(name) == "string" and name:match("^[^:]+:%s*(.+)$") or nil
    if not craftName then return end
    if not r.byName then
      r.byName = {}
      for id, e in pairs(r.pool) do
        local key = e.recipe.name and e.recipe.name:lower()
        if key and (not r.byName[key] or id < r.byName[key]) then r.byName[key] = id end
      end
    end
    spell = r.byName[craftName:lower()]
    if not spell then
      spell = ns.BundledByName(craftName)
      if spell and not r.pool[spell] then extra = ns.BundledEntry(spell) else extra = nil end
      if not extra and not (spell and r.pool[spell]) then spell = nil end
    end
  end
  local e = spell and (r.pool[spell] or extra)
  if not e then return { name = craftName } end -- profession not read yet: only the name is known
  local row = ns.EvalRecipe(r, spell, e)
  local source
  if not e.learned then source = ns.Drops.Text((ns.Drops.Get(itemID))) end -- "Drop: Mob (Zone, 4%)" or "World drop (mob levels 7-20)"
  return { name = ns.RecipeName(e.recipe) or craftName, learned = e.learned, crafters = e.crafters, mine = e.mine,
           profit = row and row.profit or nil, source = source }
end

-- What CraftRank knows about an item: { craft = {...}, vendor = {...}, flip = {...}, teaches = {...} } or false.
local function computeInfo(itemID)
  local r = ensureRun()
  local info = {}
  info.teaches = teachesInfo(r, itemID)

  -- Best learned recipe (any pooled character) that makes it, by profit per item.
  for _, recipeID in ipairs(r.byOutput[itemID] or {}) do
    local row = ns.EvalRecipe(r, recipeID, r.pool[recipeID])
    if row then
      local per = row.profit / row.yield
      if not info.craft or per > info.craft.profit then
        info.craft = { cost = row.costTotal / row.yield, net = row.net / row.yield, profit = per,
                       via = row.via, crafters = row.crafters, mine = row.mine, seen = row.seen }
      end
    end
  end

  -- Vendor price and nearest vendor.
  local v = ns.VendorDB.Get(itemID)
  if v and v.unit and v.unit > 0 then
    local common = ns.VendorDB.Common(itemID, v) -- many vendors sell it: name the kind, not one vendor
    local where = common and ns.VendorDB.CommonWhere(common) or ns.VendorDB.Where(v)
    local w = where[1]
    info.vendor = { price = v.unit, limited = v.limited, name = w and w.name, zone = w and w.zone,
                    common = common and ns.VendorDB.CommonText(common, w) or nil }
    -- Flip: sells for more on the AH than the vendor asks.
    local ah, _, profit, seen = ns.FlipEconomics(itemID, v)
    if ah and profit > 0 then info.flip = { profit = profit, seen = seen } end
  end

  if ns.Market then
    local m = ns.Market.Info(itemID)
    -- "Listed 0" for every item the scan did not see would clutter item tooltips: lists show it, tooltips skip it
    if m and not m.zero then info.market = { listed = m.listed, perDay = m.perDay, sell = m.sell, sales = ns.Market.Sold(itemID) } end
  end

  if info.craft or info.vendor or info.teaches or info.market then return info end
  return false
end

function ns.TipInfo(itemID)
  if run and ns.Clock() - runTime > TTL then ns.InvalidateTipCache() end
  local i = infos[itemID]
  if i == nil then
    i = computeInfo(itemID)
    infos[itemID] = i
  end
  return i
end

-- "Best use" of a material you own: the profitable craft that gains the most from it compared with
-- selling it on the AH. Reads the last ranking (ns.rankRows) and never ranks on hover. The index
-- (material -> crafts using it) is built once per ranking.
local BEST_MAX_AGE = 3600
local useIndex, useRows

local function collect(row, parts, mult, found)
  for _, p in ipairs(parts) do
    local qty = p.count * mult
    if p.sub then
      collect(row, p.sub.parts, qty / p.sub.yield, found)
    else
      local f = found[p.itemID]
      if f then f.qty = f.qty + qty else found[p.itemID] = { row = row, qty = qty, unit = p.unit } end
    end
  end
end

local function buildUseIndex(rows)
  useIndex, useRows = {}, rows
  for _, row in ipairs(rows) do
    if row.kind == "craft" and row.profit > 0 and row.cost then
      local found = {}
      collect(row, row.cost.parts, 1, found)
      for itemID, f in pairs(found) do
        local list = useIndex[itemID]
        if not list then list = {}; useIndex[itemID] = list end
        list[#list + 1] = f
      end
    end
  end
end

-- { row, gain } or nil. gain = profit per craft of using what you own instead of selling it.
function ns.BestUse(itemID)
  local rows = ns.rankRows
  if not rows or ns.Clock() - (ns.rankAt or 0) > BEST_MAX_AGE then return end
  if useRows ~= rows then buildUseIndex(rows) end
  local list = useIndex[itemID]
  if not list or ns.OwnedCount(itemID) <= 0 then return end
  local sell = 0
  local ah = ns.Prices.AH(itemID)
  if ah then sell = ah * (1 - ns.AH_CUT) end
  local vs = ns.Prices.VendorSell(itemID)
  if vs and vs > sell then sell = vs end
  local best
  for _, f in ipairs(list) do
    local gain = f.row.net - (f.row.costTotal - f.qty * f.unit) - f.qty * sell
    if gain > 0 and (not best or gain > best.gain) then best = { row = f.row, gain = gain } end
  end
  return best
end

local GOLD = { 1, 0.82, 0 }
local MAX_LINES = 2 -- CraftRank lines on an item tooltip without Shift

-- "+45s" or, when negative, "-45s" in red.
local function signed(copper)
  copper = tonumber(copper) or 0
  if copper ~= copper then copper = 0 end
  if copper < 0 then return "|cffff4040-" .. ns.Money(-copper) .. "|r" end
  return "+" .. ns.Money(copper)
end
ns.SignedMoney = signed

-- The things worth saying about an item, most important first: each { left, right, red }. The cached
-- part comes from computeInfo, "Best use" depends on what is in your bags right now.
--   1 Craft, 2 Vendor flip, 3 Recipe item (Teaches, then its Source when it drops), 4 Best use, 5 Market (Listed), 6 Sells (sell-through),
--   7 Vendor price and place
local function candidates(info, use)
  local out = {}
  if info then
    if info.craft then
      local c = info.craft
      out[#out + 1] = { c.mine and "Craft" or "Craft (Alt)",
        ("cost %s, profit %s"):format(ns.Money(c.cost), signed(c.profit)) }
    end
    if info.flip then
      out[#out + 1] = { "Vendor flip", ("buy %s, profit %s"):format(ns.Money(info.vendor.price), signed(info.flip.profit)) }
    end
    if info.teaches then
      local t = info.teaches
      local bits = {}
      if t.profit then bits[#bits + 1] = signed(t.profit) .. "/craft" end
      if t.learned == true then
        bits[#bits + 1] = "known by " .. table.concat(t.crafters, ", ")
      elseif t.learned == false then
        bits[#bits + 1] = "not known"
      end
      if #bits == 0 then bits[1] = "no price yet" end
      out[#out + 1] = { "Teaches " .. (t.name or "?"), table.concat(bits, ", ") }
      if t.source then out[#out + 1] = { "Source", t.source } end
    end
  end
  if use then
    out[#out + 1] = { "Best use", ("%s %s"):format(ns.ItemName(use.row.itemID), signed(use.gain)) }
  end
  if info and info.market then
    local m = info.market
    local right, red
    if m.sales then
      right = ("you sold %d/%d"):format(m.sales.sold, m.sales.attempts)
      red = m.sales.attempts >= ns.Market.MIN_ATTEMPTS and m.sales.rate < ns.Market.POOR_RATE
    elseif m.perDay and not m.sell then -- with a Sells line the rate is not said twice
      right = "~" .. ns.Market.Rate(m.perDay) .. "/day"
    end
    out[#out + 1] = { "Listed " .. m.listed, right, red }
    local sells, poor = ns.Market.SellText(m)
    if sells then out[#out + 1] = { sells, nil, poor } end
  end
  if info and info.vendor then
    local v = info.vendor
    local where = v.common or (v.name and (v.name .. (v.zone and (", " .. v.zone) or "")) or nil)
    out[#out + 1] = { "Vendor", ns.Money(v.price) .. (v.limited and " (L)" or "") .. (where and (", " .. where) or "") }
  end
  return out
end

-- The lines to show: at most MAX_LINES by priority (all of them while Shift is held). The vendor price is
-- only worth a line when nothing else applies, so without Shift it is dropped as soon as another candidate exists.
local function pick(list, all)
  if all then return list end
  if #list > 1 and list[#list][1] == "Vendor" then list[#list] = nil end
  local out = {}
  for i = 1, math.min(MAX_LINES, #list) do out[i] = list[i] end
  return out
end
ns.TooltipCandidates = candidates

-- Up to two compact lines (all candidates with Shift). `tooltip` is the GameTooltip (or ItemRefTooltip).
function ns.AddItemTooltipLines(tooltip, itemID)
  local info = ns.TipInfo(itemID)
  local list = candidates(info, ns.BestUse(itemID))
  if #list == 0 then return end
  local shift = IsShiftKeyDown and IsShiftKeyDown()
  local head = "|cff33ff99CraftRank|r "
  for _, l in ipairs(pick(list, shift)) do
    local left = head .. l[1]
    head = ""
    if l[2] then
      if l[3] then
        tooltip:AddDoubleLine(left, l[2], GOLD[1], GOLD[2], GOLD[3], 1, 0.25, 0.25)
      else
        tooltip:AddDoubleLine(left, l[2], GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
      end
    elseif l[3] then
      tooltip:AddLine(left, 1, 0.25, 0.25)
    else
      tooltip:AddLine(left, GOLD[1], GOLD[2], GOLD[3])
    end
  end
end

local onItemTooltip = ns.Safe(function(tooltip, data)
  if not ns.db or not ns.db.settings.tooltipLines then return end
  if tooltip ~= GameTooltip and tooltip ~= ItemRefTooltip then return end
  if InCombatLockdown() then return end
  -- Our own window shows this information already.
  local owner = tooltip.GetOwner and tooltip:GetOwner()
  if owner and owner.craftRankOwned then return end
  local itemID = data and data.id
  if type(itemID) ~= "number" then return end
  ns.AddItemTooltipLines(tooltip, itemID)
end, "item tooltip")

function ns.InitTooltip()
  if ns.tipHooked then return end
  if TooltipDataProcessor and TooltipDataProcessor.AddTooltipPostCall
    and Enum and Enum.TooltipDataType and Enum.TooltipDataType.Item then
    ns.tipHooked = true
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, onItemTooltip)
  end
end
