local _, ns = ...

local ROWS, ROW_H = 18, 20
local COLS = {
  { key = "rank",   title = "#",          w = 30,  justify = "RIGHT" },
  { key = "item",   title = "Item",       w = 190, justify = "LEFT" },
  { key = "prof",   title = "Profession", w = 90,  justify = "LEFT" },
  { key = "cost",   title = "Cost",       w = 84,  justify = "RIGHT" },
  { key = "sell",   title = "Sells for",  w = 84,  justify = "RIGHT" },
  { key = "seen",   title = "Seen",       w = 40,  justify = "RIGHT" },
  { key = "listed", title = "Listed",     w = 70,  justify = "RIGHT" },
  { key = "profit", title = "Profit",     w = 88,  justify = "RIGHT" },
  { key = "margin", title = "Margin",     w = 50,  justify = "RIGHT" },
}

local frame, rowFrames, data, offset, statusText = nil, {}, {}, 0, nil
local headers, headerButtons, craftOnly = {}, {}, {}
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

-- Market lines of the row tooltip: what is listed, the sales estimate (a guess), your sell-through.
local function addMarketLines(d)
  local mi = d.market
  if not mi then
    GameTooltip:AddLine("No listing data yet. Open the auction house and click Scan market.", 0.7, 0.7, 0.7, true)
    return
  end
  local head = ("%d"):format(mi.listed)
  if mi.auctions then head = head .. (" in %d auctions by %d sellers"):format(mi.auctions, mi.sellers or 0) end
  GameTooltip:AddDoubleLine("Listed", head, 1, 0.82, 0, 1, 1, 1)
  if mi.perDay then
    GameTooltip:AddDoubleLine("Sold per day (guess)", ("~%s from %d scans"):format(ns.Market.Rate(mi.perDay), mi.scans), 1, 0.82, 0, 0.7, 0.7, 0.7)
  end
  if d.sales then
    local text = ns.Market.SoldText(d.sales)
    if d.poorSell then
      GameTooltip:AddLine(text .. ": under 30% sold.", 1, 0.25, 0.25, true)
    else
      GameTooltip:AddLine(text .. ".", 0.7, 0.9, 1, true)
    end
  end
end

-- Tooltip line about how reliable the AH price is.
local function addSeenLine(d)
  if d.via ~= "AH" then return end
  if d.seen == nil then
    GameTooltip:AddDoubleLine("Seen on AH", "unknown", 1, 0.82, 0, 0.6, 0.6, 0.6)
  else
    GameTooltip:AddDoubleLine("Seen on AH", fmtCount(d.seen) .. "x", 1, 0.82, 0, 1, 1, 1)
    if d.seen < (ns.db.settings.minSeen or 5) then
      GameTooltip:AddLine("Rarely seen: the market value may be unreliable.", 1, 0.5, 0.25, true)
    end
    if d.risky then
      GameTooltip:AddLine(("Risky price (?): the AH price is about %dx what a vendor pays and few sales were seen. It may be a single overpriced listing."):format(math.floor(d.risky + 0.5)), 1, 0.6, 0.2, true)
    end
  end
end

