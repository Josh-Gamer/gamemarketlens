# Phase 6G-G17O — Provider-Neutral OIDC Callback Consumption, PKCE Unsealing, Nonce Binding, and Terminal Failure Contract Freeze

## 1. Purpose, status, and classification

Phase 6G-G17O is **Closed as a docs-only/planning-only exact-contract
authority** for provider-neutral OIDC Runtime 3. It freezes callback
consumption, PKCE unsealing, transaction-bound nonce proof, terminal-failure
recording, and future implementation/test ownership.

This phase delivers:

```text
zero runtime
zero provider execution
zero database execution
zero route, Cookie, BFF, frontend, or WebExtension behavior
```

Phase 6G-G17P is reserved but not approved, implemented, or started. G17O is
not an authentication capability and does not make any uncomposed foundation
user-facing.

## 2. Starting authority and fixed v0.9

G17O starts from pushed `main`:

```text
commit: bf252494ea9b03f3d4382e3c9e6e5631283793d5
title: docs: record Phase 6G-G17N.1 push status
tree: 0c4ac94f23574c40a2947716d27c436091c3efde
sole parent: 8016db16e52c0b3cda2b481026dce28ba068b099
```

The G17N.1 material is:

```text
commit: 8016db16e52c0b3cda2b481026dce28ba068b099
title: fix: align OIDC RSA signature wire limits
tree: 763e6d2820a247e0c63019480b6814c4a7553ddc
sole parent: 104e7f0b2be5f306b6c533e36527be316da379f4
scope: exactly six paths, 396 additions, 19 deletions
```

The G17N.1 status commit is the starting `main` above and changes only
`PROJECT_HANDOFF.md` plus `docs/history/milestone_history.md`, with 170
additions and zero deletions.

Fixed v0.9 remains:

```text
annotated tag: v0.9-provider-neutral-game-research
tag object: 3146118e5184a0ed50e0f26ab17e54443a47faa1
peeled target: 6f0f503a7367d5b3b5ccaf8d12fa8e583872c005
GitHub Release: 370723421
title: v0.9 — Provider-Neutral Game Research
draft: false
prerelease: false
latest: true
custom assets: 0
```

G17O is not Release-qualified and changes no tag or Release.

## 3. G17N.1 closure

The independent G17O review verdict for G17N.1 is **Pass**:

```text
correction required: No
hardening required: No
hidden blocking contradiction: No
```

Material/status commit identity, exact six-path `396/19` material scope, exact
two-path `170/0` status scope, and pure linear ancestry all match. The
production correction changes only the encoded signature maximum from 1,024
to 1,366 characters and the decoded maximum from 768 to 1,024 bytes. The
8,192-bit JWK admission ceiling and 32,768-byte total compact-token cap remain.
Unit coverage proves the 4,096- and 8,192-bit boundaries and one-over
rejection; a real ephemeral 8,192-bit RS256 token traverses discovery, token,
and JWKS through `httpx.MockTransport`. The old parsed-record mutation
workaround is absent.

The correct G17M material tree is
`93be8ce0d4e77abc97c5c9b2741bba513ff69b83`; the former incorrect prose value
has no current-authority use. See the
[G17N.1 authority](phase_6g_g17n_1_oidc_runtime_2b_rsa_signature_wire_and_repository_authority_identity_alignment.md).

Ruff 308 files, mypy 287 files, Runtime-2B 233 tests, Runtime-2A 269 tests,
Runtime-1 178 tests, package/session 674 tests, persistence/static 237 tests,
Alembic-owner 60 tests, FastAPI 2/2 at 30/30, clean/hostile full pytest 4,181
tests each, and clean/hostile Offline CLI seven paths/eight outputs/zero
provider calls are **historical G17N.1 execution evidence, not rerun by
G17O**. The recorded final warning classes remain 19 existing Starlette/AnyIO
and Alembic warnings; one preliminary clean run also observed one non-failing
existing Pydantic concurrency warning.

## 4. Current product and foundation inventory

The classifications after this documentation delivery are:

