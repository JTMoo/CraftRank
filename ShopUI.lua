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
local state = { row = nil, crafts = 1, plan = nil, lastUsed = nil, cursor = nil, route = nil }
local list
local CHECK = "|A:common-icon-checkmark:12:12|a "
local HINT_MINUTES = 30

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
    elseif g.kind == "learn" then -- a recipe bought at the auction house is searched like any other line
      for _, m in ipairs(g.items) do
        if m.kind == "ah" and m.itemID and not m.done and m.buy > 0 then out[#out + 1] = m end
      end
    end
  end
  return out
end

-- Vendor stops of the current list that can be pinned, nearest first (the group order).
local function routeStops()
  local out = {}
  for _, g in ipairs(list and list.groups or {}) do
    if g.kind == "vendor" and g.where and g.where.map then out[#out + 1] = g end
  end
  return out
end

local function nextStop()
  for _, g in ipairs(routeStops()) do
    if not state.route.visited[ns.VendorKey(g.where)] then return g end
  end
end

local function pinStop(g)
  state.route.current = ns.VendorKey(g.where)
  ns.VendorDB.Pin(g.where, "shopping list")
end

local function updateRouteButton()
  if not panel then return end
  panel.pinRoute:SetEnabled(#routeStops() > 0)
  panel.pinRoute:SetText(state.route and "Next stop" or "Pin route")
end

-- Pin route: pins the nearest vendor stop; click again (or open that vendor) for the next one.
function ns.PinRoute()
  if not (list and state.row) then return end
  local stops = routeStops()
  if #stops == 0 then
    ns.Print("No vendor stop with a known location in this list.")
    return
  end
  if not state.route then
    state.route = { visited = {} }
    local names = {}
    for i, g in ipairs(stops) do
      local place = ns.VendorDB.Place(g.where, ", ")
      names[i] = ("%d. %s%s"):format(i, g.title, place and (" (" .. place .. ")") or "")
    end
    ns.Print("Route: " .. table.concat(names, "  "))
  elseif state.route.current then
    state.route.visited[state.route.current] = true -- clicked again: on to the next stop
  end
  local g = nextStop()
  if not g then
    state.route = nil
    ns.Print("Route done. Click Pin route to start over.")
  else
    pinStop(g)
  end
  updateRouteButton()
end

-- A vendor window opened: when it is a stop of the route, tick it off and pin the next one.
function ns.RouteMerchantShown()
  local r = state.route
  if not (r and state.row) then return end
  list = ns.ShoppingList(state.row, state.crafts) -- bags may have changed since the panel was drawn
  applyPlan()
  local npcID, name = ns.UnitNpcID("npc"), UnitName("npc")
  local hit
  for _, g in ipairs(routeStops()) do
    local w = g.where
    if (npcID and w.npcID == npcID) or (not w.npcID and name and w.name == name) then hit = g; break end
  end
  if not hit then return end
  local key = ns.VendorKey(hit.where)
  r.visited[key] = true
  if r.current == key then
    local g = nextStop()
    if g then
      ns.Print(("Visited %s. Next stop: %s."):format(hit.title, g.title))
      pinStop(g)
    else
      state.route = nil
      ns.Print(("Visited %s. Route done."):format(hit.title))
    end
  end
  updateRouteButton()
end

-- Tooltip of the "Learn first" line: where the recipe comes from and what it costs.
local function showLearnTooltip(line, L)
  GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
  GameTooltip:AddLine("Learn: " .. L.name, 1, 0.82, 0)
  if L.plain and L.plain ~= "" then GameTooltip:AddLine(L.plain:gsub("\n", ", "), 0.7, 0.9, 1, true) end
  if L.done then
    GameTooltip:AddLine("The recipe item is in your bags: use it to learn the craft.", 0.4, 1, 0.4, true)
  elseif L.cost then
    GameTooltip:AddDoubleLine("Recipe cost", ns.Money(L.cost) .. " (" .. ns.DescribeAcquire(L.acq.best) .. ")", 1, 0.82, 0, 1, 1, 1)
    if list and list.payoff then
      GameTooltip:AddLine(("Pays off after %d craft%s."):format(list.payoff, list.payoff == 1 and "" or "s"), 0.4, 1, 0.4)
    end
  else
    GameTooltip:AddLine("No gold price known for this recipe (drop, quest or not sold).", 0.7, 0.7, 0.7, true)
  end
  if L.kind == "trainer" then
    GameTooltip:AddLine(("Any %s trainer teaches it."):format(L.profession or "profession"), 0.7, 0.7, 0.7, true)
  elseif L.kind == "ah" and not L.done and ns.AH.IsOpen() then
    GameTooltip:AddLine("Click: search the auction house", 0.4, 1, 0.4)
  elseif L.kind == "vendor" and not L.done then
    GameTooltip:AddLine("The vendor is one of the stops below (Pin route).", 0.4, 1, 0.4, true)
  end
  GameTooltip:Show()
end

local function showLineTooltip(line)
  if line.learn then return showLearnTooltip(line, line.learn) end
  local g = line.group
  if g then
    GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
    local place = ns.VendorDB.Place(g.where, ", ")
    GameTooltip:AddLine(g.title .. (place and (", " .. place) or ""), 1, 0.82, 0)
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
  state.lastUsed = ns.Clock()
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
    line.mat, line.step, line.group, line.pinTarget, line.searchItem, line.learn = nil, nil, nil, nil, nil, nil
    local c = line.cells
    if i <= shown and e then
      if e.group then
        local g = e.group
        line.group = g
        line.pinTarget = g.where
        local color = g.kind == "vendor" and "|cffffd100" or (g.kind == "craft" or g.kind == "learn") and "|cff66ccff" or "|cffffffff"
        if g.kind == "owned" then color = "|cff808080" end
        c.item:SetText(color .. g.title .. "|r")
        c.need:SetText(""); c.have:SetText(""); c.buy:SetText("")
        local place = ns.VendorDB.Place(g.where, " ")
        c.source:SetText(place and ("|cffb0b0b0" .. place .. "|r") or "")
        c.cost:SetText(g.cost and ns.Money(g.cost) or "")
      elseif e.mat and e.mat.acq then
        -- "Learn first": the recipe of an unlearned craft
        local m = e.mat
        line.mat, line.learn = m, m
        local searchable = m.kind == "ah" and m.itemID and not m.done and m.buy > 0
        if searchable then line.searchItem = m.itemID end
        local w = m.mat and m.mat.where and m.mat.where[1]
        line.pinTarget = w or nil
        c.item:SetText(("   %s|cff66ccffLearn: %s|r"):format(m.done and CHECK or "", m.name))
        c.need:SetText(m.need > 0 and "1" or "")
        c.have:SetText(m.need > 0 and (m.have > 0 and ("|cff40ff40" .. m.have .. "|r") or "0") or "")
        c.buy:SetText(m.need > 0 and (m.buy > 0 and "1" or "|cff808080-|r") or "")
        local src
        if m.done then src = "in your bags"
        elseif m.kind == "ah" then src = searchable and ns.AH.IsOpen() and "|cff66ff66Search|r" or "Auction house"
        elseif m.kind == "vendor" then src = w and w.name or "Vendor"
        elseif m.kind == "trainer" then src = "Any " .. (m.profession or "") .. " trainer"
        else src = ((m.plain or ""):match("^[^\n]+") or "see tooltip") end
        c.source:SetText(src)
        c.cost:SetText(m.cost and not m.done and ns.Money(m.cost) or "|cff808080-|r")
      elseif e.mat then
        local m = e.mat
        line.mat = m
        line.pinTarget = e.parent.where
        local searchable = e.parent.kind == "ah" and not m.done
        if searchable then line.searchItem = m.itemID end
        c.item:SetText(("   %s|c%s%s|r"):format(m.done and CHECK or "", ns.ItemColor(m.itemID), ns.ItemName(m.itemID)))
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
  -- The recipe is a one-time cost, kept out of the profit above.
  local L = list.learn
  panel.tRecipeLabel:SetShown(L ~= nil)
  panel.tRecipe:SetShown(L ~= nil)
  if L then
    local text
    if L.done then text = "in your bags"
    elseif list.recipeCost then
      text = ns.Money(list.recipeCost)
      if list.payoff then text = text .. (", pays off after %d craft%s"):format(list.payoff, list.payoff == 1 and "" or "s") end
    else text = "price unknown, see Learn first" end
    panel.tRecipe:SetText(text)
  end
  -- Market: what is listed and how it sells; a warning when the plan is more than the market takes from you.
  local mk = list.market
  panel.tMarketLabel:SetShown(true)
  if mk then
    panel.tMarket:SetText(("%d listed, ~%s/day"):format(mk.info.listed, ns.Market.Rate(mk.info.perDay)))
    panel.tMarketNote:SetText(mk.warn and ("|cffff8040" .. mk.text .. " Make fewer or expect to wait.|r") or ("|cffb0b0b0" .. mk.text .. "|r"))
  else
    local mi = list.marketInfo
    panel.tMarket:SetText(mi and ("%d listed, no sales estimate yet"):format(mi.listed) or "no data (Scan market)")
    panel.tMarketNote:SetText("")
  end
  updateRouteButton()
end

local function setCrafts(n)
  state.crafts = math.max(1, math.min(999, math.floor(n)))
  state.plan, state.cursor, state.route = nil, nil, nil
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
  panel:SetSize(width + 4, 150 + LINES * LINE_H + 84 + 44)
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

  local routeBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  routeBtn:SetSize(90, 22)
  routeBtn:SetPoint("TOPRIGHT", -16, -32)
  routeBtn:SetText("Pin route")
  ns.OnScript(routeBtn, "OnClick", function() ns.PinRoute() end)
  ns.OnScript(routeBtn, "OnEnter", function(self)
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:AddLine("Pins the nearest vendor stop of this list.", 1, 1, 1, true)
    GameTooltip:AddLine("Open that vendor, or click again, for the next stop.", 0.4, 1, 0.4, true)
    GameTooltip:Show()
  end)
  ns.OnScript(routeBtn, "OnLeave", function() GameTooltip:Hide() end)
  panel.pinRoute = routeBtn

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
      if m and m.itemID and IsShiftKeyDown() then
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
    panel[key .. "Label"] = l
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
  total("Recipe (not in the profit)", "tRecipe")
  total("Market", "tMarket")
  local note = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  note:SetPoint("TOPLEFT", 16, y)
  note:SetWidth(width - 28)
  note:SetJustifyH("LEFT")
  note:SetWordWrap(true)
  panel.tMarketNote = note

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
  local refresh = ns.Debounce(0.5, function() if panel:IsShown() then render() end end, "shopping list refresh")
  panel:RegisterEvent("BAG_UPDATE_DELAYED")
  ns.OnScript(panel, "OnEvent", function() if panel:IsShown() then refresh() end end)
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
  state.row, state.plan, state.cursor, state.route = row, nil, nil, nil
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
  if not (opened and state.row and state.lastUsed and ns.Clock() - state.lastUsed < HINT_MINUTES * 60) then return end
  list = ns.ShoppingList(state.row, state.crafts)
  applyPlan()
  local n = #pendingAH()
  if n > 0 then
    ns.Print(("Shopping list for %s: %d item(s) to buy here. Right-click the craft to open it, then click Search next."):format(
      ns.ItemName(state.row.itemID), n))
  end
end

-- Opening a vendor on the route moves to the next stop.
local routeFrame = CreateFrame("Frame")
routeFrame:RegisterEvent("MERCHANT_SHOW")
ns.OnScript(routeFrame, "OnEvent", function() ns.RouteMerchantShown() end, "route event")
