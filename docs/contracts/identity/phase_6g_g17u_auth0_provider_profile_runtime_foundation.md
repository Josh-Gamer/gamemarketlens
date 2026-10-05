# Phase 6G-G17U — Auth0 Provider Profile, Authorization Decoration, and Signed Attestation Claim-Policy Foundation

## 1. Status and starting authority

G17U implements a backend-only, pure offline foundation. It is **implemented**,
**offline-tested**, **uncomposed**, and **not user-facing**. It supplies no usable
browser login or hosted authentication. Final regression and delivery evidence
are recorded below only after execution; independent post-delivery closure is
still required.

Starting B is `d2dfc362d753cebb40952f7237341d27892c194a`, title
`docs: record G17T identity correction push status`, tree
`2a1f45ea06de0f90ebf9ab0c3a482cab5e49b4b2`, sole parent
`ae595ae138ca30a8f633ed4375808d5ff85522b3`.
Fresh native fetch, FETCH_HEAD, local main, origin/main, direct remote main and
GitHub commit metadata independently agreed at B with ahead/behind 0/0. All
registered worktrees were enumerated and clean, without observed operation,
lock, branch or task-path conflicts. The local/remote G17U branch, related PR,
and four new paths were absent. The seven supplied blob guards matched B.
Current pinned native content, rather than cached Project Sources, governed
implementation.

The user supplied an independent review closing G17T's historical Git-object
identity correction at B for the reviewed documentation/identity issues. That
review is reported predecessor-closure evidence, distinct from this task's
native/connector identity checks and new offline execution. The earlier Valid
Fail remains history; it is not retroactively erased. Accepted Runtime 1–4 are
not reopened. The governing contract remains
[G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md),
especially Sections 7–12, 15 and 22–28. Its complete original bytes remain the
prefix of the later implementation append.

## 2. Exact ownership

Material contains exactly nine paths: four added files and five modified
Markdown files, with zero existing Python modifications, deletions or renames.

| Path | Ownership |
| --- | --- |
| `backend/src/game_market_intel/authentication/auth0_profile.py` | new pure production module |
| `backend/tests/unit/test_auth0_profile.py` | new unit owner |
| `backend/tests/integration/test_auth0_protocol_profile.py` | new real-adapter MockTransport owner |
| `docs/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md` | new implementation authority |
| `AGENTS.md` | compact implementation relationship only |
| `README.md` | offline-foundation product boundary |
| `backend/README.md` | exact direct-module ownership |
| `docs/architecture.md` | uncomposed profile relationship |
| `docs/phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md` | append-only later relationship |

Only after material push/readback may `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` receive compact status. The delivery
aggregate is exactly eleven unique paths. No shared helper, fixture, conftest,
snapshot, verification tool, configuration or dependency file is added.

The module-local `__all__` tuple is exactly:

```python
__all__ = (
    "Auth0ProviderProfileConfiguration",
    "adapt_auth0_authorization_request",
    "build_auth0_provider_claim_policy",
)
```

The authentication package root retains its 28 ordered exports and five existing
complete equality owners. The new unit owner checks only the new symbols'
absence from that root, without adding a sixth complete equality owner.

## 3. P1 profile and privacy

`Auth0ProviderProfileConfiguration` is a frozen, slotted, repr-disabled dataclass
with exactly four fields in order: `client_identity`, `connection_id`,
`connection_name`, `attestation_claim_name`. Its repr is exactly
`<Auth0ProviderProfileConfiguration redacted>`. It has no secret field, instance
`__dict__`, repository-owned serializer or public transport. Ordinary Python
reflection is not represented as a security isolation boundary.

All inputs require exact built-in strings. Client identity is 1–255 UTF-8 bytes,
without surrounding whitespace or C0/C1/DEL. Connection ID is 1–128 visible ASCII
characters, without a guessed prefix. Connection name is the GMI 1–35 ASCII
alphanumeric/hyphen subset with alphanumeric ends and fullmatch semantics,
including rejection of a trailing newline. This is a project restriction, not
a universal Auth0 API length claim.

