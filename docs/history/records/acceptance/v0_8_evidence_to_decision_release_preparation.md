# v0.8 Evidence-to-Decision Release Preparation and Exact-Target Acceptance

## 1. Purpose and authority

This document is the canonical repository record for **Phase 5E-E4 — v0.8
Evidence-to-Decision Release Preparation and Exact-Target Acceptance**. It
freezes the selected Release identity, candidate capability scope, exclusions,
draft Release notes, future tag-target rule, and exact-target acceptance record.

Phase 5E-E2 and Phase 5E-E3 were completed as prior web-based, read-only
decisions. E2 selected the next Release-identity outcome after E1 closed the
reviewer-story gap; E3 selected the v0.8 identity and final acceptance contract.
They had no repository implementation branch, commit, merge, push, or milestone
row. The initial E4 attempt created two local drafts but stopped before staging,
commit, merge, or push when browser acceptance exposed a real decision-
continuity atomicity and read-back blocker.

Phase 5D-D1.3 was separately approved, implemented, and delivered to correct
that blocker. This E4 continuation resumes from the D1.3 pushed authority and
performs a fresh exact-tree acceptance from the beginning. E4 is the first
repository formalization of the legitimate E2/E3 decisions; it does not invent
repository delivery history for E2 or E3 and does not present the stopped initial
attempt as a delivered slice.

E4 prepared the candidate and did not itself create or publish the annotated tag
or GitHub Release. A later separately authorized complete Release follow-through
created both at the fixed material target and performed the post-Release authority
sync recorded below. GitHub pushed `main`, [AGENTS.md](../../../../AGENTS.md), and
[PROJECT_HANDOFF.md](../../../../PROJECT_HANDOFF.md) remain higher authority for current
repository state. Historical milestone statements remain time-scoped evidence,
not standing implementation approval.

## 2. Verified continuation baseline

E4 continuation started from the following independently verified authority:

| Item | Verified value |
| --- | --- |
| Repository | `Josh-Gamer/game-market-intelligence-agent` |
| GitHub pushed `main` | `cf4c6b525c78855b1cbec43928d545834b53ecbe` |
| Commit title | `docs: record Phase 5D-D1.3 push status` |
| Sole parent | `b68ef60ab8b26e0ce694182c12c90869f3164df1` |
| Commit tree | `946d23f004b9956d8f9daf050c2370486fa15ac6` |
| D1.3 material implementation | `b68ef60ab8b26e0ce694182c12c90869f3164df1` — `fix: harden decision continuity save atomicity` |
| D1.3 sole parent | `bd2fdc08567f7e78bac29f15eb67d11e1917f075` |
| Fixed v0.7 annotated tag | `v0.7-intake-continuity` |
| Fixed v0.7 tag object | `3f3cd510e66b5e23a8dc4311a8b10eee55d319d9` |
| Fixed v0.7 peeled target and merge base | `708caad3a40cf64ba0ba70d930e79aa153af55f2` |
| v0.7 target to continuation baseline | 102 commits ahead, 0 behind |
| Proposed v0.8 tag at continuation start | Absent locally and on `origin` |

The recent E1, verification-governance, and D1.3 chain was:

```text
4da8ddd3daec273fbd166e264d2e3e771550f5f9
  docs: refresh current React reviewer story and asset
917cd14dba2541c524dd0e164ae230f61e604d74
  docs: record Phase 5E-E1 push status
4ccfbe77dbebb80850d062ec6698127c73b22c77
  docs: govern Codex execution and browser verification
e4916af2bf6beb97ffe8cfd495df5457aed3258b
  docs: record Codex execution governance push status
8a18297a054f6fe6e7f440a4ab861d4d866514a1
  docs: align browser verification authority
bd2fdc08567f7e78bac29f15eb67d11e1917f075
  docs: record browser verification authority push status
b68ef60ab8b26e0ce694182c12c90869f3164df1
  fix: harden decision continuity save atomicity
cf4c6b525c78855b1cbec43928d545834b53ecbe
  docs: record Phase 5D-D1.3 push status
```

