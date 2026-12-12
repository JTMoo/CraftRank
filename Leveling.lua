local _, ns = ...

-- Leveling: which crafts raise a profession skill in the fewest crafts (orange, yellow, green), earning the most inside that, and a plan from
-- the current skill to a target. The Leveling tab (LevelUI.lua) shows it; this file is the arithmetic.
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

-- ---- Thresholds


-- The learn skill of a craft: positive when exact, negative in the data when estimated. 0 = unknown.
local function learnSkillOf(recipeID, recipe)
  local a = ns.recipeDB and ns.recipeDB.all and ns.recipeDB.all[recipeID]
  if a and a[5] and a[5] ~= 0 then return math.abs(a[5]), a[5] < 0 end
  local ls = type(recipe) == "table" and tonumber(recipe.learnSkill)
  if ls and ls ~= 0 then return math.abs(ls), ls < 0 end
  return 0
end
L.LearnSkill = learnSkillOf

-- Where the colour edges lie. Two kinds of facts, both as a range per edge (yellow, green, gray): the edge is above
-- `lo` (an earlier colour was seen there) and at or below `hi` (that colour or a later one was seen there).
--  * the bundled data, Data/SkillColors.lua: `skill[id]` = proven edges, `bounds[id]` = the ranges Forever players'
--    sightings allow (TylesserData's "lowest skill seen in a colour" is only an upper bound: 0.25.1 and older read it
--    as the edge, so recipes turned green and gray earlier in game than in the addon);
--  * what this account saw itself: every scan of a profession window adds the colour at that skill to
--    `CraftRankDB.colorSeen[id]` (`ns.NoteColor`), and the recipe's last scanned colour (`diff` at `diffSkill`).
-- Where the two disagree on an edge, our own sightings win.
local NO_LO, NO_HI = -math.huge, math.huge

local function observe(lo, hi, diff, skill)
  diff, skill = tonumber(diff), tonumber(skill)
  if not diff or not skill or diff < 0 or diff > 3 then return false end
  for i = 1, 3 do
    if diff >= i then hi[i] = math.min(hi[i], skill) else lo[i] = math.max(lo[i], skill) end
  end
  return true
end

-- Adds one sighting (colour `diff` 0..3 at `skill`) to the account's colour memory. Returns true when it narrowed a range.
function ns.NoteColor(recipeID, diff, skill)
  if not ns.db or type(recipeID) ~= "number" then return false end
  diff, skill = tonumber(diff), tonumber(skill)
  if not diff or not skill or diff < 0 or diff > 3 or skill < 1 then return false end
  if type(ns.db.colorSeen) ~= "table" then ns.db.colorSeen = {} end
  local e = ns.db.colorSeen[recipeID]
  if type(e) ~= "table" then e = { 0, 0, 0, 0, 0, 0 }; ns.db.colorSeen[recipeID] = e end
  local changed = false
  for i = 1, 3 do
    local li, hiI = 2 * i - 1, 2 * i
    if diff >= i then
      local h = tonumber(e[hiI]) or 0
      if h == 0 or skill < h then e[hiI] = skill; changed = true end
    else
      local l = tonumber(e[li]) or 0
      if skill > l then e[li] = skill; changed = true end
    end
  end
  return changed
end

-- The client's gray edge for a craft (`maxTrivialLevel` of the recipe info: the game's own data, the skill at which the
-- craft turns gray). Kept in `CraftRankDB.colorGray[id]`, but only while it agrees with the colour the client shows at
-- the scanned skill (gray exactly when skill >= it); a value that disagrees is never stored and is counted in
-- `ns.grayCheck` (/crank selftest says how many agreed). Returns true when it was stored.
ns.grayCheck = { agree = 0, disagree = 0, missing = 0 }
function ns.NoteGray(recipeID, gray, diff, skill)
  if not ns.db or type(recipeID) ~= "number" then return false end
  gray = tonumber(gray)
  if not gray or gray < 1 or gray > 1000 then ns.grayCheck.missing = ns.grayCheck.missing + 1; return false end
  diff, skill = tonumber(diff), tonumber(skill)
  if diff and skill then
    if (diff == 3) ~= (skill >= gray) then ns.grayCheck.disagree = ns.grayCheck.disagree + 1; return false end
    ns.grayCheck.agree = ns.grayCheck.agree + 1
  end
  if type(ns.db.colorGray) ~= "table" then ns.db.colorGray = {} end
  if ns.db.colorGray[recipeID] == gray then return false end
  ns.db.colorGray[recipeID] = gray
  return true
end

