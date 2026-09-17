# Phase 6G — R4: Wikidata Request Observability and G11C Source-Local Provenance Correction

2026-09-17 UTC. Approved bounded backend correction; Release Roadmap group R4.
Starting main `32d69168bbb8ed22d0909a703b1b2bfa3b5ba8ff`, tree
`7ae64d44fb8eea281aabb91a13ba2ec33fa570a9`, sole parent
`8a8b1fdde1c4decc90d5875356fdc1b26fb30880` matched fresh native fetch,
FETCH_HEAD, local main/origin main, direct remote and GitHub SHA/tree/parent.
Clean assigned worktree; ahead/behind 0/0. Local branch:
`codex/phase-6g-r4-metadata-evidence-correction`.

## Runtime owners and bounded behavior

Five production owners under `backend/src/game_market_intel/`:

- `sources/wikidata_game_profile.py`: optional asynchronous entity/labels
  callbacks on the two real HTTPX AsyncClient request hooks. Default no-argument
  construction, per-call ownership/closure and cancellation remain.
- `api/bff_application_resources.py`: the default production profile factory
  receives both hooks from the same BFF observation. Explicit factory/client
  injection is retained without substitution.
- `api/bff_research_observation.py`: finite `wikidata.profile.entity` and
  `wikidata.profile.labels` categories. Identity `wikidata.search` and
  `wikidata.enrichment` remain unchanged; trusted call sites select profile
  purpose, never external headers or an arbitrary event-name input.
- `research_reports/wikidata_fact_projector.py` and
  `research_reports/igdb_fact_projector.py`: both combined and partial G11C
  scope slots now describe only their own exact identifier, canonical URL and
  source scope. Owner keys, limitation types, budget slots and references remain.

