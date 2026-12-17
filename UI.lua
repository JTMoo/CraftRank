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
-- What each column means: the header tooltip and the hover on the cells of the row use these.
-- A value is a text or a function(settings) returning one; `flips` is the text of the Vendor flips tab.
local COLUMN_HELP = {
  item = { "The item the craft makes. Hover it for the item tooltip.",
    flips = "The item the vendor sells. Hover it for the item tooltip." },
  prof = { "The profession of the recipe. (Alt) = an alt knows it, a name in brackets = a character who could learn it." },
  cost = { "The materials at their cheapest source: AH price, vendor price or crafting them yourself.",
    flips = "What the vendor asks for one item." },
  sell = { "What one craft sells for on the AH after the 5% cut. V = a vendor pays more than the AH.",
    flips = "The AH price after the 5% cut." },
  seen = { function(s) return ("How often your price source saw the item on the AH. Orange = fewer than %d sightings (rarely seen), a dash = the source gives no count, ? = a high price backed by few sightings."):format(s.minSeen or 5) end },
  listed = { "How many are listed on the AH in your latest CraftRank scan. 0 = none listed, ? = no scan yet, a red ! = you sold under 30% of what you listed." },
  profit = { "The sale after the AH cut minus the cost, per craft.", flips = "The AH price after the cut minus the vendor price, per item." },
  margin = { "Profit as a share of the cost." },
  vendor = { "The nearest vendor that sells it (blue Alliance, red Horde, white neutral). Click it to pin the vendor on the map." },
  dist = { "How far the nearest vendor is, in yards on your continent, else the continent. Unknown inside instances." },
  stock = { "unlimited, the count you saw at your last visit, or (L) = limited stock of unknown size." },
}

local function columnHelp(key, mode)
  local e = COLUMN_HELP[key]
  local v = e and (e[mode] or e[1])
  if type(v) == "function" then v = v(ns.db.settings) end
  return v
end
local layouts, curLayout -- layouts[mode] = { cols = { {key, title, w, x, justify}, ... }, byKey = { [key] = col } }
local TAB_TITLES = { "Crafts", "Vendor flips", "Leveling", "Cooldowns" }
local TAB_MODES = { "crafts", "flips", "level", "cooldowns" }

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

local frame, rowFrames, data, offset = nil, {}, {}, 0
local levelOn = false -- a panel tab (Leveling or Cooldowns) is showing (see ns.SetLevelMode)
local headers, headerButtons, craftOnly, flipOnly, tabs = {}, {}, {}, {}, {}
local listTabs = {} -- shown on Crafts and Vendor flips, hidden on the panel tabs (the Min listed box)
local STALE = 2 * 86400 -- prices older than this show in orange
local scroll, profDropdown, profNamesKey
local search = "" -- lowercase text of the search box
local switchMode      -- (the tour switches tabs too)
local build           -- defined below (the tour and the slash commands need it before that)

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

-- ---- Row interaction (the click map is in the README)

local selKey -- the selected row: "c<recipeID>" (craft) or "f<itemID>" (flip)

local function rowKey(d)
  if not d then return nil end
  return d.kind == "craft" and ("c" .. tostring(d.recipeID)) or ("f" .. tostring(d.itemID))
end

local function paintSelection()
  for _, row in ipairs(rowFrames) do
    row.sel:SetShown(row.data ~= nil and selKey ~= nil and rowKey(row.data) == selKey)
  end
end

-- Called when the shopping list closes or the tab changes: nothing is selected any more.
function ns.ClearSelection()
  if ns.LevelClearSelection then ns.LevelClearSelection() end
  if ns.CooldownClearSelection then ns.CooldownClearSelection() end
  if selKey == nil then return end
  selKey = nil
  paintSelection()
end

local function selectRow(d)
  selKey = rowKey(d)
  paintSelection()
end

-- Pins the vendor of a flip: the nearest first, every further click the next one.
local function pinNext(d)
  local where = d.where
  if not where or #where == 0 then
    ns.Print(("No vendor location known for %s."):format(ns.ItemName(d.itemID)))
    return false
  end
  d.pinIndex = (d.pinIndex or 0) % #where + 1
  return ns.VendorDB.Pin(where[d.pinIndex], ns.ItemName(d.itemID))
end

-- Shift links the item, Ctrl opens the dressing room. True when a modifier handled the click.
local function modifiedClick(d)
  if IsShiftKeyDown() then ns.InsertLink(d.itemID); return true end
  if IsControlKeyDown and IsControlKeyDown() then ns.DressUp(d.itemID); return true end
end

-- Left click on a row (or on one of its zones). Crafts: select the row and open its shopping list (again: close it).
-- Flips: select the row and pin its nearest vendor (again: the next one).
local function rowLeft(row)
  local d = row.data
  if not d then return false end
  if modifiedClick(d) then return end
  if d.kind == "craft" then
    if selKey == rowKey(d) then
      selKey = nil
      paintSelection()
      ns.HideShoppingList()
      return "off"
    end
    selectRow(d)
    ns.ShowShoppingList(d, frame)
  else
    selectRow(d)
    if pinNext(d) == false then return false end
  end
end

