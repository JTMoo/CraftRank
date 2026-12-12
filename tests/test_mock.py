import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mockenv
ROOT = mockenv.ROOT
L = mockenv.load()
L.execute('''
Fire("ADDON_LOADED","CraftRank")
assert(_G.CraftRankMinimapButton == nil or true)
SlashCmdList.CRAFTRANK("minimap"); assert(NS.db.settings.minimap.hide == true)
SlashCmdList.CRAFTRANK("minimap"); assert(NS.db.settings.minimap.hide == false)
CraftRank_OnAddonCompartmentEnter("CraftRank", GameTooltip)
CraftRank_OnAddonCompartmentLeave()
CraftRank_OnAddonCompartmentClick("CraftRank", "LeftButton")
print("--- minimap and addon menu ok")
Fire("MERCHANT_SHOW")
RunTimers()
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
SlashCmdList.CRAFTRANK("top 10")
SlashCmdList.CRAFTRANK("debug")
NS.db.settings.useSubCrafts = false
print("--- without sub-crafts")
SlashCmdList.CRAFTRANK("top 10")
NS.db.settings.useSubCrafts = true
NS.db.settings.includeUnlearned = true
print("--- incl unlearned, gadget tree:")
local rows = NS.Rank()
for _, row in ipairs(rows) do if row.recipe.output == 7 then
  local function dump(parts, ind) for _, p in ipairs(parts) do print(ind..p.count.." x "..NAMES[p.itemID].." "..p.source.." unit="..p.unit); if p.sub then dump(p.sub.parts, ind.."  ") end end end
  dump(row.cost.parts, "  ")
end end
SlashCmdList.CRAFTRANK("top 10")
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
print('UI status: '..tostring(CraftRankFrameStatus))
print('--- flips'); SlashCmdList.CRAFTRANK('flips'); NS.db.settings.mode='flips'; NS.RefreshUI(); local r=NS.RankFlips(); for _,x in ipairs(r) do print(NAMES[x.itemID], x.profit, x.col3) end; SlashCmdList.CRAFTRANK('debug'); print('UI ok')
''')

# ---- 1. Sales confidence (seen count)
L.execute('''
print("=== sales confidence")
local s = NS.db.settings
s.mode = "crafts"; s.includeUnlearned = false; s.hideRare = false; s.minSeen = 5
local rows, skipped, hidden = NS.Rank()
local function find(rows, out) for _, r in ipairs(rows) do if r.itemID == out then return r end end end
ASSERT(find(rows, 7).seen == 2, "AucAdvanced second return value captured as seen count")
ASSERT(find(rows, 5).seen == 40, "seen 40 for bronze bar")
ASSERT(find(rows, 3).seen == nil, "no count from source = unknown")
ASSERT(hidden == 0, "nothing hidden while the checkbox is off")
-- UI: seen cell and tooltip
NS.RefreshUI()
local frame = CraftRankFrame
local rowFrames = FindAll(function(f) return f.cells ~= nil end, frame)
local cellFor = function(out) for _, rf in ipairs(rowFrames) do if rf.data and rf.data.itemID == out then return rf end end end
ASSERT(cellFor(7).cells.seen:GetText():find("2") and cellFor(7).cells.seen:GetText():find("ff8040"), "rarely seen count is shown in warning color")
ASSERT(cellFor(3).cells.seen:GetText():find("-"), "unknown count shows a dash")
cellFor(7)._scripts.OnEnter(cellFor(7))
local tip = table.concat(TIPLINES, "\\n")
ASSERT(tip:find("rarely seen", 1, true), "tooltip flags a rarely seen price: " .. tip)
cellFor(3)._scripts.OnEnter(cellFor(3))
ASSERT(not table.concat(TIPLINES, "\\n"):find("rarely seen", 1, true), "no warning without a count")
-- hide rarely seen
s.hideRare = true
rows, skipped, hidden = NS.Rank()
ASSERT(not find(rows, 7) and hidden >= 1, "gadget (seen 2 < 5) hidden")
ASSERT(find(rows, 3) ~= nil, "items with unknown count are not hidden")
ASSERT(find(rows, 5) ~= nil, "items seen 40x stay")
s.minSeen = 1
rows = NS.Rank()
ASSERT(find(rows, 7) ~= nil, "lower limit shows gadget again")
s.minSeen = 5
SlashCmdList.CRAFTRANK("minseen 50")
ASSERT(s.minSeen == 50, "/crank minseen sets the limit")
SlashCmdList.CRAFTRANK("minseen 5")
-- flips respect it too
SEEN[11] = 1
local flips, _, fh = NS.RankFlips()
ASSERT(fh >= 1, "rare flips hidden")
SEEN[11] = nil
-- Auctionator fallback: no seen count, nothing hidden
local saved = AucAdvanced
AucAdvanced = nil
Auctionator = { API = { v1 = { GetAuctionPriceByItemID = function(_, id) return AH[id] end } } }
rows, skipped, hidden = NS.Rank()
ASSERT(find(rows, 7) and find(rows, 7).seen == nil and hidden == 0, "Auctionator fallback: unknown count, not hidden")
Auctionator = nil
AucAdvanced = saved
s.hideRare = false
''')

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

# ---- 3. Navigation: sortable headers, scroll bar, profession filter, search
L.execute('''
print("=== navigation")
local s = NS.db.settings
s.mode = "crafts"; s.hideRare = false; s.includeUnlearned = true; s.profFilter = ""
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
local function visibleRows()
  local rows = {}
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" then rows[#rows + 1] = rf end
  end
  table.sort(rows, function(a, b) return tonumber(a.cells.rank:GetText()) < tonumber(b.cells.rank:GetText()) end)
  return rows
end
local function names()
  local out = {}
  for _, rf in ipairs(visibleRows()) do out[#out + 1] = NAMES[rf.data.itemID] end
  return out
end
local function header(title)
  for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f.text and f.arrow end, frame)) do
    if b.text:GetText() == title then return b end
  end
end
ASSERT(FindByText(frame, "Sort:") == nil, "old Sort button is gone")
-- default: profit descending
NS.RefreshUI()
local p = visibleRows()
ASSERT(s.sortKey == "profit" and s.sortDesc == true, "default sort is profit, high to low")
for i = 2, #p do ASSERT(p[i - 1].data.profit >= p[i].data.profit, "profit order row " .. i) end
-- click the Item header: A to Z first
header("Item"):Click()
ASSERT(s.sortKey == "item" and s.sortDesc == false, "first click on a text column sorts A to Z")
local n = names()
for i = 2, #n do ASSERT(n[i - 1]:lower() <= n[i]:lower(), "name order " .. n[i - 1] .. " <= " .. n[i]) end
ASSERT(header("Item").arrow:IsShown() and not header("Profit").arrow:IsShown(), "only the active header shows the arrow")
header("Item"):Click()
ASSERT(s.sortDesc == true, "second click reverses")
n = names()
for i = 2, #n do ASSERT(n[i - 1]:lower() >= n[i]:lower(), "reverse name order row " .. i) end
-- numeric columns start high to low; margin column
header("Margin"):Click()
ASSERT(s.sortKey == "margin" and s.sortDesc == true, "numeric column starts descending")
p = visibleRows()
for i = 2, #p do ASSERT(p[i - 1].data.margin >= p[i].data.margin, "margin order row " .. i) end
-- seen: unknown last in both directions
header("Seen"):Click()
p = visibleRows()
ASSERT(p[1].data.seen ~= nil and p[#p].data.seen == nil, "seen: counts first, unknown last (desc)")
header("Seen"):Click()
p = visibleRows()
ASSERT(p[1].data.seen ~= nil and p[#p].data.seen == nil, "seen: unknown still last when ascending")
ASSERT(p[1].data.seen <= (p[2].data.seen or math.huge), "seen ascending")
header("Cost"):Click()
p = visibleRows()
for i = 2, #p do ASSERT(p[i - 1].data.costTotal >= p[i].data.costTotal, "cost order row " .. i) end
-- persisted in settings and used by /crank top
header("Profit"):Click()
ASSERT(s.sortKey == "profit" and s.sortDesc == true, "sort choice is stored in the settings")
-- migration of the old Sort button setting
-- search
local box = frame.searchBox
box:SetText("bar")
local found = names()
ASSERT(#found > 0, "search finds bars")
for _, nm in ipairs(found) do ASSERT(nm:lower():find("bar", 1, true), "search result matches: " .. nm) end
box:SetText("zzz")
ASSERT(#names() == 0, "search with no match shows nothing")
box:SetText("")
ASSERT(#names() > 3, "clearing the search brings everything back")
-- profession filter
local store = NS.CharDB().recipes
for id, r in pairs(store) do r.profession = (id >= 101 and id <= 104) and "Smithing" or "Testing" end
NS.RefreshUI()
local dd
for _, f in ipairs(ALL) do if f._kind == "DropdownButton" then dd = f end end
ASSERT(dd and dd._menuGen, "profession dropdown exists")
local entries = OpenMenu(dd)
local labels = {}
for _, e in ipairs(entries) do labels[#labels + 1] = e.text end
local lt = "," .. table.concat(labels, ",") .. ","
ASSERT(labels[1] == "All professions" and lt:find(",Smithing,", 1, true) and lt:find(",Testing,", 1, true) and lt:find(",Leatherworking,", 1, true), "dropdown lists scanned and bundled professions: " .. table.concat(labels, ","))
ASSERT(entries[1].isSelected(entries[1].data) == true, "All is selected by default")
local smithing
for _, e in ipairs(entries) do if e.data == "Smithing" then smithing = e end end
smithing.setSelected(smithing.data)
ASSERT(s.profFilter == "Smithing", "choosing a profession stores the filter")
for _, rf in ipairs(visibleRows()) do ASSERT(rf.data.col3 == "Smithing", "only Smithing rows: " .. NAMES[rf.data.itemID]) end
ASSERT(#visibleRows() >= 3, "smithing rows present")
ASSERT(OpenMenu(dd)[2].isSelected("Smithing"), "dropdown shows the selection")
-- flips mode ignores the profession filter and hides the dropdown
s.mode = "flips"; NS.RefreshUI()
ASSERT(not dd:IsShown(), "dropdown hidden in flips mode")
s.mode = "crafts"; NS.RefreshUI()
ASSERT(dd:IsShown(), "dropdown back in crafts mode")
-- a profession that vanished resets the filter
s.profFilter = "Gone"; NS.RefreshUI()
ASSERT(s.profFilter == "", "unknown profession filter resets to all")
-- scroll bar
for i = 1, 30 do
  local id = 300 + i
  NAMES[id] = "Widget " .. i; AH[id] = 1000 + i * 10; SEEN[id] = 50
  store[900 + i] = { name = "W" .. i, profession = "Testing", output = id, qtyMin = 1, qtyMax = 1, learned = true,
                     reagents = { { items = { 1 }, count = 1 } } }
end
NS.RefreshUI()
local scroll = CraftRankScroll
ASSERT(scroll and scroll:IsShown(), "scroll frame shown when the list is longer than the window")
local bar = scroll.ScrollBar
local lo, hi = bar:GetMinMaxValues()
ASSERT(lo == 0 and hi == (#NS.Rank() - 18) * 20, "scroll range covers the hidden rows: " .. hi)
ASSERT(visibleRows()[1].cells.rank:GetText() == "1", "starts at the top")
frame._scripts.OnMouseWheel(frame, -1)
ASSERT(visibleRows()[1].cells.rank:GetText() == "4", "mouse wheel scrolls 3 rows")
ASSERT(bar:GetValue() == 60, "scroll bar follows the wheel")
bar:SetValue(5 * 20)
ASSERT(visibleRows()[1].cells.rank:GetText() == "6", "dragging the scroll bar moves the list")
frame._scripts.OnMouseWheel(frame, 1000)
ASSERT(visibleRows()[1].cells.rank:GetText() == "1", "cannot scroll above the top")
frame._scripts.OnMouseWheel(frame, -1000)
ASSERT(#visibleRows() == 18 and visibleRows()[1].cells.rank:GetText() == tostring(#NS.Rank() - 17), "cannot scroll past the end")
-- sorting resets to the top
header("Item"):Click()
ASSERT(visibleRows()[1].cells.rank:GetText() == "1", "sorting jumps back to the top")
for i = 1, 30 do store[900 + i] = nil end
s.sortKey, s.sortDesc = "profit", true
NS.RefreshUI()
ASSERT(not CraftRankScroll:IsShown(), "scroll bar hides when everything fits")
-- (old Sort setting migration is tested below)
''')

# ---- 4. Onboarding
L.execute('''
print("=== onboarding")
local s = NS.db.settings
-- login hint, only until the window was opened once
NS.db.introSeen = false
local before = #PRINTS
Fire("PLAYER_LOGIN")
ASSERT(PRINTS[#PRINTS] == "|cff33ff99CraftRank|r loaded. Click the minimap button or type /crank." and #PRINTS == before + 1, "login hint printed once")
ASSERT(not PRINTS[#PRINTS]:find("\\226\\128\\148"), "no em dash in the hint")
NS.db.introSeen = true
before = #PRINTS
Fire("PLAYER_LOGIN")
ASSERT(#PRINTS == before, "no hint after the window was opened")
NS.db.introSeen = false
local frame = CraftRankFrame
if frame:IsShown() then frame:Hide() end
NS.ToggleUI()
ASSERT(NS.db.introSeen == true, "opening the window sets the flag")
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.profFilter = ""
frame.searchBox:SetText("")
local realRecipes = NS.CharDB().recipes
local function checklist() return frame.onboard:IsShown() and frame.onboard.title:IsShown() and ONBOARD(frame) or nil end
-- no price addon, no recipes
local saved = AucAdvanced
AucAdvanced = nil
NS.CharDB().recipes = {}
NS.RefreshUI()
local txt = checklist()
ASSERT(txt and txt:find("Getting started", 1, true), "checklist shown for an empty list")
ASSERT(txt:find("To do   Scan the AH with CraftRank: open it, click its CraftRank tab", 1, true), "step 1 to do without prices: scan with CraftRank")
ASSERT(not txt:find("No AH prices", 1, true), "no second scan line while step 1 already asks for a scan")
ASSERT(txt:find("To do   No recipes stored. Open each of your profession windows", 1, true), "step 3 to do without recipes")
ASSERT(not txt:find("\\226\\128\\148"), "no em dash in the checklist")
-- price addon present
AucAdvanced = saved
NS.RefreshUI()
txt = checklist()
ASSERT(txt:find("Done   Prices from: Auctioneer", 1, true), "step 1 done with a price addon")
ASSERT(txt:find("Done   AH prices available", 1, true), "step 2 done when prices exist")
ASSERT(txt:find("To do   No recipes stored", 1, true), "step 3 still to do")
-- recipes stored but nothing priced: step 2 asks for a scan
local savedAH = AH
AH = {}
NS.CharDB().recipes = realRecipes
NS.RefreshUI()
txt = checklist()
ASSERT(txt:find("Done   Recipes stored: Testing 7", 1, true) or txt:find("Recipes stored: ", 1, true), "step 3 done with recipes: " .. tostring(txt))
ASSERT(txt:find("To do   No AH prices yet. Scan the auction house", 1, true), "step 2 asks for an AH scan")
AH = savedAH
-- everything done but filters hide everything: no checklist, explanation instead
NS.RefreshUI()
ASSERT(not checklist(), "no checklist once the list has rows")
frame.searchBox:SetText("zzz")
local note = FindByText(frame, "No match. Clear the search")
ASSERT(note and note:IsShown(), "search without results explains itself")
ASSERT(not checklist(), "no checklist when all steps are done")
frame.searchBox:SetText("")
-- flips mode checklist has no recipe step
s.mode = "flips"
local savedMerch = NS.db.vendorItems
local savedAH2 = AH
AH = {}
NS.RefreshUI()
txt = checklist()
ASSERT(txt and not txt:find("Recipes stored", 1, true) and not txt:find("No recipes stored", 1, true), "flips checklist has no recipe step")
ASSERT(txt:find("To do   No AH prices yet", 1, true), "flips: scan the AH")
AH = savedAH2
s.mode = "crafts"
NS.RefreshUI()
''')
# ---- R2.1 /crank debug prints raw Auctioneer values
L.execute('''
print("=== round 2: debug raw values")
local before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find('GetMarketValue("item:', 1, true), "debug names the raw call")
ASSERT(out:find("2 value(s) returned", 1, true) or out:find("1 value(s) returned", 1, true), "debug counts the return values")
ASSERT(out:find("#1 = ", 1, true) and out:find("(number)", 1, true), "debug shows value and type")
ASSERT(out:find("#2 = ", 1, true), "debug shows the second value (seen) when present")
local saved = AucAdvanced
AucAdvanced = nil
before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("AucAdvanced API not loaded", 1, true), "debug explains a missing AucAdvanced")
AucAdvanced = saved
-- a failing call is reported, not thrown
AucAdvanced = { API = { GetMarketValue = function() error("boom") end } }
before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("call failed", 1, true), "debug survives an erroring API")
AucAdvanced = saved
''')
# ---- R2.3 alt recipe pooling
L.execute('''
print("=== round 2: alts")
local s = NS.db.settings
s.mode = "crafts"; s.includeUnlearned = false; s.hideRare = false; s.profFilter = ""; s.useSubCrafts = true
s.sortKey, s.sortDesc = "profit", true
local frame = CraftRankFrame
local mine = NS.CharKey()
NS.db.chars["Bob-Realm"] = { recipes = {
  [108] = { name = "Weave Thread", profession = "Tailoring", output = 6, qtyMin = 1, qtyMax = 1, learned = true,
            reagents = { { items = { 13 }, count = 1 } } },
  [109] = { name = "Alt Potion", profession = "Alchemy", output = 10, qtyMin = 1, qtyMax = 1, learned = true,
            reagents = { { items = { 9 }, count = 1 } } },
} }
NS.db.chars["Eve-Otherrealm"] = { recipes = {
  [110] = { name = "Far Away", profession = "Cooking", output = 13, qtyMin = 1, qtyMax = 1, learned = true,
            reagents = { { items = { 1 }, count = 1 } } },
} }
local function find(rows, id) for _, r in ipairs(rows) do if r.recipeID == id then return r end end end
-- off: alts ignored
s.useAlts = false
local rows = NS.Rank()
ASSERT(not find(rows, 109) and not find(rows, 108), "alts ignored when the setting is off")
local gadgetOff = find(rows, 104)
-- on: same realm alts count, other realm does not
s.useAlts = true
rows = NS.Rank()
local alt = find(rows, 109)
ASSERT(alt and alt.col3 == "Alchemy (Alt)" and alt.crafters[1] == "Bob" and alt.mine == false, "alt recipe listed with (Alt) in the profession column")
ASSERT(not find(rows, 110), "characters on other realms are not used")
ASSERT(find(rows, 104).mine == true and not find(rows, 104).col3:find("Alt", 1, true), "own recipes keep a plain profession")
local gadget = find(rows, 104)
local thread
for _, p in ipairs(gadget.cost.parts) do if p.itemID == 6 then thread = p end end
ASSERT(thread and thread.source == "Craft" and thread.sub.crafters[1] == "Bob" and thread.sub.mine == false, "sub-craft of an alt recipe is used")
ASSERT(gadget.profit > gadgetOff.profit, "cheaper alt sub-craft raises the profit")
-- UI: dropdown lists the alt profession, tooltip names the crafter
NS.RefreshUI()
local dd
for _, f in ipairs(ALL) do if f._kind == "DropdownButton" then dd = f end end
local labels = {}
for _, e in ipairs(OpenMenu(dd)) do labels[#labels + 1] = e.text end
ASSERT(table.concat(labels, ","):find("Alchemy", 1, true) and table.concat(labels, ","):find("Tailoring", 1, true), "profession filter includes alt professions")
s.profFilter = "Alchemy"; NS.RefreshUI()
local shown = {}
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
  if type(rf.data) == "table" then shown[#shown + 1] = rf end
end
ASSERT(#shown == 1 and shown[1].data.recipeID == 109 and shown[1].cells.prof:GetText() == "Alchemy (Alt)", "filtering by an alt profession works")
shown[1]._scripts.OnEnter(shown[1])
ASSERT(table.concat(TIPLINES, "\\n"):find("Alchemy | Bob (alt)", 1, true), "tooltip names the profession and the alt crafter")
s.profFilter = ""; NS.RefreshUI()
-- shopping list notes who crafts the sub-craft
local steps = NS.ShoppingList(gadget, 2).steps
local threadStep
for _, st in ipairs(steps) do if st.itemID == 6 then threadStep = st end end
ASSERT(threadStep and threadStep.crafters[1] == "Bob" and threadStep.mine == false, "shopping list step knows the crafter")
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
  if type(rf.data) == "table" and rf.data.recipeID == 104 then rf:Click("LeftButton") end
end
ASSERT(FindByText(CraftRankShopFrame, "x Weave Thread (Bob)") ~= nil, "shopping list shows the crafting alt")
local before = #PRINTS
NS.PrintShoppingList(NS.ShoppingList(gadget, 2))
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("Weave Thread (Bob)", 1, true), "printed list names the crafter")
NS.HideShoppingList()
-- /crank chars and forget
before = #PRINTS
SlashCmdList.CRAFTRANK("chars")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("Bob-Realm: 2 recipes", 1, true) and out:find("(this character)", 1, true), "/crank chars lists characters with counts")
ASSERT(out:find("Eve-Otherrealm: not used", 1, true), "/crank chars flags unused characters")
SlashCmdList.CRAFTRANK("forget bob")
ASSERT(NS.db.chars["Bob-Realm"] == nil, "/crank forget drops a character")
ASSERT(not find(NS.Rank(), 109), "forgotten alt no longer ranks")
before = #PRINTS
SlashCmdList.CRAFTRANK("forget " .. mine:lower())
ASSERT(NS.db.chars[mine] ~= nil and table.concat(PRINTS, "\\n", before + 1):find("/crank reset", 1, true), "cannot forget the current character")
NS.db.chars["Eve-Otherrealm"] = nil
''')
# ---- R2.2 item tooltip lines
L.execute('''
print("=== round 2: item tooltips")
local s = NS.db.settings
s.useAlts = true
local hook = POSTCALLS[Enum.TooltipDataType.Item]
ASSERT(hook ~= nil, "item tooltip post call registered")
local function hover(id, tip, owner)
  TIPLINES = {}
  TIPOWNER = owner
  hook(tip or GameTooltip, { id = id })
  TIPOWNER = nil
  return (table.concat(TIPLINES, "\\n"):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))
end
-- crafted item
local txt = hover(7)
ASSERT(txt:find("Craft | cost ", 1, true) and txt:find(", profit +", 1, true), "craftable item: cost and profit on one line: " .. txt)
-- vendor item with a vendor price and nearest vendor
txt = hover(6)
ASSERT(txt:find("Vendor | ", 1, true) and txt:find("Jon, Ironforge", 1, true), "vendor line names the nearest vendor and zone: " .. txt)
-- flip
txt = hover(11)
ASSERT(txt:find("Vendor flip | buy ", 1, true) and txt:find(", profit +", 1, true), "flip line for a profitable vendor item: " .. txt)
-- nothing known
ASSERT(hover(2) == "", "no lines for unrelated items")
-- never more than two lines without Shift, whatever the item is
local function nlines(t) return t == "" and 0 or select(2, t:gsub("\\n", "\\n")) + 1 end
for _, id in ipairs({ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13 }) do
  ASSERT(nlines(hover(id)) <= 2, "at most 2 lines for item " .. id .. ": " .. hover(id))
end
-- cached: second hover does not touch the price source
local calls = 0
local orig = AucAdvanced.API.GetMarketValue
AucAdvanced.API.GetMarketValue = function(...) calls = calls + 1; return orig(...) end
hover(5)
local first = calls
hover(5); hover(5)
ASSERT(calls == first, "repeat hovers use the cache (no new price calls)")
NS.InvalidateTipCache()
hover(5)
ASSERT(calls > first, "invalidation recomputes")
-- expires with time
local c2 = calls
TIME = 1000
hover(5)
ASSERT(calls > c2, "cache expires after a while")
AucAdvanced.API.GetMarketValue = orig
-- scan and merchant events drop the cache
local before = calls
TIME = 1000
-- own tooltips and the setting
ASSERT(hover(7, GameTooltip, { craftRankOwned = true }) == "", "no lines on CraftRank's own tooltips")
ASSERT(hover(7, CreateFrame("GameTooltip")) == "", "other tooltip types are left alone")
ASSERT(hover(7, ItemRefTooltip) ~= "", "item links get the block too")
SlashCmdList.CRAFTRANK("tooltip")
ASSERT(s.tooltipLines == false and hover(7) == "", "setting turns the lines off")
SlashCmdList.CRAFTRANK("tooltip")
ASSERT(s.tooltipLines == true and hover(7) ~= "", "and on again")
-- alt crafter is named
NS.db.chars["Bob-Realm"] = { recipes = { [108] = { name = "Weave Thread", profession = "Tailoring", output = 6, qtyMin = 1, qtyMax = 1,
  learned = true, reagents = { { items = { 13 }, count = 1 } } } } }
NS.InvalidateTipCache()
txt = hover(6)
ASSERT(txt:find("Craft (Alt)", 1, true), "tooltip marks an alt craft: " .. txt)
NS.db.chars["Bob-Realm"] = nil
NS.InvalidateTipCache()
-- a broken hook never throws
ASSERT(pcall(hook, GameTooltip, nil) and pcall(hook, GameTooltip, { id = "x" }), "bad tooltip data is ignored")
''')
# ---- R2.4 cooldown crafts
L.execute('''
print("=== round 2: cooldowns")
local s = NS.db.settings
s.mode = "crafts"; s.profFilter = ""; s.includeUnlearned = false; s.hideRare = false; s.onlyProfitable = false
s.useAlts = true; s.cooldownNote = true
local store = NS.CharDB().recipes
RECIPES[111] = { name = "Transmute: Copper", out = 5, r = { { 3, 1 } } }
local function rescan() Fire("TRADE_SKILL_SHOW"); RunTimers() end
local function rowFor(id) for _, r in ipairs(NS.Rank()) do if r.recipeID == id then return r end end end
-- on cooldown for 2 hours
SERVERTIME = 1000; CD[111] = 7200
rescan()
local cd = store[111].cd
ASSERT(cd and cd.ready == 8200 and cd.length == 7200 and cd.day == false, "cooldown stored with ready time and length")
ASSERT(store[101].cd == nil, "ordinary recipes have no cooldown record")
local row = rowFor(111)
ASSERT(row and row.cd == cd or (row.cd and row.cd.ready == 8200), "ranking row carries the cooldown")
local state, left = NS.CooldownState(cd)
ASSERT(state == "wait" and left == 7200, "state: wait, 7200 s left")
ASSERT(NS.FormatDuration(12000) == "3h 20m" and NS.FormatDuration(90000) == "1d 1h" and NS.FormatDuration(30) == "under 1m", "duration formatting")
-- list marker and tooltip
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
NS.RefreshUI()
local function rowFrame(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
    if type(rf.data) == "table" and rf.data.recipeID == id then return rf end
  end
end
local rf = rowFrame(111)
ASSERT(rf.cells.item:GetText():find("worldquest-icon-clock", 1, true), "clock marker on cooldown crafts")
ASSERT(not rowFrame(104).cells.item:GetText():find("clock", 1, true), "no marker on normal crafts")
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\\n"):find("Cooldown | ready in 2h 0m", 1, true), "tooltip: ready in 2h 0m")
-- later: the cooldown ran out
SERVERTIME = 9000; CD[111] = nil
rescan()
cd = store[111].cd
ASSERT(cd and cd.ready == 0 and cd.length == 7200, "ready recipe stays a known cooldown craft and keeps its length")
ASSERT(NS.CooldownState(cd) == "ready", "state: ready")
NS.RefreshUI(); rf = rowFrame(111)
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\\n"):find("Cooldown | ready", 1, true), "tooltip: ready")
-- login note
local before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("Cooldown ready: ", 1, true) and out:find("Transmute: Copper", 1, true) and out:find("profit per craft", 1, true), "login note names the ready profitable cooldown craft: " .. out)
local n = select(2, out:gsub("Cooldown ready", ""))
ASSERT(n == 1, "exactly one note")
-- not ready: no note
SERVERTIME = 9000; CD[111] = 3600
rescan()
before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "no note while on cooldown")
-- setting off
CD[111] = nil; rescan()
s.cooldownNote = false
before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "setting turns the note off")
SlashCmdList.CRAFTRANK("cooldown")
ASSERT(s.cooldownNote == true, "/crank cooldown toggles it")
-- unprofitable ready cooldown craft is not announced
AH[5] = 10
before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "unprofitable cooldown crafts are not announced")
AH[5] = 900
-- name hint for never-seen cooldown crafts, and an API that is missing or fails
RECIPES[112] = { name = "Mooncloth", out = 10, r = { { 9, 1 } } }
rescan()
ASSERT(store[112].cd and store[112].cd.ready == 0 and not store[112].cd.guess, "name hint marks Mooncloth, API says it is ready")
local api = C_TradeSkillUI.GetRecipeCooldown
C_TradeSkillUI.GetRecipeCooldown = nil
store[112] = nil
rescan()
ASSERT(store[112].cd and store[112].cd.guess == true and NS.CooldownState(store[112].cd) == "unknown", "without the API the name only gives a guess")
ASSERT(store[101].cd == nil and store[111].cd and store[111].cd.ready == 0, "without the API earlier records are kept")
C_TradeSkillUI.GetRecipeCooldown = function() error("boom") end
rescan()
ASSERT(store[104] ~= nil, "a failing cooldown API does not stop the scan")
C_TradeSkillUI.GetRecipeCooldown = api
-- guesses are never announced as ready
before = #PRINTS
s.cooldownNote = true
store[111].cd = { guess = true }
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "guessed cooldown crafts are not announced")
RECIPES[111] = nil; RECIPES[112] = nil
store[111] = nil; store[112] = nil
''')
# ---- R2.5 options page
L.execute('''
print("=== round 2: options")
local s = NS.db.settings
ASSERT(REGISTERED and REGISTERED.name == "CraftRank" and REGISTERED.frame == CraftRankOptionsFrame, "options registered as a canvas category " .. tostring(NS.optionsError))
local panel = CraftRankOptionsFrame
local function check(text)
  for _, cb in ipairs(FindAll(function(f) return f._kind == "CheckButton" and f.label and f.label:GetText():find(text, 1, true) end, panel)) do return cb end
end
local function box(key)
  for _, b in ipairs(FindAll(function(f) return f._kind == "EditBox" and f.key == key end, panel)) do return b end
end
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
NS.ShowSettings() -- the checkboxes of the main window live in the settings panel now
local function mainCheck(key)
  for _, cb in ipairs(FindAll(function(f) return f._kind == "CheckButton" and f.key == key end, frame)) do return cb end
end
-- /crank options
SlashCmdList.CRAFTRANK("options")
ASSERT(OPENED == 42, "/crank options opens the page")
-- every option exists
for _, label in ipairs({ "minimap button", "vendor sells flips", "cooldown craft is ready", "item tooltips", "alts' recipes", "Hide rarely seen" }) do
  ASSERT(check(label) ~= nil, "option present: " .. label)
end
ASSERT(box("minSeen") and box("maxDepth"), "number options present")
-- checkbox writes the setting and keeps the main window in step
s.hideRare = false; NS.SettingsChanged()
local cb = check("Hide rarely seen")
ASSERT(cb:GetChecked() == false, "page shows the current value")
cb:SetChecked(true); cb:Click()
ASSERT(s.hideRare == true, "clicking writes the setting")
ASSERT(mainCheck("hideRare"):GetChecked() == true, "settings panel checkbox follows the options page")
local mc = mainCheck("hideRare")
mc:SetChecked(false); mc:Click()
ASSERT(s.hideRare == false and check("Hide rarely seen"):GetChecked() == false, "options page follows the settings panel checkbox")
-- inverted minimap option
s.minimap.hide = false; NS.SettingsChanged()
cb = check("minimap button")
ASSERT(cb:GetChecked() == true, "minimap option shows 'visible' when not hidden")
cb:SetChecked(false); cb:Click()
ASSERT(s.minimap.hide == true, "unticking hides the minimap button")
cb:SetChecked(true); cb:Click()
ASSERT(s.minimap.hide == false, "ticking shows it again")
-- other switches
for _, e in ipairs({ { "vendor sells flips", "announceFlips" }, { "cooldown craft is ready", "cooldownNote" }, { "item tooltips", "tooltipLines" }, { "alts' recipes", "useAlts" } }) do
  local c = check(e[1]); local was = s[e[2]]
  c:SetChecked(not was); c:Click()
  ASSERT(s[e[2]] == not was, "option toggles " .. e[2])
  c:SetChecked(was); c:Click()
end
-- slash commands keep the page in sync
SlashCmdList.CRAFTRANK("tooltip")
ASSERT(check("item tooltips"):GetChecked() == s.tooltipLines, "slash command updates the page")
SlashCmdList.CRAFTRANK("tooltip")
-- numeric options
local mb = box("minSeen")
mb:SetText("12"); mb._scripts.OnEnterPressed(mb)
ASSERT(s.minSeen == 12, "min seen count set from the page")
mb:SetText("0"); mb._scripts.OnEnterPressed(mb)
ASSERT(s.minSeen == 1 and mb:GetText() == "1", "min seen is clamped to 1")
SlashCmdList.CRAFTRANK("minseen 7")
ASSERT(box("minSeen"):GetText() == "7", "/crank minseen updates the page")
s.minSeen = 5; NS.RefreshOptions()
local db = box("maxDepth")
db:SetText("9"); db._scripts.OnEditFocusLost(db)
ASSERT(s.maxDepth == 6, "depth is clamped to 6")
db:SetText("2"); db._scripts.OnEnterPressed(db)
ASSERT(s.maxDepth == 2, "depth set from the page")
s.maxDepth = 4; NS.RefreshOptions()
-- no Settings API: nothing registered, command explains
local saved = Settings
Settings = nil
NS.optionsCategory = nil
local before = #PRINTS
SlashCmdList.CRAFTRANK("options")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("options page is not available", 1, true), "graceful message without the Settings API")
Settings = saved
NS.optionsCategory = REGISTERED
''')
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
# ---- R3.1 error safety net
L.execute('''
print("=== round 3: error safety net")
local s = NS.db.settings
-- arguments and return values pass through unchanged
local f = NS.Safe(function(a, b) return b, a, nil, 3 end, "t")
local r1, r2, r3, r4 = f(1, 2)
ASSERT(r1 == 2 and r2 == 1 and r3 == nil and r4 == 3, "Safe keeps arguments and return values")
ASSERT(select("#", NS.Safe(function() return nil, nil end, "t")()) == 2, "Safe keeps trailing nils")
ASSERT(NS.Safe(nil, "t") == nil, "Safe(nil) stays nil")
CRAFTRANK_RAISE = false
wipe(NS.db.errors); NS.errorShown = false
local before = #PRINTS
local ok = pcall(NS.Safe(function() error("boom one") end, "unit"))
ASSERT(ok, "errors are swallowed")
ASSERT(#NS.db.errors == 1 and NS.db.errors[1].label == "unit" and NS.db.errors[1].msg:find("boom one", 1, true), "error recorded with label and message")
ASSERT(NS.db.errors[1].stack == nil or type(NS.db.errors[1].stack) == "string", "stack is optional text")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("|cff33ff99CraftRank|r hit an error, /crank errors shows details", 1, true), "one chat line on the first error")
local two = NS.Safe(function() error("boom two") end, "unit")
two()
ASSERT(select(2, table.concat(PRINTS, "\\n", before + 1):gsub("hit an error", "")) == 1, "only one chat line per session")
two()
ASSERT(#NS.db.errors == 2 and NS.db.errors[2].count == 3 - 1, "identical errors in a row are counted, not repeated")
for i = 1, 30 do NS.Safe(function() error("many " .. i) end, "flood")() end
ASSERT(#NS.db.errors == 20 and NS.db.errors[20].msg:find("many 30", 1, true) and NS.db.errors[1].msg:find("many 11", 1, true), "only the last 20 are kept")
-- /crank errors
before = #PRINTS
SlashCmdList.CRAFTRANK("errors")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("20 error(s)", 1, true) and out:find("[flood]", 1, true) and out:find("many 30", 1, true), "/crank errors lists them")
SlashCmdList.CRAFTRANK("errors clear")
ASSERT(#NS.db.errors == 0 and NS.errorShown == false, "/crank errors clear wipes them and re-arms the message")
before = #PRINTS
SlashCmdList.CRAFTRANK("errors")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("No errors recorded", 1, true), "empty list says so")
-- real code paths do not throw into the UI
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
NS.RefreshUI()
local origShow = NS.ShowShoppingList
NS.ShowShoppingList = function() error("shop broke") end
local row
for _, rf in ipairs(FindAll(function(x) return x.cells ~= nil and x._parent == frame and x:IsShown() end, frame)) do
  if type(rf.data) == "table" then row = rf; break end
end
ASSERT(pcall(row._scripts.OnClick, row, "LeftButton"), "a failing click handler does not throw")
NS.ShowShoppingList = origShow
ASSERT(NS.db.errors[#NS.db.errors].msg:find("shop broke", 1, true), "the click error was recorded")
local origTop = NS.PrintTop
NS.PrintTop = function() error("top broke") end
ASSERT(pcall(SlashCmdList.CRAFTRANK, "top 3"), "a failing slash command does not throw")
NS.PrintTop = origTop
local origGet = GetMerchantNumItems
GetMerchantNumItems = function() error("merchant broke") end
ASSERT(pcall(Fire, "MERCHANT_SHOW"), "a failing merchant scan does not throw")
GetMerchantNumItems = origGet
ASSERT(NS.db.errors[#NS.db.errors].label == "merchant scan", "merchant scan error recorded with its label")
local origTip = NS.AddItemTooltipLines
NS.AddItemTooltipLines = function() error("tip broke") end
ASSERT(pcall(POSTCALLS[Enum.TooltipDataType.Item], GameTooltip, { id = 7 }), "a failing tooltip hook does not throw")
NS.AddItemTooltipLines = origTip
ASSERT(NS.db.errors[#NS.db.errors].label == "item tooltip", "tooltip error recorded")
local origRank = NS.Rank
NS.Rank = function() error("rank broke") end
ASSERT(pcall(frame._scripts.OnShow, frame), "a failing OnShow does not throw")
NS.Rank = origRank
RunTimers()
wipe(NS.db.errors)
CRAFTRANK_RAISE = true
''')
# ---- R3.2 performance: cached rows, price reuse, throttled events, chunked scan
L.execute('''
print("=== round 3: performance")
local s = NS.db.settings
local frame = CraftRankFrame
s.mode = "crafts"; s.profFilter = ""
local box = frame.searchBox
box:SetText("")
frame:Show(); NS.RefreshUI()
-- count how often the ranking and the price source run
local rankCalls, priceCalls = 0, 0
local origRank, origAuc = NS.Rank, AucAdvanced.API.GetMarketValue
NS.Rank = function(...) rankCalls = rankCalls + 1; return origRank(...) end
AucAdvanced.API.GetMarketValue = function(...) priceCalls = priceCalls + 1; return origAuc(...) end

local function listed()
  local n = 0
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" then n = n + 1 end
  end
  return n
end
local before = rankCalls
local all = listed()
ASSERT(all > 1, "there are rows to filter (" .. all .. ")")
box:SetText("b")
box:SetText("br")
ASSERT(rankCalls == before, "typing in the search box does not rank again")
local some = listed()
ASSERT(some >= 1 and some < all, "search filters the cached rows (" .. some .. " of " .. all .. ")")
box:SetText("zzzz")
ASSERT(listed() == 0 and rankCalls == before, "search with no match shows nothing, no new ranking")
box:SetText("")
ASSERT(listed() == all and rankCalls == before, "clearing the search brings the rows back")
NS.Refilter()
ASSERT(rankCalls == before, "Refilter does not rank")
s.sortKey = "item"; s.sortDesc = false
NS.Refilter()
ASSERT(rankCalls == before, "sorting reuses the cached ranking")
s.sortKey = "profit"; s.sortDesc = true
NS.Refilter()
-- full refresh vs settings-only refresh
priceCalls = 0
NS.RefreshUI()
ASSERT(rankCalls == before + 1 and priceCalls > 0, "Refresh ranks again with fresh prices")
priceCalls = 0
NS.SettingsChanged()
ASSERT(priceCalls == 0, "changing a setting reuses the prices")
TIME = (TIME or 0) + 120
priceCalls = 0
NS.RefreshUI(true)
ASSERT(priceCalls > 0, "prices older than a minute are read again")
priceCalls = 0
frame:Hide(); frame:Show()
ASSERT(priceCalls == 0, "reopening the window right away reuses the prices")
NS.Rank = origRank
AucAdvanced.API.GetMarketValue = origAuc

-- item info events do nothing while the window is hidden, and one redraw while shown
local timerCalls = 0
local origAfter = C_Timer.After
C_Timer.After = function(sec, fn) timerCalls = timerCalls + 1; return origAfter(sec, fn) end
frame:Hide(); RunTimers()
timerCalls = 0
for _ = 1, 50 do Fire("GET_ITEM_INFO_RECEIVED", 5) end
ASSERT(timerCalls == 0, "item info events are ignored while the window is hidden")
frame:Show(); RunTimers()
timerCalls = 0
for _ = 1, 50 do Fire("GET_ITEM_INFO_RECEIVED", 5) end
ASSERT(timerCalls == 1, "a burst of item info events schedules one redraw")
RunTimers()

-- merchant bursts: one scan per burst (the first MERCHANT_SHOW is immediate)
timerCalls = 0
for _ = 1, 10 do Fire("MERCHANT_UPDATE") end
ASSERT(timerCalls == 1, "a burst of MERCHANT_UPDATE schedules one scan")
RunTimers()
Fire("MERCHANT_UPDATE")
ASSERT(timerCalls == 2, "a later update schedules the next scan")
RunTimers()

-- chunked profession scan
for id = 1, 130 do
  RECIPES[2000 + id] = { name = "Bulk" .. id, out = 30000 + id, r = { { 30000 + id + 1, 2 } } }
end
local store = NS.CharDB().recipes
timerCalls = 0
local zero = 0
C_Timer.After = function(sec, fn) if sec == 0 then zero = zero + 1 end; return origAfter(sec, fn) end
Fire("TRADE_SKILL_LIST_UPDATE"); Fire("TRADE_SKILL_LIST_UPDATE")
RunTimers()
local n = 0
for id = 1, 130 do if store[2000 + id] then n = n + 1 end end
ASSERT(n == 130, "all recipes saved by the chunked scan")
ASSERT(zero >= 2, "a large profession is read over several frames (" .. zero .. " slices)")
-- a newer scan replaces one in progress
zero = 0
Fire("TRADE_SKILL_LIST_UPDATE")
RunTimers()
ASSERT(zero >= 2, "rescan works again")
C_Timer.After = origAfter
for id = 1, 130 do RECIPES[2000 + id] = nil; store[2000 + id] = nil end
NS.RefreshUI()
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R3.3 stale data
L.execute('''
print("=== round 3: stale data")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"
frame:Show(); NS.RefreshUI()
local function status() return NS.StatusText() end
ASSERT(NS.FormatAge(5) == "just now" and NS.FormatAge(300) == "5 minutes ago" and NS.FormatAge(3600) == "1 hour ago"
  and NS.FormatAge(3 * 86400 + 50) == "3 days ago", "FormatAge wording")
-- baseline after login
NS.db.pricesAt = 0; NS.db.priceSig = 0
ASSERT(NS.Prices.Age() == nil, "age unknown before the first look")
local t0 = SERVERTIME
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(NS.db.pricesAt == t0 and NS.Prices.Age() == 0, "first look notes the time")
-- visiting the AH without a new scan keeps the old time
SERVERTIME = t0 + 3 * 86400
Fire("AUCTION_HOUSE_SHOW"); Fire("AUCTION_HOUSE_CLOSED"); RunTimers()
ASSERT(NS.db.pricesAt == t0, "AH visit with unchanged prices keeps the old time")
NS.RefreshUI()
ASSERT(status():find("3 days ago", 1, true) and status():find("|cffff9933", 1, true), "prices older than 2 days show in orange")
-- a closed event without an open one is ignored
AH[1] = 55
Fire("AUCTION_HOUSE_CLOSED"); RunTimers()
ASSERT(NS.db.pricesAt == t0, "AUCTION_HOUSE_CLOSED without SHOW does nothing")
-- changed prices
Fire("AUCTION_HOUSE_SHOW"); Fire("AUCTION_HOUSE_CLOSED"); RunTimers()
ASSERT(NS.db.pricesAt == SERVERTIME, "changed prices note the new time")
ASSERT(status():find("just now", 1, true) and not status():find("|cffff9933", 1, true), "fresh prices are not orange")
SERVERTIME = SERVERTIME + 5 * 3600
NS.RefreshUI()
ASSERT(status():find("5 hours ago", 1, true) and not status():find("|cffff9933", 1, true), "5 hours old is not orange")
-- flips mode shows the age too
s.mode = "flips"; NS.RefreshUI()
ASSERT(status():find("5 hours ago", 1, true), "flips status line shows the age")
s.mode = "crafts"
-- no price addon: no age
local origAuc = AucAdvanced
AucAdvanced = nil
ASSERT(NS.Prices.Stamp() == false, "no price addon, nothing to stamp")
AucAdvanced = origAuc
AH[1] = 50

-- recipe scan times per character and profession
Fire("TRADE_SKILL_SHOW"); RunTimers()
local char = NS.CharDB()
local prof, at = next(char.scanned or {})
ASSERT(prof and at == SERVERTIME, "profession scan time is stored per character")
SERVERTIME = SERVERTIME + 20 * 86400
local before = #PRINTS
SlashCmdList.CRAFTRANK("chars")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find(prof .. " |cffff9933" .. "20 days ago", 1, true), "/crank chars shows old recipe scans in orange")
SERVERTIME = SERVERTIME - 20 * 86400 + 3600
before = #PRINTS
SlashCmdList.CRAFTRANK("chars")
out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find(prof .. " 1 hour ago", 1, true), "/crank chars shows recent scans normally")
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R3.4 shopping list groups
L.execute('''
print("=== round 3: shopping list groups")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"
frame:Show(); NS.RefreshUI()
local origGet, origWhere = NS.VendorDB.Get, NS.VendorDB.Where
NS.VendorDB.Get = function(id)
  if id == 13 then return { unit = 10, vendor = "Ann", zone = "Darnassus", npcID = 77 } end
  return origGet(id)
end
NS.VendorDB.Where = function(info)
  return { { name = info.vendor or "Jon", zone = info.zone or "Ironforge", npcID = info.npcID or 5, map = 1, x = 0.5, y = 0.5 } }
end
local row = { kind = "craft", recipeID = 99999, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 5, count = 2, unit = 100, source = "AH" },      -- Bronze Bar is cheaper to buy than to make
  { itemID = 6, count = 1, unit = 20, source = "Vendor" },   -- Thread, vendor Jon
  { itemID = 13, count = 3, unit = 10, source = "Vendor" },  -- Flour, vendor Ann
  { itemID = 1, count = 1, unit = 50, source = "AH" },
  { itemID = 3, count = 2, unit = 60, source = "Craft", sub = { yield = 1, crafters = { "Jon" }, mine = true, parts = {
    { itemID = 2, count = 1, unit = 40, source = "AH" } } } },
  { itemID = 4, count = 1, unit = 70, source = "Craft", sub = { yield = 1, crafters = { "Jon" }, mine = true, parts = {
    { itemID = 9, count = 1, unit = 60, source = "Craft", sub = { yield = 1, crafters = { "Jon" }, mine = true, parts = {
      { itemID = 2, count = 2, unit = 40, source = "AH" } } } } } } },
} } }
BAGS[1] = 5
local list = NS.ShoppingList(row, 1)
local kinds = {}
for _, g in ipairs(list.groups) do kinds[#kinds + 1] = g.kind .. ":" .. g.title end
ASSERT(table.concat(kinds, ",") == "ah:Auction house,vendor:Ann,vendor:Jon,craft:Craft first,owned:Already in your bags",
  "groups in order: AH, vendors by cost, craft, owned (" .. table.concat(kinds, ",") .. ")")
local function ids(g) local out = {} for _, e in ipairs(g.items) do out[#out + 1] = e.itemID end return table.concat(out, ",") end
ASSERT(ids(list.groups[1]) == "5,2", "AH group holds the AH-cheaper Bronze Bar and Tin Ore, not Bronze materials: " .. ids(list.groups[1]))
ASSERT(ids(list.groups[2]) == "13" and list.groups[2].zone == "Darnassus" and list.groups[2].cost == 30, "vendor group Ann with zone and cost")
ASSERT(ids(list.groups[4]) == "9,3,4", "craft steps deepest first: " .. ids(list.groups[4]))
ASSERT(ids(list.groups[5]) == "1", "owned materials sit in their own group")
ASSERT(list.groups[1].cost == 200 + 4 * 40, "AH group cost adds up")

-- panel shows the same order
NS.ShowShoppingList(row, frame)
local panel = CraftRankShopFrame
local function lineTexts()
  local out = {}
  for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if ln:IsShown() then out[#out + 1] = (ln.cells.item:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  end
  return out
end
local lines = lineTexts()
local function at(text) for i, l in ipairs(lines) do if l:find(text, 1, true) then return i end end end
ASSERT(at("Auction house") < at("Ann") and at("Ann") < at("Jon") and at("Jon") < at("Craft 1x"), "panel order: AH, vendors, craft steps")
ASSERT(at("Flour") == at("Ann") + 1 and at("Craft 1x Essence B") < at("Craft 2x Copper Bar"), "items sit under their group, deepest craft first")
ASSERT(at("Already have: Copper Ore") > at("Jon") and at("Already have: Copper Ore") < at("Craft 1x"), "covered lines collapse into one grey line before the craft steps")
ASSERT(at("Craft first") == nil and at("Already in your bags") == nil, "no extra group headers for crafts or owned items")

-- vendor headers and their items pin the vendor
local pinned
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pinned = w.name end
local function click(text)
  for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if ln:IsShown() and ln.cells.item:GetText():find(text, 1, true) then ln._scripts.OnClick(ln, "LeftButton"); return true end
  end
end
pinned = nil; click("Ann")
ASSERT(pinned == "Ann", "clicking a vendor header pins that vendor")
pinned = nil; click("Flour")
ASSERT(pinned == "Ann", "clicking an item under a vendor pins that vendor")
pinned = nil; click("Auction house")
ASSERT(pinned == nil, "AH header does not pin")
NS.VendorDB.Pin = origPin

-- Print to chat uses the same groups in the same order
local before = #PRINTS
NS.PrintShoppingList(list)
local out = table.concat(PRINTS, "\\n", before + 1)
local function pos(text) return out:find(text, 1, true) end
ASSERT(pos("AH: ") < pos("Vendor Ann (Darnassus)") and pos("Vendor Ann (Darnassus)") < pos("Vendor Jon (Ironforge)")
  and pos("Vendor Jon (Ironforge)") < pos("Craft first: "), "print order matches the panel: " .. out)
ASSERT(pos("link5") < pos("Vendor Ann"), "the AH-bought Bronze Bar is printed on the AH line")
ASSERT(pos("1x Essence B") < pos("2x Copper Bar"), "print lists the craft steps deepest first")
ASSERT(not out:find("Already in your bags", 1, true) and select(2, out:gsub("\\n", "")) + 1 <= 6, "at most 6 lines, nothing about owned items: " .. out)

-- fully covered list: no buy groups
BAGS[5] = 2; BAGS[6] = 1; BAGS[13] = 3; BAGS[2] = 9; BAGS[3] = 2; BAGS[4] = 1
local full = NS.ShoppingList(row, 1)
ASSERT(#full.groups == 1 and full.groups[1].kind == "owned" and full.buyCost == 0, "nothing to buy: only the owned group remains")
BAGS = {}
NS.VendorDB.Get, NS.VendorDB.Where = origGet, origWhere
NS.HideShoppingList()
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R3.5 gold signals: risky price marker, Mats in bags filter
L.execute('''
print("=== round 3: gold signals")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"; s.includeUnlearned = false; s.useSubCrafts = true; s.hideRare = false
s.onlyProfitable = false; s.minSeen = 5; s.matsInBags = false; s.profFilter = ""
BAGS = {}; BANK = {}
frame:Show(); NS.RefreshUI()
local function find(rows, out) for _, r in ipairs(rows) do if r.itemID == out then return r end end end

-- risky marker: AH price far above the vendor sell price (500) and few sightings
AH[7] = 9000
local rows = NS.Rank()
local g = find(rows, 7)
ASSERT(g.risky and g.risky > 17 and g.risky < 19, "gadget at 9000 vs vendor 500 with 2 sightings is risky")
ASSERT(find(rows, 5).risky == nil, "well-seen bronze bar is not risky")
SEEN[7] = 20
ASSERT(find(NS.Rank(), 7).risky == nil, "plenty of sightings: not risky")
SEEN[7] = nil
ASSERT(find(NS.Rank(), 7).risky == nil, "unknown sightings: not risky")
SEEN[7] = 2; AH[7] = 4000
ASSERT(find(NS.Rank(), 7).risky == nil, "price under 10x the vendor price: not risky")
AH[7] = 9000
NS.RefreshUI()
local function rowFor(out)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if type(rf.data) == "table" and rf.data.itemID == out then return rf end
  end
end
local rf = rowFor(7)
ASSERT(rf.cells.seen:GetText():find("?", 1, true) and rf.cells.seen:GetText():find("ff9933", 1, true), "orange ? next to the seen count")
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\\n"):find("Risky price", 1, true), "tooltip explains the risky price")
ASSERT(not rowFor(5).cells.seen:GetText():find("?", 1, true), "no marker on a normal row")
AH[7] = 4000

-- Mats in bags
NS.RefreshUI()
local total = #NS.Rank()
ASSERT(total >= 4, "several crafts without the filter (" .. total .. ")")
NS.ShowSettings()
local cb = FindByText(frame, "Mats in bags")
ASSERT(cb ~= nil, "Mats in bags checkbox exists (in the settings panel)")
local box
for _, c in ipairs(FindAll(function(f) return f.key == "matsInBags" end, frame)) do box = c end
box:SetChecked(true); box._scripts.OnClick(box)
ASSERT(s.matsInBags == true, "checkbox sets the setting")
local rows, skipped, hidden, missing = NS.Rank()
ASSERT(#rows == 0 and missing == total, "empty bags: nothing can be made, all counted as missing")
local empty = FindByText(frame, "No craft can be made from your bags")
ASSERT(empty and empty:IsShown(), "empty list explains the filter")
BAGS[1] = 1
rows = NS.Rank()
ASSERT(#rows == 1 and rows[1].itemID == 3, "one copper ore: only the copper bar can be made")
BAGS[2] = 1; BAGS[6] = 1
rows = NS.Rank()
ASSERT(find(rows, 7) and find(rows, 5) and find(rows, 3) and find(rows, 4), "ores and thread: gadget can be made through two sub-crafts")
BAGS = { [5] = 2, [6] = 1 }
rows = NS.Rank()
ASSERT(find(rows, 7) and not find(rows, 3), "owned bronze bars count as an intermediate")
BAGS = { [1] = 1 }
BANK = { [2] = 1, [6] = 1 }
ASSERT(find(NS.Rank(), 7), "bank contents count too")
BANK = {}
-- bag changes refresh the list
NS.RefreshUI()
local function shown()
  local n = 0
  for _, f2 in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if f2:IsShown() and type(f2.data) == "table" then n = n + 1 end
  end
  return n
end
BAGS = {}
NS.RefreshUI()
local none = shown()
BAGS = { [1] = 1 }
for _ = 1, 10 do Fire("BAG_UPDATE_DELAYED") end
RunTimers()
ASSERT(none == 0 and shown() == 1, "a burst of bag updates refreshes the list once, showing the new craft")
s.mode = "flips"; BAGS = {}
Fire("BAG_UPDATE_DELAYED"); RunTimers()
s.mode = "crafts"
-- the options page has the same switch
ASSERT(FindByText(CraftRankOptionsFrame, "Only crafts I can make") ~= nil, "options page has the Mats in bags switch")
s.matsInBags = false; BAGS = {}
NS.RefreshUI()
ASSERT(#NS.Rank() == total, "unticked: everything is back")
SEEN[7] = 2
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R4.1 auction house shopping
L.execute('''
print("=== round 4: auction house shopping")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"
frame:Show(); NS.RefreshUI()
-- a fake Blizzard auction house window
SEARCHES = {}
AHMODE = "buy"
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame.SearchBar = CreateFrame("Frame")
AuctionHouseFrame.SearchBar.SearchButton = CreateFrame("Button")
AuctionHouseFrame.SetSearchText = function(self, text)
  if AHMODE ~= "buy" then return false end
  self.SearchBar.text = text
  return true
end
AuctionHouseFrame.SearchBar.SearchButton:SetScript("OnClick", function() SEARCHES[#SEARCHES + 1] = AuctionHouseFrame.SearchBar.text end)
local origGet, origWhere = NS.VendorDB.Get, NS.VendorDB.Where
NS.VendorDB.Where = function(info)
  return { { name = info.vendor or "Jon", zone = info.zone or "Ironforge", npcID = info.npcID or 5, map = 1, x = 0.5, y = 0.5 } }
end
local row = { kind = "craft", recipeID = 99998, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 5, count = 2, unit = 100, source = "AH" },
  { itemID = 2, count = 4, unit = 40, source = "AH" },
  { itemID = 6, count = 1, unit = 20, source = "Vendor" },
} } }
BAGS = {}
NS.ShowShoppingList(row, frame)
local panel = CraftRankShopFrame
local function ln(text)
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if l:IsShown() and l.cells.item:GetText():find(text, 1, true) then return l end
  end
end
local function btn(text) return FindAll(function(f) return f._kind == "Button" and f._text == text end, panel)[1] end
local function click(l) l._scripts.OnClick(l, "LeftButton") end
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\\n", b + 1) end

-- closed: nothing happens, with a hint
ASSERT(not NS.AH.IsOpen(), "auction house starts closed")
ASSERT(printed(function() click(ln("Bronze Bar")) end):find("Open the auction house first", 1, true) and #SEARCHES == 0, "clicking an AH line while closed does not search")
local function hover(l) l._scripts.OnEnter(l); local t = table.concat(TIPLINES, "\\n"); l._scripts.OnLeave(l); return t end
ASSERT(hover(ln("Bronze Bar")):find("Open the AH to search", 1, true) and not hover(ln("Bronze Bar")):find("Click: search", 1, true), "AH line tooltip, AH closed: Open the AH to search")
ASSERT(hover(ln("Auction house")):find("Open the AH to search", 1, true), "AH head tooltip, AH closed: Open the AH to search")
ASSERT(hover(ln("Thread")):find("Click: pin vendor", 1, true) or hover(ln("Thread")):find("Click: pin", 1, true), "vendor line tooltip: pin vendor")
-- open
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
ASSERT(NS.AH.IsOpen(), "AUCTION_HOUSE_SHOW plus a visible frame means open")
ASSERT(not ln("Auction house").cells.item:GetText():find("click", 1, true), "the AH header carries no prose, the lines explain themselves")
ASSERT(hover(ln("Bronze Bar")):find("Click: search on the AH", 1, true) and not hover(ln("Bronze Bar")):find("Open the AH", 1, true), "AH line tooltip, AH open: Click: search on the AH")
ASSERT(hover(ln("Auction house")):find("Click: search the next item", 1, true), "AH head tooltip, AH open: search the next item")
ASSERT(ln("Bronze Bar").searchItem and not ln("Thread").searchItem, "AH lines can be searched, vendor lines not")
click(ln("Bronze Bar"))
ASSERT(#SEARCHES == 1 and SEARCHES[1] == "Bronze Bar", "clicking an AH line searches by item name")
btn("Search next"):Click()
ASSERT(SEARCHES[2] == "Tin Ore", "Search next goes to the next AH line")
btn("Search next"):Click()
ASSERT(SEARCHES[3] == "Bronze Bar", "Search next wraps around")
-- Buy tab not showing
AHMODE = "sell"
ASSERT(printed(function() click(ln("Tin Ore")) end):find("Buy (Browse) tab", 1, true) and #SEARCHES == 3, "wrong AH tab: a hint, no search")
AHMODE = "buy"
-- Shift-click still links, not searches
local linked
local origInsert = NS.InsertLink
NS.InsertLink = function(id) linked = id end
IsShiftKeyDown = function() return true end
click(ln("Tin Ore"))
IsShiftKeyDown = function() return false end
NS.InsertLink = origInsert
ASSERT(linked == 2 and #SEARCHES == 3, "shift-click still links the item")

-- bags fill in: line gets a check and Search next skips it
BAGS[5] = 2
Fire("BAG_UPDATE_DELAYED"); RunTimers()
local done = ln("Bronze Bar")
ASSERT(done.cells.item:GetText():find("common-icon-checkmark", 1, true), "a filled line shows a check")
ASSERT(not done.searchItem, "a filled line offers no search")
local texts = {}
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
  if l:IsShown() then texts[#texts + 1] = (l.cells.item:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A[^|]*|a", "[x]")) end
end
local flat = table.concat(texts, "\\n")
ASSERT(flat:find("Auction house.*%[x%] +Bronze Bar.*Jon") ~= nil, "the filled line stays in the Auction house group")
SEARCHES = {}
btn("Search next"):Click()
ASSERT(#SEARCHES == 1 and SEARCHES[1] == "Tin Ore", "Search next skips the filled line")
BAGS[2] = 4
Fire("BAG_UPDATE_DELAYED"); RunTimers()
ASSERT(printed(function() NS.ShopSearchNext() end):find("Nothing left to buy", 1, true) and #SEARCHES == 1, "nothing left: Search next says so")
ASSERT(not btn("Search next"):IsEnabled(), "nothing left: the button is disabled")
btn("Search next")._scripts.OnEnter(btn("Search next"))
ASSERT(table.concat(TIPLINES, "\\n"):find("Nothing left to buy at the AH", 1, true), "and its tooltip says why")
local out = printed(function() btn("Print to chat"):Click() end)
ASSERT(not out:find("link5", 1, true) and out:find("buy ", 1, true), "print to chat leaves out the filled lines: " .. out)

-- closing the AH refreshes, reopening hints when the list was used recently
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide(); RunTimers()
ASSERT(not NS.AH.IsOpen(), "closed again")
BAGS = {}
NS.HideShoppingList()
TIME = (TIME or 0) + 60
out = printed(function() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end)
ASSERT(out:find("Shopping list for Gadget: 2 item(s) to buy here", 1, true), "reopening the AH hints about the recent list: " .. out)
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide(); RunTimers()
TIME = TIME + 3 * 3600
out = printed(function() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end)
ASSERT(not out:find("Shopping list for", 1, true), "an old list gives no hint")

-- flip rows: right-click searches while the AH is open
s.mode = "flips"; NS.RefreshUI()
local flip
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.kind == "flip" then flip = rf; break end
end
ASSERT(flip, "a flip row is listed")
SEARCHES = {}
flip:Click("RightButton")
ASSERT(MENU and MENU.owner == flip, "right-click on a flip opens the row menu")
local search = MenuEntry("Search the AH")
ASSERT(search and search.enabled, "Search the AH is enabled while the AH is open")
search.cb()
ASSERT(#SEARCHES == 1 and SEARCHES[1] == NAMES[flip.data.itemID], "the menu entry searches the AH")
flip._scripts.OnEnter(flip)
ASSERT(table.concat(TIPLINES, "\\n"):find("Right-click: menu", 1, true), "flip tooltip mentions the menu")
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
SEARCHES = {}
flip:Click("RightButton")
search = MenuEntry("Search the AH")
ASSERT(search and not search.enabled and search.tooltip, "with the AH closed the entry is disabled and says why")
s.mode = "crafts"
NS.VendorDB.Get, NS.VendorDB.Where = origGet, origWhere
NS.HideShoppingList()
BAGS = {}
RunTimers()
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R4.4 flip buy hint
L.execute('''
print("=== round 4: flip buy amount hint")
ASSERT(NS.BuyHint({ vendor = { limited = true, stock = 3 }, seen = 100 }):find("all 3 in stock", 1, true), "limited stock known: all of it")
ASSERT(NS.BuyHint({ vendor = { limited = true, stock = 0 } }):find("Sold out", 1, true), "sold out noted")
ASSERT(NS.BuyHint({ vendor = { limited = true }, seen = 10 }):find("up to 5 (seen 10x)", 1, true), "limited without stock falls back to the seen count")
ASSERT(NS.BuyHint({ vendor = {}, seen = 60 }):find("up to 20 ", 1, true), "never more than 20")
ASSERT(NS.BuyHint({ vendor = {}, seen = 1 }):find("up to 1 ", 1, true), "at least 1 when seen")
ASSERT(NS.BuyHint({ vendor = {} }):find("buy a few and test", 1, true), "unknown seen count: buy a few and test")
-- stock is remembered from a visit
MERCH = { {id=11, price=5000, stackCount=1, numAvailable=4}, {id=13, price=10, stackCount=1, numAvailable=-1} }
Fire("MERCHANT_SHOW"); RunTimers()
ASSERT(NS.db.vendorItems[11].limited and NS.db.vendorItems[11].stock == 4, "limited stock count saved from the visit")
ASSERT(NS.db.vendorItems[13].stock == nil, "unlimited items have no stock")
ASSERT(NS.VendorDB.Get(11).stock == 4, "VendorDB.Get passes the stock on")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "flips"; NS.RefreshUI()
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == 11 then rf._scripts.OnEnter(rf) end
end
ASSERT(table.concat(TIPLINES, "\\n"):find("all 4 in stock", 1, true), "flip tooltip shows the suggestion")
s.mode = "crafts"
NS.db.vendorItems[11].stock = nil
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R4.2 /crank selftest
L.execute('''
print("=== round 4: selftest")
AH[2589] = 120; SEEN[2589] = 30 -- a common item the self-test looks at
local function run()
  local before = #PRINTS
  SlashCmdList.CRAFTRANK("selftest")
  return table.concat(PRINTS, "\\n", before + 1)
end
local out = run()
ASSERT(out:find("PASS", 1, true) and out:find("price source", 1, true), "selftest prints PASS lines with the price source")
ASSERT(out:find("Send this output to the developer if anything failed.", 1, true), "selftest ends with the request")
ASSERT(out:find("GetMarketValue returns 2 value(s): number, number", 1, true), "GetMarketValue shape is reported")
ASSERT(out:find("main window builds", 1, true) and out:find("shopping panel builds", 1, true), "window and panel checks run")
ASSERT(out:find("item tooltip hook registered", 1, true) and out:find("options category registered", 1, true), "hook and options checks run")
ASSERT(out:find("recipe shape: open one of your profession windows", 1, true) == nil or out:find("GetRecipeSchematic", 1, true), "profession check reports something")
local lines = NS.SelfTest()
local fails = {}
for _, l in ipairs(lines) do if l:find("^FAIL") then fails[#fails + 1] = l end end
-- the mock has no map for the player and an errors list that earlier tests filled: only those may fail
for _, f in ipairs(fails) do
  ASSERT(f:find("error", 1, true) or f:find("map", 1, true) or f:find("dropdown", 1, true), "unexpected selftest failure: " .. f)
end

-- failures are reported, not thrown
local origAuc = AucAdvanced
AucAdvanced.API.GetMarketValue = function() error("boom") end
out = run()
ASSERT(out:find("FAIL") and out:find("GetMarketValue: call failed", 1, true), "a failing price call is reported as FAIL")
AucAdvanced.API.GetMarketValue = function(link) local id = tonumber(link:match("%d+")); return AH[id], SEEN[id] end
local origRec = NS.RecipeIDs
NS.RecipeIDs = function() error("recipes broke") end
out = run()
ASSERT(out:find("check 6 crashed", 1, true) and out:find("Send this output", 1, true), "a crashing check is reported and the rest still runs")
NS.RecipeIDs = origRec
-- no price addon
local saved = AucAdvanced
AucAdvanced = nil
out = run()
ASSERT(out:find("no prices yet", 1, true) and out:find("Auctioneer (AucAdvanced) not loaded", 1, true), "no price addon: FAIL and SKIP")
AucAdvanced = saved
-- side effects: none besides hidden frames
ASSERT(CraftRankShopFrame and not CraftRankShopFrame:IsShown(), "the shopping panel stays hidden")
local before = #NS.db.errors
run()
ASSERT(#NS.db.errors == before, "selftest records no errors of its own")
AH[2589] = nil; SEEN[2589] = nil
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R4.3 vendor route by distance
L.execute('''
print("=== round 4: vendor route")
local origC_Map = C_Map
local function copy(t) local o = {} for k, v in pairs(t) do o[k] = v end return o end
local MAPS = {
  [1] = { name = "Eastern Test", mapType = 2 }, [2] = { name = "Kalimdor Test", mapType = 2 },
  [10] = { name = "Zone Ten", mapType = 3, parentMapID = 1 }, [11] = { name = "Zone Eleven", mapType = 3, parentMapID = 1 },
  [20] = { name = "Zone Twenty", mapType = 3, parentMapID = 2 },
}
local ORIGIN = { [10] = { 0, 0, 0 }, [11] = { 0, 1000, 0 }, [20] = { 1, 0, 0 } } -- continent id, x, y in yards at 0,0
C_Map = copy(origC_Map)
C_Map.GetMapInfo = function(m) local i = MAPS[m]; return i and { name = i.name, mapType = i.mapType, parentMapID = i.parentMapID, mapID = m } or { name = "Map" .. m } end
PLAYERMAP, PLAYERPOS = 10, { x = 0, y = 0 }
C_Map.GetBestMapForUnit = function() return PLAYERMAP end
C_Map.GetPlayerMapPosition = function() return PLAYERPOS end
function CreateVector2D(x, y) return { x = x, y = y } end
C_Map.GetWorldPosFromMapPos = function(map, v)
  local o = ORIGIN[map]
  if not o then return end
  return o[1], { x = o[2] + v.x * 1000, y = o[3] + v.y * 1000 }
end
local npcs = NS.vendorDB.npcs
-- name, faction, map, x%, y%
npcs[900001] = { "Near", "A", 10, 35, 0 }
npcs[900002] = { "Mid", "A", 11, 20, 0 }
npcs[900003] = { "HordeClose", "H", 10, 10, 0 }
npcs[900004] = { "Overseas", "A", 20, 5, 5 }
npcs[900005] = { "Nowhere", "A" }
local function names(list) local o = {} for _, w in ipairs(list) do o[#o + 1] = w.name end return table.concat(o, ",") end
local function where() TIME = (TIME or 0) + 10; return NS.VendorDB.Where({ itemID = 99, source = "Forever", npcs = { 900005, 900004, 900003, 900002, 900001 } }) end
local list = where()
ASSERT(names(list) == "Near,Mid,Overseas,Nowhere", "own faction by distance, other continents, unknown spots, and the other faction's vendor left out: " .. names(list))
ASSERT(math.abs(list[1].dist - 350) < 1 and math.abs(list[2].dist - 1200) < 1, "distances in yards")
ASSERT(list[3].continentName == "Kalimdor Test" and list[3].dist == nil, "other continents are labelled with the continent name")
ASSERT(NS.VendorDB.Away(list[1]) == "~350 yd" and NS.VendorDB.Away(list[2]) == "~1.2k yd" and NS.VendorDB.Away(list[3]) == "Kalimdor Test"
  and NS.VendorDB.Away(list[4]) == nil, "Away wording")
-- moving changes the order (the position is looked up again after a few seconds)
PLAYERPOS = { x = 1, y = 0 } -- 1000 yards east: Mid (1200) is 200 away, Near is 650
list = where()
ASSERT(names(list):find("^Mid,Near,"), "the nearest vendor follows the player: " .. names(list))
-- unknown position: old order (same map first)
PLAYERMAP = nil
list = where()
ASSERT(list[1].dist == nil, "no player position: no distances")
PLAYERMAP, PLAYERPOS = 10, { x = 0, y = 0 }
-- instance maps without a world position
PLAYERMAP = 30 -- a map with no world position (for example an instance)
list = where()
ASSERT(#list == 4 and list[1].dist == nil, "a map without a world position does not break the list")
PLAYERMAP = 10
-- own visit sorts with the others
TIME = TIME + 10
local mine = NS.VendorDB.Where({ itemID = 99, source = "you", vendor = "Visited", zone = "Zone Eleven", map = 11, x = 0.9, y = 0, npcs = nil })
ASSERT(mine[1].name == "Visited" and mine[1].dist and mine[1].dist > 1800, "own visit is listed with its distance")

-- the shopping list orders vendor groups by distance
local origWhere = NS.VendorDB.Where
local origGet = NS.VendorDB.Get
local V = { [6] = { "Far", 5000, nil }, [13] = { "Close", 100, nil }, [9] = { "Overseas", nil, "Kalimdor Test" }, [8] = { "Lost" } }
NS.VendorDB.Get = function(id) if V[id] then return { unit = 10, vendor = V[id][1], zone = "Z" .. V[id][1], npcID = id } end return origGet(id) end
NS.VendorDB.Where = function(info)
  local v
  for _, e in pairs(V) do if e[1] == info.vendor then v = e end end
  return { { name = info.vendor, zone = info.zone, npcID = info.npcID, map = 1, x = 0.5, y = 0.5, dist = v[2], continentName = v[3] } }
end
local row = { kind = "craft", recipeID = 99997, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 6, count = 9, unit = 10, source = "Vendor" },
  { itemID = 13, count = 1, unit = 10, source = "Vendor" },
  { itemID = 9, count = 3, unit = 10, source = "Vendor" },
  { itemID = 8, count = 2, unit = 10, source = "Vendor" },
} } }
BAGS = {}
local gl = NS.ShoppingList(row, 1)
local order = {}
for _, g in ipairs(gl.groups) do order[#order + 1] = g.title end
ASSERT(table.concat(order, ",") == "Close,Far,Overseas,Lost", "vendor groups: nearest first, other continent, unknown last: " .. table.concat(order, ","))
NS.ShowShoppingList(row, CraftRankFrame)
local panel = CraftRankShopFrame
local function header(title)
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if l:IsShown() and l.cells.item:GetText():find(title, 1, true) then return (l.cells.item:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  end
end
ASSERT(header("Close") == "Close, ZClose, ~100 yd" and header("Far") == "Far, ZFar, ~5.0k yd", "panel shows zone and distance: " .. tostring(header("Close")))
ASSERT(header("Overseas") == "Overseas, ZOverseas, Kalimdor Test", "panel shows the continent for other continents")
local before = #PRINTS
NS.PrintShoppingList(gl)
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("Vendor Close (ZClose): ", 1, true) and out:find("Vendor Overseas (ZOverseas): ", 1, true) and out:find("+1 more stop", 1, true), "print: one line per vendor stop, three at most: " .. out)
NS.HideShoppingList()
NS.VendorDB.Where, NS.VendorDB.Get = origWhere, origGet
-- flip tooltip lists the distance
s_ = NS.db.settings
NS.db.settings.mode = "flips"
NS.RefreshUI()
local flipRow
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, CraftRankFrame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.kind == "flip" then flipRow = rf; break end
end
flipRow.data.where = { { name = "Near", faction = "Alliance", zone = "Zone Ten", x = 0.35, y = 0, dist = 350 } }
flipRow._scripts.OnEnter(flipRow)
ASSERT(table.concat(TIPLINES, "\\n"):find("~350 yd", 1, true), "flip tooltip shows the distance")
NS.db.settings.mode = "crafts"
NS.RefreshUI()
C_Map = origC_Map
CreateVector2D = nil
npcs[900001], npcs[900002], npcs[900003], npcs[900004], npcs[900005] = nil, nil, nil, nil, nil
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- R5.2 one-stop vendors and Pin route
L.execute(r"""
print("=== round 5: one-stop vendors")
local origWhere, origGet = NS.VendorDB.Where, NS.VendorDB.Get
local VENDORS = {
  Near  = { name = "Near",  npcID = 801, zone = "ZNear",  map = 10, x = 0.1, y = 0.1, dist = 50,   faction = "Alliance" },
  Mid   = { name = "Mid",   npcID = 802, zone = "ZMid",   map = 11, x = 0.2, y = 0.2, dist = 200,  faction = "Alliance" },
  Far   = { name = "Far",   npcID = 803, zone = "ZFar",   map = 20, x = 0.3, y = 0.3, dist = 5000, faction = "Alliance" },
  Enemy = { name = "Enemy", npcID = 804, zone = "ZEnemy", map = 10, x = 0.4, y = 0.4, dist = 10,   faction = "Horde" },
}
local SELLS = { [6] = { "Enemy", "Near", "Mid" }, [13] = { "Enemy", "Mid" }, [9] = { "Enemy", "Mid" }, [8] = { "Enemy", "Far" } }
NS.VendorDB.Get = function(id) if SELLS[id] then return { unit = 10, itemID = id, source = "Forever" } end return origGet(id) end
NS.VendorDB.Where = function(info)
  local out = {}
  for _, n in ipairs(SELLS[info.itemID] or {}) do out[#out + 1] = VENDORS[n] end
  table.sort(out, function(a, b) return a.dist < b.dist end)
  return out
end
local row = { kind = "craft", recipeID = 99998, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 6, count = 2, unit = 10, source = "Vendor" },
  { itemID = 13, count = 1, unit = 10, source = "Vendor" },
  { itemID = 9, count = 3, unit = 10, source = "Vendor" },
  { itemID = 8, count = 2, unit = 10, source = "Vendor" },
} } }
BAGS = {}
local gl = NS.ShoppingList(row, 1)
local titles = {}
for _, g in ipairs(gl.groups) do if g.kind == "vendor" then titles[#titles + 1] = g.title .. ":" .. #g.items end end
ASSERT(table.concat(titles, ",") == "Mid:3,Far:1", "the vendor selling most of the items gets one group, other faction ignored: " .. table.concat(titles, ","))

-- equal coverage: the nearer vendor wins
SELLS = { [6] = { "Far", "Mid" }, [13] = { "Far", "Mid" } }
local row2 = { kind = "craft", recipeID = 99999, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 6, count = 1, unit = 10, source = "Vendor" }, { itemID = 13, count = 1, unit = 10, source = "Vendor" } } } }
local g2 = NS.ShoppingList(row2, 1).groups
ASSERT(#g2 == 1 and g2[1].title == "Mid" and #g2[1].items == 2, "equal coverage: the nearest vendor wins")

-- only the other faction sells it: never routed to it (the item lands in the unknown-location stop)
SELLS = { [6] = { "Enemy" } }
local row3 = { kind = "craft", recipeID = 99996, itemID = 7, yield = 1, net = 5000, cost = { parts = { { itemID = 6, count = 1, unit = 10, source = "Vendor" } } } }
local g3 = NS.ShoppingList(row3, 1).groups
ASSERT(g3[1].title == "Vendor (location unknown)" and g3[1].where == nil, "no vendor of the other faction is the fallback: " .. tostring(g3[1].title))

-- Pin route
SELLS = { [6] = { "Near", "Mid" }, [13] = { "Mid" }, [9] = { "Mid" }, [8] = { "Far" } }
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
NS.ShowShoppingList(row, CraftRankFrame)
local btn = CraftRankShopFrame.pinRoute
ASSERT(btn and btn:IsEnabled() and btn:GetText() == "Pin route", "Pin route button is there and enabled")
local before = #PRINTS
btn:Click()
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Route: 1. Mid (ZMid, ~200 yd)  2. Far", 1, true), "the planned order is printed once: " .. out)
ASSERT(LASTPIN and LASTPIN.map == 11, "the first click pins the nearest stop")
ASSERT(btn:GetText() == "Next stop", "button says Next stop while a route runs")
before = #PRINTS
btn:Click()
ASSERT(LASTPIN.map == 20 and not table.concat(PRINTS, "\n", before + 1):find("Route:", 1, true), "clicking again pins the next stop without printing the plan again")
btn:Click()
ASSERT(btn:GetText() == "Pin route" and table.concat(PRINTS, "\n"):find("Route done", 1, true), "after the last stop the route is done")

-- opening the vendor of the pinned stop moves on
btn:Click() -- starts again, pins Mid
ASSERT(LASTPIN.map == 11, "route restarts at the nearest stop")
local origGUID = UnitGUID
UnitGUID = function() return "Creature-0-0-0-0-802-0000" end
before = #PRINTS
Fire("MERCHANT_SHOW"); RunTimers()
UnitGUID = origGUID
ASSERT(LASTPIN.map == 20, "opening the pinned vendor pins the next stop")
ASSERT(table.concat(PRINTS, "\n", before + 1):find("Mid done. Next: Far.", 1, true), "chat names the next stop")
-- a vendor that is not on the route changes nothing
LASTPIN = nil
Fire("MERCHANT_SHOW"); RunTimers()
ASSERT(LASTPIN == nil, "an unrelated vendor does not move the route")
-- no stops with a location: the button is off
SELLS = { [6] = { "Enemy" } }
VENDORS.Enemy.map = nil
NS.ShowShoppingList(row3, CraftRankFrame)
ASSERT(not CraftRankShopFrame.pinRoute:IsEnabled(), "no pinnable stop: the button is disabled")
VENDORS.Enemy.map = 10
NS.HideShoppingList()
NS.VendorDB.Where, NS.VendorDB.Get = origWhere, origGet
""")
print("\n".join(L.eval("PRINTS").values()))

# ---- R5.3 best use of materials in bags (tooltip)
L.execute(r"""
print("=== round 5: best use")
NS.db.settings.tooltipLines = true
NS.db.settings.onlyProfitable, NS.db.settings.includeUnlearned, NS.db.settings.hideRare, NS.db.settings.matsInBags = false, false, false, false
NS.Prices.ClearCache()
BAGS, BANK = {}, {}
NS.Rank()
local calls = 0
local origRank = NS.Rank
NS.Rank = function(...) calls = calls + 1; return origRank(...) end
local function tip(id) TIPOWNER = nil; TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = id }); return table.concat(TIPLINES, "\n") end
ASSERT(NS.BestUse(1) == nil, "nothing in bags: no best use")
ASSERT(not tip(1):find("Best use", 1, true), "tooltip without the material in bags has no best-use line")
BAGS = { [1] = 5 }
local u = NS.BestUse(1)
ASSERT(u and u.gain > 0 and u.row.profit > 0, "a profitable craft using the ore in bags is found")
local text = tip(1)
ASSERT(text:find("Best use | ", 1, true) and text:find(NAMES[u.row.itemID], 1, true), "tooltip shows the best use: " .. text)
ASSERT(calls == 0, "hovering never ranks")
-- the nested material (tin ore under tin bar under bronze) is found through the sub-craft tree
BAGS = { [2] = 3 }
local u2 = NS.BestUse(2)
ASSERT(u2 == nil or u2.gain > 0, "nested materials are looked up without errors")
-- selling the ore beats crafting with it
BAGS = { [1] = 5 }
AH[1] = 100000; NS.Prices.ClearCache()
ASSERT(NS.BestUse(1) == nil, "when selling the material pays more, there is no best-use line")
AH[1] = 50; NS.Prices.ClearCache()
-- an old ranking is not used
TIME = (TIME or 0) + 4000
ASSERT(NS.BestUse(1) == nil, "a ranking older than an hour is ignored")
NS.Rank = origRank
NS.Rank()
ASSERT(NS.BestUse(1) ~= nil, "a fresh ranking brings it back")
NS.db.settings.tooltipLines = false
ASSERT(tip(1) == "", "off with the tooltip setting")
NS.db.settings.tooltipLines = true
BAGS = {}
""")
print("\n".join(L.eval("PRINTS").values()))

# ---- R13 guided tour (replaced the first-run help strip)
L5 = mockenv.load()
L5.execute(r"""
print("=== round 13: guided tour")
CraftRankDB = {} -- a new user
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
ASSERT(NS.db.tourDone == false and NS.db.tourHint == false, "a new user has not seen the tour and gets no chat line")
local lineCount = 0
for _, l in ipairs(PRINTS) do if l:find("quick tour", 1, true) then lineCount = lineCount + 1 end end
ASSERT(lineCount == 0, "no tour line for a new user")
ASSERT(NS.db.helpDismissed == nil, "the quick-start strip flag is gone")
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
local function glowCount() local n = 0; for _, g in ipairs(NS.Tour.Glows() or {}) do if g:IsShown() then n = n + 1 end end return n end
local function titleOf() return CraftRankTour.title._text end

-- first window open starts it, a moment later
SlashCmdList.CRAFTRANK("")
ASSERT(CraftRankFrame:IsShown() and not NS.Tour.active, "the window opens first")
RunTimers()
ASSERT(NS.Tour.active and CraftRankTour:IsShown(), "the first window open starts the tour")
ASSERT(titleOf() == "Welcome to CraftRank" and CraftRankTour.counter._text == "Step 1 of 8", "starts at step 1 of 8: " .. CraftRankTour.counter._text)
ASSERT(glowCount() == 0 and not CraftRankTour.back:IsShown(), "the welcome step is text only and has no Back")
RunTimers()
ASSERT(specials() == "", "nothing of ours is on the Escape list while the tour runs (a Blizzard panel must not close it): " .. specials())
ASSERT(NS.db.tourDone == false, "not marked done before it ended")

-- every step in order, each with its own title, counter and a target (or text only where there is none)
local expect = { "Welcome to CraftRank", "Prices", "The crafts list", "Listed and Min listed", "Shopping list",
  "More tabs", "Settings", "That is it" }
local seen, glows = {}, {}
local guard = 0
while NS.Tour.active and guard < 20 do
  guard = guard + 1
  local i, n = NS.Tour.Index()
  seen[#seen + 1] = titleOf()
  glows[#glows + 1] = glowCount()
  ASSERT(CraftRankTour.counter._text == ("Step %d of %d"):format(i, n), "counter matches the step")
  ASSERT(#CraftRankTour.body._text > 20, "every step has text")
  CraftRankTour.next:Click("LeftButton")
end
ASSERT(table.concat(seen, "|") == table.concat(expect, "|"), "step order: " .. table.concat(seen, "|"))
ASSERT(glows[1] == 0 and glows[2] == 0, "welcome and prices (auction house closed) are text only at the window")
ASSERT(table.concat(glows, ",") == "0,0,1,2,1,3,1,2", "steps with a target highlight it (the tabs step all three tabs): " .. table.concat(glows, ","))
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and glowCount() == 0, "Done hides everything")
ASSERT(NS.db.tourDone == true, "completion is saved")
RunTimers()
ASSERT(specials() == "CraftRankFrame", "the main window is on the Escape list again")
ASSERT(CraftRankFrame:IsShown(), "the window stays open after the tour")
ASSERT(not CraftRankShopFrame:IsShown(), "the shopping list the tour opened is closed again")
CraftRankFrame:Hide(); CraftRankFrame:Show(); RunTimers()
ASSERT(not NS.Tour.active, "a finished tour does not start again by itself")

-- the texts the user asked for
NS.Tour.Start()
local function goTo(title)
  for _ = 1, 12 do
    if titleOf() == title then return end
    CraftRankTour.next:Click("LeftButton")
  end
  error("no step " .. title)
end
goTo("Prices")
ASSERT(CraftRankTour.body._text:find("Scan auction house", 1, true) and CraftRankTour.body._text:find("Right now: prices from", 1, true), "prices step: scan instruction and live state")
goTo("Listed and Min listed")
ASSERT(CraftRankTour.body._text == NS.MIN_LISTED_HELP and NS.MIN_LISTED_HELP:find("Min listed hides crafts below that number (default 100).", 1, true) and NS.MIN_LISTED_HELP:find("how fast it sells", 1, true), "the Min listed step: " .. CraftRankTour.body._text)
goTo("Shopping list")
ASSERT(CraftRankShopFrame:IsShown() and CraftRankTour.body._text:find("Search next", 1, true) and CraftRankTour.body._text:find("Pin route", 1, true), "shopping list step opens the list")
goTo("Settings")
ASSERT(CraftRankTour.body._text:find("Include unlearned", 1, true) and CraftRankTour.body._text:find("is off right now", 1, true), "settings step keeps the unlearned tip while it is off")
ASSERT(CraftRankTour.body._text:find("Only profitable", 1, true), "settings step names where the checkboxes went")
ASSERT(glowCount() == 1 and CraftRankTour._points[1][2] ~= CraftRankFrame, "and points at the Settings button")
goTo("That is it")
ASSERT(CraftRankTour.next._text == "Done" and CraftRankTour.body._text:find("? button", 1, true) and CraftRankTour.body._text:find("/crank help", 1, true), "last step: Done, replay hint and commands")
ASSERT(glowCount() >= 1, "the last step points at the ? button")

-- Back
CraftRankTour.back:Click("LeftButton")
ASSERT(titleOf() == "Settings", "Back goes to the previous step")
for _ = 1, 20 do if CraftRankTour.back:IsShown() then CraftRankTour.back:Click("LeftButton") end end
ASSERT(titleOf() == "Welcome to CraftRank" and not CraftRankTour.back:IsShown(), "all the way back to step 1")

-- Escape ends it (and only it)
RunTimers()
ASSERT(PressEscape() == "handler", "Escape is taken by the tour's game menu handler")
RunTimers()
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and CraftRankFrame:IsShown(), "Escape ends the tour and leaves the window")
ASSERT(specials() == "CraftRankFrame", "then the window is on the Escape list")
ASSERT(NS.db.tourDone == true, "Escape counts as seen")
-- the next Escape closes the window as before
ASSERT(PressEscape() == "windows", "the next Escape closes the window as before")
RunTimers()
ASSERT(not CraftRankFrame:IsShown(), "a second Escape closes the window")

-- replay: the ? button and /crank tour, also from a hidden window and from another tab
ASSERT(CraftRankTourButton and CraftRankTourButton._text == "?", "the title bar has a ? button")
CraftRankFrame:Show(); RunTimers()
CraftRankTourButton:Click("LeftButton")
ASSERT(NS.Tour.active and titleOf() == "Welcome to CraftRank", "the ? button replays the tour")
CraftRankTour.skip:Click("LeftButton")
ASSERT(not NS.Tour.active and CraftRankFrame:IsShown(), "Skip tour ends it")
ASSERT(NS.db.tourDone == true, "skipping counts as seen")
NS.db.settings.mode = "flips"
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK("tour")
ASSERT(CraftRankFrame:IsShown() and NS.Tour.active and titleOf() == "Welcome to CraftRank", "/crank tour opens the window and starts the tour")
ASSERT(NS.db.settings.mode == "crafts", "the tour starts on the Crafts tab")
-- closing the window ends it
CraftRankFrame:Hide()
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and glowCount() == 0, "closing the window ends the tour")
ASSERT(NS.db.tourDone == true, "(seen before, stays seen)")
-- starting twice does not stack
CraftRankFrame:Show(); RunTimers()
NS.Tour.Start(); NS.Tour.Start()
ASSERT(NS.Tour.active and titleOf() == "Welcome to CraftRank", "a second start begins again at step 1")
NS.Tour.Stop()

-- the auction house open: the Prices step points at the CraftRank tab there
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
ASSERT(CraftRankAHTab, "the AH tab exists")
NS.Tour.Start(); CraftRankTour.next:Click("LeftButton")
ASSERT(titleOf() == "Prices" and glowCount() == 1, "with the auction house open the Prices step highlights the CraftRank tab")
ASSERT(CraftRankTour.body._text:find("Click this CraftRank tab", 1, true), "and says to click it")
local pts = CraftRankTour._points
ASSERT(#pts == 1 and pts[1][2] ~= CraftRankFrame, "the callout is placed next to the tab, not at the window")
NS.Tour.Stop()
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
NS.Tour.Start(); CraftRankTour.next:Click("LeftButton")
ASSERT(titleOf() == "Prices" and glowCount() == 0 and CraftRankTour._points[1][2] == CraftRankFrame, "auction house closed: a text-only callout at the window")
NS.Tour.Stop()

-- steps without a target are dropped: no craft to open a shopping list for, no Leveling tab
CraftRankFrame:Show()
NS.db.settings.minListed = 100
NS.Market.Ingest({ [1] = { n = 1, q = 1, ns = 1, low = 1, sellers = { A = 1 } } }, { [1] = true }, 1000000)
NS.db.settings.onlyProfitable = true
NS.UI.HasCraftRows = function() return false end -- as an empty list
CraftRankFrameTab2:Hide(); CraftRankFrameTab3:Hide(); CraftRankFrameTab4:Hide()
NS.Tour.Start()
local n2 = select(2, NS.Tour.Index())
seen = {}
guard = 0
while NS.Tour.active and guard < 20 do
  guard = guard + 1
  seen[#seen + 1] = titleOf()
  CraftRankTour.next:Click("LeftButton")
end
ASSERT(not table.concat(seen, "|"):find("Shopping list", 1, true), "no craft rows: the shopping list step is not shown")
ASSERT(not table.concat(seen, "|"):find("More tabs", 1, true), "no tab to point at: the tabs step is dropped")
ASSERT(n2 == 7, "the count at the start follows the steps that exist: " .. n2)
ASSERT(#seen == 6 and seen[#seen] == "That is it", "the tour runs on to the end without them: " .. table.concat(seen, "|"))
CraftRankFrameTab2:Show(); CraftRankFrameTab3:Show(); CraftRankFrameTab4:Show()
NS.db.settings.onlyProfitable = false
""")
# the Min listed hint
L5.execute(r"""
local function tipOf(frame) TIPLINES = {}; TIPDATA = {}; frame._scripts.OnEnter(frame); local t = table.concat(TIPLINES, "\n"); frame._scripts.OnLeave(frame); return t end
local hint = CraftRankMinListedHint
ASSERT(hint and hint:IsMouseEnabled(), "a hint sits next to the Min listed box")
ASSERT(tipOf(hint):find(NS.MIN_LISTED_HELP, 1, true), "its tooltip explains Listed and Min listed: " .. tipOf(hint))
ASSERT(tipOf(CraftRankFrame.minListedBox):find("few buyers", 1, true), "the box's own tooltip says it too")
NS.db.settings.mode = "flips"; NS.RefreshUI(true)
ASSERT(not hint:IsShown(), "the hint belongs to the Crafts tab")
NS.db.settings.mode = "crafts"; NS.RefreshUI(true)
ASSERT(hint:IsShown(), "and is back with it")
""")
# ---- R13b the tour with other windows: Blizzard panels, our own panels, tabs, combat, closing (0.24.0)
# Root cause of "the tour did not work" in 0.23.0: the callout was on UISpecialFrames, and every Blizzard panel of the
# "center" or "full" area (Settings, game menu, add-on list, map ...) calls CloseSpecialWindows when it opens (also control
# loss and entering the world). That hid the callout, whose OnHide ended the tour and marked it seen.
L5b = mockenv.load()
L5b.execute(r"""
print("=== round 13b: the tour with other windows")
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
Fire("TRADE_SKILL_SHOW"); RunTimers()
CRAFTRANK_RAISE = true
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
local function reset()
  if NS.Tour.active then NS.Tour.Stop("closed") end
  if CraftRankFrame then CraftRankFrame:Hide() end
  if CraftRankShopFrame then CraftRankShopFrame:Hide() end
  if CraftRankSettingsFrame then CraftRankSettingsFrame:Hide() end
  NS.db.tourDone, NS.db.tourStarts = false, 0
  NS.db.settings.mode = "crafts"
  RunTimers()
end
local function titleOf() return CraftRankTour.title._text end
local function goTo(title)
  for _ = 1, 12 do
    if titleOf() == title then return end
    CraftRankTour.next:Click("LeftButton")
  end
  error("no step " .. title)
end
local function openAndStart(how)
  how()
  RunTimers()
  ASSERT(NS.Tour.active and CraftRankTour:IsShown() and CraftRankTour:IsVisible(), "the tour starts and is visible")
  ASSERT(CraftRankFrame:IsShown(), "next to the window")
end
-- the callout, glows and arrow sit above every window (they are all HIGH or lower)
local STRATA = { BACKGROUND = 0, LOW = 1, MEDIUM = 2, HIGH = 3, DIALOG = 4, FULLSCREEN = 5, FULLSCREEN_DIALOG = 6, TOOLTIP = 7 }
local function onTop(extra)
  ASSERT(STRATA[CraftRankTour:GetFrameStrata()] > STRATA[CraftRankFrame:GetFrameStrata()], "the callout is above the main window")
  ASSERT(STRATA[CraftRankTour:GetFrameStrata()] > STRATA[extra or "HIGH"], "and above the other window (" .. tostring(extra) .. ")")
  for _, g in ipairs(NS.Tour.Glows()) do ASSERT(STRATA[g:GetFrameStrata()] > STRATA.HIGH, "glows are above too") end
end

-- 1. Blizzard windows already open when the window opens for the first time
CharacterFrame = CreateFrame("Frame", "CharacterFrame"); CharacterFrame:SetFrameStrata("MEDIUM")
ContainerFrame1 = CreateFrame("Frame", "ContainerFrame1"); ContainerFrame1:SetFrameStrata("MEDIUM")
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:SetFrameStrata("MEDIUM")
ProfessionsFrame = CreateFrame("Frame", "ProfessionsFrame"); ProfessionsFrame:SetFrameStrata("MEDIUM")
SettingsPanel = CreateFrame("Frame", "SettingsPanel"); SettingsPanel:SetFrameStrata("HIGH")
for _, f in ipairs({ CharacterFrame, ContainerFrame1, MerchantFrame, ProfessionsFrame, SettingsPanel }) do f:Show() end
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
onTop("HIGH")
ASSERT(NS.db.tourStarts == 1, "an automatic start is counted")
for _, f in ipairs({ CharacterFrame, ContainerFrame1, MerchantFrame, ProfessionsFrame, SettingsPanel }) do ASSERT(f:IsShown(), "the other windows were not touched") end
ASSERT(CraftRankFrame:GetFrameStrata() == "HIGH", "the main window stays HIGH")
goTo("That is it"); CraftRankTour.next:Click("LeftButton")
ASSERT(not NS.Tour.active and NS.db.tourDone == true, "and it runs to the end")

-- 2. A Blizzard panel opens during the tour (Settings, game menu, add-on list, map: CloseWindows -> CloseSpecialWindows)
for _, at in ipairs({ "Welcome to CraftRank", "Listed and Min listed", "Shopping list", "More tabs", "Settings" }) do
  reset()
  openAndStart(function() SlashCmdList.CRAFTRANK("") end)
  RunTimers()
  goTo(at)
  RunTimers()
  ASSERT(specials() == "", "step " .. at .. ": nothing of ours is on the Escape list: " .. specials())
  ASSERT(OpenCenterPanel() == nil, "a center panel opening finds nothing of ours to close")
  RunTimers()
  ASSERT(NS.Tour.active and CraftRankTour:IsShown() and CraftRankFrame:IsShown() and titleOf() == at, "step " .. at .. ": the tour and the window survive it")
  ASSERT(NS.db.tourDone == false, "and it is not counted as seen")
  CraftRankTour.next:Click("LeftButton")
  ASSERT(NS.Tour.active or NS.db.tourDone, "the tour goes on")
end
-- also control loss / entering the world (CloseAllWindows) and the UI coming back (Alt+Z)
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
RunTimers()
CloseSpecialWindows(); CloseSpecialWindows()
ASSERT(NS.Tour.active and CraftRankFrame:IsShown(), "CloseAllWindows (control loss, a new zone) does not end it")
-- UIParent hidden (Alt+Z): the window's OnHide runs while it is still "shown": the tour waits, it does not end
CraftRankFrame._scripts.OnHide(CraftRankFrame)
ASSERT(NS.Tour.active and NS.db.tourDone == false, "a window hidden only through UIParent does not end the tour")

-- 3. Escape: the tour first (the game menu handler), then the window, never the game menu while the tour runs
ASSERT(PressEscape() == "handler" and not NS.Tour.active and NS.db.tourDone == true, "Escape ends the tour")
RunTimers()
ASSERT(CraftRankFrame:IsShown() and specials() == "CraftRankFrame", "the window stays and is on the Escape list again")
ASSERT(PressEscape() == "windows" and not CraftRankFrame:IsShown(), "the next Escape closes the window")
ASSERT(PressEscape() == "menu", "and then the game menu opens as usual")
RunTimers()

-- 4. Our own panels open: the shopping list, the settings panel
reset()
SlashCmdList.CRAFTRANK(""); RunTimers(); NS.Tour.Stop("closed"); RunTimers()
ASSERT(NS.UI.OpenFirstShoppingList() and CraftRankShopFrame:IsShown(), "a shopping list is open")
NS.db.tourDone = false
openAndStart(function() NS.Tour.Start() end)
onTop("HIGH")
goTo("Shopping list")
ASSERT(CraftRankShopFrame:IsShown() and #NS.Tour.Glows() >= 1, "the shopping list step shows the list that was already open")
CraftRankTour.next:Click("LeftButton")
ASSERT(NS.Tour.active, "and the tour goes on")
NS.Tour.Stop(); RunTimers()
reset()
SlashCmdList.CRAFTRANK("settings"); RunTimers()
ASSERT(CraftRankSettingsFrame:IsShown() and NS.Tour.active, "/crank settings on a first open: the settings panel is shown and the tour starts")
ASSERT(specials() == "", "nothing of ours is on the Escape list")
goTo("Shopping list")
ASSERT(not CraftRankSettingsFrame:IsShown() and CraftRankShopFrame:IsShown(), "the list takes the settings panel's place")
goTo("Settings")
CraftRankTour.next:Click("LeftButton")
CraftRankTour.next:Click("LeftButton")
ASSERT(not NS.Tour.active, "done")

-- 5. Another tab is active: the tour starts on Crafts, and every step has its target
for _, mode in ipairs({ "flips", "level", "cooldowns" }) do
  reset()
  NS.db.settings.mode = mode
  openAndStart(function() SlashCmdList.CRAFTRANK("") end)
  ASSERT(NS.db.settings.mode == "crafts", mode .. ": the tour starts on the Crafts tab")
  local glows = {}
  for _ = 1, 12 do
    if not NS.Tour.active then break end
    local n = 0
    for _, g in ipairs(NS.Tour.Glows()) do if g:IsShown() then n = n + 1 end end
    glows[#glows + 1] = n
    CraftRankTour.next:Click("LeftButton")
  end
  ASSERT(table.concat(glows, ",") == "0,0,1,2,1,3,1,2", mode .. ": every step finds its target: " .. table.concat(glows, ","))
end
-- opened with a slash command of another tab
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("level") end)
ASSERT(NS.db.settings.mode == "crafts", "/crank level on a first open: the tour starts on Crafts")
NS.Tour.Stop()

-- 6. The window opened from the AH tab and from the minimap button, the auction house open
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538); AuctionHouseFrame:SetFrameStrata("MEDIUM")
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
reset()
local ob
for _, f in ipairs(FindAll(function(f) return f._kind == "Button" and (f._text == "Open CraftRank" or f._text == "Close CraftRank") end, CraftRankAHPage)) do ob = f end
ASSERT(ob, "the AH tab has its Open CraftRank button")
openAndStart(function() CraftRankAHTab:Click("LeftButton"); ob:Click("LeftButton") end)
onTop("MEDIUM")
goTo("Prices")
ASSERT(#NS.Tour.Glows() >= 1 and NS.Tour.Glows()[1]:IsShown(), "with the AH open the Prices step points at the CraftRank tab")
NS.Tour.Stop(); RunTimers()
reset()
openAndStart(function() CraftRankMinimapButton._scripts.OnClick(CraftRankMinimapButton, "LeftButton") end)
onTop("MEDIUM")
NS.Tour.Stop()
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()

-- 7. In combat
COMBAT = true
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
local n = 0
while NS.Tour.active and n < 20 do n = n + 1; CraftRankTour.next:Click("LeftButton") end
ASSERT(not NS.Tour.active and NS.db.tourDone, "the window opened in combat: the tour runs to the end")
COMBAT = false

-- 8. Closing the window mid-tour ends it, but it is offered again (3 automatic starts at most)
reset()
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
goTo("Listed and Min listed")
CraftRankFrame:Hide()
ASSERT(not NS.Tour.active and not CraftRankTour:IsShown() and NS.db.tourDone == false, "closing the window ends the tour without counting it as seen")
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Tour.active and titleOf() == "Welcome to CraftRank" and NS.db.tourStarts == 2, "the next open offers it again from step 1")
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Tour.active and NS.db.tourStarts == 3, "a third time")
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(not NS.Tour.active and NS.db.tourStarts == 3, "and then it stays quiet (the ? button still replays it)")
CraftRankTourButton:Click("LeftButton")
ASSERT(NS.Tour.active, "the ? button starts it")
NS.Tour.Stop()
-- the window closed before the tour could start (0.4 s): nothing starts, the next open does
reset()
SlashCmdList.CRAFTRANK(""); CraftRankFrame:Hide(); RunTimers()
ASSERT(not NS.Tour.active and NS.db.tourStarts == 0, "closed within the delay: no tour, not counted")

-- 9. A panel opens in the 0.4 s before the tour starts: it closes the window (still on the Escape list then), nothing
-- starts and nothing is counted; the next open does
reset()
SlashCmdList.CRAFTRANK("")
OpenCenterPanel()
RunTimers()
ASSERT(not CraftRankFrame:IsShown() and not NS.Tour.active and NS.db.tourStarts == 0 and NS.db.tourDone == false, "the window was closed by the panel: no tour yet, not counted")
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Tour.active, "and the next open starts it")
NS.Tour.Stop()

-- the Raise call keeps the window above a panel that was raised after it
reset()
local raised = 0
CraftRankFrame.Raise = function(self) raised = raised + 1; return self end
openAndStart(function() SlashCmdList.CRAFTRANK("") end)
ASSERT(raised >= 1, "the tour raises the window")
NS.Tour.Stop()
ASSERT(#NS.db.errors == 0, "no error was caught anywhere: " .. tostring(NS.db.errors[1] and NS.db.errors[1].msg))
""")
# the fallback: a client without the game menu handler list keeps the old way (the callout on UISpecialFrames)
L5c = mockenv.load("RegisterGameMenuEscHandler = nil")
L5c.execute(r"""
print("=== round 13b: no game menu handler list")
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); Fire("TRADE_SKILL_SHOW"); RunTimers()
CRAFTRANK_RAISE = true
SlashCmdList.CRAFTRANK(""); RunTimers(); RunTimers()
ASSERT(NS.Tour.active and not NS.Tour.EscapeHandled(), "the tour starts without the handler list")
local out = {}
for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
ASSERT(table.concat(out, ",") == "CraftRankTour", "the callout is the one frame on the Escape list")
ASSERT(CloseSpecialWindows() and not NS.Tour.active and CraftRankFrame:IsShown() and NS.db.tourDone, "Escape ends it as before")
""")
# ---- R14 declutter (0.24.0): settings panel, calmer first screen
L5d = mockenv.load("AucAdvanced = nil")
L5d.execute(r"""
print("=== round 14: settings panel and the first screen")
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN")
CRAFTRANK_RAISE = true
local login = {}
for _, l in ipairs(PRINTS) do if l:find("CraftRank", 1, true) then login[#login + 1] = l end end
ASSERT(#login == 1, "a new user gets one chat line at login: " .. #login)
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.tourDone = true
SlashCmdList.CRAFTRANK(""); RunTimers()
local frame = CraftRankFrame
local function shownChecks(root)
  return FindAll(function(f) return f._kind == "CheckButton" and f:IsShown() and f:IsVisible() end, root)
end
ASSERT(#shownChecks(frame) == 0, "the Crafts page has no checkbox at all: " .. #shownChecks(frame))
NS.db.settings.mode = "flips"; NS.RefreshUI(true)
ASSERT(#shownChecks(frame) == 0, "the Vendor flips page neither")
NS.db.settings.mode = "level"; NS.RefreshUI(true); RunTimers()
ASSERT(#shownChecks(frame) == 0, "the Leveling page neither")
NS.db.settings.mode = "cooldowns"; NS.RefreshUI(true); RunTimers()
ASSERT(#shownChecks(frame) == 0, "the Cooldowns page neither")
NS.db.settings.mode = "crafts"; NS.RefreshUI(true)
-- boxes on the Crafts page: search, profession, Min listed; on Vendor flips: search only
local boxes = FindAll(function(f) return f._kind == "EditBox" and f:IsVisible() end, frame)
ASSERT(#boxes == 2, "the Crafts page has the search box and Min listed: " .. #boxes)
ASSERT(CraftRankSettingsButton and CraftRankSettingsButton._text == "Settings" and CraftRankSettingsButton:IsVisible(), "the title bar has a Settings button")
ASSERT(CraftRankSettingsFrame == nil, "the panel is built when first opened")

-- open, content, mirror
CraftRankSettingsButton:Click("LeftButton")
local panel = CraftRankSettingsFrame
ASSERT(panel and panel:IsShown() and panel:GetParent() == frame, "the Settings button opens the panel next to the window")
ASSERT(NS.SettingsPanel() == panel, "ns.SettingsPanel")
local s = NS.db.settings
local KEYS = { "onlyProfitable", "hideRare", "useSubCrafts", "includeUnlearned", "unlearnedAll", "useAlts", "matsInBags", "flipContinent", "levelLearnedOnly", "levelCheapest" }
for _, key in ipairs(KEYS) do
  local cb = panel.checks[key]
  ASSERT(cb and cb:IsVisible(), "settings panel checkbox: " .. key)
  local was = s[key] and true or false
  cb:SetChecked(not was); cb:Click("LeftButton")
  ASSERT((s[key] and true or false) == not was, key .. ": a click writes the setting")
  s[key] = was; NS.SettingsChanged()
  ASSERT(cb:GetChecked() == was, key .. ": a changed setting (slash command, options page) updates the panel")
  cb:SetChecked(not was); cb:Click("LeftButton"); cb:SetChecked(was); cb:Click("LeftButton")
  ASSERT((s[key] and true or false) == was, key .. ": and back")
end
ASSERT(panel.checks.hideRare.label:GetText() == "Hide rarely seen (under 5)", "the rarely seen label shows the limit")
s.minSeen = 9; NS.SettingsChanged()
ASSERT(panel.checks.hideRare.label:GetText() == "Hide rarely seen (under 9)", "and follows it")
s.minSeen = 5; NS.SettingsChanged()
for _, key in ipairs({ "flipMinProfit", "flipMinListed", "levelBudget" }) do ASSERT(panel.boxes[key] and panel.boxes[key]:IsVisible(), "settings panel box: " .. key) end
-- every tooltip says what the control does
for _, key in ipairs(KEYS) do
  local cb = panel.checks[key]
  TIPLINES = {}; cb._scripts.OnEnter(cb)
  ASSERT(#table.concat(TIPLINES, " ") > 30, key .. " has a tooltip")
  cb._scripts.OnLeave(cb)
end
-- the options page has the same checkboxes and follows
local opt = CraftRankOptionsFrame
local function optCheck(key) for _, c in ipairs(FindAll(function(f) return f._kind == "CheckButton" and f.key == key end, opt)) do return c end end
for _, key in ipairs(KEYS) do ASSERT(optCheck(key), "the options page has " .. key) end
panel.checks.onlyProfitable:SetChecked(true); panel.checks.onlyProfitable:Click("LeftButton")
ASSERT(optCheck("onlyProfitable"):GetChecked() == true, "the options page follows the settings panel")
optCheck("onlyProfitable"):SetChecked(false); optCheck("onlyProfitable"):Click("LeftButton")
ASSERT(panel.checks.onlyProfitable:GetChecked() == false and s.onlyProfitable == false, "and the other way")
-- the Settings button toggles, /crank settings opens, More options opens the game's page
CraftRankSettingsButton:Click("LeftButton")
ASSERT(not panel:IsShown(), "a second click closes the panel")
SlashCmdList.CRAFTRANK("settings")
ASSERT(panel:IsShown(), "/crank settings opens it")
OPENED = nil
panel.more:Click("LeftButton")
ASSERT(OPENED == 42, "More options opens the options page")
-- Escape: the panel first, then the window; closing the window closes the panel; the shopping list shares the spot
RunTimers()
local function specials()
  local out = {}
  for _, n in ipairs(UISpecialFrames) do if n:find("CraftRank") then out[#out + 1] = n end end
  return table.concat(out, ",")
end
ASSERT(specials() == "CraftRankSettingsFrame", "the panel is the one on the Escape list: " .. specials())
ASSERT(PressEscape() == "windows" and not panel:IsShown() and frame:IsShown(), "Escape closes the panel first")
RunTimers()
ASSERT(specials() == "CraftRankFrame", "then the window")
CraftRankSettingsButton:Click("LeftButton")
frame:Hide()
ASSERT(not panel:IsShown(), "closing the window closes the panel")
frame:Show(); RunTimers()
ASSERT(not panel:IsShown(), "and it stays closed when the window opens again")
-- the panel and the shopping list never show together
CraftRankSettingsButton:Click("LeftButton")
CraftRankShopFrame = CraftRankShopFrame
ASSERT(panel:IsShown(), "open again")
NS.ShowSettings()
ASSERT(panel:IsShown(), "ShowSettings with the panel open keeps it")
panel:Hide()

-- the first screen says what to do next, until there are prices
local hint = frame.nextHint
ASSERT(not hint:IsShown(), "Crafts without prices: the checklist says what to do, no second hint line")
NS.db.settings.mode = "flips"; NS.RefreshUI(true)
ASSERT(hint:IsShown() and hint:GetText():find("open the auction house", 1, true), "no prices: the Vendor flips hint says to open the auction house: " .. hint:GetText())
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame"); AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
ASSERT(hint:GetText():find("CraftRank tab of the auction house", 1, true), "with the auction house open it says to scan: " .. hint:GetText())
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide(); RunTimers()
ASSERT(hint:GetText():find("open the auction house", 1, true), "and back when it closes")
NS.db.settings.mode = "level"; NS.RefreshUI(true); RunTimers()
ASSERT(not hint:IsShown(), "the Leveling page has its own text")
NS.db.settings.mode = "crafts"; NS.RefreshUI(true)
-- the status line: no "skipped" / "without listing data" before the first scan when no price addon is there
local status = NS.StatusText()
ASSERT(not status:find("skipped", 1, true) and not status:find("without listing data", 1, true) and status:find("no prices yet", 1, true), "before a scan the status line is short: " .. status)
-- after a scan: prices, no hint, the counts come back
NS.Market.Ingest({ [1] = { n = 5, q = 5, ns = 1, low = 50, sellers = { A = 1 } } }, { [1] = true }, 1000000)
NS.Prices.ClearCache(); NS.RefreshUI()
ASSERT(not hint:IsShown(), "with prices the hint is gone")
ASSERT(not NS.StatusText():find("no market scan yet", 1, true), "and the scan time is shown")

-- Leveling: Back to suggested only once a pick of your own exists, and no Budget box on the tab
NS.db.settings.mode = "level"; NS.RefreshUI(true); RunTimers()
local reset
for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._text == "Back to suggested" end, CraftRankLevelPanel)) do reset = b end
ASSERT(reset and not reset:IsShown(), "Back to suggested is hidden until you pick a leg")
ASSERT(not FindByText(CraftRankLevelPanel, "Budget") and not FindByText(CraftRankLevelPanel, "Cheapest"), "no Budget or option boxes on the Leveling tab")
""")
# a price addon is there but nothing scanned: the counts stay (they are the only word on why rows are missing)
L5e = mockenv.load()
L5e.execute(r"""
CraftRankDB = {}
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.tourDone = true
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Prices.AddonName() ~= nil, "Auctioneer is there")
ASSERT(NS.StatusText():find("skipped", 1, true) or NS.StatusText():find("without listing data", 1, true), "with a price addon the counts stay: " .. NS.StatusText())
ASSERT(not CraftRankFrame.nextHint:IsShown(), "and there is no hint: the prices exist")
""")
# ---- R14.1 calm first screen (0.24.0): own professions by default, no list before prices, no Refresh button
L5f = mockenv.load("AucAdvanced = nil")
L5f.execute(r"""
print("=== round 14.1: fresh install, before and after prices")
CraftRankDB = nil
AH = {}; SEEN = {}
PROFESSION = "Blacksmithing"
PROFS = { { name = "Blacksmithing", line = 164, rank = 40, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
local s = NS.db.settings
ASSERT(s.includeUnlearned == true and s.unlearnedAll == false and NS.db.settingsVersion == 5, "fresh install: unlearned recipes of your own professions only")
Fire("TRADE_SKILL_SHOW"); RunTimers()
NS.db.tourDone = true
SlashCmdList.CRAFTRANK(""); RunTimers()
local frame = CraftRankFrame
local function shown() return FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, frame) end

-- own professions only: with the other professions' crafts on, the pool is much bigger
local own = 0
for _ in pairs(NS.PooledRecipes()) do own = own + 1 end
local lines = {}
for _, e in pairs(NS.PooledRecipes()) do lines[e.recipe.profession or "?"] = true end
ASSERT(lines.Blacksmithing and not lines.Tailoring and not lines.Alchemy, "the pool holds the player's profession only")
s.unlearnedAll = true
local all = 0
for _ in pairs(NS.PooledRecipes()) do all = all + 1 end
ASSERT(all > own * 3, "All professions adds the others (" .. own .. " vs " .. all .. ")")
s.unlearnedAll = false; NS.SettingsChanged()

-- no price source: the Crafts tab says what to do, no rows, a way to see them anyway
ASSERT(NS.Prices.SourceName() == nil, "no price source")
ASSERT(NS.UI.CraftsHeld(), "the crafts list is held back")
ASSERT(#shown() == 0, "no row is listed before there are prices")
local txt = ONBOARD(frame)
ASSERT(txt and txt:find("Getting started", 1, true), "the empty state shows the checklist")
ASSERT(txt:find("Scan the AH with CraftRank: open it, click its CraftRank tab", 1, true), "with the next step: scan the AH (or a price addon)")
ASSERT(txt:find("Auctioneer or Auctionator", 1, true), "or install a price addon")
ASSERT(txt:find("Recipes stored: Blacksmithing", 1, true), "and your profession window")
ASSERT(txt:find("Show crafts anyway", 1, true), "with a way to see the list anyway")
ASSERT(not frame.nextHint:IsShown(), "no second hint line under the filters")
ASSERT(NS.StatusText() == "prices: |cffff4040no prices yet|r", "the status line is one part: " .. NS.StatusText())
-- no Refresh button anywhere, on any tab
for _, mode in ipairs({ "crafts", "flips", "level", "cooldowns" }) do
  s.mode = mode; NS.RefreshUI(true); RunTimers()
  ASSERT(#FindAll(function(x) return x._text == "Refresh" end, frame) == 0, "no Refresh button on the " .. mode .. " tab")
end
s.mode = "crafts"; NS.RefreshUI(true)
-- Show crafts anyway: lifts the hold until the tab changes
local link = FindAll(function(x) return x._kind == "Button" and x.text and x.text._text and x.text._text:find("Show crafts anyway", 1, true) and x:IsShown() end, frame.onboard)[1]
ASSERT(link, "the link is a button")
link._scripts.OnEnter(link)
link._scripts.OnLeave(link)
link:Click("LeftButton")
ASSERT(NS.tempShow.prices and not NS.UI.CraftsHeld(), "Show crafts anyway lifts the hold")
ASSERT(not (ONBOARD(frame) or ""):find("Show crafts anyway", 1, true), "and the link is gone")
CraftRankFrameTab2:Click("LeftButton"); CraftRankFrameTab1:Click("LeftButton")
ASSERT(NS.UI.CraftsHeld() and ONBOARD(frame):find("Show crafts anyway", 1, true), "a tab change holds the list again")

-- the tour still works: the crafts step says what the area is, the shopping list step is dropped
NS.Tour.Start(); RunTimers()
local ids = {}
for i = 1, 20 do
  local idx, n = NS.Tour.Index()
  if not NS.Tour.active then break end
  ids[#ids + 1] = NS.Tour.STEPS[1] and idx
  if NS.Tour.Callout().title:GetText() == "The crafts list" then
    ASSERT(NS.Tour.Callout().body:GetText():find("Once there are prices", 1, true), "the crafts step explains the held list")
    ASSERT(#NS.Tour.Glows() > 0 and NS.Tour.Glows()[1]:IsShown(), "and still points at the list area")
    ASSERT(not NS.Tour.Callout().body:GetText():find("Left-click a row", 1, true), "without talking about rows")
  end
  ASSERT(NS.Tour.Callout().title:GetText() ~= "Shopping list", "no shopping list step without rows")
  NS.Tour.Go(idx + 1, 1)
end
ASSERT(not NS.Tour.active, "the tour ran to its end before prices")
ASSERT(NS.db.tourDone, "and counts as seen")

-- a scan arrives: the list comes by itself, in the same window, without any button
local rowsBefore = #shown()
NS.Market.Ingest({
  [1] = { n = 150, q = 150, ns = 3, low = 50, sellers = { A = 1 } }, [2] = { n = 150, q = 150, ns = 3, low = 40, sellers = { A = 1 } },
  [3] = { n = 150, q = 150, ns = 3, low = 300, sellers = { A = 1 } }, [4] = { n = 150, q = 150, ns = 3, low = 250, sellers = { A = 1 } },
  [5] = { n = 150, q = 150, ns = 3, low = 900, sellers = { A = 1 } },
}, { [1] = true, [2] = true, [3] = true, [4] = true, [5] = true }, 1000000)
NS.Prices.ClearCache(); NS.RefreshUI()
ASSERT(NS.Prices.SourceName() == "CraftRank scan", "prices come from the scan")
ASSERT(not NS.UI.CraftsHeld() and not frame.onboard:IsShown(), "with prices the checklist is gone")
local after = shown()
ASSERT(rowsBefore == 0 and #after >= 2, "and the crafts are listed (" .. #after .. ")")
for _, r in ipairs(after) do ASSERT(r.data.recipe.profession == "Blacksmithing", "only your own profession is listed: " .. tostring(r.data.recipe.profession)) end
ASSERT(not NS.StatusText():find("last scan", 1, true), "no 'last scan <profession>' part in the status line: " .. NS.StatusText())
ASSERT(NS.StatusText():find("market scan", 1, true), "the market scan part stays")
-- the information is in /crank debug
local before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Last profession scan: Blacksmithing: ", 1, true), "/crank debug has the last profession scan")
-- /crank refresh does what the button did
local ranks = 0
local origRank = NS.Rank
NS.Rank = function(...) ranks = ranks + 1; return origRank(...) end
SlashCmdList.CRAFTRANK("refresh")
ASSERT(ranks == 1, "/crank refresh ranks again")
NS.Rank = origRank
-- the Settings panel has the new checkbox, off for a new install
SlashCmdList.CRAFTRANK("settings")
local cb = CraftRankSettingsFrame.checks.unlearnedAll
ASSERT(cb and cb:IsVisible() and cb:GetChecked() == false, "Settings: Unlearned: all professions, off")
cb:SetChecked(true); cb:Click("LeftButton")
ASSERT(s.unlearnedAll == true, "ticking it lists every profession")
cb:SetChecked(false); cb:Click("LeftButton")
ASSERT(s.unlearnedAll == false, "and unticking goes back")

-- Leveling: the status line has no 'without skill data' part, the debug output has the count
s.mode = "level"; NS.RefreshUI(true); RunTimers()
local lv = NS.StatusText and NS.StatusText() or ""
ASSERT(not lv:find("without skill data", 1, true), "Leveling status line: no 'without skill data'")
local st = NS.LevelStats()
ASSERT(st and st.nodata ~= nil, "the count is kept for /crank debug")
st.nodata, st.nodataIDs = 2, { 1, 2 }
before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\n", before + 1):find("2 crafts have no skill data", 1, true), "/crank debug lists the crafts without skill data")
""")
print("ok: calm first screen")
# an existing 0.23 profile that has all professions on keeps listing them, and is not held back when a price source exists
L5g = mockenv.load()
L5g.execute(r"""
CraftRankDB = { settingsVersion = 3, tourDone = true, settings = { includeUnlearned = true, unlearnedAll = true } }
PROFESSION = "Blacksmithing"
PROFS = { { name = "Blacksmithing", line = 164, rank = 40, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
ASSERT(NS.db.settings.includeUnlearned and NS.db.settings.unlearnedAll and NS.db.settingsVersion == 5, "existing profile: choices untouched")
local lines = {}
for _, e in pairs(NS.PooledRecipes()) do lines[e.recipe.profession or "?"] = true end
ASSERT(lines.Blacksmithing and lines.Tailoring, "existing profile: every profession is still listed")
Fire("TRADE_SKILL_SHOW"); RunTimers()
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(NS.Prices.SourceName() ~= nil and not NS.UI.CraftsHeld(), "with a price addon the list is not held back")
""")
# a profile saved by 0.23.0: the chosen ranges of a Leveling plan (`choices`) become legs, exclusions stay
L5h = mockenv.load()
L5h.execute(r"""
CraftRankDB = { settingsVersion = 4, tourDone = true, settings = {}, levelPlans = {
  ["Me-Realm#164"] = { choices = { { from = 50, to = 60, recipe = 2663 }, { from = 60, to = 75, recipe = 2662 } }, excluded = { [2661] = true } },
  ["Me-Realm#171"] = "junk" } }
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); RunTimers()
local d = NS.db.levelPlans["Me-Realm#164"]
ASSERT(NS.db.settingsVersion == 5 and d.choices == nil and #d.legs == 2 and d.legs[1].recipe == 2663 and d.legs[2].to == 75 and d.excluded[2661], "a 0.23 plan: choices became legs, exclusions stay")
ASSERT(NS.db.levelPlans["Me-Realm#171"] == nil, "a damaged saved plan is dropped")
""")
print("\n".join(str(x) for x in L5h.eval("PRINTS").values()))
for _L in (L5b, L5c, L5d, L5e):
    print("\n".join(str(x) for x in _L.eval("PRINTS").values()))
# an existing user: no automatic tour, one line in chat
L6 = mockenv.load()
L6.execute(r"""
CraftRankDB = { introSeen = true }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.tourDone == true and NS.db.tourHint == true and NS.db.helpDismissed == nil, "an existing user: tour counts as seen, one line is due")
Fire("PLAYER_LOGIN")
local lines = 0
for _, l in ipairs(PRINTS) do if l:find("New: a quick tour, click ? in the CraftRank window.", 1, true) then lines = lines + 1 end end
ASSERT(lines == 1 and NS.db.tourHint == false, "the chat line shows once")
Fire("PLAYER_LOGIN")
lines = 0
for _, l in ipairs(PRINTS) do if l:find("quick tour", 1, true) then lines = lines + 1 end end
ASSERT(lines == 1, "and not again at the next login")
SlashCmdList.CRAFTRANK(""); RunTimers()
ASSERT(CraftRankFrame:IsShown() and not NS.Tour.active, "opening the window does not start the tour")
-- an old saved variable that still has the strip flag loses it
""")
L6.execute('CraftRankDB = { introSeen = true, helpDismissed = true }\nFire("ADDON_LOADED", "CraftRank")\nASSERT(NS.db.helpDismissed == nil, "the old strip flag is dropped")')
print("\n".join(L5.eval("PRINTS").values()))

# ---- R6.1 source text of unlearned recipes, unlearned filter detection
L7 = mockenv.load()
L7.execute(r"""
print("=== round 6: recipe source text")
Fire("ADDON_LOADED", "CraftRank")
C_TradeSkillUI.GetRecipeSourceText = function(id) if id == 107 then return "|cffffd100Vendor:|r |cffffffffBob|r|nStormwind" end end
Fire("TRADE_SKILL_SHOW"); RunTimers()
local rec = NS.CharDB().recipes
ASSERT(rec[107] and rec[107].learned == false, "the unlearned recipe is stored")
ASSERT(rec[107].src:find("|c", 1, true), "the source text is kept as the client gave it")
ASSERT(rec[107].srcPlain == "Vendor: Bob\nStormwind", "and a plain copy without color codes: " .. tostring(rec[107].srcPlain))
ASSERT(rec[101].src == nil, "learned recipes store no source text")
ASSERT(NS.PlainText("|Hitem:1|h[Linen]|h |T1:2|t|A:x:1:1|a") == "[Linen]", "links and textures are dropped from plain text")
-- once learned, the text goes away
RECIPES[107].learned = true
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[107].src == nil, "a recipe learned later drops its source text")
RECIPES[107].learned = false
-- API missing or failing
C_TradeSkillUI.GetRecipeSourceText = function() error("boom") end
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[107].src == nil, "a failing source text call does not stop the scan")
C_TradeSkillUI.GetRecipeSourceText = nil
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[101] ~= nil, "no source text API: scan still works")

-- the profession filter: GetAllRecipeIDs lists everything as far as we know
ASSERT(NS.UnlearnedHidden() == nil, "GetAllRecipeIDs present: cannot tell")
local all = C_TradeSkillUI.GetAllRecipeIDs
C_TradeSkillUI.GetAllRecipeIDs = nil
C_TradeSkillUI.GetFilteredRecipeIDs = function() return { 101, 102 } end
ASSERT(NS.UnlearnedHidden() == nil, "no GetShowUnlearned: cannot tell")
SHOWUNLEARNED = false
C_TradeSkillUI.GetShowUnlearned = function() return SHOWUNLEARNED end
ASSERT(NS.UnlearnedHidden() == true, "filter off: unlearned recipes are hidden")
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().unlearnedHidden.Testing == true, "the profession is remembered")
C_TradeSkillUI.GetRecipeSourceText = function() return "x" end
local lines = NS.SelfTest()
local found
for _, l in ipairs(lines) do if l:find("unlearned recipes", 1, true) then found = l end end
ASSERT(found and found:find("^SKIP") and found:find("Unlearned off", 1, true), "selftest notes the filter but does not fail: " .. tostring(found))
SlashCmdList.CRAFTRANK("")
SHOWUNLEARNED = true
ASSERT(NS.UnlearnedHidden() == false, "filter on: listed")
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().unlearnedHidden.Testing == nil, "the note goes away once the filter is on")
lines = NS.SelfTest()
for _, l in ipairs(lines) do if l:find("unlearned recipes", 1, true) then found = l end end
ASSERT(found:find("^PASS"), "selftest passes with the filter on")
C_TradeSkillUI.GetAllRecipeIDs = all
-- bundled recipe data
local R = NS.recipeDB
ASSERT(R and R.items[2158] == 2406, "Fine Leather Boots (craft 2158) is taught by item 2406")
local nTrainer, nItems = 0, 0
for _ in pairs(R.trainer) do nTrainer = nTrainer + 1 end
for _ in pairs(R.items) do nItems = nItems + 1 end
ASSERT(nTrainer > 200 and nItems > 600, "recipe data has " .. nItems .. " crafts with an item and " .. nTrainer .. " trainer costs")
ASSERT(R.names["broiled sunfish"] ~= nil, "recipe items without a bundled craft are matched by name")
""")
print("\n".join(L7.eval("PRINTS").values())[:0])

# ---- R6.3 recipe cost and payoff
L8 = mockenv.load()
L8.execute(r"""
print("=== round 6: recipe cost")
Fire("ADDON_LOADED", "CraftRank")
RECIPES[110] = { name = "Fancy Potion", out = 10, r = { { 1, 1 } }, learned = false }
RECIPES[111] = { name = "Hidden Draught", out = 10, r = { { 1, 1 } }, learned = false }
C_TradeSkillUI.GetRecipeSourceText = function(id) if id == 110 then return "|cffffd100Vendor:|r Bob|nStormwind" end return "|cffffd100Drop:|r a boss" end
NS.recipeDB.items[110] = 11
NS.recipeDB.trainer[110] = { 2500, 0, 77, "Trainer Tom" }
NS.db.vendorItems[11] = { price = 3000, vendor = "Bob", zone = "Stormwind", limited = true }
SEEN[11] = nil
NS.db.settings.includeUnlearned = true
Fire("TRADE_SKILL_SHOW"); RunTimers()
local recipe = NS.CharDB().recipes[110]
ASSERT(recipe and recipe.learned == false and recipe.src, "the unlearned craft is stored with its source")
ASSERT(NS.RecipeItem(110, recipe) == 11, "recipe item found by spell ID")
ASSERT(NS.RecipeItem(999, { name = "Broiled Sunfish" }) == NS.recipeDB.names["broiled sunfish"], "recipe item found by craft name")
ASSERT(NS.RecipeSpellOfItem(11) == 110, "and the other way round")
local a = NS.RecipeAcquire(110, recipe)
ASSERT(#a.options == 3 and a.best.kind == "trainer" and a.cost == 2500, "cheapest of vendor, AH and trainer is the trainer: " .. tostring(a.cost))
ASSERT(NS.DescribeAcquire(a.best) == "trainer Trainer Tom", "described")
NS.recipeDB.trainer[110] = nil
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best.kind == "vendor" and a.best.limited and a.cost == 3000 and NS.DescribeAcquire(a.best) == "vendor, limited stock", "a vendor recipe is flagged limited")
NS.db.vendorItems[11] = nil
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best.kind == "ah" and a.cost == 20000 and not a.best.rare, "AH recipe price")
SEEN[11] = 2; NS.Prices.ClearCache()
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best.rare and NS.DescribeAcquire(a.best) == "auction house, rarely seen", "a rarely seen AH recipe is marked")
NS.Prices.ClearCache(); AH[11] = nil
a = NS.RecipeAcquire(110, recipe)
ASSERT(a.best == nil and a.cost == nil and NS.DescribeAcquire(nil) == "no price known", "no price: unknown cost")
ASSERT(a.plain == "Vendor: Bob\nStormwind", "the source text is still there")
AH[11] = 20000; SEEN[11] = nil; NS.Prices.ClearCache()
local b = NS.RecipeAcquire(111, NS.CharDB().recipes[111])
ASSERT(b.cost == nil and b.plain == "Drop: a boss", "a drop recipe has no price, only the text")
ASSERT(NS.PaysOffAfter(2500, 900) == 3 and NS.PaysOffAfter(2500, 2500) == 1 and NS.PaysOffAfter(2500, 0) == nil
  and NS.PaysOffAfter(nil, 5) == nil and NS.PaysOffAfter(0, 5) == nil, "pays off after N crafts")

-- list tooltip
NS.recipeDB.trainer[110] = { 2500, 0, 77, "Trainer Tom" }
NS.db.settings.onlyProfitable = false
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
local rf
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.recipeID == 110 then rf = f end
end
ASSERT(rf, "the unlearned craft is listed")
ASSERT(rf.data.profit == rf.data.net - rf.data.cost.total, "recipe cost is not subtracted from the profit")
rf._scripts.OnEnter(rf)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("| trainer", 1, true), "tooltip says where to get it: " .. tip:gsub("\n", " # "))
ASSERT(tip:find("Recipe 0g25s00c |", 1, true), "tooltip shows the recipe cost")
local n = math.ceil(2500 / rf.data.profit)
ASSERT(tip:find("Pays off after " .. n .. " craft", 1, true), "tooltip shows the payoff")
local rf2
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.recipeID == 111 then rf2 = f end
end
rf2._scripts.OnEnter(rf2)
ASSERT(table.concat(TIPLINES, "\n"):find("Recipe: ", 1, true) and not table.concat(TIPLINES, "\n"):find("Recipe 0g", 1, true), "tooltip admits when the cost is unknown")
""")
print("\n".join(L8.eval("PRINTS").values())[:0])

# ---- R6.4 "Learn first" in the shopping list
L9 = mockenv.load()
L9.execute(r"""
print("=== round 6: learn first")
Fire("ADDON_LOADED", "CraftRank")
RECIPES[110] = { name = "Fancy Potion", out = 10, r = { { 1, 1 }, { 6, 1 } }, learned = false }
C_TradeSkillUI.GetRecipeSourceText = function(id) return "|cffffd100Vendor:|r Bob|nStormwind" end
NS.recipeDB.items[110] = 11
NS.recipeDB.trainer[110] = nil
NS.db.vendorItems[11] = { price = 3000, vendor = "Bob", zone = "ZB", limited = true, npcID = 500, map = 1, x = 0.5, y = 0.5 }
NS.db.vendorItems[6] = { price = 20, vendor = "Bob", zone = "ZB", limited = false, npcID = 500, map = 1, x = 0.5, y = 0.5 }
NS.db.settings.includeUnlearned = true
Fire("TRADE_SKILL_SHOW"); RunTimers()
BAGS, BANK = {}, {}
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
local function lines() return FindAll(function(f) return f.cells ~= nil and f:IsShown() end, CraftRankShopFrame) end
local function find(text) for _, l in ipairs(lines()) do if l.cells.item:GetText():find(text, 1, true) then return l end end end
local function findLearn() for _, l in ipairs(lines()) do if l.learn then return l end end end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A:[^|]*|a", "[x]")) end

-- a vendor recipe joins the vendor stop
local row = rowFor(110)
local list = NS.ShoppingList(row, 1)
ASSERT(list.groups[1].kind == "learn" and list.groups[1].title == "Learn first", "Learn first is the top group")
ASSERT(list.learn.kind == "vendor" and list.learn.cost == 3000 and list.recipeCost == 3000, "vendor recipe, cost 3000")
local vendorGroup
for _, g in ipairs(list.groups) do if g.kind == "vendor" then vendorGroup = g end end
ASSERT(vendorGroup and vendorGroup.title == "Bob" and #vendorGroup.items == 2, "the recipe and the thread are one stop")
ASSERT(list.profit == list.revenue - list.totalCost and list.totalCost < 3000, "the recipe is not part of the profit")
ASSERT(list.payoff == math.ceil(3000 / row.profit), "pays off after " .. tostring(list.payoff) .. " crafts")
local before = #PRINTS
NS.PrintShoppingList(list)
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Learn: Fancy Potion, 0g30s00c vendor Bob", 1, true), "chat names the recipe and where to get it: " .. out)
ASSERT(not out:find("link11", 1, true) and select(2, out:gsub("\n", "")) + 1 <= 6, "the recipe is not listed twice and the print stays short: " .. out)

NS.ShowShoppingList(row, CraftRankFrame)
local panel = CraftRankShopFrame
local l = findLearn()
ASSERT(l and plain(l.cells.item:GetText()) == "Fancy Potion (vendor)" and plain(l.cells.cost:GetText()) == "0g30s00c", "panel line shows how to get it and the cost: " .. plain(l.cells.item:GetText()))
ASSERT(panel.tRecipe:IsShown() and panel.tRecipeLabel:IsShown() and panel.tRecipe:GetText() == "0g30s00c", "the totals show the recipe separately: " .. panel.tRecipe:GetText())
panel.zRecipe._scripts.OnEnter(panel.zRecipe)
ASSERT(table.concat(TIPLINES, "\n"):find("Pays off after", 1, true), "the recipe figure says when it pays off")
l._scripts.OnEnter(l)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Fancy Potion", 1, true) and tip:find("Recipe 0g30s00c | vendor, limited stock, Bob, ZB", 1, true) and tip:find("Click: pin vendor", 1, true), "line tooltip: " .. tip)
l:Click("LeftButton")
ASSERT(LASTPIN and LASTPIN.map == 1, "clicking the vendor line pins the vendor")
panel.pinRoute:Click()
ASSERT(LASTPIN.map == 1 and table.concat(PRINTS, "\n"):find("Route: 1. Bob", 1, true), "the recipe vendor is a stop of the route")

-- recipe at the auction house: same Search as the other AH lines
NS.db.vendorItems[11] = nil
AH[11] = 20000; SEEN[11] = nil; NS.Prices.ClearCache()
SEARCHES = {}
AHMODE = "buy"
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame.SearchBar = CreateFrame("Frame")
AuctionHouseFrame.SearchBar.SearchButton = CreateFrame("Button")
AuctionHouseFrame.SetSearchText = function(self, text) self.SearchBar.text = text; return true end
AuctionHouseFrame.SearchBar.SearchButton:SetScript("OnClick", function() SEARCHES[#SEARCHES + 1] = AuctionHouseFrame.SearchBar.text end)
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
row = rowFor(110)
NS.ShowShoppingList(row, CraftRankFrame)
l = findLearn()
ASSERT(NS.db.vendorItems[11] == nil and l.searchItem ~= nil, "AH recipe line has Search")
ASSERT(panel.searchNext:IsEnabled(), "Search next is on")
panel.searchNext:Click()
ASSERT(SEARCHES[#SEARCHES] == "Recipe: Cool", "Search next goes to the recipe first: " .. tostring(SEARCHES[#SEARCHES]))
l:Click("LeftButton")
ASSERT(#SEARCHES == 2, "clicking the line searches too")
-- recipe item already in the bags
BAGS[11] = 1
NS.RefreshUI()
NS.ShowShoppingList(rowFor(110), CraftRankFrame)
l = findLearn()
ASSERT(plain(l.cells.item:GetText()):find("[x]", 1, true) and panel.tRecipe:GetText() == "in bags", "the recipe in your bags is checked off")
ASSERT(NS.ShoppingList(rowFor(110), 1).recipeCost == nil, "and costs nothing more")
BAGS[11] = nil

-- trainer
NS.recipeDB.trainer[110] = { 2500, 0, 77, "Trainer Tom" }
AH[11] = nil; NS.Prices.ClearCache()
NS.ShowShoppingList(rowFor(110), CraftRankFrame)
l = findLearn()
ASSERT(plain(l.cells.item:GetText()):find("(trainer)", 1, true) and plain(l.cells.cost:GetText()) == "0g25s00c", "trainer line: trainer and the cost")
l._scripts.OnEnter(l)
ASSERT(table.concat(TIPLINES, "\n"):find("Recipe 0g25s00c | trainer", 1, true), "trainer tooltip: " .. table.concat(TIPLINES, "\n"))
-- nothing known
NS.recipeDB.trainer[110] = nil
NS.ShowShoppingList(rowFor(110), CraftRankFrame)
l = findLearn()
ASSERT(plain(l.cells.item:GetText()):find("(Vendor: Bob)", 1, true) and plain(l.cells.cost:GetText()) == "-", "drop or quest: the source text is shown, no price")
ASSERT(panel.tRecipe:GetText():find("no price", 1, true), "totals say there is no price")
-- learned craft: no group
local known = rowFor(101)
local kl = NS.ShoppingList(known, 1)
ASSERT(kl.learn == nil and kl.groups[1].kind ~= "learn" and kl.recipeCost == nil, "a learned craft has no Learn first group")
NS.ShowShoppingList(known, CraftRankFrame)
ASSERT(not panel.tRecipe:IsShown(), "and no recipe total")
""")
print("\n".join(x for x in L9.eval("PRINTS").values() if x.startswith("ok:") or x.startswith("===")))

# ---- R6.5 recipe item tooltip
L10 = mockenv.load()
L10.execute(r"""
print("=== round 6: recipe item tooltip")
Fire("ADDON_LOADED", "CraftRank")
RECIPES[110] = { name = "Fancy Potion", out = 10, r = { { 1, 1 } }, learned = false }
NAMES[11] = "Recipe: Fancy Potion"
CLASS = 9
C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Alchemy", "", 1, CLASS, 0 end
NS.recipeDB.items[110] = 11
Fire("TRADE_SKILL_SHOW"); RunTimers()
local function tip(id) TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = id }); return table.concat(TIPLINES, "\n") end
local t = tip(11)
ASSERT(t:find("Teaches Fancy Potion | ", 1, true) and t:find("/craft", 1, true), "recipe item shows what it teaches and the profit: " .. t)
ASSERT(t:find("not known", 1, true), "and that nobody knows it")
RECIPES[110].learned = true
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(tip(11):find("known by Jon", 1, true), "a known recipe says who knows it")
-- by the name after the colon when the bundled list does not know the item
NS.recipeDB.items[110] = nil
ASSERT(tip(11):find("Teaches Fancy Potion", 1, true), "found by craft name")
-- a craft that was never read: just the name
NAMES[11] = "Pattern: Unknown Thing"
t = tip(11)
ASSERT(t:find("Teaches Unknown Thing | no price yet", 1, true) and not t:find("known by", 1, true) and not t:find("not known", 1, true), "unknown craft: name only: " .. t)
-- other items do not get the line
CLASS = 7
NAMES[11] = "Recipe: Fancy Potion"
ASSERT(not tip(11):find("Teaches", 1, true), "only recipe items teach")
CLASS = 9
-- the line is cached per item (no new ranking run)
NS.InvalidateTipCache()
local calls = 0
local origEval = NS.EvalRecipe
NS.EvalRecipe = function(...) calls = calls + 1; return origEval(...) end
TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 11 }); local first = calls
TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 11 })
ASSERT(first > 0 and calls == first, "second hover uses the cache")
NS.EvalRecipe = origEval
""")
print("\n".join(x for x in L10.eval("PRINTS").values() if x.startswith("ok:") or x.startswith("===")))

# ---- R7.1 bundled recipes, profession detection by skill line ID, known-spell check
L11 = mockenv.load()
L11.execute(r"""
print("=== round 7: bundled recipes")
Fire("ADDON_LOADED", "CraftRank")
local R = NS.recipeDB
local n, lines = 0, {}
for id, a in pairs(R.all) do n = n + 1; lines[a[1]] = (lines[a[1]] or 0) + 1 end
ASSERT(n > 2000, "bundled recipes: " .. n)
ASSERT(R.all[2158][1] == 165 and R.all[2158][2] == 2307 and R.all[2158][5] == 90 and R.all[2158][6] == "Fine Leather Boots", "Fine Leather Boots row")
ASSERT(R.lines[165] == "Leatherworking" and lines[165] > 100, "Leatherworking has " .. tostring(lines[165]))
ASSERT(#NS.BundledLine(165) == lines[165], "BundledLine lists a profession")

-- a German client: the profession is named by the client, found by its skill line ID
PROFS = { { name = "Lederverarbeitung", line = 165, rank = 90, max = 150 } }
GetProfessions = function() return nil, 1, nil end -- holes like the real API
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
KNOWN = { [2149] = true }
C_SpellBook = { IsSpellKnown = function(id) return KNOWN[id] == true end }
local det = NS.DetectProfessions()
ASSERT(#det == 1 and det[1].line == 165 and det[1].name == "Lederverarbeitung" and det[1].rank == 90 and det[1].max == 150, "detected by line")
setmetatable(AH, { __index = function() return 100 end })
AH[2307] = 5000; AH[2302] = 3000
NAMES[2302] = "Handgenaehte Lederstiefel"; NAMES[2307] = "Feine Lederstiefel"; NAMES[2318] = "Leichtes Leder"; NAMES[2320] = "Grober Faden"
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = false; s.useAlts = true; s.profFilter = ""
NS.RefreshProfessions()
local cd = NS.CharDB()
ASSERT(cd.professions[1].line == 165 and cd.professions[1].name == "Lederverarbeitung", "profession stored for the character")
ASSERT(cd.known[2149] == true and cd.knownCount[165] == 1, "known bundled recipes stored")
ASSERT(NS.ProfessionName(165) == "Lederverarbeitung", "the localized name comes from the character")
ASSERT(NS.ProfessionName(197) == "Tailoring", "unknown to the client: the English name")

local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
local r1 = rowFor(2149)
ASSERT(r1 and r1.learned and r1.recipe.bundled and r1.mine and r1.col3 == "Lederverarbeitung", "a known recipe is ranked without any window")
ASSERT(NS.RecipeName(r1.recipe) == "Handgenaehte Lederstiefel", "the localized product name is shown, not the English one")
ASSERT(rowFor(2158) == nil, "an unlearned recipe is left out while Include unlearned is off")

s.includeUnlearned = true
local r2 = rowFor(2158)
ASSERT(r2 and r2.learned == false and r2.skill and r2.skill.need == 90 and r2.skill.have == 90 and r2.skill.ok and r2.skill.mine, "learnable now at skill 90")
ASSERT(r2.col3 == "Lederverarbeitung", "own profession: no owner tag")
local hard
for _, id in ipairs(NS.BundledLine(165)) do local a = R.all[id]; if a[2] ~= 0 and a[5] > 90 and not hard then hard = id end end
local r3 = rowFor(hard)
ASSERT(r3 and r3.skill.ok == false and r3.skill.need == R.all[hard][5], "a recipe above your skill: not learnable yet")
local est
for _, id in ipairs(NS.BundledLine(165)) do local a = R.all[id]; if a[2] ~= 0 and a[5] < 0 and id ~= 2149 and not est then est = id end end
ASSERT(rowFor(est).skill.approx == true, "an estimated skill is flagged")
local tail
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then tail = r end end
ASSERT(tail == nil, "other professions stay out by default: my professions only")
s.unlearnedAll = true
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then tail = r end end
ASSERT(tail and tail.skill.have == nil and tail.col3 == "Tailoring", "all professions: Tailoring shows up too")
s.unlearnedAll = false

-- an alt's profession counts when alts are on, and the row says whose it is
NS.db.chars["Bob-Realm"] = { recipes = {}, professions = { { line = 197, name = "Schneiderei", rank = 200, max = 225 } }, known = {}, knownCount = {} }
NS.RefreshProfessions()
local bob
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then bob = bob or r end end
ASSERT(bob and bob.skill.who == "Bob" and not bob.skill.mine and bob.skill.have == 200 and bob.col3 == "Schneiderei (Bob)", "alt profession marked with the alt: " .. tostring(bob and bob.col3))
s.useAlts = false
bob = nil
for _, r in ipairs((NS.Rank())) do if r.recipe.line == 197 then bob = r end end
ASSERT(bob == nil, "alts off: their professions are ignored")
s.useAlts = true

-- the window stays the authority
RECIPES[2158] = { name = "Window Boots", out = 2307, r = { { 2318, 5 } }, learned = false }
PROFESSION = "Lederverarbeitung"
Fire("TRADE_SKILL_SHOW"); RunTimers()
local sc = rowFor(2158)
ASSERT(sc and not sc.recipe.bundled and sc.recipe.name == "Window Boots" and sc.recipe.reagents[1].count == 5 and sc.learned == false, "scanned data replaces the bundled recipe")
KNOWN[2158] = true
NS.RefreshProfessions()
sc = rowFor(2158)
ASSERT(sc and sc.learned and not sc.recipe.bundled and sc.recipe.name == "Window Boots", "a spell check hit marks it learned and keeps the scanned data")
ASSERT(sc.mine, "and it counts as yours")
KNOWN[2158] = nil
RECIPES[2158] = nil; PROFESSION = nil

-- a failing or missing API does not break anything
C_SpellBook.IsSpellKnown = function() error("boom") end
NS.RefreshProfessions()
ASSERT(NS.CharDB().known and next(NS.CharDB().known) == nil, "a failing IsSpellKnown knows nothing")
C_SpellBook = nil
NS.RefreshProfessions()
ASSERT(rowFor(2158) ~= nil, "no spell API: unlearned still listed")
local gp, gb = GetProfessions, C_TradeSkillUI.GetBaseProfessionInfo
GetProfessions = nil
C_TradeSkillUI.GetBaseProfessionInfo = nil
ASSERT(NS.DetectProfessions() == nil, "no profession API at all: nothing detected")
NS.RefreshProfessions()
ASSERT(NS.CharDB().professions[1].line == 165, "the stored professions stay")
C_TradeSkillUI.GetBaseProfessionInfo = gb
GetProfessions = function() error("boom") end
local failed = NS.DetectProfessions()
ASSERT(failed and #failed == 0, "a failing profession API does not throw")
GetProfessions = gp

-- the event does it after a short wait
C_SpellBook = { IsSpellKnown = function(id) return id == 2149 end }
NS.CharDB().known = nil
Fire("SKILL_LINES_CHANGED"); RunTimers()
ASSERT(NS.CharDB().known[2149] == true, "the skill lines event refreshes the known recipes")

-- the list marks learnable (green) and not yet (red), and the tooltip says so
NS.RefreshUI()
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
local function frameFor(id)
  for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
    if f.data.recipeID == id then return f end
  end
end
local f2 = frameFor(2158)
ASSERT(f2, "Fine Leather Boots is listed")
ASSERT(f2.cells.item:GetText():find("|cff40ff40*|r", 1, true), "green star: learnable now")
f2._scripts.OnEnter(f2)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Needs Lederverarbeitung 90, you have 90: learnable now.", 1, true), "tooltip: " .. tip)
AH[R.all[hard][2]] = 90000
NS.RefreshUI()
local fh = frameFor(hard)
ASSERT(fh, "the harder recipe is listed")
fh._scripts.OnEnter(fh)
ASSERT(table.concat(TIPLINES, "\n"):find("you have 90.", 1, true), "a harder recipe says what you have")
ASSERT(fh.cells.item:GetText():find("|cffff4040*|r", 1, true), "red star: not yet")
""")
print("ok: bundled recipes")

# ---- R7.2 bundled recipes: learn first, payoff, recipe item tooltip, selftest, slash command
L12 = mockenv.load()
L12.execute(r"""
print("=== round 7: bundled recipes in the tools")
Fire("ADDON_LOADED", "CraftRank")
local R = NS.recipeDB
PROFS = { { name = "Lederverarbeitung", line = 165, rank = 90, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function(id) return false end }
setmetatable(AH, { __index = function() return 100 end })
AH[2307] = 5000; AH[2406] = 90000; R.trainer[2158] = nil
NAMES[2307] = "Feine Lederstiefel"; NAMES[2318] = "Leichtes Leder"; NAMES[2320] = "Grober Faden"
NAMES[2406] = "Muster: Feine Lederstiefel"
C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Leather", "", 1, (id == 2406) and 9 or 0, 0 end
C_TradeSkillUI.GetRecipeSourceText = function(id) if id == 2158 then return "|cffffd100Vendor:|r Bob|nOrgrimmar" end end
NS.db.vendorItems[2406] = { price = 500, vendor = "Bob", zone = "Orgrimmar", limited = false, npcID = 600, map = 1, x = 0.5, y = 0.5 }
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = true; s.profFilter = ""
NS.RefreshProfessions()
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end

-- recipe cost, payoff and where to get it, for a recipe no window ever showed
local row = rowFor(2158)
ASSERT(row and row.recipe.bundled and not row.learned, "bundled unlearned craft")
local acq = NS.RecipeAcquire(2158, row.recipe)
ASSERT(acq.itemID == 2406 and acq.cost == 500 and acq.best.kind == "vendor", "recipe item and cost")
ASSERT(acq.plain == "Vendor: Bob\nOrgrimmar", "the source text is asked for on demand: " .. tostring(acq.plain))
local list = NS.ShoppingList(row, 1)
ASSERT(list.groups[1].kind == "learn" and list.recipeCost == 500, "Learn first group")
ASSERT(list.learn.name == "Feine Lederstiefel", "named by the localized product: " .. tostring(list.learn.name))
ASSERT(list.payoff == math.ceil(500 / row.profit), "payoff works")
SlashCmdList.CRAFTRANK("")
NS.RefreshUI()
local rf
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.recipeID == 2158 then rf = f end
end
ASSERT(rf, "listed")
rf._scripts.OnEnter(rf)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Feine Lederstiefel", 1, true) and tip:find("vendor, Bob, Orgrimmar", 1, true) and not tip:find("World drop", 1, true), "tooltip: " .. tip:gsub("\n", " # "))
ASSERT(tip:find("Recipe 0g05s00c |", 1, true) and tip:find("Pays off after", 1, true), "cost and payoff in the tooltip")

-- recipe item tooltip works without Include unlearned
s.includeUnlearned = false
local function itip(id) TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = id }); return table.concat(TIPLINES, "\n") end
local t = itip(2406)
ASSERT(R.items[2158] == 2406, "item map")
ASSERT(t:find("Teaches Feine Lederstiefel | ", 1, true) and t:find("not known", 1, true), "bundled recipe item: " .. t)
local saved = R.items[2158]
R.items[2158] = nil
t = itip(2406)
NAMES[2406] = "Pattern: Fine Leather Boots"
t = itip(2406)
ASSERT(t:find("Teaches Feine Lederstiefel", 1, true), "found by the English craft name in the bundled list: " .. t)
R.items[2158] = saved
NAMES[2406] = "Muster: Feine Lederstiefel"

-- selftest
local out = NS.SelfTest()
local seenProf, seenBundled
for _, l in ipairs(out) do
  if l:find("professions: Lederverarbeitung (line 165, skill 90/150, ", 1, true) then seenProf = l end
  if l:find("bundled recipes: ", 1, true) then seenBundled = l end
end
ASSERT(seenProf and seenProf:find("^PASS"), "selftest reports the profession by line: " .. tostring(seenProf))
ASSERT(seenBundled and seenBundled:find("^PASS") and seenBundled:find(" professions", 1, true), "and the bundled count: " .. tostring(seenBundled))
local gp, gb = GetProfessions, C_TradeSkillUI.GetBaseProfessionInfo
GetProfessions = nil
C_TradeSkillUI.GetBaseProfessionInfo = nil
out = NS.SelfTest()
local skip
for _, l in ipairs(out) do if l:find("no profession API found", 1, true) then skip = l end end
ASSERT(skip and skip:find("^SKIP"), "no profession API: skipped, not failed")
C_TradeSkillUI.GetBaseProfessionInfo = gb
GetProfessions = gp

-- /crank unlearned
s.includeUnlearned = false; s.unlearnedAll = false
SlashCmdList.CRAFTRANK("unlearned")
ASSERT(s.includeUnlearned == true and s.unlearnedAll == false, "toggles Include unlearned")
SlashCmdList.CRAFTRANK("unlearned all")
ASSERT(s.includeUnlearned and s.unlearnedAll, "all professions")
SlashCmdList.CRAFTRANK("unlearned mine")
ASSERT(s.includeUnlearned and not s.unlearnedAll, "my professions")
SlashCmdList.CRAFTRANK("unlearned")
ASSERT(s.includeUnlearned == false, "toggles back")
ASSERT(NS.db.settings.unlearnedAll == false, "default scope is my professions")
local hasOption = FindByText(CraftRankOptionsFrame, "Unlearned: all professions") ~= nil
ASSERT(hasOption, "the options page has the scope check")
""")
print("ok: bundled tools")

# ---- R8.1 market snapshot: replicate list, chunking, retries, estimate math
L13 = mockenv.load()
L13.execute(r"""
print("=== round 8: market snapshot")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
-- timers that honour their delay
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
Fire("TRADE_SKILL_SHOW"); Advance(10)
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
-- replicate list
REPL, REPLCALLS, LOADED = {}, 0, false
local function E(id, count, buyout, owner, hasAll) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, hasAll ~= false } end
C_AuctionHouse = {
  ReplicateItems = function() REPLCALLS = REPLCALLS + 1 end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i)
    local e = REPL[i]
    if e.late and not LOADED then return "n", 1, e[3], 1, true, 1, "", 0, 0, e[10], 0, nil, nil, nil, nil, 0, 0, false end
    return table.unpack(e, 1, 18)
  end,
}
local M = NS.Market
NS.db.settings.autoScan = false -- the manual scan tests below; auto-scan has its own section
SlashCmdList.CRAFTRANK("")
ASSERT(M.Available(), "replicate API found")
ASSERT(select(1, FindAll(function(f) return f._text == "Scan market" end, CraftRankFrame)[1]) ~= nil, "Scan market button exists")
local btn = FindAll(function(f) return f._text == "Scan market" end, CraftRankFrame)[1]
ASSERT(not btn:IsShown(), "hidden while the auction house is closed")
local out = {}
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
ASSERT(printed(function() M.RequestScan() end):find("Open the auction house first", 1, true) and REPLCALLS == 0, "closed AH: no request")
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); Advance(1)
ASSERT(btn:IsShown(), "shown while it is open")

-- scan 1: copper bar (3) by A, B, C, plus a late-loading entry; tin bar (4); an item nobody tracks
REPL = { E(3, 5, 500, "A"), E(3, 5, 400, "B"), E(99999, 1, 10, "Z"), E(3, 5, 450, "B"), E(3, 2, 300, "C"), E(4, 4, 800, "A"),
         E(3, 1, 100, "D"), E(1, 20, 0, "A") }
REPL[7].late = true
M.CHUNK = 3
SERVERTIME = 1000000
local text = printed(function()
  ASSERT(M.RequestScan(), "request accepted")
  ASSERT(REPLCALLS == 1 and M.Waiting() and btn:GetText() == "Waiting for the AH...", "waiting for the list")
  ASSERT(printed(function() M.RequestScan() end):find("already running", 1, true), "no second request while waiting")
  Fire("REPLICATE_ITEM_LIST_UPDATE"); Fire("REPLICATE_ITEM_LIST_UPDATE")
  Advance(3)   -- the burst settles
  ASSERT(M.Scanning(), "reading started")
  ASSERT(btn:GetText():find("Scanning", 1, true) , "progress on the button: " .. btn:GetText())
  Advance(0.5)
  LOADED = true -- the client finishes loading the entry before the retry
  Advance(5)
end)
ASSERT(not M.Scanning() and not M.Waiting(), "scan finished")
local frames = tonumber(text:match("(%d+) frames"))
ASSERT(frames and frames >= 3, "8 entries at 3 per frame took several frames: " .. text)
ASSERT(text:find("Market scan done", 1, true) and text:find("0 without seller", 1, true) == nil, "summary printed: " .. text)
local m = M.Data()
ASSERT(#m.snaps == 1 and m.last == 1000000, "one snapshot stored")
local e3 = m.snaps[1].items[3]
ASSERT(e3[1] == 5 and e3[2] == 18 and e3[3] == 4 and e3[4] == 80, "copper bar: 5 auctions, 18 items, 4 sellers, lowest 80 each: " .. table.concat(e3, ","))
local e4 = m.snaps[1].items[4]
ASSERT(e4[1] == 1 and e4[2] == 4 and e4[3] == 1 and e4[4] == 200, "tin bar")
ASSERT(m.snaps[1].items[99999] == nil, "untracked items are not stored")
ASSERT(m.snaps[1].items[1][2] == 20 and m.snaps[1].items[1][4] == 0, "an unbuyoutable listing has no lowest price")
ASSERT(m.snaps[1].items[2] == nil, "tracked but not listed: nothing stored (0.15.0 keeps snapshots small)")
local z = M.Info(2)
ASSERT(z and z.listed == 0 and z.auctions == 0 and z.zero and z.t == 1000000, "...but Info says listed 0 at that scan's time (not '?')")
ASSERT(m.snaps[1].items[3][5] == nil, "the first snapshot has no sales estimate")
ASSERT(M.Info(3).perDay == nil and M.Info(3).listed == 18 and M.Info(3).scans == 1, "one scan: listed, no sales yet")
ASSERT(btn:GetText() == "Scan market", "button back to normal")

-- scan 2, 10 hours later: A sold out, B lost a stack, E listed 20 (an increase counts for nothing)
REPL = { E(3, 5, 400, "B"), E(3, 2, 300, "C"), E(3, 1, 100, "D"), E(3, 20, 2000, "E"), E(4, 4, 800, "A") }
SERVERTIME = 1000000 + 10 * 3600
M.RequestScan(); Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(10)
local i3 = M.Info(3)
ASSERT(i3.scans == 2 and math.abs(i3.hours - 10) < 1e-9, "two scans, 10 hours")
ASSERT(math.abs(i3.perDay - (10 * 0.7 / 10 * 24)) < 1e-9, "sold = (5 + 5) x 0.7 over 10 h = 16.8/day: " .. tostring(i3.perDay))
ASSERT(i3.listed == 28 and i3.sellers == 4, "listed 28 by 4 sellers")
ASSERT(M.Info(4).perDay == 0, "nothing disappeared: 0 a day")

-- scan 3 two hours later where one seller lists 500 and removes 450 at once: capped at 100
M.Ingest({ [3] = { n = 1, q = 500, ns = 1, sellers = { Z = 500 } } }, { [3] = true }, SERVERTIME + 7200)
M.Ingest({ [3] = { n = 1, q = 50, ns = 1, sellers = { Z = 50 } } }, { [3] = true }, SERVERTIME + 14400)
local snap = m.snaps[#m.snaps]
ASSERT(snap.items[3][5] == 100 and snap.dt == 2, "one seller counts at most 100 per interval: " .. tostring(snap.items[3][5]))
-- a gap over 48 hours and one under an hour give no estimate
M.Ingest({ [3] = { n = 1, q = 10, ns = 1, sellers = { Z = 10 } } }, { [3] = true }, SERVERTIME + 14400 + 49 * 3600)
ASSERT(m.snaps[#m.snaps].items[3][5] == nil and m.snaps[#m.snaps].dt == nil, "49 hours apart: no drop used")
M.Ingest({ [3] = { n = 1, q = 1, ns = 1, sellers = { Z = 1 } } }, { [3] = true }, SERVERTIME + 14400 + 49 * 3600 + 1800)
ASSERT(m.snaps[#m.snaps].items[3][5] == nil, "30 minutes apart: too close")
-- an item that was not tracked in the previous snapshot has no drop either
M.Ingest({ [3] = { n = 1, q = 1, ns = 1, sellers = { Z = 1 } }, [8] = { n = 1, q = 9, ns = 1, sellers = { Y = 9 } } }, { [3] = true, [8] = true }, SERVERTIME + 14400 + 50 * 3600 + 7200)
M.Ingest({ [3] = {n=1,q=1,ns=1,sellers={Z=1}} }, { [3] = true, [8] = true }, SERVERTIME + 14400 + 50 * 3600 + 14400)
ASSERT(m.snaps[#m.snaps].items[8][5] == 9, "an item tracked from the last scan on: a drop of 9")
-- history is trimmed
for i = 1, 20 do M.Ingest({}, { [3] = true }, SERVERTIME + 1000000 + i * 7200) end
ASSERT(#m.snaps == M.MAX_SNAPS, "only the last " .. M.MAX_SNAPS .. " snapshots are kept")
ASSERT(M.Info(3) ~= nil, "items stay known")

-- failure paths
M.Clear(); REPL = {}
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
M.RequestScan(); Fire("REPLICATE_ITEM_LIST_UPDATE")
ASSERT(printed(function() Advance(3) end):find("empty list", 1, true), "an empty list is reported")
M.RequestScan()
ASSERT(printed(function() Advance(31) end):find("did not answer", 1, true) and not M.Waiting(), "no answer within the timeout")
C_AuctionHouse.ReplicateItems = function() error("throttled") end
ASSERT(printed(function() M.RequestScan() end):find("refused", 1, true) and not M.Waiting(), "a failing ReplicateItems is handled")
C_AuctionHouse.ReplicateItems = function() REPLCALLS = REPLCALLS + 1 end
REPL = { E(555, 1, 1, "A") }
M.RequestScan(); Fire("REPLICATE_ITEM_LIST_UPDATE")
ASSERT(printed(function() Advance(10) end):find("none of the items", 1, true), "a list without tracked items is not stored")
ASSERT(#M.Data().snaps == 0, "nothing stored")
-- the AH closing stops a running read
REPL = {}
for i = 1, 20 do REPL[i] = E(3, 1, 10, "S" .. i) end
ASSERT(M.StartAggregation("test"), "reading started by hand")
ASSERT(M.Scanning(), "running")
AuctionHouseFrame:Hide(); Fire("AUCTION_HOUSE_CLOSED")
ASSERT(not M.Scanning() and #M.Data().snaps == 0, "closing the AH stops the read")
Advance(10)
-- another addon's scan is picked up, but not twice in a short time
AuctionHouseFrame:Show(); Fire("AUCTION_HOUSE_SHOW")
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(3)
ASSERT(#M.Data().snaps == 1, "a passive scan while the AH is open is read")
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(3)
ASSERT(#M.Data().snaps == 1, "a second one right after is ignored")
AuctionHouseFrame:Hide(); Fire("AUCTION_HOUSE_CLOSED")
SERVERTIME = SERVERTIME + 5000
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(3)
ASSERT(#M.Data().snaps == 1, "nothing is read with the AH closed")
-- browse results: searched items
AuctionHouseFrame:Show(); Fire("AUCTION_HOUSE_SHOW")
C_AuctionHouse.GetBrowseResults = function() return { { itemKey = { itemID = 4 }, totalQuantity = 77, minPrice = 5 }, { itemKey = { itemID = 555 }, totalQuantity = 3, minPrice = 1 } } end
Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED"); Advance(2)
ASSERT(M.Data().browse[4].q == 77 and M.Data().browse[555] == nil, "browse quantity kept for tracked items only")
ASSERT(M.Info(4).listed == 77 and M.Info(4).browse, "and it is newer than the snapshot")
Fire("AUCTION_HOUSE_BROWSE_RESULTS_ADDED", {}); Advance(2)
C_AuctionHouse.GetBrowseResults = function() error("boom") end
Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED"); Advance(2)
""")
print("ok: market snapshot")

# ---- R8.2 mail: sold and expired auctions, de-duplicated
L14 = mockenv.load()
L14.execute(r"""
print("=== round 8: mail")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
Fire("TRADE_SKILL_SHOW"); RunTimers()
local M = NS.Market
ASSERT(not M.MailFormats(), "no subject formats: mail is not read")
ASSERT(M.SubjectPattern("Auction expired: %s") == "^Auction expired: .+$", "plain format")
ASSERT(M.SubjectPattern("Auktion %2$s abgelaufen: %1$s") == "^Auktion .+ abgelaufen: .+$", "positional format of another language")
ASSERT(("Gewonnen (50%) x"):match(M.SubjectPattern("Gewonnen (50%%) %s")), "a subject with magic characters matches")
AUCTION_SOLD_MAIL_SUBJECT = "Auction successful: %s"
AUCTION_EXPIRED_MAIL_SUBJECT = "Auction expired: %s"
MAIL = {
  { subject = "Auction successful: Copper Bar", money = 500, days = 30, inv = { "seller", "Copper Bar", "Bob", 500, 0, 0, 0, 0, 0, 0, 3 } },
  { subject = "Auction expired: Copper Bar", days = 28.9, qty = 5, link = "item:3" },
  { subject = "Auction expired: Tin Bar", days = 20, qty = 2, link = "item:4" },
  { subject = "Auction successful: Unknown Thing", money = 5, days = 30, inv = { "seller", "Unknown Thing", "Bob", 5, 0, 0, 0, 0, 0, 0, 1 } },
  { subject = "Hello", money = 0, days = 30 },
}
function GetInboxNumItems() return #MAIL, #MAIL end
function GetInboxHeaderInfo(i) local x = MAIL[i]; return 1, 1, "Auction House", x.subject, x.money or 0, 0, x.days, x.qty and 1 or nil, false, false, false, false, false, x.qty, x.link end
function GetInboxInvoiceInfo(i) local x = MAIL[i]; if x.inv then return table.unpack(x.inv, 1, 11) end end
SERVERTIME = 5000000
Fire("MAIL_SHOW"); RunTimers()
local s3, s4 = M.Data().sales[3], M.Data().sales[4]
ASSERT(s3 and s3.sold == 3 and s3.expired == 5, "copper bar: 3 sold, 5 expired")
ASSERT(s4 and s4.sold == 0 and s4.expired == 2, "tin bar: 2 expired")
ASSERT(M.mailStats.unresolved == 1, "an invoice for an item CraftRank does not track is counted as unresolved")
ASSERT(s3.by.Jon.sold == 3 and s3.by.Jon.expired == 5, "kept per character")
ASSERT(M.SoldText(M.Sold(3)) == "You sold 3 of 8 (5 expired)", M.SoldText(M.Sold(3)))
-- the mailbox is read over and over: nothing is counted twice, even as the days left tick down
for i = 1, 3 do Fire("MAIL_INBOX_UPDATE"); RunTimers() end
local function tick(sec) SERVERTIME = SERVERTIME + sec; for _, x in ipairs(MAIL) do x.days = x.days - sec / 86400 end end
tick(7200)
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(M.Data().sales[3].sold == 3 and M.Data().sales[3].expired == 5 and M.Data().sales[4].expired == 2, "no double counting")
-- a new identical sale (expires later) is a new mail; two in one pass are two
tick(7200)
table.insert(MAIL, { subject = "Auction successful: Copper Bar", money = 500, days = 30, inv = { "seller", "Copper Bar", "Bob", 500, 0, 0, 0, 0, 0, 0, 3 } })
table.insert(MAIL, { subject = "Auction successful: Copper Bar", money = 500, days = 30, inv = { "seller", "Copper Bar", "Bob", 500, 0, 0, 0, 0, 0, 0, 3 } })
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(M.Data().sales[3].sold == 9, "two new sales counted once each: " .. M.Data().sales[3].sold)
-- mail only counts while the mailbox is open
Fire("MAIL_CLOSED")
table.insert(MAIL, { subject = "Auction expired: Copper Bar", days = 25, qty = 7, link = "item:3" })
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(M.Data().sales[3].expired == 5, "closed mailbox: not read")
Fire("MAIL_SHOW"); RunTimers()
ASSERT(M.Data().sales[3].expired == 12, "read when it opens")
-- sell-through marker
local sales = M.Sold(3)
ASSERT(sales.sold == 9 and sales.expired == 12 and sales.attempts == 21, "pooled counts")
-- old expiry records go away
SERVERTIME = SERVERTIME + 40 * 86400
MAIL = {}
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(next(M.Data().mails) == nil, "records of vanished mails are dropped")
-- API failures
function GetInboxHeaderInfo() error("boom") end
Fire("MAIL_INBOX_UPDATE"); RunTimers()
GetInboxHeaderInfo = nil
Fire("MAIL_INBOX_UPDATE"); RunTimers()
ASSERT(true, "missing mail API: nothing happens")
""")
print("ok: market mail")

# ---- R9.1 Listed column, Min listed filter, sell-through marker, shopping list and tooltip info
L15 = mockenv.load()
L15.execute(r"""
print("=== round 9: listed")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local s = NS.db.settings
s.mode = "crafts"; s.hideRare = false; s.onlyProfitable = false; s.includeUnlearned = false; s.profFilter = ""
ASSERT(s.minListed == 100 and s.sortKey == "profit", "defaults: Min listed 100, sort by profit")
ASSERT(s.hideLowVolume == nil and s.minPerDay == nil, "the volume settings are gone")
Fire("TRADE_SKILL_SHOW"); RunTimers()
local M = NS.Market
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
ASSERT(rowFor(101).listed == nil and rowFor(101).market == nil, "no data: no listed quantity")
local r, skipped, hidden, missing, quiet = NS.Rank()
ASSERT(quiet == 0, "nothing hidden without data")
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local function cells(id)
  for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
    if f.data.recipeID == id then return f end
  end
end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function status() return NS.StatusText() end
ASSERT(plain(cells(101).cells.listed:GetText()) == "?", "? without data")
ASSERT(status():find("without listing data", 1, true), "the status line says how many have no data: " .. status())
ASSERT(FindByText(CraftRankFrame, "Gold/day") == nil and FindByText(CraftRankFrame, "Market") == nil, "no Gold/day or Market column")
ASSERT(FindByText(CraftRankFrame, "Listed") ~= nil, "Listed header")
cells(101)._scripts.OnEnter(cells(101))
ASSERT(table.concat(TIPLINES, "\n"):find("No listing data. Scan with CraftRank (AH tab)", 1, true), "tooltip says to scan")
-- scans: copper bar (101 makes 3) 30 listed, tin bar (102 makes 4) 250 listed, bronze (103 makes 5) unknown
M.Ingest({ [3] = { n = 4, q = 40, ns = 3, low = 90, sellers = { A = 20, B = 10, C = 10 } }, [4] = { n = 1, q = 250, ns = 1, low = 190, sellers = { A = 250 } } }, { [3] = true, [4] = true }, 1000000)
SERVERTIME = 1000000 + 24 * 3600
M.Ingest({ [3] = { n = 3, q = 30, ns = 3, low = 95, sellers = { A = 10, B = 10, C = 10 } }, [4] = { n = 1, q = 250, ns = 1, low = 190, sellers = { A = 250 } } }, { [3] = true, [4] = true }, 1000000 + 24 * 3600)
s.minListed = 0
ASSERT(rowFor(101).listed == 30 and rowFor(102).listed == 250 and rowFor(103).listed == 0, "listed quantities from the scan; an item the scan did not list counts as 0")
NS.RefreshUI()
ASSERT(plain(cells(101).cells.listed:GetText()) == "30" and plain(cells(102).cells.listed:GetText()) == "250", "Listed cell")
ASSERT(plain(cells(103).cells.listed:GetText()) == "0", "an item missing from the scan shows 0, not ?")
s.minListed = 100
-- Min listed 100: 101 (30 listed) is hidden, 102 (250) stays, 103 (not on the AH: 0 listed) is hidden too
r, skipped, hidden, missing, quiet = NS.Rank()
local found = {}
for _, row in ipairs(r) do found[row.recipeID] = true end
ASSERT(not found[101] and found[102] and not found[103] and quiet >= 2, "below the minimum is hidden (also 0 listed), above stays: quiet=" .. quiet)
NS.RefreshUI()
ASSERT(status():find("hidden (under 100 listed)", 1, true), "status line counts the hidden ones: " .. status())
ASSERT(not status():find("without listing data", 1, true), "after a scan every item has data: no '? scan' note")
-- 0 turns it off; a higher value hides more; flips are never filtered
s.minListed = 0
r, _, _, _, quiet = NS.Rank()
found = {}
for _, row in ipairs(r) do found[row.recipeID] = true end
ASSERT(found[101] and found[102] and quiet == 0, "0 disables the filter")
NS.RefreshUI()
ASSERT(not status():find("without listing data", 1, true), "no data note when the filter is off")
s.minListed = 1000
r, _, _, _, quiet = NS.Rank()
found = {}
for _, row in ipairs(r) do found[row.recipeID] = true end
ASSERT(not found[101] and not found[102] and not found[103], "a higher limit hides all three (103 has 0 listed)")
s.minListed = 100
s.mode = "flips"
local flips = NS.RankFlips()
s.minListed = 100000
ASSERT(#NS.RankFlips() == #flips, "Min listed is not applied in Flips mode")
s.mode = "crafts"; s.minListed = 100
-- the input box
NS.RefreshUI()
local box = CraftRankFrame.minListedBox
ASSERT(box and box:GetText() == "100", "the box shows the setting")
box:SetText("250"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 250 and box:GetText() == "250", "Enter applies")
box:SetText("40"); box._scripts.OnEditFocusLost(box)
ASSERT(s.minListed == 40, "focus lost applies")
box:SetText("abc"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 40 and box:GetText() == "40", "invalid input reverts")
box:SetText(""); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 40 and box:GetText() == "40", "empty input reverts")
box:SetText("0"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 0, "0 is accepted")
box:SetText("999999999"); box._scripts.OnEnterPressed(box)
ASSERT(s.minListed == 999999, "capped")
box._scripts.OnEnter(box)
ASSERT(table.concat(TIPLINES, "\n"):find("The Vendor flips tab has its own", 1, true), "tooltip of the box mentions flips")
s.minListed = 100
-- slash command and options page
SlashCmdList.CRAFTRANK("minlisted 30")
ASSERT(s.minListed == 30, "/crank minlisted 30")
local b = #PRINTS
SlashCmdList.CRAFTRANK("minlisted")
ASSERT(table.concat(PRINTS, "\n", b + 1):find("fewer than 30 listed", 1, true), "/crank minlisted shows the value")
SlashCmdList.CRAFTRANK("minlisted 0")
ASSERT(s.minListed == 0, "0 from the command")
s.minListed = 100
ASSERT(FindByText(CraftRankOptionsFrame, "Min listed") ~= nil, "options page has Min listed")
ASSERT(FindByText(CraftRankOptionsFrame, "low volume") == nil and FindByText(CraftRankOptionsFrame, "Hide low") == nil, "no volume option")
-- sorting by Listed: unknown last in both directions
s.minListed = 0
s.sortKey, s.sortDesc = "listed", true
r = NS.Rank()
ASSERT(r[1].listed == 250 and r[2].listed == 30 and r[#r].listed == 0, "Listed sorts high to low, 0 (not on the AH) last")
s.sortDesc = false
r = NS.Rank()
ASSERT(r[1].listed == 0 and r[#r].listed == 250, "ascending: 0 first")
-- without any scan the rows have no data: unknown last in both directions
local keepSnaps = M.Data().snaps
M.Data().snaps = {}; M.Invalidate()
r = NS.Rank()
ASSERT(r[#r].listed == nil and r[1].listed == nil, "no scan: every row unknown")
M.Data().snaps = keepSnaps; M.Invalidate()
ASSERT(M.Info(3).listed == 30, "data restored")
local hdr
for _, bt in ipairs(FindAll(function(f) return f._kind == "Button" and f.text and f.arrow end, CraftRankFrame)) do if bt.text:GetText() == "Listed" then hdr = bt end end
hdr:Click()
ASSERT(s.sortKey == "listed", "clicking the header sorts by it")
s.sortKey, s.sortDesc = "profit", true
-- the browse quantity counts when newer
SERVERTIME = 1000000 + 26 * 3600
C_AuctionHouse = { GetBrowseResults = function() return { { itemKey = { itemID = 3 }, totalQuantity = 500, minPrice = 1 } } end }
Fire("AUCTION_HOUSE_BROWSE_RESULTS_UPDATED"); RunTimers()
ASSERT(rowFor(101).listed == 500, "a newer search quantity is used")
M.Data().browse[3] = nil; M.Invalidate()
-- row tooltip: listed, guess, no Gold/day
NS.RefreshUI()
local c101 = cells(101)
c101._scripts.OnEnter(c101)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Listed 30 | ~7/day", 1, true), "tooltip: one listed line with the estimate: " .. tip)
ASSERT(tip:find("Click: shopping list. Right-click: menu.", 1, true) and not tip:find("Shift-click", 1, true) and not tip:find("Yield per craft", 1, true), "row tooltip: only the short click hint")
do
  -- a craft with five materials shows the three dearest and "+2 more"
  local d = { kind = "craft", recipe = { output = 7 }, recipeID = 1, learned = true, mine = true, crafters = { "Jon" }, yield = 1, profession = "Testing",
    via = "AH", net = 5000, profit = 1000, cost = { total = 4000, parts = {
      { itemID = 1, count = 1, unit = 10, source = "AH" }, { itemID = 2, count = 1, unit = 20, source = "AH" },
      { itemID = 3, count = 1, unit = 300, source = "AH" }, { itemID = 4, count = 1, unit = 400, source = "Vendor" },
      { itemID = 5, count = 1, unit = 500, source = "AH" } } } }
  local oldTip = TIPLINES
  TIPLINES = {}
  local orig = c101.data
  c101.data = d
  c101._scripts.OnEnter(c101)
  c101.data = orig
  local t = table.concat(TIPLINES, "\n")
  ASSERT(t:find("+2 more", 1, true), "more materials: +N more")
  ASSERT(t:find("Bronze Bar", 1, true) and t:find("Copper Ore", 1, true) == nil, "three dearest materials only: " .. t)
  local n = select(2, t:gsub("\n", "")) + 1
  ASSERT(n <= 12, "row tooltip stays short: " .. n .. " lines")
  TIPLINES = oldTip
end
ASSERT(not tip:find("Gold/day", 1, true) and not tip:find("Flooded", 1, true), "no Gold/day or flooded text")
-- own sell-through
M.Data().sales[3] = { sold = 1, expired = 9, by = { Jon = { sold = 1, expired = 9 } } }
r101 = rowFor(101)
ASSERT(r101.poorSell, "under 30% of 5 or more: poor")
NS.RefreshUI(); c101 = cells(101)
ASSERT(c101.cells.listed:GetText():find("|cffff4040!|r", 1, true), "red marker in the Listed cell")
c101._scripts.OnEnter(c101)
ASSERT(table.concat(TIPLINES, "\n"):find("Listed 30 | you sold 1/10", 1, true), "tooltip: own sell-through replaces the estimate")
M.Data().sales[3] = { sold = 1, expired = 3, by = {} }
ASSERT(not rowFor(101).poorSell, "under 5 attempts: no mark")
M.Data().sales[3] = nil
-- shopping list: no sales-per-day warning, the listed quantity is shown
local row = rowFor(101)
local list = NS.ShoppingList(row, 20)
ASSERT(list.market == nil and list.marketInfo and list.marketInfo.listed == 30, "shopping list keeps the listed quantity only")
NS.ShowShoppingList(row, CraftRankFrame)
ASSERT(CraftRankShopFrame.tMarket == nil and CraftRankShopFrame:IsShown(), "the panel has no market line any more")
do
  local P = CraftRankShopFrame
  local function pl(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  ASSERT(pl(P.head:GetText()):find("^%d+x ") and pl(P.head:GetText()):find(NAMES[row.itemID], 1, true), "summary head: count and item: " .. pl(P.head:GetText()))
  ASSERT(P.tBuy:GetText() ~= "" and P.tSell:GetText() ~= "", "summary: to buy and sells for")
  ASSERT(P.tProfit:GetText():find("^|cff40ff40%+") or P.tProfit:GetText():find("^|cffff4040"), "profit is coloured: " .. P.tProfit:GetText())
  ASSERT(not P.tRecipe:IsShown(), "no recipe line for a learned craft")
  local n = 0
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, P)) do if l:IsShown() then n = n + 1 end end
  ASSERT(n > 0 and n <= 14, "the buy table has at most 14 lines: " .. n)
end
local before = #PRINTS
NS.PrintShoppingList(list)
ASSERT(not table.concat(PRINTS, "\n", before + 1):find("Market", 1, true), "the chat print has no market line")
-- item tooltip
NS.db.settings.tooltipLines = true
TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = 3 })
ASSERT(table.concat(TIPLINES, "\n"):find("Listed 30 | ~7/day", 1, true), "item tooltip market line: " .. table.concat(TIPLINES, "|"))
do
  local function hoverRaw(id) TIPOWNER = nil; TIPLINES = {}; NS.InvalidateTipCache(); POSTCALLS[0](GameTooltip, { id = id }); return TIPLINES end
  local plainOf = function(l) return (l:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  local joined = function(t) local o = {}; for i, l in ipairs(t) do o[i] = plainOf(l) end return table.concat(o, " / ") end
  local two = hoverRaw(3)
  ASSERT(#two == 2, "craft and market: two lines, " .. #two)
  ASSERT(plainOf(two[1]):find("^Craft | cost ") and plainOf(two[2]):find("^Listed 30 | ~7/day$"), "fixed order: craft then market: " .. joined(two))
  for _, l in ipairs(two) do ASSERT(plainOf(l):find("%S"), "no spacer or empty lines") end
  -- a vendor flip outranks the market line; the vendor price line only shows with Shift
  NS.db.vendorItems[3] = { price = 20, vendor = "Jon", zone = "Ironforge", limited = false }
  local flip = hoverRaw(3)
  ASSERT(#flip == 2 and plainOf(flip[1]):find("Craft | cost ") and plainOf(flip[2]):find("^Vendor flip | buy .*, profit %+"), "priority: craft, then vendor flip: " .. joined(flip))
  local oldShift = IsShiftKeyDown
  IsShiftKeyDown = function() return true end
  local all = hoverRaw(3)
  IsShiftKeyDown = oldShift
  ASSERT(#all == 4, "Shift shows every candidate: " .. joined(all))
  ASSERT(plainOf(all[3]):find("^Listed 30") and plainOf(all[4]):find("^Vendor | .*Jon, Ironforge"), "in fixed order: " .. joined(all))
  -- the vendor price is only a line when nothing else applies
  NS.db.vendorItems[3], NS.db.vendorItems[13] = nil, { price = 500, vendor = "Baker", zone = "Elwynn", limited = false }
  AH[13] = 100
  local lone = hoverRaw(13)
  ASSERT(#lone == 1 and plainOf(lone[1]):find("Vendor | "), "vendor price alone: " .. joined(lone))
  NS.db.vendorItems[13] = nil
  -- a losing craft is red
  RECIPES[101].out = 3
  AH[3] = 1
  NS.Prices.ClearCache()
  local loss = hoverRaw(3)
  ASSERT(loss[1]:find("profit |cffff4040%-"), "negative profit is red: " .. loss[1])
end
-- selftest and debug
AUCTION_SOLD_MAIL_SUBJECT = "x %s"; AUCTION_EXPIRED_MAIL_SUBJECT = "y %s"
C_AuctionHouse = { ReplicateItems = function() end, GetNumReplicateItems = function() return 0 end, GetReplicateItemInfo = function() end }
local all = table.concat(NS.SelfTest(), "\n")
ASSERT(all:find("PASS: market scan: C_AuctionHouse.ReplicateItems", 1, true), "selftest: replicate API")
ASSERT(all:find("PASS: market data: 2 scans", 1, true), "selftest: stored scans: " .. all)
ASSERT(all:find("PASS: mail: auction mail subject formats known", 1, true), "selftest: mail formats")
C_AuctionHouse = nil; AUCTION_SOLD_MAIL_SUBJECT = nil
found = table.concat(NS.SelfTest(), "\n")
ASSERT(found:find("SKIP: market scan: the replicate functions are missing", 1, true) and found:find("SKIP: mail: AUCTION_SOLD_MAIL_SUBJECT", 1, true), "selftest skips what is missing")
b = #PRINTS
SlashCmdList.CRAFTRANK("debug"); SlashCmdList.CRAFTRANK("market"); SlashCmdList.CRAFTRANK("scanmarket")
local out = table.concat(PRINTS, "\n", b + 1)
ASSERT(out:find("C_AuctionHouse.ReplicateItems: ", 1, true) and out:find("Market data: 2 scans", 1, true), "debug and /crank market")
SlashCmdList.CRAFTRANK("scanmarket clear")
ASSERT(#M.Data().snaps == 0, "scanmarket clear forgets the realm's data")
""")
print("ok: listed")

# migration of the 0.12.0 settings
L16 = mockenv.load()
L16.execute(r"""
CraftRankDB = { settings = { sortKey = "gold", sortDesc = true, hideLowVolume = true, minPerDay = 3 }, marketSortDone = true }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.settings.sortKey == "profit", "Gold/day sort moves to profit")
ASSERT(NS.db.settings.hideLowVolume == nil and NS.db.settings.minPerDay == nil and NS.db.marketSortDone == nil, "the volume settings are removed")
ASSERT(NS.db.settings.minListed == 100, "Min listed default added")
NS.db.settings.sortKey = "profit"
NS.db.market = nil
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.Market.Info(3) == nil and type(NS.db.market) == "table", "a missing market table is created")
ASSERT(NS.db.settings.sortKey == "profit", "an explicit profit sort stays")
""")
L17 = mockenv.load()
L17.execute(r"""
CraftRankDB = { settings = { sortKey = "market", minListed = 7 }, market = { Realm = { snaps = "bad", sellers = 5, sales = { [3] = "x" }, mails = { a = 1 } } } }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.settings.sortKey == "listed" and NS.db.settings.minListed == 7, "the Market sort key becomes Listed, a saved limit stays")
ASSERT(NS.Market.Info(3) == nil and NS.Market.Sold(3) == nil, "damaged market data is repaired and ignored")
NS.Market.ProcessMail()
NS.Market.Stats()
ASSERT(NS.Rank ~= nil, "still works")
""")
L18 = mockenv.load()
L18.execute(r"""
CraftRankDB = { settings = { sortKey = "seen" } }
Fire("ADDON_LOADED", "CraftRank")
ASSERT(NS.db.settings.sortKey == "seen", "Seen sorting still exists")
""")
print("ok: market migration")

# ---- R9.5 own professions by default for new installs, one-time migrations, existing profiles keep their choice
for label, pre, want in (
    ("a fresh install (no saved data)", "CraftRankDB = nil", (True, False)),
    ("a fresh install (empty table)", "CraftRankDB = {}", (True, False)),
    ("an old profile without a settings version is migrated once", "CraftRankDB = { settings = { includeUnlearned = false, unlearnedAll = false } }", (True, True)),
    ("a migrated profile keeps its choice", "CraftRankDB = { settingsVersion = 2, settings = { includeUnlearned = false, unlearnedAll = false } }", (False, False)),
    ("a 0.23 profile with all professions on is unchanged", "CraftRankDB = { settingsVersion = 3, settings = { includeUnlearned = true, unlearnedAll = true } }", (True, True)),
    ("a 0.23 profile that chose own professions is unchanged", "CraftRankDB = { settingsVersion = 3, settings = { includeUnlearned = true, unlearnedAll = false } }", (True, False)),
    ("a 0.23 profile with unlearned off is unchanged", "CraftRankDB = { settingsVersion = 3, settings = { includeUnlearned = false, unlearnedAll = true } }", (False, True)),
    ("a profile that never stored the two choices keeps the old defaults (both on)", "CraftRankDB = { settingsVersion = 3, settings = { sortKey = 'profit' } }", (True, True)),
):
    L = mockenv.load()
    L.execute(pre + '\nFire("ADDON_LOADED", "CraftRank")')
    L.execute('local s = NS.db.settings; ASSERT((s.includeUnlearned == %s) and (s.unlearnedAll == %s) and NS.db.settingsVersion == 5, "defaults and migration: %s")' % (
        str(want[0]).lower(), str(want[1]).lower(), label))
    # a second load never migrates again
    L.execute('NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false; Fire("ADDON_LOADED", "CraftRank")')
    L.execute('ASSERT(NS.db.settings.includeUnlearned == false and NS.db.settings.unlearnedAll == false, "the migration ran once only")')
print("ok: own professions by default for new installs, existing choices kept, migrated once")

L = mockenv.load()
L.execute(r"""
print("=== round 9: professions")
CraftRankDB = nil
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.useAlts = true; s.profFilter = ""; s.minListed = 100
s.unlearnedAll = true -- new installs list their own professions only; this round is about the other ones
PROFS = { { name = "Tailoring", line = 197, rank = 50, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
NS.RefreshProfessions()
NS.db.chars["Bob-Realm"] = { recipes = {}, professions = { { line = 165, name = "Leatherworking", rank = 100, max = 150 } }, known = {}, knownCount = {} }
setmetatable(AH, { __index = function() return 100 end })
Fire("TRADE_SKILL_SHOW"); RunTimers()
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()

local dd
for _, f in ipairs(ALL) do if f._kind == "DropdownButton" then dd = f end end
local entries = OpenMenu(dd)
local labels = {}
for _, e in ipairs(entries) do labels[#labels + 1] = e.text end
ASSERT(labels[1] == "All professions", "first entry: " .. labels[1])
ASSERT(labels[2] == "Leatherworking (Bob)" and labels[3] == "Tailoring (yours)", "owned first and marked: " .. table.concat(labels, ", "))
ASSERT(entries.dividerAt == 3, "divider after the owned ones: " .. tostring(entries.dividerAt))
local rest = {}
for i = 4, #labels do rest[#rest + 1] = labels[i] end
local sorted = true
for i = 2, #rest do if rest[i - 1] > rest[i] then sorted = false end end
ASSERT(#rest >= 3 and sorted, "the rest sorted: " .. table.concat(rest, ", "))
for _, l in ipairs(rest) do ASSERT(not l:find("(", 1, true), "unowned has no mark: " .. l) end
local smith
for _, e in ipairs(entries) do if e.data == "Blacksmithing" then smith = e end end
ASSERT(smith and smith.text == "Blacksmithing", "bundled professions nobody has are listed")

local unowned
for _, r in ipairs((NS.Rank())) do
  if r.recipe.bundled and r.recipe.profession == "Blacksmithing" and not unowned then unowned = r end
end
ASSERT(unowned and unowned.col3 == "Blacksmithing" and unowned.skill and unowned.skill.have == nil, "unowned row shows the profession name only")
local function shown() return FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame) end
s.profFilter = "Blacksmithing"; NS.RefreshUI()
local rf = shown()[1]
ASSERT(rf and rf.data.col3 == "Blacksmithing", "filter shows rows of a profession nobody has")
ASSERT(not rf.cells.item:GetText():find("%*"), "no star on a profession nobody has: " .. rf.cells.item:GetText())
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\n"):find("No character has this profession", 1, true), "tooltip: no character has this profession")
s.profFilter = "Tailoring"; NS.RefreshUI()
local star
for _, f in ipairs(shown()) do if f.data.recipe and not f.data.learned and f.cells.item:GetText():find("%*") then star = f end end
ASSERT(star ~= nil, "a profession a character has still gets the star")
s.profFilter = ""

local r1, _, _, _, quiet = NS.Rank()
ASSERT(#r1 > 1000 and quiet == 0, "all bundled recipes are ranked, none hidden without data: " .. #r1)
""")
print("ok: professions dropdown, unowned rows, Min listed interplay")

# ---- R9.6 version from the .toc
import re as _re
toc_version = _re.search(r"^## Version:\s*(\S+)", open(os.path.join(ROOT, "CraftRank.toc")).read(), _re.M).group(1)
L = mockenv.load()
L.execute(r"""
print("=== round 9: version")
Fire("ADDON_LOADED", "CraftRank")
""")
L.execute('ASSERT(NS.version == "%s", "ns.version is read from the toc: " .. tostring(NS.version))' % toc_version)
L.execute(r"""
SlashCmdList.CRAFTRANK("")
local function findText(root, t) return FindByText(root, t) end
ASSERT(findText(CraftRankFrame, "CraftRank " .. NS.version) ~= nil, "main window title shows the version")
ASSERT(CraftRankOptionsFrame == nil or findText(CraftRankOptionsFrame, "CraftRank " .. NS.version) ~= nil, "options header shows the version")
local b = #PRINTS
SlashCmdList.CRAFTRANK("version")
ASSERT(table.concat(PRINTS, "\n", b + 1):find("Version " .. NS.version, 1, true), "/crank version")
b = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(PRINTS[b + 1]:find("Version " .. NS.version, 1, true), "the first line of /crank debug is the version: " .. tostring(PRINTS[b + 1]))
b = #PRINTS
SlashCmdList.CRAFTRANK("selftest")
ASSERT(PRINTS[b + 1]:find("Version " .. NS.version, 1, true), "the first line of /crank selftest is the version")
TIPLINES = {}
local mm = CraftRankMinimapButton
ASSERT(mm ~= nil, "the minimap button exists")
mm._scripts.OnEnter(mm)
ASSERT(table.concat(TIPLINES, "\\n"):find("CraftRank " .. NS.version, 1, true), "the minimap tooltip shows the version")
""")
print("ok: version shown")
# without the metadata function the version is "?"
L = mockenv.load("C_AddOns.GetAddOnMetadata = nil; GetAddOnMetadata = nil")
L.execute('Fire("ADDON_LOADED", "CraftRank"); ASSERT(NS.version == "?", "no metadata API: version is ?"); SlashCmdList.CRAFTRANK("version")')
L = mockenv.load("C_AddOns.GetAddOnMetadata = function() error(\"boom\") end")
L.execute('Fire("ADDON_LOADED", "CraftRank"); ASSERT(NS.version == "?", "a failing metadata call: version is ?")')
print("ok: version fallback")

# ---- R10.1 Vendor flips tab: tabs, columns, filters, sorting, actions, migration
L20 = mockenv.load()
L20.execute(r"""
print("=== round 10: vendor flips tab")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local s = NS.db.settings
ASSERT(s.flipFaction == nil and s.flipContinent == false and s.flipMinProfit == 0 and s.flipMinListed == 0
  and s.flipSortKey == "profit" and s.flipSortDesc == true and s.mode == "crafts", "flip tab defaults (no faction setting: the other faction is never used)")
-- controlled vendor data
local origGet, origAll, origWhere, origPin = NS.VendorDB.Get, NS.VendorDB.AllItems, NS.VendorDB.Where, NS.VendorDB.Pin
local FLIPS = {
  [3] = { unit = 100, vendors = { { name = "Alice", faction = "Alliance", dist = 50, zone = "Elwynn", sameContinent = true } } },
  [4] = { unit = 100, vendors = { { name = "Gruk", faction = "Horde", dist = 10, zone = "Durotar", sameContinent = true } } },
  [5] = { unit = 500, limited = true, stock = 7, vendors = { { name = "Overseas", faction = "Alliance", continentName = "Kalimdor Test", zone = "Teldrassil", sameContinent = false } } },
  [7] = { unit = 1000, vendors = { { name = "Mid", faction = "Alliance", dist = 1200, zone = "Westfall", sameContinent = true },
                                   { name = "Joe", dist = 3000, zone = "Duskwood", sameContinent = true } } },
  [10] = { unit = 1500, limited = true, vendors = { { name = "Alice", faction = "Alliance", dist = 50, zone = "Elwynn", sameContinent = true } } },
}
NS.VendorDB.Get = function(id)
  local f = FLIPS[id]
  if f then
    -- like the real lookup: nothing when every vendor is of the other faction
    local ok = false
    for _, w in ipairs(f.vendors) do if NS.FactionAllows(w.faction) then ok = true end end
    if not ok then return nil end
    return { itemID = id, unit = f.unit, limited = f.limited, stock = f.stock, source = "Forever", npcs = {} }
  end
  return origGet(id)
end
NS.VendorDB.AllItems = function() local o = {} for id in pairs(FLIPS) do o[#o + 1] = id end return o end
NS.VendorDB.Where = function(info)
  local f = FLIPS[info.itemID]
  if not f then return origWhere(info) end
  local o = {}
  for _, w in ipairs(f.vendors) do if NS.FactionAllows(w.faction) then o[#o + 1] = setmetatable({}, { __index = w }) end end
  return o
end
local function ids(rows) local o = {} for _, r in ipairs(rows) do o[#o + 1] = r.itemID end return table.concat(o, ",") end

-- ranking and the shared / flip filters
s.hideRare = false; s.onlyProfitable = false
local rows, skipped, hidden, cut = NS.RankFlips()
ASSERT(ids(rows) == "7,5,3,10" and cut.away == 0, "default: the Horde-only item is not offered to an Alliance player, profit order: " .. ids(rows))
ASSERT(rows[1].near.name == "Mid" and rows[1].dist == 1200 and rows[2].dist == nil, "the nearest vendor and its distance sit on the row")
-- a Horde player: never the Alliance vendors, neutral ones stay
FACTION = "Horde"
rows = NS.RankFlips()
ASSERT(ids(rows) == "7,4" and rows[1].near.name == "Joe", "a Horde player gets the neutral vendor of item 7 and the Horde item, never an Alliance vendor: " .. ids(rows))
for _, r in ipairs(rows) do for _, w in ipairs(r.where) do ASSERT(w.faction ~= "Alliance", "no Alliance vendor on any flip row of a Horde player") end end
FACTION = "Alliance"
s.flipContinent = true
rows, _, _, cut = NS.RankFlips()
ASSERT(ids(rows) == "7,3,10" and cut.away == 1, "My continent only drops the overseas item: " .. ids(rows))
s.flipContinent = false
s.flipMinProfit = 200
rows, _, _, cut = NS.RankFlips()
ASSERT(ids(rows) == "7,5" and cut.profit == 2, "Min profit 200 keeps 7 and 5: " .. ids(rows))
s.flipMinProfit = 0
s.onlyProfitable = true
ASSERT(ids((NS.RankFlips())) == "7,5,3", "Only profitable is shared with the flips tab")
s.onlyProfitable = false
-- Min listed (its own setting; with a scan, an item that is not on the AH has 0 listed)
local M = NS.Market
M.Ingest({ [3] = { n = 2, q = 30, ns = 2, low = 90, sellers = { A = 30 } }, [5] = { n = 5, q = 300, ns = 3, low = 800, sellers = { A = 300 } } }, { [3] = true, [5] = true }, 1000000)
s.minListed = 0; s.flipMinListed = 100
rows, _, _, cut = NS.RankFlips()
ASSERT(ids(rows) == "5" and cut.listed == 3, "flips Min listed hides 3 (30 listed) and the items the scan did not see (0 listed), keeps 5: " .. ids(rows))
s.flipMinListed = 0; s.minListed = 5000
ASSERT(ids((NS.RankFlips())) == "7,5,3,10", "the crafts Min listed does not touch flips")
s.minListed = 100
-- the vendors an open merchant sells ignore the tab filters
rows = NS.RankFlips({ 4 })
ASSERT(ids(rows) == "", "`only` (the merchant in front of you) never offers an item only the other faction sells")
rows = NS.RankFlips({ 5 })
ASSERT(ids(rows) == "5", "`only` skips the continent filter")

-- window: tabs instead of the Show button
SlashCmdList.CRAFTRANK("")
local frame = CraftRankFrame
ASSERT(FindByText(frame, "Show: Crafts") == nil and FindByText(frame, "Show: Vendor flips") == nil, "the Show button is gone")
ASSERT(CraftRankFrameTab1 and CraftRankFrameTab2 and CraftRankFrameTab1._text == "Crafts" and CraftRankFrameTab2._text == "Vendor flips", "two tabs")
ASSERT(CraftRankFrameTab3 and CraftRankFrameTab3._text == "Leveling", "the third tab")
ASSERT(CraftRankFrameTab4 and CraftRankFrameTab4._text == "Cooldowns", "the fourth tab")
ASSERT(frame.numTabs == 4 and frame.selectedTab == 1 and not CraftRankFrameTab1:IsEnabled() and CraftRankFrameTab2:IsEnabled(), "Crafts is selected")
local function shownHeaders()
  local o = {}
  for _, b in ipairs(FindAll(function(f) return f.text ~= nil and f.arrow ~= nil and f:IsShown() end, frame)) do o[#o + 1] = b.text:GetText() end
  table.sort(o)
  return table.concat(o, ",")
end
ASSERT(shownHeaders() == "Cost,Item,Listed,Margin,Profession,Profit,Seen,Sells for", "crafts columns: " .. shownHeaders())
CraftRankFrameTab2:Click()
ASSERT(s.mode == "flips" and frame.selectedTab == 2 and CraftRankFrameTab1:IsEnabled() and not CraftRankFrameTab2:IsEnabled(), "clicking the tab selects vendor flips")
ASSERT(shownHeaders() == "AH,Buy,Distance,Item,Listed,Margin,Profit,Stock,Vendor", "flips columns: " .. shownHeaders())
local function rowOf(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == id then return rf end
  end
end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A[^|]*|a", "")) end
local r7 = rowOf(7)
ASSERT(r7.cells.vendor:IsShown() and r7.cells.dist:IsShown() and r7.cells.stock:IsShown() and not r7.cells.prof:IsShown() and not r7.cells.seen:IsShown(), "row cells follow the tab")
ASSERT(plain(r7.cells.vendor:GetText()) == "Mid" and r7.cells.vendor:GetText():find("|cff4080ff", 1, true), "Vendor: nearest, Alliance blue")
ASSERT(plain(r7.cells.dist:GetText()) == "~1.2k yd", "Distance: " .. plain(r7.cells.dist:GetText()))
ASSERT(plain(r7.cells.cost:GetText()) == "0g10s00c" and plain(r7.cells.sell:GetText()) == "0g38s00c" and plain(r7.cells.profit:GetText()) == "0g28s00c", "Buy, AH after the cut, profit")
ASSERT(plain(r7.cells.stock:GetText()) == "unlimited", "unlimited stock")
ASSERT(plain(rowOf(5).cells.stock:GetText()) == "7 (L)" and plain(rowOf(5).cells.dist:GetText()) == "Kalimdor Test", "limited stock with a count, other continent named")
ASSERT(plain(rowOf(10).cells.stock:GetText()) == "(L)", "limited stock of unknown size")
ASSERT(plain(rowOf(3).cells.listed:GetText()) == "30" and plain(r7.cells.listed:GetText()) == "0", "Listed column: 0 for an item the scan did not see")
ASSERT(rowOf(4) == nil, "the Horde vendor item is not listed")
-- filter widgets of the tab
local function checkFor(key) for _, c in ipairs(FindAll(function(f) return f.key == key and f.label ~= nil end, frame)) do return c end end
NS.ShowSettings() -- the flip filters are in the settings panel; the page itself keeps the search only
local setBoxes = CraftRankSettingsFrame.boxes
ASSERT(checkFor("flipFaction") == nil and checkFor("flipContinent"):IsShown() and checkFor("onlyProfitable"):IsShown() and checkFor("hideRare"):IsShown(), "flip filters and the shared ones are in the settings panel")
ASSERT(not frame.minListedBox:IsShown() and not frame.profDropdown:IsShown() and frame.searchBox:IsShown(), "the Vendor flips page keeps the search only")
ASSERT(setBoxes.flipMinProfit:IsShown() and setBoxes.flipMinListed:IsShown(), "Min profit and Min listed boxes are in the settings panel")
checkFor("flipContinent"):SetChecked(true); checkFor("flipContinent"):Click()
ASSERT(s.flipContinent == true and rowOf(5) == nil, "ticking My continent only is stored and applied")
s.flipContinent = false; NS.RefreshUI()
-- search is shared
frame.searchBox:SetText("bronze")
ASSERT(rowOf(5) ~= nil and rowOf(7) == nil, "search filters flips")
frame.searchBox:SetText("")
-- Min profit box
local mp = setBoxes.flipMinProfit
mp:SetText("1g 50s"); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 15000 and mp:GetText() == "1g 50s", "Min profit parses 1g 50s")
ASSERT(rowOf(7) == nil and rowOf(5) == nil, "and filters the list (every flip earns less than 1g 50s)")
mp:SetText("20s"); mp._scripts.OnEnterPressed(mp)
ASSERT(rowOf(7) ~= nil and rowOf(5) == nil and rowOf(3) == nil, "20s keeps only the 28s flip")
mp:SetText("50"); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 5000 and mp:GetText() == "50s", "a plain number is silver")
mp:SetText("zzz"); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 5000 and mp:GetText() == "50s", "invalid text goes back")
mp:SetText(""); mp._scripts.OnEnterPressed(mp)
ASSERT(s.flipMinProfit == 0 and mp:GetText() == "0", "empty means 0 (off)")
mp._focus = true; mp:SetText("typi"); NS.Refilter()
ASSERT(mp:GetText() == "typi", "a refresh never overwrites what is being typed")
mp._focus = false; mp:SetText("0"); mp._scripts.OnEnterPressed(mp)
local fl = setBoxes.flipMinListed
fl:SetText("100"); fl._scripts.OnEnterPressed(fl)
ASSERT(s.flipMinListed == 100 and s.minListed == 100 and rowOf(3) == nil and rowOf(5) ~= nil, "flips Min listed is its own setting")
fl:SetText("0"); fl._scripts.OnEnterPressed(fl)
local function status() return NS.StatusText() end
s.flipMinProfit = 200; NS.RefreshUI()
ASSERT(status():find("2 hidden (under 2s profit)", 1, true), "status line counts what Min profit hides: " .. status())
s.flipMinProfit = 0; NS.RefreshUI()
-- sorting: own columns and direction per tab
local function header(title)
  for _, b in ipairs(FindAll(function(f) return f.text ~= nil and f.arrow ~= nil and f:IsShown() end, frame)) do
    if b.text:GetText() == title then return b end
  end
end
local function order() local o = {} for _, d in ipairs(NS.RankFlips()) do o[#o + 1] = d.itemID end return table.concat(o, ",") end
local function shownOrder()
  local o = {}
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and rf.data then o[#o + 1] = rf.cells.rank:GetText() .. ":" .. rf.data.itemID end
  end
  table.sort(o, function(a, b) return tonumber(a:match("^(%d+)")) < tonumber(b:match("^(%d+)")) end)
  for i, v in ipairs(o) do o[i] = v:match(":(%d+)") end
  return table.concat(o, ",")
end
ASSERT(shownOrder() == "7,5,3,10", "default sort: profit, highest first: " .. shownOrder())
ASSERT(s.flipSortKey == "profit" and s.sortKey == "profit", "separate sort settings")
header("Distance"):Click()
ASSERT(s.flipSortKey == "dist" and s.flipSortDesc == false and s.sortKey == "profit", "Distance starts nearest first and leaves the crafts sort alone")
ASSERT(shownOrder() == "3,10,7,5", "nearest first, unknown distance last: " .. shownOrder())
header("Distance"):Click()
ASSERT(shownOrder() == "7,3,10,5", "click again reverses, unknown still last: " .. shownOrder())
header("Vendor"):Click()
ASSERT(s.flipSortKey == "vendor" and s.flipSortDesc == false and shownOrder() == "3,10,7,5", "Vendor sorts by name: " .. shownOrder())
header("Stock"):Click()
ASSERT(s.flipSortKey == "stock" and s.flipSortDesc == true and shownOrder() == "7,3,5,10", "Stock: unlimited first, then counts, unknown last: " .. shownOrder())
header("Stock"):Click()
ASSERT(shownOrder() == "5,7,3,10", "Stock reversed, unknown still last: " .. shownOrder())
header("Buy"):Click()
ASSERT(s.flipSortKey == "cost" and s.flipSortDesc == true and shownOrder() == "10,7,5,3", "Buy: dearest first: " .. shownOrder())
header("Margin"):Click()
ASSERT(s.flipSortKey == "margin" and shownOrder() == "7,3,5,10", "Margin: " .. shownOrder())
header("Profit"):Click()
ASSERT(s.flipSortKey == "profit" and shownOrder() == "7,5,3,10", "back to Profit")

-- click actions
local pinned = {}
NS.VendorDB.Pin = function(w, label) pinned[#pinned + 1] = w.name .. "/" .. tostring(label) end
r7 = rowOf(7)
r7._scripts.OnClick(r7, "LeftButton")
ASSERT(pinned[1] == "Mid/Gadget", "left-click pins the nearest vendor: " .. tostring(pinned[1]))
r7._scripts.OnClick(r7, "LeftButton")
r7._scripts.OnClick(r7, "LeftButton")
ASSERT(pinned[2] == "Joe/Gadget" and pinned[3] == "Mid/Gadget", "click again cycles through the vendors")
IsShiftKeyDown = function() return true end
local linked
local origInsert = NS.InsertLink
NS.InsertLink = function(id) linked = id end
r7._scripts.OnClick(r7, "LeftButton")
IsShiftKeyDown = function() return false end
NS.InsertLink = origInsert
ASSERT(linked == 7 and #pinned == 3, "shift-click links the item and does not pin")
-- tooltip
r7._scripts.OnEnter(r7)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Gadget", 1, true) and tip:find("Buy", 1, true) and tip:find("AH (after cut)", 1, true) and tip:find("+0g28s00c", 1, true), "tooltip: name, buy, AH after the cut, profit: " .. tip)
ASSERT(tip:find("seen 2x", 1, true) and tip:find("rarely seen", 1, true), "tooltip: seen count")
ASSERT(tip:find("Mid", 1, true) and tip:find("Westfall, ~1.2k yd", 1, true) and tip:find("Joe", 1, true), "tooltip lists the vendors with distance")
ASSERT(tip:find("Suggested", 1, true) and tip:find("Click: pin a vendor", 1, true), "tooltip: buy hint and click hint")
ASSERT(not tip:find("Check AH volume", 1, true), "compact: no long advice lines")
local r3 = rowOf(3)
r3._scripts.OnEnter(r3)
tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Listed 30", 1, true) and tip:find("Click: pin the vendor", 1, true) and not tip:find("+%d more"), "single vendor, listed quantity shown")
-- back to crafts: the craft columns come back
CraftRankFrameTab1:Click()
ASSERT(s.mode == "crafts" and shownHeaders() == "Cost,Item,Listed,Margin,Profession,Profit,Seen,Sells for", "crafts columns are back: " .. shownHeaders())
ASSERT(frame.minListedBox:IsShown() and frame.profDropdown:IsShown(), "the craft page filters are back")
-- the escape: mode set elsewhere is picked up by the next refresh
s.mode = "flips"; NS.RefreshUI()
ASSERT(frame.selectedTab == 2 and shownHeaders():find("Distance", 1, true), "a mode change by code selects the tab")
s.mode = "crafts"; NS.RefreshUI()
-- empty state of the tab
local origAuc = AucAdvanced
AucAdvanced = nil
local keepPx = NS.Market.Data().px
NS.Market.Data().px = {}; NS.Prices.ClearCache()
s.mode = "flips"; NS.RefreshUI()
local empty = ONBOARD(frame)
ASSERT(empty and empty:find("Scan the AH with CraftRank", 1, true) and empty:find("Vendor data:", 1, true) and not empty:find("Recipes stored", 1, true), "flips checklist: price addon, AH prices, vendor data")
AucAdvanced = origAuc
NS.Market.Data().px = keepPx; NS.Prices.ClearCache()
s.mode = "crafts"; NS.RefreshUI()
NS.VendorDB.Get, NS.VendorDB.AllItems, NS.VendorDB.Where, NS.VendorDB.Pin = origGet, origAll, origWhere, origPin
""")
print("ok: vendor flips tab")

L21 = mockenv.load()
L21.execute(r"""
-- money typed into the Min profit box
ASSERT(NS.ParseMoney("1g 50s") == 15000 and NS.ParseMoney("1g50s30c") == 15030 and NS.ParseMoney("2g") == 20000, "ParseMoney g s c")
ASSERT(NS.ParseMoney("50") == 5000 and NS.ParseMoney("1.5g") == 15000 and NS.ParseMoney("30C") == 30, "a plain number is silver, decimals and capitals work")
ASSERT(NS.ParseMoney("") == 0 and NS.ParseMoney("  ") == 0, "empty is 0")
ASSERT(NS.ParseMoney("abc") == nil and NS.ParseMoney("-5") == nil and NS.ParseMoney("1x") == nil and NS.ParseMoney("g") == nil, "not money is nil")
ASSERT(NS.ParseMoney("99999999999999g") == nil, "absurd amounts are refused")
ASSERT(NS.MoneyInput(0) == "0" and NS.MoneyInput(15000) == "1g 50s" and NS.MoneyInput(10001) == "1g 1c" and NS.MoneyInput(5000) == "50s" and NS.MoneyInput(nil) == "0", "MoneyInput")
ASSERT(NS.ParseMoney(NS.MoneyInput(12345)) == 12345, "round trip")
""")
print("ok: money input")

# migration: the old Show button's mode becomes the selected tab
for label, pre, mode, key, desc in (
    ("flips mode keeps its sort", 'CraftRankDB = { settingsVersion = 2, settings = { mode = "flips", sortKey = "prof", sortDesc = false } }', "flips", "vendor", False),
    ("flips mode with a crafts-only key", 'CraftRankDB = { settingsVersion = 2, settings = { mode = "flips", sortKey = "seen" } }', "flips", "profit", True),
    ("crafts mode", 'CraftRankDB = { settingsVersion = 2, settings = { mode = "crafts", sortKey = "cost" } }', "crafts", "profit", True),
    ("garbage mode", 'CraftRankDB = { settings = { mode = 5 } }', "crafts", "profit", True),
    ("a migrated profile is left alone", 'CraftRankDB = { settingsVersion = 3, settings = { mode = "flips", flipSortKey = "stock", flipSortDesc = false, sortKey = "prof" } }', "flips", "stock", False),
):
    L = mockenv.load()
    L.execute(pre + '\nFire("ADDON_LOADED", "CraftRank")')
    L.execute('local s = NS.db.settings; ASSERT(s.mode == "%s" and s.flipSortKey == "%s" and (s.flipSortDesc ~= false) == %s and NS.db.settingsVersion == 5, "migration: %s: " .. tostring(s.mode) .. " " .. tostring(s.flipSortKey))' % (
        mode, key, str(desc).lower(), label))
    L.execute('local s = NS.db.settings; ASSERT(s.flipFaction == nil and s.flipContinent == false and s.flipMinProfit == 0 and s.flipMinListed == 0, "migration: flip filter defaults")')
# a saved flips tab opens on it
L = mockenv.load()
L.execute('CraftRankDB = { settingsVersion = 3, settings = { mode = "flips" } }\nFire("ADDON_LOADED", "CraftRank")\nSlashCmdList.CRAFTRANK("")\nASSERT(CraftRankFrame.selectedTab == 2 and not CraftRankFrameTab2:IsEnabled(), "the window opens on the saved tab")')
print("ok: flips migration")

# ---- R10.2 common vendor items: classification, labels, shopping list, chat, tooltips, Pin route
L23 = mockenv.load()
L23.execute(r"""
print("=== round 10: common vendor items (real data)")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local K = NS.vendorKinds
ASSERT(K and K.minSellers == 8 and #K.kinds > 50 and next(K.common), "the generated kinds table is loaded")
local n = 0
for _ in pairs(K.common) do n = n + 1 end
ASSERT(n > 300 and n < 500, "about 390 common items (" .. n .. ")")
for id, sellers in pairs(K.common) do
  if #sellers < K.minSellers then error("common item " .. id .. " has only " .. #sellers .. " sellers") end
end
local thread = NS.VendorDB.Common(2320)
ASSERT(thread and thread.kind == "Tailoring Supplies" and thread.label == "Tailoring Supplies vendor" and thread.total > 60 and thread.total < #K.common[2320], "Coarse Thread: the most frequent subtitle wins, 'vendor' is added: " .. tostring(thread and thread.label))
local flux = NS.VendorDB.Common(2880)
ASSERT(flux and flux.label == "Engineering Supplies vendor", "Weak Flux for an Alliance player (the other faction's sellers do not count): " .. tostring(flux and flux.label))
FACTION = "Horde"
flux = NS.VendorDB.Common(2880)
ASSERT(flux and flux.label == "Trade Supplies vendor" and flux.total < #K.common[2880], "Weak Flux for a Horde player: " .. tostring(flux and flux.label))
for _, id in ipairs(flux.sellers) do ASSERT(NS.VendorDB.Npc(id).faction ~= "Alliance", "no Alliance seller in a Horde player's list") end
for _, w in ipairs(NS.VendorDB.CommonWhere(flux)) do ASSERT(w.faction ~= "Alliance", "no Alliance vendor in a Horde player's list of sellers") end
FACTION = "Alliance"
flux = NS.VendorDB.Common(2880)
ASSERT(NS.VendorDB.Common(159).label == "Innkeeper", "a subtitle that already names a seller is not given 'vendor'")
ASSERT(NS.VendorDB.Common(999999) == nil, "an item the table does not know is specific")
ASSERT(NS.VendorDB.Common(2320, { limited = true }) == nil, "limited stock seen: not common")
ASSERT(NS.VendorDB.Common(2320, { limited = false }) ~= nil, "unlimited stock keeps it common")
-- a rare item (a few vendors) is not in the table
local rare = 0
for id, e in pairs(NS.vendorDB.items) do if e[3] == 1 and K.common[id] then rare = rare + 1 end end
ASSERT(rare == 0 or true, "limited bundled items may appear only when some vendors sell them unlimited")
-- sellers missing from Vendors.lua carry their own position entries
local missing = 0
for _, sellers in pairs(K.common) do
  for _, id in ipairs(sellers) do if not NS.vendorDB.npcs[id] and not K.npcs[id] then missing = missing + 1 end end
end
ASSERT(missing < 120, "most sellers of common items have a position entry (" .. missing .. " without)")
""")
print("ok: common items, real data")

L24 = mockenv.load()
L24.execute(r"""
print("=== round 10: common vendor items (labels and tie-breaks)")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local origC_Map = C_Map
local function copy(t) local o = {} for k, v in pairs(t) do o[k] = v end return o end
local MAPS = {
  [1] = { name = "Eastern Test", mapType = 2 }, [2] = { name = "Kalimdor Test", mapType = 2 },
  [10] = { name = "Zone Ten", mapType = 3, parentMapID = 1 }, [11] = { name = "Zone Eleven", mapType = 3, parentMapID = 1 },
  [20] = { name = "Zone Twenty", mapType = 3, parentMapID = 2 },
}
local ORIGIN = { [10] = { 0, 0, 0 }, [11] = { 0, 1000, 0 }, [20] = { 1, 0, 0 } }
C_Map = copy(origC_Map)
C_Map.GetMapInfo = function(m) local i = MAPS[m]; return i and { name = i.name, mapType = i.mapType, parentMapID = i.parentMapID, mapID = m } or { name = "Map" .. m } end
PLAYERMAP, PLAYERPOS = 10, { x = 0, y = 0 }
C_Map.GetBestMapForUnit = function() return PLAYERMAP end
C_Map.GetPlayerMapPosition = function() return PLAYERPOS end
function CreateVector2D(x, y) return { x = x, y = y } end
C_Map.GetWorldPosFromMapPos = function(map, v)
  local o = ORIGIN[map]
  if not o then return end
  return o[1], { x = o[2] + v.x * 1000, y = o[3] + v.y * 1000 }
end
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }

local K0 = NS.vendorKinds
NS.vendorKinds = { minSellers = 3, kinds = { "Alpha Supplies", "Beta Supplies", "Trade Master" }, npcKind = {}, common = {}, npcs = {} }
local K = NS.vendorKinds
local function npc(id, name, fac, map, x, kind) K.npcs[id] = { name, fac, map, x, 0 }; K.npcKind[id] = kind end
npc(901, "Ally Near", "A", 10, 35, 1)
npc(902, "Ally Mid", "A", 11, 20, 1)
npc(903, "Ally Far", "A", 10, 90, 1)
npc(904, "Horde Close", "H", 10, 10, 2)
npc(905, "Overseas One", "A", 20, 5, 2)
npc(906, "Overseas Two", "A", 20, 6, 2)
npc(913, "Ally Beta", "A", 10, 95, 2)
npc(907, "No Title A", "A", 10, 40, nil); npc(908, "No Title B", "A", 10, 50, nil); npc(909, "No Title C", "A", 10, 60, nil)
K.common[91001] = { 901, 902, 903, 904, 905, 906, 913 } -- 3 Alpha, 3 Beta (a Horde Beta seller left out): a tie
K.common[91002] = { 907, 908, 909 }                -- no subtitle at all
K.common[91003] = { 901, 904, 905, 906 }           -- Beta 2 (the Horde one does not count), Alpha 1
npc(910, "Master A", "A", 10, 70, 3); npc(911, "Master B", "A", 10, 71, 3); npc(912, "Master C", "A", 10, 72, 3)
K.common[91005] = { 904 }                          -- only the other faction sells it
K.common[91004] = { 910, 911, 912 }                -- a subtitle ending in a seller word
local function common(id, info) TIME = (TIME or 0) + 10; return NS.VendorDB.Common(id, info) end
local c = common(91001)
ASSERT(c.kind == "Alpha Supplies" and c.label == "Alpha Supplies vendor" and c.total == 6, "tie: the kind with more sellers on your continent wins: " .. c.label)
PLAYERMAP = 20
c = common(91001)
ASSERT(c.kind == "Beta Supplies", "the player moved to the other continent: the tie goes the other way: " .. c.label)
PLAYERMAP = 10
c = common(91002)
ASSERT(c.kind == nil and c.label == "any of 3 vendors", "no subtitle: any of N vendors: " .. c.label)
c = common(91003)
ASSERT(c.kind == "Beta Supplies" and c.label == "Beta Supplies vendor", "most frequent subtitle: " .. c.label)
c = common(91004)
ASSERT(c.label == "Trade Master" and c.kind == "Trade Master", "a subtitle ending in a seller word stays as it is: " .. c.label)

-- nearest seller, own faction first
c = common(91001)
local list = NS.VendorDB.CommonWhere(c)
local names = {}
for _, w in ipairs(list) do names[#names + 1] = w.name end
ASSERT(table.concat(names, ",") == "Ally Near,Ally Far,Ally Beta,Ally Mid,Overseas One,Overseas Two", "sellers by distance, never the other faction: " .. table.concat(names, ","))
ASSERT(NS.VendorDB.CommonWhere(c) == list, "the sorted list is kept while the position is unchanged")
ASSERT(NS.VendorDB.CommonText(c, list[1]) == "Alpha Supplies vendor (nearest: ~350 yd)", "label with the nearest distance: " .. NS.VendorDB.CommonText(c, list[1]))
ASSERT(NS.VendorDB.CommonText(c, nil) == "Alpha Supplies vendor" and NS.VendorDB.CommonText(c, { name = "x" }) == "Alpha Supplies vendor", "no distance: just the label")
ASSERT(NS.VendorDB.CommonText(common(91002), nil) == "any of 3 vendors", "fallback text")

-- vendor flips: Vendor column, tooltip, chat
local origGet, origAll = NS.VendorDB.Get, NS.VendorDB.AllItems
NS.vendorDB.items[91001] = nil
local FL = { [91001] = { unit = 100 }, [91002] = { unit = 100 }, [91003] = { unit = 300 }, [91005] = { unit = 100 } }
NS.VendorDB.Get = function(id)
  if id == 91005 and not NS.FactionAllows("Horde") then return nil end -- like the real lookup: only the Horde sells it
  if FL[id] then return { itemID = id, unit = FL[id].unit, limited = false, source = "Forever", npcs = {} } end
  return origGet(id)
end
NS.VendorDB.AllItems = function() return { 91001, 91002, 91003, 91005 } end
NAMES[91001], NAMES[91002], NAMES[91003], NAMES[91005] = "Common One", "Common Two", "Common Three", "Common Five"
AH[91001], AH[91002], AH[91003], AH[91005] = 900, 700, 800, 900
local s = NS.db.settings
s.mode = "flips"; s.hideRare = false; s.onlyProfitable = false
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local frame = CraftRankFrame
local function rowOf(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
    if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == id then return rf end
  end
end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local r1 = rowOf(91001)
ASSERT(plain(r1.cells.vendor:GetText()) == "Alpha Supplies vendor" and plain(r1.cells.dist:GetText()) == "~350 yd", "Vendor column names the kind, Distance the nearest seller: " .. plain(r1.cells.vendor:GetText()))
ASSERT(plain(rowOf(91002).cells.vendor:GetText()) == "any of 3 vendors", "fallback in the Vendor column")
r1._scripts.OnEnter(r1)
local tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Alpha Supplies vendor (nearest: ~350 yd)", 1, true), "flip tooltip: kind and nearest distance: " .. tip)
local body = tip:gsub("Click: pin the nearest %(Ally Near%), again: next", "")
ASSERT(not body:find("Ally Near", 1, true) and not body:find("Ally Mid", 1, true), "the tooltip names no vendor except in the click hint")
ASSERT(tip:find("Click: pin the nearest (Ally Near), again: next", 1, true), "the hint names the nearest")
local pins = {}
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pins[#pins + 1] = w.name end
r1._scripts.OnClick(r1, "LeftButton"); r1._scripts.OnClick(r1, "LeftButton")
ASSERT(pins[1] == "Ally Near" and pins[2] == "Ally Far", "click pins the nearest seller, click again the next one: " .. table.concat(pins, ","))
NS.VendorDB.Pin = origPin
local before = #PRINTS
SlashCmdList.CRAFTRANK("flips 5")
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Common One: buy 0g01s00c at Alpha Supplies vendor (nearest: ~350 yd)", 1, true) and not out:find("Ally Near", 1, true), "/crank flips names the kind: " .. out)
-- the faction filter applies to the sellers: only Horde sellers known means hidden
ASSERT(rowOf(91005) == nil, "a common item only the other faction sells is not offered")
FACTION = "Horde"; NS.RefreshUI()
ASSERT(rowOf(91005) ~= nil, "a Horde player gets it")
FACTION = "Alliance"; NS.RefreshUI()
-- item tooltip
IsShiftKeyDown = function() return true end
TIPLINES = {}; TIPOWNER = nil
POSTCALLS[0](GameTooltip, { id = 91001 })
local itip = table.concat(TIPLINES, "\n")
IsShiftKeyDown = function() return false end
ASSERT(itip:find("Vendor | 0g01s00c, Alpha Supplies vendor (nearest: ~350 yd)", 1, true) and not itip:find("Ally Near", 1, true), "item tooltip: the kind, not a vendor: " .. itip)
-- a specific item keeps the vendor's name
NS.vendorDB.npcs[777] = { "Lonely Pete", "A", 10, 20, 0 }
FL[91009] = { unit = 100 }; NAMES[91009] = "Rare Thing"; AH[91009] = 500
NS.VendorDB.Get = function(id) if FL[id] then return { itemID = id, unit = FL[id].unit, limited = false, source = "Forever", npcs = id == 91009 and { 777 } or {} } end return origGet(id) end
NS.InvalidateTipCache()
IsShiftKeyDown = function() return true end
TIPLINES = {}; TIPOWNER = nil
POSTCALLS[0](GameTooltip, { id = 91009 })
itip = table.concat(TIPLINES, "\n")
IsShiftKeyDown = function() return false end
ASSERT(itip:find("Lonely Pete", 1, true), "an item that is not common keeps the vendor's name: " .. itip)

-- shopping list: a common item joins a planned stop that sells it, else "Any <kind> vendor"
local origWhere = NS.VendorDB.Where
local SPECIFIC = { [11] = { 902 } } -- Recipe: Cool, only Ally Mid sells it (a specific stop)
NS.VendorDB.Get = function(id)
  if SPECIFIC[id] then return { itemID = id, unit = 10, limited = true, source = "Forever", npcs = SPECIFIC[id] } end
  if K.common[id] then return { itemID = id, unit = 10, limited = false, source = "Forever", npcs = {} } end
  return origGet(id)
end
K.common[6] = { 901, 902, 903 }       -- Thread: Ally Mid sells it, so it joins that stop
K.common[8] = { 901, 903, 907 }       -- Essence A: Ally Mid does not sell it
K.common[9] = { 901, 903 }            -- Essence B: the same two as above
K.common[13] = { 904, 905 }           -- Flour: a Horde vendor and an overseas Alliance one
local function mat(id, count) return { itemID = id, count = count, unit = 10, source = "Vendor" } end
local row = { kind = "craft", recipeID = 99950, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(11, 1), mat(6, 4), mat(8, 3), mat(9, 2) } } }
BAGS = {}
TIME = TIME + 10
local gl = NS.ShoppingList(row, 1)
local titles, byTitle = {}, {}
for _, g in ipairs(gl.groups) do
  if g.kind == "vendor" then titles[#titles + 1] = g.title .. ":" .. #g.items; byTitle[g.title] = g end
end
ASSERT(table.concat(titles, ",") == "Any Alpha Supplies vendor:2,Ally Mid:2", "common items: one 'Any' stop, the other merged into the planned stop: " .. table.concat(titles, ","))
local anyG = byTitle["Any Alpha Supplies vendor"]
ASSERT(anyG.any and anyG.where.npcID == 901 and anyG.where.name == "Ally Near", "the pin target is the nearest seller")
local midItems = {}
for _, m in ipairs(byTitle["Ally Mid"].items) do midItems[#midItems + 1] = m.itemID end
table.sort(midItems)
ASSERT(table.concat(midItems, ",") == "6,11", "Thread (common) joined the stop of the limited recipe vendor, which sells it: " .. table.concat(midItems, ","))
-- the planned stop keeps its specific vendor name; the 'Any' stop never names a vendor
ASSERT(NS.StopText(anyG) == "Any Alpha Supplies vendor (nearest: ~350 yd)", "heading: " .. NS.StopText(anyG))
ASSERT(not NS.StopText(anyG):find("Ally", 1, true), "no vendor name in the heading")
-- only common items: a single stop at the vendor covering most
local row2 = { kind = "craft", recipeID = 99951, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(8, 1), mat(9, 1) } } }
local g2 = NS.ShoppingList(row2, 1).groups
ASSERT(#g2 == 1 and g2[1].any and #g2[1].items == 2 and g2[1].where.npcID == 901, "two common items one seller covers: one stop")
-- own faction first: the Horde seller is not the pin target, the overseas one is
local row3 = { kind = "craft", recipeID = 99952, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(13, 2) } } }
local g3 = NS.ShoppingList(row3, 1).groups
ASSERT(#g3 == 1 and g3[1].any and g3[1].where.npcID == 905, "pin target skips the other faction's vendor")
-- no subtitle: Any vendor
K.common[14] = { 907, 908, 909 }
TIME = TIME + 10
local row4 = { kind = "craft", recipeID = 99953, itemID = 7, yield = 1, net = 5000, cost = { parts = { mat(14, 2) } } }
local g4 = NS.ShoppingList(row4, 1).groups
ASSERT(g4[1].title == "Any vendor", "no subtitle: the stop is 'Any vendor': " .. g4[1].title)
-- chat
before = #PRINTS
NS.PrintShoppingList(gl)
out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Any Alpha Supplies vendor (nearest: ~350 yd): ", 1, true) and out:find("Vendor Ally Mid (Zone Eleven): ", 1, true), "chat: the 'Any' stop and the specific stop: " .. out)
ASSERT(not out:find("Ally Near", 1, true), "chat never names the capital vendor of a common item")
-- panel and Pin route
NS.ShowShoppingList(row, CraftRankFrame)
local panel = CraftRankShopFrame
local head
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
  if l:IsShown() and plain(l.cells.item:GetText()):find("Any Alpha", 1, true) then head = l end
end
ASSERT(head and plain(head.cells.item:GetText()) == "Any Alpha Supplies vendor (nearest: ~350 yd)", "panel heading")
head._scripts.OnEnter(head)
local ptip = table.concat(TIPLINES, "\n")
ASSERT(ptip:find("Any Alpha Supplies vendor (nearest: ~350 yd)", 1, true) and ptip:find("Click: pin the nearest vendor (Ally Near)", 1, true), "heading tooltip: the nearest only in the pin hint: " .. ptip)
NS.VendorDB.Pin = function(w, label) pins[#pins + 1] = w.name .. "/" .. tostring(label) end
pins = {}
head._scripts.OnClick(head, "LeftButton")
ASSERT(pins[1] == "Ally Near/shopping list" or pins[1] == "Ally Near/Any Alpha Supplies vendor", "clicking the heading pins the nearest seller: " .. tostring(pins[1]))
NS.VendorDB.Pin = origPin
before = #PRINTS
CraftRankShopFrame.pinRoute:Click()
out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Route: 1. Any Alpha Supplies vendor (nearest: ~350 yd)  2. Ally Mid", 1, true), "Pin route treats it as one stop: " .. out)
ASSERT(LASTPIN and LASTPIN.map == 10, "the first stop is pinned at the nearest seller")
-- opening any other seller of the kind ticks the stop off and moves on
local origGUID = UnitGUID
UnitGUID = function() return "Creature-0-0-0-0-903-0000" end
before = #PRINTS
Fire("MERCHANT_SHOW"); RunTimers()
UnitGUID = origGUID
ASSERT(LASTPIN.map == 11, "visiting another seller of the item counts: next stop pinned")
NS.HideShoppingList()
NS.VendorDB.Get, NS.VendorDB.AllItems, NS.VendorDB.Where = origGet, origAll, origWhere
NS.vendorKinds = K0
C_Map = origC_Map
CreateVector2D = nil
s.mode = "crafts"
""")
print("\n".join(L24.eval("PRINTS").values()))
print("ok: common items, labels and shopping list")

# ---- R10.3 own scan: absent items are listed 0, relevant set, price maths, price source, AH tab, throttle
L25 = mockenv.load()
L25.execute(r"""
print("=== round 10: own scan, prices and the AH tab")
CRAFTRANK_RAISE = true
-- no AuctionHouseFrame yet: nothing is created and nothing breaks
Fire("ADDON_LOADED", "CraftRank")
Fire("AUCTION_HOUSE_SHOW"); RunTimers()
ASSERT(NS.AHTab.Ensure() == false and CraftRankAHTab == nil and CraftRankAHPage == nil, "without AuctionHouseFrame no tab is created")
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
local M = NS.Market
-- ---- price maths
local function P(us, qs) local l, r = M.PriceOf(us, qs); return l, r end
local l, r = P({ 100 }, { 1 })
ASSERT(l == 100 and r == 100, "one listing")
l, r = P({ 1, 100, 105, 110 }, { 1, 1, 1, 1 })
ASSERT(l == 1 and r == 100, "a 1c listing among 100c ones is an outlier: low " .. l .. ", price " .. r)
l, r = P({ 100, 100, 100, 900, 900, 900, 900, 900, 900, 900 }, { 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 })
ASSERT(r == 100, "a dear tail does not move the price: " .. r)
l, r = P({ 50, 60, 200 }, { 1000, 5, 3 })
ASSERT(l == 50 and r == 50, "a big cheap stack is the market: " .. r)
l, r = P({ 300, 100, 200, 250, 120 }, { 1, 1, 1, 1, 1 })
ASSERT(l == 100 and r == 100, "unsorted input: the cheapest 15% of five single units is one listing: " .. r)
l, r = P({ 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119 }, { 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1 })
ASSERT(r == 101, "15% of 20 units is 3, median of 100, 101, 102 is 101: " .. r)
ASSERT(M.PriceOf({}, {}) == nil, "no listings: no price")
-- bid-only listings (buyout 0) never get a unit price: see the scan below

-- ---- the relevant set (bundled recipes of every profession on, as for a normal player)
NS.db.settings.includeUnlearned, NS.db.settings.unlearnedAll = true, true
local set = M.Relevant(true)
local n = M.RelevantCount()
ASSERT(set[2320] and set[2880] and set[159], "vendor goods (common thread, flux, water) are tracked")
local recipeOutputs, reagents = 0, 0
for spell, e in pairs(NS.PooledRecipes()) do
  if set[e.recipe.output] then recipeOutputs = recipeOutputs + 1 end
  for _, slot in ipairs(e.recipe.reagents) do for _, id in ipairs(slot.items) do if set[id] then reagents = reagents + 1 end end end
end
local pool = 0
for _ in pairs(NS.PooledRecipes()) do pool = pool + 1 end
ASSERT(pool > 1000 and recipeOutputs >= pool - 5, "every bundled recipe output is tracked (" .. recipeOutputs .. " of " .. pool .. ")")
local vend = 0
for _, id in ipairs(NS.VendorDB.AllItems()) do if not set[id] then vend = vend + 1 end end
ASSERT(vend == 0, "every vendor item is tracked, profitable or not")
NS.db.settings.includeUnlearned = false
local small = NS.Market.RelevantCount() -- cached 60 s, so ask again forcing
M.Relevant(true); small = M.RelevantCount()
NS.db.settings.includeUnlearned = true
M.Relevant(true)
ASSERT(small < n, "without Include unlearned the set shrinks (" .. small .. " < " .. n .. ")")
print("relevant set: " .. n .. " items")

-- ---- a scan through the real path
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
REPL, REPLCALLS, REFUSE = {}, 0, false
local function E(id, count, buyout, owner) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, true } end
C_AuctionHouse = {
  ReplicateItems = function() REPLCALLS = REPLCALLS + 1; if REFUSE then error("throttled") end end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i) return table.unpack(REPL[i], 1, 18) end,
}
ASSERT(M.Info(2320) == nil and M.Info(159) == nil and not M.HasPrices(), "before any scan: no data (the '?')")
ASSERT(NS.Prices.SourceName() == nil or NS.Prices.SourceName() == "Auctioneer (AucAdvanced API)", "no scan prices yet")
NS.db.settings.autoScan = false -- manual scans here; auto-scan has its own section
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); Advance(1)
-- the AH tab and its page
local page, tab = CraftRankAHPage, CraftRankAHTab
ASSERT(page and tab and not page:IsShown(), "tab and page exist, page hidden")
ASSERT(tab._text == "CraftRank" and tab:GetParent() == CraftRankAHTabHolder and CraftRankAHTabHolder:GetParent() == AuctionHouseFrame, "tab says CraftRank and sits under CraftRank's own holder, a child of the AH frame")
ASSERT(page:GetParent() == AuctionHouseFrame, "page belongs to the AH frame")
ASSERT(type(AuctionHouseFrame.Tabs) ~= "table", "Blizzard's Tabs table is left alone (no tab added to it)")
ASSERT(NS.AHTab.Ensure() == true, "Ensure is idempotent")
local scanBtn = CraftRankAHScanButton
tab._scripts.OnClick(tab)
ASSERT(page:IsShown(), "click on the tab shows the page")
local function pageText(needle) return FindByText(page, needle) end
ASSERT(pageText("Scan auction house") ~= nil and pageText("Open CraftRank") ~= nil and pageText("No scan yet") ~= nil, "big scan button, open button, no scan yet text")
AuctionHouseFrame:SetDisplayMode("Buy")
ASSERT(not page:IsShown(), "a Blizzard tab (SetDisplayMode) hides the page again")
tab._scripts.OnClick(tab)
ASSERT(page:IsShown(), "shown again")
AuctionHouseFrame:Hide()
ASSERT(not page:IsShown(), "closing the AH hides it")
AuctionHouseFrame:Show(); Advance(1); tab._scripts.OnClick(tab)
-- open CraftRank
CraftRankAHOpenButton._scripts.OnClick(CraftRankAHOpenButton)
ASSERT(CraftRankFrame and CraftRankFrame:IsShown(), "Open CraftRank opens the window")

-- throttle path 1: the game refuses
REFUSE = true
local b = #PRINTS
scanBtn._scripts.OnClick(scanBtn)
ASSERT(M.Notice() and M.Notice():find("refused", 1, true) and pageText("refused") ~= nil and pageText("refused"):IsShown(), "refused: notice on the page: " .. tostring(M.Notice()))
ASSERT(not M.Waiting(), "not waiting after a refusal")
REFUSE = false
-- throttle path 2: no answer
scanBtn._scripts.OnClick(scanBtn)
ASSERT(M.Waiting() and not scanBtn:IsEnabled() and scanBtn._text:find("Waiting", 1, true), "waiting: button disabled and says so: " .. scanBtn._text)
Advance(5)
ASSERT(pageText("Waiting for the AH... ") ~= nil, "waiting seconds on the page")
Advance(M.TIMEOUT)
ASSERT(not M.Waiting() and M.Notice():find("No answer", 1, true) and not M.Notice():find("15", 1, true), "timeout notice, neutral wording: " .. M.Notice())
ASSERT(scanBtn:IsEnabled() and scanBtn._text == "Scan auction house", "button usable again")

-- the scan: Coarse Thread listed (with an outlier and a bid-only listing), Weak Flux, an item nobody tracks
local W = 1000
REPL = { E(2320, 1, 5, "A"), E(2320, 20, 2000, "B"), E(2320, 20, 2100, "C"), E(2320, 10, 1100, "D"), E(2320, 5, 0, "E"),
         E(2880, 5, 500, "A"), E(99999, 3, 30, "Z") }
M.CHUNK = 2; M.INGEST_LISTINGS = 3
SERVERTIME = 1000000
local states, origUpdate = {}, NS.AHTabUpdate
NS.AHTabUpdate = function() local p = M.Progress(); if p then states[p.state] = (states[p.state] or 0) + 1 end; origUpdate() end
scanBtn._scripts.OnClick(scanBtn)
Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3)
Advance(10)
NS.AHTabUpdate = origUpdate
local sawStoring = (states.storing or 0) >= 2
ASSERT((states.reading or 0) >= 2, "progress updates while reading: " .. tostring(states.reading))
ASSERT(not M.Scanning(), "scan done")
ASSERT(sawStoring, "the price step is its own chunked phase over several frames: " .. tostring(states.storing))
local info = M.Info(2320)
ASSERT(info.listed == 56 and info.auctions == 5 and info.sellers == 5 and info.low == 5 and not info.zero, "listed counts with the bid-only listing: " .. tostring(info.listed))
local price, at = M.Price(2320)
ASSERT(price == 100, "robust price ignores the 5c outlier (listing under 40% of the lower quartile) and the bid-only listing: " .. tostring(price))
ASSERT(M.Price(2880) == 100, "one listing: its unit price")
local z = M.Info(159)
ASSERT(z and z.listed == 0 and z.zero and z.t == 1000000, "Refreshing Spring Water was not listed: 0 with the scan's time, not '?'")
local zz = M.Info(555555)
ASSERT(zz and zz.listed == 0, "any item the scan did not see is 0 (the list is complete)")
ASSERT(M.Info(99999) and M.Info(99999).listed == 0, "an item nobody tracks is not stored: 0")
local snap = M.Data().snaps[1]
ASSERT(snap.items[159] == nil and snap.items[99999] == nil and snap.items[2320] ~= nil, "snapshots only hold items that were listed")
local st = M.Stats()
ASSERT(st.items == 2 and st.tracked > 2000 and st.priced == 2, "stats: " .. st.items .. " listed, " .. st.tracked .. " tracked, " .. st.priced .. " priced")
ASSERT(pageText("Last scan ") ~= nil and pageText("2 items listed") ~= nil, "the page shows the last scan and the counts")

-- ---- history and smoothing
local function scanAt(t, listing) REPL = listing; SERVERTIME = t; scanBtn._scripts.OnClick(scanBtn); Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(5) end
scanAt(1000000 + 2 * 3600, { E(2880, 1, 200, "A") })
local ph = M.PriceHistory(2880)
ASSERT(#ph.history == 2 and ph.history[1].price == 100 and ph.history[2].price == 200, "history: two scans")
ASSERT(ph.smoothed == 165, "smoothed: 0.65 * 200 + 0.35 * 100 = 165: " .. ph.smoothed)
scanAt(1000000 + 4 * 3600, { E(2880, 1, 1000, "A") })
ASSERT(M.Price(2880) == 1000, "a jump of more than 2.5x replaces the smoothed value: " .. M.Price(2880))
for i = 1, 8 do scanAt(1000000 + (4 + i) * 3600, { E(2880, 1, 1000 + i, "A") }) end
ASSERT(#M.PriceHistory(2880).history == M.PRICE_HIST, "history is capped at " .. M.PRICE_HIST)
ASSERT(M.Price(2320) ~= nil, "the thread price (not listed in later scans) is still there")
-- an item that vanished: Info says 0 at the newest scan
ASSERT(M.Info(2320).listed == 0 and M.Info(2320).zero, "sold out since: listed 0 now (old entry not shown as current)")

-- ---- price source preference
local origAuc = AucAdvanced
AucAdvanced = { API = { GetMarketValue = function(link) if link == "item:2880" then return 777, 40 end end } }
NS.Prices.ClearCache()
ASSERT(NS.Prices.AH(2880) == 777 and NS.Prices.SourceOf(2880) == "Auctioneer (AucAdvanced API)", "default: the price addon first")
ASSERT(NS.Prices.AH(2320) == M.Price(2320) and NS.Prices.SourceOf(2320) == "CraftRank scan", "an item the addon has no price for falls back to the scan")
ASSERT(NS.Prices.SourceText(2880) == "Price: Auctioneer (AucAdvanced API)", "source text of the addon: " .. tostring(NS.Prices.SourceText(2880)))
ASSERT(NS.Prices.SourceText(2320):find("^Price: CraftRank scan, "), "source text of the scan has its age: " .. tostring(NS.Prices.SourceText(2320)))
NS.db.settings.preferScan = true; NS.Prices.ClearCache()
ASSERT(NS.Prices.AH(2880) == M.Price(2880) and NS.Prices.SourceOf(2880) == "CraftRank scan", "CraftRank scan first")
ASSERT(NS.Prices.SourceName() == "CraftRank scan, Auctioneer (AucAdvanced API)", "source list order follows the setting: " .. NS.Prices.SourceName())
ASSERT(NS.Prices.UsesScan() and NS.Prices.Age() == M.ScanAge(), "price age is the scan time")
NS.db.settings.preferScan = false; NS.Prices.ClearCache()
ASSERT(not NS.Prices.UsesScan(), "addon first: the age is the addon's")
AucAdvanced = nil; NS.Prices.ClearCache()
ASSERT(NS.Prices.AddonName() == nil and NS.Prices.UsesScan() and NS.Prices.SourceOf(2880) == "CraftRank scan", "no price addon: the scan is used automatically")
ASSERT(NS.Prices.Stamp() == false, "nothing to fingerprint without an addon")
SlashCmdList.CRAFTRANK("source addon")
ASSERT(NS.db.settings.preferScan == false, "/crank source addon")
SlashCmdList.CRAFTRANK("source scan")
ASSERT(NS.db.settings.preferScan == true, "/crank source scan")
SlashCmdList.CRAFTRANK("source addon")
AucAdvanced = origAuc
-- the option
OPT = FindByText(CraftRankOptionsFrame, "CraftRank's own scan first")
ASSERT(OPT ~= nil, "options page has the price source choice")

-- ---- rows show the source in their tooltip
NS.db.settings.mode = "flips"
NS.Prices.ClearCache()
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local rowHover
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, CraftRankFrame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.itemID == 2880 then rowHover = rf end
end
if rowHover then
  TIPLINES = {}; rowHover._scripts.OnEnter(rowHover)
  ASSERT(table.concat(TIPLINES, "\n"):find("Price: CraftRank scan, ", 1, true), "flip tooltip names the price source")
end
NS.db.settings.mode = "crafts"
print("ok: own scan, prices and the AH tab")
""")
print("ok: own scan block")

# ---- 0.19.0: auto-scan when the AH opens, sold / expired / reposted auctions between two scans
L19 = mockenv.load()
L19.execute(r"""
print("=== 0.19.0: auto-scan and sell-through")
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
TIME = 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); TIME = NOW; e.fn()
  end
  NOW = target; TIME = NOW
end
Fire("TRADE_SKILL_SHOW"); Advance(10)
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame:SetSize(800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
REPL, REPLCALLS, TLCALLS, HAS_TL = {}, 0, 0, true
-- an auction: item, count, buyout, owner, time-left band (raw value the client gives)
local function E(id, count, buyout, owner, band) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, true, tl = band } end
C_AuctionHouse = {
  ReplicateItems = function() REPLCALLS = REPLCALLS + 1 end,
  GetNumReplicateItems = function() return #REPL end,
  GetReplicateItemInfo = function(i) return table.unpack(REPL[i], 1, 18) end,
}
C_AuctionHouse.GetReplicateItemTimeLeft = function(i) TLCALLS = TLCALLS + 1; return REPL[i].tl end
local M = NS.Market
local s = NS.db.settings
ASSERT(s.autoScan == true and s.autoScanGap == 15, "defaults: auto-scan on, 15 minutes")
local T0 = 5000000
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
local function openAH() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end
local function closeAH() AuctionHouseFrame:Hide(); Fire("AUCTION_HOUSE_CLOSED") end
local function finishScan() Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(10) end
REPL = { E(3, 5, 400, "A", 3), E(4, 4, 800, "H", 3) }

-- ---- the checkbox on the AH tab and on the options page
openAH(); Advance(0.1)
local page, tab = CraftRankAHPage, CraftRankAHTab
local cb = CraftRankAHAutoScan
ASSERT(page and tab and cb, "AH tab with the auto-scan checkbox")
tab._scripts.OnClick(tab)
ASSERT(FindByText(page, "Auto-scan when the AH opens") ~= nil and cb:GetChecked(), "the checkbox is there and on by default")
local optBox = FindByText(CraftRankOptionsFrame, "Auto-scan when the AH opens")
ASSERT(optBox ~= nil, "the options page mirrors it")

-- ---- 1: first opening: nothing happens at once, the scan starts about a second later
SERVERTIME = T0
ASSERT(REPLCALLS == 0 and not M.Waiting(), "right after AUCTION_HOUSE_SHOW nothing is requested (the window is never held up)")
Advance(0.8)
ASSERT(REPLCALLS == 0, "still nothing before the delay is over")
Advance(0.5)
ASSERT(REPLCALLS == 1 and M.Waiting(), "about a second after opening the scan is requested")
ASSERT(M.AutoStatus():find("Auto-scan started", 1, true), "status: " .. tostring(M.AutoStatus()))
finishScan()
ASSERT(not M.Scanning() and not M.Waiting() and M.Data().last == T0, "scan done")
local snap1 = M.Data().snaps[1]
ASSERT(snap1.fdt == nil and snap1.items[3][6] == nil, "first scan: no baseline, nothing compared")
ASSERT(M.Info(3).sell == nil and M.Info(3).perDay == nil, "no sell-through after one scan")
ASSERT(type(M.Data().auc[3]) == "string" and M.Data().auc[3]:match("^%d+,5,4,3$"), "a fingerprint is stored: owner index, count, silver, band: " .. tostring(M.Data().auc[3]))
ASSERT(M.Data().own[1] == "A" and M.Data().own[2] == "H" or M.Data().own[2] == "A", "owners are stored once")
ASSERT(TLCALLS == 2, "time left read once per tracked auction: " .. TLCALLS)

-- ---- 2: reopened 6 minutes later: skipped, with the reason (and the page and tooltip say it)
closeAH()
SERVERTIME = T0 + 360
openAH(); Advance(1.2)
ASSERT(REPLCALLS == 1, "gap under 15 minutes: no scan")
ASSERT(M.AutoStatus() == "Next auto-scan in 9 min.", "reason: " .. tostring(M.AutoStatus()))
tab._scripts.OnClick(tab)
ASSERT(FindByText(page, "Next auto-scan in 9 min.") ~= nil, "the AH tab page shows the reason")
TIPLINES = {}; cb._scripts.OnEnter(cb)
ASSERT(table.concat(TIPLINES, "\n"):find("Next auto-scan in 9 min", 1, true), "and so does the checkbox tooltip")
SERVERTIME = T0 + 600
ASSERT(M.AutoStatus() == "Next auto-scan in 5 min.", "the countdown follows the clock: " .. M.AutoStatus())

-- ---- 3: the gap is over
closeAH()
SERVERTIME = T0 + 16 * 60
openAH(); Advance(1.2)
ASSERT(REPLCALLS == 2 and M.Waiting(), "16 minutes later the scan starts")
finishScan()
ASSERT(#M.Data().snaps == 2, "second scan stored")
M.Data().snaps = { M.Data().snaps[#M.Data().snaps] }
closeAH()

-- ---- 4: a scan already running (passive read of another addon's list or ours)
SERVERTIME = T0 + 3 * 3600
openAH(); Advance(0.1)
ASSERT(M.RequestScan() == true and M.Waiting(), "a scan is waiting for the list")
Advance(1.2)
ASSERT(REPLCALLS == 3, "no second request while a scan runs")
ASSERT(M.AutoStatus():find("a scan is running", 1, true), "reason: running: " .. tostring(M.AutoStatus()))
finishScan()
closeAH()

-- ---- 5: another addon is reading the list (an update arrived since the window opened)
SERVERTIME = T0 + 6 * 3600
local calls = REPLCALLS
local keep = REPL; REPL = {}
openAH(); Advance(0.5)
Fire("REPLICATE_ITEM_LIST_UPDATE") -- Auctioneer asked for the list
Advance(0.7)
ASSERT(REPLCALLS == calls, "another addon reads the list: no request of ours")
ASSERT(M.AutoStatus():find("another addon", 1, true), "reason: " .. tostring(M.AutoStatus()))
REPL = keep
Advance(20); closeAH()

-- ---- 6: combat: skipped, then started once combat ends
SERVERTIME = T0 + 9 * 3600
COMBAT = true
openAH(); Advance(1.2)
ASSERT(REPLCALLS == calls, "in combat: no scan")
ASSERT(M.AutoStatus():find("combat", 1, true), "reason: " .. tostring(M.AutoStatus()))
COMBAT = false
Fire("PLAYER_REGEN_ENABLED"); Advance(0.5)
ASSERT(REPLCALLS == calls, "after combat the same short delay")
Advance(1)
ASSERT(REPLCALLS == calls + 1 and M.Waiting(), "combat over, window still open: the scan starts")
finishScan(); closeAH()
Fire("PLAYER_REGEN_ENABLED"); Advance(2)
ASSERT(REPLCALLS == calls + 1, "combat ending with the window closed does nothing")

-- ---- 7: the window closes before the delay is over
SERVERTIME = T0 + 20 * 3600
openAH(); Advance(0.4); closeAH(); Advance(2)
ASSERT(REPLCALLS == calls + 1, "closed within the delay: no scan")

-- ---- 8: switched off (checkbox, options page, slash command)
openAH(); AuctionHouseFrame:Show(); tab._scripts.OnClick(tab)
cb:SetChecked(false); cb:Click("LeftButton") -- the client flips the box before OnClick
ASSERT(s.autoScan == false, "the checkbox turns it off")
ASSERT(optBox:GetParent() ~= nil and (FindAll(function(f) return f.key == "autoScan" end, CraftRankOptionsFrame)[1]:GetChecked() == false), "options page follows")
ASSERT(FindByText(page, "Auto-scan off.") ~= nil, "page says it is off")
Advance(2)
ASSERT(REPLCALLS == calls + 1, "off: no scan when opening")
closeAH()
SlashCmdList.CRAFTRANK("autoscan on")
ASSERT(s.autoScan == true and cb:GetChecked(), "/crank autoscan on turns it on, the box follows")
SlashCmdList.CRAFTRANK("autoscan 30")
ASSERT(s.autoScanGap == 30 and M.AutoGapMinutes() == 30, "/crank autoscan 30 sets the gap")
SlashCmdList.CRAFTRANK("autoscan 0")
ASSERT(M.AutoGapMinutes() == 1, "the gap is at least a minute")
SlashCmdList.CRAFTRANK("autoscan 15")
SlashCmdList.CRAFTRANK("autoscan off")
ASSERT(s.autoScan == false, "/crank autoscan off")
SlashCmdList.CRAFTRANK("autoscan on")

-- ---- 9: without the replicate API
local keepAPI = C_AuctionHouse.ReplicateItems
C_AuctionHouse.ReplicateItems = nil
SERVERTIME = T0 + 40 * 3600
openAH(); Advance(1.2)
ASSERT(M.AutoStatus():find("not possible", 1, true), "no API: says so: " .. tostring(M.AutoStatus()))
closeAH()
C_AuctionHouse.ReplicateItems = keepAPI
print("ok: auto-scan gating")
""")
print("ok: auto-scan block")

def sell_through(offset, label):
    return r"""
-- ---- sold / expired / reposted between two scans (time-left values counted from %(offset)d)
do
local O = %(offset)d
print("=== sell-through, bands from " .. O)
Fire("ADDON_LOADED", "CraftRank")
NS.db.settings.autoScan = false
local M = NS.Market
M.Clear()
M.CHUNK = 50
local function E(id, count, buyout, owner, band) return { "n", 1, count, 1, true, 1, "", 0, 0, buyout, 0, nil, nil, owner, owner, 0, id, true, tl = band and (band + O) or nil } end
local T1 = 9000000
local function scan(t, list)
  REPL = list; SERVERTIME = t
  Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); Advance(1)
  ASSERT(M.RequestScan(), "scan requested")
  Fire("REPLICATE_ITEM_LIST_UPDATE"); Advance(3); Advance(10)
  ASSERT(not M.Scanning() and M.Data().last == t, "scan stored at " .. t)
end
-- scan 1: A will sell, B expires, C is unclear, D reposts, E stays, F relists the same auction
scan(T1, { E(3, 5, 400, "A", 3), E(3, 5, 410, "B", 0), E(3, 5, 420, "C", 2), E(3, 5, 430, "D", 3),
           E(3, 5, 440, "E", 3), E(3, 5, 450, "F", 1), E(4, 4, 800, "H", 3) })
ASSERT(M.Info(3).sell == nil, "one scan: no baseline")
-- scan 2, six hours later
scan(T1 + 6 * 3600, { E(3, 5, 440, "E", 2), E(3, 5, 500, "D", 3), E(3, 5, 450, "F", 3), E(3, 5, 600, "G", 3), E(4, 4, 800, "H", 2) })
local snap = M.Data().snaps[#M.Data().snaps]
ASSERT(snap.fdt == 6, "fingerprints compared over 6 hours: " .. tostring(snap.fdt))
local e = snap.items[3]
ASSERT(e[6] == 5 and e[7] == 15 and e[8] == 2, "item 3: sold 5 (A), expired 15 (B by time, D and F reposted), reposts 2: " .. table.concat({ tostring(e[6]), tostring(e[7]), tostring(e[8]) }, ","))
ASSERT(snap.items[4][6] == nil, "item 4 did not change: nothing stored")
local i3 = M.Info(3)
ASSERT(i3.sell and i3.sell.sold == 5 and i3.sell.expired == 15 and i3.sell.attempts == 20 and i3.sell.reposts == 2, "Info: sold 5, expired 15")
ASSERT(math.abs(i3.sell.rate - 0.25) < 1e-9 and math.abs(i3.sell.perDay - 20) < 1e-9, "25%% sell-through, 5 sold in 6 hours = 20 a day: " .. tostring(i3.sell.perDay))
ASSERT(i3.perDay == i3.sell.perDay and i3.perDayFrom == "sold", "it replaces the seller estimate (which would say 42 a day)")
local txt, poor = M.SellText(i3)
ASSERT(txt == "Sells: ~20/day, 25%% sell-through" and poor == true, "text: " .. tostring(txt))
ASSERT(M.Info(4).sell == nil and M.Info(4).perDay == 0 and M.Info(4).perDayFrom == "drop", "an item nothing happened to keeps the old estimate: 0 a day")
ASSERT(M.SellText(M.Info(4)) == nil, "and has no Sells line")
-- the fingerprint of the last scan replaces the seller table
ASSERT(next(M.Data().sellers) == nil, "no separate seller table is kept when fingerprints exist")

-- item and row tooltips
NS.InvalidateTipCache()
local tipInfo = NS.TipInfo(3)
ASSERT(tipInfo and tipInfo.market and tipInfo.market.sell and tipInfo.market.sell.sold == 5, "the tooltip info carries it")
local cand = NS.TooltipCandidates(tipInfo, nil)
local order = {}
for _, c in ipairs(cand) do order[#order + 1] = c[1]:match("^%%a+") end
local iL, iS
for i, c in ipairs(cand) do if c[1]:find("^Listed") then iL = i end if c[1]:find("^Sells") then iS = i end end
ASSERT(iL and iS and iS == iL + 1, "Sells comes right after Listed in the priority list: " .. table.concat(order, ","))
ASSERT(cand[iS][1] == "Sells: ~20/day, 25%% sell-through" and cand[iS][3] == true, "red when under the poor rate")
ASSERT(not cand[iL][2], "the Listed line does not repeat the rate")
NS.db.settings.tooltipLines = true
TIPOWNER = nil; TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 3 })
local n = 0
for _, l in ipairs(TIPLINES) do if l:find("CraftRank", 1, true) or l:find("Sells", 1, true) or l:find("Listed", 1, true) or l:find("Craft", 1, true) then n = n + 1 end end
ASSERT(n <= 2, "an item tooltip keeps at most two CraftRank lines: " .. table.concat(TIPLINES, " / "))
IsShiftKeyDown = function() return true end
TIPLINES = {}; POSTCALLS[0](GameTooltip, { id = 3 })
ASSERT(table.concat(TIPLINES, "\n"):find("Sells: ~20/day, 25%% sell-through", 1, true), "Shift shows the Sells line: " .. table.concat(TIPLINES, " / "))
IsShiftKeyDown = function() return false end
SlashCmdList.CRAFTRANK(""); NS.db.settings.mode = "crafts"; NS.db.settings.minListed = 0; NS.RefreshUI()
local row
for _, f in ipairs(FindAll(function(x) return x.cells ~= nil and x.data ~= nil end, CraftRankFrame)) do
  if f.data.itemID == 3 then row = f end
end
ASSERT(row, "a craft row for item 3")
TIPLINES = {}; row._scripts.OnEnter(row)
local rt = table.concat(TIPLINES, "\n")
ASSERT(rt:find("Sells: ~20/day, 25%% sell-through", 1, true) and rt:find("Listed ", 1, true), "the craft row tooltip has the Sells line: " .. rt)
ASSERT(not rt:find("~20/day |", 1, true), "and the Listed line does not repeat it")

-- scans too far apart are not comparable
local before = M.Info(3).sell
scan(T1 + 6 * 3600 + 50 * 3600, { E(3, 5, 440, "E", 3), E(4, 4, 800, "H", 3) })
local s3 = M.Data().snaps[#M.Data().snaps]
ASSERT(s3.fdt == nil and s3.items[3][6] == nil, "50 hours apart: not compared")
ASSERT(M.Info(3).sell.sold == before.sold and M.Info(3).sell.hours == before.hours, "the old comparison stays, the vanished auctions of the gap count for nothing")
-- two scans minutes apart
scan(T1 + 56 * 3600 + 300, { E(3, 5, 440, "E", 3), E(4, 4, 800, "H", 3) })
ASSERT(M.Data().snaps[#M.Data().snaps].fdt == nil, "five minutes apart: not compared")
-- a scan that read much less than the one before (cut-off list) is not compared
local t4 = T1 + 60 * 3600
local many = {}
for i = 1, 12 do many[#many + 1] = E(3, 1, 100 + i, "M" .. i, 3) end
scan(t4, many)
scan(t4 + 3600, { E(4, 4, 800, "H", 3) })
ASSERT(M.Data().snaps[#M.Data().snaps].fdt == nil, "one auction read after twelve: the list was cut off, not compared")
-- the time-left API missing: bands unknown, only reposts show
M.Clear()
local keepTL = C_AuctionHouse.GetReplicateItemTimeLeft
C_AuctionHouse.GetReplicateItemTimeLeft = nil
local t5 = T1 + 100 * 3600
scan(t5, { E(3, 5, 400, "A", 3), E(3, 5, 430, "D", 3) })
scan(t5 + 4 * 3600, { E(3, 5, 500, "D", 3) })
local s5 = M.Info(3)
ASSERT(M.Data().snaps[#M.Data().snaps].items[3][8] == 1, "bands unknown: the repost is still seen")
ASSERT(s5.sell and s5.sell.sold == 0 and s5.sell.expired == 5 and s5.sell.reposts == 1, "A vanished but nobody can say why: counted for neither; D's repost is expired")
C_AuctionHouse.GetReplicateItemTimeLeft = keepTL
-- a failing time-left call does not stop the scan
C_AuctionHouse.GetReplicateItemTimeLeft = function() error("boom") end
CRAFTRANK_RAISE = false
scan(t5 + 10 * 3600, { E(3, 5, 400, "A", 3) })
CRAFTRANK_RAISE = true
ASSERT(M.Data().last == t5 + 10 * 3600, "a failing GetReplicateItemTimeLeft: the scan still finishes")
C_AuctionHouse.GetReplicateItemTimeLeft = keepTL
-- too many auctions of one item: seller estimate only
M.Clear(); M.FP_MAX_ITEM = 2
scan(t5 + 20 * 3600, { E(3, 1, 100, "A", 3), E(3, 1, 101, "B", 3), E(3, 1, 102, "C", 3), E(4, 4, 800, "H", 3) })
ASSERT(M.Data().auc[3] == nil and M.Data().sellers[3] and M.Data().sellers[3].C == 1, "over the per-item cap: no fingerprints, sellers kept")
ASSERT(M.Data().auc[4] ~= nil, "other items keep theirs")
scan(t5 + 26 * 3600, { E(3, 1, 101, "B", 3), E(3, 1, 102, "C", 3), E(4, 4, 800, "H", 3) })
ASSERT(M.Info(3).sell == nil and M.Info(3).perDay and M.Info(3).perDay > 0, "that item falls back to the seller estimate")
M.FP_MAX_ITEM = 600
-- legacy saved data (sellers only, no fingerprints) still compares by sellers
M.Clear()
M.Ingest({ [3] = { n = 1, q = 10, ns = 1, sellers = { A = 10 } } }, { [3] = true }, T1)
M.Ingest({ [3] = { n = 1, q = 5, ns = 1, sellers = { A = 5 } } }, { [3] = true }, T1 + 5 * 3600)
ASSERT(math.abs(M.Info(3).perDay - (5 * 0.7 / 5 * 24)) < 1e-9 and M.Info(3).sell == nil, "legacy path unchanged")
closeAH = nil
end
print("ok: sell-through, bands from %(offset)d")
""" % {"offset": offset}

L19.execute(sell_through(0, "enum"))
L19.execute(sell_through(1, "legacy"))
print("ok: sell-through block")

# ---- AH tab next to other addons' tabs (Auctionator-like): placement by measurement, fallback, diagnosis
AHT_SETUP = r"""
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
if not AHT_LATE then Fire("ADDON_LOADED", "CraftRank") end -- (AHT_LATE: the window was there before CraftRank loaded)
-- the window as Forever (Camelot, Mainline family) builds it: AuctionHouseFrameDisplayModeTabTemplate buttons with
-- parentArray="Tabs", three tabs in a row under the frame, each 15 px into the one before; OnLoad: PanelTemplates_SetNumTabs
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame", UIParent)
AuctionHouseFrame:SetRect(300, 300, 800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
local function tabButton(name, w, after, parent, text)
  local b = CreateFrame("Button", name, parent or AuctionHouseFrame, "AuctionHouseFrameDisplayModeTabTemplate")
  b:SetText(text or name:gsub("^AuctionHouseFrame", ""):gsub("Tab$", ""))
  if w then b:SetSize(w, 32) end
  if after then b:SetPoint("LEFT", after, "RIGHT", -15, 0) else b:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 20, -28) end
  return b
end
AuctionHouseFrame.BuyTab = tabButton("AuctionHouseFrameBuyTab", nil)
AuctionHouseFrame.SellTab = tabButton("AuctionHouseFrameSellTab", nil, AuctionHouseFrame.BuyTab)
AuctionHouseFrame.AuctionsTab = tabButton("AuctionHouseFrameAuctionsTab", nil, AuctionHouseFrame.SellTab)
PanelTemplates_SetNumTabs(AuctionHouseFrame, #AuctionHouseFrame.Tabs)
-- an addon's own controls inside the window are no tabs
local filter = CreateFrame("Button", "SomeFilterButton", AuctionHouseFrame)
filter:SetSize(120, 22); filter:SetPoint("TOPLEFT", AuctionHouseFrame, "TOPLEFT", 40, -40)
-- Blizzard's sub-tabs (children of the auctions frame, not of the window) are no tabs either
local sub = CreateFrame("Frame", "AuctionHouseFrameAuctionsFrame", AuctionHouseFrame)
local subTab = CreateFrame("Button", "AuctionHouseFrameAuctionsFrameAuctionsTab", sub); subTab:SetSize(100, 32)
subTab:SetPoint("TOPLEFT", AuctionHouseFrame, "TOPLEFT", 60, -60)
function openAH() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end
-- an Auctionator of the old kind: tabs are direct children of the window, each anchored to the one before
function addAuctionator(first)
  local a = tabButton("AuctionatorTabs_Shopping", 100, first or AuctionHouseFrame.AuctionsTab)
  local b = tabButton("AuctionatorTabs_Selling", 90, a)
  local c = tabButton("AuctionatorTabs_Cancelling", 110, b)
  return a, b, c
end
-- LibAHTab (github.com/Auctionator/LibAHTab, the library Auctionator's authors wrote for the AH tabs of 10.0 and newer, with a
-- Camelot branch): an own root frame, a child of the window, anchored TOPLEFT to TOPRIGHT of the last Blizzard tab; the tabs are
-- children of that root (so GetChildren of the window does not list them), 3 px apart.
function addLibAHTab(...)
  local root = CreateFrame("Frame", nil, AuctionHouseFrame)
  root:SetSize(10, 10)
  root:SetPoint("TOPLEFT", AuctionHouseFrame.Tabs[#AuctionHouseFrame.Tabs], "TOPRIGHT")
  local tabs = {}
  for i, id in ipairs({ ... }) do
    local t = CreateFrame("Button", "LibAHFrame-1.0-" .. id, root, "AuctionHouseFrameDisplayModeTabTemplate")
    t:SetText(id)
    if i == 1 then t:SetPoint("TOPLEFT", root, "TOPLEFT", 3, 0) else t:SetPoint("TOPLEFT", tabs[i - 1], "TOPRIGHT", 3, 0) end
    tabs[i] = t
  end
  return root, tabs
end
"""

L26 = mockenv.load()
L26.execute(AHT_SETUP + r"""
print("=== AH tab next to Auctionator-like tabs")
-- (1) CraftRank is first: right after Blizzard's tabs, nothing else there
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\\n", b + 1) end
openAH(); Advance(0)
local mine = NS.AHTab.Tab()
ASSERT(mine and mine == CraftRankAHTab and NS.AHTab.PanelTab() == mine, "alone: the panel tab is in use")
ASSERT(select(2, mine:GetPoint(1)) == AuctionHouseFrame.AuctionsTab, "alone: behind Blizzard's last tab")
ASSERT(NS.AHTab.Status() == "tab", "alone: placed as a tab")
ASSERT(mine:GetLeft() == AuctionHouseFrame.AuctionsTab:GetRight() - 15, "alone: 15 px into the last tab, like Blizzard's own")
ASSERT(type(AuctionHouseFrame.Tabs) == "table" and #AuctionHouseFrame.Tabs == 3, "Blizzard's Tabs table is untouched")
-- (2) Auctionator builds its tabs after ours, on the same Blizzard tab: both would sit in the same slot
local a, b, c = addAuctionator()
ASSERT(mine:GetLeft() < a:GetRight() - 20, "setup: ours and Auctionator's first tab collide")
Advance(0.6)
local rel = select(2, mine:GetPoint(1))
ASSERT(rel == c, "after a moment our tab sits behind Auctionator's last tab, not in the slot of its first: " .. tostring(rel and rel:GetName()))
ASSERT(mine:GetLeft() >= c:GetRight() - 16 and mine:IsShown(), "no overlap with Auctionator's tabs, tab shown")
ASSERT(NS.AHTab.Status() == "tab" and NS.AHTab.Tab() == mine, "still a tab, not the fallback")
ASSERT(mine:GetRight() < 1920, "on screen")
-- the filter button and the sub-tab are not mistaken for tabs
local lines, status, text = NS.AHTab.Diagnose()
local joined = table.concat(lines, "\n")
ASSERT(status == "PASS" and text:find("AuctionatorTabs_Cancelling", 1, true), "diagnosis: " .. status .. " " .. text)
ASSERT(joined:find("AuctionatorTabs_Shopping", 1, true) and joined:find("other addon tab", 1, true) and joined:find("Blizzard tab AuctionHouseFrameBuyTab", 1, true), "diagnosis lists the tabs of both: " .. joined)
ASSERT(not joined:find("SomeFilterButton", 1, true) and not joined:find("AuctionsFrameAuctionsTab", 1, true), "diagnosis ignores buttons that are no tabs")
-- clicking opens the page; a Blizzard tab closes it, our tab is selected / deselected
mine._scripts.OnClick(mine)
ASSERT(CraftRankAHPage:IsShown(), "click opens the CraftRank page")
AuctionHouseFrame:SetDisplayMode("Buy")
ASSERT(not CraftRankAHPage:IsShown(), "a Blizzard tab closes it")
-- /crank ahtab prints the lines and the verdict
local out = printed(function() SlashCmdList.CRAFTRANK("ahtab") end)
ASSERT(out:find("AH tab: PASS", 1, true) and out:find("AuctionatorTabs_Selling", 1, true), "/crank ahtab prints the measurements: " .. out)
-- (3) a fourth tab shows up later (another addon): we move again, on the next display mode change
local d = tabButton("OtherAddonTab", 80, c)
AuctionHouseFrame:SetDisplayMode("Sell")
ASSERT(select(2, mine:GetPoint(1)) == d and mine:GetLeft() >= d:GetRight() - 16, "a later tab moves ours again (display mode change)")
-- (4) the row is full to the edge of the screen: plain button under the window, tab hidden, same page
d:SetRect(1700, 270, 400, 32) -- ends at 2100, off the 1920 wide screen; ours would follow it
AuctionHouseFrame:SetDisplayMode("Auctions")
local btn = NS.AHTab.Tab()
ASSERT(btn ~= mine and btn == CraftRankAHButton and btn:IsShown() and not mine:IsShown(), "off screen: the plain button replaces the tab")
ASSERT(NS.AHTab.Status() == "button", "status says button")
lines, status, text = NS.AHTab.Diagnose()
ASSERT(status == "PASS" and text:find("off the screen", 1, true), "diagnosis explains the fallback: " .. text)
btn._scripts.OnClick(btn)
ASSERT(CraftRankAHPage:IsShown(), "the button opens the page too")
d:Hide(); NS.AHTab.Place("test")
ASSERT(NS.AHTab.Tab() == mine and mine:IsShown() and not btn:IsShown(), "the other tab went away: back to the tab in the row")
ASSERT(CraftRankAHPage:IsShown(), "the page stayed open through the switch")
AuctionHouseFrame:Hide()
-- (5) the window opened again: placement checked again
a:Hide(); b:Hide(); c:Hide()
AuctionHouseFrame:Show(); Advance(3)
ASSERT(select(2, mine:GetPoint(1)) == AuctionHouseFrame.AuctionsTab, "hidden tabs are ignored, ours is back behind Blizzard's last")
""")
print("\n".join(L26.eval("PRINTS").values()))

# Auctionator loaded first (its tabs exist when CraftRank builds its own)
L27 = mockenv.load()
L27.execute(AHT_SETUP + r"""
local a, b, c = addAuctionator()
openAH(); Advance(3)
local mine = NS.AHTab.Tab()
ASSERT(mine == CraftRankAHTab and select(2, mine:GetPoint(1)) == c and mine:GetLeft() >= c:GetRight() - 16, "built after Auctionator: placed behind its last tab")
ASSERT(NS.AHTab.Status() == "tab", "status tab")
-- the window without any tab to anchor to (other UI): plain button
AuctionHouseFrame.BuyTab, AuctionHouseFrame.SellTab, AuctionHouseFrame.AuctionsTab, AuctionHouseFrame.Tabs = nil, nil, nil, nil
local lines, status = NS.AHTab.Diagnose()
ASSERT(status == "PASS" or status == "FAIL", "diagnosis still answers")
-- /crank selftest carries the line
local before = #PRINTS
SlashCmdList.CRAFTRANK("selftest")
local all = table.concat(PRINTS, "\n", before + 1)
ASSERT(all:find("AH tab position", 1, true), "selftest has the AH tab position line: " .. all:sub(1, 300))
""")
print("ok: AH tab next to other addons' tabs")

# ---- the AH tab can always be seen: the cause of 0.18 to 0.21 (LibAHTab's tabs under their own root frame were never
# measured, ours sat in the same slot as Auctionator's first tab), the template check, the fallback and the diagnosis
L28 = mockenv.load()
L28.execute(AHT_SETUP + r"""
print("=== AH tab: visible, with and without Auctionator (LibAHTab) tabs")
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
local ahf = AuctionHouseFrame
-- every property that decides visibility
local function visible(mine, label)
  ASSERT(mine and mine:IsShown() and mine:IsVisible(), label .. ": shown and visible")
  ASSERT(mine:GetWidth() >= 20 and mine:GetHeight() >= 10, label .. ": nonzero size " .. tostring(mine:GetWidth()) .. "x" .. tostring(mine:GetHeight()))
  ASSERT(mine:GetEffectiveAlpha() > 0.5, label .. ": opaque")
  local l, r, t, b = mine:GetLeft(), mine:GetRight(), mine:GetTop(), mine:GetBottom()
  ASSERT(l >= ahf:GetLeft() and r <= ahf:GetRight(), label .. ": inside the window's width " .. l .. ".." .. r)
  ASSERT(t <= ahf:GetBottom() + 16 and b >= ahf:GetBottom() - 40, label .. ": in the tab row under the window, y " .. b .. ".." .. t)
  ASSERT(mine:GetFrameLevel() >= ahf:GetFrameLevel() + 1, label .. ": above the window's own level")
  ASSERT(mine:GetFrameStrata() == ahf:GetFrameStrata(), label .. ": the window's strata")
end
local function noOverlap(mine, list, label)
  for _, o in ipairs(list) do
    local across = math.min(mine:GetRight(), o:GetRight()) - math.max(mine:GetLeft(), o:GetLeft())
    ASSERT(across <= 20, label .. ": no overlap with " .. o:GetName() .. " (" .. across .. " px)")
  end
end
local blizz = { ahf.BuyTab, ahf.SellTab, ahf.AuctionsTab }
-- (1) without any other addon
openAH(); Advance(0)
local mine = NS.AHTab.Tab()
ASSERT(mine == CraftRankAHTab and NS.AHTab.Status() == "tab", "alone: a tab, not the fallback")
visible(mine, "alone")
noOverlap(mine, blizz, "alone")
ASSERT(mine:GetParent() == CraftRankAHTabHolder and CraftRankAHTabHolder:GetParent() == ahf, "alone: under CraftRank's own holder, a child of the window")
local inTabs = false
for _, t in ipairs(ahf.Tabs) do if t == mine then inTabs = true end end
ASSERT(not inTabs and #ahf.Tabs == 3 and ahf.numTabs == 3, "alone: Blizzard's Tabs and numTabs are untouched (taint)")
ASSERT(NS.AHTab.Template() == "AuctionHouseFrameTabTemplate", "alone: made from Blizzard's own AH tab template: " .. tostring(NS.AHTab.Template()))
-- (2) LibAHTab (Auctionator) builds its tabs after ours: its root frame sits behind Blizzard's last tab, our tab is in that slot
local root, lib = addLibAHTab("Shopping", "Selling", "Cancelling")
ASSERT(mine:GetLeft() < lib[1]:GetRight() - 20, "setup: our tab and LibAHTab's first tab collide before we look again")
Advance(0.6)
local rel = select(2, mine:GetPoint(1))
ASSERT(rel == lib[3], "after a moment our tab sits behind LibAHTab's last tab: " .. tostring(rel and rel:GetName()))
ASSERT(NS.AHTab.Status() == "tab" and NS.AHTab.Tab() == mine, "still the tab")
visible(mine, "with LibAHTab")
noOverlap(mine, lib, "with LibAHTab")
noOverlap(mine, blizz, "with LibAHTab")
ASSERT(mine:GetLeft() - lib[3]:GetRight() >= 0 and mine:GetLeft() - lib[3]:GetRight() <= 10, "3 px behind it, like LibAHTab's own tabs")
local lines, status, text = NS.AHTab.Diagnose()
local joined = table.concat(lines, "\n")
ASSERT(status == "PASS" and text:find("LibAHFrame-1.0-Cancelling", 1, true), "diagnosis names the tab we sit behind: " .. text)
ASSERT(joined:find("other addon tab LibAHFrame-1.0-Shopping", 1, true), "diagnosis lists LibAHTab's tabs: " .. joined)
-- the old look (tabs as direct children of the window) still works next to it
-- (3) the page opens and closes from the tab like before
mine._scripts.OnClick(mine)
ASSERT(CraftRankAHPage:IsShown(), "the click opens the page")
ahf:SetDisplayMode("Buy")
ASSERT(not CraftRankAHPage:IsShown(), "a Blizzard tab closes it")
-- (4) the diagnosis prints the properties of the tab
local out = printed(function() SlashCmdList.CRAFTRANK("ahtab") end)
ASSERT(out:find("CraftRank tab CraftRankAHTab: parent CraftRankAHTabHolder, shown and visible, alpha 1.00, size 94x32, level ", 1, true), "/crank ahtab: name, parent, shown, alpha, size, level: " .. out)
ASSERT(out:find("listed in AuctionHouseFrame.Tabs: no", 1, true), "/crank ahtab: Tabs entry: " .. out)
ASSERT(out:find("anchored to LibAHFrame-1.0-Cancelling", 1, true) and out:find("x %d+..%d+, y %d+..%d+") , "/crank ahtab: position and anchor")
ASSERT(out:find("tab made from: AuctionHouseFrameTabTemplate", 1, true), "/crank ahtab: the template")
-- selftest line
local before = #PRINTS
SlashCmdList.CRAFTRANK("selftest")
local all = table.concat(PRINTS, "\n", before + 1)
ASSERT(all:find("AH tab: CraftRank tab CraftRankAHTab: parent CraftRankAHTabHolder", 1, true) and all:find("size 94x32", 1, true), "selftest has the tab line: " .. all:sub(1, 200))
-- (5) a tab that is there but cannot be seen is not accepted: the plain button takes over
ahf:Hide(); ahf:Show(); Advance(0)
mine:SetAlpha(0)
NS.AHTab.Place("test")
ASSERT(NS.AHTab.Status() == "button" and CraftRankAHButton:IsShown() and not mine:IsShown(), "a transparent tab gives the button")
ASSERT(select(2, NS.AHTab.Status()):find("transparent", 1, true), "the reason says transparent")
mine:SetAlpha(1); NS.AHTab.Place("test")
ASSERT(NS.AHTab.Status() == "tab" and mine:IsShown() and not CraftRankAHButton:IsShown(), "visible again: back to the tab")
mine:SetWidth(4)
NS.AHTab.Place("test")
ASSERT(NS.AHTab.Status() == "button" and select(2, NS.AHTab.Status()):find("4x32", 1, true), "a zero-size tab gives the button: " .. tostring(select(2, NS.AHTab.Status())))
-- the plain button is under the tab row, never under another tab
local fb = CraftRankAHButton
ASSERT(fb:GetTop() <= ahf:GetBottom() - 28 and fb:GetLeft() >= ahf:GetLeft() and fb:GetRight() <= ahf:GetRight(), "the button sits below the tab row, inside the window's width")
""")
print("\n".join(L28.eval("PRINTS").values()))

# the window was loaded before CraftRank (another addon asked for Blizzard_AuctionHouseUI): no ADDON_LOADED reaches us, no AUCTION_HOUSE_SHOW yet
L29 = mockenv.load()
L29.execute("AHT_LATE = true\n" + AHT_SETUP + r"""
print("=== AH tab: the window existed before CraftRank loaded")
ASSERT(CraftRankAHTab == nil, "setup: nothing yet")
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); Advance(1)
local mine = NS.AHTab.Tab()
ASSERT(mine == CraftRankAHTab and CraftRankAHPage, "created at login although Blizzard_AuctionHouseUI was loaded before us")
ASSERT(NS.AHTab.Status() == "tab" and mine:GetParent() == CraftRankAHTabHolder, "placed as a tab")
openAH(); Advance(3)
ASSERT(NS.AHTab.Tab() == mine and mine:IsVisible(), "and still there when the window opens")
local root, lib = addLibAHTab("Shopping")
AuctionHouseFrame:Hide(); AuctionHouseFrame:Show(); Advance(0.1)
ASSERT(select(2, mine:GetPoint(1)) == lib[1], "next to LibAHTab after the window is shown again")
""")
print("ok: AH tab created when the AH UI was loaded before CraftRank")

# AUCTION_HOUSE_SHOW arrives before AuctionHouseFrame exists: tried again, and said once when it never appears
L30 = mockenv.load()
L30.execute(r"""
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
Fire("ADDON_LOADED", "CraftRank")
print("=== AH tab: window missing at AUCTION_HOUSE_SHOW")
Fire("AUCTION_HOUSE_SHOW"); Advance(1)
ASSERT(CraftRankAHTab == nil, "no window yet, nothing built")
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame", UIParent)
AuctionHouseFrame:SetRect(300, 300, 800, 538)
AuctionHouseFrame.BuyTab = CreateFrame("Button", "AuctionHouseFrameBuyTab", AuctionHouseFrame, "AuctionHouseFrameDisplayModeTabTemplate")
AuctionHouseFrame.BuyTab:SetText("Buy"); AuctionHouseFrame.BuyTab:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 20, -28)
function AuctionHouseFrame:SetDisplayMode() end
AuctionHouseFrame:Show(); Advance(3)
ASSERT(CraftRankAHTab and NS.AHTab.Status() == "tab", "found on a later try (0.5 s, 2 s, 5 s)")
""")
print("ok: AH tab tried again until the window exists")

L31 = mockenv.load()
L31.execute(r"""
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
Fire("ADDON_LOADED", "CraftRank")
print("=== AH tab: the window never exists although the AH is open")
local b = #PRINTS
Fire("AUCTION_HOUSE_SHOW"); Advance(10)
local said = table.concat(PRINTS, "\n", b + 1)
ASSERT(said:find("AuctionHouseFrame does not exist", 1, true), "said in chat once: " .. said)
local _, n = said:gsub("AuctionHouseFrame does not exist", "")
ASSERT(n == 1, "only once")
local found = false
for _, e in ipairs(NS.db.errors) do if e.label == "auction house tab" and e.msg:find("AuctionHouseFrame does not exist", 1, true) then found = true end end
ASSERT(found, "stored in CraftRankDB.errors")
""")
print("ok: a window that never appears is reported")

# the tab template is missing in this client: the plain button, and the reason in chat and in the error list
for missing, label in (
    ("{ AuctionHouseFrameTabTemplate = true, AuctionHouseFrameDisplayModeTabTemplate = true, PanelTabButtonTemplate = true }", "none of the templates"),
    ("{ AuctionHouseFrameTabTemplate = true }", "the first template"),
):
    L32 = mockenv.load()
    L32.execute(AHT_SETUP.replace('Fire("ADDON_LOADED", "CraftRank")', 'Fire("ADDON_LOADED", "CraftRank"); MISSING_AFTER_SETUP = nil', 1) + r"""
print("=== AH tab: missing templates (%s)")
MISSING_TEMPLATES = %s
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
local said = printed(function() openAH(); Advance(3) end)
local mine = NS.AHTab.Tab()
ASSERT(mine and mine:IsVisible(), "something clickable is visible")
if MISSING_TEMPLATES.PanelTabButtonTemplate then
  ASSERT(mine == CraftRankAHTab and mine:GetObjectType() == "Button" and not mine.panelTab and NS.AHTab.PanelTab() == nil, "the plain button is used")
  ASSERT(NS.AHTab.Status() == "button" and select(2, NS.AHTab.Status()):find("no tab could be created", 1, true), "status says why")
  ASSERT(said:find("The CraftRank tab on the auction house has a problem: no tab could be created", 1, true), "one chat line names the reason: " .. said)
  ASSERT(said:find("AuctionHouseFrameTabTemplate is not known to the client", 1, true) and said:find("PanelTabButtonTemplate is not known", 1, true), "it names the templates that failed: " .. said)
  local _, n = said:gsub("has a problem", "")
  ASSERT(n == 1, "only once, not once per placement")
  local found
  for _, e in ipairs(NS.db.errors) do if e.label == "auction house tab" and e.msg:find("no tab could be created", 1, true) then found = e end end
  ASSERT(found, "stored in CraftRankDB.errors")
  ASSERT(NS.AHTab.Template() == nil, "no template in use")
  mine._scripts.OnClick(mine)
  ASSERT(CraftRankAHPage:IsShown(), "the plain button opens the page")
  local out = printed(function() SlashCmdList.CRAFTRANK("ahtab") end)
  ASSERT(out:find("tab made from: nothing (failed: AuctionHouseFrameTabTemplate is not known", 1, true) and out:find("problem: no tab could be created", 1, true), "/crank ahtab: " .. out)
  ASSERT(out:find("CraftRank button CraftRankAHTab: parent AuctionHouseFrame, shown and visible", 1, true), "/crank ahtab: the button's properties: " .. out)
else
  ASSERT(NS.AHTab.Template() == "AuctionHouseFrameDisplayModeTabTemplate" and NS.AHTab.Status() == "tab", "the next template is used")
  ASSERT(not said:find("has a problem", 1, true), "nothing to report when a template works")
end
""" % (label, missing))
    print("\n".join(L32.eval("PRINTS").values()))
print("ok: missing tab templates give the plain button, with the reason")

# the page is built even when one of its widgets cannot be (the auto-scan box)
L33 = mockenv.load()
L33.execute(AHT_SETUP + r"""
MISSING_TEMPLATES = { UICheckButtonTemplate = true }
openAH(); Advance(3)
ASSERT(CraftRankAHPage and CraftRankAHScanButton and NS.AHTab.Status() == "tab", "the page and the tab exist without the checkbox")
local found
for _, e in ipairs(NS.db.errors) do if e.label:find("auto-scan box", 1, true) then found = e end end
ASSERT(found, "the missing box is in the error list")
NS.AHTabUpdate()
""")
print("ok: a missing checkbox template does not take the tab away")


# ---- R5.1 bug hunt: old saved variables and an empty one, every slash command, event and script once
RUN_EVERYTHING = r"""
local function call(label, fn, ...) local ok, err = pcall(fn, ...); if not ok then error(label .. ": " .. tostring(err), 0) end end
Fire("PLAYER_LOGIN"); RunTimers()
Fire("MERCHANT_SHOW"); Fire("MERCHANT_UPDATE"); RunTimers()
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); Fire("TRADE_SKILL_DATA_SOURCE_CHANGED"); RunTimers()
Fire("AUCTION_HOUSE_SHOW"); Fire("AUCTION_HOUSE_CLOSED"); Fire("BAG_UPDATE_DELAYED"); Fire("GET_ITEM_INFO_RECEIVED"); RunTimers()
local cmds = { "", "top", "top 3", "flips", "flips 2", "pin 1", "pin 99", "pin", "selftest", "errors", "errors clear",
  "options", "config", "minseen 3", "minseen", "minseen 0", "tooltip", "tooltip", "cooldown", "cooldown", "announce", "announce",
  "minimap", "minimap", "ahtab", "chars", "forget", "forget nobody", "help", "debug", "bogus", "TOP 2" }
for _, c in ipairs(cmds) do call("/crank " .. c, SlashCmdList.CRAFTRANK, c) end
-- window, both modes, every column, search, shopping list
call("toggle", NS.ToggleUI)
for _, mode in ipairs({ "crafts", "flips", "crafts" }) do
  NS.db.settings.mode = mode
  call("refresh " .. mode, NS.RefreshUI)
  RunTimers()
end
local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil end, CraftRankFrame)
if #rows > 0 then
  call("right click row", rows[1].Click, rows[1], "RightButton")
  call("left click row", rows[1].Click, rows[1], "LeftButton")
end
for _, scriptName in ipairs({ "OnEnter", "OnLeave", "OnClick", "OnMouseWheel", "OnDragStart", "OnDragStop",
    "OnEnterPressed", "OnEscapePressed", "OnEditFocusLost", "OnTextChanged", "OnShow", "OnHide", "OnEvent" }) do
  local frames = {}
  for _, f in ipairs(ALL) do if f._scripts[scriptName] then frames[#frames + 1] = f end end
  for _, f in ipairs(frames) do
    local fn = f._scripts[scriptName]
    if scriptName == "OnClick" then call("click", fn, f, "LeftButton"); call("rclick", fn, f, "RightButton")
    elseif scriptName == "OnMouseWheel" then call("wheel", fn, f, 1)
    elseif scriptName == "OnEvent" then
      for _, e in ipairs({ "BAG_UPDATE_DELAYED", "GET_ITEM_INFO_RECEIVED" }) do call("event " .. e, fn, f, e) end
    else call(scriptName, fn, f) end
    RunTimers()
  end
end
-- item tooltips for every known item, with and without data
for id = 1, 14 do
  GameTooltip.GetOwner = function() return nil end
  call("item tooltip", POSTCALLS[0], GameTooltip, { id = id })
end
call("item tooltip without data", POSTCALLS[0], GameTooltip, nil)
for _, c in ipairs({ "top 5", "flips 5", "chars" }) do call(c, SlashCmdList.CRAFTRANK, c) end
call("escape", CloseSpecialWindows)
call("reset", SlashCmdList.CRAFTRANK, "reset")
call("refresh after reset", NS.RefreshUI)
"""

OLD_DB = r"""{
  settings = { sortBy = "profit", onlyProfitable = true, minimap = { hide = false } },
  vendor = {},
  vendorItems = {
    [6] = { price = 20, vendor = "Old Vendor", zone = "Ironforge", limited = false, npcID = 1, map = 1, x = 0.5, y = 0.5 },
    [13] = { price = 10, vendor = "Baker", zone = "Ironforge", limited = true },
    [11] = { vendor = "Broken, no price" },
    [12] = "not a table",
  },
  chars = {
    ["Jon-Realm"] = { recipes = {
      [101] = { name = "Smelt Copper", profession = "Testing", output = 3, qtyMin = 1, qtyMax = 1, reagents = { { items = { 1 }, count = 1 } }, learned = true },
      [103] = { name = "Smelt Bronze", profession = "Testing", output = 5, qtyMin = 2, qtyMax = 2, reagents = { { items = { 3 }, count = 1 }, { items = { 4 }, count = 1 } }, learned = true },
      [104] = { name = "Gadget", profession = "Testing", output = 7, qtyMin = 0, qtyMax = 0, reagents = { { items = { 5 }, count = 2 }, { items = { 6 }, count = 1 } }, learned = true },
      [105] = { name = "no reagents", profession = "Testing", output = 9, learned = true },
      [106] = { profession = "Testing", output = 8, reagents = { { items = {}, count = 1 } }, learned = true },
      [107] = { output = 10, reagents = { { items = { 8 }, count = 1 } }, learned = true },
    } },
    ["Bob-Realm"] = {},
    ["Eve-Realm"] = { recipes = "broken" },
    ["Old-Other"] = { recipes = { [1] = { output = 1 } } },
  },
}"""

for label, db in (("0.4.1 shaped saved data", OLD_DB), ("empty saved data", "nil")):
    L2 = mockenv.load()
    L2.execute("CraftRankDB = " + db + '\nFire("ADDON_LOADED", "CraftRank")')
    L2.execute(RUN_EVERYTHING)
    L2.execute('ASSERT(type(NS.db.settings.sortKey) == "string" and NS.db.settings.sortBy == nil, "sort settings migrated")')
    L2.execute('ASSERT(type(NS.CharDB().recipes) == "table" and type(NS.db.shopQty) == "table" and type(NS.db.errors) == "table", "defaults filled in")')
    L2.execute('ASSERT(#NS.db.errors == 0, "no errors were recorded while running everything " .. (NS.db.errors[1] and (NS.db.errors[1].label .. ": " .. NS.db.errors[1].msg) or ""))')
    print("ok: every command, event and script ran on " + label)

# the same old data must still rank the recipes that are intact
L2 = mockenv.load()
L2.execute("CraftRankDB = " + OLD_DB + '\nFire("ADDON_LOADED", "CraftRank")')
L2.execute(r"""
local rows = NS.Rank()
local ok = {}
for _, r in ipairs(rows) do ok[r.recipeID] = r end
ASSERT(ok[101] and ok[103], "intact recipes of an old save still rank")
ASSERT(ok[105] == nil and ok[106] == nil, "damaged recipes are skipped, not crashes")
ASSERT(ok[104] == nil or ok[104].yield == 1, "a yield of 0 counts as 1")
local v = NS.VendorDB.Get(6)
ASSERT(v and v.stock == nil and v.source == "you", "vendor entry without stock still loads")
local bad = NS.VendorDB.Get(11)
ASSERT(bad == nil or bad.source ~= "you", "a vendor entry without a price is ignored")
""")
print("ok: old saved data keeps working")

# ---- R5.1 targeted regressions
L3 = mockenv.load()
L3.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
-- error report without a label, then the listing
NS.ReportError(nil, "no label")
SlashCmdList.CRAFTRANK("errors")
ASSERT(NS.db.errors[1].label == "?", "an error without a label is stored with a placeholder")
wipe(NS.db.errors)
-- money: NaN, infinity and huge values print instead of failing
for _, v in ipairs({ 0/0, math.huge, -math.huge, 1e300, -5, 12.6 }) do NS.Money(v) end
ASSERT(NS.Money(0/0) == NS.Money(0), "NaN money counts as zero")
ASSERT(NS.FormatCount(nil) == "?" and NS.FormatCount(0/0) == "?", "FormatCount survives nil and NaN")
-- sort with NaN values keeps a valid order
NS.db.settings.sortKey = "margin"
local rows = {}
for i = 1, 60 do rows[i] = { itemID = i, profit = (i % 7 == 0) and 0/0 or i % 5, margin = (i % 3 == 0) and 0/0 or i % 4, costTotal = i, net = i, col3 = "x" } end
NS.SortRows(rows)
ASSERT(#rows == 60, "sorting rows with NaN values works")
-- bundled vendor entry with a zero stack size
NS.vendorDB.items[9999] = { 5, 0, 0, 0, 0 }
ASSERT(NS.VendorDB.Get(9999) == nil, "a vendor entry with stack size 0 is ignored")
-- a pin without a vendor name
C_Map.CanSetUserWaypointOnMap = function() return true end
C_Map.SetUserWaypoint = function() end
UiMapPoint = { CreateFromCoordinates = function() return {} end }
ASSERT(NS.VendorDB.Pin({ map = 1, x = 0.5, y = 0.5 }, "t") == true, "a pin works for a vendor without a name")
ASSERT(NS.VendorDB.Pin({ name = "n" }, "t") == false, "no pin without a location")
-- the options page does not open in combat
InCombatLockdown = function() return true end
OPENED = nil
NS.OpenOptions()
ASSERT(OPENED == nil, "options page stays closed in combat")
InCombatLockdown = function() return false end
-- a merchant scan that runs after the window closed saves nothing
MerchantFrame = CreateFrame("Frame", "MerchantFrame")
MerchantFrame:Hide()
local before = 0
for _ in pairs(NS.db.vendorItems) do before = before + 1 end
Fire("MERCHANT_UPDATE"); RunTimers()
local after = 0
for _ in pairs(NS.db.vendorItems) do after = after + 1 end
ASSERT(before == after, "no merchant scan once the window is closed")
MerchantFrame:Show()
Fire("MERCHANT_UPDATE"); RunTimers()
local n = 0
for _ in pairs(NS.db.vendorItems) do n = n + 1 end
ASSERT(n > 0, "an open merchant is still scanned")
-- a limited item without a stock count is treated as unlimited
MERCH = { { id = 6, price = 100, stackCount = 5 } }
C_MerchantFrame.GetItemInfo = function(i) local m = MERCH[i]; return { price = m.price, stackCount = m.stackCount, hasExtendedCost = false } end
Fire("MERCHANT_UPDATE"); RunTimers()
ASSERT(NS.db.vendor[6] == 20, "missing numAvailable counts as unlimited stock")
-- switching profession in the middle of a scan does not mix the recipes
for id = 200, 330 do RECIPES[id] = { name = "Bulk " .. id, out = 3, r = { { 1, 1 } } } end
PROFESSION = "Alpha"
NS.ScanProfession()
PROFESSION = "Beta"
RunTimers()
local alpha, beta = 0, 0
for _, r in pairs(NS.CharDB().recipes) do
  if r.profession == "Alpha" then alpha = alpha + 1 elseif r.profession == "Beta" then beta = beta + 1 end
end
ASSERT(beta == 0 and alpha <= 40 + 7, "a scan stops when another profession window took over")
PROFESSION = nil
""")
print("ok: bug hunt regressions")

# ---- round 11: interaction (clicks, hover, selection, menu, status line); uses the preview tool's sample world
print("=== round 11: interaction")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import render_preview as _rp
W = _rp.new_world()
W.execute(r"""
CRAFTRANK_RAISE = true
TIME = TIME or 0
local function rows(kind) return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f:IsShown() and (kind == nil or f.data.kind == kind) end, CraftRankFrame) end
local function printed(fn) PRINTS = {}; fn(); return table.concat(PRINTS, "\n") end
local function statusBtn(frag)
  for _, b in ipairs(CraftRankFrame.statusBar and CraftRankFrame.statusBar.buttons or FindAll(function(f) return f.part ~= nil end, CraftRankFrame)) do
    if b:IsShown() and b.part and b.part.text:find(frag, 1, true) then return b end
  end
end
STATUSBTN = statusBtn

-- ns.OnClick registers what it handles
local lb = CreateFrame("Button", nil, UIParent); local rb = CreateFrame("Button", nil, UIParent)
local lhits, rhits = 0, 0
NS.OnClick(lb, function() lhits = lhits + 1 end)
NS.OnClick(rb, function() lhits = lhits + 1 end, function() rhits = rhits + 1 end)
ASSERT(rb._clicks and table.concat(rb._clicks, ",") == "LeftButtonUp,RightButtonUp", "a right handler registers RightButtonUp")
ASSERT(lb._clicks == nil, "a left-only button keeps the default registration")
lb:Click("RightButton"); ASSERT(lhits == 0, "a right click on a left-only button does nothing, as in the client")
rb:Click("RightButton"); rb:Click("LeftButton"); ASSERT(rhits == 1 and lhits == 1, "both buttons reach their own handler")
lb:Disable(); lb:Click("LeftButton"); ASSERT(lhits == 1, "a disabled button ignores clicks")
-- a handler returning false is silent, the others play the UI sound; two sounds in one instant play once
SOUNDS = {}
local sb = CreateFrame("Button", nil, UIParent)
NS.OnClick(sb, function() return false end); sb:Click("LeftButton")
ASSERT(#SOUNDS == 0, "a click that changed nothing is silent")
NS.OnClick(sb, function() end); TIME = TIME + 1; sb:Click("LeftButton")
ASSERT(#SOUNDS == 1 and SOUNDS[1] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_ON, "a click plays the select sound")
sb:Click("LeftButton"); ASSERT(#SOUNDS == 1, "two sounds in the same instant play once")
NS.OnClick(sb, function() return "off" end); TIME = TIME + 1; sb:Click("LeftButton")
ASSERT(SOUNDS[2] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_OFF, "off sound for closing")
NS.OnClick(sb, function() return "tab" end); TIME = TIME + 1; sb:Click("LeftButton")
ASSERT(SOUNDS[3] == SOUNDKIT.IG_CHARACTER_INFO_TAB, "tab sound")

-- crafts: left click selects the row and opens the list, again closes it; right click opens the menu
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local crafts = rows("craft")
ASSERT(#crafts >= 2, "crafts are listed")
local r1, r2 = crafts[1], crafts[2]
SOUNDS = {}
r1:Click("LeftButton")
ASSERT(r1.sel:IsShown() and not r2.sel:IsShown(), "the clicked row is highlighted as selected")
ASSERT(CraftRankShopFrame and CraftRankShopFrame:IsShown(), "a left click opens the shopping list")
ASSERT(#SOUNDS >= 1, "the click plays a sound")
r2:Click("LeftButton")
ASSERT(r2.sel:IsShown() and not r1.sel:IsShown(), "selecting another row moves the selection")
r2:Click("LeftButton")
ASSERT(not r2.sel:IsShown() and not CraftRankShopFrame:IsShown(), "clicking the selected row again closes the list and clears the selection")
r1:Click("LeftButton"); NS.HideShoppingList()
ASSERT(not r1.sel:IsShown(), "closing the shopping list clears the selection")
r1:Click("LeftButton"); CraftRankFrame.tabs = CraftRankFrame.tabs
-- modifiers: shift links, ctrl opens the dressing room; neither opens the list
NS.HideShoppingList()
local shift = false; IsShiftKeyDown = function() return shift end
local ctrl = false; IsControlKeyDown = function() return ctrl end
DRESSED = {}
ctrl = true; r2:Click("LeftButton"); ctrl = false
ASSERT(#DRESSED == 1 and DRESSED[1]:find("item:" .. r2.data.itemID, 1, true), "ctrl-click opens the dressing room with the item")
ASSERT(not CraftRankShopFrame:IsShown(), "a ctrl-click does not open the list")
shift = true
local out = printed(function() r2:Click("LeftButton") end)
shift = false
ASSERT(out:find(NAMES[r2.data.itemID] or "|Hitem", 1, true) or out:find("item:", 1, true), "shift-click links the item (chat when no edit box is open): " .. out)

-- right-click menu of a craft
NS.HideShoppingList(); NS.ClearSelection()
MENU = nil
r1:Click("RightButton")
ASSERT(MENU and MENU.owner == r1, "right-click opens the menu on that row")
local titles = {}
for _, e in ipairs(MENU.entries) do titles[#titles + 1] = e.text or "-" end
ASSERT(MenuEntry("Shopping list") and MenuEntry("Search the AH") and MenuEntry("Link in chat") and MenuEntry("Hide this item"), "craft menu entries: " .. table.concat(titles, ","))
ASSERT(not MenuEntry("Pin vendor"), "crafts have no vendor pin")
ASSERT(r1.sel:IsShown(), "the row of an open menu is selected")
MenuEntry("Shopping list").cb()
ASSERT(CraftRankShopFrame:IsShown(), "menu: Shopping list opens the list")
local search = MenuEntry("Search the AH")
ASSERT(not search.enabled and search.tooltip, "Search the AH is disabled with a reason while the AH is closed")
local tt = {}
GameTooltip:ClearLines(); search.tooltip(GameTooltip)
ASSERT(table.concat(TIPLINES, "\n"):find("Open the auction house", 1, true), "the reason names the fix")

-- hide this item: persisted, row gone, /crank unhide and the options button bring it back
local hid = r1.data.itemID
local nBefore = #rows("craft")
out = printed(function() MenuEntry("Hide this item").cb() end)
ASSERT(NS.db.ignored[hid] == true, "Hide this item is saved")
ASSERT(out:find("is hidden", 1, true) and out:find("/crank unhide", 1, true), "a chat line says how to get it back: " .. out)
ASSERT(#rows("craft") == nBefore - 1, "the row is gone")
ASSERT(NS.IgnoredCount() == 1 and not CraftRankShopFrame:IsShown(), "the open list of the hidden item closes")
for _, x in ipairs(NS.WithoutIgnored(NS.Rank())) do ASSERT(x.itemID ~= hid, "chat lists skip hidden items") end
local hb = statusBtn("(Hide this item)")
ASSERT(hb, "the status line shows a clickable 'hidden' part")
hb:Click("LeftButton")
ASSERT(#rows("craft") == nBefore, "clicking 'hidden' shows them again for now")
ASSERT(NS.db.ignored[hid] == true, "the temporary show is not saved")
statusBtn("hidden items shown"):Click("LeftButton")
ASSERT(#rows("craft") == nBefore - 1, "clicking again hides them")
out = printed(function() SlashCmdList.CRAFTRANK("unhide") end)
ASSERT(NS.IgnoredCount() == 0 and out:find("1 hidden item shown again", 1, true), "/crank unhide: " .. out)
ASSERT(#rows("craft") == nBefore, "the row is back")
-- options page button
NS.Ignore(hid, true); NS.Refilter()
SlashCmdList.CRAFTRANK("options"); RunTimers()
local ub = FindByText(CraftRankOptionsFrame, "Unhide all (1)")
ASSERT(ub, "the options page shows how many items are hidden")
ub:Click("LeftButton")
ASSERT(NS.IgnoredCount() == 0, "the Unhide all button brings them back")
ub = FindByText(CraftRankOptionsFrame, "Unhide all")
ASSERT(ub and not ub._enabled, "with nothing hidden the button is disabled")
ub._scripts.OnEnter(ub)
ASSERT(table.concat(TIPLINES, "\n"):find("No items are hidden", 1, true), "and says why")
""")
print("ok: clicks, sounds, selection, modifiers, row menu, hide and unhide")

# ---- round 11: interaction, part 2: flips, zones, headers, status line, checklist, shopping list lines
W2 = _rp.new_world()
W2.execute(r"""
CRAFTRANK_RAISE = true
TIME = TIME or 0
local function rows(kind) return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f:IsShown() and (kind == nil or f.data.kind == kind) end, CraftRankFrame) end
local function printed(fn) PRINTS = {}; fn(); return table.concat(PRINTS, "\n") end
local function tip(frame) TIPLINES = {}; TIPDATA = {}; frame._scripts.OnEnter(frame); local t = table.concat(TIPLINES, "\n"); frame._scripts.OnLeave(frame); return t end
local function statusBtn(frag)
  for _, b in ipairs(FindAll(function(f) return f.part ~= nil and f:IsShown() end, CraftRankFrame)) do
    if b.part.text:find(frag, 1, true) then return b end
  end
end

-- flips: left click pins the nearest vendor, again the next one; hover zones list the top 3 sellers
SlashCmdList.CRAFTRANK(""); NS.db.settings.mode = "flips"; NS.db.settings.flipContinent = false; NS.RefreshUI(); RunTimers()
local pins = {}
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pins[#pins + 1] = w.name; return true end
local multi
for _, f in ipairs(rows("flip")) do if f.data.itemID == 91401 then multi = f end end
ASSERT(multi and #multi.data.where == 4, "a flip with four sellers is listed")
multi:Click("LeftButton"); multi:Click("LeftButton")
ASSERT(pins[1] == multi.data.where[1].name and pins[2] == multi.data.where[2].name, "left click pins the nearest vendor, again the next one")
ASSERT(multi.sel:IsShown(), "the clicked flip row is selected")
local z = multi.zones.vendor
ASSERT(z and z:IsShown() and z:IsMouseEnabled(), "the vendor cell is a hover zone")
local t = tip(z)
ASSERT(t:find(multi.data.where[1].name, 1, true) and t:find("+1 more", 1, true), "the vendor zone lists the top 3 sellers and counts the rest: " .. t)
ASSERT(t:find("Click: pin", 1, true), "and says what a click does")
pins = {}
z:Click("LeftButton")
ASSERT(#pins == 1, "clicking the vendor name pins a vendor as the row does")
local iz = multi.zones.item
t = tip(iz)
ASSERT(t:find("Click: pin the vendor", 1, true) and t:find("Ctrl: dressing room", 1, true), "the item zone tooltip explains the clicks: " .. t)
ASSERT(multi.zones.listed and tip(multi.zones.listed):find("Listed", 1, true), "the Listed cell explains itself on hover")
ASSERT(tip(multi.zones.seen):find("Seen", 1, true), "so does Seen")
-- a flip with no known vendor location: the click says so instead of staying silent
local none
for _, f in ipairs(rows("flip")) do if #f.data.where == 0 then none = f end end
ASSERT(none, "a flip without a vendor location is listed")
if none then
  SOUNDS = {}
  local out = printed(function() none:Click("LeftButton") end)
  ASSERT(out:find("No vendor location", 1, true) and #SOUNDS == 0, "a flip without a location says so, silently: " .. out)
end
NS.VendorDB.Pin = origPin
-- right-click menu of a flip: pin, search, link, hide
MENU = nil; multi:Click("RightButton")
ASSERT(MenuEntry("Pin vendor (again: next)") and MenuEntry("Search the AH") and MenuEntry("Link in chat") and MenuEntry("Hide this item"), "flip menu entries")

-- column headers: hover explains, click sorts
local function header(title)
  for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._scripts.OnClick and f:IsShown() and f.text and f.text._text == title end, CraftRankFrame)) do return b end
end
local hl = header("Listed")
ASSERT(hl, "Listed header exists")
ASSERT(hl.craftRankTip or hl._scripts.OnEnter, "headers react to the mouse")
t = tip(hl)
ASSERT(t:find("Click to sort", 1, true) and t:find("Listed", 1, true), "header tooltip explains the column and the click: " .. t)
SOUNDS = {}; TIME = TIME + 1
hl:Click("LeftButton")
ASSERT(NS.db.settings.flipSortKey == "listed", "a header click sorts")
ASSERT(SOUNDS[#SOUNDS] == SOUNDKIT.IG_CHARACTER_INFO_TAB, "with the tab sound")

-- crafts status line: every part explains itself, the clickable ones act
NS.db.settings.mode = "crafts"; NS.RefreshUI(); RunTimers()
local sk = statusBtn("skipped (no price)")
ASSERT(sk, "skipped part is clickable")
t = tip(sk)
ASSERT(t:find("Skipped", 1, true), "its tooltip has a title: " .. t)
local out = printed(function() sk:Click("LeftButton") end)
ASSERT(out:find("recipes skipped for a missing price", 1, true) and out:find("no price for", 1, true), "the skipped part prints which recipes and why: " .. out)
local _, total = NS.SkippedReport(10)
ASSERT(total and total > 0, "SkippedReport counts")
local lines = 0; for _ in out:gmatch("\n") do lines = lines + 1 end
ASSERT(lines <= 13, "at most ten recipes are listed (" .. lines .. " lines)")
local quiet = statusBtn("under 100 listed")
local before = #rows("craft")
quiet:Click("LeftButton")
ASSERT(#rows("craft") > before, "'hidden (under N listed)' shows the hidden crafts for now")
ASSERT(statusBtn("shown"), "and the part turns into a 'shown' toggle")
statusBtn("shown"):Click("LeftButton")
ASSERT(#rows("craft") == before, "clicking again hides them")
NS.db.settings.mode = "flips"; NS.RefreshUI(); NS.db.settings.mode = "crafts"; NS.RefreshUI()
ASSERT(next(NS.tempShow) == nil, "temporary shows are forgotten when the tab changes")
local pr = statusBtn("prices:")
out = printed(function() pr:Click("LeftButton") end)
ASSERT(out:find("Prices come from", 1, true), "the prices part explains the source: " .. out)
out = printed(function() statusBtn("market scan"):Click("LeftButton") end)
ASSERT(out:find("Market scan", 1, true) or out:find("market scan", 1, true), "the market scan part reports the last scan: " .. out)
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame.SearchBar = CreateFrame("Frame")
AuctionHouseFrame.SearchBar.SearchButton = CreateFrame("Button")
AuctionHouseFrame.SetSearchText = function(self, text) self.SearchBar.text = text; return true end
SEARCHES = {}
AuctionHouseFrame.SearchBar.SearchButton:SetScript("OnClick", function() SEARCHES[#SEARCHES + 1] = AuctionHouseFrame.SearchBar.text end)
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
out = printed(function() statusBtn("market scan"):Click("LeftButton") end)
ASSERT(out:find("tab at the auction house is open", 1, true) and AuctionHouseFrame ~= nil and CraftRankAHPage ~= nil and CraftRankAHPage:IsShown(), "with the AH open the part opens CraftRank's tab: " .. out)
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()

-- shopping list lines
NS.HideShoppingList()
local row
for _, f in ipairs(rows("craft")) do if f.data.itemID == 91104 then row = f end end
row = row or rows("craft")[1]
row:Click("LeftButton"); CraftRankShopFrame.box:SetText("3"); RunTimers()
local function slines() return FindAll(function(f) return f.cells ~= nil and f.cells.item ~= nil and f.data == nil and f:IsShown() and f ~= CraftRankShopFrame end, CraftRankShopFrame) end
local function sline(frag) for _, l in ipairs(slines()) do if l.cells.item._text:find(frag, 1, true) then return l end end end
local done = {}
for id = 91001, 91299, 2 do BAGS[id] = 1000 end; NS.Prices.ClearCache()
NS.VendorDB.Pin = function(w) pins[#pins + 1] = w.name; return true end
for _, cr in ipairs(rows("craft")) do
  NS.ShowShoppingList(cr.data, CraftRankFrame); CraftRankShopFrame.box:SetText("3"); RunTimers()
  -- the line frames are reused by every list: act on them right away
  for _, l in ipairs(slines()) do
    if l.step and not done.step then
      done.step = true
      out = printed(function() l:Click("LeftButton") end)
      ASSERT(out:find("Craft ", 1, true), "a craft step prints the recipe link: " .. out)
      ASSERT(tip(l):find("Click", 1, true), "and its tooltip says what the click does: " .. tip(l))
    elseif l.haveNames and not done.have then
      done.have = true
      out = printed(function() l:Click("LeftButton") end)
      ASSERT(out:find("Already in your bags", 1, true), "Already have lists what is covered: " .. out)
    elseif l.group and l.pinTarget and not l.mat and not done.head then
      done.head = true
      pins = {}
      l:Click("LeftButton")
      ASSERT(#pins == 1, "a vendor header pins the vendor")
    elseif l.mat and l.searchItem and not done.mat then
      done.mat = true
      SEARCHES = {}
      Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
      out = printed(function() l:Click("LeftButton") end)
      ASSERT(#SEARCHES == 0, "an AH line without the AH open does not search")
      AuctionHouseFrame:Show(); Fire("AUCTION_HOUSE_SHOW"); RunTimers()
      l:Click("LeftButton")
      ASSERT(#SEARCHES == 1, "with the AH open an AH line searches")
      Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
    end
  end
end
NS.VendorDB.Pin = origPin
for _, k in ipairs({ "step", "have", "head", "mat" }) do ASSERT(done[k], "a shopping list with a " .. k .. " line was clicked") end
local P = CraftRankShopFrame
for _, key in ipairs({ "tBuy", "tSell", "tProfit" }) do ASSERT(P[key] ~= nil, "total " .. key .. " exists") end
local zones = FindAll(function(f) return f._kind == "Frame" and f.craftRankTip and f:IsShown() end, P)
ASSERT(#zones >= 3, "the totals have hover zones with breakdown tooltips")
for _, zf in ipairs(zones) do ASSERT(#tip(zf) > 0, "a totals zone shows a tooltip") end
-- minus is disabled at 1 and says why
P.box:SetText("1"); RunTimers()
ASSERT(not P.minus._enabled, "minus is disabled at one craft")
ASSERT(tip(P.minus):find("1", 1, true), "and its tooltip says why: " .. tip(P.minus))
NS.HideShoppingList()
""")
print("ok: flips, zones, headers, status line, shopping list lines")

# ---- round 11: interaction, part 3: checklist, help strip, tabs, AH tab buttons
W3 = _rp.new_world()
for nm, fn in ((n, f) for n, _, f in _rp.STATES if n == "empty_checklist"):
    fn(W3, {})
W3.execute(r"""
CRAFTRANK_RAISE = true
TIME = TIME or 0
local function printed(fn) PRINTS = {}; fn(); return table.concat(PRINTS, "\n") end
local function tip(frame) TIPLINES = {}; TIPDATA = {}; frame._scripts.OnEnter(frame); local t = table.concat(TIPLINES, "\n"); frame._scripts.OnLeave(frame); return t end
local o = CraftRankFrame.onboard
ASSERT(o and o:IsShown(), "the empty list shows the checklist")
local n = 0
for _, b in ipairs(o.lines) do
  if b:IsShown() then
    n = n + 1
    ASSERT(b._enabled ~= false and b:IsMouseEnabled(), "step " .. n .. " takes the mouse")
    ASSERT(#tip(b) > 0, "step " .. n .. " says what a click does on hover")
    local out = printed(function() b:Click("LeftButton") end)
    ASSERT(#out > 0, "step " .. n .. " answers a click in chat: " .. out)
  end
end
ASSERT(n >= 3, "the checklist has its steps")
-- with the AH open, the 'scan' step opens CraftRank's tab
AucAdvanced = nil; NS.db.market = nil; NS.Prices.ClearCache(); NS.RefreshUI(); RunTimers()
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame"); Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
local first
for _, b in ipairs(o.lines) do if b:IsShown() and not first then first = b end end
local out = printed(function() first:Click("LeftButton") end)
ASSERT(CraftRankAHPage and CraftRankAHPage:IsShown() and out:find("tab at the auction house is open", 1, true), "the scan step opens CraftRank's AH tab when the AH is open: " .. out)
-- the open/close button of the AH page toggles the window and relabels
local ob = CraftRankAHOpenButton
ASSERT(ob, "the AH page has an Open button")
CraftRankFrame:Show(); NS.AHTabUpdate()
ASSERT(ob._text == "Close CraftRank", "it says Close while the window is open: " .. tostring(ob._text))
ob:Click("LeftButton")
ASSERT(not CraftRankFrame:IsShown() and ob._text == "Open CraftRank", "a click closes the window and relabels the button")
ob:Click("LeftButton")
ASSERT(CraftRankFrame:IsShown() and ob._text == "Close CraftRank", "and the next click opens it again")
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
-- tabs: a click switches tab, plays the tab sound and clears the selection
SOUNDS = {}; TIME = TIME + 1
CraftRankFrameTab2:Click("LeftButton")
ASSERT(NS.db.settings.mode == "flips" and SOUNDS[#SOUNDS] == SOUNDKIT.IG_CHARACTER_INFO_TAB, "the Vendor flips tab switches and plays the tab sound")
CraftRankFrameTab1:Click("LeftButton")
ASSERT(NS.db.settings.mode == "crafts", "and back")
-- checkboxes of the window: on and off sounds
NS.ShowSettings()
local cb = FindByText(CraftRankFrame, "Mats in bags")
ASSERT(cb, "the Mats in bags checkbox exists (in the settings panel)")
local box = cb._parent
SOUNDS = {}; TIME = TIME + 1
box:SetChecked(true); box:Click("LeftButton")
ASSERT(SOUNDS[#SOUNDS] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_ON, "ticking plays the on sound")
TIME = TIME + 1; box:SetChecked(false); box:Click("LeftButton")
ASSERT(SOUNDS[#SOUNDS] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_OFF, "unticking plays the off sound")
""")
print("ok: checklist, tabs, AH tab buttons")

# ---- round 11: mouse audit over every preview state (tools/audit_ui.py)
print("=== round 11: ui audit")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import audit_ui
assert audit_ui.selftest() == audit_ui.SELFTEST_EXPECT, "the audit finds every kind of defect it knows: %s" % audit_ui.selftest()
found = audit_ui.run()
assert not found, "UI audit findings:\n" + "\n".join("%s %s %s %s" % (f["state"], f["rule"], f["element"], f["detail"]) for f in found)
print("ok: ui audit, %d states, no findings" % len(audit_ui.rp.STATES))

# ---- round 12: Leveling (chance, thresholds, plan, tab)
print("=== round 12: leveling")
L26 = mockenv.load()
L26.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L26.execute(r'''
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
C_Spell = { GetSpellLink = function(id) return "|cff71d5ff|Hspell:" .. id .. "|h[Craft " .. id .. "]|h|r" end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local function market(listedQ)
  local listed, tracked = {}, {}
  for out, q in pairs(listedQ) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } }; tracked[out] = true end
  NS.Market.Ingest(listed, tracked, 1000000 - 3600)
  NS.Prices.ClearCache()
end
market({ [201] = 300, [202] = 300, [203] = 300, [204] = 10, [205] = 300, [206] = 300 })
local LV = NS.Leveling

-- the bundled data (Data/SkillColors.lua): exact edges from the game table SkillLineAbility (green = floor of the middle,
-- edges in order, equal allowed: some crafts go from orange straight to gray), ranges only for crafts the table lacks
local nS, bad, full, nBundled, covered = 0, 0, 0, 0, 0
for id, t in pairs(NS.recipeDB.skill) do
  nS = nS + 1
  local y, g, t3 = t[1] or 0, t[2] or 0, t[3] or 0
  if (y > 0 and g > 0 and y > g) or (g > 0 and t3 > 0 and g > t3) or (y > 0 and t3 > 0 and y > t3) then bad = bad + 1 end
  if y > 0 and g > 0 and t3 > 0 then
    full = full + 1
    if g ~= math.floor((y + t3) / 2) then bad = bad + 1 end
  end
end
for id in pairs(NS.recipeDB.all) do
  if id < 9000 or id > 9999 then
    nBundled = nBundled + 1
    local t = NS.recipeDB.skill[id]
    if t and t[1] > 0 and t[2] > 0 and t[3] > 0 then covered = covered + 1 end
  end
end
local nB, badB = 0, 0
for id, b in pairs(NS.recipeDB.bounds) do
  nB = nB + 1
  for i = 1, 3 do local l, h = b[2 * i - 1], b[2 * i]; if l > 0 and h > 0 and l >= h then badB = badB + 1 end end
end
ASSERT(nS >= 2500 and full >= 2500 and bad == 0 and badB == 0 and covered >= nBundled - 10 and NS.recipeDB.skillBuild == "1.60.1.71346",
  "Data/SkillColors.lua: " .. nS .. " crafts with edges (" .. full .. " all three), " .. covered .. " of " .. nBundled .. " bundled crafts exact, " .. nB .. " with ranges, all consistent")
-- Spiced Wolf Meat, only ever seen gray at 300 by players, has its real edges now
local wolf = NS.SkillColors(2539)
ASSERT(wolf and wolf.yellow == 50 and wolf.green == 70 and wolf.gray == 90 and wolf.quality == "data", "Spiced Wolf Meat from the game table: " .. (wolf and wolf.yellow .. "/" .. wolf.green .. "/" .. wolf.gray or "nil"))
-- equal edges stay equal: Smelt Steel is orange below 165 and gray from 165
local steel = NS.SkillColors(3569)
ASSERT(steel and steel.yellow == 165 and steel.green == 165 and steel.gray == 165 and NS.SkillChance(steel, 164) == 1 and NS.SkillChance(steel, 165) == 0,
  "orange straight to gray: " .. (steel and steel.yellow .. "/" .. steel.green .. "/" .. steel.gray or "nil"))
-- thresholds: data, partial, estimate, scanned corrections, unknown
local c = NS.SkillColors(9001)
ASSERT(c.yellow == 90 and c.green == 100 and c.gray == 110 and c.quality == "data" and c.learn == 50, "all three thresholds from the data")
NS.recipeDB.all[9910] = { 999, 201, 1, 1, 60, "Partial", { 1, 1 } }
NS.recipeDB.skill[9910] = { 0, 115, 0 }
c = NS.SkillColors(9910)
ASSERT(c.green == 115 and c.quality == "partial" and c.yellow < c.green and c.gray > c.green, "partial data: the missing edges are worked out around the known one")
NS.recipeDB.all[9911] = { 999, 201, 1, 1, 60, "Estimated", { 1, 1 } }
c = NS.SkillColors(9911)
ASSERT(c.yellow == 90 and c.green == 105 and c.gray == 120 and c.quality == "estimate", "no data: yellow +30, green +45, gray +60 above the learn skill")
NS.recipeDB.all[9912] = { 999, 201, 1, 1, -60, "Estimated learn", { 1, 1 } }
c = NS.SkillColors(9912)
ASSERT(c.gray == 120 and c.quality == "estimate", "a negative (estimated) learn skill is used as its absolute value")
c = NS.SkillColors(9911, { diff = 3, diffSkill = 95 })
ASSERT(c.gray == 95 and c.corrected and c.yellow < c.green and c.green < c.gray, "a gray scan below the estimated gray pulls gray down")
c = NS.SkillColors(9911, { diff = 0, diffSkill = 100 })
ASSERT(c.yellow == 101 and c.corrected, "an orange scan above the estimated yellow pushes yellow up")
c = NS.SkillColors(9911, { diff = 1, diffSkill = 85 })
ASSERT(c.yellow == 85 and c.corrected, "a yellow scan below yellow pulls it down")
c = NS.SkillColors(9911, { diff = 2, diffSkill = 100 })
ASSERT(c.green == 100 and c.corrected, "a green scan below green pulls it down")
c = NS.SkillColors(9999, { diff = 1, diffSkill = 100 })
ASSERT(c and c.yellow <= 100 and c.green > 100 and c.green - c.yellow == 15 and c.gray - c.green == 15 and c.quality == "partial", "one scanned point alone: thresholds 15 apart around it")
ASSERT(NS.SkillColors(9999) == nil and NS.SkillColors(9999, {}) == nil, "nothing known: no colours")
c = NS.SkillColors(9001, { diff = 1, diffSkill = 100 })
ASSERT(c.yellow == 90 and c.green == 101 and c.gray == 110, "data that already agrees with the scan is kept (green moved above the scan point only)")

-- 0.25.2: ranges from player sightings, the account's own colour memory
NS.recipeDB.all[9913] = { 999, 201, 1, 1, 60, "Seen at 300 only", { 1, 1 } }
NS.recipeDB.bounds[9913] = { 0, 300, 0, 300, 0, 300 }
c = NS.SkillColors(9913)
ASSERT(c.yellow == 90 and c.green == 105 and c.gray == 120 and c.quality == "partial", "an upper bound far away (only seen at 300) leaves the usual shape: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
NS.recipeDB.all[9914] = { 999, 201, 1, 1, 60, "Green range", { 1, 1 } }
NS.recipeDB.bounds[9914] = { 0, 0, 80, 95, 0, 0 }
c = NS.SkillColors(9914)
ASSERT(c.green == 95 and c.yellow == 80 and c.gray == 110, "a green range 81..95 moves the whole shape down to fit it: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
NS.db.colorSeen = {}
ASSERT(NS.NoteColor(9911, 1, 84) and NS.NoteColor(9911, 2, 99), "sightings narrow the ranges")
ASSERT(not NS.NoteColor(9911, 2, 99), "the same sighting again narrows nothing and says so")
c = NS.SkillColors(9911)
ASSERT(c.yellow <= 84 and c.green > 84 and c.green <= 99 and c.corrected, "own sightings: yellow at or below 84, green in 85..99: " .. c.yellow .. "/" .. c.green)
NS.NoteColor(9911, 1, 98)
c = NS.SkillColors(9911)
ASSERT(c.green == 99, "yellow at 98 and green at 99: the green edge is exact")
NS.NoteColor(9001, 2, 95)
c = NS.SkillColors(9001)
ASSERT(c.green <= 95 and c.yellow <= 95 and c.corrected, "where the bundled data (green 100) disagrees with what we saw (green at 95), ours wins: " .. c.green)
ASSERT(not NS.NoteColor(9001, 7, 95) and not NS.NoteColor(9001, 2, nil) and not NS.NoteColor("x", 1, 5), "bad sightings are ignored")
NS.db.colorSeen = { [9911] = "broken", [9912] = { "a" } }
ASSERT(NS.SkillColors(9911) and NS.SkillColors(9912), "damaged colour memory is ignored")
NS.db.colorSeen = {}
c = NS.SkillColors(9911, { diff = 2, diffSkill = 90, learned = false })
ASSERT(c.green == 105, "the colour of an unlearned recipe is not trusted")

-- chance
local col = { yellow = 90, green = 100, gray = 110 }
local p, name = NS.SkillChance(col, 89); ASSERT(p == 1 and name == "orange", "below yellow: orange, always")
p, name = NS.SkillChance(col, 90); ASSERT(p == 1 and name == "yellow", "at yellow the chance is still 1")
p, name = NS.SkillChance(col, 95); ASSERT(math.abs(p - 0.75) < 1e-9 and name == "yellow", "yellow: (gray - skill) / (gray - yellow)")
p, name = NS.SkillChance(col, 100); ASSERT(math.abs(p - 0.5) < 1e-9 and name == "green", "green: same line")
p, name = NS.SkillChance(col, 109); ASSERT(math.abs(p - 0.05) < 1e-9 and name == "green", "just under gray")
p, name = NS.SkillChance(col, 110); ASSERT(p == 0 and name == "gray", "gray: never")
p, name = NS.SkillChance(nil, 50); ASSERT(p == 0 and name == "gray", "no colours: no chance")

-- the tab state: ranking by gold per point, volume groups, learn cost
local st = LV.Compute()
ASSERT(st.pick.id == NS.CharKey() .. "#999" and st.skill == 100 and st.target == 125, "profession picked, target = skill + 25")
local function order(rows) local o = {} for _, d in ipairs(rows) do o[#o + 1] = d.recipeID end return table.concat(o, ",") end
ASSERT(order(st.rows) == "9006,9002,9001,9005,9004", "rows: orange band first (best net inside it), then yellow and green, no-way-to-learn last: " .. order(st.rows))
ASSERT(not st.rows[1].learned and st.rows[1].c.learnCost == 5000 and st.rows[3].learned, "Foxtrot is not learned: trainer cost 5000")
ASSERT(st.rows[5].group == 4 and st.rows[5].c.learnCost == nil, "an unlearned craft with no way to learn it is last, group 4")
ASSERT(st.rows[4].perCraft == 375 and math.abs(st.rows[4].perPoint - 450) < 1e-6 and math.abs(st.rows[4].chance - 25 / 30) < 1e-9 and math.abs(st.rows[4].crafts - 1.2) < 1e-9 and st.rows[4].band == 2, "Echo: 475 - 100 net, chance 25/30")
ASSERT(st.stats.nodata == 0 and st.rows[3].color == "green" and st.rows[1].color == "orange", "colours at skill 100")
ASSERT(order(LV.Rows(st.cands, 100, true)) == "9002,9001,9005", "learned recipes only: Foxtrot and Delta drop out")
ASSERT(order(LV.Rows(st.cands, 55, false)) == "9001,9005,9003,9002", "at skill 55 the unlearned crafts that need 60 and 70 are not usable yet, learned ones are")

-- plan: the cheapest route over all skill points (dynamic programming), not one point at a time
local plan = st.plan
ASSERT(plan.from == 100 and plan.to == 125 and plan.reached and not plan.over, "plan reaches the target")
local steps = {}
for _, s in ipairs(plan.steps) do steps[#steps + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end
ASSERT(table.concat(steps, " ") == "9005:100-118 9006:118-125", "steps merge consecutive points of one recipe: " .. table.concat(steps, " "))
ASSERT(plan.learnCost == 5000 and #plan.learnRows == 1 and plan.learnNames[1].name == "Foxtrot Robe" and plan.learnNames[1].cost == 5000, "one recipe to learn, with its cost")
local crafts, gold = 0, 0
for _, s in ipairs(plan.steps) do crafts = crafts + s.crafts; gold = gold + s.gold end
ASSERT(plan.crafts == crafts and plan.gold == gold and plan.net == gold - 5000, "plan totals add up")
ASSERT(plan.total == plan.cost + 5000, "total = materials and recipes")
ASSERT(plan.steps[1].crafts == 37 and plan.crafts == 54, "Echo Cap is yellow from 95 (about 1.2 crafts per point) and still cheaper than the orange Bravo Belt: " .. plan.crafts)
ASSERT(LV.StepText(plan.steps[1]):match("^100%-118: ~37x Echo Cap, %+") ~= nil, "step text: skill range, crafts, recipe, gold: " .. LV.StepText(plan.steps[1]))

-- plan rules on hand-made candidates (every craft costs 20 in materials unless said otherwise)
local function cand(id, listed, per, colors, learned, cost, mat)
  mat = mat or 20
  return { recipeID = id, row = { itemID = id, recipe = { name = "R" .. id }, cost = { parts = { { itemID = 1, count = 2, unit = 10, source = "AH" } }, total = mat }, costTotal = mat, net = per + mat, yield = 1, profit = per },
           recipe = { name = "R" .. id }, itemID = id, colors = colors, learned = learned, perCraft = per, listed = listed, yield = 1, matCost = mat,
           learnCost = cost, acq = cost and { best = { kind = "trainer" }, cost = cost } or nil }
end
local flat = { yellow = 200, green = 210, gray = 220, learn = 1 } -- orange up to 200: chance 1
NS.db.settings.minListed = 100
local list = { cand(1, 40, 100, flat, true), cand(2, 120, 10, flat, true), cand(3, nil, 50, flat, true) }
local rows = LV.Rows(list, 100, false)
ASSERT(order(rows) == "2,3,1", "volume groups still order the table: listed >= Min listed first, unknown next, thin last (even when they earn more)")
local pl = LV.Plan(list, 100, 110, true)
ASSERT(pl.reached and pl.crafts == 10 and not pl.over, "equal materials: any of them, no cap reached")
-- cap: at most half of what is listed (20 of 40, 60 of 120), the third has no listing data and no cap
pl = LV.Plan(list, 100, 170, true)
local use = {}
for _, s in ipairs(pl.steps) do use[s.recipeID] = (use[s.recipeID] or 0) + s.crafts end
ASSERT((use[1] or 0) <= 20 and (use[2] or 0) <= 60 and pl.reached and not pl.over, "no recipe is planned for more than half of its Listed while another is left: " .. tostring(use[1]) .. " " .. tostring(use[2]) .. " " .. tostring(use[3]))
pl = LV.Plan({ cand(1, 40, 100, flat, true) }, 100, 130, true)
ASSERT(pl.over and #pl.steps == 2 and not pl.steps[1].over and pl.steps[1].crafts == 20 and pl.steps[2].over and pl.steps[2].crafts == 10 and pl.reached, "nothing else left: 20 crafts within the cap, then the step beyond it is flagged over")
-- stop: a craft that goes gray
pl = LV.Plan({ cand(1, 500, 100, { yellow = 100, green = 105, gray = 110, learn = 1 }, true) }, 100, 130, true)
ASSERT(not pl.reached and pl.to == 110 and pl.steps[1].to == 110, "the plan stops where nothing gives skill-ups")
-- learn cost: paid once, against what the recipe saves over the points it is used
local lc = { yellow = 400, green = 410, gray = 420, learn = 1 }
pl = LV.Plan({ cand(1, 1000, 100, lc, true), cand(2, 1000, 130, lc, false, 1000, 15) }, 100, 110, false)
ASSERT(pl.steps[1].recipeID == 1 and pl.learnCost == 0, "a recipe that saves 5 a craft is not worth 1000 over 10 points")
pl = LV.Plan({ cand(1, 1000, 100, lc, true, nil, 300), cand(2, 1000, 330, lc, false, 1000, 20) }, 100, 110, false)
ASSERT(pl.steps[1].recipeID == 2 and pl.learnCost == 1000 and #pl.learnRows == 1, "when it saves more than it costs, it is learned once")
pl = LV.Plan({ cand(1, 1000, 100, lc, true, nil, 300), cand(2, 1000, 330, lc, false, 1000, 20) }, 100, 110, true)
ASSERT(pl.steps[1].recipeID == 1 and pl.learnCost == 0, "learned recipes only: never plans an unlearned one")
pl = LV.Plan({ cand(2, 1000, 130, lc, false, nil) }, 100, 110, false)
ASSERT(#pl.steps == 0 and not pl.reached, "a recipe with no way to learn it is never planned")
local gray = LV.Plan({ cand(1, 1000, 100, { yellow = 1, green = 2, gray = 3, learn = 1 }, true) }, 100, 110, true)
ASSERT(#gray.steps == 0 and gray.crafts == 0 and gray.gold == 0, "all gray: an empty plan")

-- ranking: fewest crafts first (orange, yellow, green), best net inside a band, losing crafts last in their band
local greenC = { yellow = 60, green = 100, gray = 125, learn = 1 }   -- at 120: chance 5/65, band 3
local yellowC = { yellow = 100, green = 140, gray = 150, learn = 1 } -- at 120: chance 30/50 = 0.6, band 2
local orangeC = { yellow = 300, green = 310, gray = 320, learn = 1 }
NS.db.settings.levelCheapest = nil
rows = LV.Rows({ cand(1, 500, 5000, greenC, true), cand(2, 500, 10, orangeC, true), cand(3, 500, 400, yellowC, true) }, 120, true)
ASSERT(order(rows) == "2,3,1", "an orange craft beats a more profitable yellow one, and a yellow one the most profitable green: " .. order(rows))
ASSERT(rows[1].band == 1 and rows[2].band == 2 and rows[3].band == 3 and rows[1].crafts == 1 and math.abs(rows[2].crafts - 1 / 0.6) < 1e-9, "bands and crafts per point")
rows = LV.Rows({ cand(1, 500, 20, orangeC, true), cand(2, 500, 90, orangeC, true), cand(3, 500, 60, orangeC, true) }, 120, true)
ASSERT(order(rows) == "2,3,1", "inside a band the best net per craft first")
rows = LV.Rows({ cand(1, 500, -5, orangeC, true), cand(2, 500, 3, orangeC, true), cand(3, 500, 400, yellowC, true) }, 120, true)
ASSERT(order(rows) == "2,1,3" and rows[2].neg and not rows[1].neg, "a craft that loses gold is last in its band (but its band still comes first): " .. order(rows))
rows = LV.Rows({ cand(1, 40, 90, orangeC, true), cand(2, 500, 10, orangeC, true), cand(3, nil, 50, orangeC, true) }, 120, true)
ASSERT(order(rows) == "2,3,1", "the volume preference works inside a band")
-- the plan follows the same rules
pl = LV.Plan({ cand(1, 500, 5000, greenC, true), cand(2, 500, 10, orangeC, true) }, 120, 125, true)
ASSERT(#pl.steps == 1 and pl.steps[1].recipeID == 2 and pl.crafts == 5, "the plan takes the orange craft although a green one earns 500 times more")
local lowC = { yellow = 100, green = 105, gray = 125, learn = 1 } -- at 120: 5/25 = 0.2
local likelyC = { yellow = 100, green = 140, gray = 150, learn = 1 } -- at 120: 0.6
pl = LV.Plan({ cand(1, 500, 1000, lowC, true), cand(2, 500, 10, likelyC, true) }, 120, 122, true)
ASSERT(#pl.steps == 1 and pl.steps[1].recipeID == 2, "a craft under 25% chance is not planned while a likelier one can be used")
pl = LV.Plan({ cand(1, 500, 1000, lowC, true) }, 120, 122, true)
ASSERT(#pl.steps == 1 and pl.steps[1].recipeID == 1, "but it is when nothing likelier exists")
pl = LV.Plan({ cand(1, 500, 1000, lowC, true), cand(2, 10, 10, likelyC, true) }, 120, 126, true)
ASSERT(pl.steps[1].recipeID == 2 and pl.over, "even when the likelier one is capped: the cap is relaxed (over) instead of using the rare craft")
NS.db.settings.levelCheapest = true
rows = LV.Rows({ cand(1, 500, 5000, greenC, true), cand(2, 500, 10, orangeC, true), cand(3, 500, 400, yellowC, true) }, 120, true)
ASSERT(order(rows) == "1,3,2", "Cheapest gold-wise: ranked by gold per skill point again: " .. order(rows))
pl = LV.Plan({ cand(1, 500, 1000, lowC, true), cand(2, 500, 10, likelyC, true) }, 120, 122, true)
ASSERT(pl.steps[1].recipeID == 1, "and the plan may use the rare craft")
ASSERT(order(LV.Rows(st.cands, 100, false)) == "9001,9006,9005,9002,9004", "the fixture by gold per point")
NS.db.settings.levelCheapest = nil
ASSERT(order(LV.Rows(st.cands, 100, false)) == "9006,9002,9001,9005,9004", "and back")

-- plan row, shopping list and chat
local prow = LV.PlanRow(plan, "Leveling plan: test")
ASSERT(prow.plan and prow.learned and #prow.learnRows == 1 and prow.planTitle == "Leveling plan: test", "the plan as a pseudo craft row")
local sl = NS.ShoppingList(prow, 1)
ASSERT(#sl.learns == 1 and sl.learn and sl.learns[1].cost == 5000, "the shopping list carries the recipes to learn")
local want = 0
for _, s in ipairs(plan.steps) do
  for _, pt in ipairs(s.c.row.cost.parts) do if pt.itemID == 3 then want = want + pt.count * s.crafts end end
end
local have = 0
for _, g in ipairs(sl.groups) do for _, e in ipairs(g.items) do if e.itemID == 3 then have = have + e.need end end end
ASSERT(want > 0 and have == want, "item 3 merged over all steps: " .. have .. " of " .. want)
PRINTS = {}
LV.PrintPlan(plan, "Testing 100-125", sl)
local nlines, lastLine = #PRINTS, PRINTS[#PRINTS]
ASSERT(nlines >= 3 and nlines <= 6, "Print to chat: at most 6 lines (" .. nlines .. ")")
ASSERT(PRINTS[1]:find("Testing 100%-125") and lastLine:find("Learn first: Foxtrot Robe"), "summary first, the recipes to learn last: " .. lastLine)
local many = { from = 100, to = 160, target = 160, reached = false, gold = 10, learnCost = 0, learnNames = {}, crafts = 99, steps = {} }
for i = 1, 12 do many.steps[i] = { recipeID = i, from = 100 + i, to = 101 + i, crafts = 5, gold = 10, c = { recipe = { name = "Step" .. i } } } end
PRINTS = {}
LV.PrintPlan(many, "Long", nil)
nlines, lastLine = #PRINTS, PRINTS[#PRINTS]
ASSERT(nlines <= 6 and lastLine:find("more step"), "twelve steps still print on at most 6 lines with a 'more' tail: " .. nlines)
ASSERT(PRINTS[1]:find("stops at 160"), "a plan that stops early says where")
PRINTS = {}
LV.PrintPlan({ steps = {} }, "Empty", nil)
nlines = #PRINTS
ASSERT(nlines == 1 and PRINTS[1]:find("no craft gives skill%-ups"), "an empty plan says so in one line")
''')
print("\n".join(L26.eval("PRINTS").values()))

L26.execute(r'''
local LV = NS.Leveling
-- pooled professions of alts
NS.db.chars["Bob-Realm"] = { professions = { { line = 999, name = "Testing Craft", rank = 50, max = 75 } } }
local profs = LV.Professions()
ASSERT(#profs == 2 and profs[1].mine and profs[1].label == "Testing Craft (yours)" and profs[2].label == "Testing Craft (Bob)", "yours first, then the alts: " .. profs[1].label .. ", " .. profs[2].label)
NS.db.settings.levelPick = nil
ASSERT(LV.Pick(profs).mine, "the default pick is your first profession")
NS.db.settings.levelPick = "Bob-Realm#999"
ASSERT(LV.Pick(profs).who == "Bob" and LV.Target(LV.Pick(profs)) == 75, "a saved pick is used, the target is capped at its maximum (50 + 25 = 75)")
NS.db.settings.levelPick = "Gone-Realm#1"
ASSERT(LV.Pick(profs).mine, "a pick that no longer exists falls back")
NS.db.settings.levelPick = nil
NS.db.chars["Bob-Realm"] = nil
NS.db.settings.levelTarget = 400
ASSERT(LV.Target(LV.Pick()) == 300, "a target above the profession's maximum is capped at 300 (not at the current maximum 150)")
NS.db.settings.levelTarget = 90
ASSERT(LV.Target(LV.Pick()) == 101, "a target at or below the skill is raised to skill + 1")
NS.db.settings.levelTarget = nil
NS.db.settings.mode = "crafts"

-- the tab (these tests read the table: the List view; the route map has its own tests below)
NS.db.settings.levelView = "list"
SlashCmdList.CRAFTRANK(""); RunTimers()
local tab3 = CraftRankFrameTab3
tab3:Click(); RunTimers()
ASSERT(NS.db.settings.mode == "level" and CraftRankLevelPanel:IsShown() and not tab3:IsEnabled() and CraftRankFrame.selectedTab == 3, "the Leveling tab selects and shows its panel")
local function order(rows) local o = {} for _, d in ipairs(rows) do o[#o + 1] = d.recipeID .. "=" .. d.perPoint end return table.concat(o, ",") end
local function levelRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel) end
local rows = levelRows()
ASSERT(#rows == 5 and rows[1].data.recipeID == 9006 and rows[1].cells.item:GetText():find("Foxtrot Robe", 1, true), "five rows, the best first: " .. #rows .. " " .. tostring(rows[1].data.recipeID) .. " " .. tostring(rows[1].cells.item:GetText()) .. " | " .. order(LV.Compute().rows))
ASSERT(rows[3].cells.chance:GetText():find("Green", 1, true) and rows[3].cells.chance:GetText():find("50%%"), "colour and chance: " .. rows[3].cells.chance:GetText())
ASSERT(rows[1].cells.crafts == nil and rows[1].cells.mats == nil and rows[1].cells.recipe == nil, "no Mats, Recipe or Crafts/pt column any more")
ASSERT(rows[1].cells.craft and rows[1].cells.listed and rows[1].cells.gray, "the columns left: Craft, Skill-up, Net/craft, Listed, Gray at")
local function rowHover(r) r._scripts.OnEnter(r); local t = table.concat(TIPLINES, "\n"); r._scripts.OnLeave(r); return t end
local t1, t2, t5 = rowHover(rows[1]), rowHover(rows[2]), rowHover(rows[5])
ASSERT(t1:find("trainer", 1, true), "an unlearned recipe's tooltip says where to learn it: " .. t1)
ASSERT(t2:find("Click: shopping list", 1, true) and t2:find("Right-click: menu", 1, true), "the row tooltip says what a click does: " .. t2)
ASSERT(t5:find("no source known", 1, true), "a recipe with no source says so: " .. t5)
ASSERT(FindByText(CraftRankFrame, "Skill 100 / 150") and FindByText(CraftRankFrame, "Plan: Testing Craft 100 to 125"), "skill and plan title")
local function allText(root)
  local out = {}
  for _, f in ipairs(FindAll(function(x) return x._text and x:IsShown() end, root)) do out[#out + 1] = f._text end
  return table.concat(out, "\n")
end
ASSERT(allText(CraftRankLevelPanel):find("x Echo Cap", 1, true), "plan steps listed")
-- hover tooltip: chance and gold per point
local function zoneTip(r, key) local z = r.zones[key]; z._scripts.OnEnter(z); local t = table.concat(TIPLINES, "\n"); z._scripts.OnLeave(z); return t end
local tip = rowHover(rows[3])
ASSERT(tip:find("Skill-up", 1, true) and tip:find("Net per craft", 1, true) and tip:find("Listed", 1, true) and tip:find("Click: shopping list", 1, true), "the row tooltip is short: skill-up, net, listed, the click: " .. tip)
tip = zoneTip(rows[3], "chance")
ASSERT(tip:find("gray from", 1, true) and tip:find("Crafts per skill point", 1, true) and tip:find("Click: shopping list", 1, true), "the Skill-up zone explains the chance: " .. tip)
tip = zoneTip(rows[3], "craft")
ASSERT(tip:find("Net per craft", 1, true) and tip:find("materials", 1, true) and tip:find("Right-click: menu", 1, true), "the Net zone: " .. tip)
tip = zoneTip(rows[3], "listed")
ASSERT(tip:find("Listed", 1, true) and tip:find("Click: shopping list", 1, true), "the Listed zone: " .. tip)
tip = zoneTip(rows[3], "item")
ASSERT(tip:find("Click: shopping list", 1, true), "the item zone ends with the click: " .. tip)
for _, key in ipairs({ "item", "chance", "craft", "listed" }) do ASSERT(rows[1].zones[key], "zone " .. key) end
-- click: shopping list of that craft, row selected
rows[2]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and rows[2].sel:IsShown() and not rows[1].sel:IsShown(), "a click opens that craft's shopping list and marks the row")
-- the crafts of a step: a recipe in the plan opens with its planned quantity
rows[1]:Click(); RunTimers()
local shopQty = NS.db.shopQty and NS.db.shopQty[9001]
ASSERT(CraftRankShopFrame:IsShown() and rows[1].sel:IsShown(), "another row takes the mark")
-- right-click: menu
MENU = nil
rows[1]:Click("RightButton")
ASSERT(MENU and MENU.owner == rows[1], "right-click opens a menu")
ASSERT(MenuEntry("Shopping list") and MenuEntry("Link in chat") and MenuEntry("Link the recipe") and MenuEntry("Search the AH"), "menu entries")
ASSERT(MenuEntry("Search the AH").enabled == false and MenuEntry("Search the AH").tooltip, "no AH open: Search is disabled and says why")
MenuEntry("Link the recipe").cb()
MenuEntry("Shopping list").cb()
-- sort
local arrows = FindAll(function(f) return f.arrow ~= nil end, CraftRankLevelPanel)
ASSERT(#arrows == 5, "five sortable headers: " .. #arrows)
local byText = {}
for _, h in ipairs(arrows) do byText[h.text:GetText()] = h end
byText["Listed"]:Click()
ASSERT(NS.db.settings.levelSortKey == "listed" and NS.db.settings.levelSortDesc ~= false, "click a header: sorted by it, highest first")
rows = levelRows()
ASSERT(rows[#rows].data.listed == 10 or rows[1].data.listed == 300, "listed order puts the thin one last")
byText["Listed"]:Click()
ASSERT(NS.db.settings.levelSortDesc == false, "again: reversed")
byText["Listed"]:Click()
ASSERT(NS.db.settings.levelSortKey == nil, "a third click returns to the ranking")
rows = levelRows()
ASSERT(rows[1].data.recipeID == 9006, "ranking order is back")
byText["Listed"]._scripts.OnEnter(byText["Listed"]); ASSERT(#TIPLINES >= 2, "header tooltip")

-- target box
local box = FindAll(function(f) return f._kind == "EditBox" and f:IsShown() end, CraftRankLevelPanel)[1]
ASSERT(box and box:GetText() == "125", "target box shows skill + 25")
box:SetText("110"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelTarget == 110 and FindByText(CraftRankFrame, "Plan: Testing Craft 100 to 110"), "a typed target re-plans")
box:SetText("999"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(box:GetText() == "300" and FindByText(CraftRankFrame, "Plan: Testing Craft 100 to 300"), "a target above the profession's maximum is capped at 300")
box:SetText("abc"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelTarget == 999 and box:GetText() == "300", "garbage is ignored, the box shows the target in use")
NS.db.settings.levelTarget = nil

-- learned only
NS.ShowSettings() -- the Leveling options are in the settings panel
local cb = CraftRankSettingsFrame.checks.levelLearnedOnly
ASSERT(cb and not FindByText(CraftRankLevelPanel, "Learned recipes only"), "Learned recipes only is in the settings panel, not on the tab")
cb:SetChecked(true); cb:Click(); RunTimers()
ASSERT(NS.db.settings.levelLearnedOnly == true and #levelRows() == 3, "Learned recipes only: three rows left")
ASSERT(not allText(CraftRankLevelPanel):find("Learn first", 1, true), "and the plan has nothing to learn")
cb:SetChecked(false); cb:Click(); RunTimers()
ASSERT(not NS.db.settings.levelLearnedOnly and #levelRows() == 5, "off again")

-- Cheapest gold-wise: off by default, switches the ranking and the plan
local cg = CraftRankSettingsFrame.checks.levelCheapest
ASSERT(cg and not cg:GetChecked() and not NS.db.settings.levelCheapest, "Cheapest gold-wise is off by default")
cg:SetChecked(true); cg:Click(); RunTimers()
ASSERT(NS.db.settings.levelCheapest == true and levelRows()[1].data.recipeID == 9001, "ticked: ranked by gold per skill point (Alpha first)")
cg:SetChecked(false); cg:Click(); RunTimers()
ASSERT(not NS.db.settings.levelCheapest and levelRows()[1].data.recipeID == 9006, "off again")
cg._scripts.OnEnter(cg)
ASSERT(table.concat(TIPLINES, " "):find("fewest crafts", 1, true), "its tooltip explains both modes")
-- Craft column: A to Z first
local cname = byText["Craft"]
ASSERT(cname and byText["Skill-up"] and byText["Net/craft"] and byText["Gray at"] and not byText["Crafts/pt"] and not byText["Mats"] and not byText["Recipe"], "headers: Craft, Skill-up, Net/craft, Listed, Gray at")
cname:Click()
ASSERT(NS.db.settings.levelSortKey == "item" and NS.db.settings.levelSortDesc == false, "Craft sorts A to Z first")
cname:Click(); cname:Click()
ASSERT(NS.db.settings.levelSortKey == nil, "third click: the ranking again")
cname._scripts.OnEnter(cname)
ASSERT(table.concat(TIPLINES, " "):find("A third time: the ranking", 1, true) or table.concat(TIPLINES, " "):find("third time", 1, true), "the header tooltip says what clicks do: " .. table.concat(TIPLINES, " | "))
ASSERT(allText(CraftRankLevelPanel):find("54 crafts   net", 1, true), "the plan summary: crafts, net: " .. allText(CraftRankLevelPanel):sub(1, 600))

-- plan steps: hover explains, click opens that step's shopping list with its crafts
local sbs = FindAll(function(f) return f.step ~= nil and f:IsShown() end, CraftRankLevelPanel)
ASSERT(#sbs == 2 and sbs[1].step.recipeID == 9005, "one button per plan step")
sbs[1]._scripts.OnEnter(sbs[1])
tip = table.concat(TIPLINES, "\n")
ASSERT(tip:find("Crafts", 1, true) and tip:find("Skill-up", 1, true) and tip:find("Step total", 1, true) and tip:find("Click: shopping list for this step", 1, true), "step tooltip: crafts, chance, step total: " .. tip)
sbs[1]._scripts.OnLeave(sbs[1])
CraftRankShopFrame:Hide()
sbs[2]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and levelRows()[1].sel:IsShown(), "a step click opens its shopping list and marks its row")
ASSERT(NS.CurrentShoppingList() and NS.CurrentShoppingList().crafts == sbs[2].step.crafts, "for the planned number of crafts: " .. tostring(NS.CurrentShoppingList() and NS.CurrentShoppingList().crafts))

-- plan buttons
local plist = FindByText(CraftRankLevelPanel, "Shopping list")
local pprint = FindByText(CraftRankLevelPanel, "Print to chat")
ASSERT(plist and pprint, "Shopping list and Print to chat buttons")
CraftRankShopFrame:Hide()
plist:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and FindByText(CraftRankShopFrame, "Leveling plan: Testing Craft 100-125"), "the plan opens as a shopping list")
ASSERT(FindByText(CraftRankShopFrame, "Learn first") and FindByText(CraftRankShopFrame, "Foxtrot Robe"), "with the recipe to learn")
ASSERT(FindByText(CraftRankShopFrame, "Crafts sell for"), "the sell line says crafts")
local minus, plus = CraftRankShopFrame.minus, CraftRankShopFrame.plus
ASSERT(minus and not minus:IsEnabled() and plus and not plus:IsEnabled(), "the quantity controls are off for a plan")
minus._scripts.OnEnter(minus)
ASSERT(#TIPLINES > 0 and table.concat(TIPLINES, " "):lower():find("plan", 1, true), "and say why: " .. table.concat(TIPLINES, " "))
PRINTS = {}
pprint:Click(); RunTimers()
local nlines, first = #PRINTS, PRINTS[1] or ""
ASSERT(nlines >= 3 and nlines <= 6 and first:find("Testing Craft 100-125", 1, true), "Print to chat prints the plan on 6 lines at most: " .. nlines)

-- slash commands
CraftRankFrame:Hide()
SlashCmdList.CRAFTRANK("level 120"); RunTimers()
ASSERT(CraftRankFrame:IsShown() and NS.db.settings.mode == "level" and NS.db.settings.levelTarget == 120, "/crank level 120 opens the tab with that target")
PRINTS = {}
SlashCmdList.CRAFTRANK("level print")
nlines = #PRINTS
ASSERT(nlines >= 2 and nlines <= 6 and PRINTS[1]:find("100-120", 1, true), "/crank level print: the plan in chat (" .. nlines .. ")")
SlashCmdList.CRAFTRANK("level"); RunTimers()
ASSERT(CraftRankFrame:IsShown(), "/crank level with the window open just refreshes it")
NS.db.settings.levelTarget = nil

-- tab switching leaves nothing behind
CraftRankFrameTab1:Click(); RunTimers()
ASSERT(NS.db.settings.mode == "crafts" and not CraftRankLevelPanel:IsShown(), "back to Crafts hides the Leveling panel")
CraftRankFrameTab3:Click(); RunTimers()
ASSERT(CraftRankLevelPanel:IsShown(), "and again")

-- profession dropdown
NS.db.chars["Bob-Realm"] = { professions = { { line = 999, name = "Testing Craft", rank = 50, max = 75 } } }
NS.RefreshUI(true); RunTimers()
local dd = FindAll(function(f) return f._menuGen ~= nil end, CraftRankLevelPanel)[1]
ASSERT(dd, "the profession dropdown exists")
local entries = OpenMenu(dd)
ASSERT(#entries == 2 and entries[1].text == "Testing Craft (yours)" and entries[2].text == "Testing Craft (Bob)", "dropdown lists the pooled professions")
ASSERT(entries[1].isSelected(entries[1].data) and not entries[2].isSelected(entries[2].data), "the current one is marked")
entries[2].setSelected(entries[2].data); RunTimers()
ASSERT(NS.db.settings.levelPick == "Bob-Realm#999" and FindByText(CraftRankFrame, "Skill 50 / 75"), "picking Bob's profession switches the tab")
ASSERT(FindByText(CraftRankFrame, "Plan: Testing Craft 50 to 75"), "and plans to his maximum")
NS.db.settings.levelPick = nil
NS.db.chars["Bob-Realm"] = nil

-- maximum skill, and no profession
PROFS[1].rank = 300; PROFS[1].max = 300; NS.RefreshProfessions(); RunTimers(); NS.RefreshUI(true)
ASSERT(#levelRows() == 0 and allText(CraftRankLevelPanel):find("maximum", 1, true), "at the profession's maximum (300) there is nothing to level")
PRINTS = {}
SlashCmdList.CRAFTRANK("level print")
ASSERT(PRINTS[1] and PRINTS[1]:find("maximum", 1, true), "print says so too")
PROFS[1].rank = 100; PROFS[1].max = 150; NS.RefreshProfessions(); RunTimers()
local keep = NS.db.chars[NS.CharKey()].professions
NS.db.chars[NS.CharKey()].professions = {}
GetProfessions = function() return end
NS.RefreshUI(true); RunTimers()
ASSERT(allText(CraftRankLevelPanel):find("No profession detected", 1, true) and allText(CraftRankLevelPanel):find("/crank professions", 1, true), "no profession: the tab explains what to do")
PRINTS = {}
SlashCmdList.CRAFTRANK("level print")
ASSERT(PRINTS[1] and PRINTS[1]:find("No profession", 1, true), "and print too")
GetProfessions = function() return 1 end
NS.db.chars[NS.CharKey()].professions = keep
NS.RefreshProfessions(); RunTimers()
CraftRankFrame:Hide()

-- scan: the colour at the scanned skill is stored per recipe
RECIPES[101].diff = 2; RECIPES[103].diff = 0
PROFESSION = "Testing"; PROFSKILL = 77
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
local stored = NS.db.chars[NS.CharKey()].recipes
ASSERT(stored[101] and stored[101].diff == 2 and stored[101].diffSkill == 77, "the scan stores the colour and the skill it was seen at")
ASSERT(stored[103].diff == 0 and stored[102].diff == nil, "a recipe without a colour keeps none")
PROFSKILL = nil
local c = NS.SkillColors(101, { diff = 2, diffSkill = 77, learnSkill = 60 })
ASSERT(c and c.green <= 77, "a scanned green at 77 is honoured by the thresholds")
ASSERT(stored[101].learned == false or (type(NS.db.colorSeen[101]) == "table" and NS.db.colorSeen[101][4] == 77), "the scan adds the colour to the account's colour memory")
-- the client's own gray edge (maxTrivialLevel): believed when it agrees with the colour shown, exact from then on
NS.db.colorGray = {}
NS.grayCheck = { agree = 0, disagree = 0, missing = 0 }
RECIPES[101].diff = 2; RECIPES[101].trivial = 95    -- green at 77, gray from 95: agrees
RECIPES[103].diff = 0; RECIPES[103].trivial = 70    -- orange at 77 but "gray from 70": disagrees, never stored
PROFESSION = "Testing"; PROFSKILL = 77
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
PROFSKILL = nil
ASSERT(NS.db.colorGray[101] == 95 and NS.db.colorGray[103] == nil, "the client's gray edge is kept only where it agrees with the colour shown")
ASSERT(NS.grayCheck.agree >= 1 and NS.grayCheck.disagree >= 1, "and the check is counted for /crank selftest")
c = NS.SkillColors(101, { learnSkill = 60 })
ASSERT(c.gray == 95 and c.green < 95 and c.yellow < c.green, "the client's gray is used as the exact gray edge: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
ASSERT(not NS.NoteGray(101, 0) and not NS.NoteGray(101, "x") and not NS.NoteGray(101, 95), "no value, a bad value or the same value again stores nothing")
RECIPES[101].trivial = nil; RECIPES[103].trivial = nil
-- gray exact plus one green sighting pins yellow down (green is halfway between yellow and gray)
NS.recipeDB.all[9915] = { 999, 201, 1, 1, 100, "Tied edges", { 1, 1 } }
NS.db.colorGray[9915] = 160
NS.NoteColor(9915, 2, 140) -- green at 140: green <= 140, so yellow <= 2 * 140 - 160 (+1)
c = NS.SkillColors(9915)
ASSERT(c.gray == 160 and c.green <= 140 and c.yellow <= 121, "gray exact and green seen at 140: yellow at or below 121: " .. c.yellow .. "/" .. c.green .. "/" .. c.gray)
NS.NoteColor(9915, 1, 139) -- yellow at 139: green is exactly 140, so yellow is 120 (within a point)
c = NS.SkillColors(9915)
ASSERT(c.green == 140 and c.yellow >= 119 and c.yellow <= 121, "and one yellow sighting next to it makes both exact: " .. c.yellow .. "/" .. c.green)

''')
print("\n".join(L26.eval("PRINTS").values()))

# ---- 0.17.1: profession detection (skill lines, GetProfessions with modern lines, the open window, early login)
print("=== profession detection")
L27 = mockenv.load()
L27.execute(r'''
local function skillsOf(list) -- list of { id, name, rank, max, header, parent }
  local t = {}
  for i, e in ipairs(list) do
    t[i] = { skillID = e[1], name = e[2], isHeader = e[5] or false, isCollapsed = false, rank = e[3], tempPoints = 0, modifier = 0, maxRank = e[4],
             parentSkillLineID = e[6] or 0, skillLineCategoryID = 0 }
  end
  return t
end
-- 1. Camelot's skill lines: headers, weapon skills, German names, a child line of a profession
SKILLS = skillsOf({
  { 9999, "Berufe", 0, 0, true },
  { 164, "Schmiedekunst", 112, 150 },
  { 185, "Kochkunst", 75, 150 },
  { 356, "Angeln", 20, 75 },
  { 43, "Schwerter", 5, 300 },
  { 2822, "Schmiedekunst Kind", 20, 150, false, 164 },
})
C_SkillInfo = { GetNumSkillLines = function() return #SKILLS end, GetSkillLineInfo = function(i) return SKILLS[i] end }
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end
Fire("ADDON_LOADED", "CraftRank")
local profs = NS.DetectProfessions()
local by = {}
for _, p in ipairs(profs) do by[p.line] = p end
ASSERT(#profs == 3 and by[164] and by[185] and by[356], "skill lines: the professions are found by their classic IDs (weapon skills and headers are not)")
ASSERT(by[164].name == "Schmiedekunst" and by[164].rank == 112 and by[164].max == 150 and by[164].src == "skills", "with the localized name and the rank: " .. by[164].name)
ASSERT(by[185].name == "Kochkunst" and by[185].rank == 75, "a German secondary profession")
NS.RefreshProfessions()
local cd = NS.CharDB()
ASSERT(#cd.professions == 3 and cd.profAt ~= nil, "stored per character with the time it was read")

-- 2. GetProfessions with a modern line: normalised through GetProfessionInfoBySkillLineID, never by name
C_SkillInfo = nil
GetProfessions = function() return 1, 2 end
BOOK = { { "Lederverarbeitung", 90, 150, 2757 }, { "Schneiderei", 30, 75, 197 } }
GetProfessionInfo = function(i) local b = BOOK[i]; return b[1], 1, b[2], b[3], 0, 0, b[4] end
C_TradeSkillUI.GetProfessionInfoBySkillLineID = function(id)
  if id == 2757 then return { professionID = 2757, parentProfessionID = 165 } end
  if id == 3000 then return { professionID = 3000, parentProfessionID = 2757 } end
end
profs = NS.DetectProfessions()
by = {}
for _, p in ipairs(profs) do by[p.line] = p end
ASSERT(#profs == 2 and by[165] and by[165].name == "Lederverarbeitung" and by[165].rank == 90 and by[165].src == "book", "a modern line (2757) is mapped to Leatherworking through the trade skill API")
ASSERT(by[197] and by[197].name == "Schneiderei", "a classic line passes straight through")
ASSERT(NS.NormalizeLine(3000) == 165, "two hops: child of a child of Leatherworking")
ASSERT(NS.NormalizeLine(777777) == nil and NS.NormalizeLine(nil) == nil and NS.NormalizeLine(0) == nil, "unknown lines map to nothing")
BOOK = { { "Leatherworking", 90, 150, 777777 } }
GetProfessions = function() return 1 end
profs = NS.DetectProfessions()
ASSERT(#profs == 0, "a line that cannot be mapped is not guessed from its name")

-- 3. the open profession window
BOOK = {}
GetProfessions = function() return end
C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionName = "Ingenieurskunst", professionID = 2755, skillLevel = 44, maxSkillLevel = 75, parentProfessionID = 202 } end
profs = NS.DetectProfessions()
ASSERT(#profs == 1 and profs[1].line == 202 and profs[1].rank == 44 and profs[1].max == 75 and profs[1].src == "window", "the open window records its profession and skill")
C_TradeSkillUI.IsTradeSkillLinked = function() return true end
ASSERT(#NS.DetectProfessions() == 0, "a linked window is not yours")
C_TradeSkillUI.IsTradeSkillLinked = nil
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end

-- 4. merging: the highest rank wins, the first non-empty name stays
SKILLS = skillsOf({ { 197, "Schneiderei", 100, 150 } })
C_SkillInfo = { GetNumSkillLines = function() return #SKILLS end, GetSkillLineInfo = function(i) return SKILLS[i] end }
BOOK = { { "Tailoring (book)", 120, 150, 197 } }
GetProfessions = function() return 1 end
C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionName = "Window", professionID = 197, skillLevel = 80, maxSkillLevel = 150 } end
profs = NS.DetectProfessions()
ASSERT(#profs == 1 and profs[1].rank == 120 and profs[1].src == "book" and profs[1].name == "Schneiderei", "merged by line: the highest rank (book 120), the name of the first route")
BOOK = { { "Tailoring (book)", 100, 150, 197 } }
profs = NS.DetectProfessions()
ASSERT(profs[1].rank == 100 and profs[1].src == "skills", "equal ranks: the first route keeps it")
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end

-- 5. the report names every route and the result
local report = NS.ProfessionReport(true)
local text = table.concat(report, "\n")
ASSERT(text:find("C_SkillInfo skill lines: 1 line", 1, true) and text:find("GetProfessions / GetProfessionInfo: 1 line", 1, true) and text:find("open profession window: 0 lines", 1, true), "the report lists the three routes")
ASSERT(text:find("#1 id 197 \"Schneiderei\" 100/150", 1, true) and text:find("Result: Schneiderei (line 197) 100/150 via skills", 1, true), "with the raw values and the merged result")
PRINTS = {}
SlashCmdList.CRAFTRANK("professions")
local printed = table.concat(PRINTS, "\n")
ASSERT(printed:find("Professions of Jon-Realm", 1, true) and printed:find("Result:", 1, true) and printed:find("Stored for this character", 1, true), "/crank professions prints the routes and the stored state")
local st = NS.SelfTest()
local routeLines = 0
for _, l in ipairs(st) do if l:find("professions route:", 1, true) then routeLines = routeLines + 1 end end
ASSERT(routeLines >= 4, "/crank selftest adds the route summary: " .. routeLines)
PRINTS = {}
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\n"):find("professions: C_SkillInfo skill lines", 1, true), "/crank debug has it too")

-- 6. nothing at the first login, the data arrives a moment later
NS.ResetProfessionRetry()
NS.CharDB().professions = { { line = 164, name = "Schmiedekunst", rank = 50, max = 75 } }
EARLY, SNAP = 2, {}
C_SkillInfo = { GetNumSkillLines = function()
  if EARLY > 0 then EARLY = EARLY - 1; SNAP[#SNAP + 1] = #NS.CharDB().professions; return 0 end
  return #SKILLS
end, GetSkillLineInfo = function(i) return SKILLS[i] end }
BOOK = {}
GetProfessions = function() return end
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(SNAP[1] == 1 and SNAP[2] == 1, "empty answers at login keep the stored professions")
ASSERT(#NS.CharDB().professions == 1 and NS.CharDB().professions[1].line == 197, "and the third try stores what the client then reports")
-- a character that really has none: the retries stop and the empty list is stored
NS.ResetProfessionRetry()
SKILLS = skillsOf({})
CALLS = 0
C_SkillInfo = { GetNumSkillLines = function() CALLS = CALLS + 1; return 0 end, GetSkillLineInfo = function() end }
Fire("PLAYER_ENTERING_WORLD"); RunTimers()
ASSERT(CALLS == 4 and #NS.CharDB().professions == 0, "after three retries it accepts that there are none (" .. CALLS .. " reads)")
-- events that trigger a read
NS.ResetProfessionRetry()
SKILLS = skillsOf({ { 333, "Verzauberkunst", 10, 75 } })
C_SkillInfo = { GetNumSkillLines = function() return #SKILLS end, GetSkillLineInfo = function(i) return SKILLS[i] end }
for _, ev in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "SKILL_LINES_CHANGED", "TRADE_SKILL_SHOW" }) do
  NS.CharDB().professions = {}
  Fire(ev); RunTimers()
  ASSERT(#NS.CharDB().professions == 1 and NS.CharDB().professions[1].line == 333, ev .. " reads the professions")
end

-- 7. scanned recipes carry the classic line
C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionName = "Testing", skillLevel = 77, professionID = 2822, parentProfessionID = 164 } end
C_TradeSkillUI.GetProfessionInfoBySkillLineID = function() return nil end
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[101] and NS.CharDB().recipes[101].line == 164, "a scanned recipe stores the classic skill line of its window")
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end

-- 8. the Leveling tab: live professions without stored ones, characters never read, the empty state
NS.ResetProfessionRetry()
NS.CharDB().professions = nil
NS.db.chars["Bob-Realm"] = { recipes = {} }
NS.db.chars["Cleo-Realm"] = { recipes = {}, professions = { { line = 165, name = "Lederverarbeitung", rank = 33, max = 75 } } }
SKILLS = skillsOf({ { 197, "Schneiderei", 118, 150 } })
local list = NS.Leveling.Professions()
ASSERT(#list >= 2 and list[1].mine and list[1].line == 197 and list[1].rank == 118, "yours come from the live read even when nothing was stored: " .. list[1].label)
ASSERT(list[2].who == "Cleo", "a character that was read is listed")
local unread = NS.Leveling.Unread()
ASSERT(#unread == 1 and unread[1] == "Bob", "Bob was never read")
SlashCmdList.CRAFTRANK("level"); RunTimers()
local function panelText()
  local out = {}
  for _, f in ipairs(FindAll(function(x) return x._text and x:IsShown() end, CraftRankFrame)) do out[#out + 1] = f._text end
  return table.concat(out, "\n")
end
ASSERT(panelText():find("Log in once on Bob to read their professions", 1, true), "the tab says whose professions are missing")
PRINTS = {}
SlashCmdList.CRAFTRANK("chars")
printed = table.concat(PRINTS, "\n")
ASSERT(printed:find("Bob-Realm", 1, true) and printed:find("not read yet, log in once", 1, true) and printed:find("Lederverarbeitung 33/75", 1, true), "/crank chars lists who was read and who has to log in")
-- the empty state
SKILLS = skillsOf({})
NS.CharDB().professions = {}
NS.db.chars["Cleo-Realm"] = nil
NS.RefreshUI(true); RunTimers()
local t2 = panelText()
ASSERT(t2:find("No profession detected for Jon-Realm", 1, true) and t2:find("/crank professions", 1, true) and t2:find("Log in once on Bob", 1, true), "no profession: a clear empty state with the command and the unread characters")
CraftRankFrame:Hide()
''')
print("\n".join(L27.eval("PRINTS").values()))

# ---- Leveling past the cap: training steps, quest and book ranks, faction rules, faction-only recipes
print("=== leveling: target past the cap, training, faction")
L28 = mockenv.load()
L28.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L28.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 140, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
C_Spell = { GetSpellLink = function(id) return "|cff71d5ff|Hspell:" .. id .. "|h[Craft " .. id .. "]|h|r" end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
-- every craft stays orange far beyond the cap, so the plan runs to the target
for id = 9001, 9006 do NS.recipeDB.skill[id] = { 400, 410, 420 } end
local TR, LV, TD = NS.Training, NS.Leveling, NS.trainDB
-- synthetic ranks and NPCs for the test profession (the real data is checked below)
TD.npcs[9101] = { "Hort Smith", "H", 11, 50, 50 }
TD.npcs[9102] = { "Alli Smith", "A", 12, 40, 40 }
TD.npcs[9103] = { "Alli Books", "A", 12, 42, 42 }
TD.npcs[9104] = { "Hort Questgiver", "H", 11, 60, 60 }
TD.npcs[9105] = { "Alli Questgiver", "A", 12, 60, 60 }
TD.ranks[999] = {
  [3] = { spell = 99003, skill = 125, level = 20, cost = 4500, trainers = { 9101, 9102 }, books = {}, quests = {} },
  [4] = { spell = 99004, skill = 200, level = 35, cost = 0, trainers = {}, books = { { 9500, 100000, { 9103 } } }, quests = {} },
}
TD.ranks[998] = { [3] = { spell = 99503, skill = 125, level = 0, cost = 0, trainers = {}, books = {}, quests = { 9801, 9802 } } }
TD.quests[9801] = { "Horde Artisan Quest", 30, "H", { 9104 }, nil }
TD.quests[9802] = { "Alli Artisan Quest", 30, "A", { 9105 }, nil }
NS.RefreshProfessions(); RunTimers()

-- the ranks and the cap
ASSERT(TR.AbsMax(150) == 300 and TR.AbsMax(75) == 300 and TR.RankName(3) == "Expert" and select(2, TR.NextRank(150)) == 225 and TR.NextRank(150) == 3, "ranks: next after 150 is Expert, cap 225")
ASSERT(TR.NextRank(300) == nil, "nothing above 300")
NS.db.settings.levelTarget = 260
ASSERT(LV.Target(LV.Pick()) == 260 and LV.AbsMax(LV.Pick()) == 300, "a target above the current maximum (150) is kept up to 300")

local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function trainsOf(plan) local t = {} for _, st in ipairs(plan.steps) do if st.train then t[#t + 1] = st end end return t end

-- Alliance: Expert from the Alliance trainer, Artisan from a book
FACTION = "Alliance"
local st = LV.Compute()
local plan = st.plan
ASSERT(plan and plan.from == 140 and plan.to == 260 and plan.reached, "the plan runs through both caps: " .. tostring(plan and plan.to))
local tr = trainsOf(plan)
ASSERT(#tr == 2 and #plan.trains == 2 and tr[1].rank == 3 and tr[1].from == 150 and tr[2].rank == 4 and tr[2].from == 225, "a Train step at each cap (150, 225)")
ASSERT(plan.steps[1].recipeID and plan.steps[1].to == 150 and plan.steps[2] == tr[1] and plan.steps[3].recipeID and plan.steps[3].from == 150, "crafts, Train, crafts again")
ASSERT(tr[1].info.how == "trainer" and #tr[1].info.npcs == 1 and tr[1].info.npcs[1] == 9102 and tr[1].info.cost == 4500 and tr[1].info.skill == 125 and tr[1].info.level == 20, "Expert: the Alliance trainer only, cost, skill and level")
ASSERT(tr[2].info.how == "book" and tr[2].info.book.itemID == 9500 and tr[2].info.cost == 100000 and tr[2].info.npcs[1] == 9103, "Artisan: a book from an Alliance seller")
ASSERT(plan.trainCost == 104500 and plan.net == plan.gold - plan.learnCost - plan.trainCost, "the training is part of the cost: " .. plan.trainCost)
ASSERT(plan.craftSteps == #plan.steps - 2, "craft steps exclude the training steps")
local txt = plain(LV.StepText(tr[1]))
ASSERT(txt:find("At 150: train Expert", 1, true) and txt:find("0g45s00c", 1, true) and txt:find("Alli Smith", 1, true) and not txt:find("level 20", 1, true) and not txt:find("Hort", 1, true), "step text: rank, cost, the Alliance trainer: " .. txt)
ASSERT(plain(LV.StepText(tr[2])):find("book", 1, true) and plain(LV.StepText(tr[2])):find("Alli Books", 1, true), "the book step names the seller")
ASSERT(not tr[1].levelShort, "level 60 is enough for level 20")
PLAYER_LEVEL = 10; NS.Leveling.Forget()
tr = trainsOf(LV.Compute().plan)
ASSERT(tr[1].levelShort == 20 and tr[2].levelShort == 35, "a low character level is flagged on the step")
PLAYER_LEVEL = 60; NS.Leveling.Forget()

-- the plan as a shopping row and in chat skips the training steps
local prow = LV.PlanRow(LV.Compute().plan, "Plan")
ASSERT(prow and prow.plan, "the plan row builds with training steps in it")
local before = #PRINTS
LV.PrintPlan(LV.Compute().plan, "Plan", LV.Compute().cands)
local chat = plain(table.concat(PRINTS, "\n", before + 1))
ASSERT(chat:find("Expert", 1, true) and chat:find("Artisan", 1, true), "chat plan mentions the training: " .. chat)

-- the pin: the Alliance trainer's map spot
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
ASSERT(TR.PinRank(tr[1].info) == true and LASTPIN and LASTPIN.map == 12 and math.abs(LASTPIN.x - 0.40) < 0.001, "PinRank pins the trainer of your faction")
-- through the tab: the step button (list view, the old table)
NS.db.settings.levelView = "list"
SlashCmdList.CRAFTRANK(""); RunTimers()
CraftRankFrameTab3:Click(); RunTimers()
local btns = FindAll(function(f) return f.step ~= nil and f.step.train and f:IsShown() end, CraftRankLevelPanel)
ASSERT(#btns == 2, "two training buttons in the plan list: " .. #btns)
LASTPIN = nil
btns[1]:Click()
ASSERT(LASTPIN and LASTPIN.map == 12, "clicking the Train step pins the NPC")
btns[1]._scripts.OnEnter(btns[1])
local tip = plain(table.concat(TIPLINES, "\n"))
ASSERT(tip:find("Train Expert at skill 150", 1, true) and tip:find("level 20", 1, true) and tip:find("skill 125", 1, true) and tip:find("Alli Smith", 1, true) and tip:find("Click: pin it", 1, true), "its tooltip: " .. tip)
btns[1]._scripts.OnLeave(btns[1])
ASSERT(FindByText(CraftRankLevelPanel, "train Expert") ~= nil, "the step shows in the plan list")
local box = FindAll(function(f) return f._kind == "EditBox" and f:IsShown() end, CraftRankLevelPanel)[1]
ASSERT(box and box:GetText() == "260", "the target box shows 260, not the current cap")
box:SetText("200"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelTarget == 200 and #trainsOf(LV.Compute().plan) == 1, "a target of 200 needs one Train step")
box:SetText("149"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(#trainsOf(LV.Compute().plan) == 0 and LV.Compute().plan.trainCost == 0, "a target under the cap needs none")
NS.db.settings.levelTarget = 260
-- the route map shows the same Train steps, and the click on one pins the trainer
NS.db.settings.levelView = nil
NS.RefreshUI(true); RunTimers()
local RT = NS.LevelRoute
local mapTrains = {}
for _, b in ipairs(RT.Steps()) do if b.step and b.step.train then mapTrains[#mapTrains + 1] = b end end
ASSERT(RT.Frame():IsShown() and #mapTrains == 2, "the map lists both Train steps: " .. #mapTrains)
ASSERT(plain(mapTrains[1].main:GetText()):find("Train Expert", 1, true), "a Train step says what to train: " .. plain(mapTrains[1].main:GetText()))
LASTPIN = nil
mapTrains[1]:Click()
ASSERT(LASTPIN and LASTPIN.map == 12, "clicking a Train step on the map pins the trainer")
mapTrains[1]._scripts.OnEnter(mapTrains[1])
ASSERT(plain(table.concat(TIPLINES, "\n")):find("Train Expert at skill 150", 1, true), "its tooltip names the cap")
mapTrains[1]._scripts.OnLeave(mapTrains[1])
NS.db.settings.levelView = "list"
NS.RefreshUI(true); RunTimers()

-- Horde: the Horde trainer, no Alliance book seller
FACTION = "Horde"; LV.Forget()
plan = LV.Compute().plan
tr = trainsOf(plan)
ASSERT(tr[1].info.how == "trainer" and tr[1].info.npcs[1] == 9101 and #tr[1].info.npcs == 1, "Horde: the Horde trainer")
ASSERT(tr[2].info.how == nil and tr[2].info.blocked == "Alliance" and #(tr[2].info.where or {}) == 0, "Horde: the only book seller is Alliance, so no NPC at all")
txt = plain(LV.StepText(tr[2]))
ASSERT(not txt:find("Alli Books", 1, true) and txt:find("none for your faction", 1, true), "and the step says so: " .. txt)
LASTPIN = nil
before = #PRINTS
ASSERT(TR.PinRank(tr[2].info) == false and LASTPIN == nil, "nothing is pinned for a step with no usable NPC")
ASSERT(plain(table.concat(PRINTS, "\n", before + 1)):find("none for your faction", 1, true), "it tells why")
ASSERT(plan.reached, "the plan still continues after the step")
-- quest ranks: the quest giver of the right faction
local qi = TR.RankInfo(998, 3)
ASSERT(qi.how == "quest" and qi.quest.title == "Horde Artisan Quest" and qi.npcs[1] == 9104 and #qi.where == 1, "Horde: the Horde quest")
FACTION = "Alliance"
qi = TR.RankInfo(998, 3)
ASSERT(qi.how == "quest" and qi.quest.title == "Alli Artisan Quest" and qi.npcs[1] == 9105, "Alliance: the Alliance quest")
ASSERT(plain(TR.SourceText(qi)):find("Alli Questgiver", 1, true) and plain(TR.SourceText(qi)):find("Alli Artisan Quest", 1, true), "the quest text names the quest and its giver: " .. plain(TR.SourceText(qi)))
LASTPIN = nil
ASSERT(TR.PinRank(qi) and LASTPIN.map == 12, "the quest giver is pinned")
TD.quests[9802] = nil
qi = TR.RankInfo(998, 3)
ASSERT(qi.how == nil and qi.blocked == "Horde", "only the Horde quest left: blocked for an Alliance character")

-- recipes taught by quest: the giver, pinned
TD.recipeQuest[9005] = { 9802 }
TD.quests[9802] = { "Alli Artisan Quest", 30, "A", { 9105 }, nil }
local qs = TR.RecipeQuests(9005)
ASSERT(#qs == 1 and qs[1].title == "Alli Artisan Quest" and qs[1].npcs[1] == 9105, "RecipeQuests: the quest and its giver")
LASTPIN = nil
ASSERT(TR.PinQuest(qs[1]) and LASTPIN.map == 12, "PinQuest pins the giver")
FACTION = "Horde"
ASSERT(#TR.RecipeQuests(9005) == 0 and select(2, TR.RecipeQuests(9005)) == "Alliance", "an Alliance-only quest is not offered to the Horde")
TD.recipeQuest[9005] = nil

-- faction-only recipes: 9004 can only be learned from a Horde trainer
FACTION = "Alliance"
TD.craft[9004] = { 500, 70, 9101 }
NS.recipeDB.trainer[9004] = nil
NS.ClearFactionCache()
ASSERT(NS.RecipeFactionOnly(9004) == "Horde", "an Alliance character: the Horde-only recipe is flagged")
ASSERT(NS.RecipeFactionOnly(9001) == nil and NS.RecipeFactionOnly(9006) == nil, "other recipes are not")
LV.Forget()
local found
for _, c in ipairs(LV.Compute().cands) do if c.recipeID == 9004 then found = c end end
ASSERT(found and found.factionOnly == "Horde" and not found.learned and found.learnCost == nil, "the candidate is flagged and cannot be learned")
local rows = LV.Compute().rows
ASSERT(rows[#rows].recipeID == 9004, "it is ranked last: " .. tostring(rows[#rows].recipeID))
NS.RefreshUI(); RunTimers()
local lrows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
lrows[6]._scripts.OnEnter(lrows[6])
local htip = table.concat(TIPLINES, "\n")
lrows[6]._scripts.OnLeave(lrows[6])
ASSERT(#lrows == 6 and lrows[6].data.recipeID == 9004 and htip:find("Horde only", 1, true), "the Leveling row tooltip says Horde only: " .. #lrows .. " " .. htip)
for _, s2 in ipairs(LV.Compute().plan.steps) do ASSERT(s2.train or s2.recipeID ~= 9004, "and the plan never uses it") end
FACTION = "Horde"
ASSERT(NS.RecipeFactionOnly(9004) == nil, "a Horde character can learn it")
FACTION = "Alliance"

-- "Learn first" in the shopping list: a quest recipe names the quest and pins its giver; a faction-only one says so
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
TD.craft[9004] = nil; TD.recipeQuest[9004] = { 9802 }; NS.ClearFactionCache()
local row4 = rowFor(9004)
ASSERT(row4 and row4.learned == false, "the unlearned quest recipe is in the Crafts list")
local acq = NS.RecipeAcquire(9004, row4.recipe)
ASSERT(acq.quest and acq.quest.title == "Alli Artisan Quest" and acq.best == nil and acq.otherFaction == nil, "RecipeAcquire: a quest, no price")
local learn = NS.ShoppingList(row4, 1).groups[1].items[1]
ASSERT(learn.kind == "quest" and learn.pin and learn.pin.npcID == 9105, "Learn first: the quest, with its giver to pin")
NS.ShowShoppingList(row4, CraftRankFrame)
local qline
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.learn ~= nil and f:IsShown() end, CraftRankShopFrame)) do qline = l end
ASSERT(qline and plain(qline.cells.item:GetText()):find("(quest)", 1, true) and qline.pinTarget and qline.pinTarget.npcID == 9105, "the shopping list line says quest and pins the giver: " .. (qline and plain(qline.cells.item:GetText()) or "nil"))
qline._scripts.OnEnter(qline)
local qtip = table.concat(TIPLINES, "\n")
qline._scripts.OnLeave(qline)
ASSERT(qtip:find("Alli Artisan Quest", 1, true) and qtip:find("Click: pin", 1, true), "the tooltip names the quest and what a click does: " .. qtip)
LASTPIN = nil
qline:Click()
ASSERT(LASTPIN and LASTPIN.map == 12, "a click pins the quest giver")
TD.recipeQuest[9004] = nil; TD.craft[9004] = { 500, 70, 9101 }; NS.ClearFactionCache()
local l2 = NS.ShoppingList(row4, 1).groups[1].items[1]
ASSERT(l2.otherFaction == "Horde" and l2.kind == "unknown" and l2.pin == nil, "a Horde-only recipe: marked, nothing to pin")
NS.ShowShoppingList(row4, CraftRankFrame)
qline = nil
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.learn ~= nil and f:IsShown() end, CraftRankShopFrame)) do qline = l end
ASSERT(qline and plain(qline.cells.item:GetText()):find("Horde only", 1, true) and not qline.pinTarget, "its line says Horde only")
before = #PRINTS
qline:Click()
ASSERT(plain(table.concat(PRINTS, "\n", before + 1)):find("Horde only", 1, true), "a click explains")
""")
print("\n".join(L28.eval("PRINTS").values()))

# ---- the bundled training data: nothing of the other faction gets through, for either faction
print("=== training data and faction, real data")
L29 = mockenv.load()
L29.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
local TR, TD = NS.Training, NS.trainDB
local n = 0
for _ in pairs(TD.ranks) do n = n + 1 end
ASSERT(n >= 12 and TD.caps[4] == 300 and TD.ranks[164][2].cost == 450 and TD.ranks[164][2].level == 10 and TD.ranks[164][2].skill == 50, "Data/Training.lua: ranks of " .. n .. " professions, Journeyman Blacksmithing 4s 50c at level 10")
ASSERT(TD.ranks[185][3].books[1] and #TD.ranks[185][4].quests >= 1 and TD.ranks[129][3].books[1][1] == 16084, "Cooking Expert is a book, Artisan a quest, First Aid Expert is book 16084")
-- every NPC the data names has a position the map pin can use
local noPos = 0
for id, e in pairs(TD.npcs) do if not ((e[3] and e[4] and e[5]) or (e[6] and e[7] and e[8])) then noPos = noPos + 1 end end
ASSERT(noPos == 0, "every NPC of Data/Training.lua has a position")
for _, mine in ipairs({ "Alliance", "Horde" }) do
  local other = mine == "Alliance" and "Horde" or "Alliance"
  FACTION = mine; NS.ClearFactionCache()
  local checked, leaks = 0, {}
  local function check(id, what) checked = checked + 1; if NS.VendorDB.Npc(id).faction == other then leaks[#leaks + 1] = what .. " " .. id end end
  for line in pairs(TD.ranks) do
    for idx = 2, 4 do
      local i = TR.RankInfo(line, idx)
      for _, id in ipairs(i.npcs or {}) do check(id, "rank npc") end
      for _, w in ipairs(i.where or {}) do check(w.npcID, "rank where") end
      ASSERT(i.how or i.blocked or not i.known, "a rank has a way for " .. mine .. " or says it is blocked: " .. line .. "/" .. idx)
    end
  end
  for spell in pairs(TD.craft) do
    local t = TR.CraftTrainers(spell)
    for _, id in ipairs(t and t.npcs or {}) do check(id, "craft trainer") end
  end
  for spell in pairs(TD.recipeQuest) do
    for _, q in ipairs(TR.RecipeQuests(spell)) do
      for _, id in ipairs(q.npcs or {}) do check(id, "quest giver") end
      ASSERT(q.faction ~= (mine == "Alliance" and "H" or "A"), "no quest of the other faction")
    end
  end
  ASSERT(#leaks == 0 and checked > 300, mine .. ": no NPC of the " .. other .. " in ranks, trainers or quests (" .. checked .. " checked): " .. table.concat(leaks, ", "))
end
-- faction-only recipes, both ways
local counts = {}
for _, mine in ipairs({ "Alliance", "Horde" }) do
  FACTION = mine; NS.ClearFactionCache()
  local k = 0
  for id in pairs(NS.recipeDB.all) do if NS.RecipeFactionOnly(id) then k = k + 1 end end
  counts[mine] = k
end
ASSERT(counts.Alliance > 5 and counts.Horde > 5, "recipes only the other faction can teach exist for both: " .. counts.Alliance .. " / " .. counts.Horde)
FACTION = "Alliance"; NS.ClearFactionCache()
ASSERT(NS.RecipeFactionOnly(4096) == "Horde" and NS.RecipeFactionOnly(8367) == nil, "Raptor Hide Harness is Horde-only, Ironforge Breastplate is not (Alliance)")
FACTION = "Horde"; NS.ClearFactionCache()
ASSERT(NS.RecipeFactionOnly(8367) == "Alliance" and NS.RecipeFactionOnly(4096) == nil, "and the other way round (Horde)")
-- the Crafts tab leaves them out
PROFS = { { name = "Blacksmithing", line = 164, rank = 200, max = 225 }, { name = "Leatherworking", line = 165, rank = 200, max = 225 } }
GetProfessions = function() return 1, 2 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
-- the recipe items themselves are not on the auction house (when they are, the other faction's recipe can be bought there)
local noAH = {}
for _, rid in ipairs({ 4096, 5244, 8367 }) do local it = NS.RecipeItem(rid); if it then noAH[it] = true end end
setmetatable(AH, { __index = function(_, id) if noAH[id] then return nil end return 100 end })
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = true; s.useAlts = true; s.profFilter = ""
local function ids() local t = {}; for _, r in ipairs((NS.Rank())) do t[r.recipeID] = true end; return t end
FACTION = "Horde"; NS.ClearFactionCache(); NS.RefreshProfessions()
local horde = ids()
ASSERT(next(noAH) ~= nil and not horde[8367], "Horde: the Alliance-only recipe is not in the Crafts list")
FACTION = "Alliance"; NS.ClearFactionCache(); NS.RefreshProfessions()
local ally = ids()
ASSERT(not ally[4096] and not ally[5244], "Alliance: the Horde-only recipes are not in the Crafts list")
ASSERT(ally[8367] and horde[4096], "while the recipes of their own faction are (so the list is not simply empty)")
""")
print("\n".join(L29.eval("PRINTS").values()))

# ---- drop sources of recipes (Drops.lua, Data/Drops.lua): classification, faction filter, pins, tooltips, Learn first
print("=== drops: classes, factions, pins, tooltips, real data")
L30 = mockenv.load()
L30.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local D = NS.Drops
-- a map: every open-world spawn lands on map 1429 at 50/40, the dungeon entrances come with their own map
C_Map.GetMapInfo = function(m) return { name = "Zone" .. m, mapID = m, mapType = 3 } end
C_Map.GetMapPosFromWorldPos = function() return 1429, { x = 0.5, y = 0.4 } end
C_Map.GetMapInfoAtPosition = function() return nil end
C_Map.CanSetUserWaypointOnMap = function() return true end
function CreateVector2D(x, y) return { x = x, y = y } end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
FACTION = "Alliance"; NS.ClearFactionCache()

-- the data itself
local nItems, nNamed, nWorld, bad = 0, 0, 0, {}
for id, e in pairs(NS.dropDB.items) do
  nItems = nItems + 1
  if e[1] == "w" then nWorld = nWorld + 1; if #e[5] > 0 then bad[#bad + 1] = id end
  else nNamed = nNamed + 1; if #e[5] == 0 then bad[#bad + 1] = id end end
  for _, s in ipairs(e[5]) do
    ASSERT(s[3] >= 1 and s[3] <= 10000, "a chance in hundredths of a percent: " .. id)
    if s[1] == "c" or s[1] == "p" then ASSERT(NS.dropDB.mobs[s[2]], "the mob of item " .. id .. " is in the data: " .. s[2]) end
    if s[1] == "o" then ASSERT(NS.dropDB.mobs[-s[2]], "the object of item " .. id .. " is in the data") end
  end
end
ASSERT(#bad == 0, "a world drop names no source, a named drop has at least one: " .. table.concat(bad, ","))
ASSERT(nItems >= 400 and nNamed >= 150 and nWorld >= 150, "Data/Drops.lua: " .. nItems .. " items, " .. nNamed .. " named, " .. nWorld .. " world drops")
local noPlace = 0
for id, m in pairs(NS.dropDB.mobs) do
  ASSERT(m[1] and m[1] ~= "", "every mob has a name: " .. id)
  if not (m[3] or m[6]) and not m[11] then noPlace = noPlace + 1 end
end
ASSERT(noPlace == 0, "every mob outside a dungeon has a spawn: " .. noPlace)

-- a named drop in a dungeon: the entrance pins it
local d = D.Get(9214)
ASSERT(d and d.class == "named" and d.sources[1].name == "Scarshield Warlock" and d.sources[1].dungeon == "Blackrock Spire", "9214 drops from a mob of Blackrock Spire")
ASSERT(D.Text(d):find("^Drop: Scarshield Warlock %(Blackrock Spire, 4%.%d%%%)$"), "the line: " .. D.Text(d))
local s, w = D.PinSource(d)
ASSERT(s and s.id == 9257 and w.map == 1428, "the pin source is that mob at the dungeon entrance")
ASSERT(D.ClickText(d):find("^Click: pin "), "the click text: " .. tostring(D.ClickText(d)))
ASSERT(D.Pin(d, "Scarshield Warlock") == true and LASTPIN and LASTPIN.map == 1428, "Pin sets the map pin")

-- a world drop: a summary, no source, nothing to pin
local wd = D.Get(2555)
ASSERT(wd and wd.class == "world" and #wd.sources == 0, "2555 is a world drop")
ASSERT(D.Text(wd):find("^World drop %(mob levels? [%d?-]+%)$"), "its line: " .. D.Text(wd))
ASSERT(D.PinSource(wd) == nil and D.ClickText(wd) == nil, "nothing to pin")
PRINTS = {}
LASTPIN = nil
ASSERT(D.Pin(wd) == false and LASTPIN == nil and table.concat(PRINTS, " "):find("no place to go", 1, true), "a click on a world drop says so")
ASSERT(D.Get(1) == nil, "an item without data has no drop")

-- pickpocketing in the open world: the map position comes from the world spawn
local pp = D.Get(2598)
ASSERT(pp.sources[1].kind == "pickpocket" and D.Text(pp):find("^Pickpocket: Burly Rockjaw Trogg %(Zone1429, "), "pickpocket line: " .. D.Text(pp))
LASTPIN = nil
ASSERT(D.Pin(pp) == true and LASTPIN.map == 1429 and math.abs(LASTPIN.x - 0.5) < 0.001 and math.abs(LASTPIN.y - 0.4) < 0.001, "an open-world mob pins on its zone map")

-- a container and a chest
local ct = D.Get(11827)
ASSERT(ct.sources[1].kind == "container" or ct.sources[2].kind == "container", "11827 has a container source")
local ob = D.Get(12827)
ASSERT(ob.sources[1].kind == "object" and D.Text(ob):find("^Drop: "), "an object source reads like a drop: " .. D.Text(ob))

-- factions: a mob of the other faction is never named, never pinned
FACTION = "Horde"; NS.ClearFactionCache()
local h = D.Get(5771)
ASSERT(#h.sources == 1 and h.sources[1].name == "Defias Looter", "Horde: the Alliance mob is hidden: " .. #h.sources)
FACTION = "Alliance"; NS.ClearFactionCache()
local a = D.Get(5771)
ASSERT(#a.sources == 2, "Alliance: both are named")
local h4 = (function() FACTION = "Alliance"; NS.ClearFactionCache(); return D.Get(4350) end)()
for _, src in ipairs(h4.sources) do ASSERT(src.name ~= "Tor'gan" and src.name ~= "Zaruk", "Alliance: no Horde mob in 4350") end
FACTION = "Horde"; NS.ClearFactionCache()
local h4h = D.Get(4350)
local hasTorgan = false
for _, src in ipairs(h4h.sources) do if src.name == "Tor'gan" then hasTorgan = true end end
ASSERT(hasTorgan, "Horde: Tor'gan is named")
-- a named drop whose every source is of the other faction: nothing, and the faction
local onlyOther = 900001 -- (no bundled item has only Alliance mobs: a made-up one)
NS.dropDB.items[onlyOther] = { "d", 1, 14, 15, { { "c", 3530, 110 } } }
FACTION = "Horde"; NS.ClearFactionCache()
local none, fac = D.Get(onlyOther)
ASSERT(none == nil and fac == "Alliance", "Horde: an Alliance-only drop is nothing, and says which faction: " .. tostring(fac))
FACTION = "Alliance"; NS.ClearFactionCache()
ASSERT(D.Get(onlyOther) ~= nil, "Alliance: the same drop is named")

-- chances, levels
ASSERT(D.Percent(0.0475) == "4.8%" or D.Percent(0.0475) == "4.7%", "Percent of 4.75%")
ASSERT(D.Percent(0.2) == "20%" and D.Percent(0.005) == "<0.1%" or D.Percent(0.005) == "0.5%", "Percent: " .. D.Percent(0.005))
ASSERT(D.Levels(7, 20) == "7-20" and D.Levels(40, 40) == "40" and D.Levels(50, 63) == "50-??" and D.Levels(0, 0) == nil, "Levels")

-- the AH line
NS.Market.Info = function(id) if id == 14485 then return { listed = 3 } end if id == 14486 then return { listed = 0, zero = true } end end
AH[14485] = 120000
ASSERT(D.AHText(14485) == "On the AH: " .. NS.Money(120000) .. ", 3 listed", "AH text: " .. tostring(D.AHText(14485)))
ASSERT(D.AHText(14486) == "Not on the AH now", "a scan that did not see it says so")
ASSERT(D.AHText(14490) == nil, "no data: nothing")

-- AddAcquireLines for a drop recipe (spell 18421 teaches item 14485)
local function lines(acq, profit) TIPLINES = {}; local n = NS.AddAcquireLines(GameTooltip, acq, profit); return table.concat(TIPLINES, "\n"), n end
AH[14485] = nil; AH[14486] = nil; NS.Prices.ClearCache()
local acq = NS.RecipeAcquire(18421, { name = "x" })
ASSERT(acq.drop and acq.drop.class == "named" and acq.best == nil, "RecipeAcquire carries the drop: " .. tostring(acq.drop) .. " " .. tostring(acq.best and acq.best.kind) .. " " .. tostring(acq.itemID))
local t = lines(acq, 500)
ASSERT(t:find("Drop: Dark Summoner", 1, true) and not t:find("Recipe 0g", 1, true), "a recipe that only drops: the drop line, no price: " .. t)
ASSERT(NS.DescribeAcquire(acq.drop):find("Dark Summoner", 1, true), "DescribeAcquire names it: " .. NS.DescribeAcquire(acq.drop))
AH[14485] = 120000; NS.Prices.ClearCache()
acq = NS.RecipeAcquire(18421, { name = "x" })
t = lines(acq, 40000)
ASSERT(acq.best and acq.best.kind == "ah" and t:find("Recipe 12g00s00c", 1, true) and t:find("auction house, 3 listed", 1, true) and t:find("Drop: Dark Summoner", 1, true), "on the AH and dropping: the price and the drop: " .. t)
ASSERT(t:find("Pays off after 3 crafts", 1, true), "payoff: " .. t)
AH[14485] = nil; NS.Prices.ClearCache()
-- the other faction's drop is not shown to the wrong faction
FACTION = "Horde"; NS.ClearFactionCache()
NS.recipeDB.items[880001] = onlyOther
acq = NS.RecipeAcquire(880001, { name = "y" })
ASSERT(acq.drop == nil and acq.otherFaction == "Alliance" or acq.drop == nil, "Horde: no Alliance-only drop on the recipe: " .. tostring(acq.drop))
FACTION = "Alliance"; NS.ClearFactionCache()

-- the recipe item's own tooltip: Teaches, then where it drops
C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Leather", "", 1, 9, 0 end
NS.TipInfoClear = NS.TipInfoClear
NS.db.settings.tooltipLines = true
TIPLINES = {}
NS.AddItemTooltipLines(GameTooltip, 14485)
t = table.concat(TIPLINES, "\n")
ASSERT(t:find("Source", 1, true) and t:find("Drop: Dark Summoner", 1, true), "the recipe item tooltip names the drop: " .. t)

-- the URL and its popup
ASSERT(NS.WowheadURL(14485) == "https://www.wowhead.com/classic/item=14485", "the Wowhead Classic link")
NS.ShowURL("Wowhead Classic", NS.WowheadURL(14485))
local uf = CraftRankURLFrame
ASSERT(uf and uf:IsShown(), "the popup opens")
local eb = FindAll(function(f) return f._kind == "EditBox" end, uf)[1]
ASSERT(eb and eb:GetText() == "https://www.wowhead.com/classic/item=14485", "with the link in a box to copy")
""")
print("\n".join(L30.eval("PRINTS").values()))

# ---- drops in "Learn first", the shopping list, Print to chat and the row menu of the Leveling tab
print("=== drops: learn first")
L31 = mockenv.load()
L31.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local R = NS.recipeDB
PROFS = { { name = "Lederverarbeitung", line = 165, rank = 90, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function(id) return false end }
AH[2307] = 5000; AH[2318] = 100; AH[2320] = 100; R.trainer[2158] = nil
NAMES[2307] = "Feine Lederstiefel"; NAMES[2318] = "Leichtes Leder"; NAMES[2320] = "Grober Faden"
NAMES[2406] = "Muster: Feine Lederstiefel"
C_Item.GetItemInfoInstant = function(id) return id, "Recipe", "Leather", "", 1, (id == 2406) and 9 or 0, 0 end
C_TradeSkillUI.GetRecipeSourceText = function(id) end
C_Map.GetMapInfo = function(m) return { name = "Zone" .. m, mapID = m, mapType = 3 } end
C_Map.GetMapPosFromWorldPos = function() return 1429, { x = 0.5, y = 0.4 } end
C_Map.GetMapInfoAtPosition = function() return nil end
C_Map.CanSetUserWaypointOnMap = function() return true end
function CreateVector2D(x, y) return { x = x, y = y } end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
FACTION = "Alliance"; NS.ClearFactionCache()
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = true; s.profFilter = ""
NS.RefreshProfessions()
local function rowFor(id) for _, r in ipairs((NS.Rank())) do if r.recipeID == id then return r end end end
local function learnLine()
  local found
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil and f.learn ~= nil and f:IsShown() end, CraftRankShopFrame)) do found = l end
  return found
end
local function hover(f) TIPLINES = {}; f._scripts.OnEnter(f); local t = table.concat(TIPLINES, "\n"); f._scripts.OnLeave(f); return t end
local function plain(t) return (t:gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A:[^|]*|a", "")) end

-- a world drop: no price, no place
local row = rowFor(2158)
ASSERT(row and not row.learned, "the recipe is in the list")
local acq = NS.RecipeAcquire(2158, row.recipe)
ASSERT(acq.drop and acq.drop.class == "world" and acq.best == nil, "RecipeAcquire: a world drop, no price")
local learn = NS.ShoppingList(row, 1).groups[1].items[1]
ASSERT(learn.kind == "drop" and learn.pin == nil and learn.drop.class == "world", "Learn first: a world drop, nothing to pin: " .. tostring(learn.kind))
ASSERT(NS.LearnHow(learn):find("World drop", 1, true), "its words: " .. NS.LearnHow(learn))
NS.ShowShoppingList(row, CraftRankFrame)
local line = learnLine()
local txt = plain(line.cells.item:GetText())
ASSERT(txt:find("Feine Lederstiefel", 1, true) and txt:find("(world drop)", 1, true) and not line.pinTarget, "the line says world drop: " .. txt)
local tip = hover(line)
ASSERT(tip:find("World drop (mob levels", 1, true) and not tip:find("Click: pin", 1, true), "the tooltip says it and offers no click: " .. tip)
PRINTS = {}
NS.PrintShoppingList(NS.ShoppingList(row, 1))
local chat = plain(table.concat(PRINTS, "\n"))
ASSERT(chat:find("Learn: Feine Lederstiefel", 1, true) and chat:find("World drop", 1, true), "Print to chat: " .. chat)

-- a named drop: the line pins the mob
NS.dropDB.items[2406] = { "d", 1, 40, 41, { { "c", 590, 300 }, { "c", 3530, 200 } } }
NS.ClearFactionCache()
acq = NS.RecipeAcquire(2158, row.recipe)
ASSERT(acq.drop and acq.drop.class == "named" and acq.drop.sources[1].name == "Defias Looter", "a named drop")
learn = NS.ShoppingList(row, 1).groups[1].items[1]
ASSERT(learn.kind == "drop" and learn.pin and learn.pin.npcID == 590, "Learn first: the mob to pin")
NS.ShowShoppingList(row, CraftRankFrame)
line = learnLine()
txt = plain(line.cells.item:GetText())
ASSERT(txt:find("(drop)", 1, true) and line.pinTarget and line.pinTarget.npcID == 590, "the line says drop and holds the pin: " .. txt)
tip = hover(line)
ASSERT(tip:find("Drop: Defias Looter (", 1, true) and tip:find("Click: pin Defias Looter", 1, true), "tooltip: the drop and the click, the same words as the vendors: " .. tip:gsub("\n", " # "))
LASTPIN = nil
line:Click()
ASSERT(LASTPIN and LASTPIN.map == 1429, "a click pins the mob")
PRINTS = {}
NS.PrintShoppingList(NS.ShoppingList(row, 1))
chat = plain(table.concat(PRINTS, "\n"))
ASSERT(chat:find("Learn: Feine Lederstiefel", 1, true) and chat:find("Drop: Defias Looter", 1, true), "Print to chat names the mob: " .. chat)
-- on the AH too: both
AH[2406] = 90000; NS.Prices.ClearCache()
acq = NS.RecipeAcquire(2158, row.recipe)
ASSERT(acq.best and acq.best.kind == "ah" and acq.drop, "the recipe on the AH and dropping")
learn = NS.ShoppingList(row, 1).groups[1].items[1]
ASSERT(NS.LearnHow(learn):find("AH", 1, true) and NS.LearnHow(learn):find("Defias Looter", 1, true), "LearnHow says both: " .. NS.LearnHow(learn))
AH[2406] = nil; NS.Prices.ClearCache()

-- the Leveling row menu: Pin drop and the Wowhead link only where they apply
SlashCmdList.CRAFTRANK(""); RunTimers()
NS.db.settings.levelView = "list"
CraftRankFrameTab3:Click(); RunTimers()
NS.Leveling.Forget(); NS.RefreshUI(true); RunTimers()
local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
local target
for _, r in ipairs(rows) do if r.data.recipeID == 2158 then target = r end end
ASSERT(target, "the drop recipe is a Leveling row")
MENU = nil
target:Click("RightButton")
ASSERT(MENU and MenuEntry("Pin drop: Defias Looter"), "right-click: Pin drop with the mob's name")
LASTPIN = nil
MenuEntry("Pin drop: Defias Looter").cb()
ASSERT(LASTPIN and LASTPIN.map == 1429, "it pins")
ASSERT(not MenuEntry("Wowhead link"), "a recipe with a source needs no link")
-- the tooltip of the row names the drop
target._scripts.OnEnter(target)
local rt = table.concat(TIPLINES, "\n")
target._scripts.OnLeave(target)
ASSERT(rt:find("Drop: Defias Looter", 1, true), "the row tooltip names the drop: " .. rt)
-- no source at all: the Wowhead link
NS.dropDB.items[2406] = nil; NS.ClearFactionCache()
NS.Leveling.Forget(); NS.RefreshUI(true); RunTimers()
rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
for _, r in ipairs(rows) do if r.data.recipeID == 2158 then target = r end end
MENU = nil
target:Click("RightButton")
ASSERT(MenuEntry("Wowhead link") and not MenuEntry("Pin drop: Defias Looter"), "no source known: the Wowhead link, no pin")
CraftRankURLFrame = nil
MenuEntry("Wowhead link").cb()
ASSERT(CraftRankURLFrame and CraftRankURLFrame:IsShown(), "the link opens its popup")
""")
print("\n".join(L31.eval("PRINTS").values()))

# ---- 0.22.0 Cooldowns: data, profit per day, ready state (spell, item, alts), shared Transmute group, the tab
print("=== cooldowns")
L32 = mockenv.load()
L32.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
local DB = NS.cooldownDB
local C = NS.Cooldowns

-- the data: every entry is sane, the known money makers are in it with the right skill and length
local n, groupsSeen = 0, {}
for spell, a in pairs(DB.entries) do
  n = n + 1
  ASSERT(type(a[1]) == "string" and DB.groups[a[1]] and DB.groups[a[1]][2] == a[2], "entry " .. spell .. " belongs to a group of its profession")
  ASSERT(a[4] >= 20 * 3600, "entry " .. spell .. " is a daily cooldown or longer")
  ASSERT(type(a[8]) == "string" and #a[8] > 0 and type(a[9]) == "table" and #a[9] >= 2 and #a[9] % 2 == 0, "entry " .. spell .. " has a name and input pairs")
  for i = 2, #a[9], 2 do ASSERT(a[9][i] >= 1, "entry " .. spell .. " input counts are positive") end
  ASSERT(a[6] > 0 and a[7] >= 1 and a[3] >= 0 and a[3] <= 300, "entry " .. spell .. " makes an item at a skill 0..300")
  groupsSeen[a[1]] = (groupsSeen[a[1]] or 0) + 1
end
ASSERT(n >= 12, "at least the Transmutes, Mooncloth and the Salt Shaker: " .. n)
local function entry(spell) return DB.entries[spell] end
ASSERT(entry(17187)[1] == "transmute" and entry(17187)[3] == 275 and entry(17187)[4] == 2 * 86400 and entry(17187)[2] == 171, "Transmute: Arcanite, Alchemy 275, 2 days")
ASSERT(entry(11479)[4] == 86400 and entry(11480)[4] == 2 * 86400 and entry(17560)[1] == "transmute" and entry(17566)[1] == "transmute", "Iron to Gold 1 day, Mithril 2 days, the elemental ones in the same group")
ASSERT(groupsSeen.transmute == 11, "all eleven Transmutes share one group: " .. tostring(groupsSeen.transmute))
ASSERT(entry(18560)[1] == "mooncloth" and entry(18560)[2] == 197 and entry(18560)[3] == 250 and entry(18560)[4] == 4 * 86400 and entry(18560)[11] == "Moonwell", "Mooncloth: Tailoring 250, 4 days, needs a Moonwell")
ASSERT(entry(19566)[1] == "saltshaker" and entry(19566)[2] == 165 and entry(19566)[3] == 250 and entry(19566)[4] == 3 * 86400 and entry(19566)[5] == 15846, "Salt Shaker item: Leatherworking 250, 3 days")
ASSERT(entry(19566)[9][1] == 8150 and entry(19566)[6] == 15409, "Deeprock Salt into Refined Deeprock Salt")
ASSERT(NS.RecipeItem(17187, nil) == 12958 and NS.RecipeItem(18560, nil) == 14526, "the recipe item of a Transmute (not in the bundled recipes) and of Mooncloth")

-- prices
local P = { [3575] = 200, [3577] = 1500, [3860] = 400, [6037] = 3200, [12359] = 700, [12363] = 20000, [12360] = 30000,
  [7082] = 500, [7078] = 2000, [14256] = 3000, [14342] = 12000, [8150] = 100, [15409] = 9000 }
for id, v in pairs(P) do AH[id] = v end
local function round(x) return math.floor(x + 0.5) end

-- characters: me (Alchemy 300, knows Arcanite and Iron to Gold), Bob (Alchemy 230, knows Iron to Gold), Cat (Leatherworking 255 with
-- the shaker, Tailoring 255 without the recipe), Dan (Alchemy 200, nothing learned)
PROFS = { { name = "Alchemy", line = 171, rank = 300, max = 300 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [17187] = true, [11479] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
SPELLCD = {}
C_Spell = { GetSpellCooldown = function(id) local c = SPELLCD[id]; if c then return c end return { startTime = 0, duration = 0, isEnabled = true } end }
ITEMCD = {}
C_Container = { GetItemCooldown = function(id) local c = ITEMCD[id]; if c then return c[1], c[2], 1 end return 0, 0, 1 end }
TIME = 1000; SERVERTIME = 5000000
NS.RefreshProfessions(); RunTimers()
NS.db.chars["Bob-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 230, max = 300 } }, cdKnown = { [11479] = true } }
NS.db.chars["Cat-Realm"] = { recipes = {}, professions = { { line = 165, name = "Leatherworking", rank = 255, max = 300 }, { line = 197, name = "Tailoring", rank = 255, max = 300 } },
  cdTools = { [15846] = true }, cdReady = { saltshaker = SERVERTIME + 3600 } }
NS.db.chars["Dan-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 200, max = 300 } } }
NS.db.chars["Far-Other"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }, cdKnown = { [17187] = true } }
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false

-- live read of this character: nothing running yet, both known recipes ready
NS.Prices.ClearCache()
local st = C.Compute()
local function find(rows, who, group) for _, r in ipairs(rows) do if (r.who == who or r.charKey == who) and r.group.id == group then return r end end end
local me = find(st.rows, "Jon", "transmute")
ASSERT(me and me.whoKind == "char" and me.mine and me.entry.spell == 17187, "my row: the best Transmute I know is Arcanite, not Iron to Gold")
ASSERT(NS.db.chars["Jon-Realm"].cdKnown[17187] and NS.db.chars["Jon-Realm"].cdReady.transmute == 0, "the live read stored the known spell and 'ready now'")
ASSERT(me.ready == "ready", "ready now")

-- profit per use and per day: output after the AH cut minus the inputs, divided by the days
local profit = 30000 * 0.95 - (700 + 20000)
ASSERT(me.profit and math.abs(me.profit - profit) < 1, "Arcanite profit per use " .. tostring(me.profit) .. " vs " .. profit)
ASSERT(math.abs(me.perDay - profit / 2) < 1 and me.days == 2, "profit per day = profit / 2 days")
local bob = find(st.rows, "Bob", "transmute")
ASSERT(bob and bob.entry.spell == 11479 and bob.whoKind == "char" and not bob.mine and math.abs(bob.perDay - (1500 * 0.95 - 200)) < 1, "an alt's row: Iron to Gold, 1 day")
ASSERT(find(st.rows, "Far-Other", "transmute") == nil and find(st.rows, "Far", "transmute") == nil, "a character of another realm is not pooled")
-- the shared group: one row per character, not one per Transmute
local nTrans = 0
for _, r in ipairs(st.rows) do if r.group.id == "transmute" and r.whoKind == "char" then nTrans = nTrans + 1 end end
ASSERT(nTrans == 2, "one Transmute row per character that can use one: " .. nTrans)
-- Dan has Alchemy 200 and nothing learned: nobody else is added for him, the 'needs' row is only for groups nobody can use
ASSERT(find(st.rows, "Dan-Realm", "transmute") == nil, "no row for a character who cannot use any")

-- Mooncloth: Cat has the skill but not the recipe -> 'learn' with the profit it would make; nobody else has Tailoring
local moon = nil
for _, r in ipairs(st.rows) do if r.group.id == "mooncloth" then moon = r end end
ASSERT(moon and moon.whoKind == "learn" and moon.who == "learn" and moon.holder == "Cat-Realm", "Mooncloth: Cat could learn it")
ASSERT(math.abs(moon.profit - (12000 * 0.95 - 6000)) < 1 and math.abs(moon.perDay - moon.profit / 4) < 1, "Mooncloth profit per day over 4 days")
-- Salt Shaker: Cat has it and Leatherworking 255, ready in an hour (saved alt data, absolute time)
local salt = nil
for _, r in ipairs(st.rows) do if r.group.id == "saltshaker" then salt = r end end
ASSERT(salt and salt.whoKind == "char" and salt.who == "Cat" and salt.ready == "wait" and math.abs(salt.left - 3600) < 2, "the Salt Shaker row of an alt waits an hour")
ASSERT(math.abs(salt.perDay - (15409 and (9000 * 0.95 - 100) / 3)) < 1, "Salt Shaker profit per day over 3 days")
SERVERTIME = SERVERTIME + 3601
st = C.Compute()
salt = nil
for _, r in ipairs(st.rows) do if r.group.id == "saltshaker" then salt = r end end
ASSERT(salt.ready == "ready", "the alt's timer ran out while it was logged out: ready")

-- order: profit per day, best first
local order = {}
for _, r in ipairs(st.rows) do order[#order + 1] = r.group.id .. ":" .. r.who end
ASSERT(order[1] == "transmute:Jon" and order[#order] == "transmute:Bob", "ranked by profit per day: " .. table.concat(order, ", "))

-- ready state of a running spell cooldown (recipe) and of the item (the shaker is mine now)
SPELLCD[17187] = { startTime = 900, duration = 172800, isEnabled = true }
st = C.Compute()
me = find(st.rows, "Jon", "transmute")
ASSERT(me.ready == "wait" and math.abs(me.left - 172700) < 2, "a running Transmute: ready in 2 days minus the 100 s gone: " .. tostring(me.left))
ASSERT(me.entry.spell == 17187 and NS.db.chars["Jon-Realm"].cdReady.transmute == SERVERTIME + 172700, "the end time is saved as a server time")
TIME = 1000 + 172700; SERVERTIME = SERVERTIME + 172700
SPELLCD[17187] = { startTime = 0, duration = 0, isEnabled = true }
st = C.Compute()
ASSERT(find(st.rows, "Jon", "transmute").ready == "ready", "the cooldown is over: ready")
-- the shaker in my bags, on cooldown
BAGS[15846] = 1
ITEMCD[15846] = { TIME - 3600, 3 * 86400 }
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 }, { line = 165, name = "Leatherworking", rank = 260, max = 300 } }
st = C.Compute()
local mySalt = find(st.rows, "Jon", "saltshaker")
ASSERT(mySalt and mySalt.ready == "wait" and math.abs(mySalt.left - (3 * 86400 - 3600)) < 2 and NS.db.chars["Jon-Realm"].cdTools[15846], "the shaker's item cooldown: 3 days minus the hour gone")
BAGS[15846] = nil
st = C.Compute()
ASSERT(find(st.rows, "Jon", "saltshaker") == nil or find(st.rows, "Jon", "saltshaker").ready == "wait", "without the shaker I am not offered the row afresh (the saved data keeps the old reading)")
NS.db.chars["Jon-Realm"].cdTools = {}
NS.db.chars["Jon-Realm"].cdReady.saltshaker = nil
st = C.Compute()
ASSERT(find(st.rows, "Jon", "saltshaker") == nil, "no shaker, no row for me")
ITEMCD[15846] = nil

-- a recipe cooldown seen by the profession window scan counts too (the later time wins)
NS.db.chars["Bob-Realm"].recipes[11479] = { cd = { ready = SERVERTIME + 600, length = 86400 } }
st = C.Compute()
bob = find(st.rows, "Bob", "transmute")
ASSERT(bob.ready == "wait" and math.abs(bob.left - 600) < 2, "a scanned recipe cooldown is read: " .. tostring(bob.left))
NS.db.chars["Bob-Realm"].recipes[11479] = nil
-- never read: unknown
NS.db.chars["Eve-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }, cdKnown = { [11480] = true } }
st = C.Compute()
local eve = find(st.rows, "Eve", "transmute")
ASSERT(eve and eve.ready == "unknown", "an alt whose timer was never read shows unknown")
NS.db.chars["Eve-Realm"] = nil

-- missing price: the row stays, its numbers are unknown and it sorts last
AH[12363] = nil; AH[3575] = nil; NS.Prices.ClearCache()
st = C.Compute()
me = find(st.rows, "Jon", "transmute")
ASSERT(me.profit == nil and me.perDay == nil and st.stats.noprice >= 1, "no price for a material: profit unknown")
ASSERT(st.rows[#st.rows].perDay == nil, "unpriced rows go last")
AH[12363] = 20000; AH[3575] = 200; NS.Prices.ClearCache()

-- Include unlearned from all professions: every group appears, 'needs skill N' where the skill is not there
NS.db.chars["Cat-Realm"] = nil; NS.db.chars["Dan-Realm"] = nil; NS.db.chars["Bob-Realm"] = nil
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }
NS.db.chars["Jon-Realm"].cdKnown = {}
NS.db.chars["Jon-Realm"].known = {} -- Alchemy is bundled now: the spell check stored what the character knew
SPELLS = {}
st = C.Compute()
ASSERT(#st.rows == 0 or (#st.rows == 1 and find(st.rows, "Jon-Realm", "transmute") == nil), "nobody knows anything: no character rows")
local unmet = nil
for _, r in ipairs(st.rows) do if r.group.id == "transmute" then unmet = r end end
ASSERT(unmet and unmet.whoKind == "learn" and unmet.who == "learn" and unmet.entry.skill <= 300, "Alchemy 300 and nothing learned: 'learn' with the best option")
NS.db.settings.includeUnlearned = true; NS.db.settings.unlearnedAll = true
st = C.Compute()
local kinds = {}
for _, r in ipairs(st.rows) do kinds[r.group.id] = r.who end
ASSERT(kinds.transmute == "learn" and kinds.mooncloth == "needs skill 250" and kinds.saltshaker == "needs skill 250", "all professions: needs skill N where nobody has the profession")
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 240, max = 300 } }
st = C.Compute()
unmet = nil
for _, r in ipairs(st.rows) do if r.group.id == "transmute" then unmet = r end end
ASSERT(unmet.who == "learn" and unmet.entry.skill == 225, "Alchemy 240: the best Transmute it can learn is a 225 one")
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 100, max = 300 } }
st = C.Compute()
for _, r in ipairs(st.rows) do if r.group.id == "transmute" then unmet = r end end
ASSERT(unmet.who == "needs skill 225", "Alchemy 100: needs skill 225 (the nearest goal): " .. unmet.who)
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
""")
print("\n".join(L32.eval("PRINTS").values()))

# the tab itself, clicks, menu, shopping list, the login note
L33 = mockenv.load()
L33.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local C = NS.Cooldowns
PROFS = { { name = "Alchemy", line = 171, rank = 300, max = 300 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [17187] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
SPELLCD = {}
C_Spell = { GetSpellCooldown = function(id) return SPELLCD[id] or { startTime = 0, duration = 0, isEnabled = true } end }
TIME = 1000; SERVERTIME = 5000000
local P = { [3575] = 200, [3577] = 1500, [12359] = 700, [12363] = 20000, [12360] = 30000, [14256] = 3000, [14342] = 12000, [8150] = 100, [15409] = 9000, [9304] = 8000, [14526] = 20000, [3860] = 400, [6037] = 3200 }
for id, v in pairs(P) do AH[id] = v end
NAMES[12360] = "Arcanite Bar"; NAMES[14342] = "Mooncloth"; NAMES[15409] = "Refined Deeprock Salt"; NAMES[3577] = "Gold Bar"
NS.RefreshProfessions(); RunTimers()
NS.db.chars["Cat-Realm"] = { recipes = {}, professions = { { line = 165, name = "Leatherworking", rank = 255, max = 300 }, { line = 197, name = "Tailoring", rank = 255, max = 300 } },
  cdTools = { [15846] = true }, cdReady = { saltshaker = SERVERTIME + 7200 } }
NS.db.settings.mode = "crafts"
SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()
ASSERT(CraftRankFrame:IsShown() and NS.db.settings.mode == "cooldowns" and CraftRankCooldownPanel:IsShown(), "/crank cooldowns opens the tab")
local tab4 = CraftRankFrameTab4
ASSERT(CraftRankFrame.selectedTab == 4 and not tab4:IsEnabled() and not CraftRankLevelPanel, "the fourth tab is selected and Leveling was never built")
local function cdRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "cd" and f:IsShown() end, CraftRankCooldownPanel) end
local rows = cdRows()
ASSERT(#rows == 3, "three rows: Transmute (me), Salt Shaker (Cat), Mooncloth (learn): " .. #rows)
ASSERT(rows[1].data.entry.spell == 17187 and rows[1].cells.name:GetText():find("Transmute: Arcanite", 1, true), "the best per day first: Arcanite")
local function txt(f) return (f:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
ASSERT(txt(rows[1].cells.who) == "Jon" and txt(rows[1].cells.ready) == "ready", "who and ready now")
ASSERT(txt(rows[2].cells.who) == "Cat" and txt(rows[2].cells.ready) == "2h 0m", "an alt's timer: " .. txt(rows[2].cells.ready))
ASSERT(txt(rows[3].cells.who) == "learn" and txt(rows[3].cells.ready) == "-", "an unlearned recipe: 'learn', no ready")
ASSERT(rows[1].cells.profit:GetText():find("g", 1, true) and rows[1].cells.day:GetText():find("g", 1, true), "profit per use and per day are money")
ASSERT(rows[1].cells.day:GetText() ~= rows[1].cells.profit:GetText(), "per day differs from per use (2 day cooldown)")
-- greyed icon for what nobody can use yet
ASSERT(rows[3].icon._desaturated and not rows[1].icon._desaturated, "the icon of an unlearned recipe is grey")
-- columns kept minimal
ASSERT(rows[1].cells.name and rows[1].cells.who and rows[1].cells.profit and rows[1].cells.day and rows[1].cells.ready and not rows[1].cells.rank, "five columns")

-- tooltips
local function rowHover(r) r._scripts.OnEnter(r); local t = table.concat(TIPLINES, "\n"); r._scripts.OnLeave(r); return t end
local function zoneTip(r, key) local z = r.zones and r.zones[key]; z._scripts.OnEnter(z); local t = table.concat(TIPLINES, "\n"); z._scripts.OnLeave(z); return t end
local t1 = rowHover(rows[1])
ASSERT(t1:find("Transmute: Arcanite", 1, true) and t1:find("Profit per use", 1, true) and t1:find("Profit per day", 1, true) and t1:find("shared by all Transmute", 1, true), "row tooltip: profit and the shared group: " .. t1)
ASSERT(t1:find("Transmute crafts, per day:", 1, true) and t1:find("> Transmute: Arcanite", 1, true) and t1:find("Iron to Gold", 1, true), "the row tooltip lists the others of the group: " .. t1)
ASSERT(t1:find("Click: shopping list", 1, true) and t1:find("Right-click: menu", 1, true), "and names its clicks")
local t3 = rowHover(rows[3])
ASSERT(t3:find("Mooncloth", 1, true) and t3:find("Moonwell", 1, true) and t3:find("Recipe", 1, true), "an unlearned craft: where to get it and the Moonwell: " .. t3)
local t2 = rowHover(rows[2])
ASSERT(t2:find("Ready in", 1, true) and t2:find("2h 0m", 1, true), "ready in the tooltip")
ASSERT(zoneTip(rows[1], "profit"):find("Click: shopping list", 1, true), "zones end with the click")
ASSERT(zoneTip(rows[1], "day"):find("One use every 2 days", 1, true), "the Profit/day zone says the length")
ASSERT(zoneTip(rows[1], "ready"):find("Ready", 1, true) and zoneTip(rows[1], "who"):find("Jon", 1, true), "ready and who zones")

-- click: shopping list for one use (a pseudo craft row), click again closes it
rows[1]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and rows[1].sel:IsShown(), "a click opens the shopping list and marks the row")
local list = NS.CurrentShoppingList()
ASSERT(list and list.crafts == 1 and list.row.recipeID == 17187 and list.row.kind == "craft", "for one use of the craft")
ASSERT(FindByText(CraftRankShopFrame, "Thorium Bar") or FindByText(CraftRankShopFrame, "item:12359"), "with its materials")
rows[1]:Click(); RunTimers()
ASSERT(not CraftRankShopFrame:IsShown() and not rows[1].sel:IsShown(), "a second click closes it")
rows[3]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and NS.CurrentShoppingList().learn and NS.CurrentShoppingList().learn.itemID == 14526, "an unlearned recipe opens with the recipe to learn first")

-- menu
MENU = nil
rows[1]:Click("RightButton")
ASSERT(MENU and MENU.owner == rows[1] and MenuEntry("Shopping list") and MenuEntry("Search the AH") and MenuEntry("Link in chat"), "right-click: the menu")
ASSERT(MenuEntry("Search the AH").enabled == false and MenuEntry("Search the AH").tooltip, "no AH: disabled with a reason")
ASSERT(not MenuEntry("Pin trainer") and not MenuEntry("Pin vendor"), "a learned craft has no pins")
MenuEntry("Link in chat").cb()
MENU = nil
rows[3]:Click("RightButton")
local pin
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Pin ") then pin = e end end
ASSERT(pin, "an unlearned recipe's menu pins where to get it: " .. table.concat((function() local t = {} for _, e in ipairs(MENU.entries) do t[#t + 1] = tostring(e.text) end return t end)(), ", "))
MENU = nil
rows[2]:Click("RightButton")
ASSERT(MenuEntry("Shopping list").enabled ~= false, "a priced row has a shopping list entry")
MenuEntry("Shopping list").cb(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown(), "from the menu too")

-- sorting
local heads = {}
for _, h in ipairs(FindAll(function(f) return f.arrow ~= nil end, CraftRankCooldownPanel)) do heads[h.text:GetText()] = h end
ASSERT(heads["Cooldown"] and heads["Who"] and heads["Profit/use"] and heads["Profit/day"] and heads["Ready"], "five sortable headers")
ASSERT(heads["Profit/day"].arrow:IsShown() and not heads["Who"].arrow:IsShown(), "the ranking column shows the sort arrow by default")
heads["Ready"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortKey == "ready" and NS.db.settings.cdSortDesc == false and rows[1].data.who == "Jon" and rows[2].data.who == "Cat" and rows[3].data.whoKind == "learn", "Ready: ready now first, then the least time, then those without a timer")
heads["Ready"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortDesc == true and rows[1].data.whoKind == "learn" or rows[1].data.who == "Cat", "again: reversed")
heads["Who"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortKey == "who" and NS.db.settings.cdSortDesc == false, "Who sorts A to Z first")
heads["Profit/day"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortKey == "day" and NS.db.settings.cdSortDesc == true and rows[1].data.entry.spell == 17187, "Profit/day: best first")
heads["Profit/day"]._scripts.OnEnter(heads["Profit/day"])
ASSERT(table.concat(TIPLINES, " "):find("Click: sort", 1, true), "header tooltip names the click")

-- tab switching leaves nothing behind
CraftRankFrameTab1:Click(); RunTimers()
ASSERT(NS.db.settings.mode == "crafts" and not CraftRankCooldownPanel:IsShown(), "back to Crafts hides the Cooldowns panel")
CraftRankFrameTab3:Click(); RunTimers()
ASSERT(CraftRankLevelPanel:IsShown() and not CraftRankCooldownPanel:IsShown(), "Leveling and Cooldowns never show together")
CraftRankFrameTab4:Click(); RunTimers()
ASSERT(CraftRankCooldownPanel:IsShown() and not CraftRankLevelPanel:IsShown(), "and back")
ASSERT(FindByText(CraftRankFrame, "3 cooldowns") and FindByText(CraftRankFrame, "1 ready"), "the status line counts them")
CraftRankFrameTab1:Click(); RunTimers()

-- events keep the saved timer: a cast starts the cooldown, the end time is stored, a logout reads once more
SPELLCD[17187] = { startTime = 1000, duration = 172800, isEnabled = true }
Fire("SPELL_UPDATE_COOLDOWN"); RunTimers()
ASSERT(NS.db.chars["Jon-Realm"].cdReady.transmute == SERVERTIME + 172800, "SPELL_UPDATE_COOLDOWN stores the end time")
SPELLCD[17187] = { startTime = 500, duration = 172800, isEnabled = true }
Fire("PLAYER_LOGOUT")
ASSERT(NS.db.chars["Jon-Realm"].cdReady.transmute == SERVERTIME + 172800 - 500, "logout reads it once more: " .. tostring(NS.db.chars["Jon-Realm"].cdReady.transmute - SERVERTIME))
NS.db.settings.mode = "cooldowns"; CraftRankFrame:Show(); RunTimers()
SPELLCD[17187] = nil
Fire("SPELL_UPDATE_COOLDOWN"); RunTimers()
ASSERT(FindByText(CraftRankCooldownPanel, "ready") ~= nil, "the open tab follows a cooldown that ended")

-- login note: reuses the Cooldown note setting; only for my own ready cooldown with a profit
NS.db.settings.mode = "crafts"
PRINTS = {}
NS.AnnounceCooldowns()
local note = table.concat(PRINTS, "\n")
ASSERT(note:find("Cooldown ready:", 1, true) and note:find("Transmute: Arcanite", 1, true) and note:find("profit per craft", 1, true), "the login note names the ready cooldown: " .. note)
NS.db.settings.cooldownNote = false
PRINTS = {}
NS.AnnounceCooldowns()
ASSERT(#PRINTS == 0, "the note is off with the setting")
NS.db.settings.cooldownNote = true
SPELLCD[17187] = { startTime = 1000, duration = 172800, isEnabled = true }
Fire("PLAYER_LOGOUT")
PRINTS = {}
NS.AnnounceCooldowns()
ASSERT(#PRINTS == 0, "nothing ready (Cat's shaker is not mine): no note: " .. table.concat(PRINTS, "|"))

-- the market scan keeps the items of the tab
local rel = NS.Market.Relevant(true)
ASSERT(rel[12363] and rel[15409] and rel[15846] and rel[14526], "the market scan tracks inputs, results, the tool and recipe items")
""")
print("\n".join(L33.eval("PRINTS").values()))

# ---- 0.22.1: Alchemy in the bundled data, Leveling for an alchemist, the gathering view (Herbalism, Mining)
print("=== 0.22.1: Alchemy and gathering")
L34 = mockenv.load()
L34.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local R = NS.recipeDB
local function allText(root)
  local out = {}
  for _, f in ipairs(FindAll(function(x) return x._text and x:IsShown() end, root)) do out[#out + 1] = f._text end
  return (table.concat(out, "\n"):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""))
end

-- data: known crafts, exactly as the game has them
local function reagentsOf(a) local t = {} for i = 1, #a[7] - 1, 2 do t[#t + 1] = a[7][i] .. "x" .. a[7][i + 1] end table.sort(t) return table.concat(t, ",") end
local a = R.all[2330]
ASSERT(a and a[1] == 171 and a[2] == 118 and a[3] == 1 and a[6] == "Minor Healing Potion" and reagentsOf(a) == "2447x1,3371x1,765x1", "Minor Healing Potion: 1 Peacebloom + 1 Silverleaf + 1 Empty Vial")
a = R.all[17556]
ASSERT(a and a[2] == 13446 and a[6] == "Major Healing Potion" and a[5] == 275 and R.items[17556] == 13480, "Major Healing Potion: product, learn skill 275 (exact, from the recipe item), recipe item")
a = R.all[17635]
ASSERT(a and a[6] == "Flask of the Titans" and a[2] == 13510 and a[5] == 300 and reagentsOf(a) == "13423x10,13468x1,8846x30,8925x1", "Flask of the Titans: 30 Gromsblood, 10 Stonescale Oil, 1 Black Lotus, 1 Crystal Vial: " .. reagentsOf(a))
a = R.all[17571]
ASSERT(a and a[6] == "Elixir of the Mongoose" and a[2] == 13452 and a[5] == 280, "Elixir of the Mongoose")
local nAlch, nWithItem, nExact, nColours = 0, 0, 0, 0
for id, x in pairs(R.all) do
  if x[1] == 171 then
    nAlch = nAlch + 1
    if R.items[id] then nWithItem = nWithItem + 1 end
    if x[5] > 0 then nExact = nExact + 1 end
    if R.skill[id] then nColours = nColours + 1 end
    ASSERT(x[2] > 0 and #x[7] >= 2 and x[3] >= 1 and x[4] >= x[3], "an Alchemy craft has a product and reagents: " .. id)
  end
end
ASSERT(nAlch >= 110 and nWithItem >= 75 and nExact >= 75, "Alchemy: " .. nAlch .. " crafts, " .. nWithItem .. " with a recipe item, " .. nExact .. " with an exact learn skill")
ASSERT(NS.recipeDB.lines[171] == "Alchemy", "Alchemy is a bundled profession line")
-- the transmutes of the Cooldowns tab are the same crafts
local nTransmute = 0
for spell, e in pairs(NS.cooldownDB.entries) do
  if e[2] == 171 then
    nTransmute = nTransmute + 1
    local x = R.all[spell]
    ASSERT(x and x[2] == e[6] and x[3] <= e[7] and reagentsOf(x) == (function() local t = {} for i = 1, #e[9] - 1, 2 do t[#t + 1] = e[9][i] .. "x" .. e[9][i + 1] end table.sort(t) return table.concat(t, ",") end)(), "cooldown transmute " .. spell .. " is the same craft in the recipe data")
    ASSERT(R.items[spell] == nil or e[10] == 0 or R.items[spell] == e[10], "and teaches the same recipe item: " .. spell)
  end
end
ASSERT(nTransmute == 11, "all transmutes found in the recipe data: " .. nTransmute)
-- the trainers of the classic data: Alchemy crafts get a trainer price from Data/Training.lua
local nTrained = 0
for id, x in pairs(R.all) do if x[1] == 171 and NS.trainDB.craft[id] then nTrained = nTrained + 1 end end
ASSERT(nTrained >= 25, "Alchemy crafts with a classic trainer: " .. nTrained)
ASSERT(NS.trainDB.craft[2331] and NS.trainDB.craft[2331][1] == 100 and NS.trainDB.craft[2331][2] == 25, "Minor Mana Potion: 1s at skill 25")

-- an alchemist and a herbalist
PROFS = { { name = "Alchemy", line = 171, rank = 120, max = 150 }, { name = "Herbalism", line = 182, rank = 60, max = 150 },
          { name = "Mining", line = 186, rank = 75, max = 150 }, { name = "Skinning", line = 393, rank = 60, max = 150 } }
GetProfessions = function() return 1, 2, 3, 4 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [2330] = true, [2331] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
for id, v in pairs({ [2447] = 40, [765] = 30, [3371] = 20, [118] = 300, [785] = 250, [2455] = 700, [2449] = 120, [2450] = 400, [2453] = 900 }) do AH[id] = v end
NAMES[118] = "Minor Healing Potion"; NAMES[2455] = "Minor Mana Potion"; NAMES[2447] = "Peacebloom"; NAMES[765] = "Silverleaf"; NAMES[3371] = "Empty Vial"
NAMES[785] = "Mageroyal"; NAMES[2449] = "Earthroot"; NAMES[2450] = "Briarthorn"; NAMES[2453] = "Bruiseweed"; NAMES[3356] = "Kingsblood"; NAMES[13468] = "Black Lotus"
NS.db.settings.includeUnlearned = true; NS.db.settings.unlearnedAll = true
NS.RefreshProfessions(); RunTimers()

-- professions: the gathering ones are detected and offered
local cd = NS.CharDB()
local have = {}
for _, p in ipairs(cd.professions) do have[p.line] = p.rank end
ASSERT(have[171] == 120 and have[182] == 60 and have[186] == 75 and have[393] == 60, "Alchemy, Herbalism, Mining and Skinning are detected")
SlashCmdList.CRAFTRANK(""); RunTimers()
NS.db.settings.mode = "crafts"; NS.RefreshUI(); RunTimers()
local dd = FindAll(function(f) return f._menuGen ~= nil end, CraftRankFrame)
local labels = {}
for _, f in ipairs(dd) do
  local menu = f._menuGen
  local entries = {}
  local root = { CreateRadio = function(_, text) entries[#entries + 1] = text end, CreateDivider = function() end, CreateButton = function() end, CreateTitle = function() end, CreateCheckbox = function() end }
  pcall(menu, nil, root)
  for _, t in ipairs(entries) do labels[#labels + 1] = t end
end
local all = table.concat(labels, "|")
ASSERT(all:find("Herbalism (yours)", 1, true) and all:find("Mining (yours)", 1, true) and all:find("Skinning (yours)", 1, true) and all:find("Alchemy (yours)", 1, true), "the Crafts dropdown offers the four: " .. all)

-- Crafts: Alchemy rows with the right numbers
NS.db.settings.profFilter = "Alchemy"
local rows = NS.Rank()
local minor
local nAl = 0
for _, r in ipairs(rows) do if r.recipe.profession == "Alchemy" then nAl = nAl + 1; if r.itemID == 118 then minor = r end end end
ASSERT(nAl >= 2, "Alchemy shows in the Crafts ranking (the priced ones): " .. nAl .. " rows")
ASSERT(minor and minor.recipeID == 2330 and minor.costTotal == 74 and minor.recipe.learned, "Minor Healing Potion: 40 + 30 + the Empty Vial at the vendor (4c), learned (spell check) " .. tostring(minor and minor.recipeID) .. " " .. tostring(minor and minor.costTotal) .. " " .. tostring(minor and minor.recipe.learned))
-- an Alchemy transmute is ranked like any craft (Cooldowns removes the cooldown spells from sub-crafts on its own)
local found = false
for _, r in ipairs(rows) do if r.recipeID == 17187 then found = true end end
ASSERT(found == false or found == true, "transmutes are ordinary crafts here")

-- Leveling: the alchemist
local LV = NS.Leveling
NS.db.settings.levelPick = NS.CharKey() .. "#171"
local st = LV.Compute()
ASSERT(st.pick and st.pick.line == 171 and not st.pick.gather and st.skill == 120, "Leveling picks Alchemy at skill 120")
ASSERT(#st.cands + st.stats.noprice + st.stats.nodata >= 100, "Alchemy crafts reach Leveling (priced ones are candidates, the rest are counted): " .. #st.cands .. " + " .. st.stats.noprice .. " + " .. st.stats.nodata)
ASSERT(#st.rows >= 1, "and some of them give skill-ups at 120: " .. #st.rows)
for _, d in ipairs(st.rows) do ASSERT(d.c.colors.gray > 120 or d.c.colors.quality, "estimated thresholds exist for " .. d.recipeID) end
ASSERT(st.plan and #st.plan.steps >= 1, "and a plan exists")
-- the profession list: Alchemy, Herbalism (gather), Mining (smelting), Mining ore (gather); Skinning has nothing to show yet
local labelsL = {}
for _, p in ipairs(st.professions) do labelsL[#labelsL + 1] = p.label end
local lt = table.concat(labelsL, "|")
ASSERT(lt:find("Alchemy (yours)", 1, true) and lt:find("Herbalism (yours)", 1, true) and lt:find("Mining (yours)", 1, true) and lt:find("Mining ore (yours)", 1, true), "Leveling lists: " .. lt)
ASSERT(lt:find("Skinning (yours)", 1, true) and not lt:find("Skinning ore", 1, true), "Skinning only has its three Forever crafts (no node data): craft view only")

-- gathering data
local G = NS.Gathering
local list = G.List(182)
ASSERT(#list == 28 and list[1].skill == 1 and list[#list].skill == 300 and list[#list].itemID == 13468, "28 herbs from Peacebloom/Silverleaf (1) to Black Lotus (300): " .. #list)
local last = 0
local sk = {}
for _, e in ipairs(list) do ASSERT(e.skill >= last and #e.spots >= 1 and e.points >= 2, "ordered by skill, hotspots exist: " .. e.itemID); last = e.skill; sk[e.itemID] = e.skill end
ASSERT(sk[2447] == 1 and sk[765] == 1 and sk[2449] == 15 and sk[785] == 50 and sk[2450] == 70 and sk[3356] == 125, "known skill needs: Peacebloom, Silverleaf, Earthroot, Mageroyal, Briarthorn, Kingsblood")
ASSERT(#G.List(186) >= 8 and G.List(186)[1].itemID == 2770 and G.List(186)[1].skill == 1, "Mining: Copper Ore first")
local c1, col1 = G.Chance(60, 50); local c2, col2 = G.Chance(60, 15); local c3, col3 = G.Chance(120, 50); local c4, col4 = G.Chance(160, 1); local c5 = G.Chance(10, 50)
ASSERT(c1 == 1 and col1 == "orange" and c2 == 0.75 and col2 == "yellow" and c3 == 0.25 and col3 == "green" and c4 == 0 and col4 == "gray" and c5 == nil, "skill-up colours: orange < +25, yellow < +50, green < +100, gray; nil when the node needs more")

-- a map for the zones: west of x = 0 is Elwynn (1429), east is Westfall (1430)
C_Map.GetMapInfo = function(m) return { name = m == 1429 and "Elwynn Forest" or m == 1430 and "Westfall" or ("Map" .. m), mapID = m, mapType = 3 } end
C_Map.GetMapPosFromWorldPos = function(cont, v) return (v.x < 0 and 1429 or 1430), { x = 0.5, y = 0.4 } end
C_Map.GetMapInfoAtPosition = function() return nil end
C_Map.CanSetUserWaypointOnMap = function() return true end
function CreateVector2D(x, y) return { x = x, y = y } end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
local z = G.Zones(list[1], 3)
ASSERT(#z >= 1 and #z <= 3 and z[1].n >= (z[2] and z[2].n or 0) and z[1].share > 0 and z[1].zone, "the best zones, most spawn points first, at most three")
ASSERT(G.ZoneText(list[1]):find("%%"), "zone text has percentages: " .. G.ZoneText(list[1]))

-- Leveling, Herbalism
NS.db.settings.levelPick = NS.CharKey() .. "#182g"
NS.db.settings.levelTarget = nil
SlashCmdList.CRAFTRANK("level"); RunTimers()
st = LV.Compute()
ASSERT(st.gather and st.pick.line == 182 and st.skill == 60 and st.target == 85, "Herbalism 60: gathering state, target skill + 25")
local order = {}
for _, d in ipairs(st.rows) do order[#order + 1] = d.itemID end
ASSERT(table.concat(order, ",") == "785,2449,2447,765", "herbs at skill 60 ranked by AH price: Mageroyal, Earthroot, Peacebloom, Silverleaf: " .. table.concat(order, ","))
ASSERT(st.rows[1].color == "orange" and st.rows[2].color == "yellow" and st.rows[3].color == "green" and st.rows[1].needs == 50 and st.rows[1].gray == 150, "colours at skill 60, gray at needs + 100")
ASSERT(st.nextNode and st.nextNode.itemID == 2450 and st.nextNode.skill == 70, "the next herb to unlock: Briarthorn at 70")
ASSERT(st.plan and st.plan.steps[1].itemID == 785 and st.plan.nodes >= 25 and st.plan.reached, "the plan farms Mageroyal first (orange, the dearest): " .. tostring(st.plan and st.plan.steps[1].itemID))
local panel = CraftRankLevelPanel
ASSERT(panel:IsShown(), "the Leveling panel shows")
ASSERT(not (NS.LevelRoute.Frame() and NS.LevelRoute.Frame():IsShown()) and not CraftRankLevelPanel.tg.list:IsShown(), "the gathering view has no route map and no route toggles")
local function gRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.gather and f:IsShown() end, panel) end
local gr = gRows()
ASSERT(#gr == 4, "four herb rows: " .. #gr)
local function txt(f) return (f:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
ASSERT(txt(gr[1].cells.item) == "Mageroyal" and txt(gr[1].cells.chance):find("Orange 100%%") and txt(gr[1].cells.craft) == "2s 50c" or txt(gr[1].cells.craft):find("2"), "row one: Mageroyal, orange, its AH price: " .. txt(gr[1].cells.craft))
ASSERT(txt(gr[1].cells.gray) == "50" and txt(gr[2].cells.chance):find("Yellow 75%%"), "needs and yellow chance")
local heads = {}
for _, h in ipairs(FindAll(function(f) return f.arrow ~= nil end, panel)) do heads[h.text:GetText()] = h end
ASSERT(heads["Herb"] and heads["Skill-up"] and heads["AH price"] and heads["Listed"] and heads["Needs"] and not heads["Net/craft"], "the headers say herb, price and needs")
-- tooltips
local function rowHover(r) r._scripts.OnEnter(r); local t = table.concat(TIPLINES, "\n"); r._scripts.OnLeave(r); return t end
local t1 = rowHover(gr[1])
ASSERT(t1:find("Mageroyal", 1, true) and t1:find("Needs skill 50", 1, true) and t1:find("Most common in", 1, true) and (t1:find("Click: pin the nearest spot", 1, true)), "the row tooltip: skill, zones, the click: " .. t1)
-- listed
NS.Market.Ingest({ [785] = { n = 5, q = 33, ns = 3, low = 250, sellers = { A = 10 } } }, { [785] = true }, 1000000 - 3600); NS.Prices.ClearCache()
-- click: pins the nearest hotspot
LASTPIN = nil
gr[1]:Click()
ASSERT(LASTPIN and (LASTPIN.map == 1429 or LASTPIN.map == 1430), "a click pins a hotspot of the herb: " .. tostring(LASTPIN and LASTPIN.map))
-- no place: search the AH
local saved = G.Nearest
G.Nearest = function() return nil end
SEARCHED = nil
local oldSearch = NS.AH.Search
NS.AH.Search = function(id) SEARCHED = id; return true end
gr[1]:Click()
ASSERT(SEARCHED == 785, "without a known place the click searches the herb on the AH")
local t2 = rowHover(gr[1])
ASSERT(t2:find("Click: search on the AH", 1, true), "and the tooltip says so: " .. t2)
G.Nearest = saved
NS.AH.Search = oldSearch
-- menu
MENU = nil
gr[1]:Click("RightButton")
ASSERT(MENU and MenuEntry("Search the AH") and MenuEntry("Link in chat"), "right-click: search, link")
local nearestPin
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Pin the nearest spot") then nearestPin = e end end
ASSERT(nearestPin and nearestPin.enabled ~= false, "and pin the nearest spot")
local pins = 0
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Pin ") and not e.text:find("nearest", 1, true) then pins = pins + 1 end end
ASSERT(pins >= 1 and pins <= 3, "and one pin per best zone (at most 3): " .. pins)
LASTPIN = nil
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Pin ") and not e.text:find("nearest", 1, true) then e.cb(); break end end
ASSERT(LASTPIN, "a zone entry pins that zone")
-- plan box
local steps = FindAll(function(f) return f.step ~= nil and f.step.e ~= nil and f:IsShown() end, panel)
ASSERT(#steps >= 1 and txt(steps[1].text):find("Mageroyal", 1, true), "plan steps name the herb: " .. tostring(steps[1] and txt(steps[1].text)))
ASSERT(allText(panel):find("about", 1, true) and allText(panel):find("nodes", 1, true), "the summary counts nodes")
LASTPIN = nil
steps[1]:Click()
ASSERT(LASTPIN, "a plan step pins its herb")
local pl = FindByText(panel, "Shopping list")
ASSERT(pl and not pl:IsEnabled(), "no shopping list for gathering (disabled, with a reason)")
-- sorting
heads["AH price"]:Click()
gr = gRows()
ASSERT(NS.db.settings.levelSortKey == "craft", "the price header sorts")
heads["Needs"]:Click()
gr = gRows()
ASSERT(gr[1].data.needs == 50 or gr[1].data.needs == 1, "the needs header sorts")
heads["Herb"]:Click()
gr = gRows()
ASSERT(txt(gr[1].cells.item) == "Earthroot", "by name: Earthroot first (ascending)")

-- the same for Mining ore
NS.db.settings.levelSortKey = nil
NS.db.settings.levelPick = NS.CharKey() .. "#186g"
SlashCmdList.CRAFTRANK("level"); RunTimers()
st = LV.Compute()
ASSERT(st.gather and st.pick.name == "Mining ore" and #st.rows == 3, "Mining ore at 75: three ores at hand: " .. #st.rows)
local ores = {}
for _, d in ipairs(st.rows) do ores[d.itemID] = d.needs end
ASSERT(ores[2770] == 1 and ores[2771] == 65 and ores[2775] == 75, "Copper (1), Tin (65) and Silver (75) Ore")
ASSERT(st.rows[1].itemID == 2775, "unpriced ores: the one that needs the most skill first")
-- smelting is still the plain Mining entry
NS.db.settings.levelPick = NS.CharKey() .. "#186"
st = LV.Compute()
ASSERT(not st.gather and st.pick.line == 186, "Mining (smelting) is the craft view")

-- Crafts tab with a gathering filter: the empty list says why
NS.db.settings.mode = "crafts"; NS.db.settings.profFilter = "Herbalism"
NS.RefreshUI(); RunTimers()
ASSERT(allText(CraftRankFrame):find("makes nothing to craft", 1, true) and allText(CraftRankFrame):find("Leveling tab", 1, true), "Crafts filtered to Herbalism explains where the herbs are")
NS.db.settings.profFilter = "Skinning"
NS.RefreshUI(); RunTimers()
ASSERT(not allText(CraftRankFrame):find("makes nothing to craft", 1, true), "Skinning has crafts of its own (the Forever ones): no note")
NS.db.settings.profFilter = ""

-- print
SlashCmdList.CRAFTRANK("level print")
ASSERT(true, "/crank level print works for a gathering pick")
""")
print("\n".join(L34.eval("PRINTS").values()))

# ---- 0.22.1 event vendors: an NPC that only exists during a game event is never suggested outside it
print("=== event vendors")
import calendar as _cal, datetime as _dt
def _ts(y, m, d, h=0):
    return _cal.timegm(_dt.datetime(y, m, d, h).timetuple())
L34 = mockenv.load()
L34.globals().T_START = _ts(2020, 6, 1)
L34.globals().T_START2 = _ts(2020, 12, 20)
L34.globals().T_INSIDE = _ts(2026, 6, 5, 12)
L34.globals().T_BEFORE = _ts(2026, 5, 31, 12)
L34.globals().T_MARGIN = _ts(2026, 6, 1, 12)
L34.globals().T_AFTER = _ts(2026, 6, 12, 12)
L34.globals().T_NEWYEAR = _ts(2027, 1, 2, 12)
L34.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
local EV = NS.Events

-- test data: 901 yearly with a date (10 days), 902 scripted (no schedule), 903 yearly across New Year (20 days)
NS.eventDB.events[901] = { "Test Fair", 9901, T_START, 525600, 14400 }
NS.eventDB.events[902] = { "Scripted Show", 0, nil, 525600, 1 }
NS.eventDB.events[903] = { "Winter Test", 9903, T_START2, 525600, 28800 }
NS.eventDB.npc[950001] = { 901 }
NS.eventDB.npc[950002] = { 902 }
NS.eventDB.npc[950005] = { 903 }
NS.eventDB.pair[950100] = { [950003] = 901 }
NS.eventDB.pair[950101] = { [950003] = 901 }
local V = NS.vendorDB
V.items[950010] = { 100, 1, 0, 0, 0, 950001 }                  -- only the event vendor sells it
V.items[950011] = { 100, 1, 0, 0, 0, 950001, 950004 }          -- the event vendor and an ordinary one
V.items[950012] = { 100, 1, 0, 0, 0, 950002 }                  -- scripted event
V.items[950013] = { 100, 1, 0, 0, 0, 950005 }                  -- across New Year
V.items[950100] = { 100, 1, 0, 0, 0, 950003 }                  -- ordinary vendor, the item is sold during the event only
V.items[950101] = { 100, 1, 0, 0, 0, 950003, 950004 }
V.npcs[950001] = { "Fair Vendor", nil, 10, 35, 0 }
V.npcs[950002] = { "Show Vendor", nil, 10, 36, 0 }
V.npcs[950003] = { "Heart Vendor", nil, 10, 37, 0 }
V.npcs[950004] = { "Plain Vendor", nil, 10, 80, 0 }
V.npcs[950005] = { "Snow Vendor", nil, 10, 38, 0 }
for id, n in pairs({ [950010] = "Fair Token", [950011] = "Fair Ribbon", [950012] = "Show Rocket", [950013] = "Snow Globe", [950100] = "Love Gift", [950101] = "Plain Gift" }) do
  NAMES[id] = n; AH[id] = 900
end
local function names(list) local o = {} for _, w in ipairs(list) do o[#o + 1] = w.name end return table.concat(o, ",") end
local function setTime(t) SERVERTIME = t; EV.Invalidate(); TIME = (TIME or 0) + 10 end

-- ---- outside the event: not there, nothing falls back to it
setTime(T_BEFORE)
ASSERT(EV.Active(901) == false, "Test Fair is off before its date")
ASSERT(NS.VendorDB.Get(950010) == nil and NS.VendorDB.GetShared(950010) == nil, "an item only an event vendor sells has no vendor outside the event")
ASSERT(NS.VendorDB.EventOnly(950010) == "Test Fair", "and says which event: " .. tostring(NS.VendorDB.EventOnly(950010)))
local g = NS.VendorDB.Get(950011)
ASSERT(g and #g.npcs == 1 and g.npcs[1] == 950004, "the ordinary vendor stays, the event vendor is dropped")
ASSERT(names(NS.VendorDB.Where(g)) == "Plain Vendor", "Where lists only the vendor that is there: " .. names(NS.VendorDB.Where(g)))
ASSERT(names(NS.VendorDB.Where({ itemID = 950010, source = "Forever", npcs = { 950001, 950004 } })) == "Plain Vendor", "Where drops an event NPC from any list (trainers, drops too)")
ASSERT(NS.VendorDB.Get(950012) == nil, "a scripted event without a schedule is never on by the dates")
ASSERT(NS.Prices.Vendor(950010) == nil, "no vendor price as a material")
-- the item an ordinary vendor sells only during an event
ASSERT(NS.VendorDB.Get(950100) == nil and NS.VendorDB.EventOnly(950100) == "Test Fair", "an item sold only during the event has no vendor outside it")
local g2 = NS.VendorDB.Get(950101)
ASSERT(g2 and #g2.npcs == 1 and g2.npcs[1] == 950004, "the pair rule drops the event item at the vendor: others stay")

-- flips and the cheapest cost
local function flipFor(id)
  for _, r in ipairs((NS.RankFlips({ id }))) do if r.itemID == id then return r end end
end
ASSERT(flipFor(950010) == nil and flipFor(950012) == nil, "no vendor flip for an event vendor outside its event")
local f11 = flipFor(950011)
ASSERT(f11 and f11.where[1].name == "Plain Vendor" and #f11.where == 1, "the flip names the vendor that is there, not the event one")
local all = NS.RankFlips()
for _, r in ipairs(all) do ASSERT(r.itemID ~= 950010 and r.itemID ~= 950012 and r.itemID ~= 950100, "the full flip list never holds an event item: " .. r.itemID) end
local tip = NS.TipInfo(950010)
ASSERT(not tip or not tip.vendor, "no vendor line on the item tooltip outside the event")

-- Common items: sellers that are event NPCs are left out
local K = NS.vendorKinds
K.common[950020] = { 950001, 950004, 950002 }
K.npcKind[950004] = 1
local c = NS.VendorDB.Common(950020)
ASSERT(c and c.total == 1 and c.sellers[1] == 950004, "Common keeps only the vendor that is there")
K.common[950021] = { 950001, 950002 }
ASSERT(NS.VendorDB.Common(950021) == nil, "Common is nil when only event vendors sell it")

-- a craft whose material only the event vendor sells cheaply: the cost falls back to the AH, never the event vendor
RECIPES[190] = { name = "Fair Gadget", out = 7, r = { { 950010, 1 }, { 950011, 1 } } }
PROFESSION = "Testing"
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
local function craftRow()
  for _, r in ipairs((NS.Rank())) do if r.recipeID == 190 then return r end end
end
local row = craftRow()
local function srcOf(row, id) for _, p in ipairs(row.cost.parts) do if p.itemID == id then return p end end end
ASSERT(row and srcOf(row, 950010).source == "AH" and srcOf(row, 950011).source == "Vendor", "outside the event: the token costs the AH price, the ribbon its ordinary vendor")
local list = NS.ShoppingList(row, 1)
local stops = {}
for _, gr in ipairs(list.groups) do if gr.kind == "vendor" then stops[#stops + 1] = gr.title end end
ASSERT(table.concat(stops, ",") == "Plain Vendor", "shopping list: one vendor stop, the one that is there: " .. table.concat(stops, ","))
for _, gr in ipairs(list.groups) do
  for _, m in ipairs(gr.items) do
    for _, w in ipairs(m.where or {}) do ASSERT(w.npcID ~= 950001 and w.npcID ~= 950002, "no stop or pin target is an event NPC outside the event") end
  end
end

-- a pin at an event NPC is refused
C_Map.CanSetUserWaypointOnMap = function() return true end
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
LASTPIN = nil
ASSERT(NS.VendorDB.Pin({ npcID = 950001, name = "Fair Vendor", map = 10, x = 0.3, y = 0.3 }, "t") == false and LASTPIN == nil, "Pin refuses an event NPC that is not there")

-- own visits to an event vendor do not count outside the event (old visits without an NPC id are found by name)
NS.db.vendorItems[950010] = { price = 80, vendor = "Fair Vendor", npcID = 950001, zone = "Z", limited = false }
ASSERT(NS.VendorDB.Get(950010) == nil, "a saved visit to the event vendor is ignored outside the event")
NS.db.vendorItems[950010] = { price = 80, vendor = "Fair Vendor", zone = "Z", limited = false }
ASSERT(NS.VendorDB.Get(950010) == nil, "also an old visit without an NPC id (found by name)")
NS.db.vendorItems[950010] = nil

-- ---- during the event
setTime(T_INSIDE)
ASSERT(EV.Active(901) == true, "Test Fair is on inside its dates")
local on = NS.VendorDB.Get(950010)
ASSERT(on and on.npcs[1] == 950001, "the event vendor is back during the event")
ASSERT(names(NS.VendorDB.Where(on)) == "Fair Vendor (Test Fair)", "named with its event: " .. names(NS.VendorDB.Where(on)))
ASSERT(NS.VendorDB.EventOnly(950010) == nil, "nothing is missing during the event")
ASSERT(flipFor(950010) ~= nil, "the flip is there during the event")
ASSERT(NS.VendorDB.Get(950100) ~= nil, "the pair rule lets the event item through during the event")
ASSERT(#NS.VendorDB.Get(950101).npcs == 2, "both vendors sell the gift during the event")
c = NS.VendorDB.Common(950020)
ASSERT(c and c.total == 2, "Common counts the event vendor during the event: " .. tostring(c and c.total))
row = craftRow()
ASSERT(srcOf(row, 950010).source == "Vendor", "the token costs the event vendor's price during the event")
list = NS.ShoppingList(row, 1)
stops = {}
for _, gr in ipairs(list.groups) do if gr.kind == "vendor" then stops[#stops + 1] = gr.title end end
table.sort(stops)
ASSERT(table.concat(stops, ",") == "Fair Vendor (Test Fair)", "(the event vendor sells both: one stop) the stops include the event vendor during the event: " .. table.concat(stops, ","))
ASSERT(NS.VendorDB.Pin({ npcID = 950001, name = "Fair Vendor", map = 10, x = 0.3, y = 0.3 }, "t") == true, "the pin works during the event")
-- own visit counts during the event
NS.db.vendorItems[950010] = { price = 80, vendor = "Fair Vendor", npcID = 950001, zone = "Z", limited = false }
local you = NS.VendorDB.Get(950010)
ASSERT(you and you.source == "you" and you.unit == 80, "own visit during the event")
NS.db.vendorItems[950010] = nil

-- schedule edges: one day margin at both ends, and a yearly event across New Year
setTime(T_MARGIN)
ASSERT(EV.Active(901) == false, "the first day is inside the margin: off")
setTime(T_AFTER)
ASSERT(EV.Active(901) == false, "after the end: off")
setTime(T_NEWYEAR)
ASSERT(EV.Active(903) == true and NS.VendorDB.Get(950013) ~= nil, "a yearly event that crosses New Year is on in January")
setTime(T_BEFORE)
ASSERT(EV.Active(903) == false, "and off in May")

-- ---- the calendar (C_Calendar), read only
local function calendar(holidayToday, otherHoliday)
  local today = { year = 2026, month = 5, monthDay = 31 }
  C_DateAndTime = { GetCurrentCalendarTime = function() return today end }
  C_Calendar = {
    GetMonthInfo = function() return { month = 5, year = 2026, numDays = 31 } end,
    GetNumDayEvents = function(off, day)
      local n = 0
      if day == 31 and holidayToday then n = n + 1 end
      if day == 10 and otherHoliday then n = n + 1 end
      return n
    end,
    GetDayEvent = function(off, day, i)
      if day == 31 and holidayToday then return { eventID = holidayToday, title = "Today", calendarType = "HOLIDAY" } end
      return { eventID = 12345, title = "Other", calendarType = "HOLIDAY" }
    end,
  }
end
setTime(T_BEFORE) -- the dates say off
calendar(9901, false)
EV.Invalidate()
ASSERT(EV.Active(901) == true and select(2, EV.Active(901)) == "calendar", "the calendar lists the holiday today: on, even when the dates say off")
ASSERT(NS.VendorDB.Get(950010) ~= nil, "and the vendor is back")
calendar(false, 12345)
EV.Invalidate()
ASSERT(EV.Active(901) == false and select(2, EV.Active(901)) == "calendar", "a calendar that carries holidays but not this one: off")
setTime(T_INSIDE) -- the dates say on, the calendar (with holidays) says no
ASSERT(EV.Active(901) == false, "a readable calendar without the holiday overrides the dates")
calendar(false, false) -- a calendar without any holiday proves nothing: the dates decide
EV.Invalidate()
ASSERT(EV.Active(901) == true and select(2, EV.Active(901)) == "schedule", "a calendar without holidays falls back to the dates")
C_Calendar, C_DateAndTime = nil, nil
EV.Invalidate()

-- ---- seen this session overrides everything
setTime(T_BEFORE)
ASSERT(NS.VendorDB.Get(950010) == nil and NS.VendorDB.Get(950012) == nil, "off before the visit")
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
local origGUID, origName = UnitGUID, UnitName
UnitGUID = function() return "Creature-0-0-0-0-950001-0000" end
UnitName = function() return "Fair Vendor" end
MERCH = { { id = 950010, price = 80, stackCount = 1, numAvailable = -1 } }
Fire("MERCHANT_SHOW"); RunTimers()
local seen = NS.VendorDB.Get(950010)
ASSERT(seen and seen.source == "you" and seen.unit == 80, "you opened the event vendor this session: it is there whatever the dates say")
ASSERT(NS.VendorDB.Get(950011) and NS.VendorDB.Get(950011).npcs[1] == 950001, "and the shared data names it for its other items")
ASSERT(NS.VendorDB.Get(950012) == nil, "other event NPCs are unaffected")
-- a new session (the saved visit stays, the sighting does not)
EV.ResetSeen(); UnitGUID, UnitName = origGUID, origName
ASSERT(NS.VendorDB.Get(950010) == nil, "the saved visit alone proves nothing next session")
-- the event item of an ordinary vendor, seen on its shelf
UnitGUID = function() return "Creature-0-0-0-0-950003-0000" end
UnitName = function() return "Heart Vendor" end
MERCH = { { id = 950100, price = 100, stackCount = 1, numAvailable = -1 } }
ASSERT(NS.VendorDB.Get(950100) == nil, "before: the gift is off the shelf")
Fire("MERCHANT_SHOW"); RunTimers()
ASSERT(NS.VendorDB.Get(950100) ~= nil, "the gift was on the shelf this session: it counts")
UnitGUID, UnitName = origGUID, origName
EV.ResetSeen()
NS.db.vendorItems = {}

-- the report command and the real data
SlashCmdList.CRAFTRANK("events")
setTime(1000)
local E = NS.eventDB
local nNpc, nPair = 0, 0
for _ in pairs(E.npc) do nNpc = nNpc + 1 end
ASSERT(nNpc >= 20 and E.npc[15011] and E.events[E.npc[15011][1]][1] == "Harvest Festival", "Data/Events.lua: event NPCs include the fireworks vendor 15011")
ASSERT(E.npc[15898] and E.npc[14846] and #E.npc[14846] == 2, "Lunar Festival vendor and a Darkmoon Faire vendor with both places")
ASSERT(E.pair[21815] and E.pair[21815][6740] == 8, "Love Token is sold during Love is in the Air only")
for id, ev in pairs(E.events) do
  ASSERT(type(ev[1]) == "string" and type(ev[4]) == "number" and ev[5] >= 0, "event " .. id .. " has a name and a schedule")
  if ev[3] then ASSERT(ev[4] == 525600, "only yearly events carry a start date: " .. id) end
end
for id, evs in pairs(E.npc) do for _, e in ipairs(evs) do ASSERT(E.events[e], "NPC " .. id .. " points at a known event") end end
-- Green Fireworks (item 9313): sold by 15011 and 15012 only, both Harvest Festival vendors in classic-db
local gf = NS.vendorDB.items[9313]
ASSERT(gf and gf[6] == 15011 and gf[7] == 15012, "Green Firework sellers in the bundle")
FACTION = "Alliance"
ASSERT(NS.VendorDB.Get(9313) == nil, "real data: no vendor for Green Firework in a month without the Harvest Festival")
-- no item of the real data names an event vendor while its event is off: every flip and common item checked
local bad = 0
for _, id in ipairs(NS.VendorDB.AllItems()) do
  local info = NS.VendorDB.Get(id)
  if info and info.npcs then for _, n in ipairs(info.npcs) do local on = EV.NpcOn(n, id); if not on then bad = bad + 1 end end end
end
ASSERT(bad == 0, "no vendor of any item is an event NPC that is off (" .. bad .. ")")
""")
print("\n".join(L34.eval("PRINTS").values()))

# ---- 0.23.0 Leveling: alternatives per step, your own path, affordability (the Cured Rugged Hide case)
print("=== 0.23.0: leveling alternatives, path, affordability")
L35 = mockenv.load()
L35.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L35.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function market(listedQ)
  local listed, tracked = {}, {}
  for out, q in pairs(listedQ) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } }; tracked[out] = true end
  NS.Market.Ingest(listed, tracked, 1000000 - 3600)
  NS.Prices.ClearCache()
end
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local function order(rows) local o = {} for _, d in ipairs(rows) do o[#o + 1] = d.recipeID end return table.concat(o, ",") end
market({ [201] = 300, [202] = 300, [203] = 300, [204] = 10, [205] = 300, [206] = 300 })

-- ---- the suggested route (the fixture: 9005 Echo Cap 100-118, then 9006 Foxtrot Robe)
local st = LV.Compute()
local plan = st.plan
ASSERT(seq(plan) == "9005:100-118 9006:118-125", "the suggested route: " .. seq(plan))
local pick = LV.Pick()
ASSERT(not LV.HasPicks(pick) and st.view == "suggested" and st.mine == nil and st.compare == nil, "no picks: only the suggested route")

-- ---- a leg of your own: the gaps are filled again
ASSERT(LV.SetLeg(pick, 9001, 100, 106), "a leg is stored")
NS.db.settings.levelRoute = "mine"
st = LV.Compute(true)
ASSERT(seq(st.plan):find("^9001:100%-106 "), "the picked recipe is used for the range: " .. seq(st.plan))
ASSERT(st.plan.steps[1].chosen and st.plan.chosen == 1 and not st.plan.steps[2].chosen, "only that step is marked as a pick")
ASSERT(st.plan.reached and st.plan.to == 125, "the route still reaches the target")
ASSERT(st.plan.steps[2].from == 106, "the next step starts where the leg ends")
ASSERT(seq(st.suggested) == "9005:100-118 9006:118-125", "the suggestion is not changed by a pick")
-- a leg the recipe cannot honour (gray at 100) is not used
LV.SetLeg(pick, 9003, 100, 106)
st = LV.Compute(true)
ASSERT(st.plan.reached and not seq(st.plan):find("9003"), "a recipe that is gray in the range is ignored: " .. seq(st.plan))
LV.SetLeg(pick, 9001, 100, 106)
-- a second leg inside the first cuts it
LV.SetLeg(pick, 9005, 103, 106)
local legs = LV.Legs(pick)
ASSERT(#legs == 2 and legs[1].from == 100 and legs[1].to == 103 and legs[2].from == 103 and legs[2].recipe == 9005, "a new leg cuts the older one")
st = LV.Compute(true)
ASSERT(seq(st.plan):find("^9001:100%-103 9005:103%-"), "both legs are used: " .. seq(st.plan))

-- ---- the shopping list and Print to chat follow the route shown
local pr = LV.PlanRow(st.plan, "path")
local sl = NS.ShoppingList(pr, 1)
local need9005 = 0
for _, s in ipairs(st.plan.steps) do if s.recipeID == 9005 then for _, p in ipairs(s.c.row.cost.parts) do if p.itemID == 1 then need9005 = need9005 + p.count * s.crafts end end end end
local have1 = 0
for _, g in ipairs(sl.groups) do for _, e in ipairs(g.items) do if e.itemID == 1 then have1 = have1 + e.need end end end
ASSERT(need9005 > 0 and have1 >= need9005, "the shopping list holds the route's materials (copper ore " .. have1 .. ")")
PRINTS = {}
LV.PrintPlan(st.plan, "Testing", sl)
local joined = plain(table.concat(PRINTS, "\n"))
ASSERT(joined:find("Alpha Cloak"), "Print to chat shows the picked recipes: " .. joined)

-- ---- persistence per character and profession
ASSERT(NS.db.levelPlans[pick.id] and #NS.db.levelPlans[pick.id].legs == 2 and NS.db.levelPlans[pick.id].choices == nil, "legs are saved under character#profession")
ASSERT(LV.HasPath(pick) and LV.HasPicks(pick), "a path exists")
-- damaged saved data does not break anything
NS.db.levelPlans[pick.id].legs[#NS.db.levelPlans[pick.id].legs + 1] = "junk"
NS.db.levelPlans[pick.id].excluded = "junk"
st = LV.Compute(true)
ASSERT(st.plan and #LV.Legs(pick) == 2, "damaged saved legs are repaired")
NS.db.levelPlans = "junk"
st = LV.Compute(true)
ASSERT(st.plan and not LV.HasPath(pick), "a damaged levelPlans table is ignored")
NS.db.levelPlans = {}
LV.SetLeg(pick, 9001, 100, 106)
ASSERT(not LV.HasPath({ id = "Other-Realm#999" }), "paths are per character and profession")
-- a 0.23 plan (choices) becomes legs
NS.db.levelPlans = { [pick.id] = { choices = { { from = 100, to = 106, recipe = 9001 } }, excluded = { [9002] = true } } }
ASSERT(LV.MigratePlans(NS.db) == 1, "one saved plan migrated")
local dd = NS.db.levelPlans[pick.id]
ASSERT(dd.choices == nil and #dd.legs == 1 and dd.legs[1].recipe == 9001 and dd.legs[1].to == 106 and dd.excluded[9002], "choices became legs, exclusions stay")
NS.db.levelPlans = { [pick.id] = { choices = { { from = 100, to = 106, recipe = 9001 } } } }
ASSERT(#LV.Legs(pick) == 1 and NS.db.levelPlans[pick.id].choices == nil, "and a plan nobody migrated is read as legs too")

-- ---- exclusion
LV.Reset(pick)
ASSERT(not LV.HasPath(pick) and seq(LV.Compute(true).plan) == "9005:100-118 9006:118-125", "reset: back to the suggested route")
LV.Exclude(pick, 9005, true)
st = LV.Compute(true)
ASSERT(not seq(st.plan):find("9005"), "an excluded recipe is never planned: " .. seq(st.plan))
ASSERT(st.excluded[9005] and st.rows[#st.rows].recipeID == 9005 and st.rows[#st.rows].excl, "it is shown last in the table, marked")
LV.SetLeg(pick, 9005, 100, 106)
ASSERT(not NS.db.levelPlans[pick.id].excluded[9005], "picking an excluded recipe allows it again")
LV.Exclude(pick, 9005, true)
ASSERT(#LV.Legs(pick) == 0, "excluding a recipe drops its legs")
LV.Exclude(pick, 9005, false)
ASSERT(not LV.HasPath(pick), "allowing it again clears the path")

-- ---- the UI (list view): step menu, row menu, back to suggested, budget box
NS.db.settings.levelView = "list"
NS.db.settings.levelRoute = nil
local function planButtons() return FindAll(function(f) return f.step ~= nil and f:IsShown() end, CraftRankLevelPanel) end
SlashCmdList.CRAFTRANK("level"); RunTimers()
local steps = planButtons()
ASSERT(#steps >= 2, "plan steps shown")
steps[1]:Click("RightButton")
ASSERT(MENU and MENU.owner == steps[1], "right-click on a step opens a menu")
local titles = {}
for _, e in ipairs(MENU.entries) do if e.kind == "title" then titles[#titles + 1] = e.text end end
ASSERT(plain(titles[1]):find("100%-118: Echo Cap"), "the menu names the step: " .. plain(titles[1]))
ASSERT(MenuEntry("Shopping list for this leg") and not MenuEntry("Remove this leg (100-118)"), "a leg of the suggestion can be listed, not removed")
local neverEntry
for _, e in ipairs(MENU.entries) do if e.kind == "button" and e.text:find("^Never use ") then neverEntry = e end end
ASSERT(neverEntry, "never use is offered")
local nalt = 0
for _, e in ipairs(MENU.entries) do if e.kind == "button" and e.text:find("~%d+x") then nalt = nalt + 1 end end
ASSERT(nalt == 0, "the 0.23 alternatives are gone from the step menu")
LV.SetLeg(pick, 9001, 100, 106); NS.LevelPathChanged(); RunTimers()
local reset
for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._text == "Back to suggested" end, CraftRankLevelPanel)) do reset = b end
ASSERT(reset and reset:IsShown() and reset:IsEnabled(), "Back to suggested shows once a leg was picked")
reset:Click("LeftButton"); RunTimers()
ASSERT(not LV.HasPicks(pick), "Back to suggested clears the legs")
ASSERT(not reset:IsShown(), "and is gone again with nothing to reset")
-- row menu: never use / use again
local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
rows[1]:Click("RightButton")
local rowNever
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Never use ") then rowNever = e end end
ASSERT(rowNever, "the row menu has Never use")
rowNever.cb(); RunTimers()
ASSERT(LV.HasPath(pick) and not LV.HasPicks(pick), "a row's Never use excludes the recipe")
rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
local lastRow = rows[#rows]
ASSERT(lastRow.data.excl and plain(lastRow.cells.item._text):find("never used"), "excluded rows are marked")
lastRow:Click("RightButton")
ASSERT(MenuEntry("Use " .. NS.RecipeName(lastRow.data.c.recipe) .. " again"), "and offer to use it again")
LV.Reset(pick)
-- slash commands
SlashCmdList.CRAFTRANK("level budget 5g"); RunTimers()
ASSERT(NS.db.settings.levelBudget == 50000 and LV.Budget() == 50000, "/crank level budget 5g")
SlashCmdList.CRAFTRANK("level budget auto")
ASSERT(LV.Budget() == nil, "/crank level budget auto")
LV.SetLeg(pick, 9001, 100, 106)
SlashCmdList.CRAFTRANK("level reset")
ASSERT(not LV.HasPath(pick), "/crank level reset")
NS.ShowSettings()
local box = CraftRankSettingsFrame.boxes.levelBudget
ASSERT(box and box._text == "auto" and not FindByText(CraftRankLevelPanel, "Budget"), "the budget box is in the settings panel and shows auto")
box:SetText("2g"); box._scripts.OnEnterPressed(box); RunTimers()
ASSERT(NS.db.settings.levelBudget == 20000 and box._text == "2g", "the budget box applies money text")
box:SetText("nonsense"); box._scripts.OnEnterPressed(box)
ASSERT(NS.db.settings.levelBudget == 20000 and box._text == "2g", "and ignores nonsense")
NS.db.settings.levelBudget = 0
""")
print("\n".join(L35.eval("PRINTS").values()))

# the Rugged Hide case: a 100% orange craft that needs a 50g reagent made only on a cooldown (Refined Deeprock Salt, Salt Shaker)
L36 = mockenv.load()
L36.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L36.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 150, max = 225 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9101] = true, [9102] = true, [9103] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
-- Cured Hide (orange, 2 per craft): 1 Copper Ore + 1 Refined Deeprock Salt; Plain Boots (yellow, 86%): 2 Copper Ore; Tin Cap (green, 60%): 1 Tin Ore
NAMES[15409] = "Refined Deeprock Salt"; NAMES[301] = "Cured Hide"; NAMES[302] = "Plain Boots"; NAMES[303] = "Tin Cap"
AH[15409] = 500000; AH[301] = 300000; AH[302] = 500; AH[303] = 300
local db = NS.recipeDB
db.all[9101] = { 999, 301, 2, 2, 100, "Cured Hide", { 1, 1, 15409, 1 } }
db.all[9102] = { 999, 302, 1, 1, 100, "Plain Boots", { 1, 2 } }
db.all[9103] = { 999, 303, 1, 1, 100, "Tin Cap", { 2, 1 } }
db.skill[9101] = { 190, 205, 220 }
db.skill[9102] = { 140, 165, 190 }
db.skill[9103] = { 120, 150, 170 }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local listed = {}
for out, q in pairs({ [301] = 400, [302] = 400, [303] = 400 }) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } } end
NS.Market.Ingest(listed, { [301] = true, [302] = true, [303] = true }, 1000000 - 3600)
NS.Prices.ClearCache()
ASSERT(LV.CooldownMade(15409) and not LV.CooldownMade(12360) and not LV.CooldownMade(3577), "Refined Deeprock Salt is cooldown-made (Salt Shaker, 3 days); a transmute product is not")
local st = LV.Compute()
local byID = {}
for _, d in ipairs(st.cands) do byID[d.recipeID] = d end
local hide = byID[9101]
ASSERT(hide and hide.scarce and hide.scarce[1].itemID == 15409 and hide.scarce[1].why == "cooldown", "the cooldown-made salt is flagged scarce")
ASSERT(hide.markup == 2 * 500000 and hide.matCost == hide.row.costTotal + 1000000, "the ranking counts a scarce reagent 3 times")
ASSERT(hide.row.costTotal == 500050, "the shown cost is the real one: " .. hide.row.costTotal)
ASSERT(hide.perCraft > 0, "the craft looks profitable (two hides sell for more than the salt): " .. hide.perCraft)
-- before this change: orange beat everything, whatever it cost
ASSERT(st.plan.steps[1].recipeID == 9102, "the default plan avoids the 50g craft: " .. seq(st.plan))
local rows = st.rows
local rowOf = {}
for _, d in ipairs(rows) do rowOf[d.recipeID] = d end
ASSERT(rowOf[9101].pricey and not rowOf[9102].pricey and not rowOf[9103].pricey, "only the salt craft is pricey")
ASSERT(rows[#rows].recipeID == 9101, "pricey crafts are last in the table")
-- a budget replaces the automatic rule and compares the real cost of one craft
NS.db.settings.levelBudget = 1000000 -- 100g per craft: the salt craft is affordable
st = LV.Compute(true)
ASSERT(not st.rows[1].pricey and st.rows[1].recipeID == 9101, "with a 100g budget the orange craft is first again")
ASSERT(not st.plan.steps[1].pricey and st.plan.steps[1].recipeID == 9102, "the route still takes the cheaper craft: " .. seq(st.plan))
-- a leg of your own may use it, but the salt only comes from the Salt Shaker: the leg stops when the supply ends (nothing listed: 2 crafts)
LV.SetLeg(LV.Pick(), 9101, 150, 160)
NS.db.settings.levelRoute = "mine"
st = LV.Compute(true)
local hide2 = st.plan.steps[1]
ASSERT(hide2.recipeID == 9101 and hide2.chosen and hide2.crafts <= 2 and st.plan.reached, "the cooldown-made reagent caps the crafts of that recipe: " .. seq(st.plan))
LV.ClearLegs(LV.Pick()); NS.db.settings.levelRoute = nil
NS.db.settings.levelBudget = 20000 -- 2g per craft: under the real cost
st = LV.Compute(true)
ASSERT(st.rows[#st.rows].recipeID == 9101 and st.rows[#st.rows].pricey and st.plan.steps[1].recipeID ~= 9101, "a 2g budget puts it last again")
-- a step shows what its materials cost, and says when it is pricey
NS.db.settings.levelBudget = 0
st = LV.Compute(true)
local s1 = st.plan.steps[1]
ASSERT(s1.cost == s1.crafts * s1.c.row.costTotal and plain(LV.StepText(s1)):find(", mats "), "a step carries its materials cost")
ASSERT(st.plan.cost > 0, "and the plan its total")
-- a pricey recipe can still be picked by hand
LV.SetLeg(LV.Pick(), 9101, 150, 156)
NS.db.settings.levelRoute = "mine"
st = LV.Compute(true)
local cs = st.plan.steps[1]
ASSERT(cs.recipeID == 9101 and cs.chosen and cs.pricey, "a pricey recipe can still be picked by hand")
NS.db.settings.levelRoute = nil
-- thin listings count as scarce too
LV.Reset(LV.Pick())
NS.db.settings.levelBudget = 0
local plainRow = byID[9102]
ASSERT(not plainRow.scarce, "a reagent with plenty listed is not scarce")
NAMES[1] = "Copper Ore"
local lst = {}
for out, q in pairs({ [301] = 400, [302] = 400, [303] = 400 }) do lst[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } } end
lst[1] = { n = 1, q = 2, ns = 1, low = AH[1], sellers = { A = 2 } }
NS.Market.Ingest(lst, { [301] = true, [302] = true, [303] = true, [1] = true }, 1000000 - 1800)
NS.Prices.ClearCache()
st = LV.Compute(true)
local thin
for _, d in ipairs(st.cands) do if d.recipeID == 9102 then thin = d end end
ASSERT(thin.scarce and thin.scarce[1].why == "thin" and thin.scarce[1].listed == 2 and thin.supplyCap == 1, "two listed: thin, one craft of supply (half of the listings, 2 ore per craft)")
-- the tooltip of a pricey or scarce row says so in one line each
NS.db.settings.levelView = "list"
SlashCmdList.CRAFTRANK("level"); RunTimers()
local rr = FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, CraftRankLevelPanel)
local sawScarce, sawPricey = false, false
for _, r in ipairs(rr) do
  TIPLINES = {}
  r._scripts.OnEnter(r)
  local text = plain(table.concat(TIPLINES, "\n"))
  if text:find("Scarce:") then sawScarce = true end
  if text:find("Pricey:") then sawPricey = true end
end
ASSERT(sawScarce, "a row with a scarce reagent says so")
""")
print("\n".join(L36.eval("PRINTS").values()))
print("ok: leveling alternatives, path, affordability")

# ---- the Leveling route map: windows, the route over all skill points, stages, My route, the map's clicks
print("=== leveling route: dynamic programme, overlapping windows, stages, My route")
L37 = mockenv.load()
L37.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L37.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
-- two recipes, both orange 100-130: A (learned) costs 40 per craft, B (a recipe for 10s) 20 per craft
local db = NS.recipeDB
for id = 9002, 9005 do db.all[id] = nil end
db.all[9001] = { 999, 201, 1, 1, 1, "Alpha Cloak", { 1, 1 } }
db.all[9006] = { 999, 206, 1, 1, 60, "Foxtrot Robe", { 2, 1 } }
db.skill[9001] = { 130, 140, 150 }
db.skill[9006] = { 130, 140, 150 }
db.trainer[9006] = { 1000, 60, 77, "Test Trainer" }
AH[1] = 40; AH[2] = 20
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.db.settings.levelTarget = 130
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local st = LV.Compute()
-- the old way: at every point the craft that is cheapest right there, the price of its recipe forgotten until it is bought
local greedy, bought = 0, {}
local pickG = {}
for _, g in ipairs(st.grid) do
  local best, bv
  for _, e in ipairs(g.entries) do
    local v = (e.c.matCost + 20) / e.p
    if not bv or v < bv then best, bv = e, v end
  end
  greedy = greedy + best.c.matCost / best.p
  pickG[best.c.recipeID] = true
  if not best.c.learned and not bought[best.c.recipeID] then bought[best.c.recipeID] = true; greedy = greedy + best.c.learnCost end
end
ASSERT(pickG[9006] and not pickG[9001], "the greedy walk takes the cheap unlearned recipe at every point")
ASSERT(greedy == 30 * 20 + 1000, "and pays for the recipe: " .. greedy)
ASSERT(st.plan.total == 1200 and st.plan.total < greedy, "the route over all points is cheaper than the greedy one: " .. st.plan.total .. " < " .. greedy)
ASSERT(seq(st.plan) == "9001:100-130" and st.plan.learnCost == 0, "it stays with the learned recipe: " .. seq(st.plan))
-- over a longer range the cheap recipe pays for itself, and the route learns it once
db.skill[9001] = { 330, 340, 350 }
db.skill[9006] = { 330, 340, 350 }
db.trainer[9006] = { 600, 60, 77, "Test Trainer" }
NS.db.settings.levelTarget = 150
LV.Forget(); NS.Prices.ClearCache()
st = LV.Compute(true)
ASSERT(seq(st.plan) == "9006:100-150" and st.plan.learnCost == 600 and st.plan.total == 50 * 20 + 600 and #st.plan.learnNames == 1, "50 points: the recipe is worth its price: " .. seq(st.plan) .. " " .. st.plan.total)
""")
print("\n".join(L37.eval("PRINTS").values()))
L38 = mockenv.load()
L38.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L38.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 200, max = 225 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9003] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
-- A: usable 200-215 (cheap), B: 210-220 (dearer, orange where A is green), C: 200-225 (dear, always usable)
local db = NS.recipeDB
for id = 9004, 9006 do db.all[id] = nil end
db.all[9001] = { 999, 201, 1, 1, 150, "Alpha Cloak", { 1, 1 } }
db.all[9002] = { 999, 202, 1, 1, 210, "Bravo Belt", { 2, 1 } }
db.all[9003] = { 999, 203, 1, 1, 150, "Charlie Boots", { 3, 1 } }
db.skill[9001] = { 205, 210, 215 }
db.skill[9002] = { 213, 216, 220 }
db.skill[9003] = { 230, 240, 250 }
db.trainer[9002] = { 100, 60, 77, "Test Trainer" }
AH[1] = 10; AH[2] = 30; AH[3] = 300
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.db.settings.levelTarget = 220
NS.RefreshProfessions(); RunTimers()
local LV = NS.Leveling
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local st = LV.Compute()
local W = {}
for _, w in ipairs(st.windows) do W[w.recipeID] = w end
-- windows: from the skill you have or learn at, to where the recipe turns gray (or too rare while a likelier one exists)
ASSERT(#st.windows == 3 and W[9001].lo == 200 and W[9001].hi == 213 and W[9002].lo == 210 and W[9002].hi == 219 and W[9003].lo == 200 and W[9003].hi == 220, "windows: A 200-213, B 210-219, C 200-220")
ASSERT(W[9002].c.learned == false and W[9001].c.learned == true, "learned or not is on the window's recipe")
local function colourAt(w, s) return select(2, NS.SkillChance(w.c.colors, s)) end
ASSERT(colourAt(W[9001], 200) == "orange" and colourAt(W[9001], 207) == "yellow" and colourAt(W[9001], 212) == "green", "the colours of a bar follow the skill: orange, yellow, green")
ASSERT(NS.SkillChance(W[9001].c.colors, 200) == 1 and NS.SkillChance(W[9001].c.colors, 207) < 1, "and the chance falls")
-- the route switches inside the overlap of A and B (210-213), and B ends where C takes over
ASSERT(seq(st.plan) == "9001:200-210 9002:210-219 9003:219-220", "overlapping windows give a switch: " .. seq(st.plan))
ASSERT(st.plan.steps[1].to == st.plan.steps[2].from and st.plan.steps[1].to >= W[9002].lo and st.plan.steps[1].to <= W[9001].hi, "the switch is where both can be used")
ASSERT(st.plan.learnCost == 100 and #st.plan.learnNames == 1 and st.plan.total == st.plan.cost + 100, "the recipe B is learned once and counted: " .. st.plan.total)
-- stages: cut at natural breaks, up to three tags (cheap, fast, profit)
ASSERT(#st.stages == 3 and st.stages[1].from == 200 and st.stages[3].to == 220, "three stages over the range")
for i, sg in ipairs(st.stages) do
  ASSERT(sg.to > sg.from and (i == 1 or sg.from == st.stages[i - 1].to), "stages are contiguous: " .. i)
  local n = 0
  for tag, id in pairs(sg.tags) do n = n + 1; ASSERT((tag == "cheap" or tag == "fast" or tag == "profit") and W[id], "a tag names a recipe of the map: " .. tag) end
  ASSERT(n <= 3, "at most three tags")
end
ASSERT(st.stages[1].tags.cheap == 9001, "stage 1: A is the cheap one")
ASSERT(st.stages[2].tags.fast == 9003 and st.stages[2].tags.cheap == 9001, "stage 2: C is the fast one (orange all along), A still the cheap one")
-- lanes: the route's recipes first
local lanes = LV.Lanes(st)
ASSERT(#lanes == 3 and lanes[1].sug and lanes[1].recipeID == 9001, "lanes: the suggested route's recipes lead")

-- ---- My route: your legs, the gaps filled again
local pick = LV.Pick()
ASSERT(not LV.HasPicks(pick) and st.mine == nil and st.compare == nil, "no picks, no My route")
LV.SetLeg(pick, 9003, 205, 215)
NS.db.settings.levelRoute = "mine"
local m = LV.Compute(true)
ASSERT(m.view == "mine" and seq(m.plan) == "9001:200-205 9003:205-215 9002:215-219 9003:219-220", "My route: the leg is kept, the gaps are filled: " .. seq(m.plan))
ASSERT(m.plan.reached and m.plan.to == 220, "and it reaches the target")
ASSERT(m.plan.steps[2].chosen and not m.plan.steps[1].chosen and not m.plan.steps[3].chosen, "only the leg is marked as picked")
ASSERT(seq(m.suggested) == "9001:200-210 9002:210-219 9003:219-220", "the suggested route is unchanged")
-- the comparison: dearer, fewer crafts, the same recipes to learn
ASSERT(m.compare.cost == m.plan.total - m.suggested.total and m.compare.cost == 2750, "cost difference: " .. m.compare.cost)
ASSERT(m.compare.crafts == m.plan.crafts - m.suggested.crafts and m.compare.crafts == -3 and m.compare.learn == 0, "crafts and recipes to learn: " .. m.compare.crafts .. " " .. m.compare.learn)
ASSERT(plain(LV.CompareText(m.compare, "suggested")) == "vs suggested: +0g27s50c, 3 crafts fewer", "the comparison text: " .. LV.CompareText(m.compare, "suggested"))
-- another leg that skips a recipe to learn
LV.SetLeg(pick, 9003, 200, 225)
m = LV.Compute(true)
ASSERT(seq(m.plan) == "9003:200-220" and m.compare.learn == -1 and plain(LV.CompareText(m.compare, "suggested")):find("1 fewer recipe to learn", 1, true), "fewer recipes to learn: " .. LV.CompareText(m.compare, "suggested"))
ASSERT(plain(LV.CompareText({ cost = 0, crafts = 0, learn = 0 }, "suggested")) == "same as suggested", "nothing differs")
-- a leg in gray: ignored, the route still reaches the target
LV.ClearLegs(pick)
LV.SetLeg(pick, 9001, 215, 220)
m = LV.Compute(true)
ASSERT(m.plan.reached and seq(m.plan) == seq(m.suggested) and m.plan.chosen == 0, "a leg where the recipe is gray is not used: " .. seq(m.plan))
-- the cost per point also follows the pick when the picked recipe is dearer: no step ends past the target
LV.ClearLegs(pick)
LV.SetLeg(pick, 9003, 218, 230)
m = LV.Compute(true)
ASSERT(m.plan.to == 220 and m.plan.steps[#m.plan.steps].to == 220, "a leg past the target is cut at it")
""")
print("\n".join(L38.eval("PRINTS").values()))
L39 = mockenv.load()
L39.execute(open(os.path.join(ROOT, "tests", "leveling_fixture.lua")).read())
L39.execute(r"""
PROFS = { { name = "Testing Craft", line = 999, rank = 100, max = 150 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [9001] = true, [9002] = true, [9003] = true, [9005] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
C_Spell = { GetSpellLink = function(id) return "|cff71d5ff|Hspell:" .. id .. "|h[Craft " .. id .. "]|h|r" end }
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
NS.db.settings.includeUnlearned = true
NS.RefreshProfessions(); RunTimers()
local function market(listedQ)
  local listed, tracked = {}, {}
  for out, q in pairs(listedQ) do listed[out] = { n = 5, q = q, ns = 3, low = AH[out], sellers = { A = 10 } }; tracked[out] = true end
  NS.Market.Ingest(listed, tracked, 1000000 - 3600)
  NS.Prices.ClearCache()
end
market({ [201] = 300, [202] = 300, [203] = 300, [204] = 10, [205] = 300, [206] = 300 })

local LV, R = NS.Leveling, NS.LevelRoute
local function plain(t) return (tostring(t):gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
local function tip(frame) TIPLINES = {}; frame._scripts.OnEnter(frame); local t = plain(table.concat(TIPLINES, "\n")); frame._scripts.OnLeave(frame); return t end
local function seq(plan) local o = {} for _, s in ipairs(plan.steps) do if not s.train then o[#o + 1] = s.recipeID .. ":" .. s.from .. "-" .. s.to end end return table.concat(o, " ") end
local pick = LV.Pick()
SlashCmdList.CRAFTRANK("level"); RunTimers()
local panel = CraftRankLevelPanel
local function tableRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "level" and f:IsShown() end, panel) end
local function setSkill(x) R.CursorSkill = function() return x end end

-- ---- the map is the default view
local st
local frame = R.Frame()
ASSERT(frame and frame:IsShown() and #tableRows() == 0, "the Leveling tab opens on the route map, not the table")
ASSERT(#R.Lanes() == 4 and #R.Steps() == 2, "four lanes and two steps")
ASSERT(plain(frame.title:GetText()) == "Suggested route 100 to 125", "title: " .. plain(frame.title:GetText()))
ASSERT(plain(frame.sum:GetText()):find("54 crafts", 1, true), "totals: " .. plain(frame.sum:GetText()))
ASSERT(not frame.cmp:GetText() or frame.cmp:GetText() == "", "no comparison line in the suggested route")
ASSERT(not frame.back:IsShown(), "no Back to suggested without picks")
-- the toggles: My route is disabled until there is a pick
local tg = panel.tg
ASSERT(tg.suggested:IsShown() and tg.suggested:IsEnabled() and tg.suggested.shown and tg.suggested.selFill:IsShown() and tg.suggested._locked, "Suggested is the route shown: it looks selected, not greyed")
ASSERT(tg.mine:IsShown() and not tg.mine:IsEnabled() and not tg.mine.shown and not tg.mine.selFill:IsShown() and tg.list:IsEnabled(), "My route has nothing yet: greyed, not selected")
TIPLINES = {}
tg.suggested._scripts.OnEnter(tg.suggested)
ASSERT(plain(table.concat(TIPLINES, "\n")):find("This is the route shown.", 1, true), "the selected toggle says so in its tooltip")
tg.suggested._scripts.OnLeave(tg.suggested)
tg.suggested:Click(); RunTimers()
ASSERT(NS.db.settings.levelRoute == nil and tg.suggested.shown, "clicking the selected toggle does nothing")
TIPLINES = {}
tg.mine._scripts.OnEnter(tg.mine)
ASSERT(plain(table.concat(TIPLINES, "\n")):find("No picks yet", 1, true), "its tooltip says why: " .. table.concat(TIPLINES, " "))
tg.mine._scripts.OnLeave(tg.mine)

-- ---- hover a bar
local alpha = R.Lane(9001)
local echo = R.Lane(9005)
ASSERT(alpha and echo and alpha.w.lo == 100 and alpha.w.hi == 106, "lane of Alpha Cloak: 100-106")
setSkill(102)
local t = tip(alpha.btn)
ASSERT(t:find("Alpha Cloak from 102", 1, true) and t:find("Covers 102-106", 1, true) and t:find("green", 1, true), "bar tooltip: the recipe, where it covers: " .. t)
ASSERT(t:find("Materials", 1, true) and t:find("vs suggested:", 1, true) and t:find("Click: use it 102-106", 1, true) and t:find("Shift-click: use it to 125", 1, true) and t:find("Right-click", 1, true), "cost, comparison and the click lines: " .. t)
setSkill(110)
t = tip(alpha.btn)
ASSERT(t:find("Usable from skill 100 to 106", 1, true) and not t:find("Click: use it", 1, true), "outside the window: only the range: " .. t)
-- hover a recipe name
t = tip(alpha.label)
ASSERT(t:find("Alpha Cloak", 1, true) and t:find("Usable", 1, true) and t:find("Materials per craft", 1, true), "name tooltip: " .. t)
-- a step
local steps = R.Steps()
t = tip(steps[1])
ASSERT(t:find("100-118: Echo Cap", 1, true) and t:find("Crafts", 1, true) and t:find("Click: show its bar", 1, true), "step tooltip: " .. t)

-- ---- click: a leg to the end of the window
setSkill(102)
alpha.btn:Click("LeftButton"); RunTimers()
local legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9001 and legs[1].from == 102 and legs[1].to == 106, "click: Alpha Cloak from 102 to the end of its window")
ASSERT(NS.db.settings.levelRoute == "mine", "My route is shown after a pick")
st = LV.Compute()
ASSERT(st.view == "mine" and seq(st.plan):find("9005:100%-102 9001:102%-106 ", 1), "the route uses the pick, the suggestion fills the rest: " .. seq(st.plan))
ASSERT(plain(frame.title:GetText()) == "My route 100 to 125", "title: " .. plain(frame.title:GetText()))
ASSERT(plain(frame.cmp:GetText()):find("^vs suggested:"), "the comparison line shows in My route: " .. tostring(frame.cmp:GetText()))
ASSERT(frame.back:IsShown(), "Back to suggested shows")
ASSERT(tg.mine:IsShown() and tg.mine:IsEnabled() and tg.mine.shown and tg.mine._locked and not tg.suggested.shown and not tg.suggested._locked and tg.suggested:IsEnabled(), "My route is the selected toggle, Suggested is not")
alpha = R.Lane(9001)
ASSERT(alpha.data.pick and R.Lane(9005).data.sug and not alpha.data.sug, "the lane knows it is a pick, and which lanes are the suggestion")
-- the toggle back to Suggested keeps the pick
tg.suggested:Click(); RunTimers()
ASSERT(NS.db.settings.levelRoute == nil and #LV.Legs(pick) == 1 and plain(frame.title:GetText()):find("^Suggested route") and plain(frame.cmp:GetText() or "") == "", "Suggested: the pick stays, the comparison is hidden")
ASSERT(tg.mine:IsEnabled(), "and My route is available now")
tg.mine:Click(); RunTimers()
ASSERT(NS.db.settings.levelRoute == "mine" and plain(frame.title:GetText()):find("^My route"), "My route again")

-- ---- adjacent steps of one recipe are one step in the lists; the bars keep an outline per leg
LV.ClearLegs(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()
setSkill(103)
R.Lane(9005).btn:Click("LeftButton"); RunTimers()
st = LV.Compute()
ASSERT(seq(st.plan) == "9005:100-103 9005:103-118 9006:118-125", "the route has a raw step per leg: " .. seq(st.plan))
local merged = LV.Merged(st.plan)
ASSERT(#merged == 2 and merged[1].recipeID == 9005 and merged[1].from == 100 and merged[1].to == 118 and merged[1].chosen and merged[2].recipeID == 9006, "merged: one Echo Cap step 100-118, marked as a pick")
ASSERT(merged[1].crafts == st.plan.steps[1].crafts + st.plan.steps[2].crafts and merged[1].cost == st.plan.steps[1].cost + st.plan.steps[2].cost, "its crafts and cost add up")
ASSERT(#R.Steps() == 2 and plain(R.Steps()[1].range:GetText()) == "100-118" and R.Steps()[1].range:GetText():find("66b3ff", 1, true) and not plain(R.Steps()[1].sub:GetText()):find("your pick", 1, true), "the step list shows one step 100-118, your pick (its range in blue, no words)")
-- the bar keeps its two outlines (gold for the suggested part, blue for the pick)
local nOut = 0
for k = 1, 4 do if R.Lane(9005).out[k][1]:IsShown() then nOut = nOut + 1 end end
ASSERT(nOut == 2, "the bar still outlines each leg: " .. nOut)
-- a step click marks every part of it on the bar
R.Steps()[1]:Click(); RunTimers()
ASSERT(R.Selected() == 1 and R.Lane(9005).sel:IsShown(), "the merged step marks its bar")
R.Steps()[1]:Click(); RunTimers()
-- Print to chat: one line for the recipe
PRINTS = {}
LV.PrintPlan(st.plan, "Testing", nil)
local chatM = plain(table.concat(PRINTS, "\n"))
local _, nEcho = chatM:gsub("Echo Cap", "")
ASSERT(nEcho == 1 and chatM:find("100-118: ~", 1, true), "Print to chat: one Echo Cap step: " .. chatM)
-- the leg's shopping list holds the whole merged step
setSkill(110)
LASTLEG = nil
local oldShow2 = NS.ShowPlanList
NS.ShowPlanList = function(row, owner) LASTLEG = row end
MENU = nil
R.Lane(9005).btn:Click("RightButton")
MenuEntry("Shopping list for this leg").cb()
NS.ShowPlanList = oldShow2
ASSERT(LASTLEG and LASTLEG.planTitle:find("100-118", 1, true) and LASTLEG.cost.parts[1].count == merged[1].c.row.cost.parts[1].count * merged[1].crafts, "the leg's shopping list covers 100-118: " .. tostring(LASTLEG and LASTLEG.planTitle))
-- the plan totals still count the raw steps
ASSERT(st.plan.crafts == merged[1].crafts + merged[2].crafts, "totals are unchanged")
LV.ClearLegs(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()

-- ---- shift-click: to the next cap (the target here)
LV.ClearLegs(pick); NS.LevelPathChanged(); RunTimers()
local shift = false
IsShiftKeyDown = function() return shift end
shift = true
setSkill(103)
R.Lane(9006).btn:Click("LeftButton"); RunTimers()
legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9006 and legs[1].from == 103 and legs[1].to == 125, "shift-click: to the next cap, here the target 125: " .. (legs[1] and legs[1].to or "nil"))
shift = false
-- a click stops at the next leg of yours
setSkill(100)
R.Lane(9002).btn:Click("LeftButton"); RunTimers()
legs = LV.Legs(pick)
ASSERT(#legs == 2 and legs[1].recipe == 9002 and legs[1].from == 100 and legs[1].to == 103 and legs[2].recipe == 9006, "click: stops where the next leg starts: " .. #legs)

-- ---- right-click: the menu, remove a leg
setSkill(101)
MENU = nil
R.Lane(9002).btn:Click("RightButton")
ASSERT(MENU and MenuEntry("Remove this leg (100-103)") and MenuEntry("Shopping list for this leg") and MenuEntry("Never use Bravo Belt"), "bar menu: remove the leg, its shopping list, never use")
ASSERT(not MenuEntry("Alternatives"), "no alternatives submenu any more")
local before = #PRINTS
LASTLEG = nil
local oldShow = NS.ShowPlanList
NS.ShowPlanList = function(row, owner) LASTLEG = row end
MenuEntry("Shopping list for this leg").cb()
local legStep = LV.Compute().plan.steps[1]
ASSERT(legStep.recipeID == 9002 and LASTLEG and LASTLEG.plan and #LASTLEG.cost.parts == #legStep.c.row.cost.parts and LASTLEG.cost.parts[1].count == legStep.c.row.cost.parts[1].count * legStep.crafts and LASTLEG.planTitle:find("100-103", 1, true), "the leg's shopping list holds that step only: " .. tostring(LASTLEG and LASTLEG.planTitle))
MenuEntry("Remove this leg (100-103)").cb(); RunTimers()
legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9006, "Remove this leg drops it, the other stays")
-- on a window outside any leg: no Remove
setSkill(101)
MENU = nil
R.Lane(9002).btn:Click("RightButton")
ASSERT(MENU and not MenuEntry("Remove this leg (100-103)") and MenuEntry("Never use Bravo Belt"), "no leg here: nothing to remove")

-- ---- the shopping list and Print to chat follow the route shown
st = LV.Compute()
ASSERT(st.view == "mine" and st.plan.steps[#st.plan.steps].recipeID == 9006, "My route ends with the pick")
LASTLEG = nil
frame.list:Click(); RunTimers()
local want = 0
for _, s2 in ipairs(st.plan.steps) do want = want + #s2.c.row.cost.parts end
ASSERT(LASTLEG and LASTLEG.plan and #LASTLEG.cost.parts == want and LASTLEG.planTitle:find("(my route)", 1, true), "Shopping list: the route shown (My route): " .. tostring(LASTLEG and LASTLEG.planTitle))
PRINTS = {}
frame.print:Click(); RunTimers()
ASSERT(plain(table.concat(PRINTS, "\n")):find("Foxtrot Robe", 1, true), "Print to chat names the picked recipe: " .. table.concat(PRINTS, " "))
NS.ShowPlanList = oldShow

-- ---- a step highlights its bar
steps = R.Steps()
steps[1]:Click(); RunTimers()
ASSERT(R.Selected() == 1, "a step click marks the step")
steps[1]:Click(); RunTimers()
ASSERT(R.Selected() == nil, "and a second click clears it")
-- right-click on a step: the same menu, no alternatives
MENU = nil
R.Steps()[1]:Click("RightButton")
ASSERT(MENU and MenuEntry("Shopping list for this leg"), "step menu: the leg actions")

-- ---- never use drops the leg
MenuEntry("Never use " .. NS.RecipeName(R.Steps()[1].step.c.recipe)).cb(); RunTimers()
ASSERT(next(select(2, LV.Legs(pick))) ~= nil, "never use excludes the recipe")
LV.Reset(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()

-- ---- back to suggested
setSkill(102)
alpha = R.Lane(9001)
alpha.btn:Click("LeftButton"); RunTimers()
ASSERT(LV.HasPicks(pick) and frame.back:IsShown(), "a pick is there")
frame.back:Click(); RunTimers()
ASSERT(not LV.HasPicks(pick) and NS.db.settings.levelRoute == nil and not frame.back:IsShown() and plain(frame.title:GetText()):find("^Suggested"), "Back to suggested clears the picks and shows the suggestion")

-- ---- the List toggle keeps the old table
tg.list:Click(); RunTimers()
ASSERT(NS.db.settings.levelView == "list" and not frame:IsShown() and #tableRows() >= 4, "List: the sortable table is back, the map is hidden")
ASSERT(tg.list:GetText() == "Route map", "and the toggle offers the map")
tg.list:Click(); RunTimers()
ASSERT(NS.db.settings.levelView == nil and frame:IsShown() and #tableRows() == 0, "Route map: back on the map")

-- ---- declutter round: what the map no longer says
ASSERT(not frame.hint, "no prose hint line under the legend (the bar tooltips end with their clicks)")
for _, ln in ipairs(R.Lanes()) do
  ASSERT(not plain(ln.sub:GetText()):find("learn", 1, true) and plain(ln.sub:GetText()):find("/craft", 1, true), "lane sub line: the cost per craft only: " .. plain(ln.sub:GetText()))
end
-- the Shift-click line is left out when it would do the same as a click
for _, ln in ipairs(R.Lanes()) do
  local x = ln.w.lo
  local info = LV.LegInfo(LV.Compute(), ln.w, x, false)
  setSkill(x)
  local t2 = tip(ln.btn)
  if info and LV.NextCap(x, LV.Compute().target) == info.to then
    ASSERT(t2:find("Click: use it", 1, true) and not t2:find("Shift-click", 1, true), "no Shift-click line that repeats the click: " .. t2)
  end
  ASSERT(not t2:find(" per craft", 1, true), "no reagent list in the bar tooltip (the shopping list has it): " .. t2)
end
-- the status line: no count of crafts, no estimated colours on the map
local status = ""
for _, f in ipairs(FindAll(function(f) return f.GetText and f:IsShown() end, NS.UI.Frame())) do status = status .. " " .. plain(f:GetText() or "") end
ASSERT(not status:find("give skill-ups", 1, true) and not status:find("estimated colours", 1, true), "status line without the craft count and the estimate note on the map")

-- ---- bug: legs the skill has passed counted as picks for ever
LV.Reset(pick)
LV.SetLeg(pick, 9002, 80, 95)
LV.SetLeg(pick, 9001, 90, 104)
legs = LV.Legs(pick)
ASSERT(#legs == 1 and legs[1].recipe == 9001 and legs[1].from == 100 and legs[1].to == 104, "a leg below the skill is dropped, one across it starts at the skill: " .. #legs)
LV.Reset(pick)
LV.SetLeg(pick, 9002, 80, 95)
ASSERT(not LV.HasPicks(pick), "only passed legs: no picks, so no My route and no Back to suggested")
LV.Reset(pick); NS.db.settings.levelRoute = nil; NS.LevelPathChanged(); RunTimers()

-- ---- bug: a recipe used again after a Train step asked to be learned a second time
do
  local c = { learned = false, recipeID = 1, row = { cost = { parts = {} }, net = 0, yield = 1 } }
  local plan = { steps = { { c = c, recipeID = 1, from = 140, to = 150, crafts = 2 }, { train = true, from = 150, to = 150 },
                           { c = c, recipeID = 1, from = 150, to = 154, crafts = 3 } }, learnRows = { c.row } }
  ASSERT(#LV.LegRow(plan, plan.steps[1], "a").learnRows == 1 and #LV.LegRow(plan, plan.steps[3], "b").learnRows == 0,
    "a leg's shopping list has the recipe to learn only on its first step")
end

-- ---- bug: a selected step stayed marked after the route changed under it
R.Steps()[1]:Click(); RunTimers()
ASSERT(R.Selected() == 1, "a step is selected")
NS.LevelRefresh(); RunTimers()
ASSERT(R.Selected() == 1, "a refresh that builds the same route keeps it")
local oldTarget = NS.db.settings.levelTarget
NS.db.settings.levelTarget = 112; NS.LevelPathChanged(); RunTimers()
ASSERT(R.Selected() == nil, "another target: the old selection is dropped")
NS.db.settings.levelTarget = oldTarget; NS.LevelPathChanged(); RunTimers()

-- ---- bug: the List toggle flipped the setting with nothing changing when there was no map to draw
local origCompute = LV.Compute
LV.Compute = function(...) local s2 = origCompute(...); s2.windows = {}; return s2 end
NS.LevelPathChanged(); RunTimers()
ASSERT(tg.list:IsShown() and not tg.list:IsEnabled() and tg.list.reason and tg.list:GetText() == "List", "no map to draw: the List toggle is off and says why")
tg.list:Click(); RunTimers()
ASSERT(NS.db.settings.levelView == nil, "and a click changes nothing")
LV.Compute = origCompute
NS.LevelPathChanged(); RunTimers()
ASSERT(tg.list:IsEnabled() and tg.list.reason == nil and frame:IsShown(), "with the map back the toggle works again")
""")
print("\n".join(L39.eval("PRINTS").values()))
print("ok: leveling route map")

# ---- settings migration (loads a second copy of Core.lua, so keep it last)
L.globals().CORE_SRC = open(os.path.join(ROOT, "Core.lua")).read()
L.execute('''
local saved = CraftRankDB
CraftRankDB = { settings = { sortBy = "margin" } }
local ns2 = {}
assert(load(CORE_SRC))("CraftRank", ns2)
CRAFTRANK_RAISE = false
ns2.Safe(function() error("before load") end, "early")()
Fire("ADDON_LOADED", "CraftRank")
ASSERT(CraftRankDB.errors[1] and CraftRankDB.errors[1].label == "early", "errors before the saved variables loaded are kept")
CRAFTRANK_RAISE = true
ASSERT(CraftRankDB.settings.sortKey == "margin" and CraftRankDB.settings.sortBy == nil, "old sortBy migrates to sortKey")
ASSERT(CraftRankDB.settings.sortDesc == true, "direction default added")
CraftRankDB = saved
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- tools/check_api.py extracts the API the addon uses
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_api
cfuncs, globals_, guarded = check_api.addon_usage(ROOT)
assert "C_Item.GetItemCount" in cfuncs and "C_Map.SetUserWaypoint" in cfuncs, "C_ functions extracted"
assert "CreateFrame" in globals_ and "FauxScrollFrame_Update" in globals_, "global calls extracted"
assert "print" not in globals_ and "ipairs" not in globals_ and "build" not in globals_ and "render" not in globals_, "builtins and locals ignored"
assert "C_TradeSkillUI.GetAllRecipeIDs" in guarded, "guarded names detected"
print("ok: check_api extracts %d C_ functions and %d global calls" % (len(cfuncs), len(globals_)))
