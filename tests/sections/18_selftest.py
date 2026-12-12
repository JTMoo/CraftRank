# ---- R4.2 /crank selftest
L.execute('''
print("=== round 4: selftest")
AH[2589] = 120; SEEN[2589] = 30 -- a common item the self-test looks at
local function run()
  local before = #PRINTS
  SlashCmdList.CRAFTRANK("selftest")
  return table.concat(PRINTS, "\\n", before + 1)
end
local out = run()
ASSERT(out:find("PASS", 1, true) and out:find("price source", 1, true), "selftest prints PASS lines with the price source")
ASSERT(out:find("Send this output to the developer if anything failed.", 1, true), "selftest ends with the request")
ASSERT(out:find("GetMarketValue returns 2 value(s): number, number", 1, true), "GetMarketValue shape is reported")
ASSERT(out:find("main window builds", 1, true) and out:find("shopping panel builds", 1, true), "window and panel checks run")
ASSERT(out:find("item tooltip hook registered", 1, true) and out:find("options category registered", 1, true), "hook and options checks run")
ASSERT(out:find("recipe shape: open one of your profession windows", 1, true) == nil or out:find("GetRecipeSchematic", 1, true), "profession check reports something")
local lines = NS.SelfTest()
local fails = {}
for _, l in ipairs(lines) do if l:find("^FAIL") then fails[#fails + 1] = l end end
-- the mock has no map for the player and an errors list that earlier tests filled: only those may fail
for _, f in ipairs(fails) do
  ASSERT(f:find("error", 1, true) or f:find("map", 1, true) or f:find("dropdown", 1, true), "unexpected selftest failure: " .. f)
end

-- failures are reported, not thrown
local origAuc = AucAdvanced
AucAdvanced.API.GetMarketValue = function() error("boom") end
out = run()
ASSERT(out:find("FAIL") and out:find("GetMarketValue: call failed", 1, true), "a failing price call is reported as FAIL")
AucAdvanced.API.GetMarketValue = function(link) local id = tonumber(link:match("%d+")); return AH[id], SEEN[id] end
local origRec = NS.RecipeIDs
NS.RecipeIDs = function() error("recipes broke") end
out = run()
ASSERT(out:find("check 6 crashed", 1, true) and out:find("Send this output", 1, true), "a crashing check is reported and the rest still runs")
NS.RecipeIDs = origRec
-- no price addon
local saved = AucAdvanced
AucAdvanced = nil
out = run()
ASSERT(out:find("no prices yet", 1, true) and out:find("Auctioneer (AucAdvanced) not loaded", 1, true), "no price addon: FAIL and SKIP")
AucAdvanced = saved
-- side effects: none besides hidden frames
ASSERT(CraftRankShopFrame and not CraftRankShopFrame:IsShown(), "the shopping panel stays hidden")
local before = #NS.db.errors
run()
ASSERT(#NS.db.errors == before, "selftest records no errors of its own")
AH[2589] = nil; SEEN[2589] = nil
''')
print("\n".join(L.eval("PRINTS").values()))

