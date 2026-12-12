local _, ns = ...

-- Leveling: which crafts raise a profession skill in the fewest crafts (orange, yellow, green), earning the most inside that, and a plan from
-- the current skill to a target. The Leveling tab (LevelUI.lua) shows it; this file is the arithmetic.
--
-- The skill colours are in LevelColors.lua and the route solver (grid, windows, plan, stages, route maths) in
-- LevelPlan.lua; both load after this file and read what it exports in ns.LevelPriv.
--
-- Skill-up chance (classic approximation, the real formula is not published by the client): a craft is orange until
-- the skill reaches its yellow threshold and always raises the skill; from yellow to gray the chance falls in a
-- straight line from 1 to 0, chance = (gray - skill) / (gray - yellow), the same for yellow and green; at gray and
-- above it is 0. The thresholds (yellow, green, gray) are estimated from the skill needed to learn the craft and kept
-- inside the ranges Forever players' sightings allow (Data/SkillColors.lua) and the colours this account saw in its own
-- profession windows (CraftRankDB.colorSeen); see ns.SkillColors.

local L = {}
ns.Leveling = L

local CAP_SHARE = 0.5   -- a plan never makes more than this share of what is listed on the AH of one item
local BAND_YELLOW = 0.5 -- chance from which a craft counts as yellow (at most two crafts per skill point)
local MIN_CHANCE = 0.25 -- a plan skips crafts that rarely raise the skill when a likelier one can be used
local PRICEY_MULT = 4     -- "pricey" without a budget: materials per skill point over this many times the cheapest usable craft's ...
local PRICEY_FLOOR = 10000 -- ... and over 1g (copper)
local SCARCE_MULT = 3     -- a scarce reagent (cooldown-made, or 1-2 listed) counts this many times its price when crafts are compared
local THIN_LISTED = 3     -- fewer listed than this (but at least 1): the reagent is thin
local COOLDOWN_DAYS = 3   -- an item made only by a craft with a cooldown of this many days or more is scarce (Salt Shaker, Mooncloth)
local COOLDOWN_SUPPLY = 2 -- crafts a cooldown-made reagent allows when the scan shows nothing listed

-- ---- Professions and skills

