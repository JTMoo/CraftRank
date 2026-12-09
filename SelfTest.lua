local _, ns = ...

-- /crank selftest: quick checks against the real client. Everything runs in pcall and nothing is
-- changed except that the main window and the shopping panel get built (hidden).

local COMMON = { 2589, 2592, 2770, 4306, 2447 } -- Linen Cloth, Wool Cloth, Copper Ore, Silk Cloth, Peacebloom

local function typeName(v) return v == nil and "nil" or type(v) end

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
    out("SKIP", "market scan: the replicate functions are missing, Scan market does nothing")
  end
  local st = M.Stats()
  if st.last then
    out("PASS", ("market data: %d scans, last %s, %d of %d tracked items listed in it, prices for %d items, sales records for %d items"):format(
      st.snapshots, ns.FormatAge(ns.Now() - st.last), st.items, st.tracked, st.priced, st.sales))
  else
    out("SKIP", "market data: no scan yet (open the auction house, CraftRank tab, Scan auction house)")
  end
  if ns.AHTab then
    if not AuctionHouseFrame then
      out("SKIP", "AH tab: the auction house window is not loaded yet (open the auction house once, then run this again)")
    elseif ns.AHTab.Tab() and ns.AHTab.Page() then
      local t = ns.AHTab.Tab()
      out("PASS", ("AH tab: CraftRank %s exists (%s)"):format(t.panelTab and "tab" or "button", t.panelTab and "PanelTabButtonTemplate" or "plain button, the template was not available"))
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
    function() checkUnlearned(out) end,
    function() checkProfessions(out) end,
    function() checkMarket(out) end,
    function() checkData(out) end,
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
