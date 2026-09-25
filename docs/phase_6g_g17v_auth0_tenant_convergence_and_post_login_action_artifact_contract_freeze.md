# Phase 6G-G17V — Auth0 Tenant Convergence and Post-Login Action Artifact Contract Freeze

## 1. Classification, decision and authority

G17V is **Docs-only**, **Planning-only**, a bounded provider-artifact contract
freeze and tenant-convergence decomposition. It implements no runtime, mutates
no provider resource and performs no live acceptance. It is not Release-qualified.
Its original next candidate, **Offline Post-Login Action Artifact and Contract
Tests**, subsequently shipped as G17W. Original delivery/waiver facts below
remain historical.
[G17AH](phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
now governs restricted provisioning, actual deployment acceptance and W8/BFF
dependencies. The original proof README and historical later relationships keep
their program/evidence meaning; their W8-first chains do not override revised
Sections 5/12. G15 tiers and safety invariants remain; inherited estimates are
historical/not recalculated. This grants no future runtime or resource action.

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the product authority for **Bounded Hosted Research Workspace v1.0** under
**Model H — Privately Hosted Individual-Account v1.0**.
[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
remains the governing provider/composition authority, including original Sections
1–28 and all corrections. P1/A1/C1/T1/I1/S1/L1/M5/D2 are unchanged.
[G17U](contracts/identity/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md) remains the
accepted offline profile implementation authority. Runtime 1–4 remain accepted
within existing bounds. G17V neither reselects Auth0 nor corrects G17T or G17U
production behavior. Later relationships date earlier pending language; they do
not rewrite historical review or execution records.

Only four material Markdown paths are authorized: this new authority and compact
appends to AGENTS, G17T and G17U. Only after material first-push/readback may
PROJECT_HANDOFF and milestone_history receive the two-file status correction.
The aggregate is exactly six unique paths. No other document, source, test,
package, configuration, migration or generated artifact is written by G17V.

## 2. Starting objects and bounded G17U closure

Native Git and GitHub read-only object checks independently confirmed:

| Object | SHA | Tree | Sole parent | Title |
| --- | --- | --- | --- | --- |
| Starting B / G17U status | `c25ad6066c5324b37add63935cef71e07c0a0ddd` | `127e9ee5c28dbaaf69d74e5e7dd0b370711353f5` | `9d9242a0285e0413d51e162f6a51f691b7ef2134` | `docs: record Phase 6G-G17U push status` |
| G17U material | `9d9242a0285e0413d51e162f6a51f691b7ef2134` | `dda777d05d63a3d19f38120b547651fc871d9867` | `d2dfc362d753cebb40952f7237341d27892c194a` | `feat: add Auth0 provider profile` |

Actual native objects confirm G17U material: nine paths, four added/five modified,
1,933 additions/13 deletions; status: two paths, 126 additions/one deletion.
The complete predecessor two-commit range from `d2dfc362d753cebb40952f7237341d27892c194a`
to B is linear, eleven unique paths, 2,059 additions/14 deletions. Native fetched,
FETCH_HEAD, local main, origin/main, direct remote main and GitHub agreed at B,
with main/origin/main ahead/behind 0/0. Registered worktrees were clean and no
branch, worktree or in-progress-operation conflict was found at preflight.

The user-supplied independent web review conclusion is preserved exactly:

> Pass — bounded offline G17U foundation accepted; temporary cleanup remains pending and user-owned.

That independent source/contract review covered delivery, the production module,
both test owners, relevant generic seams and implementation authority. It found
no blocking correction requiring G17U or Runtime 1–4 production changes. This
supplied review is the basis for bounded closure; G17V's own Git-object checks
are separate evidence, not a claim to have rerun that review's test execution.

G17U temporary cleanup was pending at handoff and assigned to the user;
completion has not been independently verified.

The two previously reported repository-external directories are not inspected,
traversed, read or deleted in G17V. Their private paths are not repository
metadata. The user-owned cleanup exception does not waive any new safety,
authority, scope or delivery stop condition and is not the sole blocker for
this documentation slice.

| Evidence class | Accepted meaning and limit |
| --- | --- |
| G17V native/GitHub object read-back | Commit identities, ancestry, trees, scope and pushed authority; no runtime execution |
| Supplied independent G17U web review | Bounded offline source/contract closure; cleanup remains pending |
| Historical repository-recorded / Codex-reported G17U execution | 297 unit + 69 integration = 366 new tests; clean and hostile full pytest each 4,852, with 20/19 warnings; 68 mock attempts/198 mock requests; each canonical CLI environment seven paths/eight outputs/zero provider calls |
| G17V runtime/provider/browser acceptance | **OMITTED — NOT PASSED**; no historical number is a G17V runtime pass |

## 3. Preserved implementation boundary

The runnable product remains the local Python modular monolith with FastAPI and
React, filesystem-backed Report History and Project Records, browser-local
Manual Intake drafts and optional loopback unpacked Chrome/Edge extension.
There are exactly 30 FastAPI method/path operations and 30 health capabilities.
The PostgreSQL foundation remains uncomposed at `g16v0011`: eleven revisions,
six business tables, 69 columns, 31 indexes, 25 policies, thirteen production
functions, 27 ACL groups, eleven auth EXECUTE grants, eight capability roles,
five login classes and four Engine/Session families. The authentication root
retains 28 ordered exports and five equality owners. No count changes here.
Accepted AuthDB-1/2/3, SessionSvc, Runtime 1–4 and G17U foundations remain
uncomposed and do not provide user-facing authentication.

P1's frozen, redacted profile has exactly `client_identity`, `connection_id`,
`connection_name`, `attestation_claim_name`, in that order. A1 retains the same
validated ten-field intent and exact eight standard authorization pairs with
scope tuple `("openid", "email")` and wire `openid email`, with its fixed flow
decoration contract. C1 retains the signed, deeply frozen four-key child, strict
scalar types and existing failure taxonomy. Generic OIDC records, RS256
validation, Basic code exchange, one token POST, bounded unknown-kid handling,
SessionSvc and mutation-epoch/normalizer contracts are unchanged. No UserInfo,
refresh flow, custom/default audience or authentication-root export is added.

Fixed v0.9 remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled commit
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release 370723421,
`v0.9 — Provider-Neutral Game Research`, published, non-prerelease, latest,
zero custom assets. These identities were read back, not modified.

## 4. Official evidence ledger

All sources below were retrieved on **2026-09-06**. Public documentation and
schemas describe mechanisms, not any project tenant's settings, entitlement,
deployment or behavior. Mutable upstream pages are not package pins. No provider
console, account credentials or private configuration was accessed.

| Primary source | Exact conclusion used | Evidence limit |
| --- | --- | --- |
| [Auth0 Post-Login event](https://auth0.com/docs/actions/reference/post-login/post-login-event-object) | Client, connection, verified-email, optional authentication and organization surfaces | Actual event delivery and tenant configuration need approved live acceptance |
| [Auth0 generated Post-Login v3 types](https://raw.githubusercontent.com/auth0/auth0-actions/main/src/post-login/v3/index.d.ts) | Methods carry string names; `pwd` denotes database password first-factor evidence in the session; timestamps are strings | Public type surface, not a freshness guarantee; G17V consumes no timestamp |
| [Auth0 Post-Login API](https://auth0.com/docs/actions/reference/post-login/post-login-api-object) | `access.deny` denies continuation; `idToken.setCustomClaim` requests an ID-token claim; deny does not roll back prior side effects | No transactional claim rollback or project exception-handling guarantee |
| [Write an Action](https://auth0.com/docs/customize/actions/write-your-first-action) | CommonJS `exports.onExecutePostLogin` with an async function; deployment and trigger attachment are distinct work | Examples are not project configuration |
| [Node 22 migration](https://auth0.com/docs/troubleshoot/product-lifecycle/deprecations-and-migrations/migrate-nodejs-22) | Node 22 is GA for Actions; module-level code can be reused across invocations | No exact hosted Node patch guarantee |
| [Available triggers API](https://auth0.com/docs/api/management/v2/actions/get-triggers) | Future authorized read-back can verify actual trigger/runtime availability | No tenant request was made here |
| [Action limitations](https://auth0.com/docs/customize/actions/limitations) | Documented code and execution limits constrain deployment | Smaller artifact/method limits below are project selections |
| [Action versions](https://auth0.com/docs/customize/actions/manage-versions) | Draft, deployed version and flow attachment have distinct lifecycle identities | No project deployment exists by virtue of an offline hash |
| [Custom claims](https://auth0.com/docs/secure/tokens/json-web-tokens/create-custom-claims) | Namespaced claims use a controlled non-Auth0 HTTP(S) identifier | No proof of C1 under the selected client-audience/no-custom-audience flow |
| [Auth0 IaC Action schema](https://raw.githubusercontent.com/auth0/terraform-provider-auth0/main/docs/resources/action.md) | Code, runtime, trigger and deployment/version fields; `node22` with post-login `v3`; ordinary and write-only secrets differ in persistence | Public schema, not a selected engine/provider pin or coverage proof |
| [Auth0 ordered bindings schema](https://raw.githubusercontent.com/auth0/terraform-provider-auth0/main/docs/resources/trigger_actions.md) | Ordered bindings have collection ownership and conflict with alternative binding managers | Future IaC contract must choose one owner and exact version |
| [Node v22 test runner](https://nodejs.org/download/release/v22.12.0/docs/api/test.html) | Built-in `node:test` supports CommonJS and async tests without npm dependencies | API reference; 22.12.0 is not the project's approved patch pin |
| [Node v22 VM](https://nodejs.org/download/release/v22.12.0/docs/api/vm.html) | Contexts execute JavaScript with configurable globals/timeouts | VM is not a security boundary; host objects and subprocess rights matter |

Upstream generated v3 declaration blob observed through GitHub was
`bd3b5d710dc84f7ac2af74eee16c559ae5884917`. This records research identity only;
it is not a dependency, vendored file, project pin or hosted schema guarantee.
Actual trigger availability, deployed runtime, source-normalization behavior,
no-custom-audience token proof and entitlement/resource coverage remain unresolved
until their approved work packages. No secondary source fills those gaps.

## 5. Non-circular work packages and ownership

Owners below are accountable roles, not invented people, accounts or suppliers.
Each resource/runtime package requires separate approval and bounded scope.

| Package | Accountable owner | Hard dependency | Deliverable / boundary |
| --- | --- | --- | --- |
| W1 Offline Action artifact and contract tests | Backend tooling / security owner | Accepted G17U and separate W1 approval | Five new owners in Section 7; synthetic-only offline acceptance |
| W2 Exact IaC engine/provider and resource coverage | Infrastructure owner | Public research and separate contract approval | Exact pins, resource matrix, state/secret semantics; no apply implied |
| W3 Tenant/environment identity, region, plan and ownership | Product/account owner with operations | Explicit business decisions | Approved inventory, budget, legal owner and domain authority |
| W4 Tenant/application/connection/Action/email configuration | Authorized provider/infrastructure owner | W1 accepted; W2/W3 approved; exact change scope | Separately approved resources, deploying exact reviewed bytes |
| W5 Sanitized read-back, drift and deployment identity | Security acceptance / infrastructure owner | W4 and approved read-back scope | Source/hash/runtime/version/ordered-binding and configuration evidence |
| W6 Non-production acceptance harness | Authentication acceptance owner | Accepted foundations and separate harness contract/approval | Bounded harness, quotas, cleanup and redacted evidence |
| W7 Development / pre-BFF staging 6a live acceptance | Acceptance owner | W5/W6 and explicit live account/data/call scope | Real provider-only login, signup, OTP/reset and no-custom-audience C1 proof |
| W8 Zero-user production pre-account readiness | Operations / security owner | Approved production W3–W5 and applicable W7 lessons | Permanent issuer, entitlement, recovery and drift readiness before accounts |
| W9 BFF contract, then BFF runtime / React / staging 6b | Application / frontend / acceptance owners | D2 prerequisites and separate contracts/approvals | Routes/composition/session/browser acceptance in later bounded slices |

W1 needs no real tenant, client/connection ID, owned domain, Resend, credentials,
live OAuth, BFF or production user. Public W2 research and W3 domain/region/plan
preparation and operations planning can proceed alongside W1 when separately
scoped. They do not all have to be configured before offline implementation.
W6 design preparation need not await BFF; actual W7 requires configured resources
and approved harness/live scope. W8 never uses a real production user as a shortcut.
Under G17AH, accepted G17U/Action/Runtime/SessionSvc interfaces and synthetic
configuration permit separately approved offline BFF contract/implementation/
tests and React before tenant convergence or W8. W3 supplies actual inputs only
where needed; W4/W5 use the restricted profile and actual deployment safety
gates, without unused-provider Full L3. W6/W7 establish actual provider-only 6a
early; absent real tenant evidence is not integration Pass. W8 permanent
production region/plan/domain/issuer and zero-user readiness gates activation,
not writing BFF code. Actual 6b requires implemented BFF/React and accepted
target. Production admission still requires applicable W4–W8, 6a/6b, data
isolation/recovery and Release gates. No broad approval or calendar follows.

## 6. One configuration model

**Selected:** an offline Python renderer receives the existing validated
`Auth0ProviderProfileConfiguration`, revalidates its four fields through G17U's
public constructor, and embeds them deterministically into one self-contained
JavaScript artifact. Invocation reads that immutable embedded configuration.
The deployment owner deploys the reviewed artifact; Dashboard body edits are
drift, requiring reconciliation and a newly reviewed artifact when intentional.

The four values are controlled, non-secret deployment configuration. They define
expected client/connection identity and claim namespace; they are not credentials,
user input, email ownership proof or authentication authority. Trusted build and
deployment composition owns provenance. Matching event values alone does not
authenticate a JWT, and an offline artifact does not prove deployment. A separate
rendered artifact per environment is permitted; three independently maintained
logic copies are not. Runtime reads from environment, `event.secrets`, app/user
metadata, network or external configuration are forbidden. Expectations are never
derived from the incoming event and cannot fall back to another profile.

| Alternative | Disposition |
| --- | --- |
| Validated profile → deterministic embedded configuration | Selected; reuses exact P1 validation and makes deployment bytes reviewable |
| Action secrets for these non-secret values | Rejected; reintroduces prohibited invocation configuration access |
| Hand-maintained per-tenant logic | Rejected; duplicates behavior and permits divergence |
| Incoming event as expected identity | Rejected; removes independent comparison authority |
| General template engine, arbitrary replacement, unescaped strings or eval | Rejected; unnecessary surface and code injection risk |

No fifth profile field, generic OIDC record change, G17U source modification,
package-root export or application startup/API integration is allowed in W1.

## 7. Exact first-candidate path and interface contract

The following **five new files only** are the W1 runtime/test allowlist. They are
not created by G17V. Future delivery-authority/status Markdown changes must be
separately named in W1's implementation approval; this table does not silently
permit extra runtime paths.

| Exact future path | Ownership |
| --- | --- |
| `backend/tools/auth0_post_login_action.py` | Offline renderer; one public module function, no CLI/startup hook |
| `backend/tools/auth0_post_login_action.cjs` | Unique tracked Action logic body, using the renderer-declared configuration constant |
| `backend/tests/unit/test_auth0_action_renderer.py` | Profile reuse, renderer bytes/errors, source review assertions and synthetic fixtures |
| `backend/tests/unit/auth0_post_login_action.test.cjs` | Built-in Node behavior/source inspection and capture driver for the actual rendered artifact |
| `backend/tests/integration/test_auth0_action_claim_parity.py` | Synthetic cross-language capture → existing strict JSON/freeze → existing C1 policy; invokes the Node behavior owner |

Fixtures, spies, guards and capture helpers remain inside these test owners.
No shared framework, fixture directory, package/lockfile change, external npm
dependency or authentication SDK is required. Existing `backend/tools/__init__.py`,
G17U source/tests and all generic runtime files stay unchanged. Generated deployment
files and synthetic capture/output stay outside the repository in explicitly
task-owned output space. Real deployment outputs are separately authorized
controlled artifacts; synthetic files are never promoted.

The exact module function is
`render_auth0_post_login_action(*, profile: Auth0ProviderProfileConfiguration) -> bytes`.
Input must have exact class identity; dicts, subclasses, duck types, extra keyword
arguments and arbitrary maps are not accepted. The renderer reconstructs all four
fields through the existing public configuration constructor, including forged/
tampered exact-class instances. It does not import a private G17U validator or
duplicate profile rules. Extra keyword arguments fail Python argument binding
with TypeError before work; admitted-call validation, file/encoding and ordinary
rendering failures raise `ValueError("Auth0 Action rendering failed.") from None`,
with no input-bearing message, log or partial returned bytes. BaseException
cancellation/termination is not swallowed. Returned bytes are the only success
output; the renderer writes no file and returns no partial manifest. Packaging/
publication belongs to its separately approved caller after complete validation.

The only file input is the fixed sibling tracked `.cjs` body resolved from this
tooling module's location, never a caller template path. It contains exactly the
canonical entrypoint and no configuration placeholder substitutions. The body is
strict UTF-8, no BOM or CR, and ends in exactly one LF. Invalid source framing or
an artifact over 65,536 bytes fails before returning. The 64 KiB ceiling is a
project-selected conservative bound below Auth0's documented 100 kB code limit;
it is not a provider limit or proof of deployability.

The output filename is `gmi-auth0-post-login.cjs`, media type
`text/javascript; charset=utf-8`, UTF-8 without BOM, LF only and exactly one final
LF. It is generated and untracked. The template is tracked source, not by itself
a deployable file. The renderer has no new environment-variable configuration,
CLI, discovery, credential access or runtime Git lookup.

## 8. Exact byte framing, escaping, hashes and read-back

The rendered bytes are the following three fixed preamble lines, then the exact
tracked body bytes, without rewriting the body. The third line consists of the
literal prefix, the JSON object, and literal suffix below:

```text
// GMI Auth0 Action contract v1; runtime=node22; trigger=post-login/v3
"use strict";
const GMI_AUTH0_PROFILE = Object.freeze(<CANONICAL_PROFILE_JSON>);
```

`<CANONICAL_PROFILE_JSON>` is explanatory notation, never a template replacement
algorithm. The renderer joins fixed trusted byte fragments and a standard JSON
serializer result. The JSON object has exactly four keys in P1 order:
`client_identity`, `connection_id`, `connection_name`, `attestation_claim_name`.
Use Python `json.dumps` with `ensure_ascii=True`, `allow_nan=False`,
`separators=(",", ":")`, `sort_keys=False` on that fixed-order object, then strict
ASCII encoding. No values enter executable syntax through another mechanism.

G17U's existing bounds are authoritative: client identity permits valid Unicode,
internal spaces, quotes and backslashes within its UTF-8 limit; connection ID
permits its bounded visible ASCII; connection name retains its exact regex;
claim namespace retains its strict canonical DNS HTTPS/path restrictions,
including permitted explicit `:443` byte preservation. Lone surrogates and other
invalid configuration fail G17U validation. Quotes/backslashes are JSON escaped;
non-ASCII, U+2028/U+2029 and supplementary scalars use deterministic JSON escapes.
JavaScript recovers exact strings, without trimming, case folding, Unicode
normalization, URL rewriting or semantic-equality substitution. Escaped
configuration stays data even when it contains JavaScript-looking text.

Identical tracked body bytes, validated four-field values and this fixed runtime
contract produce identical final bytes. No timestamp, randomness, hostname,
machine path, newline conversion or Git lookup enters output. SHA-256 covers the
final deployment bytes. Template SHA-256 covers only exact tracked body bytes;
rendered SHA-256 covers preamble plus body; Auth0's deployed version ID is a
provider lifecycle identifier. None substitutes for either of the others.

A later approved deployment manifest/read-back owner must bind environment,
exact four-field profile, contract version, trigger ID/version, runtime identifier,
source commit and template hash, rendered filename/media/encoding/byte count/hash,
provider Action ID/deployed version ID and complete ordered trigger-binding
identity. Distinguish intended from observed state and attach observation time/
provenance without injecting those values into source. This is a future evidence
contract, not a new manifest file/schema or real inventory here.

For source read-back, parse the Management API response as JSON, take the exact
`code` string from the identified deployed version, reject invalid Unicode, and
encode that decoded string as strict UTF-8 without BOM. Compare byte count and
SHA-256, and actual bytes where available, to the reviewed artifact. Do not hash
JSON quotes/escape spelling or a draft's source. Do not normalize CRLF, whitespace,
trailing newline or escapes to obtain a pass. Provider normalization or mismatch
stops convergence; record intended/observed identity and seek a bounded contract
correction or a reviewed newly rendered version. No silent normalize-to-pass,
manual body fix or hash/version equivalence is accepted. Binding order and later
Actions able to overwrite/remove C1 must be reviewed; source equality alone does
not prove correct active flow behavior.

## 9. Canonical Action behavior and effects

The selected hosted target is runtime identifier `node22`, trigger ID `post-login`,
trigger version `v3`, and one CommonJS
`exports.onExecutePostLogin = async (event, api) => ...` entrypoint. No other export,
`onContinuePostLogin`, redirect/resume path or module dependency is permitted.
Module-level state contains only immutable configuration and pure definitions;
there is no mutable cross-invocation user state. Public documentation and schema
support this target. Actual tenant availability/version read-back is W5, not
inferred from a screenshot, example or installed local engine.

The Action does not sign a JWT. It requests one ID-token custom claim; Auth0 owns
issuance/signing and Runtime 2 owns token validation. `password_method_present`
means `pwd` occurred among completed provider-session methods; it proves neither
fresh password entry in this request nor MFA/operator step-up.

Validate necessary API shape before event predicates: non-null, non-array object
surfaces `api`, `api.access`, `api.idToken`, with callable `deny` and
`setCustomClaim`. Preserve method receivers. No access-token API or other mutation
API is accessed. For the event, record means non-null object and not array.
Required consumed properties must be own properties; no inherited fallback.
Scalar comparisons use exact types/equality without coercion or normalization.
Do not close the whole event schema: unrelated legitimate metadata is ignored
and never copied into C1.

| Consumed field / predicate | Required before any claim write |
| --- | --- |
| `event`, `client`, `connection`, `user`, `authentication` | Records with required consumed children |
| `event.client.client_id` | String exactly equal to embedded `client_identity` |
| `event.connection.id` | String exactly equal to embedded `connection_id` |
| `event.connection.name` | String exactly equal to embedded `connection_name` |
| `event.connection.strategy` | Exact string `auth0` |
| `event.user.email_verified` | Exact boolean true |
| `event.authentication.methods` | Array of 1–32 valid items, containing at least one exact `pwd` name |
| `event.organization` | Missing or JavaScript undefined only; every present non-undefined value denies |

Each method item is a non-null, non-array record with own `name`, an exact
nonempty JavaScript string. Every item is checked even after finding `pwd`;
holes, null, primitives, arrays, missing/empty/non-string names deny the event.
Unknown nonempty names and non-pwd methods may coexist with pwd; duplicates are
accepted without extra effect. `PWD`, whitespace variants, passkey, federated,
email or MFA alone do not satisfy pwd. Additional item fields are ignored.
Timestamp is neither read nor required by this project predicate: missing, old,
future or malformed timestamp does not alter the decision. This consumes less
than the published v3 item type rather than inventing a freshness gate. The
32-item limit is project-selected to bound iteration and permit full pre-write
inspection; a valid provider event exceeding it conservatively denies and needs
separate compatibility review, not silent truncation.

Organization absence is exactly missing/undefined. Null, false, empty string,
empty object, real object, array, number and every other defined value deny.
An inherited defined organization value also denies; it cannot masquerade as
absence. No organization request parameter, profile field or claim is added.
No Organization resource may be created just to manufacture a live negative
without separate approval.

Successful validation requests exactly one call to
`api.idToken.setCustomClaim(embedded attestation_claim_name, value)` where value
has exactly, in order:

```json
{
  "v": 1,
  "connection_id": "<exact embedded connection_id>",
  "connection_strategy": "auth0",
  "password_method_present": true
}
```

The placeholder is documentation only. `v` is JavaScript number 1 and serializes
as integer 1, not a boolean, float token or string. No extra keys, copied event
data or other claims are written. All event checks finish first; after this single
synchronous API call completes normally, return undefined from the async
entrypoint. No later predicate can change the decision.

| Outcome | Exact observable behavior |
| --- | --- |
| Expected predicate rejection | One `api.access.deny("GMI authentication unavailable.")`, zero claim calls, immediate return after normal deny completion |
| Malformed event | Same generic denial and zero claim calls; no malformed value in reason |
| Missing/illegal API shape | Reject entrypoint Promise with `Error("GMI Action API unavailable.")`; zero API method calls; cannot claim a deny was recorded |
| API property access or method call throws | Reject with `Error("GMI Action API failed.")`, without original message/cause; no retry or successful return |
| Ordinary internal evaluation failure | Reject with `Error("GMI Action execution failed.")`, without original message/cause; no claim write or false predicate/success classification |
| Actual offline success | Exactly one completed claim call, zero denials, fulfilled Promise with undefined |

Internal failure includes event getter/proxy faults during pre-write inspection.
A throwing deny may have one attempted denial; a throwing claim API may have one
attempted claim and an unknown platform effect. Neither is a success or rollback
proof. Do not deny after an attempted claim, retry the API or swallow its error.
Platform methods use their documented synchronous call contract; spies model
normal return and synchronous throws. Entry-point Promise settlement does not
invent an asynchronous API guarantee. Replacement errors omit original message,
cause, stack and values; provider-generated diagnostics remain a later redacted
operational acceptance concern.

No network/fetch/HTTP, npm dependency, secret/environment read, metadata read for
configuration or write, role/permission assignment, linking/primary-user switch,
password/email mutation, Management API, access-token claim, refresh-token/session
mutation, cache/write, redirect/resume or raw event/identifier logging is allowed.
Inputs are not mutated. Denial is not transaction rollback; no other user-related
side effect is requested. Ordinary operator login gains no privileged action
authority, and the existing C1 policy is not broadened.

## 10. Future offline acceptance owners and commands

W1 tests actual rendered deployment-shaped bytes, never a separate helper that
resembles deployed logic. All profile/event values are explicitly synthetic and
valid under P1 where acceptance is expected. Fixtures include quotes/backslashes,
supplementary Unicode and line separators where P1 permits them; do not weaken
other fields to manufacture coverage.

| Owner | Mandatory evidence |
| --- | --- |
| Python renderer unit owner | Exact-class/public-constructor reuse, malformed/forged/extra input; G17U bounds parity; deterministic complete bytes/order/escaping/framing/size/hash; read/encoding failure yields no bytes; fixed errors/no input leaks |
| Node behavior/source owner | Actual artifact and single export; sign-in/signup and existing SSO pwd; every missing/wrong client/connection field; false/missing/string/number email verification; complete methods/organization matrix; one claim or one denial; input preservation; API/internal faults; repeated invocations without state leakage |
| Source inspection plus instrumented execution | Full-source imports/exports/access review; unexpected dependency, event-derived expectation and forbidden API rejection; sentinels verify no secret/network/logging/metadata/role/linking access in executed cases |
| Python cross-language owner | Actual captured C1 passes strict parse/deep freeze/existing policy; rejected events expose no claim; wrong profile/key/type/extra-child mutations fail without a new JWT stack |

Static checks supplement behavior; a substring blacklist is not complete
side-effect proof. The Node owner uses built-in `node:test`, `node:assert/strict`
and minimal built-in host tooling. It reads the exact external synthetic artifact
and evaluates it in a fresh `node:vm` context with controlled CommonJS exports and
deeply frozen synthetic inputs. Unprovided or throwing sentinel globals cover
process/environment, require/import, fetch/network, console, timers and extra API
properties. Disable string/Wasm code generation; use a 1,000 ms synchronous VM
limit, bound each child process at ten seconds and await the async entrypoint.
Full-source review forbids dynamic imports/indirect dynamic code. Getter/API faults
are exercised separately from ordinary frozen JSON-shaped cases; verify input
identity/content before and after invocation.

This executes trusted tracked source and reviewed generated bytes, not arbitrary
untrusted JavaScript. VM is not a security sandbox: host objects can carry
capabilities, the driver reads files and uses process/stdio, and a subprocess
inherits OS rights unless independently constrained. The launcher supplies a
minimal synthetic environment without credentials, shell=False, no user startup
modules, exact file arguments and bounded input/output. Guards, source review and
spies prove tested access/effect paths, not universal OS network confinement or
Auth0 behavior. An available outbound OS restriction is additional evidence,
not an assumed VM property. No live endpoint is used.

The Node owner has two exact test-only modes:
`node tests/unit/auth0_post_login_action.test.cjs --artifact <synthetic-file>`
runs its built-in behavior tests; `--capture <synthetic-file>` instead reads one
bounded UTF-8 JSON event from stdin, executes the same artifact and emits one
bounded JSON envelope with `outcome`, `claims`, `denials`. Outcomes are `success`,
`denied`, `api_unavailable`, `api_failed`, `execution_failed`; claims is an array
of exact `[name, value]` call captures and denials an array of fixed reasons.
No raw error, event or identifier echo is allowed outside intentional synthetic
claim capture. Input/output each have a 262,144-byte limit. Malformed driver
input/protocol failure exits nonzero. Driver success is distinct from Action
denial or rejected Promise. No deployer/application uses this test-only protocol.
Fault injection and undefined/proxy cases stay in Node behavior tests, not JSON
transport fiction.

The Python integration owner renders bytes into its external pytest temporary
root, invokes both Node modes with an exact file path, and records the same
artifact SHA-256 before/after. A lawful captured pair is inserted under its
configured namespace in a synthetic complete claim object, serialized with
`allow_nan=False` to strict UTF-8 JSON, parsed by existing
`_parse_oidc_json_object`, frozen by `_deep_freeze_oidc_json`, and passed to
`build_auth0_provider_claim_policy(profile).validate(...)`. Existing private JSON
helpers are test-only reuse; no production export is added. Result must be exact
True. Missing output and child/type/key/profile mutations must not accept. Rejected
events have zero claim calls, so no accepted C1 output can be extracted. This is
offline object/policy parity, not a signed Auth0 token. Existing protocol owners
retain JWT/MockTransport proof; W1 adds no JWT implementation.

Future prerequisites are the correctly hydrated backend interpreter/dependencies
and a separately prepared official Node 22.x engine, at least 22.12.0 for the
cited API surface. Record the exact chosen patch/source before W1 execution;
this floor is not a production pin or permission to install software in G17V.
No frontend/WebExtension workspace is repurposed. Missing/incompatible Node
fails the required gate; it is not a skip, retry or assertion waiver. No npm
install is needed. Future commands, from `backend`, replacing notation with
explicit approved external paths, are:

```text
node --version
python -m pytest tests/unit/test_auth0_action_renderer.py tests/integration/test_auth0_action_claim_parity.py --basetemp <task-owned-external-pytest-root>
node --check <task-owned-external-synthetic-artifact>
node tests/unit/auth0_post_login_action.test.cjs --artifact <task-owned-external-synthetic-artifact>
```

The integration owner also runs syntax/behavior/capture checks on its exact
rendered artifact; standalone invocation identifies the same fixture/profile/hash.
Existing required Setup, quality, preservation, clean and hostile full/CLI gates
must be named and executed only under the future approved runtime delivery
contract. No workers, timeouts, warnings, tests or outbound guards are weakened.
G17V executes none of these commands or runtime gates.

## 11. Tenant, deployment, email, IaC and secrets decision register

State here means selected architecture or unresolved decision, never actual
configuration. No business entity, account owner, tenant/domain literal, region
or paid plan is selected. Role owners require separate issue-specific approval.
Gate names refer to work packages and G17T's gates.

| Issue | Current state | Governing authority | Owner | Hard dependency | Next decision | Required evidence | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Dev/staging/production tenant names and team/account ownership | Three isolated tenants selected; literals/owners unresolved | T1/G16H | Account owner | Business approval | Exact inventory and custody | Approved environment/owner record | W4/W7/W8 |
| Region/residency and CN/HK/global-English reachability | Actual region and target-route viability unresolved | G15/T1 | Product/legal/operations | Data/budget constraints | Region and test routes | Residency/legal decision and separately scoped reachability proof | W3/W7/W8 |
| Commercial plan, entitlement, legal/billing owner | Actual plan/owners unresolved | G15/G16H/G17T | Account/legal owner | Budget/feature matrix | Exact subscription | Terms, budget and entitlement read-back | W4/W8 |
| Production custom domain/permanent issuer | Required before users; domain unset | T1 | Domain/security owner | Ownership/plan | Permanent issuer | Domain/TLS/issuer read-back before accounts | W8 |
| App origin, exact callback, C1 namespace | Exact identities required; no real literals | P1/A1/C1/T1 | App/domain owner | Domain/env inventory | Approved exact values | Sanitized exact allowlist/profile read-back | W4/W7 |
| Client ID, connection ID/name and binding | P1 accepted; resources unconfigured | P1/G17U | Provider owner | W3/resource approval | Per-env identity/binding | Client/connection/enabled-client read-back | W5/W7 |
| Grants, Basic, RS256, PKCE, scope, no custom/default audience | G17T retained; no new grant/audience | A1/C1/G16H | Auth/security owner | App/connection | Exact setting verification | Sanitized config and real flow/token proof | W7 |
| 300-second ID-token lifetime | Candidate only, not frozen/configured | G17T correction | Auth/security owner | Provider/time semantics | Accept or rebaseline explicitly | Setting and bounded live timestamp proof | Tenant acceptance |
| SSO idle/absolute, password policy, attack thresholds | Unresolved; no seven-day default/preset | G16H/G17T | Security/account owner | Entitlements/risk | Exact settings | Read-back and bounded negative/outage acceptance | W7/W8 |
| Flexible Identifiers / Identifier First / unique required email / OTP / public signup / provider reset | Selected boundaries; no live proof | G16H/G17T | Provider/email owner | Connection/plan/email | Supported configuration | Signup/verification/reset/uniqueness acceptance | W7 |
| Signing-key rollover and unknown-kid outage | Generic bounds retained; live unproved | Runtime 2/G17T | Auth/operations | Issuer/key lifecycle | Rollover/outage procedure | Bounded refresh/failure/recovery proof | W7/Gate 3 |
| Action source/hash/version/runtime/deployment, ordered binding/drift | W1 contract frozen; no artifact/deployment | Sections 6–10/I1 | Build/deployment owner | Accepted W1/W4 | Artifact/binding identity | Deployed-version bytes/hash/runtime and full binding read-back | W5/W7 |
| No-custom-audience ID-token C1 proof | Required live proof absent | C1/D2 | Acceptance/security | W5/W6 | Approved 6a execution | Actual signed claim under exact scope/client audience | W7/BFF contract |
| Resend ownership/plan/domain, SPF/DKIM/DMARC | Provider selected; actual values unapproved | G17T/G16H | Email/domain/account owner | Domain/plan/custody | Sender infrastructure | DNS/provider verification and custody | W4/W7/W8 |
| From/Reply-To, English OTP/reset templates, bounce/complaint/suppression/quota/outage | Exact values/disposition unresolved | G17T/L1 | Email/operations | Approved sender/plan | Templates and failure runbook | Sanitized template/send/read-back and failure proof | W7/Gate 3 |
| IaC engine/provider exact versions and coverage | Unselected; old observed version is not a pin | I1 | Infrastructure owner | Public schema research | Exact pin/coverage matrix | Versioned schema/plan for every setting/lifecycle | W2/W4 |
| Encrypted remote state, locking, least-privilege CI, redacted plans | Required; backend/roles unset | I1/G17T | Infrastructure/security | Engine/backend/custody | State/CI contract | Encryption/access/lock/redaction acceptance | W4/Gate 3 |
| Write-only secret support | Per-resource/engine proof required; sensitive is not state exclusion | I1/public schema | Infrastructure/security | Exact pin/coverage | Write-only path or stop | Schema and state/plan omission proof with approved synthetic values | W4 |
| Manual exceptions, import/reconciliation, break-glass, drift verifier | Exact exception ledger absent | I1/G17T | Infrastructure/operator | Coverage/roles | Owned exceptions | Import/state/read-back/rollback and drift proof | W5/Gate 3 |
| Secret-manager vendor and physical paths | Logical families selected; vendor/paths unset | S1/G17T | Security/operations | Hosting/custody | Manager/namespace/access | Redacted access/rotation/recovery contract | W4/BFF/Gate 3 |
| Login/provisioning/lifecycle M2M separation | Distinct credential purposes retained | G16H/G16J/G17T | Security/operator | Least-privilege design | Grants/credential owners | Separate scopes/access/rotation proof | W4/AuthDB-4 |
| App key families/cross-worker consistency | S1 and Runtime 3/4 retained | G17R/G17S/S1 | Auth/operations | Secret delivery/topology | Synchronized rollout | Per-worker compatible identity/key-ring proof | BFF/Gate 3 |
| S1 quiesce/drain/propagation/canary/rollback | Eight-minute attempt drain retained; no online-rotation shortcut | S1/G17T | Operations/auth | Topology/keys | Controlled rollout | Quiesce/drain/propagation/canary/rollback evidence | BFF/Gate 3 |
| Normalizer compatibility and mutation-epoch rotation/retention/emergency removal | G17R compatibility/epoch rules retained | G17R/G17S | Auth/security/operations | Exact runtime/data versions | Compatible upgrade/key lifecycle | Compatibility/retention/emergency-removal acceptance | BFF/Gate 3 |

If provider-only live C1 cannot pass with `openid email`, the selected client
audience and no custom/default audience, **stop tenant convergence and separately
rebaseline**. Do not add a custom audience, UserInfo, refresh flow, weaker C1 or
retrying token POST to obtain a pass. No required business setting is filled
with a historical recommendation or implicit default.

## 12. BFF prerequisites and evidence separation

G17V defines no BFF route, request/response schema, Cookie name, application
environment variable or composition factory. A separately approved BFF contract
may name exact offline seams from accepted interfaces and synthetic settings
before W8. Actual provider evidence is mandatory for real integration acceptance
and activation under G17AH, not for that offline contract. It preserves
server-side state/nonce/PKCE, issuer-plus-subject identity, opaque application
sessions, exact Cookie/CSRF/origin/Host boundaries, SessionSvc ownership/revocation
and public verified-email self-registration. Ordinary sign-in never supplies
operator MFA/fresh step-up authority. Existing local sessions must remain usable
during Auth0 outage when PostgreSQL and local keys are available. The historical
39/39 candidate is not a frozen API inventory; current arithmetic remains 30/30.

The separately approved non-production harness must freeze an exact HTTPS
callback, Runtime 1–4/G17U reuse, state/nonce/PKCE, one code to at most one token
POST, provider work outside database transactions, necessary development/task-owned
database scope, sanitized evidence and explicit cleanup/retention ownership.
No harness, user or live call is created here. Full BFF/browser acceptance is
post-implementation 6b, not a circular predecessor to the same implementation.

| Evidence layer | Establishes | Does not establish |
| --- | --- | --- |
| Source/static and synthetic behavior | Reviewed executed predicates/effects for named cases | Hosted execution |
| Rendered byte/hash checks | Exact deployment-shaped artifact identity | Uploaded version or active binding |
| Intended binding contract | Reviewed desired runtime/version/order | Actual provider state |
| Actual deployed-version/binding read-back | Observed artifact/flow identity | Real token issuance under selected audience |
| No-custom-audience live ID-token proof | Bounded real C1 behavior for approved scenarios | BFF/session/browser security |
| Browser/BFF/session acceptance | Separately approved 6b application behavior | Product release readiness or Gate 2 |

## 13. Complete retained v1.0 roadmap and gates

G17T Section 26 retains the product scope; G17AH governs current dependencies.
This compact ledger preserves that scope so the Action work cannot consume it.
Completed G12.1–G12.5 continuity stays closed; hosted persistence/lifecycle remain
separate implementation/acceptance work, not consequences of G17V.

| Track | Retained scope and boundary |
| --- | --- |
| AuthDB-4 and operator lifecycle | G16J governs event authenticity, dedupe/replay/out-of-order delivery, least-privilege lifecycle M2M, block/unblock, export/delete, operator enrollment/MFA/fresh step-up/recovery/registration breaker and break-glass; 30-day deletion grace/restricted cancellation, session revocation/finalization, tombstones/re-registration, cross-domain executor and audit retention/minimization/purge plus quotas/cost remain separately approved |
| Owner-isolated report/project PostgreSQL | G16A governs repository/UoW and owner RLS, canonical Markdown/JSON BYTEA, bytes/hash/count/media/schema/family/owner/ID/time; per-user latest five, v1 read/v2 new metadata, immutable lineage and independent deletion; atomic publication with provider/model work outside transactions; metadata-only or explicitly opt-in continuity, no raw uploads/reviews/provider payload, and cross-user isolation |
| Filesystem migration/cutover | Explicit owner inventory → plan → stage → verify → activate → cutover; copy-first backup, IDs/hashes/lineage, idempotency/quarantine, no invented content or v1 rewrite; read-only legacy roots, no indefinite dual-read/write, rollback and no source deletion in the first migration; browser drafts local; owner-safe export/status/expiry; deletion converges across AuthDB/report/project/artifact/Auth0; backup retention does not imply secure erase |
| Selected-source portfolio | OpenCritic → IsThereAnyDeal → Gamalytic with per-method game/platform/edition identity, legal/commercial/attribution/cache-retention-export-deletion/cost-rate-quota/exit/offline/live gates; bounded partial/unavailable and family/version/Source→Fact→Claim; no full OpenCritic reviews/articles by default; ITAD country-scoped price/history is not sales; Gamalytic values are attributed estimates, not official sales/revenue; minimum one accepted source/preferred three, zero requires explicit rebaseline, no silent fallback/substitution |
| Hosted operations | Vendor/region/budget, managed PostgreSQL TLS/pools/roles/migrations/secrets, domain/Host/CORS/egress, redacted logs/metrics/traces/alerts, quota/abuse/cost, encrypted backup/PITR/portable export, isolated restore/artifact parity, RPO/RTO/retention drills, incident/exit runbooks, extension go/no-go; worker/queue topology unselected |
| Product continuity/validation | G12 history and separate Custom Analysis Project Records; Custom Preview before Run; seven report families, explicit provider-neutral selection without universal truth winner; Gate-1 limits, API/schema/artifact parity, Windows native downloads, Chrome/Edge/accessibility; no warning/test relaxation |
| Language | UI/report prose English; identity/profile metadata en/zh-Hans; Steam reviews English plus Simplified Chinese; review language is not nationality, geography or market representation |

| Gate | Current retained disposition |
| --- | --- |
| Gate 1 | G14.2 Mixed / Narrow accepted with original limitations; no new validation here |
| Gate 2 | Mandatory, unapproved/unstarted: at least three non-developer users and four games; AI/proxy review does not count |
| Gate 3 | Security/dependencies/licences/vulnerabilities/Vite; auth/Cookie/CSRF/RLS/cross-user/operator isolation; Windows/Chrome/Edge/accessibility/native download; PostgreSQL-from-zero/migration/rollback/backup/PITR/restore/artifact parity; export/deletion/source legal-live-cost-quota/incident acceptance remain unstarted |
| Gate 4 | Repository visibility decision remains separate |
| Gate 5 | Exact pushed-main/tree, final scope/versions/support/evidence hashes, upgrade/migration/rollback/limitations and proposal review |
| Gate 6 | Separate executable annotated-tag/GitHub Release contract; G17V is not Release-qualified |

[Maintenance.10B](history/records/maintenance/maintenance_10b_frontend_chunk_composition_and_feature_lazy_loading_hardening.md)
retains its narrow Vite disposition: one eager primary/vendor chunk above the
500 kB advisory may be accepted only with visible unsuppressed warning and zero
secondary-workspace leakage proved by composition measurement. G17V makes no build
measurement, suppression, threshold change or new waiver.

Inherited G17T estimates remain minimum/preferred gross remaining 34–61 / 41–72,
critical path 14–24 / 16–27, parallel-capable 20–37 / 25–45; authentication
9–14 / 11–17; AuthDB-4 4–7; complete data path 11–18, or 13–22 including managed
recovery. These are inherited planning ranges, not additive axes, dates or
commitments. Do not subtract or re-add completed Q/R/S/T/U, double-count AuthDB-4
or infer new totals from W1–W9. Minimum/preferred/post-v1.0 scope stays G15/G17T.

Minimum v1.0 retains verified-email accounts, accepted Auth0 profile/tenant,
BFF opaque sessions and CSRF/same-origin, React account/recovery UX, operator MFA
and controlled lifecycle, AuthDB-4, PostgreSQL Report History/Project Records,
filesystem migration/rollback, export/deletion, quota/rate/abuse/audit, hosted
security/observability/recovery, at least one fully accepted new source dimension,
formative testing and Gates 2–6. Preferred retains all three accepted sources,
mature optional provider logout, further keys/outage/UX/operations maturity and
hosted WebExtension only if separately accepted. Minimum-required rotation,
security and restore are not demoted to optional.

Post-v1.0 or separately gated scope remains organizations/teams/shared workspaces,
billing, social/enterprise/linked identities, ordinary-user MFA unless selected
later, Back-Channel Logout, local-cloud sync/offline accounts, general crawling/
arbitrary URLs/more source families, bilingual UI/report switching, browser-store
distribution, and object storage/large artifacts without separate justification.
Email-based automatic linking/merging remains forbidden.

## 14. Current validation and exact delivery contract

G17V uses read-only official research, native Git/GitHub object inspection and
in-memory PowerShell/.NET text/static checks. Required checks cover exact paths,
append-only original-byte prefixes, UTF-8/no BOM/LF/final newline, Markdown
structure/local links, full diff review, privacy, modes, protected source/config/
test/export/tree identity, fixed v0.9 and absent future candidate files. No runtime
checker/helper file is created.

Python/Node/npm/pip, Setup, Ruff/mypy/pytest, CLI, Action/IaC, Docker/PostgreSQL/
Alembic, browser/real-Chrome 200%, native download, Auth0/Resend/OTP/reset,
acceptance harness/live 6a, BFF/Cookie/CSRF/React/6b, hosted deployment/backup/PITR/
restore, selected-source live acceptance and Gate 2 are **OMITTED — NOT PASSED**.
Historical G17U execution stays historical. Cleanup is not verified and no runtime
milestone is completed here. An initial oversized text-write command was rejected
by Windows process argument length before execution; subsequent bounded text
writes replaced that attempt. It was not a runtime or test execution.

Delivery is exclusively direct fast-forward with local-only
`codex/phase-6g-g17v-auth0-action-contract`, material title
`docs: freeze Auth0 Action artifact contract`, sole parent B, exactly four paths
(one add/three modifications). Fresh remote guard precedes fast-forward into clean
main in its registered worktree and one main-only push. Native fetch/FETCH_HEAD/
main/origin/main/direct remote/GitHub must agree at M, 0/0, with exact commit/tree/
parents, scope and pinned document/blob read-back. Only then may a two-file status
commit titled `docs: record Phase 6G-G17V push status`, sole parent M, record the
actual first push and static evidence. Status does not predict its own SHA or
second-push success. A fresh M remote guard precedes the second main-only push,
then final native/GitHub object/tree/blob/ancestry/status read-back. Local feature
stays at M; material blobs remain identical through status. Aggregate: two linear
commits/six unique paths. No PR, remote feature, force/amend, third correction,
new tag or Release is authorized by this exact execution contract.

Moved main, branch/worktree/authority conflict, dirty/unrelated changes, failed
mandatory static checks, substantive issues after material push, non-fast-forward/
rejected push, login/permission or scope blockers stop rather than changing
baseline, weakening a gate or hiding corrections in status. Existing native-Git/
network rules remain unchanged. Material/final identities belong in actual
post-push read-back, not precomputed claims in this material document.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 15. Decision at this boundary

Bounded G17U offline closure is accepted from the supplied independent review;
cleanup remains unverified and user-owned. Configuration ownership and the first
candidate's source, renderer, bytes, behavior, tests and parity boundary are
frozen completely enough for independent synthetic implementation. Exact local
Node patch recording is a future execution prerequisite; tenant/region/plan/domain/
email/IaC pins and deployment identities remain separate owners' decisions and
do not block W1's synthetic implementation contract.

A later approval would cover only bounded W1 implementation and explicitly named
documentation/delivery paths. W2–W9 business/resource/harness/live/BFF approvals
remain separate. No Action, resource, harness, BFF or later runtime is implemented
or started here. G17V preserves the full roadmap/all gates and does not issue a
next implementation prompt.

## Later relationship — independent planning closure and G17W implementation

The user-supplied independent web review concluded: **Pass — G17V bounded
docs-only/planning-only contract freeze accepted; W1 is ready for separately
approved synthetic offline implementation.** It reviewed GitHub main/commit/
compare, this complete contract, G17U profile/policy source and official
mechanisms. It found no blocking correction requiring G17V, G17U or Runtime 1–4
changes. It did not inspect Windows worktrees or execute Setup, Python, Node
or tests. G17W's native/platform preflight and execution are separate evidence.

[G17W](phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
is the separately approved implementation phase for exactly the five W1 owners
in Section 7. Its actual offline evidence and limitations belong to that later
authority; this original 674-line contract remains byte-identical. Hosted target
node22/post-login-v3, Sections 6–10, W2–W9, the decision register, full roadmap,
gates and inherited estimates remain unchanged. No tenant, IaC, harness, BFF
or live acceptance follows automatically. Independent post-delivery G17W closure
remains required.

G17U cleanup was pending at handoff and assigned to the user;
completion has not been independently verified. G17W neither inspects nor
cleans the two predecessor external directories.

## Later W2 relationship — G17X planning freeze

[G17X](phase_6g_g17x_auth0_iac_engine_provider_resource_coverage_and_state_secret_contract_freeze.md)
closes only W2's engine/provider, resource ownership and state/secret planning:
Terraform 1.15.9 and auth0/auth0 1.56.0, plus an exact single-Action offline
scaffold candidate requiring separate approval. It records the user-supplied
bounded independent G17W Pass without rerunning tests or altering either
User-waived — NOT PASSED activity. Original W1–W9, Action byte/binding contract,
roadmap, Gates and estimates remain byte-identical. W3–W9 are not started;
real secret exclusion, deployment identities/settings/backend/custody and the
bounded Resend exception remain explicit gates. W8 zero-user production
readiness still precedes BFF freeze, and full 6b follows runtime/React.

## Later Phase 6G-G17Y offline implementation relationship

[G17Y acceptance](auth0_iac_offline_scaffold_contract_acceptance.md) records the
separately approved implementation of G17X Section 7: one credential-free draft
Action model and native offline mocked plans over the unchanged G17U profile
and complete G17W rendered artifact. It creates no actual tenant, Action,
version or binding, and proves no real secret exclusion or provider readiness.
W3–W9, zero-user production readiness before BFF freeze, C1/live rebaseline,
Resend/custody/business decisions, the full parallel roadmap and inherited
estimates remain unchanged. Every preceding byte of this authority is retained.
