# ---- R2.4 cooldown crafts
L.execute('''
print("=== round 2: cooldowns")
local s = NS.db.settings
s.mode = "crafts"; s.profFilter = ""; s.includeUnlearned = false; s.hideRare = false; s.onlyProfitable = false
s.useAlts = true; s.cooldownNote = true
local store = NS.CharDB().recipes
RECIPES[111] = { name = "Transmute: Copper", out = 5, r = { { 3, 1 } } }
local function rescan() Fire("TRADE_SKILL_SHOW"); RunTimers() end
local function rowFor(id) for _, r in ipairs(NS.Rank()) do if r.recipeID == id then return r end end end
-- on cooldown for 2 hours
SERVERTIME = 1000; CD[111] = 7200
rescan()
local cd = store[111].cd
ASSERT(cd and cd.ready == 8200 and cd.length == 7200 and cd.day == false, "cooldown stored with ready time and length")
ASSERT(store[101].cd == nil, "ordinary recipes have no cooldown record")
local row = rowFor(111)
ASSERT(row and row.cd == cd or (row.cd and row.cd.ready == 8200), "ranking row carries the cooldown")
local state, left = NS.CooldownState(cd)
ASSERT(state == "wait" and left == 7200, "state: wait, 7200 s left")
ASSERT(NS.FormatDuration(12000) == "3h 20m" and NS.FormatDuration(90000) == "1d 1h" and NS.FormatDuration(30) == "under 1m", "duration formatting")
-- list marker and tooltip
local frame = CraftRankFrame
if not frame:IsShown() then frame:Show() end
NS.RefreshUI()
local function rowFrame(id)
  for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil and f._parent == frame and f:IsShown() end, frame)) do
    if type(rf.data) == "table" and rf.data.recipeID == id then return rf end
  end
end
local rf = rowFrame(111)
ASSERT(rf.cells.item:GetText():find("worldquest-icon-clock", 1, true), "clock marker on cooldown crafts")
ASSERT(not rowFrame(104).cells.item:GetText():find("clock", 1, true), "no marker on normal crafts")
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\\n"):find("Cooldown | ready in 2h 0m", 1, true), "tooltip: ready in 2h 0m")
-- later: the cooldown ran out
SERVERTIME = 9000; CD[111] = nil
rescan()
cd = store[111].cd
ASSERT(cd and cd.ready == 0 and cd.length == 7200, "ready recipe stays a known cooldown craft and keeps its length")
ASSERT(NS.CooldownState(cd) == "ready", "state: ready")
NS.RefreshUI(); rf = rowFrame(111)
rf._scripts.OnEnter(rf)
ASSERT(table.concat(TIPLINES, "\\n"):find("Cooldown | ready", 1, true), "tooltip: ready")
-- login note
local before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
local out = table.concat(PRINTS, "\\n", before + 1)
ASSERT(out:find("Cooldown ready: ", 1, true) and out:find("Transmute: Copper", 1, true) and out:find("profit per craft", 1, true), "login note names the ready profitable cooldown craft: " .. out)
local n = select(2, out:gsub("Cooldown ready", ""))
ASSERT(n == 1, "exactly one note")
-- not ready: no note
SERVERTIME = 9000; CD[111] = 3600
rescan()
before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "no note while on cooldown")
-- setting off
CD[111] = nil; rescan()
s.cooldownNote = false
before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "setting turns the note off")
SlashCmdList.CRAFTRANK("cooldown")
ASSERT(s.cooldownNote == true, "/crank cooldown toggles it")
-- unprofitable ready cooldown craft is not announced
AH[5] = 10
before = #PRINTS
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "unprofitable cooldown crafts are not announced")
AH[5] = 900
-- name hint for never-seen cooldown crafts, and an API that is missing or fails
RECIPES[112] = { name = "Mooncloth", out = 10, r = { { 9, 1 } } }
rescan()
ASSERT(store[112].cd and store[112].cd.ready == 0 and not store[112].cd.guess, "name hint marks Mooncloth, API says it is ready")
local api = C_TradeSkillUI.GetRecipeCooldown
C_TradeSkillUI.GetRecipeCooldown = nil
store[112] = nil
rescan()
ASSERT(store[112].cd and store[112].cd.guess == true and NS.CooldownState(store[112].cd) == "unknown", "without the API the name only gives a guess")
ASSERT(store[101].cd == nil and store[111].cd and store[111].cd.ready == 0, "without the API earlier records are kept")
C_TradeSkillUI.GetRecipeCooldown = function() error("boom") end
rescan()
ASSERT(store[104] ~= nil, "a failing cooldown API does not stop the scan")
C_TradeSkillUI.GetRecipeCooldown = api
-- guesses are never announced as ready
before = #PRINTS
s.cooldownNote = true
store[111].cd = { guess = true }
Fire("PLAYER_LOGIN"); RunTimers()
ASSERT(not table.concat(PRINTS, "\\n", before + 1):find("Cooldown ready", 1, true), "guessed cooldown crafts are not announced")
RECIPES[111] = nil; RECIPES[112] = nil
store[111] = nil; store[112] = nil
''')
