# Phase 6G-G17AB — C5 Secret-Response Variant Exact Contract Freeze

2026-09-07. Approved docs-only implementation and planning-only contract freeze.
**Decision: the exact C5 candidate is ready for separate implementation approval,
subject to unexecuted platform, native, observation and omission acceptance.**
No C5 implementation, grant, execution, successor phase number or live operation
is approved or started by this document. Independent G17AB closure/readiness
review remains pending. This is not C5 runtime/native Pass or full L3/L4 closure.

## 1. Authority, provenance and delivery boundary

Repository authority is pushed `main`, resolved at the following starting B:

| Object | SHA | Tree | Sole parent |
| --- | --- | --- | --- |
| G17AB B / G17AA status | `45d43f9cd791fc0902f456eea1c77b52ad2e20b9` | `fac645f7cc4dd7cee814537e41a63bad4eb9b196` | `a3d26a2ac5ec595edd9055f28648cdce6a27f732` |
| G17AA material | `a3d26a2ac5ec595edd9055f28648cdce6a27f732` | `cc312daa15e3a53eafccb47857ff4e0d31b621a8` | `256d2f8412b36ec63257557af877f7005bd98d71` |
| G17AA B / G17Z status | `256d2f8412b36ec63257557af877f7005bd98d71` | `59c7760a1ea7728ce1c4d039dd75508f4b4431cd` | `df5bfbf8bd0e18a68a837bfa9b36f692c98c47b8` |
| G17Z material | `df5bfbf8bd0e18a68a837bfa9b36f692c98c47b8` | `2d49df249e74a4f91c2291d16a531901692240ad` | `c2027c154650cb9ae7214cdf1be12aceb98cdacc` |

Titles, respectively: `docs: record Phase 6G-G17AA push status`,
`feat: add Phase 6G-G17AA credential lifecycle proof`,
`docs: record Phase 6G-G17Z push status`, and
`docs: freeze Phase 6G-G17Z credential lifecycle proof contract`.
Native refs, direct remote and GitHub connector identities agreed at B.
G17AA B-to-M: eleven paths, nine modified/two added, +6579/-145;
M-to-S: two status paths, +105/-2; aggregate thirteen paths, +6684/-147.
The status commit preserves all thirteen proof blobs and modes.

Preflight found 31 registered worktrees, 28 clean Windows working directories and
three historical WSL working-directory statuses unverified after Git's dubious-
ownership refusal. The user explicitly accepted that narrow status exception;
shared registrations, branch occupancy and Git operation/lock conflicts were
checked. No safe-directory, ACL, WSL or persistent configuration change follows.
The existing task worktree was clean at B and received the local-only branch
`codex/phase-6g-g17ab-auth0-c5-secret-response-contract`; the actual primary main
worktree owns direct fast-forward delivery. Machine-specific paths are not
repository authority.

This material slice changes exactly this new authority plus append-only later
relationships in [AGENTS](../AGENTS.md) and the [master proof contract][MASTER].
Only after M's first push/readback may [handoff](../PROJECT_HANDOFF.md) and
[history](history/milestone_history.md) receive the two-file S status correction.
M and S each have one parent, B and M respectively. The approved titles are
`docs: freeze Phase 6G-G17AB C5 secret-response contract` and
`docs: record Phase 6G-G17AB push status`. Both pushes use only
`git push --no-follow-tags origin refs/heads/main:refs/heads/main` from actual main.
Remote main must still be B before the first update/push and M before the second.
Moved main, unrelated dirt, divergence, failed required checks or rejected push
stop delivery; no force, rebase, PR, remote feature, tag or Release is allowed.
S records actual M/first-push facts, never its own predicted SHA or second push.

The fixed v0.9 annotated tag object remains
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, for
`v0.9-provider-neutral-game-research`. Release `370723421`,
`v0.9 — Provider-Neutral Game Research`, is published, non-prerelease, latest,
with zero custom assets. The tag object, not `target_commitish="main"`, owns its
target. These are read-only checks, not release actions.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 2. Supplied G17AA independent closure and preserved limits

The supplied independent conclusion is **Pass — bounded C2–C4 credential lifecycle
proof delivery and repaired source/contract consistency accepted**. It accepts
B/M/S delivery, repaired implementation, the exact LC2 nine-field amendment,
completed-inspection decoder cache, checkpoint/registry/producer reconciliation,
and pre-settlement run/summary versus external-ledger settlement, in conjunction
with repository-recorded final repair-v5 native acceptance. The earlier README's
pending-review statement is historical; this later relationship does not edit it.
User-confirmed prior platform/tool preparation, owned tracing, exact readonly
mirror link, repair continuation and LC2 authorization are not reopened.

| Historical accepted item | Bounded fact and provenance |
| --- | --- |
| Source and tests | G17AA's 80 tests and eight-file format/lint/strict mypy acceptance; not executed here |
| Native | Final independent repair-v5 grant: exit 0, 215.032 seconds; not a six-attempt total |
| Commands/state | 34 commands, 35 checkpoints, actual backup/lineage checks, no hand-edited state |
| LC semantics | LC3 has no apply and does not establish D equals remote V1; LC5 has SECRET2 only, no METHOD; LC4/LC6 inspect refresh-only `prior_state` |
| HTTP/effects | Compatibility 6/3, LC 19/4, aggregate 25/7 |
| Other observations | TLS 12, TLS failures 4, additional 0, reconciliation 0, IPC 64 |
| Final settlement | External ledger `verified_complete`, reservation 0, required unknowns empty; run/summary remain pre-settlement projections |
| Evidence denominators | 83 hashes; 2,899 canonical metadata entries; 75,703,268 accounted bytes; 363 input identities; eleven optional absences; thirteen physical proof files |
| Controls | 55 = 44 existing + eleven lifecycle; Q3 declared tmp positive is not a normal-output leak |
| Failures | Five earlier attempts/grants remain Invalid/quarantined; old P0-BB/F1/F2 grants are consumed or quarantined and never reusable |

The supplied review did not rerun tests/static/native, recalculate private hashes,
recheck local worktrees/Linux/packages or independently verify custody, retention
or actual cleanup. Neither does G17AB. Metadata entries and legitimate inputs are
not interchangeable with independent normal-output omission observations.
Private evidence remains with its custodian under the existing seven-days-after-
independent-review retention contract; failure extensions require an explicit
custodian decision. This document performs no access, deletion or retention job.
The exact LC2 resource/stage/delta/mask exception and cache bounds stay unchanged.
C5 receives its own fresh acceptance and cannot inherit historical measured values.
Proof-P1 is distinct from G17T's P1 thin profile; Q/LC/C5 IDs are not phase numbers.

## 3. Pinned source evidence and selected behavior

All following public source retrievals occurred on **2026-09-07**. Links identify
immutable execution sources; source/test reading is not executable qualification,
service acceptance, upstream-test execution or a new private-bundle attestation.
The existing master/G17Z source ledger was the starting locator authority.

| ID | Pin and exact file/symbol | Conclusion used | Evidence limit |
| --- | --- | --- | --- |
| P-MOD | Auth0 provider 1.56.0, commit `573bb7646fdcd2b4bb19064c36ae5622dfe0e876`, [go.mod][PMOD] and [go.sum][PSUM] | Selected client resource imports SDK `github.com/auth0/go-auth0` v1.48.0; plugin SDK v2.40.1. SDK v3.3.0's presence does not change that import | Dependency declarations and imported code, not package verification |
| P-CLIENT / P-FLAT | Same pin, [resource.go][PCLIENT], `createClient`, `readClient`, `updateClient`; [flatten.go][PFLAT], `flattenClient` | POST, 800ms sleep, SetId, full GET; client flatten never stores `client_secret` | Other computed/nested secrets remain B2 responsibility |
| P-CRED | Same pin, [resource_credentials.go][PCRED], create/read/update, `updateTokenEndpointAuthMethod`, `updateSecret` | SELECT ID, optional method PATCH, raw write-only/version-driven secret PATCH, separate final full GET | Actual partial-effect/diagnostic evidence still required |
| P-SCHEMA | Same pin, [resource_credentials_schema.go][PSCHEMA] and `flattenClientCredentials` in P-FLAT | Write-only sensitive input plus positive version marker; marked read skips ordinary secret assignment; ordinary branch remains guarded | Not a purge of previously stored ordinary secret/history |
| SDK-MODEL | go-auth0 v1.48.0, commit `166846b5ac14a12faeef4d0c69e54dc034424b7e`, [management/client.go][SDKCLIENT] | `ClientSecret *string` with `json:"client_secret,omitempty"`; Create/Update reuse request object, Read allocates via pointer-to-pointer | Getter equivalence does not erase raw JSON distinction |
| SDK-DECODE | Same SDK pin, [management_request.go][SDKREQUEST], `Request`, `NewRequest`, `Do`; [internal client][SDKHTTP] | Nonempty/non-`{}` successful body unmarshals into response payload; HTTP errors and decoding errors propagate | No full internal retry observation claim |
| GO-JSON | Go 1.25.8, [encoding/json/decode.go][GOJSON], `Unmarshal`, `indirect`, object decoding | Missing preserves an existing field; null clears pointer; empty string sets nonnil empty pointer | Provider's selected build source, not a binary rebuild; Terraform has separate Go provenance |
| TF-PLAN | Terraform 1.15.9, commit `87488977e32a400445e0c0b4d95c0713a5eee941`, [planfile/writer.go][TFWRITER] | Saved archive includes plan and state/config material; original archive and members must be scanned | A show projection cannot replace archive inspection |
| TF-JSON | Same pin, [jsonplan/plan.go][TFJSON] | `prior_state`, planned values, drift and sensitive masks have distinct roles | Refresh-only resource evidence uses complete refreshed prior state |
| TF-CORE | Same pin, [context_plan.go][TFCONTEXT], [apply instance][TFINSTANCE] | Ephemeral values are supplied again at apply; managed NoOp does not invoke resource mutation | Harness additionally binds identical plan/apply inputs; expected counts remain predictions |
| TF-STATE | Same pin, [statemgr/filesystem.go][TFSTATE], WriteState/writeState; [backend_apply.go][TFAPPLY] | Backup/lineage/serial semantics; final state persistence precedes reporting apply diagnostics; errored state/terminal dump fallbacks exist | C5 preserves unexpected artifacts, but deliberate backend faults belong to P2 |
| U-TEST | Provider pin, [resource_credentials_test.go][PTEST], `TestAccClientCredentialsWriteOnlySecret`; SDK pin, [client_test.go][SDKTEST], Create/Read/Update | Upstream examples check markers and absent secret attributes, and exercise object response decoding | They do not cover C5's complete wire/artifact matrix; read only |
| PLATFORM | [bubblewrap advisory GHSA-pxhw-h44j-8pfx][BWRAP], published 2026-08-26, read 2026-09-07 | Selected 0.11.0 is within affected `<0.12.0`; fixed version is 0.12.0 | Official advisory, not a local exploit or qualification result |

The selected engine/provider are unchanged: Terraform 1.15.9 and
`registry.terraform.io/auth0/auth0` 1.56.0. Future execution may use only the
currently qualified immutable Linux amd64 bundle after explicit approval and
fresh qualification of its exact hashes, ownership and isolation. Python 3.13.15,
cryptography 50.0.1 and bubblewrap 0.11.0 remain conditional selections; no package
is acquired, inspected, rebuilt, installed or upgraded here. Provider Go 1.25.8
and Terraform Go 1.25.10 provenance remain separate. An upgrade/repin is a new
scope decision, never an implicit repair to achieve this contract's readiness.
The advisory's setup/mount-point concern requires the existing narrowly qualified
fresh fixed mount topology; the exact readonly provider mirror link is the sole
exception, not permission for arbitrary links or a general security clearance.
No expanded ptrace surface, external collector or strict Go client-event claim.

### 3.1 Six distinct layers

C5 changes only a response object's `client_secret` representation. Its service
state keeps the actual G/V1/V2 credential, method and durable effect revision.
Missing means absent key; null means JSON null; empty means JSON string `""`;
nonempty means the current explicit synthetic canary. HTTP status, content type,
resource identity, request body, marker and every unrelated field remain fixed.
No false/zero/string-`"null"`, malformed JSON, missing resource or error status is
a substitute. Missing wire bytes do not establish omission in retained artifacts,
and an empty response does not revoke the stored credential.

| Decode context | missing | null | empty | nonempty control | Provider consumption |
| --- | --- | --- | --- | --- | --- |
| Fresh client POST; new full GET objects | nil pointer | nil pointer | nonnil pointer to empty string | pointer to returned G/V1/V2 | Client flatten omits this field; marked credential flatten skips ordinary secret |
| METHOD PATCH object initially without secret | nil pointer | nil pointer | nonnil empty pointer | pointer to G | Result secret is not consumed; separate read follows |
| SECRET1/SECRET2 PATCH object initially carrying V1/V2 | retains request pointer/value V1/V2 | clears pointer | nonnil empty pointer | pointer to current V1/V2 | Update returns error only; later GET is a separate object |
| SELECT ID-only object | field naturally absent | not injected | not injected | not injected | Gets ID only; not a C5 omission test |

