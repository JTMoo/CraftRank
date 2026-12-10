local _, ns = ...

-- The Leveling tab: crafts that still raise a profession skill, fewest crafts per skill point first (orange, yellow, green; the best net per craft inside each), and a plan to a target
-- skill. The arithmetic is in Leveling.lua. Everything here follows the same interaction rules as the other tabs
-- (Interact.lua): hover highlight, tooltip, a click that shows something.

local L = ns.Leveling
local ROWS, ROW_H = 9, 20
local TOP, HEAD_Y, ROW_Y = -54, -80, -96
local PLAN_Y = ROW_Y - ROWS * ROW_H - 8
local STEP_LINES = 6
local COLS = {
  { key = "rank",   title = "#",         w = 30,  justify = "RIGHT" },
  { key = "item",   title = "Craft",     w = 200, justify = "LEFT" },
  { key = "chance", title = "Skill-up",  w = 100, justify = "LEFT" },
  { key = "craft",  title = "Net/craft", w = 92,  justify = "RIGHT" },
  { key = "crafts", title = "Crafts/pt", w = 100, justify = "RIGHT" },
  { key = "mats",   title = "Mats",      w = 46,  justify = "RIGHT" },
  { key = "listed", title = "Listed",    w = 60,  justify = "RIGHT" },
  { key = "recipe", title = "Recipe",    w = 160, justify = "LEFT" },
  { key = "gray",   title = "Gray at",   w = 46,  justify = "RIGHT" },
}
local COLOR_CODE = { orange = "|cffff8040", yellow = "|cffffff00", green = "|cff40c040", gray = "|cff808080" }
local COLOR_NAME = { orange = "Orange", yellow = "Yellow", green = "Green", gray = "Gray" }

-- What each column means (header tooltip).
local HELP = {
  item = "The craft's result. Hover it for the item tooltip. A grey recipe cannot be had for gold (drop or quest).",
  chance = "The colour the client shows at your skill and the chance one craft raises the skill. Orange always does; yellow and green less and less often until gray (never). A ~ means CraftRank estimated the colour changes (see the tooltip of a row).",
  craft = "What one craft earns: the sale after the 5% AH cut minus the materials at their cheapest source. Red = it costs you gold. A craft nobody buys counts as 0 income.",
  crafts = "Crafts per skill point = 1 / chance: how many crafts one skill point takes on average (1.0 = every craft counts). Fewer is better: the ranking goes orange (1.0), yellow (up to 2.0), then green, and inside each by the best net per craft, outputs that sell in volume above the others.",
  mats = "How many crafts your bags and bank can make right now.",
  listed = "How many of the result are listed on the AH in your latest CraftRank scan. The volume rule: at least Min listed (options) ranks above fewer, no data ranks between.",
  recipe = "learned, a character who knows it, or what the recipe costs (trainer, vendor, auction house) when you have not learned it. The plan never counts a recipe that gold cannot buy.",
  gray = "The skill at which the craft turns gray and stops giving skill-ups.",
}
local SORT = {
  item = function(d) return (ns.ItemName(d.itemID) or ""):lower() end,
  chance = function(d) return d.chance end,
  craft = function(d) return d.perCraft end,
  crafts = function(d) return d.crafts end,
  mats = function(d) if d.mats == nil then d.mats = ns.CraftsFromBags(d.row, 99) end return d.mats end,
  listed = function(d) return d.listed end,
  recipe = function(d) return d.learned and 0 or (d.c.learnCost or math.huge) end,
  gray = function(d) return d.c.colors.gray end,
}
local SORT_ASC = { item = true, recipe = true, crafts = true }

local panel, rowFrames, headerBtns = nil, {}, {}
local state -- the last L.Compute result
local view = {} -- state.rows in the order shown
local offset = 0
local selID -- recipe ID of the selected row
local planList, planRowData -- shopping list and pseudo row of the current plan (built on demand)

local function money(c)
  if c < 0 then return "|cffff4040" .. ns.Money(c) .. "|r" end
  return ns.Money(c)
end

local function title()
  local p = state and state.pick
  if not p then return "Leveling" end
  if state.plan then
    return ("%s %d-%d"):format(p.name, state.plan.from, state.plan.to)
  end
  return ("%s %d"):format(p.name, p.rank)
end

-- ---- Shopping list of the plan

