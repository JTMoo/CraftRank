# Releasing CraftRank

Two outputs from one workflow, both automatic on every push to `main` with a new version: **GitHub releases with installers for testers** and **CurseForge**.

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
- `CraftRank-<version>.zip`: the addon only (the file CurseForge gets).

They are checked before upload (`python3 tools/build_release.py --verify`, the same check runs locally after a build): `CraftRank/CraftRank.toc` with the right version, every file the `.toc` lists is in the zip, no `tests/`, `tools/`, `previews/`, `docs/`, `.github/`, `installer/` or developer notes in `CraftRank/`, the installers only in the `-beta` zip, the `.command` executable. Any failure stops the run.

### To release

1. On `develop`: bump `## Version:` in `CraftRank.toc` and rename the `Unreleased` section of `CHANGELOG.md` to the new version with the date (every change to behaviour already added its line there).
2. Merge `develop` into `main`. The workflow does the rest: tests, zips, tag, release.
3. Send testers the `-beta.zip` from the release page. They extract it and double-click the installer for their system.

A push to `main` without a version bump publishes nothing (step 3 above). Running the workflow by hand from another branch, or with "Dry run" ticked, builds and verifies only and keeps the zips as the workflow artifact `CraftRank-release-zips`. If the tag of an empty release points at an older commit, the workflow moves the tag to the pushed commit (the zips are built from it) and says so as a warning.

Locally: `pip install lupa pillow` (and `fonts-dejavu-core` on Debian or Ubuntu: the UI audit in the tests measures text with DejaVu), then `python3 tests/test_mock.py`, `python3 installer/test_installer.py`, `python3 tools/build_release.py` (builds and verifies), `python3 tools/release_notes.py` (prints the notes). The CI runs the same commands.

The installers are plain, readable scripts (no compiled or signed binaries, no network, no telemetry, no admin rights unless the user chooses "Run as administrator"). They find the WoW folders (default places, all drives, Battle.net registry entries, `/Applications` on Mac), preselect `_forever_` (WoW Forever), copy the addon to `<client>/Interface/AddOns/CraftRank`, keep the previous copy as `CraftRank.bak` and never touch `WTF`. Testers will see a SmartScreen (Windows) or Gatekeeper (Mac, use right-click, Open) warning because the files are unsigned: `INSTALL.txt` says so. Checked on Linux only (fake folder trees, `pwsh` for the PowerShell script); a real Windows and Mac run is still worth doing once per change to the scripts.

The addon is on CurseForge too (below): testers can use the CurseForge app (beta files on), and these zips stay as the way without it.

# CurseForge release

Status: **active.** The release workflow above also uploads to CurseForge, so a version reaches both with one push to `main`.

- What: `CraftRank-<version>.zip` (the addon only, no installers), display name `CraftRank <version>`, changelog = the version's section of `CHANGELOG.md`, game version `1.60.1` (WoW Forever).
- Release type: **beta** below 1.0.0, **release** from 1.0.0 on (same rule as the GitHub prerelease flag). CurseForge app users only get beta files when they opt in.
- When: only when the workflow creates or fills a GitHub release. A push without a version bump uploads nothing.
- Script: `tools/curseforge_upload.py` (`--check` looks up the project and game version without uploading; the workflow runs that on dry runs and on branches other than `main`).
- Setup (done): project ID `1869170` in `CraftRank.toc` (`## X-Curse-Project-ID`), API token as the repository secret `CF_API_KEY` (GitHub: Settings, Secrets and variables, Actions). Never commit the token.
- If the upload step fails, the GitHub release still exists, so the next push skips it. Fix the cause, then Actions, "Release", Run workflow from `main` with **curseforge** ticked: it uploads that version to CurseForge only.
- If CurseForge lists `1.60.1` under more than one game type and the script cannot pick the WoW Forever one, it stops and names the candidates: set the repository variable `CF_GAME_VERSION_ID` (Settings, Secrets and variables, Actions, Variables) to the right id.
- CurseForge reviews new files before they go public.

## Branches

- `main`: released state only. Every release is a `vX.Y.Z` tag on `main`.
- `develop`: day-to-day work. Merge `develop` into `main` when a version is ready.
- `.pkgmeta` lists the dev-only files left out of the zips (`tests`, `tools`, `installer`, `docs`, `CLAUDE.md`, ...); `tools/build_release.py` reads it.

## Notes

- The bundled data is derived from cMaNGOS classic-db (GPL-3), so the addon is published as GPL-3. Keep `licenses/` in the package and the credits in the TOC and README.
