# Game Market Intelligence Agent

## Product at a glance

> Search for a game, select one provider-neutral match, generate a bounded
> evidence-backed profile, inspect claim → fact → source traceability, download
> the current response, and explicitly reopen or regenerate eligible saved work.

Game Market Intelligence Agent is a noncommercial personal portfolio project for
game publishing and market analysis. The working default remains local; the
current launch goal is an online demo for the author and a few controlled
reviewers. It makes no commercial availability or representative-market claim.

The default product has one bounded selected-game report workflow. Search once
across IGDB/Wikidata, explicitly select a match, and generate the supported
IGDB-only, Wikidata-only, or combined profile. Exact-IGDB-member selections may
separately bind Steam and choose **Generate Steam Store report** (IGDB + Store)
or the existing bounded English/Simplified-Chinese player-feedback action.

The two ordinary destinations are **Research a game** and **Recent reports**.
The original seven report families retain evidence inspection, current
Markdown/JSON downloads, reopen, exact stored downloads, confirmed deletion and
metadata-v2 same-scope regeneration with immutable lineage. Protected accounts
use one **Generate report** action, with the server choosing an existing family
from the permitted scope. The ITAD profile adds a Windows/US/Steam-GOG price annex
to the exact IGDB narrative. Finite optional ITAD failures retain an IGDB report
with a saved missing-price limitation. Old supplier timestamps produce visible
freshness warnings; expiry and integrity checks remain. The protected inventory
is29 operations including the R5 public capability and finite revocation-intent
path. [R5 password/session safety](docs/phase_6g_r5_password_session_safety.md)
adds one separately configured machine route (30 in the new complete graph;
the previous hosted graph had29). The V1 policy caps sessions at trusted
auth_time + 300 seconds. Controlled production has separately adopted V2 with
30-minute idle/four-hour absolute limits and required 600-second independent
observations; new environments still require explicit policy adoption.
A bounded real reset proved that a notification cutoff
blocked two old protected sessions before their natural deadlines; a fresh
same-owner login then succeeded. The policy is persistent and does not grant
standing or public research access.
See the [ITAD record](docs/phase_6g_r4_itad_price_snapshot.md).

The [OpenCritic extension](docs/phase_6g_r4_opencritic_critic_evidence.md) adds a
separate professional-critic annex: named aggregate metrics, bounded high/low
score examples with attributed original short quotations, and a distinct brief
Agent opinion grounded in those excerpts. It uses the same Generate action,
protected history and original exports, with exactly two existing model stages.
It is **default closed**. Production r4oc0019 and one personal Hollow Knight
root have bounded acceptance:10 retained media entries, selected3+3 excerpts,
saved/reopened originals and settled cost, with partial type/link/platform coverage.
The record distinguishes canonical view/hash verification from unrun artifact
GET/native-download gates. Long-term public/commercial use remains unaccepted.
Full articles are not collected; relatively lower scores need not be negative.
The [joint-report contract](docs/phase_6g_r4_joint_report_contract.md) selects
professional media and pricing as first-class sections alongside all permitted,
identity-bound sources including Wikidata. Ordinary source failures retain usable
remaining evidence. The protected [joint implementation](docs/phase_6g_r4_joint_report_implementation.md)
adds fourteen sections, durable per-source admission, one-stream limited reports
and strict canonical history/export. Its evidence is synthetic; production joint
migration and activation remain separate. Existing annexes and originals keep
their current structure.

[C17 Steam candidates and optional page supplement](docs/phase_6g_c17_steam_candidates.md)
reuses existing IGDB/Wikidata cross-IDs through an explicit candidate action,
with source links, conflict notices and manual AppID/store-link fallback.
Joint reports can use direct sources without an extension. An optional public
Store-page supplement checks the actual page state, acknowledges receipt, and
requires a separate Generate action. Supplied content creates a new report/input
scope with provenance while saved originals remain unchanged. Age confirmation
is conditional and manual; session limits and production source closure remain.

Protected accounts share five active stored
report slots across all families, with each root or child using one slot; a full
history blocks new reports until the user explicitly deletes one. No normal
publication evicts an older report. The optional local filesystem history retains
its existing global latest-five behavior. See the
[R4 capacity contract](docs/phase_6g_r4_report_capacity_guard.md).

Manual research, supplied-input Custom Analysis, Structured Review/decisions and
Project Records are retained only in an explicit local development workbench.
They are not selected for hosted v1.0; their PostgreSQL and dedicated cloud
migration work is not scheduled. Reintroduction requires validated user need and
separate approval. Existing CLI, fixtures, tests, data formats and custody
obligations remain; this cutover deletes or migrates no old data.

## Product scope and operating-model authority

[G18I](docs/phase_6g_g18i_portfolio_free_deploy.md) owns the current personal-demo
launch scope and minimal Render Free + Neon Free preparation. This supersedes
commercial launch prerequisites for this demo without marking them passed.
[G17AK](docs/phase_6g_g17ak_v1_report_only_cutover.md) retains report-only workflow
scope; adopted G17AH security and G16A data/custody obligations remain applicable.
Hosted target: sign in to a private
account, select one game, generate a bounded evidence-backed report, inspect its
evidence, then reopen, download, delete or regenerate the exact saved scope.

- **Current shipped capability:** the automatic-report workflow and history above,
  with exactly 16 default FastAPI operations / 16 health capabilities. The explicit
  local legacy workbench preserves the historical 30/30 surface. Both remain
  filesystem-backed, unauthenticated local application compositions.
