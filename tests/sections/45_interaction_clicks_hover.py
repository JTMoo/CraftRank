# ---- round 11: interaction (clicks, hover, selection, menu, status line); uses the preview tool's sample world
print("=== round 11: interaction")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import render_preview as _rp
W = _rp.new_world()
W.execute(r"""
CRAFTRANK_RAISE = true
TIME = TIME or 0
local function rows(kind) return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f:IsShown() and (kind == nil or f.data.kind == kind) end, CraftRankFrame) end
local function printed(fn) PRINTS = {}; fn(); return table.concat(PRINTS, "\n") end
local function statusBtn(frag)
  for _, b in ipairs(CraftRankFrame.statusBar and CraftRankFrame.statusBar.buttons or FindAll(function(f) return f.part ~= nil end, CraftRankFrame)) do
    if b:IsShown() and b.part and b.part.text:find(frag, 1, true) then return b end
  end
end
STATUSBTN = statusBtn

-- ns.OnClick registers what it handles
local lb = CreateFrame("Button", nil, UIParent); local rb = CreateFrame("Button", nil, UIParent)
local lhits, rhits = 0, 0
NS.OnClick(lb, function() lhits = lhits + 1 end)
NS.OnClick(rb, function() lhits = lhits + 1 end, function() rhits = rhits + 1 end)
ASSERT(rb._clicks and table.concat(rb._clicks, ",") == "LeftButtonUp,RightButtonUp", "a right handler registers RightButtonUp")
ASSERT(lb._clicks == nil, "a left-only button keeps the default registration")
lb:Click("RightButton"); ASSERT(lhits == 0, "a right click on a left-only button does nothing, as in the client")
rb:Click("RightButton"); rb:Click("LeftButton"); ASSERT(rhits == 1 and lhits == 1, "both buttons reach their own handler")
lb:Disable(); lb:Click("LeftButton"); ASSERT(lhits == 1, "a disabled button ignores clicks")
-- a handler returning false is silent, the others play the UI sound; two sounds in one instant play once
SOUNDS = {}
local sb = CreateFrame("Button", nil, UIParent)
NS.OnClick(sb, function() return false end); sb:Click("LeftButton")
ASSERT(#SOUNDS == 0, "a click that changed nothing is silent")
NS.OnClick(sb, function() end); TIME = TIME + 1; sb:Click("LeftButton")
ASSERT(#SOUNDS == 1 and SOUNDS[1] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_ON, "a click plays the select sound")
sb:Click("LeftButton"); ASSERT(#SOUNDS == 1, "two sounds in the same instant play once")
NS.OnClick(sb, function() return "off" end); TIME = TIME + 1; sb:Click("LeftButton")
ASSERT(SOUNDS[2] == SOUNDKIT.IG_MAINMENU_OPTION_CHECKBOX_OFF, "off sound for closing")
NS.OnClick(sb, function() return "tab" end); TIME = TIME + 1; sb:Click("LeftButton")
ASSERT(SOUNDS[3] == SOUNDKIT.IG_CHARACTER_INFO_TAB, "tab sound")

-- crafts: left click selects the row and opens the list, again closes it; right click opens the menu
SlashCmdList.CRAFTRANK(""); NS.RefreshUI()
local crafts = rows("craft")
ASSERT(#crafts >= 2, "crafts are listed")
local r1, r2 = crafts[1], crafts[2]
SOUNDS = {}
r1:Click("LeftButton")
ASSERT(r1.sel:IsShown() and not r2.sel:IsShown(), "the clicked row is highlighted as selected")
ASSERT(CraftRankShopFrame and CraftRankShopFrame:IsShown(), "a left click opens the shopping list")
ASSERT(#SOUNDS >= 1, "the click plays a sound")
r2:Click("LeftButton")
ASSERT(r2.sel:IsShown() and not r1.sel:IsShown(), "selecting another row moves the selection")
r2:Click("LeftButton")
ASSERT(not r2.sel:IsShown() and not CraftRankShopFrame:IsShown(), "clicking the selected row again closes the list and clears the selection")
r1:Click("LeftButton"); NS.HideShoppingList()
ASSERT(not r1.sel:IsShown(), "closing the shopping list clears the selection")
r1:Click("LeftButton"); CraftRankFrame.tabs = CraftRankFrame.tabs
-- modifiers: shift links, ctrl opens the dressing room; neither opens the list
NS.HideShoppingList()
local shift = false; IsShiftKeyDown = function() return shift end
local ctrl = false; IsControlKeyDown = function() return ctrl end
DRESSED = {}
ctrl = true; r2:Click("LeftButton"); ctrl = false
ASSERT(#DRESSED == 1 and DRESSED[1]:find("item:" .. r2.data.itemID, 1, true), "ctrl-click opens the dressing room with the item")
ASSERT(not CraftRankShopFrame:IsShown(), "a ctrl-click does not open the list")
shift = true
local out = printed(function() r2:Click("LeftButton") end)
shift = false
ASSERT(out:find(NAMES[r2.data.itemID] or "|Hitem", 1, true) or out:find("item:", 1, true), "shift-click links the item (chat when no edit box is open): " .. out)

-- right-click menu of a craft
NS.HideShoppingList(); NS.ClearSelection()
MENU = nil
r1:Click("RightButton")
ASSERT(MENU and MENU.owner == r1, "right-click opens the menu on that row")
local titles = {}
for _, e in ipairs(MENU.entries) do titles[#titles + 1] = e.text or "-" end
ASSERT(MenuEntry("Shopping list") and MenuEntry("Put in AH search box") and MenuEntry("Link in chat") and MenuEntry("Hide this item"), "craft menu entries: " .. table.concat(titles, ","))
ASSERT(not MenuEntry("Pin vendor"), "crafts have no vendor pin")
ASSERT(r1.sel:IsShown(), "the row of an open menu is selected")
MenuEntry("Shopping list").cb()
ASSERT(CraftRankShopFrame:IsShown(), "menu: Shopping list opens the list")
local search = MenuEntry("Put in AH search box")
ASSERT(not search.enabled and search.tooltip, "Put in AH search box is disabled with a reason while the AH is closed")
local tt = {}
GameTooltip:ClearLines(); search.tooltip(GameTooltip)
ASSERT(table.concat(TIPLINES, "\n"):find("Open the auction house", 1, true), "the reason names the fix")

-- hide this item: persisted, row gone, /crank unhide and the options button bring it back
local hid = r1.data.itemID
local nBefore = #rows("craft")
out = printed(function() MenuEntry("Hide this item").cb() end)
ASSERT(NS.db.ignored[hid] == true, "Hide this item is saved")
ASSERT(out:find("is hidden", 1, true) and out:find("/crank unhide", 1, true), "a chat line says how to get it back: " .. out)
ASSERT(#rows("craft") == nBefore - 1, "the row is gone")
ASSERT(NS.IgnoredCount() == 1 and not CraftRankShopFrame:IsShown(), "the open list of the hidden item closes")
for _, x in ipairs(NS.WithoutIgnored(NS.Rank())) do ASSERT(x.itemID ~= hid, "chat lists skip hidden items") end
local hb = statusBtn("(Hide this item)")
ASSERT(hb, "the status line shows a clickable 'hidden' part")
hb:Click("LeftButton")
ASSERT(#rows("craft") == nBefore, "clicking 'hidden' shows them again for now")
ASSERT(NS.db.ignored[hid] == true, "the temporary show is not saved")
statusBtn("hidden items shown"):Click("LeftButton")
ASSERT(#rows("craft") == nBefore - 1, "clicking again hides them")
out = printed(function() SlashCmdList.CRAFTRANK("unhide") end)
ASSERT(NS.IgnoredCount() == 0 and out:find("1 hidden item shown again", 1, true), "/crank unhide: " .. out)
ASSERT(#rows("craft") == nBefore, "the row is back")
-- options page button
NS.Ignore(hid, true); NS.Refilter()
SlashCmdList.CRAFTRANK("options"); RunTimers()
local ub = FindByText(CraftRankOptionsFrame, "Unhide all (1)")
ASSERT(ub, "the options page shows how many items are hidden")
ub:Click("LeftButton")
ASSERT(NS.IgnoredCount() == 0, "the Unhide all button brings them back")
ub = FindByText(CraftRankOptionsFrame, "Unhide all")
ASSERT(ub and not ub._enabled, "with nothing hidden the button is disabled")
ub._scripts.OnEnter(ub)
ASSERT(table.concat(TIPLINES, "\n"):find("No items are hidden", 1, true), "and says why")
""")
print("ok: clicks, sounds, selection, modifiers, row menu, hide and unhide")

