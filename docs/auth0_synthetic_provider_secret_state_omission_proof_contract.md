# Auth0 Synthetic Real-Provider Secret/State Omission Proof — Exact Contract Freeze

Decision date: 2026-09-06. Classification: approved docs-only implementation /
planning-only contract freeze; zero product runtime implementation, proof
execution or real provider-resource mutation. Not Release-qualified. This is a
descriptive work package, with no successor phase number and no G17Y correction.

## 1. Decision, authority and evidence boundary

**Outcome B: the full proof program is decomposed; only the named first
candidate in Section 7 is ready for separate implementation approval.** Its
release-binary HTTPS mechanism has source support; Linux native qualification,
actual provider behavior and scanner acceptance are unexecuted mandatory gates.
Complete omission proof and real provisioning remain blocked. A failed native
gate stops the candidate; it does not authorize a substitute mechanism.

[G15](phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md)
remains product authority;
[G17T](phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md)
and [G17V](phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md)
retain authentication and W1–W9 authority. This document is the sole complete
proof-contract owner subordinate to
[G17X Section 5](phase_6g_g17x_auth0_iac_engine_provider_resource_coverage_and_state_secret_contract_freeze.md).
It refines that section without changing pins or complete exclusion. The
[G17Y record](auth0_iac_offline_scaffold_contract_acceptance.md) owns the accepted
scaffold. Approval of these Markdown changes authorizes no future command here.

Native fresh fetch, local main/origin/main/FETCH_HEAD, direct HTTPS remote main
and GitHub agreed on starting B. Full native/GitHub objects were checked:

| Object | SHA | Title | Tree | Sole parent |
| --- | --- | --- | --- | --- |
| B / G17Y status | 2f56b4db5f4946f318667806c5e6a382c218dfa5 | docs: record Phase 6G-G17Y push status | fbe2745df162acef631dcc919b0aee7f7c24b8c4 | 911794b3f25accbb5d2318bda4d79f118bcc3325 |
| G17Y material | 911794b3f25accbb5d2318bda4d79f118bcc3325 | feat: add credential-free Auth0 IaC scaffold | 3c2f45bc49a78a39342cdd1114354fbdbd7a36d5 | cac752b58e237002aee701089bd75ac90cf2bda5 |
| G17Y starting commit | cac752b58e237002aee701089bd75ac90cf2bda5 | docs: record bounded execution maintenance push status | 3d02afd49693bdcc0922cfbda1d9d77c0c2e698b | 18c3a9e089c8ff4c37c4923d36ca69eff5262bd8 |

G17Y native scope is material eleven paths +2229/-0, status two +122/-0,
aggregate two linear commits, thirteen unique paths +2351/-0. This task observed
23 registered worktrees, all accessible and clean, no prunable entry or checked
operation/lock conflict. Main remains in its actual primary worktree. These
counts describe this preflight, not permanent repository constants.

The user supplied this independent predecessor conclusion:

> Pass — bounded credential-free offline Windows-executed Auth0 IaC scaffold foundation accepted.

That review checked final GitHub identities, ancestry/scope/material preservation,
the full verifier/unit/HCL/lock/README/acceptance/G17X contract and relevant
G17U/G17W/Runtime 1–4 seams. It found no mandatory G17Y runtime or documentation
correction and no required G17U/G17W or Runtime 1–4 production correction. It
is supplied independent source/contract closure, not this task rerunning tests.

Evidence layers remain separate: this task's actual Git objects and text checks;
the supplied independent conclusion; repository-recorded/Codex-reported Windows
execution, package verification and historical approvals; current public primary
source research; and future unexecuted synthetic/live work. Missing original
approval conversations, private traces, repair backups and historical logs were
not inspected. Historical Windows execution does not establish Linux acceptance:
Linux had package/lock coverage only. Acquisition ceiling 48 and actual 32–35
remain distinct; actual was not exact 32. Registry retry and svchost discovery
retry remain separate. Live trace reading failed; post-exit reconciliation is
retained. The recorded targeted 1385 repair is not reopened. G17U cleanup remains
user-owned/unverified. G17W's two historical activities remain **User-waived —
NOT PASSED**. G17Y/maintenance omitted extras stay omitted, not newly waived.
Failures, warnings and external evidence retention are not erased.

| Level | What evidence supports | What it cannot establish |
| --- | --- | --- |
| L1 | Versioned schema/source and upstream test reading identifies actual code paths | No executable acceptance; reading a test is not passing it |
| L2 | G17Y native Terraform mock plans establish offline wiring, guards and artifact seam within its accepted Windows boundary | mock_provider replaces CRUD; no actual resource flatten/persistence proof |
| L3 | Future actual Terraform plus selected real provider implementation against owned synthetic HTTPS API/values; actual engine state/plans inspected | No real tenant, credential, Auth0 entitlement or actual backend acceptance |
| L4 | Separately approved real Auth0/custody/backend/live acceptance with exact credential/resource/request/data/retention scope | Cannot be inferred from L1–L3 or this docs delivery |

L3 claims quantify only the selected versions, defined operation paths, complete
executed matrix and actually inspected artifact surfaces: no forbidden synthetic
canary persistence was found within those bounds. Complete means complete frozen
coverage, not a theorem about every configuration, arbitrary encoding/value or
past/future version. Source-level harnesses, rebuilt/transport-patched providers
and mocked engines have weaker/different evidence than unmodified official
release binaries over verified HTTPS.

## 2. Versioned source and mechanism decision

All public sources in Section 11 were read on 2026-09-06. Provider v1.56.0 tag
was independently resolved to `573bb7646fdcd2b4bb19064c36ae5622dfe0e876`;
Terraform v1.15.9 to `87488977e32a400445e0c0b4d95c0713a5eee941`.
Pins remain Terraform **1.15.9**, source **registry.terraform.io/auth0/auth0**,
provider **1.56.0**, official **linux_amd64** binaries for the future primary path.
No binary, release ZIP, checksum/signature package, schema command or upstream
test was executed/acquired here.

P-CFG defines optional domain and explicit mutually exclusive authentication
modes. SDK1 and SDK3 strip an incoming scheme, prepend HTTPS and retain URL
host:port. SDK1 uses /api/v2; SDK3 constructs its corresponding /api/v2 base.
Thus domain `127.0.0.1:<owned-port>` is a supported source path to a synthetic
HTTPS origin. Supplying http:// does not select plaintext. The provider does
not expose SDK test overrides for an insecure transport or custom HTTP client.
Configure creates both SDK clients; the client/credentials/connection paths in
the first matrix use SDK1 GetAPI. Creation of SDK3 alone does not prove its wire
paths. SDK1 client-credential token acquisition uses a separate OAuth2 client
at the same origin's /oauth/token, not necessarily the custom Management API
transport. SDK3 token-source construction is separate again. Every client must
remain inside isolation, even when the first case supplies a static token.

**Selected mechanism:** a qualified, non-admin Linux x86-64 executor, unmodified
official binaries, explicit synthetic api_token, private network namespace with
only task loopback, and a task CA/server certificate with an exact 127.0.0.1 IP
SAN. Go's Linux root loader supports process-scoped SSL_CERT_FILE and
SSL_CERT_DIR; use a fresh process, the task CA file and an empty task directory.
No hosts/DNS/proxy/system trust edit, real hostname resolution or verification
skip is needed. Certificate/key generation is future synthetic execution only.

Go Windows verification instead uses the Windows platform certificate path;
root_unix environment behavior is not Windows evidence. An equivalent
process-only trust injection through this provider interface was not established.
Reusing G17Y Windows execution would leave that essential gap. Windows execution,
source-only/recompiled transport seams, plaintext HTTP, provider patching,
insecure TLS and global CA installation are rejected/deferred alternatives,
not automatic fallbacks. A separately approved alternative must state its weaker
evidence and additional gates. No real tenant is a feasibility workaround.

Provider go.mod selects go-auth0 v1.48.0 and v3.3.0, rehttp v1.4.0,
oauth2 v0.36.0, plugin SDKv2 v2.40.1, and Go minimum 1.25.8. Release workflow
uses go-version-file with check-latest; minimum Go version does not identify the
compiler inside the released executable. G-PLATFORM must inspect actual binary
build information and confirm applicable TLS/transport behavior before running.
Go 1.25.8 source supports this mechanism, not an invented release build identity.

G-PLATFORM also qualifies already available, non-setuid bubblewrap **0.11.0**
and a Linux kernel permitting unprivileged namespaces. Its source provides
user/mount/PID/network/IPC/UTS isolation, loopback setup, environment clearing and
PID-1 reaping. No automatic installation, sudo, user-namespace enablement, kernel,
seccomp/LSM policy or host permission change is included. Unavailable isolation
is a failed gate. Source support makes this a testable candidate, not a claim
that the current Windows host already provides this Linux environment.

The exact policy uses --unshare-user, --unshare-pid, --unshare-net,
--unshare-ipc, --unshare-uts, --disable-userns, --assert-userns-disabled,
--new-session, --die-with-parent, --cap-drop ALL and --clearenv; do not use
--as-pid-1 or an optional/try isolation flag. Run a mapped nonzero UID/GID,
verify zero effective/permitted/ambient capabilities and NoNewPrivs, and retain
bubblewrap's PID-1 reaper. The outer supervisor owns the sandbox PID namespace
and its termination; killing a shell/process group alone is insufficient.

The mount policy creates a fresh root, read-only qualified executable/library
bundle at /toolchain, read-only exact proof source at /proof, and one new writable
evidence root at /evidence, with private /proc, minimal /dev and tmpfs /tmp.
Do not bind host /, home, runtime sockets, credentials, Docker, SSH agent, DBus,
user CLI config, caches or repository runtime data. Use task-only hosts/resolver
files with no DNS service; literal-IP endpoints require no lookup. Do not alter
host files. Engine/plugin local Unix/TCP IPC stays inside this namespace and
private writable directories. Private loopback cannot reach other host localhost
services. New listener ports are kernel-assigned by binding 127.0.0.1:0 inside
the namespace; the held socket and authenticated supervisor pipe establish
ownership, not a port discovered on the host.

Before the provider starts, fixed owned probes establish read-only/writable
boundaries, denied access to a task-owned sentinel outside the mount boundary,
namespace separation, plugin IPC and cancellation/reaping. A negative network
probe uses only a task-owned peer in an isolated qualification namespace, never
Auth0, cloud metadata or unrelated localhost. No default route or non-loopback
interface is allowed. No inherited proxy/cloud/Auth0/token/debug authority is
available. Probe or observer failure stops before tested requests. Qualified
paths, binary identities, kernel and namespace checks are private evidence;
public summaries publish only safe platform/version/check classes.

## 3. Effective retries, budgets and observation