- **Explicit protected implementation:** G18A-E provide the protected BFF and
  PostgreSQL account/report services; G18F and its corrections provide the
  protected React profile with bounded synthetic-provider/native acceptance.
  [G18G](docs/phase_6g_g18g_configured_bff_entry.md) adds the separate configured
  application factory and ownership of its three database pools and clients.
  Its disabled default exposes zero routes; complete explicit configuration
  composes the existing 25 protected operations. See the
  [backend entry](backend/README.md#configured-protected-bff-entry).
  [G18H](docs/phase_6g_g18h_protected_web_delivery.md) adds a separate same-origin
  Web factory that admits an explicit protected build and serves its public shell
  and finite assets alongside those 25 business operations. Its acceptance and
  delivery remain bounded by the phase record.
- **Current hosted demo:** [Game Market Lens](https://gamemarketlens.com)
  serves the protected React application with Neon Free PostgreSQL and controlled
  pre-created Auth0 Free accounts. Two verified accounts completed original
  first binding into distinct PG owners and sessions; own-session rotation,
  logout, cross-account session denial and a deliberate service restart were
  observed. [G18J cloud acceptance](docs/phase_6g_g18j_cloud_acceptance.md)
  records the exact evidence and remaining limits. The Render launcher defaults
  to closed research. R3 retains its fixed-window Hades/IGDB-only path. R4 adds
  separately configured metadata search and IGDB/Wikidata/combined selection,
  Store and [bilingual Reviews](docs/phase_6g_r4_bilingual_reviews_enablement.md)
  direct/browser profiles. Their code/offline/synthetic PG acceptance grants no
  production opening. The [live Reviews record](docs/phase_6g_r4_live_bilingual_reviews.md)
  separately records the bounded direct/browser outcomes and their limits.
  Hosted reviewer research remains closed. Cold starts, low concurrency and
  lost temporary intents remain demo limits. See [current status](PROJECT_HANDOFF.md)
  for actual live acceptance; broader report backup/restore and reviewer-data handling remain outstanding.
  The [deployment guide](docs/phase_6g_g18i_portfolio_free_deploy.md) owns the
  setup contract. [G18L CI and deployment](docs/phase_6g_g18l_check_gated_deploy.md)
  adds required offline checks for approved main changes on the existing origin.
  Activation follows the first real CI success; the live switch, checked SHA and
  automatic deployment evidence are recorded in [current status](PROJECT_HANDOFF.md).
  [Backend-only CI scope](docs/phase_6g_g18l_3_backend_frontend_ci.md) skips all six
  frontend steps for canonical backend changes, including API, exports, CLI,
  dependencies and package metadata, while retaining full backend CI. Explicit
  browser/CI owners, frontend/shared configuration and unknown inputs keep
  frontend checks. Ordinary local verification uses focused regressions and CI owns
  complete offline acceptance. Exact documentation-only changes avoid heavy
  checks and deployment. The
  [domain/mail configuration](docs/phase_6g_r5_domain_mail_configuration.md)
  records the gamemarketlens.com HTTPS cutover, www redirect and existing-author
  login/logout on 2026-09-21. Native Resend is configured with the author-held
  GMI key restricted to the verified sending domain. One authorized native test
  was Delivered in Resend and the author confirmed receipt.
  Public registration remains unavailable; old-host HTTP checks remain unverified.
- **Durable cost control, R1:** [G18M](docs/phase_6g_g18m_durable_research_cost.md)
  connects protected research to atomic PostgreSQL global/owner reservations,
  one-use model-stage permits and conservative settlement. The application accepts
  the exact old catalog with research closed and the exact new `g18m0014` catalog.
  [G18M.1](docs/phase_6g_g18m_1_luna_cost.md) records the historical
  `gpt-5.6-luna` execution and ledger contract. The approved
  [R1/R4 GPT-6 Luna migration](docs/phase_6g_gpt6_luna_migration.md) moves future
  execution to `gpt-6-luna` and adds an explicit closed policy transition;
  historic reports, prices and operations retain their original meanings.
  The bounded production policy/configuration cutover and two exact-model
  compatibility calls are verified; broader live quality remains separate.
  Local/offline/legacy use and report schemas remain unchanged. R2 completed the
  existing Neon migration. R3 binds the approved USD 5 global/author limits to
  the same spending path, one concurrent operation and the fixed Luna policy.
  No allowance is provisioned by startup.
- **Protected report generation:** after explicit selection, **Generate report**
  uses the existing family permitted by the server profile. R3's bounded Hades
  configuration projects the exact IGDB member of a dual-source match. An ITAD
  profile includes available price evidence; optional price-source failure keeps
  the IGDB report with a saved limitation. Older supplier dates receive a visible
  freshness warning, while expired or invalid quotes remain excluded.
  A confirmed saved parent may reopen, download its original JSON/Markdown and
  create a one-use same-scope regeneration intent within the author window.
  [Controlled configuration](backend/README.md#r3-bounded-hades-configuration)
  defines the default-closed modes and cleanup duties. Code and synthetic gates
  do not establish real provider, download or fee acceptance; the actual outcome
  belongs in [current status](PROJECT_HANDOFF.md).
- **R4 existing-source enablement:** the [source support matrix](docs/v1_source_support_matrix.md)
  separates implemented paths, finite configuration, synthetic/PG evidence and
  live acceptance. [Metadata configuration](backend/README.md#r4-controlled-metadata-configuration)
  enables only an exact owner, query, member set, language and UTC window.
  [Steam Store configuration](backend/README.md#r4-controlled-steam-store-configuration)
  separately enables exact direct/browser families. The
  [bounded live Store acceptance](docs/phase_6g_r4_live_steam_store.md) completed
  one Hades direct root and one real Witcher age-gate to hosted active-tab Send
  browser root. This is two-game/one-Chrome evidence, not general Store access or
  commercial permission; bilingual Reviews remain open. Production stays closed.
- **R4 account UX:** the protected page keeps its public brand/navigation during
  session checks. Confirmed access shows Signed in, Account & security and Sign
  out; session management and technical details start folded. Anonymous access
  offers Sign in. [R5](docs/phase_6g_r5_public_signup_activation.md) adds Create
  account only when the explicit server capability allows it; Render defaults
  to controlled access. Real signup/mail acceptance remains separate.
  Soft checks hide/inert private content
  while retaining measured layout and same-session state; hard boundaries clear
  it. See [implementation and acceptance](docs/r4_account_ux_session_revalidation.md)
  and [current delivery status](PROJECT_HANDOFF.md).
- **R4 author-assisted data export:** a local, explicitly targeted tool exports
  retained single-owner GMI projections and original report bytes with a custody
  manifest. It has no public Web entry and requires separately approved real
  access/custody; it is not full Auth0 export, deletion or database backup.
  See [usage and bounded acceptance](docs/r4_owner_data_export.md).
- **Phase 6G — R4 author-assisted account disablement:** a local operator tool
  disables one normal account, revokes retained sessions and closes new owner cost
  admission while preserving reports and financial state. Explicit read-only
  inspection handles commit uncertainty. It has no Web administration entry and
  does not delete data, end Auth0 SSO or erase downloads. Production now uses
  `r4it0016`; the bounded [ITAD constraint migration and preservation record](docs/phase_6g_r4_itad_production_migration.md)
  verifies the new CHECKs, existing data and actual database logins, plus a new
  same-material closed startup. Real ITAD acceptance remains separate. A separately approved
  [real single-account acceptance](docs/phase_6g_r4_live_account_disablement.md)
  disabled original test B once, verified session and re-login rejection, preserved
  A/report/cost data and restored A's working context. B remains disabled; further
  account operations still require separate approval. The code retains exact
  `g18m0014` compatibility. See [contract and CLI](docs/phase_6g_r4_account_disablement.md).
- **Remaining public/commercial work:** R5 private password recovery has bounded
  live acceptance; public signup/verification, mail delivery observability,
  abuse/support and broader lifecycle remain before public v1.0. Full
  lifecycle/operator automation, advanced recovery/HA and commercial gates
  require separate scope.
  ITAD has protected synthetic implementation, verified production schema and
  [one accepted personal Hollow Knight loop](docs/phase_6g_r4_live_itad_price_snapshot.md):
  two dated shop quotes, one saved/reopened root and verified originals/cost closure.
  [One same-scope child](docs/phase_6g_r4_live_itad_child.md) separately preserves
  persistence/originals/lineage/parent/cost/closure acceptance with overall receipt
  evidence PARTIAL. Other games and reviewer/public use remain open; research
  admission is closed.
  OpenCritic has one saved/reopened personal root with explicit partial coverage;
  other-game and long-term public/commercial acceptance remain open.
  The approved [R5 usability contract](docs/phase_6g_r5_session_usability_contract.md)
  has a [default-unactivated implementation](docs/phase_6g_r5_session_usability_implementation.md)
  for30m idle/4h absolute and5m purpose-bound sensitive authentication.
  Production adoption is tracked separately from code availability. The
  [independent revalidation extension](docs/phase_6g_r5_independent_revalidation.md)
  adds exact-user password checks, 600-second freshness and persistent fail-closed
  V2 adoption; its live permissions and evidence remain separately gated.
  [Public-test capacity](docs/phase_6g_r5_public_test_capacity.md) adds explicit
  adoption for eligible application users, 3,000 GETs per UTC day, bounded
  concurrency and usage alerts while retaining required 600-second checks.
  The separately approved production adoption completed on2026-09-25; public
  registration remains closed. Its bounded live acceptance is recorded separately.
  [R5.1 performance](docs/phase_6g_r5_1_render_performance.md) adds private-by-default
  CDN headers, immutable public assets, lightweight readiness and bounded cold-start
  token pacing for the existing USD7/month instance. Local measurements and
  production adoption remain separate; no public performance guarantee is made.
  [Account-error handling](docs/phase_6g_r5_account_error_semantics.md) preserves
  typed denial/unavailability as safe callback401/503 pages, explicit Sign in or
  status Retry, and ordinary-session-preserving sensitive409 confirmation.
  Production uses r5ae0025 for the typed SQL owner-denial signal, with unchanged
  permissions, V2 and revalidation budgets; r5pt0024 compatibility is retained.
  Full closure and account support remain open under the
  [lifecycle contract](docs/phase_6g_r5_account_semantics_contract.md).
  Gamalytic implementation remains future work, with personal permission
  user-confirmed for all three. ProjectPG is not scheduled;
  repository visibility is separate.

The following phase summaries describe their original checkpoints; later
G18A-J implementation and cloud evidence, with the current entry distinctions
above, take precedence over historical statements that authentication or PG
composition was absent.
The canonical operating-model decision and revised gates are recorded in
[Phase 6G-G15](docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md).
[Phase 6G-G16H](docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
is the subordinate authentication/provider architecture authority; it selects no
current runtime.
[Phase 6G-G16J](docs/phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the closed authentication-database decomposition and exact first-migration
contract. [Phase 6G-G16K](docs/phase_6g_g16k_authentication_capability_oidc_attempt_and_minimal_security_audit_foundation.md)
implements its bounded AuthDB-1 persistence/security foundation at `g16j0005`,
but does not connect it to FastAPI or provide login, registration, Cookie,
session, or Auth0 behavior. The filesystem-backed 30/30 application remains
current. [Phase 6G-G16L](docs/phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the closed planning-only AuthDB-2 split and future `g16l0006` first-sub-slice
contract. [Phase 6G-G16M](docs/phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
implements that bounded first sub-slice as an uncomposed persistence/security
foundation at `g16l0006`; it does not provide current signup, login, browser
session, Cookie/CSRF, Auth0, or FastAPI behavior. [Phase 6G-G16N](docs/phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the closed planning-only AuthDB-2B split: future `g16n0007` is frozen for
existing-binding sign-in, repeat issuance, and a hard ten-active-session maximum
without eviction, while eviction remains a separate unapproved follow-on. G16N
creates no runtime. [Phase 6G-G16O](docs/phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
implements that exact hard-cap first sub-slice at `g16n0007` as an uncomposed
persistence/security foundation. It does not make login or browser sessions a
current application capability, does not evict sessions, and does not connect
PostgreSQL to FastAPI; the filesystem-backed 30/30 application remains current.
[Phase 6G-G16P](docs/phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition_and_exact_migration_contract_freeze.md)
is the closed planning-only contract for a future in-place, stable least-
recently-seen count-ten eviction evolution at `g16p0008`. It implements no
eviction, migration, login, or application composition; current head remains
`g16n0007` and the filesystem-backed 30/30 application remains current.
[Phase 6G-G16Q](docs/phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements that exact eviction contract at current head `g16p0008` as
an uncomposed database/security foundation. It adds no hosted login or FastAPI
PostgreSQL composition. [Phase 6G-G16R](docs/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the closed planning-only AuthDB-3 split and exact future `g16r0009`
AuthDB-3A contract for current-session touch, idle refresh, and current-session
revocation. It created no migration or runtime at planning closure.
[Phase 6G-G16R.1](docs/phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime_readiness_alignment.md)
later corrected both planned audit rows to exact `provider_alias = 'auth0'`.
[Phase 6G-G16S](docs/phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
implements that corrected contract at its `g16r0009` head as a
function-only, uncomposed database/security foundation. The filesystem-backed
30/30 product remains unchanged; no login, browser session, Cookie/CSRF,
Auth0, React account UX, or FastAPI PostgreSQL composition is shipped.
[Phase 6G-G16T](docs/phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration_contract_freeze.md)
closes the docs-only AuthDB-3B exact planning contract for in-place same-row
rotation. [Phase 6G-G16U](docs/phase_6g_g16u_application_session_rotation_runtime_foundation.md)
implements that exact contract at its `g16t0010` checkpoint as a function-only,
uncomposed database/security foundation. No login, browser session,
Cookie/CSRF, Auth0, React account UX, or FastAPI PostgreSQL composition is
shipped; the filesystem-backed 30/30 application remains current.
[Phase 6G-G16V](docs/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
closes planning for owner-safe active-session inventory, a service-derived
current marker, revoke-one-other, revoke-all, and narrower authenticated session
access. [Phase 6G-G16W](docs/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
implements that exact persistence contract at current head `g16v0011`: the safe
summary is an authenticated owner-context read, while both mutations remain
function-only auth operations. This foundation is not a current user-facing
session capability. The application remains filesystem-backed at 30/30, with no
browser authentication, Cookie/CSRF, Auth0, BFF, React account/session UX, or
FastAPI PostgreSQL composition.
[Phase 6G-G16X](docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md)
then closes planning only for Outcome B's provider-neutral three-slice service
split. SessionSvc-1 is the exact first future runtime candidate for opaque
token/keyring/digest/advisory-key/current-proof/touch/safe context;
SessionSvc-2 owns future session-bound CSRF and same-origin mutation guards; and
SessionSvc-3 owns future inventory/current-marker and session-lifecycle
orchestration. At G16X decision time none was implemented or approved for
runtime. [Phase 6G-G16Y](docs/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md)
later implements only SessionSvc-1 as a provider-neutral, accepted but
uncomposed Python foundation. AuthDB-3 remains an uncomposed Closed persistence
family at `g16v0011`; SessionSvc-2/3, AuthDB-4, OIDC, Auth0, BFF, browser Cookie/
CSRF behavior, and React account/session UX remain future.
[G13](docs/phase_6g_g13_v1_0_product_scope_local_first_operating_model_and_post_v1_hosted_postgresql_direction_freeze.md)
is retained as closed historical planning authority. The current shipped product
remains the local runtime documented below; G15 planning is not implementation.

## What is shipped now

### React: primary selected-game workflow

The default page is one continuous **Research a game** route. One explicit
**Search games** action sends one no-store
`POST /api/game-identities/matches/resolve`, preserves the original IGDB and
Wikidata provider records, and presents provider-neutral matches. React does
not call the two provider routes itself. Every match still requires explicit
analyst selection; Search and selection create no profile, evidence, report,
persistence, URL state, or browser-storage state.

**Search & metadata language** is always visible. Its exact options are English
(`en`, default) and **简体中文 (Simplified Chinese)** (`zh-Hans`). It controls
preferred identity labels and profile metadata only. The interface and reports
remain English, Steam review sampling keeps its independent bilingual pair
contract, and language is not geography or representativeness. Platform,
region, and release/edition remain under **Advanced search hints**.

The selected identity dispatches exactly one compatible existing profile
operation:

- IGDB-only → selected exact-ID IGDB profile;
- Wikidata-only → selected exact-QID Wikidata profile;
- combined → conflict-aware IGDB + Wikidata profile, including truthful
  one-source partial publication when an ordinary source fails.

A profile-source identity mismatch invalidates the selected identity and
requires a new Search/selection. Ordinary failures preserve compatible prior
current responses.

A selection with an exact IGDB member may separately review and confirm a
known Steam AppID/title binding with zero request. The compatible profile
action/result remains available. The separate Steam action uses the bounded
G10B family: exact-ID IGDB + one fixed Steam Store page + fixed recent English
and Simplified-Chinese positive/negative review strata. Its result never claims
that a combined selection's Wikidata record participated. An exact eligible
same-AppID age-check outcome may use the existing explicit Chrome/Edge handoff;
GMI does not automate the challenge or import browser state.

Every current automatic-report family uses the same presenter:

- concise scope and critical limitation remain visible;
- secondary source/sampling/retention detail and technical metadata use native
  disclosures;
- **Sources collected** is derived from the actual nested Source Record count;
- English and Simplified-Chinese review pairs have explicit collected or
  source-unavailable cards and projected counts;
- all five non-scoring section-status categories remain visible, including
  zeros;
- the exact twelve-section index reflows three/two/one columns;
- Top findings and claim → fact → source inspection preserve deterministic
  focus round trips;
- Report, Evidence, Markdown, and JSON views plus browser-local downloads operate
  on the current response.

### Selected-game report scope matrix

| Result family | Current source scope | Main value | Explicit boundary |
| --- | --- | --- | --- |
| IGDB-only profile | One freshly reacquired exact-ID IGDB profile | Structured product/profile facts and bounded text-derived facts | No Wikidata, Steam, player feedback, competitors, or market context |
| Wikidata-only profile | One freshly reacquired exact-QID Wikidata profile | Community-maintained profile facts with retained QIDs/entity URLs | One source only; labels improve readability but do not add verification |
| Combined profile | Separate IGDB and Wikidata Source Records, or one lawful ordinary-failure partial | Visible source coverage and conservative unresolved differences | No truth winner, no independent triangulation, no Steam |
| Steam player-feedback result | Exact-ID IGDB, one fixed Steam Store page, and zero/two/four review-stratum records | Bounded storefront/profile context plus aggregate bilingual sample paraphrases | No Wikidata, prevalence, representative sentiment, or broad market evidence |
| Synthetic technical demo | Registry-owned checked-in packet | Credential-free `src-*` → `fact-*` → `claim-*` proof | No live acquisition or selected-game claim |

### State and failure continuity

- Editing game name, language, or current search hints makes stale aggregate and
  dependent selection/report ownership invalid without sending a request.
- A new Search or selection cancels/ignores stale selected-game work.
- An ordinary same-selection report failure preserves the previous compatible
  current response and a retry action.
- A combined `source_identity_mismatch` clears the provider-neutral selection,
  aggregate result, compatible prior report, and open inspector, then returns
  focus to Search.
- A Steam binding identity mismatch clears only that binding and Steam-dependent
  work; the provider-neutral selection and compatible profile result remain.
- A lawful combined one-source partial is a successful replacement, not an error
  or automatic fallback.
- A player-feedback trust violation that is uniquely attributable to one review
  fact excludes only that fact before trusted IDs; lawful survivors remain
  publishable, and lawful all-review-filtered runs may remain successful from the
  existing IGDB and Steam Store base coverage with a safe warning and persistent
  limitation.
- An expected unavailable Steam review pair adds one current-response warning. Four
  non-response classes keep their existing messages; `response_contract` exposes
  only one of seven safe coarse-substage labels derived from 32 closed private
  reasons. Exact reasons and diagnostics are not stored in report, history,
  regeneration, lineage, or Project Record data; an unclassified source defect
  fails the whole report safely before model work. This classification accepts no
  new provider response shape.
- Within a structurally complete review stratum, a type-correct returned language
  or recommendation-polarity value mismatch is omitted item-locally and contributes
  only to a bounded current-response count warning. It does not make the pair
  unavailable, so a Simplified-Chinese pair can remain Collected and its lawful
  survivors can support the unchanged Chinese/cross-language evidence rules. The
  count and warning are not report/history/regeneration data; wrong types and all
  other structural defects remain fatal and retain pair atomicity.
- Browser-assisted `provider_execution` failures after accepted submission use
  **Browser access completed; report generation failed**. Pairing, capsule, page,
  parser, and browser-source acceptance failures retain **Handoff failed**;
  ambiguous failures make neither claim.
- Research/Recent reports navigation preserves lawful mounted state. Explicit
  history entry/reentry may list/refresh; navigation never generates, saves,
  deletes or writes URL/history, local storage, session storage or IndexedDB.

The current top-level information architecture is **Research a game** and
**Recent reports**. Initial mount requests health only. First explicit Recent
reports entry loads its lazy module and requests the global latest five eligible
reports; explicit reentry retains the existing refresh contract. Open reads one
report, downloads preserve its stored Markdown/JSON bytes, deletion is confirmed,
and eligible metadata-v2 regeneration produces a new immutable child. Back
restores focus and preserves legal research selection, binding and current result.
These actions keep their original provider, cancellation and storage boundaries.

The primary route/presenter remain eager; Recent reports loads only on first
explicit entry behind the existing lazy failure boundary. Production index has
no legacy workbench edge or legacy HTML/bundle. Shared CSS/helpers remain shared.
Build advisories are not suppressed; the G17AK acceptance record owns actual
module-graph, artifact and measured-size evidence.

### Legacy Custom Analysis and analyst decisions — local development only

Manual/Custom/Structured Review/decisions/Project Records, standalone diagnostics
and examples below are retained engineering compatibility, not ordinary product
navigation or hosted v1.0 launch requirements. Use the explicit local backend
factory and Vite development-only legacy.html described in
[backend setup](backend/README.md). No default entry reads their drafts or roots,
and no Project PG/cloud migration is scheduled.

Custom Analysis accepts a small supplied competitor/feedback dataset and
optional project context. It requires a current successful preview before Run,
normalizes accepted rows into `cmp-*` / `fb-*` evidence, derives deterministic
themes/opportunities/risks/recommendation candidates, validates citations, and
publishes Markdown plus schema `3c.3` JSON.

Advanced → Manual research retains bounded candidate batch/file import,
review states, field-readiness guidance, local find/filter/sort/density,
explicit browser-draft recovery, Steam News Source Candidate review, and
approved-only File handoff. It no longer owns ordinary provider search. The
manual entered-title fallback and optional research objective are user-supplied
scope for Custom Analysis, not automatic-report evidence.

Structured Review lets the analyst inspect cited findings, shortlist
opportunities/risks/recommendation candidates, assign one of four dispositions,
write a bounded note, navigate back to the source item, and download one
disclosure-gated `decision_brief_v1`. Saving remains metadata-only by default;
explicit opt-in can capture one immutable read-only decision projection.

### Delivery surfaces

| Surface | Current role |
| --- | --- |
| React | Default Research a game and Recent reports; explicit development-only legacy workbench |
| FastAPI | Default local 16 operations / 16 capabilities; explicit local legacy factory 30/30 |
| CLI | Shortest credential-free/headless shared-service proof for examples, Custom preview/run, synthetic automatic reports, and metadata-only project operations |
| Chrome/Edge WebExtension | Optional explicit active-tab Steam product-page handoff after the exact eligible age-gate outcome |

The implementation remains a Python modular monolith with thin delivery
layers. React does not duplicate ingestion, evidence normalization, analysis,
citation validation, report assembly, or persistence semantics.

The local FastAPI wrapper is a delivery boundary, not a separate analysis
platform. The exact route inventory and module ownership live in the
[current architecture](docs/architecture.md); the README intentionally reports
the current default 16/16 and explicit legacy 30/30 summaries so public guidance
does not duplicate the route contract.

## Trust and evidence

The two workflows use different public evidence contracts but share the same
core principles: bounded inputs, typed validation, deterministic IDs, explicit
limitations, citation checks, and inspectable current-response output.

### Custom Analysis evidence

- accepted competitor and feedback rows become stable `cmp-*` and `fb-*`
  evidence;
- generated summaries, themes, opportunities/risks, recommendation candidates,
  and executive items must cite resolvable current-run evidence;
- user-supplied title/context, preview facts, source candidates, mapping review
  states, and analyst notes are scope or planning data, not accepted evidence;
- `evidence_audit` reports citation coverage only;
- `source_register` groups supplied source metadata only and is not source
  scoring, credibility validation, ranking, or freshness assessment.

### Automatic-report evidence

- source records receive `src-*` IDs, structured facts receive `fact-*` IDs,
  and published claims receive `claim-*` IDs;
- Python validates claim → fact → source relationships and owns public claim,
  section-summary, limitation, identifier, and publication behavior;
- the second configured model stage selects only 1–5 eligible primary fact IDs;
- section `available` means that at least one lawful publishable claim exists;
  it is not a completeness, adequacy, quality, credibility, freshness,
  representativeness, or usefulness score;
- IGDB and Wikidata remain separate source records in a combined report; neither
  becomes a truth winner, and a relationship trace does not independently
  verify source truth or provider-wide factual accuracy;
- bounded Steam review language is not nationality, residence, sales region,
  market representation, prevalence, or representative sentiment.

### How to read the trust signals

| Signal | What it establishes | What it does not establish |
| --- | --- | --- |
| Resolved citation/evidence control | The displayed finding points to a current validated evidence record | Source truth, credibility, freshness, or representativeness |
| Section `available` | At least one lawful publishable claim exists in that section | Completeness, adequacy, usefulness, or quality |
| Five-state status summary | Structural section state under the current bounded source coverage | Confidence, score, ranking, or provider quality |
| Source Record count | The actual number of records included in the current report | Number of independent providers or corroborating sources |
| Combined unresolved-difference group | Two representation-complete source observations differ under the deterministic comparison contract | Which source is correct |
| `evidence_audit` | Generated current-analysis outputs resolve to accepted `cmp-*` / `fb-*` evidence | Dataset readiness or source acceptance scoring |
| `source_register` | Supplied source metadata is grouped with accepted current-analysis evidence | URL validation, credibility, ranking, or freshness |

Mock/fixture execution is the credential-free default. Current-analysis
OpenAI remains limited to competitor-summary generation. The independent
automatic-report OpenAI path is stage-bounded, uses structured output,
`store=False`, no tools, no retry, and no silent fallback. Tests use fixtures or
injected fakes and make no live provider requests.

Eligible selected-game automatic reports create no Project Record. With no
`GMI_REPORT_HISTORY_ROOT` they remain current-response-only; with an explicit
backend-only root, the successful public Markdown/JSON publication can be captured
in the separate immutable global-latest-five automatic-report history. User-facing
Custom Analysis records retain supplied-input metadata by default and may
optionally retain one bounded decision projection. They contain no raw uploads or
full report snapshots and do not share a storage model with automatic-report
history.

## Quick demo

### Five-to-eight-minute React walkthrough

Follow the [portfolio demo walkthrough](docs/demo_walkthrough.md). The core
story is:

1. Search once through the provider-neutral aggregate.
2. Select one unified game identity.
3. Generate the eligible profile report explicitly.
4. Optionally bind Steam for the separate bounded player-feedback report.
5. Inspect scope, limitations, section status, and claim → fact → source
   evidence.
6. Download the current Markdown/JSON response.
7. Open Recent reports directly to reopen the saved result, inspect the same
   evidence, download its exact stored artifacts, and review confirmed deletion.
8. For an eligible metadata-v2 detail, confirm **Regenerate same scope** to create
   one fresh current response and a new immutable child; browser families require
   a brand-new WebExtension handoff.
9. Return to Research a game and verify the selected game and current report
   remain available; no manual/Custom handoff is part of the ordinary journey.

The screenshots below are historical pre-G17AK/legacy shell evidence. They are
not screenshots of the new two-destination default page; shared report leaves
retain their existing contracts.

![Historical provider-neutral Research a game route](docs/assets/current/react-provider-neutral-research-route.png)

The current primary route shows the wide Search card, always-visible fixed
language selector, one aggregate result, and explicit unified-game selection.

![Current profile and Steam result families](docs/assets/current/react-profile-and-steam-result-families.png)

The compatible profile and Steam result families share the current report
presenter while preserving different source scopes.

![Current Structured Review and analyst decision workflow](docs/assets/current/react-structured-review-decision-workflow.png)

This third image documents the separate supplied-input Structured Review and
analyst-decision workflow.

### Shortest credential-free proof

From the repository root, enter the backend workspace and run one headless CLI
command. It uses the checked-in Hades example and deterministic mock provider,
requires no credentials or network access, and writes the current Markdown/JSON
pair outside the repository:

```powershell
cd backend
python -m game_market_intel.cli examples run hades --markdown-out C:\tmp\hades-report.md --json-out C:\tmp\hades-report.json
```

Inspect one cited `cmp-*` or `fb-*` item in either output. The optional synthetic
automatic-report foundation is available through the separate
`research-report run synthetic-foundation` CLI command below.

![Historical v0.8 Streamlit credential-free proof](docs/assets/releases/v0.8/streamlit-demo.png)

The image above preserves the retired v0.8 Streamlit proof as historical
evidence. Historical v0.6/v0.7 screenshots and every fixed Release tree remain
in their original Release locations. They are not pictures of the current G11D
route; chronology belongs in the
[milestone history](docs/history/milestone_history.md).

## Run locally

Python 3.12 or 3.13 is required.

### Install the Python package

The top-level `backend/` directory owns the Python modular monolith, tests,
checked-in runtime data, and diagnostics. React and the WebExtension remain
independent sibling workspaces.

From the repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

### Start FastAPI and React

Run FastAPI from the `backend/` working directory:

Without a local environment file, this reads only the current backend process
environment:

```powershell
python -m uvicorn game_market_intel.api.app:app --reload
```

To load an optional untracked `backend/.env`, opt in explicitly from `backend/`:

```powershell
python -m uvicorn `
  game_market_intel.api.app:app `
  --reload `
  --env-file .env
```

The application factory does not automatically read `.env`; the file is ignored by
Git and must not be committed or displayed. `GMI_IGDB_CLIENT_ID` and
`GMI_IGDB_CLIENT_SECRET` must belong to the same Twitch application. OpenAI,
Project Records, and Report History remain independently configured.

In a second terminal from the repository root:

```powershell
cd frontend
npm install
npm run dev
```

Vite serves `http://127.0.0.1:5173` and proxies `/api` to
`http://127.0.0.1:8000` by default. Set `GMI_PROJECT_STORAGE_ROOT` in the
backend process only when demonstrating Project Records; the browser never
selects or receives that root. Separately set `GMI_REPORT_HISTORY_ROOT` only to
enable selected-report capture and the backend history list/read/delete API. A
blank or unset report root disables capture and makes those routes unavailable.
Uvicorn defaults to port 8000. If another local process owns that port, choose an
available loopback port and set `VITE_GMI_BACKEND_ORIGIN` in the frontend process
to the same origin.

### Run CLI proofs

Run these commands from `backend/`:

```powershell
python -m game_market_intel.cli examples list
python -m game_market_intel.cli examples run hades --markdown-out hades-report.md --json-out hades-report.json
python -m game_market_intel.cli custom-preview --title "Custom Hades" --competitors data\sample\competitors.csv --feedback data\sample\player_feedback.txt
python -m game_market_intel.cli research-report run synthetic-foundation --markdown-out automatic-report.md --json-out automatic-report.json
```

CLI project persistence is explicit-root and metadata-only. CLI saved-record
load/rerun is not implemented.

### Optional Chrome/Edge handoff

```powershell
cd webextension
npm install
npm run typecheck
npm test -- --run
npm run build
```

Load `webextension/dist/chromium` as an unpacked extension. The user completes
every displayed Steam step manually; GMI does not accept credentials, Cookies,
or account/payment state.

### Developer verification

From the repository root, use the backend-local interpreter and working
directory for Python gates; run Node gates from their sibling workspaces:

```powershell
cd backend
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy src tests
.venv\Scripts\python.exe -m pytest

cd ..\frontend
npm run typecheck
npm test -- --run
npm run build
```

For ordinary maintenance or Release acceptance of the credential-free CLI paths,
use the repository-owned offline verifier rather than running the seven commands
under ambient provider configuration:

```powershell
cd backend
.\.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke `
  --output-root C:\tmp\gmi-offline-cli-<guid>
```

The output root must be repository-external, task-owned, empty, and GUID-scoped.
The verifier runs seven existing CLI paths in separate child processes and writes
eight final Markdown/JSON files. It forces mock/fixture authority, uses an empty
external child working directory so no repository `.env` is read, and blocks
outbound network and real OpenAI construction. Inspect the files, then delete the
caller-owned output root. This verification tool is not a product feature; normal
CLI commands and explicitly configured provider behavior are unchanged.

Automated tests are offline and isolate ambient provider configuration.

## Inputs and outputs

### Custom input contract

Custom Analysis requires a title, one competitor CSV, and one player-feedback
TXT or CSV. Each upload is limited to 1 MiB. Optional target market, platforms,
genre, audience, and business question fields are capped at 500 characters.

Competitor CSV required columns:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

Optional `source_type` may be appended as an eighth column. Use semicolons
inside multi-value `platforms` and `differentiators` cells.

Feedback TXT uses one non-empty record per line:

```text
<source label><TAB><feedback>
```

Feedback CSV requires `source_label` and `feedback`; `source_url` and
`source_type` are optional. Supplied URLs are preserved as metadata but are not
fetched or validated.

React requires a successful preview for the exact current title, context, and
File references before Run. Editing any reviewed input makes that preview
stale. Manual Intake may create candidate rows locally and hand off only
complete **Approved for mapping** rows as fresh in-memory Files; approval
controls file inclusion, not evidence acceptance.

Repository-owned, format-only starter templates are checked in under
`backend/data/templates/`:

- `competitors_template.csv`;
- `player_feedback_template.txt`;
- `player_feedback_template.csv`.

Manual Intake candidate fields, raw feedback text, review states, and analyst
notes remain planning data. One explicit browser-local draft may retain those
allowlisted values after a retention disclosure, but the draft excludes ordinary
provider selection, provider metadata, the research objective/association epoch,
find/filter/sort/density state, and every generated report. Browser draft recovery
and backend Project Records are separate storage contracts.

### Output contracts

Custom Analysis publishes Markdown and public JSON schema `3c.3`, including
normalized `cmp-*` / `fb-*` evidence, cited analysis, safe trace metadata,
`evidence_audit`, and `source_register`.

Selected-game and checked-in automatic reports publish the independent
`automatic_research_report_v1` / `general_game_report_v1` contract with
Python-owned `src-*` / `fact-*` / `claim-*` relationships, twelve ordered
sections, top findings, and a claim-evidence audit. These outputs do not embed
or migrate schema `3c.3`.

Current-result downloads use current-response bytes. Separately, Recent reports
downloads the exact stored artifacts for eligible captured selected-game reports.
The `decision_brief_v1` download contains only the current analyst shortlist,
decisions, and referenced normalized evidence after an explicit disclosure. It
makes no request and is not retained by the application.

Legacy-only Custom Analysis records use the existing Project Records API/storage
contract, which remains metadata-only by default. An explicit opt-in may save one
immutable shortlist/decision projection and its referenced normalized evidence
as plaintext JSON under a backend-configured local root. Raw uploads, full
local paths, and full generated Markdown/JSON report snapshots are not retained;
fresh files and a new preview are required for another analysis run.

The default Recent reports entry uses automatic-report capture and the existing
list/read/delete API directly through its lazy leaf. Its persistence model remains
separate from legacy Project Records.
Browsing preserves backend order, reopening is read-only, exact stored artifact
bytes download without a new backend route, and confirmed deletion affects one
active history record with best-effort filesystem cleanup. G12.4A privately saves
a strict backend-owned regeneration descriptor in new metadata-v2 bundles while
preserving old v1 bundles. G12.4B exposes **Regenerate same scope** only for an
active eligible v2 detail: one short-lived single-use intent dispatches the exact
saved request through its existing direct family or a fresh isolated WebExtension
re-handoff. A durable result is a new immutable child; the parent is never edited.

## Configuration and provider boundaries

| Mode | Default | Network | Current role |
| --- | --- | --- | --- |
| Current-analysis mock | Yes | None | Deterministic Examples, Custom Analysis, and offline tests |
| Current-analysis OpenAI | No | One bounded provider boundary | Competitor-summary generation only |
| Automatic-report fixture | Yes for checked-in proof | None | Deterministic synthetic extraction and primary selection |
| Automatic-report OpenAI | No | At most one extraction and one primary-selection call | Selected-profile and explicitly configured automatic-report runs |

Optional local configuration uses environment variables; values remain outside
the repository. If used, the optional local file lives at `backend/.env`; the
tracked sample is `backend/.env.example`:

```dotenv
GMI_PROVIDER=mock
OPENAI_API_KEY=
OPENAI_MODEL=

GMI_RESEARCH_REPORT_PROVIDER=mock
GMI_RESEARCH_REPORT_OPENAI_MODEL=

GMI_IGDB_CLIENT_ID=
GMI_IGDB_CLIENT_SECRET=

GMI_PROJECT_STORAGE_ROOT=
GMI_REPORT_HISTORY_ROOT=
```

The module application reads the backend process environment by default. It reads
`backend/.env` only when Uvicorn is started explicitly with `--env-file .env`, as
shown above.

Missing optional configuration disables only the affected operation. Provider
failure never silently falls back to mock. Credentials, tokens, Cookies,
`.env` contents, raw provider responses, private paths, and stack traces are not
published in reports or exports.

`GMI_REPORT_HISTORY_ROOT` is optional, backend-only, and independent from
`GMI_PROJECT_STORAGE_ROOT`. It retains eligible exact public report artifacts as
plaintext local files with a global latest-five policy. There is no automatic TTL,
application-layer encryption, or secure-erase guarantee; deletion is best-effort,
and operating-system backup or cloud-sync behavior is outside the application.

The current automatic-report source methods are deliberately narrow:

- exact-ID IGDB profile acquisition;
- exact-QID Wikidata profile acquisition and bounded same-source label
  readability;
- conflict-aware IGDB + Wikidata combined/one-source-partial publication;
- one explicitly bound Steam Store product page;
- four fixed bounded recent English/Simplified-Chinese Steam review strata;
- one optional user-completed Chrome/Edge product-page handoff after the exact
  eligible same-AppID age-check outcome.

The WebExtension uses only explicit `activeTab`/`scripting` capture and one
explicitly selected exact GMI origin. The production candidate defaults to the
hosted portfolio origin; its two local origins are labelled development. It does
not import Cookies, account state, payment state, history, or broad browser
storage, and it calls no backend directly.

## Current limitations

The product is intentionally bounded. Current selected-game reports use only
the exact source combinations described above; Custom Analysis uses small,
supplied datasets. Neither path is statistically representative market
research.

Current runtime does not provide:

- general web research, crawling, scraping, arbitrary URL fetching, source
  scoring, freshness scoring, automatic provider fallback, or automatic game
  confirmation;
- a true IGDB + Wikidata + Steam report, Wikidata-only Steam attachment, or
  broad competitor/market/recent-announcement orchestration;
- arbitrary or scope-changing automatic-report refinement, comparison, replay,
  bulk history actions, or retention beyond the configured global latest five;
- saved-file recovery, scope-changing or bulk rerun from saved metadata, multiple
  Manual Intake drafts, autosave, or draft history;
- source truth, credibility, completeness, usefulness, or representative
  sentiment scoring;
- GTM strategy, localization advice, market sizing, revenue forecasting,
  launch guidance, or guaranteed recommendations;
- authentication, Docker/deployment, background jobs, generated clients,
  multi-user infrastructure, or a production API guarantee;
- Firefox/Safari extension packaging, extension-store distribution, browser
  session import, or provider-challenge automation.

The implemented IGDB name-search helper remains experimental/optional after
its real-data checkpoint ended in **Valid Fail — quality thresholds failed**.
Exact IDs, explicit selection, known Steam AppIDs, and Manual research remain
analyst-controlled fallback and correction paths.

## Reviewer links

- [Five-to-eight-minute portfolio walkthrough](docs/demo_walkthrough.md)
- [Current architecture](docs/architecture.md)
- [G12.4A regeneration-descriptor and metadata-v2 foundation](docs/phase_6g_g12_4a_backend_owned_same_scope_regeneration_descriptor_and_history_metadata_v2_foundation.md)
- [G12.4B single-use same-scope regeneration and browser re-handoff](docs/phase_6g_g12_4b_single_use_same_scope_regeneration_intent_and_browser_re_handoff.md)
- [Interview positioning](docs/project-positioning.md)
- [Canonical current-analysis schema `3c.3` sample](docs/sample_report.md)
- [Synthetic automatic-report sample](docs/sample_automatic_research_report.md)
- [G11D provider-neutral primary-route contract](docs/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md)
- [G11D.2B search-control and readability contract](docs/phase_6g_g11d_2b_primary_search_controls_and_automatic_report_readability_hardening.md)
- [Current operational handoff](PROJECT_HANDOFF.md)
- [Historical milestone ledger](docs/history/milestone_history.md)

## Releases and roadmap

The latest published checkpoint is
[`v0.9 — Provider-Neutral Game Research`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.9-provider-neutral-game-research),
represented by annotated tag `v0.9-provider-neutral-game-research` at fixed
Maintenance.7 material target `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`.
The fixed `v0.8-evidence-to-decision` Release remains historical evidence at
peeled target `e9479b22df34756aa5e90702290fbe61b3efd5bb`. Post-Release authority
sync does not move either tag; GitHub pushed `main` is the later authority for
the present repository state.

**Current shipped capability:** protected report capture with five shared slots
per owner and explicit deletion at capacity, reopen/download/delete,
metadata-v2 exact-scope regeneration and immutable lineage cover the original
seven bounded selected-game families plus protected ITAD. Ordinary filesystem/CLI
retains the original seven paths and its local latest-five policy. ITAD's
production migration and personal Hollow Knight root have separate accepted
evidence, including dated quotes, saved originals and cost closure. The
[one live same-scope child](docs/phase_6g_r4_live_itad_child.md) independently
verified persistence, originals, lineage, parent preservation and cost/closure;
its original capture enum, generated-response byte parity and early session-total
gaps keep overall evidence PARTIAL. Other games and reviewer/public use remain
unaccepted; see the [root limits](docs/phase_6g_r4_live_itad_price_snapshot.md).

**Historical revised-v1.0 target:** **Bounded Hosted Research Workspace v1.0**
under **Model H — Privately Hosted Individual-Account v1.0** originally selected
Auth0 email/password identity, private owner-isolated workspaces, FastAPI BFF
opaque sessions and PostgreSQL. Subsequent bounded implementations and G18I
portfolio scope supersede that checkpoint's unimplemented status; the current
handoff distinguishes shipped foundations from remaining lifecycle, import and
public release work. R5 private password recovery has bounded live acceptance;
public verified-email signup, mail observability, abuse and support remain open.
Repository visibility remains separate.

The historical OpenCritic → ITAD → Gamalytic order is superseded by explicit
ITAD-first implementation approval. Personal permissions for all three are
user-confirmed; technical/offline/live/public status stays separate in the source
matrix. The public Minimum still requires one independently accepted dimension,
Preferred all three. The earlier Gate 2 planning remains historical scope;
current R1–R8 and G17AH govern actual release acceptance.

See the [current G15 planning authority](docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md),
the [G16H authentication/provider architecture freeze](docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md),
the [G16J authentication-database first-slice contract](docs/phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md),
the [historical G13 decision](docs/phase_6g_g13_v1_0_product_scope_local_first_operating_model_and_post_v1_hosted_postgresql_direction_freeze.md),
[G0 predecessor north-star planning](docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md),
and [milestone history](docs/history/milestone_history.md).

Phase 6G-G16Q implements G16P's stable count-ten session-eviction contract at
Alembic head `g16p0008`. It remains an uncomposed database/security foundation;
the filesystem-backed product and 30/30 API/health inventory are unchanged.
See the [G16Q authority](docs/phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md).

Phase 6G-G16R later closes the planning-only AuthDB-3 decomposition and freezes
only future `g16r0009` for current-session touch, five-minute-coalesced
12-hour idle refresh, and current-session local revocation. Rotation and
own-session inventory/set revocation remain deferred. See the
[G16R authority](docs/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md).

Phase 6G-G16S implements the corrected G16R/G16R.1 AuthDB-3A contract at
Alembic head `g16r0009`: exact function-only current-session touch with
five-minute coalescing and bounded idle refresh, plus local current-session
revocation with `user_logout`. It remains an uncomposed backend/database-
security foundation. The current product remains filesystem-backed 30/30 and
exposes none of these operations through FastAPI.

Phase 6G-G16U implements G16T's exact AuthDB-3B contract at Alembic checkpoint
`g16t0010`: one function-only in-place same-row session rotation with no
old-digest grace or replay reconstruction. The current product remains
filesystem-backed 30/30 and exposes no authentication operation through
FastAPI. See the [G16U authority](docs/phase_6g_g16u_application_session_rotation_runtime_foundation.md).

Phase 6G-G16W implements G16V's exact AuthDB-3C persistence contract at current
Alembic head `g16v0011`: one owner-safe active-session summary plus function-
only revoke-one-other and revoke-all operations, with authenticated direct
session access narrowed to safe reads. The current product remains filesystem-
backed 30/30 and exposes no authentication or session-management operation
through FastAPI. See the [G16W authority](docs/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md).

Phase 6G-G16X closes the planning-only provider-neutral session-security
decomposition with Outcome B. It freezes SessionSvc-1 as the exact first future
runtime contract and leaves SessionSvc-2 and SessionSvc-3 unapproved,
unimplemented, and not started. The current shipped local application and
30/30 inventory are unchanged; no session token codec, Cookie, CSRF, Auth0,
OIDC, BFF, or React account/session behavior is current. See the
[G16X authority](docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md).

Phase 6G-G16Y later implements the exact SessionSvc-1 provider-neutral Python
foundation: strict opaque `s1` token codec, immutable bounded HMAC keyring,
session digest and advisory-key derivation, request-scoped current proof, closed
safe session context, and one pre-auth-read/auth-function-only touch flow. It is
accepted but deliberately uncomposed and not user-facing. The shipped local
application remains filesystem-backed at exact 30/30 with no usable login,
authentication Cookie, CSRF, OIDC/Auth0, BFF, or React account/session UX. See
the [G16Y authority](docs/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session_proof_touch_and_safe_session_context_runtime_foundation.md).

Phase 6G-G16Z closes planning only for the next security boundary. Outcome B
splits SessionSvc-2 into future 2A private proof handoff and session-bound CSRF
bootstrap, then future 2B same-origin JSON mutation guarding. SessionSvc-2A is
the exact first future runtime candidate; neither 2A nor 2B is approved,
implemented, or started. The shipped local product remains filesystem-backed
30/30, SessionSvc-1 remains implemented but uncomposed, and browser CSRF,
authentication Cookie, Auth0/OIDC, and FastAPI BFF behavior remain future. See
the [G16Z authority](docs/phase_6g_g16z_session_svc_2_contract_freeze.md).

Phase 6G-G17A implements only the corrected SessionSvc-2A foundation. The
provider-neutral authentication package now exposes ten ordered safe public
names while keeping the current-session proof and `c1` codec private; a separate
bounded CSRF HMAC keyring and bootstrap service derive a session-bound token
without persisting or auditing token or key material. SessionSvc-1 and
SessionSvc-2A are implemented and accepted but remain uncomposed. The shipped
local product is still filesystem-backed 30/30: it has no browser authentication
Cookie, FastAPI CSRF endpoint, delivered `c1` token, or complete browser CSRF
enforcement. SessionSvc-2B, SessionSvc-3, OIDC/Auth0, FastAPI BFF composition,
and React account/session UX remain future. See the
[G17A authority](docs/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md).

Phase 6G-G17B freezes, but does not implement, one exact provider-neutral
SessionSvc-2B same-origin JSON mutation-guard contract. It keeps parsing and
authorization outside FastAPI, reuses the private G17A proof/c1 seams, and fixes
metadata-first rejection, exact call limits, closed outcomes, Cookie handling,
and a five-path future implementation/acceptance boundary. SessionSvc-2B remains
unapproved, unimplemented, uncomposed, and not user-facing; the shipped product
remains filesystem-backed 30/30 with no authentication Cookie, BFF guard, or
complete browser CSRF protection. See the
[G17B authority](docs/phase_6g_g17b_session_svc_2b_contract_freeze.md).

Phase 6G-G17C implements and accepts exactly the frozen SessionSvc-2B
provider-neutral mutation guard. It applies strict same-origin, Fetch Metadata,
method, parameter-free JSON, current-session proof, and proof-bound c1 policy in
the frozen metadata-first order with closed outcomes and Cookie dispositions.
The guard remains a backend foundation only: current FastAPI does not import or
construct it, and the shipped product stays filesystem-backed and
PostgreSQL-uncomposed at exact 30/30. There is still no authentication Cookie,
browser mutation integration, or complete browser CSRF protection. SessionSvc-3,
OIDC/Auth0, AuthDB-4, BFF composition, and React account/session UX remain
future. See the
[G17C authority](docs/phase_6g_g17c_session_mutation_guard_runtime_foundation.md).

Phase 6G-G17D froze planning only for SessionSvc-3. It selected three bounded
runtimes: 3A owner-safe active-session inventory with exactly one current
marker, 3B current-session rotation with replacement-Cookie intent, and 3C
logout/revoke-one-other/revoke-all orchestration. The exact six-path 3A contract
is frozen by G17D as corrected by G17D.1. G17E implements and accepts that 3A
contract; 3B/3C remain future and may use one
guard-owned private digest/observation handoff, while future transport owns a
strictly typed provider-neutral safe browser metadata record; neither direction
exposes raw token, proof, digest, User-Agent, or IP data. G17D and G17D.1 are
closed docs-only authorities. G17E is an uncomposed backend foundation. The
shipped application remains filesystem-backed and PostgreSQL-uncomposed at exact
30/30 with no session-inventory route, authentication Cookie, BFF
composition, Auth0, or OIDC behavior. See the
[G17D authority](docs/phase_6g_g17d_session_svc_3_contract_freeze.md) and its
[G17D.1 path correction](docs/phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md),
then the [G17E runtime authority](docs/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md).

Phase 6G-G17F now freezes SessionSvc-3B as one future bounded current-session
rotation runtime without implementing it. The exact contract uses one guard-
owned private digest/observation handoff, T2 exact token-codec identity, C1
guard-owned replacement c1, shared closed browser metadata, one rotation UoW,
and one repr-suppressed replacement-credential intent. A known guard-invalid
session clears the Cookie, while the rotation function's generic unavailable
result retains it because a later lawful touch is indistinguishable from
terminal state. Future Phase 6G-G17G is reserved only; the current product
remains filesystem-backed and PostgreSQL-uncomposed at 30/30. See the
[G17F authority](docs/phase_6g_g17f_session_rotation_contract_freeze.md).

Phase 6G-G17G now implements that exact contract as the uncomposed
SessionSvc-3B backend foundation. One exact private guard result supplies the
current digest and guard observation; the exact existing token codec creates one
fresh `s1` and digest; the guard binds one replacement `c1` to the exact new
private proof; and one existing function-only auth UoW rotates the same session
row. Generic database `unavailable` retains the old Cookie without a lifecycle
oracle, while commit ambiguity or post-commit close failure requires
reauthentication and a clear action. No credential crosses HTTP: FastAPI still
has no rotation route and the current product remains filesystem-backed and
PostgreSQL-uncomposed at 30/30. See the
[G17G runtime authority](docs/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md).

Phase 6G-G17H now freezes the remaining SessionSvc-3C revocation family without
implementing it. One future `OwnSessionRevocationService` owns logout/current
revoke, revoke-one-other, and revoke-all through exactly one existing private
guard-material call and one existing function-only auth UoW per operation. It
reuses `CookieDisposition`, keeps operation-specific public results, hides
target existence and persistence causes, clears on current/all success, retains
on other-session success, and applies different postcommit ambiguity behavior
without retry. Provider logout remains outside the local PostgreSQL transaction.
Future G17I is reserved but not approved; current FastAPI still exposes no auth
or session route, transports no authentication Cookie/CSRF value, and remains
filesystem-backed and PostgreSQL-uncomposed at 30/30. See the
[G17H authority](docs/phase_6g_g17h_session_revocation_contract_freeze.md).

## Phase 6G-G17I current relationship

G17I separately implements and accepts G17H's frozen provider-neutral
SessionSvc-3C contract. `OwnSessionRevocationService` now composes the existing
current, one-other, and all-session persistence operations behind one private
mutation-guard material execution, operation-specific transaction ambiguity,
and a no-oracle one-other result. It is still uncomposed and not user-facing:
there is no route, Cookie/header transport, provider logout, migration, or React
UX, and the filesystem-backed application remains 30/30. See the
[G17I runtime authority](docs/phase_6g_g17i_session_revocation_runtime_foundation.md).

## Phase 6G-G17K current relationship

G17J subsequently froze the provider-neutral OIDC Core decomposition, and G17K
now implements and accepts only its first runtime: transaction HMAC and PKCE
sealing primitives plus an authorization-initiation service over the existing
AuthDB-1 create operation. The service returns private authorization-request and
K2 transaction-Cookie intents only after a successful unit-of-work close. It is
uncomposed and not user-facing: no route, actual Cookie/header, provider request,
discovery, JWKS, JWT validation, exchange, callback, Auth0 configuration, or
AuthDB-2 handoff exists. The database and filesystem-backed 30/30 application are
unchanged. See the [G17K runtime authority](docs/phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md).

## Phase 6G-G17M current relationship

G17M now implements and accepts the provider-neutral OIDC Runtime-2A protocol-
metadata foundation frozen by G17L: strict bounded JSON and HTTP, exact HTTPS-
origin discovery, validator-aware discovery/JWKS caches, bounded RSA key
selection, typed authorization adaptation, and one direct-module façade. It is
uncomposed and not user-facing. MockTransport acceptance made zero live provider
requests, and no current route constructs the adapter. There is no actual
redirect or Cookie/header transport, token exchange, JWT validation, callback,
Auth0 adapter, dependency or database change, or PostgreSQL startup composition;
the shipped application remains filesystem-backed at 30/30. See the
[G17M runtime authority](docs/phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md).

## Phase 6G-G17N current relationship

G17N now implements and accepts the provider-neutral OIDC Runtime-2B token-
validation foundation frozen by G17L. The existing G17M adapter can, only when
explicitly constructed in full-protocol mode, perform one confidential
`client_secret_basic` code exchange, strictly parse a compact JWS, select a
validated local RSA key, verify exactly RS256 with PyJWT, validate bounded OIDC
claims and optional token/code hashes, and return a four-field redacted claims
projection after a pure provider-claim policy accepts. The runtime is uncomposed
and not user-facing; acceptance uses MockTransport and ephemeral local RSA keys
and makes zero live provider calls. There is still no auth route, actual redirect
or Cookie/header transport, callback consume, nonce-digest binding, AuthDB-2
handoff, Auth0 adapter, database change, or PostgreSQL startup composition. The
shipped application remains filesystem-backed at 30/30. See the
[G17N runtime authority](docs/phase_6g_g17n_oidc_token_validation_runtime_foundation.md).

## Phase 6G-G17O target-roadmap relationship

[G17O](docs/phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md)
now freezes the exact provider-neutral Runtime-3 callback contract, including
attempt consumption, PKCE unsealing, one Runtime-2 exchange, nonce binding,
terminal failure, and private Runtime-4 handoff. No callback runtime, route,
authentication Cookie, Auth0/BFF composition, or user-facing authentication
capability is shipped; the current product remains filesystem-backed at 30/30.

## Phase 6G-G17P backend-foundation relationship

[G17P](docs/phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md)
now implements and accepts provider-neutral OIDC Runtime 3. The direct backend
service consumes the current AuthDB-1 attempt, unseals PKCE, invokes the injected
Runtime-2 adapter at most once, binds nonce with the same transaction key bundle,
and returns only private handoff material or a uniform restart result. It remains
uncomposed and not user-facing. No browser authentication route, redirect,
Cookie/header behavior, Auth0 adapter, account/session issuance, PostgreSQL
startup composition, or React authentication UX is shipped; the current product
remains filesystem-backed at 30/30.

## Phase 6G-G17Q Runtime-4 contract relationship

[G17Q](docs/phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
froze the exact provider-neutral Runtime-4 contract and, at its decision point,
reserved two sequential foundations: G17R for verified-email normalization plus
auth-mutation security primitives, then G17S for pre-auth routing, AuthDB-2
session issuance, and private application-session credential handoff. At that
point neither slice was approved or implemented. The shipped product description
remains unchanged: browser authentication, authentication Cookies, Auth0, FastAPI BFF
composition, and user-facing account/session capability remain absent, and the
application remains filesystem-backed at 30/30.

## Phase 6G-G17R Runtime-4A foundation relationship

[G17R](docs/phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
now implements and accepts only the pure Runtime-4A security prerequisites: a
directly owned, versioned verified-email normalizer and deterministic
auth-mutation key-selection, advisory-lock, and replay-digest primitives. They
are direct-module-only, uncomposed, and not user-facing. The shipped-product
description is unchanged: there is still no browser authentication, AuthDB-2
application-service composition, Cookie transport, Auth0 adapter, FastAPI BFF,
or account/session UX, and the application remains filesystem-backed at 30/30.

## Phase 6G-G17S Runtime-4B foundation relationship

[G17S](docs/phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
now implements and accepts the provider-neutral Runtime-4B application-service
foundation. It consumes the private Runtime-3 handoff, performs one closed
verified-email normalization, closes one read-only pre-auth lookup before one
AuthDB-2 activation or sign-in transaction, and returns either a private
application-session credential intent or one uniform restart result.

This does not change the shipped product: Runtime 4 is uncomposed and not
user-facing, and there is still no browser authentication route, Cookie or CSRF
transport, Auth0 adapter or tenant configuration, FastAPI BFF, or React account
UX. The application remains filesystem-backed at exact 30/30.

## Phase 6G-G17T Auth0 composition-contract relationship

[G17T](docs/phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
now closes G17S as Pass and freezes the docs-only Auth0 provider-profile,
tenant/application/connection/Action/email, rotation, logout, IaC, live-
acceptance, and BFF-predecessor contract. Its G17U reservation was a decision-time
state. [G17U](docs/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md)
implements the bounded offline profile: immutable redacted configuration,
exact authorization decoration, and a signed-attestation claim-policy builder.
Unit and real-adapter MockTransport owners exercise it with synthetic RS256
material. This foundation is uncomposed and not user-facing; independent closure
and separately approved tenant/Action/live/BFF work remain required.

This planning result does not change the shipped product. No Auth0 tenant,
application, connection, Action, email provider, authentication route, Cookie,
BFF, PostgreSQL application composition, or user-facing authentication is
configured or shipped; Runtime 1–4 remain implemented and accepted but
uncomposed, and the application remains filesystem-backed at exact 30/30.

## Phase 6G-G17W offline Action foundation

[G17W](docs/phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
implements G17V's offline Auth0 Post-Login Action renderer and synthetic contract
tests, including actual JavaScript output checked by the existing C1 policy.
Generated test artifacts are never deployed. User-facing authentication and the
hosted product remain unimplemented; the current filesystem product stays 30/30.
