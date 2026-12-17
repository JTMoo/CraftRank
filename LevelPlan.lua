local _, ns = ...

-- The route of the Leveling tab: the grid of what each craft can do at every skill point, the windows where a recipe is
-- worth using, the dynamic program that picks the route, stages and tags, the comparison with your own route, the
-- click maths and the text. Loaded after Leveling.lua.
local L = ns.Leveling
local P = ns.LevelPriv
local CAP_SHARE, MIN_CHANCE = P.CAP_SHARE, P.MIN_CHANCE
local cheapest, markPricey = P.cheapest, P.markPricey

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
-- 1. The points the route can cover: the entries each point may use, with the training steps in between. Returns the
-- entries per point (avail), the training step per point (trainAt) and the number of points (N).
local function routePoints(from, target, ctx, grid, legs, curMax)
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
  return avail, trainAt, N
end

-- 2. The cheapest route. Recipes that run out of supply are limited from where they run out, and the route is worked out
-- again. Returns the entry picked per point and the supply flags (both nil without points).
local function solvePicks(avail, N)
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
  return picks, flags
end

-- 3. The steps: adjacent points of one recipe form one step (a change of pick, of over-supply or of the leg's recipe starts
-- a new one), and a training step goes in front of the point where the skill reaches its cap.
local function addSteps(plan, from, N, picks, flags, legs, trainAt, target)
  local cur, bought = nil, {}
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
  end
  -- a training step right at the end (the skill is on the cap and nothing was left to craft) is kept as before
  local at = from + N
  if trainAt[at] and at < target and not (plan.trains[#plan.trains] == trainAt[at]) then
    local st = trainAt[at]
    plan.steps[#plan.steps + 1] = st
    plan.trains[#plan.trains + 1] = st
    plan.trainCost = plan.trainCost + (st.info.cost or 0)
  end
end

-- 4. Totals of the steps (crafts, gold, materials), then the route's reach, net and total.
local function finishTotals(plan, target)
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
end

function L.Plan(list, from, target, learnedOnly, ctx, grid)
  local plan = { from = from, to = from, target = target, steps = {}, crafts = 0, gold = 0, learnCost = 0, trainCost = 0, trains = {},
                 learnRows = {}, learnNames = {}, over = false, chosen = 0, cost = 0 }
  local curMax = ctx and tonumber(ctx.max) or nil
  local legs, excluded, budget = ctx and ctx.legs or {}, ctx and ctx.excluded or nil, ctx and ctx.budget or nil
  if ctx and (not curMax or curMax <= 0) then curMax = select(2, ns.Training.NextRank(from - 1)) end -- unknown: the cap of the rank the skill is in
  grid = grid or L.Grid(list, from, target, learnedOnly, excluded, budget)
  local avail, trainAt, N = routePoints(from, target, ctx, grid, legs, curMax)
  local picks, flags = solvePicks(avail, N)
  addSteps(plan, from, N, picks, flags, legs, trainAt, target)
  finishTotals(plan, target)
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
-- their start; pricey ones after those, excluded ones last. `relevant` = the first group, the excluded ones (so they can be used
-- again) plus the best RELEVANT of the rest.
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
    elseif ln.w.excl then
      ln.relevant = true -- never used: kept in view (greyed, last) so "Use again" is one right-click away
    else
      rest = rest + 1
      ln.relevant = rest <= RELEVANT or nil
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
