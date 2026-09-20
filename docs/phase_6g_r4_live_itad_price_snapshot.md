# Phase 6G — R4: Bounded Personal ITAD Price Snapshot Live Acceptance

## Accepted checkpoint — 2026-09-20 UTC

**PASSED for one personal Hollow Knight root and two dated shop quotes.** The
fourth authorized attempt succeeded after the failures and corrections preserved
below. The product now has one Generate report action; finite optional ITAD
availability failure yields a partial IGDB report with a persistent limitation.
This real attempt returned both shops. The partial failure path has offline
acceptance, not an additional live root or a public availability guarantee.

### Exact runtime and required gates

Runtime material `1b5bdb20275023ba135815865821e3618a453c71`, tree
`de20008b4580366ccd013911b3a6956c628e2421`, parent
`d95f6f3b1afd9bfee6d79ced1c3d48e8f452f9a5` adds the exact unified POST to the
existing hosted ingress admission contract. CI35492210678/job106028981395 passed:
Ruff, both strict447-file typing targets,8009 backend tests (2 skipped;252.06s),
seven CLI paths/eight outputs and required-step validation. Ten frontend/extension
steps were skipped by the existing backend-only policy, not newly passed.
The frontend subtree is unchanged from d95f6f3:
`b85a57621818e68d950a77c6a81342c401e27d86`; its full frontend1149/69 files,
extension107/13, protected build/loader and required gates passed in
CI35490482192/job106024448195. Local owning ingress verification passed183 tests.
No workflow, dependency, schema, migration or authorization expansion was made.

### Fourth bounded execution and identity

The exact1b5bdb2 build was first accepted closed at
dep-dann5ojtqb8s73amh4dg, boot40320d063cd84560ba95bfdf264c5a85,
05:47:06.296134Z. The fourth profile window was05:49–06:34Z:
dep-dann84ugekts739h8tgg, boot27ad56eb6f81437889538db1eecd2197,
startup05:51:03.379898Z, mode itad_price_selected, policy
r3-hades-igdb-luna-2026-09-15-v1, SDK2.54.0. Cost enable committed05:57:37Z;
independent05:57:46.508409Z audit confirmed the unchanged caps and zero holds.

The existing strong Hollow Knight match was reused without a fourth search:
gim-f3a229b46698 / agr-284ab02afe92 / revision1, Wikidata Q29300592 and IGDB14593.
Server-verified binding: Steam367520 → ITAD
018d937f-1ae9-734c-ba47-bd357cf07edd; Windows base game, en, US,
shops61/35, vouchers=false. One unified POST at05:58:28.743Z returned200.
No second game, child, extra root or compensating generation was performed.

This attempt made seven source/auth requests: Twitch token/validate/revoke,
one exact IGDB profile, and ITAD lookup/info/prices. ITAD response receipts:
05:58:33.925990Z (728 bytes,647ms),05:58:34.099111Z (1620 bytes,172ms),
05:58:34.264091Z (1216 bytes,164ms). The projection at05:58:34.264462Z
contained two offers and no omissions. Across all four attempts and their
searches:33 source/auth requests, including9 ITAD requests; two model calls.
Request hooks count attempts, not a claim of complete supplier billing linkage.

| Shop | Price / regular | amountInt / regular amountInt | Supplier cut | Supplier timestamp |
| --- | --- | --- | --- | --- |
| GOG35 | 14.99 /14.99 USD | 1499 /1499 | 0% | 2026-07-09T09:34:06+02:00 |
| Steam61 | 14.99 /14.99 USD | 1499 /1499 | 0% | 2026-07-09T19:23:15+02:00 |

Retrieved2026-09-20T05:58:34.264165Z; both expiry values are null/unknown and
both voucher values null/none supplied. Both list Windows1, Mac2 and Linux3;
GOG lists Drm Free1000, Steam supplies no DRM entry. Complete means two scoped
shop observations, not fresh checkout prices or an independent equivalent-SKU
check. Both UI and immutable Markdown warn that supplier timestamps are older
than seven days. No amount scaling, rounding, conversion, discount recomputation
or price ranking was applied. Full safe HTTPS quote links were checked in the
stored annex: GOG `https://itad.link/018d9386-75a1-73f0-9fff-3ed64f078477/?app=46po5i`;
Steam `https://itad.link/018d9386-75a1-73f0-9fff-3ed65401ef32/?app=46po5i`.

### Model, persistence and original acceptance

