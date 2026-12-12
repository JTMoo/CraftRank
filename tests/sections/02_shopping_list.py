# ---- 2. Shopping list
L.execute('''
print("=== shopping list")
local s = NS.db.settings
s.mode = "crafts"; s.hideRare = false; s.includeUnlearned = false; s.useSubCrafts = true
NS.RefreshUI()
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end -- clicks only happen on a window that is open
local function rowFrameFor(out)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if type(rf.data) == "table" and rf.data.itemID == out then return rf end
  end
end
local function lineTexts(panel)
  local out = {}
  for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if ln:IsShown() then
      out[#out + 1] = ln.cells.item:GetText() .. "|" .. ln.cells.qty:GetText() .. "|" .. ln.cells.cost:GetText()
    end
  end
  return (table.concat(out, "\\n"):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))
end
-- tooltip hint
local g = rowFrameFor(7)
g._scripts.OnEnter(g)
ASSERT(table.concat(TIPLINES, "\\n"):find("Click: shopping list", 1, true), "tooltip mentions the click")
-- left click opens it
g:Click("LeftButton")
local panel = CraftRankShopFrame
ASSERT(panel and panel:IsShown() and panel:GetParent() == frame, "left click opens the panel attached to the main window")
local txt = lineTexts(panel)
ASSERT(txt:find("Copper Ore|1|", 1, true), "1 craft: copper ore from AH: " .. txt)
ASSERT(txt:find("Tin Ore|1|", 1, true), "1 craft: tin ore from AH")
ASSERT(txt:find("Thread|1|", 1, true) and txt:find("Jon", 1, true), "1 craft: thread from the vendor, named")
ASSERT(txt:find("Craft 1x Smelt Bronze", 1, true), "bronze bar listed as a craft step")
ASSERT(txt:find("Auction house", 1, true) < txt:find("Jon", 1, true) and txt:find("Jon", 1, true) < txt:find("Craft 1x", 1, true), "order: auction house, vendor stops, craft steps: " .. txt)
ASSERT(txt:find("Copper Ore", 1, true) < txt:find("Tin Ore", 1, true), "auction house lines by cost, dearest first")
local list = NS.ShoppingList(g.data, 1)
-- buy cost: ore 50 + 40 + thread 20 = 110; revenue 3800
ASSERT(math.abs(list.buyCost - 110) < 0.01, "buy cost 110, got " .. list.buyCost)
ASSERT(math.abs(list.revenue - 3800) < 0.01 and math.abs(list.profit - (3800 - 110)) < 0.01, "profit = revenue minus cost")
-- quantity via text box
panel.box:SetText("3")
txt = lineTexts(panel)
ASSERT(txt:find("Copper Ore|3|", 1, true) and txt:find("Thread|3|", 1, true), "3 crafts scale the list")
-- +/- buttons
local btns = FindAll(function(f) return f._kind == "Button" and (f._text == "+" or f._text == "-") end, panel)
local plus, minus
for _, b in ipairs(btns) do if b._text == "+" then plus = b else minus = b end end
plus:Click(); plus:Click()
ASSERT(panel.box:GetText() == "5" and lineTexts(panel):find("Copper Ore|5|", 1, true), "+ button adds crafts")
minus:Click()
ASSERT(panel.box:GetText() == "4", "- button removes a craft")
for _ = 1, 10 do minus:Click() end
ASSERT(panel.box:GetText() == "1", "quantity never drops below 1")
-- bags and bank
BAGS[1] = 1; BANK[1] = 1; BAGS[6] = 1; BAGS[5] = 2
panel.box:SetText("3")
txt = lineTexts(panel)
ASSERT(txt:find("Already have: Copper Ore", 1, true) and txt:find("Craft 2x Smelt Bronze", 1, true), "bags and bank reduce what to buy: " .. txt)
ASSERT(txt:find("Thread (have 1)|2|", 1, true) and txt:find("Tin Ore|2|", 1, true) and not txt:find("\\nCopper Ore|", 1, true), "covered lines collapse, partial ones show (have n): " .. txt)
list = NS.ShoppingList(g.data, 3)
-- 3 crafts need 6 bronze, 2 owned -> 4 to make -> 2 batches -> 2 copper bar + 2 tin bar -> 2 ore each; copper ore owned 2 (bag+bank)
local function mat(id) for _, m in ipairs(list.mats) do if m.itemID == id then return m end end end
ASSERT(mat(1).need == 2 and mat(1).have == 2 and mat(1).buy == 0, "copper ore need 2, have 2 (bag + bank), buy 0")
ASSERT(mat(2).need == 2 and mat(2).buy == 2, "tin ore need 2 buy 2")
ASSERT(mat(6).need == 3 and mat(6).have == 1 and mat(6).buy == 2, "thread need 3 have 1 buy 2")
ASSERT(math.abs(list.buyCost - (2*40 + 2*20)) < 0.01, "buy cost counts only what is missing")
ASSERT(list.totalCost > list.buyCost, "total cost counts owned materials at market price")
BAGS = {}; BANK = {}
-- print to chat
local before = #PRINTS
local pb = FindAll(function(f) return f._kind == "Button" and f._text == "Print to chat" end, panel)[1]
pb:Click()
local printed = table.concat(PRINTS, "\\n", before + 1)
ASSERT(printed:find("3x link7: buy ", 1, true) and printed:find(", profit +", 1, true) and printed:find("link6", 1, true), "print to chat: summary, materials and profit: " .. printed)
local nprinted = select(2, printed:gsub("\\n", "")) + 1
ASSERT(nprinted <= 6, "the chat print is at most 6 lines: " .. nprinted .. "\\n" .. printed)
-- vendor line pins the vendor
local pinned
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pinned = { w = w, label = label } end
BAGS[6] = 0
panel.box:SetText("2")
for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
  if ln:IsShown() and ln.cells.item:GetText():find("Thread", 1, true) then ln._scripts.OnClick(ln, "LeftButton") end
end
ASSERT(pinned and pinned.w.name == "Jon" and pinned.label == "Thread", "clicking a vendor line pins the vendor")
-- AH line does nothing
pinned = nil
for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
  if ln:IsShown() and ln.cells.item:GetText():find("Tin Ore", 1, true) then ln._scripts.OnClick(ln, "LeftButton") end
end
ASSERT(pinned == nil, "AH lines do not pin")
NS.VendorDB.Pin = origPin
-- panel follows refreshes and hides with mode switch
NS.RefreshUI()
ASSERT(panel:IsShown(), "panel survives a refresh")
CraftRankFrameTab2:Click()
ASSERT(not panel:IsShown(), "switching to vendor flips closes the panel")
ASSERT(NS.db.settings.mode == "flips", "tab 2 selects vendor flips")
CraftRankFrameTab1:Click()
ASSERT(NS.db.settings.mode == "crafts", "back to crafts")
ASSERT(NS.db.settings.mode == "crafts", "back to crafts")
-- right click on a flip row does nothing
''')

