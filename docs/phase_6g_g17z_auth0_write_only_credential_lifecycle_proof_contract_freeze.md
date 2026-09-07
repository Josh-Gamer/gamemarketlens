# Phase 6G-G17Z — Auth0 Write-Only Credential Lifecycle Proof Contract Freeze

Date: 2026-09-07. Class: **docs-only implementation / exact-contract freeze**.
Formal phase: **Phase 6G-G17Z**. Technical responsibility: **Proof-P1 / first
credential-lifecycle slice / C2–C4**. Proof-P1 is a responsibility cluster, not
a replacement phase system or G17T's P1 thin Auth0 profile selection code.

**Decision: Exact C2–C4 candidate ready for separate implementation approval,
subject to its unexecuted native acceptance gates.** Independent G17Z closure/
readiness review remains pending. No lifecycle implementation, provider execution
or new execution budget is approved here.

## 1. Starting authority and supplied independent closure

| Identity | Approved starting B / predecessor status | Predecessor material |
| --- | --- | --- |
| SHA | `c2027c154650cb9ae7214cdf1be12aceb98cdacc` | `4f5adcd449406489417554267068e391a70da815` |
| Title | `docs: record Auth0 proof closure correction push status` | `fix: close Auth0 proof budget and artifact recovery gaps` |
| Tree | `00b69746643ca8bfae9bc877bcff7e5ab217c219` | `a49cda0931f506d7009e7c09d4e10f9afe753028` |
| Sole parent | `4f5adcd449406489417554267068e391a70da815` | `707699b9d8b96a20781926b1c558c34499f0558d` |
| Scope | Two existing status paths, +163/-2 | Ten existing material paths, +1316/-122 |

Predecessor aggregate: two linear commits, twelve existing paths, +1479/-124,
zero new files. Current governing contract blob:
`dde103671cbb15d086b388383a31e4f54541162e`; implementation README blob:
`f03d511c82ec2369a813a722c9d8cb6ed7a65917`; AGENTS blob:
`8d705e96d320b60a599c58ea47ee2f1526b7af57`; all mode100644.
Native fresh fetch, main/origin/main/FETCH_HEAD, direct remote and GitHub agreed
on B's SHA/title/tree/sole-parent. Actual registration enumerated 28 worktrees;
all 28 native status reads were clean, with unique branch ownership and no
operation/lock conflict. Two Linux worktree reads required exact command-scoped
safe.directory recognition by Windows Git; no persistent configuration changed.

All-ref commit/branch and tracked-document searches, direct remote ref search
and GitHub branch/PR searches found no conflicting G17Z occupation. Earlier text
saying no G17Z was assigned is historical, not occupation or a veto. This approval
selects local-only `codex/phase-6g-g17z-auth0-credential-lifecycle-contract`.
No old P0-BB commit is renamed or retrospectively assigned G17Z.

The following is the **user-supplied independent conclusion**, accepted as supplied:

> Pass — P0-BB bounded closure accepted after the F1/F2 correction,
> within p0_isolated_blackbox_v1.
>
> The crash-safe budget-admission and retained writable-artifact
> coverage findings are closed within the reviewed correction scope.

That review checked current GitHub identity, two-commit ancestry/scope, F1/F2
source, regressions, contract revisions and execution records. It did not rerun
local worktree/Git preflight, 55 tests, Linux/provider/Terraform/TLS/native proof
or private ledger/artifact inspection. Acceptance is bounded source/contract
consistency plus repository-recorded native evidence, not web-side re-execution.
This task performs its own Git/text/source reads. The user confirmed predecessor
additional approvals; no screenshots or private session logs are requested.

| Historical layer | Preserved facts, never merged into a new result |
| --- | --- |
| Original P0-BB | Fourteen runs: twelve Invalid/2, two exit0; historical 41 tests, 45.872-second acceptance, old 9/9 effects consumed |
| F1/F2 correction | 55 tests; sole complete Q0–Q4 exit0 in 47.168 seconds; received6, TLS5, TLS failures4, effects3; additional/reconciliation0, plugin connections21; verified_complete, reservation0, required-budget unknowns empty |
| Correction metadata | 351 entries = 195 input-identity checks + 156 output/outer records; one predeclared Q3 positive match; zero normal-output matches. Not 351 zero-leak output checks |

F1/F2 remain bounded closed. Strict P0/G-OBS-CLIENT remains blocked; complete
L3/L4, real provisioning and hosted authentication remain unclosed. Old grants
and runs are preserved, never reset or reused as new capacity.

Material owns exactly this new document and append-only relationships in
[the master proof contract](auth0_synthetic_provider_secret_state_omission_proof_contract.md)
and [AGENTS](../AGENTS.md); their original bytes remain exact prefixes.
Implementation README/runtime/tests/HCL/lock and both status documents are
unchanged by material M. Only after its push/readback may S update
PROJECT_HANDOFF.md and docs/history/milestone_history.md. Aggregate: five
Markdown paths, one new and four existing. No runtime/fixture/grant/evidence root,
package/listener/trust material/provider resource is created here.

## 2. Pinned source basis and current seams

Public source reads: **2026-09-07**. Terraform **1.15.9**, commit
`87488977e32a400445e0c0b4d95c0713a5eee941`; auth0/auth0 **1.56.0**, commit
`573bb7646fdcd2b4bb19064c36ae5622dfe0e876`. Source reasoning predicts behavior;
it is not test execution or native omission evidence. No mutable latest source
replaces these pins. The requested versioned HashiCorp write-only page could not
be retrieved by the web reader; pinned engine/provider sources below govern.
Generic write-only documentation cannot establish Auth0-specific semantics.

