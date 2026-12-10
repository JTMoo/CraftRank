local _, ns = ...

-- Options page in the game's settings (Esc > Options > AddOns), registered as a canvas category
-- with Settings.RegisterCanvasLayoutCategory. /crank options opens it. Where the Settings API is
-- missing nothing is registered and the slash commands still work.

local panel
local widgets = {} -- { check = button, key = ..., invert = bool } or { box = editbox, key = ..., min, max }

local OPTIONS = {
  { type = "check", key = "minimap", sub = "hide", invert = true, label = "Show the minimap button",
    apply = function() if ns.UpdateMinimapButton then ns.UpdateMinimapButton() end end },
  { type = "check", key = "announceFlips", label = "Chat note when a vendor sells flips" },
  { type = "check", key = "cooldownNote", label = "Login note when a profitable cooldown craft is ready" },
  { type = "check", key = "tooltipLines", label = "CraftRank lines on item tooltips" },
  { type = "check", key = "useAlts", label = "Use alts' recipes (same realm)" },
  { type = "check", key = "onlyProfitable", label = "Only profitable" },
  { type = "check", key = "useSubCrafts", label = "Use sub-crafts (a material you can craft counts at its crafting cost)" },
  { type = "check", key = "includeUnlearned", label = "Include recipes you have not learned" },
  { type = "check", key = "unlearnedAll", label = "Unlearned: all professions (off: only your characters' professions)" },
  { type = "check", key = "preferScan", label = "Prices: CraftRank's own scan first (off: Auctioneer or Auctionator first)",
    apply = function() if ns.Prices then ns.Prices.ClearCache() end end },
  { type = "check", key = "autoScan", label = "Auto-scan when the AH opens" },
  { type = "check", key = "hideRare", label = "Hide rarely seen items" },
  { type = "check", key = "flipContinent", label = "Vendor flips: only vendors on my continent" },
  { type = "check", key = "matsInBags", label = "Only crafts I can make from my bags and bank" },
  { type = "check", key = "levelLearnedOnly", label = "Leveling: learned recipes only" },
  { type = "check", key = "levelCheapest", label = "Leveling: cheapest gold-wise (off: fewest crafts per skill point)",
    apply = function() if ns.LevelResetScroll then ns.LevelResetScroll() end end },
  { type = "number", key = "minSeen", label = "Rarely seen means fewer sightings than", min = 1, max = 999 },
  { type = "number", key = "minListed", label = "Min listed: hide crafts with fewer listed on the AH (0 = off)", min = 0, max = 999999, letters = 6 },
  { type = "number", key = "flipMinListed", label = "Vendor flips: hide flips with fewer listed on the AH (0 = off)", min = 0, max = 999999, letters = 6 },
  { type = "number", key = "maxDepth", label = "Sub-craft depth (how many crafts deep)", min = 1, max = 6 },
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
      fs:SetText(o.label)
      cb.label, cb.key = fs, o.key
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
      fs:SetText(o.label)
      local box = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
      box:SetSize(40, 20)
      box:SetPoint("LEFT", fs, "RIGHT", 12, 0)
      box:SetAutoFocus(false)
      box:SetNumeric(true)
      box:SetMaxLetters(o.letters or 3)
      box.key = o.key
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
