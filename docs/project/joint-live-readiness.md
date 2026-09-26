# Joint live readiness: one game, one root

Status: retained readiness reference, with the original 2026-09-25 static inventory below. The September26 run saved one Hollow Knight root with partial coverage; original generation-response evidence remains incomplete. Its dated outcome is in the execution record, and these original prerequisite tables do not schedule another run. The author subsequently approved the complete C01–C26 one-game/one-root table; [the sole execution record](joint-live-acceptance.md) owns its exact compatibility increment, budgets, UTC windows, tests and actual outcomes. Settled literals need no repeated approval. Fresh capacity, provider/use/quota evidence, the real manifest and all pre-window gates still precede execution. The tables below describe prerequisites, not an additional permission gate or inherited live authority. [Deletion of all five old A reports](report-disposition-2026-09-25.md) remains complete at refreshed0/5 and is not scheduled again.

The [joint contract](../contracts/reports/phase_6g_r4_joint_report_contract.md), [implemented joint owner](../contracts/reports/phase_6g_r4_joint_report_implementation.md), [C17](../contracts/sources/phase_6g_c17_steam_candidates.md) and [adopted runtime baseline](runtime-baseline.md) apply. Joint, V2 and error semantics are already implemented; the installed schema chain does not need to be proposed again. This is not a public mode, general admin console, new contract trilogy or migration approval.

## Existing code and admission owners

| Item | Existing evidence / repository-known value | Proposed value | Unknown / user input | Preparation state / future authorized action | Stop condition |
| --- | --- | --- | --- | --- | --- |
| Operator configuration | [joint_registry.py](../../backend/src/game_market_intel/storage/postgresql/joint_registry.py): `JointRegistryConfiguration`, `configure_joint_registry(session, configuration)` calls `gmi.configure_joint_sources(jsonb)`; caller owns transaction/commit | One exact owner/manifest, at most five provider grants | Literal owner UUID, manifest/grant IDs, immutable approved use versions | Static owner identified; future exact operator transaction and read-back need authorization | Scope mismatch, duplicate provider, invalid entitlement, uncertain commit: no retry |
| Read / revoke | `read_joint_registry(session, owner, manifest_id, scope_sha256, active)` calls `gmi.read_joint_sources`; SQL `gmi.revoke_joint_sources(owner, manifest, grant)` is the finite revocation owner | Read same registry and revoke exact grants at closure | Exact objects and authorized closure actions | Static only; not a generic quota-reset interface | Missing/expired/revoked registry or changed scope; no grant renewal by restart |
| Six bindings | [joint_contract.py](../../backend/src/game_market_intel/research_reports/joint_contract.py): canonical IGDB; exact QID/AppID/ITAD UUID/OC ID and evidence references | Hollow Knight is a candidate, one root/generation0 | Fresh chosen title/revision, QID/ITAD binding, all six adopted methods and evidence | Historical IGDB14593/Steam367520/OC4002 are candidate inputs only, not a fresh joint manifest | Conflicting game/edition/DLC/sequel identity, unproved linkage, unauthorized discovery |
| Manifest/scope | `JointIdentityManifest`: UUID, scope, verified_at, expires_at, revoked; at most24h. Scope fixes sources, bindings, use versions, locale, US/USD/Windows, shops61+35, review strata/critic policy/limits version | Existing v1 contract unchanged | Exact manifest times/hash, requested versus configured streams | Static semantics verified; future exact-ID renewal only within approved budgets | Expired/revoked/unknown binding cannot be repaired by model guessing |
| Application configuration | [bff_joint_config.py](../../backend/src/game_market_intel/api/bff_joint_config.py): `GMI_BFF_RESEARCH_JOINT` object exactly owner/start/end/policy/joint, at most65536 UTF-8 bytes. Joint contains manifest_id/scope/configured_streams and an optional, exact approved one_root authorization. [joint_configuration.py](../../backend/src/game_market_intel/research_reports/joint_configuration.py) enforces <=1h window | `joint_selected`, one owner/family/window | Literal start/end/current cost policy and credential configuration by approved owner | Static only; exact future config adoption separately authorized | Legacy profile conflict, noncanonical owner, duplicate streams, wrong model/policy/scope |
| Source permission/quota | Grants fix provider/account/window/scope/use versions, request_limit and byte_limit; permission snapshot has entitlement/plan/approval_reference, zero incremental spend and overage=false | Reuse previously confirmed personal intent; assess exact joint storage/model/display/export separately | Fresh shared account quota/plan/overage, source use scope and retention | No repeat of general personal-permission application; future exact evidence only | Source401/403, unknown paid allowance, use rights or actual charge/dispatch unknown |
| Research/model budget | Existing cost ledger remains sole model accounting; global/A represent same cost | One root, no child/retry, <=2 model stages | Literal monetary ceiling, opening/closing global and owner grants, identity-search allowance | Requires future finite approval; no inherited historical USD5 or unused allowance | Insufficient reserve, unknown raw usage/charge, changed policy; retain hold and settle lawfully |
| Capacity/custody | Earlier A5/5 superseded only for occupancy by [authorized five-report deletion](report-disposition-2026-09-25.md), refreshed0/5; [custody](custody.md) retains independent deadlines | Fresh verify at least one available slot before joint | Future observation and independent custody disposition where separately required | This task's exact report deletion complete; future capacity freshness still pending | No current free-slot evidence at execution; deadline alone creates no capacity |
| Evidence capture | Original generation response plus canonical artifact endpoints/disk bytes | One complete bounded evidence sequence below | Capture mechanism, privacy-approved evidence root and exact new deadline | Static checklist complete; future private/network capture requires authorization | Missing original enum, unsafe raw supplier retention, unmatched hash/length or unknown save |
| Security service | Required V2/application600s,3000GET/24token/eight-in-flight continuing service | Remains running while research closes | Finite extra Auth0 GET/token/login allowance for the future window | Separate from research/source/model budgets | Required security unavailable/stale/auth invalid; never disable it to finish a report |

