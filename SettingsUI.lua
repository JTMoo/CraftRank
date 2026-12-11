local _, ns = ...

-- The settings panel (0.24.0): the filters and options that were checkboxes on the main window, in one panel attached
-- to its right side (like the shopping list; opening one closes the other). The window's pages keep what is used every
-- time (search, profession, Min listed, the Leveling target). Every control here writes the same setting as before, so
-- slash commands, the options page (Options.lua) and this panel stay in step through ns.SettingsChanged and
-- ns.RefreshSettings. Built the first time it opens.

local panel
local checks, boxes = {}, {}
local WIDTH, ROW_H = 290, 24

local function countParse(text)
  local n = tonumber(text)
  if n and n >= 0 then return math.min(math.floor(n), 999999) end
end
local function asText(v) return tostring(v or 0) end

-- Leveling budget: "auto" (0) or money like 5g.
local function budgetParse(text)
  text = (text or ""):lower():gsub("%s+", "")
  if text == "" or text == "auto" or text == "0" then return 0 end
  return ns.ParseMoney(text)
end
local function budgetText(v)
  local b = tonumber(v) or 0
  return b > 0 and ns.MoneyInput(b) or "auto"
end

-- Sections in the order shown. check: { key, label, tip, level = true when a Leveling setting }; box: { key, label, tip, ... }.
local SECTIONS = {
  { title = "Crafts and vendor flips", items = {
    { check = "onlyProfitable", label = "Only profitable",
      tip = "Hide everything that does not earn anything." },
    { check = "hideRare", label = function(s) return ("Hide rarely seen (under %d)"):format(s.minSeen or 5) end,
      tip = "Hide items the price source saw only a few times: their price may be a fluke. Click the hidden count in the status line to show them for now." },
  } },
  { title = "Crafts", items = {
    { check = "useSubCrafts", label = "Use sub-crafts",
      tip = "Count a material you can craft yourself at its crafting cost when that is cheaper than buying it." },
    { check = "includeUnlearned", label = "Include unlearned",
      tip = "Also rank recipes you could still learn in your professions (the recipe price is shown, not subtracted). Unlearned: all professions adds the other professions." },
    { check = "unlearnedAll", label = "Unlearned: all professions",
      tip = "Off (the default for new installs): the unlearned recipes of the professions your characters have. On: also those of every other profession, to see what would be worth learning. Needs Include unlearned." },
    { check = "useAlts", label = "Use alts' recipes",
      tip = "Include the recipes of your other characters on this realm." },
    { check = "matsInBags", label = "Mats in bags",
      tip = "Only crafts you can make right now from your bags and bank." },
  } },
  { title = "Vendor flips", items = {
    { check = "flipContinent", label = "My continent only",
      tip = "Hide flips whose vendors are on another continent." },
    { box = "flipMinProfit", label = "Min profit", width = 76, letters = 14, parse = function(t) return ns.ParseMoney(t) end, format = function(v) return ns.MoneyInput(v) end,
      tip = "Hide flips that earn less than this per item. Type money like 1g 50s, 30c or 2g; a plain number counts as silver (50 = 50 silver). 0 turns it off." },
    { box = "flipMinListed", label = "Min listed", width = 52, numeric = true, letters = 6, parse = countParse, format = asText,
      tip = "Hide flips with fewer than this many listed on the AH (latest market scan). 0 turns it off. Items without listing data stay." },
  } },
  { title = "Leveling", items = {
    { check = "levelLearnedOnly", label = "Learned recipes only", level = true,
      tip = "Off: recipes you could still learn are in the table and the plan, with their price. On: only what the character knows." },
    { check = "levelCheapest", label = "Cheapest gold-wise", level = true,
      tip = "Off: the route spends the least on materials; the table lists the fewest crafts per skill point first. On: counts what the crafts sell for too (net gold per skill point), even from a craft that rarely raises the skill." },
    { box = "levelBudget", label = "Budget per craft", width = 70, letters = 14, parse = budgetParse, format = budgetText, level = true,
      tip = "The most the materials of one craft may cost, like 5g or 50s. Dearer crafts rank last. auto: over 4x the cheapest craft per skill point, and over 1g. Press Enter to apply." },
  } },
}

local function tooltip(widget, title, text)
  ns.OnHover(widget, function(tt)
    tt:AddLine(title, 1, 1, 1)
    tt:AddLine(text, 0.8, 0.8, 0.8, true)
  end, "ANCHOR_LEFT")
end

