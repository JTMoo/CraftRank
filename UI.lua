local _, ns = ...

local ROWS, ROW_H = 18, 20
-- Column sets of the two tabs. The window is as wide as the wider set; the Item column of the other
-- set takes the rest (see computeLayouts). A key used by both sets keeps its justification.
local CRAFT_COLS = {
  { key = "rank",   title = "#",          w = 30,  justify = "RIGHT" },
  { key = "item",   title = "Item",       w = 190, justify = "LEFT" },
  { key = "prof",   title = "Profession", w = 110, justify = "LEFT" },
  { key = "cost",   title = "Cost",       w = 84,  justify = "RIGHT" },
  { key = "sell",   title = "Sells for",  w = 84,  justify = "RIGHT" },
  { key = "seen",   title = "Seen",       w = 40,  justify = "RIGHT" },
  { key = "listed", title = "Listed",     w = 70,  justify = "RIGHT" },
  { key = "profit", title = "Profit",     w = 88,  justify = "RIGHT" },
  { key = "margin", title = "Margin",     w = 50,  justify = "RIGHT" },
}
local FLIP_COLS = {
  { key = "rank",   title = "#",          w = 30,  justify = "RIGHT" },
  { key = "item",   title = "Item",       w = 180, justify = "LEFT" },
  { key = "vendor", title = "Vendor",     w = 124, justify = "LEFT" },
  { key = "dist",   title = "Distance",   w = 90,  justify = "LEFT" },
  { key = "cost",   title = "Buy",        w = 78,  justify = "RIGHT" },
  { key = "sell",   title = "AH",         w = 78,  justify = "RIGHT" },
  { key = "profit", title = "Profit",     w = 84,  justify = "RIGHT" },
  { key = "margin", title = "Margin",     w = 50,  justify = "RIGHT" },
  { key = "listed", title = "Listed",     w = 56,  justify = "RIGHT" },
  { key = "stock",  title = "Stock",      w = 64,  justify = "RIGHT" },
}
-- Tooltip words for the header sort hint (the title can be short: "AH").
local HEADER_HINT = { cost = { flips = "vendor price" }, sell = { flips = "AH price after the cut" } }
local layouts, curLayout -- layouts[mode] = { cols = { {key, title, w, x, justify}, ... }, byKey = { [key] = col } }
local TAB_TITLES = { "Crafts", "Vendor flips" }

local function computeLayouts()
  local function sum(cols) local n = 0 for _, c in ipairs(cols) do n = n + c.w end return n end
  local total = math.max(sum(CRAFT_COLS), sum(FLIP_COLS))
  layouts = {}
  for mode, src in pairs({ crafts = CRAFT_COLS, flips = FLIP_COLS }) do
    local extra, x = total - sum(src), 14
    local L = { cols = {}, byKey = {} }
    for i, c in ipairs(src) do
      local col = { key = c.key, title = c.title, justify = c.justify, w = c.w + (c.key == "item" and extra or 0), x = x }
      L.cols[i], L.byKey[c.key] = col, col
      x = x + col.w
    end
    layouts[mode] = L
  end
  return total
end

local frame, rowFrames, data, offset, statusText = nil, {}, {}, 0, nil
local headers, headerButtons, craftOnly, flipOnly, tabs = {}, {}, {}, {}, {}
local STALE = 2 * 86400 -- prices older than this show in orange
local scroll, profDropdown, profNamesKey
local checks = {} -- main window checkboxes, kept in step with the settings
local search = "" -- lowercase text of the search box
local emptyText   -- onboarding checklist shown in the list area while there is nothing to list
local build           -- defined below (the help strip needs it before that)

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
  if ns.AH.IsOpen() then hint = (hint ~= "" and (hint .. ". ") or "") .. "Right-click: search the AH" end
  if hint ~= "" then GameTooltip:AddLine(hint, 0.5, 0.5, 0.5, true) end
  GameTooltip:Show()
end

-- One compact line about the market: "Listed 240" on the left, your own sales or the guessed rate on the right.
local function addMarketLine(d)
  local mi = d.market
  if not mi then
    GameTooltip:AddLine("No listing data. Scan with CraftRank (AH tab).", 0.6, 0.6, 0.6)
    return
  end
  local right, poor
  if d.sales then
    right, poor = ("you sold %d/%d"):format(d.sales.sold, d.sales.attempts), d.poorSell
  elseif mi.perDay then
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
end

-- What an unlearned craft needs, in two lines at most: skill and where it stands, then the recipe cost.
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
  local acq = ns.RecipeAcquire(d.recipeID, d.recipe)
  local where = acq.plain and acq.plain ~= "" and (acq.plain:gsub("\n", ", ")) or nil
  if acq.cost then
    GameTooltip:AddDoubleLine("Recipe " .. ns.Money(acq.cost), where or ns.DescribeAcquire(acq.best), 1, 0.82, 0, 0.7, 0.9, 1)
    local n = ns.PaysOffAfter(acq.cost, d.profit)
    if n then GameTooltip:AddLine(("Pays off after %d craft%s."):format(n, n == 1 and "" or "s"), 0.4, 1, 0.4) end
  else
    GameTooltip:AddLine("Recipe: " .. (where or "no gold price known"), 0.7, 0.7, 0.7, true)
  end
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
  GameTooltip:AddLine("Right-click: shopping list", 0.5, 0.5, 0.5)
  GameTooltip:Show()
end

