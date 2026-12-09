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
  return { name = ns.RecipeName(e.recipe) or craftName, learned = e.learned, crafters = e.crafters, mine = e.mine,
           profit = row and row.profit or nil }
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
    local where = ns.VendorDB.Where(v)
    local w = where[1]
    info.vendor = { price = v.unit, limited = v.limited, name = w and w.name, zone = w and w.zone }
    -- Flip: sells for more on the AH than the vendor asks.
    local ah, _, profit, seen = ns.FlipEconomics(itemID, v)
    if ah and profit > 0 then info.flip = { profit = profit, seen = seen } end
  end

  if ns.Market then info.market = ns.Market.Summary(itemID) end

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

local function rareNote(seen)
  if seen and seen < (ns.db.settings.minSeen or 5) then return " |cffff8040(rarely seen)|r" end
  return ""
end

-- Up to four compact lines. `tooltip` is the GameTooltip (or ItemRefTooltip).
function ns.AddItemTooltipLines(tooltip, itemID)
  local info = ns.TipInfo(itemID)
  local use = ns.BestUse(itemID)
  if not info and not use then return end
  local head = "|cff33ff99CraftRank|r "
  if use then
    local row = use.row
    local who = (not row.mine and row.crafters[1]) and (" (" .. row.crafters[1] .. ")") or ""
    tooltip:AddLine(("%sBest use: %s%s (+%s)"):format(head, ns.ItemName(row.itemID), who, ns.Money(use.gain)), 0.4, 1, 0.4)
    head = ""
  end
  if not info then return end
  if info.teaches then
    local t = info.teaches
    local right = t.profit and ("profit " .. ns.Money(t.profit) .. " per craft") or "no price yet"
    tooltip:AddDoubleLine(head .. "Teaches: " .. (t.name or "?"), right, GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
    head = ""
    if t.learned == true then
      tooltip:AddLine("Already known by " .. table.concat(t.crafters, ", ") .. ".", 0.4, 1, 0.4)
    elseif t.learned == false then
      tooltip:AddLine("None of your characters knows it yet.", 1, 0.5, 0.25)
    end
  end
  if info.craft then
    local c = info.craft
    local who = c.mine and "craft" or ("craft (" .. (c.crafters[1] or "alt") .. ")")
    tooltip:AddDoubleLine(head .. who, "cost " .. ns.Money(c.cost), GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
    tooltip:AddDoubleLine((c.via == "AH" and "AH after cut" or "Vendor pays") .. rareNote(c.seen),
      ns.Money(c.net) .. "  profit " .. ns.Money(c.profit), GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
    head = ""
  end
  if info.vendor then
    local v = info.vendor
    local where = v.name and (v.name .. (v.zone and (", " .. v.zone) or "")) or "vendor"
    tooltip:AddDoubleLine(head .. "sold by " .. where, ns.Money(v.price) .. (v.limited and " (L)" or ""),
      GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
    head = ""
  end
  if info.market then
    tooltip:AddLine(head .. "Market: " .. info.market, GOLD[1], GOLD[2], GOLD[3])
    head = ""
  end
  if info.flip then
    tooltip:AddDoubleLine("Flip: AH beats vendor" .. rareNote(info.flip.seen), "profit " .. ns.Money(info.flip.profit),
      GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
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