| Layer | Status |
| --- | --- |
| Shipped product | Filesystem-backed selected-game and Custom Analysis product; exactly 30 FastAPI method/path operations and 30 health capabilities |
| AuthDB-1/2A/2B/3A/3B/3C | Implemented, accepted, uncomposed |
| SessionSvc-1/2A/2B/3A/3B/3C | Implemented, accepted, uncomposed |
| OIDC Runtime 1 | Implemented, accepted, uncomposed, not user-facing |
| OIDC Runtime 2A | Implemented, accepted, uncomposed, not user-facing |
| OIDC Runtime 2B | Implemented, corrected by G17N.1, accepted, uncomposed, not user-facing |
| OIDC Runtime 3 | Exact contract frozen by G17O; runtime unimplemented, unapproved, and not started |
| OIDC Runtime 4 | Unimplemented, unapproved, and not started |
| Auth0 adapter | Unconfigured and unimplemented |
| FastAPI BFF | Unimplemented |

The current product has no browser authentication, authentication Cookie,
actual OIDC transaction Cookie, authorization redirect, callback route, Auth0
composition, PostgreSQL startup composition, or PostgreSQL report/project
persistence.

## 5. Selected Runtime-3 decomposition

G17O selects **Candidate A**:

```text
one docs freeze
then one bounded callback runtime
future implementation phase: Phase 6G-G17P
G17P status: reserved only
```

Runtime 3 is one coherent application-service state machine owning:

- strict typed callback input;
- transaction-Cookie cryptographic decode and one K2 bundle selection;
- handle/state digest derivation;
- one AuthDB-1 consume transaction, commit, and close;
- PKCE verifier unseal for the authorization-code branch;
- one Runtime-2 exchange for that branch;
- N2 nonce-digest binding;
- provider-error terminal handling;
- one independent terminal-failure transaction when required;
- private transaction-bound handoff material; and
- transaction-Cookie clear intent.

Separate pre/post-provider runtimes, separate code/error services, standalone
nonce-proof or consumed-attempt primitives, and deferral until FastAPI/Auth0
are rejected. Those splits would move private verifier/bundle/projection
material across unnecessary boundaries, duplicate common callback logic, or
pretend that a helper is an independent product capability. Typed
provider-neutral orchestration needs neither a route nor a live Auth0 tenant.
Runtime 3 performs no account or application-session mutation.

## 6. Existing primitive and persistence inventory

The current source already provides the required direct-module building blocks:

- `OidcTransactionHmacKeyring` and private
  `_OidcTransactionHmacBundleRecord`;
- `OidcPkceSealingKeyring` and private `_OidcPkceSealingKeyRecord`;
- one strict Cookie decode returning the selected K2 bundle;
- canonical base64url decode, handle/state/nonce HMAC, verifier encoding,
  PKCE AAD construction, and keyring-owned unseal helpers;
- `OidcAuthorizationCodeExchangeRequest`, `OidcProtocolOutcome`,
  `OidcValidatedIdTokenClaims`, `OidcTokenExchangeResult`, and
  `OidcProviderProtocolAdapter.exchange_authorization_code`;
- `OidcAuthorizationAttemptConsumeResult`,
  `OidcAuthorizationAttemptFailureResult`, the existing five-category
  `OidcAuthorizationFailureCategory`, and exact consume/failure gateway calls;
  and
- `AuthPersistenceUnitOfWork` plus
  `PostgresqlAuthPersistenceUnitOfWork`.

The same-package private composition seam may capture the adapter's immutable
provider issuer/client configuration during service construction, verify
full-protocol mode, and retain only parity authority. It must not read, copy,
expose, or serialize the client secret, add a public adapter getter, or make
the callback service own/close the adapter. If this seam later proves
insufficient without changing `oidc_provider.py`, G17P must stop for scope
re-review. G17O changes no source or storage file.

## 7. Exact service and type surface

The future direct-module-only module is:

```text
game_market_intel.authentication.oidc_callback
```

Its exact direct-module-only names are:

```text
OidcProviderCallbackError
OidcAuthorizationCodeCallbackRequest
OidcProviderErrorCallbackRequest
OidcCallbackRequest
OidcCallbackOutcome
OidcTransactionCookieDisposition
OidcTransactionBoundIdentity
OidcCallbackHandoffMaterial
OidcCallbackResult
OidcCallbackOrchestrationService
```

All remain absent from `game_market_intel.authentication.__all__`; no sixth
complete package-export equality owner is added.

`OidcProviderCallbackError` is an `Enum`, not a `str` subclass, with exact
value order:

```text
access_denied
interaction_required
login_required
temporarily_unavailable
server_error
other_provider_rejection
```

The exact record fields are:

| Record | Fields in order |
| --- | --- |
| `OidcAuthorizationCodeCallbackRequest` | `transaction_cookie_value`, `state`, `authorization_code`, `correlation_id` |
| `OidcProviderErrorCallbackRequest` | `transaction_cookie_value`, `state`, `provider_error`, `correlation_id` |
| `OidcTransactionBoundIdentity` | `issuer`, `subject`, `raw_verified_email` |
| `OidcCallbackHandoffMaterial` | `authorization_attempt_id`, `intent`, `identity`, `return_destination`, `correlation_id` |
| `OidcCallbackResult` | `outcome`, `transaction_cookie_disposition`, `handoff_material` |

`OidcCallbackRequest` is the direct-module union alias of the two request
records.

`OidcCallbackOutcome` is an `Enum`, not a `str` subclass, with exact ordered
values `handoff_ready` and `restart_required`.

G17O selects **T1**. `OidcTransactionCookieDisposition` is a separate
OIDC-transaction enum whose sole value is `clear_cookie`; it does not reuse
`CookieDisposition`, `CurrentSessionRotationCookieAction`, or
`SessionCredentialReplacementIntent`.

The exact result matrix is:

| Outcome | Cookie disposition | Handoff |
| --- | --- | --- |
| `handoff_ready` | `clear_cookie` | exact `OidcCallbackHandoffMaterial` |
| `restart_required` | `clear_cookie` | `None` |

There is no third public outcome. Handoff excludes client identity, timestamps,
nonce/digest, sealed/raw verifier, key ID, provider token, client metadata,
session material, locks, and AuthDB-2 replay material.

Every request/result/identity/handoff record is frozen, slotted,
representation-suppressed or value-redacted, exact-type validated,
nonserializable, direct-module-only, and has no `__dict__`, `as_dict`, or
`model_dump`.

Value-free errors are exactly directed as:

```text
invalid OIDC callback input
invalid OIDC callback dependency
invalid OIDC callback result
```

The service has exactly one method:

```python
async def complete_callback(
    self,
    request: OidcCallbackRequest,
) -> OidcCallbackResult: ...
```

Constructor dependency order is:

```text
transaction_hmac_keyring
pkce_sealing_keyring
auth_uow_factory
provider_adapter
wall_clock
uuid_factory
```

The keyrings and adapter require their exact current types; the UoW factory
creates one fresh `AuthPersistenceUnitOfWork`; the synchronous clock returns an
aware `datetime`; and the synchronous UUID factory returns exact `UUID`
instances. Construction validates dependencies before hidden work and performs
zero clock, UUID, UoW, database, network, PyJWT, or provider-policy operation.
Its representation is exactly `OidcCallbackOrchestrationService()`.

## 8. BFF versus Runtime-3 boundary

The future BFF owns raw query parsing, duplicate parameter/Cookie rejection,
code/error exclusivity, required-field checks, raw OAuth-error syntax and
closed-enum projection, disposal of `error_description`/`error_uri`,
correlation UUID creation, the public safe envelope, 303 redirect,
`Cache-Control`/`Referrer-Policy`, and transaction-Cookie clear serialization.

The BFF performs no K2 selection, cryptographic Cookie decode, HMAC, AuthDB-1
consume, PKCE unseal, provider exchange, nonce comparison, or account/session
mutation. Runtime 3 accepts one exact typed record and no FastAPI/Starlette
request, response, headers, query object, or Cookie collection. Unknown but
syntactically valid provider errors become only
`other_provider_rejection`. Raw-parse failure never calls Runtime 3 and still
clears the future transaction Cookie.

The BFF checks Cookie/state lexical shape only. Runtime 3 owns their
cryptographic proof.

## 9. Transaction-Cookie and typed-input contract

Construction performs no key lookup, HMAC, clock, database, or network work.

| Input | Exact lexical contract |
| --- | --- |
| Transaction Cookie | exact built-in `str`; exactly 55 ASCII characters; exactly two periods; no controls or whitespace |
| State | exact built-in `str`; exactly 43 ASCII base64url characters; no padding or whitespace |
| Authorization code | exact built-in `str`; 1..4096 ASCII OAuth NQCHAR characters under the current Runtime-2 policy |
| Provider error | exact `OidcProviderCallbackError` |
| Correlation ID | exact `UUID` |

