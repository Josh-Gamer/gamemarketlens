# R4 - Account UX and Layout-Stable Session Revalidation

## October1 reading-continuity amendment

Current normative amendment: [same-session reading continuity](../../project/session-reading-continuity.md)
allows the opted-in report/research workspace to remain visible and accessible
while a previously confirmed same-epoch session is checked. Form controls and
all private operations remain gated. Account security content keeps the original
hidden/inert behavior. Initial unknown, logout, revocation, hard expiry, failed
checks and changed credentials still discard private content through the existing
session owner. This supersedes only the report workspace's soft-check hiding and
forced-status-focus behavior below. The original dated implementation and browser
acceptance remain historical evidence; all other isolation, portal, request,
deadline and result-release boundaries remain authoritative.

## Original scope and baseline

Approved runtime slice: account presentation, public/private React composition,
layout-preserving soft checks, necessary confirmation portals, focused regression,
main-only direct delivery and bounded acceptance on the existing Render service.
Baseline main: `032f762c02e0b29419c76329561332b52169881c`, tree
`5dc2cbd69a5b80b3a66c8b377e338c0f1fe58d25`, sole parent
`e753d88566a615fa86ec9cee8f5eac966a709391`. Native fresh fetch, local refs,
direct remote and GitHub commit/tree/parent agreed before implementation;
the native moved-main guard was repeated during implementation.

This is distinct from the earlier R4 cross-account isolation acceptance.
Its original observations and R3/R4 preservation records are unchanged.
Delivery, exact-material CI, deployment and live acceptance belong in
[the current handoff](../../../PROJECT_HANDOFF.md); a local pass does not establish them.

## Implementation owners and boundaries

- `AccountSessionBoundary.tsx` / its CSS Module split the stable provider,
  compact account controls and private workspace composition. `main.tsx` keeps
  the original single AccountSession instance and provider lifecycle.
- `App.tsx` keeps brand, public description and disabled-until-confirmed
  navigation outside the private gate. Hard-epoch navigation reset occurs before
  the new private subtree can initialize history. Business state remains below
  the epoch boundary; local mode retains its original entry and behavior.
- `PrivateSessionGate.tsx` measures confirmed height before hiding. An empty SVG
  height attribute reserves geometry without inline styling, copied HTML, private
  text, screenshots, storage or a fixed viewport-height substitute. An opaque
  public placeholder covers the reserved frame; the private section remains
  hidden/inert with CSS-owned display:none and event/lease gates.
- `SessionConfirmation.tsx` and narrow wrappers in RecentReportsWorkspace,
  AutomaticReportRegenerationWorkspace and AutomaticResearchReportWorkspace
  expire body-portal confirmations across checking/observation changes. The
  account confirmation independently checks both epoch and observation.
- AccountUx, AccountSessionBoundary, ForegroundContinuity and reportWorkflow
  tests cover the actual components; existing accountSession, App.reportOnly and
  SteamBrowserHandoffSettlement tests remain verification owners.

No backend, authentication protocol, DTO, database, migration, provider/model,
dependency, CI classifier/workflow, deployment filter or bridge implementation
changes. AccountSession and BffTransport production behavior remain unchanged.

| Presentation | Account actions | Private content |
| --- | --- | --- |
| Initial check | Checking session; no authorization entrance | Not initialized |
| Anonymous | Sign in; no Sign up | Unmounted |
| Authenticated | Signed in, Account & security, Sign out | Available |
| Revalidating | Checking session; existing controls disabled | Hidden/inert, measured space retained |
| Unavailable / hard transition | Explicit Retry on unavailable; disabled in flight | Previous subtree and references destroyed |

Security disclosure starts collapsed. Inventory is fetched only on explicit
request. Session ID, timestamps, manual check and rotation are further folded
under Session details / Advanced. Existing controlled-activation/sign-up services
remain; the protected product supplies no public Sign up action. Logout remains
application-session-only, without claims about provider logout or downloaded files.

