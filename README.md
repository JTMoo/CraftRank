# <img src="docs/logo/logo-512.png" width="40" align="top" alt=""> CraftRank

WoW Forever addon: ranks your crafts, vendor flips and profession leveling by profit, from its own auction house scan (or Auctioneer / Auctionator).

## Install

- Download `CraftRank-<version>-beta.zip` from [Releases](../../releases), extract it and double-click the installer for your system (Windows `.bat`, Mac `.command`, first time right-click, Open). Then restart WoW or `/reload`.
- By hand: copy the `CraftRank` folder to `World of Warcraft/_forever_/Interface/AddOns`.

## Getting started

- Open CraftRank with `/crank` or the minimap button. A short guided tour starts the first time (replay: the **?** button or `/crank tour`).
- Open the auction house, click its **CraftRank** tab and press **Scan auction house** (or tick **Auto-scan when the AH opens** there to have it scan by itself).
- Open each profession window once so your recipes are read.
- Tabs: **Crafts** (click a row for its shopping list, right-click for a menu), **Vendor flips**, **Leveling** (plan a profession to a target skill), **Cooldowns** (Transmutes, Mooncloth, Salt Shaker by profit per day).

More: [usage](docs/USAGE.md), [click map](docs/CLICKMAP.md), [market numbers](docs/MARKET.md), [data](docs/DATA.md), [changelog](CHANGELOG.md).

## Commands

| Command | Does |
| --- | --- |
| `/crank` | toggle the window |
| `/crank help` | list all commands |
| `/crank top 10`, `/crank flips 10` | print the best crafts or flips |
| `/crank level [skill]` | open the Leveling tab |
| `/crank cooldowns` | open the Cooldowns tab |
| `/crank settings`, `/crank options` | filters panel, options page |
| `/crank selftest`, `/crank debug` | check the addon against this client |

## Contributing

Branches: `feature/*` merge into `develop`, `main` is releases only (every push to `main` publishes a release, see [RELEASING.md](RELEASING.md)). Run `python3 tests/test_mock.py` (needs `pip install lupa pillow`) before a pull request. Developer notes are in [CLAUDE.md](CLAUDE.md).

## License and credits

GPL v3. Data: [cMaNGOS classic-db](https://github.com/cmangos/classic-db) (GPL v3) and [TylesserData](https://tylesser.com/tylesserdata/) (MIT); licenses in `licenses/`.
