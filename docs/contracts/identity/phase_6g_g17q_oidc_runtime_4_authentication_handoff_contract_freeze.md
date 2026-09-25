# Phase 6G-G17Q — Provider-Neutral OIDC Runtime-4 Authentication Handoff Contract Freeze

中文名称：**Phase 6G-G17Q — Provider-Neutral OIDC Runtime-4
认证交接合同冻结**。

Full contract: **Provider-Neutral OIDC Runtime-4 Verified Identity
Normalization, Pre-Auth Routing, AuthDB-2 Session Issuance, Auth-Mutation
Security, and Application-Session Credential Handoff Contract Freeze**.

## 1. Purpose, status, and classification

Phase 6G-G17Q is **Closed as a docs-only/planning-only Runtime-4
exact-contract authority**. It freezes verified-email normalization and IDNA,
auth-mutation HMAC and canonical replay, pre-auth routing, AuthDB-2 composition,
and application-session credential handoff. It adds zero runtime, modifies zero
dependencies, performs zero provider or database execution, and changes no
Python, test, SQL, Alembic, configuration, API, frontend, or WebExtension path.

Runtime-4 readiness selects **Outcome B**: one G17Q documentation freeze,
followed by two sequential bounded runtime slices. The reserved successors are:

1. **Phase 6G-G17R — Provider-Neutral OIDC Runtime-4A Verified Email
   Normalization and Auth-Mutation Security Primitives Foundation**; and
2. **Phase 6G-G17S — Provider-Neutral OIDC Runtime-4B Pre-Auth Routing,
   AuthDB-2 Session Issuance, and Application-Session Credential Handoff
   Foundation**.

Both successors are reserved only. Neither is approved, implemented, or
started. G17Q does not create an implementation prompt.

## 2. Starting authority and fixed v0.9

The starting pushed `main` is:

```text
SHA: 125c17ba055318039dc749e5fe97c105fbf9b57a
title: docs: record Phase 6G-G17P push status
tree: 63a8493867572d4c0c0ee6569d7e7b77b7e6cb5b
sole parent: 008976048d42953a76fbbe10fe692fe20813e018
```

G17P material is:

```text
SHA: 008976048d42953a76fbbe10fe692fe20813e018
title: feat: add OIDC callback orchestration service
tree: 0b74e5b2aeb9545552ca2547a114ea8980ee8093
sole parent: a0dd04054499b641eb807655fd8a1630efb475ac
scope: 16 paths
statistics: 4147 additions / 6 deletions
new files: 4
new Python files: 3
existing Python modifications: 0
```

Native fetch, `FETCH_HEAD`, local `main`, `origin/main`, direct remote, and
GitHub branch/commit authority agreed at the starting SHA with ahead/behind
`0/0`. Every registered worktree was clean and operation-free. The G17Q local
and remote branch, associated pull request, and this authority path were absent.
All prompt-fixed current blobs matched.

The fixed v0.9 authority remains exactly:

```text
annotated tag: v0.9-provider-neutral-game-research
tag object: 3146118e5184a0ed50e0f26ab17e54443a47faa1
peeled target: 6f0f503a7367d5b3b5ccaf8d12fa8e583872c005
GitHub Release ID: 370723421
title: v0.9 — Provider-Neutral Game Research
draft: false
prerelease: false
latest: true
custom assets: 0
```

G17Q is not Release-qualified and authorizes no tag or Release action.

## 3. Independent G17P closure

The independent closure verdict is **Pass**.

