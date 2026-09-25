# Phase 6G — R4: Joint Game Evidence Report Implementation

## Scope and authority

This implements the separately approved runtime slice of the
[joint contract](phase_6g_r4_joint_report_contract.md), without another readiness
or freeze decision. Starting pushed main was
a38b1dfa696fa0d70bfdd6bf7885cf2ef7cc041b, tree
e9910bb45bc6b3037774cf4250655d492a774653, sole parent
31aed6e52f787c5ad2d2f1fb990f0ce3f3562041. The assigned feature is
`codex/phase-6g-r4-joint-report`; delivery is direct fast-forward/main-only.
Exact material, required CI, automatic-deployment observation and final Git
read-back belong to [the handoff](../../../PROJECT_HANDOFF.md) and the
[milestone ledger](../../history/milestone_history.md). This implementation record is
not a production activation, migration or live joint-report acceptance.

The author subsequently approved a separate Steam candidate and optional Store
page supplement slice, only after this R4 slice's acceptance and delivery.
That successor does not expand this material change. R5's
[session usability](../identity/phase_6g_r5_session_usability_contract.md) and
[account semantics](../identity/phase_6g_r5_account_semantics_contract.md) remain independent:
no 30m/4h policy, automatic login/replay, compensation or callback change ships here.

## Implementation owners

| Area | Actual modules and responsibility |
| --- | --- |
| Contract and publication | `research_reports/joint_contract.py`, `joint_report.py`, `joint_integrity.py`, `joint_publication.py`, `joint_metadata_originals.py`: closed tagged family/descriptor, fourteen sections, exact canonical originals and integrity |
| Sources and identity | Existing IGDB, Wikidata, Store, Reviews, OpenCritic and ITAD collectors; `sources/joint_igdb_identity.py`, `joint_request_boundary.py`, `joint_transport.py` retain exact identity, endpoint and permit boundaries |
| Execution and models | `services/joint_game_evidence.py`, `joint_execution.py`, `research_reports/joint_projection.py`, `joint_critic.py`, `joint_synthesis.py`; existing owned worker and cost-provider owner perform two model stages |
| Persistence | Additive `r4jg0020`; `storage/postgresql/joint_registry.py`, `joint_sources.py`, existing report repositories/UoW, account export/disablement and exact catalog owners |
| Protected composition | `api/bff_joint_config.py`, `bff_joint_resources.py`, `bff_joint_identity.py`, `bff_joint_runtime.py`; existing direct/continuation HTTP, Render ingress and resource lifecycle |
| React | `JointReportWorkspace`, `JointReportResult`, `JointEvidence`, `jointReport`, generated closed JSON schema, existing App/history/transport/original-download owner |
| Verification | `test_joint_*.py`, `tools/verification/joint_*.py`, React fixtures/tests and localhost `tools/joint-report-smoke.html`; all invented evidence, no copied private supplier originals |

The nine older families retain their twelve-section report/annex interpretation.
Combined still means IGDB plus Wikidata. The new protected-only family is
`joint_game_evidence`, operation `research_report_joint_game_evidence_run`,
outer `selected_joint_game_evidence_v1`, report `joint_game_report_v1`,
public `automatic_joint_game_report_v1`, descriptor1 and history metadata/lineage2.
Filesystem/CLI publication rejects this family; existing local paths are retained.

All fourteen ordered sections belong to Report navigation and body, availability,
Evidence, canonical JSON/Markdown, history and owner export. Sections eight and
nine are professional critic evaluation and pricing/promotions. Source disposition
and section availability are distinct. Ordinary missing streams continue when
at least one traceable substantive fact remains; one stream is limited.
Identity-only/all-missing/all-excluded returns an execution outcome with no model
call, publication, private fallback or slot use. Media excerpts, player testimony,
first-party descriptions and price observations retain separate roles.

## Immutable identity, bounded execution and accounting

One server registry manifest fixes the research object/revision, canonical IGDB
anchor, exact cross-IDs, provenance and source-use versions. Verification time
and expiry are admission metadata outside the scope hash. Maximum validity is24h;
revoked/future/conflicting identity stops. Expired identity requires the same
budgeted exact-ID reads to re-establish every binding before model dispatch.
A bound but excluded/unavailable stream can therefore prevent renewal of an
expired manifest; valid manifests still allow ordinary partial-source continuation.
No Generate-time discovery, replacement lookup or changed-scope child is permitted.

The fixed fact partitions are12/8/8/16/14/6 for IGDB/Wikidata/Store/Reviews/
OpenCritic/ITAD, total64, with no borrowing. Two acquisition streams may run at
once; one request per provider, including a shared Steam lock. Maximum17 HTTP
requests means14 evidence requests plus3 Twitch lifecycle requests. Per-stream
limits and response-byte bounds remain those in the approved contract.
Acquisition is120s and foreground execution240s. Initial session admission
requires the whole240s plan within the original active300s proof.

