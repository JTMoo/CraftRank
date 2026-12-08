# CraftRank: notes for Claude Code

WoW Forever addon (client 1.60.1, `## Interface: 16001`). Ranks crafts (with sub-crafts) and vendor flips by profit using Auctioneer prices, and pins vendors on the map.

## Files

- `Core.lua` saved variables (`CraftRankDB`), defaults, settings migration, login hint (`PLAYER_LOGIN`, until the window was opened once), defaults (including `useAlts`, `tooltipLines`, `cooldownNote`, `matsInBags`, saved window position, `pricesAt`/`priceSig`), slash commands (`/crank`, `/craftrank`), and the error safety net: `ns.Safe(fn, label)` wraps every script, event handler, timer and slash command (`ns.OnScript`, `ns.OnHook`, `ns.After` do it for you; use `ns.Debounce(delay, fn, label)` for event bursts and `ns.Clock()` instead of `GetTime`). Errors are stored (last 20) in `CraftRankDB.errors`, announced once per session, shown by `/crank errors`. Always use these wrappers for new handlers.
- `Data/Vendors.lua` generated vendor snapshot. Don't edit by hand: run `tools/make_vendor_data.py`
- `AuctionHouse.lua` `AUCTION_HOUSE_SHOW/CLOSED` tracking (`ns.AH.IsOpen`), `ns.AH.Search(itemID)`: `AuctionHouseFrame:SetSearchText(name)` then a click on `AuctionHouseFrame.SearchBar.SearchButton`, exactly what Blizzard's professions frame does; only from our own button clicks; never buys or bids. Also runs the price-age check after the AH closes and at login
- `SelfTest.lua` `/crank selftest` (`ns.SelfTest()`): PASS/FAIL/SKIP lines against the real client, everything in pcall
- `VendorDB.lua` vendor lookup in layers: own visits > TylesserData (optional LoD addon, loaded via `C_AddOns.LoadAddOn`) > bundled snapshot. Vendor locations ordered by distance (`C_Map.GetWorldPosFromMapPos`, `ns.VendorDB.Away/Place`), map pins (`C_Map.SetUserWaypoint` + `C_SuperTrack`), TomTom if present
- `Prices.lua` AH price sources (AucAdvanced API, Auctioneer:Statistics, Auctionator fallback) with an optional seen count (`ns.Prices.AHSeen`, AucAdvanced only), merchant scanning (`MERCHANT_UPDATE` bursts are throttled, limited stock saved as `stock`), the price cache (`ClearCache`, `CacheAge`) and price age tracking (`ns.Prices.Stamp`, `ns.Prices.Age`, fingerprint of up to 300 items, checked on `AUCTION_HOUSE_CLOSED` and after login)
- `Recipes.lua` reads recipes from the profession window (`C_TradeSkillUI.GetRecipeSchematic`) and cooldowns (`GetRecipeCooldown`, guarded: only Blizzard's Mainline professions UI uses it), debounced and read 40 recipes per frame (chunked, a newer scan replaces a running one); the scan time per profession is stored in `chars[key].scanned`
- `Calc.lua` cost resolution (cheapest of AH / vendor / own craft, recursive, memoized, cycle-safe), `ns.PooledRecipes` (own + same-realm alts' recipes), `ns.Rank`, `ns.RankFlips`, `ns.SortRows` (column sort), `ns.AnnounceCooldowns` (login note), `ns.ShoppingList` (flattens the cost tree for N crafts, uses bag and bank counts, returns `groups`: AH, one per vendor, craft first deepest first, owned), risky price marker (`row.risky`), `canMakeNow` for the Mats in bags filter, `ns.FlipEconomics` (shared by flips and tooltips), `ns.BuyHint`, `ns.RecipeItems`, `ns.ItemColor`. `ns.Rank(keepPrices)` / `ns.RankFlips(only, keepPrices)` reuse the price cache when asked
- `Tooltip.lua` `ns.BestUse(itemID)` ("Best use" line for owned materials: reads `ns.rankRows`, set by every `ns.Rank`, never ranks on hover), CraftRank lines on item tooltips (`TooltipDataProcessor.AddTooltipPostCall`, `Enum.TooltipDataType.Item`), cached per item (`ns.TipInfo`, `ns.InvalidateTipCache`)
- `Options.lua` options page (`Settings.RegisterCanvasLayoutCategory` + `RegisterAddOnCategory`), `ns.SettingsChanged` keeps page, main window checkboxes and slash commands in step
- `ShopUI.lua` Pin route (`ns.PinRoute`, `ns.RouteMerchantShown` on `MERCHANT_SHOW`), shopping list panel (right-click a craft row), attached to the main window: groups, Search / Search next on AH lines (a line keeps its place with a check once filled, `state.plan`), live bag updates (`BAG_UPDATE_DELAYED`)
- `UI.lua` quick-start strip above the window (`ns.ShowHelpStrip`, `CraftRankDB.helpDismissed`, shares `checklist()` with the empty-list onboarding; existing users with `introSeen` start dismissed), main window (`ns.RefreshUI(keepPrices)` ranks and caches the rows, `ns.Refilter()` only re-filters and re-sorts the cached rows for search, sort and profession changes): sortable headers, `FauxScrollFrameTemplate` scroll bar, search box, profession dropdown, onboarding checklist, tooltips, click to pin
- `Minimap.lua` minimap button (draggable, `/crank minimap` hides it) and the client's addon menu entry (`AddonCompartmentFunc` in the .toc)

## Rules

- Forever runs the modern client API. Verify every Blizzard API against the Forever UI source: https://github.com/Gethe/wow-ui-source branch `forever` (see `Interface/AddOns/Blizzard_APIDocumentationGenerated`).
- Addons can't force a reload and are restricted in combat: keep it informational, no automation.
- Wrap optional/third-party calls in `pcall` so one failure never blocks scanning or ranking.
- Forever has no `ChatEdit_InsertLink`: use `ns.InsertLink` (`ChatFrameUtil.InsertLink`). Window templates in use: `BasicFrameTemplateWithInset`, `FauxScrollFrameTemplate` (still used by Blizzard's reputation panel), `SearchBoxTemplate`, `WowStyle1DropdownTemplate` (fallback button if missing), `InputBoxTemplate`, atlas `auctionhouse-ui-sortarrow`.
- User style: concise answers, no em dashes.

## Defensive coding (round 5 bug hunt)

- Saved data can come from any older version: never index `CraftRankDB` pieces without a type check (`ns.CharDB()` repairs its own shape, `ns.PooledRecipes` skips unusable recipes, `ns.VendorDB.Get` ignores entries without a price). Divisors (yield, stack size, cost) must be above 0; sort comparators must never see NaN (`ns.SortRows` turns NaN into nil); `string.format("%s", nil)` errors in Lua 5.1, so default labels and names.
- The test run loads the addon with a 0.4.1-shaped and an empty `CraftRankDB` and runs every slash command, event and script once (`RUN_EVERYTHING` in `tests/test_mock.py`). Keep it green when adding a command or a button.
- `ns.VendorKey(w)` identifies a vendor stop (shopping list merge, Pin route); `ns.UnitNpcID(unit)` reads an NPC id from a GUID.

## Testing

- `python3 tests/bench_mock.py` times Rank, RankFlips, RefreshUI, search, tooltip, events and a profession scan on a generated data set (6 characters x 400 recipes, 3000 priced items, 2300 vendor items). Lupa timings are rough; keep each frame of work under about 30 ms. `tests/mockenv.py` is the shared loader.
- `python3 tests/test_mock.py` (needs `pip install lupa`) runs the real addon code against mocked WoW APIs (`tests/wow_mock.lua`, a frame tree the tests walk and click): recipe scan, ranking with sub-crafts, seen counts, vendor flips, shopping list and its groups, sorting, scrolling, filters, onboarding, alts, item tooltips, cooldowns, options page, Escape order, error net, performance behaviour, price age, risky marker, Mats in bags, UI render path. Extend the mocks and add asserts for every new feature.
- `python3 tools/check_api.py <wow-ui-source>/Interface [--strict] [--verbose]` lists every `C_X.Func` and plain global function call the addon makes and whether it is confirmed: `docs` (generated API docs), `used` or `defined` (Blizzard's own Lua), `guarded` (unconfirmed but tested with `if X then` before use) or `MISSING`. Run it after adding any Blizzard call and fix MISSING entries. Templates, atlases, the `Settings` and `TooltipDataProcessor` tables and methods on frames are not covered: grep the Forever source for those by hand.
- In game: `/crank selftest` runs PASS/FAIL checks; `/crank debug` shows client version, API availability, price source and data counts.

## Vendor data

- Base prices and spawn positions: cMaNGOS classic-db (GPL v3), dump `Full_DB/ClassicDB_1_12_1_z*.sql.gz`.
- Forever changes, new items, seen positions: TylesserData (MIT), https://github.com/Tylesser/TylesserData.
- Rebuild: `python3 tools/make_vendor_data.py <ClassicDB.sql.gz> <TylesserData folder> Data/Vendors.lua`.
- Findings so far: classic base prices match Forever except ~24 items (throwing weapons, mining pick, skinning knife); observed prices 10% or 19% lower are reputation discounts, normalized back to base. Classic spawn positions match Forever sightings (median error under 1% of map).

## Ideas not done yet

- Best use: also count owned materials that are partly enough (you own 2 of 4 needed), and show the craft count that your stack allows.
- Pin route: a walking order that accounts for the vendor map positions between stops (now nearest-first per group, one pin at a time).

- Cooldown length is only the longest remaining time seen (the API gives no total). A known-length table per recipe would let the list say "used, ready in N" after a craft without reopening the window.
- Shopping list: reagent quality tiers owned vs cheapest, a single multi-item AH search if the Forever AH ever supports it (the browse query has no exact-match flag; searching by name matches substrings).
- Verify in game with `/crank selftest`: the Search flow (`SetSearchText` returns false off the Buy tab), world positions in cities.
- Use Auctioneer's price spread or stat modules to flag unstable prices, not just the seen count and the risky marker.
- Auctionator seen count if its API ever exposes one.
- Factor AH sell-through (volume) into the ranking and add a "Daily" column: needs an Auctioneer call that returns sales per day (not found in anything verifiable; check with `/crank debug` in game).
- Read Auctioneer's own last scan time if it turns out to expose one (the fingerprint in `ns.Prices.Stamp` is the fallback).
