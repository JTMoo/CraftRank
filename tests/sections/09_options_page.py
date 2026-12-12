# ---- R2.5 options page
L.execute('''
print("=== round 2: options")
local s = NS.db.settings
ASSERT(REGISTERED and REGISTERED.name == "CraftRank" and REGISTERED.frame == CraftRankOptionsFrame, "options registered as a canvas category " .. tostring(NS.optionsError))
local panel = CraftRankOptionsFrame
local function check(text)
  for _, cb in ipairs(FindAll(function(f) return f._kind == "CheckButton" and f.label and f.label:GetText():find(text, 1, true) end, panel)) do return cb end
end
local function box(key)
  for _, b in ipairs(FindAll(function(f) return f._kind == "EditBox" and f.key == key end, panel)) do return b end
end
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
NS.ShowSettings() -- the checkboxes of the main window live in the settings panel now
local function mainCheck(key)
  for _, cb in ipairs(FindAll(function(f) return f._kind == "CheckButton" and f.key == key end, frame)) do return cb end
end
-- /crank options
SlashCmdList.CRAFTRANK("options")
ASSERT(OPENED == 42, "/crank options opens the page")
-- every option exists
for _, label in ipairs({ "minimap button", "vendor sells flips", "cooldown craft is ready", "item tooltips", "alts' recipes", "Hide rarely seen" }) do
  ASSERT(check(label) ~= nil, "option present: " .. label)
end
ASSERT(box("minSeen") and box("maxDepth"), "number options present")
-- checkbox writes the setting and keeps the main window in step
s.hideRare = false; NS.SettingsChanged()
local cb = check("Hide rarely seen")
ASSERT(cb:GetChecked() == false, "page shows the current value")
cb:SetChecked(true); cb:Click()
ASSERT(s.hideRare == true, "clicking writes the setting")
ASSERT(mainCheck("hideRare"):GetChecked() == true, "settings panel checkbox follows the options page")
local mc = mainCheck("hideRare")
mc:SetChecked(false); mc:Click()
ASSERT(s.hideRare == false and check("Hide rarely seen"):GetChecked() == false, "options page follows the settings panel checkbox")
-- inverted minimap option
s.minimap.hide = false; NS.SettingsChanged()
cb = check("minimap button")
ASSERT(cb:GetChecked() == true, "minimap option shows 'visible' when not hidden")
cb:SetChecked(false); cb:Click()
ASSERT(s.minimap.hide == true, "unticking hides the minimap button")
cb:SetChecked(true); cb:Click()
ASSERT(s.minimap.hide == false, "ticking shows it again")
-- other switches
for _, e in ipairs({ { "vendor sells flips", "announceFlips" }, { "cooldown craft is ready", "cooldownNote" }, { "item tooltips", "tooltipLines" }, { "alts' recipes", "useAlts" } }) do
  local c = check(e[1]); local was = s[e[2]]
  c:SetChecked(not was); c:Click()
  ASSERT(s[e[2]] == not was, "option toggles " .. e[2])
  c:SetChecked(was); c:Click()
end
-- slash commands keep the page in sync
SlashCmdList.CRAFTRANK("tooltip")
ASSERT(check("item tooltips"):GetChecked() == s.tooltipLines, "slash command updates the page")
SlashCmdList.CRAFTRANK("tooltip")
-- numeric options
local mb = box("minSeen")
mb:SetText("12"); mb._scripts.OnEnterPressed(mb)
ASSERT(s.minSeen == 12, "min seen count set from the page")
mb:SetText("0"); mb._scripts.OnEnterPressed(mb)
ASSERT(s.minSeen == 1 and mb:GetText() == "1", "min seen is clamped to 1")
SlashCmdList.CRAFTRANK("minseen 7")
ASSERT(box("minSeen"):GetText() == "7", "/crank minseen updates the page")
s.minSeen = 5; NS.RefreshOptions()
local db = box("maxDepth")
db:SetText("9"); db._scripts.OnEditFocusLost(db)
ASSERT(s.maxDepth == 6, "depth is clamped to 6")
db:SetText("2"); db._scripts.OnEnterPressed(db)
ASSERT(s.maxDepth == 2, "depth set from the page")
s.maxDepth = 4; NS.RefreshOptions()
-- no Settings API: nothing registered, command explains
local saved = Settings
Settings = nil
NS.optionsCategory = nil
local before = #PRINTS
SlashCmdList.CRAFTRANK("options")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("options page is not available", 1, true), "graceful message without the Settings API")
Settings = saved
NS.optionsCategory = REGISTERED
''')
