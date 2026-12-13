# ---- 0.27: ADDON_ACTION_BLOCKED after a CraftRank search. CraftRank no longer runs Blizzard's search or writes its state:
# ns.AH.Fill only sets the search box text, the player presses Search. CraftRank registers no game menu Escape handler.
# Evidence (Forever UI source, see CLAUDE.md, ROOT CAUSE): the old search ran SearchBar:StartSearch from insecure code,
# which writes g_auctionHouseFilters (Blizzard_AuctionHouseSearchBar.lua:204), and SendBrowseQuery, which writes
# activeSearches, isDisplayingFavorites and displayMode (Blizzard_AuctionHouseFrame.lua:811-825); the buy calls are
# restricted in the API docs and were blocked after that.
import os
import re

print("=== 0.27: the search box fill, and no write to Blizzard's search state")
L.execute(r"""
AHMODE = "buy"
AH_TestWindow() -- tests/wow_mock.lua: AH_WRITES logs every call and write of Blizzard's search state
Fire("AUCTION_HOUSE_SHOW"); AuctionHouseFrame:Show(); RunTimers()
local id = 5 -- "Bronze Bar" in the mock's item names
local name = C_Item.GetItemInfo(id)
ASSERT(name == "Bronze Bar" and NS.AH.IsOpen(), "the window is open on the Buy tab with a named item")
ASSERT(NS.AH.Fill(id) == true, "Fill returns true when the name is in the box")
ASSERT(AuctionHouseFrame.SearchBar.SearchBox:GetText() == name, "the search box holds the item's name")
ASSERT(#SEARCHES == 1 and SEARCHES[1] == name, "exactly one SetText on the search box")
ASSERT(#AH_WRITES == 0, "no Blizzard search state written: " .. table.concat(AH_WRITES, ", "))
AHMODE = "sell"
ASSERT(NS.AH.Fill(id) == false and #SEARCHES == 1, "on another tab nothing goes into the box")
local before = #PRINTS
NS.AH.Fill(id)
ASSERT(table.concat(PRINTS, "\n", before + 1):find("Switch the auction house to the Buy (Browse) tab", 1, true), "and the player is told to switch tabs")
ASSERT(#AH_WRITES == 0, "no Blizzard search state written on another tab")
AHMODE = "buy"
Fire("AUCTION_HOUSE_CLOSED"); AuctionHouseFrame:Hide()
before = #PRINTS
NS.AH.Fill(id)
ASSERT(table.concat(PRINTS, "\n", before + 1):find("Open the auction house first", 1, true), "closed: Fill says to open the auction house")
ASSERT(#SEARCHES == 1 and #AH_WRITES == 0, "closed: nothing is written")
ASSERT(#ESC_HANDLERS == 0, "CraftRank registers no game menu handler (the list is Blizzard's)")
""")
print("ok: Fill writes no Blizzard search state on any path, CraftRank registers no Escape handler")

# ---- static guard: no addon file calls a Blizzard search, browse or purchase function, writes its state, or touches the
# game menu's Escape handler list. Comments are skipped. hooksecurefunc on SetDisplayMode (AHTab.lua) is a secure hook and
# is not a call, so it passes.
SEARCH_GUARD = [
    r"[:.](SetSearchText|StartSearch|SendBrowseQuery|SendSearchQuery|SetDisplayMode|PlaceBid|StartCommoditiesPurchase"
    r"|ConfirmCommoditiesPurchase|StartItemPurchase|StartItemBid|StartItemBuyout|BuyoutItem)\s*\(",
    r"\bSearchButton\b", r"\bg_auctionHouseFilters\b", r"\bactiveSearches\b", r"\bisDisplayingFavorites\b",
    r"\bdisplayMode\s*=(?!=)", r"RegisterGameMenuEscHandler", r"GameMenuEscPriority",
    r"C_AuctionHouse\.(PlaceBid|StartCommoditiesPurchase|ConfirmCommoditiesPurchase)",
]
# the guard itself fires on the code this replaced
assert any(re.search(p, "AuctionHouseFrame:SetSearchText(name)") for p in SEARCH_GUARD), "the guard fires on SetSearchText"
assert any(re.search(p, "SearchBar.SearchButton:Click()") for p in SEARCH_GUARD), "the guard fires on SearchButton"
addon_files = [l.strip().replace("\\", "/") for l in open(os.path.join(mockenv.ROOT, "CraftRank.toc"), encoding="utf-8")
               if l.strip().endswith(".lua") and not l.startswith("#")]
guard_hits = []
for f in addon_files:
    for n, line in enumerate(open(os.path.join(mockenv.ROOT, f), encoding="utf-8"), 1):
        code = line.split("--", 1)[0]
        for p in SEARCH_GUARD:
            if re.search(p, code):
                guard_hits.append(f"{f}:{n}: {line.strip()[:140]}")
assert not guard_hits, "addon code touches Blizzard's search, purchase or Escape state:\n" + "\n".join(guard_hits)
print(f"ok: no addon file ({len(addon_files)} files) calls or writes Blizzard's search, purchase or Escape state")
