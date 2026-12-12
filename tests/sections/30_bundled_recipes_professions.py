# ---- R7.1 bundled recipes, profession detection by skill line ID, known-spell check
L11 = mockenv.load()
L11.execute(r"""
print("=== round 7: bundled recipes")
Fire("ADDON_LOADED", "CraftRank")
local R = NS.recipeDB
local n, lines = 0, {}
for id, a in pairs(R.all) do n = n + 1; lines[a[1]] = (lines[a[1]] or 0) + 1 end
ASSERT(n > 2000, "bundled recipes: " .. n)
ASSERT(R.all[2158][1] == 165 and R.all[2158][2] == 2307 and R.all[2158][5] == 90 and R.all[2158][6] == "Fine Leather Boots", "Fine Leather Boots row")
ASSERT(R.lines[165] == "Leatherworking" and lines[165] > 100, "Leatherworking has " .. tostring(lines[165]))
ASSERT(#NS.BundledLine(165) == lines[165], "BundledLine lists a profession")

-- a German client: the profession is named by the client, found by its skill line ID
PROFS = { { name = "Lederverarbeitung", line = 165, rank = 90, max = 150 } }
GetProfessions = function() return nil, 1, nil end -- holes like the real API
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
KNOWN = { [2149] = true }
C_SpellBook = { IsSpellKnown = function(id) return KNOWN[id] == true end }
local det = NS.DetectProfessions()
ASSERT(#det == 1 and det[1].line == 165 and det[1].name == "Lederverarbeitung" and det[1].rank == 90 and det[1].max == 150, "detected by line")
setmetatable(AH, { __index = function() return 100 end })
AH[2307] = 5000; AH[2302] = 3000
NAMES[2302] = "Handgenaehte Lederstiefel"; NAMES[2307] = "Feine Lederstiefel"; NAMES[2318] = "Leichtes Leder"; NAMES[2320] = "Grober Faden"
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = false; s.useAlts = true; s.profFilter = ""
NS.RefreshProfessions()
local cd = NS.CharDB()
ASSERT(cd.professions[1].line == 165 and cd.professions[1].name == "Lederverarbeitung", "profession stored for the character")
ASSERT(cd.known[2149] == true and cd.knownCount[165] == 1, "known bundled recipes stored")
ASSERT(NS.ProfessionName(165) == "Lederverarbeitung", "the localized name comes from the character")
ASSERT(NS.ProfessionName(197) == "Tailoring", "unknown to the client: the English name")

local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
local r1 = rowFor(2149)
ASSERT(r1 and r1.learned and r1.recipe.bundled and r1.mine and r1.col3 == "Lederverarbeitung", "a known recipe is ranked without any window")
ASSERT(NS.RecipeName(r1.recipe) == "Handgenaehte Lederstiefel", "the localized product name is shown, not the English one")
ASSERT(rowFor(2158) == nil, "an unlearned recipe is left out while Include unlearned is off")

s.includeUnlearned = true
local r2 = rowFor(2158)
ASSERT(r2 and r2.learned == false and r2.skill and r2.skill.need == 90 and r2.skill.have == 90 and r2.skill.ok and r2.skill.mine, "learnable now at skill 90")
ASSERT(r2.col3 == "Lederverarbeitung", "own profession: no owner tag")
local hard
for _, id in ipairs(NS.BundledLine(165)) do local a = R.all[id]; if a[2] ~= 0 and a[5] > 90 and not hard then hard = id end end
local r3 = rowFor(hard)
ASSERT(r3 and r3.skill.ok == false and r3.skill.need == R.all[hard][5], "a recipe above your skill: not learnable yet")
local est
for _, id in ipairs(NS.BundledLine(165)) do local a = R.all[id]; if a[2] ~= 0 and a[5] < 0 and id ~= 2149 and not est then est = id end end
ASSERT(rowFor(est).skill.approx == true, "an estimated skill is flagged")
local tail
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then tail = r end end
ASSERT(tail == nil, "other professions stay out by default: my professions only")
s.unlearnedAll = true
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then tail = r end end
ASSERT(tail and tail.skill.have == nil and tail.col3 == "Tailoring", "all professions: Tailoring shows up too")
s.unlearnedAll = false

-- an alt's profession counts when alts are on, and the row says whose it is
NS.db.chars["Bob-Realm"] = { recipes = {}, professions = { { line = 197, name = "Schneiderei", rank = 200, max = 225 } }, known = {}, knownCount = {} }
NS.RefreshProfessions()
local bob
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then bob = bob or r end end
ASSERT(bob and bob.skill.who == "Bob" and not bob.skill.mine and bob.skill.have == 200 and bob.col3 == "Schneiderei (Bob)", "alt profession marked with the alt: " .. tostring(bob and bob.col3))
s.useAlts = false
bob = nil
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then bob = r end end
ASSERT(bob == nil, "alts off: their professions are ignored")
s.useAlts = true

-- the window stays the authority
RECIPES[2158] = { name = "Window Boots", out = 2307, r = { { 2318, 5 } }, learned = false }
PROFESSION = "Lederverarbeitung"
Fire("TRADE_SKILL_SHOW"); RunTimers()
local sc = rowFor(2158)
ASSERT(sc and not sc.recipe.bundled and sc.recipe.name == "Window Boots" and sc.recipe.reagents[1].count == 5 and sc.learned == false, "scanned data replaces the bundled recipe")
KNOWN[2158] = true
NS.RefreshProfessions()
sc = rowFor(2158)
ASSERT(sc and sc.learned and not sc.recipe.bundled and sc.recipe.name == "Window Boots", "a spell check hit marks it learned and keeps the scanned data")
ASSERT(sc.mine, "and it counts as yours")
KNOWN[2158] = nil
RECIPES[2158] = nil; PROFESSION = nil

-- a failing or missing API does not break anything
C_SpellBook.IsSpellKnown = function() error("boom") end
NS.RefreshProfessions()
ASSERT(NS.CharDB().known and next(NS.CharDB().known) == nil, "a failing IsSpellKnown knows nothing")
C_SpellBook = nil
NS.RefreshProfessions()
ASSERT(rowFor(2158) ~= nil, "no spell API: unlearned still listed")
local gp, gb = GetProfessions, C_TradeSkillUI.GetBaseProfessionInfo
GetProfessions = nil
C_TradeSkillUI.GetBaseProfessionInfo = nil
ASSERT(NS.DetectProfessions() == nil, "no profession API at all: nothing detected")
NS.RefreshProfessions()
ASSERT(NS.CharDB().professions[1].line == 165, "the stored professions stay")
C_TradeSkillUI.GetBaseProfessionInfo = gb
GetProfessions = function() error("boom") end
local failed = NS.DetectProfessions()
ASSERT(failed and #failed == 0, "a failing profession API does not throw")
GetProfessions = gp

-- the event does it after a short wait
C_SpellBook = { IsSpellKnown = function(id) return id == 2149 end }
NS.CharDB().known = nil
Fire("SKILL_LINES_CHANGED"); RunTimers()
ASSERT(NS.CharDB().known[2149] == true, "the skill lines event refreshes the known recipes")

-- the list marks learnable (green) and not yet (red), and the tooltip says so
NS.RefreshUI()
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
local function frameFor(id)
  for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
    if f.data.recipeID == id then return f end
  end
end
local f2 = frameFor(2158)
ASSERT(f2, "Fine Leather Boots is listed")
ASSERT(f2.cells.item:GetText():find("|cff40ff40*|r", 1, true), "green star: learnable now")
f2._scripts.OnEnter(f2)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Needs Lederverarbeitung 90, you have 90: learnable now.", 1, true), "tooltip: " .. tip)
AH[R.all[hard][2]] = 90000
NS.RefreshUI()
local fh = frameFor(hard)
ASSERT(fh, "the harder recipe is listed")
fh._scripts.OnEnter(fh)
ASSERT(table.concat(TIPLINES, "\n"):find("you have 90.", 1, true), "a harder recipe says what you have")
ASSERT(fh.cells.item:GetText():find("|cffff4040*|r", 1, true), "red star: not yet")
""")
print("ok: bundled recipes")