The request constructor neither decodes nor separately retains the raw handle.
State canonical decode occurs once during service execution. Wrong public
method input raises the value-free input error before clock, Cookie decode, key
selection, UUID, UoW, database, or provider work.

T1 applies on every typed terminal path:

```text
handoff_ready → clear_cookie
restart_required → clear_cookie
```

## 10. Pre-provider deterministic execution order

The exact order is:

1. Validate the exact request class and branch.
2. Read the callback wall clock exactly once.
3. Require an exact aware `datetime` and normalize it to UTC.
4. Decode the transaction Cookie exactly once.
5. Select one exact active/eligible-retiring K2 bundle exactly once.
6. Decode state exactly once to 32 raw bytes.
7. Derive handle digest once and state digest once.
8. Generate the consume audit-event UUID exactly once.
9. Create and enter one AuthDB-1 UoW.
10. Access its gateway once.
11. Call `consume_oidc_authorization_attempt` once.
12. Validate the exact consume-result class and outcome matrix.
13. Apply the unavailable or consumed rules below.
14. Complete commit and UoW close.
15. Begin post-consume work only after valid consumed commit and close succeed.

No `await` occurs while an `AuthPersistenceUnitOfWork` is active. No provider
or other network call occurs before consume commit and close both succeed.
There is no second consume and no distributed transaction.

## 11. AuthDB-1 consume contract

The one current gateway call receives:

```text
handle_digest
state_digest
observed_at
audit_event_id
correlation_id
```

The handle digest uses the selected bundle's handle key and Cookie raw handle;
the state digest uses the same bundle's state key and decoded callback state;
`observed_at` is the one normalized callback time; `audit_event_id` is one new
exact UUID; and `correlation_id` is the request UUID.

G17O adds no storage field, gateway argument, function signature, category,
migration, or database object.

## 12. Consume-unavailable correction

> An exact `OidcAuthorizationAttemptConsumeResult(outcome="unavailable")`
> must be committed, not rolled back.

The existing consume function may insert a bounded callback-rejected audit for
an absent handle, terminalize/audit an expired or state-mismatched attempt, or
write the bounded unavailable audit for another terminal state. Rolling back
would erase database-owned terminal/audit effects.

The exact unavailable path validates the exact class, exact `unavailable`
outcome, and that every private field is `None`; commits once; closes the UoW;
performs zero PKCE unseal, provider call, or second failure-record call; and
returns `restart_required / clear_cookie`.

Commit failure makes durability ambiguous; commit success followed by close
failure means effects may be durable. Both return the same restart result with
zero provider call, retry, or second consume.

## 13. Consumed projection and transaction state machine

Before commit, a consumed projection must have:

| Field | Exact validation |
| --- | --- |
| `outcome` | exact built-in `str`, value `consumed` |
| `authorization_attempt_id` | exact `UUID` |
| `provider_issuer` | exact bounded built-in `str` |
| `client_identity` | exact bounded built-in `str` |
| `intent` | exact built-in `sign_in` or `sign_up` |
| `nonce_digest` | exact built-in 32-byte `bytes`, defensively copied |
| `sealed_pkce_verifier` | exact built-in 61-byte `bytes`, first byte `0x01`, defensively copied |
| `sealing_key_id` | exact ASCII key-ID `str`, 1..16 characters under the current alphabet |
| `return_destination` | exact built-in `str` matching `[a-z][a-z0-9_]{0,63}`, never a URL |
| `created_at`, `expires_at`, `consumed_at` | exact aware `datetime`, normalized to UTC |

Chronology is exact:

```text
expires_at == created_at + 8 minutes
created_at <= consumed_at < expires_at
consumed_at == callback observed_at
provider_issuer == captured adapter issuer
client_identity == captured adapter client identity
```

`operator_step_up` remains separately gated. A malformed, contradictory,
operator-step-up, or provider-configuration-mismatched projection rolls back
before any commit attempt, closes, makes zero provider/unseal/failure-record
call, and returns the restart result without retry.

A valid projection commits exactly once. The service performs no rollback after
a commit attempt and publishes no intermediate success. Only commit plus close
permits request-local material to proceed. Commit or post-commit close failure
returns restart with ambiguous/durable consume, zero unseal/provider/failure
UoW, no retry, and no second consume. A durable consume is never restored.

