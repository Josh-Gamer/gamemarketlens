# GameMarketLens identity — R6

Role: usage and reproduction guide for the original R6 assets. The current design
entry is [the brand brief](../../docs/project/frontend-brand-brief.md); acceptance
and remaining work belong to [the R6 record](../../docs/project/gamemarketlens-website-redesign.md).
Implementation does not imply the author's aesthetic approval.

## Mark and composition

**Cut Aperture** is the recommended identity: an open G, clipped corners and a
wide horizontal cut. The 48-unit master uses filled geometry, with no stroke or
external resources. Use the horizontal lockup in the site header, the compact
lockup in narrow brand compositions, and the symbol for app/extension icons.
The wordmarks contain outlines of the repository's licensed GMLDisplay typeface.
Do not stretch, rotate, add outlines, fill the opening or place the mark over
uncontrolled artwork. Keep at least 9 master units clear on every side.

The comparison board also records **Focus Frame** (clear but less distinctive)
and **Evidence Layers** (expressive at large sizes, less legible at 16 px).
These are original alternatives, not supplier marks. Cut Aperture's identity is
shared by the website, icons, callback and new PDF template.

## Color and type

| Role | Web token / value | Use |
| --- | --- | --- |
| Night | `--gml-night` / `#101a27` | Header, atmospheric hero, footer |
| Paper | `--gml-paper` / `#f8f8f3` | Reading canvas |
| Ink | `--gml-ink` / `#152534` | Body text on light surfaces |
| Muted | `--gml-muted` / `#526571` | Secondary text, never disabled by color alone |
| Light teal | `--gml-cyan` / `#9be3df` | Symbol and accents on night |
| Deep teal | `--gml-cyan-deep` / `#086a71` | Links and primary controls on paper |
| Warm accent | `--gml-orange` / `#ecaa79` | Small atmospheric details |

Web tokens live in `src/styles/game-market-lens.css`; print tokens are separately
versioned in `backend/src/game_market_intel/publication/brand-tokens.json`.
Print keeps white pages and its own readable type sizes. Web uses self-hosted
regular/semibold faces; Chinese uses the declared system fallback. Font license
and original names are retained beside the source fonts. No external font fetch
is needed. Teal on dark and deep teal on light are distinct roles; do not swap
them for body text.

## Sizes and background art

Use supplied raster exports at 16/32/48/128 px for extension contexts. Favicon
ICO contains 16/32/48 px; app icons are 192/512 px, Apple touch icon is 180 px.
The maskable export keeps the complete mark inside the central safe region.
SVG symbol/micro-mark scale without resampling. Keep a horizontal lockup large
enough that its wordmark is readable; use the symbol when that is not possible.

The original game-world SVGs in `src/assets/illustrations` use level platforms,
paths and small controller-like shapes at the page margins. Keep them outside
the main reading area, static and subdued. They convey atmosphere, not evidence,
coverage, activity or progress. Browser print/forced-color reading canvas omits
them. The separate PDF v4 renderer draws fixed vector versions: subdued cover
geometry and pale clipped outer-margin details, never behind body text. No SVG
parser, image request or extra font is needed.
The three synthetic game illustrations are labeled as demonstrations and must
not be presented as official artwork or real report data.

## Reproduce and verify

Use this worktree's managed backend Python after its normal Setup preflight:

```powershell
.\backend\.venv\Scripts\python.exe .\backend\tools\brand\generate_r6.py `
  --output C:\tmp\gamemarketlens-brand-new-directory
```

The destination must be new and outside the repository. The generator never
overwrites installed assets and makes no network request. It uses the pinned
Pillow/fonttools dependencies and repository font. `asset-inventory.json` records
35 assets, their lengths and SHA-256 values; the guide itself is not an export.
R6 reproduction matched all 35 assets and the inventory byte for byte. The
inventory's SHA-256 is
`f512ef0f8de18076c262459a346ff9f24cedf7e275d0f3b4ec649e7feffbd853`.

Changes to the master require explicit export and review of website public
aliases, extension icons, callback geometry and PDF geometry. The generator does
not silently install into those surfaces. Public aliases retain updateable cache
semantics; private reports/PDFs retain their independent no-store requirements.
Auth0 hosted pages and email templates are external configuration and are not
changed by this asset set.
