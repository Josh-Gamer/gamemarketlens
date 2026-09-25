# Phase 6G-G16H — Managed OIDC Provider Selection, Verified-Email Self-Registration, Opaque Session, Cookie/CSRF, and Account-Lifecycle Architecture Freeze

## 1. Classification and starting authority

Phase 6G-G16H is an explicitly approved docs-only authentication and account-
security architecture freeze. It starts from pushed `main`
`39cb6ffaed1bb28ea9b0bb2fb4fa027c12abba63`, title `docs: record Phase 6G-G16G
push status`, tree `ded8e68ab43476f2a38b496e6ecd2e8ab90086aa`, sole parent
`47e77c5207d73f83c3bcda77c79a8d8b7b8e0bac`.

G16H selects a provider and future architecture. It creates no identity-provider
tenant/application, email-provider account/domain, role, function, migration,
route, Cookie, authentication runtime, database connection, hosted deployment,
or React account experience. The current filesystem-backed product remains
exactly 30 FastAPI method/path operations and 30 health capabilities.

The terminal result is **Outcome A — Pass**. Phase 6G-G16H is Closed as a
planning freeze; every runtime node in this document remains future,
unimplemented, not approved, and not started.

## 2. Superseded stopped invite-only draft

The uncommitted invite-only draft on the existing G16H feature worktree was never
repository or product authority. Native Git proved that its branch was exactly at
the starting `main`, had no local commit, and contained only the six reported
task-owned paths. Those changes were un-staged, the five tracked files were
restored from the exact starting HEAD, and the old untracked subject was removed
before this document was written.

The obsolete path does not belong in this tree:

```text
docs/phase_6g_g16h_managed_oidc_transactional_email_provider_selection_invite_only_authentication_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
```

Nothing from that stopped draft survives merely because it had been written.

## 3. Relationship to G15 and G16A–G16G

G15 remains the overall revised-v1.0 product and operating-model authority. G16A
remains the PostgreSQL persistence, canonical-artifact, and filesystem-migration
authority. G16B–G16D implement the workspace, three-revision lineage foundation,
four account tables, repositories, safe errors, and generic UoW. G16E froze the
ownership/role/RLS architecture. G16F and G16F.1 implement database-security
runtime slice 1. G16G implements runtime slice 2 and leaves `g16g0003` as the
linear head.

G16H is subordinate to those authorities. It owns the selected managed OIDC
provider, public verified-email registration, external-identity binding, opaque
sessions, Cookie/CSRF, future authentication mutation roles/functions/tables,
account lifecycle, abuse controls, audit events, BFF sequencing, and React
account-experience plan. It changes none of the implemented database objects.

## 4. G16G closure and current-runtime preservation

G16G remains **Closed**. At G16H decision time its three pre-auth functions and
concrete read-only UoW were implemented lookup foundations, not authentication,
and `gmi.invitations` plus `gmi.preauth_resolve_invitation(bytea)` were dormant.
G16I subsequently removed that invitation table/function/Python surface from
current `g16i0004`; immutable historical migrations and exact downgrade
reconstruction retain the G16G fact without making invitation signup current.

Current FastAPI imports no PostgreSQL security composition, creates no Engine or
Session, opens no PostgreSQL connection, runs no migration, and issues no session.
Automatic Report History and Project Records remain filesystem-backed; current
React remains local and unauthenticated. G16H neither reruns nor reclaims G16G's
runtime verification as G16H evidence.

## 5. Public verified-email self-registration decision

The revised-v1.0 account direction is exactly:

```text
public verified-email self-registration

not invite-only
not anonymous access
not unverified-email access
not public operator-admin registration
not social login
not organization/team membership
not enterprise SSO
not JWT-in-SPA
```

The product reason is that a prospective user who finds a public GitHub project
or portfolio should not need a manual invitation merely to evaluate hosted GMI.
Ordinary registration therefore has no invitation exchange, resolver, row, or
fallback.

## 6. Model-H privacy/public-registration clarification

The selected product and operating-model labels remain exactly:

```text
Bounded Hosted Research Workspace v1.0
Model H — Privately Hosted Individual-Account v1.0
```

“Private” means each account's workspace and data remain owner-isolated. “Public”
means a person with a verified email may self-register without an invitation.
Repository visibility is independent and remains a Gate-4 decision. Model H is
not renamed.

## 7. Research method and authoritative sources

Research was retrieved on **2026-08-29** without provider login, tenant creation,
authenticated request, browser flow, or credential access. Protocol bodies,
standards organizations, vendor documentation, vendor legal pages, and current
vendor pricing pages are the only external authority. Pricing, quota, product
name, region, and plan statements are dated observations, not permanent
repository invariants.

