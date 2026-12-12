-- Shared test data for tests/bench_mock.py and tests/snapshot_mock.py (both load it after mockenv.load()).
-- Six characters with 400 recipes each (the first one is you), 3000 priced items, every bundled vendor item
-- priced, and a fixed seed: every run builds the same data (the snapshots depend on that).
CRAFTRANK_RAISE = true
Fire("ADDON_LOADED", "CraftRank")
math.randomseed(42)
local N_PRICED, N_RECIPES, N_CHARS, PER_CHAR = 3000, 800, 6, 400
-- priced items
for i = 1, N_PRICED do
  local id = 10000 + i
  NAMES[id] = "Item " .. i
  AH[id] = math.random(50, 50000)
  if math.random() < 0.7 then SEEN[id] = math.random(1, 300) end
end
-- vendor items: every bundled one gets a name and an AH price
local vendorIDs = NS.VendorDB.AllItems()
table.sort(vendorIDs) -- AllItems() lists in pairs() order, which differs between runs; the random prices follow this order
for _, id in ipairs(vendorIDs) do
  NAMES[id] = NAMES[id] or ("Vendor item " .. id)
  local v = NS.VendorDB.Get(id)
  AH[id] = math.floor((v and v.unit or 100) * (0.5 + math.random() * 1.5)) + 1
end
-- recipe universe: outputs are priced items, reagents are priced items or other recipes' outputs
local universe = {}
for r = 1, N_RECIPES do
  local reagents = {}
  for k = 1, math.random(2, 4) do
    local item
    if math.random() < 0.25 and r > 10 then item = universe[math.random(1, r - 1)].output
    else item = 10000 + math.random(1, N_PRICED) end
    reagents[#reagents + 1] = { items = { item }, count = math.random(1, 5) }
  end
  universe[r] = { name = "Recipe " .. r, profession = (r % 2 == 0) and "Alchemy" or "Tailoring",
                  output = 10000 + math.random(1, N_PRICED), qtyMin = 1, qtyMax = math.random(1, 2),
                  learned = true, reagents = reagents }
end
local function copy(r) local c = {}; for k, v in pairs(r) do c[k] = v end return c end
local me = NS.CharKey()
for c = 1, N_CHARS do
  local key = c == 1 and me or ("Alt" .. c .. "-Realm")
  NS.db.chars[key] = NS.db.chars[key] or { recipes = {} }
  local recipes = NS.db.chars[key].recipes
  local n = 0
  for r = 1, N_RECIPES do
    if math.random() < PER_CHAR / N_RECIPES then recipes[r] = copy(universe[r]); n = n + 1 end
  end
end

-- The auction house: a replicate list of 60000 auctions over the tracked items, read in frames like the client does.
N_ENTRIES = 60000
function MARKET_OPEN()
  AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
  Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
end

-- Builds the replicate list (random, fixed seed) and the auction house API it is read through.
-- Returns the number of tracked items.
function MARKET_PREPARE()
  local sellers = {}
  for i = 1, 800 do sellers[i] = "Seller" .. i end
  local REPL = {}
  local setList = {}
  for id in pairs(NS.Market.Relevant(true)) do setList[#setList + 1] = id end
  table.sort(setList)
  for i = 1, N_ENTRIES do
    local id = math.random() < 0.7 and setList[math.random(1, #setList)] or (30000000 + math.random(1, 20000))
    REPL[i] = { "n", 1, math.random(1, 20), 1, true, 1, "", 0, 0, math.random(100, 90000), 0, nil, nil, sellers[math.random(1, 800)], "x", 0, id, true }
  end
  C_AuctionHouse = {
    ReplicateItems = function() end,
    GetNumReplicateItems = function() return #REPL end,
    GetReplicateItemInfo = function(i) return table.unpack(REPL[i], 1, 18) end,
    GetReplicateItemTimeLeft = function(i) return (i * 7) % 4 end, -- a time-left band per auction (fingerprints)
  }
  MARKET_PENDING = {}
  C_Timer.After = function(_, fn) MARKET_PENDING[#MARKET_PENDING + 1] = fn end
  return #setList
end

-- One scan of the replicate list, read in frames. Returns frames, worst frame (ms), total (ms).
function MARKET_SCAN(round)
  local realRefresh = NS.RefreshUI
  NS.Market.CHUNK = 2500
  SERVERTIME = 1000000 + round * 6 * 3600
  NS.RefreshUI = function() end -- the ranking refresh after a scan is timed separately
  NS.Market.StartAggregation("bench")
  local frames, worst, total = 0, 0, 0
  while #MARKET_PENDING > 0 do
    local fn = table.remove(MARKET_PENDING, 1)
    local t = os.clock(); fn(); local d = (os.clock() - t) * 1000
    frames, total = frames + 1, total + d
    if d > worst then worst = d end
  end
  NS.RefreshUI = realRefresh
  return frames, worst, total
end
