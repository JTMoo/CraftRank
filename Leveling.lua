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

-- Sort order of the ranking (table and plan). Default: band, then a recipe that loses gold only after every one that
-- does not, then the volume group, then the best net per craft, then recipe ID. With "Cheapest gold-wise": volume
-- group, then the best gold per skill point (net / chance), then recipe ID. Group 4 (no way to learn it) is always last.
local function better(a, b)
  local a4, b4 = a.group >= 4, b.group >= 4
  if a4 ~= b4 then return b4 end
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
-- Each row: { recipeID, itemID, row, c (candidate), chance, color, perCraft, perPoint, crafts (per point), band, listed, group }
function L.Rows(list, skill, learnedOnly)
  local out = {}
  for _, c in ipairs(list) do
    local p, color = ns.SkillChance(c.colors, skill)
    if p > 0 and (c.learned or (not learnedOnly and c.colors.learn <= skill)) then
      local d = { kind = "level", recipeID = c.recipeID, itemID = c.itemID, row = c.row, c = c, chance = p, color = color,
                  perCraft = c.perCraft, perPoint = c.perCraft / p, crafts = 1 / p, band = bandOf(p), listed = c.listed,
                  learned = c.learned, group = volumeGroup(c), score = c.perCraft / p, net = c.perCraft, neg = c.perCraft < 0 }
      if not c.learned and c.learnCost == nil then d.group = c.factionOnly and 5 or 4 end -- a drop or quest recipe (4), then the other faction's (5): shown last, never planned
      out[#out + 1] = d
    end
  end
  table.sort(out, function(a, b) return better(a, b) end)
  return out
end

-- ---- The plan

-- Greedy simulation from `from` to `target`: at every skill point the best usable craft by the ranking, a craft
-- takes 1/chance tries per point (fewest crafts first: orange, then yellow, then green; best net per craft inside a band, a
-- craft that loses gold only when nothing else is left in its band; a craft under 25% chance only when nothing likelier can
-- be used; both unless "Cheapest gold-wise" is on), no craft is planned for more than half of what is listed (unless nothing else is
-- left: that step is flagged `over`), a recipe you have not learned counts its price spread over the points it can still
-- give (and only those with a known price are used).
-- `ctx` = { line, max (the character's current maximum skill, 0 = unknown), level, mine } lets the plan go past that maximum:
-- when the skill reaches it, a training step { train = true, rank, name, from, cap, info (ns.Training.RankInfo) } is inserted
-- (what it needs, what it costs, where) and the plan goes on to the next cap with the recipes that are learnable by then.
-- Without ctx the plan never trains (and a target above the maximum stops there).
-- Returns { from, to, reached, steps, crafts, gold, learnCost, trainCost, trains, learnRows, items }.
function L.Plan(list, from, target, learnedOnly, ctx)
  local plan = { from = from, to = from, target = target, steps = {}, crafts = 0, gold = 0, learnCost = 0, trainCost = 0, trains = {},
                 learnRows = {}, learnNames = {}, over = false }
  local used, bought = {}, {}
  local cur
  local curMax = ctx and tonumber(ctx.max) or nil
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
    local best, bestSat
    local entries, maxP = {}, 0
    for _, c in ipairs(list) do
      local usable = c.learned or (not learnedOnly and c.learnCost ~= nil and c.colors.learn <= s)
      if usable and s >= (c.learned and 0 or c.colors.learn) then
        local p = ns.SkillChance(c.colors, s)
        if p > 0 then
          local points = math.max(1, math.min(target, c.colors.gray) - s)
          local net, score = c.perCraft, c.perCraft / p
          if not c.learned and not bought[c.recipeID] then
            -- the recipe price is spread over the crafts (and points) it can still give
            net = net - c.learnCost / math.max(1, points / p)
            score = score - c.learnCost / points
          end
          entries[#entries + 1] = { c = c, p = p, score = score, net = net, neg = net < 0, band = bandOf(p), group = volumeGroup(c) }
          if p > maxP then maxP = p end
        end
      end
    end
    local rare = not cheapest()
    for _, e in ipairs(entries) do
      local c = e.c
      if not (rare and e.p < MIN_CHANCE and maxP > e.p) then
        local cap = c.listed and math.floor(c.listed * CAP_SHARE) or nil
        local saturated = cap ~= nil and ((used[c.recipeID] or 0) + c.yield / e.p) > cap
        if saturated then
          if not bestSat or better(e, bestSat) then bestSat = e end
        elseif not best or better(e, best) then
          best = e
        end
      end
    end
    local pick, over = best, false
    if not pick and bestSat then pick, over = bestSat, true end
    if not pick then break end
    local c = pick.c
    used[c.recipeID] = (used[c.recipeID] or 0) + c.yield / pick.p
    if not c.learned and not bought[c.recipeID] then
      bought[c.recipeID] = true
      plan.learnCost = plan.learnCost + c.learnCost
      plan.learnRows[#plan.learnRows + 1] = c.row
      plan.learnNames[#plan.learnNames + 1] = { name = ns.RecipeName(c.recipe), cost = c.learnCost, recipeID = c.recipeID, kind = c.acq and c.acq.best and c.acq.best.kind,
                                                how = c.acq and c.acq.drop and ns.Drops.Text(c.acq.drop) or nil }
    end
    if cur and cur.recipeID == c.recipeID and cur.over == over then
      cur.to = s + 1
      cur.tries = cur.tries + 1 / pick.p
    else
      cur = { recipeID = c.recipeID, c = c, from = s, to = s + 1, tries = 1 / pick.p, over = over }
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
      plan.crafts = plan.crafts + st.crafts
      plan.gold = plan.gold + st.gold
      plan.craftSteps = plan.craftSteps + 1
    end
  end
  plan.reached = plan.to >= target
  plan.net = plan.gold - plan.learnCost - plan.trainCost
  return plan
end

-- "At 75: train Journeyman, 4s 50c, trainer Brikk Keencraft, Booty Bay" for a training step (what it needs: the tooltip)
function L.TrainText(st)
  local info = st.info
  local head = ("At %d: train %s"):format(st.from, st.name)
  if info and info.cost and info.cost > 0 then head = head .. ", " .. ns.Money(info.cost) end
  return head .. ", " .. ns.Training.SourceText(info)
end

-- "120-128: ~9x Heavy Wool Bandage, +1g 20s"
function L.StepText(st)
  if st.train then return L.TrainText(st) end
  return ("%d-%d: ~%sx %s, %s"):format(st.from, st.to, ns.FormatCount(st.crafts), ns.RecipeName(st.c.recipe), ns.SignedMoney(st.gold))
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
-- { list (professions), pick, skill, target, cands, stats, rows, plan, learnedOnly }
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
  st.rows = L.Rows(st.cands, st.skill, st.learnedOnly)
  if st.target and st.target > st.skill then
    local level
    if pick.mine and UnitLevel then
      local ok, lv = pcall(UnitLevel, "player")
      level = ok and tonumber(lv) or nil
    end
    st.plan = L.Plan(st.cands, st.skill, st.target, st.learnedOnly, { line = pick.line, max = pick.max, level = level, mine = pick.mine })
  end
  return st
end

function L.Forget() cands, candSig = nil, nil end
