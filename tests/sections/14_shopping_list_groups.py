# ---- R3.4 shopping list groups
L.execute('''
print("=== round 3: shopping list groups")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"
frame:Show(); NS.RefreshUI()
local origGet, origWhere = NS.VendorDB.Get, NS.VendorDB.Where
NS.VendorDB.Get = function(id)
  if id == 13 then return { unit = 10, vendor = "Ann", zone = "Darnassus", npcID = 77 } end
  return origGet(id)
end
NS.VendorDB.Where = function(info)
  return { { name = info.vendor or "Jon", zone = info.zone or "Ironforge", npcID = info.npcID or 5, map = 1, x = 0.5, y = 0.5 } }
end
local row = { kind = "craft", recipeID = 99999, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 5, count = 2, unit = 100, source = "AH" },      -- Bronze Bar is cheaper to buy than to make
  { itemID = 6, count = 1, unit = 20, source = "Vendor" },   -- Thread, vendor Jon
  { itemID = 13, count = 3, unit = 10, source = "Vendor" },  -- Flour, vendor Ann
  { itemID = 1, count = 1, unit = 50, source = "AH" },
  { itemID = 3, count = 2, unit = 60, source = "Craft", sub = { yield = 1, crafters = { "Jon" }, mine = true, parts = {
    { itemID = 2, count = 1, unit = 40, source = "AH" } } } },
  { itemID = 4, count = 1, unit = 70, source = "Craft", sub = { yield = 1, crafters = { "Jon" }, mine = true, parts = {
    { itemID = 9, count = 1, unit = 60, source = "Craft", sub = { yield = 1, crafters = { "Jon" }, mine = true, parts = {
      { itemID = 2, count = 2, unit = 40, source = "AH" } } } } } } },
} } }
BAGS[1] = 5
local list = NS.ShoppingList(row, 1)
local kinds = {}
for _, g in ipairs(list.groups) do kinds[#kinds + 1] = g.kind .. ":" .. g.title end
ASSERT(table.concat(kinds, ",") == "ah:Auction house,vendor:Ann,vendor:Jon,craft:Craft first,owned:Already in your bags",
  "groups in order: AH, vendors by cost, craft, owned (" .. table.concat(kinds, ",") .. ")")
local function ids(g) local out = {} for _, e in ipairs(g.items) do out[#out + 1] = e.itemID end return table.concat(out, ",") end
ASSERT(ids(list.groups[1]) == "5,2", "AH group holds the AH-cheaper Bronze Bar and Tin Ore, not Bronze materials: " .. ids(list.groups[1]))
ASSERT(ids(list.groups[2]) == "13" and list.groups[2].zone == "Darnassus" and list.groups[2].cost == 30, "vendor group Ann with zone and cost")
ASSERT(ids(list.groups[4]) == "9,3,4", "craft steps deepest first: " .. ids(list.groups[4]))
ASSERT(ids(list.groups[5]) == "1", "owned materials sit in their own group")
ASSERT(list.groups[1].cost == 200 + 4 * 40, "AH group cost adds up")

-- panel shows the same order
NS.ShowShoppingList(row, frame)
local panel = CraftRankShopFrame
local function lineTexts()
  local out = {}
  for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if ln:IsShown() then out[#out + 1] = (ln.cells.item:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", "")) end
  end
  return out
end
local lines = lineTexts()
local function at(text) for i, l in ipairs(lines) do if l:find(text, 1, true) then return i end end end
ASSERT(at("Auction house") < at("Ann") and at("Ann") < at("Jon") and at("Jon") < at("Craft 1x"), "panel order: AH, vendors, craft steps")
ASSERT(at("Flour") == at("Ann") + 1 and at("Craft 1x Essence B") < at("Craft 2x Copper Bar"), "items sit under their group, deepest craft first")
ASSERT(at("Already have: Copper Ore") > at("Jon") and at("Already have: Copper Ore") < at("Craft 1x"), "covered lines collapse into one grey line before the craft steps")
ASSERT(at("Craft first") == nil and at("Already in your bags") == nil, "no extra group headers for crafts or owned items")

-- vendor headers and their items pin the vendor
local pinned
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pinned = w.name end
local function click(text)
  for _, ln in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if ln:IsShown() and ln.cells.item:GetText():find(text, 1, true) then ln._scripts.OnClick(ln, "LeftButton"); return true end
  end
end
pinned = nil; click("Ann")
ASSERT(pinned == "Ann", "clicking a vendor header pins that vendor")
pinned = nil; click("Flour")
ASSERT(pinned == "Ann", "clicking an item under a vendor pins that vendor")
pinned = nil; click("Auction house")
ASSERT(pinned == nil, "AH header does not pin")
NS.VendorDB.Pin = origPin

-- Print to chat uses the same groups in the same order
local before = #PRINTS
NS.PrintShoppingList(list)
local out = table.concat(PRINTS, "\\n", before + 1)
local function pos(text) return out:find(text, 1, true) end
ASSERT(pos("AH: ") < pos("Vendor Ann (Darnassus)") and pos("Vendor Ann (Darnassus)") < pos("Vendor Jon (Ironforge)")
  and pos("Vendor Jon (Ironforge)") < pos("Craft first: "), "print order matches the panel: " .. out)
ASSERT(pos("link5") < pos("Vendor Ann"), "the AH-bought Bronze Bar is printed on the AH line")
ASSERT(pos("1x Essence B") < pos("2x Copper Bar"), "print lists the craft steps deepest first")
ASSERT(not out:find("Already in your bags", 1, true) and select(2, out:gsub("\\n", "")) + 1 <= 6, "at most 6 lines, nothing about owned items: " .. out)

-- fully covered list: no buy groups
BAGS[5] = 2; BAGS[6] = 1; BAGS[13] = 3; BAGS[2] = 9; BAGS[3] = 2; BAGS[4] = 1
local full = NS.ShoppingList(row, 1)
ASSERT(#full.groups == 1 and full.groups[1].kind == "owned" and full.buyCost == 0, "nothing to buy: only the owned group remains")
BAGS = {}
NS.VendorDB.Get, NS.VendorDB.Where = origGet, origWhere
NS.HideShoppingList()
''')
print("\n".join(L.eval("PRINTS").values()))

