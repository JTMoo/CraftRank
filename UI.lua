local _, ns = ...

local ROWS, ROW_H = 18, 20
local COLS = {
  { key = "rank",   title = "#",          w = 30,  justify = "RIGHT" },
  { key = "item",   title = "Item",       w = 216, justify = "LEFT" },
  { key = "prof",   title = "Profession", w = 100, justify = "LEFT" },
  { key = "cost",   title = "Cost",       w = 100, justify = "RIGHT" },
  { key = "sell",   title = "Sells for",  w = 100, justify = "RIGHT" },
  { key = "seen",   title = "Seen",       w = 44,  justify = "RIGHT" },
  { key = "profit", title = "Profit",     w = 100, justify = "RIGHT" },
  { key = "margin", title = "Margin",     w = 60,  justify = "RIGHT" },
}

local frame, rowFrames, data, offset, statusText = nil, {}, {}, 0, nil
local headers, craftOnly = {}, {}

local fmtCount = ns.FormatCount

-- "Seen" cell: how often the AH price source saw the item. Unknown (no count) shows a dash.
local function seenText(d)
  if d.seen == nil then return "|cff808080-|r" end
  local color = d.seen < (ns.db.settings.minSeen or 5) and "|cffff8040" or "|cffffffff"
  return color .. fmtCount(d.seen) .. "|r"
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
  end
end

