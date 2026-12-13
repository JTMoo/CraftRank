# Changelog

One section per version, newest first. The section of the version in `CraftRank.toc` is the body of that version's GitHub release (`tools/release_notes.py`). Add a line here with every change that alters behaviour; when the version is bumped, rename `Unreleased` to the new version and date.

## 0.26.3 (2026-12-13)

- Fixed the "blocked from an action only available to the Blizzard UI" error after a search from CraftRank. Put in AH search box, a shopping list line and Next item now only put the item's name in the auction house search box: press Search (or Enter) there yourself. The shopping list button "Search next" is now "Next item".
- The guided tour no longer uses Escape: while it runs, Escape opens the game menu as usual and the tour goes on. Skip tour ends it.
- Auto-scan is off by default: the auction house is no longer scanned by itself when it opens. Updating turns it off once for everyone who had it on; tick **Auto-scan when the AH opens** on the CraftRank tab (or `/crank autoscan on`) to have it back, and that choice is kept.

## 0.26.2 (2026-12-12)

- Faster ranking, with no change in what is shown: craft costs are built without throwaway tables and the vendors are priced once per ranking (bench medians: Rank with market data 189 to 66 ms, RefreshUI after a scan 248 to 87 ms), and the recipe pool allocates less (search box keystrokes 35 to 28 ms).

## 0.26.1 (2026-12-12)

- **CraftRank has its own logo**: an anvil with rising gold bars, in the addon list and on the minimap button (was a plain coin).

## 0.26.0 (2026-12-12)

- **Exact skill colours for nearly every craft.** Yellow, green and gray now come from the game's own data table (SkillLineAbility of the WoW Forever client, via wago.tools): 2,431 of 2,437 bundled crafts, Alchemy included, instead of estimates. The table agrees with every edge players proved. Green is halfway between yellow and gray rounded down, and crafts that go from orange straight to gray (Smelt Steel) are shown that way.
- Fixed: **recipes turned green (and yellow, gray) earlier in game than the Leveling tab said.** The player data CraftRank bundles records the lowest skill each colour was seen at, which only says the colour started at or before it; CraftRank read it as the exact edge (one cooking recipe seen only at 300 was "gray from 300"). On top, the estimate for crafts without data was about 11 skill points late on green. Now every edge is estimated from the learn skill with the shape Forever's crafts really have (measured on the edges players proved), kept inside the range player sightings allow, and green moves about 15 points earlier for a typical craft.
- The Leveling tab now **learns the colours from your own profession windows**: every colour the client shows you is remembered for the account, so while you level with the window open the edges of your crafts become exact, on every character. Where the bundled data disagrees, what you saw wins.
- **Exact gray from the game.** Opening a profession window now reads the skill at which every listed recipe turns gray straight from the client (learned or not), checked against the colour the client shows before it is used. `/crank selftest` reports whether those values agree with the colours in your window. Yellow and green are worked out from the colours you see: green is always halfway between yellow and gray, so each sighting narrows both.
- The colour data moved to its own file, `Data/SkillColors.lua` (built by `tools/make_skill_data.py`).

## 0.25.1 (2026-12-11)

