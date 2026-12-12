# ---- 0.22.1 event vendors: an NPC that only exists during a game event is never suggested outside it
print("=== event vendors")
import calendar as _cal, datetime as _dt
def _ts(y, m, d, h=0):
    return _cal.timegm(_dt.datetime(y, m, d, h).timetuple())
L34 = mockenv.load()
L34.globals().T_START = _ts(2020, 6, 1)
L34.globals().T_START2 = _ts(2020, 12, 20)
L34.globals().T_INSIDE = _ts(2026, 6, 5, 12)
L34.globals().T_BEFORE = _ts(2026, 5, 31, 12)
L34.globals().T_MARGIN = _ts(2026, 6, 1, 12)
L34.globals().T_AFTER = _ts(2026, 6, 12, 12)
L34.globals().T_NEWYEAR = _ts(2027, 1, 2, 12)
L34.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
Fire("PLAYER_LOGIN"); RunTimers()
CRAFTRANK_RAISE = true
local EV = NS.Events

-- test data: 901 yearly with a date (10 days), 902 scripted (no schedule), 903 yearly across New Year (20 days)
NS.eventDB.events[901] = { "Test Fair", 9901, T_START, 525600, 14400 }
NS.eventDB.events[902] = { "Scripted Show", 0, nil, 525600, 1 }
NS.eventDB.events[903] = { "Winter Test", 9903, T_START2, 525600, 28800 }
NS.eventDB.npc[950001] = { 901 }
NS.eventDB.npc[950002] = { 902 }
NS.eventDB.npc[950005] = { 903 }
NS.eventDB.pair[950100] = { [950003] = 901 }
NS.eventDB.pair[950101] = { [950003] = 901 }
local V = NS.vendorDB
V.items[950010] = { 100, 1, 0, 0, 0, 950001 }                  -- only the event vendor sells it
V.items[950011] = { 100, 1, 0, 0, 0, 950001, 950004 }          -- the event vendor and an ordinary one
V.items[950012] = { 100, 1, 0, 0, 0, 950002 }                  -- scripted event
V.items[950013] = { 100, 1, 0, 0, 0, 950005 }                  -- across New Year
V.items[950100] = { 100, 1, 0, 0, 0, 950003 }                  -- ordinary vendor, the item is sold during the event only
V.items[950101] = { 100, 1, 0, 0, 0, 950003, 950004 }
V.npcs[950001] = { "Fair Vendor", nil, 10, 35, 0 }
V.npcs[950002] = { "Show Vendor", nil, 10, 36, 0 }
V.npcs[950003] = { "Heart Vendor", nil, 10, 37, 0 }
V.npcs[950004] = { "Plain Vendor", nil, 10, 80, 0 }
V.npcs[950005] = { "Snow Vendor", nil, 10, 38, 0 }
for id, n in pairs({ [950010] = "Fair Token", [950011] = "Fair Ribbon", [950012] = "Show Rocket", [950013] = "Snow Globe", [950100] = "Love Gift", [950101] = "Plain Gift" }) do
  NAMES[id] = n; AH[id] = 900
