# ---- AH tab next to other addons' tabs (Auctionator-like): placement by measurement, fallback, diagnosis
AHT_SETUP = r"""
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
if not AHT_LATE then Fire("ADDON_LOADED", "CraftRank") end -- (AHT_LATE: the window was there before CraftRank loaded)
-- the window as Forever (Camelot, Mainline family) builds it: AuctionHouseFrameDisplayModeTabTemplate buttons with
-- parentArray="Tabs", three tabs in a row under the frame, each 15 px into the one before; OnLoad: PanelTemplates_SetNumTabs
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame", UIParent)
AuctionHouseFrame:SetRect(300, 300, 800, 538)
function AuctionHouseFrame:SetDisplayMode(mode) self.displayMode = mode end
local function tabButton(name, w, after, parent, text)
  local b = CreateFrame("Button", name, parent or AuctionHouseFrame, "AuctionHouseFrameDisplayModeTabTemplate")
  b:SetText(text or name:gsub("^AuctionHouseFrame", ""):gsub("Tab$", ""))
  if w then b:SetSize(w, 32) end
  if after then b:SetPoint("LEFT", after, "RIGHT", -15, 0) else b:SetPoint("BOTTOMLEFT", AuctionHouseFrame, "BOTTOMLEFT", 20, -28) end
  return b
end
AuctionHouseFrame.BuyTab = tabButton("AuctionHouseFrameBuyTab", nil)
AuctionHouseFrame.SellTab = tabButton("AuctionHouseFrameSellTab", nil, AuctionHouseFrame.BuyTab)
AuctionHouseFrame.AuctionsTab = tabButton("AuctionHouseFrameAuctionsTab", nil, AuctionHouseFrame.SellTab)
PanelTemplates_SetNumTabs(AuctionHouseFrame, #AuctionHouseFrame.Tabs)
-- an addon's own controls inside the window are no tabs
local filter = CreateFrame("Button", "SomeFilterButton", AuctionHouseFrame)
filter:SetSize(120, 22); filter:SetPoint("TOPLEFT", AuctionHouseFrame, "TOPLEFT", 40, -40)
-- Blizzard's sub-tabs (children of the auctions frame, not of the window) are no tabs either
local sub = CreateFrame("Frame", "AuctionHouseFrameAuctionsFrame", AuctionHouseFrame)
local subTab = CreateFrame("Button", "AuctionHouseFrameAuctionsFrameAuctionsTab", sub); subTab:SetSize(100, 32)
subTab:SetPoint("TOPLEFT", AuctionHouseFrame, "TOPLEFT", 60, -60)
function openAH() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end
-- an Auctionator of the old kind: tabs are direct children of the window, each anchored to the one before
function addAuctionator(first)
  local a = tabButton("AuctionatorTabs_Shopping", 100, first or AuctionHouseFrame.AuctionsTab)
  local b = tabButton("AuctionatorTabs_Selling", 90, a)
  local c = tabButton("AuctionatorTabs_Cancelling", 110, b)
  return a, b, c
end
-- LibAHTab (github.com/Auctionator/LibAHTab, the library Auctionator's authors wrote for the AH tabs of 10.0 and newer, with a
-- Camelot branch): an own root frame, a child of the window, anchored TOPLEFT to TOPRIGHT of the last Blizzard tab; the tabs are
-- children of that root (so GetChildren of the window does not list them), 3 px apart.
function addLibAHTab(...)
  local root = CreateFrame("Frame", nil, AuctionHouseFrame)
  root:SetSize(10, 10)
  root:SetPoint("TOPLEFT", AuctionHouseFrame.Tabs[#AuctionHouseFrame.Tabs], "TOPRIGHT")
  local tabs = {}
  for i, id in ipairs({ ... }) do
    local t = CreateFrame("Button", "LibAHFrame-1.0-" .. id, root, "AuctionHouseFrameDisplayModeTabTemplate")
    t:SetText(id)
    if i == 1 then t:SetPoint("TOPLEFT", root, "TOPLEFT", 3, 0) else t:SetPoint("TOPLEFT", tabs[i - 1], "TOPRIGHT", 3, 0) end
    tabs[i] = t
  end
  return root, tabs
end
"""

