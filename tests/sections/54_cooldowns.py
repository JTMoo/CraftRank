# ---- 0.22.0 Cooldowns: data, profit per day, ready state (spell, item, alts), shared Transmute group, the tab
print("=== cooldowns")
L32 = mockenv.load()
L32.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
local DB = NS.cooldownDB
local C = NS.Cooldowns

-- the data: every entry is sane, the known money makers are in it with the right skill and length
local n, groupsSeen = 0, {}
for spell, a in pairs(DB.entries) do
  n = n + 1
  ASSERT(type(a[1]) == "string" and DB.groups[a[1]] and DB.groups[a[1]][2] == a[2], "entry " .. spell .. " belongs to a group of its profession")
  ASSERT(a[4] >= 20 * 3600, "entry " .. spell .. " is a daily cooldown or longer")
  ASSERT(type(a[8]) == "string" and #a[8] > 0 and type(a[9]) == "table" and #a[9] >= 2 and #a[9] % 2 == 0, "entry " .. spell .. " has a name and input pairs")
  for i = 2, #a[9], 2 do ASSERT(a[9][i] >= 1, "entry " .. spell .. " input counts are positive") end
  ASSERT(a[6] > 0 and a[7] >= 1 and a[3] >= 0 and a[3] <= 300, "entry " .. spell .. " makes an item at a skill 0..300")
  groupsSeen[a[1]] = (groupsSeen[a[1]] or 0) + 1
end
ASSERT(n >= 12, "at least the Transmutes, Mooncloth and the Salt Shaker: " .. n)
local function entry(spell) return DB.entries[spell] end
ASSERT(entry(17187)[1] == "transmute" and entry(17187)[3] == 275 and entry(17187)[4] == 2 * 86400 and entry(17187)[2] == 171, "Transmute: Arcanite, Alchemy 275, 2 days")
ASSERT(entry(11479)[4] == 86400 and entry(11480)[4] == 2 * 86400 and entry(17560)[1] == "transmute" and entry(17566)[1] == "transmute", "Iron to Gold 1 day, Mithril 2 days, the elemental ones in the same group")
ASSERT(groupsSeen.transmute == 11, "all eleven Transmutes share one group: " .. tostring(groupsSeen.transmute))
ASSERT(entry(18560)[1] == "mooncloth" and entry(18560)[2] == 197 and entry(18560)[3] == 250 and entry(18560)[4] == 4 * 86400 and entry(18560)[11] == "Moonwell", "Mooncloth: Tailoring 250, 4 days, needs a Moonwell")
ASSERT(entry(19566)[1] == "saltshaker" and entry(19566)[2] == 165 and entry(19566)[3] == 250 and entry(19566)[4] == 3 * 86400 and entry(19566)[5] == 15846, "Salt Shaker item: Leatherworking 250, 3 days")
ASSERT(entry(19566)[9][1] == 8150 and entry(19566)[6] == 15409, "Deeprock Salt into Refined Deeprock Salt")
ASSERT(NS.RecipeItem(17187, nil) == 12958 and NS.RecipeItem(18560, nil) == 14526, "the recipe item of a Transmute (not in the bundled recipes) and of Mooncloth")

-- prices
local P = { [3575] = 200, [3577] = 1500, [3860] = 400, [6037] = 3200, [12359] = 700, [12363] = 20000, [12360] = 30000,
  [7082] = 500, [7078] = 2000, [14256] = 3000, [14342] = 12000, [8150] = 100, [15409] = 9000 }
for id, v in pairs(P) do AH[id] = v end
local function round(x) return math.floor(x + 0.5) end

-- characters: me (Alchemy 300, knows Arcanite and Iron to Gold), Bob (Alchemy 230, knows Iron to Gold), Cat (Leatherworking 255 with
-- the shaker, Tailoring 255 without the recipe), Dan (Alchemy 200, nothing learned)
PROFS = { { name = "Alchemy", line = 171, rank = 300, max = 300 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [17187] = true, [11479] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
SPELLCD = {}
C_Spell = { GetSpellCooldown = function(id) local c = SPELLCD[id]; if c then return c end return { startTime = 0, duration = 0, isEnabled = true } end }
ITEMCD = {}
C_Container = { GetItemCooldown = function(id) local c = ITEMCD[id]; if c then return c[1], c[2], 1 end return 0, 0, 1 end }
TIME = 1000; SERVERTIME = 5000000
NS.RefreshProfessions(); RunTimers()
NS.db.chars["Bob-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 230, max = 300 } }, cdKnown = { [11479] = true } }
NS.db.chars["Cat-Realm"] = { recipes = {}, professions = { { line = 165, name = "Leatherworking", rank = 255, max = 300 }, { line = 197, name = "Tailoring", rank = 255, max = 300 } },
  cdTools = { [15846] = true }, cdReady = { saltshaker = SERVERTIME + 3600 } }
NS.db.chars["Dan-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 200, max = 300 } } }
NS.db.chars["Far-Other"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }, cdKnown = { [17187] = true } }
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false

-- live read of this character: nothing running yet, both known recipes ready
NS.Prices.ClearCache()
local st = C.Compute()
local function find(rows, who, group) for _, r in ipairs(rows) do if (r.who == who or r.charKey == who) and r.group.id == group then return r end end end
local me = find(st.rows, "Jon", "transmute")
ASSERT(me and me.whoKind == "char" and me.mine and me.entry.spell == 17187, "my row: the best Transmute I know is Arcanite, not Iron to Gold")
ASSERT(NS.db.chars["Jon-Realm"].cdKnown[17187] and NS.db.chars["Jon-Realm"].cdReady.transmute == 0, "the live read stored the known spell and 'ready now'")
ASSERT(me.ready == "ready", "ready now")

-- profit per use and per day: output after the AH cut minus the inputs, divided by the days
local profit = 30000 * 0.95 - (700 + 20000)
ASSERT(me.profit and math.abs(me.profit - profit) < 1, "Arcanite profit per use " .. tostring(me.profit) .. " vs " .. profit)
ASSERT(math.abs(me.perDay - profit / 2) < 1 and me.days == 2, "profit per day = profit / 2 days")
local bob = find(st.rows, "Bob", "transmute")
ASSERT(bob and bob.entry.spell == 11479 and bob.whoKind == "char" and not bob.mine and math.abs(bob.perDay - (1500 * 0.95 - 200)) < 1, "an alt's row: Iron to Gold, 1 day")
ASSERT(find(st.rows, "Far-Other", "transmute") == nil and find(st.rows, "Far", "transmute") == nil, "a character of another realm is not pooled")
-- the shared group: one row per character, not one per Transmute
local nTrans = 0
for _, r in ipairs(st.rows) do if r.group.id == "transmute" and r.whoKind == "char" then nTrans = nTrans + 1 end end
ASSERT(nTrans == 2, "one Transmute row per character that can use one: " .. nTrans)
-- Dan has Alchemy 200 and nothing learned: nobody else is added for him, the 'needs' row is only for groups nobody can use
ASSERT(find(st.rows, "Dan-Realm", "transmute") == nil, "no row for a character who cannot use any")

-- Mooncloth: Cat has the skill but not the recipe -> 'learn' with the profit it would make; nobody else has Tailoring
local moon = nil
for _, r in ipairs(st.rows) do if r.group.id == "mooncloth" then moon = r end end
ASSERT(moon and moon.whoKind == "learn" and moon.who == "learn" and moon.holder == "Cat-Realm", "Mooncloth: Cat could learn it")
ASSERT(math.abs(moon.profit - (12000 * 0.95 - 6000)) < 1 and math.abs(moon.perDay - moon.profit / 4) < 1, "Mooncloth profit per day over 4 days")
-- Salt Shaker: Cat has it and Leatherworking 255, ready in an hour (saved alt data, absolute time)
local salt = nil
for _, r in ipairs(st.rows) do if r.group.id == "saltshaker" then salt = r end end
ASSERT(salt and salt.whoKind == "char" and salt.who == "Cat" and salt.ready == "wait" and math.abs(salt.left - 3600) < 2, "the Salt Shaker row of an alt waits an hour")
ASSERT(math.abs(salt.perDay - (15409 and (9000 * 0.95 - 100) / 3)) < 1, "Salt Shaker profit per day over 3 days")
SERVERTIME = SERVERTIME + 3601
st = C.Compute()
salt = nil
for _, r in ipairs(st.rows) do if r.group.id == "saltshaker" then salt = r end end
ASSERT(salt.ready == "ready", "the alt's timer ran out while it was logged out: ready")

-- order: profit per day, best first
local order = {}
for _, r in ipairs(st.rows) do order[#order + 1] = r.group.id .. ":" .. r.who end
ASSERT(order[1] == "transmute:Jon" and order[#order] == "transmute:Bob", "ranked by profit per day: " .. table.concat(order, ", "))

-- ready state of a running spell cooldown (recipe) and of the item (the shaker is mine now)
SPELLCD[17187] = { startTime = 900, duration = 172800, isEnabled = true }
st = C.Compute()
me = find(st.rows, "Jon", "transmute")
ASSERT(me.ready == "wait" and math.abs(me.left - 172700) < 2, "a running Transmute: ready in 2 days minus the 100 s gone: " .. tostring(me.left))
ASSERT(me.entry.spell == 17187 and NS.db.chars["Jon-Realm"].cdReady.transmute == SERVERTIME + 172700, "the end time is saved as a server time")
TIME = 1000 + 172700; SERVERTIME = SERVERTIME + 172700
SPELLCD[17187] = { startTime = 0, duration = 0, isEnabled = true }
st = C.Compute()
ASSERT(find(st.rows, "Jon", "transmute").ready == "ready", "the cooldown is over: ready")
-- the shaker in my bags, on cooldown
BAGS[15846] = 1
ITEMCD[15846] = { TIME - 3600, 3 * 86400 }
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 }, { line = 165, name = "Leatherworking", rank = 260, max = 300 } }
st = C.Compute()
local mySalt = find(st.rows, "Jon", "saltshaker")
ASSERT(mySalt and mySalt.ready == "wait" and math.abs(mySalt.left - (3 * 86400 - 3600)) < 2 and NS.db.chars["Jon-Realm"].cdTools[15846], "the shaker's item cooldown: 3 days minus the hour gone")
BAGS[15846] = nil
st = C.Compute()
ASSERT(find(st.rows, "Jon", "saltshaker") == nil or find(st.rows, "Jon", "saltshaker").ready == "wait", "without the shaker I am not offered the row afresh (the saved data keeps the old reading)")
NS.db.chars["Jon-Realm"].cdTools = {}
NS.db.chars["Jon-Realm"].cdReady.saltshaker = nil
st = C.Compute()
ASSERT(find(st.rows, "Jon", "saltshaker") == nil, "no shaker, no row for me")
ITEMCD[15846] = nil

-- a recipe cooldown seen by the profession window scan counts too (the later time wins)
NS.db.chars["Bob-Realm"].recipes[11479] = { cd = { ready = SERVERTIME + 600, length = 86400 } }
st = C.Compute()
bob = find(st.rows, "Bob", "transmute")
ASSERT(bob.ready == "wait" and math.abs(bob.left - 600) < 2, "a scanned recipe cooldown is read: " .. tostring(bob.left))
NS.db.chars["Bob-Realm"].recipes[11479] = nil
-- never read: unknown
NS.db.chars["Eve-Realm"] = { recipes = {}, professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }, cdKnown = { [11480] = true } }
st = C.Compute()
local eve = find(st.rows, "Eve", "transmute")
ASSERT(eve and eve.ready == "unknown", "an alt whose timer was never read shows unknown")
NS.db.chars["Eve-Realm"] = nil

-- missing price: the row stays, its numbers are unknown and it sorts last
AH[12363] = nil; AH[3575] = nil; NS.Prices.ClearCache()
st = C.Compute()
me = find(st.rows, "Jon", "transmute")
ASSERT(me.profit == nil and me.perDay == nil and st.stats.noprice >= 1, "no price for a material: profit unknown")
ASSERT(st.rows[#st.rows].perDay == nil, "unpriced rows go last")
AH[12363] = 20000; AH[3575] = 200; NS.Prices.ClearCache()

-- Include unlearned from all professions: every group appears, 'needs skill N' where the skill is not there
NS.db.chars["Cat-Realm"] = nil; NS.db.chars["Dan-Realm"] = nil; NS.db.chars["Bob-Realm"] = nil
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 300, max = 300 } }
NS.db.chars["Jon-Realm"].cdKnown = {}
NS.db.chars["Jon-Realm"].known = {} -- Alchemy is bundled now: the spell check stored what the character knew
SPELLS = {}
st = C.Compute()
ASSERT(#st.rows == 0 or (#st.rows == 1 and find(st.rows, "Jon-Realm", "transmute") == nil), "nobody knows anything: no character rows")
local unmet = nil
for _, r in ipairs(st.rows) do if r.group.id == "transmute" then unmet = r end end
ASSERT(unmet and unmet.whoKind == "learn" and unmet.who == "learn" and unmet.entry.skill <= 300, "Alchemy 300 and nothing learned: 'learn' with the best option")
NS.db.settings.includeUnlearned = true; NS.db.settings.unlearnedAll = true
st = C.Compute()
local kinds = {}
for _, r in ipairs(st.rows) do kinds[r.group.id] = r.who end
ASSERT(kinds.transmute == "learn" and kinds.mooncloth == "needs skill 250" and kinds.saltshaker == "needs skill 250", "all professions: needs skill N where nobody has the profession")
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 240, max = 300 } }
st = C.Compute()
unmet = nil
for _, r in ipairs(st.rows) do if r.group.id == "transmute" then unmet = r end end
ASSERT(unmet.who == "learn" and unmet.entry.skill == 225, "Alchemy 240: the best Transmute it can learn is a 225 one")
NS.db.chars["Jon-Realm"].professions = { { line = 171, name = "Alchemy", rank = 100, max = 300 } }
st = C.Compute()
for _, r in ipairs(st.rows) do if r.group.id == "transmute" then unmet = r end end
ASSERT(unmet.who == "needs skill 225", "Alchemy 100: needs skill 225 (the nearest goal): " .. unmet.who)
NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false
""")
print("\n".join(L32.eval("PRINTS").values()))

# the tab itself, clicks, menu, shopping list, the login note
L33 = mockenv.load()
L33.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local C = NS.Cooldowns
PROFS = { { name = "Alchemy", line = 171, rank = 300, max = 300 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
SPELLS = { [17187] = true }
C_SpellBook = { IsSpellKnown = function(id) return SPELLS[id] == true end }
SPELLCD = {}
C_Spell = { GetSpellCooldown = function(id) return SPELLCD[id] or { startTime = 0, duration = 0, isEnabled = true } end }
TIME = 1000; SERVERTIME = 5000000
local P = { [3575] = 200, [3577] = 1500, [12359] = 700, [12363] = 20000, [12360] = 30000, [14256] = 3000, [14342] = 12000, [8150] = 100, [15409] = 9000, [9304] = 8000, [14526] = 20000, [3860] = 400, [6037] = 3200 }
for id, v in pairs(P) do AH[id] = v end
NAMES[12360] = "Arcanite Bar"; NAMES[14342] = "Mooncloth"; NAMES[15409] = "Refined Deeprock Salt"; NAMES[3577] = "Gold Bar"
NS.RefreshProfessions(); RunTimers()
NS.db.chars["Cat-Realm"] = { recipes = {}, professions = { { line = 165, name = "Leatherworking", rank = 255, max = 300 }, { line = 197, name = "Tailoring", rank = 255, max = 300 } },
  cdTools = { [15846] = true }, cdReady = { saltshaker = SERVERTIME + 7200 } }
NS.db.settings.mode = "crafts"
SlashCmdList.CRAFTRANK("cooldowns"); RunTimers()
ASSERT(CraftRankFrame:IsShown() and NS.db.settings.mode == "cooldowns" and CraftRankCooldownPanel:IsShown(), "/crank cooldowns opens the tab")
local tab4 = CraftRankFrameTab4
ASSERT(CraftRankFrame.selectedTab == 4 and not tab4:IsEnabled() and not CraftRankLevelPanel, "the fourth tab is selected and Leveling was never built")
local function cdRows() return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f.data.kind == "cd" and f:IsShown() end, CraftRankCooldownPanel) end
local rows = cdRows()
ASSERT(#rows == 3, "three rows: Transmute (me), Salt Shaker (Cat), Mooncloth (learn): " .. #rows)
ASSERT(rows[1].data.entry.spell == 17187 and rows[1].cells.name:GetText():find("Transmute: Arcanite", 1, true), "the best per day first: Arcanite")
local function txt(f) return (f:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
ASSERT(txt(rows[1].cells.who) == "Jon" and txt(rows[1].cells.ready) == "ready", "who and ready now")
ASSERT(txt(rows[2].cells.who) == "Cat" and txt(rows[2].cells.ready) == "2h 0m", "an alt's timer: " .. txt(rows[2].cells.ready))
ASSERT(txt(rows[3].cells.who) == "learn" and txt(rows[3].cells.ready) == "-", "an unlearned recipe: 'learn', no ready")
ASSERT(rows[1].cells.profit:GetText():find("g", 1, true) and rows[1].cells.day:GetText():find("g", 1, true), "profit per use and per day are money")
ASSERT(rows[1].cells.day:GetText() ~= rows[1].cells.profit:GetText(), "per day differs from per use (2 day cooldown)")
-- greyed icon for what nobody can use yet
ASSERT(rows[3].icon._desaturated and not rows[1].icon._desaturated, "the icon of an unlearned recipe is grey")
-- columns kept minimal
ASSERT(rows[1].cells.name and rows[1].cells.who and rows[1].cells.profit and rows[1].cells.day and rows[1].cells.ready and not rows[1].cells.rank, "five columns")

-- tooltips
local function rowHover(r) r._scripts.OnEnter(r); local t = table.concat(TIPLINES, "\n"); r._scripts.OnLeave(r); return t end
local function zoneTip(r, key) local z = r.zones and r.zones[key]; z._scripts.OnEnter(z); local t = table.concat(TIPLINES, "\n"); z._scripts.OnLeave(z); return t end
local t1 = rowHover(rows[1])
ASSERT(t1:find("Transmute: Arcanite", 1, true) and t1:find("Profit per use", 1, true) and t1:find("Profit per day", 1, true) and t1:find("shared by all Transmute", 1, true), "row tooltip: profit and the shared group: " .. t1)
ASSERT(t1:find("Transmute crafts, per day:", 1, true) and t1:find("> Transmute: Arcanite", 1, true) and t1:find("Iron to Gold", 1, true), "the row tooltip lists the others of the group: " .. t1)
ASSERT(t1:find("Click: shopping list", 1, true) and t1:find("Right-click: menu", 1, true), "and names its clicks")
local t3 = rowHover(rows[3])
ASSERT(t3:find("Mooncloth", 1, true) and t3:find("Moonwell", 1, true) and t3:find("Recipe", 1, true), "an unlearned craft: where to get it and the Moonwell: " .. t3)
local t2 = rowHover(rows[2])
ASSERT(t2:find("Ready in", 1, true) and t2:find("2h 0m", 1, true), "ready in the tooltip")
ASSERT(zoneTip(rows[1], "profit"):find("Click: shopping list", 1, true), "zones end with the click")
ASSERT(zoneTip(rows[1], "day"):find("One use every 2 days", 1, true), "the Profit/day zone says the length")
ASSERT(zoneTip(rows[1], "ready"):find("Ready", 1, true) and zoneTip(rows[1], "who"):find("Jon", 1, true), "ready and who zones")

-- click: shopping list for one use (a pseudo craft row), click again closes it
rows[1]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and rows[1].sel:IsShown(), "a click opens the shopping list and marks the row")
local list = NS.CurrentShoppingList()
ASSERT(list and list.crafts == 1 and list.row.recipeID == 17187 and list.row.kind == "craft", "for one use of the craft")
ASSERT(FindByText(CraftRankShopFrame, "Thorium Bar") or FindByText(CraftRankShopFrame, "item:12359"), "with its materials")
rows[1]:Click(); RunTimers()
ASSERT(not CraftRankShopFrame:IsShown() and not rows[1].sel:IsShown(), "a second click closes it")
rows[3]:Click(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown() and NS.CurrentShoppingList().learn and NS.CurrentShoppingList().learn.itemID == 14526, "an unlearned recipe opens with the recipe to learn first")

-- menu
MENU = nil
rows[1]:Click("RightButton")
ASSERT(MENU and MENU.owner == rows[1] and MenuEntry("Shopping list") and MenuEntry("Put in AH search box") and MenuEntry("Link in chat"), "right-click: the menu")
ASSERT(MenuEntry("Put in AH search box").enabled == false and MenuEntry("Put in AH search box").tooltip, "no AH: disabled with a reason")
ASSERT(not MenuEntry("Pin trainer") and not MenuEntry("Pin vendor"), "a learned craft has no pins")
MenuEntry("Link in chat").cb()
MENU = nil
rows[3]:Click("RightButton")
local pin
for _, e in ipairs(MENU.entries) do if e.text and e.text:find("^Pin ") then pin = e end end
ASSERT(pin, "an unlearned recipe's menu pins where to get it: " .. table.concat((function() local t = {} for _, e in ipairs(MENU.entries) do t[#t + 1] = tostring(e.text) end return t end)(), ", "))
MENU = nil
rows[2]:Click("RightButton")
ASSERT(MenuEntry("Shopping list").enabled ~= false, "a priced row has a shopping list entry")
MenuEntry("Shopping list").cb(); RunTimers()
ASSERT(CraftRankShopFrame:IsShown(), "from the menu too")

-- sorting
local heads = {}
for _, h in ipairs(FindAll(function(f) return f.arrow ~= nil end, CraftRankCooldownPanel)) do heads[h.text:GetText()] = h end
ASSERT(heads["Cooldown"] and heads["Who"] and heads["Profit/use"] and heads["Profit/day"] and heads["Ready"], "five sortable headers")
ASSERT(heads["Profit/day"].arrow:IsShown() and not heads["Who"].arrow:IsShown(), "the ranking column shows the sort arrow by default")
heads["Ready"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortKey == "ready" and NS.db.settings.cdSortDesc == false and rows[1].data.who == "Jon" and rows[2].data.who == "Cat" and rows[3].data.whoKind == "learn", "Ready: ready now first, then the least time, then those without a timer")
heads["Ready"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortDesc == true and rows[1].data.whoKind == "learn" or rows[1].data.who == "Cat", "again: reversed")
heads["Who"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortKey == "who" and NS.db.settings.cdSortDesc == false, "Who sorts A to Z first")
heads["Profit/day"]:Click()
rows = cdRows()
ASSERT(NS.db.settings.cdSortKey == "day" and NS.db.settings.cdSortDesc == true and rows[1].data.entry.spell == 17187, "Profit/day: best first")
heads["Profit/day"]._scripts.OnEnter(heads["Profit/day"])
ASSERT(table.concat(TIPLINES, " "):find("Click: sort", 1, true), "header tooltip names the click")

-- tab switching leaves nothing behind
CraftRankFrameTab1:Click(); RunTimers()
ASSERT(NS.db.settings.mode == "crafts" and not CraftRankCooldownPanel:IsShown(), "back to Crafts hides the Cooldowns panel")
CraftRankFrameTab3:Click(); RunTimers()
ASSERT(CraftRankLevelPanel:IsShown() and not CraftRankCooldownPanel:IsShown(), "Leveling and Cooldowns never show together")
CraftRankFrameTab4:Click(); RunTimers()
ASSERT(CraftRankCooldownPanel:IsShown() and not CraftRankLevelPanel:IsShown(), "and back")
ASSERT(FindByText(CraftRankFrame, "3 cooldowns") and FindByText(CraftRankFrame, "1 ready"), "the status line counts them")
CraftRankFrameTab1:Click(); RunTimers()

-- events keep the saved timer: a cast starts the cooldown, the end time is stored, a logout reads once more
SPELLCD[17187] = { startTime = 1000, duration = 172800, isEnabled = true }
Fire("SPELL_UPDATE_COOLDOWN"); RunTimers()
ASSERT(NS.db.chars["Jon-Realm"].cdReady.transmute == SERVERTIME + 172800, "SPELL_UPDATE_COOLDOWN stores the end time")
SPELLCD[17187] = { startTime = 500, duration = 172800, isEnabled = true }
Fire("PLAYER_LOGOUT")
ASSERT(NS.db.chars["Jon-Realm"].cdReady.transmute == SERVERTIME + 172800 - 500, "logout reads it once more: " .. tostring(NS.db.chars["Jon-Realm"].cdReady.transmute - SERVERTIME))
NS.db.settings.mode = "cooldowns"; CraftRankFrame:Show(); RunTimers()
SPELLCD[17187] = nil
Fire("SPELL_UPDATE_COOLDOWN"); RunTimers()
ASSERT(FindByText(CraftRankCooldownPanel, "ready") ~= nil, "the open tab follows a cooldown that ended")

-- login note: reuses the Cooldown note setting; only for my own ready cooldown with a profit
NS.db.settings.mode = "crafts"
PRINTS = {}
NS.AnnounceCooldowns()
local note = table.concat(PRINTS, "\n")
ASSERT(note:find("Cooldown ready:", 1, true) and note:find("Transmute: Arcanite", 1, true) and note:find("profit per craft", 1, true), "the login note names the ready cooldown: " .. note)
NS.db.settings.cooldownNote = false
PRINTS = {}
NS.AnnounceCooldowns()
ASSERT(#PRINTS == 0, "the note is off with the setting")
NS.db.settings.cooldownNote = true
SPELLCD[17187] = { startTime = 1000, duration = 172800, isEnabled = true }
Fire("PLAYER_LOGOUT")
PRINTS = {}
NS.AnnounceCooldowns()
ASSERT(#PRINTS == 0, "nothing ready (Cat's shaker is not mine): no note: " .. table.concat(PRINTS, "|"))

-- the market scan keeps the items of the tab
local rel = NS.Market.Relevant(true)
ASSERT(rel[12363] and rel[15409] and rel[15846] and rel[14526], "the market scan tracks inputs, results, the tool and recipe items")
""")
print("\n".join(L33.eval("PRINTS").values()))

