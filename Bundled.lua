local _, ns = ...

-- Recipes that ship with the addon (Data/Recipes.lua, ns.recipeDB.all), so unlearned crafts can be ranked
-- without opening any profession window. The profession window stays the authority: a scanned recipe
-- replaces the bundled one. Professions are matched by skill line ID, never by their (localized) name.
--
-- What is known about the character comes from:
--   ns.DetectProfessions (skill lines, GetProfessions, the open profession window)   professions, skill ranks and
--                                        skill line IDs (stored per character)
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
  return ns.LineName(line) or "?"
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

-- ---- Profession detection
--
-- Forever uses the Camelot UI, whose profession APIs differ from Mainline, so three routes are read and merged:
--   1. C_SkillInfo.GetNumSkillLines / GetSkillLineInfo (what Camelot's Skills window reads): every non-header line whose
--      skillID is a classic profession skill ID (164, 165, 197 ...), with the client's own localized name and rank.
--   2. GetProfessions / GetProfessionInfo (Camelot's professions book): the 7th return is not always a classic ID, so it is
--      normalised with C_TradeSkillUI.GetProfessionInfoBySkillLineID (professionID, parentProfessionID).
--   3. An open profession window: C_TradeSkillUI.GetBaseProfessionInfo (and the child info).
-- Lines are matched by ID only, never by the localized name. Results are merged per line, the highest rank wins.

-- Classic profession skill IDs with English names (display fallback, and the IDs that count as professions even when
-- no recipes are bundled for them). The keys of ns.recipeDB.lines count too.
local CLASSIC_LINES = {
  [40] = "Poisons", [129] = "First Aid", [164] = "Blacksmithing", [165] = "Leatherworking", [171] = "Alchemy",
  [182] = "Herbalism", [185] = "Cooking", [186] = "Mining", [197] = "Tailoring", [202] = "Engineering",
  [333] = "Enchanting", [356] = "Fishing", [393] = "Skinning", [755] = "Jewelcrafting", [773] = "Inscription",
}

function ns.IsProfessionLine(id)
  if type(id) ~= "number" then return false end
  if CLASSIC_LINES[id] then return true end
  return ns.recipeDB and ns.recipeDB.lines and ns.recipeDB.lines[id] ~= nil or false
end

function ns.LineName(id)
  return ns.recipeDB and ns.recipeDB.lines and ns.recipeDB.lines[id] or CLASSIC_LINES[id]
end

-- A skill line ID of any kind (classic, or a modern parent or child) as one of the known profession lines, or nil.
function ns.NormalizeLine(id, depth)
  if type(id) ~= "number" or id <= 0 then return nil end
  if ns.IsProfessionLine(id) then return id end
  depth = depth or 0
  if depth >= 2 or not (C_TradeSkillUI and C_TradeSkillUI.GetProfessionInfoBySkillLineID) then return nil end
  local ok, info = pcall(C_TradeSkillUI.GetProfessionInfoBySkillLineID, id)
  if not ok or type(info) ~= "table" then return nil end
  for _, cand in ipairs({ info.professionID or 0, info.parentProfessionID or 0 }) do
    if cand ~= id then
      local n = ns.NormalizeLine(cand, depth + 1)
      if n then return n end
    end
  end
end

local function str(v) return type(v) == "string" and v ~= "" and v or nil end

-- Route 1. Returns nil when the API is missing, else { raw = { { index, id, name, rank, max, parent, line } }, err }.
local function readSkills()
  if not (C_SkillInfo and C_SkillInfo.GetNumSkillLines and C_SkillInfo.GetSkillLineInfo) then return nil end
  local r = { raw = {} }
  local ok, err = pcall(function()
    for i = 1, tonumber(C_SkillInfo.GetNumSkillLines()) or 0 do
      local info = C_SkillInfo.GetSkillLineInfo(i)
      if type(info) == "table" and not info.isHeader and type(info.skillID) == "number" then
        local e = { index = i, id = info.skillID, name = str(info.name), rank = tonumber(info.rank) or 0,
                    max = tonumber(info.maxRank) or 0, parent = tonumber(info.parentSkillLineID) or 0 }
        if ns.IsProfessionLine(e.id) then e.line = e.id
        elseif ns.IsProfessionLine(e.parent) then e.line = e.parent end
        r.raw[#r.raw + 1] = e
      end
    end
  end)
  if not ok then r.err = tostring(err) end
  return r
end

-- Route 2.
local function readBook()
  if not (GetProfessions and GetProfessionInfo) then return nil end
  local r = { raw = {} }
  local ok, err = pcall(function()
    local t = table.pack(GetProfessions())
    for i = 1, t.n do
      if t[i] then
        local name, _, rank, maxRank, _, _, line, _, _, _, lineName = GetProfessionInfo(t[i])
        if name or line then
          r.raw[#r.raw + 1] = { index = t[i], id = line, name = str(name) or str(lineName), rank = tonumber(rank) or 0,
                                max = tonumber(maxRank) or 0, line = ns.NormalizeLine(line) }
        end
      end
    end
  end)
  if not ok then r.err = tostring(err) end
  return r
end

-- Route 3: the open profession window (only your own, not a linked, guild or NPC one).
local function readWindow()
  if not (C_TradeSkillUI and C_TradeSkillUI.GetBaseProfessionInfo) then return nil end
  local r = { raw = {} }
  local ok, err = pcall(function()
    if ns.IsOwnProfession and not ns.IsOwnProfession() then return end
    local base = C_TradeSkillUI.GetBaseProfessionInfo()
    if type(base) ~= "table" or not str(base.professionName) then return end
    local child = C_TradeSkillUI.GetChildProfessionInfo and C_TradeSkillUI.GetChildProfessionInfo()
    if type(child) ~= "table" then child = {} end
    local line
    for _, cand in ipairs({ base.professionID, base.parentProfessionID, child.professionID, child.parentProfessionID }) do
      line = line or ns.NormalizeLine(cand)
    end
    local rank = tonumber(base.skillLevel) or 0
    local max = tonumber(base.maxSkillLevel) or 0
    if rank == 0 then rank = tonumber(child.skillLevel) or 0 end
    if max == 0 then max = tonumber(child.maxSkillLevel) or 0 end
    r.raw[1] = { index = 1, id = base.professionID, name = str(base.professionName), rank = rank, max = max,
                 parent = base.parentProfessionID, line = line }
  end)
  if not ok then r.err = tostring(err) end
  return r
end

-- Everything the three routes say, raw, plus the merged result (nil when no route exists at all).
function ns.ReadProfessionRoutes()
  local routes = { skills = readSkills(), book = readBook(), window = readWindow() }
  if not (routes.skills or routes.book or routes.window) then return routes end
  local byLine, order = {}, {}
  for _, key in ipairs({ "skills", "book", "window" }) do
    for _, e in ipairs(routes[key] and routes[key].raw or {}) do
      if e.line then
        local m = byLine[e.line]
        if not m then
          m = { line = e.line, name = e.name, rank = e.rank, max = e.max, src = key }
          byLine[e.line] = m
          order[#order + 1] = m
        else
          if e.rank > m.rank then m.rank, m.max, m.src = e.rank, e.max, key
          elseif e.rank == m.rank and m.max == 0 then m.max = e.max end
          m.name = m.name or e.name
        end
      end
    end
  end
  for _, m in ipairs(order) do
    m.name = m.name or ns.LineName(m.line) or ("Skill " .. m.line)
  end
  table.sort(order, function(a, b) return a.line < b.line end)
  routes.merged = order
  return routes
end

-- Professions of the logged-in character: { { line, name, rank, max, src }, ... }, or nil when no API exists.
function ns.DetectProfessions()
  local ok, routes = pcall(ns.ReadProfessionRoutes)
  if not ok then ns.ReportError("professions", routes); return end
  return routes.merged
end

-- The three routes and the result as text lines (/crank professions, /crank selftest, /crank debug).
function ns.ProfessionReport(verbose)
  local routes = ns.ReadProfessionRoutes()
  local out = {}
  local names = { skills = "C_SkillInfo skill lines", book = "GetProfessions / GetProfessionInfo", window = "open profession window" }
  for _, key in ipairs({ "skills", "book", "window" }) do
    local r = routes[key]
    if not r then
      out[#out + 1] = ("%s: API missing"):format(names[key])
    else
      local rows, others = {}, {}
      for _, e in ipairs(r.raw) do
        local text = ("#%s id %s \"%s\" %d/%d%s"):format(tostring(e.index), tostring(e.id), tostring(e.name), e.rank, e.max,
          e.parent and e.parent ~= 0 and (" parent " .. e.parent) or "")
        if e.line then rows[#rows + 1] = text .. (e.line ~= e.id and (" -> line " .. e.line) or "")
        else others[#others + 1] = text end
      end
      out[#out + 1] = ("%s: %d line%s%s%s"):format(names[key], #r.raw, #r.raw == 1 and "" or "s",
        #rows > 0 and (", professions: " .. #rows) or ", no profession", r.err and (" (error: " .. r.err .. ")") or "")
      for _, t in ipairs(rows) do out[#out + 1] = "  " .. t end
      if verbose or key ~= "skills" then
        for i, t in ipairs(others) do
          if i > 12 then out[#out + 1] = ("  ... and %d more not matched"):format(#others - 12); break end
          out[#out + 1] = "  (not a profession) " .. t
        end
      elseif #others > 0 then
        out[#out + 1] = ("  %d other skill lines (weapons, languages ...) ignored"):format(#others)
      end
    end
  end
  local merged = {}
  for _, m in ipairs(routes.merged or {}) do merged[#merged + 1] = ("%s (line %d) %d/%d via %s"):format(m.name, m.line, m.rank, m.max, m.src) end
  out[#out + 1] = routes.merged and ("Result: " .. (#merged > 0 and table.concat(merged, "; ") or "no profession found")) or "Result: no profession API available"
  return out, routes
end

function ns.PrintProfessions()
  ns.Print(("Professions of %s:"):format(ns.CharKey()))
  for _, line in ipairs((ns.ProfessionReport(true))) do ns.Print("  " .. line) end
  local cd = ns.CharDB()
  local n = type(cd.professions) == "table" and #cd.professions or 0
  ns.Print(("Stored for this character: %d profession%s%s."):format(n, n == 1 and "" or "s",
    cd.profAt and (", read " .. ns.FormatAge(ns.Now() - cd.profAt) .. " ago") or ", never read"))
end

local seenProfessions = false -- a non-empty answer came this session (an empty one early at login is not trusted)
local attempts = 0
local RETRY_AFTER = { 2, 5, 10 }

-- Reads professions, skill ranks and the known bundled recipes of this character into the saved data.
function ns.RefreshProfessions()
  if not ns.db then return end
  local profs = ns.DetectProfessions()
  if not profs then return end
  if #profs == 0 and not seenProfessions then
    -- the client often has nothing to say right at login: keep what is stored and ask again a few times
    attempts = attempts + 1
    if attempts <= #RETRY_AFTER then
      ns.After(RETRY_AFTER[attempts], function() ns.RefreshProfessions() end, "professions retry")
      return
    end
  end
  if #profs > 0 then seenProfessions, attempts = true, 0 end
  local cd = ns.CharDB()
  cd.professions = profs
  cd.profAt = ns.Now()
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

-- Forgets the early-login state (tests, and a new login).
function ns.ResetProfessionRetry() seenProfessions, attempts = false, 0 end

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
            if not e and (isKnown or (s.includeUnlearned and not ns.RecipeFactionOnly(id))) then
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
          if not pool[id] and not ns.RecipeFactionOnly(id) then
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
ef:RegisterEvent("PLAYER_ENTERING_WORLD")
ef:RegisterEvent("SKILL_LINES_CHANGED")
ef:RegisterEvent("SPELLS_CHANGED")
ef:RegisterEvent("TRADE_SKILL_SHOW")
ns.OnScript(ef, "OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" then attempts = 0 end
  refresh()
end, "professions event")
