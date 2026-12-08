# CraftRank

Ranks every craft your character knows by profit, using Auctioneer prices,
and finds vendor items that sell for more on the auction house.
For each reagent it picks the cheapest source: auction house, vendor, or crafting it yourself (sub-crafts, up to 4 levels deep).

## Install

Copy the `CraftRank` folder into `World of Warcraft\_forever_\Interface\AddOns\`.

## Use

1. Scan the auction house with Auctioneer.
2. Open each of your profession windows once. CraftRank reads the recipes automatically.
3. Click the CraftRank button on the minimap (gold coin), pick CraftRank in the minimap's addon menu, or type `/crank`. The "Show" button switches between Crafts and Vendor flips.

If the list is empty, the window shows a checklist (price addon found, AH prices available, recipes stored) with what is done and what to do next.
Vendor data is bundled, so flips and vendor material costs work without visiting anyone.
When you open a vendor that sells something worth flipping, a short note appears in chat.

In the window:

- Click a column header to sort by it, click again to reverse (A to Z first for text, high to low first for numbers). The choice is remembered.
- The search box filters by item name, the profession dropdown (Crafts) by profession.
- Hover a row to see the full material tree with the source and cost of each part. Shift-click links the item.
- **Right-click a craft** to open the shopping list (see below).
- The scroll bar or the mouse wheel moves through long lists.

## Item tooltips

Hover any item (bags, AH, merchants, chat links) and CraftRank adds up to four lines: what it costs to craft and what it sells for after the AH cut (naming the alt who can craft it), the nearest vendor and price, and the profit if it is a vendor flip. Turn it off in the options or with `/crank tooltip`. The numbers are cached for two minutes, and dropped when you scan a profession, visit a vendor or change a setting.

## Alts

With "Use alts' recipes" (on by default) the ranking and the sub-crafts also use the recipes of every other character on the same realm that has opened its professions with CraftRank installed. The Profession column then shows e.g. "Tailoring (Alt)", and the tooltips and shopping list say who crafts it. `/crank chars` lists the stored characters, `/crank forget <name>` drops one.

## Cooldown crafts

Crafts with a cooldown (transmutes, Mooncloth, ...) get a clock in the list. The tooltip says "ready" or "ready in 3h 20m". The game only reports a cooldown while it is running, so a cooldown craft is recognised once you have seen it on cooldown (or by its English name, for the common ones; those are shown as cooldown crafts without a ready time). At login, one chat line names the best cooldown craft of the logged-in character that is ready and profitable (`/crank cooldown` turns it off). The ranking value is unchanged: profit per craft.

## Options

Esc > Options > AddOns > CraftRank, or `/crank options`: minimap button, vendor chat note, login cooldown note, tooltip lines, alts, hide rarely seen with its count, sub-craft depth. The checkboxes in the main window stay in sync. The window remembers its position.

## Shopping list

Right-click a craft row. A panel opens next to the window:

- Set the number of crafts (type it or use + and -).
- It lists the base materials to buy, using the same cheapest-source plan as the ranking (sub-crafts are expanded into their materials and rounded up to whole batches).
- Per material: needed, already owned (bags and bank, the bank only counts what the game has cached from your last visit), still to buy, where to buy (AH or the vendor's name) and the cost.
- Totals: what is still to buy, all materials at market price, what the crafts sell for after the AH cut, and the expected profit (owned materials are not treated as free).
- The quantity is remembered per recipe. Escape closes the list first, the window on the next press.
- Click a vendor line to put a map pin on that vendor (click again for the next vendor). Shift-click links the item.
- "Print to chat" writes the list to your chat window.

## How reliable is the price?

Auctioneer's market value says little about items it rarely saw. The Seen column shows how many times the price source saw the item (a dash means the source gives no count, for example Auctionator). The count is the second value returned by `AucAdvanced.API.GetMarketValue`; this is assumed, so run `/crank debug` in game, which prints the raw values for one item, and check that #2 looks like a sighting count. Counts under the limit are orange. Tick "Hide rarely seen" to hide them (items with an unknown count are never hidden). The default limit is 5, change it with `/crank minseen <n>`.

## Commands

- `/crank` toggle the window
- `/crank top 10` print the top 10 crafts to chat
- `/crank flips 10` print the top 10 vendor flips to chat
- `/crank pin 3` map pin on the vendor of flip 3 from that list
- `/crank minimap` show or hide the minimap button (drag it to move it)
- `/crank options` open the options page
- `/crank chars` list stored characters with their recipe counts, `/crank forget <name>` drops one
- `/crank tooltip` and `/crank cooldown` turn the item tooltip lines and the login cooldown note on or off
- `/crank minseen 10` what counts as rarely seen (fewer sightings than this)
- `/crank announce` turn the vendor chat note on or off
- `/crank debug` check client version, APIs, price source and the raw Auctioneer values
- `/crank reset` forget this character's recipes

## How profit is calculated

- Cost: sum of reagents, each at its cheapest source (AH market value, vendor price, or own craft cost).
- Sale: AH market value minus 5% AH cut, times the average yield. If a vendor pays more, the vendor price is used (marked `V`).
- Optional and finishing reagents are ignored. Recipes with no output item (enchants) are skipped.

## Vendor flips

- Profit: AH market value minus 5% AH cut, minus the vendor price.
- The tooltip lists who sells the item with zone and coordinates: your faction first, then vendors in your zone, then on your continent.
- Click a flip to put a map pin on the vendor, with the on-screen marker and distance (like a city guard's directions). Click again for the next vendor. If TomTom is installed, it gets a waypoint too.
- Vendor positions come from TylesserData (where Forever players saw them) or, if not seen yet, from the classic spawn position.
- Items with limited stock are marked `(L)`. Bound items are skipped.
- Auctioneer's market value says nothing about how fast an item sells (the Seen column helps), so check the AH before buying a lot.

## Vendor data

Three layers, most trusted first:

1. **Your own visits.** Exact prices, including your reputation discount.
2. **TylesserData** (optional, install it from CurseForge). WoW Forever vendor data collected by players, updated weekly. CraftRank loads it automatically if it is installed.
3. **Bundled snapshot** in `Data/Vendors.lua`: base prices from the classic database, with Forever changes and Forever-only items from TylesserData as of the build date.

Prices from layers 2 and 3 are base prices. With reputation you pay 5 to 20% less, so the real profit is a bit higher.

To refresh the snapshot, run `tools/make_vendor_data.py` with the cMaNGOS classic-db dump and a TylesserData folder (see the script header).

## Credits and licenses

- Vendor base data: [cMaNGOS classic-db](https://github.com/cmangos/classic-db), GPL v3 (`licenses/classic-db-LICENSE.md`).
  If you publish CraftRank with the bundled data, publish it under GPL v3 too.
- Forever vendor data: [TylesserData](https://tylesser.com/tylesserdata/), MIT (`licenses/TylesserData-LICENSE.txt`).