- **Leveling map, less text.** A recipe's second line is only its cost per craft (a grey name still means not learned; the recipe price is in the tooltip). The hint line under the legend is gone (every bar tooltip ends with its clicks). Route steps drop "your pick" (the range turns blue instead, like the outline) and "nearest trainer". The bar tooltip no longer lists the reagents (the shopping list does) nor a Shift-click line that does the same as a click. The status line drops "N crafts give skill-ups", and "N with estimated colours" shows only in the List view, where the ~ marks are.
- Fixed: "learn first" (and the recipe in a leg's shopping list) came back on every later step of the same recipe, e.g. after a Train step.
- Fixed: legs below your current skill counted as picks for ever, so **My route** and **Back to suggested** stayed on for a route identical to the suggestion. Passed legs are dropped (a leg across your skill starts at it).
- Fixed: a selected route step stayed marked after the route changed (new target, profession or picks), highlighting an unrelated step. Clicking a step now also scrolls its recipe's lane into view, and switching profession starts the lanes at the top.
- Fixed: with no map to draw, the **List** toggle read "Route map" and flipped the setting on every click with nothing changing. It now follows the setting and is off, with the reason in its tooltip, when there is no map.

## 0.25.0 (2026-12-11)

- **Leveling is a route map now.** One lane per recipe with a bar over the skill range it is worth using, coloured orange, yellow or green by the skill-up chance; the suggested route is outlined in gold, your picks in blue, a dashed connector marks every switch of recipe, stage bands carry up to three tags (cheap, fast, profit), a line at every training cap says "Train <rank>", and the route is listed as numbered steps on the right with its totals. Hover a bar to see what using it from that skill covers and how it compares with the route; click it to use the recipe from there (Shift-click: to the next training cap); right-click for Remove this leg, Shopping list for this leg, Never use and the recipe's source. **Suggested / My route** switch what is shown (My route stays off, with a tooltip, until you have clicked a bar once); under the totals My route says "vs suggested: +2g 10s, 5 crafts more, 1 more recipe to learn"; The shown view's button is framed in gold; **Back to suggested** forgets your picks. Adjacent steps of the same recipe are one step in the list, Print to chat and a leg's shopping list. The **List** toggle brings back the old sortable table with its plan.
- The suggested route is worked out over all skill points at once (dynamic programming), not point by point: a point costs the expected crafts times the materials of one craft (scarce reagents count more), a switch of recipe and the price of a recipe you have not learned are paid once, so a cheap recipe is only used where it pays for itself. Your legs are kept and the gaps between them filled by the same search, so My route always reaches the target. The default goal is the least gold spent on materials; **Cheapest gold-wise** (Settings) now also counts what the crafts sell for. Min listed still orders the table but no longer shapes the route. Faction, never-use, Learned recipes only, Budget, pricey and scarce rules are unchanged, and the Cured Rugged Hide case (a 50g craft chosen for being orange) is still avoided.
- The 0.23.0 alternatives menu on plan steps is gone: pick a recipe on the map instead. Plans saved by 0.23.0 are migrated (chosen ranges become legs, never-use stays). `/crank level reset` forgets legs and exclusions. The shopping list and Print to chat follow the route shown, including your picks.
- Tour text for Leveling updated. New file `LevelRoute.lua` (loaded after `LevelUI.lua`).

## 0.24.0 (2026-12-10)

- **Calmer first screen, part 2.** A new install lists only the recipes of **your own professions** (Include unlearned stays on for them: what you could learn next, with its price). **Unlearned: all professions** is off by default and is now a checkbox in the Settings panel. Existing profiles are not touched: they keep what they have (both choices on for anyone who never changed them).
- Before any price source exists (no scan yet, no price addon) the **Crafts tab shows the next steps** (scan the auction house or use a price addon, open your profession windows) instead of a list of losing crafts. The grey line **Show crafts anyway** lists them regardless until you change tab or close the window. The list appears by itself after the first scan. The tour's crafts step says so and the shopping list step is skipped.
- The **Refresh button is gone** (the window updates by itself). `/crank refresh` reads prices and recipes again by hand. Texts that said "press Refresh" no longer do.
- The status line lost "last scan <profession>: N recipes" (Crafts) and "N without skill data" (Leveling). `/crank debug` prints both.
- Fixed: the **guided tour** ended at once or never ran when another window was open or opened (character sheet, the game menu, the options page, a vendor, Alt+Z). Cause: the tour's callout was on Escape's close list (`UISpecialFrames`), and the client closes every frame on that list whenever a "center" or "full" panel opens (`ShowUIPanel`/`CloseAllWindows`: Settings, game menu, help, add-on list), on entering the world, on losing control and after Alt+Z. The hide ended the tour and marked it seen, so it never came back. Now nothing of CraftRank's is on that list while the tour runs; Escape is taken through the game menu's own Escape handler (it ends only the tour), the tour is raised above other windows when it starts, and a window hidden by a parent only pauses it. Closing the CraftRank window mid-tour no longer counts as seen: it is offered again, up to three automatic starts.
- Tour cut from 11 to 8 steps with shorter texts, matching the current UI: Welcome, Prices, The crafts list, Listed and Min listed, Shopping list, More tabs (Vendor flips, Leveling, Cooldowns), Settings, That is it.
- **Settings button** (title bar, next to **?**; `/crank settings`): a panel beside the window with the filters and options that used to crowd the pages: Only profitable, Hide rarely seen, Use sub-crafts, Include unlearned, Use alts' recipes, Mats in bags, My continent only, Min profit and Min listed (flips), Learned recipes only, Cheapest gold-wise and Budget (Leveling), plus **More options** for the options page. Both places show the same settings. The tab pages keep search, profession, Min listed (Crafts) and the Leveling target skill. The panel and the shopping list share one spot.
- Calmer first screen: before the first scan a single "Next: open the auction house..." line says what to do, the "skipped" and "without listing data" parts of the status line wait until there are prices to talk about, and **Reset path** shows only once you chose or excluded a recipe.
- The options page also has Only profitable, Use sub-crafts, Learned recipes only and Cheapest gold-wise.

## 0.23.0 (2026-12-10)

- Leveling: **alternatives for every plan step**. Right-click a step to see the other recipes that cover its skill range (crafts needed, total cost, a short reason they rank lower; hover one for its reagents and where to get them). Click one to use it for that range: the steps after it are planned again from there. The shopping list and Print to chat follow your path.
- Leveling: **Never use** a recipe (plan step menu or row menu; excluded rows sit last and are marked) and **Reset path** to go back to the suggestion. Your choices are saved per character and profession. `/crank level reset`.
- Leveling: **affordability**. A craft whose materials cost over 4x the cheapest option per skill point (and over 1g) is marked pricey and ranked after the others, in the table and in the plan, whatever its colour. The new **Budget** box (`/crank level budget 5g`) sets the most one craft's materials may cost instead. Every plan step and the plan summary show their materials cost.
- Leveling: reagents that only a long-cooldown craft makes (Refined Deeprock Salt from the Salt Shaker, Mooncloth) or that have 1-2 listed count three times their price when crafts are compared, and cap how many crafts of that recipe the plan makes. Fixes **Cured Rugged Hide** being planned for a low-level Leatherworker: it was 100% orange, and the plan ranked fewest crafts per point above price, so a 50g salt per craft still won.
- Fixed: nothing showed for **Alchemy**. The bundled recipes came from TylesserData only, which has no Alchemy. `Data/Recipes.lua` now also holds the 114 classic Alchemy crafts (spell, product, count, reagents, recipe item, learn skill, trainer rows) built from the classic database by the new `tools/classic_crafts.py`; transmutes match the Cooldowns tab. Their skill colours are estimated (the classic database has none) until a scan sees them. Learn skills from the classic database are marked as estimates, because Forever changed many. Also added: Poisons +1, First Aid +1, Cooking +1 craft that Forever players never saw. Enchants stay product-less and unranked; rods, oils and wands rank as items.
- Fixed: nothing showed for **Herbalism**. It makes nothing, so the Leveling tab's profession dropdown now lists **Herbalism** and **Mining ore** (Mining keeps its smelting crafts under its own name): the herbs or ores you can pick at your skill, dearest first, with the skill a node needs, the skill-up chance (orange, yellow, green, gray), AH price and Listed, a plan by skill range, and the three best zones in the tooltip. A click pins the nearest spot, else searches the AH; the menu pins each zone. Data in `Data/Gathering.lua` (28 herbs, 9 ores, from `tools/make_gather_data.py`).
- The Crafts tab filtered to Herbalism says where its herbs are instead of showing an empty table.
- Fixed: CraftRank no longer sends you to a vendor that is not there. Event vendors (Lunar Festival, Hallow's End, Winter Veil, Harvest Festival, Children's Week, Darkmoon Faire) count only while their event is on, and the items an ordinary vendor sells only during an event (the Love is in the Air items) likewise. This covers vendor flips, shopping list stops, Pin route, recipe sources, the cheapest cost of a material (falls back to the AH or an ordinary vendor) and item tooltips. The event is "on" when the client calendar lists it, else by its yearly date, and always when you opened that vendor this session; an event vendor is named with its event, e.g. "Lhara (Darkmoon Faire)". New `Data/Events.lua` (`tools/make_event_data.py`) and `/crank events`, which shows which events are on and why.
- `VendorDB.lua` gained two small helpers (`WorldToMap`, `SortNear`) for the gathering view. Not done yet: Skinning and Fishing gathering views, Alchemy colour thresholds, enchant skill-up planning.

## 0.22.0 (2026-12-10)

- Item tooltip lines no longer start with a "CraftRank" label: just the line itself (e.g. "Craft | cost 1g, profit +45s").
- New **Cooldowns** tab (4th tab, `/crank cooldowns`): the Alchemy transmutes (one shared cooldown), Mooncloth and the Salt Shaker ranked by profit per day, with who can use each, profit per use and when it is ready. Click opens the shopping list for one use; the menu pins the trainer, vendor, quest giver or drop of an unlearned recipe.
- Cooldown timers are saved per character (spell cooldowns and the Salt Shaker item), so alts show the right time left after logout. Cooldown lengths come from the new `Data/Cooldowns.lua` (`tools/make_cooldown_data.py`).
- The login cooldown note also considers the Cooldowns tab; `/crank selftest` checks the cooldown APIs; the market scan tracks the cooldown items; the tour has a Cooldowns step.
- AH tab page trimmed to the essentials: title, Scan auction house, Auto-scan when the AH opens, progress, "Last scan N ago: N items listed", the next auto-scan time and any problem. The intro and footer prose moved into tooltips or went.
- Fixed: the CraftRank tab on the auction house was invisible with Auctionator installed (0.18 to 0.21). Auctionator's tabs hang under a frame of their own, which the placement did not look into, so ours sat in the same slot as Auctionator's first tab and no fallback button was shown. CraftRank now looks through the whole window, builds its tab from Blizzard's own AH tab template under its own frame (nothing is re-parented), and shows the plain button under the tab row whenever the tab cannot be seen (overlap, off screen, no size, transparent, hidden, no template works). The reason is told once in chat and stored in `/crank errors`. `/crank ahtab` and `/crank selftest` print the tab's parent, shown state, alpha, size, level, position and whether `AuctionHouseFrame.Tabs` lists it.
- Every push to `main` now publishes a GitHub release (tests, both zips, verified contents, notes from this file). Replaces the manual beta workflow.
- `tools/build_release.py --verify` checks the zips (toc version, every file listed in the toc present, no developer files, installers only in the beta zip, executable `.command`).
- The UI audit and preview tool stop with a clear message when Pillow or the DejaVu fonts are missing.
- README cut to one screen; the long guide moved to `docs/` (usage, click map, market numbers, data).

## 0.21.0 (2026-12-10)

- Leveling tab decluttered: the Mats, Recipe and Crafts/pt columns and the intro text are gone, the Craft column gets the width, unlearned recipes have a greyed icon, clickable plan lines look clickable.
- Shopping list and Print to chat show only what to buy, how many, where, the cost and the profit. Every line's tooltip names its click (search on the AH, pin vendor, pin trainer, quest giver or drop mob). With the AH closed it says "Open the AH to search".
- One-double-click beta installers for Windows and macOS (`installer/`) and a release build (`tools/build_release.py`): `CraftRank-<version>-beta.zip` for testers, `CraftRank-<version>.zip` for the addon alone.
- Recipe drop sources: where recipes drop (`Data/Drops.lua`, from the cMaNGOS loot tables). Named drops list the best mobs of your faction with their chance, world drops show the mob level range. Shown in craft and Leveling tooltips, Learn first, recipe item tooltips and the row menu (Pin drop, Wowhead link).

## 0.20.0 (2026-12-10)

- Faction awareness: vendors, trainers and quest givers of the other faction are never listed, pinned or routed to. Recipes only the other faction teaches are left out of Crafts and ranked last in Leveling ("Alliance only" / "Horde only").
- Leveling plans past the profession cap up to 300 and inserts training steps (Journeyman, Expert, Artisan) with the cost, skill and level needed and the nearest trainer, book seller or quest giver; click a step to pin the NPC. Quest recipes show and pin their quest.
- The CraftRank AH tab is placed next to the right-most tab, behind other addons' tabs (Auctionator), with a plain button as the fallback. `/crank ahtab` prints the measured layout.

## 0.19.0 (2026-12-10)

- Scan automatically when the auction house opens (on by default, at most every 15 minutes; `/crank autoscan on|off|<minutes>`, checkbox on the AH tab and the options page). The tab says why a scan did or did not run.
- Sell-through estimate from auction fingerprints and time-left bands: "Sells: ~4/day, 62% sell-through" in row and item tooltips. Info only, it does not change the ranking.

## 0.18.0 (2026-12-09)

- Guided tour: a step-by-step overlay over the real window (prices, crafts list, Listed and Min listed, filters, rows, shopping list, tabs, options). Starts once on first use, replay with the **?** button or `/crank tour`.

## 0.17.1 (2026-12-09)

- Fix: professions are now found on WoW Forever (skill lines, the professions book and the open profession window are combined, never matched by name).
- `/crank professions` shows what the client reports; the Leveling tab explains when an alt's professions have not been read yet.

## 0.17.0 (2026-12-09)

- New Leveling tab (`/crank level [skill]`): pick a profession and a target skill, get a plan with skill-up chances, crafts per skill point, net gold and a shopping list. Ranks by fewest crafts per point (orange, yellow, green), then profit; "Cheapest gold-wise" ranks by gold per point instead.
- Skill thresholds (yellow, green, gray) for 437 bundled crafts from TylesserData, estimated for the rest.

## 0.16.0 (2026-12-09)

- Every click does something visible and every control explains itself: craft rows select and open the shopping list, right-click opens a menu (shopping list, search the AH, link, hide this item), cells, headers, status line parts and checklist steps respond, disabled buttons say why.
- `/crank unhide` and an Unhide all button for hidden items. Click map added to the docs. `tools/audit_ui.py` checks the mouse handling in the test run.

## 0.15.0 (2026-12-09)

- CraftRank scans the auction house itself (CraftRank tab at the AH, `/crank scanmarket`) and uses the scan as a price source ("CraftRank scan"); `/crank source scan|addon` picks which source comes first.
- An item missing from a scan counts as 0 listed instead of "?".

## 0.14.0 (2026-12-09)

- Vendor flips are their own tab with their own columns, sorting and filters (My continent only, Min profit, Min listed).
- Common vendor items (thread, flux, water) are named by kind of vendor ("Trade Supplies vendor") instead of one vendor; shopping lists group them into `Any <kind> vendor`.
- `tools/render_preview.py`: HTML and PNG previews of the UI for developers.

## 0.13.0 (2026-12-09)

- Min listed filter and a Listed column replace Gold/day and Hide low volume (`/crank minlisted <n>`, default 100).
- All professions and all recipes are listed by default.
- Shorter item tooltips (two CraftRank lines at most, Shift shows all), a redesigned shopping list panel and a five-line chat print.
- The installed version shows in the window title, options, minimap tooltip and `/crank version`.

## 0.12.0 (2026-12-09)

- Market volume: a scan of the whole auction house (`/crank scanmarket`) records how many of each item are listed and estimates sales per day; your own sold and expired auction mails give a sell-through.
