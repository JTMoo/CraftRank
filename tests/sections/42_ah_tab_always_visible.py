# ---- the AH tab can always be seen: the cause of 0.18 to 0.21 (LibAHTab's tabs under their own root frame were never
# measured, ours sat in the same slot as Auctionator's first tab), the template check, the fallback and the diagnosis
L28 = mockenv.load()
L28.execute(AHT_SETUP + r"""
print("=== AH tab: visible, with and without Auctionator (LibAHTab) tabs")
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
local ahf = AuctionHouseFrame
-- every property that decides visibility
local function visible(mine, label)
  ASSERT(mine and mine:IsShown() and mine:IsVisible(), label .. ": shown and visible")
  ASSERT(mine:GetWidth() >= 20 and mine:GetHeight() >= 10, label .. ": nonzero size " .. tostring(mine:GetWidth()) .. "x" .. tostring(mine:GetHeight()))
  ASSERT(mine:GetEffectiveAlpha() > 0.5, label .. ": opaque")
  local l, r, t, b = mine:GetLeft(), mine:GetRight(), mine:GetTop(), mine:GetBottom()
  ASSERT(l >= ahf:GetLeft() and r <= ahf:GetRight(), label .. ": inside the window's width " .. l .. ".." .. r)
  ASSERT(t <= ahf:GetBottom() + 16 and b >= ahf:GetBottom() - 40, label .. ": in the tab row under the window, y " .. b .. ".." .. t)
  ASSERT(mine:GetFrameLevel() >= ahf:GetFrameLevel() + 1, label .. ": above the window's own level")
  ASSERT(mine:GetFrameStrata() == ahf:GetFrameStrata(), label .. ": the window's strata")
end
local function noOverlap(mine, list, label)
  for _, o in ipairs(list) do
    local across = math.min(mine:GetRight(), o:GetRight()) - math.max(mine:GetLeft(), o:GetLeft())
    ASSERT(across <= 20, label .. ": no overlap with " .. o:GetName() .. " (" .. across .. " px)")
  end
end
local blizz = { ahf.BuyTab, ahf.SellTab, ahf.AuctionsTab }
-- (1) without any other addon
openAH(); Advance(0)
local mine = NS.AHTab.Tab()
ASSERT(mine == CraftRankAHTab and NS.AHTab.Status() == "tab", "alone: a tab, not the fallback")
visible(mine, "alone")
noOverlap(mine, blizz, "alone")
ASSERT(mine:GetParent() == CraftRankAHTabHolder and CraftRankAHTabHolder:GetParent() == ahf, "alone: under CraftRank's own holder, a child of the window")
local inTabs = false
for _, t in ipairs(ahf.Tabs) do if t == mine then inTabs = true end end
ASSERT(not inTabs and #ahf.Tabs == 3 and ahf.numTabs == 3, "alone: Blizzard's Tabs and numTabs are untouched (taint)")
ASSERT(NS.AHTab.Template() == "AuctionHouseFrameTabTemplate", "alone: made from Blizzard's own AH tab template: " .. tostring(NS.AHTab.Template()))
-- (2) LibAHTab (Auctionator) builds its tabs after ours: its root frame sits behind Blizzard's last tab, our tab is in that slot
local root, lib = addLibAHTab("Shopping", "Selling", "Cancelling")
ASSERT(mine:GetLeft() < lib[1]:GetRight() - 20, "setup: our tab and LibAHTab's first tab collide before we look again")
Advance(0.6)
local rel = select(2, mine:GetPoint(1))
ASSERT(rel == lib[3], "after a moment our tab sits behind LibAHTab's last tab: " .. tostring(rel and rel:GetName()))
ASSERT(NS.AHTab.Status() == "tab" and NS.AHTab.Tab() == mine, "still the tab")
visible(mine, "with LibAHTab")
noOverlap(mine, lib, "with LibAHTab")
noOverlap(mine, blizz, "with LibAHTab")
ASSERT(mine:GetLeft() - lib[3]:GetRight() >= 0 and mine:GetLeft() - lib[3]:GetRight() <= 10, "3 px behind it, like LibAHTab's own tabs")
local lines, status, text = NS.AHTab.Diagnose()
local joined = table.concat(lines, "\n")
ASSERT(status == "PASS" and text:find("LibAHFrame-1.0-Cancelling", 1, true), "diagnosis names the tab we sit behind: " .. text)
ASSERT(joined:find("other addon tab LibAHFrame-1.0-Shopping", 1, true), "diagnosis lists LibAHTab's tabs: " .. joined)
-- the old look (tabs as direct children of the window) still works next to it
-- (3) the page opens and closes from the tab like before
mine._scripts.OnClick(mine)
ASSERT(CraftRankAHPage:IsShown(), "the click opens the page")
ahf:SetDisplayMode("Buy")
ASSERT(not CraftRankAHPage:IsShown(), "a Blizzard tab closes it")
-- (4) the diagnosis prints the properties of the tab
local out = printed(function() SlashCmdList.CRAFTRANK("ahtab") end)
ASSERT(out:find("CraftRank tab CraftRankAHTab: parent CraftRankAHTabHolder, shown and visible, alpha 1.00, size 94x32, level ", 1, true), "/crank ahtab: name, parent, shown, alpha, size, level: " .. out)
ASSERT(out:find("listed in AuctionHouseFrame.Tabs: no", 1, true), "/crank ahtab: Tabs entry: " .. out)
ASSERT(out:find("anchored to LibAHFrame-1.0-Cancelling", 1, true) and out:find("x %d+..%d+, y %d+..%d+") , "/crank ahtab: position and anchor")
ASSERT(out:find("tab made from: AuctionHouseFrameTabTemplate", 1, true), "/crank ahtab: the template")
-- selftest line
local before = #PRINTS
SlashCmdList.CRAFTRANK("selftest")
local all = table.concat(PRINTS, "\n", before + 1)
ASSERT(all:find("AH tab: CraftRank tab CraftRankAHTab: parent CraftRankAHTabHolder", 1, true) and all:find("size 94x32", 1, true), "selftest has the tab line: " .. all:sub(1, 200))
-- (5) a tab that is there but cannot be seen is not accepted: the plain button takes over
ahf:Hide(); ahf:Show(); Advance(0)
mine:SetAlpha(0)
NS.AHTab.Place("test")
ASSERT(NS.AHTab.Status() == "button" and CraftRankAHButton:IsShown() and not mine:IsShown(), "a transparent tab gives the button")
ASSERT(select(2, NS.AHTab.Status()):find("transparent", 1, true), "the reason says transparent")
mine:SetAlpha(1); NS.AHTab.Place("test")
ASSERT(NS.AHTab.Status() == "tab" and mine:IsShown() and not CraftRankAHButton:IsShown(), "visible again: back to the tab")
mine:SetWidth(4)
NS.AHTab.Place("test")
ASSERT(NS.AHTab.Status() == "button" and select(2, NS.AHTab.Status()):find("4x32", 1, true), "a zero-size tab gives the button: " .. tostring(select(2, NS.AHTab.Status())))
-- the plain button is under the tab row, never under another tab
local fb = CraftRankAHButton
ASSERT(fb:GetTop() <= ahf:GetBottom() - 28 and fb:GetLeft() >= ahf:GetLeft() and fb:GetRight() <= ahf:GetRight(), "the button sits below the tab row, inside the window's width")
""")
print("\n".join(L28.eval("PRINTS").values()))

