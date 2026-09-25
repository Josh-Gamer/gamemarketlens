# Phase 6G — R4: Bounded Custody Inventory, Explicit Object Disposition and Evidence-Preserving Closure

## Scope and authority

2026-09-20 UTC. This is the approved R4 custody slice, not a new phase,
34-row/DA authority, account-deletion system or runtime implementation.
The user confirmed the exact A/B1/B2/B3/C deletion set after the inventory,
accepted the lost recovery points and server originals, and explicitly declined
recovery, regeneration, re-download, replacement copies or new backups for D1–D4.
All unmodified objects retain their original deadlines; no TTL, reminder,
background cleanup or automatic future action was created.

Starting pushed main was `0535475a3c91b5f7e9cbd701134b7f470d6e4e3f`, tree
`4d92b5e2f403d42b4b6042b6cd7534204ecabc47`, sole parent
`db9cf9af078f74888a1e5235e1c7b00d38c583a6`, title
`docs: record R4 live-child delivery status`. Fresh native fetch/FETCH_HEAD,
local main/origin/main, direct remote and GitHub agreed at inventory, before
destructive work (16:59:19Z) and before documentation work (17:12–17:13Z).
Both assigned and main worktrees were clean, 0/0, with no conflicting Git operation
or external MOVED MAIN. Current delivery facts belong to
[handoff](../../../PROJECT_HANDOFF.md) and [history](../../history/milestone_history.md).

The product remains material `692f80fa4044b3d61ced11cc83c6fc20daa2a90f`,
runtime tree `8d9bd2980fb567229ddb0fd446e2587236321d5b`, schema `r4it0016`.
This slice changes no code, migration, provider, model, dependency, CI,
configuration or production connection. No deployment was requested for docs.

## Exact inventory, decision and result

Times below are UTC. Aliases A–E identify the user's confirmation rows.
Private literal download paths were resolved from the user-authorized existing
R3 receipts and checked individually; this public record deliberately omits
personal absolute paths and creates no replacement private path archive.

| Object | Original deadline | Approved decision and fresh result |
| --- | --- | --- |
| A: Neon `br-empty-cloud-ardwji9z` | 2026-09-22T00:13:59.317150Z | Early delete approved; one DELETE returned 200; absent from the correct project's successful list at 17:02:39.719Z; operation terminal state NOT VERIFIED |
| B1: Neon `br-snowy-credit-arlislu6` | 2026-09-22T16:29:28.551199Z | Early delete approved; one DELETE returned 200; absence verified at 17:04:40.305Z; operation terminal state NOT VERIFIED |
| B2: Neon `br-old-paper-ar7pfas0` | 2026-09-22T16:29:28.551199Z | Early delete approved; one DELETE returned 200; absence verified at 17:09:11.420Z; operation terminal state NOT VERIFIED |
| B3: Neon `br-odd-union-arko08d4` | 2026-09-22T16:29:28.551199Z | Early delete approved; one DELETE returned 200; absence verified at 17:10:16.894Z; operation terminal state NOT VERIFIED |
| C: `report-5535f7c1f7df`, combined Hades, generation0 | 2026-09-22T16:29:28.551199Z | Early normal owner Delete approved; 200/completed, then absent from active history; verified at 17:12:11.600Z |
| D1/D2: old R3 Hades JSON original / `(1)` | 2026-09-22T16:32:25.113694Z | User confirms accidental deletion; both confirmed historical paths independently absent at 16:45:29.4840630Z; no deletion by this slice |
| D3/D4: old R3 Hades Markdown original / `(1)` | 2026-09-22T16:33:15.021781Z | User confirms accidental deletion; both confirmed historical paths independently absent at 16:45:29.4840630Z; no deletion by this slice |
| Reviews browser Witcher `report-dc91b20c3512` | 2026-09-25T16:00:00Z | Retain unchanged; active root in post-delete owner history; future disposition remains author's manual duty |
| Reviews direct Hades `report-f9a32bce6da6` | 2026-09-25T16:00:00Z | Retain unchanged; active root in post-delete owner history; same manual duty |
| ITAD parent `report-3a20a9528f03` | 2026-09-27T16:00:00Z | Retain unchanged; active generation0/root |
| ITAD child `report-a7ae427ed54f` | 2026-09-27T16:00:00Z | Retain unchanged; active generation1, parent/root remain `report-3a20a9528f03` |
| E: existing R3 `baseline.json` and `final-files.json` receipts | No independent deadline established here | Explicitly retain both, unchanged; do not inherit the downloaded reports' deadlines or delete them in this slice |
| Necessary Reviews / ITAD parent-child safe receipts | 2026-09-25T16:00:00Z / 2026-09-27T16:00:00Z | Existing obligations retained; authorization to retain does not establish a particular disk file exists; no additional private directory search or cleanup |

