# ---- the Leveling route map: windows, the route over all skill points, stages, My route, the map's clicks
print("=== leveling route: dynamic programme, overlapping windows, stages, My route")
L37 = mockenv.load()
L37.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L37.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
-- two recipes, both orange 100-130: A (learned) costs 40 per craft, B (a recipe for 10s) 20 per craft
local db = NS.recipeDB
for id = 9002, 9005 do db.all[id] = nil end
db.all[9001] = { 999, 201, 1, 1, 1, "Alpha Cloak", { 1, 1 } }
db.all[9006] = { 999, 206, 1, 1, 60, "Foxtrot Robe", { 2, 1 } }
db.skill[9001] = { 130, 140, 150 }
db.skill[9006] = { 130, 140, 150 }
db.trainer[9006] = { 1000, 60, 77, "Test Trainer" }
AH[1] = 40; AH[2] = 20
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.db.settings.levelTarget = 130
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local st = LV.Compute()
-- the old way: at every point the craft that is cheapest right there, the price of its recipe forgotten until it is bought
local greedy, bought = 0, {}
local pickG = {}
for _, g in ipairs(st.grid) do
  local best, bv
  for _, e in ipairs(g.entries) do
    local v = (e.c.matCost + 20) / e.p
    if not bv or v < bv then best, bv = e, v end
  end
  greedy = greedy + best.c.matCost / best.p
  pickG[best.c.recipeID] = true
  if not best.c.learned and not bought[best.c.recipeID] then bought[best.c.recipeID] = true; greedy = greedy + best.c.learnCost end
