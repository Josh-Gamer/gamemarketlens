# Phase 6G-G17AA — Auth0 Write-Only Credential Lifecycle Proof

G17AA implements the explicitly approved Proof-P1 first credential-lifecycle
slice, C2–C4, under
[G17Z Sections 3–9](../../docs/phase_6g_g17z_auth0_write_only_credential_lifecycle_proof_contract_freeze.md).
G17Z is the delivered predecessor contract; Proof-P1 is the technical grouping.
This section records the current slice. The P0-BB and F1/F2 records below retain
their separate historical identities and results.

## G17AA bounded native acceptance result

The final repair-v5 candidate passed the complete public suite with exit 0 in
215.032 seconds, stdout 664,289 bytes and zero stderr. This is measured bounded
C2–C4 and compatibility acceptance, not independent post-delivery closure.
Final discovery passed 80 tests in 2.544 seconds; exact eight-file Ruff format,
lint and strict mypy passed. Fifty-five original regression semantics remain;
twenty-five added tests cover the lifecycle extension and its diagnosed repairs.

| Stage | Commands / matching exits | HTTP / effects, expected = actual | Input / live service | Ending marker / serial |
| --- | --- | --- | --- | --- |
| LC1 | 10 / 10 | 6 / 3 | V1 / V1 | 1 / 3 |
| LC2 | 5 / 5 | 2 / 0 | V1 / V1 | 1 / 4 |
| LC3 | 4 / 4 | 2 / 0 | D / V1 | 1 / 4 |
| LC4 | 5 / 5 | 2 / 0 | V1 / V1 | 1 / 4 |
| LC5 | 5 / 5 | 5 / 1 | V2 / V2 | 2 / 6 |
| LC6 | 5 / 5 | 2 / 0 | V2 / V2 | 2 / 6 |

All 34 exact commands/exits matched the contract. LC1 and LC5 plans exited 2;
the other plans and every saved apply exited 0. LC3 had no apply. LC2 accepted
only the separately user-approved nine-field null-to-empty metadata drift;
its two resource actions stayed no-op. LC4/LC6 used refreshed prior_state.
One engine-generated lineage persisted. LC5 retained the pre-update marker1
backup; LC6 retained that same historical backup. No state was rewritten by the
harness, and no snapshot was used as a later engine input. No METHOD update
occurred at LC5; saved no-op/refresh-only apply windows made zero HTTP requests.

Compatibility Q0/Q3 and all four Q4 outer controls passed. Q4 target exits remain
Invalid/2, with actual SIGKILL and complete owned reap. Q2 exercised real
certificate rejection, plan2/apply1 and four failed TLS connections; Q1 completed
ten commands, plan2/apply0, six HTTP and three effects. Q3 accepted all 55 controls
(44 existing plus 11 lifecycle), including expected Invalid children; declared
unsafe controls remain separate from normal omission evidence.

| Observed group | HTTP | TLS | TLS-fail | Effects | Additional | Reconcile | IPC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Compatibility | 6 | 5 | 4 | 3 | 0 | 0 | 21 |
| LC | 19 | 7 | 0 | 4 | 0 | 0 | 43 |
| Aggregate, without double-counting LC stages | 25 | 12 | 4 | 7 | 0 | 0 | 64 |

The external final ledger is verified_complete: exact observed/conservative
consumption agrees, every reservation is zero, counts_complete is true and
unknown_totals is empty. All lower command/stage/group limits and the unchanged
95/134/28/7/20/0/336 grant caps passed. Run/summary deliberately retain their
pre-settlement in-flight projection; only the external ledger records the
completed settlement after durable final-evidence verification.

All 35 immutable checkpoint manifests and predecessor/registry generations
passed, with complete four-producer journal delivery and no lost events.
Readback verified all 83 final-evidence hashes. Canonical metadata has 2,899
entries, 75,703,268 accounted bytes and eleven permitted absences; 363 entries
check declared-input identity. The only match is the declared unsafe Q3 tmp
control; there are zero normal-output matches across G/T/V1/D/V2. ZIP config,
current/previous state, backups, protobuf/MessagePack/private data, tmp/shm and
snapshots were scanned without secret-field filtering.

The retained evidence tree has 2,887 regular files, 780 descendant directories,
76,383,019 physical bytes and three exact readonly-mirror links. Owner,
0700/0600, single-link regular files and permitted link identity passed. All ten
owned suite namespaces and descendants were dead/reaped, with complete capture
and request-thread joins. No timeout or incomplete artifact gate was waived.
All thirteen executed source hashes matched on post-run readback; only this
non-executable README receives result prose afterward, with both identities
retained privately. The twelve remaining source/fixture bytes define the
accepted material implementation.

The first native attempt and repairs v1–v4 below remain five separate Invalid/2
runs with quarantined grants, retained originals and conservative unknown
consumption. Their observations are not added to the final grant or relabeled
as successful acceptance. The supplied repair-continuation authorization and
narrow LC2 amendment did not change per-suite caps or live-provider scope.
No actual Auth0, production credential, provider console, cloud backend,
package acquisition, installation, rebuild or upgrade was used.

## G17AA user-authorized repair continuation

After the first native failure, the user explicitly requested repair and
continued execution through completion, followed by a complete final report.
This later instruction authorizes the bounded repair and additional native
acceptance within G17AA; it does not expand C2–C4, the eleven material paths,
provider scope, isolation or the per-suite acceptance caps. Failed grants remain
quarantined and their original evidence is retained without reset.

The first repair corrects Q4 packet dispatch: all four declared fault labels
may start only the fixed stubborn helper. Fault identity remains attached to the
control; it is not confused with the helper command. A regression reproduced
six rejected legitimate combinations across both profiles, then passed after
repair while still rejecting wrong commands, fault labels and modes.
Complete discovery passed 76 tests in 2.245 seconds; exact eight-file format,
lint and strict mypy passed on these repair bytes.

Repair v1 ran once and exited 2 after 53.900 seconds, with no public stderr.
All compatibility Q0–Q4/Q2/Q1 gates passed, including four actual Q4 SIGKILL
controls and the expected Q2 certificate rejection. Q1 observed six HTTP/three
effects. LC0 sealed; LC1_version exited normally but its checkpoint rejected
the supervisor start count. The old formula counted root plus execs but omitted
clone/thread creation. Actual trace had ten terminal reaps and one exec,
matching eleven start events. All ten namespaces were terminated/reaped; no
known leak was recorded. Its ledger stays quarantined with full reservation;
observed totals are HTTP6/TLS5/TLS-fail4/effects3/additional0/reconcile0/IPC21.

Repair v2 reconciles starts against reaped root/children plus execs, requires
unique terminal process identities, exact reaped/end events and both capture
thread joins. Missing/duplicate event regressions and incomplete/duplicate reap
records reject. Complete discovery passed 77 tests in 1.380 seconds; eight-file
format/lint/strict mypy passed after correcting a test type annotation.

Repair v2 ran once and exited 2 after 94.587 seconds with zero public stderr.
Compatibility and LC1–LC3 completed; 21 checkpoints through LC4_plan sealed.
LC4_show_plan exited 0, but the parser incorrectly required planned_values
resources and raised array_required. G17Z Section 5 explicitly places the two
refresh-only resources/marker in refreshed prior_state. The pinned Terraform
JSON plan writer marshals planned_values from the empty change list; the actual
plan had an empty root_module, complete=true, errored=false and the exact
two-resource prior state. All ten namespaces were dead/reaped. Its quarantined
ledger preserves HTTP18/TLS9/TLS-fail4/effects6/additional0/reconcile0/IPC47
observations, full reservation and unknown totals; no normal leak was recorded.

