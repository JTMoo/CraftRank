local _, ns = ...

-- Market volume, storing a scan: the price of an item from its listings (M.PriceOf), the sold, expired and reposted
-- auctions between two scans (M.Fate, M.Compare) and the snapshot builder (newIngest, ingestStep, M.Ingest), which
-- MarketScan.lua calls when the list has been read. Loaded after Market.lua.

local M = ns.Market
local P = ns.MarketPriv
local changed = P.changed
local floor, min = math.floor, math.min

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

-- ---- Sold, expired and reposted auctions between two scans

-- What happened to an auction that was in the last scan and is not in this one, from its time-left band
-- (0 Short .. 3 Very long, 9 unknown) and the hours between the scans:
--   "expired": the band's upper bound is not above the hours passed, so its time had run out;
--   "sold": the band's lower bound is clearly above them (BAND_MARGIN_H), so it still had time (sold, or
--           cancelled, which this cannot tell apart);
--   nil: the coarse band cannot tell.
function M.Fate(band, hours)
  local hi, lo = M.BAND_HIGH[band], M.BAND_LOW[band]
  if not hi then return nil end
  if hi <= hours then return "expired" end
  if lo > hours + M.BAND_MARGIN_H then return "sold" end
  return nil
end

local function bandRank(b, isPrev) -- unknown bands match anything: highest as old band, lowest as new one
  if b == 9 or b == nil then return isPrev and 4 or -1 end
  return b
end