The material and status commits have the exact SHA, title, tree, sole-parent,
path, and statistics identities above. The status commit changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md` with 186 additions
and zero deletions. Ancestry is pure and linear. G17P adds exactly four files,
three of them Python, and modifies zero existing Python files.

The direct callback module has exactly ten direct-module names; typed method
entry revalidation; the full-protocol provider private seam; zero client-secret
access; one transaction-Cookie/K2 decode; one state decode; one consume;
commit-on-unavailable; full consumed-projection validation before commit; and
provider work only after consume commit and close. Provider-error input performs
zero exchange. The code path performs one PKCE unseal and at most one Runtime-2
exchange. F1, same-K2 constant-time nonce proof, the two private handoff records,
one best-effort failure UoW, zero retry, zero application log/telemetry, and zero
FastAPI/SQLAlchemy/Alembic import remain exact. Authentication package exports
remain 28.

Correction required: **No**. Hardening required: **No**. Hidden blocking
contradiction: **No**. G17Q readiness: **Ready**.

G17P's recorded Ruff 311-file, mypy 290-file, 62-unit-test, 1,537-focused-test,
4,243 clean/hostile-test, Offline CLI, 60-test Alembic/static, FastAPI 2/2, and
PostgreSQL 18.6 results are historical G17P evidence only. G17Q does not rerun
or relabel them as G17Q execution gates.

## 4. Current product and foundation inventory

The current shipped application remains filesystem-backed with exactly 30
FastAPI method/path operations and 30 health capabilities. Browser
authentication, an authentication Cookie, OIDC transaction-Cookie transport, a
callback route, an application-session Cookie, Auth0 composition, and
PostgreSQL startup composition remain absent.

Foundation states are distinct:

| Foundation | Current state |
| --- | --- |
| OIDC Runtime 1 | implemented, accepted, uncomposed |
| OIDC Runtime 2A/2B | implemented, accepted, uncomposed |
| OIDC Runtime 3 | implemented, accepted, uncomposed, not user-facing |
| OIDC Runtime 4 | exact contract frozen by G17Q; runtime unimplemented, unapproved, not started |
| AuthDB-2 activation/sign-in/eviction | implemented database foundation, uncomposed |
| Auth0/BFF/Cookie/React authentication | future and unimplemented |

The database remains root `g16b0001`, head `g16v0011`, 11 revisions, six
business tables, 69 columns, 31 indexes, 25 RLS policies, 13 production
functions, 27 auth-function-owner ACL groups, 11 auth-runtime `EXECUTE`
signatures, eight capability roles, five environment login classes, and four
Engine/Session families. The authentication package remains 28 ordered exports
with five complete equality owners.

## 5. Runtime-4 decomposition

Outcome B rejects one broad Runtime-4 implementation slice, separate sign-up
and sign-in services, separate routing and mutation services, deferral until
Auth0/BFF, and a dependency-only implementation slice.

Normalization plus auth-mutation HMAC/canonicalization is one coherent,
independently testable security prerequisite. G17S can then compose only
accepted pure primitives, pre-auth, the session-token codec, and AuthDB-2.
Splitting sign-up from sign-in would duplicate normalization, token, metadata,
UoW, and result logic. Splitting routing from mutation would move private
normalized identity and session credential material across an unnecessary
service boundary. Provider-neutral Runtime 4 requires no live Auth0 tenant and
no BFF route.

## 6. Official Unicode and IDNA mechanism review

Primary sources were retrieved on **2026-09-04**:

- [Unicode Technical Standard #46, Revision 35](https://www.unicode.org/reports/tr46/tr46-35.html)
- [Python 3.13 `encodings.idna` documentation](https://docs.python.org/3.13/library/codecs.html#encodings.idna)
- [PyPI `idna` project metadata](https://pypi.org/project/idna/)
- [`idna` v3.19 release](https://github.com/kjd/idna/releases/tag/v3.19)
- [`idna` v3.19 history](https://github.com/kjd/idna/blob/v3.19/HISTORY.md)
- [`idna` v3.19 core source](https://github.com/kjd/idna/blob/v3.19/idna/core.py)
- [`idna` v3.19 generated IDNA data](https://github.com/kjd/idna/blob/v3.19/idna/idnadata.py)

UTS #46 is version 17.0.0 / Revision 35. Transitional processing is deprecated;
G17Q selects nontransitional processing. Python's standard-library
`encodings.idna` implements RFC 3490/IDNA2003 and explicitly directs IDNA2008
users to the third-party package, so it is insufficient for the selected
IDNA2008 + UTS-46 profile.

The selected package baseline is `idna` 3.19. Its metadata requires Python
`>=3.9` and records BSD-3-Clause licensing. Its generated Unicode table is
17.0.0. Relevant 3.19 behavior restores effective `std3_rules`, rejects
noncanonical A-label encodings, makes the relevant failures consistently members
of the `IDNAError` family, exposes `idna.unicode_version`, and makes the
deprecated transitional argument ignored. G17R therefore does not pass that
argument at all.

## 7. IDNA dependency profile

G17Q selects **I1 — a direct third-party `idna` dependency**. The exact future
manifest range is:

```text
idna>=3.19,<3.20
```

`idna>=3.19,<4` is too broad for a persistent canonicalization profile. The
normalized email becomes a durable uniqueness/collision key, the repository has
no backend Python lockfile, and a later 3.x release may change Unicode tables or
canonicalization behavior. The G17R manifest change owns this dependency; there
is no dependency-only slice.

G17R acceptance must prove the installed package satisfies `>=3.19,<3.20`,
`idna.unicode_version == "17.0.0"`, the repository's Python
`>=3.12,<3.14` requirement remains unchanged, `pip check` succeeds, and
BSD-3-Clause metadata is recorded. G17R must not rely on an `httpx` transitive
installation, use the standard-library IDNA codec, or implement custom IDNA.

## 8. Normalizer-version governance

The exact profile identifier is `gmi_verified_email_v1`. It binds:

```text
idna package range: >=3.19,<3.20
idna Unicode table: 17.0.0
UTS-46: nontransitional
STD3: enabled
local normalization: Python NFC, then Python casefold
```

The identifier is a private contract constant, not a database column, Cookie,
token, or public API field. G17Q adds no schema change.

All instances that can perform Runtime-4 mutations must use the same Python
major/minor, `unicodedata.unidata_version`, `idna` package version,
`idna.unicode_version`, and GMI profile identifier. Mixed profiles in one hosted
fleet are forbidden. Deployment must prove the homogeneous redacted profile
before accepting auth mutations.

Before changing the Python minor, `unicodedata` version, `idna` version, IDNA
Unicode table, or normalization algorithm, a separately approved compatibility
gate must re-normalize every stored non-null normalized email in an isolated
read-only process, prove byte equality with stored values, prove no new
collision, run the complete conformance corpus, and block rollout on any
difference. Normalization is not claimed stable across arbitrary Python or
Unicode upgrades. G17R must reject local-part code points categorized as
unassigned by its active runtime profile.

## 9. Exact verified-email normalization

`normalize_verified_email` is one synchronous pure function and performs the
following order exactly.

### 9.1 Raw input

1. Require exact built-in `str`; strict UTF-8 encoding must succeed.
2. Reject a surrogate, NUL, C0 control, DEL, C1 control, every Unicode
   whitespace code point, every Unicode noncharacter, and every code point
   categorized as unassigned by the active normalizer profile.
3. Require exactly one ASCII `@`, with nonempty local and domain parts. A
   full-width or mapped at-sign is never a separator.
4. Require the raw complete email to be 3..254 UTF-8 bytes and the raw local
   part to be 1..64 UTF-8 bytes.

### 9.2 Local part

5. Compute exactly `nfc_local = NFC(raw_local)`.
6. Reapply all local safety, assigned-code-point, and UTF-8 checks; require
   1..64 UTF-8 bytes.
7. Compute exactly once `folded_local = nfc_local.casefold()`.
8. Apply **no second NFC** after casefold. The frozen collision formula is
   exactly `casefold(NFC(local))`.
9. Reapply safety, assigned-code-point, and UTF-8 checks and require 1..64
   UTF-8 bytes. Reject casefold expansion beyond the limit.
10. Do not reject a combining mark solely because it is a combining mark. This
    local part is a conservative collision key, not identity authority.

### 9.3 Domain prechecks and mapping

11. Before mapping, reject a domain beginning or ending with U+002E, U+3002,
    U+FF0E, or U+FF61. Internal recognized separators may be mapped. Never strip
    or accept a trailing root dot.
12. Apply exactly:

    ```python
    idna.uts46_remap(
        raw_domain,
        std3_rules=True,
    )
    ```

    Do not pass the deprecated `transitional` argument. The selected profile is
    nontransitional.
13. Map every `idna.IDNAError` to one value-free normalization failure. Never
    expose the third-party message, domain, code point, or position.
14. After mapping, reject a leading dot, trailing dot, adjacent dots, or empty
    label.
15. Encode with strict IDNA2008 validation:

    ```python
    idna.encode(
        remapped_domain,
        strict=True,
        uts46=False,
    )
    ```

16. Require exact lowercase ASCII output, every A-label 1..63 bytes, and the
    complete ASCII domain 1..253 bytes. Reject invalid `xn--`, noncanonical
    Punycode, ContextJ, ContextO, Bidi, hyphen, and leading-combiner failures.

### 9.4 Canonical round trip and final key

17. Decode the final ASCII domain in strict non-display mode, strictly re-encode
    that U-label without a second UTS-46 mapping, and require byte-for-byte
    equality with the lowercase ASCII domain. Lawful uppercase A-label input may
    be accepted but output is lowercase; a Unicode U-label is accepted only if
    the same round trip succeeds.
18. Construct `folded_local + "@" + ascii_domain`.
19. Require the final complete value to be 3..254 UTF-8 bytes.
20. Revalidate the existing AuthDB storage lexical contract: 3..320 UTF-8
    bytes, exactly one `@`, nonempty local/domain, lowercase ASCII
    letters/digits/dot/hyphen domain, no leading/trailing domain dot, and no
    adjacent domain dots. The semantic 254-byte limit is not expanded by the
    storage boundary.
21. Return one `NormalizedVerifiedEmail`.

The raw provider-validated email stays only in the private Runtime-3 handoff.
Email never links, merges, transfers, or authenticates accounts. Issuer plus
subject remains the sole external-identity key.

## 10. AuthMutationHmacKeyring

G17Q selects **K1 — dedicated `AuthMutationHmacKeyring`**. It does not reuse
`SessionHmacKeyring`, the transaction K2 keyring, the CSRF keyring, unkeyed
SessionSvc advisory helpers, or BFF-supplied lock/replay values.

Each private epoch record contains `key_id`, `key_bytes`, `effective_from`, and
`effective_until`. Key IDs are exact ASCII `[A-Za-z0-9_-]{1,16}`; key bytes are
exactly 32 bytes; timestamps are aware UTC; `effective_from` is inclusive and
`effective_until` exclusive, with `None` permitted only for the current epoch.

The keyring has exactly one current epoch and zero to two retained historical
epochs. IDs and key bytes are pairwise distinct. Epochs are strictly ordered,
contiguous, nonoverlapping, and unambiguous.

Runtime 4 selects exactly once by its one `observed_at`. A historical epoch
matches `effective_from <= observed_at < effective_until`; current matches
`effective_from <= observed_at` with no end. A gap or multiple match fails
closed before the mutation UoW. The same epoch owns every lock and replay
derivation for the invocation. Key ID is persisted nowhere and appears in no
attempt, audit, request, result, Cookie, or public output.

## 11. Rotation and fleet convergence

Because no key ID is persisted, routine rotation is a **quiesced coordinated
cutover**:

1. stop new Runtime-4 mutation work;
2. drain in-flight Runtime-4 mutations;
3. install one identical keyring and epoch schedule on every eligible instance;
4. end the old current epoch at exact `T`;
5. begin the new current epoch at the same exact `T`;
6. verify every instance reports the same redacted profile/keyring identity; and
7. resume mutation traffic only after convergence.

Old and new instances must never select different keys for the same
`observed_at`. Retain an old epoch's key material for at least 25 hours after
`effective_until`: the 24-hour failed-attempt retention/replay window plus a
one-hour rollout/clock margin. Retention permits reproduction for an old exact
observation; it does not make the epoch eligible for new observations.

Emergency removal quiesces traffic, removes the affected key, fails closed for
historical exact replay that requires it, never falls back to current, never
tries multiple keys, and never reveals which key is absent. It may forfeit exact
replay compatibility but never permits mixed active generations.

## 12. Canonical lock and replay encoding

One private low-level encoder owns these exact primitives:

| Value | Canonical encoding |
| --- | --- |
| UUID | 16 network-order bytes |
| text | strict UTF-8; unsigned 32-bit big-endian byte length; exact bytes |
| bytes | unsigned 32-bit big-endian length; exact bytes |
| signed lock integer | signed 64-bit big-endian two's complement |
| timestamp | aware UTC; signed 64-bit Unix microseconds |
| closed JSON metadata | lexically sorted keys; no insignificant whitespace; `ensure_ascii=false`; `allow_nan=false`; strict UTF-8 |
| integer constants | unsigned 32-bit big-endian |

It rejects bool-as-int, out-of-range integers, naive or unrepresentable
timestamps, wrong UUID types, wrong byte lengths, unknown metadata keys,
noncanonical JSON, surrogates, invalid UTF-8, and oversized input.

All HMAC messages start with ASCII domain, `0x00`, then canonical route/value
encoding. Locks use the first eight HMAC-SHA-256 bytes as a signed big-endian
64-bit integer; replay digests use all 32 bytes.

The six exact domains are:

```text
gmi.auth.lock.identity.v1
gmi.auth.lock.normalized-email.v1
gmi.auth.lock.user-session-set.v1
gmi.auth.lock.session-digest.v1
gmi.auth.activation-replay.v1
gmi.auth.sign-in-session-replay.v2
```

Identity encodes issuer then subject; normalized-email encodes the normalized
collision key; user-session-set encodes the exact user UUID; session-digest
encodes the exact 32-byte token hash.

Activation replay uses the current
`VerifiedSelfRegistrationActivationRequest` field order excluding only
`activation_replay_digest`: attempt UUID, provider subject, normalized email,
identity/email/session lock keys, user/identity/session UUIDs, session token
hash, closed safe metadata, observed time, the completed/activated/issued/failed
event UUIDs, and correlation UUID. This G17Q private encoder exactizes the
previously unimplemented caller encoding to the shared 32-bit length rules while
preserving the G16L/G16M v1 domain and field order; PostgreSQL continues treating
the digest as opaque.

Sign-in replay uses only `gmi.auth.sign-in-session-replay.v2` and preserves the
G16P/G16Q order: attempt UUID, attempt provider issuer, provider subject,
normalized email, identity/email/user-session-set/session-digest lock keys,
expected identity/user UUIDs, new session UUID, token hash, closed safe
metadata, observed time, login-succeeded/session-issued/terminal event UUIDs,
correlation UUID, unsigned integer 10, and `stable-lrs-eviction-v1`. New
Runtime-4 calls never use sign-in replay v1.

Activation and sign-in use the same selected epoch but distinct digest domains.
The current unkeyed `gmi.advisory.user-session-set.v1` and
`gmi.advisory.session-digest.v1` helpers are not used for Runtime-4 AuthDB-2
requests. A 64-bit advisory collision adds serialization only; attempt/row
locks, uniqueness and UUID/audit constraints, and function rechecks own
correctness.

## 13. Replay clarification

There is no special pre-known replay branch. Runtime 4 discovers replay only
after calling the selected AuthDB-2 function.

Every valid invocation reads one `observed_at`, issues one session token,
generates one route-specific UUID set, derives one lock set and replay digest,
and calls one AuthDB-2 function. An exact replay exists only when deterministic
injected dependencies reproduce the same observed time, raw token and digest,
UUIDs, safe metadata, lock values, replay digest, correlation ID, and handoff,
after which the database returns `replayed=true`.

Exact replay therefore does not mean zero factory calls, is not a public service
branch, is not automatic retry, and does not retrieve old secret material.
Production stores no replay capsule. Ordinary retries produce new material and
must fail closed or start a new OIDC attempt.

## 14. Runtime-4B service and type surface

G17S's direct-module-only names are:

```text
ApplicationSessionCredentialIntent
OidcAuthenticationHandoffRequest
OidcAuthenticationHandoffOutcome
OidcAuthenticationHandoffResult
OidcAuthenticationHandoffService
```

`ApplicationSessionCredentialIntent` has exact field order
`session_cookie_value`, `absolute_expires_at`. It is frozen, slotted,
repr-redacted, nonserializable, request-local, contains no CSRF token, and does
not serialize `Set-Cookie`.

`OidcAuthenticationHandoffRequest` has exact field order `callback_handoff`,
`client_metadata`, requiring exact `OidcCallbackHandoffMaterial` and exact
`SafeBrowserClientMetadata`. No raw HTTP request, headers, Cookie collection,
User-Agent, IP, origin, or FastAPI type enters Runtime 4. The request is frozen,
slotted, repr-redacted, and nonserializable.

`OidcAuthenticationHandoffOutcome` is an `Enum`, not a `str` subclass, in exact
order:

```text
SESSION_READY = "session_ready"
RESTART_REQUIRED = "restart_required"
```

`OidcAuthenticationHandoffResult` has exact field order `outcome`,
`session_credential_intent`, `return_destination`. Its only lawful matrices are:

- `SESSION_READY` + exact credential intent + exact original bounded return
  destination; or
- `RESTART_REQUIRED` + no credential intent + no return destination.

The result is frozen, slotted, repr-redacted, and nonserializable. There is no
third outcome.

The synchronous service has exactly:

```python
def complete_handoff(
    self,
    request: OidcAuthenticationHandoffRequest,
) -> OidcAuthenticationHandoffResult:
    ...
