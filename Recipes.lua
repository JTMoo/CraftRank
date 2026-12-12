local _, ns = ...

local REAGENT_FINISHING = (Enum and Enum.CraftingReagentType and Enum.CraftingReagentType.Finishing) or 2
local REAGENT_MODIFYING = (Enum and Enum.CraftingReagentType and Enum.CraftingReagentType.Modifying) or 0

local function recipeIDs()
  if C_TradeSkillUI.GetAllRecipeIDs then
    local ids = C_TradeSkillUI.GetAllRecipeIDs()
    if ids and #ids > 0 then return ids end
  end
  if C_TradeSkillUI.GetFilteredRecipeIDs then return C_TradeSkillUI.GetFilteredRecipeIDs() or {} end
  return {}
end

local function isOwnProfession()
  if C_TradeSkillUI.IsTradeSkillLinked and C_TradeSkillUI.IsTradeSkillLinked() then return false end
  if C_TradeSkillUI.IsTradeSkillGuild and C_TradeSkillUI.IsTradeSkillGuild() then return false end
  if C_TradeSkillUI.IsNPCCrafting and C_TradeSkillUI.IsNPCCrafting() then return false end
  return true
end

ns.RecipeIDs, ns.IsOwnProfession = recipeIDs, isOwnProfession

-- Text without color codes, textures and links (for chat and tooltips that add their own color).
function ns.PlainText(text)
  if type(text) ~= "string" then return "" end
  text = text:gsub("|H.-|h(.-)|h", "%1"):gsub("|T.-|t", ""):gsub("|A.-|a", "")
  text = text:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|n", "\n")
  return (text:gsub("^%s+", ""):gsub("%s+$", ""))
end

-- Where the client says an unlearned recipe comes from (vendor, drop, trainer, quest...), as the
-- profession window shows it. nil when the client has none. GetRecipeSourceText is used by Blizzard's
-- own recipe form for unlearned recipes.
local function sourceText(recipeID)
  if not C_TradeSkillUI.GetRecipeSourceText then return end
  local ok, text = pcall(C_TradeSkillUI.GetRecipeSourceText, recipeID)
  if ok and type(text) == "string" and text ~= "" then return text end
end
ns.RecipeSourceText = sourceText

-- True when the profession list leaves unlearned recipes out: the filtered list was used and the
-- window's "Unlearned" filter is off. nil when that cannot be told.
function ns.UnlearnedHidden()
  if C_TradeSkillUI.GetAllRecipeIDs then
    local ok, ids = pcall(C_TradeSkillUI.GetAllRecipeIDs)
    if ok and type(ids) == "table" and #ids > 0 then return nil end
  end
  if not C_TradeSkillUI.GetShowUnlearned then return nil end
  local ok, show = pcall(C_TradeSkillUI.GetShowUnlearned)
  if ok and type(show) == "boolean" then return not show end
end

-- Current server time in seconds.
function ns.Now()
  return GetServerTime and GetServerTime() or time()
end

-- English recipe names that are known to have a cooldown. Only a hint for recipes never seen on
-- cooldown (the API only reports a cooldown while it runs); other locales rely on being seen once.
local COOLDOWN_NAMES = { "^Transmute", "^Mooncloth$", "^Spellcloth$", "^Shadowcloth$", "^Primal Mooncloth$",
  "^Salt Shaker$", "^Create Salt Shaker$" }

local function looksLikeCooldown(name)
  for _, p in ipairs(COOLDOWN_NAMES) do if name and name:find(p) then return true end end
  return false
end

-- Cooldown record for a recipe: { ready = server time it is usable (0 = now), length = longest
-- remaining time seen, day = resets at a fixed time of day, guess = only the name says so } or nil.
-- C_TradeSkillUI.GetRecipeCooldown is only used by Blizzard's modern professions UI, so it is guarded.
local function readCooldown(recipeID, name, prev)
  local now = ns.Now()
  if C_TradeSkillUI.GetRecipeCooldown then
    local ok, remaining, isDay = pcall(C_TradeSkillUI.GetRecipeCooldown, recipeID)
    if ok then
      if type(remaining) == "number" and remaining > 0 then
        return { ready = now + remaining, length = math.max(prev and prev.length or 0, remaining), day = isDay and true or false }
      elseif prev and not prev.guess then
        return { ready = 0, length = prev.length, day = prev.day } -- known cooldown craft, ready now
      elseif prev or looksLikeCooldown(name) then
        return { ready = 0, day = prev and prev.day or false } -- API works and says no cooldown running
      end
      return nil
    end
  end
  if prev then return prev end
  if looksLikeCooldown(name) then return { guess = true } end
end