-- pk/pb: fingerprints ("owner|count|silver") and bands of the last scan of one item, ck/cb: of this scan,
-- hours between them. Returns sold units, expired units and reposts (auctions):
--   * same fingerprint in both scans is the same auction, unless its band went UP (time left cannot grow:
--     it was posted again with the same count and price);
--   * the rest of the old ones vanished, the rest of the new ones appeared;
--   * a vanished auction is sold, expired or unknown by M.Fate;
--   * an owner who has a new auction of the item for each vanished one reposted: those count as expired
--     (and as reposts), sold ones first, so the sold figure stays conservative;
--   * auctions without a known owner are ignored.
function M.Compare(pk, pb, ck, cb, hours)
  local prev, cur = {}, {}
  for i = 1, #pk do local l = prev[pk[i]]; if not l then l = {}; prev[pk[i]] = l end; l[#l + 1] = pb[i] end
  for i = 1, #ck do local l = cur[ck[i]]; if not l then l = {}; cur[ck[i]] = l end; l[#l + 1] = cb[i] end
  local vanished, appeared = {}, {} -- vanished[owner] = { { count, fate }, ... }, appeared[owner] = number
  local function owned(key) return key:match("^(.*)|(%d+)|%d+$") end
  local function pushNew(key, n)
    local who = owned(key)
    if who and who ~= "?" then appeared[who] = (appeared[who] or 0) + n end
  end
  for key, pl in pairs(prev) do
    local cl = cur[key]
    local who, count = owned(key)
    local i, j, lost = 1, 1, {}
    table.sort(pl, function(a, b) return bandRank(a, true) > bandRank(b, true) end)
    if cl then table.sort(cl, function(a, b) return bandRank(a, false) > bandRank(b, false) end) end
    while cl and i <= #pl and j <= #cl do
      if bandRank(cl[j], false) <= bandRank(pl[i], true) then i, j = i + 1, j + 1
      else pushNew(key, 1); j = j + 1 end
    end
    if cl then while j <= #cl do pushNew(key, 1); j = j + 1 end end
    if who and who ~= "?" then
      for k = i, #pl do
        local v = vanished[who]
        if not v then v = {}; vanished[who] = v end
        v[#v + 1] = { tonumber(count) or 1, M.Fate(pl[k], hours) }
      end
    end
  end
  for key, cl in pairs(cur) do
    if not prev[key] then pushNew(key, #cl) end
  end
  local sold, expired, reposts = 0, 0, 0
  local ORDER = { sold = 1, [false] = 2, expired = 3 }
  for who, list in pairs(vanished) do
    table.sort(list, function(a, b) return ORDER[a[2] or false] < ORDER[b[2] or false] end)
    local again = appeared[who] or 0
    for _, v in ipairs(list) do
      if again > 0 then again = again - 1; reposts = reposts + 1; expired = expired + v[1]
      elseif v[2] == "sold" then sold = sold + v[1]
      elseif v[2] == "expired" then expired = expired + v[1] end
    end
  end
  return sold, expired, reposts
end

-- Reads the fingerprints of the last scan of one item: arrays of keys and bands, and the units per owner.
local function decodePrev(m, id)
  local str = m.auc[id]
  if type(str) ~= "string" or str == "" or type(m.own) ~= "table" then return end
  local keys, bands, sellers, n = {}, {}, {}, 0
  for os, cs, b, t in str:gmatch("(%d+),(%d+),(%d+),(%d)") do
    local o, c = tonumber(os), tonumber(cs)
    local name = o == 0 and "?" or m.own[o]
    if name then
      n = n + 1
      keys[n], bands[n] = name .. "|" .. c .. "|" .. b, tonumber(t)
      sellers[name] = (sellers[name] or 0) + c
    end
  end
  if n == 0 then return end
  return keys, bands, sellers
end

-- Builds a snapshot from a finished aggregation, a slice of items per call (so a big tracked set never
-- takes a whole frame): the per-item numbers and, from the sellers of the previous snapshot, how much each
-- item dropped, the sold / expired / reposted auctions (M.Compare), plus the prices (M.PriceOf, history,
-- smoothed value). Items that were not listed and were not in the previous snapshot are not stored at all:
-- M.Info counts a missing item as listed 0.
-- entry = { auctions, quantity, sellers, lowest buyout per item (0 = none), drop (nil = no estimate),
--           sold units, expired units, reposts (only when not all 0) }
-- info = { seen, partial, hist } of the scan being stored (nil for M.Ingest): auctions read, those without
-- owner, and how often each raw value of GetReplicateItemTimeLeft was seen.
local function newIngest(items, set, t, info)
  local m = M.Data()
  local dt = m.last and (t - m.last) / 3600 or nil
  local valid = dt and dt >= M.MIN_GAP_H and dt <= M.MAX_GAP_H
  -- fingerprints can only be compared with a baseline, close enough in time, from a similar read
  local fvalid = dt and dt >= M.FP_MIN_GAP_H and dt <= M.MAX_GAP_H and next(m.auc) ~= nil
  local hist = info and info.hist or {}
  if fvalid and info and info.seen then
    local before = tonumber(m.seen)
    if before and before > 0 and info.seen < before * M.FP_COVERAGE then fvalid = false end
    if (info.partial or 0) * 10 > info.seen then fvalid = false end -- many auctions without owner: not comparable
  end
  local base = Enum and Enum.AuctionHouseTimeLeftBand and Enum.AuctionHouseTimeLeftBand.Short or 0
  if hist[4] then base = 1 elseif hist[0] then base = 0 end -- the client counts bands from 1 (legacy) or from 0 (enum)
  local ids, tracked = {}, 0
  for id in pairs(set) do
    tracked = tracked + 1
    if items[id] or type(m.sellers[id]) == "table" or m.auc[id] then ids[#ids + 1] = id end
  end
  m.sid = (tonumber(m.sid) or 0) + 1
  m.pt[m.sid] = t
  return { m = m, items = items, ids = ids, k = 0, t = t, valid = valid, sid = m.sid, dt = dt, fvalid = fvalid and true or false,
           base = base, seen = info and info.seen, auc = {}, own = {}, ownIdx = {}, sellers = {},
           snap = { t = t, dt = valid and dt or nil, fdt = fvalid and dt or nil, items = {}, rel = tracked } }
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

-- One item of a scan: its totals and price, the sold / expired / reposted auctions against the previous snapshot, and its
-- fingerprints for the next scan. Returns the work it took (see ingestStep).
local function ingestItem(b, id)
  local m, snap = b.m, b.snap
  local work = 0
  local it = b.items[id]
  local cur = it and it.sellers or {}
  local drop
  local prevKeys, prevBands, prevSellers = decodePrev(m, id)
  local prev = prevSellers or m.sellers[id]
  if b.valid and type(prev) == "table" then
    drop = 0
    for who, q in pairs(prev) do
      local d = q - (cur[who] or 0)
      if d > 0 then drop = drop + min(d, M.SELLER_CAP) end
    end
  end
  if prevKeys then work = work + 3 * #prevKeys end -- decoding and comparing costs more than pricing
  -- sold / expired / reposted auctions, when both scans have fingerprints of this item
  local sold, expired, reposts
  local bands = {}
  if it and it.fk then
    for k, raw in ipairs(it.ft) do
      local band = raw == 9 and 9 or raw - b.base
      bands[k] = (band >= 0 and band <= 3) and band or 9
    end
  end
  if b.fvalid and prevKeys and (not it or it.fk) then
    sold, expired, reposts = M.Compare(prevKeys, prevBands, it and it.fk or {}, bands, b.dt)
  end
  local low, robust = 0, nil
  if it then
    work = work + (it.fk and 3 or 1) * it.n
    local l, r
    if it.us then l, r = M.PriceOf(it.us, it.qs) elseif it.low then l = it.low; r = floor(it.low) end
    low, robust = l and floor(l) or 0, r
  end
  local entry = { it and it.n or 0, it and it.q or 0, it and it.ns or 0, low, drop }
  if sold and sold + expired + reposts > 0 then entry[6], entry[7], entry[8] = sold, expired, reposts end
  snap.items[id] = entry
  if robust then storePrice(m, b.sid, id, robust) end
  if it then
    if it.fk and #it.fk > 0 then
      local parts = {}
      for k, key in ipairs(it.fk) do
        local who, count, silver = key:match("^(.*)|(%d+)|(%d+)$")
        local oi = 0
        if who and who ~= "?" then
          oi = b.ownIdx[who]
          if not oi then oi = #b.own + 1; b.own[oi] = who; b.ownIdx[who] = oi end
        end
        parts[k] = ("%d,%s,%s,%d"):format(oi, count or "1", silver or "0", bands[k])
      end
      b.auc[id] = table.concat(parts, ";")
    else
      b.sellers[id] = cur -- no fingerprints (too many auctions): the next scan compares sellers only
    end
  end
  return work
end

-- The last item of a scan: the snapshot joins the saved ones, prices too old to use are forgotten, and the data changed.
local function storeSnapshot(b)
  local m, snap = b.m, b.snap
  m.sellers, m.auc, m.own, m.last, m.seen = b.sellers, b.auc, b.own, b.t, b.seen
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
end

-- Handles items until `n` more are done or about INGEST_LISTINGS entries were priced. Returns true when the
-- snapshot is stored.
local function ingestStep(b, n)
  local last = math.min(#b.ids, b.k + n)
  local work = 0
  local i = b.k
  while i < last and work < M.INGEST_LISTINGS do
    i = i + 1
    work = work + ingestItem(b, b.ids[i])
  end
  b.k = i
  if i < #b.ids then return false end
  storeSnapshot(b)
  return true
end

-- Stores a snapshot in one go (items = { [itemID] = { n, q, ns, low, sellers = { [name] = quantity } } }).
function M.Ingest(items, set, t)
  local b = newIngest(items, set, t)
  while not ingestStep(b, math.huge) do end
end

P.newIngest, P.ingestStep = newIngest, ingestStep
