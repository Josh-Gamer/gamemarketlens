# v0.9 Provider-Neutral Game Research Release Preparation and Exact-Target Acceptance

## 1. Purpose and authority

This document is the canonical repository record for `Maintenance.7 — v0.9
Provider-Neutral Game Research Release Preparation and Exact-Target Acceptance`.
It freezes one release identity and prepares one exact candidate. Maintenance.7
itself created no tag, draft or published GitHub Release, Release metadata, or
uploaded asset. The separately authorized Maintenance.8 Release-qualified
follow-through later published that exact fixed candidate and completed the bounded
post-Release authority sync recorded in Section 13.

GitHub pushed `main` at an explicitly resolved commit remains the primary
repository authority. `AGENTS.md` and `PROJECT_HANDOFF.md` remain higher authority
than this subject record for stable governance and current operational state.
Historical statements, plans, fixed tags, and published Releases do not grant new
execution authority.

## 2. Verified starting authority

- Repository: `Josh-Gamer/game-market-intelligence-agent`.
- Initial pushed `main`: `f7d652e1526865595e4e56c52cd2f475136fb4a3`
  (`docs: record Maintenance.6 push status`), tree
  `4ceebb1adee8425200079f36792c1486262eb5ee`, sole parent
  `e36063c9e2bd394154e3f395ca4509a62d4fb050`.
- Maintenance.5 material: `2d8627657cca85af066d581611ac9afdee9e173c`
  (`refactor: retire Streamlit reference surface`); its pushed-status commit is
  `a0d03516c9d64fabd12fc9108716b9a27ee28377`.
- Maintenance.6 material: `e36063c9e2bd394154e3f395ca4509a62d4fb050`
  (`refactor: move Python runtime into backend`), tree
  `0cfee1dcb03c3e90567586d3fa21944ef3291455`, sole parent
  `a0d03516c9d64fabd12fc9108716b9a27ee28377`; its pushed-status commit is the
  initial `main` above.
