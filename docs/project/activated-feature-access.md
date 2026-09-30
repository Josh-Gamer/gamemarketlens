# Private research access and complete search

Status: code delivered; private-access database adoption is incomplete.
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
any membership grant. No Render policy change was saved. Independent production
rollback readback remains required; transactional rollback alone is not that proof.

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
HTTP flow passed. Fresh material CI, production readback/adoption and compact
status correction remain the current completion gates.
