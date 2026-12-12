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
