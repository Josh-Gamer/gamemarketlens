# Capability Status — Complete Segment

Retained contract/reference paragraphs from PROJECT_PHASE_CONTEXT.md lines 309–726 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. Phase acceptance and then-current capability statements remain dated checkpoints. Current facts are in [the runtime baseline](../../project/runtime-baseline.md); this relocation grants no execution and removes no applicable constraint.

## Detailed capability-status context

G0 is the predecessor planning authority for the product north star: select a
game, generate an evidence-backed report, inspect evidence, download or reopen
the report, and refine only when needed. G15 remains the current overall revised-
v1.0 product-scope, hosted individual-account operating-model, authentication,
PostgreSQL, and conditional selected-source planning authority. G16A is the
subordinate current PostgreSQL persistence, canonical-artifact, and filesystem-
migration architecture authority. G16B implements its workspace, Engine, Session,
and empty-schema foundation; G16C implements its four-table account relational
foundation; G16D implements its account records, repository adapters, safe error
translation, and explicit unit of work. G16E is the current subordinate planning
authority for transaction-local owner context, database access roles and grants,
pre-auth resolver functions, four-table RLS, and the managed-PostgreSQL security-
acceptance contract. G16E itself is a planning freeze. G16F implements the
credential-free stable capability-role
manifest, typed Session-family separation, transaction-local owner-context
setter, restricted authenticated ports and facades, authenticated owner-bound
unit of work, pre-auth function-only interface, and task-cluster role/context/pool
acceptance selected by G16E. G16F implements no RLS, grant migration, pre-auth SQL
function, authentication, or application composition. G16F.1 corrects the
migration executor's explicit `SET TRUE` chain from `gmi_schema_owner` to the two
function-owner roles, freezes deployment-owned database `CREATE` and future
migration-owned function-owner schema `USAGE, CREATE`, and proves those ownership
mechanics in the task verifier. It adds no RLS, production function, migration
revision, authentication, or application composition. G16G implements G16E
runtime slice 2: the `g16g0003` security revision, exact ownership and grants,
four-table ENABLE/FORCE RLS, nine policies, three pre-auth projection functions,
the concrete pre-auth resolver/read-only UoW, and real cross-user/function/pool/
concurrency/lifecycle acceptance. Authentication, operator functions, and
current-application PostgreSQL composition remain unimplemented. G16H is the
current subordinate authentication architecture authority. It selects Auth0
Customer Identity Cloud, public verified-email self-registration, issuer-plus-
subject binding, opaque sessions, Cookie/CSRF, future auth mutation capabilities,
account lifecycle, abuse controls, audit events, and BFF sequencing. G16H is
planning only. At G16H decision time the dormant G16G invitation table/function
remained uncomposed; G16I later removed that capability from current head through
empty-only `g16i0004`, while preserving exact historical downgrade recreation.
The current security foundation is five linear revisions, five business tables,
fourteen policies, and six production functions. G16J freezes the AuthDB-1
through AuthDB-4 decomposition and exact `g16j0005` contract; G16K implements
only AuthDB-1 as an uncomposed foundation. None adds authentication or current-
application PostgreSQL composition, and AuthDB-2 remains unapproved and not
started. G13 is closed, retained
historical planning authority and is
superseded for current v1.0 planning. B0 remains retained historical planning
authority. `Phase 6G-G1 — Generalized
Evidence and LLM-Synthesized Automatic Report Foundation MVP` implements the
isolated checked-in-packet `src-*` →
`fact-*` → `claim-*` foundation, fixed report contract, deterministic fixture
default, optional two-call OpenAI extraction/synthesis path, and explicit CLI
current-run files. `Phase 6G-G1.5 — Deterministic Claim-to-Fact and Grounded
Section Narrative Runtime Hardening` moves both fixture and OpenAI synthesis to
one private eleven-section fact-reference plan; shared deterministic Python now
owns exact fact-text claims, classification, fixed titles, summaries, unavailable
limitations, executive-summary duplication, and inference restrictions. It proves
claim-to-fact semantic identity, not source truth, credibility, freshness, or
provider-wide factual accuracy. `Phase 6G-G1.5.1 — Deterministic Section
Allocation and Provider Fact-Selection Contract Correction` retains that
semantic-support safety while removing redundant provider section/status planning.
After extraction, deterministic Python publishes every bounded publishable ordinary
fact exactly once, maps validated `fact_type` to its sole lawful section, and derives
structural status from facts plus coverage. The provider sees only eligible primary
candidates and returns 1–5 `primary_fact_ids`; `available` means only that a lawful
publishable claim exists, not completeness, adequacy, quality, credibility,
freshness, representativeness, or usefulness. `Phase 6G-G2 — Checked-In Automatic Report Preview, Evidence
Review, and Download MVP` wraps that unchanged service with two example-only
FastAPI operations and one React destination. G2 remains checked-in and current-
response-only. G4 separately adds one selected-game exact-ID IGDB source through
the same report core/presenter. At G2 delivery, additional source families,
end-to-end multi-source orchestration, project/report persistence, and G0's planned
latest-five history remained separately gated; G12.1–G12.5 later shipped only the
bounded history and same-scope regeneration family described below.
`Phase 6G-G2.1 — Automatic Report Navigation, Evidence-Inspector Focus, and
Comprehension Hardening` adds only a five-state section-status summary, the exact
twelve-section index and focus return, top-finding-to-authoritative-claim round
trips, and focus/announcement/close continuity for the current inspector.
`Phase 6G-G3 — IGDB Existing-Response Candidate Disambiguation Presentation
Hardening` is a partial Route 2B implementation that derives only card-visible
UTC first-release year and displays existing version/parent, title, match-reason,
and ambiguity-note fields inside an accessible request-free disclosure.
`Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report MVP` is a
partial Route 3 implementation: explicit IGDB confirmation creates one volatile
automatic-report-only selection, and a separate Generate action calls one exact-ID
source plus the configured two-call OpenAI report path. It is not Route 4,
representative market evidence, or history. G6 is the planning authority for later
multi-source coverage and North-Star information architecture; it changes no
runtime. `Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP`
implements only the frontend information architecture: one continuous
`Research a game` default path and a secondary `Advanced tools` area. At G7
delivery it added no source, backend operation, schema, provider, persistence,
report history, or general multi-source capability; G4 was then the only
selected-game report source and G5 remained withdrawn and unexecuted. `Phase 6G-G7.1 — Identity
Candidate Provenance and Current-Route Role Clarification` adds only the IGDB
candidate provenance field `entity_url: string | null`, derived from an existing
strictly linkable provider slug, and separates provider-wide About links from
candidate record links. It moves the zero-request entered-title fallback into a
secondary disclosure; at G7.1 delivery, manual and Wikidata confirmation continued
request-free to Advanced → Manual research while only explicit IGDB confirmation
created the automatic-report selection. It changed no identity request, query,
route, operation count, provider orchestration, evidence, report schema,
persistence, or history. G11D later supersedes only that ordinary-route ownership.
`Phase 6G-G11 — Provider-Neutral Game Match Aggregation and Report-
Eligible Selection Planning` remains planning authority for the G11 family.
`Phase 6G-G11A — Provider-Neutral Game Match Aggregation and Selected-Identity
Foundation` implements one isolated Advanced-tools technical preview: one strict
aggregate operation reuses the current bounded IGDB and Wikidata identity services,
deterministically projects and non-destructively groups provider records, and lets
React explicitly own one volatile provider-neutral selected identity. G11A adds
zero agent/LLM or report calls, no provider query/transport change, no persistence,
and no report handoff. At G11A delivery, E5/G7.1 remained the primary identity-
search runtime and G4/G9B/G10B remained its report runtime; G11D later moved the
aggregate owner into the ordinary route. `Phase 6G-G11B — Exact-QID
Wikidata Profile Source and Wikidata-Only Report MVP` adds one separately explicit
technical-preview action for a selectable Wikidata-only match: provider preflight,
one strict exact-QID `wbgetentities` profile acquisition, deterministic allowlisted
projection, one source-local current-response report, and the shared evidence/
download presenter. It adds no combined report, primary-route cutover, persistence,
  history, schema migration, or live-provider acceptance. `Phase 6G-G11B.1 — Bounded Wikidata Linked-Item
Label Resolution and Readability Hardening` retains that one-source report while
resolving at most the first 32 stable unique linked QIDs through one optional
same-source labels-only batch. Requested-language, English, then exact-QID fallback
is deterministic; QIDs and entity URLs always remain. Label-stage failure is soft,
creates no second Source Record or model input, and changes no operation, public
  schema, property allowlist, primary route, persistence, or history. `Phase
  6G-G11C — Combined IGDB + Wikidata Conflict-Aware Report Foundation` adds only
  one explicit Advanced-tools combined action for a selectable two-provider match:
  stateless selection binding, fresh exact-ID IGDB then exact-QID Wikidata source
  revalidation, truthful ordinary-failure one-source partial publication, and at
  most three complete-representation deterministic unresolved-difference groups.
  The sources remain separate records and neither is a truth winner or independent
  triangulation. The existing nested automatic-report schema and shared status
  priority remain unchanged; successful publication uses exactly two `store=False`
  OpenAI calls. G11C adds no primary-route cutover, third source, Steam migration,
  persistence/history, agent assistance, or live-provider acceptance. `Phase
  6G-G11C.1 — Technical-Preview Report-Handoff and Selection-Invalidation Closure`
  changes only that Advanced technical-preview frontend: an eligible explicit
  IGDB-only selection now reuses the existing G4 action and shared presenter with
  no new operation, while only a current combined `source_identity_mismatch`
  clears the volatile selection, aggregate result, prior report, and inspectors
  and returns focus to Resolve. Ordinary failures and successful one-source partial
  reports retain their existing continuity. `Phase 6G-G11C.2 — Combined-Report
  Outer Markdown Hostile-Text Escaping Hardening` changes only the G11C outer
  Markdown render boundary: dynamic table cells use context-specific literal
  escaping and arbitrary inline literals use balanced backtick fences longer than
  their content. Public JSON retains the validated original values exactly, while
  the inner automatic-report Markdown and all G11C selection, source, comparison,
  report, provider, schema, and current-response semantics remain unchanged.
  `Phase 6G-G11D — Provider-Neutral
  Primary-Route Cutover and Steam-Binding Continuity` makes the G11A
  aggregate plus one volatile provider-neutral selection the ordinary `Research
  a game` owner and dispatches only the existing G4/G11B/G11C profile operations.
  A selection with an exact IGDB member may separately bind the existing G10B
  Steam-backed path; Wikidata-only Steam attachment and a true IGDB + Wikidata +
  Steam report remain separately gated. Advanced diagnostics are read-only,
  exact-ID IGDB compatibility is isolated, and explicit Manual research handoff
  carries only title scope. At G11D delivery the runtime remained exactly twenty-
  three operations and twenty-two health capabilities.
