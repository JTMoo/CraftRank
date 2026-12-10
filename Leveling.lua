local _, ns = ...

-- Leveling: which crafts raise a profession skill in the fewest crafts (orange, yellow, green), earning the most inside that, and a plan from
-- the current skill to a target. The Leveling tab (LevelUI.lua) shows it; this file is the arithmetic.
--
-- Skill-up chance (classic approximation, the real formula is not published by the client): a craft is orange until
-- the skill reaches its yellow threshold and always raises the skill; from yellow to gray the chance falls in a
-- straight line from 1 to 0, chance = (gray - skill) / (gray - yellow), the same for yellow and green; at gray and
-- above it is 0. The thresholds (yellow, green, gray) come from TylesserData where Forever players saw them
-- (Data/Recipes.lua skill[]), else they are estimated from the skill needed to learn the craft; a scanned recipe's
-- colour at the skill it was scanned at corrects them.

local L = {}
ns.Leveling = L

local GAP = 60          -- gray minus learn skill of a typical classic craft (estimate when nothing else is known)
local CAP_SHARE = 0.5   -- a plan never makes more than this share of what is listed on the AH of one item
local BAND_YELLOW = 0.5 -- chance from which a craft counts as yellow (at most two crafts per skill point)
local MIN_CHANCE = 0.25 -- a plan skips crafts that rarely raise the skill when a likelier one can be used
local PRICEY_MULT = 4     -- "pricey" without a budget: materials per skill point over this many times the cheapest usable craft's ...
local PRICEY_FLOOR = 10000 -- ... and over 1g (copper)
local SCARCE_MULT = 3     -- a scarce reagent (cooldown-made, or 1-2 listed) counts this many times its price when crafts are compared
local THIN_LISTED = 3     -- fewer listed than this (but at least 1): the reagent is thin
local COOLDOWN_DAYS = 3   -- an item made only by a craft with a cooldown of this many days or more is scarce (Salt Shaker, Mooncloth)
local COOLDOWN_SUPPLY = 2 -- crafts a cooldown-made reagent allows when the scan shows nothing listed
local MAX_ALTS = 7        -- alternatives offered per step

-- ---- Thresholds

local function round(x) return math.floor(x + 0.5) end

-- The learn skill of a craft: positive when exact, negative in the data when estimated. 0 = unknown.
local function learnSkillOf(recipeID, recipe)
  local a = ns.recipeDB and ns.recipeDB.all and ns.recipeDB.all[recipeID]
  if a and a[5] and a[5] ~= 0 then return math.abs(a[5]), a[5] < 0 end
  local ls = type(recipe) == "table" and tonumber(recipe.learnSkill)
  if ls and ls ~= 0 then return math.abs(ls), ls < 0 end
  return 0
end
L.LearnSkill = learnSkillOf

