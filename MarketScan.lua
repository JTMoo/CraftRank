local _, ns = ...

-- Market volume, reading the auction house: the replicate list (the Scan market button, and the passive scan another
-- addon starts), the per-item totals of each auction, and the browse results of searched items. Loaded after
-- MarketIngest.lua, which provides the snapshot builder.

local M = ns.Market
local P = ns.MarketPriv
local changed = P.changed
local newIngest, ingestStep = P.newIngest, P.ingestStep
local floor, max = math.floor, math.max

-- ---- Reading the replicate list

local scan     -- running aggregation
local waiting  -- a button scan asked for the list and the answer has not come

function M.Scanning() return scan ~= nil end
function M.Waiting() return waiting ~= nil end

local notice -- { text, at } about the last scan attempt that did not work, shown on the AH tab
function M.Notice() return notice and notice.text or nil end
local function setNotice(text) notice = text and { text = text, at = ns.Clock() } or nil end
M.SetNotice = setNotice

-- What a running scan is doing, for the AH tab: { state = "waiting" | "reading" | "storing", read, total,
-- frames, waited } or nil when idle.
function M.Progress()
  if scan then
    if scan.ingest then
      return { state = "storing", read = scan.ingest.k, total = #scan.ingest.ids, frames = scan.frames }
    end
    local read = scan.pass > 1 and scan.n or scan.i
    return { state = "reading", read = read, total = scan.n, frames = scan.frames }
  end
  if waiting then return { state = "waiting", waited = floor(ns.Clock() - waiting.at) } end
end

function M.Available()
  return C_AuctionHouse ~= nil and C_AuctionHouse.ReplicateItems ~= nil and C_AuctionHouse.GetNumReplicateItems ~= nil
    and C_AuctionHouse.GetReplicateItemInfo ~= nil
end

-- Text for the Scan market button.
function M.ButtonText()
  if scan then
    if scan.ingest then return "Storing prices..." end
    return ("Scanning %d%%"):format(floor(100 * (scan.pass > 1 and scan.n or scan.i) / max(1, scan.n)))
  end
  if waiting then return "Waiting for the AH..." end
  return "Scan market"
end

-- A running scan moved on a frame: only the buttons and the AH tab need to know (the data did not change).
local function progress()
  if ns.MarketChanged then ns.MarketChanged() end
  if ns.AHTabUpdate then ns.AHTabUpdate() end
end

-- Adds one auction to the per-item totals (and its unit price to the lists the price is computed from).
local fpBudget = 0 -- fingerprints still allowed in the scan being read
local function addEntry(items, itemID, count, buyout, owner, band)
  local it = items[itemID]
  if not it then it = { n = 0, q = 0, ns = 0, sellers = {}, us = {}, qs = {}, fk = {}, ft = {} }; items[itemID] = it end
  it.n, it.q = it.n + 1, it.q + count
  local who = owner or "?"
  if it.fk then -- fingerprint: owner, count, buyout in silver; the time-left band goes beside it
    if #it.fk >= M.FP_MAX_ITEM or fpBudget <= 0 then
      fpBudget = fpBudget + #it.fk
      it.fk, it.ft = nil, nil -- too many to keep: this item uses the seller estimate only
    else
      local k = #it.fk + 1
      it.fk[k] = who .. "|" .. count .. "|" .. floor(buyout / 100)
      it.ft[k] = band or 9
      fpBudget = fpBudget - 1
    end
  end
  local old = it.sellers[who]
  if old then it.sellers[who] = old + count else it.sellers[who] = count; it.ns = it.ns + 1 end
  if buyout > 0 and count > 0 then
    local unit = buyout / count
    if not it.low or unit < it.low then it.low = unit end
    local k = #it.us + 1
    it.us[k], it.qs[k] = unit, count
  end
end

local function finish(ok, text)
  local s = scan
  scan = nil
  if ok then
    setNotice(nil)
    ns.Print(text)
    if ns.RefreshUI then ns.After(0, function() ns.RefreshUI(true) end, "market refresh") end -- a frame of its own
  else
    setNotice("Scan stopped: " .. text)
    ns.Print("Market scan stopped: " .. text)
  end
  changed()
  return s
end

local function now() return ns.Now() end

-- One frame of work: reads entries until the budget is used, then asks for the next frame.
local function step()
  local s = scan
  if not s then return end
  if not ns.AH.IsOpen() then return finish(false, "the auction house closed.") end
  local C = C_AuctionHouse
  local list
  if s.pass > 1 then list = s.retry end
  local first, last
  if list then first, last = s.k + 1, #list else first, last = s.i + 1, s.n end
  local started = debugprofilestop and debugprofilestop() or nil
  local done = 0
  local i = first
  while i <= last do
    local idx = list and list[i] or i
    local _, _, count, _, _, _, _, _, _, buyout, _, _, _, owner, _, _, itemID, hasAll = C.GetReplicateItemInfo(idx)
    local known = type(itemID) == "number" and itemID > 0
    if known and s.set[itemID] then
      if hasAll == false and s.pass <= M.RETRIES then
        s.nextRetry[#s.nextRetry + 1] = idx
      else
        s.seen = s.seen + 1
        if hasAll == false then s.partial = s.partial + 1 end
        local who = (type(owner) == "string" and owner ~= "") and owner or nil
        local band
        if s.tl and who then -- time-left band of this auction (for the sold / expired split)
          local okT, raw = pcall(C.GetReplicateItemTimeLeft, idx)
          if okT and type(raw) == "number" then band = raw; s.hist[raw] = true elseif not okT then s.tl = false end
        end
        addEntry(s.items, itemID, tonumber(count) or 1, tonumber(buyout) or 0, who, band)
      end
    elseif not known and s.pass <= M.RETRIES then
      s.nextRetry[#s.nextRetry + 1] = idx
    end
    i = i + 1
    done = done + 1
    if started then
      if done % 200 == 0 and debugprofilestop() - started > M.BUDGET_MS then break end
    elseif done >= M.CHUNK then
      break
    end
  end
  s.frames = s.frames + 1
  if list then s.k = i - 1 else s.i = i - 1 end
  progress()
  local atEnd = list and s.k >= #list or (not list and s.i >= s.n)
  if not atEnd then return ns.After(0, step, "market scan") end
  if #s.nextRetry > 0 and s.pass <= M.RETRIES then
    -- some entries were not loaded by the client yet: look again in a moment
    s.retry, s.nextRetry, s.k, s.pass = s.nextRetry, {}, 0, s.pass + 1
    s.i = s.n
    return ns.After(1, step, "market scan")
  end
  if s.seen == 0 then
    return finish(false, "none of the items CraftRank tracks were listed (is the list complete?).")
  end
  if not s.ingest then
    s.ingest = newIngest(s.items, s.set, now(), { seen = s.seen, partial = s.partial, hist = s.hist })
    return ns.After(0, step, "market scan")
  end
  if not ingestStep(s.ingest, M.INGEST_SLICE) then s.frames = s.frames + 1; progress(); return ns.After(0, step, "market scan") end
  local tracked = 0
  for _ in pairs(s.set) do tracked = tracked + 1 end
  local msg = ("Market scan done: %d auctions of %d tracked items read (%d entries, %d frames)%s.")
    :format(s.seen, tracked, s.n, s.frames, s.partial > 0 and (", " .. s.partial .. " without seller") or "")
  return finish(true, msg)
end

-- Starts reading the replicate list (it is already loaded). Returns true when a read started.
function M.StartAggregation(source)
  if scan or not M.Available() then return false end
  local ok, n = pcall(C_AuctionHouse.GetNumReplicateItems)
  if not ok or type(n) ~= "number" or n <= 0 then return false end
  fpBudget = M.FP_MAX_TOTAL
  scan = { n = n, i = 0, k = 0, pass = 1, set = M.Relevant(true), items = {}, retry = {}, nextRetry = {},
           partial = 0, seen = 0, frames = 0, source = source, hist = {},
           tl = type(C_AuctionHouse.GetReplicateItemTimeLeft) == "function" }
  changed()
  ns.After(0, step, "market scan")
  return true
end

-- The Scan market button / /crank scanmarket: asks the game for the whole list. User click only.
function M.RequestScan()
  if not M.Available() then
    setNotice("This client has no full auction scan (C_AuctionHouse.ReplicateItems).")
    ns.Print("This client has no full auction scan (C_AuctionHouse.ReplicateItems).")
    return false
  end
  if not ns.AH.IsOpen() then ns.Print("Open the auction house first."); return false end
  if scan or waiting then ns.Print("A market scan is already running."); return false end
  local ok, err = pcall(C_AuctionHouse.ReplicateItems)
  if not ok then
    ns.ReportError("replicate items", err)
    setNotice("The game refused the scan. Try again in a few minutes.")
    ns.Print("The game refused the scan.")
    changed()
    return false
  end
  setNotice(nil)
  waiting = { at = ns.Clock() }
  local mine = waiting
  changed()
  local function tick() -- the AH tab shows how long we have waited
    if waiting == mine then progress(); ns.After(1, tick, "market scan wait") end
  end
  ns.After(1, tick, "market scan wait")
  ns.After(M.TIMEOUT, function()
    if waiting == mine then
      waiting = nil
      setNotice("No answer from the AH. Try again in a few minutes.")
      changed()
      ns.Print("The auction house did not answer. The game may allow a full scan only once in a while, try again later.")
    end
  end, "market scan timeout")
  return true
end

-- REPLICATE_ITEM_LIST_UPDATE arrives in bursts while the list loads: act once it settles.
local function onReplicate()
  if scan then return end
  if waiting then
    waiting = nil
    if not M.StartAggregation("button") then
      setNotice("The auction house sent an empty list. Try again in a few minutes.")
      changed(); ns.Print("The auction house sent an empty list.")
    end
    return
  end
  if not ns.AH.IsOpen() then return end
  local m = M.Data()
  if m.last and ns.Now() - m.last < M.PASSIVE_GAP then return end
  M.StartAggregation("passive")
end

-- ---- Browse results (searched items): the listed quantity, nothing else

local function onBrowse()
  if not (C_AuctionHouse and C_AuctionHouse.GetBrowseResults) then return end
  local ok, results = pcall(C_AuctionHouse.GetBrowseResults)
  if not ok or type(results) ~= "table" then return end
  local set, m, t, n = M.Relevant(), M.Data(), ns.Now(), 0
  for _, r in ipairs(results) do
    local id = type(r) == "table" and type(r.itemKey) == "table" and r.itemKey.itemID
    if id and set[id] and type(r.totalQuantity) == "number" then
      m.browse[id] = { q = r.totalQuantity, t = t }
      n = n + 1
    end
  end
  if n > 0 then changed() end
end

P.onReplicate, P.onBrowse = onReplicate, onBrowse

-- A closed auction house stops a running read and forgets a waiting scan (ns.MarketAHChanged, MarketEvents.lua).
function P.abandon()
  waiting = nil
  if scan then finish(false, "the auction house closed.") end
end
