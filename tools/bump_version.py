#!/usr/bin/env python3
"""Record a change to a mod: bump its version in info.json and add the change to its changelog.txt.

    python3 tools/bump_version.py <mod> <minor|patch|major> <category> "<what changed>" [--dry-run] [--force]

<mod> is a folder of this repository (industrial-minecraft, refined-storage-factorio, faustian-fabricator).
<category> is a Factorio changelog category, such as Features, Changes, Bugfixes, Optimizations, Graphics, Balancing,
Compatibility, Locale or Info.

If the mod's current version is not on the mod portal yet, the change joins that version's changelog entry and the
version stays (an unreleased version can take more changes); --force bumps anyway. Once a version is on the portal,
the next change always starts a new version.

The Faustian Fabricator ships two zips per release, x.y.0 for Factorio 2.0 and x.y.1 for 2.1 (see its README). Its
info.json holds x.y.1; a bump always moves the minor version, and the changelog gets both entries: the changes under
x.y.0, and "Same changes as x.y.0." under x.y.1.
"""
import datetime
import json
import re
import sys
import time
from pathlib import Path

import requests

REPO = Path(__file__).resolve().parent.parent
PAIRED = {"faustian-fabricator"}   # mods released as an x.y.0 (Factorio 2.0) and x.y.1 (2.1) pair
CATEGORIES = ["Major Features", "Features", "Minor Features", "Graphics", "Sounds", "Optimizations", "Balancing",
              "Combat Balancing", "Circuit Network", "Changes", "Bugfixes", "Modding", "Scripting", "Gui", "Control",
              "Translation", "Debug", "Ease of use", "Info", "Locale", "Compatibility"]
RULE = "-" * 99


def released_versions(name):
    response = requests.get(f"https://mods.factorio.com/api/mods/{name}", params={"fresh": time.time()}, timeout=30)   # skip the CDN cache
    if response.status_code == 404:
        return set()
    response.raise_for_status()
    return {release["version"] for release in response.json().get("releases", [])}


def bumped(version, part, paired):
    major, minor, patch = (int(n) for n in version.split("."))
    if part == "major":
        return f"{major + 1}.0.{1 if paired else 0}"
    if paired or part == "minor":
        return f"{major}.{minor + 1}.{1 if paired else 0}"
    return f"{major}.{minor}.{patch + 1}"


def entry(version, date, sections):
    lines = [RULE, f"Version: {version}", f"Date: {date}"]
    for category, items in sections:
        lines.append(f"  {category}:")
        lines += [f"    - {item}" for item in items]
    return "\n".join(lines) + "\n"


def parse_entries(text):
    """Split a changelog into [(version, date, [(category, [items])])], in file order."""
    entries = []
    for block in text.split(RULE + "\n"):
        if not block.strip():
            continue
        version = re.search(r"^Version: (\S+)", block, re.M).group(1)
        date = (re.search(r"^Date: (.+)$", block, re.M) or [None, ""])[1]
        sections = []
        for line in block.splitlines():
            if re.match(r"^  \S.*:$", line):
                sections.append((line.strip()[:-1], []))
            elif line.startswith("    - ") and sections:
                sections[-1][1].append(line[6:])
            elif line.startswith("      ") and sections and sections[-1][1]:
                sections[-1][1][-1] += "\n" + line   # continuation line
        entries.append((version, date, sections))
    return entries


def render(entries):
    out = []
    for version, date, sections in entries:
        lines = [RULE, f"Version: {version}"] + ([f"Date: {date}"] if date else [])
        for category, items in sections:
            lines.append(f"  {category}:")
            lines += [f"    - {item}" for item in items]
        out.append("\n".join(lines) + "\n")
    return "".join(out)


def add_item(sections, category, item):
    for name, items in sections:
        if name == category:
            items.append(item)
            return
    sections.append((category, [item]))
    sections.sort(key=lambda s: CATEGORIES.index(s[0]) if s[0] in CATEGORIES else len(CATEGORIES))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run, force = "--dry-run" in sys.argv, "--force" in sys.argv
    if len(args) != 4:
        sys.exit(__doc__)
    mod, part, category, change = args
    folder = REPO / mod
    if not (folder / "info.json").exists():
        sys.exit(f"No mod folder {mod}/ in this repository")
    if part not in ("major", "minor", "patch"):
        sys.exit("The part to bump is major, minor or patch")
    category = next((c for c in CATEGORIES if c.lower() == category.lower()), None) or sys.exit(
        f"Unknown changelog category; use one of: {', '.join(CATEGORIES)}")
    paired = mod in PAIRED
    today = datetime.date.today().isoformat()

    info_path, changelog_path = folder / "info.json", folder / "changelog.txt"
    info = json.loads(info_path.read_text())
    current = info["version"]
    released = released_versions(info["name"])
    entries = parse_entries(changelog_path.read_text()) if changelog_path.exists() else []
    main_version = re.sub(r"\.1$", ".0", current) if paired else current   # the entry that lists the changes

    if current not in released and not force and entries and entries[0][0] == current:
        # unreleased: the change joins the current entry
        target = next(e for e in entries if e[0] == main_version)
        add_item(target[2], category, change)
        entries = [(v, today if v in (current, main_version) else d, s) for v, d, s in entries]
        new = current
        print(f"{mod} {current} is not on the mod portal yet: added to its changelog entry")
    else:
        new = bumped(current, part, paired)
        if new in released:
            sys.exit(f"{mod} {new} is already on the mod portal")
        if paired:
            pair_base = new[:-2] + ".0"
            entries = [(new, today, [("Info", [f"Release for Factorio 2.1. Same changes as {pair_base}."])]),
                       (pair_base, today, [(category, [change])])] + entries
        else:
            entries = [(new, today, [(category, [change])])] + entries
        info["version"] = new
        print(f"{mod} {current} -> {new}")

    if dry_run:
        print(render(entries[:2 if paired else 1]))
        return
    if new != current:
        text = info_path.read_text()
        info_path.write_text(re.sub(r'("version"\s*:\s*")[^"]+(")', rf"\g<1>{new}\g<2>", text, count=1))
    changelog_path.write_text(render(entries))


if __name__ == "__main__":
    main()
