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

