#!/usr/bin/env python3
"""Uploads the addon zip of a version to CurseForge (the release workflow runs it after the GitHub release).

  python3 tools/curseforge_upload.py --version 0.27.0                upload dist/CraftRank-0.27.0.zip
  python3 tools/curseforge_upload.py --version 0.27.0 --check        only look up the game version, upload nothing

The API token comes from the environment variable CF_API_KEY (a repository secret in GitHub Actions; never commit it).
The project ID is `## X-Curse-Project-ID` in CraftRank.toc. Release type: beta below 1.0.0, release from 1.0.0 on
(the same rule as the GitHub prerelease flag); --release-type overrides it. The changelog is the version's section of
CHANGELOG.md. The game version is looked up by name (GAME_VERSION, or --game-version); CF_GAME_VERSION_ID skips the
lookup when CurseForge's list ever becomes ambiguous.
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from release_notes import changelog_section, toc_version, vtuple  # noqa: E402

API = "https://wow.curseforge.com/api"
GAME_VERSION = "1.60.1"  # WoW Forever, client 1.60.1 (Interface 16001)
AGENT = "CraftRank-release-script"


def toc_field(name: str) -> str:
    text = (ROOT / "CraftRank.toc").read_text(encoding="utf-8")
    m = re.search(r"^## %s:\s*(.+?)\s*$" % re.escape(name), text, re.M)
    return m.group(1) if m else ""


def request(path: str, token: str, data: bytes = None, content_type: str = None):
    req = urllib.request.Request(API + path, data=data, method="POST" if data else "GET")
    req.add_header("X-Api-Token", token)
    req.add_header("User-Agent", AGENT)
    if content_type:
        req.add_header("Content-Type", content_type)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:2000]
        sys.exit(f"CurseForge answered {e.code} for {path}: {body}")
    except urllib.error.URLError as e:
        sys.exit(f"Could not reach CurseForge ({API}{path}): {e.reason}")


def game_version_id(token: str, name: str) -> int:
    if os.environ.get("CF_GAME_VERSION_ID"):
        return int(os.environ["CF_GAME_VERSION_ID"])
    versions = request("/game/versions", token)
    found = [v for v in versions if str(v.get("name")) == name]
    if len(found) > 1:
        # the same number under several game flavours: keep the one whose type is WoW Forever
        types = {t["id"]: t for t in request("/game/version-types", token)}
        forever = [v for v in found
                   if "forever" in (str(types.get(v.get("gameVersionTypeID"), {}).get("name", ""))
                                    + str(types.get(v.get("gameVersionTypeID"), {}).get("slug", ""))).lower()]
        if len(forever) == 1:
            found = forever
    if len(found) != 1:
        near = sorted({str(v.get("name")) for v in versions if str(v.get("name")).startswith(name.split(".")[0] + ".")})
        detail = "; ".join("id %s type %s" % (v.get("id"), v.get("gameVersionTypeID")) for v in found)
        sys.exit(f"Game version '{name}': {len(found)} matches on CurseForge ({detail or 'none'}). "
                 f"Similar names: {', '.join(near[:40]) or 'none'}. Set CF_GAME_VERSION_ID to the right id.")
    print(f"Game version {name}: id {found[0]['id']} (type {found[0].get('gameVersionTypeID')})")
    return int(found[0]["id"])


def multipart(fields: dict, file_field: str, file_path: Path):
    boundary = uuid.uuid4().hex
    out = bytearray()
    for key, value in fields.items():
        out += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{key}\"\r\n\r\n".encode()
        out += value.encode("utf-8") + b"\r\n"
    out += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; filename=\"{file_path.name}\"\r\n"
            "Content-Type: application/zip\r\n\r\n").encode()
    out += file_path.read_bytes() + b"\r\n" + f"--{boundary}--\r\n".encode()
    return bytes(out), f"multipart/form-data; boundary={boundary}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default=None, help="default: the version in CraftRank.toc")
    ap.add_argument("--zip", default=None, help="default: dist/CraftRank-<version>.zip")
    ap.add_argument("--game-version", default=GAME_VERSION)
    ap.add_argument("--release-type", choices=["alpha", "beta", "release"], default=None)
    ap.add_argument("--check", action="store_true", help="look up the project and game version only, upload nothing")
    args = ap.parse_args()

    token = os.environ.get("CF_API_KEY", "").strip()
    if not token:
        sys.exit("CF_API_KEY is not set (GitHub: Settings, Secrets and variables, Actions).")
    project = toc_field("X-Curse-Project-ID")
    if not project.isdigit():
        sys.exit("CraftRank.toc has no '## X-Curse-Project-ID: <number>' line.")
    version = args.version or toc_version()
    zip_path = Path(args.zip) if args.zip else ROOT / "dist" / f"CraftRank-{version}.zip"
    major = (vtuple(version) or (0,))[0]
    release_type = args.release_type or ("beta" if major < 1 else "release")
    changelog = changelog_section(version)

    gv = game_version_id(token, args.game_version)
    print(f"Project {project}, CraftRank {version}, {release_type}, file {zip_path.name}")
    if args.check:
        print("Check only: nothing uploaded.")
        return
    if not zip_path.is_file():
        sys.exit(f"{zip_path} does not exist (run tools/build_release.py first).")
    metadata = {
        "changelog": changelog,
        "changelogType": "markdown",
        "displayName": f"CraftRank {version}",
        "gameVersions": [gv],
        "releaseType": release_type,
    }
    body, ctype = multipart({"metadata": json.dumps(metadata)}, "file", zip_path)
    answer = request(f"/projects/{project}/upload-file", token, body, ctype)
    print(f"Uploaded to CurseForge: file id {answer.get('id') if isinstance(answer, dict) else answer}")


if __name__ == "__main__":
    main()