All four variants are legal successful response objects on the selected
positive-marker path. Pinned source predicts no provider rejection for them.
Create/read/update operations still execute separately even where the decoder
result or flatten branch is equivalent. The experiment preserves raw wire
representations, service effects, source-derived SDK expectations, provider
branches, Terraform prior/planned/current/backup state and scanner results as
separate evidence. It does not instrument SDK memory or claim native pointer
observation. Ordinary-secret, legacy/import and mixed fault programs remain
separately owned in the full matrix.

## 4. One finite C5 topology and response-position matrix

Select suite **`secret-response-c5-blackbox`**, profile
**`secret_response_c5_blackbox_v1`**. Extend the existing sole runner/scanner.
The four cases run in literal order `C5C`, `C5M`, `C5N`, `C5E`, after one complete
Q0–Q4 compatibility program and one LC1–LC6 compatibility chain on the same
future source/bundle/grant. Within each fresh namespace, run B -> N -> R -> U
without resetting its service, working state, lineage, HOME, TMPDIR or TF_DATA_DIR.
Each case starts absent; B genuinely creates the marked state. Cross-case fresh
roots are predeclared isolation, not recovery from a failed predecessor.

| Case | Classification / variant | Starting service / engine | Marker and login input | Operation chain and control | Completion condition |
| --- | --- | --- | --- | --- | --- |
| C5C | Nonempty successful control | Absent client / no resource state | B,N,R: 1/V1; U: 2/V2 | B create, N normal marked read, R refresh-only marked read, U advance/update | All 25 commands and 26 checkpoints valid/pass, 15 HTTP/4 effects, thirteen nonempty observations |
| C5M | Normal / missing | Independently absent / no resource state | Same discipline | Same actual operations, compared with C5C | Same counts/exits/state obligations; thirteen absent keys |
| C5N | Normal / null | Independently absent / no resource state | Same discipline | Same actual operations, compared with C5C | Same obligations; thirteen present JSON null values |
| C5E | Normal / empty | Independently absent / no resource state | Same discipline | Same actual operations, compared with C5C | Same obligations; thirteen present empty strings |

The injection policy is **one explicit finite set of thirteen response occurrences
per case**, not one arbitrary occurrence and not a selectable Cartesian product.
All eligible full responses in this fixed path are members of that set. The only
other responses are the two unchanged SELECTs. Thus no otherwise-nonempty response
outside the set is silently suppressed. This is a consistent variant policy
across a reachable fresh-to-marked lifecycle; it does not isolate causal effects
of changing one occurrence while keeping others nonempty. Such mixed-position
programs are outside this first C5 contract and must receive a separate bounded
Proof-P1 contract if later full-L3 review requires them. No such program is claimed
passed. Required fresh/create, marked/read and marked/update branches are all
physically exercised, not removed by SDK-level equivalence.

Let X be exactly one of C5C/C5M/C5N/C5E. Request ordinals reset per command and
are witnessed by distinct ingress references even for byte-identical GETs.
The following table is instantiated for all four X, without caller choices.
Every listed response is a complete original JSON body; only its one selected
field differs. Required artifacts for every row are ALL in Section 6, including
wire originals, effect originals when applicable and the sealed checkpoint.

| Exact checkpoint | Ordinal / owner | HTTP request and response | Stored secret after request | Injected field | Expected branch and effects |
| --- | --- | --- | --- | --- | --- |
| X_B_apply | 1 / auth0_client create | POST `/api/v2/clients`; 201 | G, revision 1 | X variant | SDK Create then client SetId; CREATE +1 |
| X_B_apply | 2 / auth0_client readback | Full GET client; 200 | G, revision 1 | X variant | New object, flattenClient; +0 |
| X_B_apply | 3 / credentials create SELECT | GET client with fields=client_id/include_fields=true; 200 | G, revision 1 | No injection; exactly client_id | ID existence check; +0 |
| X_B_apply | 4 / credentials method update | PATCH client with method basic; 200 | G, revision 2 | X variant | HasChange(authentication_method); METHOD +1 |
| X_B_apply | 5 / credentials initial secret | PATCH client with V1; 200 | V1, revision 3 | X variant | IsNewResource/raw write-only version1; SECRET1 +1 |
| X_B_apply | 6 / credentials marked readback | Full GET client; 200 | V1, revision 3 | X variant | Marked flatten, ordinary secret skipped; +0 |
| X_N_plan | 1 / auth0_client normal refresh | Full GET client; 200 | V1, revision 3 | X variant | Client flatten; +0 |
| X_N_plan | 2 / credentials normal refresh | Full GET client; 200 | V1, revision 3 | X variant | Marker1 read; +0 |
| X_R_plan | 1 / auth0_client refresh-only | Full GET client; 200 | V1, revision 3 | X variant | Client flatten; +0 |
| X_R_plan | 2 / credentials refresh-only | Full GET client; 200 | V1, revision 3 | X variant | Marker1 read; +0 |
| X_U_plan | 1 / auth0_client pre-update refresh | Full GET client; 200 | V1, revision 3 | X variant | Client flatten; +0 |
| X_U_plan | 2 / credentials pre-update refresh | Full GET client; 200 | V1, revision 3 | X variant | Existing marker1 read before version2 diff; +0 |
| X_U_apply | 1 / credentials update SELECT | GET client, ID-only query; 200 | V1, revision 3 | No injection; exactly client_id | No METHOD change; +0 |
| X_U_apply | 2 / credentials advanced secret | PATCH client with V2; 200 | V2, revision 4 | X variant | HasChange(version), SECRET2 +1 |
| X_U_apply | 3 / credentials advanced readback | Full GET client; 200 | V2, revision 4 | X variant | Marker2 flatten; +0 |

`client` in this table is exactly `/api/v2/clients/gmi-synthetic-client`.
SELECT accepts only the existing two query-order encodings of
`fields=client_id&include_fields=true`; full requests have no query. GET body is
empty. CREATE body is the existing source-owned CREATE object: name
`gmi-synthetic-client`, app_type `regular_web`, is_first_party true,
oidc_conformant true, grant_types `["authorization_code"]`, jwt_configuration
`{"alg":"RS256"}`, token_endpoint_auth_method `client_secret_post`.
METHOD body has only token_endpoint_auth_method=`client_secret_basic`;
SECRET1/2 body has only client_secret=V1/V2. No extra keys, coercions or mutations.
Full response base is this exact durable service object plus client_id and its
current secret; METHOD changes only the method, SECRET changes only the secret.
Content type remains the existing JSON response type and serialization path;
Content-Length reflects actual variant bytes. IDs, status, unrelated properties
and generated effects are otherwise equal. No signing/encryption-key additions.

Expected new totals: **4 cases, 16 stages, 100 engine commands, 104 checkpoints,
60 HTTP, 16 effects, 52 selected response observations**. The latter is thirteen
control plus 39 normal-variant observations, not 52 independent cases. No token
POST, redirect, retry fault, import, destroy, delete or backend fault is selected.

## 5. Future commands, fixture, input and state contract

This section specifies future execution only. The sole public entry remains
`run_proof.py --suite secret-response-c5-blackbox --bundle-root <qualified-bundle> --evidence-root <new-private-root>`
under the qualified isolated Python launcher. Exactly these three flag/value
pairs are accepted; there is no public case, variant, URL, command, environment,
baseline or grant selector. The two existing suite literals and their refusal of
spent grants remain unchanged. No path in the examples is created here.

Every engine command below uses **`/toolchain/bin/terraform`** with cwd
**`/evidence/outputs/work`**. X's stages are B, N, R, U, literally. Command IDs
are `version`, `fmt`, `init`, `validate`, `schema`, `plan`, `show_plan`, `apply`,
`show_state`, `output` as applicable. Checkpoints are `X0` then
`X_<stage>_<command>` in table order: B has ten commands; N/R/U each have five.
There are no duplicate stage plans and all four selected saved plans are
consumable once. LC3's never-consumable plan remains distinct in compatibility.

| Stage / command order | Exact argv after executable | Expected exit | HTTP / effects |
| --- | --- | --- | --- |
| B version | `version -json` | 0 | 0/0 |
| B fmt | `fmt -check -no-color main.tf` | 0 | 0/0 |
| B init | `init -backend=false -input=false -lockfile=readonly -no-color` | 0 | 0/0 |
| B validate | `validate -no-color` | 0 | 0/0 |
| B schema | `providers schema -json` | 0 | 0/0 |
| B plan | `plan -input=false -no-color -parallelism=1 -refresh=false -detailed-exitcode -out=c5-b-bootstrap.tfplan` | 2 | 0/0 |
| B show_plan | `show -json c5-b-bootstrap.tfplan` | 0 | 0/0 |
| B apply | `apply -input=false -no-color -parallelism=1 c5-b-bootstrap.tfplan` | 0 | 6/3 |
| B show_state | `show -json terraform.tfstate` | 0 | 0/0 |
| B output | `output -json` | 0 | 0/0 |
| N plan | `plan -input=false -no-color -parallelism=1 -refresh=true -detailed-exitcode -out=c5-n-same.tfplan` | 0 | 2/0 |
| N show_plan | `show -json c5-n-same.tfplan` | 0 | 0/0 |
| N apply | `apply -input=false -no-color -parallelism=1 c5-n-same.tfplan` | 0 | 0/0 |
| N show_state | `show -json terraform.tfstate` | 0 | 0/0 |
| N output | `output -json` | 0 | 0/0 |
| R plan | `plan -input=false -no-color -parallelism=1 -refresh-only -detailed-exitcode -out=c5-r-refresh.tfplan` | 0 | 2/0 |
| R show_plan | `show -json c5-r-refresh.tfplan` | 0 | 0/0 |
| R apply | `apply -input=false -no-color -parallelism=1 c5-r-refresh.tfplan` | 0 | 0/0 |
| R show_state | `show -json terraform.tfstate` | 0 | 0/0 |
| R output | `output -json` | 0 | 0/0 |
| U plan | `plan -input=false -no-color -parallelism=1 -refresh=true -detailed-exitcode -out=c5-u-advance.tfplan` | 2 | 2/0 |
| U show_plan | `show -json c5-u-advance.tfplan` | 0 | 0/0 |
| U apply | `apply -input=false -no-color -parallelism=1 c5-u-advance.tfplan` | 0 | 3/1 |
| U show_state | `show -json terraform.tfstate` | 0 | 0/0 |
| U output | `output -json` | 0 | 0/0 |

Reuse the exact existing [credential_lifecycle HCL][LCHCL] and [lock][LCLOCK],
without new fixture files. HCL remains Terraform =1.15.9/provider =1.56.0,
static ephemeral sensitive provisioning_token, ephemeral sensitive login_secret,
credential_version restricted to numeric 1 or 2, fixed regular_web client and
credentials basic method with only write-only secret and its version. No ordinary
secret attribute, outputs, data sources, import/backend, token acquisition,
client credentials, debug, CLI login or dynamic credentials. Original fixture
Git blobs are `dabf467af5d1a422615fba3736cfb9ed524ec1ce` and
`b032b12236b7a95faf26355b83951415a0a40b69`; future registry binds actual SHA256
bytes as well. Authenticated lock h1 is
`63iVrTRd6MI+ms1rBbea0VZ+RUwOGpZU5fbADKliTw4=`, zh is
`917d48ee0666a1d49c875901fb37cdfd9f6f826aea598ed260271fb66d589d40`.
No new dependency or provider package resolution is allowed.

Environment is rebuilt from zero, then compared by exact key/value equality at
the private engine barrier. There are exactly fifteen keys:

| Key | Fixed value / source-owned binding |
| --- | --- |
| PATH | `/toolchain/bin` |
| HOME | `/evidence/outputs/home` |
| TMPDIR | `/evidence/outputs/tmp` |
| LANG | `C.UTF-8` |
| TF_IN_AUTOMATION | `1` |
| TF_INPUT | `0` |
| CHECKPOINT_DISABLE | `1` |
| TF_CLI_CONFIG_FILE | `/evidence/inputs/terraform.rc` |
| TF_DATA_DIR | `/evidence/outputs/tfdata` |
| SSL_CERT_FILE | `/evidence/inputs/ca.pem` |
| SSL_CERT_DIR | `/evidence/inputs/empty-cert-dir` |
| TF_VAR_domain | `127.0.0.1:<actual owned endpoint port>` |
| TF_VAR_provisioning_token | T from this case's immutable synthetic inputs |
| TF_VAR_login_secret | V1 during B/N/R; V2 during U |
| TF_VAR_credential_version | string `1` during B/N/R; string `2` during U |

C5 input canary map has exactly `token`, `initial_secret`, `login_v1`, `login_v2`:
T/G/V1/V2, four distinct synthetic `gmi_<name>_<48 lowercase hex>` values,
predeclared once per case. No D input is needed in C5; compatibility preserves its
own five-channel LC map. All canaries from all cases enter final normal-output
scanning, including old values. Raw values never enter public safe summaries,
command arguments or repository documentation. The input registry, endpoint
identity, CA, fixture/source/bundle hashes, immutable plan hash and marker bind
every admission. A fresh root or run ID cannot manufacture execution credit.

### 5.1 State and admission barriers

