local _, ns = ...

-- Training: how to learn the next profession rank (Journeyman 150, Expert 225, Artisan 300), who teaches a craft, and
-- which quest teaches a recipe. The data is Data/Training.lua (tools/make_training_data.py, cMaNGOS classic-db).
-- Everything here is filtered by faction: an NPC (or a quest) of the other faction is never returned, so nothing built
-- on it can pin, route or suggest it. When sources exist but all belong to the other faction, `blocked` says which one.
-- The Leveling plan (Leveling.lua) inserts a "Train <rank>" step with `RankInfo`; the recipe acquisition (Calc.lua) uses
-- `CraftTrainers` and `RecipeQuests`.

local T = {}
ns.Training = T

local FALLBACK_NAMES = { "Apprentice", "Journeyman", "Expert", "Artisan" }
local GLOBAL_NAMES = { "APPRENTICE", "JOURNEYMAN", "EXPERT", "ARTISAN" } -- Blizzard's localized words, when the client has them

-- Skill cap of each rank: Apprentice 75 .. Artisan 300 (PROFESSION_RANKS in Blizzard_ProfessionsBook, same numbers).
function T.Caps()
  local c = ns.trainDB and ns.trainDB.caps
  return type(c) == "table" and #c > 0 and c or { 75, 150, 225, 300 }
end

function T.RankName(idx)
  local g = _G[GLOBAL_NAMES[idx] or ""]
  if type(g) == "string" and g ~= "" then return g end
  return FALLBACK_NAMES[idx] or ("rank " .. tostring(idx))
end

