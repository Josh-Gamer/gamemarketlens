# Phase 6G-G17Y — Credential-Free Auth0 IaC Scaffold and Offline Contract Verification

Date: 2026-09-06. Classification: bounded IaC scaffold, synthetic-only native
mocked plans, zero actual provider-resource mutation; not Release-qualified.
This is the implementation acceptance owner selected by G17X Section 7.

## 1. Authority and predecessor closure

Starting B is cac752b58e237002aee701089bd75ac90cf2bda5,
title "docs: record bounded execution maintenance push status",
tree 3d02afd49693bdcc0922cfbda1d9d77c0c2e698b, sole parent
18c3a9e089c8ff4c37c4923d36ca69eff5262bd8.
Fresh native fetch, local main/origin/main/FETCH_HEAD, direct remote and GitHub
objects matched B with starting 0/0. All 22 actually registered worktrees were
inspected; no unrelated changes, operation/lock conflict, candidate branch,
remote feature or matching PR existed before the local feature was created.

Previous M is 18c3a9e089c8ff4c37c4923d36ca69eff5262bd8,
tree a95fe403167bc2840ee516aa94271b8b5b11550c, sole parent
f25457ffcaf686e8afbe83e8773a52dcbdf0b9c9, title
"docs: record bounded execution and failure handling".
Actual M: three Markdown paths +276/-0; preceding S: two paths +85/-0;
aggregate: two linear commits, five unique paths +361/-0.
The supplied independent bounded maintenance Pass is carried as supplied review;
it did not execute Windows probes, Setup, project tests or IaC. Historical
opaque policy attribution remains unresolved. P1/P2 are predecessor evidence;
P2 was a synthetic dictionary, P3 was not run, and none is new G17Y acceptance.

The original AGENTS, G17V and G17X bytes remain prefixes. G17U, G17W,
Runtime 1–4, package exports, environment, dependencies, existing Python,
frontend, WebExtension, migrations and application composition are unchanged.

## 2. Actual Windows isolation and the authorized login repair

The maintenance shell itself has Full access and does not prove isolation.
The official installed Codex CLI was 0.153.4; its executable SHA-256 was
444a3f0008050605cae73cd9b7a2dcac61294062dfaab56dd20430fd6498518b.
The corresponding rust-v0.153.4 source tag resolved to
3d2ee51ca2d5db578f328aa75e20aa22c0197c9a. Its actual login entry remained
CreateProcessWithLogonW; mutable upstream main was not treated as binary identity.

Official elevated setup completed with exit 0, but the subsequent real launch
initially failed with Windows 1385. Targeted LSA, group and effective-policy
inspection found that the two enabled dedicated sandbox accounts lacked
effective SeInteractiveLogonRight, with no effective account/group deny.
The inspected RSoP and PolicyManager UserRights evidence contained no applicable
organization override. Enrollment records existed: this does not assert that
the machine has no organization management. No matching recent 4625 was found
in the bounded query; global auditing was not changed.

Under the user's explicit administrator maintenance approval, the repair used
LsaAddAccountRights for only the two confirmed dedicated account SIDs and only
SeInteractiveLogonRight. Before/after evidence and an exact AllRights=false
rollback were retained in a new controlled repository-external location.
Readback confirmed the intended two additions, unchanged deny and other
principal assignments, unchanged remote/network login rules, unchanged checked
offline firewall/file protections, and no administrator membership. No password,
account recreation, broad group grant, firewall/ACL change or product login
workaround was used. The effective successful rights were retained.

A real official elevated workspace-write sandbox launch then succeeded as the
dedicated offline account. Actual token/Job inspection showed a restricted
token and Job membership; it was not an administrator. Repository reads and
declared scratch write/read/delete succeeded; an outside-boundary write-open
was denied. A child connected to a task-owned loopback listener, while a direct
socket attempt to reserved documentation address 192.0.2.1:443 failed with
Windows AccessDenied/10013 without DNS, HTTP or application payload.
No real Auth0 or cloud metadata endpoint was probed.