`Phase 6G-G12.1 — Automatic-Report History Storage Foundation` adds the
independent backend-only immutable global-latest-five storage/service contract for
eligible public automatic reports, including canonical bytes, lineage,
transaction/reconciliation, cleanup-pending, and explicit plaintext-retention
semantics. It exposes no API or React behavior. `Phase 6G-G12.2 — Automatic-
Report History Capture and API` wires only the seven selected-game success paths
to that service after final public projection and worst-case envelope validation,
using `saved`, `not_configured`, or `save_failed` as the appended delivery status.
It adds backend list/read/delete history operations and four health capabilities,
bringing its delivery-time inventory to exactly twenty-six operations and
twenty-six capabilities. Its independent optional `GMI_REPORT_HISTORY_ROOT` never
reuses Project Records. React displays capture status only; Recent reports remains
non-interactive at the G12.2 checkpoint. `Phase 6G-G12.3 — React Recent Reports /
Reopen / Download / Delete` adds the separately nested-lazy Saved work leaf over
those unchanged APIs. It lists the global latest five active eligible reports,
reopens one immutable report without a provider/source/model request, reuses the
evidence-first presenter through a history-specific adapter, downloads the exact
stored Markdown and canonical public JSON, and confirms one-record best-effort
deletion. Project Records remains separate; G12.3 adds no backend operation,
storage/schema change, regeneration, refinement, search, pagination, or browser
storage. `Phase 6G-G12.4A — Backend-Owned Same-Scope Regeneration Descriptor and
History Metadata v2 Foundation` adds seven private strict descriptors plus
metadata/lineage v2 for new captures while keeping metadata-v1 readable and
adding no public action. `Phase 6G-G12.4B — Single-Use Same-Scope Regeneration
Intent and Browser Re-Handoff` adds the metadata-v2-only Recent reports action,
one ten-minute process-memory intent, five direct dispatches, and two isolated
fresh WebExtension re-handoffs through exactly four new API operations and four
capabilities, bringing the inventory to 30/30. A durable result is a new immutable
`rerun_same_scope` child; the parent, exact descriptor-derived scope, latest-five
policy, public report schemas, and source families remain unchanged. Existing
G10B.1.6C.1 weak-machine budgets are lawful and cleanly closed with no
G10B.1.6C.1.1; G12.4B adds no timing, retry, worker, pool, or assertion change.
The sanitized bilingual evidence remains one user-controlled, non-provider-wide,
non-representative run and contains no raw review or reviewer identity.
`Phase 6G-G12.4B.1 — Starting-Authority Parent SHA Correction and Closure Record
Alignment` is a closed docs-only correction with zero runtime effect. `Phase
6G-G12.5 — End-to-End Same-Scope Regeneration, Lineage, Source-Outcome
Variability, and History-Continuity Acceptance` is closed as **Pass — acceptance
completed with production byte-identical**. It accepts the seven-family
parent/child, 6/4/2 feedback, combined full/partial, latest-five, lineage,
current/saved parity, and explicit React Refresh/Open continuity story without
adding a capability. G12.1–G12.5 are shipped and closed; current production
inventory is exactly 30 operations and 30 health capabilities.
`Phase 6G-G13 — v1.0 Product Scope, Local-First Operating Model, and Post-v1.0
Hosted PostgreSQL Direction Freeze` is closed historical planning authority. Its
Model L statements remain accurate decision-time history but are superseded for
current v1.0 planning. `Phase 6G-G15 — v1.0 Operating Model, Authentication,
PostgreSQL, and Selected Source Portfolio Rebaseline` is the current planning
authority after successful delivery. It selects **Bounded Hosted Research
Workspace v1.0** under **Model H — Privately Hosted Individual-Account v1.0**,
managed OIDC-compatible authentication through a FastAPI BFF, PostgreSQL primary
persistence, and a conditional OpenCritic/IsThereAnyDeal/Gamalytic portfolio.
G15 changes planning authority only: none of those selected targets is current
runtime, and current startup remains local.
`Maintenance.10B — Frontend Feature-Boundary Lazy Loading` keeps the primary
`Research a game` route and automatic-report presenter eager while loading Saved
work and Advanced tools on first explicit entry. Project Records is a nested lazy
Saved work leaf and remains the only owner of its existing list request. First-
visit same-origin static feature chunks are not backend/API/provider requests.
G12.3 preserves that boundary by adding Recent reports as its own nested Saved
work dynamic owner; opening the Saved work overview still requests neither
history nor Project Records. The production build retains one
unsuppressed measured >500 kB primary/vendor advisory with zero secondary-workspace
leakage; no threshold, `manualChunks`, dependency, or build-configuration workaround
is part of that maintenance authority.
`Maintenance.10C — Provider-Neutral Identity Network/Error Semantics and Local
Configuration Guidance` preserves the identity transport and aggregate contracts
while classifying token-stage no-trusted-response failures as timeout, upstream, or
invalid-response rather than credential rejection. Token issuance/cleanup
uncertainty still latches and now retains fixed no-retry and backend-restart guidance
through the aggregate response. Provider labels are canonical `Wikidata`/`IGDB`, and
`identity_no_matches` requires at least one truthful completed or empty provider.
The module app still uses `load_settings(env_file=None)`; local `backend/.env` use is
an explicit Uvicorn `--env-file .env` choice. The maintenance changes no endpoint,
query, timeout, retry, `trust_env`, schema, operation, capability, persistence, or
live-provider authority.
`Maintenance.3 — Portfolio Identity, Favicon, and Cross-Surface Brand Foundation`
is the current stable presentation authority for the canonical public product name
`Game Market Intelligence Agent` and approved short form `GMI`.
`frontend/public/gmi-mark.svg` is the canonical repository-owned vector source for
the decorative React header mark and favicon; the four `webextension/icons/`
PNGs are derived raster assets packaged into both Chromium builds. Visible text
remains the accessible product-name authority, the current React screenshot bytes
are Maintenance.3-owned, and the slice adds no motion or runtime, API, schema,
provider, source, report, persistence, or history behavior.
Phase 6G-G8A — Deterministic
Structured-Fact Projection and Text-Only Extraction Runtime Foundation hardens
that unchanged one-source G4 path: the adapter now returns its existing canonical
IGDB bytes plus one private typed projection and typed limitation events; fixed
Python slots own structured metadata facts, while the one extractor call sees only
declared bounded summary/storyline segments and may return zero drafts. A private
owner/locator/budget validator merges deterministic drafts first before the existing
trusted-ID and G1.5.1 publication core. G8A changes no source request, provider,
public schema, API operation, frontend, persistence, history, or multi-source
authority; G2 fixture IDs and bytes remain exact, while selected G4 fact/claim/
rendered bytes migrate deterministically under a checked-in test manifest.
`Phase 6G-G8A.2 — Selected Profile-Report Single-Segment Fact Extraction
Contract Alignment` corrects the selected G4/G9B/G9B.2 OpenAI extraction
boundary without changing the generic G1/G2 extractor. A provider-private strict
result schema requires every selected-path model draft to carry exactly one
`SourceReference`; successful drafts are then converted explicitly to the
unchanged generic `FactDraft`. The selected prompt forbids merged segments and
cross-source corroboration, comparison, or inference. Invalid output fails after
the sole extraction call with no repair, retry, selector call, trusted ID, or
partial publication. Public schemas, presets, owner/locator/budget validation,
two-call maximum, and `store=False` remain unchanged.
`Phase 6G-G8A.3 — Selected-Profile Fact-Type Owner-Slot Extraction Contract
Alignment` closes the separate model-visible quota gap without changing those
budgets. Preset-specific required slot arrays now freeze each current selected
segment's fact type, quotation-summary classification, exact-one reference, and
owner maximum: G4 summary is `1 product_positioning + 1 core_experience`, while
Steam About is `2 product_positioning + 1 core_experience`. A selected-only
serializer exposes the same slot maxima from the current budget plan; exact source,
locator, and supplied-segment binding is checked before deterministic conversion to
the unchanged generic result. Same-type overflow fails after one extraction with no
repair, selector, truncation, or partial publication. G8A.2 remains the exact-one-
reference authority; G9B.3.1 remains the separate Steam About parser authority.
The explicitly approved G8A.3 verification-harness stabilization changes only
the React Steam browser-handoff test: deterministic readiness/focus waits and one
local two-run integration timeout preserve every assertion while production React,
global Vitest configuration, default parallelism, workers, and retries remain
unchanged.

