# ---- R10.1 Vendor flips tab: tabs, columns, filters, sorting, actions, migration
L20 = mockenv.load()
L20.execute(r"""
print("=== round 10: vendor flips tab")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local s = NS.db.settings
ASSERT(s.flipFaction == nil and s.flipContinent == false and s.flipMinProfit == 0 and s.flipMinListed == 0
  and s.flipSortKey == "profit" and s.flipSortDesc == true and s.mode == "crafts", "flip tab defaults (no faction setting: the other faction is never used)")
-- controlled vendor data
local origGet, origAll, origWhere, origPin = NS.VendorDB.Get, NS.VendorDB.AllItems, NS.VendorDB.Where, NS.VendorDB.Pin
local FLIPS = {
  [3] = { unit = 100, vendors = { { name = "Alice", faction = "Alliance", dist = 50, zone = "Elwynn", sameContinent = true } } },
  [4] = { unit = 100, vendors = { { name = "Gruk", faction = "Horde", dist = 10, zone = "Durotar", sameContinent = true } } },
  [5] = { unit = 500, limited = true, stock = 7, vendors = { { name = "Overseas", faction = "Alliance", continentName = "Kalimdor Test", zone = "Teldrassil", sameContinent = false } } },
  [7] = { unit = 1000, vendors = { { name = "Mid", faction = "Alliance", dist = 1200, zone = "Westfall", sameContinent = true },
                                   { name = "Joe", dist = 3000, zone = "Duskwood", sameContinent = true } } },
  [10] = { unit = 1500, limited = true, vendors = { { name = "Alice", faction = "Alliance", dist = 50, zone = "Elwynn", sameContinent = true } } },
}
NS.VendorDB.Get = function(id)
  local f = FLIPS[id]
  if f then
    -- like the real lookup: nothing when every vendor is of the other faction
    local ok = false
    for _, w in ipairs(f.vendors) do if NS.FactionAllows(w.faction) then ok = true end end
    if not ok then return nil end
    return { itemID = id, unit = f.unit, limited = f.limited, stock = f.stock, source = "Forever", npcs = {} }
  end
  return origGet(id)
end
NS.VendorDB.AllItems = function() local o = {} for id in pairs(FLIPS) do o[#o + 1] = id end return o end
NS.VendorDB.Where = function(info)
  local f = FLIPS[info.itemID]
  if not f then return origWhere(info) end
  local o = {}
  for _, w in ipairs(f.vendors) do if NS.FactionAllows(w.faction) then o[#o + 1] = setmetatable({}, { __index = w }) end end
  return o
end
local function ids(rows) local o = {} for _, r in ipairs(rows) do o[#o + 1] = r.itemID end return table.concat(o, ",") end

-- ranking and the shared / flip filters
s.hideRare = false; s.onlyProfitable = false
local rows, skipped, hidden, cut = NS.RankFlips()
ASSERT(ids(rows) == "7,5,3,10" and cut.away == 0, "default: the Horde-only item is not offered to an Alliance player, profit order: " .. ids(rows))
ASSERT(rows[1].near.name == "Mid" and rows[1].dist == 1200 and rows[2].dist == nil, "the nearest vendor and its distance sit on the row")
-- a Horde player: never the Alliance vendors, neutral ones stay
FACTION = "Horde"
rows = NS.RankFlips()
ASSERT(ids(rows) == "7,4" and rows[1].near.name == "Joe", "a Horde player gets the neutral vendor of item 7 and the Horde item, never an Alliance vendor: " .. ids(rows))
for _, r in ipairs(rows) do for _, w in ipairs(r.where) do ASSERT(w.faction ~= "Alliance", "no Alliance vendor on any flip row of a Horde player") end end
FACTION = "Alliance"
s.flipContinent = true
rows, _, _, cut = NS.RankFlips()
ASSERT(ids(rows) == "7,3,10" and cut.away == 1, "My continent only drops the overseas item: " .. ids(rows))
s.flipContinent = false
s.flipMinProfit = 200
rows, _, _, cut = NS.RankFlips()
ASSERT(ids(rows) == "7,5" and cut.profit == 2, "Min profit 200 keeps 7 and 5: " .. ids(rows))
s.flipMinProfit = 0
s.onlyProfitable = true
ASSERT(ids((NS.RankFlips())) == "7,5,3", "Only profitable is shared with the flips tab")
s.onlyProfitable = false
-- Min listed (its own setting; with a scan, an item that is not on the AH has 0 listed)
local M = NS.Market
M.Ingest({ [3] = { n = 2, q = 30, ns = 2, low = 90, sellers = { A = 30 } }, [5] = { n = 5, q = 300, ns = 3, low = 800, sellers = { A = 300 } } }, { [3] = true, [5] = true }, 1000000)
s.minListed = 0; s.flipMinListed = 100
rows, _, _, cut = NS.RankFlips()
ASSERT(ids(rows) == "5" and cut.listed == 3, "flips Min listed hides 3 (30 listed) and the items the scan did not see (0 listed), keeps 5: " .. ids(rows))
s.flipMinListed = 0; s.minListed = 5000
ASSERT(ids((NS.RankFlips())) == "7,5,3,10", "the crafts Min listed does not touch flips")
s.minListed = 100
-- the vendors an open merchant sells ignore the tab filters
rows = NS.RankFlips({ 4 })
ASSERT(ids(rows) == "", "`only` (the merchant in front of you) never offers an item only the other faction sells")
rows = NS.RankFlips({ 5 })
ASSERT(ids(rows) == "5", "`only` skips the continent filter")

-- window: tabs instead of the Show button
SlashCmdList.CRAFTRANK("")
local frame = CraftRankFrame
ASSERT(FindByText(frame, "Show: Crafts") == nil and FindByText(frame, "Show: Vendor flips") == nil, "the Show button is gone")
ASSERT(CraftRankFrameTab1 and CraftRankFrameTab2 and CraftRankFrameTab1._text == "Crafts" and CraftRankFrameTab2._text == "Vendor flips", "two tabs")
ASSERT(CraftRankFrameTab3 and CraftRankFrameTab3._text == "Leveling", "the third tab")
ASSERT(CraftRankFrameTab4 and CraftRankFrameTab4._text == "Cooldowns", "the fourth tab")
ASSERT(frame.numTabs == 4 and frame.selectedTab == 1 and not CraftRankFrameTab1:IsEnabled() and CraftRankFrameTab2:IsEnabled(), "Crafts is selected")
local function shownHeaders()
  local o = {}
  for _, b in ipairs(FindAll(function(f) return f.text ~= nil and f.arrow ~= nil and f:IsShown() end, frame)) do o[#o + 1] = b.text:GetText() end
  table.sort(o)
  return table.concat(o, ",")
end
ASSERT(shownHeaders() == "Cost,Item,Listed,Margin,Profession,Profit,Seen,Sells for", "crafts columns: " .. shownHeaders())
CraftRankFrameTab2:Click()
ASSERT(s.mode == "flips" and frame.selectedTab == 2 and CraftRankFrameTab1:IsEnabled() and not CraftRankFrameTab2:IsEnabled(), "clicking the tab selects vendor flips")
ASSERT(shownHeaders() == "AH,Buy,Distance,Item,Listed,Margin,Profit,Stock,Vendor", "flips columns: " .. shownHeaders())
local function rowOf(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == id then return rf end
  end
end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A[^|]*|a", "")) end
local r7 = rowOf(7)
ASSERT(r7.cells.vendor:IsShown() and r7.cells.dist:IsShown() and r7.cells.stock:IsShown() and not r7.cells.prof:IsShown() and not r7.cells.seen:IsShown(), "row cells follow the tab")
ASSERT(plain(r7.cells.vendor:GetText()) == "Mid" and r7.cells.vendor:GetText():find("|cff4080ff", 1, true), "Vendor: nearest, Alliance blue")
ASSERT(plain(r7.cells.dist:GetText()) == "~1.2k yd", "Distance: " .. plain(r7.cells.dist:GetText()))
ASSERT(plain(r7.cells.cost:GetText()) == "0g10s00c" and plain(r7.cells.sell:GetText()) == "0g38s00c" and plain(r7.cells.profit:GetText()) == "0g28s00c", "Buy, AH after the cut, profit")
ASSERT(plain(r7.cells.stock:GetText()) == "unlimited", "unlimited stock")
ASSERT(plain(rowOf(5).cells.stock:GetText()) == "7 (L)" and plain(rowOf(5).cells.dist:GetText()) == "Kalimdor Test", "limited stock with a count, other continent named")
ASSERT(plain(rowOf(10).cells.stock:GetText()) == "(L)", "limited stock of unknown size")
ASSERT(plain(rowOf(3).cells.listed:GetText()) == "30" and plain(r7.cells.listed:GetText()) == "0", "Listed column: 0 for an item the scan did not see")
ASSERT(rowOf(4) == nil, "the Horde vendor item is not listed")
-- filter widgets of the tab
local function checkFor(key) for _, c in ipairs(FindAll(function(f) return f.key == key and f.label ~= nil end, frame)) do return c end end
NS.ShowSettings() -- the flip filters are in the settings panel; the page itself keeps the search only
local setBoxes = CraftRankSettingsFrame.boxes
ASSERT(checkFor("flipFaction") == nil and checkFor("flipContinent"):IsShown() and checkFor("onlyProfitable"):IsShown() and checkFor("hideRare"):IsShown(), "flip filters and the shared ones are in the settings panel")
ASSERT(frame.minListedBox:IsShown() and not frame.minListedHint:IsShown() and not frame.profDropdown:IsShown() and frame.searchBox:IsShown(), "the Vendor flips page keeps the search and its own Min listed")
ASSERT(setBoxes.flipMinProfit:IsShown() and setBoxes.flipMinListed == nil, "Min profit is in the settings panel, Min listed on the page")
checkFor("flipContinent"):SetChecked(true); checkFor("flipContinent"):Click()
ASSERT(s.flipContinent == true and rowOf(5) == nil, "ticking My continent only is stored and applied")
s.flipContinent = false; NS.RefreshUI()
-- search is shared
frame.searchBox:SetText("bronze")
ASSERT(rowOf(5) ~= nil and rowOf(7) == nil, "search filters flips")
frame.searchBox:SetText("")
-- Min profit box
local mp = setBoxes.flipMinProfit
mp:SetText("1g 50s"); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 15000 and mp:GetText() == "1g 50s", "Min profit parses 1g 50s")
ASSERT(rowOf(7) == nil and rowOf(5) == nil, "and filters the list (every flip earns less than 1g 50s)")
mp:SetText("20s"); mp._scripts.OnEnterPressed(mp)
ASSERT(rowOf(7) ~= nil and rowOf(5) == nil and rowOf(3) == nil, "20s keeps only the 28s flip")
mp:SetText("50"); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 5000 and mp:GetText() == "50s", "a plain number is silver")
mp:SetText("zzz"); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 5000 and mp:GetText() == "50s", "invalid text goes back")
mp:SetText(""); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 0 and mp:GetText() == "0", "empty means 0 (off)")
mp._focus = true; mp:SetText("typi"); NS.Refilter()
ASSERT(mp:GetText() == "typi", "a refresh never overwrites what is being typed")
mp._focus = false; mp:SetText("0"); mp._scripts.OnEnterPressed(mp)
local fl = frame.minListedBox
local craftsMin = s.minListed
ASSERT(fl:GetText() == tostring(s.flipMinListed), "on Vendor flips the page box shows the flips value")
fl:SetText("100"); fl._scripts.OnEnterPressed(fl)
ASSERT(s.flipMinListed == 100 and s.minListed == craftsMin and rowOf(3) == nil and rowOf(5) ~= nil, "flips Min listed is its own setting")
fl:SetText("0"); fl._scripts.OnEnterPressed(fl)
local function status() return NS.StatusText() end
s.flipMinProfit = 200; NS.RefreshUI()
ASSERT(status():find("2 hidden (under 2s profit)", 1, true), "status line counts what Min profit hides: " .. status())
s.flipMinProfit = 0; NS.RefreshUI()
-- sorting: own columns and direction per tab
local function header(title)
  for _, b in ipairs(FindAll(function(f) return f.text ~= nil and f.arrow ~= nil and f:IsShown() end, frame)) do
    if b.text:GetText() == title then return b end
  end
end
local function order() local o = {} for _, d in ipairs(NS.RankFlips()) do o[#o + 1] = d.itemID end return table.concat(o, ",") end
local function shownOrder()
  local o = {}
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and rf.data then o[#o + 1] = rf.cells.rank:GetText() .. ":" .. rf.data.itemID end
  end
  table.sort(o, function(a, b) return tonumber(a:match("^(%d+)")) < tonumber(b:match("^(%d+)")) end)
  for i, v in ipairs(o) do o[i] = v:match(":(%d+)") end
  return table.concat(o, ",")
end
ASSERT(shownOrder() == "7,5,3,10", "default sort: profit, highest first: " .. shownOrder())
ASSERT(s.flipSortKey == "profit" and s.sortKey == "profit", "separate sort settings")
header("Distance"):Click()
ASSERT(s.flipSortKey == "dist" and s.flipSortDesc == false and s.sortKey == "profit", "Distance starts nearest first and leaves the crafts sort alone")
ASSERT(shownOrder() == "3,10,7,5", "nearest first, unknown distance last: " .. shownOrder())
header("Distance"):Click()
ASSERT(shownOrder() == "7,3,10,5", "click again reverses, unknown still last: " .. shownOrder())
header("Vendor"):Click()
ASSERT(s.flipSortKey == "vendor" and s.flipSortDesc == false and shownOrder() == "3,10,7,5", "Vendor sorts by name: " .. shownOrder())
header("Stock"):Click()
ASSERT(s.flipSortKey == "stock" and s.flipSortDesc == true and shownOrder() == "7,3,5,10", "Stock: unlimited first, then counts, unknown last: " .. shownOrder())
header("Stock"):Click()
ASSERT(shownOrder() == "5,7,3,10", "Stock reversed, unknown still last: " .. shownOrder())
header("Buy"):Click()
ASSERT(s.flipSortKey == "cost" and s.flipSortDesc == true and shownOrder() == "10,7,5,3", "Buy: dearest first: " .. shownOrder())
header("Margin"):Click()
ASSERT(s.flipSortKey == "margin" and shownOrder() == "7,3,5,10", "Margin: " .. shownOrder())
header("Profit"):Click()
ASSERT(s.flipSortKey == "profit" and shownOrder() == "7,5,3,10", "back to Profit")

-- click actions
local pinned = {}
NS.VendorDB.Pin = function(w, label) pinned[#pinned + 1] = w.name .. "/" .. tostring(label) end
r7 = rowOf(7)
r7._scripts.OnClick(r7, "LeftButton")
ASSERT(pinned[1] == "Mid/Gadget", "left-click pins the nearest vendor: " .. tostring(pinned[1]))
r7._scripts.OnClick(r7, "LeftButton")
r7._scripts.OnClick(r7, "LeftButton")
ASSERT(pinned[2] == "Joe/Gadget" and pinned[3] == "Mid/Gadget", "click again cycles through the vendors")
IsShiftKeyDown = function() return true end
local linked
local origInsert = NS.InsertLink
NS.InsertLink = function(id) linked = id end
r7._scripts.OnClick(r7, "LeftButton")
IsShiftKeyDown = function() return false end
NS.InsertLink = origInsert
ASSERT(linked == 7 and #pinned == 3, "shift-click links the item and does not pin")
-- tooltip
r7._scripts.OnEnter(r7)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Gadget", 1, true) and tip:find("Buy", 1, true) and tip:find("AH (after cut)", 1, true) and tip:find("+0g28s00c", 1, true), "tooltip: name, buy, AH after the cut, profit: " .. tip)
ASSERT(tip:find("seen 2x", 1, true) and tip:find("rarely seen", 1, true), "tooltip: seen count")
ASSERT(tip:find("Mid", 1, true) and tip:find("Westfall, ~1.2k yd", 1, true) and tip:find("Joe", 1, true), "tooltip lists the vendors with distance")
ASSERT(tip:find("Suggested", 1, true) and tip:find("Click: pin a vendor", 1, true), "tooltip: buy hint and click hint")
ASSERT(not tip:find("Check AH volume", 1, true), "compact: no long advice lines")
local r3 = rowOf(3)
r3._scripts.OnEnter(r3)
tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Listed 30", 1, true) and tip:find("Click: pin the vendor", 1, true) and not tip:find("+%d more"), "single vendor, listed quantity shown")
-- back to crafts: the craft columns come back
CraftRankFrameTab1:Click()
ASSERT(s.mode == "crafts" and shownHeaders() == "Cost,Item,Listed,Margin,Profession,Profit,Seen,Sells for", "crafts columns are back: " .. shownHeaders())
ASSERT(frame.minListedBox:IsShown() and frame.profDropdown:IsShown(), "the craft page filters are back")
-- the escape: mode set elsewhere is picked up by the next refresh
s.mode = "flips"; NS.RefreshUI()
ASSERT(frame.selectedTab == 2 and shownHeaders():find("Distance", 1, true), "a mode change by code selects the tab")
s.mode = "crafts"; NS.RefreshUI()
-- empty state of the tab
local origAuc = AucAdvanced
AucAdvanced = nil
local keepPx = NS.Market.Data().px
NS.Market.Data().px = {}; NS.Prices.ClearCache()
s.mode = "flips"; NS.RefreshUI()
local empty = ONBOARD(frame)
ASSERT(empty and empty:find("Scan the AH with CraftRank", 1, true) and empty:find("Vendor data:", 1, true) and not empty:find("Recipes stored", 1, true), "flips checklist: price addon, AH prices, vendor data")
AucAdvanced = origAuc
NS.Market.Data().px = keepPx; NS.Prices.ClearCache()
s.mode = "crafts"; NS.RefreshUI()
NS.VendorDB.Get, NS.VendorDB.AllItems, NS.VendorDB.Where, NS.VendorDB.Pin = origGet, origAll, origWhere, origPin
""")
print("ok: vendor flips tab")

