# Phase 6G C17 — Steam Candidate Recommendations and Optional Store Page Supplement

## Authority and scope

C17 is the separately approved successor to R4 Joint Game Evidence Report
Implementation, after R4 delivery at be7eaea2b534aa5b17821480175956217938f2cc.
It adds one user-facing capability under the next integer capability number.
It does not reopen R4 live authority, modify R5, migrate production or deploy
manually. Delivery uses local feature/direct fast-forward/main-only pushes.
No PR, remote feature branch, tag or Release is selected.

## Candidate discovery

The explicit Find Steam candidates action reuses identity records already
returned by IGDB/Wikidata matching. Wikidata P1733 is projected alongside P5794
from the existing bounded enrichment response; no additional request is added.
The local selector inspects at most ten provider records and 24 external IDs per
record, performs zero HTTP/model calls, groups duplicate AppIDs and retains
source links and matching reasons. One reliable mapping produces one candidate;
ambiguity produces multiple candidates requiring confirmation. Name similarity
alone never establishes identity; hard conflicts block confirmation and missing
metadata is marked unknown. Existing type/version/platform/year/publisher
details are displayed when present. Manual AppID or exact HTTPS Steam store URL
input remains available and is validated before binding.

Protected joint mode admits one exact source-bound identity. Its contextual
Find action displays only that admitted Steam mapping, with its verified source
URL and cross-ID evidence references. The approved [native supplement amendment](../../project/native-steam-supplement.md)
extends the closed selection to Wikidata and Steam as well as IGDB, preserving
exact source ID, title and revision. Manual input must agree with the binding;
C17 cannot create a new provider grant or silently replace a configured identity.
The approved [item24 amendment](../../project/steam-identity-completion.md)
supersedes only the protected Find redisplay and manual-must-already-match
restriction above: the protected UI shows existing verified identity directly;
an explicit exact Steam page inspection and separate relationship confirmation
may add a missing binding in a new owned revision. It re-reads the page, retains
source accounting and rejects drift or contrary verified IDs. Page-content
supplement remains a separate collapsed action. Legacy discovery and all other
C17 identity, pairing, access, permission and persistence constraints remain.
No Steam search or model discovery occurs inside Generate.

## Direct generation and optional supplement

The approved [item7 age-decision amendment](../../project/steam-access-choice.md)
changes only private joint roots and same-scope children. An actual admitted Store
age gate returns a closed non-report response before model dispatch. The attempt
closes and releases undispatched holds before the user chooses extension steps,
continuation with available evidence, or cancellation. Continue is a fresh
authorized attempt, including identity, session, source and capacity checks; it
cannot reuse an expired run or claimed child intent. Store requests are reused
within an attempt. A later explicit attempt makes its own admitted requests.
Reviews stay independent, missing coverage remains explicit, and no verification
is automated. Historical one-root and legacy execution retain their behavior.

R4 direct generation and its substantive-evidence threshold remain authoritative.
A missing/age-gated Store stream does not disable independently qualified Steam
Reviews. Reports may proceed with other substantive evidence without an extension.
Only Supplement Steam store page creates a pairing. This control operation
reserves no paid model task and performs no source request while the user works.

The existing available-report endpoint receives a closed optional supplement
action (begin/cancel/submit), rather than adding a route. The finite in-memory
registry holds at most 32 current session entries, including consumed ledgers.
Each entry binds the original owner, session, credential generation and D,
admitted scope digest, selected game/revision and optional previous report ID.
Pair expiry is capped by original D. Explicit begin replaces that session's old
pairing; expiry/restart/cancellation requires explicit recovery. There is no
renewal, login, replay, automatic retry, background monitor or R5 change.
A submitted pair is consumed before parsing or model-cost admission.

The extension checks the actual page only on Check or Send. A normal English
product page is ready without age confirmation. Visible age, login, additional
verification, access errors, wrong identity and incomplete body have distinct
outcomes. Page title, canonical/OG identity and body structure are checked
without reading form values. Users handle provider verification themselves.
No birthday fill, age-form submission, verification solving or declaration click
is implemented.

