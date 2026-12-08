local _, ns = ...

-- Shopping list panel: attached to the right edge of the main window.
-- Opened with a right-click on a craft row. Shows what to buy for N crafts, minus what you own.

local LINES, LINE_H = 16, 18
local COLS = {
  { key = "item",   title = "Material", w = 140, justify = "LEFT" },
  { key = "need",   title = "Need",     w = 38,  justify = "RIGHT" },
  { key = "have",   title = "Have",     w = 38,  justify = "RIGHT" },
  { key = "buy",    title = "Buy",      w = 38,  justify = "RIGHT" },
  { key = "source", title = "From",     w = 140, justify = "LEFT" },
  { key = "cost",   title = "Cost",     w = 80,  justify = "RIGHT" },
}

local panel, lineFrames = nil, {}
-- plan: itemIDs that were in the Auction house group when the list was opened, so a line stays
-- in that group with a check once the bags hold enough.
local state = { row = nil, crafts = 1, plan = nil, lastUsed = nil, cursor = nil }
local list
local CHECK = "|A:common-icon-checkmark:12:12|a "
local HINT_MINUTES = 30

local function now() return GetTime and GetTime() or 0 end

-- Keeps AH lines you have filled in the Auction house group, marked done.
local function applyPlan()
  if not state.plan then
    state.plan = {}
    for _, g in ipairs(list.groups) do
      if g.kind == "ah" then for _, m in ipairs(g.items) do state.plan[m.itemID] = true end end
    end
    return
  end
  local ah, owned
  for _, g in ipairs(list.groups) do
    if g.kind == "ah" then ah = g elseif g.kind == "owned" then owned = g end
  end
  if not owned then return end
  local keep = {}
  for _, m in ipairs(owned.items) do
    if state.plan[m.itemID] and m.buy == 0 then
      if not ah then
        ah = { kind = "ah", title = "Auction house", cost = 0, items = {} }
        table.insert(list.groups, 1, ah)
      end
      m.done = true
      ah.items[#ah.items + 1] = m
    else
      keep[#keep + 1] = m
    end
  end
  owned.items = keep
  if #keep == 0 then
    for i, g in ipairs(list.groups) do if g == owned then table.remove(list.groups, i); break end end
  end
end

-- Auction house lines still to buy, in list order.
local function pendingAH()
  local out = {}
  for _, g in ipairs(list and list.groups or {}) do
    if g.kind == "ah" then
      for _, m in ipairs(g.items) do if not m.done and m.buy > 0 then out[#out + 1] = m end end
    end
  end
  return out
end

local function itemColor(itemID)
  local q = C_Item.GetItemQualityByID(itemID)
  return q and select(4, C_Item.GetItemQualityColor(q)) or "ffffffff"
end

local function showLineTooltip(line)
  local g = line.group
  if g then
    GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
    local away = ns.VendorDB.Away(g.where)
    GameTooltip:AddLine(g.title .. (g.zone and (", " .. g.zone) or "") .. (away and (", " .. away) or ""), 1, 0.82, 0)
    if g.where then
      GameTooltip:AddLine("Click: map pin to this vendor", 0.4, 1, 0.4)
    end
    GameTooltip:Show()
    return
  end
  local st = line.step
  if st then
    GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
    GameTooltip:SetItemByID(st.itemID)
    GameTooltip:AddLine(" ")
    local who = st.crafters and #st.crafters > 0 and table.concat(st.crafters, ", ") or "?"
    GameTooltip:AddDoubleLine("Craft it with", who .. (st.mine and "" or " (alt)"), 1, 0.82, 0, 0.7, 0.9, 1)
    GameTooltip:Show()
    return
  end
  local m = line.mat
  if not m then return end
  GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
  GameTooltip:SetItemByID(m.itemID)
  if line.pinTarget then
    GameTooltip:AddLine(" ")
    GameTooltip:AddLine("Click: map pin to " .. (line.pinTarget.name or "the vendor"), 0.4, 1, 0.4)
  elseif line.searchItem and ns.AH.IsOpen() then
    GameTooltip:AddLine(" ")
    GameTooltip:AddLine("Click: search the auction house", 0.4, 1, 0.4)
  end
  GameTooltip:Show()
end

local function render()
  if not panel or not state.row then return end
  list = ns.ShoppingList(state.row, state.crafts)
  applyPlan()
  state.lastUsed = now()
  panel.title:SetText(("Shopping list: %s"):format(ns.ItemName(state.row.itemID)))
  panel.makes:SetText(("makes about %s"):format(ns.FormatCount(list.makes)))

  -- One line per group header, material or craft step.
  local entries = {}
  for _, g in ipairs(list.groups) do
    entries[#entries + 1] = { group = g }
    for _, item in ipairs(g.items) do
      entries[#entries + 1] = g.kind == "craft" and { step = item, parent = g } or { mat = item, parent = g }
    end
  end
  local shown = #entries > LINES and LINES - 1 or #entries
  for i = 1, LINES do
    local line, e = lineFrames[i], entries[i]
    line.mat, line.step, line.group, line.pinTarget, line.searchItem = nil, nil, nil, nil, nil
    local c = line.cells
    if i <= shown and e then
      if e.group then
        local g = e.group
        line.group = g
        line.pinTarget = g.where
        local color = g.kind == "vendor" and "|cffffd100" or g.kind == "craft" and "|cff66ccff" or "|cffffffff"
        if g.kind == "owned" then color = "|cff808080" end
        c.item:SetText(color .. g.title .. "|r")
        c.need:SetText(""); c.have:SetText(""); c.buy:SetText("")
        local away = ns.VendorDB.Away(g.where)
        local place = g.zone and away and (g.zone .. " " .. away) or g.zone or away
        c.source:SetText(place and ("|cffb0b0b0" .. place .. "|r") or "")
        c.cost:SetText(g.cost and ns.Money(g.cost) or "")
      elseif e.mat then
        local m = e.mat
        line.mat = m
        line.pinTarget = e.parent.where
        local searchable = e.parent.kind == "ah" and not m.done
        if searchable then line.searchItem = m.itemID end
        c.item:SetText(("   %s|c%s%s|r"):format(m.done and CHECK or "", itemColor(m.itemID), ns.ItemName(m.itemID)))
        c.need:SetText(ns.FormatCount(m.need))
        c.have:SetText(m.have > 0 and ("|cff40ff40" .. ns.FormatCount(m.have) .. "|r") or "0")
        c.buy:SetText(m.buy > 0 and ns.FormatCount(m.buy) or "|cff808080-|r")
        c.source:SetText(searchable and ns.AH.IsOpen() and "|cff66ff66Search|r" or "")
        c.cost:SetText(m.buy > 0 and ns.Money(m.cost) or "|cff808080-|r")
      else
        local s = e.step
        local who = (not s.mine and s.crafters and s.crafters[1]) and (" (" .. s.crafters[1] .. ")") or ""
        line.step = s
        c.item:SetText(("   |cff66ccffCraft: %s%s|r"):format(ns.ItemName(s.itemID), who))
        c.need:SetText(ns.FormatCount(s.need))
        c.have:SetText(s.have > 0 and ("|cff40ff40" .. ns.FormatCount(s.have) .. "|r") or "0")
        c.buy:SetText(s.make > 0 and ns.FormatCount(s.output) or "|cff808080-|r")
        c.source:SetText(s.batches > 0 and ("|cff66ccff" .. s.batches .. (s.batches == 1 and " batch|r" or " batches|r")) or "|cff808080-|r")
        c.cost:SetText("|cff808080-|r")
      end
      line:Show()
    elseif i == shown + 1 and #entries > shown then
      c.item:SetText(("|cff808080and %d more (Print to chat)|r"):format(#entries - shown))
      for _, k in ipairs({ "need", "have", "buy", "source", "cost" }) do c[k]:SetText("") end
      line:Show()
    else
      line:Hide()
    end
  end

  local pending = #pendingAH()
  panel.searchNext:SetEnabled(pending > 0 and ns.AH.IsOpen())
  panel.hint:SetText(ns.AH.IsOpen() and "Auction house open: click a line or Search next." or "Click a vendor for a map pin.")
  panel.tBuy:SetText(ns.Money(list.buyCost))
  panel.tTotal:SetText(ns.Money(list.totalCost))
  panel.tSell:SetText(ns.Money(list.revenue))
  panel.tProfit:SetText(ns.Money(list.profit))
end

local function setCrafts(n)
  state.crafts = math.max(1, math.min(999, math.floor(n)))
  state.plan, state.cursor = nil, nil
  -- Remembered per recipe (1 is the default, so it needs no entry).
  if state.row and state.row.recipeID then
    ns.db.shopQty[state.row.recipeID] = state.crafts > 1 and state.crafts or nil
  end
  render()
end

local function build(parent)
  local width = 20
  for _, c in ipairs(COLS) do width = width + c.w end
  panel = CreateFrame("Frame", "CraftRankShopFrame", parent, "BasicFrameTemplateWithInset")
  panel:SetSize(width + 4, 150 + LINES * LINE_H + 70)
  panel:SetPoint("TOPLEFT", parent, "TOPRIGHT", 2, 0)
  panel:SetFrameStrata("HIGH")
  panel:EnableMouse(true)
  -- Escape closes this panel first, then the main window (see ns.SyncEscape in UI.lua).
  ns.OnScript(panel, "OnShow", function() ns.SyncEscape() end)
  ns.OnScript(panel, "OnHide", function() ns.SyncEscape() end)

  panel.title = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  panel.title:SetPoint("TOP", 0, -5)

  -- Quantity: number of crafts
  local label = panel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  label:SetPoint("TOPLEFT", 16, -34)
  label:SetText("Crafts")

  local minus = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  minus:SetSize(24, 22)
  minus:SetPoint("LEFT", label, "RIGHT", 10, 0)
  minus:SetText("-")

  local box = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
  box:SetSize(42, 22)
  box:SetPoint("LEFT", minus, "RIGHT", 8, 0)
  box:SetAutoFocus(false)
  box:SetNumeric(true)
  box:SetMaxLetters(3)
  box:SetJustifyH("CENTER")
  box:SetText("1")
  panel.box = box

  local plus = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  plus:SetSize(24, 22)
  plus:SetPoint("LEFT", box, "RIGHT", 4, 0)
  plus:SetText("+")

  panel.makes = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  panel.makes:SetPoint("LEFT", plus, "RIGHT", 12, 0)

  ns.OnScript(minus, "OnClick", function() setCrafts(state.crafts - 1); box:SetNumber(state.crafts) end)
  ns.OnScript(plus, "OnClick", function() setCrafts(state.crafts + 1); box:SetNumber(state.crafts) end)
  ns.OnScript(box, "OnTextChanged", function(self)
    local n = tonumber(self:GetText())
    if n and n >= 1 and n ~= state.crafts then setCrafts(n) end
  end)
  ns.OnScript(box, "OnEditFocusLost", function(self) self:SetNumber(state.crafts) end)
  ns.OnScript(box, "OnEnterPressed", function(self) self:ClearFocus() end)
  ns.OnScript(box, "OnEscapePressed", function(self) self:ClearFocus() end)

  -- Column headers
  local x = 12
  for _, c in ipairs(COLS) do
    local h = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    h:SetPoint("TOPLEFT", x, -64)
    h:SetWidth(c.w - 6)
    h:SetJustifyH(c.justify)
    h:SetText(c.title)
    x = x + c.w
  end

  for i = 1, LINES do
    local line = CreateFrame("Button", nil, panel)
    line.craftRankOwned = true
    line:SetSize(width - 10, LINE_H)
    line:SetPoint("TOPLEFT", 10, -78 - (i - 1) * LINE_H)
    local hl = line:CreateTexture(nil, "HIGHLIGHT")
    hl:SetAllPoints()
    hl:SetColorTexture(1, 1, 1, 0.08)
    line.cells = {}
    local cx = 2
    for _, c in ipairs(COLS) do
      local fs = line:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
      fs:SetPoint("LEFT", cx, 0)
      fs:SetWidth(c.w - 6)
      fs:SetJustifyH(c.justify)
      fs:SetWordWrap(false)
      line.cells[c.key] = fs
      cx = cx + c.w
    end
    ns.OnScript(line, "OnEnter", showLineTooltip)
    ns.OnScript(line, "OnLeave", function() GameTooltip:Hide() end)
    ns.OnScript(line, "OnClick", function(self)
      local m = self.mat
      if m and IsShiftKeyDown() then
        ns.InsertLink(m.itemID)
      elseif self.searchItem then
        state.cursor = self.searchItem
        ns.AH.Search(self.searchItem)
      elseif self.pinTarget then
        ns.VendorDB.Pin(self.pinTarget, m and ns.ItemName(m.itemID) or "shopping list")
      end
    end)
    lineFrames[i] = line
  end

  -- Totals
  local y = -78 - LINES * LINE_H - 10
  local function total(text, key)
    local l = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    l:SetPoint("TOPLEFT", 16, y)
    l:SetText(text)
    local v = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    v:SetPoint("TOPRIGHT", -16, y)
    v:SetJustifyH("RIGHT")
    panel[key] = v
    y = y - 14
  end
  total("Still to buy", "tBuy")
  total("All materials at market price", "tTotal")
  total("Sells for (after AH cut)", "tSell")
  total("Expected profit", "tProfit")

  local printBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  printBtn:SetSize(110, 22)
  printBtn:SetPoint("BOTTOMRIGHT", -14, 10)
  printBtn:SetText("Print to chat")
  ns.OnScript(printBtn, "OnClick", function() if list then ns.PrintShoppingList(list) end end)

  local nextBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  nextBtn:SetSize(100, 22)
  nextBtn:SetPoint("RIGHT", printBtn, "LEFT", -6, 0)
  nextBtn:SetText("Search next")
  ns.OnScript(nextBtn, "OnClick", function() ns.ShopSearchNext() end)
  panel.searchNext = nextBtn

  panel.hint = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  panel.hint:SetPoint("BOTTOMLEFT", 16, 14)

  -- Bags change while you shop: lines fill in as the materials arrive.
  local bagPending = false
  panel:RegisterEvent("BAG_UPDATE_DELAYED")
  ns.OnScript(panel, "OnEvent", function()
    if bagPending or not panel:IsShown() then return end
    bagPending = true
    ns.After(0.5, function() bagPending = false; if panel:IsShown() then render() end end, "shopping list refresh")
  end)
end

-- Builds the panel if needed and leaves it hidden (used by /crank selftest).
function ns.EnsureShoppingPanel(parent)
  if not panel then build(parent) end
  panel:Hide()
  return panel
end

-- Opens the panel for a ranked craft row.
function ns.ShowShoppingList(row, parent)
  if not row or row.kind ~= "craft" then return end
  if not panel then build(parent) end
  state.row, state.plan, state.cursor = row, nil, nil
  state.crafts = math.max(1, math.min(999, ns.db.shopQty[row.recipeID] or 1))
  panel.box:SetNumber(state.crafts)
  panel:Show()
  render()
end

function ns.HideShoppingList()
  if panel then panel:Hide() end
end

-- Called after the ranking was rebuilt: follow the same recipe in the new rows.
function ns.UpdateShoppingList(rows)
  if not panel or not panel:IsShown() or not state.row then return end
  for _, r in ipairs(rows) do
    if r.recipeID == state.row.recipeID then state.row = r; break end
  end
  render()
end

-- Searches the next Auction house line that still has to be bought (after the last one searched).
function ns.ShopSearchNext()
  if not list then return end
  local pending = #pendingAH() > 0 and pendingAH() or nil
  if not pending then
    ns.Print("Nothing left to buy at the auction house.")
    return
  end
  local pick = pending[1]
  if state.cursor then
    for i, m in ipairs(pending) do
      if m.itemID == state.cursor then pick = pending[i + 1] or pending[1]; break end
    end
  end
  state.cursor = pick.itemID
  ns.AH.Search(pick.itemID)
end

-- The auction house opened or closed: refresh the lines, and hint when a list was used recently.
function ns.ShopAHChanged(opened)
  if panel and panel:IsShown() then render(); return end
  if not (opened and state.row and state.lastUsed and now() - state.lastUsed < HINT_MINUTES * 60) then return end
  list = ns.ShoppingList(state.row, state.crafts)
  applyPlan()
  local n = #pendingAH()
  if n > 0 then
    ns.Print(("Shopping list for %s: %d item(s) to buy here. Right-click the craft to open it, then click Search next."):format(
      ns.ItemName(state.row.itemID), n))
  end
end
