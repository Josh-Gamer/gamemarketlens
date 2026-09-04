# Phase 6G-G16Q — Stable Least-Recently-Seen Session Eviction Runtime Foundation

## 1. Classification and starting authority

G16Q is a Closed, bounded backend/database-security runtime slice. It starts
from pushed `main` `f832bd7a6180926b36e38ce919a25aaf36885263` and implements the
exact G16P migration contract. It is an uncomposed foundation, not a shipped
authentication capability.

## 2. Relationship to G15 and G16A–G16P

G15 remains the operating-model authority, G16A the persistence architecture
authority, and G16P the Closed planning authority for this exact eviction
slice. G16B–G16O remain immutable historical and implementation authorities.

## 3. Exact implemented boundary

The slice evolves the existing sign-in function in place, implements stable
count-ten eviction, adds one audit event and one column-ACL group, and preserves
historical replay. It creates no parallel function or application composition.

## 4. Current-application preservation

The application remains filesystem-backed with exactly 30 FastAPI operations
and 30 health capabilities. FastAPI imports no PostgreSQL composition and no
database connection is created at startup.

## 5. Revision identity and graph

The sole head is `g16p0008`, whose parent is `g16n0007`:

```text
g16b0001 → g16c0002 → g16g0003 → g16i0004
→ g16j0005 → g16l0006 → g16n0007 → g16p0008
```

## 6. Exact current inventory

The head has 8 revisions, 6 business tables, 69 columns, 31 physical indexes,
25 RLS policies, 8 production functions, 25 auth-function-owner ACL groups,
6 auth-runtime EXECUTE signatures, 8 capability roles, 5 environment login
classes, 3 capability-role memberships, 5 environment-login memberships,
4 Engine/Session families, 16 authorization failure categories, and 11 audit
event names.

## 7. Provider-neutral terminal-event rename

`ExistingBindingSignInSessionRequest` now uses `terminal_event_id` in unchanged
position 17 with unchanged UUID type. There is no `login_failed_event_id`
compatibility alias.

## 8. Gateway evolution

The gateway retains the same method and positional 18-argument invocation. Its
seventeenth bind is `p_terminal_event_id`; the ten result columns are unchanged.

## 9. Auth UoW preservation

The PostgreSQL auth unit of work is byte-identical. Its one-Session,
one-transaction, explicit commit/rollback and terminal cleanup contract remains
unchanged.

## 10. Mapping and audit-constraint delta

The mapping adds only `session_evicted` to the closed event vocabulary and
aligns the existing five audit constraints. It adds no table, column, index,
foreign key, relationship, or payload field.

## 11. Canonical function identity

`gmi.sign_in_existing_binding_and_issue_application_session` retains its exact
18 input types and ten-column result. It remains strict, volatile, parallel
unsafe, non-leakproof, static-SQL, security-definer code with `pg_temp` last.

## 12. Replay v1/v2 compatibility

New callers bind opaque v2 replay digests under the future service domain
`gmi.auth.sign-in-session-replay.v2` and capacity mode
`stable-lrs-eviction-v1`. PostgreSQL derives neither digest nor lock key.

## 13. Historical terminal replay

Historical G16O success, ordinary local failure, and
`session_capacity_reached` failure remain exactly replayable without adding an
eviction event or rewriting historical state.

## 14. Active-session predicate

Active means `revoked_at IS NULL`, `idle_expires_at > p_observed_at`, and
`absolute_expires_at > p_observed_at`. Expired or revoked rows are neither
counted nor rewritten.

## 15. Count 0–9 behavior

No victim is selected. One requested session is issued, identity snapshot and
attempt linkage are completed, and exactly `login_succeeded` plus
`session_issued` are appended.

## 16. Count 10 eviction behavior

Exactly one stable victim is revoked before exactly one requested session is
inserted. The final active count remains ten and exactly three terminal audit
rows describe the successful sign-in and eviction.

## 17. Count greater than 10 fail-closed behavior

The function raises SQLSTATE `23514`. It selects no victim, performs no
mutation, appends no terminal audit, and leaves the attempt nonterminal.

## 18. Stable victim selection

The victim is the first locked active row ordered by `last_seen_at ASC`,
`created_at ASC`, then `session_id ASC`. `SKIP LOCKED` and randomness are absent.

## 19. Exact revocation mutation

Only `revoked_at = p_observed_at` and
`revocation_reason = 'session_capacity_eviction'` change. No token, expiry,
rotation, last-seen, or other session field changes, and no session is deleted.

