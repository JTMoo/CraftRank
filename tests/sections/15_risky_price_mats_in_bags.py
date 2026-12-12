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