Fresh UTC at the end of operational work was 2026-09-20T17:14:02Z
(Beijing 2026-09-21T01:14:02+08:00). Every known dated row above was then
before its deadline; no known already-expired row was found. This is a dated
observation, not a standing claim that the obligations remain unexpired.
The two R3 receipt deadlines are unknown independently, not silently extended.
The report deadlines continue to bind the retained objects and necessary
receipts; no future deletion is promised by this task.

## Neon execution and recovery limits

The normal signed-in Chrome Neon Console was scoped to project
`spring-water-72485860`. Fresh successful metadata at 17:01:07.071Z and
each sequential post-action list established the exact remaining target,
parent `br-square-heart-armkku0s`, ready/no-pending state, default=false,
protected=false, no child and no associated compute. UI confirmation displayed
the corresponding exact name before each destructive submission:

| Alias | Exact name | DELETE submitted UTC | Returned delete_timeline operation |
| --- | --- | --- | --- |
| A | `r2-pre-g18m0014-20260914t172745396524z` | 17:01:51.686Z | `1484e6ee-2c84-4e99-9a8e-01347b224d85`: running |
| B1 | `r4-report-backup-20260916t095411z` | 17:04:06.116Z | `e0b6e605-a411-4ebd-aeb3-b2c1b5546dc4`: running |
| B2 | `r4ad-pre-migration-20260916t205556z` | 17:05:10.739Z | `2e0b60d7-a960-4889-81c7-e0c55d51f0f7`: running |
| B3 | `r4itad-pre-migration-20260919t1725z` | 17:09:48.317Z | `3981841c-3d6c-4b08-a825-bc29785aa670`: running |

Each exact DELETE was submitted once through the normal Console; each returned
HTTP200. Initial response branch state was pending `storage_deleted`.
Successful project-list responses and the visible Console then removed the
targets sequentially. Final successful list contained only production
`br-square-heart-armkku0s`, ready, root/default; sole endpoint
`ep-restless-night-arv3aoeu` remained attached to it, idle/no-pending.
Idle versus earlier active is ordinary compute state, not endpoint deletion.
No cascade, unprotect, reparent, default change or production mutation occurred.