`Phase 6G-G10A — Bounded Player-Feedback Evidence Dimension Source Method and
Trust Contract Planning` remains the historical Steam Reviews method-selection
authority. `Phase 6G-G10A.1 — Bounded English and Simplified-Chinese Steam Review
Language, Sampling, and Trust Contract Amendment` is the current future language/
sampling authority read with G10A: four independently bounded `english`/
`schinese` positive/negative strata, at most four model-visible reviews per
stratum and sixteen total, pair-level atomicity, aggregate English paraphrases,
and explicit non-representativeness. Language must never be interpreted as
nationality, residence, sales region, or market representation. G10A/G10A.1
remain planning authority; their historical bodies are unchanged.

`Phase 6G-G10B — Steam User Reviews Bounded Bilingual Player-Feedback Source
MVP` is the separately approved implementation. At its delivery it added one
explicit direct review-enabled operation and one capability-isolated browser-
continuation operation, making the then-current API exactly twenty operations.
It owns four fixed recent
`english`/`schinese` positive/negative review requests, independently atomic
language pairs, 2/4/6 ordered Source Records, a private 32-draft multi-reference
preset, one combined extraction plus the unchanged selector, deterministic
support/PII/NFKC/quotation-overlap validation, count-only public coverage, and
aggregate English paraphrases. Raw review text and reviewer identity are
request-scoped and not retained or published. G9B remains separate; G9B.2 and
the production WebExtension remain unchanged. G10B adds no representative-
market, prevalence, sentiment-score, nationality/region, history, persistence,
refinement, or live-provider-acceptance claim.

