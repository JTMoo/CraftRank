local _, ns = ...

-- The cell texts and tooltips of the Crafts and Vendor flips rows (moved out of UI.lua in 0.27.0): Seen, Listed, vendor,
-- distance and stock cells, the flip tooltip and the compact craft tooltip. UI.lua takes them from ns.UIRowTips.

local fmtCount = ns.FormatCount

-- "Seen" cell: how often the AH price source saw the item. Unknown (no count) shows a dash.
local function seenText(d)
  if d.seen == nil then return "|cff808080-|r" end
  local color = d.seen < (ns.db.settings.minSeen or 5) and "|cffff8040" or "|cffffffff"
  return color .. fmtCount(d.seen) .. "|r" .. (d.risky and " |cffff9933?|r" or "")
end

-- "Listed" cell: quantity on the AH from the latest scan (or a newer search). "?" without data.
-- A red ! marks a poor own sell-through (under 30% sold of at least 5 sold or expired).
local function listedText(d)
  if not d.listed then return "|cff808080?|r" end
  return fmtCount(d.listed) .. (d.poorSell and " |cffff4040!|r" or "")
end

-- Faction color of a vendor name: blue Alliance, red Horde, white neutral.
local function factionColor(faction)
  return faction == "Alliance" and "|cff4080ff" or (faction == "Horde" and "|cffff4040" or "|cffffffff")
end

-- "Vendor" cell and tooltip name of a flip row: the nearest vendor in its faction color.
local function vendorText(d)
  if d.common then return "|cffd8d8d8" .. d.common.label .. "|r" end -- any such vendor sells it
  local w = d.near
  if not w then return "|cff808080?|r" end
  return factionColor(w.faction) .. (w.name or "?") .. "|r"
end

-- "Distance" cell: "~350 yd" on your continent, the continent elsewhere, else the zone.
local function distanceText(d)
  local w = d.near
  local text = w and (ns.VendorDB.Away(w) or w.zone)
  return text and text or "|cff808080?|r"
end

-- "Stock" cell: unlimited, the count of your last visit, or (L) for limited stock of unknown size.
local function stockText(d)
  local v = d.vendor
  if not (v and v.limited) then return "|cffb0b0b0unlimited|r" end
  if v.stock then return "|cffff8040" .. fmtCount(v.stock) .. " (L)|r" end
  return "|cffff8040(L)|r"
end

-- Grey line naming where the AH price comes from ("Price: CraftRank scan, 2h ago").
local function addPriceSource(itemID)
  local text = ns.Prices.SourceText(itemID)
  if text then GameTooltip:AddLine(text, 0.6, 0.6, 0.6) end
end

local TOP_VENDORS = 3