# the window was loaded before CraftRank (another addon asked for Blizzard_AuctionHouseUI): no ADDON_LOADED reaches us, no AUCTION_HOUSE_SHOW yet
L29 = mockenv.load()
L29.execute("AHT_LATE = true\n" + AHT_SETUP + r"""
print("=== AH tab: the window existed before CraftRank loaded")
ASSERT(CraftRankAHTab == nil, "setup: nothing yet")
Fire("ADDON_LOADED", "CraftRank"); Fire("PLAYER_LOGIN"); Advance(1)
local mine = NS.AHTab.Tab()
ASSERT(mine == CraftRankAHTab and CraftRankAHPage, "created at login although Blizzard_AuctionHouseUI was loaded before us")
ASSERT(NS.AHTab.Status() == "tab" and mine:GetParent() == CraftRankAHTabHolder, "placed as a tab")
openAH(); Advance(3)
ASSERT(NS.AHTab.Tab() == mine and mine:IsVisible(), "and still there when the window opens")
local root, lib = addLibAHTab("Shopping")
AuctionHouseFrame:Hide(); AuctionHouseFrame:Show(); Advance(0.1)
ASSERT(select(2, mine:GetPoint(1)) == lib[1], "next to LibAHTab after the window is shown again")
""")
print("ok: AH tab created when the AH UI was loaded before CraftRank")

# AUCTION_HOUSE_SHOW arrives before AuctionHouseFrame exists: tried again, and said once when it never appears
L30 = mockenv.load()
L30.execute(r"""
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
Fire("ADDON_LOADED", "CraftRank")
print("=== AH tab: window missing at AUCTION_HOUSE_SHOW")
Fire("AUCTION_HOUSE_SHOW"); Advance(1)
ASSERT(CraftRankAHTab == nil, "no window yet, nothing built")
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame", UIParent)
AuctionHouseFrame:SetRect(300, 300, 800, 538)
AuctionHouseFrame.BuyTab = CreateFrame("Button", "AuctionHouseFrameBuyTab", AuctionHouseFrame, "AuctionHouseFrameDisplayModeTabTemplate")
AuctionHouseFrame.BuyTab:SetText("Buy"); AuctionHouseFrame.BuyTab:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 20, -28)
function AuctionHouseFrame:SetDisplayMode() end
AuctionHouseFrame:Show(); Advance(3)
ASSERT(CraftRankAHTab and NS.AHTab.Status() == "tab", "found on a later try (0.5 s, 2 s, 5 s)")
""")
print("ok: AH tab tried again until the window exists")

