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
-- The estimate (documented in the README): between two snapshots at most MAX_GAP_H hours apart, the quantity
-- each seller lost is counted as sold. Part of that is expiry or cancelling, so only DISCOUNT of it counts,
-- and one seller counts at most SELLER_CAP units per interval. Increases are ignored.

ns.Market = {}
local M = ns.Market

M.MAX_SNAPS = 14       -- snapshots kept per realm
M.MAX_GAP_H = 48       -- drops between snapshots further apart than this are not used
M.MIN_GAP_H = 1        -- and scans closer than this are too noisy to tell sales
M.DISCOUNT = 0.7       -- share of a seller's drop that counts as sold (the rest: expired or cancelled)
M.SELLER_CAP = 100     -- one seller counts at most this many units per interval
M.FLOODED_DAYS = 7     -- listed quantity above this many days of sales is flooded
M.MIN_ATTEMPTS = 5     -- sell-through needs this many sold or expired units to count
M.POOR_RATE = 0.3      -- below this sell-through the estimate is lowered
M.CHUNK = 2500         -- replicate entries read per frame (when no timer is available)
M.BUDGET_MS = 20       -- per-frame time budget where debugprofilestop exists
M.PASSIVE_GAP = 600    -- a scan started by another addon is skipped when ours is this recent (seconds)
M.TIMEOUT = 30         -- seconds to wait for the list after asking for it
M.INGEST_SLICE = 400   -- tracked items stored per frame when a scan is finished
M.RETRIES = 3          -- rounds for entries the client has not loaded yet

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
  for _, k in ipairs({ "snaps", "sellers", "browse", "sales", "mails" }) do
    if type(m[k]) ~= "table" then m[k] = {} end
  end
  return m
end

-- ---- Which items are worth keeping data for

local relevant, relevantAt
-- Outputs and reagents of the pooled recipes you can use (learned ones; with Include unlearned the
-- unlearned ones too, except the bundled recipes of every profession), plus vendor flips that make money.
function M.Relevant(force)
  local now = ns.Clock()
  if relevant and not force and now - relevantAt < 60 then return relevant end
  local set, s = {}, ns.db.settings
  for _, e in pairs(ns.PooledRecipes()) do
    if e.learned or (s.includeUnlearned and not (e.bundled and s.unlearnedAll)) then
      local r = e.recipe
      set[r.output] = true
      for _, slot in ipairs(r.reagents) do
        for _, id in ipairs(slot.items) do set[id] = true end
      end
    end
  end
  local ok = pcall(function()
    for _, id in ipairs(ns.VendorDB.AllItems()) do
      local ah, _, profit = ns.FlipEconomics(id, ns.VendorDB.Get(id))
      if ah and profit and profit > 0 then set[id] = true end
    end
  end)
  if not ok then ns.Print("Market: could not read the vendor flips, scanning crafts only.") end
  relevant, relevantAt = set, now
  return set
end

-- ---- Reading the replicate list

local scan     -- running aggregation
local waiting  -- a button scan asked for the list and the answer has not come

function M.Scanning() return scan ~= nil end
function M.Waiting() return waiting ~= nil end

function M.Available()
  return C_AuctionHouse ~= nil and C_AuctionHouse.ReplicateItems ~= nil and C_AuctionHouse.GetNumReplicateItems ~= nil
    and C_AuctionHouse.GetReplicateItemInfo ~= nil
end

-- Text for the Scan market button.
function M.ButtonText()
  if scan then return ("Scanning %d%%"):format(floor(100 * scan.i / max(1, scan.n))) end
  if waiting then return "Waiting for the AH..." end
  return "Scan market"
end

local function changed()
  version = version + 1
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if ns.MarketChanged then ns.MarketChanged() end
end

-- Adds one auction to the per-item totals.
local function addEntry(items, itemID, count, buyout, owner)
  local it = items[itemID]
  if not it then it = { n = 0, q = 0, ns = 0, sellers = {} }; items[itemID] = it end
  it.n, it.q = it.n + 1, it.q + count
  local who = owner or "?"
  local old = it.sellers[who]
  if old then it.sellers[who] = old + count else it.sellers[who] = count; it.ns = it.ns + 1 end
  if buyout > 0 and count > 0 then
    local unit = buyout / count
    if not it.low or unit < it.low then it.low = unit end
  end
end

