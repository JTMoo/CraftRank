# ---- R10.3 own scan: absent items are listed 0, relevant set, price maths, price source, AH tab, throttle
L25 = mockenv.load()
L25.execute(r"""
print("=== round 10: own scan, prices and the AH tab")
CRAFTRANK_RAISE = true
-- no AuctionHouseFrame yet: nothing is created and nothing breaks
Fire("ADDON_LOADED", "CraftRank")
Fire("AUCTION_HOUSE_SHOW"); RunTimers()
ASSERT(NS.AHTab.Ensure() == false and CraftRankAHTab == nil and CraftRankAHPage == nil, "without AuctionHouseFrame no tab is created")
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
local M = NS.Market
-- ---- price maths
local function P(us, qs) local l, r = M.PriceOf(us, qs); return l, r end
local l, r = P({ 100 }, { 1 })
ASSERT(l == 100 and r == 100, "one listing")
l, r = P({ 1, 100, 105, 110 }, { 1, 1, 1, 1 })
ASSERT(l == 1 and r == 100, "a 1c listing among 100c ones is an outlier: low " .. l .. ", price " .. r)
l, r = P({ 100, 100, 100, 900, 900, 900, 900, 900, 900, 900 }, { 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 })
ASSERT(r == 100, "a dear tail does not move the price: " .. r)
l, r = P({ 50, 60, 200 }, { 1000, 5, 3 })
ASSERT(l == 50 and r == 50, "a big cheap stack is the market: " .. r)
l, r = P({ 300, 100, 200, 250, 120 }, { 1, 1, 1, 1, 1 })
ASSERT(l == 100 and r == 100, "unsorted input: the cheapest 15% of five single units is one listing: " .. r)
l, r = P({ 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119 }, { 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 })
ASSERT(r == 101, "15% of 20 units is 3, median of 100, 101, 102 is 101: " .. r)
ASSERT(M.PriceOf({}, {}) == nil, "no listings: no price")
-- bid-only listings (buyout 0) never get a unit price: see the scan below

-- ---- the relevant set (bundled recipes of every profession on, as for a normal player)
NS.db.settings.includeUnlearned, NS.db.settings.unlearnedAll = true, true
local set = M.Relevant(true)
local n = M.RelevantCount()
ASSERT(set[2320] and set[2880] and set[159], "vendor goods (common thread, flux, water) are tracked")
local recipeOutputs, reagents = 0, 0
for spell, e in pairs(NS.PooledRecipes()) do
  if set[e.recipe.output] then recipeOutputs = recipeOutputs + 1 end
  for _, slot in ipairs(e.recipe.reagents) do for _, id in ipairs(slot.items) do if set[id] then reagents = reagents + 1 end end end
end
local pool = 0
for _ in pairs(NS.PooledRecipes()) do pool = pool + 1 end
ASSERT(pool > 1000 and recipeOutputs >= pool - 5, "every bundled recipe output is tracked (" .. recipeOutputs .. " of " .. pool .. ")")
local vend = 0
for _, id in ipairs(NS.VendorDB.AllItems()) do if not set[id] then vend = vend + 1 end end
ASSERT(vend == 0, "every vendor item is tracked, profitable or not")
NS.db.settings.includeUnlearned = false
local small = NS.Market.RelevantCount() -- cached 60 s, so ask again forcing
M.Relevant(true); small = M.RelevantCount()
NS.db.settings.includeUnlearned = true
M.Relevant(true)
ASSERT(small < n, "without Include unlearned the set shrinks (" .. small .. " < " .. n .. ")")
print("relevant set: " .. n .. " items")

-- ---- a scan through the real path
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
REPL, REPLCALLS, REFUSE = {}, 0, false
local function E(id, count, buyout, owner) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, true } end
C_AuctionHouse = {
  ReplicateItems = function() REPLCALLS = REPLCALLS + 1; if REFUSE then error("throttled") end end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i) return table.unpack(REPL[i], 1, 18) end,
}
ASSERT(M.Info(2320) == nil and M.Info(159) == nil and not M.HasPrices(), "before any scan: no data (the '?')")
ASSERT(NS.Prices.SourceName() == nil or NS.Prices.SourceName() == "Auctioneer (AucAdvanced API)", "no scan prices yet")
NS.db.settings.autoScan = false -- manual scans here; auto-scan has its own section
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); Advance(1)
-- the AH tab and its page
local page, tab = CraftRankAHPage, CraftRankAHTab
ASSERT(page and tab and not page:IsShown(), "tab and page exist, page hidden")
ASSERT(tab._text == "CraftRank" and tab:GetParent() == CraftRankAHTabHolder and CraftRankAHTabHolder:GetParent() == AuctionHouseFrame, "tab says CraftRank and sits under CraftRank's own holder, a child of the AH frame")
ASSERT(page:GetParent() == AuctionHouseFrame, "page belongs to the AH frame")
ASSERT(type(AuctionHouseFrame.Tabs) ~= "table", "Blizzard's Tabs table is left alone (no tab added to it)")
ASSERT(NS.AHTab.Ensure() == true, "Ensure is idempotent")
local scanBtn = CraftRankAHScanButton
tab._scripts.OnClick(tab)
ASSERT(page:IsShown(), "click on the tab shows the page")
local function pageText(needle) return FindByText(page, needle) end
ASSERT(pageText("Scan auction house") ~= nil and pageText("Open CraftRank") ~= nil and pageText("No scan yet") ~= nil, "big scan button, open button, no scan yet text")
AuctionHouseFrame:SetDisplayMode("Buy")
ASSERT(not page:IsShown(), "a Blizzard tab (SetDisplayMode) hides the page again")
tab._scripts.OnClick(tab)
ASSERT(page:IsShown(), "shown again")
AuctionHouseFrame:Hide()
ASSERT(not page:IsShown(), "closing the AH hides it")
AuctionHouseFrame:Show(); Advance(1); tab._scripts.OnClick(tab)
-- open CraftRank
CraftRankAHOpenButton._scripts.OnClick(CraftRankAHOpenButton)
ASSERT(CraftRankFrame and CraftRankFrame:IsShown(), "Open CraftRank opens the window")

-- throttle path 1: the game refuses
REFUSE = true
local b = #PRINTS
scanBtn._scripts.OnClick(scanBtn)
ASSERT(M.Notice() and M.Notice():find("refused", 1, true) and pageText("refused") ~= nil and pageText("refused"):IsShown(), "refused: notice on the page: " .. tostring(M.Notice()))
ASSERT(not M.Waiting(), "not waiting after a refusal")
REFUSE = false
-- throttle path 2: no answer
scanBtn._scripts.OnClick(scanBtn)
ASSERT(M.Waiting() and not scanBtn:IsEnabled() and scanBtn._text:find("Waiting", 1, true), "waiting: button disabled and says so: " .. scanBtn._text)
Advance(5)
ASSERT(pageText("Waiting for the AH... ") ~= nil, "waiting seconds on the page")
Advance(M.TIMEOUT)
ASSERT(not M.Waiting() and M.Notice():find("No answer", 1, true) and not M.Notice():find("15", 1, true), "timeout notice, neutral wording: " .. M.Notice())
ASSERT(scanBtn:IsEnabled() and scanBtn._text == "Scan auction house", "button usable again")

-- the scan: Coarse Thread listed (with an outlier and a bid-only listing), Weak Flux, an item nobody tracks
local W = 1000
REPL = { E(2320, 1, 5, "A"), E(2320, 20, 2000, "B"), E(2320, 20, 2100, "C"), E(2320, 10, 1100, "D"), E(2320, 5, 0, "E"),
         E(2880, 5, 500, "A"), E(99999, 3, 30, "Z") }
M.CHUNK = 2; M.INGEST_LISTINGS = 3
SERVERTIME = 1000000
local states, origUpdate = {}, NS.AHTabUpdate
NS.AHTabUpdate = function() local p = M.Progress(); if p then states[p.state] = (states[p.state] or 0) + 1 end; origUpdate() end
scanBtn._scripts.OnClick(scanBtn)
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3)
Advance(10)
NS.AHTabUpdate = origUpdate
local sawStoring = (states.storing or 0) >= 2
ASSERT((states.reading or 0) >= 2, "progress updates while reading: " .. tostring(states.reading))
ASSERT(not M.Scanning(), "scan done")
ASSERT(sawStoring, "the price step is its own chunked phase over several frames: " .. tostring(states.storing))
local info = M.Info(2320)
ASSERT(info.listed == 56 and info.auctions == 5 and info.sellers == 5 and info.low == 5 and not info.zero, "listed counts with the bid-only listing: " .. tostring(info.listed))
local price, at = M.Price(2320)
ASSERT(price == 100, "robust price ignores the 5c outlier (listing under 40% of the lower quartile) and the bid-only listing: " .. tostring(price))
ASSERT(M.Price(2880) == 100, "one listing: its unit price")
local z = M.Info(159)
ASSERT(z and z.listed == 0 and z.zero and z.t == 1000000, "Refreshing Spring Water was not listed: 0 with the scan's time, not '?'")
local zz = M.Info(555555)
ASSERT(zz and zz.listed == 0, "any item the scan did not see is 0 (the list is complete)")
ASSERT(M.Info(99999) and M.Info(99999).listed == 0, "an item nobody tracks is not stored: 0")
local snap = M.Data().snaps[1]
ASSERT(snap.items[159] == nil and snap.items[99999] == nil and snap.items[2320] ~= nil, "snapshots only hold items that were listed")
local st = M.Stats()
ASSERT(st.items == 2 and st.tracked > 2000 and st.priced == 2, "stats: " .. st.items .. " listed, " .. st.tracked .. " tracked, " .. st.priced .. " priced")
ASSERT(pageText("Last scan ") ~= nil and pageText("2 items listed") ~= nil, "the page shows the last scan and the counts")

-- ---- history and smoothing
local function scanAt(t, listing) REPL = listing; SERVERTIME = t; scanBtn._scripts.OnClick(scanBtn); Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(5) end
scanAt(1000000 + 2 * 3600, { E(2880, 1, 200, "A") })
local ph = M.PriceHistory(2880)
ASSERT(#ph.history == 2 and ph.history[1].price == 100 and ph.history[2].price == 200, "history: two scans")
ASSERT(ph.smoothed == 165, "smoothed: 0.65 * 200 + 0.35 * 100 = 165: " .. ph.smoothed)
scanAt(1000000 + 4 * 3600, { E(2880, 1, 1000, "A") })
ASSERT(M.Price(2880) == 1000, "a jump of more than 2.5x replaces the smoothed value: " .. M.Price(2880))
for i = 1, 8 do scanAt(1000000 + (4 + i) * 3600, { E(2880, 1, 1000 + i, "A") }) end
ASSERT(#M.PriceHistory(2880).history == M.PRICE_HIST, "history is capped at " .. M.PRICE_HIST)
ASSERT(M.Price(2320) ~= nil, "the thread price (not listed in later scans) is still there")
-- an item that vanished: Info says 0 at the newest scan
ASSERT(M.Info(2320).listed == 0 and M.Info(2320).zero, "sold out since: listed 0 now (old entry not shown as current)")

-- ---- price source preference
local origAuc = AucAdvanced
AucAdvanced = { API = { GetMarketValue = function(link) if link == "item:2880" then return 777, 40 end end } }
NS.Prices.ClearCache()
ASSERT(NS.Prices.AH(2880) == 777 and NS.Prices.SourceOf(2880) == "Auctioneer (AucAdvanced API)", "default: the price addon first")
ASSERT(NS.Prices.AH(2320) == M.Price(2320) and NS.Prices.SourceOf(2320) == "CraftRank scan", "an item the addon has no price for falls back to the scan")
ASSERT(NS.Prices.SourceText(2880) == "Price: Auctioneer (AucAdvanced API)", "source text of the addon: " .. tostring(NS.Prices.SourceText(2880)))
ASSERT(NS.Prices.SourceText(2320):find("^Price: CraftRank scan, "), "source text of the scan has its age: " .. tostring(NS.Prices.SourceText(2320)))
NS.db.settings.preferScan = true; NS.Prices.ClearCache()
ASSERT(NS.Prices.AH(2880) == M.Price(2880) and NS.Prices.SourceOf(2880) == "CraftRank scan", "CraftRank scan first")
ASSERT(NS.Prices.SourceName() == "CraftRank scan, Auctioneer (AucAdvanced API)", "source list order follows the setting: " .. NS.Prices.SourceName())
ASSERT(NS.Prices.UsesScan() and NS.Prices.Age() == M.ScanAge(), "price age is the scan time")
NS.db.settings.preferScan = false; NS.Prices.ClearCache()
ASSERT(not NS.Prices.UsesScan(), "addon first: the age is the addon's")
AucAdvanced = nil; NS.Prices.ClearCache()
ASSERT(NS.Prices.AddonName() == nil and NS.Prices.UsesScan() and NS.Prices.SourceOf(2880) == "CraftRank scan", "no price addon: the scan is used automatically")
ASSERT(NS.Prices.Stamp() == false, "nothing to fingerprint without an addon")
SlashCmdList.CRAFTRANK("source addon")
ASSERT(NS.db.settings.preferScan == false, "/crank source addon")
SlashCmdList.CRAFTRANK("source scan")
ASSERT(NS.db.settings.preferScan == true, "/crank source scan")
SlashCmdList.CRAFTRANK("source addon")
AucAdvanced = origAuc
-- the option
OPT = FindByText(CraftRankOptionsFrame, "CraftRank's own scan first")
ASSERT(OPT ~= nil, "options page has the price source choice")

-- ---- rows show the source in their tooltip
NS.db.settings.mode = "flips"
NS.Prices.ClearCache()
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local rowHover
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, CraftRankFrame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == 2880 then rowHover = rf end
end
if rowHover then
  TIPLINES = {}; rowHover._scripts.OnEnter(rowHover)
  ASSERT(table.concat(TIPLINES, "\n"):find("Price: CraftRank scan, ", 1, true), "flip tooltip names the price source")
end
NS.db.settings.mode = "crafts"
print("ok: own scan, prices and the AH tab")
""")
print("ok: own scan block")

