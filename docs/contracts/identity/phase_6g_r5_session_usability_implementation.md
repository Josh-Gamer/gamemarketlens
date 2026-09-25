# Phase 6G — R5: Research Session v2, Purpose-Bound Recent Authentication and Direct Own-Session Revocation

## 2026-09-24 UTC — independent revalidation continuation

The separately approved [independent revalidation and controlled adoption
record](../reports/phase_6g_r5_independent_revalidation.md) adds r5ir0022 after this slice's
unchanged r5su0021. It reuses the accepted V2 implementation and existing R4/C17
owners, adds no public route, and atomically requires compensation with V2.
Its code/CI, production schema, configuration, policy and actual runtime evidence
are separate from this earlier slice. On2026-09-24, production reached r5ir0022,
atomically adopted required compensation/V2 at22:57 UTC and loaded the matching
Live graph at22:59 UTC. Actual issuance and same-session activity beyond300
seconds have been observed; the continuation record owns the bounded live gates.
Earlier inactive and delivery statements below describe dated checkpoints and
are not current authority overrides.

## Scope and delivery state

This original separately approved implementation follows the
[session contract](phase_6g_r5_session_usability_contract.md). It implements the
30-minute idle/four-hour absolute ordinary policy and the two purpose-bound
sensitive session actions. It does not close all R5, the
[account semantics contract](phase_6g_r5_account_semantics_contract.md), independent
supplier compensation or public launch.

Starting authority was pushed main675658804c38b4eba73e2821c5cb3dfd288cd536,
tree0ee198b754b6dd9cbf71af6d8fe9e4bca5d4224d, sole parent/runtime64d85216.
Native fetch, FETCH_HEAD, main, origin/main, direct remote and GitHub agreed;
the assigned worktree was clean and detached before creating the local feature.
Delivery path is local feature codex/phase-6g-r5-session-usability, material
commit, direct fast-forward to main and main-only push. Material CI, the existing
checksPass deployment and final authority read-back are still pending at this
material checkpoint. No PR, remote feature, tag or Release is part of this slice.

Production remains archived r4oc0019 with active r5-fresh-auth-300-v1, research
and public signup closed. Compatibility-code deployment is a real production
side effect; it grants no schema migration, four-hour policy switch, credentials,
source/model call, actual login/reset/revocation or manual deployment.

## Actual owners and manifest

| Layer | Material owners and responsibility |
| --- | --- |
| Authentication | New [finite policy](../../../backend/src/game_market_intel/authentication/research_session_policy.py) and [revocation intent](../../../backend/src/game_market_intel/authentication/session_revocation_intent.py); existing current_session, business_session, mutation_guard, OIDC initiation/handoff, rotation and revocation retain their ownership |
| Persistence | One additive [r5su0021 migration](../../../backend/alembic/versions/r5su0021_research_session_usability.py), sole predecessor r4jg0020; existing auth gateway/UoW plus narrow research_session_gateway and operator-only research_session_transition |
| BFF | Existing session/auth/config/resources/database and report/direct/continuation authorization owners; one finite intent endpoint and one passive capacity query variant |
| React | Existing accountSession, AccountSessionBoundary, bffWire/bffTransport and report workflow/capacity owners; new SessionRevocationDialog |
| R4/C17 | Existing joint_game_evidence and joint_steam_supplement use the same versioned authorization; no extension permission/parser/runtime changes |
| Data/security compatibility | Exact password/report/cost/disablement catalog profiles and minimal owned account-export projection; old migration bytes and report CHECK definitions retained |
| Verification | Focused policy/projection/routes/component tests, existing migration/route regressions, research_session_* PG modules and original joint/opencritic fixtures; the local account smoke uses actual React components with an injected synthetic transport |
| Documentation | This record, both contract status links, handoff/history, public/backend README, architecture, walkthrough, source matrix and extension explanation |

No second identity system, cost ledger, account lifecycle register or generic
policy platform was introduced. G17AH remains the sole34-row/DA authority.

## Versioned deadlines and activity