P-CFG wraps rate-limit logging around a rate-limit transport around a
retryable-error transport around http.DefaultTransport. Management.WithNoRetries
turns off the SDK1 retry layer, not these wrappers. The inner rehttp layer allows
three retries for 500/502/503/504/524 and selected transport errors, with jitter
bounded by min(500 ms times 2^attempt, 10 s). The error predicate excludes certain
wrapped redirect/scheme/certificate errors; do not generalize that to every TLS
error shape. The outer 429 path has no retry-count maximum. X-RateLimit-Reset
controls waiting; missing/unparseable values fall back to approximately five
seconds. Large/past reset values require their own cases. Each outer retry can
restart the inner allowance. rehttp drains retry response bodies, can buffer
request bodies for replay, and its configured PerAttemptTimeout is zero here.
An outer metric wrapper cannot count each nested wire retry.

SDK3 adds its own maximum-three-attempt retrier for 429/408/5xx and can sleep up
to 60 seconds; relevant future SDK3 calls require independent observation. Its
token source and SDK1 OAuth2 client credentials have separate behavior. OAuth2
AuthStyleUnknown probes Basic first and can try credentials in parameters after
failure. Neither this nor provider retry changes GMI ordinary OIDC's one code,
at most one token POST, no retry/second-secret fallback rule. Terraform registry
acquisition, svchost discovery, provider API retry and ordinary login are four
separate owners. Read upstream tests are not observed retry counts.

The provider custom http.Client does not set a total timeout or CheckRedirect.
Go's default redirect policy stops after ten requests; that is not this project's
redirect allowance. No supported provider flag discovered here sets all desired
connect/read/retry deadlines. Server timers and a separate supervisor enforce
the project boundary, without claiming to change an internal client timeout.
Request-body draining and sleeps must be interruptible by whole-tree termination.

All limits below are **future project-selected ceilings**, not measurements.
First candidate has exactly five cases Q0/Q1/Q2/Q3/Q4 (Section 7); remaining
program budgets apply only after each owner's exact execution approval. Ceiling
exhaustion stops; it is never permission to complete an extra request.

| Class | First candidate, per case / aggregate | Later full-matrix owner ceiling | Evidence rule |
| --- | --- | --- | --- |
| This task public research | Official source/document reads only; exact transport-attempt total not measured | Not carried into execution budgets | Public fetch is not package acquisition or provider proof |
| Future package acquisition | Separate prequalification approval: at most 24 HTTP requests total, redirects included, zero automatic retries | New approved ledger if insufficient | Only exact official package/sum/signature/registry origins; no acquisition by proof executor; G17Y 48 not inherited |
| Synthetic API requests | 16 / 64 received HTTP requests, including partial/denied/failed requests | 64 per case, 2048 aggregate for the frozen matrix | Admission cap is not proof of unseen client attempts; record all excess arrivals and stop |
| TLS connections/failed handshakes | 24 / 96 connections; 8 / 16 failures | 96 / 3072 connections; 32 / 1024 failures | Separate from HTTP; record accepted, completed and failed handshakes |
| Redirects | 0 / 0 | Only F6: 2 owned-origin hops per case, 8 aggregate | Unexpected redirect fails normal path; denied egress never becomes a permitted external fetch |
| Provider retry attempts | Expected 0 for Q1; ceiling 3 additional received requests per case, 8 aggregate | 16 additional received requests per case, 256 aggregate | Detect from method/route/operation ledger; unknown internal attempts remain unknown; outer 429 is not finite in source |
| Credential acquisition | Static token: 0 / 0 token POSTs | A2 only: 2 per case, 8 aggregate | Token and Management client ledgers separate; no CLI/dynamic/private-key mode |
| Semantic mutations | Q1 at most 3; all other first cases 0; aggregate 3 | 8 per case, 128 aggregate | Count object create, method change and secret replacement independently of repeated requests |
| Reconciliation | 2 per case, 8 aggregate, reserved inside API ceilings | 4 per case, 128 aggregate, inside API ceilings | Read-only synthetic API plus durable service journal; no blind mutation replay |
| Local IPC | At most 4 concurrent plugin sockets, 8 connections per command, 64 per suite | 8 / 128 per case, 4096 aggregate | Endpoint/process ownership observed; no external socket |
| Negative egress | Q0: at most 2 owned probes total; zero successful egress | F6/qualification: 4 per case, 16 aggregate | Never probe real Auth0/cloud metadata/unowned localhost |
| Real Auth0/cloud/service | 0 | 0 throughout L3 | L4 needs independent exact approval |

Each command has a 120-second wall deadline, case 300 seconds, first suite 900
seconds; later full program 300 seconds per command, 600 per case, 7200 total.
Qualification probes have 5 seconds each, 30 total. Server connect acceptance /
TLS handshake / headers / body / response-write deadlines are 3 / 3 / 3 / 5 / 5
seconds. These are service/supervisor deadlines; lack of a configurable provider
connect/read timer is explicitly retained. Q2 TLS rejection is cut off at 15
seconds even if the provider is still retrying. Limit 64 KiB request/response
body, 16 KiB headers, 16 concurrent connections and 16 service worker threads;
first candidate uses one serial operation, Terraform parallelism=1.

Freeze attempted, received, admitted, completed and semantic-effect counters as
different fields. Attempted means observer-established outgoing attempt, never
an inference from successful responses. If only server receipt is known,
attempted=null with an uncertainty reason; do not report an exact client total.
The observer starts before any tested request, records TLS/partial HTTP ingress
before admission, fsyncs ordered journal events before acknowledging mutations,
and preserves rejected arrivals. The request/effect journal stores method, route,
body size/hash, canary channel labels and semantic transitions, not raw token or
secret values; raw synthetic wire fixtures, if retained, belong to the separately
labelled input/control corpus. The supervisor separately captures process
lifetime, IPC endpoints and timeouts. Server counts alone cannot close the full
attempt-budget gate; unobserved attempts or lost journal/capture make that gate
Invalid, even when all received counts fit. Q1's native gate must establish
sufficient accounting for its bounded no-fault path before acceptance. Later
retry/redirect cases cannot inherit that no-fault accounting conclusion.

On timeout, observer loss, body/output limit or unknown mutation outcome: stop
issuing work, preserve journals and originals, send TERM to the isolated tree,
allow two seconds, kill the sandbox/PID namespace, reap within five seconds and
join capture/service threads. Keep the service journal available through failure
capture; closing the HTTP listener is not cancellation. Failure to prove all
descendants dead is Invalid and blocks cleanup/new cases. After quiescence use
only reserved read-only reconciliation; distinguish applied/not-applied/unknown.
No retry of create, rotation or incremented counter until separately reviewed.

## 4. Artifact, detector and result contract

Future synthetic classes are separate: provisioning static token, provisioning
M2M secret/acquired token, generated initial client secret, login secret v1/v2,
legacy ordinary secret, signing-key/encryption/nested-connection canaries and
backend credential/control values. Generate unique high-entropy synthetic
ASCII values per channel/version/case in task memory; use no real token, email,
tenant/client/connection or person. IDs such as gmi-synthetic-client are fixture
identifiers, never production configuration. Synthetic API memory/wire and an
explicit restricted detector corpus may contain these values. Their presence
is not a state leak. Engine-produced copies of source/configuration, logs,
backend metadata and saved-plan entries are always outputs to inspect.

Only synthetic ephemeral+sensitive variables inject normal provider/login
canaries, through an allowlisted child environment, never argv, tracked source,
plaintext tfvars or root outputs. Unsafe fixtures are explicitly segregated and
approved per case. A detector corpus does not excuse copying canaries into plan
configuration. Scan originals before redaction, without dropping keys, filtering
fields or deleting evidence. Track both old and new versions simultaneously.
Sensitive masking, ephemeral lifetime, write-only omission, encryption, TLS and
custody are separate guarantees; none substitutes for complete output exclusion.

Artifact set **ALL** applies to every executed matrix case, with expected
existence fixed before its operation. It includes current terraform.tfstate;
previous/backup/historical/retained copies; saved plan and previous embedded
state; show -json for plan/state and output -json; all stdout/stderr/provider
failure diagnostics; .terraform backend metadata, lock info, TF_DATA_DIR, private
HOME/TMPDIR/cache files; recovery errored.tfstate, crash output, and any unexpected
file. Absent optional crash files are recorded absent; a missing required plan,
state or journal is Invalid. Q2 expects a valid saved pre-apply plan but no
successful-resource state; an empty/partial engine state is inventoried if made.
Do not read existing real state/caches or old task evidence. Immutable qualified
binaries/modules have an input hash inventory, not an exception for writable
cache copies. No core dump is enabled; an unexpected dump is quarantined/Invalid.

| Format owner | Required bounded inspection |
| --- | --- |
| TF-STATE v4 JSON | Strict UTF-8/JSON, version and expected lineage/serial/schema; recursively inspect all values including attributes, outputs, identity and base64-decoded private bytes. Never inspect only sensitive_attributes or visible CLI text. |
| TF-PLAN v1.15.9 | Validate ZIP directory/CRC, reject duplicate/traversal/symlink/encrypted/unknown entries; inspect tfplan, tfstate, tfstate-prev, tfconfig/modules.json, every tfconfig/m-*/ source entry and .terraform.lock.hcl when present. Raw grep of compressed bytes is insufficient. |
| TF-PROTO format 3 | Parse pinned planfile.proto recursively, including variable DynamicValue, backend configuration, changes, output changes and resource private bytes; DynamicValue is MessagePack. Check Terraform version, field/wire framing, truncation and unknown fields rather than silently skipping unrecognized data. |
| TF-CTY MessagePack | Decode strings/binary/maps/arrays and go-cty v1.18.0 unknown extensions: type 0 plus type 0x0c refinement maps (at most 1024 bytes), including known string prefixes; inspect all payloads. Unsupported extensions or undecodable private payloads are Invalid unless a specifically frozen bounded decoder covers them. |
| Text/JSON/byte controls | Raw UTF-8 and UTF-16LE/BE controls, JSON escapes, one URL-percent decode, base64/base64url and hexadecimal controls; parse format-declared containers first, then at most two encoding layers over bounded candidate strings. No arbitrary recursive decoding or claim about unknown encodings. |
| TF-BACKEND and spill | Inspect backend config in plans/.terraform, local recovery state and stdout emergency dump before redaction. HTTP fault model is separate from actual S3 credentials, SSE-KMS, locking, IAM or recovery acceptance. |

