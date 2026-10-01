# Self-hosted interface fonts

Role: current implementation and reproduction guide. This changes presentation only.

- Latin letters and digits retain the R6 GMLText Regular / GMLDisplay Semibold WOFF files, exposed as GML Web. Their source and immutable digests are in [manifest.json](manifest.json). No system-installed font or external font service supplies these glyphs during normal rendering.
- Han and CJK punctuation use Adobe Source Han Sans 2.005 regional CN and TW variable sources, renamed **GML Han CN** and **GML Han TW** under [OFL-1.1](SourceHanSans-LICENSE.txt). TW uses Taiwan regional forms. ASCII stays in the existing Latin fonts.
- [han-variable/font-manifest.json](han-variable/font-manifest.json) binds 34 WOFF shards, with 30,831 CN and 20,668 TW non-ASCII codepoints: each pinned regional source's complete cmap. This is not all Unicode. CSS unicode ranges load only needed shards. Common interface shards are 212,816/238,244 bytes; the complete pack is 17,868,152 bytes, not an initial-page download.
- True variable outlines span 400–700: body400, buttons/small headings500, section headings600 and page headings700. Synthetic weight is disabled. The earlier static Medium500 declaration for500–900 did not provide true600/700 outlines; the old 36-shard assets are retained only for historical reproduction and are no longer imported.
- The [regional font contract](../../../../docs/project/traditional-interface-typography.md) narrowly admits at most1MiB per regional shard and18MiB for that class, with24MiB total. All other assets retain their combined8MiB budget, ordinary WOFF65,536-byte limit, and existing signature/hash/graph checks.
- Existing system fallbacks handle unsupported glyphs or a failed font load. They are not the selected normal Latin or Chinese UI font.
- Chinese typography is separately defined in `styles/interface-language.css`; do not inherit negative English heading tracking. Mixed-script inline text uses normal shared baselines, without per-character vertical offsets.
- The Plus Jakarta Sans 600 brand is a fixed path asset, independently licensed in [PlusJakartaSans-LICENSE.txt](PlusJakartaSans-LICENSE.txt). It does not replace body fonts or localize GameMarketLens. See [identity guide](../../../brand/README.md).
- PDF body fonts and original report language remain governed by the publication module. Interface switching does not rewrite saved report prose or canonical downloads.

## Current variable-font reproduction

Use the managed worktree Python after Setup preflight. Supply the official Adobe
`Variable/TTF/Subset/SourceHanSansCN-VF.ttf` and `SourceHanSansTW-VF.ttf` from the
2.005 release as an external source directory. The generator checks pinned SHA-256
digests before writing; it never downloads sources or installs system fonts.

```powershell
.\backend\.venv\Scripts\python.exe .\backend\tools\brand\generate_regional_han_fonts.py `
  --sources C:\tmp\pinned-regional-fonts `
  --catalogs .\frontend\src\i18n `
  --output C:\tmp\gamemarketlens-regional-new-directory
```

The output must be a new external directory. Each shard is reopened independently,
renamed, and checked for exact cmap, variable axis and size. The catalogs only
prioritize the first shard; they never restrict full regional coverage.

## Historical static-font reproduction

The following reproduces the retired September28 pack, not the active fonts.
Obtain the upstream 2.005R `SubsetOTF/CN/SourceHanSansCN-Regular.otf` and
`SourceHanSansCN-Medium.otf` files from Adobe's Source Han Sans release, retaining
the OFL. The generator verifies these exact SHA-256 values before writing:

| Source | SHA-256 |
| --- | --- |
| Regular | `e2bc8a2e7f37474b774fff8db758681ece40bb6947a90d571bce9dd60671a8e4` |
| Medium | `a94e558a2fe972bee4f46bce0843abff37063fd68c33f1e7d9058f6f09432b01` |

From the repository root, use only the managed worktree Python after Setup preflight:

```powershell
.\backend\.venv\Scripts\python.exe .\backend\tools\brand\generate_han_fonts.py `
  --sources C:\tmp\pinned-source-han-fonts `
  --output C:\tmp\gamemarketlens-han-new-directory
```

The destination must be new and outside the repository. The generator makes no
network calls, preserves upstream font timestamps, verifies every generated
hash and checks the current Chinese catalog's Han coverage. It never installs
files or alters system fonts. Exact 36-file reproduction passed on September 28,
2026; the earlier timestamp mismatch is retained in the slice acceptance record.
