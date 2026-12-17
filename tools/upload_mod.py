#!/usr/bin/env python3
"""Upload mod release zips to the Factorio mod portal.

    FACTORIO_API_KEY=... python3 tools/upload_mod.py <zip> [<zip> ...] [--dry-run]

Zips are uploaded in the order given (for the fabricator: the Factorio 2.0 zip, then the 2.1 zip). The mod name and
version come from each zip's info.json. A mod already on the portal gets a new release; a mod that is not there yet is
published, with its folder's README as the description (relative links pointed at GitHub), the repository as its
source, and the MIT licence if its folder has an MIT LICENSE file. After an upload, a mod whose portal source link
is not its folder in this repository has it corrected (this needs the key's "ModPortal: Edit Mods" usage; without
it the script says so and carries on). A version the portal already has is refused, so
bump the version first (see Versions in the README).

The API key comes from https://factorio.com/profile ("API keys"); it needs the "ModPortal: Upload Mods" usage, and
"ModPortal: Publish Mods" for a mod's first upload. It is read from FACTORIO_API_KEY (or MOD_UPLOAD_API_KEY), or else
from ~/.config/factorio-mod-portal/api-key (outside the repository, readable only by you), and never printed.
"""
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path

import requests

PORTAL = "https://mods.factorio.com"
REPO = Path(__file__).resolve().parent.parent
GITHUB = "https://github.com/StephenFluin/stephens-factorio-mods"
RAW = "https://raw.githubusercontent.com/StephenFluin/stephens-factorio-mods/main"
KEY_FILE = Path.home() / ".config" / "factorio-mod-portal" / "api-key"
CATEGORY = {"industrial-minecraft": "overhaul"}   # portal category for a first publish; others are "content"
IMAGE = re.compile(r"\.(png|jpe?g|gif|webp)$", re.I)


def read_info(zip_path):
    with zipfile.ZipFile(zip_path) as z:
        name = next(n for n in z.namelist() if n.count("/") == 1 and n.endswith("/info.json"))
        return json.loads(z.read(name))


def portal_releases(name):
    """The versions the portal has for a mod, or None if the mod is not on the portal."""
    response = requests.get(f"{PORTAL}/api/mods/{name}", params={"fresh": time.time()}, timeout=30)   # skip the CDN cache
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return {release["version"] for release in response.json().get("releases", [])}


def portal_description(folder):
    """The mod's README, with links relative to its folder pointed at the repository on GitHub."""
    text = (folder / "README.md").read_text()

    def absolute(match):
        label, target = match.group(1), match.group(2)
        if re.match(r"[a-z]+:|#", target):
            return match.group(0)
        path = (folder / target).resolve().relative_to(REPO).as_posix()
        if IMAGE.search(path):
            url = f"{RAW}/{path}"
        else:
            url = f"{GITHUB}/{'tree' if (REPO / path).is_dir() else 'blob'}/main/{path}"
        return f"[{label}]({url})"

    return re.sub(r"\[([^\]]*)\]\(([^)\s]+)\)", absolute, text)


def fix_source_url(name, headers):
    """Point the mod's portal source link at its folder in this repository."""
    want = f"{GITHUB}/tree/main/{name}"
    have = requests.get(f"{PORTAL}/api/mods/{name}/full", params={"fresh": time.time()}, timeout=30).json().get("source_url")
    if have == want:
        return
    response = requests.post(f"{PORTAL}/api/v2/mods/edit_details", data={"mod": name, "source_url": want},
                             headers=headers, timeout=60)
    body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
    if response.ok and "error" not in body:
        print(f"  source link: {have or 'none'} -> {want}")
    else:
        print(f"  could not update the source link ({body.get('error', response.status_code)}): give the API key the "
              f"\"ModPortal: Edit Mods\" usage, or set it on the portal to {want}")


def check(response, step):
    body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
    if not response.ok or "error" in body:
        sys.exit(f"{step} failed ({response.status_code}): {body.get('error', '')} {body.get('message', response.text[:300])}")
    return body


def main():
    args = [a for a in sys.argv[1:] if a != "--dry-run"]
    dry_run = "--dry-run" in sys.argv
    if not args:
        sys.exit(__doc__)
    key = os.environ.get("FACTORIO_API_KEY") or os.environ.get("MOD_UPLOAD_API_KEY")
    if not key and KEY_FILE.exists():
        if KEY_FILE.stat().st_mode & 0o077:
            sys.exit(f"{KEY_FILE} can be read by other users: run  chmod 600 {KEY_FILE}")
        key = KEY_FILE.read_text().strip()
    if not key and not dry_run:
        sys.exit(f"No API key: save one from https://factorio.com/profile in {KEY_FILE} (see the README)")
    headers = {"Authorization": f"Bearer {key}"}

    for zip_arg in args:
        zip_path = Path(zip_arg).resolve()
        info = read_info(zip_path)
        name, version = info["name"], info["version"]
        folder = REPO / name
        releases = portal_releases(name)
        if releases is not None and version in releases:
            sys.exit(f"{name} {version} is already on the mod portal: bump the version in {name}/info.json and rebuild.")
        publish = releases is None
        print(f"{'Publish new mod' if publish else 'New release of'} {name} {version} "
              f"(Factorio {info.get('factorio_version')}) from {zip_path.name}")
        fields = {}
        if publish:
            fields = {"description": portal_description(folder), "category": CATEGORY.get(name, "content"),
                      "source_url": f"{GITHUB}/tree/main/{name}"}
            licence = folder / "LICENSE"
            if licence.exists() and licence.read_text().startswith("MIT License"):
                fields["license"] = "default_mit"
            print(f"  category {fields['category']}, licence {fields.get('license', 'none set')}, "
                  f"source {fields['source_url']}, description from {name}/README.md")
        if dry_run:
            continue

        init = f"{PORTAL}/api/v2/mods/init_publish" if publish else f"{PORTAL}/api/v2/mods/releases/init_upload"
        upload_url = check(requests.post(init, data={"mod": name}, headers=headers, timeout=60), "init")["upload_url"]
        with open(zip_path, "rb") as f:
            check(requests.post(upload_url, files={"file": f}, data=fields, timeout=600), "upload")
        print(f"  done: {PORTAL}/mod/{name}")
        fix_source_url(name, headers)


if __name__ == "__main__":
    main()