The claim name is a strict 1–2048-byte HTTPS URI with canonical ASCII DNS host
and exact `/claims/auth0-session-attestation` path. Existing public origin-policy
construction supplies DNS-label/IP/local-host checks; the profile adds exact
namespace spelling, default-port-only, no query/fragment/bare delimiter and
Auth0/Webtask DNS-label-boundary exclusions. No trimming, case repair, Unicode
host conversion, DNS, ownership query or network is performed. The namespace
blacklist does not apply to authorization endpoints. Actual namespace ownership,
issuer-family/environment parity and deployment literals require later sanitized
readback.

Direct invalid construction and invalid profile-to-policy construction raise
one value-free `ValueError`: `invalid Auth0 provider profile configuration`.
Parser/ordinary exceptions are suppressed from displayed chaining; interruption
and other `BaseException` control flow propagate. No input is logged.

## 4. A1 exact authorization decoration

`adapt_auth0_authorization_request` retains its keyword-only `profile`,
`generic_result`, `initiation_intent` signature and existing result type. It
performs no generic adaptation internally. Trusted composition must first call
`OidcProviderProtocolAdapter.adapt_authorization(metadata=...,
initiation_intent=...)` and pass that direct result with the same intent.

The decorator revalidates the exact profile and all ten intent fields through
existing public construction, plus exact generic result/outcome/redirect types.
For AVAILABLE, its exact tuple contains exactly eight exact two-string tuples
in this order: response_type, client_id, redirect_uri, scope, state, nonce,
code_challenge, code_challenge_method. Every value equals the same initiation
intent. Scope is the exact tuple `("openid", "email")`, emitted as exact wire
`openid email`; response type is `code`, challenge method `S256`, and profile
client equals intent client. Same-client cross-attempt state, nonce, challenge
and redirect mixes fail closed. Eight-value parity does not independently prove
metadata/issuer provenance; trusted composition still owns that responsibility.

The endpoint passes existing redirect validation plus query-free HTTPS lexical
narrowing, including bare delimiter, userinfo, control, whitespace, backslash,
malformed percent escape and illegal URI representation rejection. It is never
repaired. Extra, missing, duplicate, reordered or predecorated parameters reject.
The original sign-in prepends only `connection=profile.connection_name`. Sign-up
prepends `connection`, `screen_hint=signup`, `prompt=login`, then the same eight
values. October5 [item29](../../project/auth0-login-languages.md) adds one finite
website `ui_locales` parameter after `connection` for both intents. This narrowly
supersedes only the prefix list; exact generic eight-value validation remains.
No caller-controlled extra query map, audience, resource, organization,
invitation, hint, prompt or refresh scope is introduced.

Success constructs a new AVAILABLE result and redirect, preserving all inputs.
The existing redirect constructor owns complete encoded ASCII URL validation
and its 4096-character bound after decoration; no truncation or replacement is
allowed. There is no `.url` field or new URL serializer.

| Class | Behavior |
| --- | --- |
| A: invalid profile construction | fixed value-free ValueError |
| B: invalid profile for policy | construction/readiness blocked before Runtime 2 |
| C: malformed/cross-input/endpoint/encoding/overflow decoration | CONFIGURATION_UNAVAILABLE and None |
| D: valid generic unavailable | equal unavailable and None, after necessary input validation; no identity promise |
| E: valid available | new AVAILABLE with exact A1 redirect |

## 5. C1 signed-attestation policy

`build_auth0_provider_claim_policy` revalidates the profile and returns the exact
existing `OidcProviderClaimPolicy`. Its synchronous closure captures validated
immutable claim-name and connection-ID values. The existing generic boundary
requires a complete deeply frozen payload using MappingProxyType and frozen
nested values; a raw mutable dict remains a policy-boundary error.

Only the named C1 child must have exactly four keys: exact int `v=1` (rejecting
True and 1.0), exact string configured `connection_id`, exact string
`connection_strategy="auth0"`, and exact bool `password_method_present=True`.
Missing, extra, malformed or wrong child data returns False. The full token may
contain other lawful claims. Standard signature, issuer, aud/azp, time, nonce,
email, email_verified and hash validation remain solely Runtime-2 owned;
transaction nonce binding remains Runtime-3 owned.

False maps to TOKEN_VALIDATION_FAILED; an ordinary validator exception or
non-exact-bool return retains generic CONFIGURATION_UNAVAILABLE. Invalid
profile/policy construction blocks composition before Runtime 2. Unfrozen input
is a generic policy-boundary error, not an ordinary C1 False. The password-method
flag means provider session methods include pwd; it proves neither a fresh
password entry, MFA nor operator step-up. No Action or event predicate is
implemented here.

