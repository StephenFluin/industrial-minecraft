# Stephen's Factorio mods

Three independently shipped mods, one per folder: `industrial-minecraft/`, `refined-storage-factorio/` and
`faustian-fabricator/`. Each has its own `info.json`, `changelog.txt`, locale and build script.

## Versions

Bump a mod's version whenever you change it, in the same commit as the change: `info.json` and a new entry at the
top of its `changelog.txt`, even if that version is not released yet (a release can then cover several bumps; fold
unreleased entries together before uploading). Never upload a version that is already on the mod portal.

- `industrial-minecraft`, `refined-storage-factorio`: bump the minor version for features and changes, the patch
  version for fixes.
- `faustian-fabricator`: ships two zips per release (Factorio 2.0 and 2.1); see its README. Bump the minor version
  and add both changelog entries (`x.y.1` for 2.1, `x.y.0` for 2.0).
