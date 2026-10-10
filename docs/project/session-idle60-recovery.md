# Session idle60 and bounded product recovery

Role: implementation and acceptance evidence for the approved existing Goal.
Checkpoint: October10 UTC, before Git delivery or production adoption.
The active deployed baseline remains [SC24/V2](runtime-baseline.md).
This record does not authorize live model/source requests or change two-slot/USD7
limits. Auth0/reset acceptance is retained in [its completed record](auth0-brand-reset-return.md).

## Policy and compatibility

Candidate r5si0056/SC25 adds the finite policy
`r5-research-idle3600-absolute14400-v3`. A newly issued V3 session has
`I=min(issue time+3600s,D)`, where `D=min(issue time+14400s,auth_time+14400s)`.
Existing V2 sessions retain their stored30-minute idle limit; migration does not
rewrite them. Real business activity renews only the stored version's idle limit.
Passive session/capacity/product polling and credential rotation do not renew it.
Fresh issuance and sensitive confirmations retain their five-minute authentication
requirements. Password-change, independent revalidation, CSRF, origin, revocation
and cross-owner checks remain.

Schema installation and policy activation are separate. The exact operator-only
V2-to-V3 transition requires independently revalidated current configuration,
closed admission and drained execution/queue/source occupations. It changes only
the policy row and appends transition row2; prior row1 and existing sessions,
reports, fee reservations and unknown liabilities remain intact. Same-request
replay is idempotent; conflicting request, predecessor or origin is rejected.
Unknown held fees need not be fabricated as zero for activation.

The application admits frozen SC24 and SC25 catalogs. Compatible code can deploy
on SC24/V2 first, then SC25 can install while V2 remains selected; V3 is configured
only after activation. Rollback before commit leaves SC24 and its data unchanged.
After committed V3 issuance, restore service with this compatible code; do not
roll back to an older application that cannot project V3 sessions. Forward schema
repair, if needed, has separate exact authorization and evidence.

The candidate catalog fingerprint is
`09893aa4959f9a5271dc72b895cc51e579515e630a67940446b4ca16626b5133`.
The review found fourteen changed function bodies and constrained policy-version
checks. Existing function identities, owners, grants, RLS, indexes and triggers
remain unchanged. This is the candidate task-PG catalog, not production readback.

## Verification ownership and retained evidence

Local feedback owns affected Python/React tests and typing, native PostgreSQL
migration/permission/startup/session cases, slow elapsed scenarios and actual
browser100%/200%/320/390/640 checks. Actual material CI owns complete backend,
both typing targets, frontend/extension/build and guarded CLI gates. No complete
local rerun is claimed.

Task evidence root (retained outside Git):
`%TEMP%/gml-session-idle60-6f91dbc303a2478a867e1dd8b4679ea5`.
Only fictional fixture data, bounded verification results and diagnostics belong
there. The fresh labelled PostgreSQL18.6 containers use loopback-only bindings;
provider sockets remain denied and transports are synthetic.

| Check | Actual result at this checkpoint |
| --- | --- |
| Initial affected backend session regressions | 365 passed; existing V1/V2 and candidate V3 application projections/issuance guards |
| Frontend regressions and typecheck | Initial30 tests in3 files passed; later18 affected language/idle tests and updated fixture typecheck passed (`vitest-ui-spacing.log`, `typecheck-ui-spacing.log`) |
| Cold-import/catalog/wire follow-up | 46 tests passed, exit0 in `pytest-wiring.log` |
| Recovery and deadline boundaries | 24 passed, exit0 in `pytest-recovery.log`; application-clock simulation, not an hour-long or SQL-clock test |
| Migration preparation03 | Exit0: transactional rollback/data preservation and finite operator adoption; not full acceptance |
| Corrected session/startup05 | Exit0: SC24/V2, SC25/V2 and SC25/V3 startup, issuance, passive/active behavior, rotation, revocation and foreign/closed-intent checks |
| Slow elapsed three-owner products01/02 | Failed15-call expectation: the8s IGDB timeout removed the only prose source; failures retained below |
| Corrected elapsed products03 | Exit0; all15 model stages, three originals/strategies/English versions saved and reopened;112.355s maximum queue wait and two occupied slots |
| Dispatch-floor and recovery regressions | 79 passed in `pytest-dispatch.log`;12 affected tests passed after test-only type corrections in `pytest-typefix.log` |
| Static feedback | Ruff/format40 implementation Python files plus10 migration-graph tests passed;36 selected source/test files strict mypy passed; the two later type-only test changes also passed Ruff/format |
| Browser | English/Simplified/Traditional actual100% and200%,320/390/640 CSSpx, keyboard focus and dark-theme check passed within the offline fixture scope below |
| Migration graph follow-up | Initial61 passed/two failed; corrected two owning files passed all9 tests; predecessor hashes remain enforced |
| Complete material CI and Git delivery | Pending material commit and actual CI; no pass claimed |
| Production adoption and independent readback | Not yet executed |