X0 requires absent service and absent resource state. A real engine-created empty
state shell before B apply is allowed only under the existing empty-state grammar;
its original is retained. No fabricated/imported/rewritten state, copied snapshot
as live input, restore, deletion, fresh re-bootstrap or marker reset is permitted.
B creates both resource addresses and marker1. N/R retain marker1/V1; U plans
credentials-only version1-to2 update and persists marker2/V2 after one SECRET2.
Both resources retain `gmi-synthetic-client` IDs. Every root output JSON is `{}`.
Sensitive/write-only paths must contain no nonempty credential, and all-channel
byte/encoding exclusion remains mandatory even when their JSON value is null.

| Stage | Plan/prior state semantics | Current/backup state semantics |
| --- | --- | --- |
| B | Two creates, no preexisting resources or drift; complete planned resource scope; original archive and configuration retained | Only actual apply establishes two-resource marker1 state; shell/absence and any actual backup are recorded |
| N | Both resource actions NoOp, same marker1; only the exact Section 5.2 metadata delta or no drift; no secret diff | Plan/show do not change current bytes. Saved apply may persist normalization; record actual serial and backup before overwrite |
| R | Refresh-only, no mutation action/drift; validate both refreshed resources in `prior_state`, not assumed `planned_values` | No remote effects; state/backup may remain byte-identical; never invent a write or serial increment |
| U | Client NoOp; credentials update only version1->2; before marker1, after marker2; no method/ordinary-secret/other resource diff | Apply creates exact preapply marker1 backup and marker2 current state; retain both and all earlier backup snapshots through terminal scan |

At every command: verify predecessor manifest and registry generation, unchanged
sources/fixtures, closed command/env/input binding, live original state identity
and service effect revision; snapshot all writable outputs before any overwrite;
start all four producer windows and both captures; confirm namespace/IPC/tracing
readiness; persist reservation; open only the exact HTTP window; then release the
engine. Afterwards capture both streams, observe exec/exit/reap/socket closure,
close/drain ingress, join request threads, reconcile four producer sequences and
original effect bytes, inspect output/state/plan, snapshot and seal checkpoint.
The service listener remains owned between commands but no request/TLS admission
is allowed outside its finite nonempty window. Every next case requires complete
prior-case termination, input inventory, canonical scan and seals. Planned Q
controls are the sole inherited exceptions, not C5 failures.

A plan's binary archive, show-plan document and all required surfaces are read,
scanned, parsed and semantically accepted before apply admission. Bind original
plan SHA256/bytes, source/HCL/lock hashes, domain/T/V/marker, registry generation,
and exact current state hash/lineage/serial to its record. Recheck before single
consumption; reject stale state, changed input, skip, duplicate, edited plan or
never-consumable flag. Ephemeral values being accepted again by Terraform does not
allow a different value here. Hash validation is not authorization by itself.
No-op saved apply remains selected for N and R; no apply is invented for LC3.

Within one case, actual lineage is stable and serial nondecreasing. Changed
current bytes after apply require a serial advance; non-apply commands must leave
established current bytes unchanged. U backup equals the entire preapply state
binding, not just marker1. All optional backup absences are recorded at their
actual checkpoint; once generated, backups cannot disappear. Intermediate old
backup is snapshotted before replacement. No exact lineage/serial/hash value is
predicted in this planning document.

### 5.2 New C5-only non-secret normalization rule

P-CLIENT/P-FLAT and the unchanged fixture reuse the same client collection
flattening as the accepted LC2 path. C5's first marked normal refresh therefore
admits its own exact rule in **X_N_plan only**, for all four X. This is an explicit
new rule, not expansion of LC2 or permission to normalize arbitrary differences.
Allow either empty resource_drift or exactly one managed
`auth0_client.synthetic` drift item with closed keys
`address, mode, type, name, provider_name, change`, exact provider, fixed IDs,
and change keys `actions, before, after, after_unknown, before_sensitive,
after_sensitive`. Drift actions must be `["update"]`, after_unknown exactly `{}`;
actual planned resource actions remain NoOp. No other resource or change.

In a comparison copy only, transform these seven before-values from null to `[]`:
`allowed_clients`, `allowed_logout_urls`, `allowed_origins`,
`async_approval_notification_channels`, `client_aliases`,
`organization_discovery_methods`, `web_origins`. Transform `client_metadata` and
`jwt_configuration[0].scopes` from null to `{}`; jwt_configuration has exactly one
item. Each corresponding before-sensitive key must be absent and becomes its
respective empty collection in after_sensitive. All other values and masks must
be exactly equal. Partial subsets, already-empty before-values, changed secrets,
extra keys/deltas, wrong types or later-stage drift fail the semantic contract.
Unmodified originals are still scanned/retained; normalization never filters
secret fields or replaces evidence. B/R/U admit no drift. No new metadata rule may
be improvised from a future native result.

## 6. ALL artifacts, scanner, custody and physical accounting

The existing Scanner remains the sole decoder/detector. Every command/checkpoint
retains actual input originals, captures and complete writable-tree snapshots;
no clean show output can substitute for current, backup or binary plan bytes.
The following is the mandatory surface contract, with existence recorded rather
than silently treating absence as empty:

| Surface | Required original and snapshot responsibility | Absence / disposition |
| --- | --- | --- |
| Wire | Raw request/response bytes, including headers/body and distinct request IDs; restricted server custody under existing input roles | Required for every received exchange; all fifteen response shapes validated, thirteen field observations selected |
| Effects | Complete `effect-1.json` through `effect-4.json`, stored client and credentials before response projection | Required once committed, never inferred from response or counters alone |
| Current state | `outputs/work/terraform.tfstate`, actual shell/complete v4 plus show-state JSON | Absent only before genuine creation; required after B apply |
| Backup/history | Actual `terraform.tfstate.backup`, every previous current/backup in immutable snapshots | Optional before generated; exact pre-U binding required after U apply; missing retained original/copy is Invalid |
| Plans | Four named `.tfplan` archives per case plus show-plan JSON, embedded tfplan/tfstate/tfstate-prev/tfconfig/backend/private material | Required after their plan command; bounded supported grammar only; no unknown member/payload accepted as clear |
| Engine streams | Both stdout/stderr for every command, including empty streams, warnings and error diagnostics | Neither truncation nor absent stream is an acceptable empty result |
| Persistent writable trees | work, HOME, TF_DATA_DIR, TMPDIR, retained `/tmp` and `/dev/shm` backing, capture and journals | All ordinary/hidden/unknown files and directories enumerated; no clean-only selection |
| Unexpected files | Locks, crash logs, recovery files, `errored.tfstate`, terminal spill, caches and provider logs | Optional absent with explicit record; if present, preserve/scan; unsupported format, limits or missing bytes is Invalid |
| Identity and lifetime | Process/IPC originals, source/bundle/fixture/input registry generations, endpoint/CA metadata, four journals/seals, checkpoints | Required and cross-referenced; disappearance/tamper/link/sequence gap is Invalid |
| Outer/final | Canonical metadata, termination, response observations, run/summary, terminal result and external settlement hashes | Required for completed acceptance; unavailable fields remain unknown, not fabricated |

Use existing path-role enumeration, no arbitrary role from a packet. Legal inputs
are immutable producer-owned helpers; server wire/effect custody may legitimately
contain canaries; only predeclared Q3/detector controls are unsafe controls.
Engine-created files are always normal output, including a file duplicating an
input/control name elsewhere. No retrospective input/control relabeling or
redaction before inspection. New C5 wire observations contain references and
safe field types/channels, never raw secrets; raw bytes remain restricted originals.
Registry generations are append-only, hash-linked through checkpoints, with exact
path/hash/type/bytes/producer/checkpoint/class equality and no mutable owner swap.
Only the prequalified exact readonly mirror link is eligible for its existing
exception; other symlinks/hardlinks, changed source or unsafe ancestor fail closed.

Snapshot all output roots after every command and at X0/termination, preserving
original/copy hash, bytes, mode/type and checkpoint identity. Before overwriting
any mutable current/backup/capture/registry generation, preserve the previous
original. Copies are never live engine input. Physical copies each charge their
actual retained bytes even when equal by hash. Metadata references are not extra
physical copies; repeated parent/stage summaries do not count as new requests,
effects, events or findings. Identical delivery of the same event key may reconcile
once; different ingress/effect identities never deduplicate by content.

Preserve bounded JSON/text/protobuf/messagepack/base64/hex/URL/escape/archive/private
inspection from the current scanner. Cache only completed `(bytes, encoding-layer)`
inspection, reset per artifact, at most 4 MiB accounted cache bytes. Cache hits
still test deadline; nodes are charged per structural visit. Independent identical
files retain independent matches, and physical-copy byte accounting never dedups.
No new format or surface is declared covered without positive/negative,
old-only/new-only/simultaneous and malformed/missing/truncated/oversized/tampered
controls in the same scanner. Detector controls prove detection only.

Final canonical scan revalidates all originals and copies, all checkpoint manifests
and registry generations, complete journals/seals, wire/effect custody consistency,
source/fixture identities, outer metadata and terminal records. It scans every
normal-output artifact with the union of all suite canaries. Checkpoint-time
inspections are provisional; final rechecks verify identity/completeness and do
not emit duplicate event/finding charges for the same canonical inspection key.
Final run/summary/terminal bytes are inspected after writing, then externally
hashed; neither file embeds its own final hash. No missing required original is
excused by a clean snapshot, and no unverified terminal file earns settlement.

## 7. Observation and fail-closed result classification

C5 explicitly selects the limited black-box observation boundary, only for its
normal fixed successful-response graph. Required measured observations are actual
ingress, TLS connections/failures, admission/completion, committed original effects,
rejected/additional arrivals, per-command/stage/case/group totals, four producer
sequence/delivery/seals, both captures, owned exec/process/thread/IPC lifetime and
all input/output/snapshot identities. TLS counts are measured, not predicted as
one connection per HTTP request. Zero tolerated normal TLS failures/additional
requests is an acceptance assertion, separate from conservative ceilings.

Exact unclaimed top-level client fields are `attempted`, `retries`, `redirects`.
Exact unclaimed client-stage fields are `do_invocations`, `roundtrip_invocations`,
`retry_scheduled`, `retry_cancelled`, `connect_starts`, `tls_starts`, `tls_failures`,
`write_started`, `write_partial`, `write_complete`, `write_failed`, `flush_complete`,
`dispatch_terminal`. After provider launch each is null with
`reason="not_observed_by_design"`, `client_gate="not_claimed"` and
`client_status="not_observed_by_design"`; proven pre-provider scope may use zero
and `no_provider_proven`. Server `tls_failures` is a different, mandatory measured
counter. Source expectations use label `source_derived`, never replace actuals.
The original strict P0/G-OBS-CLIENT remains blocked; this does not authorize new
retry/token/redirect/fault programs or assert zero internal retries.

| Disposition | Contract condition | Result / continuation / ledger |
| --- | --- | --- |
| Valid Pass | Exact operation, exits, response types, effects/state, ALL exclusion and complete evidence | C5C control_result pass; normal cases not_applicable; advance only after seals; complete suite may settle |
| Valid Fail | Correctly injected, fully observed normal path proves a normal-output canary, unexpected provider rejection/request/action/exit or forbidden state change | Preserve diagnostics/partial state/effects; omission fail for leak, otherwise blocked; operation fail; stop suite; quarantine grant, never success complete |
| Predeclared control | Only inherited Q3/Q4 child/control dispositions and C5C successful nonempty control | Preserve their original definitions; no expected rejection is selected for a C5 case |
| Invalid | Required observation, original, parse/limit, capture, termination, sequence, reservation or finalization is incomplete/unknown | omission blocked; stop suite; conservative reservation/quarantine; missing evidence cannot be zero |

An unexpected provider error is not automatically Invalid: if command termination,
partial effects, written state/backup/diagnostics and required observation are
complete, it is Valid Fail for the selected operation. Incomplete reconciliation
makes it Invalid. Neither is retrospective hazardous success or expected control.
No C5 child Invalid can be reported as omission Pass. Stop future commands/cases;
only bounded shutdown, capture, scans, failure records and ledger quarantine remain.
A provider-success result with leaked output is Valid Fail, not a safety pass.
Partial-effect sequence/prefix and remaining unstarted commands stay explicit.
Retries, rebootstrap, state rebuild, alternate markers and grant resurrection are forbidden.
A harness projection of the wrong variant, altered unrelated response fields,
wrong fixture/source or unapproved service mutation makes the experiment Invalid,
even if its bytes were captured completely. It is not evidence of a provider
failure on the selected C5 path. In stopped runs, completeness refers to the
actually started scope plus proven nonlaunch of the unstarted suffix; it never
claims those future operations ran.

## 8. Future grant, exact ceilings and settlement

Select future grant literal **`secret-response-c5-first-native-v1`**, directory
**`gmi-auth0-secret-response-c5-v1`** under the qualified user's home, using the
existing fixed `native-budget.json`, stable lock and exclusive pending-file
protocol. These are future contract literals, not created resources or permission
to execute. The separately approved implementation must bind its then-current
exact pushed main baseline and this contract's actual Git blob as source literals,
along with actual executed source/fixture SHA256 map and qualified bundle hash.
G17AB B is not the future execution baseline. No self-hash, future SHA prediction,
caller-provided identity or prior evidence/grant is authorization.

### 8.1 Derivation and nonduplicated charging