-- Adds the reagent tree of one craft to the tooltip. `batches` scales counts for sub-crafts.
local function addTree(parts, batches, indent)
  for _, p in ipairs(parts) do
    local qty = p.count * batches
    local color = p.source == "Craft" and "|cff66ccff" or (p.source == "Vendor" and "|cffffd100" or "|cffffffff")
    GameTooltip:AddDoubleLine(
      ("%s%s x %s %s(%s)|r"):format(indent, fmtCount(qty), ns.ItemName(p.itemID), color, p.source),
      ns.Money(p.unit * qty), 1, 1, 1, 1, 1, 1)
    if p.sub then
      addTree(p.sub.parts, qty / p.sub.yield, indent .. "    ")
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
    GameTooltip:AddDoubleLine("  " .. fc .. w.name .. "|r", where, 1, 1, 1, 0.7, 0.7, 0.7)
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
  GameTooltip:AddDoubleLine("Vendor price (each)", ns.Money(d.costTotal), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddDoubleLine("AH price after 5% cut", ns.Money(d.net), 1, 0.82, 0, 1, 1, 1)
  addSeenLine(d)
  GameTooltip:AddDoubleLine("Profit per item", ns.Money(d.profit), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddLine("Check AH volume before buying many: a high price may sell slowly.", 0.5, 0.5, 0.5, true)
  GameTooltip:AddLine("Shift-click to link the item.", 0.5, 0.5, 0.5)
  GameTooltip:Show()
end

local function showRowTooltip(row)
  local d = row.data
  if not d then return end
  if d.kind == "flip" then return showFlipTooltip(row, d) end
  GameTooltip:SetOwner(row, "ANCHOR_RIGHT")
  GameTooltip:SetItemByID(d.recipe.output)
  GameTooltip:AddLine(" ")
  GameTooltip:AddLine(("Recipe: %s%s"):format(d.recipe.name,
    d.recipe.learned and "" or " |cffff4040(not learned)|r"))
  GameTooltip:AddDoubleLine("Yield per craft", fmtCount(d.yield), 1, 1, 1, 1, 1, 1)
  GameTooltip:AddLine("Materials (cheapest source each):", 1, 0.82, 0)
  addTree(d.cost.parts, 1, "  ")
  GameTooltip:AddDoubleLine("Total cost", ns.Money(d.cost.total), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddDoubleLine(d.via == "AH" and "Sells for (after 5% AH cut)" or "Sells to vendor for",
    ns.Money(d.net), 1, 0.82, 0, 1, 1, 1)
  addSeenLine(d)
  GameTooltip:AddDoubleLine("Profit per craft", ns.Money(d.profit), 1, 0.82, 0, 1, 1, 1)
  GameTooltip:AddLine("Right-click: shopping list.", 0.4, 1, 0.4)
  GameTooltip:AddLine("Shift-click to link the item.", 0.5, 0.5, 0.5)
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
      local q = C_Item.GetItemQualityByID(d.itemID)
      local hex = q and select(4, C_Item.GetItemQualityColor(q)) or "ffffffff"
      local name = ns.ItemName(d.itemID)
      if d.yield ~= 1 then name = name .. " x" .. fmtCount(d.yield) end
      if d.recipe and not d.recipe.learned then name = name .. " |cffff4040*|r" end
      if d.vendor and d.vendor.limited then name = name .. " |cffff8040(L)|r" end
      row.cells.item:SetText("|c" .. hex .. name .. "|r")
      row.cells.prof:SetText(d.col3)
      row.cells.cost:SetText(ns.Money(d.costTotal))
      row.cells.sell:SetText(ns.Money(d.net) .. (d.via == "Vendor" and " |cffffd100V|r" or ""))
      row.cells.seen:SetText(seenText(d))
      row.cells.profit:SetText(ns.Money(d.profit))
      local m = math.floor(d.margin * 100 + 0.5)
      row.cells.margin:SetText((m >= 0 and "|cff40ff40" or "|cffff4040") .. m .. "%|r")
      row:Show()
    else
      row:Hide()
    end
  end
end

function ns.RefreshUI()
  if not frame or not frame:IsShown() then return end
  local flips = ns.db.settings.mode == "flips"
  local skipped, hidden
  if flips then data, skipped, hidden = ns.RankFlips() else data, skipped, hidden = ns.Rank() end
  if frame.rareLabel then
    frame.rareLabel:SetText(("Hide rarely seen (under %d)"):format(ns.db.settings.minSeen or 5))
  end
  offset = math.max(0, math.min(offset, #data - ROWS))
  headers.prof:SetText(flips and "Vendor" or "Profession")
  headers.cost:SetText(flips and "Vendor price" or "Cost")
  for _, w in ipairs(craftOnly) do w:SetShown(not flips) end
  if frame.modeBtn then frame.modeBtn:SetText(flips and "Show: Vendor flips" or "Show: Crafts") end
  render()
  if not flips then ns.UpdateShoppingList(data) end
  if #data == 0 then
    statusText:SetText(flips and "No vendor flips found. Scan the AH with Auctioneer first."
      or "No crafts yet. Scan the AH, then open your profession windows.")
    return
  end
  local src = ns.Prices.SourceName() or "|cffff4040no price addon found|r"
  local parts = { ("%d %s"):format(#data, flips and "vendor items" or "crafts"), "prices: " .. src }
  if skipped > 0 then parts[#parts + 1] = ("%d skipped (no price)"):format(skipped) end
  if hidden > 0 then parts[#parts + 1] = ("%d hidden (rarely seen)"):format(hidden) end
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
  cb:SetScript("OnClick", function(self)
    ns.db.settings[key] = self:GetChecked() and true or false
    ns.RefreshUI()
  end)
  return cb
end

local function build()
  local width = 20
  for _, c in ipairs(COLS) do width = width + c.w end

  frame = CreateFrame("Frame", "CraftRankFrame", UIParent, "BasicFrameTemplateWithInset")
  frame:SetSize(width + 20, 132 + ROWS * ROW_H)
  frame:SetPoint("CENTER")
  frame:SetMovable(true)
  frame:EnableMouse(true)
  frame:RegisterForDrag("LeftButton")
  frame:SetScript("OnDragStart", frame.StartMoving)
  frame:SetScript("OnDragStop", frame.StopMovingOrSizing)
  frame:SetClampedToScreen(true)
  frame:SetFrameStrata("HIGH")
  tinsert(UISpecialFrames, "CraftRankFrame")

  local title = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  title:SetPoint("TOP", 0, -5)
  title:SetText("CraftRank")

  makeCheck(frame, "Only profitable", "onlyProfitable", 12)
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Use sub-crafts", "useSubCrafts", 140)
  craftOnly[#craftOnly + 1] = makeCheck(frame, "Include unlearned", "includeUnlearned", 265)

  local rare = makeCheck(frame, "", "hideRare", 12, -52)
  frame.rareLabel = rare.label

  local modeBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  modeBtn:SetSize(140, 22)
  modeBtn:SetPoint("TOPRIGHT", -235, -29)
  modeBtn:SetScript("OnClick", function()
    ns.db.settings.mode = ns.db.settings.mode == "flips" and "crafts" or "flips"
    ns.HideShoppingList()
    offset = 0
    ns.RefreshUI()
  end)
  frame.modeBtn = modeBtn

  local sortBtn = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  sortBtn:SetSize(130, 22)
  sortBtn:SetPoint("TOPRIGHT", -100, -29)
  local function sortLabel()
    sortBtn:SetText(ns.db.settings.sortBy == "margin" and "Sort: Margin %" or "Sort: Profit")
  end
  sortLabel()
  sortBtn:SetScript("OnClick", function()
    ns.db.settings.sortBy = ns.db.settings.sortBy == "margin" and "profit" or "margin"
    sortLabel()
    offset = 0
    ns.RefreshUI()
  end)

  local refresh = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
  refresh:SetSize(80, 22)
  refresh:SetPoint("TOPRIGHT", -14, -29)
  refresh:SetText("Refresh")
  refresh:SetScript("OnClick", ns.RefreshUI)

  -- Column headers
  local x = 14
  for _, c in ipairs(COLS) do
    local h = frame:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    h:SetPoint("TOPLEFT", x, -82)
    h:SetWidth(c.w - 6)
    h:SetJustifyH(c.justify)
    h:SetText(c.title)
    headers[c.key] = h
    x = x + c.w
  end

  for i = 1, ROWS do
    local row = CreateFrame("Button", nil, frame)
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
    row:SetScript("OnEnter", showRowTooltip)
    row:SetScript("OnLeave", function() GameTooltip:Hide() end)
    row:RegisterForClicks("LeftButtonUp", "RightButtonUp")
    row:SetScript("OnClick", function(self, button)
      local d = self.data
      if not d then return end
      if button == "RightButton" then
        if d.kind == "craft" then ns.ShowShoppingList(d, frame) end
      elseif IsShiftKeyDown() then
        local link = select(2, C_Item.GetItemInfo(d.itemID))
        if link and ChatEdit_InsertLink then ChatEdit_InsertLink(link) end
      elseif d.kind == "flip" and #d.where > 0 then
        d.pinIndex = (d.pinIndex or 0) % #d.where + 1
        ns.VendorDB.Pin(d.where[d.pinIndex], ns.ItemName(d.itemID))
      end
    end)
    rowFrames[i] = row
  end

  frame:EnableMouseWheel(true)
  frame:SetScript("OnMouseWheel", function(_, delta)
    offset = math.max(0, math.min(offset - delta * 3, #data - ROWS))
    render()
  end)

  statusText = frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  statusText:SetPoint("BOTTOMLEFT", 14, 10)
  statusText:SetPoint("BOTTOMRIGHT", -14, 10)
  statusText:SetJustifyH("LEFT")

  -- Item names load lazily; redraw once they arrive.
  local pending = false
  frame:RegisterEvent("GET_ITEM_INFO_RECEIVED")
  frame:SetScript("OnEvent", function()
    if pending then return end
    pending = true
    C_Timer.After(0.3, function() pending = false; render() end)
  end)
  frame:SetScript("OnShow", ns.RefreshUI)
  frame:Hide()
end

function ns.ToggleUI()
  if not frame then build() end
  frame:SetShown(not frame:IsShown())
end