- Latest fixed tag: annotated tag `v0.8-evidence-to-decision`, tag object
  `a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled target
  `e9479b22df34756aa5e90702290fbe61b3efd5bb`.
- Latest published Release: GitHub Release ID `359781791`, title
  `v0.8 — Evidence-to-Decision Workflow`, published, not draft, not prerelease,
  selected by GitHub's latest-Release endpoint, with no uploaded assets.
- The fixed v0.8 target is an ancestor of the initial `main`; the exact distance
  is 228 commits ahead and 0 behind.
- At preparation start, `v0.9-provider-neutral-game-research` was absent from
  local refs, fetched refs, the direct remote, and GitHub. A GitHub Release and
  draft Release for that tag were also absent. The local-only feature branch was
  absent locally and remotely, and the repository had no open pull request.
- Native Git, direct-remote, and GitHub views agreed on the initial `main`; all 48
  linked worktrees were clean and local `main` was 0 ahead / 0 behind
  `origin/main`.
- Repository metadata was non-blocking input: the repository was private, used
  `main` as its default branch, was not archived, had no declared license, topics,
  or homepage, and retained its existing description. Maintenance.7 changes none
  of those fields.

The ordinary native HTTPS fetch first encountered a command-runner transport
reset while generic and Git-specific HTTP proxy variables were process-scoped to
an unusable loopback endpoint. Windows User/Machine proxy scopes and Git proxy
configuration had no matching persistent entries; DNS resolved independently,
and SSH overrides were not relevant to the HTTPS remote. The repository-governed
command-scoped recovery procedure discovered and validated one user-controlled
loopback proxy core against the exact remote `main`, then used it only for the
authorized Git read. No repository, Windows, Git, proxy-core, DNS, or Codex
Environment setting was persisted or modified, and no provider or live-source
permission was implied.

## 3. Release identity

```text
Version: v0.9
Release title: v0.9 — Provider-Neutral Game Research
Annotated tag: v0.9-provider-neutral-game-research
```

`v0.9` is the complete product increment since v0.8. A `v0.8.x` identity would
understate the combined provider-neutral search/report workflow, bounded Steam
player feedback, automatic-report presentation and trust work, cross-surface brand
foundation, Streamlit retirement, and Python workspace migration. `v1.0` is not
appropriate while the product remains local-only and offline-default, without
authentication, deployment, multi-user operation, general automatic-report
history, or a production operating contract.

The Python package remains `game-market-intelligence-agent` version `0.1.0`.
GitHub product Release identity is intentionally independent from internal
metadata for a wheel that is not published as a Release asset.

## 4. Candidate product increment since v0.8

### Provider-neutral game search and selection

One explicit Search calls the aggregate operation and retains the strict IGDB and
Wikidata provider records inside deterministic unified matches. The analyst must
explicitly select one match; there is no automatic confirmation. The always-visible
metadata-language control has exactly English (`en`) and Simplified Chinese
(`zh-Hans`), while platform, region, and release/edition remain advanced hints.
Search and selection alone create no report, evidence, persistence, URL state, or
browser-storage state.

### Bounded profile report dispatch

The selected identity dispatches one existing compatible report: IGDB-only,
Wikidata-only, or conflict-aware combined IGDB + Wikidata. An ordinary combined
source failure may publish a truthful one-source partial. Both sources remain
separate records; there is no truth winner or independent triangulation claim.
Every published claim remains traceable through a validated fact to a Source
Record.

### Bounded Steam player-feedback report

Only a selection with an exact IGDB member may bind a reviewed Steam AppID and
expected title. The compatible profile report and the Steam result remain separate
families. The Steam path uses the exact-ID IGDB profile, one bounded Store product
page, and fixed recent English/Simplified-Chinese positive/negative review strata.
It publishes aggregate English paraphrases and count-only coverage. It does not
infer nationality, residence, region, prevalence, representative sentiment, or
representative market evidence. The optional exact-local-origin Chrome/Edge
handoff imports no Cookie, session, account, payment, history, or broad browser
storage state. Raw reviews, browser capsules, source responses, and reports are
not retained.

### Automatic-report readability and trust

The shared presenter keeps concise scope and the critical limitation visible and
places secondary trust and technical details in native disclosures. It derives the
actual nested Source Record count, displays all five non-scoring section statuses
including zero counts, provides a responsive twelve-section index, and preserves
Top-finding-to-claim and evidence-inspector focus round trips. Report, Evidence,
Markdown, and JSON are current-response surfaces with browser-local downloads.
None is a confidence, completeness, credibility, freshness, or quality score.

### Custom Analysis and analyst decision workflow

Custom Analysis retains bounded supplied competitor and player-feedback inputs,
Preview-before-Run, and backend normalization into stable `cmp-*` / `fb-*`
evidence. Structured Review supports cited finding inspection, analyst shortlist,
disposition, bounded notes, and a deterministic decision brief. Saving is
metadata-only by default; explicit opt-in may retain one bounded immutable
read-only decision projection. Raw uploads and full generated reports are not
retained.

### Cross-surface product foundation

The canonical GMI brand covers the React SVG mark, favicons, and four
WebExtension PNG icons. React is the complete current product/reviewer UI; the CLI
is the shortest credential-free headless proof; Streamlit is retired from current
runtime while its v0.8 screenshot remains historical evidence. The top-level
`backend/` directory owns the Python modular monolith, with `frontend/` and
`webextension/` as sibling workspaces. This structure keeps future Docker and
deployment work eligible, but neither is implemented or claimed by v0.9.

## 5. Stable trust and architecture boundaries

- Local, offline-default, bounded, and current-response-oriented.
- Exactly 23 FastAPI method/path operations and 22 health capabilities.
- Public current-analysis schema `3c.3`; automatic-report schemas
  `automatic_research_report_v1` and `general_game_report_v1`.
- No generic chatbot, crawler, broad connector framework, or representative
  market-research claim.
- No source truth, credibility, freshness, completeness, usefulness, or quality
  scoring.
- No model-owned public prose, trusted IDs, or publication decision. Python owns
  validated public projection and claim → fact → source relationships.
- No automatic-report history, automatic rerun, reopen, regeneration, or
  refinement.
- No authentication, deployment, multi-user operation, or Docker requirement.
- No raw input, raw provider response, browser capsule, or full report retention.
- The optional decision sidecar is bounded plaintext JSON without application-
  layer encryption, automatic TTL, or secure-erase guarantee.
- IGDB D1 remains **Valid Fail — quality thresholds failed** and constrains broad
  claims about the IGDB name-search helper.
- Fixture, synthetic, and fake browser acceptance is not live-provider quality
  acceptance.

## 6. Compatibility and upgrade guidance

- The fixed v0.8 tag and tree remain immutable.
- Streamlit is removed from current `main`; the CLI is the current shortest
  credential-free proof and FastAPI + React is the interactive reviewer path.
- Python installation, CLI, FastAPI, and verification commands now run from
  `backend/`. The tracked configuration sample is `backend/.env.example`; an
  optional local file belongs at `backend/.env`.
- The project-storage root remains backend startup configuration and is never
  selected by or disclosed to the browser.
- Import package `game_market_intel`, FastAPI entrypoint
  `game_market_intel.api.app:app`, CLI module `game_market_intel.cli`, and API
  paths remain unchanged.
- Schema `3c.3` and both automatic-report schema identifiers remain unchanged.
  Stored Project Records require no migration.
- No wheel or binary Release asset is promised. GitHub-generated source archives
  include the tracked `backend/data` tree; a wheel alone does not.
- Package version remains `0.1.0`.
- Docker and deployment are deferred, not rejected or removed from future
  eligibility.

## 7. Explicit exclusions

This preparation and the future v0.9 Release do not claim Docker or containers,
cloud/public deployment, authentication, multi-user operation, a database or
object store, automatic-report history/reopen/refinement, new sources or providers,
live-provider acceptance, source scoring, representative sentiment or market
claims, GTM strategy, localization advice, market sizing, forecasting, a general
crawler/search agent, a public-repository transition, a license decision, native
Windows Save As proof, or uploaded Release binaries/assets.

## 8. Canonical annotated-tag message

```text
v0.9 — Provider-Neutral Game Research

