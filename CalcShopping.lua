local _, ns = ...

-- The shopping list: the materials to buy and the sub-crafts to make for a number of crafts, split into stops (the
-- auction house, one per vendor, the crafts, what you already own), and its chat printout. Loaded after Calc.lua.
local P = ns.CalcPriv
local ownedCount, expandTree = P.ownedCount, P.expandTree

-- Splits a shopping list into the order you would do it in:
--   { kind = "ah",     title, cost, items = mats }      buy at the auction house
--   { kind = "vendor", title, zone, where, cost, items } one group per vendor (where = pin target)
--   { kind = "craft",  title, items = steps }           sub-crafts, deepest first (ingredients before products)
--   { kind = "owned",  title, items = mats }            already in bags and bank
local function vendorKey(w) return tostring(w.npcID or w.name or "?") .. "|" .. tostring(w.zone) end
ns.VendorKey = vendorKey

-- Heading of a vendor stop: "Vendor, Zone, ~350 yd" for a specific vendor; "Any Trade Supplies vendor (nearest: ~200 yd)"
-- for a stop of common items (any such vendor will do, the pin goes to the nearest one).
function ns.StopText(g)
  if g.any then
    local away = ns.VendorDB.Away(g.where)
    return g.title .. (away and (" (nearest: " .. away .. ")") or "")
  end
  local place = ns.VendorDB.Place(g.where, ", ")
  return g.title .. (place and (", " .. place) or "")
end

-- Distance rank of a vendor entry: same continent (by yards), other continent, unknown spot.
local function routeKey(w)
  if w and w.dist then return 0, w.dist end
  if w and w.continentName then return 1, 0 end
  return 2, 0
end