Limits: individual ordinary artifact 16 MiB, state 32 MiB, saved plan compressed
32 MiB/uncompressed 64 MiB, 128 ZIP entries, depth 32, 100,000 decoded nodes,
4 MiB per decoded scalar, 128 MiB total per case and 512 MiB first-suite output.
Later program aggregate 2 GiB. Capture stdout/stderr up to 8 MiB per stream per
command; exceeding a cap stops capture/execution as Invalid, never truncates to
a passing subset. Scanner 30 seconds per artifact, 120 per case, inside suite
deadlines. File inventory rejects external symlinks/hardlinks and unexpected
mounts. All expected artifacts record existence, size, SHA-256, format, completeness,
matching safe field-path classes and result, without public canary values.

The scanner owner must implement positive controls for every frozen format and
encoding, including compressed plan configuration, protobuf/MessagePack private
fields and state private bytes, plus negative controls and old/new simultaneous
matches. Controls that are hand-built validate detection, not provider omission;
only actual engine artifacts count as engine persistence evidence. Unknown
format, absent/unreadable/truncated artifact, parse/observer/scanner fault,
limit breach or unexecuted required operation is **Invalid**, never zero-match
Pass. No required artifact may be silently removed from the expected inventory.

Two independent axes are mandatory:

| Execution validity | Operation omission readiness | Meaning |
| --- | --- | --- |
| Valid | Pass for this admitted path | Exact path/effects occurred, all required artifacts and controls checked, forbidden canaries absent, budgets/containment verified |
| Valid | Fail for this admitted path | Forbidden persistence or unauthorized semantics observed; preserve evidence and block real-secret use |
| Valid | Forbidden-path limitation detected | A predeclared unsafe/legacy control was correctly detected; detector control passes, operation remains inadmissible |
| Invalid | Blocked/unknown | Missing execution, artifact, observation, format, containment or cleanup/lifetime evidence; no omission claim |

A normal production-admissible path that leaks cannot be renamed an expected
failure to obtain Pass. A correctly detected no-marker import or legacy-state
hazard does not need artificial field deletion to validate the detector, and
never gains production permission. Hand-editing a state to remove a canary
cannot prove provider cleanup. Whole-program L3 completion requires every L3
matrix row's executed disposition, all admitted paths passing, hazardous paths
explicitly excluded/remediated, no unresolved Invalid acceptance gate, and an
independently reviewed surface inventory. G5 is an L4 residual, not a circular
prerequisite to finishing L3. Deliberately injected Invalid controls complete
only when their outer owner proves correct fail-closed detection/termination;
the invalid target execution itself never earns omission Pass. L3 still does
not close L4.

Future raw synthetic evidence belongs only in a newly approved external root,
mode 0700 directories/0600 files, without upload. Retain originals and unsafe
controls for seven days after review, unless a failure requires an explicitly
recorded extension; the future approval must include that retention and its
named custodian. Cleanup is exact-root-only after termination verification,
with before/after inventory; a failure remains retained and reported. No routine
Terraform destroy, real-resource deletion or broad temp cleanup. Public/repository
reports contain case IDs, versions/source identities, counts, safe field classes,
artifact size/hash/completeness, outcomes and limits only. No raw canary request,
state, plan, log, private path/SID/account or opaque support/session identifier.
Process lifetime, access and termination can be verified; secure erasure of
Python/Go/OS memory is not claimed.

## 5. Complete proof matrix and ownership

Source IDs below resolve to exact versions and source links in Section 11.
ALL means the complete Section 4 artifact inventory, not just current state.
V/P requires Valid execution plus omission Pass; V/F means Valid execution with
a real admissible-path failure; H means correctly detected hazardous control
with the path still forbidden; I means Invalid under Section 4. Every row uses
I for incomplete execution/observation/inspection. A negative control accompanies
each normal row; H1–H4 positive controls are prerequisites, not a substitute.

Owners are P0 (first candidate: Linux mechanism, detector and fresh basic path),
P1 (provider lifecycle/legacy/alternate reads and transport failures), P2 (engine
backend/recovery artifacts), and L4 (real custody/resource acceptance). P1/P2
are bounded responsibility clusters, not assigned phases or approval to implement
all their files. Their exact sub-slice contracts remain separate approvals.
P0 supplies shared evidence infrastructure once; do not create duplicate runners
or force each row into a separate material slice.

| Case | Exact owner | Input/canary | Starting state | Operation | Expected API / semantic effects | Persistence criterion | Artifacts | Control | Result | Implementation owner | Residual gate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | P-CFG/SDK1 | Static provisioning token | Fresh configured root | Configure/plan/apply | No token POST; Bearer only to owned API | No provider token in outputs/config copies | ALL | Wrong CA; detector token corpus | V/P or V/F | P0 Q1/Q2 | Other auth modes, L4 |
| A2 | P-CFG/SDK1/SDK3/OAUTH | Synthetic provisioning secret and acquired token | Fresh client credential cache each subcase | Configure then API read | /oauth/token; Basic-first/parameter-probe failure variant; SDK clients separated | Neither secret nor token retained | ALL | Token error body and both auth styles | V/P or V/F | P1 | Real provisioning/lifecycle custody |
| B1 | P-CLIENT/P-FLAT | Initial generated secret | No client/state | Client create/read | POST clients then GET id; one client created | auth0_client omits returned client_secret; diagnostics also omit | ALL | Initial-secret positive corpus | V/P or V/F | P0 Q1 | Partial creation, L4 |
| B2 | P-CLIENT/P-FLAT | signing_keys maps; encryption_key values | Fresh and existing synthetic object variants | Create/read/refresh | GET returns separately typed empty/nonempty/missing fields | Inspect every mapped value; private-key-shaped adversarial map is a hazard experiment, not a real-service assertion | ALL | Computed signing_keys canary expected to expose risk; old encryption config control | H, or V/F on admitted path | P1 | Exclude/resolve each secret-capable field before real use |
| C1 | P-CRED/P-FLAT | Login secret v1; positive marker 1 | Fresh regular_web client | Credentials create with basic | GET fields; PATCH method; PATCH secret; GET full; two changes | No ordinary or write-only value; marker/method may persist | ALL | v1 and generated secret detection | V/P or V/F | P0 Q1 | Entire lifecycle remains |
| C2 | P-CRED/P-FLAT | New v2 and prior v1 | Accepted v1 state | Update with marker 2 | Read, one secret replacement, read; no method change expected | Neither value in any current/old/new artifact | ALL | Both secrets seeded in corpus | V/P or V/F | P1 | S1/real rotation |
| C3 | P-CRED | Same marker and same value; separately changed value/same marker | v1 state | No-op plan/apply; changed-value same-marker plan | No secret PATCH expected; observe reads; version is the write trigger | No secret persistence; record whether change is ignored, do not claim remote equality | ALL | Marker advance C2 | V/P or V/F | P1 | Custodian counter discipline |
| C4 | P-CRED/P-FLAT | Returned v1/v2 | State with marker | plan -refresh-only then apply saved refresh plan | GET only, no mutation | Read must preserve exclusion across refreshed state/backup | ALL | No-marker D2 | V/P or V/F | P1 | Real refresh not authorized |
| C5 | P-CRED/P-FLAT | Missing, null and empty returned secret | Each fresh and marked state | Create/read/update response variants | Exact normal routes with one response-field variant | Distinguish provider error from correct omission; no suppressed artifacts | ALL | Nonempty canary response | V/P, V/F or I | P1 | Synthetic response fidelity |
| C6 | P-CRED | Ordinary client_secret | Fresh forbidden config | Guard rejection; isolated diagnostic only under P1 approval | Guard case zero requests; hazardous diagnostic may PATCH/read | Ordinary path must never enter admitted config | ALL | Assert persistent ordinary value in diagnostic | H; guard V/P | P0 guard; P1 diagnostic | No production exception granted |
| D1 | P-CRED/P-FLAT | Existing secret, configured marker | Existing synthetic client, no resource state | Exact credentials import followed by plan/read | GET path; import does not itself establish marker presence | Record actual marker timing and all intermediate secret copies | ALL | D2 no-marker control | V/P or V/F | P1 | Import cannot be admitted from configuration intent alone |
| D2 | P-CRED/P-FLAT | Existing returned secret, no marker | Empty resource state | Isolated import/read | GET, no intended mutation | Ordinary flatten branch may persist secret; require detection | ALL | Known unsafe state | H | P1 | Forbidden real-secret import |
| D3 | P-CRED/P-FLAT | Seeded ordinary v0 plus new write-only v1 | Valid synthetic legacy state | Transition config, plan/apply/refresh | Read, intended method/secret updates only | Marker branch does not explicitly clear old ordinary field; test actual retention without manual removal | ALL | Both versions detected | H if legacy hazard; V/F if proposed migration leaks | P1 | Remediation/adoption review |
| D4 | TF-STATE/TF-PLAN | Legacy/current/all versions | Retained state serials, backups and plans | Normal lifecycle then inspect copies | No extra API for file inspection | New exclusion never erases old copies; inventory/quarantine every retained version | ALL | Canary in old-only copy | H plus explicit blocked migration | P1 with P2 scanner | Real retention/remediation |
| D5 | P-CRED | Method and managed credentials | Isolated regular_web synthetic client | Explicit diagnostic credentials deletion only | Read/list credentials/reset method; basic/post reset to client_secret_post | Not revoke-only; logs/state captured; no routine destroy cleanup | ALL | Method-before/after journal | H for unsafe removal assumption | P1 | Separate operation approval before any such execution |
| E1 | P-DATA1/P-FLAT | Single-client secret | Synthetic client ID; name variant separate | Data-source read with true/false/omitted hide flag | GET id or list by name; conditional extra authentication reads | hide_client_secret default false; true clears that field only; inspect other copied values | ALL | False/omitted unsafe controls | V/P for isolated true path or H/V/F | P1 | Data sources remain production-forbidden |
| E2 | P-DATAN/P-FLAT | Multiple-client secrets | Two bounded synthetic clients | List data-source true/false/omitted hide flag | List route; bounded pagination | Separate list flatten; signing/encryption fields not identical to resource schema | ALL | Mixed old/new canaries | V/P or H/V/F | P1 | No resource-to-data-source inference |
| E3 | P-CONN | options.client_secret; nested signing/decryption/consumer secrets | Synthetic connection(s) only | ID/name read; hide true/false/omitted; skip_enabled_clients true/false | GET/list connection; enabled-client pagination when not skipped | Both flags default false; hide clears options[0].client_secret only, not arbitrary nested secrets | ALL | Nested-key and later-page canaries | V/P or H/V/F | P1 | Federation diagnostics do not approve non-auth0 production connections |
| F1 | P-CFG/SDK1 | Token, wrong trust and malformed local input | Fresh | Preflight failure / untrusted HTTPS apply | Input rejection zero requests; TLS failure zero admitted HTTP mutations | No canary diagnostic/state leak; preserve any partial artifacts | ALL | Trusted Q1; no-API journal | V/P or V/F; I if counts unknown | P0 Q0/Q2 | Other pre-wire error shapes P1 |
| F2 | P-CLIENT/P-CRED/REHTTP | Initial/v1/v2 | Fresh/marked state | Server commits then drops response or stalls | Retries can duplicate requests/effects; journal every mutation before response | Inspect failed/partial state and logs; reconcile unknown before replay | ALL | Commit-versus-no-commit fault pair | V/P or V/F; unknown I | P1 | Real effect reconciliation |
| F3 | P-CRED/SDK1 | Canary-bearing errors/malformed body | Method changed, secret update incomplete | Partial update, invalid JSON, truncated response | Known prior effect; stop/reconcile without new counter | No forbidden error-body/diagnostic persistence | ALL | Error canary positive corpus | V/P or V/F | P1 | Real failure acceptance |
| F4 | P-CFG/REHTTP/SDK3 | 500/502/503/504/524; 429 valid/missing/bad/past/long reset | Fresh isolated scenario per variant | Bounded fault then success or forced cancellation | Inner three retries vs unbounded outer 429; SDK3 separate when used | Full retry/effect ledger plus timeout artifacts | ALL | Long wait exceeds supervisor deadline | V/P or V/F; observer/cancel I | P1 | No blanket three-retry claim |
| F5 | P-CFG/SDK1 | 400/401/403/404 bodies | Existing client | Non-retry error variants | No status-driven inner retry expected; check route-specific 404 removal semantics | Safe diagnostics, explicit engine exit and state effect | ALL | Retryable F4 contrast | V/P or V/F | P1 | Token auth-style probe is a different path |
| F6 | P-CFG/GO-HTTP | Owned redirects, denied owned-peer egress | Synthetic endpoints only | Same-origin redirect and isolated unreachable target | Count every hop and credential-header handling; no real target | Any unintended endpoint/credential exposure blocks path | ALL | Redirect zero-budget rejection | V/P or V/F; unobservable I | P1 | Real domain/redirect behavior |
| F7 | BWRAP/REHTTP | Non-secret control process, stalled provider | Active observer/case | Lose ledger/capture; deadline/kill/reap | Stop admission and all descendants, reconcile only reserved reads | No valid omission result after evidence loss | ALL | Stubborn owned child termination | I as injected case; control passes only on fail-closed behavior | P0 Q4; P1 provider-sleep variant | No process-group-only acceptance |
| G1 | TF-STATE/TF-PLAN/TF-PROTO | All classes and versions | Each engine-generated state/plan | show -json, output -json, structured/raw inspection | Read-only local commands, no provider mutations | Every required surface scanned, including embedded source/backend/private data | ALL | Compressed/private-field positive controls | V/P or V/F | P0 base; P1 lifecycle | Full format/surface coverage |
| G2 | TF-BACKEND | Synthetic backend credential/control | HTTP backend model; prior state present | Persist fails after provider mutation | GET/LOCK/POST/UNLOCK model, failed POST, local errored.tfstate | Inspect backend config, prior state and spill | ALL | Success baseline and forced persistence failure | V/P or V/F | P2 | Actual S3/SSE-KMS/IAM/locking excluded |
| G3 | TF-BACKEND | Same as G2 | Spill path deliberately unwritable inside sandbox | Persist failure plus local recovery-write failure | Same known remote effect; no recovery state push | Inspect EmergencyDumpState stdout and failure diagnostics | ALL | G2 writable spill | V/P or V/F | P2 | Real incident/recovery custody |
| G4 | TF-STATE/TF-BACKEND | Any persisted canary | Fresh private cache/temp roots | All success/failure exits | No additional API for inventory | Unexpected files, local metadata, cache copies and crash files cannot escape inspection | ALL | Canary only in temp/cache fixture | V/P or V/F; missing inventory I | P0/P1/P2 own outputs | No old real cache access |
| G5 | G17X/Ops | Actual backend/provisioning/login/lifecycle secrets | Separately approved real environment | Actual backend and credential acceptance | Independently approved live budgets only | Complete exclusion plus real custody/recovery evidence | Separate L4 inventory | Sanitized real acceptance, not synthetic substitution | Blocked here | L4 | W3/custody/backend/Resend and live approval |
| H1 | Scanner | Every frozen encoded/structured canary class | Positive corpus and actual engine fixtures | Detector tests | Zero API for corpus | Known presence must be detected at safe field classes | ALL/control corpus | Deliberate unsafe persistence | Detection Pass, never operation approval | P0 Q3; P1/P2 extensions | Every newly covered format needs control |
| H2 | Scanner | Known absence | Negative corpus | Detector tests | Zero API | No false matches; parser still verifies completeness | ALL/control corpus | H1 | Detection Pass or failure | P0 Q3 | Does not prove arbitrary encodings |
| H3 | Scanner | v0/v1/v2 distinct | Old and new copies | Multi-version scan | Zero API | Detect old-only, new-only and simultaneous presence | ALL/control corpus | Latest-only detector must fail owner test | Detection Pass or failure | P0 Q3; P1 engine copies | Historical remediation |
| H4 | Scanner/supervisor | Missing/truncated/unknown/oversized/unreadable fixtures | Required-artifact manifest | Fault/control tests | Zero API | Fail closed, never zero-match success | ALL/control corpus | Healthy parse baseline | Injected I correctly recognized | P0 Q3/Q4 | Native artifact capture must also pass |

