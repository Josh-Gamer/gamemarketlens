# Session confirmation read recovery

Implementation evidence; current slice on October9, 2026. Not a production
adoption receipt and not completion of the existing A–D Goal.

## Authority and scope

Native fetch/FETCH_HEAD/HEAD/main/origin/main/direct remote and the GitHub
connector agreed on `31eb62a6433e6c77533f1be310035d7d3bd8ecf8` before the clean
worktree created `codex/session-intent-read-recovery`.
The approved scope is the login/refresh optional revocation-intent read403:
correct server semantics, local accurate error recovery, unchanged real security
checks. Auth0 branding/reset and idle60 remain subsequent slices.

The author explicitly permits reuse of the homepage zoom confirmation.
Acceptance must identify that reuse rather than claim a newly observed200%.
No real password reset, email/code send, report generation or model call is
authorized by this evidence record.

## Findings and limits

The SC23 function inherited from r5ri0026 checks the stored intent's
session/credential/identity binding before checking cancelled/consumed/expired
state. That is a source-confirmed candidate for a stale-record403, not yet the
proven cause of the reported production request. Current owner, current session,
CSRF, origin and live pending binding protections must remain.

The optional frontend read previously shared the global login notice. A403
could display “This action is not available.” and a later successful session
GET could hide it without actually rereading the failed confirmation state.
The correction keeps a distinct local reason and explicit read-only retry.
A genuine401 still clears private state. Other403 responses are never converted
to empty. No healthy permanent notice or automatic retry is introduced.

## Implemented boundaries

SC24/r5ir0055 is a forward-only successor of SC23/r6ss0054. The migration
reorders only the optional read's ended-state and stored-binding checks.
Current owner/session/identity checks run first. Absent, cancelled, consumed
and expired records return empty; a live pending mismatch stays forbidden.
Cancel/link/consume retain their original binding guards. No record is deleted
by the migration. Three password-adoption helper markers and the security marker
advance together; the complete frozen catalog and existing visual permissions
remain mandatory.

The compatible application admits SC23 and SC24 independently. It does not
accept an arbitrary catalog or silently fall back on hash drift. Application,
history, research, continuation, operator and recovery profiles retain source,
cost, daily-product and account guards. The isolated SC24 catalog fingerprint is
`8577e8c6f36de8b082750d61e43ec3ebd1b8f6a41a7269740857b6d70ebb45f3`.

The local notice distinguishes403,429,503, timeout, connection failure and an
unverifiable response. Retry is one bounded read, disabled while outstanding.
Hard invalidation ignores late results and clears private state. Recovery removes
the notice and returns keyboard focus to the main content if the disappearing
retry button still owned focus; it does not take focus from another control.

Finite request diagnostics identify HTTP-boundary, authorization,
stored-confirmation and execution outcomes. Only allowlisted stage/outcome
labels accompany the existing request diagnostic identifier. Cookies, tokens,
account identifiers, intent bodies and exception text are not included.
Observation failure cannot change authorization or replay the request.
These labels support later production attribution; they are not evidence of
the historical production cause.

## Local feedback and retained failures

- Exact worktree Python executable/source/editable metadata/site directories
  passed. The first probe used the wrong distribution name `game-market-intel`
  and failed with PackageNotFoundError. Reading pyproject identified the actual
  `game-market-intelligence-agent`; corrected preflight passed. No dependency
  installation, configuration change or alternate interpreter was used.
- Node24.21.0 and Setup marker plus both sibling dependency trees were present.
  Current-worktree Vitest process preflight found no active invocation.
- First focused frontend run:61 passed/four failed across five files,15.44s.
  Three new tests clicked a detached notice retained across a session check;
  one late-response fixture immediately returned a fresh successful session
  while asserting that revalidation was still pending.
  Reacquiring the region and explicitly controlling the session response fixed
  the fixtures without relaxing interactions, assertions, timeouts or workers.
  Corrected five-file run:65 passed,12.99s.
- Final notice regression:10 passed,3.65s; frontend typecheck exited0.
  Coverage includes three languages, same-session checks, retained drafts,
  explicit empty recovery/focus,429/503/network/malformed response, bounded
  30-second read timeout, duplicate retry and late results after invalidation,
  and genuine401 private-state removal.
- Backend focused feedback:333 passed,9.95s before the diagnostic addition;
  six new exact-repair/catalog tests passed,0.13s. Final diagnostic/HTTP focused
  selection:290 passed,8.66s. Missing/wrong CSRF, foreign origin, invalid session,
  stored-binding refusal and empty read retain their distinct outcomes and
  safe diagnostic stages; no session is revoked.
- Focused strict typing:28 files passed before diagnostics; final six-file
  diagnostic selection passed. The initial final command omitted the existing
  integration-test module used under TYPE_CHECKING, producing import-not-found
  and no-any-return. Including that module resolved the command scope; no source
  typing exemption was added. Ruff check and format passed all35 affected Python
  files. Initial two long lines/format failures were corrected literally.
- Native PostgreSQL18.6 isolated rehearsal passed absent/ended/live mismatch,
  invalid-current/foreign-owner guards, atomic rollback, preserved-data
  projections, complete catalog and restricted profiles. Actual configured
  application/history/research/continuation startup passed on SC23 before
  migration, SC23 after rollback and SC24 after commit.
  Image identity:
  `sha256:4ef4dbc939d61acea57712655ddb4b4ab27419c913f94cca0cd57cb3ea3c2280`.
