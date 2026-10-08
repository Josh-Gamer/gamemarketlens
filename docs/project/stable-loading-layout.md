# Stable activity feedback and viewport-filling page frame

Role: bounded implementation record, October7 2026 UTC; final browser acceptance October8 UTC.
Baseline: pushed main 5c5f4bfde3ec768c9ccfd0e3b9568ba0456e51e5.
This is the approved loading/footer slice of the active Goal. It does not
complete public policy, administrator capability, unified reports A–D or E.

## Behavior and owners

The shared ActivityStatus / ActivityIndicator components provide a rounded,
theme-aware bordered card, cyan decorative icon and an actual operation message.
Full and compact forms preserve each owner's status and error meanings; they
do not invent percentages, completion or time estimates. Polite atomic status,
busy semantics, reduced-motion and forced-color styling are explicit.

The component covers lazy workspaces, research preparation, source/Steam
verification, Steam supplement, saved-report opening/refresh, report language,
strategic status and PDF/original export. Account checks reuse the indicator
inside the existing account card. Capacity and compact artwork retain their
appropriately sized existing containers.

The public root uses a column flex layout with 100vh fallback and 100dvh minimum.
Main content absorbs spare height. Header/footer remain normal-flow items;
long pages extend normally. Print restores block layout and removes the viewport
minimum. No fixed footer, page-specific blank filler or fixed content height.

Normal Library refresh preserves previously verified rows only after a service,
timeout or network failure in the same authorized workflow. It labels them as
previously loaded and retains the independent error and manual refresh action.
Malformed responses and access loss do not take that retention path. Existing
pagination behavior is unchanged. A confirmed fresh response remains authoritative,
including a report removed from the active list.

Saved strategic analysis uses same-epoch reading eligibility during an ordinary
session check, rather than transient action eligibility. Its actions still require
current authentication. Existing hard invalidation removes old analysis. The
account/security disclosure remains hidden/inert during a check as required by
the independent identity contract; this slice does not relax that boundary.

No new provider/model/image request, automatic retry, session renewal, report
mutation or schema/permission/capacity change is introduced.

## Local verification and preserved failures

The actual AccountSession/BffTransport tests cover safe Library failure retention,
filter/focus preservation and no replay; malformed/403 responses clear rows.
Strategic table identity, expanded scope and action gating survive the same
identity check, while anonymous/changed/unavailable results remove old content.
The final eight-case owning run passes after the changed-account fixture was
made a complete valid closed receipt (including saved_attempt_id=null).

Earlier focused selections exercised account UX, lazy loading, private reading,
pagination/history, strategy, language, supplement and Steam reviews. The first
54-case run had four failures: missing aria-busy was restored; two obsolete
no-SVG assertions now require the exact previously rendered icons to remain;
one synthetic service envelope contained an unsupported field and was corrected.
The next86-case run passed83, with three PDF helper assertions locating the old
wrapper. The helper now checks the same message in its closest status region.
The owning PDF13-case run passed. Security, focus and no-request assertions were
preserved; no retries, timeout/worker changes or skipped assertions.

Final browser/source review removed the stale pre-generation instruction after
successful game preparation, aligned the unavailable-login instruction with the
actual Check login status button in all three languages, suppressed an empty
idle strategic-status card and left one local status when opening a report.
The affected TrialResearchWorkspace/JointReportWorkspace selection passed25
cases; AccountUx/TraditionalChinese passed12; the final StrategyResearchPanel/
RecentReportsWorkspace/StableLoading selection passed23. Existing focus,
authentication and no-replay assertions remain intact.

TypeScript and the final explicit protected production build pass (2370modules,
6.36s Vite phase; main JS327.71KB gzip). The existing Vite500KB chunk advisory is
retained. The complete applicable suites belong to actual material CI, not a
duplicate local full run. Backend/native-PG, provider
calls, production SQL and formal multilingual PDF generation are not rerun by
this frontend-only slice. PDF loading/error UI is distinct from PDF artifact
acceptance.

## Browser evidence scope

frontend/tools/stable-loading-smoke uses the actual App and all normal product
components with an explicit synthetic transport and synthetic saved report.
It cannot call a live BFF/provider. Every response is checked with the existing
wire guard. One-shot controls hold an operation and release a success/failure;
they are verification controls, not new production behavior.

Initial fixture corrections are retained: the account revocation-intent read was
added with an empty result; session creation/absolute-expiry values were frozen
rather than regenerated on each read. The original varying times correctly
triggered a hard session transition and are excluded from soft-check acceptance.
The saved-language fixture uses an existing labelled synthetic translation to
make PDF availability testable. No real translation is represented.