P-FLAT has no auth0_client client_secret assignment, but copies signing_keys as
generic computed sensitive maps. encryption_key is an optional string map and
not Computed; the inspected branch only sets an explicitly non-null empty map.
A nonempty synthetic response is not thereby guaranteed to enter state, while
old configured content is a separate hazard. B2 tests these distinctions.
Single/list/connection data sources do not share identical field sets. P-CONN
hiding does not recursively remove nested SAML signing_key.key,
decryption_key.key or oauth consumer_secret. These adversarial response cases
expose representable flatten risks without asserting that real Auth0 returns
private material in a field described as a certificate.

## 6. Bounded decomposition and backend fidelity

P0 enters only after separate implementation approval plus G-PLATFORM and
G-PACKAGE qualification; exits with Q0–Q4 and complete base scanner/capture
acceptance. P1 then reuses that infrastructure for lifecycle, imports/legacy,
alternate reads and transport failures; its exact operation fixtures/extra
files require a bounded follow-on approval. P2 can design the backend model in
parallel with P1 after the shared capture schema is fixed, and executes only
after P0, full scanner coverage and its own protocol/fault approval. P1/P2 exit
only with their complete rows, excluded hazards and no unresolved Invalid result.
L4 remains independent and requires the full L3 disposition plus actual business,
resource/custody/backend/credential permissions. This ownership decomposition
does not recalculate inherited work-count estimates or authorize four slices.

P2 selects Terraform's built-in **HTTP backend** against a second owned HTTPS
listener inside the same namespace as a synthetic failure model. TF-BACKEND
supports GET state (200/204/404), POST update and configured LOCK/UNLOCK; lock
conflict 409/423 and failed state persistence are explicit cases. Set retry_max=0
in the model rather than borrowing its default two retries/minimum-one/maximum-
30-second waits. No skip_cert_verification. After an admitted synthetic provider
mutation, a failing backend POST drives backend_apply's recovery path to
`errored.tfstate`; making that exact sandbox spill destination unwritable drives
EmergencyDumpState to terminal output. Test observed engine behavior, not a
hand-made file labelled as spill. An error exit is expected in these faults but
omission and capture must still be evaluated. State push/recovery replay is not
part of this diagnostic operation authority.

This model covers engine persistence failure/local fallback and inspectable
backend metadata. It does not simulate AWS SigV4/STS credentials, S3 semantics,
SSE-KMS, native use_lockfile, IAM, consistency, remote retention or disaster
recovery. **S3 + SSE-KMS + native use_lockfile remains only the leading candidate.**
Vendor/account/region/bucket/key/KMS/retention/custody are unresolved. Require
one object/one owner, dev/staging/prod identities and state isolation; workspace
names are not access control, and cross-environment terraform_remote_state is
forbidden. Adoption/import, drift repair, break-glass, force-unlock and restore
have separate approvals and evidence. Local success cannot close those gates.

## 7. Exact first executable candidate — not implemented

Name: **Linux Release-Binary HTTPS and Fresh Basic Write-Only Proof** (P0).
Primary evidence is L3 for Q1/Q2 only; Q0/Q3/Q4 are qualification/detector/owner
controls. Scope is a new synthetic application and basic credentials resource,
with an official engine-generated initial plan and current state. It does not
prove complete omission, version-2 rotation, refresh/import/legacy cleanup,
alternate data sources, retry/partial-effect behavior, remote backend or L4.

The future root is **infrastructure/auth0_synthetic_proof**, outside G17Y's
`infrastructure/auth0` tree. G17Y's actual _SOURCE/_inventory/_sources enforce
that complete old tree and five infrastructure files. Do not add proof files
inside it or extend its allowlist/hashes/CLI/private guards. Its six-flag verifier
and mock-only command contract still forbid standalone plan/apply/import/state.
The independent purpose-specific executor below owns only its synthetic roots;
it never calls or monkeypatches G17Y to gain permissions.

The exact future implementation allowlist is eleven new files, existing-file
modifications zero. Paths below are relative to that independent root.

| Future file | Sole responsibility |
| --- | --- |
| run_proof.py | Public fixed CLI, baseline/file/bundle guards, outer deadlines, safe summary and custody; no arbitrary command API |
| worker.py | Fixed internal namespace worker launched by parent using inherited private pipe; no standalone public CLI or user-selected operation |
| contract.py | Closed typed manifest/summary, Q0–Q4 and command/route/budget constants, strict unknown-key/type rejection |
| isolation.py | Exact bubblewrap policy, bundle mounts, owned process/thread/IPC ledger, probes, kill/reap qualification; no host-policy repair |
| synthetic_api.py | Task CA/TLS listener, fixed client API state machine, durable request/effect journal and service timers |
| artifact_scan.py | Bounded ALL inventory, pinned ZIP/protobuf/MessagePack/state/text decoding, original-byte inspection and safe findings |
| tests/test_contract.py | CLI/manifest/path/source/bundle/environment/route/budget/TLS/observer/termination ownership tests with fixed synthetic seams |
| tests/test_artifact_scan.py | All frozen format/encoding positives/negatives, old/new values, malformed/missing/limit controls |
| cases/fresh_basic/main.tf | Exact two-resource local-backend fixture, fixed constraints/flags, ephemeral+sensitive token/secret inputs, no data sources or root outputs |
| cases/fresh_basic/.terraform.lock.hcl | Independently reviewed same-pin linux_amd64 lock identity, no upgrade or G17Y lock modification |
| README.md | Future exact commands, actual platform/package/native results, safe evidence manifest, omissions and residual acceptance record |

