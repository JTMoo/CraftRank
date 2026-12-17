local _, ns = ...

-- Options page in the game's settings (Esc > Options > AddOns), registered as a canvas category
-- with Settings.RegisterCanvasLayoutCategory. /crank options opens it. Where the Settings API is
-- missing nothing is registered and the slash commands still work.

local panel
local widgets = {} -- { check = button, key = ..., invert = bool } or { box = editbox, key = ..., min, max }

-- One text per setting, read by this page and by the Settings panel (SettingsUI.lua), so both say the same: `label` (a
-- string or a function of the settings) and `tip`. `area` prefixes the label on this page, where the sections are not drawn.
ns.SETTING_TEXT = {
  minimap = { label = "Show the minimap button", tip = "/crank minimap does the same." },
  announceFlips = { label = "Chat note when a vendor sells flips", tip = "When you open a vendor that sells something the AH pays more for, one chat line says so." },
  cooldownNote = { label = "Login note when a profitable cooldown craft is ready", tip = "One chat line at login naming the best cooldown craft that is ready." },
  tooltipLines = { label = "CraftRank lines on item tooltips", tip = "Craft profit, vendor flip, best use and market lines on item tooltips. Hold Shift for all of them." },
  onlyProfitable = { label = "Only profitable", tip = "Hide everything that does not earn anything." },
  hideRare = { label = function(s) return ("Hide rarely seen (under %d)"):format(s.minSeen or 5) end,
    tip = "Hide items the price source saw only a few times: their price may be a fluke. Click the hidden count in the status line to show them for now." },
  useSubCrafts = { label = "Use sub-crafts", area = "Crafts",
    tip = "Count a material you can craft yourself at its crafting cost when that is cheaper than buying it." },
  includeUnlearned = { label = "Include unlearned", area = "Crafts",
    tip = "Also rank recipes you could still learn in your professions (the recipe price is shown, not subtracted). Unlearned: all professions adds the other professions." },
  unlearnedAll = { label = "Unlearned: all professions",
    tip = "Off (the default for new installs): the unlearned recipes of the professions your characters have. On: also those of every other profession, to see what would be worth learning. Needs Include unlearned." },
  useAlts = { label = "Use alts' recipes", area = "Crafts", tip = "Include the recipes of your other characters on this realm." },
  matsInBags = { label = "Mats in bags", area = "Crafts", tip = "Only crafts you can make right now from your bags and bank." },
  preferScan = { label = "Prices: CraftRank's own scan first",
    tip = "On: CraftRank's own AH scan is the first price source. Off: Auctioneer or Auctionator first, the scan after them." },
  autoScan = { label = "Auto-scan when the AH opens", tip = "Scan the auction house by itself about a second after it opens, at most every 15 minutes (/crank autoscan <minutes>)." },
  flipContinent = { label = "My continent only", area = "Vendor flips", tip = "Hide flips whose vendors are on another continent." },
  flipMinProfit = { label = "Min profit", area = "Vendor flips",
    tip = "Hide flips that earn less than this per item. Type money like 1g 50s, 30c or 2g; a plain number counts as silver (50 = 50 silver). 0 turns it off." },
  levelLearnedOnly = { label = "Learned recipes only", area = "Leveling",
    tip = "Off: recipes you could still learn are in the table and the plan, with their price. On: only what the character knows." },
  levelCheapest = { label = "Cheapest gold-wise", area = "Leveling",
    tip = "Off: the route spends the least on materials; the table lists the fewest crafts per skill point first. On: counts what the crafts sell for too (net gold per skill point), even from a craft that rarely raises the skill." },
  levelBudget = { label = "Budget per craft", area = "Leveling",
    tip = "The most the materials of one craft may cost, like 5g or 50s. Dearer crafts rank last. auto: over 4x the cheapest craft per skill point, and over 1g. Press Enter to apply." },
  minSeen = { label = "Rarely seen means fewer sightings than", tip = "Used by Hide rarely seen and the orange Seen numbers." },
  minListed = { label = "Min listed", area = "Crafts", tip = "Hide crafts with fewer than this many listed on the AH (0 = off). The same box is on the Crafts tab." },
  flipMinListed = { label = "Min listed", area = "Vendor flips", tip = "Hide flips with fewer than this many listed on the AH (0 = off). The same box is on the Vendor flips tab." },
  maxDepth = { label = "Sub-craft depth", area = "Crafts", tip = "How many crafts deep a material may be crafted instead of bought." },
}