Native Git established the annotated tag object, peeled target, direct remote
refs, ancestry, 102/0 comparison, and proposed-tag absence. The available
GitHub connector independently returned the same latest `main` commit and
recent chain. The connector exposed no GitHub Release metadata interface, and
Computer Use and `gh` were not authorized, so the repository-recorded v0.7
Release ID, draft/prerelease state, and publication timestamp were not
independently read back from the live Release UI or API during E4 continuation.

## 3. Initial E4 blocker and D1.3 closure

The initial E4 attempt was an uncommitted diagnostic run against pushed `main`
`bd2fdc08567f7e78bac29f15eb67d11e1917f075`. It stopped after a valid Custom
result with legitimately omitted optional project context produced this unsafe
sequence:

```text
POST /api/projects returned 422
→ manifest, run, snapshot, and decision files were nevertheless published
→ Project Records advertised Saved decision available
→ the explicit decision-context read returned 422
```

The response contradicted durable state, the advertised availability did not
imply readable context, and the failed create violated the required atomic
zero-state boundary. The initial E4 drafts and test observations were preserved,
but none of that attempt was staged, committed, merged, pushed, or treated as the
v0.8 acceptance result.

Phase 5D-D1.3 separately delivered the material implementation
`b68ef60ab8b26e0ce694182c12c90869f3164df1` and pushed-status correction
`cf4c6b525c78855b1cbec43928d545834b53ecbe`. It established one canonical
completed Custom context for the manifest and private projection, validates and
reads back the complete staged manifest/run/snapshot/decision bundle before
publication, and leaves zero published record, sidecar, staging directory, or
tombstone after a rejected new create. Exact replay remains successful,
conflicts are not rolled back, and saved-decision availability now uses the same
complete integrity contract as explicit read-back.

D1.3 preserved exactly ten local method/path operations, public schema `3c.3`,
mock default, optional OpenAI competitor-summary-only behavior, deterministic
analyzers, current-run normalized `cmp-*` / `fb-*` evidence, metadata-only
default, the one bounded opt-in private projection, and existing plaintext
privacy/retention limits. The continuation acceptance below reruns those trust
guarantees on the exact E4 candidate tree; D1.3's earlier results remain
historical evidence only.

## 4. Release identity

E4 formalizes exactly:

```text
Version: v0.8
Release title: v0.8 — Evidence-to-Decision Workflow
Annotated tag: v0.8-evidence-to-decision
```

The external product meaning is:

```text
Human-reviewed bounded intake
→ backend-owned evidence
→ structured cited analysis
→ analyst-owned decisions
→ bounded historical continuity
```

`v0.8` is appropriate because the increment adds several coherent analyst
workflow stages beyond the v0.7 intake checkpoint rather than a patch-only
correction. `v0.7.x` would understate the product increment. `v1.0` is not
selected because the product remains deliberately local-only, bounded,
offline-default, manually supplied, and non-production, with live research,
auth, deployment, and general history intentionally excluded.

## 5. Product increment

The Release increment is organized by the current user workflow rather than by
commit chronology.

### 5.1 Manual Intake and analyst preparation

- A shared MUI theme and primitives foundation supports the four-mode React
  workspace while repository-authored visuals remain in external CSS Modules.
- Bounded competitor and feedback batch entry creates planning candidates, not
  evidence.
- Explicit bounded candidate file import reads only selected Manual Intake files
  to create non-evidence Candidate rows; Custom Analysis still does not read
  externally selected File contents in React.
- Human review states, selected atomic review actions, exact missing-field
  blockers, blocker-to-field navigation, bounded find, independent sorting, and
  card-density controls keep analyst preparation explicit and inspectable.
- Exactly one explicitly saved browser-local draft supports bounded recovery.
  Current in-memory state remains authoritative; there is no autosave, named
  draft set, history, backend persistence, or Project Records reuse.
- Only complete **Approved for mapping** rows become fresh in-memory competitor
  CSV and feedback TXT/CSV Files. Mapping approval controls handoff and is not
  evidence acceptance.
- Custom Analysis requires a fresh successful Preview before Run. Backend
  ingestion and normalization alone create current-run `cmp-*` / `fb-*`
  evidence.

### 5.2 Structured Review and analyst decisions

- Strict public schema `3c.3` drives the fail-closed Structured Review.
- Analysts can inspect exact normalized evidence behind cited findings without a
  request, URL change, persistence write, or second evidence interpretation
  path.