Repair v3 validates refresh-only resources in prior_state, keeps the empty
change/root requirements and rejects incomplete/errored/drift/deferred/output
plans. Tests cover both markers, missing resources/prior state, incorrect marker
and malformed flags. An omitted helper import was caught and corrected by unit,
lint and mypy before native admission. Full discovery passed 78 tests in 1.411
seconds; exact eight-file format/lint/strict mypy passed.

Repair v3 ran once and exited 2 after 61.175 seconds, with zero public stderr.
Compatibility and LC1 passed; twelve checkpoints through LC2_plan sealed.
LC2_show_plan exited 0 with two no-op resource_changes, complete=true,
errored=false and no deferred/output changes, but the stricter drift guard
rejected a resource_drift entry. Its before/after delta is exactly nine
null-to-empty collection normalizations on auth0_client.synthetic:
allowed_clients, allowed_logout_urls, allowed_origins,
async_approval_notification_channels, client_aliases, client_metadata,
jwt_configuration.0.scopes, organization_discovery_methods and web_origins.
Seven become empty lists and two become empty maps. No credential, resource ID,
marker or remote method/value change appears in this delta.

The pinned [provider flattener](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/flatten.go)
sets these computed values on read; the
[Terraform JSON plan writer](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/command/jsonplan/plan.go)
reports refreshed-state differences separately from planned resource_changes.
G17Z Section 5 requires no unapproved drift. After reviewing the exact
nine-field proposal, the user explicitly approved only this LC2 normalization.
Repair v4 implements that narrow acceptance amendment: exactly one
auth0_client.synthetic drift record, all nine null-to-empty deltas and their
sensitivity-mask changes, unchanged remaining values/identity and two no-op
planned resource actions. Other stages, resources, fields, nonempty values,
unknown/import/replacement metadata and extra changes still reject. Raw plan
bytes remain intact and scanned; no state or provider response is rewritten.
The eleven material paths, HCL/lock, HTTP/effects, source pins and black-box
observation boundary are unchanged.

The fixed repair-v4 grant is credential-lifecycle-c2-c4-repair-native-v4 in
gmi-auth0-credential-lifecycle-c2-c4-repair-v4 under the pwd-resolved account home.
It retains the unchanged single-suite caps and cannot readmit after failure.
Synthetic tests cover accepted exact normalization, unchanged input bytes,
all other stage/resource/field/type/sensitivity changes, and a real planned
update remaining forbidden. Full discovery passed 79 tests; eight-file
format/lint/strict mypy passed after a test-only type annotation correction.
Repair v4 ran once and exited 2 after 159.599 seconds with zero public stderr.
Compatibility and LC1–LC3 completed; 22 checkpoints through LC4_show_plan
sealed. LC4_apply exited 0, but copying/scanning its frozen supervisor journal
raised decode_limit. The 881,995-byte journal has 1,341 records and 37,732
structural nodes; repeated encoding inspection of identical keys/values
exhausted the 100,000-node decoder counter. A read-only reproduction on the
retained original identified this exact artifact. No artifact was edited.
All ten namespaces were dead/reaped. Its ledger remains quarantined with
HTTP18/TLS9/TLS-fail4/effects6/additional0/reconcile0/IPC49 observations, full
reservation and unknown totals. No known normal leak was recorded; final
omission acceptance was blocked. All thirteen executed source hashes were
verified unchanged before repair.

Repair v5 memoizes completed byte-and-encoding-layer inspections within each
artifact, with a 4 MiB cache cleared at every artifact boundary. Every JSON,
MessagePack and protobuf structural node still consumes the unchanged decoder
budget; every cached lookup still checks deadlines. Raw bytes, all canary
channels, depth32, 100,000 nodes, scalar/artifact/stage/time caps and physical
snapshot accounting remain unchanged. The retained journal now needs 39,159
decoder ticks. Regression coverage checks a long repeated journal, over-limit
structural nodes, bounded cache storage, expired cached lookups and independent
matches in two identical normal artifacts. All existing unsafe/negative and
container controls remain required. Unit discovery passed 80 tests in 2.608
seconds; initial new-test import/context formatting findings were corrected.

The fixed current grant is credential-lifecycle-c2-c4-repair-native-v5 in
gmi-auth0-credential-lifecycle-c2-c4-repair-v5 under the pwd-resolved account home.
It retains the unchanged single-suite caps and cannot readmit after failure.
Repair v5 native status: Pass / exit 0. Complete measured results, final
80-test/static acceptance and external-ledger settlement are recorded above.

All ten namespaces were dead/reaped. The repair-v3 grant is quarantined with
HTTP14/TLS7/TLS-fail4/effects6/additional0/reconcile0/IPC35 observations, full
reservation and unknown totals; no known normal-output leak was recorded.
All thirteen executed source hashes were verified unchanged before this README
update. Prior failed grants remain untouched. The two fixed public suite
mappings and three flags remain unchanged; no caller-selected grant/reset/retry
control has been added. At each failed attempt, delivery remained stopped.
Execution-time source/README hashes and actual results are retained separately
for each admission. All prior failed checks and the first native failure below
remain historical failures, not reclassified passes.

## G17AA authority and supplied predecessor closure

The approved baseline is pushed main
`256d2f8412b36ec63257557af877f7005bd98d71`,
`docs: record Phase 6G-G17Z push status`, tree
`59c7760a1ea7728ce1c4d039dd75508f4b4431cd`, sole parent
`df5bfbf8bd0e18a68a837bfa9b36f692c98c47b8`.
Fresh native fetch, local main/origin/main/FETCH_HEAD, direct remote and GitHub
agreed before implementation. Actual registered-worktree, branch-ownership,
dirty-tree and operation/lock checks preceded creation of the approved local
`codex/phase-6g-g17aa-auth0-credential-lifecycle-proof` branch. Two read-only
WSL worktree ownership checks required command-scoped safe.directory after
owner verification; no persistent Git configuration changed.

The user supplied this independent G17Z closure:

> Pass — Phase 6G-G17Z bounded documentation closure accepted.
> The exact C2–C4 candidate is ready for separately approved
> implementation and bounded native acceptance.

That review checked GitHub objects and delivery scope, all 742 contract lines,
lifecycle commands, API/effects/budgets, artifact/schema responsibilities and
pinned provider/Terraform behavior. It did not rerun local Git/worktree checks,
55 tests, Linux/provider/TLS acceptance or private evidence. It is not a G17AA
execution pass. Confirmed historical P0-BB/F1/F2 approvals and closure remain
accepted; consumed old 9/9 and correction 3/3 grants are not read or reused.

G17Z blob `eb98d0f4cbc273b9a23b06e6c8b746d749cb7f5d`, master blob
`f77bd10ed3674340138c7253a955cc02e992f12a` and AGENTS blob
`f7adf45865ce68d0e4645e9712fd4f02685b20ed` remain unchanged.
The original implementation README blob is
`f03d511c82ec2369a813a722c9d8cb6ed7a65917`.

## G17AA implementation and execution boundary

Material scope is exactly eleven paths: the six existing runtime owners, two
existing test owners, this README and two credential_lifecycle fixtures.
The proof inventory has thirteen files; fresh_basic HCL and lock retain their
bytes. The new lock is byte-identical to the existing authenticated Linux lock.
The new HCL adds only numeric credential_version without a default, validation
for 1/2, and the write-only version reference.

The public command remains three flags, each exactly once:

```text
<qualified-python> -I infrastructure/auth0_synthetic_proof/run_proof.py \
  --suite credential-lifecycle-c2-c4-blackbox \
  --bundle-root <qualified-absolute-readonly-root> \
  --evidence-root <new-absolute-owned-root>
```

