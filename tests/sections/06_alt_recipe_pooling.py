# ---- R2.3 alt recipe pooling
L.execute('''
print("=== round 2: alts")
local s = NS.db.settings
s.mode = "crafts"; s.includeUnlearned = false; s.hideRare = false; s.profFilter = ""; s.useSubCrafts = true
s.sortKey, s.sortDesc = "profit", true
local frame = CraftRankFrame
local mine = NS.CharKey()
NS.db.chars["Bob-Realm"] = { recipes = {
  [108] = { name = "Weave Thread", profession = "Tailoring", output = 6, qtyMin = 1, qtyMax = 1, learned = true,
            reagents = { { items = { 13 }, count = 1 } } },
  [109] = { name = "Alt Potion", profession = "Alchemy", output = 10, qtyMin = 1, qtyMax = 1, learned = true,
            reagents = { { items = { 9 }, count = 1 } } },
} }
NS.db.chars["Eve-Otherrealm"] = { recipes = {
  [110] = { name = "Far Away", profession = "Cooking", output = 13, qtyMin = 1, qtyMax = 1, learned = true,
            reagents = { { items = { 1 }, count = 1 } } },
} }
local function find(rows, id) for _, r in ipairs(rows) do if r.recipeID == id then return r end end end
-- off: alts ignored
s.useAlts = false
local rows = NS.Rank()
ASSERT(not find(rows, 109) and not find(rows, 108), "alts ignored when the setting is off")
local gadgetOff = find(rows, 104)
-- on: same realm alts count, other realm does not
s.useAlts = true
rows = NS.Rank()
local alt = find(rows, 109)
ASSERT(alt and alt.col3 == "Alchemy (Alt)" and alt.crafters[1] == "Bob" and alt.mine == false, "alt recipe listed with (Alt) in the profession column")
ASSERT(not find(rows, 110), "characters on other realms are not used")
ASSERT(find(rows, 104).mine == true and not find(rows, 104).col3:find("Alt", 1, true), "own recipes keep a plain profession")
local gadget = find(rows, 104)
local thread
for _, p in ipairs(gadget.cost.parts) do if p.itemID == 6 then thread = p end end
ASSERT(thread and thread.source == "Craft" and thread.sub.crafters[1] == "Bob" and thread.sub.mine == false, "sub-craft of an alt recipe is used")
ASSERT(gadget.profit > gadgetOff.profit, "cheaper alt sub-craft raises the profit")
-- UI: dropdown lists the alt profession, tooltip names the crafter
NS.RefreshUI()
local dd
for _, f in ipairs(ALL) do if f._kind == "DropdownButton" then dd = f end end
local labels = {}
for _, e in ipairs(OpenMenu(dd)) do labels[#labels + 1] = e.text end
ASSERT(table.concat(labels, ","):find("Alchemy", 1, true) and table.concat(labels, ","):find("Tailoring", 1, true), "profession filter includes alt professions")
s.profFilter = "Alchemy"; NS.RefreshUI()
local shown = {}
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
  if type(rf.data) == "table" then shown[#shown + 1] = rf end
end
ASSERT(#shown == 1 and shown[1].data.recipeID == 109 and shown[1].cells.prof:GetText() == "Alchemy (Alt)", "filtering by an alt profession works")
shown[1]._scripts.OnEnter(shown[1])
ASSERT(table.concat(TIPLINES, "\\n"):find("Alchemy | Bob (alt)", 1, true), "tooltip names the profession and the alt crafter")
s.profFilter = ""; NS.RefreshUI()
-- shopping list notes who crafts the sub-craft
local steps = NS.ShoppingList(gadget, 2).steps
local threadStep
for _, st in ipairs(steps) do if st.itemID == 6 then threadStep = st end end
ASSERT(threadStep and threadStep.crafters[1] == "Bob" and threadStep.mine == false, "shopping list step knows the crafter")
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
  if type(rf.data) == "table" and rf.data.recipeID == 104 then rf:Click("LeftButton") end
end
ASSERT(FindByText(CraftRankShopFrame, "x Weave Thread (Bob)") ~= nil, "shopping list shows the crafting alt")
local before = #PRINTS
NS.PrintShoppingList(NS.ShoppingList(gadget, 2))
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("Weave Thread (Bob)", 1, true), "printed list names the crafter")
NS.HideShoppingList()
-- /crank chars and forget
before = #PRINTS
SlashCmdList.CRAFTRANK("chars")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("Bob-Realm: 2 recipes", 1, true) and out:find("(this character)", 1, true), "/crank chars lists characters with counts")
ASSERT(out:find("Eve-Otherrealm: not used", 1, true), "/crank chars flags unused characters")
SlashCmdList.CRAFTRANK("forget bob")
ASSERT(NS.db.chars["Bob-Realm"] == nil, "/crank forget drops a character")
ASSERT(not find(NS.Rank(), 109), "forgotten alt no longer ranks")
before = #PRINTS
SlashCmdList.CRAFTRANK("forget " .. mine:lower())
ASSERT(NS.db.chars[mine] ~= nil and table.concat(PRINTS, "\\n", before + 1):find("/crank reset", 1, true), "cannot forget the current character")
NS.db.chars["Eve-Otherrealm"] = nil
''')
