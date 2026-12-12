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

