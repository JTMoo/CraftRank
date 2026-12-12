# ---- round 11: interaction, part 3: checklist, help strip, tabs, AH tab buttons
W3 = _rp.new_world()
for nm, fn in ((n, f) for n, _, f in _rp.STATES if n == "empty_checklist"):
    fn(W3, {})
W3.execute(r"""
CRAFTRANK_RAISE = true
TIME = TIME or 0
local function printed(fn) PRINTS = {}; fn(); return table.concat(PRINTS, "\n") end
local function tip(frame) TIPLINES = {}; TIPDATA = {}; frame._scripts.OnEnter(frame); local t = table.concat(TIPLINES, "\n"); frame._scripts.OnLeave(frame); return t end
local o = CraftRankFrame.onboard
ASSERT(o and o:IsShown(), "the empty list shows the checklist")
local n = 0
for _, b in ipairs(o.lines) do
  if b:IsShown() then
    n = n + 1
    ASSERT(b._enabled ~= false and b:IsMouseEnabled(), "step " .. n .. " takes the mouse")
    ASSERT(#tip(b) > 0, "step " .. n .. " says what a click does on hover")
    local out = printed(function() b:Click("LeftButton") end)
    ASSERT(#out > 0, "step " .. n .. " answers a click in chat: " .. out)
  end
end
ASSERT(n >= 3, "the checklist has its steps")
-- with the AH open, the 'scan' step opens CraftRank's tab
AucAdvanced = nil; NS.db.market = nil; NS.Prices.ClearCache(); NS.RefreshUI(); RunTimers()
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame"); Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
local first
for _, b in ipairs(o.lines) do if b:IsShown() and not first then first = b end end
local out = printed(function() first:Click("LeftButton") end)
ASSERT(CraftRankAHPage and CraftRankAHPage:IsShown() and out:find("tab at the auction house is open", 1, true), "the scan step opens CraftRank's AH tab when the AH is open: " .. out)
-- the open/close button of the AH page toggles the window and relabels
local ob = CraftRankAHOpenButton
ASSERT(ob, "the AH page has an Open button")
CraftRankFrame:Show(); NS.AHTabUpdate()
ASSERT(ob._text == "Close CraftRank", "it says Close while the window is open: " .. tostring(ob._text))
ob:Click("LeftButton")
ASSERT(not CraftRankFrame:IsShown() and ob._text == "Open CraftRank", "a click closes the window and relabels the button")
ob:Click("LeftButton")
ASSERT(CraftRankFrame:IsShown() and ob._text == "Close CraftRank", "and the next click opens it again")
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
-- tabs: a click switches tab, plays the tab sound and clears the selection
SOUNDS = {}; TIME = TIME + 1
CraftRankFrameTab2:Click("LeftButton")
ASSERT(NS.db.settings.mode == "flips" and SOUNDS[#SOUNDS] == SOUNDKIT.IG_CHARACTER_INFO_TAB, "the Vendor flips tab switches and plays the tab sound")
CraftRankFrameTab1:Click("LeftButton")
ASSERT(NS.db.settings.mode == "crafts", "and back")
-- checkboxes of the window: on and off sounds
NS.ShowSettings()
local cb = FindByText(CraftRankFrame, "Mats in bags")
ASSERT(cb, "the Mats in bags checkbox exists (in the settings panel)")
local box = cb._parent
SOUNDS = {}; TIME = TIME + 1
box:SetChecked(true); box:Click("LeftButton")
ASSERT(SOUNDS[#SOUNDS] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_ON, "ticking plays the on sound")
TIME = TIME + 1; box:SetChecked(false); box:Click("LeftButton")
ASSERT(SOUNDS[#SOUNDS] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_OFF, "unticking plays the off sound")
""")
print("ok: checklist, tabs, AH tab buttons")

# ---- round 11: mouse audit over every preview state (tools/audit_ui.py)
print("=== round 11: ui audit")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import audit_ui
assert audit_ui.selftest() == audit_ui.SELFTEST_EXPECT, "the audit finds every kind of defect it knows: %s" % audit_ui.selftest()
found = audit_ui.run()
assert not found, "UI audit findings:\n" + "\n".join("%s %s %s %s" % (f["state"], f["rule"], f["element"], f["detail"]) for f in found)
print("ok: ui audit, %d states, no findings" % len(audit_ui.rp.STATES))

