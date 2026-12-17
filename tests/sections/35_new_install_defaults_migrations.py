# ---- R9.5 own professions by default for new installs, one-time migrations, existing profiles keep their choice
for label, pre, want in (
    ("a fresh install (no saved data)", "CraftRankDB = nil", (True, False)),
    ("a fresh install (empty table)", "CraftRankDB = {}", (True, False)),
    ("an old profile without a settings version is migrated once", "CraftRankDB = { settings = { includeUnlearned = false, unlearnedAll = false } }", (True, True)),
    ("a migrated profile keeps its choice", "CraftRankDB = { settingsVersion = 2, settings = { includeUnlearned = false, unlearnedAll = false } }", (False, False)),
    ("a 0.23 profile with all professions on is unchanged", "CraftRankDB = { settingsVersion = 3, settings = { includeUnlearned = true, unlearnedAll = true } }", (True, True)),
    ("a 0.23 profile that chose own professions is unchanged", "CraftRankDB = { settingsVersion = 3, settings = { includeUnlearned = true, unlearnedAll = false } }", (True, False)),
    ("a 0.23 profile with unlearned off is unchanged", "CraftRankDB = { settingsVersion = 3, settings = { includeUnlearned = false, unlearnedAll = true } }", (False, True)),
    ("a profile that never stored the two choices keeps the old defaults (both on)", "CraftRankDB = { settingsVersion = 3, settings = { sortKey = 'profit' } }", (True, True)),
):
    L = mockenv.load()
    L.execute(pre + '\nFire("ADDON_LOADED", "CraftRank")')
    L.execute('local s = NS.db.settings; ASSERT((s.includeUnlearned == %s) and (s.unlearnedAll == %s) and NS.db.settingsVersion == 7, "defaults and migration: %s")' % (
        str(want[0]).lower(), str(want[1]).lower(), label))
    # a second load never migrates again
    L.execute('NS.db.settings.includeUnlearned = false; NS.db.settings.unlearnedAll = false; Fire("ADDON_LOADED", "CraftRank")')
    L.execute('ASSERT(NS.db.settings.includeUnlearned == false and NS.db.settings.unlearnedAll == false, "the migration ran once only")')
print("ok: own professions by default for new installs, existing choices kept, migrated once")

# ---- 0.27: auto-scan is off by default. Existing profiles are turned off once (settingsVersion 6); a tick made later is kept
for label, pre, want in (
    ("a fresh install (no saved data)", "CraftRankDB = nil", False),
    ("a fresh install (empty table)", "CraftRankDB = {}", False),
    ("a 0.26 profile that had it on is turned off once", "CraftRankDB = { settingsVersion = 5, settings = { autoScan = true, autoScanGap = 15 } }", False),
    ("a profile without a settings version that had it on is turned off once", "CraftRankDB = { settings = { autoScan = true } }", False),
    ("a 0.26 profile that had it off stays off", "CraftRankDB = { settingsVersion = 5, settings = { autoScan = false } }", False),
):
    L = mockenv.load()
    L.execute(pre + '\nFire("ADDON_LOADED", "CraftRank")')
    L.execute('ASSERT(NS.db.settings.autoScan == %s and NS.db.settingsVersion == 7, "auto-scan default and migration: %s")' % (str(want).lower(), label))
    # ticked again after the migration: kept, and the migration never runs again
    L.execute('NS.db.settings.autoScan = true; Fire("ADDON_LOADED", "CraftRank")')
    L.execute('ASSERT(NS.db.settings.autoScan == true, "a tick made after the migration is kept: %s")' % label)
print("ok: auto-scan off by default, turned off once for existing profiles, a later tick is kept")

# ---- Min listed starts at 500. A profile still on the old default 100 is moved once (settingsVersion 7); other numbers stay
for label, pre, want in (
    ("a fresh install (no saved data)", "CraftRankDB = nil", 500),
    ("a 0.26 profile on the old default is moved", "CraftRankDB = { settingsVersion = 6, settings = { minListed = 100 } }", 500),
    ("an old profile without a settings version on the old default is moved", "CraftRankDB = { settings = { minListed = 100 } }", 500),
    ("a 0.26 profile with its own number keeps it", "CraftRankDB = { settingsVersion = 6, settings = { minListed = 40 } }", 40),
    ("a 0.26 profile with the filter off keeps it off", "CraftRankDB = { settingsVersion = 6, settings = { minListed = 0 } }", 0),
    ("a 0.26 profile that never stored it gets the new default", "CraftRankDB = { settingsVersion = 6, settings = {} }", 500),
):
    L = mockenv.load()
    L.execute(pre + '\nFire("ADDON_LOADED", "CraftRank")')
    L.execute('ASSERT(NS.db.settings.minListed == %d and NS.db.settingsVersion == 7, "Min listed default and migration: %s (" .. tostring(NS.db.settings.minListed) .. ")")' % (want, label))
    # set back to 100 after the migration: kept, the migration never runs again
    L.execute('NS.db.settings.minListed = 100; Fire("ADDON_LOADED", "CraftRank")')
    L.execute('ASSERT(NS.db.settings.minListed == 100, "100 chosen after the migration is kept: %s")' % label)
