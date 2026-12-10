local _, ns = ...

-- The guided tour (0.18.0): a step-by-step walk over the real window.
--
-- Why an own overlay: Blizzard's HelpPlate (Blizzard_HelpPlate, checked in the Forever UI source) is a load-on-demand
-- overview with tiles and tooltips on a dimmed canvas, not a Back/Next flow, and it cannot anchor to our controls
-- or fall back to a text-only callout. So each step is: a gold box with a glow around the real element, an arrow
-- and a callout (title, a few sentences, "Step N of M", Back / Next / Skip tour).
--
-- Rules:
--   * Nothing here clicks for the player. It only shows the window, switches to the Crafts tab and, for the shopping
--     list step, selects the first craft (what a left-click does) so the panel exists.
--   * A step anchors to a real frame. When there is none (auction house closed, no craft listed, no Leveling tab) it
--     is either shown as a text-only callout at the window, or dropped (steps flagged `skip`).
--   * Escape ends the tour. It is taken through the game menu's handler list (RegisterGameMenuEscHandler, the
--     Forever UI source: ToggleGameMenu runs the handlers, CloseAllWindows is the last one). While the tour runs
--     NOTHING of ours is on UISpecialFrames (ns.SyncEscape): every Blizzard panel in the "center" or "full" area calls
--     CloseWindows -> CloseSpecialWindows when it opens (UIParentPanelManager.lua), and so do control loss, entering the
--     world and the UI being shown again. With the old design (the callout on UISpecialFrames) the first Settings,
--     game menu or add-on list that opened hid the callout and the window and the tour ended at once, marked as seen.
--     Without the handler API the callout is on the list as before (the fallback).
--   * Skip tour, Done and Escape end it for good (CraftRankDB.tourDone). Closing the window ends it too but it is
--     offered again (at most MAX_AUTO automatic starts), so a tour cut short is not lost.
--   * First window open of a new user starts it (ns.Tour.MaybeStart from the window's OnShow). Users from before the
--     tour get one chat line (Core.lua), the ? button in the title bar and /crank tour replay it.

ns.Tour = {}
local T = ns.Tour

local WIDTH = 330
local GOLD = { 1, 0.82, 0 }

local callout, arrow, bars, glows
local list, index = {}, 0
local MAX_AUTO = 3 -- automatic starts for a user who closes the window before the end
T.active = false

-- Escape through the game menu's handler list (once). False when this client has no such list.
local escRegistered, escTried = false, false
local function registerEscape()
  if escTried then return end
  escTried = true
  if type(RegisterGameMenuEscHandler) == "function" and type(GameMenuEscPriority) == "table" then
    local ok = pcall(RegisterGameMenuEscHandler, GameMenuEscPriority.AddOn, ns.Safe(function()
      if T.active then T.Stop(); return true end
      return false
    end, "tour escape"))
    escRegistered = ok and true or false
  end
end
function T.EscapeHandled() return escRegistered end

-- One ring of 4 edge textures around `f`: `inset` px outside its edge (negative: inside), `thick` px wide.
local function addRing(f, layer, inset, thick, r, g, b, a)
  local function edge()
    local t = f:CreateTexture(nil, layer)
    t:SetColorTexture(r, g, b, a)
    return t
  end
  local o = inset + thick
  local top = edge()
  top:SetPoint("TOPLEFT", f, "TOPLEFT", -o, o)
  top:SetPoint("TOPRIGHT", f, "TOPRIGHT", o, o)
  top:SetHeight(thick)
  local bottom = edge()
  bottom:SetPoint("BOTTOMLEFT", f, "BOTTOMLEFT", -o, -o)
  bottom:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", o, -o)
  bottom:SetHeight(thick)
  local left = edge()
  left:SetPoint("TOPLEFT", f, "TOPLEFT", -o, inset)
  left:SetPoint("BOTTOMLEFT", f, "BOTTOMLEFT", -o, -inset)
  left:SetWidth(thick)
  local right = edge()
  right:SetPoint("TOPRIGHT", f, "TOPRIGHT", o, inset)
  right:SetPoint("BOTTOMRIGHT", f, "BOTTOMRIGHT", o, -inset)
  right:SetWidth(thick)
end

-- The highlight: a faint fill, a 2 px gold border and two fading rings outside it (the glow). Never takes the mouse.
local function makeGlow(n)
  local g = CreateFrame("Frame", "CraftRankTourGlow" .. n, UIParent)
  g:SetFrameStrata("DIALOG")
  g:SetFrameLevel(5)
  g:EnableMouse(false)
  local fill = g:CreateTexture(nil, "BACKGROUND")
  fill:SetAllPoints()
  fill:SetColorTexture(GOLD[1], GOLD[2], GOLD[3], 0.10)
  addRing(g, "OVERLAY", -1, 2, GOLD[1], GOLD[2], GOLD[3], 1)
  addRing(g, "OVERLAY", 1, 3, GOLD[1], GOLD[2], GOLD[3], 0.30)
  addRing(g, "OVERLAY", 4, 3, GOLD[1], GOLD[2], GOLD[3], 0.12)
  g:Hide()
  return g
end

-- The arrow is a stack of bars (no texture file to depend on): it points `dir` = up, down, left or right.
local function layoutArrow(dir)
  local vertical = dir == "up" or dir == "down"
  arrow:SetSize(vertical and 26 or 18, vertical and 18 or 26)
  for i, b in ipairs(bars) do
    local len, pos = 4 * i, (i - 1) * 3
    b:ClearAllPoints()
    if dir == "up" then b:SetSize(len, 3); b:SetPoint("TOP", arrow, "TOP", 0, -pos)
    elseif dir == "down" then b:SetSize(len, 3); b:SetPoint("BOTTOM", arrow, "BOTTOM", 0, pos)
    elseif dir == "left" then b:SetSize(3, len); b:SetPoint("LEFT", arrow, "LEFT", pos, 0)
    else b:SetSize(3, len); b:SetPoint("RIGHT", arrow, "RIGHT", -pos, 0) end
  end
end

local function buildOverlay()
  if callout then return end
  glows = {}
  callout = CreateFrame("Frame", "CraftRankTour", UIParent)
  callout:SetSize(WIDTH, 160)
  callout:SetFrameStrata("DIALOG")
  callout:SetFrameLevel(20)
  callout:SetClampedToScreen(true)
  callout:EnableMouse(true) -- clicks on the callout do not fall through to what is behind it
  callout:Hide()
  local bg = callout:CreateTexture(nil, "BACKGROUND")
  bg:SetAllPoints()
  bg:SetColorTexture(0.04, 0.04, 0.06, 0.96)
  addRing(callout, "BORDER", 0, 2, GOLD[1], GOLD[2], GOLD[3], 1)

  callout.title = callout:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
  callout.title:SetPoint("TOPLEFT", 14, -12)
  callout.title:SetJustifyH("LEFT")
  callout.counter = callout:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  callout.counter:SetPoint("TOPRIGHT", -14, -15)
  callout.counter:SetTextColor(0.7, 0.7, 0.7)
  callout.body = callout:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  callout.body:SetPoint("TOPLEFT", 14, -38)
  callout.body:SetWidth(WIDTH - 28)
  callout.body:SetJustifyH("LEFT")
  callout.body:SetJustifyV("TOP")

  local function button(text, w, point, x, tip)
    local b = CreateFrame("Button", nil, callout, "UIPanelButtonTemplate")
    b:SetSize(w, 22)
    b:SetPoint(point, x, 12)
    b:SetText(text)
    ns.OnHover(b, function(tt)
      local lines = type(tip) == "function" and tip() or tip
      for i, l in ipairs(lines) do tt:AddLine(l, i == 1 and 1 or 0.8, i == 1 and 1 or 0.8, i == 1 and 1 or 0.8, true) end
    end, "ANCHOR_TOP")
    return b
  end
  callout.skip = button("Skip tour", 84, "BOTTOMLEFT", 14, { "Skip tour", "Ends the tour. Replay it any time with the ? button or /crank tour." })
  callout.back = button("Back", 64, "BOTTOMRIGHT", -94, { "Back", "The previous step." })
  callout.next = button("Next", 76, "BOTTOMRIGHT", -14, function()
    if index >= #list then return { "Done", "Ends the tour. Replay it any time with the ? button or /crank tour." } end
    return { "Next", "The next step." }
  end)
  ns.OnClick(callout.skip, function() T.Stop() end)
  ns.OnClick(callout.back, function() T.Go(index - 1, -1) end)
  ns.OnClick(callout.next, function()
    if index >= #list then T.Stop() else T.Go(index + 1, 1) end
  end)
  -- Fallback without the game menu handler: Escape hides the callout, which is then on UISpecialFrames.
  ns.OnScript(callout, "OnHide", function() if T.active and not escRegistered then T.Stop() end end)

  arrow = CreateFrame("Frame", "CraftRankTourArrow", UIParent)
  arrow:SetFrameStrata("DIALOG")
  arrow:SetFrameLevel(6)
  arrow:EnableMouse(false)
  bars = {}
  for i = 1, 6 do
    local t = arrow:CreateTexture(nil, "OVERLAY")
    t:SetColorTexture(GOLD[1], GOLD[2], GOLD[3], 1)
    bars[i] = t
  end
  arrow:Hide()
end

-- Targets ---------------------------------------------------------------------------------------------------------

local function win() return ns.UI and ns.UI.Frame and ns.UI.Frame() end
local function region(key) return ns.UI and ns.UI.Region and ns.UI.Region(key) end

local function pricesTarget()
  if not (ns.AH and ns.AH.IsOpen and ns.AH.IsOpen() and ns.AHTab and ns.AHTab.Tab) then return nil end
  local tab = ns.AHTab.Tab()
  if tab and tab:IsVisible() then return { tab } end
end

local function pricesText()
  local lines = {}
  if pricesTarget() then
    lines[1] = "Prices and Listed counts come from a scan. It starts by itself when the auction house opens. Click this CraftRank tab to switch that off or to press Scan auction house."
  else
    lines[1] = "Prices and Listed counts come from a scan. Open the auction house and it starts by itself (the CraftRank tab there has the switch and a Scan auction house button)."
  end
  local src = ns.Prices and ns.Prices.SourceName and ns.Prices.SourceName()
  lines[2] = src and "Auctioneer and Auctionator prices work too."
    or "Auctioneer and Auctionator prices work too, if you have one of them."
  local state = src and ("|cff40ff40Right now: prices from " .. src .. ".|r")
    or "|cffffd100Right now: no prices yet.|r"
  return lines[1] .. " " .. lines[2] .. "\n\n" .. state
end

-- Before any price source exists the list is held back (UI.lua craftsHeld): the area holds the next steps, not rows.
local function craftsText()
  if ns.UI.CraftsHeld() then
    return "Once there are prices, each row here is a craft: Cost is the materials, Sells for the AH price, Profit what is left. Until then this area lists the next steps: scan the auction house (or use a price addon) and open your profession windows once."
  end
  return "Each row is a craft: Cost is the materials, Sells for the AH price, Profit what is left. Click a header to sort. Left-click a row for its shopping list, right-click for more."
end

local function filtersText()
  local text = "Include unlearned also ranks recipes you could still learn. Pick a profession in the dropdown, tick Only profitable, or type in the search box."
  if ns.db and ns.db.settings and not ns.db.settings.includeUnlearned then
    text = text .. "\n\n|cffffd100Include unlearned is off right now.|r"
  end
  return text
end

-- The Listed column header first (the arrow and callout go under it) and the Min listed box.
local function minListedTargets()
  local r, h = region("minListed"), ns.UI.Header("listed")
  local out = {}
  if h then out[#out + 1] = h end
  if r then out[#out + 1] = r end
  if #out > 0 then return out end
end

local function tabTargets()
  local out = {}
  for i = 2, 4 do
    local t = ns.UI.Tab(i)
    if t then out[#out + 1] = t end
  end
  if #out > 0 then return out end
end

local function settingsText()
  local text = "Filters and options live in Settings: Only profitable, Include unlearned (also ranks recipes you could still learn), Unlearned: all professions (off: only yours), Use sub-crafts, Mats in bags, vendor flip limits and the Leveling options."
  if ns.db and ns.db.settings and not ns.db.settings.includeUnlearned then
    text = text .. "\n\n|cffffd100Include unlearned is off right now.|r"
  end
  return text
end

local function finalTargets()
  local out = {}
  local w = win()
  if w and w.tourBtn then out[1] = w.tourBtn end
  local mm = _G.CraftRankMinimapButton
  if mm and out[1] and mm:IsVisible() then out[#out + 1] = mm end
  if #out > 0 then return out end
end

-- Steps. targets() returns a list of frames (the first one gets the arrow) or nil; `side` is where the callout sits
-- (below, above, left, right of the first target); `avail` is checked once when the tour starts, `skip` drops a step
-- whose target is missing when it is reached (without it the step is shown as text at the window); `prep` runs first.
local STEPS = {
  { id = "welcome", title = "Welcome to CraftRank",
    text = "CraftRank ranks the crafts you can make by profit, using auction house prices. This short tour shows where everything is." },
  { id = "prices", title = "Prices", text = pricesText, targets = pricesTarget, side = "right" },
  { id = "crafts", title = "The crafts list", text = craftsText,
    targets = function() local r = region("list"); return r and { r } end, side = "below" },
  { id = "listed", title = "Listed and Min listed", text = ns.MIN_LISTED_HELP,
    targets = minListedTargets, side = "below" },
  { id = "shopping", title = "Shopping list",
    text = "What to buy, where, what it costs and what you make. Search next jumps to the next item at the auction house, Pin route marks the vendors on your map.",
    avail = function() return ns.UI.HasCraftRows() end, skip = true,
    prep = function()
      local was = CraftRankShopFrame and CraftRankShopFrame:IsShown()
      if ns.UI.OpenFirstShoppingList() and not was then T.openedList = true end
    end,
    targets = function() local p = _G.CraftRankShopFrame; if p and p:IsShown() then return { p } end end, side = "below" },
  { id = "tabs", title = "More tabs",
    text = "Vendor flips: items a vendor sells for less than they fetch at the auction house.\nLeveling: a plan to raise a profession (right-click a step for other recipes).\nCooldowns: Transmutes, Mooncloth and the Salt Shaker per day.",
    targets = tabTargets, skip = true, side = "below" },
  { id = "settings", title = "Settings", text = settingsText,
    targets = function() local w = win(); return w and w.settingsBtn and { w.settingsBtn } end, skip = true, side = "above" },
  { id = "end", title = "That is it",
    text = "The minimap button opens this window and /crank help lists every command. Replay this tour any time with the ? button.",
    targets = finalTargets, side = "below" },
}
T.STEPS = STEPS

-- Showing a step ------------------------------------------------------------------------------------------------------

local function call(fn, ...)
  local ok, a, b = pcall(fn, ...)
  if ok then return a, b end
  if ns.ReportError then ns.ReportError("tour", a) end
end

local function usable(f)
  return f and f.IsVisible and f:IsVisible()
end

local function place(step, targets)
  callout:ClearAllPoints()
  arrow:ClearAllPoints()
  if not targets then
    arrow:Hide()
    local w = win()
    callout:SetPoint("CENTER", w or UIParent, "CENTER", 0, 30)
    return
  end
  local t, side = targets[1], step.side or "below"
  if side == "above" then
    layoutArrow("down")
    arrow:SetPoint("BOTTOM", t, "TOP", 0, 8)
    callout:SetPoint("BOTTOM", arrow, "TOP", 0, 0)
  elseif side == "right" then
    layoutArrow("left")
    arrow:SetPoint("LEFT", t, "RIGHT", 8, 0)
    callout:SetPoint("LEFT", arrow, "RIGHT", 0, 0)
  elseif side == "left" then
    layoutArrow("right")
    arrow:SetPoint("RIGHT", t, "LEFT", -8, 0)
    callout:SetPoint("RIGHT", arrow, "LEFT", 0, 0)
  else
    layoutArrow("up")
    arrow:SetPoint("TOP", t, "BOTTOM", 0, -8)
    callout:SetPoint("TOP", arrow, "BOTTOM", 0, 0)
  end
  arrow:Show()
end

local function show(step, targets)
  for _, g in ipairs(glows) do g:Hide() end
  if targets then
    for i, t in ipairs(targets) do
      local g = glows[i]
      if not g then g = makeGlow(i); glows[i] = g end
      g:ClearAllPoints()
      g:SetPoint("TOPLEFT", t, "TOPLEFT", -2, 2)
      g:SetPoint("BOTTOMRIGHT", t, "BOTTOMRIGHT", 2, -2)
      g:Show()
    end
  end
  place(step, targets)
  local text = type(step.text) == "function" and call(step.text) or step.text or ""
  callout.title:SetText(step.title)
  callout.counter:SetText(("Step %d of %d"):format(index, #list))
  callout.body:SetText(text)
  local h = callout.body:GetStringHeight()
  if type(h) ~= "number" or h <= 0 then
    local plain = text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")
    local lines = 0
    for para in (plain .. "\n"):gmatch("(.-)\n") do lines = lines + math.max(1, math.ceil(#para / 44)) end
    h = lines * 14
  end
  callout:SetHeight(math.ceil(h) + 38 + 52)
  callout.back:SetShown(index > 1)
  callout.next:SetText(index >= #list and "Done" or "Next")
end

-- Goes to step `i`. `dir` is the way the player was going: a step that has nothing to point at and is flagged `skip`
-- is dropped from the list and the next one in that direction is used.
function T.Go(i, dir)
  if not T.active then return end
  dir = dir or 1
  while true do
    local step = list[i]
    if not step then
      if dir > 0 then T.Stop() else T.Go(1, 1) end
      return
    end
    if step.id ~= "shopping" and T.openedList then -- the panel the tour opened is closed again once we move on
      T.openedList = false
      ns.HideShoppingList()
    end
    if step.prep then call(step.prep) end
    local targets = step.targets and call(step.targets) or nil
    if targets then
      local ok = {}
      for _, t in ipairs(targets) do if usable(t) then ok[#ok + 1] = t end end
      targets = #ok > 0 and ok or nil
    end
    if step.targets and not targets and step.skip then
      table.remove(list, i)
      if dir < 0 then i = i - 1 end
    else
      index = i
      show(step, targets)
      return
    end
  end
end

-- Start, stop ---------------------------------------------------------------------------------------------------------

-- Starts (or restarts) the tour at step 1. Opens the window and the Crafts tab first.
function T.Start()
  if not ns.db then return end
  if ns.EnsureUI then ns.EnsureUI() end
  local w = win()
  if not w then return end
  buildOverlay()
  registerEscape()
  T.active = true -- before the window opens: its OnShow must not start the tour a second time
  T.openedList = false
  if not w:IsShown() then w:Show() end
  w:Raise() -- above another window that opened a moment ago (they are all HIGH, the callout is DIALOG)
  ns.UI.ShowCrafts()
  list = {}
  for _, s in ipairs(STEPS) do
    if not s.avail or call(s.avail) then list[#list + 1] = s end
  end
  callout:Show()
  ns.SyncEscape()
  T.Go(1, 1)
end

-- Ends the tour. `reason` "closed" = the window was closed: it is offered again. Anything else (Done, Skip tour,
-- Escape, a call) counts as seen.
function T.Stop(reason)
  if not T.active then return end
  T.active = false
  if ns.db and reason ~= "closed" then ns.db.tourDone = true end
  if glows then for _, g in ipairs(glows) do g:Hide() end end
  if arrow then arrow:Hide() end
  if callout then callout:Hide() end
  if T.openedList then
    T.openedList = false
    ns.HideShoppingList()
  end
  ns.SyncEscape()
end

-- The first time the window opens for a user who has not seen the tour: start it a moment later (a window closed
-- before the end gets it again, up to MAX_AUTO times).
function T.MaybeStart()
  if T.active or not ns.db or ns.db.tourDone or (ns.db.tourStarts or 0) >= MAX_AUTO then return end
  ns.After(0.4, function()
    if T.active or not ns.db or ns.db.tourDone or (ns.db.tourStarts or 0) >= MAX_AUTO then return end
    local w = win()
    if w and w:IsShown() then
      ns.db.tourStarts = (ns.db.tourStarts or 0) + 1
      T.Start()
    end
  end, "tour start")
end

function T.Index() return index, #list end
function T.Callout() return callout end
function T.Glows() return glows end
