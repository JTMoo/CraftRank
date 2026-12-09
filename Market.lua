local _, ns = ...

-- Market volume: how much of an item is listed on the auction house and roughly how fast it sells.
--
-- Where the data comes from (all of it only while you use the game normally, nothing runs by itself):
--   * Scan market (button, /crank scanmarket): C_AuctionHouse.ReplicateItems, then the whole list is read
--     with GetNumReplicateItems / GetReplicateItemInfo when REPLICATE_ITEM_LIST_UPDATE arrives. A scan
--     another addon (Auctioneer) starts is picked up the same way.
--   * AUCTION_HOUSE_BROWSE_RESULTS_UPDATED/ADDED: the totalQuantity of searched items (fallback "listed").
--   * Mailbox (MAIL_INBOX_UPDATE): sold invoices and expired auction mails, for your own sell-through.
--
-- Own prices: the same list gives, per item, the lowest buyout per unit and a robust market price (see
-- M.PriceOf), kept as a short history per scan and a smoothed value. ns.Prices uses it as the price source
-- "CraftRank scan". Items that were not on the list at all count as listed 0 in M.Info (the scan was complete).
--
-- The estimate (documented in the README): between two snapshots at most MAX_GAP_H hours apart, the quantity
-- each seller lost is counted as sold. Part of that is expiry or cancelling, so only DISCOUNT of it counts,
-- and one seller counts at most SELLER_CAP units per interval. Increases are ignored.

ns.Market = {}
local M = ns.Market

M.MAX_SNAPS = 10       -- snapshots kept per realm (14 made the saved file about 2 MB with every bundled recipe tracked)
M.MAX_GAP_H = 48       -- drops between snapshots further apart than this are not used
M.MIN_GAP_H = 1        -- and scans closer than this are too noisy to tell sales
M.DISCOUNT = 0.7       -- share of a seller's drop that counts as sold (the rest: expired or cancelled)
M.SELLER_CAP = 100     -- one seller counts at most this many units per interval
M.MIN_ATTEMPTS = 5     -- sell-through needs this many sold or expired units to count
M.POOR_RATE = 0.3      -- below this share sold (of sold plus expired) the row gets a red mark
M.CHUNK = 2500         -- replicate entries read per frame (when no timer is available)
M.BUDGET_MS = 20       -- per-frame time budget where debugprofilestop exists
M.PASSIVE_GAP = 600    -- a scan started by another addon is skipped when ours is this recent (seconds)
M.TIMEOUT = 30         -- seconds to wait for the list after asking for it
M.INGEST_SLICE = 400   -- tracked items stored per frame when a scan is finished
M.RETRIES = 3          -- rounds for entries the client has not loaded yet
M.INGEST_LISTINGS = 6000 -- auction entries sorted and priced per frame when a scan is finished
M.PRICE_HIST = 6       -- scans of price history kept per item
M.PRICE_TOP = 0.15     -- the robust price is the median of this share of the cheapest units
M.PRICE_OUTLIER = 0.4  -- listings under this share of the median unit price are treated as mistakes
M.PRICE_SMOOTH = 0.65  -- weight of the new scan in the smoothed price
M.PRICE_JUMP = 2.5     -- a new price this many times above or below the smoothed one replaces it
M.PRICE_MAX_AGE_D = 14 -- days after which a stored price is no longer used

local floor, min, max = math.floor, math.min, math.max
local version = 0      -- bumped whenever the data changes (invalidates the Info cache)

local function charName(key) return key:match("^([^-]+)") or key end

-- The saved data of this realm, repaired when older or damaged.
function M.Data()
  local db = ns.db
  if type(db.market) ~= "table" then db.market = {} end
  local key = GetRealmName and GetRealmName() or "?"
  local m = db.market[key]
  if type(m) ~= "table" then m = {}; db.market[key] = m end
  for _, k in ipairs({ "snaps", "sellers", "browse", "sales", "mails", "px", "pt" }) do
    if type(m[k]) ~= "table" then m[k] = {} end
  end
  return m
