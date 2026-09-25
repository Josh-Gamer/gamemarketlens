# Phase 6G-G17S — Provider-Neutral OIDC Runtime-4B Authentication Handoff Foundation

## 1. Status, classification, and starting authority

G17S is **implemented**, **accepted**, **uncomposed**, and **not user-facing**.
It is the synchronous, provider-neutral Runtime-4B application-service
foundation. Starting pushed `main` was
`e71282f282aa37b57e1fccf5498accf30f553ab0`, titled
`docs: record Phase 6G-G17R push status`, with tree
`dfdfa21396c6fa6fc9dee20b363561cd71d8a2b8` and sole parent
`5c3691120185d7771fffd4475ab93005351caacd`.

The fixed annotated `v0.9-provider-neutral-game-research` tag remains object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release 370723421 remains
published, non-prerelease, latest, and without custom assets. G17S is not
Release-qualified.

## 2. G17R closure

Independent closure verdict: **Pass**. Correction required: **No**. Hardening
required: **No**. Hidden blocking contradiction: **No**. G17S readiness:
**Ready**. The review reconfirmed G17R's linear material/status identities,
19-path 2251/18 and two-path 225/0 shapes, four new Python owners, exact direct
`idna>=3.19,<3.20`, normalization profile, mutation-key epochs, four lock
domains, activation-v1/sign-in-v2 framing, known-answer parity, 28 exports, five
equality owners, `g16v0011`, and filesystem-backed 30/30 preservation.

G17R's Python 3.13.11, normalization/security owner, 4353-test, Offline CLI,
static, and PostgreSQL records remain historical G17R evidence. They are not
relabeled as G17S execution.

## 3. Exact material boundary

The material boundary is exactly 19 paths: four new files and 15 bounded current
documentation updates. The new files are one production module, one unit owner,
one PostgreSQL integration owner, and this Markdown authority. Exactly three new
Python paths are added. Existing Python modifications, dependency changes,
storage changes, migrations, configuration, API changes, frontend changes, and
WebExtension changes are all zero.

## 4. Direct-module surface

`authentication/oidc_handoff.py` exports exactly:

```text
ApplicationSessionCredentialIntent
OidcAuthenticationHandoffRequest
OidcAuthenticationHandoffOutcome
OidcAuthenticationHandoffResult
OidcAuthenticationHandoffService
```

The enum is an `Enum`, in exact `SESSION_READY` / `RESTART_REQUIRED` order with
values `session_ready` / `restart_required`. The three records are frozen,
slotted, dictionary-free, serializer-free, and redacted. Credential fields are
`session_cookie_value`, `absolute_expires_at`; request fields are
`callback_handoff`, `client_metadata`; result fields are `outcome`,
`session_credential_intent`, `return_destination`. None is re-exported from the
28-name authentication package root, so no sixth equality owner is created.

## 5. Constructor and method

The keyword-only service constructor takes, in order, `pre_auth_uow_factory`,
`auth_uow_factory`, `session_token_codec`, `auth_mutation_hmac_keyring`,
`wall_clock`, and `uuid_factory`. Callable dependencies must be synchronous;
coroutine functions and async-callable objects are rejected. Construction does
no normalization, clock, UUID, entropy, HMAC, UoW, database, or network work.
The only public method is `complete_handoff(request)`.

## 6. Input and Runtime-3 handoff validation

Method entry revalidates exact request, handoff, identity, metadata, UUID, intent,
issuer, subject, raw verified-email, destination, correlation, browser-family,
and operating-system-family types and contracts before any dependency call.
Post-construction mutation is rejected before hidden work. Constructor/input/
result rejection uses only the three frozen value-free error messages.

## 7. Normalization and G17R consumption

After entry validation the service calls `normalize_verified_email` exactly once
and requires exact `NormalizedVerifiedEmail`. Email is only a collision/contact
snapshot, never identity or linking authority. One selected G17R mutation-key
epoch is reused by all lock and replay helpers; there is no fallback or second
selection.

## 8. Pre-auth transaction

The service opens exactly one read-only pre-auth UoW, accesses one resolver,
calls `resolve_external_identity(issuer, subject)` once, validates exact absence
or the complete projection, and lets the concrete UoW roll back and close. Only
then may metadata, time, token, UUID, or mutation work begin. The pre-auth and
mutation UoWs never overlap and no resolver/UoW reference is retained.

