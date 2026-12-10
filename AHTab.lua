local _, ns = ...

-- A "CraftRank" tab on the auction house window (the one the player scans from), like Auctionator's.
--
-- How it is attached (documented because it decides how likely taint is):
--   * Blizzard's tabs are AuctionHouseFrame.Tabs entries bound to display modes (AuctionHouseFrameDisplayMode,
--     tabsForDisplayMode, PanelTemplates_SetNumTabs). Adding a tab or a display mode to those tables would put
--     our code into Blizzard's SetDisplayMode path, so we do not touch any of it.
--   * Our tab is a separate button placed after the right-most tab of the window (same spacing as the AuctionHouseFrame
--     XML), created from PanelTabButtonTemplate with a CraftRank frame as the creation parent (the template's
--     parentArray="Tabs" then fills our own table, not AuctionHouseFrame.Tabs) and re-parented to the window.
--   * "Right-most" is measured, not assumed: other auction house addons (Auctionator, Auctioneer, TSM) add tabs to the
--     same row, usually anchored to Blizzard's last tab like ours. T.Place looks at every tab-like button of the
--     window (Blizzard's Tabs, then any shown Button in the tab row), anchors ours behind the one that ends furthest
--     right and re-checks when the window shows, after short delays and after every display-mode change, because
--     the other addon may build its tabs after ours. If our tab would still overlap another one or leave the
--     screen, a plain button under the window is shown instead (the page is the same). /crank ahtab prints the
--     measurements.
--   * Its page is a plain frame over the window's content area. A click shows the page; any Blizzard tab hides
--     it again through hooksecurefunc(AuctionHouseFrame, "SetDisplayMode"), a post-hook that runs after
--     Blizzard's own code and cannot change what it does.
--   * Without the template (or without any tab to anchor to) the same page opens from a plain button
--     under the window. Without AuctionHouseFrame nothing is created; /crank scanmarket still works.
-- Every call that touches Blizzard frames is inside pcall.

ns.AHTab = {}
local T = ns.AHTab

local page, holder
local tab -- the clickable that is in use: the panel tab, or the fallback button
local panelTab, fallback -- the tab in the row, and the plain button under the window
local hooked = false
local widgets = {}
local state = { mode = "none" } -- what T.Place decided last (T.Diagnose prints it)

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
  local auto = CreateFrame("CheckButton", "CraftRankAHAutoScan", page, "UICheckButtonTemplate")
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

-- Blizzard's own tabs, in order (nothing here is changed; they are only read).
local function blizzardTabs(ahf)
  local list, seen = {}, {}
  local function add(f)
    if type(f) == "table" and not seen[f] and not ours(f) then seen[f] = true; list[#list + 1] = f end
  end
  add(ahf.BuyTab); add(ahf.SellTab); add(ahf.AuctionsTab)
  if type(ahf.Tabs) == "table" then for _, t in ipairs(ahf.Tabs) do add(t) end end
  return list
end

-- Every tab-like button of the window except ours. Returns the list and the Blizzard tab list.
local function collectTabs(ahf)
  local blizz = blizzardTabs(ahf)
  local list, seen = {}, {}
  for _, f in ipairs(blizz) do seen[f] = true; list[#list + 1] = f end
  -- the row the Blizzard tabs sit in (middle line)
  local rowY
  for _, f in ipairs(blizz) do
    local _, _, t, b = rect(f)
    if t then rowY = (t + b) / 2; break end
  end
  local kids = { pcall(ahf.GetChildren, ahf) }
  if kids[1] then
    for i = 2, #kids do
      local f = kids[i]
      if type(f) == "table" and not seen[f] and not ours(f) and isButton(f) then
        local name = call(f, "GetName") or ""
        local height = tonumber(call(f, "GetHeight")) or 0
        local l, r, t, b = rect(f)
        local inRow
        if l and rowY then
          inRow = math.abs((t + b) / 2 - rowY) <= ROW_TOLERANCE and height <= 48
        else
          inRow = name:find("Tab", 1, true) ~= nil -- no measurements yet: go by the name
        end
        if inRow and call(f, "IsShown") ~= false then seen[f] = true; list[#list + 1] = f end
      end
    end
  end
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
  fallback:SetPoint("TOPRIGHT", ahf, "BOTTOMRIGHT", -8, -4)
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
      state.mode, state.why = "button", "no tab template or no tab to anchor to"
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
    if relOf(panelTab) ~= anchor then
      panelTab:ClearAllPoints()
      panelTab:SetPoint("LEFT", anchor, "RIGHT", -15, 0)
    end
    state.anchor = nameOf(anchor, ahf)
    local v, other = verdict(ahf, panelTab, others)
    state.verdict = v
    state.collides = other and nameOf(other, ahf) or nil
    if v == "offscreen" or v == "overlap" then
      state.mode = "button"
      state.why = v == "overlap" and ("the tab would sit on top of " .. tostring(state.collides)) or "the tab would be off the screen"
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
end

-- Creates the tab and its page once AuctionHouseFrame exists. Returns true when something is there to click.
function T.Ensure()
  if page then return true end
  local ahf = AuctionHouseFrame
  if not ahf then return false end
  local ok, err = pcall(function()
    buildPage(ahf)
    if #blizzardTabs(ahf) > 0 then
      holder = CreateFrame("Frame", "CraftRankAHTabHolder", UIParent)
      holder:Hide()
      local okT, t = pcall(CreateFrame, "Button", "CraftRankAHTab", holder, "PanelTabButtonTemplate")
      if okT and t then
        t.panelTab = true
        t:SetParent(ahf)
        t:SetText("CraftRank")
        if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, t, 20, nil, 70) end
        panelTab = t
        ns.OnClick(t, function()
          if page:IsShown() then hidePage() else showPage() end
          return "tab"
        end)
        ns.OnHover(t, function(tt) tt:AddLine("CraftRank: scan the auction house, see what is listed.", 1, 1, 1, true) end, "ANCHOR_RIGHT")
      end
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
    ns.ReportError("auction house tab", err)
    return false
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

-- What T.Place decided: "tab" (in the tab row), "button" (plain button under the window, with the reason) or "none".
function T.Status() return state.mode, state.why end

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
  for _, b in ipairs({ panelTab, fallback }) do
    if b then
      local rel = relOf(b)
      lines[#lines + 1] = ("CraftRank %s %s: %s, %s, anchored to %s"):format(b == panelTab and "tab" or "button", nameOf(b, ahf),
        call(b, "IsShown") and "shown" or "hidden", describeRect(b), rel and nameOf(rel, ahf) or "?")
    end
  end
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

local f = CreateFrame("Frame")
f:RegisterEvent("AUCTION_HOUSE_SHOW")
f:RegisterEvent("ADDON_LOADED")
f:RegisterEvent("PLAYER_LOGIN")
ns.OnScript(f, "OnEvent", function(_, event, addon)
  if event == "ADDON_LOADED" and addon ~= "Blizzard_AuctionHouseUI" then return end
  if not ns.db then return end
  -- the frame exists right after its addon loaded; give Blizzard's own OnLoad a moment to finish
  ns.After(0, function()
    if T.Ensure() then placeSoon(event) end
  end, "auction house tab")
end, "auction house tab event")
