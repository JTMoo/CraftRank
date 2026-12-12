# ---- R14 declutter (0.24.0): settings panel, calmer first screen
L5d = mockenv.load("AucAdvanced = nil")
L5d.execute(r"""
print("=== round 14: settings panel and the first screen")
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
CRAFTRANK_RAISE = true
local login = {}
for _, l in ipairs(PRINTS) do if l:find("CraftRank", 1, true) then login[#login + 1] = l end end
ASSERT(#login == 1, "a new user gets one chat line at login: " .. #login)
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.tourDone = true
SlashCmdList.CRAFTRANK(""); RunTimers()
local frame = CraftRankFrame
local function shownChecks(root)
  return FindAll(function(f) return f._kind == "CheckButton" and f:IsShown() and f:IsVisible() end, root)
end
ASSERT(#shownChecks(frame) == 0, "the Crafts page has no checkbox at all: " .. #shownChecks(frame))
NS.db.settings.mode = "flips"; NS.RefreshUI(true)
ASSERT(#shownChecks(frame) == 0, "the Vendor flips page neither")
NS.db.settings.mode = "level"; NS.RefreshUI(true); RunTimers()
ASSERT(#shownChecks(frame) == 0, "the Leveling page neither")
NS.db.settings.mode = "cooldowns"; NS.RefreshUI(true); RunTimers()
ASSERT(#shownChecks(frame) == 0, "the Cooldowns page neither")
NS.db.settings.mode = "crafts"; NS.RefreshUI(true)
-- boxes on the Crafts page: search, profession, Min listed; on Vendor flips: search only
local boxes = FindAll(function(f) return f._kind == "EditBox" and f:IsVisible() end, frame)
ASSERT(#boxes == 2, "the Crafts page has the search box and Min listed: " .. #boxes)
ASSERT(CraftRankSettingsButton and CraftRankSettingsButton._text == "Settings" and CraftRankSettingsButton:IsVisible(), "the title bar has a Settings button")
ASSERT(CraftRankSettingsFrame == nil, "the panel is built when first opened")

-- open, content, mirror
CraftRankSettingsButton:Click("LeftButton")
local panel = CraftRankSettingsFrame
ASSERT(panel and panel:IsShown() and panel:GetParent() == frame, "the Settings button opens the panel next to the window")
ASSERT(NS.SettingsPanel() == panel, "ns.SettingsPanel")
local s = NS.db.settings
local KEYS = { "onlyProfitable", "hideRare", "useSubCrafts", "includeUnlearned", "unlearnedAll", "useAlts", "matsInBags", "flipContinent", "levelLearnedOnly", "levelCheapest" }
for _, key in ipairs(KEYS) do
  local cb = panel.checks[key]
  ASSERT(cb and cb:IsVisible(), "settings panel checkbox: " .. key)
  local was = s[key] and true or false
  cb:SetChecked(not was); cb:Click("LeftButton")
  ASSERT((s[key] and true or false) == not was, key .. ": a click writes the setting")
  s[key] = was; NS.SettingsChanged()
  ASSERT(cb:GetChecked() == was, key .. ": a changed setting (slash command, options page) updates the panel")
  cb:SetChecked(not was); cb:Click("LeftButton"); cb:SetChecked(was); cb:Click("LeftButton")
  ASSERT((s[key] and true or false) == was, key .. ": and back")
end
ASSERT(panel.checks.hideRare.label:GetText() == "Hide rarely seen (under 5)", "the rarely seen label shows the limit")
s.minSeen = 9; NS.SettingsChanged()
ASSERT(panel.checks.hideRare.label:GetText() == "Hide rarely seen (under 9)", "and follows it")
s.minSeen = 5; NS.SettingsChanged()
for _, key in ipairs({ "flipMinProfit", "flipMinListed", "levelBudget" }) do ASSERT(panel.boxes[key] and panel.boxes[key]:IsVisible(), "settings panel box: " .. key) end
-- every tooltip says what the control does
for _, key in ipairs(KEYS) do
  local cb = panel.checks[key]
  TIPLINES = {}; cb._scripts.OnEnter(cb)
  ASSERT(#table.concat(TIPLINES, " ") > 30, key .. " has a tooltip")
  cb._scripts.OnLeave(cb)
end
-- the options page has the same checkboxes and follows
local opt = CraftRankOptionsFrame
local function optCheck(key) for _, c in ipairs(FindAll(function(f) return f._kind == "CheckButton" and f.key == key end, opt)) do return c end end
for _, key in ipairs(KEYS) do ASSERT(optCheck(key), "the options page has " .. key) end
panel.checks.onlyProfitable:SetChecked(true); panel.checks.onlyProfitable:Click("LeftButton")
ASSERT(optCheck("onlyProfitable"):GetChecked() == true, "the options page follows the settings panel")
optCheck("onlyProfitable"):SetChecked(false); optCheck("onlyProfitable"):Click("LeftButton")
ASSERT(panel.checks.onlyProfitable:GetChecked() == false and s.onlyProfitable == false, "and the other way")
-- the Settings button toggles, /crank settings opens, More options opens the game's page
CraftRankSettingsButton:Click("LeftButton")
ASSERT(not panel:IsShown(), "a second click closes the panel")
SlashCmdList.CRAFTRANK("settings")
ASSERT(panel:IsShown(), "/crank settings opens it")
OPENED = nil
panel.more:Click("LeftButton")
ASSERT(OPENED == 42, "More options opens the options page")
-- Escape: the panel first, then the window; closing the window closes the panel; the shopping list shares the spot
RunTimers()
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
ASSERT(specials() == "CraftRankSettingsFrame", "the panel is the one on the Escape list: " .. specials())
ASSERT(PressEscape() == "windows" and not panel:IsShown() and frame:IsShown(), "Escape closes the panel first")
RunTimers()
ASSERT(specials() == "CraftRankFrame", "then the window")
CraftRankSettingsButton:Click("LeftButton")
frame:Hide()
ASSERT(not panel:IsShown(), "closing the window closes the panel")
frame:Show(); RunTimers()
ASSERT(not panel:IsShown(), "and it stays closed when the window opens again")
-- the panel and the shopping list never show together
CraftRankSettingsButton:Click("LeftButton")
CraftRankShopFrame = CraftRankShopFrame
ASSERT(panel:IsShown(), "open again")
NS.ShowSettings()
ASSERT(panel:IsShown(), "ShowSettings with the panel open keeps it")
panel:Hide()

-- the first screen says what to do next, until there are prices
local hint = frame.nextHint
ASSERT(not hint:IsShown(), "Crafts without prices: the checklist says what to do, no second hint line")
NS.db.settings.mode = "flips"; NS.RefreshUI(true)
ASSERT(hint:IsShown() and hint:GetText():find("open the auction house", 1, true), "no prices: the Vendor flips hint says to open the auction house: " .. hint:GetText())
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame"); AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
ASSERT(hint:GetText():find("CraftRank tab of the auction house", 1, true), "with the auction house open it says to scan: " .. hint:GetText())
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide(); RunTimers()
ASSERT(hint:GetText():find("open the auction house", 1, true), "and back when it closes")
NS.db.settings.mode = "level"; NS.RefreshUI(true); RunTimers()
ASSERT(not hint:IsShown(), "the Leveling page has its own text")
NS.db.settings.mode = "crafts"; NS.RefreshUI(true)
-- the status line: no "skipped" / "without listing data" before the first scan when no price addon is there
local status = NS.StatusText()
ASSERT(not status:find("skipped", 1, true) and not status:find("without listing data", 1, true) and status:find("no prices yet", 1, true), "before a scan the status line is short: " .. status)
-- after a scan: prices, no hint, the counts come back
NS.Market.Ingest({ [1] = { n = 5, q = 5, ns = 1, low = 50, sellers = { A = 1 } } }, { [1] = true }, 1000000)
NS.Prices.ClearCache(); NS.RefreshUI()
ASSERT(not hint:IsShown(), "with prices the hint is gone")
ASSERT(not NS.StatusText():find("no market scan yet", 1, true), "and the scan time is shown")

-- Leveling: Back to suggested only once a pick of your own exists, and no Budget box on the tab
NS.db.settings.mode = "level"; NS.RefreshUI(true); RunTimers()
local reset
for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._text == "Back to suggested" end, CraftRankLevelPanel)) do reset = b end
ASSERT(reset and not reset:IsShown(), "Back to suggested is hidden until you pick a leg")
ASSERT(not FindByText(CraftRankLevelPanel, "Budget") and not FindByText(CraftRankLevelPanel, "Cheapest"), "no Budget or option boxes on the Leveling tab")
""")
# a price addon is there but nothing scanned: the counts stay (they are the only word on why rows are missing)
L5e = mockenv.load()
L5e.execute(r"""
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.tourDone = true
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Prices.AddonName() ~= nil, "Auctioneer is there")
ASSERT(NS.StatusText():find("skipped", 1, true) or NS.StatusText():find("without listing data", 1, true), "with a price addon the counts stay: " .. NS.StatusText())
ASSERT(not CraftRankFrame.nextHint:IsShown(), "and there is no hint: the prices exist")
""")