No other runtime/helper/config/CI/dependency/Environment path belongs to P0.
Eventual Git delivery, including normal handoff/history status correction, follows
the separately approved slice and AGENTS automatic delivery envelope; this future
path list grants no present implementation, commit or push authority.
No G17U profile, G17W renderer/body, Runtime 1–4, product API/dependency or G17Y
owner changes. A required new dependency or additional production file is a
scope stop, not an incidental harness choice.

The sole public invocation, from repository root, is:

```text
<qualified-python> -I infrastructure/auth0_synthetic_proof/run_proof.py --suite fresh-basic --bundle-root <qualified-absolute-readonly-root> --evidence-root <new-absolute-owned-root>
```

Flags are exactly --suite, --bundle-root and --evidence-root, required once,
with suite exactly fresh-basic. No URL, command, cwd, environment, executable,
case-selection, retry/timeout override, resume, live mode or skip flag. The
interpreter and helper imports are resolved against authenticated bundle/fixed
source identities, not cwd/PYTHONPATH search. Tests use the same qualified
interpreter, from repository root, with exactly:

```text
<qualified-python> -I -m unittest discover -s infrastructure/auth0_synthetic_proof/tests -p test_*.py
```

G-PACKAGE is a separate future acquisition/qualification gate: authenticate
official Terraform/provider packages and signer chain, exact source tags, ZIP
and executable hashes and the selected lock; qualify Python 3.13 (exact patch
recorded then), cryptography within the unchanged >=50.0.1,<51 contract and
bubblewrap 0.11.0. No dependency mutation or package network access by P0. The
bundle manifest must identify exact Python/library/bwrap hashes and provenance;
none is invented as already verified. Historical G17Y linux_amd64 engine SHA-256
`c39d41adb17963bac5dd610ad47815dd81e945371a7cabc344a45d63b1b093bd`
and provider SHA-256
`e90d4c9f3f41da8c1645f18e62164bcb992cdcdfc7c84624c02b293279414559`
are recorded comparison evidence only; newly qualified bytes must agree, or
stop for identity review. Old private packages/evidence are not automatically
reused or read. Actual build information and process-scoped trust remain
G-PLATFORM native gates even when hashes match historical packages.

The qualified read-only bundle has a strict JSON manifest with exactly
schema="gmi_auth0_synthetic_bundle_v1", platform="linux_amd64",
terraform_version="1.15.9", provider_address, provider_version="1.56.0",
source_commits (the two exact commits above), and files (closed role enum:
python, python-runtime, cryptography, bubblewrap, terraform, provider, mirror,
trust-provenance). Each file record has relative path, kind=file/directory,
SHA-256 for every regular file and approved provenance reference. Directory
inventories must enumerate every file; no external symlink, mutable executable,
setuid binary or unlisted code/library. provider_address is the exact registry
address, not a caller-selected value. Manifest identity is reviewed separately;
a self-asserted JSON hash cannot authenticate a binary. The new evidence root
must not exist, must be outside repository and bundle, and must resolve without
ancestor symlinks into its explicitly approved parent. No old evidence input.

The internal run manifest is a closed object: schema="gmi_auth0_synthetic_run_v1",
suite="fresh-basic", source_commit, source_file_hashes, bundle_manifest_hash,
case_ids=[Q0,Q1,Q2,Q3,Q4], isolation_check_results, endpoint (literal IP, allocated
port, socket-owner proof, certificate fingerprint), artifact_expectations and
budgets. Private endpoint/path records never become public project config.
Canary values are not serializable fields; private source/control corpus is a
separate explicitly retained artifact. Unknown keys, bool-as-int, duplicate JSON
keys, nonfinite numbers, malformed hashes or arbitrary paths are rejected.

Summary schema="gmi_auth0_synthetic_summary_v1" has suite, source_commit,
versions, safe_platform, cases, totals, artifact_metadata and residual_gates.
Each case has id, validity (valid/invalid), omission (pass/fail/forbidden/blocked),
control_result (pass/fail/not_applicable), expected_exit, actual_exit,
request_counts (attempted nullable, received, admitted, completed, effects,
reconciliations, retries, tls_connections, tls_failures, redirects), uncertainty,
artifact_completeness and safe_findings. Counts are nonnegative integers; null
attempted requires uncertainty and cannot satisfy its budget gate. Artifact
metadata contains logical relative class, expected/actual existence, bytes,
SHA-256, format and check result, never private absolute paths or values. Public
exit: 0 only for all P0 acceptance gates passed, 1 for Valid omission/semantic
failure, 2 for Invalid guard/platform/observation/format/capture/termination.
Q2/Q4 expected child failures must be classified correctly, not hidden as zero.
For predeclared fault controls, the outer control can pass only after proving the
expected child failure and complete capture/termination; the child outcome stays
invalid/blocked where applicable. Unexpected outer Invalid results always exit 2.

The fixed HCL root selects required_version="= 1.15.9" and provider version
"= 1.56.0", implicit local backend with no backend block, domain from the internal owned endpoint,
debug=false, cli_login=false, dynamic_credentials=false. api_token is an
ephemeral+sensitive string variable, mutually exclusive with provider client
credentials. The login secret variable is also ephemeral+sensitive. The only
resources are auth0_client.synthetic and auth0_client_credentials.synthetic.
Client fields are name="gmi-synthetic-client", app_type="regular_web",
is_first_party=true, oidc_conformant=true, grant_types=["authorization_code"],
jwt_configuration.alg="RS256". Credentials use that client's ID,
authentication_method="client_secret_basic", client_secret_wo from the ephemeral
input and client_secret_wo_version=1. No normal client_secret, secret generation
resource, data source, provisioner, external module, remote backend, root output,
Action or renderer call. This deliberately narrow fixture is not real W4
configuration and does not authorize its defaults in a tenant.

Each Q1/Q2 case receives a fresh isolated copy of this exact fixture at
/evidence/<case>/work and its own TF_DATA_DIR/HOME/TMPDIR. The parent writes only
non-secret mirror/CLI configuration; provider installation has one filesystem
mirror and no direct method, plugin cache or dev override. Runtime paths/hashes
are guarded before any executable, including version/fmt. No shell execution.
The allowlisted Terraform argv, all with that fixed cwd, is exactly:

```text
version -json
fmt -check -no-color main.tf
init -backend=false -input=false -lockfile=readonly -no-color
validate -no-color
providers schema -json
plan -input=false -no-color -parallelism=1 -refresh=false -detailed-exitcode -out=initial.tfplan
show -json initial.tfplan
apply -input=false -no-color -parallelism=1 initial.tfplan
show -json terraform.tfstate
output -json
```

No -auto-approve is needed for saved-plan apply. Q1 plan must exit 2 with exactly
two intended creates; ordinary successful commands exit 0. Q2 stops after failed
apply and captures any actual partial state; show-state/output run only if a
valid state exists, with that conditional expectation recorded before execution.
No destroy/import/state/refresh command, refresh-only plan or second apply in P0.
P1/P2 need explicit separate operation lists. A failed apply is not retried.
Each Q1/Q2 executes at most ten engine commands; no automatic command retry.

Child environment is rebuilt from zero: fixed PATH into the bundle, private
HOME/TMPDIR, LANG=C.UTF-8, TF_IN_AUTOMATION=1, TF_INPUT=0,
CHECKPOINT_DISABLE=1, fixed TF_CLI_CONFIG_FILE/TF_DATA_DIR, task SSL_CERT_FILE
and SSL_CERT_DIR, and exactly TF_VAR_domain, TF_VAR_provisioning_token,
TF_VAR_login_secret. No inherited TF_VAR/TF_CLI_ARGS, AUTH0_, cloud credentials,
TF_REATTACH_PROVIDERS, debug/TF_LOG, proxy, CLI login or dynamic credentials.
Incoming forbidden names are rejected without reading/logging their values.
Canary environment values are available only to the authorized worker/engine
family, not public logs. Engine plugin handshake/ephemeral environment details
are native qualification, not an assertion that environment values are invisible
to authorized process inspection.

The serial synthetic API fixture accepts only Bearer token equality to the
case's synthetic token. No token endpoint is admitted in P0. Use HTTP/1.1,
Content-Type application/json, bounded Content-Length and no redirects; unknown
route/query/body/header authority is journalled, rejected and fails the case.

| Route / method | Exact scenario/body/status | Source path / expected effect |
| --- | --- | --- |
| POST /api/v2/clients | Request contains exactly the fixed client fields above (jwt_configuration object) plus token_endpoint_auth_method="client_secret_post" inserted by P-CLIENT expandClient for new regular_web clients; 201 JSON returns those fields, client_id="gmi-synthetic-client", token_endpoint_auth_method="client_secret_post" and initial generated-secret canary | P-CLIENT create; allocate one synthetic client, then resource read |
| GET /api/v2/clients/gmi-synthetic-client | 200 current canonical client JSON for no query; for exactly fields=client_id and include_fields=true, return only client_id as SDK1 IncludeFields requests. Query ordering may differ; decoded key/value set must match exactly. No mutation | Client read, credential pre-read and final flatten; full response includes current synthetic secret |
| PATCH /api/v2/clients/gmi-synthetic-client | One request body exactly token_endpoint_auth_method="client_secret_basic", then one body exactly client_secret=<v1>; each 200 current canonical client JSON | P-CRED method update then write-only secret update; one effect each |
| Supervisor reconciliation GET at the same client route | At most two reserved reads, after normal completion or quiesced failure; private journal remains authoritative for effects | Count separately; never a hidden replay |
| Q2 same endpoint with a CA not trusted by the provider | TLS handshake fails before any admitted HTTP request; no response bypass or verification skip | Validate release-binary trust rejection and capture/termination; zero API effects |

P-CLIENT and P-CRED source suggest six normal API requests: POST+GET for client,
then GET(selected fields)+PATCH(method)+PATCH(secret)+GET for credentials, with
three semantic mutations. This is a source-derived expectation, not an executed
exact count. Native qualification must reconcile actual SDK serialization,
queries and all reads. A different shape/count stops for a bounded contract
review; no wildcard response server or on-the-fly allowlist expansion. Empty
signing_keys and absent encryption_key are Q1's explicit response values; B2
covers their risky alternatives separately. Q2 uses the same two-create saved
plan in an independent root; it cannot mutate Q1's synthetic service state.

