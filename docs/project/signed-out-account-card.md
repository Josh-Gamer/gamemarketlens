# Signed-out account card

Role: bounded implementation and acceptance record. October11 UTC, 2026.
The user's approved follow-up runs after management-center delivery; it does not
change authentication, account rights, registration or the remaining Goal.
Baseline25b835dc was reconciled through fresh native fetch, HEAD/main/origin/main/
FETCH_HEAD/direct remote and GitHub before the clean feature branch was created.
Branch: codex/account-login-card. Delivery and actual CI are not yet complete.

## Scope and owners

Only the expanded, anonymous account page gains the card: maximum640 CSS px,
left alignment, existing responsive width, a semantic login heading and localized
account/report description. The existing button row follows the description with
24 CSS px separation. Registration availability stays accurate and appears once
inside the card as secondary text. Account help remains outside and collapsed.

AccountSessionBoundary.tsx and its CSS Module own presentation; the two existing
Chinese dictionaries own the new description. AccountSession, BffTransport,
login handlers, CSRF/source guards and permission contracts are unchanged.
Other account states, /login and compact research status retain their existing
presentation. Specific expiry/security notices are retained; only the redundant
ordinary Sign in to continue sentence is replaced inside the new card.

SC26/r6am0057 and V3 idle60/absolute4h remain compatible and unchanged. No migration
or Render configuration is needed. Existing CI-gated automatic deployment applies
after delivery. A code rollback restores presentation without a data transition.
No provider, model, quota, two-slot, USD7 or public-registration change is included.

Documentation review retained AGENTS, README, architecture, positioning, report
walkthrough and the relocated legacy sample unchanged: this presentation change
alters none of their stable behavior or boundaries. The obsolete root sample
path was absent; its docs/guides/legacy successor was reviewed instead. Management
post-delivery stale-wording hits are dated history, not current pending claims.

## Verification owners and results

- Worktree Setup schema2 marker and both Node dependency trees exist. Exact
  editable Python authority passed; Node24.21.0 matches the package contract.
  The first preflight used the wrong distribution name, game-market-intel, and
  failed metadata lookup. Inspection found the declared game-market-intelligence-
  agent; the corrected read-only probe passed. No dependencies were installed.
- Local TypeScript passed. Current-worktree process preflight found no running
  Vitest. AccountLoginNavigation, AccountSessionBoundary, accountErrorSemantics
  and LoginLanguage passed49 cases in15.52s with canonical workers/isolation and
  no retries. Existing tests cover deliberate login, stale callbacks, rejection
  and language propagation; no low-impact markup-mirroring test was added.
- The existing loopback19785 synthetic account fixture exercised the actual App
  and account components. It used injected transport, not Auth0 or the live BFF.
  Initial fixture navigation has no product route until Account is selected;
  its intermediate not-found state is fixture preparation, not product failure.
- The same Chrome tab retained the user's established200% state; no zoom command
  was sent. English, Simplified and Traditional cards were checked under that
  state. The card measured640 CSS px and the button gap24 CSS px. This is agent
  in-page acceptance under prior same-tab user-established zoom, not automated
  browser-chrome observation or a fresh user confirmation.
- All nine language/width cells passed at measured320/390/640 CSS px: no page
  overflow or child clipping, with24px button gap. An initial device-metric width
  of320 produced160 CSS px under the retained zoom; it was excluded preparation,
  then calibrated to the actual requested widths. Reflow is not actual100% proof.
- Keyboard Tab reached account help; Enter expanded it. A single deliberate
  synthetic Sign in returned503 with accurate local refusal. Read-only recovery
  added one session read, no repeated signIn. An unsupported raw-CDP key method
  was rejected before input; the documented locator press completed the check.
- Light and dark cards were visually reviewed. Console warning/error list was
  empty. Device metrics were cleared; no browser zoom was changed.
- Final source review found the existing login handlers, busy/epoch guards and
  specific expiry/security notes intact; only expanded anonymous presentation
  changes. The current browser accessibility snapshot exposes the account H1,
  card H2, named Account region, polite status and named Sign in button in that
  order. This is DOM/accessibility inspection, not a claimed screen-reader run.
  No new animation is introduced. No additional runtime test was needed after
  this read-only review; the existing49-case evidence is not relabelled as rerun.
- Native PNG1920x799, valid signature/IHDR/bounded IDAT/IEND inventory, SHA256
  d6d71a81dea47085ffd18bc214825f1db73926cb0f34b12984b2e8538b988732
  is retained in the task-owned external evidence root, not in the repository.
- At13:37-13:46UTC the user returned, explicitly confirmed100% on the same
  loopback acceptance tab and requested all pending checks. The agent checked
  English/Simplified/Traditional cards at1536 CSS px desktop width, without
  changing zoom or using device emulation:640px card,24px action gap, no page
  overflow, clipping or overlap, visible keyboard focus and reachable help.
  Browser warning/error log stayed empty. This supersedes only the earlier
  NOT RUN100% state; it is user-established zoom with agent in-page acceptance,
  not independently observed browser chrome. Existing200% and nine reflow cells
  retain their dates and scope; no blanket waiver was applied.
- One keyboard probe incorrectly targeted a non-focusable heading and timed
  out before input. The corrected button-to-help Tab path passed. One optional
  additional native100% PNG command timed out at3s; it is not a PNG pass and
  was not retried. Existing verified200% native PNG evidence remains retained.
  The100% supplement was also visually checked using the browser screenshot.
- Material commit, actual material CI, FF delivery and hosted acceptance remain
  separate pending gates. Runtime bytes did not change during this supplement;
  the49-case/typecheck results were retained without an unnecessary rerun.
- Complete local runtime suites are NOT RERUN - CI-owned. No real login, password
  reset, model/source request or production quota change ran for this card slice.

The management slice is separately delivered at4cf271b6 with status25b835dc;
its actual business CI38137478850 and docs CI38139364041 passed in their own
scopes. Its gmltest4 check found a long-term exempt account and no allowance form;
no production quota increase was performed or claimed passed.
