# CraftRank

Ranks every craft your character knows by profit, using prices from its own auction house scan (or Auctioneer / Auctionator),
and finds vendor items that sell for more on the auction house.
For each reagent it picks the cheapest source: auction house, vendor, or crafting it yourself (sub-crafts, up to 4 levels deep).

## Install (beta)

1. Download `CraftRank-<version>-beta.zip` from the GitHub Releases page and extract it.
2. Double-click **Install CraftRank (Windows).bat** or **Install CraftRank (Mac).command** (Mac, first time: right-click, Open). It finds WoW Forever, copies the addon and keeps your old version as `CraftRank.bak`.
3. Restart WoW (or `/reload`). By hand instead: copy the `CraftRank` folder into `World of Warcraft\_forever_\Interface\AddOns\`. The installers are plain text scripts you can read, they use no internet and never touch your settings.

## Quick start

1. Copy the `CraftRank` folder into `World of Warcraft\_forever_\Interface\AddOns\`. Open the auction house: CraftRank scans by itself (or click the **CraftRank** tab next to Auctions and press **Scan auction house**). (Auctioneer or Auctionator are optional.)
2. Open each of your profession windows once (CraftRank reads the recipes).
3. Type `/crank` (or click the minimap coin). Click a craft for its shopping list, right-click it for more.

The first time you open the window a short **guided tour** starts: a gold box with a glow marks the real element, an arrow and a callout explain it ("Step N of M", Back, Next, Skip tour). It covers prices and the scan, the crafts list and its columns, **Listed and Min listed** (few listed usually means few buyers, so such items may not sell: that is why Min listed hides crafts below a number, default 100), the filters, the rows (click and right-click), the shopping list, the Vendor flips and Leveling tabs, the options page, the minimap button and the commands. The Prices step shows live whether prices were found. Steps whose target is missing become text at the window (auction house closed) or are skipped (no crafts yet to open a shopping list for). Escape, Skip tour or closing the window ends it; it is only shown by itself once per account (saved in `CraftRankDB`). Replay it any time with the **?** button in the window's title bar or `/crank tour`. If you used CraftRank before the tour existed you get one chat line about it, and the tour does not start by itself. The empty list still shows its "Getting started" checklist.

## Use

Three tabs below the window switch between **Crafts**, **Vendor flips** and **Leveling**; the selected tab is remembered. If the list is empty, the window shows a checklist (prices found, AH prices available, recipes stored, or vendor data on the flips tab) with what is done and what to do next.
Vendor data is bundled, so flips and vendor material costs work without visiting anyone.
When you open a vendor that sells something worth flipping, a short note appears in chat.

In the window:

- Click a column header to sort by it, click again to reverse (A to Z first for text, high to low first for numbers). The choice is remembered.
- The search box filters by item name, the profession dropdown (Crafts) by profession.
- Hover a row to see the full material tree with the source and cost of each part.
- **Click a craft** to select it and open its shopping list (see below); click it again to close the list. **Right-click** opens a menu (see the click map below).
- The scroll bar or the mouse wheel moves through long lists.
- **Mats in bags** keeps only crafts you can make once from your bags and bank (sub-crafts and owned intermediates count).
- The status line shows how old the AH prices are ("2 days ago", orange after 2 days). With CraftRank's own prices that is the time of its last scan. Auctioneer does not say when it scanned, so CraftRank compares the prices of up to 300 relevant items whenever the auction house closes and when you log in, and notes the time they changed. Right after install it counts from the first look.
- An orange **?** next to the Seen count marks an AH price over 10 times the vendor sell price with few sightings. Often a single overpriced listing; hover for the note.

## Item tooltips

Hover any item (bags, AH, merchants, chat links) and CraftRank adds **at most two lines**, gold on the left, white on the right, no blank line and no prose. The two most important that apply are shown, always in this order: **Craft** (or **Craft (Alt)**) with "cost 1g 20s, profit +45s" (red when negative); **Vendor flip** with "buy 50s, profit +1g 10s"; **Teaches <craft>** on recipe items with "+45s/craft, known by Bob" or "not known"; **Best use** for a material you own (the profitable craft that gains the most from it compared with selling it; it uses the last ranking only and is skipped when that is over an hour old); **Listed 240** with "you sold 3/8" (red when under 30% sold), or "~4/day" without own sales; and, only when nothing else applies, **Vendor** with the price and place. Hold **Shift** to see every line that applies. Turn the lines off in the options or with `/crank tooltip`. The numbers are cached for two minutes, and dropped when you scan a profession, visit a vendor or change a setting.

## Recipes you have not learned

The list shows **all professions and all crafts by default**: **Include unlearned** is on and **Unlearned: all professions** is on (0.13.0 switched both on once for existing profiles; untick them afterwards and CraftRank keeps your choice). The profession dropdown lists your characters' professions first ("Tailoring (yours)", "Leatherworking (Bob)"), then the rest. Rows of a profession no character has show the profession name only, with the tooltip "No character has this profession" and no `*`. A recipe you could learn is marked `*` (green: learnable now, red: skill too low). No profession window is needed: about 2300 crafts ship with the addon (`Data/Recipes.lua`: Leatherworking, Blacksmithing, Tailoring, Engineering, Cooking, First Aid and a few more; Enchanting is listed but enchants make no item, so they cannot be priced). CraftRank reads your professions at login (by skill line ID, so it works in every client language) and ranks the bundled recipes of your professions that nobody has learned. With alts on, their professions count too and the profession column says whose it is, e.g. "Tailoring (Bob)".

- **Unlearned: all professions** (on by default; options page, or `/crank unlearned all`; `/crank unlearned mine` limits it to your characters' professions, `/crank unlearned` toggles Include unlearned): also list crafts of professions none of your characters has.
- The star is green when a character of yours already has the skill to learn the craft, red when not. The tooltip says "Needs Tailoring 125, you have 110". About 900 crafts have the exact learn skill from the data, 18 an estimate ("about") and the rest none, so those only show the profession.
- What you know is found with `C_SpellBook.IsSpellKnown` at login, so known crafts rank before you open any window. A window scan, when you have one, wins over the bundled data (real reagents and counts). Alchemy and Herbalism are not in the bundled data: they rank once you open the window.
- Names: the bundled names are English. The list and the shopping list use the client's own name of the item the craft makes, when it has it.

- The craft's tooltip in the main list is short: the name (with the yield), the profession and who crafts it, a Cost / Sells / Profit block, the three dearest materials and "+N more", one Listed line, and the grey hint "Click: shopping list. Right-click: menu.". For a recipe you have not learned it also shows where to get the recipe (the same text the profession window shows: vendor, drop, trainer, quest), the recipe cost, and "Pays off after N crafts". The recipe cost is the cheapest of: the recipe item at a vendor (limited stock is flagged), on the auction house (marked when rarely seen) or from a trainer. Drops and quests have no price and are named instead (see Where recipes drop). The cost is never subtracted from the profit in the list.
- The shopping list gets a **Learn first** block (after the vendor stops). An auction house recipe is searched like the other AH lines (and Search next starts with it). A vendor recipe joins that vendor's stop, so Pin route covers it. A trainer recipe shows the cost and "(any <profession> trainer)". The summary shows "+ recipe 1g, pays off after N" and Print to chat includes the recipe. If the recipe item is already in your bags the line is checked off.
- Hover a recipe item (Pattern, Plans, Formula, Recipe...) to see "Teaches: <craft>, profit <x> per craft" and whether one of your characters already knows it.
- ## Where recipes drop (0.21.0)

A recipe that no vendor, trainer or quest teaches often drops. `Data/Drops.lua` says where, from the cMaNGOS classic-db loot tables (creature, chest and container loot with reference loot, item containers, pickpocketing). Of the 660 bundled crafts that have a recipe item, 273 have a vendor, trainer or quest; of the other 387, **338 now have a drop source** (166 name the mobs, 172 are world drops) and 17 only the other faction teaches; **32 still have no known source**. A recipe says "Drop: Mekgineer Thermaplugg (Gnomeregan, 15%)" with the best mobs of your faction (top three, chance in brackets), or "World drop (mob levels 7-20)" when dozens of mobs drop it at a low chance, or Container / Pickpocket / Fishing. It appears in the craft tooltips, the Learn first line (with "(drop)" or "(world drop)"), the Leveling tooltip and on the recipe item itself ("Source"). Click a named drop line to pin the mob's spawn on the map; a dungeon mob is pinned at the dungeon entrance (only about eleven classic dungeons have one in the data, the others show the name without a pin). Mobs of the other faction are never named. When the recipe item is on the AH its price and listings are shown too, and "Not on the AH now" when your last scan did not see it.

The recipe item for each craft comes from `Data/Recipes.lua` (about 880 crafts; the rest of the recipes have no known item) and the trainer costs from what Forever players saw (about 250 crafts). Matching by craft name only works on an English client; the spell-ID matches work everywhere. This works for every bundled craft, with or without Include unlearned. A sub-craft in the tree is always one you know.

## Scanning the auction house (CraftRank tab)

CraftRank needs its own scan. If you used Auctioneer's page-by-page scan, CraftRank does not read it: its Listed column and its own prices come from the scan below.

Open the auction house: a **CraftRank** tab appears after the right-most tab of the window: after Blizzard's tabs (Buy, Sell, Auctions) and, when another auction addon such as Auctionator adds its own tabs, behind those (CraftRank measures where the tabs end and checks again when the window opens). If the row is full or would run off the screen, a plain **CraftRank** button under the window opens the same page. `/crank ahtab` prints what it measured (every tab with its position, and where ours went) if the tab is ever missing. **A scan starts by itself** about a second after the window opens (see "Scanning by itself" below). The tab is the scan page: a big **Scan auction house** button (CraftRank never buys, bids or posts), the checkbox **Scan automatically when the AH opens** (the same switch as on the options page), a progress bar (entries read out of the total, then "Storing prices"), when the last scan was and how many of the items you use were on the auction house, a line saying why the automatic scan did or did not run ("Last scan 6 min ago, next auto-scan in 9 min."), and an **Open CraftRank** button. Any Blizzard tab brings the normal auction house back. The old **Scan market** button in the main window and `/crank scanmarket` do the same thing as the big button.

### Scanning by itself

With **Scan automatically when the AH opens** on (default; the AH tab, the options page, or `/crank autoscan on|off`), CraftRank waits about a second after the auction house opened and then asks for the list, the same chunked read as a click (the Blizzard window stays usable meanwhile). It only does so when all of this is true:

- the last scan is older than the minimum gap (default **15 minutes**, `/crank autoscan <minutes>` changes it, 1 to 1440; the game limits how often the full list can be asked for);
- no scan of ours is running;
- no other addon is reading the list: if a list update arrived in the last 15 seconds (Auctioneer asking for it), CraftRank leaves the list alone and reads it passively as before;
- you are not in combat (the check is repeated when combat ends, as long as the window is still open).

When it skips, the AH tab (and the checkbox tooltip) says why. Closing the window within that second cancels it. It never buys, bids or posts.

The game decides how often it hands over the full list. The docs do not say how often, so CraftRank only reports what it sees: if the game refuses the request or sends nothing within 30 seconds, the page says so ("No answer from the auction house within 30 seconds. The game may limit how often a full scan is allowed") and you can try again later.

**How the tab is attached** (for the curious, and to see why taint is unlikely): the tab is a separate button placed after the last Blizzard tab, and its page is a plain frame over the window's content. CraftRank does not add anything to Blizzard's `AuctionHouseFrame.Tabs` or its display modes. A Blizzard tab hides our page again through a post-hook (`hooksecurefunc` on `SetDisplayMode`), which runs after Blizzard's own code. If the tab template is missing, a plain button under the window opens the same page.

## Market volume: will it sell?

A high profit means little if nobody buys. One scan keeps, for everything CraftRank might need (the outputs and reagents of all recipes it ranks, including the bundled unlearned ones, the items teaching them, and every vendor item): how many are listed, by how many sellers, the lowest buyout, and the prices below. A full scan that another addon (Auctioneer) starts while the house is open is read too. Searching an item also records how many are listed.

- **Listed** column: how many of the item are listed on the auction house, from the latest scan (or a newer search of that item). A scan reads the whole list, so an item that was not on it counts as **0 listed**. `?` only means no scan yet (the empty state says "Scan with CraftRank (AH tab)"). Click the header to sort by it. More listed usually means more people want it.
- **Min listed** box (main window, options page, or `/crank minlisted <n>`; default 100, 0 turns it off; a hover hint, the **(?)** beside the box, says why): few listed usually means few buyers, so such items may not sell. Crafts with fewer than that many listed are hidden, including those with 0 listed. Before your first scan nothing is hidden, so the list is not empty; the status line says how many have no data. The Crafts tab only; the Vendor flips tab has its own Min listed. The Seen column stays: it comes from the price addon and works without a scan.
- **Your own sell-through**: when you open your mailbox, CraftRank reads auction invoices (sold) and expired auction mails, once each, and keeps the counts per item for your characters on the realm. The row tooltip says "Listed 240 | you sold 3/8". With at least 5 items sold or expired and under 30% sold, a red `!` marks the Listed cell. Sold items are recognised by name among the items CraftRank tracks; expired ones by the item in the mail. This needs the game's own mail subject texts; `/crank selftest` says if they are missing.

**Sells per day and sell-through are only info lines.** The row tooltip and the item tooltip show **"Sells: ~4/day, 62% sell-through"** once the scans saw auctions of the item sell or expire (an item tooltip keeps its two-line limit: the Craft or Flip line and Listed come first, Shift shows everything). Red means under 30% sold with at least 5 units sold or expired. Neither number affects the ranking or any filter: Min listed stays the main filter.

How it is worked out (the auction house shows no sales history, so this is an estimate and meant to be conservative):

1. Every scan keeps, for each auction of an item CraftRank tracks, a small fingerprint: who sells it, how many are in the stack, the buyout (in silver) and the auction's **time-left band** (under 30 minutes, 30 minutes to 2 hours, 2 to 12 hours, 12 to 48 hours; the game only gives these four bands, not exact times). It keeps the fingerprints of the last scan only, about 13 bytes per auction.
2. At the next scan, an auction whose fingerprint is gone is **probably sold** if its band says it still had clearly more time than has passed (by more than 15 minutes of margin). It is **expired** if its band says the time must have run out. When the coarse band cannot tell (for example a 2 to 12 hour auction after 6 hours) it counts as neither.
3. The same seller listing the item again is a **repost** and counts as expired, even if the old auction vanished early (a seller who sold out and restocked looks the same as one who relisted, so this leans towards "did not sell"). An identical auction whose time left went up was posted again too. Reposts are named in the line from 3 on ("5 reposts").
4. **Sell-through** is sold divided by sold plus expired, in units. **Per day** is the units sold divided by the hours between the compared scans, over the last 10 scans. With fewer than 5 units seen the line says "(little data)" instead of a percentage. It replaces the older scan-difference guess for an item once any of its auctions were classified; before that the old guess (below) is shown.

Assumptions and limits: auctions that appeared and vanished between two scans are never seen, a cancelled auction looks like a sold one, and the sold side needs scans a few hours apart (an auction in the 12 to 48 hour band is only counted as sold when the scans are under 12 hours apart). The first scan has no baseline; scans more than 48 hours apart, or less than 15 minutes apart, are not compared; a scan that read under half as many auctions as the one before (a cut-off list) or has many auctions without a seller name is not compared. Items with more than 600 auctions, and everything past 60,000 stored auctions, keep the older seller-based guess only. `/crank selftest` shows what the game returns for the time-left values.

**The older guess** (used where there are no classified auctions): CraftRank compares two scans and counts what each seller lost (new listings are ignored). Auctions also leave by expiring or being cancelled, so only 70% counts, one seller counts at most 100 items per pair of scans, and only scans 1 to 48 hours apart are used. It is the total over the last 10 scans per realm divided by the hours they cover; with fewer than two scans there is no number.

- `/crank market` shows what is stored, `/crank scanmarket clear` forgets this realm's market data.

## Prices from the scan

The same scan gives CraftRank its own prices, source **CraftRank scan**, so Auctioneer is optional. Per item and scan it computes the lowest buyout per unit and a **market price**: listings under 40% of the lower quartile price are treated as mistakes and dropped (a 1c bait listing, an unfinished stack), then the median of the cheapest 15% of the units is taken (a single bargain does not set the price and a dear tail does not either). Listings without a buyout are ignored. It keeps the last 6 scans of that price per item and a **smoothed** value (65% the new scan, 35% the old one; a new price more than 2.5 times above or below the old one replaces it at once). The smoothed value is the price CraftRank uses. A price older than 14 days is no longer used.

- **Which source comes first**: by default a price addon (Auctioneer, then Auctionator), and the scan fills in what it does not know. Tick **Prices: CraftRank's own scan first** on the options page or type `/crank source scan` to put the scan first (`/crank source addon` goes back). With no price addon installed the scan is used automatically.
- The row tooltip names the source ("Price: CraftRank scan, 2h ago" or "Price: Auctioneer (AucAdvanced API)"). The price age in the status line is the scan time when the scan is the first source.
- The CraftRank scan has no "seen" count, so the Seen column shows a dash for its prices and the risky marker does not apply to them.
- Saved data: the scan keeps one entry per listed item and scan (items that were not listed are not stored, they read as 0), 10 scans, the fingerprints of the last scan's auctions (owner, count, buyout, time-left band; owners stored once) and the price history. On a busy realm with a 60,000 entry list and every bundled recipe tracked (about 3,700 items) that is roughly 1.5 MB of SavedVariables with 10 scans; `/crank scanmarket clear` empties it.

## Alts

With "Use alts' recipes" (on by default) the ranking and the sub-crafts also use the recipes of every other character on the same realm that has opened its professions with CraftRank installed. The Profession column then shows e.g. "Tailoring (Alt)", and the tooltips and shopping list say who crafts it. `/crank chars` lists the stored characters, `/crank forget <name>` drops one.

## Cooldown crafts

Crafts with a cooldown (transmutes, Mooncloth, ...) get a clock in the list. The tooltip says "ready" or "ready in 3h 20m". The game only reports a cooldown while it is running, so a cooldown craft is recognised once you have seen it on cooldown (or by its English name, for the common ones; those are shown as cooldown crafts without a ready time). At login, one chat line names the best cooldown craft of the logged-in character that is ready and profitable (`/crank cooldown` turns it off). The ranking value is unchanged: profit per craft.

## Leveling: level a profession and earn gold

The **Leveling** tab (or `/crank level`) lists the crafts that still raise a profession's skill and ranks them by **how few crafts a skill point takes**, and earns the most gold inside that. It then plans the whole way from your skill to a target.

Top strip: the **profession** dropdown (the professions of every pooled character, yours first, "(Bob)" for an alt's), the current skill ("Skill 118 / 150"), the **target skill** box (default skill + 25 up to your current maximum; type any number up to 300, the profession's absolute maximum, and press Enter: the target may be above what your rank allows now) and **Learned recipes only**.

Table columns, best first (0.21.0 keeps only what the choice needs; the rest is in the tooltips):

- **Craft**: what it makes. A **greyed icon** means you have not learned the recipe; hover the row to see what it costs and where to get it (trainer, vendor, auction house, quest, or the mob it drops from).
- **Skill-up**: the colour the craft has at your skill (orange, yellow, green) and the chance that one craft raises the skill. A grey **~** marks colours that were worked out, not seen (see below). The tooltip adds the thresholds and the crafts per skill point.
- **Net/craft**: what the product sells for after the AH cut minus the materials (red when negative); the tooltip splits it into sale and materials.
- **Listed**: how many of the product are on the AH (the same number, and the same **Min listed** setting, as the Crafts tab). **Gray at**: the skill where it stops giving points.
- Ranking: by expected crafts per point in bands: **orange** (1.0) first, then **yellow** (chance 50% and up, at most 2.0), then green; inside a band a craft that loses gold comes after those that do not, then crafts whose Listed reaches Min listed, those without scan data and thin ones, and the best net per craft first. Tick **Cheapest gold-wise** (off by default) to rank by gold per skill point instead. Click a header to sort by it (again: reverse, a third time: the ranking again). Unlearned recipes show only when you could learn them at your current skill.

**Skill-up chance** is an approximation of the classic rule, not the client's own number: orange crafts always raise the skill; from yellow to gray the chance falls on a straight line from 100% to 0%, `chance = (gray - skill) / (gray - yellow)` (the same for yellow and green); gray crafts never do. The three thresholds come from `Data/Recipes.lua` (what Forever players saw, from TylesserData) and, when the data lacks them, are estimated from the skill needed to learn the craft (yellow 30 above it, green 45, gray 60, adjusted around any threshold that is known). A profession window you open stores the colour the client shows at your skill (`diff`), and that corrects the thresholds for crafts you have scanned. Of about 2,300 bundled crafts, 85 have all three thresholds, 352 some, and the rest are estimated or, when nothing is known about a craft (about half of them), left out of the table and counted in the status line ("254 without skill data"; click it for the first ten).

**The plan** below the table goes one skill point at a time: at each point the best usable craft by the ranking above, with an expected `1 / chance` crafts per point, so it reaches the target in few crafts. A craft under 25% chance is never planned while a likelier one can be used (unless Cheapest gold-wise is ticked). The plan box shows "Plan: Tailoring 118 to 143", then the crafts, the net and the training cost, and an orange "Stops at N" line when the plan cannot reach the target. Consecutive points of one recipe merge into steps like "118-123: ~5x Greater Adept's Robe, +1g 20s". A recipe you have not learned counts its price spread over the points it can still give, and is bought before its first step. **No craft is planned for more than half of what is listed** (selling more would push the price down); when nothing else is left the step is shown with an orange "over half of what is listed" note and the plan still goes on. **Training steps**: when the plan reaches the current maximum (75, 150, 225), it inserts a blue step "At 150: train Expert (cost, needs skill, level 20), trainer Name, Zone, ~300 yd" and goes on with recipes that only become learnable after it. The step shows the skill and character level the rank needs (the level turns up as a warning when your character is below it), the cost, and the nearest trainer of your faction, or the book (and its seller) or the quest (and its giver) when the rank is not taught by a trainer. **Click the step to pin that NPC on the map.** The training cost is part of the plan's total. A recipe taught by a quest names the quest in the row tooltip, and the row's right-click menu has **Pin trainer**, **Pin quest giver** and, for a recipe that drops, **Pin drop: <mob>**. Recipes only the other faction can teach say "Alliance only" / "Horde only" in the tooltip, sit at the bottom and are never planned. A plan stops, and says where, when no craft gives skill-ups any more. 

- Click a plan step to open that step's shopping list with its crafts. **Shopping list** opens the whole plan as one list (materials merged over all steps, every recipe to learn under Learn first; the quantity controls are off because the plan decides them). **Print to chat** prints at most six lines: the summary, the steps two to a line, the recipes to learn.
- Click a table row for its shopping list (with the planned crafts when it is in the plan), right-click for the menu, Shift-click links the item, Ctrl-click opens the dressing room. Hover a row for the skill-up chance, the net per craft, Listed and the recipe; hover a cell for its details. Every tooltip ends with what a click does. The **Wowhead link** menu entry opens a small box with the item's Wowhead Classic address to copy (Ctrl+C), shown only when CraftRank knows no source at all.

Limits: the colours come from data players recorded, not from the client, so check the colour in the profession window before a big batch; prices and Listed are only as fresh as your last scan.

## Click map

Every clickable thing highlights under the mouse and gives feedback when pressed: something changes on screen, or the click sound plays, or a short chat line says what happened. Disabled buttons say why in their tooltip. Nothing here buys, bids or posts.

| Where | Hover | Click | Right-click |
| --- | --- | --- | --- |
| Item name or icon of a row | the item tooltip with CraftRank's lines | crafts: select the row and open its shopping list (again: close it); flips: pin the nearest vendor (again: the next) | menu |
| Shift or Ctrl held | | Shift links the item in chat, Ctrl opens the dressing room | |
| Vendor name or "<kind> vendor" (flips) | the three nearest sellers with distance | pin the nearest (again: the next) | menu |
| Seen, Listed cells | what the number means and this item's scan data | as the row | menu |
| AH tab: Scan automatically when the AH opens | what it does, the current gap and why the last auto-scan did or did not run | toggles it (the options page follows) | |
| Row menu (craft) | | Shopping list, Search the AH (greyed out with the reason when the AH is closed), Link in chat, Hide this item | |
| Row menu (flip) | | Pin vendor, Search the AH, Link in chat, Hide this item | |
| Column header | what the column is, and how a click sorts | sort, again: reverse | |
| Status line: "N skipped (no price)" | what skipped means | prints the first 10 and why | |
| Status line: "N hidden (under N listed)" and other hidden counts | what hid them | shows them for now (click again to hide); closes with the tab or the window | |
| Status line: prices, market scan, last scan, vendor data | the source and its age | explains it, or opens CraftRank's AH tab when the AH is open | |
| Checklist steps (empty list) | what a click does | performs or explains the step | |
| **?** button in the title bar | what it does | starts the guided tour again (also `/crank tour`) | |
| **(?)** next to the Min listed box | what Listed and Min listed mean | | |
| Tour: Back, Next / Done, Skip tour | what the button does | previous step, next step, end the tour (Escape ends it too) | |
| Shopping list: AH line | "Click: search on the AH" (AH closed: "Open the AH to search") | search the AH while it is open, otherwise a note to open it | |
| Shopping list: vendor header or line | "Click: pin vendor" | pin the vendor | |
| Shopping list: craft step | the recipe | prints the recipe link | |
| Shopping list: Learn first line | the recipe price and where (trainer, vendor, AH, quest, drops), then the click | pins the trainer, vendor, quest giver or the drop mob; an AH recipe is searched; a world drop or a recipe without a place explains itself in chat | |
| Shopping list: "Already have" | the covered materials | lists them in chat | |
| Shopping list: totals | the breakdown (buy, sell after the AH cut, profit) | | |
| Leveling: row, or its Craft, Skill-up, Net/craft, Listed cells | the row summary, or that cell's details (chance and thresholds, net split, Listed), and for an unlearned recipe its price, where and the drops | select the row and open its shopping list (with the planned crafts); Shift links, Ctrl dresses | menu: Shopping list, Search the AH, Link in chat, Pin trainer / Pin quest giver / Pin drop, Link the recipe, Wowhead link (only when no source is known) |
| Leveling: column header (Craft, Skill-up, Net/craft, Listed, Gray at) | what the column is | sort, again: reverse, a third time: the ranking | |
| Leveling: plan step | crafts, chance falling over the step, net, step total | open that step's shopping list | |
| Leveling: Train step (blue) | skill and level needed, cost, trainer / book seller / quest giver of your faction | pin that NPC on the map | |
| Leveling: "and N more steps" | what it prints | Print to chat | |
| Leveling: Shopping list, Print to chat | what they do (or why they are off) | the whole plan as one list, or six lines in chat | |
| Leveling: profession dropdown, target box, Learned recipes only, Cheapest gold-wise | what each sets | pick the profession, apply the target with Enter, switch the filters | |
| Leveling: status line (prices, without price, without skill data, estimated colours, market scan) | what it means | explains it (prints the first 10 crafts for the two counts) | |

Hide this item hides it from the crafts and flips lists and from `/crank top` and `/crank flips` until you press Unhide all on the options page or type `/crank unhide`. The hidden items are saved. While some are hidden the status line says how many; click it to show them for now.

## Options

Esc > Options > AddOns > CraftRank, or `/crank options`: minimap button, an **Unhide all** button for items hidden from the lists, vendor chat note, login cooldown note, tooltip lines, **Scan automatically when the AH opens**, alts, hide rarely seen with its count, Min listed, Mats in bags, sub-craft depth. The checkboxes in the main window stay in sync. The window remembers its position.

## Shopping list

Click a craft row (or choose Shopping list in its right-click menu). A panel opens next to the window:

- **Summary** on top: "5x Bronze Bar", then **To buy**, **Sells for** (after the AH cut) and **Profit** (green or red, owned materials are not treated as free). A small grey line adds "+ recipe 1g, pays off after 4" when the craft is not learned (the recipe is never part of the profit).
- **One buy table**: the **Auction house** lines first (dearest first), then one block per **vendor stop** with the header "Vendor name, zone, ~350 yd", then **Learn first** for an unlearned craft. Columns: how many to buy (right), the item with its icon, the cost (right). What you own shows only as a grey "(have 4)" after the name; lines you fully own collapse into one grey "Already have: Copper Bar, Thread" line.
- **Craft first** steps sit at the bottom, one line each: "Craft 3x Smelt Bronze" (deepest first, so ingredients come before the things made from them; "(Bob)" when an alt makes it).
- The plan is the same cheapest-source plan as the ranking, decided per sub-craft: an intermediate that is cheaper on the AH is an AH purchase, otherwise it is crafted (rounded up to whole batches).
- One row of controls at the bottom: the number of crafts (type it or use - and +, remembered per recipe), **Search next**, **Pin route** and **Print to chat**. Escape closes the list first, the window on the next press.
- A vendor that sells several of the items you need gets one stop (the vendor covering the most items wins, then the nearest; vendors of the other faction are never used). Stops are ordered by distance, other continents last with the continent name. Distances need your map position, so they are missing inside instances.
- **Pin route** pins the nearest vendor stop and prints the planned order to chat once. Open that vendor, or click again (the button then reads "Next stop"), and the next stop is pinned.
- Click a vendor header or any item under it to put a map pin on that vendor. Shift-click links the item.
- **Print to chat** writes about five lines, with item links: "5x Bronze Bar: buy 3g 20s, sells 5g 10s, profit +1g 90s", "AH: 10 Copper Bar 1g, 10 Tin Bar 80s", one "Vendor Name (Zone): 5 Thread 20s" per stop (three at most, then "+2 more stops"), "Craft first: 3x Smelt Bronze" and, when needed, "Learn: Pattern X at vendor Y 1g".

### At the auction house

While the auction house is open (Buy tab), the Auction house header says "click a line to search". Click a line to put the item's name in the AH search box and run the search, or press **Search next** to step through the lines still to buy. A line turns into a green check once your bags (and bank) hold enough, and Search next skips it. CraftRank only searches when you click: it never buys or bids, and the AH search finds every item whose name contains the text (the browse query has no exact match). Opening the AH shortly after using a shopping list prints a one-line reminder. In the Vendor flips list, right-click a flip and choose Search the AH (while the AH is open) to check the live price before you buy at the vendor.

## How reliable is the price?

Auctioneer's market value says little about items it rarely saw. The Seen column shows how many times the price source saw the item (a dash means the source gives no count, for example Auctionator). The count is the second value returned by `AucAdvanced.API.GetMarketValue`; this is assumed, so run `/crank debug` in game, which prints the raw values for one item, and check that #2 looks like a sighting count. Counts under the limit are orange. Tick "Hide rarely seen" to hide them (items with an unknown count are never hidden). The default limit is 5, change it with `/crank minseen <n>`.

## Commands

- `/crank` toggle the window, `/crank help` list the commands, `/crank tour` the guided tour (same as the **?** button in the title bar)
- `/crank top 10` print the top 10 crafts to chat
- `/crank flips 10` print the top 10 vendor flips to chat
- `/crank level` open the Leveling tab, `/crank level 150` with a target skill, `/crank level print` print the plan to chat
- `/crank pin 3` map pin on the vendor of flip 3 from that list
- `/crank minimap` show or hide the minimap button (drag it to move it)
- `/crank options` open the options page
- `/crank chars` list stored characters with their recipe counts and when each profession was last read (orange after 14 days), `/crank forget <name>` drops one
- `/crank professions` what the client reports about your professions through each of the three routes (skill lines, the professions book, an open profession window) and what CraftRank made of it; `/crank chars` also shows the professions read per character and when. A character's professions can only be read while it is logged in, so log in once on each alt with this version for it to appear in the Leveling tab.
- `/crank ahtab` where the CraftRank tab of the auction house sits next to the other addons' tabs (open the auction house first)
- `/crank selftest` check the addon against this client, `/crank errors` show the last errors CraftRank caught, `/crank errors clear` wipes them
- `/crank version` prints the installed version (read from the .toc; it is also in the window title, the options header, the minimap tooltip and the first line of `/crank debug` and `/crank selftest`)
- `/crank tooltip` and `/crank cooldown` turn the item tooltip lines and the login cooldown note on or off
- `/crank minseen 10` what counts as rarely seen (fewer sightings than this)
- `/crank minlisted 100` hide crafts with fewer than 100 listed (0 = off)
- `/crank autoscan on|off|<minutes>` scan by itself when the auction house opens (default on, at most every 15 minutes)
- `/crank scanmarket` scan the whole auction house (auction house open; the same as the CraftRank tab's button), `/crank market` what is stored, `/crank scanmarket clear` forget it
- `/crank source scan|addon` which prices come first: CraftRank's own scan or Auctioneer / Auctionator
- `/crank announce` turn the vendor chat note on or off
- `/crank debug` check client version, APIs, price source and the raw Auctioneer values
- `/crank unhide` show every item hidden with Hide this item again (also a button on the options page)
- `/crank reset` forget this character's recipes

## Troubleshooting

- **First, run `/crank selftest`.** It checks the price source, the Auctioneer return values, the windows and templates, the tooltip hook, the options page, the map pin API and (with a profession window open) the recipe data, and prints PASS or FAIL per line. If anything fails, send the output to the developer.
- **No prices** ("No AH prices yet", or a red "no prices yet"): open the auction house, click the CraftRank tab and press Scan auction house, then press Refresh (Auctioneer or Auctionator also work). `/crank debug` shows which price source was found and the raw values it returns.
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

Filters on this tab (the search box, Only profitable and Hide rarely seen are shared with Crafts):

- **Your faction only** is not a setting any more (0.20.0): vendors, trainers and quest givers of the other faction are never listed, pinned or routed to anywhere in CraftRank (neutral ones are fine). An item whose vendors are all of the other faction is hidden. A recipe that only the other faction can teach is left out of the Crafts tab and shown last as "Alliance only" / "Horde only" in the Leveling tab.
- **My continent only** (default off): only vendors on the continent you are on (vendors with an unknown position stay).
- **Min profit** (default 0 = off): hides flips that earn less per item. Type money like `1g 50s`, `30c` or `2g`; a plain number counts as silver (`50` is 50 silver), `0` turns it off.
- **Min listed** (default 0 = off, its own setting, not the Crafts one): hides flips with fewer than that many listed on the AH. Flips without listing data stay.

Bound items and items without an AH price are never listed. When a filter hides everything, the empty list says which one. All four filters also apply to `/crank flips`. They do not apply to the chat note you get when you open a vendor, since you are standing at that vendor.

- Profit: AH market value minus 5% AH cut, minus the vendor price.
- Left-click a flip to put a map pin on its nearest vendor, with the on-screen marker and distance (like a city guard's directions). Click again for the next vendor. If TomTom is installed, it gets a waypoint too. Right-click opens the row menu: Pin vendor, Search the AH (while the auction house is open), Link in chat, Hide this item. Shift-click links the item, Ctrl-click opens the dressing room.
- The tooltip is short: buy, AH after the cut, profit, how many are listed and how often the price addon saw it, the three nearest vendors with zone and distance, and a suggested amount (the stock you saw at your last visit for limited items, otherwise half the sightings, at most 20, or "buy a few and test" when the count is unknown). Check the AH before buying a lot: a high price may sell slowly.
- Vendor positions come from TylesserData (where Forever players saw them) or, if not seen yet, from the classic spawn position.

## Common vendor items

Thread, flux, water and other goods that many vendors sell are not worth naming one vendor for. An item counts as **common** when it has unlimited stock and at least 8 vendors sell it (the data has a clear gap: items sold by 4 to 7 vendors are rare, so 8 keeps the group small and specific). CraftRank then shows the kind of vendor instead, the most frequent title among its sellers (ties go to the kind with more sellers on your continent): "Trade Supplies vendor (nearest: ~200 yd)", or "Trade Supplies vendor" when your position is unknown, or "any of 23 vendors" when no seller has a title. This holds everywhere a vendor is named for a common item: item tooltip, flip tooltip and Vendor column, shopping list, Print to chat and Pin route. The nearest vendor's name only appears in the click hint ("Click: pin the nearest (Name), again: next"). Limited or rare items keep the vendor's name.

In a shopping list, common items never force a stop of their own. A common item joins a planned stop whose vendor also sells it. The others are grouped as "Any Trade Supplies vendor" (or "Any vendor"), pinned at the nearest seller (your faction first, then distance); Pin route treats that group as one stop, and visiting any seller of the items ticks it off.

## Vendor data

Three layers, most trusted first:

1. **Your own visits.** Exact prices, including your reputation discount.
2. **TylesserData** (optional, install it from CurseForge). WoW Forever vendor data collected by players, updated weekly. CraftRank loads it automatically if it is installed.
3. **Bundled snapshot** in `Data/Vendors.lua`: base prices from the classic database, with Forever changes and Forever-only items from TylesserData as of the build date.

Prices from layers 2 and 3 are base prices. With reputation you pay 5 to 20% less, so the real profit is a bit higher.

`Data/Drops.lua` holds where the recipe items drop (459 of the 883 bundled recipe items); rebuild it with `tools/make_drop_data.py <ClassicDB.sql.gz> <TylesserData folder> Data/Recipes.lua Data/Drops.lua` after `make_recipe_data.py`. `Data/Training.lua` holds the profession ranks (what raises the cap to 150, 225, 300: trainer, book or quest, with skill, level, cost and NPCs), the quests that teach recipes and the classic trainers of crafts; rebuild it with `tools/make_training_data.py` after `make_vendor_data.py` and `make_vendor_kinds.py` (they share `tools/factions.py`, which works out the faction of every NPC). `Data/VendorKinds.lua` holds the vendor titles (cMaNGOS `SubName`, TylesserData titles) and the common items with their sellers; rebuild it with `tools/make_vendor_kinds.py`. To refresh the snapshot, run `tools/make_vendor_data.py` with the cMaNGOS classic-db dump and a TylesserData folder (see the script header). `tools/make_recipe_data.py` does the same for `Data/Recipes.lua` (recipe items, trainer costs, the learn skill and the skill thresholds yellow, green and gray that the Leveling tab uses).

## Development: UI preview

`python3 tools/render_preview.py` renders the main window, shopping list, tooltips, options and chat output from sample data into `previews/<branch>/` (HTML plus PNG, needs Python with Pillow and lupa, and Node with Playwright). It is an approximation for spotting layout problems such as clipped or overlapping text: there is no Blizzard art and the font is a stand-in, so real widths differ a little. Check the game for the final look.

## Credits and licenses

- Vendor, recipe item and drop data (loot tables, spawn positions): [cMaNGOS classic-db](https://github.com/cmangos/classic-db), GPL v3 (`licenses/classic-db-LICENSE.md`).
  If you publish CraftRank with the bundled data, publish it under GPL v3 too.
- Forever vendor data, craft spell IDs, trainer costs, factions and dungeon entrances: [TylesserData](https://tylesser.com/tylesserdata/), MIT (`licenses/TylesserData-LICENSE.txt`).