end
ASSERT(pickG[9006] and not pickG[9001], "the greedy walk takes the cheap unlearned recipe at every point")
ASSERT(greedy == 30 * 20 + 1000, "and pays for the recipe: " .. greedy)
ASSERT(st.plan.total == 1200 and st.plan.total < greedy, "the route over all points is cheaper than the greedy one: " .. st.plan.total .. " < " .. greedy)
ASSERT(seq(st.plan) == "9001:100-130" and st.plan.learnCost == 0, "it stays with the learned recipe: " .. seq(st.plan))
-- over a longer range the cheap recipe pays for itself, and the route learns it once
db.skill[9001] = { 330, 340, 350 }
db.skill[9006] = { 330, 340, 350 }
db.trainer[9006] = { 600, 60, 77, "Test Trainer" }
NS.db.settings.levelTarget = 150
LV.Forget(); NS.Prices.ClearCache()
st = LV.Compute(true)
ASSERT(seq(st.plan) == "9006:100-150" and st.plan.learnCost == 600 and st.plan.total == 50 * 20 + 600 and #st.plan.learnNames == 1, "50 points: the recipe is worth its price: " .. seq(st.plan) .. " " .. st.plan.total)
""")
print("\n".join(L37.eval("PRINTS").values()))
L38 = mockenv.load()
L38.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L38.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 200, max = 225 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9003] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
-- A: usable 200-215 (cheap), B: 210-220 (dearer, orange where A is green), C: 200-225 (dear, always usable)
local db = NS.recipeDB
for id = 9004, 9006 do db.all[id] = nil end
db.all[9001] = { 999, 201, 1, 1, 150, "Alpha Cloak", { 1, 1 } }
db.all[9002] = { 999, 202, 1, 1, 210, "Bravo Belt", { 2, 1 } }
db.all[9003] = { 999, 203, 1, 1, 150, "Charlie Boots", { 3, 1 } }
db.skill[9001] = { 205, 210, 215 }
db.skill[9002] = { 213, 216, 220 }
db.skill[9003] = { 230, 240, 250 }
db.trainer[9002] = { 100, 60, 77, "Test Trainer" }
AH[1] = 10; AH[2] = 30; AH[3] = 300
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.db.settings.levelTarget = 220
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local st = LV.Compute()
local W = {}
for _, w in ipairs(st.windows) do W[w.recipeID] = w end
-- windows: from the skill you have or learn at, to where the recipe turns gray (or too rare while a likelier one exists)
ASSERT(#st.windows == 3 and W[9001].lo == 200 and W[9001].hi == 213 and W[9002].lo == 210 and W[9002].hi == 219 and W[9003].lo == 200 and W[9003].hi == 220, "windows: A 200-213, B 210-219, C 200-220")
ASSERT(W[9002].c.learned == false and W[9001].c.learned == true, "learned or not is on the window's recipe")
local function colourAt(w, s) return select(2, NS.SkillChance(w.c.colors, s)) end
ASSERT(colourAt(W[9001], 200) == "orange" and colourAt(W[9001], 207) == "yellow" and colourAt(W[9001], 212) == "green", "the colours of a bar follow the skill: orange, yellow, green")
ASSERT(NS.SkillChance(W[9001].c.colors, 200) == 1 and NS.SkillChance(W[9001].c.colors, 207) < 1, "and the chance falls")
-- the route switches inside the overlap of A and B (210-213), and B ends where C takes over
ASSERT(seq(st.plan) == "9001:200-210 9002:210-219 9003:219-220", "overlapping windows give a switch: " .. seq(st.plan))
ASSERT(st.plan.steps[1].to == st.plan.steps[2].from and st.plan.steps[1].to >= W[9002].lo and st.plan.steps[1].to <= W[9001].hi, "the switch is where both can be used")
ASSERT(st.plan.learnCost == 100 and #st.plan.learnNames == 1 and st.plan.total == st.plan.cost + 100, "the recipe B is learned once and counted: " .. st.plan.total)
-- stages: cut at natural breaks, up to three tags (cheap, fast, profit)
ASSERT(#st.stages == 3 and st.stages[1].from == 200 and st.stages[3].to == 220, "three stages over the range")
for i, sg in ipairs(st.stages) do
  ASSERT(sg.to > sg.from and (i == 1 or sg.from == st.stages[i - 1].to), "stages are contiguous: " .. i)
  local n = 0
  for tag, id in pairs(sg.tags) do n = n + 1; ASSERT((tag == "cheap" or tag == "fast" or tag == "profit") and W[id], "a tag names a recipe of the map: " .. tag) end
  ASSERT(n <= 3, "at most three tags")
end
ASSERT(st.stages[1].tags.cheap == 9001, "stage 1: A is the cheap one")
ASSERT(st.stages[2].tags.fast == 9003 and st.stages[2].tags.cheap == 9001, "stage 2: C is the fast one (orange all along), A still the cheap one")
-- lanes: the route's recipes first
local lanes = LV.Lanes(st)
ASSERT(#lanes == 3 and lanes[1].sug and lanes[1].recipeID == 9001, "lanes: the suggested route's recipes lead")

-- ---- My route: your legs, the gaps filled again
local pick = LV.Pick()
ASSERT(not LV.HasPicks(pick) and st.mine == nil and st.compare == nil, "no picks, no My route")
LV.SetLeg(pick, 9003, 205, 215)
NS.db.settings.levelRoute = "mine"
local m = LV.Compute(true)
ASSERT(m.view == "mine" and seq(m.plan) == "9001:200-205 9003:205-215 9002:215-219 9003:219-220", "My route: the leg is kept, the gaps are filled: " .. seq(m.plan))
ASSERT(m.plan.reached and m.plan.to == 220, "and it reaches the target")
ASSERT(m.plan.steps[2].chosen and not m.plan.steps[1].chosen and not m.plan.steps[3].chosen, "only the leg is marked as picked")
ASSERT(seq(m.suggested) == "9001:200-210 9002:210-219 9003:219-220", "the suggested route is unchanged")
-- the comparison: dearer, fewer crafts, the same recipes to learn
ASSERT(m.compare.cost == m.plan.total - m.suggested.total and m.compare.cost == 2750, "cost difference: " .. m.compare.cost)
ASSERT(m.compare.crafts == m.plan.crafts - m.suggested.crafts and m.compare.crafts == -3 and m.compare.learn == 0, "crafts and recipes to learn: " .. m.compare.crafts .. " " .. m.compare.learn)
ASSERT(plain(LV.CompareText(m.compare, "suggested")) == "vs suggested: +0g27s50c, 3 crafts fewer", "the comparison text: " .. LV.CompareText(m.compare, "suggested"))
-- another leg that skips a recipe to learn
LV.SetLeg(pick, 9003, 200, 225)
m = LV.Compute(true)
ASSERT(seq(m.plan) == "9003:200-220" and m.compare.learn == -1 and plain(LV.CompareText(m.compare, "suggested")):find("1 fewer recipe to learn", 1, true), "fewer recipes to learn: " .. LV.CompareText(m.compare, "suggested"))
ASSERT(plain(LV.CompareText({ cost = 0, crafts = 0, learn = 0 }, "suggested")) == "same as suggested", "nothing differs")
-- a leg in gray: ignored, the route still reaches the target
LV.ClearLegs(pick)
LV.SetLeg(pick, 9001, 215, 220)
m = LV.Compute(true)
ASSERT(m.plan.reached and seq(m.plan) == seq(m.suggested) and m.plan.chosen == 0, "a leg where the recipe is gray is not used: " .. seq(m.plan))
-- the cost per point also follows the pick when the picked recipe is dearer: no step ends past the target
LV.ClearLegs(pick)
LV.SetLeg(pick, 9003, 218, 230)
m = LV.Compute(true)
ASSERT(m.plan.to == 220 and m.plan.steps[#m.plan.steps].to == 220, "a leg past the target is cut at it")
""")
print("\n".join(L38.eval("PRINTS").values()))
L39 = mockenv.load()
L39.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L39.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
C_Spell = { GetSpellLink = function(id) return "|cff71d5ff|Hspell:" .. id .. "|h[Craft " .. id .. "]|h|r" end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local function market(listedQ)
  local listed, tracked = {}, {}
  for out, q in pairs(listedQ) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } }; tracked[out] = true end
  NS.Market.Ingest(listed, tracked, 1000000 - 3600)
  NS.Prices.ClearCache()