Q0 runs input/source/bundle rejection tests and native isolation/IPC/owned-probe
qualification before API tests. Q1 is trusted HTTPS fresh create/basic v1 and
full artifact scan. Q2 is untrusted-CA failure with zero admitted mutations.
Q3 runs H1–H4 frozen detector controls, including actual Q1 plan/state inspection;
its synthetic corpus is clearly labelled separately from engine outputs. Q4
uses only a fixed owned worker/descendant that ignores TERM and an injected
observer/capture failure: assert deadline, namespace kill/reap, thread join and
Invalid reporting. No caller-selected child command is accepted. The later F7
provider-in-retry-sleep variant is not covered by this owned-worker control.

Mandatory P0 owners test strict keys/types/flag duplication, paths/symlinks,
source inventory and hashes, forbidden environment, command/route rejection,
TLS trust/rejection, body/request/effect limits, expected versus missing artifacts,
plan/state decoder controls, observer loss, deadline and complete termination.
Native Linux gates verify unmodified executable pair/schema, write-only and
ephemeral compatibility, exact requests/effects, plugin IPC, TLS, ALL artifacts
and private custody. Static stubs cannot pass a native gate. Current G17Y five
inputs/verifier/unit/CLI, G17U/G17W and product/config/dependency trees must remain
blob/mode-identical to the approved future baseline. Existing Windows G17Y
acceptance stays historical; it is not re-labelled a Linux test.

P0 success admits only its bounded evidence conclusion. P1 lifecycle/legacy/read
and failure rows, P2 backend/spill and full surface acceptance, real-credential
omission, W3, the separate Resend exception, real backend/custody, W4–W9 and BFF
remain blocking. No tenant/domain/credential is needed to approve this synthetic
candidate. An unavailable Linux gate requires a new supported-environment
decision; it never authorizes modifying the current Windows machine.

## 8. Preserved product, security and unresolved real ownership

The selected product remains **Bounded Hosted Research Workspace v1.0**, under
**Model H — Privately Hosted Individual-Account v1.0**. Current shipped behavior
is filesystem-backed local FastAPI + React + CLI, optional loopback unpacked
Chrome/Edge WebExtension and browser-local Manual Intake draft, exactly **30 API
operations / 30 health capabilities**. AuthDB-1/2/3, SessionSvc, OIDC Runtime 1–4,
G17U/G17W/G17Y remain implemented/accepted only within their existing bounds,
uncomposed/not user-facing where applicable.

Database inventory remains g16b0001 -> g16v0011, eleven linear revisions, six
business tables, 69 columns, 31 indexes, 25 RLS policies, thirteen production
functions, 27 auth-function-owner ACL groups, eleven auth-runtime EXECUTE
signatures, eight capability roles, five login classes and four Engine/Session
families. Authentication root remains 28 ordered exports and five complete
equality owners. No new API/config/dependency/migration/source/runtime composition.

Preserve P1/A1/C1/T1/I1/S1/L1/M5/D2. Identity is issuer+subject; email never
performs automatic linking/merging. Preserve idna>=3.19,<3.20,
gmi_verified_email_v1, IDNA data 17.0.0 and the existing normalization sequence.
sign_up cannot silently become sign_in; sign_in cannot create an account.
Same-K2 nonce, provider/model work outside DB transactions, exact transaction/
replay/credential-publication and C1 four-key/type/namespace/failure semantics
remain. One authorization code permits at most one token POST, with no second
secret retry/fallback, UserInfo, refresh or custom/default ordinary-login API
audience. pwd is not evidence of fresh password entry or MFA. The 300-second
ID-token TTL remains a candidate. Local logout is mandatory; optional provider
logout/back-channel work remains separately gated. Ordinary login, provisioning
and lifecycle Management audiences, credentials and owners remain separate.

The **whole Auth0 email-provider object under an external owner for Resend**
remains an independently approved-exception proposal, not an approved exception.
No Terraform object with an ignored secret field, SMTP substitution, custom-email
Action, second provider, automatic provider upgrade or encrypted retention can
replace current complete exclusion. No Resend/account/domain/DNS/template is
configured here. Actual secret-manager choice, separate login/provisioning/
lifecycle M2M credentials, backend custody, S1 rotation and real readback/live
acceptance remain unresolved; no private values are requested by this contract.

## 9. Remaining-work register, dependencies and gates

This register retains distinct owners without copying all historical prose.
M means Minimum, P means Preferred extension, X means Post-v1.0/separately gated.
Every current-state entry describes remaining work, not permission to execute.
G17T/G17V/G17X refer to the linked authorities in Section 1; G16A, G16H and
G16J are linked below. Authority governs finer details if a compact cell omits
a field; no omission here relaxes that authority.

| Work owner / retained responsibility | Current state | Hard dependency | M / P / X | Next decision | Required acceptance evidence | Parallel eligibility | Blocking gate | Governing authority |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Proof operator/security: mechanism/platform, packages, full canary/artifact matrix, lifecycle/legacy/read/failure and backend/spill; separate real-credential proof | Contract frozen only; P0–P2/L4 unexecuted | Separate approval; G-PLATFORM/G-PACKAGE; P1/P2 use P0 | M complete admitted-path exclusion | Approve only P0 and its qualified Linux execution/retention scope after independent review | Q0–Q4 then every L3 disposition, exact originals, no unresolved Invalid gate; injected controls classified separately; L4 independent | P1/P2 design may overlap; execute after shared prerequisites | Secret-bearing W4 | Sections 2–7; G17X Section 5 |
| Business/provider/security/legal: three tenants/account/team/billing owner, residency/region, mainland-China/HK/global-English reachability, plan/entitlements/cost, permanent issuer/domain/origin/callback/namespace, IDs/settings/TTL/SSO/password/attack/OTP/reset, unowned adoption/exit | W3 values unselected; no real objects | Human business/security/legal ownership | M | Decide actual owners, geography/commercial fit and exact settings; IDs only after approved creation/readback | Approved non-secret decisions, actual entitlements/reachability, source-to-setting and identity readback | W3 research/decisions can parallel synthetic proof | W3 before W4; W8 before BFF freeze | G15; G17T T1/I1; G17V W3/W8; G17X |
| IaC/email/custody operators: Resend full-object exception; account/DNS/SPF/DKIM/DMARC/From/Reply-To/templates; bounce/complaint/suppression/quota/outage; remote state/locking/least-privilege CI; distinct credentials; S1 quiesce/drain/propagation/canary/rollback; normalizer/key/mutation-epoch cross-worker consistency and rotation/retention/emergency removal | Exception proposed, custody/backend not selected; W4–W5 unstarted | W3, approved exception, complete omission and real credentials/backend approval | M; additional maturity P | Approve exception separately and exact service/custodian/backend identities | Sanitized version/source/full-byte/hash/deployed binding/drift readback; DNS/delivery/rotation/outage and backend access/recovery | Design can parallel proof and hosting; actual operations require all gates | W4 real configuration -> W5 -> W6/W7 | G17X Sections 3–6; G17T S1/M5/D2 |
| BFF/session transport: disabled or auth0, no-I/O disabled startup, lifespan/cache close/four Session families, initiation/callback/transaction Cookie, Runtime3->4 and session publication/terminal clearing, bounded redirects/headers/errors, CSRF/same-origin/logout/rotation/inventory/revocation, abuse/quota/liveness/readiness/Auth0-outage, exact API/capability arithmetic | Separate freeze/runtime unapproved; 39/39 not frozen | W5, approved W6, W7 6a and W8 zero-user readiness before freeze | M; provider logout P | Freeze exact composition/transport/routes after predecessors | Startup/no-I/O, transaction/session Cookie/CSRF, hostile origin/replay/expiry/outage and exact route/capability tests | Contract preparation only before prerequisites; no composition execution | W9/BFF then 6b | G17T; G17V W6–W9; G16H |
| React account/session UX: signup/signin/verification/recovery/bootstrap/expiry/outage; CSRF recovery/no token persistence; logout/SSO/session controls; registration paused/no oracle; export/delete/grace comprehension; accessibility/focus/200%/Chrome/Edge/native download | Unimplemented user-facing authentication | Accepted BFF/session contract/runtime; lifecycle/export contracts | M; beyond-minimum UX P | Exact account/recovery/session flow contract | Browser/Cookie/CSRF/expiry/outage, no persistence/oracle, focus/accessibility/real 200% and native download | Flow design can parallel; 6b after its BFF exists | Post-BFF 6b and Pre-Gate2 | G17T/G17V W9; G16H |
| AuthDB-4/operator/lifecycle: authentic events/dedupe/replay/out-of-order; separate M2M; operator enrollment/MFA/fresh step-up/recovery, no public operator registration/impersonation/routine private-report browsing; registration breaker; 30-day deletion grace/restricted cancellation/revoke/finalize; tombstone/reregistration/cross-domain idempotent executor; partial failures/audit minimization-retention-purge/usage-quota-cost | Remaining independently bounded work | Existing account/session foundations; operator/lifecycle and data deletion contracts | M | Freeze first exact lifecycle/operator slice and separate principal | Event authenticity/replay, least privilege/step-up, breaker, grace/cancel/revoke/finalization/tombstone, partial failure and audit/quota acceptance | Design and bounded DB work need not await BFF completion | Account/lifecycle convergence before Gate2 | G16H; G16J AuthDB-4; G17T |
| Report History / Project Records PostgreSQL: owner repositories/UoW/RLS; canonical Markdown/JSON BYTEA exact bytes/hash/count/media/schema; per-user latest five; metadata-v1 read/v2 and lineage-v2 writes; immutable same-scope lineage/independent deletion; atomic publication/retention; metadata-only or bounded opt-in decision continuity; no raw uploads/reviews/provider payload | Still filesystem-backed; PG report/project composition unimplemented | G16A canonical persistence and account ownership foundation | M | Freeze first exact owner-bound report/project persistence slice | Cross-user read/write/download/delete/regenerate/export isolation; byte/hash/lineage/retention atomicity | Can parallel authentication/lifecycle design under stable ports | Owned data convergence before Gate2 | G16A; G12.1–G12.5; G15 |
| Filesystem migration/export/deletion: explicit owner mapping; inventory->plan->stage->verify->activate->cutover; backup/copy-first/stable IDs/bytes/hash/lineage; idempotency/quarantine/no invented values/no v1 rewrite; legacy read-only/no indefinite dual-write/rollback; source preserved on first migration; draft remains local; owner-safe export/status/expiry; AuthDB/report/project/artifact/Auth0 deletion convergence | Unimplemented; no current filesystem changed | Accepted PG owners/artifacts plus lifecycle and explicit mapping | M | Freeze migration and owner-safe export/delete contracts | From-zero/staging/cutover/rollback/parity/quarantine; export ownership/expiry; cross-domain retry-safe deletion; backup disclosure never secure erase | Design parallel with PG/lifecycle; execution after their acceptance | Owned data/lifecycle and Gate3 recovery | G16A; G16H; G15 |
| Source owners: OpenCritic -> IsThereAnyDeal -> Gamalytic, each method/identity-platform-edition/legal-commercial/attribution/cache-retention-export-deletion/cost-rate-quota-exit/bounded fields/partial-unavailable/offline/live/family-evidence gates | Conditional selected targets, unimplemented | Separate legal/commercial/method and runtime approval per source | M >=1 fully accepted new dimension; P all 3; zero needs rebaseline | Resolve OpenCritic first method/legal/entitlement scope | No default full articles/reviews; country-scoped ITAD price/history is not sales; attributed Gamalytic estimates; no silent fallback; independent offline/live evidence | Method/legal/design can parallel accounts/data; runtime bounded independently | Accepted source convergence before Gate2 | G15; G17T full roadmap |
| Hosted operations/recovery: vendor/runtime/region/budget/managed PG/TLS/pools/roles/migration owner; secret manager/domain/reverse proxy/Host-CORS/egress; logs/metrics/traces/alerts/redaction/quota/abuse/cost; encrypted backup/PITR/portable export/isolated restore/artifact parity; RPO/RTO/retention/drills/incident/exit; worker/queue only separately selected; hosted extension go/no-go/support matrix | No hosted deployment/recovery acceptance | Exact operating/business/data/security choices; approved services | M core; P accepted hosted extension/extra maturity; no default queue | Select hosting/custody/recovery contract and budget | Managed PG least privilege/TLS, backup/PITR/isolated restore/parity, RPO/RTO drills/incident/exit and observability | Design can parallel authentication/source/data | Hosted security/recovery before Gate2; Gate3 | G15; G16A; G17T |
| Compatibility/governance: G12.1–G12.5 Closed; Custom Preview-before-Run/Structured Review/decision continuity; seven families/explicit selection/no truth winner; API/schema/artifact/native Windows download; Gate1 limits; Vite advisory; closed jsdom maintenance; two test owners/local waits/CSS/backend warnings and unproved performance attribution; proportional/Setup/canonical verifier ownership | Existing shipped boundaries and historical dispositions preserved | Every future slice's explicit scope and actual authority | M compatibility/governance; store/large-scope expansions X | Review precise preservation gates per approved change | Required static/security/runtime/browser evidence as applicable, no warning suppression or historical pass inflation | Continuous alongside each track | Gates 1–6 retain their own authority | AGENTS; G17T/G17X; maintenance records |

