# ---- 0.19.0: auto-scan when the AH opens, sold / expired / reposted auctions between two scans
L19 = mockenv.load()
L19.execute(r"""
print("=== 0.19.0: auto-scan and sell-through")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
TIME = 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); TIME = NOW; e.fn()
  end
  NOW = target; TIME = NOW
end
Fire("TRADE_SKILL_SHOW"); Advance(10)
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
REPL, REPLCALLS, TLCALLS, HAS_TL = {}, 0, 0, true
-- an auction: item, count, buyout, owner, time-left band (raw value the client gives)
local function E(id, count, buyout, owner, band) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, true, tl = band } end
C_AuctionHouse = {
  ReplicateItems = function() REPLCALLS = REPLCALLS + 1 end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i) return table.unpack(REPL[i], 1, 18) end,
}
C_AuctionHouse.GetReplicateItemTimeLeft = function(i) TLCALLS = TLCALLS + 1; return REPL[i].tl end
local M = NS.Market
local s = NS.db.settings
ASSERT(s.autoScan == false and s.autoScanGap == 15, "defaults: auto-scan off, 15 minutes")
local T0 = 5000000
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
local function openAH() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end
local function closeAH() AuctionHouseFrame:Hide(); Fire("AUCTION_HOUSE_CLOSED") end
local function finishScan() Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(10) end
REPL = { E(3, 5, 400, "A", 3), E(4, 4, 800, "H", 3) }

-- ---- the checkbox on the AH tab and on the options page
openAH(); Advance(0.1)
local page, tab = CraftRankAHPage, CraftRankAHTab
local cb = CraftRankAHAutoScan
ASSERT(page and tab and cb, "AH tab with the auto-scan checkbox")
tab._scripts.OnClick(tab)
ASSERT(FindByText(page, "Auto-scan when the AH opens") ~= nil and cb:GetChecked() == false, "the checkbox is there and off by default")
Advance(2)
ASSERT(REPLCALLS == 0 and not M.Waiting(), "off by default: opening the AH asks for no scan")
-- the player ticks the box (the client flips it before OnClick), then opens the window again
cb:SetChecked(true); cb:Click("LeftButton")
ASSERT(s.autoScan == true, "ticking the box turns auto-scan on")
closeAH(); openAH(); Advance(0.1)
local optBox = FindByText(CraftRankOptionsFrame, "Auto-scan when the AH opens")
ASSERT(optBox ~= nil, "the options page mirrors it")

-- ---- 1: first opening: nothing happens at once, the scan starts about a second later
SERVERTIME = T0
ASSERT(REPLCALLS == 0 and not M.Waiting(), "right after AUCTION_HOUSE_SHOW nothing is requested (the window is never held up)")
Advance(0.8)
ASSERT(REPLCALLS == 0, "still nothing before the delay is over")
Advance(0.5)
ASSERT(REPLCALLS == 1 and M.Waiting(), "about a second after opening the scan is requested")
ASSERT(M.AutoStatus():find("Auto-scan started", 1, true), "status: " .. tostring(M.AutoStatus()))
finishScan()
ASSERT(not M.Scanning() and not M.Waiting() and M.Data().last == T0, "scan done")
local snap1 = M.Data().snaps[1]
ASSERT(snap1.fdt == nil and snap1.items[3][6] == nil, "first scan: no baseline, nothing compared")
ASSERT(M.Info(3).sell == nil and M.Info(3).perDay == nil, "no sell-through after one scan")
ASSERT(type(M.Data().auc[3]) == "string" and M.Data().auc[3]:match("^%d+,5,4,3$"), "a fingerprint is stored: owner index, count, silver, band: " .. tostring(M.Data().auc[3]))
ASSERT(M.Data().own[1] == "A" and M.Data().own[2] == "H" or M.Data().own[2] == "A", "owners are stored once")
ASSERT(TLCALLS == 2, "time left read once per tracked auction: " .. TLCALLS)

-- ---- 2: reopened 6 minutes later: skipped, with the reason (and the page and tooltip say it)
closeAH()
SERVERTIME = T0 + 360
openAH(); Advance(1.2)
ASSERT(REPLCALLS == 1, "gap under 15 minutes: no scan")
ASSERT(M.AutoStatus() == "Next auto-scan in 9 min.", "reason: " .. tostring(M.AutoStatus()))
tab._scripts.OnClick(tab)
ASSERT(FindByText(page, "Next auto-scan in 9 min.") ~= nil, "the AH tab page shows the reason")
TIPLINES = {}; cb._scripts.OnEnter(cb)
ASSERT(table.concat(TIPLINES, "\n"):find("Next auto-scan in 9 min", 1, true), "and so does the checkbox tooltip")
SERVERTIME = T0 + 600
ASSERT(M.AutoStatus() == "Next auto-scan in 5 min.", "the countdown follows the clock: " .. M.AutoStatus())

-- ---- 3: the gap is over
closeAH()
SERVERTIME = T0 + 16 * 60
openAH(); Advance(1.2)
ASSERT(REPLCALLS == 2 and M.Waiting(), "16 minutes later the scan starts")
finishScan()
ASSERT(#M.Data().snaps == 2, "second scan stored")
M.Data().snaps = { M.Data().snaps[#M.Data().snaps] }
closeAH()

-- ---- 4: a scan already running (passive read of another addon's list or ours)
SERVERTIME = T0 + 3 * 3600
openAH(); Advance(0.1)
ASSERT(M.RequestScan() == true and M.Waiting(), "a scan is waiting for the list")
Advance(1.2)
ASSERT(REPLCALLS == 3, "no second request while a scan runs")
ASSERT(M.AutoStatus():find("a scan is running", 1, true), "reason: running: " .. tostring(M.AutoStatus()))
finishScan()
closeAH()

-- ---- 5: another addon is reading the list (an update arrived since the window opened)
SERVERTIME = T0 + 6 * 3600
local calls = REPLCALLS
local keep = REPL; REPL = {}
openAH(); Advance(0.5)
Fire("REPLICATE_ITEM_LIST_UPDATE") -- Auctioneer asked for the list
Advance(0.7)
ASSERT(REPLCALLS == calls, "another addon reads the list: no request of ours")
ASSERT(M.AutoStatus():find("another addon", 1, true), "reason: " .. tostring(M.AutoStatus()))
REPL = keep
Advance(20); closeAH()

-- ---- 6: combat: skipped, then started once combat ends
SERVERTIME = T0 + 9 * 3600
COMBAT = true
openAH(); Advance(1.2)
ASSERT(REPLCALLS == calls, "in combat: no scan")
ASSERT(M.AutoStatus():find("combat", 1, true), "reason: " .. tostring(M.AutoStatus()))
COMBAT = false
Fire("PLAYER_REGEN_ENABLED"); Advance(0.5)
ASSERT(REPLCALLS == calls, "after combat the same short delay")
Advance(1)
ASSERT(REPLCALLS == calls + 1 and M.Waiting(), "combat over, window still open: the scan starts")
finishScan(); closeAH()
Fire("PLAYER_REGEN_ENABLED"); Advance(2)
ASSERT(REPLCALLS == calls + 1, "combat ending with the window closed does nothing")

-- ---- 7: the window closes before the delay is over
SERVERTIME = T0 + 20 * 3600
openAH(); Advance(0.4); closeAH(); Advance(2)
ASSERT(REPLCALLS == calls + 1, "closed within the delay: no scan")

-- ---- 8: switched off (checkbox, options page, slash command)
openAH(); AuctionHouseFrame:Show(); tab._scripts.OnClick(tab)
cb:SetChecked(false); cb:Click("LeftButton") -- the client flips the box before OnClick
ASSERT(s.autoScan == false, "the checkbox turns it off")
ASSERT(optBox:GetParent() ~= nil and (FindAll(function(f) return f.key == "autoScan" end, CraftRankOptionsFrame)[1]:GetChecked() == false), "options page follows")
ASSERT(FindByText(page, "Auto-scan off.") == nil and not cb:GetChecked(), "off: the checkbox says it, the status line does not repeat it")
Advance(2)
ASSERT(REPLCALLS == calls + 1, "off: no scan when opening")
closeAH()
SlashCmdList.CRAFTRANK("autoscan on")
ASSERT(s.autoScan == true and cb:GetChecked(), "/crank autoscan on turns it on, the box follows")
SlashCmdList.CRAFTRANK("autoscan 30")
ASSERT(s.autoScanGap == 30 and M.AutoGapMinutes() == 30, "/crank autoscan 30 sets the gap")
SlashCmdList.CRAFTRANK("autoscan 0")
ASSERT(M.AutoGapMinutes() == 1, "the gap is at least a minute")
SlashCmdList.CRAFTRANK("autoscan 15")
SlashCmdList.CRAFTRANK("autoscan off")
ASSERT(s.autoScan == false, "/crank autoscan off")
SlashCmdList.CRAFTRANK("autoscan on")

-- ---- 9: without the replicate API
local keepAPI = C_AuctionHouse.ReplicateItems
C_AuctionHouse.ReplicateItems = nil
SERVERTIME = T0 + 40 * 3600
openAH(); Advance(1.2)
ASSERT(M.AutoStatus():find("not possible", 1, true), "no API: says so: " .. tostring(M.AutoStatus()))
closeAH()
C_AuctionHouse.ReplicateItems = keepAPI
print("ok: auto-scan gating")
""")
print("ok: auto-scan block")

