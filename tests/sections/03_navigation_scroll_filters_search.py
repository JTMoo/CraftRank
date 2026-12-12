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

