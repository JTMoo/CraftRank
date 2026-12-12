local _, ns = ...

-- Recipes you have not learned yet: the item that teaches the craft, where it is taught or sold (only what your faction
-- can use), what it costs and the lines the tooltips and the shopping list show. The recipe cost is shown next to the
-- profit, never subtracted from it. Loaded after Calc.lua.

-- ---- Getting a recipe you have not learned (the recipe cost is shown next to the profit, never
-- subtracted from it)

-- The item that teaches a craft (recipeID is the craft's spell ID): bundled map by ID, else by
-- English craft name (other locales only get the ID matches).
function ns.RecipeItem(recipeID, recipe)
  local R = ns.recipeDB
  if not R then return end
  if R.items[recipeID] then return R.items[recipeID] end
  local cd = ns.cooldownDB and ns.cooldownDB.entries[recipeID] -- Transmutes: Alchemy is not in the bundled recipes
  if cd and (cd[10] or 0) ~= 0 then return cd[10] end
  local name = type(recipe) == "table" and recipe.name
  if type(name) == "string" then return R.names[name:lower()] end
end

-- Reverse of RecipeItem: the craft spell ID a recipe item teaches, or nil.
function ns.RecipeSpellOfItem(itemID)
  local R = ns.recipeDB
  if not R then return end
  for spell, item in pairs(R.items) do
    if item == itemID then return spell end
  end
end

-- The trainer for a craft that you can use: { cost, npcID, name, npcs = { usable trainers } } or nil. A trainer of the
-- other faction is never offered; the second return is that faction when trainers are known but none is yours.
-- Sources: what Forever players saw (Data/Recipes.lua, with the price), the classic trainers (Data/Training.lua, a
-- price when nothing else knows it) and an installed TylesserData (asked once per craft).
local liveTrainer = {}
function ns.RecipeTrainer(recipeID)
  local seen
  local t = ns.recipeDB and ns.recipeDB.trainer[recipeID]
  if t then seen = { cost = t[1], skill = t[2], npcID = t[3], name = t[4] } end
  local live = liveTrainer[recipeID]
  if live == nil then
    live = false
    if ns.VendorDB.HasLive() and TylesserData and TylesserData.TrainersTeaching then
      local ok, list = pcall(TylesserData.TrainersTeaching, recipeID)
      if ok and type(list) == "table" then
        for _, e in ipairs(list) do
          if type(e.cost) == "number" and e.cost > 0 and ns.FactionAllows(ns.VendorDB.Npc(e.npc).faction) and (not live or e.cost < live.cost) then
            local okN, npc = pcall(TylesserData.NPC, e.npc)
            live = { cost = e.cost, npcID = e.npc, name = okN and npc and npc.name or "trainer" }
          end
        end
      end
    end
    liveTrainer[recipeID] = live
  end
  return ns.Training.CraftTrainers(recipeID, seen, live or nil)
end

-- Where and for how much an unlearned recipe can be had:
-- { itemID, options = { {kind, cost, ...} }, best = cheapest option or nil, cost = best cost or nil, text, plain,
--   quest = the first quest of your faction that teaches it (ns.Training.Quest), quests, otherFaction }
-- Kinds: "vendor" (limited = true when the stock is limited), "ah" (rare = seen under the limit), "trainer". `drop` (ns.Drops.Get: no price,
-- so never `best`) says where it drops; a named drop counts as a way to get it (not "other faction only"), a world drop does not.
-- Only sources you can use: vendors, trainers and quest givers of the other faction are left out. `otherFaction` is "Alliance"
-- or "Horde" when the recipe has sources but every one belongs to that faction (and the AH does not have it): such a
-- recipe is not learnable for this character. Without a price anywhere (drops, quests) there is no best: the client's
-- source text says what to do.
function ns.RecipeAcquire(recipeID, recipe)
  local res = { options = {}, text = recipe and recipe.src, plain = recipe and recipe.srcPlain }
  if not res.text and type(recipe) == "table" and recipe.bundled and ns.RecipeSourceText then
    -- bundled recipes were never in a window: ask the client for the source text now
    res.text = ns.RecipeSourceText(recipeID)
    res.plain = res.text and ns.PlainText(res.text) or nil
  end
  local itemID = ns.RecipeItem(recipeID, recipe)
  res.itemID = itemID
  local blocked
  if itemID then
    local v = ns.VendorDB.Get(itemID)
    if v and v.unit and v.unit > 0 then
      res.options[#res.options + 1] = { kind = "vendor", cost = v.unit, limited = v.limited and true or false, info = v }
    elseif not v then
      blocked = ns.VendorDB.OtherFactionOnly(itemID)
    end
    local ah = ns.Prices.AH(itemID)
    if ah and ns.Tradable(itemID) and not (v and v.bound) then
      local seen = ns.Prices.AHSeen(itemID)
      res.options[#res.options + 1] = { kind = "ah", cost = ah, seen = seen,
        rare = seen ~= nil and seen < (ns.db.settings.minSeen or 5) }
    end
  end
  local t, tBlocked = ns.RecipeTrainer(recipeID)
  if t and t.cost then
    res.options[#res.options + 1] = { kind = "trainer", cost = t.cost, name = t.name, npcID = t.npcID, npcs = t.npcs }
  elseif t then
    res.trainer = t -- known trainer, no price
  end
  blocked = blocked or tBlocked
  local qBlocked
  res.quests, qBlocked = ns.Training.RecipeQuests(recipeID)
  res.quest = res.quests[1]
  blocked = blocked or qBlocked
  local dBlocked
  if itemID then res.drop, dBlocked = ns.Drops.Get(itemID) end -- mobs, chests and containers that drop it (Data/Drops.lua), world drops
  blocked = blocked or dBlocked
  for _, o in ipairs(res.options) do
    if not res.best or o.cost < res.best.cost then res.best = o end
  end
  res.cost = res.best and res.best.cost
  local named = res.drop and res.drop.class == "named"
  if blocked and #res.options == 0 and not res.quest and not res.trainer and not named then res.otherFaction = blocked end
  return res
end

-- "Alliance" / "Horde" when this recipe can only be learned through the other faction (every vendor, trainer and quest
-- giver that has it belongs to that faction) and the auction house does not have it either; nil otherwise. Such a recipe
-- is not learnable for this character: the Crafts tab leaves it out, the Leveling tab ranks it last with "<faction> only".
-- The NPC part is static and cached; the auction house is asked every time.
local factionStatic = {} -- [faction][recipeID] = false or the faction that blocks
function ns.ClearFactionCache() factionStatic = {} end
function ns.RecipeFactionOnly(recipeID, recipe)
  local fac = ns.PlayerFaction() or "?"
  local cache = factionStatic[fac]
  if not cache then cache = {}; factionStatic[fac] = cache end
  local c = cache[recipeID]
  if c == false then return nil end -- nothing blocks it: the common case needs nothing else
  if recipe == nil then
    local a = ns.recipeDB and ns.recipeDB.all and ns.recipeDB.all[recipeID]
    recipe = a and { name = a[6] } or nil -- bundled recipes: the English name finds the recipe item when the ID does not
  end
  if c == nil then
    c = false
    local itemID = ns.RecipeItem(recipeID, recipe)
    local usableSource, blocked = false, nil
    if itemID then
      if ns.VendorDB.Get(itemID) then usableSource = true else blocked = ns.VendorDB.OtherFactionOnly(itemID) end
    end
    local t, tBlocked = ns.RecipeTrainer(recipeID)
    if t then usableSource = true else blocked = blocked or tBlocked end
    local qs, qBlocked = ns.Training.RecipeQuests(recipeID)
    if #qs > 0 then usableSource = true else blocked = blocked or qBlocked end
    if itemID then
      local d, dBlocked = ns.Drops.Get(itemID)
      if d and d.class == "named" then usableSource = true else blocked = blocked or dBlocked end
    end
    if blocked and not usableSource then c = blocked end
    cache[recipeID] = c
  end
  if not c then return nil end
  local itemID = ns.RecipeItem(recipeID, recipe)
  if itemID and ns.Prices.AH(itemID) and ns.Tradable(itemID) then return nil end
  return c
end

-- "vendor, limited stock", "auction house, rarely seen", "trainer Name": how the cheapest option is bought; for a drop
-- (acq.drop) "Drop: Mob (Zone, 4%)" or "World drop (mob levels 7-20)".
function ns.DescribeAcquire(opt)
  if not opt then return "no price known" end
  if opt.kind == "drop" then return ns.Drops.Text(opt) or "drop" end
  if opt.kind == "vendor" then return opt.limited and "vendor, limited stock" or "vendor" end
  if opt.kind == "ah" then return opt.rare and "auction house, rarely seen" or "auction house" end
  return "trainer" .. (opt.name and (" " .. opt.name) or "")
end

-- "Bob, Elwynn Forest, ~300 yd" for the nearest of a list of map entries (nil when there is none).
local function nearestText(w)
  if not w then return end
  local place = ns.VendorDB.Place(w, ", ")
  return (w.name or "?") .. (place and (", " .. place) or "")
end

-- The recipe lines of a tooltip, as short as they can be: what it costs and where, then where it drops. `acq` is a
-- ns.RecipeAcquire result, `tt` the tooltip, `profit` (optional) the profit per craft for the "pays off" line.
-- Returns the number of lines added.
function ns.AddAcquireLines(tt, acq, profit)
  local n = 0
  local function line(...) tt:AddLine(...); n = n + 1 end
  local function double(...) tt:AddDoubleLine(...); n = n + 1 end
  if acq.otherFaction then
    line(ns.FactionOnlyText(acq.otherFaction), 1, 0.4, 0.4)
    return n
  end
  local best = acq.best
  if best then
    local how = ns.DescribeAcquire(best)
    if best.kind == "vendor" then
      local at = nearestText(ns.VendorDB.Where(best.info)[1])
      if at then how = how .. ", " .. at end
    elseif best.kind == "trainer" then
      local at = nearestText(best.npcs and ns.Training.Where(best.npcs)[1])
      if at then how = "trainer " .. at end
    elseif best.kind == "ah" then
      local m = ns.Market and acq.itemID and ns.Market.Info(acq.itemID)
      if m and m.listed and m.listed > 0 then how = how .. (", %d listed"):format(m.listed) end
    end
    double("Recipe " .. ns.Money(acq.cost), how, 1, 0.82, 0, 0.7, 0.9, 1)
    local pays = ns.PaysOffAfter(acq.cost, profit)
    if pays then line(("Pays off after %d craft%s."):format(pays, pays == 1 and "" or "s"), 0.4, 1, 0.4) end
  end
  if acq.quest then
    line("Quest: " .. (ns.Training.QuestText(acq.quest, ns.Training.Where(acq.quest.npcs)[1]) or "?"), 1, 0.82, 0, true)
  end
  if not best and not acq.quest and acq.trainer then
    line("Trainer: " .. (nearestText(ns.Training.Where(acq.trainer.npcs)[1]) or "?"), 0.7, 0.9, 1, true)
  end
  -- a drop is only worth a line when nothing surer (vendor, trainer, quest) teaches the recipe
  if acq.drop and not acq.quest and not (best and best.kind ~= "ah") then
    for _, text in ipairs(ns.Drops.Lines(acq.drop)) do line(text, 1, 0.82, 0, true) end
    if not best then
      local ah = ns.Drops.AHText(acq.itemID)
      if ah then line(ah, 0.7, 0.7, 0.7) end
    end
  end
  if n == 0 then
    local plain = acq.plain and acq.plain ~= "" and (acq.plain:gsub("\n", ", ")) or nil
    line("Recipe: " .. (plain or "no source known"), 0.7, 0.7, 0.7, true)
  end
  return n
end

-- Crafts needed before the recipe has paid for itself, or nil when the craft makes no profit or the cost is unknown.
function ns.PaysOffAfter(cost, profitPerCraft)
  if not (cost and cost > 0 and profitPerCraft and profitPerCraft > 0) then return end
  return math.ceil(cost / profitPerCraft - 1e-9)
end

-- How a "Learn first" recipe is had, in a few words: "AH", "vendor Bob", "trainer Bob", "quest Title", "Drop: Mob (Zone, 4%)",
-- "World drop (mob levels 7-20)", "Alliance only". A recipe bought at the AH that also drops says where ("AH; Drop: ...").
function ns.LearnHow(learn)
  local how
  if learn.kind == "vendor" then
    local w = learn.mat and learn.mat.where and learn.mat.where[1]
    how = "vendor " .. (w and w.name or "?")
  elseif learn.kind == "ah" then
    how = "AH"
    if learn.drop then how = how .. "; " .. ns.Drops.Text(learn.drop) end
  elseif learn.kind == "trainer" then how = "trainer" .. ((learn.pin and learn.pin.name) and (" " .. learn.pin.name) or "")
  elseif learn.kind == "quest" then how = "quest " .. ((learn.quest and learn.quest.title) or "?")
  elseif learn.kind == "drop" then how = ns.Drops.Text(learn.drop) or "drop"
  elseif learn.otherFaction then how = ns.FactionOnlyText(learn.otherFaction)
  else how = (learn.plain or ""):match("^[^\n]+") or "source unknown" end
  return how
end
