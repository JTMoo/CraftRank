local _, ns = ...

-- Shopping list panel: attached to the right edge of the main window.
-- Opened with a right-click on a craft row. Shows what to buy for N crafts, minus what you own.

local LINES, LINE_H = 14, 18
local QTY_W, COST_W = 40, 90
local MAX_CRAFTS = 999
local TOP_H, BOTTOM_H = 126, 44 -- summary block above the buy table, button row below it
-- Panel width is 20 + the sum of these; the item column takes what the quantity and cost columns leave.
local COLS = {
  { key = "qty",  w = QTY_W },
  { key = "item", w = 250 },
  { key = "cost", w = COST_W },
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
  ns.VendorDB.Pin(g.where, g.any and g.title or "shopping list")
end

local function updateRouteButton()
  if not panel then return end
  panel.pinRoute:SetEnabled(#routeStops() > 0)
  panel.pinRoute:SetText(state.route and "Next stop" or "Pin route")
end

-- Pin route: pins the nearest vendor stop; click again (or open that vendor) for the next one.
function ns.PinRoute()
  if not (list and state.row) then return false end
  local stops = routeStops()
  if #stops == 0 then
    ns.Print("No vendor stop with a known location in this list.")
    return false
  end
  if not state.route then
    state.route = { visited = {} }
    local names = {}
    for i, g in ipairs(stops) do
      local place = ns.VendorDB.Place(g.where, ", ")
      if g.any then names[i] = ("%d. %s"):format(i, ns.StopText(g))
      else names[i] = ("%d. %s%s"):format(i, g.title, place and (" (" .. place .. ")") or "") end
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

-- True when the vendor with this NPC id sells an item of an "Any ... vendor" stop (any of them counts as the stop).
local function sellsFromAnyStop(g, npcID)
  if not (g.any and npcID) then return false end
  for _, m in ipairs(g.items) do
    for _, id in ipairs(m.common and m.common.sellers or {}) do
      if id == npcID then return true end
    end
  end
  return false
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
    if (npcID and w.npcID == npcID) or (not w.npcID and name and w.name == name) or sellsFromAnyStop(g, npcID) then hit = g; break end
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
    GameTooltip:AddLine(("Any %s trainer teaches it. Click: say so in chat."):format(L.profession or "profession"), 0.7, 0.7, 0.7, true)
  elseif L.kind == "ah" and not L.done then
    GameTooltip:AddLine(ns.AH.IsOpen() and "Click: search the auction house" or "Click: needs the auction house open", 0.4, 1, 0.4)
  elseif L.kind == "vendor" and not L.done then
    GameTooltip:AddLine("The vendor is one of the stops below (Pin route). Click: pin it.", 0.4, 1, 0.4, true)
  else
    GameTooltip:AddLine("Click: the source in chat", 0.4, 1, 0.4)
  end
  GameTooltip:Show()
end

local function showLineTooltip(line)
  if line.learn then return showLearnTooltip(line, line.learn) end
  local g = line.group
  if g then
    GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
    GameTooltip:AddLine(ns.StopText(g), 1, 0.82, 0)
    if g.where and g.any then
      GameTooltip:AddLine(("Any of them sells these. Click: map pin to the nearest (%s)"):format(g.where.name or "?"), 0.4, 1, 0.4, true)
    elseif g.where then
      GameTooltip:AddLine("Click: map pin to this vendor", 0.4, 1, 0.4)
    elseif g.kind == "ah" then
      GameTooltip:AddLine(ns.AH.IsOpen() and "Click: search the next item still to buy" or "Click: needs the auction house open (Search next)", 0.4, 1, 0.4, true)
    end
    GameTooltip:Show()
    return
  end
  local st = line.step
  if st then
    GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
    GameTooltip:SetItemByID(st.itemID)
    local who = st.crafters and #st.crafters > 0 and table.concat(st.crafters, ", ") or "?"
    GameTooltip:AddDoubleLine("Craft it with", who .. (st.mine and "" or " (alt)"), 1, 0.82, 0, 0.7, 0.9, 1)
    GameTooltip:AddLine("Click: put the recipe link in chat", 0.4, 1, 0.4)
    GameTooltip:Show()
    return
  end
  if line.haveNames then
    GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
    GameTooltip:AddLine("Already in your bags", 1, 0.82, 0)
    for _, n in ipairs(line.haveNames) do GameTooltip:AddLine(n, 0.8, 0.8, 0.8) end
    GameTooltip:AddLine("Click: list them in chat", 0.4, 1, 0.4)
    GameTooltip:Show()
    return
  end
  local m = line.mat
  if not m then
    if line.more then
      GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
      GameTooltip:AddLine("Click: print the whole list to chat", 0.4, 1, 0.4)
      GameTooltip:Show()
    end
    return
  end
  GameTooltip:SetOwner(line, "ANCHOR_RIGHT")
  GameTooltip:SetItemByID(m.itemID)
  if line.pinTarget then
    GameTooltip:AddLine("Click: map pin to " .. (line.pinTarget.name or "the vendor"), 0.4, 1, 0.4)
  elseif line.searchItem then
    GameTooltip:AddLine(ns.AH.IsOpen() and "Click: search the auction house" or "Click: needs the auction house open", 0.4, 1, 0.4)
  elseif m.done then
    GameTooltip:AddLine("Click: how many you have", 0.4, 1, 0.4)
  end
  GameTooltip:AddLine("Shift-click: link", 0.5, 0.5, 0.5)
  GameTooltip:Show()
end

-- The recipe link of a craft step (C_Spell.GetSpellLink of the craft's spell), else the item link of what it makes.
local function stepLink(s)
  if s.recipeID and C_Spell and C_Spell.GetSpellLink then
    local ok, link = pcall(C_Spell.GetSpellLink, s.recipeID)
    if ok and type(link) == "string" and link ~= "" then return link end
  end
  return ns.ChatItem(s.itemID)
end

-- "Learn first": says where the recipe comes from.
local function explainLearn(L)
  if not L then return false end
  local src = L.plain and L.plain ~= "" and (L.plain:gsub("\n", ", ")) or nil
  if L.done then
    ns.Print(("%s: the recipe is in your bags, use it to learn the craft."):format(L.name or "?"))
  elseif L.kind == "trainer" then
    ns.Print(("%s: any %s trainer teaches it%s."):format(L.name or "?", L.profession or "profession", L.cost and (" for " .. ns.Money(L.cost)) or ""))
  elseif L.kind == "quest" then
    ns.Print(("%s: learned from the quest %s."):format(L.name or "?", ns.Training.QuestText(L.quest, L.pin) or "?"))
  elseif L.otherFaction then
    ns.Print(("%s: %s. Every vendor, trainer and quest giver that teaches it belongs to that faction."):format(L.name or "?", ns.FactionOnlyText(L.otherFaction)))
  else
    ns.Print(("%s: %s"):format(L.name or "?", src or "no source known (drop, quest or not sold)."))
  end
end

-- The click of a line: what it does depends on what the line holds. Returns false when nothing happened.
local function lineClick(line)
  local m = line.mat
  if line.learn and not line.searchItem and not line.pinTarget then
    return explainLearn(line.learn)
  end
  if line.group and line.group.kind == "learn" then return explainLearn(line.group.items[1]) end
  if m and m.itemID and IsShiftKeyDown() then
    ns.InsertLink(m.itemID)
    return
  end
  if line.step then
    ns.Print(("Craft %sx %s: %s"):format(ns.FormatCount(line.step.batches), line.step.recipe and ns.RecipeName(line.step.recipe) or ns.ItemName(line.step.itemID), stepLink(line.step)))
    return
  end
  if line.haveNames then
    ns.Print("Already in your bags: " .. table.concat(line.haveNames, ", ") .. ".")
    return
  end
  if line.more then
    if list then ns.PrintShoppingList(list) end
    return
  end
  if line.searchItem then
    state.cursor = line.searchItem
    return ns.AH.Search(line.searchItem)
  end
  if line.group and line.group.kind == "ah" and not line.mat then
    return ns.ShopSearchNext()
  end
  if line.pinTarget then
    return ns.VendorDB.Pin(line.pinTarget, m and ns.ItemName(m.itemID) or "shopping list")
  end
  if line.group and line.group.kind == "vendor" then
    ns.Print(("No location is known for %s."):format(ns.StopText(line.group)))
    return
  end
  if m and m.done then
    ns.Print(("You have enough %s: %s in your bags and bank."):format(ns.ChatItem(m.itemID), ns.FormatCount(m.have)))
    return
  end
  if m and m.itemID then
    ns.Print(("No vendor location is known for %s."):format(ns.ChatItem(m.itemID)))
    return
  end
  return false
end

local GREY = "|cff808080"

-- The lines of the buy table, in order: Auction house (dearest first), the vendor stops, Learn first, one
-- grey "Already have" line for what is fully covered, then the "Craft first" steps. Pure data, no frames.
-- Each entry: { kind = "head"|"mat"|"learn"|"have"|"step", ... }
local function buildEntries(l)
  local ah, vendors, learn, owned, crafts = nil, {}, nil, nil, nil
  for _, g in ipairs(l.groups) do
    if g.kind == "ah" then ah = g
    elseif g.kind == "vendor" then vendors[#vendors + 1] = g
    elseif g.kind == "learn" then learn = g
    elseif g.kind == "owned" then owned = g
    elseif g.kind == "craft" then crafts = g end
  end
  local out = {}
  if ah then
    out[#out + 1] = { kind = "head", group = ah, text = "|cffffffffAuction house|r" .. (ns.AH.IsOpen() and "  |cff66ff66click a line to search|r" or ""), cost = ah.cost }
    local items = {}
    for i, m in ipairs(ah.items) do items[i] = m end
    table.sort(items, function(a, b)
      if (a.cost or 0) ~= (b.cost or 0) then return (a.cost or 0) > (b.cost or 0) end
      return a.itemID < b.itemID
    end)
    for _, m in ipairs(items) do out[#out + 1] = { kind = "mat", mat = m, group = ah } end
  end
  for _, g in ipairs(vendors) do
    out[#out + 1] = { kind = "head", group = g, text = "|cffffd100" .. ns.StopText(g) .. "|r", cost = g.cost }
    for _, m in ipairs(g.items) do out[#out + 1] = { kind = "mat", mat = m, group = g } end
  end
  if learn then
    out[#out + 1] = { kind = "head", group = learn, text = "|cff66ccffLearn first|r" }
    for _, m in ipairs(learn.items) do out[#out + 1] = { kind = "learn", mat = m, group = learn } end
  end
  if owned and #owned.items > 0 then
    local names = {}
    for _, m in ipairs(owned.items) do names[#names + 1] = ns.ItemName(m.itemID) end
    out[#out + 1] = { kind = "have", names = names }
  end
  if crafts then
    for _, st in ipairs(crafts.items) do out[#out + 1] = { kind = "step", step = st, group = crafts } end
  end
  return out
end
ns.ShopEntries = buildEntries

local function render()
  if not panel or not state.row then return end
  list = ns.ShoppingList(state.row, state.crafts)
  applyPlan()
  state.lastUsed = ns.Clock()
  local row = state.row
  if row.plan then
    panel.head:SetText("|cffffd100" .. (row.planTitle or "Leveling plan") .. "|r")
  else
    panel.head:SetText(("%sx |c%s%s|r"):format(ns.FormatCount(list.makes), ns.ItemColor(row.itemID), ns.ItemName(row.itemID)))
  end
  panel.title:SetText(row.plan and "Leveling shopping list" or "Shopping list")
  panel.tSellLabel:SetText(row.plan and "Crafts sell for" or "Sells for")

  local entries = buildEntries(list)
  local shown = #entries > LINES and LINES - 1 or #entries
  for i = 1, LINES do
    local line, e = lineFrames[i], entries[i]
    line.mat, line.step, line.group, line.pinTarget, line.searchItem, line.learn, line.haveNames, line.more = nil, nil, nil, nil, nil, nil, nil, nil
    local c = line.cells
    line.icon:Hide()
    if i <= shown and e then
      c.qty:SetText(""); c.cost:SetText("")
      if e.kind == "head" then
        line.group = e.group
        line.pinTarget = e.group.where
        c.item:SetText(e.text)
        c.cost:SetText(e.cost and ns.Money(e.cost) or "")
      elseif e.kind == "learn" then
        -- "Learn first": the recipe of an unlearned craft
        local m = e.mat
        line.mat, line.learn = m, m
        local searchable = m.kind == "ah" and m.itemID and not m.done and m.buy > 0
        if searchable then line.searchItem = m.itemID end
        local w = (m.mat and m.mat.where and m.mat.where[1]) or m.pin
        line.pinTarget = w or nil
        c.qty:SetText(m.buy > 0 and "1" or "")
        local how
        if m.done then how = "in your bags"
        elseif m.kind == "ah" then how = "auction house"
        elseif m.kind == "vendor" then how = "vendor"
        elseif m.kind == "trainer" then how = m.cost and ("any " .. (m.profession or "") .. " trainer") or ("trainer" .. (m.pin and (" " .. (m.pin.name or "")) or ""))
        elseif m.kind == "quest" then how = "quest: " .. (m.quest and m.quest.title or "?")
        elseif m.otherFaction then how = ns.FactionOnlyText(m.otherFaction)
        else how = (m.plain or ""):match("^[^\n]+") or "see tooltip" end
        c.item:SetText(("%s|cff66ccff%s|r %s(%s)|r"):format(m.done and CHECK or "", m.name, GREY, how))
        c.cost:SetText(m.cost and not m.done and ns.Money(m.cost) or GREY .. "-|r")
      elseif e.kind == "mat" then
        local m = e.mat
        line.mat = m
        line.pinTarget = e.group.where
        local searchable = e.group.kind == "ah" and not m.done
        if searchable then line.searchItem = m.itemID end
        local icon = C_Item.GetItemIconByID(m.itemID)
        if icon then line.icon:SetTexture(icon); line.icon:Show() end
        local have = m.have > 0 and (" " .. GREY .. "(have " .. ns.FormatCount(m.have) .. ")|r") or ""
        c.qty:SetText(m.buy > 0 and ("|cffffffff" .. ns.FormatCount(m.buy) .. "|r") or GREY .. "-|r")
        c.item:SetText(("%s|c%s%s|r%s"):format(m.done and CHECK or "", ns.ItemColor(m.itemID), ns.ItemName(m.itemID), have))
        c.cost:SetText(m.buy > 0 and ns.Money(m.cost) or GREY .. "-|r")
      elseif e.kind == "have" then
        line.haveNames = e.names
        local text = table.concat(e.names, ", ")
        if #text > 60 then
          local keep, len = {}, 0
          for _, n in ipairs(e.names) do
            if len + #n > 48 then break end
            keep[#keep + 1] = n; len = len + #n + 2
          end
          text = table.concat(keep, ", ") .. (" +%d"):format(#e.names - #keep)
        end
        c.item:SetText(GREY .. "Already have: " .. text .. "|r")
      else
        local s = e.step
        local who = (not s.mine and s.crafters and s.crafters[1]) and (" (" .. s.crafters[1] .. ")") or ""
        line.step = s
        local name = s.recipe and ns.RecipeName(s.recipe) or ns.ItemName(s.itemID)
        c.item:SetText(("|cff66ccffCraft %sx %s%s|r"):format(ns.FormatCount(s.batches), name, who))
      end
      line:Show()
    elseif i == shown + 1 and #entries > shown then
      c.qty:SetText(""); c.cost:SetText("")
      c.item:SetText(("%sand %d more (click: Print to chat)|r"):format(GREY, #entries - shown))
      line.more = true
      line:Show()
    else
      line:Hide()
    end
  end

  local pending = #pendingAH()
  panel.searchNext:SetEnabled(pending > 0 and ns.AH.IsOpen())
  panel.tBuy:SetText(ns.Money(list.buyCost))
  panel.tSell:SetText(ns.Money(list.revenue))
  local profit = list.profit
  panel.tProfit:SetText((profit >= 0 and "|cff40ff40" or "|cffff4040") .. ns.SignedMoney(profit) .. "|r")
  -- The recipe is a one-time cost, kept out of the profit above.
  local L = list.learn
  panel.tRecipe:SetShown(L ~= nil)
  if L then
    local text
    if L.done then text = "+ recipe in your bags"
    elseif list.recipeCost then
      text = "+ recipe " .. ns.Money(list.recipeCost)
      if list.payoff then text = text .. (", pays off after %d craft%s"):format(list.payoff, list.payoff == 1 and "" or "s") end
    else text = "+ recipe: price unknown, see Learn first" end
    panel.tRecipe:SetText(text)
  end
  updateRouteButton()
  panel.minus:SetEnabled(not row.plan and state.crafts > 1)
  panel.plus:SetEnabled(not row.plan and state.crafts < MAX_CRAFTS)
  panel.box:SetEnabled(not row.plan)
end

local function setCrafts(n)
  if state.row and state.row.plan then return end
  state.crafts = math.max(1, math.min(MAX_CRAFTS, math.floor(n)))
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
  panel:SetSize(width, TOP_H + LINES * LINE_H + BOTTOM_H)
  panel:SetPoint("TOPLEFT", parent, "TOPRIGHT", 2, 0)
  panel:SetFrameStrata("HIGH")
  panel:EnableMouse(true)
  -- Escape closes this panel first, then the main window (see ns.SyncEscape in UI.lua).
  ns.OnScript(panel, "OnShow", function() ns.SyncEscape() end)
  ns.OnScript(panel, "OnHide", function() ns.ClearSelection(); ns.SyncEscape() end)

  local title = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  title:SetPoint("TOP", 0, -5)
  title:SetText("Shopping list")
  panel.title = title

  -- Summary: what it makes, then three figures, then the one-time recipe cost
  panel.head = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
  panel.head:SetPoint("TOPLEFT", 16, -30)
  panel.head:SetWidth(width - 32)
  panel.head:SetJustifyH("LEFT")
  panel.head:SetWordWrap(false)
  local function figure(text, key, y)
    local l = panel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    l:SetPoint("TOPLEFT", 16, y)
    l:SetText(text)
    panel[key .. "Label"] = l
    local v = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    v:SetPoint("TOPRIGHT", -16, y)
    v:SetJustifyH("RIGHT")
    panel[key] = v
  end
  figure("To buy", "tBuy", -56)
  figure("Sells for", "tSell", -73)
  figure("Profit", "tProfit", -90)
  panel.tRecipe = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  panel.tRecipe:SetPoint("TOPLEFT", 16, -108)
  -- hover zones over the three figures: what each one is made of (plain frames: they only explain)
  local function zone(y, fill)
    local z = CreateFrame("Frame", nil, panel)
    z:EnableMouse(true)
    z:SetPoint("TOPLEFT", panel, "TOPLEFT", 12, y + 2)
    z:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -12, y + 2)
    z:SetHeight(17)
    ns.OnHover(z, fill, "ANCHOR_RIGHT")
    return z
  end
  panel.zBuy = zone(-56, function(tt)
    if not list then return false end
    tt:AddLine("To buy", 1, 1, 1)
    tt:AddLine(("What you still have to pay for: %s. Materials already in your bags and bank cost nothing here."):format(ns.Money(list.buyCost)), 0.8, 0.8, 0.8, true)
  end)
  panel.zSell = zone(-73, function(tt)
    if not list then return false end
    if list.row.plan then
      tt:AddLine("Crafts sell for", 1, 1, 1)
      tt:AddLine(("Everything the planned crafts make, sold at today's AH prices after the 5%% AH cut: %s. Crafts that make something nobody buys count nothing."):format(ns.Money(list.revenue)), 0.8, 0.8, 0.8, true)
      return
    end
    tt:AddLine("Sells for", 1, 1, 1)
    tt:AddLine(("%sx %s at %s each after the 5%% AH cut%s."):format(ns.FormatCount(list.makes), ns.ItemName(list.row.itemID),
      ns.Money(list.row.net / math.max(1, list.row.yield)), list.row.via == "Vendor" and " (a vendor pays this)" or ""), 0.8, 0.8, 0.8, true)
  end)
  panel.zProfit = zone(-90, function(tt)
    if not list then return false end
    tt:AddLine("Profit", 1, 1, 1)
    tt:AddDoubleLine("Sells for", ns.Money(list.revenue), 1, 0.82, 0, 1, 1, 1)
    tt:AddDoubleLine("All materials at market", ns.Money(list.totalCost), 1, 0.82, 0, 1, 1, 1)
    tt:AddDoubleLine("of which still to buy", ns.Money(list.buyCost), 0.7, 0.7, 0.7, 0.7, 0.7, 0.7)
    tt:AddDoubleLine("Profit", ns.SignedMoney(list.profit), 1, 0.82, 0, 1, 1, 1)
    tt:AddLine("Owned materials count at their market price, the recipe cost is not included.", 0.6, 0.6, 0.6, true)
  end)

  -- Bottom row: quantity, Search next, Pin route, Print to chat
  local minus = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  minus:SetSize(24, 22)
  minus:SetPoint("BOTTOMLEFT", 14, 10)
  minus:SetText("-")
  panel.minus = minus

  local box = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
  box:SetSize(38, 22)
  box:SetPoint("LEFT", minus, "RIGHT", 8, 0)
  box:SetAutoFocus(false)
  box:SetNumeric(true)
  box:SetMaxLetters(3)
  box:SetJustifyH("CENTER")
  box:SetText("1")
  panel.box = box
  ns.OnHover(box, function(tt)
    tt:AddLine("Number of crafts", 1, 1, 1)
    if state.row and state.row.plan then tt:AddLine("The plan fixes how many of each craft to make.", 1, 0.5, 0.25, true) end
  end, "ANCHOR_TOP")

  local plus = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  plus:SetSize(24, 22)
  plus:SetPoint("LEFT", box, "RIGHT", 4, 0)
  plus:SetText("+")
  panel.plus = plus
  ns.OnHover(minus, function(tt)
    if state.row and state.row.plan then tt:AddLine("The plan fixes how many of each craft to make.", 1, 0.5, 0.25, true)
    elseif state.crafts <= 1 then tt:AddLine("At least 1 craft.", 1, 0.5, 0.25) else tt:AddLine("One craft less", 1, 1, 1) end
  end, "ANCHOR_TOP")
  ns.OnHover(plus, function(tt)
    if state.row and state.row.plan then tt:AddLine("The plan fixes how many of each craft to make.", 1, 0.5, 0.25, true)
    elseif state.crafts >= MAX_CRAFTS then tt:AddLine(("At most %d crafts."):format(MAX_CRAFTS), 1, 0.5, 0.25) else tt:AddLine("One craft more", 1, 1, 1) end
  end, "ANCHOR_TOP")

  local printBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  printBtn:SetSize(90, 22)
  printBtn:SetPoint("BOTTOMRIGHT", -14, 10)
  printBtn:SetText("Print to chat")
  ns.OnClick(printBtn, function() if list then ns.PrintShoppingList(list) else return false end end)
  ns.OnHover(printBtn, function(tt) tt:AddLine("Prints this list to chat: about five lines with item links.", 1, 1, 1, true) end, "ANCHOR_TOP")

  local routeBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  routeBtn:SetSize(78, 22)
  routeBtn:SetPoint("RIGHT", printBtn, "LEFT", -4, 0)
  routeBtn:SetText("Pin route")
  ns.OnClick(routeBtn, function() return ns.PinRoute() end)
  ns.OnHover(routeBtn, function(tt)
    tt:AddLine("Pins the nearest vendor stop of this list.", 1, 1, 1, true)
    if #routeStops() == 0 then
      tt:AddLine("No vendor stop with a known location in this list.", 1, 0.5, 0.25, true)
    else
      tt:AddLine("Open that vendor, or click again, for the next stop.", 0.4, 1, 0.4, true)
    end
  end, "ANCHOR_RIGHT")
  panel.pinRoute = routeBtn

  local nextBtn = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  nextBtn:SetSize(84, 22)
  nextBtn:SetPoint("RIGHT", routeBtn, "LEFT", -4, 0)
  nextBtn:SetText("Search next")
  ns.OnClick(nextBtn, function() return ns.ShopSearchNext() end)
  ns.OnHover(nextBtn, function(tt)
    tt:AddLine("Search next", 1, 1, 1)
    if not ns.AH.IsOpen() then
      tt:AddLine("Open the auction house (Buy tab) first.", 1, 0.5, 0.25, true)
    elseif #pendingAH() == 0 then
      tt:AddLine("Nothing is left to buy at the auction house.", 1, 0.5, 0.25, true)
    else
      tt:AddLine("Searches the next auction house line that still has to be bought.", 0.8, 0.8, 0.8, true)
    end
  end, "ANCHOR_RIGHT")
  panel.searchNext = nextBtn

  ns.OnClick(minus, function() setCrafts(state.crafts - 1); box:SetNumber(state.crafts) end)
  ns.OnClick(plus, function() setCrafts(state.crafts + 1); box:SetNumber(state.crafts) end)
  ns.OnScript(box, "OnTextChanged", function(self)
    local n = tonumber(self:GetText())
    if n and n >= 1 and n ~= state.crafts then setCrafts(n) end
  end)
  ns.OnScript(box, "OnEditFocusLost", function(self) self:SetNumber(state.crafts) end)
  ns.OnScript(box, "OnEnterPressed", function(self) self:ClearFocus() end)
  ns.OnScript(box, "OnEscapePressed", function(self) self:ClearFocus() end)

  -- The buy table: quantity (right, bold), icon and item, cost (right)
  local lineW = width - 20
  for i = 1, LINES do
    local line = CreateFrame("Button", nil, panel)
    line.craftRankOwned = true
    line:SetSize(lineW, LINE_H)
    line:SetPoint("TOPLEFT", 10, -TOP_H - (i - 1) * LINE_H)
    ns.AddHighlight(line)
    line.cells = {}
    line.icon = line:CreateTexture(nil, "ARTWORK")
    line.icon:SetSize(14, 14)
    line.icon:SetPoint("LEFT", QTY_W + 4, 0)
    local function cell(key, font, justify, w, x, anchor)
      local fs = line:CreateFontString(nil, "OVERLAY", font)
      fs:SetPoint(anchor or "LEFT", x, 0)
      fs:SetWidth(w)
      fs:SetJustifyH(justify)
      fs:SetWordWrap(false)
      line.cells[key] = fs
    end
    cell("qty", "GameFontNormalSmall", "RIGHT", QTY_W - 4, 2)
    cell("item", "GameFontHighlightSmall", "LEFT", lineW - QTY_W - COST_W - 24, QTY_W + 22)
    cell("cost", "GameFontHighlightSmall", "RIGHT", COST_W - 4, lineW - COST_W - 2)
    ns.OnHover(line, function(_, self) return showLineTooltip(self) end)
    ns.OnClick(line, lineClick, nil, "shopping line")
    lineFrames[i] = line
  end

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
function ns.ShowShoppingList(row, parent, qty)
  if not row or row.kind ~= "craft" then return end
  if not panel then build(parent) end
  state.row, state.plan, state.cursor, state.route = row, nil, nil, nil
  state.crafts = math.max(1, math.min(MAX_CRAFTS, math.floor(qty or ns.db.shopQty[row.recipeID] or 1)))
  panel.box:SetNumber(state.crafts)
  panel:Show()
  render()
end

-- Opens the panel for a leveling plan (ns.Leveling.PlanRow): every planned craft merged into one list.
function ns.ShowPlanList(planRow, parent)
  if not planRow then return end
  if not panel then build(parent) end
  state.row, state.plan, state.cursor, state.route = planRow, nil, nil, nil
  state.crafts = 1
  panel.box:SetNumber(1)
  panel:Show()
  render()
end

-- The list the panel shows now (nil when closed): the Leveling tab prints it.
function ns.CurrentShoppingList() return panel and panel:IsShown() and list or nil end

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
  if not list then return false end
  local pending = #pendingAH() > 0 and pendingAH() or nil
  if not pending then
    ns.Print("Nothing left to buy at the auction house.")
    return false
  end
  local pick = pending[1]
  if state.cursor then
    for i, m in ipairs(pending) do
      if m.itemID == state.cursor then pick = pending[i + 1] or pending[1]; break end
    end
  end
  state.cursor = pick.itemID
  return ns.AH.Search(pick.itemID)
end

-- The auction house opened or closed: refresh the lines, and hint when a list was used recently.
function ns.ShopAHChanged(opened)
  if panel and panel:IsShown() then render(); return end
  if not (opened and state.row and not state.row.plan and state.lastUsed and ns.Clock() - state.lastUsed < HINT_MINUTES * 60) then return end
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
