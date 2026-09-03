# Phase 6G-G17G — SessionSvc-3B Current-Session Rotation and Replacement Credential Runtime Foundation

## 1. Classification and starting authority

Phase 6G-G17G is an approved bounded backend-only runtime implementation. It
implements the provider-neutral SessionSvc-3B application-service foundation,
private mutation material, fresh opaque-session credential rotation, replacement
`c1` issuance, one function-only authentication transaction, unit and real-
PostgreSQL acceptance, and current documentation alignment. It remains
uncomposed and is not user-facing.

Implementation started from exact pushed `main`
`92d468069db09605fa83bf57c379e063d840e184`, title
`docs: record Phase 6G-G17F push status`, tree
`dc6adae66f5991da8e9d5087c37c0308b0813e49`, with sole parent G17F material
`53331a8f4f7f6a71a8b74361f6597b3cedcc5569`. Fresh native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, direct HTTPS remote, and GitHub agreed;
ahead/behind was `0/0`. All registered worktrees were clean and operation-free,
the local/remote G17G branch and associated pull request were absent, and the
future runtime, test, authority, and private-seam paths were absent.

G17F remains Closed as the exact-contract authority. Its nine-Python-path,
24-export, T2 exact-codec-identity, C1 guard-owned replacement-token, no-oracle,
complete-temporal-prerequisite, and transaction-state decisions are implemented
without correction or contradiction.

## 2. Exact bounded source and test contract