-- { yellow, green, gray, learn, quality } or nil when nothing is known about the craft.
-- quality: "data" (all three thresholds seen by players), "partial" (some seen, the rest worked out),
-- "estimate" (worked out from the learn skill or from one scanned colour).
-- `corrected` is set when the colour of a scan moved a threshold.
local colorCache = setmetatable({}, { __mode = "k" })
function ns.SkillColors(recipeID, recipe)
  local S = ns.recipeDB and ns.recipeDB.skill and ns.recipeDB.skill[recipeID]
  local R = learnSkillOf(recipeID, recipe)
  local diff = type(recipe) == "table" and tonumber(recipe.diff)
  local point = type(recipe) == "table" and tonumber(recipe.diffSkill)
  local y, g, t = 0, 0, 0
  if S then y, g, t = S[1] or 0, S[2] or 0, S[3] or 0 end
  local known = (y > 0 and 1 or 0) + (g > 0 and 1 or 0) + (t > 0 and 1 or 0)
  local quality = known == 3 and "data" or known > 0 and "partial" or "estimate"
  if known == 0 and R == 0 then
    if not (diff and point) then return nil end
    -- only one scanned colour: thresholds around it, 15 apart (the commonest spacing in the data)
    if diff == 0 then y, g, t = point + 10, point + 25, point + 40
    elseif diff == 1 then y, g, t = point - 5, point + 10, point + 25
    elseif diff == 2 then y, g, t = point - 20, point - 5, point + 10
    else y, g, t = point - 30, point - 15, point end
    return { yellow = math.max(1, y), green = math.max(1, g), gray = math.max(1, t), learn = 0, quality = "estimate", corrected = true }
  end
  -- fill what the data lacks: orange runs from the learn skill to yellow, the colours then split the rest into
  -- yellow to green to gray (about half, a quarter, a quarter of the way from the learn skill to gray)
  if t > 0 then
    local r = R > 0 and R or math.max(1, t - GAP)
    local span = math.max(4, t - r)
    if y == 0 and g == 0 then y, g = r + round(span / 2), r + round(span * 3 / 4)
    elseif y == 0 then y = math.max(r, 2 * g - t)
    elseif g == 0 then g = y + round((t - y) / 2) end
  elseif y > 0 and g > 0 then
    t = g + (g - y)
  elseif y > 0 then
    local r = R > 0 and R or math.max(1, y - 30)
    local span = math.max(4, 2 * (y - r))
    t, g = r + span, y + round(span / 4)
  elseif g > 0 then
    local r = R > 0 and R or math.max(1, g - 45)
    local span = math.max(4, round((g - r) * 4 / 3))
    t, y = r + span, r + round(span / 2)
  else
    y, g, t = R + round(GAP / 2), R + round(GAP * 3 / 4), R + GAP
  end
  -- a scanned colour is a fact at that skill: move a threshold that contradicts it
  local corrected = false
  if diff and point then
    if diff == 0 and y <= point then y = point + 1; corrected = true
    elseif diff == 1 then
      if y > point then y = point; corrected = true end
      if g <= point then g = point + 1; corrected = true end
    elseif diff == 2 then
      if g > point then g = point; corrected = true end
      if t <= point then t = point + 1; corrected = true end
    elseif diff == 3 and t > point then t = point; corrected = true end
  end
  if diff and point and diff >= 2 and corrected then
    -- a green or gray scan pulled a threshold down: the lower ones follow it down
    if g >= t then g = t - 1 end
    if y >= g then y = g - 1 end
    y = math.max(1, y)
  end
  if g <= y then g = y + 1 end
  if t <= g then t = g + 1 end
  return { yellow = y, green = g, gray = t, learn = R, quality = quality, corrected = corrected or nil }
end

-- Chance that one craft raises the skill at `skill`, and the colour name the client shows.
function ns.SkillChance(colors, skill)
  if not colors then return 0, "gray" end
  if skill >= colors.gray then return 0, "gray" end
  if skill < colors.yellow then return 1, "orange" end
  local span = colors.gray - colors.yellow
  local p = span > 0 and (colors.gray - skill) / span or 0
  p = math.max(0, math.min(1, p))
  return p, skill < colors.green and "yellow" or "green"
end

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

-- ---- The user's path: choices and exclusions, saved per character and profession (ns.db.levelPlans[pick.id])

