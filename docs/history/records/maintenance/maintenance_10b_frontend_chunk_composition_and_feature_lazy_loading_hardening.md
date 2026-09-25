# Maintenance.10B — Frontend Chunk Composition and Feature-Boundary Lazy-Loading Hardening

## Classification and authority

Maintenance.10B is frontend performance-only maintenance. It delivers real
feature-boundary lazy loading without changing a product operation, backend
production path, storage behavior, provider request, report contract, public
schema, dependency, or build threshold.

The original Maintenance.10B approval correctly stopped when the production
build still emitted a JavaScript chunk above Vite's default 500 kB advisory
threshold. The continuation approval replaced only that stop condition: exactly
one over-threshold chunk is acceptable when it is the eager primary/vendor entry,
the warning remains visible and unsuppressed, and programmatic composition
measurement proves zero secondary-workspace leakage. Every other scope,
preservation, verification, browser, and delivery gate remained in force.

Work continued on the existing local-only
`codex/maintenance-10b-frontend-feature-lazy-loading` branch and its preserved
uncommitted implementation. The pushed starting authority was
`032705127ca1970ab1b717232337dd313997aa9c` (`docs: record Phase 6G-G12.2 push
status`), with tree `0c3ecfc06f7e7d366c41ebb2e86a3ffcaa81b9d7` and sole parent
`1dc6716fea80a97f15cdceaa8e8d9657d7a580d9`.

## Measured composition

### Original pushed-main baseline and stopped candidate

| Measure | Pushed-main baseline | Correctly stopped candidate | Change |
| --- | ---: | ---: | ---: |
| Eager entry raw | 879,112 B | 605,426 B | -273,686 B |
| Eager entry gzip | 246,463 B | 179,512 B | -66,951 B |
| Initial static closure | 370 modules | 326 modules | -44 modules |
| Dynamic-import edges | 0 | 11 | +11 |
| Secondary-only modules in the initial closure | not separated | 0 | zero leakage |
| Total JavaScript raw | 879,112 B | 889,968 B | +10,856 B |
| Total CSS raw | 63,963 B | 64,027 B | +64 B |

The stopped candidate already represented a real ownership split, not a warning
configuration workaround. Stopping was nevertheless correct under the original
acceptance rule because its eager entry remained above 500 kB.

| Stopped-candidate chunk | Raw | Gzip |
| --- | ---: | ---: |
| Eager primary entry | 605,426 | 179,512 |
| Manual Research | 138,430 | 36,069 |
| Completed Result Panel | 43,501 | 12,293 |
| Custom Analysis | 28,999 | 8,271 |
| Project Records | 23,358 | 6,080 |
| Project Records API | 11,380 | 2,996 |
| Decision continuity | 9,926 | 3,168 |
| Advanced shell | 6,369 | 1,746 |
| Automatic-report demo | 5,821 | 2,062 |
| Remaining lazy chunks | 13,428 | 5,050 |

### Final production composition

The final programmatic Rollup/Vite measurement transformed 630 unique modules,
retained 11 dynamic-import edges, and measured this exact JavaScript output:

| Final chunk | Raw | Gzip | Rollup modules |
| --- | ---: | ---: | ---: |
| Eager primary/vendor entry | 605,491 | 179,801 | 326 |
| Manual Research | 138,430 | 36,126 | 32 |
| Completed Result Panel | 43,501 | 12,319 | 4 |
| Custom Analysis | 28,999 | 8,283 | 4 |
| Project Records | 23,358 | 6,091 | 5 |
| Project Records API | 11,380 | 3,003 | 2 |
| Decision continuity | 9,926 | 3,170 | 4 |
| Advanced shell | 7,029 | 1,956 | 2 |
| Automatic-report demo | 5,821 | 2,065 | 2 |
| Analysis examples | 3,887 | 1,539 | 3 |
| Game identity diagnostics | 3,869 | 1,164 | 2 |
| Saved work | 3,639 | 1,418 | 2 |
| Exact-ID IGDB compatibility | 3,094 | 1,376 | 2 |
| Examples and technical demos | 2,956 | 1,117 | 2 |

Total emitted JavaScript is 891,380 B raw / 259,428 B gzip. Total emitted CSS is
63,967 B raw / 13,024 B gzip. The final eager entry is 273,621 B (31.1%) smaller
raw and 66,662 B (27.0%) smaller gzip than pushed main; its initial closure is 44
modules (11.9%) smaller. Relative to the stopped candidate, the final eager entry
grew only 65 B raw (0.0107%) and 289 B gzip (0.161%), both below the continuation's
1% review threshold and attributable to the completed correctness boundary.

Exactly one emitted JavaScript chunk exceeds Vite's default 500 kB raw threshold.
Programmatic module ownership identifies it as the eager primary/vendor entry:
React, React DOM, MUI, Emotion, the App shell, provider-neutral primary research,
and the primary automatic-report workspace/presenter. The forbidden secondary
owner set in that entry is empty. `chunkSizeWarningLimit` remains absent,
`manualChunks` remains absent, the default warning remains visible, and no static
vendor split, dependency change, minifier change, target change, or warning
suppression was introduced.

Production build passed and retained one unsuppressed measured primary/vendor >500 kB advisory.

One unsuppressed primary/vendor advisory remains. It is accepted as non-blocking
under the continuation approval.

## Delivered loading architecture

The primary `Research a game` route and its selected-game automatic-report
presenter remain eager. Search, selection, profile generation, Steam binding,
browser handoff, report tabs, evidence inspection, and current-response download
ownership were not hidden behind a secondary feature boundary.

The delivered ownership tree is:

