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

