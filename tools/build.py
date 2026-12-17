#!/usr/bin/env python3
"""Build release zips for the mods in this repository.

    python3 tools/build.py [mod ...]

With no mod names, builds all of them. Each mod's own builder does the work and writes into that mod's dist/ folder:
industrial-minecraft/tools/build.py, refined-storage-factorio/tools/build.py and faustian-fabricator/build_mod.py
(which writes one zip for Factorio 2.0 and one for 2.1).
"""
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BUILDERS = {
    "industrial-minecraft": "industrial-minecraft/tools/build.py",
    "refined-storage-factorio": "refined-storage-factorio/tools/build.py",
    "faustian-fabricator": "faustian-fabricator/build_mod.py",
}


def main():
    mods = sys.argv[1:] or list(BUILDERS)
    unknown = [m for m in mods if m not in BUILDERS]
    if unknown:
        sys.exit(f"Unknown mod: {', '.join(unknown)}. Mods: {', '.join(BUILDERS)}")
    for mod in mods:
        print(f"== {mod}", flush=True)
        subprocess.run([sys.executable, str(REPO / BUILDERS[mod])], cwd=REPO / mod, check=True)


if __name__ == "__main__":
    main()