Two immutable SuiteContracts preserve legacy fresh-basic-blackbox and select
credential-lifecycle-c2-c4-blackbox. New compatibility Q0–Q4 runs within the new
profile and grant. The private packet carries fixed suite/profile/checkpoint
identity; public callers cannot supply commands, stages, environment, URLs,
grants, retries or resume overrides. Unknown/duplicate fields, nonfinite numbers,
bool-as-int, mixed identities, skipped stages and repeated plans are rejected.

New records use observation_v3, credential_lifecycle_run_v1,
credential_lifecycle_summary_v1, credential_lifecycle_checkpoint_v1,
synthetic_input_registry_v2 and synthetic_budget_v2 under their exact
gmi_auth0 prefixes. Bundle v1 and legacy v2 records retain their separate
validators. Run identity binds B, G17Z, the actual thirteen source hashes and
qualified bundle hash; it does not predict a material SHA. Private evidence
retains execution-time source hashes; only README acceptance prose may change
after execution, with its pre/post hashes recorded separately.

One LC namespace, service object, live state and TF_DATA_DIR execute LC0 plus
34 commands. Every completed command requires an outer-owned immutable
checkpoint before another admission. Frozen journals, process/capture/reap,
connection drain/joins, exclusive copies, source/copy hashes, fsync, predecessor
and registry generations are checked before release. Snapshots cover outputs,
tmp/shm, captures, journals, plans, state/backup, directories and expected
absences. An exact authenticated mirror link records target/hash only.
Snapshots never become later engine input.

Saved apply binds stage, HCL/lock, registry/input channels, marker, domain,
plan bytes/hash and starting state. LC3's diagnostic plan is permanently
unconsumable. LC5 requires marker2 current state and its pre-apply marker1 backup;
LC6 retains that backup. Actual lineage and serial are recorded without
hard-coded historical values or state edits. The existing ALL scanner covers
normal outputs and bounded ZIP/JSON/protobuf/MessagePack/private content;
declared inputs and unsafe controls have separate classifications.

| Stage | Commands | Input / marker | Expected HTTP / effects |
| --- | --- | --- | --- |
| LC1 | 10 | V1 / 1, bootstrap | 6 / 3 |
| LC2 | 5 | V1 / 1, refreshed saved no-op apply | 2 / 0 |
| LC3 | 4 | D / 1, diagnostic plan only | 2 / 0 |
| LC4 | 5 | V1 / 1, refresh-only saved apply | 2 / 0 |
| LC5 | 5 | V2 / 2, secret replacement without METHOD | 5 / 1 |
| LC6 | 5 | V2 / 2, refresh-only saved apply | 2 / 0 |

These are expectations, not measurements. LC expects 19 HTTP/4 effects;
compatibility expects 6/3; aggregate expects 25/7 without counting LC twice.
G/T/V1/D/V2 are distinct fresh synthetic channels. Server receipts do not
establish client attempted/retry/redirect counts: those and all thirteen
internal stages remain null/not_observed_by_design, client_gate=not_claimed.

## G17AA qualified inputs, offline checks and native status

The existing non-admin Ubuntu WSL2 x86-64 environment and qualified bundle were
rechecked against current bytes: 1,195 manifest entries, including 1,088 files
and 107 directories. Manifest SHA-256 is
`647c5ee6e7ecab9e76ad8ba54d869c1c7c473dd255478741d037464d9e30d696`.
Python 3.13.15, cryptography 50.0.1, non-setuid bubblewrap 0.11.0,
Terraform 1.15.9, Auth0 provider 1.56.0, Ruff 0.16.6 and mypy 1.19.1 are unchanged.
Pinned source remains Terraform
`87488977e32a400445e0c0b4d95c0713a5eee941` and provider
`573bb7646fdcd2b4bb19064c36ae5622dfe0e876`.
Actual compiler versions are Go 1.25.10 and Go 1.25.8 respectively, distinct
from source go.mod minimums. Acquisition/install/rebuild/upgrade count is zero.

A separate no-provider namespace qualification exited 0 with nonzero UID,
zero capabilities, NoNewPrivs and private loopback/no route. It is not a full
native Q0/reap result. Existing narrow owned-child ptrace and exact mirror
exception remain bounded; the bubblewrap advisory disclosure below still
applies. No host security, trust, network or toolchain settings changed.

Baseline discovery passed 55 tests. The expanded first-native candidate discovery
passed 75 tests in 2.328 seconds in a fresh isolated no-network namespace, using
the exact required unittest command. All original semantics remain; twenty
new tests cover schemas/dispatch, windows/effects, plan binding, durable new
grant/crash/SIGKILL/lock/loss/finalization rejection, snapshots/registry/links,
tmp/shm and all eleven lifecycle controls alongside the existing 44 controls.
The expected Invalid text emitted by a unit failure double is not a native run.
Exact eight-file Ruff format, Ruff lint and strict mypy checks all passed.

Development failures remain separate: initial lint/type findings, later new-test
lint/type findings, and literal-anchor assertions were corrected before native
admission. One formatting edit hit OS launch error 206 before process creation;
ordinary base64 literal transport resolved that OS length limit without changing
the edit action or bypassing a policy denial. Formatting preserved whole-file
AST/comments and each exact replacement received read-back/full-diff review.
Intermediate 72-test and 75-test passes are retained. Each later repair was
verified separately; the final 80-test/static pass is recorded above.

First native suite status: **Invalid / exit 2 — stopped at the first Q4 control**.
The fixed fresh grant directory and evidence root were confirmed nonexistent.
The grant/lock were initialized exactly once with 0700/0600, durable fsync,
zero runs and no pending file. Exactly one suite was then admitted. Public exit
was 2 after 4.530 seconds; stdout was 50 bytes and stderr zero bytes. No retry,
reset, second grant or post-execution runtime edit occurred.

| Native owner | Actual result |
| --- | --- |
| Q0-peer / Q0 | Both namespace exits 0; Q0 IPC probe exit 0 and one plugin connection; no provider/API/TLS/effects |
| Q3 | Namespace exit 0; all 44 existing plus eleven lifecycle controls outer Pass |
| Q4 server_sequence | Child exit 2 for packet_fault_mode before the prescribed injected fault; outer Invalid fault_detector_did_not_reject |
| Other three Q4 controls | not_started |
| Q2 certificate rejection / Q1 fresh-basic | not_started |
| LC0 and LC1–LC6 | not_started; zero of 35 checkpoint manifests, zero LC engine commands |
| Final canonical LC scan / run-summary finalization / settlement | not_started; no successful suite acceptance |

The new packet validator permits a Q4 engine packet only when its fault label is
stubborn. The existing Q4 server_sequence path starts the same fixed stubborn
helper while preserving its server_sequence fault label. start_fixed_engine
therefore rejects the packet before creating the helper. The worker records
packet_fault_mode and exits 2 with ordinary sealed journals; it never injects
the required sequence loss. Outer acceptance correctly refuses to count that
unrelated exit 2 as the expected Q4 proof. Read-only source and journal review
establish this dispatch mismatch. It is retained unfixed because the approved
single-run gate failed; the prescribed SIGKILL fault-control proof was not reached.

Q3's six positive lifecycle controls detected their declared V1, V2, old-only
backup, old-only embedded previous state, diagnostic D and all-five channels.
The negative control was clear; missing/tampered snapshot, wrong input version
and unregistered input were expected Invalid/2. All eleven outer controls passed.
These are synthetic detector fixtures, not actual LC state/plan/backup evidence.
The suite recorded no known normal-output leak; it does not establish LC omission.

All four started namespaces were identified, dead and reaped. Recorded bwrap
exits were 0, 0, 0 and 2, with corresponding terminal descendant waits and no
signal exits. Completed Q0/Q3 capture/journal reconciliation and owned server
thread joins are retained. No claim is made that Q4's required stubborn
descendant SIGKILL control passed. No interfering owned process remains in
those lifetime records.

