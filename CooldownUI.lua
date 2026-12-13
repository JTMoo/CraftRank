local _, ns = ...

-- The Cooldowns tab: the profession cooldowns that make the most money, one row per cooldown and character (arithmetic in
-- Cooldowns.lua). Same interaction rules as the other tabs (Interact.lua): hover highlight, a tooltip that names the click,
-- a click that shows something.

local C = ns.Cooldowns
local ROWS, ROW_H = 16, 20
local HEAD_Y, ROW_Y = -66, -82
local COLS = {
  { key = "name",   title = "Cooldown",   w = 330, justify = "LEFT" },
  { key = "who",    title = "Who",        w = 180, justify = "LEFT" },
  { key = "profit", title = "Profit/use", w = 110, justify = "RIGHT" },
  { key = "day",    title = "Profit/day", w = 120, justify = "RIGHT" },
  { key = "ready",  title = "Ready",      w = 94,  justify = "RIGHT" },
}
local HELP = {
  name = "The craft. A greyed icon: nobody can use it yet.",
  who = "The character that can use it, or what is missing: learn the recipe, get the tool, or reach the skill.",
  profit = "What one use makes: the result sold after the AH cut, minus the materials.",
  day = "Profit per use divided by the days the cooldown lasts. The ranking.",
  ready = "Ready now, or the time left. ? = log in as that character once to read it.",
}
local SORT_ASC = C.SORT_ASC
local GREEN = { 0.4, 1, 0.4 }

local panel, rowFrames, headerBtns = nil, {}, {}
local state, view, offset, selKey = nil, {}, 0, nil

local function money(c)
  if c == nil then return "|cff808080?|r" end
  if c < 0 then return "|cffff4040" .. ns.Money(c) .. "|r" end
  return ns.Money(c)
end

local function days(d)
  if math.abs(d - math.floor(d)) < 0.01 then return ("%d day%s"):format(d, d == 1 and "" or "s") end
  return ("%.1f days"):format(d)
end

local function readyText(d)
  if d.ready == "ready" then return "|cff40ff40ready|r" end
  if d.ready == "wait" then return "|cffff8040" .. ns.FormatDuration(d.left) .. "|r" end
  if d.ready == "unknown" then return "|cff808080?|r" end
  return "|cff808080-|r"
end

local function whoText(d)
  if d.whoKind == "char" then return d.mine and d.who or ("|cff66ccff" .. d.who .. "|r") end
  if d.whoKind == "skill" then return "|cffff6060" .. d.who .. "|r" end
  return "|cffffd100" .. d.who .. "|r"
end

-- ---- Rows

local function paintSelection()
  for _, row in ipairs(rowFrames) do
    row.sel:SetShown(row.data ~= nil and selKey ~= nil and row.data.key == selKey)
  end
end

function ns.CooldownClearSelection()
  if selKey == nil then return end
  selKey = nil
  if panel then paintSelection() end
end

local function noPrice(d)
  ns.Print(("No price for %s: scan the auction house (its CraftRank tab) so the materials and the result are priced."):format(d.entry.name))
end

local function openList(d)
  if not d.row then noPrice(d); return end
  selKey = d.key
  paintSelection()
  ns.ShowShoppingList(d.row, ns.UI.Frame())
end

local function rowLeft(row)
  local d = row.data
  if not d then return false end
  if IsShiftKeyDown() then ns.InsertLink(d.entry.out); return true end
  if IsControlKeyDown and IsControlKeyDown() then ns.DressUp(d.entry.out); return true end
  if d.row and selKey == d.key then
    selKey = nil
    paintSelection()
    ns.HideShoppingList()
    return "off"
  end
  openList(d)
end

local function disabled(button, why)
  button:SetEnabled(false)
  button:SetTooltip(function(tt) tt:AddLine(why, 1, 0.5, 0.25, true) end)
end

