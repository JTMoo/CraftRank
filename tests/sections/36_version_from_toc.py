# ---- R9.6 version from the .toc
import re as _re
toc_version = _re.search(r"^## Version:\s*(\S+)", open(os.path.join(ROOT, "CraftRank.toc")).read(), _re.M).group(1)
L = mockenv.load()
L.execute(r"""
print("=== round 9: version")
Fire("ADDON_LOADED", "CraftRank")
""")
L.execute('ASSERT(NS.version == "%s", "ns.version is read from the toc: " .. tostring(NS.version))' % toc_version)
L.execute(r"""
SlashCmdList.CRAFTRANK("")
local function findText(root, t) return FindByText(root, t) end
ASSERT(findText(CraftRankFrame, "CraftRank " .. NS.version) ~= nil, "main window title shows the version")
ASSERT(CraftRankOptionsFrame == nil or findText(CraftRankOptionsFrame, "CraftRank " .. NS.version) ~= nil, "options header shows the version")
local b = #PRINTS
SlashCmdList.CRAFTRANK("version")
ASSERT(table.concat(PRINTS, "\n", b + 1):find("Version " .. NS.version, 1, true), "/crank version")
b = #PRINTS
SlashCmdList.CRAFTRANK("debug")
ASSERT(PRINTS[b + 1]:find("Version " .. NS.version, 1, true), "the first line of /crank debug is the version: " .. tostring(PRINTS[b + 1]))
b = #PRINTS
SlashCmdList.CRAFTRANK("selftest")
ASSERT(PRINTS[b + 1]:find("Version " .. NS.version, 1, true), "the first line of /crank selftest is the version")
TIPLINES = {}
local mm = CraftRankMinimapButton
ASSERT(mm ~= nil, "the minimap button exists")
mm._scripts.OnEnter(mm)
ASSERT(table.concat(TIPLINES, "\\n"):find("CraftRank " .. NS.version, 1, true), "the minimap tooltip shows the version")
""")
print("ok: version shown")
# without the metadata function the version is "?"
L = mockenv.load("C_AddOns.GetAddOnMetadata = nil; GetAddOnMetadata = nil")
L.execute('Fire("ADDON_LOADED", "CraftRank"); ASSERT(NS.version == "?", "no metadata API: version is ?"); SlashCmdList.CRAFTRANK("version")')
L = mockenv.load("C_AddOns.GetAddOnMetadata = function() error(\"boom\") end")
L.execute('Fire("ADDON_LOADED", "CraftRank"); ASSERT(NS.version == "?", "a failing metadata call: version is ?")')
print("ok: version fallback")

