local ADDON, ns = ...

ns.name = ADDON

-- The installed version, read from the .toc so no Lua file repeats it. "?" when the client will not say.
do
  local get = (C_AddOns and C_AddOns.GetAddOnMetadata) or GetAddOnMetadata
  local ok, v = false, nil
  if get then ok, v = pcall(get, ADDON, "Version") end
  ns.version = (ok and type(v) == "string" and v ~= "") and v or "?"
end
ns.AH_CUT = 0.05 -- auction house cut on sales

local defaults = {
  settings = {
    onlyProfitable = false,
    useSubCrafts = true,
    cooldownNote = true, -- login note when a profitable cooldown craft is ready
    tooltipLines = true, -- CraftRank block on item tooltips
    useAlts = true,    -- also use recipes of other characters on this realm
    includeUnlearned = true, -- also list recipes nobody has learned (the bundled ones; see Bundled.lua)
    unlearnedAll = false, -- with includeUnlearned: recipes of every profession, not only those of your characters (new installs: off)
    sortKey = "profit", -- column to sort by: item, prof, cost, sell, seen, listed, profit, margin
    minListed = 500, -- Crafts mode: hide crafts with fewer than this many listed on the AH (0 = off; no data = shown)
    sortDesc = true,
    profFilter = "",    -- profession shown in Crafts mode, "" = all
    mode = "crafts",   -- the selected tab: "crafts" | "flips" | "level" | "cooldowns"
    flipSortKey = "profit", -- Vendor flips tab: item, vendor, dist, cost, sell, profit, margin, listed, stock
    flipSortDesc = true,
    flipContinent = false, -- Vendor flips tab: only vendors on your continent
    flipMinProfit = 0,     -- Vendor flips tab: hide flips earning less than this many copper each (0 = off)
    flipMinListed = 0,     -- Vendor flips tab: hide flips with fewer than this many listed on the AH (0 = off; no data = shown)
    preferScan = false, -- price source: false = a price addon first (Auctioneer, Auctionator), true = CraftRank's own scan first
    announceFlips = true,
    autoScan = false,   -- scan the auction house by itself when it opens (off by default: settingsVersion 6 below; Market.lua, AUCTION_HOUSE_SHOW)
    autoScanGap = 15,   -- minutes that must have passed since the last scan before an automatic one starts
    matsInBags = false, -- only crafts you can make once from bags and bank
    hideRare = false,  -- hide items the price source has seen fewer than minSeen times
    minSeen = 5,
    maxDepth = 4,
    levelBudget = 0,    -- Leveling tab: most the materials of ONE craft may cost (copper); 0 = automatic (see Leveling.lua markPricey)
    minimap = { hide = false, angle = 200 },
  },
  shopQty = {},      -- [recipeID] = number of crafts last used in the shopping list
  levelPlans = {},   -- [charKey#line] = { legs = { { recipe, from, to } }, excluded = { [recipeID] = true } }: the Leveling route the user picked (0.23.0 saved `choices`, same ranges)
  ignored = {},      -- [itemID] = true: items hidden with "Hide this item" in the row menu (/crank unhide, options page)
  colorGray = {},    -- [recipeID] = skill at which the craft turns gray, as the client reports it (maxTrivialLevel; Leveling.lua ns.NoteGray)
  colorSeen = {},    -- [recipeID] = { yLo, yHi, gLo, gHi, tLo, tHi }: colour edges narrowed by what this account saw in its profession windows (Leveling.lua ns.NoteColor; 0 = no bound)
  settingsVersion = 7, -- one-time settings migrations done (see ADDON_LOADED)
  errors = {},       -- last 20 caught errors, see /crank errors
  introSeen = false, -- true once the window was opened (stops the login hint)
  tourDone = false, -- the guided tour was finished or skipped once (the ? button and /crank tour replay it)
  tourStarts = 0, -- automatic tour starts so far (a window closed before the end gets it again, up to 3 times)
  tourHint = false, -- one chat line about the tour is still to be shown (set once for users from before the tour)
  pricesAt = 0,      -- server time CraftRank last saw the AH prices change (0 = unknown)
  priceSig = 0,      -- fingerprint of the prices at that moment
  chars = {},   -- [charKey] = { recipes = { [recipeID] = recipe }, scanned = { [profession] = server time } }
  vendor = {},  -- [itemID] = copper per single item bought from a vendor (unlimited stock)
  vendorItems = {}, -- [itemID] = { price, vendor, zone, limited } for vendor flips
  market = {},  -- [realm] = { snaps, sellers, browse, sales, mails }: auction house volume, see Market.lua
}

local function applyDefaults(dst, src)
  for k, v in pairs(src) do
    if type(v) == "table" then
      if type(dst[k]) ~= "table" then dst[k] = {} end
      applyDefaults(dst[k], v)
    elseif dst[k] == nil then
      dst[k] = v
    end
  end
end

-- What Listed means and why Min listed exists (the Min listed hint, its tooltip and the tour say the same).
ns.MIN_LISTED_HELP = "Listed = how many are on the AH now. Few listed usually means few buyers: such items may not sell. Min listed hides crafts below that number (default 500). A row tooltip also says how fast it sells."

function ns.Print(...)
  print("|cff33ff99CraftRank|r:", ...)
end

function ns.CharKey()
  return (UnitName("player") or "?") .. "-" .. (GetRealmName() or "?")
end

function ns.CharDB()
  local key = ns.CharKey()
  local c = CraftRankDB.chars[key]
  if type(c) ~= "table" then c = {}; CraftRankDB.chars[key] = c end
  if type(c.recipes) ~= "table" then c.recipes = {} end -- older or damaged saved data
  return c
end


-- NPC id of a unit (from its GUID), or nil.
function ns.UnitNpcID(unit)
  local ok, id = pcall(function()
    local guid = UnitGUID(unit)
    return guid and tonumber((select(6, strsplit("-", guid))))
  end)
  return ok and id or nil
end

-- Error safety net. Every script, event handler, timer and slash command of the addon runs through
-- ns.Safe: an error is stored (last 20, in CraftRankDB.errors), announced once per session, and
-- swallowed, so a bug here never breaks the default UI. Return values and arguments pass through.
local MAX_ERRORS = 20
local pendingErrors = {} -- errors that happen before the saved variables are loaded

function ns.ReportError(label, msg, stack)
  local list = ns.db and ns.db.errors or pendingErrors
  label = tostring(label or "?")
  msg = tostring(msg):sub(1, 400)
  local last = list[#list]
  if last and last.label == label and last.msg == msg then
    last.count = (last.count or 1) + 1
  else
    list[#list + 1] = { label = label, msg = msg, stack = stack, time = time and time() or 0, count = 1 }
    while #list > MAX_ERRORS do table.remove(list, 1) end
  end
  if not ns.errorShown then
    ns.errorShown = true
    print("|cff33ff99CraftRank|r hit an error, /crank errors shows details")
  end
end

local function errorHandler(msg)
  local stack
  if debugstack then
    local ok, s = pcall(debugstack, 3, 8, 0)
    if ok and type(s) == "string" then stack = s:sub(1, 600) end
  end
  return { msg = msg, stack = stack }
end

local function finish(label, ok, ...)
  if ok then return ... end
  local info = ...
  ns.ReportError(label, info.msg, info.stack)
  if CRAFTRANK_RAISE then error(tostring(info.msg), 0) end -- tests only: let failures show
end

function ns.Safe(fn, label)
  if type(fn) ~= "function" then return fn end
  return function(...) return finish(label, xpcall(fn, errorHandler, ...)) end
end

-- frame:SetScript / HookScript / C_Timer.After with the safety net.
function ns.OnScript(frame, script, fn, label)
  frame:SetScript(script, ns.Safe(fn, label or script))
end
function ns.OnHook(frame, script, fn, label)
  frame:HookScript(script, ns.Safe(fn, label or script))
end
function ns.After(seconds, fn, label)
  C_Timer.After(seconds, ns.Safe(fn, label or "timer"))
end

-- Returns a function that runs `fn` once, `delay` seconds after the first call of a burst.
function ns.Debounce(delay, fn, label)
  local pending = false
  return function()
    if pending then return end
    pending = true
    ns.After(delay, function() pending = false; fn() end, label)
  end
end

-- Seconds since the game started (GetTime), 0 where it is missing.
function ns.Clock()
  return GetTime and GetTime() or 0
end

function ns.PrintErrors()
  local list = ns.db and ns.db.errors or pendingErrors
  if #list == 0 then ns.Print("No errors recorded."); return end
  ns.Print(("%d error(s), newest last. /crank errors clear wipes them."):format(#list))
  for i, e in ipairs(list) do
    ns.Print(("%d. [%s]%s %s"):format(i, tostring(e.label or "?"), (e.count or 1) > 1 and (" x" .. e.count) or "", tostring(e.msg)))
    if type(e.stack) == "string" then
      for line in e.stack:gmatch("[^\n]+") do ns.Print("    " .. line) end
    end
  end
end

local f = CreateFrame("Frame")
f:RegisterEvent("ADDON_LOADED")
f:RegisterEvent("PLAYER_LOGIN")
ns.OnScript(f, "OnEvent", function(self, event, name)
  if event == "PLAYER_LOGIN" then
    -- One hint until the window was opened once.
    if ns.db and not ns.db.introSeen then
      print("|cff33ff99CraftRank|r loaded. Click the minimap button or type /crank.")
    end
    -- Users from before the tour hear about it once.
    if ns.db and ns.db.tourHint then
      ns.db.tourHint = false
      ns.Print("New: a quick tour, click ? in the CraftRank window.")
    end
    -- Give price addons a moment, then look for cooldown crafts that are ready.
    if ns.db and ns.AnnounceCooldowns then
      ns.After(5, ns.AnnounceCooldowns, "cooldown note")
    end
    return
  end
  if name ~= ADDON then return end
  -- A new install has no saved variables at all: it gets today's defaults and none of the one-time migrations below.
  local fresh = type(CraftRankDB) ~= "table" or (CraftRankDB.settings == nil and CraftRankDB.settingsVersion == nil)
  CraftRankDB = CraftRankDB or {}
  -- Someone who already used the window does not get the tour started for them, only one line about it.
  if CraftRankDB.tourDone == nil and CraftRankDB.introSeen == true then
    CraftRankDB.tourDone = true
    CraftRankDB.tourHint = true
  end
  CraftRankDB.helpDismissed = nil -- the quick-start strip was replaced by the tour
  local priorVersion = fresh and defaults.settingsVersion or (CraftRankDB.settingsVersion or 0)
  -- 0.24.0: unlearnedAll is off for new installs. A profile that never stored the two choices had both on, and keeps it.
  if not fresh then
    if type(CraftRankDB.settings) ~= "table" then CraftRankDB.settings = {} end
    local kept = CraftRankDB.settings
    if kept.includeUnlearned == nil then kept.includeUnlearned = true end
    if kept.unlearnedAll == nil then kept.unlearnedAll = true end
  end
  applyDefaults(CraftRankDB, defaults)
  for _, e in ipairs(pendingErrors) do CraftRankDB.errors[#CraftRankDB.errors + 1] = e end
  wipe(pendingErrors)
  -- Older versions had a Sort button (profit or margin).
  local st = CraftRankDB.settings
  if st.sortBy then st.sortKey = st.sortBy; st.sortBy = nil end
  -- 0.13.0: everyone starts with all professions and all recipes listed, once. Their later choice stays.
  if priorVersion < 2 then
    st.includeUnlearned, st.unlearnedAll = true, true
    CraftRankDB.settingsVersion = 2
  end
  -- 0.13.0: Gold/day and Hide low volume (0.12.0) are gone; the Market column became Listed.
  if st.sortKey == "gold" then st.sortKey = "profit" elseif st.sortKey == "market" then st.sortKey = "listed" end
  st.hideLowVolume, st.minPerDay, CraftRankDB.marketSortDone = nil, nil, nil
  -- 0.20.0: vendors, trainers and quest givers of the other faction are never used, so My faction only is gone.
  st.flipFaction = nil
  -- 0.14.0: Crafts and Vendor flips are tabs with their own sorting. The old Show button's choice is the
  -- selected tab, and the sort the list had in flips mode carries over to the flips tab.
  if priorVersion < 3 then
    if st.mode ~= "flips" then st.mode = "crafts" end
    if st.mode == "flips" then
      local map = { item = "item", prof = "vendor", cost = "cost", sell = "sell", listed = "listed", profit = "profit", margin = "margin" }
      st.flipSortKey = map[st.sortKey] or "profit"
      st.flipSortDesc = st.sortDesc ~= false
    end
    CraftRankDB.settingsVersion = 3
  end
  -- 0.24.0: new installs list your own professions only; nothing changes for an existing profile (its two choices were
  -- stored above if it had none).
  if priorVersion < 4 then CraftRankDB.settingsVersion = 4 end
  -- The Leveling route is made of legs; 0.23.0 saved the same ranges as `choices`.
  if priorVersion < 5 then
    local plans = CraftRankDB.levelPlans
    if type(plans) == "table" then
      for id, d in pairs(plans) do
        if type(d) ~= "table" then
          plans[id] = nil
        else
          if d.legs == nil and d.choices ~= nil then d.legs = d.choices end
          d.choices = nil
        end
      end
    end
    CraftRankDB.settingsVersion = 5
  end
  -- Unreleased: auto-scan is off by default. Everyone who had it on is turned off once here; a tick on the CraftRank tab
  -- (or /crank autoscan on) is kept from then on. A new install starts at version 6 and never runs this.
  if priorVersion < 6 then
    st.autoScan = false
    CraftRankDB.settingsVersion = 6
  end
  -- Unreleased: Min listed starts at 500. A profile still on the old default (100) is moved once; any other number
  -- someone typed is theirs and stays.
  if priorVersion < 7 then
    if st.minListed == 100 then st.minListed = 500 end
    CraftRankDB.settingsVersion = 7
  end
  ns.db = CraftRankDB
  self:UnregisterEvent("ADDON_LOADED")
  -- Each part starts on its own, so one failing part does not stop the others.
  for _, part in ipairs({ "OnLoad", "InitMinimap", "InitTooltip", "InitOptions" }) do
    if ns[part] then ns.Safe(ns[part], part)() end
  end
end, "core event")

local function debug()
  ns.Print("Version " .. ns.version)
  local _, build, _, iface = GetBuildInfo()
  ns.Print(("Client build %s, interface %s"):format(tostring(build), tostring(iface)))
  ns.Print("Price source: " .. (ns.Prices.SourceName() or "|cffff4040none found|r"))
  local checks = {
    "C_TradeSkillUI.GetRecipeSchematic",
    "C_TradeSkillUI.GetRecipeInfo",
    "C_TradeSkillUI.GetBaseProfessionInfo",
    "C_TradeSkillUI.GetAllRecipeIDs",
    "C_TradeSkillUI.GetFilteredRecipeIDs",
    "GetMerchantItemLink",
    "C_AuctionHouse.ReplicateItems",
    "C_AuctionHouse.GetReplicateItemInfo",
    "GetInboxInvoiceInfo",
  }
  for _, path in ipairs(checks) do
    local obj = _G
    for part in path:gmatch("[^%.]+") do obj = obj and obj[part] end
    ns.Print(("%s: %s"):format(path, obj and "|cff40ff40ok|r" or "|cffff4040missing|r"))
  end
  local n, profs = 0, {}
  for _, r in pairs(ns.CharDB().recipes) do
    n = n + 1
    local p = type(r) == "table" and r.profession or "?"
    profs[p] = (profs[p] or 0) + 1
  end
  if ns.ProfessionReport then
    local lines = ns.ProfessionReport(false)
    for _, line in ipairs(lines) do ns.Print("professions: " .. line) end
  end
  ns.Print(("%d recipes stored for %s"):format(n, ns.CharKey()))
  ns.Print("Last profession scan: " .. (ns.lastScan or "none this session") .. " (/crank chars has the time per profession)")
  local ls = ns.LevelStats and ns.LevelStats()
  if ls and ls.nodata > 0 then
    table.sort(ls.nodataIDs)
    ns.Print(("Leveling: %d crafts have no skill data and are left out of the table and the plan. First %d:"):format(ls.nodata, math.min(10, #ls.nodataIDs)))
    for i = 1, math.min(10, #ls.nodataIDs) do
      local a = ns.recipeDB and ns.recipeDB.all[ls.nodataIDs[i]]
      ns.Print("  " .. (a and a[6] or tostring(ls.nodataIDs[i])))
    end
  end
  for p, c in pairs(profs) do ns.Print(("  %s: %d"):format(p, c)) end
  -- Raw Auctioneer answer for one priced item, so you can confirm what the second value (Seen) is.
  local sample
  local ids = {}
  for _, r in pairs(ns.CharDB().recipes) do
    if type(r) == "table" and type(r.output) == "number" then ids[#ids + 1] = r.output end
  end
  table.sort(ids)
  if #ids == 0 then ids = ns.VendorDB.AllItems(); table.sort(ids) end
  for i = 1, math.min(#ids, 200) do
    if ns.Prices.AH(ids[i]) then sample = ids[i]; break end
  end
  sample = sample or ids[1]
  if sample then
    local lines = ns.Prices.DescribeAuctioneer(sample)
    if lines then
      ns.Print(("AucAdvanced.API.GetMarketValue(\"item:%d\") for %s:"):format(sample, ns.ItemName(sample)))
      for _, l in ipairs(lines) do ns.Print("  " .. l) end
      ns.Print("  Value #1 should be the price in copper, #2 the seen count. Tell the author if it is not.")
    else
      ns.Print("AucAdvanced API not loaded: no seen counts (Seen column shows a dash).")
    end
  end
  local vi = 0
  for _ in pairs(ns.db.vendorItems) do vi = vi + 1 end
  ns.Print(("%d vendor items from your own visits"):format(vi))
  if ns.Market then
    local st = ns.Market.Stats()
    ns.Print(("Market: %d scans, last %s, %d of %d tracked items listed in it, prices for %d items, sales records for %d items; mail subjects %s"):format(
      st.snapshots, st.last and ns.FormatAge(ns.Now() - st.last) or "never", st.items, st.tracked, st.priced, st.sales,
      ns.Market.MailFormats() and "known" or "|cffff4040missing|r"))
    local w = ns.Market.lastWait
    if w then
      ns.Print(("Last scan request: %s after %d s, %d list events, %d dropped messages, list size %d before, %d now"):format(
        tostring(w.outcome), w.waited or 0, w.events or 0, w.dropped or 0, w.n0 or 0, w.n or 0))
    end
  end
  ns.Print(("Bundled vendor data: %s, TylesserData: %s"):format(ns.vendorDB and ns.vendorDB.built or "missing",
    ns.VendorDB.HasLive() and "|cff40ff40loaded|r" or "not installed"))
end

-- Lists the stored characters (/crank chars, and the status line click).
function ns.PrintChars()
  local n = 0
  for _, key in ipairs(ns.PoolKeys()) do
    local data = type(ns.db.chars[key]) == "table" and ns.db.chars[key] or {}
    local recipes = type(data.recipes) == "table" and data.recipes or {}
    local count, profs, seen = 0, {}, {}
    for _, r in pairs(recipes) do
      count = count + 1
      local p = type(r) == "table" and r.profession or "?"
      if not seen[p] then seen[p] = true; profs[#profs + 1] = p end
    end
    table.sort(profs)
    local scanned = type(data.scanned) == "table" and data.scanned or {}
    for i, p in ipairs(profs) do
      local at = scanned[p]
      if at then
        local age = ns.Now() - at
        local text = ns.FormatAge(age)
        profs[i] = p .. " " .. (age > 14 * 86400 and ("|cffff9933" .. text .. "|r") or text)
      end
    end
    ns.Print(("  %s%s: %d recipes%s"):format(key, key == ns.CharKey() and " (this character)" or "", count,
      #profs > 0 and (" (" .. table.concat(profs, ", ") .. ")") or ""))
    -- the professions the client reported (only readable while that character is logged in)
    local known = type(data.professions) == "table" and data.professions or {}
    if #known > 0 then
      local bits = {}
      for _, p in ipairs(known) do
        if type(p) == "table" then bits[#bits + 1] = ("%s %d/%d"):format(tostring(p.name or ns.LineName(p.line) or p.line), tonumber(p.rank) or 0, tonumber(p.max) or 0) end
      end
      ns.Print(("      professions: %s, read %s ago"):format(table.concat(bits, ", "), data.profAt and ns.FormatAge(ns.Now() - data.profAt) or "a while"))
    else
      ns.Print(key == ns.CharKey() and "      professions: none detected, /crank professions shows what the client reports"
        or "      professions: not read yet, log in once on this character with this version")
    end
    n = n + 1
  end
  for key in pairs(ns.db.chars) do
    local listed = false
    for _, k in ipairs(ns.PoolKeys()) do if k == key then listed = true end end
    if not listed then ns.Print(("  %s: not used (other realm or alts turned off)"):format(key)) end
  end
  ns.Print("/crank forget <name> drops a stored character.")
end

SLASH_CRAFTRANK1 = "/craftrank"
SLASH_CRAFTRANK2 = "/crank"
SlashCmdList.CRAFTRANK = ns.Safe(function(msg)
  msg = (msg or ""):lower():match("^%s*(.-)%s*$")
  if not ns.db then
    ns.Print("Saved data is not loaded yet. Try again in a moment, or /crank errors.")
    return
  end
  if msg == "debug" then
    debug()
  elseif msg:match("^top") then
    local n = tonumber(msg:match("top%s+(%d+)")) or 10
    ns.PrintTop(n)
  elseif msg:match("^flips") then
    local n = tonumber(msg:match("flips%s+(%d+)")) or 10
    ns.PrintFlips(n)
  elseif msg:match("^level") then
    -- /crank level [skill]: the Leveling tab, optionally with a target skill; /crank level print: the plan in chat
    if msg:match("^level%s+print") then
      if ns.LevelPrint then ns.LevelPrint() end
      return
    end
    if msg:match("^level%s+reset") then
      -- /crank level reset: forget the legs picked and recipes excluded for the picked profession
      local pick = ns.Leveling and ns.Leveling.Pick()
      if pick and ns.Leveling.HasPath(pick) then
        ns.Leveling.Reset(pick)
        ns.Print(("Leveling route of %s reset to the suggestion."):format(pick.label))
        if ns.LevelPathChanged then ns.LevelPathChanged() end
      else
        ns.Print("Nothing picked or excluded: the route is the suggestion.")
      end
      return
    end
    if msg:match("^level%s+budget") then
      -- /crank level budget <amount|auto>: the most the materials of one craft may cost
      local arg = msg:match("^level%s+budget%s*(.-)$") or ""
      if arg ~= "" then
        local n = arg == "auto" and 0 or ns.ParseMoney(arg)
        if not n then ns.Print("Use an amount like 5g or 50s, or auto."); return end
        ns.db.settings.levelBudget = n
        if ns.LevelPathChanged then ns.LevelPathChanged() end
      end
      local b = ns.Leveling and ns.Leveling.Budget()
      ns.Print(b and ("Leveling budget: %s of materials per craft."):format(ns.Money(b)) or "Leveling budget: auto. Set it with /crank level budget <amount>.")
      return
    end
    local target = tonumber(msg:match("^level%s+(%d+)"))
    if target then ns.db.settings.levelTarget = target end
    ns.db.settings.mode = "level"
    local f = ns.EnsureUI()
    if f:IsShown() then ns.RefreshUI(true) else ns.ToggleUI() end
  elseif msg == "cooldowns" then
    ns.db.settings.mode = "cooldowns"
    local f = ns.EnsureUI()
    if f:IsShown() then ns.RefreshUI(true) else ns.ToggleUI() end
  elseif msg:match("^pin%s+%d+") then
    -- Pin the vendor of entry n from the last "/crank flips" list (profitable entries only).
    local n = tonumber(msg:match("pin%s+(%d+)"))
    local i = 0
    for _, row in ipairs(ns.lastFlips or {}) do
      if row.profit > 0 then
        i = i + 1
        if i == n then ns.VendorDB.Pin(row.where[1], ns.ItemName(row.itemID)); return end
      end
    end
    ns.Print("Run /crank flips first, then /crank pin <number>.")
  elseif msg == "version" then
    ns.Print("Version " .. ns.version)
  elseif msg == "selftest" then
    ns.SelfTest()
  elseif msg == "errors" then
    ns.PrintErrors()
  elseif msg == "errors clear" then
    wipe(ns.db.errors)
    ns.errorShown = false
    ns.Print("Errors cleared.")
  elseif msg == "options" or msg == "config" then
    if ns.OpenOptions then ns.OpenOptions() end
  elseif msg:match("^minseen") then
    local n = tonumber(msg:match("minseen%s+(%d+)"))
    if n then
      ns.db.settings.minSeen = math.max(1, n)
      if ns.SettingsChanged then ns.SettingsChanged() end
    end
    ns.Print(("Rarely seen means fewer than %d sightings. Set it with /crank minseen <n>."):format(ns.db.settings.minSeen))
  elseif msg:match("^minlisted") then
    local n = tonumber(msg:match("minlisted%s+(%d+)"))
    if n then
      ns.db.settings.minListed = math.min(n, 999999)
      if ns.SettingsChanged then ns.SettingsChanged() end
    end
    local v = ns.db.settings.minListed
    ns.Print(v > 0 and ("Crafts with fewer than %d listed on the AH are hidden (crafts without listing data stay). /crank minlisted 0 turns it off."):format(v)
      or "Min listed is off. /crank minlisted <n> hides crafts with fewer than n listed.")
  elseif msg:match("^autoscan") then
    -- /crank autoscan: on or off; /crank autoscan <minutes>: the minimum gap between automatic scans
    local s, n = ns.db.settings, tonumber(msg:match("autoscan%s+(%d+)"))
    if n then s.autoScanGap = math.max(1, math.min(1440, n)); s.autoScan = true
    elseif msg:match("autoscan%s+on") then s.autoScan = true
    elseif msg:match("autoscan%s+off") then s.autoScan = false
    else s.autoScan = not s.autoScan end
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print(("Scan when the auction house opens: %s (at least %d minutes after the last scan). /crank autoscan on|off|<minutes>."):format(
      s.autoScan and "on" or "off", ns.Market and ns.Market.AutoGapMinutes() or s.autoScanGap))
  elseif msg == "ahtab" then
    -- where the CraftRank tab of the auction house sits and why (other addons add tabs to the same row)
    if not ns.AHTab then return end
    local lines, status, text = ns.AHTab.Diagnose()
    for _, l in ipairs(lines) do ns.Print("  " .. l) end
    ns.Print(("AH tab: %s, %s"):format(status, text))
  elseif msg == "scanmarket" then
    if ns.Market then ns.Market.RequestScan() end
  elseif msg == "scanmarket clear" then
    if ns.Market then ns.Market.Clear(); ns.Print("Market data of this realm cleared.") end
  elseif msg == "market" then
    local st = ns.Market and ns.Market.Stats()
    if not st then return end
    ns.Print(("Market data: %d scans, %s, %d of %d tracked items listed in the last scan, prices for %d items, sales records for %d items."):format(
      st.snapshots, st.last and ("last " .. ns.FormatAge(ns.Now() - st.last)) or "never scanned (open the auction house, CraftRank tab)",
      st.items, st.tracked, st.priced, st.sales))
  elseif msg:match("^source") then
    -- /crank source scan|addon: which prices come first
    local arg, s = msg:match("^source%s+(%a+)"), ns.db.settings
    if arg == "scan" or arg == "addon" then
      s.preferScan = arg == "scan"
      ns.Prices.ClearCache()
      if ns.SettingsChanged then ns.SettingsChanged() end
    end
    ns.Print(("Prices: %s first. Sources found: %s. /crank source scan|addon changes it."):format(
      s.preferScan and "CraftRank scan" or "a price addon", ns.Prices.SourceName() or "none"))
  elseif msg:match("^unlearned") then
    -- /crank unlearned: on or off; /crank unlearned mine|all: whose professions the unlearned recipes come from
    local s, arg = ns.db.settings, msg:match("^unlearned%s+(%a+)")
    if arg == "all" or arg == "mine" then
      s.unlearnedAll = arg == "all"
      s.includeUnlearned = true
    else
      s.includeUnlearned = not s.includeUnlearned
    end
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print(("Unlearned recipes: %s (%s). /crank unlearned mine|all picks the professions."):format(
      s.includeUnlearned and "shown" or "hidden", s.unlearnedAll and "all professions" or "only your characters' professions"))
  elseif msg == "tooltip" then
    ns.db.settings.tooltipLines = not ns.db.settings.tooltipLines
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print("CraftRank lines on item tooltips: " .. (ns.db.settings.tooltipLines and "on" or "off"))
  elseif msg == "cooldown" then
    ns.db.settings.cooldownNote = not ns.db.settings.cooldownNote
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print("Login note for ready cooldown crafts: " .. (ns.db.settings.cooldownNote and "on" or "off"))
  elseif msg == "announce" then
    ns.db.settings.announceFlips = not ns.db.settings.announceFlips
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print("Vendor flip note in chat: " .. (ns.db.settings.announceFlips and "on" or "off"))
  elseif msg == "minimap" then
    ns.db.settings.minimap.hide = not ns.db.settings.minimap.hide
    if ns.UpdateMinimapButton then ns.UpdateMinimapButton() end
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print("Minimap button: " .. (ns.db.settings.minimap.hide and "hidden" or "shown"))
  elseif msg == "chars" then
    ns.PrintChars()
  elseif msg == "professions" then
    ns.PrintProfessions()
  elseif msg == "events" then
    -- which event vendors count as there now, and why (the client calendar, the dates in the data, or a visit this session)
    if ns.Events then for _, l in ipairs(ns.Events.Report()) do ns.Print("events: " .. l) end end
  elseif msg:match("^forget") then
    local name = msg:match("^forget%s+(.+)$")
    if not name then ns.Print("Usage: /crank forget <character name>"); return end
    local found
    for key in pairs(ns.db.chars) do
      if key:lower() == name or (key:match("^([^-]+)") or key):lower() == name then found = key end
    end
    if not found then ns.Print(("No stored character named %s. /crank chars lists them."):format(name))
    elseif found == ns.CharKey() then ns.Print("That is this character. /crank reset clears its recipes.")
    else
      ns.db.chars[found] = nil
      ns.Print(("Forgot %s."):format(found))
      if ns.RefreshUI then ns.RefreshUI() end
    end
  elseif msg == "refresh" then
    -- The window follows scans and profession windows by itself; this reads prices and recipes again on request.
    ns.RefreshUI()
    ns.Print("Prices and recipes read again.")
  elseif msg == "unhide" then
    local n = ns.UnhideAll()
    ns.Print(n > 0 and ("%d hidden item%s shown again."):format(n, n == 1 and "" or "s") or "No items are hidden. Right-click a row, Hide this item, hides one.")
    if ns.SettingsChanged then ns.SettingsChanged() end
  elseif msg == "reset" then
    ns.CharDB().recipes = {}
    ns.Print("Recipes for this character cleared. Open your profession windows again.")
  elseif msg == "tour" then
    if ns.Tour then ns.Tour.Start() end
  elseif msg == "settings" then
    if ns.ShowSettings then ns.ShowSettings() end
  elseif msg == "help" then
    ns.Print("/crank - toggle window")
    ns.Print("/crank help - this list")
    ns.Print("/crank tour - the guided tour of the window (also the ? button in its title bar)")
    ns.Print("/crank settings - the settings panel (also the Settings button in its title bar)")
    ns.Print("/crank top [n] - print top n crafts to chat")
    ns.Print("/crank flips [n] - print top n vendor flips to chat")
    ns.Print("/crank pin <n> - map pin on the vendor of flip n")
    ns.Print("/crank minseen <n> - what counts as rarely seen on the AH")
    ns.Print("/crank minlisted <n> - hide crafts with fewer than n listed on the AH (0 = off)")
    ns.Print("/crank autoscan on|off|<minutes> - scan by itself when the auction house opens, at most every n minutes (default off, 15)")
    ns.Print("/crank scanmarket - scan the whole auction house (auction house open): listed counts, sales estimates and CraftRank's own prices")
    ns.Print("/crank ahtab - where the CraftRank tab of the auction house sits next to other addons' tabs (open the auction house first)")
    ns.Print("/crank market - what the market data holds (scanmarket clear forgets it)")
    ns.Print("/crank source scan|addon - which prices come first: CraftRank's own scan or Auctioneer/Auctionator")
    ns.Print("/crank unlearned [mine|all] - show recipes you have not learned, from your professions or all")
    ns.Print("/crank tooltip - toggle the CraftRank lines on item tooltips")
    ns.Print("/crank cooldown - toggle the login note for ready cooldown crafts")
    ns.Print("/crank announce - toggle the flip note when you open a vendor")
    ns.Print("/crank level [skill] - the Leveling tab (a target skill is optional), /crank level print - the plan in chat, /crank level budget <amount|auto>, /crank level reset")
    ns.Print("/crank cooldowns - the Cooldowns tab: Transmutes, Mooncloth and the Salt Shaker by profit per day")
    ns.Print("/crank options - open the options page")
    ns.Print("/crank minimap - show or hide the minimap button")
    ns.Print("/crank errors - show caught errors (errors clear wipes them)")
    ns.Print("/crank selftest - check the addon against this client (send the output if something fails)")
    ns.Print("/crank version - the installed version")
    ns.Print("/crank debug - check setup")
    ns.Print("/crank professions - what the client reports about your professions (three routes) and what CraftRank made of it")
    ns.Print("/crank events - which holiday events are on, and so which event vendors CraftRank may suggest")
    ns.Print("/crank chars - characters whose recipes are stored, with the professions read and when")
    ns.Print("/crank forget <name> - drop a stored character")
    ns.Print("/crank refresh - read prices and recipes again (the window does this by itself after a scan)")
    ns.Print("/crank unhide - show every item hidden with Hide this item (row right-click menu)")
    ns.Print("/crank reset - forget this character's recipes")
  else
    ns.ToggleUI()
  end
end, "slash command")