Current completed observations:
- At1280x900 CSS pixels the initial account footer ended at899.99998px, document
  height900: spare height is absorbed without a gap or extra scroll.
- Initial pending, active, anonymous, empty Library, network/timeout and manual
  recovery render through the real page frame.
- Library network failure keeps the filtered saved row and a usable Open action;
  capacity verification remains protected. No automatic replay.
- Same-session Evidence check keeps the selected Evidence tab, platforms filter
  and scrollY1888.80005px; no list/detail/translation replay. Main height changed
  by26.4px in local status content; no exact-height equality is claimed.
- Saved-language loading keeps Evidence visible. PDF preparation sets busy status;
  the synthetic busy failure restores its explicit retry path without replay.
- Anonymous result removes the private report title and reader.
- English desktop, Simplified Chinese dark320 and Traditional Chinese light390/
  640 checks show no page-level horizontal overflow or out-of-frame product
  controls. These CSS-pixel checks are not real200% zoom.

Additional in-app-browser observations use the same actual components:
- Controlled search, game preparation and generation show their own phases.
  During generation the earlier pre-generation instruction is absent. A synthetic
  disconnected response says saving is unconfirmed and provides Library recovery;
  no paid retry occurs.
- Service-unavailable session confirmation removes private inputs. The recovery
  instruction names the visible Check login status button; Enter recovers the
  synthetic session. Enter opens the theme menu and Escape returns focus to Theme.
  An aria-label-only focus measurement used the wrong naming attribute; the
  snapshot showing Theme [active] is the retained focus evidence.
- Follow system responds to the emulated dark preference. Reduced motion gives
  the decorative status icon animation-name:none. Forced colors preserves the
  card's CanvasText border; the status is polite, atomic and busy. This is DOM/
  media verification, not a claim of a manual screen-reader listening test.
- Print changes the root to block/min-height:0. At1280x1200, the unavailable page
  and Traditional Chinese pending Library have document height1200 and footer
  bottom approximately1200. Temporary media/viewport overrides were cleared.
- The final settled report-open state has exactly one visible Opening status.
  pdf-preparing-cn-final.jpg shows the real loading card above retained report
  content. It is a synthetic UI observation, not a generated PDF artifact.

October8 real Chrome200% acceptance is complete on the dedicated offline page.
The user explicitly confirmed the native browser zoom before these checks; no
viewport emulation was applied. Observed viewport768x347 CSS pixels is supporting
geometry, not the proof of the zoom setting. English initial loading, Simplified
Chinese dark Library loading/network recovery and Traditional Chinese light
reopening show no page-level horizontal overflow. Library filtering survives the
failed refresh and manual recovery. Same-session checks preserve the Evidence
view/filter while the disabled fieldset gates actions. PDF preparation preserves
reading; its synthetic busy result restores an enabled manual export action.
Arrow keys switch Report/Evidence. Switching away unmounts the Evidence filter,
so preservation across a deliberate tab switch is not claimed. The confirmation
dialog fits the viewport; Escape returns focus to its launcher. Anonymous
confirmation removes all private report content. Final console warning/error
capture is empty. Inspected JPEGs real200-library-pending-cn-dark.jpg and
real200-pdf-pending-evidence.jpg retain the visible status cards and focus.
A screenshot command returned a previous frame and is explicitly excluded as
network-error proof; library-network-screen.jpg is the inspected corrected image.
One bounded CDP JPEG capture timed out. Saved screenshots use actual JPEG bytes;
none is renamed PNG. No formal PDF is replaced with a screenshot.

External task-owned evidence directory:
stable-loading-layout under the current chat attachments, including
initial-verification.json and browser-observations.json. Raw private account/
provider material is absent. The synthetic server is loopback-only, port19785.

## Documentation and delivery boundaries

Reviewed mandatory contributor/identity/browser/verification modules, current
handoff, README and architecture/positioning/walkthrough compatibility entries.
The missing old docs/sample_report.md resolves through the maintained sample
classification guide; historical artifacts remain unchanged.

The workflow guide describes stable loading/retention semantics; this record owns
bounded implementation evidence. Current Git/CI/deployment status belongs to the
handoff and one short ledger entry. Fresh native and connector main agree at the
baseline during verification. Feature codex/stable-loading-layout is ready for
normal direct delivery after the completed local/browser gates; actual material
CI and deployment readback are recorded in the current handoff.

Production remains SC18, two execution slots and the existing USD7 Render tier.
SC19/SC20 production adoption/recovery enablement, public daily parameters and
paid acceptance remain separately bounded. The overall Goal is incomplete;
no public signup change.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
