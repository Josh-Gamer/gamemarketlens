# Phase 6G-G17T — Auth0 Provider Profile and Hosted Authentication Composition Contract Freeze

## 1. Purpose, status and classification

Phase 6G-G17T is **Closed** as the docs-only/planning-only exact-contract
authority for the Auth0 provider profile and hosted-authentication composition
boundary. The selected readiness result is **Outcome A**. This slice creates no
runtime, tenant, application, connection, Action, email-provider, DNS, IaC,
dependency, configuration, API, frontend, WebExtension, storage, migration, or
database change. It performs no live provider request.

The next bounded foundation is reserved as:

> **Phase 6G-G17U — Auth0 Provider Profile, Authorization Decoration, and Signed
> Attestation Claim-Policy Foundation**

G17U is reserved only; it is not approved, implemented, or started. Tenant
convergence and the separate FastAPI BFF contract remain later work.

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
`dc985d795e8ad3652d04ee77b025d7c1a95fb1cd` and sole parent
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
latest `true`, and zero custom assets. No supported Release API was available
for an independent platform read, so those Release fields remain
repository-recorded history rather than newly verified platform state. G17T is
not Release-qualified and does not create or change a tag or Release.

## 3. G17S closure

Independent G17S closure is **Pass**. Its exact material/status identities,
linear ancestry, path scope, statistics, protected blobs, direct-module exports,
and unit/integration ownership agree with repository authority.

Source review confirms one synchronous `complete_handoff` orchestration: the
public request is normalized once; the read-only pre-auth UoW is committed and
closed before later work; one request-local clock observation selects the
current mutation epoch; one opaque application-session token is issued; and
exactly one activation or sign-in mutation runs through one later UoW. An
available database result commits, closes, and only then exposes the private
credential intent. Malformed or unavailable results, rollback/commit/close
failures, and operational exceptions return a uniform restart result without a
credential. The source contains no provider network, await, retry, Cookie,
CSRF, route, or provider-specific behavior.

Historical G17S execution evidence remains G17S evidence; G17T does not rerun or
relabel it. The preliminary-container guard is correctly interpreted as a
request-container ownership constraint: no credential escapes before successful
transaction completion and context close. No G17S correction, hardening slice,
or blocker remains.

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
- **D2:** contract, offline profile, tenant convergence, production readiness,
  separate BFF contract, then BFF runtime.

D2 is the linear sequence:

```text
G17T docs-only contract freeze
→ G17U bounded Auth0 provider-profile implementation/offline acceptance
→ separately approved tenant/Application/Connection/Action/email IaC and
  sanitized-readback work
→ development/staging live convergence
→ production custom-domain/issuer pre-account readiness
→ separate FastAPI BFF exact-contract freeze
→ BFF runtime slices
```

One broad Auth0-plus-BFF slice, tenant-first, BFF-first, a parallel provider
network/JWT stack, a new authentication library, automatic client-secret
fallback, provider logout as the minimum, and Back-Channel Logout as the minimum
are not selected.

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
provider token, user identifier, or Cookie. All invalid configuration maps to
one value-free error and no supplied value appears in repr or an exception.

`client_identity` is an exact built-in string of 1..255 UTF-8 bytes, without
surrounding whitespace, NUL, C0/C1, or DEL, and equals the environment's generic
OIDC client identity. `connection_id` is an exact built-in string of 1..128
visible ASCII characters without whitespace or controls and equals sanitized
tenant readback; GMI freezes no undocumented prefix. `connection_name` follows
Section 9. `attestation_claim_name` is an exact built-in HTTPS URL of 1..2048
UTF-8 bytes, with canonical ASCII host, no credentials, query, fragment,
non-default port, IP literal, localhost, `.local`, or Auth0/Webtask-controlled
namespace, and exact path `/claims/auth0-session-attestation`. GMI controls the
host; the constructor cannot prove that ownership, so tenant readiness must.
Fixed internal values are connection strategy `auth0` and schema version `1`.

## 8. Authorization decoration

The future signature is:

```python
def adapt_auth0_authorization_request(
    *,
    profile: Auth0ProviderProfileConfiguration,
    generic_result: OidcAuthorizationAdaptationResult,
    initiation_intent: OidcAuthorizationRequestIntent,
) -> OidcAuthorizationAdaptationResult:
    ...
```

Composition order is existing metadata validation, existing generic adaptation,
Auth0 decoration, then future BFF serialization. The profile performs no
discovery, HTTP, token exchange, JWT validation, state/nonce/PKCE construction,
secret read, or arbitrary-map acceptance. Entry requires exact types and client
identity parity. Generic unavailability propagates exactly without a redirect.
An available result must contain an exact redirect intent, an HTTPS endpoint
without query or fragment, exactly the final eight standard parameters, and no
existing provider parameter. A new result is returned; the generic object is
never mutated.

