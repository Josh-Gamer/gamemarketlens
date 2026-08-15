# Phase 6G-G12.0 — Saved Work Information Architecture Shell and Custom Analysis Records Repositioning

## Classification and starting authority

Phase 6G-G12.0 is an approved frontend-only information-architecture
implementation, existing Project Records user-facing repositioning, current-
authority documentation alignment, and current screenshot refresh. It is not a
storage, backend, API, schema, provider, report-core, dependency, Environment,
deployment, tag, or Release slice.

Implementation starts from GitHub pushed `main`
`e4c03504a987dbbe317d4cc9346a5aae0f8da7b5`, title
`docs: record Maintenance.10A push status`, tree
`b7bbb023793be79af72bc886ad38680983e9c183`, and sole parent
`71608b4dd78c20778ac73e0f3468ccfe5d20ce43`. Native fresh fetch,
direct-remote read, local `main`, `origin/main`, and the GitHub connector must
agree before implementation or delivery.

The fixed historical v0.9 authority remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and GitHub Release ID
`370723421`, titled `v0.9 — Provider-Neutral Game Research`.

## Selected information architecture

```text
Research a game

Saved work
├─ Recent reports
│  └─ unavailable in the current build
└─ Custom Analysis records
   └─ existing supplied-input metadata and optional decision continuity

Advanced tools
├─ Game identity diagnostics
├─ Exact-ID IGDB compatibility
├─ Manual research
├─ Custom analysis
└─ Examples and technical demos
```

`Research a game` remains the default. `Saved work` and `Advanced tools` are
semantic top-level header actions over in-memory React destinations. They add no
router, URL, hash, browser-history, page-reload, or storage behavior.

## Why Project Records is retained

The existing Project Records implementation already owns a bounded, explicit-
root, metadata-first lifecycle with optional private analyst decision continuity.
It has the correct storage, API, race, abort, deletion, and handoff contracts for
supplied-input Custom Analysis records. Rebuilding or renaming that backend would
add risk without changing the user need.

The technical names therefore remain `ProjectRecordsWorkspace`,
`ProjectPersistenceService`, `ProjectManifest`, `RunRecord`, `/api/projects`, the
project-related frontend types, project storage files, and
`GMI_PROJECT_STORAGE_ROOT`. The user-facing leaf is **Custom Analysis records**.
In technical prose: Custom Analysis records use the existing Project Records
API/storage contract.

## Two storage concepts, no storage merge

Custom Analysis records contain display-safe supplied-input metadata and may
contain one explicitly saved, bounded analyst decision-continuity projection.
They contain no raw input files, full report exports, arbitrary project archive,
automatic rerun, or automatic-report history.

Recent reports means future complete saved selected-game automatic reports. It
does not exist in the current runtime and does not share the Project Records
storage model. Saved work is only an information-architecture umbrella; it is not
a persistence service or storage root.

## Recent reports unavailable-state contract

The current card is non-interactive and says **Not available yet**. Its operative
copy is:

> Selected-game automatic reports remain current-response-only in this build.
> Bounded read-only reopen, download, and delete require the separately approved
> report-history storage and API slices.

There is no enabled or disabled request control, fake count, empty implemented
history, fake data, history type, request path, or automatic-report mutation.

## Navigation, focus, state, and requests

- Initial mount sends only `GET /api/health`.
- Opening Saved work resets its visible subview to the overview, focuses
  `saved-work-heading`, and sends no request.
- Opening Custom Analysis records is the sole Saved work overview action. It
  lazily mounts the existing workspace, focuses `project-list-heading`, and may
  first send `GET /api/projects`.
- Back to Saved work restores focus to the connected card opener, with the Saved
  work heading as fallback.
- Back to research restores focus to the Saved work header opener, with the
  research heading as fallback.
- Header navigation preserves research selection and report state, Custom
  Analysis draft/result state, and completed Project Records state.
- Leaving the record leaf aborts its pending list/detail/decision/delete requests;
  sequence and identity guards ignore late inactive or mismatched responses.
- Record context handoff still opens Advanced tools → Custom analysis through the
  existing replacement confirmation and fresh-file requirement.
- Opening Advanced tools preserves the Saved work component state; opening Saved
  work again presents its overview without reconstructing stored record state.

## User-facing copy boundary

The active UI uses `Saved work`, `Recent reports`, and `Custom Analysis records`.
The former `Saved analysis records` destination and top-level `Project Records`
label are removed. `Project context` remains a valid supplied-domain term, while
internal project identifiers and response fields remain unchanged.

The record leaf explicitly states that records store display-safe supplied-input
metadata and optional analyst decision continuity, store neither raw inputs nor
full report exports, and remain separate from automatic-report history. Empty,
selection, detail, deletion, handoff, and accessible message labels follow the
same user-facing terminology.

