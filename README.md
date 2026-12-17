# Stephen's Factorio mods

Three Factorio 2.1 mods, each shipped on its own from its own folder:

| Mod | Folder | What it is |
| --- | --- | --- |
| Industrial Minecraft for Factorio | [`industrial-minecraft/`](industrial-minecraft/) | An early-game overhaul in the spirit of IndustrialCraft 2 and Mekanism, with Powah-, Mystical Agriculture- and Flux Networks-style content. |
| Refined Storage Factorio | [`refined-storage-factorio/`](refined-storage-factorio/) | A Refined Storage-style item network. Works alone, and uses Industrial Minecraft's ingredients when both are installed. |
| Faustian Fabricator | [`faustian-fabricator/`](faustian-fabricator/) | A cursed 3x3 machine that levels up over time, trading power for ever-greater output. |

Each folder is a complete mod (its own `info.json`, changelog and locale) with its own builder. Build all of them, or
the ones named, into each mod's `dist/` folder:

```bash
python3 tools/build.py
python3 tools/build.py refined-storage-factorio
```

To play a working copy, link each folder into Factorio's mods folder under its mod name, e.g.
`ln -s "$PWD/refined-storage-factorio" ~/.factorio/mods/refined-storage-factorio`.

The storage network's sprites are rendered by Industrial Minecraft's Blender tools, which write them into
`refined-storage-factorio/`.

## Releasing

Build the mod's zip(s), then upload them with `tools/upload_mod.py`. It needs a mod portal API key from
https://factorio.com/profile with the "ModPortal: Upload Mods" usage, plus "Publish Mods" for a mod's first upload.
Save the key once, outside the repository and readable only by you (it is typed at a hidden prompt, not stored in
your shell history):

```bash
mkdir -p ~/.config/factorio-mod-portal && (umask 077; read -rsp "API key: " k && echo "$k" > ~/.config/factorio-mod-portal/api-key; echo)
```

Then upload (`FACTORIO_API_KEY` in the environment takes precedence over the file):

```bash
python3 tools/upload_mod.py refined-storage-factorio/dist/refined-storage-factorio_0.1.0.zip
```

Several zips upload in the order given (the fabricator's 2.0 zip, then its 2.1 zip). `--dry-run` shows what would
happen. A version the portal already has is refused, which is why every change bumps the version (below).

## Versions

Every change to a mod bumps its version, in the same commit as the change: its `info.json` and a new entry at the
top of its `changelog.txt`. `tools/bump_version.py` does both:

```bash
python3 tools/bump_version.py refined-storage-factorio minor Features "Disk drives show their fill on the map."
python3 tools/bump_version.py industrial-minecraft patch Bugfixes "The quarry no longer stops at chunk borders."
```

The category is one of Factorio's changelog categories (Features, Changes, Bugfixes, Balancing, Graphics, Locale,
…). If the mod's current version is not on the mod portal yet, the change joins that version's changelog entry and
the version stays; once a version is on the portal, the next change starts a new one. `--dry-run` shows the result
without writing it.

- `industrial-minecraft` and `refined-storage-factorio`: the minor version for features and changes, the patch
  version for fixes.
- `faustian-fabricator`: every release ships two zips, for Factorio 2.0 and 2.1, numbered `x.y.0` and `x.y.1` (see
  its README). The script always bumps its minor version and writes both changelog entries.

A release is then: bump, build, upload.
