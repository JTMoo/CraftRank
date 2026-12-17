# CraftRank usage

The full guide. Short version: [README](../README.md). Every click: [CLICKMAP.md](CLICKMAP.md). How the market numbers are worked out: [MARKET.md](MARKET.md). Data sources and rebuilding: [DATA.md](DATA.md).

## Quick start

1. Copy the `CraftRank` folder into `World of Warcraft\_forever_\Interface\AddOns\`. Open the auction house, click the **CraftRank** tab next to Auctions and press **Scan auction house** (tick **Auto-scan when the AH opens** on that tab to have it scan by itself). (Auctioneer or Auctionator are optional.)
2. Open each of your profession windows once (CraftRank reads the recipes).
3. Type `/crank` (or click the minimap button). Click a craft for its shopping list, right-click it for more.

The first time you open the window a short **guided tour** starts: a gold box with a glow marks the real element, an arrow and a callout explain it ("Step N of 8", Back, Next, Skip tour). It covers prices and the scan, the crafts list, **Listed and Min listed** (few listed usually means few buyers, so such items may not sell: that is why Min listed hides crafts below a number, default 500), the shopping list, the other three tabs, the **Settings** button and where the minimap button and the commands are. The Prices step shows live whether prices were found. Steps whose target is missing become text at the window (auction house closed) or are skipped (no crafts yet to open a shopping list for). The tour starts on top of everything and keeps going when you open another window (the character sheet, bags, a vendor, the game menu) or the options page: nothing the game does to close panels ends it, only **Skip tour**, **Done** or closing the CraftRank window. Escape does not end it: while the tour runs, Escape opens the game menu as usual and the tour goes on. Once the tour is over, Escape closes the window as usual. If you close the window in the middle, the tour is not counted as seen and is offered again the next time (at most three times); finishing or skipping it counts as seen (saved in `CraftRankDB`). Replay it any time with the **?** button in the window's title bar or `/crank tour`. If you used CraftRank before the tour existed you get one chat line about it, and the tour does not start by itself. Until there is a price source the Crafts tab shows the next steps instead of a list (see below), and the Vendor flips tab one "Next: ..." line (open the auction house, then click the CraftRank tab). The Crafts step of the tour then says that the area fills with crafts once there are prices; the shopping list step is skipped.

## Use

Four tabs below the window switch between **Crafts**, **Vendor flips**, **Leveling** and **Cooldowns**; the selected tab is remembered. If the list is empty, the window shows a checklist (prices found, AH prices available, recipes stored, or vendor data on the flips tab) with what is done and what to do next. **Crafts before any prices** (no scan yet and no price addon) always shows that checklist: every craft would be a loss without prices, so the list waits. The grey line **Show crafts anyway** lists them regardless (until you change tab or close the window). The list appears by itself after the first scan or when a price addon is found; there is no Refresh button (the window follows scans, profession windows and the auction house closing; `/crank refresh` reads prices and recipes again by hand).
Vendor data is bundled, so flips and vendor material costs work without visiting anyone.
When you open a vendor that sells something worth flipping, a short note appears in chat.

In the window:

- Click a column header to sort by it, click again to reverse (A to Z first for text, high to low first for numbers). The choice is remembered.
- The search box filters by item name, the profession dropdown (Crafts) by profession, **Min listed** hides items with few listed; the box edits the setting of the tab you are on (Crafts and Vendor flips each have their own).
- **Settings** (title bar, next to **?**, or `/crank settings`) opens a panel beside the window with every filter and option that used to sit on the pages: **Only profitable**, **Hide rarely seen**, **Use sub-crafts**, **Include unlearned**, **Unlearned: all professions**, **Use alts' recipes**, **Mats in bags**, **My continent only**, **Min profit**, **Learned recipes only**, **Cheapest gold-wise** and **Budget** (Leveling). The tab pages keep only what you use every time: search, profession, Min listed and the target skill. The panel and the options page show the same settings with the same names and tooltips and stay in sync; **More options** in the panel opens the options page. The panel and the shopping list share one spot, so opening one closes the other.
- Hover a row to see the full material tree with the source and cost of each part.
- **Click a craft** to select it and open its shopping list (see below); click it again to close the list. **Right-click** opens a menu (see [the click map](CLICKMAP.md)).
- The scroll bar or the mouse wheel moves through long lists.
- **Mats in bags** (Settings) keeps only crafts you can make once from your bags and bank (sub-crafts and owned intermediates count).
- The status line shows how old the AH prices are ("2 days ago", orange after 2 days). With CraftRank's own prices that is the time of its last scan. Auctioneer does not say when it scanned, so CraftRank compares the prices of up to 300 relevant items whenever the auction house closes and when you log in, and notes the time they changed. Right after install it counts from the first look.
- An orange **?** next to the Seen count marks an AH price over 10 times the vendor sell price with few sightings. Often a single overpriced listing; hover for the note.

## Item tooltips

Hover any item (bags, AH, merchants, chat links) and CraftRank adds **at most two lines** (no "CraftRank" label), gold on the left, white on the right, no blank line and no prose. The two most important that apply are shown, always in this order: **Craft** (or **Craft (Alt)**) with "cost 1g 20s, profit +45s" (red when negative); **Vendor flip** with "buy 50s, profit +1g 10s"; **Teaches <craft>** on recipe items with "+45s/craft, known by Bob" or "not known"; **Best use** for a material you own (the profitable craft that gains the most from it compared with selling it; it uses the last ranking only and is skipped when that is over an hour old); **Listed 240** with "you sold 3/8" (red when under 30% sold), or "~4/day" without own sales; and, only when nothing else applies, **Vendor** with the price and place. Hold **Shift** to see every line that applies. Turn the lines off in the options or with `/crank tooltip`. The numbers are cached for two minutes, and dropped when you scan a profession, visit a vendor or change a setting.

## Recipes you have not learned

A new install lists **your own professions only**: **Include unlearned** (Settings) is on, so recipes you could still learn in your professions are ranked too (with their price and where to learn them, which is what you need while leveling), and **Unlearned: all professions** (Settings) is off. Existing profiles keep what they had: 0.13.0 switched both on once for profiles older than that, and everybody since then keeps their own choice (0.24.0 changes nothing for them). Tick **Unlearned: all professions** to see the crafts of every profession. The profession dropdown lists your characters' professions first ("Tailoring (yours)", "Leatherworking (Bob)"), then the rest. Rows of a profession no character has show the profession name only, with the tooltip "No character has this profession" and no `*`. A recipe you could learn is marked `*` (green: learnable now, red: skill too low). No profession window is needed: about 2300 crafts ship with the addon (`Data/Recipes.lua`: Leatherworking, Blacksmithing, Tailoring, Engineering, Cooking, First Aid and a few more; Enchanting is listed but enchants make no item, so they cannot be priced). CraftRank reads your professions at login (by skill line ID, so it works in every client language) and ranks the bundled recipes of your professions that nobody has learned. With alts on, their professions count too and the profession column says whose it is, e.g. "Tailoring (Bob)".

- **Unlearned: all professions** (off for new installs, on for existing profiles that never changed it; Settings panel, options page, or `/crank unlearned all`; `/crank unlearned mine` limits it to your characters' professions, `/crank unlearned` toggles Include unlearned): also list crafts of professions none of your characters has.
- The star is green when a character of yours already has the skill to learn the craft, red when not. The tooltip says "Needs Tailoring 125, you have 110". About 900 crafts have the exact learn skill from the data, 18 an estimate ("about") and the rest none, so those only show the profession.
- What you know is found with `C_SpellBook.IsSpellKnown` at login, so known crafts rank before you open any window. A window scan, when you have one, wins over the bundled data (real reagents and counts). Alchemy is bundled too (114 crafts from the classic database, see `docs/DATA.md`).
- Names: the bundled names are English. The list and the shopping list use the client's own name of the item the craft makes, when it has it.

- The craft's tooltip in the main list is short: the name (with the yield), the profession and who crafts it, a Cost / Sells / Profit block, the three dearest materials and "+N more", one Listed line, and the grey hint "Click: shopping list. Right-click: menu.". For a recipe you have not learned it also shows where to get the recipe (the same text the profession window shows: vendor, drop, trainer, quest), the recipe cost, and "Pays off after N crafts". The recipe cost is the cheapest of: the recipe item at a vendor (limited stock is flagged), on the auction house (marked when rarely seen) or from a trainer. Drops and quests have no price and are named instead (see Where recipes drop). The cost is never subtracted from the profit in the list.
- The shopping list gets a **Learn first** block (after the vendor stops). An auction house recipe goes into the AH search box like the other AH lines (and Next item starts with it). A vendor recipe joins that vendor's stop, so Pin route covers it. A trainer recipe shows the cost and "(any <profession> trainer)". The summary shows "+ recipe 1g, pays off after N" and Print to chat includes the recipe. If the recipe item is already in your bags the line is checked off.
- Hover a recipe item (Pattern, Plans, Formula, Recipe...) to see "Teaches: <craft>, profit <x> per craft" and whether one of your characters already knows it.

### Where recipes drop (0.21.0)

A recipe that no vendor, trainer or quest teaches often drops. `Data/Drops.lua` says where, from the cMaNGOS classic-db loot tables (creature, chest and container loot with reference loot, item containers, pickpocketing). Of the 660 bundled crafts that have a recipe item, 273 have a vendor, trainer or quest; of the other 387, **338 now have a drop source** (166 name the mobs, 172 are world drops) and 17 only the other faction teaches; **32 still have no known source**. A recipe says "Drop: Mekgineer Thermaplugg (Gnomeregan, 15%)" with the best mobs of your faction (top three, chance in brackets), or "World drop (mob levels 7-20)" when dozens of mobs drop it at a low chance, or Container / Pickpocket / Fishing. It appears in the craft tooltips, the Learn first line (with "(drop)" or "(world drop)"), the Leveling tooltip and on the recipe item itself ("Source"). Click a named drop line to pin the mob's spawn on the map; a dungeon mob is pinned at the dungeon entrance (only about eleven classic dungeons have one in the data, the others show the name without a pin). Mobs of the other faction are never named. When the recipe item is on the AH its price and listings are shown too, and "Not on the AH now" when your last scan did not see it.

The recipe item for each craft comes from `Data/Recipes.lua` (about 880 crafts; the rest of the recipes have no known item) and the trainer costs from what Forever players saw (about 250 crafts). Matching by craft name only works on an English client; the spell-ID matches work everywhere. This works for every bundled craft, with or without Include unlearned. A sub-craft in the tree is always one you know.

## Scanning the auction house (CraftRank tab)

CraftRank needs its own scan. If you used Auctioneer's page-by-page scan, CraftRank does not read it: its Listed column and its own prices come from the scan below.

Open the auction house: a **CraftRank** tab appears after the right-most tab of the window: after Blizzard's tabs (Buy, Sell, Auctions) and, when another auction addon such as Auctionator adds its own tabs, behind those (CraftRank measures where the tabs end, including Auctionator's, which it builds under a frame of its own, and checks again when the window opens and a few seconds later). If the row is full, the tab would run off the screen, or it cannot be seen for any other reason (no size, transparent, hidden), a plain **CraftRank** button under the tab row opens the same page, and a chat line names the reason once (it is also in `/crank errors`). `/crank ahtab` prints what it measured if the tab is ever missing: every tab with its position, then the CraftRank tab or button with its parent, shown or hidden, alpha, size, frame level, position, what it is anchored to and whether `AuctionHouseFrame.Tabs` lists it, and which tab templates the client knows. `/crank selftest` prints the same properties. **A scan can start by itself** about a second after the window opens, if **Auto-scan when the AH opens** is on (it is off by default; see "Scanning when the AH opens" below). The tab is the scan page: a big **Scan auction house** button (CraftRank never buys, bids or posts), the checkbox **Auto-scan when the AH opens** (the same switch as on the options page), a progress bar (entries read out of the total, then "Storing prices"), one status line (a problem such as "No answer from the AH" when there is one, otherwise when the last scan was and how many items were listed, followed, while auto-scan is on, by what the automatic scan did: "Last scan 6 min ago: 3,200 items listed. Next auto-scan in 9 min."), and an **Open CraftRank** button. Any Blizzard tab brings the normal auction house back. The **Scan auction house** button at the bottom of the main window (shown while the AH is open) and `/crank scanmarket` do the same thing as the big button.

### Scanning when the AH opens

With **Auto-scan when the AH opens** on (off by default; tick it on the AH tab or on the options page, or use `/crank autoscan on|off`), CraftRank waits about a second after the auction house opened and then asks for the list, the same chunked read as a click (the Blizzard window stays usable meanwhile). Updating from an earlier version turned it off once for everyone who had it on; a choice made after that stays. It only does so when all of this is true:

- the last scan is older than the minimum gap (default **15 minutes**, `/crank autoscan <minutes>` changes it, 1 to 1440; the game limits how often the full list can be asked for);
- no scan of ours is running;
- no other addon is reading the list: if a list update arrived in the last 15 seconds (Auctioneer asking for it), CraftRank leaves the list alone and reads it passively as before;
- you are not in combat (the check is repeated when combat ends, as long as the window is still open).

When it skips, the AH tab (and the checkbox tooltip) says why. Closing the window within that second cancels it. It never buys, bids or posts.

The game decides how often it hands over the full list. The docs do not say how often, so CraftRank only reports what it sees: a big auction house can take a few minutes to answer, so CraftRank waits up to 5 minutes (after 30 seconds the page says it is still waiting; keep the window open). If the game refuses the request or sends nothing in that time, the page says so ("No answer from the AH after 5 minutes. Try again later."): the game may allow a full scan only once in a while, and another addon's full scan (Auctioneer) counts too. `/crank debug` prints what the last request saw (list events, list size before and after).

**How the tab is attached** (for the curious, and to see why taint is unlikely): the tab is a separate button made from Blizzard's own tab template (`AuctionHouseFrameTabTemplate`) under a small frame of CraftRank's, placed after the last tab in the row, and its page is a plain frame over the window's content. CraftRank does not add anything to Blizzard's `AuctionHouseFrame.Tabs` or its display modes (Auctionator's library for auction house tabs, LibAHTab, works the same way and documents that adding a tab through the window's own tables taints the bags). A Blizzard tab hides our page again through a post-hook (`hooksecurefunc` on `SetDisplayMode`), which runs after Blizzard's own code. If no tab template works, a plain button under the window opens the same page.

## Alts

With "Use alts' recipes" (on by default) the ranking and the sub-crafts also use the recipes of every other character on the same realm that has opened its professions with CraftRank installed. The Profession column then shows e.g. "Tailoring (Alt)", and the tooltips and shopping list say who crafts it. `/crank chars` lists the stored characters, `/crank forget <name>` drops one.

## Cooldown crafts

Crafts with a cooldown (transmutes, Mooncloth, ...) get a clock in the list. The tooltip says "ready" or "ready in 3h 20m". The game only reports a cooldown while it is running, so a cooldown craft is recognised once you have seen it on cooldown (or by its English name, for the common ones; those are shown as cooldown crafts without a ready time). At login, one chat line names the best cooldown craft of the logged-in character that is ready and profitable (`/crank cooldown` turns it off). The ranking value is unchanged: profit per craft.

## Leveling: level a profession and earn gold

The **Leveling** tab (or `/crank level`) is a **route map** from your skill to a target: one lane per recipe with a bar over the skill range it is worth using, and the cheapest route over all of them. The **List** toggle brings back the sortable table of every craft that still raises the skill (see below).

**The map.** Each lane is a recipe; its bar runs from the skill you can use it at (your skill, or the skill you learn it at) to where it turns gray, coloured by the skill-up chance: orange, yellow, green. A recipe that is under 25% chance while a likelier one exists is cut off there. A **gold outline** marks where the suggested route uses a recipe, a **blue** one where your own pick is, a **dashed connector** where the route switches recipe. Thin bands behind the lanes are **stages** (cut where the cheapest recipe changes), with up to three tags: **cheap** (least gold per skill point), **fast** (fewest crafts) and **profit** (best net). A line at every training cap (75, 150, 225) is labelled "Train Expert" and so on. Under each recipe name: what one craft costs in materials (a grey name: not learned yet; its price is in the tooltip). Ten lanes show at once (the recipes of the route first, then the best of the rest, and recipes you set to Never use, greyed and last, so **Use again** stays one right-click away; the arrows or the mouse wheel scroll, **Show all (N)** lists every recipe). A grey line under the legend says how to pick your own route. On the right: the route as numbered steps, its totals right under the last step, and the buttons **Shopping list**, **Print to chat** and (only with picks) **Back to suggested**.

**Hover a bar** at a skill: what using that recipe from there covers (skill range and colour, expected crafts, materials, the recipe's price), the cost against the route shown ("vs suggested: +2g 10s, 5 crafts more, 1 more recipe to learn") and what a click does (the Shift-click line only when it differs from a click). **Click a bar** to use that recipe from that skill to where its window ends (or to the next pick of yours): that is a **leg** of your own route. **Shift-click** uses it up to the next training cap. **Right-click** opens a menu: Remove this leg, Shopping list for this leg, Never use / Use again, and the recipe's source (pin, Wowhead link). Adjacent steps of one recipe are listed (and printed) as one step, its range in blue when any part is a pick, while the bar keeps an outline per leg; "learn first" sits on the first step that uses an unlearned recipe only. Click a **step** on the right to mark its bar; right-click gives the same menu. A red step has a pricey or scarce recipe.

**Suggested / My route.** *Suggested* is the cheapest route CraftRank finds. *My route* is your legs with the gaps between them filled by the same search, so it always reaches the target; its title says "My route", and a line under the totals compares it with the suggestion (cost, crafts, recipes to learn). The route shown has its button lit (clicking it does nothing, its tooltip says so); **My route** is greyed, with its reason in the tooltip, until you have clicked a bar once; clicking a bar switches to My route by itself, **Suggested** shows the suggestion again without losing your picks, **Back to suggested** forgets them. The shopping list and Print to chat follow the route you see. Picks and the recipes you never use are saved per character and profession (a 0.23.0 plan's chosen ranges become legs).

**Herbalism and Mining** have nothing (or, for Mining, only smelting) to craft, so the dropdown also lists **Herbalism** and **Mining ore**. They show the herbs or ores you can pick at your skill, dearest first (AH price, how many are listed, the skill a node needs), the chance of a skill-up (orange 100%, yellow 75%, green 25%, gray 0%: the usual rule, not the client's own number), and a plan of which herb to pick for each skill range. Hover a row for the three best zones; a click pins the nearest spot (the AH search opens when no spot is known), right-click opens the menu. The Crafts tab filtered to Herbalism says where to look instead of showing an empty table.

Top strip: the **profession** dropdown (the professions of every pooled character, yours first, "(Bob)" for an alt's), the current skill ("Skill 118 / 150"), and the **target skill** box (default skill + 25 up to your current maximum; type any number up to 300, the profession's absolute maximum, and press Enter: the target may be above what your rank allows now). **Learned recipes only**, **Cheapest gold-wise** and **Budget** are in Settings; **Back to suggested** shows once you have picked a leg.

List view (the **List** toggle), the table, best first (the columns keep only what the choice needs; the rest is in the tooltips):

- **Craft**: what it makes. A **greyed icon** means you have not learned the recipe; hover the row to see what it costs and where to get it (trainer, vendor, auction house, quest, or the mob it drops from).
- **Skill-up**: the colour the craft has at your skill (orange, yellow, green) and the chance that one craft raises the skill. A grey **~** marks colours that were worked out, not seen (see below). The tooltip adds the thresholds and the crafts per skill point.
- **Net/craft**: what the product sells for after the AH cut minus the materials (red when negative); the tooltip splits it into sale and materials.
- **Listed**: how many of the product are on the AH (the same number, and the same **Min listed** setting, as the Crafts tab). **Gray at**: the skill where it stops giving points.
- Ranking: by expected crafts per point in bands: **orange** (1.0) first, then **yellow** (chance 50% and up, at most 2.0), then green; inside a band a craft that loses gold comes after those that do not, then crafts whose Listed reaches Min listed, those without scan data and thin ones, and the best net per craft first. Tick **Cheapest gold-wise** (Settings, off by default) to rank by gold per skill point instead. Click a header to sort by it (again: reverse, a third time: the ranking again). Unlearned recipes show only when you could learn them at your current skill.

**Skill-up chance** is an approximation of the classic rule, not the client's own number: orange crafts always raise the skill; from yellow to gray the chance falls on a straight line from 100% to 0%, `chance = (gray - skill) / (gray - yellow)` (the same for yellow and green); gray crafts never do. The three thresholds come from the game's own data table (SkillLineAbility of the Forever client, see `docs/DATA.md`): yellow and gray are in it, green is halfway between them, rounded down. That covers 2,431 of the 2,437 bundled crafts (Alchemy included) and checks out against every edge players proved. A few crafts go from orange straight to gray (Smelt Steel at 165). For a craft the table lacks (a newer recipe), the thresholds are estimated from the skill needed to learn it, with the usual shape of Forever's crafts (yellow 30, 25 or 15 above it for crafts learned under 75, under 150 and from 150; gray 60, 50 or 45 above it; green halfway), narrowed by what you see: the client reports where each recipe turns gray when you open a profession window, and every colour the client shows you is remembered for the account (`colorSeen`). Where the data and your own sightings disagree, yours win.

**The route** is worked out over all skill points at once (dynamic programming), not one point at a time. Every skill point costs `(materials of one craft + 20c) / chance` (the expected crafts for the point times what a craft costs; reagents counted scarce weigh three times; the 20c per craft breaks ties towards fewer crafts), switching recipe costs 50c, and a recipe you have not learned costs its price when the route first uses it, so a cheap recipe is only taken where it pays for itself. The default goal is the least gold in **materials**; ticking **Cheapest gold-wise** (Settings) also counts what the crafts sell for. Other rules stay: crafts of the other faction or with no way to learn them are never used, nor excluded ones, **Learned recipes only** is kept, pricey recipes are used only when nothing else gives skill-ups, a craft under 25% chance only when nothing likelier exists, and no recipe for more than half of what is listed (the step then shows an orange "over half of what is listed" note when nothing else is left; a scarce reagent caps the crafts the same way). The **Min listed** setting still orders the table but no longer shapes the route. A recipe left and used again is charged twice while the route is searched and counted once in the totals. Consecutive points of one recipe merge into steps like "118-123: ~5x Greater Adept's Robe, +1g 20s". An orange "Stops at N" line shows when no craft reaches the target. **Training steps**: when the route reaches the current maximum (75, 150, 225), it inserts a blue step "At 150: train Expert (cost, needs skill, level 20), trainer Name, Zone, ~300 yd" and goes on with recipes that only become learnable after it. The step shows the skill and character level the rank needs (the level turns up as a warning when your character is below it), the cost, and the nearest trainer of your faction, or the book (and its seller) or the quest (and its giver) when the rank is not taught by a trainer. **Click the step to pin that NPC on the map.** The training cost is part of the total. A recipe taught by a quest names the quest in its tooltip, and the menu has **Pin trainer**, **Pin quest giver** and, for a recipe that drops, **Pin drop: <mob>**. Recipes only the other faction can teach say "Alliance only" / "Horde only" in the tooltip, sit at the bottom and are never used.

**Right-click on a step or bar** no longer lists alternative recipes (0.23.0): pick a recipe on the map instead. The menu keeps **Never use <recipe>** and **Use <recipe> again** (excluded recipes are never used, sit last in the table and are marked) and `/crank level reset` forgets legs and exclusions.

**Affordability.** The plan counts the gold you must pay before you can sell anything. A craft is **pricey** when its materials cost more than your **Budget** per craft (Settings; `/crank level budget 5g`, `auto` to clear), or, with Budget on auto, more than 4 times the cheapest usable craft per skill point and more than 1g. Pricey crafts rank after the others, in the table (marked) and in the plan, and are used only when nothing cheaper gives skill-ups; you can still pick one by hand. Reagents that only a craft with a cooldown of 3 days or more makes (Refined Deeprock Salt, Mooncloth), or that have only 1 or 2 listed, are **scarce**: they count three times their price when crafts are compared, the plan never makes more crafts than half the listings allow (two when nothing is listed for a cooldown-made one), and the tooltip says "Scarce: ...". The shown prices stay the real ones. Every plan step and the plan line show **mats**, the cost of the materials before any sale, in red for a pricey step.

- Click a plan step to open that step's shopping list with its crafts. **Shopping list** opens the whole plan as one list (materials merged over all steps, every recipe to learn under Learn first; the quantity controls are off because the plan decides them). **Print to chat** prints at most six lines: the summary, the steps two to a line, the recipes to learn.
- Click a table row for its shopping list (with the planned crafts when it is in the plan), right-click for the menu, Shift-click links the item, Ctrl-click opens the dressing room. Hover a row for the skill-up chance, the net per craft, Listed and the recipe; hover a cell for its details. Every tooltip ends with what a click does. The **Wowhead link** menu entry opens a small box with the item's Wowhead Classic address to copy (Ctrl+C), shown only when CraftRank knows no source at all.

Limits: the colours come from the game data of one client build (a later patch can move them; your own profession windows correct them), and the skill-up chance is the classic approximation; prices and Listed are only as fresh as your last scan.

## Cooldowns tab: what to use each day

The **Cooldowns** tab (or `/crank cooldowns`) lists the profession cooldowns that make gold: the Alchemy **Transmutes**, Tailoring **Mooncloth** and the Leatherworking **Salt Shaker** (Refined Deeprock Salt). It ranks them by **profit per day** (profit per use divided by the cooldown length; profit per use is the output at the AH price minus the materials).

- One row per cooldown your characters can use, same-realm alts included (setting "Use alts' recipes"). All Transmutes share one cooldown, so each character gets one row with its best transmute; the row tooltip lists the others.
- **Who** is the character that can use it. When nobody can, it says "learn" (recipe not learned), "get <tool>" (the Salt Shaker) or "needs skill N"; the tooltip then shows where to get the recipe.
- **Ready** is "Ready" or the time left. The end time is saved per character, so an alt's timer stays right. A "?" means that character has not been read yet: log in as it once.
- Click: shopping list for one use. Right-click: menu (shopping list, put the name in the AH search box, link in chat, and for an unlearned recipe pin the trainer, vendor, quest giver or drop).
- Mooncloth needs a Moonwell nearby; its tooltip says so.
- Cooldown lengths are bundled (`Data/Cooldowns.lua`, classic values) and not read from the client.
- The login note (`/crank cooldown`) also names the best ready cooldown from this tab.

## Options

Esc > Options > AddOns > CraftRank, or `/crank options`: minimap button, an **Unhide all** button for items hidden from the lists, vendor chat note, login cooldown note, tooltip lines, **Auto-scan when the AH opens**, alts, only profitable, hide rarely seen with its count, Min listed (Crafts and Vendor flips), Mats in bags, sub-craft use and depth, Learned recipes only and Cheapest gold-wise, grouped like the Settings panel, each with a tooltip. The same settings are in the main window's Settings panel and stay in sync. The window remembers its position.

## Shopping list

Click a craft row (or choose Shopping list in its right-click menu). A panel opens next to the window:

- **Summary** on top: "5x Bronze Bar", then **To buy**, **Sells for** (after the AH cut) and **Profit** (green or red, owned materials are not treated as free). A small grey line adds "+ recipe 1g, pays off after 4" when the craft is not learned (the recipe is never part of the profit).
- **One buy table**: the **Auction house** lines first (dearest first), then one block per **vendor stop** with the header "Vendor name, zone, ~350 yd", then **Learn first** for an unlearned craft. Columns: how many to buy (right), the item with its icon, the cost (right). What you own shows only as a grey "(have 4)" after the name; lines you fully own collapse into one grey "Already have: Copper Bar, Thread" line.
- **Craft first** steps sit at the bottom, one line each: "Craft 3x Smelt Bronze" (deepest first, so ingredients come before the things made from them; "(Bob)" when an alt makes it).
- The plan is the same cheapest-source plan as the ranking, decided per sub-craft: an intermediate that is cheaper on the AH is an AH purchase, otherwise it is crafted (rounded up to whole batches).
- One row of controls at the bottom: the number of crafts (type it or use - and +, remembered per recipe), **Next item**, **Pin route** and **Print to chat**. Escape closes the list first, the window on the next press.
- A vendor that sells several of the items you need gets one stop (the vendor covering the most items wins, then the nearest; vendors of the other faction are never used). Stops are ordered by distance, other continents last with the continent name. Distances need your map position, so they are missing inside instances.
- **Pin route** pins the nearest vendor stop and prints the planned order to chat once. Open that vendor, or click again (the button then reads "Next stop"), and the next stop is pinned.
- Click a vendor header or any item under it to put a map pin on that vendor. Shift-click links the item.
- **Print to chat** writes about five lines, with item links: "5x Bronze Bar: buy 3g 20s, sells 5g 10s, profit +1g 90s", "AH: 10 Copper Bar 1g, 10 Tin Bar 80s", one "Vendor Name (Zone): 5 Thread 20s" per stop (three at most, then "+2 more stops"), "Craft first: 3x Smelt Bronze" and, when needed, "Learn: Pattern X at vendor Y 1g".

### At the auction house

While the auction house is open (Buy tab), each Auction house line's tooltip says what a click does. Click a line to put the item's name in the AH search box, then press **Search** there (or Enter) to find it. **Next item** puts the name of the next line still to buy in the box, and steps on each time you press it. A line turns into a green check once your bags (and bank) hold enough, and Next item skips it. CraftRank never runs the auction house's search itself and never buys or bids: the search runs only when you press Search, and it finds every item whose name contains the text (the browse query has no exact match). Opening the AH shortly after using a shopping list prints a one-line reminder. In the Vendor flips list, right-click a flip and choose Put in AH search box (while the AH is open) to check the live price before you buy at the vendor.

## Commands

- `/crank` toggle the window, `/crank help` list the commands, `/crank tour` the guided tour (same as the **?** button in the title bar)
- `/crank top 10` print the top 10 crafts to chat
- `/crank flips 10` print the top 10 vendor flips to chat
- `/crank level` open the Leveling tab, `/crank level 150` with a target skill, `/crank level print` print the plan to chat, `/crank level budget 5g` (or `auto`) the most one craft's materials may cost, `/crank level reset` forget the recipes you chose or excluded
- `/crank cooldowns` open the Cooldowns tab
- `/crank pin 3` map pin on the vendor of flip 3 from that list
- `/crank minimap` show or hide the minimap button (drag it to move it)
- `/crank settings` open the Settings panel of the main window
- `/crank options` open the options page
- `/crank chars` list stored characters with their recipe counts and when each profession was last read (orange after 14 days), `/crank forget <name>` drops one
- `/crank events` which holiday events CraftRank treats as on (and why: calendar, dates or unknown), the number of event vendors and the ones you saw this session
- `/crank professions` what the client reports about your professions through each of the three routes (skill lines, the professions book, an open profession window) and what CraftRank made of it; `/crank chars` also shows the professions read per character and when. A character's professions can only be read while it is logged in, so log in once on each alt with this version for it to appear in the Leveling tab.
- `/crank ahtab` where the CraftRank tab of the auction house sits next to the other addons' tabs (open the auction house first)
- `/crank selftest` check the addon against this client, `/crank errors` show the last errors CraftRank caught, `/crank errors clear` wipes them
- `/crank version` prints the installed version (read from the .toc; it is also in the window title, the options header, the minimap tooltip and the first line of `/crank debug` and `/crank selftest`)
- `/crank tooltip` and `/crank cooldown` turn the item tooltip lines and the login cooldown note on or off
- `/crank minseen 10` what counts as rarely seen (fewer sightings than this)
- `/crank minlisted 100` hide crafts with fewer than 100 listed (0 = off)
- `/crank autoscan on|off|<minutes>` scan by itself when the auction house opens (default off, at most every 15 minutes)
- `/crank scanmarket` scan the whole auction house (auction house open; the same as the CraftRank tab's button), `/crank market` what is stored, `/crank scanmarket clear` forget it
- `/crank source scan|addon` which prices come first: CraftRank's own scan or Auctioneer / Auctionator
- `/crank announce` turn the vendor chat note on or off
- `/crank debug` check client version, APIs, price source and the raw Auctioneer values
- `/crank unhide` show every item hidden with Hide this item again (also a button on the options page)
- `/crank reset` forget this character's recipes

## Troubleshooting

- **First, run `/crank selftest`.** It checks the price source, the Auctioneer return values, the windows and templates, the tooltip hook, the options page, the map pin API and (with a profession window open) the recipe data, and prints PASS or FAIL per line. If anything fails, send the output to the developer.
- **No prices** ("No AH prices yet", or a red "no prices yet"): open the auction house, click the CraftRank tab and press Scan auction house, (Auctioneer or Auctionator also work); the list fills in by itself. `/crank debug` shows which price source was found and the raw values it returns, the last profession scan, and (after the Leveling tab was used) the Leveling crafts that have no skill data.
- **Listed shows "?"**: there is no CraftRank scan yet (Auctioneer's own scan is not read). After a scan an item that is not on the auction house shows 0.
- **No recipes**: open each profession window once on every character, and wait a second. `/crank chars` shows what is stored and when it was read. Linked, guild and NPC crafting windows are ignored.
- **Errors**: CraftRank catches its own errors so the default UI keeps working and tells you once per session ("CraftRank hit an error, /crank errors shows details"). `/crank errors` lists the last 20 with a short stack. Please report them with the output of `/crank debug`.
- **Odd numbers**: check how old the prices are in the status line, and the Seen count. `/crank debug` prints the raw Auctioneer values for one item.

## How profit is calculated

- Cost: sum of reagents, each at its cheapest source (AH market value from the price source, vendor price, or own craft cost).
- Sale: AH market value minus 5% AH cut, times the average yield. If a vendor pays more, the vendor price is used (marked `V`).
- Optional and finishing reagents are ignored. Recipes with no output item (enchants) are skipped.

## Vendor flips

The **Vendor flips** tab lists items a vendor sells for less than the AH pays. It has its own columns and sorting (click a header; Distance and Vendor start A to Z / nearest first, the rest high to low; the choice is remembered separately from the Crafts tab, default Profit):

| Column | Meaning |
| --- | --- |
| # / Item | rank and item (shift-click links it) |
| Vendor | the nearest vendor that sells it, blue for Alliance, red for Horde |
| Distance | "~350 yd" on your continent, the continent name elsewhere, else the zone |
| Buy | vendor price for one item |
| AH | AH market value after the 5% cut |
| Profit / Margin | AH after the cut minus Buy, and as a share of Buy |
| Listed | how many are on the AH (latest market scan), "?" without data |
| Stock | "unlimited", the count seen at your last visit, or `(L)` for limited stock of unknown size |

Filters on this tab (Min listed on the tab, the others in the Settings panel; the search box, Only profitable and Hide rarely seen are shared with Crafts):

- **Your faction only** is not a setting any more (0.20.0): vendors, trainers and quest givers of the other faction are never listed, pinned or routed to anywhere in CraftRank (neutral ones are fine). An item whose vendors are all of the other faction is hidden. A recipe that only the other faction can teach is left out of the Crafts tab and shown last as "Alliance only" / "Horde only" in the Leveling tab.
- **Event vendors** (0.22.1): a vendor that only exists during a holiday (Lunar Festival, Hallow's End, Winter Veil, Harvest Festival, Children's Week, Darkmoon Faire) is never suggested while the event is off, in flips, shopping lists, Pin route, recipe sources, material costs and tooltips; its items then cost the AH price or an ordinary vendor's. While it is on, the vendor is named with the event ("Lhara (Darkmoon Faire)"). An event counts as on when the client calendar lists it today, otherwise by its yearly date (one day margin), and the Darkmoon Faire, the Lunar Festival and scripted events only through the calendar. A vendor you open is there for the rest of the session. `/crank events` shows what CraftRank thinks and why.
- **My continent only** (default off): only vendors on the continent you are on (vendors with an unknown position stay).
- **Min profit** (default 0 = off): hides flips that earn less per item. Type money like `1g 50s`, `30c` or `2g`; a plain number counts as silver (`50` is 50 silver), `0` turns it off.
- **Min listed** (the box on the tab, default 0 = off, its own setting, not the Crafts one): hides flips with fewer than that many listed on the AH. Flips without listing data stay.

Bound items and items without an AH price are never listed. When a filter hides everything, the empty list says which one. All four filters also apply to `/crank flips`. They do not apply to the chat note you get when you open a vendor, since you are standing at that vendor.

- Profit: AH market value minus 5% AH cut, minus the vendor price.
- Left-click a flip to put a map pin on its nearest vendor, with the on-screen marker and distance (like a city guard's directions). Click again for the next vendor. If TomTom is installed, it gets a waypoint too. Right-click opens the row menu: Pin vendor, Put in AH search box (while the auction house is open), Link in chat, Hide this item. Shift-click links the item, Ctrl-click opens the dressing room.
- The tooltip is short: buy, AH after the cut, profit, how many are listed and how often the price addon saw it, the three nearest vendors with zone and distance, and a suggested amount (the stock you saw at your last visit for limited items, otherwise half the sightings, at most 20, or "buy a few and test" when the count is unknown). Check the AH before buying a lot: a high price may sell slowly.
- Vendor positions come from TylesserData (where Forever players saw them) or, if not seen yet, from the classic spawn position.
