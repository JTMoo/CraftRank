local _, ns = ...

-- Market volume, what the data says: M.Info (the cached answer every ranking row uses), the prices kept from the
-- scans (M.Price, M.PriceHistory), your own sell-through (M.Sold), the market fields of a row (M.Annotate) and the
-- text the tooltips and the shopping list share. Loaded after MarketScan.lua.

local M = ns.Market
local P = ns.MarketPriv
local charName = P.charName
local floor = math.floor

-- ---- What the data says about one item

local infoCache = {}
local infoCacheVersion = -1

-- { listed, auctions, sellers, low, t, scans, hours, perDay, browse } or nil without any data.
-- A scan reads the whole list, so an item missing from the latest snapshot was not listed: it counts as
-- listed 0 (`zero = true`) at that scan's time. nil (the "?" in the lists) only means no scan yet.
-- perDay (estimated sales per day) exists once two scans 1 to 48 hours apart cover the item.
function M.Info(itemID)
  if infoCacheVersion ~= P.version then infoCache, infoCacheVersion = {}, P.version end
  local c = infoCache[itemID]
  if c ~= nil then return c or nil end
  local m = M.Data()
  local drop, hours, scans, latest, latestT = 0, 0, 0, nil, nil
  local fh, sold, expired, reposts = 0, 0, 0, 0 -- fingerprint comparisons: hours, units, units, auctions
  for _, snap in ipairs(m.snaps) do
    local e = type(snap) == "table" and type(snap.items) == "table" and snap.items[itemID]
    if type(snap) == "table" and tonumber(snap.fdt) then fh = fh + snap.fdt end
    if type(e) == "table" then
      scans = scans + 1
      latest, latestT = e, snap.t
      if e[5] and snap.dt then drop, hours = drop + e[5], hours + snap.dt end
      if tonumber(snap.fdt) and e[6] then sold, expired, reposts = sold + e[6], expired + (e[7] or 0), reposts + (e[8] or 0) end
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
    -- Sell-through from the fingerprints: replaces the seller estimate once auctions of the item were
    -- seen to sell or expire (a gone auction nobody can classify counts for neither).
    if fh >= M.SELL_MIN_H and sold + expired > 0 then
      local attempts = sold + expired
      info.sell = { sold = sold, expired = expired, attempts = attempts, rate = sold / attempts, reposts = reposts,
                    hours = fh, perDay = sold / fh * 24 }
      info.perDay, info.perDayFrom = info.sell.perDay, "sold"
    elseif info.perDay then
      info.perDayFrom = "drop"
    end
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

-- "Sells: ~4/day, 62% sell-through" (second value: true when poor), nil without sold or expired auctions seen.
-- Fewer than MIN_ATTEMPTS units seen: "Sells: ~4/day (little data)". Reposts are named from REPOST_NOTE on.
function M.SellText(info)
  local s = info and info.sell
  if not s then return end
  local text = "Sells: ~" .. rate(s.perDay) .. "/day"
  local poor = false
  if s.attempts >= M.MIN_ATTEMPTS then
    text = text .. (", %d%% sell-through"):format(floor(s.rate * 100 + 0.5))
    poor = s.rate < M.POOR_RATE
  else
    text = text .. " (little data)"
  end
  if s.reposts >= M.REPOST_NOTE then text = text .. (", %d reposts"):format(s.reposts) end
  return text, poor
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
