# ---- settings migration (loads a second copy of Core.lua, so keep it last)
L.globals().CORE_SRC = open(os.path.join(ROOT, "Core.lua")).read()
L.execute('''
local saved = CraftRankDB
CraftRankDB = { settings = { sortBy = "margin" } }
local ns2 = {}
assert(load(CORE_SRC))("CraftRank", ns2)
CRAFTRANK_RAISE = false
ns2.Safe(function() error("before load") end, "early")()
Fire("ADDON_LOADED", "CraftRank")
ASSERT(CraftRankDB.errors[1] and CraftRankDB.errors[1].label == "early", "errors before the saved variables loaded are kept")
CRAFTRANK_RAISE = true
ASSERT(CraftRankDB.settings.sortKey == "margin" and CraftRankDB.settings.sortBy == nil, "old sortBy migrates to sortKey")
ASSERT(CraftRankDB.settings.sortDesc == true, "direction default added")
CraftRankDB = saved
''')
print("\n".join(L.eval("PRINTS").values()))

# ---- tools/check_api.py extracts the API the addon uses
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_api
cfuncs, globals_, guarded = check_api.addon_usage(ROOT)
assert "C_Item.GetItemCount" in cfuncs and "C_Map.SetUserWaypoint" in cfuncs, "C_ functions extracted"
assert "CreateFrame" in globals_ and "FauxScrollFrame_Update" in globals_, "global calls extracted"
assert "print" not in globals_ and "ipairs" not in globals_ and "build" not in globals_ and "render" not in globals_, "builtins and locals ignored"
assert "C_TradeSkillUI.GetAllRecipeIDs" in guarded, "guarded names detected"
print("ok: check_api extracts %d C_ functions and %d global calls" % (len(cfuncs), len(globals_)))