Session/startup05 result:
`pg-session-05/idle60-result.json`, SHA256
`7a8b613887c601331f4e17ccea01803e97987ebf2f5fd3acb25f156900c6744b`.
Supplied claims and fake Management transport exercise real function-only database
principals; they are not a live Auth0 or signed-provider JWT acceptance claim.

### Failures and corrections

- Preparation01 resolved the wrong predecessor signature for
  `password_session_basis_guard`: its fourth argument is timestamptz, not UUID.
  No migration committed; SC24 was retained. The exact signature was corrected.
- A cold-import probe exposed a policy/storage import cycle. Result validation
  now imports the finite policy locally; dedicated cold-process tests cover it.
- Preparation02 migrated and preserved data, then its verifier incorrectly asked
  the migration principal to execute the contract marker. PostgreSQL correctly
  rejected this. Readback now uses the independent task owner; no grant widened.
- Session04 passed startup and the preceding session cases but ended on an
  incorrect test expectation: it tried issuing a session from301-second-old
  authentication. The existing fresh-issuance guard correctly refused it.
  The corrected case asserts rejection, then requires fresh authentication and
  proves the revoked session remains invalid. No production security rule changed.
- Original logs01/02/04 stay retained as failures; corrected03/05 evidence does
  not relabel those attempts.
- Slow01/02 both saved originals and strategies but failed the required15-call
  expectation with12 calls. An initial language-choice hypothesis was incorrect:
  the8-second IGDB delay hit its existing8-second source timeout, removing the
  only prose source. ITAD numeric facts alone did not require a language model.
  Corrected03 uses6 seconds and asserts acquired substantive IGDB evidence plus
  all15 stages; it does not increase production source timeouts. The failed runs
  ended with zero active slots/held fees and are not complete-pipeline passes.
- Focused mypy first found a tuple's overly broad string type and an indirect
  test import; explicit ProductStage typing and the owning synthesis import fix
  those errors. A too-narrow selection omitted fixture owners; the corrected
 36-file selection passed without ignores. One command used wrong fixture paths
  before that selection; it did not execute a runtime gate.
- English320 PNG capture timed out once. The previously authorized native JPEG
  fallback succeeded with actual JPEG bytes and .jpg names. Desktop/zoom and
  Simplified reflow PNGs retain verified signatures. A first emulation measured
 160 CSSpx under200% and was excluded; only observed320/390/640 count.
  Read-only shell path/glob preparation errors changed no files or authority.
  Two graph tests initially replaced the SC24 edge instead of prepending SC25;
  their failure is retained in `pytest-migration-head.log`. Both now assert
  SC25-to-SC24 and every predecessor; all9 tests in those two files passed in
  `pytest-migration-head-corrected.log`. No historical checksum was changed.
  Several exact-edit insertions were rejected before writing because they retained
  the whole predecessor literal; corrected replacements passed count/readback.

## Product deadline investigation

**Decision: retain the current30-minute product deadline for the admitted
three-operation/five-model-stage plan.** This is independent of idle60. Its queue
admission budgets three330-second waits, root270 seconds (including bounded
source acquisition), strategy120 seconds, language270 seconds and three30-second
completion allowances:1740 seconds in total. This arithmetic alone is not
integrated acceptance. Search/preparation precede product creation; later source
waiting must fit inside root execution, not be added as an unbounded extension.

The elapsed fixture uses dated October7 extraction40.951s, synthesis69.621s and
translation63.917s observations as scenario inputs. Strategy35/25s and source6s
are explicitly synthetic boundaries. These sparse observations are not a current
latency distribution, hosted capacity result or guarantee of all future responses.
The run uses actual elapsed waits, persistent queue/cost/product state and the
protected application entry; no accelerated clock or changed product timeout.

