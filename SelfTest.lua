local _, ns = ...

-- /crank selftest: quick checks against the real client. Everything runs in pcall and nothing is
-- changed except that the main window and the shopping panel get built (hidden).

local COMMON = { 2589, 2592, 2770, 4306, 2447 } -- Linen Cloth, Wool Cloth, Copper Ore, Silk Cloth, Peacebloom

local function typeName(v) return v == nil and "nil" or type(v) end

-- 0.25.2: the client's gray edge per recipe (maxTrivialLevel) against the colours it shows
local function checkGray(out)
  local g = ns.grayCheck or {}
  local n = 0
  for _ in pairs(ns.db and type(ns.db.colorGray) == "table" and ns.db.colorGray or {}) do n = n + 1 end
  local seen = (g.agree or 0) + (g.disagree or 0)
  if seen == 0 and n == 0 then
    out("SKIP", "gray edge from the client (maxTrivialLevel): open a profession window first")
  elseif (g.disagree or 0) == 0 and n > 0 then
    out("PASS", ("gray edge from the client: %d crafts known, %d checked against the colour shown, all agree"):format(n, seen))
  else
    out("FAIL", ("gray edge from the client: %d agree, %d disagree with the colour shown, %d without a value (%d stored)"):format(
      g.agree or 0, g.disagree or 0, g.missing or 0, n))
  end
end

local function checkPriceSource(out)
  local src = ns.Prices.SourceName()
  if not src then out("FAIL", "price source: no prices yet (scan the auction house with CraftRank, CraftRank tab at the AH, or install Auctioneer or Auctionator)"); return end
  ns.Prices.ClearCache()
  for _, id in ipairs(COMMON) do
    local p = ns.Prices.AH(id)
    if type(p) == "number" then
      out("PASS", ("price source: %s gives %s for item %d"):format(src, ns.Money(p), id))
      return id
    end
  end
  out("FAIL", ("price source: %s has no price for common items (scan the auction house first)"):format(src))
end