local function fillCraft(row, d)
  local c = row.cells
  local name = ns.ItemName(d.itemID)
  if d.yield ~= 1 then name = name .. " x" .. fmtCount(d.yield) end
  if d.recipe and not d.learned then
    -- only for professions a character has: green = learnable now, red = not yet
    local sk = d.skill
    if sk and sk.have then name = name .. (sk.ok and " |cff40ff40*|r" or " |cffff4040*|r") end
  end
  if d.cd then name = name .. " |A:worldquest-icon-clock:12:12|a" end
  c.item:SetText("|c" .. ns.ItemColor(d.itemID) .. name .. "|r")
  c.prof:SetText(d.col3)
  c.cost:SetText(ns.Money(d.costTotal))
  c.sell:SetText(ns.Money(d.net) .. (d.via == "Vendor" and " |cffffd100V|r" or ""))
  c.seen:SetText(seenText(d))
  c.listed:SetText(listedText(d))
  c.profit:SetText(ns.Money(d.profit))
  local m = math.floor(d.margin * 100 + 0.5)
  c.margin:SetText((m >= 0 and "|cff40ff40" or "|cffff4040") .. m .. "%|r")
end

local function fillFlip(row, d)
  local c = row.cells
  c.item:SetText("|c" .. ns.ItemColor(d.itemID) .. ns.ItemName(d.itemID) .. "|r")
  c.vendor:SetText(vendorText(d))
  c.dist:SetText(distanceText(d))
  c.cost:SetText(ns.Money(d.costTotal))
  c.sell:SetText(ns.Money(d.net))
  c.profit:SetText(ns.Money(d.profit))
  local m = math.floor(d.margin * 100 + 0.5)
  c.margin:SetText((m >= 0 and "|cff40ff40" or "|cffff4040") .. m .. "%|r")
  c.listed:SetText(listedText(d))
  c.stock:SetText(stockText(d))
end

local function render()
  if not frame then return end
  for i = 1, ROWS do
    local row = rowFrames[i]
    local idx = i + offset
    local d = data[idx]
    row.data = d
    if d then
      row.cells.rank:SetText(idx)
      row.icon:SetTexture(C_Item.GetItemIconByID(d.itemID))
      if d.kind == "flip" then fillFlip(row, d) else fillCraft(row, d) end
      row:Show()
    else
      row:Hide()
    end
  end
end

