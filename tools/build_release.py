#!/usr/bin/env python3
"""Build the release zips into dist/ (git-ignored).

    python3 tools/build_release.py [--out dist]

  dist/CraftRank-<version>.zip        the addon only: CraftRank/ (what CurseForge will get later)
  dist/CraftRank-<version>-beta.zip   for testers: CraftRank/ + the two installers + INSTALL.txt

<version> is read from CraftRank.toc (the only place it lives). The addon files are the git-tracked
files minus the `ignore:` list of .pkgmeta (tests, tools, docs for developers, ...), so both zips
match what the packager would ship. The installer scripts sit at the top level of the beta zip;
the .command file is stored with the Unix executable bit so double-click works on macOS.
Line endings are fixed on the way in (CRLF for .bat/.ps1, LF for .command), whatever git checked out.
Zips are reproducible: same files give the same bytes (timestamps come from the last commit).
"""
import argparse
import fnmatch
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INSTALLER = ROOT / "installer"
ADDON_DIR = "CraftRank"

# Never part of the addon, whatever .pkgmeta says.
ALWAYS_EXCLUDE = [".git", ".pkgmeta", "dist", "previews", "installer", "__pycache__", "*.pyc", "*.zip"]

# (file in installer/, line ending to force) for the beta zip's top level.
INSTALLER_FILES = [
    ("Install CraftRank (Windows).bat", "crlf", 0o644),
    ("Install-CraftRank.ps1", "crlf", 0o644),
    ("Install CraftRank (Mac).command", "lf", 0o755),
    ("INSTALL.txt", "lf", 0o644),
]


def toc_version() -> str:
    for line in (ROOT / "CraftRank.toc").read_text(encoding="utf-8").splitlines():
        m = re.match(r"##\s*Version:\s*(\S+)", line)
        if m:
            return m.group(1)
    sys.exit("No '## Version:' line in CraftRank.toc")


def pkgmeta_ignores() -> list:
    """The entries under `ignore:` in .pkgmeta."""
    out, inside = [], False
    for line in (ROOT / ".pkgmeta").read_text(encoding="utf-8").splitlines():
        if re.match(r"^ignore:\s*$", line):
            inside = True
        elif inside and re.match(r"^\s+-\s+(.+?)\s*$", line):
            out.append(re.match(r"^\s+-\s+(.+?)\s*$", line).group(1))
        elif inside and line.strip() and not line.lstrip().startswith("#"):
            inside = False
    return out


def excluded(rel: str, patterns: list) -> bool:
    parts = rel.split("/")
    for pat in patterns:
        pat = pat.rstrip("/")
        if any(fnmatch.fnmatch(p, pat) for p in parts) or fnmatch.fnmatch(rel, pat):
            return True
    return False


def tracked_files() -> list:
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
        files = [f for f in out.decode("utf-8").split("\0") if f]
        if files:
            return [f for f in files if (ROOT / f).is_file()]
    except (OSError, subprocess.CalledProcessError):
        pass
    return [p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()]


def addon_files() -> list:
    patterns = pkgmeta_ignores() + ALWAYS_EXCLUDE
    return sorted(f for f in tracked_files() if not excluded(f, patterns))


def zip_time() -> tuple:
    """Timestamp of the last commit (reproducible zips); ZIP needs 1980 or later."""
    try:
        ts = subprocess.run(["git", "log", "-1", "--format=%ct"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        import time
        t = time.gmtime(int(ts))
        return (max(t.tm_year, 1980), t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec - t.tm_sec % 2)
    except (OSError, ValueError, subprocess.CalledProcessError):
        return (2020, 1, 1, 0, 0, 0)


def fix_eol(data: bytes, eol: str) -> bytes:
    data = data.replace(b"\r\n", b"\n")
    return data.replace(b"\n", b"\r\n") if eol == "crlf" else data


def add(z: zipfile.ZipFile, name: str, data: bytes, mode: int, when: tuple) -> None:
    info = zipfile.ZipInfo(name, when)
    info.create_system = 3  # Unix, so external_attr carries the permission bits
    info.external_attr = (0o100000 | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data)


def build(out_dir: Path) -> list:
    version = toc_version()
    files = addon_files()
    if "CraftRank.toc" not in files:
        sys.exit("CraftRank.toc is not among the addon files")
    when = zip_time()
    out_dir.mkdir(parents=True, exist_ok=True)
    plain = out_dir / f"CraftRank-{version}.zip"
    beta = out_dir / f"CraftRank-{version}-beta.zip"

    for path, with_installer in ((plain, False), (beta, True)):
        with zipfile.ZipFile(path, "w") as z:
            if with_installer:
                for name, eol, mode in INSTALLER_FILES:
                    add(z, name, fix_eol((INSTALLER / name).read_bytes(), eol), mode, when)
            for f in files:
                add(z, f"{ADDON_DIR}/{f}", (ROOT / f).read_bytes(), 0o644, when)
        verify(path, with_installer, version)
    return [plain, beta]


def verify(path: Path, with_installer: bool, version: str) -> None:
    with zipfile.ZipFile(path) as z:
        if z.testzip():
            sys.exit(f"{path}: corrupt zip")
        names = z.namelist()
        info = {i.filename: i for i in z.infolist()}
        toc = z.read(f"{ADDON_DIR}/CraftRank.toc").decode("utf-8")
        if not re.search(rf"^##\s*Version:\s*{re.escape(version)}\s*$", toc, re.M):
            sys.exit(f"{path}: toc version mismatch")
        bad = [n for n in names if not n.startswith(f"{ADDON_DIR}/") and not (with_installer and n in {x[0] for x in INSTALLER_FILES})]
        if bad:
            sys.exit(f"{path}: unexpected top-level entries {bad}")
        for n in names:
            if re.search(r"(^|/)(tests|tools|installer|previews|dist|\.github|\.git)(/|$)|CLAUDE\.md|RELEASING\.md", n):
                sys.exit(f"{path}: developer file in the zip: {n}")
        if with_installer:
            cmd = info["Install CraftRank (Mac).command"]
            if (cmd.external_attr >> 16) & 0o111 != 0o111:
                sys.exit(f"{path}: .command is not executable")
            if b"\r" in z.read(cmd.filename):
                sys.exit(f"{path}: .command has CRLF line endings")
            for n in ("Install CraftRank (Windows).bat", "Install-CraftRank.ps1"):
                if b"\r\n" not in z.read(n):
                    sys.exit(f"{path}: {n} is not CRLF")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "dist"), help="output folder (default: dist/)")
    args = ap.parse_args()
    for p in build(Path(args.out)):
        print(f"{p}  ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