-- The label of a setting: `short` without the area (the Settings panel has section titles), else "Area: label".
function ns.SettingLabel(key, short)
  local t = ns.SETTING_TEXT[key]
  if not t then return key end
  local label = t.label
  if type(label) == "function" then label = label(ns.db and ns.db.settings or {}) end
  if short or not t.area then return label end
  return t.area .. ": " .. label
end
function ns.SettingTip(key) local t = ns.SETTING_TEXT[key]; return t and t.tip end

-- Grouped like the Settings panel: general, then Crafts, Vendor flips and Leveling.
local OPTIONS = {
  { type = "check", key = "minimap", sub = "hide", invert = true,
    apply = function() if ns.UpdateMinimapButton then ns.UpdateMinimapButton() end end },
  { type = "check", key = "announceFlips" },
  { type = "check", key = "cooldownNote" },
  { type = "check", key = "tooltipLines" },
  { type = "check", key = "preferScan", apply = function() if ns.Prices then ns.Prices.ClearCache() end end },
  { type = "check", key = "autoScan" },
  { type = "check", key = "onlyProfitable" },
  { type = "check", key = "hideRare" },
  { type = "number", key = "minSeen", min = 1, max = 999 },
  { type = "check", key = "useSubCrafts" },
  { type = "number", key = "maxDepth", min = 1, max = 6 },
  { type = "check", key = "includeUnlearned" },
  { type = "check", key = "unlearnedAll" },
  { type = "check", key = "useAlts" },
  { type = "check", key = "matsInBags" },
  { type = "number", key = "minListed", min = 0, max = 999999, letters = 6 },
  { type = "check", key = "flipContinent" },
  { type = "number", key = "flipMinListed", min = 0, max = 999999, letters = 6 },
  { type = "check", key = "levelLearnedOnly" },
  { type = "check", key = "levelCheapest", apply = function() if ns.LevelResetScroll then ns.LevelResetScroll() end end },
}

local function read(o)
  local s = ns.db.settings
  if o.sub then return s[o.key][o.sub] end
  return s[o.key]
end

local function write(o, value)
  local s = ns.db.settings
  if o.sub then s[o.key][o.sub] = value else s[o.key] = value end
  if o.apply then o.apply() end
end

-- Called after any setting changed (from here, the main window or a slash command):
-- keeps both windows in step and refreshes the ranking.
function ns.SettingsChanged()
  if ns.RefreshOptions then ns.RefreshOptions() end
  if ns.RefreshSettings then ns.RefreshSettings() end
  if ns.AHTabUpdate then ns.AHTabUpdate() end
  if ns.RefreshUI then ns.RefreshUI(true) end -- settings do not change prices
end

function ns.RefreshOptions()
  if not panel then return end
  if panel.unhide then
    local n = ns.IgnoredCount()
    panel.unhide:SetText(n > 0 and ("Unhide all (%d)"):format(n) or "Unhide all")
    panel.unhide:SetEnabled(n > 0)
  end
  for _, w in ipairs(widgets) do
    local v = read(w.o)
    if w.check then
      if w.o.invert then v = not v end
      w.check:SetChecked(v and true or false)
    else
      w.box:SetText(tostring(v or ""))
    end
  end
end

