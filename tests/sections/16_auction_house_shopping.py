# ---- R4.1 auction house shopping
L.execute('''
print("=== round 4: auction house shopping")
local frame = CraftRankFrame
local s = NS.db.settings
s.mode = "crafts"
frame:Show(); NS.RefreshUI()
-- a fake Blizzard auction house window
SEARCHES = {}
AHMODE = "buy"
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame.SearchBar = CreateFrame("Frame")
AuctionHouseFrame.SearchBar.SearchButton = CreateFrame("Button")
AuctionHouseFrame.SetSearchText = function(self, text)
  if AHMODE ~= "buy" then return false end
  self.SearchBar.text = text
  return true
end
AuctionHouseFrame.SearchBar.SearchButton:SetScript("OnClick", function() SEARCHES[#SEARCHES + 1] = AuctionHouseFrame.SearchBar.text end)
local origGet, origWhere = NS.VendorDB.Get, NS.VendorDB.Where
NS.VendorDB.Where = function(info)
  return { { name = info.vendor or "Jon", zone = info.zone or "Ironforge", npcID = info.npcID or 5, map = 1, x = 0.5, y = 0.5 } }
end
local row = { kind = "craft", recipeID = 99998, itemID = 7, yield = 1, net = 5000, cost = { parts = {
  { itemID = 5, count = 2, unit = 100, source = "AH" },
  { itemID = 2, count = 4, unit = 40, source = "AH" },
  { itemID = 6, count = 1, unit = 20, source = "Vendor" },
} } }
BAGS = {}
NS.ShowShoppingList(row, frame)
local panel = CraftRankShopFrame
local function ln(text)
  for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
    if l:IsShown() and l.cells.item:GetText():find(text, 1, true) then return l end
  end
end
local function btn(text) return FindAll(function(f) return f._kind == "Button" and f._text == text end, panel)[1] end
local function click(l) l._scripts.OnClick(l, "LeftButton") end
local function printed(fn) local b = #PRINTS; fn(); return table.concat(PRINTS, "\\n", b + 1) end

-- closed: nothing happens, with a hint
ASSERT(not NS.AH.IsOpen(), "auction house starts closed")
ASSERT(printed(function() click(ln("Bronze Bar")) end):find("Open the auction house first", 1, true) and #SEARCHES == 0, "clicking an AH line while closed does not search")
local function hover(l) l._scripts.OnEnter(l); local t = table.concat(TIPLINES, "\\n"); l._scripts.OnLeave(l); return t end
ASSERT(hover(ln("Bronze Bar")):find("Open the AH to search", 1, true) and not hover(ln("Bronze Bar")):find("Click: search", 1, true), "AH line tooltip, AH closed: Open the AH to search")
ASSERT(hover(ln("Auction house")):find("Open the AH to search", 1, true), "AH head tooltip, AH closed: Open the AH to search")
ASSERT(hover(ln("Thread")):find("Click: pin vendor", 1, true) or hover(ln("Thread")):find("Click: pin", 1, true), "vendor line tooltip: pin vendor")
-- open
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
ASSERT(NS.AH.IsOpen(), "AUCTION_HOUSE_SHOW plus a visible frame means open")
ASSERT(not ln("Auction house").cells.item:GetText():find("click", 1, true), "the AH header carries no prose, the lines explain themselves")
ASSERT(hover(ln("Bronze Bar")):find("Click: search on the AH", 1, true) and not hover(ln("Bronze Bar")):find("Open the AH", 1, true), "AH line tooltip, AH open: Click: search on the AH")
ASSERT(hover(ln("Auction house")):find("Click: search the next item", 1, true), "AH head tooltip, AH open: search the next item")
ASSERT(ln("Bronze Bar").searchItem and not ln("Thread").searchItem, "AH lines can be searched, vendor lines not")
click(ln("Bronze Bar"))
ASSERT(#SEARCHES == 1 and SEARCHES[1] == "Bronze Bar", "clicking an AH line searches by item name")
btn("Search next"):Click()
ASSERT(SEARCHES[2] == "Tin Ore", "Search next goes to the next AH line")
btn("Search next"):Click()
ASSERT(SEARCHES[3] == "Bronze Bar", "Search next wraps around")
-- Buy tab not showing
AHMODE = "sell"
ASSERT(printed(function() click(ln("Tin Ore")) end):find("Buy (Browse) tab", 1, true) and #SEARCHES == 3, "wrong AH tab: a hint, no search")
AHMODE = "buy"
-- Shift-click still links, not searches
local linked
local origInsert = NS.InsertLink
NS.InsertLink = function(id) linked = id end
IsShiftKeyDown = function() return true end
click(ln("Tin Ore"))
IsShiftKeyDown = function() return false end
NS.InsertLink = origInsert
ASSERT(linked == 2 and #SEARCHES == 3, "shift-click still links the item")

-- bags fill in: line gets a check and Search next skips it
BAGS[5] = 2
Fire("BAG_UPDATE_DELAYED"); RunTimers()
local done = ln("Bronze Bar")
ASSERT(done.cells.item:GetText():find("common-icon-checkmark", 1, true), "a filled line shows a check")
ASSERT(not done.searchItem, "a filled line offers no search")
local texts = {}
for _, l in ipairs(FindAll(function(f) return f.cells ~= nil end, panel)) do
  if l:IsShown() then texts[#texts + 1] = (l.cells.item:GetText():gsub("|c%x%x%x%x%x%x%x%x", ""):gsub("|r", ""):gsub("|A[^|]*|a", "[x]")) end
end
local flat = table.concat(texts, "\\n")
ASSERT(flat:find("Auction house.*%[x%] +Bronze Bar.*Jon") ~= nil, "the filled line stays in the Auction house group")
SEARCHES = {}
btn("Search next"):Click()
ASSERT(#SEARCHES == 1 and SEARCHES[1] == "Tin Ore", "Search next skips the filled line")
BAGS[2] = 4
Fire("BAG_UPDATE_DELAYED"); RunTimers()
ASSERT(printed(function() NS.ShopSearchNext() end):find("Nothing left to buy", 1, true) and #SEARCHES == 1, "nothing left: Search next says so")
ASSERT(not btn("Search next"):IsEnabled(), "nothing left: the button is disabled")
btn("Search next")._scripts.OnEnter(btn("Search next"))
ASSERT(table.concat(TIPLINES, "\\n"):find("Nothing left to buy at the AH", 1, true), "and its tooltip says why")
local out = printed(function() btn("Print to chat"):Click() end)
ASSERT(not out:find("link5", 1, true) and out:find("buy ", 1, true), "print to chat leaves out the filled lines: " .. out)

-- closing the AH refreshes, reopening hints when the list was used recently
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide(); RunTimers()
ASSERT(not NS.AH.IsOpen(), "closed again")
BAGS = {}
NS.HideShoppingList()
TIME = (TIME or 0) + 60
out = printed(function() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end)
ASSERT(out:find("Shopping list for Gadget: 2 item(s) to buy here", 1, true), "reopening the AH hints about the recent list: " .. out)
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide(); RunTimers()
TIME = TIME + 3 * 3600
out = printed(function() Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show() end)
ASSERT(not out:find("Shopping list for", 1, true), "an old list gives no hint")

-- flip rows: right-click searches while the AH is open
s.mode = "flips"; NS.RefreshUI()
local flip
for _, rf in ipairs(FindAll(function(f) return f.cells ~= nil end, frame)) do
  if rf:IsShown() and type(rf.data) == "table" and rf.data.kind == "flip" then flip = rf; break end
end
ASSERT(flip, "a flip row is listed")
SEARCHES = {}
flip:Click("RightButton")
ASSERT(MENU and MENU.owner == flip, "right-click on a flip opens the row menu")
local search = MenuEntry("Search the AH")
ASSERT(search and search.enabled, "Search the AH is enabled while the AH is open")
search.cb()
ASSERT(#SEARCHES == 1 and SEARCHES[1] == NAMES[flip.data.itemID], "the menu entry searches the AH")
flip._scripts.OnEnter(flip)
ASSERT(table.concat(TIPLINES, "\\n"):find("Right-click: menu", 1, true), "flip tooltip mentions the menu")
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
SEARCHES = {}
flip:Click("RightButton")
search = MenuEntry("Search the AH")
ASSERT(search and not search.enabled and search.tooltip, "with the AH closed the entry is disabled and says why")
s.mode = "crafts"
NS.VendorDB.Get, NS.VendorDB.Where = origGet, origWhere
NS.HideShoppingList()
BAGS = {}
RunTimers()
''')
print("\n".join(L.eval("PRINTS").values()))