The [official deletion contract](https://api-docs.neon.tech/reference/deleteprojectbranch)
distinguishes submitting deletion from completed returned operations.
The [operation lookup contract](https://api-docs.neon.tech/reference/getprojectoperation)
was consulted. One read-only navigation to A's exact operation status endpoint
was blocked by the browser (`ERR_BLOCKED_BY_CLIENT`); no alternate channel,
new credential or repeated deletion was used. No final succeeded/failed operation
status was obtained for any of the four. Therefore **logical object absence is
verified, but platform operation completion remains NOT VERIFIED**.
The initial running values are observations at response time, not assertions
that the operations are still running now.

The four listed recovery points are no longer available in the project list.
They were not four current complete backups; notably the ITAD pre-migration
branch predates later ITAD parent/child/cost data. Production remains, but no
equivalent accepted replacement backup or current PITR/recovery assurance was
created or established. Historical recovery evidence remains valid at its
original checkpoint; it cannot prove that these same copies remain recoverable.
No cloud physical-block/WAL/provider-copy secure-erasure claim is made.

## C: normal product deletion and preservation

Normal A owner-scoped session/history succeeded. One ordinary session Retry
session check restored an unavailable session; existing authenticated context
was used, without reading cookies/storage or credentials. Earlier normal
product entry woke the Render Free service; no manual wake/restart/deploy was
performed. Ordinary session checks can maintain session state; this was not a
zero-write cloud audit.

Pre-delete owner history contained exactly the five approved active summaries.
C matched `igdb_wikidata_game_profile`, Hades, generation0, null parent and
self root. Owner verification used the authenticated owner-scoped product
boundary and the approved matching set, not an independent database owner query.
One user-authorized normal C detail GET returned200 to display Delete; no
detail response body was extracted, parsed, exported or saved by the agent.
The confirmation displayed exact C ID, family and saved timestamp.

At 17:11:35.499Z, one normal product DELETE was submitted. HTTP200 returned
`outcome=completed`, `operation=delete`, exact C ID, no warnings/errors.
The automatic owner-history GET returned200 and the UI confirmed deletion.
At 17:12:11.600Z, the remaining four safe summaries were byte-for-byte equal as
serialized DTOs to the pre-delete set minus C, including dates, family and
parent/root/generation. The UI reported **4/5: three roots and one child**.
The observed interval contained exactly one detail GET, one DELETE and one
history GET; no artifact request, export or business-generation request occurred.

Current owner-bound deletion owners are
`api/bff_report_history_http.py`, `services/owned_report_history.py` and
`storage/postgresql/report_history_repositories.py` under
`backend/src/game_market_intel/`. The existing committed delete transaction
retires the active report as user_deleted and removes exactly JSON/Markdown
server originals; tombstone/lineage and cost/audit records remain.
The completed response plus before/after history verifies the product deletion
contract. No separate SQL artifact count, tombstone/ledger audit or physical
erasure verification was performed; no old artifact endpoint was downloaded.
The production branch/endpoint/database and Render service were not deletion
targets. Research, global/A cost admission, key and saved_parent were never
reopened or changed. Archived cost totals were not re-audited in this slice.

Historical user_deleted IDs `report-20e565687637`,
`report-194c5761fc2c`, `report-5e0ac2c0bf74`,
`report-b168612ef89f` and `report-5dee1e54b2fb` were neither restored nor
deleted again. This is not a database-total-row assertion.

## D1–D4 and the two retained receipts

The user separately authorized reading the existing R3 download receipts.
Both existed as ordinary files: `baseline.json`,1850 bytes and
`final-files.json`,2889 bytes. Their historical observations are
2026-09-15T17:42:43.330570Z and 2026-09-15T17:45:31.773845Z.
They establish the literal original and `(1)` download paths for report
`report-20e565687637`; all four exact host-user path checks returned
ItemNotFound, not AccessDenied, at 2026-09-20T16:45:29.4840630Z.

The user confirms personally deleting D1–D4 accidentally. Deletion time,
mechanism, Recycle Bin, sync versions and other copies remain unverified.
The agent did not delete these files in this slice. The user's decision not
to recover them does not turn that loss into prior planned disposition.
No restoration, new report, re-download, copy, hash reread, recycle-bin
inspection or unapproved-directory search followed.

Historical accepted download bytes/hashes remain historical evidence:

| Format, original and collision copy | Historical bytes | Historical SHA-256 |
| --- | ---: | --- |
| JSON | 48423 | `3ffeaf0523ccc50a9c4c1b8373c777cc94ad21200eb64fa9b15c14cdc7cd9178` |
| Markdown | 18147 | `ee4c0cfdf7c3a415291d5aaa37beb6ad94ecfdd22da28731d061c70f031913fb` |

The original R3 pre-download baseline limitation and later accepted supplement
are not rewritten. These local report files are currently unavailable for fresh
byte/hash re-verification. Neither full-copy disposition nor permanent clearing
nor secure erase is established. Both existing receipt files remain untouched;
no historical result or receipt deadline was rewritten, and no new private
receipt was created. The ITAD migration record already says no private receipt
file was retained; this slice invents none. Old ACL-blocked test directories,
platform logs and public evidence are outside the deletion set.

## Evidence continuity, verification and remaining work

[Live ITAD child](../sources/phase_6g_r4_live_itad_child.md) remains **PARTIAL** overall:
actual durable child/lineage/original integrity, parent preservation, settled cost
and closure retain their independent acceptance. Original capture enum/UI label,
generated-response bytes and complete early-session count remain NOT VERIFIED.
There was no retry to fill that gap. The earlier closed Render/ledger/key/grant
observations remain archived evidence, not a new full audit.

Finite browser metadata, safe history/delete responses and exact path metadata
were checked; task-created tabs and network observation ended at17:13:02.589Z.
No raw body/log/private path was added to Git. The initial sandbox native Git
attempts failed on worktree metadata permissions and HTTPS443 connectivity;
HTTPS generic proxy and Git-specific transport variables were unset in checked
Process/User/Machine scopes, and Git proxy configurations had no matching entries.
DNS returned an address, which did not establish a root cause. Supported host
execution succeeded without a proxy override. Failed attempts are excluded
from authority. No Windows/Git/proxy/DNS/Environment persistence changed.

Documentation review covered AGENTS, handoff, README, architecture, sample,
positioning and demo. Stable workflow/schema/provider boundaries are unchanged.
Only this record, handoff/history and source-matrix current availability change.
UTF-8/no-BOM/LF, exact scoped diffs, relative links and privacy were reviewed.
Normal docs CI owns push acceptance; pytest, PostgreSQL, Auth0, frontend and
extension full suites were intentionally NOT RUN, not passed. No manual CI
dispatch/rerun, PR, remote feature branch, tag or Release.

This bounded disposition is not full R4, account erasure, data-rights closure
or long-term recovery acceptance. R4 multi-game quality, real owner export,
scoped deletion/full closure, sustained research/author cost/source abuse and
recovery arrangements remain open. R5 public signup/verification/recovery,
necessary mail/abuse/support remains public-v1.0 work; R6 joins seven mainlines
with human value; R7 requires an exact version/build/deployment/evidence and
migration/rollback release contract; R8 is bounded maintenance.
The seven mainlines/A–I remain source quality, research/cost, public identity/mail,
data rights/custody/recovery, reliability/Free resources, dependencies/browser/
assistive technology/download/extension packaging, and human value/release.

OpenCritic/ITAD/Gamalytic personal permissions remain confirmed; one new
information dimension is Minimum, three Preferred; combined remains only
IGDB+Wikidata. Three nondevelopers/four games, sole G17AH34-row/DA,
DA/6a/6b/W8 open, G17AG amended-byte regression **OMITTED BY USER — NOT PASSED**,
legacy local/opt-in, unscheduled ProjectPG and server-side keys/noBYOK remain.
Existing v0.9 tag/Release is untouched.

At the disposition checkpoint, the next candidate was a separately bounded,
supported read-only check of the four recorded Neon operation terminal states,
with no DELETE retry or recovery. The following later observation records that
approved check; the original DELETE responses and absence evidence above remain
historical facts.

## Later R4 bounded read-only operation verification and custody record closure

This is the approved **Phase 6G — R4: Bounded Read-Only Verification of Neon
Deletion Operations and Custody Record Closure**, observed on 2026-09-20 UTC.
Its bounded result is **UNABLE TO VERIFY: no suitable operation-read capability
was available in this session**. The task ends under stop condition C; this is
closure of the bounded check and its record, not platform deletion completion.

Fresh start at 21:19:38Z and pre-edit native fetch/FETCH_HEAD, local main,
origin/main, direct remote and GitHub agreed on
`9a05f384bbf394de38723bc68546e40fd0c2d95e`, tree
`00b0c4ed6f39a9faee74025800a081a297e40ab5`, sole parent
`2a34b7f3d32aca569593285b728c38e6b535655e`, title
`docs: record R4 custody disposition delivery status`.
Assigned and main worktrees were clean and 0/0, with no active Git operation
or external MOVED MAIN. The expected detached assigned worktree was prepared
as local `codex/phase-6g-r4-neon-operation-verification`.
Only this record, handoff and milestone history are in the material manifest;
Git delivery and actual normal push docs CI are recorded in the handoff/history.

### Access finding and exact results

Finite discovery of the available tool metadata found no Neon connector or
Neon operation-detail/list schema. The supported browser contract supplied UI
navigation and read-only DOM inspection, not an authenticated Neon API client.
One task-owned Chrome tab opened the exact project's normal Console using its
existing session; Console redirected to its production overview. The inspected
overview/navigation exposed no operation-detail entry for these IDs. No broader
project/account/tab enumeration, credential extraction or API URL navigation
was attempted. This does not prove that Neon lacks an operation lookup feature.

The task tab closed at **2026-09-20T21:22:33.018Z**. This is the common capability
observation time below, not a GET response time or a platform completion time.
Normal Console loading incurred ordinary control-plane page/session requests
and incidental overview metadata; their count was not captured. There was no
SQL connection/query, product history entry, Render access or database acceptance.

All four rows retain archived project `spring-water-72485860` and action
`delete_timeline`. Branch and operation IDs below are requested/archived
identities, **not newly returned fields**.

| Alias | Archived branch ID | Exact operation ID | Observation UTC | Fresh raw status / classification | Detail GETs |
| --- | --- | --- | --- | --- | ---: |
| A | `br-empty-cloud-ardwji9z` | `1484e6ee-2c84-4e99-9a8e-01347b224d85` | 2026-09-20T21:22:33.018Z | No response; unable to verify: no suitable read capability | 0 |
| B1 | `br-snowy-credit-arlislu6` | `e0b6e605-a411-4ebd-aeb3-b2c1b5546dc4` | 2026-09-20T21:22:33.018Z | No response; unable to verify: no suitable read capability | 0 |
| B2 | `br-old-paper-ar7pfas0` | `2e0b60d7-a960-4889-81c7-e0c55d51f0f7` | 2026-09-20T21:22:33.018Z | No response; unable to verify: no suitable read capability | 0 |
| B3 | `br-odd-union-arko08d4` | `3981841c-3d6c-4b08-a825-bc29785aa670` | 2026-09-20T21:22:33.018Z | No response; unable to verify: no suitable read capability | 0 |

For **each** row, returned id/project_id/branch_id/action/status, created_at,
updated_at, failures_count, total_duration_ms and operation-specific error
information are unavailable because no detail response was obtained. This is
not an API response with missing fields, an HTTP 404/401/403, or a fresh browser
block of an operation GET. Identity/action matching and optional branch-field
presence cannot be freshly assessed. No additional operation IDs were found in
the scoped archived record; no wider history or raw private response was searched.

Successful completion verified: **0**. Observed non-success status: **0**.
Observed unfinished status: **0**. Unable to verify: **4**.
The initial four HTTP 200/running responses and subsequent branch absence stay
accepted as history; neither finished nor still-running is inferred now.
This task issued **0 operation-detail GETs, 0 list-operation pages and 0 DELETEs**.
Platform failures_count/retry history is unknown and cannot be equated with
agent requests. No third read, polling, background task or future retry was set up.

The official [operation GET reference](https://api-docs.neon.tech/reference/getprojectoperation)
confirms the exact project/operation path and Bearer authentication; the
[branch deletion reference](https://api-docs.neon.tech/reference/deleteprojectbranch)
distinguishes submission from all returned operations finishing. The public
[release OpenAPI URL](https://neon.com/api_spec/release/v2.json) was not readable
through the web tool; a public-document shell read hit sandbox socket permission
denial and was stopped. The complete fresh release schema was therefore not
retrieved. No status was classified from a guessed enum. The approved success
criterion remains an identity/action-matched `finished` response, not merely
a non-running value. The earlier ERR_BLOCKED_BY_CLIENT remains only that earlier
client observation, with no root-cause or operation-record-existence claim.

If the author later supplies evidence, the minimal non-sensitive fields are
observation UTC and each exact operation's id, project_id, optional branch_id,
action, raw status, created_at, updated_at, failures_count, total_duration_ms
and a narrowly relevant safe error, if present. No credentials, headers, raw
session or full account history are needed. This task neither requests new
credentials nor depends on a future submission to end.

### Retention, recovery and verification limits

At fresh start 21:19:38Z and end of access work 21:22:33.018Z, the original
A deadline 2026-09-22T00:13:59.317150Z and B1–B3 deadline
2026-09-22T16:29:28.551199Z were still future. Their state remains deletion
submitted / object absence historically verified / terminal state unverified;
they are not four objects awaiting another DELETE. No deadline was extended.

C remains accepted completed owner deletion. D1–D4 remain user-confirmed loss
with no recovery/recreation. Existing baseline.json/final-files.json were neither
read nor changed; their independent deadlines remain unspecified. No downloads,
receipt/private-directory inventory, Recycle Bin or old helper inspection occurred.
The archived retained set is still 4/5, not freshly re-read: the two Reviews roots
and necessary receipts are due 2026-09-25T16:00:00Z; ITAD parent/child and necessary
receipts are due 2026-09-27T16:00:00Z. Their disposition remains the author's manual
duty, without deletion, extension, reminder or automatic cleanup authorization.

The four removed recovery points cannot be relied on as currently available
copies. No replacement backup or new PITR assurance was established. Recovery
and broader custody duties remain open; even four finished responses would not
prove physical-block/WAL/vendor-copy erasure or account-wide deletion.
The live child stays PARTIAL: durable save/originals/lineage/cost/closure passes
remain, while original capture enumeration, generated-response bytes and early
session totals remain unverified.

Protected production branch/endpoint/database and Render service were not
mutated. No operation mutation (DELETE/POST/PATCH/PUT), credential/key/grant,
research/source/model, report/file disposition, schema, migration, dependency, workflow, Environment,
system-setting or deployment change occurred. Schema `r4it0016`, runtime material
`692f80fa4044b3d61ced11cc83c6fc20daa2a90f` and runtime tree
`8d9bd2980fb567229ddb0fd446e2587236321d5b` remain archived product authority,
not a freshly accepted deployment.

Review is proportional to three Markdown files: literal exact edits, immediate
read-back/full scoped diffs, links, encoding and secret/privacy review.
AGENTS and relevant README/architecture/sample/positioning/demo text were reviewed
without changes because workflow/schema/provider behavior is unchanged. No local
Python/Node/PG setup or product suite ran; skipped CI product steps are not new
passes. Initial sandbox Git metadata/owner-identity failures were excluded;
supported owner-context native Git succeeded without safe.directory, proxy or
persistent configuration changes.

The sole next product recommendation is a separately approved bounded R5 public
identity and necessary-mail outcome. It is not implemented or authorized here.
This evidence-access gap is not a universal prerequisite for other product work,
and repeating the same operation-check slice is not the default next step.
All broader R4/R5–R8, G17AH/DA and child boundaries above remain unchanged.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