`JointSourceGrant` fields also include starts_at/ends_at, account_reference and window_reference. Public Wikidata/Steam endpoints require `public_no_account` and account/plan `not_applicable`; that does not imply all text-use rights. Scope validation binds grant owner/hash and each source-use version. SourceUseVersion explicitly records storage/model_text/model_metrics/display/export and retention_until. Runtime maxima (100000 requests / 10GiB grant fields) are schema bounds, **not proposed live allowances**.

Scope hash excludes manifest verification/expiry timestamps because they are admission metadata; immutable requested sources remain distinct from per-run acquisition outcomes. An expired manifest needs every binding re-established before models using only already budgeted exact-ID reads. An unavailable bound stream can therefore block renewal even though a still-valid manifest permits ordinary partial continuation. Changed game/revision/sources/platform/region/shops require a new root, never a changed-scope child.

## Separate resource ceilings

These are checked-in maxima, not supplier account entitlements or a new live budget. Apply the narrower adapter/grant limit. Identity Search and manifest preparation are separate explicit operations and must receive their own finite allowance.

| Stream | HTTP maximum per Generate | Time ceiling | Response bytes |
| --- | --- | --- | --- |
| IGDB | one exact-ID games POST plus at most one each Twitch token/validate/revoke |20s |262144 games;8192 token/validate;1024 revoke |
| Wikidata | entity GET + optional one linked-label batch up to32QIDs |16s |524288 primary;262144 labels |
| Steam Store | one bound page GET, no redirect/fallback |10s |1048576 |
| Steam Reviews | four first pages: English/Chinese × positive/negative;20 received/4 retained each |40s;10s/page |524288/page |
| OpenCritic | detail + score-desc + score-asc, search0 |18s |262144/response; bounded first10 review entries/page,5 retained/page,10 total |
| ITAD | lookup + info + prices, no name search |18s |65536/262144/131072; two shops/offers |

Maximum17 HTTP =14 evidence +3 Twitch requests. At most two acquisition streams concurrently, one request/provider with a shared Steam lock; acquisition120s, foreground execution240s. Source occupations commit before dispatch; failure/unknown does not refund the occupied request or maximum bytes. Existing business-session proofs gate dispatch/publication; settlement may legally finish after invalidation without another stage or private release.

Fact partitions are IGDB12/Wikidata8/Store8/Reviews16/OpenCritic14/ITAD6, total64 without borrowing. Extraction output4096 and synthesis6144 tokens, each request body262144 bytes; existing GPT-6 Luna policy, medium/standard/default tier, strict schema and no tools/store/stream/background/truncation/retry. This is at most two model calls, never an additional critic model call. Auth0 security GET/token/login counts, source authentication/bytes/shared quotas and model spend are separately owned.

