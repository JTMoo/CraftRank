# ---- round 11: interaction, part 2: flips, zones, headers, status line, checklist, shopping list lines
W2 = _rp.new_world()
W2.execute(r"""
CRAFTRANK_RAISE = true
TIME = TIME or 0
local function rows(kind) return FindAll(function(f) return f.cells ~= nil and f.data ~= nil and f:IsShown() and (kind == nil or f.data.kind == kind) end, CraftRankFrame) end
local function printed(fn) PRINTS = {}; fn(); return table.concat(PRINTS, "\n") end
local function tip(frame) TIPLINES = {}; TIPDATA = {}; frame._scripts.OnEnter(frame); local t = table.concat(TIPLINES, "\n"); frame._scripts.OnLeave(frame); return t end
local function statusBtn(frag)
  for _, b in ipairs(FindAll(function(f) return f.part ~= nil and f:IsShown() end, CraftRankFrame)) do
    if b.part.text:find(frag, 1, true) then return b end
  end
end

-- flips: left click pins the nearest vendor, again the next one; hover zones list the top 3 sellers
SlashCmdList.CRAFTRANK(""); NS.db.settings.mode = "flips"; NS.db.settings.flipContinent = false; NS.RefreshUI(); RunTimers()
local pins = {}
local origPin = NS.VendorDB.Pin
NS.VendorDB.Pin = function(w, label) pins[#pins + 1] = w.name; return true end
local multi
for _, f in ipairs(rows("flip")) do if f.data.itemID == 91401 then multi = f end end
ASSERT(multi and #multi.data.where == 4, "a flip with four sellers is listed")
multi:Click("LeftButton"); multi:Click("LeftButton")
ASSERT(pins[1] == multi.data.where[1].name and pins[2] == multi.data.where[2].name, "left click pins the nearest vendor, again the next one")
ASSERT(multi.sel:IsShown(), "the clicked flip row is selected")
local z = multi.zones.vendor
ASSERT(z and z:IsShown() and z:IsMouseEnabled(), "the vendor cell is a hover zone")
local t = tip(z)
ASSERT(t:find(multi.data.where[1].name, 1, true) and t:find("+1 more", 1, true), "the vendor zone lists the top 3 sellers and counts the rest: " .. t)
ASSERT(t:find("Click: pin", 1, true), "and says what a click does")
pins = {}
z:Click("LeftButton")
ASSERT(#pins == 1, "clicking the vendor name pins a vendor as the row does")
local iz = multi.zones.item
t = tip(iz)
ASSERT(t:find("Click: pin the vendor", 1, true) and t:find("Ctrl: dressing room", 1, true), "the item zone tooltip explains the clicks: " .. t)
ASSERT(multi.zones.listed and tip(multi.zones.listed):find("Listed", 1, true), "the Listed cell explains itself on hover")
ASSERT(tip(multi.zones.seen):find("Seen", 1, true), "so does Seen")
-- a flip with no known vendor location: the click says so instead of staying silent
local none
for _, f in ipairs(rows("flip")) do if #f.data.where == 0 then none = f end end
ASSERT(none, "a flip without a vendor location is listed")
if none then
  SOUNDS = {}
  local out = printed(function() none:Click("LeftButton") end)
  ASSERT(out:find("No vendor location", 1, true) and #SOUNDS == 0, "a flip without a location says so, silently: " .. out)
end
NS.VendorDB.Pin = origPin
-- right-click menu of a flip: pin, search, link, hide
MENU = nil; multi:Click("RightButton")
ASSERT(MenuEntry("Pin vendor (again: next)") and MenuEntry("Search the AH") and MenuEntry("Link in chat") and MenuEntry("Hide this item"), "flip menu entries")

-- column headers: hover explains, click sorts
local function header(title)
  for _, b in ipairs(FindAll(function(f) return f._kind == "Button" and f._scripts.OnClick and f:IsShown() and f.text and f.text._text == title end, CraftRankFrame)) do return b end
end
local hl = header("Listed")
ASSERT(hl, "Listed header exists")
ASSERT(hl.craftRankTip or hl._scripts.OnEnter, "headers react to the mouse")
t = tip(hl)
ASSERT(t:find("Click to sort", 1, true) and t:find("Listed", 1, true), "header tooltip explains the column and the click: " .. t)
SOUNDS = {}; TIME = TIME + 1
hl:Click("LeftButton")
ASSERT(NS.db.settings.flipSortKey == "listed", "a header click sorts")
ASSERT(SOUNDS[#SOUNDS] == SOUNDKIT.IG_CHARACTER_INFO_TAB, "with the tab sound")

-- crafts status line: every part explains itself, the clickable ones act
NS.db.settings.mode = "crafts"; NS.RefreshUI(); RunTimers()
local sk = statusBtn("skipped (no price)")
ASSERT(sk, "skipped part is clickable")
t = tip(sk)
ASSERT(t:find("Skipped", 1, true), "its tooltip has a title: " .. t)
local out = printed(function() sk:Click("LeftButton") end)
ASSERT(out:find("recipes skipped for a missing price", 1, true) and out:find("no price for", 1, true), "the skipped part prints which recipes and why: " .. out)
local _, total = NS.SkippedReport(10)
ASSERT(total and total > 0, "SkippedReport counts")
local lines = 0; for _ in out:gmatch("\n") do lines = lines + 1 end
ASSERT(lines <= 13, "at most ten recipes are listed (" .. lines .. " lines)")
local quiet = statusBtn("under 100 listed")
local before = #rows("craft")
quiet:Click("LeftButton")
ASSERT(#rows("craft") > before, "'hidden (under N listed)' shows the hidden crafts for now")
ASSERT(statusBtn("shown"), "and the part turns into a 'shown' toggle")
statusBtn("shown"):Click("LeftButton")
ASSERT(#rows("craft") == before, "clicking again hides them")
NS.db.settings.mode = "flips"; NS.RefreshUI(); NS.db.settings.mode = "crafts"; NS.RefreshUI()
ASSERT(next(NS.tempShow) == nil, "temporary shows are forgotten when the tab changes")
local pr = statusBtn("prices:")
out = printed(function() pr:Click("LeftButton") end)
ASSERT(out:find("Prices come from", 1, true), "the prices part explains the source: " .. out)
out = printed(function() statusBtn("market scan"):Click("LeftButton") end)
ASSERT(out:find("Market scan", 1, true) or out:find("market scan", 1, true), "the market scan part reports the last scan: " .. out)
AuctionHouseFrame = CreateFrame("Frame", "AuctionHouseFrame")
AuctionHouseFrame.SearchBar = CreateFrame("Frame")
AuctionHouseFrame.SearchBar.SearchButton = CreateFrame("Button")
AuctionHouseFrame.SetSearchText = function(self, text) self.SearchBar.text = text; return true end
SEARCHES = {}
AuctionHouseFrame.SearchBar.SearchButton:SetScript("OnClick", function() SEARCHES[#SEARCHES + 1] = AuctionHouseFrame.SearchBar.text end)
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show()
out = printed(function() statusBtn("market scan"):Click("LeftButton") end)
ASSERT(out:find("tab at the auction house is open", 1, true) and AuctionHouseFrame ~= nil and CraftRankAHPage ~= nil and CraftRankAHPage:IsShown(), "with the AH open the part opens CraftRank's tab: " .. out)
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()

-- shopping list lines
NS.HideShoppingList()
local row
for _, f in ipairs(rows("craft")) do if f.data.itemID == 91104 then row = f end end
row = row or rows("craft")[1]
row:Click("LeftButton"); CraftRankShopFrame.box:SetText("3"); RunTimers()
local function slines() return FindAll(function(f) return f.cells ~= nil and f.cells.item ~= nil and f.data == nil and f:IsShown() and f ~= CraftRankShopFrame end, CraftRankShopFrame) end
local function sline(frag) for _, l in ipairs(slines()) do if l.cells.item._text:find(frag, 1, true) then return l end end end
local done = {}
for id = 91001, 91299, 2 do BAGS[id] = 1000 end; NS.Prices.ClearCache()
NS.VendorDB.Pin = function(w) pins[#pins + 1] = w.name; return true end
for _, cr in ipairs(rows("craft")) do
  NS.ShowShoppingList(cr.data, CraftRankFrame); CraftRankShopFrame.box:SetText("3"); RunTimers()
  -- the line frames are reused by every list: act on them right away
  for _, l in ipairs(slines()) do
    if l.step and not done.step then
      done.step = true
      out = printed(function() l:Click("LeftButton") end)
      ASSERT(out:find("Craft ", 1, true), "a craft step prints the recipe link: " .. out)
      ASSERT(tip(l):find("Click", 1, true), "and its tooltip says what the click does: " .. tip(l))
    elseif l.haveNames and not done.have then
      done.have = true
      out = printed(function() l:Click("LeftButton") end)
      ASSERT(out:find("Already in your bags", 1, true), "Already have lists what is covered: " .. out)
    elseif l.group and l.pinTarget and not l.mat and not done.head then
      done.head = true
      pins = {}
      l:Click("LeftButton")
      ASSERT(#pins == 1, "a vendor header pins the vendor")
    elseif l.mat and l.searchItem and not done.mat then
      done.mat = true
      SEARCHES = {}
      Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
      out = printed(function() l:Click("LeftButton") end)
      ASSERT(#SEARCHES == 0, "an AH line without the AH open does not search")
      AuctionHouseFrame:Show(); Fire("AUCTION_HOUSE_SHOW"); RunTimers()
      l:Click("LeftButton")
      ASSERT(#SEARCHES == 1, "with the AH open an AH line searches")
      Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
    end
  end
end
NS.VendorDB.Pin = origPin
for _, k in ipairs({ "step", "have", "head", "mat" }) do ASSERT(done[k], "a shopping list with a " .. k .. " line was clicked") end
local P = CraftRankShopFrame
for _, key in ipairs({ "tBuy", "tSell", "tProfit" }) do ASSERT(P[key] ~= nil, "total " .. key .. " exists") end
local zones = FindAll(function(f) return f._kind == "Frame" and f.craftRankTip and f:IsShown() end, P)
ASSERT(#zones >= 3, "the totals have hover zones with breakdown tooltips")
for _, zf in ipairs(zones) do ASSERT(#tip(zf) > 0, "a totals zone shows a tooltip") end
-- minus is disabled at 1 and says why
P.box:SetText("1"); RunTimers()
ASSERT(not P.minus._enabled, "minus is disabled at one craft")
ASSERT(tip(P.minus):find("1", 1, true), "and its tooltip says why: " .. tip(P.minus))
NS.HideShoppingList()
""")
print("ok: flips, zones, headers, status line, shopping list lines")