end
market({ [201] = 300, [202] = 300, [203] = 300, [204] = 10, [205] = 300, [206] = 300 })

local LV, R = NS.Leveling, NS.LevelRoute
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function tip(frame) TIPLINES = {}; frame._scripts.OnEnter(frame); local t = plain(table.concat(TIPLINES, "\n")); frame._scripts.OnLeave(frame); return t end
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local pick = LV.Pick()
SlashCmdList.CRAFTRANK("level"); RunTimers()
local panel = CraftRankLevelPanel
local function tableRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, panel) end
local function setSkill(x) R.CursorSkill = function() return x end end

-- ---- the map is the default view
local st
local frame = R.Frame()
ASSERT(frame and frame:IsShown() and #tableRows() == 0, "the Leveling tab opens on the route map, not the table")
ASSERT(#R.Lanes() == 4 and #R.Steps() == 2, "four lanes and two steps")
ASSERT(plain(frame.title:GetText()) == "Suggested route 100 to 125", "title: " .. plain(frame.title:GetText()))
ASSERT(plain(frame.sum:GetText()):find("54 crafts", 1, true), "totals: " .. plain(frame.sum:GetText()))
ASSERT(not frame.cmp:GetText() or frame.cmp:GetText() == "", "no comparison line in the suggested route")
ASSERT(not frame.back:IsShown(), "no Back to suggested without picks")
-- the toggles: My route is disabled until there is a pick
local tg = panel.tg
ASSERT(tg.suggested:IsShown() and tg.suggested:IsEnabled() and tg.suggested.shown and tg.suggested.selFill:IsShown() and tg.suggested._locked, "Suggested is the route shown: it looks selected, not greyed")
ASSERT(tg.mine:IsShown() and not tg.mine:IsEnabled() and not tg.mine.shown and not tg.mine.selFill:IsShown() and tg.list:IsEnabled(), "My route has nothing yet: greyed, not selected")
TIPLINES = {}
tg.suggested._scripts.OnEnter(tg.suggested)
ASSERT(plain(table.concat(TIPLINES, "\n")):find("This is the route shown.", 1, true), "the selected toggle says so in its tooltip")
tg.suggested._scripts.OnLeave(tg.suggested)
tg.suggested:Click(); RunTimers()
ASSERT(NS.db.settings.levelRoute == nil and tg.suggested.shown, "clicking the selected toggle does nothing")
TIPLINES = {}
tg.mine._scripts.OnEnter(tg.mine)
ASSERT(plain(table.concat(TIPLINES, "\n")):find("No picks yet", 1, true), "its tooltip says why: " .. table.concat(TIPLINES, " "))
tg.mine._scripts.OnLeave(tg.mine)

-- ---- hover a bar
local alpha = R.Lane(9001)
local echo = R.Lane(9005)
ASSERT(alpha and echo and alpha.w.lo == 100 and alpha.w.hi == 106, "lane of Alpha Cloak: 100-106")
setSkill(102)
local t = tip(alpha.btn)
ASSERT(t:find("Alpha Cloak from 102", 1, true) and t:find("Covers 102-106", 1, true) and t:find("green", 1, true), "bar tooltip: the recipe, where it covers: " .. t)
ASSERT(t:find("Materials", 1, true) and t:find("vs suggested:", 1, true) and t:find("Click: use it 102-106", 1, true) and t:find("Shift-click: use it to 125", 1, true) and t:find("Right-click", 1, true), "cost, comparison and the click lines: " .. t)
setSkill(110)
t = tip(alpha.btn)
ASSERT(t:find("Usable from skill 100 to 106", 1, true) and not t:find("Click: use it", 1, true), "outside the window: only the range: " .. t)
-- hover a recipe name
t = tip(alpha.label)
ASSERT(t:find("Alpha Cloak", 1, true) and t:find("Usable", 1, true) and t:find("Materials per craft", 1, true), "name tooltip: " .. t)
-- a step
local steps = R.Steps()
t = tip(steps[1])
ASSERT(t:find("100-118: Echo Cap", 1, true) and t:find("Crafts", 1, true) and t:find("Click: show its bar", 1, true), "step tooltip: " .. t)

-- ---- click: a leg to the end of the window
setSkill(102)
alpha.btn:Click("LeftButton"); RunTimers()
local legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9001 and legs[1].from == 102 and legs[1].to == 106, "click: Alpha Cloak from 102 to the end of its window")
ASSERT(NS.db.settings.levelRoute == "mine", "My route is shown after a pick")
st = LV.Compute()
ASSERT(st.view == "mine" and seq(st.plan):find("9005:100%-102 9001:102%-106 ", 1), "the route uses the pick, the suggestion fills the rest: " .. seq(st.plan))
ASSERT(plain(frame.title:GetText()) == "My route 100 to 125", "title: " .. plain(frame.title:GetText()))
ASSERT(plain(frame.cmp:GetText()):find("^vs suggested:"), "the comparison line shows in My route: " .. tostring(frame.cmp:GetText()))
ASSERT(frame.back:IsShown(), "Back to suggested shows")
ASSERT(tg.mine:IsShown() and tg.mine:IsEnabled() and tg.mine.shown and tg.mine._locked and not tg.suggested.shown and not tg.suggested._locked and tg.suggested:IsEnabled(), "My route is the selected toggle, Suggested is not")
alpha = R.Lane(9001)
ASSERT(alpha.data.pick and R.Lane(9005).data.sug and not alpha.data.sug, "the lane knows it is a pick, and which lanes are the suggestion")
-- the toggle back to Suggested keeps the pick
tg.suggested:Click(); RunTimers()
ASSERT(NS.db.settings.levelRoute == nil and #LV.Legs(pick) == 1 and plain(frame.title:GetText()):find("^Suggested route") and plain(frame.cmp:GetText() or "") == "", "Suggested: the pick stays, the comparison is hidden")
ASSERT(tg.mine:IsEnabled(), "and My route is available now")
tg.mine:Click(); RunTimers()
ASSERT(NS.db.settings.levelRoute == "mine" and plain(frame.title:GetText()):find("^My route"), "My route again")

-- ---- adjacent steps of one recipe are one step in the lists; the bars keep an outline per leg
LV.ClearLegs(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()
setSkill(103)
R.Lane(9005).btn:Click("LeftButton"); RunTimers()
st = LV.Compute()
ASSERT(seq(st.plan) == "9005:100-103 9005:103-118 9006:118-125", "the route has a raw step per leg: " .. seq(st.plan))
local merged = LV.Merged(st.plan)
ASSERT(#merged == 2 and merged[1].recipeID == 9005 and merged[1].from == 100 and merged[1].to == 118 and merged[1].chosen and merged[2].recipeID == 9006, "merged: one Echo Cap step 100-118, marked as a pick")
ASSERT(merged[1].crafts == st.plan.steps[1].crafts + st.plan.steps[2].crafts and merged[1].cost == st.plan.steps[1].cost + st.plan.steps[2].cost, "its crafts and cost add up")
ASSERT(#R.Steps() == 2 and plain(R.Steps()[1].range:GetText()) == "100-118" and R.Steps()[1].range:GetText():find("66b3ff", 1, true) and not plain(R.Steps()[1].sub:GetText()):find("your pick", 1, true), "the step list shows one step 100-118, your pick (its range in blue, no words)")
-- the bar keeps its two outlines (gold for the suggested part, blue for the pick)
local nOut = 0
for k = 1, 4 do if R.Lane(9005).out[k][1]:IsShown() then nOut = nOut + 1 end end
ASSERT(nOut == 2, "the bar still outlines each leg: " .. nOut)
-- a step click marks every part of it on the bar
R.Steps()[1]:Click(); RunTimers()
ASSERT(R.Selected() == 1 and R.Lane(9005).sel:IsShown(), "the merged step marks its bar")
R.Steps()[1]:Click(); RunTimers()
-- Print to chat: one line for the recipe
PRINTS = {}
LV.PrintPlan(st.plan, "Testing", nil)
local chatM = plain(table.concat(PRINTS, "\n"))
local _, nEcho = chatM:gsub("Echo Cap", "")
ASSERT(nEcho == 1 and chatM:find("100-118: ~", 1, true), "Print to chat: one Echo Cap step: " .. chatM)
-- the leg's shopping list holds the whole merged step
setSkill(110)
LASTLEG = nil
local oldShow2 = NS.ShowPlanList
NS.ShowPlanList = function(row, owner) LASTLEG = row end
MENU = nil
R.Lane(9005).btn:Click("RightButton")
MenuEntry("Shopping list for this leg").cb()
NS.ShowPlanList = oldShow2
ASSERT(LASTLEG and LASTLEG.planTitle:find("100-118", 1, true) and LASTLEG.cost.parts[1].count == merged[1].c.row.cost.parts[1].count * merged[1].crafts, "the leg's shopping list covers 100-118: " .. tostring(LASTLEG and LASTLEG.planTitle))
-- the plan totals still count the raw steps
ASSERT(st.plan.crafts == merged[1].crafts + merged[2].crafts, "totals are unchanged")
LV.ClearLegs(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()

-- ---- shift-click: to the next cap (the target here)
LV.ClearLegs(pick); NS.LevelPathChanged(); RunTimers()
local shift = false
IsShiftKeyDown = function() return shift end
shift = true
setSkill(103)
R.Lane(9006).btn:Click("LeftButton"); RunTimers()
legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9006 and legs[1].from == 103 and legs[1].to == 125, "shift-click: to the next cap, here the target 125: " .. (legs[1] and legs[1].to or "nil"))
shift = false
-- a click stops at the next leg of yours
setSkill(100)
R.Lane(9002).btn:Click("LeftButton"); RunTimers()
legs = LV.Legs(pick)
ASSERT(#legs == 2 and legs[1].recipe == 9002 and legs[1].from == 100 and legs[1].to == 103 and legs[2].recipe == 9006, "click: stops where the next leg starts: " .. #legs)

-- ---- right-click: the menu, remove a leg
setSkill(101)
MENU = nil
R.Lane(9002).btn:Click("RightButton")
ASSERT(MENU and MenuEntry("Remove this leg (100-103)") and MenuEntry("Shopping list for this leg") and MenuEntry("Never use Bravo Belt"), "bar menu: remove the leg, its shopping list, never use")
ASSERT(not MenuEntry("Alternatives"), "no alternatives submenu any more")
local before = #PRINTS
LASTLEG = nil
local oldShow = NS.ShowPlanList
NS.ShowPlanList = function(row, owner) LASTLEG = row end
MenuEntry("Shopping list for this leg").cb()
local legStep = LV.Compute().plan.steps[1]
ASSERT(legStep.recipeID == 9002 and LASTLEG and LASTLEG.plan and #LASTLEG.cost.parts == #legStep.c.row.cost.parts and LASTLEG.cost.parts[1].count == legStep.c.row.cost.parts[1].count * legStep.crafts and LASTLEG.planTitle:find("100-103", 1, true), "the leg's shopping list holds that step only: " .. tostring(LASTLEG and LASTLEG.planTitle))
MenuEntry("Remove this leg (100-103)").cb(); RunTimers()
legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9006, "Remove this leg drops it, the other stays")
-- on a window outside any leg: no Remove
setSkill(101)
MENU = nil
R.Lane(9002).btn:Click("RightButton")
ASSERT(MENU and not MenuEntry("Remove this leg (100-103)") and MenuEntry("Never use Bravo Belt"), "no leg here: nothing to remove")

-- ---- the shopping list and Print to chat follow the route shown
st = LV.Compute()
ASSERT(st.view == "mine" and st.plan.steps[#st.plan.steps].recipeID == 9006, "My route ends with the pick")
LASTLEG = nil
frame.list:Click(); RunTimers()
local want = 0
for _, s2 in ipairs(st.plan.steps) do want = want + #s2.c.row.cost.parts end
ASSERT(LASTLEG and LASTLEG.plan and #LASTLEG.cost.parts == want and LASTLEG.planTitle:find("(my route)", 1, true), "Shopping list: the route shown (My route): " .. tostring(LASTLEG and LASTLEG.planTitle))
PRINTS = {}
frame.print:Click(); RunTimers()
ASSERT(plain(table.concat(PRINTS, "\n")):find("Foxtrot Robe", 1, true), "Print to chat names the picked recipe: " .. table.concat(PRINTS, " "))
NS.ShowPlanList = oldShow

-- ---- a step highlights its bar
steps = R.Steps()
steps[1]:Click(); RunTimers()
ASSERT(R.Selected() == 1, "a step click marks the step")
steps[1]:Click(); RunTimers()
ASSERT(R.Selected() == nil, "and a second click clears it")
-- right-click on a step: the same menu, no alternatives
MENU = nil
R.Steps()[1]:Click("RightButton")
ASSERT(MENU and MenuEntry("Shopping list for this leg"), "step menu: the leg actions")

-- ---- never use drops the leg
MenuEntry("Never use " .. NS.RecipeName(R.Steps()[1].step.c.recipe)).cb(); RunTimers()
ASSERT(next(select(2, LV.Legs(pick))) ~= nil, "never use excludes the recipe")
LV.Reset(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()

-- ---- back to suggested
setSkill(102)
alpha = R.Lane(9001)
alpha.btn:Click("LeftButton"); RunTimers()
ASSERT(LV.HasPicks(pick) and frame.back:IsShown(), "a pick is there")
frame.back:Click(); RunTimers()
ASSERT(not LV.HasPicks(pick) and NS.db.settings.levelRoute == nil and not frame.back:IsShown() and plain(frame.title:GetText()):find("^Suggested"), "Back to suggested clears the picks and shows the suggestion")

-- ---- the List toggle keeps the old table
tg.list:Click(); RunTimers()
ASSERT(NS.db.settings.levelView == "list" and not frame:IsShown() and #tableRows() >= 4, "List: the sortable table is back, the map is hidden")
ASSERT(tg.list:GetText() == "Route map", "and the toggle offers the map")
tg.list:Click(); RunTimers()
ASSERT(NS.db.settings.levelView == nil and frame:IsShown() and #tableRows() == 0, "Route map: back on the map")

-- ---- declutter round: what the map no longer says
ASSERT(frame.hint and frame.hint:GetText():find("Click a bar", 1, true), "one grey line under the legend says how to pick your own route")
for _, ln in ipairs(R.Lanes()) do
  ASSERT(not plain(ln.sub:GetText()):find("learn", 1, true) and plain(ln.sub:GetText()):find("/craft", 1, true), "lane sub line: the cost per craft only: " .. plain(ln.sub:GetText()))
end
-- the Shift-click line is left out when it would do the same as a click
for _, ln in ipairs(R.Lanes()) do
  local x = ln.w.lo
  local info = LV.LegInfo(LV.Compute(), ln.w, x, false)
  setSkill(x)
  local t2 = tip(ln.btn)
  if info and LV.NextCap(x, LV.Compute().target) == info.to then
    ASSERT(t2:find("Click: use it", 1, true) and not t2:find("Shift-click", 1, true), "no Shift-click line that repeats the click: " .. t2)
  end
  ASSERT(not t2:find(" per craft", 1, true), "no reagent list in the bar tooltip (the shopping list has it): " .. t2)
end
-- the status line: no count of crafts, no estimated colours on the map
local status = ""
for _, f in ipairs(FindAll(function(f) return f.GetText and f:IsShown() end, NS.UI.Frame())) do status = status .. " " .. plain(f:GetText() or "") end
ASSERT(not status:find("give skill-ups", 1, true) and not status:find("estimated colours", 1, true), "status line without the craft count and the estimate note on the map")

-- ---- bug: legs the skill has passed counted as picks for ever
LV.Reset(pick)
LV.SetLeg(pick, 9002, 80, 95)
LV.SetLeg(pick, 9001, 90, 104)
legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9001 and legs[1].from == 100 and legs[1].to == 104, "a leg below the skill is dropped, one across it starts at the skill: " .. #legs)
LV.Reset(pick)
LV.SetLeg(pick, 9002, 80, 95)
ASSERT(not LV.HasPicks(pick), "only passed legs: no picks, so no My route and no Back to suggested")
LV.Reset(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()

-- ---- bug: a recipe used again after a Train step asked to be learned a second time
do
  local c = { learned = false, recipeID = 1, row = { cost = { parts = {} }, net = 0, yield = 1 } }
  local plan = { steps = { { c = c, recipeID = 1, from = 140, to = 150, crafts = 2 }, { train = true, from = 150, to = 150 },
                           { c = c, recipeID = 1, from = 150, to = 154, crafts = 3 } }, learnRows = { c.row } }
  ASSERT(#LV.LegRow(plan, plan.steps[1], "a").learnRows == 1 and #LV.LegRow(plan, plan.steps[3], "b").learnRows == 0,
    "a leg's shopping list has the recipe to learn only on its first step")
end

-- ---- bug: a selected step stayed marked after the route changed under it
R.Steps()[1]:Click(); RunTimers()
ASSERT(R.Selected() == 1, "a step is selected")
NS.LevelRefresh(); RunTimers()
ASSERT(R.Selected() == 1, "a refresh that builds the same route keeps it")
local oldTarget = NS.db.settings.levelTarget
NS.db.settings.levelTarget = 112; NS.LevelPathChanged(); RunTimers()
ASSERT(R.Selected() == nil, "another target: the old selection is dropped")
NS.db.settings.levelTarget = oldTarget; NS.LevelPathChanged(); RunTimers()

-- ---- bug: the List toggle flipped the setting with nothing changing when there was no map to draw
local origCompute = LV.Compute
LV.Compute = function(...) local s2 = origCompute(...); s2.windows = {}; return s2 end
NS.LevelPathChanged(); RunTimers()
ASSERT(tg.list:IsShown() and not tg.list:IsEnabled() and tg.list.reason and tg.list:GetText() == "List", "no map to draw: the List toggle is off and says why")
tg.list:Click(); RunTimers()
ASSERT(NS.db.settings.levelView == nil, "and a click changes nothing")
LV.Compute = origCompute
NS.LevelPathChanged(); RunTimers()
ASSERT(tg.list:IsEnabled() and tg.list.reason == nil and frame:IsShown(), "with the map back the toggle works again")
""")
print("\n".join(L39.eval("PRINTS").values()))
print("ok: leveling route map")