## 14. PKCE-unseal contract

After consumed commit and close, the code branch:

1. Rebuilds PKCE AAD once from attempt UUID, issuer, client identity, and
   sealing key ID.
2. Selects the current sealing key through
   `OidcPkceSealingKeyring` once at callback `observed_at`.
3. Unseals the 61-byte envelope once.
4. Requires an exact raw 32-byte verifier.
5. Encodes it once to the canonical 43-character verifier.

There is no second pre-provider clock and no caller-supplied AAD, key ID,
verifier, or sealing key. Key/unseal unavailability selects
`sealed_verifier_unavailable`, makes zero provider call, attempts one
best-effort terminal-failure transaction, and returns restart without retry.
Envelope, key, AAD, key state, and AEAD details never escape.

## 15. Provider-error branch

A provider-error callback passes the same Cookie/state/consume state machine.
Only after consumed commit and close is its typed provider error accepted as
the attempt's terminal provider result.

It performs zero PKCE AAD, key lookup, unseal, token request, Runtime-2
exchange, or nonce proof, then makes one terminal-failure recording attempt.

| Provider callback error | AuthDB-1 failure category |
| --- | --- |
| `access_denied`, `interaction_required`, `login_required`, `other_provider_rejection` | `provider_rejected` |
| `temporarily_unavailable`, `server_error` | `provider_unavailable` |

The result remains `restart_required / clear_cookie`; the category and raw
provider text are not public.

## 16. Runtime-2 invocation and F1 mapping

After successful unseal, Runtime 3 constructs one
`OidcAuthorizationCodeExchangeRequest` containing only the authorization code
and canonical PKCE verifier, then invokes
`OidcProviderProtocolAdapter.exchange_authorization_code` exactly once.

Runtime 3 supplies no issuer, audience, client credential, endpoint, JWKS/JWK,
algorithm, nonce digest, header, metadata snapshot, or transport. The provider
adapter remains the sole network/JWT owner. The call occurs outside every
PostgreSQL transaction; no retry or UserInfo call is allowed.

The exact Runtime-2 mapping is:

| Runtime-2 outcome | Runtime-3 direction |
| --- | --- |
| `AVAILABLE` | continue to nonce binding |
| `PROVIDER_UNAVAILABLE` | `provider_unavailable` |
| `PROVIDER_REJECTED` | `provider_rejected` |
| `TOKEN_VALIDATION_FAILED` | `token_validation_failed` |
| `CONFIGURATION_UNAVAILABLE` | `provider_unavailable` |

G17O selects **F1** for configuration unavailable. This preserves the current
five-category AuthDB-1 schema and avoids misclassifying configuration failure
as token validation. No sixth category is introduced:

```text
callback_rejected
provider_unavailable
provider_rejected
token_validation_failed
sealed_verifier_unavailable
```

## 17. N2 nonce binding

After `AVAILABLE`, Runtime 3 requires exact `OidcTokenExchangeResult` and
`OidcValidatedIdTokenClaims`, strict-decodes `validated_claims.nonce` once to
32 bytes, derives one nonce digest using the same request-local K2 bundle nonce
key, and constant-time compares it once with the consumed projection.

There is no second Cookie decode, K2 lookup, retirement check, caller-supplied
expected nonce, or raw nonce publication. Bundle eligibility stays fixed at
callback `observed_at` even if the provider call crosses a retiring deadline.

Mismatch selects `token_validation_failed`, attempts one best-effort failure
transaction, creates no handoff, and returns restart without retry.

Identity is **transaction-bound** only after Runtime-2 validation, durable
AuthDB-1 consumption, and exact nonce-digest match. Runtime 2 alone remains
claim-valid, not transaction-bound.

## 18. Success handoff and Runtime-4 boundary

Successful nonce proof creates:

```text
OidcTransactionBoundIdentity(
    issuer,
    subject,
    raw_verified_email,
)

OidcCallbackHandoffMaterial(
    authorization_attempt_id,
    intent,
    identity,
    return_destination,
    correlation_id,
)
```

The result is `handoff_ready / clear_cookie / exact handoff material`. Success
performs zero terminal-failure UoW, email normalization, IDNA processing,
pre-auth lookup, AuthDB-2 mutation, user/identity creation, session issuance,
Cookie serialization, or redirect.

