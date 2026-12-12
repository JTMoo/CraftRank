# ---- 4. Onboarding
L.execute('''
print("=== onboarding")
local s = NS.db.settings
-- login hint, only until the window was opened once
NS.db.introSeen = false
local before = #PRINTS
Fire("PLAYER_LOGIN")
ASSERT(PRINTS[#PRINTS] == "|cff33ff99CraftRank|r loaded. Click the minimap button or type /crank." and #PRINTS == before + 1, "login hint printed once")
ASSERT(not PRINTS[#PRINTS]:find("\\226\\128\\148"), "no em dash in the hint")
NS.db.introSeen = true
before = #PRINTS
Fire("PLAYER_LOGIN")
ASSERT(#PRINTS == before, "no hint after the window was opened")
NS.db.introSeen = false
local frame = CraftRankFrame
if frame:IsShown() then frame:Hide() end
NS.ToggleUI()
ASSERT(NS.db.introSeen == true, "opening the window sets the flag")
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.profFilter = ""
frame.searchBox:SetText("")
local realRecipes = NS.CharDB().recipes
local function checklist() return frame.onboard:IsShown() and frame.onboard.title:IsShown() and ONBOARD(frame) or nil end
-- no price addon, no recipes
local saved = AucAdvanced
AucAdvanced = nil
NS.CharDB().recipes = {}
NS.RefreshUI()
local txt = checklist()
ASSERT(txt and txt:find("Getting started", 1, true), "checklist shown for an empty list")
ASSERT(txt:find("To do   Scan the AH with CraftRank: open it, click its CraftRank tab", 1, true), "step 1 to do without prices: scan with CraftRank")
ASSERT(not txt:find("No AH prices", 1, true), "no second scan line while step 1 already asks for a scan")
ASSERT(txt:find("To do   No recipes stored. Open each of your profession windows", 1, true), "step 3 to do without recipes")
ASSERT(not txt:find("\\226\\128\\148"), "no em dash in the checklist")
-- price addon present
AucAdvanced = saved
NS.RefreshUI()
txt = checklist()
ASSERT(txt:find("Done   Prices from: Auctioneer", 1, true), "step 1 done with a price addon")
ASSERT(txt:find("Done   AH prices available", 1, true), "step 2 done when prices exist")
ASSERT(txt:find("To do   No recipes stored", 1, true), "step 3 still to do")
-- recipes stored but nothing priced: step 2 asks for a scan
local savedAH = AH
AH = {}
NS.CharDB().recipes = realRecipes
NS.RefreshUI()
txt = checklist()
ASSERT(txt:find("Done   Recipes stored: Testing 7", 1, true) or txt:find("Recipes stored: ", 1, true), "step 3 done with recipes: " .. tostring(txt))
ASSERT(txt:find("To do   No AH prices yet. Scan the auction house", 1, true), "step 2 asks for an AH scan")
AH = savedAH
-- everything done but filters hide everything: no checklist, explanation instead
NS.RefreshUI()
ASSERT(not checklist(), "no checklist once the list has rows")
frame.searchBox:SetText("zzz")
local note = FindByText(frame, "No match. Clear the search")
ASSERT(note and note:IsShown(), "search without results explains itself")
ASSERT(not checklist(), "no checklist when all steps are done")
frame.searchBox:SetText("")
-- flips mode checklist has no recipe step
s.mode = "flips"
local savedMerch = NS.db.vendorItems
local savedAH2 = AH
AH = {}
NS.RefreshUI()
txt = checklist()
ASSERT(txt and not txt:find("Recipes stored", 1, true) and not txt:find("No recipes stored", 1, true), "flips checklist has no recipe step")
ASSERT(txt:find("To do   No AH prices yet", 1, true), "flips: scan the AH")
AH = savedAH2
s.mode = "crafts"
NS.RefreshUI()
''')