The existing `r3-research-v1` envelope, process boot, monotonic sequence and UTC
retain their meaning. Receipts contain no URL/query/QID/header/cookie/account/
credential/body/raw exception. No tracking header is sent to suppliers.
[HTTPX request hooks](https://www.python-httpx.org/advanced/event-hooks/) run after
request preparation and before network send: a receipt establishes that attempt
boundary, not server receipt, a successful/valid response or billing. A sink
failure can prevent transport arrival; missing receipts cannot mean zero attempts.
Hook exceptions become a safe upstream failure with suppressed private exception
text; cancellation propagates. Each client context still closes. Primary failure
aborts; optional-label failure retains the existing unavailable-label limitation.
Neither path retries or manufactures a success/labels receipt.

Fixed host, default TLS verification, `trust_env=False`, no auth/cookies/redirect,
User-Agent/gzip/maxlag, both response byte caps, 32 linked-QID cap, stage/overall
deadlines and nonrecursive/no-raw-retention behavior are unchanged. This is not a
durable source quota or an abuse-control completion.

G11C outer `source_coverage`, `selection_binding`/revalidation, conflict groups
and existing reuse/method notes retain acquisition and relation state. Unilateral
locators no longer support a statement about the other supplier's success/failure.
Content-derived fact/claim IDs change naturally for future output; no stored
object is reprojected. One-source behavior, legal Wikidata IGDB/Steam external-ID
facts, both partial modes and both-failed/contradicted rejection remain.
`RELEASE_ROW_LIMIT=2` still discloses 2/12; single player versus single-player
video game remains an unresolved lexical difference. Requested `en` and actual
title language `mul` remain distinct. No public DTO/schema, history capture state,
descriptor, provider/model, pricing, SQL/catalog, migration or frontend changes.

## Offline acceptance and failures

Test owners: new `test_wikidata_profile_observation.py`,
`test_g11c_source_local_provenance.py`, plus the strengthened existing
`test_backend_selected_igdb_wikidata_report_api.py` regression.

- Observation tests: **25 passed**, real AsyncClients over MockTransport,
  independently recorded transport arrivals versus receipts; entity-only,
  entity/labels, 429, entered-transport timeout, invalid responses, optional labels,
  local invalid-QID rejection, hook/sink failure, cancellation and closure.
  Default BFF composition, same observation, explicit injection and closed-mode
  zero extra source requests are exercised without database connections.
- Provenance/pipeline tests: **12 passed**. Real source transports/services and
  projectors with a controlled fake model cover complete, both partial,
  unverified, contradicted and both-failed cases; exact resolving source-local
  locators, negative old-statement oracle, retained external IDs, facts/claims,
  JSON/Markdown/schema/budgets, stable content IDs and two-of-twelve disclosure.
  Synthetic metadata-v1 history reads return original bytes/hashes with both
  current projectors made forbidden.
- Focused adjacency: **457 passed in 7.40s**, covering the above plus Wikidata
  primary/labels/identity, IGDB source/one-source, G11C API, BFF resource/direct
  ownership and history compatibility. Counts overlap; they are not additive.
- Affected Ruff formatting/lint and strict mypy: **8 files passed**.
  Complete backend, Linux/win32 typing and canonical seven-path CLI are
  **NOT RERUN locally — CI-owned**. Material CI/deployment and compact docs CI
  are recorded after actual delivery in handoff/history.

Preserved development failures: first observation run **10 failed / 15 passed**:
a synthetic extra top-level response field violated the real parser, and the
HTTPX test replacement intercepted the separately injected OIDC client. Corrected
the fixture envelope and preserved that OIDC transport; next run 25 passed.
First pipeline run **5 failed / 7 passed**: synthetic `mul` lacked the actual
`en` / `for-language=en` fallback envelope, and a combined-only method-note
expectation was applied to partial output. Corrected those test inputs/assertions;
next run 12 passed. First affected typing found five incompatible cross-type
empty-list comparisons; split into equally strict individual emptiness assertions.
Initial new-file Ruff formatting findings were corrected by exact edits.
No production timeout, assertion coverage, retry, warning filter or dependency
was weakened.

Preflight exclusions: first fetch could not write sandbox-external FETCH_HEAD;
the approved elevated native command then succeeded without transport recovery.
One read-only process query required the same execution permission. Initial
interpreter probe used an incorrect distribution name; the corrected name from
pyproject proved this worktree's editable install/import/site paths. No Environment
repair, alternate interpreter or Setup-marker edit occurred. An insertion failed
the exact-edit precondition before writing and was corrected to a unique anchor.

## Historical evidence and remaining live work

The [original live record](phase_6g_r4_live_metadata_reports.md) is unchanged
except for a follow-up link. Its **16 observed source attempts**, missing exact
profile count and conservative no-retry total bound **<=20** remain historical.
New hooks do not turn that into 20 historically observed requests.
`report-194c5761fc2c` and `report-5535f7c1f7df`, including original combined
`claim-f019fe11eaec` / `fact-313d6ec0bd4a`, remain immutable and were not read.
Corrected-code live profile receipts and new real-report semantic quality remain
open for a later applicable source/multi-game contract; Steam calls cannot
substitute for Wikidata profile evidence. No generic semantic entailment or
whole-evidence-quality Pass is claimed.

The original two windows, eight configuration saves, separately approved restart,
eight configure/four commit calls and failures remain. Last recorded state,
not re-queried here: Render closed, global disabled, A ineligible,
spent 5460680 / limit 3002954580 usd_nano, held/active zero, no unknown.
This correction does not fix the 503/loading loop or 30-second session root cause.

No live IGDB/Wikidata/Twitch/Steam/OpenAI request, production DB connection,
task-PG, credentials/Secrets, ledger/A/B query, browser product/native-download
acceptance, paid regeneration or manual deployment/restart is authorized or run.
Main push, CI and the existing checksPass automatic deployment are real side
effects; a new process's normal configured startup is not zero production impact.
Render read-back is limited to this deployment identity/status and safe closed
startup / SDK 2.54.0, without product probes or configuration inspection.

## Next product outcome and custody

Next source work remains controlled Steam Store plus applicable direct/browser
acceptance, bilingual Reviews and hosted bridge/real Send, under its own approved
slice. No successor implementation is included here. Seven workstreams remain:

1. Sources/report: seven-family matrix, true coverage/quality, Steam/Reviews/bridge;
   API and ordinary UI acceptance separate; more games still need evidence.
2. Sustainable cost: eligibility, durable limits/windows, source rate/abuse,
   unknown and price-change handling; the old USD3/window is not renewed.
3. Identity/email: R5 registration, verification/recovery, mail, abuse and support.
4. Data lifecycle: owner export, scoped deletion/closure, coordinated Auth0/PG/
   cost/backup state and exact custody deadlines.
5. Reliability: 503/loading/session root causes, Free sleep/resources/concurrency
   and bounded support; restart recovery is not a root-cause fix.
6. Security/support: existing Pydantic/Starlette/npm risks and browser/assistive/
   download/bridge scope; no repeated warning-only investigation or bulk upgrade.
7. Human/release: multi-game usefulness, R6 candidate acceptance, R7 exact
   main/tree/build/deployment/evidence/migration/rollback/limitations and separate
   release authority, then bounded R8 maintenance.

OpenCritic/IsThereAnyDeal/Gamalytic remain conditional candidates. G17AH alone owns
34 rows; G17AG is **OMITTED BY USER — NOT PASSED**. DA/6a/6b/W8 are not broadly
closed; FullL3/generic proof/ProjectPG/enterprise HA are not rescheduled; v0.9 stays.

As of 2026-09-17 UTC, custody deadlines below are upcoming; disposal is unverified.
No listed object was read, copied, deleted or extended; no TTL/reminder/job created.

| Objects | Unchanged UTC deadline | Asia/Shanghai |
| --- | --- | --- |
| R2 `br-empty-cloud-ardwji9z` | 2026-09-22T00:13:59.317150Z | Sep 22 08:13:59.317150 |
| Parent `report-20e565687637`, both metadata reports, `br-snowy-credit-arlislu6`, `br-old-paper-ar7pfas0` | 2026-09-22T16:29:28.551199Z | Sep 23 00:29:28.551199 |
| Original JSON and (1) JSON | 2026-09-22T16:32:25.113694Z | Sep 23 00:32:25.113694 |
| Original Markdown and (1) Markdown | 2026-09-22T16:33:15.021781Z | Sep 23 00:33:15.021781 |

B remains historically disabled under operation
`429845f5-9624-4f51-9abc-5bfdbc6160e5`; not rechecked. Backups predate that
disablement and new reports/cost, so a future restore needs separately coordinated
later state; old B-active/ledger state cannot simply reopen service.

Direct local feature -> material -> fast-forward main -> main-only push ->
actual material CI -> bounded automatic deployment read-back -> compact status
correction -> docs CI. No PR/remote feature/amend/force/tag/Release.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
