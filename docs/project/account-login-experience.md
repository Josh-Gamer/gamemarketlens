# Account page and one-click login — item27

Role: bounded implementation and acceptance record. Observation date: October3,
2026. Initial material fdb2f39 was delivered through native feature/FF/main.
Its obsolete two-click assertion was corrected in97d3a84; complete CI, deployment
and hosted critical flows passed. The subsequent layout/clarity follow-up and
its distinct acceptance gates are recorded below.
The [28-item backlog](research-experience-backlog.md) owns approved scope.

## Behavior and ownership

The account page presents the current login once, with expiry guidance and a
single ordinary Sign out action. Other login management is folded by default;
requested records omit that same current login. Sign out everywhere stays inside
this less-common management section and explicitly includes the current browser.
Dates use the selected locale and viewing device's zone with an offset; original
UTC instants remain in datetime/title attributes. No stored deadline changes.
Browser/OS labels appear only for already-recorded families; absent fields are
not shown or inferred. No new client metadata is collected. Technical identifiers
stay collapsed; the manual credential-replacement button is removed. The
underlying rotation path remains available to existing security logic. No
location, device name, account entitlement or usage value is inferred. This follow-up supersedes only the first
delivery's UTC-only display, duplicate record, unknown labels and action layout.

The header login-state control opens a nonmodal Base UI menu. Its translated
labels share a grid-sized footprint across all four states, preventing navigation
movement during checks. Language, account and theme menus leave page scrolling
alone and share the established raised-paper appearance. Account remains in the
main navigation; the signed-in status menu offers only current-login sign-out.
Confirmation explains unsaved-work clearing, preserved reports/downloads and the
practical possibility of signing in again without entering a password. Other-login
and all-login actions have distinct copy. Checking disables actions; unavailable
offers a deliberate status check and does not claim the user is signed out.

One deliberate Sign in click visits the existing /login route and starts the
existing hosted authorization once. Direct /login visits remain idle until a
click. The intent exists only in memory, is consumed before dispatch and cannot
be replayed by browser history. Leaving the route permanently cancels the late
departure callback, even if the reader subsequently returns to the old route.
Unmount, duplicate click and changed account observations are fenced.

Presentation owners: AccountMenu, AccountSecurityPanel, AccountPresentation,
accountNotices and useSignInNavigation; App, SiteFrame and AccountSessionBoundary
compose them. PrivateSessionGate retains measured same-epoch space and uses an
in-flow decorative skeleton while the single status notice announces checking.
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
writing and corrected. That inspection changed no credentials, reports or
production controls.

## Corrected initial delivery and layout follow-up — October3

Corrected97d3a84 CI37153214262/job111291174377 passed10828 backend cases/two
existing skips,1022 frontend cases,162 extension cases,750-file dual-platform
typing, lint, guarded CLI and production builds/loader. Existing Render deployment
dep-db0msvuq1p3s73ei5v1g became Live at that SHA on October3 21:08:39Z.
Hosted accountA passed one-click account/header Auth0 entry, two authorized
saved-credential logins, current-login sign-out, Cancel/Escape/focus return and
requested records. No report generation/deletion occurred. The external3199-byte
account27-hosted-receipts-v2.json has SHA256
59a4f07deef1da06a2f0b172047cdfbcfd52852d65d088f992d219fa768a46fc.
It retains a tool timeout, lost menu and excluded unexpected-home capture;
their causes remain unknown. These passes supersede the earlier pending initial
delivery gates, not the author's subsequent feedback.

The author then reported whole-page shifts in both account and theme menus,
status-label width changes, repeated current-login records, unclear sign-out
choices, UTC-only dates and unknown browser/OS labels. Both HTTP entry points
currently supply SafeBrowserClientMetadata(None, None): this is absent metadata
collection, not proven browser-recognition failure. This presentation correction
collects nothing new and hides absent families. The installed Base UI modal menu
default locked body scrolling: the hosted hero moved7.5 CSS pixels while client
width changed3041→3072. Both menu roots now opt out of modal scroll locking.
Authentication checks and confirmation dialogs retain their existing boundaries.