The effective enabled outbound block covers the exact offline user SID, all
programs, all profiles and all non-loopback IPv4/IPv6 destinations. All firewall
profiles were enabled. The verifier independently reads the live restricted
token, Job, account/admin predicates and matching firewall rule before any
Terraform/plugin starts. It accepts no isolation boolean or skip flag.
The same official elevated workspace-write, network_access=false entry covered
Python, Terraform and provider descendants. Necessary local plugin IPC was
subsequently exercised by native schema and mocked plan execution.
No offline acceptance command used unsandboxed escalation. Git network and
administrator maintenance authority were never Terraform network exemptions.

## 3. Authenticated acquisition, amended budget and native lock

The user's supplemental approval changed G17Y acquisition only: 20 requests with
no automatic retries became a 48-request total ceiling with the selected
client's native retry behavior. The initial statement that the entire native
lock client had a one-retry limit was corrected: provider registry requests use
TF_REGISTRY_DISCOVERY_RETRY=1, while terraform-svchost v0.2.1 has its own
three-retry discovery limit and disables retry logging. The user approved this
adjustment. Offline verification deadlines, retries and network denial were not
relaxed.

The manual package/signature/metadata stage used exactly 15 HTTP requests:
11 successful responses and four official GitHub-to-release-assets redirects,
with no retry. The first native lock launch exited 1 before any HTTP request:
"Module not installed". A single corrected launch used a new external
acquisition-only root containing the exact reviewed Terraform requirement block
and ran providers lock for windows_amd64 and linux_amd64; exit 0.

The native trace contains 16 provider round trips including six redirects,
one discovery call and no discovery redirect. Provider retry events were absent;
discovery retry attempts are not observable in that client's trace. Therefore
the evidenced acquisition total is **32–35 requests**, not a fabricated exact
32. It is bounded below 48 by the pinned implementation's maximum three
additional discovery attempts. All observed request/redirect origins were the
official registry, Auth0 GitHub release or official release-assets CDN.

Live trace reading encountered a Windows file-sharing error while Terraform
held the file open. The child completed before the targeted stop check; the
post-exit complete trace was reviewed. Live request monitoring is not claimed
as passed. Both launches, this monitoring failure, the bounded count uncertainty
and the retry correction are retained in the external acquisition reconciliation.

Existing GPG/gpgv 2.4.8 was used with isolated public-only keyrings and explicit
keyring arguments. Actual detached signature verification returned exit 0 and
VALIDSIG for both selected manifests. No personal private keyring, credentials,
new signing key or newly installed signature tool was used.

