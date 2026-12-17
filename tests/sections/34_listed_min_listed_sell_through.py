# ---- R9.1 Listed column, Min listed filter, sell-through marker, shopping list and tooltip info
L15 = mockenv.load()
L15.execute(r"""
print("=== round 9: listed")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local s = NS.db.settings
s.mode = "crafts"; s.hideRare = false; s.onlyProfitable = false; s.includeUnlearned = false; s.profFilter = ""
ASSERT(s.minListed == 500 and s.sortKey == "profit", "defaults: Min listed 500, sort by profit")
ASSERT(s.hideLowVolume == nil and s.minPerDay == nil, "the volume settings are gone")
Fire("TRADE_SKILL_SHOW"); RunTimers()
local M = NS.Market
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
ASSERT(rowFor(101).listed == nil and rowFor(101).market == nil, "no data: no listed quantity")
local r, skipped, hidden, missing, quiet = NS.Rank()
ASSERT(quiet == 0, "nothing hidden without data")
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local function cells(id)
  for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
    if f.data.recipeID == id then return f end
  end
end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function status() return NS.StatusText() end
ASSERT(plain(cells(101).cells.listed:GetText()) == "?", "? without data")
ASSERT(status():find("without listing data", 1, true), "the status line says how many have no data: " .. status())
ASSERT(FindByText(CraftRankFrame, "Gold/day") == nil and FindByText(CraftRankFrame, "Market") == nil, "no Gold/day or Market column")
ASSERT(FindByText(CraftRankFrame, "Listed") ~= nil, "Listed header")
cells(101)._scripts.OnEnter(cells(101))
ASSERT(table.concat(TIPLINES, "\n"):find("No listing data. Scan with CraftRank (AH tab)", 1, true), "tooltip says to scan")
-- scans: copper bar (101 makes 3) 30 listed, tin bar (102 makes 4) 250 listed, bronze (103 makes 5) unknown
M.Ingest({ [3] = { n = 4, q = 40, ns = 3, low = 90, sellers = { A = 20, B = 10, C = 10 } }, [4] = { n = 1, q = 250, ns = 1, low = 190, sellers = { A = 250 } } }, { [3] = true, [4] = true }, 1000000)
SERVERTIME = 1000000 + 24 * 3600
M.Ingest({ [3] = { n = 3, q = 30, ns = 3, low = 95, sellers = { A = 10, B = 10, C = 10 } }, [4] = { n = 1, q = 250, ns = 1, low = 190, sellers = { A = 250 } } }, { [3] = true, [4] = true }, 1000000 + 24 * 3600)
s.minListed = 0
ASSERT(rowFor(101).listed == 30 and rowFor(102).listed == 250 and rowFor(103).listed == 0, "listed quantities from the scan; an item the scan did not list counts as 0")
NS.RefreshUI()
ASSERT(plain(cells(101).cells.listed:GetText()) == "30" and plain(cells(102).cells.listed:GetText()) == "250", "Listed cell")
ASSERT(plain(cells(103).cells.listed:GetText()) == "0", "an item missing from the scan shows 0, not ?")
s.minListed = 100
-- Min listed 100: 101 (30 listed) is hidden, 102 (250) stays, 103 (not on the AH: 0 listed) is hidden too
r, skipped, hidden, missing, quiet = NS.Rank()
local found = {}
for _, row in ipairs(r) do found[row.recipeID] = true end
ASSERT(not found[101] and found[102] and not found[103] and quiet >= 2, "below the minimum is hidden (also 0 listed), above stays: quiet=" .. quiet)
NS.RefreshUI()
ASSERT(status():find("hidden (under 100 listed)", 1, true), "status line counts the hidden ones: " .. status())
ASSERT(not status():find("without listing data", 1, true), "after a scan every item has data: no '? scan' note")
-- 0 turns it off; a higher value hides more; flips are never filtered
s.minListed = 0
r, _, _, _, quiet = NS.Rank()
found = {}
for _, row in ipairs(r) do found[row.recipeID] = true end
ASSERT(found[101] and found[102] and quiet == 0, "0 disables the filter")
NS.RefreshUI()
ASSERT(not status():find("without listing data", 1, true), "no data note when the filter is off")
s.minListed = 1000
r, _, _, _, quiet = NS.Rank()
found = {}
for _, row in ipairs(r) do found[row.recipeID] = true end
ASSERT(not found[101] and not found[102] and not found[103], "a higher limit hides all three (103 has 0 listed)")
s.minListed = 100
s.mode = "flips"
local flips = NS.RankFlips()
s.minListed = 100000
ASSERT(#NS.RankFlips() == #flips, "Min listed is not applied in Flips mode")
s.mode = "crafts"; s.minListed = 100
-- the input box
NS.RefreshUI()
local box = CraftRankFrame.minListedBox
ASSERT(box and box:GetText() == "100", "the box shows the setting")
box:SetText("250"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 250 and box:GetText() == "250", "Enter applies")
box:SetText("40"); box._scripts.OnEditFocusLost(box)
ASSERT(s.minListed == 40, "focus lost applies")
box:SetText("abc"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 40 and box:GetText() == "40", "invalid input reverts")
box:SetText(""); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 40 and box:GetText() == "40", "empty input reverts")
box:SetText("0"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 0, "0 is accepted")
box:SetText("999999999"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 999999, "capped")
box._scripts.OnEnter(box)
ASSERT(table.concat(TIPLINES, "\n"):find("The Vendor flips tab has its own", 1, true), "tooltip of the box mentions flips")
s.minListed = 100
-- slash command and options page
SlashCmdList.CRAFTRANK("minlisted 30")
ASSERT(s.minListed == 30, "/crank minlisted 30")
local b = #PRINTS
SlashCmdList.CRAFTRANK("minlisted")
ASSERT(table.concat(PRINTS, "\n", b + 1):find("fewer than 30 listed", 1, true), "/crank minlisted shows the value")
SlashCmdList.CRAFTRANK("minlisted 0")
ASSERT(s.minListed == 0, "0 from the command")
s.minListed = 100
ASSERT(FindByText(CraftRankOptionsFrame, "Min listed") ~= nil, "options page has Min listed")
ASSERT(FindByText(CraftRankOptionsFrame, "low volume") == nil and FindByText(CraftRankOptionsFrame, "Hide low") == nil, "no volume option")
-- sorting by Listed: unknown last in both directions
s.minListed = 0
s.sortKey, s.sortDesc = "listed", true
r = NS.Rank()
ASSERT(r[1].listed == 250 and r[2].listed == 30 and r[#r].listed == 0, "Listed sorts high to low, 0 (not on the AH) last")
s.sortDesc = false
r = NS.Rank()
ASSERT(r[1].listed == 0 and r[#r].listed == 250, "ascending: 0 first")
-- without any scan the rows have no data: unknown last in both directions
local keepSnaps = M.Data().snaps
M.Data().snaps = {}; M.Invalidate()
r = NS.Rank()
ASSERT(r[#r].listed == nil and r[1].listed == nil, "no scan: every row unknown")
M.Data().snaps = keepSnaps; M.Invalidate()
ASSERT(M.Info(3).listed == 30, "data restored")
local hdr
for _, bt in ipairs(FindAll(function(f) return f._kind == "Button" and f.text and f.arrow end, CraftRankFrame)) do if bt.text:GetText() == "Listed" then hdr = bt end end
hdr:Click()
ASSERT(s.sortKey == "listed", "clicking the header sorts by it")
s.sortKey, s.sortDesc = "profit", true
-- the browse quantity counts when newer
SERVERTIME = 1000000 + 26 * 3600
C_AuctionHouse = { GetBrowseResults = function() return { { itemKey = { itemID = 3 }, totalQuantity = 500, minPrice = 1 } } end }
Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED"); RunTimers()
ASSERT(rowFor(101).listed == 500, "a newer search quantity is used")
M.Data().browse[3] = nil; M.Invalidate()
-- row tooltip: listed, guess, no Gold/day
NS.RefreshUI()
local c101 = cells(101)
c101._scripts.OnEnter(c101)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Listed 30 | ~7/day", 1, true), "tooltip: one listed line with the estimate: " .. tip)
ASSERT(tip:find("Click: shopping list. Right-click: menu.", 1, true) and not tip:find("Shift-click", 1, true) and not tip:find("Yield per craft", 1, true), "row tooltip: only the short click hint")
do
  -- a craft with five materials shows the three dearest and "+2 more"
  local d = { kind = "craft", recipe = { output = 7 }, recipeID = 1, learned = true, mine = true, crafters = { "Jon" }, yield = 1, profession = "Testing",
    via = "AH", net = 5000, profit = 1000, cost = { total = 4000, parts = {
      { itemID = 1, count = 1, unit = 10, source = "AH" }, { itemID = 2, count = 1, unit = 20, source = "AH" },
      { itemID = 3, count = 1, unit = 300, source = "AH" }, { itemID = 4, count = 1, unit = 400, source = "Vendor" },
      { itemID = 5, count = 1, unit = 500, source = "AH" } } } }
  local oldTip = TIPLINES
  TIPLINES = {}
  local orig = c101.data
  c101.data = d
  c101._scripts.OnEnter(c101)
  c101.data = orig
  local t = table.concat(TIPLINES, "\n")
  ASSERT(t:find("+2 more", 1, true), "more materials: +N more")
  ASSERT(t:find("Bronze Bar", 1, true) and t:find("Copper Ore", 1, true) == nil, "three dearest materials only: " .. t)
  local n = select(2, t:gsub("\n", "")) + 1
  ASSERT(n <= 12, "row tooltip stays short: " .. n .. " lines")
  TIPLINES = oldTip
end
ASSERT(not tip:find("Gold/day", 1, true) and not tip:find("Flooded", 1, true), "no Gold/day or flooded text")
-- own sell-through
M.Data().sales[3] = { sold = 1, expired = 9, by = { Jon = { sold = 1, expired = 9 } } }
r101 = rowFor(101)
ASSERT(r101.poorSell, "under 30% of 5 or more: poor")
NS.RefreshUI(); c101 = cells(101)
ASSERT(c101.cells.listed:GetText():find("|cffff4040!|r", 1, true), "red marker in the Listed cell")
c101._scripts.OnEnter(c101)
ASSERT(table.concat(TIPLINES, "\n"):find("Listed 30 | you sold 1/10", 1, true), "tooltip: own sell-through replaces the estimate")
M.Data().sales[3] = { sold = 1, expired = 3, by = {} }
ASSERT(not rowFor(101).poorSell, "under 5 attempts: no mark")
M.Data().sales[3] = nil
-- shopping list: no sales-per-day warning, the listed quantity is shown
local row = rowFor(101)
local list = NS.ShoppingList(row, 20)
ASSERT(list.market == nil and list.marketInfo and list.marketInfo.listed == 30, "shopping list keeps the listed quantity only")
NS.ShowShoppingList(row, CraftRankFrame)
ASSERT(CraftRankShopFrame.tMarket == nil and CraftRankShopFrame:IsShown(), "the panel has no market line any more")
do
  local P = CraftRankShopFrame
  local function pl(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  ASSERT(pl(P.head:GetText()):find("^%d+x ") and pl(P.head:GetText()):find(NAMES[row.itemID], 1, true), "summary head: count and item: " .. pl(P.head:GetText()))
  ASSERT(P.tBuy:GetText() ~= "" and P.tSell:GetText() ~= "", "summary: to buy and sells for")
  ASSERT(P.tProfit:GetText():find("^|cff40ff40%+") or P.tProfit:GetText():find("^|cffff4040"), "profit is coloured: " .. P.tProfit:GetText())
  ASSERT(not P.tRecipe:IsShown(), "no recipe line for a learned craft")
  local n = 0
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, P)) do if l:IsShown() then n = n + 1 end end
  ASSERT(n > 0 and n <= 14, "the buy table has at most 14 lines: " .. n)
end
local before = #PRINTS
NS.PrintShoppingList(list)
ASSERT(not table.concat(PRINTS, "\n", before + 1):find("Market", 1, true), "the chat print has no market line")
-- item tooltip
NS.db.settings.tooltipLines = true
TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = 3 })
ASSERT(table.concat(TIPLINES, "\n"):find("Listed 30 | ~7/day", 1, true), "item tooltip market line: " .. table.concat(TIPLINES, "|"))
do
  local function hoverRaw(id) TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = id }); return TIPLINES end
  local plainOf = function(l) return (l:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  local joined = function(t) local o = {}; for i, l in ipairs(t) do o[i] = plainOf(l) end return table.concat(o, " / ") end
  local two = hoverRaw(3)
  ASSERT(#two == 2, "craft and market: two lines, " .. #two)
  ASSERT(plainOf(two[1]):find("^Craft | cost ") and plainOf(two[2]):find("^Listed 30 | ~7/day$"), "fixed order: craft then market: " .. joined(two))
  for _, l in ipairs(two) do ASSERT(plainOf(l):find("%S"), "no spacer or empty lines") end
  -- a vendor flip outranks the market line; the vendor price line only shows with Shift
  NS.db.vendorItems[3] = { price = 20, vendor = "Jon", zone = "Ironforge", limited = false }
  local flip = hoverRaw(3)
  ASSERT(#flip == 2 and plainOf(flip[1]):find("Craft | cost ") and plainOf(flip[2]):find("^Vendor flip | buy .*, profit %+"), "priority: craft, then vendor flip: " .. joined(flip))
  local oldShift = IsShiftKeyDown
  IsShiftKeyDown = function() return true end
  local all = hoverRaw(3)
  IsShiftKeyDown = oldShift
  ASSERT(#all == 4, "Shift shows every candidate: " .. joined(all))
  ASSERT(plainOf(all[3]):find("^Listed 30") and plainOf(all[4]):find("^Vendor | .*Jon, Ironforge"), "in fixed order: " .. joined(all))
  -- the vendor price is only a line when nothing else applies
  NS.db.vendorItems[3], NS.db.vendorItems[13] = nil, { price = 500, vendor = "Baker", zone = "Elwynn", limited = false }
  AH[13] = 100
  local lone = hoverRaw(13)
  ASSERT(#lone == 1 and plainOf(lone[1]):find("Vendor | "), "vendor price alone: " .. joined(lone))
  NS.db.vendorItems[13] = nil
  -- a losing craft is red
  RECIPES[101].out = 3
  AH[3] = 1
  NS.Prices.ClearCache()
  local loss = hoverRaw(3)
  ASSERT(loss[1]:find("profit |cffff4040%-"), "negative profit is red: " .. loss[1])
end
-- selftest and debug
AUCTION_SOLD_MAIL_SUBJECT = "x %s"; AUCTION_EXPIRED_MAIL_SUBJECT = "y %s"
C_AuctionHouse = { ReplicateItems = function() end, GetNumReplicateItems = function() return 0 end, GetReplicateItemInfo = function() end }
local all = table.concat(NS.SelfTest(), "\n")
ASSERT(all:find("PASS: market scan: C_AuctionHouse.ReplicateItems", 1, true), "selftest: replicate API")
ASSERT(all:find("PASS: market data: 2 scans", 1, true), "selftest: stored scans: " .. all)
ASSERT(all:find("PASS: mail: auction mail subject formats known", 1, true), "selftest: mail formats")
C_AuctionHouse = nil; AUCTION_SOLD_MAIL_SUBJECT = nil
found = table.concat(NS.SelfTest(), "\n")
ASSERT(found:find("SKIP: market scan: the replicate functions are missing", 1, true) and found:find("SKIP: mail: AUCTION_SOLD_MAIL_SUBJECT", 1, true), "selftest skips what is missing")
b = #PRINTS
SlashCmdList.CRAFTRANK("debug"); SlashCmdList.CRAFTRANK("market"); SlashCmdList.CRAFTRANK("scanmarket")
local out = table.concat(PRINTS, "\n", b + 1)
ASSERT(out:find("C_AuctionHouse.ReplicateItems: ", 1, true) and out:find("Market data: 2 scans", 1, true), "debug and /crank market")
SlashCmdList.CRAFTRANK("scanmarket clear")
ASSERT(#M.Data().snaps == 0, "scanmarket clear forgets the realm's data")
""")
print("ok: listed")