| Official source | Retrieval | Gate supported | Evidence class |
| --- | --- | --- | --- |
| [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) | 2026-08-29 | issuer, subject, nonce, ID-token validation | Protocol requirement |
| [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html) | 2026-08-29 | discovery, issuer, endpoints, JWKS | Protocol requirement |
| [OAuth 2.0 Security BCP / RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) | 2026-08-29 | authorization-code, redirect, mix-up, PKCE security | Protocol requirement |
| [PKCE / RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html) | 2026-08-29 | S256 verifier/challenge | Protocol requirement |
| [NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html) | 2026-08-29 | authenticator/session risk | Government guidance |
| [OWASP Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) | 2026-08-29 | authentication, opaque sessions, CSRF | Security guidance |
| [OWASP Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), [Credential Stuffing](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html) | 2026-08-29 | recovery and abuse | Security guidance |
| [OWASP Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), [Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | 2026-08-29 | authorization and safe audit | Security guidance |
| [HTTP State Management / RFC 6265](https://www.rfc-editor.org/rfc/rfc6265.html), [6265bis draft](https://httpwg.org/http-extensions/draft-ietf-httpbis-rfc6265bis.html) | 2026-08-29 | Cookie attributes and `__Host-` prefix | Protocol/browser authority |
| [Fetch Metadata](https://www.w3.org/TR/fetch-metadata/) | 2026-08-29 | `Sec-Fetch-*` request context | Browser standard |

Material provider sources are linked in the gate tables below. Absence of public
evidence is treated as unproven, not silently converted into a capability.
For those tables the single retrieval date is 2026-08-29: feature/manual links
are **documented capability**; standards links are **protocol requirement**;
pricing links are **pricing/quota**; region, DPA, privacy and subprocessor links
are **region/privacy fact**; the Self-Service Product Schedule is **contract/
terms**; and every `U`, selection rationale, or migration limitation is explicitly
an **inference from the linked official evidence**.

## 8. Provider-selection terminal outcome

| Field | Frozen outcome |
| --- | --- |
| Terminal outcome | **Outcome A — Pass** |
| Managed OIDC product | **Auth0 Customer Identity Cloud** |
| Application type | Auth0 **Regular Web Application**; confidential FastAPI BFF client |
| Hosted experience | New Universal Login |
| Ordinary connection | One Auth0 user-store Database Connection with Flexible Identifiers |
| Ordinary methods | Email identifier + password only |
| Public registration | Enabled for the ordinary connection |
| Verification | Email required; Verify email on signup; OTP selected |
| Recovery owner | Auth0 Universal Login/password-reset workflow |
| Production mail transport | Resend through Auth0's supported provider integration; Auth0 remains workflow owner |
| GMI notification provider | Deferred — not authentication-critical; later explicit decision may reuse or replace Resend |
| Linking | Auth0 default separate identities; all linking features/extensions/actions remain disabled |
| Operator assurance | Conditional Auth0 step-up MFA; BFF validates signed `amr` contains `mfa` |
| Minimum future plan | Auth0 B2C Essentials because the 2026-08-29 plan matrix includes Pro MFA, email workflow, and one log stream |
| Runtime state | No tenant/application/domain/account/configuration exists in this slice |

## 9. Managed OIDC candidate matrix

Legend: **P** means public official evidence passes; **F** means a mandatory GMI
gate fails; **U** means the gate was not provable from current public official
evidence and therefore fails provider selection; **C** means pass with a dated
commercial/operational constraint. A provider need not have the longest feature
list; it must have the smallest secure fit for this BFF model.

| Candidate | Discovery/code | Confidential BFF/PKCE | Public email/password | Pre-auth email verification | Stable issuer+subject | No forced email link | Token stays out of SPA |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Auth0 Customer Identity Cloud | P | P | P | P | P | P | P |
| Amazon Cognito User Pools | P | P | P | P | P | P | P |
| Microsoft Entra External ID for customers | P | P | P | P | P | P | P |
| Okta Customer Identity | P | P | P | P | P | P | P |
| WorkOS AuthKit | P | P | P | P | P | **F** | P |

| Candidate | Disable/delete | Export/exit | Operator MFA evidence | Logs/events | Abuse controls | Region/privacy | Small-beta commercial fit | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Auth0 Customer Identity Cloud | P | P with password/issuer migration limit | P (`amr=mfa`) | P | P | C | C | **Selected** |
| Amazon Cognito User Pools | P | C | **U** for the exact BFF assurance proof | P | P | C | C | Not selected; mandatory operator-assurance evidence unresolved |
| Microsoft Entra External ID | P | C | P | P | P | C | C | Not selected; explicit local-account verified-email claim authority unresolved |
| Okta Customer Identity | P | C | P | P | P | C | **F** for the documented production base commitment | Not selected |
| WorkOS AuthKit | P | C | P | P | P | C | C | **Failed**: email is an automatic identity-link key |

The complete mandatory-gate disposition is:

| Mandatory gate | Auth0 | Cognito | Entra External ID | Okta CI | WorkOS AuthKit |
| --- | --- | --- | --- | --- | --- |
| OIDC discovery/stable issuer/JWKS/code | P | P | P | P | P |
| Confidential server-side web application | P | P | P | P | P |
| Authorization Code + PKCE S256 | P | P | P | P | P |
| Public email/password signup | P | P | P | P | P |
| Verification before GMI authentication | P | P | P | P | P |
| Provider-owned password recovery | P | P | P | P | P |
| Email/password-only configuration | P | P | P | P | P |
| Stable issuer-scoped subject | P | P | P | P | P |
| Verified-email output authority | P | P | **U** | P | P |
| No forced email auto-link | P | P | P | P | **F** |
| Tokens can remain inside BFF | P | P | P | P | P |
| Exact callback validation | P | P | P | P | P |
| Documented JWKS rotation | P | P | P | P | P |
| Provider account disable/block | P | P | P | P | P |
| Provider account deletion | P | P | P | P | P |
| Export/migration-away path | C | C | C | C | C |
| Operator-only MFA/step-up enforcement | P | P | P | P | P |
| Trustworthy BFF MFA evidence | P | **U** | P | P | P |
| Authentication/security logs | P | P | P | P | P |
| Lifecycle/security event path | C | C | C | C | C |
| Documented region/data-residency facts | C | P | C | C | C |
| Privacy/DPA/subprocessor authority | P | P | P | P | P |
| Public hosted-customer use permitted | P | P | P | P | P |
| Small-public-beta cost/quota fit | C | C | C | **F** | C |
| Brute-force/spraying/bot controls | P | P | P | P | P |
| Optional custom domain | P | P | P | P | P |
| Organizations/teams not mandatory | P | P | P | P | P |
| Operator signup can remain private | P | P | P | P | P |
| Terminal decision | **Selected** | Not selected: MFA evidence U | Not selected: verified-email authority U | Not selected: commercial F | Failed: auto-link F |

The candidate facts come from current official documentation: [Auth0 Regular Web
Apps](https://auth0.com/docs/get-started/architecture-scenarios/sso-for-regular-web-apps/part-1),
[Auth0 database connections](https://auth0.com/docs/authenticate/database-connections),
[Amazon Cognito signup/confirmation](https://docs.aws.amazon.com/cognito/latest/developerguide/signing-up-users-in-your-app.html),
[Cognito app clients](https://docs.aws.amazon.com/cognito/latest/developerguide/user-pool-settings-client-apps.html),
[Entra External ID user flows](https://learn.microsoft.com/en-us/entra/external-id/customers/how-to-user-flow-sign-up-sign-in-customers),
[Entra customer authentication methods](https://learn.microsoft.com/en-us/entra/external-id/customers/concept-authentication-methods-customers),
[Okta self-service registration](https://developer.okta.com/docs/concepts/self-service-registration/),
[Okta identity-provider linking](https://developer.okta.com/docs/concepts/identity-providers/),
and [WorkOS identity linking](https://workos.com/docs/authkit/identity-linking). WorkOS
documents email as its unique source of truth and automatic linking key, which
directly conflicts with GMI's hard gate. Okta's [current pricing](https://www.okta.com/pricing/)
is a dated commercial observation, not a permanent price assertion.

## 10. Selected provider and exact hard gates

| Mandatory gate | Auth0 decision and official authority |
| --- | --- |
| Standards/discovery/JWKS/code | Pass — [Regular Web App](https://auth0.com/docs/get-started/architecture-scenarios/sso-for-regular-web-apps/part-1) and [signing-key rotation](https://auth0.com/docs/get-started/tenant-settings/signing-keys/rotate-signing-keys) |
| Confidential BFF + PKCE | Pass — [authorization-code endpoint](https://auth0.com/docs/api/authentication/authorization-code-flow/authorize-application) supports code flow, state, nonce, and PKCE |
| Public email/password signup | Pass — [connection settings](https://auth0.com/docs/authenticate/connection-settings-best-practices) document self-service signup control |
| Verification before profile completion | Pass — [Verify Email Address Before Signup Completes](https://support.auth0.com/center/s/article/Verify-email-address-before-signup-completes) and [Flexible Identifiers](https://auth0.com/docs/authenticate/database-connections/activate-and-configure-attributes-for-flexible-identifiers) |
| Password recovery | Pass — [password change/reset](https://auth0.com/docs/authenticate/database-connections/password-change) through Universal Login |
| Email/password only | Pass — connections are application-enabled explicitly; all non-database connections remain disabled |
| Issuer+subject and verified-email claim | Pass — OIDC ID-token validation plus Auth0's documented [normalized user profile](https://auth0.com/docs/manage-users/user-accounts/user-profiles/user-profile-structure) `email_verified` field |
| No email automatic linking | Pass — [User Account Linking](https://auth0.com/docs/manage-users/user-accounts/user-account-linking) says identities are separate by default and profiles are not automatically merged |
| Callback/key rotation | Pass — exact ID-token validation and documented current/next/previous JWKS rotation |
| Disable/delete/export | Pass with exit limits — [block users](https://auth0.com/docs/manage-users/user-accounts/block-and-unblock-users), [Management API user management](https://auth0.com/docs/manage-users/user-accounts/manage-users-using-the-management-api), [user export](https://support.auth0.com/center/s/article/User-Export-Get-users) |
| Operator MFA assurance | Pass — [step-up authentication](https://auth0.com/docs/secure/multi-factor-authentication/step-up-authentication/configure-step-up-authentication-for-web-apps) documents signature/issuer/audience/expiry validation and `amr=mfa` |
| Logs/lifecycle | Pass with at-least-once limitation — [log streams](https://auth0.com/docs/customize/log-streams) and [log events](https://auth0.com/docs/deploy-monitor/logs/log-event-filters) |
| Abuse controls | Pass as supplement — [Attack Protection](https://auth0.com/docs/secure/attack-protection) documents bot, brute-force, suspicious-IP, and breached-password controls |
| Region/privacy/DPA | Pass with pre-tenant region choice — [tenant regions](https://auth0.com/docs/get-started/auth0-overview/create-tenants), [data processing](https://auth0.com/docs/secure/data-privacy-and-compliance/data-processing), [DPA availability](https://support.auth0.com/center/s/article/DPA), and the current [Okta/Auth0 subprocessor list](https://www.okta.com/legal/trustandcompliance/subprocessors/) |
| Commercial fit | Pass as a dated beta hypothesis — [Auth0 pricing](https://auth0.com/pricing) showed B2C Essentials at USD 35/month for up to 500 MAU on 2026-08-29, including Pro MFA, email workflow, and one log stream; the [Auth0 Self-Service Product Schedule](https://www.okta.com/content/dam/okta---digital/en_us/legal/okta-auth0-self-service-PSS.pdf) governs self-service commercial use; Free is not the selected production plan; all terms must be rechecked before procurement |
| Custom domain/no organizations | Custom domain optional; Organizations are unused and no product dependency |
| No public operator signup | GMI role is never provider-assigned; operator step-up follows internal-role resolution |

## 11. Selected provider future configuration

The future tenant profile is deliberately narrow:

```text
one ordinary customer-facing Auth0 Regular Web Application
one ordinary Auth0 user-store Database Connection
New Universal Login
Flexible Identifiers
email is the only identifier and is required
password enabled for signup and login
public self-service signup enabled
Verify email on signup enabled
email verification method = OTP
password reset enabled
non-unique email disabled
social, enterprise, passwordless and passkey methods disabled
Organizations, provider roles and account-linking features unused
```

The React application never collects a password. Universal Login owns signup,
password, verification, reset, and MFA screens. The BFF owns authorization
initiation, state/nonce/PKCE, callback/token validation, GMI activation, GMI
authorization, GMI Cookie, and GMI logout. The BFF requests only `openid email`;
ordinary authentication retains no Auth0 access or refresh token after the
validated callback. A future Management API adapter uses separate server-owned
client credentials.

Operator MFA uses Auth0 conditional step-up in the same confidential application.
After exact issuer+subject resolution proves `users.role=operator_admin`, the BFF
starts a fresh step-up transaction; an Auth0 Action forces MFA. The callback must
contain a freshly issued, signed ID token whose `amr` includes `mfa` and whose
`auth_time` is no older than five minutes. The MFA evidence is authentication
assurance only. `gmi.users.role` remains the sole authorization authority, so a
self-registered user who completes MFA is still not an operator.

## 12. Secondary transactional-email status

Auth0 owns verification and password-reset workflow state. Auth0's [SMTP Email
Provider Overview](https://auth0.com/docs/customize/email/smtp-email-providers)
states that its built-in provider is not for production and lists Resend as a
supported direct integration. Therefore the future production authentication
profile selects **Resend as Auth0's delivery transport**, with a verified sending
domain, SPF/DKIM, and an Auth0-held provider credential. No Resend account, domain,
or key is created here.

Resend's [Auth0 integration](https://resend.com/docs/send-with-auth0), [quota
documentation](https://resend.com/docs/knowledge-base/account-quotas-and-limits),
and [DPA](https://resend.com/legal/dpa) were retrieved on 2026-08-29. The listed
free quota is only a dated beta-feasibility observation and must be rechecked.

A provider for GMI-originated export/deletion/revocation/security notices is
**Deferred — not authentication-critical**. A later gate decides whether it may
reuse Resend with separate credentials/templates or needs another provider. No
invitation email exists.

## 13. Threat and trust boundaries

| Boundary | Trusted input/output | Principal threats and frozen control |
| --- | --- | --- |
| Browser | Opaque Cookies and visible redirects only | XSS, token theft, login CSRF; HttpOnly, CSP, state, same-origin |
| React (future) | JSON/bootstrap and memory-only CSRF | no provider/session token; no persistent auth storage |
| FastAPI BFF (future) | sole web security decision point | mix-up, replay, open redirect, lifecycle races; strict validation and transactions |
| Auth0 | credential, verification, ID-token and MFA authority | outage, account compromise, event delay; exact issuer/JWKS and local sessions |
| Pre-auth pool/functions | bounded lookup projections | lookup is not authentication; independent lifecycle validation |
| Future auth-mutation pool/functions | function-only mutations | no direct table browsing; atomic activation/session/lifecycle writes |
| Authenticated pool/UoW | owner UUID and explicit predicates | IDOR/cross-user access; transaction-local context + predicate + RLS |
| Operator pool | separately credentialed operator functions | privilege theft; internal role, fresh MFA, no impersonation |
| Migration role | DDL and ownership transition only | never used by requests; exact `SET TRUE` chain |
| Secret manager | client, HMAC, sealing, webhook and DB secrets | versioned keys, least privilege, rotation and emergency removal |
| Edge/WAF layer (future) | IP-derived abuse signals | automation, spraying, stuffing, callback floods; bounded rate controls |
| Resend/Auth0 email path | verification/reset messages | delivery failure, resend abuse; Auth0 workflow authority and generic responses |

The threat model explicitly includes registration automation, disposable/fake
email, verification replay, login CSRF, code interception, state/nonce replay,
PKCE-verifier theft, open redirect, issuer mix-up, audience/client confusion,
JWKS failure, identity collision, duplicate email, email change, automatic
linking/account takeover, session fixation/theft/replay, concurrent rotation,
CSRF/cross-origin/CORS errors, XSS impact, spraying/stuffing, reset/resend abuse,
enumeration, operator theft/escalation, support impersonation, database-role
misuse, audit secret leakage, provider-event forgery/replay, key rotation failure,
IdP outage, deletion races, and backup-retention mismatch.

## 14. Identity authority

| Datum | Authority | Explicit non-authority |
| --- | --- | --- |
| Validated OIDC issuer + subject | Sole external-identity key | email, name, avatar, provider role |
| Internal user UUID | Sole GMI resource-ownership key | issuer, subject, email |
| Verified normalized email | Contact snapshot and collision input | identity linking or ownership |
| `users.role` | Sole GMI application-role authority | Auth0 role/group/MFA result |

v1.0 allows one active external identity per ordinary user, no self-service link
or unlink, no merge, and no email-based association. Additional identities are
post-v1.0 or separately gated.

## 15. Email normalization

| Step | Exact contract |
| --- | --- |
| Type | One Unicode string; exactly one `@`; non-empty local part and domain |
| Length | At most 254 UTF-8 bytes total; local part at most 64 UTF-8 bytes; IDNA ASCII domain at most 253 bytes; label at most 63 |
| Rejection | NUL, C0/C1 controls, DEL, CR/LF, any Unicode whitespace, invalid UTF-8/scalar, invalid IDNA, leading/trailing whitespace |
| Unicode | NFC normalize the local part; UTS-46/IDNA processing for the domain |
| Domain | Lowercase canonical ASCII A-label form; strip no trailing dot because trailing dot is rejected |
| Case | Unicode case-fold the NFC local part for conservative collision detection; preserve provider-validated original only for private display |
| Stored collision key | `casefold(NFC(local)) + "@" + lower(IDNA(domain))` |
| Display | Account UI may show the private original; generic errors/audit show only a mask plus normalized domain when strictly needed |

This conservative collision key may reject two theoretically case-distinct
mailboxes; it never links them. It cannot replace issuer+subject.

## 16. Duplicate-email and no-linking behavior

| Callback outcome | GMI action |
| --- | --- |
| Exact issuer+subject exists and user is active | Validate lifecycle and issue a new session |
| Exact issuer+subject absent; normalized email unused | Atomic first activation |
| Exact issuer+subject absent; normalized email belongs to another user | Fail closed; create nothing; generic response; safe audit; operator recovery only |
| Exact issuer+subject points to a different/conflicting binding | Fail closed; no mutation; safe conflict |
| Deleted identity tombstone exists | Deny automatic re-registration while tombstone is retained |

GMI never selects the older/newer user, transfers data, links, or merges. Auth0's
ordinary connection also keeps non-unique email disabled, but that is defense in
depth rather than GMI's sole boundary.

## 17. Public self-registration flow

| State | Required transition | Forbidden transition |
| --- | --- | --- |
| `idle` | React POSTs sign-up intent to BFF | React collects password |
| `attempt_created` | BFF stores one attempt and sets transaction Cookie | user/session row creation |
| `provider_signup` | Auth0 collects email/password | GMI receives password |
| `verification_required` | Auth0 verifies email by OTP | unverified callback activation |
| `code_returned` | BFF consumes attempt and exchanges code with PKCE | code reaches React/storage |
| `identity_validated` | validate signature, issuer, audience, time, nonce, `email_verified` | email becomes identity key |
| `identity_resolved` | existing binding or atomic activation | invitation lookup |
| `session_issued` | set opaque Cookie and clean same-origin redirect | provider token enters SPA |

No GMI user, identity, or session exists before successful verified-email token
validation. The exact normal path is Create account → BFF signup initiation →
Auth0 Universal Login → email/password → OTP verification → Authorization Code +
PKCE callback → exact validation → pre-auth issuer+subject lookup → atomic
activation if absent → opaque GMI session → private workspace.

## 18. Registration-pause boundary

Future deployment configuration includes a global `registration_enabled` circuit
breaker, default `true`. Security incident, capacity/cost exhaustion, abuse
campaign, or migration/recovery may set it false through an audited operator
function. The setting is rechecked immediately before activation.

When paused, existing users may sign in if otherwise safe; absent identities fail
with the same generic callback result as other unavailable activation. No email
or account existence is revealed. This is not invitation mode and is not added as
a current setting.

## 19. Authorization Code + PKCE

The exact flow is OIDC Authorization Code with confidential-client
authentication and **PKCE S256**. The BFF generates 256-bit `state`, 256-bit
`nonce`, and a 32-byte verifier encoded as 43 base64url characters; the challenge
is `BASE64URL(SHA-256(verifier))`. Redirect URI, issuer, client, and allowed Auth0
connection are exact configured values.

Initiation accepts only `intent=sign_in|sign_up`; it controls only the Universal
Login screen hint. Return destinations are identifiers from a compiled same-origin
allowlist, never arbitrary URLs. The browser never receives/persists access,
refresh, or ID token, a callback code after completion, verifier, or client
secret. Callback responses immediately replace the sensitive URL with a clean
same-origin redirect and set `Referrer-Policy: no-referrer` plus `Cache-Control:
no-store`.

## 20. OIDC transient transaction state

The selected multi-instance design is a PostgreSQL-backed one-time authorization
attempt plus `__Host-gmi_oidc_tx`, an opaque transaction Cookie.

| Authorization-attempt field | Exact future contract |
| --- | --- |
| `authorization_attempt_id` | UUID generated server-side |
| `handle_digest` | 32-byte HMAC digest; raw handle never stored |
| `provider_issuer` | exact allowlisted issuer |
| `client_identity` | exact confidential application identifier; never a secret |
| `intent` | `sign_in`, `sign_up`, or separately controlled `operator_step_up` |
| `state_digest`, `nonce_digest` | keyed 32-byte HMAC digests; no raw value |
| `sealed_pkce_verifier` | AES-256-GCM ciphertext + nonce/tag |
| `sealing_key_id` | immutable 1–16 character key ID |
| `return_destination` | closed allowlist identifier, not a URL |
| `created_at`, `expires_at` | UTC; exact expiry eight minutes |
| `consumed_at` | set once by atomic consumption |
| `failure_category` | closed safe code only; retained only for bounded diagnostics |
| `correlation_id` | safe request correlation UUID |

The Cookie contains only 32 random bytes encoded base64url without padding. It is
Secure, HttpOnly, host-only, `Path=/`, `SameSite=Lax`, `Max-Age=480`, one attempt
only, and deleted on callback completion or terminal failure. It contains no
state, nonce, verifier, return URL, email, or token.

Attempt handle/state/nonce digests use separate HMAC keys and exact ASCII domain
separators `gmi.oidc.handle.v1`, `gmi.oidc.state.v1`, and `gmi.oidc.nonce.v1`, each
followed by `0x00` and the raw value. AES-GCM additional authenticated data is the
canonical encoding of attempt UUID, issuer, client identity, and key ID. Keys live
only in the secret manager. Terminal attempts remain at most 24 hours for safe
failure aggregation; successful attempts are deleted after one hour. Unconsumed
attempts expire after eight minutes and are deleted within 24 hours.

## 21. Callback and token validation

| Check | Exact behavior |
| --- | --- |
| Transaction Cookie/handle | strict decode and domain-separated 32-byte HMAC digest; PostgreSQL uses indexed exact equality and a generic no-oracle result, without claiming database equality is constant-time |
| Expiry/consumption | unexpired and atomically set `consumed_at`; no reset/reuse |
| State | domain-separated 32-byte HMAC digest and indexed database equality before code exchange; generic rejection hides mismatch/missing/replay |
| Token endpoint | discovered endpoint for exact issuer; confidential client + PKCE verifier |
| Signature/key | `RS256` only for the selected Auth0 client; exact JWKS key; never `none`; refresh once on unknown `kid` |
| Issuer | byte-for-byte configured HTTPS issuer, 1–2048 characters, no surrounding whitespace/control, after OIDC discovery's exact issuer match |
| Audience/client | configured client is sole audience or valid `azp` when multiple audiences |
| Time | `exp`, `iat`, and `nbf` when present; 60-second maximum clock skew; `iat` no more than five minutes old |
| Nonce | required, exact constant-time validation against stored digest |
| Identity | `sub` is 1–512 characters with no NUL/control; allowed Auth0 database connection/method |
| Email | present, normalized, and `email_verified=true` boolean |
| Operator | fresh `auth_time` and `amr` contains `mfa` for operator step-up |

Discovery and JWKS are cached for the lesser of provider cache headers or six
hours. Unknown `kid` causes one synchronous refresh; refresh failure rejects new
callbacks. A previously cached known key is accepted only until its cache expiry.
Existing valid GMI sessions do not require Auth0/JWKS access.

| Provider/callback failure | Safe result |
| --- | --- |
| cancel/access denied | clean generic sign-in-not-completed page |
| expired/replayed code or attempt | generic expired/restart response; no reuse |
| invalid state/nonce | terminate attempt, clear tx Cookie, safe high-severity audit |
| unknown issuer/audience/key | reject; one key refresh only where applicable |
| JWKS/provider outage/timeout | `503 auth_provider_unavailable`; retry from new attempt |
| unverified email | no activation/session; Auth0 verification-required guidance without echoing email |
| disabled provider account | no session; generic unavailable account state |

No error exposes code, state, nonce, verifier, token, email, raw provider error,
stack trace, or internal database detail.

## 22. Atomic first verified-login activation

The future function concept is `gmi.activate_verified_self_registered_account`.
The service calls it only after exact token validation, normalized verified email,
allowed issuer/subject/connection, and a final `registration_enabled` check. The
BFF generates the raw application token and passes only its digest.

Within one transaction the function acquires transaction-scoped advisory locks
for domain-separated hashes of issuer+subject and normalized email in stable
order, rechecks the external identity and email collision, locks any existing
identity/user row `FOR UPDATE`, then either returns the lawful existing active
user or creates exactly one `users(role=user,status=active)`, one
`external_identities`, one `application_sessions`, and one safe audit event.
Unique constraints remain the final collision boundary. It commits all or none.

Two different valid attempts for the same first issuer+subject serialize. The
first may create the account; the second observes the same binding and may issue
its own new session without duplicating user/identity. Reuse of one authorization
attempt is impossible because consumption is atomic. A different binding or
normalized-email owner fails closed. No operator, invitation, organization, team,
billing row, provider token, or raw session token is created.

## 23. Opaque application-session token

| Element | Frozen contract |
| --- | --- |
| Wire format | `s1.<key_id>.<base64url-no-padding(32 random bytes)>` |
| Version | literal `s1`; all others fail closed |
| Key ID | `[A-Za-z0-9_-]{1,16}`; immutable; case-sensitive |
| Entropy | 256 bits from OS CSPRNG |
| Total length | 48–63 ASCII characters |
| Decode | exact three components; canonical base64url; no padding; exactly 32 bytes |
| Stored value | exactly 32-byte HMAC-SHA-256 digest |
| HMAC message | `ASCII("gmi.application-session.v1") \|\| 0x00 \|\| raw_random_bytes` |
| Forbidden contents | user/session UUID, timestamp, email, role, provider token |

The raw token never enters PostgreSQL, URL, browser storage, React state/DOM,
report, history, Project Records, audit event, log, error, or trace. The BFF holds
it only for the request and response Cookie mutation.

## 24. Session key rotation

| Key state | Issue | Verify | Maximum duration |
| --- | --- | --- | --- |
| one active key | yes | yes | until planned rotation |
| zero to two retiring keys | no | yes | 31 days after retirement |
| removed/unknown key | no | no | immediate failure/revocation |

Key IDs are unique and never reused. Key values live only in the secret manager.
Rotation deploys the new verification set, makes one key active, then retires the
old key. Thirty-one days covers the 30-day absolute session lifetime plus a
one-day bounded rollout margin; after that, no lawful session can depend on it.
Emergency removal invalidates every affected Cookie immediately. Rollback may
restore code, never a removed compromised key. Every rotation/removal emits
`secret_key_rotated` without key value or secret-manager path.

## 25. Cookie contract

| Attribute/behavior | `__Host-gmi_session` contract |
| --- | --- |
| Name | exact `__Host-gmi_session` |
| Flags | `Secure; HttpOnly; Path=/; SameSite=Lax`; no `Domain` |
| Host | production hosted origin only; no non-Secure authenticated local mode |
| Lifetime | `Max-Age` and `Expires` end at the session absolute expiry, maximum 30 days; server enforces idle expiry |
| Priority | `Priority=High` when supported; never relied on for security |
| Rotation | one response replaces the Cookie with the new token after committed rotation |
| Logout/revocation | exact same name/path/flags plus `Max-Age=0` and past `Expires` |
| Errors | clear on known terminal invalid/revoked/expired session; retain on transient DB/IdP outage |

JavaScript never reads the Cookie. Authentication responses are `Cache-Control:
no-store, private`; intermediaries must not cache `Set-Cookie` responses.

## 26. CSRF and same-origin contract

The selected design is a session-bound HMAC synchronizer token returned by an
authenticated no-store endpoint, held only in React process memory, and sent as
`X-GMI-CSRF`.

| CSRF element | Exact contract |
| --- | --- |
| Token format | `c1.<key_id>.<base64url-no-padding(32-byte HMAC)>` |
| Key ID | `[A-Za-z0-9_-]{1,16}`; separate CSRF key family |
| HMAC message | `ASCII("gmi.csrf.v1") \|\| 0x00 \|\| raw_session_random_bytes` |
| Lifetime | same as the bound session; re-derived after reload; replaced on session rotation |
| Storage | React memory only; no Cookie or persistent storage |
| Header | exact `X-GMI-CSRF` |
| Comparison | strict canonical decode and constant-time 32-byte comparison |

| Request check | Frozen rule |
| --- | --- |
| Safe methods | GET, HEAD, OPTIONS; TRACE disabled |
| Protected methods | POST, PUT, PATCH, DELETE |
| Session | valid and lifecycle-approved first |
| CSRF | valid token bound to that raw session secret |
| Origin | exact hosted origin required when present |
| Referer | exact-origin fallback only when a conforming browser omits Origin |
| Fetch Metadata | state changes require `Sec-Fetch-Site: same-origin`; `none` only for allowlisted top-level auth initiation; cross-site rejected |
| Content type | exact JSON for API mutation; form/simple-content mutation rejected |

SameSite alone and double-submit Cookie alone are insufficient. Logout, session
revocation/revoke-all, export, deletion request/cancel, operator mutations, and
every future report/project mutation require the full check.

## 27. Session validation

Future hosted requests execute this order:

```text
receive __Host-gmi_session
→ strict version/key/random decode
→ compute domain-separated digest
→ pre-auth session resolver
→ independently validate session/user lifecycle and role
→ apply abuse policy
→ establish trusted internal user UUID
→ validate CSRF for state change
→ enter authenticated UoW
→ SET LOCAL app.current_user_id
→ retain explicit owner predicates
→ execute service operation
```

| Condition | Exact response behavior |
| --- | --- |
| missing Cookie | anonymous `401` JSON/bootstrap; no lookup |
| malformed/unknown key/digest | `401`; clear Cookie; generic audit aggregation |
| revoked/idle/absolute expired | `401`; clear Cookie; terminally invalidate where needed |
| disabled user | `403 account_unavailable`; revoke all; clear Cookie |
| deletion pending | only bounded cancellation bootstrap; no workspace |
| deleted user | `403 account_unavailable`; no new session |
| operator without fresh MFA evidence | `403 step_up_required`; no operator action |
| database unavailable | `503 service_unavailable`; do not clear a syntactically valid Cookie |
| Auth0 outage | existing valid session continues until local expiry/revocation |

The projection is lookup data only, never authentication by itself.

## 28. Session issuance, touch, rotation, and revocation

| Rule | Exact v1.0 decision |
| --- | --- |
| Idle lifetime | 12 hours from persisted `last_seen_at` |
| Absolute lifetime | 30 days from `created_at`; never extended |
| Touch coalescing | write at most once per five minutes per session |
| Active-session maximum | 10 per user |
| Maximum handling | atomically revoke the least-recently-seen noncurrent sessions before issuing above 10; audit eviction |
| New sign-in/first activation | always issue a fresh token/session; never adopt browser-provided identifier |
| Sensitive rotation | password reset/recovery signal, account recovery, role change, suspected compromise; revoke old then issue fresh after required reauth |
| Periodic rotation | excluded from v1.0; idle/absolute limits and event rotation apply |
| Grace token | none; one hash per row, no previous-token acceptance |
| Concurrent rotation | first committed rotation wins; old-token requests fail; no silent replay grace |
| Logout | idempotently revoke current session and clear Cookie even if Auth0 logout fails |
| One other session | owner may revoke by opaque session UUID metadata, never token/hash |
| Revoke all | revoke every session including current; clear Cookie |

Local logout is authoritative for GMI. Auth0 global logout is **not selected for
ordinary v1.0 logout**; a separately labelled “Sign out of identity provider” may
be evaluated later. The UI states that local logout ends GMI access on this
session, while other Auth0 applications/provider SSO may remain signed in.

## 29. Password reset, email verification, and provider lifecycle

| Concern | Owner and reaction |
| --- | --- |
| Email verification | Auth0 workflow; Resend transport; GMI accepts only validated `email_verified=true` |
| Password reset/recovery | Auth0 Universal Login; authenticated lifecycle signal revokes all GMI sessions |
| Verified email change | not exposed by GMI v1.0; provider event revokes sessions; next verified login may update snapshot after collision check |
| Provider account blocked/deleted | local user becomes disabled/deletion workflow state; revoke all |
| Credential compromise | revoke all, disable where warranted, require recovery and fresh login |
| MFA enrollment/removal | operator session revoked; fresh step-up required |
| Provider events | Auth0 Log Stream HTTPS intake, shared-secret authenticated, deduplicated by event ID |
| Event outage | at-least-once retry; local idle/absolute/sensitive-action reauth remain compensating controls; operator can revoke |
| Bad signature/secret/replay | reject generically, safe audit, no lifecycle mutation |

Log Streams are not a synchronous security oracle and do not sit inside database
transactions. GMI stores no Auth0 refresh/access token merely to monitor lifecycle.

## 30. Account status lifecycle

2026-09-24 clarification: this table remains the sole lifecycle register. The
[account semantics contract](contracts/identity/phase_6g_r5_account_semantics_contract.md) distinguishes
implemented disable_preserve_data (B remains disabled, data retained) from the
planned closure flow below. Its successor sensitive-auth requirement is five
minutes under the [R5 usability contract](contracts/identity/phase_6g_r5_session_usability_contract.md),
superseding the historical ten-minute proposal for that future flow only.
Historical grace/tombstone/backup durations and provider-event designs below are
not new production facts, retention extensions or implementation authorization.
Production R5 remains active300s; no new lifecycle transition was performed.

| Status | Authentication/session/data behavior |
| --- | --- |
| `active` | may authenticate, own sessions, and use private workspace |
| `disabled` | no new session; revoke all immediately; data retained; operator uses closed reason code |
| `deletion_pending` | 30-day grace; workspace denied; all normal sessions revoked; IdP reauth allowed only for cancellation |
| `deleted` | access denied; sessions absent/revoked; owned active product data deleted; tombstone policy below |

Transition authority is closed: first verified activation alone creates
`active`; an authenticated Auth0 security event or freshly MFA-authenticated
operator may move `active→disabled`; only such an operator may restore
`disabled→active` after the provider account is safe; a recently authenticated
owner or operator may move `active→deletion_pending`; the verified owner may
cancel `deletion_pending→active` during grace; and only the scheduled finalizer
under operator policy may move `deletion_pending→deleted` after 30 days. `deleted`
is terminal. Every transition is compare-and-set under a row lock and audited.

Deletion request requires a normal session with authentication no older than ten
minutes, full CSRF/same-origin checks, and explicit confirmation. It immediately
revokes all sessions, records `deletion_pending`, and starts an exact 30-day grace.
The Auth0 user remains enabled during grace solely so the owner can reauthenticate
into a 15-minute, purpose-bound cancellation session; that session can only read
deletion status and cancel. Cancellation atomically restores `active`, revokes the
restricted session, and requires a fresh normal sign-in. No ordinary workspace
access exists while pending.

Finalization deletes reports, canonical artifacts, history, Project Records,
lineage, exports, provider-usage records, notification state, and future owned
domains in a documented dependency order; revokes sessions; deletes the Auth0
user; removes contact email; and retains a minimal user/identity denial tombstone
for 365 days. The user tombstone contains internal UUID, status and deletion time;
the identity tombstone contains only a keyed issuer+subject digest, deletion time,
expiry and closed reason. It denies automatic re-registration and is then removed.
After tombstone expiry a new verified registration is a new account and never
restores deleted data. Safe security audit events are retained 365 days.

Provider deletion failure leaves the local account access-denied and retries the
provider operation; it never restores workspace access. Application deletion is
not secure erase. Backup/PITR copies may retain deleted bytes for the separately
selected maximum 35-day window, and this delay must be disclosed before
production. Future GMI notices are queued only after the lifecycle transaction
commits; delivery failure never rolls back the status change. Resend/Auth0
verification messages are not used as proof that GMI deletion completed.

## 31. Account export and deletion

The future export is a versioned JSON manifest plus exact owned canonical
Markdown/JSON artifacts. It includes account profile, external-identity metadata
without secrets, session metadata without token hashes, reports/artifacts,
Project Records and allowed continuity data, lineage, lifecycle metadata, and a
safe user-visible audit subset.

It excludes raw/digested session values, OIDC tokens, provider/database
credentials, database role details, other users' data, internal secret IDs,
private diagnostics, full raw reviews, and any non-owned object. Export download
uses a short-lived single-user authorization, no-store headers, and the normal
session/CSRF boundary. Deletion eventually spans every PostgreSQL persistence
domain, not only the four current tables.

## 32. Operator-admin MFA and no impersonation

`operator_admin` is an internal GMI role. Its database credential is a separate
service credential; ordinary registration always writes `role=user`; provisioning
is out-of-band and separately controlled. Provider MFA proves assurance, not GMI
authorization. Support impersonation and ordinary report-content browsing are
forbidden.

Future operator functions are limited to disable, policy-permitted restore,
begin/finalize deletion, revoke all sessions, inspect safe security-audit
metadata, and pause/resume registration. Invitation issuance/resend/revocation is
removed from the ordinary roadmap. Every action records actor and subject internal
UUIDs, closed operation and reason codes, correlation UUID, timestamp, and safe
audit outcome. No operator function is implemented here.

## 33. Abuse and rate-limit controls

Controls are two-layer: future edge/reverse-proxy/WAF signals plus Auth0/GMI
identity-aware limits. No WAF or deployment vendor is selected. Email-derived
keys are `HMAC(abuse_key, "gmi.abuse.email.v1" || 0x00 || normalized_email)` and
never stored/logged plaintext.

| Protected class/key | Default | Deployment bound | Response |
| --- | --- | --- | --- |
| sign-up/sign-in initiation per IP | 10/minute | 5–30/minute | generic `429`, `Retry-After` 60–300 s |
| activation per keyed email | 3/hour | 3–10/hour | progressive delay; no existence signal |
| activation per issuer+subject | 5/10 minutes | 3–10/10 minutes | temporary suspension |
| callback failure per IP | 20/10 minutes | 10–50/10 minutes | restart only after delay |
| verification/reset participation | 3/hour/key | 3–6/hour | provider and edge limits both apply |
| invalid session lookup per IP | 60/minute | 30–120/minute | aggregate throttle |
| session issuance per user | 10/hour | 5–20/hour | require fresh provider auth after threshold |
| CSRF failure per session | 5/10 minutes | 3–10/10 minutes | revoke session at threshold |
| logout/revoke per session/user | 20/minute | 10–40/minute | idempotent generic response |
| export per user | 2/day | 1–3/day | `Retry-After` to next window |
| deletion/cancel per user | 3/day | 1–5/day | fresh reauth + progressive delay |
| operator mutations per actor | 30/minute | 10–60/minute | step-up, suspension, escalation |
| provider webhook per endpoint/IP | 300/minute | 100–1000/minute | signature first, dedupe, bounded queue |
| global new activations | 100/hour | 20–1000/hour | automatic alert; operator may pause registration |

Credential-stuffing/spraying response combines Auth0 Attack Protection, keyed
identity/IP/global limits, progressive delay, generic messages, temporary
suspension, operator escalation, and safe audit. Disposable-email policy may use
an explicitly approved bounded deny/risk source later; G16H does not silently
block domains or call a new service.

## 34. Security audit events

| Allowlisted event family | Exact event names |
| --- | --- |
| Registration/OIDC | `self_registration_started`, `self_registration_completed`, `self_registration_failed`, `email_verification_required`, `oidc_authorization_started`, `oidc_callback_succeeded`, `oidc_callback_failed`, `account_activated` |
| Login/session | `login_succeeded`, `login_failed`, `session_issued`, `session_touched`, `session_rotated`, `session_revoked`, `all_sessions_revoked`, `logout` |
| Defense | `csrf_rejected`, `rate_limit_triggered`, `provider_webhook_rejected`, `secret_key_rotated` |
| Operations/lifecycle | `registration_paused`, `registration_resumed`, `account_disabled`, `account_restored`, `account_deletion_requested`, `account_deletion_cancelled`, `account_deleted`, `data_export_requested`, `data_export_completed`, `operator_action` |

Allowed fields are event UUID, UTC timestamp, closed event/outcome/reason codes,
actor/subject internal UUID when known, application-session UUID (never token or
digest), provider alias, correlation UUID, keyed IP/email/subject abuse identifiers,
coarse user-agent family, provider event-ID digest, and safe object UUID. Fields
must be purpose-minimized and role-restricted.

Forbidden fields are raw session token/digest, authorization code, state, nonce,
PKCE verifier, OIDC/access/refresh token, Cookie/header, CSRF token, password,
database credential, provider key/secret, full email unless a separately reviewed
event strictly requires it, report, raw review, provider payload, SQL, or stack
trace. Invitation events are not part of selected signup.

## 35. Future auth roles and database functions

| Role | Exact attributes and purpose |
| --- | --- |
| `gmi_auth_runtime` | `NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`; EXECUTE-only authentication mutations |
| `gmi_auth_function_owner` | same attributes; owns only purpose-specific auth functions; no request login/table ownership |

The future migration membership is exactly:

```sql
GRANT gmi_auth_function_owner
TO gmi_schema_owner
WITH INHERIT FALSE, SET TRUE, ADMIN FALSE;
```

Future composition uses a separate auth Engine/pool, typed auth Session-family,
and function-only UoW. It has no direct request-table browsing, table ownership,
`BYPASSRLS`, or operator-credential reuse.

| Future function | Caller role → owner | Inputs → bounded output | Reads/writes | Locking, replay and conflict | Safe error/audit | RLS interaction |
| --- | --- | --- | --- | --- | --- | --- |
| `activate_verified_self_registered_account` | `gmi_auth_runtime` → `gmi_auth_function_owner` | validated issuer, subject, normalized email, session digest, expiry, safe metadata → user/session UUIDs and lifecycle | users, identities, sessions, auth controls, audit | stable-order identity/email advisory locks plus existing-row locks; exact binding idempotent; other binding/email owner conflicts | `auth_activation_unavailable`; `account_activated`, `session_issued` | future auth-owner insert/select policies only; caller has no table grant |
| `issue_application_session` | `gmi_auth_runtime` → `gmi_auth_function_owner` | exact identity/user, session digest, expiry, safe metadata → session UUID/times | identity, user, sessions, audit | user lock; max-session eviction; replayed digest conflicts generically | `session_issue_unavailable`; `session_issued` | future auth-owner identity/user read and session insert/update policies |
| `touch_current_application_session` | `gmi_auth_runtime` → `gmi_auth_function_owner` | session UUID, current digest proof, observed UTC → effective last-seen | session, audit | session row lock; five-minute coalesce; replay idempotent; revoked/expired conflict | `session_unavailable`; coalesced `session_touched` | future auth-owner exact-session update policy |
| `rotate_application_session` | `gmi_auth_runtime` → `gmi_auth_function_owner` | current session UUID, old digest proof, new digest/expiry → replacement metadata | session, audit | row lock/CAS; first commit wins; old/new replay fails; no grace | `session_rotation_conflict`; `session_rotated` | future auth-owner exact-session update/insert policy |
| `revoke_current_application_session` | `gmi_auth_runtime` → `gmi_auth_function_owner` | user/session UUID, digest proof, closed reason → terminal state | session, audit | exact row lock; repeated revoke idempotent; wrong owner/digest generic | `session_unavailable`; `session_revoked` | future auth-owner exact-session update policy |
| `revoke_one_other_own_application_session` | `gmi_auth_runtime` → `gmi_auth_function_owner` | actor user, target session UUID, reason → terminal state | own sessions, audit | target lock; repeat idempotent; foreign/missing indistinguishable | `session_unavailable`; `session_revoked` | future auth-owner policy requires target `user_id=actor_user_id` |
| `revoke_all_application_sessions` | `gmi_auth_runtime` → `gmi_auth_function_owner` | user UUID, reason → bounded count | user sessions, audit | user then session locks; replay returns zero/new count; no foreign target | `session_revoke_unavailable`; `all_sessions_revoked` | future auth-owner user-scoped update policy |
| `apply_provider_lifecycle_security_event` | `gmi_auth_runtime` → `gmi_auth_function_owner` | provider alias, event-ID digest, closed event projection → prior/new outcome | receipts, user, identity, sessions, audit | receipt lock; at-least-once replay returns prior outcome; contradictory event fails | `provider_event_unavailable`; applicable lifecycle event | future auth-owner receipt insert plus exact identity/user/session policies |
| `request_account_deletion` | `gmi_auth_runtime` → `gmi_auth_function_owner` | user, recent-auth time, request UUID → pending status/deadline | user, sessions, deletion request, audit | user lock; existing pending request idempotent; bad status conflict | `account_transition_unavailable`; `account_deletion_requested`, `all_sessions_revoked` | future auth-owner own-user transition and session policies |
| `cancel_account_deletion` | `gmi_auth_runtime` → `gmi_auth_function_owner` | user, request UUID, fresh verified-auth evidence → active status | user, deletion request, restricted session, audit | user/request locks; replay of completed cancel idempotent; grace-expired conflict | `account_transition_unavailable`; `account_deletion_cancelled` | future auth-owner policy limited to matching pending user/request |
| `finalize_account_deletion` | `gmi_operator_runtime` → `gmi_auth_function_owner` | actor UUID, request UUID, expected checkpoint → bounded progress/outcome | every owned domain, request, tombstone, audit | stable dependency locks; restartable checkpoints; wrong actor/status conflict | `account_finalization_unavailable`; `account_deleted`, `operator_action` | future operator-callable function; auth owner gets only purpose-specific delete/update policies |
| `set_account_status` | `gmi_operator_runtime` → `gmi_auth_function_owner` | actor, subject, expected/current target status, closed reason → new status | operator/user/session/audit | actor and subject locks; CAS transition; repeat target idempotent; illegal transition conflict | `operator_action_unavailable`; `account_disabled` or `account_restored`, `operator_action` | function proves actor role from users; purpose-specific auth-owner update policy |
| `set_registration_enabled` | `gmi_operator_runtime` → `gmi_auth_function_owner` | actor UUID, expected/current boolean, reason → new boolean/version | auth control singleton, users, audit | singleton + actor lock; CAS; repeat idempotent | `operator_action_unavailable`; `registration_paused` or `registration_resumed`, `operator_action` | function proves actor role; future auth-owner singleton update policy |

Every function is fully qualified, `SECURITY DEFINER`, exact safe `search_path`,
same-transaction `PUBLIC EXECUTE` removal, function-only grants, closed safe
errors, bounded result shape, and explicit RLS interaction. Functions do not
consume invitations and no SQL body is created in G16H.

## 36. Future auth tables

| Future table | Purpose/minimum fields | Sensitive fields and access | Retention/deletion relationship |
| --- | --- | --- | --- |
| `oidc_authorization_attempts` | fields in section 20 | sealed verifier/digests; auth functions only, no RLS request browsing | eight-minute expiry; success 1 h; failure/expired ≤24 h |
| `security_audit_events` | event/time/type/outcome/actor/subject/correlation/safe metadata | function append; owner safe subset; operator safe projection | 365 days; retained after account deletion with minimization |
| `provider_event_receipts` | provider, event-ID digest, received/processed/result | webhook/auth function only | 30 days for dedupe |
| `account_deletion_requests` | request/user/status/requested/finalize/cancel timestamps/checkpoint | restricted owner cancel + operator finalizer | through finalization + 365 days minimized |
| `deleted_identity_tombstones` | keyed issuer+subject digest, deleted user UUID, reason, created/expires | auth activation/finalizer functions only; no raw issuer/subject/email | exactly 365 days, then hard delete |
| `authentication_control_state` | singleton registration-enabled boolean, version, changed-at/by/reason | operator function writes; auth activation reads through function | retained while deployment exists; every change audited |
| `abuse_rate_limit_buckets` | keyed class+digest, window, count, suspension | edge/auth services; no plaintext email/IP | active window + at most 24 h |
| `transactional_email_attempts` | future GMI notice kind, user UUID, provider message-ID digest, outcome/time | no body/token; notification service only | 30 days; delete/anonymize with account |

These are selected conceptual tables and still require a separately approved
schema/migration contract. No existing metadata, revocation reason, Project
Record, report metadata, provider-usage field, or `gmi.invitations` is overloaded
as hidden auth storage.

## 37. Invitation-free current-head boundary after G16I

| Object/surface | Frozen status |
| --- | --- |
| `gmi.invitations` | removed from current head by G16I; historical `g16g0003` downgrade only |
| `gmi.preauth_resolve_invitation(bytea)` | removed from current head by G16I; recreated only on historical downgrade |
| Ordinary registration | never reads, resolves, writes, or consumes invitation |
| Future FastAPI/React | no invitation endpoint, token entry, landing, required wording, resend, or acceptance |
| Future auth functions | no invitation-consumption function |

G16I closes the earlier retain/remove question by removing the dormant capability
from current head. Public verified-email self-registration remains invitation-
free. Historical downgrade compatibility remains, but does not reconnect the
surface to signup or restore it as the current product decision. There is no
silent invitation fallback or synthetic row.

## 38. FastAPI BFF planned surface

Every operation below is future and would explicitly revise the 30/30 inventory.

| Method/path | Response | Auth/CSRF | Cookie/cache and safe outcomes |
| --- | --- | --- | --- |
| GET `/api/v1/session` | JSON bootstrap | optional session/no CSRF | no-store; `200` or anonymous `401` |
| POST `/api/v1/auth/sign-up` | `303` Auth0 redirect | no session; Origin/Fetch Metadata + rate limit | set tx Cookie; `303/429/503` |
| POST `/api/v1/auth/sign-in` | `303` Auth0 redirect | same as sign-up | set tx Cookie; `303/429/503` |
| GET `/api/v1/auth/callback` | `303` clean same-origin redirect | tx Cookie/state/nonce/PKCE | delete tx Cookie; set session only on success; no-store |
| GET `/api/v1/session/csrf` | JSON token | valid session | no-store; no session mutation |
| POST `/api/v1/auth/logout` | `204` | session + CSRF/origin/fetch | revoke, delete Cookie; idempotent |
| GET `/api/v1/sessions` | own session metadata | session | no-store; no token/hash |
| DELETE `/api/v1/sessions/{session_id}` | `204` | session + CSRF | own target only; generic missing/already revoked |
| POST `/api/v1/sessions/revoke-all` | `204` | session + CSRF + recent auth | revoke all/delete Cookie |
| POST `/api/v1/account/exports` | `202` | session + CSRF + recent auth | no-store; rate limited |
| GET `/api/v1/account/exports/{id}` | JSON status | session | `200/404` owner-safe |
| GET `/api/v1/account/exports/{id}/download` | artifact | session + recent auth | private/no-store download |
| POST `/api/v1/account/deletion` | `202` | session + CSRF + recent auth | revoke all/delete Cookie |
| DELETE `/api/v1/account/deletion` | `204` | restricted cancel session + CSRF | restore then delete restricted Cookie |
| PATCH `/api/v1/operator/accounts/{user_id}/status` | JSON | operator + fresh MFA + CSRF | closed status/reason only |
| POST `/api/v1/operator/accounts/{user_id}/revoke-all` | `204` | operator + fresh MFA + CSRF | audited |
| PATCH `/api/v1/operator/registration` | JSON | operator + fresh MFA + CSRF | pause/resume only |
| POST `/api/v1/auth/provider-events/auth0` | `202/204` | provider secret/signature, no user Cookie | size/rate/dedupe; generic rejection |

Middleware/dependency order is request correlation → security headers → edge/app
rate limit → session resolution → user lifecycle → CSRF → authorization → UoW →
service → safe error mapping → audit → response Cookie mutation. Provider network
calls never run inside PostgreSQL transactions. There is no invitation operation.

## 39. React account experience

Future React may show Create account, Sign in, redirect, verification-required,
callback progress/failure, current account, logout, session list/revoke/revoke-all,
export, deletion, deletion cancellation, disabled, registration-paused, and
provider-outage states. There is no invitation landing/token/resend/acceptance.

React stores no OIDC/session token in state, DOM, localStorage, sessionStorage, or
IndexedDB. It stores only the CSRF token in process memory and refetches after
reload/rotation. It removes callback secrets by server redirect before rendering
and never calls Auth0 by opening an unrelated product page. Current React remains
unchanged and unauthenticated.

## 40. Security headers and deployment dependency

Future hosted auth requires one TLS public origin. React and BFF are routed through
that origin; `/api` stays same-origin; wildcard credentialed CORS is forbidden.
Static hosting behind one reverse proxy/CDN is compatible, but no provider is
selected.

Future responses use HSTS after domain readiness; `X-Content-Type-Options:
nosniff`; `Referrer-Policy: no-referrer` on auth and `strict-origin-when-cross-
origin` elsewhere; restrictive Permissions-Policy; and a CSP at least equivalent
to `default-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors
'none'; script-src 'self'; connect-src 'self'; form-action 'self' <exact-auth0-
origin>`. Auth/callback pages load no third-party resource that could receive a
sensitive referrer. Auth responses are no-store.

## 41. Secrets and key rotation

| Secret family | Owner/use | Rotation effect |
| --- | --- | --- |
| Auth0 client secret | BFF confidential token exchange | overlap only for provider-supported rollout; new attempts use active; revoke compromised immediately |
| OIDC sealing/HMAC keys | BFF attempt store | active + retiring until max 24 h; removal invalidates affected attempts |
| Session HMAC keys | BFF session lookup | section 24; removal invalidates affected sessions |
| CSRF HMAC keys | BFF CSRF service | active + retiring 31 days aligned with sessions; unknown fails |
| Provider-event secret | webhook intake | bounded two-key overlap ≤24 h; dedupe remains |
| Resend key | Auth0 email-provider configuration | rotate at provider/Auth0; verification/reset delivery may pause |
| Database-role credentials | separate pre-auth/auth/authenticated/operator pools | connection drain/reopen; no role reuse |

Secret manager, not PostgreSQL or Git, owns values. Configuration stores only
immutable key IDs and active/retiring status. Rotation order is publish verifier →
activate issuer → drain old issuer → remove after its exact window. Emergency
removal favors revocation over availability. Deployment rollback never
reintroduces a compromised key. No secret-manager vendor is selected.

## 42. Provider outage and exit strategy

| Event | New signup/login | Existing GMI session | Recovery/exit |
| --- | --- | --- | --- |
| Auth0 outage/rate limit | fail generically; retry with new attempt | continues under local lifecycle | alert/backoff; no second IdP fallback |
| JWKS refresh failure | reject new callback if cache cannot validate | unaffected | retry discovery/JWKS; no key guessing |
| Resend delivery outage | verification/reset delayed; no unverified activation | existing session unaffected unless recovery event requires revoke | Auth0 retains workflow; no silent provider substitution |
| Log Stream outage | auth may continue; lifecycle event delayed | local expiry/revocation rules continue | retry/dedupe; operator revoke; disclose limitation |
| Client-secret compromise | stop new auth, rotate/revoke | local sessions reviewed/revoked by incident decision | audit and controlled restart |
| Provider termination | stop new auth; export users/metadata/logs | time-bounded local sessions may continue only under incident plan | choose new issuer through separate migration; reverify/recover users |

Auth0 user export and Management API support data exit, but provider password
material, MFA enrollment, and issuer+subject continuity are not assumed portable.
A new provider produces a new issuer; automatic email linking is still forbidden.
Migration therefore requires a separately approved, authenticated re-binding or
recovery process. Custom-domain/DNS transition is separately planned and never a
silent issuer change.

## 43. Runtime decomposition

| Candidate | Bounded future scope | Explicit exclusions/status |
| --- | --- | --- |
| AuthDB-1 — Authentication Capability, OIDC Attempt, and Minimal Security-Audit Foundation | auth roles/membership, separate auth Session/UoW, exactly two attempt/audit tables, four functions, RLS/grants, real PG replay/concurrency/downgrade | no invitation reintroduction, account/session mutation, OIDC network, FastAPI, Cookie or CSRF; not approved |
| AuthDB-2 — Verified Account Activation and Initial Session Issuance | registration control, verified activation or existing-binding sign-in, first user/identity/session transaction, initial application session, successful-attempt completion and audit | excluded from AuthDB-1; not approved |
| AuthDB-3 — Application Session Lifecycle Mutation | touch, rotate, revoke current, list own, revoke another own, revoke all own, expiry behavior and audit | excluded from AuthDB-1; not approved |
| AuthDB-4 — Provider Events, Account Lifecycle, and Operator Controls | provider receipts/lifecycle, deletion requests/tombstones, export/deletion coordination, registration/account operator controls and audit retention/minimization | rate-limit and email-attempt persistence require separate selection; excluded from AuthDB-1; not approved |
| B — provider-neutral auth/session services | session codec/HMAC, CSRF, state/nonce/PKCE, provider-neutral OIDC/lifecycle protocols, offline fakes | no app composition; not approved |
| C — Auth0 adapter | discovery/JWKS/code exchange/profile, `email_verified`, event verification, offline tests | no React; no live provider in default tests; not approved |
| D — FastAPI BFF composition | auth routes, Cookie/CSRF, middleware, DB composition, rate/audit, explicit inventory update | filesystem services remain separate; not approved |
| E — React account/session experience | create/sign in, verification/callback, logout/sessions/export/delete/recovery | no token storage; not approved |
| F — penetration/hosted acceptance | login-CSRF/replay/fixation/IDOR/outage/rate/operator MFA/deletion/export | Gate 2 still not started; not approved |

[G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
is the unique direct planning authority for the AuthDB-1 exact contract and the
AuthDB-1 through AuthDB-4 sequence. These candidates receive no final phase
numbers or implementation approval.

## 44. Source/persistence sequencing

OpenCritic method planning may proceed in parallel; IsThereAnyDeal and Gamalytic
retain separate method decisions. Source runtime still requires accepted method,
auth/ownership, secrets, quota/cost ownership, provider-usage persistence, and
hosted composition. G16H makes no game-source request.

Every future source preserves Source Record → Fact → Claim, no truth winner, no
source-count-as-quality, no representative-market claim without methodology, no
silent substitution, and no raw review/article retention by default.

## 45. Revised dependency graph and roadmap

Every node labelled future is unimplemented and unapproved.

```mermaid
flowchart TD
    BROWSER["Browser<br/>future hosted"] --> BFF["FastAPI BFF<br/>future / unimplemented"]
    BFF --> IDP["Auth0 Customer Identity Cloud<br/>future / unconfigured"]
    BFF --> PRE["Pre-auth pool/functions<br/>implemented foundation; future composition"]
    BFF --> AUTHM["Auth-mutation pool/functions<br/>future / unimplemented"]
    BFF --> AUTHU["Authenticated pool/UoW<br/>implemented foundation; future composition"]
    PRE -. "BFF decision; future" .-> AUTHM
    AUTHM -. "later authenticated request" .-> AUTHU
    SECRET["Secret manager<br/>future / unselected"] --> BFF
    SECRET --> IDP
    SECRET --> DBCREDS["Database credentials<br/>future deployment"]

    G16G["G16G historical four-table security head<br/>Closed / implemented"] --> G16I["G16I invitation removal<br/>current g16i0004 head"]
    G16I --> G16H["G16H public-registration architecture<br/>Auth0 selected / planning Closed"]
    G16H --> G16J["G16J AuthDB decomposition<br/>planning Closed / no runtime"]
    G16J --> DB1["AuthDB-1 attempt/audit foundation<br/>future / unimplemented"]
    DB1 --> DB2["AuthDB-2 activation/initial session<br/>future / unimplemented"]
    DB2 --> DB3["AuthDB-3 session lifecycle<br/>future / unimplemented"]
    DB3 --> DB4["AuthDB-4 lifecycle/operator controls<br/>future / unimplemented"]
    DB4 --> SVCS["Future auth/session services"]
    SVCS --> ADAPTER["Future Auth0 adapter"]
    ADAPTER --> COMPOSE["Future BFF composition"]
    COMPOSE --> REACT["Future React account UX"]
    REACT --> FORMATIVE["Future hosted formative testing"]
    FORMATIVE --> GATE2["Gate 2<br/>future / not approved / not started"]

    HIST["Invitation schema/function<br/>historical downgrade only"] -. "never ordinary signup" .-> G16H
```

The database/auth critical path is G16G → G16I → G16H → G16J → AuthDB-1 →
AuthDB-2 → AuthDB-3 → AuthDB-4 → provider-neutral services → Auth0 adapter →
BFF → React → report PostgreSQL → Project Records PostgreSQL → filesystem
migration → backup/restore/PITR → hosted formative testing → Gate 2. Provider-
method planning stays parallel until runtime joins.

## 46. Compatibility, privacy, and non-goals

G16H preserves **Bounded Hosted Research Workspace v1.0**, **Model H — Privately
Hosted Individual-Account v1.0**, exact 30/30 current inventory, `g16b0001` root,
and fixed v0.9 authority. At G16H decision time, `g16g0003`, three revisions, and
four business tables were current. G16I subsequently advanced current head to
`g16i0004`, four revisions, three business tables, eight policies, and two
pre-auth functions while preserving G16H's Auth0, opaque-session, Cookie/CSRF,
account-lifecycle, and invitation-free public-registration decisions.
[G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
subsequently freezes the four-part database sequence and exact future
`g16j0005` AuthDB-1 contract without creating runtime. Current head remains
invitation-free `g16i0004`; historical downgrade is not ordinary signup.

No tenant, application, domain, email account, provider terms acceptance,
credential, token, `.env`, PostgreSQL, Alembic, Docker, browser auth flow, model or
game provider request, route, Cookie, CSRF runtime, user/session, rate limiter,
audit table, hosted deployment, repository visibility action, Gate 2, PR, tag, or
Release is created. Public signup is selected architecture, not shipped behavior.

## 47. Verification boundary

G16H requires exact path scope; full material/staged diff review; staged/worktree
blob equality; `git diff --check`; heading/fence/table/Mermaid/relative-link and
official-link checks; claim-to-source and retrieval-date audit; strict UTF-8
without BOM, LF, final newline, whitespace/text-mode/privacy/secret scans; stale
invitation wording classification; current/future claim review; exact 30/30,
`g16b0001`, `g16g0003`, three-revision, four-table, G16G, and v0.9 preservation.

Ruff, mypy, pytest, offline CLI, frontend typecheck/Vitest/build, WebExtension
tests/build, browser acceptance, OIDC flow, email delivery, PostgreSQL, Alembic,
Docker, provider/model/game requests, penetration tests, and deployment tests are
**OMITTED — NOT PASSED**. G16G results remain historical evidence only.

## 48. Delivery

The approved path is direct fast-forward delivery: reuse the existing local-only
feature branch → exact eight-path material commit → fast-forward local `main` →
push only `main` → native/direct/GitHub reconciliation → compact two-path status
correction → second push and reconciliation. No feature-branch push, PR, merge
commit, force push, tag/Release, or metadata action is authorized.

Outcome A closes G16H planning only. Authentication database mutation, OIDC/
session services, Auth0 adapter, BFF composition, React account experience,
hosted acceptance, and Gate 2 remain not approved and not started.

## Later G16K implementation relationship

[G16K](contracts/identity/phase_6g_g16k_authentication_capability_oidc_attempt_and_minimal_security_audit_foundation.md)
later implements only the exact AuthDB-1 persistence/security foundation and
advances the database head to `g16j0005`. G16H's Auth0, opaque-session,
Cookie/CSRF, and account-lifecycle choices remain future composition; no provider
request, login, registration, user, or session issuance is implemented.

## Later G16L decomposition relationship

[G16L](contracts/identity/phase_6g_g16l_verified_account_activation_initial_session_issuance_critical_path.md)
later refines G16H's broad activation/session concepts into two AuthDB-2 sub-
slices. It freezes future `g16l0006` for absent-binding verified activation plus
one first application session and defers existing-binding sign-in, repeat
issuance, maximum, and eviction. G16H's Auth0, email-normalization, opaque-token,
Cookie/CSRF, lifecycle, and BFF decisions remain future and unchanged. No
AuthDB-2 object or authentication runtime is implemented.

## Later G16M implementation relationship

[G16M](contracts/identity/phase_6g_g16m_verified_self_registration_activation_and_first_application_session_foundation.md)
later implements the G16L AuthDB-2A first sub-slice at `g16l0006`: verified
absent-binding activation, one user/identity/first session, durable replay, and
bounded audit behind a function-only gateway. This does not change G16H's
decision-time history or implement Auth0 verification, provider-neutral services,
Cookie/CSRF, BFF routes, React account UX, account lifecycle, or hosted signup.
AuthDB-2B remains unapproved and unimplemented.

## Later G16N decomposition relationship

[G16N](contracts/identity/phase_6g_g16n_existing_binding_sign_in_repeat_application_session_issuance_critical_path.md)
later refines G16H's existing-binding/repeat-session concepts into two AuthDB-2B
sub-slices. It freezes only future `g16n0007`: existing-binding sign-in, repeat
application-session issuance, and a hard maximum of ten active sessions without
eviction. Eviction remains a descriptive, separately approved follow-on without
a revision or final phase number. G16H's Auth0, opaque-token, Cookie/CSRF,
lifecycle, and BFF decisions remain future and unchanged; G16N creates no
authentication runtime.

## Later G16O implementation relationship

[G16O](contracts/identity/phase_6g_g16o_existing_binding_sign_in_repeat_application_session_hard_cap_foundation.md)
later implements exactly G16N's existing-binding, repeat-session hard-cap child
at `g16n0007` behind the unchanged function-only auth boundary. This does not
rewrite G16H's decision-time history or implement Auth0, provider networking,
opaque-token generation, Cookie/CSRF, lifecycle, BFF routes, React account UX,
or hosted login. Stable least-recently-seen eviction remains unapproved.

## Later G16P planning relationship

[G16P](contracts/identity/phase_6g_g16p_stable_least_recently_seen_session_eviction_critical_path_decomposition.md)
later freezes future `g16p0008` as an in-place evolution of G16O's same canonical
sign-in function. It owns only stable count-ten victim selection, exact capacity
revocation/audit, neutral terminal-event ownership, historical v1/new-v2 replay,
one ACL-group delta, downgrade guards, and future verifier acceptance. It does
not rewrite G16H's Auth0, email-normalization, opaque-token, Cookie/CSRF,
AuthDB-3/4 lifecycle, BFF, or React decisions; it creates no migration,
authentication runtime, or hosted-login capability. Current head remains
`g16n0007` and eviction implementation remains separately unapproved.

[G16Q](contracts/identity/phase_6g_g16q_stable_least_recently_seen_session_eviction_runtime_foundation.md)
later implements only the frozen database eviction contract at `g16p0008`.
G16H's Auth0, opaque-token, Cookie/CSRF, AuthDB-3/4, BFF and React sequencing
remain future; G16Q adds no hosted authentication capability.

## Later G16R AuthDB-3A planning relationship

[G16R](contracts/identity/phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
later splits AuthDB-3 and freezes only future `g16r0009` for current-session
touch/idle refresh and local current-session revocation. Its database functions
accept already-validated UUID/digest/time/event/lock inputs. G16H continues to
own opaque-token decoding, HMAC keyring, CSRF and request checks, Cookie
set/clear, Auth0 logout separation, BFF sequencing, and React UX. G16R creates
no provider, Cookie, route, or hosted-authentication runtime.

## Later G16S current-session lifecycle implementation relationship

[G16S](contracts/identity/phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation.md)
later implements the database-only AuthDB-3A touch and local revocation
foundation at `g16r0009`. G16H continues to own Auth0, opaque-token, Cookie,
CSRF, BFF, browser-session, and logout sequencing. G16S performs no provider
logout or network call and adds no current authentication capability.

## Later G16T application-session rotation planning relationship

[G16T](contracts/identity/phase_6g_g16t_application_session_rotation_critical_path_decomposition_and_exact_migration.md)
later freezes the exact future AuthDB-3B database contract at planned
`g16t0010`: same-row/same-session rotation, no grace, one audit, and no active-
count change. G16H continues to own raw-token generation, HMAC keyring, digest
lock-key derivation, Cookie replacement, CSRF, Auth0 separation, BFF, browser
session, and React UX. G16T creates no provider, service, Cookie, route, or
authentication runtime; current head remains `g16r0009`.

## Later G16U application-session rotation implementation relationship

[G16U](contracts/identity/phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements G16T's exact database contract at current head `g16t0010`.
It preserves same-row identity, no grace, one exact audit, and zero active-count
change. G16H continues to own raw-token generation, HMAC keyring, digest-key
derivation, Cookie replacement, CSRF, Auth0 separation, BFF/browser behavior,
and React UX; none becomes current runtime in G16U.

## Later G16V owner-session management planning relationship

[G16V](contracts/identity/phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path.md)
later freezes the exact future AuthDB-3C database and persistence contract for
safe active-session inventory, a service-derived current marker, revoke-one-
other, revoke-all, and authenticated access narrowing. G16H continues to own
trusted current-session proof orchestration, token decoding and hashing, CSRF,
Cookie clear, Auth0 separation, BFF request handling, and React UX. G16V creates
no provider, service, Cookie, route, migration, or authentication runtime;
current head remains `g16t0010`.

## Later G16W owner-session management implementation relationship

[G16W](contracts/identity/phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements G16V's database/persistence contract at `g16v0011`, including
the safe summary and two function-only revocations. G16H still owns the future
trusted current-session service, token proof, Auth0 separation, BFF request
handling, Cookie clear, CSRF, and React UX. G16W composes none of those layers;
the filesystem-backed application remains 30/30 and AuthDB-4 remains future.

## Later G16X provider-neutral session-service decomposition relationship

[G16X](contracts/identity/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap.md)
later decomposes G16H's broad provider-neutral auth/session-service node using
Outcome B. SessionSvc-1 freezes the exact future opaque-token/keyring/digest/
advisory-key/current-proof/touch/safe-context contract. SessionSvc-2 preserves
and exacts G16H's separate session-bound `c1` CSRF and same-origin mutation-
guard boundary. SessionSvc-3 preserves the separate inventory/current-marker,
rotation, logout, and own-session orchestration boundary. G16H remains governing
authority for the token, Cookie/CSRF, Auth0, OIDC, lifecycle, BFF, and React
sequencing decisions. G16X creates no runtime: SessionSvc-1 is frozen but
unimplemented, while CSRF, OIDC, Auth0 configuration, BFF composition, Cookie
mutation, and React account/session UX remain future. AuthDB-4 remains a
separate track.

## Later G16Y SessionSvc-1 implementation relationship

[G16Y](contracts/identity/phase_6g_g16y_provider_neutral_opaque_application_session_token_keyring_current_session.md)
later implements the G16X SessionSvc-1 opaque token/keyring/digest/advisory-key,
current-proof, touch, and safe-context foundation. It is accepted but remains
uncomposed. G16H's decision-time Auth0/OIDC provider architecture and sequencing
are not rewritten: browser Cookie behavior, session-bound CSRF, provider
configuration/calls, FastAPI BFF composition, and React account/session UX all
remain future.

## Later G16Z SessionSvc-2 decomposition relationship

[G16Z](contracts/identity/phase_6g_g16z_session_svc_2_contract_freeze.md)
later further decomposes G16H's broad CSRF node without rewriting this
decision-time architecture. Future SessionSvc-2A preserves a separate CSRF key
family, private session-bound `c1` derivation, and safe bootstrap. Future
SessionSvc-2B preserves `X-GMI-CSRF`, Origin with Referer fallback, Fetch
Metadata, exact JSON media type, and same-origin mutation policy. SameSite
remains defense in depth. Both future runtimes remain unapproved,
unimplemented, and not started; Auth0/OIDC, Cookie delivery, BFF composition,
and React account/session UX remain future.

## Later G17A SessionSvc-2A implementation relationship

[G17A](contracts/identity/phase_6g_g17a_session_svc_2a_csrf_bootstrap_runtime_foundation.md)
later implements and accepts the provider-neutral session-bound `c1` bootstrap
foundation while leaving it uncomposed. G16H's decision-time architecture is
unchanged: Origin/Referer, Fetch Metadata, and exact JSON content-type
enforcement remain future SessionSvc-2B work, while browser Cookie delivery,
OIDC/Auth0 configuration and calls, FastAPI BFF composition, and React
account/session UX remain future. SameSite remains defense in depth rather than
the implemented bootstrap's enforcement boundary.

## Later G17B SessionSvc-2B contract-freeze relationship

[G17B](contracts/identity/phase_6g_g17b_session_svc_2b_contract_freeze.md) later freezes the exact
future provider-neutral same-origin JSON mutation guard while preserving G16H's
required defense conjunction. It fixes strict Origin with Referer-only-when-
absent fallback, exact `same-origin` Fetch Metadata, parameter-free
`application/json`, valid private session proof, and proof-bound c1 checks. Its
metadata-first order avoids malformed/cross-origin database touch without making
the public result a session oracle. This is docs-only; Cookie delivery, BFF,
OIDC/Auth0, routes, and complete browser CSRF protection remain future.

## Later G17C SessionSvc-2B implementation relationship

[G17C](contracts/identity/phase_6g_g17c_session_mutation_guard_runtime_foundation.md) later
implements and accepts the exact provider-neutral same-origin JSON mutation
guard frozen by G17B. The implemented conjunction remains metadata-first and
uses the existing private proof and c1 seams, but is deliberately uncomposed.
G16H's decision-time Auth0/OIDC architecture and SameSite defense-in-depth role
are unchanged. Browser Cookie delivery, BFF request/response integration,
OIDC/Auth0 configuration and calls, React account/session UX, and complete
browser CSRF protection remain future.

## Later G17D SessionSvc-3 contract-freeze relationship

[G17D](contracts/identity/phase_6g_g17d_session_svc_3_contract_freeze.md) later decomposes
SessionSvc-3 into bounded inventory, rotation, and revocation runtimes. It freezes
only the exact future 3A inventory/current-marker contract and reserves G17E
without approval. The future 3B direction accepts only typed provider-neutral
safe browser metadata classified by transport/BFF and maps it to the existing
database contract; raw User-Agent, IP address, provider request objects, Cookie,
proof, and digest remain excluded from public/browser surfaces. G16H's Auth0/
OIDC, SameSite, Cookie/CSRF, BFF, and React sequencing remains unchanged and
future. G17D adds no runtime or current application edge.

## Later G17E SessionSvc-3A implementation relationship

[G17E](contracts/identity/phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) later
implements and accepts the owner-safe active-session inventory foundation frozen
by G17D/G17D.1. The service publishes only closed browser/OS family metadata and
safe timestamps, derives exactly one current marker from the resolved session,
and retains no raw Cookie, token, digest, proof, User-Agent, or IP surface.
CurrentSessionService may perform its existing touch; the inventory read itself
is explicitly rolled back and adds no mutation, commit, or audit. G16H's Auth0/
OIDC, SameSite, Cookie/CSRF, BFF, and React sequence remains future. G17E is
uncomposed and creates no current-application edge.

## Later G17F SessionSvc-3B contract-freeze relationship

[G17F](contracts/identity/phase_6g_g17f_session_rotation_contract_freeze.md) later freezes the
provider-neutral rotation-service contract without composing browser transport.
It preserves G16H's clear-on-known-terminal and retain-on-generic-or-transient
semantics: guard `invalid_session` clears, while the rotation function's generic
`unavailable` retains because it may represent a later lawful touch rather than
terminal Cookie invalidity. No second resolution or lifecycle oracle is added.
Auth0/OIDC, Cookie serialization, BFF, and React remain future.

## Later G17G SessionSvc-3B runtime relationship

[G17G](contracts/identity/phase_6g_g17g_session_svc_3b_rotation_runtime_foundation.md) later
implements only the provider-neutral in-process rotation boundary frozen by
G17F. The guard supplies one private digest/observation result and owns the new
session-bound `c1`; one exact codec issues the fresh `s1`; one existing auth UoW
rotates the row. Known guard invalidity clears, generic database unavailable
retains without a second-resolution oracle, and commit ambiguity requires
reauthentication. G16H's Auth0/OIDC selection and future Cookie attributes,
header serialization, BFF response, browser receipt, CSRF delivery, and React
sequence remain unimplemented. G17G is uncomposed and preserves 30/30.

## Later G17H SessionSvc-3C contract-freeze relationship

[G17H](contracts/identity/phase_6g_g17h_session_revocation_contract_freeze.md) later exactizes the
provider-neutral local revocation service without composing browser or provider
transport. It reuses `CookieDisposition`: current/all durable success clears,
one-other success retains, generic unavailable retains, and commit/close
ambiguity clears only where the current session may have been revoked. The
service returns no provider-logout intent or token. Future BFF owns Cookie
clearing and provider-logout orchestration; provider-neutral OIDC owns the
protocol, Auth0 owns provider-specific configuration/call, and provider failure
never restores committed local revocation. G16H's Auth0 selection, SameSite,
Cookie attributes, CSRF/BFF/React sequence, public-registration model, and Gates
remain unchanged. G17I is reserved but unapproved; G17H is docs-only and
preserves the current 30/30 application.

## Later G17I relationship

G17I separately implements local own-session revocation orchestration for
current, one-other, and all sessions. It deliberately returns only a Cookie
disposition intent and never executes browser Cookie mutation or Auth0/provider
logout. The latter remains later BFF/OIDC ownership after the local transaction;
provider failure cannot restore a committed revocation. G16H's Auth0 selection,
Cookie attributes, CSRF sequence, registration model, and Gates remain unchanged.
G17I remains uncomposed and the application remains 30/30.

## Later G17J OIDC transaction-key alignment relationship

[G17J](contracts/identity/phase_6g_g17j_oidc_core_first_runtime_contract_freeze.md) later finds that
G16H's decision-time grouped active/retiring OIDC sealing/HMAC statement was not
an executable zero-downtime transaction-HMAC rotation contract when combined
with the raw-only transaction Cookie and AuthDB-1's lack of HMAC key-ID columns.
G17J preserves that historical context but is the later exact authority: the
future Cookie is `t1.<eight-character-bundle-id>.<43-character-raw-handle-wire>`,
and the non-secret bundle ID selects three independent handle/state/nonce HMAC
keys before exactly one AuthDB-1 consume call. One active and zero to two
retiring bundles use an exact ten-minute planned retirement window; unknown or
removed IDs fail closed, and emergency removal invalidates affected attempts.
PKCE sealing remains a separate AES-256-GCM keyring keyed by the existing
`sealing_key_id`, with its own active/retiring rules. G17J is planning-only,
reserves G17K without approval, and implements no dependency, runtime, provider,
Auth0, BFF/Cookie transport, database, or current application change.

## Later G17K OIDC initiation runtime relationship

[G17K](contracts/identity/phase_6g_g17k_oidc_authorization_initiation_runtime_foundation.md)
later implements and accepts G17J's first provider-neutral runtime exactly. It
materializes the K2 transaction-Cookie wire, independent transaction-HMAC bundle,
PKCE S256 verifier sealing, canonical AAD, and one AuthDB-1 attempt-creation
service. The Cookie and authorization request remain private intents; G17K does
not perform an HTTP redirect or `Set-Cookie`, access discovery/JWKS/token
endpoints, validate JWTs, consume a callback, activate/sign in an account, or
configure Auth0. G16H's selected provider, future Cookie attributes, CSRF order,
account lifecycle, abuse controls, and Gates remain unchanged.

## Later G17L OIDC protocol-adapter contract relationship

[G17L](contracts/identity/phase_6g_g17l_oidc_protocol_adapter_contract_freeze.md) later freezes the
one provider-neutral Runtime-2 family as two separately approved delivery
slices: G17M is reserved for strict HTTP/JSON, discovery, JWKS/cache, and
authorization adaptation; G17N is reserved for PyJWT, confidential token
exchange, JWK/JWS/signature, and ID-token claim validation. Its N2 terminology
keeps Runtime 2 claim-valid, Runtime 3 transaction-bound after nonce-digest
comparison, and Runtime 4 safe for authentication handoff after normalization.
For OIDC, G17L's later exact rule supersedes this document's descriptive broader
subject candidate: `sub` is 1..255 case-sensitive ASCII characters. Its v1
audience policy trusts only the configured client identity and rejects
additional audiences. G17L is docs-only; Auth0 configuration, protocol runtime,
BFF/Cookie transport, and the account lifecycle remain future.

## Later G17M OIDC protocol-metadata runtime relationship

[G17M](contracts/identity/phase_6g_g17m_oidc_protocol_metadata_runtime_foundation.md) later
implements and accepts only G17L Runtime 2A. It adds strict bounded JSON and one
HC1+HC4 Cookie-isolated HTTPX wrapper, S1 exact-origin discovery, bounded
discovery/JWKS caches and RSA projection, typed authorization adaptation, and a
provider-neutral façade. It does not configure Auth0, consume a callback, perform
token exchange or JWT validation, bind an identity, issue a session, or serialize
an actual redirect/Cookie/header. Runtime 2A remains uncomposed and not user-
facing; acceptance uses MockTransport with zero live provider requests. G16H's
provider selection, future Cookie attributes, CSRF order, account lifecycle,
abuse controls, and Gates remain unchanged.

## Later G17N OIDC token-validation runtime relationship

[G17N](contracts/identity/phase_6g_g17n_oidc_token_validation_runtime_foundation.md) later
implements and accepts G17L Runtime 2B without turning this planning document's
Auth0 selection into current composition. Provider-neutral confidential code
exchange, strict compact-JWS parsing, fixed-RS256 verification, E2 raw verified-
email staging, N2 nonce shape staging, optional hash validation, and a pure
provider extension-policy seam are now available only through direct-module
construction. Acceptance remains synthetic and offline. No Auth0 tenant,
application, Action, live endpoint, production client secret, callback consume,
nonce-digest binding, authentication Cookie, FastAPI BFF, account mutation, or
React lifecycle is created by G17N.

## Later G17O exact callback relationship

[G17O](contracts/identity/phase_6g_g17o_oidc_callback_orchestration_contract_freeze.md) is the
later exact authority for Runtime 3 while preserving this document's
decision-time Auth0, registration, Cookie-attribute, CSRF, lifecycle, abuse,
and Gate decisions. Runtime 3 is one
`OidcCallbackOrchestrationService.complete_callback` method over one
discriminated authorization-code/provider-error request family. The BFF owns
raw parsing and eventual transport; the service owns typed/cryptographic
Cookie/state proof.

The exact callback sequence consumes once in AuthDB-1, validates the complete
projection, commits and closes, and only then may unseal PKCE and perform at
most one Runtime-2 exchange. Exact consume `unavailable` also commits because
the current database function may own terminal/audit effects. The
provider-error branch performs zero exchange. T1 directs `clear_cookie` on
every typed terminal path, F1 maps Runtime-2 configuration unavailable to the
existing `provider_unavailable` category, and one request-local K2 bundle owns
handle, state, and later nonce proof without reselection.

Runtime 3 returns only private transaction-bound identity/handoff material and
preserves raw verified email. Runtime 4—not Runtime 3—owns normalization,
issuer+subject lookup, AuthDB-2 mutation, and application-session issuance.
G17O is documentation only; G17P is reserved but unapproved, and no callback,
Auth0, BFF, Cookie, or application capability is implemented here.

## Later G17P callback-runtime relationship

[G17P](contracts/identity/phase_6g_g17p_oidc_callback_orchestration_runtime_foundation.md) later
implements and accepts the provider-neutral Runtime-3 callback service frozen by
G17O. It consumes the existing AuthDB-1 attempt, unseals PKCE, invokes one
injected Runtime-2 exchange, binds nonce with the same K2 bundle, and emits only
private transaction-bound handoff material. It remains uncomposed and not
user-facing. Runtime 4 email normalization, issuer-plus-subject lookup,
AuthDB-2/account/session orchestration, an Auth0-specific adapter, and BFF
route/Cookie/redirect composition are still required and remain future. This
later relationship does not rewrite G16H's decision-time history.

## Later G17Q Runtime-4 exactization relationship

[G17Q](contracts/identity/phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later freezes the provider-neutral Runtime-4 boundary without rewriting this
document's decision-time history. Its collision key is exactly
`casefold(NFC(local)) + "@" + canonical_ascii_domain`, with no second NFC after
casefold. Domain handling uses direct `idna` 3.19.x, Unicode table 17.0.0,
UTS-46 nontransitional processing, STD3 enabled, strict IDNA2008 validation,
canonical round trip, and rejection rather than stripping of a trailing root
dot. All mutation-capable instances must run one homogeneous Python,
`unicodedata`, `idna`, IDNA-table, and normalization-profile generation.

G17Q also selects R1 for absent-binding sign-in, S1 for existing-binding
sign-up, C1 for the request-local application-session credential intent, and K1
for a dedicated auth-mutation HMAC keyring. Future G17R owns normalization and
security primitives; future G17S owns pre-auth routing, AuthDB-2 composition,
and credential handoff. Both are reserved only. No Auth0 tenant, provider
adapter, BFF, route, Cookie, runtime, dependency, or application composition is
created by G17Q.

## Later G17R normalization-profile implementation relationship

[G17R](contracts/identity/phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements the provider-neutral `gmi_verified_email_v1` profile with
direct `idna>=3.19,<3.20` ownership, Unicode table 17.0.0, UTS-46
nontransitional mapping, STD3 enforcement, strict IDNA2008 round trip,
`casefold(NFC(local))` with no second NFC, trailing-dot rejection, and an
effective 254-byte final limit. It also implements the dedicated K1 keyring and
pure lock/replay builders. These direct modules remain uncomposed and not
user-facing; they create no Auth0 tenant/adapter, BFF, route, Cookie, account
linking, or application-session orchestration and do not rewrite G16H's
decision-time history.

## Later G17S authentication-handoff implementation relationship

[G17S](contracts/identity/phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later consumes G17R normalization and implements the provider-neutral AuthDB-2
handoff application service. The service uses issuer-plus-subject pre-auth only
as a routing hint, then lets one current activation or sign-in function recheck
durable authority. It issues one opaque application-session token and publishes
only a private credential intent after commit and close. Auth0, the BFF,
transaction/application-session Cookie serialization, CSRF bootstrap, and
browser authentication remain uncomposed and not user-facing; this relationship
does not rewrite G16H's decision-time history.

## Later G17T Auth0 exactization relationship

[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
later closes G17S as Pass and exactizes this document's broad Auth0 direction
without rewriting G16H's decision-time history or dated commercial evidence.
It selects P1/A1/C1/T1/I1/S1/L1/M5/D2: one thin direct-module profile over the
unchanged provider-neutral runtimes; fixed sign-in/sign-up decoration; a strict
four-key signed Post-Login attestation; isolated development, staging, and
production tenants; a production custom-domain issuer before its first account;
one-secret quiesced rotation; mandatory local-first logout; hybrid IaC plus
sanitized readback; and a profile/tenant/BFF sequence.

GMI selects a 1..35-character alphanumeric/hyphen Database Connection name as a
cross-surface restriction; Auth0's Management API currently advertises a larger
128-character maximum, so 35 is not represented as a universal provider limit.
The ID-token-only claim is named under an unresolved GMI-controlled HTTPS
namespace and contains exactly `v=1`, stable `connection_id`,
`connection_strategy=auth0`, and `password_method_present=true`. The Action
checks exact client, connection ID/name/strategy, verified email, and a `pwd`
authentication method. The password flag means the Auth0 session includes a
password first-factor method; it proves neither fresh authentication nor MFA.

Each tenant will have one confidential Regular Web Application with only
Authorization Code, PKCE S256, `client_secret_basic`, RS256, and `openid email`;
one Auth0 Database Connection enabled for only that client; New Universal Login,
Flexible Identifiers, Identifier First, unique email, password, public signup,
OTP email verification, and provider reset; and no audience, refresh/offline,
social, passwordless, passkey, enterprise, Organizations, linking, custom DB, or
migration. Staging and production require Resend; development's built-in email
is testing-only. Region, tenant name, production domain, and application origin
remain explicit approval gates.

M5 requires a future exact engine/provider pin. The Auth0 Terraform Provider
1.56.0 observation is dated 2026-09-05 only; Terraform `sensitive` does not
exclude a value from state, the current write-only client-secret field requires
Terraform 1.11 or later, and OpenTofu equivalence remains unresolved. S1 permits
only one token POST for one code and no secret fallback. L1 requires local
revocation and Cookie clear; OIDC provider logout is optional and separate,
legacy/federated logout is excluded, and Back-Channel Logout remains post-v1.0
or separately gated. G17T creates no tenant/IaC/runtime/BFF artifact; G17U is
reserved but not approved.