-- The highest skill a profession reaches (300 in classic; a character that already reports more keeps that).
function T.AbsMax(max)
  local c = T.Caps()
  return math.max(c[#c], tonumber(max) or 0)
end

-- The rank (index and its skill cap) a character at skill cap `max` learns next, or nil at the top.
function T.NextRank(max)
  for i, cap in ipairs(T.Caps()) do
    if cap > (tonumber(max) or 0) then return i, cap end
  end
end

-- "A" / "H" (the data) -> "Alliance" / "Horde" / nil
local function name(code) return code == "A" and "Alliance" or code == "H" and "Horde" or nil end
T.FactionName = name

-- The NPCs of `ids` this character may use, and the faction of the ones dropped when none is left.
local function usable(ids)
  local keep, dropped = {}, nil
  for _, id in ipairs(ids or {}) do
    local f = ns.VendorDB.Npc(id).faction
    if not ns.FactionAllows(f) then dropped = dropped or f
    elseif not ns.Events or ns.Events.NpcOn(id) then keep[#keep + 1] = id end -- an event NPC only while its event is on
  end
  return keep, (#keep == 0) and dropped or nil
end

-- The NPCs as map entries (name, faction, zone, map, x, y, dist), nearest first.
function T.Where(ids)
  if not ids or #ids == 0 then return {} end
  return ns.VendorDB.Where({ npcs = ids, source = "Forever", training = true })
end

-- ---- Quests

-- { id, title, level, faction, first (title of the first quest of its chain or nil), npcs (usable starters), where } or nil
-- when this character cannot take it (Alliance-only quest for a Horde character, or every starter is of the other faction).
-- The second return is the faction that blocks it.
function T.Quest(id)
  local q = ns.trainDB and ns.trainDB.quests and ns.trainDB.quests[id]
  if not q then return end
  local fac = name(q[3])
  if not ns.FactionAllows(fac) then return nil, fac end
  local npcs, dropped = usable(q[4])
  if #npcs == 0 and #(q[4] or {}) > 0 then return nil, dropped end
  return { id = id, title = q[1], level = q[2], faction = fac, first = q[5], npcs = npcs }
end

-- The quests that teach a craft (spell ID) and this character can take, lowest level first; plus the blocking faction
-- when there are some but none is usable.
function T.RecipeQuests(spell)
  local ids = ns.trainDB and ns.trainDB.recipeQuest and ns.trainDB.recipeQuest[spell]
  if not ids then return {} end
  local out, blocked = {}, nil
  for _, id in ipairs(ids) do
    local q, b = T.Quest(id)
    if q then out[#out + 1] = q else blocked = blocked or b end
  end
  table.sort(out, function(a, b) if a.level ~= b.level then return (a.level or 0) < (b.level or 0) end return a.id < b.id end)
  return out, (#out == 0) and blocked or nil
end

-- "Quest: Westfall Stew (level 10)" and, with `where` (the nearest starter), "starts with Verna Furlbrow, Westfall".
function T.QuestText(q, w)
  if not q then return end
  local t = ("%s (level %s)"):format(q.title or "?", tostring(q.level or "?"))
  if w then
    local place = ns.VendorDB.Place(w, ", ")
    t = t .. (", starts with %s%s"):format(w.name or "?", place and (" in " .. place) or "")
  end
  return t
end

-- Pins the nearest starter of a quest. Returns true when a pin was set.
function T.PinQuest(q)
  local w = T.Where(q and q.npcs)[1]
  if not w then
    ns.Print(("No starter known for the quest %s."):format(q and q.title or "?"))
    return false
  end
  return ns.VendorDB.Pin(w, "Quest: " .. (q.title or "?"))
end

-- ---- Trainers of a craft

-- { cost, skill, npcs (usable trainers), name (one of them) } or nil. The second return is the faction that blocks when
-- trainers are known but all belong to the other faction.
-- `seen` = { cost, skill, npcID, name } from Data/Recipes.lua (what Forever players saw), `live` = the optional TylesserData answer.
function T.CraftTrainers(spell, seen, live)
  local ids, cost, skill, names = {}, nil, nil, {}
  local function add(id) for _, x in ipairs(ids) do if x == id then return end end ids[#ids + 1] = id end
  if seen and seen.npcID then add(seen.npcID); names[seen.npcID] = seen.name; cost, skill = seen.cost, seen.skill end
  if live and live.npcID then add(live.npcID); names[live.npcID] = live.name; if not cost or (live.cost and live.cost < cost) then cost = live.cost end end
  local c = ns.trainDB and ns.trainDB.craft and ns.trainDB.craft[spell]
  if c then
    cost = cost or c[1]
    skill = skill or c[2]
    for i = 3, #c do add(c[i]) end
  end
  if #ids == 0 then return end
  local keep, dropped = usable(ids)
  if #keep == 0 then return nil, dropped end
  return { cost = cost, skill = skill, npcs = keep, npcID = keep[1], name = names[keep[1]] or ns.VendorDB.Npc(keep[1]).name }
end

-- ---- Ranks

-- What it takes to learn rank `idx` (2 Journeyman, 3 Expert, 4 Artisan) of the profession `line`:
-- { line, rank, name, cap, skill (needed), level (needed), cost (copper or nil), how = "trainer" | "book" | "quest" | nil,
--   npcs (the usable NPCs of that source), where (them as map entries, nearest first), book = { itemID, price },
--   quest = Quest(), blocked = faction when sources exist but none is for you, known = data exists }
function T.RankInfo(line, idx)
  local R = ns.trainDB and ns.trainDB.ranks and ns.trainDB.ranks[line]
  local e = R and R[idx]
  local caps = T.Caps()
  local info = { line = line, rank = idx, name = T.RankName(idx), cap = caps[idx], known = e ~= nil }
  if not e then return info end
  info.skill, info.level = e.skill, e.level
  local blocked
  local trainers, b1 = usable(e.trainers)
  if #trainers > 0 then
    info.how, info.npcs, info.cost = "trainer", trainers, e.cost
  else
    blocked = blocked or b1
    -- books: the cheapest one with a seller of yours
    for _, bk in ipairs(e.books or {}) do
      local sellers, b2 = usable(bk[3])
      if #sellers > 0 then
        if not info.book or bk[2] < info.book.price then
          info.book = { itemID = bk[1], price = bk[2] }
          info.npcs = sellers
        end
      else
        blocked = blocked or b2
      end
    end
    if info.book then
      info.how, info.cost = "book", info.book.price
    else
      for _, id in ipairs(e.quests or {}) do
        local q, b3 = T.Quest(id)
        if q then
          if not info.quest or (q.level or 0) < (info.quest.level or 0) then info.quest = q end
        else
          blocked = blocked or b3
        end
      end
      if info.quest then info.how, info.npcs = "quest", info.quest.npcs end
    end
  end
  if info.how then info.where = T.Where(info.npcs) else info.blocked = blocked end
  return info
end

-- Where the step is done, in words: "trainer Brikk Keencraft, Booty Bay, ~300 yd", "book Expert Cookbook from ...", "quest ...".
function T.SourceText(info)
  if not info then return "no source known" end
  local w = info.where and info.where[1]
  local place = w and ns.VendorDB.Place(w, ", ")
  if info.how == "trainer" then
    return ("trainer %s%s"):format(w and w.name or "?", place and (", " .. place) or "")
  elseif info.how == "book" then
    local bn = info.book and ns.ItemName and ns.ItemName(info.book.itemID) or "the book"
    return ("book %s, sold by %s%s"):format(bn, w and w.name or "?", place and (", " .. place) or "")
  elseif info.how == "quest" then
    return "quest " .. (T.QuestText(info.quest, w) or "?")
  end
  if info.blocked then return ("only %s sources are known, none for your faction"):format(info.blocked) end
  return "no source known"
end

-- Pins the NPC of a rank step (trainer, book seller or quest starter). Returns true when a pin was set.
function T.PinRank(info)
  local w = info and info.where and info.where[1]
  if not w then
    ns.Print(info and info.blocked and ("Training %s: %s."):format(info.name, T.SourceText(info)) or ("No NPC known for training %s."):format(info and info.name or "?"))
    return false
  end
  return ns.VendorDB.Pin(w, "Train " .. info.name)
end
