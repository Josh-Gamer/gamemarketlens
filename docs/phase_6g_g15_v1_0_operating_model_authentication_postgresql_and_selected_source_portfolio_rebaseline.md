# Phase 6G-G15 — v1.0 Operating Model, Authentication, PostgreSQL, and Selected Source Portfolio Rebaseline

## 1. Classification and authority

Phase 6G-G15 is an explicitly approved docs-only, planning-only, product-and-
architecture-governance current-authority rebaseline. It selects a revised v1.0
operating model, authentication direction, persistence direction, migration
principles, conditional source portfolio, and revised Gate 2 through Gate 6
roadmap. It is zero runtime implementation, zero provider/model/browser execution,
and zero credential access.

G15 governs the selected product and operating model; it does not implement or
prove hosted capability.
[G17AH](phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
is the current release-critical scope/dependency authority. It pauses generic
Auth0 proof expansion, retains the original incomplete Full L3 research meaning,
and selects actual v1.0 Auth0 Deployment Acceptance plus a restricted provisioning
profile. W8 gates production activation, while separately approved offline
BFF/React and PostgreSQL development may proceed from accepted interfaces.
Minimum/Preferred/Post-v1.0, public verified-email registration, at least one
accepted source and Gates1–6 remain unchanged; no service or implementation is
approved here. Historical estimates are not recalculated by that rebaseline.

This record distinguishes five status classes:

- **Current shipped capability** — behavior present on pushed `main`.
- **Selected revised-v1.0 target** — the product and operating model now selected
  for v1.0.
- **Selected implementation direction** — required future architecture or
  technology that still needs separately approved implementation and acceptance.
- **Conditional selected-source target** — a selected source dimension whose
  release inclusion still depends on provider-specific method, commercial,
  runtime, and live-acceptance gates.
- **Deferred post-v1.0 work** — explicitly unselected or separately gated scope.

The starting pushed-main authority is commit
`f1069831a18ecb5aa971b3cc7eb597c212fdb827`, title `docs: record Phase 6G-G14.2
push status`, tree `9199301e481419acbdfe15cb21ad6c6520baf661`, sole parent
`940a95f30e088c220969e683d286d7cf6dae24cf`. G15 changes no current API, schema,
report family, Source Record, fact, claim, persistence, or provider behavior.

## 2. Closed predecessor and Gate-1 state

[Phase 6G-G14.2](contracts/sources/phase_6g_g14_2_final_sanitized_gate_1_authority_alignment.md)
remains the unmodified Gate-1 closure authority:

```text
Phase 6G-G14.1A: Mixed / Narrow — closed with retained limitation
Phase 6G-G14.1B: Mixed / Narrow — closed with retained limitations
Phase 6G-G14.1C: read-only closure decision formalized through G14.2
Phase 6G-G14.2: Closed
Overall v1.0 Gate 1: Mixed / Narrow — accepted with retained bounded limitations
```

Gate 1 applies only to the existing supported source/report baseline reviewed by
G14. It does not validate authentication, PostgreSQL, migration, hosted
deployment, OpenCritic, IsThereAnyDeal, Gamalytic, or new provider-wide behavior.
G15 neither reopens nor downgrades Gate 1.

G14.2's statement that G13 remained current was true when G14.2 was delivered.
G15 prospectively supersedes that current-planning statement without editing,
reinterpreting, or reopening G14.2.

The fixed v0.9 authority remains unchanged:

```text
annotated tag: v0.9-provider-neutral-game-research
tag object: 3146118e5184a0ed50e0f26ab17e54443a47faa1
peeled target: 6f0f503a7367d5b3b5ccaf8d12fa8e583872c005
GitHub Release ID: 370723421
Release title: v0.9 — Provider-Neutral Game Research
draft: false
prerelease: false
latest: true
custom uploaded assets: 0
```

## 3. G13 supersession and status vocabulary

[Phase 6G-G13](contracts/product/phase_6g_g13_v1_0_product_scope_local_first_operating_model_and_post_v1_hosted_postgresql.md)
is **Closed**, retained historical planning authority, and superseded for current
v1.0 planning by G15. It is not rewritten or deleted. Its Model L statements
remain accurate G13 decision-time history but no longer describe the selected
current v1.0 target.

### Current shipped capability

The actual pushed-main runtime remains:

```text
local Python modular monolith
local FastAPI
local React
optional loopback unpacked Chrome/Edge WebExtension
filesystem-backed Automatic Report History
filesystem-backed Project Records
one browser-local Manual Intake draft
seven existing selected-game report families
30 FastAPI method/path operations
30 health capabilities
```

No current user account, authentication, PostgreSQL, hosted deployment, or new
source provider exists.

### Selected revised-v1.0 target

The exact product target is **Bounded Hosted Research Workspace v1.0**.

The exact operating-model label is **Model H — Privately Hosted Individual-
Account v1.0**.

The infrastructure is multi-user only in the technical isolation sense. Product
ownership remains individual-user only:

```text
one account owns its automatic reports, history and sessions
no organizations
no teams
no shared workspaces
no billing
public verified-email self-registration
private owner-isolated workspace data
```

## 4. Revised v1.0 product promise

> **Sign in to a private GMI workspace, select one game, generate and safely save
> a bounded evidence-backed report, then inspect, reopen, download, delete or
> regenerate its exact scope.**

The selected journey is:

```text
choose Create account or Sign in
→ register with email/password at the selected managed IdP when new
→ complete IdP-owned email verification
→ complete OIDC Authorization Code + PKCE callback
→ activate the first verified-login account or sign in to an existing account
→ search for and explicitly select one game
→ generate one explicitly supported bounded report family
→ inspect scope, limitations, Source Records, facts and claims
→ download the current Markdown/JSON response
→ save eligible work under the signed-in user
→ reopen/download/delete a saved report
→ regenerate the exact saved scope
→ inspect and explicitly open its immutable lineage child
→ export personal data or delete the account
→ sign out or revoke sessions
```

**2026-09-10 G17AK supersession:** Custom Analysis, Manual Intake, Structured
Review/analyst decisions, decision briefs and Project Records are not selected for
hosted v1.0. Their local legacy code, fixtures, tests, formats and custody
obligations remain. Project PG and exclusive cloud migration are unscheduled;
reintroduction requires validated user need and separate approval, with no v1.1
promise. [G17AK](contracts/reports/phase_6g_g17ak_v1_report_only_cutover.md) owns this contraction.
G17AH retains restricted Auth0 acceptance and development/activation authority.
The hosted promise above is a target; default runtime remains local filesystem
16/16 and the explicit local legacy workbench preserves historical 30/30.

This remains a bounded research workflow, not a general chatbot, general crawler,
representative-market product, source-truth engine, market-sizing or revenue-
forecasting service, or automatic go-to-market strategy generator.

## 5. Model H operating model

The revised v1.0 target is:

```text
privately hosted React frontend
privately hosted FastAPI backend
public verified-email self-registration
private owner-isolated individual workspaces
Auth0 Customer Identity Cloud as managed OIDC provider
backend-for-frontend authentication boundary
server-side opaque application sessions
PostgreSQL primary persistence
server-owned provider/model credentials
per-user automatic-report/history ownership
TLS-required hosted origin
bounded audit and rate-limit controls
```

The existing local product remains current shipped capability, developer/reviewer
proof, offline fixture/mock proof, and a migration-source compatibility surface.
It is not the revised hosted v1.0 end-user operating model.

The selected v1.0 boundary is:

```text
no local↔hosted automatic sync in v1.0
no dual local/cloud product mode promise
no offline account mode
no local authenticated PostgreSQL product
```

Local CLI, mock, and fixture paths remain useful and must not be removed merely
because the selected target becomes hosted.

Provider and model credentials are platform-owned backend credentials under
server-side secret management and per-user/per-operation quotas. v1.0 selects no
user-supplied provider keys, no provider key in browser storage or report data,
and no billing or subscription system.

## 6. Authentication architecture

The selected architecture is **Auth0 Customer Identity Cloud +
FastAPI backend-for-frontend + PostgreSQL-backed opaque application sessions**.
[G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
selects the exact provider and public-registration architecture. No tenant,
application, route, session, or provider integration is implemented.
[G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the subordinate closed planning authority for the AuthDB-1 through AuthDB-4
database sequence and exact future first-migration boundary. AuthDB-1 remains
unapproved, unimplemented, and not started.

### Required revised-v1.0 scope

```text
public email/password self-registration at the managed IdP
email verification
email/password sign-in through the managed identity provider
logout
password reset/recovery
server-side application-session creation
session rotation after authentication and sensitive changes
idle and absolute expiry
current-session revocation
revoke-all-sessions
rate limiting
progressive abuse throttling
CSRF protection
secure cookie policy
account deletion
data export
security audit events
admin/operator MFA
secret-manager use in hosted environments
```

### Session direction

The browser receives only an opaque application-session identifier. Identity-
provider access and refresh tokens remain server-side when needed. Only secure
hashes of application-session identifiers are stored in PostgreSQL.

Authentication JWTs, access tokens, and refresh tokens must not appear in
`localStorage`, `sessionStorage`, URLs, reports, history, or Project Records.
Cookies must be Secure, HttpOnly, host-only, SameSite=Lax or stricter unless a
later proven flow requires otherwise, and rotated after authentication. G15 does
not freeze an exact cookie name.

State-changing requests require CSRF-token validation, Origin/Referer or
equivalent same-origin validation, and safe failure on missing or mismatched
authority.

### Roles and ownership

The selected roles are exactly:

```text
user
operator_admin
```

A `user` owns only its automatic reports, lineage, regeneration intents, sessions,
exports, and deletion actions in the selected hosted product. `operator_admin`
is for tightly controlled service operation only.

The model selects no ordinary report-content browsing by support staff, default
account impersonation, organizations, teams, shared ownership, or public role
creation. Admin/operator accounts require MFA before production acceptance.
Ordinary-user MFA remains optional post-v1.0 rather than a v1.0 requirement.

### Authentication non-goals

v1.0 does not select anonymous or unverified-email access, Google OAuth, GitHub OAuth,
magic-link-only authentication, organizations, teams, enterprise SSO, billing,
subscriptions, support impersonation, user-supplied provider keys, JWT-in-SPA
authentication, native mobile authentication, public operator registration,
account linking, or account merge. Social login remains unselected.

## 7. PostgreSQL and artifact-persistence direction

PostgreSQL is a required selected revised-v1.0 technology. It is not current
runtime.

The selected application stack is:

```text
PostgreSQL
SQLAlchemy 2.x
psycopg 3
Alembic
```

G15 freezes no exact package version, PostgreSQL patch version, cloud vendor, or
managed database provider.

### Database ownership

PostgreSQL is selected to own:

```text
users
external identity bindings
application sessions
invitations
automatic-report metadata
canonical automatic-report artifacts
report lineage
regeneration-intent durable metadata if later selected
provider-usage metadata
migration/import batches
security and lifecycle audit events
```

### Canonical artifacts

Canonical Markdown and canonical JSON bytes are selected for storage in
PostgreSQL byte columns with relational metadata alongside them.

PostgreSQL `BYTEA` is the selected initial canonical-artifact placement.
Relational or JSONB projections may support querying but are not canonical
authority. No object storage is required for selected v1.0 report artifacts.
PDF, slides, large binary attachments, and object storage remain post-v1.0 or
separately gated.

Every artifact must preserve exact canonical Markdown bytes, exact canonical JSON
bytes, byte count, SHA-256, media type, schema/report family, owner user ID,
report ID, and created timestamp.

### Retention and lineage

The selected hosted target replaces the current global latest-five policy with
**latest five active eligible automatic reports per user**. It preserves immutable
report records, metadata-v1 readability, metadata-v2/lineage-v2 new-record
authority, root/parent/generation continuity, independent parent/child deletion,
no raw-review retention, and no raw provider-payload retention.

The current global latest-five filesystem behavior remains current shipped
capability until a separately approved migration ships.

### Transaction and transport principles

Provider/model calls occur outside database transactions. Validated publication
uses one short atomic transaction in which report metadata, canonical bytes,
lineage, and retention eviction commit together. Provider failure creates no
incomplete durable report. One migration bundle imports atomically. Session
creation, rotation, and revocation use bounded transactions. G15 defines no
executable table DDL.

Future implementation requires bounded connection pooling, a least-privilege
database role, TLS with hostname/certificate verification, no database credential
in frontend/logs/reports, safe migration locking, and observability for pool
pressure, query errors, and migration failures.

### Backup and recovery

Hosted acceptance requires encrypted managed backups, point-in-time recovery,
periodic portable logical export, restore into an isolated environment, artifact
byte/hash verification after restore, documented retention/RPO/RTO, and a rollback
runbook. Exact RPO and RTO values remain for the selected deployment/provider
contract.

## 8. Filesystem migration and rollback principles

G15 freezes migration principles, not implementation.

### Automatic Report History

A future import must inventory every supported active/reconcilable bundle;
validate metadata version, canonical bytes/hashes, and lineage; map local records
to one explicit bootstrap account; preserve report/root/parent IDs when valid;
import each bundle transactionally; record idempotent migration-batch identity;
re-read PostgreSQL bytes for exact parity; retain the old filesystem root read-
only until acceptance; and disable old writes before final cutover.

### Project Records — legacy reference, not a hosted launch dependency

Project-only PostgreSQL/import work is not selected or scheduled under G17AK.
The former import requirements remain historical design reference: preserve
manifest/run/snapshot/decision relationships, metadata-only and explicit D1 opt-in,
quarantine incomplete records, invent no missing values and preserve idempotency
and rollback. Actual custody/export/delete duties cannot be erased if a future
inventory finds held legacy data; they do not require building Project PG first.

### Manual Intake draft

The retained legacy browser `localStorage` draft remains browser-local. Default
React does not discover, read, write or remove it. It is outside hosted v1.0;
there is no automatic server migration, account association or silent sync. A later
explicit import/export feature requires a separate privacy and retention
disclosure.

### Migration safety

Migration requires backup before import, copy before cutover, no silent data loss,
no silent canonical-byte mutation, no lineage loss, no in-place metadata-v1
rewrite, no indefinite dual-read or dual-write, no production cutover without
rollback, and no filesystem deletion during the first accepted migration.

Account deletion and backup documentation must state that application deletion is
not secure erase and provider backup retention may delay physical disappearance.

## 9. Selected source portfolio

G15 selects exactly three pre-v1.0 source targets. They are planning targets, not
current runtime.

| Provider | Selected report dimension | Method class | Revised-v1.0 status |
| --- | --- | --- | --- |
| OpenCritic | Professional critic reception | `official_api_via_marketplace` | Selected conditional target |
| IsThereAnyDeal | Multi-store pricing, discount and price-history context | `official_first_party_api` | Selected conditional target |
| Gamalytic | Estimated commercial performance and engagement | `licensed_or_commercial_data_vendor` | Selected conditional target |

Planning references only:

- OpenCritic: [RapidAPI organization](https://rapidapi.com/organization/opencritic)
  and [OpenCritic API listing](https://rapidapi.com/opencritic-opencritic-default/api/opencritic-api)
- IsThereAnyDeal: [API documentation](https://docs.isthereanydeal.com/)
- Gamalytic: [API reference](https://api.gamalytic.com/reference/)

G15 makes no request to those APIs and freezes no unstable plan price, exact
quota, or claim that commercial use is already cleared.

The selected planning-only implementation order is:

```text
1. OpenCritic
2. IsThereAnyDeal
3. Gamalytic
```

## 10. Third-party API and source-evidence policy

Third-party API use is allowed, but it is not automatically upstream-official,
trusted, licensed, correct, or indefinitely retainable.

The controlled method classes are:

```text
official_first_party_api
official_api_via_marketplace
licensed_or_commercial_data_vendor
managed_extraction_api
community_wrapper
```

The method class must remain visible in provider metadata. Upstream source and
delivery provider remain distinct. A successful response does not prove upstream
authorization or correctness. A commercial subscription does not automatically
grant all upstream text rights. Estimated data is not official data. Managed
extraction is not an upstream official API.

`managed_extraction_api` and `community_wrapper` remain possible future methods
but are not selected in G15's first three-provider portfolio.

Every selected source requires a separately approved provider-specific method
slice covering identity binding; platform/edition granularity; request/response
schema; authentication; cost and rate limits; commercial terms; attribution;
caching/retention; model-visible fields; quotation limits; partial/unavailable
behavior; offline fixtures; live acceptance; and provider exit strategy.

All providers preserve Source Record → Fact → Claim traceability, no truth winner,
no source-count-as-quality claim, no representative-market claim without
methodology, and no silent provider substitution or fallback. Initial provider
implementations must be independently accepted before multi-provider
orchestration.

## 11. Source-specific intended boundaries

### OpenCritic

The intended Source Record type is `opencritic_critic_aggregate`. First method
planning evaluates only bounded fields such as critic aggregate, critic review
count, critics-recommend percentage, provider-defined tier or percentile when
documented, canonical record URL, and retrieval timestamp.

Default exclusions are full critic review text, full article text, user reviews,
unlicensed excerpts, and third-party LLM review summaries. OpenCritic remains
conditional on API-specific commercial-use permission, field-display permission,
attribution, caching, historical retention, Markdown/JSON export, rate limit,
cost, and termination/deletion. It is neither game-identity truth authority nor a
quality truth winner.

### IsThereAnyDeal

The intended Source Record type is `multi_store_price_history`. First method
planning evaluates current best price, regular price, discount percentage,
historical low and date, country scope, observed stores, active bundle context,
and retrieval timestamp.

Private/commercial-use compatibility must be resolved against current terms or
provider contact before implementation approval. Provider URLs and attribution
requirements remain exact; affiliate/provider URL components must not be stripped
or rewritten. Price observation is not sales performance, frequent discounting is
not proof of commercial failure, and one country scope is not universal regional
pricing.

### Gamalytic

The intended Source Record type is
`third_party_commercial_performance_estimate`. First method planning evaluates
bounded numeric estimates such as units sold, gross revenue, followers, wishlist,
DAU, MAU, peak CCU history, regional sales/revenue, retrieval timestamp, and a
provider methodology/version reference when available.

Public claims must say, for example, “Gamalytic estimates …” or “The provider's
estimate indicates …”. Values must never be published as official sales or
official revenue. The provider's LLM review-sentiment endpoint is excluded from
the first method because it overlaps GMI's bounded Steam Review → Fact → Claim
path without the same evidence-control contract.

The first implementation for each provider must use one explicit provider-
specific report family or one explicitly versioned new provider-specific variant.
G15 does not silently modify the existing seven report families. A unified
expanded report may be considered only after all included providers have
independent method and runtime acceptance.

## 12. Minimum, preferred, and deferred scope

### Minimum credible revised v1.0

The minimum requires a privately hosted individual-account product, managed OIDC-
compatible authentication, PostgreSQL primary persistence, per-user ownership and
isolation, an applicable Report History filesystem migration/import path,
backup/restore and rollback, and at least one of the three selected new source
dimensions. Project repositories and Project-only migration are not prerequisites
for BFF, report migration or release; remaining account/security/data/ops gates
are unchanged.

If none of the three providers passes its method, legal, runtime, and live-
acceptance gates, G15's source-expansion target is not met and Gate 5 may not
proceed without a new explicit rebaseline.

### Preferred revised v1.0

The preferred scope includes OpenCritic, IsThereAnyDeal, and Gamalytic. A provider
may leave preferred scope only through a separately approved provider-specific
go/no-go or rebaseline record before formal Gate 2 and Gate 5 scope freeze.

### Deferred scope

The full aspirational pre-v1.0 scope is not selected. Organizations, teams,
billing, social OAuth, local/cloud sync, more market-data providers,
general crawler/source orchestration, bilingual UI/report generation, and browser-
store distribution remain post-v1.0 or separately gated.

## 13. Language, browser, and WebExtension decisions

The retained language contract is:

```text
UI language: English
generated report prose: English
identity/profile metadata preference: English or Simplified Chinese
Steam review acquisition: English plus Simplified Chinese
review language: not nationality, geography, region or market representation
```

English/Chinese UI and generated-report switching remain post-v1.0.

The shipped WebExtension remains local, loopback-origin, unpacked Chrome/Edge,
and exact-active-tab handoff. It does not automatically work with a future hosted
origin. Retaining browser-assisted report families requires a separate hosted-
origin WebExtension security and delivery contract covering hosted-origin
permission, account/session binding, pairing and CSRF interaction, distribution
or controlled installation, version/update policy, Chrome/Edge support, no
Cookie/account import, and no browser-state expansion.

G15 changes no current manifest, permission, protocol, or build. If later hosted
adaptation fails, the report-family support matrix must be explicitly rebaselined.

## 14. Revised mandatory gates

### Gate 1

**Overall v1.0 Gate 1: Mixed / Narrow — accepted with retained bounded
limitations.** It is closed and unchanged.

### Required pre-Gate-2 work

Formal Gate 2 is preceded by:

```text
hosted/auth threat-model and architecture completion
PostgreSQL schema/persistence/migration implementation
account/session/authorization implementation
provider-specific source-method decisions
one-provider-at-a-time source implementations
source-specific offline and live acceptance
hosted frontend/backend deployment foundation
TLS/secrets/rate-limit/audit/observability foundation
filesystem migration rehearsal
formative internal usability and failure-recovery testing
```

### Gate 2

Gate 2 remains mandatory, eligible only after required pre-Gate-2 work, not
approved, and not started. It requires at least three non-developer participants
and at least four games across participants.

It tests the final included scope: public registration, email verification,
first-account activation, sign-in/sign-out/recovery;
select and generate; evidence and limitation inspection; save/reopen/download/
delete; same-scope regeneration; account/session recovery; source-unavailable
behavior; history/lineage comprehension; and data export/deletion comprehension.
The tasks cover the contracted automatic-report/account loop, without requiring
legacy Custom or decision workflows. Developer/Codex-operated product-proxy
evidence does not count.

### Gate 3

Gate 3 expands to cover the existing Vite advisory decision; accessibility;
Windows/Chrome/Edge support; native download completion; startup/deployment
guidance; hosted configuration/secrets; auth/session/CSRF security;
authorization/cross-user isolation; rate limits/abuse controls; PostgreSQL from
zero; filesystem import/rollback; backup/restore/PITR drill; metadata-v1/v2 and
lineage compatibility; account deletion/export; provider cost/quota handling;
source attribution/licensing review and live acceptance; dependency/license/
vulnerability inventory; reproducible artifacts; and incident/recovery runbooks.
Existing warning thresholds must not be raised or suppressed to obtain a pass.

### Gates 4 through 6

Gate 4 retains the separate public/private repository decision; private hosting
does not decide repository visibility. G15 performs no repository metadata action.

Gate 5 must freeze the exact main SHA/tree, hosted model, identity provider,
PostgreSQL/migration versions, final source portfolio, support matrix, API/schema
compatibility, security/user-validation evidence, backup/restore evidence, source-
method/license evidence, artifacts/hashes, upgrade notes, known limitations, and
tag/Release proposal.

Only a separately Release-qualified Gate 6 contract may create an exact annotated
tag and GitHub Release. G15 does not guess a v1.0 tag name.

## 15. Dependency graph and roadmap

The graph and checkpoint inventories below preserve G15's historical sequencing.
The current parallel work packages, non-additive estimates and development versus
activation dependencies are governed by G17AH Sections 7–9; historical graph
edges do not block unrelated offline database, HTTP, source or hosting design.

```mermaid
flowchart TD
    G15["G15 planning rebaseline"]
    G16A["G16A PostgreSQL architecture<br/>closed planning"]
    G16B["G16B workspace and empty schema<br/>implemented foundation"]
    G16C["G16C four-table schema<br/>implemented foundation"]
    G16D["G16D repositories and UoW<br/>implemented foundation"]
    G16E["G16E ownership and RLS<br/>closed planning freeze"]
    DB1["G16F/G16F.1 security runtime slice 1<br/>implemented"]
    DB2["G16G security runtime slice 2<br/>implemented; g16g0003 head"]
    AUTHPLAN["G16H Auth0/public-registration architecture<br/>Closed planning; no runtime"]
    AUTHDBPLAN["G16J AuthDB-1 through AuthDB-4 contract<br/>Closed planning; no runtime"]
    AUTHDB["AuthDB-1 attempt/audit foundation<br/>not approved / not implemented"]
    AUTHSVC["Future provider-neutral auth/session services<br/>not approved / not implemented"]
    AUTHADAPTER["Future Auth0 adapter<br/>not approved / not implemented"]
    METHODS["Provider-method planning"]
    AUTH["Future authentication runtime / BFF composition<br/>not approved / not implemented"]
    SOURCES["Future provider runtimes<br/>not implemented"]
    HOST["Future hosted deployment<br/>not implemented"]
    FORMATIVE["Future formative internal usability<br/>not started"]
    GATE2["Future formal Gate 2<br/>not approved / not started"]
    GATE3["Future Gate 3<br/>not started"]
    GATE4["Future Gate 4<br/>not started"]
    GATE5["Future Gate 5<br/>not started"]
    GATE6["Future Gate 6<br/>not started"]

    G15 --> G16A
    G16A --> G16B
    G16B --> G16C
    G16C --> G16D
    G16D --> G16E
    G16E --> DB1
    DB1 --> DB2

    DB2 --> AUTHPLAN
    G15 --> AUTHPLAN
    G15 --> METHODS
    G16E --> METHODS

    AUTHPLAN --> AUTHDBPLAN
    AUTHDBPLAN --> AUTHDB
    AUTHDB --> AUTHSVC
    AUTHSVC --> AUTHADAPTER
    AUTHADAPTER --> AUTH

    METHODS --> SOURCES
    DB2 --> SOURCES
    AUTH --> SOURCES

    DB2 --> HOST
    AUTH --> HOST
    SOURCES --> HOST

    HOST --> FORMATIVE
    FORMATIVE --> GATE2
    GATE2 --> GATE3
    GATE3 --> GATE4
    GATE4 --> GATE5
    GATE5 --> GATE6
```

G16A and G16E are closed planning authorities; G16B through G16D are implemented
foundations; G16F/G16F.1 implement security runtime slice 1; G16G historically
implements runtime slice 2 at `g16g0003`. G16H closes the Auth0/public verified-
email registration architecture only. G16I removes the unused dormant invitation
capability and leaves `g16i0004` as the current four-revision security head with
three account tables. Public verified-email registration remains unchanged and
invitation-free; the authentication mutation foundation remains the next
unapproved database/authentication step. G16J closes only the four-part
decomposition and exact AuthDB-1 contract; it creates no `g16j0005` migration,
role, table, function, Session/UoW, or runtime composition.
Authentication database mutation, provider-neutral services, Auth0 adapter,
runtime/BFF composition, source runtimes, and hosted deployment remain not
approved and not implemented.

Auth0 Customer Identity Cloud remains selected without a tenant or application
being created by this record. Actual issuer/audience/client, redirect URI, region,
plan and credentials must pass the applicable G16H and G17AH acceptance before
live/hosted composition is accepted. Separately approved offline database/BFF/
React work may use accepted interfaces and synthetic settings first. This does
not admit real users, freeze invented literals or weaken authentication controls.

Authentication implementation and provider-method planning remain parallel tracks.
Provider-method decisions do not depend on authentication implementation. Final
provider runtime requires its accepted method, the ownership/RLS and
authentication foundations, user ownership, secrets, quota/cost ownership, and
persistence contracts. Hosted deployment requires the database, authentication,
and final included provider runtime. G15 assigns no future phase number.

## 16. Privacy, security, and operational requirements

Future implementation must enforce per-user ownership at every read, write,
download, deletion, regeneration, lineage, and export boundary. It must use
server-side secret management, TLS, least-privilege database access, hashed
session identifiers, CSRF and same-origin checks, bounded audit events, rate
limits, progressive abuse throttling, and admin MFA.

Reports, Project Records, logs, exports, audit events, and provider-usage metadata
must not contain authentication tokens, provider keys, database credentials, raw
provider payloads, or raw Steam reviews. Operator access must be purpose-limited;
ordinary content browsing and default impersonation are not selected.

Provider retention, licensing, caching, attribution, export, termination, and
deletion terms require current source-specific evidence. A successful request or
paid plan is not sufficient acceptance. Backup retention, account deletion,
incident response, restore verification, quotas, pool pressure, provider cost, and
provider exit behavior require documented operational ownership before release.

## 17. Explicit non-goals

G15 does not implement or approve execution of an identity-provider signup or
tenant, email service, database server/schema/migration/adapter, authentication
endpoint, login UI, session cookie, CSRF token, rate limiter, admin interface,
account export/delete runtime, hosted domain/TLS, deployment platform, background
worker/queue, provider request/key, new API route/health capability/public schema/
report family/Source Record runtime, current-report-family mutation, source
fallback, crawler, scraper, repository-visibility transition, version bump, tag,
or GitHub Release.

G15 originally selected no exact OIDC or email provider. G16H prospectively
selects Auth0 Customer Identity Cloud and Resend only as Auth0's production email
delivery transport; it creates/configures neither. A GMI-originated notification
provider remains deferred. Cloud, managed PostgreSQL, deployment, exact package,
billing, organization, object-storage, and background-job vendors remain
unselected.

## 18. Verification boundary

G15 requires proportional Markdown/static verification: exact five-path material
scope, text-only mode preservation, complete unstaged/staged review, staged/worktree
blob equality, heading/fence/table/Mermaid/link validation, strict UTF-8 without
BOM, LF/final newline, no trailing whitespace, privacy/secret/path review,
authority-contradiction scans, and `git diff --check`.

The following are **OMITTED — NOT PASSED** because G15 changes planning documents
only:

```text
Ruff
mypy
pytest
offline CLI acceptance
frontend typecheck
Vitest
frontend build
WebExtension tests/build
browser acceptance
real Chrome acceptance
native Windows download acceptance
live provider/model execution
OpenCritic execution
IsThereAnyDeal execution
Gamalytic execution
database tests
authentication tests
migration tests
deployment tests
security penetration tests
```

Prior runtime results are not reused as newly executed G15 gates.

## 19. Delivery

The approved delivery path is a local-only feature branch, one verified five-file
material commit titled `docs: rebaseline v1 hosted operating model`, a fresh moved-
main guard, direct fast-forward of local `main`, first push and reconciliation,
one compact two-file pushed-status correction, second push, and final native/
direct/GitHub reconciliation.

No pull request, remote feature branch, merge commit, force push, tag, Release,
asset, repository-metadata action, provider execution, credential access, or
runtime change is part of G15.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Later G16K implementation relationship

[G16K](contracts/identity/phase_6g_g16k_authentication_capability_oidc_attempt_and_minimal_security_audit_foundation.md)
later implements only G16J's AuthDB-1 database/persistence foundation. This does
not alter Model H, the selected source portfolio, the filesystem-backed 30/30
application, or the decision-time facts in this document; it is not a login or
registration capability.

## Later G16L planning relationship

[G16L](contracts/identity/phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path.md)
later splits AuthDB-2 and freezes only the future verified absent-binding
activation plus first-session `g16l0006` contract. It neither implements that
revision nor changes Model H, the selected source portfolio, Gate 2, or the
filesystem-backed 30/30 application. Existing-binding sign-in and repeat session
issuance remain a descriptive, separately approved remainder.

## Later G16M implementation relationship

[G16M](contracts/identity/phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
later implements only G16L's AuthDB-2A first sub-slice at `g16l0006` as an
uncomposed database/persistence foundation. It does not alter Model H, the
selected source portfolio, Gate 2, or the current filesystem-backed 30/30
application, and it is not a hosted signup capability. AuthDB-2B and all BFF,
Auth0, Cookie/CSRF, deployment, and account-experience work remain future.

## Later G16N planning relationship

[G16N](contracts/identity/phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path.md)
later splits AuthDB-2B and freezes only future `g16n0007` for existing-binding
sign-in, repeat application-session issuance, and a hard maximum of ten active
sessions without eviction. Eviction remains a separately approved descriptive
follow-on. G16N creates no migration or runtime and does not alter Model H, the
selected source portfolio, Gate 2, or the filesystem-backed 30/30 application.

## Later G16O implementation relationship

[G16O](contracts/identity/phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements exactly G16N's hard-cap, no-eviction first sub-slice at
`g16n0007` as an uncomposed database/persistence foundation. This does not alter
Model H, the conditional source portfolio, Gate 2, or the filesystem-backed
30/30 application, and it is not a hosted login capability. Stable least-
recently-seen eviction, Auth0, BFF, Cookie/CSRF, and deployment remain future.

## Later G16P planning relationship

[G16P](contracts/identity/phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition.md)
later closes the planning-only capacity-eviction decomposition and freezes future
`g16p0008` as an in-place evolution of the existing sign-in signature. The exact
contract adds one stable count-ten victim, revocation/audit semantics, neutral
terminal-event ownership, v1/v2 replay compatibility, one ACL group, and no
policy or net function-signature delta. It creates no migration or runtime and
does not alter Model H, the conditional source portfolio, Gate 2, current
`g16n0007`, or the filesystem-backed 30/30 application. Eviction implementation,
Auth0, BFF, Cookie/CSRF, and deployment remain future.

[G16Q](contracts/identity/phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements that exact G16P contract at `g16p0008` as an uncomposed
foundation. It does not alter Model H, the conditional source portfolio, Gate 2,
or the filesystem-backed 30/30 application, and it is not hosted login.

## Later G16R AuthDB-3 planning relationship

[G16R](contracts/identity/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
later closes the planning-only AuthDB-3 decomposition and freezes only future
`g16r0009` for current-session touch/idle refresh and local current-session
revocation. Rotation and own-session inventory/set revocation remain deferred.
G16R changes neither Model H nor the conditional source portfolio or Gate 2,
and creates no runtime, hosted login, provider integration, or FastAPI database
composition. Current head remains `g16p0008` and the current product remains
filesystem-backed 30/30.

## Later G16S current-session lifecycle implementation relationship

[G16S](contracts/identity/phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
later implements only the corrected AuthDB-3A database contract at `g16r0009`.
Its function-only touch and local revocation remain uncomposed. This does not
change G15's decision-time hosted-product, Auth0, BFF, Cookie/CSRF, source-
portfolio, deployment, or Gate-2 authority; the current application remains
filesystem-backed 30/30.

## Later G16T application-session rotation planning relationship

[G16T](contracts/identity/phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration.md)
later closes only the exact AuthDB-3B planning contract. It freezes future
`g16t0010` for one in-place same-row rotation function with unchanged session
identity and active count, no grace, exact audit/locking/ACL/downgrade
semantics, and future PostgreSQL acceptance. G16T creates no runtime and does
not alter Model H, Auth0/BFF/Cookie/CSRF sequencing, conditional source
portfolio, deployment, Gate 2, or the current filesystem-backed 30/30 product.
Current database head remains `g16r0009`.

## Later G16U application-session rotation implementation relationship

[G16U](contracts/identity/phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements G16T's exact AuthDB-3B contract at current head `g16t0010` as
one function-only, same-row rotation foundation. G15's Model H, hosted-product,
Auth0/BFF/Cookie/CSRF, source-portfolio, deployment, and Gate-2 authority remain
unchanged. The current application remains filesystem-backed 30/30; AuthDB-3C
and AuthDB-4 remain future.

## Later G16V own-session management planning relationship

[G16V](contracts/identity/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path.md)
later closes only the exact AuthDB-3C planning contract. It freezes future
`g16v0011` for one owner-safe active-session summary, service-derived current
marker, authenticated session-access narrowing, and two function-only own-
session revocation mutations. G16V does not change G15's Model H, Auth0/BFF/
Cookie/CSRF, conditional source portfolio, deployment, or Gate-2 authority.
Current head remains `g16t0010`, the filesystem-backed application remains
30/30, and AuthDB-3C runtime and AuthDB-4 remain future.

## Later G16W own-session management implementation relationship

[G16W](contracts/identity/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements the exact G16V AuthDB-3C persistence contract at linear head
`g16v0011`: an owner-safe authenticated summary and two function-only own-
session revocations with narrower direct session privileges. G15's Model H,
Auth0/BFF/Cookie/CSRF, source portfolio, deployment, and Gate-2 decisions remain
unchanged. The current application is still filesystem-backed 30/30; the
current-marker service, browser authentication composition, and AuthDB-4 remain
future.

## Later G16X provider-neutral session-service planning relationship

[G16X](contracts/identity/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap.md)
later closes planning only for Outcome B's provider-neutral service split after
the AuthDB-3 persistence family closes at `g16v0011`. It freezes SessionSvc-1 as
the exact first future runtime candidate for opaque token/keyring/digest/
advisory-key derivation, current-session proof, touch, and safe context;
SessionSvc-2 and SessionSvc-3 remain bounded but unapproved future slices. This
prospective roadmap alignment does not rewrite G15's decision-time Model H,
hosted-product, Auth0/BFF/Cookie/CSRF, selected-source, deployment, or Gate-2
decisions. The current application remains filesystem-backed 30/30, and no
SessionSvc, OIDC, Auth0, BFF, Cookie, CSRF, or React account runtime is
implemented.

## Later G16Y SessionSvc-1 implementation relationship

[G16Y](contracts/identity/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session.md)
later implements only G16X SessionSvc-1 as an accepted but uncomposed
provider-neutral Python foundation. This prospective roadmap advancement does
not rewrite G15's Model H, hosted-product, selected source portfolio, deployment,
Gate, Auth0/OIDC, BFF, Cookie/CSRF, or decision-time scope. SessionSvc-2,
SessionSvc-3, AuthDB-4, and all current-application authentication composition
remain future; the shipped application stays filesystem-backed at exact 30/30.

## Later G16Z SessionSvc-2 planning relationship

[G16Z](contracts/identity/phase_6g_g16z_session_svc_2_contract_freeze.md)
later closes planning only for Outcome B's split of SessionSvc-2 into future 2A
private proof handoff/session-bound CSRF bootstrap and future 2B same-origin JSON
mutation guarding. Only 2A is frozen as the exact first future runtime candidate;
both remain unapproved and unimplemented. This prospective roadmap refinement
does not rewrite G15's Model H, source portfolio, deployment, Gate, Auth0/OIDC,
BFF, Cookie/CSRF, or decision-time body. The current product remains
filesystem-backed and PostgreSQL-uncomposed at exact 30/30.

## Later G17A SessionSvc-2A implementation relationship

[G17A](contracts/identity/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later implements only G16Z/G16Z.1 SessionSvc-2A as an accepted but uncomposed
provider-neutral Python foundation. The private current-session proof handoff,
separate CSRF HMAC keyring, private `c1` derivation, and safe bootstrap advance
the prospective roadmap without rewriting G15's Model H, selected source
portfolio, deployment direction, Gate requirements, Auth0/OIDC/BFF sequencing,
or decision-time body. SessionSvc-2B, SessionSvc-3, AuthDB-4, and all
current-application authentication composition remain future; the shipped
application stays filesystem-backed at exact 30/30.

## Later G17B SessionSvc-2B contract-freeze relationship

[G17B](contracts/identity/phase_6g_g17b_session_svc_2b_contract_freeze.md) later selects and
freezes one bounded provider-neutral SessionSvc-2B guard contract. It resolves
the remaining parser, API, ordering, call-count, result, privacy, path, and
acceptance decisions without changing G15's Model H, source portfolio,
deployment, Gates, Auth0/OIDC/BFF sequence, or decision-time body. SessionSvc-2B
runtime and every current-application authentication edge remain future; the
shipped application stays filesystem-backed at exact 30/30.

## Later G17C SessionSvc-2B implementation relationship

[G17C](contracts/identity/phase_6g_g17c_session_mutation_guard_runtime_foundation.md) later
implements and accepts exactly G17B's provider-neutral mutation-guard contract.
This bounded roadmap advancement does not rewrite G15's Model H, selected source
portfolio, deployment direction, Gates, Auth0/OIDC/BFF sequence, or
decision-time body. The guard remains uncomposed and not user-facing; complete
browser CSRF protection, SessionSvc-3, AuthDB-4, and all current-application
authentication composition remain future. The shipped application stays
filesystem-backed and PostgreSQL-uncomposed at exact 30/30.

## Later G17D SessionSvc-3 contract-freeze relationship

[G17D](contracts/identity/phase_6g_g17d_session_svc_3_contract_freeze.md) later selects three
bounded future SessionSvc-3 runtimes and freezes only 3A as the exact first
runtime contract, with Phase 6G-G17E reserved but not approved. It also records
future private mutation-material and safe browser metadata ownership without
changing runtime or database authority. This prospective roadmap refinement does
not rewrite G15's Model H, selected source portfolio, deployment direction,
Gates, Auth0/OIDC/BFF sequence, or decision-time body. G17C remains Closed;
SessionSvc-1/2A/2B remain implemented and uncomposed; the shipped application
stays filesystem-backed and PostgreSQL-uncomposed at exact 30/30.

## Later G17E SessionSvc-3A implementation relationship

[G17E](contracts/identity/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) later
implements and accepts only G17D/G17D.1 SessionSvc-3A as an uncomposed provider-
neutral backend foundation. It uses one public current-session resolution, one
independent inventory observation, and one owner-bound summary read followed by
explicit rollback and post-close validation. This does not rewrite G15's Model
H, selected source portfolio, deployment direction, Gates, or Auth0/OIDC/BFF
sequence. The current application remains filesystem-backed and PostgreSQL-
uncomposed at exact 30/30; SessionSvc-3B/3C, AuthDB-4, Cookie transport, React
account/session UX, and every hosted composition edge remain future.

## Later G17F SessionSvc-3B contract-freeze relationship

[G17F](contracts/identity/phase_6g_g17f_session_rotation_contract_freeze.md) later selects one
bounded future SessionSvc-3B runtime and reserves G17G without approving it.
It freezes private guard material, exact token-codec identity, guard-owned
replacement c1, shared safe browser metadata, rotation-specific Cookie/result
semantics, generic-unavailable Cookie retention, and commit/close/response-loss
handling. This docs-only refinement does not rewrite G15's Model H, source
order, deployment direction, BFF convergence, or Gates. The current application
remains filesystem-backed and PostgreSQL-uncomposed at exact 30/30.

## Later G17G SessionSvc-3B runtime relationship

[G17G](contracts/identity/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
implements G17F's bounded provider-neutral rotation service without changing
G15's Model H, selected-source portfolio, hosted direction, Auth0/OIDC/BFF
sequence, or Gates. One fresh `s1`/digest and replacement `c1` are prepared
request-locally and one unchanged function-only auth UoW performs same-row
rotation. The service is accepted but uncomposed and not user-facing; no
credential crosses HTTP. The current filesystem-backed application and exact
30/30 inventory remain unchanged, while SessionSvc-3C, AuthDB-4, browser Cookie
transport, React, and hosted composition remain future.

## Later G17H SessionSvc-3C contract-freeze relationship

[G17H](contracts/identity/phase_6g_g17h_session_revocation_contract_freeze.md) later freezes one
bounded future SessionSvc-3C service owning current, one-other, and all-session
revocation. It reuses the existing guard material, lock, auth UoW/gateway, and
database functions while preserving operation-specific Cookie, no-oracle,
commit/close, HTTP-response-loss, and provider-logout ownership. G17I is reserved
only and remains unapproved. This docs-only refinement does not rewrite G15's
Model H, public verified-email self-registration, selected-source order,
PostgreSQL/filesystem-migration direction, hosted operations, or Gates. The
current application remains filesystem-backed and PostgreSQL-uncomposed at exact
30/30 with no auth/session API or Cookie/CSRF transport.

## Later G17I relationship

G17I separately implements and accepts the provider-neutral SessionSvc-3C
application-service foundation frozen by G17H. It does not revise Model H,
public verified-email registration, source ordering, PostgreSQL migration
direction, hosted operations, or Gates. Logout/provider execution, BFF Cookie
transport, application composition, and hosted readiness remain future. The
implemented service is uncomposed and not user-facing, and the current product
remains filesystem-backed 30/30.

## Later G17K OIDC initiation relationship

[G17K](contracts/identity/phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md)
later implements and accepts only the first provider-neutral OIDC Core runtime
frozen by G17J. It composes short-lived K2/HMAC/PKCE material with the existing
AuthDB-1 create operation but remains uncomposed and not user-facing. It does not
revise Model H, Auth0 selection, public verified-email registration, selected-
source ordering, PostgreSQL/filesystem-migration direction, hosted operations,
or Gates. Provider discovery, redirect transport, callback/JWT validation,
AuthDB-2 handoff, browser authentication, and hosted readiness remain future;
the shipped application remains filesystem-backed 30/30.

## Later G17M OIDC protocol-metadata relationship

[G17M](contracts/identity/phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md) later
implements and accepts G17L Runtime 2A: strict bounded JSON/HTTP, exact-origin
discovery, discovery/JWKS caching, bounded RSA key selection, authorization
adaptation, and a provider-neutral façade. It remains uncomposed, not user-
facing, and network-capable only when explicitly composed; acceptance uses only
MockTransport and makes zero live provider requests. It does not revise Model H,
Auth0 selection, registration, PostgreSQL/filesystem-migration direction,
selected-source ordering, hosted operations, or Gates. Runtime 2B, browser
authentication, BFF transport, and hosted readiness remain future; the shipped
application remains filesystem-backed 30/30.

## Later G17N OIDC token-validation relationship

[G17N](contracts/identity/phase_6g_g17n_oidc_token_validation_runtime_foundation.md) later
implements and accepts only G17L Runtime 2B: confidential code exchange, strict
compact-JWS/JWK processing, fixed-RS256 PyJWT verification, bounded OIDC claim
and token/code-hash validation, and a pure provider-claim policy seam. It reuses
the G17M adapter lifecycle, remains uncomposed and not user-facing, and is
accepted with MockTransport and ephemeral local keys with zero live provider
requests. It does not compose Auth0, FastAPI, Cookie/header transport, callback
consume, nonce binding, AuthDB activation/sign-in, PostgreSQL startup, or React;
the shipped product remains filesystem-backed at exactly 30/30.

## Later G17O OIDC callback-contract relationship

[G17O](contracts/identity/phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md) later
closes G17N.1 as Pass and freezes provider-neutral Runtime 3 as one future
callback service over exact code/error request records. Attempt consumption
commits and closes before one optional provider exchange; exact unavailable also
commits, T1 always clears the transaction Cookie, F1 preserves the existing
failure taxonomy, and nonce proof reuses the one K2 bundle. The resulting
identity and handoff remain private; Runtime 4 still owns email normalization,
lookup, AuthDB-2 mutation, and session issuance.

G17O changes no Model H decision, Auth0 selection, selected-source order,
minimum/preferred/deferred v1.0 scope, PostgreSQL/filesystem-migration
direction, hosted operations, or Gates. Runtime 3 remains unimplemented,
unapproved for runtime, uncomposed, and not user-facing; G17P is reserved only.
The shipped product remains filesystem-backed at 30/30.

## Later G17P OIDC callback-runtime relationship

[G17P](contracts/identity/phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
closes G17O as Pass and implements/accepts provider-neutral Runtime 3. The
service consumes through unchanged AuthDB-1, commits and closes before at most
one injected Runtime-2 exchange, applies T1 and F1, performs same-K2 nonce
binding, and returns only private Runtime-4 handoff material. It remains
uncomposed and not user-facing and adds no current FastAPI, Auth0, BFF, Cookie,
account, session, storage, migration, source-portfolio, or hosted-operation edge.

G17P changes no Model H decision, selected-source order, minimum/preferred/
deferred v1.0 scope, PostgreSQL/filesystem-migration direction, or Gates. After
G17P closure, the non-schedule planning estimates are:

| Estimate | Remaining material slices |
| --- | ---: |
| Minimum credible gross remaining | 34–59 |
| Preferred gross remaining | 40–69 |
| Minimum critical-path depth | 15–24 |
| Preferred critical-path depth | 17–27 |

These ranges are planning estimates, not schedules. The shipped product remains
filesystem-backed at exact 30/30.

## Later G17Q Runtime-4 exact-contract relationship

[G17Q](contracts/identity/phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later closes G17P as Pass and selects Outcome B for Runtime 4: one docs-only
freeze, future G17R normalization/security primitives, then future G17S
pre-auth/AuthDB-2/session-credential orchestration. G17Q changes no Model H
decision, selected-source portfolio, minimum/preferred/deferred v1.0 scope,
PostgreSQL/filesystem-migration direction, or Gates 2–6. G17R and G17S are
reserved only and remain unapproved, unimplemented, and not started.

After G17Q closure, the non-schedule planning estimates are:

| Estimate | Remaining material slices |
| --- | ---: |
| Minimum credible gross remaining | 34–59 |
| Preferred gross remaining | 40–69 |
| Minimum critical-path depth | 15–24 |
| Preferred critical-path depth | 17–27 |
| Minimum parallelizable workload | approximately 19–35 slice-equivalents |
| Preferred parallelizable workload | approximately 23–42 slice-equivalents |

The critical path remains G17R, G17S, Auth0/provider convergence, FastAPI BFF
and Cookie/session composition, React authentication UX, hosted convergence,
formative testing, and Gates 2–6. Parallel AuthDB-4, report/project PostgreSQL
persistence and migration, export/deletion, selected-source, and hosted
operations planning remains intact. These are slice estimates, not calendar
schedules; the shipped product remains filesystem-backed at exact 30/30.

## Later G17R Runtime-4A implementation relationship

[G17R](contracts/identity/phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later closes G17Q as Pass and implements only the pure, uncomposed Runtime-4A
normalization and auth-mutation security prerequisite. It changes no Model H,
selected-source portfolio, Gates 2–6, hosted/PostgreSQL direction, or current
filesystem-backed 30/30 product. G17S, Auth0/provider convergence, FastAPI BFF,
Cookie/session composition, React authentication UX, and hosted convergence
remain future.

Post-G17R non-schedule estimates are:

| Estimate | Remaining material slices |
| --- | ---: |
| Minimum credible gross remaining | 33–58 |
| Preferred gross remaining | 39–68 |
| Minimum critical-path depth | 14–23 |
| Preferred critical-path depth | 16–26 |
| Minimum parallelizable workload | approximately 19–35 slice-equivalents |
| Preferred parallelizable workload | approximately 23–42 slice-equivalents |

## Later G17S Runtime-4B implementation relationship

[G17S](contracts/identity/phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later closes G17R as Pass and implements the provider-neutral, uncomposed
Runtime-4B handoff service. It changes no Model H decision, selected-source
portfolio, Gates 2–6, PostgreSQL/filesystem-migration direction, or current
filesystem-backed 30/30 product. Auth0/provider convergence, FastAPI BFF and
Cookie/session composition, React authentication UX, and hosted convergence
remain future.

Post-G17S non-schedule estimates are:

| Estimate | Remaining material slices |
| --- | ---: |
| Minimum credible gross remaining | 32–57 |
| Preferred gross remaining | 38–67 |
| Minimum critical-path depth | 13–22 |
| Preferred critical-path depth | 15–25 |
| Minimum parallelizable workload | approximately 19–35 slice-equivalents |
| Preferred parallelizable workload | approximately 23–42 slice-equivalents |

## Later G17T Auth0 composition-contract relationship

[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later closes G17S as Pass and freezes the docs-only Auth0 hosted-authentication
contract through P1/A1/C1/T1/I1/S1/L1/M5/D2. It leaves Model H, the selected
source portfolio, Gates 2–6, database and filesystem-migration direction, and
the filesystem-backed 30/30 product unchanged. G17U is reserved only; provider
resources, live acceptance, the BFF and user-facing authentication remain
unapproved and absent.

Post-G17T estimates are 34–61 minimum or 41–72 preferred gross material slices,
14–24 minimum or 16–27 preferred critical-path slices, and approximately 20–37
minimum or 25–45 preferred parallelizable slice-equivalents. Authentication
composition accounts for approximately 9–14 minimum or 11–17 preferred slices.
Unchanged database estimates remain 4–7 for AuthDB-4, 11–18 for complete v1.0
database/data persistence before hosted recovery, and 13–22 including managed
PostgreSQL plus backup/PITR/restore. These remain slice estimates rather than
calendar schedules.