-- Vendors that could sell this material to you: your faction (or neutral), in distance order. Never a vendor of the
-- other faction (ns.VendorDB.Where already leaves them out; this keeps a list built elsewhere honest too).
local function vendorCandidates(m)
  local list = {}
  for _, w in ipairs(m.where or {}) do
    if ns.FactionAllows(w.faction) then list[#list + 1] = w end
  end
  return list
end

-- One stop per vendor: when a vendor sells several of the needed items, they share one group.
-- Greedy cover: the vendor that covers the most items still open wins, ties go to the nearest.
local function mergeVendors(vmats, add)
  local open = {}
  for _, e in ipairs(vmats) do open[#open + 1] = e end
  while #open > 0 do
    local stats, best = {}, nil
    for _, e in ipairs(open) do
      for pos, w in ipairs(e.cands) do
        local key = vendorKey(w)
        local st = stats[key]
        if not st then st = { key = key, w = w, n = 0, pos = pos }; stats[key] = st
        elseif pos < st.pos then st.pos = pos end
        st.n = st.n + 1
      end
    end
    for _, st in pairs(stats) do
      if not best then best = st
      else
        local ra, da = routeKey(st.w)
        local rb, db = routeKey(best.w)
        local better
        if st.n ~= best.n then better = st.n > best.n
        elseif ra ~= rb then better = ra < rb
        elseif da ~= db then better = da < db
        elseif st.pos ~= best.pos then better = st.pos < best.pos
        else better = st.key < best.key end
        if better then best = st end
      end
    end
    if not best then break end
    local rest = {}
    for _, e in ipairs(open) do
      local sells = false
      for _, w in ipairs(e.cands) do if vendorKey(w) == best.key then sells = true; break end end
      if sells then add(best.w, e.m) else rest[#rest + 1] = e end
    end
    open = rest
  end
  for _, e in ipairs(open) do add(nil, e.m) end
end

-- The "Learn first" entry for a craft nobody on your realm has learned: how to get the recipe.
-- { recipe = true, name, itemID, kind = "vendor"|"ah"|"trainer"|"unknown", cost, plain, acq, need, have, buy, done,
--   mat = the vendor purchase when the recipe item comes from a vendor (it joins the vendor stops) }
local function learnEntry(row)
  local r = row.recipe
  if row.kind ~= "craft" or type(r) ~= "table" or row.learned ~= false then return end
  local acq = ns.RecipeAcquire(row.recipeID, r)
  local best = acq.best
  local L = { recipe = true, recipeID = row.recipeID, name = ns.RecipeName(r), itemID = acq.itemID, acq = acq,
              kind = best and best.kind or "unknown", cost = acq.cost, plain = acq.plain, profession = r.profession,
              drop = acq.drop, need = 0, have = 0, buy = 0 }
  -- where to go: the trainer or quest giver of your faction (a click on the line pins it)
  if best and best.kind == "trainer" and best.npcs then
    L.pin = ns.Training.Where(best.npcs)[1]
  elseif not best then
    if acq.quest then
      L.kind, L.quest = "quest", acq.quest
      L.pin = ns.Training.Where(acq.quest.npcs)[1]
    elseif acq.trainer then
      L.kind = "trainer"
      L.pin = ns.Training.Where(acq.trainer.npcs)[1]
    elseif acq.drop then
      L.kind = "drop"
      local _, w = ns.Drops.PinSource(acq.drop)
      L.pin = w
    elseif acq.otherFaction then
      L.otherFaction = acq.otherFaction
    end
  end
  if acq.itemID and L.kind == "drop" then
    L.have = ownedCount(acq.itemID) -- a dropped recipe has no price to pay: only whether you already hold it
    L.done = L.have >= 1
  end
  if acq.itemID and (L.kind == "vendor" or L.kind == "ah") then
    L.need, L.have = 1, ownedCount(acq.itemID)
    L.done = L.have >= 1 -- the recipe item is already in your bags: just use it
    L.buy = L.done and 0 or 1
    if L.kind == "vendor" and L.buy > 0 then
      L.mat = { itemID = acq.itemID, need = 1, have = 0, buy = 1, unit = acq.cost, cost = acq.cost, source = "Vendor",
                recipe = true, where = ns.VendorDB.Where(best.info) }
    end
  end
  return L
end

local function buildGroups(mats, steps, learns)
  local ah, vendors, order, unknown, owned = { kind = "ah", title = "Auction house", cost = 0, items = {} }, {}, {}, nil, {}
  local vmats, commons = {}, {} -- common items (many vendors sell them) are placed after the specific stops
  for _, learn in ipairs(learns or {}) do
    if learn.mat then vmats[#vmats + 1] = { m = learn.mat, cands = vendorCandidates(learn.mat) } end
  end
  for _, m in ipairs(mats) do
    if m.buy <= 0 then
      if m.need > 0 then owned[#owned + 1] = m end
    elseif m.source == "Vendor" then
      local e = { m = m, cands = vendorCandidates(m) }
      if m.common then commons[#commons + 1] = e else vmats[#vmats + 1] = e end
    else
      ah.items[#ah.items + 1] = m
      ah.cost = ah.cost + m.cost
    end
  end
  table.sort(ah.items, function(a, b)
    if a.cost ~= b.cost then return a.cost > b.cost end
    return a.itemID < b.itemID
  end)
  local function addTo(g, m)
    g.items[#g.items + 1] = m
    g.cost = g.cost + m.cost
  end
  mergeVendors(vmats, function(w, m)
    local g
    if w then
      local key = vendorKey(w)
      g = vendors[key]
      if not g then
        g = { kind = "vendor", title = w.name or "Vendor", zone = w.zone, where = w, cost = 0, items = {} }
        vendors[key] = g
        order[#order + 1] = g
      end
    else
      unknown = unknown or { kind = "vendor", title = "Vendor (location unknown)", cost = 0, items = {} }
      g = unknown
    end
    addTo(g, m)
  end)
  -- Common items: no vendor is forced. One that a planned stop also sells joins that stop (the nearest such
  -- stop); the others are grouped as "Any <kind> vendor" with the pin on the nearest seller.
  local leftovers = {}
  for _, e in ipairs(commons) do
    local sellers, stop = {}, nil
    for _, id in ipairs(e.m.common.sellers) do sellers[id] = true end
    for _, g in ipairs(order) do
      if g.where and g.where.npcID and sellers[g.where.npcID] then
        if not stop then stop = g
        else
          local ra, da = routeKey(g.where)
          local rb, db = routeKey(stop.where)
          if ra < rb or (ra == rb and da < db) then stop = g end
        end
      end
    end
    if stop then addTo(stop, e.m) else leftovers[#leftovers + 1] = e end
  end
  local anyOrder = {}
  mergeVendors(leftovers, function(w, m)
    local g
    if w then
      local key = "any|" .. vendorKey(w)
      g = vendors[key]
      if not g then
        g = { kind = "vendor", any = true, title = "Any vendor", zone = w.zone, where = w, cost = 0, items = {} }
        vendors[key] = g
        order[#order + 1] = g
        anyOrder[#anyOrder + 1] = g
      end
    else
      unknown = unknown or { kind = "vendor", title = "Vendor (location unknown)", cost = 0, items = {} }
      g = unknown
    end
    addTo(g, m)
  end)
  for _, g in ipairs(anyOrder) do -- named after the dearest item's kind of vendor
    local top
    for _, m in ipairs(g.items) do if not top or m.cost > top.cost then top = m end end
    if top and top.common.kind then g.title = "Any " .. top.common.label end
  end
  -- Route: nearest first on your continent, then other continents, then vendors with no known spot.
  local function route(g) return routeKey(g.where) end
  table.sort(order, function(a, b)
    local ra, da = route(a)
    local rb, db = route(b)
    if ra ~= rb then return ra < rb end
    if da ~= db then return da < db end
    if a.cost ~= b.cost then return a.cost > b.cost end
    return a.title < b.title
  end)
  if unknown then order[#order + 1] = unknown end

  local groups = {}
  if learns and #learns > 0 then groups[1] = { kind = "learn", title = "Learn first", items = learns } end
  if #ah.items > 0 then groups[#groups + 1] = ah end
  for _, g in ipairs(order) do groups[#groups + 1] = g end
  if #steps > 0 then
    local craft = {}
    for _, s in ipairs(steps) do
      if s.batches > 0 then
        craft[#craft + 1] = s
      elseif s.need > 0 then
        owned[#owned + 1] = { itemID = s.itemID, need = s.need, have = s.have, buy = 0, cost = 0 } -- made items you already own
      end
    end
    table.sort(craft, function(a, b)
      if a.depth ~= b.depth then return a.depth > b.depth end
      return a.itemID < b.itemID
    end)
    if #craft > 0 then groups[#groups + 1] = { kind = "craft", title = "Craft first", items = craft } end
  end
  if #owned > 0 then groups[#groups + 1] = { kind = "owned", title = "Already in your bags", items = owned } end
  return groups
end

-- Shopping list for `crafts` crafts of a ranked craft row (the same cheapest-source tree).
-- Returns { crafts, makes, mats, steps, buyCost, totalCost, revenue, profit }:
--   buyCost   what you still have to buy
--   totalCost every material at market price, including what you already own
--   profit    revenue minus totalCost (owned materials are not free)
function ns.ShoppingList(row, crafts)
  crafts = math.max(1, math.floor(crafts or 1))
  local mats, steps = expandTree(row.cost.parts, crafts, ownedCount)
  local allMats = expandTree(row.cost.parts, crafts, function() return 0 end)
  local buyCost, totalCost = 0, 0
  for _, m in ipairs(mats) do
    buyCost = buyCost + m.cost
    if m.source == "Vendor" then
      local info = ns.VendorDB.Get(m.itemID)
      m.common = ns.VendorDB.Common(m.itemID, info)
      if m.common then m.where = ns.VendorDB.CommonWhere(m.common) else m.where = info and ns.VendorDB.Where(info) or {} end
    end
  end
  for _, m in ipairs(allMats) do totalCost = totalCost + m.cost end
  local revenue = row.net * crafts
  -- A leveling plan (ns.PlanRow) can need several recipes: row.learnRows lists the unlearned ones.
  local learns = {}
  for _, lr in ipairs(row.learnRows or { row }) do
    local L = learnEntry(lr)
    if L then learns[#learns + 1] = L end
  end
  local learn = learns[1]
  -- The recipe is a one-time cost: reported next to the totals, never part of the profit.
  local recipeCost
  for _, L in ipairs(learns) do
    if not L.done and L.cost then recipeCost = (recipeCost or 0) + L.cost end
  end
  local planned = row.yield * crafts
  return { row = row, crafts = crafts, makes = planned, mats = mats, steps = steps, learn = learn, learns = learns,
           marketInfo = (not row.plan and ns.Market) and ns.Market.Info(row.itemID) or nil,
           groups = buildGroups(mats, steps, learns), buyCost = buyCost, totalCost = totalCost, revenue = revenue, profit = revenue - totalCost,
           recipeCost = recipeCost, payoff = not row.plan and ns.PaysOffAfter(recipeCost, row.profit) or nil }
end

-- "3h 20m", "2d 4h", "5m", "under 1m".
function ns.FormatDuration(sec)
  sec = math.max(0, math.floor(sec))
  local d, h, m = math.floor(sec / 86400), math.floor(sec % 86400 / 3600), math.floor(sec % 3600 / 60)
  if d > 0 then return ("%dd %dh"):format(d, h) end
  if h > 0 then return ("%dh %dm"):format(h, m) end
  if m > 0 then return ("%dm"):format(m) end
  return "under 1m"
end

-- "just now", "5 minutes ago", "3 days ago".
function ns.FormatAge(sec)
  sec = math.max(0, math.floor(sec))
  local function n(v, unit) return ("%d %s%s ago"):format(v, unit, v == 1 and "" or "s") end
  if sec < 60 then return "just now" end
  if sec < 3600 then return n(math.floor(sec / 60), "minute") end
  if sec < 86400 then return n(math.floor(sec / 3600), "hour") end
  return n(math.floor(sec / 86400), "day")
end

-- Cooldown state of a recipe record: "none", "unknown" (cooldown craft, state not known), "ready" or "wait", seconds left.
function ns.CooldownState(cd)
  if not cd then return "none" end
  if cd.guess then return "unknown" end
  local left = (cd.ready or 0) - ns.Now()
  if left > 0 then return "wait", left end
  return "ready", 0
end

-- Whole numbers plain, fractions with two decimals.
function ns.FormatCount(n)
  if type(n) ~= "number" or n ~= n or n == math.huge or n == -math.huge then return "?" end
  if math.abs(n - math.floor(n)) < 0.001 then return tostring(math.floor(n)) end
  return ("%.2f"):format(n)
end

-- Item link for chat when the client knows the item, else the plain name.
local function chatItem(itemID)
  local ok, _, link = pcall(C_Item.GetItemInfo, itemID)
  if ok and type(link) == "string" and link ~= "" then return link end
  return ns.ItemName(itemID)
end
ns.ChatItem = chatItem

-- Print to chat: about five lines. Summary, auction house, one line per vendor stop (three at most), the
-- crafts to make first and, only when the craft is not learned, the recipe.
local MAX_STOPS, MAX_AH_ITEMS = 3, 6
function ns.PrintShoppingList(list)
  if list.row.plan then
    ns.Print(("%s: buy %s, sells %s, profit %s"):format(list.row.planTitle or "Leveling plan", ns.Money(list.buyCost), ns.Money(list.revenue), ns.SignedMoney(list.profit)))
  else
    ns.Print(("%sx %s: buy %s, sells %s, profit %s"):format(ns.FormatCount(list.makes), chatItem(list.row.itemID),
      ns.Money(list.buyCost), ns.Money(list.revenue), ns.SignedMoney(list.profit)))
  end
  local stops, crafts, learns = {}, nil, nil
  for _, g in ipairs(list.groups) do
    if g.kind == "ah" then
      local parts, extra = {}, 0
      for _, m in ipairs(g.items) do
        if m.buy > 0 and not m.done then
          if #parts < MAX_AH_ITEMS then
            parts[#parts + 1] = ("%s %s %s"):format(ns.FormatCount(m.buy), chatItem(m.itemID), ns.Money(m.cost))
          else
            extra = extra + 1
          end
        end
      end
      if #parts > 0 then ns.Print("AH: " .. table.concat(parts, ", ") .. (extra > 0 and (" +" .. extra .. " more") or "")) end
    elseif g.kind == "vendor" then
      stops[#stops + 1] = g
    elseif g.kind == "craft" then
      crafts = g
    elseif g.kind == "learn" then
      learns = g.items
    end
  end
  for i, g in ipairs(stops) do
    if i > MAX_STOPS then
      ns.Print(("+%d more stop%s"):format(#stops - MAX_STOPS, #stops - MAX_STOPS == 1 and "" or "s"))
      break
    end
    local parts = {}
    for _, m in ipairs(g.items) do
      if not m.recipe then
        parts[#parts + 1] = ("%s %s %s"):format(ns.FormatCount(m.buy), chatItem(m.itemID), ns.Money(m.cost))
      end
    end
    if #parts > 0 then
      local at
      if g.any then at = ns.StopText(g) else at = "Vendor " .. g.title .. (g.zone and (" (" .. g.zone .. ")") or "") end
      ns.Print(("%s: %s"):format(at, table.concat(parts, ", ")))
    end
  end
  if crafts then
    local parts = {}
    for _, st in ipairs(crafts.items) do
      local name = st.recipe and ns.RecipeName(st.recipe) or ns.ItemName(st.itemID)
      local who = (not st.mine and st.crafters and st.crafters[1]) and (" (" .. st.crafters[1] .. ")") or ""
      parts[#parts + 1] = ("%sx %s%s"):format(ns.FormatCount(st.batches), name, who)
    end
    ns.Print("Craft first: " .. table.concat(parts, ", "))
  end
  for i, learn in ipairs(learns or {}) do
    if i > 3 then ns.Print(("+%d more recipe%s"):format(#learns - 3, #learns - 3 == 1 and "" or "s")); break end
    if not learn.done then
      ns.Print(("Learn: %s, %s%s"):format(learn.name, learn.cost and (ns.Money(learn.cost) .. " ") or "", ns.LearnHow(learn)))
    end
  end
end
