# Phase 6G — R4: Explicit Saved-Parent Reauthorization for ITAD Same-Scope Child and Bounded Offline/PostgreSQL Acceptance

Subsequent [bounded live child evidence](../sources/phase_6g_r4_live_itad_child.md) records
one actual generation1 child, original/parent/settlement/closure verification and
a missing original capture observation (PARTIAL evidence acceptance). It does not
rewrite this synthetic slice or grant another live attempt; current next scope
and delivery are in handoff.

## Authority and boundary

The author approved this implementation, bounded synthetic acceptance and direct
fast-forward/main-only delivery. Starting pushed main was
d9a7be210b51de9f9ce83c1bf3012d975e2d6572, tree
795e433373220208c53b8533161ae93bcdec530c, parent
9c67f3621042222da42c5ce0f92c499ec3379e04. Work started
2026-09-20T10:27:54Z. Material CI and delivery are recorded in
[handoff](../../../PROJECT_HANDOFF.md), without recursively recording this file's SHA.

The separately accepted personal runtime remains the archived
1b5bdb20275023ba135815865821e3618a453c71, tree
de20008b4580366ccd013911b3a6956c628e2421, parent
d95f6f3b1afd9bfee6d79ced1c3d48e8f452f9a5. This slice makes no new live request,
credential/configuration change, production SQL, deployment/restart/wakeup,
real report read/download/delete or custody disposition. Normal material-push CI
and its existing checksPass auto-deploy are authorized side effects; neither
activates research or a saved-parent grant.

## Actual prerequisite and implementation

The old path admits only a root confirmed by the current resource graph and
owner/session/window receipt. A synthetic root published through the real BFF,
followed by resource closure and a later window, remains readable but cannot
create an intent without new authorization; an old intent also fails. Stored
metadata/lineage2 alone never reconstructs a receipt. The earlier live record's
"next child" remains its historical recommendation, not prior child acceptance.

The strict finite ITAD JSON configuration now optionally contains exactly:
report_id, scope_sha256, json_sha256 and markdown_sha256 under saved_parent.
The report ID is report- plus twelve lowercase hexadecimal characters; hashes
are canonical lowercase SHA-256. Null, partial objects, extra keys, wrong types,
duplicate keys and oversized/deep input fail closed. The grant is not exposed as
public configuration, URL parameters, log payloads or model inputs. Closed-mode priority
and existing byte/depth/node budgets are unchanged.

The author must obtain the regeneration scope hash from a verified detail; an
artifact/projection hash cannot substitute. All existing owner, finite window,
IGDB/Steam/revision, English, Windows base-game, US, Steam61/GOG35, vouchers=false
and cost/source profile gates remain. Other source profiles reject this grant.

Intent creation and execution reread owner-isolated, active original data and
validate metadata2, lineage2/initial, generation0, root=self, no parent, exact
family/operation, descriptor/scope, selected identity and original artifact hashes.
Original artifact readers validate stored bytes. Dates must satisfy
generated_at <= saved_at <= current UTC. The saved parent may predate the current
window; no report timestamp or stored descriptor is edited. Current session,
origin/CSRF and capacity checks still precede source/model work.

The grant is distinct from a root receipt and from each ten-minute, single-use,
owner/session-bound intent. A resource-graph-owned lock consumes one execution
attempt across all intents/sessions after fresh parent/capacity checks and a
runtime-owned claimed-flow check, before direct dispatch. Failure or cancellation
never restores that grant. No receipt is synthesized. Without saved_parent the
current-window/current-session receipt path is unchanged.

This is NOT durable exactly-once authorization. Reusing the same configuration
in another process reconstructs an unused grant; there is no durable grant ledger.
A future real run must stop after any boot/resource-graph change and require a
new author decision, permit/window and budget. It must never auto-resume.

## Publication, costs and manifests

The existing strict ITAD direct service reconstructs the exact descriptor, checks
fresh IGDB/Steam/ITAD identity, fetches new prices and runs the existing two model
stages. ITAD sentinel/price evidence never enters the model narrative. Complete
and one-shop partial price annexes preserve their coverage limits; unavailable or
contradictory identity never falls back to an IGDB/combined/Store/Reviews child.
This does not change the initial unified Generate report partial-result contract.

A saved result is a new generation1 rerun_same_scope child with parent/root
pointing to the generation0 root, identical family, operation, descriptor and scope.
Original root JSON/Markdown bytes, hashes and metadata remain unchanged; unrelated
reports remain unchanged. Root and child each occupy a shared slot. Full/unknown
capacity at admission makes no source/model call; late-full retains the normal
capture failure and settled expenses.

Existing reserve/dispatch/raw-usage settle/close owners remain intact. Unknown
usage is never invented or refunded. All five capture meanings remain distinct:
saved, save_unavailable, commit_uncertain, committed_response_unavailable, conflict.
Response loss, uncertain commit and cancellation never imply a safe paid retry.
Cancellation drains already-owned synchronous work, settles its actual stages
and closes the operation; session/window closure does not prevent settlement.

