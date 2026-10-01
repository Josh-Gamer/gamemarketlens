# Login, library and research usability

Role: bounded implementation and acceptance record for the user-approved UX follow-up.
Baseline: pushed main `995acab02c7dc51232b4e054b2e9590309e62d94`.
Observation: October1,2026 UTC. Git/CI delivery state is maintained in the handoff
and short ledger; this record does not claim production application acceptance.

## Scope and verification ownership

- Auth0 hosted-login branding and the user-approved `login.gamemarketlens.com`
  domain, with a branded application `/login` entry.
- Library management toggle, explicit row deletion through the existing dialog,
  refreshed capacity and focus restoration; research keeps library navigation.
- Research selection explanations and preparation focus; subsequent user feedback
  adds edition/base-game handling, collapsed alternative results, preparation images
  and contextual Steam binding/supplement guidance.
- Clarify Simplified Chinese Steam-page acquisition limits and omit full stops
  from Chinese application headings. Original reports/source content are not copy.
- Local owners: App/account controls, library/history UI, research selection,
  preparation/supplement UI, translations and protected web routes. Use focused
  frontend regressions and affected backend route tests with type/lint checks.
  Actual material CI owns complete offline suites, both typing targets and builds.
- Browser acceptance: keyboard/focus, confirmation/cancellation and session
  boundaries; 320/390/640 CSS-pixel reflow and applicable real-zoom policy.
  No live research generation, provider collection, real report deletion or
  credential handling is a test. Schema SC3/r4pa0030, provider permissions and
  canonical report bytes remain unchanged by this first presentation slice.

## Implemented presentation and continuing work

The branded /login entry delegates authentication to the existing hosted flow.
Library management reveals per-row deletion with existing owner/session and
confirmation guards. Selecting a result focuses/scrolls to preparation and folds
other matches. A failed preparation restores results and focuses their heading.
Unavailable selections explain the applicable type/identity restriction.
Verified Steam identity controls are collapsed; the supplement message separates
optional contribution from successful Store acquisition. Main Generate is held
while a supplement is waiting/received. Chinese application headings omit full
stops; English and report/source originals are preserved.

Still required by the broader user request: verified base-game research plus
edition-specific pricing for otherwise unsupported editions; automatically
admitted preparation artwork; bounded Store acquisition before model generation
with an age-check/supplement/continue decision and no duplicate acquisition.
These are backend work, not claimed as solved by the presentation changes.

## External configuration observations

- User completed Auth0 card verification and Cloudflare login themselves.
- Created Auth0-managed login domain and added the exact Auth0 CNAME as DNS-only,
  TTL Auto. Public CNAME readback matched. Auth0 showed VERIFIED and a managed
  certificate expiring December30,2026. Application issuer is still unchanged;
  the email-domain switch was not selected.
- Basic GML logo/primary/background and English/Simplified Chinese login,
  login-id and login-password prompt branding were saved. The final Chinese
  login form was read back with Save disabled. Actual end-to-end hosted login
  under the new issuer remains pending.
- The user explicitly approved preserving existing accounts/reports, implementing
  binding migration, then switching the domain after the UI slice. Exact issuer
  plus subject currently resolves accounts; changing only configuration would
  create an account-continuity risk. No binding/schema/production issuer mutation
  is included here. New-domain tokens still need strict issuer validation;
  migration must not merge accounts by email or weaken existing security checks.

## Failures and incomplete gates

Initial typecheck failed: two new RTL queries used unsupported exact option; fixed; typecheck rerun passed. First focused six-file Vitest: 49 passed, 4 failed: App library lazy row wait (query deadline), App anonymous fixture omitted csrf_token/session null (invalid_response), existing strict route case exceeded 5000ms (6.9s), zh reason key included trailing space (translation mismatch). No changes to workers/retries/global timeouts.

The translation key and anonymous fixture are corrected; the new lazy-library test
waits for its concrete title with a bounded3000ms element query (not a runner
timeout change). Focused App.libraryManagement/privateSelectedProduct/Trial:
27 passed in9.13s. Later App.routes/Steam/Trial:11 passed/6 failed, all six were
new assertions incorrectly treating closed-details content as absent from DOM.
Visibility assertions fixed these; panel10 passed. The additional collapse fixture
initially failed response validation (14/1, then4/1); classification/count/source
coverage and runtime reason code were corrected. The next4/1 run exposed duplicate
React keys between the chosen card and disclosure. A prefixed disclosure key fixes
that product bug; the test transport now clones its response for repeated selection.
Trial/privateSelectedProduct:26 passed in7.31s. A browser-observed failure focus
loss prompted the results-heading recovery. Its test initially had a TypeScript
provider-union narrowing error and unsupported RTL exact options; corrected.
Final typecheck plus Trial/Steam:15 passed in6.56s. Existing App.routes passed all
three cases on the focused run; its earlier timeout is retained and not presented
as a proven environmental diagnosis. No workers, retries or runner timeouts changed.