-- The pins of an unlearned recipe: the trainer, the vendor, the quest giver, the drop (what the Leveling menu has, and the vendor).
local function sourceItems(root, d)
  local acq = d.row and d.row.cost and ns.RecipeAcquire(d.entry.spell, d.row.recipe)
  if not acq then return end
  local best = acq.best
  if best and best.kind == "trainer" and best.npcs then
    local w = ns.Training.Where(best.npcs)[1]
    local b = root:CreateButton("Pin trainer" .. (w and (": " .. (w.name or "?")) or ""), function() if w then ns.VendorDB.Pin(w, "Trainer") end end)
    if not w then disabled(b, "No place known for this trainer.") end
  elseif best and best.kind == "vendor" and best.info then
    local w = ns.VendorDB.Where(best.info)[1]
    local b = root:CreateButton("Pin vendor" .. (w and (": " .. (w.name or "?")) or ""), function() if w then ns.VendorDB.Pin(w, "Vendor") end end)
    if not w then disabled(b, "No place known for this vendor.") end
  end
  if acq.quest then
    local w = ns.Training.Where(acq.quest.npcs)[1]
    local b = root:CreateButton("Pin quest giver" .. (w and (": " .. (w.name or "?")) or ""), function() ns.Training.PinQuest(acq.quest) end)
    if not w then disabled(b, "No place known for this quest giver.") end
  end
  local drop = acq.drop
  if drop and drop.class == "named" then
    local src = ns.Drops.PinSource(drop)
    local b = root:CreateButton("Pin drop" .. (src and (": " .. (src.name or "?")) or ""), function() ns.Drops.Pin(drop, "Drop: " .. d.entry.name) end)
    if not src then disabled(b, "No place known for this drop.") end
  end
  if acq.itemID and not (best or acq.quest or acq.trainer or (drop and drop.class == "named")) then
    root:CreateButton("Wowhead link", function() ns.ShowURL("Wowhead Classic", ns.WowheadURL(acq.itemID)) end)
  end
end

local function rowMenu(row)
  local d = row.data
  if not d then return false end
  selKey = d.key
  paintSelection()
  local function build(_, root)
    root:CreateTitle(d.entry.name)
    local list = root:CreateButton("Shopping list", function() openList(d) end)
    if not d.row then disabled(list, "No price yet: scan the auction house.") end
    local function search(label, item)
      local b = root:CreateButton(label, function() ns.AH.Fill(item) end)
      if not ns.AH.IsOpen() then disabled(b, "Open the auction house first.") end
    end
    search("Put in AH search box", d.entry.out)
    if d.whoKind == "tool" and d.entry.tool then search("Put in AH search box: " .. d.entry.name, d.entry.tool) end
    root:CreateButton("Link in chat", function() ns.InsertLink(d.entry.out) end)
    if d.whoKind == "learn" then sourceItems(root, d) end
  end
  local ok = MenuUtil and MenuUtil.CreateContextMenu and pcall(MenuUtil.CreateContextMenu, row, build)
  if ok then return false end
  openList(d)
end

local function fillRow(row, d)
  local c = row.cells
  row.icon:SetTexture(C_Item.GetItemIconByID(C.IconItem(d.entry)))
  if row.icon.SetDesaturated then row.icon:SetDesaturated(d.whoKind ~= "char") end
  c.name:SetText("|c" .. ns.ItemColor(d.entry.out) .. d.entry.name .. "|r")
  c.who:SetText(whoText(d))
  c.profit:SetText(money(d.profit))
  c.day:SetText(money(d.perDay))
  c.ready:SetText(readyText(d))
end

