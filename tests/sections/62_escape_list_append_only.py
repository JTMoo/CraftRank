# ---- 0.26.4: ADDON_ACTION_BLOCKED on every Escape that closed a window. ns.SyncEscape (0.26.3 and older) removed and
# re-inserted CraftRank's names in UISpecialFrames on every open and close. table.remove shifts the entries behind ours
# (Blizzard's and other addons', e.g. frames of load-on-demand UIs) into slots written by addon code; CloseSpecialWindows
# (UIParentPanelManager.lua) reads them on every Escape and hid those panels from tainted code. Now one name,
# "CraftRankEscape", is appended once and never moved; the proxy frame closes our windows one at a time.
import os
import re

print("=== 0.26.4: UISpecialFrames is append-only")
L.execute(r"""
RunTimers()
local function ours()
  local n, at = 0, nil
  for i, v in ipairs(UISpecialFrames) do if tostring(v):find("CraftRank") then n = n + 1; at = i end end
  return n, at
end
local n0, at0 = ours()
ASSERT(n0 == 1 and UISpecialFrames[at0] == "CraftRankEscape", "exactly one CraftRank entry, the proxy")
-- Blizzard frames listed behind ours, as load-on-demand UIs add themselves later
local blizz = {}
for i = 1, 3 do
  local nm = "BlizzSpecial" .. i
  CreateFrame("Frame", nm, UIParent)
  tinsert(UISpecialFrames, nm); blizz[#blizz + 1] = nm
end
local snapshot = {}
for i, v in ipairs(UISpecialFrames) do snapshot[i] = v end
local function unchanged()
  if #UISpecialFrames ~= #snapshot then return false end
  for i, v in ipairs(snapshot) do if UISpecialFrames[i] ~= v then return false end end
  return true
end
local frame, shop, set = CraftRankFrame, nil, nil
-- open, close, shopping list, settings, tour, Escape in every order
NS.db.tourDone = true
if NS.Tour.active then NS.Tour.Stop() end
frame:Show(); RunTimers()
ASSERT(unchanged(), "opening the window does not touch the list")
CraftRankSettingsButton:Click("LeftButton"); RunTimers()
ASSERT(unchanged() and NS.EscapeTarget() == "CraftRankSettingsFrame", "settings open: the list is unchanged, Escape targets the panel: " .. tostring(unchanged()) .. " " .. tostring(NS.EscapeTarget()) .. " tour " .. tostring(NS.Tour.active) .. " shop " .. tostring(CraftRankShopFrame and CraftRankShopFrame:IsShown()))
for _, nm in ipairs(blizz) do _G[nm]:Hide() end
ASSERT(PressEscape() == "windows" and not CraftRankSettingsFrame:IsShown() and frame:IsShown(), "Escape closes the panel only")
RunTimers()
ASSERT(unchanged() and CraftRankEscape:IsShown(), "the proxy is shown again for the window")
NS.Tour.Start(); RunTimers()
ASSERT(unchanged() and not CraftRankEscape:IsShown(), "tour: the proxy is hidden, the list is unchanged")
NS.Tour.Stop(); RunTimers()
ASSERT(unchanged() and CraftRankEscape:IsShown(), "after the tour the proxy is back")
for _, nm in ipairs(blizz) do _G[nm]:Show() end
ASSERT(PressEscape() == "windows" and not frame:IsShown(), "Escape closes the window")
for _, nm in ipairs(blizz) do ASSERT(not _G[nm]:IsShown(), nm .. " closed by the same Escape, as Blizzard does") end
RunTimers()
ASSERT(unchanged() and not CraftRankEscape:IsShown(), "nothing of ours open: the proxy is hidden, the list is unchanged")
ASSERT(PressEscape() == "menu", "the next Escape opens the game menu")
for i = #UISpecialFrames, 1, -1 do if tostring(UISpecialFrames[i]):find("^BlizzSpecial") then table.remove(UISpecialFrames, i) end end
""")
print("ok: CraftRank appends one name to UISpecialFrames and never moves or removes an entry")

# static guard: UISpecialFrames is only ever appended to, in one place
ESC_GUARD = [r"table\.remove\s*\(\s*UISpecialFrames", r"tremove\s*\(\s*UISpecialFrames", r"table\.sort\s*\(\s*UISpecialFrames",
             r"(tinsert|table\.insert)\s*\(\s*UISpecialFrames\s*,[^,)]*,", r"UISpecialFrames\s*\[[^\]]*\]\s*=(?!=)",
             r"UISpecialFrames\s*=(?!=)"]
assert any(re.search(p, "table.remove(UISpecialFrames, i)") for p in ESC_GUARD), "the guard fires on table.remove"
addon_files = [l.strip().replace("\\", "/") for l in open(os.path.join(mockenv.ROOT, "CraftRank.toc"), encoding="utf-8")
               if l.strip().endswith(".lua") and not l.startswith("#")]
hits, appends = [], 0
for f in addon_files:
    for n, line in enumerate(open(os.path.join(mockenv.ROOT, f), encoding="utf-8"), 1):
        code = line.split("--", 1)[0]
        if re.search(r"(tinsert|table\.insert)\s*\(\s*UISpecialFrames", code):
            appends += 1
        for p in ESC_GUARD:
            if re.search(p, code):
                hits.append(f"{f}:{n}: {line.strip()[:140]}")
assert not hits, "addon code rewrites UISpecialFrames:\n" + "\n".join(hits)
assert appends == 1, f"exactly one append to UISpecialFrames, found {appends}"
print("ok: one append to UISpecialFrames, no remove, sort, insert at a position or slot write")