-- Builds a snapshot from a finished aggregation, a slice of items per call (so a big tracked set never
-- takes a whole frame): the per-item numbers and, from the sellers of the previous snapshot, how much each
-- item dropped. Items that were not listed at all are stored as zeros.
-- entry = { auctions, quantity, sellers, lowest buyout per item (0 = none), drop (nil = no estimate) }
local function newIngest(items, set, t)
  local m = M.Data()
  local dt = m.last and (t - m.last) / 3600 or nil
  local valid = dt and dt >= M.MIN_GAP_H and dt <= M.MAX_GAP_H
  local ids = {}
  for id in pairs(set) do ids[#ids + 1] = id end
  return { m = m, items = items, ids = ids, k = 0, t = t, valid = valid,
           snap = { t = t, dt = valid and dt or nil, items = {} }, sellers = {} }
end

-- Handles up to n more items. Returns true when the snapshot is stored.
local function ingestStep(b, n)
  local m, snap = b.m, b.snap
  local last = math.min(#b.ids, b.k + n)
  for i = b.k + 1, last do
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
    snap.items[id] = { it and it.n or 0, it and it.q or 0, it and it.ns or 0, it and it.low and floor(it.low) or 0, drop }
    b.sellers[id] = cur
  end
  b.k = last
  if last < #b.ids then return false end
  m.sellers, m.last = b.sellers, b.t
  m.snaps[#m.snaps + 1] = snap
  while #m.snaps > M.MAX_SNAPS do table.remove(m.snaps, 1) end
  changed()
  return true
end

-- Stores a snapshot in one go (items = { [itemID] = { n, q, ns, low, sellers = { [name] = quantity } } }).
function M.Ingest(items, set, t)
  ingestStep(newIngest(items, set, t), math.huge)
end

local function finish(ok, text)
  local s = scan
  scan = nil
  if ok then
    ns.Print(text)
    if ns.RefreshUI then ns.After(0, function() ns.RefreshUI(true) end, "market refresh") end -- a frame of its own
  else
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
  if not ingestStep(s.ingest, M.INGEST_SLICE) then return ns.After(0, step, "market scan") end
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
  if not M.Available() then ns.Print("This client has no full auction scan (C_AuctionHouse.ReplicateItems)."); return false end
  if not ns.AH.IsOpen() then ns.Print("Open the auction house first."); return false end
  if scan or waiting then ns.Print("A market scan is already running."); return false end
  local ok, err = pcall(C_AuctionHouse.ReplicateItems)
  if not ok then ns.ReportError("replicate items", err); ns.Print("The game refused the scan."); return false end
  waiting = { at = ns.Clock() }
  local mine = waiting
  changed()
  ns.After(M.TIMEOUT, function()
    if waiting == mine then
      waiting = nil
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
    if not M.StartAggregation("button") then changed(); ns.Print("The auction house sent an empty list.") end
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
  if latest then
    info = { listed = latest[2], auctions = latest[1], sellers = latest[3], low = latest[4] > 0 and latest[4] or nil,
             t = latestT, scans = scans, hours = hours }
    if hours > 0 then info.perDay = drop * M.DISCOUNT / hours * 24 end
    if type(b) == "table" and b.t > latestT then info.listed, info.browse = b.q, true end
  elseif type(b) == "table" then
    info = { listed = b.q, t = b.t, scans = 0, hours = 0, browse = true }
  end
  infoCache[itemID] = info or false
  return info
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

-- Your share of the market's sales: one of the sellers plus you.
function M.Share(info) return 1 / ((info and info.sellers or 0) + 1) end

-- Adds the market fields to a ranking row (craft or flip), using profit per item:
--   market, sales, perDay, share, goldDay, flooded, lowVolume, poorSell
function M.Annotate(row)
  local info = M.Info(row.itemID)
  row.market = info
  row.sales = M.Sold(row.itemID)
  if not (info and info.perDay) then return end
  local perDay = info.perDay
  row.perDay = perDay
  row.share = M.Share(info)
  local factor = 1
  local sales = row.sales
  if sales and sales.attempts >= M.MIN_ATTEMPTS and sales.rate < M.POOR_RATE then
    factor = sales.rate / M.POOR_RATE
    row.poorSell = true
  end
  row.goldDay = (row.profit / (row.yield or 1)) * perDay * row.share * factor
  row.flooded = info.listed > M.FLOODED_DAYS * perDay
  row.lowVolume = perDay < (ns.db.settings.minPerDay or 1)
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

-- One short line: "40 listed, ~4/day (3 scans), you sold 3/8". nil without data.
function M.Summary(itemID)
  local info = M.Info(itemID)
  if not info then return end
  local parts = { ("%d listed"):format(info.listed) }
  if info.perDay then
    parts[#parts + 1] = ("~%s/day (%d scans)"):format(rate(info.perDay), info.scans)
  elseif info.scans > 0 then
    parts[#parts + 1] = "sales unknown (needs two scans 1 to 48 h apart)"
  end
  local sales = M.Sold(itemID)
  if sales then parts[#parts + 1] = ("you sold %d/%d"):format(sales.sold, sales.attempts) end
  return table.concat(parts, ", "), info
end

-- Shopping list: how many items the market takes for you per day against what you plan to make.
-- { perDay (your share), planned, warn, text }
function M.PlanNote(itemID, planned)
  local info = M.Info(itemID)
  if not (info and info.perDay) then return end
  local mine = info.perDay * M.Share(info)
  local note = { perDay = mine, planned = planned, info = info }
  note.warn = planned > 2 * mine
  note.text = ("Market takes about %s per day for you, you plan %d."):format(rate(mine), floor(planned + 0.5))
  return note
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
  local items = 0
  if type(last) == "table" and type(last.items) == "table" then for _ in pairs(last.items) do items = items + 1 end end
  local sales = 0
  for _ in pairs(m.sales) do sales = sales + 1 end
  return { snapshots = #m.snaps, last = m.last, items = items, sales = sales }
end

-- Forgets the stored market data of this realm (/crank scanmarket clear).
function M.Clear()
  ns.db.market[GetRealmName and GetRealmName() or "?"] = nil
  changed()
end
