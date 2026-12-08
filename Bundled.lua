local _, ns = ...

-- Recipes that ship with the addon (Data/Recipes.lua, ns.recipeDB.all), so unlearned crafts can be ranked
-- without opening any profession window. The profession window stays the authority: a scanned recipe
-- replaces the bundled one. Professions are matched by skill line ID, never by their (localized) name.
--
-- What is known about the character comes from:
--   GetProfessions / GetProfessionInfo   professions, skill ranks and skill line IDs (stored per character)
--   C_SpellBook.IsSpellKnown(recipeID)   which bundled recipes the character already knows (stored per
--                                        character, so alts count too). A "false" cannot prove a recipe is
--                                        unknown, so scanned data wins whenever it exists.

local function charName(key) return key:match("^([^-]+)") or key end

local byLine, nameCache = nil, {}

-- Recipe IDs of one skill line, sorted.
local function lineIndex()
  if byLine then return byLine end
  byLine = {}
  local all = ns.recipeDB and ns.recipeDB.all or {}
  for id, a in pairs(all) do
    local l = byLine[a[1]]
    if not l then l = {}; byLine[a[1]] = l end
    l[#l + 1] = id
  end
  for _, l in pairs(byLine) do table.sort(l) end
  return byLine
end

function ns.BundledLine(line) return lineIndex()[line] or {} end

-- Localized profession name for a skill line: what a character reported, else the client's own
-- name for the line, else the English name from the data.
function ns.ProfessionName(line)
  local n = nameCache[line]
  if n then return n end
  for _, cd in pairs(ns.db and ns.db.chars or {}) do
    for _, p in ipairs(type(cd) == "table" and type(cd.professions) == "table" and cd.professions or {}) do
      if type(p) == "table" and p.line == line and p.name then nameCache[line] = p.name; return p.name end
    end
  end
  if C_TradeSkillUI and C_TradeSkillUI.GetProfessionInfoBySkillLineID then
    local ok, info = pcall(C_TradeSkillUI.GetProfessionInfoBySkillLineID, line)
    if ok and type(info) == "table" and type(info.professionName) == "string" and info.professionName ~= "" then
      nameCache[line] = info.professionName
      return info.professionName
    end
  end
  return ns.recipeDB and ns.recipeDB.lines[line] or "?"
end

-- A bundled recipe as a stored-recipe table (same shape the profession scan saves), or nil when it makes
-- no item (enchants) and so cannot be priced. One table per recipe and learned state, shared.
local recipeCache = {}
function ns.BundledRecipe(id, learned)
  local a = ns.recipeDB and ns.recipeDB.all[id]
  if not a or a[2] == 0 then return end
  local c = recipeCache[id]
  if not c then c = {}; recipeCache[id] = c end
  local key = learned and 1 or 2
  local r = c[key]
  if r == nil then
    local reagents, flat = {}, a[7]
    for i = 1, #flat - 1, 2 do reagents[#reagents + 1] = { items = { flat[i] }, count = flat[i + 1] } end
    r = false
    if #reagents > 0 then
      r = { name = a[6], profession = ns.ProfessionName(a[1]), output = a[2], qtyMin = a[3], qtyMax = a[4],
            reagents = reagents, learned = learned and true or false, bundled = true, line = a[1],
            learnSkill = a[5] ~= 0 and a[5] or nil }
    end
    c[key] = r
  end
  return r or nil
end

-- A pool entry for a bundled recipe nobody pooled knows (the item tooltip prices a recipe item even
-- when Include unlearned is off).
function ns.BundledEntry(id)
  local r = ns.BundledRecipe(id, false)
  if r then return { recipe = r, learned = false, mine = false, crafters = {}, bundled = true } end
end

-- Bundled recipe ID by lowercase English craft name, lowest ID first (for recipe items not in the item map).
local idByName
function ns.BundledByName(name)
  if not idByName then
    idByName = {}
    for id, a in pairs(ns.recipeDB and ns.recipeDB.all or {}) do
      local key = a[6]:lower()
      if not idByName[key] or id < idByName[key] then idByName[key] = id end
    end
  end
  return idByName[name:lower()]
end

-- Name to show for a recipe: the localized name of the item it makes when the client has it
-- (bundled names are English), else the stored name.
function ns.RecipeName(r)
  if type(r) ~= "table" then return "?" end
  if r.bundled and r.output then
    local n = C_Item.GetItemNameByID(r.output)
    if type(n) == "string" and n ~= "" then return n end
  end
  return r.name or "?"
end

-- Professions of the logged-in character: { { line, name, rank, max }, ... } or nil when the API is missing.
function ns.DetectProfessions()
  if not (GetProfessions and GetProfessionInfo) then return end
  local out = {}
  local ok, err = pcall(function()
    local t = table.pack(GetProfessions())
    for i = 1, t.n do
      if t[i] then
        local name, _, rank, maxRank, _, _, line = GetProfessionInfo(t[i])
        if name and type(line) == "number" then
          out[#out + 1] = { line = line, name = name, rank = tonumber(rank) or 0, max = tonumber(maxRank) or 0 }
        end
      end
    end
  end)
  if not ok then ns.ReportError("professions", err); return end
  return out
end

-- Reads professions, skill ranks and the known bundled recipes of this character into the saved data.
function ns.RefreshProfessions()
  if not ns.db then return end
  local profs = ns.DetectProfessions()
  if not profs then return end
  local cd = ns.CharDB()
  cd.professions = profs
  local known, counts = {}, {}
  local isKnown = C_SpellBook and C_SpellBook.IsSpellKnown
  for _, p in ipairs(profs) do
    counts[p.line] = 0
    if isKnown then
      for _, id in ipairs(ns.BundledLine(p.line)) do
        local ok, k = pcall(isKnown, id)
        if ok and k == true then known[id] = true; counts[p.line] = counts[p.line] + 1 end
      end
    end
  end
  cd.known, cd.knownCount = known, counts
  wipe(nameCache)
  wipe(recipeCache) -- profession names are part of the cached recipes
  if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  if ns.RefreshUI then ns.RefreshUI(true) end
end

-- Adds the bundled recipes to the pool built from the scans (see ns.PooledRecipes):
--   * recipes a character knows (spell check), always, so ranking works before any window was opened
--   * with "Include unlearned": every other recipe of the pooled characters' professions, or of every
--     profession when "Unlearned from all professions" is on
function ns.AddBundled(pool, keys, me)
  if not (ns.recipeDB and ns.recipeDB.all) then return end
  local s = ns.db.settings
  local covered = {}
  for _, key in ipairs(keys) do
    local cd = ns.db.chars[key]
    if type(cd) == "table" and type(cd.professions) == "table" then
      local who = charName(key)
      local known = type(cd.known) == "table" and cd.known or {}
      for _, p in ipairs(cd.professions) do
        if type(p) == "table" and type(p.line) == "number" then
          covered[p.line] = true
          for _, id in ipairs(ns.BundledLine(p.line)) do
            local isKnown = known[id] == true
            local e = pool[id]
            if not e and (isKnown or s.includeUnlearned) then
              local r = ns.BundledRecipe(id, isKnown)
              if r then
                e = { recipe = r, learned = isKnown, mine = false, crafters = {}, bundled = true }
                pool[id] = e
              end
            end
            if e and isKnown then
              local have = false
              for _, c in ipairs(e.crafters) do if c == who then have = true end end
              if not have then e.crafters[#e.crafters + 1] = who end
              if key == me then e.mine = true end
              if not e.learned then
                e.learned = true -- the spell check is proof of knowing, even over an older scan
                if e.bundled then e.recipe = ns.BundledRecipe(id, true) or e.recipe end
              end
            end
          end
        end
      end
    end
  end
  if s.includeUnlearned and s.unlearnedAll then
    for line, ids in pairs(lineIndex()) do
      if not covered[line] then
        for _, id in ipairs(ids) do
          if not pool[id] then
            local r = ns.BundledRecipe(id, false)
            if r then pool[id] = { recipe = r, learned = false, mine = false, crafters = {}, bundled = true } end
          end
        end
      end
    end
  end
end

-- Skill needed to learn an unlearned recipe and what the pooled characters have:
-- { line, name, need, approx, have, who, mine, ok } where need is nil when the data does not know it
-- and have is the best skill among the pooled characters with that profession (nil when nobody has it).
-- ok is true / false when need and have are both known.
function ns.SkillStatus(recipeID)
  local a = ns.recipeDB and ns.recipeDB.all[recipeID]
  if not a then return end
  local st = { line = a[1], name = ns.ProfessionName(a[1]) }
  if a[5] ~= 0 then st.need, st.approx = math.abs(a[5]), a[5] < 0 end
  local me = ns.CharKey()
  for _, key in ipairs(ns.PoolKeys()) do
    local cd = ns.db.chars[key]
    for _, p in ipairs(type(cd) == "table" and type(cd.professions) == "table" and cd.professions or {}) do
      local rank = type(p) == "table" and tonumber(p.rank) or 0
      if type(p) == "table" and p.line == st.line and (not st.have or rank > st.have or (key == me and rank >= st.have)) then
        st.have, st.who, st.mine = rank, charName(key), key == me
      end
    end
  end
  if st.need and st.have then st.ok = st.have >= st.need end
  return st
end

-- Professions of this character that nothing was read for yet: no spell-check hits and no scan.
function ns.UnreadProfessions()
  local cd = ns.CharDB()
  local out = {}
  for _, p in ipairs(type(cd.professions) == "table" and cd.professions or {}) do
    local count = type(cd.knownCount) == "table" and cd.knownCount[p.line] or 0
    local scanned = type(cd.scanned) == "table" and cd.scanned[p.name]
    if count == 0 and not scanned and #ns.BundledLine(p.line) > 0 then out[#out + 1] = p.name end
  end
  return out
end

local refresh = ns.Debounce(2, function() ns.RefreshProfessions() end, "professions")
local ef = CreateFrame("Frame")
ef:RegisterEvent("PLAYER_LOGIN")
ef:RegisterEvent("SKILL_LINES_CHANGED")
ef:RegisterEvent("SPELLS_CHANGED")
ns.OnScript(ef, "OnEvent", function() refresh() end, "professions event")
