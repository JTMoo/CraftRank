# ---- R13 guided tour (replaced the first-run help strip)
L5 = mockenv.load()
L5.execute(r"""
print("=== round 13: guided tour")
CraftRankDB = {} -- a new user
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
ASSERT(NS.db.tourDone == false and NS.db.tourHint == false, "a new user has not seen the tour and gets no chat line")
local lineCount = 0
for _, l in ipairs(PRINTS) do if l:find("quick tour", 1, true) then lineCount = lineCount + 1 end end
ASSERT(lineCount == 0, "no tour line for a new user")
ASSERT(NS.db.helpDismissed == nil, "the quick-start strip flag is gone")
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
local function glowCount() local n = 0; for _, g in ipairs(NS.Tour.Glows() or {}) do if g:IsShown() then n = n + 1 end end return n end
local function titleOf() return CraftRankTour.title._text end

-- first window open starts it, a moment later
SlashCmdList.CRAFTRANK("")
ASSERT(CraftRankFrame:IsShown() and not NS.Tour.active, "the window opens first")
RunTimers()
ASSERT(NS.Tour.active and CraftRankTour:IsShown(), "the first window open starts the tour")
ASSERT(titleOf() == "Welcome to CraftRank" and CraftRankTour.counter._text == "Step 1 of 8", "starts at step 1 of 8: " .. CraftRankTour.counter._text)
ASSERT(glowCount() == 0 and not CraftRankTour.back:IsShown(), "the welcome step is text only and has no Back")
RunTimers()
ASSERT(specials() == "", "nothing of ours is on the Escape list while the tour runs (a Blizzard panel must not close it): " .. specials())
ASSERT(NS.db.tourDone == false, "not marked done before it ended")

-- every step in order, each with its own title, counter and a target (or text only where there is none)
local expect = { "Welcome to CraftRank", "Prices", "The crafts list", "Listed and Min listed", "Shopping list",
  "More tabs", "Settings", "That is it" }
local seen, glows = {}, {}
local guard = 0
while NS.Tour.active and guard < 20 do
  guard = guard + 1
  local i, n = NS.Tour.Index()
  seen[#seen + 1] = titleOf()
  glows[#glows + 1] = glowCount()
  ASSERT(CraftRankTour.counter._text == ("Step %d of %d"):format(i, n), "counter matches the step")
  ASSERT(#CraftRankTour.body._text > 20, "every step has text")
  CraftRankTour.next:Click("LeftButton")
end
ASSERT(table.concat(seen, "|") == table.concat(expect, "|"), "step order: " .. table.concat(seen, "|"))
ASSERT(glows[1] == 0 and glows[2] == 0, "welcome and prices (auction house closed) are text only at the window")
ASSERT(table.concat(glows, ",") == "0,0,1,2,1,3,1,2", "steps with a target highlight it (the tabs step all three tabs): " .. table.concat(glows, ","))
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and glowCount() == 0, "Done hides everything")
ASSERT(NS.db.tourDone == true, "completion is saved")
RunTimers()
ASSERT(specials() == "CraftRankFrame", "the main window is on the Escape list again")
ASSERT(CraftRankFrame:IsShown(), "the window stays open after the tour")
ASSERT(not CraftRankShopFrame:IsShown(), "the shopping list the tour opened is closed again")
CraftRankFrame:Hide(); CraftRankFrame:Show(); RunTimers()
ASSERT(not NS.Tour.active, "a finished tour does not start again by itself")

-- the texts the user asked for
NS.Tour.Start()
local function goTo(title)
  for _ = 1, 12 do
    if titleOf() == title then return end
    CraftRankTour.next:Click("LeftButton")
  end
  error("no step " .. title)
end
goTo("Prices")
ASSERT(CraftRankTour.body._text:find("Scan auction house", 1, true) and CraftRankTour.body._text:find("Right now: prices from", 1, true), "prices step: scan instruction and live state")
goTo("Listed and Min listed")
ASSERT(CraftRankTour.body._text == NS.MIN_LISTED_HELP and NS.MIN_LISTED_HELP:find("Min listed hides crafts below that number (default 100).", 1, true) and NS.MIN_LISTED_HELP:find("how fast it sells", 1, true), "the Min listed step: " .. CraftRankTour.body._text)
goTo("Shopping list")
ASSERT(CraftRankShopFrame:IsShown() and CraftRankTour.body._text:find("Next item", 1, true) and CraftRankTour.body._text:find("Pin route", 1, true), "shopping list step opens the list")
goTo("Settings")
ASSERT(CraftRankTour.body._text:find("Include unlearned", 1, true) and CraftRankTour.body._text:find("is off right now", 1, true), "settings step keeps the unlearned tip while it is off")
ASSERT(CraftRankTour.body._text:find("Only profitable", 1, true), "settings step names where the checkboxes went")
ASSERT(glowCount() == 1 and CraftRankTour._points[1][2] ~= CraftRankFrame, "and points at the Settings button")
goTo("That is it")
ASSERT(CraftRankTour.next._text == "Done" and CraftRankTour.body._text:find("? button", 1, true) and CraftRankTour.body._text:find("/crank help", 1, true), "last step: Done, replay hint and commands")
ASSERT(glowCount() >= 1, "the last step points at the ? button")

-- Back
CraftRankTour.back:Click("LeftButton")
ASSERT(titleOf() == "Settings", "Back goes to the previous step")
for _ = 1, 20 do if CraftRankTour.back:IsShown() then CraftRankTour.back:Click("LeftButton") end end
ASSERT(titleOf() == "Welcome to CraftRank" and not CraftRankTour.back:IsShown(), "all the way back to step 1")

-- Escape is not taken while the tour runs (CraftRank registers no game menu handler): the game menu opens, the tour and
-- the window stay. Skip tour ends it, then Escape closes the window as before
RunTimers()
ASSERT(specials() == "" and PressEscape() == "menu" and NS.Tour.active and CraftRankTour:IsShown() and CraftRankFrame:IsShown(), "Escape while the tour runs: nothing of ours is taken, the game menu opens, the tour goes on")
RunTimers()
CraftRankTour.skip:Click("LeftButton")
RunTimers()
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and CraftRankFrame:IsShown(), "Skip tour ends the tour and leaves the window")
ASSERT(specials() == "CraftRankFrame", "then the window is on the Escape list")
ASSERT(NS.db.tourDone == true, "Skip tour counts as seen")
-- the next Escape closes the window as before
ASSERT(PressEscape() == "windows", "the next Escape closes the window as before")
RunTimers()
ASSERT(not CraftRankFrame:IsShown(), "a second Escape closes the window")

-- replay: the ? button and /crank tour, also from a hidden window and from another tab
ASSERT(CraftRankTourButton and CraftRankTourButton._text == "?", "the title bar has a ? button")
CraftRankFrame:Show(); RunTimers()
CraftRankTourButton:Click("LeftButton")
ASSERT(NS.Tour.active and titleOf() == "Welcome to CraftRank", "the ? button replays the tour")
CraftRankTour.skip:Click("LeftButton")
ASSERT(not NS.Tour.active and CraftRankFrame:IsShown(), "Skip tour ends it")
ASSERT(NS.db.tourDone == true, "skipping counts as seen")
NS.db.settings.mode = "flips"
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK("tour")
ASSERT(CraftRankFrame:IsShown() and NS.Tour.active and titleOf() == "Welcome to CraftRank", "/crank tour opens the window and starts the tour")
ASSERT(NS.db.settings.mode == "crafts", "the tour starts on the Crafts tab")
-- closing the window ends it
CraftRankFrame:Hide()
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and glowCount() == 0, "closing the window ends the tour")
ASSERT(NS.db.tourDone == true, "(seen before, stays seen)")
-- starting twice does not stack
CraftRankFrame:Show(); RunTimers()
NS.Tour.Start(); NS.Tour.Start()
ASSERT(NS.Tour.active and titleOf() == "Welcome to CraftRank", "a second start begins again at step 1")
NS.Tour.Stop()

-- the auction house open: the Prices step points at the CraftRank tab there
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
ASSERT(CraftRankAHTab, "the AH tab exists")
NS.Tour.Start(); CraftRankTour.next:Click("LeftButton")
ASSERT(titleOf() == "Prices" and glowCount() == 1, "with the auction house open the Prices step highlights the CraftRank tab")
ASSERT(CraftRankTour.body._text:find("Click this CraftRank tab", 1, true), "and says to click it")
local pts = CraftRankTour._points
ASSERT(#pts == 1 and pts[1][2] ~= CraftRankFrame, "the callout is placed next to the tab, not at the window")
NS.Tour.Stop()
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
NS.Tour.Start(); CraftRankTour.next:Click("LeftButton")
ASSERT(titleOf() == "Prices" and glowCount() == 0 and CraftRankTour._points[1][2] == CraftRankFrame, "auction house closed: a text-only callout at the window")
NS.Tour.Stop()

-- steps without a target are dropped: no craft to open a shopping list for, no Leveling tab
CraftRankFrame:Show()
NS.db.settings.minListed = 100
NS.Market.Ingest({ [1] = { n = 1, q = 1, ns = 1, low = 1, sellers = { A = 1 } } }, { [1] = true }, 1000000)
NS.db.settings.onlyProfitable = true
NS.UI.HasCraftRows = function() return false end -- as an empty list
CraftRankFrameTab2:Hide(); CraftRankFrameTab3:Hide(); CraftRankFrameTab4:Hide()
NS.Tour.Start()
local n2 = select(2, NS.Tour.Index())
seen = {}
guard = 0
while NS.Tour.active and guard < 20 do
  guard = guard + 1
  seen[#seen + 1] = titleOf()
  CraftRankTour.next:Click("LeftButton")
end
ASSERT(not table.concat(seen, "|"):find("Shopping list", 1, true), "no craft rows: the shopping list step is not shown")
ASSERT(not table.concat(seen, "|"):find("More tabs", 1, true), "no tab to point at: the tabs step is dropped")
ASSERT(n2 == 7, "the count at the start follows the steps that exist: " .. n2)
ASSERT(#seen == 6 and seen[#seen] == "That is it", "the tour runs on to the end without them: " .. table.concat(seen, "|"))
CraftRankFrameTab2:Show(); CraftRankFrameTab3:Show(); CraftRankFrameTab4:Show()
NS.db.settings.onlyProfitable = false
""")
# the Min listed hint
L5.execute(r"""
local function tipOf(frame) TIPLINES = {}; TIPDATA = {}; frame._scripts.OnEnter(frame); local t = table.concat(TIPLINES, "\n"); frame._scripts.OnLeave(frame); return t end
local hint = CraftRankMinListedHint
ASSERT(hint and hint:IsMouseEnabled(), "a hint sits next to the Min listed box")
ASSERT(tipOf(hint):find(NS.MIN_LISTED_HELP, 1, true), "its tooltip explains Listed and Min listed: " .. tipOf(hint))
ASSERT(tipOf(CraftRankFrame.minListedBox):find("few buyers", 1, true), "the box's own tooltip says it too")
NS.db.settings.mode = "flips"; NS.RefreshUI(true)
ASSERT(not hint:IsShown(), "the hint belongs to the Crafts tab")
NS.db.settings.mode = "crafts"; NS.RefreshUI(true)
ASSERT(hint:IsShown(), "and is back with it")
""")
