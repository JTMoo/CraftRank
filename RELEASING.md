# Releasing CraftRank

Two flows. **Beta zips with an installer for testers** (active, built only on request) and **CurseForge** (prepared, not active).

## Beta release (testers, no CurseForge needed)

Workflow: `.github/workflows/beta-release.yml`. It never runs on a push. It runs the addon tests (`tests/test_mock.py`) and the installer tests (`installer/test_installer.py`), then builds the zips with `tools/build_release.py` into `dist/`:

- `CraftRank-<version>-beta.zip`: `CraftRank/` (the addon) + `Install CraftRank (Windows).bat` + `Install-CraftRank.ps1` + `Install CraftRank (Mac).command` + `INSTALL.txt`. **This is the one to send to testers.**
- `CraftRank-<version>.zip`: the addon only (what CurseForge will get later).

`<version>` is the one in `CraftRank.toc`.

1. Bump `## Version:` in `CraftRank.toc` on `develop`, merge `develop` into `main`.
2. Either create a GitHub Release on `main` (Releases, Draft a new release, tag `vX.Y.Z`, Publish): the workflow attaches both zips to the release. Or run it by hand (Actions, "Beta release", Run workflow, optional note): the zips are kept as the workflow artifact `CraftRank-beta` (30 days by default).
3. Send testers the `-beta.zip` (download link from the release). They extract it and double-click the installer for their system.

Locally: `python3 tools/build_release.py` (needs only Python and git), then `python3 installer/test_installer.py`. Both are the same commands CI runs.

The installers are plain, readable scripts (no compiled or signed binaries, no network, no telemetry, no admin rights unless the user chooses "Run as administrator"). They find the WoW folders (default places, all drives, Battle.net registry entries, `/Applications` on Mac), preselect `_forever_` (WoW Forever), copy the addon to `<client>/Interface/AddOns/CraftRank`, keep the previous copy as `CraftRank.bak` and never touch `WTF`. Testers will see a SmartScreen (Windows) or Gatekeeper (Mac, use right-click, Open) warning because the files are unsigned: `INSTALL.txt` says so. Checked on Linux only (fake folder trees, `pwsh` for the PowerShell script); a real Windows and Mac run is still worth doing once per change to the scripts.

When the addon is on CurseForge, testers can use the CurseForge app and this flow can stay as a fallback.

# CurseForge release

Status: **prepared, not active.** Nothing runs on GitHub or CurseForge until the steps under "Activate" are done.

## Branches

- `main`: released state only. Every release is a `vX.Y.Z` tag on `main`.
- `develop`: day-to-day work. Merge `develop` into `main` when a version is ready.

## What is prepared

- `.pkgmeta`: package folder name and the dev-only files left out of the zip (`tests`, `tools`, `installer`, `CLAUDE.md`, ...). `tools/build_release.py` reads the same list for the beta zips.
- `.github/workflows/release.yml.disabled`: the release workflow (BigWigs packager). The `.disabled` ending makes GitHub ignore it.

## Activate (one time)

1. Create the project on CurseForge (author console, new World of Warcraft addon). Note the **project ID**.
2. Check which game version CurseForge offers for WoW Forever. The TOC says `Interface: 16001`. If the packager cannot map that, add `-g <version>` to `args` in the workflow (or tag the first upload by hand).
3. Create a CurseForge API token (CurseForge account, API tokens) and store it as the repository secret `CF_API_KEY` (GitHub: Settings, Secrets and variables, Actions).
4. Add `## X-Curse-Project-ID: <id>` to `CraftRank.toc`.
5. Enable the workflow: rename `.github/workflows/release.yml.disabled` to `release.yml` and push.
6. Test without uploading: Actions tab, "Release", "Run workflow". It builds the zip with `-d` (no upload) and attaches it. Check the zip contents.

## Release a version

1. Bump `## Version:` in `CraftRank.toc` on `develop`, merge `develop` into `main`.
2. Tag and push: `git tag v0.12.0 && git push origin v0.12.0` (the tag must match the TOC version and sit on `main`, the workflow checks both).
3. The workflow uploads the zip to CurseForge and creates a GitHub release. CurseForge reviews new projects and files before they go public.

## Deactivate

Rename `release.yml` back to `release.yml.disabled`.

## Notes

- The bundled data is derived from cMaNGOS classic-db (GPL-3), so the addon is published as GPL-3. Keep `licenses/` in the package and the credits in the TOC and README.
- The changelog on CurseForge is generated from commit messages by the packager.