Only same-session ID/c1/creation/absolute-expiry confirmation restores a candidate.
Existing touch-field handling, single-flight checks, dispatch/result ownership,
deadlines, pagehide/BFCache, peer invalidation and cleanup remain authoritative.
No polling, retry loop, renewal, automatic intent or provider request is added.
Private focus moves to the public status while hidden. Same-epoch restoration
uses preventScroll only for a still-valid node and absent user focus choice.
Hard invalidation unmounts private state, measured dimensions and focus references.
A previously displayed confirmation must be explicitly reopened after any check.

## Local verification evidence

The affected seven-file selection covers 123 passing tests across the final
focused executions: six files passed in the final combined run and the updated
AccountUx file then passed all 9 cases. An earlier complete seven-file run passed
122 cases before the extra hard-navigation case was added. Tests use real
AccountSession + BffTransport + App, synthetic deferred responses and original
worker/isolation configuration. Complete applicable suites belong to material CI;
no full local duplicate, task-PG or live SDK run was performed for this UI slice.
Both explicit protected and local production builds passed, including TypeScript.
The existing Vite greater-than-500-kB chunk advisory remains visible.

Preserved failures and fixes: early type checks rejected SVG hidden typing and
unsupported Testing Library exact options; conditional SVG rendering and standard
role options corrected them. The initial focused run exposed normal dialog-close
focus/transition behavior, repaired without weakening session gates. Another
assertion confused a native collapsed details descendant with an absent node;
visibility remains asserted. The added history test initially omitted existing
StrictMode history-effect replay; its route-specific fixture now models both
initial requests and asserts no further history request after credential change.
No retries, skipped tests, removed security assertions or timeout changes were used.

The localhost Chrome fixture imports final React owners with only checked-in
synthetic session/history data. Its transport subclass cannot make network calls;
this proves rendered behavior, not HTTPS/BFF transport. The actual transport is
covered by the combination tests. One-shot delayed fixture responses are local
measurement controls, not production polling or production interception.

| Fixed browser scenario | Before / pending / restored height | Before / pending / restored scrollY |
| --- | --- | --- |
| Draft at 768 CSS px | 1022.84 / 1022.84 / 1022.84 | 767.60 / 767.60 / 767.60 |
| Saved synthetic report at 390 CSS px | 9507.10 / 9507.10 / 9507.10 | 6907.20 / 6907.20 / 6907.20 |

Frame top/width also matched in each scenario. The draft node identity remained;
focus moved to account status and returned to the original private node. Pending
was hidden/inert/display:none and had no dialog; the browser accessibility tree
exposed only public controls, and Tab could not enter private content. Resumption
kept the saved report without another list/detail request. Layout width was read
back at 320, 390 and 640 CSS px; no page-level horizontal overflow or out-of-frame
account controls were observed. The 390px session dialog fit its viewport, and
Escape/cancel returned focus to Sign out. Reduced-motion preference was exercised
at 640px; temporary viewport/media overrides were subsequently removed.

The author explicitly confirmed Chrome menu 200% on the approved fixture page.
Under that user-established real zoom, the agent verified account interaction,
keyboard Cancel, a fitting dialog, no page horizontal overflow, pending private
AX exclusion, hidden/inert gates and same-report restoration. This is user-confirmed
zoom plus agent in-page acceptance, not independently automated zoom measurement.
A displayed same-scope regeneration confirmation disappeared across a soft check
and did not return after confirmation; receipt counts showed no intent or report
operation. The inspected local browser console contained no warnings or errors.

A browser activation call stalled and produced no new session request; it is
excluded from foreground acceptance. Early fixture edits remained in Vite's
ignored-directory transform cache; refreshing the fixture module identity produced
the measured records above. No invalid attempt is called a pass. Three real live
tab-return observations remain separate from these local deferred checks.

## Documentation, privacy and remaining scope

Reviewed AGENTS, handoff, README, architecture, frontend README, demo walkthrough,
project positioning and sample report. Only account usage/architecture/current
status documents need changes; positioning and sample report remain unchanged.
Existing historical failures and unrun gates, including the amended G17AG full
regression omission, are preserved. Research stays closed and the configured
model policy stays gpt-5.6-luna; real model/cost configuration was not read.
No source/model requests, downloads, database or cloud configuration operations
are part of local verification. Generated fixture/build outputs are ignored.
The retained Hades and R2 recovery-branch custody deadlines remain unchanged.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