## 6. Offline acceptance and execution

The unit owner covers exact exports/record shape, lexical/type/UTF-8/ASCII
boundaries, tampered or missing fields, both A1 orders, all eight parity pairs,
forbidden extras, same-client mixing, scope, endpoint/4096 boundaries,
immutability, A–E, deeply frozen C1 negatives, failure taxonomy and privacy.
Behavioral sentinels check zero hidden environment, file, clock, entropy,
network and Engine-construction calls; AST checks supplement that proof.

The integration owner uses the unchanged actual adapter, discovery/JWKS cache,
HTTP/strict JSON and fixed-RS256 validation with MockTransport, ephemeral
synthetic RSA keys and fixed clocks. Each independent attempt follows discovery
preflight → generic adaptation → decoration → one code exchange → actual
signature/standard-claim validation → C1 outcome. It asserts Basic auth and the
exact four-field form with no client secret in the body, both intent orders,
C1 failures, standard security failures, policy False/exception/non-bool,
provider rejection/outage, and bounded unknown-kid refresh without a second
POST. It asserts actual method/path/count ledgers, response/adapter/cache/HTTP
closure and unchanged four-field safe claims projection. No UserInfo or refresh
flow occurs; the existing parser's optional refresh-token field is tested as
unused and unretained. Standalone adapter global code replay prevention is not
claimed; Runtime 3 retains attempt/consume ownership.

Final execution on 2026-09-06 used the exact worktree-local interpreter and
editable installation. After the final backend README edit, the unchanged
tracked Windows Setup body completed successfully with exit 0. Its schema-2
marker, normalized Windows root hash and all six manifest/README hashes matched
the final workspace. This is task-authorized manual environment hydration, not
proof of an automatic client lifecycle/UI Setup dispatch. Node hydration was
part of that unchanged body, not frontend acceptance.

Actual Python is 3.13.11; Unicode data is 15.1.0, idna is 3.19 and its IDNA data
is 17.0.0. The unchanged constraint remains `idna>=3.19,<3.20`. Actual selected
dependencies are SQLAlchemy 2.0.52, Alembic 1.19.2, cryptography 50.0.1, FastAPI
0.141.1, httpx 0.28.1, OpenAI 2.54.0, psycopg 3.3.5, PyJWT 2.13.0, Pydantic
2.13.5, pydantic-settings 2.15.0, Starlette 1.6.0 and AnyIO 4.15.1. Tools are
Ruff 0.16.6, mypy 1.20.2 and pytest 8.4.2. No package declaration or lockfile
was upgraded or changed, and no authentication dependency was added.

| Required gate | Actual result |
| --- | --- |
| `pip check` | Pass; no broken requirements |
| `ruff format --check .` / `ruff check .` | Pass; 321 files formatted; all checks passed |
| `mypy src tests` | Pass; 300 source files; external task-owned cache only |
| Two new owners | 366 passed, no warnings, 1.54 seconds: 297 unit and 69 integration |
| Existing OIDC/PostgreSQL/session/normalizer preservation owners | 1,895 passed, 19 warnings, 9.66 seconds; 41 unit owners |
| Independent fresh clean full pytest | 4,852 passed, 20 warnings, 188.49 seconds |
| Independent fresh exact-seven-variable hostile full pytest | 4,852 passed, 19 warnings, 178.57 seconds |
| Clean canonical offline CLI | Pass; seven paths, eight outputs, zero provider calls; guard active |
| Hostile canonical offline CLI | Pass; seven paths, eight outputs, zero provider calls; guard active |
| Current API/health and no-connect preservation | Pass; 30/30; existing unreachable-database owner reports zero Engine constructions and zero connections; an additional absent-database startup probe independently reports the same under outbound guards |
| Static preservation | Pass; eleven linear migration revisions; unchanged root exports/equality owners; exact scope, UTF-8/no BOM/LF/final newline, Markdown structure/local links, append-only prefixes and diff checks |