G17G changes exactly these nine Python source/test paths: six existing paths and
three new paths.

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/mutation_guard.py
backend/src/game_market_intel/authentication/session_client_metadata.py
backend/src/game_market_intel/authentication/session_rotation.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/unit/test_session_rotation.py
backend/tests/integration/test_current_session_service_postgresql.py
```

`current_session.py`, `session_security.py`, `csrf.py`, and
`session_inventory.py` remain byte-identical. All storage, PostgreSQL, Alembic,
foundation-verifier, API, configuration, dependency, lock, Environment,
frontend, and WebExtension paths remain byte-identical.

The authentication package keeps its existing first eighteen names in exact
order and appends only:

1. `SafeBrowserClientMetadata`;
2. `CurrentSessionRotationService`;
3. `CurrentSessionRotationOutcome`;
4. `CurrentSessionRotationCookieAction`;
5. `SessionCredentialReplacementIntent`;
6. `CurrentSessionRotationResult`.

The exact public package surface is therefore 24 ordered names. Four executable
test owners assert exact ordered equality. No proof, digest, parser, key, lock,
persistence request/result, gateway, or UoW type is exported.

## 3. Safe browser metadata

`SafeBrowserClientMetadata` is one frozen, slotted, transport-free value object.
It accepts only exact built-in strings from the closed browser families
`chrome`, `edge`, `firefox`, `safari`, and `other`, and the closed operating-
system families `windows`, `macos`, `linux`, `ios`, `android`, and `other`.
Each field may instead be `None`.

String subclasses, case variants, empty strings, aliases, unknown values,
mappings, User-Agent data, Client Hints, IP addresses, provider objects, and
free-form text fail with one value-free error. The module contains no parser for
headers or User-Agent strings, framework/provider import, environment read,
network call, persistence operation, or serializer.

Before guard work, the rotation service copies this value into a new mapping
containing exact `client_kind = "browser"` plus only non-null
`browser_family` and `operating_system_family`. No caller mapping, `None`, raw
transport value, or extra key is retained. The existing persistence request
remains the final metadata-freezing and 512-byte authority.

## 4. Private guard material and compatibility

`mutation_guard.py` adds one frozen, slotted, repr-suppressed private
`_SessionMutationAuthorizationMaterial`. An authorized value contains exactly
the existing public authorization result, one defensively copied 32-byte current
digest, and the same aware guard observation normalized to UTC. Every other
outcome requires both private fields to be `None`. Illegal combinations fail
with one value-free error, and fixed repr exposes no material.

`SessionMutationGuard._authorize_with_mutation_material()` is the sole
authoritative implementation path. Public `authorize()` retains its exact
signature and return type and delegates once, discarding private material. All
G17C policy, result, Cookie, failure, privacy, and call-count behavior remains
unchanged: there is no duplicate Cookie decode, current-session resolution,
touch, guard clock, or old-`c1` verification.

The private T2 predicate returns `True` only for the exact built-in
`ApplicationSessionTokenCodec` object already owned by the guard's exact
`CurrentSessionService`. A distinct but identically configured codec, subclass,
or wrong type returns `False`. The rotation service asks the guard once and does
not traverse the current-session service's private codec.

The private C1 issuer accepts only an exact new private proof, calls the guard-
owned existing session-bound CSRF codec exactly once, and reuses the existing
private parser to prove canonical `c1` output. It performs no resolution, clock,
old-token verification, database, or network work. Ordinary failures become one
generic error; non-`Exception` `BaseException` values propagate.

## 5. Public rotation records

`SessionCredentialReplacementIntent` is frozen, slotted, repr-suppressed, and
validates exact canonical `s1` and `c1` strings through the existing private
parsers. It infers no binding from public strings. Binding is established only
by the exact issued-token private record, exact new private proof, and guard-
owned C1 issuer. It carries no Cookie attributes, header text, HTTP status,
identifier, digest, raw bytes, key ID, or provider data and is not a JSON or
React model.

`CurrentSessionRotationResult` implements this closed matrix:

| Outcome | Cookie action | Context | Replacement intent |
| --- | --- | --- | --- |
| `not_applicable` | `no_cookie_action` | none | none |
| `rotated` | `replace_cookie` | exact safe context | exact intent |
| `rejected` | `no_cookie_action` | none | none |
| `rejected` | `retain_cookie` | none | none |
| `anonymous` | `no_cookie_action` | none | none |
| `invalid_session` | `clear_cookie` | none | none |
| `account_unavailable` | `clear_cookie` | none | none |
| `deletion_pending` | `clear_cookie` | none | none |
| `service_unavailable` | `retain_cookie` | none | none |
| `reauthentication_required` | `clear_cookie` | none | none |

Only `rotated` carries context and replacement intent; both are repr-suppressed.
`rotation_counter` remains validation-only and is absent from the public result.
This rotation-specific Cookie action does not change `CookieDisposition`.

## 6. Rotation execution order

`CurrentSessionRotationService` requires exact guard and token-codec classes,
callable UoW and UUID factories, and one exact-identity predicate result of
`True`. Construction performs no clock, entropy, UUID, token, UoW, environment,
database, or network work. Caller request and metadata must be exact classes and
fail before dependency work otherwise.

The service executes one private guard authorization. Every non-authorized
outcome maps directly to its closed rotation result with zero UUID, token, lock,
proof, replacement `c1`, or UoW work. A malformed private value becomes
`service_unavailable / retain_cookie` without an oracle.

Authorized material must independently satisfy, after UTC normalization:

```text
context.created_at
<= context.last_seen_at
<= guard observed_at
< context.idle_expires_at
<= context.absolute_expires_at
```

Temporal failure retains the Cookie and occurs before UUID, entropy, credential,
or database work. The service never reads a second clock.

After that prerequisite it calls the UUID factory once and the exact token
codec's `issue()` once. It validates the exact issued private record, canonical
wire token, key-ID and raw-byte parity, 32-byte raw secret and digest, and
constant-time inequality from the current digest. It derives the existing user-
session-set and new-digest lock keys exactly once.

The predicted context retains user ID, role, session ID, creation time, and
absolute expiry; sets `last_seen_at` to the guard observation; and sets idle
expiry to the minimum of observation plus twelve hours and absolute expiry. An
exact request-local private proof binds the issued raw secret and digest to that
context. The guard issues one replacement `c1`, after which the service builds
the intent and the unchanged `ApplicationSessionRotationRequest`.

Before entering persistence, the service preconstructs exact rotated,
service-unavailable/retain, and reauthentication-required/clear results. It
creates no token, proof, context, intent, or public result after commit.

## 7. Function-only transaction and no-oracle boundary

The service uses exactly one auth-UoW factory, one
`AuthPersistenceUnitOfWork`, one gateway-property access, and one existing
`rotate_application_session` call. It performs no repository access, direct SQL
or DML, second gateway operation, retry, or second UoW.

An exact rotated persistence result must match user/session identity, guard
observation, predicted idle expiry, absolute expiry, and a built-in integer
counter from 1 through 2,147,483,647. Only then is commit attempted once.

An exact fully empty generic `unavailable` result explicitly rolls back once and
returns `service_unavailable / retain_cookie` with no context or replacement
intent. It is not classified as terminal because it also covers a benign later-
touch observation race. There is no second resolution to distinguish causes.
By contrast, guard-known `invalid_session` returns `invalid_session /
clear_cookie`.

Ordinary precommit failure returns service unavailable and retained Cookie; the
exceptional or uncommitted UoW exit owns rollback. A commit exception is
durability-ambiguous. A successful commit followed by close failure means the
new digest is durable but replacement delivery cannot be trusted. Both cases
return `reauthentication_required / clear_cookie`, no context or intent, and no
retry or service-owned second rollback. Only successful commit and successful
close return `rotated / replace_cookie` with the preconstructed predicted
context and exact replacement intent. Returns occur only after UoW exit.

The successful call-count boundary is one guard path, one resolution, one guard
clock, one old-`c1` verification, one UUID, one entropy/token issue, two lock
derivations, one proof, one new-`c1` issue, one UoW, one gateway call, one
commit, and zero explicit rollback. Every path has zero duplicate resolution,
decode, touch, clock, credential issue, retry, provider call, direct SQL, or
service-owned audit/log event.

## 8. Secret lifetime and HTTP boundary

Old and new raw credentials, issued records, proofs, and replacement intent are
request-local. The only newly persisted secret derivative is the 32-byte new
session digest written by the unchanged rotation database function. Repr,
errors, results, captured output, database values, and the existing
`session_rotated` audit were checked for credential, digest, proof, identifier,
metadata, database-URL, and private-path disclosure. The service adds zero log,
audit, or telemetry event.

FastAPI exposes no rotation route. The current application reads, writes,
replaces, and clears no authentication Cookie, and no replacement credential
crosses an HTTP boundary. Actual `Set-Cookie` serialization, Cookie attributes,
response schema, loss handling at transport, and browser receipt remain future
BFF work. There is no old-token grace.

## 9. Acceptance and preservation

Python 3.13.11 worktree-local Environment Setup, editable imports, and
`pip check` passed. Ruff format/lint passed all 287 Python files and strict mypy
passed 266 source/test files. The exact focused persistence-preservation suite
passed 856 tests with three known Alembic warnings; the final new rotation/guard/
export group passed 522 tests. Independent clean and exact-seven-variable-
hostile full pytest each passed 3,423 tests with the same 19 known deprecation
warnings and no retry. Clean/hostile canonical Offline CLI each passed seven
paths, eight outputs, fixture/mock-only authority, active outbound guards, and
zero provider calls; both external roots were removed.

Alembic remains one `g16b0001` root, one `g16v0011` head, and eleven linear
revisions with bidirectional offline SQL and byte-identical files. The unchanged
PostgreSQL 18.6 foundation verifier and the extended SessionSvc integration each
passed with `mandatory skips: 0` and cleanup. Real-database acceptance covers
same-row rotation, new-token/new-`c1` use, old-token invalidation and no grace,
exact audit, generic-unavailable retention, collisions, lifecycle failures,
counter ceiling, same-session concurrency, commit ambiguity, close failure,
privacy, and complete task-infrastructure cleanup.

Database head inventory remains exactly 11 revisions, 6 business tables, 69
columns, 31 indexes, 25 policies, 13 production functions, 27 function-owner
ACL groups, 11 auth-runtime EXECUTE signatures, 8 capability roles, 5
environment-login classes, memberships 3/5, 4 Engine/Session families, 16
authorization failure categories, and 15 security-audit event names.

With `GMI_DATABASE_URL` absent and syntactically valid but unreachable, the
current local application remains filesystem-backed and PostgreSQL-uncomposed at
exactly 30 FastAPI method/path operations and 30 health capabilities, with zero
Engine construction, database connection, migration, authentication/session
route, or session guard/inventory/rotation service construction.

## 10. Delivery and remaining boundaries

G17G uses direct fast-forward delivery: local-only feature branch, verified
material commit, fresh moved-main guard, fast-forward of local `main`, first
push and native/direct/GitHub read-back, then an exact two-file compact pushed-
status correction and second push. It is not pull-request or Release delivery;
the feature branch is not pushed. Material commit and push identities are
recorded only after those events.

Frontend typecheck/Vitest/build, WebExtension typecheck/tests/build, browser
acceptance, real Chrome, native download, browser Cookie replacement, complete
browser authentication and CSRF protection, BFF penetration testing,
OIDC/Auth0/email, live provider/source/model, hosted deployment, managed
production PostgreSQL, backup/restore/PITR, and Gate 2 are **OMITTED — NOT
PASSED**.

SessionSvc-3C, logout/current revoke, revoke-one-other, revoke-all, OIDC Core,
Auth0 adapter/configuration, AuthDB-4, provider lifecycle and operator controls,
FastAPI BFF, Cookie transport, React account/session UX, report/project
PostgreSQL, filesystem migration, selected-source runtime, deployment/recovery,
and Gates 2–6 remain future and separately gated.

Fixed v0.9 remains unchanged. Delivery was authorized, but no executable tag or
Release contract was part of this slice.

## 11. Later G17H SessionSvc-3C contract-freeze relationship

[G17H](phase_6g_g17h_session_revocation_contract_freeze.md) later records the
G17G closure as Mixed/non-blocking: runtime contradiction none, standalone
correction none, hardening slice none, with only the integration owner's stale
3A module description deferred to its next lawful modification. G17H freezes
the remaining three revocation operations over G17G's existing private guard
material without changing it. The future service uses one lock/event/UoW/
gateway call per operation, reuses `CookieDisposition`, exposes no context,
UUID, count, or target oracle, and keeps current/all versus one-other commit/
close behavior distinct. G17I is reserved but unapproved and unstarted. G17G
remains implemented, accepted, uncomposed, and not user-facing; G17H changes no
Python, persistence, database, API, Cookie/CSRF transport, or 30/30 application
behavior.

## Later G17I relationship

G17I separately implements and accepts SessionSvc-3C. G17G's decision-time
`Mixed / non-blocking` verdict remains historical, and its sole carried issue is
resolved: the existing integration owner now truthfully describes and reports
SessionSvc-1/2A/2B/3A/3B/3C. Rotation source, results, token/C1 ownership, and
transaction semantics remain unchanged. G17G remains Closed, accepted,
uncomposed, and not user-facing.
