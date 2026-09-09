# Phase 6G-G17X — Auth0 IaC Engine/Provider Selection, Resource Coverage and State/Secret Contract Freeze

Status: **Closed planning decision; no IaC or runtime implementation.**
Decision/read date: **2026-09-06**. This is G17V **W2** only.
The original offline candidate subsequently shipped as G17Y; historical
execution/waiver records below retain their dated scope. Actual provisioning
remains unaccepted.
[G17AH](phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md)
is current release-critical authority: its restricted profile selects actual
v1.0 operations and six deployment acceptance classes. Generic proof expansion
is paused; incomplete Full L3 remains research completeness, not a universal
release gate. The resource matrix below is a capability inventory, not blanket
admission. Historical W8-first dependencies and estimates are superseded for
current scheduling only; actual security/readback/custody and product tiers stay.
The profile is declared, not implemented or verified by this documentation.

## 1. Authority, predecessor closure and scope

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains the Model H / Bounded Hosted Research Workspace v1.0 authority.
[G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md),
[G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md)
and [G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
retain persistence/recovery, account/security and AuthDB-4/lifecycle boundaries.
Read their historical proposals with later implementation relationships.
[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
owns P1/A1/C1/T1/I1/S1/L1/M5/D2;
[G17V](phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md)
owns W1–W9 and the Action contract. I1 is the permanent production issuer/custom
domain decision; M5 is declarative IaC primary plus bounded exceptions.

The user supplied the independent conclusion **Pass — bounded offline G17W
foundation accepted, with explicitly recorded auxiliary-check and cleanup
waivers.** That review examined GitHub main/commit/compare, G17W source/tests,
implementation authority, AGENTS rule amendments and status records. It found
no blocking correction to G17W, G17U or Runtime 1–4. It did not rerun Setup,
Python, Node, pytest, CLI or live acceptance. Approval-history evidence comes
from user-supplied Codex reports and repository execution records; Git proves
changes, not the unseen approval conversation. This task does not claim to
have seen missing approval messages.

[G17W](phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
is accepted only as its bounded offline build/test foundation. Its task
temporary-directory cleanup and final combined static check each remain
**User-waived — NOT PASSED**. Artifacts remain retained. G17U cleanup remains
user-owned and unverified. Neither predecessor's external directories were
inspected, traversed, read or deleted here. This document neither reruns nor
rewrites historical evidence or waivers. It implies no deployed Action,
tenant acceptance, browser login or hosted product.

Starting B was freshly verified as:

| Object | SHA | Tree | Sole parent | Title |
| --- | --- | --- | --- | --- |
| B / G17W status | b2bcab0c3240228d168a9a757a688d32626923fc | 4ea5dcdd35fb598033f246c6e8eec4ce86d9d114 | b0676ef694191eb1e6163bdeb43404e347638843 | docs: record Phase 6G-G17W push status |
| G17W material | b0676ef694191eb1e6163bdeb43404e347638843 | aa1533c4e1b68e508a62030d2d0cbf255ff39b25 | 0e286c3d136c5e9badc8b8045069b38b0993f76c | feat: add offline Auth0 Action artifact |

Native objects independently confirmed G17W material 11 paths, 6 added/5
modified, 2,212 additions/21 deletions; status 2 paths, 200 additions/2 deletions;
aggregate two linear commits, 13 unique paths, 2,412 additions/23 deletions.
Fresh native fetch, HEAD/main/origin/main/FETCH_HEAD, direct remote and GitHub
main agreed at B, ahead/behind 0/0. All 18 registered worktrees were clean;
checked operation/lock and proposed branch/path/PR conflicts were absent.
The successful ordinary HTTPS fetch required no proxy recovery.

Material scope is exactly this new Markdown authority and append-only
relationships in AGENTS, G17V and G17W. Every original byte of those three
files is preserved, including current proportional cleanup/final-static rules.
Only after successful material push/readback may handoff/history change.
There are no source/test/config/dependency/Environment changes and no IaC
configuration, script, lockfile, manifest, state, plan or generated artifact.
Examples below are future contracts, not executable artifacts delivered here.

## 2. Evidence vocabulary and selected toolchain

**D** means documented public capability; **V** means selected-version
source/schema/test evidence; **P** means a project-selected restriction;
**U** means unresolved or not executable-verified; **L** means later
live/readback acceptance. Reading an upstream test is V, never a local pass.
Public docs can describe a newer service capability absent from the pinned
provider; the provider's versioned schema/source takes precedence for its
execution interface. Official references and source owners are in Section 12.

Select **HashiCorp Terraform 1.15.9** as the only primary engine and
**auth0/auth0 1.56.0** as the only provider. The full address is
`registry.terraform.io/auth0/auth0`; HCL source shorthand is `auth0/auth0`.
Future root and owned module constraints are exact equality:
`required_version = "= 1.15.9"` and provider `version = "= 1.56.0"`.
No latest, prerelease, pessimistic/range constraint, unreviewed upgrade,
second engine, second registry identity or provider substitution is selected.

| Criterion | Terraform 1.15.9 — selected | OpenTofu 1.12.6 — evaluated, not selected |
| --- | --- | --- |
| Stable release/lifecycle | Official stable release 2026-08-19; includes child-module validation and go-slug security fixes. 1.16.1 is visible but its added features are unnecessary here. | Official stable release 2026-08-19; fixes credential exposure through OCI redirects and crafted-URL denial of service. |
| Provider compatibility | Provider v1.56.0 uses SDKv2 v2.40.1, plugin-go v0.31.0 and plugin-testing v1.12.0; main uses SDK `plugin.Serve`. Protocol-5 compatibility and provider's explicit Terraform 1.11+ write-only requirement support this choice. Exact binary combination remains U. | Protocol compatibility and ephemerality are documented; v1.12 ephemerality targets Terraform v1.12 semantics with a stated compatibility caveat. No reviewed Auth0 test establishes this exact engine pair. |
| Secret primitives | Ephemeral inputs from 1.10, write-only arguments from 1.11; provider config may consume ephemeral values. Provider implementation still controls alternative state paths. | Ephemeral/write-only capabilities also exist; changing engines does not repair ordinary secret fields in Auth0 provider. |
| State/recovery | Backend-managed encryption, S3 native lockfile support, versioned remote recovery; local state remains plaintext. | Optional client-side state/plan encryption is a meaningful advantage but introduces key/recovery responsibilities and format portability constraints. It is not secret exclusion. |
| Offline work | Versioned native mock-test language, validate/schema inspection; plugin acquisition and execution still need their own controlled environment. | Native mocks and plan-mode tests also available. Running both suites would add maintenance without closing the real-provider omission gap. |
| Platforms/integrity | Official windows_amd64 and linux_amd64 builds, SHA256SUMS and detached signature. | Same target OS/architecture releases with checksum/signature assets. |
| Licensing/distribution | v1.15.9 BSL 1.1; internal infrastructure use is the selected purpose. Do not bundle/resell Terraform or assert unrestricted competitive hosted distribution. | MPL 2.0 offers simpler distribution terms; provider is MPL 2.0 under either engine. |
| Maintenance judgment | Direct alignment with provider documentation/tests and required features outweighs adding another compatibility path. No HCP service purchase is implied. | Retained alternative for a future explicit rebaseline, not a hot-switch fallback. |

This is a source-backed technical decision, not certification, installed-tool
evidence or purchased support. No fixed support expiry/SLA for this exact
combination was established. Before future acquisition and every upgrade, the
toolchain owner must recheck release/advisory/support status. A new relevant
vulnerability or unsupported requirement blocks execution pending a reviewed
repin; latest-version discovery alone does not change the contract.

Provider v1.56.0 was released 2026-08-27. Its tag resolves to commit
`573bb7646fdcd2b4bb19064c36ae5622dfe0e876`. It includes connection data-source
secret-hiding and disabled-client association fixes; these are useful coverage,
not permission to consume all data sources. The selected features do not
require provider main/unreleased code. No binaries or provider tests were run.

The future root owns one reviewed `.terraform.lock.hcl` for windows_amd64 and
linux_amd64. A module owns constraints, not another lockfile. Engine integrity
is recorded separately because the provider lockfile does not pin Terraform.
Acquisition must verify official release checksums and signatures with an
independently trusted signer, exact version/OS/architecture and origin; release
asset digests alone do not establish signer trust. Registry package checksums,
signed upstream sums and both platform lock entries must agree. This task only
read their sources; it did not verify downloaded archives.

An upgrade is a separate small change: review release/schema/CRUD/secret and
license deltas, regenerate only the intended lock entries, rerun offline
contracts, then separately approved synthetic real-provider and non-production
acceptance. Preserve prior source, engine/provider packages and state format
evidence. A downgrade must first prove schema/state compatibility and secret
safety in an isolated restore; restoring an old state cannot undo remote
mutations. Never auto-downgrade, hand-edit provider state to force compatibility
or silently switch to OpenTofu.

## 3. Ownership and resource coverage

Future owners below are roles, not named people or provisioned accounts.
**B** is the human business/security bootstrap custodian; **I** is the
environment-specific IaC operator; **A** is the artifact/release reviewer;
**E** is email/DNS operations; **O** is hosted/backend/security operations.
One environment has one authoritative state per managed object. An exception
register records object/fields, reason, operator, approved action/budget,
sanitized before/after evidence, rollback and reconciliation owner.

The matrix abbreviates create/read/update/delete as C/R/U/D. Normal
resource CRUD never grants permission to perform that operation now.
Replacement, deletion, import, drift repair and credential-bearing refresh
remain separately reviewed operations.

| Requirement | Exact resource/API and attributes | Owner | Lifecycle and state/secret effect | Import, drift and rollback boundary | Evidence; blocking package |
| --- | --- | --- | --- | --- | --- |
| T1 account/team, three tenants, region, plan, custody | Auth0 Dashboard Create Tenant; no `auth0_tenant` tenant-creation API | B | Establish actual development/staging/production tenants and separate custodians/credentials; business decisions outside state | Record exact canonical domain, region, account/team/plan, ownership and timestamp; reconcile settings before I adopts them | D/V/P; W3 before W4 |
| Existing tenant settings | Provider `domain`; `auth0_tenant` | I | v1.56 create allocates a state ID then calls update on existing tenant; read queries settings; delete is a no-op, not tenant deletion | Import only known existing domain/settings under one state; removing state does not reset settings. Restore approved settings explicitly | V; W4/W5 |
| Initial provisioning M2M/grant | Dashboard M2M plus Management API authorization; future `auth0_client.app_type="non_interactive"`, `grant_types=["client_credentials"]`; `auth0_client_grant.client_id/audience/scopes` | B initially; distinct custody from ordinary I | Credential needed before provider can configure. Bootstrap principal and its own grant/secret remain outside the state it authorizes | Explicit manual bootstrap exception; exact grant readback and later least-privilege review. Never let ordinary I grant itself broader scope or destroy its recovery path | D/V/P; W3/W4 |
| Other explicitly approved management principals | `auth0_client_grant`, `subject_type="client"`, `organization_usage="deny"`, `allow_any_organization=false`, `allow_all_scopes=false`, exact scopes | B authorizes, I manages only named non-self objects | C/R/U/D; system grants cannot be modified/deleted directly; no wildcard scope adoption | Exact IDs and audience verified before import; no broad third-party defaults or recreated Management API resource server | V/P; W4; lifecycle principal is AuthDB-4 |
| Regular Web Application | `auth0_client.app_type="regular_web"`, `is_first_party=true`, `oidc_conformant=true` | I | C/R/U/D actual client; client ID is non-secret, creation may return a generated secret even if not persisted | One client per tenant; replacement changes identity and requires profile/render/BFF review; no automatic destroy | V/P/L; W4/W5 |
| URL allowlists | `callbacks` exact singleton HTTPS origin + `/api/v1/auth/callback`; `allowed_logout_urls=[]`, `allowed_origins=[]`, `web_origins=[]`, `allowed_clients=[]`, `initiate_login_uri=""` | I | Lists/strings persist; no wildcards, extra origins, query/fragment, IP literal or production localhost/HTTP | Empty lists must read back empty, not silently omitted/defaulted. Later optional L1 logout requires separate exact singleton approval | V/P/L; W4/W5/W8 |
| Grant/algorithm/auth method | `auth0_client.grant_types=["authorization_code"]`; `jwt_configuration.alg="RS256"`; `auth0_client_credentials.authentication_method="client_secret_basic"` | I, S1 secret custodian | Credentials resource owns endpoint method/secret. Grant list excludes implicit/hybrid, refresh, password, client_credentials, device and MFA extensions | Import/read may expose secret; Section 5 gate. No overlapping method owner on client data sources/other state | V/P/L; W4/W5 |
| PKCE/scope/audiences | Request `code_challenge_method=S256`, scope `openid email` in Runtime 1–4/G17U; `auth0_tenant.default_audience=""`, `default_directory=""` | Application contract + I | No invented application PKCE boolean; connection `options.pkce_enabled` describes federation, not this flow | No custom audience or offline_access in ordinary flow; no API resource server introduced to make C1 work | V/P/L; W5/W7 |
| ID-token TTL | `auth0_client.jwt_configuration.lifetime_in_seconds` | Security/B, implemented by I | Integer seconds, Optional+Computed; selected schema declares no numeric validator | 300 seconds remains candidate. Positive finite approved value and actual service/plan bounds must be resolved/read back; do not borrow access-token or SSO limits | V/U/L; W4 setting approval, W5/W7 |
| Tenant SSO | `session_lifetime`, `idle_session_lifetime`, `ephemeral_session_lifetime`, `idle_ephemeral_session_lifetime`; `session_cookie.mode` | Security/B + I | Float hours; schema minima respectively 0.01/0.01/0.0167/0.0167; mode persistent/non-persistent | Values/mode and service/plan maxima unresolved; require idle <= absolute and live behavior. Not GMI Cookie/session TTL | V/U/L; W4/W5/W7 |
| Hosted database connection | `auth0_connection.strategy="auth0"`, `name`; `options.enabled_database_customization=false`, `import_mode=false`, `requires_username=false` | I | C/R/U/D user-store identity; source does not authorize moving users or destructive recreation | Name follows G17U 1..35 subset; no custom scripts/automatic migration. Deletion/replacement requires lifecycle approval and inventory | V/P/L; W4/W5 |
| Flexible Identifiers: email only | `options.attributes.email.identifier.active=true`, `default_method="password"`; `email.profile_required=true`, `email.unique=true`, `email.signup.status="required"` | I | Nested attributes, not an imaginary standalone toggle. `unique` is creation-only; changing existing value requires recreation | Confirm service enums/defaults and full normalized readback; never recreate a user store to repair drift automatically | V/D/P/L; W4/W5/W7 |
| Verification OTP | `email.signup.verification.active=true`, `email.verification_method="otp"` | I + E | Provider fields are bool/string; verification/status strings lack schema enum validation | Service OTP semantics and effective fields require W5/W7. Verification OTP is not passwordless login; documented 900-second verification OTP lifetime does not approve ID-token TTL | V/D/P/L; W4/W7 |
| No phone/username or passwordless | `options.attributes.phone_number.identifier.active=false`, `profile_required=false`, `signup.status="disabled"`, `signup.verification.active=false`; corresponding username identifier/profile/signup disabled; `options.authentication_methods.password.enabled=true`, `passkey/email_otp/phone_otp.enabled=false` | I | v1.56 names the phone factor `phone_otp`, not separate sms_otp/voice_otp attributes | No separate email/sms passwordless connections, voice flow, passkey connection or phone provider. Missing/ignored disable fields block acceptance | V/P/L; W4/W5/W7 |
| Signup/reset/login prompts | `auth0_prompt.universal_login_experience="new"`, `identifier_first=true`, `webauthn_platform_first_factor=false`; connection `options.disable_signup=false`, `disable_self_service_change_password=false` | I | Tenant-wide prompt singleton; provider-owned reset and signup remain enabled | Prompt changes can affect all clients; no UI script fallback. Test verification/reset separately, not mock success | V/D/P/L; W4/W7 |
| Password strength | `auth0_connection.options.password_policy`: none/low/fair/good/excellent; optional `password_history/password_dictionary/password_no_personal_info/password_complexity_options` | Security/B + I | Preset is string; extra blocks have their own schema and entitlement constraints | No preset or extra numeric value selected. Freeze exact reviewed field set and service bounds before W4; no parallel password_options policy | V/U/L; W4/W7 |
| Attack protection | `auth0_attack_protection.breached_password_detection`, `brute_force_protection`, `suspicious_ip_throttling`, plus explicit bot disposition; connection `options.brute_force_protection` | Security/B + I | Singleton security settings; nested enabled/shields/method/mode/max_attempts/rate values persist | Exact settings/thresholds unselected. Provider warnings or entitlement omissions are failures to accept, not harmless success; Section 4 | V/U/L; W4/W5/W7 |
| Enabled clients | One `auth0_connection_clients.connection_id`, `enabled_clients` exact singleton login-client ID | I | Authoritative complete association set; disabling associations affects login | Do not mix `auth0_connection_client`, plural manager, dashboard edits or another state. Inventory before adoption; unexpected associations stop | V/P/L; W4/W5 |
| Excluded identity surfaces | No social/enterprise/passwordless connections, Organizations/roles/permissions/account-linking resources; client `organization_usage="deny"`, no default organization | I verifies explicit exclusion | No implicit default connections; no automatic email-based linking/merging | Inventory existing tenant resources; unowned resources block convergence rather than being silently deleted. Read back related client/tenant defaults | P/V/L; W3/W5 |
| Tenant defaults/security flags | `enabled_locales=["en"]`; `flags.enable_client_connections=false`, `enable_dynamic_client_registration=false`, `enable_public_signup_user_exists_error=false`, `enable_legacy_profile=false`, `enable_idtoken_api2=false`, `allow_legacy_delegation_grant_types=false`, `allow_legacy_ro_grant_types=false`, `allow_legacy_tokeninfo_endpoint=false`, `no_disclose_enterprise_connections=true` | Security + I | Explicit booleans; public-signup flag is inverse of suppressing account-existence disclosure | Check versioned schema and effective service readback for all required flags; omission/unsupported setting requires decision, never ignore_changes | V/P/L; W4/W5 |
| Action code/version | `auth0_action.name/code/runtime/supported_triggers/deploy`; computed `version_id` | A approves, I writes | Code string in state is non-secret; runtime node22, trigger post-login/v3; draft/deploy separate | Import only approved Action with no unmanaged secrets; rendered artifact and deployed-version verification in Section 6 | V/P/L; W4/W5 |
| Ordered binding | Only `auth0_trigger_actions.trigger="post-login"`, ordered `actions { id, display_name }` | I owns entire trigger list | Update replaces full binding list; delete sends empty list and unbinds all; ID is Action ID | No singular `auth0_trigger_action` or second state. Existing unknown Action/order blocks adoption. Section 6 governs rollback | V/P/L; W4/W5 |
| Auth0 email/Resend transport | Native Management API email-provider `name="resend"`, `enabled`, `default_from_address`, `credentials.api_key`; pinned `auth0_email_provider` lacks resend and write-only credentials | E external whole-object ownership selected by G17AH | Full object excluded from Terraform; no SMTP workaround or partial Dashboard co-owner | Actual account/key/configuration/send scope, custody and sanitized readback require separate approval; ownership selection alone grants no execution | D/V/U; actual W4 acceptance pending |
| English verification/reset templates | `auth0_email_template.template/body/from/subject/syntax/enabled/include_email_in_redirect/url_lifetime_in_seconds`; names include verify_email_by_code, reset_email, reset_email_by_code; syntax liquid | E content review, I template objects only | Non-secret template source persists; include_email_in_redirect=false; exact active reset variant/URLs/lifetime require approval | Verify actual OTP/reset template selected by service. From is explicit; Reply-To is absent from this schema and unresolved, not invented | V/P/U/L; W4/W7 |
| Sending domain and service operations | External Resend/domain owner: SPF/DKIM/DMARC, From/Reply-To disposition, quota/suppression/bounce/complaint/outage | E + business owner | DNS and Resend account/secret outside this provider/state | No automatic DNS/provider dependency or purchase. Exact DNS/ownership/delivery evidence and recovery required | D/P/U/L; W3/W4/W7 |
| I1 custom domain/TLS | `auth0_custom_domain.domain/type/tls_policy`; `auth0_custom_domain_verification.custom_domain_id`; status/verification and origin_domain_name readback | I + DNS owner, B approves identity | Select auth0_managed_certs and recommended TLS policy technically; no real domain. self_managed_certs excluded: verification may return sensitive cname_api_key | Create domain -> external DNS -> verify -> issuer/endpoints/readback. Do not change production issuer after accounts as routine drift repair | V/D/P/L; W4/W8 |
| Optional provider logout | `auth0_tenant.oidc_logout.rp_logout_end_session_endpoint_discovery`; later exact logout allowlist | Separate L1 owner | Metadata boolean only; no route/Cookie or logout runtime | Minimum local logout remains; no id_token_hint retention, v2/logout fallback or back-channel implementation | V/P/U; future L1/W9 |

## 4. Bootstrap guards, settings bounds and exceptions

Auth0 tenant settings are tenant-scoped; creating an `auth0_tenant` resource
does not create an account, choose a region, buy a plan or establish custody.
B must approve three distinct actual tenant identities and the initial
provisioning principal before any provider configuration. Before stage-one
creation, I verifies an approved non-secret record of logical environment,
canonical domain, issuer, planned object names and state/backend identity
against the independent tenant record and provisioning principal. Existing
objects require exact verified IDs. IDs of specifically approved new clients/
connections are explicitly pending until creation/readback; they are never
invented or required as inputs to their own creation. Pending IDs prohibit
final profile rendering, Action deployment and binding. Stage two requires
all four exact profile fields, namespace ownership and read-back IDs.
Empty or mismatched required stage inputs, cross-environment or unowned values
stop the operation. A hostname variable or workspace label alone is not proof.

Bootstrap creates the initial M2M/grant through a separately approved human
operation with MFA, bounded scope and custody; it is a documented exception
because the provider requires credentials before it can authenticate. The
bootstrap principal's grant/rotation/recovery remain independently controlled;
ordinary I cannot own its own privilege escalation or revoke its only access.
Future steady-state grants need exact endpoint-to-scope inventory, including
read scopes and provider call/retry behavior. Broad examples in provider docs
are not a least-privilege list. Unknown required scope blocks that operation.

Provisioning and future lifecycle M2M may legitimately use
`https://<canonical-tenant-domain>/api/v2/` as their separately named
Management API audience. Ordinary login has no custom/default API audience
and makes no Management API calls. Select the canonical tenant domain for
management token acquisition and Management API requests; keep its token/host
pair consistent. Authentication uses its separately approved issuer family,
including the permanent production custom domain. Never mix these audiences,
tokens or endpoint families. AuthDB-4 owns its separate lifecycle principal,
block/unblock/delete/export operations and event authenticity, not the login
client or this initial scaffold.

Numeric/enum mapping does not approve values. ID-token lifetime is integer
seconds without a v1.56 schema range; its service maximum is unverified here.
The four SSO fields are hours with schema minima in the matrix; service/plan
maxima remain unverified. Require positive finite reviewed values, idle <=
absolute, supported account plan and sanitized effective readback. No default,
300-second candidate or seven-day historical value substitutes for approval.

Attack mappings are exact: breached-password `enabled/shields/method` plus
`pre_user_registration.shields` and `pre_change_password.shields`;
brute-force `enabled/shields/mode/max_attempts`; suspicious-IP
`enabled/shields/pre_login.max_attempts/pre_login.rate` and
`pre_user_registration.max_attempts/pre_user_registration.rate`.
Attempts are integers >=0 in schema; rate is integer milliseconds >=0, a token
replenishment interval, not requests per second. Brute-force mode includes
count_per_identifier and count_per_identifier_and_ip. Schema acceptance of
zero does not select a safe threshold; service upper bounds and all values
remain W4/W7 decisions. Bot/CAPTCHA settings and entitlement require explicit
disposition; a provider warning about unavailable configuration cannot close
W5. Security defaults also require readback when Optional+Computed fields are
omitted from examples. No ignore_changes on a required security field.

G17AH selects external ownership of the entire Resend email-provider object
for release planning. Actual account/key/configure/rotate/send actions still
require named ownership, exact approval, custody and readback; none is granted
here. Secret-manager-to-approved-Auth0 injection stays outside Terraform
tfvars/state. Record provider/enabled/From/template owners, secret version
identifier (not value), least-privilege scope and sanitized readback.
E owns rotation/outage/suppression/DNS acceptance. The dated source finding is
native Resend support versus the pinned provider enum gap. No upgrade, SMTP
substitution, custom-email Action or mixed Terraform/Dashboard field ownership
is selected. Ciphertext state does not waive omission. Reply-To must be approved
absent or supported explicitly; this schema supplies no field for it.

Import is adoption, not proof of a clean state. Before every future import:
confirm tenant/object/owner and absence of competing state, inventory secret
read paths, approve sanitized expected configuration and rollback, then inspect
complete synthetic/import behavior before real credentials. Exported generated
configuration is not trusted authoring. Drift reports stop for unowned objects,
identity changes, security relaxations, secrets or destructive replacement.
Repair is reviewed convergence; no auto-apply and no silent normalization.

## 5. Complete secret, state and plan contract

### 5.1 Different guarantees

Sensitive masks normal display; it does not remove state/plan values.
Ephemeral variables/child outputs have execution-only value lifetime and may
flow only through permitted ephemeral contexts. Write-only arguments omit
that argument's value from state/plan; they say nothing about a second field.
Encrypted state protects retained plaintext from unauthorized storage access;
TLS protects transport. Secret-manager custody controls generation, access,
versioning, rotation and recovery. None of these six guarantees substitutes
for the others. No secret root output is allowed; Terraform root outputs
cannot be marked ephemeral.

| Sensitive path | Custody/injection and allowed future consumer | Complete persistence risk and required boundary |
| --- | --- | --- |
| Provisioning M2M secret or short-lived Management API token | B/O external token acquisition and secret custody; I receives explicit api_token only under G17AH, with provider client-credentials/CLI/dynamic acquisition disabled | The provider's general token-acquisition capability is excluded by this profile; actual token injection and network I/O still require acceptance. Never variables in tracked files, argv, logs, backend config, state resource or root output. Use sensitive+ephemeral inputs where configuration is needed; disable debug/CLI login. |
| Ordinary login-client secret | O generates/custodies high-entropy value and exposes the same approved version only to S1 and `auth0_client_credentials.client_secret_wo` | Ordinary `client_secret`, import/readback, data sources, failure state and historic artifacts are separate risks. Positive explicit version counter and actual adopted-path acceptance under Section 5.2/G17AH are mandatory before real use. |
| Provider-generated initial client secret | Auth0 may return it on client creation before replacement | Do not retrieve/export it as the delivery mechanism. Prove response handling, error/log redaction and computed-field omission with synthetic canaries; establish externally custodied final secret before enabling login. Failure/retry may leave a partial remote client. |
| Resend API key | E/O secret manager to separately approved native email configuration exception | v1.56 email api_key/smtp_pass are ordinary sensitive strings and are flattened from configuration into state. Entire email-provider resource/data source is excluded from Terraform. |
| Future lifecycle M2M secret | AuthDB-4/O separate secret identity, grant, audience and runtime | Not reused from provisioning/login; no initial-scaffold input, resource, output or lifecycle call. Its own full omission/rotation/event contract remains future. |
| Backend/CI credentials | O temporary workload/STS identity, child-process environment or platform injection | Never -backend-config secret arguments, committed config, user CLI config, plan uploads or Terraform secret data sources. Backend configuration may be copied into .terraform and plans. |
| GMI session/CSRF/normalizer/mutation-epoch keys and DB credentials | O/runtime and G16A/database security owners | Outside Auth0 state, module inputs/outputs and provider. Preserve key separation/rotation/recovery; no new provider dependency to fetch them. |
| Action profile/artifact | A owns four non-secret fields, source identity, complete bytes/hash/count | Values enter code/state/plans by design; provenance and environment binding are mandatory. No event.secrets, secrets/secrets_wo/dependencies/modules added to G17W Action. |
| Computed/read/data-source values | I inventories every schema/flatten path before adoption | Resource client.signing_keys is computed+sensitive and described as public certs, but generic maps are copied; encryption_key is another inspected edge. Both need canary proof, not assumptions from names. Data sources are forbidden in the initial scaffold. |
| Saved plans, state versions, backups, crash files, CI/cache artifacts | O restricts access, retention and incident custody | Inspect actual bytes with synthetic values, not UI masks. JSON show/output can reveal masked data. No real secret-state access or proof occurs here. |

Provider authentication inspection found v1.56 config
`domain/audience/client_id/client_secret/api_token/debug/cli_login/
dynamic_credentials`. Code rejects simultaneous api_token and client
credentials; do not rely on prose suggesting precedence. Select explicit
debug=false, cli_login=false and dynamic_credentials=false; prohibit
TF_PROVIDER_AUTH0_DEBUG, TF_LOG/TF_LOG_PROVIDER/TF_LOG_PATH and ambient CLI
keyring discovery. Provider schema does not make every auth input sensitive;
project ephemeral+sensitive and process/log controls remain necessary.
Configure creates management clients; token acquisition/data-source/refresh
activity can be external even when the user thinks they are only planning.
`plan -refresh=false` is not a zero-network guarantee.

### 5.2 Versioned client-secret findings and missing proof

At v1.56.0, credentials schema defines ordinary client_secret as
Optional+Computed+Sensitive, mutually exclusive with client_secret_wo.
The latter is Optional+Sensitive+WriteOnly; client_secret_wo_version is an
integer >=1, mutually required with it. This establishes an input capability.

The credential flatten function skips setting ordinary client_secret only
when client_secret_wo_version is present. Otherwise it writes the returned
client secret. The write-only branch does not explicitly purge a previously
persisted ordinary field. Update reads write-only raw configuration and sends
the secret when the resource is new or the version changes. The upstream
TestAccClientCredentialsWriteOnlySecret asserts absent ordinary/write-only
secret state on create and version-2 update, using client_secret_post.
It was read, not run; it does not establish this project's client_secret_basic,
import, pre-existing-state or full artifact behavior.

Resource auth0_client does not flatten client_secret, unlike
auth0_client/auth0_clients data sources. Those data sources have a separate
hide_client_secret switch; absence of a secret in one resource does not govern
another. The v1.56 connection data source also has its own hiding behavior.
Initial scaffold has no data sources at all. A future exception must enable
the exact hiding fields and prove every nested return path; it cannot rely on
a default. Credentials import is pass-through and can arrive without the
write-only version marker, exposing the ordinary read branch.

Deleting the credentials resource is not revocation-only: its v1.56 delete
handler resets regular_web/non_interactive clients to client_secret_post and
handles managed authentication credentials. Routine destroy is therefore
forbidden. Removing that block or an import/refresh failure cannot be treated
as safe secret retirement.

The original broad synthetic program retains fresh creation, write-only
lifecycle, response variants, ordinary-secret controls, data sources, computed
keys, import/legacy-state, partial failures/retries and backend/spill/history
responsibilities in the Master 34-row matrix. Full L3 remains incomplete.
G17AH pauses generic expansion and replaces this complete-program prerequisite
for v1.0 with acceptance of the actual restricted resources/fields/operations.

For actual adopted paths, inspect full Read/computed values, current/prior/
backup/saved-plan/log/error/recovery surfaces and retained history with suitable
positive/negative controls. Reuse only bounded E0–E4 evidence within its named
versions/paths and limitations; G17AG's final full regression remains
OMITTED BY USER — NOT PASSED. Mocked state is not provider persistence proof.
Unused imports/data sources/destroy/dangerous shapes are rejected, not declared
passed. A required actual-path proof or custody/failure gap still blocks that
operation. Real credentials and exact live budgets remain separately approved
and unverified.

Exclusion of required secret fields cannot be weakened to encrypted retention.
A reachable persistence hazard requires stop/remediation, separately approved
whole-object external ownership or rebaseline; never invent a provider field,
rename failure, or treat docs as implemented admission enforcement.

### 5.3 Injection, rotation, failure and recovery

No secret argv, shell history, tracked/untracked plaintext tfvars, plan artifact,
debug trace, resource metadata, root output, CI attachment or source constant.
A trusted secret manager may inject only the authorized child-process lifetime,
with restrictive process access and no environment dump; clear child values
at completion. Real secret-manager account/path/tool is unresolved. Do not
read .env, user keyrings or credentials here. Environment injection still
exposes data to authorized process inspection and requires hosted OS custody.

A named secret custodian advances the write-only version counter explicitly
for an approved rotation; never timestamp/random-driven rotation on every
apply. A counter proves an intended write, not current secret equality.
Secret verification uses sanitized authenticated behavior and version custody,
never secret readback/output to compare values. Non-secret drift may be
compared normally; unreadable secret value cannot be claimed no-drift.

S1 remains quiesced single-secret replacement: stop new OIDC attempts, wait
past the eight-minute attempt lifetime, drain callback/token work, stop affected
workers, replace the provider secret and external custody version, restart
with exactly one configured secret and perform approved acceptance. No
overlapping two-secret adapter, retry with an old secret or no-downtime promise.
An ambiguous provider update first requires reconciliation, not blind replay
of create/rotate or a new counter. Provider internal retry behavior must fit a
future operation budget; it does not alter the application's single token
POST/no-retry contract.

Any leak stops further delivery/execution. Security/O owns containment,
revocation/rotation, affected state/backup/CI/log inventory, access audit and
lawful retention/deletion. Adding _wo does not erase old versions, snapshots,
local files or artifacts. Migration requires approved quarantine/remediation
and evidence for every retained copy; backup expiry is not immediate secure
erase. Recovery restores configuration/identity consistency and a newly
approved credential version, never silently resurrects compromised material.

### 5.4 Backend separation and recovery

Retain **Amazon S3 with SSE-KMS and native use_lockfile** as the leading
backend candidate, not a purchased/provisioned backend. The built-in s3 backend requires no hashicorp/aws provider dependency.
Actual vendor/account/region/bucket/key/KMS/retention/secret-manager choices
remain business/O approval gates; non-AWS compatibility cannot be assumed.
HCP Terraform would require a separately reviewed cost/custody/retention
alternative decision, not a simultaneous second backend.

Future development/staging/production use separately authorized backend
identities and state keys, preferably separate buckets/accounts and KMS keys.
Logical keys distinguish tenant foundation from Action delivery if split;
each object still has exactly one owner. No shared credentials or access
solely separated by Terraform workspace names. Cross-state transfer is an
explicit sanitized non-secret identity record; forbid terraform_remote_state
access to another environment or credential-bearing whole state.

Require TLS, encrypt=true, approved kms_key_id, bucket versioning,
use_lockfile=true, one writer and CI serialization per state. Restrict readers,
writers and recovery operators independently. The engine's S3 contract needs
ListBucket scoped to the intended prefix, GetObject/PutObject for state,
GetObject/PutObject/DeleteObject for the .tflock object, and necessary KMS
permissions; ordinary state deletion is not a default runtime permission.
Bucket policy denies insecure transport and unrelated principals. Retention
and lock-object lifecycle must not prevent releasing a lock or accidentally
delete current state. No new DynamoDB locking dependency is selected.

O must approve exact history/backup retention days, legal deletion handling,
RPO/RTO, recovery access, audit trail and isolated restoration procedure before
remote init/apply. Do not borrow the application DB's retention number as the
IaC-state policy. Retain portable encrypted state snapshots and matching
source/lock/engine/provider versions in controlled custody. Recovery validates
lineage/serial, object ownership and real remote state before a reviewed plan;
force-unlock requires evidence the previous writer is dead. An old snapshot
is not authorization to recreate or delete remote objects.

Local backend is permitted only for synthetic offline test work with no real
credentials/resources. Production local-state fallback is forbidden; backend
failure stops and quarantines any engine-created recovery state/crash output.
Even with remote state, local spill, downloaded plans, .terraform backend
metadata, caches and CI artifacts require the same exclusion/retention review.
Encrypted state alone never closes Section 5.2.

## 6. G17W artifact seam, two-stage provisioning and Action lifecycle

The actual interface remains
`render_auth0_post_login_action(*, profile: Auth0ProviderProfileConfiguration)
-> bytes`. The four fields are client_identity, connection_id,
connection_name and attestation_claim_name. G17U validates client identity
1..255 UTF-8 bytes with no surrounding whitespace/control, connection ID
1..128 printable ASCII characters, connection name the existing 1..35 ASCII
subset, and the exact HTTPS claim namespace policy. The claim path is
/claims/auth0-session-attestation; its host must satisfy existing validation,
including excluded provider namespaces. Lexical validity is not ownership.

The renderer at B has blob
`6914f51e167dd3cf0ee42f35abc8f8dff67090f9`; its fixed sibling body has blob
`9d9b70d3d39b766265dce9847a07b84e343016b1`. Source commit is the verified G17W
material commit in Section 1. It builds the fixed preamble, immutable embedded
profile and complete body; strict UTF-8, no BOM/CR, exactly one final LF,
maximum 65,536 bytes. The body alone is 3,162 bytes, SHA-256
`1df71cbc69fd05e211c3c859b80ba8492b0279ea425817a09c2f4e91fbc7b913`.
G17W's canonical synthetic rendered bytes are 3,575 bytes, SHA-256
`c2e4a1287e92c0d5fef8b0c6458bc1ac15c30786b4a8b1813aee0b91a575d075`.
These are historical verified fixture identities, not a real deployment.

The dependency sequence is explicit:

1. Separately approve environment/business ownership and remote backend/
   credential omission gates; create/adopt only approved tenant settings,
   application and connection. Read back exact non-secret identities.
2. Produce a reviewed environment profile record: the four renderer fields,
   issuer/canonical management domain, source commit/body/renderer identities,
   approved settings and binding owner. No unknown/computed placeholder is
   acceptable as final input.
3. Outside Terraform plan/refresh, deterministically render complete bytes
   through G17W. Record full SHA-256/byte count/source/profile identity and
   review the artifact. Synthetic fixture identities can never be promoted.
4. Feed the immutable final artifact into Action code via file(path), with
   filesha256 checked against the reviewed digest and external exact byte-count
   check. This reads an existing artifact; it does not invoke the renderer.
5. Separately approve draft creation/deployment and the complete ordered
   trigger list; record Action ID, immutable deployed-version ID and runtime.
6. W5 retrieves the identified deployed version's decoded code string, encodes
   it strict UTF-8 and compares complete bytes/count/hash. Also verify runtime,
   trigger, dependencies/secrets absence and full binding order against the
   approved record. Then separately approved harness/live acceptance follows.

The foundation and Action stages may use two explicit non-overlapping roots/
states in later W4 design, or sequential reviewed operations with the same
owner; neither allows duplicate resource ownership. Their interface is the
sanitized profile/artifact record, not a secret state data source. Bootstrap,
build and approval are external gates; resource settings and binding can be
declarative. No local-exec, remote-exec, external data source, hidden script,
render-on-refresh, network expression or secret generation inside a plan.
The first scaffold in Section 7 models only a draft Action, not both W4 roots.

In v1.56 auth0_action C/U sends code, waits for build and deploys when
deploy=true; deploy=false only edits a draft. Computed version_id is not an
input selecting an old version. Resource read flattens Action code and
deployed-version ID; those values alone do not prove deployed-version code.
The flatten code has a node18-actions -> node18 normalization branch; the
project uses node22 and does not normalize a mismatch to pass.

Binding references Action IDs, not immutable version IDs. Treat redeploying
an already bound Action as activation-affecting immediately; a later binding
step cannot safely serve as the approval gate for that update. Initial
deployment precedes binding, but updates require approval/quiescence before
deployment. Draft, deployed version and active ordered binding are three
different facts. A built/deployed eventual-consistency delay requires bounded
readback, not duplicate deploy calls or falsely accepting the draft.

The sole binding manager auth0_trigger_actions replaces the full ordered
list; destroy unbinds all. No singular manager, second state or unowned
dashboard Action may share the list. Review every later Action because it
can replace/remove the same C1 claim; the initial owned set contains only the
approved G17W Action. Unknown additions or order changes stop acceptance.
Do not overwrite an existing tenant's unowned Action set.

For retirement, quiesce authentication and preserve fail-closed C1 behavior,
review the complete replacement/empty binding list, unbind through its sole
owner and verify it, then separately delete the Action if authorized. Never
delete a live C1 dependency as routine destroy. prevent_destroy can guard a
configured resource's destroy plan, but does not prevent updates, out-of-band
operations or removal of the configuration block. It is supplementary.

Rollback redeploys reviewed prior complete bytes as a new version and verifies
the active version/binding; provider-console version reversion is only a
separately approved incident exception with immediate IaC reconciliation.
Old deployed-version IDs are evidence, not writable pins. Profile/client/
connection/name/namespace, runtime, body or binding changes require fresh
artifact/deployment review as applicable. Any exact-byte mismatch is a stop
requiring diagnosis and new review, never whitespace/JSON/semantic
normalization. API JSON escapes are transport, not the byte comparison target.

## 7. Exact next candidate — separate approval required

**Credential-Free Auth0 IaC Scaffold and Offline Contract Verification** is
a descriptive candidate with no assigned final phase number. It is a
coherent single-resource offline slice, not W3–W9 implementation. The exact
future material allowlist is:

| Future path | Sole responsibility |
| --- | --- |
| infrastructure/auth0/offline/main.tf | Root exact engine/provider constraints, fixed synthetic provider posture, input validations, one local module and non-secret outputs; no backend/cloud block |
| infrastructure/auth0/offline/.terraform.lock.hcl | Reviewed root provider lock for windows_amd64 and linux_amd64 only |
| infrastructure/auth0/offline/tests/offline.tftest.hcl | All runs explicitly command=plan and explicitly select the auth0 mock; positive/negative contract cases |
| infrastructure/auth0/offline/README.md | Offline-only commands, provenance, failure classifications and remaining gates |
| infrastructure/auth0/modules/post_login_action/main.tf | Local module constraints, inputs, one auth0_action draft, preconditions and non-secret outputs |
| backend/tools/verify_auth0_iac_contract.py | Explicit offline verifier/child-process guard and external synthetic artifact preparation; no application import-time side effects |
| backend/tests/unit/test_auth0_iac_contract.py | Guard, exact argv/environment, invalid input/hash/path/mode and failure tests using synthetic data |
| docs/auth0_iac_offline_scaffold_contract_acceptance.md | Actual offline execution/evidence record, pins and limitations |
| AGENTS.md | Compact later implementation relationship only |
| docs/phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md | Compact W2 candidate implementation relationship only |
| docs/phase_6g_g17x_auth0_iac_engine_provider_resource_coverage_and_state_secret_contract_freeze.md | Compact later relationship/actual evidence only |

A later approved delivery may change only PROJECT_HANDOFF.md and
docs/history/milestone_history.md as status. Thus this candidate has eleven
material paths and two later status paths; no new implementation phase is
implied by the descriptive acceptance filename. No changes to G17W renderer/
body, G17U, runtime exports, dependency/config/Environment/CI files. These
paths are a future allowlist, not authorization to create them in G17X.

Root/module inputs are exactly:
execution_mode (string, root default and only value "offline");
profile (object with exactly the four G17U string fields);
artifact_path (string, existing absolute path under task-owned scratch);
artifact_sha256 (string, exactly 64 lowercase hex);
artifact_byte_count (integer number, 1..65536).
All are non-secret, non-ephemeral and non-sensitive because they describe only
synthetic source. No secret, token, tenant-domain, backend or live-mode input
exists. The module takes the last four inputs; root alone owns mode/guard.
Terraform structural type conversion alone must not be called exact key
validation: the verifier rejects unknown keys before constructing the typed
object. Profile validation reuses G17U before render; HCL checks mirror only
the needed lexical/hash/count shape, not a second authentication policy.

The root fixes provider domain="gmi-offline.invalid",
debug=false, cli_login=false, dynamic_credentials=false, with no actual
credential supplied. It always rejects live mode, including when ambient
credentials exist. The verifier rejects any incoming auth/cloud credentials
by name presence without reading values and builds a minimal allowlisted child
environment. No interactive prompt or fallback to Auth0 CLI/OS keyring,
user Terraform CLI config, cloud profile, metadata credential service,
TF_REATTACH_PROVIDERS, TF_CLI_ARGS*, TF_VAR_* or debug settings.

The verifier's future CLI is exactly
`python backend/tools/verify_auth0_iac_contract.py --mode offline
--terraform-executable <absolute-path> --provider-mirror <absolute-path>
--scratch-root <absolute-path> --engine-sha256 <64-lowercase-hex>
--provider-sha256 <64-lowercase-hex>`.
It accepts no other mode/flag, verifies the current platform's executable
identities against values derived from authenticated release packages, and
reports only outcome, versions, platform, artifact hash/count and named check
results. Failed checks return nonzero without sensitive diagnostics.
The only unit-test owner is
`python -m pytest backend/tests/unit/test_auth0_iac_contract.py`.
Interpreter/environment setup for those future commands requires that slice's
approval; no new dependency is selected. It imports the existing renderer
only to generate a fresh synthetic artifact externally from fixed values:
client_identity="gmi-offline-client",
connection_id="con_gmi_offline",
connection_name="Gmi-Offline",
attestation_claim_name="https://gmi.example/claims/auth0-session-attestation".
It validates with G17U, compares complete bytes/count/hash, and passes only
those five non-secret root variables in the child environment. Real
environment literals are forbidden. This fixture's hash is computed then,
not borrowed from G17W's differently configured canonical fixture.

The module resource is exactly auth0_action.post_login with
name="GMI offline contract", runtime="node22", supported_triggers
id="post-login"/version="v3", code=file(artifact_path), deploy=false,
no secrets, secrets_wo, dependencies, modules or trigger-binding resource.
Use filesha256 equality and the external byte check; do not mislabel HCL string
length as UTF-8 byte count. Local module source is fixed, no remote module.
Outputs are only reviewed_artifact_sha256, reviewed_artifact_byte_count and
draft_contract (name/runtime/trigger/deploy); no code, secret, real ID or
provider-computed version output. No client, connection, tenant, grant, email,
domain, user or backend resource exists.

Every test run uses command=plan and explicit
providers={auth0=auth0.offline}; the test file defines only
mock_provider "auth0" with alias="offline" and override_during=plan.
No real provider block in test files. No data sources are allowed, so no
unoverridden data-source path exists; adding one requires a new contract.
Mocked computed values are deterministic fixtures and cannot authorize live
IDs. Negative tests cover wrong mode, unexpected variables/provider blocks,
artifact/body-only/fixture substitution, modified digest/count, out-of-scratch
paths and unknown profile keys. Unit tests cover process guards and actual
command selection; native mocks cover HCL wiring/preconditions. These are
different evidence layers.

Before any executable inspection, the future verifier requires a supported
execution environment with outbound provider/metadata network access denied
and approved package integrity. It must fail closed if that isolation is
unavailable; it may not change global firewall/proxy/ACL settings to obtain it.
Mocking can still require the real plugin executable to load its schema.
No claim that validate/schema alone cannot contact the network substitutes for
this guard. These platform prerequisites are explicit execution conditions,
not unresolved freedom to choose a live test.

The future command allowlist, invoked only by the approved verifier with
explicit cwd and child environment, is:

- Terraform version; fmt -check for only the owned root/module/test files.
- Terraform init -backend=false -input=false -lockfile=readonly, with one
  pre-populated filesystem mirror and no direct/network installation method.
- Terraform validate -no-color.
- Terraform providers schema -json, captured in external scratch for exact
  resource/attribute inspection, never interpreted as secret omission proof.
- Terraform test -filter=tests/offline.tftest.hcl -no-color; every run command
  is plan, no apply default. No unfiltered test invocation.
- The bounded Python verifier and its exact unit-test owner; any broader
  required preservation/runtime gates must be specified in the later approval,
  not invented as executed here.

One separate acquisition stage may download exactly the selected engine and
Auth0 provider for the two target platforms plus official checksum/signature/
registry metadata needed to authenticate them, capped at 20 HTTP requests
with no automatic retry or redirect outside the official release/CDN chain.
Stop if insufficient; do not expand the budget automatically. This is future
acquisition scope requiring approval, not G17X activity. It has zero Auth0
tenant/API requests and zero credentials. Lock generation is a separate
reviewed acquisition operation:
terraform providers lock -platform=windows_amd64 -platform=linux_amd64,
using the approved official sources. Verification then uses only the reviewed
lock/mirror with zero network calls and no -upgrade.

No remote init, standalone plan (even -refresh=false), apply, destroy, import,
refresh, console, show/output/state, real-provider acceptance test, live API
or automatic lock mutation belongs to that verifier. Runtime scratch is
external and task-owned; generated artifact, child CLI config, TF_DATA_DIR and
captured schema have explicit retention/reporting. No real state/plan is read
or created. No secret credentials enter the test; local backend/test state is
synthetic only. Cleanup follows then-current proportional rules.

Offline success can prove pinned-tool/schema availability, syntax, module
wiring, deterministic rendered-byte interface, mock plan predicates, negative
guards and zero authorized provider calls. It cannot prove real provider
flatten/refresh/import omission, correct tenant settings, deployed source,
binding behavior, secret injection, remote locking, email or C1 live behavior.
If the exact binary pair, native mock interface or isolation fails, the
candidate stops for a bounded correction/review; no newer version or real
credential fallback is authorized. It is ready for later offline-scaffold
approval, conditional on these concrete gates; actual provisioning is not ready.

## 8. Decision register and readiness boundaries

| Decision/evidence gap | Selected boundary | Owner/gate |
| --- | --- | --- |
| Engine/provider and source address | Terraform 1.15.9 / auth0/auth0 1.56.0; exact equality; one primary path | I; frozen planning, executable pair still offline gate |
| Three real tenant/account/team/region/residency/plan identities | Unresolved; no names, billing owner, entitlement or costs invented | B/privacy/legal/O; W3 before W4 |
| Production permanent domain/issuer and application origins | Unresolved; I1 remains pre-first-production-account requirement | B/domain owner; W8 before production activation; offline BFF may proceed earlier |
| IDs/profile/namespace ownership | Unknown until approved resource identity creation/readback | I/A; W4 stage one before real render |
| TTL/SSO/password/attack values and service bounds | Exact mappings frozen, values still unselected | Security/B; W4 decision, W5/W7 evidence |
| Native Resend vs pinned-provider gap | G17AH selects external whole-object ownership; real execution unapproved/unverified | E/security; exact account/key/configuration/send scope, custody/readback before W4 acceptance |
| From/Reply-To/domain/DNS/quotas | Unresolved, including explicit absence of Reply-To | E/B; W3/W4/W7 |
| Actual adopted-path secret exclusion | Bounded synthetic evidence exists; Full L3 incomplete and expansion paused; actual deployment unverified | I/security; G17AH restricted profile and actual secret/custody/failure gates before real use |
| Backend/vendor/physical names/KMS/retention/recovery | S3 SSE-KMS/native-lock candidate only; no service selected or created | O/B; blocks remote init/apply, not offline scaffold |
| Secret-manager vendor/account/paths and CI identity | Unresolved; external separate custody required | O/security; blocks real credential injection |
| Offline execution platform | Must establish pinned binaries, mirror and denied egress before executable work | Future scaffold operator; fail closed if unavailable |
| Exact next implementation | Section 7 candidate contract ready for separate bounded approval | User approval and its named execution gates; no final phase number |
| Actual provisioning readiness | **No** | W3/W4/security/backend/exception gaps remain |

Planning completeness means these facts, owners and stop boundaries are
explicit. It does not mean every real value or acceptance result exists.
Neither W2 closure nor the next offline approval authorizes costs, credential
access, real tenant/resources, live evidence, hosted deployment or BFF work.

## 9. W1–W9 and complete v1.0 continuity

W1/G17W is not redone. G17X closes W2 planning only. W3–W9 remain unstarted.

| Package | Retained scope/order |
| --- | --- |
| W3 | Tenant/account/team ownership, region/residency/reachability, commercial plan, domain/business/billing decisions |
| W4 | Separately approved resources, application/connection/email configuration, final artifact and Action deployment/binding |
| W5 | Sanitized deployed-version/runtime/source/full bytes/hash/binding readback and drift acceptance |
| W6 | Independent non-production acceptance-harness exact contract and implementation |
| W7 | Development/pre-BFF staging 6a provider-only live acceptance, including no-custom-audience C1 and email/reset/outage |
| W8 | Production permanent issuer/domain/plan/region zero-user readiness before activation/accounts; offline BFF may precede it |
| W9 | Separately approved offline BFF contract/runtime/tests and React from accepted interfaces/synthetic config; actual accepted target plus implementation before browser/session 6b |

G17AH allows unrelated W3 decisions, offline PG/HTTP, source and hosting work
to progress independently. W4/W5 require the actual restricted profile and
deployment safety evidence, not unused-provider Full L3. W6/W7 validate real
protocol/C1/mail assumptions early; no tenant means no real integration Pass.
Production activation still needs applicable W4–W8, 6a/6b, data/recovery and
Release gates; an earlier offline implementation supplies none of that approval.

Do not require full BFF/browser acceptance before approving that same BFF
implementation. No-custom-audience live C1 failure requires a separate
rebaseline: no added audience, UserInfo, refresh token, weakened C1 or token
POST retry. Runtime 1–4 and G17U remain accepted offline/uncomposed foundations;
normalizer, mutation-epoch, key-rotation, cross-worker and issuer-plus-subject
contracts remain. Email-based automatic linking/merging is forbidden.

| Parallel track | Complete retained work |
| --- | --- |
| AuthDB-4/operator/lifecycle | Event authenticity, dedupe/replay/out-of-order; separate least-privilege lifecycle M2M; block/unblock/delete/export; operator enrollment/MFA/fresh step-up/recovery and registration breaker; 30-day grace/restricted cancellation/session revocation; tombstones/re-registration/cross-domain executor; audit retention/minimization/purge and quota/abuse/cost |
| Report History/Project Records PostgreSQL | Owner-bound repositories/UoW/RLS; canonical Markdown/JSON BYTEA with exact bytes/hash/count/media/schema/family/owner/ID/time; per-user latest five; metadata-v1 read/v2 new; immutable lineage/same-scope regeneration/independent deletion/atomic publication; provider/model work outside DB transactions; metadata-only or explicit opt-in, no raw retention and cross-user isolation |
| Filesystem migration/export/deletion | Explicit owner mapping; inventory -> plan -> stage -> verify -> activate -> cutover; backup/copy first, stable IDs/hashes/lineage, idempotency/quarantine; no invented values or in-place v1 rewrite; legacy read-only/no indefinite dual read/write/rollback; first migration does not delete source; browser drafts local; owner-safe export/status/expiry; cross-AuthDB/report/project/artifact/Auth0 deletion convergence; backup disclosure is not secure erase |
| Selected sources | OpenCritic -> IsThereAnyDeal -> Gamalytic; each source separately passes method/identity-platform-edition/legal/commercial/attribution/cache-retention-export-deletion/cost-rate-quota/exit/offline/live gates; no full OpenCritic article/review by default; ITAD country price/history is not sales; Gamalytic is attributed estimates; minimum one completely accepted source dimension, preferred three; zero requires explicit rebaseline, no silent fallback |
| Hosted operations | Vendor/region/budget, managed PostgreSQL TLS/pools/roles/migration owner; secret manager/domain/Host-CORS/egress; redacted logs/metrics/traces/alerts and quotas/abuse/cost; encrypted backups/PITR/portable export/isolated restore/artifact parity; RPO/RTO/retention/drills/incident/exit; extension go/no-go; no default worker/queue topology |
| Product compatibility | G12.1–G12.5 Closed; separate Custom Preview-before-Run/decision continuity; seven report families/explicit selection/no truth winner; API/schema/artifact integrity, Windows/native-download/Chrome/Edge/accessibility; Vite advisory retains its exact narrow unsuppressed-warning/composition-evidence disposition |
| Language and scope | UI/report prose English; identity/profile metadata en/zh-Hans; Steam reviews English plus Simplified Chinese does not imply nationality/geography/market representation; minimum/preferred/post-v1.0 classifications unchanged |

The product remains filesystem-backed at exactly **30 operations/30 health
capabilities**. The uncomposed DB foundation stays **g16v0011, eleven revisions**;
authentication root stays **28 exports/five equality owners**. Other schema/
function/grant/role/session inventories are unchanged. Planning or isolated
foundations are not user-facing authentication.

Minimum retains verified-email accounts, accepted provider setup, BFF sessions/
CSRF/same-origin, React account/recovery, operator MFA and controlled lifecycle,
AuthDB-4, PostgreSQL report/project continuity, migration/rollback, export/
deletion, quotas/abuse/audit, hosted security/recovery, one accepted new source
dimension, formative testing and Gates 2–6. Preferred retains three accepted
sources, mature optional provider logout, additional keys/outage/UX/operations
maturity and separately accepted hosted extension. Required security/rotation/
restore does not become optional. Post-v1.0/separately gated scope still
includes teams/shared workspaces, billing, social/enterprise/linked identities,
ordinary-user MFA unless later selected, Back-Channel Logout, local-cloud sync/
offline accounts, general crawling/arbitrary URLs/new source families,
bilingual UI/report switching, browser-store distribution and object storage/
large artifacts without separate justification.

| Gate | Retained disposition |
| --- | --- |
| Gate 1 | G14.2 Closed; Overall Mixed-Narrow accepted with retained limitations |
| Gate 2 | Mandatory; not approved/not started; at least three non-developer participants and four games in total; AI/developer proxy does not count |
| Gate 3 | Technical/security/authorization/RLS/cross-user/operator isolation, compatibility/browser/native-download, migration/restore/export-delete, source/legal/live/cost/operations acceptance remains separately required |
| Gate 4 | Repository visibility is a separate decision |
| Gate 5 | Exact main/tree; scope/versions/support matrix/evidence/hashes; upgrade-migration-rollback/limitations; tag/Release proposal |
| Gate 6 | Separate Release-qualified executable contract; G17X does not close it |

Inherited ranges remain minimum/preferred **gross 34–61 / 41–72**,
**critical 14–24 / 16–27**, **parallelizable 20–37 / 25–45**,
**authentication 9–14 / 11–17**, **AuthDB-4 4–7**,
**complete database/data 11–18**, or **13–22 including managed PG/recovery**.
No automatic decrement, re-addition of completed slices, additive subtotal
double counting, duration conversion, v1.0 date or guessed tag follows.

## 10. Current verification and exact delivery

Executed G17X work is public official-source/source-schema/test reading,
repository text inspection, PowerShell/.NET text/byte checks and native
Git/GitHub authority inspection. Per-file immediate readback, complete actual
diff, original-prefix preservation, exact path scope, mode/blob/identity/
ancestry and source-backed contract review remain required. Existing-file
appends preserve the original byte prefix per the user's narrower instruction;
they do not rewrite the stable rule body.

No Setup/Python/Node/pip/npm/Ruff/mypy/pytest/project CLI, engine command,
provider schema executable, Docker/PostgreSQL/Alembic, browser or build was run.
No provider resource, credential, real state or secret was accessed.
All Setup, Python/Node/tests, IaC/plan/apply/import/schema execution,
resources/Action deployment, harness 6a, BFF 6b, browser/database/hosted/
recovery/source-live/Gate 2 activities are **OMITTED — NOT PASSED**.
Source fetching is public documentation research, not live provider collection.

A redundant final combined static batch and standalone git diff --check are
omitted under current proportional rules, not passed. No task artifact cleanup
is required by this docs-only work; predecessor retention/waivers remain as
recorded. Failed/unavailable source URL guesses and a corrected read-only path
lookup are not successful evidence; use the successful official/versioned
sources below. No rejected activity is wrapped, encoded or rerun through a
different interpreter to bypass policy.

Delivery is one direct fast-forward path:
B -> local-only codex/phase-6g-g17x-auth0-iac-contract -> M
(title docs: freeze Auth0 IaC and secret-state contract) -> primary-main
fast-forward -> first main-only --no-follow-tags push/readback -> S
(title docs: record Phase 6G-G17X push status) -> second main-only push/readback.
M must have sole parent B and exactly four Markdown paths (1 added/3 modified).
S must have sole parent M and exactly the two status paths; aggregate exactly
six unique paths and all four material blobs/modes unchanged from M to S.
The feature remains local-only at M; primary main owns S.

Immediately before first delivery, fresh native/direct/GitHub authority must
still equal B; immediately before second, it must equal M. A moved main stops
with actual identity/commits/paths, never baseline adoption/rebase/cherry-pick.
Dirty/unrelated changes, worktree/lock conflict, failed required verification,
non-fast-forward/rejected push, permission or secret risk remain stop conditions.
No PR, remote feature, merge commit, amend, force, tag or Release is executed.
Native Git owns all objects/refs/delivery; no gh.

Actual M/S SHA/tree/parents/stats come only from created Git objects. The
post-first-push status records actual M and completed first readback, never
its own future SHA or second-push success. Final report supplies actual S.
Readback compares full fetched native bytes with local file bytes and GitHub's
complete tree/blob/mode identities; connector text-size limits are not missing
files and truncated bodies are not complete evidence.

Fixed v0.9 is read-only: tag v0.9-provider-neutral-game-research,
annotated object 3146118e5184a0ed50e0f26ab17e54443a47faa1, peeled
6f0f503a7367d5b3b5ccaf8d12fa8e583872c005; Release 370723421,
**v0.9 — Provider-Neutral Game Research**, published/non-prerelease/latest/
zero custom assets. No metadata change is authorized.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 11. Compact decisions

| Decision | Result |
| --- | --- |
| G17W bounded offline closure recorded | Yes; supplied independent review, not a rerun |
| Existing waivers/current governance preserved | Yes; both G17W activities User-waived — NOT PASSED |
| Primary IaC engine/exact version selected | Terraform 1.15.9 |
| Auth0 provider exact version selected | auth0/auth0 1.56.0 |
| Resource/setting coverage sufficiently mapped | Yes for bounded planning; unsupported fields and value/live gates explicit |
| Bootstrap and steady-state owners separated | Yes |
| Secret-state/plan pathways identified | Yes; complete executable exclusion is still unproved |
| Executable secret-exclusion proof performed | No |
| Exact first offline scaffold contract ready | Ready for separate approval; executable pins/mock/isolation gates remain |
| Actual tenant provisioning ready | No |
| IaC/runtime execution performed | No |
| Provider resources/credentials accessed | No |
| Existing runtime modified | 0 |
| Full roadmap preserved | Yes |
| Further blocking decision/evidence gap | Business/identity/settings, email exception, complete secret exclusion, real backend/custody and live acceptance remain |

Stop after the two authorized pushes and readback. Do not create the
candidate, tenant or state backend, start W3–W9 or generate a successor
implementation prompt.

## 12. Official evidence ledger — read 2026-09-06

These are primary sources actually read. Release tags/versioned pages support
pins; service docs support current capabilities but do not prove entitlement.
Source paths identify the inspected owners so future reviewers can reproduce
the comparison. Repository authorities in Section 1 and the actual renderer/
body/profile were also read; source reading never counts as executing tests.

| Evidence owner | Sources and supported fact |
| --- | --- |
| Engine releases/integrity | [Terraform v1.15.9 release](https://github.com/hashicorp/terraform/releases/tag/v1.15.9), [official binary/checksum/signature index](https://releases.hashicorp.com/terraform/1.15.9/), [release index](https://releases.hashicorp.com/terraform/); [OpenTofu v1.12.6 release/assets](https://github.com/opentofu/opentofu/releases/tag/v1.12.6). Stable dates/fixes/platform assets; no download verification here. |
| Engine secret semantics | [Terraform v1.15 sensitive/ephemeral/write-only](https://developer.hashicorp.com/terraform/language/v1.15.x/manage-sensitive-data); [OpenTofu v1.12 ephemerality](https://opentofu.org/docs/v1.12/language/ephemerality/). Masking/omission/context restrictions and compatibility caveat. |
| Testing | [Terraform v1.15 mocks](https://developer.hashicorp.com/terraform/language/v1.15.x/tests/mocking), [OpenTofu v1.12 test](https://opentofu.org/docs/v1.12/cli/commands/test/). Native mock replacement, plan/apply distinction, schema boundary. |
| Protocol | [Terraform plugin protocol](https://developer.hashicorp.com/terraform/plugin/terraform-plugin-protocol), [v1 compatibility](https://developer.hashicorp.com/terraform/language/v1-compatibility-promises); [provider v1.56 main.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/main.go), [go.mod](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/go.mod). SDK/protocol-level compatibility, not exact executable acceptance. |
| State/locking | [Terraform v1.15 S3](https://developer.hashicorp.com/terraform/language/v1.15.x/backend/s3), [OpenTofu v1.12 encryption](https://opentofu.org/docs/v1.12/language/state/encryption/). Backend fields, lock permissions, history/recovery and encryption distinction. |
| Licensing | [Terraform v1.15.9 LICENSE](https://github.com/hashicorp/terraform/blob/v1.15.9/LICENSE), [OpenTofu v1.12.6 LICENSE](https://github.com/opentofu/opentofu/blob/v1.12.6/LICENSE), [Auth0 provider v1.56 LICENSE](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/LICENSE). BSL 1.1 / MPL 2.0 / MPL 2.0; distribution outside internal infrastructure use needs its own review. |
| Provider release | [v1.56.0 release/assets](https://github.com/auth0/terraform-provider-auth0/releases/tag/v1.56.0), [exact commit](https://github.com/auth0/terraform-provider-auth0/commit/573bb7646fdcd2b4bb19064c36ae5622dfe0e876). Selected stable release and changes, platform checksum/signature sources. |
| Provider config | [v1.56 provider.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/provider/provider.go), [config.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/config/config.go), [docs](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/index.md). Auth conflicts, environment/keyring/debug/network configuration. |
| Bootstrap/settings | [Auth0 create tenants](https://auth0.com/docs/get-started/auth0-overview/create-tenants), [register M2M](https://auth0.com/docs/get-started/auth0-overview/create-applications/machine-to-machine-apps), [v1.56 tenant source](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/tenant/resource.go), [tenant docs](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/tenant.md), [client grant](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/client_grant.md). Existing-tenant update/no-op deletion, SSO units and grant ownership. |
| Application/TTL | [v1.56 client schema](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource.go), [client docs](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/client.md), [Auth0 ID-token lifetime](https://auth0.com/docs/secure/tokens/id-tokens/update-id-token-lifetime). Field mapping and seconds, not approval of a default or maximum. |
| Complete client-secret paths | [v1.56 credentials schema](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource_credentials_schema.go), [CRUD](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource_credentials.go), [flatten](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/flatten.go), [upstream tests](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource_credentials_test.go), [single data source](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/data_source.go), [multiple data source](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/data_source_clients.go). Write-only branch, import/read and alternative copies. |
| Connection/prompt/security | [v1.56 connection schema](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/connection/schema.go), [connection docs](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/connection.md), [connection_clients](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/connection_clients.md), [prompt](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/prompt.md), [attack source](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/attackprotection/resource.go). Exact fields, ranges and association owner. |
| OTP/Flexible Identifiers | [Auth0 Flexible Identifiers](https://auth0.com/docs/authenticate/database-connections/flexible-identifiers-and-attributes), [verification](https://auth0.com/docs/manage-users/user-accounts/verify-emails), [database passwordless distinctions](https://auth0.com/docs/authenticate/database-connections/passwordless-authentication-for-db-connect). Verification OTP vs ordinary passwordless; service acceptance remains future. |
| Action/version/binding | [v1.56 Action CRUD](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/action/resource.go), [flatten](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/action/flatten.go), [trigger list CRUD](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/action/resource_trigger_actions.go), [Action docs](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/action.md), [Auth0 version management](https://auth0.com/docs/customize/actions/manage-versions). Draft/deploy/read/delete, full binding replacement and revert semantics. |
| Email gap | [v1.56 email schema/CRUD](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/email/resource.go), [flatten](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/email/flatten.go), [template docs](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/email_template.md), [Auth0 API provider enum](https://auth0.com/docs/api/management/v2/emails/patch-provider), [Resend Auth0 integration](https://resend.com/docs/send-with-auth0). Native Resend exists; pinned provider support/secret exclusion differs. Resend's custom-Action examples are not adopted. |
| Domain separation | [v1.56 custom_domain](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/custom_domain.md), [verification](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/docs/resources/custom_domain_verification.md), [Auth0 domain features](https://auth0.com/docs/customize/custom-domains/configure-features-to-use-custom-domains), [custom domains](https://auth0.com/docs/customize/custom-domains). Domain/DNS/verification dependency, sensitive self-managed key and management/authentication endpoint distinction. |

## Later Phase 6G-G17Y implementation relationship

[G17Y acceptance](auth0_iac_offline_scaffold_contract_acceptance.md) implements
only the separately approved Section 7 candidate with the frozen engine/provider
pair, exact root/module/CLI ownership, authenticated lock/package coverage and
six Windows native mock-only plans. It records the actual elevated offline
entry, authorized targeted login repair, acquisition-specific budget/retry
amendment, execution results and excluded failures. This relationship changes
none of the preceding planning or safety requirements. Real secret-exclusion
proof, actual provisioning, backend/custody/business settings, W3–W9/BFF,
full roadmap/estimates and independent release gates remain outstanding.

## Later synthetic secret/state proof-contract relationship

[The exact synthetic proof contract](auth0_synthetic_provider_secret_state_omission_proof_contract.md)
refines Section 5's full secret/state/plan proof responsibility. It preserves
Terraform 1.15.9/auth0 1.56.0 and complete exclusion, distinguishes source/mock/
synthetic-release/live evidence, and selects Linux process-scoped HTTPS with
unmodified official binaries subject to unexecuted native qualification.
Outcome B freezes the complete operation/artifact matrix and a separate first
candidate under infrastructure/auth0_synthetic_proof, outside G17Y's inventory.
It neither changes the accepted Section 7 scaffold nor authorizes proof
execution, real credentials/resources, Resend exception, backend or W3–W9/BFF.
Full roadmap, gates and inherited estimates remain; all preceding bytes retain
their exact original identity. Complete omission and actual provisioning are
still unproved and blocked by their named prerequisites.
