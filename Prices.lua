local _, ns = ...

-- Price sources, tried in order. Each returns copper per single item (or nil) and,
-- when the source knows it, how often the item was seen (second value).
-- Auctioneer comes first; Auctionator is only a fallback and has no seen count. CraftRank's own scan
-- (Market.lua) comes after the addons, or before them with the "CraftRank scan first" setting, and is the
-- only source when no price addon is installed.
local addonSources = {
  {
    name = "Auctioneer (AucAdvanced API)",
    available = function()
      return AucAdvanced and AucAdvanced.API and AucAdvanced.API.GetMarketValue
    end,
    get = function(itemID)
      local ok, v, seen = pcall(AucAdvanced.API.GetMarketValue, "item:" .. itemID)
      if ok and type(v) == "number" and v > 0 then
        return v, type(seen) == "number" and seen or nil
      end
    end,
  },
  {
    name = "Auctioneer (Statistics API)",
    available = function()
      return Auctioneer and type(Auctioneer.Statistics) == "function"
    end,
    get = function(itemID)
      local ok, stats = pcall(Auctioneer.Statistics, Auctioneer, itemID)
      if not ok or type(stats) ~= "table" then return end
      -- Use the stat module with the most data points.
      local best, bestN
      for _, stat in ipairs(stats) do
        local okP, price = pcall(stat.Best, stat)
        local okN, n = pcall(stat.Number, stat)
        n = okN and n or 0
        if okP and type(price) == "number" and price > 0 and (not bestN or n > bestN) then
          best, bestN = price, n
        end
      end
      return best
    end,
  },
  {
    name = "Auctionator (fallback)",
    available = function()
      return Auctionator and Auctionator.API and Auctionator.API.v1
        and Auctionator.API.v1.GetAuctionPriceByItemID
    end,
    get = function(itemID)
      local ok, v = pcall(Auctionator.API.v1.GetAuctionPriceByItemID, "CraftRank", itemID)
      if ok and type(v) == "number" and v > 0 then return v end
    end,
  },
}

local scanSource = {
  name = "CraftRank scan",
  available = function() return ns.Market ~= nil and ns.Market.HasPrices() end,
  get = function(itemID)
    local v = ns.Market.Price(itemID)
    if v then return v end
  end,
}