Adds one explicit provider-neutral game Search and selection workflow, bounded
IGDB-only, Wikidata-only, and conflict-aware combined profile reports, plus the
separate bounded bilingual Steam player-feedback result for exact IGDB members.

Preserves inspectable claim → fact → source evidence, current-response downloads,
and the local, offline-default product boundary.
```

## 9. Canonical GitHub Release body

````markdown
# v0.9 — Provider-Neutral Game Research

v0.9 moves Game Market Intelligence Agent from v0.8's supplied-input evidence-to-
decision checkpoint to a complete local provider-neutral selected-game research
workflow—without weakening its bounded evidence, privacy, or offline-default
contracts.

Search for a game once, inspect deterministic unified matches that retain their
IGDB and Wikidata records, select one explicitly, and generate the compatible
IGDB-only, Wikidata-only, or conflict-aware combined profile. When the selected
match has an exact IGDB member, you can separately bind a known Steam AppID and
generate the bounded bilingual player-feedback result. Every current response can
be reviewed through the same evidence-first presenter and downloaded as Markdown
or JSON.

![Provider-neutral Research a game route](https://github.com/Josh-Gamer/game-market-intelligence-agent/blob/v0.9-provider-neutral-game-research/docs/assets/current/react-provider-neutral-research-route.png?raw=1)

## What changed since v0.8

v0.8 established the bounded analyst path from supplied competitor/player-feedback
inputs to normalized evidence, Structured Review, shortlist decisions, and optional
read-only decision continuity. v0.9 retains that workflow and adds the selected-game
product route around it:

- one provider-neutral aggregate Search with retained IGDB/Wikidata records;
- explicit unified-game selection with no automatic confirmation;
- fixed English (`en`) and Simplified Chinese (`zh-Hans`) metadata-language
  control, separate from UI language, geography, or Steam sampling;
- IGDB-only, Wikidata-only, and conflict-aware combined profile dispatch;
- truthful combined one-source partial publication after an ordinary source
  failure, without a truth winner or triangulation claim;
- a separate exact-IGDB-member Steam binding and bounded bilingual player-feedback
  result;
- one shared automatic-report presenter for scope, limitations, section status,
  evidence inspection, and current-response downloads.

Search and selection remain local state transitions. They do not fetch a profile,
generate a report, create evidence, persist history, or write URL/browser-storage
state. Every report requires a separate explicit Generate action.

## Reports and bounded Steam feedback

The profile result is selected by the identity that the analyst approved:

- **IGDB-only:** one freshly reacquired exact-ID profile;
- **Wikidata-only:** one freshly reacquired exact-QID community-maintained profile
  with retained QIDs/entity URLs and bounded same-source label readability;
- **Combined:** separate IGDB and Wikidata Source Records with conservative
  unresolved-difference groups, or a lawful one-source partial after ordinary
  failure.

Neither source becomes a truth winner, and a relationship trace is not independent
verification of source truth or provider-wide accuracy.

![Compatible profile and Steam result families](https://github.com/Josh-Gamer/game-market-intelligence-agent/blob/v0.9-provider-neutral-game-research/docs/assets/current/react-profile-and-steam-result-families.png?raw=1)

For a match with an exact IGDB member, the separate Steam path validates the bound
AppID/title, reacquires the IGDB profile, projects one bounded Steam Store product
page, and attempts fixed recent English and Simplified-Chinese positive/negative
review strata. The report publishes only aggregate English paraphrases and count-
only coverage. Review language is not nationality, residence, sales region, market
representation, prevalence, or representative sentiment. Raw reviews, author/
account identity, source responses, browser capsules, and generated reports are not
retained.

An optional Chrome/Edge WebExtension handoff supports only the exact eligible
same-AppID age-check continuation. Popup open is action-free; only explicit Send
acts. The extension imports no Cookie, session, account, payment, history, or broad
browser-storage state, uses the exact loopback React origin, and calls no backend
directly.

## Evidence, readability, and trust

Automatic reports use deterministic `src-*` → `fact-*` → `claim-*` relationships.
Python validates those relationships and owns trusted IDs, public claim text,
section summaries, limitations, and publication. The bounded model stages perform
fact extraction/classification and select 1–5 eligible primary fact IDs only; they
do not browse, choose trusted IDs, write public prose, or publish a report.

The shared presenter keeps concise scope and the critical limitation visible, with
secondary source, sampling, retention, and technical detail in native disclosures.
It shows the actual nested Source Record count, all five non-scoring section-status
counts including zeros, a responsive twelve-section index, deterministic Top-
finding/claim focus, and an immediate focus-managed evidence inspector. `available`
means only that a lawful publishable claim exists. It is not confidence,
completeness, adequacy, credibility, freshness, usefulness, or quality.

Report, Evidence, Markdown, and JSON views are current-response-only. Downloads do
not create application history or a Project Record.

## Custom Analysis and decision continuity

The v0.8 analyst workflow remains intact. Bounded supplied competitor and player-
feedback inputs still require Preview-before-Run and become backend-normalized
`cmp-*` / `fb-*` evidence. Structured Review keeps citations inspectable; the
analyst owns shortlist selection, disposition, bounded notes, and the deterministic
current-response decision brief.

![Structured Review and analyst decisions](https://github.com/Josh-Gamer/game-market-intelligence-agent/blob/v0.9-provider-neutral-game-research/docs/assets/current/react-structured-review-decision-workflow.png?raw=1)

Saving remains metadata-only by default. Explicit opt-in may preserve one immutable
bounded decision projection for later read-only inspection. Raw uploads, full local
paths, full report snapshots, saved files, and automatic rerun are excluded.

## Delivery and workspace changes

React is the complete current product/reviewer UI, while local FastAPI remains a
thin 23-operation wrapper with 22 health capabilities. The CLI is the shortest
credential-free/headless proof over the same services. Streamlit is retired from
current runtime; its fixed v0.8 screenshot remains historical evidence.

The repository now has an explicit top-level `backend/` Python build/workspace
boundary. Python installation, CLI, FastAPI, and verification commands run from
`backend/`; React and the WebExtension remain sibling workspaces. This is a
structural prerequisite for possible future packaging and deployment work, not a
Docker, cloud, authentication, multi-user, or production-readiness claim.

## Demo path

For the interactive reviewer path, start FastAPI from `backend/` and React from
`frontend/`, then follow the checked-in walkthrough:

1. Search once and select one provider-neutral match.
2. Generate its compatible profile report.
3. Optionally bind Steam and generate the separate player-feedback result.
4. Inspect scope, limitations, section status, and claim → fact → source evidence.
5. Download the current Markdown/JSON response.
6. Open Advanced tools only for Manual research, Custom Analysis, saved analysis
   records, diagnostics, or checked-in examples.

The shortest credential-free proof is the CLI from `backend/` using the checked-in
Hades example and deterministic mock provider. The separate
`research-report run synthetic-foundation` command demonstrates the fixture-backed
automatic-report core with no live acquisition.

## Verification

The exact v0.9 candidate is accepted only through offline, credential-free release
gates: worktree-local Environment authority; Ruff, strict mypy, focused and clean/
hostile full pytest; CLI output and citation/reference audits; offline wheel and
source-archive inspection; frontend typecheck/default-parallel Vitest/build;
WebExtension typecheck/tests/production and isolated acceptance builds; exact
23-operation/22-capability and schema checks; synthetic loopback browser coverage;
user-established real Chrome 200% acceptance; offline extension handoff; existing
screenshot/brand integrity; and documentation/static checks.

Those gates use checked-in, synthetic, or injected fake dependencies only. They do
not establish live IGDB, Twitch, Wikidata, Steam, OpenAI, or provider-wide quality.

## Compatibility and upgrade notes

- Public current-analysis schema remains `3c.3`.
- Automatic-report schemas remain `automatic_research_report_v1` and
  `general_game_report_v1`.
- Import package remains `game_market_intel`; FastAPI remains
  `game_market_intel.api.app:app`; the CLI remains `game_market_intel.cli`.
- Existing stored Project Records require no migration.
- Package metadata remains `game-market-intelligence-agent` version `0.1.0`.
- Optional local configuration belongs at `backend/.env`; the tracked sample is
  `backend/.env.example`.
- GitHub source archives include the tracked `backend/data` tree. No wheel,
  executable, or other binary is uploaded with this Release.

## Limitations

v0.9 remains local-only, offline-default, bounded, and current-response-oriented.
It does not add general crawling/search, broad source orchestration, source truth/
credibility/freshness scoring, representative market or sentiment research,
automatic-report history/reopen/refinement, GTM/localization/market-sizing/
forecasting advice, native Windows Save As proof, authentication, Docker,
deployment, background jobs, multi-user operation, or a production operating
contract. The IGDB name-search helper's D1 checkpoint remains **Valid Fail —
quality thresholds failed**; fake/fixture acceptance is not live-provider
acceptance.

## Release identity

- Version: `v0.9`
- Title: `v0.9 — Provider-Neutral Game Research`
- Annotated tag: `v0.9-provider-neutral-game-research`
- Uploaded assets: none (GitHub-generated source archives only)
- Draft: false
- Prerelease: false
- Latest: true
````

## 10. Future tag-target rule

The Maintenance.7 material commit that adds this document is the only selected
future target for `v0.9-provider-neutral-game-research`. The compact pushed-status
commit must not replace it. Before a later Release action, native Git must verify
the material SHA, tree, and sole parent; the tag must be annotated and use the
message in Section 8 exactly. No lightweight tag, retargeting, force, existing-ref
overwrite, regenerated candidate, or release-from-status-tip shortcut is allowed.

## 11. Exact-target acceptance record

The Maintenance.7 candidate was accepted against the repository tree that adds
only this document to the verified starting authority in Section 2. Generated
outputs, wheels, build directories, browser fixtures, storage records, logs, and
other acceptance artifacts remained outside the repository. A later compact
pushed-status commit may update only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; Section 10 forbids using that status tip as
the future tag target.

### Environment and Python gates

- Worktree-local Environment authority resolved to Python 3.13.11 with the
  current `backend/.venv`, editable package/import ownership, and completion-
  marker input hashes aligned to the tracked backend manifests. `pip check`
  passed. No legacy root virtual environment or root cache was used.
- Ruff formatting checked 180 files; Ruff lint passed. Strict mypy passed over
  175 source files.
- The focused release suite passed with 1,242 tests and one existing
  Starlette/httpx deprecation warning. A clean full suite and the exact hostile
  seven-variable full suite each passed with 1,706 tests and the same warning.
  No retry, skip, assertion reduction, worker change, or timeout weakening was
  introduced.
- Seven isolated CLI commands passed: examples list; Hades; Trails in the Sky;
  Custom preview; Custom run; automatic-report examples list; and
  `synthetic-foundation`. They produced exactly eight Markdown/JSON files. Every
  run was explicit `mock`/offline, automatic-report provider-call count was zero,
  schema identities were exact, line endings were LF with one final LF, embedded
  Markdown matched the standalone bytes, and citation/reference audits passed.
  The automatic fixture contained 6 Source Records, 16 structured facts, 16
  claims, and 12 sections.

### Package, frontend, API, and extension gates

- A wheel built from an exact tracked-backend copy with no index access:
  `game_market_intelligence_agent-0.1.0-py3-none-any.whl`, 122 members, SHA-256
  `aab716b729bda2ab3165b64a11b4fc19ec9e15232bcc4dca8cb0fcfb79d2fc53`.
  Name, version, ten normalized base/dev requirements, FastAPI, and CLI contents
  matched `backend/pyproject.toml`; Streamlit, UI workspaces, `.env`, credentials,
  private paths, and caches were absent.
- Frontend typecheck passed. The canonical default-parallel suite passed 46 files
  and 810 tests in 658.64 seconds; the production build passed over 607 modules.
  Its existing over-500-kB chunk advisory remained a non-blocking warning.
- WebExtension typecheck passed; 12 files and 69 tests passed; production and
  isolated acceptance builds passed. `nanoid` resolved only to 3.3.18. Both
  unpacked packages remained version 0.1.0 with distinct names, the exact
  repository-owned icons, only `activeTab` plus `scripting`, and optional host
  access limited to `http://127.0.0.1:5173/*`. The production bundle contained no
  acceptance adapter, fixture, or diagnostics.