`Phase 6G-G10B.1 — Bilingual Player-Feedback Population-Wording Prompt and
Trust-Validator Alignment Correction` preserves that runtime while making the
existing deterministic population-wording policy one canonical Python-owned
authority shared by validation and the G10B provider input. Only the G10B
extractor advances to a v2 prompt with explicit sample-centric wording; invalid
output still rejects the complete extraction before trusted IDs or primary
selection. It adds no source, operation, schema, model call, retry, repair,
frontend, retention, history, persistence, or live-provider authority.

`Phase 6G-G10B.1.4 — Player-Feedback Quotation-Overlap Prompt and Validator
Contract Alignment` preserves the same runtime while making the existing exact
overlap boundary one frozen Python-owned policy shared by deterministic validation
and provider-visible metadata. English rejects cited-review shared runs of 20 or
more Unicode scalar values and Simplified Chinese rejects 12 or more; all checked
fields, cited-review scope, title exception, line-ending behavior, case sensitivity,
and complete-extraction fail-closed behavior remain fixed. Only the G10B extractor
advances to prompt v6. The correction adds no source, operation, schema, model call,
retry, repair, fallback, retention, history, persistence, or live-provider authority.

`Phase 6G-G10B.1.5 — Fact-Local Player-Feedback Trust Filtering and Browser-
Assisted Failure-Semantics Alignment` adds one private two-pass boundary to the
G10B extractor only. Whole-response structure, owner, source, locator, base-fact,
and conversion failures remain fatal; uniquely attributable review-content and
support violations are excluded before trusted IDs while lawful same-slot and
other-slot facts survive in stable provider order. Lawful all-review-filtered runs
may publish from the unchanged IGDB/Steam Store base coverage with a bounded safe
warning and an existing deterministic review limitation. Direct and browser routes
reuse one report core; React distinguishes genuine handoff failures, proven
downstream report failures, and ambiguous assisted failures. The slice changes no
source request, operation, capability, public schema, model-call budget, retry,
repair, fallback, history layout, Project Record, or WebExtension boundary.

