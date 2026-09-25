# Phase 6G-G16W.1 — Own-Session Lock-Order and Function-Hardening Authority Documentation Alignment

## 1. Classification and starting authority

Phase 6G-G16W.1 is an explicitly approved docs-only, authority-correction-only
slice with zero runtime, zero database, zero provider, and zero application
composition. It aligns current authority prose with the already-correct G16W
runtime and does not repair or extend implementation.

The verified starting pushed `main` is exact commit
`d45b60ec5b00ad64b4ce7e3caacbd8a4352baff6`, title
`docs: record Phase 6G-G16W push status`, tree
`3c51549b579bdbb019bb8f4776634eadedb3ed86`, with sole parent
`91ed22b5ece41754b8f94ebf880f31b77d21b217`. Native fetch, `FETCH_HEAD`, local
and tracking refs, direct remote, GitHub branch read-back, and zero/zero ahead/
behind agreed at that identity before branch creation. All registered worktrees
were clean, and the exact local and remote feature-branch name was available.

## 2. G16W closure preservation

G16W runtime remains **Pass**, and G16W remains **Closed**. G16W.1 changes no
implementation, and the AuthDB-3 persistence/database family remains **Closed**.
The earlier classification "Pass with non-blocking documentation alignment" was
the input to this correction; it was not a runtime, migration, test, verifier,
or database failure.

## 3. Exact documentation defects

The pre-correction G16W subject prose contained exactly these authority defects:

- revoke-all session-summary display order was conflated with database row-lock
  order;
- actor lock-order prose inverted the expected-user row lock and the session-set
  advisory lock;
- the phrase "non-volatile" contradicted the literal catalog volatility term;
- the abbreviated search path omitted trailing `pg_temp`; and
- the complete catalog terminology for volatility, parallel safety, strictness,
  security-definer state, leakproof state, ownership, search path, EXECUTE, and
  overload absence was not recorded together.

These were documentation defects only. G16W's migration, production source,
tests, verifier, inventory, and recorded acceptance already expressed the G16V
contract correctly.

## 4. Runtime and source authority

Both mutation functions already implement this actor sequence:

```text
validate bounded inputs and observation time
→ lock expected user row FOR UPDATE
→ acquire per-user session-set advisory transaction lock
→ lock and prove current actor application-session row FOR UPDATE
```

Revoke-one then applies the target-owner and noncurrent predicates before target
`FOR UPDATE`. A foreign target row is not locked; foreign, missing, current,
expired, or revoked targets remain the same generic `unavailable` result.

Revoke-all then locks the exact active own set with the implemented SQL:

```sql
ORDER BY candidate.session_id ASC
FOR UPDATE
```

Current migration source, unit/static tests, and the PostgreSQL verifier agree
with these runtime contracts. G16W.1 does not execute or rerun them.

## 5. Summary display order versus mutation lock order

The two stable orders serve different purposes and are not interchangeable:

| Contract | Exact order | Purpose |
| --- | --- | --- |
| Session-summary display | `last_seen_at DESC` → `created_at DESC` → `session_id ASC` | Owner-facing stable summary presentation |
| Revoke-all active-row lock | `session_id ASC` | Deterministic database row-lock acquisition before bulk mutation |

The summary adapter retains its display order and performs no row lock. The
revoke-all function retains its UUID-ascending `FOR UPDATE` lock order.

## 6. Exact function hardening

The exact function identities are:

```text
gmi.revoke_one_other_own_application_session(
  uuid, uuid, bytea, uuid, bigint, timestamptz, uuid, uuid
)

gmi.revoke_all_application_sessions(
  uuid, uuid, bytea, bigint, timestamptz, uuid, uuid
)
```

Each exact signature has the same complete catalog and DDL contract:

- language: `LANGUAGE plpgsql`;
- volatility: `VOLATILE`;
- parallel safety: `PARALLEL UNSAFE`;
- strictness: `STRICT`;
- execution context: `SECURITY DEFINER`;
- leakproof state: non-LEAKPROOF;
- owner: `gmi_auth_function_owner`;
- search path: `pg_catalog, gmi, pg_temp`;
- PUBLIC EXECUTE: absent;
- runtime EXECUTE: only the exact signature grant to `gmi_auth_runtime`; and
- overloads: absent.

The exact owner, hardened search path, catalog-qualified persistent references,
PUBLIC revocation, runtime-only exact grants, and overload absence retain the
already-implemented poisoning and privilege boundary.

## 7. Zero-runtime impact

G16W.1 modifies no migration, production Python, test, verifier, RLS policy,
ACL, function signature, function body, database inventory, application route,
or health capability. Current database head remains `g16v0011`. Exact inventory
remains 11 revisions, 6 business tables, 69 columns, 31 indexes, 25 policies,
13 functions, 27 auth-function-owner logical ACL groups, 11 auth-runtime
EXECUTE signatures, 8/5/3/5/4 role/login/membership/Engine counts, and 16/15
failure/audit-name counts. The application remains filesystem-backed and
PostgreSQL-uncomposed at exactly 30 FastAPI operations and 30 health
capabilities.

## 8. Current-state preservation

G16W remains an implemented but uncomposed database/persistence foundation. It
does not make own-session management, authentication, Cookie/CSRF, Auth0, OIDC,
or PostgreSQL persistence part of the shipped application. The current shipped
product remains the local filesystem-backed application, including its separate
filesystem Automatic Report History and Project Records continuity.

AuthDB-4, the provider-neutral Session Security Core, CSRF Core, OIDC Core,
Auth0 adapter/provisioning, FastAPI BFF, React account UX, report/project
PostgreSQL composition, filesystem migration, selected-source runtime,
deployment, backup/restore/PITR, and Gate 2 remain unapproved or not started as
applicable.

## 9. Verification boundary

G16W.1 verification is limited to native/direct/GitHub authority checks;
worktree and branch checks; exact material and status path allowlists; complete
unstaged and staged diff review; staged/worktree blob equality;
`git diff --check`; UTF-8 without BOM; LF with final newline; trailing-
whitespace, heading, fence, table, inline-code, relative-link, title/path,
privacy, binary, rename, delete, mode, and exact-correction assertions; runtime-
blob preservation; inventory and boundary preservation; and fixed-v0.9
read-back.

The following are **OMITTED — NOT PASSED**:

- Python environment execution;
- Ruff;
- mypy;
- pytest;
- Alembic execution;
- PostgreSQL;
- Docker;
- CLI;
- frontend;
- WebExtension;
- browser;
- real Chrome;
- native download;
- Auth0/OIDC/OAuth/email;
- live provider;
- deployment;
- backup/restore/PITR; and
- Gate 2.

Historical G16W results remain repository-recorded historical evidence; they
are not rerun in G16W.1.

## 10. Fixed v0.9 preservation

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`
remains titled `v0.9 — Provider-Neutral Game Research`, published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G16W.1 changes no
tag, Release, asset, or repository metadata.

## 11. Delivery boundary

The approved delivery path is direct fast-forward from one local-only feature
branch, with main-only pushes. It permits no pull request, merge commit, rebase,
squash, cherry-pick onto main, force push, remote feature branch, tag, Release,
asset, or repository-metadata action. Material delivery changes only `AGENTS.md`,
the G16W subject, and this G16W.1 authority document; only after successful
material push and read-back may the compact status correction update
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Later G17I relationship

G17I separately reuses the corrected current lock-order and function-hardening
authority without changing a migration, function, verifier, or catalog object.
The application service derives the actor's user-session-set lock exactly once
before event UUID generation and supplies that key to the existing function.
G16W.1 remains Closed documentation alignment; G17I is an uncomposed runtime
consumer, not a replacement authority.
