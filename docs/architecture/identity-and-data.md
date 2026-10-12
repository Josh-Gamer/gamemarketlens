# Identity, session and data ownership

The protected surface composes existing AuthDB/SessionSvc/BFF/React owners. OIDC validation and callback orchestration precede committed application-session issuance; opaque cookies and server-owned authorization are not frontend configuration. React uses typed same-origin transport and epoch isolation. Soft checks retain same-epoch subtree/layout while hiding/inerting private content; hard invalidation clears it.

[Runtime baseline](../project/runtime-baseline.md) owns adopted V2/required-check/application limits and current error semantics, including the r5ri0026 authorized empty revocation-intent read. Historical V1/default-off compatibility remains tested; it is not today's observed policy. A sensitive confirmation does not automatically invalidate the ordinary session. Expiry/revocation prevents new source/model/publication work while lawful settlement of already incurred usage remains bounded.

The [bound completion successor](../project/bound-product-completion.md) separates
an already-incurred product receipt from new authority. On its exactly admitted
catalog, a narrow runtime function validates the original session and immutable
operation/request/stage/cost bindings, then records completion and daily fees in
the owning global-fee transaction. Fresh dispatch, reads and publication retain
their independent checks. The runtime baseline identifies actual production
adoption; compatible code alone does not adopt the successor schema.

The [versioned idle60 successor](../project/session-idle60-recovery.md) supports
new60-minute idle sessions while preserving existing V2 deadlines and the
four-hour absolute limit. Schema installation and policy activation are separate;
passive polling cannot extend either deadline. Re-login restores the same
owner-scoped saved product without another model call. The runtime baseline owns
which policy is actually adopted, independently of the30-minute product budget.

Optional session-confirmation reads retain their own local error and explicit
read-only retry. A successful login check does not erase a failed confirmation
read. SC24's forward repair classifies ended records as empty after current
owner/session validation; a live pending binding conflict remains forbidden.
[Read recovery evidence and adoption gates](../project/session-confirmation-read-recovery.md)
separate isolated verification from production adoption. Finite diagnostic labels
distinguish HTTP, authorization and stored-confirmation rejection without logging
credentials or private request contents.

[Typed password observations](../project/r5-new-account-password-observation.md) distinguish a valid timestamp, a qualified absent property and unavailable/contradicted state. With the additive schema explicitly adopted, the trusted first-binding handoff commits its minimal binding before independent checking, then issues a session only after durable completion, separate confirmation and the final issuance commit. No GET creates an owner or research allowance; numeric history and Action signals prevent fallback to absence. Prior-schema numeric behavior remains supported. Production adoption and real first entry require their own bounded acceptance.

[Custom-domain issuer migration](../project/auth0-account-domain-migration.md) is an
explicit account-preserving transition. It keeps exact issuer validation and
internal owner UUIDs, never joins accounts by email, and requires re-login by
revoking old sessions. Management token/API traffic uses a separately pinned
Auth0 tenant origin. Installation does not perform the production cutover.

[Hosted login language](../project/auth0-login-languages.md) is a finite website
presentation preference passed through the shared authorization adapter as
`ui_locales`. Report-local language scopes do not control it. Unsupported or
missing values fall back to English; OAuth state/nonce/PKCE, callback validation
and session/account ownership are preserved.

Auth0's supported application default-login URI points to the ordinary
HTTPS /login route; the tenant default is the same fallback when there is no
application entry. Password-reset success returns there with an explicit
sign-in action, rather than using the OAuth callback or issuing a session.
The [native brand/reset theme receipt](../project/auth0-brand-reset-return.md)
records exact production fields and separate browser acceptance. Existing
credential, connection, permission and OTP protections are unchanged.

PostgreSQL capability roles, function-only principals, transaction-local ownership and forced RLS retain separation between pre-authentication, authenticated owner data and operator activities. Exact catalog/fingerprint acceptance belongs to each material record. No startup DDL, secret reading, schema downgrade or provider administration is implied by this guide.

[G16A](../phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md) owns canonical artifact/migration/recovery boundaries. [G16H](../phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md) retains lifecycle obligations with explicit later supersession. [G17AH](../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md) remains the sole34-row/DA authority.

Report deletion, account disable_preserve_data, full account closure, owner export and backup disposition are distinct. Real export/full closure/current recovery remain open; synthetic acceptance is not a production restore. [Custody](../project/custody.md) preserves object deadlines and incident unknowns. Folder names under project/operations/history/archive confer no privacy protection.