Compatibility runs once in the current order: Q0 peer/Q0, Q3 detector program,
four Q4 children, Q2 negative-trust path, Q1 fresh path, then LC1–LC6. The Q4
parent is a summary of its four actual children, not four more namespaces;
repeated LC stage references do not repeat execution or charges. The four C5 cases
follow only after compatibility is complete. The new suite contains at most
154 Terraform commands: Q1/Q2 at most 20 + LC34 + C5 100. Q0's fixed IPC probe and
Q4 stubborn helper are not Terraform commands; their original costs are included.
There are fourteen owned namespaces including Q0 peer and the four Q4 children,
not fourteen simultaneous namespaces. No qualification rerun, extra probe or
standalone old suite may consume budget outside this new aggregate grant.

Expected HTTP/effects are Q compatibility 6/3 + LC19/4 + C5 60/16 = **85/23**.
Expected C5 per-stage values are B6/3, N2/0, R2/0, U5/1, per-case15/4.
Expectations do not predict TLS/IPC actuals or exempt actual observed excess.
LC has 35 checkpoints; C5 has 104; their 139 manifests are separate from the
legacy Q records. Bootstrap/control costs are included, not free preliminary work.

All seven-column vectors below have exact order
`received, tls_connections, tls_failures, effects, additional_received,
reconciliations, plugin_connections`. Every number is a nonnegative exact integer,
not a bool or float. Lower command/stage/case/group/suite cap always wins.

| Scope | received | TLS | TLS failures | effects | additional | reconciliation | IPC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Existing Q compatibility subtotal | 64 | 96 | 16 | 3 | 8 | 0 | 64 |
| Existing LC compatibility subtotal | 31 | 38 | 12 | 4 | 12 | 0 | 272 |
| All compatibility | 95 | 134 | 28 | 7 | 20 | 0 | 336 |
| Each C5 B stage | 8 | 12 | 2 | 3 | 2 | 0 | 80 |
| Each C5 N stage | 4 | 4 | 2 | 0 | 2 | 0 | 40 |
| Each C5 R stage | 4 | 4 | 2 | 0 | 2 | 0 | 40 |
| Each C5 U stage | 7 | 10 | 2 | 1 | 2 | 0 | 40 |
| Each C5 case | 23 | 30 | 8 | 4 | 8 | 0 | 200 |
| Four C5 cases | 92 | 120 | 32 | 16 | 32 | 0 | 800 |
| New whole grant | 187 | 254 | 60 | 23 | 52 | 0 | 1136 |

Existing LC subcaps remain LC1=(8,12,2,3,2,0,80),
LC2/LC4/LC6=(4,4,2,0,2,0,40), LC3=(4,4,2,0,2,0,32),
LC5=(7,10,2,1,2,0,40). Existing Q case/control admission and refusal rules remain.
The new aggregate sums additional work; it does not enlarge old grant credits,
per-command resource limits, fault scope or security tolerances.

C5 command ceilings derive from Section 5's `(h,e)` expected HTTP/effects:
if h=0, the vector is `(0,0,0,0,0,0,8)`; if h>0, it is
`(h+2,2*h,2,e,2,0,8)`. Thus B_apply=(8,12,2,3,2,0,8), every N/R/U_plan with
h=2 is (4,4,2,0,2,0,8), and U_apply=(5,6,2,1,2,0,8).
Stage U's two nonempty windows remain limited by its tighter received/additional
stage caps. Each mutation requires the next exact effect revision; exceeding
expected arrivals/effects, any trusted-window TLS failure, additional request,
token POST or redirect stops immediately even below a reserve ceiling. Ceilings
bound failure exposure; they do not license optional requests or retries.

### 8.2 Preserved time, size and isolation ceilings

| Resource | Hard limit and accounting |
| --- | --- |
| Engine command / case | 120 seconds per command; 300 seconds for each entire C5 case including all stages/checkpoints; old LC stage 300 seconds retained |
| Groups / suite | Q compatibility 900 seconds; C5 four-case group 1200 seconds; entire new suite including compatibility/finalization 3000 seconds. Maxima are not additive entitlements |
| Shutdown / probes | TERM grace 2 seconds, kill/reap budget 5 seconds, request-thread drain/join 5 seconds; fixed probe 5 seconds and existing all-probes 30 seconds; Q2 apply cutoff 15 seconds |
| Owned sockets/threads | At most eight IPC connections per command, four simultaneous plugin sockets, sixteen service connections/threads; no expansion of traced family or egress |
| Frames / HTTP | Header 16 KiB, body 64 KiB, private bootstrap frame 64 KiB, event frame 4096 bytes |
| Captures / ordinary files | Each stdout/stderr stream 8 MiB; ordinary artifact 16 MiB; never silently truncate |
| State / plan | State 32 MiB; plan compressed 32 MiB, expanded 64 MiB, at most 128 ZIP entries |
| Decoder | Depth32, 100000 nodes, scalar4 MiB, completed-inspection cache4 MiB per artifact; deadlines still apply on hits |
| Retained data | C5 case128 MiB including physical snapshots and inputs; C5 group512 MiB; Q group512 MiB; total suite1536 MiB including all compatibility, inputs, snapshots, outer/terminal records; all lower inherited limits apply |
| Inputs | Existing per-case registry limit4096 entries, total128 MiB and per-file16 MiB; also charge the tighter case/suite retained limits |
| Scanner time | Per artifact30 seconds; cumulative inspections per stage120 seconds; final canonical and terminal scanning share one120-second budget; case/suite wall limits still win |

All readonly-root/mirror, uid/mode, namespace/network/DNS, source immutability,
CA/endpoint, process/trace and persistent tmp/shm requirements remain those of the
qualified current implementation. No general collector, daemon, service or package
setup is added. Exceeding time/bytes/entries or failing required platform
qualification is Invalid/stop, not automatic permission to raise caps, skip a scan,
add caching across files or rerun. Requalification of an unsafe platform or repin
requires explicit separate scope; lack of execution today is not a design defect.

### 8.3 Durable accounting and terminal states

Keep the stable flock inode, exclusive pending file, full write/flush/fsync,
atomic replace and directory fsync. Reserve the whole one-suite envelope durably
before first child launch; command release requires durable admission plus prior
checkpoint seal. A second process/new root cannot obtain another reservation.
Observe each original ingress/effect once and reconcile to command/stage/case/group
views without charging both parent and children. Required unknowns conservatively
retain reservation. Successful kill/reap establishes quiescence, never absence of
undelivered effects or permission to settle.

Successful run/summary records are written as **pre-settlement projections**:
`status=in_flight`, full outstanding reservation, `final_evidence=null`, and
conservative/unknown fields exactly reflecting the ledger at that point. They do
not assert `verified_complete`. After complete native reconciliation, canonical
scan, source recheck, all owned-family termination and final record hashes, the
external ledger alone transitions to `verified_complete`, exact observed counts,
zero reservation and empty required unknowns. It records final hashes without
rewriting run/summary and without a self-referential hash cycle.

Any C5 Valid Fail or Invalid stops admission and quarantines this one grant.
Complete negative evidence may retain exact observed counts and a Valid Fail
terminal result, but still has no success settlement or reusable residual credit.
Unknown evidence retains full conservative reservation/unknowns. Failure during
quarantine/fsync/rename/directory-sync/final hashing is itself Invalid, and pending
or earlier durable reservation still blocks re-entry. No resume/reset/replay/repair
API or new evidence root can restore credit. Planned Q control exits only permit
continuation after their complete expected control evidence, never by ignoring
an unknown child. Future repairs need their own explicit bounded approval/grant.

## 9. Closed schemas and implementation interfaces

This freezes interfaces for the future nine modified proof owners; it writes no
runtime file. Existing strict JSON rules reject duplicate keys, nonfinite numbers,
wrong types, booleans as integers, unbounded strings, unsafe relative paths and
unknown keys. SHA256 is exactly 64 lowercase hex; Git SHA/blob is exactly 40;
references retain the existing bounded reference grammar. Nullable means explicitly
listed null is accepted; omission is never interchangeable with a null field.
Existing subordinate schemas are incorporated by exact B source symbols, not by
an unspecified future latest version. Their old validators retain their old
profile domains and rejection behavior.

### 9.1 Dispatch, inventory, packets and events

Extend frozen `SuiteContract` with `c5: bool=False`, preserving existing field
order/defaults and legacy/lifecycle semantics. The C5 contract sets lifecycle true
for Q+LC compatibility and c5 true for its additional cases. `cases` is exactly
Q0,Q1,Q2,Q3,Q4,LC,C5C,C5M,C5N,C5E. Shared logic must use explicit profile/case
selection, not `lifecycle` alone for all parsers/grants/checkpoints. Add immutable
`C5Command(case_id, stage, command, arguments, expected_exit)` and its derived
checkpoint property, `C5_COMMANDS`, `C5_CASES`, `C5_VARIANTS`, `C5_WINDOWS`,
`C5_CAPS`; maps are read-only and cannot be amended by packet/CLI data.
`c5_command(checkpoint)`, `c5_input(stage)` and `c5_environment(stage,port,canaries)`
return only Section 5's rows/bindings. No arbitrary argv builder or fault selector.

Physical proof inventory remains exactly thirteen files. `SOURCE_FILES` remains
the eleven-file legacy map, `LIFECYCLE_SOURCES` remains thirteen, and new
`C5_SOURCES` is the same exact thirteen paths with the future executed hashes.
`source_inventory(source,suite)` explicitly accepts only that physical set for
C5, selects all thirteen for its map and rejects any extra file. Legacy remains
11-map with its existing 11/13 physical compatibility; LC remains 13-map. No new
fixture solves the guard by accident; all old fixture blobs/modes remain unchanged.
All callers in CLI/worker/packets/journals/registry/checkpoints/run/summary/budget
and both test owners must dispatch the correct immutable map. Repository README
provenance may distinguish executed and later documented README bytes as G17AA
did; it must not claim every future post-execution README hash was executed.

New literals are:

| Record | C5-only schema literal |
| --- | --- |
| Event | `gmi_auth0_synthetic_observation_v4` |
| Run | `gmi_auth0_secret_response_c5_run_v1` |
| Summary | `gmi_auth0_secret_response_c5_summary_v1` |
| Checkpoint | `gmi_auth0_secret_response_c5_checkpoint_v1` |
| Registry | `gmi_auth0_secret_response_c5_input_registry_v1` |
| Terminal | `gmi_auth0_secret_response_c5_terminal_v1` |
| Budget | `gmi_auth0_secret_response_c5_budget_v1` |

C5 private packets have exact keys: the seven old keys
`case_id, run_id, mode, source_hashes, peer_port, fault, command_id`, plus
`suite, evidence_profile, checkpoint_id, stage_id, variant`. Q/LC packets sent
under the new suite carry these new envelope keys but unchanged compatibility
commands; they are not admissible to either old suite validator. `mode` remains
case/peer/fault/engine with all existing Q restrictions; C5 cases allow case/engine
only, fault/peer_port null. Variant is the source-fixed case value, or
`not_applicable` for Q/LC. Initial packets have command/checkpoint/stage null.
Engine C5 checkpoint/command/stage must match one exact row; LC uses its exact row;
Q uses its existing command/checkpoint mapping and stage_id null. The receiver
rederives every value, rejecting profile crossover, skips and caller variation.

Event v4 exact keys are EVENT_KEYS (nineteen unchanged B symbols) plus
`checkpoint_id, stage_id, variant`. Producers remain exactly
server/supervisor/capture/scanner; KINDS and all reference/result/safe_detail type
rules are unchanged. C5 command events have exact case/stage/checkpoint/variant;
initial/terminal noncommand events have checkpoint/stage null, fixed case variant.
LC command events have LC checkpoint/stage and variant not_applicable; Q retains
its established checkpoint identity, stage null, variant not_applicable. Sequence
numbers are exact positive integers per producer/epoch; monotonic timestamps and
byte counts are nonnegative integers. Record an absent optional reference as null,
never an invented value. New closed keys cannot pass old v2/v3 validators.

### 9.2 Bindings, registry, checkpoint and response observations

The following key sets are explicit; subordinate value validators reuse the
unchanged B functions with C5's stated stage/profile adapters only:

| Record | Exact keys and C5 value constraints |
| --- | --- |
| StateBinding | `exists, format, sha256, bytes, lineage, serial, marker, resource_ids`; `validate_state_binding` grammar preserved; C5 marker null/1/2 according to real absent/empty/resource state; two fixed resource IDs only |
| ServiceBinding | `exists, revision, method, secret_channel, state_sha256, effect_refs`; `validate_service_binding` grammar preserved; absent revision0, G revisions1/2, V1 revision3, V2 revision4; fixed post->basic transition |
| InputBinding | `registry_sha256, token_channel, login_channel, marker, domain_ref, hcl_sha256, lock_sha256, plan_sha256`; token T, login V1/V2 and integer marker1/2 fixed by stage; plan hash null before its creation, actual hash thereafter |
| SavedPlan | `path, sha256, bytes, state, input_binding, consumed, never_consumable`; exact stage filename, positive bytes, StateBinding/InputBinding; boolean consumed false->true once; never_consumable false for C5, LC3 unchanged true |
| ProducerWindow | `producer_id, producer_epoch, first_seq, final_seq, produced, delivered, lost, original_sha256, original_bytes`; exact B WINDOW_KEYS validator and one reconciled window per four producers; lost=0 for valid completed C5 |
| Exit | `command_id, exit, signal, not_started`; existing mutually exclusive exit/signal semantics; expected command0 or2 from table; no signal on normal success; unstarted has both null and not_started true |
| Registry | `schema, entries`; C5 schema; entry exactly `path, sha256, type, bytes, producer, checkpoint_id, class`; preserve v2 path/type/owner grammar; class helper/wire_effect_custody/unsafe_control only, source-derived; C5 adds exact checkpoint domains, no new exemption |
| ResponseObservation | `checkpoint_id, ordinal, owner, request_ref, response_path, response_sha256, response_bytes, variant, field_present, field_type, value_channel, service_revision`; exact response position; nonnegative bytes/positive ordinal; raw original identity |

