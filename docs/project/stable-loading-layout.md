# Stable activity feedback and viewport-filling page frame

Role: historical implementation/acceptance, October7–8,2026.
Base5c5f4bfde3ec768c9ccfd0e3b9568ba0456e51e5; original detailed record at
[afe79fc7](https://github.com/Josh-Gamer/gamemarketlens/blob/afe79fc765a4dd823db84218dc9e3f20944adb56/docs/project/stable-loading-layout.md).
Current usage belongs to the [report workflow](../guides/report-workflow.md);
this record preserves component/retention decisions, regression failures and
bounded synthetic proof. It does not close public/admin/A–D/E acceptance.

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

| Owning check | Dated result and correction |
| --- | --- |
| AccountSession/BffTransport | Safe network/service/timeout row retention, filter/focus and no replay; malformed/403 clear rows. Strategy preserves table/scope and gated actions during same-identity check, clears on anonymous/changed/unavailable. Final8 cases passed after changed-account fixture supplied a valid closed receipt including saved_attempt_id=null. |
| First loading selection |54 cases/4 failures: restored aria-busy, replaced two obsolete no-SVG assertions with exact prior-icon preservation, removed unsupported synthetic-envelope field. Next86:83 passed/3 failed at old PDF wrappers; closest-status helper kept the same message assertion, owning PDF13 passed. |
| Final source/UI corrections | Removed stale pre-generation instruction after preparation; three-language unavailable-login copy names Check login status; empty idle strategy status hidden; report opening has one local status. TrialResearchWorkspace/JointReportWorkspace25, AccountUx/TraditionalChinese12 and StrategyResearchPanel/RecentReportsWorkspace/StableLoading23 passed. |
| Build and exclusions | TypeScript and explicit protected build passed:2370 modules,6.36s Vite,327.71KB main-JS gzip; existing500KB advisory retained. No weakened assertions/retries/workers/timeouts. Complete suites were material-CI-owned; no repeated backend/native-PG, live-provider/SQL or formal multilingual PDF generation. Loading UI is not PDF artifact acceptance. |

## Browser evidence scope

The loopback19785 frontend/tools/stable-loading-smoke fixture used actual App
components, strict-guarded synthetic transport/report and one-shot hold/release
controls; it could not call a live BFF/provider. Initial missing revocation-intent
read was added empty. Frozen session times replaced varying creation/expiry
values that correctly triggered hard transitions; those frames are excluded
from soft-check proof. Saved-language availability used a labelled synthetic
translation, not a real translation.

| Scope | Observations and limits |
| --- | --- |
| Frame/reflow | At1280x900 account footer bottom899.99998/document900. Pending, active, anonymous, empty Library and recovery used the real frame. English desktop, Simplified dark320, Traditional light390/640 had no horizontal overflow/out-of-frame controls. Print restored block/min-height0;1280x1200 unavailable/TW pending pages had height/footer≈1200. Overrides cleared. |
| Reading continuity | Network failure kept the filtered row/Open action; capacity stayed protected and no replay ran. Same-session Evidence check retained tab/platform filter/scrollY1888.80005 without list/detail/translation replay. Main height changed26.4px in local status, so no exact-height claim. Language/PDF preparation kept reading; synthetic busy PDF restored manual export. Anonymous removed private title/reader. |
| Recovery/accessibility | Synthetic search/preparation/generation showed phases; disconnected saving stayed unconfirmed with Library recovery and no paid retry. Unavailable confirmation removed private inputs; named Check login status/Enter recovered. Theme Enter/Escape focus passed by snapshot after a wrong aria-label-only probe. System followed emulated dark, reduced motion set animation-name:none, forced colors retained CanvasText border; polite/atomic/busy DOM checked, not screen-reader listening. |
| Final status capture | Settled report-open had one Opening status. pdf-preparing-cn-final.jpg showed retained content and the loading card; it is UI proof, not PDF output. |

On October8 the user explicitly confirmed real Chrome200% in the dedicated tab;
no viewport emulation established zoom. Supporting768x347 CSS geometry is not
independent browser-chrome proof. EN initial, CN dark pending/network/manual
recovery and TW light reopening had no horizontal overflow. Filtering survived
failed refresh/recovery; same-session Evidence/filter remained with disabled
actions. Arrow keys switched Report/Evidence; deliberate tab switching unmounted
the filter and is **not** a preservation claim. The confirmation dialog fit,
Escape restored launcher focus, anonymous confirmation removed private content,
and the final warning/error log was empty.

Inspected JPEGs real200-library-pending-cn-dark.jpg and
real200-pdf-pending-evidence.jpg show status/focus. A stale-frame screenshot was
excluded as network-error proof; library-network-screen.jpg corrected it. One
bounded CDP JPEG timed out. No JPEG was renamed PNG or substituted for a formal
PDF. Task-owned external stable-loading-layout/initial-verification.json and
browser-observations.json retain synthetic evidence, without private/provider
material; this cleanup changes neither artifact custody nor retention.

## Documentation and delivery boundaries

[October8 delivery](../history/milestone_history.md#october8-utc--stable-activity-feedback-and-page-frame)
owns material497bc64, actual CI and Live deployment receipts. This replaces the
record's obsolete ready-for-delivery/handoff-pending wording. At that date SC18,
two slots and USD7 remained unchanged; later production facts belong to the
[runtime baseline](runtime-baseline.md), not this record's old SC19/SC20 plans.
Public registration, paid acceptance and the remaining Goal were not closed.

The workflow guide owns user-facing semantics; this record owns bounded proof.
Contributor/identity/browser/verification and affected public/architecture/sample
guides were reviewed. The retired docs/sample_report.md was resolved through
the maintained sample guide. No executable tag/Release contract applied.
