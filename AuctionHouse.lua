local _, ns = ...

-- Auction house helpers. Events AUCTION_HOUSE_SHOW / AUCTION_HOUSE_CLOSED are documented in
-- Blizzard_APIDocumentationGenerated.
--
-- CraftRank never runs Blizzard's search and never writes its state. ns.AH.Fill puts the item's name into the search box
-- (a plain EditBox:SetText); the player presses Search or Enter there, which is Blizzard's own search from their click.
-- The search this replaced (AuctionHouseFrame:SetSearchText, then a click on SearchBar.SearchButton) ran Blizzard's code
-- from insecure addon code: SearchBar:StartSearch writes g_auctionHouseFilters (Blizzard_AuctionHouseSearchBar.lua:204)
-- and SendBrowseQuery writes activeSearches, isDisplayingFavorites and displayMode (Blizzard_AuctionHouseFrame.lua:811-825).
-- Blizzard's browse, row select and buy code reads those values later, and the buy calls (C_AuctionHouse.PlaceBid and
-- StartCommoditiesPurchase, both HasRestrictions in the API docs) were blocked with ADDON_ACTION_BLOCKED naming CraftRank.
-- The search box's own text handler (SearchBoxTemplate_OnTextChanged) only changes textures, the clear button and the
-- placeholder text. CraftRank never buys or bids.

ns.AH = {}
local open = false

-- True while the auction house window is up.
function ns.AH.IsOpen()
  return open and AuctionHouseFrame ~= nil and AuctionHouseFrame:IsShown() and true or false
end

-- Puts the item's name into the auction house search box. Nothing is searched here: the player presses Search (or
-- Enter) in the auction house. The browse query has no exact-match option, so that search finds every item whose name
-- contains the text. Returns true when the name is in the box.
function ns.AH.Fill(itemID)
  if not ns.AH.IsOpen() then
    ns.Print("Open the auction house first.")
    return false
  end
  local name = C_Item.GetItemInfo(itemID)
  if not name then
    C_Item.RequestLoadItemDataByID(itemID)
    ns.Print("The item name is still loading. Click again.")
    return false
  end
  -- The search bar is shown on the Buy tab (Buy, Item buy and Commodities buy); the other tabs hide it.
  local bar = AuctionHouseFrame.SearchBar
  local box = bar and bar.SearchBox
  if not (box and bar:IsShown()) then
    ns.Print("Switch the auction house to the Buy (Browse) tab, then click again.")
    return false
  end
  local ok, err = pcall(box.SetText, box, name)
  if not ok then ns.ReportError("auction house search box", err); return false end
  return true
end

local f = CreateFrame("Frame")
f:RegisterEvent("AUCTION_HOUSE_SHOW")
f:RegisterEvent("AUCTION_HOUSE_CLOSED")
f:RegisterEvent("PLAYER_LOGIN")
ns.OnScript(f, "OnEvent", function(_, event)
  if event == "AUCTION_HOUSE_SHOW" then
    open = true
    if ns.ShopAHChanged then ns.ShopAHChanged(true) end
    if ns.MarketAHChanged then
      ns.MarketAHChanged(true)
      ns.After(0.5, function() ns.MarketAHChanged(true) end, "market button") -- the frame may show after this event
    end
  elseif event == "AUCTION_HOUSE_CLOSED" then
    if not open then return end
    open = false
    if ns.ShopAHChanged then ns.ShopAHChanged(false) end
    if ns.MarketAHChanged then ns.MarketAHChanged(false) end
    -- Scans send no event of their own: look at the prices once the window is closed.
    ns.After(1, function() if ns.Prices.Stamp() and ns.RefreshUI then ns.RefreshUI() end end, "price age")
  else
    ns.After(8, function() ns.Prices.Stamp() end, "price age") -- baseline once price addons have loaded
  end
end, "auction house event")
