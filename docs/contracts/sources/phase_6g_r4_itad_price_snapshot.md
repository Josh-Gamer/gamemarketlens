# Phase 6G — R4: ITAD Price Snapshot Independent Family Implementation and Bounded Offline/PostgreSQL Acceptance

## Private joint selected-type successor — 2026-09-30 UTC

The [approved private source correction](../../project/activated-feature-access.md#september30-multiple-game-source-binding-check)
allows an ITAD `dlc` product only when the selected canonical IGDB product is a DLC,
expansion, standalone expansion or episode. Exact AppID/ITAD ID/title checks remain;
`package` remains excluded. Legacy callers retain `game` only. Selected derivative
reports label prices as the selected Windows product, without inheriting base-game
prices. The separately requested title correction permits NFC/case, colon
separator and whitespace differences in lookup/detail titles after exact IDs
and product type pass. Words, numbers and all other symbols stay significant;
supplier titles are retained verbatim. This supersedes only the former literal
separator comparison, including shared source callers; no fuzzy lookup or
edition substitution is admitted. No source-use, retention, byte, offer or
region boundary is widened.

## Current R4.1 / R4B behavior — 2026-09-20 UTC

The author-approved [live correction record](phase_6g_r4_live_itad_price_snapshot.md)
supersedes two original implementation behaviors below. Supplier timestamp age
beyond seven days now produces a visible freshness warning instead of exclusion;
actual expiry, future timestamps and integrity checks remain. The single protected
Generate report entry dispatches an existing permitted family. Optional ITAD
absence/availability failure can save the IGDB report with a persistent limitation,
using one acquired profile and model pipeline. The strict ITAD endpoint still
returns unavailable for zero valid offers. Identity/auth/cost/capacity failures
remain hard denials. Enabled BFF inventory is27; disabled remains zero.
No schema, provider, model policy or live entitlement is added by these changes.
The time-scoped original acceptance below retains its historical rules and results.

## Recorded production-operations status — 2026-09-19 UTC

The separately approved [production constraint migration](phase_6g_r4_itad_production_migration.md)
is **COMMITTED_VERIFIED**: r4ad0015 → r4it0016, one upgrade/one commit,
independent catalog/data/actual-principal admission and a new same-material closed
startup at 2026-09-19T17:40:39.684216Z. Five active reports, their original bytes,
lineage, existing tombstones, users and finite ledger state were preserved.
The initial input and connection-stop checkpoints remain chronological evidence;
the authorized diagnostic corrected a task-only CA path issue without weakening TLS.
The sole new recovery branch and its unchanged finite custody deadline are in the
operations record. One root GET timed out; no successful HTTP observation is claimed.

Later read-back confirmed product CI35433157342 at 8368612 and docs CI35433304976
at d49f80d succeeded; docs product steps were skipped. The previously observed
09:15 closed boot was pre-migration; the new 17:40 boot supplies post-migration
re-admission evidence. These later facts do not rewrite the original 08:55 pending
checkpoint or accept ITAD live/public use. The unique next candidate is separately
bounded personal ITAD live acceptance with new explicit execution inputs.

## Implementation decision and scope — 2026-09-19 UTC

The user approved direct implementation. Personal permissions for OpenCritic,
ITAD and Gamalytic are **user-confirmed inputs**, not a supplier authorization
audit. The earlier screen did not have that information; its blanket Gamalytic
personal-use No-go is withdrawn. ITAD takes priority. OpenCritic read documentation
and Gamalytic fields/tier/estimate interpretation still need future work without
negating personal permission. Account credentials, quotas and actual charges were
not verified. Reviewer/public permission is not included.

New protected-only family `igdb_itad_price_snapshot`, operation
`research_report_igdb_itad_price_snapshot_run`, outer
`selected_igdb_itad_price_snapshot_v1`, POST
`/api/v1/research-reports/igdb-itad-price-snapshot`. The nested IGDB
`automatic_research_report_v1` / `general_game_report_v1` is unchanged.
Old seven local filesystem/CLI paths remain; the local store explicitly rejects
ITAD before creating files. Combined is still IGDB + Wikidata, without fusion.

Start: `a0f7edb2427d45dc94629bc2e4454a47091152e0`, tree
`3dfc3600822998c9c7a37e3cf0c800815cf0aead`, sole parent
`786c3ef32ee57f27bf9075801923b2a0d6aee0f2`,
`docs: record R4 source selection delivery`. Native fresh fetch/FETCH_HEAD,
main/origin/direct and GitHub agreed, clean 0/0. Assigned primary checkout uses
local branch `codex/phase-6g-r4-itad-price-snapshot`; other worktrees/tools/private
state were not used. [Handoff](../../../PROJECT_HANDOFF.md) owns Git/CI and final checks.

## Identity, owners and controls

Only the new exact IGDB adapter adds bounded `external_games.uid` and
`external_games.external_game_source.name` to the same acquired profile request.
Selected ID/revision, unique valid Steam AppID, Windows/Main Game and no
edition/version/parent conflict are mandatory. Original seven queries/canonical
source projections remain unchanged. No Steam HTML/Reviews, title fallback or
model identity arbitration.

Fresh Steam AppID → ITAD lookup found=true/UUID → info same UUID, non-null equal
AppID, type=game and title consistency → prices same UUID. Child revalidates the
fixed binding. One acquired IGDB profile then feeds the existing two model stages.
Actual request-builder spies prove ITAD unique sentinels, values/URL/time/conditions
and complete payload stay out of both inputs. Shared IGDB game name is legitimate.
ITAD adds zero model calls; the complete report still incurs IGDB model cost.

Reuse selection, `_PaidResearchExecution`, controlled profile, capacity, ledger,
publisher/history/UoW, descriptor/lineage, configured BFF and actual React
App/workflow/renderers. New service/evidence/outer export are finite owners,
not another platform. Protected enabled routes are now exactly 26; disabled BFF
zero, default local 16/16 and opt-in legacy 30/30 unchanged.

New mode `itad_price_selected`, profile `GMI_BFF_RESEARCH_ITAD_PRICE_SNAPSHOT`,
server-only SecretStr `GMI_BFF_ITAD_API_KEY`: see [backend README](../../../backend/README.md).
Closed/unconfigured/missing-key/old-schema constructs no ITAD client, denies before
external work and preserves startup/auth/old history. Exact owner/IGDB/Steam/
revision, US, shops61/35, Windows/vouchers=false/outer/model policy and UTC window
<=one hour are fixed. Existing single in-flight mechanism plus two process-local
source attempts permits synthetic root+child. This is not durable cross-boot
source quota; restarting can reset it. Future live forbids automatic cross-boot
continuation. No quota platform, worker, fee increase or inherited live budget.

## Requests and numerical semantics

Official [ITAD docs](https://docs.isthereanydeal.com/) and
[API repository](https://github.com/IsThereAnyDeal/API/tree/7be4a2c68faad323ba770bfd32e1d4dc4f9c7c3f)
read on 2026-09-19 still resolve docs2.11.0 and commit
`7be4a2c68faad323ba770bfd32e1d4dc4f9c7c3f`. Requested lookup/info/prices YAML,
deal2/price JSON and docs.yaml show no material difference. IGDB official
external-game docs support UID/source-name projection. These document technology,
not account entitlements. Fixtures are invented; no business API/Try it out/live
response/private report was used.

Only HTTPS `api.isthereanydeal.com`:
GET `/games/lookup/v1` appid; GET `/games/info/v2` id; POST `/games/prices/v3`
country=US, shops=61,35, capacity=2, deals=false, vouchers=false, one-UUID array.
Header `ITAD-API-Key` only. Default HTTPX factory has the actual request hook;
tests inject MockTransport. No redirect/retry/pagination/429 sleep/offer fetch/
refresh. IGDB and aggregate search retain separate request/time/byte limits.

Streamed decoded caps 64/256/128KiB, total448KiB; deadlines4/6/6s, total18s
including parse/projection. JSON depth16/nodes4096/containers128/strings4096
scalars and16384bytes; integer lexeme20/decimal32. Duplicate keys, nonfinite
values and excessive numbers reject. Extra documented fields are discarded;
only strict whitelist persists. Safe hook receipts contain boot/sequence/UTC,
finite `itad.lookup/info/prices`, count/bytes/duration, no key/header/URL/query/
payload/raw exception. They prove send attempts, not receipt/billing/full audit.

Money parses JSON directly to Decimal; canonical amount is exact fixed-point
decimal string, rendered unchanged. amountInt remains independent safe integer,
never /100 or a replacement. Amount0..1e9, fractional precision<=12, digits<=32.
Supplier cut remains integer0..100 without formula substitution. Price/regular
and comparable shops must share currency; no conversion/ranking/global or
historical low/sales/demand/revenue inference.

Two distinct valid shops: complete. One: partial and absent shop has no valid
observation. Zero: unavailable, never IGDB-only success. Malformed required data,
unsafe URL, duplicate/unexpected shop or currency inconsistency fails the whole
response. Structurally valid voucher condition, missing Windows, timestamp >5min
future or >7days old, or expiry<=retrieval excludes that offer with finite reason.
No additional request fills missing coverage. Empty DRM is unspecified;
expiry=null unknown. Supplier timestamp/retrieval UTC/saved_at are distinct.
Full bounded HTTPS affiliate URLs remain intact, escaped, noopener/noreferrer;
userinfo/control injection rejects, no link fetch. “依据 ITAD 目录映射” explicitly
does not independently prove shop SKU/edition equivalence. Dated supplier quotes
are not checkout guarantees or real cross-shop acceptance.

Finite errors: identity/unavailable/permission/rate-limit/timeout/upstream/invalid
response. Cost denial/capacity/publication uncertainty remain separate. All
families share five active reports. Early check precedes reserve/IGDB/ITAD/models;
final owner lock rechecks. Late conflict retains current result/export and
settles legitimate fees without refund/retry. Five capture states unchanged;
only saved gives confirmed history path. F.1/F.2 soft-check settlement and hard
session-epoch invalidation apply to annex and capacity with no cross-account cache.

## Original evidence and schema

Independent strict Source/Fact/Claim types use the same object/report IDs,
typed locators and canonical projection SHA-256; validators recompute closure
and reject duplicate/dangling/forged evidence. Model text cannot replace it.
Outer canonical Markdown/JSON include original IGDB and annex before bytes/hash/
save. Reopen/artifact interfaces/owner export return saved originals, no refresh.
Scope hash binds identity/country/shops/platform/voucher/version, not price/time.
Parent deletion/missing descriptor/invalid owner/session still reject.

Unique migration `r4it0016`, sole predecessor `r4ad0015`, changes only
`ck_automatic_reports_operation_family` and `ck_automatic_reports_public_contract`
on `gmi.automatic_reports`: retain old seven exact pairs, add new exact pair and
outer with metadata/lineage v2. Combined outer and all old null-outer rules stay.
No tables/rows/grants/RLS/functions/artifacts/retention changes; runtime no DDL.
Exact catalog fingerprints retain old profiles:
`9130ac0662990e653641c426c4f5f3ee0d54af59846608f241bc4b004b094fa3`;
new `e1be4d2bc09df1a48c8edf7b62cdf0ec23f7878fab1652424162835681a8659e`.
Exact revision/profile pairs use legal catalog visibility, not revision>= or new
grants. Owner export and disablement exact readers accept r4it0016.

Task PostgreSQL18.6 passed A old r4ad0015 closed auth/history/artifacts + early
ITAD denial; B new schema closed/missing key; C synthetic configured root/child/
save/reopen/export; D unknown/partial catalog fail-closed; E empty-new-family
rollback safe, active and user-deleted/tombstone ITAD rows block rollback without
deletion/relabel. Old bytes/hash/lineage/retention preserved; illegal CHECK
combinations reject. Old binary + new schema **NOT RUN**. No production migration/
rollback/restore. Code-first old-schema closed compatibility passed before push.

## Verification and retained failures

747 focused backend compatibility cases passed, plus112 local-history/API cases
after explicit filesystem refusal. New ITAD transport/evidence/model59 are
included. Complete mypy src/tests:440 files passed. Frontend37 focused tests
passed: strict DTOs, actual App select/action, coverage/error states, capture,
capacity/session/history/child. TypeScript check passed. Task-PG13 gates passed,
including A/B isolation, settled/unknown fees and capacity race;12 actual HTTPX
hook attempts matched MockTransport arrivals.

Actual report renderer at320/390/640 CSSpx: no horizontal overflow, exact values/
full links, visible focus, keyboard Report→Evidence. Temporary synthetic entry
and process removed; actual App workflow is covered in component tests.
Not hosted/real-Chrome200%/extension Send/native picker/Save As.

Retained failures and fixes: frozen exception traceback assignment; UTC profile
requiring Z; incorrect initial mock injection blocked by outbound guard; asyncio
lock reused across boots; wrapped expected downgrade CheckViolation; component
capacityStore/dialog-exit mistakes; old25-route/catalog/head assertions updated
to exact26/head16 with old seven cases retained; shared outer type exposed local
refusal; fixture tuple casts replaced with strict guards. Temporary renderer HMR
logged duplicate createRoot; entry removed. No assertion weakening, automatic
retry/skip/timeout increase/dependency/lock/workflow/classifier changes.
Initial material CI35431096741/job105865693790 failed collection: an old direct
fixture zipped five families plus search against the expanded seven routes.
The fix uses an explicit old-path map plus exact full-route-set assertion.
No old family case is removed. Local follow-up initially exposed two remaining
19/25-route assertions; these now assert exact20/26. The two affected modules pass
138 cases; the other146 affected import-dependent cases had already passed.
The real App unavailable-result case passes in the18-case ITAD component module.
Complete mypy src/tests again passes440 files (an incomplete tests-only mypy
invocation was excluded as an invalid check, not a product failure).
Second CI35431599825/job105867090523 passed backend7937 (2 pre-existing skips),
seven offline CLI paths and frontend typecheck. Frontend1143 passed/1 failed:
an old exact history-map test expected seven entries. The correction adds only
the eighth exact pair; all prior entries/invalid-combination tests remain.
Protected build/bundle and extension steps were skipped, not passed.
The user's later2026-09-19 instruction narrows follow-up acceptance to fixing this
stale expectation without actively repeating full CI. Prior passing evidence is
retained, focused guard/ITAD verification follows the correction, and previously
unrun build/extension checks run separately locally. This supersedes the earlier
full-CI-repeat requirement for this correction only; it does not turn failed or
skipped CI steps into passes. Normal main-push CI remains automatic/unmodified.
A focused follow-up exposed a lifecycle-test timing assumption after history
open; async act now flushes the real state/effects, asserts enabled control and
awaits the named dialog without timeout increase/retry or weaker assertions.
An initial local build used an inapplicable profile variable and is excluded
from protected evidence; the correct explicit APP_PROFILE build and actual
production bundle loader were then used. Final focused correction:36 cases
(history guard10, ITAD snapshot18, lifecycle8) and frontend typecheck passed.
Correct protected build and production loader accepted6 assets; extension
local typecheck,107 offline tests and production build passed. These are local
checks, not a passing replacement CI run or native-browser/hosted acceptance.
Production/live/real-account/real-owner-export/custody operations NOT RUN.
Unknown ITAD account cost is not USD0.

## Manifest, custody and roadmap

Production: transport/projection, evidence/export/service, config/resources/
action/continuation/observer, publication/descriptor/catalog/readers, React
DTO/workflow/renderers and explicit local refusal. Migration:one new file.
Tests:synthetic unit/component/task-PG fixtures and precise legacy enum/catalog/
head updates; historical foundation retains seven-family profile. Docs:source
decision/matrix, root/backend README, architecture/positioning/walkthrough,
this record/handoff/history. No historical migration/Environment/CI/lock edit.

Authorized direct local feature→material→ff main→main-only push→compact status
correction. Normal checksPass automatic deployment is a production side effect,
not zero impact. No manual deployment/wake/config/productionSQL/live. Exact
deployment/closed startup evidence or unverified status belongs in handoff.
No PR/remote feature/tag/Release/Sources upload.

StartUTC2026-09-19T06:12:39Z preceded deadlines. Existing objects were not
recounted/read/deleted/copied/restored/extended. Original deadlines:
2026-09-22T00:13:59.317150Z R2;16:29:28.551199Z old active/backups;
16:32:25.113694Z JSON;16:33:15.021781Z Markdown; Reviews roots/necessary receipts
2026-09-25T16:00:00Z. EndUTC must be fresh. Disposition unverified; capacity/
personal permission does not discharge custody or extend retention.

R1–R3/priorR4 metadata/Store/Reviews/capacity retained. R4 children/multi-game
quality/real owner export/scoped deletion/full closure/sustainable research/abuse/
recovery remain. R5 public signup/verification/recovery/necessary mail/abuse/support
stays pre-v1; R6 seven-workstream/human-value candidate; R7 exact release evidence/
migration/rollback/independent contract; R8 maintenance. R1–R8 remain groups.
Minimum one independently accepted new information dimension, Preferred all3;
three nondeveloper reviewers/four games, seven workstreams/A–I unchanged.
G17AH sole34-row/DA; DA/6a/6b/W8 not collectively closed.
G17AG amended-byte: **OMITTED BY USER — NOT PASSED**.
No FullL3/generic proof/enterprise HA revival. Legacy opt-in/ProjectPG unscheduled;
local development/testing and Render use, author server keys/noBYOK retained.
Existing v0.9 tag/Release untouched.

Unique next candidate after review: separately approve ITAD production constraint
migration and bounded personal live acceptance under actual conditions.
No repeated source screen/personal permission application; do not execute next
candidate here.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