The hostile environments use exactly the existing offline-isolation owner's
seven synthetic provider overrides in dedicated child processes. Existing
collection-early provider removal, DNS/socket and real OpenAI-construction
guards remained active. No real provider values or actual `.env` were read.
Canonical CLI output roots were external, task-owned, empty and GUID-scoped;
each set of eight artifacts passed the canonical content/privacy validator and
independent UTF-8/no-BOM/LF/final-newline inspection. Temporary evidence and
outputs are task-owned and subject to exact-path cleanup after status readback.

Each execution of the new integration owner includes 68 independent parameterized
attempts with asserted actual request ledgers: 68 discovery GETs, 68 token POSTs
and 62 JWKS GETs, 198 MockTransport requests total. Each attempt has one token
POST, including both unknown-kid outcomes; each unknown-kid case has exactly two
JWKS GETs. The remaining integration test blocks invalid profile construction
before protocol construction. UserInfo, refresh exchange and live provider
request counts are zero. These are synthetic protocol results, not tenant or
Action acceptance.

Warnings were preserved, not suppressed. Both full runs and preservation emitted
one Starlette TestClient deprecated AnyIO BlockingPortal-alias warning and 18
Alembic legacy `prepend_sys_path` splitting warnings from eight unchanged
migration test owners. Clean full pytest additionally emitted one Pydantic
UnsupportedFieldAttributeWarning for the generated `target_market` alias while
unchanged `test_concurrent_identical_capture_creates_once_then_replays` ran.
The existing FastAPI form/schema path owns that field; no profile code is in
that path. The same hostile full run did not emit it. Its occurrence is recorded
without claiming a deterministic cause or a fix. All assertions passed; no
worker, timeout, warning or test configuration changed. Setup also emitted two
`whatwg-encoding@3.1.1` deprecation messages from the unchanged Node lockfiles.

Earlier attempts are not final Pass evidence. Initial new-owner execution had
one failing export-inspection assertion because it included the future-import
`annotations` metadata; the new owner was corrected to inspect public classes
and functions plus the exact `__all__` tuple, then all 366 passed. Initial Ruff
import/format findings and six mypy type errors were corrected only in the three
new Python paths before the complete final gates. An initial Setup wrapper failed
before launch because executable discovery returned multiple paths. A second
Setup child exited 1 without retained stdout; concurrent approved documentation
writes also invalidated that attempt's unchanged-workspace proof. Its exact
internal failure cause is not established. The final unchanged Setup run froze
the files, captured output, exited 0 and published a valid marker. Two ad hoc
static-checker mistakes were also corrected outside the repository: treating a
fenced regex as a Markdown link, and using slash normalization instead of the
tracked Windows backslash root-hash rule. Neither indicated a repository defect.
No existing assertion was removed, weakened, skipped or retried to gain a Pass.

## 7. Preservation and omitted gates

No existing provider-neutral Python, root export, dependency declaration,
lockfile, Environment definition, setting, API or migration is changed. The
filesystem-backed application remains exactly 30 operations/30 health
capabilities, with no application PostgreSQL or authentication composition.
PostgreSQL retains root `g16b0001`, head `g16v0011`, eleven linear revisions,
six business tables, 69 columns, 31 indexes, 25 policies, 13 production functions,
27 ACL groups, eleven auth-runtime EXECUTE signatures, eight capability roles,
five login classes and four Engine/Session families. Only existing offline and
static owners establish preservation here; no real database acceptance is rerun.

The native annotated v0.9 tag object and peeled target were checked separately
from GitHub Release and latest GET. Tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1` and peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005` remain fixed. Both platform GETs
identified Release 370723421, `v0.9 — Provider-Neutral Game Research`, published,
non-prerelease, latest, with zero custom assets. No tag/Release mutation occurs.

The following are **OMITTED — NOT PASSED**: real PostgreSQL/Docker; live Auth0
discovery/JWKS/authorize/token/UserInfo/logout; tenant/Action/IaC/email/OTP/reset;
provider-only live harness/development/staging 6a; BFF/Cookie/CSRF/browser/React
account and 6b; frontend/WebExtension/browser/native-download acceptance;
hosted deployment/backup/PITR/restore; selected-source live acceptance; Gate 2.

## 8. Roadmap continuity and delivery boundary