Actual delivered grant observations are received 0, TLS 0, TLS failures 0,
effects 0, additional 0, reconciliation 0 and plugin connections 1. Compatibility
contains that one IPC observation; LC and all six stages contain zeros. Those
zeros are observed values, not complete-suite certified totals. The ledger is
blocked/quarantined, counts_complete=false, with the full 95/134/28/7/20/0/336
reservation and conservative consumption, all seven unknown fields and no final
evidence settlement. Successful reap did not release uncertainty or authorize
another admission. The planned 25 HTTP/7 effects were not exercised.

Read-back found 134 retained native-evidence files totaling 188,662 bytes, with
no 0700-directory/0600-file, owner or link violation. Initial source read-back
after native exit matched all thirteen execution hashes. Execution-time README
SHA-256 was
`9c9e3bf8d0c649d0821684994f8265fa9e3aa47bde2040dafc71b6a9b6d9c5a1`;
the post-acceptance README hash is stored separately in private qualification
metadata to avoid a self-hash cycle. All twelve other inventory files retain
their executed bytes, including both unchanged fresh_basic files.

At the first native stop, no M/S objects, merge or push had been created and
the two status owners were untouched. Main was at approved B; the local feature
retained the eleven-path candidate and failure record. Repair/additional native
execution required new approval, subsequently supplied by the user's repair-
through-completion instruction. The accepted final result above supersedes only
that stopped operational state; the first failure remains Invalid/2.

## G17AA grant, custody and remaining gates

The accepted fixed grant is credential-lifecycle-c2-c4-repair-native-v5 under
the pwd-resolved account home, gmi-auth0-credential-lifecycle-c2-c4-repair-v5.
The first-native and repairs v1–v4 grants remain separately quarantined.
Each uses the fixed native-budget.json, native-budget.lock and
native-budget.pending names. Fresh absence,
0700 directory/0600 files, stable flock, exclusive pending snapshots and fsync
precede admission. The CLI cannot initialize, reset or resume a grant.

| Group | HTTP | TLS | TLS-fail | Effects | Additional | Reconcile | IPC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Compatibility | 64 | 96 | 16 | 3 | 8 | 0 | 64 |
| LC | 31 | 38 | 12 | 4 | 12 | 0 | 272 |
| Entire grant | 95 | 134 | 28 | 7 | 20 | 0 | 336 |

Lower command/stage caps remain authoritative. Deadlines remain 120 seconds per
command, 300 per LC stage including copies/scans, 900 compatibility and 3000
suite, with Q2 apply 15, TERM 2, reap 5 and complete joins. Capture is 8 MiB;
ordinary/state/plan limits are 16/32/32 MiB with 64 MiB expanded plans. LC stage
physical copies count toward 128 MiB; inputs retain 128 MiB/4096 entries/16 MiB
per file, compatibility 512 MiB and suite 1536 MiB. Scanner bounds remain
30 seconds/artifact, cumulative 120 per LC stage and final canonical LC 120.

The run/summary store the actual in-flight grant projection before settlement.
Their durable hashes are then ledger finalization inputs, avoiding a
self-referential final-evidence hash. Only complete evidence permits the external
ledger to become verified_complete with zero reservation, exact observed
consumption and no unknown totals. Failure retains full conservative reservation,
unknown totals and quarantined status; successful termination cannot settle
missing observations. A failed run grants no second admission or replay.

Custodian remains Josh-Gamer. New private grant/evidence are separate from
repositories, worktrees and bundle, with 0700 directories/0600 files. Raw
inputs, controls, wire/effects, state/plans, snapshots and keys stay private.
Retain through seven days after independent review; any failure extension needs
an explicit custodian decision. No upload, destroy, background deletion or old
evidence/grant access occurs.