## 20. Terminal-event ownership

Below capacity, `terminal_event_id` owns no row. Expected local failure uses it
for exactly one `login_failed`; count-ten success uses it for exactly one
`session_evicted`. All three event IDs are distinct and collision-checked.

## 21. Session-evicted audit event

`session_evicted` is succeeded/sign-in audit evidence with reason
`session_capacity_eviction`, current attempt and user, null external identity,
and the victim session identifier. It contains no email, token, digest, lock,
metadata, IP, provider payload, free text, or SQL.

## 22. Audit cardinality

Success below capacity has two terminal rows; eviction success has three;
expected local failure has one; count greater than ten adds none.

## 23. New no-eviction replay

Replay checks the opaque digest, completed linkage, identity snapshot, issued
session, times, metadata, two audit rows, correlation and absence of a terminal
event row, then returns `replayed = true` with zero writes.

## 24. New eviction replay

Replay additionally recovers the victim from `session_evicted`, validates its
exact revocation time/reason, and returns without a second victim update,
session insert, identity update, or audit append.

## 25. Local-failure replay

The digest, failed time/category, `login_failed` event ID, correlation and null
subject links must match. Divergence fails with SQLSTATE `23505`.

## 26. Locking and concurrency

The function preserves attempt-row, identity/email advisory, ordered identity
and user rows, user-session-set advisory, ordered active sessions,
session-digest advisory, proposed-session rows, sorted event-ID advisory locks,
collision reads, then mutation order. Waiting transactions re-evaluate the
active set after acquiring locks.

## 27. RLS preservation

All 25 policy names, commands, roles, predicates, ENABLE RLS and FORCE RLS
states are unchanged. Policy delta is zero.

## 28. ACL delta

The sole ACL delta grants the function owner column UPDATE on
`application_sessions.revoked_at` and `revocation_reason`. There is no DELETE,
table-wide UPDATE, grant option, or runtime table access.

## 29. Upgrade preconditions/order

Upgrade verifies exact `g16n0007` catalogs, roles, ownership, grants, function
metadata, constraints, capacity and dependency state; takes six lexical
ACCESS EXCLUSIVE locks; rebuilds five constraints; adds one ACL group; and
drops/recreates the exact function with `RESTRICT` under its owner.

## 30. Protocol-transition guard

The guard runs before and after the table locks and rejects consumed-pending or
still-unexpired nonterminal sign-in attempts. Expired unconsumed attempts cannot
authorize work.

## 31. Downgrade and data preservation

Downgrade rejects eviction audit/reason markers, active protocol-transition
attempts, external dependencies and catalog drift. Otherwise it restores the
exact G16O constraints, ACL and function input name without deleting or
rewriting business data.

## 32. Historical migration immutability

All seven predecessor migration hashes remain exact. G16Q adds only the new
linear `g16p0008` file.

## 33. Real PostgreSQL acceptance

The repository-owned verifier passed PostgreSQL 18.6 (`server_version_num`
`180006`) with exact inventories, replay/concurrency/security lifecycle,
mandatory skips zero, and complete cleanup.

## 34. Current-gateway downgrade compatibility

The current gateway's positional `terminal_event_id` bind occupies the old
function's seventeenth position after downgrade to `g16n0007`. Representable
no-eviction replay works without a Python source rollback, then re-upgrade
restores G16Q.

## 35. Privacy and safe output

The verifier emits only bounded version, inventory, pass-label, mandatory-skip
and cleanup fields. It prints no connection, principal, identifier, token,
digest, lock, metadata, row, SQL, or filesystem value.

## 36. Cleanup

All Sessions and Engines close; coordinated work completes; synthetic rows and
dependencies are removed; migrations return to base; task roles, memberships,
database, container and task-only infrastructure are removed.

## 37. AuthDB-3/4 exclusions

Session touch, rotation, logout, manual revocation, listing, bulk revocation,
account/operator lifecycle, retention and deletion remain unapproved and
unimplemented. AuthDB-3 is not started.

## 38. Provider-neutral/Auth0/BFF sequencing

No Auth0, OIDC network, Cookie, CSRF, browser session, email, provider adapter,
BFF route, or React account UX is composed. Later work must separately own
audit retention/minimization before FastAPI authentication traffic may compose.

## 39. Compatibility and non-goals

Public schemas, reports, Project Records, source/model behavior, frontend and
WebExtension remain unchanged. No report/project PostgreSQL persistence,
filesystem migration, selected-source runtime, deployment, backup or PITR is
implemented.

