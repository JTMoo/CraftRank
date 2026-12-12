# ---- 0.23.0 Leveling: alternatives per step, your own path, affordability (the Cured Rugged Hide case)
print("=== 0.23.0: leveling alternatives, path, affordability")
L35 = mockenv.load()
L35.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L35.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function market(listedQ)
  local listed, tracked = {}, {}
  for out, q in pairs(listedQ) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } }; tracked[out] = true end
  NS.Market.Ingest(listed, tracked, 1000000 - 3600)
  NS.Prices.ClearCache()
end
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local function order(rows) local o = {} for _, d in ipairs(rows) do o[#o + 1] = d.recipeID end return table.concat(o, ",") end
market({ [201] = 300, [202] = 300, [203] = 300, [204] = 10, [205] = 300, [206] = 300 })

-- ---- the suggested route (the fixture: 9005 Echo Cap 100-118, then 9006 Foxtrot Robe)
local st = LV.Compute()
local plan = st.plan
ASSERT(seq(plan) == "9005:100-118 9006:118-125", "the suggested route: " .. seq(plan))
local pick = LV.Pick()
ASSERT(not LV.HasPicks(pick) and st.view == "suggested" and st.mine == nil and st.compare == nil, "no picks: only the suggested route")

-- ---- a leg of your own: the gaps are filled again
ASSERT(LV.SetLeg(pick, 9001, 100, 106), "a leg is stored")
NS.db.settings.levelRoute = "mine"
st = LV.Compute(true)
ASSERT(seq(st.plan):find("^9001:100%-106 "), "the picked recipe is used for the range: " .. seq(st.plan))
ASSERT(st.plan.steps[1].chosen and st.plan.chosen == 1 and not st.plan.steps[2].chosen, "only that step is marked as a pick")
ASSERT(st.plan.reached and st.plan.to == 125, "the route still reaches the target")
ASSERT(st.plan.steps[2].from == 106, "the next step starts where the leg ends")
ASSERT(seq(st.suggested) == "9005:100-118 9006:118-125", "the suggestion is not changed by a pick")
-- a leg the recipe cannot honour (gray at 100) is not used
LV.SetLeg(pick, 9003, 100, 106)
st = LV.Compute(true)
ASSERT(st.plan.reached and not seq(st.plan):find("9003"), "a recipe that is gray in the range is ignored: " .. seq(st.plan))
LV.SetLeg(pick, 9001, 100, 106)
-- a second leg inside the first cuts it
LV.SetLeg(pick, 9005, 103, 106)
local legs = LV.Legs(pick)
ASSERT(#legs == 2 and legs[1].from == 100 and legs[1].to == 103 and legs[2].from == 103 and legs[2].recipe == 9005, "a new leg cuts the older one")
st = LV.Compute(true)
ASSERT(seq(st.plan):find("^9001:100%-103 9005:103%-"), "both legs are used: " .. seq(st.plan))

-- ---- the shopping list and Print to chat follow the route shown
local pr = LV.PlanRow(st.plan, "path")
local sl = NS.ShoppingList(pr, 1)
local need9005 = 0
for _, s in ipairs(st.plan.steps) do if s.recipeID == 9005 then for _, p in ipairs(s.c.row.cost.parts) do if p.itemID == 1 then need9005 = need9005 + p.count * s.crafts end end end end
local have1 = 0
for _, g in ipairs(sl.groups) do for _, e in ipairs(g.items) do if e.itemID == 1 then have1 = have1 + e.need end end end
ASSERT(need9005 > 0 and have1 >= need9005, "the shopping list holds the route's materials (copper ore " .. have1 .. ")")
PRINTS = {}
LV.PrintPlan(st.plan, "Testing", sl)
local joined = plain(table.concat(PRINTS, "\n"))
ASSERT(joined:find("Alpha Cloak"), "Print to chat shows the picked recipes: " .. joined)

-- ---- persistence per character and profession
ASSERT(NS.db.levelPlans[pick.id] and #NS.db.levelPlans[pick.id].legs == 2 and NS.db.levelPlans[pick.id].choices == nil, "legs are saved under character#profession")
ASSERT(LV.HasPath(pick) and LV.HasPicks(pick), "a path exists")
-- damaged saved data does not break anything
NS.db.levelPlans[pick.id].legs[#NS.db.levelPlans[pick.id].legs + 1] = "junk"
NS.db.levelPlans[pick.id].excluded = "junk"
st = LV.Compute(true)
ASSERT(st.plan and #LV.Legs(pick) == 2, "damaged saved legs are repaired")
NS.db.levelPlans = "junk"
st = LV.Compute(true)
ASSERT(st.plan and not LV.HasPath(pick), "a damaged levelPlans table is ignored")
NS.db.levelPlans = {}
LV.SetLeg(pick, 9001, 100, 106)
ASSERT(not LV.HasPath({ id = "Other-Realm#999" }), "paths are per character and profession")
-- a 0.23 plan (choices) becomes legs
NS.db.levelPlans = { [pick.id] = { choices = { { from = 100, to = 106, recipe = 9001 } }, excluded = { [9002] = true } } }
ASSERT(LV.MigratePlans(NS.db) == 1, "one saved plan migrated")
local dd = NS.db.levelPlans[pick.id]
ASSERT(dd.choices == nil and #dd.legs == 1 and dd.legs[1].recipe == 9001 and dd.legs[1].to == 106 and dd.excluded[9002], "choices became legs, exclusions stay")
NS.db.levelPlans = { [pick.id] = { choices = { { from = 100, to = 106, recipe = 9001 } } } }
ASSERT(#LV.Legs(pick) == 1 and NS.db.levelPlans[pick.id].choices == nil, "and a plan nobody migrated is read as legs too")

-- ---- exclusion
LV.Reset(pick)
ASSERT(not LV.HasPath(pick) and seq(LV.Compute(true).plan) == "9005:100-118 9006:118-125", "reset: back to the suggested route")
LV.Exclude(pick, 9005, true)
st = LV.Compute(true)
ASSERT(not seq(st.plan):find("9005"), "an excluded recipe is never planned: " .. seq(st.plan))
ASSERT(st.excluded[9005] and st.rows[#st.rows].recipeID == 9005 and st.rows[#st.rows].excl, "it is shown last in the table, marked")
LV.SetLeg(pick, 9005, 100, 106)
ASSERT(not NS.db.levelPlans[pick.id].excluded[9005], "picking an excluded recipe allows it again")
LV.Exclude(pick, 9005, true)
ASSERT(#LV.Legs(pick) == 0, "excluding a recipe drops its legs")
LV.Exclude(pick, 9005, false)
ASSERT(not LV.HasPath(pick), "allowing it again clears the path")

-- ---- the UI (list view): step menu, row menu, back to suggested, budget box
NS.db.settings.levelView = "list"
NS.db.settings.levelRoute = nil
local function planButtons() return FindAll(function(f) return f.step ~= nil and f:IsShown() end, CraftRankLevelPanel) end
SlashCmdList.CRAFTRANK("level"); RunTimers()
local steps = planButtons()
ASSERT(#steps >= 2, "plan steps shown")
steps[1]:Click("RightButton")
ASSERT(MENU and MENU.owner == steps[1], "right-click on a step opens a menu")
local titles = {}
for _, e in ipairs(MENU.entries) do if e.kind == "title" then titles[#titles + 1] = e.text end end
ASSERT(plain(titles[1]):find("100%-118: Echo Cap"), "the menu names the step: " .. plain(titles[1]))
ASSERT(MenuEntry("Shopping list for this leg") and not MenuEntry("Remove this leg (100-118)"), "a leg of the suggestion can be listed, not removed")
local neverEntry
for _, e in ipairs(MENU.entries) do if e.kind == "button" and e.text:find("^Never use ") then neverEntry = e end end
ASSERT(neverEntry, "never use is offered")
local nalt = 0
for _, e in ipairs(MENU.entries) do if e.kind == "button" and e.text:find("~%d+x") then nalt = nalt + 1 end end
ASSERT(nalt == 0, "the 0.23 alternatives are gone from the step menu")
LV.SetLeg(pick, 9001, 100, 106); NS.LevelPathChanged(); RunTimers()
local reset
for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._text == "Back to suggested" end, CraftRankLevelPanel)) do reset = b end
ASSERT(reset and reset:IsShown() and reset:IsEnabled(), "Back to suggested shows once a leg was picked")
reset:Click("LeftButton"); RunTimers()
ASSERT(not LV.HasPicks(pick), "Back to suggested clears the legs")
ASSERT(not reset:IsShown(), "and is gone again with nothing to reset")
-- row menu: never use / use again
local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
rows[1]:Click("RightButton")
local rowNever
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Never use ") then rowNever = e end end
ASSERT(rowNever, "the row menu has Never use")
rowNever.cb(); RunTimers()
ASSERT(LV.HasPath(pick) and not LV.HasPicks(pick), "a row's Never use excludes the recipe")
rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
local lastRow = rows[#rows]
ASSERT(lastRow.data.excl and plain(lastRow.cells.item._text):find("never used"), "excluded rows are marked")
lastRow:Click("RightButton")
ASSERT(MenuEntry("Use " .. NS.RecipeName(lastRow.data.c.recipe) .. " again"), "and offer to use it again")
LV.Reset(pick)
-- slash commands
SlashCmdList.CRAFTRANK("level budget 5g"); RunTimers()
ASSERT(NS.db.settings.levelBudget == 50000 and LV.Budget() == 50000, "/crank level budget 5g")
SlashCmdList.CRAFTRANK("level budget auto")
ASSERT(LV.Budget() == nil, "/crank level budget auto")
LV.SetLeg(pick, 9001, 100, 106)
SlashCmdList.CRAFTRANK("level reset")
ASSERT(not LV.HasPath(pick), "/crank level reset")
NS.ShowSettings()
local box = CraftRankSettingsFrame.boxes.levelBudget
ASSERT(box and box._text == "auto" and not FindByText(CraftRankLevelPanel, "Budget"), "the budget box is in the settings panel and shows auto")
box:SetText("2g"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelBudget == 20000 and box._text == "2g", "the budget box applies money text")
box:SetText("nonsense"); box._scripts.OnEnterPressed(box)
ASSERT(NS.db.settings.levelBudget == 20000 and box._text == "2g", "and ignores nonsense")
NS.db.settings.levelBudget = 0
""")
print("\n".join(L35.eval("PRINTS").values()))

# the Rugged Hide case: a 100% orange craft that needs a 50g reagent made only on a cooldown (Refined Deeprock Salt, Salt Shaker)
L36 = mockenv.load()
L36.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L36.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 150, max = 225 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9101] = true, [9102] = true, [9103] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
-- Cured Hide (orange, 2 per craft): 1 Copper Ore + 1 Refined Deeprock Salt; Plain Boots (yellow, 86%): 2 Copper Ore; Tin Cap (green, 60%): 1 Tin Ore
NAMES[15409] = "Refined Deeprock Salt"; NAMES[301] = "Cured Hide"; NAMES[302] = "Plain Boots"; NAMES[303] = "Tin Cap"
AH[15409] = 500000; AH[301] = 300000; AH[302] = 500; AH[303] = 300
local db = NS.recipeDB
db.all[9101] = { 999, 301, 2, 2, 100, "Cured Hide", { 1, 1, 15409, 1 } }
db.all[9102] = { 999, 302, 1, 1, 100, "Plain Boots", { 1, 2 } }
db.all[9103] = { 999, 303, 1, 1, 100, "Tin Cap", { 2, 1 } }
db.skill[9101] = { 190, 205, 220 }
db.skill[9102] = { 140, 165, 190 }
db.skill[9103] = { 120, 150, 170 }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local listed = {}
for out, q in pairs({ [301] = 400, [302] = 400, [303] = 400 }) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } } end
NS.Market.Ingest(listed, { [301] = true, [302] = true, [303] = true }, 1000000 - 3600)
NS.Prices.ClearCache()
ASSERT(LV.CooldownMade(15409) and not LV.CooldownMade(12360) and not LV.CooldownMade(3577), "Refined Deeprock Salt is cooldown-made (Salt Shaker, 3 days); a transmute product is not")
local st = LV.Compute()
local byID = {}
for _, d in ipairs(st.cands) do byID[d.recipeID] = d end
local hide = byID[9101]
ASSERT(hide and hide.scarce and hide.scarce[1].itemID == 15409 and hide.scarce[1].why == "cooldown", "the cooldown-made salt is flagged scarce")
ASSERT(hide.markup == 2 * 500000 and hide.matCost == hide.row.costTotal + 1000000, "the ranking counts a scarce reagent 3 times")
ASSERT(hide.row.costTotal == 500050, "the shown cost is the real one: " .. hide.row.costTotal)
ASSERT(hide.perCraft > 0, "the craft looks profitable (two hides sell for more than the salt): " .. hide.perCraft)
-- before this change: orange beat everything, whatever it cost
ASSERT(st.plan.steps[1].recipeID == 9102, "the default plan avoids the 50g craft: " .. seq(st.plan))
local rows = st.rows
local rowOf = {}
for _, d in ipairs(rows) do rowOf[d.recipeID] = d end
ASSERT(rowOf[9101].pricey and not rowOf[9102].pricey and not rowOf[9103].pricey, "only the salt craft is pricey")
ASSERT(rows[#rows].recipeID == 9101, "pricey crafts are last in the table")
-- a budget replaces the automatic rule and compares the real cost of one craft
NS.db.settings.levelBudget = 1000000 -- 100g per craft: the salt craft is affordable
st = LV.Compute(true)
ASSERT(not st.rows[1].pricey and st.rows[1].recipeID == 9101, "with a 100g budget the orange craft is first again")
ASSERT(not st.plan.steps[1].pricey and st.plan.steps[1].recipeID == 9102, "the route still takes the cheaper craft: " .. seq(st.plan))
-- a leg of your own may use it, but the salt only comes from the Salt Shaker: the leg stops when the supply ends (nothing listed: 2 crafts)
LV.SetLeg(LV.Pick(), 9101, 150, 160)
NS.db.settings.levelRoute = "mine"
st = LV.Compute(true)
local hide2 = st.plan.steps[1]
ASSERT(hide2.recipeID == 9101 and hide2.chosen and hide2.crafts <= 2 and st.plan.reached, "the cooldown-made reagent caps the crafts of that recipe: " .. seq(st.plan))
LV.ClearLegs(LV.Pick()); NS.db.settings.levelRoute = nil
NS.db.settings.levelBudget = 20000 -- 2g per craft: under the real cost
st = LV.Compute(true)
ASSERT(st.rows[#st.rows].recipeID == 9101 and st.rows[#st.rows].pricey and st.plan.steps[1].recipeID ~= 9101, "a 2g budget puts it last again")
-- a step shows what its materials cost, and says when it is pricey
NS.db.settings.levelBudget = 0
st = LV.Compute(true)
local s1 = st.plan.steps[1]
ASSERT(s1.cost == s1.crafts * s1.c.row.costTotal and plain(LV.StepText(s1)):find(", mats "), "a step carries its materials cost")
ASSERT(st.plan.cost > 0, "and the plan its total")
-- a pricey recipe can still be picked by hand
LV.SetLeg(LV.Pick(), 9101, 150, 156)
NS.db.settings.levelRoute = "mine"
st = LV.Compute(true)
local cs = st.plan.steps[1]
ASSERT(cs.recipeID == 9101 and cs.chosen and cs.pricey, "a pricey recipe can still be picked by hand")
NS.db.settings.levelRoute = nil
-- thin listings count as scarce too
LV.Reset(LV.Pick())
NS.db.settings.levelBudget = 0
local plainRow = byID[9102]
ASSERT(not plainRow.scarce, "a reagent with plenty listed is not scarce")
NAMES[1] = "Copper Ore"
local lst = {}
for out, q in pairs({ [301] = 400, [302] = 400, [303] = 400 }) do lst[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } } end
lst[1] = { n = 1, q = 2, ns = 1, low = AH[1], sellers = { A = 2 } }
NS.Market.Ingest(lst, { [301] = true, [302] = true, [303] = true, [1] = true }, 1000000 - 1800)
NS.Prices.ClearCache()
st = LV.Compute(true)
local thin
for _, d in ipairs(st.cands) do if d.recipeID == 9102 then thin = d end end
ASSERT(thin.scarce and thin.scarce[1].why == "thin" and thin.scarce[1].listed == 2 and thin.supplyCap == 1, "two listed: thin, one craft of supply (half of the listings, 2 ore per craft)")
-- the tooltip of a pricey or scarce row says so in one line each
NS.db.settings.levelView = "list"
SlashCmdList.CRAFTRANK("level"); RunTimers()
local rr = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
local sawScarce, sawPricey = false, false
for _, r in ipairs(rr) do
  TIPLINES = {}
  r._scripts.OnEnter(r)
  local text = plain(table.concat(TIPLINES, "\n"))
  if text:find("Scarce:") then sawScarce = true end
  if text:find("Pricey:") then sawPricey = true end
end
ASSERT(sawScarce, "a row with a scarce reagent says so")
""")
print("\n".join(L36.eval("PRINTS").values()))
print("ok: leveling alternatives, path, affordability")