- Initial native rehearsal attempted the marker SELECT using the migration role,
  which correctly lacks schema usage. The verifier now reads the marker through
  the existing isolated admin role, without granting any permission. Corrected
  runs passed. All three exact slice-owned containers were stopped; synthetic
  artifacts are retained, not claimed deleted.
- Literal insertion preconditions and several guessed read paths failed before
  mutation. Corrected exact anchors/located paths were used. A JavaScript
  preparation syntax error ran no command. A Ruff path-list preparation error
  was corrected to repository-relative paths. Original failures remain recorded.
- Complete local backend/frontend/extension suites and repository-wide dual
  strict typing: NOT RERUN - CI-owned. Focused results are not full-suite passes.
  Offline/native runs made zero production SQL and zero provider HTTP requests.

## Browser evidence

Actual App and AccountSession ran with injected synthetic transport, no Auth0,
provider, database or TLS acceptance. The existing account fixture was extended
with finite read outcomes and the actual interface-language provider.

English/Simplified/Traditional light/dark320/390/640 CSSpx checks passed without
horizontal overflow or clipped notice/retry controls (18 language/theme/width
cells). Keyboard focus, disabled retry, local403/429/503 reasons and successful
read disappearance passed. Final focus was `main-content`; console error/warn
capture was empty. The synthetic call log contained only session/read/capacity
operations, no revocation mutation or research/model operation.

The author's homepage100%/200% confirmations are reused by explicit instruction.
No fresh browser-chrome200% observation is claimed; viewport widths and DPR are
supporting layout measurements only. Desktop and narrow reflow remain separate.

PNG capture timed out at3000ms. The author's JPEG fallback was used; bytes had
JPEG signatures and were saved as.jpg. Relevant local evidence hashes:

| Capture | SHA256 |
| --- | --- |
| Simplified320 light | `6e667528310d1f0c9163d4eebe688245788f1910dd6777fde11fa8c23cda42f8` |
| Traditional320 settled light | `0e9e0c69b7088346f534ecdbf143319ad282f92a529119d1f7ba63e93292cbb9` |
| English320 dark | `13e2f6d504d052fc386149bf635aab963019d0473b7b1430c43fe6635979f2f7` |
| English desktop service failure | `91586134da7826df0a1ef6c7af3004c9462acbc1766647272686228c61be1190` |

Final stable supplemental screenshots: English320 light
`eb45fdf28117335c6e541b3f58a2f48602aae2beaf4eceade37e83a4e7423072`,
Simplified320 dark `a11c814ea4e7a807af0da9743e9b9873f85f7763bad59a59ab214cc4a5c0b66a`,
and Traditional320 dark
`0112e3202e298fee21580797082a841da754cbf80246a6fa29d78df5ba4610e7`.

Initial captures during language-menu/viewport transitions and earlier
top-of-account captures are excluded as notice evidence. Waiting for the actual settled menu
state resolved that capture timing. Network event history reported truncation;
observed resources were local/data/extension resources, but no complete-window
network-capture claim is made. The synthetic transport log is the no-mutation
evidence. Initial broad Vite discovery hit an unrelated legacy fixture's missing
import; limiting this smoke server's entry to its actual fixture resolved it.
Production build/test configuration and dependencies were unchanged.

The hosted main-account tab awaits password input because saved credentials did
not autofill. Reported production403 attribution remains unverified. No repeated
login attempt, password reset, email/code send or paid generation was performed.

## Production adoption checklist and recovery

This is prepared scope, not an execution receipt. Existing migration/login
authorization and valid credential reuse apply within their stated boundaries.

1. Complete material Git/full applicable CI and observe the compatible code Live
   on the existing SC23 database. Confirm the actual Render commit and health;
   automatic deployment must precede migration. SC23-only older binaries must
   not be restored after SC24 commit.
2. In one bounded adoption window, verify current PITR/recovery availability,
   exact SC23 catalog/revision, existing admission settings and zero active
   execution/source/queue work. Do not inspect report bodies. Close research
   admission, drain and stop the existing service before migration.
3. Use the existing migration role for r6ss0054 to r5ir0055 only. The migration
   takes the established password-policy then cost-control lock order, uses
   3-second lock/10-second statement limits and refuses enabled admission or
   live queue/source occupancy. Do not retry a failed production operation.
4. Independently read back SC24 revision, full frozen fingerprint, function
   definitions/ACLs and unchanged row-count/digest projections. Preserve fees,
   old unknown risk, two execution slots, source limits, sessions and reports.
   No account, Auth0, provider or paid-plan setting changes are included.
5. Restore the exact compatible service and original admission setting, verify
   health and perform existing-login read-only affected-path acceptance.
   Read confirmation state through the normal UI; verify current session,
   local failure/recovery and existing saved-content access without generation.
6. Before commit, any mismatch rolls back atomically to SC23 and preserves the
   original admission state. After commit, recover only with the compatible
   candidate or a separately verified forward repair; no database downgrade or
   SC23-only code rollback. Preserve failures and stop the failed operation.

## Documentation and remaining gates

Updated the workflow and identity guide for local optional-read semantics;
README now permits the strictly admitted source-scheduler successor.
Reviewed AGENTS, handoff, docs index, README, architecture/positioning/walkthrough
compatibility entries and their maintained owners. The retired sample path was
resolved through the current samples guide. Provider/report/PDF/sample semantics
are unchanged; no formal PDF rerun or paid three-account generation applies.
The runtime baseline remains production SC23 until an actual adoption receipt.

Current material CI/Git, hosted authenticated readback and SC24 production
adoption are still unrun. The handoff and short ledger own their later status.
Auth0 branding/reset, idle60 and the remaining Goal are not closed by this slice.
