# Phase 6G-G16U.1 — G16U Starting-Authority Tree Correction and Closure Alignment

## 1. Classification

Phase 6G-G16U.1 is an explicitly approved docs-only, authority-correction-only,
repository-metadata-alignment slice. It is a zero-runtime and zero-database
change. It corrects one commit-tree transcription contradiction in current
repository documentation and does not rewrite or reimplement G16U.

## 2. Current pushed-main authority

The verified starting pushed `main` is commit
`d907abb394ef81bce23d33e7f26de678a7605a38`, title
`docs: record Phase 6G-G16U push status`, tree
`c9cf5556c7354d1274df0948ba495576373bf84d`, with sole parent
`97ede98a031bbeb4218f8576a215237d51a5a695`. Fresh native fetch,
`FETCH_HEAD`, local `main`, `origin/main`, direct remote `main`, and GitHub
connector read-back agreed at zero ahead and zero behind before the correction.
This is not a moved-main event.

## 3. G16U material/status delivery preservation

The G16U material commit remains
`97ede98a031bbeb4218f8576a215237d51a5a695`, title
`feat: add application-session rotation`, tree
`11dc138dd9c338607fd4a1bc54aa31900cf92ff0`, with sole parent
`50cdd9ed98af105678848bc26202ed19736af70b`. It retains its exact 31-path,
4,101-addition, and 219-deletion scope.