local function build()
  panel = CreateFrame("Frame", "CraftRankOptionsFrame", UIParent)
  panel:Hide()
  local title = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
  title:SetPoint("TOPLEFT", 16, -16)
  title:SetText("CraftRank " .. ns.version)
  local sub = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  sub:SetPoint("TOPLEFT", title, "BOTTOMLEFT", 0, -6)
  sub:SetText("Type /crank to open the window. Changes apply at once.")

  local y = -56
  for _, o in ipairs(OPTIONS) do
    if o.type == "check" then
      local cb = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
      cb:SetSize(24, 24)
      cb:SetPoint("TOPLEFT", 16, y)
      local fs = cb:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      fs:SetPoint("LEFT", cb, "RIGHT", 4, 0)
      fs:SetText(ns.SettingLabel(o.key))
      cb.label, cb.key = fs, o.key
      ns.OnHover(cb, function(tt)
        tt:AddLine(ns.SettingLabel(o.key), 1, 1, 1)
        tt:AddLine(ns.SettingTip(o.key) or "", 0.8, 0.8, 0.8, true)
      end, "ANCHOR_RIGHT")
      ns.OnClick(cb, function(self)
        local v = self:GetChecked() and true or false
        if o.invert then v = not v end
        write(o, v)
        ns.SettingsChanged()
        return self:GetChecked() and "select" or "off"
      end)
      widgets[#widgets + 1] = { o = o, check = cb }
    else
      local fs = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
      fs:SetPoint("TOPLEFT", 46, y - 5)
      fs:SetText(ns.SettingLabel(o.key))
      local box = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
      box:SetSize(40, 20)
      box:SetPoint("LEFT", fs, "RIGHT", 12, 0)
      box:SetAutoFocus(false)
      box:SetNumeric(true)
      box:SetMaxLetters(o.letters or 3)
      box.key = o.key
      ns.OnScript(box, "OnEnter", function(self)
        GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
        GameTooltip:AddLine(ns.SettingLabel(o.key), 1, 1, 1)
        GameTooltip:AddLine(ns.SettingTip(o.key) or "", 0.8, 0.8, 0.8, true)
        GameTooltip:Show()
      end)
      ns.OnScript(box, "OnLeave", function() GameTooltip:Hide() end)
      local function commit(self)
        local n = tonumber(self:GetText())
        if n then
          n = math.max(o.min, math.min(o.max, math.floor(n)))
          if n ~= read(o) then write(o, n); ns.SettingsChanged() end
        end
        self:SetText(tostring(read(o)))
        self:ClearFocus()
      end
      ns.OnScript(box, "OnEnterPressed", commit)
      ns.OnScript(box, "OnEditFocusLost", commit)
      ns.OnScript(box, "OnEscapePressed", function(self) self:SetText(tostring(read(o))); self:ClearFocus() end)
      widgets[#widgets + 1] = { o = o, box = box }
    end
    y = y - 24
  end

  -- Hidden items (Hide this item in the row menu) come back with one button
  local unhide = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  unhide:SetSize(130, 24)
  unhide:SetPoint("TOPRIGHT", -16, -14)
  ns.OnClick(unhide, function()
    local n = ns.UnhideAll()
    if n == 0 then return false end
    ns.Print(("%d hidden item%s shown again."):format(n, n == 1 and "" or "s"))
    ns.SettingsChanged()
  end)
  ns.OnHover(unhide, function(tt)
    if ns.IgnoredCount() == 0 then
      tt:AddLine("No items are hidden. Right-click a row and choose Hide this item to hide one.", 1, 0.5, 0.25, true)
    else
      tt:AddLine("Shows every item you hid with Hide this item again.", 1, 1, 1, true)
    end
  end, "ANCHOR_RIGHT")
  panel.unhide = unhide

  panel.OnRefresh = ns.RefreshOptions -- called by the settings panel when it shows the page
  ns.OnScript(panel, "OnShow", ns.RefreshOptions)
  ns.RefreshOptions()
end

function ns.InitOptions()
  if panel or not (Settings and Settings.RegisterCanvasLayoutCategory and Settings.RegisterAddOnCategory) then return end
  local ok, category = pcall(function()
    build()
    local cat = Settings.RegisterCanvasLayoutCategory(panel, "CraftRank")
    Settings.RegisterAddOnCategory(cat)
    return cat
  end)
  if ok then ns.optionsCategory = category else ns.optionsError = category end
end

function ns.OpenOptions()
  if InCombatLockdown() then
    ns.Print("The options page cannot be opened in combat. Try again after the fight.")
    return
  end
  local cat = ns.optionsCategory
  if cat and Settings and Settings.OpenToCategory then
    local ok = pcall(function() Settings.OpenToCategory(cat:GetID()) end)
    if ok then return end
  end
  ns.Print("The options page is not available here. /crank help lists the commands.")
end