```text
App entry
├─ eager Research a game primary route and report presenter
├─ lazy Saved work destination
│  ├─ request-free Saved work overview
│  ├─ Recent reports: unavailable; no runtime module
│  └─ nested lazy Custom Analysis records / Project Records leaf
└─ lazy Advanced tools destination
   ├─ lazy Game identity diagnostics
   ├─ lazy Exact-ID IGDB compatibility
   ├─ lazy Manual research
   ├─ lazy Custom Analysis
   └─ lazy Examples and technical demos
      ├─ lazy Analysis examples
      └─ lazy Automatic-report technical demo
```

Each dynamic import owns a top-level destination, user-visible tool, explicit
nested leaf, or real heavy feature owner. The split is not a mechanical
one-file-per-chunk exercise. Secondary API helpers and pure helpers were moved out
of eager barrels only where their runtime owner is genuinely secondary; shared
modules remain eager only when a primary static runtime edge exists.

Recent reports has no runtime module in Maintenance.10B. G12.3 must add it as a
separately approved nested dynamic leaf.

## Loading, failure, focus, and continuity

`React.lazy` and `Suspense` provide semantic polite `aria-busy` loading regions.
The scoped error boundary presents a generic safe message, excludes exception,
stack, chunk filename, URL, and local-path details, performs no automatic reload or
retry, sends no API/storage/provider request, and leaves the primary workspace
available through an explicit return action.

Navigation records the intended opener/fallback before selecting a lazy owner.
After resolution, the mounted owner acknowledges the current navigation revision
and focuses the exact heading once. This deterministic ready handshake covers
top-level destinations, nested records, Advanced leaves, deep Manual/Custom
handoffs, safe failure return, and owner-overview return without DOM polling,
arbitrary focus timeouts, or retry loops.

Visited destinations and leaves remain mounted but hidden. Manual Intake,
Custom Analysis, Project Records, analysis-example, automatic-report-demo,
Advanced-leaf, Saved-work-leaf, and all primary selected-game/report state survive
lawful destination round trips. URL/history and browser-storage ownership remain
unchanged.

## Static chunks are not API requests

The initial production page requests the eager primary assets and
`GET /api/health`. It does not load Saved work, Project Records, Advanced, or
Advanced-leaf chunks and does not call `/api/projects` or report-history APIs.

The first explicit Saved work entry may request its same-origin static feature
chunk but makes no backend/API/provider/storage request. Only explicit entry into
Custom Analysis records requests the nested Project Records/static shared chunks
and then performs the existing `GET /api/projects`. Advanced overview similarly
loads one same-origin static shell chunk without an API call; each explicit leaf
loads only its required static owner/shared chunks and preserves its existing API
behavior. Navigation therefore remains API-request-free where documented even
though a first visit can lawfully fetch a static JavaScript or CSS asset.

## Verification

- Frontend typecheck passed.
- Canonical default-parallel Vitest passed 47/47 files and 824/824 tests with zero
  retries, no worker/pool override, no skipped tests, and no global timeout change.
- Canonical production build passed with 630 transformed modules and the one
  unsuppressed advisory characterized above.
- Ruff format check covered 197 files; Ruff lint passed; strict mypy passed over
  189 source files.
- Focused backend preservation passed 67/67 tests. Clean and seven-variable-hostile
  full offline pytest each passed 1,888/1,888 tests.
- Clean and hostile canonical CLI verification each produced the expected seven
  paths/eight files with the outbound guard active, zero provider calls, and no
  Project Records or report-history side effect.
- WebExtension typecheck, 12-file/69-test default Vitest, production build, and
  offline-acceptance build passed with production source/config/manifest unchanged.
- Fake-backed loopback browser acceptance covered initial and lazy network
  ownership; primary IGDB, Wikidata, combined/partial, Steam and browser-handoff
  paths; capture status; report tabs/evidence/download activation; destination and
  deep-handoff continuity; scoped lazy failure; focus return; unchanged URL; and a
  clean console. Native Windows Save As was `OMITTED — NOT PASSED`; automated tests
  retain filename, MIME, byte, object-URL, and revocation coverage.
- User-visible Chrome showed exact `200%` for the same loopback page. Chrome-extension
  inspection measured the restored real viewport at device pixel ratio 2.5, no
  horizontal overflow, zero console errors/warnings, and unchanged URL. Primary,
  Saved work, nested records, Advanced, and a lazy diagnostics leaf passed focus and
  layout checks. Exact CSS viewport widths 320, 390, 640, 768, 1024, 1280, and 1440
  all reported zero horizontal overflow before the temporary viewport override was
  reset to the user's real `200%` state.

## Preservation, privacy, and non-goals

The FastAPI inventory remains exactly 26 operations and 26 health capabilities.
G12.2 capture/list/read/delete, G12.1 history storage, Project Records, public
schemas and report/history bytes are unchanged. There is zero backend production
change, provider request, live-provider acceptance, new dependency, package/lock/
Vite configuration change, WebExtension production change, or screenshot change.
No credential, `.env` content, raw provider/browser material, private path, or
repository-external analyzer artifact is retained.

This slice does not implement Recent Reports browsing/reopen/download/delete,
refinement, retention hardening, source expansion, deployment, authentication,
public-readiness, or v1.0 work. The fixed annotated
`v0.9-provider-neutral-game-research` tag and `v0.9 — Provider-Neutral Game
Research` Release remain unchanged. Delivery uses the approved direct
fast-forward path with no remote feature branch, PR, merge commit, tag, or Release
action.

Maintenance.10B closes with a measured non-blocking primary/vendor residual
advisory.