## 9. Routing matrix

All `sign_up` rows select activation, whether pre-auth is absent, active user,
active operator, disabled, deletion-pending, or deleted. This is S1. All
`sign_in` rows select sign-in. Existing rows use projected expected IDs; R1
absent sign-in uses fresh opaque expected identity/user IDs. Operator sign-in is
an ordinary session only and grants no step-up evidence. The database function,
not pre-auth, is final durable authority.

## 10. Metadata, time, token, and UUID ownership

After pre-auth close, the service maps safe browser metadata exactly once, reads
one aware wall-clock value and normalizes it to UTC, selects one mutation-key
epoch, and issues one strict `s1` token. Only its 32-byte digest reaches AuthDB-2;
raw bytes and wire credential remain request-local. No CSRF token is created.

Activation generates seven UUIDs in the frozen order. Existing-binding sign-in
generates four. R1 absent-binding sign-in generates six, starting with opaque
expected external-identity and user IDs. There is no retry or special
zero-factory replay branch.

## 11. Lock and replay derivation

Every route derives one issuer/subject identity lock and one normalized-email
lock. Activation adds one session-digest lock and activation replay v1; it never
derives a user-session-set lock. Sign-in adds one expected-user session-set lock,
one session-digest lock, and sign-in replay v2 with hardcoded maximum ten and
`stable-lrs-eviction-v1`. The same selected epoch reaches every helper.

## 12. AuthDB-2 transaction

Only a completely constructed persistence request may open one mutation UoW.
The service accesses one gateway and calls exactly one existing AuthDB-2 method:
activation for `sign_up`, sign-in/session issuance for `sign_in`. There is no
AuthDB-1 failure call, retry, second mutation, resolving read, provider call, or
overlapping transaction.

## 13. Result validation

Activation accepts only exact `activated` parity for attempt, generated user,
identity and session IDs, observed time, 12-hour idle expiry, 30-day absolute
expiry, and exact replay flag, or a fully empty exact `unavailable` result.
Sign-in applies the same complete parity to `issued`, using selected expected
user/identity IDs, or accepts a fully empty exact `unavailable`. Unknown,
subclassed, mismatched, or contradictory projections are malformed.

## 14. Credential intent

C1 is implemented. Only after exact success validation, successful commit, and
successful UoW close does the service create
`ApplicationSessionCredentialIntent` from the strict wire token and validated
absolute expiry, then return `SESSION_READY` with the bounded destination. It
does not serialize a Cookie name or any Cookie/header attribute.

## 15. Replay, ambiguity, and response loss

Every invocation repeats normal normalization, pre-auth, clock, epoch, token,
UUID, lock/replay, and database work. Exact replay exists only when deterministic
dependencies reproduce every bound value. Exact success replay revalidates,
commits, closes, and may publish the same credential; exact local-failure replay
commits and returns restart. There is no cache, replay method, or automatic
retry.

Commit failure or successful commit followed by close failure is durability
ambiguous and returns restart without a credential or resolving read. A later
lost HTTP response may leave a bounded orphan session; Runtime 4 sends no HTTP
response and a new OIDC attempt is required.

## 16. Privacy and no-oracle behavior

Every ordinary non-success result is the same `RESTART_REQUIRED` result with no
credential and no return destination. It does not distinguish normalization,
binding, lifecycle, conflict, capacity, replay, database, key, commit, or close
conditions. The module adds no application log, telemetry, or audit vocabulary;
existing PostgreSQL functions remain audit owners. Private identity, token,
digest, key, lock, UUID, row, SQL, and credential values are absent from public
errors, reprs, and result projections.

## 17. Unit acceptance

The new unit owner collected and passed 133 deterministic tests. It covers the
five-name surface, records, constructor, entry tampering, single normalization,
pre-auth projection and failures, all routing rows, metadata/time/epoch/token,
UUID order, lock/replay construction, both persistence requests, exact result
matrices, commit/rollback/close ambiguity, BaseException propagation,
credential timing, privacy, and static forbidden-import/control-flow rules.

## 18. Real PostgreSQL acceptance

