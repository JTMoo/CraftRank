# ---- R6.5 recipe item tooltip
L10 = mockenv.load()
L10.execute(r"""
print("=== round 6: recipe item tooltip")
Fire("ADDON_LOADED", "CraftRank")
RECIPES[110] = { name = "Fancy Potion", out = 10, r = { { 1, 1 } }, learned = false }
NAMES[11] = "Recipe: Fancy Potion"
CLASS = 9
C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Alchemy", "", 1, CLASS, 0 end
NS.recipeDB.items[110] = 11
Fire("TRADE_SKILL_SHOW"); RunTimers()
local function tip(id) TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = id }); return table.concat(TIPLINES, "\n") end
local t = tip(11)
ASSERT(t:find("Teaches Fancy Potion | ", 1, true) and t:find("/craft", 1, true), "recipe item shows what it teaches and the profit: " .. t)
ASSERT(t:find("not known", 1, true), "and that nobody knows it")
RECIPES[110].learned = true
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(tip(11):find("known by Jon", 1, true), "a known recipe says who knows it")
-- by the name after the colon when the bundled list does not know the item
NS.recipeDB.items[110] = nil
ASSERT(tip(11):find("Teaches Fancy Potion", 1, true), "found by craft name")
-- a craft that was never read: just the name
NAMES[11] = "Pattern: Unknown Thing"
t = tip(11)
ASSERT(t:find("Teaches Unknown Thing | no price yet", 1, true) and not t:find("known by", 1, true) and not t:find("not known", 1, true), "unknown craft: name only: " .. t)
-- other items do not get the line
CLASS = 7
NAMES[11] = "Recipe: Fancy Potion"
ASSERT(not tip(11):find("Teaches", 1, true), "only recipe items teach")
CLASS = 9
-- the line is cached per item (no new ranking run)
NS.InvalidateTipCache()
local calls = 0
local origEval = NS.EvalRecipe
NS.EvalRecipe = function(...) calls = calls + 1; return origEval(...) end
TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 11 }); local first = calls
TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 11 })
ASSERT(first > 0 and calls == first, "second hover uses the cache")
NS.EvalRecipe = origEval
""")
print("\n".join(x for x in L10.eval("PRINTS").values() if x.startswith("ok:") or x.startswith("===")))