- Local Review section navigation and focus return preserve accessible
  orientation.
- The current response supports an analyst-owned shortlist across opportunities,
  risks, and recommendation candidates.
- Each shortlisted item supports four explicit dispositions and one optional,
  bounded analyst note.
- **Review source item** and the matching **Back to shortlist decision** action
  preserve shortlist-to-source and source-to-shortlist focus continuity without
  changing triage, URL, history, or network state.

### 5.3 Decision continuity and historical inspection

- Successful Custom save remains metadata-only by default.
- An explicit save-time opt-in can capture one immutable, snapshot-scoped
  decision projection containing shortlisted generated items, analyst decision
  data, safe scope/trace, and only referenced normalized evidence.
- Completed Custom context, including legitimately omitted optional fields, is
  canonicalized once for both the public manifest and private projection.
- The complete manifest/run/snapshot/decision bundle is staged, read back,
  compared, and semantically validated before publication. A rejected new create
  leaves no durable project, sidecar, staging directory, or tombstone.
- Saved-decision availability uses the same complete integrity contract as the
  explicit read; availability therefore implies readable bounded context.
- Ordinary Project Records list/show remains display-safe. The explicit,
  run-scoped `Cache-Control: no-store` decision-context read is the sole sensitive
  read and the sole tenth local API operation.
- Historical context is rendered separately as read-only; it does not restore
  live triage, edit or resave decisions, rerun analysis, or create general run
  history.
- Bounded historical find and section/Back focus navigation are component-local,
  process-memory-only, request-free, URL/history-free, and persistence-free.
- Private sidecars are plaintext JSON with no application-layer encryption,
  automatic TTL, or secure-erase guarantee. Backups and cloud-synced folders
  remain outside application control.

### 5.4 Reviewer readiness

- The current-main React evidence asset is a direct 1920 × 1440 capture at
  `docs/assets/current/react-structured-review-decision-workflow.png`.
- Fixed v0.7 and v0.6 assets remain correctly described as historical evidence;
  Streamlit remains the current credential-free reference asset.
- The core reviewer narrative is seven beats rather than a control audit.
- E1's 5:14 timed dry run, approximately 166-word product-first pitch, and browser
  evidence remain historical reviewer-readiness proof.
- E4 continuation performs a new 5–8 minute timed dry run and a fresh real-browser
  acceptance covering the four-mode shell, current Custom workflow, Preview/Run,
  Review, evidence inspection, shortlist/source focus continuity, D1.3 save/read
  guarantees, expected network, clean console, 320/390/640 reflow, and mandatory
  real Chrome 200% acceptance.

## 6. Stable boundaries

v0.8 preserves all of the following:

- React is the primary analyst and product-evolution surface.
- Streamlit is the stable credential-free reference surface; CLI remains
  supported.
- FastAPI remains local-only and exposes exactly ten method/path operations.
- Public Markdown and JSON remain schema `3c.3`.
- The deterministic mock is the default and requires no credential or network.
- Optional OpenAI remains limited to competitor-summary generation over bounded
  normalized competitor records.
- Player themes, opportunities/risks, recommendation candidates, and the
  executive snapshot remain deterministic and provider-independent.
- Accepted evidence exists only after backend normalization into current-run
  `cmp-*` / `fb-*` records.
- Mapping approval is not evidence acceptance.
- Project save remains metadata-only by default.
- No raw upload or copied-input retention is added.
- No full generated Markdown/JSON report snapshot retention is added.
- The single C1 browser draft remains separate from Project Records.
- Private decision continuity remains explicit, opt-in, immutable, bounded, and
  read-only after capture.

## 7. Explicit exclusions

v0.8 does not add or claim:

- live research, scraping, crawling, Steam integration, or another source
  connector;
- URL fetching, validation, freshness, credibility, or source scoring/ranking;
- automatic evidence extraction or a durable candidate registry;
- multiple or named drafts, autosave, automatic restore, draft history, or
  cross-device sync;
- arbitrary project creation/editing/rename, saved-file recovery, or automatic
  rerun;
- general run history, decision edit/resave/revision/history, current-versus-
  historical comparison, replay, or cross-run identity/semantic matching;