-- { choices = { { from, to, recipe } sorted by from }, excluded = { [recipeID] = true } }, repaired when saved data is damaged.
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
  local ch = {}
  for _, c in ipairs(type(d.choices) == "table" and d.choices or {}) do
    if type(c) == "table" and tonumber(c.from) and tonumber(c.to) and tonumber(c.recipe) and c.to > c.from then
      ch[#ch + 1] = { from = c.from, to = c.to, recipe = c.recipe }
    end
  end
  table.sort(ch, function(a, b) return a.from < b.from end)
  d.choices = ch
  local ex = {}
  for k, v in pairs(type(d.excluded) == "table" and d.excluded or {}) do
    if v and tonumber(k) then ex[tonumber(k)] = true end
  end
  d.excluded = ex
  return d
end

function L.Choices(pick)
  local d = planData(pick, false)
  if not d then return {}, {} end
  return d.choices, d.excluded
end

-- True when the user changed anything: a recipe chosen for a range or excluded.
function L.HasPath(pick)
  local ch, ex = L.Choices(pick)
  return #ch > 0 or next(ex) ~= nil
end

-- Removes the part of every choice that lies inside [a, b).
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

-- Use `recipeID` for the skill range [from, to). Older choices in that range are replaced.
function L.SetChoice(pick, from, to, recipeID)
  local d = planData(pick, true)
  if not (d and tonumber(from) and tonumber(to) and to > from and tonumber(recipeID)) then return false end
  d.choices = carve(d.choices, from, to)
  d.excluded[recipeID] = nil
  d.choices[#d.choices + 1] = { from = from, to = to, recipe = recipeID }
  table.sort(d.choices, function(a, b) return a.from < b.from end)
  return true
end

-- Back to the suggestion for [from, to).
function L.ClearChoice(pick, from, to)
  local d = planData(pick, false)
  if not d then return false end
  d.choices = carve(d.choices, from, to)
  return true
end

-- "Never use this recipe" (on) / allow it again (off). Excluding drops the choices of that recipe.
function L.Exclude(pick, recipeID, on)
  local d = planData(pick, true)
  if not (d and tonumber(recipeID)) then return false end
  if on then
    d.excluded[recipeID] = true
    local keep = {}
    for _, ch in ipairs(d.choices) do if ch.recipe ~= recipeID then keep[#keep + 1] = ch end end
    d.choices = keep
  else
    d.excluded[recipeID] = nil
  end
  return true
end

-- "Reset to suggested path": every choice and exclusion of this character's profession.
function L.Reset(pick)
  if pick and pick.id and ns.db and type(ns.db.levelPlans) == "table" then ns.db.levelPlans[pick.id] = nil end
end

-- The recipe the user chose for skill point s, if any.
local function chosenAt(choices, s)
  for i = #choices, 1, -1 do
    local ch = choices[i]
    if s >= ch.from and s < ch.to then return ch.recipe end
  end
end

-- ---- The plan

-- One craft as the plan or the alternatives list sees it at skill point `s`: { c, p, score, net, neg, band, group } or nil
-- when it cannot be used there (not learned and not learnable yet, no way to learn it, gray). `bought` = recipes the plan
-- learns earlier (their price is not counted again), `excluded` = recipes the user never wants.
local function entryAt(c, s, target, learnedOnly, bought, excluded)
  if excluded and excluded[c.recipeID] then return end
  local usable = c.learned or (not learnedOnly and c.learnCost ~= nil and c.colors.learn <= s)
  if not (usable and s >= (c.learned and 0 or c.colors.learn)) then return end
  local p = ns.SkillChance(c.colors, s)
  if p <= 0 then return end
  local points = math.max(1, math.min(target, c.colors.gray) - s)
  local net, score = c.perCraft, c.perCraft / p
  local neg
  if not c.learned and not (bought and bought[c.recipeID]) then
    -- the recipe price is spread over the crafts (and points) it can still give
    net = net - c.learnCost / math.max(1, points / p)
    score = score - c.learnCost / points
  end
  neg = net < 0
  -- scarce reagents weigh more in the comparison (the real prices are shown as they are)
  local mk = c.markup or 0
  net, score = net - mk, score - mk / p
  return { c = c, p = p, score = score, net = net, neg = neg, band = bandOf(p), group = volumeGroup(c) }
end

-- Greedy simulation from `from` to `target`: at every skill point the best usable craft by the ranking, a craft
-- takes 1/chance tries per point (affordable crafts first, then fewest crafts: orange, then yellow, then green; best net per craft
-- inside a band, a craft that loses gold only when nothing else is left in its band; a craft under 25% chance only when nothing
-- likelier can be used; the last two unless "Cheapest gold-wise" is on), no craft is planned for more than half of what is
-- listed (unless nothing else is left: that step is flagged `over`), a recipe you have not learned counts its price spread over
-- the points it can still give (and only those with a known price are used).
-- 0.23.0: `ctx.choices` ({ from, to, recipe } ranges the user chose: used at those skill points whenever the recipe can be used
-- there, the plan goes on from the end of the range by the ranking), `ctx.excluded` ({ [recipeID] = true }: never used) and
-- `ctx.budget` (copper of materials per craft, see markPricey). A craft that needs a scarce reagent is also capped by what is listed of it
-- (`c.supplyCap`).
-- `ctx` = { line, max (the character's current maximum skill, 0 = unknown), level, mine } lets the plan go past that maximum:
-- when the skill reaches it, a training step { train = true, rank, name, from, cap, info (ns.Training.RankInfo) } is inserted
-- (what it needs, what it costs, where) and the plan goes on to the next cap with the recipes that are learnable by then.
-- Without ctx the plan never trains (and a target above the maximum stops there).
-- Returns { from, to, reached, steps, crafts, gold, learnCost, trainCost, trains, learnRows, items }.
function L.Plan(list, from, target, learnedOnly, ctx)
  local plan = { from = from, to = from, target = target, steps = {}, crafts = 0, gold = 0, learnCost = 0, trainCost = 0, trains = {},
                 learnRows = {}, learnNames = {}, over = false, chosen = 0, cost = 0 }
  local used, usedCrafts, bought = {}, {}, {}
  local cur
  local curMax = ctx and tonumber(ctx.max) or nil
  local choices, excluded, budget = ctx and ctx.choices or {}, ctx and ctx.excluded or nil, ctx and ctx.budget or nil
  if ctx and (not curMax or curMax <= 0) then curMax = select(2, ns.Training.NextRank(from - 1)) end -- unknown: the cap of the rank the skill is in
  for s = from, target - 1 do
    if ctx and curMax and s >= curMax then
      local idx, cap = ns.Training.NextRank(curMax)
      if not idx then break end
      local info = ns.Training.RankInfo(ctx.line, idx)
      local st = { train = true, rank = idx, name = info.name, from = s, to = s, cap = cap, info = info, crafts = 0, gold = 0 }
      if info.level and info.level > 0 and ctx.level and ctx.level < info.level then st.levelShort = info.level end
      plan.steps[#plan.steps + 1] = st
      plan.trains[#plan.trains + 1] = st
      plan.trainCost = plan.trainCost + (info.cost or 0)
      curMax, cur = cap, nil
    end
    local best, bestSat, forced
    local entries, maxP = {}, 0
    for _, c in ipairs(list) do
      local e = entryAt(c, s, target, learnedOnly, bought, excluded)
      if e then
        entries[#entries + 1] = e
        if e.p > maxP then maxP = e.p end
      end
    end
    markPricey(entries, budget)
    local want = chosenAt(choices, s)
    local rare = not cheapest()
    for _, e in ipairs(entries) do
      local c = e.c
      if want and c.recipeID == want then forced = e end
      if not (rare and e.p < MIN_CHANCE and maxP > e.p) then
        local cap = c.listed and math.floor(c.listed * CAP_SHARE) or nil
        local saturated = (cap ~= nil and ((used[c.recipeID] or 0) + c.yield / e.p) > cap)
          or (c.supplyCap ~= nil and ((usedCrafts[c.recipeID] or 0) + 1 / e.p) > c.supplyCap)
        if saturated then
          if not bestSat or better(e, bestSat) then bestSat = e end
        elseif not best or better(e, best) then
          best = e
        end
      end
    end
    local pick, over = best, false
    if not pick and bestSat then pick, over = bestSat, true end
    if forced then pick, over = forced, false end
    if not pick then break end
    local c = pick.c
    used[c.recipeID] = (used[c.recipeID] or 0) + c.yield / pick.p
    usedCrafts[c.recipeID] = (usedCrafts[c.recipeID] or 0) + 1 / pick.p
    if not c.learned and not bought[c.recipeID] then
      bought[c.recipeID] = true
      plan.learnCost = plan.learnCost + c.learnCost
      plan.learnRows[#plan.learnRows + 1] = c.row
      plan.learnNames[#plan.learnNames + 1] = { name = ns.RecipeName(c.recipe), cost = c.learnCost, recipeID = c.recipeID, kind = c.acq and c.acq.best and c.acq.best.kind,
                                                how = c.acq and c.acq.drop and ns.Drops.Text(c.acq.drop) or nil }
    end
    local isChosen = forced ~= nil and pick == forced
    if over and c.supplyCap ~= nil and (usedCrafts[c.recipeID] or 0) > c.supplyCap then over = "supply" end
    if cur and cur.recipeID == c.recipeID and cur.over == over and (cur.chosen or false) == isChosen then
      cur.to = s + 1
      cur.tries = cur.tries + 1 / pick.p
      if pick.pricey then cur.pricey = true end
    else
      cur = { recipeID = c.recipeID, c = c, from = s, to = s + 1, tries = 1 / pick.p, over = over, chosen = isChosen or nil, pricey = pick.pricey or nil }
      plan.steps[#plan.steps + 1] = cur
    end
    plan.to = s + 1
    if over then plan.over = true end
  end
  plan.craftSteps = 0
  for _, st in ipairs(plan.steps) do
    if not st.train then
      st.crafts = math.max(1, math.ceil(st.tries - 1e-9))
      st.gold = st.crafts * st.c.perCraft
      st.cost = st.crafts * (st.c.row.costTotal or 0) -- materials of the step (the plan's cash outlay, before any sale)
      plan.crafts = plan.crafts + st.crafts
      plan.gold = plan.gold + st.gold
      plan.cost = plan.cost + st.cost
      plan.craftSteps = plan.craftSteps + 1
      if st.chosen then plan.chosen = plan.chosen + 1 end
    end
  end
  plan.reached = plan.to >= target
  plan.net = plan.gold - plan.learnCost - plan.trainCost
  return plan
end

-- ---- Alternatives of a step

local function plainReagent(p)
  return ("%s x%s"):format(ns.ItemName(p.itemID) or ("item " .. tostring(p.itemID)), ns.FormatCount(p.count))
end

-- Other recipes that can cover the skill range of craft step `st` (from `plan`), ranked like the plan ranks them at the
-- start of the step. Each: { c, recipeID, crafts, covers (skill it reaches), partial, mats (copper), learn, total, net, parts,
-- scarce, pricey, hint }. `ctx` = { learnedOnly, budget, excluded } like Compute passes to the plan. Second result: the recipes
-- the user excluded that would fit (to allow them again). Faction-only recipes and recipes with no way to learn them are not
-- offered, nor is the recipe the step uses.
function L.Alternatives(list, plan, st, ctx)
  ctx = ctx or {}
  local out, blocked = {}, {}
  if not (st and st.c and not st.train) then return out, blocked end
  local bought = {}
  for _, o in ipairs(plan and plan.steps or {}) do
    if o == st then break end
    if o.c and not o.c.learned then bought[o.recipeID] = true end
  end
  local target = (plan and plan.target) or st.to
  local entries = {}
  for _, c in ipairs(list) do
    local e = entryAt(c, st.from, target, ctx.learnedOnly, bought, nil)
    if e then
      e.excl = ctx.excluded and ctx.excluded[c.recipeID] or nil
      entries[#entries + 1] = e
    end
  end
  markPricey(entries, ctx.budget)
  table.sort(entries, function(a, b) return better(a, b) end)
  local cur = st.c
  for _, e in ipairs(entries) do
    local c = e.c
    if c.recipeID ~= cur.recipeID then
      -- how many crafts cover the range, and how far this recipe gets before it turns gray
      local sum, covers = 0, st.from
      for s = st.from, st.to - 1 do
        local p = ns.SkillChance(c.colors, s)
        if p <= 0 or (not c.learned and s < c.colors.learn) then break end
        sum, covers = sum + 1 / p, s + 1
      end
      if covers > st.from then
        local crafts = math.max(1, math.ceil(sum - 1e-9))
        local a = { c = c, recipeID = c.recipeID, crafts = crafts, covers = covers, partial = covers < st.to,
                    mats = crafts * (c.row.costTotal or 0), learn = (not c.learned and not bought[c.recipeID]) and c.learnCost or 0,
                    net = crafts * c.perCraft, parts = {}, scarce = c.scarce, pricey = e.pricey }
        a.total = a.mats + a.learn
        for _, p in ipairs(c.row.cost.parts) do
          a.parts[#a.parts + 1] = { itemID = p.itemID, count = p.count * crafts, unit = p.unit, source = p.source, sub = p.sub }
        end
        if e.excl then blocked[#blocked + 1] = a else out[#out + 1] = a end
      end
    end
  end
  -- why it ranks below the step's own recipe: the first reason that applies
  local curMats = st.cost or (st.crafts * (cur.row.costTotal or 0))
  for _, a in ipairs(out) do
    local why
    if a.scarce then why = ("%s is scarce"):format(ns.ItemName(a.scarce[1].itemID) or "a reagent")
    elseif a.pricey then why = "pricey"
    elseif a.partial then why = ("gray at %d"):format(a.covers)
    elseif a.crafts > st.crafts then why = ("%d more crafts"):format(a.crafts - st.crafts)
    elseif a.total > curMats then why = ("%s more"):format(ns.Money(a.total - curMats))
    elseif a.learn > 0 then why = "recipe to learn"
    else why = "lower net" end
    a.hint = why
  end
  while #out > MAX_ALTS do out[#out] = nil end
  return out, blocked
end

-- "At 75: train Journeyman, 4s 50c, trainer Brikk Keencraft, Booty Bay" for a training step (what it needs: the tooltip)
function L.TrainText(st)
  local info = st.info
  local head = ("At %d: train %s"):format(st.from, st.name)
  if info and info.cost and info.cost > 0 then head = head .. ", " .. ns.Money(info.cost) end
  return head .. ", " .. ns.Training.SourceText(info)
end

-- "120-128: ~9x Heavy Wool Bandage, +1g 20s, mats 40s" (net of the step, then what its materials cost)
function L.StepText(st, noMats)
  if st.train then return L.TrainText(st) end
  local text = ("%d-%d: ~%sx %s, %s"):format(st.from, st.to, ns.FormatCount(st.crafts), ns.RecipeName(st.c.recipe), ns.SignedMoney(st.gold))
  if noMats then return text end
  return text .. ", mats " .. ns.Money(st.cost or 0)
end

-- A craft row that stands for the whole plan, so the shopping list panel can show it (merged materials, every recipe to learn).
function L.PlanRow(plan, title)
  local parts, revenue, items, first = {}, 0, 0, nil
  for _, st in ipairs(plan.steps) do
    local row = st.c and st.c.row -- training steps have none
    if row then
      first = first or row
      for _, p in ipairs(row.cost.parts) do
        parts[#parts + 1] = { itemID = p.itemID, count = p.count * st.crafts, unit = p.unit, source = p.source, sub = p.sub }
      end
      revenue = revenue + (row.net or 0) * st.crafts
      items = items + (row.yield or 1) * st.crafts
    end
  end
  if not first then return end
  return { kind = "craft", plan = true, planTitle = title, itemID = first.itemID, recipe = first.recipe, cost = { parts = parts, total = 0 },
           net = revenue, yield = items, profit = revenue, learnRows = plan.learnRows, learned = true }
end

-- Print to chat: at most six lines (summary, up to four of steps, the recipes to learn, the training steps).
function L.PrintPlan(plan, title, list)
  local rows = 0
  local function out(text) rows = rows + 1; ns.Print(text) end
  if (plan.craftSteps or #plan.steps) == 0 then
    ns.Print(("%s: no craft gives skill-ups here."):format(title))
    return
  end
  local buy = list and list.buyCost
  out(("%s: %s crafts, net %s%s%s%s"):format(title, ns.FormatCount(plan.crafts), ns.SignedMoney(plan.net),
    (plan.trainCost or 0) > 0 and (", training " .. ns.Money(plan.trainCost)) or "",
    buy and (", buy " .. ns.Money(buy)) or "",
    plan.reached and "" or (", stops at %d"):format(plan.to)))
  local crafts = {}
  for _, st in ipairs(plan.steps) do if not st.train then crafts[#crafts + 1] = st end end
  local lines = {}
  for i, st in ipairs(crafts) do
    if i > 8 then break end
    lines[#lines + 1] = L.StepText(st)
  end
  -- two steps to a line, four lines at most (three when a training line follows)
  local per = 2
  local trains = plan.trains or {}
  local nlines = math.min(#trains > 0 and 3 or 4, math.ceil(#lines / per))
  for i = 1, nlines do
    local chunk = {}
    for j = (i - 1) * per + 1, math.min(#lines, i * per) do chunk[#chunk + 1] = lines[j] end
    local text = table.concat(chunk, "  |  ")
    if i == nlines and #crafts > nlines * per then text = text .. ("  |  +%d more step%s"):format(#crafts - nlines * per, #crafts - nlines * per == 1 and "" or "s") end
    out(text)
  end
  if #trains > 0 then
    local bits = {}
    for i, st in ipairs(trains) do
      if i > 2 then bits[#bits + 1] = ("+%d more"):format(#trains - 2); break end
      bits[#bits + 1] = L.TrainText(st)
    end
    out(table.concat(bits, "  |  "))
  end
  if #plan.learnNames > 0 then
    local bits = {}
    for i, l in ipairs(plan.learnNames) do
      if i > 3 then bits[#bits + 1] = ("+%d more"):format(#plan.learnNames - 3); break end
      bits[#bits + 1] = ("%s (%s)"):format(l.name, l.cost and ns.Money(l.cost) or l.how or "?")
    end
    out("Learn first: " .. table.concat(bits, ", "))
  end
end

-- ---- State shared with the tab

-- Recomputes everything the tab shows. Returns a state table:
-- { list (professions), pick, skill, target, cands, stats, rows, plan, learnedOnly, choices, excluded, budget }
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
  end
  st.cands, st.stats = cands.list, cands.stats
  st.choices, st.excluded = L.Choices(pick)
  st.budget = L.Budget()
  st.rows = L.Rows(st.cands, st.skill, st.learnedOnly, st.excluded, st.budget)
  if st.target and st.target > st.skill then
    local level
    if pick.mine and UnitLevel then
      local ok, lv = pcall(UnitLevel, "player")
      level = ok and tonumber(lv) or nil
    end
    st.plan = L.Plan(st.cands, st.skill, st.target, st.learnedOnly, { line = pick.line, max = pick.max, level = level, mine = pick.mine,
                                                                    choices = st.choices, excluded = st.excluded, budget = st.budget })
  end
  return st
end

function L.Forget() cands, candSig = nil, nil end
