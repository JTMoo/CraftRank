local _, ns = ...

-- Where a recipe item drops: mobs, chests, containers, fishing, pickpocketing. The data is Data/Drops.lua
-- (tools/make_drop_data.py, cMaNGOS classic-db loot tables): per item a class ("d" a few sources dominate and are named,
-- "w" a world drop: many mobs, none worth naming) and up to three sources per faction, best chance first.
-- Everything here is filtered by faction like the vendors, trainers and quest givers: a mob of the other faction is never
-- returned, so nothing built on it can pin or suggest it. The pin is the same ns.VendorDB.Pin as for vendors (a dungeon mob
-- is pinned at the dungeon's entrance when Forever's data has it).

local D = {}
ns.Drops = D

local KIND = { c = "creature", o = "object", p = "pickpocket", i = "container", f = "fishing" }
local WORD = { creature = "Drop", object = "Drop", pickpocket = "Pickpocket", container = "Container", fishing = "Fishing" }
local BOSS_LEVEL = 63 -- the data's level for a boss with a skull

local function row(id) return ns.dropDB and ns.dropDB.mobs and ns.dropDB.mobs[id] end

-- "3.8%", "12%", "0.4%": a chance as the player thinks of it (fraction in, text out).
function D.Percent(chance)
  local p = (tonumber(chance) or 0) * 100
  if p >= 10 then return ("%d%%"):format(math.floor(p + 0.5)) end
  if p >= 1 then return (("%.1f"):format(p):gsub("%.0$", "")) .. "%" end
  if p >= 0.1 then return ("%.1f%%"):format(p) end
  return "<0.1%"
end

local function level(n) return n >= BOSS_LEVEL and "??" or tostring(n) end

-- "7-20" (or "40", "50-??"); nil when the data has no levels.
function D.Levels(lo, hi)
  lo, hi = tonumber(lo) or 0, tonumber(hi) or 0
  if hi <= 0 then return end
  if lo <= 0 or lo >= hi then return level(hi) end
  return level(lo) .. "-" .. level(hi)
end

-- The item's drops for this character: { itemID, kind = "drop", class = "named" | "world", n (mobs), lo, hi (levels),
--   sources = { { kind = "creature"|"object"|"pickpocket"|"container"|"fishing", id, name, chance (0..1), minLevel, maxLevel,
--   dungeon, zone, pinnable } } } or nil. A named drop whose every source is of the other faction returns nil and that faction.
function D.Get(itemID)
  local e = ns.dropDB and ns.dropDB.items and ns.dropDB.items[itemID]
  if not e then return end
  local res = { itemID = itemID, kind = "drop", class = e[1] == "w" and "world" or "named", n = e[2], lo = e[3], hi = e[4], sources = {} }
  local blocked
  for _, s in ipairs(e[5] or {}) do
    local code = s[1]
    local src = { kind = KIND[code], code = code, chance = (s[3] or 0) / 10000 }
    local keep = true
    if code == "c" or code == "p" or code == "o" then
      src.id = code == "o" and -s[2] or s[2]
      local npc = ns.VendorDB.Npc(src.id)
      if ns.FactionAllows(npc.faction) and (not ns.Events or ns.Events.NpcOn(src.id)) then -- an event mob only while its event is on
        local r = row(src.id)
        src.name, src.minLevel, src.maxLevel, src.dungeon = npc.name, r and r[9], r and r[10], r and r[11]
        src.zone = src.dungeon or npc.zone
        src.pinnable = npc.map ~= nil
      else
        keep = false
        if not ns.FactionAllows(npc.faction) then blocked = blocked or npc.faction end
      end
    elseif code == "i" then
      src.id = s[2]
      src.name = ns.ItemName(s[2])
    end
    if keep then res.sources[#res.sources + 1] = src end
  end
  if res.class == "named" and #res.sources == 0 then return nil, blocked end
  return res
end

-- "Mekgineer Thermaplugg (Gnomeregan, 15%)", "Heavy Junkbox (3.5%)", "(5%)".
function D.SourceText(src)
  local pct = D.Percent(src.chance)
  if src.code == "f" then return pct end
  local where = src.zone and (src.zone .. ", ") or ""
  if src.code == "i" then return ("%s (%s)"):format(src.name or "?", pct) end
  return ("%s (%s%s)"):format(src.name or "?", where, pct)
end

-- "Drop: Mekgineer Thermaplugg (Gnomeregan, 15%)", "Container: ...", "Fishing (2%)".
function D.SourceLine(src)
  if src.code == "f" then return ("Fishing (%s)"):format(D.Percent(src.chance)) end
  return ("%s: %s"):format(WORD[src.kind] or "Drop", D.SourceText(src))
end

-- "World drop (mob levels 7-20)".
function D.WorldText(d)
  local lv = D.Levels(d.lo, d.hi)
  if not lv then return "World drop" end
  return ("World drop (mob level%s %s)"):format(lv:find("-", 1, true) and "s" or "", lv)
end

-- One line that says it all: the best source, or the world drop summary.
function D.Text(d)
  if not d then return end
  if d.class == "world" then return D.WorldText(d) end
  return D.SourceLine(d.sources[1])
end

-- Every line for a tooltip: the world drop summary, or one line per source (best first).
function D.Lines(d)
  local out = {}
  if not d then return out end
  if d.class == "world" then out[1] = D.WorldText(d); return out end
  for i, s in ipairs(d.sources) do out[i] = D.SourceLine(s) end
  return out
end

-- The first source that can be pinned (a mob or chest with a known place), and its map entry (the same entry the vendors have).
function D.PinSource(d)
  for _, s in ipairs(d and d.sources or {}) do
    if s.pinnable then
      local w = ns.VendorDB.Where({ npcs = { s.id }, source = "Forever" })[1]
      if w then return s, w end
    end
  end
end

-- Pins the best source with a known place. Returns true when a pin was set; false and a chat line otherwise.
function D.Pin(d, label)
  local s, w = D.PinSource(d)
  if not s then
    local first = d and d.sources and d.sources[1]
    if first and first.dungeon then
      ns.Print(("%s: no map pin, the entrance of %s is not known."):format(first.name or "?", first.dungeon))
    elseif d and d.class == "world" then
      ns.Print("A world drop has no place to go to.")
    else
      ns.Print("No place known for this drop.")
    end
    return false
  end
  return ns.VendorDB.Pin(w, label or "drop")
end

-- "On the AH: 12g 40s, 3 listed" when the item is on the auction house, "Not on the AH now" when the last scan did not see it,
-- nil when nothing is known or the item cannot be sold there.
function D.AHText(itemID)
  if not itemID then return end
  local price = ns.Prices.AH(itemID)
  local m = ns.Market and ns.Market.Info(itemID)
  if price and ns.Tradable(itemID) then
    local listed = m and m.listed and m.listed > 0 and (", %d listed"):format(m.listed) or ""
    return ("On the AH: %s%s"):format(ns.Money(price), listed)
  end
  if m and m.zero and ns.Tradable(itemID) then return "Not on the AH now" end
end

-- Chat / tooltip words for the kind: how a click acts ("pin the mob").
function D.ClickText(d)
  local s, w = D.PinSource(d)
  if not s then return end
  return ("Click: pin %s"):format(w and w.name or s.name or "the drop")
end