| Manifest | Trusted primary fingerprint | Actual signing fingerprint and trust basis |
| --- | --- | --- |
| Terraform 1.15.9 | C874011F0AB405110D02105534365D9472D7468F | 374EC75B485913604A831CC7C820C6D5CD27AB87; current official public key and [HCSEC-2026-03](https://discuss.hashicorp.com/t/hcsec-2026-03-hashicorp-gpg-key-72d7468f-update/77237), which extends the key to March 2030 |
| auth0/auth0 1.56.0 | E9F405A8021D86F85529B39D412BCE2947E6D1B4 | Same fingerprint; matching official Registry metadata for both platforms, separate from Auth0's GitHub package/checksum origin |

Auth0's official developer documentation identifies the auth0/auth0 Registry
namespace. The Registry key is the independent namespace trust basis; the
self-declared UID alone is not. There is no HashiCorp partner trust signature:
Terraform correctly reported "self-signed"; no partner endorsement is claimed.
Historical tutorial versions/keys were not substituted for current values.

Earlier gpg attempts with Windows-form paths and an overlong isolated agent
path exited 2 and are excluded. Correct MSYS paths, public dearmor and gpgv
completed without a private agent. An expired historical unused HashiCorp subkey
warning did not identify the actual valid signing subkey.

| Package/platform | Signed archive SHA-256 | Extracted executable SHA-256 |
| --- | --- | --- |
| Terraform windows_amd64 | b0fcd57e2abd19fc6d8e64b86a22f5f3fb734b0407385553cdcffc64677f18b6 | 4e66e3d07cc765e69cdafe7b5b8b95bdf83a9f246746ede347353d42f489fda7 |
| Terraform linux_amd64 | 76edd0b22d2f27d3d2e097cd793209646f719cf60f02ff3af626b07361137da1 | c39d41adb17963bac5dd610ad47815dd81e945371a7cabc344a45d63b1b093bd |
| Auth0 windows_amd64 | 9cc9f2113fb4b06ddd4a51af7f3d0afe7efcf50f496fc2c4ce581ceccd2c96e9 | f812c54e7bdeea99cf3c729e65861f0a7f22bf66743f4e2f2057fb5994d892ee |
| Auth0 linux_amd64 | 917d48ee0666a1d49c875901fb37cdfd9f6f826aea598ed260271fb66d589d40 | e90d4c9f3f41da8c1645f18e62164bcb992cdcdfc7c84624c02b293279414559 |

Archives were expanded only after authentication, with exact flat-file layout
and traversal/link/size checks. No installer or global PATH change occurred.
The generated lock was copied byte-for-byte, SHA-256
684321b36551b1fa879b45862199ec4089d9672a7687af4cbf0a5489006dcace.
All 14 signed manifest zh entries were preserved. Independently recomputed h1:

- windows_amd64: h1:sI7TR+r59/fnOUNsYW7JVCREGy17OZLNkjnc6m6WcNQ=
- linux_amd64: h1:63iVrTRd6MI+ms1rBbea0VZ+RUwOGpZU5fbADKliTw4=

Only Windows executed Terraform/provider acceptance. Linux has authenticated
package and lock coverage, not runtime-test acceptance.

## 4. Source and execution ownership

The exact material scope is eight added files and three append-only Markdown
relationships, including exactly two new Python files. The root has five
frozen inputs, the local module four, and the only resource model is
auth0_action.post_login: "GMI offline contract", node22, post-login/v3,
code=file(artifact_path), deploy=false. There are no secrets, dependencies,
bindings, other resources, data sources, backends, remote modules or provisioners.
Only the three frozen digest/byte-count/draft-contract outputs exist; all derive
from actual resource/module wiring.

The fixed synthetic profile is gmi-offline-client / con_gmi_offline /
Gmi-Offline / https://gmi.example/claims/auth0-session-attestation.
Exact keys and types are checked before G17U typed construction. G17W renders
the full artifact; neither a body-only file nor another fixture is accepted.
The unchanged body is 3,162 bytes, SHA-256
1df71cbc69fd05e211c3c859b80ba8492b0279ea425817a09c2f4e91fbc7b913.
This fixture's complete artifact is **3,476 bytes**, SHA-256
4e2e7f806f8e06ce26e3ca4aa6bde1bba32a56b3c99c19b231562ff8042d94d6.
The G17Y artifact was neither executed nor committed. The required unchanged
G17W test owners retained their own synthetic JavaScript execution.

The purpose-specific verifier exposes exactly the six frozen CLI flags.
Admission checks reject incoming authority keys even when empty, malformed
identities, alternate packages/locks, extra files and execution shapes, unsafe
paths and absent OS isolation. Windows GetSystemDirectoryW, not an incoming
SystemRoot value, locates the fixed policy executable; mismatched SystemRoot
and UNC inputs are rejected. Ancestors are checked from the root toward the
child, rejecting reparse points before looking below them. The bounded
string/comment/block lexer admits only the reviewed token streams.
Snapshot, artifact, lock and installed-provider
identities are checked again between commands. This is a fixed contract guard,
not a general HCL parser or generic runner.

Each fixed child starts suspended, is assigned to a nested Windows Job, then
resumes under the inherited official offline token. Job-wide termination and
reap are mandatory even after the primary child exits. The command deadlines
are 30/30/180/180/180/300 seconds; schema stdout is capped at 16 MiB, other
Terraform stdout at 1 MiB and stderr at 512 KiB. The fixed read-only policy
query has its own 30-second/8-KiB stdout bound. No arbitrary command, cwd or
environment map is accepted by the CLI.

Native execution uses version; three-owned-file fmt -check; init with
-backend=false -input=false -lockfile=readonly; validate -no-color; providers
schema -json; and only the selected mocked test file. On this Windows version,
the filter uses the equivalent native separator,
-filter=tests\offline.tftest.hcl. The initial forward-slash filter returned
"0 passed, 0 failed"; the verifier correctly rejected that as not acceptance.
The corrected same-file filter executed all six runs. No standalone plan,
apply, destroy, import, refresh, console, state operation or real provider
acceptance test ran.

All runs explicitly select command=plan and auth0.offline. The positive run
asserts real code/digest/bytes and draft attributes. Negative runs target exact
wrong-mode/count validations, actual digest/count resource preconditions and
invalid-profile validation. Local-module runs expose the actual owned resource;
they do not override or replace the module. Python source-mutation cases cover
forbidden deploy/runtime/trigger, secrets/dependencies/bindings and extra entry
points before spawning.

## 5. Actual verification and incident dispositions

The existing current-worktree Setup marker and six inputs matched; Setup was
not rerun. Python 3.13, interpreter, editable package, distribution and
site-packages ownership were checked against the actual backend-local venv.
Every Python acceptance command used that interpreter and backend cwd through
the official offline entry, with fresh external pytest/mypy locations.
Top-level heavy suites ran serially; existing workers/timeouts/assertions and
canonical early environment removal were unchanged.

| Gate | Actual result |
| --- | --- |
| Native version, fmt, readonly init, validate, schema | Passed; schema captured externally, 451,925 bytes |
| Native mocked plans | Six passed, zero failed/skipped on Windows; final frozen source rerun passed |
| pip check | No broken requirements |
| ruff format --check . | 326 files already formatted |
| ruff check . | All checks passed |
| mypy src tests | 303 source files, no issues |
| mypy tools/verify_auth0_iac_contract.py | One source file, no issues |
| New focused owner | 106 passed, 1.67 seconds, including system-directory, UNC and parent-first reparse admission |
| Related G17U/G17W/API/static/PG foundation owners | 728 passed, one warning, 14.54 seconds |
| Fresh clean full pytest | 5094 passed, 20 warnings, 195.69 seconds; final frozen source |
| Fresh exact-seven-hostile full pytest | 5094 passed, 19 warnings, 227.42 seconds; final frozen source |
| Clean/hostile canonical offline CLI | Each: seven paths, eight outputs, zero provider calls; exit 0 |
| Absent/unreachable database preservation | Existing foundation/API owners passed, no connection or engine construction for current application |

Final clean emitted 20 warnings and hostile 19: existing Starlette/AnyIO and
Alembic deprecations, plus one existing Pydantic field-alias warning in clean.
No warning threshold or dependency was changed. Earlier successful 5,091- and
5,093-test full-suite pairs preceded the final admission tests; the two 5,094
runs above are the final-source full regression evidence. The related 728-test
run preceded those last three admission cases; final full suites include them.

Excluded implementation attempts remain explicit: incoming OPENAI_API_KEY and
GMI_IGDB_CLIENT_SECRET presence caused zero Terraform startup; values were never
read, and only the subsequent child environment was sanitized. Long acquisition
mirror access caused native init checksum AccessDenied; copying identical
authenticated ZIPs to approved shorter scratch cleared that locator failure
without ACL/security changes. The exact low-level access-denial cause is not
claimed. A lexer heredoc rejection test initially failed and was fixed; Ruff
line-length and mypy import-owner errors were corrected only in the two new
files. Failed attempts are not passes, and prior P1/P2/P3 or waived G17W
activities have not been reclassified.

## 6. Boundaries, retention and delivery

Real secret-exclusion proof is **NOT performed**. There is one draft resource
model and zero actual resources, drafts, deployed versions or bindings.
Terraform may use internal synthetic test state; this does not claim that
Terraform never has state. No real state or saved plan was read/written.
The verifier rejects unexpected root state/plan/crash files; raw schema, minimal
snapshots, authenticated archives/mirrors, public keyrings, logs and repair
evidence are retained externally. A host-side listing of a current pytest-owned
private temp child was denied; no ACL change or deletion followed. Old
G17U/G17W/jsdom roots were not accessed or cleaned. Extra cleanup/final-static
batches were omitted under the unchanged proportional rule, not claimed passed.

The full G17X/G17V roadmap and estimates remain unchanged: W3 business/tenant
decisions; W4 real resources/email/deployment; W5 sanitized source/version/
binding/drift readback; W6 harness; W7 provider-only 6a; W8 zero-user production
readiness before BFF freeze; W9 separately approved BFF, Cookie/CSRF, React and
full-browser 6b. AuthDB-4 lifecycle/operator work, PostgreSQL ReportHistory and
ProjectRecords, migration/export/deletion, OpenCritic -> IsThereAnyDeal ->
Gamalytic, managed hosting/recovery/quotas/extension decisions and all six
release gates remain independent. No-custom-audience live C1 failure requires
its own rebaseline; no audience/UserInfo/refresh or token-POST retry was added.
Resend, complete secret exclusion, custody/backend/business/security settings
and live acceptance remain unresolved. The 300-second ID-token TTL is not
configured by this slice.

Filesystem runtime remains 30/30, database foundation g16b0001 -> g16v0011 with
11 revisions, 28 authentication exports and five equality owners, accepted but
uncomposed G17U/G17W/Runtime 1–4, and no automatic email-based linking.
G12.1–G12.5, Custom preview/decision continuity, seven report families, Vite
advisory, API/artifact compatibility, language boundaries, inherited estimates
and Gate 1's retained limitations remain. Gate 2 is unapproved/unstarted.

Real Auth0/provisioning/deployment/binding, real-state exclusion, live IaC
backend/plan/apply/import, email/OTP/reset, harness 6a, BFF/React/browser 6b,
real DB/Docker, frontend/WebExtension/browser/native download, hosted recovery,
source-live and Gate 2 are **OMITTED — NOT PASSED**.

Delivery contract: local-only codex/phase-6g-g17y-offline-auth0-iac-scaffold;
B -> M with the eleven material paths, first main-only push/readback; then S
changes only handoff/history, second main-only push/readback. M's title is
"feat: add credential-free Auth0 IaC scaffold"; S's title is
"docs: record Phase 6G-G17Y push status". No PR, remote feature, merge commit,
force/amend, tag or Release mutation is permitted. Actual identities and
completed first-push facts belong in the subsequent status correction;
independent post-delivery closure is still required.

The fixed v0.9 tag object 3146118e5184a0ed50e0f26ab17e54443a47faa1,
peeled 6f0f503a7367d5b3b5ccaf8d12fa8e583872c005, and Release 370723421 were
read-only checked: published, non-prerelease, latest, zero custom assets.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Supplied independent bounded closure and later proof contract

The user supplied the independent conclusion:

> Pass — bounded credential-free offline Windows-executed Auth0 IaC scaffold foundation accepted.

That review checked final GitHub identity, two-commit ancestry/scope, material
preservation, the full verifier/unit/HCL/lock/README/acceptance/G17X contract and
relevant G17U/G17W/Runtime 1–4 seams. It found no mandatory G17Y runtime or
documentation correction and no required G17U/G17W or Runtime 1–4 production
correction. This is supplied independent source/contract closure, not a rerun
of historical executable acceptance or new Linux/live evidence.

[The later exact proof contract](auth0_synthetic_provider_secret_state_omission_proof_contract.md)
records its own native/GitHub object and public-source checks, freezes full
synthetic omission ownership and selects one separately approvable Linux
release-binary HTTPS candidate outside infrastructure/auth0. It creates no
proof executor and changes no G17Y source, CLI, inventory, pins or test result.
Windows-only execution/Linux package-lock-only coverage, ceiling 48/actual
32–35 acquisition, separate registry/discovery retries, failed live trace read
and retained post-exit reconciliation remain. Historical 1385 repair is not
reopened; G17U cleanup remains user-owned/unverified; G17W's two User-waived —
NOT PASSED activities and G17Y/maintenance omitted extras retain their exact
dispositions. All preceding bytes, failures, warnings and retention facts are
preserved. Full omission, actual provisioning, W3/Resend/backend/custody,
W4–W9/BFF, full roadmap/gates and inherited estimates remain outstanding.