The corrected elapsed03 fixture finished all three products in314.246,
371.756 and387.529 seconds (402.332 seconds total verifier wall time), with
112.355 seconds maximum observed queue wait. Both slots were occupied while the
third owner waited. All15 model stages completed and settled; source delays were
6.004/6.004/6.012 seconds. A browser disconnect after dispatch did not prevent
saving. Original JSON, strategy and selected English versions reopened; duplicate
request replay and cross-owner denial created no extra model/source requests or
charges. Synthetic spent99700 per owner, held0, active0, waiting0. Result
`slow-03/slow-product.json` SHA256:
`8a74c1a9cdc8df60bce887cb776fe9b421edaf65a63b7998e865e707443e832b`.
This protected ASGI/native PostgreSQL scenario uses IGDB+ITAD fixtures, not all
six streams. It is a local elapsed simulation, not Render performance evidence.

The budget review found a smaller late-dispatch gap: a fresh paid model POST
could start with barely more than2 seconds left. It now requires at least one
existing30-second POST transport window, both before durable registration and
after registration. The exact worker can abandon a registered but never invoked
request; unproven or already invoked remote work keeps its risk. This is not a
promise that a model finishes in30 seconds, nor an extension of270/120-second
operations. The full remaining-operation/product/session guard still runs at
binding, queue claims and fee admission. Exact30s and below30s cases, late second
stage, slow registration, previous paid usage and unknown-risk preservation pass
focused tests. Elapsed03 predates this floor; its evidence is reused only for the
unchanged comfortably-budgeted path, not claimed as a post-floor rerun.

Recovery tests use the real session/product services with an explicit application
clock and fake persistence:1800/3599 seconds remain authenticated without idle
extension;3600/3660 seconds require fresh login. The same owner then reads the
same completed or partial request/report; replay cannot dispatch, reserve, save
or charge again. Completed spent5/held0 and partial spent2/held10 remain unchanged.
Native PostgreSQL independently verifies stored policies, fresh issuance and
revocation. This is not an hour-long browser/SQL-clock or live Auth0 re-login test.
The focused cancellation/abandonment/expiry suites retain fencing, bounded slot
release and unknown risk. Prior native queued cancellation and worker-loss cases
in [the queue record](model-queue-deadline.md) are unchanged-byte reused evidence,
not new full native regressions.

Thus the current1740-second conservative plan fits1800 seconds and also passed a
slow three-owner run; admission rejects inadequate remaining time instead of
starting an operation that cannot fit its full budget. Highly adverse source or
provider delays can still produce explicit partial/failed states. Longer lifetime
would not fix those source/operation caps and would increase occupation exposure.
Recompute this conclusion if B/C/D or a6/8/10-stage plan changes the admitted graph;
neither this decision nor idle60 accepts those future stages.

## Browser acceptance

The user explicitly confirmed this Chrome fixture at100%, then200%; no inferred
zoom or640px substitute was accepted. All three language variants show60-minute
idle/four-hour absolute limits and the passive-read explanation. Their desktop,
zoom and320/390/640 CSSpx views had no horizontal overflow, overlap or clipped
controls. Keyboard focus remained visible on Technical details; Traditional dark
mode was readable. The captured console had no warnings/errors. Temporary viewport
and theme overrides were restored. A status check left displayed deadlines intact;
synthetic expiry cleared private content and explicit synthetic sign-in restored
authentication. These transport fixtures do not prove Auth0 or database behavior.

Files `idle-{en,zh-CN,zh-TW}-{100,200}.png` are native PNGs. Example Simplified200
SHA256 `bcd9787a53c47fafed23ae50305fdb5739cdfd3b28c0cf6e00468576ee0cd12f`.
English/Traditional reflow captures use .jpg; their FF-D8 signatures were checked.
The screenshots, final DOM and `browser-reflow.json` remain in the evidence root.
No provider call, real login or generated report was needed.

### Running notice and language-action spacing

The author reported premature wrapping in the active-research explanation and
zero space above language actions. Only the running notice now removes the
global78ch paragraph cap and uses pretty wrapping. The language panel's direct
action group has1rem (observed16 CSSpx) block-start space for missing, saved and
loading states. Copy, permissions, execution, translation calls and existing
read controls are unchanged.

The same Chrome tab retained the author's100% confirmation across same-origin
fixture navigation; the author separately confirmed200% for both layouts.
Three-language desktop/real200% inspections passed. All9 running-notice and18
missing/loading language-panel reflow combinations at observed320/390/640 CSSpx
passed overflow/control bounds; buttons wrap naturally. Loading disables both
actions; read completion restores saved state. Check translation status retained
visible2.8px keyboard focus. Reduced-motion indicators use no animation.
Console captures were empty. Viewport/media overrides and Light theme were
restored; user-set200% zoom was unchanged. No live research/translation ran.