# migration of the 0.12.0 settings
L16 = mockenv.load()
L16.execute(r"""
CraftRankDB = { settings = { sortKey = "gold", sortDesc = true, hideLowVolume = true, minPerDay = 3 }, marketSortDone = true }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.settings.sortKey == "profit", "Gold/day sort moves to profit")
ASSERT(NS.db.settings.hideLowVolume == nil and NS.db.settings.minPerDay == nil and NS.db.marketSortDone == nil, "the volume settings are removed")
ASSERT(NS.db.settings.minListed == 500, "Min listed default added")
NS.db.settings.sortKey = "profit"
NS.db.market = nil
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.Market.Info(3) == nil and type(NS.db.market) == "table", "a missing market table is created")
ASSERT(NS.db.settings.sortKey == "profit", "an explicit profit sort stays")
""")
L17 = mockenv.load()
L17.execute(r"""
CraftRankDB = { settings = { sortKey = "market", minListed = 7 }, market = { Realm = { snaps = "bad", sellers = 5, sales = { [3] = "x" }, mails = { a = 1 } } } }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.settings.sortKey == "listed" and NS.db.settings.minListed == 7, "the Market sort key becomes Listed, a saved limit stays")
ASSERT(NS.Market.Info(3) == nil and NS.Market.Sold(3) == nil, "damaged market data is repaired and ignored")
NS.Market.ProcessMail()
NS.Market.Stats()
ASSERT(NS.Rank ~= nil, "still works")
""")
L18 = mockenv.load()
L18.execute(r"""
CraftRankDB = { settings = { sortKey = "seen" } }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.settings.sortKey == "seen", "Seen sorting still exists")
""")
print("ok: market migration")

