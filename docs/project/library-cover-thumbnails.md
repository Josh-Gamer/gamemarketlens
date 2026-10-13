# Library cover thumbnails

Role: implementation evidence and bounded amendment for approved item21.
Observation: 2026-10-01. Base:73ff34f0182f44689a2af8781668f0ff6537a653.
Delivery uses codex/library-covers / material commit / fast-forward main / push,
actual material CI and existing deployment, then compact two-file status correction.

## Behavior and boundaries

October8 amendment: [saved-image recovery](saved-image-read-recovery.md) replaces
only the old saved-image acquisition/remount suppression and retry presentation
below. Confirmed absence still has no retry button; transient failures now have a
local saved-only retry. All independent custody and permission constraints remain.

Library rows now use independently authenticated presentation bytes. The exact
POST query `view=thumbnail` selects verified cover, then artwork; absent images
use one accessible missing-image icon. Existing report JSON/Markdown, ownership,
generation, report slots and provenance remain unchanged. Older cached artwork
can display without regenerating a report. A consumed claim with no surviving
cover is not reset or refilled; its admitted artwork or missing-image icon remains.

The ordinary report hero keeps artwork/cover/screenshot priority. New Web
acquisition reserves a cover slot within the same three-image/eight-MiB budget;
PDF retains one hero and up to two distinct screenshots. No new supplier endpoint,
retry, grant, credential, database migration or schema adoption is introduced.
Expiry, deletion, current owner/session and final original-byte rechecks still
govern each release. Thumbnail and hero attempts are distinct in tab memory.

Compact tiles keep a3:4 aspect ratio independent of expanded lineage height.
Covers use contain; wider artwork is cropped inside the same fixed tile.
Image absence does not add noisy retry controls to Library or disable Open/Delete.
The full report retains its manual artwork-permission retry. Compact fallback
and image descriptions use the existing EN/CN/TW catalog. Image URLs are revoked
on expiry/unmount/hard account boundaries. Cleanup registration is renewed for
each hard epoch, including a second invalidation after reauthentication.

This supersedes only Library's old letter placeholder and Web acquisition slot
priority. The previously delivered square-placeholder distortion fix remains a
historical checkpoint. Original image custody, cache claims and source permissions
remain; opening an old report does not guarantee an available image.

## Local and browser verification

Current worktree Setup/dependencies and exact editable Python authority passed.
The first preflight path had a duplicate backend segment and failed before Python
execution; correction used the assigned backend, without dependency repair.
Node24.21.0 matched the manifest. Changed-owner Ruff format/lint and eight-file
strict mypy passed. Frontend typecheck passed. Fifty-nine focused backend cases
passed, including thumbnail priority, absent/screenshot-only images, exact query,
CSRF/owner boundaries, original preservation, bounded acquisition and PDF selection.

Initial focused frontend execution passed24/25; the existing capacity-route
control exceeded its1s lazy-import wait (failed case1.654s). Its subsequent Library
wait already allowed3s. The first capacity wait now uses the same local3s allowance;
interactions/assertions/workers/retries are unchanged. Both owning tests passed
in3.07s total. Final private-image/Library tests passed23, then the four Library
cases passed with repeated hard-invalidation coverage added.

Real Chrome used actual components with synthetic images/account transport,
without live model/source/report requests. EN/CN/TW at measured320/390/640 CSS
widths had no horizontal overflow. Tiles were48x64; desktop877 used68x90.66.
Expanded/collapsed lineage, lazy CSS, keyboard Open then Delete, Enter activation,
missing-image icon and ordinary-check continuity passed. Three initial image
requests stayed three through language changes and ordinary checks. Hard
invalidation removed both loaded images. Console warning/error list was empty.
No global typography/navigation/breakpoint changed; new real200% and native
download acceptance were not triggered or claimed.

The initial browser fixture changed session dates on every check, producing hard
epochs; a later invalidate exposed one-shot cleanup registration. The fixture now
holds stable session dates, and the component renews cleanup per epoch. The new
two-invalidation regression passed. A guessed Traditional button label failed;
the observed actual label resolved keyboard verification. Full-page screenshot
capture timed out; a subsequent viewport JPEG was signature-checked and reviewed.
Its SHA256 is6322e99a7b9fe3f8062a52abb7871c67c92253c379a916ef5a001c00db975dc1.
Synthetic artifacts are retained outside the repository. Literal edit guards
also rejected two non-unique/new-containing-old spans before writes; bounded
anchors resolved them. Initial Ruff wrapping findings were corrected literally.

## Delivery and documentation scope

