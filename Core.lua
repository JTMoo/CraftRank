local ADDON, ns = ...

ns.name = ADDON
ns.AH_CUT = 0.05 -- auction house cut on sales

local defaults = {
  settings = {
    onlyProfitable = false,
    useSubCrafts = true,
    cooldownNote = true, -- login note when a profitable cooldown craft is ready
    tooltipLines = true, -- CraftRank block on item tooltips
    useAlts = true,    -- also use recipes of other characters on this realm
    includeUnlearned = false,
    sortKey = "profit", -- column to sort by: item, prof, cost, sell, seen, profit, margin
    sortDesc = true,
    profFilter = "",    -- profession shown in Crafts mode, "" = all
    mode = "crafts",   -- "crafts" | "flips"
    announceFlips = true,
    hideRare = false,  -- hide items the price source has seen fewer than minSeen times
    minSeen = 5,
    maxDepth = 4,
    minimap = { hide = false, angle = 200 },
  },
  shopQty = {},      -- [recipeID] = number of crafts last used in the shopping list
  introSeen = false, -- true once the window was opened (stops the login hint)
  chars = {},   -- [charKey] = { recipes = { [recipeID] = recipe } }
  vendor = {},  -- [itemID] = copper per single item bought from a vendor (unlimited stock)
  vendorItems = {}, -- [itemID] = { price, vendor, zone, limited } for vendor flips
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

function ns.Print(...)
  print("|cff33ff99CraftRank|r:", ...)
end

function ns.CharKey()
  return (UnitName("player") or "?") .. "-" .. (GetRealmName() or "?")
end

function ns.CharDB()
  local key = ns.CharKey()
  CraftRankDB.chars[key] = CraftRankDB.chars[key] or { recipes = {} }
  return CraftRankDB.chars[key]
end

local f = CreateFrame("Frame")
f:RegisterEvent("ADDON_LOADED")
f:RegisterEvent("PLAYER_LOGIN")
f:SetScript("OnEvent", function(self, event, name)
  if event == "PLAYER_LOGIN" then
    -- One hint until the window was opened once.
    if ns.db and not ns.db.introSeen then
      print("|cff33ff99CraftRank|r loaded. Click the minimap coin or type /crank.")
    end
    -- Give price addons a moment, then look for cooldown crafts that are ready.
    if ns.db and ns.AnnounceCooldowns then
      C_Timer.After(5, function() pcall(ns.AnnounceCooldowns) end)
    end
    return
  end
  if name ~= ADDON then return end
  CraftRankDB = CraftRankDB or {}
  applyDefaults(CraftRankDB, defaults)
  -- Older versions had a Sort button (profit or margin).
  local st = CraftRankDB.settings
  if st.sortBy then st.sortKey = st.sortBy; st.sortBy = nil end
  ns.db = CraftRankDB
  self:UnregisterEvent("ADDON_LOADED")
  if ns.OnLoad then ns.OnLoad() end
  if ns.InitMinimap then ns.InitMinimap() end
  if ns.InitTooltip then ns.InitTooltip() end
  if ns.InitOptions then ns.InitOptions() end
end)

local function debug()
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
  }
  for _, path in ipairs(checks) do
    local obj = _G
    for part in path:gmatch("[^%.]+") do obj = obj and obj[part] end
    ns.Print(("%s: %s"):format(path, obj and "|cff40ff40ok|r" or "|cffff4040missing|r"))
  end
  local n, profs = 0, {}
  for _, r in pairs(ns.CharDB().recipes) do
    n = n + 1
    profs[r.profession] = (profs[r.profession] or 0) + 1
  end
  ns.Print(("%d recipes stored for %s"):format(n, ns.CharKey()))
  for p, c in pairs(profs) do ns.Print(("  %s: %d"):format(p, c)) end
  -- Raw Auctioneer answer for one priced item, so you can confirm what the second value (Seen) is.
  local sample
  local ids = {}
  for _, r in pairs(ns.CharDB().recipes) do ids[#ids + 1] = r.output end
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
  ns.Print(("Bundled vendor data: %s, TylesserData: %s"):format(ns.vendorDB and ns.vendorDB.built or "missing",
    ns.VendorDB.HasLive() and "|cff40ff40loaded|r" or "not installed"))
end

SLASH_CRAFTRANK1 = "/craftrank"
SLASH_CRAFTRANK2 = "/crank"
SlashCmdList.CRAFTRANK = function(msg)
  msg = (msg or ""):lower():match("^%s*(.-)%s*$")
  if msg == "debug" then
    debug()
  elseif msg:match("^top") then
    local n = tonumber(msg:match("top%s+(%d+)")) or 10
    ns.PrintTop(n)
  elseif msg:match("^flips") then
    local n = tonumber(msg:match("flips%s+(%d+)")) or 10
    ns.PrintFlips(n)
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
  elseif msg == "options" or msg == "config" then
    ns.OpenOptions()
  elseif msg:match("^minseen") then
    local n = tonumber(msg:match("minseen%s+(%d+)"))
    if n then
      ns.db.settings.minSeen = math.max(1, n)
      if ns.SettingsChanged then ns.SettingsChanged() end
    end
    ns.Print(("Rarely seen means fewer than %d sightings. Set it with /crank minseen <n>."):format(ns.db.settings.minSeen))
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
    ns.UpdateMinimapButton()
    if ns.SettingsChanged then ns.SettingsChanged() end
    ns.Print("Minimap button: " .. (ns.db.settings.minimap.hide and "hidden" or "shown"))
  elseif msg == "chars" then
    local n = 0
    for _, key in ipairs(ns.PoolKeys()) do
      local recipes = ns.db.chars[key] and ns.db.chars[key].recipes or {}
      local count, profs, seen = 0, {}, {}
      for _, r in pairs(recipes) do
        count = count + 1
        if not seen[r.profession] then seen[r.profession] = true; profs[#profs + 1] = r.profession end
      end
      table.sort(profs)
      ns.Print(("  %s%s: %d recipes%s"):format(key, key == ns.CharKey() and " (this character)" or "", count,
        #profs > 0 and (" (" .. table.concat(profs, ", ") .. ")") or ""))
      n = n + 1
    end
    for key in pairs(ns.db.chars) do
      local listed = false
      for _, k in ipairs(ns.PoolKeys()) do if k == key then listed = true end end
      if not listed then ns.Print(("  %s: not used (other realm or alts turned off)"):format(key)) end
    end
    ns.Print("/crank forget <name> drops a stored character.")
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
  elseif msg == "reset" then
    ns.CharDB().recipes = {}
    ns.Print("Recipes for this character cleared. Open your profession windows again.")
  elseif msg == "help" then
    ns.Print("/crank - toggle window")
    ns.Print("/crank top [n] - print top n crafts to chat")
    ns.Print("/crank flips [n] - print top n vendor flips to chat")
    ns.Print("/crank pin <n> - map pin on the vendor of flip n")
    ns.Print("/crank minseen <n> - what counts as rarely seen on the AH")
    ns.Print("/crank tooltip - toggle the CraftRank lines on item tooltips")
    ns.Print("/crank cooldown - toggle the login note for ready cooldown crafts")
    ns.Print("/crank announce - toggle the flip note when you open a vendor")
    ns.Print("/crank options - open the options page")
    ns.Print("/crank minimap - show or hide the minimap button")
    ns.Print("/crank debug - check setup")
    ns.Print("/crank chars - characters whose recipes are stored")
    ns.Print("/crank forget <name> - drop a stored character")
    ns.Print("/crank reset - forget this character's recipes")
  else
    ns.ToggleUI()
  end
end