Runtime 4 later owns NFC/casefold/IDNA email normalization, collision key,
issuer+subject lookup, sign-up/sign-in routing, lifecycle decisions,
session/digest/lock/replay material, AuthDB-2 mutation, and
application-session credential intent. Raw verified email is deliberately
preserved in Runtime 3 because this handoff is not yet safe for direct AuthDB-2
mutation.

## 19. Terminal-failure recording

Only a failure after successful consumed commit and close may create the second,
independent AuthDB-1 UoW:

```text
one fresh AuthPersistenceUnitOfWork
one entry and gateway access
one record_oidc_authorization_attempt_failure call
one selected existing failure category
one post-outcome failure clock
one failure-event UUID
one commit maximum
one close
```

Input uses the trusted attempt UUID, selected category, one normalized aware
failure time at or after `consumed_at`, one new audit UUID, and the original
correlation UUID. A malformed/backward clock makes persistence fail
best-effort without changing the selected restart result.

Exact result validation is:

| Outcome | Required shape |
| --- | --- |
| `failed` | exact result class; `failed_at` equals requested failure time; `replayed` is exact built-in `bool` |
| `unavailable` | `failed_at is None`; `replayed is False` |

Exact unavailable and precommit failure roll back and close. Commit failure is
ambiguous; post-commit close failure may be durable. Every case preserves the
already selected restart result and makes no second record attempt. Failure
recording never repeats exchange/consume/unseal, restores the attempt, creates
handoff, changes failure into success, exposes database state, or retries.

## 20. Call counts, concurrency, cancellation, and response loss

The successful code-callback maximum is:

| Operation | Count |
| --- | ---: |
| Typed validation, callback clock, Cookie decode, K2 selection, state decode | 1 each |
| Handle HMAC, state HMAC, consume UUID/UoW/gateway/call/commit | 1 each |
| Consume rollback | 0 |
| PKCE AAD, key lookup/unseal, verifier encode, Runtime-2 exchange | 1 each |
| Nonce decode, nonce HMAC, constant-time compare | 1 each |
| Failure clock/event/UoW | 0 |
| Provider retry | 0 |

A post-consume failure adds at most one failure clock, UUID, UoW, gateway, call,
and commit. Every path has zero second Cookie decode, K2 selection, consume,
provider-before-commit/close, provider-inside-transaction, exchange retry,
UserInfo, distributed transaction, AuthDB-2 mutation, session issuance, email
normalization, service log, or telemetry.

Concurrency freezes:

```text
at most one durable consume winner per attempt
at most one provider exchange per attempt
losers receive no private projection
no resurrection
no automatic retry
```

Future acceptance covers code/code and code/error races, wrong state, changed
code, duplicate after winner, consume/cleanup, key-retirement boundaries,
failure replay/collision, provider response after cancellation, and callback
cancellation. A wrong-state lock winner may terminalize the attempt under the
existing database contract. Cleanup retains its `SKIP LOCKED` behavior.

Ordinary `Exception` maps to the nearest value-free restart result for the
current stage. Non-`Exception` `BaseException`, including cancellation/control
flow, propagates at clock, decode, digest, UUID, UoW, database, unseal,
provider, nonce, and failure-record boundaries. No UoW remains open across
`await`; provider exchange is neither shielded nor retried. Durable consume
followed by cancellation may leave one consumed-pending attempt for bounded
cleanup and never resurrects it.

Response-loss directions are:

- durable consume before provider exchange: repeat is unavailable; restart;
- successful exchange/nonce proof before Runtime 4: private handoff is lost,
  no session exists, restart;
- durable failure record: repeat remains unavailable;
- lost token-endpoint response: no exchange retry; ordinary safe direction is
  provider unavailable plus best-effort failure record; and
- future Runtime-4 session issuance followed by response loss is outside G17O
  and requires a later Runtime-4/BFF freeze.

## 21. Privacy and no-oracle contract

Runtime 3 never exposes through representation, errors, results, captured
output, documentation examples, logs, or telemetry any raw transaction Cookie,
handle, state, nonce, verifier/envelope, cryptographic key or digest,
authorization code, provider token or compact ID token, signature, client
secret, subject, email, raw provider error, UUID, database detail, SQL,
dependency representation, or private path.