-- What you can level: { key, who, line, name, rank, max, mine, label, gather } for every profession of every pooled
-- character that has crafts in the data (0.22.1: or nodes to gather: Herbalism, Mining ore, `gather = true`). Yours first. The current skill of yours is read from the client, and what the
-- client reports now is used even when nothing was stored yet (login, first run).
function L.Professions()
  local out = {}
  local me = ns.CharKey()
  local live, liveLines = {}, {}
  for _, p in ipairs(ns.DetectProfessions and ns.DetectProfessions() or {}) do live[p.line] = p; liveLines[#liveLines + 1] = p.line end
  table.sort(liveLines)
  local function add(key)
    local cd = ns.db.chars[key]
    if type(cd) ~= "table" then return end
    local who = key:match("^([^-]+)") or key
    local list = {}
    local have = {}
    for _, p in ipairs(type(cd.professions) == "table" and cd.professions or {}) do
      if type(p) == "table" and type(p.line) == "number" then list[#list + 1] = p; have[p.line] = true end
    end
    if key == me then
      for _, line in ipairs(liveLines) do if not have[line] then list[#list + 1] = live[line] end end
    end
    for _, p in ipairs(list) do
      local lv = key == me and live[p.line] or nil
      local function entry(gather)
        local e = { key = key, who = who, line = p.line, name = lv and lv.name or p.name or ns.ProfessionName(p.line),
                    rank = tonumber(lv and lv.rank or p.rank) or 0, max = tonumber(lv and lv.max or p.max) or 0, mine = key == me }
        e.id = key .. "#" .. p.line
        if gather then
          -- the nodes of a profession that also has crafts (Mining: smelting) are a second entry: "Mining ore"
          e.gather = true
          e.id = e.id .. "g"
          if #ns.BundledLine(p.line) > 0 then e.name = e.name .. " ore" end
        end
        e.label = e.name .. (e.mine and " (yours)" or (" (" .. who .. ")"))
        out[#out + 1] = e
      end
      if #ns.BundledLine(p.line) > 0 then entry(false) end
      if ns.Gathering and ns.Gathering.Has(p.line) then entry(true) end
    end
  end
  add(me)
  local rest = {}
  for _, key in ipairs(ns.PoolKeys()) do if key ~= me then rest[#rest + 1] = key end end
  table.sort(rest)
  for _, key in ipairs(rest) do add(key) end
  return out
end

-- Names of the pooled characters whose professions were never read (they have to log in once with this version).
function L.Unread()
  local out = {}
  local me = ns.CharKey()
  local keys = {}
  for _, key in ipairs(ns.PoolKeys()) do if key ~= me then keys[#keys + 1] = key end end
  table.sort(keys)
  for _, key in ipairs(keys) do
    local cd = ns.db.chars[key]
    if type(cd) ~= "table" or type(cd.professions) ~= "table" or #cd.professions == 0 then
      out[#out + 1] = key:match("^([^-]+)") or key
    end
  end
  return out
end

-- The profession picked in the tab: the saved choice, else the first of yours.
function L.Pick(list)
  list = list or L.Professions()
  local want = ns.db.settings.levelPick
  for _, p in ipairs(list) do if p.id == want then return p, list end end
  return list[1], list
end

-- The highest skill the profession can reach (300 in classic). NOT the character's current maximum (75 as an Apprentice):
-- the target can be set above it to plan ahead, the plan then trains the next rank when it gets there.
function L.AbsMax(pick)
  return ns.Training.AbsMax(pick and pick.max)
end

-- The target: the saved one (kept inside rank+1 .. the profession's maximum), else rank + 25, and while the rank is below
-- the current maximum not above it (the default plan needs no training unless the skill is already at the maximum).
function L.Target(pick)
  if not pick then return end
  local cap = L.AbsMax(pick)
  if pick.rank >= cap then return cap end
  local t = tonumber(ns.db.settings.levelTarget)
  if not t then
    t = pick.rank + 25
    if pick.max > pick.rank then t = math.min(t, pick.max) end
  end
  return math.max(pick.rank + 1, math.min(cap, math.floor(t)))
end

-- ---- Candidates: every craft of the profession with its price result

local cands, candSig

local function isKnownBy(e, who)
  for _, c in ipairs(e.crafters or {}) do if c == who then return true end end
  return false
end

-- ---- Scarce reagents

-- Items that only a long-cooldown craft makes (Refined Deeprock Salt: the Salt Shaker, once in 3 days, Mooncloth: 4 days).
-- Transmutes (a day or two, many alchemists) are not scarce.
local cdMade
local function cooldownMade(itemID)
  if not cdMade then
    cdMade = {}
    for _, e in pairs(ns.cooldownDB and ns.cooldownDB.entries or {}) do
      if type(e) == "table" and e[6] and e[6] ~= 0 and (e[4] or 0) >= COOLDOWN_DAYS * 86400 then cdMade[e[6]] = true end
    end
  end
  return cdMade[itemID] == true
end
L.CooldownMade = cooldownMade

-- The reagents of a priced craft that are hard to get in numbers: bought on the AH and made only on a long cooldown, or
-- with 1-2 listed. Returns the list { itemID, count, unit, why = "cooldown" | "thin", listed, supply = crafts the listings allow (or nil) }
-- and the extra copper per craft the plan counts for them (they weigh SCARCE_MULT times; the real prices stay as they are).
local function scarceParts(row)
  local out, extra = nil, 0
  for _, p in ipairs(row.cost and row.cost.parts or {}) do
    if p.source == "AH" then
      local info = ns.Market and ns.Market.Info and ns.Market.Info(p.itemID)
      local listed = info and tonumber(info.listed) or nil
      local why
      if cooldownMade(p.itemID) then why = "cooldown"
      elseif listed and listed >= 1 and listed < THIN_LISTED then why = "thin" end
      if why then
        local supply
        if listed and listed >= 1 then supply = math.max(1, math.floor(listed * CAP_SHARE / math.max(1, p.count)))
        elseif why == "cooldown" then supply = COOLDOWN_SUPPLY end
        out = out or {}
        out[#out + 1] = { itemID = p.itemID, count = p.count, unit = p.unit, why = why, listed = listed, supply = supply }
        extra = extra + p.unit * p.count * (SCARCE_MULT - 1)
      end
    end
  end
  return out, extra
end

-- Evaluates every craft of the pick's profession once (cost, sale, listed, thresholds, how to learn it).
-- Returns the candidate list and { nodata = n crafts without any skill information, noprice = n without a price }.
function L.Candidates(pick)
  local run = ns.NewRun()
  local ids = {}
  for id, e in pairs(run.pool) do
    local r = e.recipe
    if type(r) == "table" and (r.line == pick.line or (r.line == nil and r.profession == pick.name)) then ids[id] = e end
  end
  for _, id in ipairs(ns.BundledLine(pick.line)) do
    if not ids[id] then
      local e = ns.BundledEntry(id)
      if e then ids[id] = e end
    end
  end
  local out, stats = {}, { nodata = 0, noprice = 0, nodataIDs = {}, nopriceIDs = {} }
  for id, e in pairs(ids) do
    local colors = ns.SkillColors(id, e.recipe)
    if not colors then
      stats.nodata = stats.nodata + 1
      stats.nodataIDs[#stats.nodataIDs + 1] = id
    else
      local knows = isKnownBy(e, pick.who)
      local e2 = { recipe = e.recipe, learned = knows, mine = knows and pick.mine, crafters = e.crafters or {}, bundled = e.bundled }
      local row = ns.EvalRecipe(run, id, e2, true)
      if not row then
        stats.noprice = stats.noprice + 1
        stats.nopriceIDs[#stats.nopriceIDs + 1] = id
      else
        local c = { recipeID = id, row = row, recipe = e.recipe, itemID = row.itemID, colors = colors, learned = knows,
                    altKnows = (not knows) and #(e.crafters or {}) > 0 and e.crafters[1] or nil,
                    perCraft = row.profit, listed = row.listed, yield = row.yield }
        c.scarce, c.markup = scarceParts(row)
        c.matCost = row.costTotal + (c.markup or 0) -- materials per craft as the ranking sees them
        if c.scarce then
          for _, sp in ipairs(c.scarce) do
            if sp.supply and (not c.supplyCap or sp.supply < c.supplyCap) then c.supplyCap, c.supplyItem = sp.supply, sp.itemID end
          end
        end
        if not knows then
          local acq = ns.RecipeAcquire(id, e.recipe)
          c.acq, c.learnCost = acq, acq.cost
          c.quest, c.factionOnly = acq.quest, acq.otherFaction -- "Alliance only" / "Horde only": not learnable for this character
        end
        out[#out + 1] = c
      end
    end
  end
  table.sort(out, function(a, b) return a.recipeID < b.recipeID end)
  return out, stats
end

-- Volume rule: outputs listed at least Min listed come first, outputs without listing data next, thin ones last.
local function volumeGroup(c)
  local min = ns.db.settings.minListed or 0
  if c.listed == nil then return 2 end
  return c.listed >= min and 1 or 3
end

-- Bands of expected crafts per skill point: 1 = orange (1 craft), 2 = yellow (chance 0.5 and up, at most 2 crafts),
-- 3 = the rest (green, or yellow that is nearly green). Fewer crafts to reach the target comes first.
local function bandOf(p)
  if p >= 1 then return 1 end
  if p >= BAND_YELLOW then return 2 end
  return 3
end
L.Band = bandOf

local function cheapest() return ns.db.settings.levelCheapest and true or false end
L.Cheapest = cheapest

-- Pricey (affordability): a craft whose materials cost more than the budget per craft, or, with no budget set, more than
-- PRICEY_MULT times the cheapest usable craft per skill point (and over 1g). Pricey crafts rank after the others, in the table and in
-- the plan, and are used only when nothing cheaper gives skill-ups. `entries` hold `c` (candidate) and `p` (chance).
local function markPricey(entries, budget)
  if budget and budget > 0 then
    for _, e in ipairs(entries) do e.pricey = (e.c.row and e.c.row.costTotal or 0) > budget end -- the real price, not the scarcity weight
    return
  end
  local base
  for _, e in ipairs(entries) do
    if e.group < 4 and not e.excl then
      local v = (e.c.matCost or 0) / e.p
      if not base or v < base then base = v end
    end
  end
  if not base then return end
  local limit = math.max(PRICEY_FLOOR, PRICEY_MULT * base)
  for _, e in ipairs(entries) do e.pricey = (e.c.matCost or 0) / e.p > limit end
end

-- The budget (copper per craft) or nil: the setting, 0 = automatic.
function L.Budget()
  local b = tonumber(ns.db.settings.levelBudget)
  if b and b > 0 then return b end
end

-- Sort order of the ranking (table and plan). Default: affordable crafts first (see markPricey), then band, then a recipe that
-- loses gold only after every one that does not, then the volume group, then the best net per craft, then recipe ID. With
-- "Cheapest gold-wise": affordable first, volume group, then the best gold per skill point (net / chance), then recipe ID.
-- Group 4 (no way to learn it) is always last, recipes you excluded after that.
local function better(a, b)
  if (a.excl or false) ~= (b.excl or false) then return b.excl and true or false end
  local a4, b4 = a.group >= 4, b.group >= 4
  if a4 ~= b4 then return b4 end
  if (a.pricey or false) ~= (b.pricey or false) then return b.pricey and true or false end
  if cheapest() then
    if a.group ~= b.group then return a.group < b.group end
    if a.score ~= b.score then return a.score > b.score end
    return a.c.recipeID < b.c.recipeID
  end
  if a.band ~= b.band then return a.band < b.band end
  if a.neg ~= b.neg then return b.neg end
  if a.group ~= b.group then return a.group < b.group end
  if a.net ~= b.net then return a.net > b.net end
  return a.c.recipeID < b.c.recipeID
end

-- Rows of the table: crafts that raise the skill now and can be used now (learned, or learnable at this skill).
-- Each row: { recipeID, itemID, row, c (candidate), chance, color, perCraft, perPoint, crafts (per point), band, listed, group, pricey, excl }
-- `excluded` = { [recipeID] = true } the recipes the user never wants to use (shown last), `budget` = L.Budget().
function L.Rows(list, skill, learnedOnly, excluded, budget)
  local out = {}
  for _, c in ipairs(list) do
    local p, color = ns.SkillChance(c.colors, skill)
    if p > 0 and (c.learned or (not learnedOnly and c.colors.learn <= skill)) then
      local mk = c.markup or 0
      local d = { kind = "level", recipeID = c.recipeID, itemID = c.itemID, row = c.row, c = c, chance = p, p = p, color = color,
                  perCraft = c.perCraft, perPoint = c.perCraft / p, crafts = 1 / p, band = bandOf(p), listed = c.listed,
                  learned = c.learned, group = volumeGroup(c), score = (c.perCraft - mk) / p, net = c.perCraft - mk, neg = c.perCraft < 0 }
      if not c.learned and c.learnCost == nil then d.group = c.factionOnly and 5 or 4 end -- a drop or quest recipe (4), then the other faction's (5): shown last, never planned
      if excluded and excluded[c.recipeID] then d.excl = true end
      out[#out + 1] = d
    end
  end
  markPricey(out, budget)
  table.sort(out, function(a, b) return better(a, b) end)
  return out
end

-- ---- The user's route: legs and exclusions, saved per character and profession (ns.db.levelPlans[pick.id])

-- Legs { recipe, from, to } sorted by `from`, overlaps cut (a later start wins), neighbours of one recipe joined.
local function cleanLegs(list)
  local ch = {}
  for _, c in ipairs(type(list) == "table" and list or {}) do
    if type(c) == "table" and tonumber(c.from) and tonumber(c.to) and tonumber(c.recipe) and c.to > c.from then
      ch[#ch + 1] = { recipe = tonumber(c.recipe), from = math.floor(c.from), to = math.floor(c.to) }
    end
  end
  table.sort(ch, function(a, b) if a.from ~= b.from then return a.from < b.from end return a.to < b.to end)
  local out = {}
  for _, c in ipairs(ch) do
    local prev = out[#out]
    if prev and prev.to > c.from then prev.to = c.from end
    if prev and prev.to <= prev.from then out[#out] = nil; prev = out[#out] end
    if prev and prev.recipe == c.recipe and prev.to == c.from then
      prev.to = c.to
    elseif c.to > c.from then
      out[#out + 1] = c
    end
  end
  return out
end

-- { legs = { { recipe, from, to } }, excluded = { [recipeID] = true } }, repaired when saved data is damaged. 0.23.0 saved the
-- legs as `choices`: they are the same ranges and move over here (Core.lua does it once at load, this catches what is left).
local function planData(pick, create)
  if not (pick and pick.id and ns.db) then return end
  if type(ns.db.levelPlans) ~= "table" then
    if not create then return end
    ns.db.levelPlans = {}
  end
  local d = ns.db.levelPlans[pick.id]
  if type(d) ~= "table" then
    if not create then return end
    d = {}
    ns.db.levelPlans[pick.id] = d
  end
  if d.legs == nil and d.choices ~= nil then d.legs = d.choices end
  d.choices = nil
  d.legs = cleanLegs(d.legs)
  -- legs the skill has passed are done: dropped (cut where the skill is), so they no longer count as picks
  -- ("My route" and "Back to suggested" stayed on for a route identical to the suggestion)
  local rank = tonumber(pick.rank)
  if rank then
    local keep = {}
    for _, leg in ipairs(d.legs) do
      if leg.to > rank then
        if leg.from < rank then leg.from = rank end
        keep[#keep + 1] = leg
      end
    end
    d.legs = keep
  end
  local ex = {}
  for k, v in pairs(type(d.excluded) == "table" and d.excluded or {}) do
    if v and tonumber(k) then ex[tonumber(k)] = true end
  end
  d.excluded = ex
  return d
end

-- The one-time move of every saved plan from 0.23.0's `choices` to `legs` (Core.lua calls it at load).
function L.MigratePlans(db)
  db = db or ns.db
  if type(db) ~= "table" or type(db.levelPlans) ~= "table" then return 0 end
  local n = 0
  for id, d in pairs(db.levelPlans) do
    if type(d) ~= "table" then
      db.levelPlans[id] = nil
    elseif d.choices ~= nil or d.legs == nil then
      n = n + 1
      planData({ id = id }, false)
    end
  end
  return n
end

function L.Legs(pick)
  local d = planData(pick, false)
  if not d then return {}, {} end
  return d.legs, d.excluded
end

-- True when you picked a leg of your own (My route has something to show).
function L.HasPicks(pick)
  return #(L.Legs(pick)) > 0
end

-- True when you changed anything: a leg picked or a recipe excluded.
function L.HasPath(pick)
  local legs, ex = L.Legs(pick)
  return #legs > 0 or next(ex) ~= nil
end

-- The legs without the part inside [a, b).
local function carve(list, a, b)
  local out = {}
  for _, ch in ipairs(list) do
    if ch.to <= a or ch.from >= b then
      out[#out + 1] = ch
    else
      if ch.from < a then out[#out + 1] = { from = ch.from, to = a, recipe = ch.recipe } end
      if ch.to > b then out[#out + 1] = { from = b, to = ch.to, recipe = ch.recipe } end
    end
  end
  return out
end

-- Pure: `legs` with recipeID used for [from, to). Older legs in that range are replaced.
function L.LegsWith(legs, recipeID, from, to)
  local out = carve(legs, from, to)
  out[#out + 1] = { recipe = recipeID, from = from, to = to }
  return cleanLegs(out)
end

-- Pure: `legs` without the one that covers skill point s.
function L.LegsWithout(legs, s)
  local out = {}
  for _, ch in ipairs(legs) do
    if not (s >= ch.from and s < ch.to) then out[#out + 1] = ch end
  end
  return out
end

-- Use `recipeID` for [from, to) in your route.
function L.SetLeg(pick, recipeID, from, to)
  local d = planData(pick, true)
  if not (d and tonumber(from) and tonumber(to) and to > from and tonumber(recipeID)) then return false end
  d.excluded[recipeID] = nil
  d.legs = L.LegsWith(d.legs, recipeID, from, to)
  return true
end

-- Drop the leg that covers skill point s (the suggestion fills it again).
function L.DropLeg(pick, s)
  local d = planData(pick, false)
  if not d then return false end
  local n = #d.legs
  d.legs = L.LegsWithout(d.legs, s)
  return #d.legs < n
end

-- Back to the suggestion: every leg goes (exclusions stay).
function L.ClearLegs(pick)
  local d = planData(pick, false)
  if not d then return false end
  local had = #d.legs > 0
  d.legs = {}
  return had
end

-- "Never use this recipe" (on) / allow it again (off). Excluding drops the legs of that recipe.
function L.Exclude(pick, recipeID, on)
  local d = planData(pick, true)
  if not (d and tonumber(recipeID)) then return false end
  if on then
    d.excluded[recipeID] = true
    local keep = {}
    for _, ch in ipairs(d.legs) do if ch.recipe ~= recipeID then keep[#keep + 1] = ch end end
    d.legs = cleanLegs(keep)
  else
    d.excluded[recipeID] = nil
  end
  return true
end

-- Every leg and exclusion of this character's profession.
function L.Reset(pick)
  if pick and pick.id and ns.db and type(ns.db.levelPlans) == "table" then ns.db.levelPlans[pick.id] = nil end
end

-- ---- State shared with the tab

-- Results by their inputs (the route and the grid are the work; hovering a bar asks for the same ones again and again).
local cache, cacheN, candGen = {}, 0, 0
local function cached(key, fn)
  local v = cache[key]
  if v == nil then
    if cacheN >= 80 then cache, cacheN = {}, 0 end
    v = fn()
    cache[key] = v
    cacheN = cacheN + 1
  end
  return v
end

local function legsKey(legs)
  local t = {}
  for i, l in ipairs(legs or {}) do t[i] = l.recipe .. ":" .. l.from .. "-" .. l.to end
  return table.concat(t, ",")
end

local function exclKey(ex)
  local t = {}
  for id in pairs(ex or {}) do t[#t + 1] = id end
  table.sort(t)
  return table.concat(t, ",")
end

-- Recomputes everything the tab shows. Returns a state table:
-- { professions, pick, skill, target, cands, stats, rows, learnedOnly, legs, excluded, budget,
--   grid, windows, stages, suggested, mine (with legs), view ("suggested" | "mine"), plan (the route shown), compare, lanes, planFor(legs) }
function L.Compute(replan)
  local profs
  local pick
  pick, profs = L.Pick()
  local st = { professions = profs, pick = pick, rows = {}, unread = L.Unread() }
  if not pick then return st end
  if pick.gather then return ns.Gathering.Compute(pick, profs, st.unread) end -- herbs and ores: Gathering.lua
  st.skill, st.target = pick.rank, L.Target(pick)
  st.learnedOnly = ns.db.settings.levelLearnedOnly and true or false
  local sig = pick.id .. "|" .. tostring(ns.Prices.Epoch()) .. "|" .. tostring(ns.db.settings.useSubCrafts) .. "|" .. tostring(ns.db.settings.maxDepth)
  if not (replan and cands and candSig == sig) then
    cands, candSig = nil, sig
    local list, stats = L.Candidates(pick)
    cands = { list = list, stats = stats }
    candGen = candGen + 1
  end
  st.cands, st.stats = cands.list, cands.stats
  st.legs, st.excluded = L.Legs(pick)
  st.budget = L.Budget()
  st.rows = L.Rows(st.cands, st.skill, st.learnedOnly, st.excluded, st.budget)
  if st.target and st.target > st.skill then
    local level
    if pick.mine and UnitLevel then
      local ok, lv = pcall(UnitLevel, "player")
      level = ok and tonumber(lv) or nil
    end
    local base = table.concat({ candGen, pick.id, st.skill, st.target, st.learnedOnly and 1 or 0, st.budget or 0, cheapest() and 1 or 0,
                                exclKey(st.excluded), pick.max or 0, level or 0 }, "|")
    local ctx = { line = pick.line, max = pick.max, level = level, mine = pick.mine, excluded = st.excluded, budget = st.budget }
    st.grid = cached(base .. "|grid", function() return L.Grid(st.cands, st.skill, st.target, st.learnedOnly, st.excluded, st.budget) end)
    st.windows = cached(base .. "|win", function() return L.Windows(st.grid, st.skill) end)
    st.planFor = function(legs)
      return cached(base .. "|plan|" .. legsKey(legs), function()
        local c2 = {}
        for k, v in pairs(ctx) do c2[k] = v end
        c2.legs = legs
        return L.Plan(st.cands, st.skill, st.target, st.learnedOnly, c2, st.grid)
      end)
    end
    st.suggested = st.planFor({})
    st.mine = #st.legs > 0 and st.planFor(st.legs) or nil
    st.view = (st.mine and ns.db.settings.levelRoute == "mine") and "mine" or "suggested"
    st.plan = st.view == "mine" and st.mine or st.suggested
    st.compare = st.mine and L.Compare(st.mine, st.suggested) or nil
    st.stages = cached(base .. "|stages", function() return L.Tag(L.Stages(st.windows, st.skill, st.target), st.windows, st.grid, st.skill, st.target) end)
    st.lanes = L.Lanes(st)
  end
  return st
end

function L.Forget() cands, candSig = nil, nil end

-- What LevelPlan.lua uses (it loads after this file).
ns.LevelPriv = { CAP_SHARE = CAP_SHARE, MIN_CHANCE = MIN_CHANCE, cheapest = cheapest, markPricey = markPricey }
