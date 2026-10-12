# Private artwork loading alignment

Role: bounded implementation and acceptance record. October12, 2026 UTC.
This is not a production adoption or completed Goal receipt.

## Scope and cause

The report-owned image component placed ActivityIndicator and text directly in
one paragraph. Its inherited icon top margin and missing layout gap caused the
reported crowding and vertical offset. Preparation artwork already uses a
separate ActivityStatus layout.

The private image loading paragraph now uses a scoped flex row, a .625rem gap
and centered alignment, clears the decorative icon's inherited top margin, and
wraps its text in a shrinkable span. Both initial permitted-artwork loading and
saved-only image reading share this presentation. No request, cache, permission,
retry, fee, database or provider behavior changed.

## Evidence and remaining gates

- Based on reconciled native and connector main efc6cd72b1acd10bb90187ab1ae614adb870358f.
- Existing privatePresentation, savedImageRecovery and libraryThumbnails:
  3 files / 40 tests passed, canonical Vitest defaults, zero retries.
- Frontend typecheck passed. Complete suite/build: NOT RERUN - material CI-owned.
- Offline real-component saved-image waiting preview: 10 CSS px gap, centered
  icon/text (center difference below .01 CSS px), no page overflow in the
  observed 768 CSS px viewport. This viewport does not prove browser zoom.
- Native PNG preview: 1920x869, 173874 bytes; signature, IHDR, bounded chunks and
  disk readback verified. SHA256:
  dd8e9ea0e1f6af455cbbb14e4054667fcbd6bb6e85821f340706d1e407f236fc.
  Initial screenshot capture exceeded its 3-second command wait; a bounded
  15-second observation succeeded. The first attempt is not a passed capture.
- User-confirmed actual 100% and 200% passed in the same Chrome report tab:
  English, simplified and traditional text, 10 CSS px gap, icon/text centers
  within .01 CSS px, no clipping or page overflow. The read-only fixture kept
  the real component waiting; no synthetic width was counted as browser zoom.
- Nine language/width checks at measured 320/390/640 CSS px passed. Light/dark
  rendering and keyboard language selection/focus passed; viewport override
  and temporary dark theme were restored. Finishing the held response loaded
  the 1200-pixel synthetic image and removed the status. Request log contained
  no new research or model request, and browser console had no errors.
- Verified native PNGs: 100% traditional, 1920x799/262241 bytes, SHA256
  9f135607174cd14b73135c494edd66cb74f01fe5040b5851c2fc296086535b97;
  200% dark simplified, 1920x799/176662 bytes, SHA256
  71d84f84420775ac0a411656fdcf3e7ec53da28e9a10aa02aac1a381c9969017.
  Signature/chunk bounds/IEND/disk readback verified. An initial responsive
  override measured 160 CSS px because browser zoom remained 200%; it was
  corrected to the independently measured required widths, not counted as320.
  A direct Theme locator at200% found no button because the header collapsed;
  the actual Menu/Theme controls were used. Neither preparation miss is a
  passed interaction or a claimed product defect.
- Fixed material Git/CI and hosted readback remain pending. Only the two UI
  files and this record belong to this immediate delivery. In-progress B
  backend changes remain outside its commit.
- The script-listing probe initially ran from repository root and returned
  ENOENT (no root package.json); corrected frontend invocation succeeded.
  This preparation error was not a product test or dependency repair.

The user supplied a newly generated Resident Evil Requiem report in the main
account for necessary future read/reopen/export acceptance. Its availability is
user-reported here, not yet a new hosted readback. No report was generated or
deleted by this slice. Earlier deleted-report evidence remains historical.
The existing B integration and original Goal remain in progress.

## Documentation and delivery boundary

AGENTS, handoff, README, architecture entries/current guides, positioning,
report walkthrough and relocated legacy sample/screenshot classification were
reviewed. Their behavioral claims do not change for this presentation-only fix;
only this record and the subsequent compact handoff/ledger receipt change.
Schema remains SC29/r6an0060; provider and PDF contracts are unchanged. No new
PDF download or real generation acceptance is required by these CSS/markup bytes.
Direct FF delivery uses the existing codex/competition-product-integration
branch with an explicit three-file material index, leaving B edits untouched.
