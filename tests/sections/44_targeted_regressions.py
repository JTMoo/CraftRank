# ---- R5.1 targeted regressions
L3 = mockenv.load()
L3.execute(r"""
Fire("ADDON_LOADED", "CraftRank")
-- error report without a label, then the listing
NS.ReportError(nil, "no label")
SlashCmdList.CRAFTRANK("errors")
ASSERT(NS.db.errors[1].label == "?", "an error without a label is stored with a placeholder")
wipe(NS.db.errors)
-- money: NaN, infinity and huge values print instead of failing
for _, v in ipairs({ 0/0, math.huge, -math.huge, 1e300, -5, 12.6 }) do NS.Money(v) end
ASSERT(NS.Money(0/0) == NS.Money(0), "NaN money counts as zero")
ASSERT(NS.FormatCount(nil) == "?" and NS.FormatCount(0/0) == "?", "FormatCount survives nil and NaN")
-- sort with NaN values keeps a valid order
NS.db.settings.sortKey = "margin"
local rows = {}
for i = 1, 60 do rows[i] = { itemID = i, profit = (i % 7 == 0) and 0/0 or i % 5, margin = (i % 3 == 0) and 0/0 or i % 4, costTotal = i, net = i, col3 = "x" } end
NS.SortRows(rows)
ASSERT(#rows == 60, "sorting rows with NaN values works")
-- bundled vendor entry with a zero stack size
NS.vendorDB.items[9999] = { 5, 0, 0, 0, 0 }
ASSERT(NS.VendorDB.Get(9999) == nil, "a vendor entry with stack size 0 is ignored")
-- a pin without a vendor name
C_Map.CanSetUserWaypointOnMap = function() return true end
C_Map.SetUserWaypoint = function() end
UiMapPoint = { CreateFromCoordinates = function() return {} end }
ASSERT(NS.VendorDB.Pin({ map = 1, x = 0.5, y = 0.5 }, "t") == true, "a pin works for a vendor without a name")
ASSERT(NS.VendorDB.Pin({ name = "n" }, "t") == false, "no pin without a location")
-- the options page does not open in combat
InCombatLockdown = function() return true end
OPENED = nil
NS.OpenOptions()
ASSERT(OPENED == nil, "options page stays closed in combat")
InCombatLockdown = function() return false end
-- a merchant scan that runs after the window closed saves nothing
MerchantFrame = CreateFrame("Frame", "MerchantFrame")
MerchantFrame:Hide()
local before = 0
for _ in pairs(NS.db.vendorItems) do before = before + 1 end
Fire("MERCHANT_UPDATE"); RunTimers()
local after = 0
for _ in pairs(NS.db.vendorItems) do after = after + 1 end
ASSERT(before == after, "no merchant scan once the window is closed")
MerchantFrame:Show()
Fire("MERCHANT_UPDATE"); RunTimers()
local n = 0
for _ in pairs(NS.db.vendorItems) do n = n + 1 end
ASSERT(n > 0, "an open merchant is still scanned")
-- a limited item without a stock count is treated as unlimited
MERCH = { { id = 6, price = 100, stackCount = 5 } }
C_MerchantFrame.GetItemInfo = function(i) local m = MERCH[i]; return { price = m.price, stackCount = m.stackCount, hasExtendedCost = false } end
Fire("MERCHANT_UPDATE"); RunTimers()
ASSERT(NS.db.vendor[6] == 20, "missing numAvailable counts as unlimited stock")
-- switching profession in the middle of a scan does not mix the recipes
for id = 200, 330 do RECIPES[id] = { name = "Bulk " .. id, out = 3, r = { { 1, 1 } } } end
PROFESSION = "Alpha"
NS.ScanProfession()
PROFESSION = "Beta"
RunTimers()
local alpha, beta = 0, 0
for _, r in pairs(NS.CharDB().recipes) do
  if r.profession == "Alpha" then alpha = alpha + 1 elseif r.profession == "Beta" then beta = beta + 1 end
end
ASSERT(beta == 0 and alpha <= 40 + 7, "a scan stops when another profession window took over")
PROFESSION = nil
""")
print("ok: bug hunt regressions")