local function checkMarketValue(out, itemID)
  if not (AucAdvanced and AucAdvanced.API and AucAdvanced.API.GetMarketValue) then
    out("SKIP", "GetMarketValue: Auctioneer (AucAdvanced) not loaded")
    return
  end
  local res = table.pack(pcall(AucAdvanced.API.GetMarketValue, "item:" .. (itemID or COMMON[1])))
  if not res[1] then out("FAIL", "GetMarketValue: call failed: " .. tostring(res[2])); return end
  local shape = {}
  for i = 2, res.n do shape[#shape + 1] = typeName(res[i]) end
  local text = ("GetMarketValue returns %d value(s): %s"):format(res.n - 1, #shape > 0 and table.concat(shape, ", ") or "nothing")
  if type(res[2]) == "number" then out("PASS", text) else out("FAIL", text .. " (first value should be a number)") end
  if type(res[3]) ~= "number" then out("SKIP", "seen count: the second value is not a number, the Seen column will show dashes") end
end

local function checkWindows(out)
  local frame = ns.EnsureUI()
  out(frame and "PASS" or "FAIL", "main window builds (hidden)")
  if not frame then return end
  out(frame.searchBox and "PASS" or "FAIL", "search box template (SearchBoxTemplate)")
  if frame.profDropdown then out("PASS", "dropdown template (WowStyle1DropdownTemplate)")
  else out("FAIL", "dropdown template missing, a plain button cycles through professions instead") end
  out(frame.scrollFrame and "PASS" or "FAIL", "scroll bar template (FauxScrollFrameTemplate)")
  local ok, panel = pcall(ns.EnsureShoppingPanel, frame)
  out(ok and panel and "PASS" or "FAIL", "shopping panel builds (hidden)" .. (ok and "" or ": " .. tostring(panel)))
end

local function checkHooks(out)
  out(ns.tipHooked and "PASS" or "FAIL", "item tooltip hook registered")
  if ns.optionsCategory then out("PASS", "options category registered in the game settings")
  else out("FAIL", "options category not registered" .. (ns.optionsError and (": " .. tostring(ns.optionsError)) or "")) end
end

local function checkMapPin(out)
  local missing = {}
  for _, name in ipairs({ "SetUserWaypoint", "CanSetUserWaypointOnMap", "GetBestMapForUnit", "GetMapInfo" }) do
    if not (C_Map and C_Map[name]) then missing[#missing + 1] = "C_Map." .. name end
  end
  if not (UiMapPoint and UiMapPoint.CreateFromCoordinates) then missing[#missing + 1] = "UiMapPoint.CreateFromCoordinates" end
  if #missing > 0 then out("FAIL", "map pin API missing: " .. table.concat(missing, ", ")); return end
  local map = C_Map.GetBestMapForUnit("player")
  if not map then out("SKIP", "map pin: no map for your position here (instance?)"); return end
  local ok, can = pcall(C_Map.CanSetUserWaypointOnMap, map)
  if not ok then out("FAIL", "map pin: CanSetUserWaypointOnMap failed: " .. tostring(can)); return end
  out("PASS", ("map pin API present; pins %s on this map (%d)"):format(can and "work" or "need the parent map", map))
  if C_Map.GetWorldPosFromMapPos then out("PASS", "world position API present (vendor distances)")
  else out("SKIP", "world position API missing: no vendor distances") end
end

-- The Cooldowns tab (0.22.0): the data, the cooldown reads of this character.
local function checkCooldowns(out)
  local C = ns.Cooldowns
  if not C then out("FAIL", "cooldown module missing"); return end
  local n = #C.List()
  if n == 0 then out("FAIL", "cooldown data is empty (Data/Cooldowns.lua)"); return end
  out("PASS", ("cooldown data: %d crafts in %d groups"):format(n, #C.Groups()))
  local api = {}
  api[#api + 1] = "C_Spell.GetSpellCooldown " .. ((C_Spell and C_Spell.GetSpellCooldown) and "yes" or "no")
  api[#api + 1] = "C_Container.GetItemCooldown " .. ((C_Container and C_Container.GetItemCooldown) and "yes" or "no")
  out("SKIP", "optional: " .. table.concat(api, ", "))
  local cd = ns.CharDB()
  local known, tools = 0, 0
  C.ReadSelf()
  for _ in pairs(type(cd.cdKnown) == "table" and cd.cdKnown or {}) do known = known + 1 end
  for _ in pairs(type(cd.cdTools) == "table" and cd.cdTools or {}) do tools = tools + 1 end
  out("SKIP", ("this character: %d cooldown recipes known, %d tool items owned"):format(known, tools))
end

local function checkTradeSkill(out)
  local T = C_TradeSkillUI
  if not T then out("FAIL", "C_TradeSkillUI missing"); return end
  local missing = {}
  for _, name in ipairs({ "GetBaseProfessionInfo", "GetRecipeInfo", "GetRecipeSchematic" }) do
    if not T[name] then missing[#missing + 1] = name end
  end
  if not (T.GetAllRecipeIDs or T.GetFilteredRecipeIDs) then missing[#missing + 1] = "GetAllRecipeIDs or GetFilteredRecipeIDs" end
  if #missing > 0 then out("FAIL", "C_TradeSkillUI missing: " .. table.concat(missing, ", ")); return end
  out("PASS", "C_TradeSkillUI functions present")
  out("SKIP", ("optional: GetAllRecipeIDs %s, GetRecipeCooldown %s"):format(T.GetAllRecipeIDs and "yes" or "no", T.GetRecipeCooldown and "yes" or "no"))

  local base = T.GetBaseProfessionInfo()
  local ids = base and base.professionName and ns.RecipeIDs() or {}
  if not base or not base.professionName or #ids == 0 then
    out("SKIP", "recipe shape: open one of your profession windows and run /crank selftest again")
    return
  end
  local recipeID
  for _, id in ipairs(ids) do
    local info = T.GetRecipeInfo(id)
    if info and not info.isDummyRecipe and not info.isRecraft then recipeID = id; break end
  end
  if not recipeID then out("FAIL", "recipe shape: no usable recipe in " .. base.professionName); return end
  local ok, schem = pcall(T.GetRecipeSchematic, recipeID, false)
  if not ok or type(schem) ~= "table" then out("FAIL", "GetRecipeSchematic failed: " .. tostring(schem)); return end
  local problems = {}
  if type(schem.outputItemID) ~= "number" then problems[#problems + 1] = "outputItemID is " .. typeName(schem.outputItemID) end
  if type(schem.reagentSlotSchematics) ~= "table" then
    problems[#problems + 1] = "reagentSlotSchematics is " .. typeName(schem.reagentSlotSchematics)
  else
    local slot = schem.reagentSlotSchematics[1]
    if slot then
      if type(slot.quantityRequired) ~= "number" then problems[#problems + 1] = "quantityRequired is " .. typeName(slot.quantityRequired) end
      if type(slot.reagents) ~= "table" or not (slot.reagents[1] and type(slot.reagents[1].itemID) == "number") then
        problems[#problems + 1] = "reagents[1].itemID missing"
      end
    end
  end
  local label = ("GetRecipeSchematic (%s, recipe %d)"):format(base.professionName, recipeID)
  if #problems == 0 then out("PASS", label .. ": output item, reagent slots and quantities as expected")
  else out("FAIL", label .. ": " .. table.concat(problems, "; ")) end
end

local function checkUnlearned(out)
  local T = C_TradeSkillUI
  if not (T and T.GetRecipeSourceText) then
    out("SKIP", "recipe source text: GetRecipeSourceText missing, unlearned crafts show no 'where to get it'")
    return
  end
  local hidden = ns.UnlearnedHidden()
  if hidden == true then
    out("SKIP", "unlearned recipes: the profession filter has Unlearned off, so windows add no source text; the bundled list still covers them")
  elseif hidden == false then
    out("PASS", "unlearned recipes: the profession filter lists them")
  else
    out("SKIP", "unlearned recipes: cannot tell if the list includes them (GetAllRecipeIDs is used); crafts marked * in the window show it")
  end
end

-- Professions by skill line ID and the bundled recipe list.
local function checkProfessions(out)
  local all = ns.recipeDB and ns.recipeDB.all
  local total, lines = 0, {}
  for _, a in pairs(all or {}) do
    total = total + 1
    lines[a[1]] = (lines[a[1]] or 0) + 1
  end
  local nl = 0
  for _ in pairs(lines) do nl = nl + 1 end
  out(total > 0 and "PASS" or "FAIL", ("bundled recipes: %d in %d professions"):format(total, nl))
  local profs = ns.DetectProfessions()
  if not profs then
    out("SKIP", "professions: no profession API found (C_SkillInfo, GetProfessions), the bundled list cannot follow your professions")
    return
  end
  local report = ns.ProfessionReport(false)
  for _, line in ipairs(report) do out("PASS", "professions route: " .. line) end
  if #profs == 0 then
    out("PASS", "professions: none learned on this character")
  else
    local parts = {}
    for _, p in ipairs(profs) do
      parts[#parts + 1] = ("%s (line %d, skill %d/%d, %d bundled)"):format(p.name, p.line, p.rank, p.max, lines[p.line] or 0)
    end
    out("PASS", "professions: " .. table.concat(parts, "; "))
    for _, p in ipairs(profs) do
      if not lines[p.line] then
        out("SKIP", ("%s has no bundled recipes: only recipes from its window are ranked"):format(p.name))
      end
    end
  end
  if not (C_SpellBook and C_SpellBook.IsSpellKnown) then
    out("SKIP", "known recipes: C_SpellBook.IsSpellKnown missing, a profession window is needed to see what you know")
  else
    local n = 0
    for _, c in pairs(ns.CharDB().knownCount or {}) do n = n + c end
    out("PASS", ("known recipes: %d bundled recipes recognised as learned"):format(n))
  end
end

-- Market volume: the replicate API, the stored scans and the mail subject formats.
local function checkMarket(out)
  local M = ns.Market
  if not M then out("FAIL", "market volume: Market.lua did not load"); return end
  if M.Available() then
    out("PASS", "market scan: C_AuctionHouse.ReplicateItems / GetNumReplicateItems / GetReplicateItemInfo exist (a full scan may be limited by the game to once in a while)")
  else
    out("SKIP", "market scan: the replicate functions are missing, Scan auction house does nothing")
  end
  local st = M.Stats()
  if st.last then
    out("PASS", ("market data: %d scans, last %s, %d of %d tracked items listed in it, prices for %d items, sales records for %d items"):format(
      st.snapshots, ns.FormatAge(ns.Now() - st.last), st.items, st.tracked, st.priced, st.sales))
  else
    out("SKIP", "market data: no scan yet (open the auction house, CraftRank tab, Scan auction house)")
  end
  -- sell-through: time-left values and band lengths (verify in game: what the client really returns)
  local C = C_AuctionHouse
  if not (C and C.GetReplicateItemTimeLeft) then
    out("SKIP", "sell-through: C_AuctionHouse.GetReplicateItemTimeLeft is missing, sold and expired auctions cannot be told apart (reposts still count)")
  else
    local okN, n = pcall(C.GetNumReplicateItems)
    if okN and type(n) == "number" and n > 0 then
      local seen, bad = {}, 0
      for i = 1, math.min(n, 300) do
        local ok, v = pcall(C.GetReplicateItemTimeLeft, i)
        if ok and type(v) == "number" then seen[v] = (seen[v] or 0) + 1 else bad = bad + 1 end
      end
      local keys = {}
      for v in pairs(seen) do keys[#keys + 1] = v end
      table.sort(keys)
      local parts = {}
      for _, v in ipairs(keys) do parts[#parts + 1] = ("%s x%d"):format(tostring(v), seen[v]) end
      local base = seen[4] and "1 (Short = 1 .. Very long = 4)" or (seen[0] and "0 (Short = 0 .. Very long = 3)" or "unclear, assumed 0")
      out(bad == 0 and "PASS" or "FAIL", ("sell-through: time-left values %s; counted from %s"):format(#parts > 0 and table.concat(parts, ", ") or "none", base))
    else
      out("SKIP", "sell-through: GetReplicateItemTimeLeft exists, but no replicate list is loaded to read (scan once, then run this again)")
    end
    if C.GetTimeLeftBandInfo and M.BAND_LOW then
      local diff = {}
      for band = 0, 3 do
        local ok, lo, hi = pcall(C.GetTimeLeftBandInfo, band)
        if ok and type(lo) == "number" and type(hi) == "number" then
          lo, hi = lo / 3600, hi / 3600
          if math.abs(lo - M.BAND_LOW[band]) > 0.01 or math.abs(hi - M.BAND_HIGH[band]) > 0.01 then
            diff[#diff + 1] = ("band %d is %.2f to %.2f h, CraftRank assumes %s to %s"):format(band, lo, hi, M.BAND_LOW[band], M.BAND_HIGH[band])
          end
        else
          diff[#diff + 1] = ("band %d: GetTimeLeftBandInfo gave nothing"):format(band)
        end
      end
      if #diff == 0 then out("PASS", "sell-through: the four time-left bands last as CraftRank assumes (under 30 min, to 2 h, to 12 h, to 48 h)")
      else out("FAIL", "sell-through: " .. table.concat(diff, "; ")) end
    else
      out("SKIP", "sell-through: GetTimeLeftBandInfo missing, the band lengths are assumed (under 30 min, to 2 h, to 12 h, to 48 h)")
    end
  end
  if st.fingerprints and st.fingerprints > 0 then
    out("PASS", ("sell-through: %d auctions fingerprinted in the last scan%s"):format(st.fingerprints,
      st.compared and (", compared with the one before over %.1f h"):format(st.compared) or " (no comparison yet: needs a second scan 15 minutes to 48 hours later)"))
  else
    out("SKIP", "sell-through: no fingerprints stored yet (scan once, and again later)")
  end
  out("PASS", ("auto-scan: %s, at least %d minutes after the last scan%s"):format(ns.db.settings.autoScan and "on" or "off",
    M.AutoGapMinutes(), M.AutoStatus() and (" (" .. M.AutoStatus() .. ")") or ""))
  if ns.AHTab then
    if not AuctionHouseFrame then
      out("SKIP", "AH tab: the auction house window is not loaded yet (open the auction house once, then run this again)")
    elseif ns.AHTab.Tab() and ns.AHTab.Page() then
      local t = ns.AHTab.Tab()
      out("PASS", ("AH tab: CraftRank %s exists (%s)"):format(t.panelTab and "tab" or "button",
        t.panelTab and tostring(ns.AHTab.Template() or "tab template") or "plain button, no tab template worked"))
      -- the properties that decide whether it can be seen: name, parent, shown, alpha, size, level, position, Tabs entry
      for _, l in ipairs(ns.AHTab.Describe()) do out("PASS", "AH tab: " .. l) end
      -- where it sits next to other addons' tabs (Auctionator, Auctioneer, TSM): measured, /crank ahtab lists every tab
      local lines, status, text = ns.AHTab.Diagnose()
      out(status, "AH tab position: " .. text .. (status == "FAIL" and " (run /crank ahtab and send the lines)" or ""))
      local n = 0
      for _, l in ipairs(lines) do if l:find("other addon tab", 1, true) then n = n + 1 end end
      if n > 0 then out("PASS", ("AH tab: %d tab(s) of other addons found in the row, see /crank ahtab"):format(n)) end
    else
      out("FAIL", "AH tab: AuctionHouseFrame exists but the CraftRank tab was not created (/crank errors)")
    end
  end
  if M.MailFormats() then
    out("PASS", "mail: auction mail subject formats known, sold and expired auctions are read when you open the mailbox")
  else
    out("SKIP", "mail: AUCTION_SOLD_MAIL_SUBJECT / AUCTION_EXPIRED_MAIL_SUBJECT missing, your own sell-through is not tracked")
  end
  if not (GetInboxInvoiceInfo and GetInboxHeaderInfo) then
    out("SKIP", "mail: GetInboxInvoiceInfo / GetInboxHeaderInfo missing")
  end
end

local function checkData(out)
  out(ns.db and "PASS" or "FAIL", "saved variables loaded")
  local n = ns.db and #ns.VendorDB.AllItems() or 0
  out(n > 0 and "PASS" or "FAIL", ("vendor data: %d items"):format(n))
  local errs = ns.db and ns.db.errors and #ns.db.errors or 0
  out(errs == 0 and "PASS" or "FAIL", errs == 0 and "no errors recorded" or ("%d error(s) recorded, see /crank errors"):format(errs))
end

-- Faction and training (0.20.0): the faction API, the level, the profession ranks the client reports, the bundled data.
local function checkFaction(out)
  local ok, group, localized = pcall(UnitFactionGroup, "player")
  if not ok then out("FAIL", "UnitFactionGroup failed: " .. tostring(group)); return end
  if group == "Alliance" or group == "Horde" then
    out("PASS", ("faction: UnitFactionGroup gives %s (%s); NPCs of the other faction are never pinned or suggested"):format(group, tostring(localized)))
  else
    out("SKIP", ("faction: UnitFactionGroup gives %s: no faction filter is applied (neutral characters see every NPC)"):format(tostring(group)))
  end
  local okL, lv = pcall(UnitLevel, "player")
  out(okL and type(lv) == "number" and "PASS" or "FAIL", ("character level: %s (Train steps flag a rank that needs a higher level)"):format(tostring(lv)))
  -- the ranks the client reports for your professions against the caps CraftRank assumes (75 / 150 / 225 / 300)
  local caps, odd = {}, {}
  for _, c in ipairs(ns.Training.Caps()) do caps[c] = true end
  for _, p in ipairs(ns.DetectProfessions and ns.DetectProfessions() or {}) do
    if p.max and not caps[p.max] then odd[#odd + 1] = ("%s %d"):format(tostring(p.name), p.max) end
  end
  if #odd == 0 then out("PASS", "profession maximums match the rank caps 75 / 150 / 225 / 300")
  else out("FAIL", "profession maximum is no rank cap: " .. table.concat(odd, ", ") .. " (Train steps would be placed wrongly, send this line)") end
  local td = ns.trainDB
  local n = 0
  if td and td.ranks then for _ in pairs(td.ranks) do n = n + 1 end end
  out(n >= 12 and "PASS" or "FAIL", ("training data: %d professions with ranks, built %s"):format(n, tostring(td and td.built)))
  -- one real lookup: Journeyman of the first profession with data, from an NPC of your faction
  for line in pairs(td and td.ranks or {}) do
    local info = ns.Training.RankInfo(line, 2)
    local w = info.where and info.where[1]
    if w then
      out("PASS", ("training lookup: %s %s by %s (%s) in %s"):format(tostring(line), info.name, tostring(w.name), tostring(w.faction or "neutral"), tostring(w.zone)))
      if not ns.FactionAllows(w.faction) then out("FAIL", "training lookup returned an NPC of the other faction") end
      break
    end
  end
end

-- Runs every check. Returns the result lines (without color codes) for tests.
function ns.SelfTest()
  local lines = {}
  ns.Print("Version " .. ns.version)
  local COLORS = { PASS = "|cff40ff40", FAIL = "|cffff4040", SKIP = "|cffb0b0b0" }
  local function out(status, text)
    lines[#lines + 1] = ("%s: %s"):format(status, text)
    ns.Print(("%s%s|r %s"):format(COLORS[status] or "", status, text))
  end
  local priceItem
  local checks = {
    function() priceItem = checkPriceSource(out) end,
    function() checkMarketValue(out, priceItem) end,
    function() checkWindows(out) end,
    function() checkHooks(out) end,
    function() checkMapPin(out) end,
    function() checkTradeSkill(out) end,
    function() checkCooldowns(out) end,
    function() checkUnlearned(out) end,
    function() checkProfessions(out) end,
    function() checkMarket(out) end,
    function() checkFaction(out) end,
    function() checkData(out) end,
    function() checkGray(out) end,
  }
  ns.Print("Self-test, client build " .. tostring((select(2, GetBuildInfo()))) .. ":")
  for i, check in ipairs(checks) do
    local ok, err = pcall(check)
    if not ok then out("FAIL", ("check %d crashed: %s"):format(i, tostring(err))) end
  end
  local failed = 0
  for _, l in ipairs(lines) do if l:find("^FAIL") then failed = failed + 1 end end
  ns.Print(failed == 0 and "All checks passed." or ("%d check(s) failed."):format(failed))
  ns.Print("Send this output to the developer if anything failed.")
  return lines
end
