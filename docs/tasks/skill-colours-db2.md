# Task: exact skill colour edges from SkillLineAbility (wago.tools)

Branch: `fix/skill-colours` (commits on top of v0.25.1, not released). Read `CLAUDE.md` first, especially the
`Data/SkillColors.lua` entry and `ns.SkillColors` in `Leveling.lua`. Needs network access to `wago.tools`.

Goal: bundle the exact profession skill colour edges (yellow, green, gray) for every craft from the game's own data
table SkillLineAbility, so the Leveling tab and shopping lists no longer rely on estimates.

1. Find the WoW Forever build on wago.tools (client 1.60.1, Interface 16001; check https://wago.tools/api/builds for
   the product). Download `https://wago.tools/db2/SkillLineAbility/csv?build=<that build>`. If there is no Forever
   build, STOP and report: do not use a Classic Era table instead without asking.
2. Confirm the columns against facts before trusting them: `Spell` = the craft spell ID (the client's recipeID, same
   keys as `ns.recipeDB.all`), `TrivialSkillLineRankLow` = yellow, `TrivialSkillLineRankHigh` = gray,
   `MinSkillLineRank` = learn skill. Check every proven edge in `Data/SkillColors.lua` (`S[...]` = yellow, green, gray)
   and every range in `B[...]` against the table, and work out whether green = floor or round of (yellow + gray) / 2
   from the proven green edges. Report the agreement numbers. If proven edges disagree in more than a handful of
   cases, stop and report.
3. Extend `tools/make_skill_data.py` with an optional `--db2 <SkillLineAbility.csv>` input: write exact edges into
   `skill[]` for every craft the table has (keep `bounds[]` for crafts it lacks), plus a header line naming the build.
   Regenerate `Data/SkillColors.lua`. Optionally report how `MinSkillLineRank` compares with the learn skills in
   `Data/Recipes.lua` (do not change `Recipes.lua`).
4. `ns.SkillColors` already treats `skill[]` as proven edges, so the addon should need no logic change; adjust only if
   the numbers say so. Own sightings (`colorSeen`, `colorGray`) still win on conflict.
5. Keep everything green: `python3 tests/test_mock.py` (`pip install lupa pillow`, `fonts-dejavu-core`),
   `python3 tools/audit_ui.py`. Update the asserts on the `Data/SkillColors.lua` counts, `docs/DATA.md` (source, build,
   rebuild command, credit wago.tools), `docs/USAGE.md` (Skill-up chance paragraph), `CLAUDE.md` (the
   `Data/SkillColors.lua` entry; remove the "not reachable" notes) and `CHANGELOG.md` under `## Unreleased`.
   Style: concise, no em dashes.
6. Delete this file when done. Commit on `fix/skill-colours` and push the branch. Do not merge to `develop` or `main`
   and do not bump the version: report the agreement numbers and what changed, and wait for approval to release.