Five affected frontend files passed47 focused cases in16.07s; final TypeScript
build and whitespace checks passed. The first typecheck caught passing t directly
to Array.map; an explicit unary callback corrected TS2345. Existing workers,
isolation, retries and time budgets were unchanged. No local full suite was
substituted for mandatory material CI.

Offline UI acceptance measured eight page regions before/open/after both desktop
menus: navigation, hero text/actions and footer retained their positions/widths.
English/Simplified/Traditional all four header states had identical geometry;
the Simplified delayed check transition also passed. All18 light/dark reflow
cases at320/390/640 CSS pixels passed without horizontal clipping, including
expanded other-login management. After renewed author confirmation of actual
Chrome200%, the account menu and three-language dialogs passed enlarged layout,
keyboard, Cancel focus and Escape return checks. This is not native PDF200%
acceptance. Temporary viewport overrides were cleared; user zoom was preserved.
The29982-byte account27-followup-offline-receipts.json in the existing external
account27 temp directory has SHA256
21272949c5444a9a7e7b72840caa38bdb9d08205c606a8dcc6f24b4e43bc72e6.
Native PNG receipts include the211818-byte1920x799 Simplified enlarged dialog,
SHA256d21e0504f33b81c5c36e2def1eab02a57a14961d7b3642f8e3ee16e8a48136ad.

Retained follow-up tool failures: a mapped-file write failed with unchanged
preimage verified against HEAD plus the one prior exact import edit; after two
seconds the first identical retry succeeded. Retained-anchor edits rejected
before writing, absent guessed stylesheet/source paths, and unsupported read-only
Intl/checkVisibility probes were corrected using exact paths and DOM geometry.
An initial menu locator used the aria-label instead of its trigger-derived
accessible name. A pre-render geometry read was excluded. English delayed-check
waiting timed out and is not claimed as a successful live transition; deterministic
four-state comparisons passed separately. A split mouse sequence did not open a
dialog, cause unproven; a complete keyboard sequence passed. A resumed fixture
URL omitted /dist and safely showed configuration failure without API dispatch;
the exact fixture path passed. Earlier dialog probes read focus before settling;
subsequent explicit reads confirmed Cancel/取消. No failure was relabelled passed.

The guide and backlog align this approved refinement within item27. Entry/public
architecture, positioning and walkthrough were reviewed without a new schema,
provider, collection or public-access claim. docs/sample_report.md is absent;
the current report guide owns the account workflow. Full follow-up material CI,
deployment and hosted readback remain required. Item28 and the new ten-game batch
remain on hold pending completion of this item27 follow-up.

Follow-up materialc4e6d9939d8c4240a601b7ee30d12be8c598e88a was delivered
feature/FF/main. CI37156702197/job111301454323 passed10828 backend/two existing
skips,1026 frontend/86 files,162 extension/15 files,750-file dual-platform typing,
lint, guarded CLI and all build/loader gates. No retries or skipped assertion.
This supersedes only the preceding pending follow-up CI state.

While that run completed, the author observed the short English Signed in label
looked left-heavy within the reserved longest-label width. One CSS text-align
correction centers it without changing the112.8px button width, arrow or navigation
position. The author renewed Chrome200% confirmation after the preview returned
to a wider display. At768 CSS pixels, menu open/close retained geometry, keyboard
sign-out opened its dialog with Cancel focused, and Escape restored the trigger.
All36 three-language/four-state/320-390-640 reflow cases passed; temporary viewport
overrides were cleared. The11253-byte external account27-centered-label-receipts.json
has SHA2568f2ba1d036ad4d129525a4f7370514bb77b32fc4259a57e66352dd5585357925.
The277050-byte native1920x799 centered-label PNG has SHA256
4eaceea1fb0bb951f3cb9cc8091c6a59a0bdc5ff6023eca45e7faf9bf8d533f2.
No unit suite repeats were needed for that CSS-only adjustment; its material CI
and hosted acceptance subsequently passed as recorded in the handoff.

