# Releasing CraftRank to CurseForge

Status: **prepared, not active.** Nothing runs on GitHub or CurseForge until the steps under "Activate" are done.

## Branches

- `main`: released state only. Every release is a `vX.Y.Z` tag on `main`.
- `develop`: day-to-day work. Merge `develop` into `main` when a version is ready.

## What is prepared

- `.pkgmeta`: package folder name and the dev-only files left out of the zip (`tests`, `tools`, `CLAUDE.md`, ...).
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
