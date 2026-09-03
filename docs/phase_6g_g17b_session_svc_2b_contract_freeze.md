# Phase 6G-G17B — SessionSvc-2B Same-Origin JSON Mutation Authorization Guard Exact Runtime Contract Freeze

## 1. Classification and starting authority

G17B is an approved docs-only planning and review slice. It freezes one exact
future runtime contract and changes no production source, test, database,
migration, verifier, dependency, configuration, API, frontend, or WebExtension
artifact. It does not implement browser authentication or complete CSRF
protection.

The reconciled starting pushed `main` is
`f83bc807aeb31e2a6f6d59e2bdc9bd31837c7703`, titled
`docs: record Phase 6G-G17A.1 push status`, with tree
`7ddbb86128e0d8e15fb48742d1c1ece23dec4e5f` and sole parent
`2b64a1a83982fda72d06d5cd6c93c815afc37ff6`. Native Git, the direct remote,
and GitHub agreed before documentation work began. The current G16Z authority
is [the compact-path document](phase_6g_g16z_session_svc_2_contract_freeze.md);
its former long path is absent from the current tree.

## 2. G17A and G17A.1 closure review

The bounded G17A verdict is **Pass**. Its material commit is
`ed3f7723978bca2ac23f0d49c55f0c7e8a6ad3b4`; its status commit is
`81846fe63927c4482a8184ad42c6cce2b08204db`. SessionSvc-1 and SessionSvc-2A
are implemented, accepted, uncomposed, and not user-facing. The package has the
expected ten public names, the proof-bearing resolution and application-session
proof remain private and representation-safe, the private c1 codec and public
bootstrap service exist, and no mutation guard, FastAPI composition, or Cookie
delivery exists.

The bounded G17A.1 verdict is **Pass**. Its material commit is
`2b64a1a83982fda72d06d5cd6c93c815afc37ff6`; its status commit is the starting
`main`. The material change contains the expected byte-identical `R100` rename,
the compact path is current, the former path is not tracked, and the prospective
120-character repository-relative / 100-character filename-component rule is
current. G17A.1 changed no runtime, test, or database artifact.

G17A and G17A.1 Ruff, mypy, pytest, CLI, Alembic, PostgreSQL, detached-worktree,
and cleanup results are repository-recorded historical evidence reported by
Codex; none is rerun by G17B.

## 3. Governing G16H/G16X/G16Z decisions