## October4 supplement — unified menus and checking layout

This approved supplement uses the existing theme/status appearance for language
selection, removes the redundant account-menu destination and manual credential-
replacement button, and changes no authentication, schema or provider boundary.
The current baseline remains r11tp0040/SC10. The backend rotation path and its
CSRF/deduplication regression remain; no credential rotation was performed.

The clipped state was reproduced when entering Account during an ongoing check:
the old measured spacer had zero height, while an absolutely positioned placeholder
was clipped by overflow:hidden. The replacement grid lets the skeleton establish
natural height while retaining previously measured same-epoch space. Checking is
announced once, with an aria-hidden spinner and skeleton; reduced-motion disables
rotation. Private content remains hidden/inert until the existing checks finish.

The canonical eight-file local run passed105/106 cases. The saved-report language
case exceeded its unchanged5000ms budget at5122ms. Scoping/reusing mounted report
and preference-menu queries preserved every assertion and reduced DOM-query cost;
the owning ReportLanguage file then passed23 cases in5.85s (3.03s test time).
The other seven already-passed files were not needlessly repeated. Protected tsc
and Vite build passed; the existing chunk-size advisory remains. No dependency,
worker, isolation, retries or timeout changes. Full material CI remains required.

The final offline preview exercises real components with synthetic transport.
All18 three-language/light-authenticated/dark-checking observations at320/390/640
CSS pixels had no horizontal overflow. Desktop before/open/after measurements of
41 homepage elements were identical for language, theme and status menus.
Keyboard radio selection, Escape focus return and the single Sign out menu item
passed. Same-page checking retained694.28125px measured space; entering Account
with an unmeasured zero-height spacer gained168px natural frame height, above the
footer. The final native390px-view loading PNG has SHA256
281a945ca91dea0e3433c6a6a23363bfde6a09bc494a7a856ef6f0419d10f4ec.

After the author's fresh explicit Chrome200% confirmation, no zoom or viewport
override was changed. At768 CSS pixels, compact language/theme controls, English
dark confirmation, Cancel/Tab/Escape focus, Traditional navigation and Simplified
loading passed in-page reflow. Reduced-motion computed animation:none. The final
console had no warnings/errors. A fresh bounded synthetic held/finished check
made zero network requests, without event truncation; the earlier long-lived
network cursor had been evicted and is not complete-history evidence. The fixture
also recorded no blocked fetches. No production source/model request occurred.

Native PNG signatures, IHDR dimensions, bounded chunks, readback and SHA256 were
checked. The1920x869 final enlarged loading view is172219 bytes, SHA256
9ce36f14b02258de0be7d1ad1c4c06b4de90b3305fe67323e5f56ad29d8f5b61.
The external144439-byte account27-menu-loading-receipts.json has SHA256
64cae746729c083ff2eb05613f9099508d5202778725d5e02edd59451116bd00.
It is retained in the existing task-owned account27 temporary directory. No
private account data or captures are added to Git.

Preparation failures remain distinct: the synthetic session initially omitted
the required paired revocation flag and was corrected; an incorrect metadata
package-name probe and guessed paths were reread correctly. Exact-edit empty or
nonunique-newspan postconditions failed after intended writes; immediate complete
diffs verified those bytes without replay, and the helper was hardened before
later edits. A large native capture timed out; bounded native captures passed.
An early cropped view and a user200 screenshot showing an unexpected compact
menu despite a later closed-menu DOM state were excluded, cause unknown. A later
complete same-tab view passed. No capture or gate failure is relabelled a pass.

The earlier activation-after-logout navigation failure and post-resume anonymous
observation retain unknown causes in the item28 record; this presentation slice
does not claim to fix them. Entry/architecture/positioning/sample guides were
reviewed; only the workflow, backlog and this primary record need content changes.
The historical docs/sample_report.md path is absent. The handoff and compact
ledger correction own delivery/CI/deployment and hosted readback. Known
PDF/translation and edition work still precedes the ten-game batch.

