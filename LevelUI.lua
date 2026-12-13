local _, ns = ...

-- The Leveling tab: the panel, the List view (crafts that still raise a profession skill, fewest crafts per skill point first, and a plan to
-- a target skill) and the herbs and ores view. The route map (the default view) is LevelRoute.lua. The arithmetic is in Leveling.lua.
-- Everything here follows the same interaction rules as the other tabs (Interact.lua): hover highlight, tooltip, a click that shows
-- something.

local L = ns.Leveling
local ROWS, ROW_H = 10, 20
local TOP, HEAD_Y, ROW_Y = -40, -66, -82
local PLAN_Y = ROW_Y - ROWS * ROW_H - 20
local STEP_LINES = 6
-- Columns: what decides which craft to level with. Mats and Recipe are in the shopping list, Crafts/pt is 1 / Skill-up
-- (the Skill-up tooltip says it), so the freed width goes to the Craft column.
local COLS = {
  { key = "rank",   title = "#",         w = 30,  justify = "RIGHT" },
  { key = "item",   title = "Craft",     w = 404, justify = "LEFT" },
  { key = "chance", title = "Skill-up",  w = 130, justify = "LEFT" },
  { key = "craft",  title = "Net/craft", w = 110, justify = "RIGHT" },
  { key = "listed", title = "Listed",    w = 80,  justify = "RIGHT" },
  { key = "gray",   title = "Gray at",   w = 80,  justify = "RIGHT" },
}
local COLOR_CODE = { orange = "|cffff8040", yellow = "|cffffff00", green = "|cff40c040", gray = "|cff808080" }
local COLOR_NAME = { orange = "Orange", yellow = "Yellow", green = "Green", gray = "Gray" }
local LINK = "|cff66ccff" -- the colour of a clickable line of text (plan steps)
local RED, ORANGE, GOLD = "|cffff4040", "|cffff9933", "|cffffd100"

-- What each column means (header tooltip).
local HELP = {
  item = "What the craft makes. A greyed icon: you have not learned the recipe.",
  chance = "Colour at your skill and the chance one craft raises it. ~ = estimated colours.",
  craft = "Sale after the AH cut minus materials, per craft. Red = it loses gold.",
  listed = "Listed on the AH in your latest CraftRank scan.",
  gray = "The skill at which the craft stops giving skill-ups.",
}
local SORT = {
  item = function(d) return (ns.ItemName(d.itemID) or ""):lower() end,
  chance = function(d) return d.chance end,
  craft = function(d) return d.perCraft end,
  listed = function(d) return d.listed end,
  gray = function(d) return d.c.colors.gray end,
}
local SORT_ASC = { item = true }
-- Herbs and ores (Gathering.lua): the same columns, other meaning. craft = AH price, gray = skill the node needs.
local GCOLS = {
  item = { "Herb", "Ore" }, chance = { "Skill-up", "Skill-up" }, craft = { "AH price", "AH price" }, listed = { "Listed", "Listed" },
  gray = { "Needs", "Needs" },
}
local GHELP = {
  item = "What the node gives. Ranked by AH price.",
  chance = "Colour at your skill and the chance one node raises it (an approximation of the client's rule).",
  craft = "What one sells for on the AH (your price source).",
  listed = "Listed on the AH in your latest CraftRank scan.",
  gray = "The skill the node needs. It stops giving skill-ups 100 skill above that.",
}
local GSORT = {
  item = function(d) return (ns.ItemName(d.itemID) or ""):lower() end,
  chance = function(d) return d.chance end,
  craft = function(d) return d.price end,
  listed = function(d) return d.listed end,
  gray = function(d) return d.needs end,
}