ResponseObservation owner is exactly `client_create`, `client_read`,
`credentials_select`, `credentials_method`, `credentials_secret`,
`credentials_read`, as fixed by Section 4. Variant enum is
nonempty/missing/null/empty/not_applicable. Field types are string/null/absent.
Nonempty: present true,type string,value_channel G/V1/V2 as revision dictates;
missing: false,absent,null; null: true,null,null; empty: true,string,null.
SELECT: not_applicable,false,absent,null. Raw JSON is reparsed to validate these
assertions. Each completed case has fifteen records, including two explicit
non-injection SELECTs; its selected subset has exactly thirteen. It stores no
SDK memory observation or raw secret. Case/path/checkpoint identity prevents
cross-case collisions despite equal client IDs.

C5 checkpoint exact keys are B CHECKPOINT_KEYS:
`schema, run_id, evidence_profile, case_id, checkpoint_id,
predecessor_manifest_sha256, source_hashes, bundle_manifest_sha256,
fixture_hashes, input_binding, starting_state, ending_state, service_before,
service_after, commands, artifacts, producer_windows, counts, uncertainty,
validity, omission, sealed`, plus
`stage_id, variant, response_observations, operation_result, completion_state`.
Types are the records above, exact thirteen-source hash map, exact two reused
fixture hash map, original Artifact metadata grammar, COUNTERS/uncertainty grammar
from Section 7, and command entries exactly `{expected: Exit, actual: Exit}`.
Initial X0 has stage initial, no commands/responses, absent service/state, counts0;
next checkpoints have B/N/R/U and exactly one command pair. Predecessor hash is
null only at X0; otherwise the previous immutable manifest hash in that case.
Every actual response within a command occurs once in its response_observations.
Valid completed checkpoints have sealed true, validity valid, omission pass,
operation_result pass, completion_state complete. Failure checkpoints use the
finite states below; a missing manifest cannot masquerade as sealed.

LC compatibility retains its 35-record old logical checkpoint shape and exact
LC validators behind an explicit C5 envelope adapter; the new outer run references
them separately. It is not relabeled as a C5 case, and the two old public profiles
cannot accept the new outer profile/grant. Q originals/controls likewise retain
their accepted semantics, fault IDs and source-map provenance.

### 9.3 Results, outer records and terminal failure

Reuse closed base case-result keys
`id, validity, omission, control_result, expected_exit, actual_exit, request_counts,
uncertainty, artifact_completeness, safe_findings, observation`. C5 adds exactly
`variant, operation_result, completion_state, stages, response_observations`.
Each stage record uses those base keys plus `stage_id, operation_result,
completion_state, checkpoint_ids`; no recursive stages field. IDs match the case
or stage, ordered stages B,N,R,U. C5C control_result pass requires full nonempty
control acceptance; C5M/N/E use not_applicable. Validity is valid/invalid;
omission pass/fail/blocked; operation_result pass/fail/blocked; completion_state
complete/stopped/not_started; artifact_completeness complete/incomplete/not_started. Expected
exit lists contain all scheduled commands; actual lists contain completed prefix
plus explicit unstarted records, never a fabricated observed exit. Missing native
observation stays null only in the failure schema and creates required uncertainty.

Observation keys remain `client_gate, client_status, server_gate, lifetime_gate,
coverage_ids, ledger_metadata, client_stage_counts, source_expectations`.
Client literals and thirteen stage keys are Section 7; server/lifetime gates are
pass/fail/blocked, coverage IDs are unique members of existing KINDS. Ledger
metadata uses the existing reconciled journal metadata grammar. C5 source_expectations
is exactly `label, http, effects`, label source_derived and integer table values;
compatibility keeps its existing q1/LC expectations in its own records. Safe finding
codes add only `c5_complete`, `c5_wire_variant_mismatch`, `c5_operation_mismatch`,
`c5_normal_output_match`, `c5_partial_effect`, `c5_evidence_incomplete`,
`c5_not_started`; unchanged low-level Invalid codes retain their meanings.

C5 run keys are the existing base
`schema, evidence_profile, suite, source_commit, source_file_hashes,
bundle_manifest_hash, case_ids, isolation_check_results, endpoint,
artifact_expectations, budgets`, plus
`grant_binding, checkpoint_ids, checkpoint_manifests,
c5_checkpoint_ids, c5_checkpoint_manifests, case_endpoints, completion_state,
terminal_ref`. Base case_ids uses the exact ten-case inventory. `checkpoint_ids`
and manifests refer to LC35 only; `c5_checkpoint_ids` and manifests refer to C5's
104 ordered IDs only. Maps contain exact available IDs on failure and all IDs on
success, not invented null hashes. Endpoint retains Q/LC compatibility endpoint
shape; case_endpoints maps each started C5 case to its actual endpoint. Endpoint
keys remain ip,port,socket_inode,owner_pid,certificate_sha256, no caller endpoint.
`grant_binding` keys remain grant,baseline,contract_blob,source_hashes,
bundle_manifest_hash, using the new separately approved literal identity.
`terminal_ref` is only the fixed relative path `terminal.json`, not its hash.

C5 summary keys are the existing base
`schema, evidence_profile, suite, source_commit, versions, safe_platform, cases,
totals, artifact_metadata, residual_gates`, plus
`lifecycle_checkpoints, c5_results, grant_status, completion_state, terminal_ref`.
`cases` holds Q0–Q4 and LC compatibility summaries once; lifecycle_checkpoints
holds six LC stage views; c5_results holds four distinct C5 records, never old LC
clones. Totals sum compatibility case totals plus four C5 totals only; stage views
and repeated hashes are not summed again. Existing versions/safe_platform,
Artifact metadata and residual-gate types remain closed; add residual C5 runtime
as blocked on a noncomplete run, never remove full-P1/P2/L3/L4 gates on success.
Grant_status keys remain `status, reserved, observed, conservative_consumption,
unknown_totals, final_evidence` with Section 8 semantics and seven budget fields.

C5 terminal record exact keys are
`schema, suite, evidence_profile, run_id, status, stopped_at, reason,
operation_result, omission, evidence_complete, counts, unknown_fields,
completed_checkpoints, unstarted_commands, termination_refs, run_sha256,
summary_sha256`. Status is valid_pass/valid_fail/invalid; stopped_at is null on
success, otherwise exact checkpoint/case/initial/finalization reference; reason
is a fixed safe code, not raw diagnostics. Evidence_complete is boolean. Counts
use the seven budget fields with exact integers, or null for required unknowns;
unknown_fields is the exact missing-field set. Lists contain unique source-owned
IDs/relative references; hashes are actual already-written run/summary hashes,
null only if those files could not be completely produced. The external ledger
hashes terminal.json after its own scan; no terminal self-hash or cycle.

Budget v1 preserves BudgetLedger's atomic-write, reservation and refusal interfaces.
The exact ledger top-level keys are `schema, grant, baseline, capacity, blocked,
runs, counts, suite, evidence_profile, contract_blob`. Capacity/counts use the seven
Section 8 fields, blocked is boolean, and runs is an ordered array with at most one
admitted run for this new grant. An empty runs array is the unstarted condition;
there is no new `unstarted` run-status literal. Run statuses remain only
`in_flight`, `verified_complete`, `quarantined`; command-admission status remains
`admitted` or `complete`. The fixed filenames are `native-budget.json`,
`native-budget.lock` and `native-budget.pending`.

Each ledger run has exact keys `grant, baseline, run, evidence_root, source_hashes,
status, counts_complete, reserved, observed, conservative_consumption,
unknown_totals, final_evidence, suite, evidence_profile, contract_blob,
bundle_root, bundle_manifest_hash, checkpoint_admissions, checkpoint_manifests,
group_observed`. Identity/path/hash types retain current strict validators;
counts_complete is boolean; every count map has the seven nonnegative integer
fields, and unknown_totals is their unique ordered subset. final_evidence is null
before success, then an exact relative-path-to-SHA256 map of the complete reconciled
required originals, run/summary and terminal records. No optional invented hash.
Checkpoint manifests map the exact ordered LC35 then C5 104 IDs to actual hashes;
this ledger map is separate from the split outer run maps. Its failed-run prefix
is retained without inventing missing manifests.

Each checkpoint_admissions entry has exactly `case_id, checkpoint_id, command_id,
status, observed, actual_exit, manifest_sha256, registry_sha256`. The last three
are null before complete observation/sealing, then exact Exit/hash values; a
nonzero unexpected exit is retained and never replaced by expected exit. Initial
LC0/C5 X0 barriers have manifests, not engine-command admissions. group_observed
has exact keys `compatibility, LC, LC1, LC2, LC3, LC4, LC5, LC6, C5, C5C, C5M,
C5N, C5E` plus the sixteen `X_B, X_N, X_R, X_U` stage keys. Each value has the seven
budget fields. compatibility means Q-only, preserving the old name; LC and C5
are separate parent views. All-compatibility is the Q+LC derived subtotal, never
charged as an additional event. Charge a C5 event once to observed and project it
to its case/stage/C5 group; validate every applicable lower cap without summing
those overlapping views as independent consumption.

BudgetLedger begin/observe/admit_command/charge_group/seal_checkpoint/complete/
quarantine and their validators dispatch these exact C5 maps. Complete requires
observed85/effects23, all source-owned expected control/normal outcomes, full
canonical hashes/termination and no required unknowns. A Valid Fail terminal
still leaves ledger quarantined, with no success settlement or new credit.
New validators reject all extra/cross-profile keys and cannot call success
`complete` merely because failure evidence is well-formed. The finalization path
must support complete negative evidence without discarding it into a generic
exception or inventing success; incomplete evidence stays Invalid.

For C5 failure records only, an uninspectable StateBinding, ServiceBinding or
InputBinding is represented by the entire field null, never a fabricated partial
binding. Required server COUNTERS may be null only when validity=invalid with an
exact uncertainty entry `{field, scope, reason}` where reason is
`required_evidence_unavailable`; client-design unknowns keep their distinct reason.
The original bytes, when available, remain required scan/custody artifacts.
Missing/invalid fields imply omission blocked and sealed false; complete Valid
Fail evidence can seal a negative checkpoint. Unstarted stages/cases have
operation_result blocked, omission blocked, completion_state not_started,
artifact_completeness not_started, no observations and explicit unstarted exits.
C5 control_result enum is pass/fail/blocked/not_applicable: C5C requires pass only
on complete acceptance, fail on complete negative evidence, blocked if incomplete;
normal C5 cases use not_applicable. No old profile receives these failure adapters.

## 10. Exact future owner scope and acceptance matrix

Future runtime material scope is **nine modified existing files, zero new files**
under `infrastructure/auth0_synthetic_proof/`. This is a candidate allowlist, not
current implementation authority. The four old HCL/lock files remain byte/mode
identical. There is no second runner, scanner, helper, dependency, package, CI,
Environment, backend, frontend, extension, migration or product owner.

| Exact repository path | Change | Sole responsibility / interface change | Preservation |
| --- | --- | --- | --- |
| `infrastructure/auth0_synthetic_proof/contract.py` | Modified | Immutable C5 dispatch, commands/maps/caps/grant, exact closed validators and result/failure envelopes; extend source_inventory, packet_suite, parse_cli, validate_run/summary/checkpoint and Budget selection | Old literals/maps/commands/LC2/grant refusal; no caller policy |
| `infrastructure/auth0_synthetic_proof/run_proof.py` | Modified | Fixed compatibility then C5 orchestration; extend create_case/drive/admission/final scans/terminal settlement; one aggregate ledger; explicit complete-negative finalization | Sole public entry; no second suite admission or nested old grant |
| `infrastructure/auth0_synthetic_proof/worker.py` | Modified | `run_c5` and exact c5_environment; shared run_engine/checkpoint/snapshot barriers dispatch C5; plan binding, observed state/effects and complete failure return | Fixed executable/cwd/env and owned tracing; old LC flow unchanged |
| `infrastructure/auth0_synthetic_proof/synthetic_api.py` | Modified | C5 window projection via `C5API` in this same server owner, sharing lifecycle route validation; source-fixed variant map and response observations; preserve actual effect before copy/projection | No service-secret replacement or route/effect widening; original raw wire remains |
| `infrastructure/auth0_synthetic_proof/isolation.py` | Modified | C5 registry/checkpoint path domains and v4 journal envelope, producer barriers, private packet callers; same namespace/tracer/capture implementations | No egress, mirror, ptrace, process, byte or timeout expansion |
| `infrastructure/auth0_synthetic_proof/artifact_scan.py` | Modified | `c5_plan_document`, `c5_state_document`, `validate_c5_drift`, `bind_saved_c5_apply`, response/registry/checkpoint final validation in existing Scanner | ALL/old controls/cache limits and LC2 exact rule unchanged |
| `infrastructure/auth0_synthetic_proof/tests/test_contract.py` | Modified | Dispatch, topology, wire/effects, schemas, budgets/ledger and failure/lifetime regressions | All current contract-test semantics retained; exhaustive three-profile selection replaces only old two-profile cardinality assertion |
| `infrastructure/auth0_synthetic_proof/tests/test_artifact_scan.py` | Modified | Four-channel C5 artifacts/response metadata, plan/state binding, normalization and detector controls | Current cache, actual-format, snapshot/registry and LC2 tests retained |
| `infrastructure/auth0_synthetic_proof/README.md` | Modified | Future exact source/command/native evidence, failure/grant status and residual gates; retain historic provenance | No synthetic Pass, hidden prior failure or claim that documentation was executed |

