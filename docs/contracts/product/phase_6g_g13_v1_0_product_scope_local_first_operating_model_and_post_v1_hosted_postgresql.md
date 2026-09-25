# Phase 6G-G13 — v1.0 Product Scope, Local-First Operating Model, and Post-v1.0 Hosted PostgreSQL Direction Freeze

## Classification

Phase 6G-G13 is an approved docs-only planning and governance slice. It freezes
the v1.0 product promise, operating model, included scope, explicit non-goals,
remaining release gates, and the selected post-v1.0 hosted direction.

Use these status labels throughout current authority:

- **Current shipped capability** — implemented behavior on pushed `main`;
- **Selected v1.0 target** — required product promise or release boundary, not a
  claim that v1.0 has been published;
- **Selected post-v1.0 direction** — future planning direction with no current
  runtime or implementation authority.

G13 changes planning and current authority only. It implements no database,
deployment, authentication, storage migration, source expansion, runtime
behavior, version bump, tag, or Release.

## Starting authority

G13 starts from pushed `main`
`1f83118784e8df98484131345c3bc4a1dd294640` (`docs: record Phase
6G-G12.5 push status`), tree
`944554fa98d4871029e360676ccf8d4061bac648`, with sole parent
`00814213f94c6e4c4c9a5b49240b173b95d90b73`.

The G12.5 material commit is
`00814213f94c6e4c4c9a5b49240b173b95d90b73` (`test: close same-scope
regeneration acceptance`), tree
`baee506afc186d4fd963dfac47962fec9691faea`, with sole parent
`0ac34428c854362e83066156a31d154de0eb31c5` and exact scope of three files,
803 insertions, and 13 deletions.

Native Git and GitHub read-back at slice start agreed on the pushed commit,
tree, parent, title, clean 0/0 local/fetched relationship, and direct remote
`main`. The repository remained private with `main` as default branch, no
license, no topics, no homepage, no open pull request, only remote branch
`main`, no ruleset, and an unprotected `main` branch in the supported branch
listing. The protected-branch detail endpoint was unavailable to the connector;
the supported branch listing and empty ruleset response are the recorded
authority.

The fixed v0.9 authority remains unchanged:

- annotated tag `v0.9-provider-neutral-game-research`;
- tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`;
- peeled target `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`;
- latest published GitHub Release `370723421`, titled
  `v0.9 — Provider-Neutral Game Research`;
- draft false, prerelease false, and zero custom uploaded assets.

G13 does not reinterpret post-v0.9 history, regeneration, or this planning
decision as capability contained in the fixed v0.9 Release.

## Closed predecessor state

**Current shipped capability:** Phase 6G-G12.1, G12.2, G12.3, G12.4A,
G12.4B, G12.4B.1, and G12.5 are closed. North-star Route 5 history,
reopen/download/delete, exact saved-scope regeneration, fresh direct or
browser-assisted reacquisition, and immutable parent/root/generation continuity
are accepted and closed within their bounded contracts.

The current production inventory remains exactly 30 FastAPI method/path
operations and 30 health capabilities. Public identifiers remain:

```text
3c.3
automatic_research_report_v1
general_game_report_v1
selected_igdb_wikidata_research_report_v1
```

Metadata-v1 history remains readable. Metadata-v2 and lineage-v2 remain the
new-save authority. The latest-five retention contract is unchanged.

## Exact v1.0 product promise

**Selected v1.0 target:** **Bounded Local Research Workflow v1.0**.

The selected-game promise is exactly:

```text
Search for and explicitly select one game
→ generate one of the explicitly supported bounded report families
→ inspect scope, limitations, claims, facts, and Source Records
→ download the current Markdown/JSON response
→ save eligible reports to latest-five history
→ reopen/download/delete a saved report
→ explicitly regenerate the exact saved scope
→ inspect the current regenerated response
→ explicitly refresh and reopen its immutable lineage child
```

The separate Custom Analysis workflow remains part of v1.0:

```text
bounded user-supplied competitor/player-feedback inputs
→ Preview-before-Run
→ normalized cmp-* / fb-* evidence
→ Structured Review
→ analyst shortlist and decisions
→ optional bounded Project Records continuity
```

This is a bounded local research workflow, not a general game
market-intelligence platform or chatbot promise.

## Model L operating model

**Selected v1.0 target:** **Model L — Local-first single-user v1.0**.

The supported v1.0 architecture is:

```text
one local user
local FastAPI backend
local React frontend
optional local unpacked Chrome/Edge WebExtension
backend-configured local filesystem persistence roots
no public hosted backend
no multi-user tenancy
no authentication requirement
no PostgreSQL requirement
no cloud object storage requirement
no distributed worker requirement
```

This is an explicit product decision, not a temporary implementation accident.
It supersedes any current preparation-time implication that authentication,
deployment, multi-user operation, or hosted infrastructure is required before
v1.0. Fixed historical documents retain their delivery-time statements.

The temporal boundary is unambiguous:

```text
v1.0 release:
local-first filesystem-backed product