`Phase 6G-G10B.1.6A — Steam Review Pair Safe Failure Classification and Current-
Response Warning Alignment` keeps five exact source-failure categories private and
process-memory-only, records only language, failed polarity, and category for an
expected unavailable pair, and removes broad collection-level built-in exception
downgrading. Unclassified internal source failures now fail the whole report through
the existing safe unexpected boundary before extraction or selection. Successful
direct and browser responses use the generic warning surface in English-pair,
Simplified-Chinese-pair, trust-filter, then history-warning order. Legal collected
zero-projection pairs remain collected. No failure diagnostic enters public coverage,
report/history data, or regeneration scope, and no request, schema, model-call,
retry, frontend production, or WebExtension boundary changes.

`Phase 6G-G10B.1.6B.1 — Steam Review Response-Contract Safe Substage
Classification and Compatibility Evidence Hardening` keeps every existing response
validator and rejection boundary unchanged while assigning each of 32 closed private
response-contract reasons to exactly one of seven process-memory-only coarse
substages. Response-contract exceptions and pair failures require the canonical
frozen diagnostic; every other failure category forbids it. Direct and browser
current responses expose only the substage-owned safe warning label, while exact
reasons, substages, and diagnostics remain absent from reports, history,
regeneration descriptors, lineage, and Project Records. Non-response warning bytes,
pair atomicity, request order, lawful omission, model calls, schemas, frontend
production, and WebExtension boundaries remain unchanged. Compatibility relaxation
and live-provider acceptance are not approved.

