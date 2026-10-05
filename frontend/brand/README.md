# GameMarketLens identity — R6

Role: current usage and reproduction guide. The [brand brief](../../docs/project/frontend-brand-brief.md)
owns the R6 direction; the [interface-preferences record](../../docs/project/gamemarketlens-interface-preferences.md)
owns the September 28 wordmark, typography and theme additions and their exact
acceptance status. The [R6 record](../../docs/project/gamemarketlens-website-redesign.md)
retains earlier assets and acceptance. Implementation is distinct from aesthetic approval.

## Mark and composition

**Cut Aperture** is the recommended identity: an open G, clipped corners and a
wide horizontal cut. The 48-unit master uses filled geometry, with no stroke or
external resources. Use the horizontal lockup in the site header, the compact
lockup in narrow brand compositions, and the symbol for app/extension icons.
The full English wordmark uses Plus Jakarta Sans at a uniform 600 weight, with
original glyph proportions and optical eM (-12) and tL (-10) adjustments per
1000 em units. Visible outline bounds are vertically centered with the G;
font-em whitespace must not lift the wordmark. The compact mark is original GML
geometry without another leading G. The full name remains on the homepage,
footer, PDF and external compositions. Branding never changes with UI language.
The favicon and small cut-G symbols retain their R6 geometry.
The hosted login uses `public/gmi-login-mark.svg`: the same G silhouette in
Deep teal on a transparent background, for the white Auth0 card. The favicon keeps
its separate Night background. This finite public asset is admitted as an external
Auth0 dependency by the build descriptor and server.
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
regular/semibold Latin faces, fixed independently of OS fonts. Chinese uses
self-hosted Source Han Sans CN, renamed GML Han under its OFL license; see the
[font guide](../src/assets/fonts/README.md). ASCII is excluded from Han subsets,
so Latin letters and digits keep the existing English style. No external font
fetch is needed. Light/Dark/System changes UI surfaces; PDF stays light. Teal on dark and deep teal on light are distinct roles; do not swap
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
them. The separate PDF v5 renderer retains the v4 fixed vector patterns: subdued cover
geometry and pale clipped outer-margin details, never behind body text. No SVG
parser, image request or extra font is needed.
The three synthetic game illustrations are labeled as demonstrations and must
not be presented as official artwork or real report data.

## Reproduce and verify

Use this worktree's managed backend Python after its normal Setup preflight.
The original generator below reproduces the historical R6 v1 symbols, comparison
board and original wordmarks. Current wordmarks, GML exports, Open Graph image
and fixed PDF commands use the subsequent generator:

```powershell
.\backend\.venv\Scripts\python.exe .\backend\tools\brand\generate_identity_preferences.py `
  --output C:\tmp\gamemarketlens-identity-new-directory
```

Its pinned `sources/PlusJakartaSans-SemiBold.ttf` is from upstream commit
`18d1cd2f7ea10481919d2f05c1f7064b7307fc26`, SHA-256
`65dbcedb6596a41c30869729eb31cb57d1f5edfe365684314bba8a1994eaa4cb`.
The OFL license is in `../src/assets/fonts/PlusJakartaSans-LICENSE.txt`.
`identity-inventory.json` records 15 generated outputs; exact reproduction of
those outputs and the manifest passed after visible-outline centering.

```powershell
.\backend\.venv\Scripts\python.exe .\backend\tools\brand\generate_r6.py `
  --output C:\tmp\gamemarketlens-brand-new-directory
```

The destination must be new and outside the repository. The generator never
overwrites installed assets and makes no network request. It uses the pinned
Pillow/fonttools dependencies and repository fonts. `asset-inventory.json`
records the current 35 installed asset lengths/hashes, including v2 wordmarks.
The v1 generator alone therefore no longer reproduces this current inventory.
The prior v1 35-asset reproduction remains historical acceptance, with inventory
SHA-256 `f512ef0f8de18076c262459a346ff9f24cedf7e275d0f3b4ec649e7feffbd853`.

Changes to the master require explicit export and review of website public
aliases, extension icons, callback geometry and PDF geometry. The generator does
not silently install into those surfaces. Public aliases retain updateable cache
semantics; private reports/PDFs retain their independent no-store requirements.
Auth0 hosted pages and email templates are external configuration and are not
changed by this asset set.