Persistence authority is
[G16A](phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md);
account/lifecycle authority is
[G16H](phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md);
AuthDB-4 boundaries remain in
[G16J](phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md).
The [jsdom maintenance record](maintenance_jsdom_test_dependency_chain_upgrade.md)
is closed, not a remaining upgrade. Its CustomAnalysis and ManualIntakeCandidateFind
test owners retain the bounded local wait changes. CSS diagnostics, backend
warnings and unestablished performance attribution remain historical limitations.
The Vite size advisory retains its unsuppressed disposition and is not called a
CVE. [Bounded execution maintenance](maintenance_codex_bounded_execution_and_failure_classification.md)
retains proportional rules, tracked Setup ownership and canonical verifier
boundaries; this docs slice changes none of them.

The required ordering is:

```text
Proof contract / separately approved proof + W3 decisions + approved Resend exception
-> approved W4 real configuration
-> W5 sanitized version/source/hash/binding/drift readback
-> W6 approved non-production harness
-> W7 development/pre-BFF provider-only staging 6a
-> W8 permanent production issuer/domain/plan/region zero-user readiness
-> separate BFF freeze
-> BFF runtime/session transport
-> React account/session UX
-> post-BFF browser 6b
```

W8 is a prerequisite to BFF freeze, not merely the first production user. W6
design preparation may happen earlier; W7 execution cannot skip real predecessors.
6b is not a circular prerequisite for implementing that same BFF. W1/G17W,
W2/G17X and the bounded G17Y scaffold are not redone. No-custom-audience C1 live
failure requires separate rebaseline, not extra audience/UserInfo/refresh/retry.
AuthDB-4, PG report/project, source method/legal and hosting/custody/recovery
design can progress independently in parallel; do not make them all wait for
completed authentication.

Final convergence is account + owned data/migration/lifecycle + accepted source(s)
+ hosted security/recovery -> internal formative -> Gate2 -> Gate3 -> Gate4 ->
Gate5 -> Gate6. Minimum includes every required account/BFF/CSRF/operator/
lifecycle/PG/migration/export-delete/quota/audit/recovery/source/formative/gate
owner. Preferred adds three accepted sources, mature optional provider logout,
beyond-minimum operations maturity and separately accepted hosted extension.
Post-v1.0/separately gated: teams/shared workspaces/billing, social/enterprise/
linked identities, ordinary-user MFA unless separately selected, back-channel
logout, local-cloud sync/offline accounts, general crawling/arbitrary URLs,
bilingual UI/generated-report switching, browser-store distribution and
unselected object storage/large artifacts. Email automatic linking/merging
remains forbidden, not an implicitly permitted future feature.

UI/report prose remains English; identity/profile metadata supports en/zh-Hans;
Steam reviews support English and Simplified Chinese. Language is not nationality,
geography or market representation.

| Gate | Retained acceptance and state |
| --- | --- |
| Gate1 | G14.2 Closed, Overall Mixed/Narrow accepted with retained limitations; no clean Pass and no coverage of new Auth0/PG/hosted/source scope |
| Pre-Gate2 | Included architecture/threat model, account/browser authorization, PG/migration, source legal/offline/live, hosting/security/quota/audit, backup/recovery and internal formative converge |
| Gate2 | Mandatory, not approved/not started; >=3 non-developer participants, >=4 games total; account/verification/recovery, report/evidence/limitations, save/reopen/download/delete/regeneration/lineage, session/source outage and export/delete comprehension; developer/Codex/ChatGPT proxies do not count |
| Gate3 | Security/dependencies/licenses/vulnerabilities/Vite disposition; auth/Cookie/CSRF/RLS/cross-user/operator; Windows/Chrome/Edge/accessibility/native download; PG from-zero/migration/rollback/backup/PITR/restore/parity; export/delete/source legal-live-cost-quota/incident/recovery |
| Gate4 | Separate repository visibility decision |
| Gate5 | Exact main/tree, final scope/provider/data/migration/source/support matrix, API/schema, security/user/legal/live/restore evidence, artifact hashes, upgrade/migration/rollback/limitations and tag/Release proposal |
| Gate6 | Separate Release-qualified executable contract before exact tag/Release/assets/readback; none supplied here |

| Inherited checkpoint | Minimum | Preferred / inclusion |
| --- | --- | --- |
| Gross work | 34–61 | 41–72 |
| Critical depth | 14–24 | 16–27 |
| Parallelizable equivalents | 20–37 | 25–45 |
| Authentication component | 9–14 | 11–17 |
| AuthDB-4 component | 4–7 | Already included in database/data total |
| Complete database/data before hosted recovery | 11–18 | Includes AuthDB-4 |
| Database plus managed PG/backup/PITR/restore | 13–22 | Inclusive scope, not an additional subtotal |

These are inherited ranges, not current exact remaining counts or a calendar.
One docs material delivery does not decrement gross by one. Do not add back
G17U/W/Y, corrections or closed maintenance. Gross/critical/parallel/component
values cannot be summed, and AuthDB-4 cannot be counted again in its containing
total. P0/P1/P2/L4 describe unique responsibilities and overlap, not a measured
net count change. Without a deduplicated before/after owner estimate, retain
these ranges; uncertainty is not reason to inflate them.

## 10. This task's documentation acceptance and delivery contract

This task performed public primary-source reading, repository source/contract
inspection, native Git/GitHub object checks and PowerShell/.NET text/byte work.
Required documentation acceptance maps authority to source to requirement below.
It includes mechanism support, complete matrix/owner coverage, unsafe-control
versus admitted-path versus Invalid results, retry/observer/TLS/cancellation and
artifact semantics, G17Y exact root/CLI preservation, per-file readback/full
actual diff/privacy/scope, UTF-8/LF/EOF/links/headings/fences/tables, three original
byte prefixes, staged/worktree/blob/mode/ancestry and both delivery readbacks.
No metadata-only read is described as a complete source review. Large direct
scaffold dependencies were read in full; other authorities were read at relevant
sections. Truncated/unavailable source responses were not treated as complete
evidence; subsequent exact source locators provide the evidence actually used.

Material scope is exactly this new document and append-only AGENTS, G17X and
G17Y acceptance. Existing original bytes must be byte-identical prefixes,
including inherited line-ending bytes; only appended text/new document use
UTF-8 without BOM, LF and a final newline. No normalization of historic prefixes.
All other paths, including handoff/history, remain unchanged in M. After first
push/readback only PROJECT_HANDOFF and milestone_history may change in S.

| Governing requirement | Source / repository owner | Contract disposition / documentation check |
| --- | --- | --- |
| B/predecessor closure | Native/GitHub objects; supplied independent review; G17Y acceptance | Section 1 distinguishes actual/supplied/historical evidence; no rerun claim |
| Four evidence levels and complete exclusion | G17X Section 5; P-CFG/P-CRED/P-FLAT; TF secret docs | Sections 1/4/5; bounded quantifier and two independent result axes |
| Actual endpoint/TLS/isolation | P-CFG, SDK1/SDK3, GO-TRUST, BWRAP | Section 2 selected Linux official-binary mechanism; G-PLATFORM unexecuted |
| Effective retry and cancellation | P-CFG/REHTTP/OAUTH/SDK3/GO-HTTP | Section 3 finite project ceilings separate from unbounded 429 source; unknown observation fails gate |
| Full A–H operation coverage | Versioned CRUD/flatten/read/import/delete; TF formats/backend | Section 5 every row has start/input/operation/effect/omission/artifact/control/result/owner/residual |
| Real engine artifact inspection | TF-STATE/TF-PLAN/TF-PROTO/TF-CTY/TF-BACKEND | Section 4 original-byte/structured/encoded limits and positive controls; Section 6 HTTP spill fidelity |
| Independent exact first candidate | G17Y _SOURCE/_inventory/_sources and six-flag CLI; provider expansion/SDK request options | Section 7 eleven new files outside old tree, closed CLI/schema/routes/commands/environment/tests |
| Real-resource blockers | G17X/G17T/G17V and G16H | Sections 6/8/9 preserve W3, unapproved whole-object Resend exception, custody, S1 and L4 |
| Full roadmap and counts | G15/G16A/G16H/G16J/G17T; maintenance records | Sections 8/9 exact inventories, ordering, parallel tracks, gates and unchanged inherited ranges |
| Scope and Git delivery | User exact allowlist/delivery; AGENTS | Three byte prefixes, four material/two status paths, two linear commits/two main-only pushes; fixed v0.9 |

