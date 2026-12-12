# ---- R7.2 bundled recipes: learn first, payoff, recipe item tooltip, selftest, slash command
L12 = mockenv.load()
L12.execute(r"""
print("=== round 7: bundled recipes in the tools")
Fire("ADDON_LOADED", "CraftRank")
local R = NS.recipeDB
PROFS = { { name = "Lederverarbeitung", line = 165, rank = 90, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function(id) return false end }
setmetatable(AH, { __index = function() return 100 end })
AH[2307] = 5000; AH[2406] = 90000; R.trainer[2158] = nil
NAMES[2307] = "Feine Lederstiefel"; NAMES[2318] = "Leichtes Leder"; NAMES[2320] = "Grober Faden"
NAMES[2406] = "Muster: Feine Lederstiefel"
C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Leather", "", 1, (id == 2406) and 9 or 0, 0 end
C_TradeSkillUI.GetRecipeSourceText = function(id) if id == 2158 then return "|cffffd100Vendor:|r Bob|nOrgrimmar" end end
NS.db.vendorItems[2406] = { price = 500, vendor = "Bob", zone = "Orgrimmar", limited = false, npcID = 600, map = 1, x = 0.5, y = 0.5 }
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = true; s.profFilter = ""
NS.RefreshProfessions()
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end

-- recipe cost, payoff and where to get it, for a recipe no window ever showed
local row = rowFor(2158)
ASSERT(row and row.recipe.bundled and not row.learned, "bundled unlearned craft")
local acq = NS.RecipeAcquire(2158, row.recipe)
ASSERT(acq.itemID == 2406 and acq.cost == 500 and acq.best.kind == "vendor", "recipe item and cost")
ASSERT(acq.plain == "Vendor: Bob\nOrgrimmar", "the source text is asked for on demand: " .. tostring(acq.plain))
local list = NS.ShoppingList(row, 1)
ASSERT(list.groups[1].kind == "learn" and list.recipeCost == 500, "Learn first group")
ASSERT(list.learn.name == "Feine Lederstiefel", "named by the localized product: " .. tostring(list.learn.name))
ASSERT(list.payoff == math.ceil(500 / row.profit), "payoff works")
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
local rf
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.recipeID == 2158 then rf = f end
end
ASSERT(rf, "listed")
rf._scripts.OnEnter(rf)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Feine Lederstiefel", 1, true) and tip:find("vendor, Bob, Orgrimmar", 1, true) and not tip:find("World drop", 1, true), "tooltip: " .. tip:gsub("\n", " # "))
ASSERT(tip:find("Recipe 0g05s00c |", 1, true) and tip:find("Pays off after", 1, true), "cost and payoff in the tooltip")

-- recipe item tooltip works without Include unlearned
s.includeUnlearned = false
local function itip(id) TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = id }); return table.concat(TIPLINES, "\n") end
local t = itip(2406)
ASSERT(R.items[2158] == 2406, "item map")
ASSERT(t:find("Teaches Feine Lederstiefel | ", 1, true) and t:find("not known", 1, true), "bundled recipe item: " .. t)
local saved = R.items[2158]
R.items[2158] = nil
t = itip(2406)
NAMES[2406] = "Pattern: Fine Leather Boots"
t = itip(2406)
ASSERT(t:find("Teaches Feine Lederstiefel", 1, true), "found by the English craft name in the bundled list: " .. t)
R.items[2158] = saved
NAMES[2406] = "Muster: Feine Lederstiefel"

-- selftest
local out = NS.SelfTest()
local seenProf, seenBundled
for _, l in ipairs(out) do
  if l:find("professions: Lederverarbeitung (line 165, skill 90/150, ", 1, true) then seenProf = l end
  if l:find("bundled recipes: ", 1, true) then seenBundled = l end
end
ASSERT(seenProf and seenProf:find("^PASS"), "selftest reports the profession by line: " .. tostring(seenProf))
ASSERT(seenBundled and seenBundled:find("^PASS") and seenBundled:find(" professions", 1, true), "and the bundled count: " .. tostring(seenBundled))
local gp, gb = GetProfessions, C_TradeSkillUI.GetBaseProfessionInfo
GetProfessions = nil
C_TradeSkillUI.GetBaseProfessionInfo = nil
out = NS.SelfTest()
local skip
for _, l in ipairs(out) do if l:find("no profession API found", 1, true) then skip = l end end
ASSERT(skip and skip:find("^SKIP"), "no profession API: skipped, not failed")
C_TradeSkillUI.GetBaseProfessionInfo = gb
GetProfessions = gp

-- /crank unlearned
s.includeUnlearned = false; s.unlearnedAll = false
SlashCmdList.CRAFTRANK("unlearned")
ASSERT(s.includeUnlearned == true and s.unlearnedAll == false, "toggles Include unlearned")
SlashCmdList.CRAFTRANK("unlearned all")
ASSERT(s.includeUnlearned and s.unlearnedAll, "all professions")
SlashCmdList.CRAFTRANK("unlearned mine")
ASSERT(s.includeUnlearned and not s.unlearnedAll, "my professions")
SlashCmdList.CRAFTRANK("unlearned")
ASSERT(s.includeUnlearned == false, "toggles back")
ASSERT(NS.db.settings.unlearnedAll == false, "default scope is my professions")
local hasOption = FindByText(CraftRankOptionsFrame, "Unlearned: all professions") ~= nil
ASSERT(hasOption, "the options page has the scope check")
""")
print("ok: bundled tools")