end

-- ---- Which items are worth keeping data for

local relevant, relevantAt
-- Everything CraftRank may need a price or a listed count for: outputs and reagents of every pooled recipe
-- (learned ones, and with Include unlearned the bundled unlearned ones of all professions too), the items of
-- the unlearned recipes themselves (their price is the cost of learning), and every item a vendor sells
-- (a flip appears when prices move, so it needs data before it is profitable).
function M.Relevant(force)
  local now = ns.Clock()
  if relevant and not force and now - relevantAt < 60 then return relevant end
  local set = {}
  local ok = pcall(function()
    for _, id in ipairs(ns.RecipeItems()) do set[id] = true end
    for recipeID, e in pairs(ns.PooledRecipes()) do
      if not e.learned then
        local item = ns.RecipeItem(recipeID, e.recipe)
        if item then set[item] = true end
      end
    end
    for _, id in ipairs(ns.VendorDB.AllItems()) do set[id] = true end
  end)
  if not ok then ns.Print("Market: could not read all recipes or vendor items, tracking what it could.") end
  relevant, relevantAt = set, now
  return set
end

function M.RelevantCount()
  local n = 0
  for _ in pairs(M.Relevant()) do n = n + 1 end
  return n
end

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

local function changed()
  version = version + 1
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if ns.MarketChanged then ns.MarketChanged() end
  if ns.AHTabUpdate then ns.AHTabUpdate() end
end

-- A running scan moved on a frame: only the buttons and the AH tab need to know (the data did not change).
local function progress()
  if ns.MarketChanged then ns.MarketChanged() end
  if ns.AHTabUpdate then ns.AHTabUpdate() end
end

-- Adds one auction to the per-item totals (and its unit price to the lists the price is computed from).
local function addEntry(items, itemID, count, buyout, owner)
  local it = items[itemID]
  if not it then it = { n = 0, q = 0, ns = 0, sellers = {}, us = {}, qs = {} }; items[itemID] = it end
  it.n, it.q = it.n + 1, it.q + count
  local who = owner or "?"
  local old = it.sellers[who]
  if old then it.sellers[who] = old + count else it.sellers[who] = count; it.ns = it.ns + 1 end
  if buyout > 0 and count > 0 then
    local unit = buyout / count
    if not it.low or unit < it.low then it.low = unit end
    local k = #it.us + 1
    it.us[k], it.qs[k] = unit, count
  end
end

-- ---- Market price of one item from its listings