For trusted database issuance time t and verified signed auth_time a, V2 fixes
D=min(t+14400s,a+14400s), initially I=min(t+1800s,D). Admission is strictly before
both I and D. Correct owner/policy locks are acquired before clock_timestamp is
read again; a request that waited across I or D cannot revive the row.

An admitted activity advances I monotonically to min(database time+1800s,D).
The independent five-minute last-seen/audit coalescing does not shorten I.
Rotation preserves D/auth_time and changes the credential generation; its returned
context uses the transaction's checked I. Source/model/publication stages never
renew I. Browser clocks are display-only.

| Actual entry | Activity treatment |
| --- | --- |
| Explicit Search / Generate / available-sources request, including explicit C17 control/submit | Initial BFF mutation authorization renews V2 I after valid Origin/CSRF and old I/D checks; completion and internal stages are passive |
| Selection of an already returned candidate | Local state alone makes no request and renews nothing; the next admitted business request is the activity |
| User history list, report detail, JSON/Markdown original | Existing GET authorization is explicit activity |
| Report Delete and regeneration/continuation entry | Existing mutation authorization is explicit activity; completion is passive |
| GET /api/v1/reports?view=capacity | Exact passive capacity variant; the frontend's bootstrap/automatic refresh uses it under V2. Unknown query variants reject |
| Session bootstrap, tab continuity, session inventory/intent inspection, progress and internal source/model checks | Passive; no timer, mouse/keyboard tracking, heartbeat or keepalive |

Fixed authorization identity is owner/session/digest/policy/D. Mutable I is
revalidated by the owning transaction and excluded only from identity equality.
Old V1 rows retain their actual policy and original D; no relabel/backfill or
extension occurs. Fresh issuance still obeys the original short fresh-auth attempt
and signed-result admission; a four-hour session does not create a four-hour
authorization attempt.

## Exact sensitive flow and wire

POST /api/v1/sessions/revocation-intent is authenticated, same-origin/CSRF
protected, bounded to1024 request bytes and the closed read/create/cancel schema.
Create binds purpose revoke_other with one exact other own session UUID, or
revoke_all with null target. Read contains only action; cancel includes the
original intent/purpose/target. Response is pending with the five finite intent
fields, or cancelled/null. No owner, auth time or trusted flag comes from clients.

One persistent row per owner bounds accumulation. An intent lasts at most ten
minutes. Consume checks issuer/subject/owner/current session/digest, purpose,
target, I/D and signed-auth age strictly below300s after locking. Intent consumption,
original SQL mutation and audit commit atomically; the consumed transaction ID
cannot authorize a later transaction or an old weaker SQL call.

When recent proof is absent, the user explicitly starts the original sign-in with
the linked intent. max_age=0, eight-minute attempt, signed JWT/nonce/state/PKCE,
verified email and C1 constraints remain. Only a trusted same-issuer/subject/owner
return rebinds that intent to the new session/digest. Callback performs no revocation.
The React dialog restores the exact explanation and target, focuses Cancel and
requires a new Confirm click. Starting sign-in clears unsaved work; no old paid
operation, Generate, Delete or C17 capsule moves to the new session.

Sensitive409 reauthentication_required retains the ordinary session and offers
explicit fresh authentication;403 is generic;503/transport ambiguity says the
outcome is uncertain and performs no retry. Genuine401 clears private work and
restores focus to the account status. Other revocation retains the current session;
all includes it. Ordinary logout requires no step-up. Provider sessions and
downloaded files are unaffected by these application actions.

Measured auth composition has11 operations; report composition15; configured
protected graph29 without receiver and30 with receiver. Disabled BFF remains0.
V1 composition exposes the narrow intent path as unavailable and leaves active
V1 issuance/receiver protection intact.

## R4/C17 and database compatibility

Generate renews a valid V2 I before the existing240-second plan check against
min(I,D). Original120s/240s budgets, six streams/fourteen sections,64 facts,
two model stages, durable source grants and five slots remain. A zero-evidence
report performs no model work. Revocation/rotation/expiry stops new stages and
private publication; legally incurred costs settle/close and unknown dispatch
occupation remains held.