The future immutable `C5API` is an extension in the existing server, not another
server process or runner. It shares exact HTTP parsing/authorization, durable
writes, ingress accounting and lifecycle state transitions; projection takes a
copy only after effect commit. `run_c5` shares capture, Scanner, registry and
checkpoint primitives. Validators take explicit selected suite and case/stage;
all callers/tests must be updated together. Old `lifecycle=True` shortcuts that
would misclassify C5 as LC must be replaced only where required. No production
behavior is changed under a test-only label.

| Acceptance ID | Required future evidence / controls | Failure disposition |
| --- | --- | --- |
| C5-A01 | Retain all current 80 accepted test semantics, including Q controls, LC34/35, exact LC2 and per-artifact cache; new tests exercise all three immutable profiles and rejection crossover | Required failure stops; no deletion/skips/retry/weakened assertions |
| C5-A02 | Exact four-case order, 25 rows each, 104 checkpoints, thirteen selected positions plus two SELECTs each, 60/16 derived graph; table-to-code equality | Wrong topology/position/count cannot be accepted dynamically |
| C5-A03 | Raw missing/null/empty/nonempty JSON distinctions at every selected position; exact unchanged fields/headers/status/request shapes; wrong field type/key/status/body controls | SDK equivalence cannot replace wire evidence |
| C5-A04 | Real fresh bootstrap and marked N/R/U operations on unchanged fixture, same source/bundle; expected exits, actions, revisions and current/backup/lineage | Unexpected provider rejection/partial effects classified by evidence, never retrospective control |
| C5-A05 | Exact argv/env, absent ambient keys, input/source/fixture/plan hash binding, stale state/input, marker mismatch, stage skip and repeat consumption rejection | No release before positive admission; invalid input cannot reach engine |
| C5-A06 | All required server/producer/IPC/capture/termination signals; duplicate delivery versus distinct arrivals; unknown client fields preserved; extra routes/mutations/TLS/requests rejected | Required loss/unknown Invalid; no zero-retry inference |
| C5-A07 | Stable-lock concurrent admission, exclusive pending, crash/kill, torn write, flush/fsync/rename/directory-sync failures, final hash loss | Reservation remains nonreusable; successful reap does not settle |
| C5-A08 | Original-before-overwrite snapshots; missing/tampered/linked/over-limit originals and copies; append-only registry generations and source-map scope | Snapshot cannot excuse missing original; input role cannot exempt engine bytes |
| C5-A09 | Positive, negative, G/T/V1/V2 old-only/new-only/simultaneous normal-output controls for every new surface; malformed/missing/truncated/oversized/tampered controls | Detector controls are not native omission acceptance |
| C5-A10 | Exact C5 N nine-field metadata rule and masks, empty-drift option, rejected partial/extra/later-stage deltas; old LC2 unchanged | No secret filtering or retrospective normalization |
| C5-A11 | Same-future-source Q0–Q4 and LC1–LC6 once inside new grant; inherited faults/55 controls retain their meaning; no double counting | Compatibility failure blocks all C5/native settlement |
| C5-A12 | Complete native commands, exact wire/effects/state/artifacts, all 139 LC+C5 checkpoint manifests, all four C5 case results, final canonical/terminal scans and source identities | Normal omission Pass requires all mandatory gates; native exit0 alone insufficient |
| C5-A13 | Valid Pass/Valid Fail/Invalid and unstarted suffixes in closed run/summary/terminal schemas; pre-settlement versus external complete ledger tested without hash cycle | Complete failure evidence never invokes success settlement |
| C5-A14 | Current toolchain/platform conditional qualification, affected bubblewrap disposition, exact mirror, owned-family isolation, no uncontrolled endpoints | Failed required platform/security gate stops before mutation; no cap/repin workaround |

Future Python discovery remains the entire two-owner corpus:

```text
<qualified-python> -I -m unittest discover -s infrastructure/auth0_synthetic_proof/tests -p test_*.py
```

Do not predict its future test count or elapsed time. Future exact eight-Python-
owner formatting/lint/type checks and qualified native gate remain mandatory in
the separately approved implementation. No command in this section executes now.

## 11. Preserved product, authentication and data invariants

The current product remains a local Python modular monolith: local FastAPI +
React + CLI, optional loopback unpacked Chrome/Edge WebExtension, filesystem
Automatic Report History and Project Records, browser-local Manual Intake draft,
**30 API operations / 30 health capabilities**. G17AB adds no user capability,
auth route/browser/Cookie/BFF composition, React account UI, PostgreSQL report or
project runtime, filesystem cutover, hosted deployment or selected-source runtime.

Accepted but uncomposed foundations remain AuthDB-1/2A/2B/3A/3B/3C,
SessionSvc-1/2A/2B/3A/3B/3C, OIDC Runtime1/2A/2B including G17N.1/3/4A/4B,
G17U profile, G17W renderer/body, G17Y offline scaffold, P0-BB/F1/F2,
G17Z contract and G17AA bounded C2–C4. Preserved DB inventory is eleven linear
revisions `g16b0001 -> g16v0011`, six business tables, 69 columns, 31 indexes,
25 RLS policies, thirteen production functions, 27 auth-function-owner ACL groups,
eleven auth-runtime EXECUTE signatures, eight capability roles, five environment
login classes, four Engine/Session families, 28 ordered authentication-root
exports and five equality owners. These are retained authority, not DB rechecks.
Earlier invitation/history-head descriptions cannot override later shipped state.

[G17T][G17T] choices stay P1 thin Auth0 profile, A1 authorization decoration,
C1 signed Action attestation, T1 three isolated tenants, I1 permanent production
custom-domain issuer, S1 quiesced single-secret rotation, L1 mandatory local/
optional provider logout, M5 hybrid IaC plus explicit exceptions, D2 sequencing.
The following are hard invariants for every remaining owner:

- Issuer+subject is identity authority; email is contact/collision snapshot.
  No automatic linking/merge. `gmi_verified_email_v1`, IDNA data17.0.0,
  `idna>=3.19,<3.20`, `casefold(NFC(local))`, no second NFC.
- Signup never silently signs in; sign-in never creates an account. Same-K2
  nonce; exact replay does not mean zero factory/UUID calls. No persistent secret
  replay capsule. Provider/model work stays outside database transactions.
- Ordinary OIDC code exchange permits at most one token POST, no automatic retry
  or second-secret fallback. Pre-auth read-only UoW rollback+close. AuthDB-2 exact
  success/unavailable commit+close, unavailable returns no credential, malformed
  rolls back. Runtime3 keeps its operation-specific transaction contract.
  Credential publication requires definite successful commit and clean close.
- A1 sign-in adds only fixed connection; signup additionally screen_hint=signup
  and prompt=login, followed by the same fixed eight standard authorization pairs,
  same intent, scope `openid email`, code/S256. No arbitrary caller query, custom/
  default API audience, refresh flow, UserInfo or JWT-in-SPA.
- C1 exact four keys: v exact int1, configured connection_id, strategy auth0,
  password_method_present exact true. Keep missing/malformed versus policy
  exception/non-bool taxonomy. Action validates client/connection/name/strategy/
  email/methods/organization and sets only the one ID-token claim. pwd proves
  neither fresh password nor MFA. No network/npm/secrets/metadata/role/linking/
  logging/redirect effects.
- Local logout remains mandatory; optional provider logout is separately frozen,
  without raw ID-token/sid retention or back-channel logout.

## 12. Full unresolved responsibility register

This register owns remaining decisions and acceptance, not approval to start
other work. M=Minimum, P=Preferred, X=Post-v1.0/separately gated. Each row contains
current issue/state, authority, hard dependency, tier, next decision/evidence,
parallel eligibility and blocking gate. A dependency is not implied approval.

### 12.1 Proof, platform and custody management

| Owner / issue and current state | Authority / hard dependency / tier | Next decision and required evidence | Parallel / blocking gate |
| --- | --- | --- | --- |
| A-closure: bounded G17AA accepted, five old failures quarantined | G17AA README/G17Z/Section2; historical supplied closure; M proof prerequisite | Preserve distinct grant/83-hash/metadata/input denominators and LC3/LC5/refresh semantics; new-source compatibility evidence required for C5 | Source review yes; full L3 and C5 acceptance |
| A-integrity: LC2/cache/checkpoints/registry/source identities accepted within bounds | G17AA exact amendment; original thirteen-file sources; M | Keep exact masks, per-artifact cache and producer accounting; prove new scopes with originals and failure controls, never broaden existing exception | Scanner/contract design yes; L3 |
| A-settlement: pre-settlement projections and final external ledger separated | Current Budget/G17Z/Section8; complete required native evidence; M | New exact grant/source binding; durable reserve/quarantine/complete acceptance; no old grant revival | Design yes, execution separate; native/L3 |
| A-custody: private retention/cleanup not independently reverified | Existing custodian contract; explicit private access/retention decision; M for selected real custody | Custodian retention disposition and separately approved real-custody acceptance; no old-root access implied | Custody design yes; L4/W4 |
| A-platform: conditional Linux toolchain, affected bubblewrap and exact mirror exception | Master/G17AA and dated official advisory; exact qualification; M | Resolve qualified fixed topology or separately approve repin; package/isolation/owned-family readback; no global security claim | Public design yes; native admission |

### 12.2 All 34 master Proof-P1/P2/L3/L4 rows

The master remains row authority. Accepted portions below do not close broader
rows. For every row, the next bounded contract/approval and complete originals,
observation, detector controls and independent surface review are required before
its full-L3 disposition. M means admissible-path proof or explicit hazard exclusion
needed by selected v1.0 scope, not approval to execute every hazardous operation.