local function render()
  if not panel then return end
  for i = 1, ROWS do
    local row = rowFrames[i]
    local d = view[i + offset]
    row.data = d
    if d then fillRow(row, d); row:Show() else row:Hide() end
  end
  paintSelection()
  panel.more:SetText(#view > ROWS and ("%d-%d of %d"):format(offset + 1, math.min(#view, offset + ROWS), #view) or "")
end

local function scrollTo(n)
  offset = math.max(0, math.min(n, math.max(0, #view - ROWS)))
  render()
end

-- ---- Tooltips

local function clickLines(tt)
  tt:AddLine("Click: shopping list", GREEN[1], GREEN[2], GREEN[3])
  tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
end

local function whoLines(tt, d)
  local e = d.entry
  if d.whoKind == "char" then
    tt:AddDoubleLine("Who", d.who .. (d.mine and "" or " (alt)"), 1, 0.82, 0, 1, 1, 1)
    return
  end
  local who = d.holder and (d.holder:match("^([^-]+)") or d.holder)
  local prof = ns.ProfessionName(e.line)
  if d.whoKind == "skill" then
    tt:AddDoubleLine("Needs", ("%s %d"):format(prof, e.skill), 1, 0.82, 0, 1, 0.4, 0.4)
    if who then tt:AddLine(who .. " has the best skill of your characters.", 0.7, 0.7, 0.7, true) end
  elseif d.whoKind == "tool" then
    tt:AddDoubleLine("Needs", e.name, 1, 0.82, 0, 1, 0.82, 0)
    tt:AddLine(("An Engineer makes it. Use needs %s %d."):format(prof, e.skill), 0.7, 0.7, 0.7, true)
  else
    tt:AddDoubleLine("Needs", ("%s %d, recipe not learned"):format(prof, e.skill), 1, 0.82, 0, 1, 0.82, 0)
    if who then tt:AddLine(who .. " could learn it.", 0.7, 0.7, 0.7, true) end
  end
  if d.row and d.whoKind ~= "tool" then ns.AddAcquireLines(tt, ns.RecipeAcquire(e.spell, d.row.recipe), d.perDay and d.profit) end
end

local function profitLines(tt, d)
  local r = d.row
  if not r then
    tt:AddLine("No price: scan the auction house.", 1, 0.6, 0.3, true)
    return
  end
  tt:AddDoubleLine("Profit per use", money(d.profit), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine(("Sale %s, materials %s"):format(ns.Money(r.net or 0), ns.Money(r.costTotal)), 0.7, 0.7, 0.7, true)
end

local function dayLines(tt, d)
  tt:AddDoubleLine("Profit per day", money(d.perDay), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine(("One use every %s%s."):format(days(d.days), C.Shared(d.entry) and (", shared by all " .. d.group.name .. " crafts") or ""), 0.7, 0.7, 0.7, true)
end

local function readyLines(tt, d)
  if d.ready == "ready" then
    tt:AddDoubleLine("Ready", "now", 1, 0.82, 0, 0.25, 1, 0.25)
  elseif d.ready == "wait" then
    tt:AddDoubleLine("Ready in", ns.FormatDuration(d.left), 1, 0.82, 0, 1, 0.5, 0.25)
  elseif d.ready == "unknown" then
    tt:AddDoubleLine("Ready", "not read yet", 1, 0.82, 0, 0.7, 0.7, 0.7)
    tt:AddLine(("Log in as %s once to read it."):format(d.who), 0.7, 0.7, 0.7, true)
  end
end

local MAX_OTHERS = 6
local function otherLines(tt, d)
  if not C.Shared(d.entry) then return end
  local opts = C.Options(d)
  tt:AddLine(d.group.name .. " crafts, per day:", 0.8, 0.8, 0.8)
  local shown = 0
  for _, o in ipairs(opts) do
    if shown >= MAX_OTHERS then break end
    shown = shown + 1
    local name = (o.entry.spell == d.entry.spell and "> " or "  ") .. o.entry.name
    local v = o.perDay == nil and "?" or ns.Money(o.perDay)
    if o.usable then tt:AddDoubleLine(name, v, 1, 1, 1, 1, 1, 1) else tt:AddDoubleLine(name, v, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5) end
  end
  if #opts > shown then tt:AddLine(("+%d more"):format(#opts - shown), 0.5, 0.5, 0.5) end
end

local function rowTip(tt, d)
  tt:AddLine(("|c%s%s|r"):format(ns.ItemColor(d.entry.out), d.entry.name))
  whoLines(tt, d)
  profitLines(tt, d)
  dayLines(tt, d)
  readyLines(tt, d)
  if d.entry.focus then tt:AddLine(("Cast near a %s."):format(d.entry.focus), 0.7, 0.7, 0.7) end
  otherLines(tt, d)
  clickLines(tt)
end

local ZONES = {
  who = function(tt, d) whoLines(tt, d); clickLines(tt) end,
  profit = function(tt, d) profitLines(tt, d); clickLines(tt) end,
  day = function(tt, d) dayLines(tt, d); clickLines(tt) end,
  ready = function(tt, d) readyLines(tt, d); clickLines(tt) end,
}
local ZONE_COLS = { "who", "profit", "day", "ready" }

-- ---- Sorting and status

local function sortKey() return ns.db.settings.cdSortKey or "day" end
local function sortDesc()
  local s = ns.db.settings
  if s.cdSortKey == nil then return true end
  return s.cdSortDesc ~= false
end

local function sortRows()
  view = {}
  for i, d in ipairs(state.rows or {}) do view[i] = d end
  if ns.db.settings.cdSortKey then C.Sort(view, ns.db.settings.cdSortKey, sortDesc()) end
end

local function updateHeaders()
  local key, desc = sortKey(), sortDesc()
  for k, b in pairs(headerBtns) do
    local active = key == k
    b.arrow:SetShown(active)
    b.text:SetTextColor(1, active and 1 or 0.82, active and 1 or 0)
    if active then b.arrow:SetTexCoord(0, 1, desc and 0 or 1, desc and 1 or 0) end
  end
end

local function sortBy(key)
  local s = ns.db.settings
  if sortKey() == key then
    s.cdSortKey, s.cdSortDesc = key, not sortDesc()
  else
    s.cdSortKey, s.cdSortDesc = key, not SORT_ASC[key]
  end
  offset = 0
  sortRows()
  updateHeaders()
  render()
end

local function statusParts()
  local parts = {}
  local function add(text, titleText, body, hint, click) parts[#parts + 1] = { text = text, title = titleText, body = body, hint = hint, click = click } end
  add(("%d cooldowns"):format(#state.rows))
  if state.stats.ready > 0 then add(("%d ready"):format(state.stats.ready)) end
  local src = ns.Prices.SourceName()
  add("prices: " .. (src or "|cffff4040no prices yet|r"), "Prices", src and ("Read from " .. src .. ".") or "No price source found.", "Click: where the prices come from", ns.UI.actPrices)
  if state.stats.noprice > 0 then
    add(("%d without price"):format(state.stats.noprice), "Without price",
      "Cooldowns with a material or a result nobody has a price for.", "Click: list them",
      function()
        for _, d in ipairs(state.rows) do if not d.row then ns.Print("  " .. d.entry.name) end end
        ns.Print("Scan the auction house with CraftRank (its tab at the AH) to price them.")
      end)
  end
  local ms = ns.Market.Stats()
  add(ms.last and ("market scan " .. ns.FormatAge(ns.Now() - ms.last)) or "no market scan yet", "Market scan",
    "Prices come from the latest CraftRank scan of the auction house, or your price addon.", ns.AH.IsOpen() and "Click: open CraftRank's AH tab" or "Click: when and how to scan", ns.UI.actMarket)
  return parts
end

-- ---- Building

local function header(col, x)
  local b = CreateFrame("Button", nil, panel)
  b:SetSize(col.w - 6, 16)
  b:SetPoint("TOPLEFT", panel, "TOPLEFT", x, HEAD_Y)
  local hl = b:CreateTexture(nil, "HIGHLIGHT")
  hl:SetAllPoints()
  hl:SetColorTexture(1, 1, 1, 0.08)
  local under = b:CreateTexture(nil, "ARTWORK")
  under:SetPoint("BOTTOMLEFT", b, "BOTTOMLEFT", 0, 0)
  under:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 0, 0)
  under:SetHeight(1)
  under:SetColorTexture(1, 0.82, 0, 0.35)
  local text = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  local arrow = b:CreateTexture(nil, "OVERLAY")
  arrow:SetSize(9, 9)
  if arrow.SetAtlas then pcall(arrow.SetAtlas, arrow, "auctionhouse-ui-sortarrow") end
  if col.justify == "RIGHT" then
    text:SetPoint("RIGHT", b, "RIGHT", 0, 0)
    arrow:SetPoint("RIGHT", text, "LEFT", -2, 0)
  else
    text:SetPoint("LEFT", b, "LEFT", 0, 0)
    arrow:SetPoint("LEFT", text, "RIGHT", 2, 0)
  end
  text:SetText(col.title)
  arrow:Hide()
  b.text, b.arrow = text, arrow
  ns.OnClick(b, function() sortBy(col.key); return "tab" end)
  ns.OnHover(b, function(tt)
    tt:AddLine(col.title, 1, 1, 1)
    tt:AddLine(HELP[col.key], 0.8, 0.8, 0.8, true)
    tt:AddLine("Click: sort. Again: reverse.", GREEN[1], GREEN[2], GREEN[3], true)
  end, "ANCHOR_TOP")
  headerBtns[col.key] = b
end

local function build()
  local frame = ns.UI.Frame()
  panel = CreateFrame("Frame", "CraftRankCooldownPanel", frame)
  panel:SetAllPoints(frame)
  panel:EnableMouseWheel(true)
  ns.OnScript(panel, "OnMouseWheel", function(_, delta) scrollTo(offset - delta * 3) end)

  panel.more = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  panel.more:SetPoint("TOPRIGHT", -30, ROW_Y - ROWS * ROW_H - 3)
  panel.more:SetJustifyH("RIGHT")

  local x = 14
  for _, col in ipairs(COLS) do
    header(col, x)
    col.x = x
    x = x + col.w
  end
  local W = x - 14 + 20 - 8
  for i = 1, ROWS do
    local row = CreateFrame("Button", nil, panel)
    row.craftRankOwned = true
    row:SetSize(W, ROW_H)
    row:SetPoint("TOPLEFT", panel, "TOPLEFT", 10, ROW_Y - (i - 1) * ROW_H)
    if i % 2 == 0 then
      local bg = row:CreateTexture(nil, "BACKGROUND")
      bg:SetAllPoints()
      bg:SetColorTexture(1, 1, 1, 0.03)
    end
    local sel = row:CreateTexture(nil, "BORDER")
    sel:SetAllPoints()
    sel:SetColorTexture(1, 0.82, 0, 0.18)
    sel:Hide()
    row.sel = sel
    ns.AddHighlight(row)
    row.cells = {}
    for _, col in ipairs(COLS) do
      local fs = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
      fs:SetJustifyH(col.justify)
      fs:SetWordWrap(false)
      local pad = col.key == "name" and 20 or 0
      fs:SetPoint("LEFT", row, "LEFT", col.x - 10 + pad, 0)
      fs:SetWidth(col.w - 6 - pad)
      row.cells[col.key] = fs
      if col.key == "name" then
        row.icon = row:CreateTexture(nil, "ARTWORK")
        row.icon:SetSize(16, 16)
        row.icon:SetPoint("LEFT", row, "LEFT", col.x - 10, 0)
      end
    end
    ns.OnHover(row, function(tt, self) if not self.data then return false end rowTip(tt, self.data) end, "ANCHOR_RIGHT")
    ns.OnClick(row, function(self) return rowLeft(self) end, function(self) return rowMenu(self) end, "cooldown row")
    row.zones = {}
    for _, key in ipairs(ZONE_COLS) do
      local col
      for _, c in ipairs(COLS) do if c.key == key then col = c end end
      local z = CreateFrame("Button", nil, row)
      z:SetHeight(ROW_H)
      z:SetPoint("LEFT", row, "LEFT", col.x - 10, 0)
      z:SetWidth(col.w - 6)
      ns.OnClick(z, function() return rowLeft(row) end, function() return rowMenu(row) end, "cooldown zone")
      ns.OnHover(z, function(tt)
        local d = row.data
        if not d then return false end
        ZONES[key](tt, d)
      end, "ANCHOR_RIGHT", row)
      row.zones[key] = z
    end
    rowFrames[i] = row
  end

  panel.empty = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  panel.empty:SetPoint("TOPLEFT", 40, ROW_Y - 20)
  panel.empty:SetWidth(W - 60)
  panel.empty:SetJustifyH("LEFT")
  panel.empty:SetJustifyV("TOP")
end

-- ---- Entry points (UI.lua calls these)

function ns.CooldownHide()
  if panel then panel:Hide() end
end

function ns.CooldownRefresh()
  local frame = ns.UI.Frame()
  if not frame then return end
  if not panel then build() end
  panel:Show()
  ns.UI.SyncTabs(4)
  state = C.Compute()
  sortRows()
  updateHeaders()
  offset = math.max(0, math.min(offset, math.max(0, #view - ROWS)))
  if #view == 0 then
    panel.empty:SetText("No Alchemy, Tailoring or Leatherworking found on your characters. They have the profession cooldowns.")
    panel.empty:Show()
  else
    panel.empty:Hide()
  end
  render()
  ns.UI.SetStatus(statusParts())
end
