# Finite model-risk admission

Role: implementation and bounded evidence, October 7, 2026 UTC.
This is the primary record for the prioritized indefinite-account-block repair.
Starting pushed main: 45e13213bf49ab3aa79cffdb71e2280a24e4e86b.
The handoff owns Git/CI status; the runtime baseline owns production adoption.
SC18 is implemented and accepted in isolated PostgreSQL, not yet adopted in
production. The expanded Goal remains active; A–D implementation is deferred
behind admission recovery and hosted acceptance.

## Problem and bounded successor

SC17 released a locally closed unknown task's execution slot, but every unresolved
isolation continued to block its owner and count against the shared unresolved
limit. Translation and strategy also retained per-report uncertain-attempt locks.
Thus releasing a global slot alone did not restore the affected user's work.

SC18/r4fr0049 replaces those admission predicates, leaving the historical unknown
receipts, raw usage evidence, original reports and full monetary holds intact:

- A locally isolated unknown contributes to owner/shared execution quarantine
  for 60 seconds from its isolation timestamp. Expiry uses database time and
  requires no background process, page, administrator action or paid retry.
- Three distinct isolation events in a rolling hour trigger a three-hour public
  account cooldown. Denied submissions and reads create no new events and cannot
  extend that cooldown. Existing stable designated-account membership exempts
  the public personal cooldown, not short execution quarantine or shared money.
- Old unknowns no longer permanently consume the shared unresolved count. Every
  old monetary hold still contributes in full to the existing shared exposure
  ceiling and global authorization. A budget rejection is not a queued task and
  does not imply that waiting will free money.
- Root research, translation and strategy use the same admission/queue rules.
  One active/one waiting per owner, bounded FIFO, source permits, session/owner
  checks and the existing production maximum of two remain independent.
- After exact owner/attempt isolation proof and expiry, explicit replacement
  translation or strategy can reserve a new operation with the exact prior
  attempt. Reads merely project eligibility. Unique active-attempt indexes,
  compare-and-set and full admission checks prevent overlapping replacement.
  Old workers remain unable to settle, publish or advance another stage.
- Unknown fees display as unconfirmed, not zero. Released execution capacity
  and retained monetary reservation are separate fields. English/Simplified/
  Traditional messages distinguish owner quarantine, public cooldown, shared
  quarantine and platform monetary refusal. Explicit submissions focus their
  result without stealing focus from another page area.

This supersedes only the indefinite owner/count predicates and the corresponding
uncertain child-attempt admission in SC16/17. Earlier custody, exact reconciliation,
source/account protection, fair queue, frozen pricing and public-closure contracts
remain. Expired isolation proves neither remote termination nor actual charges.

## Migration and deployment boundary

The forward-only migration requires exact SC17 plus r6vs0048 schedule admission,
closed global model admission, zero active executions and no live queue entries.
It changes two unique indexes and ten existing function definitions; it adds no
function or account/grant/control-row mutation. Temporary schema CREATE is revoked.
Catalog fingerprint:
`4ba0f6e6c3df222b2e1c37bb023c44a84d9ce002322efb812ddb9d18cc737249`.
Startup/application/password/operator catalog consumers recognize SC18 while
retaining supported predecessor profiles. Startup never runs migration.

Production SQL/configuration still needs its concrete separately approved window.
No production migration, balance release, capacity increase, plan upgrade or real
provider/model call occurred in this slice. Production remains at its dated
SC17/r6vs0048 observation. Render USD7 and maximum two are unchanged.

## Offline acceptance

Using this worktree's separately authorized original manual Setup, unchanged
Python/Node dependencies and six fresh synthetic PostgreSQL18.6 databases:

- catalog-attempt03 passed exact rollback/data preservation and the ten-function
  definition delta; acceptance-attempt03 passed all SC18 role/catalog consumers.
- Root/legacy translation/versioned translation/strategy exercise finite owner
  and shared isolation, designated exemption, three-hour cooldown including
  a still-denied 3601-second observation, expiry at10801 seconds, unchanged
  timestamp on repeated denials, two active/third FIFO and shared budget refusal.
- Actual translation and strategy service paths save and reopen replacement
  outputs while old uncertain receipts/full liabilities remain unchanged.
  Missing exact prior, cross-owner commands and old worker settle/publish/advance
  fail closed. Late reviewed reconciliation is idempotent and cannot release
  another owner's active slot. Saved original bytes stay unchanged.
- Focused backend feedback:95 initial cases and86 child/service regression cases
  passed; focused strict mypy43 files passed after the dependency-selection
  correction below. Ruff/check-format passed44 affected Python files.
- Frontend6 files/92 tests passed, followed by27 focused strategy/focus cases
  and46 final copy/focus regressions; typecheck passed. Full backend, dual-platform strict typing, guarded CLI and
  applicable frontend/extension suites/builds belong to actual material CI,
  not a claimed local full run.