[G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
requires a valid session, same-origin evidence, exact JSON mutation shape, Fetch
Metadata, and a session-bound CSRF value before a future browser mutation is
authorized. [G16X](phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md)
keeps provider-neutral current-session proof, CSRF bootstrap, mutation guarding,
and transport composition as bounded steps. G16Z selected Outcome B for its own
decomposition: SessionSvc-2A first, then SessionSvc-2B.

G17B preserves those security predicates while fixing metadata preflight before
session resolution. The conjunction is unchanged; the evaluation order avoids
database/touch amplification from malformed or cross-origin requests and keeps
public failures coarse. This is the exact successor refinement, not a rewrite of
the decision-time histories.

## 4. Current SessionSvc-2A runtime seam

The current ordered authentication package exports are exactly:

1. `ApplicationSessionTokenCodec`
2. `SessionHmacKeyring`
3. `CurrentSessionService`
4. `CurrentSessionOutcome`
5. `CookieDisposition`
6. `SafeAuthenticatedSessionContext`
7. `CurrentSessionResolution`
8. `CsrfHmacKeyring`
9. `SessionCsrfBootstrapService`
10. `SessionCsrfBootstrapResult`

`CurrentSessionService.resolve()` delegates once to private
`_resolve_with_proof()` and returns only `CurrentSessionResolution`.
`_CurrentSessionProofResolution` carries that exact public resolution plus a
repr-suppressed `_CurrentApplicationSessionProof`; only an authenticated result
has a proof, and its context must match. `CsrfHmacKeyring` is public and
immutable. `_SessionBoundCsrfTokenCodec` remains same-package private and owns
strict canonical, proof-bound c1 issue/verify behavior, active/retiring key
support, and constant-time HMAC comparison.

One private current-session resolution owns one service clock read, at most one
pre-auth unit of work, at most one authenticated touch unit of work, and terminal
commit or rollback before return. It makes no provider/network call and imports
no FastAPI surface. These seams are sufficient for the five-path future contract
in section 10.

## 5. Current shipped application versus implemented foundations

The shipped application remains filesystem-backed and PostgreSQL-uncomposed at
exactly 30 FastAPI method/path operations and 30 health capabilities. The current
database head remains `g16v0011`. SessionSvc-1 and SessionSvc-2A are backend
foundations only. There is no Auth0/OIDC runtime, authentication Cookie transport,
CSRF bootstrap route, same-origin mutation guard, BFF authentication composition,
or complete browser CSRF protection.

## 6. SessionSvc-2B unresolved-decision inventory

G17B closes every 2B decision needed for a bounded future implementation: one
module rather than a split; exact future implementation phase number **Phase
6G-G17C** if that runtime is separately approved; four exact public names and
their export order; one private trusted-origin representation; constructor and
request fields; strict method, Origin, Referer, Fetch Metadata, and media-type
rules; raw duplicate
ownership; metadata-first ordering; one guard clock; closed outcome and Cookie
mapping; exact exception/privacy rules; five exact future Python paths; and unit
plus PostgreSQL acceptance ownership.

No proof, raw session bytes, c1 codec, proof cache, context variable, thread-local
state, proof persistence, Cookie re-decode, second lookup/touch, or nested unit of
work is added.

## 7. Official primary-source review

The bounded review was retrieved on **2026-09-02**. External sources support
protocol and library facts only; all GMI names, paths, bounds, ordering, outcome
taxonomy, c1 format, key windows, and Cookie policy below remain repository
decisions.

| Source | Classification | Exact question supported |
|---|---|---|
| [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html) | Standard | Origin tuple, same-origin equality, serialization, host case, and default-port treatment |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) | Standard | Case-sensitive method tokens, safe-method semantics, and `Content-Type` field meaning/ambiguity |
| [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/) | Living standard | Browser request origin/referrer processing context |
| [W3C Fetch Metadata Request Headers](https://www.w3.org/TR/fetch-metadata/) | Standard-track draft (W3C Working Draft) | `Sec-Fetch-Site` vocabulary and request relationship signal |
| [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html) | Standard (IETF Best Current Practice) | Case-insensitive type/subtype tokens and parameter grammar constraints |
| [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html) | Standard | `application/json` media type and absence of defined parameters |
| [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) | Security guidance | Layered Origin/Referer, Fetch Metadata, custom-header, session-bound HMAC, and simple-content defenses |
| [Python 3.13 `urllib.parse`](https://docs.python.org/3.13/library/urllib.parse.html) | Official library docs | `urlsplit()` component behavior and its explicit non-validation boundary |
| [Python 3.13 `email.message`](https://docs.python.org/3.13/library/email.message.html) | Official library docs | Convenience content-type parsing and invalid-value fallback, reviewed but rejected for strict guard parsing |
| [Python 3.13 `hmac`](https://docs.python.org/3.13/library/hmac.html) | Official library docs | Timing-resistant digest comparison used by the existing private codec |

Repository policy is intentionally narrower than general web syntax: HTTPS-only
DNS origins, no IP literals or trailing dots, exact same-origin Fetch Metadata,
and parameter-free `application/json`.

## 8. Candidate comparison

| Candidate | Security/scope assessment | Decision |
|---|---|---|
| Candidate A — one provider-neutral guard | One reviewable boundary; reuses the private proof and c1 seams; independently unit-testable; parser and orchestration size remains bounded by one module and exact tables | Selected |
| Candidate B — split request-policy core and authorization composition | Smaller parser slice, but adds an internal policy-result seam that can be mis-sequenced or mistaken for authorization | Not selected; the one-module contract is independently reviewable |
| Candidate C — BFF passes booleans or normalized decisions | Trusts transport-owned normalization and weakens provider-neutral acceptance | Rejected |
| Candidate D — implement FastAPI middleware/dependency now | Mixes raw transport, Cookie, status, and service concerns before the BFF contract exists | Rejected |
| Candidate E — defer all 2B work until OIDC/BFF | Avoids a near-term core, but leaves a prerequisite of every future browser mutation unresolved | Not selected as the next boundary |
| Candidate F — public proof or public c1 verification | Widens secret-bearing authority and contradicts G16Z/G17A private-seam decisions | Rejected |

## 9. Terminal outcome

**Outcome A — freeze one bounded SessionSvc-2B runtime contract.** One new
provider-neutral `mutation_guard.py` can own strict parsing and authorization
composition without framework, storage, configuration, or database changes. The
existing same-package private seams are sufficient, and the exact five-path
implementation/acceptance surface remains reviewable. This is a future contract,
not implementation approval. Its reserved future implementation phase number is
Phase 6G-G17C; reserving that name does not approve or start it.

## 10. Exact future module and path contract

The future module is exactly:

```text
backend/src/game_market_intel/authentication/mutation_guard.py
```

It owns the private trusted-origin parser, observed Origin and Referer parsers,
method/Fetch Metadata/media policy, immutable request and result models, one
guard service, private current-session resolution, private c1 verification,
failure mapping, and safe representations.

The exact future Python source/test allowlist is:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/mutation_guard.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/integration/test_current_session_service_postgresql.py
```

Arithmetic: three existing files modified, two new files created, five total
paths. `session_security.py`, `current_session.py`, `csrf.py`, the existing
current-session and CSRF unit tests, the PostgreSQL verifier, and all Alembic
files remain byte-identical in that future slice.

## 11. Exact public exports and private names

The current ten exports stay byte-for-byte ordered. The future package appends,
in exactly this order:

11. `SessionMutationGuard`
12. `SessionMutationOutcome`
13. `SessionMutationRequestMetadata`
14. `SessionMutationAuthorizationResult`

The future total is exactly 14. The new public signatures are:

```python
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal
from uuid import UUID

type SessionMutationOutcome = Literal[
    "not_applicable",
    "authorized",
    "rejected",
    "anonymous",
    "invalid_session",
    "account_unavailable",
    "deletion_pending",
    "service_unavailable",
]

@dataclass(frozen=True, slots=True, repr=False)
class SessionMutationRequestMetadata:
    method: str
    origin: str | None
    referer: str | None
    sec_fetch_site: str | None
    content_type: str | None
    csrf_token: str | None = field(repr=False)
    session_cookie: str | None = field(repr=False)
    correlation_id: UUID = field(repr=False)

    def __post_init__(self) -> None: ...

    def __repr__(self) -> str:
        return "SessionMutationRequestMetadata()"

@dataclass(frozen=True, slots=True)
class SessionMutationAuthorizationResult:
    outcome: SessionMutationOutcome
    cookie_disposition: CookieDisposition
    context: SafeAuthenticatedSessionContext | None = field(repr=False)

    def __post_init__(self) -> None: ...

class SessionMutationGuard:
    def __init__(
        self,
        current_session_service: CurrentSessionService,
        *,
        csrf_keyring: CsrfHmacKeyring,
        expected_origin: str,
        clock: Callable[[], datetime],
    ) -> None: ...

    def __repr__(self) -> str:
        return "SessionMutationGuard()"

    def authorize(
        self,
        request: SessionMutationRequestMetadata,
    ) -> SessionMutationAuthorizationResult: ...
```

The request constructor accepts only exact `str`/`None` field types and an exact
`UUID`; type failure raises generic `ValueError`. Content semantics are evaluated
by `authorize()`. The result constructor enforces the closed outcome, Cookie,
and context matrix in section 21.

The new private record is exactly `_TrustedOrigin`, frozen, slotted, and
`repr=False`, with `scheme: Literal["https"]`, repr-suppressed `host: str`, and
`port: int`. It is not exported. Existing `_CurrentSessionProofResolution`,
`_CurrentApplicationSessionProof`, and `_SessionBoundCsrfTokenCodec` are reused
privately. No private proof, c1 codec, parsed-origin record, raw-session type, or
policy-success object becomes public. No other private record, service, or
capability type is authorized; names of pure module-private parser helpers are
non-contractual implementation detail and cannot create another seam.

Construction requires `type(current_session_service) is CurrentSessionService`,
`type(csrf_keyring) is CsrfHmacKeyring`, `type(expected_origin) is str`, a
callable clock, and a valid exact `expected_origin`; otherwise it raises one
generic configuration `ValueError`. It parses the trusted origin once and
constructs the private c1 codec internally. It does not invoke dependencies,
read time/environment,
access secrets or a database, construct an engine/singleton, or make a network
call.

## 12. Trusted hosted-origin contract

`expected_origin` is one exact `str`, 1–2048 ASCII characters. It must contain no
control, whitespace, backslash, percent escape, or userinfo. `urlsplit()` is only
a component splitter; explicit validation requires lowercase `https`, empty
path/query/fragment, and one DNS hostname. The hostname must already be lowercase
ASCII LDH/A-label form, contain at least two labels, be at most 253 characters, use
1–63 character letters/digits/hyphen labels with alphanumeric edges, and have no
trailing dot. Unicode is rejected rather than converted. Literal IPv4,
all-numeric dotted host forms, bracketed or unbracketed IPv6, and `localhost`
are rejected. An already-supplied lowercase ASCII `xn--` A-label is treated
literally and receives no IDNA transformation, decoding, or DNS lookup.

An absent port means effective port 443; explicit canonical decimal `:443` is
equivalent. An explicit nondefault decimal port from 1 through 65535 is retained
and must match observations. Empty, signed, padded, nondecimal, or out-of-range
ports are rejected. No wildcard, prefix/suffix/substring match, same-site
substitution, public-suffix lookup, DNS resolution, or network access is used.

## 13. Origin contract

For a protected request, a present Origin is authoritative. It must be one
selected value of 1–2048 ASCII characters containing exactly one serialized
HTTPS origin: scheme, DNS host, and optional port only. `null`, whitespace,
control, backslash, percent encoding, userinfo, path, query, fragment, lists,
commas, multiple serialized origins, IP literals, `localhost`, trailing dots,
and malformed values are rejected. Scheme and host are compared after ASCII
lowercasing; host validation otherwise matches section 12. Port comparison uses
the effective-port rules in section 12.

The normalized `(scheme, host, effective_port)` tuple must equal the trusted
tuple. A present invalid, `null`, malformed, or foreign Origin never falls back
to Referer.

## 14. Referer fallback contract

Referer is consulted only when Origin is absent. It must be one absolute HTTPS
URL of 1–4096 ASCII characters with a valid DNS authority matching sections 12
and 13. Userinfo, fragment, control, whitespace, backslash, IP literals,
`localhost`, trailing dots, and malformed ports are rejected. Path and query may
be present and are ignored after origin extraction; percent encoding is allowed
only there, never in scheme or authority. The extracted normalized tuple must
equal the trusted tuple. Missing or foreign Referer is rejected. Full-URL and
prefix comparisons are forbidden.

## 15. Fetch Metadata contract

Every protected mutation requires the one selected value to be exactly
`same-origin`. Missing, `same-site`, `cross-site`, `none`, case variants, lists,
unknown values, non-ASCII, controls, whitespace, empty values, and values longer
than 16 characters are rejected. G16H's future allowlisted authentication-start
exception for `none` remains outside this guard.

## 16. HTTP method contract

Methods are exact, case-sensitive ASCII strings no longer than 16 characters.
`GET`, `HEAD`, and `OPTIONS` return `not_applicable` with no authentication or
authorization implication and no dependency work. `POST`, `PUT`, `PATCH`, and
`DELETE` are protected. `TRACE` is always rejected. Empty, oversized, non-ASCII,
control-containing, lowercase, mixed-case, and unknown methods fail closed as
`rejected`. The guard never uppercases a method.

## 17. JSON media-type contract

The guard accepts exactly one selected `Content-Type` value of 1–256 ASCII
characters whose strict RFC token/type/subtype parse has case-insensitive essence
`application/json` and no parameters. A bounded private parser validates the
whole value; it does not use `email.message`, MIME sniffing, substring tests, or
an unbounded permissive split.

Type/subtype case variants such as `Application/JSON` are accepted. Every
parameter—including `charset=utf-8`—is rejected, so duplicate, malformed, or
quoted parameters are also rejected. `application/*+json`, missing/empty values,
lists/commas, leading/trailing/internal whitespace, controls, non-ASCII,
`text/plain`, form-urlencoded, and multipart values are rejected.

## 18. Request-metadata and BFF precondition contract

The request field order and types are exactly those in section 11. `authorize()`
requires `type(request) is SessionMutationRequestMetadata`; mismatch raises the
generic caller-input `ValueError` before dependency work. The selected
value bounds are: method 1–16 ASCII; Origin 1–2048 ASCII when present; Referer
1–4096 ASCII when present; `Sec-Fetch-Site` 1–16 ASCII when present;
`Content-Type` 1–256 ASCII when present; c1 48–63 ASCII when present; selected
session Cookie 0–4096 ASCII characters when present; and exact `UUID`
correlation ID.
The request and its secret-bearing fields have fully suppressed repr. Bounds and
syntax failures are request rejections, not uncaught parser exceptions. Only
wrong exact field/object types raise the generic caller-input `ValueError`.

The future BFF must provide zero or one selected raw field value for Origin,
Referer, `Sec-Fetch-Site`, `Content-Type`, and `X-GMI-CSRF`, plus zero or one
selected `__Host-gmi_session` Cookie value. Before constructing metadata it owns
raw ASGI/FastAPI collection, duplicate/combined-field rejection, Cookie header
parsing, duplicate same-name Cookie rejection, request-body sizing, and HTTP
status/envelope mapping. The guard never receives framework request/header/scope
objects, parses a Cookie header, or chooses among duplicate values.

## 19. Execution ordering and call-count contract

The exact order is:

```text
exact caller-object/type validation
→ exact method classification
→ safe-method not-applicable return
→ TRACE/unknown-method rejection
→ protected-request bounds and Origin/Referer/Fetch/media/c1-presence preflight
→ exactly one CurrentSessionService._resolve_with_proof() call
→ private result/proof/context parity validation
→ non-authenticated mapping
→ exactly one guard-owned verification clock read
→ exactly one private c1 verification
→ closed authorization result
```

Safe methods and request-policy rejection make zero current-session, guard-clock,
c1, and database calls. A protected request passing preflight makes exactly one
private current-session call. A non-authenticated result makes zero guard-clock
and c1 calls. An authenticated result makes exactly one guard-clock call; a
successfully validated clock then permits exactly one c1 verify, while clock
failure permits zero. No path issues a c1 token, generates entropy/UUID,
re-decodes the Cookie, opens an extra unit of work, repeats touch, retries, or
calls a provider or network.

The injected guard clock is not read during construction, safe/preflight failure,
or non-authenticated paths. Its authenticated-path value must be an exact aware
`datetime`, normalize to UTC, and survive UTC conversion; naive, invalid,
overflowing, or ordinary clock failure maps to `service_unavailable`. The clock
is read at most once. It is separate from the current-session service's internal
`observed_at` and is never returned, persisted, or audited.

## 20. Current-session and c1 authorization contract

The guard calls private `_resolve_with_proof(session_cookie, correlation_id)`
once and accepts only an exact `_CurrentSessionProofResolution` satisfying the
existing resolution/proof/context invariants. It neither exposes nor persists
the proof. Under the current service, this implies at most one pre-auth unit of
work and at most one authenticated touch unit of work, with no nested transaction
or second touch.

Only authenticated resolution reaches `_SessionBoundCsrfTokenCodec.verify()`.
The preflight enforces c1 presence and broad 48–63 ASCII bounds; the private codec
alone enforces canonical c1 structure, key lookup, proof binding, active/retiring
key validity, the exact day-31 boundary, and constant-time HMAC comparison. A
structurally invalid, wrong-session, unknown-key, expired-retiring-key, or HMAC-
invalid token receives the same generic rejection. The guard never issues a c1.

## 21. Result, Cookie-disposition, and failure mapping

The public result is flattened: it never nests `CurrentSessionResolution`.
Context appears only for `authorized`. In the matrix, `no action`, `retain`, and
`clear` mean the exact `CookieDisposition` literals `no_cookie_action`,
`retain_cookie`, and `clear_cookie`. The matrix is exact; `PA` means
at most one pre-auth unit of work and `AU` means at most one authenticated touch
unit of work, both owned by the current service.

| Condition | Outcome | Context | Cookie | Session calls | Guard clock | c1 verify | Database/UoW | Specific reason public? |
|---|---|---:|---|---:|---:|---:|---|---|
| Safe `GET` | `not_applicable` | No | no action | 0 | 0 | 0 | None | Method only |
| Safe `HEAD` | `not_applicable` | No | no action | 0 | 0 | 0 | None | Method only |
| Safe `OPTIONS` | `not_applicable` | No | no action | 0 | 0 | 0 | None | Method only |
| `TRACE` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Unknown/lowercase/mixed/empty/oversized/non-ASCII/control method | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Protected valid request, present valid Origin, valid JSON, valid c1 | `authorized` | Yes | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | Authorization only |
| Missing Origin, valid same-origin Referer, otherwise valid | `authorized` | Yes | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | Authorization only |
| Present valid same-origin Origin, all remaining inputs valid | `authorized` | Yes | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | Authorization only |
| Origin `null` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Foreign Origin | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Malformed/list Origin | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Missing Origin and Referer | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Foreign/malformed Referer with Origin absent | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Missing `Sec-Fetch-Site` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| `same-site` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| `cross-site` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| `none` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Valid parameter-free `application/json`, all remaining inputs valid | `authorized` | Yes | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | Authorization only |
| Type/subtype case variant without parameters, all remaining inputs valid | `authorized` | Yes | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | Authorization only |
| Any media parameter, including charset/quoted/duplicate | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| `text/plain` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Form-urlencoded | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Multipart | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Missing/malformed/list `Content-Type` | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Missing session Cookie, otherwise valid | `anonymous` | No | no action | 1 | 0 | 0 | None | Session class only |
| Malformed session Cookie, otherwise valid | `invalid_session` | No | clear | 1 | 0 | 0 | None | Session class only |
| Invalid/revoked/expired stored session | `invalid_session` | No | clear | 1 | 0 | 0 | ≤1 PA | Session class only |
| Disabled/deleted account | `account_unavailable` | No | clear | 1 | 0 | 0 | ≤1 PA | Session class only |
| Deletion-pending account | `deletion_pending` | No | clear | 1 | 0 | 0 | ≤1 PA | Session class only |
| Database/current-session dependency unavailable | `service_unavailable` | No | retain | 1 | 0 | 0 | ≤1 PA + ≤1 AU, terminal close | Failure text hidden |
| Missing/lexically out-of-bound c1 | `rejected` | No | no action | 0 | 0 | 0 | None | No |
| Structurally malformed c1 within broad bounds | `rejected` | No | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | No |
| Wrong-session c1 | `rejected` | No | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | No |
| Unknown CSRF key | `rejected` | No | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | No |
| Expired retiring CSRF key | `rejected` | No | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | No |
| Valid proof-bound active/eligible-retiring c1 | `authorized` | Yes | retain | 1 | 1 | 1 | ≤1 PA + ≤1 AU | Authorization only |
| Guard clock invalid/failure after authentication | `service_unavailable` | No | retain | 1 | 1 | 0 | ≤1 PA + ≤1 AU | Failure text hidden |
| Unexpected ordinary request-parser failure | `rejected` | No | no action | 0 | 0 | 0 | None | Failure text hidden |
| Unexpected ordinary current-session/proof/c1 invariant or dependency failure | `service_unavailable` | No | retain | 1 | 0 or 1 | 0 or 1 | Bounded current-service UoWs | Failure text hidden |

An exact wrong caller object/type raises one generic `ValueError` before any
dependency call. Untrusted malformed metadata maps to `rejected`; parser
exceptions do not escape. Ordinary dependency or invariant exceptions map to
`service_unavailable`, with original text hidden. `KeyboardInterrupt`,
`SystemExit`, `GeneratorExit`, and every other `BaseException` not derived from
`Exception` propagate.

Request-policy and invalid-c1 rejection never clear an otherwise valid Cookie.
Current-session terminal outcomes retain their existing dispositions.
Service-unavailable retains a syntactically valid selected Cookie. Denied results
never contain context.

## 22. Privacy and repr boundary

No public repr, error, log, audit, or result may contain the raw application-
session Cookie, raw session bytes, session digest, private proof, c1 token/HMAC,
CSRF key ID/bytes, Origin, Referer, full Content-Type, correlation/user/session
UUID, or dependency repr. The request and trusted-origin records fully suppress
repr; the result suppresses context; the guard repr is the fixed safe string in
section 11. Method class and generic outcome are safe to expose.

SessionSvc-2B performs no persistence, audit, log, serialization, model dump, or
raw-metadata mapping. Future operation/BFF audit ownership is outside this
contract.

## 23. Future unit acceptance

Future unit tests must prove exact 14-name exports and private-name absence;
frozen/slotted request/result records and safe reprs; strict constructor typing,
trusted-origin parsing, and zero construction side effects; the full method,
Origin, Referer, port, DNS/IDNA/IP/IPv6/trailing-dot, Fetch Metadata, and media
matrices; duplicate-value preconditions; every string bound; safe/preflight
zero-call behavior; one private session resolution, one guard clock, and one c1
verify maxima; current-session/Cookie mapping; proof-bound active/retiring key
behavior including the exact day-31 boundary; ordinary exception closure and
`BaseException` propagation; and absence of metadata/secrets from repr, error,
and result.

Imports and construction must perform no clock, environment, database, engine,
secret-manager, or network work and must import no FastAPI or Starlette type.

## 24. Future PostgreSQL acceptance

The existing
`backend/tests/integration/test_current_session_service_postgresql.py` remains
the sole future real-PostgreSQL acceptance owner. It must prove one valid stored
session plus valid same-origin JSON metadata plus a valid proof-bound c1 yields
authorization; at most one touch, no second pre-auth lookup/auth UoW, no nested
transaction, direct DML, provider, or network call; preflight rejection performs
zero database work; non-authentication performs no c1 verification; invalid,
wrong-session, and expired-key c1 values yield no context/authorization while
retaining a valid Cookie; and raw Cookie/session/c1/HMAC/key material is absent
from database values and audit.

Ordinary pytest remains database-free. No new verifier, migration, role, grant,
function, table, column, index, or policy belongs to SessionSvc-2B.

## 25. SessionSvc-3/BFF sequencing

SessionSvc-2B owns only provider-neutral request authorization. The future BFF
owns raw headers, duplicates, Cookie parsing/selection, body size, route/status/
envelope/cache/Set-Cookie/Cookie-clear, CORS, host, and proxy composition.

Future SessionSvc-3 owns inventory, current marker, rotation, logout, revoke-one,
and revoke-all orchestration. A SessionSvc-3 mutation operation must receive
`SessionMutationRequestMetadata`, own a `SessionMutationGuard` dependency, call
`authorize()` internally, and consume the returned `authorized` result and safe
context in the same call. It must not accept an authorization boolean, public
proof, caller-provided context, parsed-origin success, or precomputed result as
an input. The BFF receives only safe output and never receives the private proof,
raw bytes, or c1 internals.

Logout, revocation, rotation, account deletion/cancellation, data export,
operator mutations, and future report/project mutations require this guard plus
BFF composition before browser exposure. G17B exposes no route.

## 26. Database/API/configuration preservation

G17B and its future bounded 2B implementation require no database schema,
Alembic, PostgreSQL role/grant/function/policy, storage port, verifier, dependency,
lockfile, environment, `.env.example`, FastAPI route, Cookie serialization,
frontend, or WebExtension change. The future five-path allowlist is exhaustive;
a genuine need outside it requires a separately reviewed boundary rather than
silent scope growth.

## 27. Full v1.0 roadmap relationship

G17B preserves Bounded Hosted Research Workspace v1.0 and Model H. SessionSvc-2B
is a prerequisite foundation, not hosted delivery. Phase 6G-G17C is only the
exact reserved name of a separately approved future implementation.
SessionSvc-3, OIDC Core, Auth0 adapter/configuration, AuthDB-4, BFF, Cookie
transport, account/session UX,
report/project PostgreSQL persistence, filesystem migration, selected-source
runtime, deployment, operations, backup/restore/PITR, and Gates 2–6 remain
separately gated future work.

## 28. Explicit non-goals

This slice does not create Python or test files; execute Python/toolchain/runtime
gates; modify a migration/database/configuration/API; provision Auth0; perform an
OIDC/OAuth/email/provider request; expose a browser mutation; implement complete
CSRF protection; or start any successor phase.

## 29. Verification boundary

Only native/direct/GitHub authority checks, repository inspection, public
official-source review, decision-completeness review, documentation/static scope,
encoding/Markdown/link/privacy checks, historical-path classification, and
delivery reconciliation belong to G17B. Automatic Setup, Python execution,
`pip check`, Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI,
frontend/WebExtension checks and builds, browser/Chrome/native download, runtime
authentication/provider work, penetration testing, deployment, managed database
operations, backup/restore/PITR, and Gate 2 are **OMITTED — NOT PASSED**.

## 30. Fixed v0.9 preservation

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-prerelease,
latest, and has zero custom uploaded assets. G17B does not move or modify it.

## 31. Delivery boundary

The authorized path is a local-only G17B feature branch, one docs-only material
commit, fresh moved-main guard, direct fast-forward of local `main`, main-only
push/read-back, then a compact two-file pushed-status correction and a second
main-only push. There is no pull request, remote feature branch, merge commit,
rebase, squash, force push, tag, Release, asset, or repository-metadata action.
This authority document records no future commit identity or pre-delivery success
claim.

## 32. Later G17C implementation relationship

[G17C](phase_6g_g17c_session_mutation_guard_runtime_foundation.md) later
implements and accepts exactly this frozen five-Python-path contract after its
mandatory runtime, PostgreSQL, 30/30, and static gates pass. G17B remains the
docs-only contract-freeze authority and its decision-time statements remain
historically true. The guard is uncomposed and not user-facing: no database,
migration, verifier, dependency, configuration, FastAPI route, Cookie transport,
frontend, or WebExtension behavior is added. Complete browser CSRF protection,
SessionSvc-3, OIDC/Auth0, AuthDB-4, and BFF composition remain future.

## 33. Later G17D SessionSvc-3 contract-freeze relationship

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) later freezes the
SessionSvc-3 decomposition and future private mutation-material direction. Its
prospective clarification preserves one guard-owned authoritative execution
path: public `authorize()` discards private material, while future 3B/3C may
invoke the same private path once without calling public `authorize()` first.
The private method does not make proof or digest public and does not authorize
raw token exposure or a second current-session resolution. This is not a G17C
defect and does not rewrite G17B's decision-time body. G17C remains Closed and
unchanged; G17E is reserved but unapproved.

## 34. Later G17F private-material and rotation relationship

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) prospectively adds
same-package private material, codec-identity, and replacement-c1 methods for
future G17G. Public `authorize()` and every shipped G17C request-policy, call-
count, Cookie, failure, and privacy behavior remain unchanged. G17B's statement
that `_TrustedOrigin` was the sole new private record remains truthful for the
G17C slice at its decision time; G17F does not rewrite that history or expose
proof, digest, token, or c1 material publicly.

## 35. Later G17G private-material runtime relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later adds
the frozen private material record, authoritative private authorization path,
exact codec-identity predicate, and guard-owned replacement-`c1` issuer. Public
`authorize()` retains the G17C signature and public result and delegates exactly
once; G17C policy, Cookie mapping, call counts, ordinary-failure closure,
`BaseException` propagation, and privacy remain compatible. The decision-time
statement about G17C's `_TrustedOrigin` is historical and unchanged. No private
material becomes a package export or HTTP value.

## Later G17I relationship

G17I separately consumes G17C's private authorization material for all three
revocation operations. Each public method invokes that private path exactly once
and preserves G17B/G17C's origin, CSRF, Cookie, resolution, clock, verification,
failure, and privacy contracts. The material remains private and no HTTP or
package-root surface exposes it.