Initial material7f0a2d5 failed CI36938214771/job110623381558:10171 backend
cases passed (two existing skips),861-file Ruff,669-file Linux/win32 typing and
guarded CLI passed; frontend passed865/868. Three preparation-artwork assertions
found the new accessible placeholder because preparation also uses compact
GameVisual. Review additionally found that the generic compact ratio had changed.
The correction gives Library an explicit thumbnail variant and restores ordinary
compact rendering, without changing any of the three failed assertions.
Thirty-one focused preparation/Library/private-image tests and TypeScript passed.
The corrected EN/CN/TW browser matrix passed320/390/640, keeping Library48x64
and a100x100 ordinary compact control unchanged; keyboard Open-to-Delete passed.
A browser-wide viewport attempt left the measured width877 and was not counted;
same-tab CDP emulation then established each measured width and was cleared.
Historical pre-reload development/HMR console entries were distinguished from
the corrected run. A quoted Git tree expression corrected a PowerShell parsing
error without changing refs. GitHub navigation/status transport errors did not
count as product results; the observed CI failure was independently confirmed.
The corrected screenshot was signature-checked as JPEG and visually reviewed.
Full corrected backend, typing, CLI, frontend/extension and build gates remain
owned by the actual final material CI, not duplicated locally. Production image
results remain unobserved until deployment; the handoff/ledger own actual receipts. No new report, account,
source permission or quota change is part of this slice.

Workflow and backlog describe the new behavior. AGENTS, architecture, root README,
positioning, source support, runtime baseline and sample classification were
reviewed unchanged: this is presentation, not research evidence or public-use
acceptance. The pending items here describe the October1 checkpoint; later
acceptance is linked from the historical task index.

## October2 popup and cover layout

Historical evidence consolidated from popup-library-layout.md
([original bytes at 7f853b1b](https://github.com/Josh-Gamer/gamemarketlens/blob/7f853b1b5332f046cb17e4ebb0f8704907902322/docs/project/popup-library-layout.md)).
These dimensions are the October2 checkpoint; the later
[reader amendment](library-reader-language.md#approved-scope-and-baseline) owns
current cover/loading layout. Extension behavior remains owned by
[extension branding](extension-brand-languages.md).

From ddf06c58, popup width became 400px with a percentage maximum, removing the
100vw intrinsic-autosizing dependency. Covers changed from 68/48px to 120/84px
at the existing 640px breakpoint; 3:4 containment and finite image permissions
were preserved. Missing-icon grid tracks were centered with a 32px icon.
Both typechecks, six Library tests/two files, 33 popup/language tests/two files
and extension build passed without retries or dependency repair.
Synthetic EN/CN/TW, 320/390/640 and desktop checks passed: 84x112/120x160 tiles,
center delta zero, lineage/Manage/Open-to-Delete focus, popup Enter Check/Send
and focus return; ordinary compact preparation was unchanged. No console
warnings/errors or live source/model/database work occurred.
Actual Chrome 200% was **NOT VERIFIED**; ordinary-page width was not installed
popup proof. User reload later confirmed normal installed Chrome width.
Earlier denied extension-manager access was not retried or bypassed.

Native PNG signature/chunk/IEND, disk hash and visual review:

| File (external gml-popup-library-6fa647fc-c418-48c4-9298-300a8ed77f3c) | Pixels | SHA256 |
| --- | --- | --- |
| library-390.png | 390x1200 | 0b674ab438b26f061006e3f69b8170870ab707df5b8dceb46ea58496d69658f5 |
| library-desktop.png | 1100x1100 | f94962469d8b956e5072c501ac7643619e546a619c5440b516ae0abbd886e84c |
| popup-400.png | 400x1080 | 3ea85fcaf2e1ee75c2e5de3da9163dafad9153e0d01391ccfdefb6422e0988ea |
| library-account-a.png | 1920x1850 | c6331cc43a880d9fc1de13ce6dcb2ef0dae4d23842b3d73405cb181211abcc8b |

Material636dc29 passed CI36966492994/job110711271794:10248 backend/two skips,
902 frontend,155 extension,881-file Ruff,684-file Linux/win32 typing, CLI/builds.
Render Auto-Deploy dep-davjn1ojo6nc738lv600 was Live October2.
Hosted renewed account A showed3/5 reports, 120x160 tiles at1536px, icon center
delta below .001px and stable lineage. Two cached 1920px Genshin images loaded;
Hollow Knight retained its missing-image state. Two presentation404s remain
historical unknowns:65ea2156-556f-49cf-9a6f-984bcfc19e5e and
64915633-f985-4f3b-8c65-69eabc5a3a6c. This was not a clean console or fresh
acquisition proof. No report was generated/deleted. Two fixture servers/tabs
stopped; viewport reset and user tabs preserved.

The [October5 final audit](phase6g-r4-r6-handoff-zh.md) subsequently accepted
bounded saved-image miss/acquisition/store/200, separately observed264x352
covers, installed Chrome Send with saved publication and user-confirmed Edge
three-language appearance. It closes only those pending dispositions; the old
404s, unverified zoom and lack of Edge Send evidence remain. The missing retired
sample path was resolved to docs/guides/legacy without claiming a product test.