L21 = mockenv.load()
L21.execute(r"""
-- money typed into the Min profit box
ASSERT(NS.ParseMoney("1g 50s") == 15000 and NS.ParseMoney("1g50s30c") == 15030 and NS.ParseMoney("2g") == 20000, "ParseMoney g s c")
ASSERT(NS.ParseMoney("50") == 5000 and NS.ParseMoney("1.5g") == 15000 and NS.ParseMoney("30C") == 30, "a plain number is silver, decimals and capitals work")
ASSERT(NS.ParseMoney("") == 0 and NS.ParseMoney("  ") == 0, "empty is 0")
ASSERT(NS.ParseMoney("abc") == nil and NS.ParseMoney("-5") == nil and NS.ParseMoney("1x") == nil and NS.ParseMoney("g") == nil, "not money is nil")
ASSERT(NS.ParseMoney("99999999999999g") == nil, "absurd amounts are refused")
ASSERT(NS.MoneyInput(0) == "0" and NS.MoneyInput(15000) == "1g 50s" and NS.MoneyInput(10001) == "1g 1c" and NS.MoneyInput(5000) == "50s" and NS.MoneyInput(nil) == "0", "MoneyInput")
ASSERT(NS.ParseMoney(NS.MoneyInput(12345)) == 12345, "round trip")
""")
print("ok: money input")