- The FastAPI inventory contained exactly 23 method/path operations and the
  health response advertised exactly 22 local-only capabilities. All 23 direct
  method/path probes passed with the expected 22 capability families and current
  schemas.

### Browser, product, and evidence gates

- The full synthetic loopback browser matrix passed 33 required categories:
  initial mount, one-request search, explicit selection, combined success,
  ordinary-failure continuity, identity-mismatch invalidation, lawful one-source
  partial, IGDB-only, Wikidata-only, three bounded Steam feedback coverage shapes,
  five-state section summary, twelve-section navigation, Top-finding/claim focus,
  evidence-inspector focus return, four nonempty result views, current-response
  download activation, checked-in examples, Custom preview/run, Structured Review
  decision flow, metadata and opted-in decision-context saves, read-only Project
  Record reopening, Advanced-tools round trip, backend disclosure, responsive
  widths from 320 through 1,440 CSS pixels, loopback-only requests, stable SPA URL,
  and a clean console.
- The selected combined report collected 2 of 2 sources and displayed exact
  section-status counts 4 available / 5 insufficient evidence / 3 not collected /
  0 source unavailable / 0 conflicting sources. The Steam player-feedback cases
  truthfully displayed 6-, 4-, and 2-record shapes for full, one-language-pair,
  and no-language-pair coverage.
