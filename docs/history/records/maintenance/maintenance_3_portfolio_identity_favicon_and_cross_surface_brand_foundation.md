# Maintenance.3 — Portfolio Identity, Favicon, and Cross-Surface Brand Foundation

## Decision and classification

Maintenance.3 is a bounded frontend/WebExtension presentation slice. It creates
one original repository-owned identity asset, applies the canonical public name
`Game Market Intelligence Agent` and approved short form `GMI` across the current
React shell and the Chrome/Edge companion, refreshes the three current React
screenshots affected by the global header, and aligns only the narrow stable
presentation authority.

The slice changes no backend, API, schema, source, provider, report, prompt,
model, budget, persistence, history, selection, Steam binding, capture protocol,
or download behavior. It adds no dependency, browser permission, animation,
external resource, service worker, application manifest, telemetry, repository
metadata, tag, or Release action.

## Starting authority and delivery boundary

Implementation starts from pushed `main`
`4e792e8bbc1d6316039cdfed58c1423f9bdffe14` (`docs: correct Phase 6G-G11C.2
push transport status`), tree `7906f8a32ec9e660470fb18ebbf339cefb0af588`,
with sole parent `843f35651123c7c351b3a5806ae31c2ac381d0ec`.

Delivery is direct fast-forward only: a local Maintenance.3 feature branch
produces one 23-path material commit, clean `main` is fast-forwarded and pushed,
and only `PROJECT_HANDOFF.md` plus `docs/history/milestone_history.md` receive the
compact pushed-status correction and second push. There is no remote feature
branch, pull request, merge commit, force push, tag, GitHub Release, or repository
metadata action.

## Canonical naming

The public product name is `Game Market Intelligence Agent`; `GMI` is the only
approved short form. React uses the full name for the document title and visible
`h1`. The production WebExtension is `GMI — Steam Page Handoff`; its isolated
offline package is `GMI — Steam Page Handoff — Offline Acceptance Harness`.
The popup retains `Steam Page Handoff` as its workflow heading and presents the
full product name as the brand label.

Historical milestone names, fixed Release names, identifiers, protocol values,
message actions, package versions, API terminology, and unrelated fixtures are
not renamed.

## Original mark and asset ownership

[`frontend/public/gmi-mark.svg`](../../../../frontend/public/gmi-mark.svg) is the sole
canonical design source. Its `0 0 64 64` geometry places three warm-light circular
nodes on a lower-left-to-upper-right warm connector inside a dark-teal rounded
tile. The progression represents `source -> fact -> claim`. It contains no text,
font, gradient, filter, shadow, animation, script, `foreignObject`, bitmap,
metadata, external reference, or third-party/trademark element.

React consumes that exact SVG as both the decorative header mark and favicon.
Because Chromium manifest icons require raster files, the WebExtension owns four
derivatives at exact 16, 32, 48, and 128 pixel dimensions. They are not independent
redraws.

The deterministic local raster method uses the installed Chrome renderer against
a repository-external transparent wrapper containing the canonical SVG to produce
a 500 by 500 master raster. Windows built-in GDI+ then resamples that master with
`SourceCopy` and high-quality bicubic interpolation to each exact target size.
No converter, package, font, network service, external model, downloaded asset,
or repository generator is added. The temporary wrapper, master raster, browser
profile, logs, and comparisons remain outside the repository and are removed as
one validated task-owned temporary root after verification.

## React presentation contract

`frontend/index.html` declares the full title and one `/gmi-mark.svg` favicon.
The current header preserves the visible text `h1`, slogan, trust copy, health
details, Advanced-tools action, destinations, request behavior, state, focus,
history, and storage semantics. Its brand image is decorative: empty alternative
text, `aria-hidden="true"`, explicit intrinsic dimensions, non-draggable,
non-focusable, non-interactive, and not a link.

The bounded lockup reuses existing palette variables and responsive structure.
The mark stays square while the complete text title may wrap at narrow widths.
No fixed page width, new transition, keyframe, or animation is introduced.

## WebExtension presentation contract

Both manifests remain Manifest V3 at version `0.1.0`, with permissions exactly
`activeTab` and `scripting` and optional host permission exactly
`http://127.0.0.1:5173/*`. Each manifest and `action.default_icon` map points to
the same four packaged raster assets. The existing worker, popup, adapter
isolation, output directories, protocol identifiers, and acceptance fixture
boundary remain unchanged.

The popup presents one decorative 48-pixel mark, the full product label, the
existing workflow heading, explanatory copy, explicit Send action, and status
live region. Its styles align to the React teal, cream, neutral, and warm-brown
palette while retaining a 320-pixel minimum width, 44-pixel button target,
visible keyboard focus, disabled state, and zero motion. Opening the popup alone
still performs no capture, permission request, storage, or send.

The Vite finalizer copies only the four explicit icons into both final packages,
fails if a source icon is missing, keeps `publicDir: false`, and keeps the
acceptance-only fixture out of production.

## Verification and evidence contract

Owning tests first reproduce the missing naming, favicon, mark, manifest-icon,
PNG, and popup presentation foundation against the starting tree. The same tests
must then pass without dependency, permission, request, state, focus, history,
storage, or capture regression.

Final verification covers:

- Ruff format and lint plus strict mypy over `src` and `tests`;
- one clean and one seven-variable-hostile full offline pytest run using fresh
  repository-external bases;
- frontend typecheck, default-parallel full Vitest, and production build;
- WebExtension typecheck, default-parallel full Vitest, production build, and
  isolated acceptance build;
- SVG XML/safe-content checks, PNG signatures, IHDR dimensions, metadata chunks,
  hashes, and individual visual inspection;
- built title/favicon and both packaged manifest/icon/popup/worker trees;
- exact dependency, lockfile, Environment, backend, schema, frontend-data, and
  WebExtension-behavior parity;
- exact 23 FastAPI method/path operations and 22 health capabilities;
- deterministic loopback/synthetic React acceptance at 320, 390, 640, 768,
  1024, 1280, and 1440 CSS pixels;
- established real-Chrome exact-200%-zoom acceptance and final-package popup
  acceptance; and
- recapture, visual/privacy inspection, dimensions, bytes, and SHA-256 for the
  three current React screenshots after the production tree is frozen.

Native Windows Save As/filesystem completion and live-provider acceptance remain
**OMITTED — NOT PASSED**. No provider request, credential, `.env`, private browser
state, or private user artifact participates in this slice.

## Exact material scope

The material commit owns exactly 23 paths: this contract; `AGENTS.md` and
`docs/architecture.md`; three current React screenshots; the React index,
canonical SVG, shell component, owning test, and shell styles; the WebExtension
README, popup and styles, two manifests, Vite finalizer, two owning tests, and
four raster icons. `PROJECT_HANDOFF.md` and milestone history are excluded until
the post-push status correction. Package manifests, lockfiles, Environment files,
backend Python, frontend API/data/state/report modules, and WebExtension
behavioral modules are outside the material scope.
