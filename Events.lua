local _, ns = ...

-- Event vendors (0.22.1): an NPC that only exists during a game event (Lunar Festival, Hallow's End, Winter Veil,
-- Harvest Festival, Children's Week, Darkmoon Faire), or a vendor that sells an item only during an event, counts as
-- available only while that event is on. Data/Events.lua (tools/make_event_data.py) says which NPCs and items; this file
-- says whether the event is on. Nothing CraftRank suggests may be an NPC that is not there now: VendorDB drops the
-- others at the source (Get, GetShared, Where, Common), Training and Drops too, the same way as the other faction.
--
-- "On" is decided in this order (the first answer wins):
--   1. You opened this vendor (or saw it sell this item) this session: on. (MERCHANT_SHOW, ns.Events.Seen.)
--   2. The client's calendar (C_Calendar) lists the event's holiday today: on.
--   3. The calendar is readable and carries holidays this month, but not this one: off.
--   4. Otherwise the classic-db schedule: only for yearly events that have a date in the data, with a one day margin at
--      both ends (the dates are 2020 classic ones and may differ on Forever). The Darkmoon Faire (monthly in the data, not
--      reliable), the Lunar Festival (no date) and scripted events (invasions) have no schedule: off.
-- Unknown events are off. Wrongly hiding a vendor costs a detour you were not told about; wrongly naming one sends you
-- to a place with nobody in it.

local Ev = {}
ns.Events = Ev

local DAY = 86400
local MARGIN = DAY            -- schedule only: the event must be on this long after it starts and before it ends
local REFRESH = 60            -- seconds between two readings of the clock and the calendar

local sessionNpc, sessionPair = {}, {}   -- NPCs / "npc:item" pairs seen selling this session
local state = { at = -1, on = {}, why = {}, cal = nil }
local stamp = 0

local function db() return ns.eventDB or { events = {}, npc = {}, pair = {} } end

-- ---- date arithmetic (UTC; the Lua date functions of the client use the local time zone)
local function daysFromCivil(y, m, d)
  if m <= 2 then y = y - 1 end
  local era = math.floor(y / 400)
  local yoe = y - era * 400
  local doy = math.floor((153 * (m + (m > 2 and -3 or 9)) + 2) / 5) + d - 1
  local doe = yoe * 365 + math.floor(yoe / 4) - math.floor(yoe / 100) + doy
  return era * 146097 + doe - 719468
end

local function civilFromEpoch(t)
  local z = math.floor(t / DAY) + 719468
  local era = math.floor(z / 146097)
  local doe = z - era * 146097
  local yoe = math.floor((doe - math.floor(doe / 1460) + math.floor(doe / 36524) - math.floor(doe / 146096)) / 365)
  local y = yoe + era * 400
  local doy = doe - (365 * yoe + math.floor(yoe / 4) - math.floor(yoe / 100))
  local mp = math.floor((5 * doy + 2) / 153)
  local d = doy - math.floor((153 * mp + 2) / 5) + 1
  local m = mp + (mp < 10 and 3 or -9)
  if m <= 2 then y = y + 1 end
  return y, m, d, t % DAY
end

-- true while a yearly event is on: it starts every year on the calendar date of `start`, lasts `length` minutes.
local function scheduleOn(e, now)
  if not (e and e[3] and e[5] and e[5] > 0) then return false end
  local _, m, d, secs = civilFromEpoch(e[3])
  local year = civilFromEpoch(now)
  for y = year - 1, year do
    local s = daysFromCivil(y, m, d) * DAY + secs
    if now >= s + MARGIN and now <= s + e[5] * 60 - MARGIN then return true end
  end
  return false
end

-- ---- the client's calendar
-- { holidays = { [holidayID] = true } (today), usable = true when the calendar carries any holiday this month, titles }
-- or nil when it cannot be read. Read only: the viewed month is never changed (offsets stay within -1..1).
local function readCalendar()
  if not (C_Calendar and C_Calendar.GetNumDayEvents and C_Calendar.GetDayEvent and C_Calendar.GetMonthInfo
      and C_DateAndTime and C_DateAndTime.GetCurrentCalendarTime) then return end
  local ok, res = pcall(function()
    local now = C_DateAndTime.GetCurrentCalendarTime()
    local viewed = C_Calendar.GetMonthInfo(0)
    if not (now and now.year and now.month and now.monthDay and viewed and viewed.month and viewed.year) then return end
    local offset = (now.year - viewed.year) * 12 + (now.month - viewed.month)
    if offset < -1 or offset > 1 then return end
    local info = offset == 0 and viewed or C_Calendar.GetMonthInfo(offset)
    local cal = { holidays = {}, titles = {}, usable = false }
    for day = 1, (info and info.numDays or 31) do
      for i = 1, C_Calendar.GetNumDayEvents(offset, day) or 0 do
        local e = C_Calendar.GetDayEvent(offset, day, i)
        if e and e.calendarType == "HOLIDAY" then
          cal.usable = true
          if day == now.monthDay then
            if e.eventID then cal.holidays[e.eventID] = true end
            if e.title then cal.titles[#cal.titles + 1] = e.title end
          end
        end
      end
    end
    return cal
  end)
  if ok then return res end
end

-- ---- state
local function refresh(force)
  local now = GetServerTime()
  if not force and state.at >= 0 and now >= state.at and now - state.at < REFRESH then return end
  state.at = now
  state.cal = readCalendar()
  local on, why, changed = {}, {}, false
  for id, e in pairs(db().events) do
    local v, w = false, "unknown"
    local cal = state.cal
    if cal and e[2] and e[2] > 0 and cal.holidays[e[2]] then
      v, w = true, "calendar"
    elseif cal and cal.usable then
      v, w = false, "calendar"
    elseif e[3] then
      v, w = scheduleOn(e, now), "schedule"
    end
    on[id], why[id] = v, w
    if state.on[id] ~= v then changed = true end
  end
  state.on, state.why = on, why
  if changed then stamp = stamp + 1 end
end

-- Changes whenever an event turned on or off, or an NPC was seen: caches keyed by it stay right.
function Ev.Stamp()
  refresh()
  return stamp
end

-- Forget what was read (tests, and the calendar answering after login).
function Ev.Invalidate()
  state.at = -1
end

-- ---- queries
-- true / false, and the way it was decided ("calendar", "schedule", "unknown").
function Ev.Active(eventID)
  refresh()
  return state.on[eventID] == true, state.why[eventID] or "unknown"
end

function Ev.Name(eventID)
  local e = db().events[eventID]
  return e and e[1] or nil
end

-- The events an NPC is tied to ({ ids }), or nil for an ordinary NPC.
function Ev.Of(npcID)
  return npcID and db().npc[npcID] or nil
end

-- The event a vendor sells an item in, or nil.
function Ev.PairOf(npcID, itemID)
  local p = npcID and itemID and db().pair[itemID]
  return p and p[npcID] or nil
end

-- Is this NPC (selling this item, when given) there now? Second return: the name of the event it is tied to, or nil.
function Ev.NpcOn(npcID, itemID)
  if not npcID then return true end
  local evs = db().npc[npcID]
  local tag
  if evs then
    tag = Ev.Name(evs[1])
    if not sessionNpc[npcID] then
      local any = false
      for _, id in ipairs(evs) do if Ev.Active(id) then any = true; break end end
      if not any then return false, tag end
    end
  end
  local pe = itemID and Ev.PairOf(npcID, itemID)
  if pe and not sessionPair[npcID .. ":" .. itemID] and not Ev.Active(pe) then return false, Ev.Name(pe) end
  return true, tag
end

-- Short tag for names ("Lunar Festival") of an NPC that is tied to an event, or nil.
function Ev.Tag(npcID)
  local evs = Ev.Of(npcID)
  return evs and Ev.Name(evs[1]) or nil
end

-- The event that keeps this item off the shelves right now (every seller known to the data is an event vendor that is
-- off), for the hint "sold during <event>". Pass the NPC ids that sell it.
function Ev.OffReason(npcs, itemID)
  local name
  for _, id in ipairs(npcs or {}) do
    local on, n = Ev.NpcOn(id, itemID)
    if on then return end
    name = name or n
  end
  return name
end

-- A merchant window showed this NPC (and these items): it is there, whatever the dates say.
function Ev.Seen(npcID, items)
  if not npcID then return end
  local changed = false
  if db().npc[npcID] and not sessionNpc[npcID] then sessionNpc[npcID] = true; changed = true end
  for _, itemID in ipairs(items or {}) do
    local k = npcID .. ":" .. itemID
    if Ev.PairOf(npcID, itemID) and not sessionPair[k] then sessionPair[k] = true; changed = true end
  end
  if changed then
    stamp = stamp + 1
    if ns.InvalidateTipCache then ns.InvalidateTipCache() end
  end
end

-- Test helper: forget the session's sightings.
function Ev.ResetSeen()
  sessionNpc, sessionPair = {}, {}
  stamp = stamp + 1
end

-- Lines for `/crank events`: what the data and the calendar say right now.
function Ev.Report()
  refresh(true)
  local out = {}
  local ids = {}
  for id in pairs(db().events) do ids[#ids + 1] = id end
  table.sort(ids)
  local cal = state.cal
  out[1] = cal and ("calendar: readable, %s holidays this month, today: %s"):format(cal.usable and "has" or "no",
    #cal.titles > 0 and table.concat(cal.titles, ", ") or "none") or "calendar: not readable (the dates in the data decide)"
  for _, id in ipairs(ids) do
    local e = db().events[id]
    out[#out + 1] = ("%d %s (holiday %d): %s by %s"):format(id, e[1], e[2] or 0, state.on[id] and "ON" or "off", state.why[id] or "?")
  end
  local nNpc, nItems, nSeen = 0, 0, 0
  for _ in pairs(db().npc) do nNpc = nNpc + 1 end
  for _ in pairs(db().pair) do nItems = nItems + 1 end
  for _ in pairs(sessionNpc) do nSeen = nSeen + 1 end
  for _ in pairs(sessionPair) do nSeen = nSeen + 1 end
  out[#out + 1] = ("%d event NPCs, %d event items. Seen selling this session: %d."):format(nNpc, nItems, nSeen)
  return out
end

-- The calendar only answers after it was asked once; its update event means new data.
local f = CreateFrame("Frame")
f:RegisterEvent("PLAYER_LOGIN")
f:RegisterEvent("CALENDAR_UPDATE_EVENT_LIST")
ns.OnScript(f, "OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" and C_Calendar and C_Calendar.OpenCalendar then pcall(C_Calendar.OpenCalendar) end
  Ev.Invalidate()
end, "events")