Previously granted exact GMI origins and a single valid pairing are reused.
Opening either page or popup performs no collection, send or permission request.
The explicit target-selection fallback retains its permission mechanism.
The author separately approved replacing the historical Render-origin optional
permission with exactly https://gamemarketlens.com/* after the domain mismatch
was identified. The old Render host and www are rejected; no wildcard, new
permission category, browser grant or live Send is authorized by this correction.
The production popup normally offers pairing reuse and the official target.
The author subsequently requested first-use local permission recovery: a closed
Advanced: local development section exposes a Show local GMI targets checkbox.
Only after explicit enabling are the two existing local addresses selectable.
Check/Send reuses or explicitly requests just that selected origin. Opening or
enabling the advanced UI performs no permission/API work. Disabling it restores
the official selection when needed; no preference is stored or grant revoked.
The offline build remains local-only and synthetic-page-only.
The production default is the official target, reusing its existing grant and
valid pairing on explicit action. Generic pairing reuse remains a recovery
choice and the offline default. Popup open checks or requests no permissions.

## Receipt, publication and provenance

One explicit Send posts an allowlisted inert public capsule to the exact GMI
origin. A bounded two-second acknowledgement distinguishes GMI receipt from an
unconfirmed transfer. The acknowledgement contains only type, pair ID, nonce,
AppID and revision. It is not model/publication confirmation. React clears the
marker after one accepted receipt and separately offers Generate new report with
supplement. Only the protected history capture status saved produces Saved.
Interrupted/failed results instruct the user to inspect current GMI/history;
they never automatically resend or regenerate.

Python revalidates the closed capsule, identity, language and substantive content.
No cookies, account data, birthdays, credentials or raw HTML enter persistence,
exports or model input. Raw capsule memory is request-scoped.
The optional version-one descriptor steam_supplement records the public page URL,
AppID, receipt time, typed projection digest, user-supplied method and
new_input_scope_root relationship, plus an optional prior report reference.
Store dispatch/response counts are zero for this supplied input. Reviews and all
other selected streams retain their independent admission and collection.
The report receives a fresh ID, root and generation zero. The original report and
its exact bytes remain unchanged. The old same-scope regeneration endpoint
rejects a supplemented parent; a new explicit supplement creates a new input
scope. Absent supplement metadata is omitted, preserving earlier R4 originals.

## Owners and compatibility

- Identity: identity/wikidata.py, game_matches.py and the closed identity models;
  React steamCandidates.ts and SteamCandidatePanel.tsx.
- Protected supplement: joint_steam_supplement.py, bff_joint_supplement.py and
  existing joint runtime, available-report and HTTP owners.
- Evidence/export: joint_game_evidence.py, joint_contract.py, joint_integrity.py,
  joint_report.py and steam_supplement.py; generated React JSON schema and guards.
- Interaction: JointSteamSupplementPanel, reportWorkflow and joint result UI;
  extension readiness, orchestration, paired-target lookup and receipt bridge.
- Acceptance: focused unit/components, existing extension suite, exclusive-PG
  joint_postgresql --c17, and localhost synthetic browser fixtures.

The earlier G9B.2 age-triggered legacy workflow and historical acceptance remain
recorded. C17 supplies an independently optional joint-family entry; it does not
claim the legacy families have adopted new joint report semantics. Existing
direct Store/manual bindings accept a validated pasted store URL.
No new route, database migration, source permission, provider, model stage,
production configuration or global typography/navigation system is added.

## Verification record — 2026-09-24

Local focused backend joint97 and BFF/identity256 tests passed. Initial new
fixture failures (missing required OG identity) were corrected, not skipped.
Extension initial compatibility run failed three tests plus three unhandled
errors because old serialized bridge fixtures lacked window event/timer/ACK
behavior; fixtures were repaired. Corrected extension124/14 files and typecheck
passed. Focused React104/6 files and typecheck passed, including actual PG
supplement originals, forged provenance rejection, candidate ambiguity/conflict,
expiry, receipt/generation/save distinctions, cancellation and focus return.

