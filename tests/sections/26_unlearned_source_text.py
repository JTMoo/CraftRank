# ---- R6.1 source text of unlearned recipes, unlearned filter detection
L7 = mockenv.load()
L7.execute(r"""
print("=== round 6: recipe source text")
Fire("ADDON_LOADED", "CraftRank")
C_TradeSkillUI.GetRecipeSourceText = function(id) if id == 107 then return "|cffffd100Vendor:|r |cffffffffBob|r|nStormwind" end end
Fire("TRADE_SKILL_SHOW"); RunTimers()
local rec = NS.CharDB().recipes
ASSERT(rec[107] and rec[107].learned == false, "the unlearned recipe is stored")
ASSERT(rec[107].src:find("|c", 1, true), "the source text is kept as the client gave it")
ASSERT(rec[107].srcPlain == "Vendor: Bob\nStormwind", "and a plain copy without color codes: " .. tostring(rec[107].srcPlain))
ASSERT(rec[101].src == nil, "learned recipes store no source text")
ASSERT(NS.PlainText("|Hitem:1|h[Linen]|h |T1:2|t|A:x:1:1|a") == "[Linen]", "links and textures are dropped from plain text")
-- once learned, the text goes away
RECIPES[107].learned = true
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[107].src == nil, "a recipe learned later drops its source text")
RECIPES[107].learned = false
-- API missing or failing
C_TradeSkillUI.GetRecipeSourceText = function() error("boom") end
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[107].src == nil, "a failing source text call does not stop the scan")
C_TradeSkillUI.GetRecipeSourceText = nil
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[101] ~= nil, "no source text API: scan still works")

-- the profession filter: GetAllRecipeIDs lists everything as far as we know
ASSERT(NS.UnlearnedHidden() == nil, "GetAllRecipeIDs present: cannot tell")
local all = C_TradeSkillUI.GetAllRecipeIDs
C_TradeSkillUI.GetAllRecipeIDs = nil
C_TradeSkillUI.GetFilteredRecipeIDs = function() return { 101, 102 } end
ASSERT(NS.UnlearnedHidden() == nil, "no GetShowUnlearned: cannot tell")
SHOWUNLEARNED = false
C_TradeSkillUI.GetShowUnlearned = function() return SHOWUNLEARNED end
ASSERT(NS.UnlearnedHidden() == true, "filter off: unlearned recipes are hidden")
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().unlearnedHidden.Testing == true, "the profession is remembered")
C_TradeSkillUI.GetRecipeSourceText = function() return "x" end
local lines = NS.SelfTest()
local found
for _, l in ipairs(lines) do if l:find("unlearned recipes", 1, true) then found = l end end
ASSERT(found and found:find("^SKIP") and found:find("Unlearned off", 1, true), "selftest notes the filter but does not fail: " .. tostring(found))
SlashCmdList.CRAFTRANK("")
SHOWUNLEARNED = true
ASSERT(NS.UnlearnedHidden() == false, "filter on: listed")
Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().unlearnedHidden.Testing == nil, "the note goes away once the filter is on")
lines = NS.SelfTest()
for _, l in ipairs(lines) do if l:find("unlearned recipes", 1, true) then found = l end end
ASSERT(found:find("^PASS"), "selftest passes with the filter on")
C_TradeSkillUI.GetAllRecipeIDs = all
-- bundled recipe data
local R = NS.recipeDB
ASSERT(R and R.items[2158] == 2406, "Fine Leather Boots (craft 2158) is taught by item 2406")
local nTrainer, nItems = 0, 0
for _ in pairs(R.trainer) do nTrainer = nTrainer + 1 end
for _ in pairs(R.items) do nItems = nItems + 1 end
ASSERT(nTrainer > 200 and nItems > 600, "recipe data has " .. nItems .. " crafts with an item and " .. nTrainer .. " trainer costs")
ASSERT(R.names["broiled sunfish"] ~= nil, "recipe items without a bundled craft are matched by name")
""")
print("\n".join(L7.eval("PRINTS").values())[:0])

