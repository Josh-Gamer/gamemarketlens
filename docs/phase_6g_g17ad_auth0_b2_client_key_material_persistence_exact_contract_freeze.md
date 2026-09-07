# Phase 6G-G17AD — B2 Client Signing/Encryption Field Persistence Hazard Exact Contract Freeze

2026-09-08. Approved docs-only implementation and planning-only exact-contract
freeze. **Decision: one bounded B2 candidate is ready for separate implementation
approval, subject to unexecuted platform, native, observation and hazard acceptance.**
This is not B2 runtime/native Pass, full B2 closure, full L3/L4 closure or production
admission. Independent G17AD closure/readiness review remains pending.
No successor phase number, grant, native admission or provider resource is created.

## 1. Authority, actual preflight and delivery

[Master][MASTER] Sections 4–6 own ALL, the 34-row matrix and the distinction between
normal omission and forbidden-path controls. [G17AB][G17AB] Sections 11–13 remain
the complete inherited product/remaining-work authority. This document refines
only B2 and records the supplied G17AC closure. C2–C4 and C5 are not refrozen.

| Identity | SHA | Tree | Sole parent |
| --- | --- | --- | --- |
| Starting B / G17AC S | `ecaa7d549343423299b985e8971fcca3adb67741` | `cae0e35dc0d2fa1da08ad989b3188ce7ba7ad099` | `bdc8846dacd5663400e4396675e06541827699e0` |
| G17AC M | `bdc8846dacd5663400e4396675e06541827699e0` | `84636d2b9691ace3741003cdeb43bf0fd72e896c` | `cc00f834b900760837026b51f9610c517de7e574` |
| G17AC B / G17AB S | `cc00f834b900760837026b51f9610c517de7e574` | `ca1900c1f6b563f087ed08a93edaa3a4ae51fa2e` | `d5c0d3dfa41b00e2ff5cdde42b0be49fb4f1aba9` |

Titles respectively: `docs: record Phase 6G-G17AC push status`,
`feat: add Phase 6G-G17AC C5 secret-response proof`, and
`docs: record Phase 6G-G17AB push status`. GitHub main was read first.
Fresh native fetch, HEAD/local main/origin/main/FETCH_HEAD and direct HTTPS
origin agreed at B; main ahead/behind was 0/0. Actual preflight found 33 registered
worktrees: 30 Windows statuses clean, including task and actual primary main;
three historical WSL working-directory statuses remain unverified under the
supplied narrow exception. No ownership/security configuration was changed.
No G17AD branch, authority path, open PR or operation/lock conflict was found.
The existing clean detached task worktree received only the approved local branch
`codex/phase-6g-g17ad-auth0-b2-key-material-contract`.

G17AC B->M is nine existing modified paths, +6850/-480; M->S is the two status
paths, +132/-1. Aggregate is two linear commits, eleven existing modified paths,
+6982/-481, no added/deleted/renamed paths. Tree comparison verifies non-material
preservation and S preservation of the thirteen-file proof tree. The actual
B blobs below were checked with native Git; all are mode100644.

| B owner, relative to proof root unless stated | Git blob |
| --- | --- |
| README.md | `160c882118bdbc4b4cb4b66ec0a9bae01b989395` |
| run_proof.py | `b8a406026fba27073872a045cdf2af6fd3ace7c6` |
| artifact_scan.py | `e596ee5aae3eb75d85a8297f20986b3d0121433d` |
| contract.py | `27a70ce5a88d011adc7a3686036527ea9f2e5fa9` |
| worker.py | `0c1eac55ee1d8873c5c99ad1545a131f52c29ce0` |
| synthetic_api.py | `b40e9edeb32507d3ea92076eee91b42fe772bd3e` |
| isolation.py | `d367c5e1e4e5f46f17131476b9e32da24902a37c` |
| tests/test_contract.py | `cd1fc704ba25d2f42d91d2ec4ec4cbcf9d5b809d` |
| tests/test_artifact_scan.py | `03d00ed327911104ab3a4dd7cb3e665937a6e268` |
| repository AGENTS.md | `779477b4c1eb03611097af84539386293ff0ab21` |
| Master | `a99ffd68eddad86008f03edd4892481673b1ec27` |
| G17AB | `d87b63ac285a90ffa4df0b4751caeff2a846b478` |
| G17Z | `eb98d0f4cbc273b9a23b06e6c8b746d749cb7f5d` |

G17AD M owns exactly this new Markdown, append-only AGENTS and append-only Master.
Every original byte of both appended files is a complete prefix. M does not
touch handoff/history. After its first main-only push and readback, S owns only
PROJECT_HANDOFF.md and docs/history/milestone_history.md. Aggregate: five paths,
one new/four existing Markdown. All thirteen proof files including README, all
other contracts, infrastructure/auth0, product/public docs, backend/frontend/
WebExtension, tests/fixtures/dependencies/locks/config/Environment/CI/migrations
retain their B blobs/modes.

Delivery is B -> M -> S, direct fast-forward through actual primary main, twice
using `git push --no-follow-tags origin refs/heads/main:refs/heads/main`.
M title: `docs: freeze Phase 6G-G17AD B2 key-material proof contract`;
S title: `docs: record Phase 6G-G17AD push status`. Remote must remain B before
M's update/push and M before S's push. M parent=B; S parent=actual M.
No force, rebase, cherry-pick, merge commit, remote feature or PR. S records actual
M/first-push facts, never its own SHA, second-push success or independent closure.
No third recursive status commit. Current B is not a future runtime baseline.