local panel, rowFrames, headerBtns = nil, {}, {}
local listParts = {} -- everything of the List view (hidden while the route map shows)
local function listPart(o) listParts[#listParts + 1] = o; return o end
local routeShown = false
local state -- the last L.Compute result
local function sorters() return state and state.gather and GSORT or SORT end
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
    return ("%s %d-%d"):format(p.name, state.plan.from, state.plan.to) .. (state.view == "mine" and " (my route)" or "")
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
  if state.gather then return ns.Gathering.PrintPlan(state.pick, plan) end
  local pr = planRow()
  L.PrintPlan(plan, title(), pr and ns.ShoppingList(pr, 1) or nil)
end

-- The counts of the last Leveling computation (nil before the tab was used): /crank debug prints the "no skill data" ones.
function ns.LevelStats() return state and state.stats end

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
  if d.gather then return ns.Gathering.Go(d.e) end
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

-- Herbs and ores: pin the nearest spot or one of the best zones, put the name in the AH search box, link the item.
local function gatherMenu(row)
  local d = row.data
  local G = ns.Gathering
  local function build(_, root)
    root:CreateTitle(ns.ItemName(d.itemID))
    local near = G.Nearest(d.e)
    local pin = root:CreateButton("Pin the nearest spot" .. (near and near.zone and (": " .. near.zone) or ""), function() G.Pin(d.e) end)
    if not near then
      pin:SetEnabled(false)
      pin:SetTooltip(function(tt) tt:AddLine("No place known for this one.", 1, 0.5, 0.25, true) end)
    end
    for _, z in ipairs(G.Zones(d.e, 3)) do
      root:CreateButton(("Pin %s (%d%%)"):format(z.zone or "?", math.floor(z.share * 100 + 0.5)), function()
        ns.VendorDB.Pin({ name = ns.ItemName(d.itemID), zone = z.zone, map = z.map, x = z.x, y = z.y }, d.e.line == 186 and "ore" or "herb")
      end)
    end
    local search = root:CreateButton("Put in AH search box", function() ns.AH.Fill(d.itemID) end)
    if not ns.AH.IsOpen() then
      search:SetEnabled(false)
      search:SetTooltip(function(tt) tt:AddLine("Open the auction house first.", 1, 0.5, 0.25, true) end)
    end
    root:CreateButton("Link in chat", function() ns.InsertLink(d.itemID) end)
  end
  local ok = MenuUtil and MenuUtil.CreateContextMenu and pcall(MenuUtil.CreateContextMenu, row, build)
  if ok then return false end
  return ns.Gathering.Go(d.e)
end

-- Where an unlearned recipe comes from: pin the trainer, quest giver or named drop, the Wowhead link where the data has no source at all.
local function sourceMenu(root, c, itemID, learned)
  if learned or not c.acq then return end
  local best = c.acq.best
  if best and best.kind == "trainer" and best.npcs then
    local w = ns.Training.Where(best.npcs)[1]
    local b = root:CreateButton("Pin trainer" .. (w and (": " .. (w.name or "?")) or ""), function() if w then ns.VendorDB.Pin(w, "Trainer") end end)
    if not w then b:SetEnabled(false); b:SetTooltip(function(tt) tt:AddLine("No place known for this trainer.", 1, 0.5, 0.25, true) end) end
  end
  if c.quest then
    local w = ns.Training.Where(c.quest.npcs)[1]
    local b = root:CreateButton("Pin quest giver" .. (w and (": " .. (w.name or "?")) or ""), function() ns.Training.PinQuest(c.quest) end)
    if not w then b:SetEnabled(false); b:SetTooltip(function(tt) tt:AddLine("No place known for this quest giver.", 1, 0.5, 0.25, true) end) end
  end
  local drop = c.acq.drop
  if drop and drop.class == "named" then
    local src = ns.Drops.PinSource(drop)
    local b = root:CreateButton("Pin drop" .. (src and (": " .. (src.name or "?")) or ""), function() ns.Drops.Pin(drop, "Drop: " .. ns.ItemName(itemID)) end)
    if not src then
      b:SetEnabled(false)
      local first = drop.sources[1]
      b:SetTooltip(function(tt)
        tt:AddLine(first and first.dungeon and ("The entrance of %s is not known."):format(first.dungeon) or "No place known for this drop.", 1, 0.5, 0.25, true)
      end)
    end
  end
  local item = c.acq.itemID
  if item and not (best or c.quest or c.acq.trainer or (drop and drop.class == "named")) then -- nothing in the data: the item's page
    root:CreateButton("Wowhead link", function() ns.ShowURL("Wowhead Classic", ns.WowheadURL(item)) end)
  end
end

local function rowMenu(row)
  local d = row.data
  if not d then return false end
  if d.gather then return gatherMenu(row) end
  selID = d.recipeID
  paintSelection()
  local function build(_, root)
    root:CreateTitle(ns.ItemName(d.itemID))
    root:CreateButton("Shopping list", function() openRowList(d) end)
    local search = root:CreateButton("Put in AH search box", function() ns.AH.Fill(d.itemID) end)
    if not ns.AH.IsOpen() then
      search:SetEnabled(false)
      search:SetTooltip(function(tt) tt:AddLine("Open the auction house first.", 1, 0.5, 0.25, true) end)
    end
    root:CreateButton("Link in chat", function() ns.InsertLink(d.itemID) end)
    local pick = state and state.pick
    if pick then
      local name = ns.RecipeName(d.c.recipe)
      if d.excl then
        root:CreateButton("Use " .. name .. " again", function() L.Exclude(pick, d.recipeID, false); ns.LevelPathChanged() end)
      else
        root:CreateButton("Never use " .. name, function() L.Exclude(pick, d.recipeID, true); ns.LevelPathChanged() end)
      end
    end
    sourceMenu(root, d.c, d.itemID, d.learned)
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

-- The recipe in a few words (plan step tooltips): learned, an alt, the price and how, a quest, a drop.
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
  if c.acq and c.acq.drop then return "|cffffd100" .. (ns.Drops.Text(c.acq.drop) or "drop") .. "|r" end
  return "|cff808080no source known|r"
end

local function chanceText(d)
  local q = d.c.colors.quality
  return ("%s%s|r %d%%%s"):format(COLOR_CODE[d.color], COLOR_NAME[d.color], math.floor(d.chance * 100 + 0.5), q == "data" and "" or " |cff808080~|r")
end

local function fillGatherRow(row, d, idx)
  local c = row.cells
  c.rank:SetText(idx)
  row.icon:SetTexture(C_Item.GetItemIconByID(d.itemID))
  if row.icon.SetDesaturated then row.icon:SetDesaturated(false) end
  c.item:SetText("|c" .. ns.ItemColor(d.itemID) .. ns.ItemName(d.itemID) .. "|r")
  c.chance:SetText(("%s%s|r %d%%"):format(COLOR_CODE[d.color], COLOR_NAME[d.color], math.floor(d.chance * 100 + 0.5)))
  c.craft:SetText(d.price and ns.Money(d.price) or "|cff808080?|r")
  c.listed:SetText(d.listed == nil and "|cff808080?|r" or tostring(d.listed))
  c.gray:SetText(tostring(d.needs))
end

local function fillRow(row, d, idx)
  if d.gather then return fillGatherRow(row, d, idx) end
  local c = row.cells
  c.rank:SetText(idx)
  row.icon:SetTexture(C_Item.GetItemIconByID(d.itemID))
  if row.icon.SetDesaturated then row.icon:SetDesaturated(not d.learned) end -- a grey icon: the recipe is not learned yet
  local name = ns.ItemName(d.itemID)
  if d.row.yield ~= 1 then name = name .. " x" .. ns.FormatCount(d.row.yield) end
  local mark = ""
  if d.excl then mark = "  |cff808080never used|r"
  elseif d.pricey then mark = "  " .. ORANGE .. "pricey|r" end
  c.item:SetText("|c" .. ns.ItemColor(d.itemID) .. name .. "|r" .. mark)
  c.chance:SetText(chanceText(d))
  c.craft:SetText(money(d.perCraft))
  local listed = d.listed
  c.listed:SetText(listed == nil and "|cff808080?|r" or tostring(listed))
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
    panel.more:SetText(("%d-%d of %d"):format(offset + 1, math.min(#view, offset + ROWS), #view))
  else
    panel.more:SetText("")
  end
end

local function scrollTo(n)
  offset = math.max(0, math.min(n, math.max(0, #view - ROWS)))
  render()
end

-- ---- Tooltips

local GREEN = { 0.4, 1, 0.4 }

-- What a click on a row does (a row, its cells and the plan steps all say it the same way).
local function clickLines(tt)
  tt:AddLine("Click: shopping list", GREEN[1], GREEN[2], GREEN[3])
  tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
end

local function chanceLines(tt, d)
  local c = d.c.colors
  tt:AddDoubleLine("Skill-up", ("%s%s|r %d%%"):format(COLOR_CODE[d.color], COLOR_NAME[d.color], math.floor(d.chance * 100 + 0.5)), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine(("Yellow from %d, green from %d, gray from %d%s"):format(c.yellow, c.green, c.gray, c.quality == "data" and "" or " (estimated)"), 0.8, 0.8, 0.8)
  tt:AddLine("Chance: 100% up to yellow, then falling to 0% at gray.", 0.6, 0.6, 0.6)
  tt:AddDoubleLine("Crafts per skill point", ("%.1f"):format(d.crafts), 1, 0.82, 0, 1, 1, 1)
end

local function netLines(tt, d)
  local r = d.row
  tt:AddDoubleLine("Net per craft", money(d.perCraft), 1, 0.82, 0, 1, 1, 1)
  tt:AddLine(("Sale %s%s, materials %s"):format(ns.Money(r.net or 0), r.noSale and " (nobody buys it: counted as 0)" or "", ns.Money(r.costTotal)), 0.7, 0.7, 0.7, true)
end

local function listedLines(tt, d)
  tt:AddDoubleLine("Listed", d.listed == nil and "no scan data" or tostring(d.listed), 1, 0.82, 0, 1, 1, 1)
  local min = ns.db.settings.minListed or 0
  if d.listed ~= nil and d.listed < min then
    tt:AddLine(("Under Min listed (%d): ranked below the others."):format(min), 1, 0.6, 0.3, true)
  end
end

-- Where an unlearned recipe comes from: its price and how, the quest, the drops (see ns.AddAcquireLines).
local function recipeSourceLines(tt, d)
  if d.learned or not d.c.acq then return end
  ns.AddAcquireLines(tt, d.c.acq, d.perCraft)
end

-- Why a reagent is scarce, in a few words.
local function scarceText(sp)
  local name = ns.ItemName(sp.itemID) or "a reagent"
  if sp.why == "cooldown" then
    return ("%s: only a craft with a long cooldown makes it%s"):format(name, sp.listed and sp.listed >= 0 and (", " .. sp.listed .. " listed") or "")
  end
  return ("%s: only %d listed"):format(name, sp.listed or 0)
end

-- One tooltip line for pricey, scarce reagents and excluded recipes (rows, zones, plan steps).
local function priceyLines(tt, c, pricey, excl)
  if excl then tt:AddLine("Never used in the plan. Right-click: use it again.", 0.6, 0.6, 0.6, true) end
  for _, sp in ipairs(c.scarce or {}) do tt:AddLine("Scarce: " .. scarceText(sp), 1, 0.6, 0.3, true) end
  if pricey then
    local b = state and state.budget
    tt:AddLine(b and ("Pricey: materials over your budget (%s per craft). Used last."):format(ns.Money(b))
      or "Pricey: materials cost over 4x the cheapest craft per skill point. Used last.", 1, 0.6, 0.3, true)
  end
end

-- ---- Herbs and ores: tooltips (what a click does depends on whether a hotspot is known)

local function gatherClickLines(tt, d)
  local near = ns.Gathering.Nearest(d.e)
  if near then
    local place = ns.VendorDB.Place(near, ", ")
    tt:AddLine("Click: pin the nearest spot" .. (place and (" (" .. place .. ")") or ""), GREEN[1], GREEN[2], GREEN[3])
  else
    tt:AddLine(ns.AH.IsOpen() and "Click: put the name in the AH search box" or "Click: put the name in the AH search box (open it first)", GREEN[1], GREEN[2], GREEN[3])
  end
  tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
end

local function gatherZoneLines(tt, d)
  local zones, total = ns.Gathering.Zones(d.e, 3)
  if #zones == 0 then
    tt:AddLine("No place known for this one.", 0.8, 0.8, 0.8, true)
    return
  end
  tt:AddLine("Most common in", 1, 0.82, 0)
  for _, z in ipairs(zones) do
    tt:AddDoubleLine("  " .. (z.zone or "?"), ("%d%%"):format(math.floor(z.share * 100 + 0.5)), 1, 1, 1, 0.8, 0.8, 0.8)
  end
end

local function gatherChanceLines(tt, d)
  tt:AddDoubleLine("Skill-up", ("%s%s|r %d%%"):format(COLOR_CODE[d.color], COLOR_NAME[d.color], math.floor(d.chance * 100 + 0.5)), 1, 0.82, 0, 1, 1, 1)
  local G = ns.Gathering
  tt:AddLine(("Needs skill %d. Yellow from %d, green from %d, gray from %d."):format(d.needs, d.needs + G.YELLOW_AT, d.needs + G.GREEN_AT, d.needs + G.GRAY_AT), 0.8, 0.8, 0.8, true)
  tt:AddLine("Orange 100%, yellow 75%, green 25%, gray 0%: the usual rule, not the client's own number.", 0.6, 0.6, 0.6, true)
end

local function gatherPriceLines(tt, d)
  tt:AddDoubleLine("AH price", d.price and ns.Money(d.price) or "no price", 1, 0.82, 0, 1, 1, 1)
  local src = ns.Prices.SourceText(d.itemID)
  if src then tt:AddLine(src, 0.7, 0.7, 0.7, true) end
end

local function gatherRowTip(tt, d)
  tt:AddLine(("|c%s%s|r"):format(ns.ItemColor(d.itemID), ns.ItemName(d.itemID)))
  gatherChanceLines(tt, d)
  gatherPriceLines(tt, d)
  tt:AddDoubleLine("Listed", d.listed == nil and "no scan data" or tostring(d.listed), 1, 0.82, 0, 1, 1, 1)
  gatherZoneLines(tt, d)
  gatherClickLines(tt, d)
end

local GZONES = {
  item = function(tt, d) tt:SetItemByID(d.itemID); gatherZoneLines(tt, d); gatherClickLines(tt, d) end,
  chance = function(tt, d) gatherChanceLines(tt, d); gatherClickLines(tt, d) end,
  craft = function(tt, d) gatherPriceLines(tt, d); gatherClickLines(tt, d) end,
  listed = function(tt, d) listedLines(tt, d); gatherClickLines(tt, d) end,
}

local function rowTip(tt, d)
  if d.gather then return gatherRowTip(tt, d) end
  tt:AddLine(("|c%s%s|r"):format(ns.ItemColor(d.itemID), ns.ItemName(d.itemID)))
  tt:AddDoubleLine("Skill-up", chanceText(d), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Net per craft", money(d.perCraft), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Listed", d.listed == nil and "no scan data" or tostring(d.listed), 1, 0.82, 0, 1, 1, 1)
  recipeSourceLines(tt, d)
  priceyLines(tt, d.c, d.pricey, d.excl)
  clickLines(tt)
end

local ZONES = {
  item = function(tt, d)
    tt:SetItemByID(d.itemID)
    recipeSourceLines(tt, d)
    clickLines(tt)
  end,
  chance = function(tt, d) chanceLines(tt, d); clickLines(tt) end,
  craft = function(tt, d) netLines(tt, d); priceyLines(tt, d.c, d.pricey, d.excl); clickLines(tt) end,
  listed = function(tt, d) listedLines(tt, d); clickLines(tt) end,
}
local ZONE_COLS = { "item", "chance", "craft", "listed" }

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
  local fn = key and sorters()[key]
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
  tt:AddLine(("Plan: skill %d to %d"):format(plan.from, plan.target), 1, 1, 1)
  tt:AddLine("The route that costs the least in materials over all skill points. An unlearned recipe counts its price once.", 0.8, 0.8, 0.8, true)
  if plan.over then tt:AddLine("Some steps make more than half of what is listed: the price will drop.", 1, 0.6, 0.3, true) end
end

-- Tooltip of a training step: the rank, what it costs and needs, who teaches it.
local function trainTip(tt, st)
  local info = st.info or {}
  tt:AddLine(("Train %s at skill %d"):format(st.name, st.from), 1, 0.82, 0)
  tt:AddDoubleLine("Cost", info.cost and info.cost > 0 and ns.Money(info.cost) or (info.how == "quest" and "a quest" or "unknown"), 1, 1, 1, 1, 1, 1)
  local needs = {}
  if info.skill and info.skill > 0 then needs[#needs + 1] = ("skill %d"):format(info.skill) end
  if info.level and info.level > 0 then needs[#needs + 1] = ("level %d"):format(info.level) end
  if #needs > 0 then tt:AddDoubleLine("Needs", table.concat(needs, ", "), 1, 1, 1, 1, st.levelShort and 0.4 or 1, st.levelShort and 0.4 or 1) end
  if st.levelShort then tt:AddLine("Your character is below that level now.", 1, 0.6, 0.3, true) end
  tt:AddLine(ns.Training.SourceText(info), 0.7, 0.9, 1, true)
  if info.where and info.where[1] then tt:AddLine("Click: pin it", GREEN[1], GREEN[2], GREEN[3]) end
end

local function gatherStepTip(tt, st)
  local d = { e = st.e, itemID = st.itemID }
  tt:AddLine(("|c%s%s|r"):format(ns.ItemColor(st.itemID), ns.ItemName(st.itemID)), 1, 1, 1)
  tt:AddDoubleLine("Skill", ("%d to %d"):format(st.from, st.to), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Nodes", ("about %d"):format(math.ceil(st.nodes - 0.001)), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Skill-up", ("%s%s|r %d%%"):format(COLOR_CODE[st.color], COLOR_NAME[st.color], math.floor(st.chance * 100 + 0.5)), 1, 0.82, 0, 1, 1, 1)
  gatherZoneLines(tt, d)
  gatherClickLines(tt, d)
end

local function stepTip(tt, st)
  if st.e then return gatherStepTip(tt, st) end
  if st.train then return trainTip(tt, st) end
  tt:AddLine(("%d-%d: %s"):format(st.from, st.to, ns.RecipeName(st.c.recipe)), 1, 0.82, 0)
  if st.chosen then tt:AddLine("Your pick for this range.", 1, 0.82, 0, true) end
  local p1 = ns.SkillChance(st.c.colors, st.from)
  local p2 = ns.SkillChance(st.c.colors, math.max(st.from, st.to - 1))
  tt:AddDoubleLine("Crafts", tostring(st.crafts), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Skill-up", ("%d%% to %d%%"):format(math.floor(p1 * 100 + 0.5), math.floor(p2 * 100 + 0.5)), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Net per craft", money(st.c.perCraft), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Step total", money(st.gold), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Materials", ns.Money(st.cost or 0), 1, 1, 1, 1, st.pricey and 0.25 or 1, st.pricey and 0.25 or 1)
  if st.over == "supply" then
    local it = st.c.supplyItem
    tt:AddLine(("Not enough %s listed for this many crafts."):format(it and ns.ItemName(it) or "of a reagent"), 1, 0.6, 0.3, true)
  elseif st.over then tt:AddLine("More than half of what is listed: the price will drop.", 1, 0.6, 0.3, true) end
  priceyLines(tt, st.c, st.pricey, false)
  if not st.c.learned then tt:AddLine(("Recipe: %s"):format(recipeText({ c = st.c, learned = false })), 1, 0.6, 0.3, true) end
  tt:AddLine("Click: shopping list for this step", GREEN[1], GREEN[2], GREEN[3])
  tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
end

-- ---- The right-click menu of a bar (the map) or a step: the leg and the recipe

-- The shopping list of one step.
local function openLegList(st)
  if not (state and state.plan and st and st.c and not st.train) then return false end
  local row = L.LegRow(state.plan, st, ("Leveling plan: %s %d-%d, %s"):format(state.pick.name, st.from, st.to, ns.RecipeName(st.c.recipe)))
  if not row then return false end
  ns.ShowPlanList(row, ns.UI.Frame())
end

local function stepAt(c, x)
  for _, st in ipairs(state and state.plan and L.Merged(state.plan) or {}) do
    if st.c == c and x >= st.from and x < st.to then return st end
  end
end

local function legAt(c, x)
  for _, leg in ipairs(state and state.legs or {}) do
    if leg.recipe == c.recipeID and x >= leg.from and x < leg.to then return leg end
  end
end

-- `c` = the candidate (recipe), `x` = the skill point the click was on (nil: none), `owner` = the frame the menu opens at.
local function legMenu(owner, c, x)
  local pick = state and state.pick
  if not (pick and c) then return false end
  local name = ns.RecipeName(c.recipe)
  local st = x and stepAt(c, x)
  local leg = x and legAt(c, x)
  local excl = state.excluded and state.excluded[c.recipeID]
  local function build(_, root)
    root:CreateTitle(st and ("%d-%d: %s"):format(st.from, st.to, name) or name)
    if leg then
      root:CreateButton(("Remove this leg (%d-%d)"):format(leg.from, leg.to), function() L.DropLeg(pick, leg.from); ns.LevelPathChanged() end)
    end
    if st then
      root:CreateButton("Shopping list for this leg", function() openLegList(st) end)
    end
    if excl then
      root:CreateButton("Use " .. name .. " again", function() L.Exclude(pick, c.recipeID, false); ns.LevelPathChanged() end)
    else
      root:CreateButton("Never use " .. name, function() L.Exclude(pick, c.recipeID, true); ns.LevelPathChanged() end)
    end
    sourceMenu(root, c, c.itemID, c.learned)
  end
  local ok = MenuUtil and MenuUtil.CreateContextMenu and pcall(MenuUtil.CreateContextMenu, owner, build)
  return false
end

local function stepMenu(b)
  local st = b.step
  if not (st and st.c and not st.train and not st.e and state and state.pick and state.plan) then return false end
  return legMenu(b, st.c, st.from)
end

local function stepClick(b)
  local st = b.step
  if st and st.e then return ns.Gathering.Go(st.e) end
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

local function stepRight(b)
  if b.step and b.step.c and not b.step.train and not b.step.e then return stepMenu(b) end
  return false
end

-- A plan line: the range, crafts, net and materials (red when pricey), your pick, warnings.
local function stepLine(st)
  if st.train then
    return LINK .. L.StepText(st) .. (st.levelShort and ("  " .. ORANGE .. "(needs level %d)|r"):format(st.levelShort) or "") .. "|r"
  end
  local mats = ns.Money(st.cost or 0)
  local text = LINK .. L.StepText(st, true) .. ", " .. (st.pricey and (RED .. "mats " .. mats .. "|r" .. LINK) or ("mats " .. mats))
  if st.chosen then text = text .. "  " .. GOLD .. "(your pick)|r" end
  if st.over then text = text .. "  " .. ORANGE .. (st.over == "supply" and "(reagent scarce)" or "(over half of what is listed)") .. "|r" end
  return text .. "|r"
end

-- The plan box: crafts, what they earn (recipes and training included) and the training, then the steps.
local function updatePlan()
  local pl = panel.plan
  local plan = state.plan
  local pick = state.pick
  for _, b in ipairs(pl.lines) do b.step, b.more = nil, nil; b:Hide() end
  pl.list:SetEnabled(false); pl.print:SetEnabled(false)
  pl.list.reason, pl.print.reason = nil, nil
  local hasPath = pick and not state.gather and L.HasPicks(pick)
  pl.reset:SetShown(hasPath and true or false) -- only once there is a leg of your own to go back from
  pl.sum:SetText("")
  if state.gather and pick then
    -- herbs and ores: the route by skill, no shopping list (nothing to buy)
    pl.list.reason = "Nothing to buy: you pick these yourself."
    if not plan then
      pl.title:SetText(("%s is at its maximum (%d)"):format(pick.name, pick.rank))
      pl.print.reason = "Nothing to plan: the skill is at its maximum."
      return
    end
    pl.title:SetText(("Plan: %s %d to %d"):format(pick.name, plan.from, plan.target))
    if #plan.steps == 0 then
      pl.sum:SetText(("Nothing to pick gives skill-ups at skill %d."):format(plan.from))
      pl.print.reason = "Nothing gives skill-ups at this skill."
      return
    end
    local text = ("about %s nodes"):format(ns.FormatCount(math.ceil(plan.nodes - 0.001)))
    if plan.valued > 0 then text = text .. ("   they sell for about %s"):format(ns.Money(math.floor(plan.value))) end
    if not plan.reached then text = text .. ("\n|cffff9933Stops at %d: nothing gives skill-ups from there.|r"):format(plan.to) end
    pl.sum:SetText(text)
    local shown = #plan.steps > STEP_LINES and STEP_LINES - 1 or #plan.steps
    for i = 1, STEP_LINES do
      local b = pl.lines[i]
      local st = plan.steps[i]
      if i <= shown and st then
        b.step = st
        b.text:SetText(LINK .. ns.Gathering.StepText(st) .. "|r")
        b:Show()
      elseif i == shown + 1 and #plan.steps > shown then
        b.more = true
        b.text:SetText(("%s+%d more steps|r"):format(LINK, #plan.steps - shown))
        b:Show()
      end
    end
    pl.print:SetEnabled(true)
    return
  end
  if not pick then
    pl.title:SetText("Plan")
    pl.sum:SetText("No profession detected. Type /crank professions.")
    pl.list.reason = "There is no plan without a profession."
    pl.print.reason = pl.list.reason
    return
  end
  if not plan then
    pl.title:SetText(("%s is at its maximum (%d)"):format(pick.name, pick.rank))
    pl.list.reason = "Nothing to plan: the skill is at its maximum."
    pl.print.reason = pl.list.reason
    return
  end
  pl.title:SetText((state.view == "mine" and "My route: %s %d to %d" or "Plan: %s %d to %d"):format(pick.name, plan.from, plan.target))
  local nCraft = plan.craftSteps or #plan.steps
  if nCraft == 0 then
    pl.sum:SetText(("No craft gives skill-ups at skill %d."):format(plan.from))
    pl.list.reason = "No craft gives skill-ups at this skill."
    pl.print.reason = pl.list.reason
    return
  end
  local pr = planRow()
  planList = pr and ns.ShoppingList(pr, 1) or nil
  local bits = { ("%s crafts"):format(ns.FormatCount(plan.crafts)), ("net %s"):format(ns.SignedMoney(plan.net)), ("mats %s"):format(ns.Money(plan.cost or 0)) }
  if (plan.trainCost or 0) > 0 then bits[#bits + 1] = "training " .. ns.Money(plan.trainCost) end
  local text = table.concat(bits, "   ")
  if not plan.reached then text = text .. ("\n|cffff9933Stops at %d: no craft left that gives skill-ups.|r"):format(plan.to) end
  pl.sum:SetText(text)
  local steps = L.Merged(plan)
  local shown = #steps > STEP_LINES and STEP_LINES - 1 or #steps
  for i = 1, STEP_LINES do
    local b = pl.lines[i]
    local st = steps[i]
    if i <= shown and st then
      b.step = st
      b.text:SetText(stepLine(st))
      b:Show()
    elseif i == shown + 1 and #steps > shown then
      b.more = true
      b.text:SetText(("%s+%d more steps|r"):format(LINK, #steps - shown))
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
  if state.gather then
    add(("%d to pick at skill %d"):format(#state.rows, state.skill), "At your skill", "Everything you can pick now, dearest first.")
    local src = ns.Prices.SourceName()
    add("prices: " .. (src or "|cffff4040no prices yet|r"), "Prices", src and ("Read from " .. src .. ".") or "No price source found.", "Click: where the prices come from", ns.UI.actPrices)
    local nx = state.nextNode
    if nx then
      add(("next: %s at %d"):format(ns.ItemName(nx.itemID), nx.skill), "Next", ("%s needs skill %d."):format(ns.ItemName(nx.itemID), nx.skill))
    end
    local ms = ns.Market.Stats()
    add(ms.last and ("market scan " .. ns.FormatAge(ns.Now() - ms.last)) or "no market scan yet", "Market scan",
      "Listed counts come from the latest CraftRank scan of the auction house.", ns.AH.IsOpen() and "Click: open CraftRank's AH tab" or "Click: when and how to scan", ns.UI.actMarket)
    return parts
  end
  local src = ns.Prices.SourceName()
  add("prices: " .. (src or "|cffff4040no prices yet|r"), "Prices", src and ("Read from " .. src .. ".") or "No price source found.", "Click: where the prices come from", ns.UI.actPrices)
  local st = state.stats
  -- before the first scan (and with no price addon) "without price" only repeats "no market scan yet"
  local early = not ns.Market.Stats().last and ns.Prices.AddonName() == nil
  if st and st.noprice > 0 and not early then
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
  local est = 0
  for _, d in ipairs(state.rows) do if d.c.colors.quality ~= "data" then est = est + 1 end end
  if est > 0 and not routeShown then
    add(("%d with estimated colours"):format(est), "Estimated colours",
      "A ~ in Skill-up: when the craft turns yellow, green or gray was worked out, not seen by players. The profession window corrects it for crafts you know.",
      "Click: what that means for the plan", function()
        ns.Print(("%d of the %d crafts shown have estimated colours (marked ~)."):format(est, #state.rows))
        ns.Print("The estimate: yellow halfway from the learn skill to gray, green three quarters, gray 60 skill above the learn skill when nothing is known.")
      end)
  end
  if state.unread and #state.unread > 0 then
    add(unreadText(state.unread):gsub("%.$", ""), "Professions not read yet",
      "A character's professions can only be read while it is logged in.",
      "Click: list the characters", function() ns.PrintChars() end)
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
  local under = b:CreateTexture(nil, "ARTWORK") -- a thin line under the title: a header that sorts looks like a button
  under:SetPoint("BOTTOMLEFT", b, "BOTTOMLEFT", 0, 0)
  under:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 0, 0)
  under:SetHeight(1)
  under:SetColorTexture(1, 0.82, 0, 0.35)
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
  listPart(b)
  ns.OnClick(b, function() sortBy(col.key); return "tab" end)
  ns.OnHover(b, function(tt)
    local gather = state and state.gather
    tt:AddLine(gather and GCOLS[col.key][state.pick.line == 186 and 2 or 1] or col.title, 1, 1, 1)
    tt:AddLine((gather and GHELP or HELP)[col.key], 0.8, 0.8, 0.8, true)
    tt:AddLine("Click: sort. Again: reverse. A third time: the ranking.", 0.4, 1, 0.4, true)
  end, "ANCHOR_TOP")
  headerBtns[col.key] = b
end

local function build()
  local frame = ns.UI.Frame()
  panel = CreateFrame("Frame", "CraftRankLevelPanel", frame)
  panel:SetAllPoints(frame)
  panel:EnableMouseWheel(true)
  ns.OnScript(panel, "OnMouseWheel", function(_, delta)
    if routeShown then return end -- the map's own zones scroll its lanes and steps
    scrollTo(offset - delta * 3)
  end)

  -- Top strip: profession, skill, target; the position in the list sits under the table on the right
  panel.more = listPart(panel:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall"))
  panel.more:SetPoint("TOPRIGHT", -30, ROW_Y - ROWS * ROW_H - 3)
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
    ns.OnHover(b, function(tt) tt:AddLine("Profession to level. Click: the next one.", 1, 1, 1, true) end, "ANCHOR_TOP")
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
    tt:AddLine("The plan levels up to this skill (300 at most). Above your current maximum it adds a Train step. Press Enter to apply.", 0.8, 0.8, 0.8, true)
  end, "ANCHOR_TOP")
  panel.target = box

  -- Suggested / My route / List: what the tab shows (the same route in the map and in the plan box of the List view)
  panel.tg = {}
  local function toggle(key, text, x, w, fn)
    local b = CreateFrame("Button", nil, panel, "UIPanelButtonTemplate")
    b:SetSize(w, 22)
    b:SetPoint("TOPLEFT", panel, "TOPLEFT", x, TOP + 2)
    b:SetText(text)
    ns.OnClick(b, function(...)
      if b.shown then return false end -- the view that is already shown: nothing to do (its tooltip says so)
      return fn(...)
    end, nil, "route toggle " .. key)
    ns.OnHover(b, function(tt)
      tt:AddLine(b.title or text, 1, 1, 1)
      if b.reason then tt:AddLine(b.reason, 1, 0.5, 0.25, true) else tt:AddLine(b.tip or "", 0.8, 0.8, 0.8, true) end
    end, "ANCHOR_BOTTOM")
    -- the look of the shown view: a gold frame and a light fill (the button stays enabled, never greyed)
    b.sel = {}
    for k = 1, 4 do
      local t = b:CreateTexture(nil, "OVERLAY")
      t:SetColorTexture(1, 0.82, 0, 1)
      t:Hide()
      b.sel[k] = t
    end
    b.sel[1]:SetPoint("TOPLEFT", b, "TOPLEFT", 0, 0); b.sel[1]:SetPoint("TOPRIGHT", b, "TOPRIGHT", 0, 0); b.sel[1]:SetHeight(2)
    b.sel[2]:SetPoint("BOTTOMLEFT", b, "BOTTOMLEFT", 0, 0); b.sel[2]:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 0, 0); b.sel[2]:SetHeight(2)
    b.sel[3]:SetPoint("TOPLEFT", b, "TOPLEFT", 0, 0); b.sel[3]:SetPoint("BOTTOMLEFT", b, "BOTTOMLEFT", 0, 0); b.sel[3]:SetWidth(2)
    b.sel[4]:SetPoint("TOPRIGHT", b, "TOPRIGHT", 0, 0); b.sel[4]:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 0, 0); b.sel[4]:SetWidth(2)
    b.selFill = b:CreateTexture(nil, "ARTWORK")
    b.selFill:SetAllPoints()
    b.selFill:SetColorTexture(1, 0.82, 0, 0.28)
    b.selFill:Hide()
    panel.tg[key] = b
    return b
  end
  local function setView(v)
    ns.db.settings.levelRoute = v
    ns.LevelPathChanged()
    return "tab"
  end
  toggle("suggested", "Suggested", 510, 84, function() return setView(nil) end).tip = "The cheapest route to your target, worked out over every skill point."
  toggle("mine", "My route", 598, 80, function() return setView("mine") end).tip = "Your picks, with the suggestion filling the gaps between them."
  toggle("list", "List", 682, 74, function()
    if ns.db.settings.levelView == "list" then ns.db.settings.levelView = nil else ns.db.settings.levelView = "list" end
    ns.LevelPathChanged()
    return "tab"
  end)

  -- Headers and rows
  local x = 14
  for _, col in ipairs(COLS) do
    if col.key == "rank" then
      local h = listPart(panel:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall"))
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
    local row = listPart(CreateFrame("Button", nil, panel))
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
        (d.gather and GZONES or ZONES)[key](tt, d)
      end, "ANCHOR_RIGHT", row)
      row.zones[key] = z
    end
    rowFrames[i] = row
  end

  panel.empty = listPart(panel:CreateFontString(nil, "OVERLAY", "GameFontHighlight"))
  panel.empty:SetPoint("TOPLEFT", 40, ROW_Y - 20)
  panel.empty:SetWidth(W - 60)
  panel.empty:SetJustifyH("LEFT")
  panel.empty:SetJustifyV("TOP")

  -- Plan box
  local pl = { lines = {} }
  local line = listPart(panel:CreateTexture(nil, "ARTWORK"))
  line:SetPoint("TOPLEFT", 14, PLAN_Y + 4)
  line:SetSize(W - 8, 1)
  line:SetColorTexture(0.5, 0.45, 0.25, 0.6)
  pl.title = listPart(panel:CreateFontString(nil, "OVERLAY", "GameFontNormal"))
  pl.title:SetPoint("TOPLEFT", 14, PLAN_Y - 4)
  pl.sum = listPart(panel:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall"))
  pl.sum:SetPoint("TOPLEFT", 14, PLAN_Y - 24)
  pl.sum:SetWidth(W - 150)
  pl.sum:SetJustifyH("LEFT")
  pl.sum:SetJustifyV("TOP")
  for i = 1, STEP_LINES do
    local b = listPart(CreateFrame("Button", nil, panel))
    b:SetHeight(14)
    b:SetPoint("TOPLEFT", panel, "TOPLEFT", 14, PLAN_Y - 56 - (i - 1) * 14)
    b:SetWidth(W - 150)
    ns.AddHighlight(b, ns.HOVER_STATUS)
    b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.text:SetPoint("LEFT", b, "LEFT", 4, 0)
    b.text:SetJustifyH("LEFT")
    ns.OnClick(b, function(self) return stepClick(self) end, function(self) return stepRight(self) end, "plan step")
    ns.OnHover(b, function(tt, self)
      if self.step then stepTip(tt, self.step)
      elseif self.more then
        tt:AddLine("All steps", 1, 1, 1)
        tt:AddLine("Click: print the plan to chat", GREEN[1], GREEN[2], GREEN[3])
      else return false end
    end, "ANCHOR_RIGHT")
    b:Hide()
    pl.lines[i] = b
  end
  local function planButton(text, x, fn, tip)
    local b = listPart(CreateFrame("Button", nil, panel, "UIPanelButtonTemplate"))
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
    "Every material of the plan in one list, the recipes to learn first.")
  pl.print = planButton("Print to chat", 58, function() return printPlan() end,
    "The plan as a few lines of chat.")
  pl.reset = planButton("Back to suggested", 86, function()
    local pick = state and state.pick
    if not (pick and L.HasPicks(pick)) then return false end
    L.ClearLegs(pick)
    ns.db.settings.levelRoute = nil
    ns.LevelPathChanged()
  end, "Forget the legs you picked: back to the suggested route.")
  panel.plan = pl
  local pz = listPart(CreateFrame("Frame", nil, panel))
  pz:EnableMouse(true)
  pz:SetPoint("TOPLEFT", panel, "TOPLEFT", 14, PLAN_Y - 2)
  pz:SetSize(W - 150, 18)
  ns.OnHover(pz, function(tt) return planTip(tt) end, "ANCHOR_RIGHT")
  pl.zone = pz
end

-- ---- Entry points (UI.lua calls these)

function ns.LevelHide()
  if panel then panel:Hide() end
  if ns.LevelRoute then ns.LevelRoute.Hide() end
end

-- The three toggles at the top: the shown view looks selected (gold frame, clicking it does nothing and its tooltip says so);
-- My route is greyed, with its reason, while there is no pick.
local function updateToggles()
  local tg = panel.tg
  local on = state.pick ~= nil and not state.gather and state.plan ~= nil
  for _, b in pairs(tg) do b:SetShown(on) end
  if not on then return end
  local mine = state.view == "mine"
  local picks = L.HasPicks(state.pick)
  local function mark(b, selected)
    b.shown = selected or nil
    for _, t in ipairs(b.sel) do t:SetShown(selected) end
    b.selFill:SetShown(selected)
    if selected then b:LockHighlight() else b:UnlockHighlight() end
  end
  tg.suggested.title, tg.mine.title, tg.list.title = "Suggested route", "My route", "List"
  mark(tg.suggested, not mine)
  mark(tg.mine, mine)
  tg.suggested:SetEnabled(true)
  tg.suggested.reason = (not mine) and "This is the route shown." or nil
  tg.mine:SetEnabled(picks)
  tg.mine.reason = mine and "This is the route shown."
    or (not picks and "No picks yet. Click a bar on the map to use that recipe from a skill: your picks make your route." or nil)
  mark(tg.list, false)
  -- follows the setting, not what is drawn: with no map to draw (nothing to craft on the way) the toggle is off and says why,
  -- instead of flipping the setting on every click with nothing changing on screen
  local list = ns.db.settings.levelView == "list"
  tg.list:SetText(list and "Route map" or "List")
  tg.list.title = list and "Route map" or "List"
  tg.list.tip = list and "Back to the map: a bar per recipe and the route over it." or "Every craft that gives skill-ups as a table you can sort, with the plan below."
  local noMap = not list and not routeShown
  tg.list:SetEnabled(not noMap)
  tg.list.reason = noMap and "No craft gives skill-ups on the way to the target." or nil
end

local function refresh(replan)
  local frame = ns.UI.Frame()
  if not frame then return end
  if not panel then build() end
  panel:Show()
  ns.UI.SyncTabs(3)
  state = L.Compute(replan)
  local p = state.pick
  routeShown = not state.gather and state.plan ~= nil and state.windows ~= nil and #state.windows > 0 and ns.db.settings.levelView ~= "list"
  if not routeShown then for _, o in ipairs(listParts) do o:Show() end end
  if panel.dropdown then updateProfessionList() end
  if panel.cycle then panel.cycle:SetText(p and p.label or "No profession") end
  -- herbs and ores: other column titles
  local gather = state.gather and true or false
  local mi = (p and p.line == 186) and 2 or 1
  for _, col in ipairs(COLS) do
    local b = headerBtns[col.key]
    if b then b.text:SetText(gather and GCOLS[col.key][mi] or col.title) end
  end
  if p then
    panel.skill:SetText(("Skill %d / %d"):format(p.rank, p.max))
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
      local text = ("No profession detected for %s. Open a profession window once. If it stays empty, type /crank professions: it prints what the client reports about your professions."):format(ns.CharKey())
      if state.unread and #state.unread > 0 then text = text .. "\n" .. unreadText(state.unread) end
      panel.empty:SetText(text)
    elseif gather then
      panel.empty:SetText(state.plan == nil and ("%s is at its maximum skill (%d): nothing left to level."):format(p.name, p.rank)
        or ("Nothing to pick at %s skill %d."):format(p.name, p.rank))
    elseif state.plan == nil then
      panel.empty:SetText(("%s is at its maximum skill (%d): nothing left to level."):format(p.name, p.rank))
    else
      panel.empty:SetText(("No craft of %s gives skill-ups at skill %d that CraftRank can price. Scan the auction house (its CraftRank tab), tick off Learned recipes only (Settings), or open the profession window so it can read the recipes."):format(p.name, p.rank))
    end
    panel.empty:Show()
  else
    panel.empty:Hide()
  end
  render()
  updatePlan()
  updateToggles()
  if routeShown then
    for _, o in ipairs(listParts) do o:Hide() end
    ns.LevelRoute.Update(state)
  elseif ns.LevelRoute then
    ns.LevelRoute.Hide()
  end
  ns.UI.SetStatus(statusParts())
end

function ns.LevelRefresh() refresh(false) end
-- The settings panel changed a Leveling option: show the table from the top again.
function ns.LevelResetScroll() offset = 0 end

-- The user's path (choices, exclusions) or the budget changed: the plan is recomputed from the stored prices, the shopping list
-- of the old plan is closed.
function ns.LevelPathChanged()
  selID = nil
  if ns.HideShoppingList then ns.HideShoppingList() end
  if panel and panel:IsShown() then refresh(true) end
end

-- What LevelRoute.lua needs from this file (it draws the map; the menus, texts and actions are shared).
ns.LevelUIH = {
  state = function() return state end,
  panel = function() return panel end,
  money = money, recipeText = recipeText, priceyLines = priceyLines, recipeSourceLines = recipeSourceLines, scarceText = scarceText,
  legMenu = legMenu, openLegList = openLegList, openPlanList = openPlanList, printPlan = printPlan, trainTip = trainTip,
  COLOR_CODE = COLOR_CODE, COLOR_NAME = COLOR_NAME, LINK = LINK, RED = RED, ORANGE = ORANGE, GOLD = GOLD, GREEN = GREEN,
}
