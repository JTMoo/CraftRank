# Data and credits

## Common vendor items

Thread, flux, water and other goods that many vendors sell are not worth naming one vendor for. An item counts as **common** when it has unlimited stock and at least 8 vendors sell it (the data has a clear gap: items sold by 4 to 7 vendors are rare, so 8 keeps the group small and specific). CraftRank then shows the kind of vendor instead, the most frequent title among its sellers (ties go to the kind with more sellers on your continent): "Trade Supplies vendor (nearest: ~200 yd)", or "Trade Supplies vendor" when your position is unknown, or "any of 23 vendors" when no seller has a title. This holds everywhere a vendor is named for a common item: item tooltip, flip tooltip and Vendor column, shopping list, Print to chat and Pin route. The nearest vendor's name only appears in the click hint ("Click: pin the nearest (Name), again: next"). Limited or rare items keep the vendor's name.

In a shopping list, common items never force a stop of their own. A common item joins a planned stop whose vendor also sells it. The others are grouped as "Any Trade Supplies vendor" (or "Any vendor"), pinned at the nearest seller (your faction first, then distance); Pin route treats that group as one stop, and visiting any seller of the items ticks it off.

## Vendor data

Three layers, most trusted first:

1. **Your own visits.** Exact prices, including your reputation discount.
2. **TylesserData** (optional, install it from CurseForge). WoW Forever vendor data collected by players, updated weekly. CraftRank loads it automatically if it is installed.
3. **Bundled snapshot** in `Data/Vendors.lua`: base prices from the classic database, with Forever changes and Forever-only items from TylesserData as of the build date.

Prices from layers 2 and 3 are base prices. With reputation you pay 5 to 20% less, so the real profit is a bit higher.

`Data/Drops.lua` holds where the recipe items drop (459 of the 938 bundled recipe items); rebuild it with `tools/make_drop_data.py <ClassicDB.sql.gz> <TylesserData folder> Data/Recipes.lua Data/Drops.lua` after `make_recipe_data.py`. `Data/Training.lua` holds the profession ranks (what raises the cap to 150, 225, 300: trainer, book or quest, with skill, level, cost and NPCs), the quests that teach recipes and the classic trainers of crafts; rebuild it with `tools/make_training_data.py` after `make_vendor_data.py` and `make_vendor_kinds.py` (they share `tools/factions.py`, which works out the faction of every NPC). `Data/VendorKinds.lua` holds the vendor titles (cMaNGOS `SubName`, TylesserData titles) and the common items with their sellers; rebuild it with `tools/make_vendor_kinds.py`. To refresh the snapshot, run `tools/make_vendor_data.py` with the cMaNGOS classic-db dump and a TylesserData folder (see the script header). `tools/make_recipe_data.py` does the same for `Data/Recipes.lua` (recipe items, trainer costs, the learn skill and the skill thresholds yellow, green and gray that the Leveling tab uses).

`Data/Events.lua` (0.22.1) marks the NPCs that only exist during a game event and the vendor items that only appear during one, so CraftRank never names a vendor that is not there. From classic-db: `game_event_creature` (an NPC is event-only when every one of its spawns belongs to an event), `game_event` and `game_event_time` (name, holiday id, one start date, occurrence and length), and the `npc_vendor` rows whose condition is "event N active". Only NPCs that the other Data files can name are written (vendors, trainers, quest givers, mobs): 25 NPCs (23 of them vendors, for Winter Veil, Children's Week, the Darkmoon Faire in Elwynn and Mulgore, Harvest Festival, Hallow's End, Lunar Festival and two Elemental Invasion mobs) and 135 vendor and item pairs (3 Love is in the Air items at 45 vendors). Events that only follow another one are replaced by it. TylesserData has no event field. `start` is written only for yearly events with a date in classic-db (the dates are 2020 classic ones, taken as UTC, and may differ on Forever); the Darkmoon Faire (60 day cycle in classic-db), the Lunar Festival (no date) and scripted events have none and count as on only through the calendar or a visit. Rebuild it last: `python3 make_event_data.py <ClassicDB.sql.gz> ../Data ../Data/Events.lua` (run from `tools/`, after Vendors, VendorKinds, Training and Drops). Not covered: event game objects and chests, reputation or quest conditions on vendor items (they do not make the vendor absent), and quest chains that only open during an event.

`Data/Cooldowns.lua` holds the profit-making profession cooldowns for the Cooldowns tab: every trade spell that creates an item and has a cooldown of at least 20 hours (the 13 Alchemy transmutes in one shared group, Mooncloth 4 days) plus the Leatherworking Salt Shaker, an item whose use spell makes Refined Deeprock Salt (3 days). Per entry: group, profession, skill, length, tool item, output, inputs, recipe item. Rebuild it with `python3 tools/make_cooldown_data.py <ClassicDB.sql.gz> Data/Cooldowns.lua` (classic-db only). Left out on purpose: Transmute: Elemental Fire (10 minutes), the seasonal SnowMaster 9000 and the Refined Scale of Onyxia (2 hours, no recipe). Lengths are classic values; check them on Forever in game.

## Recipes and gathering coverage (0.22.1)

`Data/Recipes.lua` holds 2437 crafts. TylesserData is the base (WoW Forever recipes), and `tools/classic_crafts.py` adds the classic crafts it never saw from the classic database: Alchemy (114 crafts, 78 with a recipe item, 33 with a trainer, learn skill exact for 78 and estimated for 34), plus one each for Poisons, First Aid and Cooking. Crafts per profession: Alchemy 114, Blacksmithing 506, Cooking 133, Enchanting 262 (180 are enchants without an item), Engineering 275, First Aid 33, Leatherworking 593, Mining 18, Poisons 27, Tailoring 470, Skinning 3, Fishing 3. Skill colour thresholds are not in the classic database, so crafts without Tylesser colours use the estimate (yellow at learn skill + 30, green + 45, gray + 60). Rebuild order: `make_recipe_data.py`, `make_training_data.py`, `make_drop_data.py`.

`Data/Gathering.lua` (`tools/make_gather_data.py <ClassicDB.sql.gz> Data/Gathering.lua`) holds 28 herbs and 9 ores: the skill each node needs (a documented table, checked against the lock IDs in the database) and where the nodes spawn as at most 8 hotspots per node. Zones are worked out in game from the hotspots.

## Development: UI preview

`python3 tools/render_preview.py` renders the main window, shopping list, tooltips, options and chat output from sample data into `previews/<branch>/` (HTML plus PNG, needs Python with Pillow and lupa, and Node with Playwright). It is an approximation for spotting layout problems such as clipped or overlapping text: there is no Blizzard art and the font is a stand-in, so real widths differ a little. Check the game for the final look.

## Credits and licenses

- Vendor, recipe item and drop data (loot tables, spawn positions): [cMaNGOS classic-db](https://github.com/cmangos/classic-db), GPL v3 (`licenses/classic-db-LICENSE.md`).
  If you publish CraftRank with the bundled data, publish it under GPL v3 too.
- Forever vendor data, craft spell IDs, trainer costs, factions and dungeon entrances: [TylesserData](https://tylesser.com/tylesserdata/), MIT (`licenses/TylesserData-LICENSE.txt`).