print("ok: Min listed 500 by default, the old default 100 moved once, other numbers kept")

L = mockenv.load()
L.execute(r"""
print("=== round 9: professions")
CraftRankDB = nil
Fire("ADDON_LOADED", "CraftRank")
CRAFTRANK_RAISE = true
local s = NS.db.settings
s.mode = "crafts"; s.onlyProfitable = false; s.hideRare = false; s.useAlts = true; s.profFilter = ""; s.minListed = 100
s.unlearnedAll = true -- new installs list their own professions only; this round is about the other ones
PROFS = { { name = "Tailoring", line = 197, rank = 50, max = 75 } }
GetProfessions = function() return 1 end
GetProfessionInfo = function(i) local p = PROFS[i]; return p.name, 1, p.rank, p.max, 0, 0, p.line end
C_SpellBook = { IsSpellKnown = function() return false end }
NS.RefreshProfessions()
NS.db.chars["Bob-Realm"] = { recipes = {}, professions = { { line = 165, name = "Leatherworking", rank = 100, max = 150 } }, known = {}, knownCount = {} }
setmetatable(AH, { __index = function() return 100 end })
Fire("TRADE_SKILL_SHOW"); RunTimers()
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()

local dd
for _, f in ipairs(ALL) do if f._kind == "DropdownButton" then dd = f end end
local entries = OpenMenu(dd)
local labels = {}
for _, e in ipairs(entries) do labels[#labels + 1] = e.text end
ASSERT(labels[1] == "All professions", "first entry: " .. labels[1])
ASSERT(labels[2] == "Leatherworking (Bob)" and labels[3] == "Tailoring (yours)", "owned first and marked: " .. table.concat(labels, ", "))
ASSERT(entries.dividerAt == 3, "divider after the owned ones: " .. tostring(entries.dividerAt))
local rest = {}
for i = 4, #labels do rest[#rest + 1] = labels[i] end
local sorted = true
for i = 2, #rest do if rest[i - 1] > rest[i] then sorted = false end end
ASSERT(#rest >= 3 and sorted, "the rest sorted: " .. table.concat(rest, ", "))
for _, l in ipairs(rest) do ASSERT(not l:find("(", 1, true), "unowned has no mark: " .. l) end
local smith
for _, e in ipairs(entries) do if e.data == "Blacksmithing" then smith = e end end
ASSERT(smith and smith.text == "Blacksmithing", "bundled professions nobody has are listed")

local unowned
for _, r in ipairs((NS.Rank())) do
  if r.recipe.bundled and r.recipe.profession == "Blacksmithing" and not unowned then unowned = r end
end
ASSERT(unowned and unowned.col3 == "Blacksmithing" and unowned.skill and unowned.skill.have == nil, "unowned row shows the profession name only")
local function shown() return FindAll(function(x) return x.cells ~= nil and x.data ~= nil and x:IsShown() end, CraftRankFrame) end
s.profFilter = "Blacksmithing"; NS.RefreshUI()
local rf = shown()[1]
ASSERT(rf and rf.data.col3 == "Blacksmithing", "filter shows rows of a profession nobody has")
ASSERT(not rf.cells.item:GetText():find("%*"), "no star on a profession nobody has: " .. rf.cells.item:GetText())
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\n"):find("No character has this profession", 1, true), "tooltip: no character has this profession")
s.profFilter = "Tailoring"; NS.RefreshUI()
local star
for _, f in ipairs(shown()) do if f.data.recipe and not f.data.learned and f.cells.item:GetText():find("%*") then star = f end end
ASSERT(star ~= nil, "a profession a character has still gets the star")
s.profFilter = ""

local r1, _, _, _, quiet = NS.Rank()
ASSERT(#r1 > 1000 and quiet == 0, "all bundled recipes are ranked, none hidden without data: " .. #r1)
""")
print("ok: professions dropdown, unowned rows, Min listed interplay")