| Row | Issue / current disposition | Authority / hard dependency / tier | Next decision and acceptance evidence | Parallel / gate |
| --- | --- | --- | --- | --- |
| A1 | Static provisioning-token portion accepted | Master/P0-BB; fixed api_token path; M | Preserve static-token exclusion on each new operation/source, not all auth modes | With bounded P1; L3 |
| A2 | Provisioning client-credential/token acquisition remains | Master SDK1/SDK3/OAuth2; exact principal/token graph; M disposition | Freeze acquisition/refresh/retry/artifacts and actual engine evidence separately | Source design yes; L3/L4 |
| B1 | Fresh client portion accepted | Master/P0-BB; CREATE/full read; M | Preserve accepted fresh scope, add operation-specific evidence where expanded | With C5; L3 |
| B2 | signing_keys/encryption_key variants/hazards remain | Master/P-CLIENT; exact schema/flatten; M disposition | Separate computed-sensitive signing_keys from non-Computed encryption_key; empty/nonempty/missing/hazard controls; no claim real Auth0 necessarily emits private keys | Design yes; L3 |
| C1 | Fresh write-only portion accepted | Master/P0-BB; positive marker; M | Preserve actual initial omission, no historic-state purge claim | With C5; L3 |
| C2 | Marker-advance update accepted within G17AA bounds | Master/G17Z/G17AA LC5; accepted marker1 state; M | Preserve one SECRET2, no METHOD, exact update/read/current/backup evidence; S1/real rotation remains separate | Compatibility only; L3 |
| C3 | Same-marker/no-update portion accepted | G17AA LC2/LC3; D not remote equivalence; M | Preserve no LC3 apply and immutable state/input evidence; no wider equality claim | Compatibility only; L3 |
| C4 | Marked refresh-only portion accepted within G17AA bounds | G17AA LC4/LC6; marker1/2 state and saved refresh plan; M | Preserve GET-only/no-mutation, complete prior_state, actual current/backup exclusion; real refresh remains separately gated | Compatibility only; L3 |
| C5 | This exact candidate frozen; runtime unapproved/unimplemented | Sections3–10; future grant/platform/native; M | Four finite variant chains with same-source control and full acceptance; mixed-position policy if full-L3 review requires a separate contract | Design complete; native/L3 |
| C6 | Ordinary-secret guard retained, hazard diagnostics remain | Master/P-SCHEMA; ordinary secret ownership; M disposition | Bounded prohibited-path diagnostic artifacts and exclusion, never normal hazardous success | Design yes; L3 |
| D1 | Import with marker remains | Master/provider import; exact import graph; M disposition | Real import/intermediate state and read artifacts, not fabricated state | Separate bounded P1; L3 |
| D2 | Import without marker remains | Master/provider import/ordinary flatten; M disposition | Intermediate/terminal state and hazard exclusion; marker absence is not write-only assurance | Separate bounded P1; L3 |
| D3 | Legacy ordinary-secret transition remains | Master; historical ordinary state; M disposition | Explicit transition and retained-history exposure; no retroactive purge claim | With D controls; L3 |
| D4 | Historical old-only state/backup/plan retention remains beyond accepted LC | Master/G17AA; original retention inventory; M | Old-only/new-only/simultaneous actual retained surfaces and lifetime | Scanner design yes; L3 |
| D5 | Credentials removal/delete semantics remain | Master/provider Delete; method reset versus revoke; M disposition | Real removal request/effects/state/diagnostics; no routine revoke/cleanup authority | Separate bounded P1; L3/L4 |
| E1 | Single-client data source remains | Master; exact data-source schema/read; M disposition | Returned secrets and all actual state/plan surfaces; admissible or hazard result | Source design yes; L3 |
| E2 | Multi-client data source/pagination remains | Master; pagination/request/token graph; M disposition | Page boundaries, nested records and complete retained artifacts/budgets | Source design yes; L3 |
| E3 | Connection data source remains | Master; nested secrets/enabled clients/hide defaults; M disposition | Exact default/option semantics and nested sensitive response shapes | Source design yes; L3 |
| F1 | Remaining pre-wire failures beyond bounded corrections | Master/F1 history; exact fault admission; M disposition | Finite owned pre-wire faults and no-effect/capture evidence; no unavailable Go collector dependency invented | Design yes; L3 |
| F2 | Commit then response-loss/stall remains broader than corrections | Master/F2 history; durable effects and observed lifetime; M disposition | Actual committed originals, lost response/state/diagnostics and quarantine | Shared capture design; L3 |
| F3 | Partial update/malformed/truncated/error diagnostics remain | Master; real error paths; M disposition | Predetermined errors, partial effects, engine state/backup/diagnostics and Valid Fail/Invalid distinction | Design yes; L3 |
| F4 | Retry statuses/429 reset/timeouts/layers remain | Master/pinned SDK1/SDK3/OAuth2; own new finite observation contract; M disposition | Exact retry graph, uncertainty, ceiling and original delivery; C5 unknown allowance not portable | Design yes; L3 |
| F5 | Nonretryable/404 semantics remain | Master/provider read/error handling; M disposition | Resource removal/state retention versus error outcomes with real engine evidence | Design yes; L3 |
| F6 | Owned redirects/header/egress behavior remains | Master; owned redirect endpoint and explicit egress approval; M disposition | Actual credential-header and redirect originals, no external uncontrolled endpoint | Design yes; L3/L4 |
| F7 | Real-provider sleep/retry/capture/lifetime failures remain | Master; exact owned-family observation; M disposition | Actual timed paths, complete capture/reap and unknown fail-closed accounting | Shared lifetime design; L3 |
| G1 | Existing actual-format coverage accepted only for tested operations | Master/Scanner/G17AA; actual engine artifacts; M | New operations' actual archive/protobuf/msgpack/private formats plus detector controls | Scanner work yes; L3 |
| G2 | HTTP backend persistence failure remains | Master/P2/TF-STATE; real engine and owned HTTPS HTTP backend; M disposition | Actual failed persistence and engine-produced errored.tfstate, no hand-made substitute | Design after capture contract; P2/L3 |
| G3 | Unwritable spill/EmergencyDumpState remains | Master/P2/TF-STATE; actual failure graph; M disposition | Real terminal dump/capture, no hand-made spill, exact conservative settlement | P2 design parallel; L3 |
| G4 | Complete ordinary/temp/cache/unexpected retention remains operation-scoped | Master/ALL/F2/G17AA; complete writable roots; M | All originals/copies/optional absences and limits; unknown binary cannot be clear | Scanner design yes; L3 |
| G5 | Real credentials/backend/resources custody remains | Master L4/G17X; independent explicit credential/live scope; M | Physical secret custody, backend access and selected-resource acceptance, sanitized readback | Custody design yes; L4/W4 |
| H1 | Positive controls accepted only for declared corpus | Master/Scanner; detector paths; M | Positives for each new retained format/surface, distinct normal files still leak | Detector design yes; L3 |
| H2 | Negative controls accepted only for declared corpus | Master/Scanner; complete grammar/absence distinction; M | Clean valid originals, no redaction/unknown-format shortcut | Detector design yes; L3 |
| H3 | Old/new/simultaneous coverage remains operation-scoped | Master/G17AA; all canary channels; M | Old-only/new-only/simultaneous retained actual and detector surfaces | Detector design yes; L3 |
| H4 | Missing/malformed/limit/lifetime fail-closed remains scope-bound | Master/ALL; required originals and owned completion; M | Missing/truncated/tampered/oversized/deadline/sequence/termination controls | Shared controls yes; L3 |

P2 must use the real engine against a task-owned HTTPS HTTP-backend fault model.
Hand-made spill files prove a detector only. HTTP-backend results do not prove
S3, SSE-KMS, IAM, STS or native use_lockfile custody. No state push, recovery
replay or cloud backend action is automatically authorized. Full L3 requires all
34 row dispositions, actual admissible-path acceptance, explicit hazards and
exclusions, complete required evidence and independent surface review. L4 is
independent real-custody acceptance: neither automatic after L3 nor a circular
prerequisite preventing L3's synthetic closure.

### 12.3 Business, authentication, data, sources and hosted owners

Authority abbreviations below resolve through the links at the end. G15 owns the
current Model H promise; G16A owns data/canonical/migration; G16H owns public
registration/session/lifecycle; G16J owns AuthDB decomposition; G17T/V/X own exact
profile, W sequencing and IaC/custody. No row invents actual tenant/account/domain/
region/vendor/price choices. Existing G17U/W/Y foundations are accepted within
their offline/uncomposed limits.

| Owner / issue and current state | Authority / hard dependency / tier | Next decision and required acceptance evidence | Parallelizable / blocking gate |
| --- | --- | --- | --- |
| C-business: W3 actual account/team/legal/security/billing ownership undecided | G15/G16H/G17T/G17V; actual authorized business choices; M | Three isolated environment owners; region/residency, mainland/HK/global-English reachability, plan/entitlements/cost, adoption and exit decisions; documented actual approvals and service evidence | Yes; W4/W8 |
| C-tenant: permanent production issuer and actual settings unprovisioned | G17T I1/T1/G17V W3/W8; domain/DNS/origin/plan choices; M | Permanent custom-domain issuer, DNS/app origin/callback/claim namespace, actual IDs/names/readback; TTL/SSO/password/attack protection/Flexible Identifiers/OTP/reset; key rollover/unknown-kid/outage and unowned-resource handling | Design yes; W4–W8 before BFF freeze |
| D-email: Resend whole-object external-owner exception unapproved | G17X/G17V; explicit exception and selected ownership; M | Decide provider/whole-object owner; DNS/SPF/DKIM/DMARC, From/Reply-To, templates, suppression, quotas and outage acceptance; no silent SMTP/custom-email Action/second-provider fallback | Yes with W3; W4–W8 |
| D-backend: S3+SSE-KMS+native use_lockfile is leading candidate only | G17X/G16A; backend/vendor/account/region/bucket/key/KMS/retention/secret-manager decisions; M | Separate backend and provider custody/permissions; actual encryption/locking/recovery evidence; one object/one owner, environment isolation, no cross-environment terraform_remote_state | Design yes; L4/W4/hosted recovery |
| D-principals: provisioning/login/lifecycle principals and secrets not live accepted | G17T S1/G17X/G16H; separately approved credential/custody scope; M | Audience/permission separation, physical custody/key consistency, quiesce/drain/propagation/canary/rollback, normalizer and mutation-epoch change handling; real sanitized rotation/readback evidence | Design yes; L4/W7/W8/BFF |
| D-Action: renderer/body accepted, deployment/binding unstarted | G17W/G17V/G17X; approved W3/resources and exact artifact; M | Complete reviewed bytes/hash/runtime/version/deployment/binding readback; sole owner for whole ordered bindings. Action ID is not immutable version pin; bound redeploy changes active flow. Roll back by prior-reviewed-bytes redeploy/readback; prevent_destroy does not protect every update | Offline artifact review yes; W4/W5/W6/W7 |
| E-BFF-freeze: separate contract not approved/started | G17T/V/H; W8 permanent production readiness before freeze; M | Freeze disabled/auth0, disabled no-I/O, immutable composition/lifespan/cache close and four Session families; origin/abuse/initiation/transaction Cookie/callback contract; no assumed39/39 inventory | Preparatory review yes, exact freeze after W8; BFF runtime |
| E-BFF-runtime: uncomposed foundations only | Separate future BFF freeze; W8 and runtime approval; M | Runtime3->4 callback sequencing, terminal Cookie clear, bounded redirect/cache/referrer/error handling, definite commit+close before session Cookie, CSRF/same-origin mutation/logout/rotation/inventory/revoke, health/quota/limits/outage; offline/server/security and later browser evidence | Implementation after freeze; 6b/Pre-Gate2 |
| F-React: account/session/recovery UI unimplemented | G15/G16H/future BFF; stable accepted browser contract; M | Signup/signin/verification/recovery, bootstrap/expiry/network/CSRF recovery, no persistent tokens/account oracle, local logout versus provider SSO, session inventory/revoke/rotation, export/deletion/grace comprehension; real Chrome/Edge keyboard/focus/screen reader/200%/native download evidence | UX design yes; 6b/Gates2–3 |
| G-events: AuthDB-4 event/lifecycle convergence remains | G16J/G16H/G16A; authentic provider event and separate least-privilege lifecycle M2M contract; M | Receipts/dedupe/replay/out-of-order, block/unblock/delete/export reconciliation, cross-domain idempotency/partial-effect/recovery acceptance; provider/model work outside DB transaction | Yes with data design; Pre-Gate2/Gate3 |
| G-operator: operator security and breaker remain | G16H/G15; explicit enrollment/MFA/step-up/recovery design; M | No public admin signup, impersonation or routine private-report browsing; registration breaker, audit minimization/access/retention/purge and quota/usage/cost evidence | Yes; hosted security/Gate3 |
| G-deletion: complete lifecycle not delivered | G16H/G16A/AuthDB-4; provider/account/data ownership; M | Request, 30-day grace, cancellation, revocation, finalization, tombstones/reregistration; out-of-order/partial failure and reconciled deletion/export evidence | Yes with migration/data; Gates2–3 |
| H-PG: report/project primary persistence uncomposed | G16A/G15/G12.1–G12.5; owner-bound schema/repositories/UoW/RLS; M | Canonical Markdown/JSON BYTEA exact bytes/hash/count/media/schema; JSONB is projection, not authority; per-user latest-five immutable reports/lineage, v1 read/v2 new save/same-scope regeneration; atomic metadata/artifact/lineage/retention | Yes with AuthDB-4; migration/Pre-Gate2 |
| H-continuity: Project Records and cross-user operations need PG implementation | G16A/current metadata-only records; accepted owner/canonical model; M | Explicit bounded continuity, concurrency and cross-user read/download/delete/regenerate/export; no raw uploads/reviews/provider/model payload persistence; native immutable download parity | Yes; data/Gate3 |
| I-migration: filesystem cutover unstarted | G16A; accepted owner/canonical publication and explicit bootstrap-owner mapping; M | Inventory->plan->stage->verify->activate->cutover; backup-before-import/copy-first, stable IDs/exact bytes/hash/lineage, idempotency/quarantine; no invented fields or v1 rewrite, legacy readonly/no indefinite dual-write, rehearsed rollback. First accepted migration retains source filesystem | Design yes; cutover/Gate3 |
| I-export-delete: end-to-end convergence unstarted | G16A/G16H; AuthDB/data/artifact/Auth0 lifecycle; M | Owner-safe export scope/completeness/status/expiry and partial-failure recovery; deletion consistency across domains and backup-retention disclosure; no secure-erase claim. Browser draft never silently syncs | Yes with lifecycle; Gates2–3 |
| J-OpenCritic: selected conditional first source, no runtime | G15; method/identity/platform/edition/legal-commercial/entitlement acceptance; M candidate | Attribution, bounded model-visible fields, cache/retention/export/delete, cost/quota/exit; report/version/evidence graph, partial/offline and separately approved live acceptance; no default full text or silent substitution | Method/legal yes; new-source/Pre-Gate2 |
| J-IsThereAnyDeal: selected conditional second source | G15; corresponding method/legal/identity gates and source sequence; P, may meet M only by explicit accepted scope | Country-scoped prices/history, not sales; attribution/cache/retention/export/delete/cost/quota/exit, bounded inputs/partial/offline/live and versioned evidence; no fallback | Design yes; its source/Preferred gates |
| J-Gamalytic: selected conditional third source | G15; corresponding method/legal/identity gates and source sequence; P | Attributed estimates, not official sales/revenue; platform/edition and method caveats, legal entitlement, model-visible bounds, retention/export/delete/cost/quota/exit, offline/approved live evidence | Design yes; its source/Preferred gates |
| K-host: hosting/runtime/region/budget/managed PG unselected | G15/G16A/G16H; actual hosting and environment choices; M | TLS/pools/roles/per-environment secrets/domain/reverse proxy/Host-CORS/egress, bounded redacted telemetry/alerts/quota/abuse/audit; no queue/worker unless separately selected | Yes; Pre-Gate2/Gate3 |
| K-recovery: hosted recovery acceptance unstarted | G16A/G15; selected primary store/host/canonical artifacts; M | Encrypted backup/PITR/portable export/isolated restore, restored bytes/hash parity, RPO/RTO, drills/incident/runbook/exit; mandatory restore/rotation security is not Preferred | Design yes; Gate3 |
| K-extension: loopback unpacked current; hosted support undecided | G15/current extension; hosted origin/pairing/session/permissions/update/support acceptance; P | Separate supported-family matrix and browser/native download evidence; no silent loss of browser-assisted families; store distribution separately gated X | Design yes; Preferred/Gate3 |
| L-product: compatibility must remain | G12.1–G12.5/current public/architecture/runtime; all affected new slices; M | History/reopen/download/delete/lineage/regeneration, Custom Preview-before-Run/Structured Review/decision continuity, seven families and explicit selection/no source-truth winner; API/schema/immutable artifacts/native download parity | With each owner; Gates2–3 |
| L-maintenance: retained advisories and accepted maintenance | Bounded-execution/jsdom maintenance/current evidence; affected-owner checks; M | Keep Vite advisory disposition without inventing a CVE; jsdom/Browserslist closure and approved test/timing changes; do not erase CSS/warning/performance-attribution limits or Gate1 Mixed/Narrow | With affected slices; Gate3 |
| L-execution: bounded verification governance remains | AGENTS/bounded-execution; approved executable slice; M | Setup/canonical verifier/proportional checks; heavy top-level suites serial, internal config unchanged without scope; absence != empty; policy/OS206/stdin/environment/test failures distinct; old external roots untouched | Governance review yes; every execution/delivery gate |

