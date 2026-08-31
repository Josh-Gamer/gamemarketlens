# Phase 6G-G16R.1 — Security-Audit Provider-Alias Contract Correction and AuthDB-3A Runtime Readiness Alignment

## 1. Classification and starting authority

Phase 6G-G16R.1 is an explicitly approved docs-only, planning-only,
contract-correction-only authentication/database architecture alignment and
zero-runtime repository delivery. It implements no migration, function, Python
surface, test, verifier, database object, provider call, BFF behavior, Cookie,
CSRF, route, UI, deployment, tag, or Release.

The exact starting pushed `main` is
`505c7e4641830e21386fd4aca769b44e55cc0fdd`, title
`docs: record Phase 6G-G16R push status`, tree
`a33d7f66cb59239f30077c071e24fb370d7699cb`, sole parent
`da1a8f8a5d53da93c938ed40f247fddeb73394ba`. Native Git, direct remote,
tracking ref, `FETCH_HEAD`, and the GitHub connector agree. Local main is zero
ahead and zero behind, all registered worktrees are clean, and moved-main did
not trigger.

The fixed annotated tag `v0.9-provider-neutral-game-research` remains tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`. GitHub Release
`370723421`, title `v0.9 — Provider-Neutral Game Research`, is published,
non-draft, non-prerelease, latest, and has zero custom assets.

## 2. G16R delivery preservation

G16R's Git delivery remains lawful and Closed. Its material commit is
`da1a8f8a5d53da93c938ed40f247fddeb73394ba`, title
`docs: freeze current-session lifecycle slice`, tree
`a8ed71931420bf1c903f5448c6e88e73a84db645`, sole parent
`0d33821abbcd16cae5ed4c980e07b25df6cd68a4`. Its status commit is the
starting `main`. G16R delivered a valid decomposition and future contract, but
one exact audit-row field contradicted current source. This correction does not
invalidate the delivery, reopen G16Q, or redesign AuthDB-3A.

## 3. Current source contradiction

G16R originally required both `session_touched.provider_alias = NULL` and
`session_revoked.provider_alias = NULL`. The same contract claimed zero column
delta, zero mapping delta, an unchanged provider constraint, and representable
static INSERTs. Current pushed source proves those claims cannot coexist:

- the relational column is `provider_alias text NOT NULL`;
- the SQLAlchemy mapping is `Mapped[str]` with `nullable=False`;
- `ck_security_audit_events_provider` requires
  `provider_alias = 'auth0'`; and
- current migration functions and verifier evidence use exact `auth0`.

The null value would fail before a future row could satisfy the unchanged
catalog. AuthDB-3A runtime was therefore not eligible to begin while the exact
row contract remained contradictory.

## 4. Current `provider_alias` relational and mapping authority

Current `g16j0005` relational authority is exactly:

```text
provider_alias TEXT NOT NULL
ck_security_audit_events_provider:
    provider_alias = 'auth0'
