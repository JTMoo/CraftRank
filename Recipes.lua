local _, ns = ...

local REAGENT_FINISHING = (Enum and Enum.CraftingReagentType and Enum.CraftingReagentType.Finishing) or 2
local REAGENT_MODIFYING = (Enum and Enum.CraftingReagentType and Enum.CraftingReagentType.Modifying) or 0

local function recipeIDs()
  if C_TradeSkillUI.GetAllRecipeIDs then
    local ids = C_TradeSkillUI.GetAllRecipeIDs()
    if ids and #ids > 0 then return ids end
  end
  return C_TradeSkillUI.GetFilteredRecipeIDs() or {}
end

local function isOwnProfession()
  if C_TradeSkillUI.IsTradeSkillLinked and C_TradeSkillUI.IsTradeSkillLinked() then return false end
  if C_TradeSkillUI.IsTradeSkillGuild and C_TradeSkillUI.IsTradeSkillGuild() then return false end
  if C_TradeSkillUI.IsNPCCrafting and C_TradeSkillUI.IsNPCCrafting() then return false end
  return true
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

-- Reads every recipe of the open profession window into the saved data.
function ns.ScanProfession()
  if not ns.db or not isOwnProfession() then return end
  local base = C_TradeSkillUI.GetBaseProfessionInfo()
  local profName = base and base.professionName or "?"
  local store = ns.CharDB().recipes
  local added = 0

  for _, recipeID in ipairs(recipeIDs()) do
    local info = C_TradeSkillUI.GetRecipeInfo(recipeID)
    if info and not info.isDummyRecipe and not info.isRecraft then
      local ok, schem = pcall(C_TradeSkillUI.GetRecipeSchematic, recipeID, false)
      if ok and schem and schem.outputItemID then
        local reagents, valid = {}, true
        for _, slot in ipairs(schem.reagentSlotSchematics or {}) do
          if slot.required and slot.reagentType ~= REAGENT_FINISHING
            and slot.reagentType ~= REAGENT_MODIFYING then
            local options = {}
            for _, r in ipairs(slot.reagents or {}) do
              if r.itemID then options[#options + 1] = r.itemID end
            end
            if #options == 0 then
              valid = false -- currency-only reagent, cannot price it
            else
              reagents[#reagents + 1] = { items = options, count = slot.quantityRequired or 1 }
            end
          end
        end
        if valid and #reagents > 0 then
          local prev = store[recipeID]
          store[recipeID] = {
            name = info.name,
            profession = profName,
            output = schem.outputItemID,
            qtyMin = schem.quantityMin or 1,
            qtyMax = schem.quantityMax or 1,
            reagents = reagents,
            learned = info.learned and true or false,
            cd = readCooldown(recipeID, info.name, prev and prev.cd),
          }
          added = added + 1
        end
      end
    end
  end

  if added > 0 then
    if ns.InvalidateTipCache then ns.InvalidateTipCache() end
    ns.lastScan = ("%s: %d recipes"):format(profName, added)
    if ns.RefreshUI then ns.RefreshUI() end
  end
end

-- Debounce: the list-update event fires many times while the window opens.
local pending = false
local function queueScan()
  if pending then return end
  pending = true
  C_Timer.After(0.5, function()
    pending = false
    local ok, err = pcall(ns.ScanProfession)
    if not ok then ns.Print("Scan failed: " .. tostring(err)) end
  end)
end

local ef = CreateFrame("Frame")
ef:RegisterEvent("TRADE_SKILL_SHOW")
ef:RegisterEvent("TRADE_SKILL_LIST_UPDATE")
ef:RegisterEvent("TRADE_SKILL_DATA_SOURCE_CHANGED")
ef:SetScript("OnEvent", queueScan)
