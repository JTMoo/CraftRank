local _, ns = ...

-- The Vendor flips: what a vendor sells below the AH price (buying hint, filters, the items with no AH price), the
-- flip ranking, and the login notes for cooldown crafts and flips. Loaded after Calc.lua.
local P = ns.CalcPriv
local tooRare, riskyRatio = P.tooRare, P.riskyRatio

-- Short buying advice for a flip row: the stock when you saw it, else half the sightings (at most 20).
function ns.BuyHint(row)
  local v = row.vendor
  if v and v.limited and v.stock then
    if v.stock <= 0 then return "Sold out when you last visited." end
    return ("Suggested: all %d in stock (your last visit)."):format(v.stock)
  end
  if row.seen then
    return ("Suggested: up to %d (seen %dx)."):format(math.max(1, math.min(20, math.floor(row.seen / 2))), row.seen)
  end
  return "Suggested: buy a few and test."
end

-- Bound items can't go on the AH.
function ns.Tradable(itemID)
  local bind = select(14, C_Item.GetItemInfo(itemID))
  return bind ~= 1 and bind ~= 4 -- 1 = bind on pickup, 4 = quest item
end

-- AH economics of buying an item from a vendor (`v` from ns.VendorDB.Get) and selling it on the AH:
-- returns ah price, net after the AH cut, profit per item, seen count (nil when unknown), or nothing.
function ns.FlipEconomics(itemID, v)
  local ah = v and v.unit and v.unit > 0 and not v.bound and ns.Prices.AH(itemID)
  if not (ah and ns.Tradable(itemID)) then return end
  local net = ah * (1 - ns.AH_CUT)
  return ah, net, net - v.unit, ns.Prices.AHSeen(itemID)
end

-- The vendors of a flip that pass the continent filter of the Vendor flips tab. (The other faction's vendors are
-- never in the list: ns.VendorDB.Where drops them.)
local function filterWhere(where, s)
  if not s.flipContinent then return where end
  local out = {}
  for _, w in ipairs(where) do
    if w.sameContinent ~= false then out[#out + 1] = w end
  end
  return out
end

-- Vendor items that sell for more on the AH than they cost at the vendor.
-- `only` limits the list to these itemIDs (e.g. the merchant that is open right now); the tab filters
-- (continent, min profit, min listed) do not apply then, you are standing at the vendor.
-- Returns rows, skipped (no AH price), hidden (rarely seen) and `cut`, how many the tab filters removed:
-- { away = another continent, profit = under Min profit, listed = under Min listed }.
function ns.RankFlips(only, keepPrices)
  if not keepPrices then ns.Prices.ClearCache() end
  local s = ns.db.settings
  local rows, skipped, hidden = {}, 0, 0
  local cut = { away = 0, profit = 0, listed = 0 }
  local skippedIDs, temp = {}, ns.tempShow or {}
  local minProfit, minListed = s.flipMinProfit or 0, s.flipMinListed or 0
  for _, itemID in ipairs(only or ns.VendorDB.AllItems()) do
    local v = ns.VendorDB.Get(itemID)
    local ah, net, profit, seen = ns.FlipEconomics(itemID, v)
    if ah then
      local wanted = not s.onlyProfitable or profit > 0 or only
      local rare = wanted and tooRare(seen)
      if rare then hidden = hidden + 1 end
      if wanted and (not rare or temp.rare) then
        local common = ns.VendorDB.Common(itemID, v) -- named by its kind of vendor, not by one vendor
        local all = common and ns.VendorDB.CommonWhere(common) or ns.VendorDB.Where(v)
        local where = only and all or filterWhere(all, s)
        local lowProfit = not only and minProfit > 0 and profit < minProfit
        local show = true
        if #where == 0 and #all > 0 then
          cut.away = cut.away + 1
          if temp.away then where = all else show = false end
        elseif lowProfit then
          cut.profit = cut.profit + 1
          show = temp.profit and true or false
        end
        if show then
          local near = where[1]
          local row = {
            kind = "flip", itemID = itemID, vendor = v, where = where, near = near, common = common,
            vendorLabel = common and common.label or nil,
            col3 = common and common.label or (near and near.name) or "?", costTotal = v.unit, seen = seen,
            net = net, via = "AH", profit = profit, margin = profit / v.unit, yield = 1,
            risky = riskyRatio(itemID, ah, seen),
            dist = near and near.dist,
          }
          if v.limited then row.stockSort = v.stock else row.stockSort = math.huge end
          if ns.Market then ns.Market.Annotate(row) end
          if not only and minListed > 0 and row.listed ~= nil and row.listed < minListed then
            cut.listed = cut.listed + 1 -- rows without listing data stay
            if temp.listed then rows[#rows + 1] = row end
          else
            rows[#rows + 1] = row
          end
        end
      end
    elseif v then
      skipped = skipped + 1
      if not only then skippedIDs[#skippedIDs + 1] = itemID end
    end
  end
  ns.SortRows(rows, true)
  if not only then ns.flipSkipped = skippedIDs end
  return rows, skipped, hidden, cut
end

-- The vendor items of the last Vendor flips ranking that have no AH price: up to `limit` lines { name, why }, and the total.
function ns.SkippedFlips(limit)
  local ids, out = ns.flipSkipped or {}, {}
  for i = 1, math.min(limit or 10, #ids) do
    out[#out + 1] = { name = ns.ItemName(ids[i]), why = "no AH price", itemID = ids[i] }
  end
  return out, #ids
end

-- Chat note at login: the best cooldown craft of this character that is ready and profitable.
function ns.AnnounceCooldowns()
  local rows = ns.Rank() -- also warms the ranking the item tooltip reads
  if not ns.db.settings.cooldownNote then return end
  local best
  for _, row in ipairs(rows) do
    if row.mine and row.profit > 0 and ns.CooldownState(row.cd) == "ready"
      and not (ns.cooldownDB and ns.cooldownDB.entries[row.recipeID]) -- those are read by the Cooldowns tab below
      and (not best or row.profit > best.profit) then best = row end
  end
  local cdBest = ns.Cooldowns and ns.Cooldowns.BestReady()
  if cdBest and (not best or cdBest.profit > best.profit) then
    best = { itemID = cdBest.entry.out, profit = cdBest.profit, recipe = { name = cdBest.entry.name } }
  end
  if not best then return end
  local link = select(2, C_Item.GetItemInfo(best.itemID)) or ns.ItemName(best.itemID)
  ns.Print(("Cooldown ready: %s (%s), +%s profit per craft. /crank"):format(link, best.recipe.name or "?", ns.Money(best.profit)))
end

-- Chat note when opening a vendor that has profitable flips.
function ns.AnnounceFlips(itemIDs)
  if not ns.db.settings.announceFlips or not itemIDs or #itemIDs == 0 then return end
  local good = {}
  for _, row in ipairs(ns.RankFlips(itemIDs)) do
    if row.profit > 0 then good[#good + 1] = row end
  end
  if #good == 0 then return end
  local best = good[1]
  local link = select(2, C_Item.GetItemInfo(best.itemID)) or ns.ItemName(best.itemID)
  ns.Print(("%d item(s) here sell for more on the AH. Best: %s, +%s each (%d%%). /crank flips"):format(
    #good, link, ns.Money(best.profit), math.floor(best.margin * 100 + 0.5)))
  if ns.RefreshUI then ns.RefreshUI() end
end
