local _, ns = ...

-- Shared interaction helpers: every window uses these so a click always registers, gives feedback and (where
-- it makes sense) a sound. Rules the tests check (tools/audit_ui.py, tests/test_mock.py):
--   * every OnClick goes through ns.OnClick: a handler for the right button is passed as the third argument,
--     which registers "RightButtonUp" (Buttons only react to the left button by default);
--   * everything that reacts to a click also reacts to the mouse (highlight or a template's own hover look);
--   * a highlight without a click action does not exist.

-- ---- Sounds. Blizzard plays these for the same things (checked in the Forever UI source):
--   IG_MAINMENU_OPTION_CHECKBOX_ON/OFF: checkboxes, MenuUtil.CreateContextMenu; IG_CHARACTER_INFO_TAB: tabs.
local SOUND_NAMES = { select = "IG_MAINMENU_OPTION_CHECKBOX_ON", off = "IG_MAINMENU_OPTION_CHECKBOX_OFF", tab = "IG_CHARACTER_INFO_TAB" }
local lastSound = -1
local lastKind

-- Plays a UI click. kind: "select" (default), "off" (something was closed or switched off), "tab" (tabs, sorting).
-- Two sounds in the same instant play once.
function ns.PlayClick(kind)
  kind = kind or "select"
  if not (PlaySound and SOUNDKIT) then return end
  local id = SOUNDKIT[SOUND_NAMES[kind] or SOUND_NAMES.select]
  if not id then return end
  local now = ns.Clock()
  if now == lastSound and kind == lastKind then return end
  lastSound, lastKind = now, kind
  pcall(PlaySound, id)
end

-- ---- Clicks

-- Sets the OnClick of a button. `left` runs for the left button, `right` (optional) for the right one, which also
-- registers the right button for clicks. The handler returns nothing (the click gets its sound), false (nothing
-- happened: silent) or a sound kind. Handlers never look at the button themselves.
function ns.OnClick(frame, left, right, label)
  if right and frame.RegisterForClicks then frame:RegisterForClicks("LeftButtonUp", "RightButtonUp") end
  frame.craftRankClicks = { left = left ~= nil, right = right ~= nil }
  ns.OnScript(frame, "OnClick", function(self, button, ...)
    local fn
    if button == "RightButton" then fn = right else fn = left end
    if not fn then return end
    local sound = fn(self, ...)
    if sound ~= false then ns.PlayClick(type(sound) == "string" and sound or "select") end
  end, label or "OnClick")
end

-- ---- Hover

local HOVER = { 1, 1, 1, 0.12 }

-- A highlight texture on the HIGHLIGHT layer: shown by the client while the mouse is over the button.
function ns.AddHighlight(frame, color)
  local c = color or HOVER
  local hl = frame:CreateTexture(nil, "HIGHLIGHT")
  hl:SetAllPoints()
  hl:SetColorTexture(c[1], c[2], c[3], c[4])
  frame.craftRankHL = hl
  return hl
end
ns.HOVER_STATUS = { 1, 0.82, 0, 0.16 }

-- Tooltip on hover: fill(tooltip, frame) adds the lines (it returns false when there is nothing to show). The tooltip is hidden when the mouse leaves.
-- `proxy` is a frame that keeps its highlight while the mouse is over this one (a hover zone on a row).
function ns.OnHover(frame, fill, anchor, proxy)
  frame.craftRankTip = true
  frame.craftRankProxy = proxy
  ns.OnScript(frame, "OnEnter", function(self)
    if proxy then proxy:LockHighlight() end
    GameTooltip:SetOwner(self, anchor or "ANCHOR_RIGHT")
    if fill(GameTooltip, self) == false then -- nothing to say
      GameTooltip:Hide()
      return
    end
    GameTooltip:Show()
  end, "OnEnter")
  ns.OnScript(frame, "OnLeave", function()
    if proxy then proxy:UnlockHighlight() end
    GameTooltip:Hide()
  end, "OnLeave")
end

-- The dressing room (Ctrl-click). DressUpItemLink is what Blizzard's item buttons call for IsModifiedClick("DRESSUP").
function ns.DressUp(itemID)
  if not DressUpItemLink then
    ns.Print("The dressing room is not available here.")
    return false
  end
  local link = select(2, C_Item.GetItemInfo(itemID)) or ("item:" .. tostring(itemID))
  local ok, res = pcall(DressUpItemLink, link)
  if ok and res then return true end
  ns.Print(("%s cannot be tried on."):format(ns.ChatItem and ns.ChatItem(itemID) or ns.ItemName(itemID)))
  return false
end

-- ---- Ignore list ("Hide this item" in the row menu): item IDs, saved, never ranked or listed again until unhidden.

function ns.Ignored(itemID)
  local t = ns.db and ns.db.ignored
  return type(t) == "table" and t[itemID] == true
end

function ns.IgnoredCount()
  local n = 0
  for _, v in pairs(type(ns.db and ns.db.ignored) == "table" and ns.db.ignored or {}) do if v then n = n + 1 end end
  return n
end

function ns.Ignore(itemID, on)
  if type(ns.db.ignored) ~= "table" then ns.db.ignored = {} end
  ns.db.ignored[itemID] = on and true or nil
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if ns.RefreshOptions then ns.RefreshOptions() end
end

-- The rows without the hidden items (the same list when nothing is hidden). Returns the list and how many were left out.
function ns.WithoutIgnored(rows)
  if ns.IgnoredCount() == 0 then return rows, 0 end
  local out = {}
  for _, r in ipairs(rows) do
    if not ns.Ignored(r.itemID) then out[#out + 1] = r end
  end
  return out, #rows - #out
end

-- Forgets every hidden item. Returns how many there were.
function ns.UnhideAll()
  local n = ns.IgnoredCount()
  ns.db.ignored = {}
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if ns.RefreshOptions then ns.RefreshOptions() end
  return n
end

-- ---- "Show what the filters hid, for now": set by the status line parts, never saved. Rank and RankFlips let the
-- rows through (and still count them) while a flag is on. Reset when the tab changes or the window closes.
ns.tempShow = {}

function ns.ResetTempShow()
  local had = next(ns.tempShow) ~= nil
  wipe(ns.tempShow)
  return had
end

-- ---- A link to copy (the client cannot open a browser): a small window with the address selected, Ctrl+C copies it.
-- Reached from the Leveling row menu for a recipe the data has no source for, never shown on its own.

function ns.WowheadURL(itemID)
  return ("https://www.wowhead.com/classic/item=%d"):format(tonumber(itemID) or 0)
end

local urlFrame
function ns.ShowURL(title, url)
  if not urlFrame then
    local f = CreateFrame("Frame", "CraftRankURLFrame", UIParent, "BasicFrameTemplateWithInset")
    f:SetSize(380, 74)
    f:SetPoint("CENTER", 0, 120)
    f:SetFrameStrata("DIALOG")
    f:EnableMouse(true)
    f.title = f:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    f.title:SetPoint("TOP", 0, -5)
    local box = CreateFrame("EditBox", nil, f, "InputBoxTemplate")
    box:SetSize(340, 22)
    box:SetPoint("TOP", 0, -34)
    box:SetAutoFocus(false)
    box:SetMaxLetters(200)
    ns.OnScript(box, "OnEditFocusGained", function(self) self:HighlightText() end, "url focus")
    ns.OnScript(box, "OnTextChanged", function(self, user) -- the address is not editable: a typed change is put back
      if user and f.url and self:GetText() ~= f.url then self:SetText(f.url); self:HighlightText() end
    end, "url text")
    ns.OnScript(box, "OnEscapePressed", function() f:Hide() end, "url escape")
    ns.OnScript(box, "OnEnterPressed", function(self) self:HighlightText() end, "url enter")
    ns.OnHover(box, function(tt) tt:AddLine("Ctrl+C: copy. Esc: close.", 1, 1, 1) end, "ANCHOR_BOTTOM")
    f.box = box
    urlFrame = f
  end
  urlFrame.url = url
  urlFrame.title:SetText(title or "Link")
  urlFrame.box:SetText(url or "")
  urlFrame:Show()
  urlFrame.box:SetFocus()
  urlFrame.box:HighlightText()
end

-- The frame (tests).
function ns.URLFrame() return urlFrame end