Private success records contain only the frozen handoff fields, remain
request-local, and are nonserializable. Public failure does not distinguish
absent/expired/consumed/mismatched attempt; key retirement/absence; unseal
failure; provider rejection/outage; token/nonce failure; persistence failure;
or commit/close ambiguity. Every terminal result directs `clear_cookie`, and
every failure uses the single generic `restart_required` outcome.

Existing PostgreSQL functions remain the sole authentication-audit owners.
Runtime 3 adds zero application log, telemetry, audit vocabulary, or provider
payload retention.

## 22. Future G17P path and test ownership

Future G17P Python material is exactly three new paths:

```text
backend/src/game_market_intel/authentication/oidc_callback.py
backend/tests/unit/test_oidc_callback.py
backend/tests/integration/test_oidc_callback_orchestration_postgresql.py
```

Arithmetic is three new Python paths and zero existing Python paths modified.
No package-root, transaction/initiation/JWT/provider, storage, UoW, migration,
configuration, dependency, API, frontend, or WebExtension file changes.
If a fourth Python path proves necessary, G17P must stop for scope re-review.

The unit owner covers exact enums/records/results/construction, typed/lexical
validation, call counts/order, consume shapes and commit/close ambiguity,
provider-error and Runtime-2 matrices, PKCE, F1, same-K2 nonce proof, handoff,
failure UoW, privacy/no-oracle, `BaseException`, no-await-in-UoW, and package
root absence. It may assert name absence but is not a sixth complete 28-name
equality owner.

Real PostgreSQL acceptance is mandatory in the integration owner. It combines
task-owned PostgreSQL 18.6, current AuthDB-1 functions/UoW, real keyrings and
PKCE envelope, `OidcProviderProtocolAdapter`, `httpx.MockTransport`, ephemeral
synthetic RSA, and zero live provider. It covers success/error, unavailable
commit/audit/terminal states, active/retiring key boundaries, unseal/provider/
token/configuration/nonce failures, failure replay/collision, same-attempt
concurrency, cleanup, at-most-one exchange, no provider call in transaction,
zero mandatory skips, and complete cleanup. Commit/close fault injection
primarily belongs to the unit owner.

## 23. Current application and database preservation

Current inventory remains:

```text
authentication.__all__: exactly 28 ordered names
complete equality owners: exactly 5
database root: g16b0001
database head: g16v0011
linear revisions: 11
business tables: 6
columns: 69
indexes: 31
RLS policies: 25
production functions: 13
auth-function-owner ACL groups: 27
auth-runtime EXECUTE signatures: 11
capability roles: 8
environment login classes: 5
Engine/Session families: 4
FastAPI method/path operations: 30
health capabilities: 30
```

G17O composes none of these foundations into the current application.

## 24. Full v1.0 roadmap

The selected target remains **Bounded Hosted Research Workspace v1.0** under
**Model H — Privately Hosted Individual-Account v1.0**.

Minimum credible v1.0 still requires public verified-email self-registration;
provider-neutral Runtime 3; Runtime-4 normalization/lookup/AuthDB-2 handoff;
Auth0 adapter/live tenant; FastAPI BFF; opaque sessions; session-bound CSRF and
same-origin enforcement; React account/session/recovery UX; AuthDB-4;
PostgreSQL primary persistence and per-user RLS; Automatic Report History and
Project Records PostgreSQL; filesystem cutover/rollback; export and
cross-domain deletion; quota/rate/abuse controls; hosted secrets/deployment,
observability/incident response, backup/restore/PITR; at least one accepted
selected-source dimension; internal formative testing; and Gates 2 through 6.

Preferred v1.0 includes independently accepted OpenCritic, IsThereAnyDeal, and
Gamalytic, in that evaluation order. Organizations, teams/shared workspaces,
billing, social login, enterprise federation, local/cloud sync, offline
authenticated mode, general crawling, arbitrary URL research, additional
provider families, bilingual UI/report switching, and browser-store
distribution remain post-v1.0 or separately gated.

The critical path is:

```text
G17O docs freeze
→ G17P Runtime-3 implementation
→ Runtime-4 contract
→ Runtime-4 implementation
→ Auth0/provider convergence
→ FastAPI BFF
→ React account/session UX
→ final hosted convergence
→ formative testing
→ Gate 2
→ Gate 3
→ Gate 4
→ Gate 5
→ Gate 6
```

