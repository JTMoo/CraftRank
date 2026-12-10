local _, ns = ...

-- A "CraftRank" tab on the auction house window (the one the player scans from), like Auctionator's.
--
-- How it is attached (documented because it decides how likely taint is):
--   * Blizzard's tabs are AuctionHouseFrame.Tabs entries bound to display modes (AuctionHouseFrameDisplayMode,
--     tabsForDisplayMode, PanelTemplates_SetNumTabs). Adding a tab or a display mode to those tables would put
--     our code into Blizzard's SetDisplayMode path, so we do not touch any of it.
--   * Our tab is a separate button placed after the last Blizzard tab (same spacing as the AuctionHouseFrame
--     XML), created from PanelTabButtonTemplate with a CraftRank frame as the creation parent (the template's
--     parentArray="Tabs" then fills our own table, not AuctionHouseFrame.Tabs) and re-parented to the window.
--   * Its page is a plain frame over the window's content area. A click shows the page; any Blizzard tab hides
--     it again through hooksecurefunc(AuctionHouseFrame, "SetDisplayMode"), a post-hook that runs after
--     Blizzard's own code and cannot change what it does.
--   * Without the template (or without AuctionHouseFrame.AuctionsTab) the same page opens from a plain button
--     under the window. Without AuctionHouseFrame nothing is created; /crank scanmarket still works.
-- Every call that touches Blizzard frames is inside pcall.

ns.AHTab = {}
local T = ns.AHTab

local page, tab, button, holder
local hooked = false
local widgets = {}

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

-- Creates the tab and its page once AuctionHouseFrame exists. Returns true when something is there to click.
function T.Ensure()
  if page then return true end
  local ahf = AuctionHouseFrame
  if not ahf then return false end
  local ok, err = pcall(function()
    buildPage(ahf)
    local anchor = ahf.AuctionsTab
    local list = type(ahf.Tabs) == "table" and ahf.Tabs or nil
    if list and #list > 0 then anchor = list[#list] end
    if anchor then
      holder = CreateFrame("Frame", "CraftRankAHTabHolder", UIParent)
      holder:Hide()
      local okT, t = pcall(CreateFrame, "Button", "CraftRankAHTab", holder, "PanelTabButtonTemplate")
      if okT and t then
        t.panelTab = true
        t:SetParent(ahf)
        t:SetText("CraftRank")
        t:SetPoint("LEFT", anchor, "RIGHT", -15, 0)
        if PanelTemplates_TabResize then pcall(PanelTemplates_TabResize, t, 20, nil, 70) end
        tab = t
      end
    end
    if not tab then
      tab = CreateFrame("Button", "CraftRankAHTab", ahf, "UIPanelButtonTemplate")
      tab:SetSize(110, 22)
      tab:SetText("CraftRank")
      tab:SetPoint("TOPRIGHT", ahf, "BOTTOMRIGHT", -8, -4)
    end
    ns.OnClick(tab, function()
      if page:IsShown() then hidePage() else showPage() end
      return "tab"
    end)
    ns.OnHover(tab, function(tt) tt:AddLine("CraftRank: scan the auction house, see what is listed.", 1, 1, 1, true) end, "ANCHOR_RIGHT")
    -- Blizzard's tabs hide our page (post-hook: Blizzard's code runs first and unchanged)
    if not hooked and hooksecurefunc and type(ahf.SetDisplayMode) == "function" then
      hooked = pcall(hooksecurefunc, ahf, "SetDisplayMode", function() hidePage() end)
    end
    ns.OnHook(ahf, "OnHide", function() hidePage() end) -- HookScript: Blizzard's own OnHide stays
  end)
  if not ok then
    ns.ReportError("auction house tab", err)
    return false
  end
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
  ns.After(0, function() T.Ensure() end, "auction house tab")
end, "auction house tab event")
