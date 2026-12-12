# ---- 0.17.1: profession detection (skill lines, GetProfessions with modern lines, the open window, early login)
print("=== profession detection")
L27 = mockenv.load()
L27.execute(r'''
local function skillsOf(list) -- list of { id, name, rank, max, header, parent }
  local t = {}
  for i, e in ipairs(list) do
    t[i] = { skillID = e[1], name = e[2], isHeader = e[5] or false, isCollapsed = false, rank = e[3], tempPoints = 0, modifier = 0, maxRank = e[4],
             parentSkillLineID = e[6] or 0, skillLineCategoryID = 0 }
  end
  return t
end
-- 1. Camelot's skill lines: headers, weapon skills, German names, a child line of a profession
SKILLS = skillsOf({
  { 9999, "Berufe", 0, 0, true },
  { 164, "Schmiedekunst", 112, 150 },
  { 185, "Kochkunst", 75, 150 },
  { 356, "Angeln", 20, 75 },
  { 43, "Schwerter", 5, 300 },
  { 2822, "Schmiedekunst Kind", 20, 150, false, 164 },
})
C_SkillInfo = { GetNumSkillLines = function() return #SKILLS end, GetSkillLineInfo = function(i) return SKILLS[i] end }
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end
Fire("ADDON_LOADED", "CraftRank")
local profs = NS.DetectProfessions()
local by = {}
for _, p in ipairs(profs) do by[p.line] = p end
ASSERT(#profs == 3 and by[164] and by[185] and by[356], "skill lines: the professions are found by their classic IDs (weapon skills and headers are not)")
ASSERT(by[164].name == "Schmiedekunst" and by[164].rank == 112 and by[164].max == 150 and by[164].src == "skills", "with the localized name and the rank: " .. by[164].name)
ASSERT(by[185].name == "Kochkunst" and by[185].rank == 75, "a German secondary profession")
NS.RefreshProfessions()
local cd = NS.CharDB()
ASSERT(#cd.professions == 3 and cd.profAt ~= nil, "stored per character with the time it was read")

-- 2. GetProfessions with a modern line: normalised through GetProfessionInfoBySkillLineID, never by name
C_SkillInfo = nil
GetProfessions = function() return 1, 2 end
BOOK = { { "Lederverarbeitung", 90, 150, 2757 }, { "Schneiderei", 30, 75, 197 } }
GetProfessionInfo = function(i) local b = BOOK[i]; return b[1], 1, b[2], b[3], 0, 0, b[4] end
C_TradeSkillUI.GetProfessionInfoBySkillLineID = function(id)
  if id == 2757 then return { professionID = 2757, parentProfessionID = 165 } end
  if id == 3000 then return { professionID = 3000, parentProfessionID = 2757 } end
end
profs = NS.DetectProfessions()
by = {}
for _, p in ipairs(profs) do by[p.line] = p end
ASSERT(#profs == 2 and by[165] and by[165].name == "Lederverarbeitung" and by[165].rank == 90 and by[165].src == "book", "a modern line (2757) is mapped to Leatherworking through the trade skill API")
ASSERT(by[197] and by[197].name == "Schneiderei", "a classic line passes straight through")
ASSERT(NS.NormalizeLine(3000) == 165, "two hops: child of a child of Leatherworking")
ASSERT(NS.NormalizeLine(777777) == nil and NS.NormalizeLine(nil) == nil and NS.NormalizeLine(0) == nil, "unknown lines map to nothing")
BOOK = { { "Leatherworking", 90, 150, 777777 } }
GetProfessions = function() return 1 end
profs = NS.DetectProfessions()
ASSERT(#profs == 0, "a line that cannot be mapped is not guessed from its name")

-- 3. the open profession window
BOOK = {}
GetProfessions = function() return end
C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionName = "Ingenieurskunst", professionID = 2755, skillLevel = 44, maxSkillLevel = 75, parentProfessionID = 202 } end
profs = NS.DetectProfessions()
ASSERT(#profs == 1 and profs[1].line == 202 and profs[1].rank == 44 and profs[1].max == 75 and profs[1].src == "window", "the open window records its profession and skill")
C_TradeSkillUI.IsTradeSkillLinked = function() return true end
ASSERT(#NS.DetectProfessions() == 0, "a linked window is not yours")
C_TradeSkillUI.IsTradeSkillLinked = nil
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end

-- 4. merging: the highest rank wins, the first non-empty name stays
SKILLS = skillsOf({ { 197, "Schneiderei", 100, 150 } })
C_SkillInfo = { GetNumSkillLines = function() return #SKILLS end, GetSkillLineInfo = function(i) return SKILLS[i] end }
BOOK = { { "Tailoring (book)", 120, 150, 197 } }
GetProfessions = function() return 1 end
C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionName = "Window", professionID = 197, skillLevel = 80, maxSkillLevel = 150 } end
profs = NS.DetectProfessions()
ASSERT(#profs == 1 and profs[1].rank == 120 and profs[1].src == "book" and profs[1].name == "Schneiderei", "merged by line: the highest rank (book 120), the name of the first route")
BOOK = { { "Tailoring (book)", 100, 150, 197 } }
profs = NS.DetectProfessions()
ASSERT(profs[1].rank == 100 and profs[1].src == "skills", "equal ranks: the first route keeps it")
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end

-- 5. the report names every route and the result
local report = NS.ProfessionReport(true)
local text = table.concat(report, "\n")
ASSERT(text:find("C_SkillInfo skill lines: 1 line", 1, true) and text:find("GetProfessions / GetProfessionInfo: 1 line", 1, true) and text:find("open profession window: 0 lines", 1, true), "the report lists the three routes")
ASSERT(text:find("#1 id 197 \"Schneiderei\" 100/150", 1, true) and text:find("Result: Schneiderei (line 197) 100/150 via skills", 1, true), "with the raw values and the merged result")
PRINTS = {}
SlashCmdList.CRAFTRANK("professions")
local printed = table.concat(PRINTS, "\n")
ASSERT(printed:find("Professions of Jon-Realm", 1, true) and printed:find("Result:", 1, true) and printed:find("Stored for this character", 1, true), "/crank professions prints the routes and the stored state")
local st = NS.SelfTest()
local routeLines = 0
for _, l in ipairs(st) do if l:find("professions route:", 1, true) then routeLines = routeLines + 1 end end
ASSERT(routeLines >= 4, "/crank selftest adds the route summary: " .. routeLines)
PRINTS = {}
SlashCmdList.CRAFTRANK("debug")
ASSERT(table.concat(PRINTS, "\n"):find("professions: C_SkillInfo skill lines", 1, true), "/crank debug has it too")

-- 6. nothing at the first login, the data arrives a moment later
NS.ResetProfessionRetry()
NS.CharDB().professions = { { line = 164, name = "Schmiedekunst", rank = 50, max = 75 } }
EARLY, SNAP = 2, {}
C_SkillInfo = { GetNumSkillLines = function()
  if EARLY > 0 then EARLY = EARLY - 1; SNAP[#SNAP + 1] = #NS.CharDB().professions; return 0 end
  return #SKILLS
end, GetSkillLineInfo = function(i) return SKILLS[i] end }
BOOK = {}
GetProfessions = function() return end
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(SNAP[1] == 1 and SNAP[2] == 1, "empty answers at login keep the stored professions")
ASSERT(#NS.CharDB().professions == 1 and NS.CharDB().professions[1].line == 197, "and the third try stores what the client then reports")
-- a character that really has none: the retries stop and the empty list is stored
NS.ResetProfessionRetry()
SKILLS = skillsOf({})
CALLS = 0
C_SkillInfo = { GetNumSkillLines = function() CALLS = CALLS + 1; return 0 end, GetSkillLineInfo = function() end }
Fire("PLAYER_ENTERING_WORLD"); RunTimers()
ASSERT(CALLS == 4 and #NS.CharDB().professions == 0, "after three retries it accepts that there are none (" .. CALLS .. " reads)")
-- events that trigger a read
NS.ResetProfessionRetry()
SKILLS = skillsOf({ { 333, "Verzauberkunst", 10, 75 } })
C_SkillInfo = { GetNumSkillLines = function() return #SKILLS end, GetSkillLineInfo = function(i) return SKILLS[i] end }
for _, ev in ipairs({ "PLAYER_LOGIN", "PLAYER_ENTERING_WORLD", "SKILL_LINES_CHANGED", "TRADE_SKILL_SHOW" }) do
  NS.CharDB().professions = {}
  Fire(ev); RunTimers()
  ASSERT(#NS.CharDB().professions == 1 and NS.CharDB().professions[1].line == 333, ev .. " reads the professions")
end

-- 7. scanned recipes carry the classic line
C_TradeSkillUI.GetBaseProfessionInfo = function() return { professionName = "Testing", skillLevel = 77, professionID = 2822, parentProfessionID = 164 } end
C_TradeSkillUI.GetProfessionInfoBySkillLineID = function() return nil end
Fire("TRADE_SKILL_SHOW"); Fire("TRADE_SKILL_LIST_UPDATE"); RunTimers()
ASSERT(NS.CharDB().recipes[101] and NS.CharDB().recipes[101].line == 164, "a scanned recipe stores the classic skill line of its window")
C_TradeSkillUI.GetBaseProfessionInfo = function() return {} end

-- 8. the Leveling tab: live professions without stored ones, characters never read, the empty state
NS.ResetProfessionRetry()
NS.CharDB().professions = nil
NS.db.chars["Bob-Realm"] = { recipes = {} }
NS.db.chars["Cleo-Realm"] = { recipes = {}, professions = { { line = 165, name = "Lederverarbeitung", rank = 33, max = 75 } } }
SKILLS = skillsOf({ { 197, "Schneiderei", 118, 150 } })
local list = NS.Leveling.Professions()
ASSERT(#list >= 2 and list[1].mine and list[1].line == 197 and list[1].rank == 118, "yours come from the live read even when nothing was stored: " .. list[1].label)
ASSERT(list[2].who == "Cleo", "a character that was read is listed")
local unread = NS.Leveling.Unread()
ASSERT(#unread == 1 and unread[1] == "Bob", "Bob was never read")
SlashCmdList.CRAFTRANK("level"); RunTimers()
local function panelText()
  local out = {}
  for _, f in ipairs(FindAll(function(x) return x._text and x:IsShown() end, CraftRankFrame)) do out[#out + 1] = f._text end
  return table.concat(out, "\n")
end
ASSERT(panelText():find("Log in once on Bob to read their professions", 1, true), "the tab says whose professions are missing")
PRINTS = {}
SlashCmdList.CRAFTRANK("chars")
printed = table.concat(PRINTS, "\n")
ASSERT(printed:find("Bob-Realm", 1, true) and printed:find("not read yet, log in once", 1, true) and printed:find("Lederverarbeitung 33/75", 1, true), "/crank chars lists who was read and who has to log in")
-- the empty state
SKILLS = skillsOf({})
NS.CharDB().professions = {}
NS.db.chars["Cleo-Realm"] = nil
NS.RefreshUI(true); RunTimers()
local t2 = panelText()
ASSERT(t2:find("No profession detected for Jon-Realm", 1, true) and t2:find("/crank professions", 1, true) and t2:find("Log in once on Bob", 1, true), "no profession: a clear empty state with the command and the unread characters")
CraftRankFrame:Hide()
''')
print("\n".join(L27.eval("PRINTS").values()))