`Phase 6G-G10B.1.6C — Steam Review Item-Local Language/Polarity Rejection and
Simplified-Chinese Pair Preservation Hardening` preserves the fatal structural
preflight and the existing pair-atomic failure boundary while treating only a
structurally valid item's type-correct language or recommendation-polarity value
mismatch as a local omission. Each collected stratum owns one bounded private
omission count; successful direct and browser responses may expose only its safe
count-only `steam_review_item_contract_omission` warning before pair, trust, and
history warnings. Collected pairs may contain zero surviving items, and lawful
Simplified-Chinese or cross-language evidence remains eligible under the unchanged
support and trust policies. The count, rejected items, and warning are absent from
canonical Source Records, model input, reports, history, regeneration descriptors,
lineage, and Project Records. Wrong types and every other structural defect remain
fatal with the unchanged G10B.1.6B.1 private reason/substage and public pair warning;
requests, thresholds, schemas, model calls, frontend production, and WebExtension
production remain unchanged.

`Phase 6G-G9B — Explicit Steam AppID Binding and IGDB + Steam Store Two-Source
Limited Research Report MVP` adds one analyst-reviewed, zero-request Steam AppID/
expected-title binding to the confirmed IGDB selection and one separate bounded
current-response report operation. The new route reacquires the existing exact-ID
IGDB profile, then performs one fixed public Steam Store product-page GET, requires
exact expected-title parity, publishes exactly two Source Records under an
18-draft preset, and reuses exactly one extraction plus one primary-selection
call. The binding is an experimental identity assertion, Steam Store page material
is commercial/platform metadata rather than representative market evidence, and
G9B adds no search, discovery, auto-match, fallback, persistence, history, accepted
evidence, broad multi-source authority, or live-provider acceptance.