local function build()
  local parent = ns.UI.Frame()
  local height = 48
  for _, sec in ipairs(SECTIONS) do height = height + 22 + #sec.items * ROW_H + 6 end
  height = height + 34
  panel = CreateFrame("Frame", "CraftRankSettingsFrame", parent, "BasicFrameTemplateWithInset")
  panel:SetSize(WIDTH, height)
  panel:SetPoint("TOPLEFT", parent, "TOPRIGHT", 2, 0)
  panel:SetFrameStrata("HIGH")
  panel:EnableMouse(true)
  -- Escape closes this panel before the main window (ns.SyncEscape in UI.lua); it and the shopping list share the spot.
  ns.OnScript(panel, "OnShow", function()
    ns.HideShoppingList()
    ns.RefreshSettings()
    ns.SyncEscape()
  end)
  ns.OnScript(panel, "OnHide", function() ns.SyncEscape() end)

  local title = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  title:SetPoint("TOP", 0, -5)
  title:SetText("Settings")

  local y = -30
  for _, sec in ipairs(SECTIONS) do
    local head = panel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    head:SetPoint("TOPLEFT", 16, y)
    head:SetText(sec.title)
    y = y - 22
    for _, it in ipairs(sec.items) do
      if it.check then
        local cb = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
        cb:SetSize(24, 24)
        cb:SetPoint("TOPLEFT", 14, y)
        local fs = cb:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        fs:SetPoint("LEFT", cb, "RIGHT", 2, 0)
        fs:SetText(type(it.label) == "function" and it.label(ns.db.settings) or it.label)
        cb.label, cb.key, cb.item = fs, it.check, it
        ns.OnClick(cb, function(self)
          ns.db.settings[it.check] = self:GetChecked() and true or false
          if it.level and ns.LevelResetScroll then ns.LevelResetScroll() end
          ns.SettingsChanged()
          return self:GetChecked() and "select" or "off"
        end)
        tooltip(cb, type(it.label) == "function" and "Hide rarely seen" or it.label, it.tip)
        checks[it.check] = cb
      else
        local fs = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        fs:SetPoint("TOPLEFT", 20, y - 5)
        fs:SetText(it.label)
        local box = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
        box:SetSize(it.width, 20)
        box:SetPoint("LEFT", fs, "RIGHT", 10, 0)
        box:SetAutoFocus(false)
        if it.numeric then box:SetNumeric(true) end
        box:SetMaxLetters(it.letters)
        local function commit(self)
          local st = ns.db.settings
          local v = it.parse(self:GetText())
          if v ~= nil and v ~= st[it.box] then
            st[it.box] = v
            if it.level and ns.LevelPathChanged then ns.LevelPathChanged() end
            ns.SettingsChanged()
          end
          self:SetText(it.format(st[it.box])) -- invalid input goes back to the saved value
          self:ClearFocus()
        end
        ns.OnScript(box, "OnEnterPressed", commit)
        ns.OnScript(box, "OnEditFocusLost", commit)
        ns.OnScript(box, "OnEscapePressed", function(self) self:SetText(it.format(ns.db.settings[it.box])); self:ClearFocus() end)
        tooltip(box, it.label, it.tip)
        box.key, box.item = it.box, it
        boxes[it.box] = box
      end
      y = y - ROW_H
    end
    y = y - 6
  end

  -- The game's own options page has the rest (minimap button, chat notes, price source, thresholds).
  local more = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
  more:SetSize(WIDTH - 32, 22)
  more:SetPoint("BOTTOM", 0, 12)
  more:SetText("More options")
  ns.OnClick(more, function() if ns.OpenOptions then ns.OpenOptions() end end)
  ns.OnHover(more, function(tt)
    tt:AddLine("More options", 1, 1, 1)
    tt:AddLine("Opens CraftRank's page in the game's options: minimap button, chat notes, tooltip lines, price source, auto-scan, the rarely seen and sub-craft limits. /crank options does the same.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_LEFT")
  panel.more = more
  panel.checks, panel.boxes = checks, boxes
  ns.RefreshSettings()
end

-- Brings every control in line with the saved settings (a box being typed in is left alone).
function ns.RefreshSettings()
  if not panel then return end
  local s = ns.db.settings
  for key, cb in pairs(checks) do
    cb:SetChecked(s[key] and true or false)
    if type(cb.item.label) == "function" then cb.label:SetText(cb.item.label(s)) end
  end
  for key, box in pairs(boxes) do
    if not box:HasFocus() then box:SetText(box.item.format(s[key])) end
  end
end

function ns.HideSettings()
  if panel then panel:Hide() end
end

function ns.ShowSettings()
  local f = ns.EnsureUI()
  if not f:IsShown() then ns.ToggleUI() end
  if not panel then build() end
  panel:Show()
end

function ns.ToggleSettings()
  if panel and panel:IsShown() then panel:Hide() else ns.ShowSettings() end
end

function ns.SettingsPanel() return panel end
