# Phase 6G — R4: Controlled Bilingual Steam Reviews Direct/Browser Enablement and Bounded Offline/PostgreSQL Acceptance

## Current startup support

The [approved old-mode exit](../../project/runtime-capability-convergence.md#october-14-old-mode-exit--approved-implementation-in-progress)
supersedes only the standalone controlled startup profiles, their configuration
parsers and exclusive verification commands described below. Their dated runs
remain historical evidence; shared source/API/CLI services, retained report
reading and all independent identity, permission, cost and custody constraints
remain. Removed command bytes are available at the
[preceding implementation](https://github.com/Josh-Gamer/gamemarketlens/tree/86f4e674bc51fa513a299dcd3ebf395735aa5d78/backend/tools/verification).
Use the current joint verification owners in the exit record for new checks.

## Scope and authority

Starting pushed main: `279fed8397aebd92d6b0b363d6cab0cc8a970d61`, tree
`a8c5c76658ada4fdeb9cea92be85ee7c6ec76bb6`, sole parent
`b0b2db7c706572507c3c0ef4c9cfb8531cbf91ae`. Native fresh fetch, direct remote
and GitHub agreed; assigned worktree and main checkout were clean, ahead/behind
0/0. This is the approved R4 implementation, not G18N or R4.2.
[Handoff](../../../PROJECT_HANDOFF.md) records material, CI and deployment identity.

The separate `steam_feedback_selected` mode and
`GMI_BFF_RESEARCH_STEAM_FEEDBACK` object bind one owner, exact IGDB/Steam
identities and titles, English query, existing Luna policy and a positive
UTC-Z window of at most 60 minutes. The server-owned execution binds the validated
request's `research_object_revision` and serialized selection; `check_selection`
requires both to match. Direct request and browser composite require a positive
revision, not a fixed revision of 1. Only `["feedback"]` or
`["feedback","feedback_browser"]` is allowed. Strict JSON/scalar/string-ID,
size/depth/node/unknown-key validation is shared with the Store profile.
Metadata, Store and old R3 fields cannot mix. Closed takes precedence over
residual malformed configuration and cannot dispatch sources/models.

Existing protected POST routes remain:
- `/api/v1/research-reports/igdb-steam-store-player-feedback`;
- that route plus `/user-page`;
- owned `/api/v1/reports/{report_id}/regeneration-intents`;
- `/api/v1/research-reports/regeneration-intents/run`;
- `/api/v1/research-reports/regeneration-intents/igdb-steam-store-player-feedback/user-page`.

Exact method/raw-path/query/host denial remains at Render ingress. Original
auth/session, CSRF and validation run before execution admission. Initial browser
begin requires actual classified same-AppID direct age gate and configured
`player_feedback`; other source failures grant nothing. Runtime-owned coordinator,
one claimed submission and scope-bound permit survive crossing pairing TTL during
reservation. Fresh browser children retain their original family and use a fresh
capture. Lost receipts, restart, deletion, profile/owner/family drift and capacity
do not reconstruct permission.

## Owners and unchanged contracts

Production changes are limited to:
- `research_reports/{steam_configuration,controlled_research,controlled_selection}.py`;
- `api/{bff_application_config,bff_application_resources,render_entry}.py`;
- `api/bff_direct_research_{http,runtime}.py`;
- `api/bff_report_continuation_{http,runtime}.py`;
- `api/bff_research_observation.py` and `sources/steam_user_reviews.py`.

These reuse G10B direct/browser services, existing Store parser and bridge,
published results/descriptors, publication/history and PG cost/UoW owners.
No public DTO/report schema, operation, capability, descriptor, lineage, source,
model, price, migration/catalog, dependency, workflow, classifier or Environment
change. Frontend and extension production/test files remain unchanged.

The material manifest is 12 production files above, four new tests
(`test_steam_feedback_controlled.py`, `test_steam_reviews_observation.py`,
`test_steam_feedback_controlled_api.py`, `test_steam_feedback_capture.py`),
three existing verifier files (`steam_store_research_postgresql.py`,
`steam_store_fixtures.py`, `steam_store_boundaries.py`), and seven documents:
this record, source matrix, root/backend README, architecture, handoff and history.
AGENTS, positioning, sample report and walkthrough were reviewed and retained;
their bounded local/historical/live distinctions still apply. Post-push status
changes are limited to handoff/history.

G10B retains four recent English/Simplified-Chinese positive/negative strata,
four projected items each, sixteen total, pair atomicity, item-local omissions,
deduplication, unsafe filtering, English aggregate paraphrases and Source → Fact →
Claim provenance. No representative sentiment, nationality, market, raw-review
or author-identity claim/retention is added. The normal successful pipeline has
at most one model extraction call and one model synthesis call; synthesis returns
a fact-selection plan, whereas the user's game selection is not a model stage.
Failure, cancellation, unknown outcomes and actual billing remain separate runtime
evidence. Five capture states retain their original meanings;
only `saved` confirms publication. No retry repairs publication or unknown cost.

## HTTP observation and verification

The default Reviews factory injects its owned `BffResearchObservation` into the
real HTTPX request hook. Explicit injected factories and closure ownership remain.
The hook derives only a validated finite category:
`steam.reviews.{english|schinese}.{positive|negative}`. It records no URL,
AppID, title, query, cursor, response, review, author, Cookie or credential.
Observer failure aborts safely without exposing the observer exception.

Request attempts are hook events, not source-service calls, accepted reviews,
successful responses, model calls or fees. Actual HTTPX MockTransport arrivals
independently corroborate the hook order/count. Dedicated default-composition
cases cover complete/empty (4), partial (3), unavailable/timeout/invalid (2),
cancellation (1), observer failure (0 arrivals, 1 attempted hook), closed admission
(0), local validation and explicit factory ownership.

Local verification used the assigned editable Python 3.13.11 and existing
workspace Node dependencies; pip check/npm dependency health passed, no installs.
- Initial focused configuration: 213 passed; observation: 9; BFF integration: 5.
- Final affected backend batch: 663 passed in 13.78s; trust/synthesis/ingress
  batch: 301 passed in 2.63s. Earlier counts overlap and are not an added unique total.
- Reviews capture/closed-cancel supplement: 12 passed in 1.42s; non-saved
  outcomes never mint a root receipt and publication is not retried.
- Strict mypy: 16 changed production/test files passed after five test-only
  import/annotation errors were fixed. A test-only invocation omitted src/unit
  module inputs and reported 143 cascading import/type errors; the corrected
  16-file invocation passed without configuration changes. Ruff check/format
  passed changed owners (src plus the first six test/tool files: 220 files;
  the final capture test also passed separately).
- Actual React report, regeneration, settlement, foreground and workflow suites:
  5 files / 152 tests passed in 38.31s.
- Existing extension orchestrator, marker, bridge and hosted-target suites:
  4 files / 38 tests passed in 1.89s.
- Each Vitest invocation had zero matching current-worktree processes beforehand.
  No assertion, worker, retry or timeout was weakened.

The existing Store task verifier gained `--feedback`; shared fixture/boundary
helpers were extended. Task-owned loopback PostgreSQL 18.6 (`180006`) used the
unchanged `r4ad0015`, all three app admissions and exact cost/disablement catalogs.
Two synthetic games and two owners exercised real composition/ASGI, direct and
browser roots/children, RLS history isolation, immutable original bytes/hashes,
fees, lineage, invalid capsules, wrong owner/profile/family, duplicate/expiry,
claim across TTL, disabled owner, receipt capacity, latest-five eviction/deletion,
closure, settlement after expiry and retained unknown. Active outbound guard was
deliberately challenged and rejected the call.

First PG attempt failed session bootstrap: the fixed 2030 clock violated the
existing SQL five-minute future-time bound. The fixture changed to injected
2020 time; production SQL and assertions stayed intact. On a fresh empty task
volume the full second attempt passed 15 checkpoints. It saved 12 report responses,
read 24 original artifacts and completed 4 regenerations. Default Store hooks
matched 20/20 and 4/4 arrivals; Reviews matched 36/36 and 20/20. Browser legs made
no Store GET. The synthetic model emitted lawful base facts with empty optional
review-fact slots; richer aggregate/trust behavior is proved by the separate
G10B regressions, not attributed to these PG model doubles.

PG totals: 31 reserved operations (including one cross-permit probe), 26 fake
model dispatches, 25 settled stages and 31 closed operations, with only 30 slots
released. Independent task-PG SQL read-back matched global and summed-owner
spent/held/active: 1,092,500 / 532,372,800 / 1. The unknown operation remains
closed without releasing its slot. These are synthetic fixture units, not real charges.
Latest-five persistence and the five confirmed-root receipt capacity were checked
separately. Fixture initialization: one migration, two owners, two sessions/two
digest bindings and four cost-configuration calls; not production operations.
The labelled container/volume was rebuilt after the first failure, then both were
removed after exact label/mount verification; zero task-labelled remnants remain.
Synthetic failure/success artifacts and test caches remain outside the repository.

Required complete backend, dual-platform typing and seven-path CLI belong to
material CI under unchanged G18L.3. Full local suites were NOT RERUN. Local live
source/model, real Send, native picker/Save As/download, production data, new
provider method studies and public v1.0 acceptance were NOT RUN. No old failure
or unrun gate is relabelled passed. Initial sandbox Git/Docker access and a wrong
distribution-name preflight were excluded environment/probe failures; widened
native execution and the correct package preflight succeeded without proxy,
Git/Windows settings, Environment or dependency changes. Literal-edit precondition
failures and intermediate lint findings were corrected before acceptance.

## Custody, roadmap and delivery limits

This slice did not read, copy, delete or extend any real report/download/backup.
The five retained roots are `report-20e565687637`, `report-194c5761fc2c`,
`report-5535f7c1f7df`, `report-b168612ef89f`, `report-5dee1e54b2fb`; latest-five
is full. R2 branch `br-empty-cloud-ardwji9z` is due
2026-09-22T00:13:59.317150Z. All five roots and
`br-snowy-credit-arlislu6`/`br-old-paper-ar7pfas0` are due
2026-09-22T16:29:28.551199Z; original/(1) JSON at
2026-09-22T16:32:25.113694Z; original/(1) Markdown at
2026-09-22T16:33:15.021781Z. Disposition remains unverified. No TTL/reminder or
automatic deletion exists; audit/older evidence with no deadline is not reassigned.
Older backups predate B disablement and later reports/costs: restore must reconcile
identity/revocation/deletion/schema/ledger after the restore point.

Archived, not newly queried: Render closed; global false/A eligible false;
A active/B disabled; r4ad0015; global and A each spent 10,006,630 and limit
3,005,460,680 usd_nano; held/active/unknown zero. The two scopes must not be added.

The [single source matrix](../../v1_source_support_matrix.md) retains seven families
and the independent OpenCritic → IsThereAnyDeal → Gamalytic planning branch.
G15/G17AH full-v1.0 Minimum remains one accepted new dimension, all three Preferred;
G18I does not make them universal demo prerequisites. No silent cancellation.
R1/R2 accepted foundations and R3 evidence stay accepted. R4 live Reviews/Send,
children/quality, custody/export/deletion/closure and sustainable research remain;
R5 signup/verification/recovery/mail/abuse/support is not permanently post-v1.
R6 joins seven workstreams into a candidate; R7 requires exact scope/version/
main/tree/build/deployment/evidence/migration/rollback/limitations and independent
release approval; R8 covers bounded operating support. These are not a slice count.
At least three nondeveloper reviewers/four games remain a later target; AI or
developer self-tests do not count. A–I stays open. G17AH remains sole 34-row/DA
authority; DA/6a/6b/W8 are not closed wholesale. G17AG amended-byte final full
regression remains **OMITTED BY USER — NOT PASSED**. Legacy stays local/opt-in;
ProjectPG is unscheduled. No universal FullL3, generic proof, enterprise HA or full
lifecycle automation prerequisite is restored; adopted minimum duties remain.

Direct fast-forward main-only delivery uses one material commit and a compact
handoff/history status correction. No PR, remote feature, tag or Release. Existing
checksPass auto-deploy may run; only deployment identity/status and safe closed
startup are read back, with any missing evidence explicit. No manual restart/wake
or production repair is authorized. The sole next candidate is separately approved
real bilingual Reviews and Reviews Send, only after capacity/custody, source access,
new owner/window/budget and exact operations are resolved.

## 2026-09-18 UTC deployment evidence and bounded documentation correction

This later R4 verification/documentation slice started from pushed
`49bb74f954e91d4b15447d410985209fd16f381b`, tree
`2f49d73036c087d59f28d4e8a0008c03176f5d5c`, sole parent the R4 material
`0f7019c5e1bd8b6f65a73635dd03c68c53c599b1`. Native fresh fetch/FETCH_HEAD,
local main/origin/main, direct remote and GitHub SHA/tree/parent/title agreed;
assigned and main worktrees were clean with no active Git operation, 0/0.
Only this document, handoff and milestone history are in the material manifest.

A fresh connected-Chrome read of existing Render service
`srv-daj0dkm7bikc73aac6g0` / `https://gmi-portfolio.onrender.com` identified
[deployment dep-damhs5h7lnhs73cc2jg0](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-damhs5h7lnhs73cc2jg0):
exact source `0f7019c5e1bd8b6f65a73635dd03c68c53c599b1`, Auto-Deploy,
Deploy succeeded / Live, displayed deployed time 2026-09-18T11:18:46Z,
duration 2m05s. The visible 30-deployment list contained no queued, in-progress
or failed entry; this is a bounded observation, not all historical deployment audit.
In that deployment's 11:17:46Z–11:21:51Z window, instance `f6l9g` recorded
startup receipt `r3-research-v1`, boot `0574bfe1cde348e896e5be9193137b34`,
sequence 1, UTC `2026-09-18T11:20:41.303055Z`, `mode=closed`,
`policy=null`, `ends_at=null`, SDK `2.54.0`; the same instance then logged
`Application startup complete`, and service-live at 11:20:51Z.
This verifies that exact deployment and its closed startup, not ongoing mode,
database fee gates, all HTTP/user flows or real Reviews quality. The earlier
NOT VERIFIED observation remains historical. No deploy/restart/wake, product
homepage request, private configuration/log export or production data read occurred.
The task-created deployment tab was closed; unrelated tabs were preserved.

Revision wording above follows `controlled_selection`,
`ControlledResearchExecution` and `check_selection`; original request/composite
types require positive revisions. Stage wording follows the G10B shared
`research_reports.py` core and `CostBoundOpenAIClient`: extraction and synthesis.
No runtime acceptance was added. Prior CI runs 35338462757 / job 105578688403
and 35339467408 / job 105581823307 were re-read; product/component/PG/native
suites were NOT RERUN. Synthetic unknown/held/active, the injected 2020 clock,
limited model doubles, first failures and separate trust regressions remain.

Source review of PostgreSQL report history confirms five active reports per
owner across roots and children, ordered by `saved_at DESC, report_id ASC`.
A new publication inserts both originals and retires the sixth in the same
transaction; retirement deletes JSON/Markdown bytes, clears report projections
and retains the lifecycle/lineage tombstone. It does not delete downloads,
backups, descendants or cost records. The five real IDs and deadlines above are
archived, not a fresh production count or a verified eviction order.
At task start 2026-09-18T12:16:42Z every listed deadline was still future.
All proposed disposition/capacity changes are NOT AUTHORIZED / NOT EXECUTED.

The final task response owns the single proposed two-game live execution sheet.
Its source-derived bounds include two aggregate searches, five IGDB business
requests plus five each token/validate/revoke attempts, up to four Wikidata
identity requests, two server Store GETs, eight Reviews GETs and four model calls.
These bound the proposed normal Hades direct + Witcher direct-age-gate/browser
path, not retries, browser page resources or missing historical counts.
Each Reviews stratum is one recent first-page request; partial/cancelled paths
may use fewer. The browser replaces only Store acquisition.

[Official Luna model details](https://developers.openai.com/api/docs/models/gpt-5.6-luna)
and [Standard pricing](https://developers.openai.com/api/docs/pricing) were read
on 2026-09-18. They match the frozen settlement rates; account entitlement and
actual charges were not queried. Existing policy reserves 532,372,800 usd_nano
for extraction and 536,059,200 for synthesis, 1,068,432,000 per operation.
Two model-bearing roots imply 2,136,864,000 total conservative reserve;
proposed shared new allowance USD 2.14 is NOT AUTHORIZED. The intervening real
age-gate-only attempt reserves then closes without model dispatch; its release
must be verified before Send. No old USD3/window/retry permission carries forward.
Exact new UTC windows, old-object capacity decisions, new custody deadline,
applicable source-access/reuse go-no-go and production/operator/browser permissions
remain explicit prerequisites. No next live or product slice started.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