| Source | Actual inspected basis and limit |
| --- | --- |
| [Credentials schema](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_credentials_schema.go) | client_secret_wo is optional/sensitive/WriteOnly, conflicts with ordinary secret and alternate methods; paired positive integer version has RequiredWith and is persistable |
| [Credentials operations](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_credentials.go) | createClientCredentials: selected-fields existence GET, method update, secret update, full read. updateClientCredentials: selected-fields GET, separately guarded method/secret updates, full read. updateSecret reads GetRawConfig().GetAttr("client_secret_wo") only for IsNewResource or HasChange("client_secret_wo_version"); updateTokenEndpointAuthMethod returns without PATCH if authentication_method is unchanged |
| [Flatten](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/flatten.go) | flattenClientCredentials retains a positive GetOk version; otherwise it sets ordinary client_secret from the response. Marked reads do not prove clearing an old ordinary field. Managed flattenClient has no client_secret assignment; computed-field hazards remain separate |
| [Client resource](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource.go) | createClient calls API.Create then readClient; readClient performs a full ID GET. Unconfigured credential/token-vault/signed-request blocks remain absent/unchanged; no list or alternate read is needed |
| [Actual tests](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_credentials_test.go#L1142) | TestAccClientCredentialsWriteOnlySecret checks v1/v2 markers and absence of both secret attributes. Its non_interactive/post/literal-input fixture differs from this regular_web/basic/ephemeral fixture; it does not prove C3/C4 or ALL. resource_credentials_internal_test.go had no write-only-specific test. Reading these tests is not a pass |
| [Dependencies](https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/go.mod) | This resource uses go-auth0 v1.48.0 and terraform-plugin-sdk/v2 v2.40.1. go-auth0/v3 v3.3.0 is also present but is not this resource's serialization path |
| [SDK1 client](https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/client.go), [request](https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/management_request.go) | v1.48.0 resolves to this commit. Create/Read/Update use POST/GET/PATCH clients; Update calls CleanForPatch. NewRequest JSON-encodes bodies; GET has none. IncludeFields gives fields=client_id/include_fields=true. ClientSecret and TokenEndpointAuthMethod serialize independently |
| [SDK2 protocol](https://github.com/hashicorp/terraform-plugin-sdk/blob/e6c7dc42a51abcaf5b709a98720ba13ba0082021/helper/schema/grpc_provider.go) | v2.40.1 resolves to this commit. ReadResource/PlanResourceChange/ApplyResourceChange null write-only attributes; raw config still supplies apply input. JSON-marshaled private metadata is still scanned; ordinary secret is distinct |
| [TF plan](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/context_plan.go), [plan instance](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/node_resource_plan_instance.go) | Refresh is explicit; refreshOnlyPlan requires no resource changes. Non-null ephemeral inputs enter ApplyTimeVariables, not saved VariableValues. No-drift refresh is non-applyable but not erroneous |
| [TF apply](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/context_apply.go), [diff graph](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/transform_diff.go), [apply instance](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/node_resource_apply_instance.go) | Saved no-op plans can be applied; ephemeral values must be resupplied. NoOp without conditions adds no update and returns before provider apply. Saved apply does not perform a new refresh |
| [Plan graph](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/graph_builder_plan.go), [references](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/transform_reference.go) | The credentials client_id reference creates a dependency on the managed client. The server observes two identical full GETs, without client-internal attribution |
| [Local apply](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/backend/local/backend_apply.go), [paths](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/backend/local/backend.go), [filesystem state](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/states/statemgr/filesystem.go) | Saved apply writes final state. Locking can create an empty shell. Default backup is terraform.tfstate.backup, replaced when differing state is written; equal state may be rewritten without new serial/backup |
| [Plan writer](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/plans/planfile/writer.go), [JSON plan](https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/command/jsonplan/plan.go) | Plans contain tfplan/tfstate/tfstate-prev/config. Empty resource_changes is omitted in JSON; this is not a missing plan/embedded-state exemption |

At B, six runtime owners, both tests, fresh_basic HCL/lock and latest correction
README were inspected. Existing actual interfaces impose these future changes:

| Current seam | Required explicit evolution |
| --- | --- |
| parse_cli accepts only fresh-basic-blackbox, returning bundle/evidence; PROFILE/SUITE/CASE_IDS/COMMANDS closed | New suite/commands are currently rejected; add fixed dispatch, not a fictional working CLI |
| source_inventory requires exactly eleven files including README | Explicitly extend to thirteen for two new fixtures; distinguish executable/test identities from later non-executable acceptance text |
| BASELINE707699b9..., correction grant/path, one-suite reserve guard | New independent source-owned mapping; no reset/reuse of consumed old grant |
| Private FIFO worker packet, engine cwd/env and run_proof readiness/finalization | Update both ends consistently for stage identity; no caller command/env/URL/cwd/grant |
| SyntheticAPI six ROUTES/three effects | Add one closed LC machine, keeping old six-request semantics |
| inspect_engine_document expects two creates; command captures unqualified | Stage-qualified semantics/captures/snapshots and continuing state are required |
| Scanner/registry/persistent tmp/shm/exact mirror already exist | Reuse; add checkpoint controls, never a second scanner/observer |
| Two tests own correction regressions; run_proof owns Q0–Q4 | Preserve old tests and add new contract/native compatibility gates |

## 3. Evidence profile and single state graph

New profile: **credential_lifecycle_c2_c4_blackbox_v1**.
New suite: **credential-lifecycle-c2-c4-blackbox**. Historical
p0_isolated_blackbox_v1/fresh-basic-blackbox retains its original scope/schemas/
commands. New results are not original P0-BB or complete Proof-P1.

Select actual official binaries, fixed synthetic API, complete server requests/
effects, engine state/plan/ALL, capture/isolation/budget and owned termination.
This is C2–C4's explicit choice, not a blanket inherited exemption. Exact Go
getConn/dispatch counts, retry causal trees and unavailable client observers are
not required. Existing narrow owned syscall/IPC/lifetime tracing remains
qualified and disclosed as scheduling-affecting; no new instrumentation.

First run fresh compatibility Q0-peer/Q0 -> Q3 -> Q4 server_sequence,
capture_loss, lifetime_overflow, stubborn -> Q2 -> Q1, exactly the current order.
Q0/Q3/Q4 remain no-provider; Q2 remains certificate rejection; Q1 uses unchanged
fresh_basic HCL/lock and ten commands. This checks shared new source, without
reopening predecessor closure, and is paid from the new suite grant.

Then one new **LC** namespace/service object follows only this linear graph:

```text
LC0 absent engine resource state / absent service client / new G,T,V1,D,V2
 -> LC1 bootstrap: marker1,V1; create client and credentials
 -> LC2 same: marker1,V1; refreshed no-op plan + saved apply
 -> LC3 diagnostic: marker1,D; refreshed no-op plan ONLY
 -> LC4 refresh-v1: restore V1 input, marker1; refresh-only plan + saved apply
 -> LC5 advance: marker2,V2; refreshed update plan + saved apply
 -> LC6 refresh-v2: marker2,V2; refresh-only plan + saved apply
 -> seal / namespace termination / canonical final scan / settlement
```

LC0 is a precondition, not another engine command. LC3's plan is sealed **never
consumable**; LC4 starts from unchanged live v1 state. Input restoration alone
has no effect. No version rollback, state restore/rewrite/import, second client
or hidden reapply occurs. Immutable snapshots are observations, never state inputs.

G=generated initial secret, T=static provisioning token, V1=login v1,
D=same-marker changed-value diagnostic, V2=login v2. Generate all five distinct
high-entropy synthetic ASCII values before LC1 using the existing 24-random-byte
channel construction. Keep all five detectors throughout LC, plus all separate
compatibility/control values in the aggregate detector inventory. No old private
P0-BB/correction input is read.

Excluded: C5 missing/null/empty; ordinary-secret hazardous diagnostics; import/
legacy; alternate datasources; computed signing/encryption risks; deliberate
429/5xx/response-loss/partial-update/retry/redirect faults; M2M token acquisition;
backend/spill; real Auth0 or S1 operations rotation. Their matrix owners remain.

## 4. Future fixture, commands and input bindings

These are **future fixed argv**, not executed or currently CLI-admitted commands.
The future public invocation, from repository root, has exactly three flags:

```text
<qualified-python> -I infrastructure/auth0_synthetic_proof/run_proof.py --suite credential-lifecycle-c2-c4-blackbox --bundle-root <qualified-absolute-readonly-root> --evidence-root <new-absolute-owned-root>
```

No arbitrary URL/command/cwd/env/executable/case/grant, skip/resume/reset/retry or
timeout selector. Reuse authenticated bundle inputs after actual identity checks;
no package acquisition/install/rebuild is assumed or authorized here.

New cases/credential_lifecycle/main.tf is exactly fresh_basic's two-resource
configuration/provider settings except one ordinary numeric `credential_version`
variable, no default, validation accepting exactly1 or2, and
client_secret_wo_version=var.credential_version. New lock is byte-identical to
existing authenticated linux_amd64 lock. Old fixture/lock stay byte-identical.
No new backend/output/module/provisioner/Action/condition/ignore_changes or other
resource field. No HCL/fixture is generated in G17Z.

All LC children use **/toolchain/bin/terraform**, cwd **/evidence/outputs/work**,
same live state/TF_DATA_DIR throughout. Rebuild environment from zero, exactly:

| Keys | Values |
| --- | --- |
| PATH / HOME / TMPDIR | /toolchain/bin / /evidence/outputs/home / /evidence/outputs/tmp |
| LANG / TF_IN_AUTOMATION / TF_INPUT / CHECKPOINT_DISABLE | C.UTF-8 / 1 / 0 / 1 |
| TF_CLI_CONFIG_FILE / TF_DATA_DIR | /evidence/inputs/terraform.rc / /evidence/outputs/tfdata |
| SSL_CERT_FILE / SSL_CERT_DIR | /evidence/inputs/ca.pem / /evidence/inputs/empty-cert-dir |
| TF_VAR_domain | 127.0.0.1:<held namespace port>, fixed throughout LC |
| TF_VAR_provisioning_token | T unchanged |
| TF_VAR_login_secret | V1 for LC1/LC2/LC4; D for LC3; V2 for LC5/LC6 |
| TF_VAR_credential_version | ASCII1 for LC1–LC4, ASCII2 for LC5/LC6 |

Q1/Q2 keep original environment, without credential_version; Q2 uses untrusted
CA. Reject inherited TF_VAR/TF_CLI_ARGS/AUTH0/cloud/proxy/TF_LOG/reattach names
without logging values. Never write secrets to argv/tracked HCL/tfvars/root output.

Each row is the literal suffix after the executable. Execute rows in order:

| Stage / command_id | Exact argv suffix | Exit |
| --- | --- | --- |
| LC1 version | version -json | 0 |
| LC1 fmt | fmt -check -no-color main.tf | 0 |
| LC1 init | init -backend=false -input=false -lockfile=readonly -no-color | 0 |
| LC1 validate | validate -no-color | 0 |
| LC1 schema | providers schema -json | 0 |
| LC1 plan | plan -input=false -no-color -parallelism=1 -refresh=false -detailed-exitcode -out=lc1-bootstrap.tfplan | 2 |
| LC1 show_plan | show -json lc1-bootstrap.tfplan | 0 |
| LC1 apply | apply -input=false -no-color -parallelism=1 lc1-bootstrap.tfplan | 0 |
| LC1 show_state | show -json terraform.tfstate | 0 |
| LC1 output | output -json | 0 |
| LC2 plan | plan -input=false -no-color -parallelism=1 -refresh=true -detailed-exitcode -out=lc2-same.tfplan | 0 |
| LC2 show_plan | show -json lc2-same.tfplan | 0 |
| LC2 apply | apply -input=false -no-color -parallelism=1 lc2-same.tfplan | 0 |
| LC2 show_state | show -json terraform.tfstate | 0 |
| LC2 output | output -json | 0 |
| LC3 plan | plan -input=false -no-color -parallelism=1 -refresh=true -detailed-exitcode -out=lc3-diagnostic.tfplan | 0 |
| LC3 show_plan | show -json lc3-diagnostic.tfplan | 0 |
| LC3 show_state | show -json terraform.tfstate | 0 |
| LC3 output | output -json | 0 |
| LC4 plan | plan -input=false -no-color -parallelism=1 -refresh-only -refresh=true -detailed-exitcode -out=lc4-refresh-v1.tfplan | 0 |
| LC4 show_plan | show -json lc4-refresh-v1.tfplan | 0 |
| LC4 apply | apply -input=false -no-color -parallelism=1 lc4-refresh-v1.tfplan | 0 |
| LC4 show_state | show -json terraform.tfstate | 0 |
| LC4 output | output -json | 0 |
| LC5 plan | plan -input=false -no-color -parallelism=1 -refresh=true -detailed-exitcode -out=lc5-advance.tfplan | 2 |
| LC5 show_plan | show -json lc5-advance.tfplan | 0 |
| LC5 apply | apply -input=false -no-color -parallelism=1 lc5-advance.tfplan | 0 |
| LC5 show_state | show -json terraform.tfstate | 0 |
| LC5 output | output -json | 0 |
| LC6 plan | plan -input=false -no-color -parallelism=1 -refresh-only -refresh=true -detailed-exitcode -out=lc6-refresh-v2.tfplan | 0 |
| LC6 show_plan | show -json lc6-refresh-v2.tfplan | 0 |
| LC6 apply | apply -input=false -no-color -parallelism=1 lc6-refresh-v2.tfplan | 0 |
| LC6 show_state | show -json terraform.tfstate | 0 |
| LC6 output | output -json | 0 |

34 LC engine commands; compatibility has at most20. Q1/Q2 use existing ten-command
list with initial.tfplan, plan2/Q1 apply0/Q2 apply1 specifically for certificate
rejection before15 seconds. Q2 show_state/output run exactly if valid state exists
after failure, otherwise explicit not_started/absence. No LC command is optional.
No shell, direct apply, auto-approve, retry or implicit refresh choice.

Before each saved apply bind plan SHA/size/stage, embedded HCL/lock/config,
marker/domain, starting live lineage/serial/hash and private input identity.
Re-supply T and the same stage secret via ephemeral environment. Terraform allows
different non-null ephemeral apply values; this harness deliberately requires
its own plan/apply value identity. Non-ephemeral marker/domain must match the plan.
No plan is consumed twice; LC3 is never consumed. Tampering/stale state/input
mismatch rejects admission.

## 5. Exact service, state and effect expectations

Common authority: held private-loopback HTTPS, task CA, HTTP/1.1, exact Bearer T,
bounded Content-Length and JSON. Preserve the existing finite header set: host,
user-agent, accept, accept-encoding, authorization, content-type, content-length,
auth0-client, connection. Names are case-insensitive; duplicate authorities or
malformed framing fail. Nonempty bodies require application/json; GET has no
body. No redirect/token/list/delete route. Selected query allows only the two
permutations of fields=client_id/include_fields=true, without duplicates; FULL
has no query. Object key ordering/whitespace is immaterial; typed values are exact.

| Symbol | Exact method / route / body | Response / durable effect |
| --- | --- | --- |
| CREATE | POST /api/v2/clients; exactly name=gmi-synthetic-client, app_type=regular_web, is_first_party=true, oidc_conformant=true, grant_types=[authorization_code], jwt_configuration={alg:RS256}, token_endpoint_auth_method=client_secret_post | 201; canonical client adds client_id=gmi-synthetic-client and client_secret=G. Allocate one client; effect1 |
| FULL | GET /api/v2/clients/gmi-synthetic-client, no query/body | 200 canonical current client/method/secret; zero effects |
| SELECT | GET same ID, fields=client_id/include_fields=true, no body | 200 exactly {client_id:gmi-synthetic-client}; zero effects |
| METHOD | PATCH same ID, no query, exactly {token_endpoint_auth_method:client_secret_basic} | 200 canonical client; post->basic; effect2 |
| SECRET1 | PATCH same ID, no query, exactly {client_secret:V1} | 200 canonical client; G->V1, basic unchanged; effect3 |
| SECRET2 | PATCH same ID, no query, exactly {client_secret:V2} | 200 canonical client; V1->V2, basic unchanged; effect4 |

Canonical response contains only CREATE fields plus client_id/client_secret;
no signing/encryption/token-vault/signed-request/alternate credential variants.
Each effect is admitted only in its fixed transition and durably recorded before
acknowledgment. Preserve old G/V1 effect originals. Unknown mutation is denied,
not performed as a diagnostic. Response status or successful reap never resolves
an unobserved effect. Raw wire/effect custody is separate from engine output.

| Stage | Starting engine/service; input | Plan actions / HTTP / exit | Saved apply HTTP / effects / exit | End |
| --- | --- | --- | --- | --- |
| LC1 | No resources/client; marker1,V1 | -refresh=false, two creates, zero HTTP, exit2 | CREATE->FULL->SELECT->METHOD->SECRET1->FULL; six HTTP/three effects/exit0 | Two instances, same ID gmi-synthetic-client; marker1/basic; service V1/basic |
| LC2 | LC1 v1 state/service; marker1,V1 | Normal refresh FULL,FULL; two no-ops; exit0 | Empty sequence/zero/exit0 | Same resources/marker1/serviceV1 |
| LC3 | LC2 v1 state/service; marker1,D | Normal refresh FULL,FULL; two no-ops; exit0 | **No apply**, zero effects | Live state unchanged; serviceV1; plan never consumable |
| LC4 | LC3 live v1; marker1,V1 | Refresh-only FULL,FULL; no resource changes/drift; exit0 | Empty sequence/zero/exit0 | Marker1/serviceV1 preserved |
| LC5 | LC4 v1; marker2,V2 | Normal refresh FULL,FULL returning V1; client no-op, credentials update1->2; exit2 | SELECT->SECRET2->FULL; three HTTP/one effect/exit0; **no METHOD** | Same IDs, marker2/basic/serviceV2 |
| LC6 | LC5 v2; marker2,V2 | Refresh-only FULL,FULL; no resource changes/drift; exit0 | Empty sequence/zero/exit0 | Marker2/serviceV2 preserved |

All other command windows have empty HTTP/effect sequences. Normal-plan JSON
has two resource changes: create/create, no-op/no-op or no-op/update as above.
Refresh-only resource_changes is absent or empty according to its empty source
change list; verify two resources/marker in refreshed prior state, not invented
update actions. Plans are complete, not errored, without deferred changes,
outputs, import, replacement or unapproved drift.

The client_id reference orders the managed-client node before its credentials
node in the plan graph. Both emit identical FULL requests; the server accepts
exactly FULL,FULL and does not assign receipts to unobserved Go/resource identities.
There is no arbitrary order/count wildcard. CREATE/read and SELECT/update/read
chains are source-ordered; barriers prohibit movement across command windows.

LC source expectation: **19 HTTP / 4 effects**, comprising 6 bootstrap +2 same
+2 diagnostic +2 refresh-v1 +(2 plan +3 apply) advance +2 refresh-v2.
Compatibility adds Q1's6/3, Q2 zero HTTP/effects; whole suite **25/7**. These are
source-derived expectations, never observed results. TLS depends on connection
reuse; count independently, not from HTTP totals or old execution.

C3 establishes that the unchanged marker produces no planned secret update;
no diff cannot prove D equals remote V1. Plan-only answers that objective, so
LC3 apply is forbidden. C2 is counter-driven replacement, not real S1 rotation.
C4 checks marked read exclusion at both versions; zero mutation does not mean
no state-file writes. Persistable marker never permits secret persistence, and
new-secret omission does not prove historical-secret erasure.

## 6. Multi-checkpoint artifacts and input custody

Reuse master Section4 **ALL**, formats and omission/control axes. Scan originals
before redaction; input identity and output omission metadata remain distinct.
Each command has checkpoint ID <LC1..LC6>_<command_id>, unique captures at
outputs/capture/<LC>/<command_id>.stdout/.stderr and outer immutable snapshot
checkpoints/<checkpoint_id>. LC0 seals starting state/backup/plans absent.
No capture/plan is overwritten; each next command requires prior sealing/scan.

run_proof owns snapshots outside the LC case root mounted as /evidence, beyond
later engine writes. At each barrier: close command admission; require engine
exit/descendant reap, complete capture/server window; drain/close connections and
join request threads; freeze producer journal lengths/final sequence; exclusively
copy regular originals, compare source/copy hash/size before and after, fsync
files/directories and publish a sealed manifest; scan; then release only the
next fixed window. Do not reset service/counters/lineage/grant. Listener stays
held; out-of-window arrivals are recorded and stop the suite. Final full seals
and canonical post-namespace scans remain required after all intermediate copies.

Snapshot every retained regular file in work/home/tfdata/tmp/shm, complete
captures and frozen journal prefixes, with directory and absence inventory.
Exclude only outer snapshots from recursive copying. Record the existing mirror
link's exact target/hash as metadata, without dereferencing the binary or creating
snapshot symlinks. The live link retains its exact authenticated exception.
Every other link/hardlink/mount/ownership/mode/race/copy/format gap is Invalid.
Snapshots are never restored into live state or edited to remove fields.

| Surface/stage | Required presence and exact treatment |
| --- | --- |
| LC1 initialization | New HCL/lock, init metadata, version/schema/validate/fmt captures. Local locking can create a zero-byte state shell before apply: retain/label it separately, never a valid successful-resource state |
| Each plan | Unique saved plan, plan captures and show_plan JSON; inspect ZIP/tfplan/tfstate/tfstate-prev/config/module/lock, protobuf/DynamicValue/MessagePack/private data. Missing required member or unknown format is Invalid |
| LC1 apply | Required valid current TF-STATE v4 with two instances/marker1, apply/show_state/output captures; output JSON exactly {}. Fresh first write need not create a backup |
| LC2/LC3 | Required v1 current state, both plans/captures. LC3 has no apply capture or consumed-plan record; its refresh does not persist a new live resource state |
| LC4 | Required v1 refresh plan/apply/current state/captures; inspect actual pre/post bytes/lineage/serial/backup. Equal state needs no new backup/serial |
| LC5 | Plan embedded previous/current state is v1, planned marker2; apply requires marker2 current state and backup of engine pre-apply v1 because resource state differs. Snapshot any earlier backup before replacement |
| LC6 | Required v2 refresh plan/apply/current state; retain/scan existing LC5 v1 backup even if unchanged; no historical-erasure claim |
| Every boundary and failure | Inventory current/previous/backup/history, .terraform/TF_DATA_DIR, HOME/cache, persistent tmp/shm, captures/diagnostics, lock-info, errored.tfstate, crash and every unexpected file; explicit optional absences; never silently discard unexpected files |

Lineage is engine-generated and constant after bootstrap. Record serials rather
than hard-code historical numbers; differing persisted state advances per the
pinned writer, equal state can keep serial. No manual deletion/normalization/
scrubbing/serial fabrication/handwritten successful state. A normal recovery,
crash or deferred artifact stops this candidate, not a new fault experiment.
Scan G/T/V1/D/V2 in all LC outputs, including old-only backups/embedded state.

Producer-declared inputs extend with this closed LC vocabulary:

- Existing hosts, resolv.conf, isolation.json, synthetic-inputs.json, terraform.rc,
  empty-cert-dir, endpoint.json and six named CA/leaf certificate/key files.
  Synthetic input keys are exactly token, initial_secret, login_v1,
  same_marker_changed, login_v2; each input is written once.
- Fixed inputs/checkpoints/<checkpoint_id>/input-binding.json,
  <command_id>-process.json and <command_id>-ipc-lifetime.json, written by current
  worker/supervisor roles; private channel/hash binding, no public value.
- Server-only request-N.http and response-N.http, N1..31 within LC ingress cap;
  responses bind actual emitted status/body. Existing effect-N.json extends
  exactly through4, preserving canonical service state at each effect. Immutable
  custody; events expose only shape/size/hash/channel/transition references.
- Q0/Q3/Q4 retain their existing finite helper/corpus paths. Add only the named
  lifecycle controls in Section9, predeclared unsafe before creation.

Registration binds producer/path/type/hash/size/stage before the operation or
atomically with a known helper/server output. It cannot relabel an engine file
as legal input after discovery. Unknown addition, changed bytes or wrong producer
invalidates. Check identity at barriers and again outside the namespace. Engine
copies of HCL/config remain ALL outputs. Input metadata is never omission Pass.

Persistent outputs/tmp and outputs/shm continue backing absolute /tmp and
/dev/shm with Q0 inode/mode checks. Preserve abnormal originals and scan canonical
files once per actual path, never deduplicate distinct equal-hash files. No claim
of all-memory scanning, recovering deleted files, secure erase or arbitrary
unknown-encoding coverage.

## 7. Finite future ceilings and failure semantics

These are **project-selected future ceilings**, not authorization or observation.
G17Z package/native/API/TLS/effects authority is **0**. Future first acceptance
admits one suite, paying compatibility and LC. Planned applies are not retries.

| Stage/group | Expected HTTP/effects | Received cap | TLS accepts/failures cap | Effects cap | Additional cap | Reconciliation | Plugin connections |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q0/Q3/Q4 | 0/0 | 0 | 0/0 | 0 | 0 | 0 | Within compatibility64, Q0 exact probe |
| Q2 | 0/0 | 16 | 24/8 | 0 | 3 | 0 | Within compatibility64 |
| Q1 | 6/3 | 16 | 24/8 | 3 | 3 | 0 | Within compatibility64 |
| Compatibility group | 6/3 | 64 | 96/16 | 3 | 8 | 0 | 64 |
| LC1 | 6/3 | 8 | 12/2 | 3 | 2 | 0 | 80 |
| LC2 | 2/0 | 4 | 4/2 | 0 | 2 | 0 | 40 |
| LC3 | 2/0 | 4 | 4/2 | 0 | 2 | 0 | 32 |
| LC4 | 2/0 | 4 | 4/2 | 0 | 2 | 0 | 40 |
| LC5 | 5/1 | 7 | 10/2 | 1 | 2 | 0 | 40 |
| LC6 | 2/0 | 4 | 4/2 | 0 | 2 | 0 | 40 |
| LC group | 19/4 | 31 | 38/12 | 4 | 12 | 0 | 272 |
| Entire grant | **25/7** | **95** | **134/28** | **7** | **20** | **0** | **336** |

Compatibility retains existing group bounds, except zero network reconciliation
because no command implements it. LC stage ingress=expected+2 shutdown arrivals;
TLS cap=2*stage HTTP expectation to bound reuse variation; trusted-failure cap2
retains shutdown accounting. Any extra HTTP or trusted TLS failure stops normal
acceptance immediately even below cap. Q2 requires at least one real certificate
failure, zero HTTP/effects, exact cutoff; no exact client retry/TLS count is guessed.
All excess arrivals after admission closes still count. Capacity never permits
an extra route/mutation or new fault program. Lower stage/command/group cap wins.

Separate plan/apply charges: LC1 0/6; LC2/LC4/LC6 2/0; LC3 plan2 only; LC5 2/3.
Every other engine window admits zero HTTP/effects. Nonzero-request command
windows have expected+2 ingress ceiling subordinate to stage cap; zero-request
windows admit none. Trusted stage TLS cap does not claim client dials. At most
four concurrent plugin sockets/eight connections per command; LC272=34*8,
compatibility64 includes its probe. Private DNS classifications stay separate
from plugin IPC and do not imply server receipts.

| Resource | Frozen bound / basis |
| --- | --- |
| Command/stage/suite | 120 seconds per engine command; 300 per LC stage including snapshots/scans; existing900 compatibility; 3000 total=900+6*300+300 finalization. Q2 apply cutoff15 |
| Stop/reap/probes | TERM2 seconds, namespace kill/reap5, join all threads; probes5 each/30 total; incomplete lifetime is Invalid |
| Service | Existing readiness/handshake/header/idle bounds3 seconds, body/write5; 16 concurrent connections/active threads; parallelism1 |
| Wire/IPC events | Body64 KiB, headers16 KiB, bootstrap packet64 KiB, journal event4096 bytes; complete framing/counts, no truncation |
| Capture/artifact | Each stdout/stderr8 MiB per command; ordinary file16 MiB, state32 MiB, plan32 MiB compressed/64 MiB expanded; ZIP128 entries |
| Decoder | Depth32, 100000 nodes, 4 MiB scalar, pinned ZIP/JSON/protobuf/MessagePack and bounded two-layer encodings |
| Retained size | LC stage128 MiB including its snapshots; LC inputs128 MiB/4096 entries/16 MiB each; compatibility512 MiB; whole suite1536 MiB=512+6*128+256 outer/input/final records. Copies count; lower total cap wins |
| Scanner | 30 seconds/artifact, 120 total per LC stage across command barriers; final canonical LC pass120 within finalization. Do not reset scan time per command |

Bounds do not promise every individual maximum can coexist. Over-limit evidence
is Invalid, never a reason for adaptive limits. No new unobservable internal-client
measurement is a gate. Expected counts and future observed fields stay separate.

Required identity/readiness/server/effect/capture/snapshot/scanner/count/lifetime
records must be complete. attempted/retries/redirects and the existing thirteen
client-stage counters remain null/not_observed_by_design after provider execution;
client_gate=not_claimed. Retain meanings/uncertainty propagation from master
Section7; do not substitute server/TLS/syscall values. Missing required fields are
Invalid. This exception applies only to unclaimed client fields in this profile.

- **Pass/exit0:** all fixed compatibility controls and LC1–LC6; complete omission/
  semantics/artifacts/seals/actual budgets/termination, no required unknowns.
- **Valid Fail/exit1:** complete evidence proves a normal leak or known semantic
  deviation. Stop, preserve it; later commands are not_started, not passed.
- **Invalid/exit2:** missing/unknown count/effect, malformed/missing/truncated/
  over-limit artifact, identity/ordering/admission gap, snapshot/capture/journal
  loss, deadline/persistence/reap failure. Invalid takes precedence; retain any
  known leak too. No normal leak can become a control.

Only predeclared no-provider Q3/Q4 may have expected Invalid child outcomes and
outer Pass. LC3 is a normal no-op, not an expected error. Close admission on any
unexpected provider error/request/mutation; terminate/reap namespace and retain
originals. Distinguish applied/not-applied/unknown. No failed apply replay,
rebootstrap/counter advance/destroy/new case/network reconciliation. Zero
reconciliation budget allows only offline journals/state comparisons, not GET.
Unexpected failure quarantines; successful reap alone never releases reservation.

## 8. Grant and closed schema/interface evolution

Reuse BudgetLedger's stable flock inode, exclusive pending file, full write/
flush/fsync, atomic replacement, directory fsync, durable in_flight reservation,
observed counts/conservative consumption/unknown totals/quarantine and complete
final-evidence reconciliation. Preserve F1/F2. Add only this finite mapping:

| Public suite | Profile / fixed grant |
| --- | --- |
| fresh-basic-blackbox | p0_isolated_blackbox_v1/current v2 records; unchanged p0bb-budget-artifact-closure-correction-20260907, BASELINE707699b9... and existing home-derived ledger; consumed, no reinitialization |
| credential-lifecycle-c2-c4-blackbox | credential_lifecycle_c2_c4_blackbox_v1; fixed new credential-lifecycle-c2-c4-first-native-v1; pwd-resolved home/gmi-auth0-credential-lifecycle-c2-c4-v1/native-budget.json, siblings native-budget.lock/native-budget.pending |

New baseline is the exact pushed-main SHA explicitly named in later implementation
approval, frozen as a source literal before execution. Approval binds this G17Z
contract identity and exact implementation sources; not caller-supplied or moving
main. This binding rule does not invent a future SHA or grant approval. Custodian
initializes once only under separate authorization; CLI/missing ledger never
creates credit; self-asserted hash is identity, not authorization.

Before any namespace, persist grant/profile/suite/baseline/contract blob/run ID,
thirteen source hashes/bundle hash/evidence root, full Section7 reservation,
observed counts/conservative consumption/required unknown totals. Persist each
command's admission and completed counts/snapshot binding. Exactly one admitted
suite, even after verified_complete. No reading/migrating old grants, deleting
runs, moving capacity or changing roots/processes to gain balance.

Only durable final run/summary/checkpoint manifests/registry, producer-original
reconciliation and exact counts permit success settlement to reservation0/exact
consumption. Unexpected failure retains reservation/unknowns/blocked state;
failed finalization leaves prior in-flight/pending/quarantine to refuse readmission.
No resume/repair API. Future custody: Josh-Gamer; roots outside repositories and
bundle; private0700 directories/0600 originals; seven days after independent
review, extensions require explicit custodian decision. No upload, automatic
background deletion, old cleanup or destroy. No retention is created today.

New records reuse current field meanings and strict validators. Unknown/duplicate
keys, bool-as-int, nonfinite values, arbitrary paths and cross-profile identity
are rejected. Closed selected additions:

| Record/interface | Exact delta and owner |
| --- | --- |
| SuiteContract / parse_cli | contract.py immutable map of two literals; returns selected contract plus bundle/evidence; update all callers/tests. Legacy commands/grant/schemas preserved |
| Private packet | Legacy seven keys remain. New profile adds suite,evidence_profile,checkpoint_id. case_id admits Q0..Q4 or LC. LC case worker internally owns stages; engine packet may name only its active fixed stage/command. No external arbitrary stage/argv/env |
| Observation | gmi_auth0_synthetic_observation_v3 = v2 keys plus checkpoint_id; null for group/control records, fixed LC command ID for engine windows. Same producer/kind/counter/sequence meanings; no client producer |
| Run | gmi_auth0_credential_lifecycle_run_v1 = v2 run keys plus grant_binding,checkpoint_ids,checkpoint_manifests; case_ids=[Q0,Q1,Q2,Q3,Q4,LC]; checkpoint_ids=LC0 plus exact34 command IDs |
| Summary | gmi_auth0_credential_lifecycle_summary_v1 = v2 summary keys plus lifecycle_checkpoints,grant_status; cases Q0..Q4/LC; lifecycle_checkpoints LC1..LC6. Count LC once, not parent plus children |
| Checkpoint | gmi_auth0_credential_lifecycle_checkpoint_v1 keys: schema,run_id,evidence_profile,case_id,checkpoint_id,predecessor_manifest_sha256,source_hashes,bundle_manifest_sha256,fixture_hashes,input_binding,starting_state,ending_state,service_before,service_after,commands,artifacts,producer_windows,counts,uncertainty,validity,omission,sealed. LC0 predecessor null; sealed=true required to advance |
| State binding | Exactly exists,format,sha256,bytes,lineage,serial,marker,resource_ids; absent fields null, not invented. resource_ids maps the two fixed resource addresses to actual IDs |
| Service binding | Exactly exists,revision,method,secret_channel,state_sha256,effect_refs; private canonical hash; no public secret |
| Input binding | Exactly registry_sha256,token_channel,login_channel,marker,domain_ref,hcl_sha256,lock_sha256,plan_sha256; pre-plan hash null/not_started; channels closed T/V1/D/V2 |
| Registry | gmi_auth0_synthetic_input_registry_v2: per-entry exact relative path/hash/type/size plus producer,checkpoint_id,class. Classes helper,wire_effect_custody,unsafe_control; only Section6 paths can grow; outputs never become inputs |
| New budget | gmi_auth0_synthetic_budget_v2 adds fixed suite/profile/contract/baseline bindings and checkpoint admissions to durable one-suite semantics. Counters exactly received,tls_connections,tls_failures,effects,additional_received,reconciliations,plugin_connections. Legacy correction v1 unchanged |

commands use existing expected/actual exit records with separate signal/not_started;
counts/uncertainty use unchanged master types. artifacts retain existence/size/hash/
format/completeness/safe-match metadata plus original path/copy identity. Each
producer_windows item has exactly producer_id,producer_epoch,first_seq,final_seq,
produced,delivered,lost,original_sha256,original_bytes; all sequence/count/size
fields are nonnegative strict integers, loss0 and exact reconciliation required.
source_hashes/fixture_hashes are exact inventory path->SHA256 maps. grant_binding
has exactly grant,baseline,contract_blob,source_hashes,bundle_manifest_hash;
grant_status has status,reserved,observed,conservative_consumption,unknown_totals,
final_evidence using the current ledger meanings. checkpoint_manifests maps each
fixed checkpoint ID to its SHA256. A lifecycle summary stage uses the same case
result fields as the v2 summary, with id=LC1..LC6. State format enum is
absent/empty_shell/tfstate_v4; secret_channel is absent/G/V1/V2 for service and
T/V1/D/V2 for input roles. Private hashes/paths remain private; public summary
retains safe logical classes/counts, not raw input registries or canonical service.
A registry binding refers to the last sealed registry generation before its own
input-binding file is added; record that generation hash, then seal the next
complete append-only generation. Never hash a registry through a file containing
that same registry hash. Checkpoint results can bind the next completed registry;
no input-binding file is overwritten. The run endpoint is the LC held endpoint;
Q1/Q2 endpoints remain separately bound by their existing private case records.
For compatibility engine events, checkpoint_id is Q1_<command_id> or
Q2_<command_id>; Q0 probe is Q0_probe. Group/no-provider control events use null
and retain exact case/fault identities. These do not enter the LC checkpoint
manifest map. Existing counter/event IDs retain their semantic meanings.
No repeated manifest reference becomes another event or omission finding.

## 9. Minimum future implementation and acceptance

Selected candidate: **C2–C4 lifecycle harness extension with in-suite fresh-basic
compatibility acceptance**. Unapproved/unimplemented; no final successor phase
number assigned or reserved. Exact future implementation material allowlist is
eleven paths under infrastructure/auth0_synthetic_proof: nine modified/two new.
Inventory expands from eleven to thirteen. Future delivery's two ordinary status
owners are separate and follow its eventual approval; no other source/config.

| Future path | Change / sole responsibility |
| --- | --- |
| run_proof.py | Modify: fixed suite/new grant routing, compatibility then LC, outer immutable snapshots, caps/final accounting/source readback/safe summary |
| worker.py | Modify: private profile packet, exact LC stage/argv/env, new fixture, plan/input/state semantics and checkpoint barriers |
| contract.py | Modify: two SuiteContracts, inventory13, closed schemas/enums/commands/budgets/new grant; preserve legacy and durable F1 behavior |
| isolation.py | Modify only profile/checkpoint propagation, stage journals/captures/helper registry/readiness barriers; preserve namespace/topology/qualification/bundle/executable/zero-capability/persistent tmp-shm/mirror/tracer/reap |
| synthetic_api.py | Modify: profile-selected legacy six-request or LC exact window/transition machine; per-window counts/effects, retained request/response/effect custody and drain |
| artifact_scan.py | Modify: existing Scanner/ALL, checkpoint/backup/previous-state expectations, registry/snapshot/control support; no second scanner or arbitrary decoder |
| tests/test_contract.py | Modify: both profiles, rejection/stage/argv/env/route/effect/budget/ledger/barrier/summary/inventory regressions |
| tests/test_artifact_scan.py | Modify: multistage snapshots/inputs/old-new/embedded/backup/format/limit/link/tamper/persistent-backing controls |
| README.md | Modify: sole implementation/native acceptance report; exact invocation, actual hashes/counts/failures/omissions and remaining gates |
| cases/credential_lifecycle/main.tf | New: Section4 numeric-marker two-resource fixture, no secrets/outputs |
| cases/credential_lifecycle/.terraform.lock.hcl | New: exact copy of existing authenticated same-pin linux_amd64 lock |

Keep both fresh_basic files unchanged. No G17Y infrastructure/auth0, application,
backend/frontend/WebExtension, dependency/Environment/OS/provider/SDK changes.
Old eleven-file inventory is a current fact, not authority to hide new fixtures.
An additional runtime/helper/dependency/package need is a scope stop.

Future eight-Python-file format/lint/strict typing and complete two-owner test
discovery use established qualified tooling, with exact discovery command:

```text
<qualified-python> -I -m unittest discover -s infrastructure/auth0_synthetic_proof/tests -p test_*.py
```

Keep the 55 correction regressions. Change literal interface assertions only as
needed for the approved extension, retaining legacy closed behavior. Do not skip,
weaken/retry/reduce assertions. Add within the same owners:

1. Both suite/profile/schema pairings, unchanged old fixture/lock/commands/grant
   refusal, inventory13; reject unknown/duplicate flags/keys, caller URLs/commands/
   env/grants/stages and profile crossover before launch.
2. LC sequence34 commands,19/4 and aggregate25/7 without double counting;
   plan/apply separate; no LC3 apply; marker1->2 without METHOD; wrong sequence,
   extra read or mutation denied, all actual ingress still counted.
3. HCL/lock/secret channel/marker/plan hash/stale state/repeated plan/stage skip/
   rollback/drift rejection before apply; no latest-only success shortcut.
4. F1 on new mapping: durable prelaunch reservation, one-suite refusal, stable
   concurrent lock, duplicate versus distinct events, effect-with-lost-delivery,
   crash/reopen/pending/torn file, write/flush/fsync/rename/directory-sync failure,
   unknown count, reap-not-settlement and complete finalization.
5. Snapshot before overwrite, partial copy/tamper/missing predecessor/backup;
   tmp/shm/abnormal originals; unchanged exact mirror and no other link exemption;
   engine files cannot become registered inputs; no input-as-output accounting.
6. Reuse all H1–H4 controls; add exactly lifecycle-current-v1,
   lifecycle-current-v2, lifecycle-backup-old-only, lifecycle-plan-prev-old-only,
   lifecycle-config-diagnostic, lifecycle-all-five, lifecycle-negative,
   lifecycle-missing-snapshot, lifecycle-tampered-snapshot,
   lifecycle-wrong-input-version and lifecycle-unregistered-input. Their corpus
   basenames are these IDs plus .json, except plan-prev/config-diagnostic use
   .tfplan; all reside under inputs/unsafe-controls. Seed the named actual-format
   surfaces with G/T/V1/D/V2, including private/tmp payloads. Positive controls
   require detection; missing/tampered/identity controls require Invalid/2.
   Negative requires no match. Same decoders inspect old-only/new-only/simultaneous
   values. Corpus never substitutes for engine artifacts; normal matches fail.

Native order is source/bundle/interpreter qualification -> existing Q0/Q3/Q4 ->
Q2 -> Q1 -> one LC namespace -> final outer scan/reconciliation. Q0 proves
non-admin containment/owned IPC/lifetime before provider admission; Q3 covers
expanded controls; Q4 retains four Invalid/2 children with complete detection,
retention/kill/reap/join. Q1/Q2 exercise unchanged fixture/commands under new
profile/grant, recorded as compatibility, not recharged old P0-BB. These costs
are explicitly inside Section7, not an unbudgeted native gate.

Retain actual official schema, saved plans, states/backups, requests/effects,
control outcomes, argv/exits/source/input bindings, captures and all descendant
termination. A future mismatch stops; it does not permit new commands at runtime.
No missing native result today reopens a settled design choice, and no source
prediction guarantees that the provider will pass omission.

## 10. Remaining owners, full route and inherited estimates

The master34-row matrix remains unchanged. This compact register preserves
owners without reprinting it or claiming remaining rows passed. M/P/X retain
Minimum/Preferred/Post-v1.0 meanings, not phase IDs.

| Owner | Current state | Hard dependency | Next decision | Required acceptance evidence | Parallel eligibility | Blocking gate |
| --- | --- | --- | --- | --- | --- | --- |
| P0-BB/F1/F2 | Supplied bounded closed; history/grants preserved | Scoped evidence | No correction selected | Source/contract/native-record distinction | Closed prerequisite | Strict P0 separate |
| Proof-P1 C2–C4/G17Z | Frozen contract; runtime unapproved | Separate approval/exact source/grant/native qualification | Section9 candidate after independent review | Complete LC plus compatibility/ALL/budgets/custody/termination | Own gate | Unexecuted native |
| Remaining Proof-P1 | C5, ordinary-secret diagnostics, computed fields, import/legacy/D4/D5, alternate data sources, token acquisition, partial-effect/retry/redirect/failure open | Own source/fixture/observation/budget contracts | Next bounded owner | Every original row disposition, hazardous-path exclusion, no unresolved Invalid | Design separately | Full Proof-P1/L3 |
| Proof-P2 | Backend/spill/recovery unimplemented | Accepted capture and independent HTTP-backend fault contract | Bounded fault/recovery program | Actual errored.tfstate/emergency dump/metadata/previous-state controls | Design parallel after shared schema | L3; no S3 substitution |
| Complete L3/independent L4 | Incomplete/real resources and credentials unapproved | Full matrix then real business/custody/resource permission | Admissible surface and real operations | Independent full surface review and actual custody/backend/resource evidence | L4 design parallel, execution gated | Real provisioning/W4 |
| W3 | Tenant/region/plan/domain/settings unresolved | Business/provider decisions | Exact dev/staging/prod identities and permanent issuer | Settings/region/plan/domain/ownership | Parallel proof/data/hosting design | W4 |
| Resend/backend/custody | Whole-object external-owner exception unapproved; actual backend/secret custody unresolved | Explicit exception/service/custodian choices | Decide whole-object owner and exact real inventory | Full-byte/hash/binding/drift, DNS/delivery/rotation/outage, backend access/recovery | Design parallel | W4/L4 |
| W4->W5->W6->W7 6a->W8 | Configuration/readback/harness/provider-only/zero-user readiness unperformed | Proof/W3/Resend/backend/custody and each prior W | Approve next exact owner | Version/source/hash/readback, non-production harness, provider-only6a, permanent issuer readiness | W6 design may prepare early | W8 before BFF freeze |
| Separate BFF freeze/runtime->React->6b | Hosted composition unimplemented/unapproved | W5/approvedW6/W7 provider-only6a/W8 | Exact BFF transport/routes then runtime/UX | Disabled no-I/O startup, Cookie/CSRF/session/hostile origin/replay/outage,6b/accessibility/200%/native download | Flow preparation before dependencies | Account/Pre-Gate2 |
| AuthDB-4/operator/MFA/lifecycle/audit/quota | Remaining bounded work | Account/session and data-deletion contracts | First lifecycle/operator slice/separate principal | Authentic/out-of-order/replay events, least privilege/step-up, breaker,30-day grace/cancel/revoke/finalize/tombstone, partial effects/audit retention/quota | DB/design need not await proof/BFF | Lifecycle convergence |
| PG Report History/Project Records | Filesystem current; PG composition unimplemented | G16A/account ownership | Owner repository/UoW/RLS slice | Canonical Markdown/JSON BYTEA bytes/hash/count/media/schema; per-user latest5; metadata/lineage; atomic publication/retention; cross-user reopen/download/delete/regenerate/export | Parallel auth/lifecycle | Owned data |
| Filesystem migration/cutover/rollback/export/delete | Unimplemented | PG owners/lifecycle/explicit owner mapping | Inventory->plan->stage->verify->activate->cutover | Copy-first stable IDs/bytes/hash/lineage; quarantine/idempotency; legacy read-only/no indefinite dual-write; rollback/parity/export expiry/cross-domain deletion | Design parallel PG/lifecycle | Data/lifecycle/Gate3 recovery |
| OpenCritic->IsThereAnyDeal->Gamalytic | Conditional/unimplemented | Separate method/legal-commercial/entitlement/runtime approval each | OpenCritic method/legal first | Identity/platform/edition, attribution/cache/retention/export/delete/cost/quota; offline/live/partial evidence; country price history not sales, attributed Gamalytic estimates | Method/legal/design parallel; bounded independent runtime | M>=1 complete source,P3; zero explicit rebaseline |
| Hosted secrets/TLS/observability/backup/PITR/restore | No hosted acceptance | Vendor/region/budget/PG/security/data choices | Hosting/custody/recovery contract | Least privilege/TLS/pools; redacted telemetry/alerts/quota; encrypted backups/PITR/isolated restore/parity; RPO/RTO/incident/exit | Design parallel | Pre-Gate2/Gate3 |
| Compatibility/formative/Gates1–6 | Shipped limits preserved | Convergence/independent approvals | Per-slice preservation then internal formative | Full applicable technical/security/data/browser/recovery/legal/user/release evidence | Continuous | Gates below |

Required order:

```text
proof + W3 + approved Resend exception + actual backend/custody
 -> W4 -> W5 -> W6 -> W7 provider-only6a -> W8 zero-user readiness
 -> separate BFF freeze -> BFF runtime -> React -> browser6b
account + owned data/migration/lifecycle + accepted source(s) + hosted recovery
 -> internal formative -> Gate2 -> Gate3 -> Gate4 -> Gate5 -> Gate6
```

W8 precedes BFF freeze;6b is not its own BFF's prerequisite. W3/data/lifecycle/
source-method/legal/hosting design do not all wait for Proof-P1. Original strict
P0's stronger client claim remains blocked without becoming a hidden unavailable
gate for this explicitly bounded profile.

Current product: **filesystem30/30**; **g16b0001->g16v0011, eleven revisions**;
**28 authentication exports/five equality owners**; accepted foundations uncomposed.
Identity/normalizer/C1/A1/S1, transaction/replay/credential publication and ordinary
OIDC one-code/at-most-one-token-POST/no-retry remain unchanged. Preserve G17T
P1/A1/C1/T1/I1/S1/L1/M5/D2, G12 history/lineage, Custom Analysis review/continuity,
provider-neutral selection/evidence and all existing architecture boundaries.

Minimum retains account/BFF/CSRF/operator/lifecycle/data/migration/export-delete/
audit/quota/recovery/formative/gates and >=1 fully accepted new source. Preferred
adds all3 sources and separately accepted provider logout/maturity/hosted extension.
Zero source requires explicit rebaseline. Post-v1.0/separately gated remains teams/
sharing/billing, social/enterprise/linked identities, ordinary-user MFA unless
selected, back-channel logout, local-cloud sync/offline accounts, general crawling,
bilingual UI/report switching, browser-store distribution, unselected object
storage/large artifacts. Automatic email identity linking remains forbidden.
UI/report prose English; identity/profile en/zh-Hans; Steam review English/
Simplified Chinese. Language is not market representation. Hosted extension
support matrix unchanged; separate support go/no-go/acceptance remains required.

| Gate | Preserved status/acceptance |
| --- | --- |
| Gate1 | Closed/Overall Mixed-Narrow with limitations, not clean Pass for hosted scope |
| Gate2 | Mandatory/unapproved/unstarted; >=3 non-developer participants, >=4 games total after convergence/internal formative; developer/Codex/ChatGPT proxies do not count |
| Gate3 | Full technical/security/dependencies/licenses/vulnerabilities; auth/Cookie/CSRF/RLS/operator; Windows/Chrome/Edge/accessibility/download; PG/migration/rollback/backup/PITR/restore; export/delete/legal/live/cost/quota/recovery |
| Gate4 | Independent visibility decision |
| Gate5 | Exact main/tree/scope/API/schema/support matrix, final security/user/legal/live/recovery evidence, hashes/upgrade/migration/rollback/limitations |
| Gate6 | Independent executable Release-qualified tag/Release/assets/readback contract |

Inherited estimates: gross **34–61/41–72**, critical **14–24/16–27**, parallel
**20–37/25–45**, authentication **9–14/11–17**, AuthDB-4 **4–7**, data **11–18**,
inclusive managed-PG/recovery **13–22**. Not a new measured remaining count or
calendar. No decrement for G17Z, completed-item re-addition, incompatible-view
sum or double addition of contained AuthDB-4/data subtotals.

## 11. Documentation acceptance and delivery boundary

Actual G17Z checks: native Git identity/ancestry/scope, source reading, fixed-v0.9
readback, exact text/bytes/prefix, changed-file diffs, links and cross-review of
commands/API/effects/budgets/schemas. No lifecycle/provider/Terraform, package/
Setup/toolchain, Python/Node/Go/test, WSL experiment, TLS/listener, DB/Alembic,
frontend/WebExtension/browser, live API/email or Gate2 execution. All runtime/
test/package/WSL/native/provider/TLS/DB/browser/live/Gate2 acceptance is
**OMITTED — NOT PASSED**. Historical tests and supplied independent closure
retain their own provenance. Public documentation was reviewed for affected
scope; no product behavior change requires modifying those non-allowlisted files.

The candidate has a single state graph, pinned update/read/flatten/engine basis,
exact commands/windows/effects/artifacts/inputs, separate required evidence and
unclaimed client fields, counted compatibility/bootstrap, durable quarantine/
finalization and exact future owners. No core source/contract choice is deferred
to implementation. Independent review can identify a concrete defect; native
acceptance remains unexecuted and provider omission is not presumed to pass.

M title: `docs: freeze Phase 6G-G17Z credential lifecycle proof contract`, sole
parent B, exactly3 Markdown paths. Only after its main-only push/readback may
S (`docs: record Phase 6G-G17Z push status`) record actual M/first-push facts in
the two status owners. Direct fast-forward in actual primary main worktree,
explicit --no-follow-tags and one main refspec twice. Main must remain B before
first push and M before second. Moved main/divergence/dirty/unrelated changes or
failed mandatory checks stop. Intended topology B->M->S; local-only feature at M;
no third self-SHA commit. Actual delivery identities belong to status/final
readback, never predicted here.

Read-only fixed v0.9 verified: annotated object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, Release ID370723421,
`v0.9 — Provider-Neutral Game Research`, published/non-prerelease/latest,
zero custom assets. Tag object, not target_commitish="main", owns the target.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

Stop after docs delivery. No P0-BB/lifecycle/grant/evidence/resource creation,
remaining Proof-P1/P2/L4/W4/BFF, reopened old authorization/Windows1385/policy/
cleanup issue or successor implementation prompt. Wait for independent G17Z
closure/readiness review and separate implementation approval.