- copied raw-upload retention or full generated report snapshots;
- auth, deployment, background jobs, generated clients, multi-user behavior, or
  production infrastructure;
- provider, analyzer, accepted-evidence, report, API, or public schema expansion;
- schema migration; or
- GTM strategy, localization advice, market sizing, revenue forecasting, launch
  guidance, or representative market claims.

## 8. Published GitHub Release notes

The following 5,460-character body was published unchanged in the separately
authorized GitHub Release
[`v0.8 — Evidence-to-Decision Workflow`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.8-evidence-to-decision).

### v0.8 — Evidence-to-Decision Workflow

v0.8 advances Game Market Intelligence Agent from an intake-focused checkpoint
into a complete bounded analyst workflow. Analysts can explicitly review
supplied competitor and player-feedback candidates, hand approved mappings into
backend-owned evidence normalization, inspect cited findings in Structured
Review, record their own shortlist decisions, and optionally preserve only that
selected decision context for later read-only inspection.

The workflow remains local, offline-default, manually supplied, and transparent
about its limits. It does not perform live research, scraping, URL verification,
source scoring, automatic rerun, or full report retention.

#### What changed since v0.7

v0.7 established the Analyst Intake and Continuity checkpoint. v0.8 connects
that bounded intake to fresh backend normalization, structured cited review,
analyst-owned triage, and explicit immutable historical decision context. The
result is one coherent path from human-reviewed supplied inputs to inspectable
evidence, current-response decisions, and bounded read-only continuity.

#### Manual Intake

- Prepare competitor and player-feedback candidates through bounded batch entry
  or explicit candidate file import.
- Review rows explicitly, use selected atomic actions, correct exact mapping
  blockers, and navigate directly to the first missing field.
- Use bounded find, independent sorting, density controls, and one explicit
  browser-local saved draft without turning candidates into evidence.
- Hand off only complete Approved for mapping rows as fresh in-memory Files, then
  complete a new Custom Analysis Preview before Run.

#### Structured Review and analyst decisions

- Inspect schema `3c.3` findings and the exact normalized `cmp-*` / `fb-*`
  evidence behind citations.
- Navigate Review locally with accessible focus continuity and no extra request.
- Shortlist opportunity, risk, and recommendation candidates; apply one of four
  dispositions and an optional bounded analyst note.
- Move from a shortlist decision to its source item and back without losing
  triage, note, URL, or browser-history state.

#### Decision continuity

- Keep metadata-only save as the default.
- Explicitly opt into one immutable snapshot-scoped projection containing only
  shortlisted generated item context, analyst decisions, safe scope/trace, and
  referenced normalized evidence.
- Decision-continuity creation canonicalizes omitted optional context once,
  validates the complete private bundle before publication, leaves no durable
  record after a rejected new create, and reports saved-decision availability
  only for context that passes the explicit read-back integrity contract.
- Open sensitive context only through **Open saved decision**, then inspect it in
  a separate read-only historical view with bounded local find and focus
  navigation.
- Historical context cannot edit or resave a decision, restore live triage,
  recover files, rerun analysis, or become general run history.

#### Trust and privacy boundaries

Mapping candidates and review states are planning data, not accepted evidence.
Only backend normalization creates current-run evidence IDs. Citations are
validated before render/export; `evidence_audit` remains citation coverage and
`source_register` remains supplied source-metadata grouping rather than source
scoring. Private continuity sidecars are opt-in plaintext JSON with no
application-layer encryption, automatic TTL, or secure-erase guarantee. Raw
uploads, full local paths, raw provider responses, and full generated reports
are not retained.

#### Demo path

Use the React seven-beat walkthrough for the complete analyst story: bounded
intake, explicit mapping, backend-owned evidence, Structured Review, analyst
triage, opt-in continuity, and read-only historical close. Use the checked-in
Hades example in Streamlit mock mode for the shortest credential-free evidence
proof. CLI examples remain available for headless shared-service verification.

#### Verification

The exact v0.8 candidate tree is required to pass offline Python formatting,
lint, typing, and tests; frontend typecheck, canonical default-parallel Vitest,
and production build; deterministic CLI and service smoke; React seven-beat,
request/state, keyboard/focus, 320/390/640 reflow, and required real Chrome 200%
acceptance; reviewer-asset integrity/privacy; and staged/commit/merge tree
identity checks. The factual E4 acceptance record appears in Section 10.

