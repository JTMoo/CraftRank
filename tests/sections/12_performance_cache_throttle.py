# ---- R3.2 performance: cached rows, price reuse, throttled events, chunked scan
L.execute('''
print("=== round 3: performance")
local s = NS.db.settings
local frame = CraftRankFrame
s.mode = "crafts"; s.profFilter = ""
local box = frame.searchBox
box:SetText("")
frame:Show(); NS.RefreshUI()
-- count how often the ranking and the price source run
local rankCalls, priceCalls = 0, 0
local origRank, origAuc = NS.Rank, AucAdvanced.API.GetMarketValue
NS.Rank = function(...) rankCalls = rankCalls + 1; return origRank(...) end
AucAdvanced.API.GetMarketValue = function(...) priceCalls = priceCalls + 1; return origAuc(...) end

local function listed()
  local n = 0
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" then n = n + 1 end
  end
  return n
end
local before = rankCalls
local all = listed()
ASSERT(all > 1, "there are rows to filter (" .. all .. ")")
box:SetText("b")
box:SetText("br")
ASSERT(rankCalls == before, "typing in the search box does not rank again")
local some = listed()
ASSERT(some >= 1 and some < all, "search filters the cached rows (" .. some .. " of " .. all .. ")")
box:SetText("zzzz")
ASSERT(listed() == 0 and rankCalls == before, "search with no match shows nothing, no new ranking")
box:SetText("")
ASSERT(listed() == all and rankCalls == before, "clearing the search brings the rows back")
NS.Refilter()
ASSERT(rankCalls == before, "Refilter does not rank")
s.sortKey = "item"; s.sortDesc = false
NS.Refilter()
ASSERT(rankCalls == before, "sorting reuses the cached ranking")
s.sortKey = "profit"; s.sortDesc = true
NS.Refilter()
-- full refresh vs settings-only refresh
priceCalls = 0
NS.RefreshUI()
ASSERT(rankCalls == before + 1 and priceCalls > 0, "Refresh ranks again with fresh prices")
priceCalls = 0
NS.SettingsChanged()
ASSERT(priceCalls == 0, "changing a setting reuses the prices")
TIME = (TIME or 0) + 120
priceCalls = 0
NS.RefreshUI(true)
ASSERT(priceCalls > 0, "prices older than a minute are read again")
priceCalls = 0
frame:Hide(); frame:Show()
ASSERT(priceCalls == 0, "reopening the window right away reuses the prices")
NS.Rank = origRank
AucAdvanced.API.GetMarketValue = origAuc

-- item info events do nothing while the window is hidden, and one redraw while shown
local timerCalls = 0
local origAfter = C_Timer.After
C_Timer.After = function(sec, fn) timerCalls = timerCalls + 1; return origAfter(sec, fn) end
frame:Hide(); RunTimers()
timerCalls = 0
for _ = 1, 50 do Fire("GET_ITEM_INFO_RECEIVED", 5) end
ASSERT(timerCalls == 0, "item info events are ignored while the window is hidden")
frame:Show(); RunTimers()
timerCalls = 0
for _ = 1, 50 do Fire("GET_ITEM_INFO_RECEIVED", 5) end
ASSERT(timerCalls == 1, "a burst of item info events schedules one redraw")
RunTimers()

-- merchant bursts: one scan per burst (the first MERCHANT_SHOW is immediate)
timerCalls = 0
for _ = 1, 10 do Fire("MERCHANT_UPDATE") end
ASSERT(timerCalls == 1, "a burst of MERCHANT_UPDATE schedules one scan")
RunTimers()
Fire("MERCHANT_UPDATE")
ASSERT(timerCalls == 2, "a later update schedules the next scan")
RunTimers()

-- chunked profession scan
for id = 1, 130 do
  RECIPES[2000 + id] = { name = "Bulk" .. id, out = 30000 + id, r = { { 30000 + id + 1, 2 } } }
end
local store = NS.CharDB().recipes
timerCalls = 0
local zero = 0
C_Timer.After = function(sec, fn) if sec == 0 then zero = zero + 1 end; return origAfter(sec, fn) end
Fire("TRADE_SKILL_LIST_UPDATE"); Fire("TRADE_SKILL_LIST_UPDATE")
RunTimers()
local n = 0
for id = 1, 130 do if store[2000 + id] then n = n + 1 end end
ASSERT(n == 130, "all recipes saved by the chunked scan")
ASSERT(zero >= 2, "a large profession is read over several frames (" .. zero .. " slices)")
-- a newer scan replaces one in progress
zero = 0
Fire("TRADE_SKILL_LIST_UPDATE")
RunTimers()
ASSERT(zero >= 2, "rescan works again")
C_Timer.After = origAfter
for id = 1, 130 do RECIPES[2000 + id] = nil; store[2000 + id] = nil end
NS.RefreshUI()
''')
print("\n".join(L.eval("PRINTS").values()))

