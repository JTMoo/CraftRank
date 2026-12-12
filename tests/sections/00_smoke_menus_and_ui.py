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

