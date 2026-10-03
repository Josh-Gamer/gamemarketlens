# Selected edition and verified base-game research

Role: active implementation record for approved item3. Started October1,2026 EDT
from pushed main24fc1d5afa36f83f3681a9fb3585a511ee0dd4ca. No acceptance is implied
by this plan. The twenty-two-item goal and pending human handoffs remain active.

## Intended behavior and exact amendment

A selected edition keeps its own ID, title and version. An explicit IGDB
version_parent may separately identify its base game; similar names, title
stripping and model guesses cannot establish that relationship. Base facts and
reviews must name their subject, while an edition offer must identify its actual
purchase product. A base price must never be relabelled as a Deluxe price.
This implements the author's requested base research plus selected-edition price,
not the earlier selected-product-only limit. It supersedes only that limit for
verified versions with a bounded explicit parent; multi-game collections, updates,
mods and ambiguous relationships remain outside this amendment.

The implementation preserves source admission, current request/byte/time limits,
private ownership, five slots, manual retention, explicit Generate and immutable
old exports. Ordinary missing auxiliary data stays missing. Identity conflicts,
unsafe cleanup and account/session failures retain their existing boundaries.
No credential reuse, production migration or new service is authorized by this
record. Any required database adoption must follow its actual existing contract.

## Implementation sequence

1. Retain and revalidate a typed edition/base relationship in exact-ID preparation
   and collection. Collect bounded parent profile fields in the existing IGDB
   response; keep both origins and distinguish inherited auxiliary bindings.
2. Carry that distinction through synthesis, saved originals, web and PDF readers.
   Shared reviews describe the base game. Existing exact edition products remain
   separately identified. Ambiguous source/product mappings cannot silently bind.
3. Represent concrete edition purchase offers separately from base offers, with
   product ID, price, currency, market and observation time. Keep missing offers
   explicit; extend browser supplements only with a closed validated protocol.

## Verification owners

Focused offline source, identity, scope, original/export and UI regression tests;
full applicable backend/frontend/extension gates in material CI; restricted
synthetic PostgreSQL/HTTP round trips for any changed saved scope; actual web/PDF
and keyboard/reflow acceptance. No synthetic result is live-provider acceptance.
Account A login was resolved; the separate [October2 private acceptance](private-account-acceptance-october2.md)
records the already completed live checks. Installed-extension update/Send remains
pending. Further live tests must respect current authorization and available slots.

## Current state

Steps1 and2 are implemented and locally verified on October2. The typed relationship
survives exact-ID preparation, collection, model input, saved originals, child
regeneration and web/PDF readers. The existing IGDB request collects bounded nested
parent fields; it adds no request or receive-limit increase. Source identities and
inherited bindings are checked separately, including independent edition IDs and
same-AppID base ownership. Malformed parent proofs and ambiguous products fail
closed. Old reports omit the new optional fields and retain their prior meaning.

PDF v12 labels base-game critic/price metrics and chapter scope; the canonical
JSON/Markdown retain exact origins. A base-only price says no verified selected
edition price is available. Step3 concrete purchase-option prices and live edition
acceptance remain open. This is not completion of all item3 or all22 items.
Official IGDB/Steam documentation establishes relationship/product semantics,
not a current price. Git/CI/deployment receipts belong to the handoff.

## Verification on October2

Focused local source/binding/scope groups passed46 cases; inherited six-stream
collection passed2; preparation correction passed2 after the fixture issue below.
Publication/notes/export/inherited/preparation feedback passed17 of18 initially,
then both affected publication cases passed after normalizing extracted PDF line
breaks in the test. No production behavior or assertion scope was relaxed.
Latest frontend typing and30 focused edition/compatibility cases passed.
Earlier focused strict mypy passed23 owners; the later publication/note/test
owners passed3. Latest Ruff lint/format passed31 changed Python files.
Complete backend/Linux/win32 typing, CLI, frontend/extension tests and builds are
NOT RERUN locally - material CI owns those complete gates.

The repository-owned edition_base_pg verifier passed on a fresh isolated current
r6pv0035 database with restricted roles and synthetic transports: preparation,
six inherited streams, generation, save/reopen, unchanged parent, owned child,
and cross-owner denial. No SQL migration is needed for this optional typed scope.
The negative cross-owner preparation produced the expected identity_admission
log; the final verifier exited0. All three task containers were stopped; no
production database, credential, source or model was used by these offline checks.

Synthetic web acceptance used the actual preparation/report components in the
built-in browser:320/390/640 CSS-pixel layouts, English/Simplified/Traditional
copy, light/dark appearances, keyboard TOC focus, disclosure toggle and tab
navigation. Price scope remains visible when detailed limits are closed; Markdown
retains its original subject note. Inspected body/section boxes fit the viewport.
No new network event occurred during the observed local reading interactions.
The fixture disables private actions; it does not accept generation or authenticated
drawers. No new console warning/error followed the final reload. Two earlier
fixture HMR duplicate-root warnings are retained as setup observations.

