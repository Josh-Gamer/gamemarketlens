# Phase 6G-G17T — Auth0 Provider Profile and Hosted Authentication Composition Contract Freeze

## 1. Purpose, status and classification

Phase 6G-G17T is **Closed** as the docs-only/planning-only exact-contract
authority for the Auth0 provider profile and hosted-authentication composition
boundary. The selected readiness result is **Outcome A**. This slice creates no
runtime, tenant, application, connection, Action, email-provider, DNS, IaC,
dependency, configuration, API, frontend, WebExtension, storage, migration, or
database change. It performs no live provider request.

The original G17T delivery and its two delivered corrections were subsequently
reviewed at pushed `main` commit
`8d2cfcde7e3cde2bf4c1ee66a6b99977bd19b955`. That web review found residual
documentation semantics requiring this bounded reconciliation. Its result was
**documentation Mixed**, not a failure or reopening of the already accepted
G17S runtime. The reconciled normative contract is the current text in this
document; historical delivery descriptions remain explicitly labelled as
history.

The next bounded foundation is reserved as:

> **Phase 6G-G17U — Auth0 Provider Profile, Authorization Decoration, and Signed
> Attestation Claim-Policy Foundation**

The G17U reservation above is historical; later implementation relationships
record its bounded delivery.
[G17AH](phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
now owns release-critical dependencies and restricted provisioning. It pauses
generic proof expansion, preserves incomplete Full L3 as research, and requires
actual v1.0 Auth0 Deployment Acceptance. Sections 6/24/26 use its revised
offline-development versus production-activation order. Other technical choices,
G15 tiers, original evidence and historical estimates remain; the latter are not
recalculated by G17AH. No runtime or actual provisioning is authorized here.

## 2. Starting authority and fixed v0.9

G17T started from pushed `main` commit
`41b52db45c4fc5482a6a7bd41e4ddfebbcc5fe07`, titled
`docs: record Phase 6G-G17S push status`, with tree
`ffb2a447df7d64ccc224a2e0a94d5fda9a34eea7` and sole parent
`a67fb489ba646b183ec50fa8c28d80713f20a4f4`. Local `main`, `origin/main`,
`FETCH_HEAD`, direct remote read, and GitHub commit/branch read agreed at that
identity with ahead/behind `0/0`.

G17S material is
`a67fb489ba646b183ec50fa8c28d80713f20a4f4`, titled
`feat: add OIDC authentication handoff service`, with tree
`dc9854e67fd40fce1a7661cb514711bf27876120` and sole parent
`e71282f282aa37b57e1fccf5498accf30f553ab0`. It changes exactly 19 paths with
4,828 additions and 44 deletions, including four new files and three new Python
files. Its status correction is the G17T starting commit above and changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`, with 226 additions
and zero deletions.

The fixed annotated tag `v0.9-provider-neutral-game-research` remains unchanged:
tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled commit
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, title
`v0.9 — Provider-Neutral Game Research`. Repository-recorded Release history is
ID `370723421`, that title, published with draft `false`, prerelease `false`,
latest `true`, and zero custom assets. GitHub Release and latest-Release reads on
2026-09-05 independently agreed with that repository record. G17T is not
Release-qualified and does not create or change a tag or Release.

## 3. G17S closure

Independent G17S closure is **Pass**. Its exact material/status identities,
linear ancestry, path scope, statistics, protected blobs, direct-module exports,
and unit/integration ownership agree with repository authority.

Source review confirms one synchronous `complete_handoff` orchestration. The
public handoff request is strictly revalidated before hidden work. The verified
email is then normalized exactly once through the public normalizer; public
request validation and email normalization are separate boundaries. Invalid
public entry raises `ValueError` according to that public boundary. A later
normalization, persistence, or operational failure is handled through the
service's generic restart result, with no credential.

The pre-auth UoW opens a lookup-only `READ ONLY` transaction. Its projection is
only a routing hint, never authentication or mutation authority. The pre-auth
port has no commit interface, `complete_handoff()` does not commit it, and its
context manager exits by rollback and then close. Only after that context has
fully exited may the service observe the clock, select the key and mutation
epoch, create a session token, or begin the one later activation/sign-in
mutation UoW.

The transaction and credential-publication matrix is exact:

| Operation/result | Transaction outcome | Credential publication |
| --- | --- | --- |
| Read-only pre-auth lookup | rollback, then close | none |
| Exact AuthDB-2 success | commit and clean close | eligible only after both complete |
| Exact AuthDB-2 unavailable | commit, then close | none |
| Malformed AuthDB-2 result | rollback, then close | none |
| Commit/close ambiguity or operational failure | current fail-closed handling | none |

Committing the exact unavailable result preserves database-owned terminal and
audit effects. The externally uniform restart response does not imply identical
transaction outcomes. Runtime 3 separately commits its consume-unavailable
result; its record-terminal-failure unavailable path rolls back under that
operation's own contract. There is no global rule that every unavailable result
must commit or every unavailable result must roll back. No retry, resolving
read, second mutation, secret replay capsule, or zero-factory/zero-UUID replay
shortcut is introduced. The source contains no provider network, await, retry,
Cookie, CSRF, route, or provider-specific behavior.

Historical G17S execution evidence remains G17S evidence; G17T does not rerun or
relabel it. The preliminary PostgreSQL container rejection was the canonical
verifier enforcing its cluster-ownership precondition because non-task roles
were present. The rejected instance/volume was reported cleaned and excluded;
that rejection was not an acceptance Pass. The unchanged verifier later passed
on the correctly task-owned cluster. Credential publication only after a
definite success commit and clean close is a separate application invariant,
not the meaning of that container guard.

Closure vocabulary is fixed: G17Q is the delivered docs-only contract; G17R is
implemented and accepted Runtime 4A; G17S is implemented and accepted Runtime
4B; G17T consists of the original docs delivery, two delivered corrections, the
reviewed residual semantic findings, and this bounded reconciliation; G17U is
reserved, unapproved, unimplemented, and not started. A separate successor
closure/readiness review remains required after this reconciliation.

## 4. Current product and authentication inventory

The shipped product is still the filesystem-backed application with exactly 30
FastAPI method/path operations and 30 health capabilities. Browser
authentication, an Auth0 tenant/application/connection, authentication routes,
transaction-Cookie transport, application-session Cookie transport, FastAPI
authentication composition, and PostgreSQL startup composition are absent.

The implementation states are distinct:

| Layer | Current state |
| --- | --- |
| OIDC Runtime 1 | implemented, accepted, uncomposed, not user-facing |
| OIDC Runtime 2A/2B | implemented, accepted, uncomposed, not user-facing |
| OIDC Runtime 3 | implemented, accepted, uncomposed, not user-facing |
| OIDC Runtime 4A/4B | implemented, accepted, uncomposed, not user-facing |
| Auth0 provider profile | contract frozen here; runtime unapproved and absent |
| Tenant/live convergence | unapproved, unimplemented, not started |
| FastAPI BFF | unapproved, unimplemented, not started |

PostgreSQL remains `g16v0011`: 11 linear revisions, six business tables, 69
columns, 31 indexes, 25 RLS policies, 13 production functions, 27 auth
function-owner ACL groups, 11 auth-runtime `EXECUTE` signatures, eight
capability roles, five environment login classes, and four Engine/Session
families. The authentication package root remains 28 ordered exports with five
complete equality owners.

## 5. Official mechanism review

Official primary sources were retrieved and rechecked on **2026-09-05**. The
evidence classification below prevents a provider observation from silently
becoming a protocol invariant or repository policy.

### Protocol invariants

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0-errata2.html)
  defines Authorization Code flow, ID-token claims, client authentication, and
  issuer/audience validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0-errata2.html)
  defines issuer metadata and endpoint discovery.
- [OAuth 2.0 Security Best Current Practice, RFC 9700](https://datatracker.ietf.org/doc/html/rfc9700)
  and [PKCE, RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636) support the
  authorization-code and `S256` posture.
- [OIDC RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
  and [OIDC Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0-final.html)
  are different mechanisms; neither makes provider-session logout a substitute
  for local application-session revocation.

### Documented Auth0 capabilities

The current vendor documentation covers [Regular Web Applications](https://auth0.com/docs/get-started/auth0-overview/create-applications/regular-web-apps),
[Authorization Code Flow](https://auth0.com/docs/get-started/authentication-and-authorization-flow/authorization-code-flow),
[application grant types](https://auth0.com/docs/get-started/applications/application-grant-types),
[application settings](https://auth0.com/docs/get-started/applications/application-settings),
[client credentials](https://auth0.com/docs/get-started/applications/credentials),
[tenant creation and regions](https://auth0.com/docs/get-started/auth0-overview/create-tenants),
[separate environments](https://auth0.com/docs/get-started/auth0-overview/create-tenants/set-up-multiple-environments),
[custom domains](https://auth0.com/docs/customize/custom-domains),
[database connections](https://auth0.com/docs/authenticate/database-connections/custom-db/create-db-connection),
[Flexible Identifiers](https://auth0.com/docs/authenticate/database-connections/activate-and-configure-attributes-for-flexible-identifiers),
[Identifier First](https://auth0.com/docs/authenticate/login/auth0-universal-login/identifier-first),
[New Universal Login and exact `screen_hint`/`prompt` behavior](https://auth0.com/docs/authenticate/login/auth0-universal-login/universal-login-vs-classic-login/universal-experience),
and [email verification including OTP](https://auth0.com/docs/manage-users/user-accounts/verify-emails).

The strict attestation design uses the documented
[Post-Login event object](https://auth0.com/docs/actions/reference/post-login/post-login-event-object),
[Post-Login API](https://auth0.com/docs/actions/reference/post-login/post-login-api-object),
and [namespaced custom claims](https://auth0.com/docs/secure/tokens/json-web-tokens/create-custom-claims).
The provider also documents a configurable per-application
[ID-token lifetime](https://auth0.com/docs/secure/tokens/id-tokens/update-id-token-lifetime);
that mechanism does not select GMI's unresolved exact value.
Signing-key and client-secret operations are separate vendor mechanisms:
[signing-key rotation](https://auth0.com/docs/get-started/tenant-settings/signing-keys/rotate-signing-keys)
and [client-secret rotation](https://auth0.com/docs/get-started/applications/rotate-client-secret).
The provider also documents [attack protection](https://auth0.com/docs/secure/attack-protection),
[email providers](https://auth0.com/docs/customize/email/smtp-email-providers),
[email templates](https://auth0.com/docs/customize/email/email-templates),
[OIDC logout](https://auth0.com/docs/authenticate/login/logout/log-users-out-of-auth0),
[Back-Channel Logout](https://auth0.com/docs/authenticate/login/logout/back-channel-logout),
the [Management API](https://auth0.com/docs/api/management/v2),
[log streams](https://auth0.com/docs/customize/log-streams), and the
[Auth0 Deploy CLI](https://auth0.com/docs/deploy-monitor/deploy-cli-tool).

### Dated, plan-limited, commercial, and live-only facts

Plan entitlements, regions, quotas, custom-domain availability, email limits,
Back-Channel Logout entitlement, support guarantees, and legal/commercial terms
remain dated or plan-limited facts. The [Auth0 pricing page](https://auth0.com/pricing)
was observed on 2026-09-05 but is not a repository entitlement guarantee. The
built-in Auth0 email provider is documented as testing-only, rate-limited to 10
messages per minute, fixed-From, non-customizable, and unsuitable as a
production-delivery guarantee. Resend's official material covers
[Auth0 delivery](https://resend.com/docs/send-with-auth0),
[domain verification](https://resend.com/docs/dashboard/domains/introduction),
and [account limits](https://resend.com/docs/knowledge-base/account-quotas-and-limits).
Actual tenant features, email delivery, DNS/TLS, issuer behavior, Action output,
logout UX, provider propagation, and regional reachability remain live-only
until future acceptance produces sanitized evidence.

### Project-selected restrictions and design inferences

P1/A1/C1/T1/I1/S1/L1/M5/D2, the 35-character connection-name subset, exact
application grants, no custom audience, strict Action schema, Resend staging and
production policy, production-first custom-domain issuer, no second-secret
retry, and local-first logout are GMI-selected restrictions. They are not
universal Auth0 limits. The issuer-plus-subject migration consequence is a
repository design inference from Auth0's documented domain-dependent issuer and
GMI's current durable identity key.

## 6. Selected architecture

G17T freezes **Outcome A** and exactly these decisions:

- **P1:** thin Auth0 provider-profile layer over the existing provider-neutral
  OIDC stack.
- **A1:** deterministic authorization decoration after generic adaptation.
- **C1:** strict signed Post-Login Action attestation in the ID token.
- **T1:** isolated development, staging, and production tenants.
- **I1:** a production custom-domain issuer before the first production
  account.
- **S1:** quiesced one-secret adapter replacement with no retry fallback.
- **L1:** mandatory local logout; provider logout optional and separate.
- **M5:** hybrid configuration as code, with Terraform or OpenTofu and the
  Auth0 Provider as primary, plus bounded manual/readback exceptions.
- **D2 (G17AH release rebaseline):** separately approved offline BFF contract,
  implementation/tests and React can use accepted profile/Runtime/SessionSvc
  interfaces and synthetic settings before real tenant convergence or W8.

Current dependencies are:

```text
accepted offline profile/Action/service contracts
→ separately approved offline BFF contract → BFF runtime/tests → React
actual W3 inputs + restricted profile + deployment safety approval
→ W4 configuration → W5 readback → W6/W7 provider-only 6a
accepted actual target + implemented BFF/React → actual browser/session 6b
production W3–W7/operations evidence → W8 zero-user permanent-issuer readiness
applicable W4–W8 + 6a/6b + data/recovery + Release gates → authorized activation
```

W8 remains a production cutover/account-admission gate, not a BFF code-writing
gate. Missing actual tenant evidence permits offline development, never real
integration Pass. Full L3 for unused provider operations is not a predecessor.
One broad Auth0-plus-BFF slice, duplicate provider network/JWT stack, new auth
library, secret fallback, or provider/back-channel logout as Minimum remains
unselected. Existing no-audience/C1/single-token-POST controls are unchanged.

## 7. G17U profile surface

G17U has exactly three future Python owners:

```text
backend/src/game_market_intel/authentication/auth0_profile.py
backend/tests/unit/test_auth0_profile.py
backend/tests/integration/test_auth0_protocol_profile.py
```

That arithmetic is three new Python paths: one production module, one unit
owner, and one MockTransport integration owner; zero existing Python,
dependency, configuration, or provider-neutral source modifications; and zero
package-root exports.

The future module-local public surface and exact export tuple are:

```python
__all__ = (
    "Auth0ProviderProfileConfiguration",
    "adapt_auth0_authorization_request",
    "build_auth0_provider_claim_policy",
)
```

The future record is exactly:

```python
@dataclass(frozen=True, slots=True, repr=False)
class Auth0ProviderProfileConfiguration:
    client_identity: str
    connection_id: str
    connection_name: str
    attestation_claim_name: str
```

Its exact repr is `<Auth0ProviderProfileConfiguration redacted>`. It has no
client secret, management credential, Resend credential, Action secret,
provider token, user identifier, or Cookie, and adds no custom serializer or
public transport surface. All invalid configuration maps to one value-free error
and no supplied value appears in repr or an exception.

`client_identity` is an exact built-in string of 1..255 UTF-8 bytes, without
surrounding whitespace, NUL, C0/C1, or DEL, and equals the environment's generic
OIDC client identity. `connection_id` is an exact built-in string of 1..128
visible ASCII characters without whitespace or controls and equals sanitized
tenant readback; GMI freezes no undocumented prefix. `connection_name` follows
Section 9. `attestation_claim_name` is an exact built-in HTTPS URL of 1..2048
UTF-8 bytes, with canonical ASCII DNS host, no credentials, query, fragment,
non-default port, IP literal, localhost, `.local`, or Auth0/Webtask-controlled
namespace, and exact path `/claims/auth0-session-attestation`. Invalid text is
not accepted through trimming, case correction, URL repair, or query deletion.
Provider-domain exclusion uses DNS label boundaries rather than arbitrary
substring matching. Construction performs no DNS, network, or ownership query.
GMI ownership of the exact namespace and its tenant/environment parity require
later sanitized readback; lexical validity alone cannot prove them. Fixed
internal values are connection strategy `auth0` and schema version `1`.

## 8. Authorization decoration

The one selected future signature is:

```python
def adapt_auth0_authorization_request(
    *,
    profile: Auth0ProviderProfileConfiguration,
    generic_result: OidcAuthorizationAdaptationResult,
    initiation_intent: OidcAuthorizationRequestIntent,
) -> OidcAuthorizationAdaptationResult:
    ...
```

The historical alternative signature that accepted `profile`,
`ValidatedOidcDiscoveryMetadata`, and `initiation_intent` and invoked generic
adaptation internally is not selected. G17U must not mix the signatures or add a
compatibility overload.

The existing generic caller is
`OidcProviderProtocolAdapter.adapt_authorization`, invoked with `metadata=...`
and `initiation_intent=...`. Trusted composition obtains validated metadata from its
controlled provider adapter/cache; checks metadata, provider configuration,
issuer, client, and redirect consistency for the same environment; calls that
generic method with one `initiation_intent`; and passes the returned
`generic_result` plus the same intent to Auth0 decoration. Only a later BFF or
controlled acceptance-harness transport owner serializes the result. The profile
does no discovery, holds no adapter, reruns no generic adaptation, creates no
state/nonce/PKCE, and reads no configuration or secret. Because the generic
result does not carry full metadata or issuer provenance, same-environment
provenance remains a trusted-composition responsibility; eight-parameter parity
alone cannot prove it, and neither the generic record nor the four-field profile
is widened.

For an `AVAILABLE` input, decoration first strictly revalidates exact profile,
`OidcAuthorizationRequestIntent`, `OidcAuthorizationAdaptationResult`, outcome,
and redirect types. The redirect `parameters` must be an exact tuple of exact
two-string tuples, contain exactly eight items in the exact order below, and
have no duplicate, missing, extra, or provider-prefix entry:

```python
expected_standard_parameters = (
    ("response_type", initiation_intent.response_type),
    ("client_id", initiation_intent.client_identity),
    ("redirect_uri", initiation_intent.redirect_uri),
    ("scope", " ".join(initiation_intent.scope)),
    ("state", initiation_intent.state),
    ("nonce", initiation_intent.nonce),
    ("code_challenge", initiation_intent.code_challenge),
    ("code_challenge_method", initiation_intent.code_challenge_method),
)
```

Prerequisites are exact `response_type == "code"`, exact tuple
`initiation_intent.scope == ("openid", "email")` with exact strings, exact
`code_challenge_method == "S256"`, and
`profile.client_identity == initiation_intent.client_identity`. Wire scope is
therefore exactly `openid email`. The profile must not stringify the tuple,
compare the wire value to the tuple, reorder/deduplicate/change case, normalize
or repair state/nonce/challenge/redirect, substitute newly generated values, or
check client parity alone. The future negative matrix includes the same client
with different attempt state, nonce, challenge, or redirect, as well as a
different client.

The input endpoint must satisfy current generic validation and the narrower
Auth0 rule: HTTPS; no query or fragment, including a bare `?` or `#` delimiter;
and no userinfo, control, whitespace, backslash, or invalid URI representation.
Decoration does not delete a query to repair the endpoint, and an already
decorated/provider-prefixed parameter tuple is rejected. This narrowing does
not change generic behavior for other providers.

A1 order for `sign_in` is `connection`, followed by unchanged
`response_type`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce`,
`code_challenge`, and `code_challenge_method`. Ordinary sign-in adds no
`prompt=login`. A1 order for `sign_up` is `connection`,
`screen_hint=signup`, `prompt=login`, then the same unchanged eight.
`connection` is profile-owned for both intents; the other prefix values are
profile constants.

The ordinary output permanently forbids `login_hint`, `max_age`, `acr_values`,
`ui_locales`, `audience`, `resource`, `offline_access`, `organization`,
`invitation`, `connection_scope`, `federated`, arbitrary `connection`, `prompt`,
`screen_hint`, or any arbitrary query map. Browser, React, route input, and
return destination control none of them. Current
`OidcAuthorizationRedirectIntent` fields are `authorization_endpoint` and
`parameters`; there is no `.url` field. Decoration returns a new immutable
result and leaves all inputs unchanged. Under existing encoding/serialization,
the full decorated URL must remain ASCII and at most 4096 characters. The future
negative matrix includes a generic URL that fits while Auth0 prefix decoration
causes overflow; truncating or modifying standard parameters is forbidden. The
full authorize URL, connection value, state, nonce, PKCE challenge, and
redirect-URI query are never logged.

Failure ownership is frozen without changing current generic outcomes:

| Class | Future result |
| --- | --- |
| A. Direct invalid `Auth0ProviderProfileConfiguration` construction | one fixed, value-free `ValueError`, without supplied value or exception chaining |
| B. Invalid profile passed to `build_auth0_provider_claim_policy` | block policy/composition construction before Runtime 2; no token-validation success |
| C. Decoration input or cross-input validation failure | current `CONFIGURATION_UNAVAILABLE` with `redirect_intent=None`; no partial redirect or new outcome |
| D. Valid generic `CONFIGURATION_UNAVAILABLE` | equal unavailable plus `None`; no object-identity promise and no bypass of other necessary validation |
| E. Valid `AVAILABLE` input | a new `AVAILABLE` result with the exact A1 redirect |

Class C includes wrong exact types, tampered or invalid fields, malformed
results, eight-value mismatch, predecorated parameters, invalid endpoint,
encoding failure, and decorated-URL overflow. Ordinary validation, encoding, or
construction errors disclose no supplied values. `BaseException` and process
interruptions are not treated as ordinary validation success. No current
generic adapter or Runtime 2 public outcome changes.

## 9. Connection-name limit clarification

GMI freezes this exact conservative regex:

```text
^[A-Za-z0-9](?:[A-Za-z0-9-]{0,33}[A-Za-z0-9])?$
```

The name is an exact built-in string of 1..35 ASCII characters, begins and ends
with an alphanumeric character, and otherwise permits only ASCII alphanumeric
characters and hyphens. Auth0's current
[Database Connection Dashboard documentation](https://auth0.com/docs/authenticate/database-connections/custom-db/create-db-connection)
uses a 35-character limit while the current
[Management API create-connection schema](https://auth0.com/docs/api/management/v2/connections/post-connections)
advertises a 128-character maximum. GMI deliberately selects
the stricter 35-character cross-surface subset. This is a GMI project
restriction, not a claim that all Auth0 API surfaces have one universal limit.

## 10. Action attestation

C1 reserves this exact claim name:

```text
https://<GMI-controlled-domain>/claims/auth0-session-attestation
```

`<GMI-controlled-domain>` is explicitly unresolved. It must become an exact
GMI-controlled, non-Auth0 HTTPS namespace before Action deployment; it is not a
configured value in G17T and need not resolve as a webpage.

The signed ID-token claim value has exactly four keys and no others:

```json
{
  "v": 1,
  "connection_id": "exact configured Auth0 connection ID",
  "connection_strategy": "auth0",
  "password_method_present": true
}
```

`v` is exact integer `1` and rejects bool and `1.0`; `connection_id` is an exact built-in
string equal to the profile; `connection_strategy` is the exact built-in string
`auth0`; `password_method_present` is exact built-in `true`. The claim carries
no client ID, connection name, email, verification flag, subject, user ID, role,
MFA state, `auth_time`, method timestamps, tenant, region, issuer, or provider
token. The generic `aud`/`azp` policy still governs client identity. The Action
checks connection name but carries only stable connection ID. No custom API or
resource-server audience is selected; the claim targets only the ID token.

The future Post-Login Action fails closed unless `event.client.client_id`,
`event.connection.id`, `event.connection.name`, and
`event.connection.strategy=auth0` equal the environment configuration;
`event.user.email_verified` is exact true; and
`event.authentication.methods` is an array containing at least one lawful item
whose name is exact `pwd`. Other methods may coexist. A mismatch denies with one
generic value-free reason and sets no claim. A lawful event sets exactly the one
ID-token claim.

Ordinary GMI flow selects no Organization. Only a missing or JavaScript
`undefined` `event.organization` counts as absent. An actual organization object,
or present-but-malformed `null`, `false`, empty string, empty object, or other
wrong type, fails closed with the same generic denial and no claim. Static
fixtures must cover those shapes; live acceptance must not create unsupported
provider state merely to manufacture an event Auth0 cannot legitimately emit.
This conservative predicate adds no organization request parameter, profile
field, or claim.

The Action performs no external network, npm dependency, secret read, metadata
write, role/permission assignment, account linking, email mutation, Management
API request, raw event logging, or access-token claim. Static acceptance must
prove exact source/hash/binding; live acceptance must prove denial and lawful
claim behavior. Development acceptance must also prove the claim is present
while ID-token `aud` remains the client ID under exact `openid email` scope.
The authorize request sends no custom API audience and tenant default audience
remains empty. If the exact C1 ID-token claim cannot be delivered and verified
under that combination, tenant/live convergence stops for an independently
approved rebaseline. It must not silently switch to a custom audience, UserInfo,
refresh token, access-token claim, weaker C1 policy, token-POST retry,
second-secret fallback, or MockTransport evidence as a substitute for live
proof.

## 11. SSO-versus-fresh-auth semantics

`password_method_present=true` means Auth0 reports that the Auth0 session's
completed first-factor methods include `pwd`. It does not prove that the current
authorization request freshly collected a password, MFA occurred, or an
operator step-up occurred. It does not replace `auth_time`, `max_age`, or
separate MFA evidence.

Ordinary sign-in deliberately allows an existing Auth0 SSO session, so its
`pwd` evidence may originate with an earlier session authentication. Sign-up
alone uses `prompt=login` to prevent an existing session from silently skipping
the sign-up choice; that choice does not change ordinary sign-in semantics.

## 12. Local claim policy

The future pure synchronous constructor is:

```python
def build_auth0_provider_claim_policy(
    profile: Auth0ProviderProfileConfiguration,
) -> OidcProviderClaimPolicy:
    ...
```

It performs zero network, environment, clock, secret, or provider mutation. The
current `OidcProviderClaimPolicy` supplies only the mechanism: one synchronous
validator receives the complete deeply frozen ID-token payload, with the current
strict JSON and duplicate-key boundary preserved. The future validator built by
`build_auth0_provider_claim_policy` owns C1's exact namespaced-claim schema. The
existing generic policy does not already contain Auth0's four-field rules.

The C1 child object has exactly four keys, but the full ID-token payload is not
limited to four. `v` is exact integer `1` and rejects bool and `1.0`;
`connection_id` is an exact string equal to the profile; strategy is exact
string `auth0`; and `password_method_present` is exact bool `True`. Missing,
extra, wrong-type, or wrong-value data returns `False`. The validator does not
duplicate signature, issuer, audience/`azp`, time, nonce, email,
`email_verified`, `at_hash`, or `c_hash` validation owned by provider-neutral
Runtime 2.

| Boundary | Current/future result |
| --- | --- |
| Profile or policy cannot be constructed | composition/readiness blocked before Runtime 2; no successful token validation |
| C1 missing, malformed, extra, or wrong | validator `False` to current `token_validation_failed` |
| Validator ordinary exception | current generic `configuration_unavailable` |
| Validator returns a non-exact bool | current generic `configuration_unavailable` |
| Action-side denial | current provider rejection path |
| Tenant drift produces a nonconforming claim | callback remains token-policy failure; separate readback identifies drift |

No public outcome is added, and `False` is not collapsed into exception. The
password flag means only that `pwd` appears among methods completed for the
provider session; it proves neither fresh authentication, MFA, nor privileged
operator step-up.

## 13. Tenant topology and region gate

T1 requires one isolated development tenant, one staging tenant, and one
production tenant. Each has a distinct issuer, application/client ID, client
secret, Database Connection ID/name, user population, Action deployment and
binding, email-provider configuration, callback/logout origins, test users, and
provider logs. Tenants, users, and local issuer-plus-subject rows are not shared
or copied across environments; production users never serve as test users.

The deployment literals `<tenant-name>` and `<region>` are explicitly
unresolved. They are not configured values. Tenant naming must not derive from a
transient branch or worktree. Region and name require business, privacy/legal,
security, and operations approval before creation. Region selection additionally
requires primary-user geography, data-residency, plan/contract, latency, and
mainland-China/Hong-Kong reachability evidence. Public-cloud region choices are
dated provider observations, not a selection by G17T.

## 14. Custom-domain issuer

I1 requires one production custom-domain issuer before the first production
account. Production must not create real users under the canonical tenant issuer
and migrate later, mix canonical and custom domain families inside an
authorization-code flow, or link resulting identities by email.

Auth0 documents that token issuer depends on the domain used for the flow. GMI's
external identity key is exact issuer plus subject, so an issuer change changes
identity authority. Before any production account, readiness must prove owned
domain, DNS, custom-domain verification, TLS, discovery, authorization/token/JWKS
endpoints, issuer, Action namespace, callback origins, and sanitized readback.
Development and staging may use their isolated canonical tenant issuers. Every
environment must use one domain family consistently across discovery,
authorization, token, and JWKS.

The exact production domain is represented only by the explicitly unresolved
`<GMI-controlled-domain>` literal. It is not configured by G17T and blocks
production convergence, not offline G17U implementation.

## 15. Application contract

Each tenant has one first-party, confidential, OIDC-conformant Auth0 Regular Web
Application. Its exact authentication posture is Authorization Code only,
`authorization_code` as the only grant, PKCE `S256`, token endpoint
authentication `client_secret_basic`, ID-token signing `RS256`, and scope
`openid email`. There is no custom API audience; tenant default audience and
default directory are empty; refresh tokens are disabled and not requested;
`offline_access` is forbidden.

Implicit, hybrid, `refresh_token`, `client_credentials`, password/ROPG,
`device_code`, and MFA extension grants are disabled or not granted. HS256 is
not enabled. Provider tokens enter no browser, React state, Cookie, PostgreSQL,
audit, log, or trace.

Allowed Callback URLs contain exactly:

```text
https://<environment-app-origin>/api/v1/auth/callback
```

`<environment-app-origin>` is explicitly unresolved and is not configured by
G17T. Allowed Logout URLs are empty for minimum L1, or later contain one
separately approved provider-logout return URL. Allowed Web Origins, CORS
origins, and Application Login URI are empty. Production forbids wildcard,
localhost, HTTP, IP-literal, query-bearing, fragment-bearing, and extra callback
origins. Current local/offline mode registers no callback and constructs no
Auth0 runtime.

The following requirement differences are explicit; none is silently inferred
from an Auth0 default or historical observation:

| Requirement | Current disposition | Later owner and closure | Blocks offline G17U? |
| --- | --- | --- | --- |
| 300-second ID-token lifetime | candidate requirement, not frozen or configured by original G17T or this reconciliation | tenant/application-setting decision plus exact sanitized readback before tenant live acceptance | no; it blocks tenant acceptance |
| SSO idle and absolute lifetimes | unresolved | tenant-setting decision, exact values, readback, and behavior evidence | no |
| Password-policy preset | unresolved | connection-setting decision, readback, and password-flow evidence | no |
| Brute-force, suspicious-IP, breached-password and other attack protection | settings and exact thresholds unresolved | security/tenant owner, plan-entitlement check, readback, and safe negative evidence | no |
| Tenant names, regions, residency, team ownership and commercial plan | unresolved | business, privacy/legal, security, billing, and operations approval plus readback | no; they block tenant creation/convergence |
| Production domain, permanent issuer, origin, callback and C1 namespace | unresolved placeholders only | domain/identity owner proves exact literals, DNS/TLS, namespace ownership, and environment parity | no; they block production readiness |
| Client and Database Connection identities | unresolved deployment values | tenant/IaC owner plus sanitized readback and enabled-client binding | no |
| Resend sending domain, From and Reply-To | unresolved, including whether Reply-To is absent | email owner plus DNS, template, delivery, suppression, quota and outage evidence | no |
| IaC engine/provider pins, state locking and secret-state behavior | unresolved | IaC owner selects exact compatible versions and proves encrypted remote-state behavior | no |
| Secret-manager vendor and physical paths | unresolved | operations/security owner proves access, separation, rotation and recovery | no |

The 300-second candidate is not replaced by Auth0's default, an SSO lifetime, or
GMI's local-session lifetime. It adds neither a fifth profile field nor a change
to generic JWT time policy. No seven-day value, historical password preset,
current price, or old observed software version becomes a selected setting.
Flexible Identifiers and Identifier First remain enabled; email remains unique
and required; and password authentication, verification OTP, and provider-owned
reset remain selected subject to later tenant evidence.

## 16. Database Connection and Universal Login

Each tenant has exactly one Auth0-hosted Database Connection with strategy
`auth0`, enabled for only its one GMI Regular Web Application. Custom database
and automatic migration are disabled. The exact connection name follows the GMI
1..35 subset.

The selected experience is New Universal Login with Flexible Identifiers and
Identifier First enabled. Email is the only identifier, is required at sign-up
and on profile, and remains unique; non-unique email, username, and phone are
disabled. Ordinary password sign-up/sign-in is enabled. Passkey and email, SMS,
or voice passwordless are disabled.

Public self-service signup, Verify Email, OTP verification, and provider-owned
Universal Login password reset are enabled. The email OTP verifies email; it is
not a passwordless first factor. Social, enterprise, passwordless, passkey,
Organizations, account linking, provider roles/permissions, custom database
scripts, and automatic user migration are disabled. Flexible Identifiers,
Identifier First, and OTP require development rehearsal and sanitized readback
before production.

## 17. Email and Resend

Auth0 owns verification/reset workflow state, OTP generation and validation,
timing, Universal Login screens, `email_verified`, and template rendering.
Resend owns transport, sending-domain verification, bounce/complaint signals,
and quota. GMI owns only sign-up/sign-in intent, generic no-oracle recovery
guidance, and supplemental rate/abuse control; it handles no password, OTP, or
reset token.

Development may use Auth0's built-in provider only for low-volume testing. It is
testing-only, limited to 10 messages per minute, has a fixed From address, does
not support custom templates, and carries no reliability guarantee. Staging and
production require external Resend integration. Before either is accepted,
evidence must cover
provider account ownership, a verified sending domain, SPF, DKIM, a GMI-required
DMARC monitoring policy, exact From, exact Reply-To or explicit absence,
English verification-code and password-reset templates with version/hash,
bounce/complaint ownership, and quota/alert ownership. Exact domain, From, and
Reply-To remain unresolved deployment values; no real value is recorded here.

There is no invitation email. Resend does not silently expand to export,
deletion, security, or general transactional notices; those need separate
ownership.

## 18. Secrets and explicit auth mode

Repository-safe non-secret configuration classes are authentication mode,
environment identity, Auth0 issuer and client ID, redirect URI, connection ID
and name, attestation claim name, later-approved post-logout redirect URI, and
hosted origin. Secret-only classes are the login client secret,
provisioning/Terraform Management credential, future lifecycle M2M credential,
Resend credential, transaction/PKCE/session/CSRF/auth-mutation keys, and database
credentials.

Hosted composition later requires an explicit `disabled` versus `auth0`
discriminant. A present secret never enables authentication implicitly. Current
local startup remains disabled-by-default with zero Auth0 adapter, provider
network, or PostgreSQL-auth construction and filesystem-backed 30/30 behavior.
G17T changes neither `AppSettings`, `.env.example`, nor composition. The
separate BFF contract owns exact records and environment-variable names.

## 19. IaC and drift

M5 selects Terraform or OpenTofu with the Auth0 Provider as the primary managed
surface for supported resources. Manual operations are bounded to tenant
creation, plan/team, region, DNS/custom-domain verification, write-only secret
behavior, or unsupported provider coverage. Auth0 Deploy CLI may assist a
controlled export/readback; it is not a second writer. General custom Management
API provisioning scripts are not selected.

Future managed artifact classes include tenant settings, Regular Web
Application, client authentication, Database Connection and enabled-client
binding, Action source/deployment/trigger binding, email provider/templates,
attack protection, later-selected log streams, safely supported custom-domain
declaration, non-secret environment values, sanitized readback schema, drift
verifier, and runbooks. G17T creates none.

The [Auth0 Terraform Provider](https://registry.terraform.io/providers/auth0/auth0/latest/docs)
version observed on 2026-09-05 was **1.56.0**. That is a dated observation, not
`latest` authority or a future pin. The future IaC slice must commit exact
provider and Terraform-or-OpenTofu engine versions after compatibility review;
open or `latest` constraints are forbidden.

[Terraform sensitive values](https://developer.hashicorp.com/terraform/language/manage-sensitive-data)
are not equivalent to state exclusion. The current documented
[`auth0_client_credentials.client_secret_wo`](https://registry.terraform.io/providers/auth0/auth0/latest/docs/resources/client_credentials)
behavior requires Terraform 1.11 or later. A
[write-only attribute](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/write-only)
may be trusted only with the selected exact
engine/provider combination and acceptance evidence. OpenTofu write-only
equivalence is unresolved until separately verified. Otherwise secrets must be
injected outside normal state or use a separately reviewed encrypted-state
boundary. Claims that state excludes secrets require evidence.

Operations require encrypted remote state, strict access, no persistent local
production state, redacted plans/CI, import-before-management, non-destructive
drift plans, sanitized readback, managed/manual/unsupported classification,
break-glass records, and repository reconciliation before the next apply.
Unaudited production Dashboard mutation is forbidden.

## 20. Client-secret rotation

S1 permits one immutable `OidcTokenClientCredential` and one authorization code
to at most one token-endpoint POST. There is no second-secret retry,
`invalid_client` fallback, or generic multi-secret adapter.

Rotation quiesces new sign-up/sign-in initiation while existing local sessions
continue, stops new OIDC attempts, waits past the eight-minute attempt lifetime,
drains in-flight callback/token work, and stops those workers. Operations then
rotate the provider secret, store a new secret-manager version, observe the
documented propagation window, construct one new immutable credential and
adapter, run configuration plus discovery/JWKS readiness, and perform one new
controlled canary with one token POST maximum. Initiation resumes only after
success.

Discovery/JWKS readiness does not prove client-secret correctness. A canary
`invalid_client` returns to quiescence, never retries the same code or another
secret, and creates a new attempt only after operator correction. Current
provider-neutral code remains unchanged.

## 21. Logout and lifecycle

L1 makes local GMI session revocation and GMI session-Cookie clearing mandatory.
Auth0 provider-session logout is optional, preferred when mature, and separately
gated. Current validated discovery metadata and composition do not expose a full
`end_session_endpoint` or provider-logout surface. A future `/oidc/logout`
direction is neither callable current runtime nor a G17U deliverable. Legacy
`/v2/logout`, federated logout, and Back-Channel Logout as a v1.0 minimum are
excluded.

Order is local revocation commit, Cookie clear, clean signed-out state, then an
optional provider logout. Provider failure cannot restore the local session.
The GMI token never goes to Auth0; a raw ID token is not retained merely for
logout; and `sid` is not added to minimum persistence.

A later provider option must first freeze metadata/endpoint ownership, return
URI/state, behavior without `id_token_hint`, UX, and live acceptance. If selected,
it uses OIDC `/oidc/logout`, supplies `client_id`, one exact preregistered
`post_logout_redirect_uri`, and one-use state, and live-tests possible consent
behavior without `id_token_hint` or `logout_hint`. It does not retain a raw ID
token merely for logout, add `sid`, or reopen the generic OIDC core. Back-Channel
Logout remains post-v1.0 or separately gated because it requires entitlement,
public HTTPS callback, durable `sid` mapping, Cookie-independent lookup,
logout-token JWT validation, a new endpoint/schema/runtime, and eventual
consistency handling.

Ordinary sign-up/sign-in/callback makes zero Management API calls. Future block,
delete, and export use a separate lifecycle adapter; future logs/streams are
asynchronous observability inputs, not real-time sign-in authority; AuthDB-4 is
future local lifecycle authority. Any lifecycle adapter needs a separate M2M
application and least-privilege secret/scopes, bounded token ownership,
rate-limit handling, idempotency/reconciliation, and safe audit. Its tokens enter
no browser, Cookie, PostgreSQL, report, Project Record, audit, log, or trace.

## 22. Live acceptance

Eight future evidence classes remain separate:

1. **Offline G17U profile acceptance:** pure unit tests for validation, exact A1
   order and forbidden inputs, exact claim matrix, SSO semantics, redaction, and
   no tenant or credential.
2. **MockTransport protocol-profile acceptance:** Auth0-shaped synthetic
   discovery/JWKS/token data, synthetic RSA/claim, one Basic-authenticated token
   POST, RS256, one unknown-key refresh, failure outcomes, no live provider, and
   no generic-core change.
3. **Action static acceptance:** exact client/connection/strategy/verified-email/
   `pwd`/organization checks, generic denial, exact ID-token claim, no side
   effects, source hash, and trigger-binding identity.
4. **Sanitized tenant readback:** environment and region, domain/custom-domain
   state, safe client identity, application type, grants/auth/signing, URL sets,
   connection and enabled-client binding, identifier/auth/signup settings,
   lifetime/SSO/password/attack-protection disposition, Action hash/binding,
   email-provider type, and closed attack-protection states; no secret or PII.
5. **Live development acceptance:** sign-up selection and existing-SSO behavior,
   OTP, first activation, existing-user and SSO sign-in, reset, lawful/denied/
   missing claims, no-custom-audience claim delivery, cancellation, unknown-key
   refresh, and no token leakage. Before BFF this is provider-only through the
   separately approved harness described below.
6. **Live staging acceptance:** two explicit sub-stages preserve one evidence
   class without creating a dependency cycle:
   - **6a pre-BFF provider-only staging readiness:** reproducible IaC, sanitized
     readback and drift; connection/Action/no-audience claim; signup/OTP/reset/
     SSO provider behavior; Resend delivery/templates/outage; separately
     approved provider-secret rotation rehearsal; and acceptance-harness adapter
     lifecycle. It does not claim BFF lifespan, React UX, application-session
     Cookie transport, or browser CSRF acceptance.
   - **6b post-BFF browser/Cookie/CSRF acceptance:** actual BFF/browser Cookie,
     CSRF, session recovery, logout, rotation, inventory, and revocation
     end-to-end behavior. It is evidence after BFF implementation, never a
     prerequisite for that same implementation.
7. **Production pre-account readiness:** approved region/name/plan, custom
   domain and DNS/TLS, consistent issuer/endpoints, exact callback and Action
   namespace, Resend, secret manager, drift-clean monitoring/runbooks, and zero
   production users.
8. **Production controlled smoke:** one dedicated non-personal production test
   account, the custom-domain issuer, and a complete signup/sign-in/session/
   logout flow with sanitized evidence only.

G17T runs none of these provider/live classes and records no secret or user PII.

Pre-BFF signup, claim, and activation evidence has one future owner: a separately
approved, non-production controlled HTTPS callback acceptance harness. It must
reuse accepted Runtime 1–4 and G17U; use the exact approved development/staging
client and callback; preserve state, nonce, PKCE, browser correlation, and one
code to at most one token POST; and make provider calls outside PostgreSQL
transactions. First activation, if needed, uses a separately approved
development/task-owned database with the current migration/security foundation.
Credentials, codes, and tokens stay only in necessary controlled memory; stored
evidence is limited to approved sanitized outcomes, counts, and readback. The
harness requires explicit rejection, cleanup, and data-lifecycle contracts. It
is not a temporary user-facing BFF, is not wired into current `create_app()`, and
does not change 30/30. Its browser correlation transport does not prove the
future application-session Cookie/CSRF transport. Paths, hosting, resources,
credentials, budgets, callbacks, live permission, and cleanup remain separately
approved; G17T creates no harness or user and performs no activation.

## 23. Future G17U acceptance

`backend/tests/unit/test_auth0_profile.py` owns the exact module `__all__`, three
public names, dataclass field order/frozen/slots/redacted/nonserializable
behavior, absence of secret fields, all configuration bounds, 35-versus-128
distinction, lexical namespace validation, unavailable propagation, all five
failure classes, available-result exact-type and field revalidation, exact
tuple-of-pairs/eight-value requirement, actual scope-tuple-to-wire mapping,
endpoint and bare-delimiter rejection, predecorated-input rejection, client
parity, same-client cross-attempt state/nonce/challenge/redirect negatives, both
A1 orders, the forbidden matrix, decorated 4096-boundary overflow, encoding,
immutability, exact deeply frozen C1 child matrix and outcomes, SSO semantics,
value-free failures, package non-export, and zero dependency/network/
configuration access.

`backend/tests/integration/test_auth0_protocol_profile.py` combines the current
`OidcProviderProtocolAdapter`, current metadata/JWKS/token core, profile
decoration and claim policy, `httpx.MockTransport`, synthetic RSA, and synthetic
Action claim. It covers both intents and order, one `client_secret_basic` token
POST, RS256, valid/missing/extra/wrong-version/wrong-ID/wrong-strategy/wrong-bool
claims, bool/`1.0` version rejection, policy `False`/exception/non-bool and
construction ownership, provider denial/outage, one unknown-key refresh, exact
`openid email` with no custom audience, zero UserInfo, zero refresh token, zero
live provider, and zero generic-source change. The later Action static matrix
separately covers absent/`undefined` organization and all present malformed or
object denial cases.

G17U performs no Action deployment, tenant creation, configuration mutation,
real login, BFF route, Cookie serialization, or database operation.

## 24. Tenant convergence and BFF entry conditions

Later separately approved convergence may need multiple slices for exact
IaC/provider pins, environment-value schemas, application, connection, Action
source/tests/deployment/binding, email provider/templates, custom domain,
readback verifier, drift checks, runbooks, and development/staging/production
evidence. G17T assigns no post-G17U phase number and creates none of these.
Offline G17U may precede tenant creation; tenant creation is not the immediate
G17T successor.

A separately approved exact FastAPI BFF contract remains required. Offline
contract/implementation/unit/integration and React work may begin from accepted
G17U/Action/Runtime/SessionSvc interfaces, synthetic settings and an explicit
failure taxonomy without W8 or real tenant convergence. Actual development/
staging configuration readback and provider-only signup/sign-in/C1/mail 6a
remain required for real integration acceptance. Post-composition 6b requires
the implemented BFF/React and accepted target, not its own prior completion.
W8 permanent production region/plan/domain/issuer and zero-user readiness gates
production cutover/account admission. A controlled production smoke still needs
separate approval; no production account may shortcut that pre-account gate.

That later contract owns explicit auth configuration, lifespan and adapter/cache
close, Session families, health/readiness, initiation/callback routes,
transaction and session Cookies, clean redirects and headers, Origin/Referer/
Fetch Metadata, CSRF bootstrap, local logout, session rotation/inventory/
revocation, limits, safe errors, and route/capability arithmetic. Nine candidate
operations would make 39 from the current 30, but 39/39 is not frozen because
readiness, capability counting, and later lifecycle routes are unresolved.
Existing local sessions must remain usable during Auth0 outage when PostgreSQL
and local keys are available. The non-final candidate route set remains:

```text
POST   /api/v1/auth/sign-up
POST   /api/v1/auth/sign-in
GET    /api/v1/auth/callback
GET    /api/v1/session
GET    /api/v1/session/csrf
POST   /api/v1/auth/logout
GET    /api/v1/sessions
DELETE /api/v1/sessions/{session_id}
POST   /api/v1/sessions/revoke-all
```

The documentation dependency cycle is resolved by the provider-only versus
post-BFF split above. That does not mean any of its offline, tenant, provider,
harness, BFF, browser, Cookie, or CSRF evidence has been executed or accepted by
this docs-only reconciliation.

## 25. Current application/database preservation

G17T changes zero Python, tests, dependencies, settings, `.env` template, IaC,
Action, provider resource, storage, migration, database object, API, frontend,
or WebExtension path. It performs zero provider or live request. Runtime 1–4
remain implemented and accepted but uncomposed and not user-facing; Auth0 and
the BFF remain unimplemented.

The application remains filesystem-backed at exact 30/30; the database remains
`g16v0011` with the inventory in Section 4; the package remains 28 ordered
authentication exports and five equality owners; fixed `v0.9` is unchanged.

## 26. Full v1.0 roadmap and estimates

The target remains **Bounded Hosted Research Workspace v1.0** under **Model H —
Privately Hosted Individual-Account v1.0**. The 2026-09-10
[G17AK](contracts/reports/phase_6g_g17ak_v1_report_only_cutover.md) contraction selects only the
automatic-report/account loop. It removes Project PG and Project-only migration
from the launch path; it changes no OIDC/C1, secret/session, transaction or actual-
provider contract. Default local API is 16/16; explicit local legacy is 30/30.
The register below distinguishes
closed-with-retained-limitation, unresolved decision, unimplemented requirement,
and unverified acceptance. A retained historical limitation is not automatically
a new blocker, and an accepted limitation is not represented as repaired.

| Workstream | Current state | Governing authority | Hard dependency | Next decision | Required evidence | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- |
| A. G17T/G17U | This reconciliation addresses reviewed docs findings; G17U reserved, unapproved, unimplemented, not started | G17T and current source | accepted reconciliation and separate approval | approve or reject exact three-path G17U offline slice; later independent closure review | exact signature/caller/parity/failure/C1 matrices, zero generic mutation, static acceptance | G17U approval and acceptance |
| B. Tenant topology and literals | unresolved decisions and unverified acceptance | G15, G16H, G17T T1/I1 | business/privacy/legal/security/operations ownership | three tenant names, ownership, regions, residency, plan/entitlement; CN/HK/global reachability; production issuer/domain/callback/namespace; TTL/SSO/password/attack settings | approvals, dated reachability/entitlement evidence, sanitized readback, DNS/TLS and zero-user production readiness | tenant/live convergence |
| C. Action, email, IaC and secrets | unimplemented requirements and unverified acceptance | G17T C1/M5/S1 plus G17R normalizer and G17S handoff | exact tenant/profile values and separately approved provider work | Action/static/deploy/binding/drift/no-audience proof; Resend DNS/templates/bounce/complaint/suppression/quota/outage; IaC pins/coverage/state/locking/write-only/manual reconciliation; secret manager and key separation | source/hash/static fixtures, sanitized readback, live claim/denial, IaC drift/import/export, approved rotation, normalizer parity, mutation-epoch rotation/retention/emergency removal | provider-only 6a and operations readiness |
| D. FastAPI BFF | unapproved, unimplemented, not started | G16H and future separate BFF freeze | accepted G17U/Action/service interfaces and synthetic config for offline work; actual target/6a for live acceptance; W8 for production activation | exact `disabled\|auth0` configuration, no-I/O local preservation, lifespan/cache close, four Session families, pre-session abuse/same-origin, initiation/callback/Cookies/303/headers/CSRF, session transport, limits/readiness/outage | contract matrix, offline/runtime integration, process lifecycle, safe-failure evidence | BFF freeze/runtime and 6b |
| E. React account/session UX | unimplemented requirement | G15 and future BFF/React slices | accepted BFF routes and transport | signup/signin/verification/recovery/session/CSRF/logout/inventory/lifecycle UX | accessibility, 200% zoom, Chrome/Edge, failure recovery and native-download evidence | Gate 3 and 6b |
| F. AuthDB-4 and account lifecycle | unimplemented requirement | G16H and successor database contracts | provider-event and operator contracts | authenticity/dedupe/replay/out-of-order; lifecycle M2M; block/unblock/export/delete reconciliation; operator enrollment/MFA/fresh step-up/recovery/registration breaker; 30-day deletion grace and restricted cancellation; revocation/finalization/tombstones/re-registration/cross-domain executor; audit retention/minimization/purge; usage/quota/cost | real-PostgreSQL cross-user/replay/concurrency/cleanup, provider event verification, lifecycle reconciliation and retention proof | Gate 3 and cross-domain convergence |
| G. Report PostgreSQL application composition | G17AI/G17AJ internal storage/publication delivered; application uncomposed | G16A, G17AI/G17AJ, G17AK | accepted owner/session and report repository/UoW contracts | BFF/service owner binding and Report History composition | canonical Markdown/JSON `BYTEA`; bytes/count/hash/media/schema/family/owner/ID/time; per-user latest five; v1 readability/v2 writes; same-scope lineage; deletion; replay/conflict/reconciliation; atomic publication; provider/model outside transactions; no raw retention; cross-user isolation | report/account data convergence |
| H. Report History filesystem migration | unimplemented requirement; no Project migration scheduled | G16A migration architecture and G17AK | accepted report persistence/lifecycle and explicit bootstrap-owner mapping; no Project PG predecessor | inventory, plan, stage, verify, activate, cutover and rollback | copy-before-cutover/backup; stable IDs/hashes/bytes/lineage; idempotent batches; quarantine; no invented values or in-place v1 rewrite; legacy roots read-only; bounded dual-read/write; first accepted migration preserves source filesystem; Manual Intake draft remains local; owner-safe export/status/expiry; deletion/backup non-secure-erase disclosure | Gate 3 migration/rollback |
| I. Selected source portfolio | OpenCritic, IsThereAnyDeal and Gamalytic remain conditional/unimplemented | G15 | separate source-method/legal approval per source | evaluate in order OpenCritic, IsThereAnyDeal, Gamalytic | identity/platform/edition, legal/commercial/attribution, cache/retention/export/deletion, cost/rate/quota/exit, fixture/live gates, bounded partial/unavailable, family/version, Source→Fact→Claim, no fallback/substitution | at least one accepted source for minimum; all three for preferred |
| J. Hosted operations | unresolved and unimplemented | G15 and G16A | deployment model, managed PostgreSQL and exact secrets/domain decisions | hosting/runtime/region/budget; TLS/pools/roles/migration owner; Host/CORS/egress; logs/metrics/traces/alerts; quotas/abuse/cost; backup/PITR/export/isolated restore; RPO/RTO/retention/drills/incident/exit; WebExtension go/no-go; worker/queue only by separate decision | artifact parity, recovery drills, portable export, isolated restore and operational runbooks | Gate 3 and hosted readiness |
| K. Product/release convergence | G12.1–G12.5 closed; G14.2 closed with retained limitations | G12, G14.2 and G15 | accepted account/data/source/operations tracks | preserve seven report families, evidence inspection, explicit selection/no truth winner and exact saved-scope continuity; disposition Vite advisory without weakening warnings; schema/API/artifact compatibility | Gate-1 limitations, native Windows download, formative usability/failure recovery and complete final matrices | Gates 2–6 |

Minimum v1.0 includes verified-email accounts; accepted Auth0 profile and tenant;
BFF opaque session and CSRF/same-origin enforcement; React account and recovery
UX; operator MFA and controlled lifecycle; AuthDB-4; PostgreSQL Report History;
applicable report filesystem migration and rollback; export/deletion;
quota/rate/abuse/audit; hosted security, observability and recovery; at least one
new source dimension through all gates; formative testing; and Gates 2–6.

Legacy Manual/Custom/Structured Review/analyst decisions/Project Records remain
engineering compatibility only, not selected for hosted v1.0. Their Project PG,
cloud continuity and exclusive migration are not scheduled. New need evidence and
approval are required for reintroduction. Actual held legacy data still requires
custody/export/delete disposition; no nonexistent hosted Project adapter is a
launch prerequisite.

Preferred scope keeps all three selected sources independently accepted, mature
optional provider logout, maturity beyond minimum for keys/outages/UX/operations,
and hosted WebExtension only if separately accepted. Minimum-required rotation,
security and restore behavior is not demoted to optional.

Post-v1.0 or separately gated scope remains organizations, teams, shared
workspaces, billing, social/enterprise/linked identities, ordinary-user MFA
unless later selected, Back-Channel Logout, local-cloud sync or offline accounts,
general crawling/arbitrary-URL and more source families, bilingual UI/report
switching, browser-store distribution, and object storage or large artifacts
without separate justification. Email-based automatic linking or merging remains
forbidden.

Language policy is unchanged: UI and report prose are English; identity/profile
metadata may be English or Simplified Chinese; Steam reviews are English plus
Simplified Chinese. Review language is not nationality, geography, or market
representation.

The authentication critical path is Section 6's corrected D2 sequence. Parallel
tracks remain:

```text
G17AK report-only entry → accepted-interface offline BFF → React accounts
→ owner-bound Report History composition
AuthDB-4 + Report History PG
→ canonical artifacts and owner isolation
→ migration/cutover/rollback
→ cross-domain export/deletion

source-specific method/legal work
→ each separately approved runtime/offline/live acceptance

hosting/managed PostgreSQL/secrets/domain
→ deployment/TLS/egress/quotas/observability
→ backup/PITR/isolated restore/recovery drills

account + data + source + operations convergence
→ formative usability and failure recovery
→ Gates 2–6
```

Parallel eligibility is not current implementation approval.

The gate matrix remains exact:

- **Gate 1:** G14.2 is Closed with **Overall Mixed / Narrow — accepted with
  retained bounded limitations**. It is not upgraded to a clean Pass and is not
  automatically reopened.
- **Gate 2:** mandatory, not approved, not started; at least three
  non-developer participants and at least four games in total. Developer,
  Codex, or ChatGPT proxies do not count.
- **Gate 3:** security, dependencies, licences, vulnerabilities and Vite
  disposition; auth/Cookie/CSRF/RLS/cross-user/operator isolation; Windows,
  Chrome, Edge, accessibility and native download; PostgreSQL-from-zero,
  migration/rollback, backup/PITR/restore and artifact parity; export/deletion,
  source legal/live/cost/quota and incident runbooks.
- **Gate 4:** separate repository-visibility decision; private hosting does not
  decide repository visibility.
- **Gate 5:** exact `main` SHA/tree; final hosted/IdP/PostgreSQL/migration/source/
  support matrices; API/schema, security, user, legal, live and restore evidence;
  artifact hashes; upgrade/migration/rollback notes; known limitations; and a
  tag/Release proposal.
- **Gate 6:** an independent Release-qualified executable contract is required
  before any tag, Release, asset, or Release readback action.

Gates 2–6 are neither executed nor closed here.

The inherited starting-G17T values are **Historical pre-contraction estimate /
not recalculated / not a current remaining-work countdown**. They are not a
calendar schedule or a new savings estimate:

| Estimate | Inherited range |
| --- | ---: |
| Minimum gross | 34–61 |
| Preferred gross | 41–72 |
| Minimum critical depth | 14–24 |
| Preferred critical depth | 16–27 |
| Minimum parallelizable equivalents | 20–37 |
| Preferred parallelizable equivalents | 25–45 |
| Authentication minimum | 9–14 |
| Authentication preferred | 11–17 |
| AuthDB-4 | 4–7 |
| Complete database/data persistence before hosted recovery | 11–18 |
| Database plus managed PostgreSQL/backup/PITR/restore | 13–22 |

This docs-only reconciliation is an additional material delivery but does not
decrement the implementation backlog, re-add completed G17Q/G17R/G17S/G17T, or
count the two earlier corrections as future work. The 11–18 range already uses
the current complete-database/data-persistence definition; AuthDB-4's 4–7 is not
added again. Gross, critical, parallel and component ranges must not be summed.
Without an owner-level WBS these remain planning ranges, not fabricated exact
deduplication.

## 27. Documentation acceptance and delivery

The original Section 27 two-commit/two-push description was its planned delivery
shape, not the complete historical ledger. The delivered original G17T chain is:

| Commit | Tree | Sole parent | Title | Exact scope/statistics |
| --- | --- | --- | --- | --- |
| `c8e0fdfa07b6b7385dac54c598413a2d474eeca1` | `01aa78da98e8945566221795535ab56517e62b1b` | `41b52db45c4fc5482a6a7bd41e4ddfebbcc5fe07` | `docs: freeze Auth0 hosted authentication contract` | 14 Markdown paths, one new; 1,033 additions, 10 deletions |
| `964ba07fa9f9ed0d249b2dd359ab8e8ab3af5f93` | `a4ecae946d49c7029c09b3bfff63050176c7e153` | `c8e0fdfa07b6b7385dac54c598413a2d474eeca1` | `docs: correct G17S tree in G17T authority` | G17T authority only; 1 addition, 1 deletion |
| `dd9a0f728b7f647d5202dfeca317a74b0d0e3ae3` | `0454766c199869cdfe735db41480bb8f37ef659b` | `964ba07fa9f9ed0d249b2dd359ab8e8ab3af5f93` | `docs: record Phase 6G-G17T push status` | handoff and milestone history; 248 additions, 1 deletion |
| `8d2cfcde7e3cde2bf4c1ee66a6b99977bd19b955` | `4d6af0cb434c54a82b1c58ca8c80acd8989fa2b1` | `dd9a0f728b7f647d5202dfeca317a74b0d0e3ae3` | `docs: correct G17T status summaries` | handoff and milestone history; 8 additions, 6 deletions |

The aggregate from original starting authority `41b52db45c4fc5482a6a7bd41e4ddfebbcc5fe07`
through `8d2cfcde7e3cde2bf4c1ee66a6b99977bd19b955` is 16 unique paths, all
Markdown, with 1,283 additions and 11 deletions. That aggregate is not the
original material commit's 14-path scope. Repository history records three
reported main pushes: `41b52db→c8e0fdf`, `c8e0fdf→dd9a0f7`, and
`dd9a0f7→8d2cfcd`; the second reported push included the one-path tree correction
and the status record. Git independently proves commit objects, ancestry, trees,
paths, and content; push grouping and correction-approval chronology remain
repository-recorded or execution-reported evidence.

This approved reconciliation starts exactly at
`8d2cfcde7e3cde2bf4c1ee66a6b99977bd19b955` and uses its own two-commit chain:
one three-Markdown material commit titled
`docs: reconcile G17T authentication contract`, then, only after first-push
reconciliation, one compact handoff/history status commit titled
`docs: record G17T reconciliation push status`. Both use direct fast-forward,
main-only pushes. The local-only branch is
`codex/phase-6g-g17t-docs-contract-reconciliation`; no remote feature branch,
PR, merge commit, force push, tag, Release, asset, version bump, or visibility
change is permitted. A status record never predicts its own SHA or a future
push.

Before material delivery, the reconciliation must pass exact three-existing-
Markdown scope; complete unstaged and staged diff review; UTF-8 without BOM, LF,
final newline and no trailing whitespace; heading/fence/table/inline-code/link/
fragment checks; source-to-prose, G17U contract, requirement, live-gate, delivery-
ledger and roadmap matrices; protected-path identity; privacy scan; clean
`git diff --check`; staged/worktree blob equality; exact statistics; and a fresh
moved-main guard. On 2026-09-05 the material passed those documentation/static
checks across exactly the three existing allowlisted Markdown paths, with no
new, deleted, renamed, binary, mode-changed, protected, future-G17U, runtime,
test, dependency, configuration, migration, API, frontend, or WebExtension path.
The complete unstaged diff was reviewed; the staged diff was byte-identical to
that review; and the final acceptance record was itself restaged and rechecked
before commit. No secret, token, real identity, private path, raw evidence,
provider resource value, or machine proxy endpoint was added.

Environment Setup, pip, Ruff, mypy, pytest, Offline CLI, Alembic, PostgreSQL,
Docker, FastAPI, frontend, WebExtension, browser/Chrome/download, G17U profile,
Action, tenant/resource, domain/DNS/TLS, Resend, IaC/Deploy CLI, rotation, live
OIDC/token/signup/reset/logout, BFF/Cookie/CSRF, deployment, managed PostgreSQL,
backup/PITR/restore, and Gate 2 are **OMITTED — NOT PASSED**. Historical G17S
runtime results are not G17T execution gates.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

### Historical Git-object identity correction (2026-09-06)

Starting B: [119072d7b87756e8f41fa7c7e16cdaeccde5635c](https://github.com/Josh-Gamer/game-market-intelligence-agent/commit/119072d7b87756e8f41fa7c7e16cdaeccde5635c).
Title: `docs: record G17T reconciliation push status`;
tree `c95fb453fab55c33ab4c21b47fd7cd1875213371`;
sole parent `0bc02a61b7eea1ef8043adf78bb008040446ac6d`.
The completed reconciliation `0bc02a6→119072d` remains intact.
The original four-commit span ends at `8d2cfcd`; this separately approved
identity correction continues linearly from B and does not rewrite either span.

The supplied independent web review of B confirmed the reconciliation delivery
and retained its corrected authentication semantics, but found **Valid Fail —
limited to the evidenced historical Git-object identity consistency gate.**
Those checks were reported as passed at that delivery; the subsequent
independent review found that the historical Git-object identity consistency
check had not sufficiently validated the final document.
This does not reopen G17S or accepted Runtime 1–4, or imply that all other
historical static checks were unexecuted.

This correction derives fields from actual native Git parents, cross-checks
pinned GitHub objects, and checks generated fields against final staged content.
Historical push grouping and approval chronology remain repository-recorded /
execution-reported; this approval supplies no retrospective proof of them.

The staged object/relationship checks passed; across the two ledgers, the same
checker rejected all 20 in-memory negative cases, then accepted the real content.
Raw protected-section bytes, all 776 other tracked mode/blob identities,
staged/worktree equality, Markdown structure, unique prefixes, invalid-reference
scan, diff checks and privacy review passed. These are document-identity/static
results only, not product unit tests or runtime/security/provider acceptance.

Authentication contracts, the complete roadmap, Gates and inherited estimates
are preserved. Runtime/provider/database/browser/deployment/recovery and Gate 2
remain **OMITTED — NOT PASSED**. G17U remains unapproved and unimplemented;
an independent post-delivery closure/readiness review is still required.

## 28. Next boundary

Phase 6G-G17U — Auth0 Provider Profile, Authorization Decoration, and Signed
Attestation Claim-Policy Foundation may become eligible for a separate
implementation review and approval only after successful G17T reconciliation
delivery and an independent successor closure/readiness review.

G17U implementation, tenant/application/connection/Action creation, Resend
configuration, Terraform/OpenTofu apply, FastAPI BFF, Cookie transport, React
account UX and hosted deployment remain unapproved and not started.

## Later G17U implementation relationship

[Phase 6G-G17U](contracts/identity/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md)
separately implements only the offline profile portion frozen in Sections 7–12
and 23: the exact four-field `Auth0ProviderProfileConfiguration`, synchronous
`adapt_auth0_authorization_request`, and `build_auth0_provider_claim_policy`,
with one new unit owner and one real-adapter/MockTransport protocol owner.
The module is direct-only, offline-tested, uncomposed, and not user-facing.

The supplied independent review closes the historical Git-object correction at
`d2dfc362d753cebb40952f7237341d27892c194a` only for the reviewed documentation and
identity issues. This neither erases the historical Valid Fail nor supplies
hosted authentication acceptance. Sections 1–28 and the correction record above
are preserved byte-for-byte; their G17U future/unimplemented descriptions record
that decision-time state. G17U adds no existing generic-source or package-root
export change, dependency, database, configuration, API or current 30/30 edge.

Tenant/Action/IaC/email, sanitized readback, provider-only development/staging
6a and its separately approved harness, zero-user production pre-account
readiness, the separate BFF freeze/runtime, React account UX and post-BFF 6b
remain future. G17U does not approve them. All roadmap workstreams, Gates,
minimum/preferred/post-v1.0 boundaries and inherited Section 26 estimates remain
unchanged; an independent G17U post-delivery closure review is still required.

## Later relationship — G17V tenant convergence and Action artifact freeze

[G17V](phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md)
records the supplied independent bounded offline G17U acceptance and freezes the
future Offline Post-Login Action Artifact and Contract Tests candidate, with
separate tenant/IaC/email/read-back/harness/6a/production/BFF ownership. G17V is
docs-only/planning-only and implements none of those successors. The original
Sections 1–28, historical objects/corrections and G17U relationship remain intact;
P1/A1/C1/T1/I1/S1/L1/M5/D2, all gates and inherited estimates remain authoritative.
G17U temporary cleanup was pending at handoff and assigned to the user;
completion has not been independently verified. No resource or live acceptance
is inferred from the new offline artifact contract.
