# Phase 6G-G17D.1 — SessionSvc-3A Future-Path Allowlist and Existing Mutation-Guard Export-Test Alignment Correction

## 1. Classification and starting authority

Phase 6G-G17D.1 is an approved **docs-only**, **authority-correction-only**,
**future-path-alignment-only**, and **existing-export-test-ownership correction**
slice. It creates zero runtime implementation, test modification, database or
migration change, PostgreSQL execution, configuration or dependency change,
application composition, FastAPI or Cookie behavior, frontend, or WebExtension
work.

The verified starting pushed `main` is
`c36f514bcdbaf4f326bad8e8c78d37692fd19d6c`, titled
`docs: record Phase 6G-G17D push status`, with tree
`ca1d0d7abe9b9ed7b066679f81702f52b92c9445` and sole parent G17D material
`6cd058fc60b1e738f92353011127a9c6000a294e`. Native Git, direct HTTPS remote,
and GitHub agree on that authority. Historical statements grant no future
runtime approval.

## 2. G17D delivery preservation

[G17D](phase_6g_g17d_session_svc_3_contract_freeze.md) remains **Closed** as the
docs-only SessionSvc-3 decomposition and exact-contract planning authority. Its
material commit is
`6cd058fc60b1e738f92353011127a9c6000a294e`, titled
`docs: freeze SessionSvc-3 contract`, with tree
`2dd2926fb39cd24096979cd7887f738c34321dc2`, sole parent
`ca3a195d4d29b7e590b14918d7330f48c8b53a44`, and exact 12-Markdown-path scope
of 890 additions and zero deletions. Its pushed-status commit is the starting
commit above, with exact two-path scope of 253 additions and one deletion.

G17D selected **Candidate B — three bounded runtime slices**:

1. **SessionSvc-3A — Owner-Safe Active-Session Inventory and Exactly-One
   Current Marker**.
2. **SessionSvc-3B — Current-Session Rotation and Replacement-Cookie Intent**.
3. **SessionSvc-3C — Logout, Revoke-One-Other, and Revoke-All Orchestration**.

G17D.1 does not reopen that selection, replace Candidate B, approve G17E, change
the 3A/3B/3C boundaries, or rewrite G17D's historical material as though the
correction existed in its original commit.

## 3. Exact contradiction

G17D Section 7 froze five future G17E Python source/test paths. Section 8 froze
an exact future 18-name authentication package export list. Section 15 named
`backend/tests/unit/test_session_security.py` and the new
`backend/tests/unit/test_session_inventory.py` as export/unit acceptance owners.

The current repository also has an existing exact ordered package-export test in
`backend/tests/unit/test_session_mutation_guard.py`. It compares
`authentication.__all__` to the current 14-name list. Appending G17D's four
frozen SessionSvc-3A names while leaving that existing test unchanged would make
the future G17E suite fail.

Therefore `backend/tests/unit/test_session_mutation_guard.py` is a necessarily
modified existing future G17E path. Its omission was a future implementation-
path authority omission, not a current G17C runtime defect, G17D decomposition
defect, SessionSvc-3A API defect, or immediate test failure.

## 4. Current 14-name package and two export-test owners

The current package surface is correct and remains exactly:

1. `ApplicationSessionTokenCodec`
2. `SessionHmacKeyring`
3. `CurrentSessionService`
4. `CurrentSessionOutcome`
5. `CookieDisposition`
6. `SafeAuthenticatedSessionContext`
7. `CurrentSessionResolution`
8. `CsrfHmacKeyring`
9. `SessionCsrfBootstrapService`
10. `SessionCsrfBootstrapResult`
11. `SessionMutationGuard`
12. `SessionMutationOutcome`
13. `SessionMutationRequestMetadata`
14. `SessionMutationAuthorizationResult`

The current exact ordered equality owners are:

```text
backend/tests/unit/test_session_security.py
  test_package_exports_are_exact_ordered_and_secret_minimized

backend/tests/unit/test_session_mutation_guard.py
  test_package_surface_is_exact_ordered_and_private_seams_remain_hidden
```

Both assertions and both private-name absence families are correct. The current
runtime is not failing, and a repository-wide current search finds no third exact
`authentication.__all__` equality assertion. G17D.1 modifies neither test, does
not weaken equality to set/subset/contains semantics, and does not skip or xfail
an assertion.

## 5. Corrected exact future G17E path allowlist

