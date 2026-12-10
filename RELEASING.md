# Releasing CraftRank

Two flows. **GitHub releases with installers for testers** (active, automatic on every push to `main`) and **CurseForge** (prepared, not active).

## GitHub release (testers, no CurseForge needed)

Workflow: `.github/workflows/release.yml`. Every push to `main` (and a manual run from `main`) does this:

1. Runs the addon tests (`tests/test_mock.py`) and the installer tests (`installer/test_installer.py`).
2. Reads the version from `CraftRank.toc`.
3. Release `v<version>` exists and has files: it does nothing and logs "the version was not bumped".
4. Release exists but has no files (made by hand, or an earlier run failed after creating it): fills in the notes and uploads the zips.
5. Otherwise creates the tag `v<version>` on the pushed commit and the release "CraftRank <version>" (marked prerelease while the version is below 1.0.0).

The notes (`tools/release_notes.py`) are the `## <version>` section of `CHANGELOG.md`, the install lines, and a collapsible list "Commits since v<previous>" (`git log v<previous>..HEAD --no-merges`, previous = the highest older `v*` tag), so they cover everything since the previous release, not only the merge commit. A version without a CHANGELOG section fails the run before anything is created.

The zips come from `tools/build_release.py` into `dist/`:

- `CraftRank-<version>-beta.zip`: `CraftRank/` (the addon) + `Install CraftRank (Windows).bat` + `Install-CraftRank.ps1` + `Install CraftRank (Mac).command` + `INSTALL.txt`. **This is the one to send to testers.**
- `CraftRank-<version>.zip`: the addon only (what CurseForge will get later).

They are checked before upload (`python3 tools/build_release.py --verify`, the same check runs locally after a build): `CraftRank/CraftRank.toc` with the right version, every file the `.toc` lists is in the zip, no `tests/`, `tools/`, `previews/`, `docs/`, `.github/`, `installer/` or developer notes in `CraftRank/`, the installers only in the `-beta` zip, the `.command` executable. Any failure stops the run.

### To release

1. On `develop`: bump `## Version:` in `CraftRank.toc` and rename the `Unreleased` section of `CHANGELOG.md` to the new version with the date (every change to behaviour already added its line there).
2. Merge `develop` into `main`. The workflow does the rest: tests, zips, tag, release.
3. Send testers the `-beta.zip` from the release page. They extract it and double-click the installer for their system.

A push to `main` without a version bump publishes nothing (step 3 above). Running the workflow by hand from another branch, or with "Dry run" ticked, builds and verifies only and keeps the zips as the workflow artifact `CraftRank-release-zips`. If the tag of an empty release points at an older commit, the workflow moves the tag to the pushed commit (the zips are built from it) and says so as a warning.

Locally: `pip install lupa pillow` (and `fonts-dejavu-core` on Debian or Ubuntu: the UI audit in the tests measures text with DejaVu), then `python3 tests/test_mock.py`, `python3 installer/test_installer.py`, `python3 tools/build_release.py` (builds and verifies), `python3 tools/release_notes.py` (prints the notes). The CI runs the same commands.

The installers are plain, readable scripts (no compiled or signed binaries, no network, no telemetry, no admin rights unless the user chooses "Run as administrator"). They find the WoW folders (default places, all drives, Battle.net registry entries, `/Applications` on Mac), preselect `_forever_` (WoW Forever), copy the addon to `<client>/Interface/AddOns/CraftRank`, keep the previous copy as `CraftRank.bak` and never touch `WTF`. Testers will see a SmartScreen (Windows) or Gatekeeper (Mac, use right-click, Open) warning because the files are unsigned: `INSTALL.txt` says so. Checked on Linux only (fake folder trees, `pwsh` for the PowerShell script); a real Windows and Mac run is still worth doing once per change to the scripts.

When the addon is on CurseForge, testers can use the CurseForge app and this flow can stay as a fallback.

# CurseForge release

Status: **prepared, not active.** Nothing runs on GitHub or CurseForge until the steps under "Activate" are done.

## Branches

- `main`: released state only. Every release is a `vX.Y.Z` tag on `main`.
- `develop`: day-to-day work. Merge `develop` into `main` when a version is ready.

## What is prepared

- `.pkgmeta`: package folder name and the dev-only files left out of the zip (`tests`, `tools`, `installer`, `CLAUDE.md`, ...). `tools/build_release.py` reads the same list for the beta zips.
- `.github/workflows/curseforge.yml.disabled`: the CurseForge workflow (BigWigs packager). The `.disabled` ending makes GitHub ignore it. It is not `release.yml`: that name is the GitHub release workflow above.

## Activate (one time)

1. Create the project on CurseForge (author console, new World of Warcraft addon). Note the **project ID**.
2. Check which game version CurseForge offers for WoW Forever. The TOC says `Interface: 16001`. If the packager cannot map that, add `-g <version>` to `args` in the workflow (or tag the first upload by hand).
3. Create a CurseForge API token (CurseForge account, API tokens) and store it as the repository secret `CF_API_KEY` (GitHub: Settings, Secrets and variables, Actions).
4. Add `## X-Curse-Project-ID: <id>` to `CraftRank.toc`.
5. Enable the workflow: rename `.github/workflows/curseforge.yml.disabled` to `curseforge.yml` and push. Note: a tag made by `release.yml` uses `GITHUB_TOKEN`, and GitHub does not start workflows from events made with that token, so the CurseForge workflow would not run for it. Switch its trigger to a manual run or give the release job a personal access token before relying on it.
   Its "Tag must be on main" and tag-pattern triggers expect a hand-pushed tag.
6. Test without uploading: Actions tab, "CurseForge release", "Run workflow". It builds the zip with `-d` (no upload) and attaches it. Check the zip contents.

## Release a version (CurseForge)

Once active: the tag `vX.Y.Z` that `release.yml` creates is the one CurseForge packages (see the note under Activate), the tag must match the TOC version and sit on `main` (the workflow checks both). CurseForge reviews new projects and files before they go public.

## Deactivate

Rename `curseforge.yml` back to `curseforge.yml.disabled`.

## Notes

- The bundled data is derived from cMaNGOS classic-db (GPL-3), so the addon is published as GPL-3. Keep `licenses/` in the package and the credits in the TOC and README.
- The changelog on CurseForge is generated from commit messages by the packager.
