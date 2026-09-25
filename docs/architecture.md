# Current Architecture

## Active password/session safety

[R5 password/session safety](phase_6g_r5_password_session_safety.md) adds a separate
machine notification path and r5ps0017 after r4it0016. The migration initializes
inactive; startup never migrates or activates. Disabled composition preserves
the original28 BFF routes at that checkpoint,29 with its configured receiver.
The separate R5 session implementation below adds one finite intent route,
for29/30 in the new graph. A wholly disabled BFF still has0.
An independent producer signs exact notification bytes; a narrow receiver persists
idempotent receipts and monotonic owner cutoff. Existing JWT/AuthDB owners require
trusted fresh auth. Under active V1, D=min(original absolute,auth_time+300s).
The separately adopted V2 described below uses 30-minute idle/four-hour absolute
limits with required independent 600-second observations; its sensitive actions
retain the five-minute recent-authentication requirement.

Frozen server owner/session/credential-generation/policy/D proof is checked in
actual report and cost transactions. Rotation or another same-owner session cannot
authorize an old operation. Private publication refusal is401; DB unavailability
is503 without returning the report. Already authorized spend can settle/close.
Catalog, role admission and minimal owned export adopt the actual new revision.
Offline/synthetic acceptance remains distinct from the
[R1/R4 controlled cutover](phase_6g_gpt6_luna_migration.md), which installed
production r5ps0017 and r1lm0018, and the later
[R5 live acceptance](phase_6g_r5_password_session_safety.md#2026-09-23-utc--private-production-wiring-and-bounded-live-acceptance).
After approved drain, the global five-minute policy became active with the
matched Action, receiver and Render graph. A native reset produced a durable
cutoff and two protected HTTP401 results before the old sessions' D; fresh
same-owner login succeeded. The policy cannot be safely disabled as a routine
rollback. In-flight pre-activation output and live paid settlement were not
retested; the database barrier does not recall already emitted bytes.

## Default-closed OpenCritic extension

[R4 professional critic evidence](phase_6g_r4_opencritic_critic_evidence.md)
reuses the protected selected-IGDB, single Generate, cost/session and publication
owners. The independent versioned family preserves the IGDB report and adds a
typed Source→Fact→Claim annex for deterministic metrics, attributed exact excerpts
and separate model opinion. Selection/opinion shares extraction; synthesis remains
the second and final model call. Same-scope child and owner originals use existing
PG/history/export paths and shared five slots. No added route or source fusion.
The approved one-root initial scope defers the revision to the actual selected
request, resolves the official/candidate method from the same first detail, and
stores only the original strict binding in report provenance. OpenCritic-mode
Search dispatches IGDB only; other modes retain their source composition. An
initial scope permits an explicitly configured one-to-three attempt bound and
cannot authorize a child run; successful publication stops further attempts.
Review rows whose attribution links fail the unchanged HTTPS validator are
excluded with their text, preserving valid metrics and remaining media evidence.
A finite partial-coverage limitation crosses the strict backend/React boundary;
identity conflicts still reject, and no review link is fetched or rewritten.

The additive r4oc0019 follows r1lm0018 with exactly two CHECK changes. Explicit exact
catalog profiles admit both revisions, including the receiver's read-only metadata
admission and four-function permission boundary. Old-schema or disabled composition
reads no new key and constructs no OpenCritic client. The separately authorized
production migration installed r4oc0019 while preserving active R5. Startup performs
no migration, policy activation or source opening.

## Protected joint-report implementation

The [joint contract](phase_6g_r4_joint_report_contract.md) selects a separate
joint_game_evidence family, strict versioned descriptor/scope and fourteen-section
report. Professional critic evaluation and pricing/promotions are first-class
sections. A bounded collector merges six evidence streams from five provider
groups, including Wikidata, with explicit requested/acquired/missing/excluded
coverage and substantive minimum evidence. Ordinary source failures allow the
remaining evidence to support a report; identity/auth/cost/publication failures
retain their own terminal semantics. The
[joint implementation](phase_6g_r4_joint_report_implementation.md) composes these
owners through the existing BFF, cost ledger and PG publication path. Additive
r4jg0020 provides durable manifest/grant/run/permit admission, with no startup DDL
or default source allowance. Old-schema closed mode remains supported.
Current OpenCritic and ITAD annexes, old combined IGDB+Wikidata and all originals
remain unchanged; production joint migration/activation and live quality are
separate from the synthetic implementation.

[C17](phase_6g_c17_steam_candidates.md) adds explicit zero-request Steam candidate
projection and an optional joint Store capsule through the existing available
endpoint. A finite registry binds pairing to the original session proof, scope
and prior report; waiting reserves no model task. Closed public-page projection
enters a new input-scope root with receipt time and digest. Reviews stay
independent, raw capsules stay in request memory, and older R4 descriptors omit
the optional field exactly. No route, DDL, browser permission or R5 policy changes.

The [R5 session implementation](phase_6g_r5_session_usability_implementation.md)
adds default-unactivated30m idle/four-hour absolute sessions. Post-lock database
time controls I/D; explicit activity renews only I, while fixed operation binding
excludes that mutable field. Sensitive other/all revocation consumes a same-owner,
credential/purpose/target-bound recent-auth intent in the mutation transaction,
only after explicit confirmation. Additive r5su0021 follows r4jg0020; old rows
retain their original V1 policy/D and default new issuance remains V1.
Receiver privileges/budgets, R4 settlement and C17 pairing caps stay bounded.
The production continuation installed the chain through r5ir0022 and adopted
V2 with required independent compensation. Joint research and public registration
remain closed; schema installation grants no research or public-launch authority.
The [account-error correction](phase_6g_r5_account_error_semantics.md) extends the
existing callback/handoff enums with service_unavailable. The real owner produces
typed denial or dependency failure; the BFF emits fixed401/503 HTML and preserves
successful303/post-commit cookie issuance. Host/path/framing admission precedes
resource borrowing; an empty callback uses no DB/provider. The shared cache owner
forces three no-store headers on private/errors, preserving admitted hashed assets.
React retains anonymous200, explicit401 Sign in, generic403, sensitive409 with
ordinary-session continuity, and explicit status checks after uncertain outcomes.

The approved r5ae0025 successor changes only three password-revalidation function
bodies to raise SQLSTATE GM401 for inactive/missing owner denial. The gateway
maps that exact typed signal without parsing exception text. Full catalog hashes
admit both r5pt0024 and r5ae0025 with unchanged grants, RLS, budgets and policies.
Production adopted r5ae0025 after compatible code became Live; bounded post-commit
verification confirmed the exact catalog and unchanged permissions/policy/usage.
The predecessor remains compatible and conservative for its ambiguous SQL denial.
Startup never migrates. Lifecycle/full closure remain open.

The [independent revalidation extension](phase_6g_r5_independent_revalidation.md)
adds r5ir0022 after r5su0021: four forced-RLS coordination tables, an independent
function-only principal, exact-user Management reads and a 600-second observation
limit. HTTP occurs outside user/session/cost locks; original transaction owners
recheck freshness and cutoff at each admission. One atomic operator transition
requires compensation together with V2 behind the existing closed/drained barrier.
The exact-user request excludes17 named unrelated profile fields because the
provider rejects last_password_reset in its inclusion list. The response parser
still accepts only the three required top-level fields and one exact database
identity; any optional/future field fails closed. Responses remain bounded and
are never logged or retained as profiles.
Ordinary logout and lawful settle/close remain available during provider outages.
Disabled composition retains old r4oc0019/V1 startup with zero Management clients.
Installation and checks-pass code deployment do not adopt the production policy;
credentials, live evidence and continuing call budgets are separate controls.

The [public-test capacity extension](phase_6g_r5_public_test_capacity.md) adds
r5pc0023 without changing earlier migration bytes. Migration preserves the
two-owner policy; a separate operator CAS adopts all eligible application users,
3,000 GETs / 24 tokens per UTC day and eight in-flight checks. Same-user requests
share work; durable global permits are spaced one second apart. Observed results
release slots, while unknown outcomes retain bounded crash leases. Durable
70/90% flags and sanitized service warnings survive restarts. Required checks,
600-second freshness, existing identity/session rules and fail-closed behavior
remain. Separate approved operator adoption activated this capacity policy in
production on2026-09-25 at06:06:27 UTC. Registration remains closed; token
cold-start sizing and Free mail entitlement retain their explicit limits.

The [R5.1 paid-instance performance extension](phase_6g_r5_1_render_performance.md)
keeps one worker on the existing 0.5-CPU/512-MB instance. Only admitted public
content-hashed assets receive immutable caching; private content, downloads,
redirects and errors explicitly prohibit browser and CDN caching. An exact
/health/ready probe reports startup admission without provider or database I/O.
Additive r5pt0024 shortens token permit spacing from ten seconds to one while
preserving the 24/day cap and every session/freshness boundary. Finite catalog
admission supports both r5pc0023 and r5pt0024 for code-first deployment. The phase
record distinguishes local measurements from separately confirmed production
adoption; it makes no public-launch or production performance guarantee.

## Preserved ITAD extension

[R4 ITAD](phase_6g_r4_itad_price_snapshot.md) adds one protected-only family.
[R4B's unified action](phase_6g_r4_live_itad_price_snapshot.md) selects the existing
permitted report family on the server (28 enabled BFF operations at that checkpoint
including R5 capability; the later session-intent route brings this to29; disabled zero).
Finite optional ITAD availability failures reuse the acquired IGDB profile and
save a partial report with its limitation. Exact identity, source permission,
cost, capacity and window gates remain. Supplier dates older than seven days
produce an age warning; actual expiry and integrity checks still exclude quotes.
Default local16/16 and legacy30/30, their seven families and model contracts stay.
One opt-in exact IGDB profile binds Steam AppID; three finite HTTPX ITAD requests
prove the catalog round-trip before the unchanged two-stage IGDB narrative.
Independent deterministic evidence/outer export persists through the existing
owner-locked publisher, descriptors, history and owner export. React's actual
workflow and Report/Evidence/history renderers consume strict new DTOs.
No filesystem fallback, model ITAD input, source fusion or background monitor.

[R4 explicit saved-parent admission](phase_6g_r4_saved_parent_child_admission.md)
optionally binds one active initial ITAD root by ID, private regeneration scope
and original artifact hashes in the existing finite server profile. Fresh owner,
session, descriptor, identity, time and capacity checks admit a prior-window root
without reconstructing any receipt. A resource-graph lock consumes one attempt
across intents/sessions before direct dispatch. It adds no durable ledger; a boot
change requires a new author decision. Absent configuration preserves the original
current-window/session receipt gate. Strict ITAD children cannot use optional-source
fallback, and the existing cost/publication/settlement owners remain unchanged.

New r4it0016 only extends two exact report CHECKs. New code with old r4ad0015
and ITAD closed preserves auth/old history; no key/client/migration is required.
Exact catalog profiles and new readers retain the original grants/RLS.
Synthetic PG verified upgrade/old bytes/export and rollback refusal with active
or tombstone ITAD rows. Production r4it0016 migration/data preservation is
independently verified; see the [operations record](phase_6g_r4_itad_production_migration.md).
Personal live evidence and its limits are recorded in the
[bounded live record](phase_6g_r4_live_itad_price_snapshot.md).
Old-binary/new-schema compatibility remains unaccepted.
Historical counts below retain checkpoint scope.

## Earlier architecture and continuing owners

[G18I](phase_6g_g18i_portfolio_free_deploy.md) selects a noncommercial controlled
portfolio demo as the current launch goal. Its prepared Render Free module wraps
the G18H Web factory once, preserves its lifespan and finite public bundle, uses
strict default-host TLS ingress and direct Neon TLS, and blocks paid/source work.
It adds no database schema, distributed registry or alternate authentication.
[G18K](phase_6g_g18k_canonical_domain.md) adds an explicit custom-origin option
on that same Free ingress: platform identity remains separate from one strictly
configured application Host. Default onrender compatibility, the 25 operations,
resource ownership and research barrier remain. The
[2026-09-21 domain/mail configuration](phase_6g_r5_domain_mail_configuration.md)
now selects https://gamemarketlens.com on the unchanged protected runtime.
HTTPS, www redirect and existing-author login/logout were observed; direct
old-host HTTP acceptance remains unverified. Native Resend is configured, with
one native test Delivered and author receipt confirmed; public registration
remains unavailable.
[G18J.2](phase_6g_g18j_2_controlled_activation.md) adds an explicit default-false
controlled-activation navigation option through the existing BFF/Web composition.
The Render launcher selects it by default: sign_up retains prompt=login and omits
screen_hint=signup. [R5](phase_6g_r5_public_signup_activation.md) lets one explicit
configuration snapshot select public signup navigation and its minimal no-store
capability response. Only exact `true` enables discovery; absent/`false` keeps
Render controlled. Generic Python navigation defaults remain compatible, with
explicit flag/argument conflicts rejected. C1, callback validation, PG binding,
session and research-cost ownership remain unchanged.
[G18J cloud acceptance](phase_6g_g18j_cloud_acceptance.md) records the deployed
protected shell, two verified accounts with distinct PG owners/sessions, bounded
session lifecycle/isolation and persistence through a deliberate Render restart.
At that checkpoint, search and all research dispatch were closed. The later
[bounded live Store acceptance](phase_6g_r4_live_steam_store.md) completed one
Hades direct root and one Witcher hosted browser-assisted root, then restored
closed mode. Those two exact cases do not accept standing hosted generation,
generation memory, full graceful shutdown, report recovery/deletion or
commercial readiness.
[G18M](phase_6g_g18m_durable_research_cost.md) adds explicit durable cost admission
inside the existing protected execution owner. PostgreSQL locks global then owner
budget rows in short transactions; each extraction/synthesis attempt consumes one
committed stage permit. Usage settlement is independent of report publication.
Exact old-catalog compatibility keeps the shell/session available and cost execution
closed; the complete `g18m0014` catalog uses a restricted revision reader. Three
internal tables retain only owner/operation/policy/amount/state. No report schema,
local/legacy dependency, real Neon migration or Render activation changes.
[G18M.1](phase_6g_g18m_1_luna_cost.md) historically bound protected paid
execution to `gpt-5.6-luna`. [R1/R4 GPT-6 migration](phase_6g_gpt6_luna_migration.md)
selects `gpt-6-luna` for future execution and preserves that earlier policy
for old operation settlement. At that cutover, its additive `r1lm0018`
transition left research closed and R5 inactive. The later approved R5 wiring
and activation are recorded above. Original SDK response JSON is validated
before any coercion or structured parsing. A versioned Standard/direct-USD schedule prices reasoning,
cache reads/writes and whole-request long context separately from the conservative
reservation maxima used by the unchanged SQL formula. Historical policies remain
readable for settlement and close; they cannot obtain new execution permits.
R2 subsequently applied the unchanged `g18m0014` migration to the existing Neon
database. Its recovery copy predates R3 report/cost data and is not an automatic
production restore source.

R3 adds `ControlledResearchAdmission` to the existing BFF resource owner.
Render's outer ingress remains closed by default and admits only exact
method/raw-path pairs in `search_only` or `igdb_only`. Original authentication,
same-origin/CSRF and schema validation precede the author/game/window guard.
Free searches consult server configuration without reading paid eligibility.
Paid direct work carries a server-minted scope/window context through the same
UoW reservation and each persistent stage permit; expiry or closure does not
block settlement, source cleanup or close. Limits remain PostgreSQL-owned.

The finite policy pins Luna/SDK 2.54.0, output caps 4096/6144 and complete request
bytes 262144. A shared transport observer records only finite request categories
and validated fee counters. It introduces no retries, fallback, quota platform
or database fields. The first confirmed saved parent has an ephemeral
author/session/scope receipt; regeneration also rereads its stored descriptor,
scope, timestamps and lineage. Lost or consumed intent state is not reconstructed
after restart. History-capture meanings and canonical artifacts are unchanged.

React adds an explicit IGDB-only action over the selected Hades match's unique
IGDB member. Original dual-source classification remains intact, and existing
selection revision, invalidation and focus rules apply. Other report families
remain implemented for local/legacy use but outside this cloud opening.
[Configuration and execution](../backend/README.md#r3-bounded-hades-configuration)
and [current acceptance status](../PROJECT_HANDOFF.md) distinguish implementation,
synthetic evidence and actual bounded live results.

[R4 metadata enablement](phase_6g_r4_metadata_source_enablement.md) adds separate
finite search/selection profiles over the existing IGDB, Wikidata and combined
services. Exact server-minted selection permits bind owner, configuration,
family, members, language, revision and UTC window before source/cost dispatch.
The durable cost adapter rejects a different owner or permit. At most five
confirmed root receipts admit same-scope regeneration; no restart reconstruction
or eviction widens permission. Existing raw-usage settlement, five capture
outcomes, publication, immutable bytes and catalog hashes remain unchanged.
Production stays closed. Separate Store and
[Reviews profiles](phase_6g_r4_bilingual_reviews_enablement.md) now admit their own
exact direct/browser families through the existing Render/BFF owners. Reviews
retains `player_feedback`, runtime-owned claims and fresh child capture; default
HTTPX observation records only four finite stratum categories. Their offline/PG
acceptance does not accept real bilingual Reviews or Reviews Send. The
[source matrix](v1_source_support_matrix.md) preserves each path's remaining
hosted/live work and the independent new-source branch toward public v1.0.

The following phase descriptions retain their original bounds. Commercial Model H
requirements are no longer universal demo prerequisites; adopted security and
existing-data responsibilities remain.

Game Market Intelligence Agent is a Python modular monolith with three direct
delivery surfaces over shared application, ingestion, analysis, validation,
report, and export boundaries:

- CLI `examples`, `sample`, `custom`, `custom-preview`, and the isolated G1
  `research-report` proof;
- a local-only FastAPI delivery wrapper;
- the default React `Research a game` and `Recent reports` destinations;
- an explicit local legacy factory and development HTML entry for historical
  workbench access, excluded from hosted v1.0.

The optional Chrome/Edge WebExtension is an auxiliary exact-local-origin Steam
handoff into React; it adds no separate analysis implementation.

[G18F](phase_6g_g18f_react_protected_reports.md) is an approved implementation
candidate with passed bounded native acceptance; delivery is recorded in the
handoff and independent closure/readiness remains separate.
It composes the same React application with an explicit startup-selected
protected profile, an account/session boundary and a typed adapter to the
existing G18A-E BFF. Missing/local profile retains the default filesystem path;
protected requires HTTPS and same-origin relative /api/v1 requests. Unknown
profiles fail closed. No new production BFF route, factory, database object,
domain service or hosted launcher is added.

The [G18F.1 correction](phase_6g_g18f_1_foreground_continuity.md) separates
the hard security epoch from bootstrap revision and business scope. Ordinary
foreground/explicit checks suspend one memory candidate without replacing the
React subtree key. Fresh BFF session ID, c1, creation and absolute-expiry
continuity permits resumption; normal last-seen/idle touch changes do not reset
work. Failed or changed identity observations, account mutations and the
existing page/peer boundaries hard-clear it. Dispatch and result-release gates
require confirmed authentication; in-flight ownership uses the unchanged hard
epoch plus original scope. One original response may await confirmation inside
its original bounds. Hidden/inert content, portal gates and marker removal
prevent private interaction until confirmation. Pairing TTL/single-use, parent
checks, artifact bytes/hash and server authorization remain authoritative.
Bounded native acceptance covers real foreground continuity, original-pairing
Send, credential rotation, protected disk downloads and real Chrome 200%.
Actual hosted/provider and independent readiness acceptance remain separate.

The [G18F.2 correction](phase_6g_g18f_2_handoff_settlement.md) keeps pairing TTL
as capture-admission control. Consuming an accepted capture synchronously closes
replay, clears its marker, and makes an already queued expiry callback inert.
The original submit still obeys its request deadline, scope, hard security epoch
and BFF response; local dispatch does not prove server claim or persistence.
An explicit scope change still cancels it after the marker is gone. The same
queued-callback guard applies to regeneration, retaining parent checks.
Session-gate display ownership moves to the existing CSS Module's `[hidden]`
rule with the same hidden/inert attributes and subtree identity. The correction's
own native acceptance and delivery are recorded separately.

The [R4 author-assisted owner export](r4_owner_data_export.md) is a separate local
CLI/use case and fixed PostgreSQL reader. One admitted REPEATABLE READ/READ ONLY
snapshot produces a bounded safe projection and original report BYTEA; the
connection is released before complete no-clobber NTFS ZIP publication. The
custody manifest does not supply authentication, encryption, deletion or restore.
No BFF factory, ordinary repository, public schema, route or frontend composes it.

[Phase 6G — R4 account disablement](phase_6g_r4_account_disablement.md) adds a
separate local operator use case with purpose-limited SECURITY DEFINER mutation
and stable read-only inspection. One transaction locks cost control, owner cost,
user and sessions to disable/revoke/close eligibility and record a minimal result.
Report bytes, identities and cost accounting survive. Exact `g18m0014` and
`r4ad0015` catalogs remain distinct; startup performs no migration, grant or seed.
The new-schema export includes the owner-related audit category. Existing guards
reject disabled users on subsequent protected checks; no public administration,
Auth0 logout, remote erasure or production migration is supplied by deployment.

The four account states remain checking, anonymous, authenticated and unavailable.
[R4 account UX](r4_account_ux_session_revalidation.md) derives initial-check,
revalidating and hard-transition presentation without changing that authority.
One AccountSessionProvider owns the existing lifecycle listeners; App retains
only the public shell and nonprivate navigation. AccountControls owns compact
state-specific entry points and nested security disclosure. PrivateWorkspace
mounts each private subtree only with a session candidate, keyed by hard epoch.
PrivateSessionGate measures confirmed geometry before hiding, reserves only its
height with an empty SVG, and retains hidden/inert plus action/lease gates.
It restores valid focus with preventScroll only without an intervening user
choice. Hard transitions reset navigation before private initialization and
destroy the previous subtree, measured size and focus references.
SessionConfirmation expires body-portal confirmations across checking and
observation changes; inspector selection may remain in the gated subtree.
The protected UI reads one strict public capability independently of AccountSession.
Only anonymous, operable state plus explicit true exposes Create account, which
uses the existing signUp authorization method. Default controlled activation
services remain. Unknown/failed capability keeps Sign in available and never
restores private state or changes identity/epoch.
Local composition has no account provider and retains its original behavior.
The browser receives
only the existing public BFF DTOs; no legacy filesystem envelope or metadata
is fabricated. Current report data and five history-capture outcomes remain
separate. Saved history retains actual public summary/detail/lineage; saved
downloads read server artifact bytes and verify size/hash. Seven-family
metadata-v2 regeneration obtains a fresh server-issued exact-scope intent and
uses the original direct/browser report workflows.

The extension candidate offers exactly HTTP127.0.0.1:5173,
https://g18f.localhost:8443 and https://gmi-portfolio.onrender.com. Each explicit
Send requests only the selected optional host; discovery, standalone injected
marker/post functions and navigation checks enforce the same exact origin.
Offline diagnostics/test manifests retain only the two local targets. Candidate
code/build evidence is separate from real hosted permission, activeTab and Send.
The task-native fixture borrows the canonical real-PG/BFF resource graph and
uses synthetic OIDC/source/model transports. TLS probes, HTTP unit tests,
synthetic captures and Blob creation do not replace actual browser Cookie,
extension Send, native200%, downloaded disk-byte or actual-provider6b gates.
[G18G](phase_6g_g18g_configured_bff_entry.md) adds a separate configured protected
BFF factory over these existing services. Its finite explicit inputs construct
three distinct authenticated/pre-auth/auth Engine and Session families in one
PG database, with read-only role/object admission before serving requests.
The existing BffHttpResources owner and admission gates quiesce and drain active
work before clients and pools close; separate applications share no resource
owner or continuation registry. Five externally retained typed keyrings preserve
the original credential windows across restarts; process-memory intents do not
survive. Disabled/default BFF remains empty and enabled composition retains the
same 25 routes. The entry adds no schema, migration, provider algorithm, public
DTO or anonymous report mount. See the backend README for the installed Uvicorn
factory recipe and its single-worker, lifespan and logging constraints.

[G18H](phase_6g_g18h_protected_web_delivery.md) composes that same application
with a startup-admitted protected Vite bundle. The build plugin records the
actual resolved profile, Vite dependency graph and emitted bytes/hashes.
The Web factory snapshots the original configuration plus one explicit
`GMI_WEB_BUNDLE_ROOT`, validates the finite build before acquiring pools, and
wraps the original lifespan once. Immutable admitted bytes belong to one app.
Public GET/HEAD root, icon and manifest-listed assets add three static route
patterns; the original 25 business operations and their authorization remain.
No synthetic identity/control route, SPA fallback, file watcher or package
directory server belongs to this production entry.

Actual secret delivery, HTTPS termination and proxy routing,
Auth0/Resend, migration/lifecycle, selected sources, managed-PG/recovery and all
remaining release obligations stay under G15/G16A/G17AH. The default product
is still the local report-only application; the configured protected entry
does not authorize production admission.

The top-level `backend/` workspace is the explicit Python build and workspace
boundary. It contains the unchanged `game_market_intel` modular monolith,
FastAPI wrapper, CLI, tests, checked-in runtime data, and diagnostics. React and
the WebExtension remain sibling delivery workspaces at repository root. This
layout creates no service split and adds no Docker or deployment behavior.

The default runtime exposes only the automatic-report path under
[G17AK](phase_6g_g17ak_v1_report_only_cutover.md). The explicit local legacy
workbench retains Custom Analysis over checked-in packs or manually supplied
context, competitor CSV and feedback TXT/CSV. The selected-game report path uses one explicit
provider-neutral aggregate Search and selection, then dispatches an existing
IGDB-only, Wikidata-only, or combined profile operation. Both paths remain offline-
testable by default and perform no crawling, freshness scoring, or broad source
discovery. A1 adds one explicit fixed public Steam News source-candidate request.
G4 adds the exact-ID IGDB profile source; G11B adds the exact-QID Wikidata source;
G11C adds the bounded combined/one-source-partial profile. G9B adds one separately invoked limited
report over that reacquired IGDB source plus one explicitly bound, fixed English/
US Steam Store product-page GET; it adds no search, discovery, auto-match, fallback,
or representative-market-evidence claim. G9B.2 adds only the exact eligible
same-AppID age-check classification, one process-memory grant/pairing coordinator,
and an explicit Chrome/Edge active-tab capsule handoff through React to the sole
eighteenth route. G9B.2.1 preserves Python-observable candidate multiplicity and
ignored-subtree exclusion; G9B.2.2 makes attribute emptiness and canonical-`rel`
edge stripping match the exact supported Python `str.strip()` set without changing
candidate values or OG complete-value comparison. G9B.3.1 separately corrects the
shared Python About parser to require one first-nonempty marker and retain later
nonempty content headings at their DOM positions. The path follows no challenge,
imports no browser state, and retains no raw capsule. C1 and E5 retain two separate
identity-only services: configured IGDB and credential-free Wikidata. G11A composes
them behind the single aggregate operation, strictly preserves provider records,
and publishes provider-neutral game matches. React requires one explicit selection;
candidates remain volatile non-evidence and none enters analysis automatically.

All completed current-analysis paths normalize accepted records into stable
`cmp-*` and `fb-*` evidence, derive the competitor matrix, invoke the narrow
competitor-summary provider, run deterministic analyzers, validate citations,
and produce Markdown plus public JSON schema `3c.3`.

The separate G1 path takes only one registry-owned checked-in packet. It
normalizes safe `src-*` records, obtains structured fact and fixed-report drafts
from deterministic fixtures by default or two bounded OpenAI stages when
explicitly configured, creates trusted `fact-*` and `claim-*` IDs in Python,
validates every claim → fact → source relationship, and returns current-run
Markdown plus `automatic_research_report_v1` JSON. G2 exposes the checked-in path
through two registry-only FastAPI operations and one React destination. G4
refactors only the validated-material portion into a generic shared core, then
feeds it one independently reacquired, strictly projected exact-ID IGDB profile.
G8A wraps the unchanged canonical material in a private typed projection: one
provider-neutral Python projector creates fixed structured-metadata drafts, the
single extractor receives only declared bounded summary/storyline segments, and
owner/locator/type/section/total budgets validate a deterministic-first merge
before the existing trusted fact-ID boundary. The second configured call remains
the flat primary-fact selector. G9B supplies that same core with exactly two
validated materials in IGDB-then-Steam order under an 18-draft preset. It requires
at least one publishable Steam Store fact and fails atomically if either source,
title parity, cleanup, extraction, selection, or publication fails. All result
kinds reuse the same report, evidence, Markdown, JSON, download, navigation, and
inspector presenter. Checked-in examples remain current-response-only. When the
independent history root is configured, G12.2 captures the seven eligible selected-
game public results after final validation; none creates a Project Record. G12.4A
adds private descriptors and metadata/lineage v2 to new bundles. G12.4B lets one
active eligible v2 detail create a ten-minute single-use intent and reacquire its
exact request through five direct dispatches or two fresh isolated browser re-
handoffs. A durable result is a new immutable child; the parent remains unchanged.

G10B adds a separate direct report operation and a capability-isolated browser-
continuation operation without widening G9B or G9B.2. After the same explicit
IGDB/Steam identity binding and profile/store validation, its review source makes
exactly four fixed, non-paginated Steam User Reviews GETs in English-positive,
English-negative, Simplified-Chinese-positive, Simplified-Chinese-negative order.
Each language pair is atomic; a valid response can therefore contain two, four, or
six ordered Source Records. Deterministic projection retains at most four eligible
unique reviews per stratum and sixteen total, strips author identity, and publishes
only count/time-scope metadata. A capability-private 32-draft multi-reference
schema and trust validator permit only bounded aggregate English paraphrases with
language-aware support. The public result exposes count-only coverage and explicit
non-representativeness limitations. Raw bodies, raw reviews, and pairings remain
volatile; an eligible successful public report may be captured only by the separate
configured history layer. There is no nationality/region inference, prevalence
claim, or live-provider acceptance.

At G10B.3 delivery, an IGDB-only selection retained **Generate profile report** and
confirming a Steam binding replaced that CTA with one G10B **Generate report**
action. G11D later preserves the compatible profile action/result while presenting
Steam as a separate report family. Review-unavailable coverage remains inside G10B's two-,
four-, or six-record result semantics. React never calls G9B first or as fallback;
R4 now also exposes **Generate Steam Store report** through the existing
G9B/G9B.2 workflow alongside the unchanged feedback action, without a new workspace.
The separate `steam_store_selected` profile binds one exact IGDB/Steam composite
and owner/window to direct or explicitly enabled browser execution. Registry-owned
coordinators and claimed flows carry server-issued permits through existing PG
admission. Claimed admission survives pairing TTL; the current window still gates
reserve/dispatch while known settlement/close may complete. Browser capsules never
cause a Store GET. Default-transport HTTPX attempts use `steam.store.page`.
Schema, prices and report shapes stay unchanged; production stays closed. See
[the Store implementation record](phase_6g_r4_steam_store_enablement.md) and
[bounded live execution](phase_6g_r4_live_steam_store.md).

G8A.2 narrows only the selected G4/G9B/G9B.2 OpenAI extraction adapter. Its
provider-private strict output schema requires exactly one `SourceReference` for
each returned draft, and its selected-profile prompt requires that reference to
identify the one declared segment that supports the draft. Valid private drafts
are explicitly converted to the unchanged generic `FactDraft` before the existing
owner/locator/budget and trusted-ID boundaries. The generic checked-in G1/G2
extractor and `FactExtractionResult` remain multi-reference-capable and unchanged.
An invalid selected result consumes the sole extraction attempt and fails safely;
there is no repair, retry, selector call, trusted ID, or partial publication.

G8A.3 adds a second selected-only boundary alignment without changing G8A.2's
exact-one rule. G4 and G9B/G9B.2 now bind distinct required private slot-object
schemas and serialize the matching current owner quotas into each supplied segment.
Schema `maxItems`, model-visible maxima, and `ResearchFactBudgetPlanV1` owner slots
must agree. G4 summary permits one positioning plus one core-experience draft;
Steam About permits two positioning plus one core-experience draft. The adapter
validates exact source family/type, source ID, locator, and segment ownership before
flattening in fixed slot order to the unchanged generic result. Downstream owner,
segment, section, total, coverage, and duplicate checks remain final authority.

G10A and its later G10A.1 amendment retain the planning authority. G10A selects
Valve's documented `GET https://store.steampowered.com/appreviews/{appid}` method,
exact AppID binding, and UGC/trust base. G10A.1 is the current future language and
sampling contract: English-positive, English-negative, Simplified-
Chinese-positive, and Simplified-Chinese-negative pairs execute in fixed order,
project no more than four eligible unique reviews per stratum and sixteen total,
and preserve pair atomicity, partial-language coverage, aggregate English
paraphrases, no author identity/raw-review retention, and explicit non-
representativeness. The four records remain one Valve endpoint/source family, not
independent triangulation; language is not market or nationality. Implemented G10B
uses the required separate multi-reference review schema and explicit capability;
it does not silently widen G9B. G12.2 later adds three history operations and
capture delivery status without changing these source/report contracts. The
historical legacy architecture has thirty operations and thirty health
capabilities. G17AK contracts the default startup surface to exactly sixteen
operations and sixteen capabilities; capture remains a capability, not a route.

## Current shipped architecture

**Current shipped capability:** one local Python modular monolith exposes the
default 16-operation/16-capability FastAPI wrapper, the two-destination React
product, the CLI proof surface, and the optional unpacked Chrome/Edge WebExtension.
The explicit local legacy factory retains the historical 30/30. Seven
eligible selected-game report families may publish into the independent
filesystem-backed global latest-five history; Recent reports supports immutable
reopen, exact stored download, confirmed deletion, and metadata-v2 exact-scope
regeneration with lineage. Legacy Custom Analysis and its separate Project Records
formats/storage remain unchanged but are not selected for hosted v1.0. Their PG
repositories and dedicated migration have no scheduled implementation and do not
block BFF, Report History migration or release. Default React neither imports the
legacy workbench nor discovers its browser draft.

## Selected revised-v1.0 target architecture

**Selected revised-v1.0 target — not current runtime:** **Bounded Hosted Research
Workspace v1.0** uses **Model H — Privately Hosted Individual-Account v1.0**.
The target is a privately hosted React frontend and FastAPI backend-for-frontend,
public verified-email self-registration through Auth0 Customer Identity Cloud,
private owner-isolated individual workspaces, server-side opaque application
sessions, PostgreSQL primary persistence, and server-owned provider/model
credentials. Product ownership is individual-user only: no anonymous or
unverified-email access, organizations, teams, shared workspaces, billing, social
login, or public operator signup is selected.

PostgreSQL with SQLAlchemy 2.x, psycopg 3, and Alembic is the selected application
stack. Canonical Markdown and JSON bytes initially belong in PostgreSQL `BYTEA`
columns with relational metadata; query projections are not canonical authority.
The target retains latest-five active eligible automatic reports per user and
requires exact-byte/hash migration, rollback, backup/restore, and cross-user
isolation acceptance. No executable schema, exact package version, cloud vendor,
managed database provider, or OIDC vendor is selected here.

The following diagram is **selected revised-v1.0 target — not current runtime**:

```mermaid
flowchart LR
    BROWSER["Browser"] --> REACT["Privately hosted React"]
    REACT --> BFF["FastAPI BFF"]
    BFF --> OIDC["Auth0 Customer Identity Cloud<br/>selected; future / unconfigured"]
    BFF --> PG["PostgreSQL<br/>opaque sessions + owned artifacts"]
    BFF --> PROVIDERS["Bounded provider adapters"]
    EXT["Optional hosted-origin<br/>WebExtension"] --> PAIR["Hosted React pairing"]
    PAIR --> BFF
```

The existing local FastAPI, React, filesystem stores, CLI/mock/fixture paths, and
loopback unpacked WebExtension remain current shipped and developer/reviewer proof.
They are also migration-source compatibility surfaces, not the revised hosted
end-user operating model. v1.0 selects no local↔hosted automatic sync, dual-mode
promise, offline account mode, or local authenticated PostgreSQL product. Hosted-
origin WebExtension adaptation has one exact Witcher active-tab Send acceptance;
public packaging, ordinary-user removal of the two development targets and
multi-browser/multi-game acceptance remain separately gated.

## Selected PostgreSQL persistence and migration architecture — not current runtime

[Phase 6G-G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md)
is the subordinate current authority for the selected revised-v1.0 PostgreSQL
persistence, canonical-artifact, repository/unit-of-work, filesystem-migration,
database-test, and recovery architecture. G15 remains the overall product and
operating-model authority.

The selected future composition keeps application services authoritative for use-
case and domain validation, injects one transaction-scoped
`PersistenceUnitOfWork`, and reaches the dedicated PostgreSQL `gmi` schema only
through repository ports and PostgreSQL adapters. Canonical automatic-report
Markdown and public JSON are exact `BYTEA` artifacts; relational/`JSONB` values are
bounded query projections and relationship metadata, not replacement authority.

```mermaid
flowchart LR
    SERVICES["Existing application services"] --> UOW["PersistenceUnitOfWork"]
    UOW --> PORTS["Repository ports"]
    PORTS --> PGADAPTERS["PostgreSQL adapters"]
    PGADAPTERS --> PG["PostgreSQL gmi schema"]

    LEGACYREPORTS["AutomaticReportHistoryStorage<br/>read-only migration source"] --> IMPORTER["Migration import service"]
    LEGACYPROJECTS["LocalJsonStorage<br/>read-only migration source"] --> IMPORTER
    IMPORTER --> UOW
```

The existing filesystem adapters remain current runtime. This diagram is selected
revised-v1.0 planning only: G16B through G16D connect no diagram node or edge to
the current application. The current local 30-operation/30-health-capability
architecture remains complete and unchanged.

### Implemented PostgreSQL foundation — not application persistence composition

[Phase 6G-G16B](phase_6g_g16b_postgresql_workspace_sqlalchemy_session_and_alembic_empty_schema_foundation.md)
implements the first bounded foundation under G16A: dependency constraints,
optional typed secret configuration, a synchronous Engine factory with bounded
pool defaults, a synchronous Session factory, shared `gmi` `MetaData` and
`DeclarativeBase`, one Alembic environment, the `g16b0001` empty-schema revision,
and a task-owned real-PostgreSQL verifier. The migration owns only the `gmi`
schema; `public.gmi_alembic_version` remains Alembic control metadata.

G16B implements no `PersistenceUnitOfWork`, repository port or adapter, mapped
business table, RLS policy, authentication behavior, filesystem importer,
application composition, persistence cutover, or dual-write path. Current
Automatic Report History and Project Records remain filesystem-backed, Manual
Intake remains browser-local, and application startup neither requires PostgreSQL
nor runs Alembic.

[Phase 6G-G16C](phase_6g_g16c_account_external_identity_invitation_and_application_session_relational_foundation.md)
implements the second bounded foundation under G16A: four adapter-private
SQLAlchemy mappings and the linear `g16c0002` migration for `gmi.users`,
`gmi.external_identities`, `gmi.invitations`, and
`gmi.application_sessions`. Named checks, unique constraints, restrictive foreign
keys, and indexes enforce the selected relational boundary. UUIDs and business
timestamps remain application supplied; invitation and session tokens are stored
only as 32-byte opaque hashes; safe client metadata is a bounded JSON object. The
real PostgreSQL verifier proves the two-revision lifecycle, exact live schema,
mapping parity, row round-trip, rejection matrix, transaction rollback, and final
cleanup.

G16C implements no repository, `PersistenceUnitOfWork`, RLS policy, database role
or grant, authentication or OIDC flow, FastAPI composition, Project Records or
automatic-report PostgreSQL persistence, filesystem migration, or persistence
cutover.

[Phase 6G-G16D](phase_6g_g16d_account_persistence_repository_ports_postgresql_adapters_and_explicit_unit_of_work_foundation.md)
implements the third bounded foundation under G16A. Four frozen internal
persistence records project the adapter-private account rows with UTC-normalized
timestamps, defensively copied metadata, and secret-safe representations. Four
provider-neutral repository protocols are implemented by four synchronous
PostgreSQL adapters. Bounded identity/session lists have explicit limits and
deterministic ordering; owner-scoped mutations include their user predicate and
lock the exact row; issuer/subject, invitation-hash, and session-hash resolution
remain explicitly pre-auth lookups that establish no authentication or
authorization result.

One `PostgresqlPersistenceUnitOfWork` lazily creates exactly one caller-owned
Session on entry and shares it across all four repositories. Repositories may
flush but never commit, roll back, create an Engine or Session, read
configuration, or run migrations. The use-case boundary explicitly selects one
commit or rollback; uncommitted and exceptional exits roll back; all exits close
and clear the Session. SQLAlchemy/PostgreSQL failures map through one bounded
persistence-error family without SQL, parameter, constraint, or record values.
The canonical real-PostgreSQL verifier retains every G16C schema/migration gate
and adds repository create/read, transition/idempotency, unit-of-work, and safe-
error acceptance.

G16D still implements no RLS policy, role or grant, transaction-local user
context, authentication or OIDC flow, FastAPI composition, Automatic Report
History or Project Records PostgreSQL repository, filesystem migration, or
persistence cutover. RLS remains selected and mandatory under G16A before hosted
application composition. The current application remains database-free at
startup and filesystem-backed at runtime.

### Selected transaction-scoped ownership, role/grant, pre-auth, and RLS architecture — not implemented

[Phase 6G-G16E](phase_6g_g16e_transaction_scoped_ownership_context_database_role_grant_pre_auth_resolution_and_row_level_security_architecture_freeze.md)
is the subordinate planning authority for the future database-security boundary.
It selects separate authenticated, pre-auth, operator, migration, and backup/
restore access classes; stable `NOLOGIN` capability roles; transaction-local
`app.current_user_id`; three bounded pre-auth projection functions; and command-
specific grants plus forced RLS on the four G16C tables. It implements none of
those controls.

```mermaid
flowchart LR
    BFF["Authenticated BFF request"] --> AUTHPOOL["Authenticated pool / UoW"]
    AUTHPOOL --> OWNERCTX["Transaction-local owner context"]
    OWNERCTX --> OWNERPRED["Explicit owner predicate"]
    OWNERPRED --> AUTHRLS["RLS-protected rows"]

    PREAUTH["Pre-auth request"] --> PREPOOL["Separate pre-auth pool"]
    PREPOOL --> PREFN["EXECUTE-only projection function"]
    PREFN --> PREOWNER["NOLOGIN function owner"]
    PREOWNER --> PRERLS["RLS-protected lookup"]
    PRERLS --> VALIDATE["Application validation"]
    VALIDATE --> AUTHPOOL

    OPERATOR["Authenticated operator-admin"] --> OPPOOL["Separate operator pool"]
    OPPOOL --> OPFN["Purpose-specific function"]
    OPFN --> AUDIT["Safe audit event"]

    DEPLOY["Deployment migration LOGIN"] -->|"SET LOCAL ROLE"| SCHEMAOWNER["gmi_schema_owner"]
    SCHEMAOWNER --> ALEMBIC["Alembic"]
    SCHEMAOWNER -. "future SET LOCAL ROLE" .-> PREOWNER
    SCHEMAOWNER -. "future SET LOCAL ROLE" .-> OPOWNER["NOLOGIN operator function owner"]
    BACKUP["Managed control plane"] --> RESTORE["Backup / restore / PITR"]
```

The pre-auth projection is lookup data only; the application establishes an
authenticated owner-scoped UoW only after independent protocol, lifecycle, and
authorization checks establish one trusted internal user UUID. Operator and
backup authority never reuse request credentials. No current application node or
edge changes: the local filesystem runtime, exactly 30 FastAPI method/path
operations, and exactly 30 health capabilities remain unchanged.

### Implemented G16F security-session foundation — not application composition

[Phase 6G-G16F](phase_6g_g16f_database_capability_roles_transaction_local_owner_context_and_uow_session_family_foundation.md)
implements the first bounded code foundation under the G16E plan. A credential-
free immutable manifest names the six selected `NOLOGIN` capability roles and the
four environment-login membership classes. The manifest does not create a role,
grant, credential, URL, Engine, Session, migration, policy, or function. Stable
roles and generated login principals are provisioned only inside the exclusive
task-owned PostgreSQL verification cluster, then removed before database cleanup.

The implemented authenticated path is deliberately uncomposed:

```mermaid
flowchart LR
    AUTHENGINE["Caller-owned authenticated Engine"] --> AUTHFACTORY["AuthenticatedPostgresqlSessionFactory"]
    AUTHFACTORY --> AUTHUOW["PostgresqlAuthenticatedPersistenceUnitOfWork(owner UUID)"]
    AUTHUOW --> OWNERSET["Transaction-local app.current_user_id"]
    OWNERSET --> AUTHFACADES["Restricted authenticated facades"]
    AUTHFACADES --> G16DADAPTERS["Existing G16D PostgreSQL adapters"]
```

The authenticated UoW validates its Session-family wrapper and owner UUID before
creating a Session, begins one explicit transaction, establishes the owner
context before exposing repositories, and shares that Session across the three
owner-bound facades. The restricted surface allows only owner-scoped user,
external-identity, and application-session operations. Invitation, pre-auth
lookup, create, arbitrary SQL, and administrative methods are absent. Facades
also reject owner-argument mismatches before reaching their broad G16D adapters.

The other two typed paths stop at future seams:

```mermaid
flowchart LR
    PREENGINE["Caller-owned pre-auth Engine"] --> PREFACTORY["PreAuthPostgresqlSessionFactory"]
    PREFACTORY -. "future; unimplemented" .-> PREUOW["Function-only pre-auth UoW / adapter"]

    OPENGINE["Caller-owned operator Engine"] --> OPFACTORY["OperatorPostgresqlSessionFactory"]
    OPFACTORY -. "future; unimplemented" .-> OPUOW["Purpose-specific operator UoW / functions"]
```

The factory bundle requires three distinct Engine identities and opens no
connection during construction. The pre-auth contracts expose only three bounded
immutable projection types and three named resolver operations; they expose no
repository, table, ORM, Session, or arbitrary-SQL surface. No concrete pre-auth
adapter or database function exists. The operator wrapper likewise has no
purpose-specific implementation yet.

G16F creates no deployed role, application grant, RLS policy, database function,
migration, authentication flow, or FastAPI composition. No current FastAPI node
connects to these foundations. Automatic Report History and Project Records
remain filesystem-backed, Manual Intake remains browser-local, and the current
30-operation/30-health-capability runtime continues to start without PostgreSQL.

### Implemented G16F.1 migration/function-owner feasibility correction — not RLS or functions

[Phase 6G-G16F.1](phase_6g_g16f_1_migration_executor_function_owner_role_transition_and_schema_privilege_feasibility_correction.md)
preserves G16F as Closed and corrects only the downstream migration-authority
graph. The production manifest now adds two stable capability-role memberships:

```text
environment migration LOGIN
→ SET TRUE / INHERIT FALSE / ADMIN FALSE → gmi_schema_owner
→ SET TRUE / INHERIT FALSE / ADMIN FALSE → gmi_preauth_function_owner
→ SET TRUE / INHERIT FALSE / ADMIN FALSE → gmi_operator_function_owner

authenticated / pre-auth / operator request roles
→ no direct or indirect owner-role transition
```

The environment migration login still has only one direct owner membership.
Deployment/IaC must grant database `CREATE` without grant option to
`gmi_schema_owner`; a future database-local migration, acting as the schema
owner, may grant exact `USAGE, CREATE` on `gmi` without grant option to the two
function owners. A future migration creates each function while its dedicated
owner role is current instead of creating it as the table owner or relying on an
invalid later owner transfer.

G16F.1 is role/migration feasibility infrastructure only. Its real-PostgreSQL
verifier uses private scratch schemas and rolled-back harmless synthetic
functions to prove schema ownership, function ownership, `PUBLIC EXECUTE`
removal, request-role non-escalation, and cleanup. It adds no Alembic revision,
production role/grant execution, RLS, policy, production function,
authentication, or FastAPI database composition.

### Implemented G16G account RLS and pre-auth projection boundary — not authentication or composition

[Phase 6G-G16G](phase_6g_g16g_four_table_row_level_security_pre_auth_projection_functions_and_cross_user_security_acceptance.md)
implements G16E runtime slice 2 as one immutable `g16g0003` revision after
`g16c0002`. The graph now has root `g16b0001`, head `g16g0003`, three linear
revisions, and the same four account tables. The migration aligns `gmi` and the
four tables to `gmi_schema_owner`, keeps the migration LOGIN as owner of
`public.gmi_alembic_version`, grants that schema owner only the exact version-row
DML needed by Alembic, removes ambient privileges, and installs the exact schema,
table, column, policy, and function grant matrices. All four tables have ENABLE
and FORCE ROW LEVEL SECURITY; nine permissive policies cover authenticated own-
row select/update and pre-auth function-owner select.

The implemented authenticated security path is defense in depth:

```mermaid
flowchart LR
    AUTHREQ["Authenticated request foundation"] --> AUTHENGINE["Authenticated Engine / pool"]
    AUTHENGINE --> AUTHUOW["Authenticated UoW"]
    AUTHUOW --> OWNERUUID["Transaction-local owner UUID"]
    OWNERUUID --> APPPRED["Explicit application owner predicate"]
    APPPRED --> RLS["RLS policy"]
    RLS --> OWNROWS["Own rows only"]
```

Application owner predicates remain mandatory. The authenticated runtime can set
a custom GUC, so RLS is not an arbitrary-SQL sandbox; the restricted facade and
query predicate remain the primary application boundary while RLS independently
limits accidental cross-user table access. No request role owns a table or has
`BYPASSRLS`.

The implemented pre-auth path is lookup-only:

```mermaid
flowchart LR
    PREREQ["Pre-auth request foundation"] --> PREENGINE["Pre-auth Engine / pool"]
    PREENGINE --> PREUOW["Read-only pre-auth UoW"]
    PREUOW --> EXACTFN["Exact projection function"]
    EXACTFN --> FNOWNER["Dedicated NOLOGIN function owner"]
    FNOWNER --> COLRLS["Exact column grants + RLS"]
    COLRLS --> PROJECTION["Bounded projection only"]
```

At the historical `g16g0003` checkpoint, three fully qualified SQL functions
resolve external identity, invitation, and application-session rows without
returning supplied/stored hashes or other credentials.
`PostgresqlPreAuthResolver` validates inputs and exact result shape;
`PostgresqlPreAuthPersistenceUnitOfWork` begins one read-only transaction and
always rolls it back. Pre-auth lookup is not authentication: disabled, deleted,
expired, consumed, and revoked lookup states remain data for a future application
decision. Authentication/BFF composition, invitation consumption, session
issuance, cookies/CSRF, operator functions, report/project PostgreSQL persistence,
and deployment remain future, separately approved work. Current FastAPI still
constructs no PostgreSQL object and the 30-operation/30-capability filesystem
runtime is unchanged.

### Implemented G16I dormant invitation removal — historical checkpoint

[Phase 6G-G16I](phase_6g_g16i_dormant_invitation_table_persistence_and_pre_auth_surface_removal.md)
advanced the linear graph to the `g16i0004` checkpoint: four revisions, three
business tables, eight policies, and two pre-auth functions. Current metadata and Python
have no invitation table, mapping, record, port, repository/UoW property,
projection, resolver method, policy, grant, function, or export. Users, external
identities, and application sessions retain the G16G owner-context, role, grant,
ENABLE/FORCE RLS, function-hardening, and isolation model.

The upgrade locks the historical invitation table in ACCESS EXCLUSIVE mode,
temporarily removes FORCE RLS under the table owner solely to inspect emptiness,
and restores FORCE before destructive DDL. Any row aborts the transaction. The
function is removed first, followed by explicit grants, the exact policy, and the
table; all drops use `RESTRICT` and none use `CASCADE` or `IF EXISTS`. A downgrade
to immutable `g16g0003` reconstructs its exact invitation schema, constraints,
indexes, grants, RLS policy, and hardened function. This historical compatibility
does not restore the product decision at current head.

### Selected G16H public verified-email authentication architecture — future and unimplemented

[Phase 6G-G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
selects Auth0 Customer Identity Cloud as the managed OIDC provider and replaces
the earlier invite-only planning direction with public verified-email self-
registration into private owner-isolated workspaces. This is planning authority,
not current runtime. No Auth0 tenant/application, Resend account/domain,
authentication route, Cookie, CSRF service, database mutation function, or React
account surface exists.

The future ordinary flow is exact and contains no invitation step:

```text
Create account
→ FastAPI BFF creates one PostgreSQL-backed OIDC authorization attempt
→ Auth0 Universal Login collects email/password
→ Auth0 verifies email before signup completes
→ Authorization Code + PKCE callback
→ validate state, nonce, signature, issuer, audience, time and email_verified
→ pre-auth issuer+subject lookup
→ future auth-mutation transaction activates the first account when absent
→ issue one opaque application session
→ set __Host-gmi_session and require session-bound CSRF
→ authenticated UoW sets transaction-local owner UUID and retains predicates/RLS
```

Issuer+subject is the external-identity key, the internal user UUID is the GMI
owner key, normalized verified email is collision/contact data only, and
`users.role` is the sole application-role authority. Duplicate normalized email
under a different issuer+subject fails closed; GMI never links or merges by
email. The future session token is
`s1.<key_id>.<base64url(32 random bytes)>`; PostgreSQL receives only the exact
32-byte domain-separated HMAC digest. React receives no OIDC or session token.

```mermaid
flowchart TD
    BROWSER["Browser<br/>future hosted"] --> REACT["React account UX<br/>future / unimplemented"]
    REACT --> BFF["FastAPI BFF auth composition<br/>future / unimplemented"]
    BFF --> AUTH0["Auth0 Customer Identity Cloud<br/>selected / unconfigured"]
    BFF --> PREAUTH["G16G pre-auth pool/functions<br/>implemented lookup; future composition"]
    BFF --> AUTHMUT["G16O auth activation/sign-in pool/functions<br/>implemented / uncomposed"]
    BFF --> AUTHUOW["Authenticated pool/UoW<br/>implemented foundation; future composition"]
    SECRET["Secret manager<br/>future / vendor unselected"] --> BFF
    SECRET --> AUTH0
    SECRET --> DBCREDS["Database-role credentials<br/>future deployment"]

    CREATE["Create account"] --> HOSTED["Auth0 email/password + verification"]
    HOSTED --> CALLBACK["OIDC code + PKCE callback"]
    CALLBACK --> IDLOOKUP["Pre-auth issuer+subject lookup"]
    IDLOOKUP --> ACTIVATE["G16M atomic verified activation<br/>implemented / uncomposed"]
    IDLOOKUP --> SIGNIN["G16O existing-binding sign-in + repeat session<br/>hard cap / no eviction / uncomposed"]
    ACTIVATE --> SESSION["Future opaque session + Cookie/CSRF"]
    SIGNIN --> SESSION
    SESSION --> AUTHUOW

    INV["Invitation surface<br/>G16I removed from current head<br/>historical downgrade only"] -. "not connected" .-> CREATE
```

The transaction Cookie contains one opaque handle; state, nonce and PKCE verifier
remain server-owned, and the verifier is AEAD-sealed. The application Cookie is
`Secure`, `HttpOnly`, host-only, `Path=/`, and `SameSite=Lax`. State-changing
requests require a memory-only session-bound `X-GMI-CSRF` token plus exact Origin,
Referer fallback, Fetch Metadata, and content-type checks. SameSite alone is not
the CSRF control.

G16K authentication persistence uses separate `gmi_auth_runtime` and
`gmi_auth_function_owner` NOLOGIN/NOBYPASSRLS roles, a separate Engine/pool and
function-only UoW, but future BFF composition has no edge to them. G16I removed
the invitation table/function at its checkpoint; they exist only when deliberately
downgrading to historical `g16g0003`. Future
BFF/React has no invitation endpoint or experience, and no retain/remove decision
remains open.

The current FastAPI graph has **no edge** to Auth0, the pre-auth pool, future auth
mutation, application-session lookup, Cookie/CSRF, or authenticated PostgreSQL
UoW. All nodes above that are marked future remain unimplemented and require
separately approved runtime slices.

### Implemented G16M and G16O AuthDB-2 foundations — uncomposed

[Phase 6G-G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
rejects a single broad G16H database implementation and freezes four sequential
runtime candidates without assigning final phase numbers:

```mermaid
flowchart LR
    H["G16H authentication architecture<br/>Closed planning"] --> J["G16J AuthDB decomposition<br/>Closed planning"]
    J --> A1["G16K AuthDB-1 attempt and minimal audit foundation<br/>implemented / uncomposed"]
    A1 --> L["G16L AuthDB-2 split and first contract<br/>Closed planning / no runtime"]
    L --> A2A["G16M AuthDB-2A verified first activation + first session<br/>implemented / uncomposed"]
    A2A --> N["G16N AuthDB-2B split and first contract<br/>Closed planning / no runtime"]
    N --> A2BH["G16O g16n0007 existing binding + repeat issuance<br/>implemented / uncomposed / hard cap / no eviction"]
    A2BH --> P["G16P stable-LRS eviction contract<br/>Closed planning"]
    P --> Q["G16Q g16p0008 stable-LRS eviction<br/>implemented / uncomposed"]
    Q --> R["G16R AuthDB-3 split + future g16r0009 3A contract<br/>Closed planning / no runtime"]
    R --> R1["G16R.1 exact audit provider-alias correction<br/>Closed docs-only correction / no runtime"]
    R1 --> S["G16S g16r0009 AuthDB-3A touch/revoke<br/>implemented / uncomposed"]
    S --> T["G16T g16t0010 AuthDB-3B rotation contract<br/>Closed planning"]
    T --> U["G16U g16t0010 same-row rotation<br/>implemented / uncomposed"]
    U --> V["G16V g16v0011 own-session contract<br/>Closed planning"]
    V --> W["G16W g16v0011 safe inventory + revoke one/all<br/>implemented / uncomposed"]
    W --> A4["AuthDB-4 provider events, account lifecycle,<br/>and operator controls<br/>unapproved / unimplemented"]
    A4 --> SVC["Provider-neutral auth services<br/>future / unimplemented"]
    SVC --> ADAPTER["Auth0 adapter<br/>future / unimplemented"]
    ADAPTER --> COMPOSE["FastAPI BFF composition<br/>future / unimplemented"]
```

G16K implements the `g16j0005` contract over `g16i0004`: exactly two new
tables (`gmi.oidc_authorization_attempts` and `gmi.security_audit_events`), four
auth functions including bounded cleanup, two new NOLOGIN capability roles, one
separate auth Engine/Session family, one function-only auth UoW, six new RLS
policies, exact grants, empty-only downgrade, and mandatory real-PostgreSQL
acceptance. The resulting contracted inventory is five business tables, fourteen
policies, six production functions, eight stable capability roles, five
environment login classes, three stable capability-role membership edges, and
five environment-login membership edges. These objects are implemented as a
backend/database-security foundation but remain disconnected from FastAPI.

The implemented AuthDB-1 foundation excludes Auth0 networking, routes,
Cookie/CSRF, account activation,
user/identity/session creation, session lifecycle, provider receipts, account
deletion, tombstones, registration controls, rate-limit or email-attempt tables,
operator controls, report/project persistence, and deployment. The current
invitation-free historical `g16i0004` checkpoint remains immutable; the current
head is `g16n0007`. Filesystem stores, FastAPI 30/30 inventory, and the current
application graph remain unchanged.

[Phase 6G-G16L](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later selects a two-sub-slice AuthDB-2 decomposition and freezes only the first
future child, `g16l0006`: absent-binding verified self-registration, one user,
one identity, one first session, attempt completion, and bounded audit. Existing-
binding sign-in, repeat issuance, the ten-session maximum, and eviction remain a
descriptive second sub-slice. G16M later implements exactly this first sub-slice
at `g16l0006`: one registration-control singleton, verified absent-binding
activation, one user, one identity, one first session, completion/replay linkage,
bounded audit, eleven additional FORCE-RLS policies, and one function-only
activation gateway. The current-head inventory is six revisions, six tables, 65
columns, 30 indexes, 25 policies, and seven functions. It remains disconnected
from the current FastAPI graph.

[Phase 6G-G16N](phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later selects a second two-sub-slice decomposition. It freezes future linear
child `g16n0007` for existing-binding sign-in, repeat application-session
issuance, and a hard maximum of ten active sessions with no eviction. A later
eviction-capable sub-slice remains descriptive, unapproved, unimplemented, and
without a revision or final phase number. G16N is planning only: current head
was `g16l0006` at its decision point. [Phase 6G-G16O](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements only that hard-cap first sub-slice at `g16n0007`: seven
revisions, six tables, 69 columns, 31 indexes, 25 policies, eight functions, 24
ACL groups, and six auth EXECUTEs. The foundation remains disconnected from the
current application graph.
[Phase 6G-G16P](phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later selects exact in-place evolution of the same sign-in signature and freezes
future linear child `g16p0008`: a stable count-ten victim, two-column revocation,
one `session_evicted` audit row, neutral terminal-event ownership, historical
v1/new-v2 replay compatibility, zero policy delta, and one ACL-group delta.
G16P is planning only. Current head remains `g16n0007`; eviction runtime,
AuthDB-3/4, provider-neutral services, Auth0 integration, BFF composition, and
React account UX remain future and unimplemented.
[Phase 6G-G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements the exact G16P contract at current head `g16p0008`, with
eight revisions, six tables, 69 columns, 31 indexes, 25 policies, eight
functions, 25 auth-function-owner ACL groups, and six auth-runtime EXECUTEs.
[Phase 6G-G16R](phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
then closes the AuthDB-3 split and freezes only future `g16r0009` 3A
planning. [G16R.1](phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime_readiness_alignment.md)
later corrects only the two future audit rows to exact
`provider_alias = 'auth0'`; the non-null column/mapping, provider constraint,
five-constraint rebuild set, and inventory remain unchanged. G16S later
implements the corrected 3A contract at `g16r0009` as an uncomposed foundation.
[G16T](phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md)
then closes the exact `g16t0010` in-place same-row rotation contract as planning.
[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
implements that exact function-only contract at `g16t0010` without adding a
FastAPI edge. [G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
then closes the AuthDB-3C contract, and
[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
implements its safe owner-session inventory and two function-only revocation
operations at current head `g16v0011`. AuthDB-4, the current-marker service,
provider-neutral services, Auth0 integration, BFF composition, and React account
UX remain future.
Source-method planning stays a parallel track.

## Delivery layers

### Presentation identity assets

Maintenance.3 establishes `frontend/public/gmi-mark.svg` as the sole canonical
vector owner for the repository-owned source → fact → claim mark. React consumes
that exact SVG as a decorative header image and the browser favicon. The
WebExtension cannot use the SVG in Chromium manifest icon fields, so four verified
16/32/48/128-pixel PNG derivatives live under `webextension/icons/`; the existing
Vite build copies only those exact files into both production and offline-
acceptance packages and both manifests reference the same icon map.

These are presentation delivery assets, not application state. The visible
`Game Market Intelligence Agent` text remains the accessible product-name
authority, while `GMI` is the approved short form. The decorative mark creates no
focus target or accessible-name duplicate and adds no motion. Asset loading and
packaging do not change the modular-monolith service seams, React request/state/
selection/report ownership, WebExtension capture protocol, runtime operations,
schemas, sources, providers, persistence, or history.

### CLI and repository-owned examples

The CLI reuses the current-analysis boundaries through `examples list`,
`examples run <id>`, `sample`, `custom`, and `custom-preview`. Its independent
`research-report list/run` commands expose only the checked-in G1 registry and
write one staged current-response Markdown/JSON pair. Completed `custom` runs may
be saved only with explicit opt-in flags and an explicit storage root. CLI project
operations are list/show/delete only; G1 report output is not project or history
persistence.

Checked-in Hades and Trails examples plus the repository-owned, format-only
starter templates under `backend/data/templates/` remain shared-service inputs
rather than UI-owned assets. Saved metadata is not accepted evidence or analysis input,
and CLI saved-record load/rerun remains unavailable.

### Local FastAPI delivery wrapper

The default wrapper exposes the sixteen automatic-report operations fixed by
[G17AK](phase_6g_g17ak_v1_report_only_cutover.md#3-fixed-startup-surfaces).
The explicit local-only legacy factory retains this complete historical
thirty-operation inventory; fourteen entries below are absent from the default
factory, its module-level app, and its programmatic OpenAPI:

```text
GET /api/health
GET /api/examples
POST /api/examples/{example_id}/run
POST /api/custom/preview
POST /api/custom/run
POST /api/source-candidates/steam-news/fetch
POST /api/game-identities/resolve
POST /api/game-identities/wikidata/resolve
POST /api/game-identities/matches/resolve
POST /api/projects
GET /api/projects
GET /api/projects/{project_id}
GET /api/projects/{project_id}/runs/{run_id}/decision-context
DELETE /api/projects/{project_id}
GET /api/research-report-examples
POST /api/research-report-examples/{example_id}/run
POST /api/research-reports/igdb-game-profile
POST /api/research-reports/wikidata-game-profile
POST /api/research-reports/igdb-wikidata-game-profile
POST /api/research-reports/igdb-steam-store-profile
POST /api/research-reports/igdb-steam-store-profile/user-page
POST /api/research-reports/igdb-steam-store-player-feedback
POST /api/research-reports/igdb-steam-store-player-feedback/user-page
GET /api/research-reports/history
GET /api/research-reports/history/{report_id}
DELETE /api/research-reports/history/{report_id}
POST /api/research-reports/history/{report_id}/regeneration-intents
POST /api/research-reports/regeneration-intents/run
POST /api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page
POST /api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page
```

It reuses the example registry, custom preview/ingestion helpers, shared
analysis service, the current IGDB/Wikidata identity services,
`GameIdentityMatchService`, `ProjectPersistenceService`, and the
shared G1 automatic-report core. The fixed safe envelope separates `data`,
`warnings`, and `errors`. G2's catalogue reads only registry display metadata; its
bodyless explicit run validates JSON/report/Markdown equality and a 1 MiB
projected success envelope before publication. G4's strict three-field body binds
one volatile selected ID/title/revision, reacquires and projects one exact-ID IGDB
profile, cleans up the token, deterministically projects its structured fields,
and only then invokes the summary/storyline-only OpenAI extractor and flat primary
selector. G9B's strict five-field body binds that selection to a reviewed Steam
AppID/expected title and monotonic composite revision. Its service preflights the
provider, completes the IGDB lifecycle and cleanup, performs one bounded fixed
Steam Store GET, validates exact title parity, then invokes the same report core
once with two ordered Source Records, an 18-draft cap, and one required Steam fact.
G9B.2 appends one strict JSON user-page operation with `begin`, `submit`, and
`cancel` stages. The direct outer service alone creates a five-minute eligibility
grant after the exact no-follow same-AppID age-check redirect; begin consumes it
into a ten-minute single-use pairing, and submit sends one validated inert capsule
through the existing Python Steam parser before exact-ID IGDB reacquisition and one
unchanged core invocation. G10B's direct service owns the separate four-request
review acquisition and 32-draft trust boundary. Its browser service consumes only a
player-feedback pairing, reuses the same accepted Store capsule parser, then invokes
that G10B coordinator; pairings cannot cross the G9B.2/G10B capability boundary.
All seven selected-game report operations keep their existing provider/model
`store=False` boundary. After final public projection and worst-case envelope
validation, eligible successes may separately publish through G12.2's independent
optional report-history service; no report operation writes Project Records.
The Steam News source operation accepts only 1–5 unique AppIDs and owns one fixed keyless
`ISteamNews/GetNewsForApp/v2/` request per AppID with `count=5` and
`maxlength=1200`, redirects/retries/auth/pagination disabled, bounded
concurrency/time/response bytes, and unchanged MIME, UTF-8, JSON, URL, and field
validation. A1.2 separates the internal safe receive ceiling of 2,048 Unicode
scalars / 8,192 UTF-8 bytes from the public 1,200-scalar / 4,800-byte excerpt
projection. Matching excerpts are fully safety-validated before deterministic
exact-prefix projection. Valid foreign-AppID items are discarded before their
other fields are read, while matching candidates retain original response
ordinals. One count-only `source_partial` warning reports omission/projection;
all-mismatch and invalid matching responses remain fail-closed. The operation
discards raw bodies and unapproved upstream fields, returns process-memory-only
Source Candidates, and sets `Cache-Control: no-store`.

The IGDB identity operation is independently configured through backend-only
`GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET`. One provider-neutral service
owns Model D: acquire one token, validate it immediately, perform one fixed IGDB
`games` query through the sole `IgdbIdentityAdapter`, successfully revoke and
discard the token, then atomically publish at most five strictly projected
candidates. Transport uses fixed endpoints, no redirects, cookies, retries,
pagination, or ambient proxy credentials, plus bounded time and response bytes.
The adapter allowlist includes the corrected `release_dates.status.name` field.
A one-active-lookup process guard and authentication-uncertainty latch fail
closed. Responses are no-store; candidates, confirmations, tokens, and raw
responses are never persisted.

G7.1 adds one bounded public provenance correction without changing that transport,
query, field list, request count, lifecycle, or ordering. `IdentityProvenance`
retains the provider-wide `information_url` and adds `entity_url: string | null`.
The adapter derives a non-null value only from an already-returned provider slug
matching `[a-z0-9]+(?:-[a-z0-9]+)*`, using the exact canonical
`https://www.igdb.com/games/<slug>` shape. Missing or safely non-linkable slugs
publish `null` while retaining the candidate; malformed or unsafe provider text
still fails closed under the existing projection boundary.

The E5 Wikidata operation is credential-free and never runs as a backend
fallback. It owns one independent guard and exactly one fixed `wbsearchentities`
request per explicit resolve (`limit=5`) under its existing deadline. It projects
at most five lightweight CC0-attributed candidates from direct search labels and
optional descriptions; there is no `wbgetentities`, related-label stage, claims
inference, retry, or pagination. Raw responses and candidates remain volatile;
QID/provider metadata never enters handoff, evidence, analysis, reports, exports,
or persistence. E3's richer fake-only contract is historical and superseded for
initial discovery; the current contract is
[documented separately](provider_neutral_progressive_identity_search_contract.md).

G11A adds one separate aggregate identity operation without changing either
provider operation. `GameIdentityMatchService` reuses the already resolved current
IGDB and Wikidata services, starts one task for each at most once, owns a fixed
21-second aggregate deadline and one-active guard, and cancels/awaits both tasks on
outer cancellation. Strict Python projects at most ten volatile provider records,
classifies a small deterministic Wikidata description allowlist, applies exact-QID
then unique exact-title/alias matching, preserves every original record exactly
once, and publishes explicit relation and capability truth. The service has no
transport, credential, report, agent/LLM, persistence, or browser-state ownership.
G14.1A's aggregate-only Wikidata match enrichment adds one separately bounded
`wbgetentities` request after discovery. Its response projection permits only
`entities`, `success`, and the official Action API top-level `warnings`
metadata member. The projection ignores the complete `warnings` value and never
publishes, logs, or retains it. `entities` remains required as an exact mapping,
and every returned entity key must remain inside the bounded requested-QID set;
every other top-level member still fails closed.
G14.1A.6.4.12 keeps that envelope and request fixed while recognizing Wikidata's
`mul` default-label fallback in the two existing labels-only projection paths.
Actual `mul` is lawful only when the serialized term includes a valid
`for-language` exactly matching its normalized containing map key; requested-
language then English selection precedence remains fixed. Missing/mismatched
binding and arbitrary-language fallback fail closed. Descriptions and aliases do
not gain `mul` behavior, and no fallback metadata crosses the public boundary.
G14.1A.6.4.13 keeps the request and schema fixed while correcting the existing
IGDB relation projection: ranked P5794 statements retain their bounded slug main
value privately, and only exact P9043 numeric qualifiers populate public
`igdb_game_ids`. P9043 snaks are closed-shape, positive-decimal, receive-bounded,
stable-deduplicated, and projected-cap validated; malformed values fail at the
existing IGDB-identifier stage, while other qualifiers and references remain
uninterpreted. A unique reverse IGDB-ID edge may now override only the paired
IGDB member's `parent_game` presence veto. `version_title`, `version_parent`,
title/year-only parent context, identifier ambiguity, non-game conflict, and all
other distinct-work protections remain unchanged; the parent relation remains
published as a note or edge to the related third record.
G14.1A.6.4.15 keeps the exact IGDB request, source schema, and report ownership
fixed while giving only exact-profile `summary` and `storyline` a private
paragraph-aware text normalizer. CRLF and lone CR canonicalize to LF and internal
LF is preserved; NUL, Tab, other C0 controls, DEL, surrogates, invalid or empty
text, and the existing receive bounds remain atomic projection failures. The
existing 2,000-scalar projection cap and typed truncation event remain fixed.
The shared strict text normalizer and all ordinary IGDB text fields are
unchanged.

## Phase 6G-G17G implemented rotation foundation

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) now
implements the G17F graph through the replacement-intent node only. The exact
existing token codec is identity-checked through the guard, the unchanged
private proof and advisory-lock helpers build one fresh credential transition,
and the unchanged function-only auth UoW rotates one existing row. The guard's
same execution supplies the old digest and observation and owns replacement-
`c1` issuance; no proof or digest becomes public. Generic database unavailable
retains without a second resolution, while commit ambiguity or post-commit close
failure requires reauthentication. The BFF edge remains absent: the 30/30 local
application imports or constructs none of the new service and transports no
authentication Cookie or `c1`.
Maintenance.10C keeps those transport and aggregation boundaries fixed while making
their public terminal semantics precise. Token-stage timeout, no-trusted-response
transport failure, and invalid bounded response retain separate existing categories
and the existing uncertainty latch; fixed service-owned no-retry/restart guidance is
projected through the aggregate under canonical `IGDB` labeling. An aggregate with
zero matches emits `identity_no_matches` only when at least one provider truthfully
completed or returned empty, never when every provider failed, canceled, or was
unavailable. The module app continues to call `load_settings(env_file=None)`;
loading `backend/.env` is an explicit Uvicorn `--env-file .env` startup choice.

Phase 6D-D1.4 makes the adapter the authoritative owner of the current public
taxonomy projection and fixed taxonomy ambiguity notes. `Main Game`, generic
`Game`, missing/null/unrecognized/unsupported provider types, and `Main Game`
with version or parent context now publish as `unknown`; no current IGDB input
produces `main/base game`. A private typed projection carries only the frozen
provider-native entity rank through sorting and discards it before response
publication. It is neither a public taxonomy field nor a displayed score.
Recognized non-base classes remain unchanged. D1.4 historically retained the
then-current status rank; D1.7 later removes that separate status-derived signal
under the released-status contract without rewriting D1.4 evidence.

E5 React does not rerank either provider's response. Advanced IGDB hints are
included only in the explicit IGDB request; the existing backend adapter remains
the sole owner of IGDB projection and ordering. Wikidata candidates preserve valid
upstream search order after first-QID deduplication. No taxonomy, status, relation,
or ambiguity value is inferred across providers, and completion order never
becomes a quality or selection signal.

G3 adds one frontend presentation helper over the already validated
`GameIdentityCandidate`. It converts only `release_context.first_release_date`
from Unix seconds to a fail-closed UTC year, copies the existing ordered title,
match-reason, and ambiguity-note arrays, and reads existing version/parent names.
The IGDB card keeps the year and relation summary visible and places the ordered
lists in a uniquely named native disclosure. This helper has no edge to fetch,
API parsing, ranking, confirmation, URL/history, storage, handoff, evidence, or
persistence; `gameIdentity.ts`, `api.ts`, backend models, query, and routes remain
unchanged.

G3's generic link statement remains historical. G7.1 later places one provider-
wide About link for Wikidata and IGDB in stable source-introduction content and
renders candidate navigation separately: exact QID URLs for Wikidata and only the
optional strict `identity_provenance.entity_url` for IGDB. A null IGDB entity URL
renders neutral unavailable text, never a homepage substitute. These anchors are
navigation and provenance context, not accepted evidence or provider validation,
and the application neither follows nor fetches them.

Phase 6D-D1.7 makes status projection an adapter-owned deterministic contract.
The exact case-sensitive `game_status.status` allowlist is `Released`, `Alpha`,
`Beta`, `Early Access`, `Offline`, `Cancelled`, `Rumored`, and `Delisted`;
case-folded values, aliases, and safe unrecognized explicit values do not match.
An internal three-state projection preserves key absence, top-level JSON `null`,
and a valid explicit object. Explicit recognized status wins, safe unrecognized
explicit status remains `unknown`, and malformed explicit status fails the whole
candidate set closed.

Only absent or top-level-null status is eligible for the conservative
released-only fallback. The adapter validates every received release row in
provider order up to the unchanged receive cap of 32 and returns a private
qualification signal alongside only the unchanged first 12 public rows. At least
one row must have exact `status.name == "Full Release"`, a valid positive machine
`date`, and `date` at or before the resolve operation's frozen UTC instant. The
private signal is discarded before publication. A successful fallback adds the
fixed D1.7 inference note exactly once after any taxonomy note; React preserves
that backend note item-for-item and never reproduces the allowlist, date check,
clock comparison, or note generation.

`IdentityResolverService` owns the operation-scoped UTC epoch clock separately
from its monotonic deadline clock. It reads the UTC clock once before token
acquisition and passes the frozen instant explicitly to the adapter for the
whole name or exact-ID operation. The adapter calls no wall clock. Backend and
React rank keys now contain title, hint, D1.4 entity rank, and stable numeric
source-game-ID dimensions only; neither contains status. There is no ranking
expansion or unrelated ordering redesign, and the sole ordering effect is
removal of the forbidden status-derived sort-key component. Public models,
candidate keys, `EntityStatus`, fixed query text and fields, API shape, exactly
twelve operations, Model D cleanup-before-publish, confirmation, no-store,
provider, persistence, evidence, reports, exports, and schema `3c.3` are
unchanged.

Phase 6D-D1.8 later accepted only this bounded synthetic/fake technical contract;
it adds no real-provider architecture or provider-completeness claim. The later
separately approved [Phase 6D-D1.9 v1 real-provider status attempt](igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
remains **Invalid — protocol or evidence integrity breach** and produced no
accepted provider-quality conclusion. Phase 6D-D1.9.3 added a separate
[v2 execution-protocol history and artifact-authority contract](igdb_released_status_fresh_attempt_v2_protocol.md),
and D1.9.4 through D1.9.8 completed its bounded pre-execution authority path.
The separately approved D1.9.9 attempt then occurred; D1.9.10 rejected its self-
reported Hold and closed it as **Invalid — protocol or evidence integrity
breach** with primary trigger `historical_overlap_detected`. D1.9.11 records that
terminal authority only. It adds no runtime node, edge, endpoint, operation,
query, field, schema, provider, storage, persistence, UI behavior, browser path,
or React path; it changes neither the D1.7 architecture nor the shipped exact-ID
POST path, service, adapter, transport, Model D, safe envelope, one-candidate cap,
no-store behavior, guard, latch, or error mapping. No diagnostic architecture or
new provider path is approved. The v2 artifacts and observations are invalid-
attempt-only, diagnostic eligibility is not established, and there is no accepted
real-provider status or completeness conclusion.

Phase 6C-C1.1 hardens only the Twitch app-token validation payload boundary. A
sanitized live-safe diagnostic isolated a required `scopes` key whose value was
JSON `null`; the prior parser required an array. The parser now maps only that
`null` value to an empty internal scope collection. Empty and bounded string
arrays retain their existing validation, while missing scopes, every other
non-array type, non-string items, more than 32 entries, unsafe/out-of-bound
strings, and unknown top-level keys still fail closed. The token parser,
transport, endpoints, methods, headers, form bodies, timeouts, byte caps, Model D
order, cleanup-before-publish, latch, API envelope, and operation count do not
change. C1.1 implementation and regression tests make zero live provider calls
and access no credentials; the diagnostic fact is neither provider-quality
evidence nor a D1 result.

Phase 6C-C1.4 keeps the same adapter, query, public models, and atomic publication
boundary while hardening two nested collections. `release_dates` has a raw receive
cap of 32 and an unchanged public cap of 12; every received row is validated in
provider order before only the first 12 are projected. `game_localizations.name`
is optional only by key absence. Every present `id`, `name`, and `region` remains
strictly validated, empty or malformed rows still fail closed, and the adapter
never skips a candidate or publishes a partial candidate set.

The later completed [Phase 6D-D1 real-data checkpoint](igdb_real_data_product_checkpoint_result.md)
ended in **Valid Fail — quality thresholds failed**: 23/60 operations (38.3%)
ended in atomic-projection safe errors and a separate taxonomy-contract failure
occurred. D1.4 prospectively hardens only that taxonomy publication and local
rerank parity; it does not recalculate D1 or establish post-hardening provider
quality. The route remains fail-closed, and current product evidence does not
justify treating it as the primary game-name-first happy path. A second query,
automatic fallback, provider aggregation, unrelated ranking changes, and wider
runtime remediation remain unapproved.

The five project operations require an explicit backend startup
`GMI_PROJECT_STORAGE_ROOT`; blank or unset produces a safe `persistence_root`
error without revealing a path.

Preview and Custom run retain the C10A/C10A.1 multipart, upload, error, and
success contracts. Project create accepts the existing metadata capture and one
optional complete `decision_continuity_capture`. The service derives stable
project/run IDs from the capture UUID and private snapshot/decision IDs with
separate UUID5 namespaces, projects only shortlisted items and their referenced
normalized evidence from validated schema `3c.3`, and publishes either the
manifest/run pair or manifest/run/snapshot/decision bundle through the same
project-directory staging path. Exact replay succeeds; metadata, mode, snapshot,
or decision differences conflict. List and ordinary show remain display-safe;
the explicit read returns one complete validated historical context with
`Cache-Control: no-store`. No operation returns the root,
`storage_internal_reference`, raw inputs, full exports, or private paths.

### React workspace

The default React shell exposes `Research a game` and `Recent reports` without
URL routing. G17AK retains the former Saved work and Advanced tools shell only
through the explicit local-development legacy entry.
The primary route sends one aggregate Search request, presents provider-neutral
matches with preserved provider records, and lets the user explicitly select one
game. Its always-visible native `Search & metadata language` selector is fixed to
English (`en`, default) and Simplified Chinese (`zh-Hans`); platform, region, and
release/edition remain in `Advanced search hints`. Language edits reuse the existing
zero-request invalidation contract. The interface and generated reports remain
English, Steam review sampling remains independently fixed to English/Simplified-
Chinese pairs, and language is not geography or representativeness. The selected
identity dispatches the existing IGDB-only, Wikidata-only, or
combined profile operation. If it contains an exact IGDB member, a separate zero-
request Steam binding can enable the existing G10B result family without hiding the
compatible profile action or claiming Wikidata in the Steam result. Initial mount
requests backend health only. The primary route never
requests either checked-in catalogue, Custom Analysis records, or the saved Manual Intake
draft.

The first explicit Recent reports entry loads its lazy leaf and issues
`GET /api/research-reports/history`. It consumes the unchanged optional explicit
history root, preserves backend global latest-five order, and keeps settled
list/detail state mounted across lawful navigation. The primary selection and
compatible current report also stay mounted. Back to research restores the
navigation opener; entering history focuses its heading. No Project Records,
example catalogue, Manual Intake draft, or legacy workspace is loaded by the
default shell. Custom Analysis records remains a separate legacy-only metadata
and optional analyst-decision continuity contract.

Only `LegacyWorkbenchApp` exposes the historical Advanced overview with five tools: Game identity diagnostics,
Exact-ID IGDB compatibility, Manual research, Custom analysis, and Examples and
technical demos. Diagnostics is read-only and request-free; exact-ID compatibility is isolated from ordinary selection. The Manual,
Custom, and automatic-report owners remain single mounted instances, so ordinary
destination round trips preserve their lawful state. Custom Analysis records mounts
only after its first explicit Saved work leaf entry and remains mounted thereafter. The
Recent reports leaf follows the same mounted-but-hidden continuity while owning
independent visited, focus, abort, and refresh state. Its strict client validates
exact list/read/delete data plus the backend-owned v2 regeneration eligibility
projection and fails the entire detail closed on any relationship error. The
regeneration module remains inside this nested-lazy owner. Confirmation creates
one intent; direct execution reuses the existing family service, while browser
execution creates a capability-isolated new pairing and retains secrets only in
React refs. The fresh result uses the shared current-response presenter and does
not auto-refresh, read, or open its durable child. The
checked-in analysis catalogue loads once only from the Analysis examples leaf; the
synthetic automatic-report catalogue loads once only from the Automatic report
technical demo leaf. Neither catalogue auto-runs. One strict automatic-report
result owner preserves either a checked-in-demo or selected-game current response,
but each surface presents only its compatible result. No navigation state enters
the URL, history, local storage, session storage, or IndexedDB.
G7.1 historically moved the entered-title fallback into a secondary disclosure and
sent Wikidata confirmation to Manual research. G11D supersedes that ordinary-route
ownership: one aggregate result and explicit provider-neutral selection now own the
profile actions, while explicit Manual research handoff carries only title and a
local scope revision. Generation remains separately explicit. In the default G17AK shell, the manual
handoff capability is absent; the fallback instead suggests another name or the
existing language, platform, and edition hints without a request.

The shared current presenter keeps operation scope and critical limitations visible,
places secondary source/sampling/retention detail and technical metadata in closed-
by-default native disclosures, and derives `Sources collected` from the actual
nested `report.source_records.length`. It keeps all five non-scoring section-status
counts visible, uses a maximum three/two/one-column responsive section index, and
preserves exact facts, claims, sections, evidence relationships, tabs, and download
bytes. G2.1 derives that non-scoring five-state section summary from the current
response and exposes the exact twelve exported sections in report order. Section
index actions and Back controls provide deterministic focus round trips; ordered
Top findings move to their authoritative section claims and return likewise. The
immediate inspector sits before the visible result panel, scrolls and focuses its
heading, announces the opened claim, restores the exact opener or a connected
deterministic fallback on close, and closes before any result-tab change. These
interactions issue no request and mutate no URL, history, or browser storage.
React generally does not read externally selected File contents. The sole
exception is an explicit, bounded, Manual Intake-only local candidate import
action used to create non-evidence Candidate rows. Custom Analysis continues not
to read File contents; it retains fresh multipart uploads and current successful
preview gating, while the backend remains ingestion and analysis authority.

At E5/G7.1 delivery, Manual Intake owned the progressive provider-specific identity
workflow and React independently called the two identity routes. That remains
historical delivery-time truth. G11D moved ordinary Search to the aggregate owner
above, and G11D.2B placed the fixed English/Simplified-Chinese language selector on
the ordinary primary form. Advanced retains only platform, region, and release/
edition search hints plus isolated exact-ID IGDB compatibility; the zero-request
manual fallback still opens Manual research. G3 keeps the historical IGDB card and
candidate order while making first-release year and version/parent context visible
and putting alternative/localized titles, match reasons, and ambiguity notes inside
one request-free per-candidate disclosure. Its trust copy labels that material as
IGDB/repository-projected context rather than verification, evidence, or scoring.

The ordinary route owns one volatile provider-neutral selected identity with its
selection revision and preserved provider members. IGDB-only, Wikidata-only, and
combined selections dispatch G4, G11B, and G11C respectively; selection itself
requests no report. An exact-IGDB-member selection may separately own one volatile
Steam AppID/expected-title binding and monotonic composite revision. Binding
change/clear aborts and clears only stale Steam work; ordinary selection
invalidation clears the selected identity and dependent binding. Profile-source
identity mismatch invalidates the whole selection, while Steam identity mismatch
invalidates only the binding. The selected identity and binding have no edge to
Manual Intake association, Custom handoff, browser draft, dirty calculation, URL/
history, browser storage, Project Records, D1, accepted evidence, or persistence.
`ManualIntakeWorkspace` additionally owns one monotonically increasing, process-
memory confirmation epoch and one volatile association for the complete current
candidate workspace. The epoch increments only for a new explicit non-null
confirmation, so title or panel-revision reuse cannot restore an association. The
optional 500-code-unit research objective is separately controlled and appears
only in Advanced Manual research: objective-only edits issue zero requests and
invalidate neither identity nor a current association.
Candidate work and prior association context survive identity invalidation. An
empty workspace associates on its first atomic candidate commit using commit-time
identity; adding to a nonempty Unbound/stale workspace never binds automatically,
and successful draft Restore deliberately produces Unbound mappings.

Manual research inputs, mapping review, objective, and browser-draft recovery
remain mounted under the Advanced Manual research surface and its explicit
presentation disclosures without gaining state ownership. Candidate
creation opens the real review surface; disclosure toggles do not mutate candidate
arrays, IDs, fields, review states, find/filter/sort/density/selection state, draft
dirty state, generated File order, handoff readiness, storage, network, URL, or
history. A valid discovered draft may expose only the compact safe notice. `Send
to analysis` remains visible and adds an accessible whole-workspace scope summary.
If a current identity and association epoch match, approved-only handoff combines
its title with the trimmed objective. With no current identity, handoff remains
file-only without a new checkpoint. With Unbound/stale mappings and a current
identity, ordinary title-bearing handoff is blocked until a revalidated alertdialog
updates only the volatile association; `Continue file-only` explicitly sends both
fields empty through the existing overwrite path. Association is analyst-controlled
page-session scope, not verification or evidence. Identity, objective, epoch, and
association stay outside draft v1 and its dirty calculation, and all provider
metadata stays outside handoff, Custom requests, Project Records, D1, accepted
evidence, analysis, reports, exports, and decision brief. Reset, blocker navigation,
overwrite confirmation, and fresh Preview-before-Run remain unchanged.

Manual Intake also owns the volatile A1 Steam News panel. An explicit fetch
replaces only source results after a successful/partial/empty response; invalid,
failed, cancelled, stale, or all-failed attempts preserve the prior source view.
Review state is Candidate, Deferred, or Excluded. Source content renders as plain
text, source URLs open or copy only through explicit actions, and Create
competitor Candidate copies only fixed provenance metadata into an unapproved
row. Source Candidates are excluded from the C1 draft and every analysis,
report/export, Project Records, D1, brief, and persistence path.

Phase 5A-A1 adds the React presentation foundation without creating another
application path. `AppThemeProvider` supplies a checked-in MUI v9 theme with
semantic CSS variables, typography, spacing, shape, breakpoints, and component
defaults. App shell/navigation, shared status/card/button/alert primitives, the
overwrite dialog, and Custom's representative required Title field consume MUI
through direct component imports. Phase 5A-A2 applies those direct MUI imports
to symmetric competitor/feedback batch panels, text areas, actions, and aggregate
alerts. Phase 5A-A3A migrates the candidate cards; Phase 5A-A3B migrates the
Manual Intake workspace chrome, review filters, density controls, readiness
summary, and handoff/reset controls. Phase 5A-A4 adds controlled selection and
selected review actions without moving array, filter, readiness, serialization,
or handoff authority out of the workspace. Phase 5B-B1 adds a shared completed-
result Review tab before Markdown, JSON, Trace, Audit, and Sources. A pure
TypeScript parser consumes only the required schema `3c.3` result subset,
requires exact keys inside consumed objects and items, accepts unconsumed top-
level fields, creates a new view model without mutation, and fails closed to a
safe unavailable state. The Review renders snapshot, scope/dataset, competitor
summary, feedback themes, grouped opportunities/risks, and recommendation
candidates in fixed order; it does not resolve citations, sort, score, or parse
Markdown. Phase 5B-B2 derives an immutable per-result evidence-detail index only
from `normalized_inputs.competitors` and `normalized_inputs.player_feedback`;
`evidence_audit` and `source_register` are never detail authorities. Semantic
buttons open one inline inspector owned locally by `StructuredResultReview`, with
no request, navigation, persistence, or analysis. A missing, duplicate, or
malformed detail fails closed only for that ID, while the remaining Review stays
available. Examples and each successful Custom run select Review; pending/failed
Custom reruns and metadata-save states retain the prior result, active tab, and
open inspector, while a new completed response, reset, or confirmed context
handoff clears it. Phase 5B-B3 adds a non-sticky six-item section index and one
Back control at the end of each fixed top-level section. Static component-local
metadata maps native buttons to the existing `idPrefix`-isolated headings;
activation focuses the heading or matching index control and scrolls it with
`auto`/`start`; hidden or disconnected targets are safe no-ops. It tracks no
current section or scroll state, changes no URL or browser history, and leaves the
single inspector mounted at its evidence origin. Phase 5B-B4 places one immutable
shortlist key set in each `CompletedResultPanel`; Phase 5B-B6 evolves that owner
into one atomic shortlist-and-decision state while controlled
`StructuredResultReview` instances still receive state and callbacks. Keys combine
the fixed opportunity, risk, or recommendation family with its authoritative
parsed-array position, never content. The always-present Review summary groups
selected titles in authoritative order and gives each selected item one of four
exact dispositions plus an optional 500-character analyst note. Remove, checkbox
unselect, and Clear all atomically discard membership and its draft; counts report
selected, assessed, and not assessed. The state survives raw-tab, ordinary mode,
pending/failed rerun, metadata-save, inspector, and local-navigation activity
while the same completed response owner remains; response replacement, reset,
confirmed handoff, unavailable Review, or presenter destruction clears it. A
replacement render never presents the prior response's key map against new data.
The live state is current-response analyst triage, not analyzer output, evidence
acceptance, source approval, or a public export field. Phase 5B-B7 keeps that
ownership unchanged while deriving native `Review source item` and `Back to
shortlist decision` controls from the same family/index selection. Deterministic
IDs target the authoritative source heading and exact shortlist action; local
`auto`/`start` scrolling, verified focus, and polite status create no request,
storage, URL/history, current-section, or durable navigation state. Phase 5D-D1
does not move that authority: only an explicit save-time call reads an immutable
snapshot from `CompletedResultPanel`; the parent keeps no triage mirror. Phase
5F-F1 adds a separate disclosure-gated `Download analyst decision brief` action
owned by the same current-response presenter. Its pure TypeScript helper validates
the current schema/metadata/trace and live shortlist, deep-captures only on
confirmation, resolves unique referenced normalized evidence, and formats fixed
`decision_brief_v1` Markdown. The action creates one browser-local download and
no request, application persistence, report/schema field, or historical/D1
export. Raw Markdown/JSON tabs and downloads remain unchanged. The structured
Review does not reproduce the report's competitor matrix; the complete matrix
and report limitation wording remain in raw Markdown. CLI result presentation is
unchanged. The explicit legacy FastAPI wrapper retains thirty operations; the
default automatic-report wrapper exposes sixteen. The D1 read is legacy Project Records-only and current-response downloads alone do not
add Project Record Markdown/JSON snapshot retention. Automatic-report history is
a separate explicitly configured storage contract.

`AutomaticResearchReportWorkspace` separately owns only its catalogue, explicit
one-source, composite, and player-feedback run lifecycles, compatible completed responses, active
Report/Evidence/Markdown/JSON tab, and claim inspector. Strict TypeScript guards
consume `automatic_research_report_v1` without reusing schema `3c.3`; same-object
failed reruns preserve the applicable prior successful view, while changed
selection/composite revisions abort and clear stale work. G10B uses its own action,
scope disclosure, pair/count presentation, and capability-specific browser handoff;
an unsuccessful run preserves the applicable prior result. A new success replaces
its compatible result and resets local view state. Evidence inspection and both
browser-local downloads perform zero additional requests and writes.

All project-authored visual overrides remain in external global CSS or CSS
Modules: there is no `sx`, `styled()`, inline style prop, generated-class
selector, or theme `styleOverrides`. Unmigrated Custom and raw result-view
surfaces remain scoped legacy CSS islands. The Phase 5B structured-Review slices
themselves changed no API, schema, report/export, storage, provider, analyzer,
accepted-evidence, or persistence contract; D1 adds only the separately approved
private continuity path.

Manual Intake owns current-memory competitor/feedback candidate forms,
human-selected review states, analyst-only notes, and the one explicit saved
browser-draft lifecycle. The Phase 5A-A2 pure competitor parser
accepts only 7 or 8 tab-separated fields in a fixed documented order, rejects the
canonical header, splits Platforms and Differentiators only on semicolons, keeps
order and duplicates, validates atomically, and accepts at most 25 non-empty
records. Arbitrary non-empty Source URL text is copied without fetch or
validation. The C13 feedback parser retains its first-tab
`<source label><TAB><feedback>` contract, atomic validation, order/duplicate
preservation, and 50-record maximum. Successful batches append unapproved
Candidate rows. C14 adds presentation-only
mapping-readiness guidance over the unchanged completeness rules: shared typed
helpers return exact missing required-field labels, cards show non-live state
text, and the handoff panel lists only incomplete approved rows by original card
number. C15 adds one shared presentation-only review filter over both candidate
arrays. The filter exposes All, Candidate, Approved for mapping, Approved with
blockers, Deferred, and Excluded with combined counts; Approved with blockers is
derived from the existing incomplete-Approved predicate and is not a persisted or
API-visible review state. Filtered rendering retains original array indexes,
while readiness, blockers, generated files, and handoff continue to consume the
full underlying arrays. C16 adds an ID-keyed, process-memory-only collapse `Set`
owned by the workspace. Per-card buttons expose stable controlled-content IDs and
compact summaries that reuse the existing C14 missing-field helpers; separate
competitor and feedback section actions update only the matching cards visible
under the active C15 filter. New and batch-created rows start expanded, remove
clears the matching density entry, and reset clears the set. Phase 5A-A4 adds a
second ID-keyed volatile set for explicit card selection plus target, confirmation,
blocker, and status state in the workspace. Selection is visible-only and clears
on filter change; a card is removed from selection when it leaves the active
filter or is removed. A pure O(n) planner resolves IDs, counts both candidate
types, reuses the existing missing-field helpers for fail-closed bulk Approved,
and returns replacement arrays only for one confirmed atomic state transition.
Non-selected entries, fields, notes, IDs, order, collapse state, and handoff
remain unchanged. Candidate creation under a non-candidate view leaves the filter
unchanged and announces that the new rows are hidden. Candidate, Deferred, and
Excluded rows do not block handoff.

Phase 5A-A5 adds raw controlled find state plus pure normalization and candidate-
matching helpers. Competitors match only name and source label/URL/type; feedback
matches only source label/URL/type and feedback text. The visible derivation is
active review filter AND trimmed case-insensitive substring match, retaining
original indexes and array authority. A normalized query change clears visible-
only selection without changing review state. Searchable-field edits that remove
an active card recover focus to the stable summary; Add/batch announcements
classify filter-only, find-only, or combined hiding. The query is process-memory
presentation state: Save, Replace, Clear, mode switches, and handoff preserve it;
successful Restore and Reset clear it, while A9 clears it only when an activated
aggregate blocker is find-hidden. It never enters draft dirty calculation,
storage, network, readiness, blocker, serialization, or handoff authority.

Phase 5A-A8 adds two independent controlled sort modes, one per candidate
section. Visible rows follow the existing pipeline: authoritative indexed array,
then review filter, then local find, then stable section-local sort, then render.
Original order is the default; Review state, Mapping readiness, and Primary label
A–Z operate on copied visible rows and use the authoritative array index as the
final tie-breaker. Sort state is process-memory presentation state, excluded from
draft serialization and dirty calculation, and cleared only by successful
Restore or Reset. It changes no array order, IDs, card numbers, selection,
collapse, blockers, generated File order, storage, request, or handoff authority.

Phase 5A-A9 adds a stable-ID navigation identity only to C14 aggregate handoff
blockers. A pure resolver re-finds the current candidate and authoritative index,
checks family and Approved state, recomputes the canonical first missing field
with the unchanged C14 helpers, and derives the existing stable field-control ID.
The selected-review blocker contract stays ID-free and renders as non-interactive
text. A successful activation atomically changes the filter to Approved with
blockers only when necessary, clears find only when necessary, clears selection
and selected-review blockers once when that presentation view changes, preserves
both sort modes and every non-target collapse entry, expands only the target,
scrolls with automatic behavior, and focuses the field without a second scroll.
Unavailable identity, family, review state, completeness, or DOM target rolls the
presentation state back and hands focus to the stable handoff heading. The action
creates no durable focus request and changes no candidate data, review state,
draft/dirty state, storage, request, URL/history, generated File, or handoff order.

Phase 5A-A7 adds a dependency-free React-local strict UTF-8 parser and two
independent explicit Manual Intake import actions for competitor CSV and feedback
TXT/CSV. Selection only stores the File reference; only Import calls
`File.arrayBuffer()`. The parser enforces the 1 MiB and 25/50-record bounds,
approved CSV/TXT grammar, safe filenames and errors, and whole-file atomicity.
Success preserves duplicates/order, allocates fresh IDs only at commit, and
appends expanded, unselected Candidate rows. Import performs no fetch or storage
write and retains no File, raw snapshot, filename, path, or import history.

Phase 5C-C1 adds a pure strict parser/serializer plus minimal read/write/remove
wrapper for exactly one versioned
`localStorage` value at `gmi.manual-intake-draft`, capped at 524,288 UTF-8 bytes.
`ManualIntakeWorkspace` remains the current-memory candidate authority; storage
holds only the validated saved revision. Discovery never restores or focuses,
and Save/Restore/Replace/Clear are explicit. Save and Replace require page-session
retention consent. Conflict checks re-read the exact key and compare draft UUID,
revision, and creation time; mismatches fail with zero writes. Draft actions make
zero network requests. The pure mapping helper deterministically serializes only
complete `approved for mapping` rows into fresh in-memory `competitors.csv` and
`player_feedback.csv` Files, with analyst notes and all other review states
excluded; a fresh backend Preview remains required before Run.
Field requirements and C13 batch semantics are unchanged. Mapping approval
is not evidence acceptance; only backend normalization creates `cmp-*` and
`fb-*` evidence.

After a successful Custom run, React freezes one capture ID and defaults to the
existing metadata request. When the analyst explicitly includes current decision
context, `CompletedResultPanel` supplies the current authoritative shortlist and
triage only at save time; the request adds the validated schema `3c.3` export but
never rendered Markdown. Mode and payload freeze on the first attempt. Cancel,
abort, failure, and `409` preserve live triage; retry reuses the same capture ID,
mode, and payload. Duplicate submission is blocked, and edit, reset, and both
handoff replacements remain unavailable while a save is pending.

The user-facing Custom Analysis records leaf uses the existing technical Project
Records API/storage contract. It loads summaries and display-safe
context/input/run metadata
without fetching sensitive context. Ordinary detail exposes only
`decision_continuity_available`; **Open saved decision** performs the sole
run-scoped read and renders a separate historical view in React process memory.
`HistoricalDecisionContextView` alone owns the raw controlled query. A dependency-
free presentation helper derives searchable text and stable card matches without
mutating or reordering the validated response; the strict response guard remains
separate. Trimmed case-insensitive substring matching independently filters saved
decision and referenced evidence cards, and the status reports matching cards,
not string occurrences. A non-sticky four-section index moves deterministic focus
to Scope and capture metadata, Saved shortlist and decisions, Referenced normalized
evidence, or Retention and privacy; each section returns focus to its own index
button. Typing, Clear, index, Back, and filtering add zero requests and no URL,
history, or storage state. There is no highlighting, sorting, ranking, general
Project Records search, automatic-report history, or general run history. It offers no edit, resave, rerun,
comparison, download, raw tabs, or live-triage injection, and changes no API,
storage, private/public schema, provider, analyzer, or evidence contract. A guarded
current detail can still produce a typed one-time handoff
containing only title/context and the most recent saved review summary. Runtime
guards reject unknown payloads, while AbortController, sequence, project/run
identity, active-leaf, mode/unmount, switch, and deletion invalidation prevent stale sensitive
views. Confirmed project deletion atomically hides the whole directory under a
private tombstone before recursive cleanup.

Legacy Saved work remains presentation composition only. It creates no shared storage
root or reinterpret `GMI_PROJECT_STORAGE_ROOT`. G12.2's independent optional
`GMI_REPORT_HISTORY_ROOT` owns backend capture and history list/read/delete.
G12.3's nested-lazy React client calls those unchanged operations only after
explicit Recent reports actions. Reopen makes no provider/source/model call and
does not replace the primary current result. Downloads use the stored Markdown
and `JSON.stringify(json_export, null, 2) + "\n"`; confirmed deletion is one-
record, non-cascading, and best-effort. It cannot reuse Project Records or browser
storage. The default FastAPI inventory is sixteen operations and sixteen health
capabilities; only the explicit legacy factory retains thirty of each.

LegacyWorkbenchApp owns the historical cross-mode navigation, typed one-time handoff identity, and
accessible overwrite confirmation. The Manual Intake handoff retains the exact
allowlist of fresh Files, counts, title, and business question; confirmation epoch,
workspace association, setup classification, and provider metadata cannot cross
it. The workspace guard decides whether title/objective may be populated or the
explicit file-only action must send them empty, while App uses the same overwrite
path for both. Custom owns transferred Files, title/context, preview/run state,
results, downloads, and save state. Confirming either handoff aborts and invalidates
old requests, clears replaced state, leaves Preview idle and Run disabled, and
requires a new explicit Review Inputs operation. A copied Manual Intake title/
objective is user-supplied non-evidence scope. React still
cannot edit arbitrary projects, recover saved files or outputs, run automatically
from saved metadata, expose the storage root, retain Custom/Project Records
browser state, raw uploads, or generated snapshots. The one Manual Intake draft
is separate, browser-local, non-evidence recovery state.

## Shared service boundaries

`run_sample_analysis()` and `run_custom_analysis()` converge on one
citation-validating application core. Example registry routing, Custom preview,
input ingestion, normalization, provider selection, deterministic analysis,
citation validation, Markdown rendering, and JSON export remain independently
testable without duplicating domain logic in a delivery layer.

`run_research_report_from_validated_materials()` is the shared core for the
separate automatic-report contract. It runs the two provider-neutral stages, owns
trusted fact/claim/report IDs, derives ordered top findings and the exact citation
audit, renders Markdown, and serializes the strict export atomically in memory.
`run_research_report_example()` remains the checked-in packet/fixture wrapper;
G2 calls it once for an explicit valid registry ID. G4 directly constructs one
validated material from its bounded adapter and calls the same core with the
OpenAI-only factory after source cleanup. Neither path imports or mutates
`AnalysisExport`, accepted `cmp-*` / `fb-*` evidence, current analyzers, or schema
`3c.3`, and neither contains a second report implementation.

The plain-Python orchestration is intentional: the bounded workflow does not
need LangChain, LangGraph, LlamaIndex, a vector database, live scraping, Docker,
or production infrastructure to prove its product and trust model. Typed
models, explicit providers, deterministic analyzers, thin delivery layers, and
offline tests keep the system inspectable.

This split also makes failures legible. Delivery layers translate user input and
present safe errors; ingestion rejects malformed files; providers return typed
summaries; analyzers derive deterministic outputs; citation validation prevents
unresolved substantive claims from reaching render/export. The application
service coordinates those responsibilities but does not own UI state, HTTP
transport, storage layout, or provider SDK details. That separation lets tests
replace delivery clients and provider calls while exercising the same domain
path used by the running product.

The shared boundary is deliberately asymmetric: every delivery layer may call
the application services, but domain modules do not import FastAPI, React, CLI
parsing, or storage presentation concerns. Likewise, React consumes
backend envelopes rather than reimplementing evidence normalization, analysis,
or export logic in TypeScript. This keeps one authoritative path from supplied
input to validated output.

Planning documents describe possible future boundaries, not runtime nodes or
approval. Historical chronology is maintained in
[the milestone history](history/milestone_history.md). Backend/API and React
planning remain useful for deferred operation families, project records,
retention, deployment, and production questions, but the current architecture
ends at the default sixteen local backend operations, the separately retained
legacy thirty-operation factory, and their respective delivery surfaces.

## Retained legacy runtime flow and historical delivery graph

Maintenance.10B changes only the React delivery graph: `Research a game` and its
automatic-report presenter remain in the eager entry; Saved work and Advanced
tools become first-entry dynamic owners; Project Records and G12.3 Recent reports
are separate nested Saved work leaves; and Advanced leaves keep independent
dynamic owners. A same-origin static
feature-chunk fetch is distinct from a backend/API/provider/storage request.
Recent reports history models, client, adapter, and workspace exist only in its
leaf closure and never enter the initial static closure or Project Records owner.
The final build retains one unsuppressed measured >500 kB eager primary/vendor
advisory with zero secondary-workspace leakage and no threshold, `manualChunks`,
dependency, or build-configuration change.

```mermaid
flowchart TD
    subgraph CL["CLI"]
        CLEX["examples list / examples run"]
        CLSAMPLE["sample"]
        CLCUSTOM["custom"]
        CLPRE["custom-preview"]
        CLREPORT["research-report list / run checked-in example"]
        CLREC["optional metadata-only local project records"]
        CLEX --> EXROUTE
        CLSAMPLE --> EXROUTE
        CLCUSTOM --> CURUN
        CLPRE --> PREVIEW
        CLREPORT --> RRSERVICE
        CLCUSTOM -->|"--save-project + explicit root"| CLREC
    end

    subgraph HTTP["Local-only FastAPI delivery wrapper: thirty current backend operations"]
        HEALTH["GET /api/health"]
        CATALOG["GET /api/examples"]
        EXRUN["POST /api/examples/{example_id}/run"]
        CUPRE["POST /api/custom/preview"]
        CURHTTP["POST /api/custom/run"]
        SCFETCH["POST /api/source-candidates/steam-news/fetch"]
        IDRESOLVE["POST /api/game-identities/resolve"]
        WDRESOLVE["POST /api/game-identities/wikidata/resolve"]
        G11ARESOLVE["POST /api/game-identities/matches/resolve"]
        PCREATE["POST /api/projects"]
        PLIST["GET /api/projects"]
        PSHOW["GET /api/projects/{project_id}"]
        DREAD["GET /api/projects/{project_id}/runs/{run_id}/decision-context"]
        PDELETE["DELETE /api/projects/{project_id}"]
        RRCATALOG["GET /api/research-report-examples"]
        RRUN["POST /api/research-report-examples/{example_id}/run"]
        G4RUN["POST /api/research-reports/igdb-game-profile"]
        G11BRUN["POST /api/research-reports/wikidata-game-profile"]
        G11CRUN["POST /api/research-reports/igdb-wikidata-game-profile"]
        G9BRUN["POST /api/research-reports/igdb-steam-store-profile"]
        G9BUSERPAGE["POST /api/research-reports/igdb-steam-store-profile/user-page"]
        G10BRUN["POST /api/research-reports/igdb-steam-store-player-feedback"]
        G10BUSERPAGE["POST /api/research-reports/igdb-steam-store-player-feedback/user-page"]
        RHISTORY["GET /api/research-reports/history"]
        RHISTORYREAD["GET /api/research-reports/history/{report_id}"]
        RHISTORYDELETE["DELETE /api/research-reports/history/{report_id}"]
        RINTENT["POST /api/research-reports/history/{report_id}/regeneration-intents"]
        RRERUN["POST /api/research-reports/regeneration-intents/run"]
        RPROFILEPAGE["POST /api/research-reports/regeneration-intents/igdb-steam-store-profile/user-page"]
        RFEEDBACKPAGE["POST /api/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page"]
        EXRUN --> EXROUTE
        CUPRE --> PREVIEW
        CURHTTP --> CURUN
        RRUN --> RRSERVICE
        G11BRUN --> RRSERVICE
        G11CRUN --> RRSERVICE
    end

    subgraph RX["Historical legacy React primary route and Advanced tools workspace"]
        REACT["Research a game primary route"]
        RXREPORT["Compatible profile and Steam current-response owners"]
        RXEX["Examples catalogue and selection"]
        RXMANUAL["Ephemeral Manual Intake batch/import/candidates/review states"]
        RXSETUP["Volatile analyst-confirmed title and research objective"]
        RXDIAGNOSTICS["Read-only Game identity diagnostics"]
        RXIDENTITY["IGDB identity-only candidates"]
        RXWIKIDATA["Wikidata identity-only candidates"]
        RXEXACT["Isolated Exact-ID IGDB compatibility"]
        RXSELECTED["Provider-neutral selected identity"]
        RXCOMPOSITE["Volatile reviewed Steam binding + monotonic composite revision"]
        RXBROWSERPAIR["Volatile marker + non-DOM token ref + waiting bridge listener"]
        RXMATCHES["Unified game matches with preserved provider records"]
        RXNEWS["Volatile Steam News Source Candidates"]
        RXMAP["Approved-only deterministic CSV Files"]
        RXFILES["Custom title/context + File references"]
        RXGATE["Current successful preview gating"]
        RXRESULT["Shared completed-result views"]
        RXTRIAGE["CompletedResultPanel-owned live shortlist and triage"]
        RXBRIEF["Disclosure-gated current-response decision brief"]
        RXSAVE["Metadata save or explicit decision-continuity capture"]
        RXPROJECTS["Display-safe Project Records list/show/delete"]
        RXHIST["Separate read-only historical decision view"]
        RXRECENT["Nested-lazy Recent reports list and immutable detail"]
        RXREGENPAIR["Regeneration-only marker + token ref + exact message guard"]
        RXREGENRESULT["Distinct same-scope current response"]
        RXHANDOFF["Typed display-safe saved-context handoff"]
        REACT --> HEALTH
        REACT -->|"one explicit aggregate Search"| G11ARESOLVE
        G11ARESOLVE --> RXMATCHES
        RXMATCHES -->|"explicit Select game"| RXSELECTED
        REACT --> RXREPORT
        RXREPORT -->|"lazy catalogue; no automatic run"| RRCATALOG
        RXREPORT -->|"explicit checked-in run"| RRUN
        RXSELECTED -->|"IGDB-only profile dispatch"| G4RUN
        RXSELECTED -->|"Wikidata-only profile dispatch"| G11BRUN
        RXSELECTED -->|"combined profile dispatch"| G11CRUN
        RXCOMPOSITE -->|"single normal Generate report action"| G10BRUN
        RXCOMPOSITE -->|"player-feedback-specific Prepare after exact age gate"| G10BUSERPAGE
        G9BUSERPAGE -->|"internal compatibility: marker + token only in ref"| RXBROWSERPAIR
        G10BUSERPAGE -->|"begin response: non-secret marker + token only in ref"| RXBROWSERPAIR
        REACT --> CATALOG
        REACT --> RXEX
        RXEX --> EXRUN
        REACT --> RXMANUAL
        RXMANUAL --> RXSETUP
        REACT -->|"request-free Advanced view"| RXDIAGNOSTICS
        REACT -->|"isolated compatibility view"| RXEXACT
        RXEXACT -->|"explicit bounded lookup"| IDRESOLVE
        RXSELECTED -->|"explicit title/scope handoff only"| RXSETUP
        RXSELECTED -->|"compatible profile action/result"| RXREPORT
        RXSELECTED -->|"exact IGDB member: zero-request Review and Confirm"| RXCOMPOSITE
        RXMANUAL --> RXNEWS
        RXNEWS -->|"explicit bounded fetch"| SCFETCH
        SCFETCH -->|"validated non-evidence candidates"| RXNEWS
        RXNEWS -->|"metadata-only draft"| RXMANUAL
        RXMANUAL -->|"approved mapping"| RXMAP
        RXMAP -->|"fresh Files; no automatic preview"| RXFILES
        RXSETUP -->|"title + objective only; non-evidence"| RXFILES
        REACT --> RXFILES
        RXFILES -->|"fresh multipart uploads"| CUPRE
        CUPRE --> RXGATE
        RXGATE -->|"unchanged reviewed request"| CURHTTP
        RXFILES -->|"edit makes preview stale"| RXGATE
        RXRESULT --> RXTRIAGE
        RXTRIAGE -->|"confirm-time immutable capture; zero request"| RXBRIEF
        RXTRIAGE -->|"explicit save-time immutable capture"| RXSAVE
        RXSAVE --> PCREATE
        REACT --> RXPROJECTS
        REACT -->|"explicit Saved work leaf"| RXRECENT
        RXRECENT --> RHISTORY
        RXRECENT -->|"explicit immutable detail"| RHISTORYREAD
        RXRECENT -->|"confirmed one-record delete"| RHISTORYDELETE
        RXRECENT -->|"eligible v2 confirmation"| RINTENT
        RINTENT -->|"five direct families"| RRERUN
        RINTENT -->|"fresh profile browser pairing"| RPROFILEPAGE
        RINTENT -->|"fresh feedback browser pairing"| RFEEDBACKPAGE
        RRERUN --> RXREGENRESULT
        RPROFILEPAGE --> RXREGENPAIR
        RFEEDBACKPAGE --> RXREGENPAIR
        RPROFILEPAGE --> RXREGENRESULT
        RFEEDBACKPAGE --> RXREGENRESULT
        RXPROJECTS --> PLIST
        RXPROJECTS --> PSHOW
        RXPROJECTS -->|"explicit Open saved decision"| DREAD
        DREAD --> RXHIST
        RXPROJECTS --> PDELETE
        RXPROJECTS -->|"guarded current detail only"| RXHANDOFF
        RXHANDOFF -->|"new draft; files empty"| RXFILES
    end

    subgraph WEBEXT["Chrome/Edge Manifest V3 explicit active-tab handoff"]
        EXTPOPUP["Popup: Send current Steam page to GMI"]
        EXTCAPTURE["Allowlisted inert parser capsule; no full-page HTML"]
        EXTBRIDGE["Exact paired React tab + bridge nonce + one-time postMessage"]
        EXTPOPUP -->|"activeTab + scripting; explicit user click"| EXTCAPTURE
        EXTCAPTURE -->|"no fetch, storage, Cookie, or backend call"| EXTBRIDGE
        EXTBRIDGE --> RXBROWSERPAIR
        EXTBRIDGE --> RXREGENPAIR
        RXBROWSERPAIR -->|"ordinary React API submit/cancel"| G9BUSERPAGE
        RXBROWSERPAIR -->|"capability-matched React submit/cancel"| G10BUSERPAGE
        RXREGENPAIR -->|"profile regeneration submit/cancel"| RPROFILEPAGE
        RXREGENPAIR -->|"feedback regeneration submit/cancel"| RFEEDBACKPAGE
    end

    subgraph STORE["Explicit-root private project persistence"]
        PROJECTS["ProjectPersistenceService"]
        LOCALJSON["LocalJsonStorage"]
        SIDECARS["manifest/run plus optional immutable snapshot/decision sidecars"]
        PROJECTS --> LOCALJSON
        LOCALJSON --> SIDECARS
        PLIST --> PROJECTS
        PSHOW --> PROJECTS
        DREAD --> PROJECTS
        PDELETE --> PROJECTS
    end

    subgraph APP["Shared application and analysis services"]
        IDENTITY["IdentityResolverService: Model D and process guard/latch"]
        IGDBADAPTER["Identity-only IgdbIdentityAdapter: fixed candidate projection"]
        IGDBTRANSPORT["Fixed bounded Twitch/IGDB transport primitives"]
        G4SERVICE["SelectedIgdbResearchReportService: preflight and active-run guard"]
        G4SOURCE["Independent exact-ID IGDB profile adapter/service + cleanup latch"]
        G9BSERVICE["SelectedIgdbSteamResearchReportService: preflight, ordering, atomic guard"]
        G9BIGDBSOURCE["Reused exact-ID IGDB profile source lifecycle"]
        STEAMSOURCE["Fixed bounded Steam Store product-page transport and projection"]
        REDIRECT["Pure exact same-AppID age-check redirect classifier"]
        COORD["App-instance process-memory grant/pairing coordinator"]
        CAPSULE["Strict inert capsule validator + existing Python Steam parser"]
        BROWSERSERVICE["Browser-assisted two-source service + shared full-run guard"]
        G10BSERVICE["Bilingual player-feedback coordinator + isolated active-run guard"]
        REVIEWSSOURCE["Four fixed bounded Steam User Reviews strata + pair atomicity"]
        REVIEWTRUST["Deterministic review projection + private 32-draft trust validator"]
        G10BBROWSERSERVICE["Browser-assisted player-feedback service + capability pairing"]
        WDSERVICE["Bounded Wikidata identity service + independent guard"]
        WDTRANSPORT["Fixed credential-free Wikidata Action API transport"]
        EXROUTE["Shared example analysis route"]
        PREVIEW["Shared custom preview / ingestion route"]
        CURUN["Shared custom analysis route"]
        RRSERVICE["G1 run_research_report_example checked-in wrapper"]
        RRCORE["Generic validated-material automatic-report core"]
        RREXPORT["automatic_research_report_v1 current response"]
        NORM["Normalize accepted cmp-* / fb-* evidence"]
        MATRIX["Deterministic competitor matrix"]
        PROVIDER["Competitor-summary provider boundary"]
        MOCK["Mock default"]
        OPENAI["Optional OpenAI: competitor-summary only"]
        DET["Deterministic themes, opportunities/risks, recommendations, snapshot"]
        CITE["Citation validation"]
        AUDIT["evidence_audit: citation coverage"]
        SOURCES["source_register: supplied metadata grouping"]
        MARKDOWN["Markdown report"]
        JSON["Public JSON schema 3c.3"]
        IDRESOLVE --> IDENTITY
        IDENTITY --> IGDBADAPTER
        IGDBADAPTER --> IGDBTRANSPORT
        WDRESOLVE --> WDSERVICE
        WDSERVICE --> WDTRANSPORT
        WDSERVICE -->|"bounded projection; confirmation required"| RXWIKIDATA
        IDENTITY -->|"revoke succeeds, then publish"| RXIDENTITY
        EXROUTE --> NORM
        CURUN --> NORM
        RRSERVICE --> RRCORE
        G4RUN --> G4SERVICE
        G4SERVICE -->|"OpenAI config preflight"| G4SOURCE
        G4SOURCE -->|"token → validate → one Games → revoke"| IGDBTRANSPORT
        G4SOURCE -->|"one validated source after cleanup"| RRCORE
        G9BRUN --> G9BSERVICE
        G9BSERVICE -->|"preflight; then exact-ID IGDB lifecycle"| G9BIGDBSOURCE
        G9BIGDBSOURCE --> IGDBTRANSPORT
        G9BIGDBSOURCE -->|"validated IGDB material returned after cleanup"| G9BSERVICE
        G9BSERVICE -->|"after IGDB cleanup: one fixed GET"| STEAMSOURCE
        STEAMSOURCE -->|"strict title parity and bounded projection"| G9BSERVICE
        STEAMSOURCE -->|"eligible redirect only; no follow/body parse"| REDIRECT
        REDIRECT -->|"five-minute exact-composite grant"| COORD
        G9BUSERPAGE --> COORD
        G9BUSERPAGE --> BROWSERSERVICE
        BROWSERSERVICE -->|"consume pairing before projection/source work"| CAPSULE
        CAPSULE -->|"bounded Steam material; raw capsule released"| BROWSERSERVICE
        BROWSERSERVICE -->|"reacquire exact IGDB profile and clean token"| G9BIGDBSOURCE
        BROWSERSERVICE -->|"two ordered validated sources; one core invocation"| RRCORE
        G9BSERVICE -->|"two ordered validated sources; one core invocation"| RRCORE
        G10BRUN --> G10BSERVICE
        G10BSERVICE -->|"reacquire exact-ID IGDB"| G9BIGDBSOURCE
        G10BSERVICE -->|"direct route only: fixed Store GET"| STEAMSOURCE
        G10BSERVICE -->|"four ordered non-paginated review GETs"| REVIEWSSOURCE
        REVIEWSSOURCE -->|"0, 2, or 4 atomic stratum projections"| REVIEWTRUST
        REVIEWTRUST -->|"2, 4, or 6 records; one core invocation"| RRCORE
        G10BUSERPAGE --> COORD
        G10BUSERPAGE --> G10BBROWSERSERVICE
        G10BBROWSERSERVICE -->|"capability-matched pairing and bounded Store capsule"| CAPSULE
        G10BBROWSERSERVICE -->|"accepted Steam projection; no Store fetch"| G10BSERVICE
        RRCORE --> RREXPORT
        NORM --> MATRIX
        NORM --> PROVIDER
        PROVIDER --> MOCK
        PROVIDER --> OPENAI
        NORM --> DET
        MATRIX --> CITE
        MOCK --> CITE
        OPENAI --> CITE
        DET --> CITE
        CITE --> AUDIT
        NORM --> SOURCES
        CITE --> MARKDOWN
        AUDIT --> MARKDOWN
        SOURCES --> MARKDOWN
        CITE --> JSON
        AUDIT --> JSON
        SOURCES --> JSON
    end

    MARKDOWN --> CLRETURN["Return/write through CLI"]
    JSON --> CLRETURN
    MARKDOWN --> ENVELOPE["Safe FastAPI envelope"]
    JSON --> ENVELOPE
    ENVELOPE --> RXRESULT
    RREXPORT -->|"strict report/evidence views and exact downloads"| RXREPORT
```

The diagram exposes compatible metadata-only Project Record creation plus one
explicit private decision-context capture/read path without exposing either root
or adding saved-file restore/rerun, general history beyond the bounded automatic-
report latest five, Project Record report snapshots, source acquisition beyond the
fixed A1 operation, G4/G9B exact-ID IGDB profile acquisition, and G9B's one fixed
explicitly bound Steam Store page, identity-provider paths beyond fixed C1 and E3,
deployment, or production API nodes. React's only
external-File content read is
the explicit bounded Manual Intake candidate import; Custom continues not to
read File contents. Manual Intake also constructs fresh approved-only Files from
structured current-memory candidates. Its optional saved browser draft and import
reads never cross the local HTTP boundary; generated Files cross that boundary
only for explicit preview/run requests and are never reused by D1 continuity.
Neither selected-game report branch has an edge to project storage. The separate
Advanced technical-demo catalogue remains registry metadata. A G4 run creates one
volatile validated material from its bounded exact-ID source; a G9B run first
creates that IGDB material, then one strictly projected Steam Store material, and
publishes neither unless the complete two-source run succeeds. All call the same
core and presenter. Current results remain React memory, while a separately
configured history root may capture only the final eligible public artifacts.
G12.4A adds a private stable request descriptor to new captures without retaining
raw source material. G12.4B reconstructs that exact request only after a single-
use intent is consumed; it reacquires all sources and never reads prior source or
provider payloads from history.

## Current execution sequence

The ordinary selected-game sequence is:

1. Initial React mount requests health only.
2. One explicit Search posts once to `/api/game-identities/matches/resolve` and
   presents one provider-neutral aggregate with preserved provider records.
3. The user explicitly selects one game. Selection itself requests no profile or
   report and creates no evidence, Project Record, history, URL, or storage state.
4. IGDB-only, Wikidata-only, and combined identities dispatch G4, G11B, and G11C
   respectively. A successful one-source G11C partial remains publication;
   `source_identity_mismatch` invalidates the whole selected identity.
5. An exact-IGDB-member selection may separately bind Steam with zero request and
   invoke G10B. The profile action/result remains compatible; the Steam result owns
   only IGDB + Steam Store + bounded review strata and never claims Wikidata.
6. Ordinary failures preserve lawful selection, binding, and compatible prior
   result. Steam identity mismatch invalidates only the binding.

The separate Custom Analysis sequence is:

1. A delivery layer selects Hades or Trails, or supplies a Custom title/context
   with competitor CSV and feedback TXT/CSV. React may use externally selected
   Files or approved-only Files generated by Manual Intake; both still require an
   explicit current successful preview before run.
2. Example routing loads checked-in fixtures. Custom preview parses bounded
   inputs into display-safe preview facts without provider execution, analysis,
   persistence, or report/export assembly.
3. Custom run validates the current request and uses the shared ingestion path.
   React permits it only after current successful preview gating; input edits
   make the prior preview stale.
4. Normalization creates the typed project and accepted `cmp-*` / `fb-*`
   evidence. User-supplied context, preview facts, and saved metadata stay
   outside accepted evidence.
5. The application derives the competitor matrix, selects the mock-default or
   optional OpenAI competitor-summary provider, and runs deterministic themes,
   opportunities/risks, recommendation candidates, and executive snapshot.
6. Citation validation rejects unresolved evidence IDs. The application derives
   `evidence_audit` citation coverage and `source_register` supplied source
   metadata grouping only after the underlying result is valid.
7. The validated result is rendered as Markdown and serialized as public JSON
   schema `3c.3`, including safe trace, snapshot, audit, register, provider,
   timestamp, and normalized input metadata.
8. The exact outputs return through CLI or the safe FastAPI envelope.
   React renders the envelope through shared result views and may save one frozen
   metadata-only capture or explicitly add current triage for backend projection.
   For continuity, the backend canonicalizes completed Custom context once, then
   validates the manifest, run, snapshot, decision, and their staged JSON
   round-trip before publishing the atomic four-object bundle. The API explicitly
   validates and serializes success data; if that last mapping rejects a newly
   published bundle, an exact manifest/run-guarded rollback removes it. A rejected
   new create is therefore not exposed as a partial or unreadable project. Project
   Records does not fetch the private context during list/show; availability is
   true only for a complete bundle that passes the same semantic validation as the
   explicit historical read. Optional CLI local records remain
   metadata-only, and any new analysis still requires fresh uploads.

The separate G2 sequence begins only when the analyst enters Advanced tools →
Examples and technical demos → Automatic report technical demo. React lazily
requests the registry catalogue at that leaf, performs no automatic run, then
posts one bodyless registry ID after the explicit action. FastAPI calls the G1
service once, validates the complete export and projected response size, and
returns a no-store envelope. React preserves returned order, resolves evidence
only through the strict export, and produces exact current-response downloads
without another request or any storage/history write. Primary-route entry never
loads that catalogue.
G2.1 adds only React-derived status counts and local focus transitions over that
same envelope. Its section and Top-finding navigation and inspector lifecycle issue
zero requests and mutate no URL, history, local storage, or session storage.

The separate G4 operation sequence begins only after the ordinary aggregate has
published an IGDB-only selected identity and the analyst explicitly chooses
Generate. React posts only the selected IGDB ID, title, and selection revision.
FastAPI preflights research-report OpenAI configuration, then the independent source
service acquires and validates one token, performs one fixed exact-ID Games query,
strictly projects the upstream item/URL, revokes the token, and only after cleanup
passes one validated material to the shared core for exactly one extraction and one
primary selection call. Strict API/TypeScript cross-checks publish the same current-
response presenter and downloads. A same-selection failure preserves the prior
valid result; a new aggregate Search or selection aborts/invalidates only stale
selected runs/results.

The separate G9B sequence begins only after that selected object receives an
explicitly reviewed Steam AppID/expected-title binding. Review and Confirm performs
zero requests and creates a monotonic composite revision. Explicit generation
posts only the exact five-field request. The service preflights OpenAI, completes
the IGDB acquisition and token cleanup, then performs one fixed no-query Steam
Store product-page GET with `en-US` request language. Exact expected-title parity
and strict bounded projection
produce the second material. The generic core receives exactly two Source Records
in IGDB-then-Steam order, uses the 18-draft preset, requires one publishable Steam
fact, and performs exactly one extraction plus one primary selection. Any failure
is atomic; same-object failure preserves a prior compatible result, while binding
or selection change aborts and clears stale composite work. No step writes a
Project Record, history, URL, browser storage, raw HTML, or source snapshot.

The G9B.2 continuation is available only after the direct service classifies the
single exact same-AppID age-check redirect without following it or reading its
body. The app-instance coordinator issues one five-minute composite-bound grant;
an explicit React Prepare action consumes it into one ten-minute digest-stored,
single-use pairing. The Manifest V3 popup performs no work until the user clicks
**Send current Steam page to GMI**. It validates the current final page, builds an
allowlisted inert capsule, finds exactly one non-secret pairing marker, and posts
through that exact React tab. React alone adds the pairing token from a non-DOM
ref and calls the strict user-page submit. Python revalidates URL, capsule,
canonical/OG identity, language, title, short description, and About structure;
then it releases raw-capsule references, reacquires IGDB, and uses the existing
ordered two-source core. There is no WebExtension-to-backend edge and no Cookie,
account, storage, history, URL-state, or persistence edge.

## Module responsibilities

| Area | Current responsibility |
| --- | --- |
| `ingestion/` | Parse checked-in or bounded Custom inputs and normalize accepted evidence |
| `models.py` | Define typed domain, provider, result, trace, audit, register, and export contracts |
| `llm/` | Provider protocol, mock default, OpenAI adapter, factory, and versioned prompt |
| `analysis/competitors.py` | Derive the competitor comparison matrix from normalized records |
| `analysis/feedback.py` | Derive deterministic player-feedback themes |
| `analysis/opportunities.py` | Derive supported opportunity/risk findings |
| `analysis/recommendations.py` | Derive bounded recommendation candidates |
| `analysis/executive_snapshot.py` | Derive the provider-independent executive snapshot |
| `analysis/evidence_audit.py` | Derive citation-coverage rows from validated outputs |
| `analysis/source_register.py` | Group accepted evidence by supplied source metadata |
| `analysis/report.py` | Render cited Markdown with explicit analysis/inference labels |
| `analysis/export.py` | Assemble public JSON schema `3c.3` from validated results |
| `services/analysis.py` | Sample/Custom entry points over one citation-validating core |
| `services/input_review.py` | Convert preview facts to compact display-safe record metadata |
| `services/decision_continuity.py` | Validate export/metadata equality and project shortlisted decision context |
| `research_reports/`, `services/research_reports.py` | Own the unchanged G1 checked-in packet, source/fact/claim, provider, validation, report, and export path |
| `storage/`, `services/projects.py` | Explicit-root manifest/run records, optional immutable snapshot/decision sidecars, atomic publication, reads, and deletion |
| `examples.py` | Checked-in current-analysis example catalogue and shared-service routing |
| `api/research_report_examples.py` | Project G2 display-safe registry metadata, validate completed G1 export equality, and enforce the shared report response cap |
| `api/igdb_game_profile_report.py`, `services/selected_igdb_research_report.py` | Bind the strict selected request/source/result, preflight the OpenAI-only one-source path, and call the generic core |
| `api/igdb_steam_store_report.py`, `services/selected_igdb_steam_research_report.py` | Bind the exact composite request/result, own IGDB-first/Steam-second orchestration and atomic publication, and call the generic core once |
| `sources/steam_store_redirect.py`, `services/steam_browser_handoff.py` | Own the pure redirect classifier and app-instance monotonic grant/pairing state with digest-only token storage |
| `api/igdb_steam_store_user_page.py`, `services/selected_igdb_steam_browser_research_report.py` | Own strict begin/submit/cancel projection and browser-assisted IGDB-first/Steam-second orchestration over the shared full-run guard |
| `sources/steam_store_browser_capsule.py`, `research_reports/steam_store_browser_source_projection.py` | Validate the inert capsule allowlist, reuse the production parser, and project explicit browser-assisted provenance |
| `sources/igdb_game_profile.py` | Own the independent exact-ID IGDB query, strict projection, source bounds, token cleanup, guard, and latch |
| `sources/steam_store_html.py`, `sources/steam_store_transport.py`, `sources/steam_store_product_page.py` | Own the fixed Steam Store URL/transport bounds, HTML title and metadata projection, title parity, guard, and safe validated material |
| `research_reports/steam_store_source_projection.py`, `research_reports/steam_store_fact_projector.py` | Own the typed Steam Store source projection and deterministic fact slots under the G9B budget |
| `sources/steam_news.py` | Fixed public Steam News transport, bounds, validation, and safe candidate projection |
| `identity/` | Strict IGDB and Wikidata identity models; provider-neutral IGDB Model D service/adapter/transport; separate bounded Wikidata service/transport and guard; G11A deterministic provider-record projection and non-destructive match aggregation |
| `api/` | Thirty-operation local-only FastAPI wrapper with strict source, identity, aggregate/profile reports, projects, examples, direct/browser selected reports, automatic-report history, and four same-scope regeneration operations |
| `frontend/` | One continuous provider-neutral `Research a game` path, selected profile/Steam results, five `Advanced tools`, nested-lazy Recent reports reopen/download/delete plus v2 single-use same-scope regeneration and fresh browser re-handoff, read-only Custom Analysis history, MUI, bounded Manual Intake, and a separate browser-local draft |
| `webextension/` | Shared browser-neutral TypeScript contracts plus Chromium production/offline-test adapters for one explicit active-tab capsule handoff through React; generated builds remain untracked |
| `cli.py` | Non-interactive Examples, Custom, preview, outputs, and optional record commands |

Domain and analysis modules do not import delivery-layer code. The shared
application service owns provider selection, deterministic analyzer sequencing,
citation validation, and output assembly. The same validated result object feeds
Markdown, JSON, FastAPI response data, CLI output, and React
result views.

Delivery layers are responsible only for transport and presentation concerns.
The CLI parses explicit commands and file paths. FastAPI maps local requests to
existing helpers/services, uses only its startup-configured project root, and
returns the safe envelope. React manages browser form state, preview staleness,
Project Records state, cancellation/races, safe messages, and presentation.
None may reinterpret evidence, bypass citation validation, expose internal
storage references, or assemble an alternate public report/export contract.

The FastAPI wrapper maps controlled input, provider, citation, and export
failures into stable display-safe categories. Successful Custom responses are
assembled only after the existing complete `AnalysisExport` and Markdown
equality checks pass. Undeclared multipart fields are not recognized as project
context or analysis inputs.

React keeps the selected-profile, composite-profile, and technical-demo result discriminants, Examples,
Custom input/preview/run/result, Manual Intake, and Project Records state separate
while preserving their single owning component instances across shell round trips. Manual Intake review facts and analyst
notes stay non-evidence planning data; only explicit Save/Replace may retain them
in its one browser-local draft. Preview and saved Project Record review facts stay
display-only. Historical decisions remain React process-memory display data after
the explicit read and never become evidence, analysis input, live triage, or browser
storage. A stale preview cannot gate a changed run. Current downloads are derived
only from active analysis responses; Project Records has no saved-output download
surface.

Storage and project-service modules remain internal continuity infrastructure.
They are not public export storage, input-copying services, run-history engines,
or automatic project-load mechanisms. Any future delivery layer expansion must
wrap these same service boundaries or receive separate approval for a real
contract change.

## Provider boundary

Both current-analysis provider modes implement the same competitor-summary
protocol.

- Mock is the deterministic, credential-free, offline current-analysis default.
- OpenAI requires explicit provider, API-key, and analysis-model configuration.
- Missing configuration or provider failure does not silently fall back.
- OpenAI receives bounded normalized competitor records only.
- Imported content is treated as untrusted data in a versioned prompt.
- Structured output is validated before crossing the provider boundary.
- Player themes, opportunities/risks, recommendation candidates, and executive
  snapshot remain deterministic and provider-independent.

G1 has independent provider-neutral extractor and synthesizer protocols. Fixture
providers are its offline default and read strict checked-in outputs only. G1.5.1
makes extraction the sole model-owned source-to-fact semantic classification
boundary. After validation, shared Python builds one deterministic inventory: every
publishable ordinary fact appears exactly once in validated fact order, its
`fact_type` maps through the fixed matrix to one lawful section, and section status
comes structurally from publishable facts, conflict-blocked facts, and registry/G4
coverage. The inventory must contain 1–43 ordinary facts and at least one eligible
primary candidate before the selector runs.

Both fixture and OpenAI synthesis now return the same flat strict
`ReportFactSelectionPlan` containing only 1–5 `primary_fact_ids`. Eligible candidates
are observation or quotation-summary facts; inference is never primary, remains
publishable only with two distinct sources and no conflict, and stays supporting.
Selector order is membership-only. Python publishes all inventory facts, assigns
exact fact text/classification, fixed titles, first-claim summaries, fixed
unavailable limitations, and supporting executive-summary duplicates. It never
repairs extractor omission or misclassification. Structural `available` means only
that at least one lawful publishable claim exists, not adequacy, completeness,
quality, credibility, freshness, representativeness, or usefulness.

Optional OpenAI adapters require `GMI_RESEARCH_REPORT_PROVIDER=openai`, an
explicit `GMI_RESEARCH_REPORT_OPENAI_MODEL`, and `OPENAI_API_KEY`; they never
borrow the analysis model or fall back. Each stage uses `responses.parse`,
`store=False`, a strict Pydantic output type, 30-second client timeout, and zero
retries. Extraction and selection make at most one call each, use no tools or web,
and treat all supplied content as untrusted. Selection input contains only research
identity/title/revision and primary candidates with fact ID, deterministic section,
subject, exact statement, classification, distinct-source count, and optional
limitation. It contains no source ID/record/body/excerpt/URL/attribution, coverage,
section contract, public claim, or report structure.
Selected G4/G9B/G9B.2 runs use a separate provider-private extraction schema and
prompt version that require exactly one source reference per model draft and
forbid merging declared segments or sources. The existing generic checked-in
extractor keeps its current schema and prompt version. Both adapters still return
the same generic validated result to the shared core, use `store=False`, and make
no repair call.

G4 requires this OpenAI configuration before its first Twitch/IGDB source request,
uses the same explicit model for both stages, and permits no fixture/current-
analysis fallback. Cleanup precedes both calls; missing configuration therefore
produces zero source/provider calls.

## Evidence and output boundaries

Accepted evidence is limited to normalized current-pipeline `cmp-*` and
`fb-*` records. User-supplied project context, display-safe preview facts,
saved-record review metadata, source candidates, and local project metadata are
not accepted evidence.

Provider claims and deterministic outputs retain citations. Unknown competitor,
feedback, opportunity/risk, recommendation, or snapshot references fail before
render/export. The competitor matrix displays the same `cmp-*` IDs that
resolve in the evidence register.

`analysis_trace` is safe reproducibility metadata, not evidence.
`executive_snapshot` is derived from already validated outputs.
`evidence_audit` is citation coverage, not input, source, validation,
acceptance, or readiness scoring. `source_register` groups supplied source
metadata attached to accepted evidence; it is not credibility scoring, ranking,
URL validation, or freshness assessment.

Markdown distinguishes supplied context from analysis/inference, records dataset
size and limitations, and preserves citations and the evidence register. Public
JSON schema `3c.3` contains normalized inputs, safe provider metadata,
rendered Markdown, `analysis_trace`, `executive_snapshot`,
`evidence_audit`, and `source_register`. It contains no API key, token,
cookie, `.env`, raw provider response, or secret field.

G1 publishes a separate `automatic_research_report_v1` /
`general_game_report_v1` contract with twelve fixed sections, ordered ordinary
primary findings, Python-derived supporting executive duplicates,
`claim_evidence_audit`, strict research-object/revision ownership, and Python-
derived `src-*` / `fact-*` / `claim-*` IDs. Every ordinary public claim has one
fact, exact fact statement/classification, and a controlled section-local title;
available summaries repeat the first exact claim. This establishes semantic
identity at claim → fact projection, not independent source truth, credibility,
freshness, or provider-wide factual accuracy. Its Source Register contains
safe metadata, digest, and at-most-500-character excerpt only. Complete packet
content, raw model request/response, credentials, paths, and hidden reasoning are
excluded. A missing relationship blocks both Markdown and JSON publication. G4's
sole Source Record uses the existing `identity_official_metadata` family and
`igdb_game_profile` type, but visible attribution/reuse wording labels IGDB as a
third-party database—not an official developer/publisher statement—and discloses
one-source scope. G9B preserves that IGDB record and adds one
`official_product_page` / `steam_store_app_page` Source Record with a
canonical upstream store URL, digest, bounded excerpt, and explicit storefront-
metadata limitation. Unsupported report sections remain explicitly unavailable;
the automatic schema and current-analysis schema `3c.3` are unchanged.

## Persistence and privacy boundary

**Current shipped capability** and **Selected v1.0 target:** automatic-report
history, Project Records, and the Manual Intake draft remain three independent
local persistence domains.

`AutomaticReportHistoryService` and `AutomaticReportHistoryStorage` own the
explicit report-history filesystem root, immutable canonical Markdown/JSON,
metadata-v1 read compatibility, metadata-v2/lineage-v2 new saves, reconciliation,
cleanup-pending behavior, and global latest-five retention. They do not reuse
Project Records or browser storage.

`ProjectPersistenceService` and `LocalJsonStorage` independently own the explicit
Project Records filesystem root. CLI records stay metadata-only. React D1 may
additionally publish:

```text
projects/<project_id>/
  manifest.json
  runs/<run_id>.json
  snapshots/<snapshot_id>.json
  decisions/<decision_id>.json
```

The private `decision_context_v1` / snapshot version `1` projection contains
scope, safe trace, shortlisted opportunity/risk/recommendation context, and only
the normalized competitor/feedback evidence those items reference. Decision
version `1`, revision `1`, stores one canonical item per shortlist key with one
of four dispositions and an untrimmed note capped at 500 JavaScript UTF-16 code
units. It excludes unshortlisted items, full normalized datasets, executive
snapshot, competitor summary, feedback themes, complete public JSON, rendered
Markdown, raw uploads, full paths, raw provider responses, and secrets.

Manifest, run, snapshot, and decision are fully validated in a private staging
project directory and exposed by one project-directory rename. Reconciliation
accepts only an exact complete bundle. Reads fail closed on missing, corrupt,
unsupported-version, mismatched, or orphaned sidecars and never return partial
context. Old manifest/run-only records need no migration. Project deletion first
renames the complete directory to a root-contained private tombstone, removes it
recursively, and returns success only after cleanup; this is not secure erase.
Internal run deletion cascades its deterministic snapshot and decision.

Decision sidecars are plaintext JSON with no application-layer encryption. They
may contain sensitive commercial judgment, generated analysis, feedback text,
source URLs, and referenced normalized evidence. Retention lasts until explicit
project or internal run deletion, with no automatic TTL. Backup/cloud-sync
behavior and access by other OS users are outside application control, and no
secure-erase guarantee is made.

The separate Manual Intake draft is owned entirely by same-origin browser
`localStorage`, not `LocalJsonStorage`, `ProjectPersistenceService`, FastAPI, or
Project Records. D1 never uses that key, localStorage, sessionStorage, IndexedDB,
URL, or history state. The historical read exists only in React process memory.

New analysis still requires fresh competitor and feedback uploads through the
ordinary ingestion and analysis path. Historical context cannot restore File
references, preview, live evidence/results, or B6 triage. CLI has no project
load/rerun. React has no arbitrary project editing, saved-file recovery, automatic
rerun, decision edit/resave/history, comparison, cross-run matching, or general
run-history surface. Current-response downloads are not durable storage.

## Verification boundary

All automated verification remains offline. Coverage is organized by contract:

- ingestion, normalization, stable evidence IDs, and bounded input errors;
- deterministic matrix, themes, opportunities/risks, recommendations, snapshot,
  evidence audit, source register, report, and export;
- mock-default and fake-client OpenAI provider behavior;
- checked-in Hades/Trails examples and repository-owned Custom format templates;
- CLI Examples, Custom, preview, output, and explicit-root record commands;
- FastAPI app creation, exactly thirty current operations, safe envelopes,
  shared-service reuse, multipart limits, metadata/continuity create idempotency
  and conflict, explicit no-store reads, no-orphan behavior, privacy leakage
  controls, G2 registry/run/export/size validation; G4 strict body/source/result
  projection, exact-ID query and URL allowlist, source caps, one-source/report
  binding, OpenAI preflight, exact lifecycle/call order, cleanup, active guard and
  latch; G9B exact five-field request/six-field result, fixed Steam URL/transport/
  parser/title-parity projection, two-source order and shapes, 18-draft budgets,
  required Steam fact, one core invocation, atomic failures, full-run guard and
  cancellation; G9B.2 redirect/grant/pairing TTL and replay transitions, strict
  user-page JSON/body/capsule contracts, browser-assisted provenance, and shared
  guard behavior; G10B four-stratum request construction, transport/Unicode bounds,
  deduplication, pair atomicity, 2/4/6-source shapes, capability-private 32-draft
  schema, deterministic trust gates, count-only public coverage, isolated direct/
  browser coordinators, and prior-result preservation; plus fixed Steam News and
  identity request construction, strict
  projection, Model D order
  and cleanup, cancellation, process guard/latch,
  bounds, no-store behavior, and zero-live-call fake-transport coverage;
- React API/UI states with mocked fetch, including the automatic-report-only
  selected object lifecycle, zero-request Steam Review/Confirm, monotonic composite
  revisions, separate exact one-source/composite requests, abort/stale/same-object
  retry preservation, source-disclosure distinctions, shared presenter/downloads,
  lazy checked-in catalogue, explicit example run, complete strict guards, five-
  state section counts, exact
  twelve-section and Top-finding focus round trips, inspector announcement/focus/opener-
  fallback/tab closure, report/evidence views and downloads; Examples; Custom;
  metadata and frozen continuity save/retry/cancel/locking;
  explicit-only historical reads,
  read-only rendering, race invalidation, Project Records handoff/deletion,
  Manual Intake strict draft parsing/serialization, progressive independent
  provider completion orders and states, lightweight Wikidata projection, manual
  zero-call fallback, confirmation cancellation/stale protection, identity/objective
  separation, zero identity/decision browser persistence, fresh-preview gating,
  deterministic current-response brief validation/formatting, disclosure/focus/
  download behavior, zero brief request/storage effects, and regressions;
- storage/project-service atomic pair/four-object publication, exact
  reconciliation, version/relationship validation, tombstone/cascade deletion,
  and isolation from public Markdown and JSON schema `3c.3`.

Live provider calls, live source calls, and production services are excluded
from tests.

## Phase 6G architecture direction — G1–G9B.2 bounded deliveries shipped

[Phase 6G-G0](game_name_to_automatic_research_report_north_star_rebaseline_planning.md)
is the canonical authority for the future product architecture. Its target
journey is **Select game → Generate report → Inspect evidence → Download or
reopen → Refine only when needed**. The current E5 identity workflow can inform
the first selection step, but G0 does not promote either identity helper into a
validated primary foundation.

G1 ships the checked-in-packet Source Record, structured-fact, generalized
relationship-validation, fixed-section synthesis, deterministic Markdown/JSON,
and CLI nodes shown below. G2 reuses those nodes through exactly two example-only
FastAPI operations and one current-response React destination. G3 separately ships
only the existing-response IGDB card portion of Route 2B. G4 adds the sole
sixteenth operation and one partial Route 3: a selected, exact-ID IGDB profile is
strictly reacquired and passed to the same automatic-report core. G9B adds the sole
seventeenth operation: an explicitly reviewed AppID/title binding lets a separate
limited run add one fixed Steam Store page to that reacquired IGDB profile. G9B.2
adds the sole eighteenth operation and one exact local Chrome/Edge continuation
when direct G9B encounters the classified same-AppID age-check redirect. This is
not the end-to-end multi-source Route 4 journey. G10B adds the sole nineteenth
direct operation and sole twentieth browser-continuation operation for bounded
recent English/Simplified-Chinese player-feedback samples over the same explicit
identity binding. It publishes aggregate English paraphrases and count-only
coverage without representative-market meaning or live-provider acceptance. Its
successful eligible public result may be captured by the separate configured
history layer; raw reviews and provider bodies remain volatile. G10B.1.4 exposes the unchanged deterministic quotation-
overlap validator boundary through one Python-owned provider metadata policy and
the G10B-only v6 extractor prompt: cited English review runs reject at 20 Unicode
scalar values and cited Simplified-Chinese review runs reject at 12, before trusted
fact IDs or primary selection. G10B.1.5 keeps whole-response structural failures
fatal but filters uniquely attributable review trust failures before trusted IDs,
then publishes only survivors or the unchanged lawful IGDB/Steam base coverage.
The same post-product-page core owns direct and browser-assisted filtering,
warnings, persistent limitations, selector input, and history eligibility. React
now separates genuine handoff failures from proven downstream report failures and
neutral ambiguous failures. G10B.1.6A classifies only expected pair failures into
five private process-memory categories, removes broad built-in exception swallowing,
and projects safe current-response pair warnings before trust and history warnings.
Unclassified source exceptions fail the complete report before model work; pair
diagnostics do not enter public coverage, report/history content, or regeneration
scope. G10B.1.6B.1 further classifies only the existing `response_contract`
category through a closed 32-reason-to-seven-substage private mapping. Canonical
frozen diagnostics enforce exception and pair invariants, and direct/browser
warnings expose only the substage-owned safe label. Exact reasons and diagnostics
remain outside reports, history, regeneration descriptors, lineage, and Project
Records; validators, accepted response shapes, operations, schemas, model calls,
frontend production, and WebExtension behavior remain unchanged. G10B.1.6C then
splits each review item into a complete structural preflight followed by one exact
type-correct language/polarity value gate. Only mismatches at that second gate are
omitted locally and counted in private process memory; any structural defect still
rejects the stratum and atomically discards its pair. Collected pairs may contain
zero survivors. The shared direct/browser report core projects ordered count-only
omission warnings before pair, trust, and history warnings while keeping the
private count and rejected items out of canonical Source Records, model input,
report/history artifacts, regeneration descriptors, lineage, and Project Records.
Surviving Simplified-Chinese and cross-language review facts still pass through the
unchanged support thresholds and fact-local trust filter. Requests, projection
thresholds, schemas, operation/capability counts, prompts, model calls, frontend
production, and WebExtension production remain unchanged. G12.1–G12.3 separately
own the current immutable latest-five capture/reopen surface. Steam discovery/
auto-match, representative market evidence, non-game filtering, candidate source-
detail links, Wikidata detail, and additional live sources remain separately gated.

[Phase 6D-D0](igdb_real_data_product_checkpoint_protocol_planning.md) remains the
historical protocol authority that froze evaluation cases, call budgets,
credential governance, projected-metric retention, result taxonomy, stop
conditions, and cleanup. The later separately approved execution is closed by the
[Phase 6D-D1 result authority](igdb_real_data_product_checkpoint_result.md) as a
Valid Fail. D0 and D1 add no runtime node, endpoint, storage, job, provider,
fallback, source, evidence, analysis handoff, or diagram edge. The conceptual
flow below therefore starts with the shipped optional C1 helper, not a D1-
validated primary foundation.

[Phase 6B-B2](steam_store_html_name_lookup_experimental_spike_contract_planning.md)
selects **Outcome 2 — Hold Steam HTML Runtime Experiment** at moderate-high
confidence. Its disabled conceptual ownership boundary was React collection and
plain-text candidate display, a strict local FastAPI envelope, shared Python
identity validation and deterministic ordering, and one disposable Steam HTML
adapter with an exact host/path/query allowlist. B2 itself added no runtime node
or twelfth operation; later C1 uses only IGDB and adds no Steam HTML behavior.
B2 does not approve a generic crawler or connector framework, multi-source
adapters, a catalogue, index, cache, background work, persistence, or any live
Steam Store request.

```mermaid
flowchart TD
    SELECT["Planned: select the intended game"]
    ORCH["Planned research orchestration service"]
    ADAPTERS["Separately approved live source adapters"]
    PACKET["G1: checked-in bounded packet"]
    SOURCES["G1: validated Source Records, src-*"]
    EXTRACTOR["G1: fixture/OpenAI bounded fact extractor"]
    FACTS["G1: validated Structured Facts, fact-*"]
    EVIDENCE["G1: generalized relationship validation"]
    SYNTH["G1: fixture/OpenAI fixed-report synthesizer"]
    CLAIMS["G1: validated Report Claims, claim-*"]
    REPORT["G1: current-run Markdown/JSON report"]
    HISTORY["G12.1-G12.4B: latest-five history, private v2 scope, and same-scope rerun"]
    REFINE["Planned optional refinement / analyst override"]
    CURRENT["Existing analysis service: Examples, Custom, cmp-* / fb-*, schema 3c.3"]

    SELECT --> ORCH
    ORCH --> ADAPTERS
    ADAPTERS --> SOURCES
    PACKET --> SOURCES
    SOURCES --> EXTRACTOR
    EXTRACTOR --> FACTS
    FACTS --> EVIDENCE
    EVIDENCE --> SYNTH
    SYNTH --> CLAIMS
    CLAIMS --> REPORT
    REPORT --> HISTORY
    REPORT --> REFINE
    REFINE --> ORCH
    CURRENT -.-> SYNTH
```

Current and planned ownership remain thin at delivery edges:

- G2 keeps React and FastAPI thin over G1 for a checked-in, example-only current
  response. It adds no acquisition, orchestration, evidence, analysis, or history
  implementation.
- G4 keeps the same thin presenter and generic validated-material core while adding
  exactly one independent exact-ID IGDB source adapter/service. Its output is one-
  source, current-response-only and OpenAI-only after source cleanup; it adds no
  history, persistence, second source family, or new report schema.
- G8A.2 changes only the configured selected-profile extractor used by G4, G9B,
  and G9B.2. Its private exact-one-reference model shape is converted to the
  unchanged generic contract before shared validation; the checked-in G1/G2
  extractor remains multi-reference-capable.
- G9B adds one separate service that reuses the exact-ID IGDB lifecycle, then owns
  one fixed bounded Steam Store page transport/projection and the ordered two-source
  atomic handoff to the unchanged generic core. Its React binding is volatile and
  zero-request; its output is limited, current-response-only, and not representative
  market evidence. It adds no discovery, auto-match, fallback, persistence, history,
  broad orchestration, or new public report schema.
- G9B.1 adds no runtime node or edge and remains the historical decision-time
  authority for user-completed provider challenges and the prohibited CAPTCHA,
  Cookie/session, account, payment, automated-browser, proxy/region, and
  undocumented/third-party paths. Its manual-HTML-only preferred handoff is
  superseded by G9B.1.1.
- G9B.1.1 remains the historical planning authority that froze an explicit
  active-tab WebExtension as the primary bridge, Chrome and Edge first, React-
  mediated capsule transfer, and manual HTML as separately gated rather than a
  closure requirement. G9B.2 now implements that exact bounded local runtime: one
  sole eighteenth route, app-instance grant/pairing state, the Chromium production
  package and isolated offline harness, and no manual fallback. Firefox, Safari,
  extension-store distribution, deployment, and distributed pairing remain
  unimplemented.
- G9B.2.1 and G9B.2.2 are sequential bounded capture-semantic corrections. The
  first preserves candidate order/multiplicity and excludes parser-ignored
  subtrees; the second exactly aligns attribute emptiness and canonical-marker
  edge stripping with Python while preserving original values, ASCII-only
  internal tokenization, and complete-value OG comparison. They change no route,
  permission, capsule protocol, parser, pairing, React, report, privacy, retention,
  persistence, or history edge. G9B.2 semantic closure requires both corrections.
- G9B.3.1 is the later shared-parser compatibility correction. Direct raw HTML and
  browser capsules still converge on one `project_steam_store_html()` authority;
  exactly one first-nonempty `About This Game` heading is structural, later
  nonempty content headings are projected as ordered block lines, empty headings
  are inert, and missing/duplicate/pre-marker structures fail closed. It changes
  no source, request, route, capsule, permission, provider, report, persistence, or
  history edge.
- G10B adds a capability-isolated direct service and browser continuation over the
  same explicit identity binding. Exactly four bounded recent review strata feed a
  private multi-reference trust boundary and the unchanged generic report core;
  G9B/G9B.2 behavior, the WebExtension package, public report schema, retention,
  and history remain unchanged.
- G12.1 adds one independent backend-only immutable latest-five storage/service
  boundary. G12.2 appends capture status to seven selected-game public successes
  only after public projection, relationship checks, and the worst-case response
  cap; it exposes bounded no-store list/read/delete API projections. The optional
  report-history root is independent from Project Records. G12.3 owns the nested-
  lazy read-only Recent reports client, reopen, exact stored download, and confirmed
  delete UI. G12.4A adds strict private descriptors and metadata/lineage v2 for new
  saves while preserving exact v1 read/list/download/delete behavior. G12.4B adds
  the v2-only, single-use **Regenerate same scope** action with five direct family
  dispatches and two fresh browser re-handoffs. The four new routes/capabilities
  bring the exact inventory to 30/30 without changing existing report schemas.
- The future G0 UI collects game selection, starts or cancels generation, and
  presents progress, reports, evidence, history, and optional refinement; it does
  not create a second source, evidence, or analysis path.
- A planned research orchestration service owns research-object revision,
  bounded presets and budgets, cancellation, stage outcomes, and publication.
- Planned source adapters own source/domain allowlists, transport bounds,
  attribution, validation, and `src-*` projection; they do not create facts or
  reports by themselves.
- The shipped G1 fact-extraction boundary invokes its deterministic fixture or
  explicitly configured bounded OpenAI extractor and validates `fact-*` output
  against checked-in source provenance.
- The shipped G1 generalized validation boundary owns `src-*` → `fact-*` →
  `claim-*` relationships, citation resolution, conflicts, and insufficient-
  evidence states for the isolated automatic report.
- The shipped G1 report-synthesis boundary validates the fixed report contract and
  assembles cited current-run Markdown/JSON without filling missing facts from
  model memory.
- The shipped G12.1/G12.2 report-history service owns immutable publication,
  global latest-five eviction, capture, and bounded backend list/read/delete.
  G12.3 owns React browse/reopen/exact-download/delete; G12.4A owns the private
  descriptor plus v1/v2 metadata and lineage dispatch foundation. G12.4B owns
  single-use intent authority, exact request reconstruction, regeneration dispatch,
  browser-private parent context, and current-response React continuity.
- The existing analysis service remains authoritative during migration for
  Examples, Custom Analysis, normalized `cmp-*` / `fb-*`, deterministic analyzers,
  citation validation, and schema `3c.3` output.

Phase 6B-B4 historically formalized **Outcome 1 — Approve a Bounded Future
Implementation Slice** at moderate-high confidence. Phase 6C-C1 then made
`POST /api/game-identities/resolve` the twelfth operation, and E3 made the
separately explicit Wikidata route the thirteenth. E5 added no route: it migrated
that Wikidata route to lightweight one-call discovery and made React own the then-
current explicit progressive fan-out over both existing routes. G11D later
superseded that delivery-time ownership with one backend provider-neutral aggregate
Search for the ordinary route. G2 later
adds only the separate fourteenth and fifteenth checked-in automatic-report
example operations. G4's selected IGDB game-profile run is the sole sixteenth;
G9B's explicitly bound IGDB + Steam Store limited-report run is the sole
seventeenth, G9B.2's user-page begin/submit/cancel route is the sole eighteenth,
G10B's direct bilingual player-feedback run is the sole nineteenth, and its
capability-isolated user-page route is the sole twentieth.
All are independent from and do not alter either identity route.

C1 follows B4 Route B. Manual Intake issues one explicit action through the
strict envelope to shared Python `IdentityResolverService`, one explicit
`IgdbIdentityAdapter`, and fixed Twitch/IGDB transport. Model D owns one request-
scoped token: acquire, immediately validate, perform exactly one IGDB query,
successfully revoke, discard, then atomically publish. React receives no
credential or token. `GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET` are
backend-only; missing values disable only the identity operation.

The current routes add no generic framework, adapter registry, automatic fallback,
cross-provider truth winner, identity persistence, source acquisition, accepted
evidence, analysis input, browser draft content, Project Records, D1, report/export,
public schema, provider/analyzer change, catalogue, index, cache, or background
work. Historical E5 progressive React fan-out remains delivery-time truth; the
ordinary route now uses the bounded G11D backend aggregate without widening the
underlying identity-provider query or transport contracts.

G0 supersedes B0 only as the future north-star and architecture-direction
authority. B0 remains historical authority for the earlier guided-autonomy
sequence, review checkpoints, rationale, baseline, and time-scoped boundaries.
G0's broader LLM roles remain bounded fact extraction, report synthesis, and
optional relevance assistance. G1 implements only the first two roles over one
checked-in packet with an explicit per-run research-report model configuration;
it selects no repository-wide model and adds no relevance, acquisition, or
orchestration role. Current-analysis OpenAI authority remains competitor-summary
only.

G0's bounded latest-five history direction is now partially implemented by
G12.1-G12.3 for the seven eligible selected-game families. G12.4A adds a private
same-scope descriptor and versioned metadata foundation for new saves while exact
v1 bundles remain readable. G12.4B implements only the explicit v2 same-scope
regeneration action; it creates a new report and never edits scope or the parent.
Current Project Records remain metadata-only by default with the narrow D1 opt-in
decision projection; they do not store full reports, expose automatic-report
history endpoints, or perform its eviction. Arbitrary refinement, an additional
retention rule, storage migration, or another API operation still requires
separate approval.

## Phase 6G-G11 staged boundary — G11A through G11D implemented

[Phase 6G-G11](provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md)
remains planning authority for the staged game-first identity family. G11A first
introduced one isolated technical-preview aggregate; G11B/G11B.1 and G11C/G11C.1
added the profile/report seams. G11D now owns the ordinary provider-neutral route:
one aggregate Search, one selected identity, and IGDB-only, Wikidata-only, or
combined profile dispatch. G12.4B later brought the API to exactly thirty operations.

The implemented current ownership is:

```text
bounded IGDB and Wikidata identity services
→ backend-owned strict ProviderIdentityRecord normalization
→ deterministic, non-destructive GameIdentityMatch aggregation
→ React game-match presentation and explicit selection
→ volatile SelectedGameIdentity with exact source membership and revision
→ separately explicit report-source reacquisition and validation
```

The implemented G11A aggregator preserves every normalized original provider record and
its provider order, owns hard matches/conflicts, isolates partial-provider
failure, and publishes selectable matches only after configured providers are
terminal or the overall deadline expires. Preview-local React owns presentation, original-
record expansion, focus, and explicit selection; it does not create identity
truth or evidence. G11A executes zero agent/LLM calls and includes no assistance
interface; any later assistance remains separately gated.

The G11A selected identity is user-confirmed volatile scope, not a Source Record or
accepted evidence. Report generation must reacquire each exact selected provider
entity through a bounded report adapter, validate it independently, and then
publish source-local facts, attribution, visible conflicts, and coverage. Search
labels, descriptions, candidate links, and other discovery metadata do not cross
that report-source boundary.

The delivery history and current follow-through are:

- At G11A delivery, its backend aggregation operation, normalized records, unified
  presentation, and volatile selection were isolated in a technical preview. G11D
  later moved that owner into the ordinary route without changing the operation.
- G11B implements one exact-QID, allowlisted, deterministic Wikidata profile source
  and Wikidata-only current-response profile report after official transport and
  property review. It reuses the shared report presenter and adds no combined
  conflict orchestration.
- G11B.1 adds at most one same-source labels-only batch for the first 32 stable
  unique linked QIDs. Requested-language, English, then QID fallback preserves
  exact QIDs and entity URLs; optional-stage failure keeps the validated primary
  projection. The composite remains one community-maintained Source Record and
  creates no independent triangulation, model input, operation, or schema field.
- [G11C](phase_6g_g11c_combined_igdb_wikidata_conflict_aware_report_foundation_contract.md)
  implements stateless selected-match binding, fresh exact-ID IGDB then exact-QID
  Wikidata source-local revalidation, ordinary-failure one-source partial
  publication, and at most three complete-representation deterministic
  unresolved-difference groups. It keeps both sources separate and adds no Steam
  migration or primary-route cutover.
- [G11C.1](phase_6g_g11c_1_technical_preview_report_handoff_and_selection_invalidation_closure.md)
  adds no operation or source. The Advanced preview locally derives the exact
  existing G4 request for a selectable IGDB-only match and reuses the shared
  report presenter. Only the combined operation's current
  `source_identity_mismatch` clears its volatile selection, aggregate result,
  report, and inspectors and returns focus to Resolve; ordinary failures preserve
  continuity and one-source partial responses remain successful publications.
- [G11C.2](phase_6g_g11c_2_combined_report_outer_markdown_hostile_text_escaping_hardening.md)
  makes the G11C API projection and outer-render boundary the sole owner of
  context-specific table-cell literal escaping and balanced inline-code spans.
  Source validation and every public JSON field retain validated original values;
  only the G11C-owned outer Markdown prefix is escaped. The nested automatic-
  report Markdown, shared report core, source acquisition, comparison, provider,
  schema, current-response behavior, and modular-monolith seams are unchanged.

G11A, G11B, G11C, G11C.1, and G11C.2 are implemented only to their named runtime
contracts. [G11D](phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
now makes that provider-neutral aggregate plus one volatile selected identity the
ordinary `Research a game` owner. The same owner dispatches existing IGDB-only,
Wikidata-only, and combined profile operations. A separate volatile binding may
attach an exact IGDB member to the existing Steam-backed operation; mismatched
Steam identity invalidates only that binding, while fresh profile-source identity
mismatch invalidates the whole selection. Advanced diagnostics are read-only,
exact-ID IGDB compatibility is state-isolated, and explicit Manual research
handoff carries only title plus a local scope revision. At G11D delivery, the API
had exactly twenty-three operations and health had exactly twenty-two
capabilities. G12.1–G12.5 later shipped automatic-report history and same-scope
regeneration without changing the public report schemas, bringing the current
inventory to 30/30. A third source, Wikidata-only Steam attachment, true three-
source reports, and agent assistance remain separately gated.

## Future boundaries and history

The following remain outside the current architecture: live scraping, source
acquisition, or arbitrary URL fetching beyond A1's single fixed public Steam News
method; G4/G9B/G10B exact-ID IGDB game-profile acquisition; G9B/G10B's fixed
explicitly bound Steam Store product-page GET; G10B's four fixed recent English/
Simplified-Chinese Steam User Reviews requests; and G11B/G11B.1's one exact-QID
Wikidata game-profile request plus at most one bounded same-source labels-only
batch. Identity-provider calls beyond C1's fixed Twitch
authentication and IGDB `games` path plus E5's one fixed Wikidata
`wbsearchentities` request also remain outside; G11A reuses those existing bounded
identity services and changes no provider query or transport. G9B.2 adds no
accepted-page backend fetch and only accepts one paired bounded browser capsule
after the exact redirect. Steam search/discovery/auto-match/fallback, manual HTML
fallback, Firefox/Safari packages, extension-store distribution, crawlers,
candidate-URL following, freshness, source scoring, candidate registries,
runtime review queues, packet import, arbitrary React project editing, saved-file
recovery, scope-changing or bulk saved-record rerun, CLI load/rerun, durable general
run history, full generated report snapshots, copied raw inputs, decision edit/
resave/history, cross-run matching or inheritance, comparison, historical or multi-
record analyst decision export, backend/API operations beyond the current thirty,
generated clients, auth, Docker, deployment, background jobs, multi-user features,
any additional live automatic-report source, broader player-review/competitor/market/
recent-announcement collection, analyzer or accepted-evidence expansion, arbitrary
report refinement, retention beyond the global latest five, and report/schema
changes beyond the current isolated contracts.

Under G15, OpenCritic, IsThereAnyDeal, and Gamalytic are conditional selected
pre-v1.0 source targets. Each still requires an independent method, identity,
commercial-use, attribution, caching/retention, offline, runtime, live-acceptance,
and exit-strategy decision before inclusion. Auth0 Customer Identity Cloud and
public verified-email self-registration are planning-selected by G16H; G16J
freezes the four-part authentication-database sequence, G16K implements only
AuthDB-1 at `g16j0005`, G16L freezes the split AuthDB-2A contract, and G16M
implements only that uncomposed database/persistence foundation at current
`g16l0006`. G16N freezes `g16n0007` for the hard-cap, no-eviction first
AuthDB-2B sub-slice, and G16O later implements exactly that uncomposed foundation.
G16P later freezes future `g16p0008` for in-place stable least-recently-seen
count-ten eviction, and G16Q implements exactly that uncomposed foundation at
current database head `g16p0008`. G16R later splits AuthDB-3 into three
bounded slices and freezes only future `g16r0009` for 3A touch/idle-refresh/
current-revocation planning; it creates no runtime. G16R.1 later corrects the
two future audit rows to exact `auth0` without changing the provider constraint,
mapping, inventory, or runtime graph. Authentication composition, AuthDB-3/4,
report/project PostgreSQL persistence,
filesystem migration, hosted deployment, and all three sources remain
unimplemented. The current local runtime is unchanged.

Future work must arrive through separately approved bounded slices and keep
delivery layers thin over shared services. Planning references include the
[current Phase 6G-G15 product and operating-model authority](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md),
[the G16J authentication-database first-slice contract](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md),
[the G16L verified-activation first-sub-slice contract](phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md),
[the G16N existing-binding hard-cap first-sub-slice contract](phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md),
[the G16O existing-binding hard-cap implementation](phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md),
[the G16P stable least-recently-seen eviction contract](phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md),
the [historical Phase 6G-G13 decision](phase_6g_g13_v1_0_product_scope_local_first_operating_model_and_post_v1_hosted_postgresql_direction_freeze.md),
the [predecessor Phase 6G-G0 product north star](game_name_to_automatic_research_report_north_star_rebaseline_planning.md),
[historical Phase 6B-B0 guided-autonomy boundary](game_name_first_product_north_star_autonomous_research_boundary_planning.md),
[Phase 6B-B4 IGDB identity-only runtime-approval authority](igdb_identity_only_resolver_runtime_approval_planning.md),
[Phase 6B-B2 held Steam HTML experimental contract](steam_store_html_name_lookup_experimental_spike_contract_planning.md),
[backend/API boundary](backend_api_boundary_planning.md),
[Backend API / React contract boundary](backend_api_react_contract_boundary_planning.md),
[source-intake index](source_intake_planning_index.md),
[historical G9B.1 age-gate compatibility decision](phase_6g_g9b_1_steam_age_gate_redirect_classification_and_compatibility_decision.md),
[current G9B.1.1 browser-assisted handoff amendment](phase_6g_g9b_1_1_browser_assisted_steam_page_handoff_authority_amendment.md), and
[persistence/productization checkpoint](post_c3_persistence_productization_decision.md).
Historical implementation chronology belongs in
[the milestone history](history/milestone_history.md).

`v0.5-portfolio-demo` remains the historical Phase 2 portfolio release and
does not contain Phase 4C, the local-only FastAPI delivery wrapper, React, or
C10B.

## G16Q implemented eviction foundation

[G16Q](phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
implements G16P's exact `g16p0008` contract as an uncomposed child of
`g16n0007`. The same canonical sign-in function owns stable count-ten eviction,
neutral terminal-event ownership, and v1/v2 replay. PostgreSQL remains
disconnected from the filesystem-backed 30/30 application; AuthDB-3/4, Auth0,
BFF and React account/session UX remain future.

## G16R AuthDB-3 decomposition and first contract

[G16R](phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
selects the three-slice AuthDB-3 decomposition and freezes only future
`g16r0009` for current-session touch, five-minute-coalesced 12-hour idle
refresh under the absolute ceiling, and local current-session revocation. The
future functions share G16Q's per-user session-set lock domain and preserve the
25-policy matrix. Rotation and own-session inventory/set revocation remain
separate deferred slices. G16R adds no runtime; AuthDB-3/4, provider-neutral
services, Auth0, BFF and React account/session UX remain future.

[G16R.1](phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime_readiness_alignment.md)
corrects only the future `session_touched` and `session_revoked` rows to exact
`provider_alias = 'auth0'`. That bounded value identifies the selected provider
family bound to the application session/account context; it does not represent
an Auth0 request or provider-authored event. The `TEXT NOT NULL` column,
non-null mapping, `ck_security_audit_events_provider`, five-constraint rebuild
set, and all inventory values remain exact. G16R.1 adds no runtime node.

## G16S current-session lifecycle foundation — implemented, uncomposed

[G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
advances the single database head to `g16r0009` and implements two hardened
auth function-gateway operations: five-minute-coalesced current-session touch
with 12-hour idle refresh capped by absolute expiry, and local current-session
revocation with `user_logout`. Both reuse G16Q's per-user session-set lock and
write exact `provider_alias = 'auth0'` audit rows only for persisted mutations.
The 25 FORCE-RLS policies and all current application edges are unchanged.
There is deliberately no edge from FastAPI to the auth Session family and no
React, Auth0, Cookie, CSRF, or provider-network node.

## G16U application-session rotation foundation — implemented, uncomposed

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
advances the single database head to `g16t0010` and implements one hardened auth
function-gateway operation for in-place same-row application-session rotation.
It preserves the session UUID and active count, replaces only the digest and
four bounded lifecycle/metadata values, increments the server-owned counter,
provides no old-digest grace or replay reconstruction, and appends exact
`session_rotated` with `provider_alias = 'auth0'`. G16Q capacity/eviction and
G16S touch/revoke share the per-user session-set lock domain. The graph adds no
FastAPI, React, Auth0, Cookie, CSRF, or provider-network edge. AuthDB-3C and
AuthDB-4 remain future.

## G16V owner-session management contract — Closed planning

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
closes the AuthDB-3C planning node. It freezes linear child `g16v0011` over
implemented `g16t0010`, one authenticated owner-context read edge for a safe
active-session summary, a later service-derived current marker, and two auth
function-gateway mutation edges for revoke-one-other and revoke-all.

## G16W owner-session management foundation — implemented, uncomposed

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
advances the single database head to `g16v0011` and implements the G16V
persistence edges. The authenticated read edge projects only session UUID and
bounded timestamps/browser/OS families, uses the active owner predicate and
stable ordering, and fails closed at an eleventh row. Authenticated direct
session access is narrowed to eight safe SELECT columns with zero UPDATE.
Revoke-one-other and revoke-all use two hardened auth function-gateway edges,
the shared session-set lock, exact Auth0-labelled audits, and zero policy delta.
No edge is added from FastAPI, React, Auth0, Cookie, CSRF, or provider network.
The current-marker service and AuthDB-4 remain future; the source-method track
stays parallel.

## G16X provider-neutral session-security contract — Closed planning

[G16X](phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md)
closes planning only for Outcome B's three-slice provider-neutral service
decomposition. The AuthDB-3 persistence/database family is Closed and remains
implemented but uncomposed at `g16v0011`. SessionSvc-1 is the exact first future
runtime candidate for opaque token/keyring/digest/advisory-key derivation,
current-session proof, one touch transaction, and a safe context. SessionSvc-2
separately owns future session-bound CSRF and the same-origin mutation guard.
SessionSvc-3 separately owns future inventory/current-marker, rotation, logout,
revoke-one, and revoke-all application orchestration. All three runtimes remain
unapproved, unimplemented, and not started.

The selected-future dependency graph is:

```mermaid
flowchart LR
    DB3["AuthDB-3 persistence<br/>Closed / uncomposed"] --> S1["SessionSvc-1<br/>future / unimplemented"]
    S1 --> S2["SessionSvc-2 CSRF<br/>future / unimplemented"]
    S2 --> S3["SessionSvc-3 lifecycle<br/>future / unimplemented"]
    S2 --> OIDC["OIDC Core<br/>future / unimplemented"]
    OIDC --> AUTH0["Auth0 adapter/configuration<br/>future / unconfigured"]
    AUTH0 --> BFF["FastAPI BFF<br/>future / uncomposed"]
    S3 --> BFF
    BFF --> UX["React account/session UX<br/>future / unimplemented"]
    A4["AuthDB-4<br/>separate future track"] -. "planning may proceed in parallel" .-> S1
```

This future graph adds no edge to the current application graph. FastAPI still
constructs no PostgreSQL Engine/Session/UoW, performs no Cookie or CSRF work,
and exposes no authentication or session route. The current application remains
filesystem-backed and PostgreSQL-uncomposed at 30 operations and 30 health
capabilities.

## G16Y SessionSvc-1 foundation — implemented, uncomposed

[G16Y](phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md)
implements only the first G16X service slice. The new provider-neutral Python
package owns strict opaque `s1` token parsing/issuance, a one-active/two-retiring
HMAC keyring, exact session digests, deterministic advisory-key serialization,
request-scoped secret records, a closed safe session context, and one ordered
pre-auth-read/auth-function-only current-session touch flow. It reuses existing
AuthDB-3 ports and UoWs without altering persistence or database state.

```mermaid
flowchart LR
    DB3["AuthDB-3 persistence<br/>Closed / implemented / uncomposed"] --> S1["G16Y SessionSvc-1<br/>implemented / accepted / uncomposed"]
    S1 --> S2["SessionSvc-2 CSRF<br/>future / unimplemented"]
    S2 --> S3["SessionSvc-3 lifecycle<br/>future / unimplemented"]
    S2 --> OIDC["OIDC Core / Auth0<br/>future / unconfigured"]
    S3 --> BFF["FastAPI BFF<br/>future / uncomposed"]
    OIDC --> BFF
    BFF --> UX["React account/session UX<br/>future / unimplemented"]
    A4["AuthDB-4<br/>future"] -. "separate track" .-> S1
```

There is deliberately no edge from G16Y to the current FastAPI graph. FastAPI
still creates no PostgreSQL Engine/Session/UoW, uses no authentication Cookie or
CSRF mechanism, and exposes no authentication/session route. The application
remains filesystem-backed and PostgreSQL-uncomposed at exact 30/30.

## G16Z selected-future SessionSvc-2 split — planning only

[G16Z](phase_6g_g16z_session_svc_2_contract_freeze.md)
selects Outcome B and further decomposes only the future SessionSvc-2 node. The
selected-future graph is now:

```mermaid
flowchart LR
    DB3["AuthDB-3 persistence<br/>Closed / implemented / uncomposed"] --> S1["G16Y SessionSvc-1<br/>implemented / accepted / uncomposed"]
    S1 --> S2A["SessionSvc-2A proof + CSRF bootstrap<br/>future / unapproved"]
    S2A --> S2B["SessionSvc-2B same-origin guard<br/>future / unapproved"]
    S2B --> BFF["FastAPI BFF<br/>future / uncomposed"]
    OIDC["OIDC Core + Auth0<br/>future / unconfigured"] --> BFF
    BFF --> UX["React account/session UX<br/>future / unimplemented"]
    S1 --> S3["SessionSvc-3 lifecycle<br/>future / unapproved"]
    A4["AuthDB-4<br/>future"] -. "separate planning track" .-> S2A
```

This is a selected-future graph only. It adds no edge to the current application
graph. SessionSvc-2A and SessionSvc-2B remain unapproved, unimplemented, and not
started; current FastAPI remains filesystem-backed, PostgreSQL-uncomposed, and
exact 30/30 with no authentication Cookie or CSRF enforcement.

## G17A implemented SessionSvc-2A boundary

[G17A](phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
implements and accepts only SessionSvc-2A while preserving the current
application graph:

```mermaid
flowchart LR
    DB3["AuthDB-3<br/>implemented / uncomposed"] --> S1["G16Y SessionSvc-1<br/>implemented / uncomposed"]
    S1 --> S2A["G17A SessionSvc-2A proof + CSRF bootstrap<br/>implemented / uncomposed"]
    S2A --> S2B["SessionSvc-2B same-origin guard<br/>future"]
    S1 --> S3["SessionSvc-3 lifecycle<br/>future"]
    S2B --> BFF["FastAPI BFF<br/>future / uncomposed"]
    OIDC["OIDC Core + Auth0<br/>future / unconfigured"] --> BFF
    BFF --> UX["React account/session UX<br/>future / unimplemented"]
```

There is deliberately no edge from G17A to the current FastAPI graph. FastAPI
constructs no CSRF keyring or bootstrap service, reads no CSRF key, opens no
PostgreSQL connection, runs no migration, and exposes no authentication/CSRF
route. The current application remains filesystem-backed and
PostgreSQL-uncomposed at exact 30/30.

## G17B frozen SessionSvc-2B contract boundary

[G17B](phase_6g_g17b_session_svc_2b_contract_freeze.md) selects one bounded
future `mutation_guard.py`: strict metadata preflight precedes one private
current-session proof resolution, and only an authenticated result reaches one
guard clock read and one private c1 verification. Safe methods do no session
work; denied mutations return no authenticated context. This is a docs-only
contract freeze with no new edge to the current FastAPI graph. SessionSvc-2B
runtime and all BFF/Cookie/browser composition remain future; current 30/30 is
unchanged.

## G17C implemented SessionSvc-2B boundary

[G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md) implements
and accepts the frozen provider-neutral guard without adding an edge to the
current FastAPI application graph:

```mermaid
flowchart LR
    DB3["AuthDB-3<br/>implemented / uncomposed"] --> S1["G16Y SessionSvc-1<br/>implemented / uncomposed"]
    S1 --> S2A["G17A SessionSvc-2A proof + c1 bootstrap<br/>implemented / uncomposed"]
    S2A --> S2B["G17C SessionSvc-2B mutation guard<br/>implemented / uncomposed"]
    S1 --> S3["SessionSvc-3 lifecycle<br/>future"]
    S2B --> BFF["FastAPI BFF<br/>future / uncomposed"]
    OIDC["OIDC Core + Auth0<br/>future / unconfigured"] --> BFF
    BFF --> UX["React account/session UX<br/>future / unimplemented"]
```

The guard owns request-policy authorization only. Current FastAPI imports and
constructs none of SessionSvc-1/2A/2B, so there is no authentication Cookie,
browser mutation enforcement, or complete browser CSRF protection. The current
application remains filesystem-backed and PostgreSQL-uncomposed at exact 30/30;
database head `g16v0011` and its catalog remain unchanged.

## G17D frozen SessionSvc-3 decomposition

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) selects three bounded
future SessionSvc-3 runtimes without adding an edge to the current application:

```mermaid
flowchart LR
    DB3["AuthDB-3<br/>implemented / uncomposed"] --> S1["G16Y SessionSvc-1<br/>implemented / uncomposed"]
    S1 --> S2A["G17A SessionSvc-2A<br/>implemented / uncomposed"]
    S2A --> S2B["G17C SessionSvc-2B<br/>implemented / uncomposed"]
    S1 --> S3A["G17E SessionSvc-3A inventory<br/>implemented / uncomposed"]
    S2B --> S3B["3B rotation<br/>future"]
    S2B --> S3C["3C revocations<br/>future"]
    S3A --> BFF["FastAPI BFF<br/>future"]
    S3B --> BFF
    S3C --> BFF
    OIDC["OIDC Core + Auth0<br/>future"] --> BFF
    BFF --> UX["React account/session UX<br/>future"]
```

3A uses one public current-session resolution and one owner-bound authenticated
read UoW, explicitly rolls the successful read back, and publishes inventory
only with exactly one current marker. 3B/3C remain descriptive future mutation
boundaries over one guard-owned private material path; proof/digest stay private.
Future transport owns typed safe browser classification and 3B alone maps it to
the existing persistence metadata contract. G17D creates no runtime or
composition. G17E later implements only the S1-to-S3A foundation: it calls the
public resolver once, uses an independent inventory observation and one owner-
bound read UoW, explicitly rolls a successful read back, closes the UoW, and
only then validates/project summaries in the existing stable order with exactly
one current marker. CurrentSessionService may retain its existing touch;
SessionSvc-3A adds no inventory-owned mutation, commit, or audit. No edge from
S3A to current FastAPI exists. Database head `g16v0011`, its catalog, and the
filesystem-backed current 30/30 application remain unchanged.

## G17F frozen SessionSvc-3B rotation contract

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) exactizes the
previously descriptive rotation boundary without adding a current application
edge:

```mermaid
flowchart LR
    GUARD["G17C guard + future private material<br/>implemented base / future extension"] --> ROT["G17G SessionSvc-3B<br/>reserved / unapproved"]
    TOKEN["Existing s1 codec<br/>fresh secret + digest"] --> ROT
    PG["Existing g16v0011 rotation function<br/>function-only auth UoW"] --> ROT
    META["SafeBrowserClientMetadata<br/>future shared value"] --> ROT
    ROT --> INTENT["Replacement Cookie/c1 intent<br/>future Python value"]
    INTENT --> BFF["FastAPI BFF transport<br/>future / uncomposed"]
```

The future service validates exact codec identity and the complete
`created <= last_seen <= observed < idle <= absolute` relationship before
credential generation. Known guard invalidity clears the Cookie. Generic
rotation `unavailable` retains it because the locked row may have received a
later lawful touch; no second resolution or lifecycle oracle is added. Commit
ambiguity or known commit followed by close failure requires reauthentication
and clear intent. G17F itself is documentation only: current database head,
30/30 FastAPI graph, SessionSvc-3A runtime, and all browser transport remain
unchanged.

## G17H frozen SessionSvc-3C revocation contract

[G17H](phase_6g_g17h_session_revocation_contract_freeze.md) exactizes the
remaining revocation node without adding a current application edge:

```mermaid
flowchart LR
    GUARD["Existing private guard material<br/>one authorization execution"] --> REV["Future G17I SessionSvc-3C<br/>reserved / unapproved"]
    LOCK["Existing user-session-set lock"] --> REV
    PG["Existing current / one-other / all functions<br/>one auth UoW per operation"] --> REV
    REV --> LOCAL["Operation-specific result<br/>CookieDisposition"]
    LOCAL --> BFF["FastAPI BFF + provider logout<br/>future / outside DB transaction"]
```

The future service validates
`created <= last_seen <= observed < idle <= absolute`, derives the actor lock
before one event UUID, and calls exactly one existing persistence operation.
Current/all success clears; one-other success retains. Generic unavailable
retains without target or lifecycle oracle. Commit/close ambiguity clears and
requires reauthentication only when the current session may have been revoked;
one-other ambiguity retains. Provider logout is later BFF/OIDC/Auth0 ownership
after local commit. G17H is documentation only: the current 30/30 filesystem-
backed application, database, Python surface, and browser transport are unchanged.

## Later G17I runtime relationship

G17I separately implements G17H's frozen SessionSvc-3C application-service
boundary. One exact mutation-guard material execution supplies the already-
resolved context, digest, and observation; the service then validates the full
temporal relation, derives the actor lock before the event UUID, and calls one
existing current/one-other/all persistence function in one auth UoW. Current and
all postcommit ambiguity clear and require reauthentication, while one-other
retains and remains generically unavailable. The no-oracle and provider-logout
separation remain exact. This is an uncomposed backend foundation with no route,
transport, provider, schema, or 30/30 application change.

## Phase 6G-G17K provider-neutral initiation runtime

G17K implements only the first G17J OIDC Core runtime. A caller-supplied,
immutable provider configuration and a closed ordinary sign-in/sign-up request
enter `OidcAuthorizationInitiationService`. The service snapshots independent
transaction-HMAC and PKCE-sealing keyrings, creates short-lived material, and
calls the existing AuthDB-1 create function once in one auth unit of work.

```mermaid
flowchart LR
    CALLER["future BFF / not composed"] --> INIT["OIDC initiation service"]
    INIT --> TX["K2 + HMAC + PKCE/AES-GCM"]
    INIT --> AUTHDB["existing AuthDB-1 create"]
    INIT --> AR["private authorization-request intent"]
    INIT --> CI["private transaction-Cookie intent"]
    AR --> STOP["no current HTTP/provider boundary"]
    CI --> STOP
```

The K2 wire is `t1.<bundle-id>.<raw-handle-wire>` (55 ASCII characters).
Provider-facing state and nonce are canonical base64url strings; only their
domain-separated HMAC-SHA-256 digests are stored. The 32-byte PKCE verifier is
sealed in one 61-byte AES-256-GCM envelope with canonical length-prefixed AAD.
Both keyring retirement deadlines are exclusive at ten minutes. No route,
actual Cookie/header, discovery, JWKS, token exchange, JWT validation, callback,
Auth0 adapter, migration, or application PostgreSQL composition is introduced.

## Phase 6G-G17M provider-neutral protocol-metadata runtime

G17M implements G17L Runtime 2A as an uncomposed direct-module foundation.
Strict JSON feeds a Cookie-isolated bounded HTTPX wrapper; exact-origin discovery
and validator-aware per-resource caches produce validated metadata and bounded
local RSA projections; pure authorization adaptation then returns an ordered
redirect intent rather than a URL or HTTP response.

```mermaid
flowchart LR
    CALLER["future explicit caller / not composed"] --> FACADE["OIDC protocol adapter"]
    FACADE --> HTTP["Cookie-isolated bounded HTTPX"]
    HTTP --> DISC["discovery cache + validation"]
    DISC --> JWKS["JWKS cache + bounded RSA selection"]
    DISC --> ADAPT["typed authorization adaptation"]
    ADAPT --> INTENT["endpoint + ordered parameter intent"]
    INTENT --> STOP["no current URL / 303 / Cookie header"]
```

Origin policy admits only an immutable one-to-four exact canonical HTTPS-origin
set. The runtime performs no DNS precheck and claims no DNS pinning or production
SSRF certification. Cache deadlines are monotonic, HTTP dates use aware UTC,
freshness is capped at six hours with a five-minute fallback, and stale entries
are never returned. ETag/Last-Modified, valid 304 reuse, cancellation-safe
single-flight, unknown-`kid` forced refresh, and 2,048..8,192-bit local RSA
policy are bounded. The application does not construct this adapter: there is no
route, actual redirect/Cookie transport, token exchange, JWT validation, Auth0
adapter, database change, or filesystem-backed 30/30 composition change.

## Phase 6G-G17N provider-neutral token-validation runtime

G17N implements G17L Runtime 2B by extending the same uncomposed protocol
adapter. Full-protocol construction injects one immutable confidential-client
credential and one pure claim policy; metadata-only G17M construction remains
lawful and cannot exchange a code.

```mermaid
flowchart LR
    CALLER["future explicit caller / not composed"] --> ADAPTER["G17M/G17N protocol adapter"]
    ADAPTER --> DISC["one captured discovery snapshot"]
    DISC --> TOKEN["one confidential token POST"]
    TOKEN --> STRICT["strict JSON + compact-JWS parse"]
    STRICT --> JWKS["validated local JWK selection"]
    JWKS --> RS256["one fixed-RS256 PyJWT verification"]
    RS256 --> CLAIMS["standard/hash validation"]
    CLAIMS --> POLICY["deep-frozen provider policy"]
    POLICY --> RESULT["redacted four-field claims result"]
    RESULT --> STOP["no callback / Cookie / AuthDB handoff"]
```

The token request uses independently form-encoded client identity and secret in
one bounded Basic header; the secret is never a form field. Strict repository
JSON remains semantic authority and must exactly match PyJWT's verified header,
payload, and signature. Only local validated RSA material and exactly RS256 are
accepted. Issuer, one trusted audience, optional `azp`, NumericDate bounds,
255-ASCII subject, E2 raw verified email, N2 nonce shape, optional `auth_time`/
`amr`, and present `at_hash`/`c_hash` are validated before the policy sees a
deep-frozen payload. Runtime 2B remains direct-module-only, uncomposed, and not
user-facing. It adds no current API edge, database edge, provider configuration,
actual redirect/Cookie/header transport, callback consume, nonce-digest binding,
Auth0 provisioning, or change to the filesystem-backed 30/30 application.

## Phase 6G-G17O provider-neutral callback contract

[G17O](phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md) closes
G17N.1 as Pass and freezes one future Runtime-3 application-service state
machine. The callback consumes the AuthDB-1 attempt and commits/closes before
PKCE unseal or provider work; the code branch performs at most one Runtime-2
exchange and proves nonce with the same K2 bundle, while the provider-error
branch performs zero exchange. T1 clears the transaction Cookie on every
terminal result, F1 maps configuration unavailable to the existing
`provider_unavailable` bucket, and Runtime 4 retains normalization, lookup,
AuthDB-2 mutation, and session issuance.

```mermaid
flowchart LR
    R1["OIDC Runtime 1<br/>implemented / accepted / uncomposed"] --> R3["OIDC Runtime 3<br/>implemented / accepted<br/>uncomposed<br/>not user-facing"]
    R2["OIDC Runtime 2A/2B<br/>implemented / accepted / uncomposed"] --> R3
    DB1["AuthDB-1 create/consume/failure<br/>implemented / accepted / uncomposed"] --> R3
    R3 --> H["Private transaction-bound handoff<br/>request-local only"]
    H --> R4["G17Q Runtime-4 contract<br/>frozen"]
    R4 --> R4A["G17R Runtime-4A<br/>implemented / accepted<br/>uncomposed / not user-facing"]
    R4A --> R4B["G17S Runtime-4B<br/>implemented / accepted<br/>uncomposed / not user-facing"]
    R4B --> AB["Auth0 adapter and FastAPI BFF<br/>future"]
```

G17P implements and accepts Runtime 3; G17Q freezes the handoff contract; G17R
implements the pure Runtime-4A node; and G17S implements the Runtime-4B handoff
application service. Every implemented node is still uncomposed and not
user-facing. The Auth0/provider and BFF node remains future only. No current
FastAPI/application-graph edge imports, constructs, calls, or transports Runtime
3 or Runtime 4.

## G17Q Runtime-4 dependency boundary

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
selects Outcome B. [G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
now supplies a homogeneous, versioned
verified-email normalization profile and dedicated auth-mutation HMAC/canonical
builders. G17S consumes only that accepted pure surface plus the existing
private Runtime-3 handoff, pre-auth resolver/UoW, session-token codec, and
AuthDB-2 UoW. It performs one read-only pre-auth transaction followed by at most
one non-overlapping mutation transaction. G17R and G17S are implemented and
accepted but remain uncomposed and not user-facing. Auth0/provider and BFF
composition remains future.

## G17T selected Auth0 composition graph

[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
records G17S closure and the provider-specific contract.
[G17AH](phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
now governs release-critical dependencies and the declared
gmi_v1_restricted_auth0_provisioning_v1 profile:

```text
accepted Runtime/SessionSvc/G17U/Action interfaces + synthetic configuration
→ separately approved offline BFF contract/runtime/tests → React
actual W3 inputs + restricted profile + deployment safety
→ W4 configuration → W5 readback → W6/W7 real provider-only 6a
implemented BFF/React + accepted actual target → real browser/session 6b
production zero-user W8 + applicable W4–W8/6a/6b/data/recovery/Release gates
→ separately authorized production activation
```

P1/A1/C1/T1/I1/S1/L1/M5 preserve existing protocol, strict Action claim, three
tenants, permanent production issuer, quiesced rotation, local logout and hybrid
IaC/readback. D2 permits offline BFF/React before W8; W8 still gates production
cutover/accounts. Generic proof expansion is paused; incomplete Full L3 retains
research meaning, not a universal development/release predecessor. Actual
v1.0 Auth0 Deployment Acceptance retains allowlist, secret/state custody,
configuration/Action readback, failure/recovery, application security and
production operations; documentation does not implement enforcement.

At its decision point, G17AH selected owner-isolated PostgreSQL Report History
foundation under G16A from the historical `g16v0011` checkpoint.
[G17AI](phase_6g_g17ai_pg_report_history_foundation.md) implements that separately
approved foundation as linear child `g17ai0012`: two adapter-private mappings on
the existing shared metadata, 30 report columns and eight artifact columns,
owner-composite keys, bounded projections, canonical BYTEA storage, six new
command-specific policies and ENABLE/FORCE RLS. The authenticated runtime has
SELECT/INSERT/DELETE only; controlled downgrade refuses any nonempty new table.
That historical checkpoint has twelve revisions, eight business tables,
107 columns, 36 indexes, 31 policies and thirteen production functions.

[G17AJ](phase_6g_g17aj_pg_report_publication.md) adds the internal
OwnedAutomaticReportHistoryService, immutable prepared/results records, an
owner-bound Core repository and the existing authenticated UoW's report port.
Pure copied-input validation precedes factory/Session creation. At the original
G17AJ checkpoint, one owner-locked transaction validated replay/lineage, wrote
metadata plus exactly two canonical artifacts and retained the latest five.
Historical retirement removed artifacts and left the minimal tombstone shape.
A bounded LEFT JOIN returns one consistent read/list snapshot.

[R4 five-report capacity](phase_6g_r4_report_capacity_guard.md) replaces normal
protected publication eviction. A short owner history read rejects full or
unknown capacity before cost reservation/source/model work. Final publication
locks the owner, handles exact replay, validates the active set (more than five
is an integrity error), rejects a new sixth report, then inserts metadata and two
artifacts atomically. Root and child reports share five slots per owner across
the original seven families plus independent ITAD, not per family or an extra
ITAD pool. Explicit owner deletion alone frees space; no report transaction stays
open across remote work. A late race yields the existing `conflict` capture with
`report_capacity_full`, preserves the generated response and settles incurred
cost. The current list policy is `per_user_five_explicit_delete`; exact historical
policy records and eviction tombstones remain compatible without rewriting bytes.
The React session workflow shares an ephemeral capacity snapshot and explicit
refresh, keeps unknown capacity closed to new generation and preserves F.1/F.2
in-flight settlement. Local filesystem latest-five semantics are unchanged.

The sole g17aj0013 permission migration adds lock_automatic_report_owner(uuid),
thirteen UPDATE column grants and one active-to-retired owner policy.
The G17AJ checkpoint contained thirteen revisions, eight tables, 107 columns,
36 indexes, 32 policies and fourteen functions. The old twelve migrations and G17AI mappings
remain unchanged. PostgreSQL enforces shape/roles/RLS; the trusted repository
enforces bundle completeness, canonical projections, replay, retention and lineage.
RLS does not authenticate an arbitrary caller controlling the owner GUC.

The service explicitly commits writes or rolls back reads and returns durable
success only after commit and clean close. Commit exceptions are uncertain;
post-commit close failures are separate. Explicit reconciliation reads a new
snapshot and never retries publication or proves historical success from absence.
The canonical PostgreSQL verifier retains G17AI's SQL matrix and adds independent
repository/service concurrency, rollback, read-snapshot and preservation-downgrade
acceptance. Application/BFF composition and filesystem migration remain separate.
G15 tiers, seven families and Gates1–6 remain; G17AH retains current
release-critical/34-row authority.
FastAPI remains filesystem-backed 30/30, PostgreSQL/auth foundations remain
uncomposed, and no current application edge transports Auth0/Runtime1–4.

[G17U](phase_6g_g17u_auth0_provider_profile_runtime_foundation.md) owns only
`authentication/auth0_profile.py` and its new unit/MockTransport owners. Its
four-field profile performs lexical validation without namespace ownership
proof. Its synchronous decorator revalidates all ten initiation fields and the
exact eight generic wire pairs, then prepends A1 and reuses generic ASCII/4096
validation. Metadata/issuer/environment provenance remains trusted composition's
responsibility. Its C1 validator consumes the existing deeply frozen payload and
checks only the four-key attestation child; standard signature/claims validation
and Runtime-3 nonce binding stay with their existing owners. C1 false remains
token-validation failure; a policy exception/non-bool remains configuration
unavailable; invalid profile construction blocks composition before Runtime 2.
No serializer, configuration reader, network, storage or BFF edge is added.
The foundation is uncomposed and not user-facing; independent closure remains
required. The current filesystem-backed 30/30 application, `g16v0011`, 28 root
exports, dependencies and provider-neutral source remain unchanged.

## G17W isolated offline Action build and test relationship

[G17W](phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
implements only G17V W1. The isolated dependency flow is:

```text
Existing G17U public profile constructor + fixed tracked CommonJS body
→ offline tools renderer → complete generated bytes in external task space
→ Node VM behavior/capture → existing strict JSON/freeze → existing C1 policy
```

The renderer reads only its sibling body and writes nothing. The Action consumes
immutable embedded configuration, requests one ID-token attestation only after
all predicates pass, or denies/rejects under the frozen failure taxonomy.
This graph has no FastAPI, React or tenant edge. It creates no provider resource,
deployment, JWT signer, application configuration or persistence composition.
The filesystem application remains exactly 30 operations/30 capabilities.
Existing Runtime 1–4, SessionSvc, G17U, database and export contracts remain
unchanged. G17V W2–W9 and all G15/G17T roadmap and acceptance gates remain separate.

## G18A bounded session HTTP and lifespan composition

[G18A](phase_6g_g18a_bff_session_http.md) adds an explicit session-only factory
and reusable router without importing it into the ordinary application.
The default product remains filesystem-backed 16/16; explicit local legacy
remains 30/30. Disabled session composition exposes zero operations; enabled
composition exposes only the six /api/v1 session operations recorded in G18A.

The dependency flow is raw ASGI metadata and pure origin/preflight checks,
bounded asynchronous empty-object body validation, then one complete
synchronous accepted service call in the framework threadpool. One shared
CurrentSessionService feeds CSRF bootstrap, mutation authorization and owner
inventory; accepted rotation/revocation preserve their UoW contracts. The
transport projects a closed public response and complete Cookie headers before
send. The two direct-module pure preflight additions return only bool and
do not change the ordered 28 authentication-root exports.

An explicit lifespan resource context supplies codec/keyring and the three
request UoW families through the runtime builder. UoWs remain request-local;
the router borrows resources and shutdown waits for started workers before
the external owner disposes resources. No Session crosses workers or requests.
Cancellation is not proof of rollback or client delivery and never triggers
automatic mutation retry. No extra outer transaction, pool or provider adapter
is introduced.

The canonical PostgreSQL verifier adds the actual HTTP/service/role-UoW chain,
two-owner isolation and 15 real commit/close fault cases while preserving all
catalog/report/migration acceptance. It adds no migration, table, function,
grant or RLS; head remains g17aj0013. In-process HTTPS/ASGI evidence does not
replace native-browser Cookie/CSRF/TLS or real 6b acceptance.

OIDC initiation/callback/transaction Cookie, actual resource/config/adapter/cache
ownership, pre-session abuse/readiness, React accounts and protection of every
report operation remain incomplete. Full composition must close anonymous
report and global filesystem-history bypasses. G17AK remains product authority;
G17AH remains the sole 34-row disposition and deployment-acceptance authority.
This predecessor grants no production admission or Project/Advanced reinstatement.

## G18B OIDC authentication and unified session HTTP

[G18B](phase_6g_g18b_oidc_http.md) composes actual OIDC Runtime1-4 and G17U with
the existing G18A router in one explicit factory. Its three new auth routes plus
six session routes are nine enabled operations, zero disabled; ordinary 16/16,
legacy 30/30 and session-only 0/6 remain independent. No default import, report
mount, new root export or database object is introduced.

Initiation validates bounded raw HTTP and same-origin empty JSON, admits local
work, preflights provider metadata, then executes one full initiation UoW in a
worker. Its unchanged intent passes through generic and Auth0 A1 adaptation once,
then publishes a bounded URL and the existing eight-minute transaction Cookie.
Callback uses navigation metadata, independent tx/state and strict single-decode
query validation; it retains PKCE/nonce/issuer/audience/signature/time/verified-email/
C1. The optional direct-module callback executor runs whole consume/failure UoWs
in workers while provider async operations remain on their original loop. The
inline default keeps old callers compatible. Exact HANDOFF_READY then permits one
worker Runtime4 call; definite SESSION_READY publishes s1 with a separate tx-clear
Set-Cookie and empty fixed 303 /. Failure preserves the existing session and never
replays a token exchange or committed mutation.

Common helpers own bounded headers/Cookies/body, secure Cookie projection and
owned waits. A single borrow/drain coordinator first rejects new work, drains all
owned tasks/transactions, closes provider/cache/client, then lets the external
context close Engines. Cancellation does not abandon dispatched work. Ten combined
initiations and sixty callbacks per rolling minute share four immediate-admission
slots; clocks fail closed and no identity/IP state is retained. Provider outage
and auth buckets do not affect existing session routes. Cross-instance abuse,
real server/proxy log suppression and browser/provider acceptance remain separate.

Default report ownership/PG wiring, React accounts, migration/lifecycle, real
Auth0/email, 6a/6b/W8 and hosting/recovery remain unimplemented here. The current
catalog remains g17aj0013 with 13 revisions/8 tables/107 columns/36 indexes/
32 policies/14 functions. The phase authority retains every owner, gate, tier and
historical pre-contraction estimate; independent G18B review is pending.

## G18C authenticated PostgreSQL report-history composition

[G18C](phase_6g_g18c_authenticated_report_history_http.md) introduces one future-
extensible report BFF composition owner. It includes the original authentication
router, original session router and four-operation report-history router,
sharing BffHttpResources and one actual authentication runtime. Enabled is
exactly thirteen operations, disabled zero; default 16/16, legacy 30/30,
session-only 0/6 and authentication-only 0/9 are separate entry points.

The async builder supplies the same explicit UTC clock and owner-bound
AutomaticReportUnitOfWorkFactory to G18B and G17AJ. Every report GET validates
raw HTTP and body then resolves once; DELETE pure-preflights metadata, validates
{}, and authorizes once. The trusted context user_id alone selects owner.
The complete auth/guard -> report service chain runs in an owned worker;
each service closes its own UoW before the next opens. No request-provided
context, cross-service Session, outer transaction, ORM shortcut, extra pool,
admin report exception or filesystem fallback is introduced.

List rejects invalid/oversized/duplicate/unsorted/wrong-owner results. Detail
reads one consistent verified bundle, exposes only the safe summary/lineage
and existing public JSON schema, and derives fixed relative artifact paths.
Authenticated attachments return unchanged stored BYTEA, exact length and
validated ASCII filenames. Local 64 KiB list/16 MiB detail/16 KiB small-response
budgets leave the 1 MiB artifact and original session budgets intact.
Private projections/descriptors/owner fields are not serialized; legal report
content is not truncated to meet a privacy string check.

Idempotent delete retains G17AJ's active-owner lock, artifact removal and
minimal tombstone transaction. Commit-uncertain and committed-but-response-
unavailable are distinct safe 503 outcomes, with no retry or compensation.
Business errors do not clear a valid session. Cancellation drains dispatched
work; shutdown drains all routers before auth adapter/client and Engine close.
Already authorized in-flight work may finish during later revocation; new
requests must revalidate. This is not retrospective distributed cancellation.

At the G18C checkpoint the app mounted no anonymous FS routes or
generation/publish/import/debug path. It adds no health capabilities, migration,
table, grant, RLS or database rule;
g17aj0013 and 13/8/107/36/32/14 remain. Synthetic-provider/task-PG history access
is the accepted scope, not a complete logged-in report lifecycle. At the G18C
checkpoint, protected search/generation/capture, owner/session-bound regeneration
and browser pairing, React accounts/report UI and data migration/lifecycle
remained. G18D composes the
direct path below. Supplied bounded G18C review is recorded in its successor;
real Auth0/6a/6b/W8, sources, hosting/recovery and production activation retain
their separate gates.

## G18D optional authenticated direct research composition

[Phase 6G-G18D](phase_6g_g18d_authenticated_direct_research.md) extends the same
report BFF through an explicit research async resource factory over its actual
history runtime. No factory retains 0/13; a complete enabled factory composes
0/19. Default filesystem 16/16, legacy 30/30, session 0/6 and auth 0/9 remain
independent. No health capability, SQL object, migration, new repository or
parallel research app is added.

One aggregate identity POST and five exact selected-game generation POSTs reuse
the original identity service, selected report services, public projections,
descriptor builders, report core/renderer/export validation, pure save-request
preparation and G17AJ owner-bound publication. The generation facade constructs
only the selected family for the authorized request. Trusted composition owns
settings/provider/model and external client lifetime; request data cannot select
credentials, owner, model, prompt, budget, arbitrary source or upload/import.

All six routes retain canonical HTTPS/raw metadata/same-origin/session/CSRF
checks. Their own body reader bounds complete JSON to 65536 bytes, five seconds,
32 nested levels and 4096 values/containers before existing model validation.
Only real authorization consumes separate process-local search 30/minute and
generation 10/minute slots, one active request per group. Slots contain no user
data and fail closed on invalid monotonic time.

The initial trusted owner and session are fixed. After successful source/model
work, the original Cookie/CSRF is independently reauthorized and must resolve
the same owner/session. No request DB transaction spans source or model calls.
A completed auth UoW precedes the owner-bound publication UoW. Later revocation
cannot retrospectively cancel all commits/sends; future React must invalidate
old in-flight/current/saved state by account/session epoch.

The complete synchronous report-core call uses the existing owned worker while
async sources remain on their loop. Default optional executor semantics preserve
old local/browser callers. Observed cancellation stops future phases and drains
started workers or dispatched commit/close before guards/resources release.
One receive owner watches disconnect after body completion. Shutdown quiesces
the existing shared borrow counter, drains all routers, exits research resources,
then auth/client and external Engines. In G18D research-only mode, request-local
Steam eligibility is discarded. G18E below adds explicit owner/session-bound
retention after an actual direct age-gate and completion authorization.

Closed generation responses separate the valid current report from confirmed
history capture. Only saved supplies a detail path after committed=True and
exact binding/clean close. save_unavailable, commit_uncertain,
committed_response_unavailable and conflict preserve distinct durability
meanings, null paths and fixed safe warnings. Canonical/prepublication and all
five envelope budgets are checked before PG writes; post-publication response
assembly failure returns a bounded error without retry/compensation. Network
send failure cannot establish rollback or guarantee delivery of a replacement.
The HTTP 16 MiB envelope does not enlarge original source/model/public-result,
1 MiB artifact or 262144-byte PG projection limits.

G18D composed five direct families with synthetic source/provider acceptance
and task-owned PG. Its supplied bounded source/contract and delivery Pass is
recorded by G18E. React account/research/history composition, migration/lifecycle/
data closure, actual providers, hosting and activation remain separately gated.

## G18E protected browser continuation and same-scope regeneration

[Phase 6G-G18E](phase_6g_g18e_owned_browser_regeneration.md) adds six POSTs to the
same explicit report BFF through continuation_runtime_factory. It receives the
actual direct runtime and borrows the same history/auth graph, clients, owned
executor and generation admission. Composition is independently 0/13, 0/19 or
0/25; default filesystem 16/16, legacy 30/30, session 0/6 and auth 0/9 remain.
There is no new schema, migration, role, grant, repository, health capability,
parallel application or production launcher.

OwnedReportContinuationRegistry wraps the unchanged Steam and regeneration
coordinators. Trusted user UUID plus application-session UUID, initial versus
regeneration purpose, Store versus feedback capability and complete research
composite bind every flow. Parent-backed flows additionally retain only the
validated private metadata-v2 descriptor and exact scope digest. Wrong bindings
are rejected before any lower token operation; replay, unknown and stale state
have a uniform safe response. The bounded list is the only retained index:
32 active and 128 total records, including terminal replay and reserved pairing
slots. In-flight claims survive expiration until worker/commit settlement.
Monotonic and UTC faults latch closed. No persistence or distributed-state
assumption follows; restart invalidates controls.

The real direct Steam failure supplies initial eligibility; fabricated source
errors and successful requests cannot mint grants. Eligibility remains 300
seconds. Pairing and regeneration intent remain 600 seconds under their original
coordinators. Saved browser-parent regeneration intentionally uses accepted
server-owned browser scope and does not claim new direct age-gate evidence.
HTML/URL/token/composite validation and capsule parsing remain original owners;
the BFF retains no raw HTML, reviews, session credentials or full report.

Six routes reuse strict bounded HTTP/session/CSRF/completion and publication
helpers extracted from G18D. Control uses 65536 bytes, submit 262144 outer bytes;
begin/cancel keep the smaller limit. Inner HTML/URL limits and depth/time/node
budgets remain fixed. Control admission is 60/minute with four slots; all report
execution shares generation 10/minute with one slot. Auth/history remain usable
while a pairing waits or a model worker runs.

Intent creation reads the owned parent without acquiring sources or model work.
Five direct and two browser-assisted execution paths reconstruct only the stored
scope through original builders and services. Each child uses rerun_same_scope,
unchanged descriptor/scope, immutable root/parent/generation and no refinement
note. Parent checks occur at claim/completion and finally in G17AJ's locked
publication transaction; deletion/retention races cannot recreate the parent or
publish a partial child. Parent/root retirement does not invalidate legal child
artifacts.

Each real source/model phase runs outside auth/report transactions. Cancellation
keeps the claim, generation slot and borrowed resources until workers or a
dispatched commit/close settle. No known cancellation starts a later save.
Terminal flows cannot be reopened after parser/provider/parent/DB/response
failure. The five original capture outcomes retain their durability meanings;
a child lineage conflict is a separate unavailable continuation. A durable
commit followed by assembly/send failure is not rolled back, retried or
reconciled automatically. Single execution is bounded to a claimed in-process
flow, not global HTTP/network exactly-once delivery.

Shutdown quiesces the shared borrow counter, drains all work, clears continuation
state and exits continuation/direct/auth resources before caller-owned Engines.
The canonical verifier exercises real HTTP identity and report pipelines with
synthetic providers plus task PG, seven-family parent/child byte parity, isolation,
parent races and durability. Independent G18E closure/readiness remains pending.
React account/session epochs, real browser bridge/6b, process-routing/restart
strategy, filesystem cutover, lifecycle/migration, W8 and production activation
remain in the complete nine-owner register, tiers and Gates1-6.