- The user manually established and visibly confirmed real Chrome page zoom at
  exactly 200%; automation did not change it. At that unchanged setting Chrome
  exposed `devicePixelRatio` 2.5 over the host display scale and a 760-CSS-pixel
  document. Keyboard Search/selection/generation, the twelve-section report,
  Top-finding and inspector focus return, Report/Evidence/Markdown/JSON keyboard
  tabs, 22-capability disclosure, and both download controls passed. Document and
  body client/scroll widths stayed equal, the URL stayed exact, and the app
  console contained no warning or error.
- Real Chrome loaded both unpacked packages. The production popup visibly showed
  the GMI mark, canonical product name, handoff heading, and explicit Send control;
  its attempt on the local fixture failed closed as unsupported, proving the test
  adapter was absent. The acceptance Harness alone recognized the exact no-
  trailing-slash loopback fixture. Popup open was action-free; exact local-origin
  permission was granted only on explicit Send. A deliberately wrong AppID failed
  closed, an expired pairing disclosed count-only diagnostics with no valid marker,
  and the corrected AppID 1145360 explicit Send succeeded to exactly one paired GMI
  tab.
- The accepted browser submission focused the new report heading, consumed and
  removed the one-time marker, and published
  `research_report_igdb_steam_store_player_feedback_browser_page_run` semantics:
  6 Source Records, 13 structured facts, 14 claims, 12 sections, and four ordered
  review strata with 4 positive plus 4 negative projected reviews for each of
  English and Simplified Chinese. The result disclosed
  `webextension_active_tab`, the fixed capsule protocol, explicit Send, no backend
  page fetch, no challenge automation, no Cookie/session/account/payment import,
  and `Raw capture retained: No`. No raw-like key appeared in the public report.