-- The right-click menu: what can be done with this row. MenuUtil.CreateContextMenu plays the menu sound itself.
local function openRowMenu(row)
  local d = row.data
  if not d then return false end
  selectRow(d)
  local function build(_, root)
    root:CreateTitle(ns.ItemName(d.itemID))
    if d.kind == "craft" then
      root:CreateButton("Shopping list", function() selectRow(d); ns.ShowShoppingList(d, frame) end)
    else
      local pin = root:CreateButton(#d.where > 1 and "Pin vendor (again: next)" or "Pin vendor", function() pinNext(d) end)
      if #d.where == 0 then
        pin:SetEnabled(false)
        pin:SetTooltip(function(tt) tt:AddLine("No vendor location is known for this item.", 1, 0.5, 0.25, true) end)
      end
    end
    local search = root:CreateButton("Put in AH search box", function() ns.AH.Fill(d.itemID) end)
    if not ns.AH.IsOpen() then
      search:SetEnabled(false)
      search:SetTooltip(function(tt) tt:AddLine("Open the auction house first.", 1, 0.5, 0.25, true) end)
    end
    root:CreateButton("Link in chat", function() ns.InsertLink(d.itemID) end)
    root:CreateDivider()
    root:CreateButton("Hide this item", function()
      ns.Ignore(d.itemID, true)
      ns.Print(("%s is hidden. /crank unhide (or the options page) shows hidden items again."):format(ns.ChatItem(d.itemID)))
      if selKey == rowKey(d) then ns.ClearSelection(); ns.HideShoppingList() end
      ns.Refilter()
    end)
  end
  local ok = MenuUtil and MenuUtil.CreateContextMenu and pcall(MenuUtil.CreateContextMenu, row, build)
  if ok then return false end
  -- no menu in this client: the two actions the right button had before
  if d.kind == "craft" then ns.ShowShoppingList(d, frame)
  elseif ns.AH.IsOpen() then ns.AH.Fill(d.itemID)
  else return false end
end

-- Hover text of the zones of a row. The item zone shows the item tooltip (CraftRank's lines come from the hook in
-- Tooltip.lua), the others explain their column.
local function hint(d)
  if d.kind == "craft" then return "Click: shopping list. Right-click: menu. Shift: link. Ctrl: dressing room." end
  return "Click: pin the vendor. Right-click: menu. Shift: link. Ctrl: dressing room."
end

local ZONE_TIPS = {
  item = function(tt, d)
    tt:SetItemByID(d.itemID)
    tt:AddLine(hint(d), 0.5, 0.5, 0.5, true)
  end,
  vendor = function(tt, d)
    if d.kind ~= "flip" then return end
    if d.common then
      tt:AddLine(d.common.label, 1, 0.82, 0)
      tt:AddLine(("%d vendors sell it, any of them will do."):format(#d.where), 0.8, 0.8, 0.8, true)
      tt:AddLine(d.near and ("Click: pin the nearest (%s), again: next"):format(d.near.name or "?") or "Vendor locations are unknown.", 0.4, 1, 0.4, true)
      return
    end
    tt:AddLine("Sold by", 1, 0.82, 0)
    for i, w in ipairs(d.where) do
      if i > TOP_VENDORS then
        tt:AddLine(("  +%d more"):format(#d.where - TOP_VENDORS), 0.6, 0.6, 0.6)
        break
      end
      tt:AddDoubleLine("  " .. factionColor(w.faction) .. (w.name or "?") .. "|r", ns.VendorDB.Place(w, ", ") or "location unknown", 1, 1, 1, 0.7, 0.7, 0.7)
    end
    if #d.where == 0 then tt:AddLine("  vendor location unknown", 0.7, 0.7, 0.7) end
    if #d.where > 0 then tt:AddLine(#d.where > 1 and "Click: pin the nearest, again: the next" or "Click: pin the vendor", 0.4, 1, 0.4) end
  end,
  seen = function(tt, d)
    tt:AddLine("Seen", 1, 1, 1)
    tt:AddLine(columnHelp("seen", d.kind == "flip" and "flips" or "crafts"), 0.8, 0.8, 0.8, true)
    tt:AddLine(d.seen and ("This item: seen %s times."):format(fmtCount(d.seen)) or "This item: the price source gives no count.", 1, 0.82, 0, true)
    if d.risky then
      tt:AddLine(("Risky price (?): about %dx the vendor price with few sales seen."):format(math.floor(d.risky + 0.5)), 1, 0.6, 0.2, true)
    end
  end,
  listed = function(tt, d)
    tt:AddLine("Listed", 1, 1, 1)
    tt:AddLine(columnHelp("listed", d.kind == "flip" and "flips" or "crafts"), 0.8, 0.8, 0.8, true)
    addMarketLine(d)
  end,
}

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
  if not frame or levelOn then return end
  for i = 1, ROWS do
    local row = rowFrames[i]
    local idx = i + offset
    local d = data[idx]
    row.data = d
    row.sel:SetShown(d ~= nil and selKey ~= nil and rowKey(d) == selKey)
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

-- Search text, profession filter and the hidden items on top of the ranked rows. Returns the rows and how many
-- rows the Hide this item list covers (they stay in while the status line part is switched to "show").
local function applyFilters(rows, flips)
  local pf = ns.db.settings.profFilter or ""
  local hideSome = ns.IgnoredCount() > 0
  if search == "" and (pf == "" or flips) and not hideSome then return rows, 0 end
  local out, ignored = {}, 0
  for _, r in ipairs(rows) do
    if (flips or pf == "" or r.profession == pf)
      and (search == "" or lowerName(r.itemID):find(search, 1, true)) then
      if hideSome and ns.Ignored(r.itemID) then
        ignored = ignored + 1
        if ns.tempShow.ignored then out[#out + 1] = r end
      else
        out[#out + 1] = r
      end
    end
  end
  return out, ignored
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

-- What a click on a status part or a checklist step does. Each one changes something on screen or says something in
-- chat (short): nothing a player clicks stays silent.

-- Opens CraftRank's tab at the auction house when it is open, else says how to get there.
local function openScanTab(suffix)
  if ns.AH.IsOpen() and ns.AHTab and ns.AHTab.Open and ns.AHTab.Open() then
    ns.Print("CraftRank's tab at the auction house is open. Press Scan auction house." .. (suffix or ""))
  else
    ns.Print("Open the auction house, click its CraftRank tab and press Scan auction house." .. (suffix or ""))
  end
end

local function actPrices()
  local src = ns.Prices.SourceName()
  if not src then return openScanTab() end
  local age = ns.Prices.Age()
  ns.Print(("Prices come from %s%s."):format(src, age and (", read " .. ns.FormatAge(age)) or ""))
  if age and age > STALE then
    ns.Print("They are over 2 days old: scan the auction house again (CraftRank tab).")
  else
    ns.Print("A new scan (auction house, CraftRank tab) updates them; the list follows by itself.")
  end
end

local function actRecipes()
  local n = 0
  for _, e in pairs(ns.PooledRecipes()) do if e.learned then n = n + 1 end end
  if n == 0 then
    ns.Print("No recipes are stored yet. Open each of your profession windows once, and wait a second.")
  else
    ns.PrintChars()
  end
end

local function actVendorData()
  ns.Print(("Vendor data: %s (%d items). Your own vendor visits come first, then TylesserData if installed, then the bundled snapshot."):format(
    ns.VendorDB.HasLive() and "TylesserData (live)" or ("bundled snapshot " .. tostring(ns.vendorDB and ns.vendorDB.built or "?")),
    #ns.VendorDB.AllItems()))
end

-- Shows what a status filter hid, until it is clicked again, the tab changes or the window closes.
local function tempToggle(kind)
  return function()
    local on = not ns.tempShow[kind]
    ns.tempShow[kind] = on or nil
    ns.RefreshUI(true)
    return on and "select" or "off"
  end
end

local function actSkipped(flips)
  return function()
    if flips then
      local list, total = ns.SkippedFlips(10)
      ns.Print(("%d vendor item%s skipped: the AH has no price for them. First %d:"):format(total, total == 1 and "" or "s", #list))
      for _, e in ipairs(list) do ns.Print(("  %s: %s"):format(e.name, e.why)) end
    else
      local list, total = ns.SkippedReport(10)
      ns.Print(("%d recipe%s skipped for a missing price. First %d:"):format(total or #list, (total or #list) == 1 and "" or "s", #list))
      for _, e in ipairs(list) do ns.Print(("  %s: %s"):format(e.name, e.why)) end
    end
    ns.Print("Scan the auction house with CraftRank (its tab at the AH) to price them.")
  end
end

local function actNoListing(count)
  return function()
    if ns.AH.IsOpen() and ns.AHTab and ns.AHTab.Open and ns.AHTab.Open() then
      ns.Print(("%d item%s have no listing data. CraftRank's tab at the auction house is open: press Scan auction house."):format(count, count == 1 and "" or "s"))
    else
      ns.Print(("%d item%s have no listing data. Open the auction house, click its CraftRank tab and press Scan auction house."):format(count, count == 1 and "" or "s"))
    end
  end
end

local function actMarket()
  local st = ns.Market.Stats()
  if ns.AH.IsOpen() and ns.AHTab and ns.AHTab.Open and ns.AHTab.Open() then
    ns.Print("CraftRank's tab at the auction house is open. Press Scan auction house for a new scan.")
  elseif st.last then
    ns.Print(("Market scan %s: %d of %d tracked items were listed, prices stored for %d items. A new scan: auction house, CraftRank tab."):format(
      ns.FormatAge(ns.Now() - st.last), st.items, st.tracked, st.priced))
  else
    ns.Print("No market scan yet. Open the auction house, click its CraftRank tab and press Scan auction house.")
  end
end

-- The quick-start checklist: price addon, AH prices, stored recipes. Returns the steps, each { line, click, tip }, and
-- whether every step is done. Used by the empty list (the tour's Prices step says the same in its own words).
local function checklist(flips)
  local steps, allDone = {}, true
  local function step(done, text, click, tip)
    steps[#steps + 1] = { line = (done and "|cff40ff40Done|r   " or "|cffffd100To do|r   ") .. text, done = done, click = click, tip = tip }
    if not done then allDone = false end
  end

  local src = ns.Prices.SourceName()
  step(src ~= nil, src and ("Prices from: " .. src)
    or "Scan the AH with CraftRank: open it, click its CraftRank tab, press Scan auction house. (Auctioneer or Auctionator work too.)",
    src and actPrices or function() openScanTab() end,
    src and "Click: where the prices come from and how old they are." or "Click: open CraftRank's tab at the auction house.")

  local items = flips and ns.VendorDB.AllItems() or ns.RecipeItems()
  if #items == 0 then items = ns.VendorDB.AllItems() end
  local recipeBased = not flips and #items > 0 and next(ns.PooledRecipes()) ~= nil
  local priced = src and countPriced(items, recipeBased and nil or 1) or 0
  if priced > 0 then
    step(true, recipeBased and ("AH prices found for %d of %d items your recipes use"):format(priced, #items)
      or "AH prices available",
      function() ns.Print(("%d of %d items have an AH price."):format(priced, #items)); ns.RefreshUI() end,
      "Click: read the prices again.")
  elseif src then
    step(false, "No AH prices yet. Scan the auction house with CraftRank (its tab at the auction house); this list updates by itself.",
      function() openScanTab() end, "Click: open CraftRank's tab at the auction house.")
  end

  if flips then
    local live = ns.VendorDB.HasLive()
    local n = #items
    step(n > 0, n > 0 and ("Vendor data: %s, %d items"):format(live and "TylesserData (live)" or ("bundled snapshot " .. tostring(ns.vendorDB and ns.vendorDB.built or "")), n)
      or "No vendor data found. Reinstall CraftRank, or visit vendors so it can read their stock.",
      actVendorData, "Click: where the vendor data comes from.")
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
      step(true, "Recipes stored: " .. table.concat(bits, ", "), actRecipes, "Click: which characters and professions are stored.")
    else
      step(false, "No recipes stored. Open each of your profession windows once.", actRecipes, "Click: what to do.")
    end
  end
  return steps, allDone
end

-- The lines of a checklist: one button each, so a step can be clicked. `font` is the font of the text.
local function makeStepLines(parent, count, font, lineH, x, y, rightPad)
  local lines = {}
  for i = 1, count do
    local b = CreateFrame("Button", nil, parent)
    b:SetHeight(lineH)
    b:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y - (i - 1) * lineH)
    b:SetPoint("TOPRIGHT", parent, "TOPRIGHT", -rightPad, y - (i - 1) * lineH)
    ns.AddHighlight(b, ns.HOVER_STATUS)
    b.text = b:CreateFontString(nil, "OVERLAY", font)
    b.text:SetPoint("LEFT", b, "LEFT", 4, 0)
    b.text:SetPoint("RIGHT", b, "RIGHT", -4, 0)
    b.text:SetJustifyH("LEFT")
    b.text.craftRankLink = true
    ns.OnClick(b, function(self)
      if self.step and self.step.click then return self.step.click() end
      return false
    end, nil, "checklist step")
    ns.OnHover(b, function(tt, self)
      if not (self.step and self.step.tip) then return false end
      tt:AddLine(self.step.tip, 0.4, 1, 0.4, true)
    end)
    lines[i] = b
  end
  return lines
end

local function fillStepLines(lines, steps)
  for i, b in ipairs(lines) do
    local st = steps[i]
    b.step = st
    if st then
      b.text:SetText(st.line)
      b:Show()
    else
      b:Hide()
    end
  end
end

-- Why an empty list is empty (the line under the checklist).
local function emptyReason(flips, raw, skipped, hidden, missing, quiet, cut)
  local why
  local note = not flips and ns.Gathering and ns.Gathering.CraftsNote(ns.db.settings.profFilter) -- Herbalism, Skinning: nothing to craft
  if note then why = note
  elseif raw > 0 then why = "No match. Clear the search or pick All professions."
  elseif skipped > 0 then
    why = ("%d %s skipped because a price is missing. Scan the AH for those items."):format(skipped,
      flips and "items were" or "recipes were")
  elseif (missing or 0) > 0 then
    why = ("No craft can be made from your bags and bank (%d need more materials). Untick Mats in bags (Settings) to see them."):format(missing)
  elseif hidden > 0 then why = ("%d hidden as rarely seen. Untick Hide rarely seen (Settings) to show them."):format(hidden)
  elseif cut and cut.away > 0 then
    why = ("%d hidden because their vendors are on another continent. Untick My continent only (Settings)."):format(cut.away)
  elseif cut and cut.profit > 0 then
    why = ("%d hidden by Min profit (%s). Set it to 0 (Settings) to show them."):format(cut.profit, ns.MoneyInput(ns.db.settings.flipMinProfit))
  elseif cut and cut.listed > 0 then
    why = ("%d hidden by Min listed (%d). Set it to 0 to show them."):format(cut.listed, ns.db.settings.flipMinListed or 0)
  elseif (quiet or 0) > 0 then why = ("%d hidden by Min listed (%d). Set it to 0 to show them."):format(quiet, ns.db.settings.minListed or 0)
  elseif ns.IgnoredCount() > 0 and raw == 0 and not ns.tempShow.ignored then
    why = ("%d hidden with Hide this item. /crank unhide shows them again."):format(ns.IgnoredCount())
  elseif ns.db.settings.onlyProfitable then why = "Nothing profitable right now. Untick Only profitable (Settings) to see everything."
  elseif not flips and ns.db.settings.includeUnlearned and not ns.db.settings.unlearnedAll then
    why = "Only the professions your characters have are listed, and none was found yet. Open a profession window once, or tick Unlearned: all professions (Settings) to list every profession."
  else why = "Nothing to show yet." end
  return why
end

-- Onboarding in the list area while there is nothing to list: the checklist (clickable steps) and why.
-- `flips`, `raw`, ... as for emptyReason.
local function showOnboarding(flips, raw, skipped, hidden, missing, quiet, cut, held)
  local steps, allDone = checklist(flips)
  if held then
    -- no price source yet: the crafts wait; one grey line lists them anyway
    steps[#steps + 1] = { line = "|cff9d9d9dShow crafts anyway|r", done = true, click = function()
      ns.tempShow.prices = true
      ns.Refilter()
      return "select"
    end, tip = "Click: list the crafts now. Without prices every craft shows as a loss. The list waits again when you change tab or close the window." }
  end
  local o = frame.onboard
  o.title:SetShown(not allDone)
  local y0 = allDone and -112 or -134
  for i, b in ipairs(o.lines) do
    b:ClearAllPoints()
    b:SetPoint("TOPLEFT", frame, "TOPLEFT", 36, y0 - (i - 1) * 34)
    b:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -36, y0 - (i - 1) * 34)
  end
  fillStepLines(o.lines, steps)
  o.why:ClearAllPoints()
  o.why:SetPoint("TOPLEFT", frame, "TOPLEFT", 40, y0 - #steps * 34 - 12)
  local why = held and "The crafts appear here once there are prices. Until then every craft would show as a loss."
    or ((allDone or (not flips and ns.tempShow.prices)) and emptyReason(flips, raw, skipped, hidden, missing, quiet, cut)) or ""
  o.why:SetText(why)
  o.why:SetShown(why ~= "")
  o:Show()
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

-- The Crafts list waits for a price source: with none, every row is a loss, so the tab says what to do instead. "Show crafts
-- anyway" (ns.tempShow.prices) lifts it until the tab changes or the window closes. The Vendor flips tab is never held.
local function craftsHeld(flips)
  return not flips and not ns.tempShow.prices and ns.Prices.SourceName() == nil
end

-- What a new user should do now, or nil once there are prices (CraftRank's scan or an addon's).
function ns.NextStepText()
  if ns.Prices.SourceName() then return nil end
  if ns.AH.IsOpen() then return "Next: click the CraftRank tab of the auction house to scan it." end
  return "Next: open the auction house. CraftRank reads the prices from it."
end

-- Shows or hides the line under the filters (Crafts and Vendor flips only).
local function syncHint()
  local hint = frame and frame.nextHint
  if not hint then return end
  local text = not levelOn and not craftsHeld(ns.db.settings.mode == "flips") and ns.NextStepText() or nil
  hint:SetText(text or "")
  hint:SetShown(text ~= nil)
end

-- The Scan auction house button follows the auction house window and the scan state.
function ns.MarketChanged()
  syncHint()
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
  local mode = ns.db.settings.mode
  local panelTab = (mode == "level" and ns.LevelRefresh) or (mode == "cooldowns" and ns.CooldownRefresh) or nil
  if panelTab then
    if not keepPrices then ns.Prices.ClearCache() end
    ns.SetLevelMode(true)
    if mode ~= "level" and ns.LevelHide then ns.LevelHide() end
    if mode ~= "cooldowns" and ns.CooldownHide then ns.CooldownHide() end
    panelTab()
    return
  end
  ns.SetLevelMode(false)
  local flips = ns.db.settings.mode == "flips"
  local rows, skipped, hidden, missing, quiet, cut
  if flips then rows, skipped, hidden, cut = ns.RankFlips(nil, keepPrices) else rows, skipped, hidden, missing, quiet = ns.Rank(keepPrices) end
  ns.MarketChanged()
  cache = { flips = flips, rows = rows, skipped = skipped, hidden = hidden, missing = missing or 0, quiet = quiet or 0,
            cut = cut, sortSig = sortSig(flips) }
  refilter()
end

-- Display-only changes (search, sorting, profession filter) reuse the cached ranking.
function ns.Refilter()
  if ns.db.settings.mode == "level" or ns.db.settings.mode == "cooldowns" then ns.RefreshUI(true); return end
  if cache and frame and frame:IsShown() and cache.flips == (ns.db.settings.mode == "flips") then
    refilter()
  else
    ns.RefreshUI(true)
  end
end

-- ---- Status line: parts you can hover and click. Each part is { text, title, body, hint, click }; a part without
-- `click` is a plain label.
local STATUS_SLOTS, STATUS_SEP, STATUS_LINE_H = 12, 14, 13
local statusBar

local function buildStatusBar(parent, width)
  local bar = CreateFrame("Frame", nil, parent)
  bar:SetPoint("BOTTOMLEFT", parent, "BOTTOMLEFT", 14, 8)
  bar:SetSize(width, STATUS_LINE_H * 2)
  bar.buttons, bar.labels, bar.seps = {}, {}, {}
  for i = 1, STATUS_SLOTS do
    local b = CreateFrame("Button", nil, bar)
    b:SetHeight(12)
    ns.AddHighlight(b, ns.HOVER_STATUS)
    b.text = b:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    b.text:SetPoint("LEFT", b, "LEFT", 2, 0)
    b.text:SetTextColor(0.62, 0.78, 1)
    b.text.craftRankLink = true
    ns.OnClick(b, function(self)
      if self.part and self.part.click then return self.part.click() end
      return false
    end, nil, "status part")
    ns.OnHover(b, function(tt, self)
      local p = self.part
      if not p then return false end
      tt:AddLine(p.title or p.text, 1, 1, 1)
      if p.body then tt:AddLine(p.body, 0.8, 0.8, 0.8, true) end
      if p.hint then tt:AddLine(p.hint, 0.4, 1, 0.4, true) end
    end, "ANCHOR_TOP")
    bar.buttons[i] = b
    bar.labels[i] = bar:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    local sep = bar:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    sep:SetText("|")
    sep:SetTextColor(0.35, 0.35, 0.35)
    bar.seps[i] = sep
  end
  statusBar = bar
  return bar
end

local statusCurrent = {}

local function setStatus(parts)
  local bar = statusBar
  if not bar then return end
  statusCurrent = parts
  for i = 1, STATUS_SLOTS do bar.buttons[i]:Hide(); bar.labels[i]:Hide(); bar.seps[i]:Hide() end
  local maxW = bar:GetWidth()
  local nb, nl, x, line = 0, 0, 0, 0
  for i, p in ipairs(parts) do
    if i > STATUS_SLOTS then break end
    local obj, fs
    if p.click then
      nb = nb + 1
      obj, fs = bar.buttons[nb], bar.buttons[nb].text
      obj.part = p
    else
      nl = nl + 1
      obj, fs = bar.labels[nl], bar.labels[nl]
    end
    fs:SetText(p.text)
    local w = (fs:GetStringWidth() or 0) + (p.click and 4 or 0)
    if x > 0 and x + STATUS_SEP + w > maxW then x, line = 0, line + 1 end
    if line >= 2 then break end -- two lines is all the window has room for
    if x > 0 then
      local sep = bar.seps[nb + nl]
      sep:ClearAllPoints()
      sep:SetPoint("TOPLEFT", bar, "TOPLEFT", x + 4, -(line * STATUS_LINE_H) - 1)
      sep:Show()
      x = x + STATUS_SEP
    end
    obj:ClearAllPoints()
    obj:SetPoint("TOPLEFT", bar, "TOPLEFT", x, -(line * STATUS_LINE_H))
    if p.click then obj:SetSize(w, 12) end
    obj:Show()
    x = x + w
  end
end

-- The status line as one text (for tests and /crank debug-style output).
function ns.StatusText()
  local out = {}
  for _, p in ipairs(statusCurrent) do out[#out + 1] = p.text end
  return table.concat(out, "  |  ")
end

-- The parts of the status line of the current tab.
local function statusParts(flips, skipped, hidden, missing, quiet, cut, ignored)
  local s = ns.db.settings
  local out = {}
  local function add(text, title, body, hint, click)
    out[#out + 1] = { text = text, title = title, body = body, hint = hint, click = click }
  end
  add(("%d %s"):format(#data, flips and "vendor items" or "crafts"))

  local srcName = ns.Prices.SourceName()
  -- Before the first scan (and with no price addon) "skipped" and "without listing data" only repeat "no market scan yet".
  local early = not ns.Market.Stats().last and ns.Prices.AddonName() == nil
  local text = "prices: " .. (srcName or "|cffff4040no prices yet|r")
  local age = ns.Prices.Age()
  if age and srcName then
    local when = ns.FormatAge(age)
    text = text .. ", " .. (age > STALE and ("|cffff9933" .. when .. "|r") or when)
  end
  add(text, "Prices",
    srcName and ("Read from " .. srcName .. (age and (" " .. ns.FormatAge(age)) or "") .. ". Prices over 2 days old are orange.")
      or "No price source found: scan the auction house with CraftRank, or use Auctioneer or Auctionator.",
    "Click: where the prices come from", actPrices)

  if skipped > 0 and not early then
    add(("%d without a price"):format(skipped), "Without a price",
      (flips and "Vendor items the AH has no price for." or "Recipes that could not be priced: a material or the result has no price.")
        .. " A scan of the AH prices what is listed now; the rest is not on sale.",
      "Click: the first 10 and why", actSkipped(flips))
  end
  -- what a filter hid: click shows it for now, click again hides it
  local function hiddenPart(kind, n, hiddenText, shownText, why, light)
    if n <= 0 then return end
    local toggle = tempToggle(kind)
    if ns.tempShow[kind] then add(shownText, "Shown for now", why, "Click: hide them again", toggle)
    else add(hiddenText, "Hidden", why, "Click: show them for now", toggle) end
  end
  hiddenPart("rare", hidden, ("%d hidden (rarely seen)"):format(hidden), ("%d rarely seen shown"):format(hidden),
    ("Items the price source saw fewer than %d times (Hide rarely seen)."):format(s.minSeen or 5))
  if not flips then
    hiddenPart("quiet", quiet, ("%d hidden (under %d listed)"):format(quiet, s.minListed or 0),
      ("%d under %d listed shown"):format(quiet, s.minListed or 0), ("Crafts with fewer than %d listed on the AH (Min listed)."):format(s.minListed or 0))
  end
  if cut then
    hiddenPart("away", cut.away, ("%d hidden (other continent)"):format(cut.away), ("%d on another continent shown"):format(cut.away),
      "Vendors on another continent (My continent only). Vendors of the other faction are never listed.")
    hiddenPart("profit", cut.profit, ("%d hidden (under %s profit)"):format(cut.profit, ns.MoneyInput(s.flipMinProfit)),
      ("%d under %s profit shown"):format(cut.profit, ns.MoneyInput(s.flipMinProfit)), "Flips that earn less than Min profit.")
    hiddenPart("listed", cut.listed, ("%d hidden (under %d listed)"):format(cut.listed, s.flipMinListed or 0),
      ("%d under %d listed shown"):format(cut.listed, s.flipMinListed or 0), "Flips with fewer than Min listed on the AH.")
  end
  if ignored and ignored > 0 then
    local toggle = function()
      local on = not ns.tempShow.ignored
      ns.tempShow.ignored = on or nil
      ns.Refilter()
      return on and "select" or "off"
    end
    if ns.tempShow.ignored then add(("%d hidden items shown"):format(ignored), "Shown for now", "Items you hid with Hide this item.", "Click: hide them again", toggle)
    else add(("%d hidden (Hide this item)"):format(ignored), "Hidden by you", "Items you hid in the row menu. /crank unhide brings them all back.", "Click: show them for now", toggle) end
  end
  if (not flips and (s.minListed or 0) > 0) or (flips and (s.flipMinListed or 0) > 0) then
    local unknown = 0
    for _, r in ipairs(data) do if r.listed == nil then unknown = unknown + 1 end end
    if unknown > 0 and not early then
      add(("%d without listing data"):format(unknown), "No listing data",
        "These rows stay even with Min listed on, because nobody knows how many are listed. Scan the AH with CraftRank.",
        ns.AH.IsOpen() and "Click: open CraftRank's AH tab" or "Click: how to scan", actNoListing(unknown))
    end
  end
  do
    local st = ns.Market.Stats()
    add(st.last and ("market scan " .. ns.FormatAge(ns.Now() - st.last)) or "no market scan yet", "Market scan",
      st.last and ("The last CraftRank scan of the auction house: " .. st.items .. " of " .. st.tracked .. " tracked items were listed.")
        or "Listed counts and CraftRank's own prices need a scan: auction house, CraftRank tab.",
      ns.AH.IsOpen() and "Click: open CraftRank's AH tab" or "Click: when and how to scan", actMarket)
  end
  if not flips then
    hiddenPart("missing", missing, ("%d need more materials"):format(missing), ("%d needing more materials shown"):format(missing),
      "Crafts you cannot make from your bags and bank (Mats in bags).")
  else
    add("vendor data " .. (ns.VendorDB.HasLive() and "TylesserData (live)" or (ns.vendorDB.built or "bundled")), "Vendor data",
      "Where vendor prices and positions come from.", "Click: the data layers", actVendorData)
  end
  return out
end

function refilter()
  local s = ns.db.settings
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
  local ignored
  data, ignored = applyFilters(cache.rows, flips)
  local held = craftsHeld(flips)
  if held then data, ignored = {}, 0 end

  -- the box follows the setting, but never overwrites what is being typed
  if frame.minListedBox and not frame.minListedBox:HasFocus() then
    frame.minListedBox:SetText(tostring((flips and s.flipMinListed or s.minListed) or 0))
  end
  syncHint()
  if ns.RefreshSettings then ns.RefreshSettings() end -- the settings panel (SettingsUI.lua) follows the settings too
  offset = math.max(0, math.min(offset, #data - ROWS))
  if scroll and FauxScrollFrame_Update then
    FauxScrollFrame_Update(scroll, #data, ROWS, ROW_H)
    scroll.ScrollBar:SetValue(offset * ROW_H)
  end
  updateHeaders(flips)
  for _, w in ipairs(craftOnly) do w:SetShown(not flips) end
  for _, w in ipairs(flipOnly) do w:SetShown(flips) end
  for _, w in ipairs(listTabs) do w:Show() end
  syncTabs(flips and 2 or 1)
  render()
  if not flips then ns.UpdateShoppingList(data) end
  if #data == 0 then
    showOnboarding(flips, raw, skipped, hidden, missing, quiet, cut, held)
    if held then
      setStatus({ { text = "prices: |cffff4040no prices yet|r", title = "Prices",
        body = "No price source found: scan the auction house with CraftRank, or use Auctioneer or Auctionator. The crafts list appears with the first prices.",
        hint = "Click: where the prices come from", click = actPrices } })
    else
      setStatus({ { text = flips and "No vendor flips to show." or "No crafts to show." } })
    end
    return
  end
  frame.onboard:Hide()
  setStatus(statusParts(flips, skipped, hidden, missing, quiet, cut, ignored))
end

-- Search box (Blizzard's SearchBoxTemplate) and profession dropdown (WowStyle1DropdownTemplate).
local function buildFilters()
  local box = CreateFrame("EditBox", nil, frame, "SearchBoxTemplate")
  box:SetSize(170, 20)
  box:SetPoint("TOPLEFT", 18, -30)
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
    dd:SetPoint("TOPLEFT", 200, -28)
    profDropdown = dd
    frame.profDropdown = dd
    craftOnly[#craftOnly + 1] = dd
  else
    -- Fallback: a button that cycles through the professions.
    local b = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
    b:SetSize(170, 22)
    b:SetPoint("TOPLEFT", 200, -28)
    ns.OnClick(b, function()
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
          ns.OnClick(b, function() sortBy(c.key); return "tab" end)
          ns.OnHover(b, function(tt)
            local mode = curLayout or "crafts"
            local col = layouts[mode].byKey[c.key]
            local hint = HEADER_HINT[c.key] and HEADER_HINT[c.key][mode] or (col and col.title:lower()) or c.key
            tt:AddLine(col and col.title or c.title, 1, 1, 1)
            local help = columnHelp(c.key, mode)
            if help then tt:AddLine(help, 0.8, 0.8, 0.8, true) end
            tt:AddLine("Click to sort by " .. hint .. ", click again to reverse.", 0.4, 1, 0.4, true)
          end, "ANCHOR_TOP")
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
    for key, z in pairs(row.zones) do
      local col = L.byKey[key]
      if col then
        z:ClearAllPoints()
        z:SetPoint("LEFT", row, "LEFT", col.x - 10, 0)
        z:SetWidth(col.w - 6)
        z:Show()
      else
        z:Hide()
      end
    end
  end
end

-- Escape. CraftRank puts ONE name on UISpecialFrames, ONCE, and only appends it: "CraftRankEscape", an invisible frame
-- that is shown while one of our windows is open and the tour is not running. Escape (CloseSpecialWindows) hides it;
-- its OnHide closes the topmost of our windows (shopping list, then settings, then the main window) and the frame is
-- shown again while one is still open.
-- Never remove, reorder or re-insert entries of UISpecialFrames (0.26.3 and older did, on every open and close):
-- table.remove shifts Blizzard's own entries into slots written by addon code, CloseSpecialWindows then reads them and
-- hides Blizzard's panels from tainted code, and every Escape that closed a window was blocked.
-- While the tour runs the frame is hidden: a Blizzard panel that opens (it calls CloseSpecialWindows) closes neither
-- the tour nor the window, and Escape opens the game menu as usual. The callout itself is never listed.
local escape, escapeSyncing
local function escapeTarget()
  if ns.Tour and ns.Tour.active then return nil end
  local shop, set = CraftRankShopFrame, CraftRankSettingsFrame
  if shop and shop:IsShown() then return shop end
  if set and set:IsShown() then return set end
  if frame and frame:IsShown() then return frame end
end

-- The name of the window the next Escape closes, or nil.
function ns.EscapeTarget()
  local t = escapeTarget()
  return t and t:GetName() or nil
end

local function syncEscapeNow()
  if not escape then return end
  escapeSyncing = true
  if escapeTarget() then escape:Show() else escape:Hide() end
  escapeSyncing = false
end

-- Right away (a panel opening in the same frame finds the window) and once more a frame later (after a chain of hides).
function ns.SyncEscape()
  syncEscapeNow()
  ns.After(0, syncEscapeNow, "escape sync")
end

local function buildEscape()
  escape = CreateFrame("Frame", "CraftRankEscape", UIParent)
  escape:Hide()
  ns.OnScript(escape, "OnHide", function()
    if escapeSyncing then return end
    local t = escapeTarget()
    if t then t:Hide() end
    ns.SyncEscape()
  end)
  tinsert(UISpecialFrames, "CraftRankEscape")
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

-- Switches the tab (Crafts, Vendor flips, Leveling, Cooldowns). False when it is already the selected one.
function switchMode(mode)
  if ns.db.settings.mode == mode then return false end
  ns.db.settings.mode = mode
  ns.HideShoppingList()
  ns.ClearSelection()
  ns.ResetTempShow()
  scrollTo(0)
  ns.RefreshUI(true)
  return true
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
  buildEscape()
  ns.ApplySavedPosition()

  local title = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  title:SetPoint("TOP", 0, -5)
  title:SetText("CraftRank " .. ns.version)

  -- ? in the title bar: starts the guided tour (Tour.lua) again.
  local tourBtn = CreateFrame("Button", "CraftRankTourButton", frame, "UIPanelButtonTemplate")
  tourBtn:SetSize(22, 20)
  tourBtn:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -28, -3)
  tourBtn:SetText("?")
  ns.OnClick(tourBtn, function() if ns.Tour then ns.Tour.Start() end end)
  ns.OnHover(tourBtn, function(tt)
    tt:AddLine("Guided tour", 1, 1, 1)
    tt:AddLine("Shows where everything is, step by step. /crank tour does the same.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_BOTTOM")
  frame.tourBtn = tourBtn

  -- Settings in the title bar: opens the settings panel (SettingsUI.lua) next to the window.
  local setBtn = CreateFrame("Button", "CraftRankSettingsButton", frame, "UIPanelButtonTemplate")
  setBtn:SetSize(62, 20)
  setBtn:SetPoint("TOPRIGHT", frame, "TOPRIGHT", -54, -3)
  setBtn:SetText("Settings")
  ns.OnClick(setBtn, function() if ns.ToggleSettings then ns.ToggleSettings() end end)
  ns.OnHover(setBtn, function(tt)
    tt:AddLine("Settings", 1, 1, 1)
    tt:AddLine("The filters and options of every tab: Only profitable, Use sub-crafts, Include unlearned, Mats in bags, vendor flip limits, Leveling options. /crank settings does the same.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_BOTTOM")
  frame.settingsBtn = setBtn

  -- The checkboxes and the boxes that are set once (Only profitable, Use sub-crafts, Min profit ...) are in the settings
  -- panel (SettingsUI.lua, the Settings button). The page keeps what is used every time: search, profession, Min listed.
  -- Min listed is one box on both list tabs: it edits minListed on Crafts and flipMinListed on Vendor flips.
  local function minKey() return ns.db.settings.mode == "flips" and "flipMinListed" or "minListed" end
  local minLabel = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  minLabel:SetPoint("TOPLEFT", frame, "TOPLEFT", 400, -35)
  minLabel:SetText("Min listed")
  local mbox = CreateFrame("EditBox", nil, frame, "InputBoxTemplate")
  mbox:SetSize(52, 20)
  mbox:SetPoint("LEFT", minLabel, "RIGHT", 10, 0)
  mbox:SetAutoFocus(false)
  mbox:SetNumeric(true)
  mbox:SetMaxLetters(6)
  mbox:SetText(tostring(ns.db.settings[minKey()] or 0))
  local function commitMin(self)
    local st, key = ns.db.settings, minKey()
    local n = tonumber(self:GetText())
    if n and n >= 0 then
      n = math.min(math.floor(n), 999999)
      if n ~= st[key] then
        st[key] = n
        ns.SettingsChanged()
      end
    end
    self:SetText(tostring(st[key] or 0)) -- invalid input goes back to the saved value
    self:ClearFocus()
  end
  ns.OnScript(mbox, "OnEnterPressed", commitMin)
  ns.OnScript(mbox, "OnEditFocusLost", commitMin)
  ns.OnScript(mbox, "OnEscapePressed", function(self) self:SetText(tostring(ns.db.settings[minKey()] or 0)); self:ClearFocus() end)
  ns.OnScript(mbox, "OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_TOP")
    GameTooltip:AddLine("Min listed", 1, 1, 1)
    if minKey() == "flipMinListed" then
      GameTooltip:AddLine("Hide flips with fewer than this many listed on the AH (latest market scan). 0 turns it off. Items without listing data stay. The Crafts tab has its own.", 0.8, 0.8, 0.8, true)
    else
      GameTooltip:AddLine("Hide crafts with fewer than this many listed on the AH (latest market scan). Few listed usually means few buyers, so such items may not sell. 0 turns it off. Crafts without listing data stay. The Vendor flips tab has its own.", 0.8, 0.8, 0.8, true)
    end
    GameTooltip:Show()
  end)
  ns.OnScript(mbox, "OnLeave", function() GameTooltip:Hide() end)
  listTabs[#listTabs + 1] = minLabel
  listTabs[#listTabs + 1] = mbox
  mbox.labelFS = minLabel
  frame.minListedBox = mbox
  -- A permanent hint next to the box: why Min listed exists (few listed usually means few buyers).
  do
    local hint = CreateFrame("Frame", "CraftRankMinListedHint", frame)
    hint:SetSize(20, 20)
    hint:SetPoint("LEFT", frame.minListedBox, "RIGHT", 4, 0)
    hint:EnableMouse(true)
    local fs = hint:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    fs:SetPoint("CENTER")
    fs:SetText("(?)")
    ns.OnHover(hint, function(tt)
      tt:AddLine("Listed and Min listed", 1, 1, 1)
      tt:AddLine(ns.MIN_LISTED_HELP, 0.8, 0.8, 0.8, true)
    end, "ANCHOR_TOP")
    craftOnly[#craftOnly + 1] = hint
    frame.minListedHint = hint
  end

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
    ns.OnClick(t, function(self)
      if not switchMode(TAB_MODES[self:GetID()] or "crafts") then return false end
      return "tab"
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
    sf:SetFrameLevel((tonumber(frame:GetFrameLevel()) or 1) + 1)
    sf:SetPoint("TOPLEFT", 10, -96)
    sf:SetSize(width - 8, ROWS * ROW_H)
    ns.OnScript(sf, "OnVerticalScroll", function(self, value)
      FauxScrollFrame_OnVerticalScroll(self, value, ROW_H, function(s)
        offset = FauxScrollFrame_GetOffset(s)
        render()
      end)
    end)
  end

  local rowLevel = (tonumber(frame:GetFrameLevel()) or 1) + 3 -- above the scroll frame that lies behind the rows
  for i = 1, ROWS do
    local row = CreateFrame("Button", nil, frame)
    row.craftRankOwned = true -- tells the item tooltip hook to stay out of our own tooltips
    row:SetSize(width - 8, ROW_H)
    row:SetPoint("TOPLEFT", 10, -96 - (i - 1) * ROW_H)
    row:SetFrameLevel(rowLevel)
    if i % 2 == 0 then
      local bg = row:CreateTexture(nil, "BACKGROUND")
      bg:SetAllPoints()
      bg:SetColorTexture(1, 1, 1, 0.03)
    end
    local sel = row:CreateTexture(nil, "BORDER") -- the selected row
    sel:SetAllPoints()
    sel:SetColorTexture(1, 0.82, 0, 0.18)
    sel:Hide()
    row.sel = sel
    ns.AddHighlight(row)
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
    ns.OnHover(row, function(_, self) return showRowTooltip(self) end)
    ns.OnClick(row, function(self) return rowLeft(self) end, function(self) return openRowMenu(self) end, "row click")
    -- hover zones over the item, vendor, seen and listed cells: their own tooltips, the clicks do what the row does
    row.zones = {}
    for _, key in ipairs({ "item", "vendor", "seen", "listed" }) do
      local z = CreateFrame("Button", nil, row)
      z:SetHeight(ROW_H)
      ns.OnClick(z, function() return rowLeft(row) end, function() return openRowMenu(row) end, "row zone click")
      ns.OnHover(z, function(tt, self)
        local d = row.data
        if d then ZONE_TIPS[key](tt, d) end
      end, "ANCHOR_RIGHT", row)
      row.zones[key] = z
    end
    rowFrames[i] = row
  end

  frame:EnableMouseWheel(true)
  ns.OnScript(frame, "OnMouseWheel", function(_, delta) scrollTo(offset - delta * 3) end)

  -- Onboarding checklist in the list area while there is nothing to list (clickable steps, then why)
  local onboard = CreateFrame("Frame", nil, frame)
  onboard:SetAllPoints()
  onboard:Hide()
  onboard.title = onboard:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  onboard.title:SetPoint("TOPLEFT", frame, "TOPLEFT", 40, -112)
  onboard.title:SetText("Getting started")
  onboard.lines = makeStepLines(onboard, 4, "GameFontHighlight", 34, 36, -134, 36)
  onboard.why = onboard:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  onboard.why:SetPoint("TOPLEFT", frame, "TOPLEFT", 40, -250)
  onboard.why:SetWidth(width - 48)
  onboard.why:SetJustifyH("LEFT")
  onboard.why:SetJustifyV("TOP")
  frame.onboard = onboard

  -- One line under the filters that says what to do next, only until the first prices exist.
  local hint = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  hint:SetPoint("TOPLEFT", frame, "TOPLEFT", 20, -60)
  hint:SetTextColor(0.62, 0.78, 1)
  hint:SetJustifyH("LEFT")
  hint:Hide()
  frame.nextHint = hint

  buildStatusBar(frame, width + 42 - 14 - 154)

  -- Scan auction house (the same name as the big button on the AH tab): only while the auction house is open, and only by clicking it.
  local scanBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  scanBtn:SetSize(136, 20)
  scanBtn:SetPoint("BOTTOMRIGHT", -12, 6)
  scanBtn:SetText("Scan auction house")
  ns.OnClick(scanBtn, function() ns.Market.RequestScan() end)
  ns.OnHover(scanBtn, function(tt)
    tt:AddLine("Reads the whole auction house list once to see how much of each item is listed and how it sells between scans.", 1, 1, 1, true)
    if not ns.Market.Available() then tt:AddLine("This client has no full scan.", 1, 0.5, 0.25) end
    if ns.Market.Scanning() or ns.Market.Waiting() then tt:AddLine("A scan is running.", 1, 0.5, 0.25) end
  end, "ANCHOR_TOP")
  frame.scanBtn = scanBtn

  -- Invisible frames the tour (Tour.lua) points at: groups of controls that are no single frame.
  local function region(key, tl, tlPoint, br, brPoint, ox1, oy1, ox2, oy2)
    local r = CreateFrame("Frame", nil, frame)
    r:EnableMouse(false)
    r:SetPoint("TOPLEFT", tl, tlPoint, ox1, oy1)
    r:SetPoint("BOTTOMRIGHT", br, brPoint, ox2, oy2)
    frame.tourRegions[key] = r
  end
  frame.tourRegions = {}
  region("minListed", frame.minListedBox.labelFS, "TOPLEFT", frame.minListedHint, "BOTTOMRIGHT", -3, 6, 1, -4)
  region("list", frame, "TOPLEFT", frame, "TOPRIGHT", 10, -78, -30, -96 - 3 * ROW_H) -- the headers and the first rows

  -- Item names load lazily; redraw once they arrive.
  local redraw = ns.Debounce(0.3, function() if frame:IsShown() then render() end end, "item info redraw")
  -- Only matters for the Mats in bags filter; one refresh per burst, prices untouched.
  local bagRefresh = ns.Debounce(1, function() if frame:IsShown() then ns.RefreshUI(true) end end, "bag refresh")
  frame:RegisterEvent("GET_ITEM_INFO_RECEIVED")
  frame:RegisterEvent("BAG_UPDATE_DELAYED")
  ns.OnScript(frame, "OnEvent", function(_, event)
    if event == "BAG_UPDATE_DELAYED" then
      local mode = ns.db.settings.mode
      if frame:IsShown() and (mode == "level" or mode == "cooldowns" or (ns.db.settings.matsInBags and mode ~= "flips")) then bagRefresh() end
      return
    end
    if frame:IsShown() then redraw() end
  end)
  ns.OnScript(frame, "OnShow", function()
    -- Prices read within the last minute are good enough when only reopening the window.
    ns.RefreshUI(true)
    ns.SyncEscape()
    if ns.AHTabUpdate then ns.AHTabUpdate() end
    if ns.Tour then ns.Tour.MaybeStart() end -- the first time the window opens
  end)
  ns.OnScript(frame, "OnHide", function()
    -- Hidden itself (closed, toggled): the tour ends but is offered again. Hidden only because UIParent is (Alt+Z): the
    -- window is still "shown", the tour is hidden with it and comes back with it.
    if ns.Tour and not frame:IsShown() then ns.Tour.Stop("closed") end
    if ns.HideSettings then ns.HideSettings() end
    ns.HideShoppingList(); ns.ClearSelection(); ns.ResetTempShow(); ns.SyncEscape(); if ns.AHTabUpdate then ns.AHTabUpdate() end end)
  frame:Hide()
end

-- The Leveling tab (LevelUI.lua) replaces the list area: everything the Crafts and Vendor flips tabs show there is hidden
-- while it is selected and comes back with the next refresh of those tabs.
function ns.SetLevelMode(on)
  on = on and true or false
  if not frame or on == levelOn then return end
  levelOn = on
  if on then
    for _, obj in pairs(headerObjs) do obj:Hide() end
    for _, row in ipairs(rowFrames) do row:Hide() end
    if scroll then scroll:Hide() end
    frame.onboard:Hide()
    if frame.nextHint then frame.nextHint:Hide() end
    for _, w in ipairs(craftOnly) do w:Hide() end
    for _, w in ipairs(flipOnly) do w:Hide() end
    for _, w in ipairs(listTabs) do w:Hide() end
    if frame.searchBox then frame.searchBox:Hide() end
  else
    if frame.searchBox then frame.searchBox:Show() end
    curLayout = nil -- headers and zones are placed (and shown) again by the next refresh
    if ns.LevelHide then ns.LevelHide() end
    if ns.CooldownHide then ns.CooldownHide() end
  end
end

-- What LevelUI.lua needs from this file.
ns.UI = {
  Frame = function() return frame end,
  SetStatus = function(parts) return setStatus(parts) end,
  SyncTabs = function(i) return syncTabs(i) end,
  Width = function() local n = 0 for _, c in ipairs(FLIP_COLS) do n = n + c.w end return n end,
  actPrices = actPrices, actMarket = actMarket, actRecipes = actRecipes, openScanTab = openScanTab,
  -- for the tour (Tour.lua)
  Region = function(key) return frame and frame.tourRegions and frame.tourRegions[key] end,
  Header = function(key) local h = headerObjs[key]; if h and h:IsShown() then return h end end,
  Tab = function(i) return tabs[i] end,
  ShowCrafts = function() return switchMode("crafts") end,
  -- Selects the first craft row (what a left-click does) so its shopping list opens. True when the list is shown.
  OpenFirstShoppingList = function()
    if not frame then return false end
    local panel = CraftRankShopFrame
    if panel and panel:IsShown() then return true end
    for _, row in ipairs(rowFrames) do
      if row:IsShown() and row.data and row.data.kind == "craft" then
        rowLeft(row)
        return CraftRankShopFrame ~= nil and CraftRankShopFrame:IsShown()
      end
    end
    return false
  end,
  CraftsHeld = function() return craftsHeld(false) end,
  HasCraftRows = function()
    if ns.db.settings.mode ~= "crafts" then return cache ~= nil and not cache.flips and #cache.rows > 0 end
    for _, row in ipairs(rowFrames) do
      if row:IsShown() and row.data and row.data.kind == "craft" then return true end
    end
    return false
  end,
}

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
