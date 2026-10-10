# Account fairness at the report-generation entrance

Role: implementation and bounded acceptance record. October9,2026 UTC.
Candidate from pushed main744af24616aad6639201461faa4bf417cfd800ef.
Local focused and bounded browser gates passed below. Material4c85ebf6 was
fast-forwarded and pushed; its full CI failed on six legacy scenario timings.
The bounded correction and remaining delivery gates are recorded below.
Hosted adoption is pending. This does not complete the existing Phase6G A–D Goal.

## Scope and rationale

This is the third approved concurrency slice. SC22 model-queue deadlines and
SC23 provider scheduling already have their own accepted records. The former
generation entrance had a shared ten-start/rolling60s rate, with no owner
accounting. An account could consume all ten through fast downstream refusals
before another account reached the model queue.

The same authenticated entrance now allows one active report request per
internal owner and three accepted new starts per rolling60s per owner, before
checking the unchanged shared ten-start rate and existing process capacity.
Three leaves seven shared starts for other owners even when one owner repeatedly
fails downstream. It permits a bounded fresh retry or Steam continuation, without
turning rapid repeat clicks into a personal daily/monetary allowance.
It does not guarantee capacity if several distinct owners collectively exhaust
the shared limit. New requests are refused accurately, not automatically queued
or retried at this layer.

Both direct roots and paid Steam/regeneration continuation routes use the
authenticated internal UUID. Missing/non-UUID generation ownership fails closed.
Control operations, saved reads and search retain separate entrance handling.
Standalone translation/strategy continue through their existing product request
and SQL model queue; this change does not claim to add a new entrance limiter
to those independent routes. Every actual model stage retains the same two-slot
execution and fee/source protection.

A busy owner receives409/research_entry_account_busy; three recent accepted
starts receive429/research_entry_account_rate_limited. Other shared refusals
retain their original semantics. Exact safe wire messages and friendly titles
are available in English, Simplified and Traditional Chinese. They identify the
affected account and leave saved reports usable.

## Idempotence, bounded state and locking

SC21 product request replay still precedes this rate gate. Root replay and
one-use Steam/regeneration replay return the existing request status even when
the owner entrance is busy or rate-limited; no new source/model/save dispatch
or rate debit occurs. The existing owner, request-hash, origin, CSRF and session
checks remain mandatory; a different request cannot borrow a replay identity.

Rate history contains at most ten timestamp/internal-UUID pairs. Expired pairs
are pruned on the next generation entry, not by a new background worker.
Active owners are bounded by the existing process entrance capacity (15 in
scheduled mode,1 in legacy mode). This is process-local protection for the
existing single-worker deployment, not a distributed limiter or an online
capacity measurement. No email, payload or provider response is retained here.

The existing threading lock covers only clock validation, bounded count/prune
and acquire/release. No network, database, await or nested resource acquisition
runs under it. Owner release occurs once through the existing lease exit,
including exception/cancellation; rate debits for accepted failed starts remain.
Refused owner repeats consume no shared entry. Clock failure/backtracking still
fails closed. Long active work remains owner-busy after rate history expires.

## Local verification

The worktree Setup marker, own editable backend interpreter and sibling Node
dependencies were verified; Node24.21.0 was observed. No dependency installation
or configuration change was used.

Passed focused backend pytest command (from backend, its own .venv interpreter):
- unit/test_generation_entry_fairness.py
- unit/test_bff_research_admission.py
- unit/test_identity_admission_queue.py
- unit/test_scheduled_source_entry_admission.py
- unit/test_bff_report_continuation_http.py
- unit/test_bff_product_runtime.py
- integration/test_bff_direct_research_api.py
- integration/test_bff_report_continuation_api.py
- integration/test_bff_product_continuation.py
- integration/test_generation_entry_fairness_api.py

Coverage includes the exact60s boundary, global ten-start protection, retained
downstream-failure debits, eight simultaneous same-owner entries, cancellation,
one-shot lease release, invalid owner rejection, and separate search/control.
Authenticated HTTP tests show one owner's three failed source starts and eight
blocked repeats do not prevent another owner generating, saving and reopening
its own synthetic report. Running/completed root replay and five continuation
routes bypass neither ownership nor idempotence, but avoid a new entrance debit.
All providers/models are synthetic under the existing offline network guard.

Focused Ruff and format passed on changed Python files. Focused strict mypy
passed on the three production owners, new core/HTTP tests and continuation
replay test (six files). This is not the complete src/tests gate.
Frontend typecheck passed. Canonical targeted Vitest passed71 tests/four files:
generationEntryAdmission, researchProductAdmission, bffTransport and bffWire.
Current-worktree process preflight found no competing Vitest. Worker/isolation/
retry settings were unchanged.