Explicit-clip native PNG evidence at640x900 passed signature/IHDR/chunk/IEND and
SHA2565047a6700048eea28ad52ce185b6dedb965196c46961cbb10ff6658c14965560.
The initial default capture mixed OS/device and CSS dimensions and visually
cropped the right edge despite fitting DOM bounds; it is not final layout proof.
Explicit CSS clips corrected that screenshot behavior. All screenshots and PDF
renders remain external task artifacts. Real Chrome200% was not independently
verified; no global typography, breakpoint, sticky navigation or dialog changed.

A27-page zero-image synthetic PDF was rendered with Poppler and all pages visually
reviewed. Cover, long selected edition title, metric subjects, price note,
chapters and source appendix showed no clipping, overlap or blank page. This is
local renderer acceptance, separate from the19-page actual no-image download in
the private acceptance record.

## Retained failures and bounded corrections

Earlier feedback exposed an unallowed expanded IGDB request boundary (6 of50
cases); the exact bounded fields were admitted without widening call/byte caps.
A preparation fixture omitted the now-used OpenCritic response (1 of51); its
explicit synthetic route was supplied. Wrong fixture critic access, root-cwd
Ruff classification, a missing backend mypy path and a pytest cache argument
were invocation/test preparation errors, corrected before the passes above.
Frontend unknown-valued closure/property typing required local narrowing;
the final typecheck passes without casts weakening validation.

Restricted-PG attempt1 supplied profile-only fields to a closed identity query;
the fixture now distinguishes identity and profile fields. Its secondary frozen
exception traceback error is retained, not claimed fixed by this slice. Attempt2
used strict Python validation on JSON lists; the verifier now uses strict JSON
decoding, matching the HTTP contract. Attempt3 passed. No failed database was reused.

Browser setup initially omitted explicit file extensions and then aliased React
to a file instead of its package directory. Those external-fixture imports were
corrected; no dependencies were installed. A selector raced hot replacement,
a browser handle was undefined, and read-only evaluation did not expose performance;
fresh state/correct handles and CDP events replaced those unsupported observations.
A PDF verifier initially ran outside the backend tools import root. One changed-file
Ruff command incorrectly stripped a relative untracked path; --full-name corrected
that invocation. Missing-path documentation searches were rerun against actual file owners.
These remain preparation failures, not passed acceptance runs.

Material9018dcf failed CI36964646270/job110705630609:10247 backend cases passed,
one failed and two existing cases skipped; full Ruff and Linux/win32 typing
passed. The unchanged six-stream guidance assertion caught an IGDB coverage
regression: the always-present bounded-source notice was counted as truncation.
Both selected and base projections now preserve the established more-than-one
limitation rule. All79 guidance/edition report cases passed after correction,
with the original complete-coverage assertion retained. Initial local feedback
required a line wrap; a malformed cache option then stopped before collection.
The corrected command used a fresh external root. A prospective documentation
edit containing its old span was rejected before writing. Corrected material
ed17485 was delivered and backend CI36965464844/job110708141781 passed10248
cases/two existing skips,881-file Ruff and684-file Linux/win32 typing. Its
frontend/extension steps were skipped. Subsequent mixed material636dc29 includes
that exact correction; full CI36966492994/job110711271794 passed the same10248
backend cases,902 frontend and155 extension tests, typing, CLI and builds.
No failed build was deployed. Concrete purchase-option prices and live edition
acceptance remain open for item3.

## Denshattack Deluxe selection gap — October3 UTC / October2 local

The author reported that IGDB410845, Denshattack: Digital Deluxe Edition,
is identifiable but its research button is disabled, while the base game is
selectable. The current frontend explicitly requires a bundle record to contain
one valid Steam app ID before selection. The manual Steam review exists only
after preparation and parses app IDs/app URLs. Consequently it cannot recover
a disabled bundle result or represent a Steam bundle/package purchase product.

The [official Digital Deluxe Edition page](https://store.steampowered.com/bundle/79451/Digital_Deluxe_Edition/)
lists Denshattack, its Seasonal Skin Pack and Soundtrack. The
[base game page](https://store.steampowered.com/app/2524850/Denshattack/)
has app2524850; bundle79451 is a separate typed purchase identity. These public
observations establish the product distinction, not an adopted application
binding or a captured regional price. No live report or private provider data
was generated or changed by this investigation.

This remains item3, linked to item24's identity-completion flow, not item28.
Steps1/2 above did not complete purchase-option pricing. Their explicit
version-parent implementation does not yet cover this bundle entrance.
The next implementation must allow an identified edition to enter a clearly
labelled verification flow before report admission; inspect a typed Steam
app/package/bundle link; verify one base game and its own add-ons, including
soundtracks/skins where the source establishes their relationship; and retain
the selected edition and its purchase product separately from base evidence.
Missing purchase prices remain explicit. A base price or base review is never
relabeled as edition-specific, and a manually supplied URL is a candidate,
not proof of the relationship. Multi-game or conflicting bundles remain blocked
with an actionable explanation. Acceptance must cover this reported example,
a package edition, manual completion, missing prices and rejected multi-game/
conflicting candidates through saved web/PDF output. These changes are pending;
the existing disabled result has not been repaired by this documentation.
