# Popup and Library layout correction

Role: bounded implementation and acceptance evidence for items21/22.
Observation:2026-10-02. Base:ddf06c5887f8d4ee44e1e27096513789b82a6b4d.

## Human acceptance defect and change

The author reloaded the branded extension and supplied an installed Chrome popup
that was much narrower than intended, wrapping the brand. The Library screenshot
also showed undersized covers and an off-center missing-image icon. These are
acceptance defects in existing items21/22, not a new backlog item.

The popup body now requests400px with a percentage maximum instead of100vw.
The previous viewport maximum can feed Chrome's intrinsic popup autosizing;
the change removes that dependency. Actual installed-popup recovery still needs
a fresh user reload and observation; ordinary-page width alone cannot prove it.

Library thumbnail columns increase from68 to120 CSS pixels on desktop and
48 to84 below the existing640px breakpoint. The3:4 cover shape, contain behavior,
verified cover/artwork selection and image acquisition limits are unchanged.
Thumbnail empty content now centers its grid track in both axes and uses a32px
icon. This overrides inherited space-between track alignment only for Library
thumbnails; compact preparation remains separate.

## Verification

Current-worktree Setup/dependencies/interpreter authority was verified.
Both frontend and extension typechecks passed. Focused Library tests passed6
cases in2 files; popup/language tests passed33 in2 files with canonical workers
and zero retries. The extension production build passed and refreshed the
existing unpacked chromium directory. Complete backend, both typing platforms,
frontend and extension suites are NOT RERUN locally: actual material CI owns them.

Offline IAB fixtures used actual repository components and the built popup, with
synthetic image bytes and Chrome APIs only. Library320/390/640 widths retained84x112
tiles without horizontal overflow;1100 width retained120x160. Empty icon center
delta was zero on both axes. Lineage expansion, Manage, keyboard Open and following
Delete focus remained usable. The existing compact preparation control was unchanged.
English/Simplified/Traditional labels were exercised. No fresh live image claim,
report generation, deletion, provider/model request or database change occurred.

Popup320/390/640 widths had no horizontal overflow; ordinary-page body width was
400 when space allowed. Enter triggered one synthetic Check and one synthetic
Send, restored their focus, and displayed the appropriate CN/TW outcomes.
Both pages recorded no console warnings/errors. Real Chrome200% was NOT VERIFIED;
no global typography, breakpoint, sticky navigation or dialog changed, and no
evidence attributes the popup defect to zoom.

Native CDP PNG signature/IHDR/chunk/IEND and on-disk SHA256 checks passed before
visual review. Proof root is the external gml-popup-library-6fa647fc-c418-48c4-9298-300a8ed77f3c directory.
library-390.png:390x1200,0b674ab438b26f061006e3f69b8170870ab707df5b8dceb46ea58496d69658f5.
library-desktop.png:1100x1100,f94962469d8b956e5072c501ac7643619e546a619c5440b516ae0abbd886e84c.
popup-400.png:400x1080,3ea85fcaf2e1ee75c2e5de3da9163dafad9153e0d01391ccfdefb6422e0988ea.
All were visually reviewed. Their controls/outcomes are synthetic, not hosted Send proof.

The author was asked to reload the refreshed installed extension. Prior denied
extension-manager access was not retried or bypassed. Fresh native acceptance,
hosted Send and a Library cover cache miss remain open. Public guide review found
no dimension-specific contradiction; the moved sample guide was located under
docs/guides/legacy after a missing-path read. Delivery receipts belong to the
handoff and ledger. No PR/tag/Release.
