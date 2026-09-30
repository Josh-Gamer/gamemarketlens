# Private research access and complete search

Status: sustained private access, approved product types and verified Steam editions adopted; Remake six-stream generation/save/reopen passed bounded live acceptance.
Primary record for the current feature-access slice, based on pushed main
`90ad5476048737070a3ac1a1023f9bf5598cb5cc`. The prior
[Vampire preparation incident](trial-preparation-failure.md) is closed separately;
its successful retry and limitations remain unchanged.

## Current direction

The user first selected all activated accounts with public self-registration
closed. The subsequent user-authorized side-chat handoff on September 29, 2026
replaces the temporary-trial policy with sustained private testing for explicitly
authorized, independent accounts. Login alone is not research authorization.
The main thread subsequently confirmed three existing accounts shown by the user;
all three are authorized for this private access, including re-enabling an
existing account if its exact identity is confirmed. No additional account is
created or admitted. Account identifiers remain outside Git.

- Any search term/game; all implemented and configured identity search paths.
- No application-level cumulative spend or generated-report limit.
- Five active saved reports per owner; explicit deletion frees a slot; no eviction.
- Existing affected saved reports and new reports remain until manual deletion.
- No 24-hour user-access cutoff and no automatic code/database rollback.
- Preserve the ITAD key, completed fixes, migrations, reports and consumption.
- Provider entitlement, shared quotas, per-operation bounds, concurrency,
  main-game verification, session authorization and owner isolation remain.
- The main thread explicitly approved excluding a conflicting auxiliary source
  after main-game verification. It subsequently approved isolating ordinary
  provider credential, quota and network failures. Remaining authorized,
  substantive evidence may continue; the report identifies every omitted source.
  Account/session failure, uncertain dispatch/cleanup, an unverified main game,
  no substantive evidence and a full five-report library still stop the operation.
- Raw source objects, caches, logs, receipts and backups retain their independent
  custody rules. Downloaded files are outside server-side deletion control.

This supersedes the A-only user-access deadline and end-plus-seven-day saved-report
policy, not the historical timestamps, source-use records, security ledger,
independent custody dates or any previously failed/unrun acceptance.

## Inventory and implementation boundaries

| User capability | Existing implementation | Work needed |
| --- | --- | --- |
| Identity search | IGDB and Wikidata | Remove trial-only IGDB selection; durable request accounting for Wikidata |
| Identity preparation | Fresh IGDB plus strict official cross-IDs | Accept verified combined selection; retain real conflict checks and missing-source fallback |
| Research | Joint report with six streams/five provider groups | Separate private membership from A-only trial authority; attribute operations to actual owner |
| Saved report library | Owner-bound read, download, delete; five slots | Explicit manual-retention policy for affected/new records; cross-account verification |
| Regeneration | Same-scope child with current admissions | Continue after old trial cutoff with fresh bounded provider authority |
| Images/PDF | Saved visual admission/cache and PDF export | Connect compatible private access without renewing old image grants implicitly |
| Browser supplement | Existing Steam extension/handoff | Connect to private selected scope and retain owner/session bindings |
| Legacy families | Protected retained formats and earlier flows | Do not revive the retired legacy workbench or claim broader acceptance |
| Gamalytic | Not implemented | Remains unavailable |
| Signup/operator tools | Separate administration | Public signup stays closed; operator functions remain restricted |

## Delivery and evidence

One direct delivery path: reviewed material commit, fast-forward/push main,
actual CI, compatible Render/Neon adoption and current-scope live validation,
then compact handoff/ledger correction. No tag or Release specification exists.

Required evidence includes isolated A/B report read/download/delete/task denial,
disabled and unauthorized-account denial, use after the former cutoff, five-slot
capacity/manual deletion, original data/cost attribution, both search providers,
missing-provider and true-identity-conflict behavior, plus applicable UI
keyboard/focus/reflow checks. Live credentials will be supplied only through
hidden local input if required; none are copied into this record.

Local implementation now includes explicit private membership, owner-specific
cost attribution, manual report retention, Wikidata discovery, combined identity
verification and removal of the user-facing trial cutoff. Bounded game-identity
and source receipts still expire independently of account access.

Local evidence on September 30, 2026: eight focused frontend tests and frontend
typecheck passed. Task PostgreSQL migrated from SC2 to SC3 without automatic
memberships; both profiles passed their application/password/operator consumers.
Two synthetic accounts (not the three real accounts) passed search, preparation,
publication, cross-owner read/download denial and foreign-delete no-op checks,
five-slot capacity, deletion and regeneration after synthetic receipt expiry.
Provider/model calls and production SQL in these tests were zero.

The first HTTP checks exposed two defects: null manual-retention source uses were
not admitted by predecessor SQL, and the root owner's in-memory parent receipt
rejected the second owner after successful publication. Both were corrected and
the complete affected PostgreSQL HTTP flow then passed. A verifier assertion
initially expected foreign deletion to return 404; the existing API deliberately
returns a non-enumerating 200 no-op, now verified by the owner's intact artifacts.
Focused frontend payload/type assertions were corrected for the selected QID and
required fixture message. Literal-edit precondition failures wrote no bytes;
formatting/read command preparation errors grant no acceptance.

The September30 02:48:03.930554Z hidden-input Neon preflight confirmed three
unique existing subject/owner mappings, all active and not deleted. It executed
zero writes; no account creation/reactivation is needed. Identifiers and the
minimal private receipt remain outside Git. That credential process cleared its
inputs; no reusable migration/operator credential is assumed.

The expanded September30 03:40:26Z task-PostgreSQL flow passed SC2-to-SC3
migration without automatic membership grants, independent A/B membership and
five-slot ownership, expired-identity regeneration, and dynamic C17 Steam
supplement begin/cancel/submit/replay denial. It also injected an ITAD401 and
network interruption during preparation, then an ITAD401 during collection:
the partial report saved and exported as JSON/Markdown, denied the other owner,
and both owners could search afterward. Durable request/byte counters increased;
ordinary completed failures left no poisoned discovery operation.
The pre-image SC3 catalog fingerprint was
`71294c7b746861ceb7b7d4910e8ffe05abbff10c5d9571fc64caf49c3d795f4b`
(seven tables,54 columns,99 constraints,nine indexes,seven policies,eight functions).
All data, credentials, provider calls and model responses in that flow were
synthetic; production SQL and real supplier/model calls were zero.

Focused follow-up evidence:17 discovery-failure tests,58 partial-source/export/
preparation tests,23 frontend tests and actual frontend `tsc -b` passed.
After the typed compatibility correction,222 focused discovery/source/ITAD/Steam
review tests passed. Strict typing of39 changed source/test files and changed-file
Ruff lint passed; the new verifier's remaining formatter correction is local.
Earlier typing/format findings are corrected implementation feedback, not passed
runs. The first discovery tests used an incompatible healthy IGDB fixture; five
failures were corrected by supplying the strict identity projection, without
weakening assertions. C17 initially exposed a frozen-exception/context-manager
failure; returning the owned child runtime and closing it in `finally` corrected
the affected HTTP flow.