Reproduce the PostgreSQL proof from the prepared backend with its exact local
interpreter: `-X utf8 -m tools.verification.finite_model_risk_pg --container
<fresh task-owned PostgreSQL18.6 container> --output <new external directory>`.
The final result is acceptance-attempt03/finite-risk-results.json. Earlier
catalog/acceptance01/02 are intermediate scopes, not the final child/three-hour
proof. All six slice-owned containers are stopped and retained; failed evidence
is retained. Temporary task-tab viewport overrides were cleared after acceptance. No real data or provider credentials enter these fixtures.

## Browser acceptance and failures retained

Connected Chrome on loopback5173 rendered the production protected account,
translation/strategy panels and guarded synthetic transport. English/Simplified/
Traditional at actual320/390/640 CSS px passed page overflow/control bounds;
keyboard explicit translation and strategic save returned focus to result status.
Evidence navigation/return preserved saved findings. Four refusal codes rendered
in both child paths in all three languages, with no automatic dispatch.
The real root workspace's search/selection/preparation/Generate path rendered the
new owner quarantine with its diagnostic reference. Calls were synthetic; this
is not hosted account or provider acceptance.

Retained failures and corrections:
- Material334c071 CI37588796639 failed one independently frozen migration-graph
  assertion still expecting r6vs0048/48 revisions;11742 tests passed/two existing
  skips. The correction adds the exact r4fr0049 predecessor edge and49 count,
  retaining every older edge/hash assertion. Seven focused mapping/graph cases
  and Ruff/format pass. The corrected material requires full CI, including the
  frontend/extension stages skipped after that failure; no unchanged retry.
- A focused mypy invocation omitted three integration fixture modules and reported
  three missing imports. Explicitly adding those existing dependencies produced
  the43-file pass; no type assertion or environment was weakened.
- Browser fixture initially supplied an error message to the code-only history
  envelope. Its guard correctly rejected it. Matching the real HTTP envelope
  restored the four precise refusal messages.
- Keyboard acceptance found strategy result focus returning to the document body.
  A bounded status-focus repair passed four regressions, including keeping focus
  outside the panel while an explicit request completes.
- Exact-label/summary Playwright locators did not resolve; fresh accessibility
  state and native summary actions corrected the test interaction.
- Development hot updates emitted createRoot warnings. Final frozen navigation
  after07:37:45Z had no new warnings/errors; historical warnings are not erased.
- A multi-tab viewport pass remained640 at all requested widths and was rejected.
  Same-tab CDP emulation then independently measured320/390/640 and passed;
  no emulation value is real browser zoom proof.
- Native PNG capture timed out at15 seconds. The user's explicit JPEG fallback
  was used; signatures and SHA256 were checked and pixels visually reviewed.
  One batched English capture showed a prior-language compositor frame and was
  excluded; separately captured, visually verified English evidence replaces it.

Verified JPEG strategy examples: English
`4e4279278646be69c9c5c2915cd770e814251ded9e270215749014a3dccd5317`;
Simplified `b39fc06edcfc10c37dba4bd7315b63b7636a963c15a034f8abdd6d0e6916e8dd`;
Traditional `cb9128678117f30b7bfa2f6c3e0d62da6070c33f940d6bb969cbb6a758824c71`.
These are original synthetic acceptance data, not real game results.
Real Chrome200% is NOT independently verified and is not mandatory for this
status/interaction slice. Native downloads and new three-language formal PDF
layout are NOT RERUN: export/rendering code is unchanged. Existing saved-original
and PDF authority remains separate from these browser panels.

## Remaining expanded Goal

This slice does not complete automatic long-unknown verification/provisioning,
public daily success/attempt/money accounting, absolute recovery-time presentation,
full request-token reserve calibration or confirmed public budget parameters.
They remain required, and public parameter confirmation must not delay independent
long-term restoration. An exposure-ceiling rejection is still possible; no promise
of unlimited platform spending or guaranteed supplier availability is made.

Production adoption/readback, actual gmltest3 restoration and successful
three-account protected generation are NOT RUN here. Replacement accounts are
not restoration proof. After those pass, the protected stable-identity admin page,
audited reminders/adjustments and the remaining A–D work follow in Goal order.
The prior support case remains unknown without terminal/usage evidence.
E and the full Phase6G remain outside any A–D completion claim.

Documentation reviewed: AGENTS, public README, architecture/positioning/
walkthrough compatibility entries and their current guides, sample classification,
runtime baseline, scheduling/recovery records and current handoff/history.
The old docs/sample_report.md path is absent; the maintained sample guide remains
the classification owner. Only affected workflow/architecture/runtime navigation,
this record and compact handoff/history need changes; public/source/custody scope
is unchanged. Normal direct Git delivery is authorized; no executable tag or
Release specification is supplied.