- Replay, stale revision, navigation race, multiple/no-match, permission denial,
  oversized/invalid capsule, worker interruption, no-browser-storage, and exact
  request projection remained covered by the passing automated suites. No browser
  payload was manufactured live merely to restage those contracts.
- All current React screenshots and the historical v0.8 Streamlit image matched
  their exact Git blobs, PNG structure, dimensions, and expected SHA-256 values.
  The canonical SVG, favicons, extension icons, page title, accessible visible
  product name, and README image links were intact. No screenshot was refreshed.

### Exact archive, static, and repository gates

- The exact material commit is a delivery stop condition: its source archive must
  include the tracked root/public/docs/frontend/webextension/backend surfaces and
  the complete tracked `backend/data` tree, preserve safe file modes, and exclude
  `.env`, virtual environments, `node_modules`, generated `dist`/coverage/cache,
  project storage, task outputs, credentials, and machine-specific paths. The
  archive is an acceptance artifact only and is not a Release upload.
- Markdown hierarchy, duplicate headings, tables, code fences, relative links,
  tag-safe absolute image links, canonical tag message, canonical Release body,
  version/schema/operation terminology, strict UTF-8 without BOM, LF/final-LF,
  trailing whitespace, secret/private-path patterns, file mode, complete diff,
  and `git diff --check` are mandatory material-tree gates. Delivery must stop if
  any final check disagrees with this record.
