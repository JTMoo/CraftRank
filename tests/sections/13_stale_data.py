# ---- R3.3 stale data
L.execute('''
print("=== round 3: stale data")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"
frame:Show(); NS.RefreshUI()
local function status() return NS.StatusText() end
ASSERT(NS.FormatAge(5) == "just now" and NS.FormatAge(300) == "5 minutes ago" and NS.FormatAge(3600) == "1 hour ago"
  and NS.FormatAge(3 * 86400 + 50) == "3 days ago", "FormatAge wording")
-- baseline after login
NS.db.pricesAt = 0; NS.db.priceSig = 0
ASSERT(NS.Prices.Age() == nil, "age unknown before the first look")
local t0 = SERVERTIME
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(NS.db.pricesAt == t0 and NS.Prices.Age() == 0, "first look notes the time")
-- visiting the AH without a new scan keeps the old time
SERVERTIME = t0 + 3 * 86400
Fire("AUCTION_HOUSE_SHOW"); Fire("AUCTION_HOUSE_CLOSED"); RunTimers()
ASSERT(NS.db.pricesAt == t0, "AH visit with unchanged prices keeps the old time")
NS.RefreshUI()
ASSERT(status():find("3 days ago", 1, true) and status():find("|cffff9933", 1, true), "prices older than 2 days show in orange")
-- a closed event without an open one is ignored
AH[1] = 55
Fire("AUCTION_HOUSE_CLOSED"); RunTimers()
ASSERT(NS.db.pricesAt == t0, "AUCTION_HOUSE_CLOSED without SHOW does nothing")
-- changed prices
Fire("AUCTION_HOUSE_SHOW"); Fire("AUCTION_HOUSE_CLOSED"); RunTimers()
ASSERT(NS.db.pricesAt == SERVERTIME, "changed prices note the new time")
ASSERT(status():find("just now", 1, true) and not status():find("|cffff9933", 1, true), "fresh prices are not orange")
SERVERTIME = SERVERTIME + 5 * 3600
NS.RefreshUI()
ASSERT(status():find("5 hours ago", 1, true) and not status():find("|cffff9933", 1, true), "5 hours old is not orange")
-- flips mode shows the age too
s.mode = "flips"; NS.RefreshUI()
ASSERT(status():find("5 hours ago", 1, true), "flips status line shows the age")
s.mode = "crafts"
-- no price addon: no age
local origAuc = AucAdvanced
AucAdvanced = nil
ASSERT(NS.Prices.Stamp() == false, "no price addon, nothing to stamp")
AucAdvanced = origAuc
AH[1] = 50

-- recipe scan times per character and profession
Fire("TRADE_SKILL_SHOW"); RunTimers()
local char = NS.CharDB()
local prof, at = next(char.scanned or {})
ASSERT(prof and at == SERVERTIME, "profession scan time is stored per character")
SERVERTIME = SERVERTIME + 20 * 86400
local before = #PRINTS
SlashCmdList.CRAFTRANK("chars")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find(prof .. " |cffff9933" .. "20 days ago", 1, true), "/crank chars shows old recipe scans in orange")
SERVERTIME = SERVERTIME - 20 * 86400 + 3600
before = #PRINTS
SlashCmdList.CRAFTRANK("chars")
out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find(prof .. " 1 hour ago", 1, true), "/crank chars shows recent scans normally")
''')
print("\n".join(L.eval("PRINTS").values()))

