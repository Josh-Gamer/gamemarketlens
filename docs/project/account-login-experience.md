# Account page and one-click login — item27

Role: bounded implementation and acceptance record. Observation date: October3,
2026. Initial material fdb2f39 was delivered through native feature/FF/main.
Its complete CI found one obsolete two-click assertion; the correction and
remaining CI/deployment/hosted gates are recorded below.
The [28-item backlog](research-experience-backlog.md) owns approved scope.

## Behavior and ownership

The account page groups current login, expiry guidance and explicitly requested
login records. Dates use the selected locale with UTC; browser/OS names are
presentation labels for observed server families. Unknown values remain unknown.
Technical identifiers and credential replacement stay in collapsed details.
No location, device name, account entitlement or usage value is inferred.

The header login-state control opens a Base UI menu. Signed-in users can open
Account or request current-login sign-out; a separate confirmation explains
unsaved-work clearing, preserved saved reports/downloads and the independent
identity-provider login. Other-login, all-login and advanced credential
replacement actions have distinct copy. Checking disables actions; unavailable
offers a deliberate status check and does not claim the user is signed out.

One deliberate Sign in click visits the existing /login route and starts the
existing hosted authorization once. Direct /login visits remain idle until a
click. The intent exists only in memory, is consumed before dispatch and cannot
be replayed by browser history. Leaving the route permanently cancels the late
departure callback, even if the reader subsequently returns to the old route.
Unmount, duplicate click and changed account observations are fenced.

Presentation owners: AccountMenu, AccountSecurityPanel, AccountPresentation,
accountNotices and useSignInNavigation; App, SiteFrame and AccountSessionBoundary
compose them. PrivateSessionGate changes only its waiting copy.
AccountSession, BFF transport/guards, CSRF, epoch/observation boundaries,
cross-tab invalidation, purpose-bound reauthentication, source permissions,
database/schema and report/cost retention remain unchanged.
Legacy account-specific workspace CSS overrides were removed so the current
account stylesheet owns card widths, headings and spacing consistently.

## Local verification and retained failures

Node24.21.0, the existing Setup-owned sibling dependencies and per-command
current-worktree Vitest process checks were used. No workers, retries, global
timeouts, assertion scope or dependencies were weakened. Complete applicable
suites remain owned by actual material CI.

- Initial seven-file account regression:56 passed,5 failed. Two research-session
  assertions still expected a visible technical identifier/old confirmation
  label; the corrected test explicitly opens the disclosure and retains focus,
  cancel and no-mutation assertions. Two foreground tests queried before the
  actual lazy import finished; they now await that boundary. One password
  first-use test exceeded its5000ms budget at5085ms; scoped navigation queries
  and reused mounted controls reduced cost without changing the budget.
- Corrected researchSession, passwordAbsenceFirstUse, ForegroundContinuity and
  AccountUx group:36 passed in17.64s.
- New AccountLoginNavigation and AccountMenu group:15 passed in6.50s.
  Subsequent TypeScript reported eight TS2769 errors from unsupported RTL
  exact options; redundant options were removed and typecheck passed.
- AccountPresentation, AccountLoginNavigation, AccountUx and TraditionalChinese:
  21 passed in13.04s. This includes selected-locale UTC display, collapsed IDs,
  truthful unknown browser/OS labels and translated completion text.
- The synthetic signup-capability fixture was mistakenly changed to an invalid
  key during preview preparation. The actual guard requires
  public_sign_up_enabled; it was restored and an explicit closed-registration
  assertion added. The final two-file menu/navigation group passed15 in6.45s.
- Final affected TypeScript check passed. The final git diff whitespace check
  also passed after the account-only CSS cleanup and documentation updates.
  At that checkpoint real200%, CI and hosted gates were pending; the later
  author-established200% acceptance below supersedes only that zoom status.

Authoring preparation failures were bounded and corrected: PowerShell rg literal
wildcard error123, missing obsolete/guessed documentation or test paths, one-pair
PowerShell array flattening before an edit, rejected exact-edit anchors retaining
the whole old span, and a Traditional catalog anchor using the wrong existing
word. Failed exact-count checks wrote nothing. Paths were reread and corrected;
no fuzzy replacement, dependency repair or policy workaround was used.

## Browser evidence

An ignored loopback-only preview loads the real App/controllers/components with
synthetic account transport and timestamps. It is clearly labelled offline;
there is no production account/report/source/model request. It is not included
in the protected delivery bundle.

IAB checks on the final account CSS cover English/Simplified/Traditional in
light/dark at320,390 and640 CSS pixels. Each measured state has no page-level
horizontal overflow or horizontally clipped visible account controls/copy.
Expanded technical details and loaded login records also fit. A first geometry
probe included a paragraph inside closed details; a visibility-aware probe and
the actually expanded320px disclosure both passed.

