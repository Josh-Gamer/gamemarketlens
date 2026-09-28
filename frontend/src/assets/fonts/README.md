# Self-hosted interface fonts

Role: current implementation and reproduction guide. This changes presentation only.

- Latin letters and digits retain the R6 GMLText Regular / GMLDisplay Semibold WOFF files, exposed as GML Web. Their source and immutable digests are in [manifest.json](manifest.json). No system-installed font or external font service supplies these glyphs during normal rendering.
- Han and CJK punctuation use Adobe Source Han Sans CN (思源黑体) 2.005R, Regular and Medium, renamed **GML Han** under OFL-1.1. The retained license is [SourceHanSans-LICENSE.txt](SourceHanSans-LICENSE.txt). ASCII is deliberately absent from the subsets.
- [han/font-manifest.json](han/font-manifest.json) lists the exact codepoints, lengths and SHA-256 values of 36 WOFF subsets (3,916 unique codepoints). CSS unicode ranges load only applicable groups. Each file stays below the existing 65,536-byte protected asset limit; no bundle/security bound was increased.
- Existing system fallbacks handle unsupported glyphs or a failed font load. They are not the selected normal Latin or Chinese UI font.
- Chinese typography is separately defined in `styles/interface-language.css`; do not inherit negative English heading tracking. Mixed-script inline text uses normal shared baselines, without per-character vertical offsets.
- The Plus Jakarta Sans 600 brand is a fixed path asset, independently licensed in [PlusJakartaSans-LICENSE.txt](PlusJakartaSans-LICENSE.txt). It does not replace body fonts or localize GameMarketLens. See [identity guide](../../../brand/README.md).
- PDF body fonts and original report language remain governed by the publication module. Interface switching does not rewrite saved report prose or canonical downloads.

## Offline reproduction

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