The G16U status commit remains
`d907abb394ef81bce23d33e7f26de678a7605a38`, title
`docs: record Phase 6G-G16U push status`, with sole parent the material commit.
It retains its exact two-path, 170-addition, and 1-deletion scope in
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`.

## 4. Canonical G16T status-commit object

G16U started from the G16T status commit
`50cdd9ed98af105678848bc26202ed19736af70b`, title
`docs: record Phase 6G-G16T push status`, canonical tree
`b96a89510f8e687e4441eb6707a6c6a6fb5ef315`, with sole parent the G16T
material commit `c1cc1bd0a9b082efa8d5c038cff5aca70da1db64`.

The starting SHA, title, and sole parent were already correct. Only the recorded
tree metadata was wrong. The G16U material commit's parent linkage to this exact
starting commit is correct.

## 5. Native Git tree proof

Native `git show -s --format=%T` on commit `50cdd9ed…` returned exact tree
`b96a89510f8e687e4441eb6707a6c6a6fb5ef315`. Native `git cat-file -p` on the
same commit independently returned the same tree, the exact sole parent, and the
exact title. A direct fetch of the commit from the configured HTTPS remote
completed before the local object proofs, and the linear ancestry through the
G16U material and status commits remained intact.

## 6. GitHub connector tree proof

The GitHub raw commit object for `50cdd9ed…` independently returned exact tree
`b96a89510f8e687e4441eb6707a6c6a6fb5ef315`, exact sole parent
`c1cc1bd0a9b082efa8d5c038cff5aca70da1db64`, and exact message
`docs: record Phase 6G-G16T push status`. GitHub and native object authority
therefore agree.

## 7. Wrong G16U-subject value

The G16U subject previously associated the starting commit with the incorrect
tree abbreviated `b96a9814…6681`. G16U.1 replaces that recorded value with the
canonical tree and changes no other starting-commit field.

## 8. Wrong handoff/history value

The G16U records in `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md` previously associated the same starting
commit with a different incorrect tree abbreviated `b96a720c…8662`. The compact
pushed-status correction replaces that recorded value with the same canonical
tree.

## 9. Exact canonical correction

Every current authority that records commit `50cdd9ed…` together with its tree
uses exact tree `b96a89510f8e687e4441eb6707a6c6a6fb5ef315`. No alternative tree
value is accepted or created.

## 10. Why this is documentation metadata only

The contradiction was a transcription and alignment error in tracked authority
prose. Native and GitHub commit objects already agreed. Git commits, trees,
parents, ancestry, and history are not modified. The correction does not create a
new tree for the G16T status commit, repair a runtime defect, or alter the G16U
material linkage.

G16U source, migration, tests, verifier, and runtime require no correction or
rerun. The historical execution evidence is **repository-recorded; not rerun in
G16U.1**.

## 11. G16U runtime closure preservation

The G16U runtime implementation verdict remains **Pass** and G16U remains
**Closed**. G16U.1 removes the known starting-tree metadata contradiction from
current closure authority without reopening Gate 1 or changing runtime
acceptance. The implemented contract remains same-row and same-session rotation,
five exact mutation columns, no grace, no replacement row, exact
`session_rotated`, exact `provider_alias = 'auth0'`, policy delta zero, and a
function-only auth gateway. PostgreSQL remains uncomposed from FastAPI.

## 12. Current `g16t0010` graph and inventory preservation

Current Alembic head remains `g16t0010` in the unchanged linear ten-revision
graph. Exact current inventory remains:

| Inventory | Count |
| --- | ---: |
| revisions | 10 |
| business tables | 6 |
| columns | 69 |
| indexes | 31 |
| RLS policies | 25 |
| production functions | 11 |
| auth-function-owner ACL groups | 27 |
| auth-runtime EXECUTE signatures | 9 |
| capability roles | 8 |
| environment login classes | 5 |
| capability-role memberships | 3 |
| environment-login memberships | 5 |
| Engine/Session families | 4 |
| authentication failure categories | 16 |
| security-audit event names | 14 |

## 13. Current application 30/30 preservation

The current application remains filesystem-backed and PostgreSQL-uncomposed at
exactly 30 FastAPI method/path operations and 30 health capabilities. G16U.1
adds no FastAPI, React, WebExtension, provider, persistence, deployment, or
authentication composition behavior.

## 14. No runtime/test/verifier modification

G16U.1 changes no Alembic revision, production Python, SQL, SQLAlchemy mapping,
test, fixture, verifier, configuration, dependency manifest, lockfile, frontend,
or WebExtension path. The `g16t0010` migration, rotation source, focused tests,
and PostgreSQL verifier retain their existing blobs.

## 15. Verification confidence classification

Current commit/tree/parent/title facts, ancestry, changed paths, tracked-string
occurrences, fixed-v0.9 metadata, and unchanged runtime blobs are directly
verifiable through native Git and, where supported, GitHub read-back. Historical
local worktree state, native command execution, PostgreSQL 18.6 process
execution, Docker cleanup, and external-root cleanup are not independently
verifiable through the GitHub connector. Their G16U evidence remains repository-
recorded and is not new G16U.1 execution evidence.

## 16. Fixed v0.9 preservation

The annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release `370723421`
remains titled `v0.9 — Provider-Neutral Game Research`, published, non-draft,
non-prerelease, latest, and has zero custom uploaded assets. G16U.1 performs no
tag, Release, asset, or repository-metadata action.

## 17. AuthDB-3C eligibility after correction

With the tree-metadata contradiction removed, AuthDB-3C exact planning is again
the next descriptive candidate. AuthDB-3C remains unapproved, unimplemented, not
started, and without a final phase number. G16U.1 generates no AuthDB-3C planning
or runtime prompt and starts no AuthDB-4, provider-neutral service, Auth0, BFF,
or source-method track.

## 18. Docs-only verification

G16U.1 verification is limited to repository authority and documentation/static
checks: exact changed-path allowlists; complete and staged diff review;
`git diff --check`; UTF-8 without BOM; LF; final newline; trailing whitespace;
heading hierarchy; balanced fences; Markdown table topology; relative links;
exact path/title/SHA/tree/parent/commit metadata; native and GitHub canonical-tree
proof; wrong-value occurrence checks; runtime-blob preservation; fixed-v0.9
preservation; staged tree/blob equality; and no binary, rename, delete, or mode
change.

Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI, frontend,
WebExtension, browser, real Chrome, native download, Auth0, OIDC, OAuth, email,
live providers, hosted deployment, backup, restore, PITR, and Gate 2 are
**OMITTED — NOT PASSED**.

## 19. Delivery contract

G16U.1 uses direct fast-forward documentation delivery:

```text
local-only feature branch
→ material commit "docs: correct G16U starting authority tree"
→ fresh moved-main guard
→ clean local main fast-forward
→ first push of main only and native/direct/GitHub read-back
→ exact PROJECT_HANDOFF.md and docs/history/milestone_history.md status correction
→ status commit "docs: record Phase 6G-G16U.1 push status"
→ second push of main only and final reconciliation
```

The material commit changes exactly `AGENTS.md`, the corrected G16U subject, and
this G16U.1 subject. The status commit changes exactly the handoff and milestone
history. There is no remote feature branch, PR, merge commit, rebase, force push,
tag, Release, asset, Git-history rewrite, or runtime action.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 20. Later G16V planning relationship

[G16V](phase_6g_g16v_own_session_inventory_revoke_one_other_and_revoke_all_critical_path_decomposition_and_exact_migration_contract_freeze.md)
later closes the docs-only AuthDB-3C exact planning contract after independently
revalidating G16U and G16U.1 as Pass. This correction remains Closed; its
canonical G16T tree, material/status metadata, and no-runtime classification are
unchanged. Current head remains `g16t0010`; future `g16v0011` and its planned
safe summary and two functions do not exist. G16V adds no runtime, and AuthDB-4
remains future.

## 21. Later G16W implementation relationship

[G16W](phase_6g_g16w_own_session_inventory_revoke_one_other_and_revoke_all_runtime_foundation.md)
later implements the G16V contract at linear head `g16v0011`. This correction
remains Closed; G16W changes neither the canonical G16T starting tree nor G16U.1
material/status metadata. G16U runtime remains Pass and Closed. The current
application stays filesystem-backed 30/30, while application composition and
AuthDB-4 remain future.
