# ---- R5.2 one-stop vendors and Pin route
L.execute(r"""
print("=== round 5: one-stop vendors")
local origWhere, origGet = NS.VendorDB.Where, NS.VendorDB.Get
local VENDORS = {
  Near  = { name = "Near",  npcID = 801, zone = "ZNear",  map = 10, x = 0.1, y = 0.1, dist = 50,   faction = "Alliance" },
  Mid   = { name = "Mid",   npcID = 802, zone = "ZMid",   map = 11, x = 0.2, y = 0.2, dist = 200,  faction = "Alliance" },
  Far   = { name = "Far",   npcID = 803, zone = "ZFar",   map = 20, x = 0.3, y = 0.3, dist = 5000, faction = "Alliance" },
  Enemy = { name = "Enemy", npcID = 804, zone = "ZEnemy", map = 10, x = 0.4, y = 0.4, dist = 10,   faction = "Horde" },
}
local SELLS = { [6] = { "Enemy", "Near", "Mid" }, [13] = { "Enemy", "Mid" }, [9] = { "Enemy", "Mid" }, [8] = { "Enemy", "Far" } }
NS.VendorDB.Get = function(id) if SELLS[id] then return { unit = 10, itemID = id, source = "Forever" } end return origGet(id) end
NS.VendorDB.Where = function(info)
  local out = {}
  for _, n in ipairs(SELLS[info.itemID] or {}) do out[#out + 1] = VENDORS[n] end
  table.sort(out, function(a, b) return a.dist < b.dist end)
  return out
end
local row = { kind = "craft", recipeID = 99998, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 6, count = 2, unit = 10, source = "Vendor" },
  { itemID = 13, count = 1, unit = 10, source = "Vendor" },
  { itemID = 9, count = 3, unit = 10, source = "Vendor" },
  { itemID = 8, count = 2, unit = 10, source = "Vendor" },
} } }
BAGS = {}
local gl = NS.ShoppingList(row, 1)
local titles = {}
for _, g in ipairs(gl.groups) do if g.kind == "vendor" then titles[#titles + 1] = g.title .. ":" .. #g.items end end
ASSERT(table.concat(titles, ",") == "Mid:3,Far:1", "the vendor selling most of the items gets one group, other faction ignored: " .. table.concat(titles, ","))

-- equal coverage: the nearer vendor wins
SELLS = { [6] = { "Far", "Mid" }, [13] = { "Far", "Mid" } }
local row2 = { kind = "craft", recipeID = 99999, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 6, count = 1, unit = 10, source = "Vendor" }, { itemID = 13, count = 1, unit = 10, source = "Vendor" } } } }
local g2 = NS.ShoppingList(row2, 1).groups
ASSERT(#g2 == 1 and g2[1].title == "Mid" and #g2[1].items == 2, "equal coverage: the nearest vendor wins")

-- only the other faction sells it: never routed to it (the item lands in the unknown-location stop)
SELLS = { [6] = { "Enemy" } }
local row3 = { kind = "craft", recipeID = 99996, itemID = 7, yield = 1, net = 5000, cost = { parts = { { itemID = 6, count = 1, unit = 10, source = "Vendor" } } } }
local g3 = NS.ShoppingList(row3, 1).groups
ASSERT(g3[1].title == "Vendor (location unknown)" and g3[1].where == nil, "no vendor of the other faction is the fallback: " .. tostring(g3[1].title))

-- Pin route
SELLS = { [6] = { "Near", "Mid" }, [13] = { "Mid" }, [9] = { "Mid" }, [8] = { "Far" } }
C_Map.CanSetUserWaypointOnMap = function() return true end
LASTPIN = nil
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
NS.ShowShoppingList(row, CraftRankFrame)
local btn = CraftRankShopFrame.pinRoute
ASSERT(btn and btn:IsEnabled() and btn:GetText() == "Pin route", "Pin route button is there and enabled")
local before = #PRINTS
btn:Click()
local out = table.concat(PRINTS, "\n", before + 1)
ASSERT(out:find("Route: 1. Mid (ZMid, ~200 yd)  2. Far", 1, true), "the planned order is printed once: " .. out)
ASSERT(LASTPIN and LASTPIN.map == 11, "the first click pins the nearest stop")
ASSERT(btn:GetText() == "Next stop", "button says Next stop while a route runs")
before = #PRINTS
btn:Click()
ASSERT(LASTPIN.map == 20 and not table.concat(PRINTS, "\n", before + 1):find("Route:", 1, true), "clicking again pins the next stop without printing the plan again")
btn:Click()
ASSERT(btn:GetText() == "Pin route" and table.concat(PRINTS, "\n"):find("Route done", 1, true), "after the last stop the route is done")

-- opening the vendor of the pinned stop moves on
btn:Click() -- starts again, pins Mid
ASSERT(LASTPIN.map == 11, "route restarts at the nearest stop")
local origGUID = UnitGUID
UnitGUID = function() return "Creature-0-0-0-0-802-0000" end
before = #PRINTS
Fire("MERCHANT_SHOW"); RunTimers()
UnitGUID = origGUID
ASSERT(LASTPIN.map == 20, "opening the pinned vendor pins the next stop")
ASSERT(table.concat(PRINTS, "\n", before + 1):find("Mid done. Next: Far.", 1, true), "chat names the next stop")
-- a vendor that is not on the route changes nothing
LASTPIN = nil
Fire("MERCHANT_SHOW"); RunTimers()
ASSERT(LASTPIN == nil, "an unrelated vendor does not move the route")
-- no stops with a location: the button is off
SELLS = { [6] = { "Enemy" } }
VENDORS.Enemy.map = nil
NS.ShowShoppingList(row3, CraftRankFrame)
ASSERT(not CraftRankShopFrame.pinRoute:IsEnabled(), "no pinnable stop: the button is disabled")
VENDORS.Enemy.map = 10
NS.HideShoppingList()
NS.VendorDB.Where, NS.VendorDB.Get = origWhere, origGet
""")
print("\n".join(L.eval("PRINTS").values()))

