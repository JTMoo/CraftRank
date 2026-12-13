# ---- R13b the tour with other windows: Blizzard panels, our own panels, tabs, combat, closing (0.24.0)
# Root cause of "the tour did not work" in 0.23.0: the callout was on UISpecialFrames, and every Blizzard panel of the
# "center" or "full" area (Settings, game menu, add-on list, map ...) calls CloseSpecialWindows when it opens (also control
# loss and entering the world). That hid the callout, whose OnHide ended the tour and marked it seen.
L5b = mockenv.load()
L5b.execute(r"""
print("=== round 13b: the tour with other windows")
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
Fire("TRADE_SKILL_SHOW"); RunTimers()
CRAFTRANK_RAISE = true
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
local function reset()
  if NS.Tour.active then NS.Tour.Stop("closed") end
  if CraftRankFrame then CraftRankFrame:Hide() end
  if CraftRankShopFrame then CraftRankShopFrame:Hide() end
  if CraftRankSettingsFrame then CraftRankSettingsFrame:Hide() end
  NS.db.tourDone, NS.db.tourStarts = false, 0
  NS.db.settings.mode = "crafts"
  RunTimers()
end
local function titleOf() return CraftRankTour.title._text end
local function goTo(title)
  for _ = 1, 12 do
    if titleOf() == title then return end
    CraftRankTour.next:Click("LeftButton")
  end
  error("no step " .. title)
end
local function openAndStart(how)
  how()
  RunTimers()
  ASSERT(NS.Tour.active and CraftRankTour:IsShown() and CraftRankTour:IsVisible(), "the tour starts and is visible")
  ASSERT(CraftRankFrame:IsShown(), "next to the window")
end
-- the callout, glows and arrow sit above every window (they are all HIGH or lower)
local STRATA = { BACKGROUND = 0, LOW = 1, MEDIUM = 2, HIGH = 3, DIALOG = 4, FULLSCREEN = 5, FULLSCREEN_DIALOG = 6, TOOLTIP = 7 }
local function onTop(extra)
  ASSERT(STRATA[CraftRankTour:GetFrameStrata()] > STRATA[CraftRankFrame:GetFrameStrata()], "the callout is above the main window")
  ASSERT(STRATA[CraftRankTour:GetFrameStrata()] > STRATA[extra or "HIGH"], "and above the other window (" .. tostring(extra) .. ")")
  for _, g in ipairs(NS.Tour.Glows()) do ASSERT(STRATA[g:GetFrameStrata()] > STRATA.HIGH, "glows are above too") end
end

-- 1. Blizzard windows already open when the window opens for the first time
CharacterFrame = CreateFrame("Frame", "CharacterFrame"); CharacterFrame:SetFrameStrata("MEDIUM")
ContainerFrame1 = CreateFrame("Frame", "ContainerFrame1"); ContainerFrame1:SetFrameStrata("MEDIUM")
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:SetFrameStrata("MEDIUM")
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:SetFrameStrata("MEDIUM")
SettingsPanel = CreateFrame("Frame", "SettingsPanel"); SettingsPanel:SetFrameStrata("HIGH")
for _, f in ipairs({ CharacterFrame, ContainerFrame1, MerchantFrame, ProfessionsFrame, SettingsPanel }) do f:Show() end
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
onTop("HIGH")
ASSERT(NS.db.tourStarts == 1, "an automatic start is counted")
for _, f in ipairs({ CharacterFrame, ContainerFrame1, MerchantFrame, ProfessionsFrame, SettingsPanel }) do ASSERT(f:IsShown(), "the other windows were not touched") end
ASSERT(CraftRankFrame:GetFrameStrata() == "HIGH", "the main window stays HIGH")
goTo("That is it"); CraftRankTour.next:Click("LeftButton")
ASSERT(not NS.Tour.active and NS.db.tourDone == true, "and it runs to the end")

-- 2. A Blizzard panel opens during the tour (Settings, game menu, add-on list, map: CloseWindows -> CloseSpecialWindows)
for _, at in ipairs({ "Welcome to CraftRank", "Listed and Min listed", "Shopping list", "More tabs", "Settings" }) do
  reset()
  openAndStart(function() SlashCmdList.CRAFTRANK("") end)
  RunTimers()
  goTo(at)
  RunTimers()
  ASSERT(specials() == "", "step " .. at .. ": nothing of ours is on the Escape list: " .. specials())
  ASSERT(OpenCenterPanel() == nil, "a center panel opening finds nothing of ours to close")
  RunTimers()
  ASSERT(NS.Tour.active and CraftRankTour:IsShown() and CraftRankFrame:IsShown() and titleOf() == at, "step " .. at .. ": the tour and the window survive it")
  ASSERT(NS.db.tourDone == false, "and it is not counted as seen")
  CraftRankTour.next:Click("LeftButton")
  ASSERT(NS.Tour.active or NS.db.tourDone, "the tour goes on")
end
-- also control loss / entering the world (CloseAllWindows) and the UI coming back (Alt+Z)
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
RunTimers()
CloseSpecialWindows(); CloseSpecialWindows()
ASSERT(NS.Tour.active and CraftRankFrame:IsShown(), "CloseAllWindows (control loss, a new zone) does not end it")
-- UIParent hidden (Alt+Z): the window's OnHide runs while it is still "shown": the tour waits, it does not end
CraftRankFrame._scripts.OnHide(CraftRankFrame)
ASSERT(NS.Tour.active and NS.db.tourDone == false, "a window hidden only through UIParent does not end the tour")

-- 3. Escape: CraftRank registers no game menu handler, so while the tour runs Escape opens the game menu and the tour goes on
ASSERT(#ESC_HANDLERS == 0, "CraftRank registers no game menu handler")
ASSERT(PressEscape() == "menu" and NS.Tour.active and CraftRankFrame:IsShown(), "Escape while the tour runs: the game menu opens, the tour and the window stay")
RunTimers()
NS.Tour.Stop()
RunTimers()
ASSERT(CraftRankFrame:IsShown() and specials() == "CraftRankFrame", "once the tour is over the window is on the Escape list again")
ASSERT(PressEscape() == "windows" and not CraftRankFrame:IsShown(), "the next Escape closes the window")
ASSERT(PressEscape() == "menu", "and then the game menu opens as usual")
RunTimers()

-- 4. Our own panels open: the shopping list, the settings panel
reset()
SlashCmdList.CRAFTRANK(""); RunTimers(); NS.Tour.Stop("closed"); RunTimers()
ASSERT(NS.UI.OpenFirstShoppingList() and CraftRankShopFrame:IsShown(), "a shopping list is open")
NS.db.tourDone = false
openAndStart(function() NS.Tour.Start() end)
onTop("HIGH")
goTo("Shopping list")
ASSERT(CraftRankShopFrame:IsShown() and #NS.Tour.Glows() >= 1, "the shopping list step shows the list that was already open")
CraftRankTour.next:Click("LeftButton")
ASSERT(NS.Tour.active, "and the tour goes on")
NS.Tour.Stop(); RunTimers()
reset()
SlashCmdList.CRAFTRANK("settings"); RunTimers()
ASSERT(CraftRankSettingsFrame:IsShown() and NS.Tour.active, "/crank settings on a first open: the settings panel is shown and the tour starts")
ASSERT(specials() == "", "nothing of ours is on the Escape list")
goTo("Shopping list")
ASSERT(not CraftRankSettingsFrame:IsShown() and CraftRankShopFrame:IsShown(), "the list takes the settings panel's place")
goTo("Settings")
CraftRankTour.next:Click("LeftButton")
CraftRankTour.next:Click("LeftButton")
ASSERT(not NS.Tour.active, "done")

-- 5. Another tab is active: the tour starts on Crafts, and every step has its target
for _, mode in ipairs({ "flips", "level", "cooldowns" }) do
  reset()
  NS.db.settings.mode = mode
  openAndStart(function() SlashCmdList.CRAFTRANK("") end)
  ASSERT(NS.db.settings.mode == "crafts", mode .. ": the tour starts on the Crafts tab")
  local glows = {}
  for _ = 1, 12 do
    if not NS.Tour.active then break end
    local n = 0
    for _, g in ipairs(NS.Tour.Glows()) do if g:IsShown() then n = n + 1 end end
    glows[#glows + 1] = n
    CraftRankTour.next:Click("LeftButton")
  end
  ASSERT(table.concat(glows, ",") == "0,0,1,2,1,3,1,2", mode .. ": every step finds its target: " .. table.concat(glows, ","))
end
-- opened with a slash command of another tab
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("level") end)
ASSERT(NS.db.settings.mode == "crafts", "/crank level on a first open: the tour starts on Crafts")
NS.Tour.Stop()

-- 6. The window opened from the AH tab and from the minimap button, the auction house open
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538); AuctionHouseFrame:SetFrameStrata("MEDIUM")
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
reset()
local ob
for _, f in ipairs(FindAll(function(f) return f._kind == "Button" and (f._text == "Open CraftRank" or f._text == "Close CraftRank") end, CraftRankAHPage)) do ob = f end
ASSERT(ob, "the AH tab has its Open CraftRank button")
openAndStart(function() CraftRankAHTab:Click("LeftButton"); ob:Click("LeftButton") end)
onTop("MEDIUM")
goTo("Prices")
ASSERT(#NS.Tour.Glows() >= 1 and NS.Tour.Glows()[1]:IsShown(), "with the AH open the Prices step points at the CraftRank tab")
NS.Tour.Stop(); RunTimers()
reset()
openAndStart(function() CraftRankMinimapButton._scripts.OnClick(CraftRankMinimapButton, "LeftButton") end)
onTop("MEDIUM")
NS.Tour.Stop()
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()

-- 7. In combat
COMBAT = true
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
local n = 0
while NS.Tour.active and n < 20 do n = n + 1; CraftRankTour.next:Click("LeftButton") end
ASSERT(not NS.Tour.active and NS.db.tourDone, "the window opened in combat: the tour runs to the end")
COMBAT = false

-- 8. Closing the window mid-tour ends it, but it is offered again (3 automatic starts at most)
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
goTo("Listed and Min listed")
CraftRankFrame:Hide()
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and NS.db.tourDone == false, "closing the window ends the tour without counting it as seen")
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Tour.active and titleOf() == "Welcome to CraftRank" and NS.db.tourStarts == 2, "the next open offers it again from step 1")
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Tour.active and NS.db.tourStarts == 3, "a third time")
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(not NS.Tour.active and NS.db.tourStarts == 3, "and then it stays quiet (the ? button still replays it)")
CraftRankTourButton:Click("LeftButton")
ASSERT(NS.Tour.active, "the ? button starts it")
NS.Tour.Stop()
-- the window closed before the tour could start (0.4 s): nothing starts, the next open does
reset()
SlashCmdList.CRAFTRANK(""); CraftRankFrame:Hide(); RunTimers()
ASSERT(not NS.Tour.active and NS.db.tourStarts == 0, "closed within the delay: no tour, not counted")

-- 9. A panel opens in the 0.4 s before the tour starts: it closes the window (still on the Escape list then), nothing
-- starts and nothing is counted; the next open does
reset()
SlashCmdList.CRAFTRANK("")
OpenCenterPanel()
RunTimers()
ASSERT(not CraftRankFrame:IsShown() and not NS.Tour.active and NS.db.tourStarts == 0 and NS.db.tourDone == false, "the window was closed by the panel: no tour yet, not counted")
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Tour.active, "and the next open starts it")
NS.Tour.Stop()

-- the Raise call keeps the window above a panel that was raised after it
reset()
local raised = 0
CraftRankFrame.Raise = function(self) raised = raised + 1; return self end
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
ASSERT(raised >= 1, "the tour raises the window")
NS.Tour.Stop()
ASSERT(#NS.db.errors == 0, "no error was caught anywhere: " .. tostring(NS.db.errors[1] and NS.db.errors[1].msg))
""")
# the same tour in a client without the game menu handler list: CraftRank never uses that list, so nothing changes
L5c = mockenv.load("RegisterGameMenuEscHandler = nil")
L5c.execute(r"""
print("=== round 13b: no game menu handler list")
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); Fire("TRADE_SKILL_SHOW"); RunTimers()
CRAFTRANK_RAISE = true
SlashCmdList.CRAFTRANK(""); RunTimers(); RunTimers()
ASSERT(NS.Tour.active, "the tour starts without the handler list")
local out = {}
for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
ASSERT(table.concat(out, ",") == "", "nothing of ours is on the Escape list while the tour runs (the callout is never listed)")
ASSERT(PressEscape() == "menu" and NS.Tour.active and NS.db.tourDone == false, "Escape opens the game menu, the tour goes on and is not counted as seen")
""")