Setup/Python/Node/Go/pip/npm/Ruff/mypy/pytest/project CLI; Terraform/provider
execution, package acquisition/signature verification; synthetic API/server/TLS/
state/plan/canary execution; real Auth0/Resend/email/backend/DB/Docker/migration;
frontend/WebExtension/browser/native download; hosted recovery/source-live/Gate2
are all **OMITTED — NOT PASSED**. No private credential, .env, old external
evidence, repair backup or private session/security log was accessed. No OS
account/ACL/logon/firewall/proxy/DNS/trust/PATH change or 1385/policy/old-cleanup
diagnosis occurred. No runtime code, fixture, certificate or executable was
created. Public source fetches are not live provider-resource requests.

A redundant extra final-static batch and nonessential cleanup are omitted under
current proportional rules, not passed or newly waived. Necessary semantic,
security/integrity and Git checks remain mandatory. No failed check is bypassed
through another interpreter/wrapper. Read-only path lookup errors and unavailable
public URLs are non-evidence; they neither establish absence nor require runtime
experiments. There was no authority to execute documentation commands as tests.

Delivery is exactly B -> local-only
codex/auth0-synthetic-secret-state-proof-contract -> M
(title `docs: freeze synthetic Auth0 secret-state proof contract`, sole parent B,
exactly four material Markdown paths) -> direct fast-forward in main's primary
worktree -> first `git push --no-follow-tags origin refs/heads/main:refs/heads/main`
-> fresh native/direct/GitHub readback -> S
(title `docs: record synthetic Auth0 proof contract push status`, sole parent M,
only handoff/history) -> second identical main-only push/readback.

Immediately before first fast-forward/push, fresh remote main must be B; before
second push it must be M. Moved main, authority mismatch, related dirty/unrelated
changes, operation/worktree conflict, scope/security/permission/credential need,
failed mandatory checks or non-FF/rejected push stops. No baseline adoption,
rebase, cherry-pick, amend, force, remote feature branch, PR or merge commit.
After each push compare fresh native main/origin/main/FETCH_HEAD/direct remote
and GitHub commit/tree/sole parent plus material blob/mode identities; require
clean task/main worktrees and 0/0. S preserves all four material blobs/modes.
Aggregate exactly two linear commits, six unique Markdown paths, one new/five
existing. The local-only feature remains at M, primary/remote main at S.

The status correction records actual M identity/tree/title/parent/scope, actual
documentation checks and completed first push/readback, not its own SHA, second
push success, independent closure or future proof readiness beyond this bounded
contract. Final response carries actual S; no third self-recording commit.
Independent post-delivery closure/readiness review remains required. Stop after
the two pushes/readbacks; do not implement P0, create services, start W4/W6/BFF/
AuthDB-4/source runtime, reopen Windows repair or generate a successor prompt.

Fixed read-only v0.9: tag v0.9-provider-neutral-game-research, annotated object
3146118e5184a0ed50e0f26ab17e54443a47faa1, peeled target
6f0f503a7367d5b3b5ccaf8d12fa8e583872c005; Release ID 370723421, title
**v0.9 — Provider-Neutral Game Research**, draft=false, prerelease=false,
latest=true, zero custom assets. target_commitish=main does not identify the
annotated tag target. No tag/Release/asset/version/visibility/metadata mutation.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 11. Official evidence ledger — actual reads on 2026-09-06

Provider links at v1.56.0 refer to the independently resolved commit in Section 2;
Terraform v1.15.9 likewise. SDK1 v1.48.0 source tree resolves to
166846b5ac14a12faeef4d0c69e54dc034424b7e; SDK3 v3.3.0 to
639e90e8c2d47b1090e2967e63488cbae206c59e; rehttp v1.4.0 to
2883214e7913608fee7745190db127eacec015ae. These are source identities,
not executable hashes. Source-backed inference is labelled in Sections 2–7;
no source or upstream test reading is native acceptance.

| ID | Exact primary source owner and supported conclusion / limit |
| --- | --- |
| P-CFG | [provider.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/provider/provider.go), [config.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/config/config.go), [go.mod](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/go.mod), [release workflow](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/.github/workflows/release.yml): domain/auth conflicts, both SDK clients, custom retry composition, compiler minimum versus check-latest build. |
| P-CLIENT | [resource.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource.go), [expand.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/expand.go): selected schema, create/read (including 800 ms post-create sleep), new regular_web client uses client_secret_post before credentials update. |
| P-CRED | [credentials schema](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource_credentials_schema.go), [CRUD/import/reset](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource_credentials.go), [write-only tests](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/resource_credentials_test.go): version-triggered raw-config writes, marker/read risks, delete reset; upstream client_secret_post test is not project basic acceptance. |
| P-FLAT | [client/flatten.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/flatten.go): distinct resource/credentials/list flatten and map/marker behavior; no complete artifact proof. |
| P-DATA1 / P-DATAN | [single client](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/data_source.go), [multiple clients](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/client/data_source_clients.go): independent hide flags/defaults/list fields and read routes. |
| P-CONN | [connection resource](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/connection/resource.go), [data source](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/connection/data_source.go), [flatten](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/auth0/connection/flatten.go): hide/skip defaults, enabled-client pagination and nested-secret scope. |
| SDK1 | [management constructor](https://github.com/auth0/go-auth0/blob/v1.48.0/management/management.go), [options](https://github.com/auth0/go-auth0/blob/v1.48.0/management/management_option.go), [internal HTTP client](https://github.com/auth0/go-auth0/blob/v1.48.0/internal/client/client.go), [client API](https://github.com/auth0/go-auth0/blob/v1.48.0/management/client.go), [request options](https://github.com/auth0/go-auth0/blob/v1.48.0/management/management_request.go): HTTPS host:port/base, token/static client, API methods and fields/include_fields query. |
| SDK3 | [management/client constructor](https://github.com/auth0/go-auth0/blob/v3.3.0/management/client/management.go), [request options](https://github.com/auth0/go-auth0/blob/v3.3.0/management/option/request_option.go), [core options/token sources](https://github.com/auth0/go-auth0/blob/v3.3.0/management/core/request_option.go), [retrier](https://github.com/auth0/go-auth0/blob/v3.3.0/management/internal/retrier.go): separate client, base/token construction and own retry layer; not executed by reading. |
| REHTTP | [rehttp.go v1.4.0](https://github.com/PuerkitoBio/rehttp/blob/v1.4.0/rehttp.go), provider [client retry tests](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/config/client_retry_test.go), [rate-limit tests](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/config/rate_limit_logging_test.go): body replay/drain, retry/sleep/cancel mechanics; no blanket finite 429 count. |
| OAUTH | [oauth2 v0.36.0 client credentials](https://github.com/golang/oauth2/blob/v0.36.0/clientcredentials/clientcredentials.go), [token retrieval](https://github.com/golang/oauth2/blob/v0.36.0/internal/token.go): separate token transport, cached style and error-triggered Basic/parameters probe. |
| GO-TRUST / GO-HTTP | Go go1.25.8 [root_unix.go](https://github.com/golang/go/blob/go1.25.8/src/crypto/x509/root_unix.go), [root_windows.go](https://github.com/golang/go/blob/go1.25.8/src/crypto/x509/root_windows.go), [root.go](https://github.com/golang/go/blob/go1.25.8/src/crypto/x509/root.go), [HTTP client](https://github.com/golang/go/blob/go1.25.8/src/net/http/client.go): Linux CA environment versus Windows system path, cached roots, redirect/default timeout distinctions; released compiler identity remains a gate. |
| BWRAP | [bubblewrap v0.11.0 source](https://github.com/containers/bubblewrap/blob/v0.11.0/bubblewrap.c), [README](https://github.com/containers/bubblewrap/blob/v0.11.0/README.md): namespaces/flags/reaper/loopback and policy depending on complete invocation; not this host's qualification. |
| TF-PLAN | Terraform v1.15.9 planfile [reader](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/plans/planfile/reader.go), [writer](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/plans/planfile/writer.go), [config snapshot](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/plans/planfile/config_snapshot.go), [tfplan](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/plans/planfile/tfplan.go): ZIP entries, embedded source/states and version checks. |
| TF-PROTO / TF-CTY | [planfile.proto](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/plans/planproto/planfile.proto), [Terraform go.mod](https://github.com/hashicorp/terraform/blob/v1.15.9/go.mod), [go-cty v1.18.0 unknown.go](https://github.com/zclconf/go-cty/blob/v1.18.0/cty/msgpack/unknown.go): format 3, nested DynamicValue/MessagePack/private fields, type-0 unknown and type-0x0c refinements. |
| TF-STATE | [statefile/version4.go](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/states/statefile/version4.go), [filesystem state manager](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/states/statemgr/filesystem.go): JSON/base64-private/state/backup surfaces. |
| TF-BACKEND | [local/backend_apply.go](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/backend/local/backend_apply.go), [HTTP client](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/backend/remote-state/http/client.go), [HTTP backend](https://github.com/hashicorp/terraform/blob/v1.15.9/internal/backend/remote-state/http/backend.go): failed persistence, errored.tfstate/emergency stdout, HTTP protocol/retries; not actual S3 fidelity. |
| UPSTREAM-TEST | [acctest.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/acctest/acctest.go), [http_recorder.go](https://github.com/auth0/terraform-provider-auth0/blob/v1.56.0/internal/acctest/http_recorder.go): ConfigureContextFunc/client replacement, static fixture token, recording/redaction and skipped 429; these seams are not unmodified release-binary HTTPS evidence. |
| TF-DOC | [Sensitive data](https://developer.hashicorp.com/terraform/language/manage-sensitive-data), [write-only arguments](https://developer.hashicorp.com/terraform/language/manage-sensitive-data/write-only), [SDKv2 write-only](https://developer.hashicorp.com/terraform/plugin/sdkv2/resources/write-only-arguments): masking/ephemeral/write-only/context distinctions; mutable current docs supplement pinned source, not selected-version execution. |

The versioned sensitive-data web locator was unavailable in this tool; its
failure is not evidence about the feature. A guessed bubblewrap XML locator
returned 404; the inspected .c/README owners above supply the actual evidence.
Some connector responses require structured content and bounded follow-up reads;
empty display text or truncation is not file absence or a complete read. No
package download/signature check, test execution or private-service read is
hidden in this source ledger.

After independent post-delivery review, the minimal next decision packet is
whether to authorize P0 alone, including an already supported qualified Linux
executor, its separate package qualification and new synthetic evidence custody/
seven-day retention. W3 business values, the Resend exception and actual
backend/credential owners are separate later decisions, not required inputs for
this synthetic contract and not approved by it. No credentials/private logs or
successor implementation prompt are requested here.