## October4 supplement — current email and effective capacity

Implementation and bounded offline evidence, observed October4. This supplement
adds the current verified account email to Account and the expanded status menu;
it preserves prior layout/login work and narrowly amends the BFF email exclusion.
The owner-bound identity read rechecks the active session inside its database
transaction before reading at most two identity rows. Only a single verified
same-owner identity is shown. Missing/unverified/ambiguous data yields null;
foreign-owner or revoked-session data fails closed. Authenticated bootstrap and
rotation remain private/no-store; anonymous responses and inventory gain no
email. Rotation projection failure clears the now-obsolete cookie. Database
projection runs in the existing worker-thread operation/cancellation boundary.
No schema, Management API, enrollment or authentication-grant change.

The browser accepts the compatible old envelope or the new bounded email field,
hides email during checks/hard transitions, and ignores old-account completions.
The header trigger stays fixed-width. Expanded text wraps at254 characters;
viewport-bounded menu scrolling keeps the Sign out action reachable. Preparation
and related capacity copy use the server's effective limit, never an email list:
ordinary accounts keep five slots, exempt accounts see saved count/no storage
limit, and unavailable capacity makes neither claim. Supplier/service limits and
manual retention remain. Misleading latest-five protected-history copy is removed;
the local-only recent-five listing and public-registration explanation remain.

Local feedback passed86 backend cases, six-file Ruff/focused typing, and the
final13 email/capacity cases. Other affected session/menu/language/pagination
files passed in the initial49-case selection except two new fixture failures.
The fixture incorrectly returned bootstrap data for revocation intent, then reused
one deferred response for two generations; targeted corrections passed all seven
identity cases. A TypeScript mock signature error was corrected without weakening
assertions. Protected tsc/Vite build passed; the existing chunk-size advisory
remains. Final CSS-only height correction was verified in-browser; complete
backend, frontend, extension, typing, lint, CLI and build gates are CI-owned and
NOT RERUN locally. No live model/source/account operation occurred.

Offline actual-component acceptance passed18 three-language/two-theme long-email
observations at320/390/640 CSS pixels, with identical page geometry on menu toggle,
plus nine capacity-state/width cases. Checking clears visible email; Cancel and
Escape return focus. Initial pre-settlement layout samples are excluded. The
author explicitly confirmed Chrome200%; its final768x319 CSS viewport exercised
all three languages, both themes, longest email, ordinary/exempt/unavailable
capacity, keyboard Sign out/Cancel and focus return. A real short-height defect
was found: the menu exceeded the viewport by7.8px. Border-box maximum available
height and internal scrolling corrected it; the final menu bottom314.6 fits319.
Three affected320/390/640 checks then passed again. No Chrome zoom override was
used; temporary in-app viewport overrides were reset. Console warnings/errors0.

The external account-identity-browser-receipts.json SHA256 is
b182ff8cb460c55436a33572280d74a95e597267894a3a00d4299d7d28651ed6.
Final native1920x799 email-200-final.png is210801 bytes, SHA256
 a50ff72c8f599743b5985f6919c8da5db88813bb19e19db80894de33b1b93e2f.
PNG signature, IHDR, chunk bounds/CRC, readback and visible content passed.
Earlier timed-out Chrome capture and clipped/corrupt in-app capture attempts are
excluded, not passes; a bounded final native capture succeeded. Synthetic emails,
fixtures and screenshots remain in the task-owned ignored/external area, not Git.

Preparation errors retain their outcomes: guessed paths/globs were corrected;
one Traditional catalog mapped-file write failed unchanged, then its identical
bounded retry passed after full-diff verification. No cause beyond the actual
mapped-file error is inferred. A connector commit read's missing parameter was
corrected and reconciled with fresh native authority. Root/README/architecture/
positioning/walkthrough/sample-path review found no other affected public scope.
The handoff records actual Git/CI/deployment/hosted status separately. The revised
nine-report/27-language-version batch remains0/9, pending multilingual work.
