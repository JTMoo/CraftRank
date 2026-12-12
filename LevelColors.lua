local _, ns = ...

-- The skill colours of a craft: the edges between orange, yellow, green and gray, estimated and kept inside what the
-- data and this account's sightings allow, and the chance a skill-up succeeds. Loaded after Leveling.lua.
local L = ns.Leveling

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
