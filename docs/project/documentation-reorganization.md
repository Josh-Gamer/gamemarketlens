# Phase 6G — Documentation Reorganization and Joint Readiness

## Current systematic review

**Scope narrowed by the user on October 13, 2026. Whole-library deep cleanup is
no longer a goal of this maintenance round.** Stop exhaustive file/section review
and size-reduction targets. This replaces the earlier completion requirement;
unreviewed material is not reported as reviewed or completed.

Retain delivered cleanup and finish the small source-history edit already in
progress. The remaining bounded check covers visitor-facing product information,
task-triggered rules, the rolling handoff and guide/code/test navigation. Then
continue [B integration](competition-product-integration.md#remaining-required-work)
and the original Goal. Historical material is read only when its migration,
permission, fee, recovery, source or audit context is relevant; applicable
constraints still bind.

The following census and treatment table are the earlier batch's record, not an
ongoing checklist. Frozen start: pushed
b9ce26e24c4c5771232e4093d31e780cc82b7138, October 13, 2026.
The [register](documentation-library-inventory.csv) retains reviewed, partial and
not-reviewed distinctions. No new inventory or copied archive is required.

### Scope and measurement

The baseline contains **534 objects**: every tracked docs/** object plus
repository Markdown/RST/AsciiDoc elsewhere. It includes 455 Markdown, 30 historical
text parts, three CSV indexes, nine JSON manifests and 37 images: **210,917 text
lines / 20,884,601 bytes**. Count UTF-8 splitlines; binary objects add bytes only.
Runtime prompts, examples/licenses and untracked/private material outside this
documentation scope are excluded, not disposed of or accepted as reviewed.

The generated register fixes baseline metadata and records section/dependency
review decisions. Its own added row uses zero baseline bytes/lines; current size
is measured separately, avoiding a self-updating record. Directory role hints
are triage, not verified authority. Relative inline-link counts omit reference
definitions, fixed proof inputs, scripts and external links; edits still inspect
actual callers. Age or low inbound count does not establish disposability.

Earlier batch measurements used this same scope for files/lines/bytes,
including additions such as the register, with Markdown and entry reading
volume separate. The narrowed round has no further whole-library measurement
or review obligation and authorizes no private-evidence inspection.

### Treatment recorded through 71820c2e

| File / group | Disposition and retained material |
| --- | --- |
| deployment-documentation-maintenance.md |721→550 lines;53,035→40,428 bytes. Duplicate plans/configuration/preflight/sync prose removed. Keeps current independent-management runbook, exact filter-loss/restoration and failed-sync incidents, hashes/IDs, resource measurements, rule supersession and unrun shutdown hazards; all anchors retained. |
| documentation-review.md / AGENTS | Existing normative owner gained large/mixed-topic and pre-append review triggers. Conditional reading and52 compatibility routes retained after review; no additional parallel module or universal historical-reading gate. |
| activated-feature-access.md |883→823 lines;61,159→57,819 bytes. Historical five-slot/delivery instructions separated from current owners. Unique SC2→SC3 failure/rollback/admission, clock-skew proof, selected-product limits, failed/partial reports, immutable-reader recovery and exact receipts retained. |
| methodology-chinese-wrap.md / research-search-clarity.md | Deleted into [interface evidence](gamemarketlens-interface-preferences.md#october1-methodology-chinese-introduction) and its [search section](gamemarketlens-interface-preferences.md#october9-search-form-clarity). Keeps layout/ranking rationale, compatibility, tests, zoom/reflow limits, five hashes and failures; ledger callers repaired. |
| signed-out-account-card.md | Deleted into the [October11 interface section](gamemarketlens-interface-preferences.md#october11-signed-out-account-card). Keeps49-case results,100% supplement,200%/nine reflow cells, PNG hash, excluded captures, unchanged auth and rollback; both ledger/admin callers repaired. |
| Interface evidence | All sections reviewed; recurring preparation failures grouped without dropping product/evidence failures. Obsolete pending CI/handoff pointer replaced by dated delivery. It now owns three additional leaf records rather than parallel files; original September28 PDF/download/trust and screenshot evidence retained. |
| stable-loading-layout.md |176→101 lines;11,103→8,299 bytes. Repeated test/browser/delivery narration consolidated. Retained separately for same-session protection, clear-on-access-loss, no-replay semantics, owner-specific regression failures, synthetic/media/keyboard/real200% evidence and external artifact custody. |
| reader-evidence-notes.md | Retained separately for Web/PDF projection, exact notes, edition-attribution failure and three hashes. Obsolete pending translation/CI statements now point to later owners. No new PDF/download/200% acceptance; small net growth buys explicit provenance/current-vs-history distinction. |
| Handoff / docs index / this record | Current priority/navigation replaced; September25 evidence below is separate. Handoff retained-duty overlap and ledger duplication remain partial; the administration body remains unreviewed despite its repaired link. |
| Report language translations |2265→2142 lines;153,185→142,935 bytes. All sections reviewed; October2 design/local checkpoints condensed and explicitly historical. Current workflow/version/trigger owners linked. Production adoptions, paid failures, exact PDF/native receipts and narrow source-identity amendments retained;40 anchors and every hash/ID preserved. |
| Source acquisition fairness |1497→1393 lines;98,902→92,682 bytes. Early local design/search/preparation/rotation sections condensed; obsolete awaiting-login status replaced by its existing follow-up. Production receipt checked and retained exactly. Later durable/runtime/performance/browser chapters remain unreviewed for consolidation; this file is partial, not complete. |
| New inventory | Required per-file register, with its full added size counted. The older September25 manifest remains relocation/reconstruction evidence, not today's census. |

Frozen register at71820c2e: **13 reviewed baseline objects,3 partially reviewed,
518 not reviewed**, plus the reviewed new register. The three deleted files had no
detected code/test/fixed-proof callers; their six image hashes remain at the
merged owner. Original prose is recoverable at linked exact Git versions,
without copying full archives. Review does not exempt retained large topics
from later consolidation when their role or evidence changes.

Latest delivered language batchbea5c279 passed
[CI38405275385](https://github.com/Josh-Gamer/gamemarketlens/actions/runs/38405275385)
with actual docs exclusion. Earlier batch receipts remain in this record's
[preceding version](https://github.com/Josh-Gamer/gamemarketlens/blob/bea5c27900acebbb8073caf3d75808812b18ab8c/docs/project/documentation-reorganization.md),
without accumulating a second delivery ledger here. Local checks cover changed links and
anchors, UTF-8/LF/whitespace, fixed census metadata, preserved identifiers and
CI/Render filter parity. The count helper initially rejected blank binary-line
fields, corrected to zero text lines. Earlier literal-insertion postconditions
were corrected after full readback/diff. This review changes no frozen proof,
runtime contract or production configuration. Later CI needs its own actual
commit result; old browser/runtime/database/provider results are not rerun or
renewed by prose changes.

### Bounded entry check after the scope change

| Entry | Finding and treatment |
| --- | --- |
| README / GitHub name, About, Website | Introduction, online experience and local-development quick start retained. At the user's follow-up request, duplicate CLI detail was replaced by the supplied navigation sentence to the existing development guide, which already links offline verification and retained-data maintenance. GitHub readback confirmed Josh-Gamer/gamemarketlens, the approved About text and https://gamemarketlens.com/; metadata and private visibility were unchanged. |
| AGENTS | Common boundaries plus task/risk-triggered modules; history is reference-only when relevant. Compatibility anchors are navigation, not a reading list. Reused without new rules. |
| Handoff | Replaced the obsolete full-library priority with B's next work; historical execution/custody detail stays at linked owners and the exact prior snapshot. Open duties are not waived. |
| Docs index / feature map | Existing reader-task index and feature→frontend→API→backend→test→dependency map suffice. Only the index's active-census label and B's stale maintenance priority needed correction. |

The already-started source waiting/queue history was condensed with failures and
bounds intact; later migration, cost and performance receipts were not rewritten.
The register remains a frozen partial-review record, not a continuing work queue.
No further exhaustive review, new inventory, size quota or long cleanup report is
scheduled. Local checks and actual material CI validate this bounded delivery;
runtime/browser/provider tests are not renewed by documentation edits.
No new production or paid-call scope is granted. Continue the original Goal
after this delivery; whole-library deep review was **not completed**.

## Historical September 25 reorganization

The following sections record that dated migration and its then-current
findings. They are not today's configuration, authorization or review status.
The original snapshot is retained through Git provenance; later rule amendments
and the runtime baseline own current behavior. Historical failures and unknowns
below remain unchanged.

## Authority, scope and side effects

Fresh start2026-09-25T15:22:45Z: assigned clean detached worktree, clean main checkout, native fetch/FETCH_HEAD/main/origin/main/direct remote and GitHub agreed on `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`, tree `45cac822af0d3cfc02fef0a0759a6197062ed523`, sole parent `80d427ea55b94d8db691501830c8b1b16c788bff`; ahead/behind0/0. A conflict-free local `codex/phase-6g-docs-reorganization` was created. No historical approval was inherited.

Repository material is limited to four root Markdown entries, docs/**, and backend/frontend/webextension README files. No production code, test assertions, dependencies, migrations, schema, model/price/prompt, CI classifier, deployment filter, runtime assets or frozen proof inputs changed. Workspace README files are business CI/deployment inputs: existing CI must select complete backend/frontend/extension checks. Normal configured automatic deployment may be triggered; actual cloud adoption is unknown, with no manual deploy/restart/configuration/Blueprint action.

Direct fast-forward/main-only is the selected delivery path; no PR, remote feature, tag, Release, metadata/visibility/domain/license change or history rewrite. The later preserved delivery trail is available in the [frozen pre-maintenance handoff](https://github.com/Josh-Gamer/gamemarketlens/blob/d3cc257bff10f7d4f8006391519650565f45e564/PROJECT_HANDOFF.md); it is not a current status pointer. Delivery was authorized, but no executable tag or Release contract was part of this slice.

[Five A report deletions](report-disposition-2026-09-25.md) were explicitly added by the author after the document prompt: ordinary product UI removed all five; refreshed occupancy0/5. This is the only production operation beyond necessary user sign-in/session/application traffic. It grants no joint/source/model run, SQL, provider-console, backup/receipt/mail/account deletion or retention extension. B and independent custody were untouched.

## Complete disposition and directory ownership

The [CSV manifest](documentation-inventory.csv) covers331 baseline tracked documents/assets/fixtures, drawn from1320 tracked paths, with zero undisposed paths: **236 MOVE,9 SPLIT,83 KEEP_PINNED,3 KEEP**. No unique document was deleted as allegedly redundant. Each row includes original blob/bytes/lines/hash, role/scope, retained duties, inbound references/anchors, real non-document dependencies, new paths, reason, verification and uncertainty. Inventory is coverage evidence, not a claim of fresh word-for-word semantic reacceptance of every historical paragraph.

Before:236 subject records mixed at docs root; multi-megabyte handoff/history; public/workspace/current summaries mixed with phase logs. After: product/guides/architecture contain current descriptions; contracts groups product/identity/reports/data/sources/operations; project owns facts/register/readiness/custody; history has bounded indexes; archive preserves original bytes.20 contributor rule modules and8 phase-context modules retain complete source segments.

Pinned exceptions include seven frozen Auth0 proof-contract files, two infrastructure README proof dependencies, sole G17AH and linked G15/G16 authorities, test-referenced samples/harness/cost/export docs, all runtime prompts/fixtures and historical/versioned images. Stable root and four public compatibility paths remain. One additional G17U compatibility page resolves two frozen G17AB/G17AD inbound links without changing proof bytes; other moved paths have no redundant stub. Unknown published external old deep links cannot be guaranteed. No directory is treated as a private access-control boundary.

## Lossless originals and smaller entries

| Original entry | Before bytes / lines | Preservation |
| --- | --- | --- |
| PROJECT_HANDOFF |1,875,937 /29,341 |15 raw volumes |
| milestone_history |1,115,901 /12,484 |9 raw volumes |
| AGENTS |120,862 /2,120 |20 complete normative modules; source-line/digest map |
| PROJECT_PHASE_CONTEXT |132,569 /1,881 |8 complete contextual modules; source-line/digest map |
| README |78,997 /1,273 |1 raw volume plus current guide |
| architecture |250,072 /3,845 |2 raw volumes plus subsystem guides |
| walkthrough |78,091 /1,211 |1 raw volume plus current workflow |

Positioning and source matrix originals are also preserved. All seven archived source blobs have manifests with sequential line/byte ranges and per-part SHA-256; no headers enter raw bytes. Parts are at most128KiB, split on safe non-fenced blank boundaries; concatenation must equal the original Git blob exactly. [Section map](../history/records/section-map.csv) and11 bounded indexes cover630 original handoff/history H2/H3 headings, original line/volume offsets and existing subject records.

[Rule migration](rule-migration.csv) covers AGENTS/context without gaps or overlap. All original clauses, conditions and exceptions remain in mandatory modules; only relative navigation changes. This preserves full rules rather than relying on the short summary. The root AGENTS domain table makes applicable modules MUST READ.

Some current entry pages are shorter than suggested lower line targets because extra prose would duplicate their linked owner. The existing backend README remains large to retain detailed executable configuration contracts in place; its historical foundation block is explicitly dated and current deployment facts link their sole owner. No new ordinary current topic exceeds64KiB. Detailed inherited contracts may exceed that budget; whole-file further semantic splitting is deferred where it risks fixed tables/approval context.

## Current-fact correction map

Original positions refer to the baseline files preserved in archive or Git; original acceptance text and hash/SQL/code blocks were not globally rewritten.

| Class / original current-facing position | Newer evidence owner | New maintained meaning / location |
| --- | --- | --- |
|1 README/architecture/handoff schema/error snapshot | [R5 account errors](../contracts/identity/phase_6g_r5_account_error_semantics.md) | [Runtime](runtime-baseline.md): r5ae0025, fixed401/503, success303, sensitive409 preserves ordinary session, SQLSTATE GM401, three functions/no direct downgrade |
|2 backend README research/password headings, extension V2 label, old architecture V1 | [Independent revalidation](../contracts/reports/phase_6g_r5_independent_revalidation.md), [capacity](../contracts/operations/phase_6g_r5_public_test_capacity.md) | Runtime V2 idle30m/absolute4h; sensitive5m; required600s/application3000GET/24token/day,8 in flight/separate1s permits; workspace defaults versus adopted policy distinguished |
|3 handoff/architecture safety conclusions | Independent revalidation/capacity | [Runtime](runtime-baseline.md), [responsibilities](responsibilities.md): synthetic loss acceptance versus production causal NOT RUN; no15m guarantee; new-user/trial/actual expires_in open |
|4 README/backend Render Free/G18K deferred snapshots | [Performance adoption](../contracts/operations/phase_6g_r5_1_render_performance.md), [C17](../contracts/sources/phase_6g_c17_steam_candidates.md) | Runtime adopted USD7 single instance/worker/Common cache/readiness/safe Blueprint; Free/deferred scope historical; literal ingress modes retained |
|5 source matrix/README/architecture/positioning pending joint | [Joint implementation](../contracts/reports/phase_6g_r4_joint_report_implementation.md) | [Sources](../product/source-support.md), [joint readiness](joint-live-readiness.md): joint14/six streams/five provider groups/durable grants implemented and schema installed, real joint/fresh grant/public-use unaccepted |
|6 old source matrix/positioning OC roadmap | [OpenCritic](../contracts/sources/phase_6g_r4_opencritic_critic_evidence.md) | Sources: code/schema/ULTRA/personal Hollow Knight root accepted/PARTIAL; public/commercial/long-term rights separate |
|7 README/demo/architecture capacity and route numbers | [Five-slot capacity](../contracts/data/phase_6g_r4_report_capacity_guard.md), G17AK | [Workflow](../guides/report-workflow.md): shared roots/children/all applicable families, no eviction; local16/16, legacy30/30 and seven CLI are separate |
|8 source matrix/README family/chapter descriptions | Joint and original family contracts | Sources: ten families are not ten suppliers; old combined IGDB+Wikidata and old12/annex differ from joint14; immutable originals unchanged |
|9 handoff A5/5/B state | Original custody; later explicit user-requested [disposition](report-disposition-2026-09-25.md) | [Custody](custody.md): preserve prior5/5, later UI0/5 exact scope; B disabled/preserve-data untouched; independent deadlines remain |
|10 README/backend future-model language | [GPT-6 ledger migration](../contracts/operations/phase_6g_gpt6_luna_migration.md) | Runtime and architecture: migration completed; old prices/usage immutable; global/A same spend not added |
|11 source matrix/process-local versus joint limits | Old single-source profiles/joint registry code | Sources/readiness: no persistence backfill to every older path; durable joint permission is distinct |
|12 OC capture/download history in handoff | OpenCritic and performance records | Sources: original generation enum uncaptured; later GET/diskhash/task-copy cleanup is download evidence only, not original enum/native Save As |
|13 extension/demo/README C17 wording | C17 implementation and canonical-domain acceptance | Workflow/source/extension: formal/test/old-Render accepted packages distinct; Advanced local first entry; localhost receipt + unrelated PG save cannot prove real Steam chain |
|14 short/current closure language and duplicated registers | [G17AH](../phase_6g_g17ah_v1_release_critical_scope_and_restricted_auth0_provisioning_profile.md), original full A–I and later deltas | [Responsibilities](responsibilities.md): real export/full closure/current recovery/continuing abuse+research/public rights/browser/native/three nondevelopers/four games/exact Release open; R1–R8/seven workstreams intact |

The source-support and runtime pages own facts; architecture/workflow/README point to them. Full A–I original paragraphs are preserved with a current-delta overlay. G17AH is sole34-row/DA, DA/6a/6b/W8 are not wholly closed, G17AG is **OMITTED BY USER — NOT PASSED**, generic proof scheduled=0 and no sixth native proof. Fixed v0.9 objects/Release remain untouched.

## Joint preparation and pending design

[Joint readiness](joint-live-readiness.md) names actual configure/read/revoke owners, config/manifest/use fields, six binding scopes,24h expiry/revalidation, per-stream HTTP/byte/time limits,17 maximum generation HTTP,120s acquisition/240s foreground, two model stages, separate model/source/account/Auth0 budgets, outcome/terminal matrix and original-response/canonical/disk capture checklist. It is static code-backed preparation, not runtime readiness. Fresh game/bindings/use/quota, exact owner/window/budgets/actions and evidence custody remain open. A0/5 was observed, but future capacity is not guaranteed. Hollow Knight is only a proposed one-root candidate.

[Frontend brief](frontend-brand-brief.md) records games-oriented visuals, motion/glass and accessibility/performance constraints. No canonical rename, UI/library/asset or security/transport rewrite was implemented. README presents accurate product/navigation and local/hosted/legacy boundaries; historical screenshots and synthetic/versioned samples are classified and retain their bytes.

## Verification and limitations

Local verification completed:

- 331/331 manifest coverage, zero undisposed paths. All seven raw archives reconstruct exact native Git blobs;24 handoff/history volumes plus six supplementary volumes preserve original bytes without overlap/gaps.
- 236 moved records preserve every prose/code/hash payload, allowing only relocated Markdown destinations. All28 AGENTS/context source segments match their original digests/payloads with contiguous full coverage.
- Nine frozen proof dependencies and all out-of-scope tracked source/test/config/runtime-asset bytes are identical to baseline. New Markdown paths meet ASCII120/100 limits; no casefold collision, BOM or CR in changed text; native `git diff --check` passes.
- All347 tracked/new Markdown files were checked:2,780 local links/images/fragments/reference definitions, zero unresolved. The first check found two frozen G17AB/G17AD references to moved G17U; one justified compatibility page repaired them.874 external references were not network-revalidated. Raw archive links remain baseline-relative and separate.
- README→workflow/sources, developer→local/workspaces, maintainer→contracts, AI→handoff/register and history→bounded indexes are explicit reader paths. Commands statically match actual pyproject Python3.12/3.13, local app/factory/explicit env behavior, Vite origin/port, package scripts and offline CLI `--output-root` parser. No server/database/provider was started for command verification.
- Existing `test_game_identity_static_boundaries.py` and `test_ci_contract.py` passed together with exit0 using the exact worktree interpreter and a freshly probed external pytest temp root. No test edits, retry, weakened assertion or duplicate local full suite. Full backend/frontend/extension and seven CLI acceptance belong to actual material CI because all three workspace README files are business paths.

| Short entry | Verified bytes / lines before Git delivery |
| --- | --- |
| README |7,825 /107 |
| AGENTS |19,326 /231 |
| Current handoff |11,162 /111 before compact final status |
| Phase context |13,262 /178 |
| History ledger |5,187 /40 before compact final status |

Fresh final Git authority, actual material/status CI and delivery-time custody classification are recorded only after observation in the handoff. The static checks do not certify fresh provider rights or production configuration.

No new browser200%/native picker/PG/live joint/provider/model/export/recovery/public-use acceptance was run. The report-deletion UI observation is separately bounded. External links were not batch-fetched, except required GitHub authority/CI; fixed URL strings are preserved, not claimed newly reachable. Task-owned external scripts/logs are retained for review, with no product-private artifact copy or secret content. One edit-helper postcondition rejected a deliberate heading-prefix insertion although readback matched intended bytes; the heading was corrected with an explicit compatibility anchor. Staging exposed blank-at-EOF whitespace in newly generated raw volumes and rule wrappers: separators were shifted to the next raw part without changing reconstructed bytes, and explicit end comments delimit retained rule payloads. Manifests and630 section offsets were regenerated and reverified; the ordinary staged diff check then passed. An external helper typo failed before any repository mutation and was corrected. No test assertion was weakened.