Pairing expiry is min(original pairing cap, I at issuance, D), never four hours
by default. Later activity cannot extend an existing pairing. Mutable I alone
does not break fixed binding; a new session, rotation, revocation, expiry or
scope/revision change requires explicit re-pairing. Received, generating and saved
remain distinct; a supplement creates a new input-scope root with old originals
preserved. No fresh extension installation, permission grant, live Send, native
Save As or real200% claim is made.

| Schema / selected configuration | Accepted boundary |
| --- | --- |
| r4oc0019 + V1 | New-code role startup, real V1 issuance and exact receiver admission work without joint migration |
| r4jg0020 + V1 | Same V1 deadline behavior; existing joint/C17 owners remain compatible |
| r5su0021 + V1 | Upgrade installs only schema. V1 remains active; no transition receipt and no implicit V2 |
| r5su0021 + explicit synthetic V2 transition/configuration | New V2 issuance; old valid V1 rows retain policy/D and remain admissible until their own expiry |
| Adopted V2 + stale V1 resource graph/configuration | Startup/new issuance/sensitive paths fail closed; no legacy deadline fallback. Existing cost settlement remains independent |

The operator transition checks exact catalog/configuration and expected V1→V2,
uses the existing exclusive policy barrier, requires closed research and no
held/active/unsettled work, and records one bounded idempotent receipt. Ordinary
BFF/receiver principals cannot transition or write intent proof. Receiver retains
exactly four functions,5s connection/8s total budget and its exact metadata pin.
No startup migration/seed/transition occurs. Future production installation from
r4oc0019 must include r4jg0020 prerequisites before r5su0021; schema installation
does not open joint research. Recovery remains closed/forward repair, never
erasure of cutoff, intent, costs or data to make an older binary run.

## Local acceptance and retained failures

Dedicated task-owned loopback PostgreSQL18.6 attempt24 passed68 gates through
the canonical guarded research_session_offline launcher. Public SDK/network
guards remain installed; the only SDK constructor exception requires the exact
synthetic key, no retries, trust_env=false and httpx.MockTransport.

The gates include old/new startup and issuance, explicit adoption/replay,
configuration/enabled/held-work refusal, observed shared/exclusive barrier,
post-lock I/D expiry, audit-independent exact idle, first binding/reentry and
disabled/pending/deleted rejection. Historical near-deadline sessions and expired
intent are explicitly seeded fixtures, separate from real SQL and signed-mock
OIDC issuance evidence; no issued D or existing security evidence was rewritten.

The lost-notification scenario uses actual BFF/OIDC/PG with RSA-signed mock
provider responses. Before explicit revocation there is no notification receipt
or owner cutoff; same-owner fresh authentication only restores confirmation.
Explicit other revocation succeeds and the old session then rejects. No new
owner/identity/default credit appears. This is not an actual Auth0 password reset.

Cancellation, exact target/purpose, foreign owner, replacement, rotation, all,
logout/cancel/foreign-account late callback, expired intent, concurrent consume
and replay after discarded response are covered. Issuance has observed bidirectional
ordering with cutoff and all-session revocation. A login linearized after
revoke-all may issue a fresh session; an old assertion behind a committed cutoff
cannot. Twenty further observed orderings cover activity/source/reserve/dispatch/
publication against cutoff/direct revocation. Paid extraction and unknown-cost
closure retain their separate outcomes.

Actual React Chrome smoke passed320/390/640 layout, Cancel/Tab/Shift-Tab/Enter,
focus restoration, explicit sign-in/returned confirmation, V1 copy and sensitive
409/403/503/401 state boundaries. This browser fixture injects transport; actual
BFF/PG evidence is the separate gate set above, not a browser TLS or live-provider
claim. A401 focus defect found in the smoke was corrected and checked in Chrome
and the component regression; the last focused frontend run passed20 tests.
Earlier account/workflow runs passed30 and65 focused tests after the initial
three fixture/deduplication failures were corrected. New route/transaction-failure
tests passed10, including the final import/type correction rerun. Migration/route
compatibility passed215 tests. Final affected Ruff check/format passed73 Python
files; focused mypy passed73 production/test dependency files, and frontend
typecheck passed. Complete local backend/frontend suites and both-platform typing
are NOT RERUN; actual material CI owns them and protected/extension builds.

