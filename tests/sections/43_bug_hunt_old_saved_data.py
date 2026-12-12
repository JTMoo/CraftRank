# ---- R5.1 bug hunt: old saved variables and an empty one, every slash command, event and script once
RUN_EVERYTHING = r"""
local function call(label, fn, ...) local ok, err = pcall(fn, ...); if not ok then error(label .. ": " .. tostring(err), 0) end end
Fire("PLAYER_LOGIN"); RunTimers()
Fire("MERCHANT_SHOW"); Fire("MERCHANT_UPDATE"); RunTimers()
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); Fire("TRADE_SKILL_DATA_SOURCE_CHANGED"); RunTimers()
Fire("AUCTION_HOUSE_SHOW"); Fire("AUCTION_HOUSE_CLOSED"); Fire("BAG_UPDATE_DELAYED"); Fire("GET_ITEM_INFO_RECEIVED"); RunTimers()
local cmds = { "", "top", "top 3", "flips", "flips 2", "pin 1", "pin 99", "pin", "selftest", "errors", "errors clear",
  "options", "config", "minseen 3", "minseen", "minseen 0", "tooltip", "tooltip", "cooldown", "cooldown", "announce", "announce",
  "minimap", "minimap", "ahtab", "chars", "forget", "forget nobody", "help", "debug", "bogus", "TOP 2" }
for _, c in ipairs(cmds) do call("/crank " .. c, SlashCmdList.CRAFTRANK, c) end
-- window, both modes, every column, search, shopping list
call("toggle", NS.ToggleUI)
for _, mode in ipairs({ "crafts", "flips", "crafts" }) do
  NS.db.settings.mode = mode
  call("refresh " .. mode, NS.RefreshUI)
  RunTimers()
end
local rows = FindAll(function(f) return f.cells ~= nil and f.data ~= nil end, CraftRankFrame)
if #rows > 0 then
  call("right click row", rows[1].Click, rows[1], "RightButton")
  call("left click row", rows[1].Click, rows[1], "LeftButton")
end
for _, scriptName in ipairs({ "OnEnter", "OnLeave", "OnClick", "OnMouseWheel", "OnDragStart", "OnDragStop",
    "OnEnterPressed", "OnEscapePressed", "OnEditFocusLost", "OnTextChanged", "OnShow", "OnHide", "OnEvent" }) do
  local frames = {}
  for _, f in ipairs(ALL) do if f._scripts[scriptName] then frames[#frames + 1] = f end end
  for _, f in ipairs(frames) do
    local fn = f._scripts[scriptName]
    if scriptName == "OnClick" then call("click", fn, f, "LeftButton"); call("rclick", fn, f, "RightButton")
    elseif scriptName == "OnMouseWheel" then call("wheel", fn, f, 1)
    elseif scriptName == "OnEvent" then
      for _, e in ipairs({ "BAG_UPDATE_DELAYED", "GET_ITEM_INFO_RECEIVED" }) do call("event " .. e, fn, f, e) end
    else call(scriptName, fn, f) end
    RunTimers()
  end
end
-- item tooltips for every known item, with and without data
for id = 1, 14 do
  GameTooltip.GetOwner = function() return nil end
  call("item tooltip", POSTCALLS[0], GameTooltip, { id = id })
end
call("item tooltip without data", POSTCALLS[0], GameTooltip, nil)
for _, c in ipairs({ "top 5", "flips 5", "chars" }) do call(c, SlashCmdList.CRAFTRANK, c) end
call("escape", CloseSpecialWindows)
call("reset", SlashCmdList.CRAFTRANK, "reset")
call("refresh after reset", NS.RefreshUI)
"""

OLD_DB = r"""{
  settings = { sortBy = "profit", onlyProfitable = true, minimap = { hide = false } },
  vendor = {},
  vendorItems = {
    [6] = { price = 20, vendor = "Old Vendor", zone = "Ironforge", limited = false, npcID = 1, map = 1, x = 0.5, y = 0.5 },
    [13] = { price = 10, vendor = "Baker", zone = "Ironforge", limited = true },
    [11] = { vendor = "Broken, no price" },
    [12] = "not a table",
  },
  chars = {
    ["Jon-Realm"] = { recipes = {
      [101] = { name = "Smelt Copper", profession = "Testing", output = 3, qtyMin = 1, qtyMax = 1, reagents = { { items = { 1 }, count = 1 } }, learned = true },
      [103] = { name = "Smelt Bronze", profession = "Testing", output = 5, qtyMin = 2, qtyMax = 2, reagents = { { items = { 3 }, count = 1 }, { items = { 4 }, count = 1 } }, learned = true },
      [104] = { name = "Gadget", profession = "Testing", output = 7, qtyMin = 0, qtyMax = 0, reagents = { { items = { 5 }, count = 2 }, { items = { 6 }, count = 1 } }, learned = true },
      [105] = { name = "no reagents", profession = "Testing", output = 9, learned = true },
      [106] = { profession = "Testing", output = 8, reagents = { { items = {}, count = 1 } }, learned = true },
      [107] = { output = 10, reagents = { { items = { 8 }, count = 1 } }, learned = true },
    } },
    ["Bob-Realm"] = {},
    ["Eve-Realm"] = { recipes = "broken" },
    ["Old-Other"] = { recipes = { [1] = { output = 1 } } },
  },
}"""

for label, db in (("0.4.1 shaped saved data", OLD_DB), ("empty saved data", "nil")):
    L2 = mockenv.load()
    L2.execute("CraftRankDB = " + db + '\nFire("ADDON_LOADED", "CraftRank")')
    L2.execute(RUN_EVERYTHING)
    L2.execute('ASSERT(type(NS.db.settings.sortKey) == "string" and NS.db.settings.sortBy == nil, "sort settings migrated")')
    L2.execute('ASSERT(type(NS.CharDB().recipes) == "table" and type(NS.db.shopQty) == "table" and type(NS.db.errors) == "table", "defaults filled in")')
    L2.execute('ASSERT(#NS.db.errors == 0, "no errors were recorded while running everything " .. (NS.db.errors[1] and (NS.db.errors[1].label .. ": " .. NS.db.errors[1].msg) or ""))')
    print("ok: every command, event and script ran on " + label)

# the same old data must still rank the recipes that are intact
L2 = mockenv.load()
L2.execute("CraftRankDB = " + OLD_DB + '\nFire("ADDON_LOADED", "CraftRank")')
L2.execute(r"""
local rows = NS.Rank()
local ok = {}
for _, r in ipairs(rows) do ok[r.recipeID] = r end
ASSERT(ok[101] and ok[103], "intact recipes of an old save still rank")
ASSERT(ok[105] == nil and ok[106] == nil, "damaged recipes are skipped, not crashes")
ASSERT(ok[104] == nil or ok[104].yield == 1, "a yield of 0 counts as 1")
local v = NS.VendorDB.Get(6)
ASSERT(v and v.stock == nil and v.source == "you", "vendor entry without stock still loads")
local bad = NS.VendorDB.Get(11)
ASSERT(bad == nil or bad.source ~= "you", "a vendor entry without a price is ignored")
""")
print("ok: old saved data keeps working")

