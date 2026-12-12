# ---- R2.6 small UX: quantity per recipe, Escape order, window position
L.execute('''
print("=== round 2: UX")
local s = NS.db.settings
s.mode = "crafts"; s.profFilter = ""; s.includeUnlearned = false; s.hideRare = false; s.onlyProfitable = false
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
RunTimers()
NS.RefreshUI()
local function rowFrame(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
    if type(rf.data) == "table" and rf.data.recipeID == id then return rf end
  end
end
-- quantity per recipe
NS.db.shopQty = {}
local g = rowFrame(104)
g:Click("LeftButton")
local panel = CraftRankShopFrame
ASSERT(panel.box:GetText() == "1", "new recipe starts at 1 craft")
panel.box:SetText("7")
ASSERT(NS.db.shopQty[104] == 7, "quantity stored per recipe")
local b = rowFrame(103)
b:Click("LeftButton")
ASSERT(panel.box:GetText() == "1", "another recipe has its own quantity")
panel.box:SetText("3")
g:Click("LeftButton")
ASSERT(panel.box:GetText() == "7" and panel.head:GetText():find("Gadget", 1, true), "gadget remembers 7 crafts")
b:Click("LeftButton")
ASSERT(panel.box:GetText() == "3", "bronze bar remembers 3 crafts")
panel.box:SetText("1")
ASSERT(NS.db.shopQty[103] == nil, "back to 1 clears the entry")
NS.db.shopQty[104] = nil
-- Escape order
RunTimers()
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
ASSERT(panel:IsShown() and frame:IsShown(), "both windows open")
ASSERT(specials() == "CraftRankShopFrame", "only the shopping list is on the Escape list while it is open: " .. specials())
CloseSpecialWindows(); RunTimers()
ASSERT(not panel:IsShown() and frame:IsShown(), "first Escape closes the shopping list only")
ASSERT(specials() == "CraftRankFrame", "then the main window is on the Escape list")
CloseSpecialWindows(); RunTimers()
ASSERT(not frame:IsShown() and not panel:IsShown(), "second Escape closes the main window")
-- closing the main window with the shopping list open closes both and leaves Escape free
frame:Show(); RunTimers()
g = rowFrame(104); g:Click("LeftButton"); RunTimers()
frame:Hide(); RunTimers()
ASSERT(not panel:IsShown(), "shopping list hides with the main window")
ASSERT(CloseSpecialWindows() == nil, "Escape finds nothing to close afterwards")
frame:Show(); RunTimers()
ASSERT(specials() == "CraftRankFrame", "reopening restores the Escape entry")
-- window position
frame._points = { { "TOPLEFT", UIParent, "TOPLEFT", 120, -80 } }
frame._scripts.OnDragStop(frame)
local p = s.pos
ASSERT(p and p.point == "TOPLEFT" and p.x == 120 and p.y == -80, "drag stop saves the position")
frame:ClearAllPoints(); frame:SetPoint("CENTER")
NS.ApplySavedPosition()
local pt, rel, rp, x, y = frame:GetPoint()
ASSERT(pt == "TOPLEFT" and rel == UIParent and x == 120 and y == -80, "saved position is applied again")
s.pos = nil
''')