The two gpt-5.6-luna stages settled under the existing policy:
extraction input1529/cached0/cache-write1526/output374/reasoning56,
830900 usd_nano; synthesis input1720/cached0/cache-write1717/output274/reasoning204,
758650 usd_nano. Total incremental model spend is **USD0.00158955** against the
authorized USD1.07 ceiling. Operation0a299f6f-2de4-4f76-bccd-57c32fc0828e
is closed; both stages settled and its slot released. ITAD did not enter the
model pipeline; that isolation remains backed by existing offline tests.

All five states are accepted: **generated, saved, settled, reopened, originals
verified**. The normal UI displayed REPORT GENERATED AND SAVED TO YOUR HISTORY,
then capacity5/5; the independent database read and history agreed. Root
report-3a20a9528f03 was generated05:58:43.050475Z and saved05:58:43.195981Z,
family igdb_itad_price_snapshot, operation research_report_igdb_itad_price_snapshot_run,
research object game-00e3c8576cdc, generation0, root=self, no parent,
initial refinement, metadata2/lineage2 and outer selected_igdb_itad_price_snapshot_v1.

One ordinary UI reopen occurred06:03:14.907Z. The application displayed the
immutable saved report. CDP recorded200 but its body cache returned no data
after the frontend reader ended with ERR_ABORTED; the generated response cache
had the same diagnostic limitation. No generation was repeated. One bounded
same-origin detail GET at06:03:54.059Z recovered the exact saved content and
artifact metadata in memory. JSON and Markdown original GETs each ran once,
at06:04:14.235Z and06:04:14.770Z, after the new closed boot; both returned200.

| Original | Bytes | SHA-256 |
| --- | ---: | --- |
| JSON | 73794 | a198291250452144d57fa75cde3954f744622508a46cb9877303b37d8e1072fe |
| Markdown | 19082 | 3a54201f9ba2fff782cf8bb0107e2b28a56a59b7825528d83fdc02fe3e983677 |

Complete saved JSON/Markdown content matched both protected originals, their
observed paths, byte counts and hashes. The exact binding, two observations,
Source→Fact→Claim identifiers, locators, canonical projection hash
854e2391ec98f9639d1a05a2b2e1d931243294243bec6f6ce484a7912cb09e3e,
one nested IGDB source/narrative and complete deterministic price annex passed.
Generated-response byte equality was not observed and is not claimed. These
reads made no new source/model request. No report file, Blob download, Save As,
native filesystem acceptance or full-account export was performed.

### Final closure, key and custody

Cost close committed05:59:35.864068Z; independent05:59:44.202515Z and final
06:06:17.037352Z audits agree: global enabled=false, A eligible=false,
A active/B disabled, spent30635100 and cap1099045550 usd_nano in each ledger,
held/active/unknown-or-dispatched/unreleased0;24 operations and five active roots.
The new root joins the four retained roots listed below; only the originally
approved Hades Store root was deleted. No quota increase or extra deletion.

Render dep-danne4142hec73f31260 uses the same1b5bdb2 build. New boot
ce329c15f3df48a9ba858873b05130b5 at06:03:47.083277Z is closed/null/null;
startup completed and service was live06:03:49Z. Only this task's new ITAD key
configuration was removed in that closure deployment. The saved environment
shows28 keys with GMI_BFF_RESEARCH_MODE present and GMI_BFF_ITAD_API_KEY absent.
The key value was never read; the supplier app was not revoked or upgraded.
The GMI account's1000/5-minute limit and observed usage/billing limitations
remain the previously recorded bounded account evidence, not audited free use.

The memory-only credential helper exited06:07:21.961455Z; its exact Python file
and empty owned directory were removed, the listener was absent, and its input
tab was already absent. Report buffers were released and browser network
observation stopped. No secure erase claim. The earlier offline test-temp
directory retained after an ACL denial remains the sole reported cleanup
exception; no ownership/ACL repair was attempted.

All existing custody dates below are unchanged and still future at the final
06:07Z UTC check. New root/necessary safe receipts expire2026-09-27T16:00:00Z.
Old-object disposition remains unverified; no backup, restore, old-artifact
read/deletion/copy, extension or reminder was authorized or performed.

