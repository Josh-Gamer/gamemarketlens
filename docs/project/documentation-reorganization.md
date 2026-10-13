# Phase 6G — Documentation Reorganization and Joint Readiness

## Current systematic review

**PARTIAL — inventory established; section review and cleanup continue.**
Baseline: pushed b9ce26e24c4c5771232e4093d31e780cc82b7138, October 13, 2026.
The user requested a full-library inventory and staged actual cleanup after the
candidate-analysis delivery. Earlier entry shortening and three merged files
remain completed first-batch work, not whole-library acceptance.

[Current inventory](documentation-library-inventory.csv) covers every tracked
docs/** object plus repository Markdown/RST/AsciiDoc outside docs: **534 objects**,
including 455 Markdown, 30 historical text parts, three CSV indexes, nine JSON
manifests and 37 images. Baseline totals: 210,917 text lines and 20,884,601 bytes,
including supporting indexes and image bytes. Lines use splitlines on UTF-8
text; binary images contribute bytes, not lines. Runtime prompts, examples,
licenses and untracked/private material outside that document scope are excluded;
they are not silently deleted or treated as reviewed documentation.

The generated inventory fixes baseline bytes/lines per path; review/decision
columns change only after content and dependency review. Role hints are
directory-based triage, **not verified authority or validity**. not-reviewed
means no section-level decision; reviewed/retain requires a specific reason.
Inline relative Markdown inbound counts identify potential callers; they do
not cover all reference definitions, fixed proof hashes, scripts or external
deep links. Each edit still checks its actual callers and test/tool dependencies.
No low count or old date proves a document disposable.

### First systematic batch

| Owner | Actual treatment / reason |
| --- | --- |
| deployment-documentation-maintenance.md | Substantively shorten repeated initial plans, configuration tables, rename preflight, failed-sync narrative and verification diary. Keep current independent-management instructions, exact incident/recovery dates, original IDs, hashes, CI/deploy links, policy rejections and unrun risks. Headings/compatibility anchors remain. |
| documentation-review.md | Retain single normative owner; add a mixed-purpose/large-topic review trigger and placement decision before long records. No universal reading requirement or weakened safety gate. |
| This record | Separate current review status from September25 migration evidence below; repair its stale historical handoff link with an exact committed reference. Preserve reconstruction counts and unresolved acceptance. |
| docs index / handoff | Update review navigation and current priority only. Other completed feature, brand and entry work is not repeated. |
| New inventory CSV | Necessary per-file review register, not another narrative or copy of old documentation. It intentionally adds bytes; final comparison includes that overhead. The older inventory remains dated migration evidence, not a competing current census. |

No whole file is deleted in this first systematic batch. Superseded prose is
recoverable from the baseline Git version; no full copy is added to archive.
Deployment remains a large retained topic because it contains the unique
filter-loss/restoration incident, failed Blueprint sync, accepted fallback,
resource measurement, exact supersession and unresolved shutdown hazards.
This does not exempt its individual sections from later consolidation.

### First-batch checks and limits

Five baseline objects have completed section review; handoff is partially
reviewed, with its historical duty overlap still to assess. The other 528 objects
remain not-reviewed. This is a coverage denominator, not an acceptance score.

Deployment prose falls from 721 to 550 lines and 53,035 to 40,428 bytes. Its headings,
explicit anchors, full commit/hash values and resource/deployment IDs survive.
The inventory is a new 535-line register; its added size and this record's growth
must be included in the final net comparison, not hidden behind prose savings.

Changed Markdown links/anchors, UTF-8/LF, whitespace and baseline inventory
metadata are checked locally. The first count helper rejected blank binary
line fields; interpreting them as zero text lines fixes the calculation without
treating images as text. No affected test fixes these document bodies as proof
inputs. CI document classification and Render ignored paths remain aligned;
README/demo environment-loading requirements and shutdown behavior are unchanged.
Runtime, browser, database and live-provider gates are therefore not rerun.
Actual CI belongs to the delivered commit/run, not an advance claim here.

### Review queue and completion gate

Next: report-language-translations, source-acquisition-fairness,
protected-administration-policy, activated-feature-access and the milestone
ledger, ordered with their actual callers and unique evidence. Then review the
remaining rule/contract, current-guide, historical and uncertain groups.
Frozen Auth0 proof inputs and raw archive/manifest sets require their explicit
hash/custody dependencies to be checked before any change. Their current
not-reviewed state is not an approval to preserve every paragraph indefinitely.

All 534 baseline rows must receive justified dispositions; new documents join
the accounting, and planned consolidation/link work must finish before this
item becomes complete. For every delivered batch compare the same scope at
baseline and final SHA: gross additions/deletions, net files/lines/bytes,
Markdown versus supporting evidence, and root README/AGENTS/handoff/docs-index
reading volume. Report unfinished rows explicitly; inventory coverage is not
semantic-review completion. No new production, provider or private-data scope.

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