[G17Z Section 10](../../docs/phase_6g_g17z_auth0_write_only_credential_lifecycle_proof_contract_freeze.md#10-remaining-owners-full-route-and-inherited-estimates)
and the master remaining-work register remain authoritative. Unexecuted
responsibilities are not_started: C5, ordinary-secret/computed-field diagnosis,
import/legacy/alternate reads/token acquisition, partial-effect/retry/redirect/
failures; P2 backend/spill/recovery artifacts; complete L3 and independent L4
real custody/resources; W3 tenant/region/plan/domain/settings and actual backend/
secret custody. The Resend whole-object external-owner exception is unapproved.
The W4 -> W5 -> W6 -> W7 provider-only 6a -> W8 -> separate BFF freeze/runtime ->
React/6b path, parallel AuthDB-4/PostgreSQL/history/BYTEA/RLS/migration/source/
hosting work and all product gates/estimates below remain unchanged.

The filesystem-backed product remains 30 operations/30 capabilities, eleven
g16b0001 -> g16v0011 revisions and 28 authentication exports/five equality
owners, with uncomposed foundations. Minimum still requires at least one fully
accepted new source; Preferred three; zero requires rebaseline. Language/support
matrix, Gate 1 Closed/Mixed-Narrow and mandatory unapproved/unstarted Gate 2
(at least three non-developers/four games) remain unchanged. No estimate is
decremented for this proof. Product backend/CLI/frontend/WebExtension, Windows
G17Y, real DB/browser/live/hosted/Gate 2 checks are **OMITTED — NOT PASSED**.

This acceptance covers only measured C2–C4 and the corresponding compatibility.
It does not establish real S1 rotation, secure erasure, full client telemetry,
real Auth0/hosted authentication, complete Proof-P1/P2/L3/L4 or independent
post-delivery closure. After the authorized Git delivery, independent G17AA
closure/readiness review remains required. No successor implementation starts.

## Historical P0-BB — Isolated Release-Binary Black-Box Omission Evidence

This independently tested implementation targets the
[current governing contract](../../docs/auth0_synthetic_provider_secret_state_omission_proof_contract.md),
Sections 1, 2, 3.0, 4, applicable Section 5, 6, and 7/7.1. The descriptive
P0-BB name has no successor phase number. The tool imports no GMI application.

## Bounded closure correction — 2026-09-07

The approved correction starts at pushed main
`707699b9d8b96a20781926b1c558c34499f0558d` (tree
`15eee42ded12fad18463d1f81d1c1994a34f01b2`, sole parent
`ebab75e9d59e841ae1b6941aa5fa08fb22054d24`). Independent source review
verified the predecessor delivery and identified two implementation gaps before
closure; it established neither an actual secret leak nor a historical budget
overrun. The user confirmed all reported prior approvals: existing WSL2 and
task-local preparation, investigations/additional trials, narrow owned tracing,
the exact mirror-link exception and effects 3 -> 6 -> 9. That confirmation does
not claim a web reviewer reran historical commands. No prior private evidence,
authorization records or logs are reread to reconstruct that confirmation.

F1 was reproduced: an unexpected start/capture failure followed by successful
termination left the former ledger unblocked. A separate synthetic regression
persists an effect original and its journal record, then fails outer delivery;
outer observed effects remain zero while the durable effect exists. Termination
alone cannot settle that uncertainty. The correction reserves capacity durably
before any namespace starts. The internal
`gmi_auth0_correction_budget_v1` snapshot binds grant, B, exact source hashes,
run, evidence root, reserved capacity, observed counts, conservative consumption,
unknown totals and completion state. A stable separate lock inode provides
flock exclusion across atomic JSON replacements. Exclusive pending files,
complete writes, flush/fsync, rename and directory fsync are mandatory;
pending/torn/in-flight/quarantined records refuse further admission.

The independent grant is
`p0bb-budget-artifact-closure-correction-20260907`. Its fixed location is the
OS account's home (resolved through pwd, not an environment override), under
`gmi-auth0-p0bb-closure-correction/native-budget.json`, with sibling
`native-budget.lock` and temporary `native-budget.pending`. The private
directory and initial zero ledger/lock are explicitly provisioned once for this
approved task; the CLI never initializes a missing grant or reads arbitrary
authorization files. Hashes bind identity, not approval. One admitted suite is
allowed; changing evidence root, bundle root or process cannot create a retry.
The old 9/9 effects remain consumed and its ledger is neither read nor modified.
No old effect-extension file supplies this grant.

| Correction owner | Reservation / ceiling |
| --- | --- |
| Server ingress, including rejected partial arrivals | 64 received |
| Server accepted connections / TLS terminal failures | 96 / 16 |
| Durable server effects | 3 |
| Server additional arrivals / reservation-linked reconciliation | 8 / 8 |
| Supervisor plugin connections | 64 per suite |

Extra receipts are recorded at the first decrypted byte beyond the fixed six,
before framing can fail. Reconciliation remains unused by the closed native
sequence; offline journal comparison is not a request. Identical event delivery
is charged once; distinct sequence identities are distinct observations.
Incomplete evidence retains the full reservation and unknown totals, separately
from delivered exact counts. Unexpected exceptions quarantine even after
successful reap. A pre-spawn rejection is recorded as not started; uncertain
termination is Invalid. Finalization requires complete event/original/count
agreement, all owned processes dead/reaped, finished scanning and durable
run/summary evidence before verified_complete. Only then are reservations zero
and consumption equal to exact observed counts. No automated recovery/replay,
credit renewal or provider retry is implemented.

F2 was reproduced in the old namespace policy's independent tmpfs. The parent
now creates fresh private outputs/tmp and outputs/shm before launch. Namespace
/tmp binds to /evidence/outputs/tmp; /dev/shm binds to outputs/shm. Absolute
writes and TMPDIR writes share the retained canonical backing. Q0 checks inode
identity, permissions and absolute-path writes; Q3 owns one predeclared unsafe
absolute-/tmp canary control; Q4 retains an ordinary /tmp original through
abnormal termination. Scanning after namespace death visits canonical backing
once, without hash-based deduplication of distinct files.

| Ordinary writable surface | Owner and final treatment |
| --- | --- |
| outputs/work, home, tfdata, tmp, shm, capture and journals | Worker/engine/producer originals; complete canonical output inventory |
| /tmp and /dev/shm aliases | Same owned tmp/shm backing, not additional inventories |
| inputs (synthetic values, trust material, corpus and fixed helper inputs) | Exact producer-declared path/hash registry, verified in worker and outer owner; unknown additions/changes/links Invalid |
| Evidence-root outer capture/result files | Outer scanner; no filename-only input exemption |
| /, /etc, /usr and ordinary /dev entries | Read-only mounts; Q0 rejects ordinary file creation; proc/dev kernel endpoints retain their existing narrow roles |

Declared input metadata proves producer identity, not secret omission. Legal
synthetic input canaries are not reported as leaks. Only the exact Q3 temporary
positive control receives its predeclared unsafe classification; a same-content
normal Q1/Q2 file still fails. Unknown format, size, links, permissions and
inventory gaps remain Invalid. This scope covers retained ordinary artifacts,
not deleted historical files or arbitrary process memory.

The existing bubblewrap advisory disclosure below remains applicable. The
changed setup uses validated fresh empty task-owned backing, fixed destinations
and the closed read-only bundle; no attacker-controlled setup symlink is added.
The sole provider-mirror link remains the separately approved exact exception.

Both red regressions were followed by synthetic failure/duplicate/persistence/
crash/reopen/finalization and artifact controls in the two existing test owners.
A standalone real Q3 namespace, before any provider execution, passed 44 corpus
controls and detected the retained absolute-/tmp positive after complete reap,
with zero API/TLS/effects. Unit helper exits/SIGKILL exercise real process
boundaries without Terraform or a network server. Test-fixture counts are not
native grant consumption.

### Correction acceptance on the final execution bytes

All eight Python files passed format/lint/strict mypy; complete discovery passed
55 tests in 1.221 seconds. Initial F1/F2 red regressions, a corrected invalid-
encoding test fixture and intermediate lint findings are separate development
observations, not failed provider runs or omitted gates. No tests were skipped
or assertions/deadlines weakened. Existing qualified Python 3.13.15,
cryptography 50.0.1, bubblewrap 0.11.0, Terraform 1.15.9, provider 1.56.0,
Ruff 0.16.6 and mypy 1.19.1 were reused. The existing manifest's 1,195 entries
and exact executable/runtime hashes were revalidated; package acquisition was
zero. No new executor, host-policy change or dependency upgrade occurred.

The correction's first and only public execution returned **0 in 47.168 seconds**
with zero stderr bytes. Nine suite namespaces were identified, dead and reaped;
the earlier standalone Q3 adds one no-provider namespace, for ten actual owned
native namespaces in this correction. No unexpected apply failure or automatic
retry occurred; Q2 retains its required certificate-rejection exit.

| Case | Actual correction acceptance |
| --- | --- |
| Q0 | Control Pass: source/bundle/isolation/egress/IPC/readiness/guards; persistent tmp/shm identities, private modes and denied unscanned ordinary writes; complete reap |
| Q1 | Valid/omission Pass: ten fixed commands; plan 2, apply 0; six server receipts and three durable effects; complete normal originals clear |
| Q2 | Valid/control/omission Pass: plan 2, apply 1 specifically for untrusted certificate rejection before the unchanged 15-second cutoff; four TLS failures, zero HTTP/effects; conditional show-state/output both ran |
| Q3 | Control Pass: 44 corpus controls before Q2/Q1, plus the declared absolute-/tmp positive; final acceptance includes real Q1/Q2 engine originals |
| Q4 | Four outer controls Pass: each expected target remains Invalid/2, zero provider; exact injected fault, stubborn descendant SIGKILL, full reap and retained abnormal-exit /tmp original |

The final native grant has exact received 6/64, TLS connections 5/96, TLS
failures 4/16, effects 3/3, additional received 0/8, reconciliation 0/8 and
plugin connections 21/64. The ledger is verified_complete with counts_complete
true, every reservation zero, conservative consumption equal to those exact
counts and no unknown required budget totals. Client attempts/retries/redirects/
internal stages still remain null/not_observed_by_design; client_gate remains
not_claimed. These client unknowns are not budget unknowns or zero retries.

Final metadata has 351 entries and eight explicit optional absences, totaling
2,881,773 bytes: 195 entries / 183,118 bytes are declared-input identity checks;
the remaining 156 entries / 2,698,655 bytes cover outputs and outer artifacts.
There is one explicitly declared Q3 /tmp positive match and zero normal-output
matches. All nine namespace tmp/shm backing pairs remain; all four Q4 abnormal-
exit files remain after namespace termination. File/dir private modes pass.
The exact eight Python files, HCL and lock match the accepted run and material
candidate; run/summary hashes match final ledger evidence. This non-executable
README was updated after acceptance; both README hashes are retained privately.

The old fourteen public executions remain twelve Invalid/2 and two exit0,
including the fourteenth's 45.872-second / 41-test record and historical
18/15/12/9 received/TLS/TLS-failure/effect totals. They are not rerun or relabelled
as correction acceptance, and their 9/9 effects cannot be reused.
No independent post-delivery closure, strict-P0 Pass, P1 readiness or successor
phase is claimed. Stop for independent closure/readiness review after delivery.

## Historical implementation authority and acceptance

The predecessor's approved baseline B was
`47df90bb51e63c1438c162ccfa81247a1f730467`, tree
`83b7a9aac0d02f08d526d6c93b1b5f4dd5e3db1d`, sole parent
`95d2ff0559e087a6aeb26869edfbac061966ed72`.

The user supplied an independent closure accepting the bounded evidence-scope
contract as exact-contract-ready, subject to unexecuted platform, package and
native gates. That closure did not rerun local worktrees, packages, Linux,
provider, TLS, scanner or tests. It is not this implementation's execution Pass.

Final-source native acceptance passed: the fourteenth public-CLI execution
completed Q0-Q4, returned 0 in 45.872 seconds and retained all required evidence.
Q1 observed six receipts and three effects; Q2 rejected the untrusted certificate
in 2.924 seconds. All nine owned namespaces were identified, dead and reaped.
This is a bounded `p0_isolated_blackbox_v1` execution Pass, subject to independent
post-delivery closure/readiness review.

Formatting, lint and strict type checks passed for all eight Python files.
Complete unittest discovery passed 41 tests, with explicit doubles and no native
provider/API activity. The exact eight Python files, HCL and lock executed in the
accepted run match the material candidate bytes. This non-executable README was
updated afterward to record actual results; both versions' hashes are retained.
Source identity is B plus actual candidate hashes, never a predicted material SHA.

Fourteen public executions are retained: twelve returned 2 and two returned 0.
The twelfth execution passed, but a later strict-integer validation repair required
fresh execution. The thirteenth stopped before Q1 apply on an unobserved socket
descriptor. Regression tests then reproduced a delayed-close/FD-reuse defect;
the fixed tracer preserves the new descriptor's identity. The earlier observed
failure remains Invalid; its exact interleaving was not independently captured.
The fourteenth execution accepted the final runtime bytes after both repairs.

The user explicitly extended task effects from three to six, then six to nine.
Both authorization records and the cumulative ledger are retained; the final
grant was hash-checked before historical startup. Nine effects were consumed.
Each suite retains its three-effect ceiling and all other budgets are unchanged.
Material/status delivery facts belong to PROJECT_HANDOFF.md and
[the milestone history](../../docs/history/milestone_history.md), after verified
main-only push/readback. No independent closure is claimed here.

## Separately approved preparation and narrow mirror exception

The user subsequently authorized choosing one of the two existing Linux
executors and filling missing tools. Ubuntu WSL2 was selected; docker-desktop
was not used. Actual execution was Linux x86-64, kernel
6.18.33.2-microsoft-standard-WSL2, UID/GID 1000. The user also authorized
administrator permission if needed; no administrator or sudo operation was used.
Task-local preparation installed Python 3.13.15, cryptography
50.0.1 and its runtime dependencies, Ruff 0.16.6, mypy 1.19.1, and build tools.
Bubblewrap 0.11.0 was built from its unmodified official release source with
GCC 13.3.0, as a non-setuid executable. Existing system Python/cryptography/
bubblewrap, project dependencies, global PATH and host security settings were
not changed. No new WSL distribution, VM, container or remote host was created.

The toolchain preparation ledger contains 30 native HTTP requests including two
redirect hops, 27 completed downloads and one bounded metadata failure, with
zero automatic retries. The Terraform/provider acquisition ledger is separate:
13 of 24 permitted HTTP requests, including three redirects and ten completed
downloads, with zero automatic retries. No proof-time package acquisition exists.

The pinned provider executable is 40,083,640 bytes, exceeding the ordinary
16 MiB writable-artifact ceiling. Pinned Terraform's packed mirror installation
copies that executable into its writable data directory; its unpacked mirror
installation prefers an absolute symlink and can fall back to copying.

The user explicitly approved one exception and required this disclosure:
**only the Terraform-created symlink to the exact authenticated read-only
provider mirror is admitted**. The tool inventories the link itself and verifies
its fixed path, target, executable hash and read-only target inventory.
Other external symlinks and hardlinks remain rejected. A writable provider copy
retains the ordinary artifact limits; it cannot be relabelled an immutable input.
The third native run first created that exact absolute mirror symlink. The
latest Q1 run subsequently completed init and all remaining commands with the
same bounded installation behavior. The read-only target inventory and the
40,083,640-byte executable hash matched the authenticated package. The
contract and AGENTS were not edited to hide this separately approved exception.

## Qualified inputs

| Input | Version / actual build | Identity |
| --- | --- | --- |
| Terraform official linux_amd64 | 1.15.9; Go 1.25.10 | Source `87488977e32a400445e0c0b4d95c0713a5eee941` |
| Auth0 official linux_amd64 | 1.56.0; Go 1.25.8; clean embedded VCS revision | Source `573bb7646fdcd2b4bb19064c36ae5622dfe0e876` |
| Python | 3.13.15; Astral standalone 20260901; Clang 22.1.3 | Exact executable hash in contract.py and qualification inventory |
| cryptography | 50.0.1 | Authenticated wheel metadata/hash chain and closed runtime inventory |
| bubblewrap | 0.11.0; GCC 13.3.0 | Unmodified source build and exact executable hash in contract.py |

Terraform archive SHA-256:
`76edd0b22d2f27d3d2e097cd793209646f719cf60f02ff3af626b07361137da1`.
Terraform executable SHA-256:
`c39d41adb17963bac5dd610ad47815dd81e945371a7cabc344a45d63b1b093bd`.

Provider archive SHA-256:
`917d48ee0666a1d49c875901fb37cdfd9f6f826aea598ed260271fb66d589d40`.
Provider executable SHA-256:
`e90d4c9f3f41da8c1645f18e62164bcb992cdcdfc7c84624c02b293279414559`.
The lock's h1 was recomputed from the authenticated complete package contents:
`h1:63iVrTRd6MI+ms1rBbea0VZ+RUwOGpZU5fbADKliTw4=`. Its zh equals the
provider archive SHA-256 above.

Fresh task-only public keyrings verified both signatures and checksum manifests.
Terraform primary fingerprint:
`C874011F0AB405110D02105534365D9472D7468F`;
signing subkey:
`374EC75B485913604A831CC7C820C6D5CD27AB87`.
The official HashiCorp key and independent
[HCSEC-2026-03 announcement](https://discuss.hashicorp.com/t/hcsec-2026-03-hashicorp-gpg-key-72d7468f-update/77237)
establish provenance. Provider signer:
`E9F405A8021D86F85529B39D412BCE2947E6D1B4`,
independently published by the official Auth0 Terraform Registry namespace;
the provider is self-signed, without a partner-endorsement claim.

Bundle manifest SHA-256:
`647c5ee6e7ecab9e76ad8ba54d869c1c7c473dd255478741d037464d9e30d696`.
It inventories 1,088 regular files and 107 directories, with 15 runtime ELF
objects inspected and 13 explicit library binding records. Every regular file
has a hash and provenance. The authenticated Python archive's Tcl/Tk libraries
were added to the dependency inventory and fixed loader aliases during assembly.
An empty relative-path error in directory-role metadata was corrected before
manifest sealing. Neither assembly correction executed a provider.

The bundle-only native precheck passed on Linux x86-64 as UID/GID 1000:
Python, cryptography and Terraform version execution; zero effective, permitted
and ambient capabilities; NoNewPrivs; a read-only bundle. This is prequalification,
not full Q0. Public binary/source/package relationships and actual compilers are
recorded separately; go.mod minimums are not compiler evidence.

Bubblewrap 0.11.0 is within the versions affected by
[GHSA-pxhw-h44j-8pfx](https://github.com/containers/bubblewrap/security/advisories/GHSA-pxhw-h44j-8pfx),
a setup-stage filesystem symlink issue. The pin was not upgraded. The policy uses
fixed newly created mountpoints, closed verified inputs and no attacker-controlled
setup symlink. Native Q0 qualified this bounded usage;
the tool makes no general security claim for all bubblewrap 0.11.0 invocations.

## Fixed execution contract

The only public invocation is:

```text
<qualified-python> -I infrastructure/auth0_synthetic_proof/run_proof.py --suite fresh-basic-blackbox --bundle-root <qualified-absolute-readonly-root> --evidence-root <new-absolute-owned-root>
```

Each of the three flags appears once. There is no case selector, resume,
arbitrary URL/command/cwd/environment, retry/timeout override, live mode,
installation fallback or skip flag. Fixed source loading preserves -I.
The worker accepts only its parent's private pipes and frozen internal cases.

Schemas are `gmi_auth0_synthetic_bundle_v1`,
`gmi_auth0_synthetic_run_v2`, `gmi_auth0_synthetic_summary_v2`, and
`gmi_auth0_synthetic_observation_v2`. Profile:
`p0_isolated_blackbox_v1`; suite: `fresh-basic-blackbox`.
Unknown keys, old profiles/schemas, duplicate JSON keys/flags, bool-as-int and
nonfinite JSON numbers are rejected.

The six runtime owners are run_proof.py, worker.py, contract.py, isolation.py,
synthetic_api.py and artifact_scan.py. Two complete unit owners live under
tests. The fixed HCL and independently authenticated lock live under
cases/fresh_basic. This README is the sole new documentation owner.

Only `auth0_client.synthetic` and `auth0_client_credentials.synthetic` are
configured, using client_secret_basic and write-only version 1. Static provider
token and login secret are ephemeral+sensitive variables. The bundle's unpacked
filesystem mirror has no direct installation, plugin cache or network fallback.

Isolation uses nonzero unprivileged user/mount/PID/network/IPC/UTS namespaces,
zero capabilities, NoNewPrivs and bubblewrap's PID-1 reaper. Only fixed read-only
toolchain/source, the task evidence root and private proc/dev are mounted;
/tmp and /dev/shm now use the correction's persistent outputs backing.
The synthetic HTTPS listener owns a kernel-assigned 127.0.0.1 port inside the
namespace. Task CA/IP-SAN trust is process-scoped; certificate verification stays
enabled. The outer owner supervises deadlines and complete namespace termination.

Owned ptrace syscall/lifetime tracking was selected to observe plugin sockets,
connection bounds and child exits without reading Go HTTP client internals.
A non-provider, same-UID native probe qualified the basic tracing primitive;
Q0 also exercised the fixed Unix-socket probe. This instrumentation stops owned
tracees at kernel events and can affect scheduling. It does not relax the Q2
cutoff or any deadline. The latest Q1 completed tracing of all ten commands,
including complete owned reap. The final-source acceptance also covers the
scanner, metadata, strict-integer and descriptor-identity repairs.

After provider execution, attempted, retries, client redirect hops and every
client-internal stage remain null with reason `not_observed_by_design`.
client_gate is always `not_claimed`. Server receipts/TLS/effects are separate
observations. Zero additional receipts cannot establish zero internal retries.

## Required verification

All eight Python files require formatting, lint and strict type checks using
the identified existing task tools. Full unit discovery is:

```text
<qualified-python> -I -m unittest discover -s infrastructure/auth0_synthetic_proof/tests -p test_*.py
```

Unit tests use explicit doubles, with no provider or synthetic API execution.

| Native case | Required result | Actual candidate status |
| --- | --- | --- |
| Q0 | Source/bundle/platform/file/egress/IPC/readiness/guard and lifetime qualification | Fourteenth native run: control Pass; source/bundle/isolation checks and owned reap completed |
| Q1 | Trusted HTTPS, exact six receipts, two resources, three effects, ALL originals clear | Fourteenth native run: Valid/omission Pass; all ten commands completed, plan 2/apply 0, six receipts and three effects |
| Q2 | Independent untrusted CA; plan 2 and apply 1 specifically for certificate rejection before 15 seconds | Fourteenth native run: Valid/control/omission Pass; apply certificate rejection in 2.924 seconds, four TLS failures, zero HTTP/effects; conditional show-state/output both executed |
| Q3 | H1-H4 corpus before provider admission, then actual Q1 artifact qualification | Fourteenth native run: control Pass; 44 corpus controls and actual Q1/Q2 originals scanned |
| Q4 | Real owned fault controls; child Invalid/2; outer detection, preservation, namespace kill/reap and joins | Fourteenth native run: four outer controls Pass; all injected children remain Invalid/2; actual SIGKILL and complete owned reap |

These are results for the exact recorded fourteenth-run runtime hashes.
Q0/Q3/Q4 are no-provider controls, with complete lifetime evidence; their
omission result stays blocked rather than being promoted to a provider proof.

Raw state/history/private bytes, ZIP members, pinned protobuf/DynamicValue/
MessagePack, configuration, lock, stdout/stderr, diagnostics and every writable
HOME/TMP/data/cache/recovery/crash/unexpected file belong to ALL. Originals are
scanned before redaction. Missing/unknown/corrupt/over-limit evidence is Invalid.
Unsafe controls remain separate from normal engine outputs.

### Actual failed attempts and limits

| Attempt | Elapsed seconds | Actual stopping evidence | Public exit |
| --- | --- | --- | --- |
| 1 | 129.667 | Auto-attached child stop preceded its parent's clone event; outer deadline terminated the namespace | 2 |
| 2 | 11.594 | Unclassified owned ptrace failure; immediate fault notification stopped admission | 2 |
| 3 | 21.209 | version/fmt exited 0; init PTRACE_GET_SYSCALL_INFO returned ESRCH | 2 |
| 4 | 14.166 | Target remained owned and tracing-stopped; initial diagnostic could not classify the transition | 2 |
| 5 | 17.995 | init completed; validate hit a misclassified IPC count | 2 |
| 6 | 11.702 | version syscall-info returned an unexpected observation shape | 2 |
| 7 | 11.249 | version syscall-info returned NONE after a bounded reread; still Invalid | 2 |
| 8 | 11.899 | PTRACE_SYSCALL resume returned ESRCH at thread-group shutdown | 2 |
| 9 | 10.397 | Observed exit_group(0) and kernel PTRACE_EVENT_EXIT identified the shutdown race | 2 |
| 10 | 14.508 | validate recorded eight private-loopback DNS UDP connects before its Unix plugin connection | 2 |
| 11 | 25.115 | All Q1 commands completed; final state scan misclassified JSON null as MessagePack | 2 |
| 12 | 43.528 | Full Q0-Q4 native acceptance completed; a later schema review requires fresh execution of corrected validation bytes | 0 |
| 13 | 35.435 | Q2 passed; Q1 plan stopped on unobserved_socket_descriptor before apply; all owned processes reaped | 2 |
| 14 | 45.872 | Final-source Q0-Q4 acceptance passed after strict-integer and close-identity repairs | 0 |

The repaired tracer recognizes an already observed exit_group only while
requiring the superseding EXIT event and terminal wait/reap. Pending socket
operations, unexplained ESRCH and permission errors remain Invalid. It does
not retry a resume, infer successful cleanup from ESRCH, or read Go client
internals. The prior same-stop reread experiment remains retained as failed
evidence and was removed. Diagnosis is supported by the actual kernel event
and [the exact kernel stop implementation](https://github.com/microsoft/WSL2-Linux-Kernel/blob/linux-msft-wsl-6.18.33.2/kernel/signal.c),
not by an assumption that every ESRCH means normal exit.

Private-loopback UDP DNS destination selection is now recorded separately
from Unix plugin connections. UDP connect success does not establish a DNS
server receipt. No DNS service or external interface was added. The task ledger
retains the earlier misclassified entries: after attempt 11 its cumulative plugin-labelled
count was 39, including 16 DNS entries from failed attempts 5 and 10. That
suite observed 11 actual plugin connections (Q0 one, Q1 ten), with a peak of
three concurrent plugin sockets. IPC's 64 ceiling applies per suite; the
historical ledger is never reset. API/TLS/effect budgets remain task-wide.

The state decoder fault was a four-byte JSON null in auth0_client private
metadata. The [pinned SDK](https://github.com/hashicorp/terraform-plugin-sdk/blob/v2.40.1/helper/schema/grpc_provider.go)
JSON-marshals Meta; nil maps are valid null. The corrected bounded parser handles
JSON whitespace/scalars and still rejects malformed/nonfinite/duplicate JSON
without trying an unrelated decoder. Read-only rescanning covered all 28
required Q1 artifacts plus the authenticated mirror link, with 871,739 scanned
bytes and no matches. Original hashes were unchanged. Later metadata fixes
record optional absence and valid safe identifiers, and producer coverage now
names only each owner's implemented events. These repairs were covered by the final-source native acceptance.

Across all fourteen runs, retained server evidence is 18 received/admitted/
completed requests, 15 TLS connections, 12 TLS failures, nine durable effects,
zero additional receipts and zero reconciliation. The final accepted run alone
has six receipts, five TLS connections, four TLS failures and three effects.
Its Summary preserves null attempted/retries/redirects/client stages and the
not_claimed client gate. Q2's four server TLS failures do not establish an
internal retry count.

Final native ALL metadata has 150 entries, including eight explicit optional
absences, 2,682,754 scanned bytes and zero canary matches. Both fresh state/plan
sets, embedded plan/config/private data, engine captures, journals and writable
trees were inspected. Q2 created an empty state, so its frozen show-state/output
presence condition required and completed both commands. No raw state was edited.
Plugin IPC had 21 connections for the final suite, all observed connects returning
0, with peak three sockets. Private-loopback DNS operations remain separately
recorded. The cumulative plugin-labelled ledger is 97, retaining the 16 earlier
misclassified DNS entries. IPC's ceiling remains 64 per suite; historical
observations were not deleted or used to replenish task API/TLS/effect budgets.

Q4's earlier multithreaded-fork DeprecationWarning was fixed using a fixed
posix_spawn worker without warning filtering. Scanner zlib and JSON-null faults,
strict ledger integer handling and delayed-close identity were repaired with
regressions. Final 41-test discovery and eight-file static checks pass without
warnings. A formatting attempt hit the intentionally read-only test source;
its failure was retained before making that allowed file writable for formatting.
The final public process emitted no stderr.

The 44 detector controls have 28 child exits 0 and 16 expected Invalid exits 2,
22 declared unsafe, and 44 outer Pass results. Actual engine originals remain
separate from that corpus. The strict-integer regression exposed four failures
before repair; the FD reuse regression exposed two. The tracer now removes only
the close entry's descriptor identity, retains bounded diagnostic history, and
still rejects unknown socket observations. Neither fix reclassifies a failed run.

All failed roots and both successful runs remain retained and hash-sealed.
The final run's nine owned namespaces were dead/reaped before documentation
updates. Q4 preserves four Invalid/2 children despite successful outer controls;
each required actual namespace kill, reap and thread joins. Package acquisition
remains 13/24. No administrator, provider patch, pin or host security change was
used. Task effects are exhausted at the expressly approved nine; this slice
performs no further native provider execution after acceptance.

### Material and delivery boundary

Pre-material native fresh fetch, local main/origin/main/FETCH_HEAD, direct remote
and GitHub resolve to B's full identity above. Primary main is clean and 0/0.
Actual registered worktrees total 25, including the local-only branch
`codex/auth0-p0-blackbox-omission-proof`. Material scope is exactly 11 added paths,
with zero existing-file changes; current contract, AGENTS and infrastructure/auth0
retain their approved blobs and modes. The two status owners are written only
after the first material push/readback. Material and status must form B -> M -> S,
with two linear commits and 13 unique paths; the feature stays at M and main at S.
Actual Git identities and push facts are recorded by the separate status owners.
No feature ref, PR, tag, Release or asset is part of this delivery.

Fixed v0.9 remains the annotated object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, Release 370723421,
`v0.9 — Provider-Neutral Game Research`, published/non-prerelease/latest with
zero custom assets. Its target was verified from the tag object.

Task-wide budgets survive development reruns: API 64, TLS 96, TLS failures 16,
additional receipts 8, effects 9 under the explicit extensions, and reconciliation
8. Each suite still permits at most three effects. Per-case limits and
120/300/900-second deadlines are unchanged; Q2 has a 15-second cutoff.
A failed apply is not blindly repeated. Exit 0 requires every applicable gate;
exit 1 represents valid observed failure; exit 2 represents Invalid evidence.

Existing backend full pytest/CLI, frontend/WebExtension suites/builds, Windows
G17Y verifier, real DB/browser/live acceptance are **OMITTED — NOT PASSED**.
Their owners, dependencies, configuration and application composition are
unchanged. Preserved blobs do not renew their historical runtime acceptance.

## Custody and residual responsibility

Custodian: **Josh-Gamer**. New task-owned qualification/evidence roots are outside
all repositories/worktrees and the bundle. Raw originals and declared unsafe
controls use private 0700 directories/0600 files. Read-only bundle contents have
private non-writable modes. Evidence roots must not exist before public startup.
No raw state, plan, canary, request, log, certificate or key is uploaded.

Retain originals and unsafe controls for seven days after independent review.
A failure-related extension requires an explicit recorded custodian decision.
No background deletion is promised. No Terraform destroy or old-root cleanup is
authorized. Temporary cleanup requires completed owned termination first.

Original strict P0 and G-OBS-CLIENT remain blocked. P0-BB cannot close complete
L3, L4, real provisioning or hosted authentication. P1/P2/L4 do not inherit its
unknown-client allowance. The
[contract's remaining-work register](../../docs/auth0_synthetic_provider_secret_state_omission_proof_contract.md#9-remaining-work-register-dependencies-and-gates)
retains all responsibilities:

- P1 lifecycle/version 2/unchanged/refresh/import/legacy/alternate reads/retry and
  partial effects; P2 backend/spill/artifact/fault acceptance; L4 real credentials,
  custody and backend; W3 tenant/region/plan/domain/settings.
- The Resend whole-object external-owner exception remains unapproved.
  W4 -> W5 -> W6 -> W7 provider-only 6a -> W8 zero-user production readiness;
  only then separate BFF freeze/runtime -> React -> 6b.
- AuthDB-4/operator/MFA/lifecycle/audit/quota; Report History/Project Records
  PostgreSQL, canonical BYTEA/owner RLS; filesystem migration/cutover/rollback/
  export/delete; OpenCritic -> IsThereAnyDeal -> Gamalytic, each with separate
  method/legal/offline/live acceptance.
- Hosted secrets/TLS/observability/backup/PITR/restore and compatibility/formative
  Gates 1-6. Gate 1 remains Closed/Mixed-Narrow. Gate 2 remains mandatory,
  unapproved and unstarted, with at least three non-developer participants and
  four games. Gate 3 retains full security/data/browser/recovery/legal acceptance;
  Gate 4 independent visibility; Gate 5 exact release evidence; Gate 6 an
  independent executable Release contract.

Filesystem runtime remains 30/30; g16b0001 -> g16v0011 retains eleven revisions;
authentication retains 28 exports/five equality owners. Accepted foundations
remain uncomposed. Identity/normalizer/C1/A1/S1, transaction/replay/
credential-publication and ordinary OIDC one-code/at-most-one-token-POST/no-retry
are unchanged. Minimum/Preferred/Post-v1.0, language and hosted extension support
matrix are unchanged: Minimum needs at least one fully accepted new source,
Preferred three; zero requires rebaseline.

Inherited estimates remain gross 34-61/41-72, critical 14-24/16-27, parallel
20-37/25-45, auth 9-14/11-17, AuthDB-4 4-7, data 11-18, including managed PG/
recovery 13-22. No mechanical decrement, double counting or subtotal addition.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
