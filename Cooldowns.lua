local _, ns = ...

-- The arithmetic of the Cooldowns tab (CooldownUI.lua draws it): the profession cooldowns that earn money (Transmutes,
-- Mooncloth, the Salt Shaker; Data/Cooldowns.lua, tools/make_cooldown_data.py), what one use earns, what a day of waiting
-- earns, who of your characters can use each one and when it is ready again.
--
-- Saved per character (ns.CharDB(), every field is optional and checked on use):
--   cdReady[group] = server time the group is usable again (0 = it was ready when last read)
--   cdKnown[spellID] = true: the recipe is known (C_SpellBook.IsSpellKnown true is proof, false proves nothing)
--   cdTools[itemID] = true: the tool item (Salt Shaker) was in the bags or bank
-- Alts are read from these, so their timers keep counting while they are logged out (the time is absolute).

local C = {}
ns.Cooldowns = C

local function charName(key) return key:match("^([^-]+)") or key end

local list, groups, byGroup, byId -- entries, groups in a fixed order, groups by id, entries by spell
local function load()
  if list then return end
  list, groups, byGroup, byId = {}, {}, {}, {}
  local db = type(ns.cooldownDB) == "table" and ns.cooldownDB or {}
  for spell, a in pairs(type(db.entries) == "table" and db.entries or {}) do
    if type(a) == "table" and type(a[4]) == "number" and a[4] > 0 and type(a[9]) == "table" then
      local e = { spell = spell, group = a[1], line = a[2], skill = a[3] or 0, seconds = a[4], days = a[4] / 86400,
                  tool = (a[5] or 0) ~= 0 and a[5] or nil, out = a[6], count = math.max(1, a[7] or 1), name = a[8] or "?",
                  inputs = a[9], recipeItem = (a[10] or 0) ~= 0 and a[10] or nil, focus = a[11] }
      list[#list + 1] = e
      byId[spell] = e
      local g = byGroup[e.group]
      if not g then
        local def = type(db.groups) == "table" and db.groups[e.group] or nil
        g = { id = e.group, line = e.line, name = def and def[1] or e.name, entries = {} }
        byGroup[e.group] = g
        groups[#groups + 1] = g
      end
      g.entries[#g.entries + 1] = e
    end
  end
  table.sort(list, function(a, b) return a.spell < b.spell end)
  table.sort(groups, function(a, b) return a.id < b.id end)
  for _, g in ipairs(groups) do table.sort(g.entries, function(a, b) return a.spell < b.spell end) end
end

function C.List() load(); return list end
function C.Groups() load(); return groups end
function C.Entry(spell) load(); return byId[spell] end
function C.Group(id) load(); return byGroup[id] end
-- Crafts of the group share one timer when there is more than one.
function C.Shared(e) load(); local g = byGroup[e.group]; return g ~= nil and #g.entries > 1 end

-- Every item the tab prices or shows (the market scan keeps them): inputs, results, tools, recipe items.
function C.Items()
  load()
  local seen, out = {}, {}
  local function add(id) if type(id) == "number" and not seen[id] then seen[id] = true; out[#out + 1] = id end end
  for _, e in ipairs(list) do
    add(e.out); add(e.tool); add(e.recipeItem)
    for i = 1, #e.inputs, 2 do add(e.inputs[i]) end
  end
  return out
end

-- The item of a row's icon: the tool when there is one (the Salt Shaker), else what the craft makes.
function C.IconItem(e) return e.tool or e.out end

-- ---- Reading the client

-- Seconds left of a spell cooldown (0 when ready), nil when the client has no answer.
local function spellRemaining(spell)
  if not (C_Spell and C_Spell.GetSpellCooldown) then return end
  local ok, info = pcall(C_Spell.GetSpellCooldown, spell)
  if not (ok and type(info) == "table" and type(info.startTime) == "number" and type(info.duration) == "number") then return end
  if info.startTime > 0 and info.duration > 0 then return math.max(0, info.startTime + info.duration - ns.Clock()) end
  return 0
end

-- Seconds left of an item's cooldown (0 when ready), nil when the client has no answer.
local function itemRemaining(item)
  local fn = (C_Container and C_Container.GetItemCooldown) or (C_Item and C_Item.GetItemCooldown)
  if not fn then return end
  local ok, start, duration = pcall(fn, item)
  if not (ok and type(start) == "number" and type(duration) == "number") then return end
  if start > 0 and duration > 0 then return math.max(0, start + duration - ns.Clock()) end
  return 0
end

local function shape(cd)
  for _, k in ipairs({ "cdReady", "cdKnown", "cdTools" }) do
    if type(cd[k]) ~= "table" then cd[k] = {} end
  end
end

-- Reads the cooldowns of this character from the client into the saved data. True when something changed.
function C.ReadSelf()
  if not ns.db then return false end
  load()
  local cd = ns.CharDB()
  shape(cd)
  local changed = false
  local isKnown = C_SpellBook and C_SpellBook.IsSpellKnown
  local now = ns.Now()
  local latest = {} -- group -> the latest ready time read (0 = ready)
  for _, e in ipairs(list) do
    local left
    if e.tool then
      local owned = ns.OwnedCount(e.tool) > 0
      if (cd.cdTools[e.tool] == true) ~= owned then cd.cdTools[e.tool] = owned or nil; changed = true end
      if owned then left = itemRemaining(e.tool) end
    else
      if isKnown and cd.cdKnown[e.spell] ~= true then
        local ok, k = pcall(isKnown, e.spell)
        if ok and k == true then cd.cdKnown[e.spell] = true; changed = true end
      end
      if cd.cdKnown[e.spell] == true then left = spellRemaining(e.spell) end
    end
    if left ~= nil then
      local t = left > 0 and (now + math.floor(left)) or 0
      if t > (latest[e.group] or 0) or latest[e.group] == nil then latest[e.group] = t end
    end
  end
  for g, t in pairs(latest) do
    local old = cd.cdReady[g]
    local same = old == t or (type(old) == "number" and old > 0 and t > 0 and math.abs(old - t) <= 5)
    if not same then cd.cdReady[g] = t; changed = true end
  end
  return changed
end

-- ---- What a character can do

local function profRank(cd, line)
  for _, p in ipairs(type(cd.professions) == "table" and cd.professions or {}) do
    if type(p) == "table" and p.line == line then return tonumber(p.rank) or 0 end
  end
end

local function knows(cd, e)
  if type(cd.cdKnown) == "table" and cd.cdKnown[e.spell] == true then return true end
  if type(cd.known) == "table" and cd.known[e.spell] == true then return true end
  local r = type(cd.recipes) == "table" and cd.recipes[e.spell]
  return type(r) == "table" and r.learned == true
end

-- What stops a character from using a craft: "can" (nothing), "learn" (has the skill, not the recipe), "skill" (the profession
-- is too low), "tool" (has the skill, not the tool item), "none" (no such profession).
function C.Can(key, e)
  local cd = ns.db.chars[key]
  if type(cd) ~= "table" then return "none" end
  local rank = profRank(cd, e.line)
  if not rank then return "none" end
  if e.tool then
    if rank < e.skill then return "skill" end
    if not (type(cd.cdTools) == "table" and cd.cdTools[e.tool] == true) then return "tool" end
    return "can"
  end
  if knows(cd, e) then return "can" end
  if rank < e.skill then return "skill" end
  return "learn"
end

-- When a character can use the group again: "ready", "wait" (second value: seconds left) or "unknown". Reads what was saved
-- (the live reading and the profession window scan, whichever says later).
function C.Ready(key, group)
  local cd = ns.db.chars[key]
  if type(cd) ~= "table" then return "unknown" end
  local best, known = 0, false
  local t = type(cd.cdReady) == "table" and cd.cdReady[group]
  if type(t) == "number" then best, known = t, true end
  load()
  local g = byGroup[group]
  for _, e in ipairs(g and g.entries or {}) do
    local r = type(cd.recipes) == "table" and cd.recipes[e.spell]
    local rc = type(r) == "table" and r.cd
    if type(rc) == "table" and not rc.guess and type(rc.ready) == "number" then
      known = true
      if rc.ready > best then best = rc.ready end
    end
  end
  if not known then return "unknown" end
  local left = best - ns.Now()
  if left > 0 then return "wait", left end
  return "ready", 0
end

-- ---- The rows

-- The stored-recipe shape of a cooldown craft, for the cost resolution and the shopping list.
local function pseudoRecipe(e, learned)
  local reagents = {}
  for i = 1, #e.inputs - 1, 2 do reagents[#reagents + 1] = { items = { e.inputs[i] }, count = e.inputs[i + 1] } end
  return { name = e.name, profession = ns.ProfessionName(e.line), output = e.out, qtyMin = e.count, qtyMax = e.count,
           reagents = reagents, learned = learned, line = e.line, learnSkill = e.skill > 0 and e.skill or nil,
           cooldown = true }
end

-- A calculation run that never crafts a cooldown item through another cooldown craft (the other Transmutes share the
-- timer, so they are no way to get a Transmute's material).
local function cooldownRun()
  local run = ns.NewRun()
  for out, ids in pairs(run.byOutput) do
    local keep = {}
    for _, id in ipairs(ids) do if not byId[id] then keep[#keep + 1] = id end end
    run.byOutput[out] = #keep > 0 and keep or nil
  end
  return run
end

local function perDay(profit, e) return profit and profit / e.days or nil end

local function better(a, b)
  if a.perDay ~= b.perDay then
    if a.perDay == nil then return false end
    if b.perDay == nil then return true end
    return a.perDay > b.perDay
  end
  return a.entry.spell < b.entry.spell
end

-- Sorts rows by a column: name, who, profit, day, ready. Missing values go last; ties keep the ranking.
local SORT_VALUE = {
  name = function(r) return r.entry.name:lower() end,
  who = function(r) return (r.charKey and charName(r.charKey) or r.who):lower() end,
  profit = function(r) return r.profit end,
  day = function(r) return r.perDay end,
  ready = function(r) return r.readyAt end,
}
C.SORT_ASC = { name = true, who = true, ready = true }

function C.Sort(rows, key, desc)
  local rank = {}
  for i, r in ipairs(rows) do rank[r] = i end
  local fn = key and SORT_VALUE[key]
  if not fn then return end
  table.sort(rows, function(a, b)
    local va, vb = fn(a), fn(b)
    if va == vb then return rank[a] < rank[b] end
    if va == nil then return false end
    if vb == nil then return true end
    if desc then return va > vb end
    return va < vb
  end)
end

-- Builds the rows. Per profession group (Transmutes are one) and per character that can use something of it: the character's
-- best craft by profit per day. When nobody can: one row for the best craft of the character with the highest skill, "learn"
-- (skill is enough), "get <tool>" or "needs skill N". Professions nobody has are left out unless Include unlearned from all
-- professions is on. Returns { rows, stats = { ready, noprice } }.
function C.Compute()
  load()
  C.ReadSelf()
  local s = ns.db.settings
  local run = cooldownRun()
  local me = ns.CharKey()
  local keys = ns.PoolKeys()
  local showAll = s.includeUnlearned and s.unlearnedAll
  local priced = {}
  local function price(e, learned)
    local k = e.spell .. (learned and "l" or "u")
    local p = priced[k]
    if p == nil then
      p = ns.EvalRecipe(run, e.spell, { recipe = pseudoRecipe(e, learned), learned = learned, mine = learned, crafters = {} }) or false
      priced[k] = p
    end
    return p or nil
  end
  local rows, noprice = {}, 0

  local function make(g, e, key, whoKind, who)
    local row = price(e, whoKind == "char" or e.tool ~= nil) -- a tool is not a recipe to learn
    local r = { kind = "cd", entry = e, group = g, key = g.id .. "|" .. (key or ""), recipeID = e.spell, itemID = C.IconItem(e),
                row = row, profit = row and row.profit or nil, charKey = key, whoKind = whoKind, who = who, learned = whoKind == "char",
                mine = key == me, days = e.days }
    r.perDay = perDay(r.profit, e)
    if whoKind == "char" then
      local st, left = C.Ready(key, g.id)
      r.ready, r.left = st, left
      r.readyAt = st == "ready" and 0 or st == "wait" and (ns.Now() + left) or nil
    end
    return r
  end

  for _, g in ipairs(groups) do
    local people = {}
    for _, key in ipairs(keys) do
      local cd = ns.db.chars[key]
      local rank = type(cd) == "table" and profRank(cd, g.line)
      if rank then people[#people + 1] = { key = key, rank = rank } end
    end
    if #people > 0 or showAll then
      local made = false
      for _, p in ipairs(people) do
        local best
        for _, e in ipairs(g.entries) do
          if C.Can(p.key, e) == "can" then
            local r = make(g, e, p.key, "char", charName(p.key))
            if not best or better(r, best) then best = r end
          end
        end
        if best then rows[#rows + 1] = best; made = true end
      end
      if not made then
        local top = people[1]
        for _, p in ipairs(people) do if p.rank > top.rank then top = p end end
        local pick, pickState
        local function consider(e, st)
          local r = make(g, e, nil, st, "")
          local tier, ptier = st == "skill" and 2 or 1, pickState == "skill" and 2 or 1
          local win
          if not pick or tier ~= ptier then
            win = not pick or tier < ptier
          elseif st == "skill" and e.skill ~= pick.entry.skill then
            win = e.skill < pick.entry.skill -- the nearest goal first
          else
            win = better(r, pick)
          end
          if win then pick, pickState = r, st end
        end
        for _, e in ipairs(g.entries) do
          local st = top and C.Can(top.key, e) or "skill"
          if st ~= "can" then consider(e, st == "none" and "skill" or st) end
        end
        if pick then
          pick.whoKind = pickState
          pick.learned = false
          pick.row = price(pick.entry, pick.entry.tool ~= nil)
          pick.profit = pick.row and pick.row.profit or nil
          pick.perDay = perDay(pick.profit, pick.entry)
          pick.who = pickState == "skill" and ("needs skill %d"):format(pick.entry.skill)
            or pickState == "tool" and ("get " .. pick.entry.name) or "learn"
          pick.holder = top and top.key or nil -- the character that would do it
          rows[#rows + 1] = pick
        end
      end
    end
  end
  local ready = 0
  for _, r in ipairs(rows) do
    if not r.row then noprice = noprice + 1 end
    if r.ready == "ready" then ready = ready + 1 end
  end
  table.sort(rows, better)
  return { rows = rows, stats = { ready = ready, noprice = noprice } }
end

-- The craft options of a row's group for its tooltip: { entry, state, profit, perDay } for every craft of the group, best first.
function C.Options(r)
  local out = {}
  local key = r.charKey or r.holder
  local run = cooldownRun()
  for _, e in ipairs(r.group.entries) do
    local usable = key ~= nil and C.Can(key, e) == "can"
    local p = ns.EvalRecipe(run, e.spell, { recipe = pseudoRecipe(e, usable), learned = usable, mine = false, crafters = {} })
    out[#out + 1] = { entry = e, usable = usable, profit = p and p.profit or nil, perDay = p and perDay(p.profit, e) or nil }
  end
  table.sort(out, function(a, b)
    if a.usable ~= b.usable then return a.usable end
    return better(a, b)
  end)
  return out
end

-- The most profitable ready cooldown of this character (the login note), or nil.
function C.BestReady()
  local best
  for _, r in ipairs(C.Compute().rows) do
    if r.mine and r.whoKind == "char" and r.ready == "ready" and r.profit and r.profit > 0
      and (not best or r.profit > best.profit) then best = r end
  end
  return best
end

-- ---- Keeping the saved timers current

local read = ns.Debounce(3, function()
  if C.ReadSelf() and ns.db and ns.db.settings.mode == "cooldowns" and ns.RefreshUI then ns.RefreshUI(true) end
end, "cooldown read")

local ef = CreateFrame("Frame")
ef:RegisterEvent("PLAYER_LOGIN")
ef:RegisterEvent("SPELL_UPDATE_COOLDOWN")
ef:RegisterEvent("BAG_UPDATE_COOLDOWN")
ef:RegisterEvent("BAG_UPDATE_DELAYED")
ef:RegisterEvent("SKILL_LINES_CHANGED")
ef:RegisterEvent("PLAYER_LOGOUT")
ns.OnScript(ef, "OnEvent", function(_, event)
  if event == "PLAYER_LOGOUT" then C.ReadSelf(); return end
  read()
end, "cooldown event")