def sell_through(offset, label):
    return r"""
-- ---- sold / expired / reposted between two scans (time-left values counted from %(offset)d)
do
local O = %(offset)d
print("=== sell-through, bands from " .. O)
Fire("ADDON_LOADED", "CraftRank")
NS.db.settings.autoScan = false
local M = NS.Market
M.Clear()
M.CHUNK = 50
local function E(id, count, buyout, owner, band) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, true, tl = band and (band + O) or nil } end
local T1 = 9000000
local function scan(t, list)
  REPL = list; SERVERTIME = t
  Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); Advance(1)
  ASSERT(M.RequestScan(), "scan requested")
  Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(10)
  ASSERT(not M.Scanning() and M.Data().last == t, "scan stored at " .. t)
end
-- scan 1: A will sell, B expires, C is unclear, D reposts, E stays, F relists the same auction
scan(T1, { E(3, 5, 400, "A", 3), E(3, 5, 410, "B", 0), E(3, 5, 420, "C", 2), E(3, 5, 430, "D", 3),
           E(3, 5, 440, "E", 3), E(3, 5, 450, "F", 1), E(4, 4, 800, "H", 3) })
ASSERT(M.Info(3).sell == nil, "one scan: no baseline")
-- scan 2, six hours later
scan(T1 + 6 * 3600, { E(3, 5, 440, "E", 2), E(3, 5, 500, "D", 3), E(3, 5, 450, "F", 3), E(3, 5, 600, "G", 3), E(4, 4, 800, "H", 2) })
local snap = M.Data().snaps[#M.Data().snaps]
ASSERT(snap.fdt == 6, "fingerprints compared over 6 hours: " .. tostring(snap.fdt))
local e = snap.items[3]
ASSERT(e[6] == 5 and e[7] == 15 and e[8] == 2, "item 3: sold 5 (A), expired 15 (B by time, D and F reposted), reposts 2: " .. table.concat({ tostring(e[6]), tostring(e[7]), tostring(e[8]) }, ","))
ASSERT(snap.items[4][6] == nil, "item 4 did not change: nothing stored")
local i3 = M.Info(3)
ASSERT(i3.sell and i3.sell.sold == 5 and i3.sell.expired == 15 and i3.sell.attempts == 20 and i3.sell.reposts == 2, "Info: sold 5, expired 15")
ASSERT(math.abs(i3.sell.rate - 0.25) < 1e-9 and math.abs(i3.sell.perDay - 20) < 1e-9, "25%% sell-through, 5 sold in 6 hours = 20 a day: " .. tostring(i3.sell.perDay))
ASSERT(i3.perDay == i3.sell.perDay and i3.perDayFrom == "sold", "it replaces the seller estimate (which would say 42 a day)")
local txt, poor = M.SellText(i3)
ASSERT(txt == "Sells: ~20/day, 25%% sell-through" and poor == true, "text: " .. tostring(txt))
ASSERT(M.Info(4).sell == nil and M.Info(4).perDay == 0 and M.Info(4).perDayFrom == "drop", "an item nothing happened to keeps the old estimate: 0 a day")
ASSERT(M.SellText(M.Info(4)) == nil, "and has no Sells line")
-- the fingerprint of the last scan replaces the seller table
ASSERT(next(M.Data().sellers) == nil, "no separate seller table is kept when fingerprints exist")

-- item and row tooltips
NS.InvalidateTipCache()
local tipInfo = NS.TipInfo(3)
ASSERT(tipInfo and tipInfo.market and tipInfo.market.sell and tipInfo.market.sell.sold == 5, "the tooltip info carries it")
local cand = NS.TooltipCandidates(tipInfo, nil)
local order = {}
for _, c in ipairs(cand) do order[#order + 1] = c[1]:match("^%%a+") end
local iL, iS
for i, c in ipairs(cand) do if c[1]:find("^Listed") then iL = i end if c[1]:find("^Sells") then iS = i end end
ASSERT(iL and iS and iS == iL + 1, "Sells comes right after Listed in the priority list: " .. table.concat(order, ","))
ASSERT(cand[iS][1] == "Sells: ~20/day, 25%% sell-through" and cand[iS][3] == true, "red when under the poor rate")
ASSERT(not cand[iL][2], "the Listed line does not repeat the rate")
NS.db.settings.tooltipLines = true
TIPOWNER = nil; TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 3 })
local n = 0
for _, l in ipairs(TIPLINES) do if l:find("CraftRank", 1, true) or l:find("Sells", 1, true) or l:find("Listed", 1, true) or l:find("Craft", 1, true) then n = n + 1 end end
ASSERT(n <= 2, "an item tooltip keeps at most two CraftRank lines: " .. table.concat(TIPLINES, " / "))
IsShiftKeyDown = function() return true end
TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 3 })
ASSERT(table.concat(TIPLINES, "\n"):find("Sells: ~20/day, 25%% sell-through", 1, true), "Shift shows the Sells line: " .. table.concat(TIPLINES, " / "))
IsShiftKeyDown = function() return false end
SlashCmdList.CRAFTRANK(""); NS.db.settings.mode = "crafts"; NS.db.settings.minListed = 0; NS.RefreshUI()
local row
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.itemID == 3 then row = f end
end
ASSERT(row, "a craft row for item 3")
TIPLINES = {}; row._scripts.OnEnter(row)
local rt = table.concat(TIPLINES, "\n")
ASSERT(rt:find("Sells: ~20/day, 25%% sell-through", 1, true) and rt:find("Listed ", 1, true), "the craft row tooltip has the Sells line: " .. rt)
ASSERT(not rt:find("~20/day |", 1, true), "and the Listed line does not repeat it")

-- scans too far apart are not comparable
local before = M.Info(3).sell
scan(T1 + 6 * 3600 + 50 * 3600, { E(3, 5, 440, "E", 3), E(4, 4, 800, "H", 3) })
local s3 = M.Data().snaps[#M.Data().snaps]
ASSERT(s3.fdt == nil and s3.items[3][6] == nil, "50 hours apart: not compared")
ASSERT(M.Info(3).sell.sold == before.sold and M.Info(3).sell.hours == before.hours, "the old comparison stays, the vanished auctions of the gap count for nothing")
-- two scans minutes apart
scan(T1 + 56 * 3600 + 300, { E(3, 5, 440, "E", 3), E(4, 4, 800, "H", 3) })
ASSERT(M.Data().snaps[#M.Data().snaps].fdt == nil, "five minutes apart: not compared")
-- a scan that read much less than the one before (cut-off list) is not compared
local t4 = T1 + 60 * 3600
local many = {}
for i = 1, 12 do many[#many + 1] = E(3, 1, 100 + i, "M" .. i, 3) end
scan(t4, many)
scan(t4 + 3600, { E(4, 4, 800, "H", 3) })
ASSERT(M.Data().snaps[#M.Data().snaps].fdt == nil, "one auction read after twelve: the list was cut off, not compared")
-- the time-left API missing: bands unknown, only reposts show
M.Clear()
local keepTL = C_AuctionHouse.GetReplicateItemTimeLeft
C_AuctionHouse.GetReplicateItemTimeLeft = nil
local t5 = T1 + 100 * 3600
scan(t5, { E(3, 5, 400, "A", 3), E(3, 5, 430, "D", 3) })
scan(t5 + 4 * 3600, { E(3, 5, 500, "D", 3) })
local s5 = M.Info(3)
ASSERT(M.Data().snaps[#M.Data().snaps].items[3][8] == 1, "bands unknown: the repost is still seen")
ASSERT(s5.sell and s5.sell.sold == 0 and s5.sell.expired == 5 and s5.sell.reposts == 1, "A vanished but nobody can say why: counted for neither; D's repost is expired")
C_AuctionHouse.GetReplicateItemTimeLeft = keepTL
-- a failing time-left call does not stop the scan
C_AuctionHouse.GetReplicateItemTimeLeft = function() error("boom") end
CRAFTRANK_RAISE = false
scan(t5 + 10 * 3600, { E(3, 5, 400, "A", 3) })
CRAFTRANK_RAISE = true
ASSERT(M.Data().last == t5 + 10 * 3600, "a failing GetReplicateItemTimeLeft: the scan still finishes")
C_AuctionHouse.GetReplicateItemTimeLeft = keepTL
-- too many auctions of one item: seller estimate only
M.Clear(); M.FP_MAX_ITEM = 2
scan(t5 + 20 * 3600, { E(3, 1, 100, "A", 3), E(3, 1, 101, "B", 3), E(3, 1, 102, "C", 3), E(4, 4, 800, "H", 3) })
ASSERT(M.Data().auc[3] == nil and M.Data().sellers[3] and M.Data().sellers[3].C == 1, "over the per-item cap: no fingerprints, sellers kept")
ASSERT(M.Data().auc[4] ~= nil, "other items keep theirs")
scan(t5 + 26 * 3600, { E(3, 1, 101, "B", 3), E(3, 1, 102, "C", 3), E(4, 4, 800, "H", 3) })
ASSERT(M.Info(3).sell == nil and M.Info(3).perDay and M.Info(3).perDay > 0, "that item falls back to the seller estimate")
M.FP_MAX_ITEM = 600
-- legacy saved data (sellers only, no fingerprints) still compares by sellers
M.Clear()
M.Ingest({ [3] = { n = 1, q = 10, ns = 1, sellers = { A = 10 } } }, { [3] = true }, T1)
M.Ingest({ [3] = { n = 1, q = 5, ns = 1, sellers = { A = 5 } } }, { [3] = true }, T1 + 5 * 3600)
ASSERT(math.abs(M.Info(3).perDay - (5 * 0.7 / 5 * 24)) < 1e-9 and M.Info(3).sell == nil, "legacy path unchanged")
closeAH = nil
end
print("ok: sell-through, bands from %(offset)d")
""" % {"offset": offset}

L19.execute(sell_through(0, "enum"))
L19.execute(sell_through(1, "legacy"))
print("ok: sell-through block")