Keyboard checks: Enter opens the status menu, arrows select actions; sign-out
opens a Cancel-focused dialog, Tab cycles through its controls and Escape returns
to the trigger. Cancelling other-login confirmation retains current login.
The menu, long English390px reauthentication dialog and320px sign-out dialog were
visually inspected. Record loading failure recovers only on explicit refresh.
The anonymous click produced session/capabilities/signIn exactly once; explicit
status checking added one session read and no automatic signIn replay.
Checking/unavailable states and their safe actions were separately inspected.

The preview's initial direct optimized-module import produced createRoot-is-not-
a-function; normal Vite imports corrected it. One intermediate HMR update saw a
new import before its matching export was written; a fresh completed-tree load
resolved it. No subsequent browser warning/error was observed in the final
preview checks. These earlier errors remain retained, not relabelled as passes.

Native PNGs were persisted and checked for signature, IHDR, complete bounded
chunk inventory, dimensions and SHA256. Windows-scaled IAB default capture
clipped the surface despite correct DOM geometry; explicit CSS clip rectangles
produced complete native PNGs. The cropped/intermediate captures are diagnostic,
not final acceptance screenshots. No JPEG conversion or image scaling was used.
Chrome's first screenshot command hit its3000ms outer deadline; one bounded
15000ms capture completed and was validated. Synthetic captures and receipts
are retained outside all worktrees under the task-owned temporary directory
`gml-account27-97cadc4e-b06f-476d-acd3-fe198c2c44d5`. The11692-byte
`account27-local-receipts.json` has SHA256
`d60689aacc9741309c50dc68e80e55e6d0401839bcfa09a0790786efbfa29ea4`;
it explicitly keeps actual Chrome200% pending.

## Open acceptance and delivery

The author explicitly confirmed actual Chrome200% in the browser UI on October3.
The agent then checked the same tab without setting or resetting that zoom.
The observed768x319 CSS-pixel viewport is supporting geometry, not zoom proof.
Simplified current-login cards, expanded technical IDs/records, English long
reauthentication content and Traditional dark sign-out passed horizontal reflow.
Menus worked with Enter/arrows/Enter; Cancel initially held focus, Tab reached
confirmation/close, and Escape restored the triggering control. Long English
content remained scrollable: Shift+Tab reached the details and close control,
revealing the heading. Synthetic sign-out followed by the header Sign in action
issued exactly one signIn request, displayed the expected injected503 recovery
entry and focused the login heading. The observed record/disclosure interaction
made no network requests; final console warnings/errors were empty. Preview
appearance was restored to Follow system; the user's zoom was preserved.

The first split keyboard probe showed no confirmation; its cause was not
established, and the complete keyboard sequence subsequently passed. Lost REPL
bindings were reattached to the same tab. The old Vite PID was absent and port5173
had no listener when navigation failed with connection refused. The existing
Vite server was restarted, without dependency changes or zoom reset. Initial
restart filesystem probes accidentally used frontend-relative paths; exact-root
readback confirmed the schema2 Setup marker and both dependency trees. The
read-only probe also named an absent top-level tools directory. These invocation
failures are retained, not product failures or dependency-repair acceptance.

The5955-byte account27-user200-receipts.json in the same external temp directory
has SHA25694a7f66b8a2c2a08a1e6d5f17feb7a24880c3f05d432292bca464192ad36e967.
Native1920x799 PNGs preserve dialog/heading views; the intermediate English
scroll capture is distinguished from the accepted heading view.

Native direct feature/FF/main delivery, actual CI, existing deployment readback
and hosted one-click login/current-login confirmation/cancellation/logout remain
to be observed, followed by compact handoff/ledger status. No new ten-game report
batch has begun. Item27 acceptance remains open; all28 items remain in scope.
The first staged whitespace gate rejected trailing blank lines in this record
and AccountPresentation.test.tsx; both were removed before committing.

## Material CI assertion correction

Initial CI37152462638/job111288973181 on fdb2f39 passed10828 backend cases with
two existing skips,750-file dual-platform typing, lint, guarded offline CLI and
frontend typing. The complete frontend run passed1021/1022 cases and failed the
old App.libraryManagement expectation that one click stops at /login before a
second click authorizes. This was missed in the focused selection; it contradicts
the author's explicitly approved one-click behavior, not a new runtime failure.
The assertion now proves no automatic authorization before a click, one request
after the click, the branded route/heading and no local password input. The
library deletion/capacity regression is retained. Two affected files passed9
cases in11.27s with unchanged defaults, workers, retries and waiting budgets.
Production bytes and accepted browser/200% views are unchanged. Corrected full
material CI remains mandatory; blocked builds/extension steps were not passes.

Delivery inspection retained bounded tool failures: an old CI tab was absent,
two initial GitHub/Render navigations exceeded the tool wait but subsequently
loaded the expected pages, one failed binding left no variable and was replaced
with the observed tab ID, and a live CI UI query timed out. Connector job state
provided independent progress. A read of the user's ephemeral side thread is
unsupported; its subsequent main-thread Goal edit directly confirms the new
27→28→3→14 priority. A retained-span documentation anchor was rejected before
writing and corrected. No credentials, reports or production controls changed.