This accepts the one-game personal cross-store dimension. ITAD child, other
games/regions/shops, long-term reliability/quota, reviewer/public access and
broader R4/R5–R8 obligations remain open. OpenCritic/Gamalytic remain in scope;
combined still means IGDB + Wikidata. The three non-developer/four-game target,
G17AH sole34-row authority and G17AG OMITTED BY USER — NOT PASSED remain.
The single next candidate is bounded R4 child refinement of this accepted
report, subject to its own exact scope/budget/custody approval; it is not run here.

Four evidence records plus README and project positioning document this result.
Architecture, demo, backend README, AGENTS and both sample reports were reviewed;
their current boundaries, links or historical sample scope need no further edit.
Runtime suites are omitted for this records-only update; normal docs CI and
direct fast-forward/main-only delivery apply. No manual dispatch, workflow change,
extra deploy, PR, tag or Release is part of closure.

## Historical execution checkpoints — failures and corrections retained

The first authorized hosted attempt **FAILED** with `itad_unavailable` after all
three ITAD responses returned. No model call, new report or model charge resulted.
The author subsequently approved **repair and retry until success**. That replaces
the initial no-fix/no-retry restriction, not the exact game, shops, filters, one
new root, total USD 1.07 model ceiling, privacy or custody limits. Further live
acceptance remains pending. Neither failed attempt is relabeled a pass.

The second attempt used fresh acknowledged input at02:25:02.073011Z, the same
unchanged caps and existing selection. ITAD-profile dep-dank9i6k1f9s73914oh0,
boot38c33a67937c4e87b30179b99f6a35d5 at02:29:19.297970Z, covered02:27–03:12Z.
One Generate produced lookup/info/prices responses at02:30:58.268544Z,
58.438655Z and58.608899Z (728/1620/1216bytes); projection at58.609347Z recorded
zero offers and stale_timestamp for both35/61. Seven more source/auth attempts,
three ITAD calls, zero model calls/new roots. Cumulative source/auth20, ITAD6.
Operation d80b000e-23ba-4dda-8430-2ba63c554857 closed with released reservations
and slot. Independent02:31:40.977841Z DB audit: both gates false, A active/B
 disabled, four reports,23 operations, held/active/unknown/unreleased0,
spent29045550 and caps1099045550 each; incremental model cost remains zero.
Render closure dep-dankdkf40ujc73c870a0 (same ec89c17) is live; boot
264f1c21e07c4f1f8685b27ab264484b at02:37:59.226333Z is closed/null/null.