Material19d56a0 CI36024382296/job107717057593 passed full Ruff/format632
and Linux/win32 mypy533, then failed19 backend cases with8542 passed/two skipped.
The failures were outdated exact route/DTO/wire inventories and test doubles that
did not accept the new finite policy argument or catalog metadata probe.
The bounded correction retains exact sets, default-V1 and no-resource assertions;
its affected backend430 and frontend13 tests passed, alongside84-file focused
typing,11-file Ruff/format and frontend typecheck. The frontend correction also
checks that both old and new V1 bootstrap shapes preserve the original revocation
flow without requesting a V2 intent. CLI/frontend/build/extension were skipped
in the failed run and cannot count as acceptance. Production/SQL and the68 PG
gate owners were unchanged by this test correction. Final CI and deployment
belong in the handoff/history status record.

Failed attempts are retained outside the repository. Earlier PG attempts
exposed catalog bounds/pin, fixture seed/key/PKCE/nonce issues, an old-SQL denial
expectation, guarded SDK fixture construction and authentication rate-limit
sharing. Later attempts21–23 exposed an exception-vs-unavailable expectation for
issuance behind cutoff, ordering contamination of the zero-receipt scenario,
and an invalid six-minute-old new-issuance fixture. The last was rejected by the
preserved short fresh-auth guard and removed; it is not evidence of an older
ordinary session being rejected. Assertions and production clocks were not weakened.
Earlier pytest found stale helper signatures/catalog bounds and a missing intent
export document; the export loop was corrected and its19 focused tests passed.
Partial mypy invocations with unresolved companion-test imports are not passes.
Subsequent typing identified implicit re-export and tuple/dictionary typing in
the new route tests; direct imports and exact types were corrected without
weakening tests. Literal-edit precondition failures occurred before writes. No failed or cancelled
attempt is counted as acceptance.

Chrome originally lacked the official browser-service cache and failed its trusted
bridge. The author explicitly approved plugin-cache repair: the two missing
current bundled plugin directories were copied from the installed official app,
383 file hashes each matched, then Chrome connected. No trust control, profile,
persistent setting or repository configuration was changed. Task tabs, page server
and every task PG container are stopped; synthetic containers/logs remain retained.

## Custody, adoption and remaining work

At fresh2026-09-24T15:45Z, the existing deadlines remain future: Reviews two roots/
receipts and both named Neon branches Sep25T16Z; R5 reset mail Sep26T16Z; ITAD
parent/child Sep27T16Z; old registration mail Sep28T16Z; GPT-6 and OpenCritic
materials Sep30T16Z. No old private material was read, copied, deleted or extended.
Credentials, Action/receiver identities and durable security records do not inherit
these short evidence deadlines. D1–D4 stay closed; baseline/final-files deadlines
remain unknown. Prior partial/missing evidence and disabled B remain unchanged.

Independent compensation is unimplemented/unverified. Fifteen minutes remains an
evaluation target, not a guarantee. If notification is lost, a continuously used
old V2 credential may remain valid until its remaining four-hour D;30-minute idle
cannot bound a continuously active attacker.

Production adoption needs a new bounded authorization naming exact source/schema
chain, operator principal and safe configuration/catalog transition, closed/drained
ledger, recovery arrangement, unchanged receiver compatibility, finite author/test
identities and any live provider/source/model permissions and budgets. The author
must explicitly accept the missing-compensation residual risk. No old window,
USD1 allowance or source budget carries forward.

The other account contract remains a separate candidate: generic callback303 to
truthful401/503 pages, lifecycle/support/full closure and independent compensation
are not begun automatically. A–I/seven mainlines, R6 human3-reviewer/4-game target,
R7 exact Release and R8 maintenance remain; synthetic results do not replace human
value. DA/6a/6b/W8 are not collectively closed; G17AG amended-byte regression is
OMITTED BY USER — NOT PASSED. Generic proof scheduled slices=0; v0.9 protection,
one Generate, no BYOK, five slots/no auto-eviction and unscheduled ProjectPG remain.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