G15's Bounded Hosted Research Workspace v1.0 / Model H remains the target.
The authentication sequence remains G17T reconciled closure → G17U offline
profile → separately approved tenant/Action/IaC/email → sanitized readback and
pre-BFF provider-only development/staging 6a → zero-user production
region/plan/domain/issuer readiness → separate BFF exact-contract freeze → BFF
initiation/callback/Cookie/session/CSRF transports → React account/session/
recovery UX → post-BFF full browser/Cookie/CSRF 6b. The harness is separately
approved; 6b does not become a prerequisite for its own BFF implementation.

The other visible workstreams remain separately gated:

- AuthDB-4 provider events/reconciliation, operator enrollment/MFA/fresh step-up/
  recovery, registration breaker, lifecycle, audit and quotas.
- Owner-bound Report History and Project Records PostgreSQL repositories/UoW/RLS,
  canonical Markdown/JSON BYTEA, exact hashes/bytes, per-user latest five,
  immutable lineage, v1 readability and v2 new records.
- Explicit-owner filesystem inventory/plan/stage/verify/activate/cutover,
  copy/backup-before-cutover, quarantine/idempotency, read-only legacy roots,
  rollback and no unlimited dual-write.
- Owner-safe export, 30-day deletion grace/restricted cancellation, revocation,
  idempotent cross-AuthDB/report/project/artifact/Auth0 deletion and backup
  retention disclosure.
- OpenCritic → IsThereAnyDeal → Gamalytic, each with independent method/legal/
  commercial/attribution/retention/cost/offline/live gates. Minimum needs one
  complete new dimension, preferred three; zero needs explicit rebaseline.
- Hosting/region/budget, managed PostgreSQL/TLS/roles/pools, secrets/domain/egress,
  quotas/abuse/observability, encrypted backup/PITR, isolated restore/artifact
  parity, RPO/RTO/retention and incident drills.
- G12.1–G12.5, Custom Preview-before-Run/decision continuity, seven report-family
  boundaries, Vite advisory disposition, native downloads and compatibility.

Gate 1 remains G14.2 Closed / Overall Mixed-Narrow accepted with retained
limitations. Gate 2 is mandatory and not started: at least three non-developer
participants and four games total; developer/Codex/ChatGPT proxies do not count.
Gates 3–6 remain unstarted/unclosed. Visibility and any Release-qualified
contract require separate decisions. Minimum/preferred/post-v1.0 scope and
English UI/report prose, en/zh-Hans identity/profile metadata and English plus
Simplified Chinese Steam-review boundaries remain unchanged; review language
is not geography, nationality or market representation. G17T Section 26 retains
all inherited planning ranges; no WBS re-estimate, automatic countdown decrement,
AuthDB-4 double count, calendar estimate or v1.0 tag/date is introduced.

Delivery is exactly B → M (`feat: add Auth0 provider profile`, nine material
paths) → main-only push and complete native/direct/GitHub readback → S
(`docs: record Phase 6G-G17U push status`, two status paths) → second main-only
push and final readback. M's sole parent is B; S's sole parent is M. The local
branch `codex/phase-6g-g17u-auth0-provider-profile` remains at M and is not pushed
or deleted. No PR, remote feature branch, merge commit, amend, third correction,
tag, Release, asset, version or visibility action is included. Compact status
records actual M identity and first-push facts, never its own future identity
or a predicted second-push success. Delivery does not independently close G17U
or authorize a successor implementation prompt or phase.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Later relationship — bounded independent closure and G17V planning

The user-supplied independent web review concluded: **Pass — bounded offline G17U
foundation accepted; temporary cleanup remains pending and user-owned.** It found
no blocking source/contract correction requiring G17U or Runtime 1–4 changes.
[G17V](../../phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md)
independently rechecks native/GitHub objects and records that bounded closure;
the original implementation, tests, warnings, scope and delivery remain historical
execution evidence, not G17V runtime passes. Earlier pending-closure wording is
dated by this later relationship, without rewriting its original record.

G17U temporary cleanup was pending at handoff and assigned to the user;
completion has not been independently verified. G17V neither inspects nor deletes
the two previously reported external directories. Its next candidate is the
separately approved future Offline Post-Login Action Artifact and Contract Tests,
without a final implementation phase number. No Action, tenant, IaC, email,
harness, BFF or live acceptance is implemented or started by G17V planning.
