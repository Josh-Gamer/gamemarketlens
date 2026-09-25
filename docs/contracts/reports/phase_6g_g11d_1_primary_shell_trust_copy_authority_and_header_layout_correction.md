# Phase 6G-G11D.1 — Primary-Shell Trust Copy, Current-Authority Reconciliation, and Header Layout Correction

## Classification and exact baseline

Classification: approved frontend-led runtime correction, repository-wide current-
authority reconciliation, current-main screenshot refresh, and responsive header
regression closure. It adds zero primary user story, API operation, health
capability, provider request, report source, successful report schema, persistence,
or history behavior.

The exact starting pushed `main` is
`3771b082212da88c0c552d8dddd3beb85079d9c7` (`chore: update frontend audit
dependencies`), tree `c27ea4bcd8cd6c09276ccdd1d28349d1d81215be`, with sole
parent `fe51af8214c03504c7421af83d028a4722983ba1`.

## Approved correction and current runtime truth

Ordinary `Research a game` uses one explicit Search, one
`POST /api/game-identities/matches/resolve`, one provider-neutral aggregate result,
and explicit selection of one unified game match. The selected identity dispatches
the existing G4 operation for IGDB-only, G11B for Wikidata-only, or G11C for a
combined/one-source-partial profile. Only a selection with an exact IGDB member may
create the existing zero-request Steam binding and use G10B. The compatible profile
and Steam-backed results remain separate current-result families; Steam does not
claim or add Wikidata. Inventory remains exactly 23 method/path operations and 22
health capabilities.

The shell defect was a stale header sentence that reduced the ordinary report to a
one-source profile. The corrected trust copy tells the user that one selected game
may produce an IGDB, Wikidata, or combined profile, while a separate bounded
English/Simplified-Chinese player-feedback result requires an exact IGDB member.

## Header layout invariant

The header must preserve all brand, action, and health information without overlap
or page-level horizontal overflow. `Advanced tools` stays on one line; the primary
text column can shrink; health details wrap inside their container; desktop reflows
before the 640-pixel mobile breakpoint; and at 640 pixels or below the action and
health areas form a lawful vertical layout. Keyboard, focus, accessible names, URL,
history, and browser-storage behavior remain unchanged. Repository-authored styling
remains in external CSS Modules.

## Authority audit and screenshot refresh

The audit reviews stable/public/architecture/demo/index and G11 family contracts,
classifying each relevant search hit as a current contradiction, historical
delivery-time truth, planning baseline, frozen Release evidence, or superseded
contract needing a concise follow-through notice. Historical commits, milestones,
tags, and Release evidence are not rewritten. README current-product prose states
that v0.8 is the latest published fixed Release checkpoint while pushed `main`
contains the later G11D ordinary journey.

The current README visual evidence is refreshed with two loopback-fake PNGs: the
provider-neutral research route, and the distinct profile/Steam result families.
Existing Structured Review evidence remains for Custom Analysis; v0.7 and v0.6
images remain clearly historical. No credential, private data, live provider, or
real Steam page is used.

## Verification and delivery contract

Required verification includes Ruff format/lint, strict mypy, focused and full
clean/hostile pytest, exact operation/capability inventory, frontend typecheck and
focused/full default-parallel Vitest plus build, unchanged WebExtension regression
gates, Markdown/link/Mermaid/encoding/static checks, loopback browser acceptance at
320/390/640/1024/1280/about-1440 CSS pixels, and real Chrome page zoom at exactly
200%. Screenshots are captured only from the verified current source and inspected
for privacy, dimensions, bytes, and SHA-256.

Delivery is direct fast-forward only: local-only feature branch, material commit,
fast-forward `main`, first push/read-back, compact status correction limited to
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`, second push, and final
native/direct/GitHub reconciliation. No remote feature branch, pull request, merge
commit, tag, GitHub Release, or Release metadata is part of this slice. Exact
material and post-delivery identities belong in the two status surfaces after push.

## Explicit non-goals

G11D.1 does not implement G11C Markdown escaping, brand/logo/favicon/motion work,
G11E, a true unified IGDB + Wikidata + Steam report, agent assistance, automatic-
report persistence/history/refinement/regeneration/comparison, Project Records
reinterpretation, new retention policy, provider access, WebExtension production
behavior, dependency upgrades, package/config changes, or deployment.

## Material verification evidence

The verified material tree corrects the shell trust line and uses a two-column
header grid that reflows to one column at 980 CSS pixels. `Advanced tools` has a
header-local `white-space: nowrap` rule; health details use safe wrapping. Exact
320/390/640/1024/1280/1440 CSS-pixel checks found equal document/body client and
scroll widths, no header-child overlap, and no internal action-label wrapping.

The loopback-only current-main screenshots are:

| Asset | Viewport | PNG dimensions | Bytes | SHA-256 |
| --- | --- | --- | --- | --- |
| `docs/assets/current/react-provider-neutral-research-route.png` | about 1440 × 1600 CSS px | 1432 × 1591 | 865702 | `20a442c5a8164baafe2c44d02a3bc9e099c36517fda222d45e86702a24b40b44` |
| `docs/assets/current/react-profile-and-steam-result-families.png` | about 1440 × 1600 CSS px | 1432 × 1591 | 863246 | `d25b6315045c9df4b152f4b0c9a561f201533b98eadfd18ff95e742024a84c27` |

Both contain synthetic loopback material only. No private path, username,
credential, cookie, browser state, provider response, or live-provider content is
visible. Exact material and post-delivery commit identities remain owned by the two
status surfaces after push.

## Later current-main screenshot follow-through

The two hashes above remain frozen historical evidence for G11D.1 material commit `980a06791b63c795ef865c9fa3b471755ff8d55d`. The approved later G11D.2B slice refreshes the current-main bytes at the same two asset paths and owns their new dimensions, byte counts, and hashes; this historical G11D.1 evidence is not rewritten.
