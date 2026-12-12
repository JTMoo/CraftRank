# ---- R6.4 "Learn first" in the shopping list
L9 = mockenv.load()
L9.execute(r"""
print("=== round 6: learn first")
Fire("ADDON_LOADED", "CraftRank")
RECIPES[110] = { name = "Fancy Potion", out = 10, r = { { 1, 1 }, { 6, 1 } }, learned = false }
C_TradeSkillUI.GetRecipeSourceText = function(id) return "|cffffd100Vendor:|r Bob|nStormwind" end
NS.recipeDB.items[110] = 11
NS.recipeDB.trainer[110] = nil
NS.db.vendorItems[11] = { price = 3000, vendor = "Bob", zone = "ZB", limited = true, npcID = 500, map = 1, x = 0.5, y = 0.5 }
NS.db.vendorItems[6] = { price = 20, vendor = "Bob", zone = "ZB", limited = false, npcID = 500, map = 1, x = 0.5, y = 0.5 }
NS.db.settings.includeUnlearned = true
Fire("TRADE_SKILL_SHOW"); RunTimers()
BAGS, BANK = {}, {}
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
local function lines() return FindAll(function(f) return f.cells ~= nil and f:IsShown() end, CraftRankShopFrame) end
local function find(text) for _, l in ipairs(lines()) do if l.cells.item:GetText():find(text, 1, true) then return l end end end
local function findLearn() for _, l in ipairs(lines()) do if l.learn then return l end end end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A:[^|]*|a", "[x]")) end

-- a vendor recipe joins the vendor stop
local row = rowFor(110)
local list = NS.ShoppingList(row, 1)
ASSERT(list.groups[1].kind == "learn" and list.groups[1].title == "Learn first", "Learn first is the top group")
ASSERT(list.learn.kind == "vendor" and list.learn.cost == 3000 and list.recipeCost == 3000, "vendor recipe, cost 3000")
local vendorGroup
for _, g in ipairs(list.groups) do if g.kind == "vendor" then vendorGroup = g end end
ASSERT(vendorGroup and vendorGroup.title == "Bob" and #vendorGroup.items == 2, "the recipe and the thread are one stop")
ASSERT(list.profit == list.revenue - list.totalCost and list.totalCost < 3000, "the recipe is not part of the profit")
ASSERT(list.payoff == math.ceil(3000 / row.profit), "pays off after " .. tostring(list.payoff) .. " crafts")
local before = #PRINTS
NS.PrintShoppingList(list)
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Learn: Fancy Potion, 0g30s00c vendor Bob", 1, true), "chat names the recipe and where to get it: " .. out)
ASSERT(not out:find("link11", 1, true) and select(2, out:gsub("\n", "")) + 1 <= 6, "the recipe is not listed twice and the print stays short: " .. out)

NS.ShowShoppingList(row, CraftRankFrame)
local panel = CraftRankShopFrame
local l = findLearn()
ASSERT(l and plain(l.cells.item:GetText()) == "Fancy Potion (vendor)" and plain(l.cells.cost:GetText()) == "0g30s00c", "panel line shows how to get it and the cost: " .. plain(l.cells.item:GetText()))
ASSERT(panel.tRecipe:IsShown() and panel.tRecipeLabel:IsShown() and panel.tRecipe:GetText() == "0g30s00c", "the totals show the recipe separately: " .. panel.tRecipe:GetText())
panel.zRecipe._scripts.OnEnter(panel.zRecipe)
ASSERT(table.concat(TIPLINES, "\n"):find("Pays off after", 1, true), "the recipe figure says when it pays off")
l._scripts.OnEnter(l)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Fancy Potion", 1, true) and tip:find("Recipe 0g30s00c | vendor, limited stock, Bob, ZB", 1, true) and tip:find("Click: pin vendor", 1, true), "line tooltip: " .. tip)
l:Click("LeftButton")
ASSERT(LASTPIN and LASTPIN.map == 1, "clicking the vendor line pins the vendor")
panel.pinRoute:Click()
ASSERT(LASTPIN.map == 1 and table.concat(PRINTS, "\n"):find("Route: 1. Bob", 1, true), "the recipe vendor is a stop of the route")

-- recipe at the auction house: same Search as the other AH lines
NS.db.vendorItems[11] = nil
AH[11] = 20000; SEEN[11] = nil; NS.Prices.ClearCache()
SEARCHES = {}
AHMODE = "buy"
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame.SearchBar = CreateFrame("Frame")
AuctionHouseFrame.SearchBar.SearchButton = CreateFrame("Button")
AuctionHouseFrame.SetSearchText = function(self, text) self.SearchBar.text = text; return true end
AuctionHouseFrame.SearchBar.SearchButton:SetScript("OnClick", function() SEARCHES[#SEARCHES + 1] = AuctionHouseFrame.SearchBar.text end)
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
row = rowFor(110)
NS.ShowShoppingList(row, CraftRankFrame)
l = findLearn()
ASSERT(NS.db.vendorItems[11] == nil and l.searchItem ~= nil, "AH recipe line has Search")
ASSERT(panel.searchNext:IsEnabled(), "Search next is on")
panel.searchNext:Click()
ASSERT(SEARCHES[#SEARCHES] == "Recipe: Cool", "Search next goes to the recipe first: " .. tostring(SEARCHES[#SEARCHES]))
l:Click("LeftButton")
ASSERT(#SEARCHES == 2, "clicking the line searches too")
-- recipe item already in the bags
BAGS[11] = 1
NS.RefreshUI()
NS.ShowShoppingList(rowFor(110), CraftRankFrame)
l = findLearn()
ASSERT(plain(l.cells.item:GetText()):find("[x]", 1, true) and panel.tRecipe:GetText() == "in bags", "the recipe in your bags is checked off")
ASSERT(NS.ShoppingList(rowFor(110), 1).recipeCost == nil, "and costs nothing more")
BAGS[11] = nil

-- trainer
NS.recipeDB.trainer[110] = { 2500, 0, 77, "Trainer Tom" }
AH[11] = nil; NS.Prices.ClearCache()
NS.ShowShoppingList(rowFor(110), CraftRankFrame)
l = findLearn()
ASSERT(plain(l.cells.item:GetText()):find("(trainer)", 1, true) and plain(l.cells.cost:GetText()) == "0g25s00c", "trainer line: trainer and the cost")
l._scripts.OnEnter(l)
ASSERT(table.concat(TIPLINES, "\n"):find("Recipe 0g25s00c | trainer", 1, true), "trainer tooltip: " .. table.concat(TIPLINES, "\n"))
-- nothing known
NS.recipeDB.trainer[110] = nil
NS.ShowShoppingList(rowFor(110), CraftRankFrame)
l = findLearn()
ASSERT(plain(l.cells.item:GetText()):find("(Vendor: Bob)", 1, true) and plain(l.cells.cost:GetText()) == "-", "drop or quest: the source text is shown, no price")
ASSERT(panel.tRecipe:GetText():find("no price", 1, true), "totals say there is no price")
-- learned craft: no group
local known = rowFor(101)
local kl = NS.ShoppingList(known, 1)
ASSERT(kl.learn == nil and kl.groups[1].kind ~= "learn" and kl.recipeCost == nil, "a learned craft has no Learn first group")
NS.ShowShoppingList(known, CraftRankFrame)
ASSERT(not panel.tRecipe:IsShown(), "and no recipe total")
""")
print("\n".join(x for x in L9.eval("PRINTS").values() if x.startswith("ok:") or x.startswith("===")))