```

It contains zero `await`. Keyword-only constructor dependencies, in exact order,
are `pre_auth_uow_factory`, `auth_uow_factory`, `session_token_codec`,
`auth_mutation_hmac_keyring`, `wall_clock`, and `uuid_factory`. Factories and
clocks are synchronous: `pre_auth_uow_factory` produces a fresh exact
`PreAuthPersistenceUnitOfWork`, `auth_uow_factory` produces a fresh exact
`AuthPersistenceUnitOfWork`, `wall_clock` returns an aware datetime, and
`uuid_factory` returns an exact UUID. `session_token_codec` is exact
`ApplicationSessionTokenCodec`; `auth_mutation_hmac_keyring` is exact
`AuthMutationHmacKeyring`. Coroutine functions and async-callable objects are
rejected. Construction performs zero normalization, pre-auth lookup, clock,
UUID, entropy, token issue, HMAC, UoW creation, database, network, or provider
work. Runtime 4 receives and closes no provider adapter.

## 15. Pre-auth contract

The exact sequence is: validate request; revalidate the G17P handoff; normalize
verified raw email; open one `PreAuthPersistenceUnitOfWork`; call
`resolve_external_identity(issuer, subject)` exactly once; validate exact `None`
or exact `PreAuthExternalIdentityProjection`; exit and allow read-only rollback
and close; only then select/open an AuthDB-2 mutation UoW.

There is no explicit pre-auth commit and no UoW overlap. A projection requires
exact class `PreAuthExternalIdentityProjection` and this current field contract:

```text
external_identity_id: exact UUID
user_id: exact UUID
user_role: exact "user" or "operator_admin"
user_status: exact "active", "disabled", "deletion_pending", or "deleted"
user_updated_at: aware UTC datetime
user_deleted_at: aware UTC datetime only for deleted; otherwise None
```

Wrong class, malformed projection, resolver error, UoW entry error, or
close/rollback error returns generic `restart_required`, issues zero session
token, opens zero mutation UoW, and makes zero AuthDB-1 terminal-failure call.
A non-`Exception` `BaseException` propagates. Operational failure may leave the
Runtime-3 attempt consumed-pending for current bounded cleanup. Pre-auth is only
a routing hint; the chosen AuthDB-2 function rechecks durable state under locks.

## 16. Routing matrix

| Intent | Pre-auth binding | User state | Mutation owner |
| --- | --- | --- | --- |
| `sign_up` | absent | n/a | activation function |
| `sign_up` | existing | active user | activation → generic `identity_conflict` |
| `sign_up` | existing | active operator | activation → generic `identity_conflict` |
| `sign_up` | existing | disabled | activation → generic `account_unavailable` |
| `sign_up` | existing | `deletion_pending` | activation → generic `account_unavailable` |
| `sign_up` | existing | deleted | activation → generic `account_unavailable` |
| `sign_in` | absent | n/a | sign-in with fresh opaque expected identity/user IDs → generic `identity_not_found` |
| `sign_in` | existing | active user | sign-in function |
| `sign_in` | existing | active operator | sign-in function for basic session only |
| `sign_in` | existing | disabled | sign-in → generic `account_unavailable` |
| `sign_in` | existing | `deletion_pending` | sign-in → generic `account_unavailable` |
| `sign_in` | existing | deleted | sign-in → generic `account_unavailable` |

The exact selections are **R1** for absent-binding sign-in and **S1** for
existing-binding sign-up. Sign-up never becomes sign-in; sign-in never creates
an account; email never links/merges; pre-auth never becomes mutation authority.
Operator basic sign-in is not step-up; `operator_step_up` is outside ordinary
Runtime 4. No new failure-only database function, migration, gateway, or UoW
change is required.

## 17. Safe metadata and token ownership

One exact `SafeBrowserClientMetadata` maps to `client_kind = "browser"` plus
`browser_family` and `operating_system_family` only when non-null. Raw
User-Agent, IP, geography, fingerprint, provider value, arbitrary JSON, extra
keys, and nested values are forbidden.

`ApplicationSessionTokenCodec.issue()` runs after validation, normalization,
successful pre-auth close, route selection, and the one observed time, but
before the mutation UoW. It runs exactly once for every route that will invoke
AuthDB-2, including expected local-unavailable R1/S1 routes, and never after
pre-auth operational failure. Only the 32-byte digest enters PostgreSQL. Wire
token and raw random bytes remain request-local. No session token is issued in a
database UoW and Runtime 4 creates no CSRF token.

## 18. Deterministic transaction order

G17S executes exactly:

1. exact request validation;
2. exact callback-handoff and metadata revalidation;
3. normalize raw verified email once;
4. open one read-only pre-auth UoW;
5. resolve issuer+subject once;
6. validate exact absence/projection;
7. close the pre-auth UoW;
8. select activation or sign-in route;
9. construct closed safe metadata;
10. read wall clock once;
11. require aware datetime and normalize UTC;
12. select one auth-mutation epoch by observed time;
13. issue one application-session token/digest;
14. generate the route-specific UUID sequence;
15. derive exact lock keys;
16. derive the route replay digest;
17. construct one exact AuthDB-2 request;
18. open one auth mutation UoW;
19. access gateway once;
20. call exactly one selected AuthDB-2 function;
21. validate the exact result before commit;
22. exact success/replay commits once;
23. exact local unavailable/replay commits once;
24. malformed/contradictory result rolls back;
25. close the mutation UoW;
26. only success commit plus successful close may create credential intent; and
27. return `session_ready` or generic `restart_required`.

There is zero provider/network work, overlapping UoW, distributed transaction,
automatic retry, or automatic replay. The database retains authority for the
existing ten-minute consume-to-completion deadline; `consumed_at` is not added
to the G17P handoff.

UUID generation is exact. Activation produces seven in this order:

```text
user_id
external_identity_id
session_id
self_registration_completed_event_id
account_activated_event_id
session_issued_event_id
self_registration_failed_event_id
```

Existing-binding sign-in produces four:

```text
session_id
login_succeeded_event_id
session_issued_event_id
terminal_event_id
```

Absent-binding R1 sign-in produces six:

```text
opaque expected_external_identity_id
opaque expected_user_id
session_id
login_succeeded_event_id
session_issued_event_id
terminal_event_id
```

Opaque expected IDs are never returned or adopted. No replay branch skips UUID
generation; deterministic replay invokes the same factories and receives the
same values.

## 19. Activation and sign-in contracts

Activation constructs exact current
`VerifiedSelfRegistrationActivationRequest`, using all current fields and
activation replay v1, and calls exactly
`activate_verified_self_registered_account`. Exact success requires exact
`VerifiedSelfRegistrationActivationResult` and:

```text
outcome: activated
authorization_attempt_id: callback-handoff attempt ID
user_id: generated user ID
external_identity_id: generated external-identity ID
session_id: generated session ID
activated_at: observed_at
session_created_at: observed_at
idle_expires_at: observed_at + 12 hours
absolute_expires_at: observed_at + 30 days
replayed: exact built-in bool
```

Exact outcome `unavailable` requires `authorization_attempt_id`, `user_id`,
`external_identity_id`, `session_id`, `activated_at`, `session_created_at`,
`idle_expires_at`, and `absolute_expires_at` all be `None`, with `replayed` an
exact built-in bool.

Sign-in constructs exact current `ExistingBindingSignInSessionRequest`, calls
exactly `sign_in_existing_binding_and_issue_application_session`, and uses only
replay v2, capacity mode `stable-lrs-eviction-v1`, and maximum 10. Exact success
requires exact `ExistingBindingSignInSessionResult` and:

```text
outcome: issued
authorization_attempt_id: callback-handoff attempt ID
user_id: exact expected user ID
external_identity_id: exact expected external-identity ID
session_id: generated session ID
signed_in_at: observed_at
session_created_at: observed_at
idle_expires_at: observed_at + 12 hours
absolute_expires_at: observed_at + 30 days
replayed: exact built-in bool
```

G16Q eviction may change durable victim/audit state but not the result
projection. Exact outcome `unavailable` requires
`authorization_attempt_id`, `user_id`, `external_identity_id`, `session_id`,
`signed_in_at`, `session_created_at`, `idle_expires_at`, and
`absolute_expires_at` all be `None`, with `replayed` an exact built-in bool.

Both first local unavailable and its exact replay commit database-owned
attempt/audit state and publish no credential. Every malformed or contradictory
result rolls back.

## 20. Mutation ambiguity and response loss

One invocation opens at most one mutation UoW and calls exactly one AuthDB-2
function.

- Exact unavailable: commit once, close, discard request-local credential
  material, return restart, zero retry.
- Exact success or success replay: validate all IDs/timestamps, commit once,
  close, only then construct credential intent.
- Malformed result: rollback, close, discard token, return restart.
- Commit raises: durability is ambiguous; make no second mutation/replay/read,
  publish no credential, discard the request-local reference, return restart.
- Commit succeeds and close raises: session may be durable; publish no
  credential, make no resolving read, discard the reference, return restart.

The contract claims bounded reference lifetime and non-publication, not secure
zeroization of immutable Python strings/bytes.

G17Q selects **C1 — new `ApplicationSessionCredentialIntent`** rather than the
rotation-specific replacement intent. Only definite commit plus close creates
it from the issued wire token and validated absolute expiry. Runtime 4 does not
serialize `__Host-gmi_session`, `Max-Age`, `Expires`, `Secure`, `HttpOnly`,
`SameSite`, or `Path`; the future BFF owns serialization.

Every callback clears the transaction Cookie. Future BFF combines the G17P clear
intent with the G17S application-session intent only for `session_ready`. If the
HTTP response is lost after success, the session may remain durable while the
browser receives no Cookie. No automatic replay/second issuance occurs; a new
OIDC attempt is required. The orphan remains bounded by idle/absolute expiry,
maximum-ten behavior, and future lifecycle cleanup.

## 21. Privacy and no-oracle

Every ordinary non-success result is `RESTART_REQUIRED`, with no credential
intent and no return destination. It reveals no binding state, intent-specific
failure, registration state, identity/email conflict, user lifecycle,
identity-not-found, capacity/eviction/collision, pre-auth/mutation/replay state,
commit/close ambiguity, normalization rule, IDNA detail, or key epoch.

Runtime 4 publishes no raw/normalized email, provider subject, raw session
bytes, token except inside the private credential intent, digest, replay digest,
HMAC/key ID, lock key, projection/generated UUID, database row/SQL/URL,
credential, or dependency representation through repr, error, log, audit,
public result, captured output, or documentation example. Existing database
functions remain audit owners. Runtime 4 adds zero application log, telemetry,
or audit vocabulary.

## 22. Future G17R paths and acceptance

G17R owns exactly:

```text
backend/pyproject.toml
backend/src/game_market_intel/authentication/identity_normalization.py
backend/src/game_market_intel/authentication/auth_mutation_security.py
backend/tests/unit/test_identity_normalization.py
backend/tests/unit/test_auth_mutation_security.py
```

That is one existing dependency path, four new Python paths, two new production
modules, two unit owners, zero existing Python modification, and zero
storage/migration/API change.

`identity_normalization.py` exposes only direct-module
`NormalizedVerifiedEmail` and `normalize_verified_email`.
`NormalizedVerifiedEmail` has sole field `normalized_email` and is frozen,
slotted, repr-redacted, nonserializable, and direct-module-only.
`auth_mutation_security.py` exposes only direct-module
`AuthMutationHmacKeyring`; all epoch and builder records remain private. None is
added to `authentication.__all__`.

The normalization unit owner must cover:

```text
exact record/function surface and frozen/slots/redacted/nonserializable behavior
wrong type and strict UTF-8
surrogate, NUL/C0/C1/DEL, Unicode whitespace, noncharacter, unassigned code point
exactly one ASCII @, empty parts, raw/local/final byte limits
NFC vectors, casefold expansion, explicit no-second-NFC, combining-mark vectors
full-width/internal dot mapping and leading/trailing/adjacent/empty-label rejection
UTS-46 nontransitional behavior, STD3, deviation, ContextJ/ContextO/Bidi
uppercase A-label, Unicode U-label, invalid/canonical xn-- round trip
label/domain lengths and effective 254-byte complete limit
storage lexical parity and value-free IDNA errors
no email linking
idna package/table version and normalization-profile identity
```

The security owner must cover:

```text
exact keyring construction, 32-byte keys, key-ID validation
aware UTC epoch boundaries, one current, zero-to-two history
contiguous nonoverlap and unique IDs/bytes
exact observed-at selection plus gap/overlap rejection
one selected epoch for every invocation derivation
all six domains, signed-64 lock derivation, full replay digest
activation-v1 and sign-in-v2 canonical encoding
stable-lrs-eviction-v1
bool-as-int and integer/time/UUID/bytes/JSON boundaries
deterministic reproduction for identical observed_at
domain and epoch separation
no key fallback, redacted repr, and no package-root export
```

No PostgreSQL owner belongs to G17R.

## 23. Future G17S paths and acceptance

G17S owns exactly:

```text
backend/src/game_market_intel/authentication/oidc_handoff.py
backend/tests/unit/test_oidc_handoff.py
backend/tests/integration/test_oidc_authentication_handoff_postgresql.py
```

That is three new Python paths, one production module, one unit owner, one real-
PostgreSQL owner, zero existing Python modification, zero dependency
modification, and zero storage/migration/API change. No name enters
`authentication.__all__`.

The unit owner must cover:

```text
enum values/order and exact record field order
frozen/slots/redacted/nonserializable behavior
constructor dependency validation and synchronous-callable requirements
zero hidden construction work and wrong input before hidden work
G17P handoff revalidation and one normalizer call
pre-auth absence/projection, role/status/deleted_at parity, entry/resolve/close faults
no overlapping UoWs and no token after a pre-auth operational failure
complete routing matrix, R1, S1, ordinary operator sign-in, no operator step-up
one metadata map, clock, key epoch, and session-token issue
route-specific UUID order/count, exact locks, exact replay builder
activation/sign-in request parity and sign-in v2 only
success validation, unavailable commit, malformed rollback
commit-before/after and close-after-commit ambiguity
no retry and no second mutation
credential only after commit plus close; no CSRF or Cookie serialization
response loss
no provider/network/await or FastAPI/Starlette/SQLAlchemy/Alembic import
no package-root export, privacy/no-oracle, and BaseException propagation
```

Exact replay tests use deterministic dependencies returning the same values and
never assert a zero-factory branch.

The required integration owner combines task-owned PostgreSQL 18.6, the exact
`g16b0001` to `g16v0011` graph, real pre-auth resolver/UoW, real auth UoW and
activation/sign-in/eviction functions, real token codec, Runtime-3 handoff, and
G17R primitives with zero live provider. It must cover:

```text
sign-up absent success and existing active/disabled/deletion-pending/deleted
sign-in active user, active operator, absent R1, disabled/deletion-pending/deleted
registration paused, normalized-email conflict, session-ID/digest collision
active counts 0–9, count 10 stable eviction, reachable greater-than-10 failure
activation exact replay and sign-in exact replay v2 with deterministic material
divergent replay, event-ID collision, advisory-key collision
binding created after pre-auth absence and binding changed after pre-auth hit
registration-pause, same-subject, same-email/different-subject races
same-user session-issuance race and same-attempt race
pre-auth UoW closed before mutation UoW
zero provider/network and zero raw token in PostgreSQL
zero subject/email in audit and credential only after definite commit plus close
mandatory skips zero
complete Session/Engine/row/role/database/container/listener/root cleanup
```

Commit/close fault injection remains primarily a unit responsibility. No live
Auth0 request belongs to G17S core acceptance.

## 24. Current application and database preservation

G17Q changes no shipped capability. The current application is still the
filesystem-backed 30/30 runtime. Database identity and inventory stay
`g16b0001` → `g16v0011`, 11/6/69/31/25/13 with ACL/EXECUTE 27/11, roles/login
classes 8/5, and four Engine/Session families. Authentication stays at 28
ordered exports and five complete equality owners.

Runtime 3 is implemented/uncomposed. Runtime 4 is contract-frozen but
unimplemented/unapproved/unstarted. No FastAPI application edge points to
Runtime 3 or Runtime 4.

## 25. Full v1.0 roadmap and estimates

The selected promise remains **Bounded Hosted Research Workspace v1.0** under
**Model H — Privately Hosted Individual-Account v1.0**.

The critical path after G17Q is:

```text
G17R Runtime-4A
→ G17S Runtime-4B
→ Auth0 provider/profile and tenant convergence
→ FastAPI BFF initiation/callback/Cookie composition
→ session/CSRF/logout/rotation/revocation routes
→ React registration/sign-in/recovery/session UX
→ final hosted convergence
→ internal formative testing
→ Gates 2 → 3 → 4 → 5 → 6
```

Parallel planning remains AuthDB-4; Automatic Report History and Project
Records PostgreSQL; filesystem inventory/import/cutover; export/deletion;
OpenCritic, IsThereAnyDeal, and Gamalytic methods; hosting/managed PostgreSQL;
secret manager; domain/TLS/egress/observability/recovery; and hosted
WebExtension go/no-go.

Minimum v1.0 still requires Runtime 4, Auth0 and tenant, BFF, opaque sessions,
CSRF/same-origin, React auth/session UX, AuthDB-4, PostgreSQL report/project
persistence, filesystem migration, export/deletion, quota/rate/abuse controls,
hosted operations/recovery, at least one accepted source dimension, formative
testing, and Gates 2–6. Preferred v1.0 retains all three independently accepted
OpenCritic, IsThereAnyDeal, and Gamalytic. Organizations, teams/shared
workspaces, billing, social login, enterprise federation, local/cloud sync,
offline authenticated mode, general crawling/arbitrary URL research,
additional providers, bilingual UI/report switching, and browser-store
distribution remain post-v1.0 or separately gated.

At the G17Q review frame, gross remaining was estimated at 35–60 minimum and
41–70 preferred, with critical-path depth 16–25 minimum and 18–28 preferred.
After G17Q closure:

| Estimate | Remaining |
| --- | ---: |
| Minimum credible gross | 34–59 material slices |
| Preferred gross | 40–69 material slices |
| Minimum critical-path depth | 15–24 slices |
| Preferred critical-path depth | 17–27 slices |
| Minimum parallelizable workload | approximately 19–35 slice-equivalents |
| Preferred parallelizable workload | approximately 23–42 slice-equivalents |

AuthDB-4 remains approximately 4–7 slices; complete v1.0 data persistence before
hosted recovery remains approximately 11–18; database plus managed PostgreSQL
plus backup/PITR/restore remains approximately 13–22. These are slice estimates,
not schedules.

## 26. Documentation acceptance and delivery

G17Q material is constrained to exactly 16 documentation paths, one new
Markdown file, zero Python/dependency/test/migration paths, no rename/deletion/
binary/mode change, strict UTF-8 without BOM, LF, final newline, no trailing
whitespace, balanced fences, valid heading/table/Mermaid/link structure, and
cross-document contract consistency. The new repository-relative path is 75
ASCII characters and its filename component is 70, within the prospective
120/100 rule.

The precommit documentation/static result is **PASS**: the material allowlist
is exact at 16 paths; the sole addition is this Markdown file; every material
file is text mode `100644`, strict UTF-8 without BOM, LF-only, final-newline
terminated, and free of trailing whitespace; `git diff --check` passes; fences,
heading hierarchy, tables, Mermaid, and relative links validate; official
source links and the 2026-09-04 retrieval date are exact; no unresolved
placeholder, private machine/user path, secret value, Cookie/token/credential
value, or database URL is present; protected paths are byte-identical; and the
required cross-document invariants and prohibited-contradiction scan pass.
G17Q does not self-record its own commit SHA.

Environment Setup, `pip check`, Ruff, mypy, pytest, Offline CLI, Alembic,
PostgreSQL, Docker, FastAPI runtime, frontend, WebExtension, browser/real Chrome,
native download, dependency installation, normalization/HMAC/handoff runtime,
redirect/Cookies, live discovery/JWKS/token/Auth0, hosted deployment, managed
PostgreSQL, backup/restore/PITR, and Gate 2 are **OMITTED — NOT PASSED**.

Delivery is direct fast-forward only: local feature branch, one material commit,
fast-forward local `main`, first main-only push and read-back, exact two-path
status correction, second main-only push, and final reconciliation. No remote
feature branch, pull request, merge commit, rebase, tag, or Release is allowed.

## 27. Next boundary

Phase 6G-G17S — Provider-Neutral OIDC Runtime-4B Pre-Auth Routing, AuthDB-2
Session Issuance, and Application-Session Credential Handoff Foundation may
become eligible for a separate implementation review and approval after
successful G17R delivery.

G17S implementation, Auth0, FastAPI BFF, Cookie transport, React account UX and
hosted composition remain unapproved and not started.

## 28. Later G17R implementation relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later independently closes this authority as **Pass** and implements its exact
five dependency/Python owners. The direct `idna>=3.19,<3.20` dependency,
`gmi_verified_email_v1` normalizer, K1 epoch selection, four advisory-lock
builders, activation-v1 variable-only framing, and sign-in-v2 every-field-once
framing are implemented and accepted with the frozen known-answer vectors.
There is no second NFC, transitional processing, trailing-dot acceptance, key
fallback, or replay-field double prefix.

G17R remains uncomposed and not user-facing. It changes no existing Python,
storage, migration, API, authentication package export, database object, or
current application edge. G17Q's original docs-only decision and historical
evidence remain unchanged.

## 29. Later G17S implementation relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later independently closes G17R as **Pass** and implements the exact Runtime-4B
state machine frozen here. R1 and S1, one normalizer call, a closed pre-auth UoW
before one AuthDB-2 mutation, one clock/epoch/token issue, route-specific UUID
counts, activation-v1/sign-in-v2 framing, unavailable commit, malformed rollback,
and C1 publication after commit plus close are implemented and accepted.

G17R and G17S now complete Runtime 4 as an uncomposed, not-user-facing backend
foundation. This later relationship preserves G17Q's original docs-only body;
Auth0/provider configuration, FastAPI BFF, Cookie/CSRF transport, and browser UX
remain future and unapproved.
