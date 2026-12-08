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
          store[recipeID] = {
            name = info.name,
            profession = profName,
            output = schem.outputItemID,
            qtyMin = schem.quantityMin or 1,
            qtyMax = schem.quantityMax or 1,
            reagents = reagents,
            learned = info.learned and true or false,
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