after v1.0 release:
hosted-architecture planning
then PostgreSQL migration and cloud implementation
```

G13 creates no dual local/cloud support promise for v1.0. The future hosted
release version is undecided.

## Included v1.0 scope

### Selected-game workflow

**Selected v1.0 target:** retain provider-neutral game search, explicit selected
identity, supported profile dispatch, separate Steam-bound dispatch when
eligible, bounded bilingual Steam review acquisition, evidence-first report
presentation, current-response Markdown/JSON downloads, latest-five history,
saved-report reopen/download/delete, single-use same-scope regeneration, and
lineage continuity.

### Report-family boundary

The supported v1.0 families may remain separate:

- IGDB-only profile;
- Wikidata-only profile;
- IGDB + Wikidata conflict-aware profile;
- IGDB + Steam Store profile;
- browser-assisted IGDB + Steam Store profile;
- IGDB + Steam bilingual player feedback;
- browser-assisted IGDB + Steam bilingual player feedback.

v1.0 does not require one unified report containing every provider. Separate
families make their bounded source scopes inspectable and are intentional.

### Custom Analysis

**Selected v1.0 target:** retain Manual Intake, fresh-file
Preview-before-Run, bounded Custom Analysis, schema `3c.3`, analyst evidence
inspection, shortlist/disposition/note triage, the current decision brief,
metadata-only Project Records by default, and explicit bounded
decision-continuity capture.

Automatic-report history and Project Records remain separate persistence
domains in v1.0.

### Compatibility

G13 changes none of schema `3c.3`, `automatic_research_report_v1`,
`general_game_report_v1`,
`selected_igdb_wikidata_research_report_v1`, metadata-v1 read compatibility,
metadata-v2/lineage-v2 new-save authority, or latest-five retention. Any version
bump or new compatibility note requires a separate approved release-preparation
slice.

## Explicit v1.0 limitations and non-promises

The v1.0 promise does not include general autonomous research, general chatbot
behavior, representative market intelligence, complete game-market coverage,
source-truth or credibility scoring, market sizing, revenue forecasting, launch
or go-to-market strategy, localization advice, or automatic business
recommendations.

Current source coverage remains bounded and must disclose unavailable or partial
outcomes. A relationship trace proves contract relationships, not source truth,
credibility, freshness, representativeness, or provider-wide accuracy.

## Stage B decision

**Selected v1.0 target:** Stage B source/content expansion is **not required
before v1.0**.

**Selected post-v1.0 direction:** Stage B is **optional after v1.0** and remains
either Deferred but eligible or Deep-water / planning-required according to the
provider, licensing, retention, attribution, cost, and evidence implications.

The following are disclosed limitations, not v1.0 blockers and not permanently
rejected constraints:

- one unified IGDB + Wikidata + Steam report;
- automatic competitor context;
- recent official developments;
- commercial or market context;
- general source orchestration;
- new provider families.

G13 selects no new provider, review aggregator, or market-data source.

## Language, browser, and distribution decisions

### Language

**Selected v1.0 target:** the UI and generated report prose remain English.
Identity/profile metadata preference remains English or Simplified Chinese
through the current selector. Steam review evidence acquisition remains English
plus Simplified Chinese, while public aggregate player-feedback paraphrases
remain English.

Bilingual evidence acquisition is not bilingual UI. Metadata language is not UI
localization. Review language is not nationality, geography, sales region, or
market representation.

English/Chinese UI and generated-report language switching remain optional
post-v1.0 product expansion, not a v1.0 requirement.

### Browser and WebExtension

**Selected v1.0 target:** the minimum claim is a Windows local-first workflow
supporting Chrome and Microsoft Edge plus an optional local unpacked Chromium
Manifest V3 WebExtension.

v1.0 makes no Chrome Web Store, Edge Add-ons, Firefox, Safari, or signed
automatic-update claim. Exact Windows and browser-version ranges remain a later
release-hardening decision. Browser-store distribution remains optional
post-v1.0 work.

## Current filesystem persistence decision

**Current shipped capability** and **Selected v1.0 target:** keep three separate
local persistence owners:

```text
Automatic Report History
→ AutomaticReportHistoryService
→ AutomaticReportHistoryStorage
→ explicit backend filesystem root