-- Stores one recipe of the open profession window. Returns true when it was saved.
local function scanRecipe(recipeID, store, profName, skill, line)
  local info = C_TradeSkillUI.GetRecipeInfo(recipeID)
  if not info or info.isDummyRecipe or info.isRecraft then return false end
  local ok, schem = pcall(C_TradeSkillUI.GetRecipeSchematic, recipeID, false)
  if not (ok and schem and schem.outputItemID) then return false end
  local reagents = {}
  for _, slot in ipairs(schem.reagentSlotSchematics or {}) do
    if slot.required and slot.reagentType ~= REAGENT_FINISHING
      and slot.reagentType ~= REAGENT_MODIFYING then
      local options = {}
      for _, r in ipairs(slot.reagents or {}) do
        if r.itemID then options[#options + 1] = r.itemID end
      end
      if #options == 0 then return false end -- currency-only reagent, cannot price it
      reagents[#reagents + 1] = { items = options, count = slot.quantityRequired or 1 }
    end
  end
  if #reagents == 0 then return false end
  local prev = store[recipeID]
  local learned = info.learned and true or false
  local src = not learned and sourceText(recipeID) or nil
  store[recipeID] = {
    name = info.name or ("Recipe " .. recipeID),
    profession = profName,
    line = line, -- the classic skill line ID when the client's IDs could be mapped (the Leveling tab matches on it)
    output = schem.outputItemID,
    qtyMin = schem.quantityMin or 1,
    qtyMax = schem.quantityMax or 1,
    reagents = reagents,
    learned = learned,
    src = src, srcPlain = src and ns.PlainText(src) or nil,
    cd = readCooldown(recipeID, info.name, prev and prev.cd),
    -- the colour the client shows at the current skill (0 orange, 1 yellow, 2 green, 3 gray): one measured point for
    -- the Leveling tab (ns.SkillColors corrects the bundled thresholds with it)
    diff = type(info.relativeDifficulty) == "number" and skill and info.relativeDifficulty or nil,
    diffSkill = type(info.relativeDifficulty) == "number" and skill or nil,
  }
  -- every colour seen while levelling narrows where the edges lie (kept per account: the edges are the same for every
  -- character); learned recipes only, the client's colour of an unlearned one is not trusted
  if learned and type(info.relativeDifficulty) == "number" and skill and ns.NoteColor then
    ns.NoteColor(recipeID, info.relativeDifficulty, skill)
  end
  -- the client's own gray edge (TradeSkillRecipeInfo.maxTrivialLevel, the game data, exact): for every recipe the window
  -- lists, learned or not; checked against the colour shown before it is believed (ns.NoteGray)
  if ns.NoteGray then
    ns.NoteGray(recipeID, info.maxTrivialLevel, learned and info.relativeDifficulty or nil, skill)
  end
  return true
end

local CHUNK = 40 -- recipes per frame, so a big profession never freezes the game
local scanToken = 0

-- Reads every recipe of the open profession window into the saved data, a slice per frame.
-- A newer scan replaces one that is still running.
function ns.ScanProfession()
  if not ns.db or not isOwnProfession() then return end
  local base = C_TradeSkillUI.GetBaseProfessionInfo()
  local profName = base and base.professionName
  if not profName or profName == "" then return end -- no profession window open
  local skill = base and type(base.skillLevel) == "number" and base.skillLevel > 0 and base.skillLevel or nil
  local line
  if ns.NormalizeLine then
    for _, cand in ipairs({ base.professionID, base.parentProfessionID }) do line = line or ns.NormalizeLine(cand) end
  end
  local store = ns.CharDB().recipes
  local ids = recipeIDs()
  local added, index = 0, 1
  scanToken = scanToken + 1
  local token = scanToken

  local function step()
    if token ~= scanToken then return end -- replaced by a newer scan
    if not isOwnProfession() then return end -- window changed under us
    -- A different profession (or none) is open now: its own events start a new scan.
    local now = C_TradeSkillUI.GetBaseProfessionInfo()
    if not now or now.professionName ~= profName then return end
    local last = math.min(#ids, index + CHUNK - 1)
    for i = index, last do
      if scanRecipe(ids[i], store, profName, skill, line) then added = added + 1 end
    end
    index = last + 1
    if index <= #ids then
      ns.After(0, step, "profession scan")
      return
    end
    if added > 0 then
      if ns.InvalidateTipCache then ns.InvalidateTipCache() end
      ns.lastScan = ("%s: %d recipes"):format(profName, added)
      local char = ns.CharDB()
      char.scanned = char.scanned or {}
      char.scanned[profName] = ns.Now()
      -- Remembered so the help strip and selftest can say that unlearned recipes were left out.
      char.unlearnedHidden = char.unlearnedHidden or {}
      char.unlearnedHidden[profName] = ns.UnlearnedHidden() or nil
      if ns.RefreshUI then ns.RefreshUI(true) end -- recipes changed, prices did not
    end
  end
  step()
end

-- The list-update event fires many times while the window opens: one scan per burst.
local queueScan = ns.Debounce(0.5, function() ns.ScanProfession() end, "profession scan")

local ef = CreateFrame("Frame")
ef:RegisterEvent("TRADE_SKILL_SHOW")
ef:RegisterEvent("TRADE_SKILL_LIST_UPDATE")
ef:RegisterEvent("TRADE_SKILL_DATA_SOURCE_CHANGED")
ns.OnScript(ef, "OnEvent", queueScan, "profession event")