end
local function names(list) local o = {} for _, w in ipairs(list) do o[#o + 1] = w.name end return table.concat(o, ",") end
local function setTime(t) SERVERTIME = t; EV.Invalidate(); TIME = (TIME or 0) + 10 end

-- ---- outside the event: not there, nothing falls back to it
setTime(T_BEFORE)
ASSERT(EV.Active(901) == false, "Test Fair is off before its date")
ASSERT(NS.VendorDB.Get(950010) == nil and NS.VendorDB.GetShared(950010) == nil, "an item only an event vendor sells has no vendor outside the event")
ASSERT(NS.VendorDB.EventOnly(950010) == "Test Fair", "and says which event: " .. tostring(NS.VendorDB.EventOnly(950010)))
local g = NS.VendorDB.Get(950011)
ASSERT(g and #g.npcs == 1 and g.npcs[1] == 950004, "the ordinary vendor stays, the event vendor is dropped")
ASSERT(names(NS.VendorDB.Where(g)) == "Plain Vendor", "Where lists only the vendor that is there: " .. names(NS.VendorDB.Where(g)))
ASSERT(names(NS.VendorDB.Where({ itemID = 950010, source = "Forever", npcs = { 950001, 950004 } })) == "Plain Vendor", "Where drops an event NPC from any list (trainers, drops too)")
ASSERT(NS.VendorDB.Get(950012) == nil, "a scripted event without a schedule is never on by the dates")
ASSERT(NS.Prices.Vendor(950010) == nil, "no vendor price as a material")
-- the item an ordinary vendor sells only during an event
ASSERT(NS.VendorDB.Get(950100) == nil and NS.VendorDB.EventOnly(950100) == "Test Fair", "an item sold only during the event has no vendor outside it")
local g2 = NS.VendorDB.Get(950101)
ASSERT(g2 and #g2.npcs == 1 and g2.npcs[1] == 950004, "the pair rule drops the event item at the vendor: others stay")

-- flips and the cheapest cost
local function flipFor(id)
  for _, r in ipairs((NS.RankFlips({ id }))) do if r.itemID == id then return r end end
end
ASSERT(flipFor(950010) == nil and flipFor(950012) == nil, "no vendor flip for an event vendor outside its event")
local f11 = flipFor(950011)
ASSERT(f11 and f11.where[1].name == "Plain Vendor" and #f11.where == 1, "the flip names the vendor that is there, not the event one")
local all = NS.RankFlips()
for _, r in ipairs(all) do ASSERT(r.itemID ~= 950010 and r.itemID ~= 950012 and r.itemID ~= 950100, "the full flip list never holds an event item: " .. r.itemID) end
local tip = NS.TipInfo(950010)
ASSERT(not tip or not tip.vendor, "no vendor line on the item tooltip outside the event")

-- Common items: sellers that are event NPCs are left out
local K = NS.vendorKinds
K.common[950020] = { 950001, 950004, 950002 }
K.npcKind[950004] = 1
local c = NS.VendorDB.Common(950020)
ASSERT(c and c.total == 1 and c.sellers[1] == 950004, "Common keeps only the vendor that is there")
K.common[950021] = { 950001, 950002 }
ASSERT(NS.VendorDB.Common(950021) == nil, "Common is nil when only event vendors sell it")

-- a craft whose material only the event vendor sells cheaply: the cost falls back to the AH, never the event vendor
RECIPES[190] = { name = "Fair Gadget", out = 7, r = { { 950010, 1 }, { 950011, 1 } } }
PROFESSION = "Testing"
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
local function craftRow()
  for _, r in ipairs((NS.Rank())) do if r.recipeID == 190 then return r end end
end
local row = craftRow()
local function srcOf(row, id) for _, p in ipairs(row.cost.parts) do if p.itemID == id then return p end end end
ASSERT(row and srcOf(row, 950010).source == "AH" and srcOf(row, 950011).source == "Vendor", "outside the event: the token costs the AH price, the ribbon its ordinary vendor")
local list = NS.ShoppingList(row, 1)
local stops = {}
for _, gr in ipairs(list.groups) do if gr.kind == "vendor" then stops[#stops + 1] = gr.title end end
ASSERT(table.concat(stops, ",") == "Plain Vendor", "shopping list: one vendor stop, the one that is there: " .. table.concat(stops, ","))
for _, gr in ipairs(list.groups) do
  for _, m in ipairs(gr.items) do
    for _, w in ipairs(m.where or {}) do ASSERT(w.npcID ~= 950001 and w.npcID ~= 950002, "no stop or pin target is an event NPC outside the event") end
  end
end

-- a pin at an event NPC is refused
C_Map.CanSetUserWaypointOnMap = function() return true end
C_Map.SetUserWaypoint = function(p) LASTPIN = p end
UiMapPoint = { CreateFromCoordinates = function(m, x, y) return { map = m, x = x, y = y } end }
LASTPIN = nil
ASSERT(NS.VendorDB.Pin({ npcID = 950001, name = "Fair Vendor", map = 10, x = 0.3, y = 0.3 }, "t") == false and LASTPIN == nil, "Pin refuses an event NPC that is not there")

-- own visits to an event vendor do not count outside the event (old visits without an NPC id are found by name)
NS.db.vendorItems[950010] = { price = 80, vendor = "Fair Vendor", npcID = 950001, zone = "Z", limited = false }
ASSERT(NS.VendorDB.Get(950010) == nil, "a saved visit to the event vendor is ignored outside the event")
NS.db.vendorItems[950010] = { price = 80, vendor = "Fair Vendor", zone = "Z", limited = false }
ASSERT(NS.VendorDB.Get(950010) == nil, "also an old visit without an NPC id (found by name)")
NS.db.vendorItems[950010] = nil

-- ---- during the event
setTime(T_INSIDE)
ASSERT(EV.Active(901) == true, "Test Fair is on inside its dates")
local on = NS.VendorDB.Get(950010)
ASSERT(on and on.npcs[1] == 950001, "the event vendor is back during the event")
ASSERT(names(NS.VendorDB.Where(on)) == "Fair Vendor (Test Fair)", "named with its event: " .. names(NS.VendorDB.Where(on)))
ASSERT(NS.VendorDB.EventOnly(950010) == nil, "nothing is missing during the event")
ASSERT(flipFor(950010) ~= nil, "the flip is there during the event")
ASSERT(NS.VendorDB.Get(950100) ~= nil, "the pair rule lets the event item through during the event")
ASSERT(#NS.VendorDB.Get(950101).npcs == 2, "both vendors sell the gift during the event")
c = NS.VendorDB.Common(950020)
ASSERT(c and c.total == 2, "Common counts the event vendor during the event: " .. tostring(c and c.total))
row = craftRow()
ASSERT(srcOf(row, 950010).source == "Vendor", "the token costs the event vendor's price during the event")
list = NS.ShoppingList(row, 1)
stops = {}
for _, gr in ipairs(list.groups) do if gr.kind == "vendor" then stops[#stops + 1] = gr.title end end
table.sort(stops)
ASSERT(table.concat(stops, ",") == "Fair Vendor (Test Fair)", "(the event vendor sells both: one stop) the stops include the event vendor during the event: " .. table.concat(stops, ","))
ASSERT(NS.VendorDB.Pin({ npcID = 950001, name = "Fair Vendor", map = 10, x = 0.3, y = 0.3 }, "t") == true, "the pin works during the event")
-- own visit counts during the event
NS.db.vendorItems[950010] = { price = 80, vendor = "Fair Vendor", npcID = 950001, zone = "Z", limited = false }
local you = NS.VendorDB.Get(950010)
ASSERT(you and you.source == "you" and you.unit == 80, "own visit during the event")
NS.db.vendorItems[950010] = nil

-- schedule edges: one day margin at both ends, and a yearly event across New Year
setTime(T_MARGIN)
ASSERT(EV.Active(901) == false, "the first day is inside the margin: off")
setTime(T_AFTER)
ASSERT(EV.Active(901) == false, "after the end: off")
setTime(T_NEWYEAR)
ASSERT(EV.Active(903) == true and NS.VendorDB.Get(950013) ~= nil, "a yearly event that crosses New Year is on in January")
setTime(T_BEFORE)
ASSERT(EV.Active(903) == false, "and off in May")

-- ---- the calendar (C_Calendar), read only
local function calendar(holidayToday, otherHoliday)
  local today = { year = 2026, month = 5, monthDay = 31 }
  C_DateAndTime = { GetCurrentCalendarTime = function() return today end }
  C_Calendar = {
    GetMonthInfo = function() return { month = 5, year = 2026, numDays = 31 } end,
    GetNumDayEvents = function(off, day)
      local n = 0
      if day == 31 and holidayToday then n = n + 1 end
      if day == 10 and otherHoliday then n = n + 1 end
      return n
    end,
    GetDayEvent = function(off, day, i)
      if day == 31 and holidayToday then return { eventID = holidayToday, title = "Today", calendarType = "HOLIDAY" } end
      return { eventID = 12345, title = "Other", calendarType = "HOLIDAY" }
    end,
  }
end
setTime(T_BEFORE) -- the dates say off
calendar(9901, false)
EV.Invalidate()
ASSERT(EV.Active(901) == true and select(2, EV.Active(901)) == "calendar", "the calendar lists the holiday today: on, even when the dates say off")
ASSERT(NS.VendorDB.Get(950010) ~= nil, "and the vendor is back")
calendar(false, 12345)
EV.Invalidate()
ASSERT(EV.Active(901) == false and select(2, EV.Active(901)) == "calendar", "a calendar that carries holidays but not this one: off")
setTime(T_INSIDE) -- the dates say on, the calendar (with holidays) says no
ASSERT(EV.Active(901) == false, "a readable calendar without the holiday overrides the dates")
calendar(false, false) -- a calendar without any holiday proves nothing: the dates decide
EV.Invalidate()
ASSERT(EV.Active(901) == true and select(2, EV.Active(901)) == "schedule", "a calendar without holidays falls back to the dates")
C_Calendar, C_DateAndTime = nil, nil
EV.Invalidate()

-- ---- seen this session overrides everything
setTime(T_BEFORE)
ASSERT(NS.VendorDB.Get(950010) == nil and NS.VendorDB.Get(950012) == nil, "off before the visit")
MerchantFrame = CreateFrame("Frame", "MerchantFrame"); MerchantFrame:Show()
local origGUID, origName = UnitGUID, UnitName
UnitGUID = function() return "Creature-0-0-0-0-950001-0000" end
UnitName = function() return "Fair Vendor" end
MERCH = { { id = 950010, price = 80, stackCount = 1, numAvailable = -1 } }
Fire("MERCHANT_SHOW"); RunTimers()
local seen = NS.VendorDB.Get(950010)
ASSERT(seen and seen.source == "you" and seen.unit == 80, "you opened the event vendor this session: it is there whatever the dates say")
ASSERT(NS.VendorDB.Get(950011) and NS.VendorDB.Get(950011).npcs[1] == 950001, "and the shared data names it for its other items")
ASSERT(NS.VendorDB.Get(950012) == nil, "other event NPCs are unaffected")
-- a new session (the saved visit stays, the sighting does not)
EV.ResetSeen(); UnitGUID, UnitName = origGUID, origName
ASSERT(NS.VendorDB.Get(950010) == nil, "the saved visit alone proves nothing next session")
-- the event item of an ordinary vendor, seen on its shelf
UnitGUID = function() return "Creature-0-0-0-0-950003-0000" end
UnitName = function() return "Heart Vendor" end
MERCH = { { id = 950100, price = 100, stackCount = 1, numAvailable = -1 } }
ASSERT(NS.VendorDB.Get(950100) == nil, "before: the gift is off the shelf")
Fire("MERCHANT_SHOW"); RunTimers()
ASSERT(NS.VendorDB.Get(950100) ~= nil, "the gift was on the shelf this session: it counts")
UnitGUID, UnitName = origGUID, origName
EV.ResetSeen()
NS.db.vendorItems = {}

-- the report command and the real data
SlashCmdList.CRAFTRANK("events")
setTime(1000)
local E = NS.eventDB
local nNpc, nPair = 0, 0
for _ in pairs(E.npc) do nNpc = nNpc + 1 end
ASSERT(nNpc >= 20 and E.npc[15011] and E.events[E.npc[15011][1]][1] == "Harvest Festival", "Data/Events.lua: event NPCs include the fireworks vendor 15011")
ASSERT(E.npc[15898] and E.npc[14846] and #E.npc[14846] == 2, "Lunar Festival vendor and a Darkmoon Faire vendor with both places")
ASSERT(E.pair[21815] and E.pair[21815][6740] == 8, "Love Token is sold during Love is in the Air only")
for id, ev in pairs(E.events) do
  ASSERT(type(ev[1]) == "string" and type(ev[4]) == "number" and ev[5] >= 0, "event " .. id .. " has a name and a schedule")
  if ev[3] then ASSERT(ev[4] == 525600, "only yearly events carry a start date: " .. id) end
end
for id, evs in pairs(E.npc) do for _, e in ipairs(evs) do ASSERT(E.events[e], "NPC " .. id .. " points at a known event") end end
-- Green Fireworks (item 9313): sold by 15011 and 15012 only, both Harvest Festival vendors in classic-db
local gf = NS.vendorDB.items[9313]
ASSERT(gf and gf[6] == 15011 and gf[7] == 15012, "Green Firework sellers in the bundle")
FACTION = "Alliance"
ASSERT(NS.VendorDB.Get(9313) == nil, "real data: no vendor for Green Firework in a month without the Harvest Festival")
-- no item of the real data names an event vendor while its event is off: every flip and common item checked
local bad = 0
for _, id in ipairs(NS.VendorDB.AllItems()) do
  local info = NS.VendorDB.Get(id)
  if info and info.npcs then for _, n in ipairs(info.npcs) do local on = EV.NpcOn(n, id); if not on then bad = bad + 1 end end end
end
ASSERT(bad == 0, "no vendor of any item is an event NPC that is off (" .. bad .. ")")
""")
print("\n".join(L34.eval("PRINTS").values()))

