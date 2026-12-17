# Stephen's Factorio mods

Three Factorio 2.1 mods, each shipped on its own from its own folder:

| Mod | Folder | What it is |
| --- | --- | --- |
| Industrial Minecraft for Factorio | [`industrial-minecraft/`](industrial-minecraft/) | An early-game overhaul in the spirit of IndustrialCraft 2 and Mekanism, with Powah-, Mystical Agriculture- and Flux Networks-style content. |
| Refined Storage Factorio | [`refined-storage-factorio/`](refined-storage-factorio/) | A Refined Storage-style item network. Works alone, and uses Industrial Minecraft's ingredients when both are installed. |
| Faustian Fabricator | [`faustian-fabricator/`](faustian-fabricator/) | A cursed 3x3 machine that levels up over time, trading power for ever-greater output. |

Each folder is a complete mod (its own `info.json`, changelog and locale) and has its own build script:

```bash
python3 industrial-minecraft/tools/build.py
python3 refined-storage-factorio/tools/build.py
python3 faustian-fabricator/build_mod.py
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

Bump a mod's version whenever you change it, in the same commit as the change: its `info.json` and a new entry at
the top of its `changelog.txt`. A version that is not released yet can take further changes in the same entry; once
a version is on the mod portal, the next change starts a new one.

- `industrial-minecraft` and `refined-storage-factorio`: the minor version for features and changes, the patch
  version for fixes.
- `faustian-fabricator`: every release ships two zips, for Factorio 2.0 and 2.1. Bump the minor version and add both
  changelog entries (`x.y.1` for 2.1, `x.y.0` for 2.0); see its README.
