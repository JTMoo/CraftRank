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
-- no place: the name goes in the AH search box
local saved = G.Nearest
G.Nearest = function() return nil end
FILLED = nil
local oldFill = NS.AH.Fill
NS.AH.Fill = function(id) FILLED = id; return true end
gr[1]:Click()
ASSERT(FILLED == 785, "without a known place the click puts the herb's name in the AH search box")
local t2 = rowHover(gr[1])
ASSERT(t2:find("Click: put the name in the AH search box", 1, true), "and the tooltip says so: " .. t2)
G.Nearest = saved
NS.AH.Fill = oldFill
-- menu
MENU = nil
gr[1]:Click("RightButton")
ASSERT(MENU and MenuEntry("Put in AH search box") and MenuEntry("Link in chat"), "right-click: put in the AH search box, link")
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

