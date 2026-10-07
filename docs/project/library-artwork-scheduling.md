# Bounded saved-artwork scheduling

Role: implementation evidence; observation October7, 2026.
Base: b3fabc46b8ddcb9187b48ee6d028972c9f01103a.
Delivery: codex/library-artwork-scheduling, direct fast-forward main.

## Trigger and precise scope

[Attempt11](report-extension-read-contention.md) saved and reopened all three
English reports after a user-confirmed proxy-node change, but visible Library
rows issued a five-thumbnail burst. Four thumbnail503s were retained: one
confirmed database lock_unavailable during visual configuration, three without
an inner-stage diagnostic. This correction reduces that burst; it does not
identify those three stages or prove that every database lock is eliminated.

A tab-local queue belongs to each AccountSession. Only one saved-image request
runs at a time in that session; independent accounts do not share a global slot.
The selected report hero precedes unsent thumbnails, whose order is FIFO.
Pending work is bounded to16 items and30 seconds. Existing transport deadlines
remain; this does not extend model polling or alter server execution slots.

Navigation cancels unsent items. A queued item is not recorded as an unknown
server attempt. Only dispatch records an attempt. Failure/uncertain dispatch
is not automatically replayed; image expiry, original identity checks, session
epoch, no-store bytes and URL revocation remain. Hard invalidation clears queued
work; current account/session authority is reacquired immediately before dispatch.
Duplicate active/pending image keys cannot create a second request.

This supplements the earlier hidden-Library suppression, not the original
image authorization or custody contracts. Missing thumbnails never disable
report reading. No backend/schema/SQL/config/provider/budget/Render change:
SC18, two model slots, USD7 service and existing private-access rules remain.
No new source, model, production image refill or report generation was executed
during this implementation slice.

## Verification and retained failures

- Regression first reproduced five concurrent requests where one was expected.
  That failing baseline is retained, not counted as a pass.
- Final focused run:59 passed in six files, including eight new scheduling cases.
  Covers five-row completion, unsent cancellation,503 release/no replay, hard
  invalidation/blob cleanup, independent accounts, hero priority/FIFO,
  idempotent release, queue/time bounds and duplicate/aborted items.
- TypeScript and production Vite build passed. Existing large-chunk warning
  remains. Dependencies, workers, isolation, retries and toolchain unchanged.
- Built-in browser used actual App/report/Library components and synthetic
  transport/artwork at loopback19784. All five thumbnails completed, peak1.
  Browser lazy decoding of the last row occurred after scrolling into view.
  Navigation during held work dispatched only one thumbnail, cancelled the
  four unsent items and allowed the selected hero to complete; no hidden burst.
- Library and report at320/390/640 CSS pixels had no page overflow or out-of-
  viewport controls. Keyboard Open and Evidence activation, Escape dismissal
  and focus return to the initiating citation passed. Images did not remove
  report content. Reflow widths are not real200%.
- Initial fixture IDs violated equal-timestamp ordering; the production guard
  rejected them. Corrected synthetic IDs preserve that guard. HMR also logged
  duplicate fixture createRoot calls before full navigation. Corrected full
  navigation had no new console warnings/errors and no external resources.
  A DOM-only performance API read was unavailable; documented same-tab CDP
  completed the read. No production rule was weakened.
- Real Chrome200% was not independently verified; this slice changes no
  typography/navigation/breakpoint/dialog layout. Formal trilingual PDF/native
  download and unchanged backend PG suites were not rerun. Actual material CI
  owns complete applicable suites; hosted readback remains separate.

External synthetic evidence: library-artwork-scheduling/baseline.log,
regression.log, browser.json and library-640.jpg in the task artifact root.
JPEG signature FF D8 FF was verified; screenshot SHA256:
88369c116d7889d0065d723af25029e266e7a2af524c71df95964c06d12f4d7b.
Artifacts are retained; no unrelated cleanup or private report copy.

## Documentation and remaining acceptance

This record, the stable report workflow and compact handoff/ledger are affected.
AGENTS, root README, architecture, positioning, walkthrough compatibility entry,
sample classification and runtime baseline were reviewed unchanged: no new report
content, provider support, schema, PDF contract or public access is claimed.
The missing old docs/sample_report.md path resolves through the current sample
classification to the historical legacy example, not a new sample.

Handoff/ledger own actual material CI, Git and normal deployment receipts.
The bounded hosted readback below closes saved-artwork readback only; full
fairness/sustained capacity remains open. Goal remains active; B product work
stays deferred, E separately gated.

## October7 hosted correction readback

Material10d51e8 was independently observed Live before these reads.
At21:01-21:02 UTC primary and Edge accounts returned ten thumbnails200/decoded,
peak one per tab; original/English/strategy/hero and Evidence reads passed.
Original gmltest3 initially awaited expired incognito login. After the user's
login,21:19:38.676-21:21:04.555Z readback returned all five thumbnails200,
264px decoded and peak one per tab; original, English, strategy status and
1920x1080 hero returned200/decoded, Evidence opened and PDF was enabled.
Hidden thumbnails and new generation requests were zero. This supersedes that
specific pending third-account readback, preserving the earlier four503 failures.
It is not a fresh paid generation run, FIFO audit, PDF download or real200% proof.

External minimal evidence contains method/path/status/timing and UI metadata,
without response bodies or headers:
hosted-readback.json SHA256
ddde11b90d98a53446c5b6139369128e8f4160bc742b731193c460e6ea8d423a;
hosted-third-readback.json,21828 bytes, SHA256
b7abf4d7a4e6733f460a61a1a751cdd72a5b3ac49622834349597b6744ce4d2c.
Actual JPEG hosted-report-third.jpg,106852 bytes, SHA256
67b0ce60a008f17b251e5b98d54fa450410e747b05188b0bbfd9ea0f432ad53b
shows the report/evidence viewport; hero decode is separate DOM evidence.
A follow-up scroll used out-of-viewport coordinates and failed without changing
the page; no hero screenshot was created or claimed. Browser ERR_ABORTED after
already validated image200 reflects the bounded reader closing, not a TLS result.
Earlier generation attempt11 and this later correction remain distinct records.
