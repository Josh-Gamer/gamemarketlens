# Session Oidc Relationships — Complete Segment

Retained contract/reference paragraphs from PROJECT_PHASE_CONTEXT.md lines 1128–1611 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. Phase acceptance and then-current capability statements remain dated checkpoints. Current facts are in [the runtime baseline](../../project/runtime-baseline.md); this relocation grants no execution and removes no applicable constraint.

## Phase 6G-G16Q implementation relationship

[Phase 6G-G16Q](../identity/phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
implements the exact G16P contract as an uncomposed database/security
foundation at linear head `g16p0008`: stable count-ten eviction, neutral
terminal-event ownership, v1/v2 replay, one eviction audit event, and one
two-column ACL group. The head has 8 revisions, 6 tables, 69 columns, 31
indexes, 25 policies, 8 functions, 25 ACL groups, and 6 auth EXECUTEs. The
application remains filesystem-backed 30/30. AuthDB-3 remains unapproved,
unimplemented, and not started.

## Phase 6G-G16R planning relationship

[Phase 6G-G16R](../identity/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
closes the docs-only AuthDB-3 decomposition with Outcome B. It splits current-
session touch/revocation, rotation, and own-session inventory/set revocation into
AuthDB-3A/3B/3C, and freezes only future linear child `g16r0009` for the exact
3A contract. G16R creates no revision, function, Python surface, runtime,
authentication composition, tag, or Release. Current head remains `g16p0008`;
the application remains filesystem-backed 30/30. All AuthDB-3 implementation
remains separately approved, unimplemented, and not started.

## Phase 6G-G16R.1 correction relationship

[Phase 6G-G16R.1](../identity/phase_6g_g16r_1_security_audit_provider_alias_contract_correction_and_authdb_3a_runtime.md)
corrects only G16R's future `session_touched` and `session_revoked` audit-row
provider value from null to exact `auth0`. G16R's Outcome B decomposition,
future `g16r0009`, inventory, RLS/ACL/EXECUTE plan, migration lifecycle, and
Closed status remain unchanged. Current `provider_alias TEXT NOT NULL`, its
non-null SQLAlchemy mapping, and `ck_security_audit_events_provider` remain
unchanged. Current head remains `g16p0008`; G16R.1 adds no runtime. AuthDB-3A
runtime is eligible only after this correction and still requires separate
explicit approval; it remains unimplemented and not started.

## Phase 6G-G16S implementation relationship

[Phase 6G-G16S](../identity/phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
implements the corrected G16R/G16R.1 AuthDB-3A contract as an uncomposed
backend/database-security foundation at linear head `g16r0009`. Current head
has nine revisions, six business tables, 69 columns, 31 indexes, 25 policies,
10 functions, 26 auth-function-owner ACL groups, eight auth-runtime EXECUTE
signatures, eight capability roles, five environment login classes, three
capability memberships, five environment-login memberships, four Engine/Session
families, 16 authorization failure categories, and 13 audit event names. The
two function-only operations implement five-minute-coalesced current-session
touch/12-hour idle refresh and local current-session revocation with exact
`user_logout` and `provider_alias = 'auth0'`. They remain disconnected from
FastAPI. The current application remains filesystem-backed at exactly 30
operations and 30 health capabilities, with no Auth0 adapter, BFF, Cookie,
CSRF, or React account UX. AuthDB-3B, AuthDB-3C, and AuthDB-4 remain
unapproved and unimplemented.

## Phase 6G-G16T planning relationship

[Phase 6G-G16T](../identity/phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration.md)
closes the docs-only AuthDB-3B exact contract with Outcome A: one future
in-place same-row application-session rotation over the unchanged G16S head.
It freezes future linear child `g16t0010`, same session UUID and active count,
old/new digest proof, server-owned counter increment, no grace, exact locking,
one `session_rotated` audit, one ACL-group delta, one EXECUTE, and guarded
downgrade. G16T creates no migration, function, Python surface, test, verifier,
service, BFF, Cookie, CSRF, Auth0, or React runtime. G16S remains Closed;
current head remains `g16r0009`; future `g16t0010` does not exist. The current
application remains filesystem-backed 30/30. AuthDB-3B runtime becomes
separately eligible but remains unapproved, unimplemented, and not started;
AuthDB-3C and AuthDB-4 remain future.

## Phase 6G-G16U implementation relationship

[Phase 6G-G16U](../identity/phase_6g_g16u_application_session_rotation_runtime_foundation.md)
implements G16T's exact AuthDB-3B contract as an uncomposed backend/database-
security foundation at linear head `g16t0010`. Current head has 10 revisions,
6 business tables, 69 columns, 31 indexes, 25 policies, 11 functions, 27
auth-function-owner ACL groups, 9 auth-runtime EXECUTE signatures, 8 capability
roles, 5 environment-login classes, 3 capability memberships, 5 environment-
login memberships, 4 Engine/Session families, 16 auth failure categories, and
14 audit event names. One function-only operation rotates the same session row
and UUID, replaces the digest, increments the counter, refreshes last-seen/idle
expiry within the absolute ceiling, writes exact `session_rotated` with
`provider_alias = 'auth0'`, and provides no grace or replay reconstruction.
The current application remains filesystem-backed at exactly 30 operations and
30 health capabilities. G16U adds no provider-neutral token service, FastAPI
composition, Auth0 adapter, BFF, Cookie, CSRF, or React account UX. AuthDB-3C
and AuthDB-4 remain future.

## Phase 6G-G16U.1 correction relationship

[Phase 6G-G16U.1](../reports/phase_6g_g16u_1_g16u_starting_authority_tree_correction_and_closure_alignment.md)
corrects G16U's recorded starting tree to canonical
`b96a89510f8e687e4441eb6707a6c6a6fb5ef315`; the prior values were documentation-
only transcription errors. G16U runtime remains Closed at current head
`g16t0010`; runtime, inventory, and the filesystem-backed 30/30 application are
unchanged. G16U.1 adds no runtime. AuthDB-3C still requires separate approval.

## Phase 6G-G16V planning relationship

[Phase 6G-G16V](../identity/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path.md)
closes the docs-only AuthDB-3C exact planning contract with Outcome A. It freezes
future linear child `g16v0011` for one owner-safe active-session summary, a
service-derived current marker, authenticated session-facade and direct-privilege
narrowing, and two function-only mutations for revoking one other own session or
all active own sessions including current. G16U and G16U.1 remain Closed; current
head remains `g16t0010`, and `g16v0011`, the safe summary, and both functions do
not exist. G16V adds no runtime or application composition. The current product
remains filesystem-backed at exactly 30 operations and 30 health capabilities;
AuthDB-3C runtime requires separate approval and AuthDB-4 remains future.

## Phase 6G-G16W implementation relationship

[Phase 6G-G16W](../identity/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
implements G16V's exact AuthDB-3C contract as an uncomposed backend/database-
security foundation at linear head `g16v0011`. Current head has 11 revisions,
6 business tables, 69 columns, 31 indexes, 25 policies, 13 functions, 27
auth-function-owner logical ACL groups, 11 auth-runtime EXECUTE signatures,
8 capability roles, 5 environment-login classes, 3 capability memberships,
5 environment-login memberships, 4 Engine/Session families, 16 authentication
failure categories, and 15 audit event names. The authenticated session facade
now exposes only an owner-safe active-session summary and has only eight safe
direct SELECT columns with zero UPDATE privilege. Revoke-one-other and revoke-
all are available only through two hardened auth functions. The current-marker
service remains future. The current application remains filesystem-backed at
exactly 30 operations and 30 health capabilities, with no FastAPI PostgreSQL
composition, Auth0/BFF, Cookie/CSRF, React account UX, or AuthDB-4 runtime.

## Phase 6G-G16W.1 documentation-correction relationship

[Phase 6G-G16W.1](../identity/phase_6g_g16w_1_own_session_lock_order_and_function_hardening_authority_documentation.md)
corrects documentation only; G16W runtime remains Pass and Closed and the
AuthDB-3 persistence family is Closed. Exact actor order is expected user row
`FOR UPDATE` → per-user session-set advisory transaction lock → current actor
session row `FOR UPDATE`. Revoke-all row-lock order is `session_id ASC`, while
summary display remains `last_seen_at DESC`, then `created_at DESC`, then
`session_id ASC`. Both functions are PL/pgSQL and `VOLATILE`,
`PARALLEL UNSAFE`, `STRICT`, `SECURITY DEFINER`, non-LEAKPROOF, owned by
`gmi_auth_function_owner`, with
`search_path = pg_catalog, gmi, pg_temp` and no PUBLIC EXECUTE. The current
application remains filesystem-backed and PostgreSQL-uncomposed at exactly 30
operations and 30 health capabilities.

## Phase 6G-G16X provider-neutral session-security planning relationship

[Phase 6G-G16X](../identity/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap.md)
is planning-only exact-contract authority after G16W.1 closure and the Closed
AuthDB-3 persistence family. It selects Outcome B: SessionSvc-1 owns the future
opaque-token/keyring/digest/advisory-key/current-proof/touch/safe-context
foundation; SessionSvc-2 separately owns future session-bound CSRF and the
same-origin mutation guard; SessionSvc-3 separately owns future current-marker,
inventory, rotation, logout, and own-session revocation orchestration. Only
SessionSvc-1 is the exact first future runtime candidate; all three runtime
slices remain unapproved, unimplemented, and not started. Current database head
remains `g16v0011`, and the current application remains filesystem-backed and
PostgreSQL-uncomposed at 30 operations and 30 health capabilities, with no
current Cookie, CSRF, Auth0, BFF, or browser-authentication behavior.

## Phase 6G-G16Y SessionSvc-1 runtime-foundation status

[Phase 6G-G16Y](../identity/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session.md)
later implements only SessionSvc-1 in `game_market_intel.authentication` with
the exact seven public names `ApplicationSessionTokenCodec`,
`SessionHmacKeyring`, `CurrentSessionService`, `CurrentSessionOutcome`,
`CookieDisposition`, `SafeAuthenticatedSessionContext`, and
`CurrentSessionResolution`. Its strict `s1` token, bounded HMAC keyring, digest,
advisory-key, private current-proof, function-only touch, and closed safe-context
boundary is implemented and accepted but uncomposed. It changes no database,
Alembic, persistence port/adapter/UoW, API, configuration, dependency, frontend,
or WebExtension surface. SessionSvc-2 and SessionSvc-3 remain future; the
application remains filesystem-backed and PostgreSQL-uncomposed at exact 30/30.

## Phase 6G-G16Z SessionSvc-2 planning relationship

[Phase 6G-G16Z](../identity/phase_6g_g16z_session_svc_2_contract_freeze.md)
is planning-only exact-contract authority. G16Y remains Closed and SessionSvc-1
remains implemented, accepted, uncomposed, and not user-facing. G16Z selects
Outcome B to split SessionSvc-2 into future 2A private proof handoff plus
session-bound CSRF bootstrap and future 2B same-origin mutation guarding; only
2A is frozen as the exact first future runtime candidate. Both remain
unapproved, unimplemented, and not started. The proof remains private, and the
current application remains filesystem-backed and PostgreSQL-uncomposed at
exact 30 operations and 30 health capabilities with no current CSRF behavior.

## Phase 6G-G16Z.1 SessionSvc-2A path-authority correction

[Phase 6G-G16Z.1](../identity/phase_6g_g16z_1_session_svc_2a_future_path_allowlist_and_existing_export_test_alignment.md)
is a docs-only correction under G16Z's unchanged governing Outcome B. It adds
`backend/tests/unit/test_session_security.py` to the future SessionSvc-2A
allowlist, which now contains seven Python source/test paths: five existing
files to modify and two new files to create. The existing exact ordered
seven-name package-export test is correct for the current runtime; a separately
approved future 2A runtime must update its expected value to G16Z's exact
ten-name order without weakening its private-name checks. SessionSvc-2A remains
unapproved, unimplemented, and not started, and the current runtime remains the
filesystem-backed, PostgreSQL-uncomposed 30-operation/30-capability product.

## Phase 6G-G17A SessionSvc-2A implementation relationship

[Phase 6G-G17A](../identity/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
implements exactly SessionSvc-2A with ten ordered public authentication exports,
a private same-package current-session proof handoff, and an immutable separate
CSRF HMAC keyring plus private `c1` codec and safe bootstrap service. The proof
remains nonpublic and secret-bearing objects retain safe representations. G17A
is accepted but uncomposed: it adds no database object, migration, persistence,
configuration, dependency, API, frontend, or WebExtension change. SessionSvc-2B
and SessionSvc-3 remain future, and the current application remains the
filesystem-backed, PostgreSQL-uncomposed 30-operation/30-capability product.

## Phase 6G-G17B SessionSvc-2B contract-freeze relationship

[Phase 6G-G17B](../identity/phase_6g_g17b_session_svc_2b_contract_freeze.md)
selects Outcome A and freezes one exact future provider-neutral
`mutation_guard.py` contract. It fixes strict HTTPS trusted-origin,
Origin/Referer, Fetch Metadata, method, parameter-free JSON, metadata-first,
private proof/c1, call-count, outcome, Cookie-disposition, privacy, five-path,
and future acceptance boundaries. G17B is docs-only: SessionSvc-2B runtime
remains unapproved, unimplemented, uncomposed, not started, and not user-facing.
The application remains filesystem-backed and PostgreSQL-uncomposed at 30/30.

## Phase 6G-G17C SessionSvc-2B runtime relationship

[Phase 6G-G17C](../identity/phase_6g_g17c_session_mutation_guard_runtime_foundation.md)
implements and accepts exactly G17B's provider-neutral same-origin session-bound
mutation guard. The authentication package now has fourteen ordered public
exports while the trusted-origin, current-session proof, and c1 codec remain
private. G17C is deliberately uncomposed and not user-facing: it adds no
database object, migration, verifier, configuration, dependency, FastAPI route,
Cookie transport, frontend, or WebExtension behavior. Complete browser CSRF
protection, SessionSvc-3, OIDC/Auth0, AuthDB-4, and BFF composition remain
future. The current product stays filesystem-backed and PostgreSQL-uncomposed at
exactly 30 operations and 30 health capabilities.

## Phase 6G-G17D SessionSvc-3 contract-freeze relationship

[Phase 6G-G17D](../identity/phase_6g_g17d_session_svc_3_contract_freeze.md)
is the closed docs-only SessionSvc-3 decomposition and exact first-runtime
contract authority. It selected three bounded slices: 3A owner-safe active-
session inventory with exactly one current marker, 3B current-session rotation
with replacement-Cookie intent, and 3C logout/revoke-one-other/revoke-all
orchestration. G17E later implements only 3A; 3B and 3C remain future. G17D also
freezes a later guard-owned private mutation-
material direction and transport-owned typed safe browser metadata direction
without exposing proof/digest/token material or modifying any runtime. G17C
remains Closed; SessionSvc-1/2A/2B remain implemented and uncomposed. Database
head `g16v0011`, the exact database catalog, and the filesystem-backed,
PostgreSQL-uncomposed 30-operation/30-capability application are unchanged.

## Phase 6G-G17D.1 SessionSvc-3A path-authority correction relationship

[Phase 6G-G17D.1](../identity/phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md)
corrects only the SessionSvc-3A path allowlist by adding the existing
mutation-guard export-test owner. The corrected G17E scope is six Python source/
test paths: four existing plus two new. G17D Candidate B, the G17E boundary,
and every SessionSvc-3A API, execution, result, privacy, and security contract
remain unchanged. G17E later honors that corrected path authority exactly.

## Phase 6G-G17E SessionSvc-3A runtime relationship

[Phase 6G-G17E](../identity/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md)
implements and accepts only the corrected SessionSvc-3A owner-safe active-session
inventory foundation. The authentication package has eighteen ordered public
exports. One public `CurrentSessionService.resolve` call gates one independent
inventory clock and one owner-bound authenticated read UoW; a successful read is
explicitly rolled back and validated only after close. Safe summaries preserve
the storage order and expose exactly one service-derived current marker. G17E
adds no inventory-owned mutation, commit, audit, migration, database object,
configuration, dependency, API, Cookie, frontend, or WebExtension behavior.
CurrentSessionService may still perform its existing touch. The service is
uncomposed and not user-facing; the filesystem-backed current application stays
at exactly 30 operations and 30 health capabilities. SessionSvc-3B/3C, private
mutation-material runtime, safe browser metadata runtime, OIDC/Auth0/AuthDB-4,
FastAPI BFF, Cookie transport, and React account/session UX remain future.

## Phase 6G-G17F SessionSvc-3B exact-contract relationship

[Phase 6G-G17F](../identity/phase_6g_g17f_session_rotation_contract_freeze.md)
is the docs-only exact-contract authority for future SessionSvc-3B. It preserves
G17E as Pass and Closed, selects one bounded rotation runtime under future
reserved G17G, and freezes the nine-path/24-export surface, T2 exact codec
identity, C1 guard-owned replacement c1, shared safe browser metadata, private
mutation material, K2 rotation-specific Cookie action, generic-unavailable
retain-Cookie correction, complete temporal prerequisite, and commit/close/
response-loss state machine. G17G is unapproved, unimplemented, and not started.
No current Python, test, database, configuration, API, frontend, WebExtension,
or 30/30 application behavior changes.

## Phase 6G-G17G SessionSvc-3B runtime relationship

[Phase 6G-G17G](../identity/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md)
later implements the exact G17F contract as an uncomposed backend runtime
foundation. It adds the closed safe-browser metadata value, private guard
material/authorization, exact codec-identity predicate, guard-owned replacement
`c1`, fresh `s1`/digest/locks/predicted context, one function-only auth UoW and
rotation call, and the closed replacement-intent/result boundary. SessionSvc-3B
is implemented and accepted but not user-facing. The current application remains
filesystem-backed and PostgreSQL-uncomposed at exactly 30 operations and 30
health capabilities; it exposes no rotation route or authentication Cookie.
SessionSvc-3C, OIDC/Auth0/AuthDB-4, BFF/Cookie transport, React, and hosted
composition remain future.

## Phase 6G-G17H SessionSvc-3C exact-contract relationship

[Phase 6G-G17H](../identity/phase_6g_g17h_session_revocation_contract_freeze.md)
is the docs-only exact-contract authority for the remaining SessionSvc-3C
revocation family. It carries G17G as Mixed/non-blocking because the integration
owner's stale 3A module description is non-authoritative drift, selects one
bounded future three-operation runtime, and reserves G17I without approval. The
future `OwnSessionRevocationService` reuses one private guard material path,
`CookieDisposition`, the existing session-set lock and auth UoW/gateway family,
and operation-specific current/other/all result, parity, no-oracle, commit/close,
and response-loss rules. Its runtime allowlist is eight Python paths, future
package surface is 28 names with five export owners, and the existing PostgreSQL
integration owner remains authoritative. G17H changes no Python, database,
configuration, API, frontend, or WebExtension behavior; SessionSvc-3C remains
unapproved, unimplemented, unstarted, uncomposed, and not user-facing. The
filesystem-backed shipped application remains exactly 30/30.

## Later Phase 6G-G17I relationship

[Phase 6G-G17I](../identity/phase_6g_g17i_session_revocation_runtime_foundation.md)
separately implements G17H's frozen SessionSvc-3C contract as the uncomposed
`OwnSessionRevocationService` with current, one-other, and all-session revoke
operations. The package surface is now exactly 28 names with five executable
export owners, and the carried integration-owner description is aligned through
SessionSvc-3C. G17I is implemented and accepted but remains uncomposed and not
user-facing; it adds no migration, route, Cookie/header transport, Auth0 or
provider logout, React UX, application PostgreSQL composition, or change to the
filesystem-backed 30-operation/30-capability application.

## Phase 6G-G17J OIDC Core planning relationship

[Phase 6G-G17J](../identity/phase_6g_g17j_oidc_core_first_runtime_contract_freeze.md)
closes G17I as Pass and is the docs-only authority for the provider-neutral OIDC
Core decomposition, dependency strategy, transaction-HMAC/PKCE-sealing rotation
separation, and exact first-runtime contract. It selects four bounded runtimes,
`httpx` plus staged explicit `cryptography`/PyJWT dependencies, and a versioned
K2 transaction Cookie selecting one three-key HMAC bundle without an AuthDB-1
schema change. It reserves G17K only; no dependency, Python runtime, database,
provider/Auth0, BFF/Cookie transport, React, or current 30/30 behavior changes.

## Phase 6G-G17K OIDC initiation runtime relationship

[Phase 6G-G17K](../identity/phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md)
implements and accepts G17J's exact first provider-neutral OIDC runtime. It adds
the explicit `cryptography>=50.0.1,<51` dependency, direct-module transaction
HMAC/PKCE sealing primitives, and an uncomposed authorization-initiation service
that creates AuthDB-1 attempts through the existing gateway and unit of work.
The K2 transaction-Cookie value and authorization request remain private intents;
no FastAPI route or header serializes them. G17K adds no migration, provider
network, discovery, JWKS, JWT validation, token exchange, callback, AuthDB-2
handoff, Auth0 configuration, React UX, or application PostgreSQL composition.
The package root remains exactly 28 names with five executable equality owners,
the database remains at `g16v0011`, and the shipped application remains the
filesystem-backed 30-operation/30-capability runtime.

## Phase 6G-G17L OIDC protocol-adapter planning relationship

[Phase 6G-G17L](../identity/phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md)
closes G17K as Pass and is the docs-only exact-contract authority for the one
provider-neutral OIDC Runtime-2 family delivered through two future slices. It
reserves G17M for strict HTTP/JSON, discovery, JWKS/cache, and authorization
adaptation, and G17N for PyJWT, confidential token exchange, JWK/JWS/signature
and ID-token claim validation. It freezes exact Cookie isolation, origin/SSRF,
cache/concurrency, strict-parser, audience, 255-ASCII `sub`, N2 nonce binding,
E2 raw-email staging, and Auth0 extension-seam boundaries. Neither reservation
is approved or implemented. G17L changes no dependency, Python, database,
configuration, API, frontend, WebExtension, or current 30/30 application
behavior.

## Phase 6G-G17M OIDC protocol-metadata runtime relationship

[Phase 6G-G17M](../identity/phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md)
later implements and accepts G17L's exact Runtime-2A slice: strict bounded JSON,
one Cookie-isolated HTTPX client, exact-origin discovery, discovery/JWKS caches,
bounded local RSA key projection, typed authorization adaptation, and a provider-
neutral façade. The five new runtime modules remain direct-import-only; the
authentication package root stays at 28 exports with five equality owners.
Runtime 2A is uncomposed, not user-facing, and network-capable only when a future
caller explicitly composes it; acceptance used MockTransport and made zero live
provider requests. G17M adds no dependency, migration, configuration, API,
Cookie/header transport, frontend, WebExtension, token exchange, JWT validation,
Auth0, or current filesystem-backed 30/30 application change. G17N remains
planned by G17L but unimplemented and requires separate approval.

## Phase 6G-G17N OIDC token-validation runtime relationship

[Phase 6G-G17N](../identity/phase_6g_g17n_oidc_token_validation_runtime_foundation.md)
later implements and accepts G17L's exact Runtime-2B slice. It adds only the
bounded PyJWT dependency, confidential `client_secret_basic` authorization-code
exchange, strict compact-JWS preprocessing, validated local RSA-key construction,
fixed-RS256 verification, exact parser-differential closure, standard and frozen
extension-claim validation, and a provider-neutral policy seam. Runtime 2B reuses
G17M's single HTTP client and captured discovery/JWKS metadata, remains direct-
module-only, uncomposed, and not user-facing, and is accepted with MockTransport
and ephemeral local RSA keys with zero live provider calls. It adds no provider
configuration, route, Cookie/header transport, callback consume, nonce-digest
binding, AuthDB handoff, migration, Auth0 provisioning, frontend, WebExtension,
or current filesystem-backed 30-operation/30-capability application change.

## Phase 6G-G17N.1 OIDC Runtime-2B correction closure

[Phase 6G-G17N.1](../identity/phase_6g_g17n_1_oidc_runtime_2b_rsa_signature_wire_and_repository_authority_identity.md)
is independently closed by G17O as **Pass**, with no further correction,
hardening, or hidden blocking contradiction. Its six-path material changes only
the two production signature-wire limits to 1,366 encoded characters and 1,024
decoded bytes, preserves 8,192-bit JWK admission and the 32,768-byte compact
cap, and corrects the G17M prose identity. The resulting Runtime 2B remains
uncomposed and not user-facing. G17O did not rerun or relabel G17N.1 execution
evidence.

## Phase 6G-G17O OIDC callback contract relationship

[Phase 6G-G17O](../identity/phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md)
is the closed docs-only/planning-only exact-contract authority for
provider-neutral Runtime 3. It selects Candidate A: one future
`OidcCallbackOrchestrationService.complete_callback` over a two-record
discriminated callback family, with T1 clear-on-every-terminal-path semantics,
exact unavailable-consume commit, commit-and-close before any provider call,
one PKCE unseal and at most one Runtime-2 exchange, F1 configuration mapping,
same-K2 nonce binding, private two-record handoff, and one best-effort
second-UoW terminal-failure contract. Runtime 3 remains unimplemented,
unapproved for runtime, uncomposed, and not user-facing. G17P is reserved only;
Runtime 4, Auth0, BFF, routes/Cookies, and the current filesystem-backed 30/30
application remain unchanged.

## Phase 6G-G17P OIDC callback runtime relationship

[Phase 6G-G17P](../identity/phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md)
independently closes G17O as Pass and implements its exact Candidate A Runtime-3
service. G17P is implemented and accepted, but remains uncomposed and not
user-facing. Its Python boundary is exactly three new owners: the direct callback
module, its unit owner, and its independent PostgreSQL integration owner. It
changes no package-root export, existing Python, storage, migration, API,
FastAPI composition, dependency, frontend, or WebExtension path. The product
remains filesystem-backed at exact 30/30; Runtime 4, Auth0, BFF routes/Cookies,
account/session orchestration, and hosted composition remain future and are not
approved by G17P.

## Phase 6G-G17Q OIDC Runtime-4 contract relationship

[Phase 6G-G17Q](../identity/phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
independently closes G17P as **Pass** and is the Closed docs-only/planning-only
exact-contract authority for provider-neutral Runtime 4. At G17Q closure it
selected Outcome B:
future G17R owns the direct `idna>=3.19,<3.20`, Unicode 17.0.0,
UTS-46-nontransitional/STD3 verified-email normalizer and dedicated
auth-mutation HMAC/canonicalization primitives; future G17S owns pre-auth
routing, one AuthDB-2 mutation, session issuance, and private application-session
credential handoff. At that decision point G17R and G17S were reserved only,
not approved, implemented, or started. G17Q changed no runtime or database,
package-root export, API, Cookie, Auth0/BFF, or current filesystem-backed 30/30
application composition.

## Phase 6G-G17R OIDC Runtime-4A security-primitives relationship

[Phase 6G-G17R](../identity/phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
independently closes G17Q as **Pass** and implements the provider-neutral
Runtime-4A prerequisite. Its exact dependency/Python owners are
`backend/pyproject.toml`, `identity_normalization.py`,
`auth_mutation_security.py`, and their two new unit owners. The manifest now
directly owns `idna>=3.19,<3.20`; the two new direct modules own the versioned
verified-email normalizer and dedicated auth-mutation HMAC keyring, advisory
lock derivation, and activation-v1/sign-in-v2 replay derivation.

G17R is implemented and accepted, but remains uncomposed and not user-facing.
It changes no existing Python, storage, migration, API, package-root export,
configuration, frontend, or WebExtension path. G17S later consumes these
primitives without changing them. The application remains filesystem-backed at
30/30 with no Auth0, BFF, route, or Cookie composition.

## Phase 6G-G17S OIDC Runtime-4B handoff relationship

[Phase 6G-G17S](../identity/phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
independently closes G17R as **Pass** and implements and accepts the synchronous,
provider-neutral Runtime-4B application service. Its exact Python owners are the
new direct module `authentication/oidc_handoff.py`, its unit owner, and its
independent PostgreSQL integration owner. One read-only pre-auth UoW closes
before one selected AuthDB-2 mutation UoW; the service issues one opaque session
token and publishes its private credential intent only after successful commit
and close.

Runtime 4 is now implemented through G17R Runtime-4A and G17S Runtime-4B, but
remains uncomposed and not user-facing. G17S changes no existing Python,
storage, migration, dependency, configuration, API, frontend, or WebExtension
path. Auth0/provider composition, FastAPI BFF routes, Cookie serialization,
CSRF bootstrap, and browser account UX remain future and unapproved.

<!-- End of retained source segment. -->