```

Current SQLAlchemy authority is exactly:

```text
provider_alias: Mapped[str] = mapped_column(Text, nullable=False)
```

The accepted verifier catalog also records provider alias as non-null and
requires the provider check constraint. G16L, G16N, and G16P preserve this
foundation.

## 5. G16J relationship

G16J defines audit `provider_alias` as exactly `auth0`, never an issuer or
tenant detail. G16R.1 preserves that authority. It does not rewrite G16J's
decision-time body, AuthDB-1 contract, historical migration, or accepted
runtime evidence.

## 6. Candidate correction options

| Option | Exact shape | Decision |
| --- | --- | --- |
| A | Make provider alias nullable and weaken the provider constraint | Rejected: expands schema and mapping and contradicts the zero-delta contract. |
| B | Add a second local provider vocabulary value | Rejected: expands provider semantics and changes the current constraint. |
| C | Use exact `auth0` for both new rows | Selected: satisfies current relational, mapping, and G16J authority with no structural change. |

## 7. Rejection of nullable-provider schema expansion

Dropping `NOT NULL`, making the ORM field optional, or weakening the check
constraint would create a column, mapping, migration, catalog, privacy, test,
and verifier delta outside this correction. It would also make the revised-v1.0
single-provider context less exact. No nullable-provider expansion is approved.

## 8. Selected exact `auth0` correction

The terminal correction is exactly:

```text
session_touched.provider_alias = 'auth0'
session_revoked.provider_alias = 'auth0'
```

No second provider alias exists. No `local`, `gmi`, or `internal` alias is
introduced. The provider column, mapping, and constraint remain unchanged.

## 9. Corrected `session_touched` row

The exact future row is:

- `event_name = 'session_touched'`;
- `outcome = 'succeeded'`;
- `reason_code = NULL`;
- `authorization_attempt_id = NULL`;
- `provider_alias = 'auth0'`;
- `intent = NULL`;
- `subject_user_id = current user`;
- `external_identity_id = NULL`;
- `application_session_id = current session`;
- `correlation_id = exact correlation UUID`; and
- `occurred_at = persisted observed time`.

It is emitted only when touch timestamps persist. Coalesced and unavailable
touches write no audit row.

## 10. Corrected `session_revoked` row

The exact future row is:

- `event_name = 'session_revoked'`;
- `outcome = 'succeeded'`;
- `reason_code = 'user_logout'`;
- `authorization_attempt_id = NULL`;
- `provider_alias = 'auth0'`;
- `intent = NULL`;
- `subject_user_id = current user`;
- `external_identity_id = NULL`;
- `application_session_id = current session`;
- `correlation_id = exact correlation UUID`; and
- `occurred_at = revoked_at`.

Only the first lawful current-session revocation writes this row. Repeat and
unavailable revocations write no audit row.

## 11. Provider-context semantics versus provider network activity

For these rows, `provider_alias = 'auth0'` identifies the current revised-v1.0
single managed identity-provider family bound to the application session and
account context. It does not state that touch or logout called Auth0. It does
not state that Auth0 sent, confirmed, accepted, or observed the event.

The GMI PostgreSQL transaction owns local touch, revocation, and audit append.
Auth0 logout remains outside that transaction. Auth0 logout failure never
restores or rolls back a committed local revocation.

## 12. Unchanged provider constraint

`ck_security_audit_events_provider` remains exactly:

```text
provider_alias = 'auth0'
```

Future `g16r0009` must not drop, rebuild, rename, weaken, or replace it.

## 13. Unchanged mapping/nullability

The relational column remains `TEXT NOT NULL`. The SQLAlchemy field remains
`Mapped[str]` with `nullable=False`. No migration or mapping delta is approved.

## 14. Unchanged five-constraint rebuild set

Future `g16r0009` still rebuilds exactly:

1. `ck_security_audit_events_name`;
2. `ck_security_audit_events_reason`;
3. `ck_security_audit_events_intent`;
4. `ck_security_audit_events_attempt`; and
5. `ck_security_audit_events_subject_links`.

It does not rebuild `ck_security_audit_events_provider`.

## 15. Unchanged inventory

The future G16R inventory remains exactly 9 revisions, 6 business tables,
69 columns, 31 physical indexes, 25 RLS policies, 10 production functions,
26 auth-function-owner ACL groups, 8 auth-runtime EXECUTE signatures,
8 capability roles, 5 environment login classes, 3 capability-role
memberships, 5 environment-login memberships, 4 Engine/Session families,
16 authorization failure categories, and 13 security-audit event names.

The structural delta remains zero tables, columns, indexes, policies, roles,
logins, memberships, and Engine/Session families.

## 16. Unchanged RLS/ACL/EXECUTE plan

The 25-policy matrix remains exact. The function owner remains
`gmi_auth_function_owner`; the caller remains `gmi_auth_runtime`. The future
touch grant remains one logical `UPDATE (last_seen_at, idle_expires_at)` group,
current revocation reuses the existing revocation columns, and the two exact
function signatures receive the same two EXECUTEs. No runtime table access,
PUBLIC EXECUTE, table-wide UPDATE, policy, role, or membership is added.

## 17. Unchanged migration/downgrade plan

Future revision identity remains `g16r0009` over `g16p0008`. Upgrade still
locks the same three tables, rebuilds only the five listed audit constraints,
adds the same touch grant, creates the same two hardened functions, and applies
the same fail-closed preconditions and postconditions.

Downgrade still rejects rows using the two new audit names or `user_logout`,
unexpected dependencies, overloads, and catalog drift. It removes the same two
functions and touch grant and restores the exact G16Q five-constraint state.
The provider column, mapping, and provider constraint remain exact through
downgrade and re-upgrade.

## 18. Unchanged privacy boundary

Neither corrected row contains provider issuer, provider subject, normalized
email, raw session token, session digest, key ID, Cookie, CSRF value, metadata,
IP, provider payload, free-form text, SQL, database URL, credential, tenant, or
network receipt. Exact `auth0` is the bounded provider-family context required
by current schema authority, not evidence of provider activity.

## 19. AuthDB-3A runtime readiness after correction

The contradiction is closed when this docs-only correction is delivered.
AuthDB-3A runtime then becomes eligible for a separately approved bounded
implementation slice. A later implementation must prove exact `auth0` on both
new event families while preserving the non-null mapping and unchanged provider
constraint.

## 20. Runtime remains separately unapproved

G16R remains Closed. Current database head remains `g16p0008`.
`g16r0009`, `gmi.touch_current_application_session`, and
`gmi.revoke_current_application_session` do not exist. AuthDB-3A runtime remains
unapproved, unimplemented, and not started. AuthDB-3B, AuthDB-3C, and AuthDB-4
remain future. No implementation prompt is produced by this correction.

## 21. Docs-only verification

Verification is limited to Git/native/connector authority, exact source
contradiction inspection, material-path allowlisting, complete and staged diff
review, `git diff --check`, strict UTF-8 without BOM, LF, final newline,
trailing-whitespace, heading, fence, table, link, exact-string, inventory,
zero-runtime-path, staged-blob, privacy, fixed-v0.9, and delivery-reconciliation
checks.

Ruff, mypy, pytest, Alembic execution, PostgreSQL, Docker, CLI, frontend,
WebExtension, browser, Chrome, Auth0, OIDC, email, live providers, deployment,
backup, recovery, and Gate 2 are **OMITTED — NOT PASSED**. Historical G16Q
results are not G16R.1 execution evidence.

## 22. Delivery contract

G16R.1 uses direct fast-forward delivery:

```text
local-only branch codex/phase-6g-g16r-1-audit-provider-alias-correction
→ material commit "docs: correct current-session audit provider alias"
→ fresh moved-main guard
→ clean local main fast-forward
→ first main-only push and native/direct/GitHub read-back
→ exact PROJECT_HANDOFF.md and docs/history/milestone_history.md correction
→ status commit "docs: record Phase 6G-G16R.1 push status"
→ second main-only push and final reconciliation
```

There is no remote feature branch, PR, merge commit, force push, tag, Release,
asset, or repository-metadata action.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## 23. Later G16S implementation relationship

[G16S](phase_6g_g16s_current_session_touch_idle_expiry_refresh_and_current_session_revocation_runtime_foundation.md)
later implements the corrected runtime contract. Both persisted lifecycle audit
rows now use exact `provider_alias = 'auth0'`, while the non-null column,
SQLAlchemy mapping, and provider constraint remain unchanged. G16R.1 remains a
Closed correction and its historical evidence is not rewritten.
