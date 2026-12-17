local _, ns = ...

-- The route map of the Leveling tab: one lane per recipe with a bar over the skill range it is worth using, coloured by
-- the skill-up chance (orange, yellow, green), the route drawn over the bars (gold outline = the suggestion, blue = your pick), a
-- dashed connector where the route switches recipe, stage bands with tags (cheap, fast, profit), a line at every training cap, and the
-- route as numbered steps on the right. Built from textures and font strings only. The arithmetic (windows, the route, stages, tags,
-- comparison) is Leveling.lua; LevelUI.lua owns the panel, the toggles and the menus this file shares (`ns.LevelUIH`).
--
-- Interaction: hover a bar = what using it from that skill covers; click = use it from there to where its window ends (or the next pick);
-- shift-click = to the next training cap; right-click = menu. A step on the right: click = marks its bar, right-click = menu.

local L = ns.Leveling
local R = {}
ns.LevelRoute = R

local LANES, LANE_H = 10, 26         -- lanes in view, height of one
local LANE_Y = -80                   -- top of the first lane (below the ruler)
local LABEL_X, LABEL_W = 14, 188     -- the recipe name column
local BAR_X, BAR_W = 208, 396        -- the skill axis
local RX, RW = 632, 248              -- the route on the right
local STEP_ROWS, STEP_H = 8, 28
local STEP_Y = -88
local BAR_TOP, BAR_H = 13, 9         -- the bar inside a lane
local MAX_DASH = 700
local TAG_COLORS = { cheap = { 0.55, 0.8, 0.45 }, fast = { 1, 0.82, 0 }, profit = { 0.4, 0.7, 1 } }
local TAG_W = { cheap = 32, fast = 26, profit = 36 }
local FILL = { orange = { 1, 0.5, 0.25 }, yellow = { 0.95, 0.9, 0.1 }, green = { 0.25, 0.75, 0.25 } }
local GOLD_RGB, BLUE_RGB = { 1, 0.82, 0 }, { 0.4, 0.7, 1 }

local route, S                   -- the frame, the state shown
local laneUI, stepUI = {}, {}
local tickText, tickLine, bandTex, capLine, capText, dashTex = {}, {}, {}, {}, {}, {}
local offset, stepOff, showAll, selStep = 0, 0, false, nil
local selPlan, shownPick          -- the route a selected step belongs to (planSig), the profession on screen
local visible = {}               -- lane data in view order (all of them), `laneOf[recipeID]` = its row in view or nil
local laneOf = {}
local H                          -- ns.LevelUIH

-- ---- Geometry

