# Phase 6G — R4: Existing-Source Support Matrix and Controlled Wikidata / IGDB+Wikidata Enablement

## Current startup support

The [approved old-mode exit](../../project/runtime-capability-convergence.md#october-14-old-mode-exit--approved-implementation-in-progress)
supersedes only the standalone controlled startup profiles, their configuration
parsers and exclusive verification commands described below. Their dated runs
remain historical evidence; shared source/API/CLI services, retained report
reading and all independent identity, permission, cost and custody constraints
remain. Removed command bytes are available at the
[preceding implementation](https://github.com/Josh-Gamer/gamemarketlens/tree/86f4e674bc51fa513a299dcd3ebf395735aa5d78/backend/tools/verification).
Use the current joint verification owners in the exit record for new checks.

Execution date: 2026-09-17 UTC. Release-roadmap group R4; no new G18N or R4.2
milestone is invented. This approved backend slice reuses the existing metadata
pipelines. [Seven-family support matrix](../../v1_source_support_matrix.md) is the
source-status entrance; [handoff](../../../PROJECT_HANDOFF.md) and milestone history
record actual material/status commits, CI and bounded deployment read-back.

## Authority and material ownership

Starting pushed main `418c021a6bd9d774ee69166b195e0f09c2f1a73b`, tree
`e34b5fe05f4be3dd7be589242bed6590f8837e43`, sole parent
`825226e99bb3e819c1707dca8c97f70f3017cdc1`, was freshly reconciled through native
fetch, FETCH_HEAD, local main/origin/main, direct HTTPS remote and GitHub. Assigned
worktree 3058 began clean and detached at this baseline. The absent local branch
`codex/phase-6g-r4-metadata-source-enablement` was created there; remote feature
push is excluded. Worktree-owned Python 3.13.11, editable import, isolated
packages and Setup manifest hashes were checked without installing dependencies
or modifying the marker. Restricted Git shared-metadata/network access succeeded
through the supported owner-context execution path; no proxy override or
persistent configuration change was used. Failed restricted attempts are not
accepted authority evidence.

| Owner | Material responsibility |
| --- | --- |
| `controlled_research.py`, new `metadata_configuration.py` / `controlled_selection.py` | Finite separate profiles, server-minted complete selection permit, bounded root receipts |
| `bff_application_config.py`, `render_entry.py` | Strict explicit JSON configuration and exact method/raw-path ingress |
| `bff_direct_research_runtime.py`, `bff_report_continuation_runtime.py` | Existing pipeline dispatch and persisted same-scope parent revalidation |
| `storage/postgresql/research_cost.py` | Reject an operation presented through another owner/selection permit before a database command |
| New metadata unit/integration tests and three `tools/verification/metadata_research_*` files | Configuration/HTTP/source/cost/history regression and isolated real-PG acceptance |
| Matrix, this record, root/backend README, architecture, walkthrough, positioning, handoff/history | Public capability boundaries, actual configuration and continuing responsibilities |

No new provider, route, report schema, public DTO, model, migration, database
object, catalog hash, frontend, extension, dependency, workflow or Render rule.
The selected service/parser/projector/fact-budget/identity-match/publication/history
owners remain unchanged. G18F.1/F.2 lifecycle and pairing/settlement rules remain.

## Finite configuration and execution

`GMI_BFF_RESEARCH_MODE` retains original `closed`, `search_only`, `igdb_only`
meanings. Legacy open modes still mean Hades/en/one author/old finite window and
IGDB-only paid work. New `metadata_search` / `metadata_selected` profiles do not
inherit any old real-operation authorization. Render's missing mode defaults
closed; standalone explicitly local/legacy composition stays independent.
Hosted enablement never uses `controlled_research=None`.

`GMI_BFF_RESEARCH_METADATA` is one UTF-8 JSON object, maximum 4096 bytes, lexical
depth four, maximum 128 decoded value nodes, duplicate keys rejected and string
scalars only. It is included in `BFF_CONFIGURATION_KEYS`, hence existing explicit
snapshot/environment isolation. Shared exact keys are `owner`, `start`, `end`,
`policy`, `query`, `language`. Owner is one canonical nonzero UUID; timestamps are
UTC Z, strictly increasing and at most 60 minutes apart. Language is `en`, query
uses existing normalization and the 120-scalar/480-byte bound. Future/expired
windows cannot execute. There is no wildcard, game list or provider DSL.

Search mode accepts no member/family fields and only its exact query with empty
platform/region/edition filters. Search does not reserve model cost or generate.
Selected mode adds a unique nonempty `families` array drawn only from `igdb`,
`wikidata`, `combined`. IGDB-required families need `igdb: {id, title}`; ID is a
canonical positive decimal string of at most 16 digits. Wikidata-required
families need `wikidata: {qid, title}`, Q followed by 1–16 digits without leading
zero. Each selected title uses normalization and 180 scalars/720 bytes. Members
not needed by the selected family set are forbidden. Combined requires both.
Numbers/booleans, missing members, duplicate family, unknown field and mixed old
R3 fields are rejected. Closed ignores residual fields and keeps all research
paths closed. Invalid input never falls back to a broader mode.

Selected requests still pass session, same-origin/CSRF and active-owner checks.
The admission mints an internal non-HTTP-deserializable value binding its instance,
configuration identity/window, owner, family, relevant provider IDs, language,
revision and complete serialized selection. Original stateless selection checks
remain and do not acquire signature authority. Direct execution and parent
continuation recheck that exact scope before source/model work. Ingress opens
only exact POST metadata paths and root-intent create/run; query, root_path,
encoded aliases, wrong method and all four actual Steam routes remain denied.

## Costs, source semantics and persistence

Execution profile and price snapshot are distinct. The exact unchanged
`r3_cost_policy()` version `r3-hades-igdb-luna-2026-09-15-v1` is the supported
snapshot, retaining Luna, original values, settlement/source policy, request/input
limits and 4096/6144 stage output caps. Its historical name is not permission for
new sources, games, windows or the old USD5 allowance. A different snapshot is
rejected even with the same model. The exact synthetic variant is allowed only
for the new synthetic profile path; existing real-SDK synthetic rejection remains.

Actual PG reserve, one-use dispatch, original raw usage validation, settle and
close remain independent of report capture. Window expiry closes new admission/
dispatch while already-dispatched known usage can settle and close. Unknown usage
retains conservative money/slot occupancy. Configuring limits or restarting the
closed application does not reset spent/held/unknown. No automatic refund, retry,
price refresh or persistent source-call budget is added.

Wikidata remains community metadata with exact QID/URL/time/language, bounded
linked-label projection and explicit missingness. G11C retains source-local facts,
fresh relation, conflict groups, full/two partial modes and both-failed refusal.
Strong contradiction and identity drift reject before model dispatch. No new
factual dimensions, bilingual report prose or four-source fusion are promised.
The no-description Wikidata fixture still made two actual existing pipeline
stages (output ceilings 4096 and 6144); no skipped HTTP usage was fabricated.

Three families publish through real owner-isolated PG latest-five history with
original Markdown/JSON bytes. Private descriptors, family, parent/root and
incremented generation remain consistent. Existing metadata-v1 read compatibility
and v1 regeneration denial remain. Only confirmed `saved` roots enter the new
memory receipt registry, maximum five; legacy remains one. Capacity never turns a
saved response into failure or deletes the database report. Session/owner/scope/
profile mismatch, process restart, expired window, deletion and retention cannot
reconstruct permission. Regeneration remains one-use and requires a persisted,
owned initial parent in the same current window and exact descriptor scope.

## Verification and preserved failures

Affected strict mypy passed 11 files. Final focused regression batch passed
**372 tests in 6.42s**: new metadata profiles/pipelines/raw-source partials, old R3,
Render/configuration, continuation, metadata-v1/v2 history and existing cost/source
boundaries. The corrected actual-Steam-path unit check separately passed **34**
in 0.33s. These counts overlap and are not additive unique acceptance totals.
Affected Ruff check/format passed for all 14 Python files. New authority files'
UTF-8/LF and relative link targets passed; native diff whitespace check passed.
The 23-file manifest classifies as business / frontend=none / extension=false.
README/backend usage, architecture, positioning, walkthrough and handoff/history
were aligned; sample_report remains an unchanged historical synthetic artifact.
Full backend, Linux/Win32 mypy and seven canonical CLI paths belong to material CI;
local full suites are NOT RERUN. Frontend/extension/native/200% are not changed or
newly accepted. No workflow/classifier exception was added.

The final exclusive PostgreSQL 18.6 run uses a new UUID-labelled loopback-only
container/volume and revision `r4ad0015`; it accepts no DSN argument. The canonical
offline child environment removes inherited provider inputs, and outbound guards
reject a deliberate external socket attempt before connection. Fake raw source
responses traverse actual service/parser/projector/BFF composition; fake raw model
responses traverse real PG reserve/dispatch/settle/close and report publication.

Final PG results: two distinct synthetic identities (Synthetic Quest 1942/Q42 and
Synthetic Horizon 9876/Q99), 15 confirmed reports, 30 API artifact byte/hash reads,
four saved children from two different metadata parents per game, 32 fake model
stage dispatches and one additional cross-permit reservation probe. Provenance,
coverage/limitations, both partials, conflict, wrong IDs, 429, timeout, invalid
source responses, retention/deletion, exact policy, disabled owner, wrong owner,
closed profile/restart and expiry settlement checks passed. Five capture states,
model failure/invalid usage and response limits are also covered by focused BFF
fault tests; they are not all real storage-fault injections.

Fixture writes are explicitly separate: one migration upgrade, two synthetic
owners, two sessions and hash bindings, five fixture cost configurations, one
synthetic disabled-status change/restoration and one unknown-policy
injection/restoration. The real configure function's snapshot immutability is not
weakened. Final synthetic totals are spent 1354700 usd_nano, held 532372800,
active 1 and 26 operations; the held operation is intentional invalid-usage
unknown occupancy, preserved through reconfiguration and closed restart.

Complete catalog fingerprints stayed:

- cost: `9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d`;
- disablement: `ae2a025f808546bfdf88a4c0151e9288177300688b1d89886a9849b435076bc8`.

The first verifier attempt stopped at a masked lifecycle/partial assertion; its
precise original cause was not established. Two diagnostic attempts exposed
fixture UTC advancement crossing the unchanged PG five-minute session bound;
UTC and monotonic test clocks were separated. A fourth attempt passed source and
persistence cases then correctly hit immutable cost configuration; unknown policy
was moved to explicit task-admin fault injection. Those failures are preserved,
not counted as passes. The fifth passed; final sixth repeated after correcting
negative tests to the four actual Steam paths and passed all twelve named gates.
No assertions, production timeout, rate limit or SQL protection were weakened.
Initial lint/type feedback and a rejected zero-match exact-edit typo were fixed;
the typo made no write. Runtime evidence remains outside the repository. Task
container/volume cleanup is label-checked; old six retained containers are excluded.

## Unchanged custody and exclusions

Production research/data operations and real IGDB/Wikidata/Twitch/Steam/OpenAI
requests are zero. Main business delivery may automatically deploy, which is a
real production side effect; it is not described as zero production impact.
Read-back is limited to exact deployment identity/status and closed/SDK2.54.0
startup. No product probe/login, environment/Secrets read, production DB access,
account/cost operation, migration, grant, manual deploy or restart is authorized.

B remains disabled under existing operation
`429845f5-9624-4f51-9abc-5bfdbc6160e5`; A's existing working context is untouched.
No fresh inspection is claimed. Earlier backups predate B's disablement: restore
must reconcile later disable/revoke/delete/cost/schema changes before reopening.
The production ledger was not inspected or modified in this task.

| Existing custody object | Unchanged deadline UTC | Beijing time |
| --- | --- | --- |
| R2 `br-empty-cloud-ardwji9z` | 2026-09-22T00:13:59.317150Z | September 22 08:13:59.317150 |
| Hades `report-20e565687637`; R4 `br-snowy-credit-arlislu6`; pre-migration `br-old-paper-ar7pfas0` | 2026-09-22T16:29:28.551199Z | September 23 00:29:28.551199 |
| Original JSON and (1) JSON | 2026-09-22T16:32:25.113694Z | September 23 00:32:25.113694 |
| Original Markdown and (1) Markdown | 2026-09-22T16:33:15.021781Z | September 23 00:33:15.021781 |

Actual object state was not checked. Nothing was read, copied, deleted or extended;
no TTL/reminder/cleanup job was created, and automatic deletion is not asserted.
Disablement/auth audit retention does not inherit a report seven-day deadline.
G17AG remains **OMITTED BY USER — NOT PASSED**; G17AH remains the sole 34-row and
applicable DA/6a/6b/W8 authority. FullL3, generic proof, ProjectPG, enterprise HA,
v0.9 tag/Release, target_market/platforms warnings and temporary Starlette filter
are unchanged. Original disablement twelve groups, catalog five groups/24
negatives, recovery, live A/B/Auth0, NTFS and complete historical proofs are
NOT RERUN. [Seven continuing workstreams](../../v1_source_support_matrix.md#seven-continuing-workstreams-and-exit-conditions)
retain R5–R8 and the next live contract's missing parameters.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