## Acceptance matrix for the future authorized run

| Observed case | Expected report/outcome | Evidence and stop boundary |
| --- | --- | --- |
| Normal requested bound streams acquired | Joint14 sections with actual source counts, critic/pricing first-class, citations and limitations | Original generation enum/status/length/hash; save/history and canonical originals; truthful coverage |
| Ordinary missing / partial (timeout, known5xx,404, validated row exclusion) | Continue with substantive remaining evidence; actual acquired/missing/excluded visible | No retry/pagination/replacement. Known429 is ordinary only while entitlement/budget remain known and unexhausted |
| Only one substantive stream | `limited` joint report; unsupported sections unavailable | Retain joint family, fixed scope and qualified facts; no invented cross-source corroboration |
| Identity only / all evidence failed | `insufficient_evidence`, outcome manifest, zero model calls/report/slot | Verify no publication and no model spend; identity/title/URL bookkeeping is not substantive evidence |
| Identity conflict/expiry, auth revoke/rotation, source401/403/use-policy/budget/capacity/schema failure | Terminal stop | No private fallback/publication or another dispatch; lawful incurred-cost settlement remains separate |
| Dispatch/charge/commit/raw-usage unknown | Terminal unknown with preserved hold/occupation | Never repeat the uncertain action or turn missing evidence into a success |
| Save or artifact integrity failure | No accepted saved-root claim | UI acknowledgement/download request is insufficient; reconcile exact ownership and bytes under approved action bounds |

These cases already have code/offline/synthetic acceptance owners. The table does not demand forced live failures, extra games or a new implementation; only observed outcomes within the future one-root approval count.

## One-root non-executing checklist

1. Confirm exact game, owner, six requested/configured streams and use versions. Hollow Knight is recommended only because bounded personal ITAD/OC evidence exists; Wikidata/Steam/Reviews and a new joint manifest still need fresh validation.
2. Resolve fresh UTC/main/material/schema, capacity, each source allowance/use/retention and the exact <=1h window. Confirm finite identity preparation, source, model, Auth0 and application-request budgets independently.
3. Approve exact registry/config/research opening and closure actions. Reuse installed schema; no automatic migration, public mode or provider purchase is proposed.
4. Before Generate, arm bounded capture of the **original generation response**: HTTP status, terminal capture enum, body byte length/hash, report/root/generation IDs, source outcomes and usage/cost receipt. Do not retain raw supplier response bodies or credentials.
5. Make the single authorized Generate. Preserve complete/partial/limited/insufficient/terminal classification. A follow-up GET cannot reconstruct an uncaptured original generation enum.
6. If saved, verify own history/reopen and canonical JSON/Markdown GET status/length/SHA-256/content equality. For download completion, resolve Windows Downloads Known Folder first, snapshot destination, correlate newly created filename/collision suffix, and read exact disk bytes/hash. This does not prove native Save As unless actually exercised.
7. Close research/global/A and exact source grants according to approved closure; verify known counters, cost settlement/unknown holds and owner capacity. Keep required password notification/revalidation security services active.
8. Record only the approved minimized evidence and its new exact deadline; preserve older custody unchanged. No new root/child, extra capture or retry follows a failure without applicable authorization.

## Minimum next confirmation set

| Needed literal / choice | Prepared proposal | Still required |
| --- | --- | --- |
| Game and root | Hollow Knight, one root/generation0, no child | Explicit selection and fresh exact manifest/bindings/use versions |
| Owner and capacity | Existing owner A | Owner literal and fresh free-slot evidence; exact named disposition only if separately chosen |
| Window | One future UTC interval, <=1h | Exact start/end and stop time |
| Budgets | No retries;17 generation HTTP ceiling;<=2 models; zero incremental source charges | Exact model USD, identity calls, per-provider shared quota/bytes, Auth0 GET/token/login and application request limits |
| Actions | Finite registry/readback/config/open/Generate/artifact capture/close | Exact authorized objects/actions and credential-input ownership |
| Evidence custody | Original generation + canonical/disk integrity receipts; no raw supplier bodies | Exact evidence scope/deadline/disposition and permitted download destination |

Preparation completeness does not mean runtime readiness. Real owner export, full closure/recovery, wider public source rights and human/Release acceptance remain in [responsibilities](responsibilities.md). A frontend redesign is not required before a separately authorized content test.