## 40. Verification results

Ruff format/lint, strict mypy, focused and full pytest, clean and hostile
offline CLI, Alembic offline SQL, no-connect inventory, documentation/static
checks and the zero-skip PostgreSQL verifier are the delivery gates. Frontend,
WebExtension, browser, Chrome, live providers, hosted and recovery gates are
explicitly omitted—not passed.

## 41. Delivery

G16Q uses direct fast-forward delivery with one material commit and a later
two-file push-status correction. It creates no PR, merge commit, tag, Release,
asset, or repository-metadata change.

## 42. Later G16R planning relationship

[G16R](phase_6g_g16r_current_session_touch_idle_expiry_refresh_and_current_session_revocation_critical_path_decomposition_and_exact_first_migration_contract_freeze.md)
later closes the docs-only AuthDB-3 split and freezes future `g16r0009` as
the exact current-session touch/idle-refresh/current-revocation contract over
this unchanged head. Its future functions must reuse G16Q's per-user
session-set lock domain and preserve count-ten victim correctness. G16R creates
no revision or runtime and does not change G16Q's Closed status, evidence,
inventory, migration, replay, or application-preservation claims.

## 43. Later G16S implementation relationship

[G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
later implements the corrected first AuthDB-3 slice as linear child
`g16r0009`. Touch and local revocation reuse G16Q's per-user session-set lock
domain and preserve stable count-ten eviction, deterministic victim selection,
terminal-event ownership, and v1/v2 replay. G16Q remains Closed.

## 44. Later G16U rotation compatibility relationship

[G16U](phase_6g_g16u_application_session_rotation_runtime_foundation.md)
later implements G16T's same-row rotation contract at `g16t0010`. Rotation
reuses G16Q's per-user session-set lock and a distinct new-digest lock, changes
no active-session count, and preserves the hard maximum of ten, stable victim
ordering, single-victim eviction, and historical sign-in replay. G16Q remains
Closed.

## 45. Later G16W own-session compatibility relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements the G16V owner-session contract at `g16v0011`. Revoke-one and
revoke-all reuse G16Q's per-user session-set lock; summary and revoke-all enforce
the existing maximum-ten invariant. Stable least-recently-seen eviction,
deterministic victim selection, terminal-event ownership, and sign-in replay are
unchanged. G16Q remains Closed.

## 46. Later G17Q Runtime-4 caller relationship

[G17Q](phase_6g_g17q_oidc_runtime_4_authentication_handoff_contract_freeze.md)
later freezes the provider-neutral caller of G16Q's unchanged sign-in function.
New Runtime-4 calls use only `gmi.auth.sign-in-session-replay.v2`,
`stable-lrs-eviction-v1`, maximum ten, and the exact current field order.
Future G17R owns dedicated-key lock/replay derivation; future G17S owns
pre-auth routing, strict request/result parity, and exactly one AuthDB-2
mutation. R1 routes absent binding through generic `identity_not_found`, and
S1 leaves existing-binding sign-up with activation. G17Q changes no
`g16p0008` migration, eviction behavior, database evidence, or current 30/30
application composition.

## 47. Later G17R Runtime-4A replay relationship

[G17R](phase_6g_g17r_oidc_runtime_4a_identity_normalization_and_auth_mutation_security_foundation.md)
later implements the pure current sign-in-v2 canonical builder with maximum ten
and `stable-lrs-eviction-v1`. Every raw field is wrapped exactly once in an
unsigned four-byte big-endian length after the domain/NUL separator; variable
text, digest, and canonical JSON are not double-prefixed. The dedicated K1
epoch also derives per-user session-set and session-digest locks. G17S later
implements the caller. `g16p0008`, stable eviction, historical evidence and
current filesystem-backed 30/30 composition remain unchanged.

## 48. Later G17S eviction-capable caller relationship

[G17S](phase_6g_g17s_oidc_runtime_4b_authentication_handoff_foundation.md)
later implements one sign-in-v2 call through G16Q's unchanged current function.
It hardcodes maximum ten and `stable-lrs-eviction-v1`, passes the neutral
terminal event, commits exact issued/unavailable results, and exposes no victim
or capacity oracle. Its real PostgreSQL owner proves the stable LRS victim, one
eviction audit append, exact replay with zero second eviction, and same-user
concurrency. `g16p0008` and G16Q's historical evidence are unchanged.