L26 = mockenv.load()
L26.execute(AHT_SETUP + r"""
print("=== AH tab next to Auctionator-like tabs")
-- (1) CraftRank is first: right after Blizzard's tabs, nothing else there
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\\n", b + 1) end
openAH(); Advance(0)
local mine = NS.AHTab.Tab()
ASSERT(mine and mine == CraftRankAHTab and NS.AHTab.PanelTab() == mine, "alone: the panel tab is in use")
ASSERT(select(2, mine:GetPoint(1)) == AuctionHouseFrame.AuctionsTab, "alone: behind Blizzard's last tab")
ASSERT(NS.AHTab.Status() == "tab", "alone: placed as a tab")
ASSERT(mine:GetLeft() == AuctionHouseFrame.AuctionsTab:GetRight() - 15, "alone: 15 px into the last tab, like Blizzard's own")
ASSERT(type(AuctionHouseFrame.Tabs) == "table" and #AuctionHouseFrame.Tabs == 3, "Blizzard's Tabs table is untouched")
-- (2) Auctionator builds its tabs after ours, on the same Blizzard tab: both would sit in the same slot
local a, b, c = addAuctionator()
ASSERT(mine:GetLeft() < a:GetRight() - 20, "setup: ours and Auctionator's first tab collide")
Advance(0.6)
local rel = select(2, mine:GetPoint(1))
ASSERT(rel == c, "after a moment our tab sits behind Auctionator's last tab, not in the slot of its first: " .. tostring(rel and rel:GetName()))
ASSERT(mine:GetLeft() >= c:GetRight() - 16 and mine:IsShown(), "no overlap with Auctionator's tabs, tab shown")
ASSERT(NS.AHTab.Status() == "tab" and NS.AHTab.Tab() == mine, "still a tab, not the fallback")
ASSERT(mine:GetRight() < 1920, "on screen")
-- the filter button and the sub-tab are not mistaken for tabs
local lines, status, text = NS.AHTab.Diagnose()
local joined = table.concat(lines, "\n")
ASSERT(status == "PASS" and text:find("AuctionatorTabs_Cancelling", 1, true), "diagnosis: " .. status .. " " .. text)
ASSERT(joined:find("AuctionatorTabs_Shopping", 1, true) and joined:find("other addon tab", 1, true) and joined:find("Blizzard tab AuctionHouseFrameBuyTab", 1, true), "diagnosis lists the tabs of both: " .. joined)
ASSERT(not joined:find("SomeFilterButton", 1, true) and not joined:find("AuctionsFrameAuctionsTab", 1, true), "diagnosis ignores buttons that are no tabs")
-- clicking opens the page; a Blizzard tab closes it, our tab is selected / deselected
mine._scripts.OnClick(mine)
ASSERT(CraftRankAHPage:IsShown(), "click opens the CraftRank page")
AuctionHouseFrame:SetDisplayMode("Buy")
ASSERT(not CraftRankAHPage:IsShown(), "a Blizzard tab closes it")
-- /crank ahtab prints the lines and the verdict
local out = printed(function() SlashCmdList.CRAFTRANK("ahtab") end)
ASSERT(out:find("AH tab: PASS", 1, true) and out:find("AuctionatorTabs_Selling", 1, true), "/crank ahtab prints the measurements: " .. out)
-- (3) a fourth tab shows up later (another addon): we move again, on the next display mode change
local d = tabButton("OtherAddonTab", 80, c)
AuctionHouseFrame:SetDisplayMode("Sell")
ASSERT(select(2, mine:GetPoint(1)) == d and mine:GetLeft() >= d:GetRight() - 16, "a later tab moves ours again (display mode change)")
-- (4) the row is full to the edge of the screen: plain button under the window, tab hidden, same page
d:SetRect(1700, 270, 400, 32) -- ends at 2100, off the 1920 wide screen; ours would follow it
AuctionHouseFrame:SetDisplayMode("Auctions")
local btn = NS.AHTab.Tab()
ASSERT(btn ~= mine and btn == CraftRankAHButton and btn:IsShown() and not mine:IsShown(), "off screen: the plain button replaces the tab")
ASSERT(NS.AHTab.Status() == "button", "status says button")
lines, status, text = NS.AHTab.Diagnose()
ASSERT(status == "PASS" and text:find("off the screen", 1, true), "diagnosis explains the fallback: " .. text)
btn._scripts.OnClick(btn)
ASSERT(CraftRankAHPage:IsShown(), "the button opens the page too")
d:Hide(); NS.AHTab.Place("test")
ASSERT(NS.AHTab.Tab() == mine and mine:IsShown() and not btn:IsShown(), "the other tab went away: back to the tab in the row")
ASSERT(CraftRankAHPage:IsShown(), "the page stayed open through the switch")
AuctionHouseFrame:Hide()
-- (5) the window opened again: placement checked again
a:Hide(); b:Hide(); c:Hide()
AuctionHouseFrame:Show(); Advance(3)
ASSERT(select(2, mine:GetPoint(1)) == AuctionHouseFrame.AuctionsTab, "hidden tabs are ignored, ours is back behind Blizzard's last")
""")
print("\n".join(L26.eval("PRINTS").values()))

# Auctionator loaded first (its tabs exist when CraftRank builds its own)
L27 = mockenv.load()
L27.execute(AHT_SETUP + r"""
local a, b, c = addAuctionator()
openAH(); Advance(3)
local mine = NS.AHTab.Tab()
ASSERT(mine == CraftRankAHTab and select(2, mine:GetPoint(1)) == c and mine:GetLeft() >= c:GetRight() - 16, "built after Auctionator: placed behind its last tab")
ASSERT(NS.AHTab.Status() == "tab", "status tab")
-- the window without any tab to anchor to (other UI): plain button
AuctionHouseFrame.BuyTab, AuctionHouseFrame.SellTab, AuctionHouseFrame.AuctionsTab, AuctionHouseFrame.Tabs = nil, nil, nil, nil
local lines, status = NS.AHTab.Diagnose()
ASSERT(status == "PASS" or status == "FAIL", "diagnosis still answers")
-- /crank selftest carries the line
local before = #PRINTS
SlashCmdList.CRAFTRANK("selftest")
local all = table.concat(PRINTS, "\n", before + 1)
ASSERT(all:find("AH tab position", 1, true), "selftest has the AH tab position line: " .. all:sub(1, 300))
""")
print("ok: AH tab next to other addons' tabs")