The author explicitly approved first fixing ITAD and then keeping one Generate
report entry with partial-source results. The first correction changes the
project's seven-day rejection into a visible supplier-age warning in both UI
and canonical Markdown. Exact timestamps/amounts remain unchanged; explicit
expiry, future timestamp, platform, voucher, identity and structural checks remain.
The official [deal schema](https://github.com/IsThereAnyDeal/API/blob/master/docs/schemas/obj.deal2.json)
only specifies timestamp as date-time, separately from expiry. It does not define
age as expiry or certify when the price was last checked. Treating age as a
warning is a project policy correction, not a claim about the field's semantics.
Old valid artifacts keep identical rendering. The historical stale_timestamp
omission literal remains readable. Existing source requests and model isolation
are unchanged. Local Ruff,84 backend regressions and21 frontend regressions
passed, as did focused five-file typing and frontend typecheck. Full backend,
both typing targets, CLI and applicable frontend acceptance were then completed
by exact material CI35485183206/job106010122374 on26d43c3b71268d5805ed9c24f5d34d98b0e20981:
7962 backend passed,2 skipped; Linux/win32 strict typing442 files each; seven CLI
paths/eight outputs; frontend1147 tests/69 files; extension107 tests/13 files;
protected build, loader and required-step validation passed. Tree
f529bdb726e806b54d85f91d08057e181e602c9a, parent e2a610d017dc32db6a4a41158577787865b1b207.
Direct fast-forward/main-only delivery and native/direct/GitHub read-back matched.
No external MOVED MAIN. Auto-deploy dep-danl1re8bjmc73alkkug started03:20:13Z,
duration2m06s, exact26d43c3. Boot ae1b562ca1d64fdd9ea892d00c0fd093 at03:22:14.485176Z
is closed/null/null, SDK2.54.0; startup complete and live03:22:19Z.
No additional source/model request accompanied this deployment.

### Phase 6G — R4B: Single report entry and partial ITAD results

The same explicit author approval now owns this bounded runtime correction.
The protected selected-game screen presents one Generate report action. The new
authenticated POST /api/v1/research-reports/available-sources dispatches existing
report families from the exact selected identity and configured source scope.
It does not expand the approved sources, owner, window, budget or capacity.
The enabled BFF route inventory increases from26 to27; disabled remains zero.

When ITAD is configured and permitted, the request attempts the existing bounded
three-request price flow. Empty/expired-only prices, timeout, rate limit and
upstream availability failure produce the existing IGDB report from its single
already-acquired profile. Missing optional ITAD configuration also permits that
IGDB result. One cost reservation and one two-stage model pipeline remain; there
is no second source fetch, model retry, report retry or extra root. The finite
limitation persists in canonical JSON and Markdown, history/reopen and the UI
warning. Exact amounts, dated warnings and all strict ITAD integrity checks stay.
Identity, malformed response, permission/authentication, cost and capacity
failures are not treated as optional availability failures. Existing combined
IGDB/Wikidata partial reporting remains its separate established contract.
Existing strict endpoints, saved families, schemas and migration are unchanged.
Advanced explicit Steam binding remains available separately from this main
selected-game action; it is not automatically added to the report.

Owners: BFF selection/HTTP/runtime/warning contracts; bounded optional-price
service; React report workflow, result guards, transport/warnings and main
workspace; their focused tests and exact route inventory assertions. No package,
lockfile, CI/Environment, model policy, database or new provider changes.
Ruff format/lint passed, as did focused strict typing across seven files.
New offline tests:22 passed, including actual protected route, stored original
bytes/reopen, one cost reservation and no-source/no-model denial checks.
Four affected existing BFF/configuration test files passed. Seven selected UI
regressions passed (62 not selected), with full material suites CI-owned.
Frontend typecheck passed. Initial new-test formatting/typing feedback, one
too-early focus assertion and an unsupported query option were corrected;
their failed attempts are not acceptance passes or hidden retries.

The in-app browser used a task-only synthetic local fixture (backend8011) and
the actual changed frontend. At320/390/640 CSS pixels, page scroll widths were
305/375/625: no horizontal overflow. Screenshots showed readable wrapped report
controls; keyboard select/generate, result focus, evidence open/close/focus return,
tab navigation and Change game clearing passed. Empty-input validation sent no
search. A captured generation produced exactly one same-origin report POST/200;
console warning/error list was empty. Two fixture startup attempts failed before
listening because of an unresolved existing test-support import; the resolved
integration support path launched successfully. No live source/model/account/DB
was used. One CDP tool response was delayed; its completed event capture was not
rerun. Real Chrome200% was NOT independently verified; no conditional mandatory
zoom trigger was changed. Material0f7a3ea0ed2215d3d72548ea754222836eb8ad6d,
tree7b0c63179f0f39e95c245db76e01efd4629b7a11, parent26d43c3, was delivered
by direct FF/main-only push with matching native/direct/GitHub read-back.
CI35487620025/job106016782376 FAILED in full446-file typing: the old injected-scope
fixture omitted the new available operation. Later suites/build were skipped;
Render retained the accepted closed26d43c3 deployment. The correction adds the
13 missing request rejection cases and combined-selection ID/revision guards
for complete/partial frontend replies; runtime and gate policy are unchanged.
A resumed local focused typing command initially lacked src in MYPYPATH and
reported import-untyped errors; its failure is excluded, not a pass. The expanded
fixture also now declares its heterogeneous payload type explicitly. An earlier
local command's completion could not be recovered; no residual test process was
found before the bounded corrected invocation. Corrected local Ruff and focused
mypy passed; all112 HTTP request tests passed. The combined-selection UI guard
case passed (22 outside the selection); frontend typecheck passed. Full corrected
material CI, protected hosted acceptance and the next live attempt remain pending.
The independent03:52:18.192713Z audit retained r4it0016, A active/B disabled,
both gates closed, four reports,23 operations, held/active/unknown/unreleased0,
spent29045550 and caps1099045550 each. No additional business request or report.
The04:09:37.717876Z independent audit confirmed the same closed state.
Correctionbc854c9afa2b7cda1faf880938544e6b20ba18cd (tree8c6e9c19178f5507f8dfefb62708df1e325dc4ea,
parent0f7a3ea) was committed, fast-forwarded and pushed main-only; native/direct/
GitHub matched. Its CI35488196283/job106018314687 passed both full typing targets
but FAILED four cases in two remaining route-count assertions;7993 passed,
2 skipped,1 warning,270.85s. Later CLI/frontend/build gates were skipped, not passed.
The exact route counts are corrected to13/21/27 with explicit available-sources
POST presence only when research is configured. Disabled zero routes and forbidden
factory/publication checks remain. Frontend guards additionally test mismatched
IGDB member titles on combined selections. No runtime or verification policy changed.
README and demo instructions are updated within the approved runtime slice because
the obsolete three-action guidance would contradict the new single entry.
The two corrected Python test files passed Ruff, focused typing and73 tests.
The frontend combined binding guard passed (22 outside selection); typecheck
passed. Full suites remain owned by the next exact material CI, with no manual
workflow rerun/dispatch, weaker assertions or production timeout changes.

Correctiondfcf2b9f60ddba1845ca3220badbf176b533142d, tree
636bafaadb02686ed0bf11bbd673c5bd29120c56, parentbc854c9, was delivered
direct FF/main-only and reconciled. CI35488704766/job106019692825 passed Ruff,
both446-file typing targets,7997 backend tests (2 skipped,2 warnings,273.89s),
seven CLI paths and frontend typing. Frontend1148 passed/1 failed across69 files
in1215.83s. The combined-report difference-inspector test exposed duplicate
delayed result-heading focus. Build/extension acceptance was skipped, not passed.
The correction gives initial report focus one synchronous layout-effect owner
and retains workflow/visibility guards. Existing inspector/return checks remain,
with an added exactly-one-heading-focus assertion. The new assertion first
targeted a body subheading; that failed attempt was corrected to the actual
result h2. Five focused regressions then passed (42 outside selection), as did
frontend typing. No timeout, retry, worker or assertion weakening was used.
An in-app browser synthetic combined report passed keyboard generation, initial
result focus, inspector focus retention across observations and return to its
opener. Console warning/error list was empty. The first fake identity was safely
rejected for mismatched provenance IDs; corrected fixture IDs passed, with all
external transports blocked. Both task servers stopped and browser tab closed.
Architecture/backend/ITAD docs align current behavior while preserving original
time-scoped acceptance. New full material CI and hosted live remain pending.
Proportional cleanup of the existing offline test-temp root encountered access
denial enumerating one pytest child before any deletion; the directory is
retained without ACL/ownership repair or private-artifact cleanup.

### Phase 6G — R4B.1: Hosted unified-entry admission correction

Materiald95f6f3b1afd9bfee6d79ced1c3d48e8f452f9a5, tree
8150283a71410109d43b9f76e8c368cd34760956, parentdfcf2b9, was delivered
direct FF/main-only and reconciled. CI35490482192/job106024448195 PASSED:
7997 backend/2 skipped (192.60s), both446-file typing targets, seven CLI paths,
frontend1149/69 files (794.91s), extension107/13, protected build/loader and
required-step acceptance. Initial push auto-review required full CI first;
AGENTS772–776 explicitly assigns focused-check → push → corrected-material CI,
and Render checksPass blocks failed deployment. Rechecking that exact authority
resolved the same-action approval; no bypass or workflow change occurred.
Auto-deploy dep-danmonajnfac7390nf8g (1m44s) is exactd95f6f3; boot
424033e155da4748b1ea97c864a1d221 at05:19:00.883002Z is closed/null/null.
Independent05:11:28.997802Z audit had already confirmed original closed costs.

Attempt3 used05:21–06:06Z and reused the accepted build. ITAD-profile deployment
dep-danmrnn40ujc73cfjht0, boot5c7d0f3d690848e9a89bd33046b0edcd at
05:24:24.710275Z, was live05:24:34Z with the same policy/end/SDK2.54.0.
Normal page reload retained valid sign-in and4/5 capacity. One fresh Hollow Knight
search and selection confirmed the unchanged exact match/aggregation/revision1,
WikidataQ29300592 and IGDB14593; the visible main action count was exactly one.
Cost enable committed05:27:06Z; independent05:27:15.061679Z read-back confirmed
original caps/spend, held/active/unknown0, A active/B disabled and four reports.
The sole POST available-sources at05:27:43.459Z returned503 and the known ingress
detail Research is disabled for deployment verification. The missing exact route
in RenderFreeIngress rejected before body/business processing. No new operation,
ITAD/model call, report or charge. Fresh search alone added six source/auth calls;
cumulative source/auth26, ITAD6, model0. No automatic generation retry occurred.
Close committed05:29:06Z; independent05:29:14.726297Z audit found both gates false,
four reports/23 operations, spent29045550/caps1099045550 each and
held/active/unknown/unreleased0. Closed deployment dep-danmvabtqb8s73cf1c00 serves
the same accepted source; boot14131a8bcff3469fab681ba4353a84c2 at
05:32:16.575291Z is closed/null/null, SDK2.54.0, startup complete.
This is a third retained live failure, not ITAD supplier or model failure.

The author-approved repair/retry scope covers the bounded missing ingress rule.
The exact POST is admitted only in igdb_only, metadata_selected and
itad_price_selected; all original BFF account/selection/window/cost gates still
execute. Closed/search-only/Store/Reviews mode, wrong method, encoded/raw-path,
query, prefix and extra-path denials remain. The ASGI regression exercises12
mode/family cases and eight request variants with zero ingress body consumption.
Ruff, focused two-file typing and183 owning tests passed. Backend full CI owns
the corrected gate; frontend source/build contracts are unchanged from accepted
d95f6f3. No CI or Render settings, source/model profile, schema or permission
expansion. README's remaining old independent-button text is aligned within the
approved runtime documentation. A fourth live attempt has not yet run.

Production was closed before correction: global disabled, A ineligible, A active,
B disabled, held/active/unknown and unreleased slots zero. Render closed boot
6b928d69238a425a973db826d9746e84 at 01:48:23.375169Z has null policy/end, SDK2.54.0,
dep-danjmep42hec73enp1u0, source83686126752a573907865f5138fef27068813e49.
The newly supplied ITAD key remains masked in Render during the authorized repair;
final removal is still required. No key value was read or copied into tools/Git.

## Authority and execution decision

Initial main cafd72950fca84cb6304839f4371a53f600b18a9, tree
8949b751ce68724214022daea65e9437149aab39, sole parent
675709a5b1a1d9dfe25fb3273a1100422456348f. Native fresh fetch/FETCH_HEAD/local
main/origin/direct and GitHub matched, clean 0/0. Rechecks before correction
found no external MOVED MAIN. Assigned worktree owns the local correction branch;
the separate main worktree was clean. Main versus accepted runtime8368612 differs
only in seven Markdown paths. Initial mode switches reused the existing build.

The author accepted the integrated execution sheet and delegated unresolved
choices. Exact subject: Hollow Knight, Windows base game, Steam367520, query
`Hollow Knight`, language en; US, Steam61 and GOG35, no vouchers, existing seven-day
stale/five-minute future/expiry/platform rules. Personal source permission only.
One initial root, no child, second game, Store/Reviews acquisition or public use.
New root and necessary safe receipts expire **2026-09-27T16:00:00Z**.

ITAD application GMI was newly created. Author reported1000 requests/5min and100%
remaining; actual account Limits showed1000/5min and0.00% three-day average usage.
The account view exposed no billing/overage section. Official API documentation
specifies a1000/5min verified-email quota and429/Retry-After, without published
per-call or automatic-overage prices. No paid plan/upgrade/overage was accepted.
This is a bounded quota/account observation, not an audited zero-cost guarantee.
Sources: [official API](https://docs.isthereanydeal.com/) and
[ITAD funding FAQ](https://isthereanydeal.com/faq/#a:money).

The local input first returned403 because a no-referrer policy yielded Origin
`null`. A nonsecret synthetic probe established the cause. Changing only that
page's Referrer-Policy to same-origin preserved strict Host/Origin/token checks;
new input was acknowledged01:27:45.386234Z. No rejected input reached DB/auth.
Audit/operator passwords stayed in the task process, not files, arguments or chat.
The one-shot helper exited02:04:16.880469Z; a bounded retry helper requires fresh
input and preserves the original caps rather than adding another allowance.

## Capacity and budget

Fresh01:28:41.886421Z admission verified r4it0016 and the exact report-family,
cost and disablement catalogs. A active/B disabled, both cost gates closed,
spent29045550 each, old limit2150006630 each, max_active1, held/active/unknown0.
There were five active reports and21 operations.

Exactly **report-b168612ef89f**, Hades direct Steam Store, was deleted through the
normal owner-scoped product UI and Confirm delete. Independent01:30:31.321556Z
read-back confirmed exactly one released slot, unchanged costs and these four:
report-5535f7c1f7df (combined Hades), report-5dee1e54b2fb (Store browser Witcher),
report-dc91b20c3512 (Reviews browser Witcher), report-f9a32bce6da6 (Reviews Hades).
No other report deletion, restoration or replacement occurred. Old copies/backups
remain independent; the deleted report cannot be recovered in the normal UI.

D_model=1070000000 usd_nano. Both global/A caps were set to **1099045550**, each
original spent29045550 plus the same single allowance. They are not additive.
No reset/refund/ledger mutation. Policy remains r3-hades-igdb-luna-2026-09-15-v1,
settlement openai-direct-luna-standard-2026-09-14, model gpt-5.6-luna/SDK2.54.0.
The two reserves are532372800 and536059200, total1068432000. Standard short/long
input/cache-read/cache-write/output rates were checked against official pricing;
no Batch/Flex rate, model change or fallback was introduced. ITAD is excluded
from model input by the accepted offline contract, without capturing live prompts.

## First attempt: exact chronology and limited receipts

The original fixed window was01:32–02:17Z (45min). Metadata deployment
 dep-danjftp42hec73en5i9g, boot60c61afb090443cba09dfce3c8472bef,
startup01:34:32.204316Z, had metadata_search and the expected policy/end.
One ordinary hosted search at01:35:16 selected Hollow Knight, Team Cherry,2017,
Windows/base, **IGDB14593**, WikidataQ29300592, actual revision1;
match gim-f3a229b46698, aggregation agr-284ab02afe92. Ten originals/nine matches,
five results from each supplier. No artificial state/revision or repeated search.

Search hook attempts: wikidata.search01:35:16.001454Z;
twitch.token16.114244; wikidata.enrichment16.508490;
twitch.validate16.705171; igdb.games16.905852; twitch.revoke17.307830.
These six hooks record attempts, not remote billing linkage.

ITAD deployment dep-danjjhrm8hqs73bhv1ng, boot119d5880f39a4e38af9f0b7164fa831c,
startup01:42:15.586742Z, retained8368612 and had itad_price_selected, exact profile,
policy and original end. Operator enable committed01:42:54.032428Z;
01:43:03.114536Z audit confirmed limits1099045550 each and four active reports.

Generate ITAD price snapshot was clicked once around01:43:20Z. The UI ended with
`itad_unavailable`, "No valid ITAD price observations are available", and no
published automatic report. The safe source receipts were:

| Category | Attempt UTC | Successful response UTC | Bytes / elapsed |
| --- | --- | --- | --- |
| twitch.token |01:43:28.682470|not recorded|not recorded|
| twitch.validate |01:43:28.985652|not recorded|not recorded|
| igdb.games |01:43:29.183843|not recorded|not recorded|
| twitch.revoke |01:43:29.387042|not recorded|not recorded|
| itad.lookup |01:43:29.585859|01:43:30.247570|728 /662ms|
| itad.info |01:43:30.247979|01:43:30.409985|1620 /162ms|
| itad.prices |01:43:30.410633|01:43:30.575668|1216 /165ms|

ITAD response receipts occur only after HTTP200 and bounded JSON parsing. The
failure therefore followed prices response/projection. Existing telemetry did
not preserve finite omissions when all quotes were excluded. Actual reason,
ITAD UUID and accepted quote values are **unknown**, not fabricated from fixtures.
Official deal schemas describe timestamp as date-time but do not establish its
business meaning; a stale-price hypothesis is not a verified diagnosis.

Counts:13 source/auth attempts total (search6 + generation7), ITAD3, model0,
Store/Reviews0. No retries, offer links, pagination or redirects in that attempt.
No generated/saved/settled report, reopen or JSON/Markdown originals; no hashes
or native/filesystem download claims. The failure was before publication, not a
save_unavailable or commit-uncertain result.

Operator close committed01:44:29.994026Z. Audit01:44:38.363876Z confirmed disabled/
ineligible, four reports, unchanged spent/caps, max_active1, held/active/unknown0.
New operation3afe62ec-bfdb-4252-aac4-05037afef2ce was closed/slot-released;
extraction and synthesis released, spent null. Incremental model cost **zero**.
There are22 operations. The later01:48 closed Render startup is recorded above.

## Authorized correction and verification ownership

The first correction adds only a finite `itad_projection` receipt before an
empty-result failure, wired through the actual BFF resource composition. It
contains offer_count0–2 and shop61/35 plus one existing omission code. It refuses
unbounded/untrusted fields and carries no key, UUID, title, quote, URL, provider
timestamp or raw response. Business filters, three requests, model/prompt,
publication, schema, permissions and frontend are unchanged.

Changed owners: ITAD source, research observer, actual application composition,
one focused test file; this live record, handoff, source matrix and history.
Local Ruff format/lint passed. Focused pytest across projection observation,
ITAD prices/report and BFF resources: **98 passed**. New tests cover every exclusion,
partial/empty/complete outcomes, finite-field rejection and actual default wiring.
Focused mypy initially failed on transitive test-module lookup (three missing
integration modules), including an incomplete unit-only path correction; these
are retained failures, not passes. Adding the resolved unit and integration test
module paths produced **no issues in four source files**. Six synthetic retry-helper guards passed
without starting a listener or making a DB connection in those tests.

Full backend/strict Linux+win32 typing/canonical CLI/applicable frontend are owned
by the actual material CI, not rerun locally or substituted with an older pass.
No new PG migration, native picker/200% or original download gate is claimed.
The initial material checkpoint preceded deployment/retry acceptance.

### Correction delivery and closed deployment — 02:18 UTC

Material **ec89c178795d5da1059312a29e32f3ea43fcfb4e**, tree
7f8ffe1587c72cb2e12e3358d5b90f7e49b80541, sole parent the initial cafd729 baseline,
`fix: retain finite ITAD quote exclusion diagnostics`, was committed on the local
slice branch, fast-forwarded and pushed main-only. Fresh native FETCH_HEAD/main/
origin/direct and GitHub SHA/tree/parent/title matched, clean0/0; no external drift.

[Exact material CI35483259207](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35483259207),
job106004780384, succeeded. Business classification selected backend only:
format/lint; Linux and win32 strict typing,441 source files each; **7958 passed,
2 skipped**,190.29s; canonical seven CLI paths/eight fixture output files, zero
provider calls/outbound guard active; required-step verification all passed.
Ten frontend/extension steps were **skipped**, not new passes. No manual rerun or
dispatch. One connector status lookup transiently failed; later read-back succeeded.

Render automatically built and deployed the exact material in
**dep-dank34ijnfac738v8ol0** (Auto-Deploy,02:14:42Z, duration2m09s).
Source link resolves to ec89c17. New boot **a03b9cb341c24e089b772368404a6b67**,
startup **02:16:42.026334Z**, is **closed/null/null**, SDK2.54.0; Application startup
complete and service live02:16:52Z. The hosted protected frontend build succeeded;
CI's frontend checks remain skipped. No profile opening, model enable or additional
business request accompanied this deployment. Original selected identity remains
in the product page; no repeat search or state injection.

The replacement local helper is ready with original fixed caps, finite attempts2–8,
no outstanding/unknown operations, max_active1 and sufficient remaining reserve
required before each enable; every attempt owns one bounded45min profile window
and close. The old helper's credentials were released on exit, so fresh masked
input is necessary. As of02:16:17Z the new helper reported input_received=false;
preflight/retry has not run. Last DB evidence is the01:44:38Z closed audit, not a
new read. Final key removal/cleanup and actual live result await continuation.

## Custody and scope retained

At this checkpoint all deadlines are future; disposition is unverified.
R2 br-empty-cloud-ardwji9z:2026-09-22T00:13:59.317150Z.
Old three-active copies and br-snowy-credit-arlislu6/br-old-paper-ar7pfas0:
2026-09-22T16:29:28.551199Z. Migration backup br-odd-union-arko08d4, parent
br-square-heart-armkku0s, created2026-09-19T17:30:03Z without compute, shares that
deadline and remains a pre-r4it0016 recovery point, not a new-report backup.
Old JSON and(1):2026-09-22T16:32:25.113694Z; old Markdown and(1):16:33:15.021781Z.
Reviews roots/receipts:2026-09-25T16:00:00Z. New ITAD root/receipts:Sep27T16:00Z.
No old artifact read/delete, recovery copy, restore, TTL/reminder or extension.
Temporary listeners/scripts require cleanup at final closure; no secure-erasure
claim for browser, conversation or tool retention.

R1–R3 and prior bounded R4 acceptance remain. Real children/multi-game quality,
owner export/scoped deletion/full closure, sustainable cost/source-abuse controls,
custody/recovery and R5–R8 are still open. Three nondeveloper reviewers/four games,
other personally authorized new sources and G17AH sole34-row/DA authority remain.
G17AG amended-byte regression remains OMITTED BY USER — NOT PASSED. No universal
enterprise HA/proof prerequisite, public source permission or new Release claim.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