Backend route feedback: initial Ruff format check failed on PUBLIC_PAGES layout;
literal formatting correction was applied. Ruff format/check passed for all three
affected files; protected-web and brand-delivery pytest57 passed in6.08s using a
fresh external basetemp. Setup/current-worktree Python authority and per-worktree
Vitest process preflights passed. Complete suites, full Linux/win32 typing and builds
were NOT RERUN locally: actual material CI owns them.

## Material CI focus regression

Material a35ece3 / CI36805899299 passed9883 backend/two skips, complete623-file
Linux/win32 typing, Ruff and both offline CLI paths. The full frontend run had
763 passing cases and one focus assertion failure; later build/extension steps
were skipped, so this run did not pass. Folding remounted the original selection
button, and the results effect also stole restored focus when the chosen ID cleared.
A stable button ID now resolves the current node; results focus is driven by result,
request state and preparation changes rather than a cleared chosen ID. The test
reacquires the mounted button and retains the focus/reselection assertions.
The first correction-only run still failed that assertion (29 passed); removing
the competing chosen-ID effect trigger fixed it. Focused30 cases passed in33.24s;
typecheck passed. Synthetic IAB selection/Change game visibly returned focus to the
current selection button. The fixture's initial en-US/en mismatch failed its guard
and was corrected before that observation. No provider/model request occurred.
A new actual material CI is required; no retries/workers/timeouts were changed.

## Browser acceptance and evidence limits

The actual React App, session/workflow owners, guards and styles were exercised
through an external loopback synthetic transport fixture. No real account/report
or provider/model request was used. Browser checks covered:

- Research Manage navigates to Library; Library toggles row actions, confirmation
  names the report, Escape/Cancel return focus, synthetic deletion occurs once
  and refreshes capacity to0/5 with list-heading focus.
- 320/390/640 CSS-pixel reflow: no horizontal overflow; rows and existing dialog
  controls fit and remain usable. Keyboard Tab/Enter/Escape, cancel focus and
  successful/failing selection focus were observed. 1280px desktop actions are
  adjacent with separate nonoverlapping bounds.
- Successful selection and alternate selection collapse other matches, focus
  preparation and reveal only the current identity. An intentionally mismatched
  synthetic response exercised failure recovery, then the fixture was corrected
  for positive switching. Supplement begin blocks main Generate; cancel restores
  the supplement control and its availability.
- Hard session invalidation removes private results and preparation. The final
  selection/invalidation observation had no new warning/error console entries and
  no network requests; fixture operation audit contained session/list/search/
  prepare operations only. Initial fixture import/server/guard failures are setup
  history, not silently omitted product passes.
- Chinese Home/Methodology headings are observed without terminal punctuation;
  login shows GML and no password input. The complete OIDC flow is separately
  pending migration acceptance.

Real Chrome200% was not independently verified: browser chrome is unavailable.
This slice changes no global typography/scaling, major breakpoints, fixed/sticky
navigation or complex dialog layout, so the conditional real-zoom gate does not
apply. 640px is only a layout-pressure proxy. Native downloads, PDF/native viewer,
real extension Send and production deletion/generation were NOT RUN.

A native CDP PNG of the synthetic Library management view was captured only after
the code was frozen, with explicit document clip after a viewport-only capture
showed OS-scale clipping. Final PNG signature/dimensions/hash are checked on disk;
no JPEG conversion or stitching. Private source/input data is absent. Evidence is
kept in the task's external temporary root, not published as live game research.

## Documentation review

Updated workflow, architecture route inventory, this record, docs navigation and
the handoff/ledger. Reviewed AGENTS, root README, compatibility entries, positioning
and relocated legacy sample without changes: they describe unchanged authority,
scope or synthetic/historical originals. No public registration/source entitlement,
schema migration, security relaxation or Release is introduced. The prior PDF
user acceptance and requested web-ChatGPT recheck remain in their own record.
