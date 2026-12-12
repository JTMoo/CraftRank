# ---- R2.1 /crank debug prints raw Auctioneer values
L.execute('''
print("=== round 2: debug raw values")
local before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find('GetMarketValue("item:', 1, true), "debug names the raw call")
ASSERT(out:find("2 value(s) returned", 1, true) or out:find("1 value(s) returned", 1, true), "debug counts the return values")
ASSERT(out:find("#1 = ", 1, true) and out:find("(number)", 1, true), "debug shows value and type")
ASSERT(out:find("#2 = ", 1, true), "debug shows the second value (seen) when present")
local saved = AucAdvanced
AucAdvanced = nil
before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("AucAdvanced API not loaded", 1, true), "debug explains a missing AucAdvanced")
AucAdvanced = saved
-- a failing call is reported, not thrown
AucAdvanced = { API = { GetMarketValue = function() error("boom") end } }
before = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\\n", before + 1):find("call failed", 1, true), "debug survives an erroring API")
AucAdvanced = saved
''')