Complete backend/frontend/extension, dual-platform strict typing, builds and
guarded CLI are NOT RERUN locally — actual material CI owns them.
No schema, SQL permission, PDF content, artifact bytes or dependency changes;
migration/PDF export/live provider/paid generation are NOT RUN for this slice.

## Preserved failures and corrections

Material4c85ebf6 CI37997524979/job114047250121 failed: six failures,
12425 passes and two existing skips in334.80s. Both full strict typing targets,
Ruff and format passed; frontend/extension/build/CLI steps were skipped by the
backend failure, NOT PASSED. This failure blocks hosted adoption.

The six failures were the two submit variants in test_bff_report_capacity_api,
two-session consumed-intent replay in test_itad_saved_parent_lifecycle,
independent roots/children in test_metadata_research_api, and the direct/browser
root/child scenarios in test_steam_store_controlled_api and
test_steam_feedback_controlled_api. Each observed429/account-rate instead of its
intended publication or capacity/age/replay result after more than three accepted
entries in one synthetic minute. The correction gives only these scenarios a
test-owned entrance clock, advancing60s between setup/direct/browser/child phases.
Session, receipt, pairing TTL and controlled-cost clocks remain unchanged.
All original security, publication, downloaded-byte, lineage and exact source/
model/reserve/settle counts remain. No production limit or test assertion was
relaxed; the separate burst/exact-boundary tests still enforce three starts.

Focused correction acceptance passed84 tests in11.17s across the five affected
integration files and the new fairness core/HTTP tests. Ruff/format and focused
strict mypy passed on all five changed files. The first focused mypy invocation
lacked src/unit/integration import roots and returned23 import-resolution errors;
command-local MYPYPATH corrected resolution without dependency/config changes.
Focused follow-imports=silent is not the complete src/tests typing gate.
Final UI bytes are unchanged; their prior acceptance is reused. Full corrected
material CI remains required, rather than rerunning the failed revision unchanged.

The first focused pytest run had14 failures:12 expected the old shared429 but
received the correct account-busy409; two legacy security scenarios made more
than three rapid new entries and reached the new account rate before their
intended continuation checks. Status assertions now require the exact new code.
The security scenarios explicitly advance only the test-owned entry clock
between phases, retain all invalid-identity/replay assertions and verify the
same two valid publications. The new burst tests independently require the
unchanged60s limit; no limit, assertion, worker or retry was relaxed.

Initial focused Ruff found two89-character lines; the corrected check passed.
The subsequent integration additions exposed five long lines/three format
differences; exact local formatting corrections passed. These failed gates
preceded, and are distinct from, the corrected focused pytest result.

Several insertion prechecks rejected anchors still contained in their proposed
replacement before writing. Expanded literal boundary anchors passed exact
readback. Windows wildcard path lookups returned error123; concrete paths and
rg globs corrected the read. Two guessed source paths were absent. One tool
JavaScript preparation had a syntax error before execution; its corrected exact
edit executed normally. None is counted as test or browser acceptance.

The first offline browser fixture could show the new error but lacked its
read-only product-status response. It now supplies an explicit synthetic failed
request through the existing status fixture; this changes no production status
or auto-retry behavior. Final browser acceptance must use these corrected bytes.

## Browser and delivery gates

The corrected private-access-smoke protected workspace fixture ran through
loopback19785 with both full cost codes. Search, selection, preparation and
explicit Generate reached the actual components, with synthetic responses only.
The author explicitly amended this slice's zoom evidence to reuse the already
confirmed homepage100%/200% baseline; the earlier fresh-page question is
superseded. No new200% setting or independent observation is claimed here.

Both messages passed English/Simplified/Traditional desktop inspection and
18 reflow cells (two reasons x three languages x320/390/640CSSpx). Each viewport
matched its requested CSS width; document width was width minus15px scrollbar,
with zero alert-descendant overflow and complete messages/diagnostic references.
Desktop1536CSSpx had scroll width1521 and alert bounds48..1472.8. These measurements
are reflow evidence, not inferred browser zoom. Actual JPEG screenshots were
visually checked in all six320px cases and the final Traditional desktop case.
The fixture's five-report retention copy is synthetic, not production policy.

The actual AppearanceControl changed light/dark themes through UI. The new alert
remained readable in dark mode with prefers-reduced-motion active. Keyboard Tab
from Generate reached the Steam disclosure with a visible2.4px focus outline.
Keyboard Enter on Clear removed the alert and selection. Language/theme changes
and clearing left the synthetic call log unchanged: session/reports/search/
prepareTrial/available/productStatus, exactly one submission and one status read.
There was no repeated generation or provider/model call. Console warnings/errors
were empty. Temporary viewport/media overrides were reset and light restored.