The final image-aware SC3 catalog is
`f8166d6deb345033e3e32b84e91e75ba63f5a714af8812da10c0f362e3cb0ba4`
(seven tables,54 columns,99 constraints,nine indexes,seven policies,ten functions).
Private saved reports admit owner-bound images automatically through the existing
durable v2 cache: one-hour acquisition,30-day display, separate Web/PDF claims.
Closed or expired grants are never reopened; text-only PDF remains available.
A bounded expiry worker clears only expired private cache bytes, preserving
claims and report originals. Manual report retention does not extend image custody.

The final expanded task-PostgreSQL HTTP flow passed September30 after04:07Z
(private run suffix7b8dca99ab57), including all preceding A/B/C17/failure cases.
Both owners obtained three Web images and PDF images; fresh delivery objects
reused durable bytes with zero additional source IO. Cross-owner and revoked-member
access returned404 without source IO; explicit regrant reused existing cache.
Closed grants stayed closed. Exact expired-cache cleanup cleared one target,
preserved claims and other caches, and report JSON remained unchanged. This
specific private-wrapper run did not restart a process; predecessor durable-cache
restart acceptance remains separately recorded. No real supplier/model calls
or production SQL occurred.

Two expanded-flow failures are retained: the combined catalog's old bounded
column limit truncated370 columns, then lowercase igdb mismatched the canonical
IGDB report identity and returned image503. The corrected catalog uses explicit
39-table/370-column/73-function expectations with one-row sentinels; both Python
and SQL check canonical IGDB. Temporary diagnostic tracing was removed.
The final standalone catalog probe (suffix0cc425309fcf) independently passed.

Latest focused acceptance:237 BFF/visual wiring tests; nine frontend tests in
two files; actual frontend typecheck; strict typing of45 changed Python files;
Ruff lint and format on52 changed Python files. Complete applicable suites belong
to actual material CI and were not duplicated locally.

The injected offline Chrome fixture uses actual workspace/session/preparation
components. Keyboard search/selection moved focus to their result headings;
empty-search validation, identity-detail expansion, Generate focus and clear
selection worked. Chinese copy showed separate OpenCritic ID-conflict and ITAD
permission exclusions, manual retention/five slots and no trial cutoff.
Observed CSS viewport widths320/390/640 had no horizontal document overflow;
screenshots and visible focus were inspected, and console warnings/errors were
empty. An initial fixture supplied exclusions out of canonical order and was
corrected without changing the production validator. Real Chrome200% was not
independently established; this slice changed no global typography, navigation,
breakpoints or other mandatory200% trigger. No live requests used that fixture.

Current public README/index, architecture, report workflow and source support were
aligned with private access and separate image custody. AGENTS, positioning and
sample classifications were reviewed without changes: their independent limits
and historical samples remain accurate. The legacy sample path is now under
docs/guides/legacy. No unrelated documentation or generated report was changed.

Material6315d00693922f69e0a911a342c6646b1d48bbb4 was delivered by native
feature/FF/main-only push. CI36668510498/job109738276149 passed Ruff and complete
typing but failed13 backend assertions (9603 passed,two existing skips).
Ten assertions still named the predecessor Alembic head; three retained old
metadata query limits. The test correction adds r4pa0030 to the exact30-revision
linear graph, retains predecessor hashes/edges and denial assertions, and matches
the reviewed table/column sentinels. A local intermediate attempt incorrectly
applied the private function count to a base-profile fixture; that assertion
was corrected back to the base63 bound. Focused migration63 and metadata59 tests
then passed; changed11-file Ruff lint/format passed. Downstream frontend/extension
and CLI steps in the failed run were skipped, not accepted.

The September30 04:20:57.848454Z fresh hidden-input preflight independently
confirmed all three existing accounts active, all five provider allowances
present and no outstanding held/active/discovery work. Database writes were zero;
credentials stayed only in that input process, which later exited. No supplier
allowance or consumption was refreshed.

Corrected f9fcf9dd5d55f4e1ee95fefd0fdab3d794a8bf90 passed push CI36669306548
and complete dispatch CI36669437875/job109742069874. Every required backend,
frontend, extension, CLI and build step succeeded. Compatible Render deployment
dep-dau999ff3r2c73elmjng started joint_trial at04:49:47.387587Z and became
Live September30 04:49:56Z. Its selector remained the predecessor policy.

The first production migration attempt began06:08:29.447666Z and stopped
06:08:40.411997Z with IntegrityError inside the migration transaction, before
any membership grant. No Render policy change was saved. At that point independent production
rollback readback remained required; transactional rollback alone was not that proof.

A new occupied-SC2 task-PostgreSQL regression reproduced SQLSTATE23502 on
research_trial_discovery_runs.owner_user_id. Forced RLS hid the old records
from the schema role during backfill. The correction switches only that UPDATE
to the existing function-owner policy and restores the schema role before DDL;
no privilege, policy or frozen catalog change is needed. The initial regression
fixture had an invalid synthetic digest length; it was corrected to32 bytes
before the migration defect was reproduced. Empty-database acceptance had missed
this case. The corrected run (suffixd19dbf47c1d6) passed populated migration:
four old runs across two owners retain every original field with exact owner
backfill and zero automatic memberships. The SC3 fingerprint remains f8166d6d...;
all SC2/SC3 consumers and the complete private A/B/C17/failure/five-slot/image
HTTP flow passed. Three-file Ruff lint/format also passed; unchanged full local
suites were not rerun because actual material CI owns them. Four task containers
were stopped, with their synthetic databases/evidence retained.

Repair383dcf07c2998ca7e3db0efcbb5d1f5c8f21446e was delivered by native
feature/FF/main-only push. CI36677627098/job109765947730 passed complete backend,
Linux/win32 typing, Ruff and formal CLI; unchanged frontend/extension were
intentionally skipped and retain the successful complete f9fcf9d dispatch.
Compatible deployment dep-dauamb7f3r2c73fkp9ag was independently observed Live.

Fresh hidden-input preflight verified the SC2 catalog/revision and absence of
private membership/owner-column changes before the repaired migration began
September30 06:27:17.023031Z. This independently closes the earlier rollback
uncertainty. Canonical transactional migration then passed SC3 admission; a new
connection independently verified r4pa0030 at06:27:52.890001Z. Only afterward did
the operator transaction grant the three exact existing accounts. Independent
readback06:28:13.630047Z confirmed all three enabled, five slots/manual deletion,
no cumulative application limit, preserved timestamps/provider counters/spend,
23 retained discovery records with correct owners, and held/active zero. No
account was created, source allowance reset, or report body read or rewritten.
Credentials stayed in RAM and the helper had ended by06:30:19.5542826Z.

