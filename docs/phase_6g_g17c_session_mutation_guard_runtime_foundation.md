# Phase 6G-G17C — SessionSvc-2B Same-Origin Session-Bound Mutation Guard Runtime Foundation

## 1. Classification and exact starting authority

G17C is an approved backend-only runtime-foundation slice. It implements only
the provider-neutral SessionSvc-2B contract frozen by G17B and does not compose
that foundation into the current FastAPI application.

The reconciled starting pushed `main` is
`cc41e8dd1e8fe474248315ee1c6c1500cb481c08`, titled
`docs: record Phase 6G-G17B push status`, with tree
`df58e1387bd1b2705ba8d68ed1c7efb05fa99828` and sole parent
`392bed1989b6d1676bafcf27cc899fa5978db4f1`. Native Git, the direct HTTPS
remote, and GitHub agreed before implementation. All other registered worktrees
were clean, and the G17C feature branch did not exist locally or remotely before
the approved branch was created.

## 2. G17B closure and revalidation

The bounded G17B verdict is **Pass**. Its docs-only material commit is
`392bed1989b6d1676bafcf27cc899fa5978db4f1`; its pushed-status commit is the
starting `main`. G17B selected Outcome A and froze one exact five-Python-path
guard contract. Its package API, trusted-origin representation, parser policy,
metadata-first order, call limits, closed results, Cookie dispositions, privacy
rules, test ownership, and delivery boundary remain governing.

Revalidation confirmed the ten pre-G17C authentication exports in exact order,
the private proof-bearing resolution and application-session proof, the private
strict proof-bound c1 codec, and the absence of a pre-existing guard module or
test. No contradiction required reopening G17B.

