# ---- the bundled training data: nothing of the other faction gets through, for either faction
print("=== training data and faction, real data")
L29 = mockenv.load()
L29.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
local TR, TD = NS.Training, NS.trainDB
local n = 0
for _ in pairs(TD.ranks) do n = n + 1 end
ASSERT(n >= 12 and TD.caps[4] == 300 and TD.ranks[164][2].cost == 450 and TD.ranks[164][2].level == 10 and TD.ranks[164][2].skill == 50, "Data/Training.lua: ranks of " .. n .. " professions, Journeyman Blacksmithing 4s 50c at level 10")
ASSERT(TD.ranks[185][3].books[1] and #TD.ranks[185][4].quests >= 1 and TD.ranks[129][3].books[1][1] == 16084, "Cooking Expert is a book, Artisan a quest, First Aid Expert is book 16084")
-- every NPC the data names has a position the map pin can use
local noPos = 0
for id, e in pairs(TD.npcs) do if not ((e[3] and e[4] and e[5]) or (e[6] and e[7] and e[8])) then noPos = noPos + 1 end end
ASSERT(noPos == 0, "every NPC of Data/Training.lua has a position")
for _, mine in ipairs({ "Alliance", "Horde" }) do
  local other = mine == "Alliance" and "Horde" or "Alliance"
  FACTION = mine; NS.ClearFactionCache()
  local checked, leaks = 0, {}
  local function check(id, what) checked = checked + 1; if NS.VendorDB.Npc(id).faction == other then leaks[#leaks + 1] = what .. " " .. id end end
  for line in pairs(TD.ranks) do
    for idx = 2, 4 do
      local i = TR.RankInfo(line, idx)
      for _, id in ipairs(i.npcs or {}) do check(id, "rank npc") end
      for _, w in ipairs(i.where or {}) do check(w.npcID, "rank where") end
      ASSERT(i.how or i.blocked or not i.known, "a rank has a way for " .. mine .. " or says it is blocked: " .. line .. "/" .. idx)
    end
  end
  for spell in pairs(TD.craft) do
    local t = TR.CraftTrainers(spell)
    for _, id in ipairs(t and t.npcs or {}) do check(id, "craft trainer") end
  end
  for spell in pairs(TD.recipeQuest) do
    for _, q in ipairs(TR.RecipeQuests(spell)) do
      for _, id in ipairs(q.npcs or {}) do check(id, "quest giver") end
      ASSERT(q.faction ~= (mine == "Alliance" and "H" or "A"), "no quest of the other faction")
    end
  end
  ASSERT(#leaks == 0 and checked > 300, mine .. ": no NPC of the " .. other .. " in ranks, trainers or quests (" .. checked .. " checked): " .. table.concat(leaks, ", "))
end
-- faction-only recipes, both ways
local counts = {}
for _, mine in ipairs({ "Alliance", "Horde" }) do
  FACTION = mine; NS.ClearFactionCache()
  local k = 0
  for id in pairs(NS.recipeDB.all) do if NS.RecipeFactionOnly(id) then k = k + 1 end end
  counts[mine] = k
end
ASSERT(counts.Alliance > 5 and counts.Horde > 5, "recipes only the other faction can teach exist for both: " .. counts.Alliance .. " / " .. counts.Horde)
FACTION = "Alliance"; NS.ClearFactionCache()
ASSERT(NS.RecipeFactionOnly(4096) == "Horde" and NS.RecipeFactionOnly(8367) == nil, "Raptor Hide Harness is Horde-only, Ironforge Breastplate is not (Alliance)")
FACTION = "Horde"; NS.ClearFactionCache()
ASSERT(NS.RecipeFactionOnly(8367) == "Alliance" and NS.RecipeFactionOnly(4096) == nil, "and the other way round (Horde)")
-- the Crafts tab leaves them out
PROFS = { { name = "Blacksmithing", line = 164, rank = 200, max = 225 }, { name = "Leatherworking", line = 165, rank = 200, max = 225 } }
GetProfessions = function() return 1, 2 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
-- the recipe items themselves are not on the auction house (when they are, the other faction's recipe can be bought there)
local noAH = {}
for _, rid in ipairs({ 4096, 5244, 8367 }) do local it = NS.RecipeItem(rid); if it then noAH[it] = true end end
setmetatable(AH, { __index = function(_, id) if noAH[id] then return nil end return 100 end })
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.includeUnlearned = true; s.useAlts = true; s.profFilter = ""
local function ids() local t = {}; for _, r in ipairs((NS.Rank())) do t[r.recipeID] = true end; return t end
FACTION = "Horde"; NS.ClearFactionCache(); NS.RefreshProfessions()
local horde = ids()
ASSERT(next(noAH) ~= nil and not horde[8367], "Horde: the Alliance-only recipe is not in the Crafts list")
FACTION = "Alliance"; NS.ClearFactionCache(); NS.RefreshProfessions()
local ally = ids()
ASSERT(not ally[4096] and not ally[5244], "Alliance: the Horde-only recipes are not in the Crafts list")
ASSERT(ally[8367] and horde[4096], "while the recipes of their own faction are (so the list is not simply empty)")
""")
print("\n".join(L29.eval("PRINTS").values()))