-- lo[3], hi[3] for a craft (NO_LO / NO_HI = no bound), and whether our own sightings took part.
local function colorBounds(recipeID, recipe)
  local dLo, dHi = { NO_LO, NO_LO, NO_LO }, { NO_HI, NO_HI, NO_HI }
  local db = ns.recipeDB or {}
  local B = db.bounds and db.bounds[recipeID]
  if type(B) == "table" then
    for i = 1, 3 do
      local l, h = tonumber(B[2 * i - 1]) or 0, tonumber(B[2 * i]) or 0
      if l > 0 then dLo[i] = l end
      if h > 0 then dHi[i] = h end
    end
  end
  local S = db.skill and db.skill[recipeID]
  if type(S) == "table" then
    for i = 1, 3 do
      local e = tonumber(S[i]) or 0
      if e > 0 then dLo[i], dHi[i] = e - 1, e end -- a proven edge
    end
  end
  local oLo, oHi = { NO_LO, NO_LO, NO_LO }, { NO_HI, NO_HI, NO_HI }
  local own = false
  local seen = ns.db and type(ns.db.colorSeen) == "table" and ns.db.colorSeen[recipeID]
  if type(seen) == "table" then
    for i = 1, 3 do
      local l, h = tonumber(seen[2 * i - 1]) or 0, tonumber(seen[2 * i]) or 0
      if l > 0 then oLo[i] = l; own = true end
      if h > 0 then oHi[i] = h; own = true end
    end
  end
  if type(recipe) == "table" and recipe.learned ~= false and observe(oLo, oHi, recipe.diff, recipe.diffSkill) then own = true end
  local gray = ns.db and type(ns.db.colorGray) == "table" and tonumber(ns.db.colorGray[recipeID])
  if gray and gray > 1 then oLo[3], oHi[3] = gray - 1, gray; own = true end -- the client's own number: exact
  local lo, hi = {}, {}
  for i = 1, 3 do
    lo[i], hi[i] = math.max(dLo[i], oLo[i]), math.min(dHi[i], oHi[i])
    if lo[i] >= hi[i] then lo[i], hi[i] = oLo[i], oHi[i] end -- the data disagrees with what we saw: ours wins
    if lo[i] >= hi[i] then lo[i], hi[i] = NO_LO, NO_HI end   -- our own sightings disagree (rare): no range
  end
  return lo, hi, own
end

-- The usual shape, measured on the proven edges of Forever's crafts (Data/SkillColors.lua): yellow this many points above
-- the learn skill, gray this many, green floor((yellow + gray) / 2) (the game's rule: SkillLineAbility has no green column,
-- and every proven green edge is the floor). Only used for crafts the game table lacks.
local LEARN_BANDS = { { 75, 30, 60 }, { 150, 25, 50 }, { math.huge, 15, 45 } } -- 225+: too few proven edges, the 150-225 shape
local SHAPE = { 0, 15, 30 } -- with no learn skill: green and gray this far above yellow

local function shapeFor(R)
  if R > 0 then
    for _, b in ipairs(LEARN_BANDS) do
      if R < b[1] then return { R + b[2], R + math.floor((b[2] + b[3]) / 2), R + b[3] } end
    end
  end
  return { SHAPE[1], SHAPE[2], SHAPE[3] }
end

