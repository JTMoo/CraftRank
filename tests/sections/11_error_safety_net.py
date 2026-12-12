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