-- Unit at which the cumulative quantity of the sorted listings first passes `frac` of `total`
-- (strictly, so two listings give the dearer one as their median).
local function quantile(us, qs, order, total, frac)
  local want, cum = total * frac, 0
  for _, i in ipairs(order) do
    cum = cum + qs[i]
    if cum > want then return us[i] end
  end
  return us[order[#order]]
end

-- us[i] = buyout per unit of listing i, qs[i] = units in it. Returns the lowest unit price and a robust
-- market price (copper, whole numbers), or nil without buyout listings:
--   1. listings under PRICE_OUTLIER (40%) of the lower-quartile unit price (by units) are mistakes and dropped,
--   2. of the rest, the cheapest PRICE_TOP (15%) of the units are kept (at least one listing),
--   3. the price is the median of those, so one bargain does not set it and a dear tail does not either.
function M.PriceOf(us, qs)
  local n = #us
  if n == 0 then return end
  local order, total = {}, 0
  for i = 1, n do order[i] = i; total = total + qs[i] end
  table.sort(order, function(a, b) return us[a] < us[b] end)
  local low = us[order[1]]
  if total <= 0 then return floor(low + 0.5), floor(low + 0.5) end
  local cut = quantile(us, qs, order, total, 0.25) * M.PRICE_OUTLIER
  local kept, keptTotal = {}, 0
  for _, i in ipairs(order) do
    if us[i] >= cut then kept[#kept + 1] = i; keptTotal = keptTotal + qs[i] end
  end
  if #kept == 0 then kept, keptTotal = order, total end
  local want, cum, top, topTotal = math.max(1, math.ceil(keptTotal * M.PRICE_TOP)), 0, {}, 0
  for _, i in ipairs(kept) do
    top[#top + 1] = i
    local take = math.min(qs[i], want - cum)
    cum, topTotal = cum + take, topTotal + take
    if cum >= want then break end
  end
  -- weighted median of the kept cheap listings (the last one counts only for the units that were taken)
  local acc, half = 0, topTotal / 2
  local price = us[top[#top]]
  for j, i in ipairs(top) do
    local q = qs[i]
    if j == #top then q = topTotal - acc end
    acc = acc + q
    if acc > half then price = us[i]; break end
  end
  return floor(low + 0.5), floor(price + 0.5)
end

-- Builds a snapshot from a finished aggregation, a slice of items per call (so a big tracked set never
-- takes a whole frame): the per-item numbers and, from the sellers of the previous snapshot, how much each
-- item dropped, plus the prices (M.PriceOf, history, smoothed value). Items that were not listed and were
-- not in the previous snapshot are not stored at all: M.Info counts a missing item as listed 0.
-- entry = { auctions, quantity, sellers, lowest buyout per item (0 = none), drop (nil = no estimate) }
local function newIngest(items, set, t)
  local m = M.Data()
  local dt = m.last and (t - m.last) / 3600 or nil
  local valid = dt and dt >= M.MIN_GAP_H and dt <= M.MAX_GAP_H
  local ids, tracked = {}, 0
  for id in pairs(set) do
    tracked = tracked + 1
    if items[id] or type(m.sellers[id]) == "table" then ids[#ids + 1] = id end
  end
  m.sid = (tonumber(m.sid) or 0) + 1
  m.pt[m.sid] = t
  return { m = m, items = items, ids = ids, k = 0, t = t, valid = valid, sid = m.sid,
           snap = { t = t, dt = valid and dt or nil, items = {}, rel = tracked }, sellers = {} }
end

-- Updates the price history of one item with this scan's robust price.
local function storePrice(m, sid, id, robust)
  local e = m.px[id]
  if type(e) ~= "table" or type(e.h) ~= "table" then e = { h = {} }; m.px[id] = e end
  local old = e.s
  if type(old) == "number" and old > 0 and robust <= old * M.PRICE_JUMP and robust >= old / M.PRICE_JUMP then
    e.s = floor(M.PRICE_SMOOTH * robust + (1 - M.PRICE_SMOOTH) * old + 0.5)
  else
    e.s = robust
  end
  local h = e.h
  h[#h + 1], h[#h + 2] = sid, robust
  while #h > 2 * M.PRICE_HIST do table.remove(h, 1); table.remove(h, 1) end
end

-- Handles items until `n` more are done or about INGEST_LISTINGS entries were priced. Returns true when the
-- snapshot is stored.
local function ingestStep(b, n)
  local m, snap = b.m, b.snap
  local last = math.min(#b.ids, b.k + n)
  local work = 0
  local i = b.k
  while i < last and work < M.INGEST_LISTINGS do
    i = i + 1
    local id = b.ids[i]
    local it = b.items[id]
    local cur = it and it.sellers or {}
    local drop
    local prev = m.sellers[id]
    if b.valid and type(prev) == "table" then
      drop = 0
      for who, q in pairs(prev) do
        local d = q - (cur[who] or 0)
        if d > 0 then drop = drop + min(d, M.SELLER_CAP) end
      end
    end
    local low, robust = 0, nil
    if it then
      work = work + it.n
      local l, r
      if it.us then l, r = M.PriceOf(it.us, it.qs) elseif it.low then l = it.low; r = floor(it.low) end
      low, robust = l and floor(l) or 0, r
    end
    snap.items[id] = { it and it.n or 0, it and it.q or 0, it and it.ns or 0, low, drop }
    if robust then storePrice(m, b.sid, id, robust) end
    if it then b.sellers[id] = cur end
  end
  b.k = i
  if i < #b.ids then return false end
  m.sellers, m.last = b.sellers, b.t
  m.snaps[#m.snaps + 1] = snap
  while #m.snaps > M.MAX_SNAPS do table.remove(m.snaps, 1) end
  -- forget prices too old to be used (and histories of scans we no longer know the time of), then the scan
  -- times nothing refers to any more
  local limit = b.t - M.PRICE_MAX_AGE_D * 86400
  local oldest = math.huge
  for id, e in pairs(m.px) do
    local h = type(e) == "table" and e.h
    local keep = false
    if type(h) == "table" then
      while h[1] and not (m.pt[h[1]] and m.pt[h[1]] >= limit) do table.remove(h, 1); table.remove(h, 1) end
      if h[1] then keep = true; if h[1] < oldest then oldest = h[1] end end
    end
    if not keep then m.px[id] = nil end
  end
  for sid in pairs(m.pt) do if sid < oldest and sid ~= b.sid then m.pt[sid] = nil end end
  if ns.Prices and ns.Prices.ClearCache then ns.Prices.ClearCache() end
  changed()
  return true
end

-- Stores a snapshot in one go (items = { [itemID] = { n, q, ns, low, sellers = { [name] = quantity } } }).
function M.Ingest(items, set, t)
  local b = newIngest(items, set, t)
  while not ingestStep(b, math.huge) do end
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
        addEntry(s.items, itemID, tonumber(count) or 1, tonumber(buyout) or 0, (type(owner) == "string" and owner ~= "") and owner or nil)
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
    s.ingest = newIngest(s.items, s.set, now())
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
  scan = { n = n, i = 0, k = 0, pass = 1, set = M.Relevant(true), items = {}, retry = {}, nextRetry = {},
           partial = 0, seen = 0, frames = 0, source = source }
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
      setNotice(("No answer from the auction house within %d seconds. The game may limit how often a full scan is allowed. Try again in a few minutes."):format(M.TIMEOUT))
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

-- ---- What the data says about one item

local infoCache = {}
local infoCacheVersion = -1

-- { listed, auctions, sellers, low, t, scans, hours, perDay, browse } or nil without any data.
-- A scan reads the whole list, so an item missing from the latest snapshot was not listed: it counts as
-- listed 0 (`zero = true`) at that scan's time. nil (the "?" in the lists) only means no scan yet.
-- perDay (estimated sales per day) exists once two scans 1 to 48 hours apart cover the item.
function M.Info(itemID)
  if infoCacheVersion ~= version then infoCache, infoCacheVersion = {}, version end
  local c = infoCache[itemID]
  if c ~= nil then return c or nil end
  local m = M.Data()
  local drop, hours, scans, latest, latestT = 0, 0, 0, nil, nil
  for _, snap in ipairs(m.snaps) do
    local e = type(snap) == "table" and type(snap.items) == "table" and snap.items[itemID]
    if type(e) == "table" then
      scans = scans + 1
      latest, latestT = e, snap.t
      if e[5] and snap.dt then drop, hours = drop + e[5], hours + snap.dt end
    end
  end
  local info
  local b = m.browse[itemID]
  local lastSnap = m.snaps[#m.snaps]
  local lastT = type(lastSnap) == "table" and tonumber(lastSnap.t) or nil
  if latest and lastT and latestT == lastT then
    info = { listed = latest[2], auctions = latest[1], sellers = latest[3], low = latest[4] > 0 and latest[4] or nil,
             t = latestT, scans = scans, hours = hours }
  elseif lastT then -- not in the newest snapshot: not listed then
    info = { listed = 0, auctions = 0, sellers = 0, t = lastT, scans = scans, hours = hours, zero = true }
  end
  if info then
    if hours > 0 then info.perDay = drop * M.DISCOUNT / hours * 24 end
    if type(b) == "table" and b.t > info.t then info.listed, info.browse = b.q, true end
  elseif type(b) == "table" then
    info = { listed = b.q, t = b.t, scans = 0, hours = 0, browse = true }
  end
  infoCache[itemID] = info or false
  return info
end

-- ---- Prices from the scans (the price source "CraftRank scan")

-- Smoothed market price of an item in copper, or nil (never scanned, or too long ago). Second value: when.
function M.Price(itemID)
  local m = M.Data()
  local e = m.px[itemID]
  if type(e) ~= "table" or type(e.s) ~= "number" or e.s <= 0 or type(e.h) ~= "table" then return end
  local sid = e.h[#e.h - 1]
  local t = sid and m.pt[sid]
  if not t or ns.Now() - t > M.PRICE_MAX_AGE_D * 86400 then return end
  return e.s, t
end

-- { smoothed, last, history = { { t, price }, ... oldest first } } for the tooltips, or nil.
function M.PriceHistory(itemID)
  local m = M.Data()
  local smooth, t = M.Price(itemID)
  if not smooth then return end
  local e, hist = m.px[itemID], {}
  for i = 1, #e.h - 1, 2 do
    local at = m.pt[e.h[i]]
    if at then hist[#hist + 1] = { t = at, price = e.h[i + 1] } end
  end
  return { smoothed = smooth, t = t, last = hist[#hist] and hist[#hist].price, history = hist }
end

-- True when at least one scan stored a price.
function M.HasPrices()
  return next(M.Data().px) ~= nil
end

-- Seconds since the newest scan, or nil without one.
function M.ScanAge()
  local last = M.Data().last
  if not last then return end
  return math.max(0, ns.Now() - last)
end

-- Own sell-through: { sold, expired, attempts, rate, mine = { sold, expired } } or nil.
function M.Sold(itemID)
  local s = M.Data().sales[itemID]
  if type(s) ~= "table" then return end
  local sold, expired = tonumber(s.sold) or 0, tonumber(s.expired) or 0
  local attempts = sold + expired
  if attempts <= 0 then return end
  local mine = type(s.by) == "table" and s.by[charName(ns.CharKey())]
  return { sold = sold, expired = expired, attempts = attempts, rate = sold / attempts,
           mine = type(mine) == "table" and { sold = mine.sold or 0, expired = mine.expired or 0 } or nil }
end

-- Drops cached answers (after the saved data was changed from outside).
function M.Invalidate() changed() end

-- Adds the market fields to a ranking row (craft or flip):
--   market (the Info table), sales (own sell-through), listed (quantity listed, nil without data),
--   poorSell (under POOR_RATE sold with at least MIN_ATTEMPTS sold or expired)
function M.Annotate(row)
  local info = M.Info(row.itemID)
  row.market = info
  row.listed = info and info.listed or nil
  local sales = M.Sold(row.itemID)
  row.sales = sales
  row.poorSell = sales ~= nil and sales.attempts >= M.MIN_ATTEMPTS and sales.rate < M.POOR_RATE or nil
end

-- ---- Text shared by the tooltips and the shopping list

local function rate(perDay)
  if perDay >= 10 then return ("%d"):format(floor(perDay + 0.5)) end
  local s = ("%.1f"):format(perDay)
  return (s:gsub("%.0$", ""))
end
M.Rate = rate

function M.Age(info)
  return info and info.t and ns.FormatAge and ns.FormatAge(ns.Now() - info.t) or "?"
end

-- "You sold 3 of 8 (5 expired)".
function M.SoldText(sales)
  if not sales then return end
  return ("You sold %d of %d (%d expired)"):format(sales.sold, sales.attempts, sales.expired)
end

-- One short line: "Listed 240, ~4 sold/day from 3 scans, you sold 3/8". nil without data.
function M.Summary(itemID)
  local info = M.Info(itemID)
  if not info then return end
  local parts = { ("Listed %d"):format(info.listed) }
  if info.perDay then
    parts[#parts + 1] = ("~%s sold/day from %d scans"):format(rate(info.perDay), info.scans)
  end
  local sales = M.Sold(itemID)
  if sales then parts[#parts + 1] = ("you sold %d/%d"):format(sales.sold, sales.attempts) end
  return table.concat(parts, ", "), info
end

-- ---- Mail: your own sold and expired auctions

local function subjectPattern(fmt)
  if type(fmt) ~= "string" or not fmt:find("%%") then return end
  local p = fmt:gsub("%%%%", "\2"):gsub("%%%d+%$s", "\1"):gsub("%%s", "\1") -- %% is a literal percent sign
  p = p:gsub("[%^%$%(%)%%%.%[%]%*%+%-%?]", "%%%0")
  p = p:gsub("\1", ".+"):gsub("\2", "%%%%")
  return "^" .. p .. "$"
end
M.SubjectPattern = subjectPattern

-- True when the client has the localized mail subject formats (never matched against English text).
function M.MailFormats()
  return type(AUCTION_SOLD_MAIL_SUBJECT) == "string" and type(AUCTION_EXPIRED_MAIL_SUBJECT) == "string"
end

local mailOpen = false
M.mailStats = { sold = 0, expired = 0, unresolved = 0 }

local function addSales(m, itemID, sold, expired)
  local s = m.sales[itemID]
  if type(s) ~= "table" then s = { sold = 0, expired = 0, by = {} }; m.sales[itemID] = s end
  if type(s.by) ~= "table" then s.by = {} end
  local who = charName(ns.CharKey())
  local c = s.by[who]
  if type(c) ~= "table" then c = { sold = 0, expired = 0 }; s.by[who] = c end
  s.sold, s.expired = (s.sold or 0) + sold, (s.expired or 0) + expired
  c.sold, c.expired = (c.sold or 0) + sold, (c.expired or 0) + expired
end

-- Reads the inbox. A mail stays in the inbox for days and is read again every time, so each one is
-- recognised by what it says plus when it expires (days left, to the hour) and counted once.
function M.ProcessMail()
  if not (GetInboxNumItems and GetInboxHeaderInfo and M.MailFormats()) then return end
  local m = M.Data()
  local soldPat, expPat = subjectPattern(AUCTION_SOLD_MAIL_SUBJECT), subjectPattern(AUCTION_EXPIRED_MAIL_SUBJECT)
  if not (soldPat and expPat) then return end
  local set, t = M.Relevant(), ns.Now()
  local names
  local function idOfName(name)
    if not names then
      names = {}
      for id in pairs(set) do
        local n = C_Item.GetItemNameByID(id)
        if type(n) == "string" then names[n:lower()] = id end
      end
    end
    return names[tostring(name):lower()]
  end
  -- forget expiry records of mails that are gone
  for key, list in pairs(m.mails) do
    if type(list) ~= "table" then m.mails[key] = nil
    else
      for i = #list, 1, -1 do if type(list[i]) ~= "number" or list[i] < t - 86400 then table.remove(list, i) end end
      if #list == 0 then m.mails[key] = nil end
    end
  end
  local used, added = {}, false
  local okN, count = pcall(GetInboxNumItems)
  if not okN or type(count) ~= "number" then return end
  for i = 1, count do
    local okH, _, _, sender, subject, money, _, daysLeft, _, _, _, _, _, _, firstQty, firstLink = pcall(GetInboxHeaderInfo, i)
    if okH and type(subject) == "string" then
      local kind, itemID, qty, extra
      if subject:match(expPat) then
        kind = "expired"
        local okI, id = pcall(C_Item.GetItemInfoInstant, firstLink or "")
        itemID = okI and type(id) == "number" and id or nil
        qty = tonumber(firstQty) or 1
        extra = tostring(sender or "")
      elseif subject:match(soldPat) then
        local okV, invType, itemName, buyer, bid, _, _, _, _, _, _, cnt = pcall(GetInboxInvoiceInfo, i)
        if okV and invType == "seller" and itemName then
          kind = "sold"
          itemID = idOfName(itemName)
          qty = tonumber(cnt) or 1
          extra = tostring(buyer or "") .. "|" .. tostring(bid or money or 0) .. "|" .. tostring(itemName)
          if not itemID then M.mailStats.unresolved = M.mailStats.unresolved + 1 end
        end
      end
      if kind and itemID and set[itemID] then
        local key = kind .. "|" .. itemID .. "|" .. qty .. "|" .. extra
        local expiry = t + (tonumber(daysLeft) or 0) * 86400
        local list = m.mails[key]
        if not list then list = {}; m.mails[key] = list end
        local dup = false
        used[key] = used[key] or {}
        for j, e in ipairs(list) do
          if not used[key][j] and math.abs(e - expiry) <= 3600 then used[key][j] = true; dup = true; break end
        end
        if not dup then
          list[#list + 1] = expiry
          used[key][#list] = true
          if kind == "sold" then addSales(m, itemID, qty, 0); M.mailStats.sold = M.mailStats.sold + qty
          else addSales(m, itemID, 0, qty); M.mailStats.expired = M.mailStats.expired + qty end
          added = true
        end
      end
    end
  end
  if added then changed(); if ns.RefreshUI then ns.RefreshUI(true) end end
end

-- ---- Events

local onReplicateDebounced = ns.Debounce(3, onReplicate, "market replicate")
local onBrowseDebounced = ns.Debounce(1, onBrowse, "market browse")
local onMailDebounced = ns.Debounce(1, function() if mailOpen then M.ProcessMail() end end, "market mail")

local f = CreateFrame("Frame")
for _, e in ipairs({ "REPLICATE_ITEM_LIST_UPDATE", "AUCTION_HOUSE_BROWSE_RESULTS_UPDATED",
                     "AUCTION_HOUSE_BROWSE_RESULTS_ADDED", "MAIL_SHOW", "MAIL_CLOSED", "MAIL_INBOX_UPDATE" }) do
  f:RegisterEvent(e)
end
ns.OnScript(f, "OnEvent", function(_, event)
  if not ns.db then return end
  if event == "REPLICATE_ITEM_LIST_UPDATE" then onReplicateDebounced()
  elseif event == "AUCTION_HOUSE_BROWSE_RESULTS_UPDATED" or event == "AUCTION_HOUSE_BROWSE_RESULTS_ADDED" then onBrowseDebounced()
  elseif event == "MAIL_SHOW" then mailOpen = true; onMailDebounced()
  elseif event == "MAIL_CLOSED" then mailOpen = false
  elseif event == "MAIL_INBOX_UPDATE" then onMailDebounced() end
end, "market event")

-- A closed auction house stops a running read; a waiting scan is forgotten.
function ns.MarketAHChanged(opened)
  if not opened then
    waiting = nil
    if scan then finish(false, "the auction house closed.") end
  end
  changed()
end

-- Totals for /crank debug and the selftest: { snapshots, last, items (in the last snapshot), tracked }.
function M.Stats()
  local m = M.Data()
  local last = m.snaps[#m.snaps]
  local items, tracked = 0, 0
  if type(last) == "table" and type(last.items) == "table" then
    for _ in pairs(last.items) do items = items + 1 end
    tracked = tonumber(last.rel) or 0
  end
  local sales, priced = 0, 0
  for _ in pairs(m.sales) do sales = sales + 1 end
  for _ in pairs(m.px) do priced = priced + 1 end
  return { snapshots = #m.snaps, last = m.last, items = items, tracked = tracked, priced = priced, sales = sales }
end

-- Forgets the stored market data of this realm (/crank scanmarket clear).
function M.Clear()
  ns.db.market[GetRealmName and GetRealmName() or "?"] = nil
  changed()
end