local function planRow()
  if not (state and state.plan and (state.plan.craftSteps or #state.plan.steps) > 0) then return end
  return L.PlanRow(state.plan, "Leveling plan: " .. title())
end

local function openPlanList()
  local pr = planRow()
  if not pr then return false end
  ns.ShowPlanList(pr, ns.UI.Frame())
end

local function printPlan()
  local plan = state and state.plan
  if not plan then return false end
  local pr = planRow()
  L.PrintPlan(plan, title(), pr and ns.ShoppingList(pr, 1) or nil)
end

function ns.LevelPrint()
  if not state then state = L.Compute() end
  local plan = state.plan
  if not plan then
    ns.Print(state.pick and ("%s is already at its maximum skill."):format(state.pick.name) or "No profession detected. Type /crank professions to see what the client reports.")
    return
  end
  printPlan()
end

-- ---- Rows

local function stepOf(recipeID)
  local crafts = 0
  for _, st in ipairs(state and state.plan and state.plan.steps or {}) do
    if st.recipeID == recipeID then crafts = crafts + st.crafts end
  end
  return crafts > 0 and crafts or nil
end

local function paintSelection()
  for _, row in ipairs(rowFrames) do
    row.sel:SetShown(row.data ~= nil and selID ~= nil and row.data.recipeID == selID)
  end
end

function ns.LevelClearSelection()
  if selID == nil then return end
  selID = nil
  if panel then paintSelection() end
end

local function openRowList(d)
  selID = d.recipeID
  paintSelection()
  ns.ShowShoppingList(d.row, ns.UI.Frame(), stepOf(d.recipeID))
end

local function modifiedClick(d)
  if IsShiftKeyDown() then ns.InsertLink(d.itemID); return true end
  if IsControlKeyDown and IsControlKeyDown() then ns.DressUp(d.itemID); return true end
end

local function rowLeft(row)
  local d = row.data
  if not d then return false end
  if modifiedClick(d) then return end
  if selID == d.recipeID then
    selID = nil
    paintSelection()
    ns.HideShoppingList()
    return "off"
  end
  openRowList(d)
end

local function recipeLink(d)
  if C_Spell and C_Spell.GetSpellLink then
    local ok, link = pcall(C_Spell.GetSpellLink, d.recipeID)
    if ok and type(link) == "string" and link ~= "" then return link end
  end
end

local function rowMenu(row)
  local d = row.data
  if not d then return false end
  selID = d.recipeID
  paintSelection()
  local function build(_, root)
    root:CreateTitle(ns.ItemName(d.itemID))
    root:CreateButton("Shopping list", function() openRowList(d) end)
    local search = root:CreateButton("Search the AH", function() ns.AH.Search(d.itemID) end)
    if not ns.AH.IsOpen() then
      search:SetEnabled(false)
      search:SetTooltip(function(tt) tt:AddLine("Open the auction house first.", 1, 0.5, 0.25, true) end)
    end
    root:CreateButton("Link in chat", function() ns.InsertLink(d.itemID) end)
    if not d.learned and d.c.acq then
      local c = d.c
      local best = c.acq.best
      if best and best.kind == "trainer" and best.npcs then
        local w = ns.Training.Where(best.npcs)[1]
        local b = root:CreateButton("Pin trainer" .. (w and (": " .. (w.name or "?")) or ""), function() if w then ns.VendorDB.Pin(w, "Trainer") end end)
        if not w then b:SetEnabled(false) end
      end
      if c.quest then
        local w = ns.Training.Where(c.quest.npcs)[1]
        local b = root:CreateButton("Pin quest giver" .. (w and (": " .. (w.name or "?")) or ""), function() ns.Training.PinQuest(c.quest) end)
        if not w then b:SetEnabled(false) end
      end
    end
    local rl = root:CreateButton("Link the recipe", function()
      local link = recipeLink(d)
      if link then
        if not (ChatFrameUtil and ChatFrameUtil.InsertLink and select(2, pcall(ChatFrameUtil.InsertLink, link))) then ns.Print(link) end
      else
        ns.Print(("Recipe: %s"):format(ns.RecipeName(d.c.recipe)))
      end
    end)
    if not (C_Spell and C_Spell.GetSpellLink) then
      rl:SetEnabled(false)
      rl:SetTooltip(function(tt) tt:AddLine("This client cannot make a recipe link.", 1, 0.5, 0.25, true) end)
    end
  end
  local ok = MenuUtil and MenuUtil.CreateContextMenu and pcall(MenuUtil.CreateContextMenu, row, build)
  if ok then return false end
  openRowList(d)
end

local function recipeText(d)
  local c = d.c
  if d.learned then return "|cff40ff40learned|r" end
  if c.altKnows and not c.acq then return "|cff66ccff" .. c.altKnows .. " knows it|r" end
  if c.learnCost then
    local how = c.acq and c.acq.best and c.acq.best.kind or "?"
    return ("%s (%s)"):format(ns.Money(c.learnCost), how)
  end
  if c.factionOnly then return "|cffff6060" .. ns.FactionOnlyText(c.factionOnly) .. "|r" end -- only the other faction can learn it
  if c.quest then return "|cffffd100quest: " .. (c.quest.title or "?") .. "|r" end
  return "|cff808080drop or quest|r"
end

local function chanceText(d)
  local q = d.c.colors.quality
  return ("%s%s|r %d%%%s"):format(COLOR_CODE[d.color], COLOR_NAME[d.color], math.floor(d.chance * 100 + 0.5), q == "data" and "" or " |cff808080~|r")
end

local function fillRow(row, d, idx)
  local c = row.cells
  c.rank:SetText(idx)
  row.icon:SetTexture(C_Item.GetItemIconByID(d.itemID))
  local name = ns.ItemName(d.itemID)
  if d.row.yield ~= 1 then name = name .. " x" .. ns.FormatCount(d.row.yield) end
  c.item:SetText("|c" .. ns.ItemColor(d.itemID) .. name .. "|r")
  c.chance:SetText(chanceText(d))
  c.craft:SetText(money(d.perCraft))
  c.crafts:SetText(("%.1f"):format(d.crafts))
  if d.mats == nil then d.mats = ns.CraftsFromBags(d.row, 99) end
  c.mats:SetText(d.mats > 0 and tostring(d.mats) or "|cff808080-|r")
  local listed = d.listed
  c.listed:SetText(listed == nil and "|cff808080?|r" or tostring(listed))
  c.recipe:SetText(recipeText(d))
  c.gray:SetText(tostring(d.c.colors.gray))
end

local function render()
  if not panel then return end
  for i = 1, ROWS do
    local row = rowFrames[i]
    local d = view[i + offset]
    row.data = d
    if d then
      fillRow(row, d, i + offset)
      row:Show()
    else
      row:Hide()
    end
  end
  paintSelection()
  if #view > ROWS then
    panel.more:SetText(("%d-%d of %d: scroll for more"):format(offset + 1, math.min(#view, offset + ROWS), #view))
  else
    panel.more:SetText("")
  end
end

local function scrollTo(n)
  offset = math.max(0, math.min(n, math.max(0, #view - ROWS)))
  render()
end

-- ---- Tooltips

local function chanceLines(tt, d)
  local c = d.c.colors
  tt:AddDoubleLine("Skill-up chance", ("%s%s|r %d%%"):format(COLOR_CODE[d.color], COLOR_NAME[d.color], math.floor(d.chance * 100 + 0.5)), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine("Orange crafts always raise the skill. From yellow to gray the chance falls in a straight line from 100% to 0%: (gray - your skill) / (gray - yellow). That is a classic approximation, not the client's own number.", 0.8, 0.8, 0.8, true)
  local how = c.quality == "data" and "seen by players" or c.quality == "partial" and "partly seen by players, the rest worked out" or "estimated from the skill needed to learn it"
  tt:AddLine(("Yellow from %d, green from %d, gray from %d (%s)%s."):format(c.yellow, c.green, c.gray, how,
    c.corrected and ", corrected with the colour your profession window showed" or ""), 0.8, 0.8, 0.8, true)
end

local function pointLines(tt, d)
  local r = d.row
  tt:AddDoubleLine("Crafts per skill point", ("%.1f"):format(d.crafts), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine(("= 1 / chance = 1 / %.2f. Band %s: orange first, then yellow (chance 50%% and up), then green."):format(d.chance, d.band == 1 and "1 (orange)" or d.band == 2 and "2 (yellow)" or "3 (green)"), 0.7, 0.7, 0.7, true)
  tt:AddDoubleLine("Net per craft", money(d.perCraft), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine(("%s sold after the 5%% AH cut%s minus %s of materials."):format(ns.Money(r.net or 0), r.noSale and " (nobody buys it: counted as 0)" or "", ns.Money(r.costTotal)), 0.7, 0.7, 0.7, true)
  tt:AddDoubleLine("Gold per skill point", money(d.perPoint), 0.7, 0.7, 0.7, 0.8, 0.8, 0.8)
  tt:AddLine(("For information: net per craft / chance = %s / %.2f. The ranking does not use it unless \"Cheapest gold-wise\" is ticked."):format(ns.Money(d.perCraft), d.chance), 0.6, 0.6, 0.6, true)
end

local function listedLines(tt, d)
  tt:AddDoubleLine("Listed", d.listed == nil and "no scan data" or tostring(d.listed), 1, 0.82, 0, 1, 1, 1)
  local min = ns.db.settings.minListed or 0
  if d.listed == nil then
    tt:AddLine("Nobody knows how many are listed: scan the auction house with CraftRank. These rank between the busy and the quiet ones.", 0.8, 0.8, 0.8, true)
  elseif d.listed >= min then
    tt:AddLine(("At least Min listed (%d): ranked above the quiet ones. A plan makes at most half of what is listed."):format(min), 0.8, 0.8, 0.8, true)
  else
    tt:AddLine(("Under Min listed (%d): few buyers, ranked below the others."):format(min), 1, 0.6, 0.3, true)
  end
end

-- Where an unlearned recipe comes from: its faction note, the quest and the nearest quest giver, the nearest trainer.
local function recipeSourceLines(tt, d)
  local c = d.c
  if d.learned or not c.acq then return end
  if c.factionOnly then
    tt:AddLine(("%s: every vendor, trainer and quest giver that has it belongs to that faction, so it cannot be learned by this character. It stays at the bottom and is never planned."):format(ns.FactionOnlyText(c.factionOnly)), 1, 0.4, 0.4, true)
    return
  end
  local best = c.acq.best
  if best and best.kind == "trainer" and best.npcs then
    local w = ns.Training.Where(best.npcs)[1]
    if w then tt:AddLine(("Trainer: %s%s"):format(w.name or "?", (ns.VendorDB.Place(w, ", ") and (", " .. ns.VendorDB.Place(w, ", ")) or "")), 0.7, 0.9, 1, true) end
  end
  if c.quest then
    local w = ns.Training.Where(c.quest.npcs)[1]
    tt:AddLine("Quest: " .. ns.Training.QuestText(c.quest, w), 1, 0.82, 0, true)
    if c.quest.first then tt:AddLine(("The chain starts with %s."):format(c.quest.first), 0.7, 0.7, 0.7, true) end
    if w then tt:AddLine("Right-click: pin the quest giver.", 0.4, 1, 0.4, true) end
  end
end

local function rowTip(tt, d)
  tt:AddLine(("|c%s%s|r"):format(ns.ItemColor(d.itemID), ns.ItemName(d.itemID)))
  chanceLines(tt, d)
  pointLines(tt, d)
  listedLines(tt, d)
  tt:AddDoubleLine("Recipe", recipeText(d), 1, 0.82, 0, 1, 1, 1)
  recipeSourceLines(tt, d)
  tt:AddLine("Click: shopping list. Right-click: menu. Shift: link. Ctrl: dressing room.", 0.5, 0.5, 0.5, true)
end

local ZONES = {
  item = function(tt, d)
    tt:SetItemByID(d.itemID)
    tt:AddLine("Click: shopping list. Right-click: menu. Shift: link. Ctrl: dressing room.", 0.5, 0.5, 0.5, true)
  end,
  chance = chanceLines,
  crafts = pointLines,
  listed = listedLines,
}
local ZONE_COLS = { "item", "chance", "crafts", "listed" }

-- ---- Controls and plan box

local function setPick(id)
  ns.db.settings.levelPick = id
  ns.db.settings.levelTarget = nil
  offset = 0
  ns.HideShoppingList()
  ns.RefreshUI(true)
end

local function commitTarget(box)
  local n = tonumber(box:GetText())
  if n then
    ns.db.settings.levelTarget = math.floor(n)
    ns.RefreshUI(true)
  end
  if state and state.target then box:SetText(tostring(L.Target(state.pick) or state.target)) end
  box:ClearFocus()
end

local function updateProfessionList()
  if not (panel and panel.dropdown and panel.dropdown.SetupMenu) then return end
  local parts = {}
  for i, p in ipairs(state.professions) do parts[i] = p.id end
  local key = table.concat(parts, "\1")
  if key == panel.listKey then return end
  panel.listKey = key
  local profs = state.professions
  panel.dropdown:SetupMenu(function(_, root)
    local function selected(id) local p = L.Pick(profs); return p and p.id == id end
    for _, p in ipairs(profs) do root:CreateRadio(p.label, selected, setPick, p.id) end
  end)
end

local function sortRows()
  view = {}
  for i, d in ipairs(state.rows or {}) do view[i] = d end
  local key = ns.db.settings.levelSortKey
  local fn = key and SORT[key]
  if not fn then return end
  local desc = ns.db.settings.levelSortDesc ~= false
  local ranked = {}
  for i, d in ipairs(view) do ranked[d] = i end
  table.sort(view, function(a, b)
    local va, vb = fn(a), fn(b)
    if va == vb then return ranked[a] < ranked[b] end
    if va == nil then return false end
    if vb == nil then return true end
    if desc then return va > vb end
    return va < vb
  end)
end

local function updateHeaders()
  local key = ns.db.settings.levelSortKey
  local desc = ns.db.settings.levelSortDesc ~= false
  for k, b in pairs(headerBtns) do
    local active = key == k
    b.arrow:SetShown(active)
    b.text:SetTextColor(1, active and 1 or 0.82, active and 1 or 0)
    if active then b.arrow:SetTexCoord(0, 1, desc and 0 or 1, desc and 1 or 0) end
  end
end

local function sortBy(key)
  local s = ns.db.settings
  if s.levelSortKey == key then
    if s.levelSortDesc == (SORT_ASC[key] and true or false) then
      -- third click on the same column: back to the ranking
      s.levelSortKey, s.levelSortDesc = nil, nil
    else
      s.levelSortDesc = not (s.levelSortDesc ~= false)
    end
  else
    s.levelSortKey, s.levelSortDesc = key, not SORT_ASC[key]
  end
  offset = 0
  sortRows()
  updateHeaders()
  render()
end

local function planTip(tt)
  local plan = state and state.plan
  if not plan then return false end
  tt:AddLine("Leveling plan", 1, 1, 1)
  tt:AddLine(("From skill %d to %d, one skill point at a time: at every point the craft that needs the fewest crafts (orange, then yellow, then green; the best net per craft inside a band, a craft that loses gold only when nothing else is left in its band, none under 25% chance when a likelier one can be used). A craft takes 1 / chance tries per point; no craft is planned for more than half of what is listed. A recipe you have not learned counts its price spread over the points it can still give, and is bought first."):format(plan.from, plan.target), 0.8, 0.8, 0.8, true)
  if plan.over then tt:AddLine("Some steps make more than half of what is listed: selling that many will push the price down.", 1, 0.6, 0.3, true) end
end

-- Tooltip of a training step: what the rank needs, what it costs, who teaches it and where (the same lines as the step).
local function trainTip(tt, st)
  local info = st.info or {}
  tt:AddLine(("Train %s at skill %d"):format(st.name, st.from), 1, 0.82, 0)
  tt:AddLine(("Your skill stops at %d until you learn it. The rank raises the maximum to %d."):format(st.from, st.cap or 0), 0.8, 0.8, 0.8, true)
  if info.skill and info.skill > 0 then tt:AddDoubleLine("Skill needed", tostring(info.skill), 1, 1, 1, 1, 1, 1) end
  if info.level and info.level > 0 then
    tt:AddDoubleLine("Character level needed", tostring(info.level), 1, 1, 1, st.levelShort and 1 or 1, st.levelShort and 0.4 or 1, st.levelShort and 0.4 or 1)
    if st.levelShort then tt:AddLine("Your character is below that level now.", 1, 0.6, 0.3, true) end
  end
  tt:AddDoubleLine("Cost", info.cost and info.cost > 0 and ns.Money(info.cost) or (info.how == "quest" and "a quest" or "unknown"), 1, 1, 1, 1, 1, 1)
  local w = info.where and info.where[1]
  tt:AddLine(ns.Training.SourceText(info), 0.7, 0.9, 1, true)
  if info.where and #info.where > 1 then tt:AddLine(("%d more NPCs of your faction teach it, the nearest is shown."):format(#info.where - 1), 0.6, 0.6, 0.6, true) end
  if info.how == "book" then tt:AddLine("Buy the book from the seller, then use it to learn the rank.", 0.7, 0.7, 0.7, true) end
  if info.how == "quest" then tt:AddLine("Do the quest, then turn it in to learn the rank.", 0.7, 0.7, 0.7, true) end
  if w then tt:AddLine("Click: pin it on the map", 0.4, 1, 0.4) end
end

local function stepTip(tt, st)
  if st.train then return trainTip(tt, st) end
  tt:AddLine(("%d-%d: %s"):format(st.from, st.to, ns.RecipeName(st.c.recipe)), 1, 0.82, 0)
  local p1 = ns.SkillChance(st.c.colors, st.from)
  local p2 = ns.SkillChance(st.c.colors, math.max(st.from, st.to - 1))
  tt:AddDoubleLine("Crafts (expected)", tostring(st.crafts), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Skill-up chance", ("%d%% falling to %d%%"):format(math.floor(p1 * 100 + 0.5), math.floor(p2 * 100 + 0.5)), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Net per craft", money(st.c.perCraft), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Step total", money(st.gold), 1, 1, 1, 1, 1, 1)
  if st.c.listed then tt:AddLine(("%d listed on the AH."):format(st.c.listed), 0.7, 0.7, 0.7, true) end
  if st.over then tt:AddLine("More than half of what is listed: the price will drop as you sell.", 1, 0.6, 0.3, true) end
  if not st.c.learned then tt:AddLine(("Recipe not learned: %s."):format(recipeText({ c = st.c, learned = false })), 1, 0.6, 0.3, true) end
  tt:AddLine("Click: shopping list for this step", 0.4, 1, 0.4)
end

local function stepClick(b)
  local st = b.step
  if st and st.train then
    ns.Training.PinRank(st.info)
    return
  end
  if st then
    selID = st.recipeID
    paintSelection()
    ns.ShowShoppingList(st.c.row, ns.UI.Frame(), st.crafts)
    return
  end
  if b.more then return printPlan() end
  return false
end

local function updatePlan()
  local pl = panel.plan
  local plan = state.plan
  local pick = state.pick
  for _, b in ipairs(pl.lines) do b.step, b.more = nil, nil; b:Hide() end
  pl.list:SetEnabled(false); pl.print:SetEnabled(false)
  pl.list.reason, pl.print.reason = nil, nil
  if not pick then
    pl.title:SetText("Plan")
    pl.sum:SetText("No profession detected. Type /crank professions to see what the client reports, then press Refresh.")
    pl.list.reason = "There is no plan without a profession."
    pl.print.reason = pl.list.reason
    return
  end
  if not plan then
    pl.title:SetText(("%s is at its maximum skill (%d)"):format(pick.name, pick.rank))
    pl.sum:SetText("Nothing left to level here.")
    pl.list.reason = "Nothing to plan: the skill is at its maximum."
    pl.print.reason = pl.list.reason
    return
  end
  pl.title:SetText(("Plan: %s %d to %d"):format(pick.name, plan.from, plan.target))
  local nCraft = plan.craftSteps or #plan.steps
  if nCraft > 0 then pl.title:SetText(("Plan: %s %d to %d, about %s crafts"):format(pick.name, plan.from, plan.target, ns.FormatCount(plan.crafts))) end
  if nCraft == 0 then
    pl.sum:SetText(("No craft gives skill-ups at skill %d (all gray, no price or nothing you can learn). Press Refresh after scanning the auction house, or tick fewer filters."):format(plan.from))
    pl.list.reason = "No craft gives skill-ups at this skill."
    pl.print.reason = pl.list.reason
    return
  end
  local pr = planRow()
  planList = pr and ns.ShoppingList(pr, 1) or nil
  local lines = {}
  lines[1] = ("%s crafts in %d step%s. Crafts earn %s%s%s: expected %s."):format(ns.FormatCount(plan.crafts), nCraft, nCraft == 1 and "" or "s", money(plan.gold),
    plan.learnCost > 0 and (", recipes cost " .. ns.Money(plan.learnCost)) or "",
    (plan.trainCost or 0) > 0 and (", training costs " .. ns.Money(plan.trainCost)) or "", money(plan.net))
  if planList then lines[#lines + 1] = ("Materials to buy: %s (after what is in your bags)."):format(ns.Money(planList.buyCost)) end
  if #plan.learnNames > 0 then
    local bits = {}
    for i, l in ipairs(plan.learnNames) do
      if i > 3 then bits[#bits + 1] = ("+%d more"):format(#plan.learnNames - 3); break end
      bits[#bits + 1] = ("%s (%s)"):format(l.name, l.cost and ns.Money(l.cost) or "?")
    end
    lines[#lines + 1] = "Learn first: " .. table.concat(bits, ", ")
  end
  if not plan.reached then lines[#lines + 1] = ("|cffff9933Stops at skill %d: no craft left that gives skill-ups.|r"):format(plan.to) end
  pl.sum:SetText(table.concat(lines, "\n"))
  local shown = #plan.steps > STEP_LINES and STEP_LINES - 1 or #plan.steps
  for i = 1, STEP_LINES do
    local b = pl.lines[i]
    local st = plan.steps[i]
    if i <= shown and st then
      b.step = st
      if st.train then
        b.text:SetText("|cff66ccff" .. L.StepText(st) .. "|r" .. (st.levelShort and ("  |cffff9933(needs level %d)|r"):format(st.levelShort) or ""))
      else
        b.text:SetText(L.StepText(st) .. (st.over and "  |cffff9933(over half of what is listed)|r" or ""))
      end
      b:Show()
    elseif i == shown + 1 and #plan.steps > shown then
      b.more = true
      b.text:SetText(("|cff808080and %d more steps (click: Print to chat)|r"):format(#plan.steps - shown))
      b:Show()
    end
  end
  pl.list:SetEnabled(true)
  pl.print:SetEnabled(true)
end

-- "Log in once on Bob to read his professions" (a character's professions can only be read while it is logged in).
local function unreadText(names)
  local shown = {}
  for i = 1, math.min(3, #names) do shown[i] = names[i] end
  local who = table.concat(shown, ", ") .. (#names > 3 and (" and %d more"):format(#names - 3) or "")
  return ("Log in once on %s to read their professions."):format(who)
end

local function statusParts()
  local parts = {}
  local function add(text, titleText, body, hint, click) parts[#parts + 1] = { text = text, title = titleText, body = body, hint = hint, click = click } end
  add(("%d crafts give skill-ups"):format(#state.rows))
  local src = ns.Prices.SourceName()
  add("prices: " .. (src or "|cffff4040no prices yet|r"), "Prices", src and ("Read from " .. src .. ".") or "No price source found.", "Click: where the prices come from", ns.UI.actPrices)
  local st = state.stats
  if st and st.noprice > 0 then
    add(("%d without price"):format(st.noprice), "Without price",
      "Crafts of this profession with a material or a result nobody has a price for. They cannot be ranked.", "Click: the first 10",
      function()
        ns.Print(("%d crafts of this profession have no price. First %d:"):format(st.noprice, math.min(10, #st.nopriceIDs)))
        table.sort(st.nopriceIDs)
        for i = 1, math.min(10, #st.nopriceIDs) do
          local a = ns.recipeDB and ns.recipeDB.all[st.nopriceIDs[i]]
          ns.Print("  " .. (a and a[6] or tostring(st.nopriceIDs[i])))
        end
        ns.Print("Scan the auction house with CraftRank (its tab at the AH) to price them.")
      end)
  end
  if st and st.nodata > 0 then
    add(("%d without skill data"):format(st.nodata), "Without skill data",
      "Crafts whose learn skill and colours nobody has recorded yet. They are left out of the table and the plan.", "Click: the first 10",
      function()
        table.sort(st.nodataIDs)
        ns.Print(("%d crafts have no skill data. First %d:"):format(st.nodata, math.min(10, #st.nodataIDs)))
        for i = 1, math.min(10, #st.nodataIDs) do
          local a = ns.recipeDB and ns.recipeDB.all[st.nodataIDs[i]]
          ns.Print("  " .. (a and a[6] or tostring(st.nodataIDs[i])))
        end
        ns.Print("Open the profession window with that recipe learned: CraftRank reads the colour the client shows.")
      end)
  end
  local est = 0
  for _, d in ipairs(state.rows) do if d.c.colors.quality ~= "data" then est = est + 1 end end
  if est > 0 then
    add(("%d with estimated colours"):format(est), "Estimated colours",
      "A ~ in the Skill-up column: the skill at which the craft turns yellow, green or gray was worked out from the skill needed to learn it, not seen by players. Opening the profession window corrects it for crafts you know.",
      "Click: what that means for the plan", function()
        ns.Print(("%d of the %d crafts shown have estimated colours (marked ~)."):format(est, #state.rows))
        ns.Print("The estimate: yellow halfway from the learn skill to gray, green three quarters, gray 60 skill above the learn skill when nothing is known.")
      end)
  end
  if state.unread and #state.unread > 0 then
    add(unreadText(state.unread):gsub("%.$", ""), "Professions not read yet",
      "CraftRank can only read a character's professions while it is logged in. The recipes of these characters are in the pool, but their professions are missing from the dropdown until they log in once with this version.",
      "Click: /crank chars lists the characters", function() ns.PrintChars() end)
  end
  local ms = ns.Market.Stats()
  add(ms.last and ("market scan " .. ns.FormatAge(ns.Now() - ms.last)) or "no market scan yet", "Market scan",
    "Listed counts come from the latest CraftRank scan of the auction house.", ns.AH.IsOpen() and "Click: open CraftRank's AH tab" or "Click: when and how to scan", ns.UI.actMarket)
  return parts
end

-- ---- Building

local function header(col, x)
  local b = CreateFrame("Button", nil, panel)
  b:SetHeight(16)
  b:SetSize(col.w - 6, 16)
  b:SetPoint("TOPLEFT", panel, "TOPLEFT", x, HEAD_Y)
  local hl = b:CreateTexture(nil, "HIGHLIGHT")
  hl:SetAllPoints()
  hl:SetColorTexture(1, 1, 1, 0.08)
  local text = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  local arrow = b:CreateTexture(nil, "OVERLAY")
  arrow:SetSize(9, 9)
  if arrow.SetAtlas then pcall(arrow.SetAtlas, arrow, "auctionhouse-ui-sortarrow") end
  if col.justify == "RIGHT" then
    text:SetPoint("RIGHT", b, "RIGHT", 0, 0)
    arrow:SetPoint("RIGHT", text, "LEFT", -2, 0)
  else
    text:SetPoint("LEFT", b, "LEFT", 0, 0)
    arrow:SetPoint("LEFT", text, "RIGHT", 2, 0)
  end
  text:SetText(col.title)
  arrow:Hide()
  b.text, b.arrow = text, arrow
  ns.OnClick(b, function() sortBy(col.key); return "tab" end)
  ns.OnHover(b, function(tt)
    tt:AddLine(col.title, 1, 1, 1)
    tt:AddLine(HELP[col.key], 0.8, 0.8, 0.8, true)
    tt:AddLine("Click to sort by it, again to reverse, a third time for the ranking.", 0.4, 1, 0.4, true)
  end, "ANCHOR_TOP")
  headerBtns[col.key] = b
end

local function build()
  local frame = ns.UI.Frame()
  panel = CreateFrame("Frame", "CraftRankLevelPanel", frame)
  panel:SetAllPoints(frame)
  panel:EnableMouseWheel(true)
  ns.OnScript(panel, "OnMouseWheel", function(_, delta) scrollTo(offset - delta * 3) end)

  -- Top strip: what the tab does, then profession, skill, target
  local hint = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  hint:SetPoint("TOPLEFT", 14, -33)
  hint:SetText("Level a profession in the fewest crafts, earning the most inside that.")
  panel.hint = hint
  panel.more = panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  panel.more:SetPoint("TOPRIGHT", -130, -33)
  panel.more:SetJustifyH("RIGHT")

  local ok, dd = pcall(CreateFrame, "DropdownButton", nil, panel, "WowStyle1DropdownTemplate")
  if ok and dd and dd.SetupMenu then
    dd:SetWidth(200)
    dd:SetPoint("TOPLEFT", 14, TOP + 2)
    panel.dropdown = dd
  else
    local b = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
    b:SetSize(200, 22)
    b:SetPoint("TOPLEFT", 14, TOP + 2)
    ns.OnClick(b, function()
      local list = state and state.professions or {}
      if #list == 0 then return false end
      local cur = L.Pick(list)
      for i, p in ipairs(list) do
        if cur and p.id == cur.id then setPick((list[i + 1] or list[1]).id); return end
      end
      setPick(list[1].id)
    end)
    ns.OnHover(b, function(tt) tt:AddLine("Profession to level. Click for the next one.", 1, 1, 1, true) end, "ANCHOR_TOP")
    panel.cycle = b
  end

  panel.skill = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  panel.skill:SetPoint("TOPLEFT", 230, TOP - 5)

  local tl = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  tl:SetPoint("TOPLEFT", 370, TOP - 5)
  tl:SetText("Target skill")
  local box = CreateFrame("EditBox", nil, panel, "InputBoxTemplate")
  box:SetSize(46, 20)
  box:SetPoint("LEFT", tl, "RIGHT", 10, 0)
  box:SetAutoFocus(false)
  box:SetNumeric(true)
  box:SetMaxLetters(3)
  ns.OnScript(box, "OnEnterPressed", commitTarget)
  ns.OnScript(box, "OnEditFocusLost", commitTarget)
  ns.OnScript(box, "OnEscapePressed", function(self)
    if state and state.target then self:SetText(tostring(state.target)) end
    self:ClearFocus()
  end)
  ns.OnHover(box, function(tt)
    tt:AddLine("Target skill", 1, 1, 1)
    tt:AddLine("The plan levels up to this skill, any value up to the profession's maximum (300), also above your current maximum: then the plan adds a Train step (rank, cost and where) at that point and goes on with the recipes you can learn after it. The default is your skill + 25, not above your current maximum unless you are at it. Press Enter to apply.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_TOP")
  panel.target = box

  local cb = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
  cb:SetSize(24, 24)
  cb:SetPoint("TOPLEFT", 500, TOP + 2)
  local cl = cb:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  cl:SetPoint("LEFT", cb, "RIGHT", 2, 0)
  cl:SetText("Learned recipes only")
  ns.OnClick(cb, function(self)
    ns.db.settings.levelLearnedOnly = self:GetChecked() and true or false
    offset = 0
    ns.RefreshUI(true)
    return self:GetChecked() and "select" or "off"
  end)
  ns.OnHover(cb, function(tt)
    tt:AddLine("Learned recipes only", 1, 1, 1)
    tt:AddLine("Off: recipes you could still learn (trainer, vendor, auction house) are in the table and the plan, with their price. On: only what the character knows.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_TOP")
  panel.learnedOnly = cb

  local cg = CreateFrame("CheckButton", nil, panel, "UICheckButtonTemplate")
  cg:SetSize(24, 24)
  cg:SetPoint("TOPLEFT", 650, TOP + 2)
  local cgl = cg:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  cgl:SetPoint("LEFT", cg, "RIGHT", 2, 0)
  cgl:SetText("Cheapest gold-wise")
  ns.OnClick(cg, function(self)
    ns.db.settings.levelCheapest = self:GetChecked() and true or false
    offset = 0
    ns.RefreshUI(true)
    return self:GetChecked() and "select" or "off"
  end)
  ns.OnHover(cg, function(tt)
    tt:AddLine("Cheapest gold-wise", 1, 1, 1)
    tt:AddLine("Off (default): the fewest crafts per skill point first (orange, yellow, green), the best net per craft inside each, and the plan skips crafts under 25% chance. On: rank by gold per skill point (net per craft / chance) instead, which can pick a craft that rarely raises the skill but earns a lot.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_TOP")
  panel.cheapest = cg

  -- Headers and rows
  local x = 14
  for _, col in ipairs(COLS) do
    if col.key == "rank" then
      local h = panel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
      h:SetJustifyH("RIGHT")
      h:SetWidth(col.w - 6)
      h:SetPoint("TOPLEFT", panel, "TOPLEFT", x, HEAD_Y)
      h:SetText(col.title)
    else
      header(col, x)
    end
    col.x = x
    x = x + col.w
  end
  local W = x - 14 + 20 - 8
  for i = 1, ROWS do
    local row = CreateFrame("Button", nil, panel)
    row.craftRankOwned = true
    row:SetSize(W, ROW_H)
    row:SetPoint("TOPLEFT", panel, "TOPLEFT", 10, ROW_Y - (i - 1) * ROW_H)
    if i % 2 == 0 then
      local bg = row:CreateTexture(nil, "BACKGROUND")
      bg:SetAllPoints()
      bg:SetColorTexture(1, 1, 1, 0.03)
    end
    local sel = row:CreateTexture(nil, "BORDER")
    sel:SetAllPoints()
    sel:SetColorTexture(1, 0.82, 0, 0.18)
    sel:Hide()
    row.sel = sel
    ns.AddHighlight(row)
    row.cells = {}
    for _, col in ipairs(COLS) do
      local fs = row:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
      fs:SetJustifyH(col.justify)
      fs:SetWordWrap(false)
      local pad = col.key == "item" and 20 or 0
      fs:SetPoint("LEFT", row, "LEFT", col.x - 10 + pad, 0)
      fs:SetWidth(col.w - 6 - pad)
      row.cells[col.key] = fs
      if col.key == "item" then
        row.icon = row:CreateTexture(nil, "ARTWORK")
        row.icon:SetSize(16, 16)
        row.icon:SetPoint("LEFT", row, "LEFT", col.x - 10, 0)
      end
    end
    ns.OnHover(row, function(tt, self) if not self.data then return false end rowTip(tt, self.data) end, "ANCHOR_RIGHT")
    ns.OnClick(row, function(self) return rowLeft(self) end, function(self) return rowMenu(self) end, "level row")
    row.zones = {}
    for _, key in ipairs(ZONE_COLS) do
      local col
      for _, c in ipairs(COLS) do if c.key == key then col = c end end
      local z = CreateFrame("Button", nil, row)
      z:SetHeight(ROW_H)
      z:SetPoint("LEFT", row, "LEFT", col.x - 10, 0)
      z:SetWidth(col.w - 6)
      ns.OnClick(z, function() return rowLeft(row) end, function() return rowMenu(row) end, "level zone")
      ns.OnHover(z, function(tt)
        local d = row.data
        if not d then return false end
        ZONES[key](tt, d)
      end, "ANCHOR_RIGHT", row)
      row.zones[key] = z
    end
    rowFrames[i] = row
  end

  panel.empty = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  panel.empty:SetPoint("TOPLEFT", 40, ROW_Y - 20)
  panel.empty:SetWidth(W - 60)
  panel.empty:SetJustifyH("LEFT")
  panel.empty:SetJustifyV("TOP")

  -- Plan box
  local pl = { lines = {} }
  local line = panel:CreateTexture(nil, "ARTWORK")
  line:SetPoint("TOPLEFT", 14, PLAN_Y + 4)
  line:SetSize(W - 8, 1)
  line:SetColorTexture(0.5, 0.45, 0.25, 0.6)
  pl.title = panel:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  pl.title:SetPoint("TOPLEFT", 14, PLAN_Y - 4)
  pl.sum = panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  pl.sum:SetPoint("TOPLEFT", 14, PLAN_Y - 22)
  pl.sum:SetWidth(W - 150)
  pl.sum:SetJustifyH("LEFT")
  pl.sum:SetJustifyV("TOP")
  for i = 1, STEP_LINES do
    local b = CreateFrame("Button", nil, panel)
    b:SetHeight(14)
    b:SetPoint("TOPLEFT", panel, "TOPLEFT", 14, PLAN_Y - 70 - (i - 1) * 14)
    b:SetWidth(W - 150)
    ns.AddHighlight(b, ns.HOVER_STATUS)
    b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.text:SetPoint("LEFT", b, "LEFT", 4, 0)
    b.text:SetJustifyH("LEFT")
    ns.OnClick(b, function(self) return stepClick(self) end, nil, "plan step")
    ns.OnHover(b, function(tt, self)
      if self.step then stepTip(tt, self.step)
      elseif self.more then tt:AddLine("Prints the whole plan to chat: a summary, the steps and the recipes to learn.", 1, 1, 1, true)
      else return false end
    end, "ANCHOR_RIGHT")
    b:Hide()
    pl.lines[i] = b
  end
  local function planButton(text, x, fn, tip)
    local b = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
    b:SetSize(120, 22)
    b:SetPoint("TOPRIGHT", panel, "TOPRIGHT", -18, PLAN_Y - x)
    b:SetText(text)
    ns.OnClick(b, fn, nil, text)
    ns.OnHover(b, function(tt)
      tt:AddLine(text, 1, 1, 1)
      if b.reason then tt:AddLine(b.reason, 1, 0.5, 0.25, true) else tt:AddLine(tip, 0.8, 0.8, 0.8, true) end
    end, "ANCHOR_LEFT")
    return b
  end
  pl.list = planButton("Shopping list", 30, function() return openPlanList() end,
    "Opens one shopping list for the whole plan: every material merged, every recipe to learn first.")
  pl.print = planButton("Print to chat", 58, function() return printPlan() end,
    "Prints the plan to chat: at most six lines, with the steps and the recipes to learn.")
  panel.plan = pl
  local pz = CreateFrame("Frame", nil, panel)
  pz:EnableMouse(true)
  pz:SetPoint("TOPLEFT", panel, "TOPLEFT", 14, PLAN_Y - 2)
  pz:SetSize(W - 150, 18)
  ns.OnHover(pz, function(tt) return planTip(tt) end, "ANCHOR_RIGHT")
  pl.zone = pz
end

-- ---- Entry points (UI.lua calls these)

function ns.LevelHide()
  if panel then panel:Hide() end
end

function ns.LevelRefresh()
  local frame = ns.UI.Frame()
  if not frame then return end
  if not panel then build() end
  panel:Show()
  ns.UI.SyncTabs(3)
  state = L.Compute()
  local p = state.pick
  if panel.dropdown then updateProfessionList() end
  if panel.cycle then panel.cycle:SetText(p and p.label or "No profession") end
  panel.learnedOnly:SetChecked(state.learnedOnly and true or false)
  panel.cheapest:SetChecked(ns.db.settings.levelCheapest and true or false)
  panel.hint:SetText("Level a profession in the fewest crafts, earning the most inside that.")
  if p then
    panel.skill:SetText(("Skill %d / %d"):format(p.rank, p.max))
    if p.max > 0 and p.rank >= p.max and p.rank < L.AbsMax(p) then
      panel.hint:SetText(("Skill is at its current maximum (%d): the plan starts with training the next rank."):format(p.max))
    end
    if not panel.target:HasFocus() then panel.target:SetText(tostring(state.target or "")) end
  else
    panel.skill:SetText("")
    if not panel.target:HasFocus() then panel.target:SetText("") end
  end
  sortRows()
  updateHeaders()
  offset = math.max(0, math.min(offset, math.max(0, #view - ROWS)))
  if #view == 0 then
    if not p then
      local text = ("No profession detected for %s. Press Refresh, or open a profession window once. If it stays empty, type /crank professions: it prints what the client reports about your professions."):format(ns.CharKey())
      if state.unread and #state.unread > 0 then text = text .. "\n" .. unreadText(state.unread) end
      panel.empty:SetText(text)
    elseif state.plan == nil then
      panel.empty:SetText(("%s is at its maximum skill (%d): nothing left to level."):format(p.name, p.rank))
    else
      panel.empty:SetText(("No craft of %s gives skill-ups at skill %d that CraftRank can price. Scan the auction house (its CraftRank tab), tick off Learned recipes only, or open the profession window so it can read the recipes."):format(p.name, p.rank))
    end
    panel.empty:Show()
  else
    panel.empty:Hide()
  end
  render()
  updatePlan()
  ns.UI.SetStatus(statusParts())
end