local function showFlipTooltip(row, d)
  GameTooltip:SetOwner(row, "ANCHOR_RIGHT")
  GameTooltip:SetItemByID(d.itemID)
  GameTooltip:AddLine(" ")
  GameTooltip:AddLine("Sold by:", 1, 0.82, 0)
  for i, w in ipairs(d.where) do
    if i > 4 then GameTooltip:AddLine(("  and %d more"):format(#d.where - 4), 0.7, 0.7, 0.7); break end
    local fc = w.faction == "Alliance" and "|cff4080ff" or (w.faction == "Horde" and "|cffff4040" or "|cffffffff")
    local where = w.zone and w.x and ("%s %.0f, %.0f"):format(w.zone, w.x * 100, w.y * 100) or (w.zone or "location unknown")
    local away = ns.VendorDB.Away(w)
    if away then where = where .. "  " .. away end
    GameTooltip:AddDoubleLine("  " .. fc .. (w.name or "?") .. "|r", where, 1, 1, 1, 0.7, 0.7, 0.7)
  end
  if d.vendor.limited then GameTooltip:AddLine("Limited stock: vendor restocks over time.", 1, 0.5, 0.25) end
  local srcText = {
    you = "Price from your own visit.",
    Forever = "Price from WoW Forever player data.",
    classic = "Price from classic data: not yet confirmed in Forever.",
  }
  GameTooltip:AddLine(srcText[d.vendor.source] or "", 0.6, 0.8, 1)
  if #d.where > 0 then
    GameTooltip:AddLine(#d.where > 1 and "Click: map pin to a vendor (click again for the next one)."
      or "Click: map pin to the vendor.", 0.4, 1, 0.4)
  end
  if ns.AH.IsOpen() then GameTooltip:AddLine("Right-click: search the auction house.", 0.4, 1, 0.4) end
  GameTooltip:AddDoubleLine("Vendor price (each)", ns.Money(d.costTotal), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddDoubleLine("AH price after 5% cut", ns.Money(d.net), 1, 0.82, 0, 1, 1, 1)
  addSeenLine(d)
  addMarketLines(d)
  GameTooltip:AddDoubleLine("Profit per item", ns.Money(d.profit), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddLine(ns.BuyHint(d), 1, 1, 0.6, true)
  GameTooltip:AddLine("Check AH volume before buying many: a high price may sell slowly.", 0.5, 0.5, 0.5, true)
  GameTooltip:AddLine("Shift-click to link the item.", 0.5, 0.5, 0.5)
  GameTooltip:Show()
end

-- One compact line about the market: "Listed 240" on the left, your own sales or the guessed rate on the right.
local function addMarketLine(d)
  local mi = d.market
  if not mi then
    GameTooltip:AddLine("No listing data. Scan market at the AH.", 0.6, 0.6, 0.6)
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
  GameTooltip:AddLine("Right-click: shopping list", 0.5, 0.5, 0.5)
  GameTooltip:Show()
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
      local name = ns.ItemName(d.itemID)
      if d.yield ~= 1 then name = name .. " x" .. fmtCount(d.yield) end
      if d.recipe and not d.learned then
        -- only for professions a character has: green = learnable now, red = not yet
        local sk = d.skill
        if sk and sk.have then name = name .. (sk.ok and " |cff40ff40*|r" or " |cffff4040*|r") end
      end
      if d.vendor and d.vendor.limited then name = name .. " |cffff8040(L)|r" end
      if d.cd then name = name .. " |A:worldquest-icon-clock:12:12|a" end
      row.cells.item:SetText("|c" .. ns.ItemColor(d.itemID) .. name .. "|r")
      row.cells.prof:SetText(d.col3)
      row.cells.cost:SetText(ns.Money(d.costTotal))
      row.cells.sell:SetText(ns.Money(d.net) .. (d.via == "Vendor" and " |cffffd100V|r" or ""))
      row.cells.seen:SetText(seenText(d))
      row.cells.listed:SetText(listedText(d))
      row.cells.profit:SetText(ns.Money(d.profit))
      local m = math.floor(d.margin * 100 + 0.5)
      row.cells.margin:SetText((m >= 0 and "|cff40ff40" or "|cffff4040") .. m .. "%|r")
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
  step(src ~= nil, src and ("Price addon found: " .. src)
    or "Install Auctioneer (or Auctionator). CraftRank reads AH prices from it.")

  local items = flips and ns.VendorDB.AllItems() or ns.RecipeItems()
  if #items == 0 then items = ns.VendorDB.AllItems() end
  local recipeBased = not flips and #items > 0 and next(ns.PooledRecipes()) ~= nil
  local priced = src and countPriced(items, recipeBased and nil or 1) or 0
  if priced > 0 then
    step(true, recipeBased and ("AH prices found for %d of %d items your recipes use"):format(priced, #items)
      or "AH prices available")
  else
    step(false, src and "No AH prices yet. Scan the auction house with Auctioneer, then press Refresh."
      or "No AH prices yet. This needs a price addon first.")
  end

  if not flips then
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
local function onboardingText(flips, raw, skipped, hidden, missing, quiet)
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

local function updateHeaders()
  local s = ns.db.settings
  for key, b in pairs(headerButtons) do
    local active = s.sortKey == key
    b.arrow:SetShown(active)
    b.text:SetTextColor(1, active and 1 or 0.82, active and 1 or 0)
    if active then
      if s.sortDesc == false then b.arrow:SetTexCoord(0, 1, 1, 0) else b.arrow:SetTexCoord(0, 1, 0, 1) end
    end
  end
end

local cache -- last ranking: { flips, rows, skipped, hidden, sortSig }
local refilter

local function sortSig()
  local s = ns.db.settings
  return tostring(s.sortKey) .. tostring(s.sortDesc)
end

local function sortBy(key)
  local s = ns.db.settings
  if s.sortKey == key then
    s.sortDesc = not (s.sortDesc ~= false)
  else
    s.sortKey = key
    s.sortDesc = not ns.SORT_TEXT[key]
  end
  scrollTo(0)
  ns.Refilter()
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
  local rows, skipped, hidden, missing, quiet
  if flips then rows, skipped, hidden = ns.RankFlips(nil, keepPrices) else rows, skipped, hidden, missing, quiet = ns.Rank(keepPrices) end
  ns.MarketChanged()
  cache = { flips = flips, rows = rows, skipped = skipped, hidden = hidden, missing = missing or 0, quiet = quiet or 0,
            sortSig = sortSig() }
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
  if cache.sortSig ~= sortSig() then
    ns.SortRows(cache.rows)
    cache.sortSig = sortSig()
  end
  local raw = #cache.rows

  local profs, profSet, _, profLabels, profOwned = professionNames()
  if (s.profFilter or "") ~= "" and not profSet[s.profFilter] then s.profFilter = "" end
  updateProfessionList(profs, profLabels, profOwned)
  updateProfessionButton()
  data = applyFilters(cache.rows, flips)

  if frame.rareLabel then
    frame.rareLabel:SetText(("Hide rarely seen (under %d)"):format(s.minSeen or 5))
  end
  if frame.minListedBox then frame.minListedBox:SetText(tostring(s.minListed or 0)) end
  offset = math.max(0, math.min(offset, #data - ROWS))
  if scroll and FauxScrollFrame_Update then
    FauxScrollFrame_Update(scroll, #data, ROWS, ROW_H)
    scroll.ScrollBar:SetValue(offset * ROW_H)
  end
  headers.prof:SetText(flips and "Vendor" or "Profession")
  headers.cost:SetText(flips and "Vendor price" or "Cost")
  updateHeaders()
  for _, w in ipairs(craftOnly) do w:SetShown(not flips) end
  if frame.modeBtn then frame.modeBtn:SetText(flips and "Show: Vendor flips" or "Show: Crafts") end
  render()
  if not flips then ns.UpdateShoppingList(data) end
  if #data == 0 then
    emptyText:SetText(onboardingText(flips, raw, skipped, hidden, missing, quiet))
    emptyText:Show()
    statusText:SetText(flips and "No vendor flips to show." or "No crafts to show.")
    return
  end
  emptyText:Hide()
  local src = ns.Prices.SourceName() or "|cffff4040no price addon found|r"
  local parts = { ("%d %s"):format(#data, flips and "vendor items" or "crafts"), "prices: " .. src }
  local age = ns.Prices.Age()
  if age and ns.Prices.SourceName() then
    local text = ns.FormatAge(age)
    parts[#parts] = parts[#parts] .. ", " .. (age > STALE and ("|cffff9933" .. text .. "|r") or text)
  end
  if skipped > 0 then parts[#parts + 1] = ("%d skipped (no price)"):format(skipped) end
  if hidden > 0 then parts[#parts + 1] = ("%d hidden (rarely seen)"):format(hidden) end
  if quiet > 0 then parts[#parts + 1] = ("%d hidden (under %d listed)"):format(quiet, s.minListed or 0) end
  if not flips and (s.minListed or 0) > 0 then
    local unknown = 0
    for _, r in ipairs(data) do if r.listed == nil then unknown = unknown + 1 end end
    if unknown > 0 then parts[#parts + 1] = ("%d without listing data: Scan market at the AH"):format(unknown) end
  end
  do
    local st = ns.Market.Stats()
    parts[#parts + 1] = st.last and ("market scan " .. ns.FormatAge(ns.Now() - st.last)) or "no market scan"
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

local function buildHeaders()
  local x = 14
  for _, c in ipairs(COLS) do
    if c.key == "rank" then
      local h = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
      h:SetPoint("TOPLEFT", x, -80)
      h:SetWidth(c.w - 6)
      h:SetJustifyH(c.justify)
      h:SetText(c.title)
    else
      local b = CreateFrame("Button", nil, frame)
      b:SetSize(c.w - 6, 16)
      b:SetPoint("TOPLEFT", x, -80)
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
        GameTooltip:SetOwner(self, "ANCHOR_TOP")
        GameTooltip:AddLine("Click to sort by " .. c.title:lower() .. ", click again to reverse.")
        GameTooltip:Show()
      end)
      ns.OnScript(b, "OnLeave", function() GameTooltip:Hide() end)
      headers[c.key] = text
      headerButtons[c.key] = b
    end
    x = x + c.w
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
  local width = 20
  for _, c in ipairs(COLS) do width = width + c.w end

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
  frame.rareLabel = makeCheck(frame, "", "hideRare", 380).label
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Use alts' recipes", "useAlts", 385, -54)
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Mats in bags", "matsInBags", 520, -54)
  -- Min listed: crafts with fewer than this many listed on the AH are hidden (0 = off). Crafts mode only.
  local mlLabel = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  mlLabel:SetPoint("TOPLEFT", frame, "TOPLEFT", 640, -59)
  mlLabel:SetText("Min listed")
  local mlBox = CreateFrame("EditBox", nil, frame, "InputBoxTemplate")
  mlBox:SetSize(52, 20)
  mlBox:SetPoint("LEFT", mlLabel, "RIGHT", 10, 0)
  mlBox:SetAutoFocus(false)
  mlBox:SetNumeric(true)
  mlBox:SetMaxLetters(6)
  mlBox:SetText(tostring(ns.db.settings.minListed or 0))
  local function commitMinListed(self)
    local n = tonumber(self:GetText())
    if n and n >= 0 then
      n = math.min(math.floor(n), 999999)
      if n ~= ns.db.settings.minListed then
        ns.db.settings.minListed = n
        ns.SettingsChanged()
      end
    end
    self:SetText(tostring(ns.db.settings.minListed or 0)) -- invalid input goes back to the saved value
    self:ClearFocus()
  end
  ns.OnScript(mlBox, "OnEnterPressed", commitMinListed)
  ns.OnScript(mlBox, "OnEditFocusLost", commitMinListed)
  ns.OnScript(mlBox, "OnEscapePressed", function(self) self:SetText(tostring(ns.db.settings.minListed or 0)); self:ClearFocus() end)
  local function mlTip(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:AddLine("Min listed", 1, 1, 1)
    GameTooltip:AddLine("Crafts mode: hide crafts with fewer than this many listed on the AH (latest market scan). 0 turns it off. Crafts without listing data stay. Not applied to vendor flips.", 0.8, 0.8, 0.8, true)
    GameTooltip:Show()
  end
  ns.OnScript(mlBox, "OnEnter", mlTip)
  ns.OnScript(mlBox, "OnLeave", function() GameTooltip:Hide() end)
  frame.minListedBox = mlBox

  local modeBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  modeBtn:SetSize(140, 22)
  modeBtn:SetPoint("TOPRIGHT", -100, -29)
  ns.OnScript(modeBtn, "OnClick", function()
    ns.db.settings.mode = ns.db.settings.mode == "flips" and "crafts" or "flips"
    ns.HideShoppingList()
    scrollTo(0)
    ns.RefreshUI()
  end)
  frame.modeBtn = modeBtn

  local refresh = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  refresh:SetSize(80, 22)
  refresh:SetPoint("TOPRIGHT", -14, -29)
  refresh:SetText("Refresh")
  ns.OnScript(refresh, "OnClick", function() ns.RefreshUI() end)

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
    local cx = 4
    for _, c in ipairs(COLS) do
      local fs = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
      local pad = c.key == "item" and 20 or 0
      fs:SetPoint("LEFT", cx + pad, 0)
      fs:SetWidth(c.w - 6 - pad)
      fs:SetJustifyH(c.justify)
      fs:SetWordWrap(false)
      row.cells[c.key] = fs
      if c.key == "item" then
        row.icon = row:CreateTexture(nil, "ARTWORK")
        row.icon:SetSize(16, 16)
        row.icon:SetPoint("LEFT", cx, 0)
      end
      cx = cx + c.w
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