- No pull request, remote feature branch, tag, GitHub Release, Release asset,
  repository metadata change, runtime/source/test/configuration/dependency change,
  or generated artifact belongs to the material commit.

### Disclosed excluded incidents and warnings

- Before the accepted CLI isolation was established, one invalid attempt inherited
  ambient research-provider configuration and initiated two live OpenAI calls.
  It was stopped immediately, excluded from acceptance, and its task outputs were
  destroyed; no credential file was opened and no result was retained. The user
  explicitly approved resuming with a newly isolated fixture-only task root. This
  record therefore does **not** claim that every operator attempt in Maintenance.7
  was offline; it claims only that every accepted CLI artifact and gate was the
  isolated offline rerun.
- Ordinary native HTTPS Git initially followed an unusable process-scoped proxy
  path. Credential-safe diagnosis found no repository or persistent Windows/Git
  configuration defect. One freshly discovered user-controlled loopback proxy was
  validated against the exact remote and used command-scoped only for the already
  authorized native Git read. Failed attempts were excluded. Persistent Windows,
  Git, proxy-core, DNS, repository, and Codex Environment state remained unchanged;
  no provider permission was implied.
- The first local fixture server redirected the strict Harness path to a trailing-
  slash directory URL, and short-lived pairings expired during manual screenshot
  round trips. Both failures were visible and excluded. A task-only exact-path
  server and a task-only one-hour fake-backend pairing window then proved the
  unchanged production contract. Neither correction changed repository or product
  runtime code.