## 3. Relationship to governing authorities

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
and [G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
continue to govern Model H and the future managed OIDC/BFF/browser architecture.
[G16X](phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md)
continues to govern the bounded provider-neutral service decomposition.
[G16Z](phase_6g_g16z_session_svc_2_contract_freeze.md) continues to govern
Outcome B's SessionSvc-2A/2B split. G17A remains the implemented SessionSvc-2A
foundation, and G17B remains the docs-only exact SessionSvc-2B contract freeze.

G17C advances only that frozen second sub-slice. It does not rewrite any
decision-time authority or turn a backend prerequisite into hosted delivery.

## 4. Exact material boundary

The exact Python source/test scope is three existing files modified and two new
files created:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/mutation_guard.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/integration/test_current_session_service_postgresql.py
```

The exact material documentation/current-authority scope is:

```text
AGENTS.md
README.md
backend/README.md
docs/architecture.md
docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
docs/phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g16z_session_svc_2_contract_freeze.md
docs/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md
docs/phase_6g_g17b_session_svc_2b_contract_freeze.md
docs/phase_6g_g17c_session_mutation_guard_runtime_foundation.md
```

The material boundary is therefore exactly 5 Python paths plus 11 authority
paths, 16 paths total. `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` are excluded from material and are eligible
only for the compact status correction after a successful first push and
read-back.

## 5. Exact public and private surface

The ordered authentication package exports are now exactly:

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
11. `SessionMutationGuard`
12. `SessionMutationOutcome`
13. `SessionMutationRequestMetadata`
14. `SessionMutationAuthorizationResult`

The closed outcome alias is:

```python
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
```

The public immutable request record has exact `method`, `origin`, `referer`,
`sec_fetch_site`, `content_type`, `csrf_token`, `session_cookie`, and
`correlation_id` fields. Its full representation is suppressed. The public
immutable result has exact `outcome`, `cookie_disposition`, and repr-suppressed
`context` fields; only `authorized` may carry a safe authenticated context.

`SessionMutationGuard` has the exact constructor and authorization surface:

```python
SessionMutationGuard(
    current_session_service: CurrentSessionService,
    *,
    csrf_keyring: CsrfHmacKeyring,
    expected_origin: str,
    clock: Callable[[], datetime],
)

authorize(
    request: SessionMutationRequestMetadata,
) -> SessionMutationAuthorizationResult
```

`_TrustedOrigin` is the sole new private record. It stores normalized HTTPS
scheme, ASCII DNS host, and effective port. The existing
`_CurrentSessionProofResolution`, `_CurrentApplicationSessionProof`, and
`_SessionBoundCsrfTokenCodec` remain private and are not package exports.

## 6. Trusted-origin and request-origin policy

The expected origin is parsed once at construction. It must be canonical
`https`, a lowercase ASCII DNS/A-label host with at least two valid labels, and
an effective port in `1..65535`. Omitted port means 443. An explicit
nondefault port is retained and must match exactly.

The parser rejects localhost, IPv4/all-numeric hosts, IPv6 literals, trailing
dots, uppercase canonical hosts, Unicode conversion, userinfo, percent encoding,
path, query, fragment, lists, whitespace, control characters, backslashes,
invalid or padded ports, DNS lookup, PSL work, and network work.

A present `Origin` is authoritative. It is accepted case-insensitively for the
HTTPS scheme and DNS host only when the normalized scheme/host/effective-port
tuple exactly matches the trusted origin. Invalid, null, list, or foreign Origin
never falls back. `Referer` is considered only when Origin is absent; it must be
an absolute HTTPS URL with the same origin tuple. A valid path and query are
allowed, valid percent escapes are checked, and fragments are rejected.

## 7. Fetch Metadata, method, media type, and bounds

Methods are case-sensitive. `GET`, `HEAD`, and `OPTIONS` return
`not_applicable` before metadata or session work. `POST`, `PUT`, `PATCH`, and
`DELETE` are protected. `TRACE`, unknown methods, malformed values, and case
variants return `rejected` before dependencies.

Every protected request requires exact `Sec-Fetch-Site: same-origin` and a
case-insensitive media-type essence equal to parameter-free
`application/json`. Parameters, suffix JSON, simple media types, lists,
whitespace, missing values, and malformed values reject. Selected ASCII values
are bounded before parser or dependency work: Origin 1..2048, Referer 1..4096,
Fetch Metadata 1..16, Content-Type 1..256, c1 48..63, and selected session
Cookie 0..4096.

## 8. Exact execution order and call limits

Authorization executes in this order:

1. exact request-object and field-type validation;
2. method classification;
3. immediate safe-method return or closed unsupported-method rejection;
4. protected metadata, origin, Fetch Metadata, media-type, and value-bound
   preflight;
5. exactly one private current-session proof resolution;
6. immediate mapping of a non-authenticated session outcome;
7. exactly one guard clock read for an authenticated proof;
8. exactly one private proof-bound c1 verification;
9. one closed public result.

Safe methods and failed preflight perform zero session resolutions, zero guard
clock reads, and zero c1 operations. A passed preflight performs one private
resolution. A non-authenticated result performs no guard clock or c1 work. An
authenticated result with a valid clock performs one c1 verification. G17C adds
no second Cookie decode, lookup, touch, unit of work, retry, entropy read, UUID,
provider call, or network call.

The existing private current-session resolution continues to own its own single
service clock plus at most one pre-auth read-only and one authenticated touch
unit of work. G17C does not duplicate or widen those transactions.

## 9. Result and Cookie matrix

| Outcome | Cookie disposition | Context |
| --- | --- | --- |
| `not_applicable` | `no_cookie_action` | none |
| `authorized` | `retain_cookie` | exact safe authenticated context |
| preflight `rejected` | `no_cookie_action` | none |
| authenticated c1 `rejected` | `retain_cookie` | none |
| `anonymous` | `no_cookie_action` | none |
| `invalid_session` | `clear_cookie` | none |
| `account_unavailable` | `clear_cookie` | none |
| `deletion_pending` | `clear_cookie` | none |
| `service_unavailable` | `retain_cookie` | none |

The result record rejects every other outcome/disposition/context combination.
In particular, a malformed or wrong-session c1 does not turn a valid session
Cookie into a clear-Cookie signal, and no denied result carries a context.

## 10. Failure and privacy boundary

Wrong public caller types and forged request records raise only the generic
pre-dependency request `ValueError`. Malformed request metadata closes as generic
`rejected`. Ordinary parser exceptions close as `rejected`; ordinary session,
private-invariant, clock, and codec exceptions close as `service_unavailable`.
Invalid private resolution/proof/context parity also closes as
`service_unavailable`. Non-`Exception` `BaseException` values propagate.

No original exception text crosses the boundary. Raw Cookie/session token,
digest, proof, c1, HMAC/key material, Origin, Referer, Content-Type, correlation
UUID, or dependency details appear in public repr, error text, result repr,
logs, audit rows, or persistence. The guard imports no FastAPI or Starlette
surface and adds no logging, audit, database, environment, provider, or network
behavior.

## 11. Unit and offline acceptance

Unit acceptance covers the exact 14-name export order and private-name absence;
frozen/slotted/type/repr contracts; every lawful and unlawful result shape;
constructor laziness; trusted-origin, Origin, Referer, port, method, Fetch
Metadata, media-type, and bound matrices; private proof/result parity; current
session outcome mapping; active and eligible retiring c1 values; day-31,
wrong-session, malformed, unknown-key, and invalid-HMAC rejection; exact call
limits; clock normalization; ordinary exception closure; `BaseException`
propagation; and privacy-safe output.

The focused authentication/persistence suite passed with `578 passed`; full Ruff
format and lint, strict mypy over `src` and `tests`, and clean full pytest passed.
The exact seven-variable hostile full pytest also passed with `3191 passed`;
clean full pytest likewise passed with `3191 passed`. Canonical offline CLI
verification passed in clean and exact hostile environments with 7 CLI paths,
8 output files, mock/fixture-only authority, active outbound guard, and 0
provider calls. Both GUID-scoped external output roots were removed.

## 12. Real PostgreSQL acceptance and unchanged database

The unchanged foundation verifier and the extended SessionSvc integration ran
separately against one task-owned PostgreSQL 18.6 container. The foundation
verifier completed with `mandatory skips: 0`, full lifecycle/security/session
acceptance, and cleanup. The extended integration proved valid stored-session
same-origin JSON plus proof-bound c1 authorization; metadata rejection before
database work; current-session non-authenticated mappings without guard clock or
c1 work; active/retiring/wrong-session/malformed c1 behavior; exact transaction
and call limits; rollback; safe output; database/audit secret absence;
`mandatory skips: 0`; and cleanup. The task container was removed.

No migration or verifier byte changed. Alembic remains one root, one head, and
11 linear revisions at `g16v0011`; complete offline upgrade and downgrade SQL
both pass. The unchanged database inventory is 6 business tables, 69 columns,
31 indexes, 25 policies, and 13 production functions, with 27 auth function-
owner ACL groups and 11 auth-runtime EXECUTE signatures.

## 13. Current application preservation

With `GMI_DATABASE_URL` absent and, separately, syntactically valid but
unreachable, current FastAPI remained exactly 30 method/path operations and 30
health capabilities. Both cases produced zero Engine construction, zero
database connection, zero migration, zero authentication/session route, and
zero `SessionMutationGuard` construction. FastAPI imports and composes no G17C
runtime.

There is no dependency, lock, environment, configuration, storage, production
API, migration, verifier, frontend, or WebExtension change. The shipped product
remains filesystem-backed and PostgreSQL-uncomposed. SessionSvc-1,
SessionSvc-2A, and SessionSvc-2B are accepted backend foundations only.

## 14. Omitted gates

Because G17C is a backend-only uncomposed foundation, the following are
**OMITTED — NOT PASSED**: frontend typecheck, frontend Vitest, frontend build,
WebExtension typecheck/tests/build, browser acceptance, real Chrome, native
download, complete browser CSRF protection, BFF penetration testing,
OIDC/Auth0/email, live provider/source/model work, hosted deployment, managed
production PostgreSQL, backup/restore/PITR, and Gate 2.

## 15. Fixed v0.9 preservation

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G17C does not move
or modify the tag or Release.

## 16. Delivery boundary

The authorized path is direct fast-forward delivery from local-only branch
`codex/phase-6g-g17c-session-mutation-guard`: material commit, fresh moved-main
guard, fast-forward of local `main`, first main-only push and complete read-back,
then an exact two-file compact status correction and second main-only push. The
feature branch remains local-only.

No pull request, remote feature branch, merge commit, rebase, squash,
cherry-pick, force push, tag, Release, asset, repository metadata, visibility,
ruleset, or branch-protection action belongs to this slice. This material
authority records no future commit identity or pre-delivery push-success claim.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 17. Remaining future work

SessionSvc-3 remains the future lifecycle orchestration owner and must invoke the
guard from request metadata rather than accept caller-supplied authorization,
context, proof, or origin-success booleans. OIDC Core, Auth0 tenant/adapter and
configuration, AuthDB-4, FastAPI BFF composition, Cookie parsing and transport,
Set-Cookie/clear behavior, CORS/host/proxy integration, complete browser CSRF
protection, React account/session UX, hosted deployment, and later operating
Gates remain separately approved future work.

## 18. Later G17D SessionSvc-3 contract-freeze relationship

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) later freezes the
SessionSvc-3 decomposition and future private mutation-material direction. The
prospective private material method remains one guard-owned authoritative
execution path and does not make proof, digest, raw token, Cookie, or c1 public.
Public `authorize()` remains compatible and discards private material; future
3B/3C may consume the same-package result once without duplicate authorization
or a second current-session resolution. G17C remains **Closed and unchanged**;
this direction is neither a correction nor a hardening slice. Future 3A uses the
public current-session service and does not modify the guard.

## 19. Later G17F SessionSvc-3B private guard contract

[G17F](phase_6g_g17f_session_rotation_contract_freeze.md) later exactizes the
prospective private extension for future G17G: one repr-suppressed authorization
material record, one authoritative private authorization path, one exact token-
codec identity predicate, and one guard-owned replacement-c1 issuer. Public
`authorize()` retains its signature and delegates once to the same path. Every
shipped G17C behavior remains unchanged, and G17F adds no runtime, BFF, Cookie,
database, or API composition.

## 20. Later G17G private guard implementation relationship

[G17G](phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
implements the exact private extension without changing the public guard
contract. One authoritative private path owns the former `authorize()` body;
public `authorize()` delegates once and returns only the existing authorization
result. The same execution may privately retain the current digest and guard
observation for an authorized rotation. Exact codec identity and replacement-
`c1` issuance are guard-owned. All G17C public outcomes, request policy, Cookie
semantics, resolution/clock/verification call counts, privacy, and failure
behavior remain accepted; there is no second authorization or resolution.

## Later G17I relationship

G17I separately uses `_authorize_with_mutation_material` as the sole guard path
for current, one-other, and all-session revocation. It validates the exact
material and full temporal relation before any lock, UUID, or UoW work. Denied
guard results preserve their exact outcome/Cookie pair; malformed or
contradictory material fails closed without persistence. G17C remains Closed,
accepted, byte-identical, and package-private where intended.