#### Limitations

The input set remains small, manually supplied, illustrative, and not
statistically representative. Deterministic English keyword rules are
reproducible signals, not market measurements. Recommendation candidates and the
executive snapshot are bounded analysis/inference rather than strategy,
forecasting, localization, market sizing, or launch advice. Source connectors,
live collection, general history, auth, deployment, and production operations
remain out of scope.

#### Compatibility and upgrade

Public Markdown/JSON schema remains `3c.3`; existing bounded inputs, checked-in
examples, mock-default behavior, optional OpenAI competitor-summary-only mode,
and metadata-only project records remain compatible. v0.8 requires no schema or
stored-record migration. Existing v0.7 users can continue using the same local
setup and stable Streamlit/CLI analysis paths; newer React workflow stages are
additive within the same local modular-monolith boundary.

## 9. Fixed Release-target contract

The fixed Release target is material Phase 5E-E4 implementation commit
`e9479b22df34756aa5e90702290fbe61b3efd5bb`, tree
`935706eca496966b4a6493bab954499afa7806c3`. Annotated tag
`v0.8-evidence-to-decision`, tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peels exactly to that commit, and
published GitHub Release ID `359781791` uses that tag.

The later E4 pushed-status commit
`4705ec6ee9429193581a3c01b43779a7b6805055` and the post-Release authority-sync
commit advance `main` without replacing or moving the fixed Release target. The
authority-sync commit and resulting current pushed `main` are resolved after the
second push rather than recursively recorded inside that commit.

## 10. Acceptance matrix

The matrix uses these statuses literally: **Passed** means the named check was
performed successfully; **Omitted** means it was intentionally not run;
**Not independently verified** records an authority or UI fact the available
surface could not prove; **Blocked** means a required gate failed or could not
continue; and **Not applicable** means the item was outside E4 acceptance.

| Area | Status | E4 evidence |
| --- | --- | --- |
| Git/GitHub continuation authority | Passed | Native Git and the GitHub connector aligned on pushed `main` `cf4c6b5…`; v0.7 object/target, 102/0 comparison, and v0.8 tag absence were verified. |
| Initial E4 attempt | Blocked — historical | The first uncommitted attempt stopped on the omitted-context rejected-but-persisted regression; D1.3 corrected it separately, and none of that attempt is reused as continuation acceptance. |
| Worktree Python authority | Passed | `.venv\Scripts\python.exe`, `sys.executable`, package/API imports, editable distribution metadata, `direct_url.json`, editable root, and site directories all resolved only to this continuation worktree. |
| Static documentation and exact scope | Passed | Final primary scope is exactly `PROJECT_HANDOFF.md` plus this new document. Complete diffs, heading/fence/table/link structure, UTF-8 without BOM, LF/final LF, whitespace, `100644` mode, secret/machine-path, Environment-unchanged, and Git static checks passed. |
| Python acceptance | Passed | Ruff format checked 108 files, Ruff lint passed, mypy passed 39 source files, and the fresh full offline suite passed 360/360 tests. The sole warning was the existing Starlette deprecation warning. |
| Runtime contracts | Passed | Static/API inspection confirmed exactly ten method/path operations, public schema `3c.3`, deterministic mock default, optional OpenAI competitor-summary-only behavior, deterministic analyzers, and normalized current-run `cmp-*` / `fb-*` evidence. |
| Frontend acceptance | Passed | Typecheck passed; canonical default-parallel Vitest passed 25/25 files and 478/478 tests without retry or Worker/RPC error; the production build passed over 596 modules. The existing chunk-size advisory remained informational. |
| CLI and services | Passed | CLI catalogue plus external-root Hades Markdown/JSON generation passed at schema `3c.3`; Streamlit Hades rendered 2 competitors, 4 feedback records, 4 themes, 4 opportunities/risks, 4 recommendations, evidence register, and both exports; FastAPI `127.0.0.1:8011`, Vite `127.0.0.1:5173`, direct/proxy health, and React route behavior passed. |
| React seven-beat browser flow | Passed | Fresh Manual Intake-to-Custom flow proved mapping-not-evidence copy, Preview/Run normalization, evidence inspection, three-family triage, source/Back focus, opt-in disclosure, a safely controlled rejected create with zero durable state, exact frozen-capture retry, one complete private bundle, display-safe list/show without decision prefetch, exactly one explicit `no-store` read, read-only history, and metadata-only compatibility. Console remained clean and requests stayed expected/local. |
| Responsive reflow | Passed | Actual 320, 390, and 640 CSS-pixel widths had no page-level horizontal overflow, clipping, or loss of function. Save disclosure, blocker wrapping, keyboard repair focus, Project Records, historical context, and close/Back focus remained usable at every width. |
| Real Chrome 200% | Passed — user-established | Automation could not both set exact page zoom and authoritatively observe browser chrome. The user set Chrome page zoom to 200% on the approved test page and visibly confirmed that exact value; the coding agent then passed in-page reflow, evidence inspector, replacement dialog, keyboard/focus, historical read, `no-store`, console, and expected-network acceptance without changing or restoring zoom. |
| Timed walkthrough | Passed | The fresh exact-tree seven-beat dry run completed in 6:35, within the 5–8 minute target. E1's 5:14 remains separately labeled historical evidence. |
| Reviewer assets | Passed | The current PNG is valid 1920 × 1440 with SHA-256 `801d8213c3498f0c607333166a48dad2c5c625ae44e598accb198fe620998264`; visual privacy review found only synthetic reviewer-safe content. Current Streamlit, historical v0.6, and fixed v0.7 assets remained byte-identical, and links/captions/claims stayed correctly scoped. |
| Live GitHub Release metadata | Passed — post-Release | Native Git read back annotated tag object `a31416ecc23af36a00400ca8157bc08d4630fc52` and peeled target `e9479b22df34756aa5e90702290fbe61b3efd5bb`. Connected signed-in Chrome read back published Release ID `359781791`, exact title and 5,460-character body, latest/non-draft/non-prerelease flags, publication timestamp `2026-07-25T14:55:49Z`, Release URL, tag, and material commit. The connector still exposes no Release interface; `gh` remained prohibited and unused. |
| Native file picker, native Save As, disk download read-back | Not applicable | E4 claims neither native-dialog coverage nor browser download read-back; current release-readiness claims do not depend on them. |