Production manifest: seven files in api (ITAD parser, continuation HTTP/runtime),
research_reports (configuration and controlled profile), services (owned history),
and storage (compatible regeneration-context fields). No new route, schema,
migration, ledger, dependency, workflow, public grant DTO or frontend behavior.
Enabled BFF inventory remains 27 operations; disabled remains zero.
Verification manifest: four new backend test files, one task-PG verifier and one
existing frontend test's narrowed accessible-heading query. Documentation covers
configuration, source matrix, architecture, demo/positioning and status.
README and both sample reports were reviewed; their current product/example
claims need no new output or fixture. Historical phase/live evidence is preserved.

## Verification and retained failures

- Local Ruff and formatting: all 12 changed Python files passed. Focused mypy:
  11 production/test files passed. Frontend TypeScript check passed.
- Focused backend regression: 444 passed in 32.99 seconds, including 94 new
  configuration, BFF, lifecycle and admission tests. Normal source/model network
  paths are guarded; all source/model responses are synthetic.
- Component selection: initially 80 passed, one failed on the complex ITAD case's
  five-second local wait budget. The first query-cost correction found duplicate
  hidden headings and failed. The final query scopes the original accessible
  heading assertion to the saved-detail section: all eight ITAD lifecycle tests
  passed. The other 80 prior cases remain their actual passed observations.
  No timeout, retry, worker, pool, configuration or assertion policy was weakened.
- Cancellation initially expected one settlement; the owned synchronous pipeline
  correctly drained both dispatched model stages. The corrected test asserts
  both dispatches/settlements, pending cancellation until release, operation close,
  no save and consumed grant. Final lifecycle run passed 13 tests.
- Initial fixture attempts exposed an absent cleanup method, wrong direct-request
  envelope and duplicate signup; these synthetic fixture errors were corrected.
  A mypy invocation combining tools and tests produced duplicate module discovery;
  focused src/tests checking then exposed explicit exports and heterogeneous
  parameter typing, fixed without changing runtime behavior.
- Task PostgreSQL 18.6 acceptance: existing helpers provisioned disposable labeled
  loopback clusters and upgraded only each empty task DB to existing r4it0016.
  Real protected application resources, Render ingress, BFF, owner-isolated PG
  publication/readers and durable fee adapter passed five bounded gates: publish
  and settle root; close/recreate graph and deny no-grant/wrong-owner; reject missing
  original; later-window exact child with byte/hash/lineage/cost checks; delete
  task parent through BFF and deny before further work. No fake session middleware
  or production database was used. Runtime session cookies and CSRF remained.
- First PG attempt failed because FastAPI router containers were counted instead
  of OpenAPI operations. Second passed four gates, then its DELETE fixture omitted
  the required JSON body and failed. Final fresh-cluster run passed all five.
  All three owned containers were label-checked, stopped and auto-removed. Synthetic
  log/evidence and pytest/mypy temp artifacts are retained locally, not uploaded.
- Full backend, both typing targets, all CLI, full frontend/extension/build checks
  are owned by actual normal material-push CI; local full suites were NOT RERUN.
  Native Chrome 200%, Windows picker, browser-disk downloads, live providers and
  production PG were NOT RUN for this bounded synthetic slice. Historical
  G17AG amended-byte regression remains OMITTED BY USER — NOT PASSED.

## Live custody and next candidate

All five archived active reports, keys and production ledger were untouched.
Archived global/A spent are each 30,635,100 usd_nano, caps each 1,099,045,550;
held/active/unknown zero; A active/B disabled; global disabled/A ineligible.
These scopes describe the same spend and are not added or reused as a new budget.
The archived key removal/closed boot is not a fresh observation in this slice.

| Existing custody object | Unchanged deadline (UTC) |
| --- | --- |
| R2 br-empty-cloud-ardwji9z | 2026-09-22T00:13:59.317150Z |
| Two still-active old reports and br-snowy-credit-arlislu6 / br-old-paper-ar7pfas0 | 2026-09-22T16:29:28.551199Z |
| Pre-migration br-odd-union-arko08d4, no compute; not new ITAD backup | 2026-09-22T16:29:28.551199Z |
| Old JSON original and (1) | 2026-09-22T16:32:25.113694Z |
| Old Markdown original and (1) | 2026-09-22T16:33:15.021781Z |
| Two Reviews roots and necessary receipts | 2026-09-25T16:00:00Z |
| ITAD root and necessary receipts | 2026-09-27T16:00:00Z |

Deleted Hades Store originals/backups retain their independent old deadlines.
No object was inspected, copied, deleted or extended; eventual disposition is
unknown and must not wait for child acceptance or additional sources.
The sole next candidate, after review, is separately authorized real same-scope
child acceptance of report-3a20a9528f03. Its exact verified scope/new grant, one
legal free slot and explicit data disposition, new key lifecycle, UTC window,
source/cost budget, child/receipt custody and closure require their own approval.
A child's custody must not extend its parent's deadline.

Public R4 quality/export/deletion/closure and author abuse controls remain open;
R5 public registration/verification/recovery/mail remains on the v1.0 route,
followed by R6 human-value convergence, R7 exact release and R8 maintenance.
The target of three non-developers/four games, OpenCritic/Gamalytic, one independent
new dimension Minimum/three Preferred, seven mainlines, A–I and sole G17AH
34-row/DA authority remain. combined still means IGDB+Wikidata. DA/6a/6b/W8,
legacy local opt-in, unscheduled ProjectPG and server-side keys are unchanged.
No v0.9 tag/Release changed; no PR or remote feature branch is part of delivery.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