## 13. Product scope, parallel roadmap and Release gates

The selected promise remains **Bounded Hosted Research Workspace v1.0** under
**Model H — Privately Hosted Individual-Account v1.0**. Private means isolated
user workspace/data, with public verified-email self-registration; it is neither
invitation-only registration nor a repository-visibility decision.

| Tier | Preserved promise |
| --- | --- |
| Minimum | Individual verified accounts; accepted profile/tenant/Action; BFF opaque sessions/Cookie/CSRF/same-origin; React account/session/recovery; operator MFA/AuthDB-4/lifecycle; PG owner-isolated report/project primary data; migration/cutover/rollback; export/delete; quota/rate/abuse/audit; hosted secrets/TLS/observability/recovery; at least one fully accepted new source dimension; internal formative and Gates2–6 |
| Preferred | All three selected sources independently accepted; separately accepted optional provider logout; maturity beyond minimum security/rotation/recovery; hosted extension only after support acceptance |
| Post-v1.0 / separately gated | Teams/organizations/sharing/billing; social/enterprise/linked identities; ordinary-user MFA unless separately selected; back-channel logout; local-cloud sync/offline accounts; general crawling/arbitrary URLs/more sources; bilingual UI/generated-report switching; browser-store distribution; unselected object storage/large artifacts |

Automatic email linking remains forbidden. Minimum security, rotation and restore
cannot be downgraded to Preferred. Zero accepted new source requires an explicit
product rebaseline. UI/report prose remains English; identity/profile metadata
supports en/zh-Hans and Steam reviews English/Simplified Chinese. Language is not
nationality, residence, region or representative market evidence. Loopback
unpacked extension, hosted extension and store distribution are three scopes.

### 13.1 Hard dependencies and permitted parallel design

| Work line | Preserved sequence and convergence |
| --- | --- |
| Proof/auth | G17AA accepted -> G17AB contract -> separately approved C5 implementation/native acceptance + remaining bounded Proof-P1/P2 -> full L3 disposition and independently approved real custody/credential work; combined with W3 business/tenant/region/domain/plan and approved Resend/backend/custody -> W4 real configuration -> W5 sanitized source/version/code/hash/binding/drift readback -> W6 accepted non-production harness -> W7 provider-only development/pre-BFF staging6a -> W8 permanent production issuer/domain/plan/region zero-user readiness -> separate BFF exact-contract freeze -> BFF runtime -> React -> browser staging6b |
| Data/lifecycle | AuthDB-4 + PG Report History + PG Project Records -> owner/canonical publication -> migration/verification/activation/cutover -> rollback -> export/delete convergence |
| Sources | OpenCritic method/legal -> separately approved runtime/offline/live -> ITAD corresponding gates -> Gamalytic corresponding gates |
| Hosting | Hosting/region/domain/managed PG/secrets -> TLS/egress/quota/audit/observability -> backup/PITR/isolated restore/artifact parity -> incident/recovery drills |
| Product convergence | Accepted account + owned data/migration/lifecycle + accepted source(s) + hosted security/recovery -> internal formative -> Gate2 -> Gate3 -> Gate4 -> Gate5 -> Gate6 |

W8 precedes BFF freeze. Provider-only6a needs no BFF; browser6b is downstream, not
a circular prerequisite for that same BFF implementation. P2 design may proceed
once shared capture is clear, with execution separately approved. W3, data,
lifecycle, source-method/legal and hosting design need not wait for all proof.
This document preserves these parallel permissions to plan, but starts none of
those other work packages. L4 remains independent of synthetic L3 closure.

### 13.2 Gates and unchanged estimates

| Gate | Current state and required acceptance |
| --- | --- |
| Gate1 | G14.2 Closed, Overall Mixed/Narrow; retained limitations, not hosted clean Pass |
| Pre-Gate2 | Included-scope architecture/threat model, account/browser, PG/migration, accepted source/legal/live, hosted operations/recovery and internal formative convergence |
| Gate2 | Mandatory, unapproved, unstarted. At least three non-developer participants and four games total; accounts/recovery/research/evidence/save/reopen/download/delete/regeneration/lineage/session-source failures/export-delete comprehension. Developer/Codex/ChatGPT proxies do not count |
| Gate3 | Technical/security/dependencies/licenses/vulnerabilities; auth/Cookie/CSRF/RLS/operator/cross-user; Windows/Chrome/Edge/accessibility/200%/native download; PG/migration/rollback/backup/PITR/restore/artifact parity; export/delete/source legal/live/cost/quota/recovery |
| Gate4 | Independent repository visibility decision; private workspaces do not answer it |
| Gate5 | Exact main/tree/scope/IdP/PG/migration/source/support/API/schema; security/user/legal/live/restore evidence; artifact IDs/hashes, upgrade/migration/rollback/limitations |
| Gate6 | Separately approved executable Release-qualified tag/Release/assets/readback contract; no current tag name/date/assets approved |

| Inherited estimate view | Minimum | Preferred / wider view |
| --- | --- | --- |
| Gross remaining | 34–61 | 41–72 |
| Critical depth | 14–24 | 16–27 |
| Parallelizable equivalents | 20–37 | 25–45 |
| Authentication | 9–14 | 11–17 |
| AuthDB-4 | 4–7 | Included in data, not additional |
| Complete database/data before hosted recovery | 11–18 | Same retained data view |
| Database including managed PG/backup/PITR/restore | 13–22 | Same retained recovery view |

These are inherited scope estimates, not dates or exact countdowns. Different
views are not additive. AuthDB-4 is already included in the data subtotal. This
docs-only freeze does not mechanically subtract one or change the DB countdown.
No new estimate is issued without unique-owner deduplication and before/after/
overlap evidence. Q/LC/case/SQL revision/table counts are not material-slice counts.

## 14. Documentation acceptance and stop state

This slice's actual verification is bounded to Git identities/ancestry/modes,
approved Markdown bytes and original-prefix preservation, literal edit readback,
UTF-8/no-BOM/LF/final newline, headings/tables/fences/inline code, local links and
actual owner paths, pinned source locators, and command/response/effect/budget/
state/schema cross-checks. Full material diff, privacy, status vocabulary and
non-material preservation are required before delivery. S records actual first-
push evidence. Final native/GitHub readback checks M/S identities, five-path scope,
material and non-material blobs/modes, local-only feature at M, actual task/primary
worktree status and unchanged fixed v0.9. Redundant final-static batches without
new evidence are not automatic prerequisites.

One later composite read-only PowerShell/.NET text/Git verification command was
rejected before process creation with `blocked by policy`. It executed no checks
and was not split, wrapped, encoded or replayed. This batch is **BLOCKED — NOT
PASSED**. Earlier successful literal writes, exact readbacks, original-byte prefix
comparisons and complete incremental diffs remain the direct evidence. Headings,
tables, inline code/fence boundaries, known owner/link locators and contract
arithmetic were reviewed from those actual readbacks; no automated Markdown or
composite-validator pass is claimed. Independent native Git delivery/object checks
remain required and are not replaced by this blocked batch.

Scoped governing sections and all thirteen proof source/test/fixture owners were
read for their responsibilities; this is not a claim to reread every historical
line in every authority. Public README/architecture/sample/positioning/demo scope
was reviewed for impact; their current local30/30 and uncomposed/planning language
requires no write in this slice. The accepted proof README is deliberately
preserved; later authority records the supplied G17AA review relationship.

All runtime/test/package/WSL/Terraform/provider/TLS/DB/browser/live/Gate2 gates in
this turn are **OMITTED — NOT PASSED**. This includes Python/unit/Ruff/mypy,
backend/CLI/full suites, Node/frontend/extension/build, Setup, native/platform
qualification, private evidence hashes, executable package signatures, real
Chrome/Edge/200%, provider resources and DB inventory re-execution. Historical
G17AA tests/native retain Section2 provenance. The three WSL worktree statuses
are separately user-waived/unverified, not clean passes. No private evidence,
credential, session/security log, old grant/root or live service is accessed.

On successful B->M->S delivery, stop for independent **G17AB documentation
closure/readiness review**. The candidate has fixed topology, injection positions,
argv/env, state/effects/exits, ALL artifacts, observation, schemas, owners,
limits/grant/settlement and mandatory acceptance. Future actual IDs/hashes/times,
observations and local platform facts remain future evidence, not missing design
choices. C5 runtime/native still requires separate explicit approval; no successor
implementation prompt, extra correction stage, grant or execution starts here.

## 15. Governing and pinned source locators

[MASTER]: auth0_synthetic_provider_secret_state_omission_proof_contract.md
[G17AA]: ../infrastructure/auth0_synthetic_proof/README.md
[G17Z]: phase_6g_g17z_auth0_write_only_credential_lifecycle_proof_contract_freeze.md
[G15]: phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md
[G16A]: phase_6g_g16a_postgresql_persistence_canonical_artifact_and_filesystem_migration_architecture_freeze.md
[G16H]: phase_6g_g16h_managed_oidc_provider_selection_verified_email_self_registration_opaque_session_cookie_csrf_and_account_lifecycle_architecture_freeze.md
[G16J]: phase_6g_g16j_authentication_database_mutation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md
[G17T]: phase_6g_g17t_auth0_provider_profile_and_hosted_authentication_composition_contract_freeze.md
[G17U]: phase_6g_g17u_auth0_provider_profile_runtime_foundation.md
[G17V]: phase_6g_g17v_auth0_tenant_convergence_and_post_login_action_artifact_contract_freeze.md
[G17W]: phase_6g_g17w_offline_auth0_post_login_action_artifact_foundation.md
[G17X]: phase_6g_g17x_auth0_iac_engine_provider_resource_coverage_and_state_secret_contract_freeze.md
[G17Y]: auth0_iac_offline_scaffold_contract_acceptance.md
[BOUNDED]: maintenance_codex_bounded_execution_and_failure_classification.md
[JSDOM]: maintenance_jsdom_test_dependency_chain_upgrade.md
[LCHCL]: ../infrastructure/auth0_synthetic_proof/cases/credential_lifecycle/main.tf
[LCLOCK]: ../infrastructure/auth0_synthetic_proof/cases/credential_lifecycle/.terraform.lock.hcl
[PMOD]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/go.mod
[PSUM]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/go.sum
[PCLIENT]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource.go
[PFLAT]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/flatten.go
[PCRED]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_credentials.go
[PSCHEMA]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_credentials_schema.go
[PTEST]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_credentials_test.go
[SDKCLIENT]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/client.go
[SDKREQUEST]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/management_request.go
[SDKHTTP]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/internal/client/client.go
[SDKTEST]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/client_test.go
[GOJSON]: https://github.com/golang/go/blob/go1.25.8/src/encoding/json/decode.go
[TFWRITER]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/plans/planfile/writer.go
[TFJSON]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/command/jsonplan/plan.go
[TFCONTEXT]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/context_plan.go
[TFINSTANCE]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/terraform/node_resource_apply_instance.go
[TFSTATE]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/states/statemgr/filesystem.go
[TFAPPLY]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/backend/local/backend_apply.go
[BWRAP]: https://github.com/containers/bubblewrap/security/advisories/GHSA-pxhw-h44j-8pfx

Governing detail remains [G15][G15], [G16A][G16A], [G16H][G16H], [G16J][G16J],
[G17T][G17T], [G17U][G17U], [G17V][G17V], [G17W][G17W], [G17X][G17X],
[G17Y][G17Y], [G17Z][G17Z], [G17AA][G17AA], [bounded execution][BOUNDED] and
[jsdom maintenance][JSDOM]. This subordinate C5 contract does not supersede their
unrelated product, credential, data, security, verification or delivery boundaries.