All required pre-commit acceptance gates passed on the continuation candidate.
The final staged scope/tree and post-commit/merge/push identities are checked by
the delivery procedure without inserting a recursive or fake SHA placeholder in
this pre-commit document.

## 11. Environment position

**Environment correction deferred and non-blocking.**

Tracked Setup uses bare `python` only to bootstrap `.venv` when the environment
is missing. Subsequent Python setup, quality, Streamlit, and FastAPI actions use
the worktree-local `.venv\Scripts\python.exe`. E4 independently verified the
existing current-worktree interpreter, Python requirement, editable distribution
metadata, `direct_url.json`, package imports, API import, editable root, and site
directories. No Setup failure, wrong interpreter, wrong import root, or
reproducibility blocker was demonstrated.

`.codex/environments/environment.toml` was reviewed without modification. A
future Environment correction remains a separate execution-affecting config
slice and is not approved by E4.

## 12. E4 authorization boundary and Release follow-through

E4 itself did not authorize or perform tag creation/push, GitHub Release writes
or live Release read-back, post-Release authority sync, a pull request, a remote
feature-branch push, or Environment modification. That remains the correct
historical boundary of the preparation slice.

A later explicit user authorization separately approved the complete Release
follow-through for exact tag `v0.8-evidence-to-decision` at exact material target
`e9479b22df34756aa5e90702290fbe61b3efd5bb`, published Release
`v0.8 — Evidence-to-Decision Workflow`, live tag/Release read-back, this compact
post-Release authority sync, its commit, the second `main` push, and final
verification. Before this sync, tag creation/push, Release publication, and live
read-back succeeded with the fixed metadata recorded above.

The later authorization does not permit moving, deleting, or recreating the tag;
creating a pull request or remote feature branch; changing Environment, runtime,
API, schema, provider, analyzer, evidence, storage, privacy, retention, reports,
exports, dependencies, configuration, or assets; or implementing an adjacent
slice. The authority-sync commit and resulting pushed `main` are resolved after
delivery rather than self-recorded inside this commit.