- The sole Python warning was the existing Starlette/httpx deprecation warning;
  the frontend build emitted only its existing bundle-size advisory. Neither was
  suppressed or reclassified as a pass.

### Explicitly omitted gates

- Native Windows Save As completion and downloaded-file existence:
  **OMITTED — NOT PASSED**. Browser-local download controls were activated and
  focus/URL continuity passed; no native filesystem completion claim is made.
- Live IGDB, Twitch, Wikidata, Steam, Steam User Reviews, or OpenAI provider
  acceptance and provider-wide quality: **OMITTED — NOT PASSED**.
- Real Microsoft Edge handoff, Firefox, Safari, extension-store installation, and
  published-extension review: **OMITTED — NOT PASSED**.
- Docker/container build, deployment, authentication, multi-user operation,
  public-repository transition, license selection, database/object storage, and
  production observability: **OMITTED — NOT PASSED**.
- Tag creation, tag push, GitHub Release creation/publication, latest-state change,
  or asset upload: **OMITTED — NOT PASSED**. Delivery was authorized, but no
  executable tag or Release action is part of Maintenance.7.

## 12. Release action prerequisites

A separately approved actual Release action must have and revalidate all of the
following:

- the exact Maintenance.7 material SHA, tree, and sole parent;
- annotated tag `v0.9-provider-neutral-game-research`;
- the exact annotated-tag message from Section 8;
- Release title `v0.9 — Provider-Neutral Game Research`;
- the exact Release body from Section 9;
- `draft: false`, `prerelease: false`, `latest: true`, published state, and no
  uploaded assets;
- fresh tag and Release/draft absence checks;
- a fresh moved-`main` analysis without substituting the status tip for the
  selected target;
- native annotated-tag object and peeled-target read-back;
- GitHub Release metadata/body/state read-back; and
- an approved compact post-Release authority-sync contract.

Maintenance.7 itself performs none of those tag or Release writes.

## 13. Published Release follow-through

The separately authorized `Maintenance.8 — v0.9 Annotated Tag, GitHub Release
Publication, and Post-Release Authority Sync` completed the Release action without
changing the fixed Maintenance.7 candidate or any text in canonical Sections 8
and 9.

- Annotated tag: `v0.9-provider-neutral-game-research`.
- Annotated tag object: `3146118e5184a0ed50e0f26ab17e54443a47faa1`.
- Peeled target: `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`.
- Target tree: `e649219c70964fafbcc0f2371a9a50ee2a9063a7`.
- Target sole parent: `f7d652e1526865595e4e56c52cd2f475136fb4a3`.
- GitHub Release: ID `370723421`, title
  [`v0.9 — Provider-Neutral Game Research`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.9-provider-neutral-game-research).
- Created: `2026-08-14T17:12:47Z`; published: `2026-08-14T17:27:25Z`.
- State: `latest=true`, `draft=false`, `prerelease=false`, and `assets=[]`.
- GitHub-generated source ZIP and tar archives are available; no custom Release
  asset was uploaded.
- The live 10,049-character Release body matched canonical Section 9 exactly after
  CRLF-to-LF-only normalization, with SHA-256
  `0dbf967b617167e0aaa88b1e4c129f44e59f7a0c1a507c08532468a7963d415d`.

The post-Release sync changes only `PROJECT_HANDOFF.md`, `README.md`,
`docs/demo_walkthrough.md`, `docs/history/milestone_history.md`, and this document.
It adds no runtime, API, schema, provider, analyzer, evidence, persistence,
dependency, configuration, asset, Docker/container, deployment, or product
capability. Maintenance.7 exact-target acceptance remains the Release-quality
verification authority; its later status commit and this authority-sync commit do
not move the annotated tag.