Project Records
→ ProjectPersistenceService
→ LocalJsonStorage
→ independent explicit backend filesystem root

Manual Intake Draft
→ one explicit browser localStorage draft
```

PostgreSQL is not introduced before v1.0 for architectural appearance.

Before v1.0 publication, local persistence still requires release-grade
documentation and acceptance for configuration status, unset-root startup,
writable-root validation, backup and restore, supported metadata versions,
history corruption/reconciliation, cleanup-pending behavior, delete
limitations, plaintext retention, no secure-erase guarantee, cloud-sync or
backup-copy caveats, and upgrade from v0.9. A small user-visible storage-health
surface remains an open later decision; G13 implements none.

The migration-friendly principle is to preserve the current service/storage
separation so a future PostgreSQL adapter can be introduced without moving
report or evidence semantics into delivery code. G13 adds no speculative
interface or repository abstraction.

## Remaining mandatory v1.0 gates

### Gate 1 — Multi-game existing-source product evidence

Required before v1.0. Use only current source families. At minimum cover one
modern title, one legacy title, one ambiguous/versioned/edition title, one lawful
partial or unavailable-source result, direct and browser-assisted Steam paths,
IGDB-only, Wikidata-only, combined, player-feedback, history reopen, same-scope
regeneration, and download.

This gate may require separately approved live-provider execution and
credentials. G13 grants neither.

### Gate 2 — Independent target-user validation

Required before v1.0. Use at least three non-developer participants and at least
four games across them. Cover select → generate → inspect → reopen/regenerate →
download tasks, evidence/scope/limitation/warning comprehension, correction
burden, time-to-report, Advanced-tools discoverability, failure recovery, and
history/regeneration comprehension.

Developer-operated browser acceptance does not count as independent validation.

### Gate 3 — Local product and release hardening

Required before v1.0. Include one bounded review of the visible Vite advisory,
accessibility, OS/browser support, native Windows filesystem download completion,
startup/install/package/configuration/secrets guidance, storage backup/restore,
history corruption/recovery, metadata-v1/v2 upgrade compatibility, v0.9 upgrade
notes, package and WebExtension version policy, semantic-version decision,
security/privacy, dependency/license inventory, and reproducible release
artifacts.

The existing Vite advisory must remain visible unless a separately approved
product correction resolves it; its threshold must not be raised merely to
remove the warning.

### Gate 4 — Public/private repository decision

A go/no-go decision is required before exact v1.0 Release preparation. Actual
public transition is not automatically required.

If public transition is selected, separate approval is required for license,
copyright and third-party asset/source review, Git-history secret/path/privacy
audit, security/contribution/conduct policies where appropriate, issue/PR
templates, required CI checks, branch protection, dependency/license scanning,
support/vulnerability policy, and repository description/topics/homepage.

G13 performs no repository-metadata action.

### Gate 5 — Exact-target v1.0 Release preparation

Required later. It must freeze the exact candidate main SHA/tree, product
promise, local operating model, support matrix, schemas and compatibility,
version values, upgrade/migration notes, known limitations, test/browser/live-
provider/user-validation evidence, screenshots, artifact list and hashes,
release notes, annotated-tag proposal, and GitHub Release title/body proposal.

Preparation creates no tag or Release unless separately Release-qualified.

### Gate 6 — Release-qualified publication

Required to publish v1.0. A later executable contract must specify the exact
annotated tag name, target rule, tag message, GitHub Release title, body source,
draft/published state, prerelease state, latest state, asset list and hashes,
read-back, and post-Release authority sync.

G13 does not guess a v1.0 tag name.

### Post-v1 gate — Hosted PostgreSQL transition

This begins only after v1.0 publication unless a later user decision explicitly
reorders the roadmap. It is not a v1.0 blocker.

## Public/private and Release boundaries

Repository visibility is a product/governance decision separate from the local
runtime architecture. v1.0 may be prepared while the repository remains private;
public transition requires the dedicated Gate 4 decision and any selected
follow-through.

Release preparation and publication are distinct. Gate 5 creates an exact,
reviewable proposal and evidence pack. Gate 6 alone may execute a fully specified
tag and GitHub Release contract. G13 is not Release-qualified.

## Selected post-v1.0 hosted PostgreSQL direction

**Selected post-v1.0 direction:** **Hosted backend with PostgreSQL**.

A future hosted backend is intended, and PostgreSQL is the selected primary
relational persistence technology. A future hosted product may support
authentication and multiple users or workspaces. Current local filesystem
records require a deliberate migration and compatibility plan.

This direction is after v1.0, planning-required, not current runtime, not a v1.0
release gate, and not implementation authority. PostgreSQL is not implemented,
configured, required for current startup, required for v1.0, or selected at the
ORM, driver, schema, or provider level.

The following remain unfrozen and require separate decisions: cloud vendor,
managed PostgreSQL provider, ORM, database driver, migration framework,
connection-pool library, schema/table design, runtime configuration contract,
container or serverless platform, object-storage vendor, authentication
provider, tenant model, billing model, and hosted semantic version.

### Conceptual future domain inventory

Future PostgreSQL planning is expected to consider relational and transactional
state for users, workspaces or tenants, projects, runs, automatic reports,
report lineage/status, later-approved regeneration or job state, provider usage
metadata, and audit metadata. This is not a schema and freezes no table or
column.

The storage location for immutable Markdown, canonical report JSON, and future
PDF or binary assets remains open. Future planning may evaluate database text or
binary storage, object storage with PostgreSQL metadata, or a hybrid immutable-
artifact model. No vendor or artifact placement is selected here.

### Hosted prerequisites

Separate planning is required for authentication, authorization, tenant
isolation, schema/versioning, migration and rollback, local-filesystem import,
metadata-v1/v2 compatibility, report-byte and lineage preservation,
idempotency/conflict semantics, connection and secret management, provider-key
and cost ownership, rate limiting, abuse prevention, only-when-needed background
jobs and cancellation, observability, safe audit logging, backup and point-in-
time recovery, transport security/domain, privacy/retention, incident response,
and support operations. Containerization alone does not satisfy these
requirements.

## Future migration principles

Freeze only these principles:

- no silent loss of existing local records;
- no silent mutation of canonical report bytes;
- no loss of lineage;
- no in-place rewrite of metadata-v1 records;
- no dual-write migration without explicit failure semantics;
- no hosted deployment before backup/restore and rollback exist;
- no raw review or provider-payload migration;
- no storage-path exposure.

The non-executable future sequence is:

```text
Hosted Architecture and Data-Migration Planning
→ persistence-port and compatibility contract
→ PostgreSQL schema/migration implementation
→ local-filesystem import/backfill
→ authentication/authorization/tenant isolation
→ hosted job/provider-cost model
→ cloud deployment, observability, backup and rollback
→ hosted-product acceptance
```

No phase number or implementation approval is assigned to these future items.

## Dependency graph

```mermaid
flowchart TD
    A["G13<br/>v1.0 scope and operating-model freeze"]
    B["Multi-game existing-source<br/>product evidence"]
    C["Independent target-user<br/>validation"]
    D["Local product, storage, performance,<br/>accessibility, security and upgrade hardening"]
    E["Public/private repository<br/>go-no-go decision"]
    F["v1.0 exact-target<br/>Release preparation"]
    G["Separate Release-qualified<br/>v1.0 publication"]

    H["Post-v1.0 hosted architecture<br/>and migration planning"]
    I["PostgreSQL persistence<br/>and local-data migration"]
    J["Authentication, tenancy,<br/>cloud deployment and operations"]

    K["Optional Stage B<br/>source/content expansion"]
    L["Optional English/Chinese<br/>product localization"]
    M["Optional browser-store<br/>distribution"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G

    G --> H
    H --> I
    I --> J

    A -. "not required for bounded v1.0" .-> K
    A -. "post-v1.0 option" .-> L
    A -. "post-v1.0 option" .-> M
```

## Roadmap table

| Node | Status | Classification | Dependency | Required / recommended / optional | Main deliverable | Stop conditions | API / schema / source / storage / deployment implications |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A — G13 freeze | Current planning authority after delivery | Docs-only planning and governance | Pushed G12.5 authority | Required decision | This subject record and current-authority alignment | Moved main, authority mismatch, non-doc change, contradiction | No runtime, API, schema, source, storage, database, or deployment change |
| B — Multi-game evidence | Not started | Product evidence gate | A | Required before v1.0 | Existing-source multi-game evidence matrix | Missing live authority/credentials, private-data risk, invalid protocol | No new source family; separately authorized live execution may exercise existing APIs |
| C — Independent validation | Not started | Target-user validation gate | B | Required before v1.0 | At least three non-developer participants across at least four games | Developer-only evidence, consent/privacy gap, incomplete tasks | No required API/schema/source change; findings may gate later product work |
| D — Local hardening | Not started | Release hardening | C | Required before v1.0 | Storage, performance, accessibility, security, support, upgrade, and artifact acceptance | Failed required gate, unsupported matrix, unsafe retention or upgrade | May propose bounded later changes; G13 approves none |
| E — Public/private decision | Not started | Governance go/no-go | D | Required decision | Visibility decision and, only if public, a separately approved readiness plan | Secret/privacy/license/history risk, missing policy decision | No automatic repository metadata or runtime change |
| F — Exact-target preparation | Not started | Release preparation | E | Required before publication | Exact SHA/tree, versions, evidence, artifacts, notes, tag/Release proposals | Unfrozen target, failed gate, missing evidence or hashes | No tag or Release without a separate executable contract |
| G — v1.0 publication | Not started | Release-qualified delivery | F | Required to publish v1.0 | Exact annotated tag, GitHub Release, assets, read-back, authority sync | Incomplete contract, target conflict, failed read-back, permission blocker | Publishes the local-first filesystem-backed product; no hosted runtime |
| H — Hosted planning | Not started | Selected post-v1.0 direction | G | Required before hosted implementation | Hosted architecture, migration, security, and operating plan | v1.0 not published unless reordered, unfrozen data/security ownership | Planning only; PostgreSQL direction retained without schema/vendor choice |
| I — PostgreSQL and migration | Not started | Future implementation family | H | Required for selected hosted direction | Persistence port, schema/migrations, import/backfill, rollback | Data loss, byte/lineage mutation, no backup/rollback, unsafe dual write | Future API/storage compatibility work; no current authority |
| J — Hosted operations | Not started | Future product/operations family | I | Required for hosted acceptance | Authentication, tenancy, deployment, observability, backup, incident/support contract | Isolation, auth, secret, abuse, recovery, or operating gap | Future hosted deployment only; not a v1.0 blocker |
| K — Stage B | Not started | Deferred but eligible or planning-required | A; independent approval | Optional after v1.0 | Provider-specific source/content expansion decision | Licensing, retention, attribution, cost, evidence, provider approval gap | May change source/API/report scope only in separately approved slices |
| L — Product localization | Not started | Optional post-v1.0 expansion | A; independent approval | Optional | English/Chinese UI and report-language product decision | Incomplete translation, accessibility, report-contract, or support plan | May affect UI/report contracts later; no current change |
| M — Browser-store distribution | Not started | Optional post-v1.0 distribution | A; independent approval | Optional | Store compliance, packaging, signing, update, and support decision | Store-policy, privacy, signing, versioning, or support gap | No current WebExtension permission/package/distribution change |

## Privacy and security

G13 reads no credential values, local environment file, provider dashboard,
Cookie, session/account/payment state, raw provider response, raw review, raw
model payload, private history bundle, or private Project Record. It makes no
live provider, model, database, or cloud request.

The v1.0 filesystem model remains plaintext, explicit-root, local, and bounded.
Release hardening must disclose retention, backup/cloud-sync copies, best-effort
deletion, and the absence of secure erase or application-layer encryption.
Future hosted planning must be vendor-neutral and credential-free until a
separately approved implementation contract exists.

## Non-goals

G13 implements no PostgreSQL or other database, database abstraction, ORM,
driver, schema, migration, backfill, dual write, object storage, cloud
deployment, containerization, authentication, authorization, tenancy,
multi-user behavior, worker or queue, provider billing, rate limiting,
observability, audit-event persistence, transport/domain setup, new API route,
health capability, report family, source/provider, Stage B content, competitor,
recent-development or commercial context, unified three-provider report,
English/Chinese UI, Chinese report prose, browser-store distribution, package
version, schema migration, retention expansion, search/pagination, tag, Release,
asset, or repository-metadata change.

Multi-game live-source evidence, independent target-user validation, v1.0
hardening, exact-target Release preparation, and post-v1.0 hosted implementation
remain not started.

## Delivery

The approved delivery path is direct fast-forward only:

```text
local feature branch
→ material docs commit
→ fast-forward local main
→ first push of main
→ native/direct/GitHub material read-back
→ compact pushed-status correction in PROJECT_HANDOFF.md and milestone history
→ status commit
→ second push of main
→ final native/direct/GitHub reconciliation
```

The material commit is limited to this subject record plus necessary current-
authority alignment in `AGENTS.md`, `README.md`, `docs/architecture.md`, and
`docs/project-positioning.md`. Runtime, test, package, lock, configuration,
schema, prompt, fixture, asset, and screenshot paths remain byte-identical.

Runtime, Python, frontend, WebExtension, browser, live-provider, database,
container, and deployment gates are **OMITTED — NOT PASSED** because G13 is a
docs-only product/operating-model decision formalization with zero runtime,
test, API, schema, source, storage, or deployment implementation change.

No remote feature branch, pull request, merge commit, force push, tag, GitHub
Release, Release asset, or repository-metadata action is part of G13. Closure is
recorded only after both authorized pushes and final reconciliation succeed.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
