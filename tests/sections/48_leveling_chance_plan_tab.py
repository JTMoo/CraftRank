# ---- round 12: Leveling (chance, thresholds, plan, tab)
print("=== round 12: leveling")
L26 = mockenv.load()
L26.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L26.execute(r'''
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
local LV = NS.Leveling

-- the bundled data (Data/SkillColors.lua): exact edges from the game table SkillLineAbility (green = floor of the middle,
-- edges in order, equal allowed: some crafts go from orange straight to gray), ranges only for crafts the table lacks
local nS, bad, full, nBundled, covered = 0, 0, 0, 0, 0
for id, t in pairs(NS.recipeDB.skill) do
  nS = nS + 1
  local y, g, t3 = t[1] or 0, t[2] or 0, t[3] or 0
  if (y > 0 and g > 0 and y > g) or (g > 0 and t3 > 0 and g > t3) or (y > 0 and t3 > 0 and y > t3) then bad = bad + 1 end
  if y > 0 and g > 0 and t3 > 0 then
    full = full + 1
    if g ~= math.floor((y + t3) / 2) then bad = bad + 1 end
  end
end
for id in pairs(NS.recipeDB.all) do
  if id < 9000 or id > 9999 then
    nBundled = nBundled + 1
    local t = NS.recipeDB.skill[id]
    if t and t[1] > 0 and t[2] > 0 and t[3] > 0 then covered = covered + 1 end
  end
end
local nB, badB = 0, 0
for id, b in pairs(NS.recipeDB.bounds) do
  nB = nB + 1
  for i = 1, 3 do local l, h = b[2 * i - 1], b[2 * i]; if l > 0 and h > 0 and l >= h then badB = badB + 1 end end
end
ASSERT(nS >= 2500 and full >= 2500 and bad == 0 and badB == 0 and covered >= nBundled - 10 and NS.recipeDB.skillBuild == "1.60.1.71346",
  "Data/SkillColors.lua: " .. nS .. " crafts with edges (" .. full .. " all three), " .. covered .. " of " .. nBundled .. " bundled crafts exact, " .. nB .. " with ranges, all consistent")
-- Spiced Wolf Meat, only ever seen gray at 300 by players, has its real edges now
local wolf = NS.SkillColors(2539)
ASSERT(wolf and wolf.yellow == 50 and wolf.green == 70 and wolf.gray == 90 and wolf.quality == "data", "Spiced Wolf Meat from the game table: " .. (wolf and wolf.yellow .. "/" .. wolf.green .. "/" .. wolf.gray or "nil"))
-- equal edges stay equal: Smelt Steel is orange below 165 and gray from 165
local steel = NS.SkillColors(3569)
ASSERT(steel and steel.yellow == 165 and steel.green == 165 and steel.gray == 165 and NS.SkillChance(steel, 164) == 1 and NS.SkillChance(steel, 165) == 0,
  "orange straight to gray: " .. (steel and steel.yellow .. "/" .. steel.green .. "/" .. steel.gray or "nil"))
-- thresholds: data, partial, estimate, scanned corrections, unknown
local c = NS.SkillColors(9001)
ASSERT(c.yellow == 90 and c.green == 100 and c.gray == 110 and c.quality == "data" and c.learn == 50, "all three thresholds from the data")
NS.recipeDB.all[9910] = { 999, 201, 1, 1, 60, "Partial", { 1, 1 } }
NS.recipeDB.skill[9910] = { 0, 115, 0 }
c = NS.SkillColors(9910)
ASSERT(c.green == 115 and c.quality == "partial" and c.yellow < c.green and c.gray > c.green, "partial data: the missing edges are worked out around the known one")
NS.recipeDB.all[9911] = { 999, 201, 1, 1, 60, "Estimated", { 1, 1 } }
c = NS.SkillColors(9911)
ASSERT(c.yellow == 90 and c.green == 105 and c.gray == 120 and c.quality == "estimate", "no data: yellow +30, green +45, gray +60 above the learn skill")
NS.recipeDB.all[9912] = { 999, 201, 1, 1, -60, "Estimated learn", { 1, 1 } }
c = NS.SkillColors(9912)
ASSERT(c.gray == 120 and c.quality == "estimate", "a negative (estimated) learn skill is used as its absolute value")
c = NS.SkillColors(9911, { diff = 3, diffSkill = 95 })
ASSERT(c.gray == 95 and c.corrected and c.yellow < c.green and c.green < c.gray, "a gray scan below the estimated gray pulls gray down")
c = NS.SkillColors(9911, { diff = 0, diffSkill = 100 })
ASSERT(c.yellow == 101 and c.corrected, "an orange scan above the estimated yellow pushes yellow up")
c = NS.SkillColors(9911, { diff = 1, diffSkill = 85 })
ASSERT(c.yellow == 85 and c.corrected, "a yellow scan below yellow pulls it down")
c = NS.SkillColors(9911, { diff = 2, diffSkill = 100 })
ASSERT(c.green == 100 and c.corrected, "a green scan below green pulls it down")
c = NS.SkillColors(9999, { diff = 1, diffSkill = 100 })
ASSERT(c and c.yellow <= 100 and c.green > 100 and c.green - c.yellow == 15 and c.gray - c.green == 15 and c.quality == "partial", "one scanned point alone: thresholds 15 apart around it")
ASSERT(NS.SkillColors(9999) == nil and NS.SkillColors(9999, {}) == nil, "nothing known: no colours")
c = NS.SkillColors(9001, { diff = 1, diffSkill = 100 })
ASSERT(c.yellow == 90 and c.green == 101 and c.gray == 110, "data that already agrees with the scan is kept (green moved above the scan point only)")

-- 0.25.2: ranges from player sightings, the account's own colour memory
NS.recipeDB.all[9913] = { 999, 201, 1, 1, 60, "Seen at 300 only", { 1, 1 } }
NS.recipeDB.bounds[9913] = { 0, 300, 0, 300, 0, 300 }
c = NS.SkillColors(9913)
ASSERT(c.yellow == 90 and c.green == 105 and c.gray == 120 and c.quality == "partial", "an upper bound far away (only seen at 300) leaves the usual shape: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
NS.recipeDB.all[9914] = { 999, 201, 1, 1, 60, "Green range", { 1, 1 } }
NS.recipeDB.bounds[9914] = { 0, 0, 80, 95, 0, 0 }
c = NS.SkillColors(9914)
ASSERT(c.green == 95 and c.yellow == 80 and c.gray == 110, "a green range 81..95 moves the whole shape down to fit it: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
NS.db.colorSeen = {}
ASSERT(NS.NoteColor(9911, 1, 84) and NS.NoteColor(9911, 2, 99), "sightings narrow the ranges")
ASSERT(not NS.NoteColor(9911, 2, 99), "the same sighting again narrows nothing and says so")
c = NS.SkillColors(9911)
ASSERT(c.yellow <= 84 and c.green > 84 and c.green <= 99 and c.corrected, "own sightings: yellow at or below 84, green in 85..99: " .. c.yellow .. "/" .. c.green)
NS.NoteColor(9911, 1, 98)
c = NS.SkillColors(9911)
ASSERT(c.green == 99, "yellow at 98 and green at 99: the green edge is exact")
NS.NoteColor(9001, 2, 95)
c = NS.SkillColors(9001)
ASSERT(c.green <= 95 and c.yellow <= 95 and c.corrected, "where the bundled data (green 100) disagrees with what we saw (green at 95), ours wins: " .. c.green)
ASSERT(not NS.NoteColor(9001, 7, 95) and not NS.NoteColor(9001, 2, nil) and not NS.NoteColor("x", 1, 5), "bad sightings are ignored")
NS.db.colorSeen = { [9911] = "broken", [9912] = { "a" } }
ASSERT(NS.SkillColors(9911) and NS.SkillColors(9912), "damaged colour memory is ignored")
NS.db.colorSeen = {}
c = NS.SkillColors(9911, { diff = 2, diffSkill = 90, learned = false })
ASSERT(c.green == 105, "the colour of an unlearned recipe is not trusted")

-- chance
local col = { yellow = 90, green = 100, gray = 110 }
local p, name = NS.SkillChance(col, 89); ASSERT(p == 1 and name == "orange", "below yellow: orange, always")
p, name = NS.SkillChance(col, 90); ASSERT(p == 1 and name == "yellow", "at yellow the chance is still 1")
p, name = NS.SkillChance(col, 95); ASSERT(math.abs(p - 0.75) < 1e-9 and name == "yellow", "yellow: (gray - skill) / (gray - yellow)")
p, name = NS.SkillChance(col, 100); ASSERT(math.abs(p - 0.5) < 1e-9 and name == "green", "green: same line")
p, name = NS.SkillChance(col, 109); ASSERT(math.abs(p - 0.05) < 1e-9 and name == "green", "just under gray")
p, name = NS.SkillChance(col, 110); ASSERT(p == 0 and name == "gray", "gray: never")
p, name = NS.SkillChance(nil, 50); ASSERT(p == 0 and name == "gray", "no colours: no chance")

-- the tab state: ranking by gold per point, volume groups, learn cost
local st = LV.Compute()
ASSERT(st.pick.id == NS.CharKey() .. "#999" and st.skill == 100 and st.target == 125, "profession picked, target = skill + 25")
local function order(rows) local o = {} for _, d in ipairs(rows) do o[#o + 1] = d.recipeID end return table.concat(o, ",") end
ASSERT(order(st.rows) == "9006,9002,9001,9005,9004", "rows: orange band first (best net inside it), then yellow and green, no-way-to-learn last: " .. order(st.rows))
ASSERT(not st.rows[1].learned and st.rows[1].c.learnCost == 5000 and st.rows[3].learned, "Foxtrot is not learned: trainer cost 5000")
ASSERT(st.rows[5].group == 4 and st.rows[5].c.learnCost == nil, "an unlearned craft with no way to learn it is last, group 4")
ASSERT(st.rows[4].perCraft == 375 and math.abs(st.rows[4].perPoint - 450) < 1e-6 and math.abs(st.rows[4].chance - 25 / 30) < 1e-9 and math.abs(st.rows[4].crafts - 1.2) < 1e-9 and st.rows[4].band == 2, "Echo: 475 - 100 net, chance 25/30")
ASSERT(st.stats.nodata == 0 and st.rows[3].color == "green" and st.rows[1].color == "orange", "colours at skill 100")
ASSERT(order(LV.Rows(st.cands, 100, true)) == "9002,9001,9005", "learned recipes only: Foxtrot and Delta drop out")
ASSERT(order(LV.Rows(st.cands, 55, false)) == "9001,9005,9003,9002", "at skill 55 the unlearned crafts that need 60 and 70 are not usable yet, learned ones are")

-- plan: the cheapest route over all skill points (dynamic programming), not one point at a time
local plan = st.plan
ASSERT(plan.from == 100 and plan.to == 125 and plan.reached and not plan.over, "plan reaches the target")
local steps = {}
for _, s in ipairs(plan.steps) do steps[#steps + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end
ASSERT(table.concat(steps, " ") == "9005:100-118 9006:118-125", "steps merge consecutive points of one recipe: " .. table.concat(steps, " "))
ASSERT(plan.learnCost == 5000 and #plan.learnRows == 1 and plan.learnNames[1].name == "Foxtrot Robe" and plan.learnNames[1].cost == 5000, "one recipe to learn, with its cost")
local crafts, gold = 0, 0
for _, s in ipairs(plan.steps) do crafts = crafts + s.crafts; gold = gold + s.gold end
ASSERT(plan.crafts == crafts and plan.gold == gold and plan.net == gold - 5000, "plan totals add up")
ASSERT(plan.total == plan.cost + 5000, "total = materials and recipes")
ASSERT(plan.steps[1].crafts == 37 and plan.crafts == 54, "Echo Cap is yellow from 95 (about 1.2 crafts per point) and still cheaper than the orange Bravo Belt: " .. plan.crafts)
ASSERT(LV.StepText(plan.steps[1]):match("^100%-118: ~37x Echo Cap, %+") ~= nil, "step text: skill range, crafts, recipe, gold: " .. LV.StepText(plan.steps[1]))

-- plan rules on hand-made candidates (every craft costs 20 in materials unless said otherwise)
local function cand(id, listed, per, colors, learned, cost, mat)
  mat = mat or 20
  return { recipeID = id, row = { itemID = id, recipe = { name = "R" .. id }, cost = { parts = { { itemID = 1, count = 2, unit = 10, source = "AH" } }, total = mat }, costTotal = mat, net = per + mat, yield = 1, profit = per },
           recipe = { name = "R" .. id }, itemID = id, colors = colors, learned = learned, perCraft = per, listed = listed, yield = 1, matCost = mat,
           learnCost = cost, acq = cost and { best = { kind = "trainer" }, cost = cost } or nil }
end
local flat = { yellow = 200, green = 210, gray = 220, learn = 1 } -- orange up to 200: chance 1
NS.db.settings.minListed = 100
local list = { cand(1, 40, 100, flat, true), cand(2, 120, 10, flat, true), cand(3, nil, 50, flat, true) }
local rows = LV.Rows(list, 100, false)
ASSERT(order(rows) == "2,3,1", "volume groups still order the table: listed >= Min listed first, unknown next, thin last (even when they earn more)")
local pl = LV.Plan(list, 100, 110, true)
ASSERT(pl.reached and pl.crafts == 10 and not pl.over, "equal materials: any of them, no cap reached")
-- cap: at most half of what is listed (20 of 40, 60 of 120), the third has no listing data and no cap
pl = LV.Plan(list, 100, 170, true)
local use = {}
for _, s in ipairs(pl.steps) do use[s.recipeID] = (use[s.recipeID] or 0) + s.crafts end
ASSERT((use[1] or 0) <= 20 and (use[2] or 0) <= 60 and pl.reached and not pl.over, "no recipe is planned for more than half of its Listed while another is left: " .. tostring(use[1]) .. " " .. tostring(use[2]) .. " " .. tostring(use[3]))
pl = LV.Plan({ cand(1, 40, 100, flat, true) }, 100, 130, true)
ASSERT(pl.over and #pl.steps == 2 and not pl.steps[1].over and pl.steps[1].crafts == 20 and pl.steps[2].over and pl.steps[2].crafts == 10 and pl.reached, "nothing else left: 20 crafts within the cap, then the step beyond it is flagged over")
-- stop: a craft that goes gray
pl = LV.Plan({ cand(1, 500, 100, { yellow = 100, green = 105, gray = 110, learn = 1 }, true) }, 100, 130, true)
ASSERT(not pl.reached and pl.to == 110 and pl.steps[1].to == 110, "the plan stops where nothing gives skill-ups")
-- learn cost: paid once, against what the recipe saves over the points it is used
local lc = { yellow = 400, green = 410, gray = 420, learn = 1 }
pl = LV.Plan({ cand(1, 1000, 100, lc, true), cand(2, 1000, 130, lc, false, 1000, 15) }, 100, 110, false)
ASSERT(pl.steps[1].recipeID == 1 and pl.learnCost == 0, "a recipe that saves 5 a craft is not worth 1000 over 10 points")
pl = LV.Plan({ cand(1, 1000, 100, lc, true, nil, 300), cand(2, 1000, 330, lc, false, 1000, 20) }, 100, 110, false)
ASSERT(pl.steps[1].recipeID == 2 and pl.learnCost == 1000 and #pl.learnRows == 1, "when it saves more than it costs, it is learned once")
pl = LV.Plan({ cand(1, 1000, 100, lc, true, nil, 300), cand(2, 1000, 330, lc, false, 1000, 20) }, 100, 110, true)
ASSERT(pl.steps[1].recipeID == 1 and pl.learnCost == 0, "learned recipes only: never plans an unlearned one")
pl = LV.Plan({ cand(2, 1000, 130, lc, false, nil) }, 100, 110, false)
ASSERT(#pl.steps == 0 and not pl.reached, "a recipe with no way to learn it is never planned")
local gray = LV.Plan({ cand(1, 1000, 100, { yellow = 1, green = 2, gray = 3, learn = 1 }, true) }, 100, 110, true)
ASSERT(#gray.steps == 0 and gray.crafts == 0 and gray.gold == 0, "all gray: an empty plan")

-- ranking: fewest crafts first (orange, yellow, green), best net inside a band, losing crafts last in their band
local greenC = { yellow = 60, green = 100, gray = 125, learn = 1 }   -- at 120: chance 5/65, band 3
local yellowC = { yellow = 100, green = 140, gray = 150, learn = 1 } -- at 120: chance 30/50 = 0.6, band 2
local orangeC = { yellow = 300, green = 310, gray = 320, learn = 1 }
NS.db.settings.levelCheapest = nil
rows = LV.Rows({ cand(1, 500, 5000, greenC, true), cand(2, 500, 10, orangeC, true), cand(3, 500, 400, yellowC, true) }, 120, true)
ASSERT(order(rows) == "2,3,1", "an orange craft beats a more profitable yellow one, and a yellow one the most profitable green: " .. order(rows))
ASSERT(rows[1].band == 1 and rows[2].band == 2 and rows[3].band == 3 and rows[1].crafts == 1 and math.abs(rows[2].crafts - 1 / 0.6) < 1e-9, "bands and crafts per point")
rows = LV.Rows({ cand(1, 500, 20, orangeC, true), cand(2, 500, 90, orangeC, true), cand(3, 500, 60, orangeC, true) }, 120, true)
ASSERT(order(rows) == "2,3,1", "inside a band the best net per craft first")
rows = LV.Rows({ cand(1, 500, -5, orangeC, true), cand(2, 500, 3, orangeC, true), cand(3, 500, 400, yellowC, true) }, 120, true)
ASSERT(order(rows) == "2,1,3" and rows[2].neg and not rows[1].neg, "a craft that loses gold is last in its band (but its band still comes first): " .. order(rows))
rows = LV.Rows({ cand(1, 40, 90, orangeC, true), cand(2, 500, 10, orangeC, true), cand(3, nil, 50, orangeC, true) }, 120, true)
ASSERT(order(rows) == "2,3,1", "the volume preference works inside a band")
-- the plan follows the same rules
pl = LV.Plan({ cand(1, 500, 5000, greenC, true), cand(2, 500, 10, orangeC, true) }, 120, 125, true)
ASSERT(#pl.steps == 1 and pl.steps[1].recipeID == 2 and pl.crafts == 5, "the plan takes the orange craft although a green one earns 500 times more")
local lowC = { yellow = 100, green = 105, gray = 125, learn = 1 } -- at 120: 5/25 = 0.2
local likelyC = { yellow = 100, green = 140, gray = 150, learn = 1 } -- at 120: 0.6
pl = LV.Plan({ cand(1, 500, 1000, lowC, true), cand(2, 500, 10, likelyC, true) }, 120, 122, true)
ASSERT(#pl.steps == 1 and pl.steps[1].recipeID == 2, "a craft under 25% chance is not planned while a likelier one can be used")
pl = LV.Plan({ cand(1, 500, 1000, lowC, true) }, 120, 122, true)
ASSERT(#pl.steps == 1 and pl.steps[1].recipeID == 1, "but it is when nothing likelier exists")
pl = LV.Plan({ cand(1, 500, 1000, lowC, true), cand(2, 10, 10, likelyC, true) }, 120, 126, true)
ASSERT(pl.steps[1].recipeID == 2 and pl.over, "even when the likelier one is capped: the cap is relaxed (over) instead of using the rare craft")
NS.db.settings.levelCheapest = true
rows = LV.Rows({ cand(1, 500, 5000, greenC, true), cand(2, 500, 10, orangeC, true), cand(3, 500, 400, yellowC, true) }, 120, true)
ASSERT(order(rows) == "1,3,2", "Cheapest gold-wise: ranked by gold per skill point again: " .. order(rows))
pl = LV.Plan({ cand(1, 500, 1000, lowC, true), cand(2, 500, 10, likelyC, true) }, 120, 122, true)
ASSERT(pl.steps[1].recipeID == 1, "and the plan may use the rare craft")
ASSERT(order(LV.Rows(st.cands, 100, false)) == "9001,9006,9005,9002,9004", "the fixture by gold per point")
NS.db.settings.levelCheapest = nil
ASSERT(order(LV.Rows(st.cands, 100, false)) == "9006,9002,9001,9005,9004", "and back")

-- plan row, shopping list and chat
local prow = LV.PlanRow(plan, "Leveling plan: test")
ASSERT(prow.plan and prow.learned and #prow.learnRows == 1 and prow.planTitle == "Leveling plan: test", "the plan as a pseudo craft row")
local sl = NS.ShoppingList(prow, 1)
ASSERT(#sl.learns == 1 and sl.learn and sl.learns[1].cost == 5000, "the shopping list carries the recipes to learn")
local want = 0
for _, s in ipairs(plan.steps) do
  for _, pt in ipairs(s.c.row.cost.parts) do if pt.itemID == 3 then want = want + pt.count * s.crafts end end
end
local have = 0
for _, g in ipairs(sl.groups) do for _, e in ipairs(g.items) do if e.itemID == 3 then have = have + e.need end end end
ASSERT(want > 0 and have == want, "item 3 merged over all steps: " .. have .. " of " .. want)
PRINTS = {}
LV.PrintPlan(plan, "Testing 100-125", sl)
local nlines, lastLine = #PRINTS, PRINTS[#PRINTS]
ASSERT(nlines >= 3 and nlines <= 6, "Print to chat: at most 6 lines (" .. nlines .. ")")
ASSERT(PRINTS[1]:find("Testing 100%-125") and lastLine:find("Learn first: Foxtrot Robe"), "summary first, the recipes to learn last: " .. lastLine)
local many = { from = 100, to = 160, target = 160, reached = false, gold = 10, learnCost = 0, learnNames = {}, crafts = 99, steps = {} }
for i = 1, 12 do many.steps[i] = { recipeID = i, from = 100 + i, to = 101 + i, crafts = 5, gold = 10, c = { recipe = { name = "Step" .. i } } } end
PRINTS = {}
LV.PrintPlan(many, "Long", nil)
nlines, lastLine = #PRINTS, PRINTS[#PRINTS]
ASSERT(nlines <= 6 and lastLine:find("more step"), "twelve steps still print on at most 6 lines with a 'more' tail: " .. nlines)
ASSERT(PRINTS[1]:find("stops at 160"), "a plan that stops early says where")
PRINTS = {}
LV.PrintPlan({ steps = {} }, "Empty", nil)
nlines = #PRINTS
ASSERT(nlines == 1 and PRINTS[1]:find("no craft gives skill%-ups"), "an empty plan says so in one line")
''')
print("\n".join(L26.eval("PRINTS").values()))

