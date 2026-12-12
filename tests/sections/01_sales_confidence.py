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