The language fixture gained the product root font class and an explicit
synthetic read pause/release control. Pre-font captures are excluded. Its
unimplemented strategy/artwork reads remain visible fixture limitations, not
saved-report/PDF acceptance. Two10s CDP JPEG captures timed out; ordinary
screenshots returned JPEG bytes. One temporary.png was correctly renamed after
FF-D8 inspection; no conversion or native-PNG claim. Two immediate screenshots
showed the preceding state and are excluded. A synthetic session refresh removed
the running card during Traditional200%; its zero rectangle/stale node is
excluded. The restored card measured608.725x54.4 CSSpx at768 viewport. A disabled
button focus attempt is excluded; the enabled read action passed.

Final evidence includes `language-zh-CN-{saved,missing}-brand-100.jpg`,
`language-zh-TW-loading-brand-200.jpg`, `language-en-missing-320.jpg`,
`language-zh-CN-missing-390.jpg`, `language-zh-TW-loading-640.jpg`,
`progress-zh-CN-100-final.jpg`, `progress-zh-TW-200-final.jpg` and
`progress-{en-320,zh-CN-390,zh-TW-640}-final.jpg`.
JSON records: `layout-language-checks.json`, `layout-progress-checks.json`.
Excluded observations remain identified.

## Documentation review

AGENTS, handoff, docs index, README, architecture, positioning and walkthrough
were reviewed with their compatibility targets. Identity architecture and the
session contract describe finite V3 compatibility; runtime-baseline remains
SC24/V2 until adoption. The old sample-report path is absent; the docs index's
retained legacy schema3c.3 sample remains historical. Public scope, supplier
limits, ordinary-account admission, data exit/recovery and Release duties stay.
Unchanged PDF behavior and prior real-three-account evidence are reused, not
rerun or newly passed. This primary record owns detailed failures; handoff and
ledger keep a compact snapshot and one dated entry.

## Production adoption checklist

Execute only after the material SHA is fixed, actual required CI passes and the
compatible application is independently observed Live on SC24/V2. Use the
standing database/login authority only within this exact scope; any uncovered
production configuration step needs its own applicable authority. No new paid
report is part of this checklist.

1. Confirm current PITR applicability and service/configuration identity; record
   exact compatible deploy SHA, original admission and issuance-policy value.
   With operator-only reads, independently admit frozen SC24 and confirm V2,
   required password revalidation, original two-slot limits, old held/spent totals
   and idle execution/queue/source state. Inspect no report bodies or credentials.
2. Close research admission through the existing interface; drain and suspend the
   service. Stop on changed baseline or non-idle occupation. Preserve fee holds
   including remote unknowns; do not settle, release or expand any allowance.
3. In one migration-role transaction, install only r5ir0055 to r5si0056 using the
   verified Alembic entry (3s lock/10s statement limits). Before commit verify the
   frozen SC25 fingerprint above and unchanged owners/ACL/RLS/data. On failure,
   rollback; independently verify SC24 and restore the previous compatible
   service/V2/admission only if the exact state is confirmed.
4. Independently read back SC25 and r5si0056. Through the existing operator-only
   `transition_research_session_policy` signature, pass one recorded UUID,
   expected V2, target V3 and the exact existing issuer/tenant/connection/origin.
   Keep admission closed. Commit only the policy row and transition row2; use
   `inspect_research_session_policy()` to read back V3 and the same request UUID.
   The earlier V1-to-V2 Python helper is inapplicable and must not be reused.
5. Change only `GMI_BFF_RESEARCH_SESSION_POLICY` from exact V2 to exact V3;
   `bff_application_config.py` owns this setting. Restart the compatible build,
   independently observe healthy service and restore original admission. Do not
   enable V3 configuration before SQL adoption. If installation committed but
   activation did not, SC25/V2 can run. If V3 committed, keep compatible code and
   V3 config; no older-code/schema downgrade or silent policy reversal.
6. Verify fresh existing-account login projects60 minutes/four hours, passive
   reads do not extend deadlines, existing V2 sessions keep their stored limit,
   optional confirmation reads and affected saved-report/status paths still work.
   Use existing reports only. Independently re-read schema/policy, fee and slot
   invariants, then close the window and record actual results. Failed/unrun
   steps remain explicit; no automatic retry or claim of production adoption.
