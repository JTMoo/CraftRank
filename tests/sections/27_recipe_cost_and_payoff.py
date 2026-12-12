# ---- R6.3 recipe cost and payoff
L8 = mockenv.load()
L8.execute(r"""
print("=== round 6: recipe cost")
Fire("ADDON_LOADED", "CraftRank")
RECIPES[110] = { name = "Fancy Potion", out = 10, r = { { 1, 1 } }, learned = false }
RECIPES[111] = { name = "Hidden Draught", out = 10, r = { { 1, 1 } }, learned = false }
C_TradeSkillUI.GetRecipeSourceText = function(id) if id == 110 then return "|cffffd100Vendor:|r Bob|nStormwind" end return "|cffffd100Drop:|r a boss" end
NS.recipeDB.items[110] = 11
NS.recipeDB.trainer[110] = { 2500, 0, 77, "Trainer Tom" }
NS.db.vendorItems[11] = { price = 3000, vendor = "Bob", zone = "Stormwind", limited = true }
SEEN[11] = nil
NS.db.settings.includeUnlearned = true
Fire("TRADE_SKILL_SHOW"); RunTimers()
local recipe = NS.CharDB().recipes[110]
ASSERT(recipe and recipe.learned == false and recipe.src, "the unlearned craft is stored with its source")
ASSERT(NS.RecipeItem(110, recipe) == 11, "recipe item found by spell ID")
ASSERT(NS.RecipeItem(999, { name = "Broiled Sunfish" }) == NS.recipeDB.names["broiled sunfish"], "recipe item found by craft name")
ASSERT(NS.RecipeSpellOfItem(11) == 110, "and the other way round")
local a = NS.RecipeAcquire(110, recipe)
ASSERT(#a.options == 3 and a.best.kind == "trainer" and a.cost == 2500, "cheapest of vendor, AH and trainer is the trainer: " .. tostring(a.cost))
ASSERT(NS.DescribeAcquire(a.best) == "trainer Trainer Tom", "described")
NS.recipeDB.trainer[110] = nil
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best.kind == "vendor" and a.best.limited and a.cost == 3000 and NS.DescribeAcquire(a.best) == "vendor, limited stock", "a vendor recipe is flagged limited")
NS.db.vendorItems[11] = nil
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best.kind == "ah" and a.cost == 20000 and not a.best.rare, "AH recipe price")
SEEN[11] = 2; NS.Prices.ClearCache()
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best.rare and NS.DescribeAcquire(a.best) == "auction house, rarely seen", "a rarely seen AH recipe is marked")
NS.Prices.ClearCache(); AH[11] = nil
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best == nil and a.cost == nil and NS.DescribeAcquire(nil) == "no price known", "no price: unknown cost")
ASSERT(a.plain == "Vendor: Bob\nStormwind", "the source text is still there")
AH[11] = 20000; SEEN[11] = nil; NS.Prices.ClearCache()
local b = NS.RecipeAcquire(111, NS.CharDB().recipes[111])
ASSERT(b.cost == nil and b.plain == "Drop: a boss", "a drop recipe has no price, only the text")
ASSERT(NS.PaysOffAfter(2500, 900) == 3 and NS.PaysOffAfter(2500, 2500) == 1 and NS.PaysOffAfter(2500, 0) == nil
  and NS.PaysOffAfter(nil, 5) == nil and NS.PaysOffAfter(0, 5) == nil, "pays off after N crafts")

-- list tooltip
NS.recipeDB.trainer[110] = { 2500, 0, 77, "Trainer Tom" }
NS.db.settings.onlyProfitable = false
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
local rf
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.recipeID == 110 then rf = f end
end
ASSERT(rf, "the unlearned craft is listed")
ASSERT(rf.data.profit == rf.data.net - rf.data.cost.total, "recipe cost is not subtracted from the profit")
rf._scripts.OnEnter(rf)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("| trainer", 1, true), "tooltip says where to get it: " .. tip:gsub("\n", " # "))
ASSERT(tip:find("Recipe 0g25s00c |", 1, true), "tooltip shows the recipe cost")
local n = math.ceil(2500 / rf.data.profit)
ASSERT(tip:find("Pays off after " .. n .. " craft", 1, true), "tooltip shows the payoff")
local rf2
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.recipeID == 111 then rf2 = f end
end
rf2._scripts.OnEnter(rf2)
ASSERT(table.concat(TIPLINES, "\n"):find("Recipe: ", 1, true) and not table.concat(TIPLINES, "\n"):find("Recipe 0g", 1, true), "tooltip admits when the cost is unknown")
""")
print("\n".join(L8.eval("PRINTS").values())[:0])