-- Compact like the craft tooltip: name, buy / AH / profit, listed and seen, the three nearest vendors, advice.
local function showFlipTooltip(row, d)
  GameTooltip:SetOwner(row, "ANCHOR_RIGHT")
  GameTooltip:AddLine(("|c%s%s|r"):format(ns.ItemColor(d.itemID), ns.ItemName(d.itemID)))
  local limited = d.vendor.limited
  GameTooltip:AddDoubleLine(limited and "Buy (limited stock)" or "Buy", ns.Money(d.costTotal), 1, 0.82, 0, 1, 1, 1)
  local ah = "AH (after cut)"
  if d.seen and d.seen < (ns.db.settings.minSeen or 5) then ah = ah .. " |cffff8040rarely seen|r" end
  GameTooltip:AddDoubleLine(ah, ns.Money(d.net), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddDoubleLine("Profit", ns.SignedMoney(d.profit), 1, 0.82, 0, 1, 1, 1)
  if d.risky then
    GameTooltip:AddLine(("Risky price (?): about %dx the vendor price with few sales seen."):format(math.floor(d.risky + 0.5)), 1, 0.6, 0.2, true)
  end
  local seen = d.seen and ("seen " .. fmtCount(d.seen) .. "x") or nil
  if d.market then
    GameTooltip:AddDoubleLine("Listed " .. fmtCount(d.market.listed), seen or "", 1, 0.82, 0, 0.8, 0.8, 0.8)
  else
    GameTooltip:AddDoubleLine("|cffb0b0b0Scan with CraftRank (AH tab)|r", seen or "", 1, 0.82, 0, 0.8, 0.8, 0.8)
  end
  addPriceSource(d.itemID)
  -- vendors, nearest first (the list is already ordered by the vendor data layer)
  if d.common then
    -- a common item is named by its kind of vendor; the nearest vendor's name only shows in the click hint
    GameTooltip:AddLine("  " .. ns.VendorDB.CommonText(d.common, d.near), 1, 1, 1, true)
  else
    for i, w in ipairs(d.where) do
      if i > TOP_VENDORS then
        GameTooltip:AddLine(("  +%d more"):format(#d.where - TOP_VENDORS), 0.6, 0.6, 0.6)
        break
      end
      GameTooltip:AddDoubleLine("  " .. factionColor(w.faction) .. (w.name or "?") .. "|r",
        ns.VendorDB.Place(w, ", ") or "location unknown", 1, 1, 1, 0.7, 0.7, 0.7)
    end
    if #d.where == 0 then GameTooltip:AddLine("  vendor location unknown", 0.7, 0.7, 0.7) end
  end
  GameTooltip:AddLine(ns.BuyHint(d), 1, 1, 0.6, true)
  local hint = #d.where > 1 and "Click: pin a vendor (again: next)" or (#d.where == 1 and "Click: pin the vendor" or "")
  if d.common and d.near then
    hint = ("Click: pin the nearest (%s), again: next"):format(d.near.name or "?")
  end
  hint = (hint ~= "" and (hint .. ". ") or "") .. "Right-click: menu"
  GameTooltip:AddLine(hint, 0.5, 0.5, 0.5, true)
  GameTooltip:Show()
end

-- One compact line about the market: "Listed 240" on the left, your own sales or the guessed rate on the right,
-- and a "Sells: ~4/day, 62% sell-through" line when the scans saw auctions sell or expire.
local function addMarketLine(d)
  local mi = d.market
  if not mi then
    GameTooltip:AddLine("No listing data. Scan with CraftRank (AH tab).", 0.6, 0.6, 0.6)
    return
  end
  local right, poor
  if d.sales then
    right, poor = ("you sold %d/%d"):format(d.sales.sold, d.sales.attempts), d.poorSell
  elseif mi.perDay and not mi.sell then -- with a Sells line below the rate is not said twice
    right = "~" .. ns.Market.Rate(mi.perDay) .. "/day"
  end
  local left = "Listed " .. fmtCount(mi.listed)
  if right then
    if poor then
      GameTooltip:AddDoubleLine(left, right, 1, 0.82, 0, 1, 0.25, 0.25)
    else
      GameTooltip:AddDoubleLine(left, right, 1, 0.82, 0, 1, 1, 1)
    end
  else
    GameTooltip:AddLine(left, 1, 0.82, 0)
  end
  local sells, sellPoor = ns.Market.SellText(mi)
  if sells then
    if sellPoor then GameTooltip:AddLine(sells, 1, 0.25, 0.25) else GameTooltip:AddLine(sells, 1, 0.82, 0) end
  end
end

-- What an unlearned craft needs: the skill and where it stands, then the recipe (price, where, drops: ns.AddAcquireLines).
local function addLearnLines(d)
  local sk = d.skill
  if sk and sk.need then
    local need = (sk.approx and "about " or "") .. sk.need
    if not sk.have then
      GameTooltip:AddLine(("No character has this profession (needs %s %s)."):format(sk.name, need), 1, 0.5, 0.25, true)
    else
      local who = sk.mine and ("you have %d"):format(sk.have) or ("%s has %d"):format(sk.who or "an alt", sk.have)
      if sk.ok then
        GameTooltip:AddLine(("Needs %s %s, %s: learnable now."):format(sk.name, need, who), 0.4, 1, 0.4, true)
      else
        GameTooltip:AddLine(("Needs %s %s, %s."):format(sk.name, need, who), 1, 0.82, 0, true)
      end
    end
  elseif sk and sk.have == nil then
    GameTooltip:AddLine("No character has this profession.", 1, 0.5, 0.25, true)
  end
  ns.AddAcquireLines(GameTooltip, ns.RecipeAcquire(d.recipeID, d.recipe), d.profit)
end

local TOP_MATS = 3

local function showRowTooltip(row)
  local d = row.data
  if not d then return end
  if d.kind == "flip" then return showFlipTooltip(row, d) end
  GameTooltip:SetOwner(row, "ANCHOR_RIGHT")
  -- name (with the yield when it is not 1)
  local name = ns.ItemName(d.recipe.output)
  if d.yield ~= 1 then name = name .. " x" .. fmtCount(d.yield) end
  GameTooltip:AddLine(("|c%s%s|r%s"):format(ns.ItemColor(d.recipe.output), name, d.learned and "" or " |cffff4040(not learned)|r"))
  -- profession and who crafts it
  local who = #d.crafters > 0 and (table.concat(d.crafters, ", ") .. (d.mine and "" or " (alt)")) or "not learned"
  GameTooltip:AddDoubleLine(d.profession or "?", who, 0.8, 0.8, 0.8, 0.7, 0.9, 1)
  local state, left = ns.CooldownState(d.cd)
  if state == "ready" then
    GameTooltip:AddDoubleLine("Cooldown", "ready", 1, 0.82, 0, 0.25, 1, 0.25)
  elseif state == "wait" then
    GameTooltip:AddDoubleLine("Cooldown", "ready in " .. ns.FormatDuration(left), 1, 0.82, 0, 1, 0.5, 0.25)
  elseif state == "unknown" then
    GameTooltip:AddDoubleLine("Cooldown", "open the profession to read it", 1, 0.82, 0, 0.7, 0.7, 0.7)
  end
  if not d.learned then addLearnLines(d) end
  -- cost, sells, profit
  GameTooltip:AddDoubleLine("Cost", ns.Money(d.cost.total), 1, 0.82, 0, 1, 1, 1)
  local sells = d.via == "AH" and "Sells (after cut)" or "Sells to vendor"
  if d.via == "AH" and d.seen and d.seen < (ns.db.settings.minSeen or 5) then sells = sells .. " |cffff8040rarely seen|r" end
  GameTooltip:AddDoubleLine(sells, ns.Money(d.net), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddDoubleLine("Profit", ns.SignedMoney(d.profit), 1, 0.82, 0, 1, 1, 1)
  if d.risky then
    GameTooltip:AddLine(("Risky price (?): about %dx the vendor price with few sales seen."):format(math.floor(d.risky + 0.5)), 1, 0.6, 0.2, true)
  end
  -- the three dearest materials, then how many more
  local mats = {}
  for i, p in ipairs(d.cost.parts) do mats[i] = p end
  table.sort(mats, function(a, b) return a.unit * a.count > b.unit * b.count end)
  for i, p in ipairs(mats) do
    if i > TOP_MATS then
      GameTooltip:AddLine(("  +%d more"):format(#mats - TOP_MATS), 0.6, 0.6, 0.6)
      break
    end
    local color = p.source == "Craft" and "|cff66ccff" or (p.source == "Vendor" and "|cffffd100" or "|cffffffff")
    GameTooltip:AddDoubleLine(("  %s%s x %s|r"):format(color, fmtCount(p.count), ns.ItemName(p.itemID)), ns.Money(p.unit * p.count), 1, 1, 1, 1, 1, 1)
  end
  addMarketLine(d)
  if d.via == "AH" then addPriceSource(d.recipe.output) end
  GameTooltip:AddLine("Click: shopping list. Right-click: menu.", 0.5, 0.5, 0.5)
  GameTooltip:Show()
end

ns.UIRowTips = {
  seenText = seenText, listedText = listedText, factionColor = factionColor, vendorText = vendorText,
  distanceText = distanceText, stockText = stockText, addMarketLine = addMarketLine, showRowTooltip = showRowTooltip,
  TOP_VENDORS = TOP_VENDORS,
}