Parallel planning remains AuthDB-4, Report History PostgreSQL, Project Records
PostgreSQL, filesystem migration, export/deletion, selected-source methods,
hosting/managed PostgreSQL, secrets/TLS/egress/observability/recovery, and
hosted WebExtension go/no-go.

Planning ranges are estimates, never schedules:

| Point | Minimum gross | Preferred gross | Minimum critical depth | Preferred critical depth |
| --- | ---: | ---: | ---: | ---: |
| Starting G17O authority | 36–61 | 42–71 | 17–26 | 19–29 |
| After G17O closure | 35–60 | 41–70 | 16–25 | 18–28 |

After closure, minimum parallelizable workload is approximately 19–35
slice-equivalents and preferred is approximately 23–42.

Gate 2 remains mandatory, unapproved, and not started, with at least three
non-developer participants and four games across them. Gate 3 remains future
technical/security/accessibility/recovery acceptance. Gate 4 remains the
explicit public/private repository decision. Gate 5 remains blocked until its
exact target/evidence/artifact freeze. Gate 6 has no approved action and
requires a separate Release-qualified contract.

## 25. Documentation acceptance and delivery

The G17O material is restricted to exactly eleven text-mode documentation
paths, including this one new file. Documentation/static acceptance verifies
the exact allowlist; one add/no rename/delete/binary; UTF-8 without BOM; LF,
final newline, and no trailing whitespace; `git diff --check`; balanced fences;
heading/table/Mermaid structure; relative links; absence of placeholders,
private machine/user paths, and secret values; exact contract consistency; and
protected-path identity. These checks are the applicable G17O execution gates.

Environment Setup, pip, Ruff, mypy, pytest, Offline CLI, Alembic, PostgreSQL,
Docker, FastAPI runtime, frontend, WebExtension, browser/real Chrome/native
download, actual redirect or `Set-Cookie`, live discovery/JWKS/token exchange,
actual Auth0 token, Runtime-3 callback/nonce binding, Runtime-4 handoff, Auth0
tenant/application/Action, hosted deployment, managed PostgreSQL,
backup/restore/PITR, and Gate 2 are **OMITTED — NOT PASSED**. Historical G17N.1
runtime evidence is not reused as G17O execution.

Delivery uses one local-only feature branch, one eleven-path documentation
material commit, direct fast-forward of local `main`, one main-only push and
read-back, one compact two-path status correction, and a second main-only push.
There is no PR, remote feature branch, merge commit, tag, or Release action.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 26. Next boundary

Phase 6G-G17P — Provider-Neutral OIDC Callback Orchestration Runtime Foundation
is reserved and may become eligible for a separate implementation review and
approval after successful G17O delivery.

G17P implementation, Runtime 4, Auth0, BFF and every user-facing authentication
edge remain unapproved, unimplemented and not started.

## 27. Later G17P implementation relationship

[G17P](phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md)
independently closes this docs-only slice as **Pass** and delivers the reserved
runtime exactly as frozen: Candidate A, T1, F1, one consume with unavailable
commit, commit-and-close before provider work, one PKCE unseal, at most one
Runtime-2 exchange, same-K2 N2 nonce binding, two private handoff records, and
one independent best-effort terminal-failure UoW with zero automatic retry.

G17P creates exactly the three reserved Python owners and modifies zero existing
Python. It changes no package root, storage, migration, dependency, API,
frontend, WebExtension, or current 30/30 application composition. Runtime 3 is
implemented and accepted but remains uncomposed and not user-facing. Runtime 4,
Auth0, BFF, routes/Cookies, and account/session orchestration remain future.
This later relationship preserves the original G17O decision body and does not
rewrite G17O as runtime execution.

## 28. Later G17Q Runtime-4 contract relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later closes G17P as Pass and freezes how a future Runtime-4 service consumes
G17O/G17P's private handoff. It preserves the exact Runtime-3 service, raw
verified-email handoff, transaction-bound identity, T1/F1 behavior, and all
G17P execution evidence. Runtime 4 is decomposed into reserved G17R
normalization/security primitives followed by reserved G17S
pre-auth/AuthDB-2/session-credential orchestration. Neither future runtime is
approved or implemented, and no Auth0, BFF, route, Cookie, or application edge
is created.
