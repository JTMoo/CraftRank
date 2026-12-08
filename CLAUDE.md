# CraftRank: notes for Claude Code

WoW Forever addon (client 1.60.1, `## Interface: 16001`). Ranks crafts (with sub-crafts) and vendor flips by profit using Auctioneer prices, and pins vendors on the map.

## Files

- `Core.lua` saved variables (`CraftRankDB`), defaults, slash commands (`/crank`, `/craftrank`)
- `Data/Vendors.lua` generated vendor snapshot. Don't edit by hand: run `tools/make_vendor_data.py`
- `VendorDB.lua` vendor lookup in layers: own visits > TylesserData (optional LoD addon, loaded via `C_AddOns.LoadAddOn`) > bundled snapshot. Vendor locations, map pins (`C_Map.SetUserWaypoint` + `C_SuperTrack`), TomTom if present
- `Prices.lua` AH price sources (AucAdvanced API, Auctioneer:Statistics, Auctionator fallback), merchant scanning
- `Recipes.lua` reads recipes from the profession window (`C_TradeSkillUI.GetRecipeSchematic`), debounced
- `Calc.lua` cost resolution (cheapest of AH / vendor / own craft, recursive, memoized, cycle-safe), `ns.Rank`, `ns.RankFlips`
- `UI.lua` main window, tooltips, click to pin
- `Minimap.lua` minimap button (draggable, `/crank minimap` hides it) and the client's addon menu entry (`AddonCompartmentFunc` in the .toc)

## Rules

- Forever runs the modern client API. Verify every Blizzard API against the Forever UI source: https://github.com/Gethe/wow-ui-source branch `forever` (see `Interface/AddOns/Blizzard_APIDocumentationGenerated`).
- Addons can't force a reload and are restricted in combat: keep it informational, no automation.
- Wrap optional/third-party calls in `pcall` so one failure never blocks scanning or ranking.
- User style: concise answers, no em dashes.

## Testing

- `python3 tests/test_mock.py` (needs `pip install lupa`) runs the real addon code against mocked WoW APIs: recipe scan, ranking with sub-crafts, vendor flips, UI render path.
- In game: `/crank debug` shows client version, API availability, price source and data counts.

## Vendor data

- Base prices and spawn positions: cMaNGOS classic-db (GPL v3), dump `Full_DB/ClassicDB_1_12_1_z*.sql.gz`.
- Forever changes, new items, seen positions: TylesserData (MIT), https://github.com/Tylesser/TylesserData.
- Rebuild: `python3 tools/make_vendor_data.py <ClassicDB.sql.gz> <TylesserData folder> Data/Vendors.lua`.
- Findings so far: classic base prices match Forever except ~24 items (throwing weapons, mining pick, skinning knife); observed prices 10% or 19% lower are reputation discounts, normalized back to base. Classic spawn positions match Forever sightings (median error under 1% of map).

## Ideas not done yet

- Pool recipes of alts on the same realm for sub-crafts.
- Factor AH sell-through (volume) into the ranking.