Native PNG capture failed at3000ms and again at10000ms; no native-PNG pass is
claimed. The author-approved JPEG fallback was signature-checked. An immediate
viewport/language capture showed stale content and is excluded; bringing the task
tab forward and reading its current DOM produced the verified screenshots.
One locator found no fixture-language label; the visible combobox locator worked.
An expired synthetic five-minute session cleared the selection before the matrix;
fresh synthetic search/selection restored the fixture, not a real login/research.

External local JPEG evidence (not committed), SHA256:
- rate-en-320: 5d1e0c86cee849297f9e0d8c3f5496e9ba9664ab6950d63bd3b1b4b632b246e4
- rate-cn-320: 155886e99f2c03a2a5ce1b410b0cc24b6f136d9486c6967a9d63fa5733a815bf
- rate-tw-320: d7e2fe103530f691edf05069b1ff28851bb3371b3a32c46cc15b82172d576de8
- busy-en-320: 0cf8593472c405a443c2a563eaa566b0502f8bf7405073cfef61e2f5d3592d6c
- busy-cn-320: c902e2e9058af42c2527570a4486782e45bc89bea09dda99a6cea126e55da882
- busy-tw-320: b93aef6a08dba1cd13fc60c51faa2fee5c5b2c9495b2d68c28b19269be7c83e3
- busy-cn-dark: 377ccfe204a0e008c2435e3d8670c04859484ea327d05c21c03c7430f406f36d
- rate-tw-desktop: f36671889e8a5547c35a88aa8dea516c51b81dbafc6d34c71c53fd9205c34ba0

The earlier preview007f21cf5dba55fc345c23cde21d408cb3d2e5c0604a6e0ea7edd361cac4329c
remains preview-only. Evidence custody is local ephemeral acceptance material.

Material4c85ebf6 was fast-forwarded/pushed and independently read back through
native fetch/FETCH_HEAD/main/origin/main/direct remote and the GitHub connector.
The failed CI above prevents an adoption claim. The correction requires its own
material commit and full CI. Initial implementation authority was744af246.
Direct fast-forward delivery continues with fresh authority checks and failure
stops. The handoff owns final post-push status. No PR/tag/Release applies.

SC23 remains compatible because this slice adds no schema/function/configuration
dependency. Existing Render CI-gated automatic deploy can update the application
after material CI; no new database step or service interruption is required.
If deployment fails, keep the previous Live build; do not automatically change
production configuration. Any later rollback must preserve ongoing product
request and fee records and follow its applicable authorization.

Documentation review updated this primary record, the current workflow's new
entrance behavior, and compact handoff/ledger status. AGENTS, README, architecture,
positioning and walkthrough compatibility entries/current owners, plus the
relocated legacy sample and screenshot guide, were reviewed without unrelated
changes. Their product/source/sample boundaries remain accurate. The obsolete
docs/sample_report.md path was absent; docs/guides/legacy/sample_report.md is its
retained owner. Final post-delivery public-authority audit remains required.

## October10 UTC fresh fairness zoom reacceptance

At the author's request, the unchanged fairness interface was rechecked in
its own Chrome tab with separate explicit100% and200% menu confirmations.
Two synthetic account-entry outcomes (busy/rate-limited), three languages and
both actual zoom settings produced12 accepted cells. No horizontal overflow,
clipped content or overlapping controls was observed. Keyboard focus remained
visible, console warning/error capture was empty, and language changes did not
repeat submissions. The prior18 small-width/theme cells remain separately scoped
evidence;320/390/640 CSSpx checks were not rerun or relabeled as real200%.

Receipt fairness-zoom-reacceptance.json SHA256:
`3b88b5bb800cc8edd3a0df4323747d264c1254f804c4b035813d3ae1a7c56fc2`.
Final Traditional busy200% JPEG SHA256:
`1a48c013d15909861afa9db44890a0a6f30721dee10b5acb1a456f8688013c8f`.
The receipt contains all12 accepted screenshot hashes and actual measurements.
Initial200% clips showing the wrong region were excluded and replaced with
verified native JPEG viewport captures; an unsupported capture-option attempt
is not accepted evidence. Local fixture calls made zero production/database,
source, image or model operations. The existing frontend/runtime bytes were
unchanged; no suite was repeated for this browser-only follow-up.

This fresh confirmation supersedes only the earlier reused-homepage zoom
limitation for fairness, not historical failures or other feature acceptances.
Ordinary-account admission, data exit, recovery and Release responsibilities
remain under their existing owners. Auth0 branding/reset returns, idle60 and
the remaining existing Goal are not completed by this evidence supplement.
