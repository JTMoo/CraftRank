local _, ns = ...

-- Market volume: how much of an item is listed on the auction house and roughly how fast it sells.
--
-- Where the data comes from (all of it only while the auction house or mailbox is open; the only thing that starts
-- by itself is the scan a second after the auction house opens, if setting autoScan is on (off by default), see below):
--   * Scan auction house (button, /crank scanmarket): C_AuctionHouse.ReplicateItems, then the whole list is read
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
--
-- Sell-through (0.19.0, better than the estimate above where it exists): every scan also stores a fingerprint
-- of each auction (owner, count, buyout in silver) with its time-left band. At the next scan an auction whose
-- fingerprint is gone is "likely sold" when its band says it still had time left, "expired" when its time must
-- have run out, and not counted when the coarse band cannot tell. The same owner listing the item again is a
-- repost and counts as expired. M.Compare does this, the README explains the assumptions.

--
-- The code is split over six files that load in this order: Market.lua (constants, saved data, items worth
-- tracking, the state the files share in ns.MarketPriv), MarketIngest.lua (prices from listings, sell-through,
-- storing a scan), MarketScan.lua (reading the replicate list and the browse results), MarketInfo.lua (what the
-- data says about an item, and its text), MarketMail.lua (your sold and expired auctions from the mailbox) and
-- MarketEvents.lua (the automatic scan and the events that start the readers).

ns.Market = {}
local M = ns.Market

-- The state the Market files share. Plain fields, so every file reads the current value.
local P = {}
ns.MarketPriv = P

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
M.TIMEOUT = 300        -- seconds to wait for the list after asking for it (a big auction house takes well over 30)
M.SLOW_AFTER = 30      -- seconds after which the AH tab says the wait can take a few minutes
M.SETTLE_S = 3         -- a polled list size that changed and held still this many seconds is read without the event
M.INGEST_SLICE = 400   -- tracked items stored per frame when a scan is finished
M.RETRIES = 3          -- rounds for entries the client has not loaded yet
M.INGEST_LISTINGS = 6000 -- auction entries sorted and priced per frame when a scan is finished
M.PRICE_HIST = 6       -- scans of price history kept per item
M.PRICE_TOP = 0.15     -- the robust price is the median of this share of the cheapest units
M.PRICE_OUTLIER = 0.4  -- listings under this share of the median unit price are treated as mistakes
M.PRICE_SMOOTH = 0.65  -- weight of the new scan in the smoothed price
M.PRICE_JUMP = 2.5     -- a new price this many times above or below the smoothed one replaces it
M.PRICE_MAX_AGE_D = 14 -- days after which a stored price is no longer used
M.FP_MIN_GAP_H = 0.25  -- fingerprints of scans closer than this (hours) are not compared
M.FP_COVERAGE = 0.5    -- a scan that read fewer auctions than this share of the last one is not compared (cut-off list)
M.FP_MAX_ITEM = 600    -- fingerprints kept per item (items with more use the seller estimate only)
M.FP_MAX_TOTAL = 60000 -- fingerprints kept per realm (the saved file grows by about 15 bytes each)
M.BAND_MARGIN_H = 0.25 -- "still had time" needs this many hours of room (scan times are not exact)
M.SELL_MIN_H = 1       -- compared hours needed before the sold per day figure is shown
M.REPOST_NOTE = 3      -- reposts from this many on are named in the Sells line
M.AUTO_DELAY = 1       -- seconds after the auction house opened before the automatic scan starts
M.AUTO_GAP = 15        -- default minutes between automatic scans (setting autoScanGap)
M.AUTO_QUIET = 15      -- seconds: a list update this recent means another addon is reading the list
-- Time left of an auction by band (Short, Medium, Long, Very long): lower and upper bound in hours. The game
-- documents the bands as under 30 minutes, 30 minutes to 2 hours, 2 to 12 hours and 12 to 48 hours.
M.BAND_LOW  = { [0] = 0, 0.5, 2, 12 }
M.BAND_HIGH = { [0] = 0.5, 2, 12, 48 }

P.version = 0         -- bumped whenever the data changes (invalidates the Info cache)

local function charName(key) return key:match("^([^-]+)") or key end

P.charName = charName

-- The saved data of this realm, repaired when older or damaged.
function M.Data()
  local db = ns.db
  if type(db.market) ~= "table" then db.market = {} end
  local key = GetRealmName and GetRealmName() or "?"
  local m = db.market[key]
  if type(m) ~= "table" then m = {}; db.market[key] = m end
  for _, k in ipairs({ "snaps", "sellers", "browse", "sales", "mails", "px", "pt", "auc", "own" }) do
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
    if ns.Cooldowns then for _, id in ipairs(ns.Cooldowns.Items()) do set[id] = true end end -- the Cooldowns tab's items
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

local function changed()
  P.version = P.version + 1
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if ns.MarketChanged then ns.MarketChanged() end
  if ns.AHTabUpdate then ns.AHTabUpdate() end
end

P.changed = changed

-- Drops cached answers (after the saved data was changed from outside).
function M.Invalidate() changed() end

-- Totals for /crank debug and the selftest: { snapshots, last, items (in the last snapshot), tracked }.
function M.Stats()
  local m = M.Data()
  local last = m.snaps[#m.snaps]
  local items, tracked = 0, 0
  if type(last) == "table" and type(last.items) == "table" then
    for _ in pairs(last.items) do items = items + 1 end
    tracked = tonumber(last.rel) or 0
  end
  local sales, priced, prints = 0, 0, 0
  for _ in pairs(m.sales) do sales = sales + 1 end
  for _ in pairs(m.px) do priced = priced + 1 end
  for _, str in pairs(m.auc) do
    if type(str) == "string" then local _, n = str:gsub(";", ";"); prints = prints + n + 1 end
  end
  return { snapshots = #m.snaps, last = m.last, items = items, tracked = tracked, priced = priced, sales = sales,
           fingerprints = prints, compared = type(last) == "table" and tonumber(last.fdt) or nil }
end

-- Forgets the stored market data of this realm (/crank scanmarket clear).
function M.Clear()
  ns.db.market[GetRealmName and GetRealmName() or "?"] = nil
  changed()
end