Exclusive synthetic PostgreSQL18.6 attempt4 passed all33 gates, including three
C17 control/publication/replay gates and every original R4 session/usage/RLS/
export/capacity assertion. Real source/model calls and production SQL were zero.
Attempt1 failed ordinary publication with an unknown root cause retained.
Diagnostic attempt2 passed the C17 path but exposed the verifier's old three-
deleted-report export expectation; the expectation now also requires C17's
explicitly deleted report without removing any original assertion.
Attempt3 reached original-D waiting but the outer launcher expired at300 seconds;
attempt4 uses a480-second launcher budget. Product/session/test D stays300 seconds.
All attempt artifacts are retained; the task PG container is stopped.

Final focused backend55, mypy13 files, Ruff checks and format280 passed.
Final receipt-expiry React10 tests preserve the known receipt fact while
explicitly discarding expired input; frontend typecheck passed. Final extension
popup/readiness21 tests, typecheck and production build passed, including mixed-
case public identity markers and exclusion of developer options from the
production popup. Complete backend/typing/CLI/frontend/build acceptance remains
owned by actual material CI, rather than duplicated complete local runs.

Browser extension-management navigation was policy-blocked; no alternative
surface bypassed it. The author installed/reloaded the offline package manually.
The first Send failed because the synthetic harness used a60-second pairing;
the original report of receipt was explicitly corrected and is not a Pass.
The harness now uses the real600-second cap bounded by unchanged original300s D.
After a fresh explicit pair, the author observed the exact GMI received message;
agent Chrome read-back independently observed received-ACK, receipt-only status,
Generate still explicit and zero saved reports. No generation or saving is
claimed for that native-extension receipt-only fixture.

Separate actual React UI acceptance with PG originals passed320/390/640 CSS-pixel
reflow, keyboard/focus return, conflict recovery, generation without extension,
receipt without publication, and explicit supplement generation to Saved2/5.
Earlier HMR root warnings are retained as harness-development observations;
a fresh final page completed the critical flow with zero warnings/errors and
zero network requests in a fresh non-truncated CDP event window. The initial
Chrome viewport override did not change its actual width and its screenshot
request timed out; these are not reflow evidence. The verified widths came from
the built-in browser. Real Chrome200% was not independently verified and is not
required for this leaf panel change. No native PNG artifact or picker is claimed.

Task servers and the PG container are stopped; synthetic artifacts and the
user-installed test package remain. Routine task tabs are closed; extension-
management access/cleanup remains browser-policy blocked. No production Steam,
hosted Send, real model calls or additional permission acceptance is claimed.
README, AGENTS, PROJECT_HANDOFF, architecture, demo walkthrough, positioning and
sample-report authority were reviewed; AGENTS and the historical sample remain
unchanged. Earlier R4/G9B.2 acceptance is preserved.

The later official-domain correction passed47 focused extension tests in five
files, typecheck and both builds. This includes exact-origin bridge/manifest
checks and refusal of old/altered origins. The older multi-target popup test
fixture still expected developer options and omitted the new permission read;
its production cases now assert developer refusal and exact hosted permission,
while all three adapter-level permission checks remain. One exact-edit write
encountered a Windows mapped-file error; read-back proved the intended line was
unchanged and the bounded exact edit then succeeded; no assertion was skipped.

The subsequent explicitly requested local first-use entry passed24 popup/target
tests, typecheck and both builds. The built production popup was served only on
localhost for UI inspection: default formal target and closed advanced section,
keyboard Enter/Space, explicit local choices and restoration to the formal target
passed. Actual320/390/640 widths had no horizontal overflow, console warnings or
errors. Advanced toggling produced zero requests in a fresh non-truncated event
window. This accepts the built-popup UI, not a native Chrome permission grant
or real Steam Send. Its temporary server/tab were stopped and viewport reset.

Initial material CI35992536694/job107609774305 passed backend8520 (2 skipped),
Linux/win32 mypy526 and CLI, but frontend failed one outdated exact validation-
message assertion (1231 passed). Protected/extension downstream gates skipped.
The correction updates that expected message for the approved Steam URL input;
invalid-input rejection, focus and zero-request assertions remain intact.
The affected47-test workspace suite then passed with canonical local workers.
Queued CI35993139044 was superseded/cancelled before execution; it is not a Pass.