Four forced-RLS tables retain manifests, shared provider grants, runs and permits.
Permit occupancy commits before HTTP; request keys are unique per run/stream.
Unknown commit returns no dispatch permission. Failed/unknown requests do not
refund occupied requests or maximum bytes. Rebuilding application owners does
not renew a grant. Grants contain finite account/window/scope/use references,
zero incremental spend and no overage exposure. Missing source authorization
excludes the stream before reading its key or constructing its client.

Existing GPT-6 Luna cost admission and raw usage settlement remain the sole
model ledger. Exactly extraction4096/synthesis6144 output limits,262144-byte
request limits, medium/standard reasoning, default tier and no tools/store/
stream/background/retry. Unknown raw usage preserves its hold; source grants
do not substitute for model spending authority. Original proof can legally
settle/close after invalidation; it cannot dispatch another stage or publish.

Prompt strings are independent versioned assets in
`backend/src/game_market_intel/research_reports/joint_synthesis.py`.
SHA-256 is over the exact UTF-8 string, without an added newline:

| Asset/version | SHA-256 |
| --- | --- |
| joint-game-evidence-extraction-v1 | 9800f06fe5e8096c459009676d2010953190cb34770ff286d0af2623b96f313b |
| joint-game-evidence-synthesis-v1 | b11a5b05c6dab54fb4521327f949089e739a15b97b8fc297e94a04fb67f01534 |

## Migration and explicit operator boundary

`r4jg0020` follows `r4oc0019` without editing predecessor migrations.
It adds four tables/four fixed-search-path functions and the new report CHECK
branch. Exact catalog, report, cost, disablement, account-export and receiver
admission profiles include the new revision. R5 policy and credentials are not
seeded or changed; no source manifest or grant is seeded. Startup executes no DDL.

Old-schema closed mode remains usable with active R5. New-schema closed mode
does not read joint keys or construct joint clients. Enabled joint on old schema
fails before source/model composition. Existing retained legacy keys are not a
joint activation. Closed/forward repair is the supported recovery boundary:
downgrade deliberately refuses, preserving reports, tombstones, occupations,
cost and security evidence rather than claiming lossless rollback.

A future separately authorized operator must:

1. Approve exact source use/bindings/account/quota/retention/window and migration.
2. Validate `JointRegistryConfiguration` and use the existing restricted operator
   SQLAlchemy transaction to call `configure_joint_registry(session, configuration)`,
   then commit once. The helper invokes `gmi.configure_joint_sources(jsonb)`;
   it never owns credentials or automatically retries an uncertain commit.
3. Verify the same manifest/scope and durable grants through
   `read_joint_registry`. Revocation uses the finite operator function
   `gmi.revoke_joint_sources(owner, manifest, grant)`, never quota reset.
4. Supply the finite `GMI_BFF_RESEARCH_JOINT` JSON (owner/start/end/current policy,
   manifest_id/scope/configured_streams), existing model/key settings and
   `GMI_BFF_RESEARCH_MODE=joint_selected`. The window is at most one hour;
   conflicting legacy research profiles are rejected. Settings do not create
   a grant or default owner/model allowance.

This task executes that sequence only against its loopback synthetic database.
Production stays on the archived r4oc0019 closed configuration. No production
SQL, live source/model requests, credentials, provider-console configuration,
manual deployment or new service are authorized or performed.

## Acceptance and preserved failures

Final local feedback passed 359 focused backend tests, complete local mypy
`src tests` over 522 files, frontend typecheck and 77 tests in four affected
report suites with canonical workers. Ruff lint and format over all 610 Python
files passed. Complete backend, Linux/win32 typing, canonical seven-path CLI,
full frontend, protected build/loader and extension gates are CI-owned; their
actual material result is recorded in the handoff, not inferred from older runs.

Final dedicated PostgreSQL 18.6 attempt16 passed all 30 gates. The catalog
fingerprint is `05f6079bb2059a6482be1876b828aab0e511afd16cf5d2e9aa1cddd755e485dc`:
23 tables, 234 columns, 61 indexes, 80 policies, 38 functions and 408 constraints.
It covers original active300s proof through source/model/publication boundaries,
observed revoke/rotation lock orderings, original-D expiry, legal settlement and
unknown-usage occupancy. No test rewrites the session deadline. Controlled-clock
unit coverage separately verifies an observed provider-lock wait crossing D.
Cross-owner, absent and wrong-family parents are rejected; a joint/legacy race
for the fifth slot creates exactly one report without eviction.

Disabled composition has zero routes; closed and joint protected compositions
both have 28, or 29 with the existing configured password receiver. The family
uses existing paths. Real source calls, real model calls and production SQL are
all zero. Earlier successful narrower PG attempts remain bounded historical
evidence; attempt16 is the expanded final local gate.

