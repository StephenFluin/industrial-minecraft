#!/usr/bin/env python3
"""Packages the mod as dist/<name>_<version>.zip, ready for the Factorio mods folder."""
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE = {".git", "dist", "tools", "docs", "models", ".gitignore", "__pycache__"}


def main():
    info = json.loads((ROOT / "info.json").read_text())
    folder = f"{info['name']}_{info['version']}"
    out = ROOT / "dist" / f"{folder}.zip"
    out.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(ROOT.rglob("*")):
            rel = path.relative_to(ROOT)
            if path.is_dir() or rel.parts[0] in EXCLUDE:
                continue
            z.write(path, f"{folder}/{rel.as_posix()}")
    print(out)


if __name__ == "__main__":
    main()
