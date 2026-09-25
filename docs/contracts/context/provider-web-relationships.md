# Provider Web Relationships

Retained contract/reference paragraphs from PROJECT_PHASE_CONTEXT.md lines 1612–1881 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. Phase acceptance and then-current capability statements remain dated checkpoints. Current facts are in [the runtime baseline](../../project/runtime-baseline.md); this relocation grants no execution and removes no applicable constraint.

## Phase 6G-G17T Auth0 hosted-authentication contract relationship

[Phase 6G-G17T](../../phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
independently closes G17S as **Pass** and is the Closed docs-only/planning-only
exact-contract authority for Auth0 provider and hosted-authentication
composition. It selects Outcome A and freezes P1/A1/C1/T1/I1/S1/L1/M5/D2: a
thin Auth0 profile over the unchanged provider-neutral runtimes, deterministic
authorization decoration, strict signed Post-Login attestation, three isolated
tenants, production custom-domain issuer before its first account, quiesced
one-secret rotation, mandatory local-first logout, hybrid IaC/readback, and a
profile-before-tenant-before-BFF sequence.

G17T changes no runtime, tenant, provider resource, dependency, configuration,
database, API, frontend, or WebExtension artifact. G17U is reserved only for
the three-path direct-module Auth0 profile foundation and remains unapproved,
unimplemented, and not started. Tenant/live convergence and the separate BFF
contract/runtime remain future; the application stays filesystem-backed 30/30,
PostgreSQL stays `g16v0011`, and authentication stays at 28 ordered exports and
five equality owners.

## Phase 6G-G17U Auth0 offline-profile implementation relationship

[Phase 6G-G17U](../identity/phase_6g_g17u_auth0_provider_profile_runtime_foundation.md)
implements only G17T's pure four-field profile, exact authorization decoration,
and signed-attestation claim-policy builder, with new unit and MockTransport
owners over the unchanged OIDC core. It is implemented, offline-tested,
uncomposed, and not user-facing. Earlier G17T reservation wording is its
decision-time status. The authentication root remains 28 exports; database head
remains `g16v0011`; the filesystem-backed application remains 30/30. Independent
closure is still required. Tenant/Action/IaC/email, live harness and 6a, BFF,
Cookie/CSRF/browser and 6b, and all other successor work remain separately gated.

## Phase 6G-G17V planning relationship

[Phase 6G-G17V](../../phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md)
records the supplied independent bounded offline G17U closure, decomposes tenant
convergence and freezes the separately approved future Offline Post-Login Action
Artifact and Contract Tests candidate. It is docs-only/planning-only; it creates
no Action, resource, harness, BFF or runtime. G17U cleanup remains pending and
user-owned, with completion not independently verified. G17T P1/A1/C1/T1/I1/S1/L1/
M5/D2, Runtime 1–4, G17U, filesystem 30/30, the uncomposed database foundation and
all roadmap/gates/estimates remain unchanged. No implementation phase number or
successor approval is supplied by this relationship.

## Phase 6G-G17W offline Action implementation relationship

[Phase 6G-G17W](../../phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md)
implements G17V W1 in exactly five new tooling/test owners: a deterministic
renderer, one CommonJS body, renderer tests, Node behavior/capture and existing-C1
parity. It is synthetic-only, uncomposed and not user-facing. G17V's supplied
bounded planning closure is recorded; G17U cleanup remains user-owned and
unverified. Filesystem 30/30, existing runtime/database/export contracts and all
G15/G17T/G17V roadmap, gates and estimates remain unchanged. Independent G17W
closure remains required; W2–W9, resources, deployment, harness, live
authentication and BFF remain separately gated.

The user explicitly waived G17W recursive task-temporary-directory cleanup and
its final combined static check, then approved changing the original rule body
for future slices as well. For these two classes, an unexplained `blocked by
policy` now leads to automatic skipping and reporting, without repeated retries
or additional waivers. Record both G17W activities as user-waived, never passed.
The user reported repeated policy blocks after upgrading to GPT-6 Astra; this is
their stated reason, not verified model causation. Runtime evidence, native-Git
identity/ancestry/read-back, exact delivery scope and independent closure remain
required. No tool-policy bypass or blanket waiver of substantive gates follows.

## Later G17X IaC planning relationship

[Phase 6G-G17X](../../phase_6g_g17x_auth0_iac_engine_provider_resource_coverage_and_state_secret_contract_freeze.md)
closes G17V W2 planning only: Terraform 1.15.9, auth0/auth0 1.56.0, resource
ownership, complete secret/state pathways and one conditional credential-free
offline scaffold contract. It records the supplied bounded independent G17W
Pass; both G17W activities remain User-waived — NOT PASSED. Existing general
proportional rules and every preceding byte remain unchanged. Real secret
exclusion, business identities/settings, backend/custody and Resend exception
approval remain gates; W3–W9 are unstarted. No IaC/runtime/provider execution or
user-facing authentication follows. Filesystem 30/30, g16v0011, root exports,
the full roadmap/gates and inherited estimates remain unchanged.

## Later Phase 6G-G17Y implementation relationship

[Phase 6G-G17Y](../../auth0_iac_offline_scaffold_contract_acceptance.md)
implements G17X Section 7's credential-free offline scaffold: one undeployed
Action resource model, exact Terraform 1.15.9/auth0 1.56.0 requirements,
authenticated two-platform lock/package coverage and Windows-only native
mocked-plan acceptance. Its purpose-specific verifier owns incoming-authority,
source/artifact/integrity, actual OS-isolation and bounded descendant handling.
The record preserves the user's acquisition budget/retry amendment and excluded
attempts. This adds no actual resource, authentication composition, dependency,
migration, API or 30/30 behavior change. Real secret exclusion, provisioning,
W3–W9/BFF and every independent roadmap/release gate remain unperformed.
All preceding contributor and safety rules retain their exact original bytes.

## Later synthetic Auth0 secret/state proof-contract relationship

[Auth0 Synthetic Real-Provider Secret/State Omission Proof — Exact Contract Freeze](../../auth0_synthetic_provider_secret_state_omission_proof_contract.md)
is the subordinate, docs-only/planning-only refinement of G17X Section 5. It
records the supplied independent bounded G17Y Pass, selects a source-supported
Linux official-release-binary HTTPS mechanism, and freezes the complete matrix
and one separately approvable first candidate outside G17Y's exact source tree.
Outcome B does not mean executable proof, Linux native qualification, real
credential omission or provisioning has passed. No successor phase number or
G17Y correction is assigned. No existing verifier/CLI/inventory, runtime,
configuration, dependency, schema or contributor rule is changed. Complete
exclusion, W3/Resend/backend/custody, W4–W9/BFF, the full v1.0 roadmap/gates and
inherited estimates remain. All preceding bytes and historical dispositions
are preserved; this relationship grants no future execution authority.

## Later synthetic Auth0 request-observation reconciliation relationship

[The proof contract](../../auth0_synthetic_provider_secret_state_omission_proof_contract.md)
now records Outcome C: P0 readiness is blocked by the missing admissible client
request-observation mechanism. Its exact dispatch/retry, uncertainty and Q0–Q4
acceptance requirements supersede the earlier Outcome B readiness summary only.
The supplied review accepted repository delivery and found documentation/readiness
Mixed within that gap; no runtime failure or G17Y/OIDC correction was established.
No tracing, package, platform or P0 execution is authorized. Existing pins, full
matrix, future files/CLI, security boundaries, roadmap/gates and estimates remain.
All original bytes, contributor rules and historical checks/waivers are preserved.

## Later synthetic Auth0 P0-BB evidence-scope relationship

[The proof contract](../../auth0_synthetic_provider_secret_state_omission_proof_contract.md)
selects p0_isolated_blackbox_v1 for the separately approvable P0-BB candidate.
The supplied bounded reconciliation/blocked-readiness Pass is accepted;
original strict P0 remains Outcome C blocked for its stronger client-event claim.
P0-BB is contract-ready conditional on unexecuted platform/package/native gates,
not G-OBS-CLIENT Pass. Server/supervisor/scanner owners remain mandatory;
unobserved client internals stay null/not_observed_by_design, never server counts.
Only the future fresh-basic-blackbox suite is selected, with three public flags.
ALL artifacts, canaries, isolation, capture/reap, the 34-row matrix, eleven future
files, P1/P2/L4 ownership and complete roadmap/gates/estimates remain. No runtime,
package, Linux executor, proof root, evidence retention or successor phase starts.
This compact later relationship preserves every original byte, contributor/tool
boundary, proportional rule, historical check/waiver and cleanup disposition.

## Later Phase 6G-G17Z credential-lifecycle contract relationship

[Phase 6G-G17Z](../../phase_6g_g17z_auth0_write_only_credential_lifecycle_proof_contract_freeze.md)
records the supplied independent P0-BB bounded closure after F1/F2 correction and
freezes only Proof-P1's first C2–C4 credential-lifecycle candidate. G17Z is the
formal docs-only phase; Proof-P1 is its technical responsibility cluster, not
G17T's P1 profile choice. The new limited black-box profile, fixed state graph,
commands, checkpoint artifacts, finite future grant and minimal shared-owner
extension require separate implementation approval and native acceptance.
No runtime, provider, fixture, budget consumption or successor phase starts.
Original strict P0 remains blocked; remaining Proof-P1/P2/L3/L4, real custody,
full roadmap/gates/estimates and filesystem30/30 remain unchanged. Every prior
byte, contributor/proportional/tool rule, historical waiver and command is
preserved; this relationship creates no execution permission.

## Later Phase 6G-G17AB C5 secret-response contract relationship

[Phase 6G-G17AB](../../phase_6g_g17ab_auth0_c5_secret_response_variant_exact_contract_freeze.md)
accepts the supplied independent G17AA bounded C2–C4 source/contract closure Pass,
with repository-recorded repair-v5 acceptance and historical failures/provenance
preserved. It freezes only the separately approvable C5 secret-response candidate:
four fixed fresh-to-marked nonempty/missing/null/empty chains, exact response
positions, commands, artifacts, observation, closed schemas, future grant/caps,
settlement and nine existing future owners. G17AB is docs-only; C5 runtime/native
remains unapproved, unimplemented and not started. Historical tests/private evidence
are not rerun or reverified. The accepted proof README remains unchanged.
The complete 34-row Proof-P1/P2/L3/L4 responsibility register, real custody, full
Model H Minimum/Preferred/Post-v1.0 roadmap, parallel owners, Gates1–6 and inherited
estimates remain in the new subordinate authority. Product stays filesystem30/30;
no authentication/data/hosted composition, credential/resource action, grant or
successor phase starts. Every preceding byte, contributor/tool/proportional rule,
historical waiver and cleanup disposition is preserved.

## Later Phase 6G-G17AD B2 key-material contract relationship

[Phase 6G-G17AD](../../phase_6g_g17ad_auth0_b2_client_key_material_persistence_exact_contract_freeze.md)
records the supplied independent bounded G17AC fixed-four-strategy C5 Pass.
Its historical first finalization failure has unknown primary code, repair-1
has json_limit, and repair-2 was the separately approved third single admission;
failed grants remain quarantined. Historical private/native/test evidence is
not rerun, rehashed or revived. The accepted thirteen-file proof tree is unchanged.

G17AD is docs-only/planning-only. It freezes five B2 client-field chains with
public-certificate controls, signing-map and configured-encryption hazards,
exact commands/state/response provenance, ALL/manifest evidence, separate result
semantics, finite compatibility/budgets/grant/settlement and future exact owners.
Expected hazard detection completes a forbidden-path control, never operation
omission Pass or production admission. Old Q/LC/C5 normal failure rules remain.
The candidate is ready for separate implementation approval, subject to
unexecuted platform/native/observation/hazard acceptance and independent G17AD
documentation closure/readiness review. B2 runtime/full B2/L3/L4 are not closed.

The complete34-row register, remaining owners, Model H tiers, W3–W8 before
BFF/React/6b, parallel data/lifecycle/migration/source/hosting, Gates1–6 and inherited
estimates remain explicit. Product stays filesystem30/30 with accepted uncomposed
auth/data foundations. No runtime, fixture, credential/resource, private grant,
native admission or successor implementation phase starts. Every preceding byte,
contributor/tool/proportional rule, historical waiver and cleanup disposition is
preserved; this relationship grants no future execution authority.

## Later Phase 6G-G17AF configured encryption-key removal relationship

[Phase 6G-G17AF](../../phase_6g_g17af_auth0_b2_configured_encryption_key_removal_update_exact_contract_freeze.md)
records the supplied independent bounded G17AE source/contract closure Pass,
including its explicitly approved exact corrections and B -> M -> S delivery.
The nine historical native admissions retain distinct source/grant/evidence
identities; first eight remain quarantined, seventh complete negative, eighth
command-complete with failed finalization/publication, ninth bounded Pass.
Historical tests/private originals/platform/retention are not rerun or reverified.
The unchanged proof README remains G17AE's implementation supplement; the five
accepted read/refresh chains are not full B2, L3/L4 or real-service acceptance.

G17AF is docs-only. It freezes two fresh public/configured-hazard chains,
nonempty encryption configuration -> null, through ordinary update, nullable
PATCH, typed PATCH and fresh full Read, with exact two input epochs, commands,
service commits/current/prior/backup/history, closed schemas, ALL/origins, finite
budgets/compatibility/full-scale acceptance and nine existing future owners.
Empty-map update, replacement/shape/PKCS7/combinations and other Master rows stay
remaining. Hazard control completion never grants omission Pass or production
admission; current-field removal never claims historical erasure.

The candidate is ready for separate implementation approval, subject to independent
G17AF closure/readiness review and unexecuted platform/native/operation/hazard/
evidence acceptance. No future runtime phase, fixture, grant, native execution
or real resource starts. The complete34-row register, W3–W8/6a before separate
BFF/React/6b, parallel data/lifecycle/migration/source/hosting owners, Model H tiers,
Gates1–6 and inherited estimates remain explicit. Product stays filesystem30/30
with accepted uncomposed foundations and head g16v0011. Every preceding byte,
contributor/tool/proportional rule, waiver and cleanup disposition is preserved.

## Phase 6G-G18A session HTTP composition relationship

[Phase 6G-G18A](../identity/phase_6g_g18a_bff_session_http.md) implements the bounded,
explicit session-only HTTP component over accepted CurrentSession/CSRF/session
services. Enabled composition has exactly six operations; disabled has none.
Default FastAPI remains filesystem-backed 16/16 and explicit local legacy 30/30.
No ordinary login, Auth0 call, React account UI, report ownership/PG composition,
migration or deployment follows. Authentication root exports and database head
g17aj0013 remain unchanged. Independent G18A closure/readiness review is separate.

G17AK is the report-only turning point of the prior release-critical series.
G18 names subsequent hosted application composition; this first approved slice
is G18A. Future slices still require explicit approval. Historical documents,
commits, tags and migrations are not renamed; G17AK corrections may retain
G17AK.1. G17AK product scope, G17AH's sole 34-row/DA1–DA6 authority, G15 tiers,
G16A data/recovery and real 6a/6b/W8/activation gates remain. No Project PG or
Advanced reinstatement is scheduled. The full remaining-owner register and
historical estimates remain in the G18A authority; successor work needs approval.

## Phase 6G-G18B OIDC and session HTTP composition relationship

[Phase 6G-G18B](../identity/phase_6g_g18b_oidc_http.md) composes accepted OIDC Runtime1-4,
G17U and the G18A router in an explicit authentication-only BFF: enabled nine
operations, disabled zero. It adds bounded initiation/callback, transaction and
session Cookies, a compatible callback worker executor, owned resource drain and
fixed local admission. Synthetic provider and task-owned PG evidence do not
establish real Auth0/6a/6b/W8, React accounts, protected reports or deployment.
Default filesystem 16/16, local legacy 30/30, session-only 0/6, 28 authentication
exports and g17aj0013 remain. Supplied bounded G18A review is accepted; independent
G18B closure/readiness review is pending. G17AH/G17AK, all nine remaining owners,
tiers/gates/estimates and the prohibition on automatic successor work remain.

## Phase 6G-G18C authenticated report-history HTTP relationship

[Phase 6G-G18C](../reports/phase_6g_g18c_authenticated_report_history_http.md) composes
four protected report-history operations with the nine G18B authentication/session
handlers in one explicit 0/13 report BFF. It reuses the same authenticated UoW
factory and G17AJ service, per-request trusted owner, exact-byte downloads,
bounded projections and existing delete uncertainty; no database object changes.
Default filesystem 16/16, legacy 30/30, session-only 0/6, auth-only 0/9,
28 authentication exports and g17aj0013 remain. Supplied bounded G18B review is
accepted; independent G18C closure is pending. Generation/regeneration, pairing,
React accounts, real Auth0/6a/6b/W8 and deployment remain separate. G17AK/G17AH,
all nine remaining owners, tiers/gates/estimates and no automatic successor remain.