L31 = mockenv.load()
L31.execute(r"""
CRAFTRANK_RAISE = true
local TQ, NOW = {}, 0
C_Timer.After = function(d, fn) TQ[#TQ + 1] = { t = NOW + d, fn = fn } end
function Advance(sec)
  local target = NOW + sec
  while true do
    local bi
    for i, e in ipairs(TQ) do if e.t <= target and (not bi or e.t < TQ[bi].t) then bi = i end end
    if not bi then break end
    local e = table.remove(TQ, bi); NOW = math.max(NOW, e.t); e.fn()
  end
  NOW = target
end
Fire("ADDON_LOADED", "CraftRank")
print("=== AH tab: the window never exists although the AH is open")
local b = #PRINTS
Fire("AUCTION_HOUSE_SHOW"); Advance(10)
local said = table.concat(PRINTS, "\n", b + 1)
ASSERT(said:find("AuctionHouseFrame does not exist", 1, true), "said in chat once: " .. said)
local _, n = said:gsub("AuctionHouseFrame does not exist", "")
ASSERT(n == 1, "only once")
local found = false
for _, e in ipairs(NS.db.errors) do if e.label == "auction house tab" and e.msg:find("AuctionHouseFrame does not exist", 1, true) then found = true end end
ASSERT(found, "stored in CraftRankDB.errors")
""")
print("ok: a window that never appears is reported")

# the tab template is missing in this client: the plain button, and the reason in chat and in the error list
for missing, label in (
    ("{ AuctionHouseFrameTabTemplate = true, AuctionHouseFrameDisplayModeTabTemplate = true, PanelTabButtonTemplate = true }", "none of the templates"),
    ("{ AuctionHouseFrameTabTemplate = true }", "the first template"),
):
    L32 = mockenv.load()
    L32.execute(AHT_SETUP.replace('Fire("ADDON_LOADED", "CraftRank")', 'Fire("ADDON_LOADED", "CraftRank"); MISSING_AFTER_SETUP = nil', 1) + r"""
print("=== AH tab: missing templates (%s)")
MISSING_TEMPLATES = %s
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\n", b + 1) end
local said = printed(function() openAH(); Advance(3) end)
local mine = NS.AHTab.Tab()
ASSERT(mine and mine:IsVisible(), "something clickable is visible")
if MISSING_TEMPLATES.PanelTabButtonTemplate then
  ASSERT(mine == CraftRankAHTab and mine:GetObjectType() == "Button" and not mine.panelTab and NS.AHTab.PanelTab() == nil, "the plain button is used")
  ASSERT(NS.AHTab.Status() == "button" and select(2, NS.AHTab.Status()):find("no tab could be created", 1, true), "status says why")
  ASSERT(said:find("The CraftRank tab on the auction house has a problem: no tab could be created", 1, true), "one chat line names the reason: " .. said)
  ASSERT(said:find("AuctionHouseFrameTabTemplate is not known to the client", 1, true) and said:find("PanelTabButtonTemplate is not known", 1, true), "it names the templates that failed: " .. said)
  local _, n = said:gsub("has a problem", "")
  ASSERT(n == 1, "only once, not once per placement")
  local found
  for _, e in ipairs(NS.db.errors) do if e.label == "auction house tab" and e.msg:find("no tab could be created", 1, true) then found = e end end
  ASSERT(found, "stored in CraftRankDB.errors")
  ASSERT(NS.AHTab.Template() == nil, "no template in use")
  mine._scripts.OnClick(mine)
  ASSERT(CraftRankAHPage:IsShown(), "the plain button opens the page")
  local out = printed(function() SlashCmdList.CRAFTRANK("ahtab") end)
  ASSERT(out:find("tab made from: nothing (failed: AuctionHouseFrameTabTemplate is not known", 1, true) and out:find("problem: no tab could be created", 1, true), "/crank ahtab: " .. out)
  ASSERT(out:find("CraftRank button CraftRankAHTab: parent AuctionHouseFrame, shown and visible", 1, true), "/crank ahtab: the button's properties: " .. out)
else
  ASSERT(NS.AHTab.Template() == "AuctionHouseFrameDisplayModeTabTemplate" and NS.AHTab.Status() == "tab", "the next template is used")
  ASSERT(not said:find("has a problem", 1, true), "nothing to report when a template works")
end
""" % (label, missing))
    print("\n".join(L32.eval("PRINTS").values()))
print("ok: missing tab templates give the plain button, with the reason")

# the page is built even when one of its widgets cannot be (the auto-scan box)
L33 = mockenv.load()
L33.execute(AHT_SETUP + r"""
MISSING_TEMPLATES = { UICheckButtonTemplate = true }
openAH(); Advance(3)
ASSERT(CraftRankAHPage and CraftRankAHScanButton and NS.AHTab.Status() == "tab", "the page and the tab exist without the checkbox")
local found
for _, e in ipairs(NS.db.errors) do if e.label:find("auto-scan box", 1, true) then found = e end end
ASSERT(found, "the missing box is in the error list")
NS.AHTabUpdate()
""")
print("ok: a missing checkbox template does not take the tab away")