Render changed only the existing selector version to private-research-v2; its
trial/anchor owner bindings and ITAD key were preserved. Public signup was
independently observed false. Configuration deployment dep-dauao7vavr4c738e2qlg
from383dcf0 started at06:30:01.315080Z and became Live06:30:05Z. Private
membership removes the old user cutoff; the legacy joint_trial log mode is a
composition name, not a reintroduction of the A-only deadline. Compact final
handoff/ledger synchronization remains in progress.

## September30 bounded live verification and request diagnostics

The authorized A browser run found Vampire Crawlers through both Wikidata and
IGDB. Its first preparation failed with the old generic RESPONSE_UNAVAILABLE;
only an approximately2-second/no-transferred-byte browser timing survives, so
the cause is unconfirmed. One explicit retry returned200 in11.4 seconds, binding
IGDB/Wikidata/Steam store/reviews/ITAD and excluding unverified OpenCritic only.
One Generate request returned200 in16.6 seconds, saved a14-section PARTIAL report,
and changed capacity2/5 to3/5. The displayed34 facts/19 cited facts and five source
groups are bounded observations, not complete research-quality acceptance.
No second report was generated for this check.

The image's first request hit the frontend30-second deadline before headers.
A manual retry returned200 with40 observed chunks totaling434235 bytes, matching
Content-Length, but still displayed a generic failure. Its original body is
unavailable; complete transfer alone does not prove successful application read,
session release or validation. A third manual retry was briefly intercepted at
the response stage to inspect only byte length/signature and allowlisted headers,
then continued unchanged. It decoded as a1920-pixel-wide JPEG and displayed.
Interception was cleared afterward. At that point the second failure's cause
remained UNKNOWN; the later instrumented reproduction below supplies new evidence.

The user explicitly requested better backend logs and separate frontend network/
format errors. New content-free gml-http-v1 receipts record request start, finite
operation/stage, elapsed time, terminal status/outcome and observed disconnect.
A UUIDv4 request reference is shared with existing business-stage records and
response headers, including the safe500 handler. Malformed/duplicate references
are replaced. No body, URL/query, identity, credential or exception text is logged;
observation failure cannot alter authorization. response_sent means ASGI send
completion, not browser receipt. The frontend records fixed phase/reason/status/
deadline/check fields locally and displays a validated reference with distinct
timeout, network and invalid-response copy in English/Chinese. Research uncertainty
advises checking the library before retry; image/PDF/original downloads use the
same reasons. No new telemetry endpoint, storage, automatic retry or replay exists.
Image validators identify their exact failing check. The image client deadline
is now60 seconds; the provider acquisition20-second limit and all byte/privacy/
session guards remain. This addresses the observed early client cutoff, not the
unexplained second failure. No schema/configuration change is required.

Local regression initially passed83 frontend cases with four old-copy failures;
the corrected Steam handoff owning-file rerun passed34 without weakening its
no-replay assertions. Backend focus passed79 with one new diagnostic fixture
using an invalid StopReason; fixing the fixture to identity_conflict passed all
eight diagnostic cases. Changed Python Ruff/format and strict typing passed.
The subsequent download-owner regression passed55; frontend typecheck passed.
Complete offline/backend/platform typing/frontend/extension/build gates are
NOT RERUN locally - actual material CI owns them. No live providers were used by
tests. The offline UI fixture verified English/Chinese copy, keyboard focus and
no document overflow at observed320/390/640 CSS pixels. A byte-verified JPEG
screenshot remains outside Git. Real200% was not independently established;
no global typography/navigation/breakpoint trigger changed. The private fixture used synthetic data only; viewport overrides were restored.

Diagnostics material ec3c461b906d1274e64f23e1fd06c974d383f5c2 passed complete
CI36682103496/job109779604390:9624 backend/two existing skips,596-file typing
per platform,717 frontend,129 extension, both CLI paths and all required builds.
Render Auto-Deploy dep-daubfqff3r2c73flj3jg was Live with startup September30
07:20:15.504229Z and ends_at null. Readiness07:25:35.4568516Z was204/zero/no-store.
The new browser bundle retained3/5 and reproduced image200/434235 with a visible
invalid_response/reference. Matching server records completed all visual stages,
response_sent200 in1384ms. One explicit retry captured check=image_expiry,
phase=validating_response, elapsed8154ms, matching request/response UUIDs.
Response Date07:26:51 GMT and expiry08:26:50Z give3599 seconds. Request wall
timestamp plus elapsed put client validation near07:26:49.405Z, making the old
local-clock comparison approximately3600.595 seconds and falsely over one hour.
This establishes the reproduced failure's cause, without restoring the original
second-response diagnostic. Delayed retry success is consistent with this defect,
not independent causal proof.

The correction validates expiry against the authenticated response Date and
uses a monotonic deadline, conservatively subtracting one second of Date precision
and the full request elapsed time. Display checks it after session confirmation;
Blob cleanup uses the same deadline. Local wall-clock skew/adjustment cannot
extend it. Missing/malformed/expired/overlong server time still refuses.
Fixed browser diagnostics now serialize to JSON so console exports retain the
check instead of an opaque Object. No server/schema/permission/retention changes.

A regression first reproduced three old-code failures (local time2 seconds
behind, one hour behind/ahead). Corrected initial focus passed50 with one old
fixture resetting performance.now during an in-flight request. The fixture now
fakes only its intended Date/timer APIs and supplies response-time Date, retaining
expiry/revocation/no-replay assertions. Corrected two-file rerun passed27; initial
cache/diagnostic files passed25. Frontend typecheck passed. Complete corrected CI36684557190/job109787305862
passed on28c44ed4deaf230f4a64fe5e66a2cff45b1461b6:9624 backend/two existing
skips,596-file Linux/win32 typing,726 frontend,129 extension, both offline CLI
paths and every required build/loader step. Full local suites were not duplicated.

Normal Auto-Deploy dep-daubs5ou01pc7389pft0 from28c44ed was observed Live with
September30 07:46:54.726620Z startup, ends_at null. Readiness07:48:29.4840051Z
returned204/zero/no-store. Reload loaded the new index-CznVenXc bundle, preserved
A and capacity3/5, then made one automatic presentation request on the same saved
Vampire report. It returned200/434235/image-jpeg; Date07:48:17 GMT and expiry
08:48:16Z were accepted. The unchanged artwork decoded to1920x1080 and displayed
without a manual retry or transport diagnostic. Its request/response reference
matched all five server start/stage/end records, finishing200/response_sent in
1510ms with no observed disconnect. Screenshot bytes were inspected as JPEG and
saved only in the external private evidence directory. No new report, PDF or
model generation was used for this final check. The report tab remains open for
the author. This closes the reproduced image clock-skew defect and its bounded
diagnostic workflow, not general research quality or historical unknowns.

