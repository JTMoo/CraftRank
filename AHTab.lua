local _, ns = ...

-- A "CraftRank" tab on the auction house window (the one the player scans from), like Auctionator's.
--
-- What the Forever client builds (checked in the Forever UI source, Blizzard_AuctionHouseUI): Forever's game type is
-- "camelot", a child of "mainline", so the window is the Mainline one: Shared/Blizzard_AuctionHouseFrame.xml with
-- BuyTab / SellTab / AuctionsTab (AuctionHouseFrameDisplayModeTabTemplate > AuctionHouseFrameTabTemplate >
-- PanelTabButtonTemplate, parentArray="Tabs") hanging below the window (BOTTOMLEFT 20,-28, 15 px into each other).
-- AuctionHouseFrameMixin:OnLoad runs PanelTemplates_SetNumTabs(self, #self.Tabs) once, tabsForDisplayMode maps
-- display modes to indexes.
--
-- How our tab is attached (documented because it decides how likely taint is):
--   * Nothing of Blizzard's is written: not Tabs, numTabs, tabsForDisplayMode, displayMode, SetDisplayMode. Adding an
--     addon tab through the AH's own tables or PanelTemplates_* on the window taints it, and ContainerFrame.lua calls
--     AuctionHouseFrame:IsListingAuctions / SetPostItem when a bag item is used, so that taint reaches the bags
--     (Auctionator's authors document the same in the README of LibAHTab, their library for AH tabs, which has a branch
--     for WOW_PROJECT_CAMELOT). Our way is the library's way: an own root frame, a child of the window, and the tab
--     created under it, so the template's parentArray="Tabs" fills the root's table, not AuctionHouseFrame.Tabs.
--   * The tab template is AuctionHouseFrameTabTemplate (what Blizzard's own tabs are made of, sizes itself in OnShow); when
--     the client does not know it the next templates of TAB_TEMPLATES are tried, and when none works the plain button is used
--     and the reason is told once in chat and stored in CraftRankDB.errors.
--   * Nothing is reparented: the tab is created where it stays (a re-parented button had its frame level and the template's
--     parentArray handled by the client in ways we could not see).
--   * "Right-most" is measured, not assumed: other auction house addons (Auctionator, Auctioneer, TSM) add tabs to the
--     same row. LibAHTab (Auctionator) puts its tabs under its OWN root frame, a grandchild of the window: until 0.22.0
--     only the window's direct children were looked at, so those tabs were never seen and ours was placed in the same slot,
--     right behind Blizzard's last tab, under or over Auctionator's first tab. T.Place now walks the window's whole tree (shown
--     frames, a few levels, a node cap), anchors ours behind the tab that ends furthest right and re-checks when the window
--     shows, after short delays and after every display-mode change, because the other addon may build its tabs after ours.
--     If our tab would still overlap another one, leave the screen or have no size, a plain button under the window is shown
--     instead (the page is the same). /crank ahtab prints the measurements and the properties of our tab or button.
--   * Its page is a plain frame over the window's content area. A click shows the page; any Blizzard tab hides
--     it again through hooksecurefunc(AuctionHouseFrame, "SetDisplayMode"), a post-hook that runs after
--     Blizzard's own code and cannot change what it does.
--   * Without AuctionHouseFrame nothing is created; /crank scanmarket still works. Every call that touches Blizzard frames
--     is inside pcall.

ns.AHTab = {}
local T = ns.AHTab

local page, holder
local tab -- the clickable that is in use: the panel tab, or the fallback button
local panelTab, fallback -- the tab in the row, and the plain button under the window
local hooked = false
local widgets = {}
local state = { mode = "none" } -- what T.Place decided last (T.Diagnose prints it)
local TAB_TEMPLATES = { "AuctionHouseFrameTabTemplate", "AuctionHouseFrameDisplayModeTabTemplate", "PanelTabButtonTemplate" }
local usedTemplate, templateErrors -- the template the tab was made from, and why the others failed
local told = {}

-- Never silently missing: the reason goes to the error list (CraftRankDB.errors, /crank errors) and, once per session, to the chat.
local function problem(label, reason)
  reason = tostring(reason)
  state.problem = state.problem or reason
  if not told[label .. reason] then
    told[label .. reason] = true
    if ns.Print then ns.Print("The CraftRank tab on the auction house has a problem: " .. reason:sub(1, 300) .. " A button under the window opens the same page. /crank ahtab shows more.") end
  end
  ns.ReportError(label, reason)
end

local function fmt(n) return ns.FormatCount and ns.FormatCount(n) or tostring(n) end

-- Text of the "last scan" line.
local function lastScanText()
  local st = ns.Market.Stats()
  if not st.last then return "No scan yet. CraftRank needs its own scan: Auctioneer's page-by-page scan is not read." end
  local text = ("Last scan: %s. %s of %s tracked items were on the auction house"):format(
    ns.FormatAge(ns.Now() - st.last), fmt(st.items), fmt(st.tracked))
  if st.priced > 0 then text = text .. (", prices stored for %s items"):format(fmt(st.priced)) end
  return text .. "."
end

-- Redraws the page (called while a scan runs and whenever the market data changes).
function ns.AHTabUpdate()
  if not (page and widgets.status) then return end
  local M = ns.Market
  local p = M.Progress()
  local busy = p ~= nil
  local text, fraction = "Ready.", 0
  if p then
    if p.state == "waiting" then
      text = ("Waiting for the auction house... %d s"):format(p.waited or 0)
    elseif p.state == "reading" then
      fraction = p.total > 0 and p.read / p.total or 0
      text = ("Reading %s of %s entries (%d%%), %d frames"):format(fmt(p.read), fmt(p.total), math.floor(fraction * 100), p.frames or 0)
    else
      fraction = p.total > 0 and p.read / p.total or 1
      text = ("Storing prices: %s of %s items, %d frames"):format(fmt(p.read), fmt(p.total), p.frames or 0)
    end
  end
  widgets.status:SetText(text)
  widgets.barFill:SetWidth(math.max(1, 300 * math.min(1, fraction)))
  widgets.barFill:SetShown(busy and fraction > 0)
  widgets.scan:SetText(busy and M.ButtonText() or "Scan auction house")
  if busy or not M.Available() then widgets.scan:Disable() else widgets.scan:Enable() end
  widgets.last:SetText(lastScanText())
  if widgets.auto then
    local on = ns.db and ns.db.settings.autoScan and true or false
    widgets.auto:SetChecked(on)
    widgets.autoText:SetText(M.AutoStatus() or "")
  end
  widgets.open:SetText((CraftRankFrame and CraftRankFrame:IsShown()) and "Close CraftRank" or "Open CraftRank")
  local notice = M.Notice()
  widgets.notice:SetText(notice or "")
  widgets.notice:SetShown(notice ~= nil)
end

local function selectTab(on)
  if not tab then return end
  if tab.panelTab and PanelTemplates_SelectTab and PanelTemplates_DeselectTab then
    pcall(on and PanelTemplates_SelectTab or PanelTemplates_DeselectTab, tab)
  elseif on then tab:Disable() else tab:Enable() end
end

local function showPage()
  if not page then return end
  page:Show()
  selectTab(true)
  ns.AHTabUpdate()
end

local function hidePage()
  if not page then return end
  page:Hide()
  selectTab(false)
end

local function buildPage(parent)
  page = CreateFrame("Frame", "CraftRankAHPage", parent)
  page:SetPoint("TOPLEFT", parent, "TOPLEFT", 5, -26)
  page:SetPoint("BOTTOMRIGHT", parent, "BOTTOMRIGHT", -5, 30)
  page:SetFrameStrata("HIGH")
  page:SetFrameLevel((tonumber(parent:GetFrameLevel()) or 1) + 40)
  page:EnableMouse(true) -- nothing of the window below may react through it
  local bg = page:CreateTexture(nil, "BACKGROUND")
  bg:SetAllPoints()
  bg:SetColorTexture(0.04, 0.04, 0.06, 1)
  page:Hide()

  local title = page:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
  title:SetPoint("TOP", 0, -28)
  title:SetText("CraftRank")
  local sub = page:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  sub:SetPoint("TOP", title, "BOTTOM", 0, -8)
  sub:SetText("Scan the auction house to see what is listed and to get CraftRank's own prices.")

  local scan = CreateFrame("Button", "CraftRankAHScanButton", page, "UIPanelButtonTemplate")
  scan:SetSize(260, 48)
  scan:SetPoint("TOP", sub, "BOTTOM", 0, -26)
  scan:SetText("Scan auction house")
  ns.OnClick(scan, function() ns.Market.RequestScan() end)
  ns.OnHover(scan, function(tt)
    if not ns.Market.Available() then
      tt:AddLine("This client has no full auction scan.", 1, 0.5, 0.25, true)
    elseif ns.Market.Scanning() or ns.Market.Waiting() then
      tt:AddLine("A scan is running.", 1, 0.5, 0.25, true)
    else
      tt:AddLine("Asks the game for the whole auction list once and reads it. Nothing is bought or bid.", 1, 1, 1, true)
    end
  end, "ANCHOR_TOP")
  widgets.scan = scan

  -- Scan automatically when the AH opens (the same setting as the options page)
  local okAuto, auto = pcall(CreateFrame, "CheckButton", "CraftRankAHAutoScan", page, "UICheckButtonTemplate")
  if okAuto and auto then
    auto:SetSize(26, 26)
    auto:SetPoint("TOPLEFT", scan, "BOTTOMLEFT", 0, -8)
    local autoLabel = auto:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    autoLabel:SetPoint("LEFT", auto, "RIGHT", 4, 0)
    autoLabel:SetText("Scan automatically when the AH opens")
    auto.label = autoLabel
    ns.OnClick(auto, function(self)
      ns.db.settings.autoScan = self:GetChecked() and true or false
      ns.SettingsChanged()
      return self:GetChecked() and "select" or "off"
    end)
    ns.OnHover(auto, function(tt)
      tt:AddLine("Scan automatically when the AH opens", 1, 0.82, 0)
      tt:AddLine(("Starts a scan about a second after the window opens when the last scan is older than %d minutes (/crank autoscan <minutes>), no scan is running, no other addon is reading the list and you are not in combat. The window stays usable while it reads."):format(ns.Market.AutoGapMinutes()), 1, 1, 1, true)
      local why = ns.Market.AutoStatus()
      if why then tt:AddLine(why, 1, 0.82, 0, true) end
    end, "ANCHOR_RIGHT")
    widgets.auto = auto
  else
    ns.ReportError("auction house tab (auto-scan box)", auto) -- the page works without it (/crank autoscan)
  end

  local barBg = page:CreateTexture(nil, "ARTWORK")
  barBg:SetSize(300, 10)
  barBg:SetPoint("TOP", scan, "BOTTOM", 0, -46)
  barBg:SetColorTexture(0.15, 0.15, 0.18, 1)
  local fill = page:CreateTexture(nil, "OVERLAY")
  fill:SetSize(1, 10)
  fill:SetPoint("TOPLEFT", barBg, "TOPLEFT", 0, 0)
  fill:SetColorTexture(1, 0.82, 0, 1)
  fill:Hide()
  widgets.barFill = fill

  local status = page:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  status:SetPoint("TOP", barBg, "BOTTOM", 0, -8)
  widgets.status = status

  local last = page:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  last:SetPoint("TOP", status, "BOTTOM", 0, -20)
  last:SetWidth(560)
  last:SetJustifyH("CENTER")
  widgets.last = last

  local autoText = page:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  autoText:SetPoint("TOP", last, "BOTTOM", 0, -10)
  autoText:SetWidth(560)
  autoText:SetJustifyH("CENTER")
  widgets.autoText = autoText

  local notice = page:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  notice:SetPoint("TOP", autoText, "BOTTOM", 0, -12)
  notice:SetWidth(560)
  notice:SetJustifyH("CENTER")
  notice:SetTextColor(1, 0.6, 0.2)
  widgets.notice = notice

  local info = page:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  info:SetPoint("BOTTOM", 0, 64)
  info:SetWidth(600)
  info:SetJustifyH("CENTER")
  info:SetText("CraftRank scans when you click, and by itself when the window opens if the box is ticked. It never buys, bids or posts. Auctioneer or Auctionator keep working next to it.")

  local open = CreateFrame("Button", "CraftRankAHOpenButton", page, "UIPanelButtonTemplate")
  open:SetSize(150, 24)
  open:SetPoint("BOTTOM", 0, 28)
  open:SetText("Open CraftRank")
  ns.OnClick(open, function()
    ns.ToggleUI()
    ns.AHTabUpdate()
    return (CraftRankFrame and CraftRankFrame:IsShown()) and "select" or "off"
  end)
  ns.OnHover(open, function(tt) tt:AddLine("Opens or closes the CraftRank window.", 1, 1, 1, true) end, "ANCHOR_TOP")
  widgets.open = open
end

-- ---- Placement ----------------------------------------------------------------------------------------

local OVERLAP_OK = 20 -- Blizzard's own tabs overlap by 15 (the -15 offset); more than this is a collision
local ROW_TOLERANCE = 22 -- a tab belongs to the row when its middle is this close to the Blizzard tabs' middle
local ROW_BELOW = 16 -- ... and its top is at most this far above the window's bottom edge (the row hangs below the window)
local GAP_BLIZZARD, GAP_OTHER = -15, 3 -- behind Blizzard's tab as its own XML does; behind another addon's like LibAHTab does
local MAX_DEPTH, MAX_VISIT = 4, 2500 -- how deep and how far the walk through the window's frames goes

local function call(obj, method, ...)
  if not (obj and obj[method]) then return nil end
  local ok, a, b, c, d = pcall(obj[method], obj, ...)
  if ok then return a, b, c, d end
end

local function rect(f)
  local l, r, t, b = call(f, "GetLeft"), call(f, "GetRight"), call(f, "GetTop"), call(f, "GetBottom")
  if type(l) == "number" and type(r) == "number" and type(t) == "number" and type(b) == "number" then return l, r, t, b end
end

local function describeRect(f)
  local l, r, t, b = rect(f)
  if not l then return "no position yet" end
  return ("x %d..%d, y %d..%d"):format(l, r, b, t)
end

local function relOf(f, i)
  local ok, _, rel = pcall(f.GetPoint, f, i or 1)
  if ok and type(rel) == "table" then return rel end
end

-- Is `frame` anchored to `target`, directly or through other frames? (Anchoring to such a frame would be a cycle.)
local function anchoredTo(frame, target, depth)
  depth = depth or 0
  if frame == target then return true end
  if depth > 12 or not frame then return false end
  local n = tonumber(call(frame, "GetNumPoints")) or 1
  for i = 1, math.max(1, math.min(n, 6)) do
    local rel = relOf(frame, i)
    if rel and rel ~= frame and anchoredTo(rel, target, depth + 1) then return true end
  end
  return false
end

local function ours(f)
  return f == panelTab or f == fallback or f == tab or (page and f == page) or f == holder
end

local function nameOf(f, ahf)
  local n = call(f, "GetName")
  if n then return n end
  if ahf and type(ahf.Tabs) == "table" then
    for i, t in ipairs(ahf.Tabs) do if t == f then return "Tabs[" .. i .. "]" end end
  end
  return "<unnamed " .. tostring(call(f, "GetObjectType") or "frame") .. ">"
end

local function isButton(f)
  local t = call(f, "GetObjectType")
  return t == "Button" or t == "CheckButton"
end

-- Blizzard's own three tabs (nothing here is changed; they are only read).
local function blizzardTabs(ahf)
  local list, seen = {}, {}
  local function add(f)
    if type(f) == "table" and not seen[f] and not ours(f) then seen[f] = true; list[#list + 1] = f end
  end
  add(ahf.BuyTab); add(ahf.SellTab); add(ahf.AuctionsTab)
  return list
end

local function inTabsTable(ahf, f)
  if type(ahf.Tabs) ~= "table" then return false end
  for _, t in ipairs(ahf.Tabs) do if t == f then return true end end
  return false
end

-- Calls fn(button) for every Button below the window (children, grandchildren, ... down to MAX_DEPTH, only through shown
-- frames, at most MAX_VISIT frames). LibAHTab keeps its tabs under a root frame of its own, so a look at the window's
-- direct children is not enough.
local function eachButton(ahf, fn)
  local visited = 0
  local function walk(f, depth)
    if depth > MAX_DEPTH or visited > MAX_VISIT then return end
    local kids = { pcall(f.GetChildren, f) }
    if not kids[1] then return end
    for i = 2, #kids do
      local c = kids[i]
      if type(c) == "table" and not ours(c) then
        visited = visited + 1
        if isButton(c) then fn(c) end
        if call(c, "IsShown") ~= false then walk(c, depth + 1) end
      end
    end
  end
  walk(ahf, 1)
  return visited
end

-- Every tab-like button of the window except ours. Returns the list and the Blizzard tab list.
local function collectTabs(ahf)
  local blizz = blizzardTabs(ahf)
  local list, seen = {}, {}
  for _, f in ipairs(blizz) do seen[f] = true; list[#list + 1] = f end
  -- the row the Blizzard tabs sit in (middle line), and the bottom edge of the window
  local rowY
  for _, f in ipairs(blizz) do
    local _, _, t, b = rect(f)
    if t then rowY = (t + b) / 2; break end
  end
  local _, _, _, windowBottom = rect(ahf)
  local function take(f)
    if seen[f] or ours(f) or call(f, "IsShown") == false then return end
    seen[f] = true; list[#list + 1] = f
  end
  -- entries another addon put into AuctionHouseFrame.Tabs
  if type(ahf.Tabs) == "table" then for _, f in ipairs(ahf.Tabs) do if type(f) == "table" then take(f) end end end
  eachButton(ahf, function(f)
    if seen[f] or call(f, "IsShown") == false then return end
    local name = call(f, "GetName") or ""
    local height = tonumber(call(f, "GetHeight")) or 0
    local l, r, t, b = rect(f)
    local inRow
    if l and rowY then
      inRow = math.abs((t + b) / 2 - rowY) <= ROW_TOLERANCE and height <= 48
        and (not windowBottom or t <= windowBottom + ROW_BELOW)
    else
      inRow = name:find("Tab", 1, true) ~= nil -- no measurements yet: go by the name
    end
    if inRow then take(f) end
  end)
  return list, blizz
end

-- Where do we stand? Returns "ok", "unknown", "offscreen" or "overlap" (with the other tab's name).
local function verdict(ahf, button, others)
  local l, r, t, b = rect(button)
  if not l then return "unknown" end
  local screenR = tonumber(call(UIParent, "GetRight"))
  if (screenR and r > screenR + 1) or l < -1 then return "offscreen" end
  for _, f in ipairs(others) do
    if f ~= button and call(f, "IsShown") ~= false and not anchoredTo(f, button) then
      local fl, fr, ft, fb = rect(f)
      if fl then
        local across = math.min(r, fr) - math.max(l, fl)
        local down = math.min(t, ft) - math.max(b, fb)
        if across > OVERLAP_OK and down > 4 then return "overlap", f end
      end
    end
  end
  return "ok"
end

-- Can the player see this button? (Checked on the real thing: a tab can exist and still be zero-size, transparent or hidden.)
-- Returns nil when it is fine, else the reason.
local function unseen(ahf, button)
  local w, h = tonumber(call(button, "GetWidth")), tonumber(call(button, "GetHeight"))
  if w and h and (w < 20 or h < 10) then return ("the tab is only %dx%d"):format(w, h) end
  local alpha = tonumber(call(button, "GetEffectiveAlpha") or call(button, "GetAlpha"))
  if alpha and alpha < 0.05 then return "the tab is transparent" end
  -- (a tab we hid ourselves, because the plain button is in use, is not "hidden by something else")
  if call(ahf, "IsShown") and call(button, "IsShown") and call(button, "IsVisible") == false then
    return "the tab is hidden although the window is shown"
  end
end

local function setActive(btn)
  if tab == btn then return end
  local wasOpen = page and page:IsShown()
  if tab and tab ~= btn then
    if tab == panelTab and PanelTemplates_DeselectTab and tab.panelTab then pcall(PanelTemplates_DeselectTab, tab) end
    tab:Hide()
  end
  tab = btn
  if tab then tab:Show() end
  if wasOpen then showPage() end
end

local function ensureFallback(ahf)
  if fallback then return fallback end
  fallback = CreateFrame("Button", panelTab and "CraftRankAHButton" or "CraftRankAHTab", ahf, "UIPanelButtonTemplate")
  fallback:SetSize(110, 22)
  fallback:SetText("CraftRank")
  -- under the tab row (the row hangs 28 px below the window and may reach its right end), so a crowded row never covers it
  fallback:SetPoint("TOPRIGHT", ahf, "BOTTOMRIGHT", -8, -34)
  fallback:Hide()
  ns.OnClick(fallback, function()
    if page:IsShown() then hidePage() else showPage() end
    return "tab"
  end)
  ns.OnHover(fallback, function(tt) tt:AddLine("CraftRank: scan the auction house, see what is listed.", 1, 1, 1, true) end, "ANCHOR_RIGHT")
  return fallback
end

-- Puts the tab behind the right-most other tab and checks the result. Safe to call at any time and as often as
-- you like: it only moves our own button.
function T.Place(reason)
  local ahf = AuctionHouseFrame
  if not (ahf and page) then return state end
  local ok, err = pcall(function()
    state.reason = reason
    if not panelTab then
      -- nothing to attach a tab to: the plain button under the window
      state.mode, state.why = "button", "no tab could be created" .. (templateErrors and (" (" .. templateErrors .. ")") or "")
      setActive(ensureFallback(ahf))
      return
    end
    local others, blizz = collectTabs(ahf)
    state.others = #others
    -- the right-most one that is not (indirectly) anchored to us; without measurements the last Blizzard tab
    local anchor, anchorRight
    for _, f in ipairs(others) do
      if not anchoredTo(f, panelTab) then
        local _, r = rect(f)
        if r and (not anchorRight or r > anchorRight) then anchor, anchorRight = f, r end
      end
    end
    if not anchor then anchor = blizz[#blizz] or others[#others] end
    if not anchor then
      state.mode, state.why = "button", "no tab found to anchor to"
      setActive(ensureFallback(ahf))
      return
    end
    local isBlizz = false
    for _, f in ipairs(blizz) do if f == anchor then isBlizz = true end end
    local gap = isBlizz and GAP_BLIZZARD or GAP_OTHER
    if relOf(panelTab) ~= anchor or state.gap ~= gap then
      panelTab:ClearAllPoints()
      panelTab:SetPoint("LEFT", anchor, "RIGHT", gap, 0)
      state.gap = gap
    end
    state.anchor = nameOf(anchor, ahf)
    local v, other = verdict(ahf, panelTab, others)
    state.verdict = v
    state.collides = other and nameOf(other, ahf) or nil
    local gone = unseen(ahf, panelTab)
    if v == "offscreen" or v == "overlap" or gone then
      state.mode = "button"
      state.why = gone or (v == "overlap" and ("the tab would sit on top of " .. tostring(state.collides)) or "the tab would be off the screen")
      setActive(ensureFallback(ahf))
    else
      state.mode, state.why = "tab", nil
      setActive(panelTab)
    end
  end)
  if not ok then
    ns.ReportError("auction house tab placement", err)
    -- never leave the player without a way in
    pcall(function() setActive(ensureFallback(ahf)) end)
    state.mode, state.why = "button", "placement failed: " .. tostring(err)
  end
  return state
end

-- Place now and again shortly after: other addons build their tabs when the window loads or opens.
local function placeSoon(reason)
  T.Place(reason)
  ns.After(0.5, function() T.Place(reason .. "+0.5s") end, "auction house tab placement")
  ns.After(2, function() T.Place(reason .. "+2s") end, "auction house tab placement")
  ns.After(5, function() T.Place(reason .. "+5s") end, "auction house tab placement")
end

-- The tab: a child of an own holder frame (a child of the window), so the template's parentArray="Tabs" fills the holder's
-- table and AuctionHouseFrame.Tabs stays untouched; created where it stays (no SetParent). The first template of
-- TAB_TEMPLATES the client knows is used.
local function createTab(ahf)
  local okH, h = pcall(CreateFrame, "Frame", "CraftRankAHTabHolder", ahf)
  if not (okH and h) then return nil, "holder: " .. tostring(h) end
  holder = h
  holder:SetSize(1, 1)
  holder:SetPoint("BOTTOMLEFT", ahf, "BOTTOMLEFT", 0, 0)
  local errs = {}
  for _, template in ipairs(TAB_TEMPLATES) do
    local okT, t = pcall(CreateFrame, "Button", "CraftRankAHTab", holder, template)
    if okT and t then
      usedTemplate = template
      return t
    end
    local msg = tostring(t)
    errs[#errs + 1] = msg:find("inherited node", 1, true) and (template .. " is not known to the client")
      or (template .. ": " .. msg:gsub("^.-:%d+: ", ""):sub(1, 80))
  end
  return nil, table.concat(errs, "; ")
end

-- Creates the tab and its page once AuctionHouseFrame exists. Returns true when something is there to click.
function T.Ensure()
  if page then return true end
  local ahf = AuctionHouseFrame
  if not ahf then return false end
  local okPage, errPage = pcall(buildPage, ahf)
  if not okPage then problem("auction house tab page", "the page could not be built (" .. tostring(errPage) .. ").") end
  if not page then return false end
  local ok, err = pcall(function()
    local t, why = createTab(ahf)
    if t then
      t.panelTab = true
      t:SetText("CraftRank")
      if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, t, 20, nil, 70) end
      panelTab = t
      ns.OnClick(t, function()
        if page:IsShown() then hidePage() else showPage() end
        return "tab"
      end)
      ns.OnHover(t, function(tt) tt:AddLine("CraftRank: scan the auction house, see what is listed.", 1, 1, 1, true) end, "ANCHOR_RIGHT")
    else
      templateErrors = why
      problem("auction house tab", "no tab could be created (" .. tostring(why) .. ").")
    end
    T.Place("create")
    -- Blizzard's tabs hide our page (post-hook: Blizzard's code runs first and unchanged)
    if not hooked and hooksecurefunc and type(ahf.SetDisplayMode) == "function" then
      hooked = pcall(hooksecurefunc, ahf, "SetDisplayMode", function() hidePage(); T.Place("display mode") end)
    end
    ns.OnHook(ahf, "OnHide", function() hidePage() end) -- HookScript: Blizzard's own OnHide stays
    ns.OnHook(ahf, "OnShow", function() placeSoon("shown") end)
  end)
  if not ok then
    problem("auction house tab", tostring(err))
    pcall(function() T.Place("error") end)
  end
  placeSoon("create")
  return true
end

-- Shows the CraftRank page of the auction house window (the status line and checklist clicks use it). True when it is shown.
function T.Open()
  if not T.Ensure() then return false end
  showPage()
  return page ~= nil and page:IsShown()
end

function T.Page() return page end
function T.Tab() return tab end
function T.PanelTab() return panelTab end
function T.Fallback() return fallback end
function T.Template() return usedTemplate end

-- What T.Place decided: "tab" (in the tab row), "button" (plain button under the window, with the reason) or "none".
function T.Status() return state.mode, state.why end

-- One line with everything that decides whether the player can see the button b (a tab or the fallback button).
local function describeButton(b, ahf)
  local parent = call(b, "GetParent")
  local rel = relOf(b)
  local w, h = tonumber(call(b, "GetWidth")), tonumber(call(b, "GetHeight"))
  local alpha = tonumber(call(b, "GetEffectiveAlpha") or call(b, "GetAlpha"))
  return ("CraftRank %s %s: parent %s, %s%s, alpha %s, size %sx%s, level %s %s, %s, anchored to %s, listed in AuctionHouseFrame.Tabs: %s"):format(
    b == panelTab and "tab" or "button", nameOf(b, ahf), parent and nameOf(parent, ahf) or "?",
    call(b, "IsShown") and "shown" or "hidden", call(b, "IsVisible") and " and visible" or ", not visible",
    alpha and ("%.2f"):format(alpha) or "?", w and ("%d"):format(w) or "?", h and ("%d"):format(h) or "?",
    tostring(call(b, "GetFrameLevel") or "?"), tostring(call(b, "GetFrameStrata") or "?"),
    describeRect(b), rel and nameOf(rel, ahf) or "?", inTabsTable(ahf, b) and "yes" or "no")
end

-- The CraftRank button(s) in use, one line each (the selftest and /crank ahtab print them).
function T.Describe()
  local ahf = AuctionHouseFrame
  local out = {}
  if not ahf then return out end
  if panelTab then out[#out + 1] = describeButton(panelTab, ahf) end
  if fallback then out[#out + 1] = describeButton(fallback, ahf) end
  return out
end

-- The measurements /crank ahtab prints: a list of lines and a one-line verdict (PASS or FAIL, text).
function T.Diagnose()
  local lines = {}
  local ahf = AuctionHouseFrame
  if not ahf then
    return { "AuctionHouseFrame does not exist yet (open the auction house once)." }, "SKIP", "the auction house window is not loaded yet"
  end
  lines[#lines + 1] = ("AuctionHouseFrame: %s, %s"):format(call(ahf, "IsShown") and "shown" or "hidden", describeRect(ahf))
  if page then T.Place("diagnose") end
  local others, blizz = collectTabs(ahf)
  local isBlizz = {}
  for _, f in ipairs(blizz) do isBlizz[f] = true end
  for _, f in ipairs(others) do
    lines[#lines + 1] = ("%s tab %s: %s%s"):format(isBlizz[f] and "Blizzard" or "other addon", nameOf(f, ahf), describeRect(f),
      call(f, "IsShown") == false and " (hidden)" or "")
  end
  if #others == 0 then lines[#lines + 1] = "no other tabs found" end
  for _, l in ipairs(T.Describe()) do lines[#lines + 1] = l end
  -- which tab templates this client knows (C_XMLUtil.GetTemplateInfo returns nothing for an unknown one)
  if C_XMLUtil and C_XMLUtil.GetTemplateInfo then
    local known = {}
    for _, template in ipairs(TAB_TEMPLATES) do
      local okI, info = pcall(C_XMLUtil.GetTemplateInfo, template)
      known[#known + 1] = template .. (okI and info and ": known" or ": unknown")
    end
    lines[#lines + 1] = "templates: " .. table.concat(known, ", ")
  end
  lines[#lines + 1] = ("tab made from: %s%s"):format(tostring(usedTemplate or "nothing"), templateErrors and (" (failed: " .. templateErrors .. ")") or "")
  if state.problem then lines[#lines + 1] = "problem: " .. state.problem end
  lines[#lines + 1] = ("placement: %s%s (checked on: %s)"):format(state.mode, state.why and (", " .. state.why) or "", tostring(state.reason))
  if not page then return lines, "FAIL", "the CraftRank tab was never created (see /crank errors)" end
  if state.mode == "tab" then
    local v = state.verdict
    return lines, "PASS", ("tab placed behind %s%s"):format(tostring(state.anchor),
      v == "unknown" and " (no measurements yet, position not verified)" or "")
  end
  if state.mode == "button" then return lines, "PASS", "the CraftRank button under the window is used instead of a tab (" .. tostring(state.why) .. ")" end
  return lines, "FAIL", "no way into the CraftRank page is visible"
end

-- Where the CraftRank page is shown instead of the auction house's own content.
function T.IsShown() return page ~= nil and page:IsShown() end

-- Creates the tab, and tries again a few times while the window is still missing (the auction house is open and Blizzard's
-- frame was not there yet): silence is not an answer, the last attempt says so.
local RETRY = { 0.5, 2, 5 }
local ahOpen = false -- AUCTION_HOUSE_SHOW seen and not closed yet (ns.AH.IsOpen needs the frame, which is what is missing here)
local function tryEnsure(event, attempt)
  local fresh = page == nil -- a fresh build already places itself (and again 0.5, 2 and 5 s later)
  if T.Ensure() then
    if not fresh then placeSoon(event) end
    return
  end
  if AuctionHouseFrame == nil and event == "AUCTION_HOUSE_SHOW" then
    if attempt <= #RETRY then
      ns.After(RETRY[attempt], function() tryEnsure(event, attempt + 1) end, "auction house tab")
    elseif ahOpen then
      problem("auction house tab", "the auction house is open but AuctionHouseFrame does not exist.")
    end
  end
end

local f = CreateFrame("Frame")
f:RegisterEvent("AUCTION_HOUSE_SHOW")
f:RegisterEvent("AUCTION_HOUSE_CLOSED")
f:RegisterEvent("ADDON_LOADED")
f:RegisterEvent("PLAYER_LOGIN")
ns.OnScript(f, "OnEvent", function(_, event, addon)
  -- ADDON_LOADED of other addons is noise; when Blizzard_AuctionHouseUI was loaded before CraftRank (another addon asked
  -- for it) that event never reaches us, so PLAYER_LOGIN and AUCTION_HOUSE_SHOW look for the frame too
  if event == "AUCTION_HOUSE_CLOSED" then ahOpen = false; return end
  if event == "AUCTION_HOUSE_SHOW" then ahOpen = true end
  if event == "ADDON_LOADED" and addon ~= "Blizzard_AuctionHouseUI" then return end
  if not ns.db then return end
  -- the frame exists right after its addon loaded; give Blizzard's own OnLoad a moment to finish
  ns.After(0, function() tryEnsure(event, 1) end, "auction house tab")
end, "auction house tab event")