-- { yellow, green, gray, learn, quality, corrected } or nil when nothing is known about the craft.
-- quality: "data" (all three edges proven), "partial" (some range known), "estimate" (from the learn skill only).
-- `corrected` is set when our own sightings took part.
-- How: the usual shape from the learn skill, moved as a whole as little as possible (with no learn skill: to the middle
-- of what fits) so every edge lies in its range, then each edge clamped into its range, green halfway between.
function ns.SkillColors(recipeID, recipe)
  local R = learnSkillOf(recipeID, recipe)
  local lo, hi, own = colorBounds(recipeID, recipe)
  -- with gray exact, green = floor((yellow + gray) / 2) (the game's rule, see shapeFor) ties the
  -- two other edges: a range on green is a range on yellow and the reverse. In game the client gives gray exactly
  -- (maxTrivialLevel) and only the colour at your skill for the rest, so this is what pins yellow down as you level.
  if lo[3] ~= NO_LO and hi[3] ~= NO_HI and lo[3] + 1 == hi[3] then
    local t = hi[3]
    local yLo, yHi, gLo, gHi = lo[1], hi[1], lo[2], hi[2]
    local function tighten(i, l, h)
      local nl, nh = math.max(lo[i], l), math.min(hi[i], h)
      if nl < nh then lo[i], hi[i] = nl, nh end -- never into a contradiction
    end
    tighten(1, gLo ~= NO_LO and 2 * gLo - t or NO_LO, gHi ~= NO_HI and 2 * gHi - t + 1 or NO_HI)
    tighten(2, yLo ~= NO_LO and math.floor((yLo + 1 + t) / 2) - 1 or NO_LO, yHi ~= NO_HI and math.floor((yHi + t) / 2) + 1 or NO_HI)
  end
  local any = false
  for i = 1, 3 do if lo[i] ~= NO_LO or hi[i] ~= NO_HI then any = true end end
  if R == 0 and not any then return nil end
  local m = shapeFor(R)
  local a, b = NO_LO, NO_HI -- the shifts that keep every edge in its range
  for i = 1, 3 do
    if lo[i] ~= NO_LO then a = math.max(a, lo[i] + 1 - m[i]) end
    if hi[i] ~= NO_HI then b = math.min(b, hi[i] - m[i]) end
  end
  local s = 0
  if R > 0 then
    if a <= b then s = math.max(a, math.min(0, b)) end
  elseif a <= b and a ~= NO_LO and b ~= NO_HI then s = math.floor((a + b) / 2)
  elseif a ~= NO_LO then s = a
  elseif b ~= NO_HI then s = b end
  local e = {}
  for i = 1, 3 do
    local v = m[i] + s
    if lo[i] ~= NO_LO and v <= lo[i] then v = lo[i] + 1 end
    if hi[i] ~= NO_HI and v > hi[i] then v = hi[i] end
    e[i] = v
  end
  -- green floor((yellow + gray) / 2), inside its own range
  local g = math.floor((e[1] + e[3]) / 2)
  if lo[2] ~= NO_LO and g <= lo[2] then g = lo[2] + 1 end
  if hi[2] ~= NO_HI and g > hi[2] then g = hi[2] end
  local y, t = math.max(1, e[1]), e[3]
  -- edges may coincide only where the ranges say so: the game has crafts that go from orange straight to gray
  -- (Smelt Steel 165/165/165), elsewhere keep a point between them
  if g < y then g = y end
  if g == y and (hi[2] == NO_HI or hi[2] > y) then g = y + 1 end
  if t < g then t = g end
  if t == g and (hi[3] == NO_HI or hi[3] > g) then t = g + 1 end
  local exact = 0
  for i = 1, 3 do if lo[i] ~= NO_LO and hi[i] ~= NO_HI and lo[i] + 1 == hi[i] then exact = exact + 1 end end
  local quality = exact == 3 and "data" or any and "partial" or "estimate"
  return { yellow = y, green = g, gray = t, learn = R, quality = quality, corrected = own or nil }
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

-- ---- The grid: what every craft can do at every skill point

-- Chance of recipe `c` at skill point s, or nil when it cannot be used there (not learned and not learnable yet, no way to
-- learn it, gray). `learnedOnly` leaves out every recipe you have not learned.
local function chanceAt(c, s, learnedOnly)
  local usable = c.learned or (not learnedOnly and c.learnCost ~= nil and c.colors.learn <= s)
  if not usable then return end
  local p = ns.SkillChance(c.colors, s)
  if p <= 0 then return end
  return p
end

-- grid[s - from + 1] = { s, maxP, by = { [recipeID] = entry }, entries = { { c, p, pricey, excl, rare } } } for s = from .. target - 1. An entry is every craft that can be
-- used at s; `excl` = the recipe is on your never-use list, `rare` = chance under MIN_CHANCE while a likelier craft exists
-- (not with "Cheapest gold-wise"), `pricey` = see markPricey.
function L.Grid(list, from, target, learnedOnly, excluded, budget)
  local grid = {}
  local rare = not cheapest()
  for s = from, target - 1 do
    local entries, free, maxP, by = {}, {}, 0, {}
    for _, c in ipairs(list) do
      local p = chanceAt(c, s, learnedOnly)
      if p then
        local e = { c = c, p = p, group = 1 }
        by[c.recipeID] = e
        if excluded and excluded[c.recipeID] then
          e.excl = true
        else
          free[#free + 1] = e
          if p > maxP then maxP = p end
        end
        entries[#entries + 1] = e
      end
    end
    markPricey(free, budget)
    for _, e in ipairs(entries) do e.rare = rare and e.p < MIN_CHANCE and maxP > e.p or nil end
    grid[s - from + 1] = { s = s, maxP = maxP, entries = entries, by = by }
  end
  return grid
end

-- ---- Windows: where each recipe is worth using

-- One per recipe that can be used somewhere in [from, target): { c, recipeID, lo, hi, excl, pricey, rarePts } with the skills lo .. hi - 1
-- usable (from max(current skill, learn skill) to gray, or to where its chance falls under MIN_CHANCE while something likelier
-- exists). Sorted by lo, then recipe ID.
function L.Windows(grid, from)
  local by, out = {}, {}
  for _, g in ipairs(grid) do
    for _, e in ipairs(g.entries) do
      if not e.rare then
        local id = e.c.recipeID
        local w = by[id]
        if not w then
          w = { c = e.c, recipeID = id, lo = g.s, hi = g.s + 1, excl = e.excl, n = 0, nPricey = 0 }
          by[id] = w
          out[#out + 1] = w
        end
        w.hi = g.s + 1
        w.n = w.n + 1
        if e.pricey then w.nPricey = w.nPricey + 1 end
      end
    end
  end
  for _, w in ipairs(out) do w.pricey = w.nPricey * 2 > w.n and not w.excl or nil end
  table.sort(out, function(a, b) if a.lo ~= b.lo then return a.lo < b.lo end return a.recipeID < b.recipeID end)
  return out
end

-- ---- The route: dynamic programming over skill points

local INF = 1e30
local SWITCH_PEN = 50       -- copper per switch of recipe: a route does not hop at every point for a tiny saving
local EFFORT = 20           -- copper per craft: ties go to the route with fewer crafts
local PRICEY_PEN = 1e7      -- copper per point: a pricey recipe is used only when nothing else gives skill-ups
local OVER_PEN = 1e9        -- copper per point past what the AH listing (or a scarce reagent) allows: the last resort
local MAX_ROUNDS = 8        -- re-plans while recipes run out of supply

-- Copper the route pays for skill point s with entry e: expected crafts (1 / chance) times what one craft costs (materials, scarce
-- reagents weighing more; "Cheapest gold-wise" also takes what the craft sells for off) plus a little per craft.
local function pointCost(e)
  local c = e.c
  local per = c.matCost or 0
  if cheapest() then per = (c.markup or 0) - c.perCraft end
  local cost = (per + EFFORT) / e.p
  if e.pricey then cost = cost + PRICEY_PEN end
  return cost
end

-- One run of the dynamic programme. avail[i] = the entries allowed at point i (already narrowed by your legs); limit[recipeID] =
-- the first point from which the recipe has run out of supply (it then costs OVER_PEN). cost(i, r) of a point plus, when the
-- recipe changes, SWITCH_PEN and the price of an unlearned recipe (once per entry: a recipe left and used again pays twice here,
-- the totals count it once). Returns picks[i] = the entry used at point i.
local function solve(avail, N, limit)
  local prev
  local back, at = {}, {}
  for i = 1, N do
    local cur, bk, ea = {}, {}, {}
    local bestV, bestR = INF, nil
    if prev then
      for r, v in pairs(prev) do
        if v < bestV or (v == bestV and r < bestR) then bestV, bestR = v, r end
      end
    end
    for _, e in ipairs(avail[i]) do
      local c = e.c
      local r = c.recipeID
      local learn = c.learned and 0 or (c.learnCost or 0)
      local val, from
      if prev then
        local cont = prev[r]
        local sw = bestV + SWITCH_PEN + learn
        if cont and cont <= sw then val, from = cont, r else val, from = sw, bestR end
      else
        val, from = learn, false
      end
      local pc = pointCost(e)
      if limit[r] and i >= limit[r] then pc = pc + OVER_PEN end
      cur[r], bk[r], ea[r] = val + pc, from, e
    end
    back[i], at[i], prev = bk, ea, cur
  end
  local bestV, bestR = INF, nil
  for r, v in pairs(prev or {}) do
    if v < bestV or (v == bestV and r < bestR) then bestV, bestR = v, r end
  end
  local picks = {}
  local r = bestR
  for i = N, 1, -1 do
    picks[i] = at[i][r]
    r = back[i][r]
  end
  return picks
end

-- Walks the picks in order: which points are past what the AH listing (CAP_SHARE of it) or a scarce reagent allows. Returns the
-- first such point of every recipe (before it was limited) and the flags per point (true, or "supply").
local function supplyCheck(picks, N, limit)
  local used, usedCrafts, first, flags = {}, {}, {}, {}
  for i = 1, N do
    local e = picks[i]
    local c = e.c
    local r = c.recipeID
    local cap = c.listed and math.floor(c.listed * CAP_SHARE) or nil
    local u, uc = (used[r] or 0) + c.yield / e.p, (usedCrafts[r] or 0) + 1 / e.p
    used[r], usedCrafts[r] = u, uc
    local over = (cap ~= nil and u > cap) or (c.supplyCap ~= nil and uc > c.supplyCap)
    if over then
      flags[i] = (c.supplyCap ~= nil and uc > c.supplyCap) and "supply" or true
      if not first[r] and not (limit[r] and i >= limit[r]) then first[r] = i end
    end
  end
  return first, flags
end

-- The route from skill `from` to `target`: for every skill point one craft, chosen so that the whole route costs least (see
-- pointCost; the recipe price of an unlearned recipe once; a small price per switch), not point by point. Same rules as before:
-- crafts of the other faction or with no way to learn them are never used, `ctx.excluded` ({ [recipeID] = true }) never, only learned
-- recipes with `learnedOnly`, pricey recipes (markPricey: `ctx.budget`) last, a craft under 25% chance only when nothing likelier can
-- be used (not with "Cheapest gold-wise"), no recipe for more than half of what is listed (more only when nothing else is left: the
-- step is flagged `over`, "supply" for a scarce reagent: c.supplyCap).
-- `ctx.legs` ({ recipe, from, to } ranges you chose): at those skill points the recipe is used whenever it can be used there; the
-- points in between are filled by the same programme, so the route always reaches the target.
-- `ctx` = { line, max (the character's current maximum skill, 0 = unknown), level, mine } lets the route go past that maximum:
-- when the skill reaches it, a training step { train = true, rank, name, from, cap, info (ns.Training.RankInfo) } is inserted
-- (what it needs, what it costs, where) and the route goes on to the next cap with the recipes that are learnable by then.
-- Without ctx the route never trains (and a target above the maximum stops there).
-- Returns { from, to, reached, steps, crafts, gold, learnCost, trainCost, trains, learnRows, items, cost, total }; a step has
-- `chosen` when it follows one of your legs. `grid` (L.Grid) may be passed to save the work.
function L.Plan(list, from, target, learnedOnly, ctx, grid)
  local plan = { from = from, to = from, target = target, steps = {}, crafts = 0, gold = 0, learnCost = 0, trainCost = 0, trains = {},
                 learnRows = {}, learnNames = {}, over = false, chosen = 0, cost = 0 }
  local curMax = ctx and tonumber(ctx.max) or nil
  local legs, excluded, budget = ctx and ctx.legs or {}, ctx and ctx.excluded or nil, ctx and ctx.budget or nil
  if ctx and (not curMax or curMax <= 0) then curMax = select(2, ns.Training.NextRank(from - 1)) end -- unknown: the cap of the rank the skill is in
  grid = grid or L.Grid(list, from, target, learnedOnly, excluded, budget)
  -- 1. the points the route can cover, with the training steps in between and the entries each point may use
  local avail, trainAt, N = {}, {}, 0
  for s = from, target - 1 do
    if ctx and curMax and s >= curMax then
      local idx, cap = ns.Training.NextRank(curMax)
      if not idx then break end
      local info = ns.Training.RankInfo(ctx.line, idx)
      local st = { train = true, rank = idx, name = info.name, from = s, to = s, cap = cap, info = info, crafts = 0, gold = 0 }
      if info.level and info.level > 0 and ctx.level and ctx.level < info.level then st.levelShort = info.level end
      trainAt[s] = st
      curMax = cap
    end
    local g = grid[s - from + 1]
    local free, want = {}, nil
    for _, leg in ipairs(legs) do if s >= leg.from and s < leg.to then want = leg.recipe end end
    local forced
    for _, e in ipairs(g.entries) do
      if not e.excl then
        if not e.rare then free[#free + 1] = e end
        if want and e.c.recipeID == want then forced = e end
      end
    end
    local list2 = forced and { forced } or free
    if #list2 == 0 then
      -- nothing usable but a craft the rarity rule holds back: it is better than stopping
      for _, e in ipairs(g.entries) do if not e.excl then list2[#list2 + 1] = e end end
    end
    if #list2 == 0 then break end
    N = N + 1
    avail[N] = list2
  end
  -- 2. the cheapest route; recipes that run out of supply are limited from where they run out, and the route is worked out again
  local picks, flags
  local limit = {}
  if N > 0 then
    for _ = 1, MAX_ROUNDS do
      picks = solve(avail, N, limit)
      local first, fl = supplyCheck(picks, N, limit)
      flags = fl
      local changed = false
      for r, i in pairs(first) do
        if not limit[r] or i < limit[r] then limit[r] = i; changed = true end
      end
      if not changed then break end
    end
  end
  -- 3. steps
  local cur, bought = nil, {}
  local at = from
  for i = 1, N do
    local s = from + i - 1
    if trainAt[s] then
      local st = trainAt[s]
      plan.steps[#plan.steps + 1] = st
      plan.trains[#plan.trains + 1] = st
      plan.trainCost = plan.trainCost + (st.info.cost or 0)
      cur = nil
    end
    local e = picks[i]
    local c = e.c
    if not c.learned and not bought[c.recipeID] then
      bought[c.recipeID] = true
      plan.learnCost = plan.learnCost + c.learnCost
      plan.learnRows[#plan.learnRows + 1] = c.row
      plan.learnNames[#plan.learnNames + 1] = { name = ns.RecipeName(c.recipe), cost = c.learnCost, recipeID = c.recipeID, kind = c.acq and c.acq.best and c.acq.best.kind,
                                                how = c.acq and c.acq.drop and ns.Drops.Text(c.acq.drop) or nil }
    end
    local isChosen = false
    for _, leg in ipairs(legs) do if s >= leg.from and s < leg.to and leg.recipe == c.recipeID then isChosen = true end end
    local over = flags[i] or false
    if cur and cur.recipeID == c.recipeID and cur.over == over and (cur.chosen or false) == isChosen then
      cur.to = s + 1
      cur.tries = cur.tries + 1 / e.p
      if e.pricey then cur.pricey = true end
    else
      cur = { recipeID = c.recipeID, c = c, from = s, to = s + 1, tries = 1 / e.p, over = over, chosen = isChosen or nil, pricey = e.pricey or nil }
      plan.steps[#plan.steps + 1] = cur
    end
    plan.to = s + 1
    if over then plan.over = true end
    at = s + 1
  end
  -- a training step right at the end (the skill is on the cap and nothing was left to craft) is kept as before
  if trainAt[at] and at < target and not (plan.trains[#plan.trains] == trainAt[at]) then
    local st = trainAt[at]
    plan.steps[#plan.steps + 1] = st
    plan.trains[#plan.trains + 1] = st
    plan.trainCost = plan.trainCost + (st.info.cost or 0)
  end
  plan.craftSteps = 0
  for _, st in ipairs(plan.steps) do
    if not st.train then
      st.crafts = math.max(1, math.ceil(st.tries - 1e-9))
      st.gold = st.crafts * st.c.perCraft
      st.cost = st.crafts * (st.c.row.costTotal or 0) -- materials of the step (the route's cash outlay, before any sale)
      plan.crafts = plan.crafts + st.crafts
      plan.gold = plan.gold + st.gold
      plan.cost = plan.cost + st.cost
      plan.craftSteps = plan.craftSteps + 1
      if st.chosen then plan.chosen = plan.chosen + 1 end
    end
  end
  plan.reached = plan.to >= target
  plan.net = plan.gold - plan.learnCost - plan.trainCost
  plan.total = plan.cost + plan.learnCost -- what the route costs: materials and recipes (training is the same on every route)
  return plan
end

-- The steps as the lists show them (route steps, Print to chat, a leg's shopping list): adjacent steps of one recipe become one,
-- "your pick" when any part is a pick. The raw `plan.steps` stay as they are (the map draws an outline per leg); every raw craft step
-- gets `group`, the number of its merged step. Training steps are kept. Cached on the plan.
function L.Merged(plan)
  if plan.merged then return plan.merged end
  local out = {}
  for _, st in ipairs(plan.steps) do
    local last = out[#out]
    if not st.train and last and not last.train and last.recipeID == st.recipeID and last.to == st.from and last.over == st.over then
      last.to = st.to
      last.crafts, last.gold, last.cost = last.crafts + st.crafts, last.gold + st.gold, last.cost + st.cost
      last.tries = last.tries + st.tries
      last.chosen = (last.chosen or st.chosen) and true or nil
      last.pricey = (last.pricey or st.pricey) and true or nil
      last.parts[#last.parts + 1] = st
      st.group = #out
    elseif st.train then
      out[#out + 1] = st
    else
      local m = { recipeID = st.recipeID, c = st.c, from = st.from, to = st.to, tries = st.tries, over = st.over, chosen = st.chosen, pricey = st.pricey,
                  crafts = st.crafts, gold = st.gold, cost = st.cost, parts = { st }, merged = true }
      out[#out + 1] = m
      st.group = #out
    end
  end
  plan.merged = out
  return out
end

-- ---- Stages and tags

-- The skill points where a new stage may start: the caps, where a recipe becomes usable, turns yellow, or ends. Stages shorter than
-- MIN_STAGE (or a 16th of the range) are joined to the one before, the caps always stay.
local MIN_STAGE = 5
function L.Stages(windows, from, target)
  local caps, cut = {}, {}
  for _, cap in ipairs(ns.Training.Caps()) do if cap > from and cap < target then caps[cap] = true; cut[cap] = true end end
  for _, w in ipairs(windows) do
    if not w.excl and not w.pricey then
      for _, x in ipairs({ w.lo, w.c.colors.yellow, w.hi }) do if x > from and x < target then cut[x] = true end end
    end
  end
  local xs = {}
  for x in pairs(cut) do xs[#xs + 1] = x end
  table.sort(xs)
  local minLen = math.max(MIN_STAGE, math.ceil((target - from) / 16))
  local stages, start = {}, from
  for _, x in ipairs(xs) do
    if caps[x] or (x - start >= minLen and target - x >= minLen) then
      stages[#stages + 1] = { from = start, to = x, capEnd = caps[x] or nil }
      start = x
    end
  end
  stages[#stages + 1] = { from = start, to = target }
  return stages
end

-- Up to three recipes per stage get a tag: cheap (least gold per skill point), fast (fewest crafts per skill point), profit (the best
-- sale per skill point, when anything earns). Only recipes usable in the whole stage, never pricey or excluded ones. A recipe you have
-- not learned counts its price spread over its window. Sets stage.tags = { cheap = recipeID, fast = ..., profit = ... } and
-- stage.cost (copper per skill point of the cheap one).
function L.Tag(stages, windows, grid, from, target)
  local cheap = cheapest()
  for _, sg in ipairs(stages) do
    local best = {}
    for _, w in ipairs(windows) do
      if not w.excl and not w.pricey and w.lo <= sg.from and w.hi >= sg.to then
        local c = w.c
        local n, crafts, gold, earn = 0, 0, 0, 0
        for s = sg.from, sg.to - 1 do
          local e = grid[s - from + 1].by[c.recipeID]
          if not e or e.rare then n = 0; break end
          n = n + 1
          crafts = crafts + 1 / e.p
          gold = gold + (c.matCost or 0) / e.p
          earn = earn + c.perCraft / e.p
        end
        if n > 0 then
          local learn = c.learned and 0 or (c.learnCost or 0) / math.max(1, math.min(w.hi, target) - math.max(w.lo, from))
          local v = { id = c.recipeID, gold = gold / n + learn, crafts = crafts / n, earn = earn / n - learn }
          if not best.cheap or v.gold < best.cheap.gold or (v.gold == best.cheap.gold and v.id < best.cheap.id) then best.cheap = v end
          if not best.fast or v.crafts < best.fast.crafts - 1e-9 or (math.abs(v.crafts - best.fast.crafts) <= 1e-9 and (v.gold < best.fast.gold or (v.gold == best.fast.gold and v.id < best.fast.id))) then best.fast = v end
          if v.earn > 0 and (not best.profit or v.earn > best.profit.earn or (v.earn == best.profit.earn and v.id < best.profit.id)) then best.profit = v end
        end
      end
    end
    sg.tags = {}
    for k, v in pairs(best) do sg.tags[k] = v.id end
    sg.cost = best.cheap and best.cheap.gold or nil
  end
  return stages
end

-- ---- Comparing your route with the suggestion

-- { cost (copper more or less: materials and recipes), crafts, learn (recipes to learn) } of `mine` minus `sug`.
function L.Compare(mine, sug)
  return { cost = (mine.total or 0) - (sug.total or 0), crafts = (mine.crafts or 0) - (sug.crafts or 0),
           learn = #(mine.learnRows or {}) - #(sug.learnRows or {}) }
end

-- "+2g 10s, 5 crafts more, 1 more recipe to learn" (only what differs); "same cost" when nothing does. `who` = "suggested" or "your route".
function L.CompareText(cmp, who)
  local bits = {}
  local cost = math.floor(cmp.cost + (cmp.cost < 0 and -0.5 or 0.5))
  if cost ~= 0 then bits[#bits + 1] = (cost > 0 and "+" or "-") .. ns.Money(math.abs(cost)) end
  if cmp.crafts ~= 0 then bits[#bits + 1] = ("%d craft%s %s"):format(math.abs(cmp.crafts), math.abs(cmp.crafts) == 1 and "" or "s", cmp.crafts > 0 and "more" or "fewer") end
  if cmp.learn ~= 0 then bits[#bits + 1] = ("%d %s recipe%s to learn"):format(math.abs(cmp.learn), cmp.learn > 0 and "more" or "fewer", math.abs(cmp.learn) == 1 and "" or "s") end
  if #bits == 0 then return ("same as %s"):format(who or "suggested") end
  return ("vs %s: %s"):format(who or "suggested", table.concat(bits, ", "))
end

-- ---- What a click on a bar does

-- The next training cap above skill x (up to `target`), else the target.
function L.NextCap(x, target)
  for _, cap in ipairs(ns.Training.Caps()) do
    if cap > x and cap <= target then return cap end
  end
  return target
end

-- The range a click on window `w` at skill x makes: from x to where the window ends or the next of your legs starts; with `shift`
-- to the next training cap. Returns from, to (nil when x is outside the window).
function L.LegRange(w, x, legs, target, shift)
  x = math.floor(x)
  if not w or x < w.lo or x >= w.hi then return end
  local to
  if shift then
    to = L.NextCap(x, target)
  else
    to = math.min(w.hi, target)
    for _, leg in ipairs(legs or {}) do
      if leg.from > x and leg.from < to then to = leg.from end
    end
  end
  if to <= x then return end
  return x, to
end

-- A craft row for one step (shopping list "for this leg"): its materials, and the recipe to learn when the step is the first to use it.
function L.LegRow(plan, st, title)
  local learnRows = {}
  local earlier = false -- a step before this one uses the recipe already: it is bought by then
  for _, s in ipairs(plan.steps or {}) do
    if s.c == st.c and s.from < st.from then earlier = true end
  end
  if not st.c.learned and not earlier then
    for _, r in ipairs(plan.learnRows or {}) do if r == st.c.row then learnRows[1] = r end end
  end
  return L.PlanRow({ steps = { st }, learnRows = learnRows }, title)
end

-- What a click on window `w` at skill x would do, for the tooltip: { from, to, covers (where the recipe really stops), crafts, mats,
-- learn (copper of the recipe, 0 when the route already has it), plan (the route with that leg), cmp (against the route shown now) }.
-- `st` is L.Compute's state.
function L.LegInfo(st, w, x, shift)
  local from, to = L.LegRange(w, x, st.legs, st.target, shift)
  if not from then return end
  local c = w.c
  local sum, covers = 0, from
  for s = from, to - 1 do
    local p = chanceAt(c, s, st.learnedOnly)
    if not p then break end
    sum, covers = sum + 1 / p, s + 1
  end
  local info = { from = from, to = to, covers = covers, crafts = math.max(1, math.ceil(sum - 1e-9)) }
  info.mats = info.crafts * (c.row.costTotal or 0)
  info.learn = 0
  if not c.learned then
    local have = false
    for _, l in ipairs(st.plan and st.plan.learnNames or {}) do if l.recipeID == c.recipeID then have = true end end
    info.learn = have and 0 or (c.learnCost or 0)
  end
  info.plan = st.planFor(L.LegsWith(st.legs, c.recipeID, from, to))
  info.cmp = L.Compare(info.plan, st.plan)
  return info
end

-- ---- Lanes: the recipes the map shows

-- One per window: { w, c, recipeID, sug (the suggested route uses it), mine (your route uses it), pick (one of your legs), tags = { cheap, fast, profit },
-- relevant }. Order: the recipes of the route shown, then the other route's, then the tagged ones, then the rest by cost per skill point at
-- their start; pricey ones after those, excluded ones last. `relevant` = the first group plus the best RELEVANT of the rest.
local RELEVANT = 14
function L.Lanes(st)
  local lanes, by = {}, {}
  for _, w in ipairs(st.windows) do
    local ln = { w = w, c = w.c, recipeID = w.recipeID, tags = {} }
    lanes[#lanes + 1] = ln
    by[w.recipeID] = ln
  end
  local rank, n = {}, 0
  local function mark(plan, key)
    for _, s in ipairs(plan and plan.steps or {}) do
      local ln = s.recipeID and by[s.recipeID]
      if ln then
        ln[key] = true
        if not rank[ln] then n = n + 1; rank[ln] = n end
      end
    end
  end
  mark(st.plan, "shown")
  mark(st.view == "mine" and st.suggested or st.mine, "other")
  for _, s in ipairs(st.suggested and st.suggested.steps or {}) do if s.recipeID and by[s.recipeID] then by[s.recipeID].sug = true end end
  for _, s in ipairs(st.mine and st.mine.steps or {}) do if s.recipeID and by[s.recipeID] then by[s.recipeID].mine = true end end
  for _, leg in ipairs(st.legs or {}) do if by[leg.recipe] then by[leg.recipe].pick = true end end
  for _, sg in ipairs(st.stages or {}) do
    for tag, id in pairs(sg.tags or {}) do
      local ln = by[id]
      if ln then
        ln.tags[tag] = true
        if not rank[ln] then n = n + 1; rank[ln] = 1000 + n end
      end
    end
  end
  local function pp(ln)
    local c = ln.c
    local p = ns.SkillChance(c.colors, ln.w.lo)
    return ((c.matCost or 0) + EFFORT) / math.max(p, 0.01)
  end
  table.sort(lanes, function(a, b)
    local ga = a.w.excl and 3 or a.w.pricey and 2 or 1
    local gb = b.w.excl and 3 or b.w.pricey and 2 or 1
    if ga ~= gb then return ga < gb end
    local ra, rb = rank[a], rank[b]
    if (ra ~= nil) ~= (rb ~= nil) then return ra ~= nil end
    if ra and rb and ra ~= rb then return ra < rb end
    local pa, pb = pp(a), pp(b)
    if pa ~= pb then return pa < pb end
    return a.recipeID < b.recipeID
  end)
  local rest = 0
  for _, ln in ipairs(lanes) do
    if rank[ln] or ln.pick then
      ln.relevant = true
    else
      rest = rest + 1
      ln.relevant = rest <= RELEVANT and not ln.w.excl or nil
    end
  end
  return lanes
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
  for _, st in ipairs(L.Merged(plan)) do if not st.train then crafts[#crafts + 1] = st end end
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
