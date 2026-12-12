# ---- Leveling past the cap: training steps, quest and book ranks, faction rules, faction-only recipes
print("=== leveling: target past the cap, training, faction")
L28 = mockenv.load()
L28.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L28.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 140, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
C_Spell = { GetSpellLink = function(id) return "|cff71d5ff|Hspell:" .. id .. "|h[Craft " .. id .. "]|h|r" end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
-- every craft stays orange far beyond the cap, so the plan runs to the target
for id = 9001, 9006 do NS.recipeDB.skill[id] = { 400, 410, 420 } end
local TR, LV, TD = NS.Training, NS.Leveling, NS.trainDB
-- synthetic ranks and NPCs for the test profession (the real data is checked below)
TD.npcs[9101] = { "Hort Smith", "H", 11, 50, 50 }
TD.npcs[9102] = { "Alli Smith", "A", 12, 40, 40 }
TD.npcs[9103] = { "Alli Books", "A", 12, 42, 42 }
TD.npcs[9104] = { "Hort Questgiver", "H", 11, 60, 60 }
TD.npcs[9105] = { "Alli Questgiver", "A", 12, 60, 60 }
TD.ranks[999] = {
  [3] = { spell = 99003, skill = 125, level = 20, cost = 4500, trainers = { 9101, 9102 }, books = {}, quests = {} },
  [4] = { spell = 99004, skill = 200, level = 35, cost = 0, trainers = {}, books = { { 9500, 100000, { 9103 } } }, quests = {} },
}
TD.ranks[998] = { [3] = { spell = 99503, skill = 125, level = 0, cost = 0, trainers = {}, books = {}, quests = { 9801, 9802 } } }
TD.quests[9801] = { "Horde Artisan Quest", 30, "H", { 9104 }, nil }
TD.quests[9802] = { "Alli Artisan Quest", 30, "A", { 9105 }, nil }
NS.RefreshProfessions(); RunTimers()

-- the ranks and the cap
ASSERT(TR.AbsMax(150) == 300 and TR.AbsMax(75) == 300 and TR.RankName(3) == "Expert" and select(2, TR.NextRank(150)) == 225 and TR.NextRank(150) == 3, "ranks: next after 150 is Expert, cap 225")
ASSERT(TR.NextRank(300) == nil, "nothing above 300")
NS.db.settings.levelTarget = 260
ASSERT(LV.Target(LV.Pick()) == 260 and LV.AbsMax(LV.Pick()) == 300, "a target above the current maximum (150) is kept up to 300")

local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function trainsOf(plan) local t = {} for _, st in ipairs(plan.steps) do if st.train then t[#t + 1] = st end end return t end

-- Alliance: Expert from the Alliance trainer, Artisan from a book
FACTION = "Alliance"
local st = LV.Compute()
local plan = st.plan
ASSERT(plan and plan.from == 140 and plan.to == 260 and plan.reached, "the plan runs through both caps: " .. tostring(plan and plan.to))
local tr = trainsOf(plan)
ASSERT(#tr == 2 and #plan.trains == 2 and tr[1].rank == 3 and tr[1].from == 150 and tr[2].rank == 4 and tr[2].from == 225, "a Train step at each cap (150, 225)")
ASSERT(plan.steps[1].recipeID and plan.steps[1].to == 150 and plan.steps[2] == tr[1] and plan.steps[3].recipeID and plan.steps[3].from == 150, "crafts, Train, crafts again")
ASSERT(tr[1].info.how == "trainer" and #tr[1].info.npcs == 1 and tr[1].info.npcs[1] == 9102 and tr[1].info.cost == 4500 and tr[1].info.skill == 125 and tr[1].info.level == 20, "Expert: the Alliance trainer only, cost, skill and level")
ASSERT(tr[2].info.how == "book" and tr[2].info.book.itemID == 9500 and tr[2].info.cost == 100000 and tr[2].info.npcs[1] == 9103, "Artisan: a book from an Alliance seller")
ASSERT(plan.trainCost == 104500 and plan.net == plan.gold - plan.learnCost - plan.trainCost, "the training is part of the cost: " .. plan.trainCost)
ASSERT(plan.craftSteps == #plan.steps - 2, "craft steps exclude the training steps")
local txt = plain(LV.StepText(tr[1]))
ASSERT(txt:find("At 150: train Expert", 1, true) and txt:find("0g45s00c", 1, true) and txt:find("Alli Smith", 1, true) and not txt:find("level 20", 1, true) and not txt:find("Hort", 1, true), "step text: rank, cost, the Alliance trainer: " .. txt)
ASSERT(plain(LV.StepText(tr[2])):find("book", 1, true) and plain(LV.StepText(tr[2])):find("Alli Books", 1, true), "the book step names the seller")
ASSERT(not tr[1].levelShort, "level 60 is enough for level 20")
PLAYER_LEVEL = 10; NS.Leveling.Forget()
tr = trainsOf(LV.Compute().plan)
ASSERT(tr[1].levelShort == 20 and tr[2].levelShort == 35, "a low character level is flagged on the step")
PLAYER_LEVEL = 60; NS.Leveling.Forget()

-- the plan as a shopping row and in chat skips the training steps
local prow = LV.PlanRow(LV.Compute().plan, "Plan")
ASSERT(prow and prow.plan, "the plan row builds with training steps in it")
local before = #PRINTS
LV.PrintPlan(LV.Compute().plan, "Plan", LV.Compute().cands)
local chat = plain(table.concat(PRINTS, "\n", before + 1))
ASSERT(chat:find("Expert", 1, true) and chat:find("Artisan", 1, true), "chat plan mentions the training: " .. chat)

-- the pin: the Alliance trainer's map spot
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
ASSERT(TR.PinRank(tr[1].info) == true and LASTPIN and LASTPIN.map == 12 and math.abs(LASTPIN.x - 0.40) < 0.001, "PinRank pins the trainer of your faction")
-- through the tab: the step button (list view, the old table)
NS.db.settings.levelView = "list"
SlashCmdList.CRAFTRANK(""); RunTimers()
CraftRankFrameTab3:Click(); RunTimers()
local btns = FindAll(function(f) return f.step ~= nil and f.step.train and f:IsShown() end, CraftRankLevelPanel)
ASSERT(#btns == 2, "two training buttons in the plan list: " .. #btns)
LASTPIN = nil
btns[1]:Click()
ASSERT(LASTPIN and LASTPIN.map == 12, "clicking the Train step pins the NPC")
btns[1]._scripts.OnEnter(btns[1])
local tip = plain(table.concat(TIPLINES, "\n"))
ASSERT(tip:find("Train Expert at skill 150", 1, true) and tip:find("level 20", 1, true) and tip:find("skill 125", 1, true) and tip:find("Alli Smith", 1, true) and tip:find("Click: pin it", 1, true), "its tooltip: " .. tip)
btns[1]._scripts.OnLeave(btns[1])
ASSERT(FindByText(CraftRankLevelPanel, "train Expert") ~= nil, "the step shows in the plan list")
local box = FindAll(function(f) return f._kind == "EditBox" and f:IsShown() end, CraftRankLevelPanel)[1]
ASSERT(box and box:GetText() == "260", "the target box shows 260, not the current cap")
box:SetText("200"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelTarget == 200 and #trainsOf(LV.Compute().plan) == 1, "a target of 200 needs one Train step")
box:SetText("149"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(#trainsOf(LV.Compute().plan) == 0 and LV.Compute().plan.trainCost == 0, "a target under the cap needs none")
NS.db.settings.levelTarget = 260
-- the route map shows the same Train steps, and the click on one pins the trainer
NS.db.settings.levelView = nil
NS.RefreshUI(true); RunTimers()
local RT = NS.LevelRoute
local mapTrains = {}
for _, b in ipairs(RT.Steps()) do if b.step and b.step.train then mapTrains[#mapTrains + 1] = b end end
ASSERT(RT.Frame():IsShown() and #mapTrains == 2, "the map lists both Train steps: " .. #mapTrains)
ASSERT(plain(mapTrains[1].main:GetText()):find("Train Expert", 1, true), "a Train step says what to train: " .. plain(mapTrains[1].main:GetText()))
LASTPIN = nil
mapTrains[1]:Click()
ASSERT(LASTPIN and LASTPIN.map == 12, "clicking a Train step on the map pins the trainer")
mapTrains[1]._scripts.OnEnter(mapTrains[1])
ASSERT(plain(table.concat(TIPLINES, "\n")):find("Train Expert at skill 150", 1, true), "its tooltip names the cap")
mapTrains[1]._scripts.OnLeave(mapTrains[1])
NS.db.settings.levelView = "list"
NS.RefreshUI(true); RunTimers()

-- Horde: the Horde trainer, no Alliance book seller
FACTION = "Horde"; LV.Forget()
plan = LV.Compute().plan
tr = trainsOf(plan)
ASSERT(tr[1].info.how == "trainer" and tr[1].info.npcs[1] == 9101 and #tr[1].info.npcs == 1, "Horde: the Horde trainer")
ASSERT(tr[2].info.how == nil and tr[2].info.blocked == "Alliance" and #(tr[2].info.where or {}) == 0, "Horde: the only book seller is Alliance, so no NPC at all")
txt = plain(LV.StepText(tr[2]))
ASSERT(not txt:find("Alli Books", 1, true) and txt:find("none for your faction", 1, true), "and the step says so: " .. txt)
LASTPIN = nil
before = #PRINTS
ASSERT(TR.PinRank(tr[2].info) == false and LASTPIN == nil, "nothing is pinned for a step with no usable NPC")
ASSERT(plain(table.concat(PRINTS, "\n", before + 1)):find("none for your faction", 1, true), "it tells why")
ASSERT(plan.reached, "the plan still continues after the step")
-- quest ranks: the quest giver of the right faction
local qi = TR.RankInfo(998, 3)
ASSERT(qi.how == "quest" and qi.quest.title == "Horde Artisan Quest" and qi.npcs[1] == 9104 and #qi.where == 1, "Horde: the Horde quest")
FACTION = "Alliance"
qi = TR.RankInfo(998, 3)
ASSERT(qi.how == "quest" and qi.quest.title == "Alli Artisan Quest" and qi.npcs[1] == 9105, "Alliance: the Alliance quest")
ASSERT(plain(TR.SourceText(qi)):find("Alli Questgiver", 1, true) and plain(TR.SourceText(qi)):find("Alli Artisan Quest", 1, true), "the quest text names the quest and its giver: " .. plain(TR.SourceText(qi)))
LASTPIN = nil
ASSERT(TR.PinRank(qi) and LASTPIN.map == 12, "the quest giver is pinned")
TD.quests[9802] = nil
qi = TR.RankInfo(998, 3)
ASSERT(qi.how == nil and qi.blocked == "Horde", "only the Horde quest left: blocked for an Alliance character")

-- recipes taught by quest: the giver, pinned
TD.recipeQuest[9005] = { 9802 }
TD.quests[9802] = { "Alli Artisan Quest", 30, "A", { 9105 }, nil }
local qs = TR.RecipeQuests(9005)
ASSERT(#qs == 1 and qs[1].title == "Alli Artisan Quest" and qs[1].npcs[1] == 9105, "RecipeQuests: the quest and its giver")
LASTPIN = nil
ASSERT(TR.PinQuest(qs[1]) and LASTPIN.map == 12, "PinQuest pins the giver")
FACTION = "Horde"
ASSERT(#TR.RecipeQuests(9005) == 0 and select(2, TR.RecipeQuests(9005)) == "Alliance", "an Alliance-only quest is not offered to the Horde")
TD.recipeQuest[9005] = nil

-- faction-only recipes: 9004 can only be learned from a Horde trainer
FACTION = "Alliance"
TD.craft[9004] = { 500, 70, 9101 }
NS.recipeDB.trainer[9004] = nil
NS.ClearFactionCache()
ASSERT(NS.RecipeFactionOnly(9004) == "Horde", "an Alliance character: the Horde-only recipe is flagged")
ASSERT(NS.RecipeFactionOnly(9001) == nil and NS.RecipeFactionOnly(9006) == nil, "other recipes are not")
LV.Forget()
local found
for _, c in ipairs(LV.Compute().cands) do if c.recipeID == 9004 then found = c end end
ASSERT(found and found.factionOnly == "Horde" and not found.learned and found.learnCost == nil, "the candidate is flagged and cannot be learned")
local rows = LV.Compute().rows
ASSERT(rows[#rows].recipeID == 9004, "it is ranked last: " .. tostring(rows[#rows].recipeID))
NS.RefreshUI(); RunTimers()
local lrows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
lrows[6]._scripts.OnEnter(lrows[6])
local htip = table.concat(TIPLINES, "\n")
lrows[6]._scripts.OnLeave(lrows[6])
ASSERT(#lrows == 6 and lrows[6].data.recipeID == 9004 and htip:find("Horde only", 1, true), "the Leveling row tooltip says Horde only: " .. #lrows .. " " .. htip)
for _, s2 in ipairs(LV.Compute().plan.steps) do ASSERT(s2.train or s2.recipeID ~= 9004, "and the plan never uses it") end
FACTION = "Horde"
ASSERT(NS.RecipeFactionOnly(9004) == nil, "a Horde character can learn it")
FACTION = "Alliance"

-- "Learn first" in the shopping list: a quest recipe names the quest and pins its giver; a faction-only one says so
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
TD.craft[9004] = nil; TD.recipeQuest[9004] = { 9802 }; NS.ClearFactionCache()
local row4 = rowFor(9004)
ASSERT(row4 and row4.learned == false, "the unlearned quest recipe is in the Crafts list")
local acq = NS.RecipeAcquire(9004, row4.recipe)
ASSERT(acq.quest and acq.quest.title == "Alli Artisan Quest" and acq.best == nil and acq.otherFaction == nil, "RecipeAcquire: a quest, no price")
local learn = NS.ShoppingList(row4, 1).groups[1].items[1]
ASSERT(learn.kind == "quest" and learn.pin and learn.pin.npcID == 9105, "Learn first: the quest, with its giver to pin")
NS.ShowShoppingList(row4, CraftRankFrame)
local qline
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.learn ~= nil and f:IsShown() end, CraftRankShopFrame)) do qline = l end
ASSERT(qline and plain(qline.cells.item:GetText()):find("(quest)", 1, true) and qline.pinTarget and qline.pinTarget.npcID == 9105, "the shopping list line says quest and pins the giver: " .. (qline and plain(qline.cells.item:GetText()) or "nil"))
qline._scripts.OnEnter(qline)
local qtip = table.concat(TIPLINES, "\n")
qline._scripts.OnLeave(qline)
ASSERT(qtip:find("Alli Artisan Quest", 1, true) and qtip:find("Click: pin", 1, true), "the tooltip names the quest and what a click does: " .. qtip)
LASTPIN = nil
qline:Click()
ASSERT(LASTPIN and LASTPIN.map == 12, "a click pins the quest giver")
TD.recipeQuest[9004] = nil; TD.craft[9004] = { 500, 70, 9101 }; NS.ClearFactionCache()
local l2 = NS.ShoppingList(row4, 1).groups[1].items[1]
ASSERT(l2.otherFaction == "Horde" and l2.kind == "unknown" and l2.pin == nil, "a Horde-only recipe: marked, nothing to pin")
NS.ShowShoppingList(row4, CraftRankFrame)
qline = nil
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.learn ~= nil and f:IsShown() end, CraftRankShopFrame)) do qline = l end
ASSERT(qline and plain(qline.cells.item:GetText()):find("Horde only", 1, true) and not qline.pinTarget, "its line says Horde only")
before = #PRINTS
qline:Click()
ASSERT(plain(table.concat(PRINTS, "\n", before + 1)):find("Horde only", 1, true), "a click explains")
""")
print("\n".join(L28.eval("PRINTS").values()))