`Phase 6G-G9B.2 — Chrome/Edge WebExtension-Assisted User-Completed Steam
Product-Page Handoff MVP` adds only one exact same-AppID age-check classification,
a five-minute process-memory grant, a ten-minute single-use pairing, the sole
eighteenth user-page operation, one explicit React-mediated active-tab capture,
and one shared Chrome/Edge Manifest V3 unpacked package. Its production permission
boundary is only `activeTab`, `scripting`, and optional
`http://127.0.0.1:5173/*`; it imports no Cookie, session, account, history, storage,
or raw browser state, automates no provider challenge, retains no raw capsule,
and creates no persistence or history. Its isolated offline harness adds no live
provider acceptance. G9B.2.1 preserves every canonical and OG candidate under the
production Python marker semantics, performs no candidate deduplication or
selection, and prevents parser-ignored subtrees from re-entering title, short-
description, or About text. G9B.2.2 makes attribute emptiness and canonical `rel`
edge stripping use the exact supported Python `str.strip()` whitespace set while
retaining ASCII-only internal tokenization, complete-value OG comparison, and
exact candidate values. G9B.2 semantic closure is current only after both bounded
capture corrections. G9B.3.1 separately corrects the shared production Python
parser to require exactly one first-nonempty structural marker while projecting
later nonempty content headings in DOM order; empty headings remain inert and
missing, duplicate, or pre-marker content fails closed. The capsule protocol,
permission, operation, API, pairing, React, report, privacy, and retention
contracts remain unchanged;
future capture changes must retain the shared TypeScript/Python parser-parity
fixtures. Manual HTML fallback, Firefox, Safari, extension-store distribution,
deployment, authentication, and multi-user operation remain separately gated.

<!-- End of retained source segment. -->