The independent owner passed on task-owned PostgreSQL 18.6
(`server_version_num=180006`) against the exact 11-revision
`g16b0001 -> g16v0011` graph with mandatory skips 0 and complete cleanup. Two
representative successes use the actual Runtime-3 callback service with
`httpx.MockTransport`; Runtime 4 adds zero provider calls.

Acceptance covers sign-up/sign-in lifecycle routing, R1/S1, registration and
normalized-email conflicts, counts 0–9, deterministic count-ten stable-LRS
eviction, over-capacity fail-closed behavior, session/digest/event collisions,
activation-v1 and sign-in-v2 success/failure replay and divergence, binding/
lifecycle/control races, same-subject/email/user/attempt concurrency, audit
cardinality, digest-only persistence, no Cookie/CSRF row, transaction separation,
closed Sessions, disposed Engines, role/database/container/volume/listener and
external-root cleanup.

## 19. Complete verification

The accepted environment is Python 3.13.11 with `unicodedata` 15.1.0, `idna`
3.19, IDNA Unicode table 17.0.0, BSD-3-Clause metadata, editable worktree-local
installation, and a passing `pip check`. Ruff format/lint covers 318 files and
strict mypy covers 297 source files. Focused acceptance is 133 new unit tests,
110 G17R preservation tests, 62 Runtime-3 pytest tests, 1527 remaining focused
tests, the standalone G17P PostgreSQL owner, and the standalone G17S PostgreSQL
owner, all passing.

Fresh clean and seven-variable hostile full pytest each pass 4486 tests. Clean
and hostile canonical Offline CLI each preserve seven paths, eight UTF-8/LF
outputs, active outbound guard, and zero provider calls. Alembic/static
acceptance preserves one root, one head, 11 linear revisions, bidirectional
offline SQL, and unchanged migration/verifier bytes. The canonical PostgreSQL
18.6 foundation verifier, independent G17P/G17S PostgreSQL owners, and both
30/30 no-connect FastAPI environments pass with mandatory skips 0 and complete
cleanup. No new project, IDNA, or transitional-processing warning is accepted.

Frontend, WebExtension, browser/real Chrome, native download, actual OIDC
redirect, transaction/application-session Set-Cookie, CSRF browser flow, live
discovery/JWKS/token/UserInfo/logout, Auth0 tenant/application/connection/Action,
verification-email/Resend, FastAPI BFF, React account/session UX, hosted
deployment, managed-production PostgreSQL, backup/restore/PITR, and Gate 2 are
**OMITTED — NOT PASSED**.

## 20. Current application and database preservation

The application remains filesystem-backed at exact 30/30. PostgreSQL remains
`g16v0011`: 11 revisions, six business tables, 69 columns, 31 indexes,
25 policies, 13 functions, 27 ACL groups, 11 auth-runtime EXECUTEs, eight
capability roles, five login classes, and four Engine/Session families. The
authentication package remains 28 ordered exports with five equality owners.

## 21. Delivery

Delivery uses one local-only feature branch, one material commit titled
`feat: add OIDC authentication handoff service`, fast-forward of clean local
`main`, first main-only push and native/direct/GitHub read-back, exact two-path
status correction, second main-only push, and final reconciliation. This
material authority cannot self-record its future commit identity; the compact
status correction in `PROJECT_HANDOFF.md` and milestone history owns exact
material/status SHAs, trees, parents, path statistics, both pushes, and final
read-back. No remote feature branch, PR, merge commit, tag, or Release occurs.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 22. Later G17T hosted-authentication relationship

OIDC Runtime 4 remains implemented and accepted through G17R Runtime-4A and
G17S Runtime-4B, but uncomposed and not user-facing. Independent
[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
now closes G17S as Pass and freezes the docs-only Auth0 provider-profile,
tenant/application/connection/Action/email, rotation, logout, IaC, live-
acceptance, and separate-BFF predecessor contract.

G17U is reserved only for a bounded, three-new-path, direct-module provider
profile and remains unapproved, unimplemented, and not started. G17T changes no
G17S runtime or test evidence. No Auth0 tenant or runtime, FastAPI BFF, Cookie
transport, React account UX, or hosted deployment is approved or shipped.