L26.execute(r'''
local LV = NS.Leveling
-- pooled professions of alts
NS.db.chars["Bob-Realm"] = { professions = { { line = 999, name = "Testing Craft", rank = 50, max = 75 } } }
local profs = LV.Professions()
ASSERT(#profs == 2 and profs[1].mine and profs[1].label == "Testing Craft (yours)" and profs[2].label == "Testing Craft (Bob)", "yours first, then the alts: " .. profs[1].label .. ", " .. profs[2].label)
NS.db.settings.levelPick = nil
ASSERT(LV.Pick(profs).mine, "the default pick is your first profession")
NS.db.settings.levelPick = "Bob-Realm#999"
ASSERT(LV.Pick(profs).who == "Bob" and LV.Target(LV.Pick(profs)) == 75, "a saved pick is used, the target is capped at its maximum (50 + 25 = 75)")
NS.db.settings.levelPick = "Gone-Realm#1"
ASSERT(LV.Pick(profs).mine, "a pick that no longer exists falls back")
NS.db.settings.levelPick = nil
NS.db.chars["Bob-Realm"] = nil
NS.db.settings.levelTarget = 400
ASSERT(LV.Target(LV.Pick()) == 300, "a target above the profession's maximum is capped at 300 (not at the current maximum 150)")
NS.db.settings.levelTarget = 90
ASSERT(LV.Target(LV.Pick()) == 101, "a target at or below the skill is raised to skill + 1")
NS.db.settings.levelTarget = nil
NS.db.settings.mode = "crafts"

-- the tab (these tests read the table: the List view; the route map has its own tests below)
NS.db.settings.levelView = "list"
SlashCmdList.CRAFTRANK(""); RunTimers()
local tab3 = CraftRankFrameTab3
tab3:Click(); RunTimers()
ASSERT(NS.db.settings.mode == "level" and CraftRankLevelPanel:IsShown() and not tab3:IsEnabled() and CraftRankFrame.selectedTab == 3, "the Leveling tab selects and shows its panel")
local function order(rows) local o = {} for _, d in ipairs(rows) do o[#o + 1] = d.recipeID .. "=" .. d.perPoint end return table.concat(o, ",") end
local function levelRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel) end
local rows = levelRows()
ASSERT(#rows == 5 and rows[1].data.recipeID == 9006 and rows[1].cells.item:GetText():find("Foxtrot Robe", 1, true), "five rows, the best first: " .. #rows .. " " .. tostring(rows[1].data.recipeID) .. " " .. tostring(rows[1].cells.item:GetText()) .. " | " .. order(LV.Compute().rows))
ASSERT(rows[3].cells.chance:GetText():find("Green", 1, true) and rows[3].cells.chance:GetText():find("50%%"), "colour and chance: " .. rows[3].cells.chance:GetText())
ASSERT(rows[1].cells.crafts == nil and rows[1].cells.mats == nil and rows[1].cells.recipe == nil, "no Mats, Recipe or Crafts/pt column any more")
ASSERT(rows[1].cells.craft and rows[1].cells.listed and rows[1].cells.gray, "the columns left: Craft, Skill-up, Net/craft, Listed, Gray at")
local function rowHover(r) r._scripts.OnEnter(r); local t = table.concat(TIPLINES, "\n"); r._scripts.OnLeave(r); return t end
local t1, t2, t5 = rowHover(rows[1]), rowHover(rows[2]), rowHover(rows[5])
ASSERT(t1:find("trainer", 1, true), "an unlearned recipe's tooltip says where to learn it: " .. t1)
ASSERT(t2:find("Click: shopping list", 1, true) and t2:find("Right-click: menu", 1, true), "the row tooltip says what a click does: " .. t2)
ASSERT(t5:find("no source known", 1, true), "a recipe with no source says so: " .. t5)
ASSERT(FindByText(CraftRankFrame, "Skill 100 / 150") and FindByText(CraftRankFrame, "Plan: Testing Craft 100 to 125"), "skill and plan title")
local function allText(root)
  local out = {}
  for _, f in ipairs(FindAll(function(x) return x._text and x:IsShown() end, root)) do out[#out + 1] = f._text end
  return table.concat(out, "\n")
end
ASSERT(allText(CraftRankLevelPanel):find("x Echo Cap", 1, true), "plan steps listed")
-- hover tooltip: chance and gold per point
local function zoneTip(r, key) local z = r.zones[key]; z._scripts.OnEnter(z); local t = table.concat(TIPLINES, "\n"); z._scripts.OnLeave(z); return t end
local tip = rowHover(rows[3])
ASSERT(tip:find("Skill-up", 1, true) and tip:find("Net per craft", 1, true) and tip:find("Listed", 1, true) and tip:find("Click: shopping list", 1, true), "the row tooltip is short: skill-up, net, listed, the click: " .. tip)
tip = zoneTip(rows[3], "chance")
ASSERT(tip:find("gray from", 1, true) and tip:find("Crafts per skill point", 1, true) and tip:find("Click: shopping list", 1, true), "the Skill-up zone explains the chance: " .. tip)
tip = zoneTip(rows[3], "craft")
ASSERT(tip:find("Net per craft", 1, true) and tip:find("materials", 1, true) and tip:find("Right-click: menu", 1, true), "the Net zone: " .. tip)
tip = zoneTip(rows[3], "listed")
ASSERT(tip:find("Listed", 1, true) and tip:find("Click: shopping list", 1, true), "the Listed zone: " .. tip)
tip = zoneTip(rows[3], "item")
ASSERT(tip:find("Click: shopping list", 1, true), "the item zone ends with the click: " .. tip)
for _, key in ipairs({ "item", "chance", "craft", "listed" }) do ASSERT(rows[1].zones[key], "zone " .. key) end
-- click: shopping list of that craft, row selected
rows[2]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and rows[2].sel:IsShown() and not rows[1].sel:IsShown(), "a click opens that craft's shopping list and marks the row")
-- the crafts of a step: a recipe in the plan opens with its planned quantity
rows[1]:Click(); RunTimers()
local shopQty = NS.db.shopQty and NS.db.shopQty[9001]
ASSERT(CraftRankShopFrame:IsShown() and rows[1].sel:IsShown(), "another row takes the mark")
-- right-click: menu
MENU = nil
rows[1]:Click("RightButton")
ASSERT(MENU and MENU.owner == rows[1], "right-click opens a menu")
ASSERT(MenuEntry("Shopping list") and MenuEntry("Link in chat") and MenuEntry("Link the recipe") and MenuEntry("Put in AH search box"), "menu entries")
ASSERT(MenuEntry("Put in AH search box").enabled == false and MenuEntry("Put in AH search box").tooltip, "no AH open: Search is disabled and says why")
MenuEntry("Link the recipe").cb()
MenuEntry("Shopping list").cb()
-- sort
local arrows = FindAll(function(f) return f.arrow ~= nil end, CraftRankLevelPanel)
ASSERT(#arrows == 5, "five sortable headers: " .. #arrows)
local byText = {}
for _, h in ipairs(arrows) do byText[h.text:GetText()] = h end
byText["Listed"]:Click()
ASSERT(NS.db.settings.levelSortKey == "listed" and NS.db.settings.levelSortDesc ~= false, "click a header: sorted by it, highest first")
rows = levelRows()
ASSERT(rows[#rows].data.listed == 10 or rows[1].data.listed == 300, "listed order puts the thin one last")
byText["Listed"]:Click()
ASSERT(NS.db.settings.levelSortDesc == false, "again: reversed")
byText["Listed"]:Click()
ASSERT(NS.db.settings.levelSortKey == nil, "a third click returns to the ranking")
rows = levelRows()
ASSERT(rows[1].data.recipeID == 9006, "ranking order is back")
byText["Listed"]._scripts.OnEnter(byText["Listed"]); ASSERT(#TIPLINES >= 2, "header tooltip")

-- target box
local box = FindAll(function(f) return f._kind == "EditBox" and f:IsShown() end, CraftRankLevelPanel)[1]
ASSERT(box and box:GetText() == "125", "target box shows skill + 25")
box:SetText("110"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelTarget == 110 and FindByText(CraftRankFrame, "Plan: Testing Craft 100 to 110"), "a typed target re-plans")
box:SetText("999"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(box:GetText() == "300" and FindByText(CraftRankFrame, "Plan: Testing Craft 100 to 300"), "a target above the profession's maximum is capped at 300")
box:SetText("abc"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelTarget == 999 and box:GetText() == "300", "garbage is ignored, the box shows the target in use")
NS.db.settings.levelTarget = nil

-- learned only
NS.ShowSettings() -- the Leveling options are in the settings panel
local cb = CraftRankSettingsFrame.checks.levelLearnedOnly
ASSERT(cb and not FindByText(CraftRankLevelPanel, "Learned recipes only"), "Learned recipes only is in the settings panel, not on the tab")
cb:SetChecked(true); cb:Click(); RunTimers()
ASSERT(NS.db.settings.levelLearnedOnly == true and #levelRows() == 3, "Learned recipes only: three rows left")
ASSERT(not allText(CraftRankLevelPanel):find("Learn first", 1, true), "and the plan has nothing to learn")
cb:SetChecked(false); cb:Click(); RunTimers()
ASSERT(not NS.db.settings.levelLearnedOnly and #levelRows() == 5, "off again")

-- Cheapest gold-wise: off by default, switches the ranking and the plan
local cg = CraftRankSettingsFrame.checks.levelCheapest
ASSERT(cg and not cg:GetChecked() and not NS.db.settings.levelCheapest, "Cheapest gold-wise is off by default")
cg:SetChecked(true); cg:Click(); RunTimers()
ASSERT(NS.db.settings.levelCheapest == true and levelRows()[1].data.recipeID == 9001, "ticked: ranked by gold per skill point (Alpha first)")
cg:SetChecked(false); cg:Click(); RunTimers()
ASSERT(not NS.db.settings.levelCheapest and levelRows()[1].data.recipeID == 9006, "off again")
cg._scripts.OnEnter(cg)
ASSERT(table.concat(TIPLINES, " "):find("fewest crafts", 1, true), "its tooltip explains both modes")
-- Craft column: A to Z first
local cname = byText["Craft"]
ASSERT(cname and byText["Skill-up"] and byText["Net/craft"] and byText["Gray at"] and not byText["Crafts/pt"] and not byText["Mats"] and not byText["Recipe"], "headers: Craft, Skill-up, Net/craft, Listed, Gray at")
cname:Click()
ASSERT(NS.db.settings.levelSortKey == "item" and NS.db.settings.levelSortDesc == false, "Craft sorts A to Z first")
cname:Click(); cname:Click()
ASSERT(NS.db.settings.levelSortKey == nil, "third click: the ranking again")
cname._scripts.OnEnter(cname)
ASSERT(table.concat(TIPLINES, " "):find("A third time: the ranking", 1, true) or table.concat(TIPLINES, " "):find("third time", 1, true), "the header tooltip says what clicks do: " .. table.concat(TIPLINES, " | "))
ASSERT(allText(CraftRankLevelPanel):find("54 crafts   net", 1, true), "the plan summary: crafts, net: " .. allText(CraftRankLevelPanel):sub(1, 600))

-- plan steps: hover explains, click opens that step's shopping list with its crafts
local sbs = FindAll(function(f) return f.step ~= nil and f:IsShown() end, CraftRankLevelPanel)
ASSERT(#sbs == 2 and sbs[1].step.recipeID == 9005, "one button per plan step")
sbs[1]._scripts.OnEnter(sbs[1])
tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Crafts", 1, true) and tip:find("Skill-up", 1, true) and tip:find("Step total", 1, true) and tip:find("Click: shopping list for this step", 1, true), "step tooltip: crafts, chance, step total: " .. tip)
sbs[1]._scripts.OnLeave(sbs[1])
CraftRankShopFrame:Hide()
sbs[2]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and levelRows()[1].sel:IsShown(), "a step click opens its shopping list and marks its row")
ASSERT(NS.CurrentShoppingList() and NS.CurrentShoppingList().crafts == sbs[2].step.crafts, "for the planned number of crafts: " .. tostring(NS.CurrentShoppingList() and NS.CurrentShoppingList().crafts))

-- plan buttons
local plist = FindByText(CraftRankLevelPanel, "Shopping list")
local pprint = FindByText(CraftRankLevelPanel, "Print to chat")
ASSERT(plist and pprint, "Shopping list and Print to chat buttons")
CraftRankShopFrame:Hide()
plist:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and FindByText(CraftRankShopFrame, "Leveling plan: Testing Craft 100-125"), "the plan opens as a shopping list")
ASSERT(FindByText(CraftRankShopFrame, "Learn first") and FindByText(CraftRankShopFrame, "Foxtrot Robe"), "with the recipe to learn")
ASSERT(FindByText(CraftRankShopFrame, "Crafts sell for"), "the sell line says crafts")
local minus, plus = CraftRankShopFrame.minus, CraftRankShopFrame.plus
ASSERT(minus and not minus:IsEnabled() and plus and not plus:IsEnabled(), "the quantity controls are off for a plan")
minus._scripts.OnEnter(minus)
ASSERT(#TIPLINES > 0 and table.concat(TIPLINES, " "):lower():find("plan", 1, true), "and say why: " .. table.concat(TIPLINES, " "))
PRINTS = {}
pprint:Click(); RunTimers()
local nlines, first = #PRINTS, PRINTS[1] or ""
ASSERT(nlines >= 3 and nlines <= 6 and first:find("Testing Craft 100-125", 1, true), "Print to chat prints the plan on 6 lines at most: " .. nlines)

-- slash commands
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK("level 120"); RunTimers()
ASSERT(CraftRankFrame:IsShown() and NS.db.settings.mode == "level" and NS.db.settings.levelTarget == 120, "/crank level 120 opens the tab with that target")
PRINTS = {}
SlashCmdList.CRAFTRANK("level print")
nlines = #PRINTS
ASSERT(nlines >= 2 and nlines <= 6 and PRINTS[1]:find("100-120", 1, true), "/crank level print: the plan in chat (" .. nlines .. ")")
SlashCmdList.CRAFTRANK("level"); RunTimers()
ASSERT(CraftRankFrame:IsShown(), "/crank level with the window open just refreshes it")
NS.db.settings.levelTarget = nil

-- tab switching leaves nothing behind
CraftRankFrameTab1:Click(); RunTimers()
ASSERT(NS.db.settings.mode == "crafts" and not CraftRankLevelPanel:IsShown(), "back to Crafts hides the Leveling panel")
CraftRankFrameTab3:Click(); RunTimers()
ASSERT(CraftRankLevelPanel:IsShown(), "and again")

-- profession dropdown
NS.db.chars["Bob-Realm"] = { professions = { { line = 999, name = "Testing Craft", rank = 50, max = 75 } } }
NS.RefreshUI(true); RunTimers()
local dd = FindAll(function(f) return f._menuGen ~= nil end, CraftRankLevelPanel)[1]
ASSERT(dd, "the profession dropdown exists")
local entries = OpenMenu(dd)
ASSERT(#entries == 2 and entries[1].text == "Testing Craft (yours)" and entries[2].text == "Testing Craft (Bob)", "dropdown lists the pooled professions")
ASSERT(entries[1].isSelected(entries[1].data) and not entries[2].isSelected(entries[2].data), "the current one is marked")
entries[2].setSelected(entries[2].data); RunTimers()
ASSERT(NS.db.settings.levelPick == "Bob-Realm#999" and FindByText(CraftRankFrame, "Skill 50 / 75"), "picking Bob's profession switches the tab")
ASSERT(FindByText(CraftRankFrame, "Plan: Testing Craft 50 to 75"), "and plans to his maximum")
NS.db.settings.levelPick = nil
NS.db.chars["Bob-Realm"] = nil

-- maximum skill, and no profession
PROFS[1].rank = 300; PROFS[1].max = 300; NS.RefreshProfessions(); RunTimers(); NS.RefreshUI(true)
ASSERT(#levelRows() == 0 and allText(CraftRankLevelPanel):find("maximum", 1, true), "at the profession's maximum (300) there is nothing to level")
PRINTS = {}
SlashCmdList.CRAFTRANK("level print")
ASSERT(PRINTS[1] and PRINTS[1]:find("maximum", 1, true), "print says so too")
PROFS[1].rank = 100; PROFS[1].max = 150; NS.RefreshProfessions(); RunTimers()
local keep = NS.db.chars[NS.CharKey()].professions
NS.db.chars[NS.CharKey()].professions = {}
GetProfessions = function() return end
NS.RefreshUI(true); RunTimers()
ASSERT(allText(CraftRankLevelPanel):find("No profession detected", 1, true) and allText(CraftRankLevelPanel):find("/crank professions", 1, true), "no profession: the tab explains what to do")
PRINTS = {}
SlashCmdList.CRAFTRANK("level print")
ASSERT(PRINTS[1] and PRINTS[1]:find("No profession", 1, true), "and print too")
GetProfessions = function() return 1 end
NS.db.chars[NS.CharKey()].professions = keep
NS.RefreshProfessions(); RunTimers()
CraftRankFrame:Hide()

-- scan: the colour at the scanned skill is stored per recipe
RECIPES[101].diff = 2; RECIPES[103].diff = 0
PROFESSION = "Testing"; PROFSKILL = 77
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
local stored = NS.db.chars[NS.CharKey()].recipes
ASSERT(stored[101] and stored[101].diff == 2 and stored[101].diffSkill == 77, "the scan stores the colour and the skill it was seen at")
ASSERT(stored[103].diff == 0 and stored[102].diff == nil, "a recipe without a colour keeps none")
PROFSKILL = nil
local c = NS.SkillColors(101, { diff = 2, diffSkill = 77, learnSkill = 60 })
ASSERT(c and c.green <= 77, "a scanned green at 77 is honoured by the thresholds")
ASSERT(stored[101].learned == false or (type(NS.db.colorSeen[101]) == "table" and NS.db.colorSeen[101][4] == 77), "the scan adds the colour to the account's colour memory")
-- the client's own gray edge (maxTrivialLevel): believed when it agrees with the colour shown, exact from then on
NS.db.colorGray = {}
NS.grayCheck = { agree = 0, disagree = 0, missing = 0 }
RECIPES[101].diff = 2; RECIPES[101].trivial = 95    -- green at 77, gray from 95: agrees
RECIPES[103].diff = 0; RECIPES[103].trivial = 70    -- orange at 77 but "gray from 70": disagrees, never stored
PROFESSION = "Testing"; PROFSKILL = 77
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
PROFSKILL = nil
ASSERT(NS.db.colorGray[101] == 95 and NS.db.colorGray[103] == nil, "the client's gray edge is kept only where it agrees with the colour shown")
ASSERT(NS.grayCheck.agree >= 1 and NS.grayCheck.disagree >= 1, "and the check is counted for /crank selftest")
c = NS.SkillColors(101, { learnSkill = 60 })
ASSERT(c.gray == 95 and c.green < 95 and c.yellow < c.green, "the client's gray is used as the exact gray edge: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
ASSERT(not NS.NoteGray(101, 0) and not NS.NoteGray(101, "x") and not NS.NoteGray(101, 95), "no value, a bad value or the same value again stores nothing")
RECIPES[101].trivial = nil; RECIPES[103].trivial = nil
-- gray exact plus one green sighting pins yellow down (green is halfway between yellow and gray)
NS.recipeDB.all[9915] = { 999, 201, 1, 1, 100, "Tied edges", { 1, 1 } }
NS.db.colorGray[9915] = 160
NS.NoteColor(9915, 2, 140) -- green at 140: green <= 140, so yellow <= 2 * 140 - 160 (+1)
c = NS.SkillColors(9915)
ASSERT(c.gray == 160 and c.green <= 140 and c.yellow <= 121, "gray exact and green seen at 140: yellow at or below 121: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
NS.NoteColor(9915, 1, 139) -- yellow at 139: green is exactly 140, so yellow is 120 (within a point)
c = NS.SkillColors(9915)
ASSERT(c.green == 140 and c.yellow >= 119 and c.yellow <= 121, "and one yellow sighting next to it makes both exact: " .. c.yellow .. "/" .. c.green)

''')
print("\n".join(L26.eval("PRINTS").values()))

