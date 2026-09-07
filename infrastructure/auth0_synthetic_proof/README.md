# P0-BB — Isolated Release-Binary Black-Box Omission Evidence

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