# migration: the old Show button's mode becomes the selected tab
for label, pre, mode, key, desc in (
    ("flips mode keeps its sort", 'CraftRankDB = { settingsVersion = 2, settings = { mode = "flips", sortKey = "prof", sortDesc = false } }', "flips", "vendor", False),
    ("flips mode with a crafts-only key", 'CraftRankDB = { settingsVersion = 2, settings = { mode = "flips", sortKey = "seen" } }', "flips", "profit", True),
    ("crafts mode", 'CraftRankDB = { settingsVersion = 2, settings = { mode = "crafts", sortKey = "cost" } }', "crafts", "profit", True),
    ("garbage mode", 'CraftRankDB = { settings = { mode = 5 } }', "crafts", "profit", True),
    ("a migrated profile is left alone", 'CraftRankDB = { settingsVersion = 3, settings = { mode = "flips", flipSortKey = "stock", flipSortDesc = false, sortKey = "prof" } }', "flips", "stock", False),
):
    L = mockenv.load()
    L.execute(pre + '\nFire("ADDON_LOADED", "CraftRank")')
    L.execute('local s = NS.db.settings; ASSERT(s.mode == "%s" and s.flipSortKey == "%s" and (s.flipSortDesc ~= false) == %s and NS.db.settingsVersion == 7, "migration: %s: " .. tostring(s.mode) .. " " .. tostring(s.flipSortKey))' % (
        mode, key, str(desc).lower(), label))
    L.execute('local s = NS.db.settings; ASSERT(s.flipFaction == nil and s.flipContinent == false and s.flipMinProfit == 0 and s.flipMinListed == 0, "migration: flip filter defaults")')
# a saved flips tab opens on it
L = mockenv.load()
L.execute('CraftRankDB = { settingsVersion = 3, settings = { mode = "flips" } }\nFire("ADDON_LOADED", "CraftRank")\nSlashCmdList.CRAFTRANK("")\nASSERT(CraftRankFrame.selectedTab == 2 and not CraftRankFrameTab2:IsEnabled(), "the window opens on the saved tab")')
print("ok: flips migration")