The synthetic protected BFF uses real source parsers/projections, real SDK
MockTransport and real PG transactions. Root and same-scope partial child use
different acquired sets; parent bytes stay unchanged. Dedicated authenticated
artifact GETs check terminal LF, byte length, SHA-256, JSON decode and history
parity. Owner export includes exact root/child originals, separately minimized
deleted-report tombstones and owner-isolated admission records; it omits credential
digests. Five slots, sixth-request refusal before IO and explicit deletion are
exercised. Catalog drift probes reject disabled RLS, public grant, changed function
search path and unexpected columns, with each diagnostic transaction rolled back.

Actual React localhost smoke covered14 navigation destinations, both new sections,
complete/partial/limited/insufficient states, evidence focus, history reopening,
keyboard/reflow,401 clearing and503 unavailable behavior. These are synthetic
components, not hosted Auth0, native Save As or real200% acceptance. The IAB blob
action did not establish a filesystem download; no root cause was inferred.
Connected Chrome subsequently saved both PG attempt10 originals into the resolved
Windows Downloads Known Folder. Before/after filename correlation and disk hashes
matched: JSON103607 bytes
`a50b8a77d657bb16c1c28b59e437eeb0be9e4fe5feb36bc247d90978e1dcaa71`;
Markdown18167 bytes
`b706bc69245c28d8d8a1ddc754eef352af33911d4017dee8c4f2fa2c9daeabc9`.
Both end in LF. The UI now distinguishes verified original/download requested
from proof that the browser saved the file. User download files are retained.

Failure receipts remain in task-owned external synthetic evidence directories.
Early PG fixture/admission failures and later passing narrower attempts are kept.
Attempt9 used an out-of-range synthetic seed, corrected without runtime changes.
Attempt13 expected404 for deleted-parent intent; the existing public contract is
409 continuation_unavailable, now asserted with zero additional IO/cost.
Attempt14's fixture tried changing the original session deadline; the R5 trigger
correctly rejected it. The corrected test waits for the original D without
changing policy, evidence or triggers. The earlier91-test frontend run used an
unsupported worker override and is excluded as a final canonical gate; the later
77-test run used unchanged canonical workers and passed. A new closed-mode unit
fixture initially asserted no legacy clients; it now tests the actual new-joint
boundary explicitly. No required assertion, suite, retry or worker contract was
removed. Formatting used small exact replacements with AST equality, not
whole-file formatter writes; SQL constants and catalog fingerprints were preserved.

The first material CI35978006955/job107562959939 failed:41 backend failures,
8466 passes and2 skips; later CLI/frontend/extension gates did not run. Optional
transport=None changed legacy HTTP mock injection; omission unless explicitly
injected restores that call contract, with typed finite transport options.
Catalog ceilings, the closed operation union, additive migration head/length and
joint CHECK projection needed exact test alignment. Historical migration hashes,
network isolation and old-schema equality assertions remain enforced. The scoped
correction passes all176 affected regressions (including joint collectors and
identity),610-file format/lint and the two changed production modules' mypy.
An intermediate untyped kwargs attempt failed focused typing and was replaced;
a partial test-file mypy invocation lacked fixture module context and is not a
complete typing pass. Frontend typecheck and55 canonical-worker workflow tests
pass, including the explicit download-request status assertion; an initial
ambiguous status-role selector failed and was corrected to the exact message.
Corrected material CI still owns complete acceptance.

Post-material React reflow also passed at320/390/640 CSS pixels:14 destinations,
keyboard navigation/focus, locally scrolling tables, history reopening, the
same-scope confirmation dialog/Escape focus return and503 hiding. No page-level
horizontal overflow or console errors/warnings were observed. Viewport overrides
were reset, the task tab closed and Vite stopped; no native200% claim is made.

## Custody and remaining product boundaries

Task-owned browser tabs and Vite were closed. The final PG verifier disposed its
engines and completed with exit0; its labelled container was stopped and read
back as not running. Earlier attempt containers were also stopped. Synthetic
containers, receipts and downloaded originals are retained outside the repository;
old private materials are not accessed or copied. At 08:52 UTC Sep24 all listed
custody deadlines below were still future. No custody action was performed.

README, architecture, walkthrough, source matrix, backend guide, joint contract,
R5 dependency links and handoff/history are the affected documentation owners.
AGENTS, project positioning and legacy sample reports were reviewed without
changes: their rules, portfolio boundary and older-family examples remain valid.

The archived production history is5/5 including report-d84d671fee16; this is not
a fresh production data read. Archived global/A spent33600425 usd_nano are the
same constrained spend, not additive or a new budget. Existing source acceptance,
seven earlier live OpenCritic failures, PARTIAL qualifications and download limits
remain in their original phase records.

Original custody deadlines remain Reviews/two pre-migration backups Sep25T16Z,
R5 private mail Sep26T16Z, ITAD Sep27T16Z, old registration mail Sep28T16Z and
GPT-6/new OpenCritic receipts/originals Sep30T16Z. No extension, deletion, new copy
or TTL action is implied. R5 successor policy and account semantics, real joint
content quality, public source-use rights,3-nondeveloper/4-game value acceptance
and R6/R7 Release obligations remain open in their existing registers.