## September30 selected product types and FF7 Remake

Status: implementation, complete material CI, automatic deployment and bounded
FF7 Remake selection/generation/save/reopen acceptance passed.
This follow-up starts from 53a472bb59afdc99dda450c2fe27b8e2f92ae8c9.

The author's Final Fantasy VII Remake search completed with five records from
each identity provider. Selecting canonical IGDB11169/Q20155152 then failed:
the correlated September30 07:49:58.570129Z preparation request reached
phase=scope/reason=identity_conflict at07:49:59.733673Z and returned503 in1164ms.
The chosen entity was a remake. Scope construction, report projection and the
inherited IGDB critic collector each enforced a Main Game-only boundary. Search
discovery was successful; the UI's unconditional supported=Yes and generic
service-unavailable response hid the actual unsupported-type decision.

The user explicitly approved remakes, remasters, ports, expanded games, standalone
expansions, and separately identified DLCs, expansions, episodes and editions.
For private access only, their exact IGDB ID and selected type/edition are fixed
in the immutable scope and revalidated against fresh collection. A Main Game
with explicit version metadata is an edition of its own selected ID; a parent
relation never replaces that ID. Missing or changed extended-type metadata
cannot pass as the selected product. Bundles/packs remain searchable/inspectable
without report preparation; mods, updates, seasons and forks are not added.
This supersedes only the private path's main/base-game-only admission boundary.
Legacy trial/standalone critic defaults, identity mismatch checks, source-use
permissions, explicit generation, five slots and retained original bytes remain.