-- The route's steps as one string: a refresh that rebuilds the same route keeps the selection, another route drops it.
local function planSig(plan)
  if not plan then return nil end
  local t = { plan.from, plan.to }
  for _, st in ipairs(L.Merged(plan)) do t[#t + 1] = (st.recipeID or "t") .. ":" .. st.from .. "-" .. st.to end
  return table.concat(t, ",")
end

local function span() return math.max(1, (S and S.target or 1) - (S and S.skill or 0)) end
local function px(s) return (s - S.skill) * BAR_W / span() end

-- The skill under the cursor on a bar. Tests replace it.
function R.CursorSkill(btn)
  local cx = GetCursorPosition and GetCursorPosition()
  local left = btn.GetLeft and btn:GetLeft()
  local scale = btn.GetEffectiveScale and btn:GetEffectiveScale()
  if type(cx) ~= "number" or type(left) ~= "number" or type(scale) ~= "number" or scale <= 0 then return end
  local rel = cx / scale - left
  return S.skill + math.floor(rel * span() / BAR_W)
end

local function colorOf(ln, name)
  local c = FILL[name] or FILL.green
  local a = 0.95
  if ln.w.excl then a = 0.25 elseif ln.w.pricey then a = 0.4 elseif not ln.c.learned then a = 0.6 end
  return c[1], c[2], c[3], a
end

-- ---- Tooltips

local function colorAt(c, s)
  local _, name = ns.SkillChance(c.colors, s)
  return name
end

local function whoText() return S.view == "mine" and "your route" or "suggested" end

-- Hovering a bar at skill x: what using the recipe from there covers.
local function barTip(tt, ln, x)
  local w, c = ln.w, ln.c
  local name = ns.RecipeName(c.recipe)
  if not x or x < w.lo or x >= w.hi then
    tt:AddLine(name, 1, 1, 1)
    tt:AddLine(("Usable from skill %d to %d."):format(w.lo, w.hi), 0.8, 0.8, 0.8, true)
    tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
    return
  end
  local info = L.LegInfo(S, w, x, false)
  if not info then return false end
  tt:AddLine(("%s from %d"):format(name, x), 1, 1, 1)
  local colour = H.COLOR_NAME[colorAt(c, x)] or ""
  tt:AddLine(("Covers %d-%d (%s, gray from %d): ~%s crafts"):format(info.from, info.covers, colour:lower(), c.colors.gray, ns.FormatCount(info.crafts)), 0.9, 0.9, 0.9, true)
  local mats = "Materials " .. ns.Money(info.mats)
  if info.learn > 0 then mats = mats .. ", recipe " .. ns.Money(info.learn) end
  tt:AddLine(mats, 0.9, 0.9, 0.9, true)
  if not c.learned then H.recipeSourceLines(tt, { learned = false, c = c, perCraft = c.perCraft }) end
  H.priceyLines(tt, c, w.pricey, w.excl)
  tt:AddLine(L.CompareText(info.cmp, whoText()), 0.6, 0.6, 0.6, true)
  tt:AddLine(("Click: use it %d-%d"):format(info.from, info.to), H.GREEN[1], H.GREEN[2], H.GREEN[3])
  local cap = L.NextCap(x, S.target)
  if cap > x and cap ~= info.to then tt:AddLine(("Shift-click: use it to %d"):format(cap), 0.6, 0.6, 0.6) end
  tt:AddLine("Right-click: more", 0.6, 0.6, 0.6)
end

local function planCrafts(c)
  local n = 0
  for _, st in ipairs(S.plan and S.plan.steps or {}) do if st.c == c then n = n + st.crafts end end
  return n > 0 and n or nil
end

-- Hovering a recipe name.
local function labelTip(tt, ln)
  local c, w = ln.c, ln.w
  tt:AddLine(("|c%s%s|r"):format(ns.ItemColor(c.itemID), ns.ItemName(c.itemID)))
  tt:AddDoubleLine("Usable", ("skill %d to %d"):format(w.lo, w.hi), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Materials per craft", ns.Money(c.row.costTotal or 0), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Net per craft", H.money(c.perCraft), 1, 0.82, 0, 1, 1, 1)
  tt:AddDoubleLine("Listed", c.listed == nil and "no scan data" or tostring(c.listed), 1, 0.82, 0, 1, 1, 1)
  if not c.learned then H.recipeSourceLines(tt, { learned = false, c = c, perCraft = c.perCraft }) end
  H.priceyLines(tt, c, w.pricey, w.excl)
  tt:AddLine("Click: shopping list", H.GREEN[1], H.GREEN[2], H.GREEN[3])
  tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
end

-- Hovering a step on the right.
local function stepTip(tt, st)
  if st.train then return H.trainTip(tt, st) end
  tt:AddLine(("%d-%d: %s"):format(st.from, st.to, ns.RecipeName(st.c.recipe)), 1, 0.82, 0)
  if st.chosen then tt:AddLine("Your pick for this range.", 1, 0.82, 0, true) end
  local p1 = ns.SkillChance(st.c.colors, st.from)
  local p2 = ns.SkillChance(st.c.colors, math.max(st.from, st.to - 1))
  tt:AddDoubleLine("Crafts", tostring(st.crafts), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Skill-up", ("%d%% to %d%%"):format(math.floor(p1 * 100 + 0.5), math.floor(p2 * 100 + 0.5)), 1, 1, 1, 1, 1, 1)
  tt:AddDoubleLine("Materials", ns.Money(st.cost or 0), 1, 1, 1, 1, st.pricey and 0.25 or 1, st.pricey and 0.25 or 1)
  tt:AddDoubleLine("Net", H.money(st.gold), 1, 1, 1, 1, 1, 1)
  if st.over == "supply" then
    local it = st.c.supplyItem
    tt:AddLine(("Not enough %s listed for this many crafts."):format(it and ns.ItemName(it) or "of a reagent"), 1, 0.6, 0.3, true)
  elseif st.over then tt:AddLine("More than half of what is listed: the price will drop.", 1, 0.6, 0.3, true) end
  H.priceyLines(tt, st.c, st.pricey, false)
  if not st.c.learned then tt:AddLine(("Recipe: %s"):format(H.recipeText({ c = st.c, learned = false })), 1, 0.6, 0.3, true) end
  tt:AddLine("Click: show its bar", H.GREEN[1], H.GREEN[2], H.GREEN[3])
  tt:AddLine("Right-click: menu", 0.6, 0.6, 0.6)
end

-- ---- Building

local function tex(parent, layer, r, g, b, a)
  local t = parent:CreateTexture(nil, layer or "ARTWORK")
  t:SetColorTexture(r or 1, g or 1, b or 1, a or 1)
  return t
end

local function pin(t, parent, x, y, w, h)
  t:ClearAllPoints()
  t:SetPoint("TOPLEFT", parent, "TOPLEFT", x, y)
  t:SetSize(math.max(1, w), math.max(1, h))
end

-- The skill under the cursor, limited to the lane's own range of skills.
local function skillAt(btn)
  local x = R.CursorSkill(btn)
  if not x then return end
  return math.max(S.skill, math.min(S.target - 1, x))
end

local function barFill(tt, btn)
  local ln = btn.lane
  if not (ln and S) then return false end
  local x = skillAt(btn)
  btn.lastX = x
  if x and ln.mark then
    pin(ln.mark, btn, px(x), -(BAR_TOP - 3), math.max(2, BAR_W / span()), BAR_H + 6)
    ln.mark:Show()
  end
  return barTip(tt, ln, x)
end

local function barClick(btn)
  local ln = btn.lane
  if not (ln and S and S.pick) then return false end
  local x = skillAt(btn)
  local from, to = L.LegRange(ln.w, x or -1, S.legs, S.target, IsShiftKeyDown and IsShiftKeyDown() or false)
  if not from then return false end
  L.SetLeg(S.pick, ln.recipeID, from, to)
  ns.db.settings.levelRoute = "mine"
  selStep = nil
  ns.LevelPathChanged()
end

local function barMenu(btn)
  local ln = btn.lane
  if not (ln and S) then return false end
  return H.legMenu(btn, ln.c, skillAt(btn))
end

local function labelClick(btn)
  local ln = btn.lane
  if not ln then return false end
  ns.ShowShoppingList(ln.c.row, ns.UI.Frame(), planCrafts(ln.c))
end

local function labelMenu(btn)
  local ln = btn.lane
  if not (ln and S) then return false end
  local x
  for _, st in ipairs(S.plan and S.plan.steps or {}) do if st.c == ln.c then x = x or st.from end end
  return H.legMenu(btn, ln.c, x)
end

local function stepClick(btn)
  local st = btn.step
  if not st then return false end
  if st.train then
    ns.Training.PinRank(st.info)
    return
  end
  if selStep == btn.index then
    selStep = nil
    R.Update(S)
    return "off"
  end
  selStep, selPlan = btn.index, planSig(S.plan)
  local row = laneOf[st.recipeID]
  if row and (row <= offset or row > offset + LANES) then offset = row - 1 end -- its bar was scrolled away: show it
  R.Update(S)
end

local function stepRight(btn)
  local st = btn.step
  if not (st and st.c and not st.train) then return false end
  return H.legMenu(btn, st.c, st.from)
end

local function buildLane(i)
  local y = LANE_Y - (i - 1) * LANE_H
  local ln = {}
  ln.bg = tex(route, "BACKGROUND", 1, 1, 1, i % 2 == 0 and 0.03 or 0)
  pin(ln.bg, route, LABEL_X - 4, y, BAR_X + BAR_W - LABEL_X + 8, LANE_H)
  -- the name column
  local lb = CreateFrame("Button", nil, route)
  lb:SetSize(LABEL_W, LANE_H)
  lb:SetPoint("TOPLEFT", route, "TOPLEFT", LABEL_X, y)
  ns.AddHighlight(lb)
  ln.name = lb:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  ln.name:SetPoint("TOPLEFT", lb, "TOPLEFT", 2, -2)
  ln.name:SetWidth(LABEL_W - 4)
  ln.name:SetJustifyH("LEFT")
  ln.name:SetWordWrap(false)
  ln.sub = lb:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  ln.sub:SetPoint("TOPLEFT", lb, "TOPLEFT", 2, -14)
  ln.sub:SetWidth(LABEL_W - 4)
  ln.sub:SetJustifyH("LEFT")
  ln.sub:SetWordWrap(false)
  ns.OnClick(lb, labelClick, labelMenu, "route label")
  ns.OnHover(lb, function(tt, self) if not self.lane then return false end labelTip(tt, self.lane) end, "ANCHOR_RIGHT")
  ln.label = lb
  -- the bar column: hover and click zone, the bar, outlines, tags
  local b = CreateFrame("Button", nil, route)
  b:SetSize(BAR_W, LANE_H)
  b:SetPoint("TOPLEFT", route, "TOPLEFT", BAR_X, y)
  ns.AddHighlight(b, { 1, 1, 1, 0.06 })
  ln.btn = b
  ln.sel = tex(b, "BORDER", 1, 1, 1, 0.28)
  ln.seg = {}
  for k = 1, 3 do ln.seg[k] = tex(b, "ARTWORK") end
  ln.out = {}
  for k = 1, 4 do
    ln.out[k] = {}
    for e = 1, 4 do ln.out[k][e] = tex(b, "OVERLAY") end
  end
  ln.tags = {}
  for k = 1, 6 do
    local t = { bg = tex(b, "OVERLAY", 1, 1, 1, 1) }
    t.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    t.text:SetTextColor(0, 0, 0)
    t.text:SetJustifyH("CENTER")
    ln.tags[k] = t
  end
  ln.mark = tex(b, "OVERLAY", 1, 1, 1, 0.9)
  ln.mark:Hide()
  b.lane, lb.lane = ln, ln
  ln.recipeID = nil
  ns.OnClick(b, barClick, barMenu, "route bar")
  ns.OnHover(b, barFill, "ANCHOR_RIGHT")
  ns.OnScript(b, "OnLeave", function()
    ln.mark:Hide()
    GameTooltip:Hide()
  end, "route bar leave")
  ns.OnScript(b, "OnUpdate", function(self)
    if not (S and ln.recipeID and self.IsMouseOver and self:IsMouseOver()) then return end
    local x = skillAt(self)
    if not x or x == self.lastX then return end
    GameTooltip:ClearLines()
    if barFill(GameTooltip, self) == false then GameTooltip:Hide() else GameTooltip:Show() end
  end, "route bar update")
  return ln
end

local function buildStep(i)
  local y = STEP_Y - (i - 1) * STEP_H
  local b = CreateFrame("Button", nil, route)
  b:SetSize(RW, STEP_H - 1)
  b:SetPoint("TOPLEFT", route, "TOPLEFT", RX, y)
  ns.AddHighlight(b, ns.HOVER_STATUS)
  b.selTex = tex(b, "BORDER", 1, 0.82, 0, 0.2)
  b.selTex:SetAllPoints()
  b.num = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  b.num:SetPoint("TOPLEFT", b, "TOPLEFT", 2, -2)
  b.num:SetWidth(18)
  b.num:SetJustifyH("RIGHT")
  b.range = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  b.range:SetPoint("TOPLEFT", b, "TOPLEFT", 24, -2)
  b.range:SetWidth(52)
  b.range:SetJustifyH("LEFT")
  b.main = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  b.main:SetPoint("TOPLEFT", b, "TOPLEFT", 78, -2)
  b.main:SetWidth(RW - 80)
  b.main:SetJustifyH("LEFT")
  b.main:SetWordWrap(false)
  b.sub = b:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  b.sub:SetPoint("TOPLEFT", b, "TOPLEFT", 78, -14)
  b.sub:SetWidth(RW - 80)
  b.sub:SetJustifyH("LEFT")
  b.sub:SetWordWrap(false)
  ns.OnClick(b, stepClick, stepRight, "route step")
  ns.OnHover(b, function(tt, self) if not self.step then return false end stepTip(tt, self.step) end, "ANCHOR_LEFT")
  b:Hide()
  b.index = i
  return b
end

local function smallButton(text, x, y, w, fn, tip)
  local b = CreateFrame("Button", nil, route, "UIPanelButtonTemplate")
  b:SetSize(w, 22)
  b:SetPoint("TOPLEFT", route, "TOPLEFT", x, y)
  b:SetText(text)
  ns.OnClick(b, fn, nil, text)
  ns.OnHover(b, function(tt)
    tt:AddLine(text, 1, 1, 1)
    if b.reason then tt:AddLine(b.reason, 1, 0.5, 0.25, true) else tt:AddLine(tip, 0.8, 0.8, 0.8, true) end
  end, "ANCHOR_TOP")
  return b
end

local function arrow(text, x, y, dir, tip)
  local b = CreateFrame("Button", nil, route)
  b:SetSize(16, 14)
  b:SetPoint("TOPLEFT", route, "TOPLEFT", x, y)
  ns.AddHighlight(b, ns.HOVER_STATUS)
  b.text = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
  b.text:SetPoint("CENTER")
  b.text:SetText(text)
  ns.OnClick(b, function() return R.Scroll(dir) end, nil, "lanes " .. text)
  ns.OnHover(b, function(tt) tt:AddLine(tip, 1, 1, 1) end, "ANCHOR_TOP")
  return b
end

function R.Build(panel)
  H = ns.LevelUIH
  route = CreateFrame("Frame", "CraftRankRoutePanel", panel)
  route:SetAllPoints(panel)
  -- under everything: stage bands, ticks, the cap lines
  for i = 1, 40 do bandTex[i] = tex(route, "BACKGROUND", 1, 1, 1, 0.045) end
  for i = 1, 16 do
    tickLine[i] = tex(route, "BACKGROUND", 1, 1, 1, 0.12)
    tickText[i] = route:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    tickText[i]:SetJustifyH("CENTER")
    tickText[i]:SetWidth(30)
  end
  for i = 1, 4 do
    capLine[i] = tex(route, "ARTWORK", 1, 0.55, 0.1, 0.9)
    capText[i] = route:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    capText[i]:SetJustifyH("CENTER")
  end
  for i = 1, LANES do laneUI[i] = buildLane(i) end
  -- connectors
  route.dash = {}
  -- the lane list header: position and scrolling
  route.pos = route:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  route.pos:SetPoint("TOPLEFT", route, "TOPLEFT", LABEL_X + 2, -64)
  route.pos:SetJustifyH("LEFT")
  route.up = arrow("^", LABEL_X + 128, -62, -1, "Scroll the lanes up (or use the mouse wheel).")
  route.down = arrow("v", LABEL_X + 146, -62, 1, "Scroll the lanes down (or use the mouse wheel).")
  route.all = smallButton("Show all", LABEL_X, -390, 100, function()
    showAll = not showAll
    offset = 0
    R.Update(S)
    return showAll and "select" or "off"
  end, "Every recipe that could be used, not just the best ones.")
  route.all:SetHeight(18)
  -- the wheel scrolls lanes (over the lanes) and steps (over the route)
  local lz = CreateFrame("Frame", nil, route)
  lz:SetPoint("TOPLEFT", route, "TOPLEFT", LABEL_X, LANE_Y)
  lz:SetSize(BAR_X + BAR_W - LABEL_X, LANES * LANE_H)
  lz:EnableMouseWheel(true)
  ns.OnScript(lz, "OnMouseWheel", function(_, delta) R.Scroll(-delta) end, "route lane wheel")
  route.lanesArea = lz
  local sz = CreateFrame("Frame", nil, route)
  sz:SetPoint("TOPLEFT", route, "TOPLEFT", RX, STEP_Y)
  sz:SetSize(RW, STEP_ROWS * STEP_H)
  sz:EnableMouseWheel(true)
  ns.OnScript(sz, "OnMouseWheel", function(_, delta) R.ScrollSteps(-delta) end, "route step wheel")
  route.stepsArea = sz
  -- legend and hint
  local lx = LABEL_X
  local function legend(r, g, b, text, outline)
    local sw = tex(route, "ARTWORK", r, g, b, outline and 0 or 0.95)
    pin(sw, route, lx, -372, 9, 9)
    if outline then
      for e = 1, 4 do
        local t = tex(route, "OVERLAY", r, g, b, 1)
        local horizontal = e <= 2
        pin(t, route, lx + (e == 4 and 8 or 0), -372 - (e == 2 and 8 or 0), horizontal and 9 or 1, horizontal and 1 or 9)
      end
    end
    local fs = route:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    fs:SetPoint("TOPLEFT", route, "TOPLEFT", lx + 13, -371)
    fs:SetText(text)
    lx = lx + 13 + (fs:GetStringWidth() or 60) + 14
  end
  legend(FILL.orange[1], FILL.orange[2], FILL.orange[3], "always skills up")
  legend(FILL.yellow[1], FILL.yellow[2], FILL.yellow[3], "usually")
  legend(FILL.green[1], FILL.green[2], FILL.green[3], "sometimes")
  legend(GOLD_RGB[1], GOLD_RGB[2], GOLD_RGB[3], "suggested", true)
  legend(BLUE_RGB[1], BLUE_RGB[2], BLUE_RGB[3], "your pick", true)
  -- how to make your own route: the one thing the map does not show by itself
  route.hint = route:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  route.hint:SetPoint("TOPLEFT", route, "TOPLEFT", LABEL_X + 110, -393)
  route.hint:SetJustifyH("LEFT")
  route.hint:SetText("Click a bar to use that craft from there. Right-click for more.")
  -- the route on the right
  local line = tex(route, "ARTWORK", 0.5, 0.45, 0.25, 0.6)
  pin(line, route, RX - 12, LANE_Y + 14, 1, 380)
  route.title = route:CreateFontString(nil, "OVERLAY", "GameFontNormal")
  route.title:SetPoint("TOPLEFT", route, "TOPLEFT", RX, -64)
  route.title:SetWidth(RW)
  route.title:SetJustifyH("LEFT")
  for i = 1, STEP_ROWS do stepUI[i] = buildStep(i) end
  route.more = route:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  route.more:SetPoint("TOPRIGHT", route, "TOPLEFT", RX + RW, -64)
  route.more:SetJustifyH("RIGHT")
  local sumY = STEP_Y - STEP_ROWS * STEP_H - 4
  route.sum = route:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  route.sum:SetPoint("TOPLEFT", route, "TOPLEFT", RX, sumY)
  route.sum:SetWidth(RW)
  route.sum:SetHeight(38)
  route.sum:SetJustifyH("LEFT")
  route.sum:SetJustifyV("TOP")
  route.cmp = route:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  route.cmp:SetPoint("TOPLEFT", route.sum, "TOPLEFT", 0, -40)
  route.cmp:SetWidth(RW)
  route.cmp:SetHeight(26)
  route.cmp:SetJustifyH("LEFT")
  route.cmp:SetJustifyV("TOP")
  local by = sumY - 70
  route.list = smallButton("Shopping list", RX, by, 122, function() return H.openPlanList() end, "Every material of the route in one list, the recipes to learn first.")
  route.print = smallButton("Print to chat", RX + 126, by, 122, function() return H.printPlan() end, "The route as a few lines of chat.")
  route.back = smallButton("Back to suggested", RX, by - 26, RW, function()
    local pick = S and S.pick
    if not (pick and L.HasPicks(pick)) then return false end
    L.ClearLegs(pick)
    ns.db.settings.levelRoute = nil
    selStep = nil
    ns.LevelPathChanged()
  end, "Forget the legs you picked: back to the suggested route.")
  return route
end

-- ---- Drawing

local function drawRuler()
  local range = span()
  local step = range <= 40 and 5 or range <= 100 and 10 or range <= 200 and 25 or 50
  local n = 0
  local function tick(s)
    n = n + 1
    if n > #tickText then return end
    local x = BAR_X + px(s)
    pin(tickLine[n], route, x, LANE_Y, 1, LANES * LANE_H)
    tickLine[n]:Show()
    tickText[n]:ClearAllPoints()
    tickText[n]:SetPoint("TOP", route, "TOPLEFT", x, -64)
    tickText[n]:SetText(tostring(s))
    tickText[n]:Show()
  end
  tick(S.skill)
  local s = math.ceil((S.skill + 1) / step) * step
  if s - S.skill < step / 2 then s = s + step end
  while s < S.target - step / 2 and n < #tickText - 1 do
    tick(s)
    s = s + step
  end
  tick(S.target)
  for k = n + 1, #tickText do tickLine[k]:Hide(); tickText[k]:Hide() end
end

local function drawBands()
  local h = LANES * LANE_H
  local n = 0
  for i, sg in ipairs(S.stages or {}) do
    if i % 2 == 0 then
      n = n + 1
      if bandTex[n] then
        pin(bandTex[n], route, BAR_X + px(sg.from), LANE_Y, px(sg.to) - px(sg.from), h)
        bandTex[n]:Show()
      end
    end
  end
  for k = n + 1, #bandTex do bandTex[k]:Hide() end
end

local function drawCaps()
  local n = 0
  for _, st in ipairs(S.plan and S.plan.trains or {}) do
    n = n + 1
    if capLine[n] and st.from > S.skill and st.from < S.target then
      local x = BAR_X + px(st.from)
      pin(capLine[n], route, x - 1, LANE_Y, 2, LANES * LANE_H + 10)
      capLine[n]:Show()
      capText[n]:ClearAllPoints()
      capText[n]:SetPoint("TOP", route, "TOPLEFT", x, LANE_Y - LANES * LANE_H - 12)
      capText[n]:SetText("Train " .. tostring(st.name))
      capText[n]:Show()
    elseif capLine[n] then
      capLine[n]:Hide(); capText[n]:Hide()
    end
  end
  for k = n + 1, #capLine do capLine[k]:Hide(); capText[k]:Hide() end
end

local function outline(btn, rects, k, x1, x2, rgb, thick)
  local o = rects[k]
  local h = BAR_H + 4
  local t = thick or 2
  local w = x2 - x1
  local top = -(BAR_TOP - 2)
  local c = rgb
  local function put(e, x, y, ww, hh)
    local tx = o[e]
    pin(tx, btn, x, y, ww, hh)
    tx:SetColorTexture(c[1], c[2], c[3], 1)
    tx:Show()
  end
  put(1, x1, top, w, t)
  put(2, x1, top - h + t, w, t)
  put(3, x1, top, t, h)
  put(4, x2 - t, top, t, h)
end

local function drawLane(i, ln)
  local ui = laneUI[i]
  local w, c = ln.w, ln.c
  ui.btn.lane, ui.label.lane = ui, ui
  ui.data = ln
  ui.recipeID, ui.c, ui.w = ln.recipeID, c, w
  ui.btn.lastX = nil
  ui.mark:Hide()
  -- the name column
  local grey = not c.learned
  local name = ns.RecipeName(c.recipe)
  local item = c.itemID and ns.ItemName(c.itemID)
  if item and item ~= "" then name = item end
  ui.name:SetText((grey and "|cff808080" or "|cffffffff") .. name .. "|r" .. (w.excl and "  |cff808080never used|r" or ""))
  local sub = ns.Money(c.row.costTotal or 0) .. "/craft"
  if w.pricey then sub = sub .. "  " .. H.RED .. "pricey|r" end
  ui.sub:SetText(sub)
  ui.label:Show(); ui.btn:Show(); ui.bg:Show()
  -- the bar: orange to yellow, yellow to green, green to gray (or to the window's end)
  local edges = { { w.lo, math.min(w.hi, math.max(w.lo, c.colors.yellow)), "orange" },
                  { math.max(w.lo, c.colors.yellow), math.min(w.hi, math.max(w.lo, c.colors.green)), "yellow" },
                  { math.max(w.lo, c.colors.green), w.hi, "green" } }
  for k = 1, 3 do
    local e = edges[k]
    local t = ui.seg[k]
    if e[2] > e[1] then
      pin(t, ui.btn, px(e[1]), -BAR_TOP, px(e[2]) - px(e[1]), BAR_H)
      t:SetColorTexture(colorOf(ln, e[3]))
      t:Show()
    else
      t:Hide()
    end
  end
  -- the route over it
  for k = 1, 4 do for e = 1, 4 do ui.out[k][e]:Hide() end end
  ui.sel:Hide()
  local n = 0
  for idx, st in ipairs(S.plan and S.plan.steps or {}) do
    if st.c == c then
      n = n + 1
      if n <= 4 then
        outline(ui.btn, ui.out, n, px(st.from), px(st.to), st.chosen and BLUE_RGB or GOLD_RGB)
      end
      if selStep == st.group then
        pin(ui.sel, ui.btn, px(st.from) - 1, -(BAR_TOP - 4), px(st.to) - px(st.from) + 2, BAR_H + 8)
        ui.sel:Show()
      end
    end
  end
  -- the tags of the stages whose pick this recipe is
  local used = 0
  for k = 1, 6 do ui.tags[k].bg:Hide(); ui.tags[k].text:Hide() end
  local right = -1
  local prev = {}
  for _, sg in ipairs(S.stages or {}) do
    local x0 = math.max(px(sg.from), px(w.lo))
    for _, tag in ipairs({ "cheap", "fast", "profit" }) do
      local has = sg.tags and sg.tags[tag] == ln.recipeID
      local again = has and prev[tag] -- the same tag in the next stage of the same recipe is one tag, drawn once
      prev[tag] = has
      if has and not again and used < 6 then
        local tw = TAG_W[tag]
        local x = math.min(x0, BAR_W - tw)
        if x >= right then
          used = used + 1
          local t = ui.tags[used]
          pin(t.bg, ui.btn, x, -1, tw, 11)
          local col = TAG_COLORS[tag]
          t.bg:SetColorTexture(col[1], col[2], col[3], w.pricey and 0.5 or 0.95)
          t.bg:Show()
          t.text:ClearAllPoints()
          t.text:SetPoint("CENTER", t.bg, "CENTER", 0, 0)
          t.text:SetText(tag)
          t.text:Show()
          right = x + tw + 2
        end
      end
    end
  end
end

local function hideLane(i)
  local ui = laneUI[i]
  ui.recipeID, ui.data = nil, nil
  ui.btn.lane, ui.label.lane = nil, nil
  ui.label:Hide(); ui.btn:Hide(); ui.bg:Hide()
  ui.mark:Hide()
end

-- The dashed line at every switch of recipe, from the bar of the one to the bar of the next.
local function drawConnectors()
  local used = 0
  local function dash(x, y, h)
    used = used + 1
    if used > MAX_DASH then return end
    local t = dashTex[used]
    if not t then
      t = tex(route, "OVERLAY", GOLD_RGB[1], GOLD_RGB[2], GOLD_RGB[3], 0.85)
      dashTex[used] = t
    end
    pin(t, route, x, y, 2, h)
    t:Show()
  end
  local steps = {}
  for _, st in ipairs(S.plan and S.plan.steps or {}) do if not st.train then steps[#steps + 1] = st end end
  local top, bottom = LANE_Y, LANE_Y - LANES * LANE_H
  local function yOf(recipeID)
    local row = laneOf[recipeID]
    if not row then return end
    return LANE_Y - (row - offset - 1) * LANE_H - BAR_TOP - 4
  end
  for k = 2, #steps do
    local a, b = steps[k - 1], steps[k]
    if a.recipeID ~= b.recipeID and a.to == b.from then
      local ya, yb = yOf(a.recipeID), yOf(b.recipeID)
      if ya and yb then
        local y1, y2 = math.max(math.min(ya, top), bottom), math.max(math.min(yb, top), bottom)
        local hi, lo = math.max(y1, y2), math.min(y1, y2)
        if not ((ya > top and yb > top) or (ya < bottom and yb < bottom)) then
          local x = BAR_X + px(b.from) - 1
          local y = hi
          while y > lo do
            dash(x, y, math.min(4, y - lo))
            y = y - 7
          end
        end
      end
    end
  end
  for k = used + 1, #dashTex do dashTex[k]:Hide() end
end

local function stepText(st)
  if st.train then
    return H.GOLD .. "Train " .. tostring(st.name) .. "|r"
  end
  return ("%s%sx %s|r"):format(H.LINK, ns.FormatCount(st.crafts), ns.RecipeName(st.c.recipe))
end

local function stepSub(st, learnHere)
  if st.train then
    local info = st.info or {}
    local bits = {}
    if info.cost and info.cost > 0 then bits[#bits + 1] = ns.Money(info.cost) end
    if st.levelShort then bits[#bits + 1] = ("needs level %d"):format(st.levelShort) end
    return table.concat(bits, " | ")
  end
  local bits = { ns.Money(st.cost or 0) }
  if learnHere then bits[#bits + 1] = "learn first" end
  local text = table.concat(bits, " | ")
  local flag
  if st.pricey then flag = "pricey"
  elseif st.over == "supply" then flag = "scarce"
  elseif st.over then flag = "over half listed"
  elseif st.c.scarce then flag = "scarce" end
  if flag then return H.RED .. text .. " | " .. flag .. "|r", true end
  return text
end

local function drawSteps()
  local plan = S.plan
  local steps = plan and L.Merged(plan) or {}
  stepOff = math.max(0, math.min(stepOff, math.max(0, #steps - STEP_ROWS)))
  -- "learn first" only on the first step of an unlearned recipe (a recipe used again after a Train step is bought already)
  local firstUse, seen = {}, {}
  for i, st in ipairs(steps) do
    if st.c and not st.c.learned and st.c.learnCost and not seen[st.recipeID] then seen[st.recipeID] = true; firstUse[i] = true end
  end
  for i = 1, STEP_ROWS do
    local b = stepUI[i]
    local idx = i + stepOff
    local st = steps[idx]
    b.step, b.index = st, idx
    if st then
      b.num:SetText(idx .. ".")
      local range = st.train and tostring(st.from) or ("%d-%d"):format(st.from, st.to)
      b.range:SetText(st.chosen and ("|cff66b3ff%s|r"):format(range) or range) -- blue: your pick, like its outline
      b.main:SetText(stepText(st))
      local sub = stepSub(st, firstUse[idx])
      b.sub:SetText(sub)
      b.selTex:SetShown(selStep == idx)
      b:Show()
    else
      b:Hide()
    end
  end
  route.more:SetText(#steps > STEP_ROWS and ("%d-%d of %d"):format(stepOff + 1, math.min(#steps, stepOff + STEP_ROWS), #steps) or "")
  -- the totals sit right under the last step shown, not at the bottom of an empty list
  local rows = math.max(1, math.min(STEP_ROWS, #steps - stepOff))
  route.sum:ClearAllPoints()
  route.sum:SetPoint("TOPLEFT", route, "TOPLEFT", RX, STEP_Y - rows * STEP_H - 4)
end

function R.Scroll(dir)
  if not S then return false end
  local n = 0
  for _, ln in ipairs(S.lanes or {}) do if showAll or ln.relevant then n = n + 1 end end
  local new = math.max(0, math.min(offset + dir * 3, math.max(0, n - LANES)))
  if new == offset then return false end
  offset = new
  R.Update(S)
  return "tab"
end

function R.ScrollSteps(dir)
  if not S then return false end
  stepOff = stepOff + dir * 2
  drawSteps()
end

function R.Update(state)
  S = state
  H = H or ns.LevelUIH
  if not route then R.Build(H.panel()) end
  route:Show()
  -- another profession: start at the top; another plan (target, picks, prices): a step selected in the old one means nothing
  local pickID = S.pick and S.pick.id
  if pickID ~= shownPick then offset, stepOff, showAll, shownPick = 0, 0, false, pickID end
  if selStep and planSig(S.plan) ~= selPlan then selStep, selPlan = nil, nil end
  if S.plan then L.Merged(S.plan) end -- numbers the steps the bars refer to
  local pick = S.pick
  -- lanes in view
  visible = {}
  for _, ln in ipairs(S.lanes or {}) do
    if showAll or ln.relevant then visible[#visible + 1] = ln end
  end
  local total = 0
  for _, ln in ipairs(S.lanes or {}) do total = total + 1 end
  offset = math.max(0, math.min(offset, math.max(0, #visible - LANES)))
  laneOf = {}
  for row, ln in ipairs(visible) do laneOf[ln.recipeID] = row end
  drawRuler()
  drawBands()
  drawCaps()
  for i = 1, LANES do
    local ln = visible[i + offset]
    if ln then drawLane(i, ln) else hideLane(i) end
  end
  drawConnectors()
  route.pos:SetText(#visible > LANES and ("%d-%d of %d"):format(offset + 1, math.min(#visible, offset + LANES), #visible) or ("%d recipe%s"):format(#visible, #visible == 1 and "" or "s"))
  route.up:SetShown(#visible > LANES)
  route.down:SetShown(#visible > LANES)
  route.all:SetShown(total > #visible or showAll)
  route.all:SetText(showAll and "Best only" or ("Show all (%d)"):format(total))
  -- the route
  local plan = S.plan
  local mine = S.view == "mine"
  route.title:SetText(("%s %d to %d"):format(mine and "My route" or "Suggested route", plan.from, plan.to))
  drawSteps()
  local nCraft = plan.craftSteps or #plan.steps
  local bits = { ("%s craft%s"):format(ns.FormatCount(plan.crafts), plan.crafts == 1 and "" or "s"), "costs " .. ns.Money(plan.total or 0) }
  local revenue = 0
  for _, st in ipairs(plan.steps) do if st.c then revenue = revenue + (st.c.row.net or 0) * st.crafts end end
  if revenue > 0 then bits[#bits + 1] = "sells for ~" .. ns.Money(revenue) end
  local text = table.concat(bits, ", ")
  if (plan.trainCost or 0) > 0 then text = text .. ", training " .. ns.Money(plan.trainCost) end
  if not plan.reached then text = text .. ("\n|cffff9933Stops at %d: no craft left that gives skill-ups.|r"):format(plan.to) end
  route.sum:SetText(text)
  route.cmp:SetText(mine and S.compare and L.CompareText(S.compare, "suggested") or "")
  local can = nCraft > 0
  route.list:SetEnabled(can); route.print:SetEnabled(can)
  route.list.reason = (not can) and "No craft gives skill-ups at this skill." or nil
  route.print.reason = route.list.reason
  local picks = pick and L.HasPicks(pick)
  route.back:SetShown(picks and true or false)
  -- a lane scroll or showAll that leaves a selected step without a bar is fine: the step stays marked
end

function R.Hide()
  if route then route:Hide() end
  if GameTooltip and GameTooltip.Hide then GameTooltip:Hide() end
end

-- Tests and the preview: the frames and data of what is on screen.
function R.Frame() return route end
function R.Lane(recipeID)
  for i = 1, LANES do
    if laneUI[i].recipeID == recipeID and laneUI[i].btn:IsShown() then return laneUI[i] end
  end
end
function R.Lanes()
  local out = {}
  for i = 1, LANES do if laneUI[i].recipeID and laneUI[i].btn:IsShown() then out[#out + 1] = laneUI[i] end end
  return out
end
function R.Steps()
  local out = {}
  for i = 1, STEP_ROWS do if stepUI[i]:IsShown() then out[#out + 1] = stepUI[i] end end
  return out
end
function R.Selected() return selStep end
function R.ShowAll() return showAll end
function R.Reset() offset, stepOff, showAll, selStep, selPlan = 0, 0, false, nil, nil end
