#!/usr/bin/env python3
"""Writes the GitHub release notes for a version to stdout (the release workflow uses it, and so can you).

    python3 tools/release_notes.py [--version 0.21.0] [--ref HEAD] [--prev v0.12.0]

Body, in this order:
  1. the section "## <version>" of CHANGELOG.md (the script exits 1 when there is none: add it before releasing),
  2. the install lines,
  3. a collapsible "Commits since v<previous>" list: `git log v<prev>..<ref> --no-merges --pretty='- %s'`.

<previous> is the highest v<major>.<minor>.<patch> tag below <version> that is an ancestor of <ref>
(--prev overrides it), so the notes cover everything since the previous release, not just the last merge.
Needs the tags and the full history (the workflow checks out with fetch-depth 0).
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_COMMITS = 500  # a release body is limited to 125000 characters


def git(*args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def toc_version() -> str:
    for line in (ROOT / "CraftRank.toc").read_text(encoding="utf-8").splitlines():
        m = re.match(r"##\s*Version:\s*(\S+)", line)
        if m:
            return m.group(1)
    sys.exit("No '## Version:' line in CraftRank.toc")


def vtuple(text: str):
    m = re.match(r"v?(\d+)\.(\d+)\.(\d+)", text)
    return tuple(int(x) for x in m.groups()) if m else None


def changelog_section(version: str) -> str:
    """The text under '## <version>' (also '## [<version>]', '## v<version>', with a date after it)."""
    lines = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    head = re.compile(r"^##\s+\[?v?%s\]?(\s.*)?$" % re.escape(version))
    out, inside = [], False
    for line in lines:
        if inside and line.startswith("## "):
            break
        if inside:
            out.append(line)
        elif head.match(line):
            inside = True
    text = "\n".join(out).strip()
    if not inside:
        sys.exit(f"CHANGELOG.md has no '## {version}' section. Add one (or rename 'Unreleased') before releasing.")
    if not text:
        sys.exit(f"The '## {version}' section of CHANGELOG.md is empty.")
    return escape_tags(text)


def escape_tags(text: str) -> str:
    """Escape < and > outside `code` spans: a bare <word> is read as an HTML tag by GitHub."""
    parts = re.split(r"(`[^`\n]*`)", text)
    return "".join(p if p.startswith("`") else p.replace("<", "&lt;").replace(">", "&gt;") for p in parts)


def previous_tag(version: str, ref: str):
    cur = vtuple(version)
    best = None
    for tag in git("tag", "--list", "v*").split():
        t = vtuple(tag)
        if t is None or cur is None or t >= cur:
            continue
        if subprocess.run(["git", "merge-base", "--is-ancestor", tag, ref], cwd=ROOT).returncode != 0:
            continue
        if best is None or t > best[0]:
            best = (t, tag)
    return best[1] if best else None


def commit_lines(prev, ref: str) -> list:
    rng = f"{prev}..{ref}" if prev else ref
    lines = git("log", rng, "--no-merges", "--pretty=- %s").splitlines()
    # GitHub drops unknown tags such as <kind>: escape the angle brackets of a subject
    return [l.replace("<", "&lt;").replace(">", "&gt;") for l in lines if l.strip()]


def notes(version: str, ref: str, prev) -> str:
    parts = [changelog_section(version), ""]
    parts += [
        f"**Install:** download `CraftRank-{version}-beta.zip` (with installers for Windows and Mac), extract it and "
        "double-click the installer for your system (Mac, first time: right-click, Open). "
        f"Or download `CraftRank-{version}.zip` and copy the `CraftRank` folder into "
        "`World of Warcraft/_forever_/Interface/AddOns`.",
        "",
    ]
    commits = commit_lines(prev, ref)
    if commits:
        shown = commits[:MAX_COMMITS]
        title = f"Commits since {prev}" if prev else "Commits"
        parts += [f"<details><summary>{title} ({len(commits)})</summary>", ""] + shown
        if len(commits) > len(shown):
            parts.append(f"- ... and {len(commits) - len(shown)} more")
        parts += ["", "</details>", ""]
    return "\n".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default=None, help="default: the version in CraftRank.toc")
    ap.add_argument("--ref", default="HEAD", help="the commit the release is built from (default HEAD)")
    ap.add_argument("--prev", default=None, help="previous release tag (default: the highest older v-tag below the ref)")
    args = ap.parse_args()
    version = args.version or toc_version()
    prev = args.prev or previous_tag(version, args.ref)
    sys.stdout.write(notes(version, args.ref, prev))


if __name__ == "__main__":
    main()
