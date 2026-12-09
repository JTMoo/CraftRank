local _, ns = ...

-- Auction house helpers. Events AUCTION_HOUSE_SHOW / AUCTION_HOUSE_CLOSED are documented in
-- Blizzard_APIDocumentationGenerated. Searching works like Blizzard's own code does it (the
-- professions frame): AuctionHouseFrame:SetSearchText(name) then a click on SearchBar.SearchButton.
-- Only ever called from a button click of ours (a hardware event). CraftRank never buys or bids.

ns.AH = {}
local open = false

-- True while the auction house window is up.
function ns.AH.IsOpen()
  return open and AuctionHouseFrame ~= nil and AuctionHouseFrame:IsShown() and true or false
end

-- Puts the item's name into the AH search box and runs the search. Returns true when it started.
-- The browse query has no exact-match option, so this finds every item containing the name.
function ns.AH.Search(itemID)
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
  local ok, accepted = pcall(AuctionHouseFrame.SetSearchText, AuctionHouseFrame, name)
  if not ok then ns.ReportError("auction house search", accepted); return false end
  if not accepted then
    ns.Print("Switch the auction house to the Buy (Browse) tab, then click again.")
    return false
  end
  local bar = AuctionHouseFrame.SearchBar
  local button = bar and bar.SearchButton
  local started, err = pcall(function()
    if button and button.Click then button:Click() elseif bar and bar.StartSearch then bar:StartSearch() end
  end)
  if not started then ns.ReportError("auction house search", err); return false end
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
