# ---- R8.1 market snapshot: replicate list, chunking, retries, estimate math
L13 = mockenv.load()
L13.execute(r"""
print("=== round 8: market snapshot")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
-- timers that honour their delay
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
Fire("TRADE_SKILL_SHOW"); Advance(10)
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
-- replicate list
REPL, REPLCALLS, LOADED = {}, 0, false
local function E(id, count, buyout, owner, hasAll) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, hasAll ~= false } end
C_AuctionHouse = {
  ReplicateItems = function() REPLCALLS = REPLCALLS + 1 end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i)
    local e = REPL[i]
    if e.late and not LOADED then return "n", 1, e[3], 1, true, 1, "", 0, 0, e[10], 0, nil, nil, nil, nil, 0, 0, false end
    return table.unpack(e, 1, 18)
  end,
}
local M = NS.Market
NS.db.settings.autoScan = false -- the manual scan tests below; auto-scan has its own section
SlashCmdList.CRAFTRANK("")
ASSERT(M.Available(), "replicate API found")
ASSERT(select(1, FindAll(function(f) return f._text == "Scan auction house" end, CraftRankFrame)[1]) ~= nil, "Scan market button exists")
local btn = FindAll(function(f) return f._text == "Scan auction house" end, CraftRankFrame)[1]
ASSERT(not btn:IsShown(), "hidden while the auction house is closed")
local out = {}
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
ASSERT(printed(function() M.RequestScan() end):find("Open the auction house first", 1, true) and REPLCALLS == 0, "closed AH: no request")
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); Advance(1)
ASSERT(btn:IsShown(), "shown while it is open")

-- scan 1: copper bar (3) by A, B, C, plus a late-loading entry; tin bar (4); an item nobody tracks
REPL = { E(3, 5, 500, "A"), E(3, 5, 400, "B"), E(99999, 1, 10, "Z"), E(3, 5, 450, "B"), E(3, 2, 300, "C"), E(4, 4, 800, "A"),
         E(3, 1, 100, "D"), E(1, 20, 0, "A") }
REPL[7].late = true
M.CHUNK = 3
SERVERTIME = 1000000
local text = printed(function()
  ASSERT(M.RequestScan(), "request accepted")
  ASSERT(REPLCALLS == 1 and M.Waiting() and btn:GetText() == "Waiting for the AH...", "waiting for the list")
  ASSERT(printed(function() M.RequestScan() end):find("already running", 1, true), "no second request while waiting")
  Fire("REPLICATE_ITEM_LIST_UPDATE"); Fire("REPLICATE_ITEM_LIST_UPDATE")
  Advance(3)   -- the burst settles
  ASSERT(M.Scanning(), "reading started")
  ASSERT(btn:GetText():find("Scanning", 1, true) , "progress on the button: " .. btn:GetText())
  Advance(0.5)
  LOADED = true -- the client finishes loading the entry before the retry
  Advance(5)
end)
ASSERT(not M.Scanning() and not M.Waiting(), "scan finished")
local frames = tonumber(text:match("(%d+) frames"))
ASSERT(frames and frames >= 3, "8 entries at 3 per frame took several frames: " .. text)
ASSERT(text:find("Market scan done", 1, true) and text:find("0 without seller", 1, true) == nil, "summary printed: " .. text)
local m = M.Data()
ASSERT(#m.snaps == 1 and m.last == 1000000, "one snapshot stored")
local e3 = m.snaps[1].items[3]
ASSERT(e3[1] == 5 and e3[2] == 18 and e3[3] == 4 and e3[4] == 80, "copper bar: 5 auctions, 18 items, 4 sellers, lowest 80 each: " .. table.concat(e3, ","))
local e4 = m.snaps[1].items[4]
ASSERT(e4[1] == 1 and e4[2] == 4 and e4[3] == 1 and e4[4] == 200, "tin bar")
ASSERT(m.snaps[1].items[99999] == nil, "untracked items are not stored")
ASSERT(m.snaps[1].items[1][2] == 20 and m.snaps[1].items[1][4] == 0, "an unbuyoutable listing has no lowest price")
ASSERT(m.snaps[1].items[2] == nil, "tracked but not listed: nothing stored (0.15.0 keeps snapshots small)")
local z = M.Info(2)
ASSERT(z and z.listed == 0 and z.auctions == 0 and z.zero and z.t == 1000000, "...but Info says listed 0 at that scan's time (not '?')")
ASSERT(m.snaps[1].items[3][5] == nil, "the first snapshot has no sales estimate")
ASSERT(M.Info(3).perDay == nil and M.Info(3).listed == 18 and M.Info(3).scans == 1, "one scan: listed, no sales yet")
ASSERT(btn:GetText() == "Scan auction house", "button back to normal")

-- scan 2, 10 hours later: A sold out, B lost a stack, E listed 20 (an increase counts for nothing)
REPL = { E(3, 5, 400, "B"), E(3, 2, 300, "C"), E(3, 1, 100, "D"), E(3, 20, 2000, "E"), E(4, 4, 800, "A") }
SERVERTIME = 1000000 + 10 * 3600
M.RequestScan(); Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(10)
local i3 = M.Info(3)
ASSERT(i3.scans == 2 and math.abs(i3.hours - 10) < 1e-9, "two scans, 10 hours")
ASSERT(math.abs(i3.perDay - (10 * 0.7 / 10 * 24)) < 1e-9, "sold = (5 + 5) x 0.7 over 10 h = 16.8/day: " .. tostring(i3.perDay))
ASSERT(i3.listed == 28 and i3.sellers == 4, "listed 28 by 4 sellers")
ASSERT(M.Info(4).perDay == 0, "nothing disappeared: 0 a day")

-- scan 3 two hours later where one seller lists 500 and removes 450 at once: capped at 100
M.Ingest({ [3] = { n = 1, q = 500, ns = 1, sellers = { Z = 500 } } }, { [3] = true }, SERVERTIME + 7200)
M.Ingest({ [3] = { n = 1, q = 50, ns = 1, sellers = { Z = 50 } } }, { [3] = true }, SERVERTIME + 14400)
local snap = m.snaps[#m.snaps]
ASSERT(snap.items[3][5] == 100 and snap.dt == 2, "one seller counts at most 100 per interval: " .. tostring(snap.items[3][5]))
-- a gap over 48 hours and one under an hour give no estimate
M.Ingest({ [3] = { n = 1, q = 10, ns = 1, sellers = { Z = 10 } } }, { [3] = true }, SERVERTIME + 14400 + 49 * 3600)
ASSERT(m.snaps[#m.snaps].items[3][5] == nil and m.snaps[#m.snaps].dt == nil, "49 hours apart: no drop used")
M.Ingest({ [3] = { n = 1, q = 1, ns = 1, sellers = { Z = 1 } } }, { [3] = true }, SERVERTIME + 14400 + 49 * 3600 + 1800)
ASSERT(m.snaps[#m.snaps].items[3][5] == nil, "30 minutes apart: too close")
-- an item that was not tracked in the previous snapshot has no drop either
M.Ingest({ [3] = { n = 1, q = 1, ns = 1, sellers = { Z = 1 } }, [8] = { n = 1, q = 9, ns = 1, sellers = { Y = 9 } } }, { [3] = true, [8] = true }, SERVERTIME + 14400 + 50 * 3600 + 7200)
M.Ingest({ [3] = {n=1,q=1,ns=1,sellers={Z=1}} }, { [3] = true, [8] = true }, SERVERTIME + 14400 + 50 * 3600 + 14400)
ASSERT(m.snaps[#m.snaps].items[8][5] == 9, "an item tracked from the last scan on: a drop of 9")
-- history is trimmed
for i = 1, 20 do M.Ingest({}, { [3] = true }, SERVERTIME + 1000000 + i * 7200) end
ASSERT(#m.snaps == M.MAX_SNAPS, "only the last " .. M.MAX_SNAPS .. " snapshots are kept")
ASSERT(M.Info(3) ~= nil, "items stay known")

-- failure paths
M.Clear(); REPL = {}
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
M.RequestScan(); Fire("REPLICATE_ITEM_LIST_UPDATE")
ASSERT(printed(function() Advance(3) end):find("empty list", 1, true), "an empty list is reported")
M.RequestScan()
ASSERT(not printed(function() Advance(31) end):find("did not answer", 1, true) and M.Waiting() and M.Notice():find("Still waiting", 1, true), "still waiting after 31 s, the tab says it can take minutes")
ASSERT(printed(function() Advance(M.TIMEOUT) end):find("did not answer", 1, true) and not M.Waiting() and M.lastWait.outcome == "no answer", "no answer within the timeout")
-- the list arrives but no REPLICATE_ITEM_LIST_UPDATE reaches us: the polled size changes, settles and is read
local snapsBefore = #M.Data().snaps
M.RequestScan()
Advance(2)
REPL = { E(3, 5, 500, "A"), E(4, 4, 800, "A") }
Advance(M.SETTLE_S + 2)
ASSERT(not M.Waiting() and M.lastWait.outcome == "size", "a list that arrived without the event is read: " .. tostring(M.lastWait and M.lastWait.outcome))
Advance(20)
ASSERT(not M.Scanning() and #M.Data().snaps == snapsBefore + 1, "and stored")
M.Clear(); REPL = {}
C_AuctionHouse.ReplicateItems = function() error("throttled") end
ASSERT(printed(function() M.RequestScan() end):find("refused", 1, true) and not M.Waiting(), "a failing ReplicateItems is handled")
C_AuctionHouse.ReplicateItems = function() REPLCALLS = REPLCALLS + 1 end
REPL = { E(555, 1, 1, "A") }
M.RequestScan(); Fire("REPLICATE_ITEM_LIST_UPDATE")
ASSERT(printed(function() Advance(10) end):find("none of the items", 1, true), "a list without tracked items is not stored")
ASSERT(#M.Data().snaps == 0, "nothing stored")
-- the AH closing stops a running read
REPL = {}
for i = 1, 20 do REPL[i] = E(3, 1, 10, "S" .. i) end
ASSERT(M.StartAggregation("test"), "reading started by hand")
ASSERT(M.Scanning(), "running")
AuctionHouseFrame:Hide(); Fire("AUCTION_HOUSE_CLOSED")
ASSERT(not M.Scanning() and #M.Data().snaps == 0, "closing the AH stops the read")
Advance(10)
-- another addon's scan is picked up, but not twice in a short time
AuctionHouseFrame:Show(); Fire("AUCTION_HOUSE_SHOW")
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(3)
ASSERT(#M.Data().snaps == 1, "a passive scan while the AH is open is read")
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(3)
ASSERT(#M.Data().snaps == 1, "a second one right after is ignored")
AuctionHouseFrame:Hide(); Fire("AUCTION_HOUSE_CLOSED")
SERVERTIME = SERVERTIME + 5000
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(3)
ASSERT(#M.Data().snaps == 1, "nothing is read with the AH closed")
-- browse results: searched items
AuctionHouseFrame:Show(); Fire("AUCTION_HOUSE_SHOW")
C_AuctionHouse.GetBrowseResults = function() return { { itemKey = { itemID = 4 }, totalQuantity = 77, minPrice = 5 }, { itemKey = { itemID = 555 }, totalQuantity = 3, minPrice = 1 } } end
Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED"); Advance(2)
ASSERT(M.Data().browse[4].q == 77 and M.Data().browse[555] == nil, "browse quantity kept for tracked items only")
ASSERT(M.Info(4).listed == 77 and M.Info(4).browse, "and it is newer than the snapshot")
Fire("AUCTION_HOUSE_BROWSE_RESULTS_ADDED", {}); Advance(2)
C_AuctionHouse.GetBrowseResults = function() error("boom") end
Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED"); Advance(2)
""")
print("ok: market snapshot")