The exact future G17E Python source/test allowlist is six paths:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/src/game_market_intel/authentication/session_inventory.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/unit/test_session_inventory.py
backend/tests/integration/test_current_session_service_postgresql.py
```

Future G17E modifies exactly four existing files:

```text
backend/src/game_market_intel/authentication/__init__.py
backend/tests/unit/test_session_security.py
backend/tests/unit/test_session_mutation_guard.py
backend/tests/integration/test_current_session_service_postgresql.py
```

It creates exactly two new files:

```text
backend/src/game_market_intel/authentication/session_inventory.py
backend/tests/unit/test_session_inventory.py
```

The arithmetic is exact: four existing files modified, two new files created,
and six total Python source/test paths. A safe future implementation need for a
seventh Python path is a stop requiring separate review:

```text
STOP — SESSION SVC 3A PATH EXPANSION REQUIRED
```

This supersedes only G17D's former three-existing/two-new/five-total arithmetic
and sixth-path stop condition.

## 6. Future 18-name export authority preservation

Future G17E preserves the current fourteen names in exact order and appends the
same four G17D-frozen names in this exact order:

1. `ApplicationSessionTokenCodec`
2. `SessionHmacKeyring`
3. `CurrentSessionService`
4. `CurrentSessionOutcome`
5. `CookieDisposition`
6. `SafeAuthenticatedSessionContext`
7. `CurrentSessionResolution`
8. `CsrfHmacKeyring`
9. `SessionCsrfBootstrapService`
10. `SessionCsrfBootstrapResult`
11. `SessionMutationGuard`
12. `SessionMutationOutcome`
13. `SessionMutationRequestMetadata`
14. `SessionMutationAuthorizationResult`
15. `OwnSessionInventoryService`
16. `OwnSessionInventoryOutcome`
17. `OwnApplicationSessionSummary`
18. `OwnSessionInventoryResult`

G17D.1 changes no export name, position, visibility, record, service, or API.
Private proof, digest, raw token/session material, c1 codec, internal timestamp,
persistence record, and private mutation material remain absent from the package
root.

## 7. Future export-test alignment requirements

A separately approved future G17E must update
`backend/tests/unit/test_session_security.py` from exact ordered 14-name equality
to exact ordered 18-name equality. It must retain the original fourteen names
and order, append the four new names in frozen order, preserve every current
private-name absence assertion, add appropriate new private-name absence checks,
and retain ordered list equality.

The same future G17E must update the existing exact ordered equality in
`backend/tests/unit/test_session_mutation_guard.py` from 14 to 18. It must retain
every mutation-guard-specific private-seam absence assertion and every G17C
guard behavior test. It must not remove, weaken, skip, or xfail the package-
surface regression test.

The new `backend/tests/unit/test_session_inventory.py` owns the SessionSvc-3A
unit matrix. It may independently assert G17D's exact 18-name package surface,
but it must not replace or weaken either existing export assertion. G17D.1
changes none of these tests now.

## 8. Unchanged SessionSvc-3A public contract

The exact future public names remain `OwnSessionInventoryService`,
`OwnSessionInventoryOutcome`, `OwnApplicationSessionSummary`, and
`OwnSessionInventoryResult`. The exact service construction, safe repr, input
types, method name, public fields, field order, frozen/slotted records, closed
outcomes, and Cookie dispositions remain governed by G17D.

The service still performs exactly one public `CurrentSessionService.resolve`.
Only an authenticated result reaches one independent aware-UTC inventory clock,
one authenticated owner-bound UoW, and one
`list_active_summaries(context.user_id, observed_at=observed_at)` call. A
successful read is explicitly rolled back exactly once before UoW exit. There is
zero commit, retry, second UoW, second resolution, mutation-guard call, c1
verification, digest derivation, provider call, or direct SQL.

An available result still contains exactly 1–10 unique lawful summaries in
`last_seen_at DESC`, `created_at DESC`, `session_id ASC` order and exactly one
service-derived current marker. Current-row timestamp parity, lawful concurrent
advance, owner matching, active-time validation, and the closed result/Cookie
matrix remain unchanged. Missing or duplicate current rows and ordinary
dependency/invariant failures remain fail-closed as `service_unavailable`, with
`retain_cookie` and no published sessions.

`backend/tests/integration/test_current_session_service_postgresql.py` remains
the sole future real-PostgreSQL acceptance owner. G17D.1 adds no second harness,
verifier, migration, role, grant, policy, function, or table.

## 9. Unchanged privacy and future-direction boundaries

Public inventory remains limited to opaque session UUID, creation/last-seen/
idle-expiry/absolute-expiry timestamps, closed browser family, closed operating-
system family, and `is_current`. It excludes user/account state, token hashes,
raw token/session bytes, key ID, proof, digest, c1, rotation/revocation internals,
raw metadata, provider identity, email, IP address, User-Agent, correlation ID,
and database detail.

G17D's future same-package private `_SessionMutationAuthorizationMaterial` and
guard-owned `_authorize_with_mutation_material` direction for 3B/3C remains
unchanged. Public `SessionMutationGuard.authorize()` stays unchanged; proof,
digest, raw token, Cookie, and c1 remain nonpublic; there is no duplicate current-
session resolution, cache, callback, thread-local, `ContextVar`, or caller-
provided authenticated context.

Future transport/BFF ownership of strictly typed provider-neutral
`SafeBrowserClientMetadata` also remains unchanged. Only closed browser and
operating-system families may map to the existing safe persistence metadata;
raw User-Agent, IP address, provider request objects, unknown stored metadata,
and placeholders remain excluded. SessionSvc-3B and SessionSvc-3C remain
descriptive, separately gated boundaries without final phase numbers.

OIDC Core, AuthDB-4, report and Project Records PostgreSQL work, selected-source
methods, and hosted operations retain G17D's separately gated parallel-planning
relationship. FastAPI BFF/React composition still requires convergence, and the
v1.0 roadmap plus Gates 1–6 remain unchanged.

## 10. Zero-runtime and current-state preservation

G17D.1 changes documentation authority only. It changes no Python source, unit
or integration test, migration, verifier, persistence port or adapter, database
object, configuration, dependency, FastAPI route or health capability, frontend,
WebExtension, provider integration, Cookie/CSRF behavior, Auth0/OIDC behavior,
or deployment artifact.

The database remains exactly:

| Inventory | Current value |
| --- | ---: |
| root | `g16b0001` |
| head | `g16v0011` |
| revisions | 11 |
| business tables | 6 |
| columns | 69 |
| indexes | 31 |
| RLS policies | 25 |
| production functions | 13 |
| auth-function-owner ACL groups | 27 |
| auth-runtime EXECUTE signatures | 11 |
| capability roles | 8 |
| environment login classes | 5 |
| capability-role memberships | 3 |
| environment-login memberships | 5 |
| Engine/Session families | 4 |
| authorization failure categories | 16 |
| security-audit event names | 15 |

The shipped application remains filesystem-backed and PostgreSQL-uncomposed at
exactly 30 FastAPI method/path operations and 30 health capabilities. It still
has no browser authentication, authentication Cookie, SessionSvc-3 runtime,
FastAPI auth/session/CSRF route, Auth0/OIDC composition, report/project
PostgreSQL persistence, filesystem migration, selected-source runtime, or
deployment.

G17C remains Closed. SessionSvc-2B remains implemented, accepted, uncomposed,
and not user-facing. G17D remains Closed as corrected planning authority. G17E
remains reserved, unapproved, unimplemented, and not started.

## 11. Verification boundary

G17D.1 executes only native/direct/GitHub authority checks and proportional
documentation/static validation: exact six-path material scope and complete diff
review; staged/worktree blob equality; `git diff --check`; strict UTF-8 without
BOM; LF/final-newline/trailing-whitespace checks; heading, fence, table, inline-
code, and relative-link structure; path portability; current and G17D commit
identities; exact two current export assertions and no third; corrected six-path
and four-existing/two-new arithmetic; 14-to-18 export arithmetic; seventh-path
stop wording; G17B five-path and G17C runtime preservation; Candidate B and API/
security preservation; no future-success preclaim; fixed-v0.9 identity; and zero
runtime/test/database/configuration/API/frontend/WebExtension delta.

The following are **OMITTED — NOT PASSED**: Environment Setup, `pip check`, Ruff,
mypy, pytest, Offline CLI, Alembic execution, PostgreSQL, Docker, frontend,
WebExtension, browser, real Chrome, native download, OIDC/Auth0/email, live
provider/source/model, penetration testing, deployment, backup/restore/PITR, and
Gate 2. Historical G17C runtime evidence and G17D static evidence are not G17D.1
execution results.

## 12. Fixed v0.9 preservation

Annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled to
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`, titled
`v0.9 — Provider-Neutral Game Research`, remains published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G17D.1 does not move
the tag or modify the Release.

