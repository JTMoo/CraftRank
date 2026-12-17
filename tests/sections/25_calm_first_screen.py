# ---- R14.1 calm first screen (0.24.0): own professions by default, no list before prices, no Refresh button
L5f = mockenv.load("AucAdvanced = nil")
L5f.execute(r"""
print("=== round 14.1: fresh install, before and after prices")
CraftRankDB = nil
AH = {}; SEEN = {}
PROFESSION = "Blacksmithing"
PROFS = { { name = "Blacksmithing", line = 164, rank = 40, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
local s = NS.db.settings
ASSERT(s.includeUnlearned == true and s.unlearnedAll == false and NS.db.settingsVersion == 7, "fresh install: unlearned recipes of your own professions only")
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.tourDone = true
SlashCmdList.CRAFTRANK(""); RunTimers()
local frame = CraftRankFrame
local function shown() return FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, frame) end

-- own professions only: with the other professions' crafts on, the pool is much bigger
local own = 0
for _ in pairs(NS.PooledRecipes()) do own = own + 1 end
local lines = {}
for _, e in pairs(NS.PooledRecipes()) do lines[e.recipe.profession or "?"] = true end
ASSERT(lines.Blacksmithing and not lines.Tailoring and not lines.Alchemy, "the pool holds the player's profession only")
s.unlearnedAll = true
local all = 0
for _ in pairs(NS.PooledRecipes()) do all = all + 1 end
ASSERT(all > own * 3, "All professions adds the others (" .. own .. " vs " .. all .. ")")
s.unlearnedAll = false; NS.SettingsChanged()

-- no price source: the Crafts tab says what to do, no rows, a way to see them anyway
ASSERT(NS.Prices.SourceName() == nil, "no price source")
ASSERT(NS.UI.CraftsHeld(), "the crafts list is held back")
ASSERT(#shown() == 0, "no row is listed before there are prices")
local txt = ONBOARD(frame)
ASSERT(txt and txt:find("Getting started", 1, true), "the empty state shows the checklist")
ASSERT(txt:find("Scan the AH with CraftRank: open it, click its CraftRank tab", 1, true), "with the next step: scan the AH (or a price addon)")
ASSERT(txt:find("Auctioneer or Auctionator", 1, true), "or install a price addon")
ASSERT(txt:find("Recipes stored: Blacksmithing", 1, true), "and your profession window")
ASSERT(txt:find("Show crafts anyway", 1, true), "with a way to see the list anyway")
ASSERT(not frame.nextHint:IsShown(), "no second hint line under the filters")
ASSERT(NS.StatusText() == "prices: |cffff4040no prices yet|r", "the status line is one part: " .. NS.StatusText())
-- no Refresh button anywhere, on any tab
for _, mode in ipairs({ "crafts", "flips", "level", "cooldowns" }) do
  s.mode = mode; NS.RefreshUI(true); RunTimers()
  ASSERT(#FindAll(function(x) return x._text == "Refresh" end, frame) == 0, "no Refresh button on the " .. mode .. " tab")
end
s.mode = "crafts"; NS.RefreshUI(true)
-- Show crafts anyway: lifts the hold until the tab changes
local link = FindAll(function(x) return x._kind == "Button" and x.text and x.text._text and x.text._text:find("Show crafts anyway", 1, true) and x:IsShown() end, frame.onboard)[1]
ASSERT(link, "the link is a button")
link._scripts.OnEnter(link)
link._scripts.OnLeave(link)
link:Click("LeftButton")
ASSERT(NS.tempShow.prices and not NS.UI.CraftsHeld(), "Show crafts anyway lifts the hold")
ASSERT(not (ONBOARD(frame) or ""):find("Show crafts anyway", 1, true), "and the link is gone")
CraftRankFrameTab2:Click("LeftButton"); CraftRankFrameTab1:Click("LeftButton")
ASSERT(NS.UI.CraftsHeld() and ONBOARD(frame):find("Show crafts anyway", 1, true), "a tab change holds the list again")

-- the tour still works: the crafts step says what the area is, the shopping list step is dropped
NS.Tour.Start(); RunTimers()
local ids = {}
for i = 1, 20 do
  local idx, n = NS.Tour.Index()
  if not NS.Tour.active then break end
  ids[#ids + 1] = NS.Tour.STEPS[1] and idx
  if NS.Tour.Callout().title:GetText() == "The crafts list" then
    ASSERT(NS.Tour.Callout().body:GetText():find("Once there are prices", 1, true), "the crafts step explains the held list")
    ASSERT(#NS.Tour.Glows() > 0 and NS.Tour.Glows()[1]:IsShown(), "and still points at the list area")
    ASSERT(not NS.Tour.Callout().body:GetText():find("Left-click a row", 1, true), "without talking about rows")
  end
  ASSERT(NS.Tour.Callout().title:GetText() ~= "Shopping list", "no shopping list step without rows")
  NS.Tour.Go(idx + 1, 1)
end
ASSERT(not NS.Tour.active, "the tour ran to its end before prices")
ASSERT(NS.db.tourDone, "and counts as seen")

-- a scan arrives: the list comes by itself, in the same window, without any button
local rowsBefore = #shown()
NS.Market.Ingest({
  [1] = { n = 600, q = 600, ns = 3, low = 50, sellers = { A = 1 } }, [2] = { n = 600, q = 600, ns = 3, low = 40, sellers = { A = 1 } },
  [3] = { n = 600, q = 600, ns = 3, low = 300, sellers = { A = 1 } }, [4] = { n = 600, q = 600, ns = 3, low = 250, sellers = { A = 1 } },
  [5] = { n = 600, q = 600, ns = 3, low = 900, sellers = { A = 1 } },
}, { [1] = true, [2] = true, [3] = true, [4] = true, [5] = true }, 1000000)
NS.Prices.ClearCache(); NS.RefreshUI()
ASSERT(NS.Prices.SourceName() == "CraftRank scan", "prices come from the scan")
ASSERT(not NS.UI.CraftsHeld() and not frame.onboard:IsShown(), "with prices the checklist is gone")
local after = shown()
ASSERT(rowsBefore == 0 and #after >= 2, "and the crafts are listed (" .. #after .. ")")
for _, r in ipairs(after) do ASSERT(r.data.recipe.profession == "Blacksmithing", "only your own profession is listed: " .. tostring(r.data.recipe.profession)) end
ASSERT(not NS.StatusText():find("last scan", 1, true), "no 'last scan <profession>' part in the status line: " .. NS.StatusText())
ASSERT(NS.StatusText():find("market scan", 1, true), "the market scan part stays")
-- the information is in /crank debug
local before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Last profession scan: Blacksmithing: ", 1, true), "/crank debug has the last profession scan")
-- /crank refresh does what the button did
local ranks = 0
local origRank = NS.Rank
NS.Rank = function(...) ranks = ranks + 1; return origRank(...) end
SlashCmdList.CRAFTRANK("refresh")
ASSERT(ranks == 1, "/crank refresh ranks again")
NS.Rank = origRank
-- the Settings panel has the new checkbox, off for a new install
SlashCmdList.CRAFTRANK("settings")
local cb = CraftRankSettingsFrame.checks.unlearnedAll
ASSERT(cb and cb:IsVisible() and cb:GetChecked() == false, "Settings: Unlearned: all professions, off")
cb:SetChecked(true); cb:Click("LeftButton")
ASSERT(s.unlearnedAll == true, "ticking it lists every profession")
cb:SetChecked(false); cb:Click("LeftButton")
ASSERT(s.unlearnedAll == false, "and unticking goes back")

-- Leveling: the status line has no 'without skill data' part, the debug output has the count
s.mode = "level"; NS.RefreshUI(true); RunTimers()
local lv = NS.StatusText and NS.StatusText() or ""
ASSERT(not lv:find("without skill data", 1, true), "Leveling status line: no 'without skill data'")
local st = NS.LevelStats()
ASSERT(st and st.nodata ~= nil, "the count is kept for /crank debug")
st.nodata, st.nodataIDs = 2, { 1, 2 }
before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\n", before + 1):find("2 crafts have no skill data", 1, true), "/crank debug lists the crafts without skill data")
""")
print("ok: calm first screen")
# an existing 0.23 profile that has all professions on keeps listing them, and is not held back when a price source exists
L5g = mockenv.load()
L5g.execute(r"""
CraftRankDB = { settingsVersion = 3, tourDone = true, settings = { includeUnlearned = true, unlearnedAll = true } }
PROFESSION = "Blacksmithing"
PROFS = { { name = "Blacksmithing", line = 164, rank = 40, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
ASSERT(NS.db.settings.includeUnlearned and NS.db.settings.unlearnedAll and NS.db.settingsVersion == 7, "existing profile: choices untouched")
local lines = {}
for _, e in pairs(NS.PooledRecipes()) do lines[e.recipe.profession or "?"] = true end
ASSERT(lines.Blacksmithing and lines.Tailoring, "existing profile: every profession is still listed")
Fire("TRADE_SKILL_SHOW"); RunTimers()
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Prices.SourceName() ~= nil and not NS.UI.CraftsHeld(), "with a price addon the list is not held back")
""")
# a profile saved by 0.23.0: the chosen ranges of a Leveling plan (`choices`) become legs, exclusions stay
L5h = mockenv.load()
L5h.execute(r"""
CraftRankDB = { settingsVersion = 4, tourDone = true, settings = {}, levelPlans = {
  ["Me-Realm#164"] = { choices = { { from = 50, to = 60, recipe = 2663 }, { from = 60, to = 75, recipe = 2662 } }, excluded = { [2661] = true } },
  ["Me-Realm#171"] = "junk" } }
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); RunTimers()
local d = NS.db.levelPlans["Me-Realm#164"]
ASSERT(NS.db.settingsVersion == 7 and d.choices == nil and #d.legs == 2 and d.legs[1].recipe == 2663 and d.legs[2].to == 75 and d.excluded[2661], "a 0.23 plan: choices became legs, exclusions stay")
ASSERT(NS.db.levelPlans["Me-Realm#171"] == nil, "a damaged saved plan is dropped")
""")
print("\n".join(str(x) for x in L5h.eval("PRINTS").values()))
for _L in (L5b, L5c, L5d, L5e):
    print("\n".join(str(x) for x in _L.eval("PRINTS").values()))
# an existing user: no automatic tour, one line in chat
L6 = mockenv.load()
L6.execute(r"""
CraftRankDB = { introSeen = true }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.tourDone == true and NS.db.tourHint == true and NS.db.helpDismissed == nil, "an existing user: tour counts as seen, one line is due")
Fire("PLAYER_LOGIN")
local lines = 0
for _, l in ipairs(PRINTS) do if l:find("New: a quick tour, click ? in the CraftRank window.", 1, true) then lines = lines + 1 end end
ASSERT(lines == 1 and NS.db.tourHint == false, "the chat line shows once")
Fire("PLAYER_LOGIN")
lines = 0
for _, l in ipairs(PRINTS) do if l:find("quick tour", 1, true) then lines = lines + 1 end end
ASSERT(lines == 1, "and not again at the next login")
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(CraftRankFrame:IsShown() and not NS.Tour.active, "opening the window does not start the tour")
-- an old saved variable that still has the strip flag loses it
""")
L6.execute('CraftRankDB = { introSeen = true, helpDismissed = true }\nFire("ADDON_LOADED", "CraftRank")\nASSERT(NS.db.helpDismissed == nil, "the old strip flag is dropped")')
print("\n".join(L5.eval("PRINTS").values()))