The official [IGDB game documentation](https://api-docs.igdb.com/#game), read
September30, separates game_type from parent_game/version_parent/version_title.
These relationships describe other games; they are not authority to collect
their evidence. Fresh Store identity failure on a selected derivative excludes
that Store and its dependent Reviews/ITAD/OpenCritic bindings before dispatch,
plus Wikidata only when its binding depends on that same Steam edge. Independently
bound Wikidata and substantive IGDB evidence remain usable. Ordinary source
failures retain the previously approved isolation behavior.

The frontend says pending verification for eligible records and explains
unsupported types while preserving raw-record inspection. Unsupported selection
now returns409/selection_not_supported; a genuine main identity mismatch returns
409/source_identity_mismatch. Correlated scope diagnostics optionally identify
game_type or edition_context without recording title, provider payload or secrets.
The existing SC3/r4pa0030 JSON scope storage needs no migration; no credentials
or production database changes are part of this correction. Additive report
schema enums are regenerated; old scopes and originals remain readable.

Local verification: focused preparation/collector/policy/observation regression
passed68; the first complete synthetic product/source-failure/export group
passed64; the final product/source-failure group passed56 after adding the
Steam-dependent Wikidata exclusion. Actual collectors, immutable JSON roundtrip,
own-ID/edition preservation, auxiliary no-dispatch and substantive-only generation
were exercised with synthetic HTTP/model transports. Changed13 Python files
passed Ruff/format and focused strict mypy. Frontend typecheck passed after
correcting a new fixture's named-reference key. Initial frontend focus passed31
with six new inspection assertions incorrectly expecting an undisplayed parent
title; correction asserts the visible original ID/type, and all16 owning tests
passed. The unchanged provider-status/report-schema files had already passed21.
Full backend, Linux/win32 typing, frontend/extension/build and offline CLI gates
are NOT RERUN locally - the actual material CI owns them.

Chrome synthetic browser acceptance used the actual workspace and theme at
320/390/640 CSS pixels; document widths305/375/625 had no horizontal overflow.
Keyboard search moved focus to results, bundle selection was disabled, Enter
expanded original records, remake selection remained enabled, and the finite
Chinese unsupported error remained readable with focus on its trigger.
Console warnings/errors were empty for the accepted fixture. The external
fixture's initial Windows ESM path, resolver-order and missing-theme setup
failures were corrected before acceptance; they are not product passes.
The loopback fixture made no provider/model calls, was stopped afterward, and
its viewport override was reset. The retained screenshot is byte-verified JPEG
outside Git. Real200% was not independently verified; no conditional zoom trigger,
new dialog, global typography or breakpoint changed. Task-PG was not rerun:
no DDL, database command or privilege boundary changed. These checks do not close
wider live quality, Release or previously failed/unrun gates.

Complete material CI36690042091/job109804822003 passed on
ad36d9d592e26c7a7281b5b37a1749ebc4ed8a02 (tree5c735ddf4ae084547e02417c4a03f5cb72bdeea7,
parent53a472b):9675 backend/two existing skips,599-file Linux/win32 strict typing,
742 frontend/61 files,129 extension, both offline CLI paths and all required
build/loader steps. No failed material CI or rerun was needed for this correction.

Normal Render Auto-Deploy dep-dauclljbc2fs73cg0ovg became Live fromad36d9d;
startup September30 08:41:05.599598Z retained ends_at null. Independent
readiness08:42:28.8212937Z was204/zero/no-store. The browser loaded
index-wNWhh30A. After the author restored A's idle-expired login, one FF7 Remake
search and one selection returned200. Canonical11169/Q20155152 was verified;
the preparation page enabled Generate with IGDB/Wikidata bound and four missing
bindings explicitly shown. This closes the original selection503.

One explicit Generate request completed200/response_sent at08:44:01.291739Z
in15351ms with no observed disconnect. Its browser response reference matched
server start, extraction/synthesis settlement and finish records. It saved
report-4e32e97fc2d3, PARTIAL,14 sections,16 retained facts/nine cited facts, with
IGDB complete and Wikidata partial; Steam Store/Reviews, OpenCritic and ITAD were
excluded as binding_absent. A's capacity increased3/5 to4/5. The library reopened
that same report through the read-only route, and its automatic presentation
image decoded1920x1080. No second generation or PDF download was used. Its
byte-verified JPEG screenshot stays outside Git and the report tab is retained
for the author. Other newly admitted types have synthetic coverage, not a claim
of individual live acceptance or guaranteed supplier coverage. Neon stayed on
SC3/r4pa0030 without a new migration, credential input or policy change.

## September30 verified Steam editions and independent critic bindings

Status: implementation, applicable material CI and Render adoption observed;
Remake/Intergrade preparation and corrected Remake six-stream generation/save/
reopen passed. The first result-validation failure did not recur; its exact cause
remains unknown, with finite diagnostics added. Starting authority was
ad36d9d592e26c7a7281b5b37a1749ebc4ed8a02.

The author separately approved a single Steam product containing one base game
plus its own DLC, then approved associating a verified Steam release edition
beside the selected main game. This supersedes only the preceding blanket
private bundle exclusion and same-IGDB-product-only Steam association. The main
IGDB ID/title stay fixed; no parent ID replaces them. Multi-game collections
remain inspection-only. Account admission, source-use permissions, explicit
generation, five saved slots, manual retention and legacy defaults are unchanged.

The rule is generic, without FF7 IDs or title exceptions. A fresh exact IGDB
read may expose at most four related bundles; only one eligible Steam candidate
is accepted. A bounded reverse-membership read must prove exactly one base
product and one to four additions, all with that base as their explicit parent.
Duplicate IDs, overflow, foreign parents, nested products, unsupported types and
ambiguous Steam mappings fail the proof. Missing or ordinary failed auxiliary
discovery preserves the verified main game and records missing source coverage.
Uncertain cleanup and account/session failures remain hard stops.

The immutable optional steam_edition descriptor retains the edition ID/title,
Steam AppID and exact composition references. Steam Store/Reviews and ITAD use
that verified product; collection and both export readers revalidate the scope.
Preparation and deterministic section notes label its edition before generation
and in saved reports, including synthesis input and browser Store supplements.
Price descriptions now say selected Windows product instead of asserting every
item is a base game. Existing originals omit the new absent field and keep their
canonical bytes; the frontend schema guard accepts that historical omission.

The main game's own OpenCritic binding can instead use verified Wikidata P2864
with the exact Wikidata-to-main-IGDB edge. Preferred/normal rank and distinct
canonical numeric IDs are checked; deprecated/qualified/malformed or conflicting
claims cannot authorize collection. The collector still verifies the exact
OpenCritic ID and selected-game title, and rejects explicitly incompatible types.
A Steam edition does not substitute its critic entry. A Store conflict cannot
remove an independently established main-game critic binding.

Official IGDB game documentation and Wikidata/Steam/OpenCritic public identity
pages were read September30. FF7 Remake is IGDB11169/Q20155152/OC8586; the public
Steam1462040 product is Intergrade. This is discovery context, not fresh live
acceptance of the new collector. The rule does not guarantee complete upstream
relationships or coverage for every game.

Focused local acceptance included 74 bundle-related checks, 86 source/private
identity checks, 67 consumer/export/product/failure checks, corrected seven
preparation scenarios and the final affected frontend31. The earlier corrected
six-file frontend group passed87. Changed26 Python files passed Ruff/format,
focused strict mypy passed12 roots and frontend typecheck passed. Synthetic
transports exercise real service ownership, cleanup, independent critic evidence,
edition ID/title attribution, old canonical exports and long titles. No live
provider/model call is part of these offline tests.

Retained local failures: preparation fixtures initially omitted required slugs;
one consumer assertion used the wrong projection field; one test expected a
generic reason instead of invalid_upstream_response. Each owning focused rerun
passed after correction. The frontend's new optional field first broke old-scope
validation; its explicit optional-field rule was corrected and the87-test group
passed. Initial strict typing and line-format failures were corrected. No failed
assertion, source-identity check, worker count or retry policy was weakened.

Chrome acceptance used the actual preparation/report components with invented
data at320/390/640 CSS pixels (document widths305/375/625, no horizontal overflow).
Keyboard Enter opened the report and the Pricing link focused its named section;
Chinese edition/price notes remained readable. Two temporary probe hot-update
createRoot warnings were retained; a clean reload emitted no new warning.
One attempted read-only Performance API check was unavailable in the browser
sandbox; no network-inspection pass is claimed from it. The synthetic fixture
contained no provider/model transport. The JPEG screenshot is outside Git,
viewport restored, server stopped and temporary entry files removed.
Real200% was not independently verified; no new dialog/global typography/
breakpoint conditional trigger was introduced. No native PDF/download gate
was claimed. Full backend, Linux/win32 typing, frontend/extension/build and CLI
suites are NOT RERUN locally; actual material CI owns them. Task-PG was not rerun:
static inspection found no DDL, privilege or database command change, and the
existing SC3/r4pa0030 JSON object storage admits this optional scope descriptor.

Initial material CI36701129286/job109840563995 on97134ad failed full610-file
mypy: bff_private_identity inferred a zero/one-element tuple before appending the
independent critic binding. Ruff passed; all later runtime gates were skipped.
The variable now explicitly uses tuple[JointBinding, ...]; focused direct-file
mypy and Ruff/format passed. This is a typing correction, not an assertion change.

Corrected backend-only push CI36701572078/job109841989105 on769f07e passed:
9725 backend/two existing skips,610-file Linux/win32 typing and both offline
CLI paths. Frontend/extension were deliberately skipped by push classification.
The same-SHA complete dispatch36701766141/job109844022673 passed backend/typing
but failed one frontend focus assertion after757 passes. The old regeneration
test observed a rendered result before the production double-animation-frame
focus transfer; it now waits for the same focus assertion on the cached heading.
No product focus behavior, asserted target, timeout, worker or retry changed.
The owning six tests passed locally. This is not recorded as a new full-suite
pass; subsequent applicable CI still owns delivery acceptance.

The author also explicitly requested clearing A before real testing. Normal
owner-scoped deletion and refreshed0/5 evidence are recorded once in
[custody](custody.md#september30-account-a-report-cleanup). Downloaded PDFs,
other accounts and independent custody objects were not included in that deletion.

Complete corrected material CI36703280028/job109847485728 on5ab4dce passed:
9725 backend/two existing skips,610-file Linux/win32 typing,758 frontend/62 files,
129 extension/14 files, both network-guarded offline CLI paths and all required
build/loader gates. Render Auto-Deploy dep-daueg7ivcj2c73eq5uo0 adopted5ab4dce;
startup September30 10:46:04.882007Z retained ends_at null, and independent
13:56:52.2331404Z readiness returned204/zero/no-store.

After the author's fresh A login, capacity was independently0/5. One exact
Remake search and selection returned200. The actual preparation body retained
main11169 and verified edition144024/Steam1462040, with base11169 and own
addon144037/parent11169 composition references. All six streams bound, no
binding exclusion,12 preparation source requests. Separately searching and
selecting Intergrade passed its one-base/own-addition bundle admission and
enabled Generate; its own unverified critic binding was excluded. No Intergrade
generation was used.

One Remake Generate returned503/report_result_unavailable at13:57:56.404483Z,
elapsed16375ms, request3b4ee68b-4e30-4026-bb68-4cf061aeb127. Browser and server
references match, response_sent/disconnect false. Extraction settlement was
observed; synthesis/publication success was not. No new report was displayed.
The previous receipts did not identify the failed validation rule. A bounded
diagnostic follow-up adds fixed validation-phase/kind/reason labels to the
existing request reference; raw exception text, model/source content and field
locations never enter its output. It changes no publication assertion or retry.
Focused13 diagnostics and125 HTTP tests, two-root typing and Ruff/format passed;
initial formatting feedback is retained. A preflight initially used the wrong
distribution name, then the declared editable distribution passed without
environment changes. One edit-helper import postcondition failed; immediate
diff/readback verified the intended import. A later append precondition stopped
without writing; a unique closing-line replacement then completed the record.

Diagnostic material6e03f57 passed CI36726460193/job109924475316:9730 backend
checks/two existing skips,611-file Linux/win32 typing and two network-guarded
zero-provider offline CLI paths. Frontend/extension were intentionally skipped
for this backend-only push; the earlier5ab4dce full acceptance remains distinct.
Render dep-dauhh97f3r2c73evc870 adopted6e03f57, startup14:13:07.171580Z with
ends_at null;14:13:59.0185717Z readiness was204/zero/no-store.

The authorized retry saved report-0dae78376b0c at14:15:17.145123Z,200/16403ms,
request28c8673e-864d-4019-884f-1bdcf32c65ed, response_sent/disconnect false.
The canonical JSON displayed in the report UI retained main11169, own critic8586
and edition144024/Steam1462040. IGDB, Wikidata and OpenCritic were acquired;
Store was identity_conflict and dependent Reviews/ITAD were excluded with zero
requests. Capacity became1/5; the new partial report was retained. Automatic
image display returned200. The original result-validation failure did not recur;
its exact cause remains unproven, and the diagnostic change is not a claimed
validation repair. CDP retrieval of the successful Generate body returned no
resource; visible canonical JSON, UI and matching server logs supplied the later
evidence, not a reconstructed original response receipt.

The remaining Store exclusion was reproduced offline: provider title casing
Final Fantasy VII Remake Intergrade versus the official Steam page's uppercase
spelling failed the lower HTML parser before the joint projection's existing
case-insensitive comparison. The correction opts joint direct/C17 paths into
casefold title comparison only, preserving observed spelling and legacy defaults.
Wrong AppID, another edition/sequel, punctuation, accents and ambiguous titles
remain rejected. No ID inference, title-only relationship or assertion bypass
was added. The official Store1462040 page was inspected September30.

Before correction, the owning edition consumer group had two passes/two failures
(uppercase direct collection and capsule). The capsule trace also exposed an
existing frozen-exception/context-manager wrapper error; that unrelated wrapper
was not changed. Corrected edition/product/contract/supplement tests passed118;
additional joint collectors, source matrix, HTML harness and nine capitalization
boundary checks passed168. Six changed Python files passed Ruff/format. Focused
mypy initially lacked sibling test roots, then a guessed unit-test path was absent;
actual integration paths were resolved and nine-root strict mypy passed. A new-file readback print
hit the terminal GBK encoding after a successful UTF-8 write; independent readback
verified bytes. Import-order/line-length feedback was corrected without assertion
changes. Full backend/typing/CLI remain CI-owned; frontend, native PDF and real200%
are not rerun for this backend-only correction. At that checkpoint, corrected
live acquisition was pending; subsequent bounded evidence follows.

Corrected material2a4451aecf98a25d7ed7d1e03accafbcecea2eb3 (tree
b331fc7a7d1c2bb572aea7aa6c99f1e3b1738292, parent6e03f57) passed actual
CI36729158570/job109933826269:9741 backend/two existing skips,612-file strict
Linux/win32 typing, Ruff/format, both zero-provider/network-guarded CLI paths and
required-step validation. Frontend/extension were intentionally skipped for this
backend-only correction. Native feature/FF/main-only delivery and fresh native
fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote plus connector agreed.
Render Auto-Deploy dep-dauhr6uq1p3s738lakv0 adopted2a4451a; startup
September30 14:34:21.043674Z retained ends_at null, Live was14:34:30Z and
14:34:39.5411540Z readiness returned204/zero/no-store.

Fresh A search and preparation returned200, references
bf65fb93-cc00-445f-a895-acf1c65b0f3d and ea4cbb23-9a00-4525-b7c7-684e595f656f.
The actual Generate request2cf69e56-053e-4d36-beb8-376209ca7e01 finished
14:37:20.846104Z,200/21038ms, response_sent/disconnect false. Extraction and
synthesis settled. Report-f0686e50c977 was saved14:37:20.607197Z with14 sections,
46 facts and30 claims. All six streams were acquired, zero streams excluded:
IGDB/Store complete; Wikidata/Reviews/OpenCritic/ITAD partial within their saved
limits. Steam retained16 of80 sampled reviews; criticism retained10 entries
from40 received; ITAD retained one dated Steam offer in the selected US/USD scope.
The own Remake critic8586 remains bound to main11169; Store/Reviews/ITAD remain
explicitly attributed to verified Intergrade144024/Steam1462040. No claim that
all coverage is complete or that a dated offer is a current checkout guarantee.

A's library now holds2/5 new test reports, including the earlier partial result;
the author-requested four old reports remain deleted. The exact new report was
reopened from its ID-labelled library card. Its displayed canonical JSON compared
identically to the generated display; all six acquired/zero excluded outcomes
persisted. Image release returned200 and decoded1920x1080. Browser diagnostic
loadingFailed/ERR_ABORTED events also followed the successful streamed research
and image responses; delivered report/image and matching server receipts are
explicitly observed, so these events are not silently labelled failed generation.
No original Generate byte/hash receipt, PDF download or new real200% acceptance
is claimed. Network diagnostics were disabled and the report tab retained.

Git-external proof remake-six-streams-success.jpg is JPEG58735 bytes,
SHA25675418b9d8ab192b31a8131e2f1a56a4f9250eea1b7f0bb921c40356dece6017e;
its source-coverage view was inspected after reopening. The earlier failure
screenshot is JPEG55611 bytes, SHA256
c56537b2db4e847a0cd5b9e335580f44fb23a72ce93adb5cb8c0da8068ebccfb.
These screenshots add no report/source originals or expanded custody deadline.
No additional Neon migration, credentials, account grants, signup, tag or Release.

## September30 multiple-game source-binding check

Implementation/evidence follow-up on pushed main c91335f9b8e967b1259cc9ff5287b2da8c6363d2.
The author requested more real games, careful Hades II exclusion diagnosis, then
code optimization. This supplements the preceding private-access slice; account,
five-slot/manual-retention, source-use, schema, public and Release limits remain.

Before this correction, A saved/reopened Hades II report-ae591c4c02d8 with14 sections,
35 facts/32 claims, five acquired streams and OpenCritic binding_unverified.
Preparation request ab971c9c-acef-453d-9fa1-2bc14749541f has the Render
14:48:37.598235Z opencritic_rejected/detail/type/null receipt. The exact Wiki
Q115641620/IGDB228525/Steam1145350/OpenCritic16683 chain exists, but both private
preparation and Wiki binding code skipped critic discovery when Steam was present.
Generation86cd1cef-d4b7-45b8-ac58-1a02c76b5fc0 returned200. Saved canonical display
matched its reopened display and its image decoded1920x1080.

Persona 5 Royal report-01327dcca478 also saved/reopened unchanged (14 sections,
23 facts/32 claims). Request ada44d5b-dc2a-4802-b78a-814f34387c78 returned200 at
14:53:39.050697Z. Wiki/Reviews/ITAD were acquired; IGDB and Store reported
invalid_upstream_response, OC binding_unverified. Existing logs lack their exact
parser checks: these two causes remain unresolved. A separate bounded local
Store request returned an age gate, not the production parse error; it did not
follow redirects or automate verification and cannot explain the earlier result.
DLC Elden Ring: Shadow of the Erdtree was searched/prepared but not generated:
Wiki/ITAD identity conflicts and OC unverified remain to investigate. A holds4/5
reports. Earlier deletion authority covered four old reports only; these newly
created reports have not been deleted.

Private preparation now checks the selected game's unique unqualified Wiki critic
cross-ID whether or not it has Steam. Only a verified IGDB/Wiki/OC chain suppresses
redundant title discovery; the existing critic collector still validates supplied
detail IDs, title, Steam identity and type. Independent successful binding clears
an enrichment-only failure; two failed alternatives retain one exclusion. No
per-game table, broader identity equivalence, provider request retries or relaxed
text/byte/receipt bounds were introduced.

Source-local collection failures now emit request-correlated finite source/phase/
reason plus a code-owned component and line number. Exception messages, original
payloads, URLs, filenames, frame locals and credentials are never serialized.
Unknown frames remain unknown; cause/context traversal is bounded and cycle-safe.
This diagnostic adds no report schema or data-retention change.

Local verification: current-worktree editable Python/Setup/sibling dependency
preflight passed; external GUID temp root proved writable/outside all worktrees.
Initial95 focused cases had one test-fixture failure because the collection fake
did not implement discovery search; a scoped synthetic search response fixed it.
The subsequent96 focused cases passed; two additional enrichment-fallback cases
passed in the seven-case focused file. Initial lint/format feedback and three
focused mypy annotation errors were retained and corrected. Final nine-file
Ruff/format and nine-root strict mypy passed; actual material CI, deployment and
real retest are pending at this checkpoint. Full backend,
Linux/win32 typing and offline CLI are CI-owned; frontend/extension, native PDF,
real200% and new original-response byte/hash capture are NOT RERUN for this
backend-only slice. Required entry review found sample_report moved to
guides/legacy; affected source documentation and this primary record own details.


### Follow-up evidence and selected-type correction

At f8420893bbad4abc07549be0421ace73de846fed, CI36734933520/job109954037855 passed:
9756 tests,2 skipped, complete Linux/win32 typing, Ruff/format and both offline CLI
paths (zero provider calls). Render dep-dauigms9v7es73bn79fg became live at
2026-09-30T15:20:11Z; startup15:20:08.515157Z retained no private deadline.

The author explicitly confirmed deleting exactly report-ae591c4c02d8,
report-01327dcca478 and report-0dae78376b0c, keeping report-f0686e50c977. All three
were deleted through account A's library and1/5 was verified. This authorization
does not cover later test reports. Hades II then generated report-a15ef8e97153:
request bad2172a-5ecf-4c4d-84fc-4db82cb932d6 returned200,14 sections,47 facts,
41 claims and six acquired streams. Its own OC16683 supplied40 received/10 retained
entries and12 metric/excerpt facts; absent type remains disclosed. Reopened canonical
display matched generated display. Original-response byte/hash capture was not run.

Persona report-8abcb360e46c/request cceacd0c-a776-433c-a273-b85468590980 returned200
at15:24:42.122590Z (26605ms, not disconnected). Wiki/Reviews/OC/ITAD were acquired.
IGDB rejected an array at igdb_game_profile:337; Store failed at stream entry
steam_store_transport:148 before HTML parsing. These locations do not yet establish
which array or transport guard failed. A now holds3/5, including retained Remake.

Source review found ordinary-game auxiliary checks inconsistent with the already
approved derivative scope. Exact selected add-ons now admit Wiki Q209163/Q1066707
entities, compatible OpenCritic types and ITAD dlc products; base/non-game conflicts,
wrong IDs and packages remain excluded. Synthetic collection, saved export integrity
and selected-product price wording are covered. Finite diagnostics now preserve up
to12 code-owned locations across at most8 cause/context links, including joint
transport, without raw messages/paths/payloads. This has no schema/Neon migration.

Focused feedback:39 new selected-type cases plus source regressions passed in
125-case and157-case selections; final47-case changed-test rerun passed. The initial
39-case run stopped at a synthetic-key fixture mismatch (37 passed); the fixture
now uses its declared key. Focused mypy initially lacked unit/integration module
roots and two direct fixture imports; corrected11-root typing passed. Ruff/format
feedback was corrected, final11-file formatting passed. Two exact-edit insertion
postconditions failed after intended bytes were written; immediate read-back
confirmed those insertions and no unintended bytes before continuing edits.
Complete backend/typing/CLI remain owned by the new material CI. No frontend,
extension, native PDF or real200% changes; these checks are NOT RERUN. Further
Persona root-cause and DLC live acceptance still require the corrected deployment.

CI36738513355/job109966431583 for8d7caa3 failed3 old selected-product fixture
expectations (9793 passed,2 skipped;231.98s). DLC/expansion/episode fixtures still
labelled critic details BASE. Their declared fixture metadata now matches selection;
all original assertions remain. Four explicit incompatible-type rejection cases were
added. Initial new test invocation supplied one extra positional argument; corrected
62-case rerun passed. Test-only focused typing initially omitted src from its module
roots; corrected explicit src/unit/integration roots passed. Runtime bytes are unchanged
from8d7caa3; complete CI was required again for the corrected test material.

Corrected150e235f8e0d487faefffed0549ff4922940098f passed CI36739645060/
job109970366175:9800 tests,2 skipped,615-file Linux/win32 typing, Ruff/format and
canonical offline CLI. Render dep-dauj1tivcj2c73f0ocv0 became Live; startup was
2026-09-30T15:56:52.277122Z. Persona report-8abcb360e46c was reopened with identical
canonical display. Two subsequent Persona generations returned503 before source
events: bd56803a-5d0b-4d28-9618-a55033013ded at15:57:57.267701Z (310ms), then
31d7392f-1384-4f76-96b2-37d15dbd0823 after fresh preparation. Neither saved a report;
A remains3/5. Their exact pre-collection reason is unknown at this checkpoint.
The HTTP boundary now records finite JointStop reasons and code-owned locations
for handled failures, including manifest/admission paths; original response codes,
authorization and exception privacy remain. Focused24 and four-root typing passed.

The author's Hades II coverage question was checked against saved report-a15ef8e97153:
all six streams acquired. Partial Wiki reflects8 qualifier/reference omissions;
Reviews received80/retained16; OC lists146 supplier reviews, received40/retained10
entries plus2 metric facts, and lacks type; ITAD has one Steam offer/no omissions,
so its two-shop completeness rule returns partial. Competitor/recent/opportunity
sections have zero supported claims. These are preserved scope/implementation gaps,
not provider outages. The Chinese acquired-partial label now says “已采集，覆盖有限”;
missing/excluded labels and immutable report evidence are unchanged. JSON/catalog
validation passed. This is one translation change, with no React layout/interaction
or typography change; full frontend acceptance is CI-owned, native200% is not a
mandatory trigger; no new local Vitest run or duplicated complete backend suite.

At f25620e37e650c7526fbd909d6afd25dde082913, CI36741539863/job109976892290 passed
9803 backend/two skips,616-file Linux/win32 typing,758 frontend/62 files,129 extension/
14 files, offline CLI and protected builds/loader. Render dep-daujaijrjlhs73d09sv0
started16:15:54.467644Z and became Live16:15:56Z. DLC preparation on150e235 recovered
Wiki and OpenCritic; ITAD still reports identity_conflict (exact failing field unknown).

Fresh browser reload onf25620e exposed report-list503, including
151cfb92-b0d7-4d7e-805c-09cc3e5b8199; search and preparation remain200, and Generate
is correctly disabled while capacity is unknown. Earlier Persona reopening used
existing browser state and did not independently prove a new server read. Inspection
found the derivative price-label correction changed deterministic rendering for old
immutable reports; list_active validates every active export, and generation checks
that list before collecting. A synthetic old-price-label export reproduced exactly
"Joint Markdown differs from its evidence render." The narrow compatibility reader
now verifies the entire current or prior price-wording render without rewriting
stored bytes; nine derivative classes and three tamper cases are covered. Focused89
passed, and final12 passed with publication validation. An added publication fixture
initially used wrong synthetic run/manifest IDs, then used the fixture's exact IDs.
Focused mypy first lacked explicit module roots, then required direct fixture imports;
corrected five-root typing and two-file Ruff/format passed. Production recovery is
pending that correction's material CI/deployment at that checkpoint.

a85bae4fbabe4c66a27afce1c76ad3dbf9ee11c2 passed CI36743991903/job109985381379:
9815 tests/two skips,617-file Linux/win32 typing, Ruff/format and offline CLI;
frontend/extension were backend-scope skips, with f25620e's full acceptance retained.
Render dep-daujii3rjlhs73d0mrl0 started16:32:23.137067Z/Live16:32:28Z. Fresh report-list
f4836799-85f3-4542-b845-b910fbcc2997 returned200 and3/5. Persona then generated
report-40ba384d25d5/request3dce07c3-334d-42bd-b9a7-64eaddd00624,200 at16:34:27.525838Z,
20085ms,35 facts/four acquired streams; A now4/5. This closes the library/generation
compatibility regression without migration/deletion. Existing report-8abcb360e46c's
retained expanded_game descriptor and historical price wording independently match it.

Its finer source trace identifies the IGDB external_games array check
(igdb_critic_identity:52 -> igdb_game_profile:337), not release dates; Store stops
at joint_transport:129, the Content-Encoding check before collector status handling.
The actual received array count and HTTP status are not captured. Joint external-ID
receive bound now matches identity preparation's64 (legacy32 unchanged), checks every
entry and rejects65/late conflicting Steam IDs. Store3xx responses now reach existing
Location/age-gate classification without reading/following the body; compressed200
still rejects. Preparation exclusions also emit finite source/code-location receipts;
ITAD ID/AppID/type/title checks now have distinct locations without provider values.
Focused52 then46 passed; eight-root typing/Ruff/format passed after scoped line-wrap
corrections. Runtime659cfad passed actual CI36745821204/job109991633994:
9823 tests/two skips,618-file Linux/win32 typing, Ruff/format and offline CLI.
Frontend/extension were intentional backend-scope skips. Render
dep-daujpjnf3r2c7380m7f0 became Live on659cfad; startup16:47:24.625731Z was read
independently. No schema, source-use or Neon migration changed. Persona's
post659cfad generation remains unrun because the final slot is reserved below.

One fresh DLC search/preparation on that runtime returned200
(request1c1c751d-2d97-4844-9849-c923602a5ec1). IGDB/Wikidata/Store/Reviews/OpenCritic
were available; ITAD remained excluded. The17:04:17.696949Z finite diagnostic
located the failure at itad_prices:242, detail-title comparison, after exact
catalog ID, Steam AppID and product type passed. The actual differing API title
was not logged/read, so punctuation versus another mismatch is not yet proven.
No DLC generation or extra saved report occurred at that checkpoint.

The author explicitly requested the remaining DLC price repair. September30 ITAD
[public detail](https://isthereanydeal.com/game/elden-ring-shadow-of-the-erdtree/info/)
uses the same expansion name without the selected IGDB title's colon. The code
previously normalized only NFC/case, so this formatting difference is rejected.
The correction folds colon separators and whitespace only, after the existing
exact catalog ID/AppID/type guards. Every word, number and other symbol remains;
no fuzzy search, base-game substitution, edition stripping or package admission.
The original supplier title stays in the snapshot. Both lookup and detail titles
receive the same check; expected UUID and prices UUID remain exact.

Local90 tests passed (ITAD transport, new typography/binding cases, finite
diagnostics); two-root focused typing/Ruff/format passed. New synthetic fixtures
cover both title stages, whitespace/NBSP, main-game/edition/sequel/soundtrack
conflicts, wrong AppID/UUID and package rejection. Complete backend/platform
typing/CLI acceptance belongs to the new material CI; live DLC prepare acceptance
completed on452169a39f3a3f32a23a3c558f7c733e31852862 (tree
5fbe5b40af0f634cc6aac17fe6ff95caee37ba5b, parent30d8f58). CI36750459364/
job110007443297 passed9859 backend/two skips,622-file Linux/win32 typing,
Ruff/format and offline CLI; unchanged frontend/extension were intentional skips.
Render dep-daukap5g1s2s73cl2pg0 became Live, startup17:24:13.367797Z.
Fresh same-DLC preparation request8d46e87c-fe70-4c3a-a363-f92493fe18bd returned200;
all six streams, including ITAD, were matched without the prior price exclusion.
This proves the prior title-format rejection is resolved in preparation (which
performs lookup/info/prices), not a newly saved DLC report. No DLC generation
was attempted because A's remaining slot is reserved for Hades II. The private
screenshot dlc-itad-binding-fixed.jpg is outside Git.

The author's additional Wikidata-field request now has its own
[bounded context implementation record](wikidata-statement-context.md), which owns
its implementation, compatibility and acceptance. It does not create absent
OpenCritic metadata or imply competitor/news/risk research.