A1 order for `sign_in` is `connection`, followed by unchanged
`response_type`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce`,
`code_challenge`, and `code_challenge_method`. A1 order for `sign_up` is
`connection`, `screen_hint=signup`, `prompt=login`, then the same unchanged
eight. `connection` is profile-owned for both intents. `screen_hint` and
`prompt` are profile-owned constants for sign-up only. The standard values
remain `response_type=code`, `scope=openid email`, and
`code_challenge_method=S256`.

The ordinary output permanently forbids `login_hint`, `max_age`, `acr_values`,
`ui_locales`, `audience`, `resource`, `offline_access`, `organization`,
`invitation`, `connection_scope`, `federated`, caller-supplied `prompt`,
`screen_hint`, or `connection`, and every arbitrary provider parameter. Browser,
React, route input, and return destination control none of them. The full
authorize URL, connection value, state, nonce, PKCE challenge, and redirect-URI
query are never logged.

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

`v` is exact integer `1` and rejects bool; `connection_id` is an exact built-in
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

The Action performs no external network, npm dependency, secret read, metadata
write, role/permission assignment, account linking, email mutation, Management
API request, raw event logging, or access-token claim. Static acceptance must
prove exact source/hash/binding; live acceptance must prove denial and lawful
claim behavior. Development acceptance must also prove the claim is present
while ID-token `aud` remains the client ID under exact `openid email` scope.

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
current `OidcProviderClaimPolicy` validates the complete deeply frozen ID-token
payload and requires the namespaced claim exactly once as a frozen object with
the exact four keys, types, schema version, connection ID, strategy, and exact
true password flag. It does not duplicate signature, issuer, audience/`azp`,
time, nonce, email, verification, `at_hash`, or `c_hash` validation owned by
provider-neutral Runtime 2.

Current outcomes remain unchanged: a missing, malformed, extra, wrong-version,
or wrong-value claim makes the policy return false and maps to
`token_validation_failed`; policy construction or validator operational failure
maps to `configuration_unavailable`; Action-side denial maps to
`provider_rejected`. Tenant drift is still a token-policy failure at callback;
separate readiness/readback detects the configuration fault. No public outcome
is added.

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
gated. Legacy `/v2/logout`, federated logout, and Back-Channel Logout as a v1.0
minimum are excluded.

Order is local revocation commit, Cookie clear, clean signed-out state, then an
optional provider logout. Provider failure cannot restore the local session.
The GMI token never goes to Auth0; a raw ID token is not retained merely for
logout; and `sid` is not added to minimum persistence.

A later provider option uses OIDC `/oidc/logout`, supplies `client_id`, one exact
preregistered `post_logout_redirect_uri`, and one-use state, and live-tests the
possible consent behavior without `id_token_hint` or `logout_hint`. Back-Channel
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
   order and forbidden inputs, exact claim matrix, SSO semantics, and redaction;
   no tenant or credential.
2. **MockTransport protocol-profile acceptance:** Auth0-shaped synthetic
   discovery/JWKS/token data, synthetic RSA/claim, one Basic-authenticated token
   POST, RS256, one unknown-key refresh, failure outcomes, no live provider, and
   no generic-core change.
3. **Action static acceptance:** exact client/connection/strategy/verified-email/
   `pwd` checks, generic denial, exact ID-token claim, no side effects, source
   hash, and trigger-binding identity.
4. **Sanitized tenant readback:** environment and region, domain/custom-domain
   state, safe client identity, application type, grants/auth/signing, URL sets,
   connection and
   enabled-client binding, identifier/auth/signup settings, Action hash/binding,
   email-provider type, and closed attack-protection states; no secret or PII.
5. **Live development acceptance:** sign-up selection and existing-SSO behavior,
   OTP, first activation, existing-user and SSO sign-in, reset, lawful/denied/
   missing claims, cancellation, unknown-key refresh, and no token leakage.
6. **Live staging acceptance:** reproducible IaC and drift detection, Resend
   delivery/templates/outage, rotation rehearsal, multiprocess adapter lifecycle,
   and later BFF browser/Cookie/CSRF behavior.
7. **Production pre-account readiness:** approved region/name/plan, custom
   domain and DNS/TLS, consistent issuer/endpoints, exact callback and Action
   namespace, Resend, secret manager, drift-clean monitoring/runbooks, and zero
   production users.
8. **Production controlled smoke:** one dedicated non-personal production test
   account, the custom-domain issuer, and a complete signup/sign-in/session/
   logout flow with sanitized evidence only.

G17T runs none of these provider/live classes and records no secret or user PII.

## 23. Future G17U acceptance

`backend/tests/unit/test_auth0_profile.py` owns the exact module `__all__`, three
public names, dataclass field order/frozen/slots/redacted/nonserializable
behavior, absence of secret fields, all configuration bounds, 35-versus-128
distinction, namespace
validation, unavailable propagation, available-result revalidation, exact
generic-eight requirement, hidden-query rejection, client parity, both A1
orders, the forbidden matrix, URL bounds/encoding, immutability, exact deeply
frozen claim matrix and outcomes, SSO semantics, value-free failures, package
non-export, and zero dependency/network/configuration access.

`backend/tests/integration/test_auth0_protocol_profile.py` combines the current
`OidcProviderProtocolAdapter`, current metadata/JWKS/token core, profile
decoration and claim policy, `httpx.MockTransport`, synthetic RSA, and synthetic
Action claim. It covers both intents and order, one `client_secret_basic` token
POST, RS256, valid/missing/extra/wrong-version/wrong-ID/wrong-strategy/wrong-bool
claims, policy exception, provider denial/outage, one unknown-key refresh, zero
UserInfo, zero refresh token, zero live provider, and zero generic-source change.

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

A separate docs-only FastAPI BFF contract is mandatory. Before BFF runtime,
evidence must include accepted offline G17U, accepted Action source, sanitized
development readback, development signup/sign-in/claim acceptance, exact
issuer/client/connection/namespace/callback, and a provider-failure taxonomy.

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
Privately Hosted Individual-Account v1.0**. After G17T, the critical path is
G17U, tenant/application/connection/Action/email IaC, development/staging
convergence, production pre-account issuer readiness, separate BFF freeze and
runtime, session/CSRF/logout routes, React account/session UX, hosted
authentication acceptance, final convergence, formative testing, then Gates
2–6.

Minimum v1.0 still includes Auth0 convergence, BFF, opaque sessions and
CSRF/same-origin enforcement, React account/session UX, AuthDB-4, PostgreSQL
report/project persistence and filesystem migration, export/deletion,
quota/rate/abuse controls, hosted operations/recovery, one accepted selected
source, formative testing, and Gates 2–6. Preferred scope retains all three
selected sources, mature optional provider logout and key/outage behavior,
complete UX, operations dashboards/recovery, and WebExtension only if accepted.
Organizations, teams, billing, social/enterprise login, linked identities,
Back-Channel Logout, local/cloud sync, offline authenticated mode, general
crawling/arbitrary-URL research, other provider families, bilingual switching,
and browser-store distribution remain post-v1.0 or separately gated.

After G17T, the minimum credible gross remainder is 34–61 material slices and
the preferred remainder 41–72. Critical-path depth is 14–24 minimum and 16–27
preferred. Approximately 20–37 minimum or 25–45 preferred slice-equivalents are
parallelizable. Authentication composition accounts for approximately 9–14
minimum or 11–17 preferred slices. Unchanged database estimates are 4–7 for
AuthDB-4, 11–18 for complete v1.0 database/data persistence before hosted
recovery, and 13–22 including managed PostgreSQL plus backup/PITR/restore. These
are slice estimates, not calendar schedules.

Parallel work remains AuthDB-4, both report/project PostgreSQL families,
filesystem inventory/import/cutover, export/deletion, the three selected-source
methods, hosting/managed PostgreSQL, secrets/domain/TLS/egress/observability/
recovery, and hosted WebExtension go/no-go.

## 27. Documentation acceptance and delivery

The final material content passed the docs-only precommit checks across exactly
14 documentation paths and one new Markdown file: strict UTF-8 without BOM, LF,
final newline, no trailing whitespace, balanced fences, valid heading hierarchy,
tables, Mermaid/text blocks and relative links, official-source link review,
cross-document decision/placeholder/contradiction checks, protected-blob
identity, no rename/deletion/binary, and clean `git diff --check`. Staged mode,
blob-equality, exact statistics, worktree cleanliness, and moved-main checks are
reverified immediately before commit and recorded with the immutable material
identity in the post-first-push status correction.

Environment Setup, pip, Ruff, mypy, pytest, Offline CLI, Alembic, PostgreSQL,
Docker, FastAPI, frontend, WebExtension, browser/Chrome/download, G17U profile,
Action, tenant/resource, domain/DNS/TLS, Resend, IaC/Deploy CLI, rotation, live
OIDC/token/signup/reset/logout, BFF/Cookie/CSRF, deployment, managed PostgreSQL,
backup/PITR/restore, and Gate 2 are **OMITTED — NOT PASSED**. Historical G17S
runtime results are not G17T execution gates.

Delivery is one local-only branch, one material commit titled
`docs: freeze Auth0 hosted authentication contract`, fast-forward to local
`main`, a main-only push and native/direct/GitHub readback, then one exact
two-path status commit titled `docs: record Phase 6G-G17T push status`, a second
main-only push, and final reconciliation. No remote feature branch, PR, merge
commit, tag, or Release is created.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 28. Next boundary

Phase 6G-G17U — Auth0 Provider Profile, Authorization Decoration, and Signed
Attestation Claim-Policy Foundation may become eligible for a separate
implementation review and approval after successful G17T delivery.

G17U implementation, tenant/application/connection/Action creation, Resend
configuration, Terraform/OpenTofu apply, FastAPI BFF, Cookie transport, React
account UX and hosted deployment remain unapproved and not started.
