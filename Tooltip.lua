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

local function now()
  return GetTime and GetTime() or 0
end

local function ensureRun()
  if run and now() - runTime > TTL then ns.InvalidateTipCache() end
  if not run then
    ns.Prices.ClearCache()
    run = ns.NewRun()
    runTime = now()
  end
  return run
end

-- What CraftRank knows about an item: { craft = {...}, vendor = {...}, flip = {...} } or false.
local function computeInfo(itemID)
  local r = ensureRun()
  local info = {}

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
    local ah = not v.bound and ns.Prices.AH(itemID)
    if ah and ns.Tradable(itemID) then
      local profit = ah * (1 - ns.AH_CUT) - v.unit
      if profit > 0 then info.flip = { profit = profit, seen = ns.Prices.AHSeen(itemID) } end
    end
  end

  if info.craft or info.vendor then return info end
  return false
end

function ns.TipInfo(itemID)
  if run and now() - runTime > TTL then ns.InvalidateTipCache() end
  local i = infos[itemID]
  if i == nil then
    i = computeInfo(itemID)
    infos[itemID] = i
  end
  return i
end

local GOLD = { 1, 0.82, 0 }

local function rareNote(seen)
  if seen and seen < (ns.db.settings.minSeen or 5) then return " |cffff8040(rarely seen)|r" end
  return ""
end

-- Up to four compact lines. `tooltip` is the GameTooltip (or ItemRefTooltip).
function ns.AddItemTooltipLines(tooltip, itemID)
  local info = ns.TipInfo(itemID)
  if not info then return end
  local head = "|cff33ff99CraftRank|r "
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
  if info.flip then
    tooltip:AddDoubleLine("Flip: AH beats vendor" .. rareNote(info.flip.seen), "profit " .. ns.Money(info.flip.profit),
      GOLD[1], GOLD[2], GOLD[3], 1, 1, 1)
  end
end

local function onItemTooltip(tooltip, data)
  if not ns.db or not ns.db.settings.tooltipLines then return end
  if tooltip ~= GameTooltip and tooltip ~= ItemRefTooltip then return end
  if InCombatLockdown() then return end
  -- Our own window shows this information already.
  local owner = tooltip.GetOwner and tooltip:GetOwner()
  if owner and owner.craftRankOwned then return end
  local itemID = data and data.id
  if type(itemID) ~= "number" then return end
  local ok, err = pcall(ns.AddItemTooltipLines, tooltip, itemID)
  if not ok then ns.tipError = err end
end

function ns.InitTooltip()
  if ns.tipHooked then return end
  if TooltipDataProcessor and TooltipDataProcessor.AddTooltipPostCall
    and Enum and Enum.TooltipDataType and Enum.TooltipDataType.Item then
    ns.tipHooked = true
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, onItemTooltip)
  end
end