## 13. Delivery boundary and next action

The authorized path is direct fast-forward delivery from local-only branch
`codex/phase-6g-g17d-1-session-inventory-path-alignment`: one exact six-Markdown-
path material correction, fresh moved-main guard, fast-forward of local `main`,
first main-only push and native/direct/GitHub read-back, then one exact two-file
compact pushed-status correction and second main-only push/read-back. Delivery
identities and push-success claims are recorded only after those events.

The material correction may change exactly:

```text
AGENTS.md
README.md
backend/README.md
docs/phase_6g_g16x_provider_neutral_session_security_current_session_proof_session_bootstrap_and_csrf_critical_path_decomposition_and_exact_first_runtime_contract_freeze.md
docs/phase_6g_g17d_session_svc_3_contract_freeze.md
docs/phase_6g_g17d_1_session_svc_3a_path_allowlist_correction.md
```

No pull request, remote feature branch, merge commit, rebase, squash, cherry-
pick, force push, tag, Release, asset, repository metadata, runtime
implementation, test modification, or successor implementation prompt belongs
to this slice.

After G17D.1 closure, G17E may become eligible for separate user approval. G17E
remains reserved, not approved, not implemented, and not started.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 14. Later G17E implementation relationship

[G17E](phase_6g_g17e_session_svc_3a_inventory_runtime_foundation.md) later
implements and accepts SessionSvc-3A within this exact corrected six-Python-path
allowlist. Both existing ordered-export owners are updated; the two new paths
are `authentication/session_inventory.py` and its owning unit test. No seventh
Python path or hidden export-test owner is introduced. G17D.1 remains a Closed
docs-only correction; its historical reservation/non-approval statement records
the state at its decision time and does not describe the later G17E runtime.