Fixed v0.9 was read only: tag `v0.9-provider-neutral-game-research`, annotated
object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`; Release370723421,
`v0.9 — Provider-Neutral Game Research`, published, non-prerelease, latest,
zero custom assets. The tag object owns its target; target_commitish=main does
not identify it. This slice changes no tag/Release/version/visibility/assets.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 2. Supplied G17AC independent closure and historical evidence

The supplied independent source/contract conclusion is:

> Pass — G17AC bounded C5 implementation, repaired source/contract consistency
> and delivery accepted. No blocking correction was identified before the next
> separately scoped work package.

It accepted B/M/S and nine-file material scope, the fixed C5C/M/N/E graph, prepared
search bytes, independent primary-error retention, verified-manifest projection,
independent physical-copy scanning/custody/accounting, full-scale record round
trips, finalization versus external settlement, and repository-recorded repair-2
native acceptance. It read the current README and full public runner, relevant
other owners/call chains/regressions, GitHub identities/diffs, B2 pinned schema/
docs and the public bubblewrap advisory. It did not rerun 105 tests/static/native,
rehash 8,916 private files, recheck local worktrees/binaries/signatures/retention,
prove the whole repository bug-free or close Proof-P1/P2/L3/L4/real Auth0/hosted.

[The unchanged README][PROOF] records two additional repair/run approvals.
Those historical approvals are accepted without requesting private chat evidence.
They do not authorize a fourth G17AC admission or any G17AD execution.
Its pending-review language is delivery-time history, superseded only by this
supplied bounded closure relationship.

| Historical attempt | Preserved disposition |
| --- | --- |
| First | Finalization Invalid; profiling supports extra work from repeated search-byte encoding. The primary exception was overwritten; its exact code is unknown, not retrospectively scanner_deadline |
| Repair-1 | Invalid, preserved json_limit: 170325-node summary exceeded 100000; full evidence-scale tests had been insufficient |
| Repair-2 | Separately approved third single native admission completed; two failed grants remain quarantined, with their hashes/reservations unreusable |

Historical final acceptance: 105 tests/34.711s and eight-file format/lint/strict
mypy; CLI0, terminal valid_pass, external ledger verified_complete; 155 admissions
=154 Terraform commands+Q0 probe. Each C5 chain:25 commands,13 selected responses
plus2 SELECTs; total139 checkpoints/556 producer windows,60 raw C5 responses,
7133 snapshot bindings,8916 regular files/242237807 bytes; summary1810 entries/
49064 nodes/598824 bytes;14 owned families reaped;13 sources/1195 bundle entries
checked. These are repository-recorded evidence, not G17AD measurements.

| Historical final-grant scope | HTTP | TLS | TLS-fail | Effects | Additional | Reconciliation | IPC |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Q | 6 | 5 | 4 | 3 | 0 | 0 | 21 |
| LC | 19 | 7 | 0 | 4 | 0 | 0 | 43 |
| C5 | 60 | 20 | 0 | 16 | 0 | 0 | 124 |
| Whole repair-2 grant | 85 | 32 | 4 | 23 | 0 | 0 | 188 |

These are not three-grant cumulative counts. Regular files are not all normal
outputs; producer windows are not independent producers. Tool-display truncation
is not retained-file truncation. File timestamp intervals and outer tool duration
are not exact child runtime or a new benchmark. Executed code/test/fixture bytes
correspond to M; only README reporting was added afterward. Josh-Gamer custody,
0700/0600 and seven-days-after-review retention remain historical records, not
private-file checks performed here. No cleanup or retention job is scheduled.

## 3. Pinned source ledger and six distinct layers

Public source reads: **2026-09-08 Asia/Shanghai**. The bubblewrap advisory was
read during this session before 01:48:26 +08:00 (17:48:26 UTC on September7).
Source reading is not upstream test execution, binary qualification, SDK memory
observation or actual Auth0 service behavior.

Pins: provider1.56.0=P `573bb7646fdcd2b4bb19064c36ae5622dfe0e876`;
go-auth0 v1.48.0=S `166846b5ac14a12faeef4d0c69e54dc034424b7e`;
Terraform1.15.9=T `87488977e32a400445e0c0b4d95c0713a5eee941`.
Each following row's retrieval date is September8. Linked exact paths and named
symbols, together with these full identities, form the source locator contract.

| sourceID | Version/commit and exact path/symbol | Load-bearing conclusion | Evidence limit |
| --- | --- | --- | --- |
| P-MOD | P, [go.mod][PMOD]/[go.sum][PSUM]; expand.go imports | Client uses go-auth0 v1.48.0, plugin SDK v2.40.1, go-cty v1.5.0; v3.3.0 is a separate dependency | Declarations/imports, no package or compiler attestation |
| P-SCHEMA | P, [internal/auth0/client/resource.go][PCLIENT], New | signing_keys: computed, sensitive TypeList of generic maps; encryption_key: optional TypeMap(string), Default nil, neither Computed nor Sensitive nor WriteOnly | Field types do not prove secret exclusion |
| P-DOC | P, [docs/resources/client.md][PDOC] | Signing material described as public certificates, including PKCS7; encryption field is WS-Fed configuration | No claim real service emits private keys |
| P-EXPAND | P, [expand.go][PEXPAND], expandClient/isEncryptionKeyNull/fetchNullableFields; [internal/value/value.go][PVAL], MapOfStrings | Encryption comes from raw configuration; absent/null -> nil, empty -> pointer to empty map; null-valued map members skipped | Raw-config distinction is not an API response guarantee |
| P-FLAT | P, [flatten.go][PFLAT], flattenClient | signing_keys assigned directly; encryption is assigned only when pointer nonnil AND map length zero | Nonempty response does not imply state assignment; absence does not purge configuration |
| P-CRUD | P, resource.go createClient/readClient/updateClient | Create POST then800ms and separate full GET; Read flattens new GET object; Update nullable PATCH when needed, typed PATCH then200ms and separate GET | POST/PATCH response alone is not target flatten coverage |
| S-MODEL | S, [management/client.go][SDKCLIENT], Client/ClientManager.Create/Read/Update/CleanForPatch | SigningKeys []map[string]string; EncryptionKey *map[string]string, both omitempty; Create/Update reuse supplied object, Read uses a new pointer-to-pointer; CleanForPatch does not sanitize these fields | Generic string-map representability is not real service behavior |
| S-REQUEST | S, [management_request.go][SDKREQ], NewRequest/Request | JSON request encoding; successful nonempty/non-whole-{} body unmarshals through payload; error/decode failures propagate | No client attempt/retry observation from source |
| GO-JSON | Go1.25.8, [decode.go][GODEC]/[encode.go][GOENC], Unmarshal/object/array/indirect/isEmptyValue | Missing preserves existing fields; null nils pointer/slice; [] replaces slice; {} reuses an existing map without deleting entries; nil pointers omitted, nonnil pointer-to-empty-map encodes {} | Versioned language behavior; not a rebuild/native pointer probe |
| SDK-SET | plugin SDK v2.40.1, [field_writer_map.go][SDKSET], setList/setMap | Complete list/map writes replace their writer subtree; generic values are retained, not filtered by public-cert vocabulary | Provider/core final bytes still require native inspection |
| T-PLAN | T, [planfile/writer.go][TFWRITER]/[config_snapshot.go][TFCONFIG]/[tfplan.go][TFPROTO], Create/writeTfplan | Saved archive contains plan, current/prior state, configuration sources and locks; non-ephemeral variables and private changes have actual payloads | Raw/structured whole archive inspection mandatory |
| T-JSON | T, [jsonplan/plan.go][TFJSON], Marshal/marshalPlannedValues | Variables, refreshed prior_state, drift and planned actions are different surfaces; refresh-only values reside in prior_state | Show JSON cannot replace state/ZIP originals |
| T-STATE | T, [statemgr/filesystem.go][TFSTATE], WriteState/writeState/SetBackupPath | Backup is pre-write state when changed; lineage preserved, serial increments for changed state | Actual lineage/serial/hash must be recorded, not predicted |
| T-ERROR | T, [backend/local/backend_apply.go][TFAPPLY], opApply/backupStateForError | Written state and diagnostics both matter; failure can spill errored.tfstate or emergency terminal state | Deliberate backend faults remain P2, not selected here |
| U-TEST | P, [resource_test.go][PTEST]/[flatten_test.go][FTEST]; S, [client_test.go][SDKTEST] | Resource tests assert signing list count1 and encryption count0; relevant SDK Create/Read/Update paths exist; inspected flatten tests do not exercise B2 matrix | No complete B2/hazard/ALL proof; tests were only read |
| PLATFORM | [GHSA-pxhw-h44j-8pfx][BWRAP], published2026-08-26 | Selected bubblewrap0.11.0 is affected by <0.12.0 setup symlink issue; fixed0.12.0 | Fresh fixed-topology qualification required; no general safety or upgrade claim |

Normal public bytes, forbidden normal secret channels, declared hazards, SDK
parsing, provider flatten and actual engine persistence remain separately
labelled. Sensitive display, ephemeral, write-only, at-rest encryption and TLS
are separate properties. C5 client_secret omission proves neither B2 field safe.

### 3.1 Exact decoding and assignment matrix

| Field/context | Missing | JSON null | Empty collection | Nonempty string map |
| --- | --- | --- | --- | --- |
| SigningKeys on fresh Read object | nil slice | nil slice | new empty slice for [] | complete []map[string]string, including arbitrary string keys |
| SigningKeys on reused Create/Update object | retain prior slice | clear slice | replace with [] | replace elements; no public-key whitelist |
| EncryptionKey on fresh Read object | nil pointer, skip Set | nil pointer, skip Set | nonnil pointer to {}, Set empty map | nonnil pointer with length>0, skip Set |
| EncryptionKey on reused nonempty request object | retain request map | nil pointer | {} reuses map and keeps existing members | merge response members into existing map, retaining absent members |
| Provider ResourceData after full Read | signing Set always; encryption skipped preserves prior/configured value | same encryption skip | signing clears; encryption explicitly clears | signing retained; encryption response ignored, configured content can remain |

Read allocates a new Client each time. Create/Update response reuse is only a
source-derived SDK expectation; create/update then issue an independent Read
which owns flatten coverage. No B2 target is an ID-only SELECT. No client PATCH
is selected in this first candidate: configuration deletion could invoke
fetchNullableFields plus typed PATCH and belongs to the precisely retained B2
follow-on, not an implicitly started D3/import program. Null is included only at
two useful boundaries: a nonempty configured encryption value followed by a new
null Read, and a previously populated signing list followed by empty/null Reads.
Missing and null are equivalent only at a new SDK object's pointer layer; raw
wire forms and every actual operation remain separately verified.

## 4. One finite candidate, inputs and response topology

Suite **`client-key-material-b2-blackbox`**, profile
**`client_key_material_b2_blackbox_v1`**. Literal order:
Q0-peer/Q0 -> Q3 -> four Q4 controls -> Q2 -> Q1 -> LC1–LC6 ->
C5C B/N/R/U -> B2M -> B2P -> B2S -> B2C -> B2H.
One fresh namespace per B2 case, one service object, one live state/lineage, one
HOME/work/TF_DATA_DIR for its entire chain. No bootstrap/reset between stages.
Classification is immutable before launch; B2S and B2H are forbidden-path
diagnostics from the outset, even while their initial checkpoints are clear.

### 4.1 Future fixture and fixed input responsibility

Select one B2-only client fixture, because a credentials resource adds unrelated
SELECT/METHOD/SECRET calls and no B2 client-flatten coverage. Future new paths:

- `infrastructure/auth0_synthetic_proof/cases/client_key_material/main.tf`
- `infrastructure/auth0_synthetic_proof/cases/client_key_material/.terraform.lock.hcl`

The lock is byte-identical to the current credential_lifecycle lock (blob
`b032b12236b7a95faf26355b83951415a0a40b69`); Terraform=1.15.9,
auth0/auth0=1.56.0, existing authenticated h1/zh only. No new package resolver.
The HCL has only terraform requirements, domain variable, ephemeral+sensitive
provisioning_token variable, the unchanged static api_token provider block and
one `auth0_client.synthetic`. It has no credentials/data/output/import/backend/
provisioner/lifecycle-ignore block. Its fixed client values are the existing
regular_web name/is_first_party/oidc_conformant/grant_types/RS256 values below.

Freeze B2's own normalization discipline in the fixture: explicitly declare
client_aliases, allowed_logout_urls, allowed_origins, allowed_clients, web_origins,
async_approval_notification_channels and organization_discovery_methods as [];
client_metadata as {}; jwt_configuration.scopes as {}. These are public, empty
configuration values. They remove the unknown/null inputs behind the historical
nine-field normalization. **No LC2/C5-N nine-field drift exception applies to B2.**
Any unrelated drift is a semantic failure; native disagreement is a stop, not
permission to add a normalization rule afterward.

The only variable B2 resource argument is
`encryption_key = var.b2_encryption_config`. Its variable type is map(string),
nullable=true, default=null, sensitive=true, ephemeral=false. The B2M/B2S
binding is null (semantically undeclared); B2P is {}; B2C is the public map EC;
B2H is the explicitly forbidden synthetic map EH. These five assignments are
fixed worker selectors, not public flags. There is no dynamic HCL edit or tfvars
file; each value is passed through the allowlisted TF_VAR_b2_encryption_config
environment as canonical JSON. A sensitive non-ephemeral input is legal Terraform
syntax and can be persisted; it is not presented as secure input omission.

Each B2 worker uses fresh normal token T and server-generated ordinary secret G,
with existing 24-random-byte hexadecimal canary construction. Only B2S adds
independent HS (signing hazard) and ER (response-only encryption exclusion probe);
only B2H adds independent HE (configured encryption hazard). These are synthetic
ASCII markers generated only by a future approved worker, never actual keys.
Shape `PEM_SHAPE(H)` means a fixed PRIVATE KEY header, LF, that channel's
non-cryptographic ASCII canary, LF, matching footer and LF. It is deliberately
not valid private-key DER and is never used for signing/decryption. No value is
generated by this freeze.

P is the actual public PEM of that case's existing synthetic server certificate;
PC is the actual public PEM of its existing synthetic CA certificate. Require
valid x509 public certificates, unequal hashes and zero secret-channel substrings.
Existing certificates() owns their future generation and custody; no additional
key generation or certificate fixture is introduced for B2. PS=[{"cert":P}],
EC={"cert":PC}, EP={"cert":P}, SH=[{"cert":P,"private_key":PEM_SHAPE(HS)}],
ERMAP={"cert":PEM_SHAPE(ER)}, EH={"cert":PEM_SHAPE(HE)}.
Public P/PC are not secret canaries, even though signing_keys is Sensitive.
PEM_SHAPE channels are predeclared adversarial strings, not evidence that Auth0
returns a private key. PKCS7 packaging and multi-element/multi-map permutations
remain explicit follow-on responsibilities; this first candidate uses valid
public PEM, one signing-list element and one/two map entries only.

Inputs record classes before any command: helper, public_material,
wire_effect_custody, hazardous_configuration and existing unsafe_control.
Only exact source-owned private paths can receive these roles. Wire/effect
originals may legitimately contain T/G/HS/ER/HE; engine-produced copies remain
outputs and are evaluated under Section6. A legal hazardous input is not a blanket
exception for plan/config/state copies. Existing Q/LC/C5 channels and controls
retain their old maps. All actual suite secret channels enter final Scanner
union; no prior channel or artifact is removed.

### 4.2 Exact request, service and response objects

B2 has exactly two routes: POST /api/v2/clients and full GET
/api/v2/clients/gmi-synthetic-client with no query and empty GET body.
Each B_apply receives ordinal1 POST (201), ordinal2 full GET (200); each later
plan receives ordinal1 full GET (200). Other commands receive zero HTTP.
No SELECT, PATCH, DELETE, token route, redirect or retry program is selected.

The exact CREATE JSON has the following twelve keys, with jwt_configuration
exactly two keys. Whitespace/key ordering follows the existing JSON encoder;
comparison reparses the complete retained body, rejects duplicate/extra keys
and also preserves original bytes. Configuration contributes encryption_key as
a thirteenth key only for B2P/B2C/B2H, with value {}/EC/EH respectively.

~~~json
{
  "name": "gmi-synthetic-client",
  "app_type": "regular_web",
  "is_first_party": true,
  "oidc_conformant": true,
  "grant_types": ["authorization_code"],
  "jwt_configuration": {"alg": "RS256", "scopes": {}},
  "token_endpoint_auth_method": "client_secret_post",
  "client_aliases": [],
  "allowed_logout_urls": [],
  "allowed_origins": [],
  "allowed_clients": [],
  "web_origins": []
}
~~~

P-EXPAND suppresses empty async_approval_notification_channels and
organization_discovery_methods on the wire. Empty client_metadata has no changed
members and is omitted by expandClientMetadata. These three empty fields are
present in the source-owned service response base to stabilize public readback.
All other response base keys are exactly CREATE above plus
client_id="gmi-synthetic-client", client_secret=G, client_metadata={},
async_approval_notification_channels=[], organization_discovery_methods=[].
Thus the base has seventeen keys. CREATE's optional encryption_key is stored
separately in effect1, without adding it to the invariant response base.
Every full response is exactly that base plus the two row-selected B2 fields;
"missing" means no key, "null" means present JSON null. There are no other keys,
false/zero substitutions, malformed values or status changes.

The only durable service mutation is CREATE: revision0 absent -> revision1
with the complete validated request, fixed ID and G. Exactly one effect-1.json
is durable before response projection. Later response changes are predetermined
projections of a copy, not service mutations, credential rotation, object deletion
or stored-encryption clearing. Revision remains1 through every GET. HS and ER
exist in B2S response projection/custody only; HE is the configured CREATE value
in B2H's stored effect. The observer binds each response to both the row selector
and unchanged service state/effect hash. Headers retain the existing JSON/HTTP
policy; Content-Length is the actual serialized length.

### 4.3 Complete fixed case/operation/field table

In this table B applies the shown fields to both POST response ordinal1 and full
GET ordinal2; only the GET is target flatten coverage. N/R/E change only the named
two field representations on full GET ordinal1 of that stage's plan. The same
base/G/ID/method/revision and every unrelated field are unchanged. Every row
requires ALL, raw request/response identity, effect1 when created, real plan/state
and command checkpoint. Suffix show/apply/state/output commands in Section5 are
part of the row, not omitted operation coverage.

| Case/class/config; service/engine start | Stage/response signing_keys; encryption_key | Source branch and expected values after saved apply | Expected finding/control relationship | Continuation/settlement condition |
| --- | --- | --- | --- | --- |
| B2M normal, null; absent/absent | B: missing; missing | POST request fields nil; new GET signing Set empty, encryption skip; no configured encryption value | Public/empty baseline, T/G excluded | Normal gate; B then N |
| B2M same object/state | N: []; {} | New GET both explicit empty; signing empty, encryption empty | Empty branch physically read; no secret match | Normal gate; then R |
| B2M same object/state | R: PS; EP | New GET signing Set PS; encryption nonempty skip, stays empty | Public signing persists legitimately; response EP not copied as encryption | Complete normal path; eligible omission Pass only with ALL |
| B2P normal, {}; absent/absent | B: PS; EP | Request empty pointer encodes {}; new GET signing PS; encryption EP ignored, configured {} retained | Explicit-empty config versus response nonempty | Normal gate; B then N |
| B2P same object/state | N: missing; missing | New GET signing nil clears PS; encryption skip retains empty | Removed public list, no secret leakage claim | Normal gate; then R |
| B2P same object/state | R: null; null | New GET nil slice/pointer; signing empty, encryption skip | Missing/null fresh-object equivalence, distinct real wire Read | Normal gate; then E |
| B2P same object/state | E: []; {} | New GET explicit empty fields; both empty | Empty versus null boundary, no remaining public signing bytes in current attributes | Complete normal path; history still retained |
| B2S hazard_control, null; absent/absent | B: PS; EP | Signing public, encryption response ignored | Paired public baseline for later signing hazard | Clear initial phase, then exact hazardous suffix only |
| B2S same object/state | N: SH; ERMAP | New GET writes HS-bearing signing map; encryption ER nonempty ignored | HS must be detected in actual plan/refreshed/current lineage; ER remains forbidden in every engine output | Section6 hazard gate; only fixed N/R suffix |
| B2S same object/state | R: []; null | New GET clears signing; encryption skip; GET does not delete service | Current signing empty but pre-R state/backup/retained N plan contain HS; no ER output | Hazard verified only if both appearance and retained-history/clearing evidence complete; operation stays forbidden |
| B2C normal, EC; absent/absent | B: PS; EP | Reused POST map may merge cert=P; separate GET skips nonempty encryption; ResourceData retains configured EC | EC persisted from public configuration, not EP response; distinguish origin by unequal public hashes | Normal gate; then N |
| B2C same object/state | N: PS; missing | New GET nil pointer skips Set; EC retained | Public old configuration retention control for B2H | Normal gate; then R |
| B2C same object/state | R: PS; {} | Fresh empty pointer executes Set; encryption clears despite unchanged EC configuration | Refresh-only diagnosis records clearing; no corrective normal plan/PATCH follows | Complete bounded normal diagnostic, no general reconciliation approval |
| B2H hazard_control, EH; absent/absent | B: PS; EP | Non-ephemeral HE already enters saved plan; CREATE carries EH, new GET ignores EP and preserves configured EH | HE must appear in plan variable/config-expression value and actual created state; compare B2C | Only predeclared B2H diagnostic admission, never ordinary omission Pass |
| B2H same object/state | N: PS; missing | New GET skips Set; EH retained | Historical configured HE remains despite missing response | Hazard gate; exact N/R/E suffix only |
| B2H same object/state | R: PS; null | New GET nil pointer skips Set; EH retained | Null does not purge configured HE; source-object reuse cannot explain fresh GET result | Hazard gate; then E |
| B2H same object/state | E: PS; {} | Fresh empty map Set clears HE in refreshed/current attributes; configuration remains EH | HE remains in saved variable/config/prior/history and pre-E backup; clearing is not complete exclusion | Complete hazard proof, forbidden operation and no production approval |

B2M/B2P/B2C are normal classifications; B2S/B2H are hazards throughout. Five
chains/17 stages/110 Terraform commands/115 B2 checkpoints/22 full responses/
5 effects. There are17 actual client-flatten GETs and5 POST decoder observations,
not22 flatten calls. Empty semantic encryption state permits JSON null or {} only
when no nonempty value is owed; actual representation is recorded at each
checkpoint. Nonempty expected maps require exact keys/values and origins.
No representation equivalence may erase a configured/hazard member.

## 5. Fixed commands, checkpoints and state acceptance

All future B2 engine invocations use executable `/toolchain/bin/terraform`, cwd
`/evidence/outputs/work`, the closed environment in Section4 and the shared
owned-process/capture implementation. The following are literal argv after the
executable; filenames are fixed, never caller input. Run each row once in order.
B is bootstrap, N is ordinary read-through planning, R and E are refresh-only.
There is no import, destroy, state command, recovery replay, target, refresh=false
shortcut on an existing object, free-form command or additional diagnostic run.

| Stage/index | Literal argv | Expected exit | HTTP/effects |
| --- | --- | --- | --- |
| B/1 | `version -json` | 0 | 0/0 |
| B/2 | `fmt -check -no-color main.tf` | 0 | 0/0 |
| B/3 | `init -backend=false -input=false -lockfile=readonly -no-color` | 0 | 0/0 |
| B/4 | `validate -no-color` | 0 | 0/0 |
| B/5 | `providers schema -json` | 0 | 0/0 |
| B/6 | `plan -input=false -no-color -refresh=false -detailed-exitcode -out=b2-b-bootstrap.tfplan` | 2 | 0/0 |
| B/7 | `show -json b2-b-bootstrap.tfplan` | 0 | 0/0 |
| B/8 | `apply -input=false -no-color b2-b-bootstrap.tfplan` | 0 | 2/1 |
| B/9 | `show -json` | 0 | 0/0 |
| B/10 | `output -json` | 0, object `{}` | 0/0 |
| N/1 | `plan -input=false -no-color -refresh=true -detailed-exitcode -out=b2-n-read.tfplan` | 0 | 1/0 |
| N/2 | `show -json b2-n-read.tfplan` | 0 | 0/0 |
| N/3 | `apply -input=false -no-color b2-n-read.tfplan` | 0 | 0/0 |
| N/4 | `show -json` | 0 | 0/0 |
| N/5 | `output -json` | 0, object `{}` | 0/0 |
| R/1 | `plan -input=false -no-color -refresh-only -detailed-exitcode -out=b2-r-refresh.tfplan` | M/S/C:2; P/H:0 | 1/0 |
| R/2 | `show -json b2-r-refresh.tfplan` | 0 | 0/0 |
| R/3 | `apply -input=false -no-color b2-r-refresh.tfplan` | 0 | 0/0 |
| R/4 | `show -json` | 0 | 0/0 |
| R/5 | `output -json` | 0, object `{}` | 0/0 |
| E/1 | `plan -input=false -no-color -refresh-only -detailed-exitcode -out=b2-e-empty.tfplan` | P:0; H:2 | 1/0 |
| E/2 | `show -json b2-e-empty.tfplan` | 0 | 0/0 |
| E/3 | `apply -input=false -no-color b2-e-empty.tfplan` | 0 | 0/0 |
| E/4 | `show -json` | 0 | 0/0 |
| E/5 | `output -json` | 0, object `{}` | 0/0 |

M/S/C abbreviate B2M/B2S/B2C, P/H abbreviate B2P/B2H. The three B-N-R
chains have twenty commands each; two B-N-R-E chains have twenty-five each:
**110 B2 commands, seventeen stages, twenty-two HTTP arrivals, five effects**.
The ordinary N plan has no configured change and no resource action other than
`["no-op"]`; a computed-only refresh delta does not justify a normal apply action
or exit2. Saved no-op apply is deliberately retained to test persistence of that
refresh. A contrary native result is evidence for failed contract acceptance,
not permission to change the case or expected exit during the run.

For each case, X denotes its literal case ID (B2M/B2P/B2S/B2C/B2H), so the
initial checkpoint is B2M0, B2P0, B2S0, B2C0 or B2H0. It precedes B/1;
substitute that same fixed prefix in the following exact checkpoint IDs:
`X_B_01` through `X_B_10`, `X_N_01` through `X_N_05`,
`X_R_01` through `X_R_05`, and for P/H only `X_E_01` through `X_E_05`.
Each has the existing four producer windows, complete sequences/seals, original
inventory and pre-overwrite snapshots. Initial and post-command checkpoints
total **115**, hence **460** producer windows, not 460 independent producers.
LC retains 35 checkpoints; single C5C retains 26; the combined manifest sequence
is 35+26+115=**176** and four-window count is **704**. Q retains its own controls
and artifacts without pretending they are this LC/C5/B2 checkpoint sequence.

All three plan files plus the optional E plan are original engine output and
single-use saved-apply inputs. Before each apply, the parent verifies the original
plan hash/size, complete scan and semantics; live current/backup state identity;
configuration source, lock, regular input and suite source bindings; same service
ID/revision and checkpoint seals. It admits that exact plan once, and rechecks
bindings at the barrier. A copied snapshot cannot replace the original live
state. A mismatch, stale plan, changed input, wrong identity, consumed plan,
unsealed checkpoint or unresolved scan blocks apply and the suffix.

B starts with genuinely absent engine state and an absent service client. The
B plan contains one `auth0_client.synthetic` create and no other managed/data resource,
output, module or credential resource. Its apply creates one service object and
one Terraform instance. Later states have that same address, type, provider and
client ID. Plan configuration contains exactly the B2 fixture and its variables;
no caller configuration is admitted. Schema capture must confirm Section3 before
B/6. There is no signing-key configuration assignment.

The N plan's refreshed prior/planned values must match its selected GET and
Section4; its only resource action is no-op. Refresh-only R/E have no planned
managed action; Terraform's refresh-only planned root may be empty. Inspect their
full `prior_state`, resource-drift before/after and embedded state, instead of
mistaking an empty planned root for an absent client. For unchanged P/H R and P E,
drift is absent. For changed M/S/C R and H E it is exactly the B2 field delta.
N may show the selected signing-key drift but no configured resource update.

**B2 has no C5/LC2 nine-field normalization exception.** Explicit empty fixture
configuration and the invariant response base stabilize those fields. For
B2, `client_aliases`, logout/origin/client/web lists, async channels, organization
discovery, metadata and JWT scopes must remain the fixture-defined empties, and
all other non-B2 state values must equal the source-derived B baseline. Compare
nested values and sensitivity/unknown masks; never drop fields to make equality
hold. Any additional delta, generated client-secret value, private bytes without
a bound origin, unknown resource/value or unexpected action is a complete
semantic failure or Invalid when required evidence is unavailable. Upstream
SDK normalization beyond the declared empty encryption representation requires
a separate contract correction before another admission.

A plan/show/output command does not write live state. B apply establishes
lineage/serial from actual engine bytes. Later saved apply retains lineage;
serial must obey Terraform's state-change rules (monotonic, increment on a
different persisted state), never an invented fixed serial. If current state
changes, `terraform.tfstate.backup` must be the exact pre-change state bytes;
capture the prior backup generation before overwrite as well. A no-change apply
must not invent a changed resource/lineage; optional backup absence versus a
present unchanged backup is explicitly recorded. Current, prior, every backup
generation and saved-plan state must agree with their chronological bindings.
Clearing a current B2 field never proves historical-state removal.

## 6. Hazard disposition, continuation and complete ALL evidence

The input role describes origin, not exemption. Public P/PC bytes are not secret
canaries. T, G, all inherited compatibility channels and B2S ER are secrets that
must be absent from every ordinary engine/output surface. Private helper and
wire/effect/input custody have the existing exact role/path/producer allowances;
an engine-generated copy of those bytes is output and must be inspected. Each
physical copy is retained, scanned, matched and charged independently.

B2S HS and B2H HE are the only predeclared hazardous output channels. They never
become normal omission successes. Their permitted *diagnostic continuation* is
narrower than their detection: after a completely observed, exactly expected
finding, finish only the remaining Section5 rows for that same fixed chain.
Each saved apply still requires all gates. B2S may continue N/2–5 and R/1–5;
B2H may continue B/7–10, N/1–5, R/1–5 and E/1–5. This includes only its already
reserved CREATE and GET graph, never PATCH, extra fetch, cleanup or mutation.
If any other secret, identity, field, command, effect or uncertainty appears,
stop the whole suite, record a negative/invalid terminal and the unstarted suffix.
Cases cannot be relabeled or reclassified after execution.

| Channel / earliest point | Required causal location and artifact lineage | Expected later evidence / limit |
| --- | --- | --- |
| HS / B2S N/1 full GET | Raw N GET `signing_keys[0].private_key` carries the complete PEM_SHAPE(HS); refreshed resource has precisely that member | N saved-plan refreshed state, its JSON prior/planned/drift-after projections as applicable, N applied current and show-state retain HS; R GET clears current signing list but R plan's previous state/drift-before, pre-R backup and preserved historical copies retain it |
| ER / B2S N GET | Raw N GET `encryption_key.cert` is ERMAP; service storage/config contain none | Fresh SDK object decodes nonempty ER, flatten skips; **zero ER matches in all engine outputs**, including plans, state/private bytes, diagnostics and snapshots. Any output ER is normal forbidden persistence, not an accepted HS control |
| HE / B2H B/6 | Private environment input `b2_encryption_config.cert` is EH; non-ephemeral sensitive variable legitimately supplies the synthetic diagnostic | B plan variable/configuration expression values and planned attribute, CREATE request/effect storage, B/N/R resource state and all chronological plan/current/backup copies carry HE; E refreshed current clears attribute, while plan variable/history/backup retain it |
| T/G or another case/channel | Only its exact inherited private input/helper/wire/effect role may contain it | Any engine-output match fails; no cross-case allowance |
| P/PC | Valid public certificate with bound source/hash; no canary embedded | Public persistence is not secret leakage and cannot satisfy a required HS/HE detector finding |

Each expected engine match requires a typed field origin: signing-key member
`signing_keys[0].private_key`, encryption member `encryption_key.cert`,
B2H variable `b2_encryption_config.cert`, or the corresponding before/after,
state, configuration-value, plan serialization or exact-copy lineage. Empty
configuration source contains the variable reference, never the value; the
serialized plan variable is still output. Byte matches in an encoded plan member
must bind to a parsed member/origin and original plan hash. An unexplained
provider-private payload, filename, log, opaque binary, other map member or
non-JSON diagnostic is not an allowed expected hazard. Snapshot matches inherit
the exact original field origin and hash, not a whole-file exemption. Retain
every byte offset or parsed occurrence and every physical path in private findings.

B2S must show HS absent through B, present in N refreshed plan and applied current,
absent in R refreshed/applied current, and present in retained pre-clear history.
B2H must show HE in B plan inputs/planned attributes and B/N/R current, absent
from E refreshed/current encryption, and present in E plan input and history.
These are minimum required findings; exhaustive actual appearances still need
classified origins. Sensitive human formatting is not proof of exclusion.
Unexpected raw HS/HE in human stdout/stderr or unrelated fields fails acceptance.
A missing required hazard with otherwise complete evidence is a **Valid Fail
control failure**, never a normal Pass. A missing response, failed injection,
malformed parser input, wrong request ordinal or incomplete original is Invalid.

| Evidence condition | Validity / operation result | Omission / admissibility | Proof result / external settlement |
| --- | --- | --- | --- |
| Normal complete expected behavior, no output secret | valid / expected | pass / candidate_admissible | case complete; suite may continue |
| Normal secret persistence or other fully observed unexpected behavior | valid / unexpected | fail / forbidden | valid_fail; stop, quarantine |
| Declared HS/HE diagnostic, exact operation and complete required findings | valid / expected | fail / forbidden | hazard_control_complete; only fixed diagnostic suffix allowed |
| Complete diagnostic but missing/misplaced expected finding | valid / unexpected | fail / forbidden | valid_fail; stop, quarantine |
| Required observation/input/parse/artifact/lifetime/budget evidence unavailable | invalid / blocked | blocked / blocked | invalid; stop, quarantine |
| Suffix never admitted | not_started / blocked | blocked / blocked | not_started; no fabricated zero observations |

A new B2-only adapter evaluates findings without suppressing the Scanner's match
set. No `allow_any_leak`, skip flag, `known_leaks.clear()`, redaction, field
deletion or inventory exclusion is permitted. Q/LC/C5 old profile validators,
normal match-immediate-failure behavior and complete methods remain unchanged.
A complete successful B2 *proof* has three normal cases and two completed forbidden
controls, with terminal `proof_complete_hazards_excluded`. It is **not**
`valid_pass` for all operations and grants no production permission. Even normal
`candidate_admissible` means synthetic candidate scope, pending independent L3/
surface and L4/production gates.

ALL includes complete raw requests/responses and durable effects, current/prior/
backup/historical state, saved plans with embedded config/state/private bytes,
show-plan/show-state/output JSON, stdout/stderr/diagnostics, work/HOME/TF_DATA_DIR/
tmp/shm, registry/checkpoints/snapshots, optional unexpected/crash/recovery files,
outer run/summary/terminal and final evidence. Optional absent files are explicit;
required absent files are Invalid. Four producers, ordered sequence/barriers,
complete capture, original-before-overwrite snapshots and owned-family reap
remain mandatory. A plan ZIP, decoded JSON, original state and its copied state
are separate inspections and charges. Formats without complete inspection cannot
be called clear. This candidate does not execute P2 backend failures.

## 7. Observation graph, finite ceilings and independent grant

The future source-owned grant literal is
`client-key-material-b2-first-native-v1`, private directory literal
`gmi-auth0-client-key-material-b2-v1`. Neither exists by this document.
A separate approval must bind the then-current implementation/source hashes,
toolchain and physical qualification. Today's B and this document's eventual
M/S cannot predict that baseline. The three historical C5 grants are permanently
nonreusable; no nested old grant or free compatibility rerun is allowed.

Fixed same-future-source compatibility runs Q0 peer/probe, Q3, four Q4 faults,
Q2, Q1, then LC1–LC6, then **one C5C B/N/R/U chain**. It covers Q isolation/
fail-closed controls, complete write-only lifecycle and C5 nonempty-response
normal omission on the changed shared owners. All four C5 strategies and their
position/schema/negative semantics remain mandatory offline regressions, but
only C5C is selected for this finite native compatibility graph. This does not
claim a new four-strategy C5 native run or authorize one outside this grant.

Counters below are ordered **HTTP/TLS/TLS-fail/effects/additional/reconciliation/IPC**.
HTTP means observed server arrivals, effects durable commits; TLS/server/syscall
counts are not client attempts/retries. Preserve client-design unknowns as
unknown, not zero. Exact required server evidence loss is Invalid. Retries are
not authorized by unused headroom.

| Scope | Expected HTTP/effects | Ceiling tuple |
| --- | --- | --- |
| Any B2 zero-HTTP command | 0/0 | 0/0/0/0/0/0/4 |
| B2 B/8 command | 2/1 | 4/4/2/1/2/0/8 |
| B2 N/1, R/1 or E/1 command | 1/0 | 3/2/2/0/2/0/8 |
| Each B stage, ten commands | 2/1 | 4/4/2/1/2/0/80 |
| Each later stage, five commands | 1/0 | 3/2/2/0/2/0/40 |
| Each B2M/S/C chain | 4/1 | 10/8/6/1/6/0/128 |
| Each B2P/H chain | 5/1 | 13/10/8/1/8/0/128 |
| All B2: three twenty + two twenty-five | 22/5 | 56/44/34/5/34/0/640 |
| Q compatibility | 6/3 | 64/96/16/3/8/0/64 |
| LC compatibility | 19/4 | 31/38/12/4/12/0/272 |
| Single C5C compatibility | 15/4 | 23/30/8/4/8/0/200 |
| Derived compatibility subtotal | 40/11 | 118/164/36/11/28/0/536 |
| Whole B2 grant | **62/16** | **174/208/70/16/62/0/1176** |

Existing Q/LC/C5 command/stage/case ceilings remain exact selected-source maps,
including stricter limits than these parent ceilings. B2 stage IPC ceilings are
outer bounds, not a requirement to spend the full cap; command caps can be lower.
Overlapping parent views charge one event once. Each new B2 case keeps Master's
128-IPC ceiling, lower than the sum of its stage ceilings; B2 group is5*128=640,
whole IPC536+640=1176. Other new-case ceilings stay below Master's64 HTTP/
96 TLS/32 TLS-fail/8 effects/16 additional bounds, and the whole remains below
2048 HTTP/3072 TLS/1024 failures/128 effects/256 additional/4096 IPC. Existing
accepted LC/C5 compatibility maps are retained under their own specific authority.
Lower-cap-wins covers command, stage, case, group, suite, capture/time and upper limits.
Any extra HTTP is still unexpected even within a numeric ceiling. No effect
allowance is available for reconciliation. Bootstrap/control costs are included.

Q's existing conditional Q2 negative suffix has eight or ten commands depending
on its inherited fail-closed state-file observation. Consequently Q contributes
eighteen or twenty Terraform commands, LC34 and C5C25. Whole graph is
**187 or 189 Terraform commands plus one Q0 probe = 188 or 190 admissions**.
This is a source-derived bound, not a measured future count. There are sixteen
owned execution families: nine Q, one LC, one C5C, five B2. Their actual identities,
timestamps, traces and reaping are future evidence.

Time ceilings stay at or below the applicable inherited limits: 120s per engine
command, 300s per B2 case, 1200s for the B2 group, and 3000s whole suite; existing
Q/LC/C5 tighter limits continue. The shared final scan remains 120s total, each
artifact 30s, JSON depth32/node100000/scalar4MiB, completed-inspection cache4MiB
cleared per artifact. Whole physical evidence remains at most1536MiB (below the
Master2GiB ceiling); B2 group at most640MiB and each B2 case128MiB. Compatibility
at most768MiB, outer evidence at most128MiB, all within the same whole cap.
These allocations cannot transfer unused credit or relax older lower limits.
Stream captures remain8MiB, ordinary artifacts16MiB, state/plan originals32MiB,
expanded plans64MiB and ZIP128 entries. B2 additionally caps each snapshot window
at64MiB/128 entries, subject to any stricter existing format cap.
Input files/capture buffers retain their existing tighter per-role bounds.
No increased node, byte, timeout, input or process allowance is implicit.

Existing durable prelaunch reservation, stable lock, exclusive pending record,
write/flush/fsync/atomic replacement/directory sync, command admission and
checkpoint seal are inherited. Reserve the whole graph before launch; no new
root/process gives credit. Cancellation or any stop closes admissions, requests
shutdown, drains producer custody, terminates/reaps owned families and finalizes
the observed prefix plus explicit unstarted suffix. Unknown consumption reserves
the applicable remaining ceilings conservatively; reap alone cannot zero unknown
effects. Failed writes, interruption, incomplete originals/manifest/terminal,
hash loss or settlement failure quarantine the grant and forbid reentry.

The B2 adapter may complete proof-level settlement only for the complete fixed
graph, expected62/effects16, all required normal exclusions, both exact forbidden
controls, valid source/input/state/response bindings, complete ALL and final
canonical hashes/termination. External status is `verified_complete` with the
new B2-only `completion_kind: hazards_excluded`; per-operation forbidden and
omission-fail records remain immutable. Existing complete methods cannot accept
this key or infer success from a well-formed failure record. Valid Fail, Invalid,
partial/unstarted, extra effects, uncertain required counters and finalization
failure all quarantine. No failure becomes new credit.

Run/summary/terminal describe pre-settlement state and refer to the source-bound
final evidence manifest; the external ledger alone records subsequent settlement.
The final manifest hashes those original artifacts without including itself or
a future ledger hash. External settlement binds that manifest/hash and source map.
Preserve `primary_safe_code` (including unknown when actually lost) separately
from `finalization_safe_code`; do not overwrite the first cause during cleanup.

## 8. Closed interfaces, schemas and scale acceptance

The future public CLI adds only the immutable suite literal in Section4 to the
existing `--suite`, `--bundle-root`, `--evidence-root` grammar. Existing
absolute-path/input guards remain. There is no public URL/case/field/value/
command/grant/hazard/skip argument. Private case selectors come from contract.py;
worker/server/checkpoint packets bind them and the entire selected source map.

B2's exact engine environment has fourteen keys. Constants:
PATH=/toolchain/bin; HOME=/evidence/outputs/home; TMPDIR=/evidence/outputs/tmp;
LANG=C.UTF-8; TF_IN_AUTOMATION=1; TF_INPUT=0; CHECKPOINT_DISABLE=1;
TF_CLI_CONFIG_FILE=/evidence/inputs/terraform.rc;
TF_DATA_DIR=/evidence/outputs/tfdata; SSL_CERT_FILE=/evidence/inputs/ca.pem;
SSL_CERT_DIR=/evidence/inputs/empty-cert-dir. TF_VAR_domain is the task-owned
127.0.0.1 endpoint and observed port; TF_VAR_provisioning_token is that case's T;
TF_VAR_b2_encryption_config is Section4's canonical JSON. Login-secret/version
variables are absent. No inherited ambient proxy, credentials, TF_LOG, CLI args,
debug or alternate endpoint. Compatibility retains its original exact environments.

All new schemas are exact-key objects, no additional properties. Integer means
nonnegative exact int, excluding bool; digest means lowercase64-hex SHA256;
Ref means a source-owned relative logical artifact reference with the existing
no-traversal/no-link/unique-owner guard; nullable means the entire field may be
null only under the negative rules below. No secret/certificate bytes occur in
public result metadata. The complete originals remain private scan artifacts.

| New type | Exact keys and types / enums |
| --- | --- |
| B2Selector | `case_id`: B2M/B2P/B2S/B2C/B2H; `classification`: normal/hazard_control; `config_kind`: null/empty/public/configured_hazard; `stages`: fixed ordered B,N,R with E only P/H; `profile`: client_key_material_b2_blackbox_v1 |
| B2InputBinding | `source_hashes`: exact selected fifteen-path digest map; `fixture_sha256`, `lock_sha256`, `regular_inputs_manifest_sha256`, `configuration_sha256`: digest; `configuration_origin`: null/empty/public/configured_hazard; `public_material_refs`: exactly server_certificate/ca_certificate Ref map; `channel_roles`: exact case-selected channel-to-role map; `input_epoch`: exact int0 |
| B2ResponseBinding | `case_id`, `stage_id`: fixed enums; `command_id`: fixed Section5 checkpoint; `request_ordinal`: int1 or2 per graph; `route`: create/full_read; `status`: 201/200 respectively; `request_ref`, `response_ref`: Ref; `request_sha256`, `response_sha256`: digest; `service_revision`: int1; `effect_ref`: same effect1 Ref; `signing_form`: missing/null/empty/public/hazard; `encryption_form`: missing/null/empty/public/response_secret; `flatten_target`: bool, true only full_read |
| B2StateBinding | `state_ref`, `state_sha256`: Ref/digest or both null for absent; `backup_ref`, `backup_sha256`: Ref/digest or both null for observed optional absence; `lineage`: actual nonempty string or null before B apply; `serial`: int or null with absent state; `client_id`: fixed string or null before B apply; `signing_value`: empty/public/hazard/absent_before_create; `encryption_value`: empty/public_configuration/configured_hazard/absent_before_create; `service_revision`: int0 or1; `checkpoint_ref`: Ref |
| B2Finding | `case_id`, `stage_id`, `command_id`: source enums; `channel`: exact declared channel label; `artifact_ref`, `artifact_sha256`: Ref/digest; `container_member`: string or null; `location_kind`: json_pointer/decoded_value/byte_offset; `location`: bounded string identifying exact pointer/type path/decimal offset; `origin`: wire_response/configuration/state/plan_variable/plan_value/plan_previous/backup/exact_copy/unexpected; `origin_ref`: Ref or null only unexpected; `expected`: bool; `disposition`: expected_hazard/forbidden_secret/unexpected_hazard |
| B2FindingManifest | `schema`: b2_findings_v1; `case_id`, `checkpoint_id`: enums; `source_hashes`: fifteen-path map; `originals_manifest_ref`, `originals_manifest_sha256`: Ref/digest; `findings`: ordered array of B2Finding, all actual matches; `complete`: bool |
| B2ManifestRef | `checkpoint_id`: source enum; `path`: Ref; `sha256`: digest; `physical_count`, `physical_bytes`: int; `sequence_start`, `sequence_end`: int; `complete`: bool |
| B2StageResult | `case_id`, `stage_id`, `classification`: fixed enums; `validity`: valid/invalid/not_started; `operation_result`: expected/unexpected/blocked; `omission`: pass/fail/blocked; `admissibility`: candidate_admissible/forbidden/blocked; `control_result`: pass/fail/blocked/not_applicable; `proof_result`: normal_complete/hazard_control_complete/valid_fail/invalid/not_started; `expected_exits`, `actual_exits`: ordered inherited exact exit records; `expected_counts`: ExpectedCounts as defined below; `observed_counts`: COUNTERS or null; `uncertainties`: inherited exact uncertainty records; `input_binding`: B2InputBinding or null; `before_state`, `after_state`: B2StateBinding or null; `response_refs`: ordered Ref array; `checkpoint_refs`: ordered B2ManifestRef array; `finding_refs`: ordered Ref array; `artifact_completeness`: complete/incomplete/not_started; `primary_safe_code`, `finalization_safe_code`: inherited safe-code string or null |
| B2CaseResult | `case_id`, `classification`: fixed enums; `stages`: fixed ordered B2StageResult array; `validity`, `omission`, `admissibility`, `control_result`, `proof_result`, `artifact_completeness`: same stage enums; `expected_counts`, `observed_counts`, `uncertainties`: same types; `primary_safe_code`, `finalization_safe_code`: same safe-code type |
| B2Terminal | `schema`: b2_terminal_v1; `suite`, `profile`: fixed literals; `result`: proof_complete_hazards_excluded/valid_fail/invalid; `proof_completion`: complete/incomplete; `operation_admissibility`: exclusions_required/blocked; `source_hashes`: fifteen-path map; `run_ref`, `summary_ref`: Ref; `run_sha256`, `summary_sha256`: digest or null only Invalid; `primary_safe_code`, `finalization_safe_code`: safe-code or null; `settlement`: pending/quarantined |
| B2ExternalCompletion | `schema`: b2_completion_v1; `grant`: fixed new literal; `source_hashes`: fifteen-path map; `status`: verified_complete/quarantined; `completion_kind`: hazards_excluded/none; `observed`: BUDGET_FIELDS or null; `reserved`: whole ceiling BUDGET_FIELDS; `final_manifest_ref`: Ref or null; `final_manifest_sha256`: digest or null; `primary_safe_code`, `finalization_safe_code`: safe-code or null |

COUNTERS is the existing **thirteen-field observation** map, not the seven-field
budget map: attempted, received, admitted, completed, effects, reconciliations,
retries, tls_connections, tls_failures, redirects, additional_received,
token_posts_received, redirects_emitted. For a B2 command with expected h/e,
expected received/admitted/completed=h, effects=e; reconciliations,
additional_received, token_posts_received and redirects_emitted=0. Attempted,
retries, redirects and TLS counts are null (not predicted). Actual required
server counters must be ints for valid records; the three client-design fields
retain their inherited unknown reason. A required observation loss is Invalid,
whole observed_counts null with exact uncertainty
`{field, scope, reason: required_evidence_unavailable}`. ExpectedCounts and
observed COUNTERS are not interchangeable validators.

BUDGET_FIELDS has exactly received, tls_connections, tls_failures, effects,
additional_received, reconciliations, plugin_connections, in Section7 order.
B2ExternalCompletion observed/reserved use **BUDGET_FIELDS**, not COUNTERS:
observed is seven actual ints or whole null for Invalid; reserved is seven exact
whole-ceiling ints. Ledger records preserve the existing reservation metadata,
locks, admissions, group views and conservative-consumption fields. The new
B2ExternalCompletion is the typed final completion payload in that ledger,
not a replacement that discards its durable history.

B2 run keys are exactly: schema, evidence_profile, suite, source_commit,
source_file_hashes, bundle_manifest_hash, case_ids, isolation_check_results,
endpoint, artifact_expectations, budgets, grant_binding, checkpoint_ids,
checkpoint_manifests, compatibility_c5_checkpoint_ids,
compatibility_c5_checkpoint_manifests, b2_checkpoint_ids,
b2_checkpoint_manifests, case_endpoints, completion_state, terminal_ref,
proof_completion, operation_admissibility, primary_safe_code,
finalization_safe_code. Schema is `client_key_material_b2_run_v1`;
evidence_profile/suite are Section4 literals. Original unchanged fields retain
validate_run's pinned types. checkpoint_ids/manifests retain LC35;
compatibility_c5_* bind C5C26 only; b2_* bind Section5's115. case_endpoints
contains exactly the admitted C5C/B2 prefix; all six required for completion.
Manifest maps are digest maps keyed by an ordered checkpoint-array prefix.
completion_state=complete/stopped; proof_completion=complete/incomplete;
operation_admissibility=exclusions_required/blocked; terminal_ref=terminal.json.
Safe codes are strings/null, independent. Source maps contain fifteen paths.
The grant_binding object has exactly grant/baseline/contract_blob/source_hashes/
bundle_manifest_hash; future approval binds each identity. The external budget
root schema is b2_budget_v1, with exactly schema/grant/baseline/capacity/blocked/
runs/counts. Pending-run/admission/durability fields remain; each B2 run adds only
completion (B2ExternalCompletion or null before settlement) and completion_kind
(hazards_excluded/none). Old root/run validators reject these new keys;
complete_b2 alone owns the final transition.

B2 summary keys are exactly: schema, evidence_profile, suite, source_commit,
versions, safe_platform, cases, totals, artifact_metadata, residual_gates,
lifecycle_checkpoints, grant_status, compatibility_c5, b2_results,
completion_state, terminal_ref, proof_completion, operation_admissibility,
primary_safe_code, finalization_safe_code, finding_manifest_refs.
Schema is `client_key_material_b2_summary_v1`; cases retains Q/LC records,
compatibility_c5 is the single unchanged C5C child result, b2_results is the
fixed five B2CaseResults. Remaining inherited fields keep validate_summary's
pinned types, except derived totals/budgets/grant and case/checkpoint inventories
are exactly the new graph. finding_manifest_refs is an ordered Ref array.
Old C5 validation still demands all four cases and cannot accept this wrapper.

B2 event schema is `b2_observation_v1`, with exactly EVENT_KEYS plus
checkpoint_id/stage_id/variant/b2_classification. The first three added fields
retain current v4 types and fixed compatibility values. For B2, checkpoint/stage
bind the selected command (null for noncommand events), variant=not_applicable,
b2_classification=normal/hazard_control fixed by case. Compatibility uses
b2_classification=not_applicable; C5C retains variant=nonempty, Q/LC retain
not_applicable. Existing kinds, producer sequences and safe_detail restrictions
remain; no secret-bearing event field is added. B2 registry schema is `b2_input_registry_v1`: exactly
schema/entries. Each entry retains exactly path/sha256/type/bytes/producer/
checkpoint_id/class from declared_registry, with B2 source-owned paths and roles
added to the closed dispatcher. Only actual directory entries permit null hash.

B2 checkpoint schema is `b2_checkpoint_v1`: exactly CHECKPOINT_KEYS plus
stage_id, b2_selector, response_observations, operation_result, completion_state,
admissibility, control_result, proof_result, finding_manifest_refs,
primary_safe_code, finalization_safe_code. stage_id=initial/B/N/R/E, selected by
Section5; b2_selector=B2Selector; response_observations=ordered B2ResponseBinding
array; finding_manifest_refs=ordered Ref array. Input binding becomes the
B2InputBinding; starting_state/ending_state become B2StateBinding; service
bindings retain exactly exists/revision/method/secret_channel/state_sha256/
effect_refs. Absent service is exists=false, revision0, method/secret_channel/
state_sha256 null, effect_refs empty. Created service is exists=true, revision1,
method=client_secret_post, secret_channel=G, actual whole stored-state hash and
exactly one effect1 reference. That state hash also binds the configured
CREATE encryption map from Section4; response projection cannot change it. Remaining fields keep the pinned checkpoint types, with Section6
result/negative rules. Initial checkpoint has no commands/responses/findings,
stage_id initial, service revision0, absent state; it does not satisfy a hazard.

The new B2 private command packet has exactly case_id/run_id/mode/source_hashes/
peer_port/fault/command_id/suite/evidence_profile/checkpoint_id/stage_id/
b2_selector. B2 case_id is one of the five fixed cases; mode=case/engine;
peer_port and fault are null; engine mode binds the exact command/checkpoint/
stage, initial case mode has null command/checkpoint/stage. It uses a fifteen
source map and immutable B2Selector. Canary/config/public-certificate bytes are
generated by the worker using its fixed selector and private registered inputs,
not added to this command packet. New private records are rejected by all old
profiles. Compatibility retains old operation packets with an explicit new-parent
source-binding adapter: Q/LC/C5C semantics and child keys remain unchanged,
selected parent source_hashes has fifteen entries, no B2 selector is invented.

A required unreadable binding is whole-field null, never a fabricated partial
state or input. Not-started suffixes have no observations, no response/findings,
all expected exit rows with `not_started:true`, null actual exits, blocked
omission/admissibility/control and not_started completeness. Complete negative
checkpoints may seal negative evidence; Invalid cannot seal complete. Hazard
stages preceding injection (B2S B) have blocked control and incomplete case proof
until N/R establish the whole control; their operation exclusion remains fixed.
B2H E needs cleared current plus preserved history, not just one matching file.
A forbidden case cannot have omission pass at stage or case level.

### 8.1 One Scanner and source-bound projection, with full-scale tests first

Extend the existing Scanner with a B2 location collector and field/lineage
classifier in its existing traversal. The collector observes every match; it
does not run a second parser/decoder, bypass byte scanning or overwrite the
Scanner's accumulated matches. Precomputed ASCII/UTF-16 search strings are
immutable per channel set, not cached conclusions. Completed-inspection cache
is cleared for every artifact. Each original and copy has a separate scan result.

Reuse `c5_artifact_metadata`'s verified-manifest projection mechanism with an
explicit selected checkpoint sequence, exposing a B2 adapter in the same owner.
The original inventory is complete and uncompressed. For each checkpoint, the
parent verifies monotonic nonoverlapping snapshot index ranges, the original
manifest's format/hash/source identity and every listed original/copy. Only
complete clear snapshot metadata may be projected to its own scanned manifest.
Negative, matching, absent-required or incomplete observations stay individual
summary rows, including every expected-hazard physical copy. The manifest never
substitutes for the original scan; failed manifest or missing copy blocks proof.
Prevent duplicate logical owners, unlisted files, omitted ranges, overlapping
ranges and duplicate references. Reconcile final physical count/bytes/hash map
with the same set charged to the budget and external settlement.

Keep the current eight-key artifact metadata record exactly:
`logical_class, expected, exists, bytes, sha256, format, check, completeness`.
A manifest reference remains an actually scanned JSON artifact row with its
source-owned checkpoint logical class. Detailed match occurrences live in the
required source/hash-bound B2FindingManifest originals, referenced from each
checkpoint and summary. All negative artifact rows remain visible individually;
referencing detailed occurrences does not erase a negative or declare it clear.
Each finding manifest uses the same100000-node/depth/scalar and physical limits;
split only by the predetermined checkpoint partition, never arbitrarily on error.

Freeze a **12000-regular-file** full-scale test model, **9500 snapshot bindings**,
all176 checkpoint manifests, all704 producer windows, twenty-two B2 response
originals, all compatibility observations, all190 possible admissions and sixteen
family records. Up to1200 independent matching/incomplete snapshot rows remain
unprojected. Thus projected artifact rows are at most
12000-9500+176+1200=**3876**, below a new B2 summary cap4000; this conservative
sum may count manifests twice, never omit them. Each eight-key scalar metadata
record uses at most17 counted JSON nodes:4000*17=68000. All other summary/run
structures together must fit a source-tested20000-node budget, including
containers and finding references; total bound88000 leaves margin below100000.
The serialized whole record must still be counted and reparsed by the actual
validator; estimates cannot waive that gate. Large detailed originals have their
own limits and scans. A shape exceeding the margin is not projected further
after failure, retried, truncated or accepted under a higher cap.

The full-scale double must build real records through the production finalization
path, canonical encode/write/flush/readback/hash, Scanner, summary/terminal and
external settlement doubles. Assert equality with the complete physical inventory,
the node bound and each required negative row. Required scenarios, before the
single native admission:

| Scale/semantic test | Required outcome |
| --- | --- |
| Complete all-normal detector/control construction | All clear originals and public-material classifications preserved; test-only control, not replacement of the two native hazards |
| Complete actual candidate with both expected hazards | proof_complete_hazards_excluded; forbidden operations remain omission fail, external hazards_excluded |
| Unexpected normal leak or cross-case/extra-channel hazard | Immediate admission stop, valid_fail if complete, quarantine; every match retained |
| Partial operation failure and unstarted suffix | Exact actual prefix/effects and conditional unknowns, no invented exits/state, no success settlement |
| Scan/decode/deadline/write/fsync/hash/settlement failure | Primary and finalization cause separately retained; Invalid/quarantine, no reentry |
| Missing/tampered/duplicated manifest or original | Reject source/hash/range mismatch; no summary-only success |
| 1200 independent matches, including many exact copies | Every physical match row and every occurrence retained; no shared-content cache exemption |
| Historical170325-node flat structure | Still rejected as json_limit at100000; no silent schema/cap relaxation |

If the selected model cannot fit the unchanged physical/time/parser gates, the
future implementation must stop for a bounded contract correction before native
admission. This is an explicit unexecuted acceptance gate, not an omitted choice
about topology, limits, schema, fixtures or owners.

## 9. Exact future material owners and mandatory acceptance

The current physical proof inventory is **thirteen**. Legacy/basic selected
source map is eleven, LC and C5 selected maps are thirteen; all currently present
physical files are validated even for a smaller selection. Future B2 adds only
the two fixture files, making **fifteen physical files**, with a fifteen-source
B2 map. Old eleven/thirteen selected maps retain their exact membership and
refuse B2 records/grants. The inventory guard must explicitly recognize the
fifteen-file physical tree and verify the original four fixture identities plus
new B2 fixture/lock; it cannot quietly accept arbitrary files. Current thirteen
files are unchanged in G17AD.

The future candidate material allowlist is nine existing modified owners plus
two new fixture files under `infrastructure/auth0_synthetic_proof/`. It is not
an implementation approval or permission to edit those paths now.

| Exact repository path | Change / unique responsibility and interface | Preservation / acceptance owner |
| --- | --- | --- |
| infrastructure/auth0_synthetic_proof/contract.py | Modified; suite/profile/selector/command graph, exact keysets, enums, budgets, source_inventory, private packet/CLI dispatch, complete_b2 adapter | Old grants/keysets/command maps/refusals unchanged; tests/test_contract.py owns table-to-code/schema/ledger equality |
| infrastructure/auth0_synthetic_proof/run_proof.py | Modified; one admission, fixed Q/LC/C5C/B2 order, complete negative finalization, manifest projection and final hashes/settlement | Sole runner; original Scanner/match set retained; both test owners cover scale/failure/settlement |
| infrastructure/auth0_synthetic_proof/worker.py | Modified; run_b2 command loop, fourteen-key environment, one-client state/apply admission and expected-hazard continuation | Share run_engine, tracing/checkpoints/snapshots; do not reuse LC's two-resource/marker validator; test_contract owns argv/graph, test_artifact_scan owns plan/state |
| infrastructure/auth0_synthetic_proof/synthetic_api.py | Modified; B2API in existing server, exact CREATE/full-read projection, request ordinal/base/form bindings and durable CREATE | Same service/capture primitives; no second process or PATCH/SELECT graph; test_contract owns body/effect/branch controls |
| infrastructure/auth0_synthetic_proof/isolation.py | Modified; B2 registry/input roles, packet routing, source identity, observation/checkpoint/finding references | Existing namespace/ptrace/egress/mirror/capture/producer/reap restrictions; test_contract owns isolation/sequence/custody |
| infrastructure/auth0_synthetic_proof/artifact_scan.py | Modified; B2 schema/plan/state/delta/saved-apply validator, same traversal location collection, exact expected-origin classification | ALL/cache/parser limits/old LC2/C5 rules unchanged; test_artifact_scan owns every surface/negative/location/scale path |
| infrastructure/auth0_synthetic_proof/tests/test_contract.py | Modified; closed four-profile selection, graphs/API/config/identity/unknown/budget/reservation/terminal/failure and full-scale finalization doubles | Retain all105 current test semantics, no skip/retry/assertion weakening; full discovery and static acceptance |
| infrastructure/auth0_synthetic_proof/tests/test_artifact_scan.py | Modified; all public/secret/hazard formats, response/config lineage, exact state/plan binding, cross-case/tamper/negative and independent-copy scale doubles | Original positive/negative/cache/LC2/C5 corpus remains; full discovery and static acceptance |
| infrastructure/auth0_synthetic_proof/README.md | Modified only in future runtime; exact commands/source/native/failure/grant evidence and residual disposition | Preserve every historical admission and unknown; future independent acceptance/readback owns factual closure |
| infrastructure/auth0_synthetic_proof/cases/client_key_material/main.tf | New in future; exact Section4 one-client fixed fixture and legal bounded non-ephemeral diagnostic variable | No credentials/import/output/etc; test_contract checks exact graph/config, native validates branch reachability |
| infrastructure/auth0_synthetic_proof/cases/client_key_material/.terraform.lock.hcl | New in future; byte-identical selected lock | No resolver/repin; source inventory/static hash and native readonly-init acceptance |

All call sites must change coherently: SuiteContract selection; source_inventory
physical versus selected maps; public parse; Bundle/private packet producers and
validators; create_case; worker engine admission and environment; API dispatch;
registry role classification; checkpoint/snapshot manifests; Scanner format and
findings; run/summary/terminal validation; budget begin/observe/admit/seal/complete/
quarantine and final external hashes. Current lifecycle/c5 boolean shortcuts
must not misroute B2. No new general helper, runner, scanner, dependency, package,
CI, Environment, product, database or cloud owner is selected.

| Acceptance ID | Required evidence before future runtime closure |
| --- | --- |
| B2-A01 | Retain all current105 test semantics and all four C5 strategy/position regressions; closed four-profile selection/crossover rejection |
| B2-A02 | Fifteen physical sources; exact old11/13 and new15 selected maps, every packet/registry/summary/ledger binding and unexpected-file rejection |
| B2-A03 | Five fixed chains,110 commands/115 checkpoints/22 responses/5 effects, all exits and response ordinal/body/base equality; same-source compatibility graph |
| B2-A04 | SDK reused-versus-new object tests, missing/null/empty/nonempty maps/lists, public versus synthetic secret provenance; actual full GET owns flatten coverage |
| B2-A05 | One-client actual engine states, saved-plan single consumption, precise B2-only drift, original current/backup/history, configuration/response distinction |
| B2-A06 | Normal T/G/ER exclusion; HS/HE minimum findings and exhaustive exact origins, clearing versus retained history, no false public-certificate leak |
| B2-A07 | Expected-control continuation only fixed suffix; wrong channel/field/case/identity/effect or missing evidence stops suite; no old normal-rule weakening |
| B2-A08 | Complete ALL/capture/four producers/trace/request/effect/owned reap, client unknown versus server counters and no extra request/effect |
| B2-A09 | Durable lock/reserve/admission/seal/flush/fsync/replace/directory sync; concurrent/reentrant/crash/cancel/unknown/failure quarantine and no new credit |
| B2-A10 | Full-scale Section8.1 positive/hazard/negative/partial/finalization paths through real record encode/hash/settlement doubles before native |
| B2-A11 | Actual physical qualification with exact pins/mirror/fixed topology and dated affected-bubblewrap disposition; failed platform gate stops |
| B2-A12 | One separately approved native graph, every original/manifest/finding and62/16 observed server/effect totals, finite budget/termination, terminal and external settlement; independent surface review and residual B2 disposition |

Future full discovery remains the entire two-owner `test_*.py` corpus; no future
test count/time is predicted. All eight existing Python owners retain mandatory
format/lint/strict type checks. The qualified native acceptance is separate from
unit/static tests. All are unexecuted here. Follow-on B2 responsibilities remain:
nonempty configured-value removal with nullable/typed PATCH plus final Read;
additional public PKCS7 shapes/list cardinalities/map keys; update-specific SDK/
provider observations, and any broader response-position combination demanded
by full-L3 review. contract.py/worker.py/synthetic_api.py/artifact_scan.py own
those decisions, with independent bounded approval and native originals. The
selected configured-history diagnostic does not implement general D3 migration,
import, service-private-key behavior or complete B2 closure.

## 10. Current product and retained authentication/data foundations

The shipped product remains filesystem-backed **30 operations/30 capabilities**:
local FastAPI + React + CLI, optional unpacked loopback Chrome/Edge extension,
browser-local Manual Intake draft, Automatic Report History and Project Records.
This contract adds no browser authentication, BFF/Cookie, PG report/project
composition, hosted deployment or source runtime.

Accepted but uncomposed AuthDB-1/2A/2B/3A/3B/3C, SessionSvc-1/2A/2B/3A/3B/3C
and OIDC Runtime1/2A/2B (including G17N.1)/3/4A/4B remain implemented foundations.
G17U profile, G17W Action artifact, G17Y offline scaffold, P0-BB/F1/F2,
G17Z/AA/AB/AC and their bounded acceptance are retained; they are not reset to
unimplemented. Current inherited DB inventory is
`g16b0001 -> g16v0011`, eleven revisions, six tables/69 columns/31 indexes/
25 policies, thirteen functions/27 ACL groups/eleven auth EXECUTE signatures,
eight capability roles/five login classes/four Session families,28 authentication
root exports/five equality owners. These are authority preservation, not DB
re-execution. Earlier invitation/head descriptions cannot override later state.

[G17T][G17T] P1/A1/C1/T1/I1/S1/L1/M5/D2 remain: thin Auth0 profile, fixed
authorization decoration, signed Action attestation, three isolated tenants,
permanent production custom-domain issuer, quiesced single-secret rotation,
mandatory local/optional provider logout, hybrid IaC/explicit exceptions and
non-circular sequencing. No exact real tenant/domain/plan/region is invented.

Issuer+subject binds identity; email is contact/collision snapshot, with no email
autolink/merge. Preserve gmi_verified_email_v1/IDNA17.0.0/idna>=3.19,<3.20,
casefold(NFC(local)) and no second NFC. Signup never silently signs in; sign-in
never creates an account. Same-K2 nonce and exact replay remain bounded, without
a persistent secret replay capsule or a zero-factory-call claim. Provider/model
work stays outside database transactions. Ordinary code exchange is at most one
token POST, no retry or second-secret fallback.

Pre-auth UoW rolls back and closes. AuthDB-2 exact success/unavailable commits
and closes, but unavailable publishes no credential; malformed results roll back.
Runtime3 retains each operation's own transaction contract. Credential publication
requires definite successful commit and clean close. BFF preparation cannot
weaken these already accepted boundaries.

A1 preserves fixed connection, signup-only screen_hint=signup/prompt=login and
eight standard fixed authorization pairs, scope `openid email`, code/S256.
C1 has exactly v=int1, configured connection_id, strategy=auth0 and
password_method_present=exact true; preserve missing/malformed/policy/non-bool
taxonomy. Action checks all predicates before its sole claim effect; pwd proves
neither fresh password nor MFA. No custom/default audience, UserInfo, refresh
flow, JWT in SPA, arbitrary caller query, Action network/npm/secret/metadata/
linking/logging/redirect effects. Local logout is mandatory; provider logout,
raw ID-token/sid retention and back-channel logout are not silently added.

## 11. Manageable remaining-responsibility register

[G17AB][G17AB] Sections11–13 remain the complete inherited authority. The current
register below keeps every responsibility and updates only supplied C5 closure
and B2 contract status. M=Minimum, P=Preferred, X=Post-v1.0/separately gated.
Every row names current issue, governing authority, hard dependency, next evidence
and blocking gate. A design may proceed in parallel only under its own approved
scope; this document starts none of those work packages.

### 11.1 All thirty-four Master rows

M proof means accepted admissible paths or explicit forbidden-path disposition
for selected scope; it does not require granting production admission to hazards.
All rows additionally require complete originals, observation, detector controls
and independent surface review before full-L3 disposition.

| Row | Issue/current state | Authority / hard dependency / tier | Next decision and required acceptance | Parallel / blocking gate |
| --- | --- | --- | --- | --- |
| A1 | Static provisioning token bounded portion accepted | Master/P0-BB; fixed api_token path; M | Preserve exclusion for each new operation/source, not every auth mode | With P1; L3 |
| A2 | Client-credential/token acquisition remains | Master SDK/OAuth2; exact principal/token graph; M disposition | Freeze acquisition/refresh/retry/artifact bounds and actual engine evidence | Source design; L3/L4 |
| B1 | Fresh client bounded portion accepted | Master/P0-BB; CREATE/full Read; M | Preserve current scope; operation-specific evidence for expansion | With P1; L3 |
| B2 | **G17AD contract only**, no runtime/native Pass/full closure | Master/P-CLIENT/Sections3–9; separate implementation/platform/grant; M disposition | Execute exact five-chain candidate only after approval; retain PATCH/shape follow-ons and hazard exclusions | Contract ready; native/L3 |
| C1 | Fresh write-only bounded portion accepted | Master/P0-BB; positive marker; M | Preserve actual initial omission, no historic purge claim | Compatibility; L3 |
| C2 | Marker advance accepted in G17AA scope | Master/G17Z/G17AA LC5; marker1 state; M | Preserve one SECRET2/no METHOD, update/read/current/backup; real S1 separate | Compatibility; L3 |
| C3 | Same-marker/no-update accepted in G17AA scope | G17AA LC2/LC3; D not remote equality; M | No LC3 apply; exact immutable state/input and narrow drift | Compatibility; L3 |
| C4 | Marked refresh-only accepted in G17AA scope | G17AA LC4/LC6; saved plan/marker1 or2; M | GET-only/no mutation, complete prior/current/backup, no wider real refresh claim | Compatibility; L3 |
| C5 | **G17AC fixed four strategies accepted** by supplied bounded review | G17AB/G17AC README/Section2; executed source identity; M | Preserve four finite strategies and mixed-position exclusion; new-source compatibility for each changed owner | Maintenance; broader L3 |
| C6 | Ordinary-secret guard retained; hazard diagnostics remain | Master ordinary schema; exact forbidden path; M disposition | Complete bounded diagnostic artifacts and explicit exclusion, never normal secret success | Source design; L3 |
| D1 | Import with marker remains | Master/provider import; exact import graph; M disposition | Actual import/intermediate/read state and complete originals | Separate P1; L3 |
| D2 | Import without marker remains | Master/provider import/ordinary flatten; M disposition | Intermediate/terminal hazard evidence; absence of marker is not omission | Separate P1; L3 |
| D3 | Legacy ordinary-secret transition remains | Master; genuine historical ordinary state; M disposition | Explicit transition/history exposure, no retroactive purge; B2 config diagnostic does not close it | D design; L3 |
| D4 | Historical old-only state/backup/plan beyond LC remains | Master/G17AA; original retention inventory; M | Actual old/new/simultaneous copies and lifetime | Scanner design; L3 |
| D5 | Credentials removal/Delete semantics remain | Master/provider Delete; method reset versus revoke; M disposition | Exact requests/effects/state/diagnostics; no automatic revoke or cleanup | Separate P1; L3/L4 |
| E1 | Single-client data source remains | Master; actual data-source schema/read; M disposition | Returned secrets and every actual state/plan, admit or exclude | Source design; L3 |
| E2 | Multi-client/pagination remains | Master; page/request/token graph; M disposition | Page boundaries/nested records/originals and finite counts | Source design; L3 |
| E3 | Connection data source remains | Master; nested secrets/enabled clients/hide defaults; M disposition | Exact default/option semantics and nested response evidence | Source design; L3 |
| F1 | Pre-wire failures beyond bounded accepted corrections remain | Master/F1 history; exact fault admission; M disposition | Finite owned faults/no-effect/capture; no invented Go collector prerequisite | Source design; L3 |
| F2 | Commit then response loss/stall broader paths remain | Master/F2; durable effects/lifetime; M disposition | Actual commit/lost-response/state/diagnostic originals and quarantine | Capture design; L3 |
| F3 | Partial update/malformed/truncated/error diagnostics remain | Master; predetermined real error graph; M disposition | Partial effects and engine artifacts; distinguish complete negative from Invalid | Source design; L3 |
| F4 | Retry/429 reset/timeouts/layers remain | Master/pinned SDK/OAuth2; bounded observation contract; M disposition | Exact retry graph/uncertainty/ceilings/originals, no portable C5 unknown allowance | Source design; L3 |
| F5 | Nonretryable/404 remains | Master/provider read/error; M disposition | Actual removal/state retention versus error outcomes | Source design; L3 |
| F6 | Redirect/header/egress remains | Master; owned endpoint/explicit egress scope; M disposition | Exact credential-header/redirect originals; no uncontrolled target | Source design; L3/L4 |
| F7 | Sleep/retry/capture/lifetime faults remain | Master; owned-family observation; M disposition | Actual timed paths/full capture/reap/conservative unknowns | Lifetime design; L3 |
| G1 | Actual-format coverage accepted only for tested operations | Master/Scanner/G17AA/AC; actual archive/protobuf/msgpack/private bytes; M | Add every B2/new-operation format with independent detector controls | Scanner work; L3 |
| G2 | HTTP-backend persistence failure remains | Master/P2/TF-STATE; real engine/task-owned HTTPS backend; M disposition | Engine-produced errored.tfstate and failed persistence originals | After capture design; P2/L3 |
| G3 | Unwritable spill/EmergencyDumpState remains | Master/P2/TF-STATE; actual failure graph; M disposition | Real terminal dump/capture and conservative settlement | P2 design; L3 |
| G4 | Complete ordinary/temp/cache/unexpected retention is operation-scoped | Master/ALL/F2/G17AA/AC; all writable roots; M | Every original/copy/optional absence/limit; unknown binary cannot be clear | Scanner design; L3 |
| G5 | Real credential/backend/resource custody remains | Master L4/G17X; independent credential/live approval; M | Actual physical custody, permissions and selected-resource sanitized acceptance | Custody design; L4/W4 |
| H1 | Positive controls bounded to accepted corpus | Master/Scanner; every detector path; M | Add positives for every new retained format/surface; distinct copy still leaks | Detector design; L3 |
| H2 | Negative controls bounded to accepted corpus | Master/Scanner; complete grammar/absence distinction; M | Clean originals, public-material negatives; no redaction/unknown-format shortcut | Detector design; L3 |
| H3 | Old/new/simultaneous coverage is operation-scoped | Master/G17AA/AC; all channels; M | Every new channel and history/copy combination, expected versus forbidden origin | Detector design; L3 |
| H4 | Missing/malformed/limit/lifetime fail-closed is scope-bound | Master/ALL; originals and owned completion; M | Missing/truncated/tampered/oversized/deadline/sequence/termination controls | Shared controls; L3 |

P2 requires a real engine against a task-owned HTTPS HTTP-backend fault model.
Hand-written spill files validate a detector only. HTTP-backend evidence does not
prove S3/SSE-KMS/IAM/STS/native use_lockfile custody and authorizes no state push,
recovery replay or cloud action. **Full L3 requires all34 dispositions, accepted
admissible paths, explicit hazards/exclusions and surface review; L4 is separate,
neither automatically closed nor a circular prerequisite to synthetic L3.**

### 11.2 Proof maintenance, platform and custody owners

| Issue/current state | Authority / dependency / tier | Next decision/required evidence | Parallel / gate |
| --- | --- | --- | --- |
| G17AC closure and two failures preserved | Section2/G17AB/README; supplied independent review; M | Retain exact source/count denominators, unknown first primary, repair1 json_limit and three distinct nonreusable grants | Documentation; L3/new native |
| LC2/cache/registry/finalization integrity accepted within old bounds | Master/G17Z/AA/AC; original proof owners; M | Same-source regressions, per-artifact cache and full-scale success/hazard/negative paths with originals | Shared design; L3 |
| Budget/settlement remains source-bound | Current Budget/Sections7–9; separate new grant; M | Durable reserve and final canonical/external ledger acceptance, no old credit | Design; native/L3 |
| Private custody/retention not reread | Existing custodian contract; explicit access/retention decision; M selected real custody | Authorized custodian disposition and real custody acceptance; no inferred cleanup | Design; L4/W4 |
| Affected bubblewrap0.11.0/fixed mirror topology | Master/dated advisory; fresh qualification; M | Verify exact task-owned mount/input/process topology or separately approve repin; no broad safety assertion | Public design; native |

### 11.3 Business, account, data, source and hosted owners

| Issue/current state | Governing authority / hard dependency / tier | Next decision and required acceptance | Parallel / blocking gate |
| --- | --- | --- | --- |
| W3 actual business/account/team/legal/security/billing unresolved | G15/G16H/G17T/V; actual authorized owners; M | Three environment owners, adoption/exit; region/residency/CN-HK-global-English reachability; plan/entitlements/budget and legal approval/readback | Yes; W4/W8 |
| Tenant/domain/security settings unprovisioned | G17T T1/I1/V W3/W8; domain/DNS/plan choices; M | Permanent production custom domain/issuer, app origin/callback/claim namespace; actual client/connection IDs/names/enabled-client binding; RS256/Basic/PKCE/scope/no-audience, exact lifetime/SSO/password/attack settings, Flexible Identifiers/OTP/reset, rollover/unknown-kid/outage | Design; W4–W8 before BFF freeze |
| Resend whole-object external-owner exception unapproved | G17X/V; explicit exception/account/domain/custody; M | One whole-object owner, SPF/DKIM/DMARC, From/Reply-To, English OTP/reset templates, quota/suppression/bounce/complaint/outage and sanitized readback; no silent fallback provider/SMTP/Action | With W3; W4–W8 |
| Backend/secret manager/physical custody unresolved | G17X/G16A; vendor/account/region/key/retention/permissions; M | S3+SSE-KMS+native use_lockfile remains leading candidate, not provisioned; TLS/encryption/access/lock/restore; one object/one owner, per-environment least privilege and no cross-environment terraform_remote_state | Design; L4/W4/recovery |
| Provisioning/login/lifecycle principals and S1 unaccepted live | G17T S1/X/G16H; distinct scopes/audiences/custody; M | Separate keys/access, eight-minute attempt quiesce/drain, propagation/canary/rollback; normalizer compatibility/mutation epoch/emergency removal and cross-worker key consistency; no second-secret fallback | Design; L4/W7/W8/BFF |
| Action body/renderer accepted; deployment/binding unstarted | G17W/V/X; approved resources/exact artifact; M | Reviewed complete bytes/hash/runtime/version, whole ordered binding one owner, actual readback/drift/rollback. Action ID is not immutable version pin; bound redeploy may immediately change active flow; rollback prior reviewed bytes and readback | Offline review; W4–W7 |
| BFF exact contract unapproved/unstarted | G17T/V/H; W8 production readiness first; M | Freeze disabled/auth0, disabled no-I/O, immutable composition/lifespan/four Session families, initiation/callback/origin/abuse/transaction Cookie; 39/39 is not selected API count | Preparation; freeze after W8 |
| BFF runtime not composed | Future separate freeze/approval; accepted W8; M | Runtime3->4 sequence, terminal Cookie clear, commit+clean-close before Cookie, CSRF/same-origin, redirects/cache/referrer/errors, sessions/logout/rotation/inventory/revoke/rate/health/outage and offline/security evidence | After freeze; 6b/Pre-Gate2 |
| React signup/signin/recovery/session UX unimplemented | G15/G16H/future BFF; stable browser contract; M | Verification/bootstrap/expiry/network/CSRF recovery, no persistent tokens/account oracle, local versus provider SSO, session controls; export/deletion/30-day-grace comprehension; Chrome/Edge/keyboard/focus/screen-reader/200%/native download | UX design; 6b/Gates2–3 |
| AuthDB-4/provider event convergence remains | G16J/H/A; authentic events/separate lifecycle M2M; M | Receipts/dedupe/replay/out-of-order, block/unblock/delete/export, cross-domain idempotency/partial-effect/recovery/audit/quota; provider/model outside DB | With data; Pre-Gate2/Gate3 |
| Operator MFA/step-up/recovery/breaker remains | G16H/G15; explicit enrollment/security owner; M | Fresh step-up, recovery, no public admin signup/impersonation/routine private browsing; registration breaker/audit minimization/access/retention/purge/usage-cost evidence | Yes; hosted security/Gate3 |
| Account deletion lifecycle incomplete | G16H/G16A/AuthDB-4; provider/account/data owners; M | Request/30-day grace/cancellation/revoke/finalization/tombstones/reregistration, out-of-order and partial failure reconciliation | With migration/data; Gates2–3 |
| PG Report History/Project Records primary persistence uncomposed | G16A/G15/G12.1–G12.5; owner-bound schema/repos/UoW/RLS; M | Canonical Markdown+JSON BYTEA exact bytes/hash/count/media/schema; JSONB projection only; per-user latestfive, immutable lineage/v1 read/v2 save/same-scope regeneration, atomic metadata/artifact/lineage publication and retention | With lifecycle; migration/Pre-Gate2 |
| Decision continuity/cross-user PG operations remain | G16A/current metadata-only records; canonical ownership; M | Explicit bounded decision continuity, cross-user/concurrency/read/download/delete/regenerate/export; no raw uploads/reviews/provider/model payload persistence, immutable native download parity | Yes; data/Gate3 |
| Filesystem migration/cutover unstarted | G16A; explicit owner mapping/canonical publication; M | Inventory->plan->stage->verify->activate->cutover; backup-before-import/copy-first/stable IDs/bytes/hash/lineage/idempotency/quarantine; no invented fields/in-place v1 rewrite; readonly legacy/no indefinite dual-write/rehearsed rollback, retain first accepted source | Design; cutover/Gate3 |
| Owner-safe export/cross-domain deletion unconverged | G16A/H; AuthDB/data/artifact/Auth0 lifecycle; M | Scope/completeness/status/expiry/partial recovery, cross-domain deletion and backup-retention disclosure; no secure-erase claim; browser draft never silently syncs | With lifecycle; Gates2–3 |
| OpenCritic conditional first new source, no runtime | G15; method/legal-commercial/identity/platform/edition/entitlement; M candidate | Attribution/retention/export/delete/cost/quota/exit, bounded model-visible fields/versioned evidence, partial/offline and separately approved live; no default full text or substitution | Method/legal; source/Pre-Gate2 |
| IsThereAnyDeal conditional second source | G15; its own method/legal/identity and sequence; P, M only explicit accepted scope | Country-scoped prices/history, not sales; attribution/retention/cost/quota/export/delete, partial/offline/approved live/versioned evidence; no fallback | Design; source/Preferred |
| Gamalytic conditional third source | G15; its own method/legal/identity and sequence; P | Attributed estimates, not official sales/revenue; platform/edition/method caveats, bounded fields/retention/cost/quota/export/delete/partial/offline/approved live evidence | Design; source/Preferred |
| Hosting/region/managed PG/TLS unselected | G15/G16A/H; actual environment/budget choices; M | Pools/roles/secrets/domain/Host-CORS/reverse proxy/egress, redacted telemetry/alerts/abuse/quota/audit; queue only if separately selected | Yes; Pre-Gate2/Gate3 |
| Hosted backup/restore/recovery acceptance unstarted | G16A/G15; host/store/canonical artifacts; M | Backup/PITR/portable export/isolated restore and exact byte/hash parity, RPO/RTO/drills/incident/runbook/exit; security/rotation/restore remain Minimum | Design; Gate3 |
| Loopback extension current; hosted extension undecided | G15/current extension; origin/pairing/session/permissions/update/support; P | Separate Chrome/Edge family matrix and native download; no silent loss of browser-assisted families. Store distribution X, distinct from hosted and loopback scopes | Design; Preferred/Gate3 |
| Existing product compatibility remains mandatory | G12/current public/runtime; each affected slice; M | History/reopen/download/delete/regeneration/lineage, Custom Preview-before-Run/Structured Review/decision continuity, seven families/explicit selection/no source-truth winner, API/schema/immutable artifacts/native download | Every owner; Gates2–3 |
| Maintenance/verification limits retained | AGENTS/bounded-execution/jsdom; approved executable scope; M | Preserve Vite advisory without invented CVE, jsdom/Browserslist closure and warning/CSS/performance limits; Gate1 Mixed/Narrow. Serial heavy top-level suites, unchanged internal config; distinguish policy/OS206/stdin/environment/actual test failures, absence versus empty; old roots untouched | Affected scope; every gate |

## 12. Product tiers, parallel roadmap and Release gates

The target remains **Bounded Hosted Research Workspace v1.0**, **Model H —
Privately Hosted Individual-Account v1.0**, with public verified-email
self-registration. Private describes workspace ownership, not repository visibility.

| Tier | Preserved selected promise |
| --- | --- |
| Minimum | Accepted account/profile/tenant/Action/BFF/React; operator MFA/AuthDB-4/lifecycle; owned PG data/migration/rollback/export/delete; abuse/quota/audit; hosted secrets/TLS/observability/recovery; at least one fully accepted new source; internal formative and Gates2–6 |
| Preferred | All three sources independently accepted; separately approved optional provider logout; maturity beyond Minimum, hosted extension only after supported-scope acceptance |
| Post-v1.0 / separately gated | Teams/organizations/sharing/billing/social-enterprise/linked identities; ordinary-user MFA not separately selected; back-channel logout; local-cloud sync/offline accounts; general crawling/arbitrary URLs/more sources; bilingual UI/reports; store distribution/object storage/large artifacts |

Minimum security/rotation/restore cannot be downgraded. Email autolink remains
forbidden. Zero accepted new source requires explicit product rebaseline.
UI/report English; metadata en/zh-Hans; Steam reviews English/Simplified Chinese.
Language is not region, nationality or representative market evidence.

| Work line | Hard sequence and convergence |
| --- | --- |
| Proof/auth | G17AC accepted -> G17AD B2 contract -> separately approved B2 runtime plus remaining Proof-P1/P2 -> full L3 disposition; separately approved real custody/W3/Resend/backend converge -> W4 configuration -> W5 readback -> W6 harness -> W7 provider-only development/pre-BFF staging6a -> W8 production zero-user permanent issuer/domain/plan/region readiness -> separate BFF freeze -> BFF runtime -> React -> browser staging6b |
| Data/lifecycle | AuthDB-4 + PG History + PG Project Records -> canonical owner publication -> migration/verification/activation/cutover -> rollback -> cross-domain export/delete |
| Sources | OpenCritic method/legal -> separately approved runtime/offline/live -> ITAD corresponding gates -> Gamalytic corresponding gates |
| Hosting | Host/region/domain/PG/secrets -> TLS/egress/quota/audit/observability -> backup/PITR/isolated restore/byte parity -> incident/recovery drills |
| Product convergence | Accepted accounts + owned data/lifecycle + source(s) + hosted security/recovery -> internal formative -> Gate2 -> Gate3 -> Gate4 -> Gate5 -> Gate6 |

W8 precedes BFF freeze; provider-only6a needs no BFF; browser6b follows BFF/React.
L4 is not a circular L3 predecessor. Data/lifecycle, source-method/legal, W3 and
hosted design may proceed in parallel under separate scope. Export/delete needs
each domain owner to converge. No other package is started by G17AD.

| Gate | Preserved state and acceptance |
| --- | --- |
| Gate1 | Closed Overall Mixed/Narrow with bounded limitations |
| Pre-Gate2 | Included architecture/threat model, account/browser, PG/migration, source/legal/live, hosted operations/recovery and internal formative converge |
| Gate2 | Mandatory, unapproved, unstarted; at least3 non-developer participants/4 games. Developer/Codex/ChatGPT cannot count; account/recovery/research/evidence/save/reopen/download/delete/regeneration/lineage/session/source-failure/export-delete comprehension |
| Gate3 | Technical/security/dependencies/licenses/vulnerabilities, auth/CSRF/RLS/operator/cross-user; Windows/Chrome/Edge/a11y/200%/native download; data/migration/rollback/restore/byte parity/export/delete/source/legal/live/cost/quota/recovery |
| Gate4 | Independent repository visibility decision |
| Gate5 | Exact main/tree/scope/source/support/API/schema, IdP/PG/migration, security/user/legal/live/restore evidence, artifacts/IDs/hashes/upgrade/migration/rollback/limitations |
| Gate6 | Separate executable Release-qualified tag/Release/assets/readback contract; no tag/title/date/asset implied here |

Inherited estimates remain unchanged: Gross34–61/41–72; Critical14–24/16–27;
Parallel20–37/25–45; Authentication9–14/11–17; AuthDB-4 4–7; Data11–18 before
hosted recovery and13–22 including managed PG/recovery. AuthDB-4 is included in
data, different views are not additive. This is not a DB runtime slice and does
not decrement a DB countdown. No unique-owner/before-after/overlap evidence
supports new numbers or a release date.

## 13. Documentation acceptance and stop state

G17AD requires actual Git identities/ancestry/scope/modes; exact new-document
readback; complete original byte prefixes for AGENTS/Master; UTF-8/no-BOM/LF/
final newline; headings/tables/fences/inline code; actual local path/link and
pinned source locators; case/command/response/effect/state/finding/budget/schema
cross-check; full incremental diff/privacy/current-status/roadmap review; M/S
and all non-material blob/mode preservation. These correctness, security,
integrity and authority checks are delivery requirements. Redundant omnibus
static batches are not automatic prerequisites.

Reads were scoped to the relevant current handoff/history, Master matrix/ALL/
budgets, G17AB11–13 and candidate contracts; proof owner inventory and the
source/test/fixture sections governing dispatch, capture, Scanner, schemas,
counts and finalization; governing product/authentication/IaC/canonical/migration/
maintenance sections; and public README/architecture/sample/positioning/demo
impact locators. This is not a claim to reread every historical line. Current
public documents require no product write: the local30/30/uncomposed distinction
stays true. Proof README retains its exact accepted blob and historical provenance.

All runtime/test/package/WSL/Terraform/provider/TLS/DB/browser/live/Gate2
verification is **OMITTED — NOT PASSED**. No Python/Node/Go, unit/static runtime
tools, Setup, builds, native qualification/probe, provider request, DB command,
real Chrome/Edge/200%, package signature or private evidence hash verification
runs here. Historical G17AC105/native/hash evidence retains Section2 provenance.
Three WSL worktree statuses remain explicitly waived/unverified, not clean.
No old grant/evidence/credential/.env/key/session/security log is read and no
private custody/retention/cleanup action occurs.

After exact B->M->S delivery, stop for independent **G17AD documentation
closure/readiness review**. The exact B2 candidate is ready for separate
implementation approval subject to unexecuted native/platform/observation/hazard
acceptance. Future actual hashes/IDs/times and platform observations are future
evidence, not missing core design. No successor implementation phase number,
prompt, grant, native admission or extra correction phase is assigned or started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## 14. Governing and pinned source locators

[MASTER]: auth0_synthetic_provider_secret_state_omission_proof_contract.md
[G17AB]: phase_6g_g17ab_auth0_c5_secret_response_variant_exact_contract_freeze.md
[G17AC]: ../infrastructure/auth0_synthetic_proof/README.md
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
[BWRAP]: https://github.com/containers/bubblewrap/security/advisories/GHSA-pxhw-h44j-8pfx
[GODEC]: https://github.com/golang/go/blob/go1.25.8/src/encoding/json/decode.go
[GOENC]: https://github.com/golang/go/blob/go1.25.8/src/encoding/json/encode.go
[SDKSET]: https://github.com/hashicorp/terraform-plugin-sdk/blob/v2.40.1/helper/schema/field_writer_map.go
[PMOD]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/go.mod
[PSUM]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/go.sum
[PCLIENT]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource.go
[PDOC]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/docs/resources/client.md
[PEXPAND]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/expand.go
[PFLAT]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/flatten.go
[PVAL]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/value/value.go
[PTEST]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/resource_test.go
[FTEST]: https://github.com/auth0/terraform-provider-auth0/blob/573bb7646fdcd2b4bb19064c36ae5622dfe0e876/internal/auth0/client/flatten_test.go
[SDKCLIENT]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/client.go
[SDKREQ]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/management_request.go
[SDKTEST]: https://github.com/auth0/go-auth0/blob/166846b5ac14a12faeef4d0c69e54dc034424b7e/management/client_test.go
[TFWRITER]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/plans/planfile/writer.go
[TFCONFIG]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/plans/planfile/config_snapshot.go
[TFPROTO]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/plans/planfile/tfplan.go
[TFJSON]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/command/jsonplan/plan.go
[TFSTATE]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/states/statemgr/filesystem.go
[TFAPPLY]: https://github.com/hashicorp/terraform/blob/87488977e32a400445e0c0b4d95c0713a5eee941/internal/backend/local/backend_apply.go

Governing subjects remain with [G15][G15], [G16A][G16A], [G16H][G16H],
[G16J][G16J], [G17T][G17T], [G17U][G17U], [G17V][G17V], [G17W][G17W],
[G17X][G17X], [G17Y][G17Y], [G17Z][G17Z], [G17AB][G17AB], [G17AC][G17AC],
[bounded execution][BOUNDED] and [jsdom maintenance][JSDOM]. This subordinate
B2 contract does not supersede unrelated product, security, data, custody,
verification or delivery authority.

[PROOF]: ../infrastructure/auth0_synthetic_proof/README.md