## Advanced tools correction

Advanced tools no longer owns or duplicates saved records. Its overview contains
only Game identity diagnostics, Exact-ID IGDB compatibility, Manual research,
Custom analysis, and Examples and technical demos. Custom analysis, Manual
research, context handoff, and saved-context replacement confirmation remain.

## Screenshot refresh

The exact verified candidate refreshes the three current React screenshots at
their existing paths:

- `docs/assets/current/react-provider-neutral-research-route.png`;
- `docs/assets/current/react-profile-and-steam-result-families.png`;
- `docs/assets/current/react-structured-review-decision-workflow.png`.

Each capture uses real Chrome at 100% page zoom with synthetic/fake loopback data,
retains the screenshot's prior scene purpose, visibly includes the new shared
header, and must pass PNG signature, IHDR dimension, metadata/privacy, and hash
checks. Fixed v0.9 tag and Release assets remain immutable.

## Verification matrix

| Gate | Required evidence |
| --- | --- |
| Focused frontend | App shell, Saved work request/focus/state, Project Records lifecycle, Custom handoff/replacement |
| TypeScript | `npm.cmd run typecheck` from `frontend/` |
| Full frontend | Canonical default-parallel `npm.cmd test -- --run`, with conclusive file/test counts |
| Production build | Module count, output assets, and unchanged chunk-size advisory |
| Browser | Health-only mount, Saved overview/leaf, records lifecycle, handoff, five Advanced tools, state/focus/request/URL/storage/console checks |
| Responsive | 320, 390, 640, 768, 1024, 1280, and 1440 CSS pixels without horizontal overflow |
| Real Chrome | User-visible page zoom exactly 200%, complete interaction and reflow acceptance |
| Preservation | Exactly 23 FastAPI operations, 22 health capabilities, no backend/package/lock/Vite/WebExtension diff |
| Static | Terminology, no history path/data/type, encoding/EOL/links/modes/privacy, `git diff --check`, staged-tree equality |

The verified candidate passed 86 focused tests across 3 files, TypeScript
typecheck, all 810 frontend tests across 46 files, and the production build of
608 modules. The build emitted `index.html`, one CSS asset, and one JavaScript
asset; the pre-existing greater-than-500-kB JavaScript chunk advisory remained
visible and unchanged. Four focused backend preservation tests passed with the
Maintenance.10A Starlette warning promoted to an error, confirming the unchanged
23 operations, 22 health capabilities, and Project Records routes.

Browser acceptance covered the health-only initial route, zero-request Saved
work overview, explicit records loading and lifecycle, decision open/close,
deletion, saved-context replacement, research and Custom Analysis continuity,
the five-tool Advanced overview, stable URL, and a request ledger with no history
path. The 320, 390, 640, 768, 1024, 1280, and 1440-pixel matrix had no horizontal
overflow. User-established real Chrome 200% was confirmed by a 1536-pixel outer
width, 768-pixel inner width, and device-pixel ratio 2.5; the full interaction
matrix ended with no console warning or error.

The refreshed native PNGs are 1765×1500, contain only `IHDR`, `IDAT`, and `IEND`
chunks, and have no text or EXIF metadata. Their SHA-256 hashes are:

- `react-provider-neutral-research-route.png`:
  `90214412f3a1b65689a9551d9f097b9cfe44555ce67ec0f1b8f925c78c8262f0`;
- `react-profile-and-steam-result-families.png`:
  `eab84e7cb48ba8cc620642ceff2300daa43b7a3e37c98130593037ce427d3ff4`;
- `react-structured-review-decision-workflow.png`:
  `a01740a07609cf1d2f5d9d8f61fef226605975d30e5808fec2196fd88d24d34b`.

Backend full pytest, hostile full pytest, canonical CLI verification, all live
providers, native Windows Save As, WebExtension browser handoff, Docker,
deployment, authentication, multi-user work, and tag/Release action are omitted —
not passed — for this frontend-only slice.

## Non-goals and future G12 relationship

G12.0 implements no report retention, capture, model, bundle, list/read/delete
API, frontend history fetch, reopen, download-from-history, delete-from-history,
or refinement. It adds no browser-storage fallback.

G12.1 storage, G12.2 history capture/API, G12.3 real Recent reports, and G12.4
refinement remain separate future slices requiring explicit approval. Nothing in
this contract presents them as shipped or authorizes their implementation.

## Delivery path

The approved path is local-only feature branch/worktree, bounded implementation,
focused/full verification, browser and screenshot acceptance, material commit,
fresh moved-main check, fast-forward local `main`, first push and complete native/
direct/GitHub read-back, compact two-file pushed-status correction, second push,
and final reconciliation. The feature branch is not pushed. There is no pull
request, merge commit, force push, tag, GitHub Release, or Release metadata action.