-- Scrolls so that row `newOffset + 1` is at the top. The scroll bar calls back into render().
local function scrollTo(newOffset)
  newOffset = math.max(0, math.min(newOffset, #data - ROWS))
  if scroll and scroll.ScrollBar then
    offset = newOffset
    scroll.ScrollBar:SetValue(newOffset * ROW_H)
  elseif newOffset ~= offset then
    offset = newOffset
  end
  render()
end

-- Professions found in the stored recipes: sorted list, set, and recipe count per profession.
-- Professions for the dropdown: those of the pooled characters first, then the rest (every profession in
-- the bundled data and every scanned one), each group sorted by name. Returns the names in menu order,
-- a set of them, the recipe count per name, labels ("Tailoring (yours)", "Tailoring (Bob)") and how many
-- names are owned (the first `owned` entries).
local function professionNames()
  local set, per, owner = {}, {}, {}
  for _, e in pairs(ns.PooledRecipes()) do
    local p = e.recipe.profession
    if p then
      set[p] = true
      per[p] = (per[p] or 0) + 1
    end
  end
  -- every bundled profession is offered, whatever the Include unlearned setting says
  for line in pairs(ns.recipeDB and ns.recipeDB.lines or {}) do set[ns.ProfessionName(line)] = true end
  local me = ns.CharKey()
  for _, key in ipairs(ns.PoolKeys()) do
    local cd = ns.db.chars[key]
    for _, p in ipairs(type(cd) == "table" and type(cd.professions) == "table" and cd.professions or {}) do
      if type(p) == "table" and p.name then
        set[p.name] = true
        local o = owner[p.name]
        if not o then o = { who = {} }; owner[p.name] = o end
        if key == me then o.mine = true else o.who[#o.who + 1] = key:match("^([^-]+)") or key end
      end
    end
  end
  local mine, rest, labels = {}, {}, {}
  for name in pairs(set) do
    local o = owner[name]
    if o then
      mine[#mine + 1] = name
      local who = o.mine and "yours" or o.who[1]
      if o.mine and #o.who > 0 then who = "yours, " .. o.who[1] .. (#o.who > 1 and (" +" .. (#o.who - 1)) or "") end
      if not o.mine and #o.who > 1 then who = who .. " +" .. (#o.who - 1) end
      labels[name] = name .. " (" .. who .. ")"
    else
      rest[#rest + 1] = name
      labels[name] = name
    end
  end
  table.sort(mine); table.sort(rest)
  local list = {}
  for _, n in ipairs(mine) do list[#list + 1] = n end
  for _, n in ipairs(rest) do list[#list + 1] = n end
  return list, set, per, labels, #mine
end

local function setProfession(value)
  ns.db.settings.profFilter = value or ""
  scrollTo(0)
  ns.Refilter()
end

-- Rebuilds the profession dropdown when the set of professions changed.
local function updateProfessionList(list, labels, owned)
  local parts = {}
  for i, n in ipairs(list) do parts[i] = labels[n] end
  local key = table.concat(parts, "\1") .. "\2" .. owned
  if key == profNamesKey then return end
  profNamesKey = key
  if profDropdown and profDropdown.SetupMenu then
    profDropdown:SetupMenu(function(_, root)
      local function selected(value) return (ns.db.settings.profFilter or "") == value end
      root:CreateRadio("All professions", selected, setProfession, "")
      for i, name in ipairs(list) do
        if i == owned + 1 and owned > 0 then root:CreateDivider() end
        root:CreateRadio(labels[name], selected, setProfession, name)
      end
    end)
  end
end

local function updateProfessionButton()
  -- Fallback when the dropdown template is missing: a button that cycles through the professions.
  if not frame.profCycle then return end
  local f = ns.db.settings.profFilter
  frame.profCycle:SetText(f ~= "" and f or "All professions")
end

-- Lowercase item names, remembered once known (the search runs over every row on each keystroke).
local nameLower = {}
local function lowerName(itemID)
  local n = nameLower[itemID]
  if n then return n end
  local name = ns.ItemName(itemID)
  if not name then return "" end
  n = name:lower()
  nameLower[itemID] = n
  return n
end

-- Search text and profession filter on top of the ranked rows.
local function applyFilters(rows, flips)
  local pf = ns.db.settings.profFilter or ""
  if (search == "" and (pf == "" or flips)) then return rows end
  local out = {}
  for _, r in ipairs(rows) do
    if (flips or pf == "" or r.profession == pf)
      and (search == "" or lowerName(r.itemID):find(search, 1, true)) then
      out[#out + 1] = r
    end
  end
  return out
end

-- Counts items with an AH price (stops at `limit` when given).
local function countPriced(list, limit)
  local n = 0
  for _, id in ipairs(list) do
    if ns.Prices.AH(id) then
      n = n + 1
      if limit and n >= limit then break end
    end
  end
  return n
end

-- The quick-start checklist: price addon, AH prices, stored recipes. Returns the step lines and
-- whether every step is done. Shared by the empty list and the help strip.
local function checklist(flips)
  local steps, allDone = {}, true
  local function step(done, text)
    steps[#steps + 1] = (done and "|cff40ff40Done|r   " or "|cffffd100To do|r   ") .. text
    if not done then allDone = false end
  end

  local src = ns.Prices.SourceName()
  step(src ~= nil, src and ("Prices from: " .. src)
    or "Scan the AH with CraftRank: open the auction house, click its CraftRank tab, press Scan auction house. (Auctioneer or Auctionator work too.)")

  local items = flips and ns.VendorDB.AllItems() or ns.RecipeItems()
  if #items == 0 then items = ns.VendorDB.AllItems() end
  local recipeBased = not flips and #items > 0 and next(ns.PooledRecipes()) ~= nil
  local priced = src and countPriced(items, recipeBased and nil or 1) or 0
  if priced > 0 then
    step(true, recipeBased and ("AH prices found for %d of %d items your recipes use"):format(priced, #items)
      or "AH prices available")
  else
    step(false, "No AH prices yet. Scan the auction house with CraftRank (its tab at the auction house), then press Refresh.")
  end

  if flips then
    local live = ns.VendorDB.HasLive()
    local n = #items
    step(n > 0, n > 0 and ("Vendor data: %s, %d items"):format(live and "TylesserData (live)" or ("bundled snapshot " .. tostring(ns.vendorDB and ns.vendorDB.built or "")), n)
      or "No vendor data found. Reinstall CraftRank, or visit vendors so it can read their stock.")
  else
    -- recipes your characters know (scanned, or recognised from the spell book), not the bundled unlearned ones
    local per, names = {}, {}
    for _, e in pairs(ns.PooledRecipes()) do
      local p = e.learned and e.recipe.profession
      if p then
        if not per[p] then names[#names + 1] = p end
        per[p] = (per[p] or 0) + 1
      end
    end
    table.sort(names)
    if #names > 0 then
      local bits = {}
      for _, n in ipairs(names) do bits[#bits + 1] = ("%s %d"):format(n, per[n]) end
      step(true, "Recipes stored: " .. table.concat(bits, ", "))
    else
      step(false, "No recipes stored. Open each of your profession windows once.")
    end
  end
  return steps, allDone
end

-- Step checklist for an empty list. Returns the text.
local function onboardingText(flips, raw, skipped, hidden, missing, quiet, cut)
  local steps, allDone = checklist(flips)
  local lines = {}
  if not allDone then lines[#lines + 1] = "|cffffd100Getting started|r" end
  for _, st in ipairs(steps) do lines[#lines + 1] = st end
  if allDone then
    local why
    if raw > 0 then why = "No match. Clear the search or pick All professions."
    elseif skipped > 0 then
      why = ("%d %s skipped because a price is missing. Scan the AH for those items."):format(skipped,
        flips and "items were" or "recipes were")
    elseif (missing or 0) > 0 then
      why = ("No craft can be made from your bags and bank (%d need more materials). Untick Mats in bags to see them."):format(missing)
    elseif hidden > 0 then why = ("%d hidden as rarely seen. Untick Hide rarely seen to show them."):format(hidden)
    elseif cut and cut.away > 0 then
      why = ("%d hidden because their vendors are on the other faction or continent. Untick My faction only or My continent only."):format(cut.away)
    elseif cut and cut.profit > 0 then
      why = ("%d hidden by Min profit (%s). Set it to 0 to show them."):format(cut.profit, ns.MoneyInput(ns.db.settings.flipMinProfit))
    elseif cut and cut.listed > 0 then
      why = ("%d hidden by Min listed (%d). Set it to 0 to show them."):format(cut.listed, ns.db.settings.flipMinListed or 0)
    elseif (quiet or 0) > 0 then why = ("%d hidden by Min listed (%d). Set it to 0 to show them."):format(quiet, ns.db.settings.minListed or 0)
    elseif ns.db.settings.onlyProfitable then why = "Nothing profitable right now. Untick Only profitable to see everything."
    else why = "Nothing to show yet." end
    lines[#lines + 1] = ""
    lines[#lines + 1] = why
  end
  return table.concat(lines, "\n\n")
end

-- Quick-start strip above the window: the checklist with live state plus two tips. Dismissed for good
-- with its button (CraftRankDB.helpDismissed); /crank help brings it back.
local function updateHelpStrip()
  if not (frame and frame.help) then return end
  local show = not ns.db.helpDismissed
  frame.help:SetShown(show)
  if not show then return end
  local steps = checklist(false)
  local note = ns.db.settings.includeUnlearned and ""
    or "\n|cffffd100Tip|r   Tick Include unlearned to rank recipes you could still learn."
  frame.help.text:SetText("|cffffd100Quick start|r\n" .. table.concat(steps, "\n") .. note
    .. "\n|cffb0b0b0Right-click a craft for a shopping list.  Hover items for profit lines.|r")
end

function ns.ShowHelpStrip()
  ns.db.helpDismissed = false
  ns.db.introSeen = true
  if not frame then build() end
  if frame:IsShown() then updateHelpStrip() else frame:Show() end
end

local function sortState(flips)
  local s = ns.db.settings
  if flips then return s.flipSortKey, s.flipSortDesc end
  return s.sortKey, s.sortDesc
end

local function updateHeaders(flips)
  local key, desc = sortState(flips)
  local L = layouts[flips and "flips" or "crafts"]
  for k, b in pairs(headerButtons) do
    local active = L.byKey[k] and key == k
    b.arrow:SetShown(active and true or false)
    b.text:SetTextColor(1, active and 1 or 0.82, active and 1 or 0)
    if active then
      if desc == false then b.arrow:SetTexCoord(0, 1, 1, 0) else b.arrow:SetTexCoord(0, 1, 0, 1) end
    end
  end
end

local cache -- last ranking: { flips, rows, skipped, hidden, cut, sortSig }
local refilter, placeLayout, syncTabs

local function sortSig(flips)
  local key, desc = sortState(flips)
  return tostring(key) .. tostring(desc)
end

local function sortBy(key)
  local s = ns.db.settings
  local flips = s.mode == "flips"
  local cur = sortState(flips)
  local kk, dk = "sortKey", "sortDesc"
  if flips then kk, dk = "flipSortKey", "flipSortDesc" end
  if cur == key then
    s[dk] = not (s[dk] ~= false)
  else
    s[kk] = key
    s[dk] = not ns.SORT_ASC[key]
  end
  scrollTo(0)
  ns.Refilter()
end

-- Marks the selected tab: Blizzard's tab functions with the template, a disabled button without it.
function syncTabs(selected)
  if not tabs[1] then return end
  if tabs[1].panelTab and PanelTemplates_SetTab then
    local ok = pcall(PanelTemplates_SetTab, frame, selected)
    if ok then return end
  end
  for i, t in ipairs(tabs) do
    if i == selected then t:Disable() else t:Enable() end
  end
end

-- The Scan market button follows the auction house window and the scan state.
function ns.MarketChanged()
  local b = frame and frame.scanBtn
  if not b then return end
  local busy = ns.Market.Scanning() or ns.Market.Waiting()
  b:SetText(ns.Market.ButtonText())
  b:SetShown(ns.AH.IsOpen() or busy)
  if busy then b:Disable() else b:Enable() end
end

-- Full refresh: ranks again (fresh prices unless keepPrices), then redraws.
function ns.RefreshUI(keepPrices)
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if not frame or not frame:IsShown() then cache = nil; return end
  keepPrices = keepPrices and ns.Prices.CacheAge() < 60
  local flips = ns.db.settings.mode == "flips"
  local rows, skipped, hidden, missing, quiet, cut
  if flips then rows, skipped, hidden, cut = ns.RankFlips(nil, keepPrices) else rows, skipped, hidden, missing, quiet = ns.Rank(keepPrices) end
  ns.MarketChanged()
  cache = { flips = flips, rows = rows, skipped = skipped, hidden = hidden, missing = missing or 0, quiet = quiet or 0,
            cut = cut, sortSig = sortSig(flips) }
  refilter()
  updateHelpStrip() -- only here: search and sort changes do not need the checklist again
end

-- Display-only changes (search, sorting, profession filter) reuse the cached ranking.
function ns.Refilter()
  if cache and frame and frame:IsShown() and cache.flips == (ns.db.settings.mode == "flips") then
    refilter()
  else
    ns.RefreshUI(true)
  end
end

function refilter()
  local s = ns.db.settings
  for _, cb in ipairs(checks) do cb:SetChecked(s[cb.key] and true or false) end
  local flips, skipped, hidden, missing, quiet = cache.flips, cache.skipped, cache.hidden, cache.missing, cache.quiet or 0
  local cut = cache.cut
  if cache.sortSig ~= sortSig(flips) then
    ns.SortRows(cache.rows, flips)
    cache.sortSig = sortSig(flips)
  end
  if curLayout ~= (flips and "flips" or "crafts") then placeLayout(flips and "flips" or "crafts") end
  local raw = #cache.rows

  local profs, profSet, _, profLabels, profOwned = professionNames()
  if (s.profFilter or "") ~= "" and not profSet[s.profFilter] then s.profFilter = "" end
  updateProfessionList(profs, profLabels, profOwned)
  updateProfessionButton()
  data = applyFilters(cache.rows, flips)

  if frame.rareLabel then
    frame.rareLabel:SetText(("Hide rarely seen (under %d)"):format(s.minSeen or 5))
  end
  -- the boxes follow the settings, but never overwrite what is being typed
  local function sync(box, text) if box and not box:HasFocus() then box:SetText(text) end end
  sync(frame.minListedBox, tostring(s.minListed or 0))
  sync(frame.flipMinListedBox, tostring(s.flipMinListed or 0))
  sync(frame.minProfitBox, ns.MoneyInput(s.flipMinProfit))
  offset = math.max(0, math.min(offset, #data - ROWS))
  if scroll and FauxScrollFrame_Update then
    FauxScrollFrame_Update(scroll, #data, ROWS, ROW_H)
    scroll.ScrollBar:SetValue(offset * ROW_H)
  end
  updateHeaders(flips)
  for _, w in ipairs(craftOnly) do w:SetShown(not flips) end
  for _, w in ipairs(flipOnly) do w:SetShown(flips) end
  syncTabs(flips and 2 or 1)
  render()
  if not flips then ns.UpdateShoppingList(data) end
  if #data == 0 then
    emptyText:SetText(onboardingText(flips, raw, skipped, hidden, missing, quiet, cut))
    emptyText:Show()
    statusText:SetText(flips and "No vendor flips to show." or "No crafts to show.")
    return
  end
  emptyText:Hide()
  local src = ns.Prices.SourceName() or "|cffff4040no prices yet|r"
  local parts = { ("%d %s"):format(#data, flips and "vendor items" or "crafts"), "prices: " .. src }
  local age = ns.Prices.Age()
  if age and ns.Prices.SourceName() then
    local text = ns.FormatAge(age)
    parts[#parts] = parts[#parts] .. ", " .. (age > STALE and ("|cffff9933" .. text .. "|r") or text)
  end
  if skipped > 0 then parts[#parts + 1] = ("%d skipped (no price)"):format(skipped) end
  if hidden > 0 then parts[#parts + 1] = ("%d hidden (rarely seen)"):format(hidden) end
  if quiet > 0 then parts[#parts + 1] = ("%d hidden (under %d listed)"):format(quiet, s.minListed or 0) end
  if cut then
    if cut.away > 0 then parts[#parts + 1] = ("%d hidden (other faction or continent)"):format(cut.away) end
    if cut.profit > 0 then parts[#parts + 1] = ("%d hidden (under %s profit)"):format(cut.profit, ns.MoneyInput(s.flipMinProfit)) end
    if cut.listed > 0 then parts[#parts + 1] = ("%d hidden (under %d listed)"):format(cut.listed, s.flipMinListed or 0) end
  end
  if (not flips and (s.minListed or 0) > 0) or (flips and (s.flipMinListed or 0) > 0) then
    local unknown = 0
    for _, r in ipairs(data) do if r.listed == nil then unknown = unknown + 1 end end
    if unknown > 0 then parts[#parts + 1] = ("%d without listing data: Scan with CraftRank (AH tab)"):format(unknown) end
  end
  do
    local st = ns.Market.Stats()
    parts[#parts + 1] = st.last and ("market scan " .. ns.FormatAge(ns.Now() - st.last)) or "no scan yet (CraftRank tab at the AH)"
  end
  if missing > 0 then parts[#parts + 1] = ("%d need more materials"):format(missing) end
  if ns.lastScan and not flips then parts[#parts + 1] = "last scan " .. ns.lastScan end
  if flips then
    parts[#parts + 1] = "vendor data " .. (ns.VendorDB.HasLive() and "TylesserData (live)" or (ns.vendorDB.built or "bundled"))
  end
  statusText:SetText(table.concat(parts, "  |  "))
end

local function makeCheck(parent, label, key, x, y)
  local cb = CreateFrame("CheckButton", nil, parent, "UICheckButtonTemplate")
  cb:SetSize(24, 24)
  cb:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y or -28)
  local fs = cb:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  fs:SetPoint("LEFT", cb, "RIGHT", 2, 0)
  fs:SetText(label)
  cb.label = fs
  cb:SetChecked(ns.db.settings[key])
  cb.key = key
  checks[#checks + 1] = cb
  ns.OnScript(cb, "OnClick", function(self)
    ns.db.settings[key] = self:GetChecked() and true or false
    ns.SettingsChanged()
  end)
  return cb
end

-- Search box (Blizzard's SearchBoxTemplate) and profession dropdown (WowStyle1DropdownTemplate).
local function buildFilters()
  local box = CreateFrame("EditBox", nil, frame, "SearchBoxTemplate")
  box:SetSize(170, 20)
  box:SetPoint("TOPLEFT", 18, -56)
  ns.OnHook(box, "OnTextChanged", function(self)
    local text = (self:GetText() or ""):lower()
    if text == search then return end
    search = text
    scrollTo(0)
    ns.Refilter()
  end)
  if box.Instructions then box.Instructions:SetText("Search item") end
  frame.searchBox = box

  local ok, dd = pcall(CreateFrame, "DropdownButton", nil, frame, "WowStyle1DropdownTemplate")
  if ok and dd and dd.SetupMenu then
    dd:SetWidth(170)
    dd:SetPoint("TOPLEFT", 200, -54)
    profDropdown = dd
    frame.profDropdown = dd
    craftOnly[#craftOnly + 1] = dd
  else
    -- Fallback: a button that cycles through the professions.
    local b = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
    b:SetSize(170, 22)
    b:SetPoint("TOPLEFT", 200, -54)
    ns.OnScript(b, "OnClick", function()
      local list = professionNames()
      local cur, nextName = ns.db.settings.profFilter or "", ""
      if cur == "" then nextName = list[1] or ""
      else
        for i, n in ipairs(list) do if n == cur then nextName = list[i + 1] or "" end end
      end
      setProfession(nextName)
    end)
    frame.profCycle = b
    craftOnly[#craftOnly + 1] = b
  end
end

-- Header cells of both tabs (one per key; placeLayout shows and moves the ones a tab uses).
local headerObjs = {}
local function buildHeaders()
  local made = {}
  for _, set in ipairs({ CRAFT_COLS, FLIP_COLS }) do
    for _, c in ipairs(set) do
      if not made[c.key] then
        made[c.key] = true
        if c.key == "rank" then
          local h = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
          h:SetJustifyH(c.justify)
          h:SetText(c.title)
          headerObjs.rank = h
        else
          local b = CreateFrame("Button", nil, frame)
          b:SetHeight(16)
          local hl = b:CreateTexture(nil, "HIGHLIGHT")
          hl:SetAllPoints()
          hl:SetColorTexture(1, 1, 1, 0.08)
          local text = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
          local arrow = b:CreateTexture(nil, "OVERLAY")
          arrow:SetSize(9, 9)
          if arrow.SetAtlas then pcall(arrow.SetAtlas, arrow, "auctionhouse-ui-sortarrow") end
          if c.justify == "RIGHT" then
            text:SetPoint("RIGHT", b, "RIGHT", 0, 0)
            arrow:SetPoint("RIGHT", text, "LEFT", -2, 0)
          else
            text:SetPoint("LEFT", b, "LEFT", 0, 0)
            arrow:SetPoint("LEFT", text, "RIGHT", 2, 0)
          end
          text:SetText(c.title)
          b.text, b.arrow = text, arrow
          ns.OnScript(b, "OnClick", function() sortBy(c.key) end)
          ns.OnScript(b, "OnEnter", function(self)
            local col = layouts[curLayout or "crafts"].byKey[c.key]
            local hint = HEADER_HINT[c.key] and HEADER_HINT[c.key][curLayout or "crafts"] or (col and col.title:lower()) or c.key
            GameTooltip:SetOwner(self, "ANCHOR_TOP")
            GameTooltip:AddLine("Click to sort by " .. hint .. ", click again to reverse.")
            GameTooltip:Show()
          end)
          ns.OnScript(b, "OnLeave", function() GameTooltip:Hide() end)
          headers[c.key] = text
          headerButtons[c.key] = b
          headerObjs[c.key] = b
        end
      end
    end
  end
end

-- Moves headers and row cells to the columns of a tab and hides the ones it does not use.
function placeLayout(mode)
  curLayout = mode
  local L = layouts[mode]
  for key, obj in pairs(headerObjs) do
    local col = L.byKey[key]
    if col then
      obj:ClearAllPoints()
      obj:SetPoint("TOPLEFT", frame, "TOPLEFT", col.x, -80)
      if key == "rank" then obj:SetWidth(col.w - 6) else obj:SetSize(col.w - 6, 16) end
      if headers[key] then headers[key]:SetText(col.title) end
      obj:Show()
    else
      obj:Hide()
    end
  end
  for _, row in ipairs(rowFrames) do
    for key, fs in pairs(row.cells) do
      local col = L.byKey[key]
      if col then
        local pad = key == "item" and 20 or 0
        fs:ClearAllPoints()
        fs:SetPoint("LEFT", row, "LEFT", col.x - 10 + pad, 0)
        fs:SetWidth(col.w - 6 - pad)
        fs:Show()
        if key == "item" then
          row.icon:ClearAllPoints()
          row.icon:SetPoint("LEFT", row, "LEFT", col.x - 10, 0)
        end
      else
        fs:Hide()
      end
    end
  end
end

-- Escape (CloseSpecialWindows) hides every frame in UISpecialFrames at once. To close the shopping list
-- first and the main window on the next press, only one of the two is listed at a time.
-- Changed one frame later because the list is being walked while frames hide.
function ns.SyncEscape()
  ns.After(0, function()
    for i = #UISpecialFrames, 1, -1 do
      local n = UISpecialFrames[i]
      if n == "CraftRankFrame" or n == "CraftRankShopFrame" then table.remove(UISpecialFrames, i) end
    end
    local shop = CraftRankShopFrame
    tinsert(UISpecialFrames, (shop and shop:IsShown()) and "CraftRankShopFrame" or "CraftRankFrame")
  end)
end

-- Saves where the window was dragged to, and puts it back there.
local function savePosition()
  local point, rel, relPoint, x, y = frame:GetPoint()
  if point then ns.db.settings.pos = { point = point, relPoint = relPoint or point, x = x or 0, y = y or 0 } end
end

function ns.ApplySavedPosition()
  local p = frame and ns.db.settings.pos
  if not p then return end
  frame:ClearAllPoints()
  frame:SetPoint(p.point, UIParent, p.relPoint, p.x, p.y)
end

function build()
  local width = computeLayouts() + 20

  frame = CreateFrame("Frame", "CraftRankFrame", UIParent, "BasicFrameTemplateWithInset")
  frame:SetSize(width + 42, 132 + ROWS * ROW_H) -- 22 px extra for the scroll bar
  frame:SetPoint("CENTER")
  frame:SetMovable(true)
  frame:EnableMouse(true)
  frame:RegisterForDrag("LeftButton")
  ns.OnScript(frame, "OnDragStart", frame.StartMoving)
  ns.OnScript(frame, "OnDragStop", function(self)
    self:StopMovingOrSizing()
    savePosition()
  end)
  frame:SetClampedToScreen(true)
  frame:SetFrameStrata("HIGH")
  tinsert(UISpecialFrames, "CraftRankFrame")
  ns.ApplySavedPosition()

  local title = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  title:SetPoint("TOP", 0, -5)
  title:SetText("CraftRank " .. ns.version)

  makeCheck(frame, "Only profitable", "onlyProfitable", 12)
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Use sub-crafts", "useSubCrafts", 125)
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Include unlearned", "includeUnlearned", 245)
  flipOnly[#flipOnly + 1] = makeCheck(frame, "My faction only", "flipFaction", 125)
  flipOnly[#flipOnly + 1] = makeCheck(frame, "My continent only", "flipContinent", 245)
  frame.rareLabel = makeCheck(frame, "", "hideRare", 380).label
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Use alts' recipes", "useAlts", 385, -54)
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Mats in bags", "matsInBags", 520, -54)

  -- Boxes with a label: Min listed (Crafts), Min listed and Min profit (Vendor flips).
  local function countParse(text)
    local n = tonumber(text)
    if n and n >= 0 then return math.min(math.floor(n), 999999) end
  end
  local function makeBox(group, label, x, o)
    local fs = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    fs:SetPoint("TOPLEFT", frame, "TOPLEFT", x, -59)
    fs:SetText(label)
    local box = CreateFrame("EditBox", nil, frame, "InputBoxTemplate")
    box:SetSize(o.width, 20)
    box:SetPoint("LEFT", fs, "RIGHT", 10, 0)
    box:SetAutoFocus(false)
    if o.numeric then box:SetNumeric(true) end
    box:SetMaxLetters(o.letters)
    box:SetText(o.format(ns.db.settings[o.key]))
    local function commit(self)
      local st = ns.db.settings
      local v = o.parse(self:GetText())
      if v ~= nil and v ~= st[o.key] then
        st[o.key] = v
        ns.SettingsChanged()
      end
      self:SetText(o.format(st[o.key])) -- invalid input goes back to the saved value
      self:ClearFocus()
    end
    ns.OnScript(box, "OnEnterPressed", commit)
    ns.OnScript(box, "OnEditFocusLost", commit)
    ns.OnScript(box, "OnEscapePressed", function(self) self:SetText(o.format(ns.db.settings[o.key])); self:ClearFocus() end)
    ns.OnScript(box, "OnEnter", function(self)
      GameTooltip:SetOwner(self, "ANCHOR_TOP")
      GameTooltip:AddLine(label, 1, 1, 1)
      GameTooltip:AddLine(o.tip, 0.8, 0.8, 0.8, true)
      GameTooltip:Show()
    end)
    ns.OnScript(box, "OnLeave", function() GameTooltip:Hide() end)
    group[#group + 1] = fs
    group[#group + 1] = box
    return box
  end
  local function asText(v) return tostring(v or 0) end
  frame.minListedBox = makeBox(craftOnly, "Min listed", 640, { key = "minListed", width = 52, numeric = true, letters = 6,
    parse = countParse, format = asText,
    tip = "Hide crafts with fewer than this many listed on the AH (latest market scan). 0 turns it off. Crafts without listing data stay. The Vendor flips tab has its own." })
  frame.minProfitBox = makeBox(flipOnly, "Min profit", 200, { key = "flipMinProfit", width = 76, letters = 14,
    parse = ns.ParseMoney, format = ns.MoneyInput,
    tip = "Hide flips that earn less than this per item. Type money like 1g 50s, 30c or 2g; a plain number counts as silver (50 = 50 silver). 0 turns it off." })
  frame.flipMinListedBox = makeBox(flipOnly, "Min listed", 385, { key = "flipMinListed", width = 52, numeric = true, letters = 6,
    parse = countParse, format = asText,
    tip = "Hide flips with fewer than this many listed on the AH (latest market scan). 0 turns it off. Items without listing data stay." })

  local refresh = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  refresh:SetSize(80, 22)
  refresh:SetPoint("TOPRIGHT", -14, -29)
  refresh:SetText("Refresh")
  ns.OnScript(refresh, "OnClick", function() ns.RefreshUI() end)

  -- Tabs below the window: Crafts and Vendor flips (Blizzard's PanelTabButtonTemplate, as the merchant frame).
  for i, label in ipairs(TAB_TITLES) do
    local ok, t = pcall(CreateFrame, "Button", "CraftRankFrameTab" .. i, frame, "PanelTabButtonTemplate")
    if ok and t then t.panelTab = true else t = CreateFrame("Button", "CraftRankFrameTab" .. i, frame, "UIPanelButtonTemplate"); t:SetSize(110, 22) end
    t:SetID(i)
    t:SetText(label)
    if i == 1 then
      t:SetPoint("TOPLEFT", frame, "BOTTOMLEFT", 12, 2)
    else
      t:SetPoint("TOPLEFT", tabs[i - 1], "TOPRIGHT", t.panelTab and 3 or 4, 0) -- what PanelTemplates_SetNumTabs does too
    end
    ns.OnScript(t, "OnClick", function(self)
      local mode = self:GetID() == 2 and "flips" or "crafts"
      if ns.db.settings.mode == mode then return end
      ns.db.settings.mode = mode
      ns.HideShoppingList()
      scrollTo(0)
      ns.RefreshUI(true)
    end)
    tabs[i] = t
  end
  if PanelTemplates_SetNumTabs and tabs[1].panelTab then pcall(PanelTemplates_SetNumTabs, frame, #tabs) end

  buildFilters()
  buildHeaders()

  -- Scroll bar: Blizzard's FauxScrollFrame (as used by the reputation panel) only drives the offset;
  -- the rows below are our own buttons.
  local okS, sf = pcall(CreateFrame, "ScrollFrame", "CraftRankScroll", frame, "FauxScrollFrameTemplate")
  if okS and sf and sf.ScrollBar and FauxScrollFrame_Update then
    scroll = sf
    frame.scrollFrame = sf
    sf:SetPoint("TOPLEFT", 10, -96)
    sf:SetSize(width - 8, ROWS * ROW_H)
    ns.OnScript(sf, "OnVerticalScroll", function(self, value)
      FauxScrollFrame_OnVerticalScroll(self, value, ROW_H, function(s)
        offset = FauxScrollFrame_GetOffset(s)
        render()
      end)
    end)
  end

  for i = 1, ROWS do
    local row = CreateFrame("Button", nil, frame)
    row.craftRankOwned = true -- tells the item tooltip hook to stay out of our own tooltips
    row:SetSize(width - 8, ROW_H)
    row:SetPoint("TOPLEFT", 10, -96 - (i - 1) * ROW_H)
    local hl = row:CreateTexture(nil, "HIGHLIGHT")
    hl:SetAllPoints()
    hl:SetColorTexture(1, 1, 1, 0.08)
    if i % 2 == 0 then
      local bg = row:CreateTexture(nil, "BACKGROUND")
      bg:SetAllPoints()
      bg:SetColorTexture(1, 1, 1, 0.03)
    end
    row.cells = {}
    local made = {}
    for _, set in ipairs({ CRAFT_COLS, FLIP_COLS }) do
      for _, c in ipairs(set) do
        if not made[c.key] then
          made[c.key] = true
          local fs = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
          fs:SetJustifyH(c.justify)
          fs:SetWordWrap(false)
          row.cells[c.key] = fs
          if c.key == "item" then
            row.icon = row:CreateTexture(nil, "ARTWORK")
            row.icon:SetSize(16, 16)
          end
        end
      end
    end
    ns.OnScript(row, "OnEnter", showRowTooltip)
    ns.OnScript(row, "OnLeave", function() GameTooltip:Hide() end)
    row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    ns.OnScript(row, "OnClick", function(self, button)
      local d = self.data
      if not d then return end
      if button == "RightButton" then
        if d.kind == "craft" then ns.ShowShoppingList(d, frame)
        elseif d.kind == "flip" and ns.AH.IsOpen() then ns.AH.Search(d.itemID) end
      elseif IsShiftKeyDown() then
        ns.InsertLink(d.itemID)
      elseif d.kind == "flip" and #d.where > 0 then
        d.pinIndex = (d.pinIndex or 0) % #d.where + 1
        ns.VendorDB.Pin(d.where[d.pinIndex], ns.ItemName(d.itemID))
      end
    end)
    rowFrames[i] = row
  end

  frame:EnableMouseWheel(true)
  ns.OnScript(frame, "OnMouseWheel", function(_, delta) scrollTo(offset - delta * 3) end)

  emptyText = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  emptyText:SetPoint("TOPLEFT", 36, -120)
  emptyText:SetWidth(width - 40)
  emptyText:SetJustifyH("LEFT")
  emptyText:SetJustifyV("TOP")
  emptyText:Hide()

  -- Quick-start strip, attached above the window.
  local help = CreateFrame("Frame", "CraftRankHelpStrip", frame)
  help:SetPoint("BOTTOMLEFT", frame, "TOPLEFT", 0, 2)
  help:SetPoint("BOTTOMRIGHT", frame, "TOPRIGHT", 0, 2)
  help:SetHeight(112)
  local helpBg = help:CreateTexture(nil, "BACKGROUND")
  helpBg:SetAllPoints()
  helpBg:SetColorTexture(0, 0, 0, 0.8)
  help.text = help:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  help.text:SetPoint("TOPLEFT", 12, -10)
  help.text:SetPoint("TOPRIGHT", -90, -10)
  help.text:SetJustifyH("LEFT")
  help.text:SetJustifyV("TOP")
  local dismiss = CreateFrame("Button", nil, help, "UIPanelButtonTemplate")
  dismiss:SetSize(70, 20)
  dismiss:SetPoint("TOPRIGHT", -8, -8)
  dismiss:SetText("Got it")
  ns.OnScript(dismiss, "OnClick", function()
    ns.db.helpDismissed = true
    help:Hide()
  end)
  help.dismiss = dismiss
  frame.help = help
  help:SetShown(not ns.db.helpDismissed)

  statusText = frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  statusText:SetPoint("BOTTOMLEFT", 14, 10)
  statusText:SetPoint("BOTTOMRIGHT", -130, 10)
  statusText:SetJustifyH("LEFT")

  -- Scan market: only while the auction house is open, and only by clicking it.
  local scanBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  scanBtn:SetSize(112, 20)
  scanBtn:SetPoint("BOTTOMRIGHT", -12, 6)
  scanBtn:SetText("Scan market")
  ns.OnScript(scanBtn, "OnClick", function() ns.Market.RequestScan() end)
  ns.OnScript(scanBtn, "OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:AddLine("Reads the whole auction house list once to see how much of each item is listed and how it sells between scans.", 1, 1, 1, true)
    if not ns.Market.Available() then GameTooltip:AddLine("This client has no full scan.", 1, 0.5, 0.25) end
    GameTooltip:Show()
  end)
  ns.OnScript(scanBtn, "OnLeave", function() GameTooltip:Hide() end)
  frame.scanBtn = scanBtn

  -- Item names load lazily; redraw once they arrive.
  local redraw = ns.Debounce(0.3, function() if frame:IsShown() then render() end end, "item info redraw")
  -- Only matters for the Mats in bags filter; one refresh per burst, prices untouched.
  local bagRefresh = ns.Debounce(1, function() if frame:IsShown() then ns.RefreshUI(true) end end, "bag refresh")
  frame:RegisterEvent("GET_ITEM_INFO_RECEIVED")
  frame:RegisterEvent("BAG_UPDATE_DELAYED")
  ns.OnScript(frame, "OnEvent", function(_, event)
    if event == "BAG_UPDATE_DELAYED" then
      if ns.db.settings.matsInBags and frame:IsShown() and ns.db.settings.mode ~= "flips" then bagRefresh() end
      return
    end
    if frame:IsShown() then redraw() end
  end)
  ns.OnScript(frame, "OnShow", function()
    -- Prices read within the last minute are good enough when only reopening the window.
    ns.RefreshUI(true)
    ns.SyncEscape()
  end)
  ns.OnScript(frame, "OnHide", function() ns.HideShoppingList(); ns.SyncEscape() end)
  frame:Hide()
end

-- Builds the window if needed and leaves it hidden (used by /crank selftest).
function ns.EnsureUI()
  if not frame then build() end
  return frame
end

function ns.ToggleUI()
  if not frame then build() end
  frame:SetShown(not frame:IsShown())
  if frame:IsShown() then ns.db.introSeen = true end -- stops the login hint
end