local function sourceList()
  local list = {}
  local first = ns.db and ns.db.settings and ns.db.settings.preferScan
  if first then list[1] = scanSource end
  for _, src in ipairs(addonSources) do list[#list + 1] = src end
  if not first then list[#list + 1] = scanSource end
  return list
end

ns.Prices = {}

local cache = {}
local cacheTime = nil -- when the first price of the current cache was looked up

local function names(list)
  local out = {}
  for _, s in ipairs(list) do
    if s.available() then out[#out + 1] = s.name end
  end
  return #out > 0 and table.concat(out, ", ") or nil
end

-- The available sources in the order they are tried, or nil.
function ns.Prices.SourceName() return names(sourceList()) end

-- Only the installed price addons (Auctioneer, Auctionator), or nil.
function ns.Prices.AddonName() return names(addonSources) end

-- True when the first source that has prices is CraftRank's own scan: the price age is then the scan time.
function ns.Prices.UsesScan()
  if not scanSource.available() then return false end
  return (ns.db and ns.db.settings.preferScan) or ns.Prices.AddonName() == nil
end

-- { price, seen, source name } for one item (seen may be nil = unknown), or false.
local function lookup(itemID)
  if type(itemID) ~= "number" then return false end
  local e = cache[itemID]
  if e == nil then
    e = false
    if not cacheTime then cacheTime = ns.Clock() end
    for _, s in ipairs(sourceList()) do
      if s.available() then
        local price, seen = s.get(itemID)
        if price then e = { price, seen, s.name }; break end
      end
    end
    cache[itemID] = e
  end
  return e
end

-- AH market price for one item, or nil.
function ns.Prices.AH(itemID)
  local e = lookup(itemID)
  return e and e[1] or nil
end

-- How often the AH price source saw this item, or nil when unknown (no price, or the source has no count).
function ns.Prices.AHSeen(itemID)
  local e = lookup(itemID)
  return e and e[2] or nil
end

-- Which source the price of this item comes from ("Auctioneer (AucAdvanced API)", "CraftRank scan"), or nil.
function ns.Prices.SourceOf(itemID)
  local e = lookup(itemID)
  return e and e[3] or nil
end

-- "Price: CraftRank scan, 2h ago" / "Price: Auctioneer (AucAdvanced API)" for tooltips, or nil without a price.
function ns.Prices.SourceText(itemID)
  local name = ns.Prices.SourceOf(itemID)
  if not name then return end
  if name == scanSource.name and ns.Market then
    local _, t = ns.Market.Price(itemID)
    if t and ns.FormatAge then return ("Price: %s, %s"):format(name, ns.FormatAge(math.max(0, ns.Now() - t))) end
  end
  return "Price: " .. name
end

-- Vendor buy price for one item as a crafting material (unlimited stock only), or nil.
function ns.Prices.Vendor(itemID)
  local info = ns.VendorDB.Get(itemID)
  if info and not info.limited then return info.unit end
end

-- What a vendor pays you for one item.
function ns.Prices.VendorSell(itemID)
  local sellPrice = select(11, C_Item.GetItemInfo(itemID))
  if sellPrice and sellPrice > 0 then return sellPrice end
end

-- For /crank debug: what AucAdvanced.API.GetMarketValue really returns for one item.
-- Returns a list of text lines (every return value with its type), or nil when AucAdvanced is not loaded.
function ns.Prices.DescribeAuctioneer(itemID)
  if not (AucAdvanced and AucAdvanced.API and AucAdvanced.API.GetMarketValue) then return end
  local res = table.pack(pcall(AucAdvanced.API.GetMarketValue, "item:" .. itemID))
  if not res[1] then return { "call failed: " .. tostring(res[2]) } end
  local lines = { ("%d value(s) returned"):format(res.n - 1) }
  for i = 2, res.n do
    lines[#lines + 1] = ("  #%d = %s (%s)"):format(i - 1, tostring(res[i]), type(res[i]))
  end
  return lines
end

local epoch = 0
function ns.Prices.ClearCache()
  wipe(cache)
  cacheTime = nil
  epoch = epoch + 1
end

-- Changes whenever the price cache was dropped, so results computed from it can be reused until then.
function ns.Prices.Epoch() return epoch end

-- Seconds since the price cache was started (0 when empty).
function ns.Prices.CacheAge()
  if not cacheTime then return 0 end
  return ns.Clock() - cacheTime
end

-- How old the AH prices are. Auctioneer does not say when it last scanned, so CraftRank fingerprints
-- the prices of up to 300 items it cares about, and notes the time whenever the fingerprint changes.
-- That is checked by AuctionHouse.lua when the auction house closes and once after login.
local SAMPLE = 300

local function priceSignature()
  local ids = ns.RecipeItems()
  table.sort(ids)
  ns.Prices.ClearCache()
  local sig = 0
  for i = 1, math.min(SAMPLE, #ids) do
    local p = ns.Prices.AH(ids[i])
    if p then sig = (sig + p * (ids[i] % 13 + 1)) % 2147483647 end
  end
  return sig
end

-- Looks at the prices now. Returns true when they differ from last time (time is noted then).
function ns.Prices.Stamp()
  if not ns.db or not ns.Prices.AddonName() or ns.Prices.UsesScan() then return false end
  local sig = priceSignature()
  if sig == 0 then return false end -- no prices at all
  if sig ~= ns.db.priceSig or (ns.db.pricesAt or 0) == 0 then
    ns.db.priceSig = sig
    ns.db.pricesAt = ns.Now()
    return true
  end
  return false
end

-- Seconds since the prices last changed as far as CraftRank saw, or nil when unknown.
function ns.Prices.Age()
  if ns.Prices.UsesScan() then return ns.Market.ScanAge() end
  local at = ns.db and ns.db.pricesAt or 0
  if at == 0 then return nil end
  return math.max(0, ns.Now() - at)
end

-- Record vendor prices whenever a merchant window is open.
-- ns.db.vendor:      unlimited-stock items only, used as a reliable material cost for crafts.
-- ns.db.vendorItems: every gold-priced item seen, used for vendor flips.
-- Returns the itemIDs this merchant sells.
local function scanMerchant()
  -- A scan queued by MERCHANT_UPDATE can run after the window closed: nothing to read then.
  local npc = UnitName("npc")
  if not npc or (MerchantFrame and not MerchantFrame:IsShown()) then return {} end
  local zone = GetZoneText() or ""
  -- Where this vendor stands, for map pins. Optional: never let it block the price scan.
  local npcID, map, pos = ns.UnitNpcID("npc")
  pcall(function()
    map = C_Map.GetBestMapForUnit("player")
    pos = map and C_Map.GetPlayerMapPosition(map, "player")
  end)
  local seen = {}
  for i = 1, GetMerchantNumItems() do
    local link = GetMerchantItemLink(i)
    local info = C_MerchantFrame.GetItemInfo(i)
    if link and info and info.price and info.price > 0 and not info.hasExtendedCost then
      local itemID = C_Item.GetItemInfoInstant(link)
      local stack = (info.stackCount and info.stackCount > 0) and info.stackCount or 1
      local unit = info.price / stack
      if itemID then
        seen[#seen + 1] = itemID
        local limited = info.numAvailable ~= nil and info.numAvailable ~= -1
        if not limited then ns.db.vendor[itemID] = unit end
        local old = ns.db.vendorItems[itemID]
        -- Keep the cheapest vendor; refresh the entry if it is the same vendor.
        -- (an old visit to an event vendor that is gone now never blocks a vendor that is here)
        if type(old) ~= "table" or unit <= (old.price or math.huge) or old.vendor == npc or not ns.VendorDB.VisitOn(old, itemID) then
          ns.db.vendorItems[itemID] = { price = unit, vendor = npc, zone = zone, limited = limited,
            stock = limited and info.numAvailable or nil, npcID = npcID, map = pos and map, x = pos and pos.x, y = pos and pos.y }
        end
      end
    end
  end
  if ns.Events then ns.Events.Seen(npcID, seen) end -- an event vendor you can open is there, whatever the dates say
  return seen
end

local mf = CreateFrame("Frame")
mf:RegisterEvent("MERCHANT_SHOW")
mf:RegisterEvent("MERCHANT_UPDATE")
local function scanAndAnnounce(announce)
  if not ns.db then return end
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  local ok, seen = pcall(scanMerchant)
  if not ok then ns.ReportError("merchant scan", seen) end
  if ok and announce and ns.AnnounceFlips then
    -- Item data may still be loading; give prices a moment.
    ns.After(1, function() ns.AnnounceFlips(seen) end, "flip note")
  end
end

-- MERCHANT_UPDATE fires in bursts (every purchase, every stock change): one scan per burst.
local queueMerchantScan = ns.Debounce(0.5, function() scanAndAnnounce(false) end, "merchant scan")
ns.OnScript(mf, "OnEvent", function(_, event)
  if event == "MERCHANT_SHOW" then scanAndAnnounce(true) else queueMerchantScan() end
end)
