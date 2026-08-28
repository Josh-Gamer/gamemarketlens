# Game Market Intelligence Agent - Project Handoff

Last updated: 2026-08-28

## Authority and repository baseline

Repository: [Josh-Gamer/game-market-intelligence-agent](https://github.com/Josh-Gamer/game-market-intelligence-agent)

Authoritative repository state must be resolved directly from GitHub pushed
`main` at session start. Fetch the remote, resolve the exact remote SHA, and use
repository files at that SHA as the source of truth.

## Phase 6G-G16A — PostgreSQL Persistence, Canonical Artifact, and Filesystem Migration Architecture Freeze

This explicitly user-approved docs-only, planning-only database-and-migration
architecture freeze started from clean pushed `main`
`07f22caa38c794cf12d072306a7817c9a19f774e`, title `docs: record Phase 6G-G15
push status`, tree `aacc4ba9454920a235ad9f2340ec667a72711301`, sole parent
`3049281832172d3f25e4ea8361e7ea82e7689bfe`. Native fresh-fetch,
`FETCH_HEAD`, local/tracking/direct-remote `main`, GitHub connector, current and
primary-worktree cleanliness, and ahead/behind `0/0` agreed before branch creation
and editing. The fixed v0.9 annotated tag and latest published Release identity
also agreed.

G15 remains the current overall revised-v1.0 product and operating-model planning
authority. G16A is its subordinate current PostgreSQL persistence, canonical-
artifact, and filesystem-migration architecture authority. G16A is planning only:
PostgreSQL, authentication, account/session runtime, selected sources, and hosted
deployment remain unimplemented. Gate 2 remains mandatory, not approved, and not
started.

G16A prospectively corrects the non-runtime G15 section-15 planning-diagram
inconsistency. Auth/security architecture, PostgreSQL/migration architecture, and
provider-method decisions are parallel planning tracks. Provider-method decisions
do not depend on authentication implementation; provider runtime requires its
accepted method plus bounded database and authentication foundations, user
ownership, secrets, quota/cost, and persistence contracts. No other G15 product,
authentication, source, scope, gate, or non-goal decision changed.

The selected target uses PostgreSQL in the dedicated `gmi` schema, synchronous
SQLAlchemy 2.x with psycopg 3, one explicit `PersistenceUnitOfWork` and repository
ports, Alembic with one reviewed linear head, and separate least-privilege runtime,
migration, and backup/restore roles. Application owner predicates remain mandatory
with transaction-local user context and RLS defense in depth; the runtime role is
`NOBYPASSRLS` and has no DDL.

Canonical automatic-report Markdown and public JSON are exact `BYTEA` artifacts
with byte counts and SHA-256 values. Relational/`JSONB` metadata is a bounded query
projection, not artifact authority, and no separate relational Source Record,
Fact, or Claim tables are selected. The logical model covers users, external
identities, invitations, application sessions; Project Records and bounded
decision continuity; automatic reports, artifacts, and lineage tombstones;
migration batches/items; safe provider usage; and safe audit events. The hosted
retention target is latest five active eligible reports per user, enforced in the
publication transaction with owner locking, deterministic order, artifact removal,
and retained minimal lineage.

Filesystem migration is an explicit administrator/CLI `inventory → plan → stage
→ verify → activate → cutover` state machine with quarantine, pre-activation
rollback, explicitly supplied bootstrap-user ownership, no persisted source path,
no Manual Intake draft import, and no indefinite dual-read or dual-write. Current
Automatic Report History and Project Records adapters remain current runtime and
read-only migration sources. Development and CI require real PostgreSQL for
repository, transaction, locking, RLS, concurrency, and migration semantics;
SQLite is not an acceptance substitute. Hosted acceptance requires backup,
restore, PITR, portable export, documented RPO/RTO, and a completed restore drill.

The shipped product remains the unchanged local filesystem-backed Python modular
monolith, FastAPI, React, optional loopback WebExtension, seven report families,
exactly 30 FastAPI method/path operations, and 30 health capabilities.

The exact material scope is `AGENTS.md`, `docs/architecture.md`, the G15 subject,
and the new G16A subject. Proportional Markdown/static gates passed: exact scope
and modes; complete unstaged/staged review; staged/worktree blob equality;
heading, fence, table, Mermaid, node/edge, and relative-link checks; strict UTF-8
without BOM; LF/final newline/trailing-whitespace checks; exact roadmap edges;
logical-table/owner-isolation checks; privacy/secret/path and authority scans; and
`git diff --check`. Runtime, Ruff, mypy, pytest, CLI, frontend, WebExtension,
browser, native-download, PostgreSQL, SQLAlchemy, Alembic, migration, backup/
restore/PITR, authentication, RLS, provider/model, deployment, and security gates
were **OMITTED — NOT PASSED**.

The material commit is `56d388953c29303fa45ba818788f715ce5836a07`
(`docs: freeze PostgreSQL persistence architecture`), tree
`0b9e9aff4f5575645063f94ec525e8c1f29cf5bc`, sole parent
`07f22caa38c794cf12d072306a7817c9a19f774e`. Its exact four-file Markdown diff
is 633 insertions and 15 deletions: `AGENTS.md` 12/5,
`docs/architecture.md` 33/0, the G15 subject 25/10, and the new G16A subject 563/0.
Clean local `main` fast-forwarded directly without a merge commit, and the first
push advanced only `main` to the material commit.

After the first push, native fresh-fetch, `FETCH_HEAD`, local, tracking, and direct
remote `main` reconciled at the material SHA with ahead/behind `0/0`. GitHub
branch, commit, one-ahead/zero-behind comparison, exact four-file statistics, G15
graph, G16A content, tag, and latest Release read-back agreed. The feature branch
remained clean, local-only, and absent from the remote. No command-scoped Git
transport recovery was used. No pull request, merge commit, force push, tag,
Release, asset, or repository-metadata action occurred.

This compact correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses title `docs: record Phase 6G-G16A
push status`. Its own final pushed SHA is intentionally not self-recorded; second-
push native/direct/GitHub read-back is the non-recursive final authority.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Phase 6G-G15 — v1.0 Operating Model, Authentication, PostgreSQL, and Selected Source Portfolio Rebaseline

This explicitly user-approved docs-only, planning-only, product-and-architecture-
governance current-authority rebaseline started from clean pushed `main`
`f1069831a18ecb5aa971b3cc7eb597c212fdb827`, title `docs: record Phase
6G-G14.2 push status`, tree `9199301e481419acbdfe15cb21ad6c6520baf661`,
sole parent `940a95f30e088c220969e683d286d7cf6dae24cf`. Native fresh-fetch,
`FETCH_HEAD`, local/tracking/direct-remote `main`, GitHub connector, current and
primary-worktree cleanliness, and ahead/behind `0/0` agreed before the local-only
feature branch and edits. The fixed v0.9 annotated tag and latest published
Release identity also agreed.

G15 supersedes G13 only for current v1.0 planning. G13 remains closed historical
planning authority and its Model L statements remain decision-time history.
G14.2 remains the unchanged Gate-1 closure authority: **Overall v1.0 Gate 1:
Mixed / Narrow — accepted with retained bounded limitations**.

The selected revised-v1.0 product is **Bounded Hosted Research Workspace v1.0**
under **Model H — Privately Hosted Individual-Account v1.0**. The selected auth
direction is a managed OIDC-compatible provider class, FastAPI BFF, and server-
side opaque PostgreSQL-backed application sessions for invite-only individual
accounts. PostgreSQL is the selected primary persistence requirement with
SQLAlchemy 2.x, psycopg 3, Alembic, initial canonical Markdown/JSON `BYTEA`
artifacts, per-user latest-five retention, and explicit filesystem migration,
rollback, backup/restore, and PITR requirements.

OpenCritic (`official_api_via_marketplace`), IsThereAnyDeal
(`official_first_party_api`), and Gamalytic
(`licensed_or_commercial_data_vendor`) are conditional selected source targets,
in that implementation order. Minimum credible revised v1.0 requires at least
one of those source dimensions to pass independent method, commercial-use,
runtime, and live-acceptance gates; preferred scope includes all three. A
successful API response or paid plan is not source truth, upstream authorization,
commercial clearance, or indefinite-retention authority.

Gate 2 remains mandatory, not approved, and not started. It becomes eligible only
after the separately approved auth/security, PostgreSQL/migration, account/session,
provider-method/runtime, hosted-deployment, operational, migration-rehearsal, and
formative-usability work selected by G15. Gate 3 expands to hosted security,
isolation, migration, backup/restore/PITR, source-license/live-acceptance, and
operations evidence. Gates 4 through 6 retain repository go/no-go, exact-target
preparation, and separately Release-qualified publication.

G15 changes planning authority only. The shipped product remains the local Python
modular monolith, FastAPI, React, optional loopback unpacked Chrome/Edge
WebExtension, filesystem-backed Automatic Report History and Project Records,
browser-local Manual Intake draft, seven report families, exactly 30 FastAPI
method/path operations, and 30 health capabilities. Authentication, PostgreSQL,
hosted deployment, and all three new sources are not implemented.

The exact material scope is `AGENTS.md`, `README.md`, `docs/architecture.md`,
`docs/project-positioning.md`, and
`docs/phase_6g_g15_v1_0_operating_model_authentication_postgresql_and_selected_source_portfolio_rebaseline.md`.
Proportional Markdown/static gates passed, including exact scope/modes, complete
unstaged and staged review, staged/worktree blob equality, heading/fence/table/
Mermaid/link checks, strict UTF-8 without BOM, LF/final newline/trailing-
whitespace checks, privacy/secret/path and authority-contradiction scans, and
`git diff --check`. Runtime, browser, provider/model, native-download, database,
authentication, migration, deployment, and security-penetration gates are
**OMITTED — NOT PASSED**.

The material delivery is commit
`3049281832172d3f25e4ea8361e7ea82e7689bfe` (`docs: rebaseline v1 hosted
operating model`), tree `69a349a6d8065740fae22cfa97c87ac514b8abbc`, sole
parent `f1069831a18ecb5aa971b3cc7eb597c212fdb827`. Its exact five-file Markdown
diff is 859 insertions and 107 deletions: `AGENTS.md` 25/16, `README.md` 29/28,
`docs/architecture.md` 42/45, the new G15 subject 743/0, and
`docs/project-positioning.md` 20/18. Clean local `main` fast-forwarded directly
without a merge commit, and the first push advanced only `main` to the material
commit.

After the first push, native fresh-fetch, `FETCH_HEAD`, local, tracking, and
direct remote `main` reconciled at the material SHA with ahead/behind `0/0`.
GitHub connector branch, commit, one-ahead/zero-behind comparison, exact five-file
statistics, subject-file read-back, tag, and latest Release agreed. The feature
branch remained clean, local-only, and absent from the remote. No command-scoped
Git transport recovery was used. No pull request, tag, Release, asset, or
repository-metadata action occurred.

This compact correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses title `docs: record Phase 6G-G15
push status`. Its own final pushed SHA is intentionally not self-recorded; second-
push native/direct/GitHub read-back is the non-recursive final authority.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Phase 6G-G14.2 — Final Sanitized Gate-1 Authority Alignment

This explicitly user-approved docs/governance-only authority-alignment slice
starts from clean pushed `main`
`cf7c91caa56a7d366ad9f38be50c6cfd6aa41821`, tree
`1a450f1e3614dacf2ff42dd6eba459a7cff4b87a`, sole parent
`15c988c6ba9b25e1281893ed3fa4aa5d5c75e047`, title `docs: record Phase
6G-G14.1A.7 push status`. Native fresh-fetch, `FETCH_HEAD`, local `main`,
tracking, direct remote `main`, and GitHub connector authority agreed before the
local-only feature branch and edits; the current and registered primary `main`
worktrees were clean and ahead/behind was `0/0`.

G14.2 formalizes the read-only G14.1C decision from user-provided sanitized
G14.1B execution observations. It neither independently verifies the private
evidence nor grants access to it. The safe protocol chain retains v1 as a zero-
call Invalid terminal only for v1; v2 as zero-call blocked preflight history;
v3 as explicitly approved existing-connected-profile product-proxy evidence
with an isolation limitation; v4 as the lawful exclusion of E01 attempt-1 while
retaining its six calls; and v5 as the lawful new E02-S attempt while retaining
the original Valid Fail. The exact public distinction is zero intra-attempt
retry, one user-authorized operator-error recovery attempt, and one user-
authorized superseding case attempt after a real provider failure.

The complete attempt ledger is `3 + 6 + 21 + 17 = 47` calls: 25 IGDB/Twitch,
eight Wikidata, two Steam Store, eight Steam Reviews, and four OpenAI. The 47
actual calls remained within the explicitly approved Protocol v5 76-call
ceiling. G14-E02-S attempt-1 remains a historical **Valid Fail**; G14-E01
attempt-1 remains `excluded_operator_error` with all six calls counted; and the
final G14-E01 and G14-E02-S case contributions are both **Pass**.

The repository-authoritative G14.1B terminal is **Mixed / Narrow — closed with
retained limitations**. Combined with repository-authoritative G14.1A **Mixed /
Narrow — closed with retained limitation**, the overall terminal is **Overall
v1.0 Gate 1: Mixed / Narrow — accepted with retained bounded limitations**.
Retained limitations include G14.1A's procedural download-snapshot limitation,
existing connected-profile isolation, the excluded E01 execution and authorized
recovery, the real E02-S provider failure and authorized superseding attempt, no
independent private-artifact reinspection, single-operator product-proxy status,
no independent target-user validation, and no provider-wide/all-game/truth/
completeness/freshness/representativeness conclusion. Confidence is moderate-
high for chronology, arithmetic, and terminal distinctions and only moderate
for private semantic allowlisting.

The selected evidence policy is: **Archive all allowlisted private G14 evidence
until v1.0 publication.** The private repository-external archive is not moved,
copied, renamed, deleted, or inspected; no private path, filename, raw review,
reviewer identity, raw provider/model material, or browser/Cookie/account state
enters Git. A separate post-v1.0 evidence-minimization/purge review remains
required.

G14.1C's closure decision is formalized through G14.2, and G14.2 closes after
successful delivery. Gate 2 remains mandatory independent target-user
validation with at least three non-developer participants and at least four
games across participants; it is eligible only for separate approval, not
approved, and not started. G14.2 does not modify or supersede G13: G13 remains
the current pushed-main v1.0 planning authority, and any later authentication,
database, or source-expansion rebaseline remains a separate decision.

The exact material scope is this handoff,
`docs/history/milestone_history.md`, and
`docs/phase_6g_g14_2_final_sanitized_gate_1_authority_alignment.md`. No runtime,
test, provider request, API operation, health capability, schema, report,
source/fact/claim, persistence, frontend, WebExtension, dependency,
configuration, credential-boundary, or live-call behavior changes; inventory
remains exactly 30 FastAPI method/path operations and 30 health capabilities.
This is changed-path preservation, not a new runtime test result.

The complete privacy, protocol, attempt, terminal, gate, and verification
authority is in [Phase 6G-G14.2](docs/phase_6g_g14_2_final_sanitized_gate_1_authority_alignment.md).
Proportional Markdown/static gates apply. Runtime, browser, provider/model,
native-download, database, authentication, and deployment gates are
**OMITTED — NOT PASSED**.

Delivery uses the approved direct fast-forward path with a local-only feature
branch, one material commit, fresh moved-main guard, first `main` push, compact
two-file pushed-status correction, and second `main` push. No pull request,
remote feature branch, merge commit, force push, tag, Release, asset, or
repository-metadata action is part of the slice.

The material delivery is commit
`940a95f30e088c220969e683d286d7cf6dae24cf` (`docs: align final Gate 1
authority`), tree `a24b436f59f5133fbafc639adf161170107432d0`, sole parent
`cf7c91caa56a7d366ad9f38be50c6cfd6aa41821`. Its exact three-file Markdown
diff is 440 insertions and zero deletions: 81 in this handoff, 62 in the
milestone history, and 297 in the new subject authority. Clean local `main`
fast-forwarded directly from the starting authority without a merge commit, and
the first push advanced only `main` to the material commit.

After the first push, native fresh-fetch, `FETCH_HEAD`, local `main`, tracking,
and direct remote `main` reconciled at the material SHA with ahead/behind `0/0`.
GitHub connector branch, Git commit, normalized commit, one-ahead/zero-behind
comparison, exact three-file statistics, and subject-file read-back agreed on
the material SHA, title, tree, and sole parent. The feature branch remained
clean, local-only, and absent from the remote. No command-scoped Git transport
recovery was used. No pull request, tag, Release, asset, or repository-metadata
action occurred.

This compact correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses title `docs: record Phase
6G-G14.2 push status`. Its own final pushed SHA is intentionally not self-
recorded; second-push native/direct/GitHub read-back is the non-recursive final
authority.

Delivery was authorized, but no executable tag or Release contract was part of this slice.

## Phase 6G-G14.1A.7 — Profile Evidence Closure and Authority Alignment

This explicitly user-approved non-runtime evidence-closure and authority-
alignment slice starts from clean pushed `main`
`840e9f807cc70a532b54c2877269e17cf8e21ba7`, tree
`34adb24de5968ced47a86a09e10688320eeb8bef`, sole parent
`3accebe29e3a8011415bc2c2c21d0a28174fd71b`. Local `main`, tracking,
fresh-fetch, `FETCH_HEAD`, and native direct-remote authority agreed before the
local-only feature branch was created.

The repository-write-free post-G14.1A.6.4.15 live acceptance used one fresh
aggregate search, explicit user confirmation of the intended 2023 remake on PC,
one Select, and one Generate. The fresh product path published `combined` with
the exact Source Record order `igdb_game_profile`,
`wikidata_game_profile`; both source families and their cross-source relation
were revalidated. One extraction and one primary selection completed through
the online two-call OpenAI path, the visible claim-to-fact-to-source inspection
completed, and canonical/downloaded Markdown and JSON were byte-identical. The
user confirmed that both download actions completed within five seconds.

The attempt consumed exactly 14/14 calls: eight IGDB/Twitch, four Wikidata, and
two OpenAI, with zero Steam, WebExtension, retry, repair, fallback, unclassified,
or excess call. Search completed within a 9,300 ms upper bound and Generate in
25,586 ms. Markdown was 31,956 bytes with SHA-256
`977925eba541b4453f28befe9305c99a93cbeeac4ca85c45d074c30a34d008e0`;
JSON was 118,563 bytes with SHA-256
`e606c68e208e4dbe67dbfafee18242ecc04c061c05c142b34d9b01dfe4e2e285`.
No raw provider/model material, prompt, credential, token, live identifier,
private path, or machine-specific value enters repository authority.

The accepted terminal chain is now G14-E02-I **Pass**, G14-E02-W
**Mixed / Narrow**, and G14-E03 **Pass**. Under the frozen precedence, G14.1A
therefore closes as **Mixed / Narrow**, not an unqualified Pass. The retained
limitation is E02-W's procedural download-snapshot limitation; it was not rerun
or upgraded. The Profile/Identity Gate-1 portion is accepted with limitation.
G14.1B is now eligible only for separate approval, remains unapproved, and has
not started. Overall v1.0 Gate 1 remains not accepted.

This slice changes no runtime, test, provider, request, public schema, report,
operation, capability, persistence, frontend, WebExtension, dependency,
configuration, or live-call behavior. Inventory remains exactly 30 FastAPI
method/path operations and 30 health capabilities. Runtime, browser, download,
provider/model, and Steam gates are omitted—not passed for this docs-only
alignment.

The complete evidence, privacy, terminal, gate, and delivery contract is in
[Phase 6G-G14.1A.7](docs/phase_6g_g14_1a_7_profile_evidence_closure_and_authority_alignment.md).

The material delivery is commit
`15c988c6ba9b25e1281893ed3fa4aa5d5c75e047` (`docs: close Phase
6G-G14.1A profile evidence`), tree
`9a08c5f90b2f7c875583e8c01734df658541d430`, sole parent
`840e9f807cc70a532b54c2877269e17cf8e21ba7`. Its exact three-Markdown-file
diff is 256 insertions and zero deletions. The registered clean `main` worktree
fast-forwarded without a merge commit and first-pushed only `main`. Native
fresh-fetch, `FETCH_HEAD`, local, tracking, and direct-remote read-back aligned
at the material SHA with ahead/behind `0/0`; the remote branch inventory
contained only `main`. GitHub connector read-back resolved the same commit,
title, one-ahead/zero-behind relationship, exact three-file comparison, and
subject record. The feature branch remains clean and local-only, and no
transport recovery was needed.

Delivery uses the default direct fast-forward path. No remote feature branch,
pull request, merge commit, force push, tag, Release, asset, or repository-
metadata action is part of the slice.

This compact correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.7 push status`. Its own final pushed SHA is intentionally not self-
recorded; second-push native/direct/GitHub reconciliation is the non-recursive
final authority read-back.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.15 — IGDB Exact-Profile Long-Text Line-Break Compatibility Correction

This explicitly user-approved backend runtime correction starts from clean
pushed `main` `d47696060ed60f84ea5de332ba6af1a2220a0cb3`, tree
`703827466ccdc93dc7eee7091b93081c15d5efe7`, sole parent
`375eaf8a842ae4c8653af730d7418c7e6400b897`. Local `main`, tracking,
native direct-remote, and GitHub connector authority agreed before local-only
feature branch
`codex/phase-6g-g14-1a-6-4-15-igdb-long-text-line-breaks` was created.

The repository-write-free post-G14.1A.6.4.13 acceptance selected the explicit
2023 remake after a successful Wikidata + IGDB aggregate search. Report-time
IGDB exact-profile revalidation failed with the safe
`source_response_invalid` result while Wikidata and both bounded model stages
completed, so the truthful report was `wikidata_partial` with only the Wikidata
Source Record. A separately approved read-only diagnosis localized the failure
to the IGDB exact-profile projector: the otherwise bounded summary contained one
LF paragraph break, and deleting only `summary` made the complete response
project successfully. No raw payload, long text, credential, token, provider ID,
private exception, download, or machine path enters the repository.

Only the private IGDB `summary/storyline` long-text path now accepts paragraph
line breaks. CRLF and lone CR canonicalize to LF; internal LF is preserved.
NUL, Tab, every other C0 control, DEL, surrogates, wrong types, empty normalized
text, and the existing receive bounds still fail atomically. NFC, the existing
6,000-scalar / 24,000-byte receive bounds, the existing 2,000-scalar projection
cap, and typed truncation events remain fixed. The global strict
`normalize_bounded_text` authority and every ordinary IGDB text field remain
unchanged.

The directly owning unit and combined API files pass 104/104 tests. Ruff
format/lint pass over 200 files; strict mypy passes over 200 source and test
files; clean and exact seven-variable-hostile full pytest each pass
2,339/2,339; and the exact inventory gate passes 2/2 at 30 operations / 30
capabilities. The hostile full run emitted one non-failing Pydantic warning from
an unrelated concurrent Project Records test; its exact hostile
warning-as-error rerun passed 1/1 without a warning. Neither run triggered the
network nor OpenAI construction guard. Frontend/WebExtension,
browser/real-Chrome, native-download, Steam, model, live-provider, and live
post-correction acceptance gates are omitted—not passed.

Requests, provider queries, call budgets, retry behavior, credential lifecycle,
public schemas, Source Record and report contracts, matching, persistence,
frontend, and the exact 30/30 inventory remain unchanged. No live provider or
model call and no repository `.env` access is part of this implementation.

The complete runtime and safety contract is in
[Phase 6G-G14.1A.6.4.15](docs/phase_6g_g14_1a_6_4_15_igdb_exact_profile_long_text_line_break_compatibility_correction.md).

The material delivery is commit
`3accebe29e3a8011415bc2c2c21d0a28174fd71b` (`fix: accept IGDB profile
paragraph breaks`), tree `f5a333567b37c767c874d0df6296edf618e389b7`, sole
parent `d47696060ed60f84ea5de332ba6af1a2220a0cb3`. Its exact seven-file
diff is 389 insertions and eight deletions. The registered clean `main` worktree
fast-forwarded without a merge commit and first-pushed only `main`. Native fresh-
fetch, `FETCH_HEAD`, local, tracking, and direct-remote read-back aligned at the
material SHA with ahead/behind `0/0`; the remote branch inventory contained only
`main`. GitHub connector read-back resolved the same commit, title, seven-file
comparison, and one-ahead/zero-behind relationship to the starting baseline.
The feature branch remains clean and local-only, and no transport recovery was
needed.

Delivery used the default direct fast-forward path. No remote feature branch,
pull request, merge commit, force push, tag, Release, asset, or repository-
metadata action was part of the slice. Offline correction does not predetermine
the live gate. G14.1A remains **Valid Fail** pending a separately approved post-
delivery live acceptance; Profile/Identity Gate 1 and Overall Gate 1 remain not
accepted, and G14.1B remains blocked, not eligible, and not started.

This compact correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.6.4.15 push status`. Its own final pushed SHA is intentionally not
self-recorded; second-push native/direct reconciliation is the non-recursive
final authority read-back.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.13 — Wikidata P9043 Qualifier Projection and Pair-Relative Parent-Context Correction

This explicitly user-approved backend runtime correction starts from clean
pushed `main` `f7cb5578033dc619c1ade06a963dc196c7aec03f`, tree
`5c58cb316124951cf82b594a2f1a3f72306b7fe6`, sole parent
`62919cabfc0fb34d3305fff2834c0ab99584e520`. Local `main`, tracking,
fresh-fetch, and native direct-remote authority agreed before local branch
`codex/phase-6g-g14-1a-6-4-13-p9043-parent-context` was created.

The post-G14.1A.6.4.12 one-search live acceptance completed both providers and
projected the target Wikidata label, year, and video-game class, but retained
zero projected numeric IGDB IDs and no target pair. A separately approved
repository-write-free relationship diagnosis found two coupled deterministic
causes. Wikidata carries its URL-safe IGDB value as the P5794 main value and its
numeric IGDB ID as a P9043 qualifier, while the runtime treated P5794 itself as
numeric. Independently, any IGDB `parent_game` presence vetoed every identifier
or title candidate rather than only the related parent work. Temporary minimum
non-redaction was limited to public identity/relationship fields; no raw
provider response, credential, token, private value, or machine path enters the
repository.

The strict exact-QID projector now reads numeric IDs only from P9043 qualifiers
attached to ranked P5794 statements. It validates every P9043 snak through a
closed member set, exact property/datatype/string shape, positive one-to-six-
digit decimal rule, receive cap, stable deduplication, and twelve-value projected
cap. Malformed shapes fail at the existing
`igdb_external_identifier_claims` stage. Unqualified P5794 slugs do not become
numeric IDs; other qualifiers and references remain uninterpreted under their
existing privacy-safe limitation behavior.

The matcher now permits one unique exact reverse IGDB-ID edge to override only
the paired IGDB member's `parent_game` presence veto. `version_title`,
`version_parent`, title/year-only parent context, exact-QID-only parent context,
identifier ambiguity, non-game conflict, and every other distinct-work guard
remain unchanged. The existing parent relation note or edge remains available
for the related third provider record.

The expanded source/identity/aggregate/report owner-family suite passes 649/649
tests. Ruff format/lint pass over 208 files; strict mypy passes over 200 source
and test files; clean and exact seven-variable-hostile full pytest each pass
2,315/2,315; and the exact inventory gate passes 2/2 at 30 operations / 30
capabilities. The hostile run triggers neither the network nor OpenAI
construction guard. Frontend/WebExtension, browser/real-Chrome,
native-download, Steam, model, and live-provider gates are omitted—not passed.
Public schemas, requests, call budgets, providers, reports, persistence,
frontend, and the exact 30/30 inventory remain unchanged.

The material delivery is commit
`375eaf8a842ae4c8653af730d7418c7e6400b897` (`fix: project Wikidata
numeric IGDB qualifiers`), tree `8f74728e220111c3edac5407b28a86e44e400a6b`,
sole parent `f7cb5578033dc619c1ade06a963dc196c7aec03f`. Its exact ten-file
diff is 793 insertions and 41 deletions. The registered clean worktree owning
`main` fast-forwarded without a merge commit and first-pushed only `main`.
Native fresh-fetch, `FETCH_HEAD`, local, tracking, and direct-remote read-back
all resolved the material SHA at ahead/behind `0/0`; the remote branch inventory
contained only `main`. GitHub connector read-back resolved the same commit,
title, ten-file comparison, and one-ahead/zero-behind relationship to the
starting baseline. The feature branch remains clean and local-only. No transport
recovery was needed.

The complete runtime and safety contract is in
[Phase 6G-G14.1A.6.4.13](docs/phase_6g_g14_1a_6_4_13_wikidata_p9043_qualifier_projection_and_pair_relative_parent_context_correction.md).
Offline correction does not predetermine the live gate. G14.1A remains **Valid
Fail** pending a separately approved post-delivery one-search acceptance;
Profile/Identity Gate 1 and Overall Gate 1 remain not accepted, and G14.1B
remains blocked, not eligible, and not started.

Delivery used the default direct fast-forward path. No remote feature branch,
pull request, merge commit, force push, tag, Release, asset, or repository-
metadata action was part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.12 — Wikidata `mul` Default-Label Fallback Compatibility Correction

This explicitly user-approved backend runtime correction starts from clean
pushed `main` `052dfebf33ecce682473fee6ce0631cd6f895a9d`, tree
`59c6ddfd5f31d286022595554a95a58f519489f7`, sole parent
`7b1509a0e561a9661e1b927699f12e7394ab70c1`. Local, tracking, fresh-fetch,
and native direct-remote authority agreed at that commit before the local-only
feature branch was created.

The separately approved repository-write-free G14.1A.6.4.11 diagnostic used one
frozen aggregate search, exactly six bounded provider/token-lifecycle calls, and
zero retry. It isolated one otherwise safe match-enrichment entity to `labels`:
the `en` map member carried actual `language=mul`, exact `for-language=en`, and
a bounded safe value, but the old selector rejected it. The repository retains
only that compatibility shape and the diagnostic protocol/manifest hashes, not
the raw response or label value.

The correction adds one explicit label-only mode to the shared strict term
projector. It accepts actual `mul` only when a valid `for-language` exists and
exactly equals the normalized containing map key. The current exact-QID/
match-enrichment label path and linked-item labels-only path use this mode;
requested-language then English precedence stays unchanged. Missing/mismatched
binding and arbitrary-language fallback fail closed. Descriptions and aliases
do not gain `mul` behavior. Bounds, safe-text/HTML validation, unknown-member
rejection, requests, call budgets, provider status, matching rules, public
schemas, reports, persistence, frontend, and WebExtension remain unchanged;
inventory stays exactly 30/30.

The four-file source/identity/aggregate/API suite passes 190/190. Ruff format
and lint pass over 200 files; strict mypy passes over 200 `src tests` source
files; clean and exact seven-variable-hostile full pytest each pass
2,301/2,301. Frontend/WebExtension, browser/real-Chrome, native-download,
Steam, model, and live-provider gates are omitted—not passed.

G14.1A.6.4.12 is **Closed after verified delivery**. The material delivery is
commit `62919cabfc0fb34d3305fff2834c0ab99584e520` (`fix: accept Wikidata
mul label fallback`), tree `87e277afc77767765c3bd5e25144ec7e5e1331e0`,
sole parent `052dfebf33ecce682473fee6ce0631cd6f895a9d`. Its exact
seven-path diff is 420 insertions and nine deletions across this handoff, the
shared Wikidata projector, two owning unit-test files, architecture, milestone
history, and the new G14.1A.6.4.12 subject contract.

The registered clean worktree owning `main` fast-forwarded without a merge
commit and first-pushed only `main`. Native fresh-fetch, `FETCH_HEAD`, local,
tracking, and direct-remote read-back all resolved the material SHA at
ahead/behind `0/0`. The feature branch remains clean and local-only. No transport
recovery was needed.

The complete runtime and evidence contract is in
[Phase 6G-G14.1A.6.4.12](docs/phase_6g_g14_1a_6_4_12_wikidata_mul_default_label_fallback_compatibility_correction.md).
At G14.1A.6.4.12 delivery, the separately approved one-search post-delivery live
acceptance remained pending until the verified material and compact status
commits were pushed and final `main` authority was reconciled. Its frozen
contract was repository-write-free, used exactly six calls with zero retry, and
permitted temporary retention of only the minimum non-redacted fields needed to
decide the gate.

Until that later live attempt reached a terminal result, G14.1A remained **Valid
Fail**; the current result and successor correction are recorded above.

Delivery follows the default direct fast-forward path. No remote feature branch,
pull request, merge commit, force push, tag, Release, asset, or repository-
metadata action is part of the slice.

This compact status correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.6.4.12 push status`. Its own final pushed SHA is intentionally not
self-recorded; second-push native/direct reconciliation is the non-recursive
final authority read-back.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.9 — Privacy-Safe Wikidata Warnings Envelope Compatibility Correction

This explicitly user-approved backend-only runtime compatibility correction
starts from clean pushed `main`
`21de3d1f76782c6a3b524c444d51e6ed5e50b139` (`docs: record Phase
6G-G14.1A.6.4.7 push status`), tree
`54fa51d195a041bf1cc2f0c06ca394aa44fb344e`, sole parent
`0f5b72f388dc8a859ac892f9e8ed459d69d28c22`. Local `main`,
`origin/main`, `FETCH_HEAD`, native direct remote, and GitHub connector
read-back agreed at ahead/behind `0/0`; the feature and registered `main`
worktrees were clean.

The separately approved repository-write-free G14.1A.6.4.8 diagnostic consumed
one frozen aggregate attempt and exactly six provider/token-lifecycle calls
without retry. Its fixed private result was
`match_enrichment_envelope + identity_response_invalid +
unexpected_top_level_member`. Temporary minimum non-redaction retained only
the exact unexpected top-level member name `warnings`; no member value, raw
response, credential, token, identifier, title, description, URL, exception, or
machine-specific path entered the repository. Its protocol SHA-256 is
`2ec6579595a866e8a23c0afc061903999980d502ca7565b9fec364a714d1ce27`;
its execution-manifest SHA-256 is
`32d71500b4ba96b70b180ebade1856ddc7d9e6e6cb80acab1ff1ea577fd2243b`.

Official MediaWiki Action API documentation confirms `warnings` as a
top-level non-fatal response member. The match-enrichment projection therefore
permits only `entities`, `success`, and `warnings`. It ignores the complete
`warnings` value and never publishes, logs, or retains it. `entities`
remains required as an exact mapping, every returned entity member must belong
to the requested-QID set, and every other top-level member still fails closed.
Missing, wrong-type, unrequested-entity, non-mapping-root, request, timeout,
call-budget, retry, repair, and fallback behavior remain unchanged.

The new success regression proves a valid
`entities + success + warnings` response produces lawful enrichment with no
service failure or public warning and no warning-value leakage. Existing
hostile coverage now also proves `warnings` plus another unknown top-level
member retains `unexpected_top_level_member` and the complete private values
remain absent from the safe diagnostic representation.

The four-file owning identity/aggregate/API suite passes 114/114. Ruff format
passes 208 files and lint passes; strict mypy over `src tests` passes 200
source files; clean and exact seven-variable-hostile full pytest each pass
2,293/2,293. Frontend/WebExtension, browser/real-Chrome, native-download,
Steam, live-provider/model, and post-correction live acceptance gates are
omitted—not passed.

FastAPI schemas and responses, provider statuses, public warnings, logs,
matching, ordering, grouping, selection, report eligibility, reports, exports,
history, lineage, persistence, health, frontend, and WebExtension remain
unchanged; inventory remains exactly 30/30. The complete runtime and evidence
contract is in
[Phase 6G-G14.1A.6.4.9](docs/phase_6g_g14_1a_6_4_9_privacy_safe_wikidata_warnings_envelope_compatibility_correction.md).

G14.1A.6.4.9 is **Closed**. G14.1A remains **Valid Fail** pending a
separately approved repository-write-free one-search post-correction acceptance
attempt. Profile/Identity Gate 1 and Overall Gate 1 remain not accepted;
G14.1B remains blocked, not eligible, and not started.

The material delivery is commit
`7b1509a0e561a9661e1b927699f12e7394ab70c1` (`fix: accept Wikidata
warning envelope metadata`), tree
`485b2db4d4a1c087e351f58b0c5d110ddcfda144`, sole parent
`21de3d1f76782c6a3b524c444d51e6ed5e50b139`. Its exact six-path diff is
320 insertions and one deletion across this handoff, the owning identity
service and unit test, architecture, milestone history, and the new G14.1A.6.4.9
subject contract.

The registered clean worktree owning `main` fast-forwarded without a merge
commit and first-pushed only `main`. Native fresh-fetch, `FETCH_HEAD`,
local/tracking/direct-remote, and GitHub connector material read-back all
resolved the material SHA at ahead/behind `0/0`; connector comparison reported
one commit ahead and zero behind with six changed files, the remote branch
inventory contained only `main`, and zero pull requests were open. The feature
branch stayed clean and local-only. No transport recovery was needed.

This compact status correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.6.4.9 push status`. Its own final pushed SHA is intentionally not
self-recorded; the second-push native/direct/GitHub reconciliation is the
non-recursive final authority read-back. No remote feature branch, pull request,
merge commit, force push, tag, Release, asset, or repository-metadata action is
part of this delivery.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.7 — Privacy-Safe Wikidata Match-Enrichment Envelope Reason Classification

This explicitly user-approved backend-only diagnostic-observability hardening
starts from clean pushed `main`
`d12bc0913ab786c9b65dfe639db89ee7f7274ac6` (`docs: record Phase
6G-G14.1A.6.4.6 push status`), tree
`18539baf3a23558fd643fd25ce6444fc28dcabbe`, sole parent
`80374ae74a703af9952bb61a75e417dfa88b0d77`. Local `main`, tracking and
fresh-fetch refs, native direct remote, and GitHub connector read-back agreed at
ahead/behind `0/0`; the tracked tree and index were clean.

A repository-external, privacy-safe one-search diagnostic completed all six
bounded provider/token-lifecycle calls but retained five Wikidata discovery
candidates, zero enrichments, and zero per-entity projection-failure counts. The
new private service classification localized the stop to
`match_enrichment_envelope + identity_response_invalid`, while the destroyed
response shape remained unknowable. The terminal stayed **Diagnostic
Inconclusive**. No raw payload, provider-native identifier, QID, response key,
credential, private artifact, or exception text entered this slice.

The enrichment envelope now owns four closed content-free reasons:
`unexpected_top_level_member`, `entities_missing`, `entities_wrong_type`, and
`unrequested_entity_member`. The private exception and fail-soft service record
validate that a reason exists exactly for `match_enrichment_envelope`; they
reject unknown values and cross-stage use. No actual key, entity identifier,
count, value, payload fragment, path, URL, or exception detail is retained.

Normal `entities + success` envelopes remain valid. An empty `entities` mapping
still enters per-entity projection and produces the existing `entity_missing`
count for absent requested entities. Non-object JSON roots still fail earlier at
`match_enrichment_response`. No permissive compatibility change is included.

The aggregate owner still ignores all private diagnostic fields. Exact API
shape and forbidden-string coverage prove `envelope_reason` and its values do
not cross the public boundary. Requests, warnings, schemas, operations, health,
matching, reports, persistence, frontend, and WebExtension remain unchanged;
inventory remains exactly 30/30.

Focused identity/aggregate/API tests pass 108/108. Ruff format/lint passes 208
files, strict mypy passes 206 source/test/tool files, and clean plus exact seven-
variable-hostile full pytest each pass 2,292/2,292. Exact six-path scope,
public-boundary, 30/30 inventory, Markdown, encoding/newline, privacy, diff, and
repository-integrity checks also pass. Frontend/WebExtension, live provider/
model, browser/real-Chrome, native-download, Steam, and post-hardening live
acceptance are omitted—not passed.

The complete contract is in
[Phase 6G-G14.1A.6.4.7](docs/phase_6g_g14_1a_6_4_7_privacy_safe_wikidata_match_enrichment_envelope_reason_classification.md).
After verified delivery, Phase G14.1A.6.4.7 is **Closed**. G14.1A remains
**Valid Fail**; Profile/Identity Gate 1 and Overall Gate 1 remain not accepted;
G14.1B remains blocked, not eligible, and not started. Any one-search live
diagnostic and any compatibility correction remain separately gated.

The material delivery is commit
`0f5b72f388dc8a859ac892f9e8ed459d69d28c22` (`fix: classify Wikidata
envelope failure reasons`), tree
`2f39641ceea1c8870ede1ab53138cfed776e6e1b`, sole parent
`d12bc0913ab786c9b65dfe639db89ee7f7274ac6`. It changes exactly six paths
with 502 insertions and 25 deletions: this handoff; the owning Wikidata identity
service; its unit and aggregate-API tests; milestone history; and the new
G14.1A.6.4.7 subject contract.

The registered worktree already owning clean `main` fast-forwarded without a
merge commit and first-pushed only `main`. Native fresh-fetch, `FETCH_HEAD`,
local/tracking/direct-remote, and GitHub connector material read-back all
resolved the material SHA at ahead/behind `0/0`; connector comparison reported
one commit ahead and zero behind, the remote branch inventory contained only
`main`, and zero pull requests were open. The feature branch stayed clean and
local-only. No transport recovery was needed.

The compact status correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.6.4.7 push status`. Its own final pushed SHA is intentionally not
self-recorded; the second-push native/direct/GitHub reconciliation is the
non-recursive final authority read-back. No remote feature branch, pull request,
merge commit, force push, tag, Release, asset, or repository-metadata action is
part of this delivery.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.6 — Privacy-Safe Wikidata Search and Match-Enrichment Service Failure-Stage Classification

This explicitly user-approved backend-only diagnostic-observability hardening
starts from clean pushed `main`
`d776eb8e54aa288d350d639e1ca570f7a03a6759` (`docs: record Phase
6G-G14.1A.6.4.4 push status`), tree
`4334ca85c1d739e2d706b7bf8130519ec5de3b60`, sole parent
`40eb3b0f34dc6ff92561a068b2d7bdea5ae90c29`. Local `main`, tracking refs,
the detached starting HEAD, native direct remote, and GitHub read-back agreed;
the tracked tree and index were clean.

Two repository-external sanitized observations motivated the slice. One
completed Wikidata search and match-enrichment transport but produced zero
enrichments and zero per-entity projection-failure counts; a later fresh
attempt stopped at search with the existing safe `identity_rate_limited`
category. These observations remain diagnostic motivation only: no raw payload,
provider-native identifier, response detail, credential, exception text, or
private artifact entered the repository, and no live request was reproduced.

Search now privately classifies deadline, transport, response, projection,
finalization, and unclassified service failures. Fail-soft match enrichment now
privately classifies missing capability, deadline, transport, response,
envelope, and unclassified failures while retaining only the existing fixed
error category when one exists. Both vocabularies are closed, validated, and
content-free. Search exceptions exclude the new field from their representation.

Service stages remain distinct from G14.1A.6.4.4 per-entity projection-stage
counts: the former identify the request-wide boundary where search or enrichment
stopped, while the latter count entity omissions only after a valid enrichment
envelope entered projection. Successful and per-entity-partial enrichment has
no service-failure record; a service failure manufactures no omission count.

The aggregate service does not consume either private diagnostic surface.
Warnings, FastAPI models and responses, reports, logs, health, frontend,
WebExtension, ordering, grouping, selection, and eligibility are unchanged.
No request parameter, property list, language behavior, timeout, response cap,
call budget, retry, repair, fallback, persistence, endpoint, or schema changed;
inventory remains exactly 30 method/path operations and 30 health capabilities.

Focused identity/aggregate/API coverage passed 104/104. Ruff format/lint passed
208 files, strict mypy passed 200 source and test files, and clean plus exact
seven-variable-hostile full pytest each passed 2,288/2,288. Changed-path,
public-boundary, inventory, Markdown, encoding/newline, privacy, diff, and
repository-integrity checks also passed. Frontend and WebExtension gates were
omitted—not passed—because their production and public contracts did not
change. All verification was offline; live provider/model, browser/real-Chrome,
native-download, Steam, and post-hardening live acceptance were omitted—not
passed.

The complete evidence and runtime contract is in
[Phase 6G-G14.1A.6.4.6](docs/phase_6g_g14_1a_6_4_6_privacy_safe_wikidata_search_and_match_enrichment_service_failure_stage_classification.md).
Phase G14.1A.6.4.6 is **Closed** after verified delivery. G14.1A remains
**Valid Fail**; Profile/Identity Gate 1 and Overall Gate 1 remain not accepted;
G14.1B remains blocked, not eligible, and not started. The next eligible live
action is a separately approved repository-write-free, one-search,
privacy-safe diagnostic using only the new fixed classifications and existing
aggregate counts.

The material delivery is commit
`80374ae74a703af9952bb61a75e417dfa88b0d77` (`fix: classify Wikidata
service failure stages`), tree
`95b3dcf11fe208aef6c75fd7c2e73228341b285d`, sole parent
`d776eb8e54aa288d350d639e1ca570f7a03a6759`. It changes exactly six paths
with 828 insertions and 36 deletions: `PROJECT_HANDOFF.md`; the owning Wikidata
identity service; its unit and aggregate-API tests;
`docs/history/milestone_history.md`; and the G14.1A.6.4.6 subject contract.

Clean local `main` fast-forwarded without a merge commit and first-pushed only
`main`. Native fresh-fetch, `FETCH_HEAD`, local/tracking/direct-remote, and
GitHub connector material read-back all resolved the material SHA at
ahead/behind `0/0`; connector comparison reported one commit ahead and zero
behind, the remote branch inventory contained only `main`, and zero pull
requests were open. The feature branch stayed clean and local-only. No transport
recovery was needed.

The compact status correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.6.4.6 push status`. Its own final pushed SHA is intentionally not
self-recorded; the second-push native/direct/GitHub reconciliation is the
non-recursive final authority read-back. No remote feature branch, pull request,
merge commit, force push, tag, Release, asset, or repository-metadata action is
part of this delivery.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.4 — Privacy-Safe Wikidata Match-Enrichment Projection Failure-Stage Classification and Hostile Compatibility Coverage

This explicitly user-approved backend-only diagnostic-observability hardening
starts from clean pushed `main`
`bb5c088429fb4d2303bba4dea448f238ca63491f` (`docs: record Phase
6G-G14.1A.6.4.2 push status`), tree
`d850ee74aa29aac315eca46d19779b99c7fe85fb`, sole parent
`2de814be3308306b7fff885f01e477793bbfdc6c`. Native fresh fetch,
tracking refs, direct remote, and GitHub read-back agreed at `0/0`; the worktree
was clean, the approved feature branch was absent locally/remotely, and no pull
request was open.

G14.1A.6.4.3 evidence is classified only as a user-provided sanitized execution
observation, not private-artifact read-back or independent reproduction. Its one
fresh authorized attempt used one search and six successful provider calls:
Wikidata search plus match enrichment and Twitch token, validation, IGDB games,
and Twitch revoke. Retry, repair, fallback, report, OpenAI, Steam, and
WebExtension counts were zero. Protocol SHA-256 was
`632eb965a09f89d3599d76f08db8ff005bfe17d9695510acbac843d7b0365eca`; the
execution-manifest SHA-256 was
`59b9f32700d9eb6b62f9611532b0dcbe9eefb7b0859d6d913f549598baffae00`.
The intended IGDB target remained the 2023 remake, but all returned Wikidata
candidates remained `discovery_only`; the intended Wikidata record retained
null year/class, no safe group formed, and generic `identity_partial` remained.
Raw provider material was discarded, no provider-native identifier is recorded,
and the terminal is **Valid Fail**.

The shared exact-QID projector now assigns every leaving projection error one
fixed, content-free stage. Matching-mode Wikidata identity adds one frozen
internal `stage + omitted_entity_count` tuple in stable stage order, while
retaining valid enrichments and discovery candidates. Missing entities,
property-specific projection failures, the content bound, unclassified projector
failures, and post-projection failures have distinct fixed stages. Successful,
standalone, search-only, and transport-only results keep the tuple empty.

Pinned official Wikimedia `ResultBuilder` review confirmed that fallback
metadata injection applies to labels/descriptions, while aliases are only
language-filtered along that path. Aliases therefore remain strict
`language + value` rows; `source-language`, `for-language`, `source`, and every
other unknown member fail at stage `aliases`. No allowlist was widened.

The internal counts do not enter warnings, FastAPI models, aggregate records,
frontend contracts, reports, logs, health, ordering, grouping, selection, or
eligibility. Generic `identity_partial`, public API/schema/source/matching
behavior, and the exact 30-operation / 30-capability inventory are unchanged.

Focused owning coverage passed 168 tests. Repository-wide Ruff format/lint
passed 208 files, strict mypy passed 200 files, and clean plus hostile full
pytest each passed 2,279/2,279. Frontend typecheck, 53-file / 871-test Vitest,
and 639-module build passed with the existing chunk advisory. WebExtension
typecheck, 12-file / 69-test Vitest, production build, and acceptance build
passed. All verification was offline; live provider/model, browser/real-Chrome/
native-download, and post-correction live acceptance were omitted—not passed.

The complete evidence and runtime contract is in
[Phase 6G-G14.1A.6.4.4](docs/phase_6g_g14_1a_6_4_4_wikidata_match_enrichment_projection_failure_stage_classification_and_hostile_compatibility_coverage.md).
Phase G14.1A.6.4.4 is **Closed**. G14.1A remains **Valid Fail**; Profile/Identity
Gate 1 and Overall Gate 1 remain not accepted; G14.1B remains blocked, not
eligible, and not started. The only next eligible action is a separately
approved repository-write-free, one-search, privacy-safe failure-stage live
diagnostic.

The material delivery is commit
`40eb3b0f34dc6ff92561a068b2d7bdea5ae90c29` (`fix: classify Wikidata
enrichment projection failures`), tree
`e15e50038f5eb6feeff2de6a3afbb6e63c65146b`, sole parent
`bb5c088429fb4d2303bba4dea448f238ca63491f`. It changes exactly eight
paths with 1,419 insertions and 178 deletions: `PROJECT_HANDOFF.md`;
`backend/src/game_market_intel/identity/wikidata.py`;
`backend/src/game_market_intel/sources/wikidata_game_profile.py`;
`backend/tests/integration/test_backend_game_identity_matches_api.py`;
`backend/tests/unit/test_wikidata_game_profile_source.py`;
`backend/tests/unit/test_wikidata_identity.py`;
`docs/history/milestone_history.md`; and the G14.1A.6.4.4 subject contract.

Clean local `main` fast-forwarded without a merge commit and first-pushed only
`main`. Native fresh-fetch, `FETCH_HEAD`, local/tracking/direct-remote, and
GitHub connector material read-back all resolved the material SHA at
ahead/behind `0/0`; connector comparison reported one commit ahead and zero
behind, the remote branch inventory contained only `main`, and zero pull
requests were open. The feature branch stayed clean and local-only. No transport
recovery was needed.

The compact status correction changes exactly this handoff and
`docs/history/milestone_history.md` and uses commit title `docs: record Phase
6G-G14.1A.6.4.4 push status`. Its own final pushed SHA is intentionally not
self-recorded; the second-push native/direct/GitHub reconciliation is the
non-recursive final authority read-back. No remote feature branch, pull request,
merge commit, force push, tag, Release, asset, or repository-metadata action is
part of this delivery.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4.2 — Wikidata `source-language` Fallback Projection Compatibility Correction

This bounded runtime contract correction was explicitly authorized by the user
with `批准上述 6.4.2`. It starts from clean pushed `main`
`cc7dabdbce62145f6254a94c415daf1100cbd887` (`docs: record Phase
6G-G14.1A.6.4 push status`), tree
`fc504aa36e8033256cc860b6aa920baeeac75a72`, sole parent
`f02f8785ef3a794136f1f9c1bb41352f91a1c6ab`. Native fresh fetch,
tracking refs, direct remote, and GitHub read-back agreed with ahead/behind
`0/0`; the worktree was clean and no transport recovery was required.

The separately approved, repository-write-free G14.1A.6.4.1 live execution made
one aggregate `Resident Evil 4` / PC / `2023 remake` / `zh-Hans` request. Its
exact six successful provider calls were Wikidata search plus match enrichment
and IGDB token, validation, games, and revoke; there were zero retries, repair,
report, OpenAI, Steam, or WebExtension calls. The user selected fresh I1 and W2.
IGDB I1 projected 2023/remake, but every Wikidata record stayed
`discovery_only`; the successful enrichment request emitted `identity_partial`,
W2 retained null year/class, I1/W2 had no safe group, and the terminal remained
**Valid Fail**. Raw provider payloads were discarded by the frozen protocol and
are not retained or reconstructed.

Read-only diagnosis found that the shared strict exact-QID projector accepted
term keys `language`, `value`, and `for-language` but not the valid Wikibase
fallback metadata key `source-language`. Public Wikibase server code can add
that key when fallback values carry a source language. The current `zh-Hans`
symptom was reproduced offline: a valid term projected before adding
`source-language` and failed after adding it. Because the live raw response was
discarded, this remains a high-confidence compatibility diagnosis rather than a
claim about the exact private bytes returned in 6.4.1.

The projector now accepts only optional `source-language`, validates it through
the existing MediaWiki-language-code validator, and discards the metadata.
Invalid values and unknown term members such as `source` still fail closed.
All claim, entity, term-count, text, datatype, P31/P577/P5794, transport, call
budget, fail-soft, safe-edge, public-schema, endpoint, and inventory contracts
remain unchanged. Inventory stays exactly 30 FastAPI method/path operations and
30 health capabilities.

Focused Ruff/mypy and 62 projection/identity tests passed. Repository-wide Ruff
format/lint passed 208 backend files, strict mypy passed 200 files, and full
pytest passed 2,240/2,240. Frontend typecheck, 53-file / 871-test Vitest, and
639-module build passed with the existing chunk advisory. WebExtension
typecheck, 12-file / 69-test Vitest, production build, and acceptance build
passed. Verification was offline; zero live provider calls occurred in 6.4.2.
Two initial isolated collection diagnostics hit the existing direct-import
cycle before tests ran; they are excluded, while established-order focused runs
and the canonical full suite passed.

The complete runtime and safety contract is in
[Phase 6G-G14.1A.6.4.2](docs/phase_6g_g14_1a_6_4_2_wikidata_source_language_fallback_projection_compatibility_correction.md).
The compatibility gap is corrected, but a separately approved post-correction
live acceptance is still required. G14.1A remains **Valid Fail**, its
profile/identity Gate-1 portion and overall Gate 1 remain not accepted, and
G14.1B remains blocked, not eligible, and not started.

First-pushed material commit
`2de814be3308306b7fff885f01e477793bbfdc6c` (`fix: accept Wikidata
source-language fallback`) has tree
`6882e8be54e3cce115bace3660068d04220bb093`, the starting SHA as its
sole parent, and exact 6-file / 375-insertion / 3-deletion scope. Production is
exactly 6 insertions / 3 deletions; tests, contract, handoff, and history are the
remaining change.

Because `main` was already checked out in the repository's primary worktree,
the current Codex worktree did not move that branch. The primary worktree was
verified clean, at the exact starting SHA, and `0/0` against `origin/main`
before it performed the explicit fast-forward. Clean local `main` then
first-pushed only the material commit. Native fresh-fetch, `FETCH_HEAD`, local
and tracking refs, direct remote, and GitHub read-back agreed on SHA,
tree/parent/title, all six paths, and `0/0`; GitHub compare reported exactly one
commit ahead and zero behind. No transport recovery was required.

This compact pushed-status correction changes only this file and milestone
history. Its own final pushed SHA and second-push read-back are intentionally
not self-recorded. The feature branch remains local-only. No pull request,
remote feature branch, merge commit, force push, tag, Release, asset, or
repository-metadata action occurred. Phase 6G-G14.1A.6.4.2 is **Closed**.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.4 — Bounded Wikidata Identity Enrichment and Composite Safe Match-Edge Correction

This bounded runtime correction was explicitly authorized by the user, who
required that final reporting state that authorization and then confirmed
again: `我批准你修复`. It starts from pushed `main`
`62652bcd7fa04781c65f3a0a860c31bf83401859` (`docs: record Phase
6G-G14.1A.6.2 push status`), tree
`7aaf4526bcb6a7860484c34d907225be8cc59e0b`, sole parent
`747905a7ca4ac185b4da3145178a1dac7cdec223`.

The aggregate Wikidata path no longer permanently writes discovery-only
`first_release_year=None` and `entity_class=None`. After the existing one-call
search, matching mode may make exactly one optional `wbgetentities` batch for
at most five discovered QIDs. Structured P577 publishes a precise bounded
release year; exact P31 Q7889 publishes entity class `video game`; P5794
publishes strict IGDB game IDs; and requested/English labels and aliases supply
bounded multilingual title candidates. Standalone Wikidata identity remains a
single search call. Missing capability, timeout, invalid response, or partial
entity projection keeps discovery candidates and emits privacy-safe
`identity_partial` rather than fabricating values.

Matching now recognizes an exact reverse P5794-to-IGDB-ID strong edge and a
unique exact title/alias plus exact release-year possible edge. Identifier and
title graphs remain one-to-one; multiple IDs, one-to-many shapes, distinct
relation context, non-game records, and year mismatch remain unresolved or
blocked. There is no fuzzy matching, transliteration, model judgment, manual
forced merge, or inference that a title is a remake. `video game` is a Wikidata
P31 class only, not an IGDB `main/base game` or `remake` class.

The aggregate response adds Wikidata provenance mode `discovery_only` or
`bounded_match_enrichment`; frontend parsing enforces the same provider-specific
contract and the existing provider-record UI now displays the populated Year
and Entity class values. Inventory remains exactly 30 FastAPI method/path
operations and 30 health capabilities. Report, history/regeneration, Steam,
OpenAI, persistence, WebExtension production, auth, and deployment behavior are
unchanged.

Ruff format/lint passed 200 backend files; strict mypy passed 200 files; full
pytest passed 2,235/2,235. Frontend typecheck, 53-file / 871-test canonical
Vitest, and the 639-module build passed with the existing chunk advisory.
WebExtension typecheck, 12-file / 69-test Vitest, production build, and
acceptance build passed. All verification was offline. Browser, real-Chrome
200%, screenshot, native-download, and live-provider/model gates were
**OMITTED — NOT PASSED**; zero live provider calls occurred.

The complete runtime and safety contract is in
[Phase 6G-G14.1A.6.4](docs/phase_6g_g14_1a_6_4_bounded_wikidata_identity_enrichment_and_composite_safe_match_edge_correction.md).
The implementation gap is corrected, but no live Resident Evil 4 rerun was
authorized or executed. G14.1A therefore remains **Valid Fail**, its
profile/identity Gate-1 portion and overall Gate 1 remain not accepted, and
G14.1B remains blocked, not eligible, and not started.

First-pushed material commit
`f02f8785ef3a794136f1f9c1bb41352f91a1c6ab` (`fix: enrich Wikidata
identity match edges`) has tree
`ea8edbde877542f043b2fd2c31fb123fca47a896`, the starting SHA as its
sole parent, and exact 16-file / 1,417-insertion / 78-deletion scope. The new
subject authority contributes 220 insertions; production, tests, frontend
contract, handoff, and history comprise the remaining exact staged change.

Clean local `main` fast-forwarded without a merge commit and first-pushed only
`main`. Native fresh-fetch, `FETCH_HEAD`, tracking, direct-remote, and GitHub
material read-back agreed on SHA, title, tree/parent, all 16 paths, and 0/0
ahead/behind. GitHub compare reported exactly one commit ahead of the starting
authority and zero behind. No command-scoped transport recovery was required.

This compact pushed-status correction changes only this file and milestone
history. Its own final pushed SHA and second-push read-back are intentionally not
self-recorded. The feature branch remains local-only and is not pushed. No pull
request, remote feature branch, merge commit, force push, tag, Release, asset,
or repository-metadata action occurred. With delivery of this correction,
Phase 6G-G14.1A.6.4 is **Closed**.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.6.2 — G14.1A.6 Valid-Fail Closure, E03 Match-Edge Diagnostic Decision, and Protocol Freeze

This approved docs/governance-only current-authority alignment starts from pushed
`main` `abee8cf611e52dcddf80c5852d9737d6e8dab409` (`docs: correct
Phase 6G-G14.1A.5 authority record`), tree
`feb50a25d7bd9eb5bb0f11bf7845f1d5e2fa0a58`, sole parent
`d2363fa297f3c4c22aad888d2d6ab9986464d039`. Its execution evidence is
classified only as user-provided sanitized observation; this slice does not
independently verify private artifacts.

G14.1A.6 protocol v1 remains immutable at SHA-256
`b5a232acb30a115cd47cec5d9c443c39ce10b2c151069ec6a5e5636b82240201`;
the separately user-approved final v4 protocol has supplied SHA-256
`9bd087e5c2da845d207cd2cead249409ac62cb13aa6a6630d3d7e622e95a76e5`.
Exact v2/v3 protocols and hashes remain private and are not invented here.
Attempts 3 and 4 were separately and explicitly user-authorized, not retries or
repairs.

The sanitized terminal chain is retained as G14-E02-I **Pass**, G14-E02-W
**Mixed / Narrow**, and G14-E03 **Valid Fail**. Under the frozen precedence,
G14.1A is **Valid Fail**, its profile/identity Gate-1 portion and overall Gate 1
are not accepted, and G14.1B remains blocked, not eligible, and not started.
G14.1A.6 is complete as an execution phase with a Valid Fail terminal.
G14.1A.5 remains **Closed**.

The G14.1A.6.1 read-only review selects **Outcome B — A strictly bounded
sanitized diagnostic is required before any runtime correction.** Current code
shows that `release_or_edition` affects only IGDB provider-local ranking/reason
presentation, not the Wikidata request, IGDB APICalypse search text, or
cross-provider grouping. Two root-cause branches remain unproven: an
identity-critical Wikidata identifier after the 12-member public projection, and
an otherwise exact edge blocked by broad provider relation context.

The complete subject authority and exact protocol JSON are in
[Phase 6G-G14.1A.6.2](docs/phase_6g_g14_1a_6_2_g14_1a_6_valid_fail_closure_e03_match_edge_diagnostic_decision_and_protocol_freeze.md).
It freezes Phase 6G-G14.1A.6.3 protocol
`phase_6g_g14_1a_6_3_resident_evil_4_remake_sanitized_cross_provider_match_edge_diagnostic_execution`,
version `1`, SHA-256
`b565cb602250bc73366626391024247cd29a12237eda35790eb48d8afbbd40f2`.
That protocol is not approved or executed; no attempt is consumed. A future
separately approved execution must create its own canonical execution manifest
binding the exact final pushed G14.1A.6.2 SHA/tree/sole parent.

First-pushed material commit
`747905a7ca4ac185b4da3145178a1dac7cdec223`
(`docs: close G14.1A.6 and freeze E03 match-edge diagnostic`) has tree
`4e6ba265fb6ff2cc19e2c69e4320b6dc352a12dc`, the starting authority as
its sole parent, and exact three-file / 765-insertion / 0-deletion scope:

- the new G14.1A.6.2 subject authority — 679 insertions;
- this file — 50 insertions; and
- `docs/history/milestone_history.md` — 36 insertions.

The protocol JSON was independently parsed and canonicalized to 6,663 bytes;
its recomputed SHA-256 exactly matched the frozen value. Heading hierarchy,
balanced fences, Markdown tables, relative links, UTF-8 without BOM, LF/final
LF, trailing whitespace, privacy vocabulary, exact paths, file modes, binary
absence, staged-tree/blob equality, full diff review, and `git diff --check`
passed. Python/runtime tests, frontend/WebExtension tests and builds,
browser/real-Chrome/native-download, and live-provider/model gates were
**OMITTED — NOT PASSED**.

The first push advanced only `main` from `abee8cf611e52dcddf80c5852d9737d6e8dab409`
to the material commit. Native fresh-fetch, `FETCH_HEAD`, tracking,
direct-remote, and GitHub read-back agreed on its SHA/title/tree/sole parent,
three paths, and 0/0 ahead/behind; no command-scoped transport recovery was
required.

This compact pushed-status correction changes only this file and milestone
history. Its own final pushed SHA and second-push read-back are intentionally not
self-recorded; final native/direct/GitHub reconciliation is execution evidence
outside this recursive record. The feature branch remains local-only and is not
pushed. No pull request, merge commit, force push, tag, Release, asset, or
repository-metadata action occurs. The fixed v0.9 tag object, peeled target, and
Release authority remain unchanged.

With delivery of this correction, Phase 6G-G14.1A.6.2 is **Closed**.

## Phase 6G-G14.1A.5 — IGDB External-Games Bounded Receive/Projection Compatibility Correction

This approved backend-only bounded runtime correction started from pushed
`main` `df9e2db5d271c7d5a1b1a42855bf9c6d82ce11d3` (`docs: record Phase
6G-G14.1A.3 push status`), tree
`048736d2d8ecb7f38ee00f2d43bffcb8afd21121`, sole parent
`bcbd877ef5828c07f075c7e4407686ac9526ee7b`. First-pushed material commit
`84e140f47328947a50b7cbf503294d20e96f46bd` (`fix: harden IGDB
external-games compatibility`) has tree
`acceda457d929a04bfb7a07df98ec55b38f4e613`, that starting SHA as its
sole parent, and exact five-file / 546-insertion / 29-deletion scope:

- `backend/src/game_market_intel/identity/igdb.py` — 1 insertion / 1 deletion;
- `backend/tests/unit/test_game_identity.py` — 93 insertions / 23 deletions;
- `backend/tests/integration/test_backend_game_identity_api.py` — 25 insertions / 4 deletions;
- `backend/tests/integration/test_backend_game_identity_matches_api.py` — 208 insertions / 1 deletion; and
- `docs/phase_6g_g14_1a_5_igdb_external_games_bounded_receive_projection_compatibility_correction.md`
  — 219 insertions.

The sole production behavior change raises the private bounded IGDB
`external_games` receive cap from 32 to 64. The public projection cap remains
12, and all rows in the private receive window are still validated before
stable case-insensitive deduplication and public truncation. Regression coverage
now proves 0, 1, 12, 27, 32, 40, and 64 valid-row cases; deterministic first-12
projection; stable deduplication across 40 rows; atomic rejection of malformed
late rows even when duplicated; safe 65-row rejection; and successful Model D
selection with 18 candidates, ordinal 3, and 40 external-game rows. Direct and
aggregate API acceptance proves exact public keys, no partial IGDB data on
failure, preserved usable Wikidata results, deterministic warnings, unchanged
single-source grouping, and exact provider lifecycle behavior. Provider query,
fields, transport, public schemas, report/history/regeneration behavior,
frontend, and WebExtension production remain unchanged. Inventory remains
exactly 30 FastAPI method/path operations and 30 health capabilities.

Ruff format/lint passed over 200 files; strict mypy passed over 200 source
files; the focused identity owner suite passed 293/293; the inventory and
signature gate passed 18/18; and clean plus exact seven-variable-hostile full
pytest each passed 2225/2225. Canonical clean and hostile offline CLI acceptance
each exercised 7 paths, produced 8 outputs, kept the outbound guard active, and
made zero provider calls. Frontend typecheck, focused 5-file / 51-test Vitest,
canonical default-parallel 53-file / 869-test Vitest, and the 639-module
production build passed with the existing chunk advisory. WebExtension
typecheck, 12-file / 69-test Vitest, two byte-reproducible 10-file production
builds, and the acceptance build passed. Browser, real-Chrome 200%, screenshot,
native-download, and live-provider gates were **OMITTED — NOT PASSED**; all
verification was offline with synthetic, fixture, or injected fake data, and
zero live provider calls occurred.

The separately authorized G14.1A.4 diagnostic is `Complete`. Its sanitized
evidence identified protocol
`phase_6g_g14_1a_4_resident_evil_4_igdb_bounded_response_shape_diagnostic`,
protocol version `1`, protocol SHA-256
`5a5192e6e0429b10ea5d4e813cf53c3e0879f4f922373f992ad8d31ce678eb24`, 18
returned candidates, selected ordinal 3, and a 40-row `external_games` member
rejected by the former private 32-row receive cap; revoke was confirmed. No raw provider
response, real provider ID, credential, endpoint, or private evidence path is
retained here. Phase 6G-G14.1A.3 remains `Closed`; this correction is
`Closed`. Accepted E02-I evidence remains reusable, targeted live E02-W remains
pending, targeted live full-combined E03 remains pending, and G14.1A remains
**Valid Fail** until those accepted live reruns exist. G14.1A.6 is eligible next
but not started. G14.1B remains blocked and not eligible.

Clean local `main` fast-forwarded without a merge commit and first-pushed only
`main`. Native fresh-fetch, tracking, direct-remote, and GitHub connector
material read-back aligned with 0/0 ahead/behind; no command-scoped transport
recovery was required. The feature branch remains local-only and unpublished.
The fixed v0.9 annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1` and peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005` were reverified unchanged. Read-only
connector reconciliation also reverified fixed v0.9 Release ID `370723421`,
title `v0.9 — Provider-Neutral Game Research`, published/non-draft,
non-prerelease, latest, and zero assets. No Release action occurred.

No pull request, remote feature branch, merge commit, force push, tag, Release,
asset, or repository-metadata action occurred. This compact pushed-status
correction changes only this file and `docs/history/milestone_history.md`; its
own final pushed SHA is intentionally not self-recorded. Phase 6G-G14.1A.5 is
`Closed`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.3 — Wikidata Game-Likeness Compound-Boundary and Simplified-Chinese Selection Correction

This approved backend-only bounded runtime correction started from pushed
`main` `ccf808f1d701d6b682cf107a30d0418f10859767` (`docs: record native
evidence governance status`), tree
`fb21b76b5e2282d02812574470c415e5c0d8d360`, sole parent
`7be44df8317e05ce2401104a9724038997016d8d`. First-pushed material commit
`bcbd877ef5828c07f075c7e4407686ac9526ee7b` (`fix: correct Wikidata
game-likeness selection`) has tree
`fc1b87e5226049c97491c6a132c55e1f3e4a7380`, that starting SHA as its
sole parent, and exact four-file / 316-insertion / 20-deletion scope. The
prepared unified diff independently passed its exact SHA-256, four-path, and
311-insertion / 20-deletion checks; after the explicitly requested continuation,
the owning API test added five lines to assert the existing partial-provider
warning exactly.

The deterministic Wikidata classifier now excludes exact first-person and
third-person gameplay compounds from the standalone person/human non-game scan,
keeps standalone person/human nonselectable, and enables only the frozen
high-precision Simplified-Chinese game/non-game phrase policy for exact
`zh-Hans`. Positive-only material becomes `likely_game`; negative-only remains
`likely_non_game`; mixed and unmatched material remains `uncertain`. Existing
public enums, reason codes, response keys, ranking/matching, provider requests,
schemas, report/history/regeneration/model contracts, and frontend/WebExtension
production remain unchanged. Inventory remains exactly 30 FastAPI method/path
operations and 30 health capabilities.

Ruff format/lint passed over 208 files; strict mypy passed over 200 source and
test files; focused backend acceptance passed 82/82; clean and seven-variable-
hostile full pytest each passed 2217/2217; and the exact inventory/provider-
isolation gate passed 2/2. Frontend typecheck, focused provider-neutral route
Vitest 47/47, canonical default-parallel Vitest 53 files / 869 tests, and the
639-module production build passed with the existing visible chunk advisory.
WebExtension typecheck, 12 files / 69 tests, production build, and acceptance
build passed. Browser, real-Chrome 200%, screenshot, native-download, and live-
provider gates were **OMITTED — NOT PASSED**; all tests used synthetic or
injected fake data, and zero live provider calls occurred.

The revised G14.1A 45-call budget was explicitly user-authorized. G14.1A remains
**Valid Fail**. Accepted E02-I evidence remains reusable; the E02-W and E03
Wikidata false-negative defect is owned by this correction. The separate
Resident Evil 4 IGDB invalid bounded-response issue remains unresolved and its
diagnostic has not started. G14.1B remains blocked and not eligible.

Clean local `main` fast-forwarded without a merge commit and first-pushed only
`main`. Native fresh-fetch, tracking, direct-remote, and GitHub connector
material read-back aligned with 0/0 ahead/behind; no command-scoped transport
recovery was required. The feature branch remains local-only and unpublished.
No pull request, remote feature branch, merge commit, force push, tag, Release,
asset, or repository-metadata action occurred. This compact pushed-status
correction changes only this file and `docs/history/milestone_history.md`; its
own final pushed SHA is intentionally not self-recorded. Phase 6G-G14.1A.3 is
`Closed`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G14.1A.1 — Native Evidence Surface and Download Verification Governance Hardening

This approved governance-only hardening slice started from pushed `main`
`4c643ef54d099c17c5ea1477a54e4160effd4108` (`docs: record Phase 6G-G13
push status`), tree `659907a3aa3b075483b8380fdb8e877f4758e50a`, sole
parent `38b0f18f2eaf42b4b6c2d329e0280f705225da18`. First-pushed material
commit `7be44df8317e05ce2401104a9724038997016d8d` (`docs: harden native
evidence verification`) has tree
`2d57fbf121decd9dbbe8017d2bf92fcb80924df2`, that starting SHA as its
sole parent, and exactly one changed Markdown file: `AGENTS.md`, 38 insertions
and 1 deletion.

The stable contributor contract now explicitly prefers the
`chrome:control-chrome` dedicated skill when evidence depends on Chrome-owned
tabs or sessions, extensions, download UI, or other Chrome-specific behavior,
without granting Cookie, history, `localStorage`, or unrelated-profile access.
Filesystem download acceptance must resolve the effective Windows Downloads
Known Folder instead of assuming `%USERPROFILE%\Downloads`, correlate only new
files, and verify byte count plus SHA-256 or exact bytes. Chrome UI, history,
events, and clicks are corroborating evidence only when disk completion is the
mandatory gate.

The Git authority contract now states at its execution point that a GitHub
connector result cannot replace a required native-Git remote proof. Native
fetch, direct-ref resolution, push, tag, and post-action reconciliation remain
separate mandatory gates whenever the delivery or acceptance contract requires
them; connector state remains supplemental platform read-back.

Complete and staged diff review, exact path/mode review, Markdown heading and
fence checks, relative-link resolution, targeted semantic checks, strict UTF-8
without BOM, LF/final-LF, trailing-whitespace review, and `git diff --check`
passed. Production runtime, tests, dependencies, configuration, schemas,
providers, sources, reports, evidence contracts, and assets remained
byte-identical. Ruff, mypy, pytest, frontend typecheck/Vitest/build, browser,
live-provider, and deployment gates were **OMITTED — NOT PASSED** because this
was a pure governance-only Markdown slice. The production inventory remains
exactly 30 FastAPI method/path operations and 30 health capabilities.

Clean local `main` fast-forwarded without a merge commit; only `main` was
first-pushed. Native fresh-fetch, fetched tracking ref, direct remote `main`,
and GitHub connector supplemental read-back aligned at the material commit with
0/0 ahead/behind. No command-scoped transport recovery was required.

No pull request, remote feature branch, merge commit, force push, tag, Release,
asset, or repository-metadata action occurred. The local feature branch is
unpublished. This compact pushed-status correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded. Phase 6G-G14.1A.1 is `Closed`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G13 — v1.0 Product Scope, Local-First Operating Model, and Post-v1.0 Hosted PostgreSQL Direction Freeze

This approved docs-only planning and governance slice started from pushed
`main` `1f83118784e8df98484131345c3bc4a1dd294640` (`docs: record Phase
6G-G12.5 push status`), tree
`944554fa98d4871029e360676ccf8d4061bac648`, sole parent
`00814213f94c6e4c4c9a5b49240b173b95d90b73`. First-pushed material commit
`38b0f18f2eaf42b4b6c2d329e0280f705225da18` (`docs: freeze v1 product and
operating model`) has tree
`66358ae0131d32e432c6bcf3162f6fe099757e71`, that starting SHA as its sole
parent, and exactly five Markdown files / 822 insertions / 102 deletions:

- `AGENTS.md` — 90 insertions / 53 deletions;
- `README.md` — 50 insertions / 24 deletions;
- `docs/architecture.md` — 83 insertions / 8 deletions;
- `docs/phase_6g_g13_v1_0_product_scope_local_first_operating_model_and_post_v1_hosted_postgresql_direction_freeze.md`
  — 564 insertions / 0 deletions;
- `docs/project-positioning.md` — 35 insertions / 17 deletions.

G13 changes planning and current authority only. It freezes the exact v1.0
promise as **Bounded Local Research Workflow v1.0** under **Model L —
Local-first single-user v1.0**: one local user, local FastAPI and React, an
optional local unpacked Chrome/Edge WebExtension, and explicit backend
filesystem roots. Stage B source/content expansion is not required before v1.0
and is optional afterward. v1.0 is not yet published.

The v1.0 UI and report prose remain English. The current metadata preference
remains English or Simplified Chinese and bounded Steam review acquisition
remains English plus Simplified Chinese. Minimum browser scope is Windows with
Chrome and Microsoft Edge plus the optional unpacked Chromium Manifest V3
WebExtension; store distribution, Firefox, Safari, signed update, and exact
support-version ranges remain outside this slice.

The v1.0 persistence decision retains three separate local owners:
`AutomaticReportHistoryService` / `AutomaticReportHistoryStorage` at an
explicit backend filesystem root, `ProjectPersistenceService` /
`LocalJsonStorage` at an independent explicit backend filesystem root, and one
explicit browser `localStorage` Manual Intake draft. No database or storage
migration was introduced.

The remaining mandatory v1.0 roadmap is ordered as multi-game existing-source
product evidence; independent target-user validation; local product, storage,
performance, accessibility, security, support, and upgrade hardening;
public/private repository go/no-go; exact-target Release preparation; and a
separately Release-qualified publication. The first two gates are eligible next
and not started.

A hosted backend using PostgreSQL is selected only as a post-v1.0 planning
direction. Cloud/vendor, managed database, driver/ORM, migration framework,
schema, artifact placement, authentication/tenancy, deployment, operations, and
hosted-version decisions remain unfrozen. PostgreSQL and hosted implementation
are not started, not current runtime, and not required for v1.0.

Complete and staged diff review, exact changed-path/mode review, Markdown heading
and fence checks, table integrity, Mermaid static syntax review, relative-link
resolution, UTF-8 without BOM, LF/final-LF, trailing-whitespace review,
current-authority contradiction scans, privacy scans, and `git diff --check`
passed. Backend production/tests, frontend production/tests, WebExtension,
manifests, lockfiles, environment files, schemas, prompts, fixtures, and
screenshots remained byte-identical.

Ruff, mypy, pytest, CLI verification, frontend typecheck/Vitest/build/bundle
analysis, WebExtension tests/build, browser acceptance, real Chrome at 100% or
200%, native Windows Save As, live-provider execution, database execution,
Docker, and deployment were **OMITTED — NOT PASSED**. G12.5 results remain
historical evidence for the unchanged production tree and were not rerun as G13
gates. The production inventory remains exactly 30 FastAPI method/path
operations and 30 health capabilities.

Clean local `main` fast-forwarded without a merge commit; only `main` was
first-pushed. Native fresh-fetch, direct-remote, and GitHub connector material
read-back aligned at the material commit with 0/0 ahead/behind. The fixed v0.9
annotated tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published GitHub Release
`370723421` remain unchanged.

No pull request, remote feature branch, merge commit, force push, tag, Release,
asset, or repository-metadata action occurred. This compact pushed-status
correction changes only this file and `docs/history/milestone_history.md`; its
own final pushed SHA is intentionally not self-recorded. Phase 6G-G13 is
`Closed`. Multi-game product evidence and independent target-user validation
are eligible next and not started; post-v1.0 PostgreSQL implementation is not
started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.5 — End-to-End Same-Scope Regeneration, Lineage, Source-Outcome Variability, and History-Continuity Acceptance

This acceptance-led cross-layer closure started from pushed `main`
`0ac34428c854362e83066156a31d154de0eb31c5` (`docs: record Phase
6G-G12.4B.1 push status`), tree
`c516c34fc77abfabd11db48c2f7a45439e409573`, sole parent
`0fcc712f2f475765ad8844c3535f5e9d3c9b8f7b`. First-pushed material commit
`00814213f94c6e4c4c9a5b49240b173b95d90b73` (`test: close same-scope
regeneration acceptance`) has tree
`baee506afc186d4fd963dfac47962fec9691faea`, that starting SHA as its sole
parent, and exactly three files / 803 insertions / 13 deletions:

- `backend/tests/acceptance_g11a_browser_app.py`
- `backend/tests/integration/test_report_regeneration_end_to_end_acceptance.py`
- `docs/phase_6g_g12_5_end_to_end_same_scope_regeneration_lineage_source_outcome_variability_and_history_continuity_acceptance.md`

Production backend, frontend, and WebExtension paths remained byte-identical.
The material commit only extends the loopback acceptance harness, adds the
canonical G12.5 end-to-end integration suite, and records the acceptance
authority. Clean local `main` fast-forwarded without a merge commit; only
`main` was first-pushed. Native fresh-fetch, direct-remote, and GitHub connector
material read-back aligned at the material commit with 0/0 ahead/behind.

All seven existing report families completed an ordinary saved parent followed
by a same-scope saved child through the actual application composition, strict
API parsers, operation-specific report services, current response, canonical
history capture, history service/storage, and metadata-v2/lineage-v2 read path.
The combined chain completed full IGDB + Wikidata, IGDB-only lawful partial,
and Wikidata-only lawful partial generations with exact lineage continuity.
The direct player-feedback chain completed exact 6/4/2 Source Record outcomes,
fixed four-request ordering, language-pair atomicity, no retry/pagination/quota
borrowing, and no raw review retention. Item-local omission, unavailable-pair,
trust-filtering, and warning-order contracts remained exact.

Current/saved JSON and Markdown parity, download serialization, immutable
parents, generation 0→1→2, immediate-parent snapshots, inherited roots, latest-
five eviction, grandchild readability after ancestor removal, and independent
parent/child deletion passed. React kept the current result visible through
explicit Refresh, did not auto-refresh or auto-open the child, and opened the
saved child only after an explicit action. Metadata-v1 and cleanup-pending
records remained proactively unavailable without rewrite. Intent creation made
zero source/provider/model calls; replay, expiry, cancellation, capacity,
restart invalidation, stale parent, immediate-Send ownership, fresh pairing,
and cross-capability isolation all failed or completed according to G12.4B.

Backend verification passed 11 focused G12.5 cases, 340 focused predecessor/
history/regeneration/report-family cases, Ruff format/lint, strict mypy over 200
files, and clean plus exact seven-variable-hostile full pytest at 2,200/2,200
each. Clean/hostile canonical offline CLI each passed seven paths, eight
outputs, mock/fixture mode, zero provider calls, and the outbound guard. The
production inventory remained exactly 30 FastAPI method/path operations and 30
health capabilities.

Frontend typecheck passed; focused regeneration/history owners passed 16 tests,
automatic-report owners passed 101, Steam/App/Saved-work owners passed 47, and
the canonical default-parallel suite passed 53 files / 869 tests. The production
build retained 639 modules. Programmatic ownership remained 401 unique / 326
eager modules, 12 dynamic edges, 15 chunks, 611,651 eager raw bytes, and 181,195
eager gzip bytes; regeneration remained Recent-reports-only and the visible
`>500 kB` advisory remained unsuppressed. Byte-identical WebExtension production
passed typecheck, 12 files / 69 tests, production/test builds, permission and
protocol identity, and exact ten-output reproduction across consecutive builds.

Synthetic loopback Chrome passed saved-detail/confirmation and browser-handoff
matrices at 320/390/640/768/1024/1280/1440 CSS pixels with zero horizontal
overflow, fitting non-overlapping controls, readable current/saved distinction,
and focus continuity. Representative direct plus both browser-family parent-to-
child flows, explicit Refresh/Open, tabs, inspector/section/top-finding focus,
download activation, latest-five eviction, deletion independence, replay,
cancellation, and capability isolation passed. Application consoles had zero
errors/warnings and application resource origins remained loopback-only. The
synthetic source page's deliberate script sentinels were isolated from the
application ledger and sanitized capsule.

The user completed one synthetic/injected visible-Chrome acceptance at exact
100% and 200% zoom. Independent geometry proved DPR 1.25 then 2.5, unchanged
1,536 outer width, 1,536 then 768 inner CSS width, visual scale 1, and equal
document scroll/client width. The first explicit WebExtension Send created and
saved the ordinary browser-assisted player-feedback parent; the parent appeared
only after explicit Recent reports entry and reopened with correct focus. At
200%, the complete confirmation fit and was accepted once, a fresh capability-
matched pairing was already listening, and the second explicit Send completed
one regenerated current result. The list remained at three until explicit
Refresh, then exposed four while retaining the parent; only explicit Open
selected the generation-1 child. Focus, tabs, inspector/section round trips,
responsive, application-console, loopback-network, URL, history, and storage-
cardinality ledgers passed. This is not live-provider, provider-wide,
independent-user, statistical, or all-game acceptance.

The GUID-scoped external acceptance root contained 34 temporary files and was
outside every Git worktree. Three task listeners were stopped and proved
released. The root was removed from its original location to the recycle bin
and proved absent; it remains recoverable until the recycle bin is emptied. No
credential, `.env`, Cookie, session/account/payment state, raw capsule/page,
raw review, reviewer identity, private descriptor/fingerprint, provider/model
payload, or local root was retained in repository evidence.

One ordinary native HTTPS Git read failed by direct GitHub-443 timeout. The
remote was HTTPS; allowlisted Process/User/Machine generic proxy state,
Git-specific transport variables, relevant SSH overrides, and system/global/
local Git proxy configuration were unset; DNS returned an independent A record;
and the error reported no effective proxy endpoint. A loopback-only,
user-controlled proxy core was rediscovered, validated against the exact remote
and `main` ref, and used only through command-scoped `git -c http.proxy=...` for
the already-authorized `ls-remote`, fetch, push, and reconciliation commands.
Persistent Windows, Git, Clash/Mihomo, DNS, SSH, Environment, and repository
state remained unchanged. Failed attempts were excluded; native/direct/GitHub
read-back was repeated; and no provider or live-source permission was implied.

Live providers, native Windows Save As/filesystem completion, independent
target-user validation, browser-store distribution, Firefox, Safari, Docker,
deployment, authentication, multi-user operation, public transition, and v1.0
release-candidate gates remain omitted — not passed. The fixed v0.9 annotated
tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and GitHub Release `370723421`
remain unchanged. No PR, remote feature branch, merge commit, force push, tag,
Release, asset, or repository-metadata action occurred.

This compact pushed-status correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded. Phase 6G-G12.5 is `Closed`. Stage B source/content expansion
is not started. The v1.0 product-scope and operating-model freeze is eligible
next and not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.4B.1 — Starting-Authority Parent SHA Correction and Closure Record Alignment

This exact docs-only authority correction started from pushed `main`
`b606d6ece334066556bd16cf3b1cfbb690ad71dd` (`docs: record Phase
6G-G12.4B push status`), tree
`f65bd586758694e47106955bc2bcd4a34d62999e`, sole parent
`1ce5a3cc610688dcf003ca4ada0df0cd86cd8c1e`. First-pushed material commit
`0fcc712f2f475765ad8844c3535f5e9d3c9b8f7b` (`docs: correct G12.4B
starting parent authority`) has tree
`efb9a4a3590c00e9f36a9f03b24b053fe950ad18`, that starting SHA as its sole
parent, and exactly two existing Markdown files / 2 insertions / 2 deletions:
`PROJECT_HANDOFF.md` and
`docs/phase_6g_g12_4b_single_use_same_scope_regeneration_intent_and_browser_re_handoff.md`.
Clean local `main` fast-forwarded without a merge commit; only `main` was
pushed, and native fresh-fetch, direct-remote, and GitHub connector first-push
read-back aligned at the material commit with 0/0 ahead/behind.

The material correction replaced the previously recorded invalid
starting-parent value with exact native-Git- and GitHub-proven sole parent
`9254f1e8f5f7b4af3f718bfe037bc30ab3585ce6`.
The G12.4B subject authority and this current handoff are now aligned, and the
invalid value has zero occurrences in tracked current content.

No G12.4B runtime, test, API, schema, source, storage, WebExtension, or browser
behavior changed. Prior G12.4B verification remains a historical delivery
record and was not rerun. Runtime, Python, frontend, WebExtension, browser,
real-Chrome 200%, native Save As, and live-provider gates were omitted — not
passed — because this was an exact docs-only authority correction.

G12.4B remains `Closed`; G12.5 remains eligible next, not started. The fixed
v0.9 annotated tag and GitHub Release remain unchanged. No PR, tag, Release,
asset, or repository-metadata action occurred.

## Phase 6G-G12.4B — Single-Use Same-Scope Regeneration Intent and Browser Re-Handoff

This bounded runtime slice started from pushed `main`
`c22e67b09cc821b490d60150281df7999dd55245`, tree
`164598980699fda70ad993ad3eb88cc46167e7ee`, sole parent
`9254f1e8f5f7b4af3f718bfe037bc30ab3585ce6`. First-pushed material commit
`1ce5a3cc610688dcf003ca4ada0df0cd86cd8c1e` (`feat: add same-scope report
regeneration`) has tree `9214ca51c4cfa8f3bc77f758013634788677fe07`,
that starting SHA as its sole parent, and exactly 34 files / 5,034 insertions /
128 deletions. Clean local `main` fast-forwarded without a merge commit; only
`main` was pushed. Native fresh-fetch, direct-remote, and GitHub connector
first-push read-back aligned at the material commit with 0/0 ahead/behind.

Eligible metadata-v2 Recent-report details now expose one explicit
**Regenerate same scope** action. Confirmation creates one ten-minute,
process-memory-only, single-use intent bound to the immutable parent and its
backend-owned descriptor. Five direct families reuse their existing strict
operations; the two Steam browser-assisted families create fresh,
capability-isolated WebExtension pairings and dedicated submits. A durable
success is a new immutable `rerun_same_scope` child with exact root/parent
lineage and generation increment; the parent, saved scope, latest-five policy,
history root ownership, public report schemas, source families, and production
WebExtension protocol/permissions remain unchanged. Four new operations and
capabilities bring the exact inventory to 30/30.

React keeps intent and pairing secrets outside state and DOM, requires an
explicit cost/source warning confirmation, sends zero intent request on dialog
cancel, owns one direct or browser handoff at a time, and reveals/focuses the
new current result without silently refreshing or opening the history child.
An explicit Refresh preserves the current response while updating latest five.
Legacy metadata-v1 and cleanup-pending records fail safely without creating an
intent. Expiry, cancellation, stale binding, capability crossing, and intent or
pairing replay remain closed failures. `AGENTS.md` now also requires exact
extensionless loopback HTML fixtures to use an explicit no-redirect `text/html`
response handler and real-Chrome render/URL verification, preventing generic
static servers from turning acceptance pages into cached downloads.

Final backend verification passed Ruff format over 207 files, Ruff lint, strict
mypy over 199 files, focused browser-context/regeneration API tests at 28/28,
and clean plus exact seven-variable-hostile full pytest at 2,189/2,189 each.
Clean/hostile canonical offline CLI verification passed seven paths, eight
outputs, mock fixture mode, zero provider calls, and the outbound guard; both
public contract hashes remained exact. Frontend typecheck, the six-test focused
owner, final default-parallel 53-file/869-test Vitest, and the 639-module
production build passed. The eager entry changed by only 110 raw / 50 gzip bytes
(0.0180% / 0.0274%), remained below the 1% cap, and had exactly one regeneration
owner. Byte-identical WebExtension production passed typecheck, 12-file/69-test
Vitest, 13-/15-module builds, and exact production-output reproduction.

Two non-passing full frontend attempts were excluded from passed gates. The first
866/867 run exposed a real immediate-Send listener race, fixed by installing the
capture listener in `useLayoutEffect`. The second 866/867 run exposed one
aggregate owner test exceeding the unchanged five-second limit; the test was
decomposed by user story with every assertion retained. One focused refactor
attempt also restored the existing MUI exit-transition wait. No timeout, retry,
worker, pool, configuration, skip, assertion reduction, or weak-machine budget
change was made; the fresh canonical suite then passed 869/869.

Synthetic loopback browser acceptance passed 320, 390, 640, 768, 1024, 1280,
and 1440 CSS pixels with zero horizontal overflow, fitting dialogs/actions,
unique IDs, keyboard/focus continuity, exact request ownership, clean console,
direct regeneration, fresh profile and bilingual-feedback re-handoffs, replay/
expiry/cancellation/isolation, lineage, retention, and current-result survival.
The user established real Chrome page zoom at exactly 200%; independent in-page
evidence showed DPR 2.5, outer width 1,536, inner width 768, visual scale 1, and
equal document scroll/client width. Both explicit extension Sends completed,
the confirmation dialog fit, headings/results remained visible, keyboard Enter
retained a visible native focus outline, the exact fixture URL rendered rather
than downloaded, and console/network ledgers were clean and exact. No live
provider, native Save As, or provider-wide acceptance gate was run.

No credential, `.env`, Cookie, session, account, raw browser capsule, raw review,
reviewer identity, or private provider/model payload was read or retained. The
exact repository-external acceptance root was deleted and proved absent; its
three loopback listeners and task processes were stopped. Dependencies, locks,
Environment files, screenshots, fixed v0.9 tag/Release authority, and repository
metadata remain unchanged. The feature branch remains local-only; no PR, remote
feature branch, merge commit, force push, tag, Release, or asset action occurred.
This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

Phase 6G-G12.4B: `Closed`.

Phase 6G-G12.5: eligible next, not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G10B.1.6C.1 — Browser-Assisted Completed-Result Reveal and Starting-Tree Authority Correction

This bounded frontend-led focus-and-scroll continuity hardening slice started
from pushed `main` `774cd6f6679cae35d5fa803e82a28a7f224e9305`
(`docs: record Phase 6G-G10B.1.6C push status`), tree
`504d6f3f47309d2833414d85632c749b551ac61c`, sole parent
`9b1361e3e275ccb231a7407e0d7c24dcbca8cf61`. First-pushed material commit
`9254f1e8f5f7b4af3f718bfe037bc30ab3585ce6` (`fix: reveal completed
browser report result`) has tree `6f59f5f0fab5df2bff3615bb553cd7fc9746b8f8`,
that starting SHA as its sole parent, and exactly eight files / 200 insertions /
34 deletions. Clean local `main` fast-forwarded without a merge commit; only
`main` was pushed. Native fresh-fetch, direct-remote, and GitHub connector
first-push read-back aligned at the material commit with 0/0 ahead/behind.

The shared automatic-report workspace now owns one guarded completed-result
reveal for both direct and browser-assisted player-feedback success. After the
result is rendered, it resolves the presenter-owned stable result surface and
heading, scrolls the surface once with `behavior: "auto"` / `block: "start"`,
then focuses the heading once with `preventScroll: true`. Mounted and current-run
guards reject stale completion. The primary route supplies the
`primary-game-research-report` prefix; the standalone workspace retains
`automatic-report-workspace`; the former parent-level duplicate focus was
removed. The result surface also reuses the existing `resultStack` token scope,
so its unchanged focus rule has a visible resolved outline. No CSS file changed.

Focused direct/browser owners passed 58/58, the broader owner set passed 92/92,
TypeScript typecheck passed, and the final canonical default-parallel frontend
suite passed 52 files / 862 tests. The 636-module production build retained only
the existing visible chunk advisory. Programmatic bundle inspection measured
398 unique modules, 326 eager modules, 12 dynamic edges, a 611,541-byte eager
entry, 930,912 total raw JavaScript bytes, and zero secondary-owner leakage.
Ruff format/lint, strict mypy, focused backend gates, clean and exact seven-
variable-hostile full pytest at 2,161/2,161 each, and clean/hostile canonical CLI
verification passed. WebExtension typecheck, 12-file/69-test Vitest, and the
13-/15-module production/acceptance builds passed unchanged.

Synthetic loopback Chrome acceptance passed the exact responsive matrix and the
nominal `921 × 608` Device Mode gate at visible 100%; Windows 125% device-pixel
quantization reports 922 CSS pixels for that nominal width. The user then
established real Chrome 200%, proved by DPR 2.5, 768 CSS pixels, a 1,536-pixel
screen width, and visual scale 1. The natural view and a 390-CSS-pixel subgate
passed completed-result reveal, a fully visible eyebrow and focused heading, a
solid focus outline, a three-line narrow title, contained download controls,
zero horizontal overflow, ordered item/trust warnings, all four result tabs,
evidence-inspector focus return, and local-only network behavior. URL, history,
local storage, session storage, and IndexedDB remained unchanged. One premature
synthetic narrow-view injection was excluded because it preceded the required
handoff-heading focus checkpoint; a fresh ordered run passed. Native Save As and
live-provider gates were omitted — not passed.

The acceptance path used only injected fake identity, product-page, review, and
report services. It accessed no live provider, credential, `.env`, Cookie,
session, account, or private artifact. Backend production, frontend CSS,
packages/locks, Environment files, WebExtension production/config/manifest, and
checked-in screenshots remained byte-identical. The exact task-owned external
root and pointer were deleted and proved absent before delivery.

The material commit intentionally left this handoff and milestone history
unchanged. This compact correction fixes the G10B.1.6C starting-tree record below
to the native-Git-proven tree and otherwise changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded. Phase 6G-G10B.1.6C.1 is `Closed`. The feature branch remains local-
only; no PR, remote feature branch, merge commit, force push, tag, Release, asset,
or repository-metadata action occurred.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G10B.1.6C — Steam Review Item-Local Language/Polarity Rejection and Simplified-Chinese Pair Preservation Hardening

This bounded Steam review source-contract hardening slice started from pushed
`main` `c3512c2a85c7870baa1eca784597b4bf5a401c3c` (`docs: record Phase
6G-G10B.1.6B.1 push status`), tree
`99aacd86cb596ab2f85a2abeadaf4addf49c872d`, sole parent
`760b6774bebffaf783817ca6314ca88d9a3ba1a9`. First-pushed material commit
`9b1361e3e275ccb231a7407e0d7c24dcbca8cf61` (`fix: quarantine mismatched
Steam review items`) has tree `030c25e3ee680bbd18dba33893687c46886cc38c`,
that starting SHA as its sole parent, and exactly 12 files / 1,202 insertions /
104 deletions. Clean local `main` fast-forwarded without a merge commit; only
`main` was pushed. Native fresh-fetch, direct-remote, and GitHub connector
first-push read-back aligned at the material commit with 0/0 ahead/behind and an
exact one-commit / 12-file comparison. The remote exposes only `main`; there is no
open PR or remote feature branch.

The exact material paths are:

- `AGENTS.md`
- `README.md`
- `backend/src/game_market_intel/api/igdb_steam_player_feedback_report.py`
- `backend/src/game_market_intel/sources/steam_user_reviews.py`
- `backend/tests/integration/test_backend_steam_player_feedback_report_api.py`
- `backend/tests/unit/test_steam_user_review_response_contract_substages.py`
- `backend/tests/unit/test_steam_user_reviews.py`
- `docs/architecture.md`
- `docs/demo_walkthrough.md`
- `docs/phase_6g_g10b_1_6c_steam_review_item_local_language_polarity_rejection_and_simplified_chinese_pair_preservation_hardening.md`
- `frontend/src/AutomaticResearchReportWorkspace.test.tsx`
- `frontend/src/SteamBrowserHandoffWorkspace.test.tsx`

The shared source now performs a complete structural preflight before one exact
type-correct requested-language/recommendation-polarity gate. Missing/wrong-type,
UTF-8, timestamp, auxiliary-flag, receive-bound, and timestamp-conversion defects
retain their fatal G10B.1.6B.1 reason/substage and pair-atomic warning. Only a
structurally valid value mismatch is omitted locally, exactly once. Matching
survivors retain provider order, stable normalization/deduplication, and contiguous
locators. One bounded process-memory count participates in an exact received-item
accounting identity and is hidden from canonical counts and representations.

A structurally complete stratum may lawfully project zero items. When both
polarities complete, the language pair remains collected and both Source Records
remain present; a later fatal stratum still discards its pair atomically and
suppresses any item warning for those discarded strata. Successful direct and
browser responses publish category `steam_review_item_contract_omission` through
the generic warning surface, in English-positive, English-negative, Simplified-
Chinese-positive, Simplified-Chinese-negative, English-pair, Simplified-Chinese-
pair, trust, then history order. Singular uses `1 returned item` / `its`; plural
uses `{count} returned items` / `their`. The warning is current-response-only.

Rejected items, returned mismatch values, mismatch kind, private count, and warning
never enter canonical Source Records, coverage fields, model input, facts, claims,
sections, Markdown/JSON, history metadata/list/read, metadata-v2/lineage-v2 bundles,
regeneration descriptors, scope hashes, Project Records, telemetry, logs, or
exception/projection representations. Identical request descriptors with different
mismatch counts retain equal descriptors and scope hashes. Lawful surviving
Simplified-Chinese and cross-language facts remain eligible through the unchanged
sample, citation, support-mode, quotation-overlap, population-wording, and fact-
local trust rules; collection alone does not guarantee a fact, and insufficient
support remains truthful insufficient evidence.

Final material-tree verification passed 241/241 focused Steam unit/direct/browser
API tests; Ruff format/lint over 202 files; strict mypy over 194 source files; clean
and exact seven-variable-hostile full pytest at 2,161/2,161 each; and clean/hostile
canonical offline CLI verification at seven paths/eight outputs, zero provider
calls, with the outbound guard active. Frontend typecheck, 58 focused generic-
warning owner tests, and the final default-parallel 52-file/862-test Vitest passed.
The 636-module production build retained the one existing visible chunk advisory;
programmatic inspection retained 398 unique modules, 326 eager modules, 12 dynamic
edges, the 611,398-byte eager entry, and zero secondary-owner leakage. Frontend
production remained byte-identical. WebExtension production/config/manifest
remained byte-identical and passed typecheck, 12-file/69-test Vitest, and the 13-/
15-module production/acceptance builds.

One pre-command CLI attempt was excluded because its child name failed the
verifier's GUID rule before any CLI path ran. The first full frontend run was
excluded at 860/862 after two unchanged `App` lazy-owner timing failures; its owner
then passed 17/17 once and a fresh unchanged canonical suite passed 862/862. No
retry mechanism, worker/pool override, timeout/configuration change, skip, reduced
assertion, or weakened contract was introduced. Browser/real-Chrome-200%/native-
Save-As and all live-provider gates were **OMITTED — NOT PASSED** because no
browser production or live-provider behavior changed.

Automatic Environment authority remained healthy: schema-2 marker and tracked
root/manifest/lock hashes matched, PowerShell 7.6.5 was active, worktree-local
Python 3.13 editable metadata/import/site-packages authority passed, and both Node
workspaces passed dependency health. Dependencies, locks, Environment, API/report/
history schemas, exactly 26 operations and 26 capabilities, prompts/models, call
budgets, screenshots, and protected production surfaces remained unchanged.

The exact repository-external GUID task root was revalidated as task-scoped,
absolute, reparse-free, under the system temp parent, and outside all 17 Git
worktrees, then permanently deleted and proved absent. No task service/listener,
Recycle Bin artifact, live provider request, raw provider response, credential,
`.env` content, or private incident artifact was retained.

Fixed v0.9 remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and title/body authority unchanged.
The GitHub connector exposes no supported Release read interface in this task, so
the recorded Release is not presented as independently passed. No PR, remote
feature branch, merge commit, force push, tag, Release, asset, or repository-
metadata action occurred. This compact status correction changes only this file
and `docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than self-recorded.

Phase 6G-G10B.1.6C: `Closed`.

One new user-controlled manual rerun is eligible to determine whether the current
Simplified-Chinese response now retains enough lawful evidence; it is not part of
this delivery and is not provider-wide acceptance.

Phase 6G-G12.4B: eligible next, not started.

Phase 6G-G12.5: not started.

Stage B source/content expansion: not started.

Public transition: not started.

v1.0 implementation: not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G10B.1.6B.1 — Steam Review Response-Contract Safe Substage Classification and Compatibility Evidence Hardening

This bounded backend diagnostic-hardening slice started from pushed `main`
`ba8496134973cab6a9cebbc0c25dbaee3fe08591`, tree
`117cd0bc7e59ceb1e52e2a62444f591525eb839a`, sole parent
`5d9c68e96225d1d994ad2e441d9e80016a78cceb`. First-pushed material commit
`760b6774bebffaf783817ca6314ca88d9a3ba1a9` (`fix: classify Steam review
response substages`) has tree `44b948fd5f727fb0b26bd2a2efe165371b8e78a3`,
that starting SHA as its sole parent, and exactly 12 files / 1,405 insertions /
124 deletions. Clean local `main` fast-forwarded without a merge commit; only
`main` was pushed. Native fresh-fetch, direct-remote, and GitHub connector
first-push read-back aligned at the material commit with 0/0 ahead/behind.

The exact material paths are:

- `AGENTS.md`
- `README.md`
- `backend/src/game_market_intel/api/igdb_steam_player_feedback_report.py`
- `backend/src/game_market_intel/sources/steam_user_reviews.py`
- `backend/tests/integration/test_backend_steam_player_feedback_report_api.py`
- `backend/tests/unit/test_steam_user_review_contracts.py`
- `backend/tests/unit/test_steam_user_review_response_contract_substages.py`
- `backend/tests/unit/test_steam_user_reviews.py`
- `docs/architecture.md`
- `docs/demo_walkthrough.md`
- `docs/phase_6g_g10b_1_6b_1_steam_review_response_contract_safe_substage_classification_and_compatibility_evidence_hardening.md`
- `frontend/src/SteamBrowserHandoffWorkspace.test.tsx`

Verdict B is closed: safe response-contract diagnostic refinement was required
before compatibility hardening. The existing response validators and rejection
boundaries are unchanged; no previously rejected provider shape is accepted.
Exactly 32 closed private reasons map exhaustively to exactly one of seven closed
process-memory substages: `response_headers`, `response_body_bounds`,
`json_envelope`, `review_item_shape`, `review_language_or_polarity`,
`review_timestamp`, and `review_text_bounds`. There is no unknown, other, generic,
or fallback reason. Deterministic header, body, envelope, and review-item
validation order makes the first failing check own the reason; narrow duplicate-
key and non-finite-number sentinels preserve strict JSON classification, while an
unexpected implementation `TypeError`, `ValueError`, or other exception remains a
whole-report internal failure.

One frozen canonical diagnostic derives the substage from its private reason.
`SteamUserReviewExpectedFailure` and `SteamUserReviewPairFailure` both require
that diagnostic exactly when category is `response_contract` and forbid it for
every other category. Pair collection copies the diagnostic without alteration;
its representation omits the diagnostic, the exception string remains byte-
identical and generic, and translated expected provider exceptions retain no
cause or context. Pair atomicity, fixed request order, lawful zero-projection
collection, and the separate `projection_contract` boundary are unchanged.

The seven public labels are `response-header requirements`, `response-body
limits`, `JSON-envelope requirements`, `review-item shape requirements`, `review
language-or-polarity requirements`, `review-timestamp requirements`, and `review-
text limits`. The exact response-contract warning is:

```text
The {display_language} Steam review pair was unavailable because its {polarity} stratum did not satisfy the bounded {public_label}. The pair was omitted atomically.
```

Direct and browser-assisted responses use the same projection and exact label.
All private reasons within one substage produce identical public bytes; private
reason and substage tokens are never exposed. The four non-response warning
messages remain byte-identical, and source-before-trust-before-history warning
order is unchanged.

Reasons, substages, diagnostics, failure objects, and failed-polarity fields do
not enter public coverage, report Markdown/JSON, history metadata/list/read/
reopen data, regeneration inputs or descriptors, lineage hashes, or Project
Records. Descriptor bytes and hashes remain identical. No request, operation,
schema, source, model call, retry, repair, fallback, persistence, history
capability, frontend production, WebExtension, screenshot, dependency, lockfile,
Environment, tag, or Release behavior changed.

Verification passed the new 80-test reason/substage matrix; 274 Steam subsystem
tests; 103 focused implementation tests; 67 lazy-owner tests; 152 G12/history
preservation tests; four 26/26 inventory tests; and 14 targeted static, prompt,
and history tests. Ruff format reported 202 files already formatted, Ruff lint
passed, strict mypy passed over 194 source/test files, and clean plus exact seven-
variable-hostile full pytest passed at 2,127/2,127 each. Clean and hostile
canonical offline CLI verification each passed at seven paths and eight outputs,
with mock/fixture input, outbound guard active, and zero provider calls.

Frontend production stayed byte-identical. Typecheck, the 10-test owning browser
fixture, 56 focused tests, 67 lazy-owner tests, default-parallel 52-file/860-test
Vitest, and the 636-module production build passed. The eager entry remained
611,398 raw bytes with 15 JavaScript files, 12 production dynamic-import edges,
and one visible unsuppressed size advisory. One later temporary test-only fixture
experiment produced two unrelated focus-contention failures; that experiment was
fully reverted, its isolated tests passed 2/2, and the final frontend tree is
byte-identical to the earlier 860/860 passing candidate. WebExtension stayed
byte-identical and passed typecheck, 12-file/69-test Vitest, the 13-module
production build, and the 15-module acceptance build. Protected production,
screenshot/asset, dependency/lock, project/environment, UTF-8-no-BOM, LF/final-
LF, whitespace, privacy, schema, model/prompt identifier, and operation/capability
surfaces passed their preservation checks.

The exact repository-external task root was revalidated as task-scoped, absolute,
reparse-free, and outside all 16 Git worktrees, then permanently deleted and
proved absent. No task process, service, listener, live provider request, raw
provider response, credential, or private incident artifact was retained.
Product browser acceptance, real Chrome at 100% and 200%, responsive visual
matrix, native Windows Save As, screenshot refresh, and live Steam, IGDB,
Wikidata, and OpenAI gates were **OMITTED — NOT PASSED**.

Fixed v0.9 remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`; no Release action occurred. The
GitHub connector exposes no supported Release read interface in this task, so the
recorded Release is not presented as independently passed. No PR, remote feature
branch, merge commit, force push, tag, Release, asset, or repository-metadata
action occurred. This two-file compact correction intentionally does not self-
record its final SHA.

Phase 6G-G10B.1.6B.1: `Closed`.

Steam response compatibility relaxation: not approved.

One new user-controlled manual rerun may now provide a safe coarse substage, but
is not part of delivery and is not live-provider acceptance.

Phase 6G-G12.4B: eligible next, not started.

Phase 6G-G12.5: not started.

Stage B source/content expansion: not started.

Public transition: not started.

v1.0 implementation: not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G10B.1.6A — Steam Review Pair Safe Failure Classification and Current-Response Warning Alignment

This bounded backend hardening slice started from pushed `main`
`1b41514fd6470fb2ac51e5d16c989d388ed76aa0`, tree
`a3a047c7a7842a40c7bc66abb10a67ec4a1ea79a`, sole parent
`769d59f1b159b63d29efd432b59400e2f321e0b2`. First-pushed material commit
`c469c987f4f0caa605ddd2b78e29d2f13eaad6ac` (`fix: classify Steam review
pair failures`) has tree `050056241b18f003244999fadcd026e4a808814d`, that
starting SHA as its sole parent, and exactly 15 files / 1,248 insertions / 121
deletions. Clean local `main` fast-forwarded without a merge commit; only `main`
was pushed. Native fresh-fetch, direct-remote, and GitHub connector first-push
read-back aligned at the material commit with 0/0 ahead/behind.

The exact material paths are:

- `AGENTS.md`
- `README.md`
- `backend/src/game_market_intel/api/app.py`
- `backend/src/game_market_intel/api/igdb_steam_player_feedback_report.py`
- `backend/src/game_market_intel/services/selected_igdb_steam_player_feedback_research_report.py`
- `backend/src/game_market_intel/sources/steam_user_reviews.py`
- `backend/tests/integration/test_backend_steam_player_feedback_report_api.py`
- `backend/tests/unit/test_report_history_api_projection.py`
- `backend/tests/unit/test_steam_user_review_contracts.py`
- `backend/tests/unit/test_steam_user_reviews.py`
- `docs/architecture.md`
- `docs/demo_walkthrough.md`
- `docs/phase_6g_g10b_1_6a_steam_review_pair_safe_failure_classification_and_current_response_warning_alignment.md`
- `frontend/src/AutomaticResearchReportWorkspace.test.tsx`
- `frontend/src/SteamBrowserHandoffWorkspace.test.tsx`

The source now owns five exact private expected-failure categories:
`request_timeout`, `request_transport`, `upstream_status`, `response_contract`,
and `projection_contract`. One bounded typed exception retains only its category
and one generic safe message. Narrow request, response-validation, and projection
boundaries translate only expected failures. The broad collection-level
`UnicodeError`/`ValueError`/`TypeError` downgrade is gone. After the existing
whole-stage cancellation mapping, an unclassified source exception becomes the
existing private `unknown_internal` pipeline failure before extraction or
selection; direct and browser operations retain their route-specific safe
`unexpected_internal` response.

The frozen process-memory pair failure contains exactly language code, failed
polarity, and category. A collected pair has exactly positive then negative
matching strata and no failure. An unavailable pair has empty strata and one
matching failure. Positive failure skips the matching negative request; negative
failure discards the already validated positive projection; the other pair
continues in fixed English then Simplified-Chinese order. Valid empty responses
and valid all-short, all-overlong, all-unsafe, or all-not-meaningful responses remain
collected with two strata, no failure, and may lawfully have zero projected items.
Responses containing only repeated copies of one otherwise lawful normalized review
also remain collected; the first unique lawful item may be projected while later
duplicates are omitted.

One unavailable pair adds one generic `ApiWarning` category
`steam_review_pair_unavailable`. Its five exact templates are:

```text
The {display_language} Steam review pair was unavailable because its {polarity} stratum request timed out. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum request did not complete safely. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum upstream response was unsuccessful. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum response did not satisfy the bounded response contract. The pair was omitted atomically.
The {display_language} Steam review pair was unavailable because its {polarity} stratum response did not satisfy the bounded projection contract. The pair was omitted atomically.
```

Success warnings are exactly English pair, Simplified-Chinese pair,
`review_fact_trust_filtering`, then one `report_history_cleanup` or
`report_history_capture` warning last. Direct and browser-assisted routes share
the classifier, post-product-page service, warning prefix, report semantics,
history eligibility, and model-call budget. The complete prefix participates in
worst-case envelope sizing before the existing single history capture.

The pair failure remains process-memory-only. It is absent from public coverage,
success data, report Markdown/JSON, Source Records, claims/facts/limitations,
history metadata/list/read/reopen data, regeneration descriptors, and scope
hashes. History still stores only existing pair statuses/counts in operation
metadata. Metadata v2, lineage v2, metadata-v1 read compatibility, four-file
bundles, global latest five, and descriptor-only scope hashing are unchanged.
Warnings expose no numeric status, URL, query, header, body, review or reviewer,
source ID, locator, field detail, raw exception, stack, local path, or credential.

Verification passed 416 focused backend tests; Ruff format over 201 files; Ruff
lint; strict mypy over 193 source/test files; clean and exact seven-variable-
hostile full pytest at 2,040/2,040 each; and clean/hostile canonical CLI at seven
paths and eight outputs each. Exact 26-operation and 26-capability assertions
passed. Frontend typecheck, 56 focused tests, default-parallel 52-file/860-test
Vitest, and the 636-module production build passed. The unchanged production
graph retained 398 unique modules, 326 initial static-closure modules, 12 dynamic
edges, 611,398 raw eager-entry bytes, and one visible unsuppressed primary/vendor
advisory. WebExtension stayed byte-identical and passed typecheck, default-
parallel 12-file/69-test Vitest, production and acceptance builds, and production-
tree reproduction. No worker, pool, retry, timeout, or test-configuration contract
changed. One outer-runner Vitest cutoff and one invalid CLI output-root name were
excluded; the unchanged canonical commands subsequently passed.

The one-task manual Environment repair explicitly approved by the user executed
the checked-in Setup authority without changing it, restored the worktree-local
Python and Node trees, published the schema-2 completion marker, and passed exact
editable-root/import/site-packages, `pip check`, and both `npm ls --depth=0`
probes. Manifests, locks, and Environment configuration stayed byte-identical.
All static, UTF-8-no-BOM, LF/final-LF, whitespace, mode, protected-tree, request,
schema, history, privacy, and staged-scope checks passed. The exact repository-
external GUID task root was revalidated under the system temporary directory,
permanently deleted, and proved absent; no task artifact was moved to the Recycle
Bin. Browser functional acceptance, real Chrome 100%/200%, responsive visual
matrix, native Windows Save As, screenshot refresh, and all live-provider gates
were **OMITTED — NOT PASSED**.

No source request/query/header/order, sampling, retry/repair/fallback, extraction/
selector budget, public schema, report identifier, history version/layout,
regeneration descriptor/hash, Project Record, frontend production, WebExtension,
screenshot, dependency, lockfile, Environment, operation, capability, tag, or
Release behavior changed. Fixed v0.9 remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`; no Release action occurred. The
GitHub connector did not expose Release read-back in this task, so no unsupported
Release query is presented as an independent pass. No PR, remote feature branch,
merge commit, force push, tag, Release, asset, or repository-metadata action
occurred. This two-file compact correction intentionally does not self-record its
final SHA.

Phase 6G-G10B.1.6A: `Closed`.

Phase 6G-G12.4B: eligible next, not started.

Phase 6G-G12.5: not started.

Stage B source/content expansion: not started.

Public transition: not started.

v1.0 implementation: not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Maintenance.2 — PowerShell 7 Codex Environment Lifecycle Enforcement and Python Probe Repair

This one-off Environment repair started from pushed `main`
`0109410f0ee0898c6cb35dbc0fd8039b43869c24`. First-pushed material commit
`76d3eb54b19ad5aab761919b30330a2282678bb0` (`fix: require PowerShell 7 for
Codex environment lifecycle`) has tree
`cdaf38d0e68e16c3e9ff14d10a7a921a13c0b6dd`, that starting SHA as its sole
parent, and exact `.codex/environments/environment.toml`-only / 39-insertion /
1-deletion scope. Clean local `main` fast-forwarded without a merge commit; the
first push advanced only `main`, and native fresh-fetch, direct-remote, and
GitHub connector read-back aligned on the material commit with 0/0 ahead/behind.

The failing multiline Python authority program had been passed through
`python -c`, which loses its embedded double quotes under legacy Windows native-
argument handling and produced the observed `RuntimeError(Expected` syntax
error. It is now passed through Python standard input while retaining the exact
root argument and authority checks. Because the installed Codex Environment
schema exposes only scripts plus platform overrides and no shell-selection
field, the Windows Setup and Cleanup entries now enforce PowerShell 7 at their
own boundary. A host below 7 resolves an application named `pwsh.exe`, requires
its reported major version to be at least 7, and restarts the same Codex-generated
temporary script with `-NoProfile -NonInteractive`; its exact exit code is
returned. A host already at 7 or newer continues without a child process, and a
missing or old `pwsh.exe` fails explicitly.

Verification reproduced the original parser failure under Windows PowerShell
5.1, while the ordinary command runner in the repair task directly reported
PowerShell 7.6.5. The original automatic-Setup host version was not recorded, so
no stronger host-version claim is made. Exact current TOML Setup and Cleanup
bodies were exercised from a 5.1-launched temporary script and visibly restarted
under 7. Cleanup removed every allowlisted owned artifact; a separate absence
probe covered all fourteen current and legacy targets. Zero-state Setup then
rebuilt and validated the Python 3.13 editable environment, frontend and
WebExtension lockfile installations, package authority, `pip check`, both Node
workspace health checks, repository invariants, and the root-bound completion
marker. A direct PowerShell 7.6.5 Setup rerun also passed. TOML parsing,
UTF-8-no-BOM, LF/final-LF, exact changed-path, whitespace, and staged-diff checks
passed. The temporary verification scripts were deleted and proved absent.

Actual fresh Codex task-start automatic dispatch was **OMITTED — NOT PASSED** so
the interrupted original request was not resumed. Application runtime, API,
schema, provider/source/report behavior, dependencies, manifests, lockfiles,
frontend/WebExtension production trees, persistence/history, credentials, and
machine, Git, proxy, or shell configuration remain unchanged. No provider or
live-source request occurred. No PR, remote feature branch, merge commit, force
push, tag, GitHub Release, or Release metadata action occurred. This two-file
compact correction intentionally does not self-record its final SHA.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.4A — Backend-Owned Same-Scope Regeneration Descriptor and History Metadata v2 Foundation

This backend-owned private history-contract foundation started from pushed
`main` `c20614309f006fc701495f3eaa8cd18467a9dcb7`, tree
`79dad45a1f4cbea3e03295626d83fd47d1c84b11`, sole parent
`c572f3169f3bc2c65daddbfb0e7921ae2af7c958`. First-pushed material commit
`c1439ee6c7fb78e8f92cf6e8a374e7b5c2c764a7` (`feat: add regeneration
descriptor foundation`) has tree
`79a7250d8d38d4ca0834c9c1174a8bf31ba1b6c7`, that starting SHA as its sole
parent, and exactly 25 files / 1,830 insertions / 151 deletions. Clean local
`main` fast-forwarded without a merge commit; only `main` was pushed. Native
fresh-fetch, direct-remote, GitHub connector, and authenticated GitHub page
read-back aligned on the material commit with 0/0 ahead/behind after the first
push.

Seven frozen, strict, extra-forbid descriptor models now privately capture only
the already validated stable request intent for the seven eligible selected-game
report operations. Exact operation/report-family identity, selected IDs/titles
and revisions, canonical language where applicable, fixed Wikidata-then-IGDB
combined member references, and stable Steam binding are retained. Full and
lawful partial combined outcomes share the same input-scope descriptor. Browser
capsule, pairing/token/nonce, URL, HTML, handoff lifecycle, raw provider/review
material, credentials, prompts, paths, and account/session/payment state are
excluded. Side-effect-free builders run before provider/source acquisition, but
capture occurs only after successful public validation and the existing
worst-case response-size gate.

New saves write explicit metadata v2 and lineage v2. Their scope digest is
SHA-256 over exactly the compact sorted UTF-8 JSON object containing
`scope_version: 2` and the descriptor. The index, manifest, transaction,
four-file bundle, global latest-five retention, ordering, list/read/download/
delete, reconciliation, cleanup-pending, and public API contracts remain
unchanged. Existing metadata-v1/lineage-v1 bundles are independently revalidated
with their original hash formula, remain byte-exact and readable, and are never
upgraded or rewritten. Mixed v1/v2 records retain the same global ordering and
eviction.

The private lineage path now permits a future `rerun_same_scope` save only for a
fully valid active v2 parent with a distinct report ID and exact operation,
family, descriptor, and descriptor-derived scope match. A lawful child inherits
the root and increments generation. A v1 parent returns the dedicated safe
regeneration-unavailable error; changed v2 scope and cross-version ID reuse are
rejected, while an exact same-version v2 replay remains a no-op. The smallest
private `read_regeneration_descriptor` service/storage method performs a full
validated read, returns v2 intent, and safely rejects v1. No FastAPI operation,
capability, public field, frontend client/action, provider/model call, or
regeneration/refinement behavior was added. Runtime remains exactly 26 operations
and 26 health capabilities.

Backend verification passed Ruff format/lint over 201 files, strict mypy over
193 source/test files, 155 focused descriptor/history/API/service tests, clean
full pytest at 1,981/1,981, exact seven-variable-hostile full pytest at
1,981/1,981, exact 26/26 inventory assertions, and clean/hostile canonical CLI
verification at 7 paths / 8 outputs with fixture/mock authority, outbound guard,
and zero provider calls. Invalid command-input attempts were excluded before
being counted as gates.

The frontend production tree stayed byte-identical. During mandatory full-load
verification, unchanged lazy-view tests exposed only insufficient local wait
budgets; the user explicitly authorized stabilization until success. Five test
files received bounded per-query or per-test timeout increases only. Assertions,
workers, pool, retries, global configuration, and production behavior remained
unchanged. Owning tests passed 98/98; the final default-parallel suite passed
858/858 across 52 files, typecheck passed, and the 636-module production build
retained exactly one visible unsuppressed over-500-kB advisory. Programmatic
bundle verification retained 398 unique modules, 326 initial modules, 12 dynamic
edges, zero secondary-owner leakage, 611,398 initial raw bytes, 930,769 total JS
raw bytes, and 269,365 total JS gzip bytes. WebExtension stayed byte-identical
and passed typecheck, 69/69 tests across 12 files, both builds, and exact
production-tree reproduction. Screenshots stayed byte-identical. Browser,
real-Chrome responsive/200%, native Windows Save As, and live-provider gates were
**OMITTED — NOT PASSED**.

All material files passed UTF-8-no-BOM, LF, final-newline, whitespace, mode,
privacy, and staged-diff checks. No package, lock, Environment, screenshot,
frontend production, WebExtension production, credential, private path, or raw
material changed. The exact external GUID-scoped verification root was
revalidated under the dynamic temporary directory, outside every Git worktree,
permanently deleted, and verified absent. The prior task's Recycle Bin item was
not safely identifiable and remained untouched.

One pre-merge native HTTPS fetch was reset. The HTTPS remote, allowlisted
Process/User/Machine generic proxy state, Git-specific transport and SSH override
state, Git system/global/local proxy configuration and origins, exact error, and
DNS were inspected without credentials: all proxy/override/configuration signals
were unset or absent, DNS resolved, and Git reported no effective proxy endpoint.
One clearly recognizable loopback proxy-core candidate was rediscovered; its
exact current-main validation failed with a 404 CONNECT tunnel and was excluded.
No repository, Windows, Git, Clash, DNS, or Environment persistence occurred, and
the candidate was never used for a provider or live source. After the user
resumed, ordinary native HTTPS recovered; fresh fetch/direct reads, first push,
and native/direct/GitHub read-back all succeeded without proxy override. The
failed attempts are not authority evidence and imply no provider permission.

No PR, remote feature branch, merge commit, force push, repository metadata,
tag, Release, or asset action occurred. Fixed v0.9 remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, tag
`v0.9-provider-neutral-game-research`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest, non-draft,
non-prerelease Release ID `370723421` titled
`v0.9 — Provider-Neutral Game Research` with no custom uploaded assets. This
two-file compact correction intentionally does not self-record its final SHA.

Phase 6G-G12.4A: `Closed`.

Phase 6G-G12.4B: eligible next, not started.

Phase 6G-G12.5: not started.

Stage B: not started.

Public transition: not started.

v1.0 implementation: not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G11D.2B.1 — Primary Search Density, Unified-Match Card Spacing, and Provider-Status Alignment Hardening

This frontend-only bounded presentation-hardening delivery started from pushed
`main` `80b550d165a5e49b508e724c0f484a861b65d88b`, tree
`582d74c2a98de78bc42416aa31738aaf9bb22cad`, sole parent
`6a34c65ff92179e0e90a777ebeaeb33097fcdefa`. First-pushed material commit
`c572f3169f3bc2c65daddbfb0e7921ae2af7c958` (`fix: tighten primary search
presentation`) has tree `c90f8e3163a2b3ce9c54f3adeb88e683e1798997`, that
starting SHA as its sole parent, and exactly 4 files / 183 insertions / 6
deletions. Clean local `main` fast-forwarded without a merge commit; the first
push advanced only `main`, and native, direct-remote, and authenticated GitHub
read-back aligned on the material commit with 0/0 ahead/behind.

The Search form now top-aligns its primary controls, gives the language field a
bounded readable width, and removes only the direct disclosure/action top-margin
duplication, eliminating the prior stretched empty band. Unified-match cards now
own an explicit 16 px outer rhythm, a stable title/badge/action group, and a
bounded wide Select action while retaining narrow full-width wrapping. Provider
status owns a fixed wide label column plus chip/message grid; labels use a 24 px
centered first-line box and retain the existing narrow stack. The user separately
approved the same slice to correct the awkward shared header action cluster at
real Chrome 200% and the large blank region produced by open Backend details at
100%; the existing shared header CSS now uses a coherent constrained action
column and a full-width, state-aware open-details column. Production changes are
limited to
`frontend/src/GameMatchTechnicalPreviewWorkspace.module.css` and
`frontend/src/styles/app-shell.module.css`; no TSX change was needed.

Visible wording, DOM and focus order, native form/details semantics, `dl`/`dt`/
`dd`, status announcements, provider/match order, capability truth, eligibility,
request ownership, selection, report dispatch, URL, and browser storage remain
unchanged. The request ledger retained health-only mount; one explicit Search
sent one exact aggregate POST; edits, disclosures, selection, and Clear sent no
request. Pending/cancel and all-provider-failure presentations remained bounded.

The final synthetic loopback matrix passed selectable, non-selectable, and
one-provider-partial states at exact widths 320/390/640/768/1024/1280/1440 with
zero horizontal overflow, duplicate IDs, critical clipping, or card-gap drift.
Header closed/open containment passed at all seven widths. Real Chrome 100%
(DPR 1.25, 1536 CSS px) passed the Search, status, card, and header states; the
header measured 161.2 px closed and 504 px open. User-established real Chrome
200% (DPR 2.5, 768 CSS px, screen/CSS ratio 2) passed field stacking, 334 px
closed and 668.8 px open headers, full-width details, no overflow, keyboard
details operation and visible focus ring. Selection focused `Selected game
identity`; Clear returned focus to `Search games`. Both zoom states retained a
clean console, stable URL, and empty local/session/IndexedDB state.

Frontend verification passed typecheck, 39 focused tests across 2 files,
858/858 default-parallel tests across 52 files, and a 636-module production
build. One obsolete intermediate-tree full run was intentionally interrupted
after the user added the header issue and is excluded. Bundle inspection retained
398 unique modules, 326 initial static-closure modules, 12 dynamic-import edges,
611,398 B raw eager entry, and zero secondary-entry leakage. Total JS stayed
930,769 B raw (269,338 B to 269,365 B gzip); total CSS moved from 65,926 B /
13,751 B gzip to 67,868 B / 13,992 B gzip. Exactly one existing visible
unsuppressed primary/vendor greater-than-500-kB advisory remains.

Backend production stayed byte-identical and passed Ruff format/lint, strict
mypy over 190 files, 131 focused tests, clean and exact seven-variable-hostile
full pytest at 1,961/1,961 each, and clean/hostile canonical CLI verification at
7 paths / 8 outputs with zero provider calls. WebExtension production,
configuration, manifest, and lock remained byte-identical and passed typecheck,
69/69 tests across 12 files, production build, acceptance build, and reproduced
production-tree comparison.

The current primary-route screenshot was refreshed from the final synthetic-only
100% Chrome state at 1765 x 1500, 261,950 bytes, SHA-256
`1fbdfff47bfa921e0253f8da748bb050c0dfa863339c4ee320a0a73d3b0b339b`.
It contains only IHDR/IDAT/IEND chunks and no local path, credential, private
browser/account state, real provider response, raw review, or model output. The
profile/Steam and Structured Review current screenshots remained byte-identical.
Native Windows Save As and live providers were **OMITTED — NOT PASSED**.

Automatic Environment authority remained healthy; no installation or persistent
configuration change occurred. The exact prior task-owned external cache root was
already absent. Task-owned ports 5177/8017 were released, the in-app test tab and
synthetic backend were stopped, and the exact new GUID-scoped artifact root was
removed from its original location to the Windows Recycle Bin after validation.

Runtime remains exactly 26 FastAPI operations and 26 health capabilities. No
backend/API/schema/provider/model/history/dependency/lock/Vite/WebExtension
production change, PR, remote feature branch, merge commit, force push, metadata,
tag, or Release action occurred. Fixed v0.9 remains annotated tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest Release ID
`370723421` with no uploaded assets. This two-file compact correction
intentionally does not self-record its final SHA.

Phase 6G-G11D.2B.1: `Closed`.

Phase 6G-G12.4A: eligible next, not started.

Phase 6G-G12.4B: not started.

Phase 6G-G12.5: not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G10B.1.5 — Fact-Local Player-Feedback Trust Filtering and Browser-Assisted Failure-Semantics Alignment

This bounded runtime-hardening delivery started from pushed `main`
`2292f8d282132eafa7a220e0ba14b4bcc9d15c45`, tree
`38477ac89a4c7eac31bf42e3f4ef0be921f43e55`, sole parent
`587783d20923e5233045771308e4b1fec53903ee`. First-pushed material commit
`6a34c65ff92179e0e90a777ebeaeb33097fcdefa` (`fix: filter invalid player
feedback facts`) has tree `94c836382062b919831425833bc34e8e77f89ef2`,
that starting SHA as its sole parent, and exactly 19 files / 1,953 insertions /
265 deletions. Clean local `main` fast-forwarded without a merge commit; the
first push advanced only `main`, and native, direct-remote, and authenticated
GitHub read-back aligned on the material commit with 0/0 ahead/behind.

Player-feedback extraction now separates complete-response structural authority
from fact-local trust validation. Malformed response shape, missing or extra
slots, owner/type/classification/support mismatch, invalid source/locator/base
fact structure, unknown source ownership, and unexpected internal errors still
fail the entire operation before selector, report, history, or Project Record.
Only the dedicated review-trust validation error is filterable. Surviving facts
retain declared review slot, within-slot ordinal, support mode, deterministic
ordering, exact source/locator ownership, and lawful selector membership; there
is no retry, repair, fallback model call, redistribution, or promotion into a
different slot.

Partial filtering publishes the surviving lawful facts and adds the exact safe
filtering warning plus a report sampling limitation. If every review fact is
filtered, the bounded Steam Store and coverage facts may still publish while
Strengths, Weaknesses, and Player themes remain insufficient and the report
states the stronger all-filtered limitation. Direct and browser-assisted routes
share the same filtering core, warning order, selector behavior, stored history,
and reopened/downloaded report bytes. Typed filtering counts and rejected fact
content remain process-local; no rejected fact text, raw review, source locator,
model prose, or private diagnostic is projected into the public response or
history.

Browser-assisted failure presentation now distinguishes a genuine handoff/input
failure from downstream report-generation failure. A completed browser transfer
followed by `provider_execution` or another downstream report failure uses
`Browser access completed; report generation failed`, preserves the prior result,
binding, and explicit retry path, and does not falsely say `Handoff failed`.
Recognized Steam page/identity/capsule contract failures retain `Handoff failed`;
unknown or mixed failures use the neutral `Browser-assisted report failed`.
Successful main-route completion and all failure states retain deterministic
heading focus and announcement ownership.

Verification passed the 308-test focused backend contract set before the final
acceptance-harness-only failure injection, the 120-test provider/API focus after
that injection, Ruff format over 198 Python files, Ruff lint, strict mypy over
190 source/test files, and clean plus exact seven-variable-hostile full offline
pytest at 1,961/1,961 each. Clean and hostile canonical CLI verification each
passed 7 paths / 8 outputs with fixture/mock only, outbound guard, and zero live
provider calls. Inventory remained 26/26, and the player-feedback/synthesis v6
prompt hashes stayed byte-identical.

Frontend verification passed typecheck, 81 focused tests across 5 files,
858/858 default-parallel tests across 52 files, and a 636-module production
build. The eager entry is 611,398 B raw; exactly one visible unsuppressed Vite
size advisory remains. The production WebExtension stayed byte-identical and
passed typecheck, 69/69 tests across 12 files, and 13-module production plus
15-module acceptance builds.

Synthetic and user-driven real Chrome acceptance used only loopback services,
synthetic source pages, and injected fake providers. At real Chrome 200%, direct
and real unpacked-extension browser-assisted flows passed partial filtering,
all-review-facts-filtered base-only publication, latest-five capture/reopen,
exact stored limitations, survivor-only selection, stable URL/state, focus, and
clean page console. Browser access followed by a provider failure showed the
new downstream wording, while an injected typed source-structure failure showed
the genuine `Handoff failed` state. Responsive widths 320/390/640 passed without
horizontal overflow. Native Windows Save As and live providers were **OMITTED —
NOT PASSED**.

The user separately identified three visual-density issues at Chrome 100%:
unified-match card spacing, the Search games form balance, and Provider status
row alignment. They were reproduced as one independent low-risk frontend
hardening candidate and intentionally were not included in G10B.1.5; they need
separate explicit approval and milestone assignment.

The runtime remains exactly 26 FastAPI operations and 26 health capabilities.
Schemas `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`, and
`selected_igdb_wikidata_research_report_v1`; provider/source request contracts;
generic report paths; dependencies and locks; Environment configuration; and
storage ownership remain unchanged. No PR, remote feature branch, merge commit,
force push, repository-metadata, tag, or Release action occurred. Fixed v0.9
remains tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest Release ID
`370723421` with no uploaded assets. This two-file compact correction
intentionally does not self-record its final SHA.

Phase 6G-G10B.1.5: `Closed`.

Phase 6G-G12.4A: eligible next, not started.

Phase 6G-G12.4B: not started.

Phase 6G-G12.5: not started.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G10B.1.4 and Maintenance.10C — coordinated contract corrections

This coordinated delivery started from pushed `main`
`dcf1a485a005a69c5bc6d21a9ec77096262d7702`, tree
`0c7456b93b7a77915784458e9951eb538decbda8`, sole parent
`4ed53b1feac35aba491d46b1bb95df6b127cc616`. Material commit
`60540e8181026522a9ee8ffe27d7a8b9f6d79362` (`fix: align player feedback
quotation overlap contract`) has tree
`027fa5230e42a1882756787d32345336111f49fd`, that starting SHA as its sole
parent, and 10 files / 742 insertions / 56 deletions. Material commit
`587783d20923e5233045771308e4b1fec53903ee` (`fix: clarify identity network
failures and local startup`) has tree
`6d3d51f0781a41654a3d2486e99b41f597eee000`, the G10B.1.4 commit as its sole
parent, and 14 files / 722 insertions / 73 deletions. Clean local `main`
fast-forwarded without a merge commit; the first push advanced only `main`, and
native, direct-remote, and GitHub read-back aligned on the two-commit material
chain with 0/0 ahead/behind.

G10B.1.4 introduces one frozen Python-owned quotation-overlap policy shared by
validation and strict provider metadata. Only cited reviews are checked across
`subject`, `statement`, non-null `limitation`, and non-null `conflict_group`;
the current review contract still requires `conflict_group = null`. English
rejects shared runs of 20 or more contiguous Unicode scalar values and
Simplified Chinese rejects 12 or more; 19 and 11 are below those respective
boundaries but do not bypass any other wording/support rule. The existing title
exception, CRLF normalization, case/NFKC behavior, sampling, pair atomicity, and
fact/support/distribution contracts remain fixed. Only the player-feedback
extractor advances to prompt v6; v1-v5 remain byte-identical. If no supported
compliant paraphrase exists, the owning slot is empty. An invalid extraction
still produces the same safe `provider_execution` 502 after exactly one
extraction and before any selector, report, history, or Project Record; there is
no retry, repair, fallback, partial publication, or third model call.

Maintenance.10C classifies token-stage no-trusted-response transport failures as
`identity_upstream`, timeouts as `identity_timeout`, and invalid bounded token
responses as `identity_response_invalid`; only trusted HTTP authentication
rejection remains `identity_authentication`. Token issuance/cleanup uncertainty
keeps the existing service-instance latch, zero-call follow-up, no-retry rule,
and backend-restart caveat. The aggregate projects only allowlisted typed service
messages, uses canonical `Wikidata`/`IGDB` labels, and emits
`identity_no_matches` only when zero matches coexist with at least one truthful
completed or empty provider. The app still calls `load_settings(env_file=None)`:
local `backend/.env` use is the explicit Uvicorn `--env-file .env` path. Provider
methods, forms, queries, timeouts, response caps, redirect/cookie policy,
`trust_env=False`, and retry count zero are unchanged.

The material paths are, for G10B.1.4, `AGENTS.md`,
`backend/src/game_market_intel/research_reports/providers/openai_provider.py`,
the new player-feedback v6 prompt,
`backend/src/game_market_intel/research_reports/steam_user_review_trust.py`,
`backend/tests/acceptance_g11a_browser_app.py`, the player-feedback API/provider/
trust tests, `docs/architecture.md`, and the G10B.1.4 subject document. For
Maintenance.10C they are `AGENTS.md`, `README.md`, `backend/README.md`, the two
identity service/aggregate sources, the acceptance harness, identity unit/API/
static tests, `docs/architecture.md`, `docs/demo_walkthrough.md`, the Maintenance
subject document, and the authorized refreshed provider-neutral route screenshot.

Verification passed 168 focused G10B.1.4 tests and 297 focused Maintenance.10C
tests; Ruff format over 189 Python files, Ruff lint, strict mypy over all 189
source/test files, and clean plus exact seven-variable-hostile full offline pytest
at 1,920/1,920 each. Clean and hostile canonical CLI verification each passed 7
paths / 8 outputs with outbound guard, fixture/mock only, and zero provider calls.
Frontend production stayed byte-identical and passed typecheck, 147 focused tests
across 10 files, 856/856 default-parallel tests across 52 files, and a 636-module
build with exactly one visible unsuppressed 609.43 kB primary/vendor advisory.
The byte-identical WebExtension passed typecheck, 69/69 tests across 12 files, and
production plus offline-acceptance builds.

Synthetic loopback browser acceptance covered all-provider upstream failure,
latched zero-transport follow-up, trusted authentication rejection, partial
selectable success, truthful empty, exact-threshold player-feedback rejection,
lawful player-feedback publication, focus/URL/state continuity, clean console,
and widths 320/390/640/768/1024/1280/1440 without horizontal overflow. The user
established visible real Chrome `200%`; the agent independently observed the same
page at zoom 2 and passed all-failed, latched, partial-success, and safe player-
feedback failure states with the exact request ledger. Live providers and native
Windows Save As were **OMITTED — NOT PASSED**.

After explicit user authorization, only
`docs/assets/current/react-provider-neutral-research-route.png` was refreshed from
synthetic loopback state. It is a 1765x1500 PNG with only IHDR/IDAT/IEND chunks and
SHA-256 `b0ad046b84029f6dbda28aed11d0fceb54e2df897a289ace4af0c36559bd1d3b`.
The other two current screenshots remain byte-identical. All task-owned external
roots and acceptance services were removed.

The runtime remains exactly 26 FastAPI operations and 26 health capabilities.
Schemas `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`, and
`selected_igdb_wikidata_research_report_v1`; sources/requests; report bytes for
lawful fixtures; G12 history; Project Records; dependencies; and Environment
configuration remain unchanged. No PR, remote feature branch, merge commit, force
push, repository-metadata, tag, or Release action occurred. Fixed v0.9 remains tag
object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest asset-free
Release ID `370723421`. This two-file compact correction intentionally does not
self-record its final SHA.

Phase 6G-G10B.1.4: `Closed`.

Maintenance.10C: `Closed`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.3 — React Recent Reports / Reopen / Download / Delete

Phase 6G-G12.3 is delivered as a `frontend-only runtime slice`,
`history-API-consuming`, nested-lazy Saved work feature with zero backend
production, provider/source/model, storage-contract, or public report-schema
change. Starting pushed `main` was `74bb7e36651f69164289a7a04e9751c10bc69a2e`,
tree `fce23c25c115ee158b8b9a6359908b1cb4ea59bb`, sole parent
`ed340cd1dfae67621a50eea09dd63dd22b966fb1`. First-pushed material commit
`4ed53b1feac35aba491d46b1bb95df6b127cc616` (`feat: add React recent report
history`) has tree `3c1496a25c4dd25093315885a99bd54584a99584`, that
starting SHA as its sole parent, and exactly 31 files / 3,855 insertions / 247
deletions. Clean local `main` fast-forwarded without a merge commit; the first
push advanced only `main`, and native, direct-remote, and GitHub read-back aligned
on the material SHA with 0/0 ahead/behind.

The exact material paths are `AGENTS.md`, `README.md`,
`backend/tests/acceptance_g11a_browser_app.py`, `docs/architecture.md`,
`docs/assets/current/react-provider-neutral-research-route.png`,
`docs/demo_walkthrough.md`,
`docs/phase_6g_g12_3_react_recent_reports_reopen_download_delete.md`,
`docs/project-positioning.md`, `frontend/src/App.test.tsx`,
`frontend/src/AutomaticReportTechnicalDemoWorkspace.tsx`,
`frontend/src/AutomaticResearchReportResult.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.test.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.tsx`,
`frontend/src/ExactIgdbCompatibilityWorkspace.tsx`,
`frontend/src/GameMatchTechnicalPreviewWorkspace.tsx`,
`frontend/src/HistoricalAutomaticResearchReportResult.test.tsx`,
`frontend/src/HistoricalAutomaticResearchReportResult.tsx`,
`frontend/src/ManualIntakeCandidateFind.test.tsx`,
`frontend/src/RecentReportsWorkspace.module.css`,
`frontend/src/RecentReportsWorkspace.test.tsx`,
`frontend/src/RecentReportsWorkspace.tsx`,
`frontend/src/SavedWorkWorkspace.test.tsx`,
`frontend/src/SavedWorkWorkspace.tsx`,
`frontend/src/SteamBrowserHandoffWorkspace.test.tsx`,
`frontend/src/automaticReportHistory.test.ts`,
`frontend/src/automaticReportHistory.ts`,
`frontend/src/automaticReportHistoryApi.test.ts`,
`frontend/src/automaticReportHistoryApi.ts`,
`frontend/src/automaticResearchReport.ts`,
`frontend/src/lazy/RecentReportsEntry.tsx`, and
`frontend/src/test/automaticReportHistoryFixture.ts`.

Saved work still has exactly two branches, now both Available: Recent reports
and Custom Analysis records. Its shell owns separate visited, focus, and opener
state and dynamically imports Recent reports only after the explicit leaf action.
Opening the overview makes zero history and Project Records requests; the Recent
reports and Project Records leaves retain separate chunks, APIs, mounted state,
and storage ownership. Top-level re-entry returns to the overview while lawful
leaf list/detail/tab/inspector state remains mounted.

The new typed history authority strictly validates exact list/read/delete shapes,
the seven frozen operation-to-family pairs, UTC/order/uniqueness/latest-five
retention, ordinary versus combined public JSON, exact stored outer Markdown,
inner report and safe metadata relationships, section counts, source summaries,
operation metadata, and lineage. Invalid or corrupt responses fail closed without
partial rendering or repair. The independent API client issues only the exact
existing list, encoded read, and encoded delete operations with abort signals,
no body/query/retry/fallback, and no provider, Project Records, or download route.

Recent reports presents the backend's global latest-five order, deterministic UTC
metadata, explicit refresh, configured-empty/root-unset/corrupt/network/cleanup-
pending states, read-only reopen, and race-safe cancellation/reconciliation. The
shared evidence-first presenter now has current and history adapters plus required
owner-specific ID prefixes, keeping tabs, sections, claims, inspectors, focus, and
downloads local even when other hidden presenters remain mounted. Historical
ordinary reports use the inner export for JSON; combined reports retain the exact
stored outer selection/coverage/conflict wrapper. Safe player-feedback and browser-
assisted summaries never fabricate current-run coverage or handoff fields.

History Markdown downloads use the exact stored response bytes. History JSON is
the parsed stored public object serialized with two-space indentation and exactly
one final LF, preserving ordinary-inner and combined-outer contracts; golden tests
cover both. Confirmed delete is exactly-once, non-cascading, leaves Project Records
untouched, commits active deletion even when cleanup remains pending, and explains
plaintext local storage, no application-layer encryption or TTL, best-effort
filesystem deletion, no secure-erase guarantee, and backup/cloud-sync limits.

The final build transformed 636 modules and retained 12 source dynamic-import
edges. The eager primary/vendor entry is 609,428 B raw / 180,588 B gzip and 326
modules, only 0.650% raw / 0.438% gzip above Maintenance.10B. Saved work shell is
4,607 B / 1,605 B gzip; Recent reports JavaScript is 32,423 B / 8,508 B gzip and
CSS 1,959 B / 727 B gzip. Total JavaScript is 928,799 B / 268,921 B gzip and CSS
65,926 B / 13,751 B gzip. Programmatic ownership proves zero history-only initial
leakage and zero cross-leakage between Recent reports and Project Records. Exactly
one JavaScript chunk remains over Vite's default 500 kB advisory: the existing
eager primary/vendor owner. The warning remains visible and unsuppressed; package,
lock, Vite configuration, threshold, `manualChunks`, minifier, and dependency
authority are unchanged.

Verification passed frontend typecheck, focused history/Saved work/presenter/App
tests, canonical default-parallel Vitest at 856/856 tests across 52 files, and the
production build. Ruff format covered 197 files; Ruff lint, strict mypy over 189
source/test files, focused history/capture/storage/API/Project Records/canonical-
byte preservation, and clean plus exact seven-variable-hostile full offline pytest
at 1,888/1,888 each passed. Clean and hostile canonical CLI checks each passed 7
paths / 8 outputs with outbound guard, zero provider calls, and no history or
Project Records side effect. The byte-identical production WebExtension passed
typecheck, 69 tests across 12 files, and production plus offline-acceptance builds.

Synthetic loopback browser acceptance passed initial/overview/list/detail/delete/
records network ownership, exact ordinary/combined downloads, evidence inspector,
refresh/eviction/race/focus/URL/storage continuity, root/empty/corrupt/cleanup
states, clean console, and widths 320/390/640/768/1024/1280/1440 without horizontal
overflow. The user completed real Chrome at visible exact `200%`, including Recent
reports lazy load, list/detail, download activation, delete cancel/confirm, focus,
state continuity, unchanged URL/storage, clean console, and the required network
ledger. Native Windows Save As was **OMITTED — NOT PASSED**; automated filename,
MIME, exact-byte, object-URL, activation, and revocation coverage passed.

The provider-neutral research-route screenshot was refreshed from the final
synthetic loopback tree at 1765x1500; SHA-256 is
`4a9762c286b72d6ac99e90ef0434df7440a27db127f05a2ed4b41432546f814a`.
The other two current screenshots remain byte-identical. All task-owned external
roots, analyzer/build artifacts, and acceptance services were removed.

The runtime remains exactly 26 FastAPI operations and 26 health capabilities.
G12.2 capture/list/read/delete, G12.1 service/storage/latest-five/immutable-byte
authority, Project Records, schemas, canonical report/history bytes, primary eager
Research, and current-result downloads remain unchanged. Backend production has
zero diff; provider/source/model calls remain zero for history; no dependency or
production WebExtension change occurred. Refinement/regeneration is not shipped.

The feature branch remains local-only; no PR, remote feature branch, merge commit,
force push, tag, Release, asset, or repository-metadata action occurred. The fixed
v0.9 annotated-tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`,
peeled target `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and published latest
Release ID `370723421` (`v0.9 — Provider-Neutral Game Research`, draft false,
prerelease false, zero custom assets) remain unchanged. Live providers,
Docker/deployment, auth/multi-user, and future G12.4/G12.5 work were omitted. This
two-file compact correction intentionally does not self-record its final SHA.

Classification: `Closed`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Maintenance.10B — Frontend Feature-Boundary Lazy Loading

Maintenance.10B is delivered as frontend performance-only maintenance. Starting
pushed `main` was `032705127ca1970ab1b717232337dd313997aa9c`, tree
`0c3ecfc06f7e7d366c41ebb2e86a3ffcaa81b9d7`, sole parent
`1dc6716fea80a97f15cdceaa8e8d9657d7a580d9`. First-pushed material commit
`ed340cd1dfae67621a50eea09dd63dd22b966fb1` (`perf: lazy-load secondary
frontend workspaces`) has tree `bd825ce8a35b737ff321015ea77a02c569bc0d06`,
that starting SHA as its sole parent, and exactly 46 files / 2,203 insertions /
941 deletions. Clean local `main` fast-forwarded without a merge commit; the
first push advanced only `main`, and fresh native plus direct-remote read-back
aligned on the material SHA with 0/0 ahead/behind.

The primary `Research a game` route and automatic-report presenter remain eager.
Saved work and Advanced tools load only on first explicit entry; Project Records
is a nested Saved work leaf; and the five Advanced leaves plus the two nested
example/demo leaves have explicit dynamic owners. Visited owners remain mounted
but hidden, preserving lawful primary, Saved work, records, Manual Intake, Custom
Analysis, example, and report state. Loading and scoped safe failure are semantic,
focus-managed, request-free, and do not expose chunk, URL, stack, or local-path
details. Recent reports has no React runtime module and no history request.

The final production build transformed 630 modules and retained 11 source dynamic-
import edges. The eager primary/vendor entry is 605,491 B raw / 179,801 B gzip and
326 modules, down 31.1% raw / 27.0% gzip and 44 modules from pushed main. Total
JavaScript is 891,380 B raw / 259,428 B gzip; total CSS is 63,967 B raw / 13,024 B
gzip. Exactly one JavaScript chunk remains over Vite's default 500 kB advisory,
and programmatic ownership proves zero secondary-workspace leakage. The warning
remains visible and unsuppressed; no threshold, `manualChunks`, dependency,
minifier, target, or build-configuration workaround was introduced.

Verification passed frontend typecheck, final 18-test lazy/App focus regression,
canonical default-parallel Vitest at 824/824 tests across 47 files, and the final
production build. Ruff format covered 197 files; Ruff lint, strict mypy over 189
source/test files, 67 focused backend preservation tests, and clean plus exact
seven-variable-hostile full offline pytest at 1,888/1,888 each passed. Clean and
hostile canonical CLI verification each passed 7 paths / 8 outputs with the
outbound guard, zero provider calls, and no Project Records or report-history
side effect. The unchanged WebExtension passed typecheck, 69 tests across 12
files, and production plus offline-acceptance builds.

Fake-backed loopback browser acceptance passed initial/static/API request
ownership; all lazy leaves; IGDB, Wikidata, combined/partial, Steam and browser-
handoff paths; report tabs, evidence, download activation, focus/URL/state
continuity, scoped failure, and clean console. Native Windows Save As was
**OMITTED — NOT PASSED**; automated filename/MIME/byte/revocation coverage passed.
The user showed real Chrome at exact visible `200%`; extension inspection measured
device pixel ratio 2.5, no horizontal overflow, and zero console errors/warnings.
Exact CSS widths 320/390/640/768/1024/1280/1440 also had no horizontal overflow,
and the temporary viewport override was reset. All four task-owned temporary
directories and local acceptance services were removed.

Backend/API/provider/storage/report schemas, dependencies and package/lock/Vite
configuration, production WebExtension files, and screenshots remain unchanged.
Live providers, native Save As, Docker/deployment, auth/multi-user, and G12.3
Recent reports were **OMITTED — NOT PASSED**. The fixed v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release ID `370723421` remain
unchanged. The feature branch remains local-only; no PR, remote feature branch,
merge commit, force push, tag, Release, asset, or repository-metadata action
occurred. This compact correction changes only this handoff and the milestone
history and intentionally does not self-record its final pushed SHA.

Classification: `Closed with a measured non-blocking primary/vendor residual
advisory`.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.2 — Automatic-Report History Capture and API

Phase 6G-G12.2 is delivered as a backend-led runtime slice with configuration,
successful-report capture, three history API operations, minimal React response-
contract/status alignment, and offline-only provider verification. Starting
pushed `main` was `39641cc22dd115dc9f9d1a27357940e69b0670e7`, tree
`8cf6aa3e077e33278780861c738eff4c7170b180`, sole parent
`b40f7bc56d18263d23c1b39fd127161d9e18ad68`. First-pushed material commit
`1dc6716fea80a97f15cdceaa8e8d9657d7a580d9` (`feat: capture automatic report
history through API`) has tree `2ac606ad1eaae85e6c6075768eb9edea01007a37`,
that starting SHA as its sole parent, and exactly 38 files / 2,369 insertions /
247 deletions. Clean local `main` fast-forwarded without a merge commit; the
first push advanced only `main`, and native plus direct-remote read-back aligned
on the material SHA with 0/0 ahead/behind.

The exact material paths are `AGENTS.md`, `README.md`, `backend/.env.example`,
`backend/src/game_market_intel/api/app.py`,
`backend/src/game_market_intel/api/report_history.py`,
`backend/src/game_market_intel/config.py`,
`backend/tests/acceptance_g11a_browser_app.py`,
`backend/tests/integration/test_backend_api.py`,
`backend/tests/integration/test_backend_decision_continuity_api.py`,
`backend/tests/integration/test_backend_game_identity_matches_api.py`,
`backend/tests/integration/test_backend_igdb_steam_store_report_api.py`,
`backend/tests/integration/test_backend_project_records_api.py`,
`backend/tests/integration/test_backend_report_history_api.py`,
`backend/tests/integration/test_backend_selected_igdb_report_api.py`,
`backend/tests/integration/test_backend_selected_igdb_wikidata_report_api.py`,
`backend/tests/integration/test_backend_selected_wikidata_report_api.py`,
`backend/tests/integration/test_backend_steam_browser_handoff_api.py`,
`backend/tests/integration/test_backend_steam_news_api.py`,
`backend/tests/integration/test_backend_steam_player_feedback_report_api.py`,
`backend/tests/integration/test_report_history_service.py`,
`backend/tests/integration/test_research_report_pipeline.py`,
`backend/tests/test_offline_execution_contract.py`,
`backend/tests/unit/test_config.py`,
`backend/tests/unit/test_report_history_api_projection.py`,
`docs/architecture.md`, `docs/demo_walkthrough.md`,
`docs/phase_6g_g12_2_automatic_report_history_capture_and_api.md`,
`docs/project-positioning.md`, `frontend/src/App.test.tsx`,
`frontend/src/AutomaticResearchReportResult.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.test.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.tsx`,
`frontend/src/GameMatchTechnicalPreviewWorkspace.test.tsx`,
`frontend/src/GameMatchTechnicalPreviewWorkspace.tsx`,
`frontend/src/SavedWorkWorkspace.tsx`,
`frontend/src/automaticResearchReport.test.ts`,
`frontend/src/automaticResearchReport.ts`, and
`frontend/src/test/automaticResearchReportFixture.ts`.

`GMI_REPORT_HISTORY_ROOT` is an optional explicit backend-local root; blank or
unset means no service construction, no directory creation, successful reports
return `history_capture: not_configured`, and history routes return safe 503.
The app lazily shares one typed `AutomaticReportHistoryService` between capture
and list/read/delete, while injected tests can supply the same seam. The root is
never exposed or derived from `GMI_PROJECT_STORAGE_ROOT`; Automatic Report
History and Project Records remain independently owned.

Exactly seven existing successful selected-game generation operations now append
the required top-level `history_capture` value `saved`, `not_configured`, or
`save_failed`. Capture occurs only after operation-specific public projection,
inner/outer relationship validation, and worst-case final-envelope size
validation. Save failure preserves HTTP 200 and the current report with one safe
warning; committed cleanup-pending remains `saved` with its distinct safe
warning. No retry, provider/source rerun, Project Records fallback, raw provider/
review/browser-capsule retention, or refinement lineage was added. Lawful
combined partials and the two browser-assisted success operations use the same
typed final-public-data construction and strict handoff/metadata validation.

The API inventory is exactly 26 method/path operations and 26 health
capabilities. New routes are `GET /api/research-reports/history`, `GET
/api/research-reports/history/{report_id}`, and `DELETE
/api/research-reports/history/{report_id}`; there is no public save route. Strict
bounded projections expose only list metadata, exact stored Markdown/canonical
public JSON plus safe metadata on read, and minimal delete confirmation. All
three reject query/body/content-type misuse, use independent safe history error
categories, return `Cache-Control: no-store`, and reveal no root, path, manifest,
hash, transaction, stack, or private payload.

React's seven selected-report contracts and guards now require the three-value
capture status. Result headers truthfully render `Saved to automatic-report
history`, `Current response only`, or `Current response available; history save
failed`; the checked-in example remains current-response-only. Saved work still
has exactly two cards, Recent reports remains `Not available yet` with no action
or history request, Custom Analysis records remain lazy, and no G12.3 browse,
reopen, exact-download, delete, URL/history, or browser-storage state was added.

Verification passed Ruff format over 197 files, Ruff lint, strict mypy over 189
source/test files, final focused backend coverage at 45 tests, clean and exact
seven-variable-hostile full offline pytest at 1,888 tests each, and clean plus
hostile canonical CLI verification at 7 paths / 8 outputs with fixture/mock-only
execution, zero provider calls, and the outbound guard. Frontend passed
typecheck, final 122 focused tests across four files, canonical default-parallel
Vitest at 821 tests across 46 files, and the 608-module production build. Build
output remained `index.html` 0.48 kB (gzip 0.31), CSS 63.96 kB (gzip 11.17), and
JavaScript 879.11 kB (gzip 246.91); the existing greater-than-500-kB advisory
remains and was not suppressed. The unchanged WebExtension passed typecheck, 69
tests across 12 files, and both production and offline-acceptance builds.

Loopback-only browser acceptance passed unconfigured, configured, save-failure,
and browser-assisted selected success; Saved work zero-history-request and lazy
records behavior; evidence-inspector focus return; clean console; stable URL;
and 320/390/640/768/1024/1280/1440 no-overflow gates. The user explicitly
confirmed real Chrome's visible menu at 200%, while runtime metrics showed exact
2.0 page scaling and no horizontal overflow. Browser storage mutation remained
covered by the automated acceptance contract. All task-owned external temporary
artifacts and local acceptance services/tabs were cleaned.

Schema `3c.3`, `automatic_research_report_v1`, `general_game_report_v1`,
`selected_igdb_wikidata_research_report_v1`, inner and combined report Markdown/
JSON bytes, Project Records, provider requests, model-call counts, dependencies,
package/lock files, and production WebExtension behavior remain unchanged.
History is explicit-root plaintext local filesystem storage with no application-
layer encryption, automatic TTL, or secure-erase guarantee; deletion is best-
effort and backup/cloud-sync retention remains outside application control.

Live IGDB/Twitch, Wikidata, Steam, OpenAI, Metacritic/RAWG/HowLongToBeat,
native Windows Save As, Docker/container, deployment, and auth/multi-user gates
were **OMITTED — NOT PASSED**. The fixed v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release ID `370723421`
remain unchanged. The feature branch remains local-only; no PR, remote feature
branch, merge commit, force push, tag, Release, asset, or repository-metadata
action occurred. This compact correction changes only this handoff and the
milestone history and intentionally does not self-record its final pushed SHA.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.1 — Immutable Automatic-Report History Storage Foundation

Phase 6G-G12.1 is delivered as a backend-only storage/service foundation with
offline-only tests, zero API, zero React, zero provider request, and zero
configuration wiring. Starting pushed `main` was
`f83d61c565d9b90b16bf2ccdbaf8f1e4b26a5bff`, tree
`a499df90420e46753f2028a3b84cf5ab5bb50c16`, sole parent
`a270d41085030d80db6b68890383927766fef00e`. Material commit
`b40f7bc56d18263d23c1b39fd127161d9e18ad68` (`feat: add automatic report
history storage foundation`) has tree
`9b6ec0b25bd015813313ba7251e24a3acd30bf1b`, that starting SHA as its sole
parent, and exactly 14 files / 5,368 insertions / 222 deletions. Clean local
`main` fast-forwarded without a merge commit; the first push advanced only
`main`, and native/direct/GitHub read-back agreed on the material SHA, tree,
parent, open-PR count zero, absent remote feature branch, and 0/0 ahead/behind.

The exact material paths are
`backend/src/game_market_intel/api/igdb_wikidata_game_profile_report.py`,
`backend/src/game_market_intel/research_reports/published_results.py`,
`backend/src/game_market_intel/research_reports/selected_igdb_wikidata_export.py`,
`backend/src/game_market_intel/services/report_history.py`,
`backend/src/game_market_intel/services/selected_igdb_wikidata_research_report.py`,
`backend/src/game_market_intel/storage/errors.py`,
`backend/src/game_market_intel/storage/report_history_local_json.py`,
`backend/src/game_market_intel/storage/report_history_models.py`,
`backend/tests/integration/test_report_history_service.py`,
`backend/tests/unit/report_history_test_support.py`,
`backend/tests/unit/test_published_automatic_report_results.py`,
`backend/tests/unit/test_report_history_local_json.py`,
`backend/tests/unit/test_report_history_models.py`, and
`docs/phase_6g_g12_1_immutable_automatic_report_history_storage_foundation.md`.

Automatic Report History is independently owned by strict storage models,
`AutomaticReportHistoryStorage`, `AutomaticReportHistoryService`, and its own
error family. It requires an explicit constructor root, has no default or
environment/configuration wiring, and stores only the seven allowlisted
successful selected-game public-result operations. Project Records remain owned
by `ProjectPersistenceService` and `LocalJsonStorage`; their models, directory,
service, API, configuration, and error semantics were neither reused nor
migrated.

The immutable bundle is exactly `manifest.json`, `result-metadata.json`,
`report.md`, and `report.json`. Typed normalization revalidates ordinary
`automatic_research_report_v1` exports and the preserved
`selected_igdb_wikidata_research_report_v1` outer wrapper, including run
metadata, lineage, safe bounded operation metadata, and exact Markdown
relationships. Markdown is exact published UTF-8/LF/final-LF bytes; report JSON
is backend-canonical, public-field-order, two-space UTF-8 JSON with one final LF
and byte-for-byte parity with the browser download contract. Bounded reads,
SHA-256, byte counts, UTF-8/BOM checks, strict models, and cross-file validation
fail closed at 64-KiB manifest, 256-KiB metadata, and 1-MiB Markdown/JSON limits.

`index.json` is the sole active authority and enforces the global latest five by
`saved_at DESC, report_id ASC`. Exact active-ID replay is a no-write no-op;
different content conflicts. A sixth save atomically commits a five-entry index
before eviction cleanup. Save and delete use immutable transaction manifests,
same-root staging/tombstones, exact-task rollback, atomic index replacement as
the sole commit point, explicit hash-based reconciliation, and visible
`cleanup_pending` after committed cleanup failures. Orphans, contradictory
transactions, unknown tombstones, extra bundle files, and unverifiable cleanup
targets fail closed.

Lineage supports only `initial` and active-parent `rerun_same_scope`, with exact
root/generation/scope inheritance and bounded parent snapshots; later parent
eviction or deletion neither cascades nor corrupts a child. A canonical-root-
keyed process-local `RLock` serializes save/list/read/delete/reconcile across
instances. Cross-process, multi-worker, network-filesystem, and distributed
locking remain explicit non-goals. Containment, unsafe Windows namespace,
symlink, reparse/junction, path-swap, same-volume rename, flush/fsync, and
no-open-handle directory-rename cases are fail-closed/tested.

Verification passed 139 report-history focused tests, 204 existing public-
projection/API/Project-Records focused regressions, 80 exact G11C/inventory
focused regressions, and a final 32-test G11C parity recheck. Ruff format covered
194 files, Ruff lint passed, and strict mypy passed all 186 source/test files.
Task-specific execution of the tracked Windows Setup body restored the exact
worktree-local `.venv`; interpreter, editable metadata, `direct_url.json`,
package imports, and site-packages authority then passed for that worktree.
The clean and exact seven-variable-hostile full offline suites each passed
1,861/1,861 tests. Clean and hostile canonical CLI verification each passed 7
paths and 8 outputs with fixture/mock-only execution, zero provider calls, and
the outbound-network guard. Ordinary and combined Python/browser JSON golden
bytes matched exactly. Exactly 23 FastAPI operations, 22 capabilities, schema
`3c.3`, `automatic_research_report_v1`, `general_game_report_v1`,
`selected_igdb_wikidata_research_report_v1`, current selected-report public
bytes, and Project Records behavior were preserved. Repository-external,
task-owned GUID temporary artifacts were removed.

Frontend typecheck/tests/build, WebExtension tests/build, browser acceptance,
real Chrome at 200%, screenshots, native Save As, live providers, and Docker/
deployment were **OMITTED — NOT PASSED**. No dependency, package/lock, config,
frontend, WebExtension, provider, credential, `.env`, API route, automatic
capture, or Project Records change occurred. The storage retention contract is
plaintext local filesystem storage: no application-layer encryption, automatic
TTL, or secure-erase guarantee; deletion is best effort and backup/cloud-sync
retention is outside application control.

The fixed v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release ID `370723421`
remain unchanged. The feature branch remains local-only; no PR, remote feature
branch, merge commit, force push, tag, Release, asset, or repository-metadata
action occurred. This compact correction changes only this handoff and the
milestone history and intentionally does not self-record its final pushed SHA.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.

## Phase 6G-G12.0 — Saved Work Information Architecture Shell and Custom Analysis Records Repositioning

Phase 6G-G12.0 is delivered as a frontend-only information-architecture,
existing-record repositioning, current-documentation alignment, and current-
screenshot refresh slice. Starting pushed `main` was
`e4c03504a987dbbe317d4cc9346a5aae0f8da7b5`. Material commit
`a270d41085030d80db6b68890383927766fef00e` (`feat: add Saved work
information architecture`) has tree
`82931b4ad521383e7f90b9cb8e4e58ee6d5a8f24`, that starting SHA as its sole
parent, and exactly 16 files / 662 insertions / 126 deletions. The paths are
`AGENTS.md`, `README.md`, `docs/architecture.md`, the three current React PNGs,
`docs/demo_walkthrough.md`, the G12.0 subject contract,
`docs/project-positioning.md`, `frontend/src/App.test.tsx`,
`frontend/src/App.tsx`, `frontend/src/CustomAnalysis.test.tsx`,
`frontend/src/ProjectRecordsWorkspace.test.tsx`,
`frontend/src/ProjectRecordsWorkspace.tsx`,
`frontend/src/SavedWorkWorkspace.tsx`, and
`frontend/src/styles/app-shell.module.css`. Clean local `main` fast-forwarded
without a merge commit; the first push advanced only `main`, and native,
direct-remote, and GitHub read-back agreed on the material SHA, tree, parent,
paths, and 0/0 ahead/behind state.

The React header now exposes `Saved work` beside `Advanced tools`. A dedicated
`SavedWorkWorkspace` owns an exactly two-card overview and local focus return,
while composing the existing `ProjectRecordsWorkspace`. `Recent reports` is a
non-interactive `Not available yet` boundary: selected-game automatic reports
remain current-response-only, and no report-history runtime exists. `Custom
Analysis records` is the available leaf for display-safe supplied-input
metadata and optional analyst decision continuity; it stores neither raw inputs
nor full report exports and remains separate from automatic-report history.
Advanced tools now contains only its five existing non-record workflows.

Initial mount still requests health only. Opening the Saved work overview adds
zero requests, and `/api/projects` is first requested only after explicit
opening of Custom Analysis records; no history path, fake history data, URL or
browser-history mutation, or Saved-work browser-storage fallback was added.
Research selection/report state, Custom Analysis draft state, and record state
survive destination changes. Heading/open/back focus return, decision-context
open/close, delete confirmation, late-response guards, replacement confirmation,
fresh-file handoff, and Advanced tools -> Custom analysis continuity passed.

Frontend verification passed 86/86 focused tests across 3 files, the first
canonical default-parallel full Vitest run at 810/810 tests across 46 files,
typecheck, and the production build over 608 modules. Build output was
`index.html` 0.48 kB (gzip 0.31), CSS 63.96 kB (gzip 11.17), and JavaScript
878.02 kB (gzip 246.57); the existing greater-than-500-kB chunk advisory remains
and was not suppressed. Focused backend preservation passed 4/4 with the
Starlette warning promoted to an error, proving exactly 23 FastAPI operations,
22 health capabilities, unchanged Project Records routes, and no recurrence of
the Maintenance.10A warning.

Loopback-only, synthetic browser acceptance passed at 320, 390, 640, 768, 1024,
1280, and 1440 CSS pixels with no horizontal overflow, unexpected request,
history request, storage write, URL change, or console error. Real Chrome at
user-visible 200% passed the header, Saved work cards, records list/detail,
decision context, delete, handoff, Advanced tools, focus/state continuity,
overflow, URL, and console gates. The three refreshed real-Chrome native PNGs
are each 1765x1500, contain only PNG structural chunks, and have SHA-256 hashes
`90214412f3a1b65689a9551d9f097b9cfe44555ce67ec0f1b8f925c78c8262f0`,
`eab84e7cb48ba8cc620642ceff2300daa43b7a3e37c98130593037ce427d3ff4`, and
`a01740a07609cf1d2f5d9d8f61fef226605975d30e5808fec2196fd88d24d34b` in
research-route, profile/Steam-family, and structured-review order.

There is no backend source/API/storage/schema, Project Records contract,
provider/source/report contract, package/lock, Vite config, Environment, data,
or WebExtension change. Schemas `3c.3`, `automatic_research_report_v1`, and
`general_game_report_v1`, `/api/projects`, `GMI_PROJECT_STORAGE_ROOT`, and the
fixed v0.9 authority remain unchanged. Backend full/hostile pytest, the
canonical CLI verifier, WebExtension gates, live providers, native Windows Save
As, G12.1-G12.4, Maintenance.10B, Docker/deployment, auth/multi-user, and tag or
Release action were **OMITTED — NOT PASSED**. No `.env`, credential, private
browser state, or live provider request was used. The feature branch remains
local-only; no PR, remote feature branch, merge commit, force push, tag, Release,
asset, or repository-metadata action occurred. Fixed tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release ID `370723421`
remain unchanged. This two-file status correction intentionally does not record
its own final pushed SHA.

## Maintenance.10A — Starlette/httpx Deprecation Warning Diagnosis and Compatible Correction

Maintenance.10A is delivered as a bounded dependency-compatibility,
test/regression, and governance correction with no intended product behavior
change. Material commit `71608b4dd78c20778ac73e0f3468ccfe5d20ce43`
(`test: remove Starlette HTTPX deprecation warning`) has tree
`34657d0743d4f1891b622841f34602c3b354817a`, sole parent
`5553b6179b7d39528b301d897775406209bd0ba1`, and exact 7-file /
156-insertion / 4-deletion scope. Clean local `main` fast-forwarded without a
merge commit; the first push advanced only `main`, and native/direct/GitHub
read-back agreed on the material SHA, tree, parent, and 0/0 ahead/behind state.

The pre-correction clean full suite passed 1,719 tests with exactly one
`starlette.exceptions.StarletteDeprecationWarning`:
``Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.``
The summary surfaced through installed `fastapi/testclient.py:1`; installed
Starlette emitted it from `starlette/testclient.py:47` after its `httpx2`
import failed and it selected the legacy `httpx` fallback. The minimal trigger
was
`tests/integration/test_backend_api.py::test_backend_app_imports_and_reports_local_health`;
the exact warning-as-error run failed before correction. This was a direct
test-dependency compatibility boundary, not a project-owned deprecated API call.

The correction adds only `httpx2>=2,<3` to the backend `dev` extra, aligns four
integration-test `Response` annotations with that TestClient backend, and adds
one inheritance regression. Exact Cleanup to Setup retained FastAPI 0.141.1,
Starlette 1.6.0, HTTPX 0.28.1, HTTP Core 1.0.9, AnyIO 4.14.2, Pydantic 2.13.4,
and pytest 8.4.2 while resolving HTTPX2 2.10.0, HTTP Core 2 2.10.0, and
Truststore 0.10.4. The schema-2 marker matches the manifest and `pip check`
passes. There is no production-source change, direct Starlette pin, lockfile,
major upgrade, pip upgrade, warning suppression, removed/skipped test, or
weakened assertion.

Verification passed the exact post-correction trigger plus regression at 2/2
normally and 2/2 with the Starlette warning as an error; 347 focused tests; Ruff
format/lint over 184 files; strict mypy over 182 source files; and four complete
offline suites: clean and exact seven-variable hostile normal plus clean and
hostile warning-as-error, each at 1,720/1,720 with no warning summary. Clean and
hostile canonical CLI verification each passed 7 paths / 8 outputs,
mock/fixture-only, zero provider calls, and the active outbound-network guard.
The no-index/no-install 122-entry wheel has SHA-256
`8e7abbaa6aad28373af3768c66ff23d83197427e28404b64424b683a82519e0a`;
its metadata adds HTTPX2 only to `dev`. FastAPI remains exactly 23 operations
and 22 health capabilities; schemas `3c.3`,
`automatic_research_report_v1`, and `general_game_report_v1`, request/response
order, Project Records, history, providers, and sources remain unchanged.

An early native HTTPS authority read encountered command-runner Process-scoped
generic and Git-specific proxy values directed to a non-working loopback
endpoint. User/Machine persistent proxy scopes and Git proxy configuration had
no matching entry; the SSH override was irrelevant to the HTTPS remote, and DNS
resolved independently. One recognizable user-controlled local proxy core was
dynamically rediscovered and exact-ref validated for command-scoped Git reads
only. No repository, Windows, Git, Clash, DNS, or Environment persistence
occurred; invalid failed attempts were excluded, and later native/direct/GitHub
authority read-back was repeated. This granted no provider or live-source
permission.

Frontend, WebExtension, browser, real Chrome 200%, native Windows Save As,
screenshot, live-provider, Docker/container, deployment, authentication,
multi-user, Phase 6G-G12 runtime, tag, and Release gates were **OMITTED — NOT
PASSED**. No credential or repository `.env` was read and no live provider
request occurred. The feature branch remains local-only and absent remotely; no
PR, merge commit, force push, tag, Release, asset, or repository-metadata action
occurred. Fixed v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and Release ID `370723421`
remain unchanged. Full detail is in
[`docs/maintenance_10a_starlette_httpx_deprecation_warning_diagnosis_and_compatible_correction.md`](docs/maintenance_10a_starlette_httpx_deprecation_warning_diagnosis_and_compatible_correction.md).
This compact status correction changes only this handoff and the milestone
history; its final pushed SHA is intentionally resolved after the second push
rather than recorded recursively here.

## Maintenance.9 — Offline CLI Verification Provider-Isolation Hardening

Maintenance.9 is delivered as a test/tooling/governance-only slice. Material
commit `eb87563a2c961e0931e4b80f63914aed79b54103` (`test: harden offline CLI
verification isolation`) has tree
`da8ff1d7e0e861bbb33cbf7395ceaedef6ebb062`, sole parent
`fc5ca6cfe5aa2e62abf204282f7169aa8917f7a6`, and exact 11-file scope: 1,641
insertions and 50 deletions. Native/direct/GitHub first-push read-back agreed on
that commit, tree, parent, and file set; local `main`, `origin/main`, and fresh
`FETCH_HEAD` were 0/0 ahead/behind and clean.

The canonical command from `backend/` is
`.\.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke
--output-root <repository-external-task-owned-GUID-root>`. Shared authority fixes
the ordered names `GMI_PROVIDER`, `OPENAI_MODEL`,
`GMI_RESEARCH_REPORT_PROVIDER`, `GMI_RESEARCH_REPORT_OPENAI_MODEL`,
`OPENAI_API_KEY`, `GMI_IGDB_CLIENT_ID`, and `GMI_IGDB_CLIENT_SECRET`. Each child
also scrubs all `GMI_*`/`OPENAI_*`, uses an empty external `.env`-free cwd, sets
only mock authorities, installs and probes DNS/socket and OpenAI-constructor
guards before CLI import, uses no shell, and stops without retry. Normal explicit
product CLI provider behavior is unchanged.

Ruff passed over 184 files; strict mypy passed 182 `src tests tools` files with
zero errors; focused pytest passed 71 tests; clean and exact hostile full pytest
each passed 1,719 tests. All reported only the existing Starlette/httpx warning.
Fresh clean and compliant hostile verifier runs each passed 7 CLI paths, exactly 8
LF/final-LF output files, schemas `3c.3`, `automatic_research_report_v1`, and
`general_game_report_v1`, mock/fixture-only authority, zero provider calls, guarded
zero outbound network, resolved citations and claim → fact → source relationships,
and no Project Record or history. Task-owned outputs, basetemps, caches, and child
directories were deleted and proved absent. The subject contract records the two
excluded pre-acceptance wrapper/environment attempts separately; neither reached a
provider, network, `.env`, credential use, or accepted artifact.

FastAPI remains exactly 23 operations and health remains exactly 22 capabilities.
Production source, pyproject/dependencies, Environment, data, package/lock files,
frontend, WebExtension, assets, API/schema/report/provider/persistence behavior,
and normal CLI arguments have zero change. Frontend, WebExtension, browser, real
Chrome 200%, native Save As, live-provider, Docker/container, deployment,
authentication, multi-user, and tag/Release gates were **OMITTED — NOT PASSED**.
Accepted runs used no credential and accessed no repository `.env`; no live
request, remote feature branch, PR, merge commit, force push, tag, Release, custom
asset, or repository-metadata action occurred. The fixed v0.9 tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and latest Release ID `370723421`
remain unchanged. Full details are in
[`docs/maintenance_9_offline_cli_verification_provider_isolation_hardening.md`](docs/maintenance_9_offline_cli_verification_provider_isolation_hardening.md).

## Maintenance.8 — v0.9 Annotated Tag, GitHub Release Publication, and Post-Release Authority Sync

Maintenance.8 completed the separately approved Release-qualified follow-through
for the exact Maintenance.7 material candidate. Annotated tag
`v0.9-provider-neutral-game-research` has tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1` and peels permanently to material
commit `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, tree
`e649219c70964fafbcc0f2371a9a50ee2a9063a7`, sole parent
`f7d652e1526865595e4e56c52cd2f475136fb4a3`. The exact Section 8 tag message was
verified locally, through direct native Git read-back, and through GitHub. The tag
does not point to the later status commit or this authority-sync commit.

GitHub Release
[`v0.9 — Provider-Neutral Game Research`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.9-provider-neutral-game-research)
is Release ID `370723421`, created at `2026-08-14T17:12:47Z` and published at
`2026-08-14T17:27:25Z`. Live read-back reported `latest=true`, `draft=false`,
`prerelease=false`, and `assets=[]`; GitHub-generated source ZIP and tar archives
remain available and no custom asset was uploaded. After CRLF-to-LF-only
normalization, the published 10,049-character body matched canonical Section 9
exactly with SHA-256
`0dbf967b617167e0aaa88b1e4c129f44e59f7a0c1a507c08532468a7963d415d`.

Maintenance.7 exact-target acceptance remains the Release-quality verification
authority for the fixed material target. Status commit
`c986c3a5d87aff2283b2c17abdc2c4efde569b3d` and this docs-only authority-sync
commit are later than that fixed target and do not move the tag. Maintenance.8
changes no runtime, API, schema, provider, analyzer, evidence, persistence,
dependency, configuration, asset, Docker/container, deployment, or product
capability. It performs no live-provider acceptance and makes no native Windows
Save As/filesystem-completion claim. Python, frontend, WebExtension, browser,
real-Chrome-200%, live-provider, and deployment gates were **OMITTED — NOT
PASSED** for this Release-publication action.

## Maintenance.7 — v0.9 Provider-Neutral Game Research Release Preparation and Exact-Target Acceptance

Maintenance.7 is delivered as bounded documentation-only Release preparation and
exact-target acceptance. Material commit
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005` (`docs: prepare v0.9
provider-neutral game research release`) has tree
`e649219c70964fafbcc0f2371a9a50ee2a9063a7`, sole parent
`f7d652e1526865595e4e56c52cd2f475136fb4a3`, and exact one-file / 600-insertion
scope. It adds
[`docs/v0_9_provider_neutral_game_research_release_preparation.md`](docs/v0_9_provider_neutral_game_research_release_preparation.md)
without changing runtime, tests, schemas, providers, persistence, deployment,
assets, or repository metadata.

The preparation document freezes the v0.9 scope and limitations, reviewer flow,
compatibility notes, source-archive expectations, canonical annotated-tag message,
canonical GitHub Release body, and future Release prerequisites. A future
annotated tag named `v0.9-provider-neutral-game-research` must target the material
commit above, never this later status-record tip, and must use the document's
Section 8 message exactly. A future Release must use the exact
title `v0.9 — Provider-Neutral Game Research` and the exact Section 9 body.
Maintenance.7 creates neither the tag nor a GitHub Release.

Exact material-commit source-archive verification passed with 509 Git files and
509 archive files, 63 directories, all 11 tracked `backend/data` files, zero
executable files, zero forbidden paths, and zero path differences. The archive
SHA-256 was
`5576c5ce389a4b33e997acf853f2cb56b69012021964823b4b2bda52863166fb`.
The archive was a task-owned verification artifact, not a Release asset.

Verification passed Ruff format/lint over 180 Python files, strict mypy over 175
source files, 1,242 focused tests, and clean plus exact seven-variable-hostile
1,706-test full offline pytest runs. Seven isolated fixture-default CLI paths and
eight LF/exact-final-LF outputs passed with zero accepted provider calls. The
122-file wheel has SHA-256
`aab716b729bda2ab3165b64a11b4fc19ec9e15232bcc4dca8cb0fcfb79d2fc53`.
FastAPI remained exactly 23 method/path operations and 22 health capabilities.
Frontend typecheck, 46-file/810-test Vitest, and the 607-module build passed;
WebExtension typecheck, 12-file/69-test Vitest, production build, and isolated
acceptance build passed. Existing warnings remained limited to the known
Starlette/httpx deprecation and Vite large-chunk notice.

The in-app browser completed 33 synthetic/fake-only categories. User-established
real Chrome zoom remained exactly 200%; at that setting the provider-neutral
search/select/generate flow, report navigation, inspector focus continuity,
downloads activation, stable URL, clean console, and zero horizontal overflow
passed. Both unpacked extension builds were loaded. Production-popup rejection of
the loopback fixture proved that the test adapter was absent there; the isolated
acceptance build then proved unsupported-page rejection, exact AppID mismatch
rejection, no-waiting-tab rejection, and successful one-shot delivery to the exact
paired GMI tab. The resulting report contained 6 sources, 13 facts, 14 claims,
and 12 sections, including four English and four `zh-CN` Steam feedback pairs;
the handoff performed no backend page fetch, retained no raw capture, and consumed
its marker.

An initial non-accepted CLI diagnostic inherited ambient provider configuration
and made two OpenAI calls before it was stopped; its outputs were excluded and
destroyed. The accepted rerun was explicitly approved, isolated, fixture-default,
and offline. A static-server trailing-slash redirect and a too-short test-only
marker lifetime were likewise corrected only in task-owned acceptance harnesses;
neither changed repository product behavior.

Native Windows Save As/filesystem completion, live-provider acceptance, Docker/
container/deployment acceptance, screenshot refresh, extension-store or signed-
package review, production observability, and provider-wide evidence quality are
each **OMITTED — NOT PASSED**. Tag creation, tag push, GitHub Release creation or
publication, latest-state change, and asset upload are also **OMITTED — NOT
PASSED**.

Clean `main` fast-forwarded `f7d652e..6f0f503` without a merge commit and
first-pushed only `main`. Local, fetched, direct-remote, and GitHub material views
reconciled at the exact SHA/tree/parent with ahead/behind 0/0 and all 48 worktrees
clean. An ordinary HTTPS Git transport attempt was affected by Process-scoped
proxy state. One invalid local candidate was excluded; a recognized local proxy
core passed exact-ref validation and was used only through command-scoped Git
reads and delivery. No repository, Windows, Git, proxy application, DNS, or Codex
Environment persistence changed, and no provider or live-source permission was
implied. No remote feature branch, pull request, merge commit, force push, tag,
GitHub Release, Release asset, or Release metadata changed. The compact status
commit then fast-forwards and second-pushes only `main`; this section intentionally
does not self-record that status commit's final SHA.

## Maintenance.6 — Top-Level Python Backend Workspace Migration and Root-Orchestration Rebaseline

Maintenance.6 is delivered as a repository-structure and Python workspace-boundary
refactor. Material commit `e36063c9e2bd394154e3f395ca4509a62d4fb050`
(`refactor: move Python runtime into backend`) has tree
`0cfee1dcb03c3e90567586d3fa21944ef3291455`, sole parent
`a0d03516c9d64fabd12fc9108716b9a27ee28377`, and exact 225-file /
529-insertion / 143-deletion scope with 213 detected renames.

The root Python boundary is now one `backend/` modular-monolith workspace owning
`.env.example`, `README.md`, `pyproject.toml`, `conftest.py`, `data/`, `src/`,
`tests/`, and `tools/`. React and the WebExtension remain unchanged root siblings.
The 213-row migration manifest proves 204 byte-identical moves and nine approved
moved-test path corrections. Production `game_market_intel` is 119/119
byte-identical, checked-in data is 11/11 byte-identical, and tools are 3/3
byte-identical; no production Python, frontend, WebExtension, lockfile, screenshot,
or asset byte changed. Imports remain `game_market_intel`, FastAPI remains
`game_market_intel.api.app:app`, CLI remains `game_market_intel.cli`, and package
metadata/dependencies/version remain unchanged. The new backend README satisfies
`readme = "README.md"`; the configuration sample is now `backend/.env.example`,
and an optional local file belongs at `backend/.env`.

The exact checked-in Setup body SHA-256 is
`1d2f73dd2ecf6ad171a99d8dde50a014e606073d3c8c4e5bebc7b7d48dac8f1c`;
the exact Cleanup body SHA-256 is
`eacc2381d8dfad54bd155d2c72ae6564ebda0d657b3e280f248063f2844b5397`.
Exact-body Cleanup then Setup passed on the final tree. Cleanup removed backend
artifacts and transition-only legacy root Python artifacts; Setup created only
`backend/.venv`, published one atomic schema-2 marker, kept fixed-lock Node
hydration, and proved Python 3.13, backend-local interpreter/prefix/site-packages,
editable root exactly `backend`, imports exactly under `backend/src`, healthy
`pip check`, unchanged package hashes, and only patched `nanoid` 3.3.18. This was
exact-body execution, not observed automatic task-start or task-end dispatch.

An isolated repository-external copy containing only the tracked `backend/` tree
built offline with already available Setup build-backend bytes. The resulting
122-file wheel has SHA-256
`4cb5a503741c1dc75e41135c86ab695143a88e6aea8523973d7c5850dca7b595`,
keeps name/version/dependency metadata, includes FastAPI and CLI modules, and has
no Streamlit or retired `ui` package. The wheel alone still does not establish
portability of external checked-in `backend/data/`.

Verification passed Ruff format/lint over 180 Python files, strict mypy over 175
source files, 311 focused tests, and clean plus exact seven-variable-hostile
1,706-test full offline pytest runs. Seven credential-free CLI paths passed from
`backend/`; all eight Markdown/JSON outputs were LF-only with exactly one final
LF, embedded analysis Markdown matched its file bytes, schemas remained `3c.3`,
`automatic_research_report_v1`, and `general_game_report_v1`, and no unrequested
Project Record/history or repository output appeared. FastAPI remained exactly 23
method/path operations and 22 health capabilities with unchanged field, schema,
provider/source/report, no-store, browser-handoff, and current-response-only
contracts. Frontend typecheck, 46-file/810-test Vitest, and its 607-module build
passed; WebExtension typecheck, 12-file/69-test Vitest, production build, and test
build passed with version, permissions, local origin, and dependency bytes
unchanged.

Bounded in-app loopback acceptance used synthetic/fake-only authority and passed
health, provider-neutral Search presentation, checked-in Examples, Custom Analysis
preview/run, synthetic automatic report, Report/Evidence/Markdown/JSON views,
evidence-inspector focus return, automatic-report download-button activation,
unchanged SPA URL, a clean console, loopback-only requests, and zero horizontal
overflow at desktop and narrow viewports. No credential, live provider, private
browser content, or repository persistence participated; task-owned servers were
stopped. The in-app download event was not treated as native filesystem or Windows
Save As completion.

Real Chrome 200%, native Windows Save As/filesystem completion, screenshot refresh,
WebExtension real-browser handoff, live-provider acceptance, Docker/container/
deployment acceptance, and automatic Codex task-start/task-end Environment
dispatch were each **OMITTED — NOT PASSED**. Exact checked-in Cleanup/Setup body
execution itself passed separately.

Clean `main` fast-forwarded `a0d0351..e36063c` without a merge commit and
first-pushed only `main`. Primary HEAD, feature HEAD, local `main`, `origin/main`,
fresh `FETCH_HEAD`, direct remote `main`, and GitHub connector reconciled at the
material SHA/tree/parent/stats with ahead/behind 0/0 and all 47 worktrees clean.
No command-scoped Git recovery was needed and no proxy, Git, repository, Windows,
DNS, Clash/Mihomo, or Environment persistence changed. No remote feature branch,
pull request, merge commit, force push, repository metadata/visibility/license,
tag, GitHub Release, or Release metadata changed. The compact status commit then
fast-forwards and second-pushes only `main`; this section intentionally does not
self-record that status commit's final SHA. Delivery was authorized, but no
executable tag or Release contract was part of this slice.

## Maintenance.5 — Streamlit Retirement and Credential-Free Reviewer Path Rebaseline

Maintenance.5 is delivered as a bounded retirement and reviewer-path rebaseline.
Material commit `2d8627657cca85af066d581611ac9afdee9e173c` (`refactor: retire
Streamlit reference surface`) has tree
`f1bdfb2f036d302bcc68d8d7859fbc58cb049fd7`, sole parent
`ad3032a7e1f7a621ccddcda5073ad9812b569658`, and exact 19-file /
299-insertion / 2,220-deletion scope. It removes the retired
`src/game_market_intel/ui` package, its two Streamlit-only integration suites,
the Streamlit dependency, and the Streamlit-only Environment actions; no
replacement UI, endpoint, schema, provider, analyzer, persistence capability,
history, auth, deployment, or live-source path was added.

Current public and architecture guidance now identifies React plus FastAPI as the
interactive reviewer path and the CLI as the credential-free offline fallback.
The historical demo image moved byte-for-byte to
`docs/assets/releases/v0.8/streamlit-demo.png`; its PNG is 1,280 by 720 with
SHA-256 `24978eac979bf5e42c3059540b8b0d03b04ad2ec419ac0243f7d7be8cb624d98`.
Historical narrative remains historical: only the image path changed in the
post-v0.7 checkpoint, while current Streamlit setup/run claims were retired.

The approved persistence-contract correction removes only reads and assertions
owned exclusively by the retired `streamlit_app.py`, plus the obsolete
`streamlit_source` non-goal participant. CLI, `ProjectPersistenceService`,
storage, persistence boundaries, and all remaining non-goal protections stay
intact. The separately approved CLI newline correction makes current-analysis
Markdown and JSON writes LF-only with exactly one final LF and keeps the JSON
`markdown` value byte-identical to the Markdown file. It changes no report
content, schema, automatic-report writer, persistence service, provider, or
operation contract.

The exact checked-in Setup body (SHA-256
`415d28507f941393baa5b6756e8f994b205f170b1a79db1406b19e18f63d727c`)
and exact checked-in Cleanup body (SHA-256
`fa7555f0c894731ff1c0f7b1e0c70a44ace1e9e95ea3a923c286e67d84c09d7d`)
both passed against the final tree. These were exact-body executions, not an
observed automatic client dispatch. Fresh Setup proved Python 3.13.11, a
worktree-local editable install, healthy `pip check`, absent Streamlit import and
distribution, fixed frontend/WebExtension installs, the completion marker, and
only patched `nanoid` 3.3.18. Wheel verification used only exact Hatchling-related
wheel bytes already downloaded by that fresh Setup, exposed through a
command-scoped offline `PYTHONPATH`; it did not manually hydrate the final venv,
use an index, persist configuration, or retain cache/task artifacts. The built
0.1.0 wheel has SHA-256
`7326e369c026b5fcd626f54abf12c5fbcbd5180695606ec01370b9054e9f7f67`,
contains 122 files and the CLI/application packages, excludes the retired UI,
and declares no Streamlit requirement.

Verification passed Ruff format and lint over 281 Python files, strict mypy over
175 source files, 283 focused tests, and clean plus seven-variable-hostile
1,705-test full offline pytest runs. The only Python warning was the existing
Starlette/httpx deprecation. All seven required CLI smoke paths passed offline;
all eight generated Markdown/JSON files were LF-only with one final LF, analysis
JSON embedded Markdown matched its file bytes, schemas remained `3c.3` and
`automatic_research_report_v1`, and no project/history record or repository
output appeared. Frontend typecheck, default-parallel 46-file / 810-test Vitest
in 622.18 seconds, and the 607-module production build passed with only the
existing large-chunk warning. WebExtension typecheck, 12-file / 69-test Vitest,
production build, and offline-acceptance build passed. Inventory remains exactly
23 FastAPI method/path operations and 22 health capabilities.

In-app loopback browser acceptance passed the two checked-in analysis examples,
checked-in Custom Analysis preview/run, synthetic automatic-report review, all
report/evidence/Markdown/JSON surfaces, evidence-inspector close/focus return,
zero horizontal overflow, unchanged SPA URL, clean console, and only 11 expected
local requests. Automatic-report Markdown and JSON Blob actions activated. The
in-app browser did not expose a native filesystem completion event for the Hades
Blob click, so no disk-download or Windows Save As completion is claimed. Local
servers/processes, the detached validation worktree, task root, and exact pip
cache artifact were removed; no live provider, credential, private browser data,
network source, or repository persistence participated.

Real Chrome 200% acceptance was **OMITTED — NOT PASSED**. Native Windows Save As
was **OMITTED — NOT PASSED**. Screenshot refresh was **OMITTED — NOT PASSED**.
Live-provider acceptance was **OMITTED — NOT PASSED**. Docker/deployment
acceptance was **OMITTED — NOT PASSED**. Automatic task-end Cleanup dispatch was
**OMITTED — NOT PASSED**; the exact checked-in Cleanup-body execution itself
passed and left no task artifacts.

Clean `main` fast-forwarded `ad3032a..2d86276` without a merge commit and
first-pushed only `main`. Primary HEAD, feature head, `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, and GitHub connector reconciled at material
with exact tree/parent/files/stats, ahead/behind 0/0, and all 46 worktrees clean.
No remote feature branch, pull request, merge commit, force push, repository
metadata/visibility/license, tag, GitHub Release, or Release metadata changed.
The compact status commit then fast-forwarded and second-pushed only `main`;
final native/direct/GitHub views reconcile at that status commit with
ahead/behind 0/0 and clean worktrees. Delivery was authorized, but no executable
tag or Release contract was part of this slice. This compact correction changes
exactly this file and `docs/history/milestone_history.md`; it intentionally does
not self-record its own final pushed SHA.

## Maintenance.4 — nanoid Security Lock and Verification-Tooling Governance

Maintenance.4 is delivered as a bounded transitive-development-dependency
security update and stable verification-governance slice. Material commit
`f6134013993b55c0125f616848fd48cd73162d18` (`chore: secure nanoid and
verification governance`) has tree
`b1aa199c3c9dc33e5c151b37069f0f3e96bf401d`, sole parent
`96ed8721dca3d296df739eb589f14e2f1ae36d63`, and exact three-file /
145-insertion / 3-deletion scope: `AGENTS.md`, the new Maintenance.4 subject
contract, and `webextension/package-lock.json`.

The vulnerable WebExtension development-tooling path was
`vite@7.3.6 -> postcss@8.5.26 -> nanoid@3.3.17`. npm's lock-only audit fix
selected patched `nanoid` 3.3.18 inside the unchanged PostCSS `^3.3.17` range
and replaced only that lock entry's version, registry artifact, and integrity.
`package.json`, direct dependencies, Vite/PostCSS versions, application source,
and Environment configuration remain unchanged. The automatic Codex Environment
remains the exclusive owner of fresh lockfile-fixed `npm ci`; this slice did not
mutate the existing generated `node_modules` tree or its ignored completion
marker. The corrected checked-in lock graph audits with zero vulnerabilities.

Stable governance now gives the first canonical full-frontend Vitest invocation
at least a 30-minute repository-external outer wait because the current Windows
suite routinely takes more than ten minutes. This is caller observation time,
not a changed Vitest/test timeout, worker, pool, parallelism, retry, reporter,
assertion, script, dependency, or configuration. An early external wait expiry
remains an incomplete environment execution and retains the exact existing
process-attribution, observation, zero-residual, exact-command-rerun, and real-
failure stop rules.

Required browser PNG evidence is now governed by persisted signature and
structure rather than extension, requested format, MIME label, or tool claim.
JPEG-signature bytes targeting `.png` are rejected and never renamed, converted,
retained as final evidence, or passed downstream. The preferred path is same-tab
CDP native-PNG capture; the bounded Windows compositor fallback is verified,
DPR-calibrated native-PNG segments and deterministic stitching with no JPEG
intermediate. Segments and final output require signature, first `IHDR`, exact
dimensions, chunk/metadata, visual/privacy, and SHA-256 checks, and the delivery
record must disclose the segmented method.

The two unavailable-`jest-dom` matcher failures were already corrected during
Maintenance.3 with native `getAttribute` assertions, so Maintenance.4 made no
duplicate test change and added no `jest-dom`. Verification passed the exact lock
graph check, npm lockfile audit with zero vulnerabilities, WebExtension
typecheck, default-parallel 12-file / 69-test Vitest, production build, offline-
acceptance build, absence of `toHaveAttribute` from WebExtension sources, exact
three-path scope, and `git diff --check`. The unrelated 46-file frontend full
suite was **OMITTED — NOT PASSED** because this slice changes caller-side
governance only and touches no frontend code, tests, dependency, or configuration.

Clean `main` fast-forwarded `96ed872..f613401` without a merge commit and
first-pushed only `main`. Primary HEAD, local `main`, feature head,
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and GitHub connector
reconciled at material with the exact tree/parent/files/stats, ahead/behind 0/0,
and clean worktrees. A pre-implementation HTTPS authority read used the bounded
command-scoped Git recovery path after the command runner's Process-scoped proxy
path was unusable; persistent Windows User/Machine and Git proxy scopes remained
unchanged. Later pre-merge fetch/direct read, first push, and material read-back
succeeded through the ordinary native path. No repository, Windows, Git,
proxy-core, DNS, or Environment setting was persisted or modified. The ordinary
refresh immediately before the status push then failed once with an HTTPS
receive reset. In that command runner, generic and Git-specific Process proxy
variables, persistent Windows User/Machine proxy state, relevant Git proxy
configuration, and SSH overrides were all absent; DNS independently returned a
non-loopback GitHub address and Git reported no effective proxy endpoint. A
freshly rediscovered user-controlled loopback proxy core was validated against
the exact HTTPS remote and material `main`, then applied command-scoped only to
the already authorized status push and final Git reconciliation. Failed
transport evidence was excluded and no provider/live-source permission was
implied.

The compact status commit then fast-forwarded and second-pushed only `main`;
final native/direct/GitHub views reconcile at that status commit with ahead/
behind 0/0 and clean primary/status worktrees. No remote feature branch, pull
request, merge commit, force push, repository metadata/visibility/license, tag,
GitHub Release, or Release-metadata action occurred. Delivery was authorized,
but no executable tag or Release contract was part of this slice. The compact
pushed-status correction changes exactly this file and
`docs/history/milestone_history.md`; it intentionally does not self-record its
own final pushed SHA.

## Maintenance.3 — Portfolio Identity, Favicon, and Cross-Surface Brand Foundation

Maintenance.3 is delivered as a bounded frontend/WebExtension presentation and
repository-owned brand-asset slice. Material commit
`2485ba6fc7b82659987d65a70735568f065f1e98` (`feat: establish GMI brand
foundation`) has tree `574ccf4bb4a07dae9e1eda1e1a92c93f41beef93`, sole
parent `4e792e8bbc1d6316039cdfed58c1423f9bdffe14`, and exact 23-file /
465-insertion / 30-deletion scope: `AGENTS.md`, `docs/architecture.md`, the new
Maintenance.3 subject contract, the three current React screenshots,
`frontend/index.html`, `frontend/public/gmi-mark.svg`, `frontend/src/App.tsx`,
`frontend/src/App.test.tsx`, `frontend/src/styles/app-shell.module.css`,
`webextension/README.md`, `webextension/popup.html`, popup CSS, both source
manifests, `webextension/vite.config.ts`, the two owning extension tests, and the
four `webextension/icons/gmi-mark-{16,32,48,128}.png` files.

`Game Market Intelligence Agent` is the canonical full public name and `GMI` is
the approved short form. `frontend/public/gmi-mark.svg` is the sole canonical
vector source for the three-node source -> fact -> claim mark; it is 440 bytes
with SHA-256 `849ecb5b87c7712256c4e9fd885ba37bd0350f5809e0ef8caa752f8188c5c680`.
The installed Chrome renderer produced one repository-external transparent
500-by-500 master from that SVG, and Windows built-in GDI+ `SourceCopy` plus
high-quality bicubic resampling produced the exact manifest PNGs without a new
dependency or committed generator: 16 px / 641 bytes /
`9affbe0088663b9feb03ccc4fd391a0d6c1b584a6d765cf0d893c95ee5c89e34`;
32 px / 1,200 bytes /
`7f63737ff5c85812735e07a78944faca941fc0364029d3ad18a579eb40d71c96`;
48 px / 1,770 bytes /
`a2a4d69ce66f7e9870196cc04b55ff0d3eeda83a9bb3c14fc3585714728f98d7`;
and 128 px / 4,730 bytes /
`b394c6173f5212458187b33c5c3f7efb2579c6f0b134829e1e652260226ae593`.
All four have exact PNG signature/IHDR dimensions, no text/private metadata, and
retain the three-node chain under individual visual inspection.

React now uses the exact SVG for its favicon and decorative 48/42-pixel header
mark while the full text `h1` remains the accessible name. The mark has empty alt
text, `aria-hidden`, no link/action, and no keyboard tab stop. Title, slogan,
trust copy, health, navigation, focus, request, state, history, and storage
behavior remain intact. Both Manifest V3 packages remain version `0.1.0`, retain
only `activeTab` plus `scripting` and the optional exact local GMI origin, share
one exact top-level/action icon map, and package all four PNGs. Their names are
`GMI — Steam Page Handoff` and `GMI — Steam Page Handoff — Offline Acceptance
Harness`; the popup adds the decorative 48-pixel mark and full brand label while
retaining the workflow `h1`, IDs, explicit Send behavior, live status, and
production/acceptance isolation. No new motion, transition, keyframe, external
resource, permission, dependency, or behavior was added.

The refreshed current screenshots are true PNGs: provider-neutral research route,
1,440 by 1,600 / 196,675 bytes /
`bb94e39bcbd79f41543b2eb219008a194a5463cf7083f79fc5a270a2cb232772`;
profile and Steam result families, 1,440 by 1,600 / 183,503 bytes /
`e8b7a802bf12332e11135411330b59d52cf6dee5f144b156d70fdeff1b6e9f46`;
and structured review decision workflow, 1,920 by 1,440 / 737,720 bytes /
`98d10bab4d4cbe5dfad875703554258d0b667f8d0be6b4dd1866f0d6cd85a248`.
A generic screenshot surface returned JPEG-signature bytes for a `.png` target;
those bytes were detected, excluded, and removed. Final evidence used same-tab
CDP native-PNG capture with bounded segmented capture/DPR calibration where the
Windows compositor repeated a large single frame. Signature, IHDR, dimensions,
standard metadata chunks, hashes, visual content, overflow, and privacy were
checked; no private data or local path appears in the delivered pixels or PNG
metadata.

Verification passed Ruff format/lint over 283 files, strict mypy over 179 source
files, clean and seven-variable-hostile 1,720-test full offline pytest runs,
frontend typecheck, the default-parallel 46-file / 810-test Vitest suite in
710.24 seconds, and the 607-module production build. The WebExtension passed
typecheck, its 12-file / 69-test Vitest suite, and exact production plus offline-
acceptance builds. Test-first presentation regressions failed only for the new
missing foundation and passed after implementation. Built title/favicon and both
package inventories passed; package/lockfiles, Environment, backend, frontend
API/data/state/report modules, extension capture/bridge/background/core/adapters,
schemas, field order, provider/source/prompt/model/budget/call/store/retention
contracts, and tags/Releases remain unchanged. Inventory remains exactly 23
FastAPI method/path operations and 22 health capabilities.

Synthetic loopback browser acceptance passed 320, 390, 640, 768, 1,024, 1,280,
and 1,440 CSS-pixel layouts with intact full title/mark, favicon, Advanced/focus
round trips, health wrapping, and zero page overflow. User-established real Chrome
200% reported zoom 2, DPR 2.5, and equal 760-pixel client/scroll widths; keyboard
Search, combined report, tabs, evidence-inspector focus return, backend details,
and browser-local Blob download activation passed with stable URL/history and
only expected local requests. Both final unpacked extension packages displayed
distinguishable names and the non-generic mark; popup open remained action-free,
its focus/layout passed, a wrong AppID failed closed, and one corrected explicit
offline Send completed through the local synthetic handoff. No live provider or
private browser state participated.

Clean local `main` fast-forwarded `4e792e8..2485ba6` without a merge commit and
first-pushed only `main`. Primary HEAD, local `main`, feature head,
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and GitHub connector
reconciled at material with exact tree/parent/files/stats, ahead/behind 0/0, and
clean worktrees. The HTTPS command runner exposed an invalid Process-scoped
loopback proxy path; persistent Windows User/Machine and Git proxy scopes remained
unchanged, the SSH override was irrelevant to HTTPS, and DNS resolved
independently. One read-only-rediscovered, exact-remote/ref-validated user-owned
loopback proxy core was used only through command-scoped native Git fetch/direct-
read/push/reconciliation. No repository, Windows, Git, proxy-core, DNS, or
Environment setting was persisted or modified; failed transport attempts were
excluded, read-back was repeated, and no provider/live-source permission was
implied. The compact status commit then fast-forwarded and second-pushed only
`main`; final native/direct/GitHub views reconcile at that status commit with
ahead/behind 0/0 and clean primary/status worktrees.

Native Windows Save As/filesystem completion and live-provider acceptance remain
**OMITTED — NOT PASSED**. The validated repository-external task root and exact
4179/5173/8011 task servers were removed. No remote feature branch, pull request,
merge commit, force push, repository metadata/visibility/license, tag, GitHub
Release, or Release-metadata action occurred, and Release preparation was not
started. The compact pushed-status correction changes exactly this file and
`docs/history/milestone_history.md`; it intentionally does not self-record its
own final pushed SHA.

## Phase 6G-G11C.2 — Combined-Report Outer Markdown Hostile-Text Escaping Hardening

G11C.2 is delivered as a backend-only runtime/export-safety hardening slice with
narrow current-authority alignment. Material commit
`f0933562586516ee0501b8896ebf6d02c4549465` (`fix: escape G11C outer Markdown
text`) has tree `14aed98f9beb5e205806ec7ad44d20799eab44dd`, sole parent
`3b3ffce3a4f2c93ce7639c94472a2c552637c968`, and exact five-file /
429-insertion / 23-deletion scope: `AGENTS.md` (+8/-1),
`docs/architecture.md` (+9/-2), the new G11C.2 subject contract (+134/-0), the
G11C API/export module (+92/-20), and its owning integration test (+186/-0).

The authoritative baseline reproduced the defect offline: hostile typed data
preserved valid JSON but failed the intended outer-structure assertion because
the prior wrapper exposed a different heading/table shape and fixed single-
backtick spans. `_render_outer_markdown` remains the sole owner. It now performs
single-line normalization, table-cell character-reference escaping, and balanced
inline-code spans with fences longer than internal backtick runs. Public JSON
receives the original typed values without any escaping-helper call. Only the
G11C-owned prefix is escaped; the existing `.strip()` result of the inner
automatic-report Markdown is appended byte-for-byte and the completed output has
exactly one final LF. Source acquisition, comparison, identity, fact/claim/report
semantics, combined and lawful one-source-partial publication, schemas, providers,
prompts, budgets, two-call `store=False` path, and current-response-only/no-history
behavior remain unchanged.

The hostile regression covers pipes, backslashes, one- through five-backtick
runs, forged headings/lists/quotes, emphasis, links/images, raw HTML, autolinks,
ampersands, CRLF/lone CR/lone LF, edge spaces/backticks, multiple canonical values,
and a hostile locator. It proves exact JSON-original/Markdown-escaped behavior,
static structure, balanced spans, ordinary-safe one-backtick compatibility, inner-
report preservation, no carriage return, and the final-LF contract. Verification
passed Ruff format and lint over 282 files, strict mypy over 179 source files, the
32-test owning integration file, the 77-test focused matrix, and both clean and
seven-variable-hostile 1,720-test full offline pytest runs. Frontend unchanged
checks passed typecheck, default-parallel 46-file/809-test Vitest, and the 607-
module build. WebExtension unchanged checks passed typecheck, 12-file/64-test
Vitest, production build, and acceptance build. Exact inventory remains 23 FastAPI
method/path operations and 22 health capabilities; public schema hashes, request/
response order, source/provider/prompt/preset/call bounds, analysis schema `3c.3`,
samples/fixtures, manifests/locks, Environment, frontend/WebExtension trees,
screenshot assets, and the original G11C/G11C.1 contracts remained byte-stable.
The validated repository-external test root was removed exactly after verification.

Browser functional acceptance, real Chrome 200%, native Windows Save As/filesystem
completion, screenshot refresh, and live-provider gates were **OMITTED — NOT PASSED**.
No live provider request or credential/private-state read occurred. The clean
local-only feature branch was created exactly from the expected pushed authority;
material fast-forwarded and first-pushed only `main` as `3b3ffce..f093356` with no
merge commit or force push. Primary HEAD, local `main`, `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, and GitHub connector then reconciled at the
material SHA with ahead/behind 0/0 and clean worktrees.

An ordinary HTTPS direct read failed through an invalid Process-scoped loopback
proxy path and was excluded. The HTTPS-relevant generic and Git-specific Process
proxy variables were present, no relevant Git proxy configuration or persistent
User/Machine proxy state existed, the SSH override was irrelevant to the HTTPS
remote, and DNS resolved independently. A read-only-rediscovered, exact-remote/ref-
validated user-controlled loopback proxy core was used for command-scoped direct
reads. Native fetches and the first approved push succeeded on the ordinary
authorized surface. The second ordinary push failed with a connection reset; an
exact direct read proved that remote `main` still held the material commit, and the
second push plus final fetch/direct reconciliation then succeeded through command-
scoped recovery only. No repository, Windows, Git, Clash/Mihomo, DNS, or Environment
setting was persisted or modified. Native, direct, and GitHub read-back was
repeated; failed attempts were excluded, and no provider/live-source permission
was implied. No pull request, remote feature branch, tag, GitHub Release, or
Release-metadata action occurred. This separately authorized factual correction
changes only this file and `docs/history/milestone_history.md`; it intentionally
does not record its own final pushed SHA.

## Maintenance.2 — Current-Authority Reconciliation and Public README Information-Architecture Correction

Maintenance.2 is completed, statically verified, fast-forwarded, and pushed as a
docs-only current-authority reconciliation and public information-architecture
correction. Material commit `96c04acdb7cbebe430374dc1864f9d2bae39de72`
(`docs: reconcile current authority and README`) has tree
`51ec38cca009fb3d4c4d050459a28bcf3f28cf8e`, sole parent
`e7dc5a7daaca6eabcf44055a6da1ba0b3d05d41b`, and exact five-file scope:
`AGENTS.md` (+73/-83), `README.md` (+425/-1226), `docs/architecture.md`
(+31/-29), `docs/demo_walkthrough.md` (+57/-55), and
`docs/project-positioning.md` (+9/-8), for 595 insertions and 1,401 deletions.
README was rebuilt as the public product entrance and reduced from 82,607 bytes /
1,328 lines to 25,175 bytes / 527 lines, a reduction of 57,432 bytes and 801
lines.

Current authority now consistently says that ordinary React Search sends one
provider-neutral aggregate request rather than independently fanning out to IGDB
and Wikidata. One explicit provider-neutral selected identity owns current report
eligibility and dispatches the existing G4 IGDB-only, G11B Wikidata-only, or G11C
combined profile operation. An exact-IGDB-member selection may separately bind
Steam; the G10B Steam-backed player-feedback result remains a separate result
family and implies no Wikidata participation. Advanced tools has exactly six
current cards: Game identity diagnostics, Exact-ID IGDB compatibility, Manual
research, Custom analysis, Saved analysis records, and Examples and technical
demos. Manual research is the secondary analyst-supplied preparation route for
Custom Analysis, while E5/G7.1 provider-specific ownership remains historical
delivery-time truth.

The always-visible ordinary-form `Search & metadata language` control remains
fixed to English (`en`) and Simplified Chinese (`zh-Hans`) and affects only
identity/profile metadata. Interface and report language remain English, and
Steam bilingual sampling is independent. README retains the exact 23 FastAPI
operations, 22 health capabilities, current-analysis public schema `3c.3`, and
automatic-report `src-*` -> `fact-*` -> `claim-*` traceability. Five-state
`available` status remains structural rather than a quality, completeness,
credibility, or freshness judgment; relationship trace does not independently
verify source truth, credibility, freshness, or provider-wide accuracy.
Automatic reports remain current-response-only with no history/reopen support.
Streamlit remains the credential-free reference surface, React the primary
product-evolution surface, and CLI the headless shared-service proof. Fixed
historical Release `v0.8 — Evidence-to-Decision Workflow` remains unchanged, and
current pushed `main` remains current product authority. This documentation
correction is not a runtime milestone.

Material verification was proportional Markdown/static verification. It passed
the exact five-file scope and complete diff review; `git diff --check`; strict
UTF-8 without BOM, LF/final-LF, zero trailing whitespace, unchanged modes, and
staged-tree/blob equality; heading, fence, and table consistency; all 63 relative
links and all seven image targets; required G11D/G11B/G11C/G10B contract paths and
screenshot paths; zero stale-current-language gates; historical/superseded
provider-specific wording classification; and private-path, secret, credential,
proxy-endpoint, and conflict-marker exclusion. Ruff/Python formatting and lint,
mypy, pytest, frontend typecheck, Vitest, frontend build, browser acceptance,
real Chrome 200%, WebExtension gates, and live-provider gates were **OMITTED — NOT PASSED**
because Maintenance.2 was a pure Markdown docs-only correction.

Fresh pre-delivery native, direct, and GitHub authority remained at
`e7dc5a7daaca6eabcf44055a6da1ba0b3d05d41b`. The existing local Maintenance.2
branch was safely reused because it was not checked out elsewhere at preflight,
pointed exactly to that starting `main`, and had neither a branch-only commit nor
a diff; no branch delete, reset, or force-move occurred. Material fast-forwarded
`e7dc5a7..96c04ac`, and the push advanced only `main` as
`e7dc5a7..96c04ac main -> main`, with no merge commit or force push. Final primary
HEAD, local `main`, `origin/main`, fresh `FETCH_HEAD`, direct remote `main`, GitHub
current `main`, and the local material branch all resolved to the material SHA;
ahead/behind was 0/0, both primary and maintenance worktrees were clean, and the
remote Maintenance.2 feature branch was absent. The first sandboxed native fetch
lacked permission to write shared `FETCH_HEAD`; the same approved native-Git read
succeeded on the authorized native execution surface. This was an execution-
surface/file-permission issue, not a network/proxy failure, and
no command-scoped proxy recovery was used. No pull request, tag, GitHub Release, or Release metadata
action occurred. This pushed-status correction changes only this file and
`docs/history/milestone_history.md`; it does not self-record its own final pushed
SHA.

## Phase 6G-G11D.2B — Primary Search Controls and Automatic-Report Readability Hardening

G11D.2B is implemented, verified, fast-forwarded, and first-pushed as a
frontend-led bounded runtime-hardening slice with narrow current-authority
documentation alignment and current-main screenshot refresh. It started from
pushed `main` `fa8681e9130533f03f63314ebe5c5f10e32fde1b` (`docs: record Codex
environment governance closure status`), tree
`f537975ba1d82a6e5c039c5d9f5304d09223a936`, sole parent
`11c0f13c2bca6cde1d02d3f6371128e850f2da6e`. The delivered G11D.2A material
`300a40924f25978d8af1d7eea4394bf434ddbf93` is the requested-language
prerequisite. Material commit `5e767401ed89a2ce22ce41fc87ca862297a61e16`
(`fix: improve primary search and report readability`) has tree
`82a4bfe8863bf98d1b0d8a8f6d220d9f58cc1d11`, that starting `main` as its sole
parent, and exact 17-file / 800-insertion / 166-deletion scope. Its subject
authority is the [G11D.2B contract](docs/phase_6g_g11d_2b_primary_search_controls_and_automatic_report_readability_hardening.md).

The ordinary primary route now presents one always-visible native
`Search & metadata language` select beside Game name on wide layouts and below it
on constrained layouts. Its exact options are English (`en`, default) and
`简体中文 (Simplified Chinese)` (`zh-Hans`); Platform, Region, and Release or
edition remain in Advanced search hints. The control selects preferred identity
labels and profile metadata only: the interface and generated reports remain
English, Steam review sampling remains fixed to English and Simplified Chinese, and the value is
not nationality, residence, region, market, or representativeness. Editing it
remains request-free, invalidates stale aggregate/selection/report state, and the
next explicit Search plus eligible Wikidata-only or combined dispatch carries the
exact selected/canonical aggregate-returned language.

Every automatic-report family now keeps its concise scope and critical limitation
visible while preserving secondary source, sampling, retention, provenance,
missing-dimension, no-fallback, and truth/credibility/freshness qualifications in
the native closed-by-default `Source, sampling, and retention details` disclosure.
Primary metadata shows Research object, actual nested
`report.source_records.length` as Sources collected, and Generated; Canonical
source, Report ID, Provider mode, and Provider calls remain under `Technical
report details`. Player-feedback coverage uses readable English and
Simplified-Chinese pair cards with explicit collected/source-unavailable status
and projected counts. All five non-scoring section-status categories, including
zeros, remain visible. The exact ordered twelve-section index reflows
three/two/one columns, while claims, evidence, tabs, focus round trips, downloads,
export bytes, and current-response-only semantics remain unchanged.

Final candidate verification passed Ruff format/lint over 280 files, strict mypy
over 179 sources, 573 focused Python tests, and clean plus seven-variable-hostile
1,719-test full pytest runs. Frontend typecheck, 77 focused tests,
default-parallel 46-file/809-test Vitest, and the 607-module build passed;
unchanged WebExtension typecheck, 12-file/64-test Vitest, production build, and
acceptance build passed. Exact inventory remained 23 FastAPI method/path
operations and 22 health capabilities. Public/current-analysis and
automatic-report schemas, backend APIs, request fields, sources, providers,
report core, prompts/budgets, persistence/history, packages/locks, Environment,
AGENTS, and WebExtension production behavior remained unchanged.

Responsive loopback-only Chrome acceptance passed at 320, 390, 640, 768, 1024,
1280, and 1440 CSS px without overflow or overlap and with the exact section-index
reflow. The user manually established and visibly confirmed real Chrome page zoom
at exactly 200%; the coding agent then observed authoritative zoom `2` and verified
reflow, request-free keyboard language invalidation, combined-report readability,
tabs, index/back and inspector focus, download activation, clean page console,
unchanged URL, and request-free downloads without changing that zoom. The same
automated browser acceptance outside the manual zoom step proved exact `zh-Hans`
Search and combined request bodies. Native Windows Save As/filesystem completion
was omitted as allowed; automated tests own exact filenames, MIME types, bytes,
and URL revocation. No live IGDB/Twitch, Wikidata, Steam, or OpenAI request and no
credential, `.env`, Cookie, session, account, payment, user MHTML, or
private-browser read occurred.

The refreshed synthetic-only PNGs are
`docs/assets/current/react-provider-neutral-research-route.png` (1425 × 1583,
991928 bytes, SHA-256
`3b2ce255c6c8a7358d183ebfbabecef24600c4eae309f410654b569dc6ebc93b`) and
`docs/assets/current/react-profile-and-steam-result-families.png` (1425 × 1583,
946647 bytes, SHA-256
`29436689d911c33e6e75d8e1e0297dad3e4489fbc85d6fc14fe8a7d599a31f5a`). PNG
signature/dimensions/metadata/privacy checks passed.

Automatic Codex Environment Setup had already supplied the exact worktree
completion marker, worktree-local Python 3.13 interpreter/editable metadata/direct
URL, and both Node dependency trees; live authority probes passed with no
cross-worktree import. No `pip install`, `npm ci`, manual hydration, Environment
change, or persistent npm/proxy change occurred. One validated GUID-scoped
repository-external temporary root held test/cache/browser artifacts and was
deleted exactly after verification; task-owned loopback services were stopped and
their ports released.

The clean primary `main` fast-forwarded without a merge commit and first-pushed
only material as `fa8681e..5e76740`. Fresh `HEAD`, `FETCH_HEAD`, local `main`,
fetched `origin/main`, direct remote `main`, and GitHub connector read-back aligned
at material with ahead/behind zero/zero. An initial HTTPS native-Git authority read
failed at the ordinary transport layer; allowlisted diagnosis found generic and
Git-specific Process proxy signals unset, no relevant Git proxy configuration or
SSH override, unchanged persistent Windows/Git scopes, and independent DNS
resolution. One read-only-discovered, exact-remote/ref-validated user-controlled
loopback proxy-core candidate was used command-scoped only for the already-approved
Git read/fetch recovery. Later material fetch/read/push succeeded ordinarily.
Invalid failed attempts were excluded; no repository, Windows, Git, proxy
application, DNS, Environment, provider, browser, npm, or transport persistence
occurred, and no live-source permission was implied.

The G11D.2B feature branch remains local-only and absent remotely. Preserved
stopped G11D.2 and G11D.2A worktrees remained clean and unmodified. No pull
request,
merge commit, tag, Release, or Release metadata was created or changed; eight tag
refs and latest Release `v0.8 — Evidence-to-Decision Workflow` remain unchanged.
This compact status correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

## Maintenance.1 — Codex Environment Governance and Delivery-Record Closure

Maintenance.1 is implemented, verified, fast-forwarded, and first-pushed from
starting `main` `21a584ea8b7223c0f909d1048038383cec4c5f35`, tree
`b11ccde6c77d35e5277a814a2fea95d5c98ec6bf`, sole parent
`546f70343b0522351f4fa0ba8f21ea6266f57d8c`. Material commit
`11c0f13c2bca6cde1d02d3f6371128e850f2da6e` (`docs: close Codex
environment governance gaps`) has tree
`9d0774abde500aefd0551abd8b95055aac6c3e11`, that starting `main` as its sole
parent, and exact two-file / 315-insertion / 44-deletion scope:

- `AGENTS.md` now makes automatic Codex Environment Setup the normal exclusive
  owner of worktree-local Python, frontend, and WebExtension dependency
  preparation. Ordinary slices cannot repair missing dependencies with manual
  venv creation, pip installation, or frontend/WebExtension `npm ci`; missing or
  unhealthy unproven Setup state is an Environment blocker. A separately approved
  Environment-maintenance slice or explicit one-task user recovery remains the
  only manual exception, and never proves automatic Setup or client dispatch.
- The stable HTTPS native-Git recovery rule now activates for an already approved
  Git action after an ordinary transport failure without a second user
  confirmation. Every affected task must rerun allowlisted diagnosis, rediscover
  an unambiguous loopback proxy-core candidate, and validate it with the exact
  command-scoped `ls-remote` before Git-only fetch/read/push/reconciliation use.
  It cannot persist an endpoint or mutate Windows, Git, repository,
  Clash/Mihomo, DNS, TUN, PAC, `NO_PROXY`, Environment, or transport settings,
  and it cannot be reused for npm, pip, browsers, providers, live sources, other
  repositories, or unrelated network access.
- The new [maintenance subject record](docs/maintenance_codex_environment_setup_atomicity_and_self_healing_hardening.md)
  records the full Setup/Cleanup contract, evidence classification, historical
  task-specific npm hydration, stable Git recovery boundary, and immutable
  delivery deviation without changing the Environment blob.

The record corrects the preceding maintenance's evidence classification. Existing,
repeated, missing-marker, Cleanup, and zero-state results were exact checked-in
Setup/Cleanup body exercises recorded by the pushed status; shared mutex and
atomic marker design are statically confirmed. Actual fresh task-start automatic
Setup and actual task-end automatic Cleanup were not independently verified.
Created client tasks exposed neither the expected project/lifecycle binding nor
the dependency/marker artifacts. Exact-body evidence must not be described as
client automatic-dispatch evidence, and the record does not promote an
unpreserved standalone concurrency run into a passed gate.

The approved original delivery design intended
`e676ad7f96ecc83df2912c5edc6a57d4e0bc0420` to remain a local-only validation
commit followed by independent material-branch blob transfer. Actual pushed
history instead contains that commit directly after starting
`fd8492922106b6a898599f8541c84431ee81ab8a`, then corrective
`546f70343b0522351f4fa0ba8f21ea6266f57d8c`, then status
`21a584ea8b7223c0f909d1048038383cec4c5f35`. Maintenance.1 records that
deviation and does not rewrite history.

Static verification passed required/stale phrase gates, complete and staged diff
review, staged-tree equality, Markdown headings/fences/table/three relative links,
UTF-8 without BOM, LF/final LF, trailing-whitespace, private-path/endpoint,
file-mode, and `git diff --check` checks. Environment blob
`218bbeac5b4525f2074235a835d9bdb6791a4efd`, `pyproject.toml`, all manifests and
lockfiles, application/runtime/source/test trees, exact 23-operation contract,
and exact 22-capability assertions remained byte-identical. Python, React,
WebExtension, browser, real-Chrome 200%, and live-provider gates were omitted—not
passed—for this governance/documentation-only correction.

The clean primary `main` fast-forwarded without a merge commit and first-pushed
only material as `21a584e..11c0f13`. Ordinary native HTTPS fetch/read/push
succeeded without recovery. Fresh `HEAD`, `FETCH_HEAD`, local `main`, fetched
`origin/main`, direct remote `main`, and GitHub connector read-back aligned at
material with ahead/behind zero/zero. The correction branch remains local-only
and absent remotely; no pull request, tag, Release, or Release metadata was
created or changed. This compact status correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

## Maintenance — Codex Environment Lifecycle Atomicity and Self-Healing Hardening

This maintenance is implemented, verified, fast-forwarded, and first-pushed from
starting pushed `main` `fd8492922106b6a898599f8541c84431ee81ab8a`, tree
`192e0c6292216eac86a5b1e460c4056ebe750dbd`. Primary commit
`e676ad7f96ecc83df2912c5edc6a57d4e0bc0420` (`chore: validate Codex
environment lifecycle hardening`) has tree
`6faa19e3dbf78f7d2791a87e510a495934c627e1` and the starting baseline as its
sole parent. Corrective commit `546f70343b0522351f4fa0ba8f21ea6266f57d8c`
(`fix: accept virtual environment root in authority probe`) has tree
`a96b6887c22e7f46cb1beca1e70748542b4401f7` and the primary commit as its sole
parent. Combined scope is exactly one `.codex/environments/environment.toml`
file / 795 insertions / 34 deletions.

Windows Setup now resolves and verifies the exact Git worktree, serializes
Setup/Cleanup per normalized root, records package-manifest and lockfile hashes,
and accepts only Python 3.12 or 3.13 from a non-worktree base interpreter. It
validates the worktree-local executable, virtual-environment metadata and root,
editable distribution root, package import roots, pip health, and both Node
workspaces. An incomplete or mismatched environment is rebuilt; the completion
marker is invalidated before work and atomically published only after both
lockfile-fixed installs and final authority/invariant probes succeed. Cleanup
uses the same mutex and removes only its exact allowlisted worktree descendants.
The corrective commit permits the virtual-environment root itself where Python
reports `sys.prefix`, while retaining strict descendant checks for its metadata
and site-packages.

TOML and all eight embedded PowerShell programs parsed successfully. The pushed
status recorded exact checked-in body exercises for existing-environment Setup,
repeated idempotent Setup with a stable marker payload, missing-marker Python
self-healing, Cleanup with all ten owned paths absent, and a fresh zero-state
Setup restoring Python, frontend, WebExtension, and the atomic marker. Those
results are not independent evidence of actual task-start or task-end client
dispatch; both automatic client lifecycle surfaces remained unverified. All runs
left tracked files clean and all five package/lock hashes unchanged. Final-tree
quality gates passed Ruff
format/lint over 279 files, strict mypy over 179 sources, and 1,719 pytest tests;
frontend typecheck, default-parallel 46-file / 793-test Vitest, and the 607-module
production build; and WebExtension typecheck, 12-file / 64-test Vitest,
production build, and acceptance build. The existing frontend chunk-size and
test-client deprecation warnings remain informational.

The clean primary `main` fast-forwarded without a merge commit and first-pushed
the actual immutable Environment ancestry as `fd84929..546f703`. Although the
delivery design intended `e676ad7` to remain a local-only validation commit, it
was pushed as the direct parent of `546f703`; Maintenance.1 records this deviation
without rewriting history. Ordinary native HTTPS fetch
and push succeeded without recovery. Fresh `HEAD`, `FETCH_HEAD`, fetched
`origin/main`, direct remote `main`, and GitHub connector read-back aligned at
material with ahead/behind zero/zero. No runtime, API, schema, provider,
analyzer, evidence, persistence, frontend, or WebExtension production behavior
changed. Browser, real-Chrome 200%, and live-provider gates were omitted—not
passed because this is execution-environment maintenance. No credential or
`.env` access occurred. No remote feature branch, pull request, tag, Release, or
Release metadata was created or changed. This compact correction changes only
this file and `docs/history/milestone_history.md`; its own final pushed SHA is
intentionally not self-recorded.

## Phase 6G-G11D.2A — Cross-Operation Requested-Language Canonicalization Alignment

G11D.2A is implemented, verified, fast-forwarded, and first-pushed from starting
pushed `main` `fb25390113dc622523cea1e7d9d300d7ce945ac6`, tree
`89d37e241f852b4508c877662e4765464d50b1a8`, sole parent
`980a06791b63c795ef865c9fa3b471755ff8d55d`. Material commit
`300a40924f25978d8af1d7eea4394bf434ddbf93` (`fix: align selected report
language canonicalization`) has tree
`2b7360ab0fbefaee3ada59af8f9ad55d13a2f55d`, the starting baseline as its sole
parent, and exact 9-file / 454-insertion / 12-deletion scope. Its subject authority
is the [G11D.2A contract](docs/phase_6g_g11d_2a_cross_operation_requested_language_canonicalization_alignment.md).

The baseline synthetic reproduction proved that provider-neutral aggregate
identity accepted and retained exact canonical `zh-Hans` while both existing
selected Wikidata-only and combined report requests rejected it. One shared
`validate_canonical_language_tag` helper now delegates syntax and casing to the
unchanged `normalize_language_tag`, accepts only exact canonical equality, returns
that value unchanged, and maps malformed or normalizable-but-non-canonical input
to a safe fail-closed error. G11B and G11C removed their independent lower-case-
only language rules and call that shared helper. Exact `zh-Hans` now crosses
aggregate selection into both requests and reaches Wikidata acquisition unchanged;
`zh-hans` remains rejected with zero source or model call. Aggregate user-input
normalization remains unchanged.

Final-tree verification passed Ruff format/lint over 279 files, strict mypy over
179 sources, 360 focused tests, and clean plus seven-variable-hostile 1,719-test
full pytest runs. Frontend and WebExtension dependencies were task-specifically
lockfile-hydrated without manifest or lockfile change; this was not automatic
Setup evidence and grants no standing ordinary-slice recovery permission.
Unchanged frontend typecheck,
default-parallel 46-file / 793-test Vitest, and 607-module build passed.
Two outer-wait interruptions left precisely attributable frontend Vitest trees;
each tree was cleaned, zero matching residue was proved, and the identical
canonical command ultimately passed with only a larger
repository-external wait. Unchanged WebExtension typecheck, 12-file / 64-test
Vitest, production build, and acceptance build passed. Exact 23-operation /
22-capability inventory, request-field order, public automatic-report hashes,
current-analysis `3c.3` hash, samples, fixtures, prompts, budgets, source
signatures, frontend/WebExtension production trees, packages, locks, and
Environment remained unchanged. Markdown/static/privacy checks and exact
repository-external temp cleanup passed.

Browser functional, responsive, real Chrome 200%, screenshot, and native-download
gates were omitted—not passed because frontend/browser production behavior is
unchanged. Live Wikidata, IGDB/Twitch, Steam, OpenAI, and real-game gates were
omitted—not passed; no live provider request, credential, or `.env` access occurred.

The clean primary `main` fast-forwarded without a merge commit and first-pushed only
material as `fb25390..300a409`. The initial ordinary native HTTPS fetch failed with
a connection reset and was excluded from successful authority evidence. Read-only
diagnosis found no Process/User/Machine generic or Git-specific proxy state, no Git
proxy configuration, no SSH override, and successful DNS resolution. Under explicit
user authorization, a read-only loopback listener query identified a user-controlled
proxy-core candidate; one exact command-scoped `ls-remote` validated it, and only
required native Git fetch/read/push commands used it. No repository, Windows, Git,
proxy application, DNS, Environment, npm, browser, provider, or persistent setting
was changed. Fresh local, fetched, `FETCH_HEAD`, direct-remote, and GitHub read-back
aligned at material with ahead/behind zero/zero. The 2A feature branch remains
local-only; the stopped clean G11D.2 frontend branch remains unchanged at the
starting baseline. No remote feature branch, pull request, tag, Release, or Release
metadata was created or changed; eight tag refs remain and the latest published
Release remains `v0.8 — Evidence-to-Decision Workflow`.

At G11D.2A delivery, G11D.2B remained unimplemented and required regeneration
from the then-new pushed `main`; that delivery-time fact remains historical. G11D.2B
is now delivered from the later authoritative baseline and recorded above. The
stopped earlier attempt's old baseline was not reused. This compact correction
changes only this file and `docs/history/milestone_history.md`; its own final
pushed SHA is intentionally not self-recorded.

## Phase 6G-G11D.1 — Primary-Shell Trust Copy, Current-Authority Reconciliation, and Header Layout Correction

G11D.1 is implemented, verified, fast-forwarded, and first-pushed from starting
pushed `main` `3771b082212da88c0c552d8dddd3beb85079d9c7`. Material commit
`980a06791b63c795ef865c9fa3b471755ff8d55d` (`feat: correct Phase
6G-G11D.1 primary shell authority`) has tree
`e574a4e91e931f2f7bf1378c5867072202cc3dae`, the starting baseline as its sole
parent, and exact 17-file / 507-insertion / 353-deletion scope. Its repository-
owned authority is the [G11D.1 contract](docs/phase_6g_g11d_1_primary_shell_trust_copy_authority_and_header_layout_correction.md).

The React header now states the current provider-neutral route truth: one selected
game can dispatch its supported IGDB-only, Wikidata-only, or combined profile, and
only a selection with an exact IGDB member may separately bind Steam for the
bounded English/Simplified-Chinese player-feedback report. The profile action and
result remain compatible with the separate Steam family. A shrinkable two-column
header grid, earlier single-column reflow, header-local non-wrapping Advanced action,
and bounded health-detail wrapping remove narrow/zoom overlap without global button
or navigation behavior changes. Current authority prose and two synthetic-loopback
PNG screenshots now match G11D; historical delivery-time and fixed Release evidence
remain unchanged. Inventory remains exactly 23 method/path operations and 22 health
capabilities.

Verification passed Ruff format/lint, strict mypy over 179 sources, 55 focused plus
two exact inventory pytest tests, clean and seven-variable-hostile 1,641-test full
pytest runs, frontend typecheck / 14 focused tests / default-parallel 46-file and
793-test Vitest / 607-module build, and unchanged WebExtension typecheck / 12-file
and 64-test Vitest / production and acceptance builds. A task-specific
lockfile-fixed WebExtension `npm ci` restored the otherwise absent isolated-
worktree dependencies; package manifests and lockfiles remained byte-unchanged.
That manual historical recovery was not automatic Setup evidence and grants no
standing ordinary-slice hydration permission; after Maintenance.1, normal
dependency preparation is owned by automatic Codex Environment Setup.
Markdown, link, table, Mermaid, encoding, privacy, PNG, mode, and exact scope checks
passed. Fake-only Chrome acceptance covered the provider-neutral Search/Select and
IGDB/Wikidata/combined/partial profile paths, separate Steam binding/result,
selection-versus-binding invalidation, ordinary-failure continuity, six Advanced
cards, focus-managed evidence, exact downloads, clean console, and loopback-only
network. Exact 320/390/640/1024/1280/1440 CSS-pixel checks found no root overflow,
header overlap, or Advanced-label wrapping; the user set and confirmed real Chrome
page zoom at exactly 200% and the same acceptance passed there.

The clean primary `main` fast-forwarded without a merge commit and first-pushed only
material as `3771b08..980a067`. Fresh native fetch, `FETCH_HEAD`, local `main`,
`origin/main`, direct remote `main`, and GitHub commit/tree/parent/file read-back
aligned at material with ahead/behind zero/zero. Initial native Git attempts failed
through an unreachable command-runner Process proxy path and were excluded. Under
explicit user authorization, a read-only loopback listener query identified a
user-controlled candidate, one exact command-scoped `ls-remote` validated it, and
only required HTTPS Git fetch/read/push commands used it. Windows User/Machine, Git,
repository, proxy application, DNS, Environment, and provider settings remain
unchanged. The feature branch is local-only; no pull request, tag, GitHub Release,
or Release-metadata action occurred. This compact correction changes only this file
and `docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded.

## Phase 6G-G11D — Provider-Neutral Primary-Route Cutover and Steam-Binding Continuity

G11D is implemented, verified, fast-forwarded, and first-pushed from starting
pushed `main` `21777ff325c09699586767d89cead59471ea1a2c`. Material commit
`463a80a52526991a5f6f9e93df1917c0405cd209` (`feat: cut over
provider-neutral primary research route`) has tree
`996b079626b61086196e2fd90847904181241c04` and the starting baseline as its
sole parent. Its repository-owned execution authority is
[the G11D contract](docs/phase_6g_g11d_provider_neutral_primary_route_cutover_and_steam_binding_continuity_contract.md).

The ordinary `Research a game` route now owns one aggregate request, one unified
result set, and one volatile provider-neutral selection. It dispatches only the
existing G4 IGDB-only, G11B Wikidata-only, or G11C combined profile operation.
Selections with an exact IGDB member may separately create one volatile Steam
compatibility binding for the existing G10B report; Wikidata-only selections
remain Steam-ineligible. Profile-source identity mismatch invalidates the whole
selection, Steam identity mismatch invalidates only that binding, and ordinary
failures preserve compatible current-response results.

Advanced Game identity diagnostics are read-only. Exact-ID IGDB compatibility
remains an isolated provider-specific tool. Manual research accepts only an
explicit title and local scope revision. The API remains exactly twenty-three
operations and twenty-two health capabilities; public report schemas, provider
queries, source/report core behavior, persistence/history, and WebExtension
production code are unchanged. Material commit and push/reconciliation facts are
recorded in that contract and the milestone history. The clean primary `main`
fast-forwarded without a merge commit and first-pushed only material as
`21777ff..463a80a`; fresh native fetch, `FETCH_HEAD`, local `main`,
`origin/main`, direct remote `main`, and GitHub commit read-back aligned at the
material commit with ahead/behind zero/zero. The feature branch remains
local-only and no pull request, tag, GitHub Release, or Release metadata was
created. This compact pushed-status correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded.

Baseline used to prepare Phase 5A-A4:
`1d6ee8b43936f2eff61e289a5098eba414d23d11` (`docs: record Windows Vitest worker contract push status`)

Latest verification-contract implementation:
`f746a11cadc5542d66ca13b4fc17e7b35e058817` (Tooling Maintenance —
Vitest 4.1.10 Migration and Default-Parallel Windows Test Execution)

Material v0.7 preparation implementation:
`49bd123b2d952b0e3ea1d5f966edec1720560f31` (Phase 4C-D5 — v0.7 Release Preparation)

Phase 5A-A4 test-only prerequisite:
`fbb04010ceb7562cb2fc39b25b995da968ba001c` (`test: stabilize frontend full-suite timing`)

Phase 5C-C1 material implementation first pushed on `main`:
`98a815a7aa07ee0136932ac3b5a75386c2960013` (`feat: add Manual Intake saved browser draft`)

Phase 5C-C1 pushed-status baseline:
`c0c6c33b91e81c435415c13bea9863c9bac5a81f` (`docs: record Phase 5C-C1 push status`)

Phase 5C-C1 sole-parent baseline:
`b25c4b8d3da86952f348fcc9bb5597207d9414f9` (`docs: record Phase 5C-C0.1 push status`)

Last pushed runtime compatibility implementation:
`358cf9fbc8c91bd4831ba226d71383d01e80f926` (`fix: harden IGDB nested
collection compatibility`; Phase 6C-C1.4 — Bounded IGDB Nested-Collection
Compatibility Hardening) has sole parent
`2740d1ef4aff48e721b57ae75d0223424af2ff36`, exact tree
`49ece315022633741b443de5c1a1060e2d1cf7ba`, and exact ten-file /
509-insertion / 37-deletion scope. It was fast-forward merged to `main` and first-
pushed as `2740d1e..358cf9f`; native Git, direct-remote, and GitHub connector
read-back aligned at that delivery.

### Phase 6G-G0 — Game-Name-to-Automatic-Research-Report North-Star Rebaseline

Phase 6G-G0 completed with **Outcome 1 — Rebaseline the future product north
star around automatic, evidence-backed game research reports** as a `docs-only /
planning-only / product-and-architecture decision formalization` at material commit
`168b184743d48a5896d076edb776c18f17e8ec5d` (`docs: rebaseline automatic
research report north star`), with sole parent
`4bc68b47ed193b03c15b79995f9326f7b6a36415`, tree
`426afadc827b9f96bede3f8ecd90d53e6ec81d80`, and exact one-Markdown-file /
786-insertion / 0-deletion scope. Its canonical authority is the
[G0 north-star rebaseline](docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md).

G0 selects the future default journey **Select game → Generate report → Inspect
evidence → Download/reopen → optionally refine**. It plans controlled source
families, generalized `src-*` → `fact-*` → `claim-*` traceability, bounded LLM
fact extraction and report synthesis with optional relevance assistance,
deterministic validation and analysis ownership, and latest-five automatic public
report history. B0 remains historical authority for its guided-autonomy
decomposition, review checkpoints, original identity-first rationale, baseline,
and time-scoped boundaries.

G0 remains the planning authority for the future product journey beyond the
bounded offline foundation. G1 implements the first separately approved runtime
slice over checked-in synthetic packets without adding an API operation or UI.
G2 later exposes only that checked-in foundation through two example-only
operations and one current-response React destination. G4 now adds the separately
approved exact-ID IGDB game-profile report run as the sole sixteenth operation.
Additional source families, automatic-report history, public schema `3c.3`, the
current analysis path, `cmp-*` / `fb-*` evidence, Streamlit, Project Records, D1,
privacy, and retention contracts remain unchanged.

### Phase 6G-G0.1 — Automatic Research Report North-Star Public Authority Alignment

Phase 6G-G0.1 completed the bounded `docs-only / public-authority alignment /
planning-authority reconciliation / post-G0 documentation closure`. Material
commit `dc4c405a58bc48d4d120809fdb34267b65bb666f` (`docs: align automatic
report north star authority`) has sole parent
`168b184743d48a5896d076edb776c18f17e8ec5d`, tree
`a069a4646f5fa4dfa0355a611be1b715e8e5616e`, and exact nine-Markdown-file /
319-insertion / 144-deletion scope.

The material alignment preserved the canonical G0 document unchanged, made G0
the current future-product planning authority across stable/public/architecture/
positioning/demo/index/handoff/history surfaces, retained B0 with a conspicuous
historical-authority notice, and kept G1 selected and eligible for separate
approval but unapproved and unimplemented. The current shipped runtime remains
separate from the future automatic-report direction.

Complete diff and scope review, heading hierarchy, balanced code fences, Markdown
table integrity, relative-link resolution, strict UTF-8 without BOM, LF and final
LF, trailing-whitespace, unchanged file modes, added-line secret/private-path,
current-versus-future contradiction, staged-tree, cached-diff, and
`git diff --check` gates passed. The staged tree was
`a069a4646f5fa4dfa0355a611be1b715e8e5616e`. The G0 canonical blob remained
`858ce1eebac106941a02c329ddc177ca56e440c0`; the sample report and the E5,
analyst decision brief, and decision continuity contracts remained unchanged.
Runtime, Python, frontend, browser, and provider gates were omitted—not passed,
because this was a pure documentation alignment slice.

Clean primary `main` fast-forwarded `168b184..dc4c405` without a merge commit and
first-pushed only `main`. Local `main`, fetched `origin/main`, direct remote, and
GitHub connector read-back aligned at `dc4c405a58bc48d4d120809fdb34267b65bb666f`;
the connector confirmed the one-commit comparison and all nine per-file
statistics. The feature branch remains local-only and unpushed. This compact
status correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own pushed SHA is intentionally resolved
after the second push rather than self-recorded. No runtime, API, schema,
provider, analyzer, evidence, storage, privacy, retention, PR, tag, or GitHub
Release action occurred.

### Phase 6G-G1.0.1 — Manual Intake Test-Cost Stabilization

Phase 6G-G1.0 stopped without staging, commit, merge, or push after its required
default-parallel frontend gate reached 33/34 files and 645/646 tests: the combined
same-title reassociation and Cancel-focus scenario exceeded its existing 30-second
budget at approximately 33.3 seconds. Its separate local worktree still contains
the uncommitted repository-wide strict-mypy zero-error restoration and remains
unshipped.

G1.0.1 selected **Result A — Baseline instability or unsafe cost margin
confirmed**. Clean-baseline diagnostics reproduced timeout pressure across the
same and adjacent large Manual Intake integration scenarios under default
parallelism, while read-only comparison found no G1.0 runtime-executed change that
explained the cost. The original combined scenario was split into two real-UI
tests: one for same-title reassociation and handoff state, and one for Cancel focus,
dialog disclosure, and zero storage/network side effects. All original 16 semantic
contracts remain covered, no assertion was removed or weakened, and Workspace test
count increased from 86 to 87.

After further default-parallel runs exposed the same machine-sensitive margin in
unchanged Manual Intake find, sorting, blocker-navigation, workspace, and Steam
News lifecycle scenarios, the user explicitly expanded the test-only scope and
authorized a weaker-machine timeout allowance. Material commit
`f709e24df3cc116ca6615d1b6a5b525545f53566` (`test: stabilize Manual Intake
parallel suite`) has sole parent `5cb60c323aa4d0216d5813b11b7c84abe6b575d1`,
tree `89fdf9b4343937ea13c24ff0fbf0fb2196811794`, and exact five-test-file /
308-insertion / 122-deletion scope. Exact role/name queries are now cached per
render and scoped to their semantic sections in the measured hotspots. The five
historically timing-sensitive integration describes use a 60-second per-test
budget; retry, workers, pool, file parallelism, isolation, dependencies, global
test configuration, production code, and test assertions remain unchanged.

Verification passed frontend typecheck, one default-parallel 34-file / 647-test
suite in 582.80 seconds, the 606-module production build, 736/736 pytest tests,
the 3/3 exact-thirteen-route gate, and static/cached-tree integrity checks. The
strict-mypy before/after diagnostic sets were ordered-identical at 71 errors in
20 files across 90 sources with zero set delta; this inherited main debt was not
passed here. Browser functional acceptance, real Chrome 200%, visual reflow, and
native picker/download gates were omitted—not passed because production/UI
behavior did not change.

Clean primary `main` fast-forwarded `5cb60c3..f709e24` without a merge commit and
first-pushed only `main`. Native Git, direct remote, GitHub connector commit
read-back, and the connector's one-commit five-file comparison aligned. The G1
worktree remained exactly 12 tracked / 27 untracked at diff SHA-256
`64328c39ebb8c30daf8f9a80a1f39c4b699170b3c9f143ab4cac805eef3a3aa1`; the G1.0
worktree remained exactly 22 tracked / 0 untracked at diff SHA-256
`316e21718deedb9d6671f48187881453c2b0f368cfd0752eb1f60d2efde05362`. Both
before/after preservation manifests were byte-identical. G1 and G1.0 remain
uncommitted and unshipped. This compact correction changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own pushed SHA
is intentionally resolved after the second push rather than self-recorded. No
PR, tag, or GitHub Release was created or changed.

### Phase 6G-G1.0 — Repository-Wide Strict Mypy Baseline Restoration

The original G1.0 worktree stopped without staging, commit, merge, or push when
its required default-parallel frontend gate exposed the timing blocker later
closed by G1.0.1. The approved continuation started from pushed `main` at
`8e85e77f9703bc8f450f2bbb333fe7ab651699eb`, retained G1.0.1 unchanged, and
migrated the original G1.0 type-restoration diff through a read-only full-index
patch after proving zero changed-path overlap. The migration patch SHA-256 was
`11db5c45c7b6f8c5c4fd8a4c9549cf042335ff49d48013ff79ab90ae821ded3d`.

Material commit `18f02243440d05f596919819dbe26e13f477dbc2` (`fix: restore
repository-wide strict mypy baseline`) has sole parent
`8e85e77f9703bc8f450f2bbb333fe7ab651699eb`, tree
`4865b1ca745cc98a18bdf7b6f6932bdcbca214b0`, and exact 22-file /
177-insertion / 101-deletion scope: twenty Python test files, `AGENTS.md`, and
`.codex/environments/environment.toml`. It restored the repository-wide strict
mypy baseline from 71 errors in 20 test files to zero errors across 90 checked
sources, added no `type: ignore`, exclusion, skip, xfail, retry, timeout, worker,
production-code, dependency, `pyproject.toml`, frontend, report, or schema change,
and changed the Environment Python Quality Action only from `mypy src` to
`mypy src tests`.

Verification passed Ruff, repository-wide strict mypy, 595 focused pytest tests,
736/736 full pytest tests, the 3/3 exact-thirteen-route gate, 436 targeted
schema/provider/identity/source/persistence/privacy/CLI contract tests, and an
offline mock Hades CLI smoke at schema `3c.3` with no persistence. Frontend
typecheck passed; the one explicitly authorized default-parallel full Vitest run
passed 34/34 files and 647/647 tests in 529.15 seconds; and the 606-module build
passed with only the existing chunk-size advisory. The five G1.0.1 Manual Intake
60-second suite budgets remained unchanged, with no new timeout or Vitest config
override. Browser functional acceptance, real Chrome 200%, visual reflow, and
native picker/download gates were omitted—not passed because production and UI
behavior did not change.

The detached material-commit validation worktree initially lacked an automatic
environment, so delivery stopped before merge or push. After the user explicitly
authorized environment installation or reuse, an independent validation `.venv`
was created from the continuation interpreter and the existing declared dev
dependencies were installed without changing or upgrading repository dependency
declarations. Its interpreter, imports, editable metadata, and site-packages
resolved only to the detached validation worktree. The exact committed Environment
Python Quality Action body then passed Ruff, `mypy src tests` with zero errors,
and 736/736 pytest tests. This was user-authorized manual environment preparation
and exact-body verification, not an automatic Setup or Environment UI claim.

Clean primary `main` fast-forwarded `8e85e77..18f0224` without a merge commit and
first-pushed only `main`. Native Git, direct remote, GitHub connector commit
read-back, the connector's one-commit 22-file comparison, and key governance/config
file read-back aligned. The G1 worktree remained 12 tracked / 27 untracked at
diff SHA-256 `64328c39ebb8c30daf8f9a80a1f39c4b699170b3c9f143ab4cac805eef3a3aa1`;
the original G1.0 source worktree remained 22 tracked / 0 untracked at diff
SHA-256 `316e21718deedb9d6671f48187881453c2b0f368cfd0752eb1f60d2efde05362`.
Their before/after preservation manifests remained byte-identical. The original
G1.0 source is a preserved historical local source worktree superseded by this
continuation; it was not merged directly or modified. G1 remains uncommitted,
unshipped, and separately instruction-gated.

This compact correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own pushed SHA is intentionally resolved
after the second push rather than self-recorded. Exactly thirteen operations,
public schema `3c.3`, provider/analyzer/evidence, React/Streamlit, persistence,
privacy, and retention boundaries remain unchanged. No remote feature branch,
pull request, tag, or GitHub Release was created or changed.

### Phase 6G-G1 — Generalized Evidence and LLM-Synthesized Automatic Report Foundation MVP

G1 implements a separate offline automatic-report foundation over the checked-in
`synthetic-foundation` source packet. The default CLI proof is
`python -m game_market_intel.cli research-report list` followed by
`python -m game_market_intel.cli research-report run synthetic-foundation` with
explicit Markdown and JSON output paths. Outputs are current-run files only; G1
does not create report history, Project Records, a storage root, or persistence.

The pipeline strictly validates the bounded packet, assigns deterministic
`game-*`, `src-*`, `fact-*`, and `claim-*` identifiers, validates claim → fact →
source relationships, derives one-to-five primary top findings without another
model call, and renders exactly twelve fixed-status sections. It publishes the
independent `automatic_research_report_v1` / `general_game_report_v1` JSON
contract and deterministic Markdown without full source bodies, provider payloads,
credentials, local paths, or hidden reasoning. Existing schema `3c.3`,
`AnalysisResult`, `AnalysisExport`, Markdown, `evidence_audit`, and
`source_register` remain unchanged.

The default fixture extractor and synthesizer are deterministic, offline, and
read neither network nor environment. Optional OpenAI adapters use only the
independent `GMI_RESEARCH_REPORT_PROVIDER` and
`GMI_RESEARCH_REPORT_OPENAI_MODEL` settings, strict Responses parsing, versioned
prompts, `store=False`, no tools, no retry or fallback, at most one extraction
and one synthesis call, and no synthesis after extraction failure. Synthesis sees
validated facts and safe source records rather than raw source bodies. All tests
use fixtures or injected fake clients; no live provider call occurred.

G1 is not game-name-to-live-research functionality. It adds no live identity
reuse, Store/Reviews/News promotion, crawler, web search, URL fetch, arbitrary
packet upload, API route, React/Streamlit report UI, background job, report
history, latest-five retention, regeneration workflow, PDF, deployment, auth, or
multi-user behavior. Browser functional acceptance, real Chrome 200%, visual
reflow, and native picker/download gates were omitted—not passed because G1 adds
no browser interface.

Verification passed Ruff format/lint, repository-wide strict `mypy src tests`
with zero errors across 111 sources, 207 focused and 806 full offline pytest
tests, the exact thirteen-operation and schema `3c.3` gates, offline CLI list/run
smokes, frontend typecheck, one explicitly authorized default-parallel 34-file /
647-test Vitest run in 462.69 seconds, and the 606-module build. The successful
frontend retry changed only the outer command wait limit after the first attempt
was terminated by a 120-second orchestration timeout; no Vitest timeout, retry,
worker, pool, parallelism, isolation, test, dependency, or configuration changed.

Material commit `807cac31a23d19aae5405d59512549b58255a06c` (`feat: add
automatic research report foundation`) has sole parent
`bd3ae9a61204b285863a404a0c486ef709de19f4`, tree
`dacc5cd76662d8456e4d69a42fe89b02c8881b52`, and exact 41-file / 5,531-
insertion / 156-deletion scope. The preserved original G1 source had HEAD
`5cb60c323aa4d0216d5813b11b7c84abe6b575d1`, 12 tracked changes, 27
untracked files, and tracked diff SHA-256
`64328c39ebb8c30daf8f9a80a1f39c4b699170b3c9f143ab4cac805eef3a3aa1`.
Its full-index patch SHA-256 was
`6f44bd8d9e0f943c3cfc21982b18ceb8c29073b25b8dfb7e3075114cbab81fe4`;
`AGENTS.md` was the sole changed-path overlap, ordinary patch check and three-way
application both passed without conflict, and all 27 source files were migrated
individually with matching hashes. The source worktree remained unmodified; its
external before/after preservation manifests were byte-identical at SHA-256
`5fdcd840bb9f2a69eacd2b61c6ecd39c78e72d1d82c7769cea7df6da815c4c39`.

The continuation environment initially had no `.venv`; after explicit user
authorization, an independent editable environment and existing declared
dependencies were installed without changing dependency declarations. Interpreter,
editable metadata, imports, and site-packages resolved to the continuation only.
This was manual authorized preparation, not an automatic Setup claim.

Clean primary `main` fast-forwarded `bd3ae9a..807cac3` without a merge commit and
first-pushed only `main`. Native Git, fetched `origin/main`, direct remote, GitHub
commit read-back, and the connector's exact one-commit 41-file comparison aligned.
This compact status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own pushed SHA is intentionally resolved
after the second push rather than self-recorded. The continuation feature branch
remains local-only, the remote feature branch remains absent, and no PR, tag, or
GitHub Release was created.

### Phase 6G-G1.1 — Automatic-Report Primary-Claim Synthesis Contract Alignment Hardening

G1.1 is completed backend-only runtime hardening of the shared optional OpenAI
automatic-report synthesizer contract. The defect input was a selected exact-ID
report that failed the existing publication invariant because the provider returned
no compliant report-wide primary-claim set. Deterministic offline reproductions
separately proved that zero and six primary claims reached the authoritative
citation validation and failed closed. This is a shared G1 synthesis-instruction
mismatch, not an IGDB identity, taxonomy, source, query, fields, transport, or
credential-lifecycle defect, and it is not provider acceptance or a G4 checkpoint
rerun.

The bounded correction adds and loads
`openai-research-report-synthesizer-v2`, retains the byte-identical v1 prompt as a
historical versioned asset, and describes the existing report-wide 1–5 primary /
all-remaining-supporting invariant on the internal structured-output boundary.
Python remains authoritative: zero and six fail with a count-only
`citation_validation` message, one and five publish successfully, and no code
promotes, demotes, truncates, reorders, or rewrites claim importance. The shared G1
and selected G4 paths each retain one extraction, one synthesis, zero retries, zero
fallback, and fail-closed publication.

Material-tree verification passed 197 focused pytest tests; Ruff format/lint over
177 files; strict `mypy src tests` over 119 sources; clean and hostile-synthetic
full pytest at 898/898 each with the one existing Starlette/httpx deprecation
warning; scrubbed fixture-default CLI list/run with exactly twelve sections and
valid claim/fact/source audit; exact sixteen-operation and schema/version assertions;
frontend typecheck; one canonical default-parallel 38-file / 714-test Vitest run;
the 611-module frontend build with only the existing chunk-size advisory; and
encoding, prompt-resource, v1-byte-preservation, fixture/sample, scope, and diff
checks. After the exact-tree fast-forward, the merged tree again passed its
worktree-local interpreter preflight, 197 focused tests, Ruff, strict mypy over 119
sources, clean 898/898 pytest, hostile-synthetic 898/898 pytest with provider-variable
cleanup, exact route/prompt/schema gates, diff checks, and clean status. Frontend
results were reused only after proving frontend, dependency, and configuration tree
identity. Browser gates were omitted—not passed because no frontend/browser contract
changed and offline backend/API regressions plus the unchanged frontend suite covered
the affected boundary. Live-provider gates were omitted—not passed; no Twitch, IGDB,
OpenAI, Wikidata, credential, `.env`, raw-provider, or repository-external checkpoint
data was read or called.

Public `automatic_research_report_v1`, `general_game_report_v1`, and current-
analysis `3c.3` schemas; exactly twelve ordered sections; IDs, citations, top
findings, API paths/envelopes and sixteen-operation inventory; fixture/default CLI;
G4 source lifecycle; frontend; dependencies/configuration; persistence, privacy,
and retention remain unchanged. G4 remains experimental, D1 remains Valid Fail,
C1 remains experimental/optional, A1 remains non-evidence, G4.2.2 remains Fail,
G4.2.3.1 remains invalid and outside accepted authority, and G5 remains withdrawn
and unexecuted.

Material commit `aa834636e2ee6b057a582d9fc851c3bcfe1dec73` (`fix: align
automatic report primary claims`) has sole parent
`2fa4587bc8e1633286e7cb34eaa81e9621306d75`, tree
`29b8f42d8f8f68235b696cf6975dcdc9f100d917`, and exact 13-file /
492-insertion / 38-deletion scope. Clean primary `main` fast-forwarded
`2fa4587..aa83463` without a merge commit, and the first push advanced only
`main`. Local main, fetched `origin/main`, direct remote main, GitHub commit and
one-commit / 13-file comparison, and key v1/v2 prompt and production blobs aligned.
The feature branch remains local-only and unpushed, and the remote feature branch
remains absent.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. No pull
request, tag, or GitHub Release was created or changed.

### Phase 6G-G1.2 — Automatic-Report Section-Status Synthesis Contract Alignment Hardening

G1.2 is backend-only runtime hardening of the shared optional OpenAI
automatic-report section-status synthesis contract. A manual real-provider
diagnostic supplied structural defect input only: fact extraction succeeded, the
three-primary output already satisfied G1.1, but synthesis returned `available`
sections with a null summary or no claims. The root cause is that the shared G1
prompt and provider parsing shape did not fully express the existing cross-field
section-status contract. It is not an IGDB source, query, fields, transport,
taxonomy, token, identity, primary-count, fact-extraction, frontend, credential,
model-access, or provider-quality defect. No real request, response, provider ID,
source/fact/claim ID, prose, prompt log, or dashboard artifact is retained.

The bounded correction adds
`openai-research-report-synthesizer-v3` while preserving the v1 and v2 prompt
bytes. A provider-only status-discriminated schema keeps the root as an object and
the sections array at exactly twelve: `available` requires a nonempty summary and
one to 48 claims; the four existing unavailable statuses require a nonempty
limitation and exactly zero claims while accepting a null or supported summary.
Successful provider-only parsing is explicitly converted into the unchanged
`ReportSynthesisContent`. Pydantic structured-output rejection now uses the safe,
stage-specific message `The OpenAI report-synthesis output did not satisfy the
required structured contract.` while retaining `provider_execution`, HTTP 502,
the existing envelope, and no validation detail. Existing public/Python
`ReportSectionDraft`, `ReportSection`, synthesis, primary-count, fact-reference,
classification, duplicate, citation, and publication validators remain
authoritative; no status, summary, limitation, claim, or importance is repaired or
rewritten after the provider response.

Material-tree offline verification passed 287 focused tests; Ruff format/lint over
177 files; strict `mypy src tests` over 119 source files; clean and hostile-
synthetic full pytest at 918/918 each with the one existing Starlette/httpx
deprecation warning; schema inspection with a two-branch, no-extra-properties
provider root and unchanged public schema hashes; scrubbed fixture-default CLI
list/run with twelve sections, 12 claims, 16 facts, six sources, valid reference
audit, final LF, zero provider calls, and no history; frontend typecheck; one
default-parallel 38-file / 714-test Vitest run; and the 611-module frontend build
with only the existing chunk-size advisory. Exact nine-path scope, UTF-8/LF/final-
LF/no-trailing-whitespace, Markdown heading/fence/table/link, secret/private-path,
prompt-resource, v1/v2 byte, fixture/sample blob, zero-diff boundary, route,
schema/version, `store=False`, and `git diff --check` gates also passed. The first
sandboxed Vitest attempt
ended before collection with `spawn EPERM`; the identical command then completed
outside the sandbox without changing the test contract. Browser acceptance, real
Chrome 200%, and native picker/download-dialog gates were omitted—not passed
because no frontend/browser contract changed and offline backend/API regressions
plus the unchanged frontend suite covered the affected boundary. Live-provider
gates were omitted—not passed; no Twitch, IGDB, OpenAI, Wikidata, credential,
`.env`, real diagnostic payload, or repository-external checkpoint data was read
or called during implementation or verification.

Production remains `store=False` with one extraction, one synthesis, zero retry or
fallback, and fail-closed publication. Public `automatic_research_report_v1`,
`general_game_report_v1`, and current-analysis `3c.3` schemas; exactly twelve
sections and the existing status enum; IDs, citations, top findings, API envelopes
and exactly sixteen operations; fixture/sample bytes; G4 source lifecycle;
frontend production; dependencies/configuration; persistence, privacy, and
retention remain unchanged. G4 remains experimental, D1 remains Valid Fail, C1
remains experimental/optional, A1 remains non-evidence, G4.2.2 remains Fail,
G4.2.3.1 remains invalid and outside accepted authority, and G5 remains withdrawn
and unexecuted.

Material commit `0d9acde60f3df4a5976456040ff1ba3783cbe346` (`fix: align
automatic report section status`) has sole parent
`3183bab92dc7d2751e03c683abc7a15d5a6d2d73`, tree
`94a4a53a1c05f3018bc6e7e787c08611ecd33134`, and exact nine-file /
773-insertion / 54-deletion scope. The new v3 prompt is mode `100644`; every
material path is one of the approved production, test, or subject-document paths.

Clean primary `main` fast-forwarded `3183bab..0d9acde` without a merge commit.
The exact merged tree again passed its worktree-local interpreter/editable-install
preflight, 287 focused tests, Ruff over 177 files, strict mypy over 119 sources,
clean 918/918 pytest, hostile-synthetic 918/918 pytest with seven-variable cleanup,
exact route/prompt/provider-schema/public-schema/`store=False` gates, seven
fixture/sample/prompt blob-parity checks, zero-diff boundary checks, `git diff
--check`, and clean current/primary status. The material-tree frontend typecheck,
38-file / 714-test Vitest, and 611-module build were reused only after proving
frontend, dependency, configuration, commit, and tree identity.

The first push advanced only `main`. Local `main`, fetched `origin/main`, direct
remote `main`, and GitHub all resolved to the material commit. GitHub connector
read-back confirmed the exact title, one-commit ancestry, ahead-one/behind-zero
comparison, nine files and per-file statistics, provider blob
`61a4dc318c267d9dc5d2763cc07c308b962d83e8`, and v3 prompt blob
`cb763bb138b4f2c346638a9b7ae6bf169c644674`. The remote feature branch remains
absent and the approved feature branch remains local-only and unpushed.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. No pull
request, tag, or GitHub Release was created or changed.

### Phase 6G-G1.2.1 — OpenAI Section-Union Structured-Schema Compatibility Correction

G1.2.1 is a backend-only runtime compatibility correction of the shared optional
OpenAI automatic-report synthesis schema. The exact G1.2 baseline remained an
object root with no root union, but its explicitly discriminated provider-only
section union generated one nested `oneOf` and one `discriminator` at
`sections.items`. The two branches referenced the available and unavailable
models; all object properties were required, every object rejected extra fields,
the sections array remained exactly twelve, and the existing branch literals and
summary/limitation/claim bounds were intact.

Current OpenAI Structured Outputs documentation lists `anyOf` in the supported
JSON Schema subset, requires an object rather than `anyOf` at the root, requires
all properties and `additionalProperties:false`, supports the retained array and
string bounds for the configured non-fine-tuned path, and does not list `oneOf` or
`discriminator` in the supported subset. An equivalent in-memory plain-union
candidate kept the object root and every branch constraint while replacing only
the nested composition with two-branch `anyOf`; schema-wide `oneOf` and
`discriminator` counts became zero. That proof made the bounded compatibility
correction eligible without changing timeout, retry, model, transport, or call
budget. It does not prove that schema rejection was the unique cause of the prior
manual 502: first-schema latency, 429, transient upstream 5xx, local connection
failure, stale process, and SDK-side preflight failure remain untested alternative
causes because this slice made no live request.

Production removes only the Pydantic `Annotated` discriminator from
`OpenAIReportSectionDraft`. Mutually exclusive status literals still select the
available or unavailable model, and the provider-only result is still explicitly
converted to the unchanged `ReportSynthesisContent`. The final schema has an
object root with no root union, three total `anyOf` occurrences—two existing
nullable fields plus the section union—two section branches, zero `oneOf`, zero
`discriminator`, zero unsupported composition keywords, zero required/additional-
properties violations, and the unchanged 12/12, summary, limitation, and claim
bounds. The v3 prompt and metadata, v1/v2 prompts, fact extractor, safe error
mapping, authoritative Python validators, and fail-closed publication are
unchanged; no post-hoc status, summary, limitation, claim, or importance rewrite
was added.

Material-tree offline verification passed 64 owning tests and a broader 133-test
focused contract suite; Ruff format/lint over 177 files; strict `mypy src tests`
over 119 source files; clean and hostile-synthetic full pytest at 923/923 each
with the one existing Starlette/httpx deprecation warning and seven-variable
cleanup; scrubbed fixture-default CLI list/run with zero provider calls, twelve
sections, complete audit, final LF, and no history; frontend typecheck; one
default-parallel 38-file / 714-test Vitest run; and the 611-module frontend build
with only the existing chunk-size advisory. The first sandboxed focused attempt
was invalidated by Windows denying pytest cleanup access to its external
`basetemp`; the approved widened run used a fresh verified child and passed. The
first strict-mypy attempt found one new test annotation defect, which was corrected
without changing runtime or weakening any gate before the clean zero-error rerun.

Console-only schema inspection confirmed the exact before/candidate/after keyword
counts without saving a raw schema artifact. Canonical public-schema hashes stayed
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` for
`AutomaticResearchReportExport` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc` for
`ReportSynthesisContent`; the exact sixteen-operation inventory and selected G4
operation remained present. Prompt, fixture/sample, route, source, frontend,
dependency/configuration, encoding/mode, secret/path, and complete-diff static
gates passed. Browser, real Chrome 200%, native picker/download, and live-provider
gates were omitted—not passed.

Production remains `store=False` with one extraction, one synthesis, zero retry,
zero fallback, no repair call, and no raw response retention. Public
`automatic_research_report_v1`, `general_game_report_v1`, and current-analysis
`3c.3` schemas; statuses, IDs, citations, top findings, fixtures/samples, API,
CLI, G4 source lifecycle, frontend, persistence, privacy, and retention remain
unchanged. No credential, `.env`, dashboard log, real diagnostic data, or live
Twitch, IGDB, OpenAI, Wikidata, or other provider call was used. The manual
observation is not provider acceptance. G4 remains experimental, D1 remains Valid
Fail, C1 remains experimental/optional, A1 remains non-evidence, G4.2.2 remains
Fail, G4.2.3.1 remains invalid and outside accepted authority, and G5 remains
withdrawn and unexecuted.

Material commit `ff0f08911e4e65b85046a94381f04f3147e7306a` (`fix: correct
OpenAI section union schema`) has sole parent
`69e1c90fcd621e19ee3c28bd4e06fa8d8d5b7697`, tree
`1bd9ce6f47f75f4a37761a5ecc69129590e458a6`, and exact eight-file /
504-insertion / 37-deletion scope. Every path is one of the approved production,
test, or subject-document paths.

Clean primary `main` fast-forwarded `69e1c90..ff0f089` without a merge commit.
The exact merged tree again passed its worktree-local interpreter/editable-install
preflight, 133 focused tests, Ruff over 177 files, strict mypy over 119 sources,
clean 923/923 pytest, hostile-synthetic 923/923 pytest with seven-variable cleanup,
exact schema/route/public-hash/prompt/fixture/sample/`store=False` gates, `git diff
--check`, clean feature/main status, and exact merged-temp cleanup. The material-
tree frontend typecheck, 38-file / 714-test Vitest, and 611-module build were reused
only after proving commit/tree, frontend, dependency, configuration, and
Environment identity.

The first push advanced only `main`. Local `main`, fetched `origin/main`, direct
remote `main`, and GitHub all resolved to the material commit. GitHub connector
read-back confirmed the exact title, ahead-one/behind-zero comparison, eight files
and per-file statistics, provider blob
`5cec428142af76e7f6ce582436bf9b85ded8ab00`, and unchanged v3 prompt blob
`cb763bb138b4f2c346638a9b7ae6bf169c644674`. The remote feature branch remains
absent and the approved feature branch remains local-only and unpushed.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. No pull
request, tag, or GitHub Release was created or changed.

### Phase 6G-G1.3 — Structurally Bounded Primary-Claim Selection Contract

G1.3 is a backend-only runtime hardening of the shared optional OpenAI automatic-
report synthesizer. The motivating manual observation was structural only: the v3
contract could produce one primary claim in each of six available sections and
therefore reach the unchanged authoritative Python validator with six primaries.
That observation is not provider acceptance, a G4 pass, or a retained diagnostic
artifact; no real game, provider ID, request, response, prose, source/fact/claim ID,
credential, log, or dashboard artifact is used or stored.

The current provider contract and prompt advance to
`openai-research-report-synthesizer-v4`. Provider-only claims carry one bounded,
patterned, current-call `claim_key` and no `importance`. A required top-level
`primary_claim_keys` tuple has structural `minItems:1` / `maxItems:5` bounds. The
provider still chooses the primary findings; Python validates report-wide claim-key
uniqueness, selector uniqueness, and exact key resolution, then projects selector
membership to the unchanged public `primary` / `supporting` field while traversing
sections and claims in their original order. Temporary keys are discarded before
public validation, trusted claim-ID generation, rendering, JSON, API, or export.
Python does not rank, reorder, truncate, demote, backfill, auto-select, repair, or
infer importance.

The provider schema keeps an object root, exactly twelve sections, the G1.2.1 plain
nested two-branch `anyOf`, all required properties, and
`additionalProperties:false`. It contains zero `oneOf`, discriminator,
`uniqueItems`, or unsupported composition keyword. Duplicate report claim keys,
duplicate selectors, unknown selectors, zero selectors, and six selectors all fail
closed through the sanitized `provider_execution` boundary; one and five selectors
succeed. The unchanged public `ReportSynthesisContent` and generic 1–5 validator
remain defensive authority for fixture and injected providers.

Material-tree offline verification passed 120 owning tests and 148 broader G2/CLI/
route/export compatibility tests; Ruff format/lint over 177 files; strict
`mypy src tests` over 119 source files; clean and hostile-synthetic full pytest at
956/956 each with the one existing Starlette/httpx deprecation warning and exact
seven-variable cleanup; scrubbed fixture-default CLI list/run with twelve sections,
twelve claims, four primaries, complete audit, zero provider calls, final LF, no
temporary-key leakage, and no history. Schema, route, public-hash, prompt-hash,
fixture/sample/source, `store=False`, call-budget, encoding/mode, secret/path,
Markdown, complete-diff, and temporary-key leakage static gates passed.

The first default-parallel frontend run exposed one unrelated existing cross-
workspace race test at 15.6 seconds while 713 other tests passed. Its isolated
execution passed in 4.29 seconds, proving full-suite scheduling contention rather
than a product failure. With explicit weaker-machine authorization, only that test
received the repository's existing 25-second per-test budget. No assertion, retry,
worker, pool, file parallelism, isolation, global timeout, production file,
dependency, or configuration changed. The exact test then passed in isolation and
the original default-parallel command passed 38/38 files and 714/714 tests in
698.35 seconds; frontend typecheck and the 611-module build also passed with only
the existing chunk-size advisory.

Production remains `store=False` with one extraction, one synthesis, zero retry,
zero fallback, zero repair, and no raw response retention. Exactly sixteen API
operations, public schemas/statuses/IDs/citations/top findings, section order,
fixtures/samples, G4 source lifecycle, CLI/API/frontend behavior, persistence,
privacy, and retention remain unchanged. Browser gates were omitted—not passed
because no frontend/browser contract changed and offline backend/API regressions
plus the unchanged frontend suite covered the affected boundary. Live-provider
gates were omitted—not passed; zero live or credential calls occurred. G4 remains
experimental, D1 remains Valid Fail, C1 remains experimental/optional, A1 remains
non-evidence, G4.2.2 remains Fail, G4.2.3.1 remains invalid and outside accepted
authority, and G5 remains withdrawn and unexecuted.

Material commit `83804bdb803018238b3f760ad64947940aebe859` (`fix: bound
automatic report primary selection`) has sole parent
`6e23fc87af8047b2d3833898af04b5663d6946b7`, tree
`64d89072eace478d38ecd1c381e1aeb107660539`, and exact ten-file /
772-insertion / 61-deletion scope. Its only frontend path is the explicitly
approved one-line test-local 25-second budget; frontend production, dependencies,
configuration, and Environment remain unchanged.

Clean primary `main` fast-forwarded `6e23fc8..83804bd` without a merge commit. The
exact merged tree passed its own interpreter/editable-install preflight; 136 owning
and public-contract focused tests; 214 CLI/G2/API/route compatibility tests; Ruff
format/lint; strict mypy over 119 source files; clean 956/956 pytest with three
dependency warnings; hostile-synthetic 956/956 pytest with the existing warning and
seven-variable cleanup; scrubbed CLI; provider/public schema and hash, prompt,
route, `store=False`, temporary-key leakage, parity, encoding/mode, secret/path,
diff, clean-status, and exact external-temp cleanup gates. The material-tree
frontend typecheck, 38-file / 714-test default-parallel Vitest, and 611-module build
were reused only after proving exact commit/tree and frontend production,
dependency, configuration, and Environment identity.

The first push advanced only `main`. Local `main`, fetched `origin/main`, direct
remote `main`, and GitHub resolved to the material commit. GitHub connector
read-back confirmed the exact title, ahead-one/behind-zero comparison, ten files
and per-file statistics, provider blob
`ad2dc2642f5894ef93e709978f35bfe439b570cf`, and v4 prompt blob
`e222d344c3082fbf16def5f09288269d17b5be4b`. The remote feature branch remains
absent and the approved feature branch remains local-only and unpushed.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. No pull
request, tag, or GitHub Release was created or changed.

### Phase 6G-G1.5 — Deterministic Claim-to-Fact and Grounded Section Narrative Runtime Hardening

G1.5 is a bounded backend runtime and current-response presentation hardening of
the shared G1 fixture/OpenAI automatic-report synthesis path. One private strict
`ReportSynthesisPlan` covers the eleven ordinary sections with provider-only
`claim_key` plus exactly one `fact_id` per planned claim and a bounded report-wide
primary selector. Provider output contains no public claim statement, title,
classification, importance, section summary, unavailable limitation, executive-
summary duplication, source ID, or source prose.

Registry-owned `ReportCoveragePlan` values distinguish the checked-in all-in-scope
packet from the selected IGDB one-source profile. A fixed fact-type-to-section
matrix, exact section order, uniqueness/relationship validation, and coverage
validation fail closed before publication. Shared deterministic Python copies the
exact validated fact statement and classification into every ordinary claim,
assigns fixed ordinal titles, maps primary membership without ranking or rewriting,
uses the first exact claim statement as an available-section summary, emits fixed
unavailable limitations, and duplicates only validated ordinary primaries into the
supporting executive summary. An `analysis_inference` remains supporting-only and
requires at least two distinct resolved source IDs. Fixture and OpenAI use this one
projector.

The optional OpenAI synthesizer advances to
`openai-research-report-synthesizer-v5`. Its synthesis call receives only the
validated structured-fact planning projection plus fixed coverage and plan
instructions; safe excerpts, source bodies, URLs, attribution/reuse prose, and
provider-authored public narrative are excluded. Production remains exactly one
extraction plus one synthesis call, `store=False`, and zero retry, repair, fallback,
truncation, silent promotion/demotion, or raw response retention.

The checked-in fixture migrates to
`data/research_reports/examples/synthetic_foundation/fixture_report_plan.json`
(SHA-256 `5a2cd3c8d0b0bed32b0b97afb51c519425d89e359c127a026ff00b8e43f60c40`).
Its six `src-*` IDs and sixteen `fact-*` IDs remain exact; sixteen deterministic
`claim-*` IDs, four Top-finding IDs, sixteen audit IDs, summaries, and Markdown/
JSON bytes migrate together. The v5 prompt SHA-256 is
`300a6ba2b34e4c96a92cdfec6cf04346e495384586b9f7ab7c11f7c8e3410d09`; the
sample Markdown SHA-256 is
`199e592a0651872fad0b801b1cef17fefbcb7447d71023a4f7d2de24ff535f7e`.
The exact G1.4 planning authority is checked in at
`docs/phase_6g_g1_4_claim_to_fact_section_summary_semantic_support_contract_planning.md`
with SHA-256 `7dc4d9262f9eb467df53e321135dd3fe0888ad3a9d9268b96ce9e3b29666ee09`.
Its nine Markdown hard-break pairs are retained byte-for-byte; all other cached and
committed diff-check scope is clean.

Material-tree verification passed 167 focused Python tests, Ruff format/lint over
122 Python files, strict mypy over 121 sources, clean and hostile-synthetic full
pytest at 966/966 with exact seven-variable cleanup, scrubbed zero-call CLI list/
run parity, exact schema/route/query/field/prompt/hash/store/call-budget/leakage/
static gates, frontend typecheck, 18 focused owning tests, one canonical default-
parallel 38-file / 714-test Vitest run in 784.91 seconds, and the 611-module build.
Post-merge exact-tree verification independently passed interpreter/import/editable
preflight; 146 owning Python tests; Ruff; strict mypy; clean and hostile 966/966
full pytest; scrubbed 12-section / 16-claim / 16-fact / 6-source / 16-audit /
4-Top-finding zero-call CLI with exact 25,643-byte Markdown and 64,758-byte JSON;
frontend typecheck and 18 owning tests; artifact/hash/static checks; and exact temp-
root cleanup. Material full-frontend, build, responsive, focus/navigation, and
browser results were reused only after proving exact HEAD/tree identity.

The frontend download contract proves exact fixture and selected-IGDB filenames,
MIME types, immediately revoked Blob URLs, and byte-for-byte current-response
Markdown/JSON contents. Actual browser download completion was not independently verified because neither available browser surface emitted a completion event or exposed a downloaded file. Under explicit user authorization for this slice, the substitute acceptance consisted of unchanged production download mechanics, successful real-browser activation of both download actions on both report paths, and exact filename, MIME-type, and Blob-byte equality tests.

The real-browser activation gate observed all four buttons enabled, unchanged URL,
zero network/navigation/DOM-storage mutation events, unchanged backend request logs,
and no console warning/error. Complete diff/source audit confirms that
`downloadText`, Blob creation/revocation, anchor click handling, filename/MIME
generation, and download-button lifecycle have zero production diff; the only
production frontend change is bounded evidence-trust wording. Responsive
320/390/640 and focus/navigation/inspector gates passed. Real Chrome 200% and
native Save As were not independently verified and are not claimed.

Public schema identities remain exact: automatic schema SHA-256
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671`, public
synthesis schema `664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`,
and current analysis `3c.3`
`94486b4aecef702b06b064e35e3b44171119c198c872dcb9a28fe587707bf1e5`.
Exactly sixteen API operations remain. G4 IGDB field and query hashes remain
`067045386a9b970d95a4edad6809573470bfebb6d291382e9d5267e5ef756af4` and
`c32302f761cb8596d73973655ad2016ea1fe00a788f03b99e161e88292d9f93b`.
Current analysis, G2/G4 current-response boundaries, persistence, privacy,
retention, and D1/C1/A1/G4/G5 authority outcomes remain unchanged.

Material commit `a2e2e6334356188b335dc6da9210aa1b71c0073e` (`fix:
deterministically ground automatic report narrative`) has sole parent
`61869abb23f56fdd13be055b1f533ade9f4e50d2`, tree
`01548456b68ecbc3ec4f2f62de3e9fe1e38b1aff`, and exact 32-file / 2,864-insertion /
1,056-deletion scope. Clean primary `main` fast-forwarded `61869ab..a2e2e63`
without a merge commit, and the first push advanced only `main`. Local `main`,
fetched `origin/main`, direct remote `main`, and GitHub latest-commit read-back
aligned at the material SHA. GitHub compare confirmed ahead one / behind zero and
all 32 per-file statistics. The approved feature branch remains local-only and
unpushed, and the remote feature branch remains absent.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. No pull
request, tag, or GitHub Release was created or changed. G1.5 strengthens claim-to-
fact semantic identity; it does not establish source truth, credibility, freshness,
provider-wide acceptance, human validation, a second source, history, or refinement.

### Phase 6G-G1.5.1 — Deterministic Section Allocation and Provider Fact-Selection Contract Correction

G1.5.1 is the approved backend-only correction after a synthetic manual diagnostic
showed that G1.5's second-stage provider could still omit ordinary facts, reuse a
generic profile fact across semantic sections, and independently recompute section
status. G1.5's exact fact-text projector and validators failed those invalid
relationships closed correctly. No raw diagnostic request, response, game, source
body, identifier, log, or retained live artifact enters the repository.

The extractor remains the sole model-owned source-to-fact semantic classification
boundary. Shared Python now builds the complete ordinary inventory before the
second call: every bounded publishable fact appears exactly once in validated tuple
order, validated `fact_type` maps through the fixed matrix to one lawful section,
and structural status comes from publishable facts, conflict-blocked relevant
facts, and registry/G4 coverage. The inventory must contain 1–43 ordinary facts and
at least one primary candidate before selection. Conflict-blocked facts do not
publish; two-source inference may publish only as supporting and is never a primary
candidate. `available` means only that one lawful publishable claim exists—not
completeness, adequacy, quality, credibility, freshness, representativeness, or
usefulness. Python does not reclassify statement/source prose, and the selector
cannot repair extractor omission or misclassification.

Fixture and OpenAI now share one flat strict `ReportFactSelectionPlan` whose sole
property is 1–5 `primary_fact_ids`. The second stage receives research object
identity/title/revision plus eligible candidates containing only fact ID,
deterministic section, subject, exact statement, observation/quotation-summary
classification, distinct-source count, and optional limitation. Source IDs/records/
bodies/excerpts/URLs, attribution/reuse prose, coverage, section contracts, public
claims, and report structure are absent. Duplicate, unknown, malformed, or
ineligible IDs fail closed; order is membership-only. Python publishes the full
inventory with exact fact text/classification, fixed ordinal titles, first-claim
summaries, fixed unavailable limitations, and supporting executive duplicates.
Production remains one extraction plus one primary-selection call, `store=False`,
zero retry/repair/fallback, and no third call.

OpenAI advances to `report_synthesizer_v6.txt` /
`openai-research-report-synthesizer-v6` (prompt SHA-256
`8a6ddef0de208458016b4afa8c8b3d1c3c9ff97eca1bc21356dc84f2d9d375cf`);
v1–v5 are byte-identical to pushed G1.5. Fixture metadata advances to
`checked-in-primary-fact-selection-fixture-v3` /
`fixture-primary-fact-selector-v3`, and the new fixture SHA-256 is
`7a31e0881b9c7c8e301a29f82238a306517364af36d31a49b1ddcd0573e221ec`.
The flat provider schema SHA-256 is
`b1465a5c9ba02b187aaf68773429d946b98740904d9b8f024fda5646fa94e081`.
The sample changes only those two metadata strings and has SHA-256
`1d93c9f915a2cd4770eebc92309470c7a4e10b92d05912342105349254b12c58`;
substantive content and all six source, sixteen fact, sixteen claim, four Top-
finding, and sixteen audit IDs remain exact.

Public schema hashes remain exact: automatic export
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671`, public
synthesis `664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`, and
current-analysis `3c.3`
`94486b4aecef702b06b064e35e3b44171119c198c872dcb9a28fe587707bf1e5`.
Exactly sixteen API operations remain. G4 field/query hashes remain
`067045386a9b970d95a4edad6809573470bfebb6d291382e9d5267e5ef756af4` and
`c32302f761cb8596d73973655ad2016ea1fe00a788f03b99e161e88292d9f93b`.
The G1.4 planning authority remains byte-identical at
`7dc4d9262f9eb467df53e321135dd3fe0888ad3a9d9268b96ce9e3b29666ee09`.

Material-tree verification passed 107 owning backend tests; Ruff format/lint over
180 Python files; strict mypy over 121 sources; clean and exact seven-variable
hostile full pytest at 966/966 with two/one dependency warnings; scrubbed zero-call
CLI with 12 sections, 12 ordinary claims, 16 facts, 16 total claims, four Top
findings, exact Markdown/JSON equality and final LF; schema/route/query/prompt/
fixture/sample/leakage/static gates; frontend typecheck; canonical default-parallel
38-file / 714-test Vitest; and the 611-module production build with only the existing
chunk-size advisory. An earlier pre-final clean full attempt was terminated only by the outer
120-second orchestration wait and produced no test failure; its fresh-basetemp rerun
passed without changing test, worker, pool, retry, or project timeout settings.
Browser functional/reflow/real-200%/actual-download/native-Save-As acceptance is
omitted—not passed—because frontend production and interaction contracts have zero
diff and the existing React suite passed. That material-tree verification used no
credential or live provider.

During post-merge verification, an initially unsanitized CLI smoke inherited an
existing OpenAI research-report configuration from the primary-worktree process and
completed exactly two provider calls. This violated the slice's no-live-call gate;
work stopped before the first push. The generated current-response files and their
entire slice-owned external temporary root were deleted exactly. No credential value
was read, displayed, or retained, and no raw request, response, or live-derived
artifact entered the repository. After the user explicitly authorized recording the
event and continuing, a fresh external root removed all seven provider/credential
variables and set only the supported checked-in-fixture value
`GMI_RESEARCH_REPORT_PROVIDER=mock`. The rerun reported `provider=mock`,
`mode=offline`, and `provider_call_count=0`; it restored the exact 12 sections, six
sources, 16 facts, 12 ordinary and 16 total claims, four Top findings, 16 audits,
expected IDs, Markdown/JSON equality, final LF, and zero internal-selection leakage.
The fresh root was then deleted exactly.

Material commit `f4edbd03e786b6b85ad2bfa06a410af657953f2a` (`fix:
deterministically allocate automatic report facts`) has sole parent
`c336d2e80fccbcc6d30783782387fcbdfe64c2c2`, tree
`c9eb0f4b1506472cfca82623ff9505e4284838c6`, and exact 25-file / 1,269-insertion /
1,381-deletion scope. Clean primary `main` fast-forwarded without a merge commit and
the first push advanced only `main`. Local `main`, fetched `origin/main`, direct
remote `main`, and GitHub read-back aligned at the material SHA; GitHub compare
reported ahead one / behind zero with all 25 per-file statistics. Post-merge
verification passed interpreter/editable-install preflight, 107 focused tests, Ruff
format/lint, strict mypy over 121 sources, clean and seven-variable hostile full
pytest at 966/966, and the corrected explicit offline CLI gate. The first sandboxed
focused attempt completed the test body but ended on external-temp cleanup
`WinError 5`; its unchanged fresh external rerun passed 107/107. No test, worker,
pool, retry, timeout, dependency, configuration, or Environment setting changed.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. The approved
feature branch remains local-only and unpushed, and the remote feature branch remains
absent. No pull request, tag, or GitHub Release was created or changed. G4 remains
experimental; D1/C1/A1/G4/G5 authority, one-source/current-response limits,
persistence, privacy, retention, history, and refinement remain unchanged.

### Phase 6G-G1.5.1 Docs-only Stable Authority Alignment

The G1.5.1 runtime was already shipped. This docs-only stable-governance correction
removed only the remaining stale G1.5 report-plan wording from `AGENTS.md`'s durable
G1 automatic-report boundary. The corrected rule records extraction as the sole
model-owned source-to-fact semantic classification boundary, deterministic Python
as owner of complete ordinary-fact publication, unique fact-type section allocation,
structural status, and public projection, and the second stage as a 1–5
`primary_fact_ids` selector only. Structural `available` remains existence-only, not
adequacy, completeness, quality, credibility, freshness, representativeness, or
usefulness.

Material commit `00a3f46e6d1e063e8224989d997c66edb9ae520e` (`docs: align
G1.5.1 stable authority`) has sole parent
`27c513296978441d745c540df7862c2e3d5abeaa`, tree
`42d4745c115beedc3f4766081ea13f8897732c29`, and exact one-file
`AGENTS.md` scope with 15 insertions and 8 deletions. Exact-once replacement, stale-
wording classification, heading/fence structure, unchanged links, bullets, UTF-8
without BOM, LF and final LF, trailing whitespace, file mode, G1.4 planning hash,
complete diff, and `git diff --check` gates passed. Ruff, mypy, pytest, CLI, FastAPI,
frontend typecheck/Vitest/build, browser/responsive/real-Chrome-200%/download/native-
Save-As, and provider/live-call gates were omitted—not passed—because this material
changed one Markdown governance file only.

Clean primary `main` fast-forwarded without a merge commit and the first push advanced
only `main`. Local `main`, fetched `origin/main`, direct remote `main`, and GitHub
read-back aligned at the material SHA; connector compare reported ahead one / behind
zero with exactly `AGENTS.md`. The approved feature branch remains local-only and
unpushed, and the remote feature branch remains absent. This compact correction
changes only `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own
final pushed SHA is intentionally not self-recorded. No pull request, tag, or GitHub
Release was created or changed. Runtime, public schema, API, provider, frontend, G4
query/fields, exactly-sixteen-operation, D1/C1/A1/G4/G5, persistence, history, and
refinement behavior remain unchanged.

### Phase 6G-G2 — Checked-In Automatic Report Preview, Evidence Review, and Download MVP

G2 adds exactly two registry-only local FastAPI operations:
`GET /api/research-report-examples` and
`POST /api/research-report-examples/{example_id}/run`. The catalogue returns only
display-safe checked-in example metadata; an explicit run invokes the unchanged G1
service exactly once and returns one validated current-response report envelope. The
local wrapper now exposes exactly fifteen method/path operations. Query parameters,
request bodies, unknown IDs, provider failures, invalid exports, citation failures,
unexpected internal failures, and the one-MiB response ceiling all fail closed through
the existing envelope shape and `Cache-Control: no-store`.

At G2 delivery, React added `Automatic Report` as the second of the
then-current five top-level destinations while leaving Research Workspace as the
default. G7 later supersedes that shell presentation and moves the unchanged
catalogue to the Advanced technical-demo leaf. At G2 delivery, first entry lazily
loaded the checked-in catalogue without running a report. One explicit run owns a process-memory-only current
response with strict independent TypeScript guards, Report / Evidence / Markdown /
JSON views, all twelve fixed sections, ordered top findings, classifications and
importance, claim → fact → source inspection, deterministic focus return, and exact
browser-local Markdown/JSON downloads. The workspace writes no storage, history,
Project Record, report archive, or accepted current-analysis evidence.

Verification passed repository-wide Ruff format and lint, strict mypy across 113
sources, 821/821 full pytest tests, 164 focused G1/current-analysis compatibility
tests, 18 focused route-inventory tests, frontend typecheck, one canonical
default-parallel 37-file / 687-test Vitest run in 580.85 seconds, and the 610-module
production build with only the existing chunk-size advisory. The focused G2 frontend
gate passed 51/51 tests. The offline CLI smoke used the fixture default with zero
provider calls and produced 24,147-byte Markdown plus 60,386-byte JSON with a final LF.

Real Chrome acceptance passed the health-only initial mount, exactly one lazy catalogue
GET, exactly one explicit run POST, running-state duplicate prevention, safe catalogue
retry, safe provider failure with prior-result preservation, successful recovery,
four-view keyboard behavior, twelve-section rendering, ordered findings, observation
and inference evidence inspection, focus return, top-mode roundtrip preservation, zero
interaction requests, clean console, unchanged URL, and 320/390/640 CSS-pixel reflow
without horizontal overflow. Chrome protocol events confirmed completed current-response
downloads named `synthetic-foundation-automatic-report.md` and
`synthetic-foundation-automatic-report.json` at the exact expected byte counts. After
the user explicitly confirmed browser chrome at 200%, the app again showed all five
top-level tabs, all four report views, all twelve sections, no horizontal overflow,
a contained evidence inspector, correct focus return, clean console, and unchanged URL.

G2 does not change the G1 automatic-report contracts, source packet, prompts, providers,
IDs, fixed report sections, CLI, schema `3c.3`, current-analysis path, accepted
evidence, analyzers, persistence, privacy, or retention boundaries. It adds no live
source acquisition, identity reuse, game-name orchestration, report history, latest-five
retention, regeneration, arbitrary upload, PDF, background job, auth, deployment, PR,
tag, or GitHub Release.

Material commit `a56673d5b174e0f9f0a249f839d864f407a5fc17`
(`feat: add automatic report preview workspace`) has sole parent
`9b3ad389a7d97799e02a7e47b6cda940e0d24f04`, tree
`ac77df91fa290981985636f29f3790878feae1ec`, and exact 27-file /
3,107-insertion / 242-deletion scope. Clean primary `main` fast-forwarded
`9b3ad38..a56673d` without a merge commit and first-pushed only `main`. Native
Git, direct remote, and GitHub commit read-back aligned at the material commit.
The feature branch remains local-only and unpushed. This compact correction
changes exactly `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`;
its own pushed SHA is intentionally resolved after the second push rather than
self-recorded.

### Phase 6G-G2.1 — Automatic Report Navigation, Evidence-Inspector Focus, and Comprehension Hardening

G2.1 is a frontend-only comprehension and navigation hardening slice over the
unchanged G2 current response. The Report view now derives all five section-status
counts, keeps zero-count states visible, and explicitly disclaims confidence,
credibility, quality, or source-coverage scoring. One ordered index owns exactly
the twelve exported sections and their visible statuses. Each index action scrolls
and focuses its exact section heading, and each section returns focus to its exact
index control without URL or history mutation.

Every ordered Top finding can move to its authoritative section claim and return
to the exact Top-finding action. The evidence inspector now renders immediately
after the result tabs and before the visible panel, scrolls and focuses its heading,
announces the opened claim, and returns to the exact connected opener on close.
If that opener is unavailable, the result heading, section-index heading, and first
enabled index control are deterministic connected fallbacks. Changing Report /
Evidence / Markdown / JSON closes the inspector before changing the current panel;
failed reruns preserve the prior current-response view and any still-valid local
inspector state, while a new successful response resets to Report with no inspector.

The isolated prerequisite commit
`00888ba67ab95852a1d65a1ac41bb6455498ad9b` (`test: restore Streamlit smoke
compatibility`) changes only the Streamlit smoke helper to read the current testing
element's public string label without importing the removed concrete element type.
It has sole parent and pushed G2 status baseline
`8730bedaae1393c26ef7201dd47471a2475c6149` and changes one test file by three
insertions and three deletions. It changes no runtime behavior.

Verification passed Ruff format/check, strict mypy across 113 files, all 8
Streamlit smoke tests, 821/821 full pytest tests, the 4-test FastAPI route gate with
exactly fifteen operations, frontend typecheck, 15/15 focused Automatic Report
tests, one canonical default-parallel 37-file / 693-test Vitest run, the production
build, and `git diff --check`.

Connected Chrome acceptance used mock/offline FastAPI on `127.0.0.1:8011` and
strict-port Vite on `127.0.0.1:5173`. It proved the exact five status counts; all
12/12 index → section → exact-index focus round trips; Top finding → authoritative
claim → exact-Top-finding return; inspector scroll, heading focus, announcement,
claim → fact → source rendering, close return, and safe result-tab closure; and
320/390/640 CSS-pixel containment without horizontal overflow. CDP observed only
the expected local catalogue GET and explicit run POST, both 200, with zero later
interaction requests and unchanged URL, history, local-storage fingerprint, and
session-storage fingerprint. The user then set and confirmed real Chrome at exactly
200%; the observed outer width 1536 / CSS viewport 768 / device-pixel-ratio 2.5
state passed the same five-state summary, all 12/12 section round trips, Top-finding
round trip, contained inspector focus/announcement/return, tab-transition closure,
clean warning/error console, zero new requests, no horizontal overflow, and
unchanged URL/history/storage fingerprints. The prior managed-policy blocker was
resolved through supported handoff of the same user-opened Chrome tab; no other
browser, tunnel, local-file substitute, or security bypass was used.

G2.1 changes no backend, operation count, G1/G2 service or response contract,
source packet, report IDs or fixed sections, provider, prompt, analyzer, accepted
evidence, current-analysis schema `3c.3`, automatic-report schema, download bytes,
persistence, privacy, or retention behavior. It adds no live acquisition, game-
name orchestration, report history, latest-five retention, arbitrary upload, PDF,
background job, auth, deployment, PR, tag, or GitHub Release.

Material commit `10fd1b97f381d51ab231bc898738ad0e3176b4db`
(`feat: harden automatic report navigation`) has sole parent
`00888ba67ab95852a1d65a1ac41bb6455498ad9b`, tree
`bb92482d8501caaa24f488113f45b99dcd5dc8cd`, and exact 10-file /
625-insertion / 46-deletion scope. Keeping the primary worktree on the feature
branch, native Git atomically fast-forwarded local `main`
`8730bed..10fd1b9` with expected-old-ref protection and first-pushed only `main`.
Local `main`, fetched `origin/main`, direct remote, and GitHub commit read-back
aligned at the material commit. The feature branch remains local-only and unpushed.
This compact correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own pushed SHA is intentionally resolved
after the second push rather than self-recorded.

### Phase 6G-G3 — IGDB Existing-Response Candidate Disambiguation Presentation Hardening

G3 is a frontend-only, partial Route 2B presentation slice over the unchanged
current IGDB response. Each IGDB card now keeps source ID, type, status, a fail-
closed UTC first-release year, and current version/parent context visible. One
uniquely named native per-candidate disclosure presents the already returned
alternative titles, localized titles, match reasons, and ambiguity notes in
provider order, with explicit trust wording that this is IGDB/repository-projected
identity context rather than independent verification, accepted evidence, or
quality scoring.

The new pure presentation helper accepts only the already validated
`GameIdentityCandidate`, rejects unsafe or unavailable release timestamps to
`Unknown`, and clones the four ordered response arrays without mutation. Cards
retain provider-local order, existing generic `About IGDB` links, and unchanged
explicit confirmation behavior. Missing relation/list context is stated without
inference. No candidate-specific IGDB detail-link contract, deterministic non-game
filter, cross-provider reconciliation, scoring, or automatic selection was added.

Verification passed Ruff format/check across 167 files, Ruff lint, strict mypy
across 113 source files, the 4-test exact-fifteen-operation route gate, and all
821/821 pytest tests. Frontend typecheck, the 5-file / 49-test focused G3/identity
gate, the 1-file / 87-test Manual Intake integration gate, one canonical default-
parallel 38-file / 707-test Vitest run, the 611-module production build with only
the existing chunk-size advisory, staged/cached diff review, encoding/EOL, and
`git diff --check` passed. One earlier parallel orchestration wait ended without a
Vitest final result; its exact three Node processes were cleaned, and the same
unchanged gates then completed separately with exit code 0.

Fake/offline acceptance used one synthetic FastAPI helper under `C:\tmp` and the
current Vite workspace, with no `.env`, credential, IGDB/Twitch/Wikidata network,
or repository temporary file. At 320/390/640 CSS pixels, the two same-title IGDB
cards preserved visible 2018/2024 and relation context, disclosure and confirm
controls stayed contained, and `scrollWidth == clientWidth`. CDP observed zero new
requests for disclosure open/close. After the user set real Chrome exactly 200%,
a 1280x1000 browser override measured a 640x500 CSS viewport, independently
proving 2x page scaling. At that state, disclosure open/close and ID 222 confirmation
again produced zero requests, no horizontal overflow, preserved all ordered title/
reason/ambiguity content and the exact released-status note, and published only the
existing volatile confirmed-title UI. The helper, logs, and four verified local
processes were removed after acceptance.

G3 changes no backend, IGDB request count, `IGDB_FIELDS`, query, transport,
credentials, lifecycle, public response, `gameIdentity.ts`, `api.ts`, provider or
candidate ordering, confirmation payload, cross-provider behavior, handoff,
evidence, schema `3c.3`, analyzers, reports/exports, persistence, privacy, retention,
D1 result, or exactly-fifteen-operation API surface. C1 remains experimental or
optional; D1 remains **Valid Fail — quality thresholds failed**.

Material commit `cb5ce9b96fe50748a82d56ca3e20348ff3f77dcc`
(`feat: improve IGDB candidate disambiguation`) has sole parent
`efb28a7a27d530e4c5acd0b10375281f3348d5d0`, tree
`6d7b03cd6f61a7b037edcc4afe3e16f955a31254`, and exact 12-file /
614-insertion / 51-deletion scope. Native Git atomically fast-forwarded local
`main` `efb28a7..cb5ce9b` with expected-old-ref protection and first-pushed only
`main`. Local `main`, fetched `origin/main`, direct remote, and GitHub connector
read-back aligned at the material commit. The feature branch remains local-only
and unpushed. This compact correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own pushed SHA is intentionally resolved
after the second push rather than self-recorded. No PR, tag, or GitHub Release was
created.

### Phase 6G-G4 — Selected IGDB Game-Profile Source-to-Automatic-Report MVP

G4 is the first separately approved selected-game live-source automatic-report
slice and the sole sixteenth local API operation:
`POST /api/research-reports/igdb-game-profile`. Explicit IGDB confirmation creates
one volatile automatic-report-only `{ igdb_id, selected_title, revision }` object;
opening Automatic Report makes no report request, and only a separate Generate
action can start the selected report.

The backend preflights configured automatic-report OpenAI before source work, then
owns one token/validate/exact-ID Games/revoke lifecycle, strict allowlisted
game-profile projection, an upstream `/games/...` canonical URL, cleanup-before-
OpenAI, one direct provider-neutral Source Record, and the unchanged G1 extraction
and synthesis core. The source guard/latch and full-run guard are independent.
Exactly one extraction and one synthesis call are permitted; the successful
response remains current-response-only.

React preserves the volatile selected object across objective edits and ordinary
mode switching, while manual/Wikidata confirmation and identity-invalidating edit,
search, change, clear, reset, restore, or applied-handoff lifecycle clear it.
Selected-run failures preserve the prior valid result and open inspector. A later
success replaces the result and closes the inspector, while a response made stale
by selection invalidation is rejected without replacing the visible result.

The first full Python gate stopped at 835 passed / 2 failed because two
pre-G4 exact integration assertions still listed the G3 health capabilities
and route set. No commit, merge, or push occurred at that point.

The two stale authority assertions were updated to the production-owned exact
contract. Their 2-test gate passed, `tests/integration/test_backend_api.py` passed
98 tests, the focused G4 Python gate passed 31 tests, Ruff format/check covered
173 files, Ruff lint passed, strict mypy passed across 118 source files, the full
pytest gate passed 837 tests with only the existing Starlette/httpx2 warning, and
`git diff --check` passed. Read-back confirmed exactly fifteen health capabilities
and sixteen method/path operations; the only additions are capability
`research_report_igdb_game_profile_run` and the exact G4 POST route.

The first canonical default-parallel frontend run stopped at 37/38 files and
712/713 tests when one existing combined Automatic Report continuity test exceeded
the unchanged 5,000 ms test budget at 5.387 seconds. The explicitly approved
mandatory-gate follow-through split only that owning test into prior-JSON failure
continuity and inspector failure/recovery cases, preserving every assertion and
making no production, timeout, retry, worker, pool, or configuration change. The
owning file then passed 18/18, the five-file focused gate passed 83 tests, and the
final canonical default-parallel gate passed 38 files / 714 tests in 594.49
seconds. Frontend typecheck and the 611-module production build also passed, with
only the existing chunk-size advisory.

Fake-only local FastAPI/Vite Chrome acceptance used no `.env`, credentials, or live
Twitch/IGDB/OpenAI/Wikidata request. Initial reload requested health only; first
Automatic Report entry made one lazy catalogue GET and no report run. Exact-ID
IGDB confirmation and the separate Generate action produced exactly one selected
G4 POST per intentional scenario. Report, Evidence, Markdown, and JSON views
passed; the inspector proved claim → fact → source, IGDB ID 1942, source kind
`identity_official_metadata`, provider `igdb_game_profile`, canonical IGDB URL,
third-party attribution, safe excerpt, and `validated` status without a new
request. The exact Markdown download was 4,359/4,359 bytes and the exact JSON
download was 11,166/11,166 bytes.

Failure/recovery preserved the prior result and inspector, then cleared the
inspector on success. A separate 15-second delayed run completed with HTTP 200
after Change game invalidated the selection, but its stale result was not
published. Checked-in synthetic compatibility remained `mock / offline` with zero
calls. At 320/390/640 CSS-pixel widths and independently measured real Chrome 200%
(1280×1800 physical override → 640×900 CSS, DPR about 2), actions and evidence
remained contained with zero horizontal overflow, zero inspector requests, and a
clean warning/error console. URL and browser storage remained unchanged. Chrome
was finalized, helper processes were stopped, and all exact temporary helper, log,
and ledger files were removed.

G4 adds no second source, representative market/player/competitor evidence,
cross-provider orchestration, automatic fallback, source snapshot, Project Record,
report history/latest-five, browser storage, public schema `3c.3` migration, D1
reinterpretation, deployment, remote feature branch, PR, tag, or GitHub Release.
No live credentialed provider gate was performed. Material commit
`1d6fddbc04497406f7ff0688e95d2ab01853bfcb` (`feat: add IGDB game-profile
automatic report`) has sole parent
`66c9f08e5c42bd7c685166de1f4ac4297efb4fd2`, tree
`c0cb1bd85b7344fa5ffe5fcb283adc4717817abe`, and exact 43-file /
3,674-insertion / 361-deletion scope. Native Git atomically fast-forwarded local
`main` `66c9f08..1d6fddb` with expected-old-ref protection and first-pushed only
`main`. Local `main`, fetched `origin/main`, direct remote, GitHub latest-commit,
and one-commit / 43-file compare read-back aligned at the material commit. The
feature branch remains local-only and unpushed. This compact correction changes
exactly `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own
pushed SHA is intentionally resolved after the second push rather than self-
recorded. No PR, tag, or GitHub Release was created.

### Phase 6G-G4.1.1 — Automatic-Report Offline Test Isolation and Checkpoint Temp-Root Readiness Hardening

This completed test-only and verification-contract slice makes the whole Python
suite deterministically offline before collection. Root `conftest.py` removes
exactly the seven current-analysis, automatic-report, OpenAI, and IGDB environment
variables from the pytest process without reading or recording their values, then
restores process state at unconfigure. It blocks DNS resolution, direct outbound
socket connections/datagrams, and real synchronous/asynchronous OpenAI client
construction. Windows event loops retain only an authenticated private loopback
socket pair so in-process FastAPI `TestClient` works; direct `connect`,
`connect_ex`, and external-host paths remain blocked with no provider exception.

Fixture report, checked-in report API, CLI rollback, current-analysis mock, and
fake-OpenAI tests now explicitly own mock settings or injected fake clients.
Collection-time and hostile-environment regressions prove the seven values are
absent before production test-module imports, test-local synthetic values restore
cleanly, the fixture output remains byte-equal to the checked-in sample, the fake
OpenAI path makes exactly two injected calls with the exact model, prompt versions,
`store=False`, and structured types, and real OpenAI/IGDB constructors remain at
zero calls. The exact sixteen-operation route set and schema `3c.3` remain intact.

The Windows verification contract now derives the candidate parent from
`[IO.Path]::GetTempPath()`, proves it is absolute, local, and outside every Git
worktree, creates a new GUID-scoped slice root, and requires UTF-8-without-BOM
write/read/delete plus child create/delete cleanup probes. Focused, clean-full,
hostile-full, and mypy use distinct fresh children. Fixed `C:\tmp` paths are no
longer a normative assumption; ACLs and ownership are never changed, and only the
exact slice-owned root may be removed after verification.

The prior G4.1 pre-live attempt stopped before protocol freeze with 79 passed / 12 failed / 1 error. Ambient real-provider configuration entered fixture-oriented tests, potential OpenAI attempts were not auditable, and the requested basetemp failed with WinError 5. That attempt produced no accepted checkpoint evidence or product-quality conclusion.

G4.1.1 verification passed the corrected 189-test focused gate; Ruff format and
lint over 175 files; strict mypy over 119 source files; clean and hostile-synthetic
full pytest at 849 tests each with only the existing Starlette/httpx2 warning; the
hostile invocation's seven variables were cleared in `finally`; the exact
slice-owned external temp root was successfully removed; frontend typecheck; the
unchanged default-parallel 38-file / 714-test Vitest suite; and the
611-module production build with only the existing chunk-size advisory. The first
focused implementation run was intentionally rejected because the initial socket
guard also intercepted Windows asyncio's internal socket pair; the corrected
private helper retained no general loopback or external-host allowlist. Browser/GUI
acceptance was omitted—not passed—because no frontend file changed and automated
gates exposed no UI regression. Exact ten-path scope, production/frontend/
dependency/Environment zero-diff, G4 source/query/prompt/schema blob parity, strict
UTF-8 without BOM, LF/final-LF/trailing-whitespace, Markdown table/fence integrity,
and `git diff --check` gates passed.

No production `src/**`, frontend, dependency, lockfile, package configuration,
`.codex`, API, schema, prompt, provider, IGDB query/fields, analyzer, evidence,
report section/status, persistence, privacy, retention, D1, or C1 behavior changed.
No `.env`, credential value, or real Twitch/IGDB/OpenAI/provider request was read or
performed. G4.2 was not approved, created, or executed. Material commit
`9635258493fa1324e7d11d95e3a7456203f1bd22` (`test: isolate offline provider
verification`) has sole parent
`849c396890724be09e3ceebbfb5fdd3ab6fbf878`, tree
`7d2b35d9c85bbeb8fa4d5824e556973ea4a216fe`, and exact 10-file /
584-insertion / 25-deletion scope. Clean primary `main` fast-forwarded without a
merge commit and first-pushed only `main` as `849c396..9635258`. Local `main`,
fetched `origin/main`, direct remote `main`, GitHub latest-commit, and one-commit /
10-file compare read-back aligned at the material commit. The feature branch
remains local-only and unpushed. This compact correction changes exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own pushed-status
SHA is intentionally resolved after the second push rather than self-recorded. No
PR, tag, or GitHub Release was created.

### Phase 6G-G4.2.2 — B0 Import-Surface Probe Correction and Fresh Zero-Call Replacement Checkpoint

This approved checkpoint-only slice closes **Fail** with exact trigger
`stage_b_source_response_invalid`. Its canonical authorities are the byte-frozen
[G4.2.2 protocol](docs/selected_igdb_automatic_report_real_provider_checkpoint_g4_2_2_protocol.md)
and [safe result](docs/selected_igdb_automatic_report_real_provider_checkpoint_g4_2_2_result.md).
The evidence label is single-operator real-provider product-proxy evidence,
strictly limited to one case, one source, one run, non-human operation, and a
non-representative result.

The two historical zero-call predecessors remain non-milestone pre-run Holds.
G4.2 lacked the required Windows bootstrap environment in Process B; G4.2.1
requested nonexistent `OpenAIResearchReportProvider` before entering controlled
B0. A later local Process A evidence attempt also ended zero-call Hold because its
controller failed to retain nonzero collected/passed counts. All predecessor roots
were removed and no script, artifact, hash, result, ID, or observation was reused.

The fresh scrubbed Process A gate passed 57/57 focused and 849/849 full pytest,
with zero warnings, network-guard triggers, or real-OpenAI-construction triggers;
all seven provider variables were absent before collection, `.env` was absent, and
the repository remained clean. Official IGDB/Twitch/OpenAI primary documentation
was re-reviewed with no material contract change. The new external B0 script
passed its sole compile-only gate and its inherited-environment execution with
empty stderr, exactly one safe JSON object, zero network/client operations, all
five setting-presence booleans true, provider `openai`, model
`gpt-4.1-2025-04-14`, seven current modules, and these nine exact symbols:
`AppSettings`, `create_app`, `IdentityResolverService`,
`HttpxIgdbIdentityTransport`, `IgdbGameProfileSourceService`,
`SelectedIgdbResearchReportService`,
`create_openai_research_report_providers`, `OpenAIStructuredFactExtractor`, and
`OpenAIResearchReportSynthesizer`. The frozen runner separately passed its sole
compile-only gate.

Run `phase6g-g4-2-2-20260803T050309349Z` pinned pushed `main`
`54636488e16fd5b03c41d72ac8566f01fa3ec913` and tree
`d3bc196270d25c00f71af608169e59276e4ba829`. Protocol, seed, runner, and pre-live
authority SHA-256 values are respectively
`c6003a52eb7b1d2dbdc346b8165954c2615179d200d0ac543f2e07016a45c303`,
`fcf50e60b57f874e58c95fdd52598b873fb5600d9b6c38a6e4ddcf8de2080579`,
`cbc3ce879627dcc555ddc1b576195814f410172d7228ae3417aacfb1c060b3b6`, and
`67261fda65e8544040131ed2b5c9b0e7945e33f9e307eac5c745738abc27bdbe`.

Stage A completed one token/validate/name-mode Games/revoke lifecycle, received
HTTP 2xx at all four operations, confirmed revocation, found exactly one NFC-plus-
casefold-equal public candidate, and received explicit operator confirmation
without substitution. Stage B completed one token/validate/exact-ID Games/revoke
lifecycle; its four operations also received HTTP 2xx and confirmed revocation.
The current exact-ID response then failed the shipped strict G4 projection, so the
route failed closed before Source Record publication and before OpenAI. Whole-run
counts are token 2, validate 2, Games 2, revoke 2, extraction 0, and synthesis 0.
No retry, pagination, redirect, fallback, second case/source, concurrency, or
restart occurred.

No report, Source Record, fact, claim, citation, section result, Markdown/JSON
report, or usefulness score exists. Support-audit rows are zero because there was
no publishable report, not because report quality passed. This checkpoint therefore
establishes only the bounded single-case projection failure; it establishes no
report-quality, provider-wide completeness, human-usability, market-research,
production-reliability, or productivity conclusion.

The ASGI/HTTP/OpenAI clients closed, both token lifecycles recorded successful
revocation, `review-temp` and controller stdout/stderr were deleted, and the 14
retained repository-external artifacts passed independent byte/hash read-back.
No credential value, token, header, raw provider request/response, source content,
report prose, environment dump, private machine path, Project Record, report
history, browser state, or `.env` access was retained. Detailed artifacts remain
repository-external; only the frozen protocol and safe aggregate closure enter Git.

G4.2.2 changes no production runtime, test, API, schema, provider/model, prompt,
IGDB query/field, analyzer, evidence, report, frontend, dependency, persistence,
privacy, retention, D1, or C1 behavior. Exactly sixteen operations remain. D1
remains **Valid Fail — quality thresholds failed** and C1 remains experimental or
an optional bounded helper. Any diagnostic, compatibility investigation,
remediation, field/query change, replacement attempt, rerun, or provider expansion
requires separate product-direction approval. Post-documentation runtime and
frontend gates are omitted—not passed.

Material documentation commit `a857e80bc7cf1a56946627aa2bc30096fc31ae55`
(`docs: record G4.2.2 real-provider checkpoint`) has sole parent
`54636488e16fd5b03c41d72ac8566f01fa3ec913`, tree
`29a2f7f72e6afaef68e79cd1844cffc8bd5f4af0`, and exact 5-file /
372-insertion / 1-deletion scope. Clean primary `main` fast-forwarded without a
merge commit and first-pushed only `main` as `5463648..a857e80`. Local `main`,
fetched `origin/main`, direct remote `main`, GitHub commit, and the one-commit /
five-file compare read-back aligned at the material commit. The feature branch
remains local-only and unpushed. This compact correction changes exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own pushed-status
SHA is intentionally resolved after the second push rather than self-recorded. No
pull request, tag, or GitHub Release was created.

### Phase 6G-G4.2.5 — Bounded IGDB Taxonomy Reference-ID Zero Compatibility Hardening

This approved backend-only runtime compatibility hardening is implemented and
verified on its local feature-branch material tree. Only the G4 source expanded
`game_type.id` and `game_status.id` taxonomy references now accept strict non-
negative Python integers, including zero, under the IGDB enum-to-table retained-
value contract. Their required `type` / `status` text remains strict, neither
reference ID is projected, and negative integers, booleans, floats, numeric
strings, unknown keys, malformed objects, and malformed or out-of-bound text
still fail the whole profile closed.

Every other present top-level, named-reference, list-resource, involved-company,
company, release-row, release-platform, release-region, and release-status ID
remains strict positive-only. The generic `_nested_name()` path and
`_positive_int()` contract remain unchanged; no generic nested-ID relaxation or
shared helper was introduced. Focused regression coverage proves zero, positive,
absent-ID, and null taxonomy acceptance; the complete invalid-ID and malformed-
object/text matrix; ordinary zero-ID rejection across each approved family;
deterministic compact key-sorted content; unchanged bounds; and exact query/field
parity.

The verified material tree passes Ruff format and lint over 177 files, strict
mypy over 119 source files, the 477-test focused G4/C1/API/offline gate, and both
the clean and hostile-synthetic 886-test full pytest gates. The existing one
Starlette/httpx deprecation warning remains unchanged. The IGDB fields string
SHA-256 remains
`067045386a9b970d95a4edad6809573470bfebb6d291382e9d5267e5ef756af4`, the
transport and exact query bytes remain unchanged, and the FastAPI inventory
remains exactly sixteen method/path operations.

This is synthetic/offline compatibility hardening only. API paths, bodies,
envelopes and error categories; schema `3c.3`; automatic-report schemas; checked-
in fixtures; Source Record, fact, claim, report, OpenAI, React, Streamlit, CLI,
persistence, privacy, retention, D1, and C1 remain unchanged. No credential or
`.env` value was read and no live Twitch, IGDB, or OpenAI request occurred.
G4.2.3.1 remains outside accepted authority and supplies no live or provider-wide
conclusion. Frontend typecheck, Vitest, frontend build, browser acceptance, real
Chrome 200%, and live-provider gates were omitted—not passed because this slice
changes no frontend/browser contract and requires offline verification.

Material commit `337fb309e0e6e3c982555fcb9fc567a841ece391` (`fix: accept
zero IGDB taxonomy reference IDs`) is a non-merge commit with sole parent
`9e1dfaf2b86d91d58b87011b3fd584738262dc3a`, exact tree
`a73278ff1d8f8fae73ff5a218196e016e559617a`, and exact five-file /
234-insertion / 4-deletion scope: `PROJECT_HANDOFF.md` 46/0,
`docs/history/milestone_history.md` 1/0,
`docs/selected_igdb_game_profile_automatic_report_contract.md` 13/0,
`src/game_market_intel/sources/igdb_game_profile.py` 21/2, and
`tests/unit/test_igdb_game_profile_source.py` 153/2.

Clean primary `main` fast-forwarded `9e1dfaf..337fb30` without a merge commit.
The exact merged tree passed the worktree-local interpreter/editable-root
preflight, 477/477 focused tests, Ruff format/lint, strict mypy over 119 source
files, 886/886 clean full pytest, the exact sixteen-operation route assertion,
the unchanged fields SHA-256, `git diff --check`, and clean status. The first push
advanced only `main` as `9e1dfaf..337fb30`. Local `main`, fetched `origin/main`,
direct remote `main`, GitHub latest commit, one-commit / five-file compare, source
blob `51ef9f3ba137699ac96f9868401538423a1591ba`, and unchanged transport blob
`e6049f07a311fc55aa7f03881a287af9857d0fc0` all aligned.

The feature branch remains local-only, unpushed, and absent remotely. No pull
request, tag, or GitHub Release action occurred. This compact pushed-status
correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here.

### Phase 6G-G4.2.5.1 — G4 and Sixteen-Operation Public Authority Alignment

This completed docs-only / public-authority correction / post-runtime closure
aligns the two approved current-state public descriptions with the shipped G4
runtime. Material commit ae14ed411a0c55a2d87cd62e71fc59a564c26323
(docs: align G4 sixteen-operation authority) is a non-merge commit with sole
parent c1f76e73642e5c39e427663236f271306b43f64e, tree
b6bb9e888d6b34e9fb8dd9ac7ca626851d45b53e, and exact two-file /
28-insertion / 13-deletion scope: docs/project-positioning.md 9/5 and
docs/source_intake_planning_index.md 19/8. The correction records exactly sixteen
operations, G2 as operations fourteen and fifteen, and the experimental G4
selected exact-ID IGDB game-profile report as the sole sixteenth operation and
sole live automatic-report source. Correct historical thirteen/fifteen-operation
and G1/G2 no-live-source wording remains unchanged; D1 remains Valid Fail and C1
remains experimental/optional.

Markdown heading hierarchy, duplicate headings, balanced fences, table rows,
relative links, UTF-8 without BOM, LF/final-LF, trailing whitespace, file mode,
secret/private-path patterns, current-versus-historical wording, exact route and
schema semantics, complete diff/scope, staged/cached diff, staged tree
b6bb9e888d6b34e9fb8dd9ac7ca626851d45b53e, and git diff checks passed. Ruff,
mypy, pytest, frontend typecheck, Vitest, frontend build, FastAPI runtime,
Streamlit, React browser, real Chrome 200%, and live Twitch, IGDB, and OpenAI gates
were omitted—not passed because only two Markdown files changed and no runtime,
test, dependency, configuration, data, asset, command, API, schema, report, or
frontend behavior changed.

Clean primary main fast-forwarded c1f76e7..ae14ed4 without a merge commit, and the
first push advanced only main. Local main, fetched origin/main, direct remote main,
GitHub latest commit, the exact one-commit/two-file comparison, and resulting
blobs 66bbf9480ec54f0ef6f1f9d0283050ec99efa41a and
196042304f0a3e68587aa9a38c46ecfe092c977b all aligned. The feature branch remains
local-only and unpushed; its remote branch is absent. No pull request, tag, or
GitHub Release action occurred.

This compact pushed-status correction changes only PROJECT_HANDOFF.md and
docs/history/milestone_history.md. It does not record its own commit SHA or claim
the second push before either occurs. Query, fields, API, schemas, provider,
evidence, persistence, privacy, retention, G4, D1, and C1 runtime behavior remain
unchanged.

### Phase 6G-G7 — North-Star Primary Route and Advanced Tools Shell MVP

Phase 6G-G7 is delivered on pushed `main`. Material commit
`d2584870c1ed036634c0f2a25d20b6727ab72500`
(`feat: make game research the primary route`) has sole parent
`1dfa6e3d0f3a27126eff7d91f5454b6c8aa0e029`, tree
`f96cb58e8df8ef89788d06db51b3e7f4cedd78bf`, and exact 29-file /
2,417-insertion / 517-deletion scope. Its test-only slow-machine follow-up
`bf2744dc9f79db1aa3b472f5cd88ed65f48d34eb`
(`test: harden slow-machine frontend gates`) has sole parent `d2584870...`,
tree `6da8119ea600a9216da4829bab1f2821614ed95e`, and exact two-test-file /
34-insertion / 20-deletion scope. It reduces irrelevant hidden-DOM navigation
scan cost while retaining all assertions, keeps default parallelism and zero
retry, raises only two demonstrated 25-second Custom Analysis tests to 45
seconds, and gives the ten-test Manual Intake selected-actions suite a local
10-second budget instead of the global 5-second default. The user explicitly
authorized this bounded slow-machine correction after valid full-suite timeout
failures; production blobs are identical between the material and final trees.

The default React destination is one continuous `Research a game` path:
progressive identity search and explicit confirmation lead to a visible
one-source IGDB profile scope, an explicit request-free `Continue to profile
report` focus transition, an explicit `Generate profile report` action, and the
selected current response. A secondary `Advanced tools` shell exposes exactly
`Manual research`, `Custom analysis`, `Saved analysis records`, and `Examples
and technical demos`. The copied G6 planning authority is
`docs/phase_6g_g6_multi_source_report_coverage_and_north_star_information_architecture_planning.md`
with exact SHA-256
`40ECD5649435425598B0AFB0CB7CE18097DF5B83B8C0D3CA3E12E53E414CC603`.

The same App owners preserve volatile identity, selected-game/report, Manual
Intake, Custom Analysis, and Project Records state across shell navigation.
Continue, opening Advanced tools, and ordinary back navigation make no request
and mutate no URL, history, or browser storage. The analysis-example and
automatic-report catalogues load only after their explicit leaves open, and
Project Records remains unrequested until `Saved analysis records` opens.
Manual research still feeds only Custom Analysis, saved analysis records are not
automatic-report history, and checked-in synthetic automatic reports remain in
the technical-demo leaf.

Final exact-main verification passed interpreter/editable-install preflight,
Ruff format over 122 files, Ruff lint, strict mypy over 121 sources, clean and
hostile full pytest (966 passed each, with the existing single Starlette warning),
frontend typecheck, the canonical 38-file / 718-test Vitest suite in one exit-0
run (618.43 seconds), the two owning slow-machine files (65/65), and the
606-module production build with only the existing greater-than-500-kB chunk
warning. Exact compatibility checks proved zero backend/Python production diff,
exactly sixteen routes, unchanged G4 hashes
`7B5829ADE7465F696423090893A4D22937212D79C5CEEEFA1983429E1B094951`
and `1F4EC19FDADF574D0FEF35F2B3EC4F41631D6D9BBEF06A45D9C3B4944D5ABECF`,
no dependency/config/Environment/download-helper change, exact G6 bytes, and
clean static/Markdown/file-mode/encoding/EOL checks. The exact imported G6
artifact retains its source-authorized whitespace byte-for-byte; all other
changed files pass `git diff --check`. Final residual Vitest, Vite, and fake-server
process count was zero, all exact task temporary roots were deleted, and both
worktrees were clean.

In-app browser acceptance covered initial health-only loading, the continuous
primary path, explicit independent provider search and IGDB confirmation,
request-free Continue, the exact selected G4 request, report/evidence/Markdown/
JSON, section/top-finding/evidence-inspector focus round trips, download action
activation, all four Advanced tools, lazy Project/example catalogues, state
round trips, and actual 320/390/640 CSS reflow without horizontal overflow. Real
Chrome page zoom was set to 200% by the user and visibly confirmed in the browser
UI. The coding agent then performed primary-path search/confirmation/generation,
evidence and Advanced-tool interaction, focus, reflow, console, and network
acceptance under that user-established zoom state; the CSS viewport was 760 px,
there was no horizontal overflow, and console errors/warnings were zero. The
final follow-up changes only test files, so this browser evidence applies through
exact production-blob identity; Chrome zoom was not reset or changed. Automated
tests verify exact download filenames, MIME types, and Blob bytes. Browser
actions were activated, but completed downloaded files were not independently
verified and native Save As was not covered.

Clean primary `main` fast-forwarded twice without a merge commit and first-pushed
only `main` from `1dfa6e3...` through `d258487...` to `bf2744d...`. Native
`HEAD`, `origin/main`, direct remote ref, and GitHub connector read-back aligned
at `bf2744dc9f79db1aa3b472f5cd88ed65f48d34eb`; connector compare reported ahead
two / behind zero with 30 unique changed files. The feature branch remains
local-only and unpushed, its remote branch is absent, and no PR, tag, or GitHub
Release was created.

G7 changes no backend operation, API route, schema, provider request, source
family, report contract, persistence, history, browser-storage, analysis,
evidence, download helper, dependency, or Environment contract. G4 remains the
only selected-game automatic-report source, G5 remains withdrawn and unexecuted,
and G6 remains planning authority. The compact correction changes exactly this
file and `docs/history/milestone_history.md`; its own pushed SHA is intentionally
not self-recorded.

### Phase 6G-G8A — Deterministic Structured-Fact Projection and Text-Only Extraction Runtime Foundation

Phase 6G-G8A is implemented, verified, fast-forward merged, and first-pushed on
`main`. Material commit `a6c0761b45265e143325d4538fc8458e4ce47f30`
(`feat: project structured report facts deterministically`) has sole parent
`b43eed20abea89b5d8bb2028e45c492bd0b3ebe2`, tree
`9dcc48279e626c1b1d86b92ca17f6b77d8597f3c`, and exact 24-file /
4,311-insertion / 190-deletion scope.

The selected IGDB path now builds one frozen process-local typed projection
directly during source validation while preserving canonical `content_text`,
UTF-8 bytes, content SHA-256, source ID, and safe excerpt. A private projected-
material wrapper, registered JSON/text locator grammar, provider-neutral fixed-
slot projector, typed projection-limit events, owner/locator/type/section/total
budgets, and deterministic-first merge precede the existing trusted fact-ID and
G1.5.1 publication core. Only bounded `summary` and `storyline` segments enter
extractor v2. The extractor still executes exactly once, accepts zero drafts,
and is followed by exactly one unchanged primary-fact selector. Both configured
calls remain `store=False` with zero retry, fallback, repair, or third call.

The checked-in G2 fixture remains exact at all six source IDs, sixteen fact IDs,
sixteen claim IDs, four ordered top findings, audit relationships, provider
metadata, 25,654-byte Markdown SHA-256
`1d93c9f915a2cd4770eebc92309470c7a4e10b92d05912342105349254b12c58`,
and 64,780-byte JSON SHA-256
`eb3e2b817ba1716f10a6b703819d924e8cad52d84eaec9c87ee3c07593eb8e23`.
The test-owned selected migration manifest is
`tests/fixtures/research_reports/g8a_selected_igdb_migration_manifest.json`,
SHA-256 `a89119b47517185e8785041e21497dc2ca152dabdcf5a70086567323e68fce7c`.
It proves stable research object `game-3542e1c5ec8b`, source
`src-651e401fc473`, canonical content SHA-256
`7a0b961645ae54c9c0d3f2f499abbd6de95900453e5096cc3ff327e58cf0709a`,
and safe-excerpt hash, while recording the complete deterministic fact, claim,
top-finding, audit, section, Markdown, JSON, and provider-metadata migration. The
new fixed output is 11,833-byte Markdown SHA-256
`242b1775af0366d8e6c37291a6c8d514aa7dd50335780d0f62024a5ccf1fac2c`
and 32,518-byte JSON SHA-256
`0200ca2c2a2e39136685ee5cd7dd62f54fa195fc3c39f02a9610cc8c2eb07cc2`.

Material-tree verification passed interpreter/editable-root preflight, 30 new
G8A tests, the 106-test owning/adjacent suite, Ruff format and lint, strict mypy
over 126 sources, final clean and hostile-synthetic full pytest at 996/996 each,
the exact four-test sixteen-operation inventory, exact schema/source/fixture/
manifest/provider/store/call-count/leakage/static gates, frontend typecheck,
3-file / 54-test Automatic Report focus, one canonical default-parallel 38-file /
718-test Vitest run in 507.21 seconds, and the 606-module build. Post-merge primary
`main` independently passed editable-root preflight, Ruff, strict mypy, the same
106 focused tests, and clean plus hostile-synthetic 996-test full pytest. The sole
pytest warning is the existing Starlette/httpx2 deprecation warning; the build
retains the existing greater-than-500-kB chunk advisory. Frontend production,
dependency/lockfile, Environment, API/public-model, and checked-in extraction-
fixture blobs are exact baseline-identical. Browser functional acceptance and
real Chrome 200% were omitted—not passed because frontend production has zero
diff.

One initial baseline-capture command accidentally invoked the ordinary service
without an injected fixture and inherited ambient OpenAI configuration. It
entered provider execution and failed safely before producing a report, output,
or repository artifact. No credential value was read, displayed, or retained,
and no live-derived evidence was accepted, but this command is recorded as an
**Invalid provider attempt** and the zero-live gate is not claimed for it. Work
stopped on a clean branch. The user explicitly authorized this record and clean-
baseline continuation. Every later provider-sensitive command explicitly removed
all seven configured provider/credential variables without reading their values
and used only injected fake, checked-in fixture, or hostile-synthetic guarded
paths; all such verification passed and retained no task temp root or process.

Clean primary `main` fast-forwarded `b43eed20...a6c0761` with no merge commit and
the first push advanced only `main`. Native local/fetched/direct-remote and GitHub
connector read-back aligned at the material SHA; connector comparison reported
ahead one / behind zero with the exact 24 files. The feature branch remains local-
only and unpushed, its remote branch is absent, and no PR, tag, or GitHub Release
was created or changed.

G8A adds no public field, API operation, source family, provider, frontend
production behavior, dependency, lockfile, Environment change, persistence,
history, refinement, or multi-source capability. Exactly sixteen operations and
`automatic_research_report_v1`, `general_game_report_v1`, current-analysis `3c.3`,
the G4 request/response shape, G4 one-source scope, the G7 shell, G5 withdrawn
state, and G6 planning authority remain. At G8A delivery, G9 remained separately
gated. This compact
status correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

### Phase 6G-G8A.1 — Statement-Component and Release-Row Bound Verification Closure

Phase 6G-G8A.1 closes as **Pass**. Phase 6G-G8A closes as **Pass with
historical invalid-attempt caveat**: the canonical repository artifacts and the
G8A.1 correction pass current repository verification, while G8A's previously
recorded Invalid provider attempt remains historical authority. It did not
contribute an accepted artifact, but the complete G8A delivery session must not
be described as zero-live.

The verified G8A.1 behavior is exact:

- every displayed canonical title, relationship name, list value, taxonomy
  scalar, and release-text component is bounded to 80 Unicode scalars;
- an over-bound component is represented by its first 79 scalars plus one
  Unicode ellipsis;
- limitations disclose exact represented/available value, field, or row counts,
  exact shortened-component counts, the 80-scalar bound, and correct singular or
  plural wording;
- release context uses only canonical projected rows one and two, represents
  both selected sparse rows within their budgets, excludes row three and later
  from statements, and discloses `represented 2 of N` when more rows exist;
- `FactDraft.statement` remains at most 800 characters, fact limitations remain
  at most 500 characters, and no silent post-hoc fact truncation, new fact slot,
  owner budget, or section-budget change was introduced.

The verification continuation initially exposed three missing final LF markers,
one Ruff-required tuple-return layout, and a strict-mypy dynamic-module export
error in the compatibility wrapper. The user explicitly authorized bounded
repair and continuation. Local commits
`f49ac92ef9b0c9c2e6aadfabbb099a5e122f8a04`,
`465760c01411948c21940dffccc3c75dd9d9051f`, and
`ef4ac0e15d44fbad629bf68969a2aeaeea900016` restore final LF, apply only
Ruff's displayed expression layout, and replace two dynamic projector attribute
reads with one explicit typed import. They change no source acquisition,
projection value, public output, API, schema, provider call, frontend production
behavior, dependency, lockfile, Environment, persistence, history, or refinement
contract.

Canonical verification used Python 3.13.11 from the worktree editable root.
Collection passed at exactly 997 tests in 1.01 seconds: the contradictory test was
absent, both G8A.1 replacements appeared once, the 26-test owning wrapper remained
collected, the legacy module was not independently collected, and ordinal
case-sensitive duplicate IDs were zero. The final owning/adjacent focused gate
passed 175 tests in 9.26 seconds; the four exact route inventories plus
current-analysis export/schema regression passed 20 tests in 0.57 seconds. Ruff
format check reported 188 formatted files, Ruff lint passed, and strict mypy
reported zero issues across 127 source files. Clean full pytest passed 997 tests
in 110.85 seconds and hostile-synthetic full pytest passed 997 tests in 114.25
seconds. Each full run emitted only the existing Starlette/httpx2 deprecation
warning.

Exact compatibility verification preserved canonical IGDB content SHA-256
`7a0b961645ae54c9c0d3f2f499abbd6de95900453e5096cc3ff327e58cf0709a`,
source `src-651e401fc473`, research object `game-3542e1c5ec8b`, and safe
excerpt SHA-256
`31d6d184c46fa00e09a63ce7d5408a9f50bd8fa477935056f2efb694ef42cd95`.
The G2 fixture remains six sources, sixteen facts, sixteen claims, four ordered
top findings, complete audit relationships, and zero provider calls. Its
25,654-byte Markdown remains SHA-256
`1d93c9f915a2cd4770eebc92309470c7a4e10b92d05912342105349254b12c58`;
its 64,780-byte JSON remains SHA-256
`eb3e2b817ba1716f10a6b703819d924e8cad52d84eaec9c87ee3c07593eb8e23`.
The unchanged migration manifest regenerated exactly and remains SHA-256
`a89119b47517185e8785041e21497dc2ca152dabdcf5a70086567323e68fce7c`;
the selected G4 output remains 11,833-byte Markdown at
`242b1775af0366d8e6c37291a6c8d514aa7dd50335780d0f62024a5ccf1fac2c`
and 32,518-byte JSON at
`0200ca2c2a2e39136685ee5cd7dd62f54fa195fc3c39f02a9610cc8c2eb07cc2`.

All four route inventories retain exactly sixteen method/path operations.
`automatic_research_report_v1`, `general_game_report_v1`, and current-analysis
`3c.3` remain unchanged, as do public model fields and the G4 request. G4 data
still has exactly `operation`, `research_source`, `rendered_markdown`,
`json_export`, and `run_metadata`; responses remain `Cache-Control: no-store`
with one extraction, one primary selection, `provider_call_count=2`,
`store=False`, and zero retry, fallback, repair, or third call.

Frontend typecheck passed. The established Automatic Report focus passed three
files and 54 tests in 12.22 seconds. The single canonical default-parallel full
Vitest run passed 38 files and 718 tests in 612.14 seconds without retry or
worker, pool, parallelism, timeout, or isolation changes. The production build
transformed 606 modules and completed its Vite phase in 3.39 seconds with only
the existing greater-than-500-kB chunk advisory. Frontend production and package
files are baseline-identical. Browser functional acceptance and real Chrome
200% are **omitted—not passed** because frontend production has zero diff.

Before every provider-sensitive command, all seven ambient provider and
credential variables were removed without reading their values. Ordinary
verification explicitly selected mock providers; hostile verification injected
only obvious fake markers after the scrub. No `.env`, credential value, provider
dashboard, real OpenAI client, or live IGDB, Twitch, OpenAI, Wikidata, or Steam
request was read or attempted. The G8A.1 verification and bounded-repair
continuation itself therefore had zero live provider attempts. Its isolated temp
root and four failed default-temp probe roots were deleted exactly, and final
repository-associated Python, pytest, Node, Vitest, Vite, and fake-server process
count was zero.

G4 remains the one-source exact-ID IGDB game-profile report. G5 remains
withdrawn and unexecuted, G6 remains planning authority, G7 remains unchanged,
and G9 remained unapproved at G8A.1 closure. Exactly sixteen API operations and
all public schemas remain unchanged. No automatic-report history, refinement,
report persistence,
multi-source orchestration, or adjacent product capability is added.

### Phase 6G-G9A — First Official Product Source Method Selection

Phase 6G-G9A is complete and first-pushed as a `planning-only / source-specific
feasibility / compliance / runtime-contract selection` authority formalization.
It records that the documented Steam Web API supplies a bounded structured
player-count method but no reviewed per-AppID product-description method, while
the official Steam Store AppID page has potential product-copy value but no
formal Web API contract and unresolved automation/reuse authority. SteamDB
remains third-party manual-reference or permission-only material with automated
scraping excluded. Other sites require separate provider-specific review.

G9A itself made zero provider requests and added no runtime. It is distinct from
historical B2's held name-lookup HTML concept. Its sole approved follow-through
was the fixed-Hades, AppID `1145360`, local diagnostic governed by G9A.1. G9B was
not approved by the planning decision and remains separately gated.

### Phase 6G-G9A.1 — Steam API and Store-HTML Bounded Acquisition Checkpoint

Phase 6G-G9A.1 closes as **Partial** on its final recordable, user-authorized
recovery execution. The API strict projection succeeded; the Store HTML response
completed a bounded read but failed the frozen strict projection with
`source_structure_changed`. G9B remains unapproved and is **not technically
eligible on this evidence**.

The execution chronology is preserved without aggregation:

- the earlier conversation attempt remained environment-blocked before either
  HTTP response and supplies no source conclusion;
- initial execution
  `phase_6g_g9a_1_environment_capable_replacement_v1-20260806T053127Z`
  made exactly A then B once. Both received HTTP `200`, expected normalized MIME,
  and no redirect, but both ended as `protocol_internal_failure` before body read;
- the defect was local runner socket ownership. With `Connection: close`,
  `HTTPSConnection.sock` may detach after `getresponse()` while `HTTPResponse`
  owns the readable socket. The user explicitly approved repetition; the bounded
  correction used that response-owned socket and retained the remaining deadline
  without changing endpoint, header, timeout, cap, parser, projection, security,
  or retention rules;
- one corrected execution under supplement SHA-256
  `71c7c99aa000b1e041c270416a96cdafa21a522ccb10228042555ade74c9a8ca`
  ran, but its sanitized stdout was not retained by the orchestration layer and
  supplies no provider observation; and
- final execution
  `phase_6g_g9a_1_user_authorized_result_recovery_v2-20260806T054125Z`,
  under 1,258-byte supplement SHA-256
  `3cf2ad3f19a1abf401c370bf46fc7d985763b39c26aae3d3a20b9fd2ee5e877c`,
  made exactly A then B once. A returned HTTP `200`, `application/json`, 45 bytes,
  body SHA-256
  `ea3d40dd9413c21621560b68ddde09bf202be8e8d2507db7afd1bc8544e3692b`,
  `player_count=2784`, and numeric `result=1` at
  `2026-08-06T05:41:26.225Z`. B returned HTTP `200`, `text/html`, 172,331 bytes,
  body SHA-256
  `aef66f9d740982fdeed02a01db8f9ac3dc7e404b4748d0758192ba98b3f9aacc`
  at `2026-08-06T05:41:27.715Z`, then failed atomically as
  `source_structure_changed` with no product-text projection published.

The initial, unreportable corrected, and final recovery executions made six task
attempts total—three A and three B—only under the user's explicit repeat
approval. They are corrective executions, not repeated sampling, reliability
evidence, a success rate, or a trend. The API player count is a volatile
time-point technical signal, not accepted evidence, a durable metric, official
product description, or provider-quality conclusion. The HTML failure is a
single-page frozen-contract result, not a provider-wide rejection or proof that
product copy is absent. Terms and reuse authority remain unresolved.

The frozen 12,440-byte protocol stayed exact at SHA-256
`ff6416fe96034ed314eb2a64662dcbf1ba1a550dc5a5b7d8a9f7f5c3b94a898a`.
No raw JSON, raw HTML, product text, complete canonical projection, response
headers, cookie, IP address, TLS detail, credential, `.env`, provider dashboard,
browser, temp body, cache, source snapshot, Project Record, automatic-report
history, or repository source payload was retained.

Material commit `18edb361b8c2ed7d14ce98fc8ee22aa8b9e2db37`
(`docs: record Phase 6G-G9A Steam checkpoint`) has sole parent
`67e0cdfc0a02fc7de7641c33db98f38e45f8102e`, tree
`a3d872167686df23ce8a2f5e01dc27eeb585fa73`, and exact four-file / 721-insertion
scope: three new G9A/G9A.1 Markdown authorities plus
`docs/source_intake_planning_index.md`. Clean primary `main` fast-forwarded and
first-pushed as `67e0cdf..18edb36  main -> main`; native Git, direct remote, and
GitHub connector read-back aligned. Heading, fence, table, relative-link,
UTF-8-without-BOM, LF/final-LF/trailing-whitespace, mode, private-path/secret,
exact-scope, complete-diff, protocol-hash, staged-tree, and `git diff --check`
gates passed. Ruff, mypy, pytest, frontend typecheck, Vitest, build, FastAPI,
Streamlit, React, browser, and real Chrome `200%` gates were omitted—not passed
because the repository changes are Markdown-only planning/diagnostic records.

Exactly sixteen API operations, `automatic_research_report_v1`,
`general_game_report_v1`, current-analysis `3c.3`, G4's singular
`research_source` and one-source report, G7, G5's withdrawn state, G6 planning,
providers, analyzers, accepted evidence, storage, privacy, retention, history,
refinement, dependencies, and Environment remain unchanged. No remote feature
branch, pull request, tag, or GitHub Release was created. This compact status
correction changes exactly this file and `docs/history/milestone_history.md`; its
own final pushed SHA is intentionally not self-recorded.

### Phase 6G-G9A.2 — Steam Store HTML Structure-Contract Diagnosis and Parser Eligibility Decision

Phase 6G-G9A.2 closes as a `diagnostic-only / single-operator / one-live-request
/ docs-and-result-formalization / zero-runtime-integration` slice against baseline
`348530e0d9c2641679d833e78fb845e40eb236cb`. The frozen
[protocol](docs/phase_6g_g9a_2_steam_store_html_structure_contract_diagnosis_protocol.md)
is 16,460 bytes at SHA-256
`ecebbf90c8c32cbda5684c200bcd3da83af8e7ade37531557df766045392b9f8`.
Its exact budget was one GET for fixed Hades / AppID `1145360`, with no retry,
redirect follow, fallback, browser, proxy, credential, Web API, SteamDB, or
other-site request.

The same-process offline request/deadline/body-cap/MIME/UTF-8/parser-stage/
ledger/atomic-sidecar self-check passed with zero provider calls. The sole live
request was attempted once, received HTTP `200` / `text/html` at
`2026-08-06T08:11:56.170Z`, and observed no redirect, but ended as
`protocol_internal_failure` before a complete bounded byte count or body hash
was recorded. The 18 count fields remained `0` and the 10 booleans remained
`false` as not-evaluated defaults; failed HTML structure stage count was `0`
and first failed stage was `protocol_internal_failure`.

The final decision is **Outcome C — Diagnostic invalid or environment-blocked**
with execution status **Invalid**, not Environment Blocked, because an HTTP
response was received. It supplies no Steam-side structure conclusion. G9A.3
parser-contract correction decision is not eligible on this evidence, and G9B
remains unapproved. No runtime/API/schema/frontend, source adapter, accepted
evidence, report, second automatic-report source, history, refinement,
persistence, or terms/reuse conclusion is added.

Final sanitized sidecar SHA-256
`383ef3465ec12ce2c5f97694684dc22722f9245de39f0b0375c44f7202eca561`
matched the [result](docs/phase_6g_g9a_2_steam_store_html_structure_contract_diagnosis_result.md).
The repository-external sidecar and exact temp root were deleted after strict
cross-check; no raw HTML/text/URL, header/cookie/IP/TLS detail, source payload,
credential, `.env`, dashboard, diagnostic script, temp artifact, or process
remains.

Material commit `c54f450d4aad2d4616b60430a17a0396a9aee130`
(`docs: record Phase 6G-G9A.2 Steam HTML diagnosis`) has sole parent
`348530e0d9c2641679d833e78fb845e40eb236cb`, tree
`16395425a038cb9f046064861fcbcbc5b5acebb7`, and exact three-file /
641-insertion / 6-deletion scope: the protocol, sanitized result, and
`docs/source_intake_planning_index.md`. Clean primary `main` fast-forwarded
and first-pushed as `348530e..c54f450  main -> main`; connector, native ref,
and direct-remote read-back aligned.

Heading, fence, Markdown-table, relative-link, duplicate-heading,
UTF-8-without-BOM, LF/final-LF/trailing-whitespace, mode, complete-diff,
exact-scope, staged-tree, protocol-hash, sidecar/result, cleanup,
secret/private-path, and `git diff --check` gates passed. Ruff, mypy, pytest,
CLI, FastAPI, Streamlit, frontend typecheck, Vitest, frontend build, browser,
responsive, real Chrome `200%`, download, and native Save As were omitted—not
passed because the repository material is Markdown-only. Exactly sixteen
operations, G4, all public schemas, and SteamDB status remain unchanged. No
remote feature branch, pull request, tag, or GitHub Release was created. This
compact correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded.

### Phase 6G-G9A.2.1 — Steam Store Diagnostic Harness Integrity Correction and Replacement Eligibility Decision

Phase 6G-G9A.2.1 closes as a `tooling-only / offline-only / zero-live-request /
non-production diagnostic-harness integrity` correction against baseline
`8151499735d6bddfe3bf1d4794900d75fec7f268`. It does not reinterpret Phase
6G-G9A.2: that execution remains **Outcome C / Invalid**, with HTTP `200` but no
complete bounded body/hash and no Steam structure conclusion.

The accepted harness uses only public HTTPX/asyncio surfaces:
`AsyncHTTPTransport(retries=0)`, `AsyncClient(trust_env=False,
follow_redirects=False, cookies={})`, public raw-byte streaming and an overall
`asyncio.timeout`. It fixes Hades / AppID `1145360`, one GET, no query/body,
redirect, retry, proxy, cookie, credential, fallback, browser, private socket, or
import-time side effect. The checked-in tooling is excluded from the Hatch wheel
and has no production import edge.

The exact material paths are
`tools/__init__.py`, `tools/diagnostics/__init__.py`,
`tools/diagnostics/steam_store_html_structure_harness.py`,
`tests/unit/test_steam_store_html_structure_harness.py`,
`docs/phase_6g_g9a_2_1_steam_store_diagnostic_harness_integrity_correction.md`,
and `docs/source_intake_planning_index.md`. The strict sidecar lifecycle is
`ready` -> `request_started` -> `complete`, with atomic create/flush/fsync/replace,
strict read-back/schema/hash validation, exact owned cleanup, and no raw body,
source text, headers, cookies, IP/TLS detail, credential, environment value, or
machine-private path retention.

Offline verification passed 115 focused harness tests; Ruff format over 197 files
and Ruff lint; strict mypy over 131 source files; clean and hostile-synthetic full
pytest at 1,112 passed each with the same one existing warning; and 11 exact
route/schema cases with that same warning. The actual self-check CLI passed with
one synthetic request, zero provider requests, zero real-transport constructions,
and zero remaining artifacts. The offline network guard never triggered. All
external temporary artifacts were deleted.

The final decision is **Outcome 1 — Diagnostic harness integrity contract
accepted**. Phase 6G-G9A.2.2 is eligible for separate approval only; it is not
approved or executed here. Phase 6G-G9A.3 remains not eligible, and Phase 6G-G9B
remains unapproved. No live request, parser correction, Steam source adapter,
generic Steam runtime, runtime/API/schema/frontend, accepted evidence, report,
history, refinement, persistence, or other-provider checkpoint is added.

Material commit `fe3b29cd9bdae954ae9850621a64b52039f2f69f`
(`test: harden Steam diagnostic harness`) has sole parent
`8151499735d6bddfe3bf1d4794900d75fec7f268`, tree
`ec63795357647a3751da7e12db06481a231478fe`, and exact six-file /
3,569-insertion / 7-deletion scope. Clean primary `main` fast-forwarded and the
first push advanced `8151499..fe3b29c  main -> main`; GitHub connector, native,
and direct-remote read-back aligned. No remote feature branch, pull request, tag,
or GitHub Release was created. This compact correction changes exactly this file
and `docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded.

### Phase 6G-G9A.2.2.1 — Pre-Staged Protocol Static-Gate Correction and One-Time Steam Store Replay

Phase 6G-G9A.2.2.1 closes as a `diagnostic-only / single-operator /
one-live-request / checked-in-harness execution / pre-staged protocol correction /
docs-result formalization / zero runtime integration / terminal replay` against
baseline `2966a2694ca4e24700620fb057194b70738703cf`.

The user's explicit one-time override authorized exactly one independent fixed
Hades / AppID `1145360` Steam Store GET. It did not change the earlier uncommitted
G9A.2.2 attempt: that worktree remains untouched, the attempt remains Invalid,
and its sidecar signal remains invalid-attempt-only and was not reused,
aggregated, sampled, or treated as parser eligibility.

The 7,489-byte [protocol](docs/phase_6g_g9a_2_2_1_steam_store_html_pre_staged_protocol_correction_and_one_time_replay_protocol.md)
passed its complete worktree and staged static gate at SHA-256
`e2d57d08b7e34db07edc3d3f76d031209454bdf4293dd4f01321a213af4afe09`
before the request. Protocol-freeze commit
`53d1db9191079d11346759fbb33dad60b6af143c` has the baseline as sole parent,
tree `c0180951a997acd35dfba3bc39c39b1307e2ee79`, and exact one-file `100644`
scope. It remained byte-identical and unamended. The immutable harness blob
remained `d6c39b83d15dcc5354bb986f6ed531b753c02274` from material commit
`fe3b29cd9bdae954ae9850621a64b52039f2f69f`.

The focused harness gate completed at 115 passed. Its initial sandboxed
external-temp invocation was permission-blocked before completion and made zero
provider requests; the same authorized command then completed. The standalone
checked-in self-check was invoked once and passed with `offline=true`, one
synthetic request, zero provider requests, zero real-transport constructions, and
zero remaining artifacts. The immutable execute command's built-in offline
preflight also passed. GitHub, native, direct-remote, interpreter/editable,
harness/test-diff, empty-sidecar-owner, zero-process, and zero-request preflight
gates passed before execution.

The checked-in execute command was invoked exactly once with execution ID
`phase_6g_g9a_2_2_1_one_time_replay_v1-20260806T141829Z-3dda5a09`. The sanitized
ledger records attempted count `1`, response received, HTTP `200`, no redirect,
normalized MIME `text/html`, retrieval UTC `2026-08-06T14:22:42.757Z`, 172,318
bytes, body SHA-256
`9a01a55ff2f3c17502ee18e7c01afaaefed2f7107f9acffa1826cef2ba3ffae0`, and
failure category `visible_title_duplicate`.

All 28 count/boolean observations were evaluated. HTML language and identity
binding passed; canonical and OG counts were each one and their combined identity
count was two; the short-description, About-container, and About-heading stages
passed. The visible-title selector recorded two containers, two nonempty
containers, and two exact fixed-title matches, so that sole stage failed. Failed
stage count was `1`, first failed stage was `visible_title_duplicate`, and no raw
language, title, description, About text, heading text, URL, or HTML snippet was
retained.

The final decision is **Outcome A — Single bounded structural mismatch
identified**. Observation status is Complete; execution is neither Invalid nor
Environment blocked. The Steam HTML source contract remains Hold. Phase
6G-G9A.3 is separately eligible only and is not approved or implemented; G9B
remains unapproved. Automation and reuse terms remain unresolved, and no
permission, production-readiness, multi-game reliability, product-adequacy, or
source-adapter conclusion follows. This replay is terminal and authorizes no
further replacement or request.

The 1,745-byte sidecar passed strict checked-in parsing/schema/result equality and
forbidden-content gates at SHA-256
`6901119a25f43fe779a9e26eb2299c1e9502638210a98eb8632786a2271c8491`.
The checked-in cleanup helper deleted the exact sidecar, possible owned temp path,
and empty owner; the focused/self-check/slice roots were then deleted. Absence and
zero remaining Python process were verified before staging.

Result material commit `24c905cb8c4d00268d47eeb1b9aa64d67ebffa52`
(`docs: record Phase 6G-G9A.2.2.1 Steam replay`) has sole parent the protocol
commit, tree `1b7df25f0b68c1e04d5827b70803b81be18bf613`, and exact two-file result/index
scope. Clean primary `main` fast-forwarded through both material commits and the
first push advanced `2966a26..24c905c  main -> main`. GitHub connector,
native/tracking, and direct-remote read-back aligned; no remote feature branch,
pull request, tag, or GitHub Release was created.

Required protocol, focused, self-check, harness-blob, request-ledger,
sidecar/result, Markdown, UTF-8/LF, path-scope, diff, secret/private-path,
cleanup, and Git integrity gates passed. Ruff, mypy, full pytest, hostile pytest,
FastAPI, Streamlit, product CLI, frontend typecheck, Vitest, build, browser,
responsive, real Chrome `200%`, download, and native Save As were omitted—not
passed because no code, test, API, schema, or frontend changed.

Exactly sixteen FastAPI method/path operations, G4 as the sole selected-game
automatic-report source, `automatic_research_report_v1`,
`general_game_report_v1`, current-analysis `3c.3`, accepted evidence, report
runtime, history, refinement, persistence, SteamDB's manual-reference /
permission-only status, and all other-site authority remain unchanged. This
compact correction changes exactly this file and
`docs/history/milestone_history.md`. The status commit's own final pushed SHA is
intentionally omitted.

### Phase 6G-G9A.3 — Duplicate-Equivalent Visible-Title Contract Correction and Three-Observation Steam Store Acceptance

Phase 6G-G9A.3 closes as a `non-production diagnostic parser correction /
bounded live-source acceptance / fixed-Hades-only / zero runtime integration`
slice against baseline `021791b4dd5fb1a4c313b233a2fb09c51eb68cda`.

The prior visible-title rule required exactly one nonempty exact-Hades
`apphub_AppName` container. The corrected rule accepts one or two containers only
when every selected container is nonempty and every normalized value is exact
case-sensitive `Hades`. Failure precedence remains fail-closed: zero containers
maps to `visible_title_missing_or_empty`; more than two maps to
`visible_title_duplicate`; an empty selected container maps to
`visible_title_missing_or_empty`; and any nonexact or mixed value maps to
`visible_title_mismatch_or_ambiguous`. Identity remains a separate earlier stage.

Material correction commit `640483c2615807a83509f0e655ec00788455d428`
(`test: accept duplicate-equivalent Steam titles`) has tree
`be76174d987392e0131d474bcefd5563413ee29b`, sole parent the baseline, and exact
three-file scope: the non-production harness, its owning unit tests, and the
13,032-byte [frozen protocol](docs/phase_6g_g9a_3_duplicate_equivalent_visible_title_contract_and_three_observation_acceptance_protocol.md).
The protocol SHA-256 is
`0ba99b6a8ebe0915690e24525437cb04a17efedbd0d6dc0025d9980c44e96ef7`;
the corrected harness blob is `77a1549b21d35de990c351b7ee12250c2e0858f4`.

Pre-live and post-live offline verification passed. The owning suite recorded 124
passed; Ruff format/lint passed; strict mypy checked 131 source files with zero
errors; clean and hostile-synthetic full pytest each recorded 1,121 passed with
only the existing Starlette/httpx warning; the exact 11-node route/schema/
ownership selection recorded 12 passed; and standalone self-check returned
`offline=true`, `passed=true`, one synthetic request, zero provider requests,
zero real-transport constructions, and zero artifacts. The hostile process
covered seven provider/credential and eight proxy names and restored its original
process environment.

The three frozen execution IDs were
`phase_6g_g9a_3_observation_1_v1-20260806T151749Z-abdc9d52`,
`phase_6g_g9a_3_observation_2_v1-20260806T151749Z-bef05c84`, and
`phase_6g_g9a_3_observation_3_v1-20260806T151749Z-50f115fc`. Their authoritative
sidecar starts were `2026-08-06T15:35:22.962Z`,
`2026-08-06T15:37:17.324Z`, and `2026-08-06T15:38:18.427Z`, yielding adjacent
start deltas of 114.362 and 61.103 seconds. Conservative monotonic post-validation
to-next-invocation bounds were 67.436 and 57.450 seconds. All requests were
sequential, with no background execution, retry, redirect follow, alternate
endpoint/AppID, fallback, or fourth request.

Each exact request ledger records one attempted request, one response, HTTP
`200`, no redirect, normalized MIME `text/html`, and no failure: slot 1 retrieved
172,345 bytes with body SHA-256
`67bb8b7b4709ef2c240290500c5f31115a84221397491cc5329d8b3a89676dc0`;
slot 2 retrieved 172,349 bytes with body SHA-256
`58c57583fdc9d6a982f031937b57b1b65e6ce9fb6919fc430e410a1d1843f628`;
and slot 3 retrieved 172,351 bytes with body SHA-256
`2976148f8963d708dff158070d6e623ec472a803d6d3c43379f414f75e0fbe93`.
Each sanitized observation independently recorded title containers/nonempty/
exact-Hades as `2/2/2`, passed the logical-title and separate identity predicates,
and had zero failed stages. The legacy unchanged sidecar classifier therefore
recorded zero-failure `Outcome B` with false G9A.3 correction eligibility, while
the frozen G9A.3 phase predicate independently succeeded.

The final decision is **Pass — duplicate-equivalent visible-title contract
accepted for the fixed Hades page under three bounded observations**. This is
fixed-Hades-only technical parser evidence, not multi-game or provider-wide
reliability, permission, production readiness, product adequacy, or source-
adapter approval. G9B remains unapproved and automation/reuse terms remain
unresolved.

No raw HTML, decoded source text, URL value, header, cookie, credential, private
path, exception, or stack trace was retained. The three sidecars passed strict
schema/result/hash equality before the checked-in cleanup helper removed each
sidecar, possible same-owner temporary file, and empty owner. All live and
post-live temp roots, relevant Python/pytest/harness processes, and repository
diagnostic JSON/HTML artifacts were then verified absent.

Result material commit `f6d6481d49c7f68f2dbd31a068d9ba1c31150945`
(`docs: record Phase 6G-G9A.3 Steam acceptance`) has tree
`f6558573a4c3229c0d114272499d5f4135e195dd`, sole parent the material correction
commit, and exact two-file result/index scope. Clean primary `main` fast-forwarded
through both material commits and the first push advanced
`021791b..f6d6481  main -> main`; GitHub connector, native/tracking, and direct-
remote read-back aligned.

Frontend typecheck, Vitest, build, browser, responsive, real Chrome `200%`,
download, and native Save As gates were omitted—not passed because no frontend,
dependency, configuration, API, schema, or product runtime changed. Exactly
sixteen FastAPI operations, G4 as the sole selected-game automatic-report source,
all public schemas, accepted evidence, report history, refinement, persistence,
SteamDB's manual-reference / permission-only status, and every other-site
authority remain unchanged. No remote feature branch, pull request, tag, or
GitHub Release was created. This compact correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

### Phase 6G-G9B — Explicit Steam AppID Binding and IGDB + Steam Store Two-Source Limited Research Report MVP

This approved full-stack runtime slice adds the sole seventeenth local FastAPI
method/path operation:
`POST /api/research-reports/igdb-steam-store-profile`. Its strict request contains
exactly `igdb_id`, `selected_title`, `steam_app_id`, `steam_expected_title`, and
`research_object_revision`; its strict success data contains exactly `operation`,
`research_sources`, `coverage`, `rendered_markdown`, `json_export`, and
`run_metadata`. The operation value is
`research_report_igdb_steam_store_profile_run`.

The service preflights configured research-report OpenAI before acquisition,
reuses the exact-ID IGDB token/validate/Games/revoke lifecycle and cleanup, then
performs exactly one fixed bounded public
`GET https://store.steampowered.com/app/{appid}/` with no query. Strict HTML
projection requires the approved identity/title structure and exact case-sensitive
expected-title parity. The generic report core receives exactly two validated
Source Records in IGDB-then-Steam order, uses the selected two-source 18-draft
budget, requires at least one publishable Steam Store fact, and invokes exactly
one extraction plus one primary-fact-selection call. Failure at any stage is
atomic; raw HTML, decoded page text, tokens, source snapshots, bindings, and report
history are not retained.

React keeps the existing one-source G4 action separate and byte-compatible. Within
an explicitly confirmed IGDB selection, G9B adds only a zero-request Review and
Confirm flow for a known Steam AppID/expected-title pair, an App-owned volatile
binding and monotonic composite revision, and a separate Generate action. Binding
or selection changes abort and invalidate stale composite work; same-object failure
preserves the prior compatible result. The shared current-response presenter shows
both source records, evidence, sections, Markdown/JSON, and local downloads without
URL, history, browser-storage, Project Record, or report-history writes.

This is an experimental explicit identity binding and a limited IGDB profile plus
Steam storefront-metadata report. It is not Steam search, discovery, auto-match,
fallback, representative market/player-review/competitor evidence, general multi-
source orchestration, provider-wide acceptance, persistence, or history. The slice
makes no live Twitch, IGDB, Steam Store, OpenAI, or other-site request and grants no
reusable live-provider permission. Public current-analysis schema `3c.3`, G2 fixture
bytes, G4 public request/result bytes, accepted evidence, dependencies, and
execution configuration remain unchanged.

Verification completed against the unchanged approved scope. Ruff format checked 214
files; Ruff lint passed; strict mypy passed across 139 source files; the focused
Python gate passed 285 tests; and both the clean and hostile seven-provider-variable
full Python gates passed 1,238 tests with only the existing Starlette/httpx
deprecation warning. Frontend typecheck passed, the focused four-file gate passed
73 tests, the canonical single-pass default-parallel full suite passed 725 tests
across 38 files, and the 606-module build passed with only the existing greater-
than-500-kB chunk advisory.

Fake-only browser acceptance used localhost Vite `127.0.0.1:5173` and FastAPI
`127.0.0.1:8011`. Deterministic 320/390/640 CSS-pixel acceptance covered zero-
request typing/review/confirmation, field-focused validation, contained dialog
Cancel/Escape focus return, both separate report actions, the exact five-field G9B
POST, atomic safe failure and recovery, both source records, keyboard tabs, both
claim inspectors, focus return, Markdown/JSON views, and both download-button
actions with no page-level horizontal overflow or warning/error console output.
All observed application requests were localhost-only; no browser Store, IGDB, or
Twitch request occurred, and the URL remained unchanged. Browser-storage state was
not directly inspected under browser-control policy; automated history/storage
mutation regressions passed. Download event completion, disk read-back, native Save
As, and native Windows picker behavior are not independently claimed.

Real Chrome page zoom was set to 200% by the user and visibly confirmed in the
browser UI. The coding agent then performed the required in-page interaction,
focus, reflow, console, and network acceptance under that user-established zoom
state. The observed 768-pixel CSS viewport / DPR 2.5 state retained both generation
actions, exact validation focus, contained confirmation dialog, Cancel/Escape focus
return, both source records and inspectors, four keyboard-operated report tabs,
both download actions, unchanged URL, no page-level horizontal overflow, and a
clean warning/error console. The fake services were then terminated and both
localhost ports were verified closed.

Material commit `9d74a22b7e843fb69fe7fe2d77d2c8b33a9f611d` (`feat: add
bounded Steam two-source report`) has sole parent
`7e9d1d19a17d0de134dd4c39133169066825bd38`, tree
`1c4e09095037896f981e4aa84b1816f4668fa1c0`, and exact 46-file / 6,821-
insertion / 361-deletion scope. Clean primary `main` fast-forwarded and first-
pushed only `main` as `7e9d1d1..9d74a22`; local `main`, `origin/main`, direct
remote, and GitHub connector commit read-back aligned. The feature branch remains
local-only, unpushed, and remote-absent. No pull request, tag, or GitHub Release was
created. This compact correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

### Phase 6G-G9B.1 — Steam Age-Gate Redirect Classification and Compatibility Decision

Phase 6G-G9B.1 remains complete as the 2026-08-07 historical `docs-only /
planning-only / product-and-architecture compatibility decision / human-in-the-
loop source-continuation contract` slice. Its decision-time authority is
[the G9B.1 decision](docs/phase_6g_g9b_1_steam_age_gate_redirect_classification_and_compatibility_decision.md).
Its historical selected outcome was **Outcome 1 — User-assisted challenge
completion with local HTML handoff is eligible; automated challenge bypass is
not approved.** G9B.1.1 supersedes only its preferred handoff architecture, not
its human-challenge, safety, privacy, provider-risk, or non-capability boundaries.

The shipped seventeenth operation remains unchanged. Its direct Steam request
still uses no redirect follow, Cookie, ambient proxy, authentication, or retry;
every current `3xx` remains `source_redirect_rejected`, stops before OpenAI, and
publishes no partial report. The user-supplied AppID `3768760` / `007 First Light`
observation establishes only that this existing safe category occurred and that
no OpenAI calls were observed after source acquisition stopped. It is not a
formal live checkpoint, does not prove the redirect target was an age gate, and
does not make that title supported.

The future classifier may emit planned category `source_age_gate_required` only
for one singleton `Location` whose explicitly approved redirect status, HTTPS or
safe same-origin resolution, exact `store.steampowered.com` host, absent
userinfo/port/query/fragment/percent-encoding/repeated slash, exact
`/agecheck/app/{same_positive_uint32_app_id}/` path, and submitted-AppID equality
all pass. It follows no redirect, parses no redirect body, and creates or accepts
no Cookie. Suggested status is `409`; every other redirect remains
`source_redirect_rejected`.

At G9B.1 decision time, the sole recommended next runtime slice was **Phase
6G-G9B.2 — User-Assisted Steam Product-Page HTML Import for Age-Gated Titles
MVP**. G9B.1.1 supersedes that phase name and the manual-file-only primary
contract. The historical planned separate eighteenth operation was
`POST /api/research-reports/igdb-steam-store-profile/user-page`: the user manually
completes provider access in an ordinary external browser, saves exactly one
bounded HTML-only file, and explicitly uploads it to a zero-Steam-request import
route. The route would reacquire exact-ID IGDB, reuse the production Steam parser
and AppID/title/canonical/structure checks, retain the same two-source 18-draft
and two-call report bounds, publish atomically with explicit user-supplied
provenance, and delete raw HTML after request-scoped projection. That method is
now only a separately approval-gated optional fallback, not the primary G9B.2
method or a closure criterion.

Age gate, CAPTCHA/anti-automation challenge, and regional/account/payment-linked
age assurance remain distinct. The application will not solve or classify
CAPTCHA images, submit a fabricated date of birth, automate provider forms or
clicks, import or replay Cookies/session state, request Steam credentials or
Steam Guard, operate an account or embedded/automated browser, process payment or
one-time-code data, use a proxy/alternate region, or invoke an undocumented or
third-party fallback. Authenticated/payment-linked age assurance remains planned
`source_age_assurance_unsupported` with no continuation path.

Current first-party Valve/Steam agreement, privacy, account-security, Store age-
gate, and UK age-assurance materials informed these conservative boundaries.
They establish neither provider permission nor a stable Store machine contract;
automation and reuse risk remains unresolved. “小黑盒” is retained only as a
user-supplied pause → human action → continue UX analogy. G9B.1 adds no runtime,
route, error category, upload, browser action, API/schema/frontend behavior,
source success, persistence, history, credential handling, or target-user/product
acceptance.

Material delivery is complete at commit
`4794dc1e0c944f87b2febb7b0db5ca53e46bd893` (`docs: decide Steam age-gate
compatibility path`). The non-merge commit has sole parent and verified pushed
baseline `dc382b69ab366de5bdb3bac7329351a1f512cdc0`, tree
`12860877e490298480fed6b338d790ac16b920cf`, and exact four-Markdown-file /
527-insertion / 49-deletion scope. Heading hierarchy, code fences, tables,
relative links, duplicate headings, UTF-8 without BOM, LF/final-LF, trailing
whitespace, file mode, wording/scope inventories, complete staged diff, and
`git diff --check` gates passed. Ruff, mypy, pytest, CLI, FastAPI, frontend,
browser, real Chrome 200%, download, native Save As, and provider/live-source
gates were omitted—not passed—because this slice changes no runtime.

Clean primary `main` fast-forwarded and first-pushed only `main` from
`dc382b69ab366de5bdb3bac7329351a1f512cdc0` to the material commit. Local
`main`, `origin/main`, direct remote `main`, and GitHub connector read-back all
aligned at the material commit after that push. The feature branch remains
local-only and unpushed; no pull request, tag, or Release was created. This
compact correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded.

### Phase 6G-G9B.1.1 — Browser-Assisted Steam Page Handoff Authority Amendment

Phase 6G-G9B.1.1 is an approved `docs-only / planning-authority correction /
browser-extension contract formalization / zero runtime / zero operation / zero
live request` slice. Its canonical authority is
[the G9B.1.1 amendment](docs/phase_6g_g9b_1_1_browser_assisted_steam_page_handoff_authority_amendment.md).
It preserves G9B.1 as historical authority for the user-completed challenge,
no automatic age-form, no fabricated date of birth, no CAPTCHA/OCR/challenge
solver, no Cookie/session/account/payment import, no automated browser, no proxy
or region bypass, privacy, evidence, provider-risk, and provider-permission
boundaries. It supersedes only the manual-file-only preferred handoff, former
extension deferral, old G9B.2 phase name/manual-file contract, and manual upload
as a primary or mandatory UX.

The selected future architecture is a cross-browser WebExtension with Chrome and
Edge first on Windows 11 localhost/single-user, one shared Chromium Manifest V3
build, retained Firefox core portability for a separate port, and separately
gated Safari packaging/distribution. Ordinary localhost or deployed React cannot
read another-origin Steam tab's DOM; CORS and Vercel hosting do not grant that
access. An explicit active-tab WebExtension is therefore the selected bridge.
Manual HTML-only handoff is an optional product fallback whose runtime remains
separately approval-gated; it is not primary, mandatory, or part of G9B.2 closure.

The future eligible runtime is **Phase 6G-G9B.2 —
Chrome/Edge WebExtension-Assisted User-Completed Steam Product-Page Handoff
MVP**, classified as `full-stack bounded local runtime / Chrome-Edge-first
cross-browser WebExtension
architecture / explicit active-tab user action / React-mediated transfer / sole
eighteenth operation / current-response-only / no challenge automation / no
browser-session import`. G9B.1.1 makes that slice eligible for separate explicit
approval only; it does not approve or implement it.

The planned Chromium permissions are exactly `activeTab` and `scripting`, with
optional `http://127.0.0.1:5173/*` permission for the exact paired GMI frontend,
one explicit popup action, and a Manifest V3 module service worker. Planned
protocols are `gmi_steam_page_handoff_v1` and
`steam_store_browser_parser_capsule_v1`; planned extension version starts at
`0.1.0`. There is no persistent Steam host permission, `tabs`, Cookie, history,
storage, network-observation, Native Messaging, persistent content script,
background capture, generic command API, or direct extension-to-backend request.

The planned user journey requires the existing direct action, exact future
`source_age_gate_required`, explicit **Prepare browser handoff**, explicit **Open
Steam page for manual verification**, manual completion of every provider step,
opening the extension popup, and then explicit **Send current Steam page to
GMI**. Popup open alone does not capture. The extension validates the exact final
Store URL/AppID before and after top-frame capture, constructs one bounded parser-
preserving sanitized capsule, and relays it only to the exact paired GMI React
tab. React adds its memory-only pairing secret and remains owner of the ordinary
API request/report lifecycle.

The planned sole eighteenth method/path remains
`POST /api/research-reports/igdb-steam-store-profile/user-page`, but it is now a
strict JSON `begin` / `submit` / `cancel` union rather than multipart. A five-
minute process-memory eligibility grant precedes one ten-minute process-memory
pairing with random `pairing_id`, `pairing_token`, and `bridge_nonce`; the backend
stores only the token digest and enforces single use, expiry, composite/revision/
protocol binding, and replay failure. Submit immediately releases the hostile raw
capsule reference after authoritative Python-parser projection, reacquires IGDB,
and reuses the existing ordered two-source, 18-draft, required-Steam-fact,
exactly-one-extraction, exactly-one-primary-selection, atomic current-response
core. Future success uses
`research_report_igdb_steam_store_browser_page_run` with explicit browser-
assisted provenance and no retained raw capture.

Future redirect eligibility is frozen to `301`, `302`, `303`, `307`, and `308`
only when singleton nonempty `Location`, 2,048-ASCII-byte/control-character,
safe URL, exact Store host, absent userinfo/port/query/fragment/percent encoding/
repeated slash, exact `/agecheck/app/{same_appid}/`, and AppID-equality checks all
pass. Only then may planned `source_age_gate_required` with suggested `409` apply.
No redirect or second redirect is followed, no redirect body is parsed, no Cookie
is created or accepted, OpenAI does not start, and no partial report is published;
every other `3xx` remains `source_redirect_rejected`.

Current shipped runtime remains exactly unchanged at pushed-main baseline
`ee61494cffb41fc4a3d6993b4eed87510f04ed49` (`docs: record Phase 6G-G9B.1 push
status`), tree `47c6d93f4c88c3facbae9cf51d263b89b22cd8f7`, sole parent
`4794dc1e0c944f87b2febb7b0db5ca53e46bd893`. There are exactly seventeen
FastAPI method/path operations. Direct
`POST /api/research-reports/igdb-steam-store-profile` retains its strict five-
field request, `research_report_igdb_steam_store_profile_run`, one fixed no-query
Steam Store GET, `follow_redirects=False`, `trust_env=False`, no authentication,
no accepted Cookie, no retry, no proxy, and no fallback. Every current `3xx`
remains `source_redirect_rejected` before OpenAI. IGDB-first/Steam-second source
order, the 18-draft budget, one extraction plus one primary selection, and
current-response-only behavior remain unchanged. There is zero HTML, binding,
source-snapshot, Project-Record, or report-history retention.
`automatic_research_report_v1`, `general_game_report_v1`, and schema
`3c.3` also remain unchanged. No Steam search, discovery, auto-match, generic URL
fetch, or provider-permission claim is added.

No Steam/provider request, browser experiment, extension install/sideload,
browser permission, challenge interaction, Cookie/session/profile read,
credential read, or runtime gate occurred in G9B.1.1. The exact next action is:
**G9B.2 runtime is now eligible for a separate explicit approval, but it has not
been approved or started by G9B.1.1.**

Material delivery is complete at
`1360933ce112b5d95af0881273f2ee2993e49271` (`docs: amend Steam browser
handoff authority`), with sole parent
`ee61494cffb41fc4a3d6993b4eed87510f04ed49`, exact tree
`589bf5c879f098fdc30dd7164d0312f06e2c1727`, and exact five-Markdown-file /
935-insertion / 54-deletion scope. The new canonical document has blob
`a73695ce297708a6eb54778994fa8fa087100ef5` and SHA-256
`37bdd879ea3cb0c83ef6d91c0df69f13041e138ca9fae65e0ac75051bebfc0b8`.
Changed-path allowlist, complete-diff review, required-authority wording,
current/future capability, historical supersession, public stale-authority,
heading hierarchy, duplicate-heading, balanced-fence, table integrity, relative-
link, private-path/secret-like, strict UTF-8 without BOM, LF/final-LF, trailing-
whitespace, mode, staged-tree, cached-diff, and `git diff --check` gates passed.
Ruff, mypy, pytest, CLI, FastAPI, frontend, extension, browser, real Chrome/Edge,
provider, and live-source gates were omitted—not passed because this was a pure
Markdown authority slice.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `ee61494..1360933`. Local feature, local `main`, primary `HEAD`, fetched
`origin/main`, direct remote `main`, GitHub latest commit, and the exact one-
commit/five-file connector comparison aligned at the material commit after that
push. The feature branch remains local-only and unpushed; no pull request, tag,
or GitHub Release was created. This compact correction changes exactly this file
and `docs/history/milestone_history.md`; its own final pushed SHA is intentionally
not self-recorded.

### Phase 6G-G9B.2 — Chrome/Edge WebExtension-Assisted User-Completed Steam Product-Page Handoff MVP

This approved `full-stack bounded local runtime / Chrome-Edge-first cross-browser
WebExtension architecture / explicit active-tab user action / React-mediated
transfer / sole eighteenth operation / current-response-only / no challenge
automation / no browser-session import` slice implements the exact bounded runtime
selected by G9B.1.1. Its current contract is
[the G9B.2 runtime contract](docs/phase_6g_g9b_2_chrome_edge_webextension_assisted_user_completed_steam_product_page_handoff_contract.md).
G9B.1.1 remains historical planning authority; its decision-time future wording
does not override the shipped G9B.2 contract.

Direct G9B remains the seventeenth operation and retains its ordinary success bytes
and all non-eligible failure behavior. Only one singleton, bounded ASCII,
same-AppID `/agecheck/app/{appid}/` redirect under status `301`, `302`, `303`,
`307`, or `308` becomes `source_age_gate_required` / `409`. It is not followed,
its body is not parsed, no Cookie is accepted, OpenAI does not start, and the outer
service creates a five-minute exact-composite process-memory eligibility grant only
after provider preflight, exact IGDB reacquisition/title parity, and token cleanup.

One app-instance coordinator owns that grant, one ten-minute single-use pairing,
and bounded consumed/cancelled tombstones until original expiry. It uses monotonic
TTL authority, aware-UTC display expiry, cryptographically generated canonical
pairing ID/token/bridge nonce, SHA-256 digest-only backend token storage, constant-
time comparison, thread-safe atomic transitions, and no filesystem, database,
browser storage, environment secret, or network edge. Direct and browser-assisted
limited-report runs share one full-run guard.

The sole eighteenth operation is
`POST /api/research-reports/igdb-steam-store-profile/user-page`. It accepts only
strict, size-bounded, duplicate-key-rejecting UTF-8 JSON for `begin`, `submit`, or
`cancel`, and every response is `Cache-Control: no-store`. Begin consumes the exact
grant with zero provider/source/parser call. Submit validates the unconsumed
pairing, preflights the report provider before consumption, then consumes before
final URL/capsule projection, reacquires and cleans up exact-ID IGDB, and invokes
the unchanged two-source core exactly once. Cancel invalidates atomically with zero
provider/source/parser/report call. Replay, expiry, stale composite, wrong page,
unsupported age assurance, bounds, identity, structure, busy, provider, citation,
and export failures remain safe and disclose no token, nonce, Location, capsule,
DOM excerpt, Cookie, local path, or stack trace.

`webextension/` ships `GMI Steam Page Handoff` version `0.1.0` as one Chromium
Manifest V3 production build shared by unpacked Chrome and Edge. Its permissions
are exactly `activeTab` and `scripting`, plus optional exact
`http://127.0.0.1:5173/*` host access requested from the explicit **Send current
Steam page to GMI** click. It has no `tabs` permission, Steam host permission,
Cookie/history/storage/request-observation/native-messaging/download/clipboard
permission, persistent content script, broad URL access, fetch/XHR, backend call,
or background observation. Popup open alone does nothing. One stateless service-
worker action validates the active final product URL before/during/after top-frame
capture, builds one inert allowlisted `steam_store_browser_parser_capsule_v1`,
requires exactly one paired React marker, and posts once to the exact GMI origin.
The isolated `chromium-test` build substitutes only a fixed loopback fixture
identity for fully fake/offline browser acceptance and cannot enter production
entrypoints or the production bundle.

React keeps the direct Generate action primary. Exact age-gate detection preserves
the selected object, Steam binding, and compatible prior result, then exposes only
explicit Prepare, clean Steam-page open, cancel, and user-declared unsupported-
assurance controls. The plaintext pairing token lives only in a non-rendered ref;
the hidden marker carries only protocol, pairing ID, bridge nonce, AppID, revision,
and expiry. A same-window/same-origin listener exists only while waiting, validates
the exact token-free bridge message, and submits through the ordinary API client.
Success publishes the distinct
`research_report_igdb_steam_store_browser_page_run` result and exact
`source_handoff`; failure/expiry/invalidation clears local secret/capsule state,
preserves a compatible prior result, and requires a new direct outcome. No handoff
state is written to URL, history, localStorage, sessionStorage, or IndexedDB.

Python remains final authority for capsule allowlist, final URL/AppID, canonical/OG
identity, language, title parity, short description, About structure, and bounded
text. The result keeps IGDB-first/Steam-second Source Records, the 18-draft cap,
one required Steam fact, exactly one extraction plus one primary selection,
`store=False`, unchanged public schemas, and atomic publication. Raw capsule
references are released immediately after bounded projection and are not placed in
Source Records, facts, claims, audit, downloads, Project Records, or history; no
cryptographic secure-erasure claim is made. Browser-assisted provenance states
that access was completed manually outside GMI, the backend did not fetch the
accepted page, GMI observed/automated no challenge, imported no Cookie/session/
account state, and retained no raw capture.

Pushed delivery status (2026-08-08): material commit
`34668b42caac16ef8e4f79fb5b610e4895e2c9cc` (`feat: add Steam browser page
handoff`) has sole parent `0dd35dfa091994559b5d7f06cb863dae0e364647`, tree
`67d34af95730994df18f0f909a035242c2255cb2`, and exact 79-file / 7,745-
insertion / 137-deletion scope. The new runtime contract is blob
`426ac0aa9134d38a8caebee839204372c379d1bf`, SHA-256
`7c3e281adb68d9a9e51d492a1e11a206d80aeadbbd19677d0f24717f47bdd48a`;
the production Chromium manifest is blob
`f9584a9de9ec1505f6b9619ad32a0d03780bd023`, SHA-256
`ffba613f72bd52ba5b92cd7eca3d1601641fee38846b2b59a450cb9572dcfda2`.
Protocol/capture/coordinator/capsule-validator SHA-256 values are respectively
`d97b0c7ba99d590730b939e5ffdcc54e186aa92e083a582ce7394c4e7aa7ac81`,
`6aae59d4c59820bd72e8303ecff2565ec97ae2172a327d408c949daa2c03bbd8`,
`aff24f78c1b36c1942f9304953034adaf4060790491f273e5f9d7f47e8c39b95`,
and `11354e41c272af3433e39cd2281642b2e247c04846e1d763f5355f8533cda68c`.

Exact-commit verification passed: 314 focused Python tests; clean and hostile
1,306-test full pytest; Ruff format/lint over 148 files; strict mypy over 148
source files; scrubbed fixture-default CLI list/run; exact 18-operation inventory;
G2/G4/direct-G9B/schema compatibility; frontend typecheck, 17 focused tests,
canonical 42-file / 742-test Vitest, and 607-module production build; and
WebExtension typecheck, 11-file / 47-test Vitest, production build, test build,
manifest/bundle isolation, and static privacy/security gates. All external temp
roots and local servers/processes were removed.

Real unpacked production permission/load inspection passed in Google Chrome and
Microsoft Edge for version `0.1.0`: only `activeTab`, `scripting`, and optional
`http://127.0.0.1:5173/*`; popup open alone captured nothing. The isolated
offline harness completed the full explicit age-gate -> begin -> active-tab Send
-> React -> submit -> browser-result flow in both browsers. Chrome separately
completed exact 320/390/640 CSS-pixel flows without horizontal overflow,
clipping, overlap, lost function, duplicate ID, console warning/error, or stale
marker. Real Chrome page zoom was set to 200% by the user and visibly confirmed
in the browser UI. The coding agent then performed the required in-page
interaction, focus, reflow, console, and network acceptance under that user-
established zoom state. The 203-event synthetic ledger contained only loopback
fixture/FastAPI/Vite traffic and zero external-provider event; no live Steam,
Twitch, IGDB, OpenAI, or Wikidata request occurred. Markdown/JSON actions were
activated in Chrome and Edge, while exact filename/MIME/Blob bytes are automated-
test evidence; no native Save As or disk read-back is claimed.

Clean local `main` fast-forwarded and first-pushed only `main` as
`0dd35df..34668b4`. Local main, `origin/main`, direct remote main, and GitHub
connector read-back aligned at the material commit; connector compare reported
ahead one / behind zero and the exact 79 paths. The feature branch remains local-
only; no remote feature branch, PR, tag, or Release was created, and existing tag/
Release identities were unchanged. This compact correction modifies exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own final pushed
SHA is intentionally not self-recorded. Manual HTML fallback, Firefox, Safari,
extension-store distribution, deployment, auth, multi-user/distributed pairing,
history, broader sources, and live-provider acceptance remain unimplemented and
separately gated.

### Phase 6G-G9B.2.1 — WebExtension Parser-Candidate Parity and Ignored-Subtree Exclusion Correction

This approved `bounded runtime contract correction / WebExtension capture
semantics / cross-language parser-parity regression closure / public-authority
cleanup / no new operation / no permission expansion / no provider request`
slice closes one G9B.2 semantic blocker. Its stable authority is
[the G9B.2.1 correction contract](docs/phase_6g_g9b_2_1_webextension_parser_candidate_parity_and_ignored_subtree_exclusion_correction.md),
read with the unchanged G9B.2 architecture/runtime contract.

The exact approved baseline is pushed `main`
`12252ff7ee3d107cfd907ef1b2d33e724cf632f8`, title
`docs: record Phase 6G-G9B.2 push status`, tree
`8ffb3cf2eb032c5f1a127fa206c1b6aaf22f8f48`, sole parent
`34668b42caac16ef8e4f79fb5b610e4895e2c9cc`. At that baseline the production
capture blob is `d30457706c54367432bb86dafa0512ae6d250a75`, the production
Python Steam parser blob is `b24ee2a3d331e7ed4931d7993d3f139a2e77b99e`,
and the production Chromium manifest blob is
`f9584a9de9ec1505f6b9619ad32a0d03780bd023`.

The root cause is an exact TypeScript/Python observation mismatch: capture accepted
only exact lowercase `rel="canonical"` and exact lowercase `name|property="og:url"`,
while Python observes nonempty canonical markers after ASCII-whitespace tokenization
and case folding and observes one nonempty content candidate per OG-bearing meta
element after complete-value case folding. Capture could therefore drop a second
candidate and turn fail-closed ambiguity into false success. Candidate-element
`textContent` and an incomplete About forbidden set could also reintroduce text
from Python-ignored subtrees, especially `noscript`, into report input.

G9B.2.1 changes only
`webextension/src/capture/captureCurrentPage.ts` in production. The injected
function now preserves every nonempty Python-observable canonical and OG candidate
in DOM order and multiplicity, emits one OG candidate per source element, omits
empty values, performs no deduplication or selection, and excludes the exact Python
ignored-tag subtree set from title, short-description, and About capture. A shared
checked-in manifest drives accepted marker/empty-candidate cases and duplicate/
foreign hostile cases through real TypeScript capture, inert capsule validation,
and the production Python parser.

The API remains exactly eighteen method/path operations. The user-page route,
strict begin/submit/cancel shapes, grant, pairing, five-/ten-minute TTLs, token/
nonce/digest/replay lifecycle, extension journey, React lifecycle, production
Python parser, capsule validator/protocol, direct G9B, G4, G2, public schemas,
18-draft budget, exactly one extraction plus one primary selection,
`provider_call_count=2`, `store=False`, current-response-only behavior, privacy,
retention, and no-history boundaries remain unchanged. The production extension
remains Manifest V3 version `0.1.0` with only `activeTab`, `scripting`, and optional
`http://127.0.0.1:5173/*`.

Delivery requires fully fake/offline TypeScript/Python raw-source-to-capsule parity,
current parser/capsule/handoff and G2/G4/direct-G9B compatibility, exact eighteen-
operation inventory, Ruff, strict `src tests` mypy, clean and hostile full pytest,
fixture-default CLI, complete frontend regression, complete WebExtension suite and
both builds, production/test isolation, protected-file blob identity, static
privacy/security, and clean external-temp cleanup. Because capture changes, the
exact production and test builds must also pass separate real unpacked Chrome and
Edge permission/load inspection and full corrected-fixture offline handoff. No
live Steam, Twitch, IGDB, OpenAI, Wikidata, provider challenge, Cookie/account
state, or external network event is authorized.

The material commit is `e2ecf47521184d469957a34ada5c5c85c2a7cac1`, title
`fix: preserve Steam browser parser parity`, tree
`3bb55b101b603634e9b91259e87ee28748b56417`, sole parent
`12252ff7ee3d107cfd907ef1b2d33e724cf632f8`, with an exact 23-file / 730-
insertion / 40-deletion scope. The corrected capture blob/SHA-256 is
`754f4170f550426ae23a334876cc678a127807a6` /
`1ae8625c8fad5f1bdc9c8f65855df56e5d349cee95d52d3b43da4b2e109ba2a7`.
The unchanged production Python parser blob remains
`b24ee2a3d331e7ed4931d7993d3f139a2e77b99e`; the unchanged production
manifest blob/SHA-256 remains `f9584a9de9ec1505f6b9619ad32a0d03780bd023` /
`ffba613f72bd52ba5b92cd7eca3d1601641fee38846b2b59a450cb9572dcfda2`.
The shared parser-parity manifest blob/SHA-256 is
`230a55466f901e99bae84ea8233e0e069ec486ed` /
`5efca05da2eae9f32348e3c704372a5f7ca12499ff8524a5d0b3ad30ef0f3da3`;
its main Steam fixture and expected capsule SHA-256 values are respectively
`c63e6f993748f142f32d007072865d972a52364ea8efb8a8a5c9ee5aa3d8f3d4`
and `92b08fa2c62a654c687c346792e403219a18a7f89fe27fc4a3a54bfe780ce6bc`.

Exact material-tree gates passed six focused cross-language parity tests, Ruff
format over 229 files, Ruff lint, strict mypy over 149 sources, clean and hostile
1,311-test full pytest runs, 59 exact compatibility tests, the zero-call fixture-
default CLI, the complete 12-file / 52-test WebExtension suite and both extension
builds, frontend typecheck, the canonical default-parallel 42-file / 742-test
Vitest suite, and the 607-module frontend build. The frontend test command
completed successfully and advanced to the build; only its outer combined shell
wrapper reached the 600-second tool wait after all successful test output. Exact
tree identity proved all 15 production extension build files byte-identical to
the browser-frozen build and zero protected UI/config/request/marker diff.

Real unpacked production-package acceptance passed independently in Chrome and
Edge. Each browser exposed only `activeTab`, `scripting`, and the optional exact
local GMI origin, completed the full corrected-fixture offline handoff, produced
two provider calls with ordered IGDB ID `1942` then Steam AppID `1145360` Source
Records, retained browser-handoff provenance, showed no `OFFLINE_*` token in the
report, evidence, Markdown, or JSON, and had zero console warning/error. The
ledger was local-only and no live provider was contacted. Chrome's first send
correctly failed after the ten-minute pairing expired; a fresh pairing succeeded
without contract bypass. Backend state was reset before the independent Edge run.
Responsive and real-Chrome-200% evidence is reused from G9B.2 only after the exact
UI/config/request/marker identity proof; that reuse is not a new 200% pass.

Clean local `main` fast-forwarded and first-pushed only `main` as
`12252ff..e2ecf47`. Local main, `origin/main`, direct remote main, and GitHub
connector read-back aligned at the material commit; connector compare reported
ahead one / behind zero with the exact 23 files. The feature branch remains local-
only; no remote feature branch, PR, tag, or Release was created, and the 14-tag
inventory remained unchanged. This compact correction modifies exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own final pushed
SHA is intentionally not self-recorded.

Phase 6G-G9B.2 semantic closure is accepted. The WebExtension now preserves
production Python canonical/OG candidate semantics and excludes parser-ignored
subtrees without changing the eighteen-operation, permission, API, pairing,
React, report, privacy, or retention contracts. Manual HTML fallback, Firefox,
Safari, store distribution, deployment, authentication, multi-user/distributed
pairing, history, broader sources, provider permission, and live-provider
acceptance remain currently unimplemented; each remains separately gated.

The later G9B.2.2 review identified a narrower Unicode attribute-whitespace gap;
the G9B.2.1 paragraph above remains its historical delivery record, while current
semantic closure is governed by the following bounded correction.

### Phase 6G-G9B.2.2 — Python-Exact Attribute-Whitespace Candidate Observation Parity Correction

This approved `bounded runtime contract correction / WebExtension capture
semantics / Python–ECMAScript attribute-whitespace parity / cross-language parser-
parity regression closure / public-authority cleanup / no new operation / no
permission expansion / no provider request` slice corrects the remaining G9B.2
semantic blocker. Its stable authority is [the G9B.2.2 correction contract](docs/phase_6g_g9b_2_2_python_exact_attribute_whitespace_candidate_observation_parity_correction.md),
read with G9B.2 and G9B.2.1.

The exact approved baseline is pushed `main`
`0496dc44f951742df4fdd352252360b18d4c6452`, title
`docs: record Phase 6G-G9B.2.1 push status`, tree
`151494800634343db343d52f3442bc29eb7434f8`, sole parent
`e2ecf47521184d469957a34ada5c5c85c2a7cac1`. GitHub connector, fetched
`origin/main`, direct remote `main`, and local `main` aligned at that baseline;
there was no moved-main range.

The blocker is the nonidentical ECMAScript `trim()` and Python `str.strip()`
whitespace sets. JavaScript strips `U+FEFF` while Python does not; Python strips
`U+001C`–`U+001F` and `U+0085` while JavaScript does not. The injected capture now
uses one explicit supported-Python whitespace predicate and two-ended BMP code-unit
scan for attribute emptiness and canonical-`rel` edges. Internal canonical tokens
remain ASCII-whitespace-only. OG markers remain complete-original-value
comparisons, and accepted candidate values remain exact, ordered, and multiple.

The shared parser-parity manifest owns auditable numeric/JSON-escaped Python strip
and non-strip points plus seven new hostile cases: `U+FEFF` duplicate canonical and
OG rejection, Python-only-whitespace candidate emptiness, Python-only canonical-
`rel` edges, internal Python-only-whitespace non-tokenization, non-stripped
`U+FEFF` canonical marker, and unchanged OG complete-value comparison. The
existing marker, empty, duplicate, foreign, and ignored-
subtree cases remain. TypeScript runs the real production capture; Python runs the
same manifest-owned source and expected capsule through the unchanged capsule
validator and production parser.

Only `webextension/src/capture/captureCurrentPage.ts` changes production behavior.
The API remains exactly eighteen method/path operations; the user-page protocol,
strict begin/submit/cancel shapes, grant/pairing lifecycle, React, Python parser,
capsule validator, manifests/permissions, direct G9B, G4, G2, public schemas,
18-draft/two-provider-call/`store=False` report path, atomic publication, current-
response-only behavior, privacy, retention, and no-history boundaries remain
unchanged. Production permissions remain only `activeTab`, `scripting`, and the
optional exact local GMI origin.

Material commit `6c9fbca8dab1bae2403a21410e3e1b51938d49ed`, title
`fix: match Python attribute whitespace semantics`, has tree
`5383f32a1f601adbbbadd2468825620f1b67eb5a`, sole parent
`0496dc44f951742df4fdd352252360b18d4c6452`, and exact 14-file / 607-insertion /
31-deletion scope. The corrected capture blob/SHA-256 is
`3c994b21a5b366bf8f6d29174f5cff589ad51b65` /
`169d281f8a6c3786ff74022bf3e179734cefa26d62c875bc0405ecf24d32892f`;
the shared manifest blob/SHA-256 is
`7ecd44c37203437164c9d636e50c47900dd61b8b` /
`3d16e15f6f87b8184083feb35f4acf87a6372dc46aaa010f445418e12cf4ff61`;
and the new contract blob/SHA-256 is
`78210f48ac809d249a627c4618e6598e93c95d83` /
`7b7ce7106dafe462ab39af88cff93796fc30724a887b614a01398176bc1fa29c`.
The production parser and capsule validator remain exact at blobs
`b24ee2a3d331e7ed4931d7993d3f139a2e77b99e` and
`c8ba54e994067f92ad76c984b3d73c45f8e2be7f`; the production manifest remains
blob/SHA-256 `f9584a9de9ec1505f6b9619ad32a0d03780bd023` /
`ffba613f72bd52ba5b92cd7eca3d1601641fee38846b2b59a450cb9572dcfda2`.

Exact material-tree and post-merge gates passed the 13-case TypeScript and
27-case Python focused parity coverage, 294 focused Python compatibility tests,
Ruff format over 153 files, Ruff lint, strict mypy over 149 sources, and clean plus
hostile-synthetic full pytest at 1,320 tests each with one existing Starlette
deprecation warning. Fixture-default CLI produced the v1 automatic/general report
with twelve sections, six Source Records, zero provider calls, and no Project
Record/history. The WebExtension passed typecheck, the complete default-parallel
12-file/60-test Vitest suite, the 13-module production build, and the 15-module
offline-acceptance build. The byte-identical frontend passed typecheck, the
canonical default-parallel 42-file/742-test Vitest suite, and the 607-module build
with only the existing chunk advisory. Exact eighteen-operation, G2/G4/direct-G9B,
user-page, pairing, schema, two-call, `store=False`, no-retention, permission,
encoding/EOL/mode, protected-tree, and static security gates passed.

Real unpacked Chrome and Edge independently passed production package inspection,
the Python-only-whitespace accepted flow, and the `U+FEFF` duplicate-candidate
`source_structure_changed` rejection on the exact material tree. Each accepted run
published IGDB first and Steam second with exactly two fake report-provider calls;
each rejected run retained the second exact `U+FEFF` candidate, published no partial
report, and made no post-parser IGDB/extraction/selection call. Both browsers had
clean app/fixture consoles, no hostile sentinel, raw capsule, or `OFFLINE_*`
leakage, and separate backend state/pairings. One initial Chrome fixture used the
HTML numeric-reference legacy mapping for `U+0085`; it was correctly classified as
a harness-encoding rejection, then replaced by an actual code-point fixture before
the independent accepted run. The ledger was loopback-only: 16 Chrome backend
requests, 11 Edge backend requests, and four local fixture GETs, with zero live
Steam, Twitch, IGDB, OpenAI, Wikidata, DNS, or other external-provider event.
Responsive 320/390/640 and real-Chrome-200% evidence was reused after exact
frontend/CSS/package/config/API-client/marker/message identity proof and is not a
new pass. All test/browser servers, processes, sessions, fixtures, and owned temp
roots were stopped or removed.

Clean `main` fast-forwarded without a merge commit and first-pushed only `main`
`0496dc4..6c9fbca`; local `main`, fetched `origin/main`, direct remote, and GitHub
connector commit/diff read-back aligned at the material commit. The feature branch
remains local-only and unpushed. This compact correction is limited to
`PROJECT_HANDOFF.md` and the milestone ledger; its own final pushed SHA is
intentionally not self-recorded.

G9B.2 semantic closure is accepted only after both G9B.2.1 and this G9B.2.2
correction. Exactly eighteen operations, production permissions, capsule protocol,
Python parser/validator, pairing, React, public schemas, 18-draft/two-call/
`store=False` report behavior, privacy, retention, and history boundaries remain
unchanged. Manual HTML fallback, Firefox/Safari, extension-store distribution,
deployment, authentication, multi-user operation, broader sources, provider
permission, and live-provider acceptance remain unimplemented and separately
gated. No remote feature branch, PR, tag, or Release was created or changed.

### Phase 6G-G7.1 — Identity Candidate Provenance and Current-Route Role Clarification

This approved `bounded backend-and-frontend identity runtime hardening /
candidate-specific provenance and current-route role clarification / no
operation expansion` slice was delivered from exact pushed `main`
`0faab3b7f986c3b1bfa8879f0ca4fff7f004b514`, title
`docs: record Phase 6G-G10B.3.1 push status`, tree
`ef7ca748d6a1a126223d9060161326358f267360`, and sole parent
`e6316126e177dedf786f4be450aeaa675a7468d7`. Native Git, direct remote,
GitHub connector, local `main`, `origin/main`, and `FETCH_HEAD` aligned at that
baseline; the primary worktree was clean, and the final pre-merge fetch proved
that pushed `main` had not moved.

The additive strict IGDB provenance shape is now `provider`, positive
`source_game_id`, exact provider-wide `information_url`, and `entity_url: string
| null`. The adapter derives the entity URL only from the already-returned,
validated provider slug when it exactly matches
`[a-z0-9]+(?:-[a-z0-9]+)*`, producing only
`https://www.igdb.com/games/<slug>`. Missing or safe non-linkable slugs keep the
candidate and publish `null`; unsafe provider text retains the existing
fail-closed projection. `IGDB_FIELDS`, the query, transport, token lifecycle,
one-request count, provider order, and candidate ranking remain unchanged.

React now separates provider-wide **About Wikidata** / **About IGDB** links from
candidate-specific exact QID and IGDB-record links. A null IGDB entity URL renders
neutral unavailable copy and no anchor or homepage fallback. Candidate anchors
use distinguishing names, `_blank`, and `noopener noreferrer`; rendering or
selection never follows or fetches them. The manual title fallback moved from the
primary action row into the keyboard-operable **Can't find the right game?**
disclosure with explicit current-report limitation copy. Manual-title and
Wikidata actions confirm title scope, clear automatic-report-only selection
through existing ownership, and route request-free to Advanced → Manual research
with the existing announcement and heading-focus contract. IGDB selection stays
on the primary route, creates only the existing exact-ID volatile report object,
focuses the confirmed heading, and exposes **Continue to profile report** while
generation remains a separate explicit action. Manual/Wikidata confirmed states
instead expose **Open Manual research** plus **Change game**.

Material commit `d8921831f646d1913b381ca3308f1cf744850bc6`
(`fix: clarify identity candidate provenance`) has sole parent
`0faab3b7f986c3b1bfa8879f0ca4fff7f004b514`, tree
`f116719f398a240ba5c4afb957669c9a95286529`, and exact 21-file /
610-insertion / 84-deletion scope: `AGENTS.md`, `README.md`,
`docs/architecture.md`, `docs/demo_walkthrough.md`,
`docs/project-positioning.md`,
`docs/provider_neutral_progressive_identity_search_contract.md`,
`frontend/src/App.test.tsx`, `frontend/src/App.tsx`,
`frontend/src/ManualIntakeCandidateCards.test.tsx`,
`frontend/src/ManualIntakeWorkspace.test.tsx`,
`frontend/src/ManualIntakeWorkspace.tsx`,
`frontend/src/ProgressiveGameIdentityPanel.module.css`,
`frontend/src/ProgressiveGameIdentityPanel.test.tsx`,
`frontend/src/ProgressiveGameIdentityPanel.tsx`,
`frontend/src/gameIdentity.test.ts`, `frontend/src/gameIdentity.ts`,
`frontend/src/igdbCandidatePresentation.test.ts`,
`src/game_market_intel/identity/igdb.py`,
`src/game_market_intel/identity/models.py`,
`tests/integration/test_backend_game_identity_api.py`, and
`tests/unit/test_game_identity.py`. All committed blobs matched the
tested/browser-accepted worktree blobs; every file remained mode 100644, strict
UTF-8 without BOM, LF, and final-LF.

Automated verification passed Ruff format over 252 files and Ruff lint; strict
mypy over 161 sources; 244 focused backend tests; clean 1,538-test pytest in
139.21 seconds; hostile-synthetic 1,538-test pytest in 125.85 seconds; and the
final 10-test operation/query/schema/hash static gate. Frontend typecheck passed;
the four owning files passed 129/129 tests in 549.47 seconds; the canonical
default-parallel suite passed 44 files / 759 tests in 662.29 seconds; and the
607-module production build passed in 3.09 seconds with only the existing chunk
advisory. The unchanged WebExtension passed typecheck, 12-file / 64-test Vitest,
and 13-module production plus 15-module acceptance builds. The API inventory
remained exactly twenty operations. Public export/synthesis hashes remained
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`;
private generic/G4/G9B/G10B hashes remained
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.

Chrome and Edge independently passed local in-memory identity acceptance with
the exact synthetic QID URL, exact synthetic IGDB slug URL, a second visible
null-URL candidate, the manual/Wikidata Manual-research routes, the IGDB
report-selection/Continue route, keyboard operation, heading focus, no report
POST, clean consoles, stable loopback URL, and no horizontal overflow. Chrome's
native UI was reset and then restored through its exact **Zoom: 200%** control;
at real 200%, the exact CSS client/scroll widths were 320/320, 390/390, and
640/640 with provider links, fallback, long candidate titles, candidate actions,
confirmed actions, and all interactive controls on-screen. Each accepted page
ledger contained only the two expected loopback identity POSTs and zero external,
report, in-document-navigation, or DOM-storage events. Owning tests additionally
proved zero URL/history, localStorage, sessionStorage, or IndexedDB mutation.

Invalid tool/environment runs were excluded from acceptance: sandboxed pytest
basetemps raised Windows permission errors before corrected widened runs; the
first full Vitest run timed out two unchanged Steam handoff tests under aggregate
load, while that unchanged file passed 7/7 in isolation and the identical full
command then passed 759/759 without timeout, retry, worker, assertion, or config
changes; sandboxed Vite/build spawns were rerun widened; and WebExtension
dependencies were restored with `npm ci --ignore-scripts` without package or
lockfile change. DNS resolved GitHub normally; the command environment's
`127.0.0.1:9` proxy, not Clash DNS override, caused the Git retry, so delivery
used only command-scoped `http.proxy=http://127.0.0.1:7897` and persisted no Git
configuration. Browser-control infrastructure reported one Statsig telemetry
timeout outside the controlled page/tab; it was not initiated by the application,
and the application CDP ledger remained loopback-only.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `0faab3b..d892183`. Local `main`, fetched `origin/main`, `FETCH_HEAD`,
direct remote `main`, and GitHub connector commit/comparison read-back aligned at
the material commit with ahead/behind zero/zero; the local feature branch was
absent remotely. FastAPI/Vite processes, browser tabs/sessions, generated
frontend/WebExtension output, installed task-only WebExtension dependencies,
external caches, pytest roots, and local fake artifacts were removed; ports 5173
and 8011 were free. This compact correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively.

No provider aggregation, reconciliation, cross-provider deduplication, source
precedence, agent/LLM ranking, Wikidata report source, Wikidata-only automatic
report, multi-source report, new route/operation/request, IGDB query/field,
report schema/history/persistence, provider, prompt, dependency, Environment,
WebExtension production/protocol/permission, or accepted-evidence behavior was
added. No live provider was contacted or accepted, and no credential, raw
provider payload, Cookie, session, account state, or private artifact was
retained. No remote feature branch, PR, tag, or GitHub Release was created or
changed.

### Phase 6G-G10B.3.1 — Browser-Handoff Completion State and Status-Surface Hardening

This approved `frontend-only browser-handoff state/status/focus hardening / no
operation or contract expansion` slice was delivered from exact pushed `main`
`c6c76a2c7a05dadf894a6d1a1f2808a98864fd46`, title
`docs: record Phase 6G-G10B.3 push status`, tree
`9b154c1b3bab52431d4b46fdc57342e70ea19668`, and sole parent
`74dc2d98e1ff82056efd4128e585c2075ba16169`. Local `main`, `origin/main`,
direct remote, GitHub connector, and the clean primary worktree aligned before
implementation; the final pre-merge fresh fetch and `FETCH_HEAD` also proved that
GitHub `main` had not moved.

The stable navigation `role=status` owner now carries an explicit populated/empty
state. Its empty shell collapses visually to zero block size without `display:
none`, `hidden`, or `aria-hidden`, so the same live-region node can announce later
navigation. A valid **Prepare browser handoff** now supersedes only the direct
age-gate run envelope after the exact eligibility guard; unrelated failure
rendering remains owned by its originating attempt. Once an explicit extension
Send is accepted, the existing handoff status announces **Steam page received**
and the exact keep-this-tab-open validation/generation message with polite,
atomic live-region semantics. One guarded animation-frame callback scrolls and
focuses the existing handoff heading, while success still transfers focus to the
final result. Prior report, selected tab, downloads, and open evidence inspector
remain continuous through waiting, failure, and later success.

Material commit `e6316126e177dedf786f4be450aeaa675a7468d7`
(`fix: harden browser handoff status feedback`) has sole parent
`c6c76a2c7a05dadf894a6d1a1f2808a98864fd46`, tree
`81d1d96e0e8f510ad918d01d65a30004eeed1ad1`, and exact 7-file /
229-insertion / 25-deletion scope: `docs/demo_walkthrough.md`,
`frontend/src/App.tsx`, `frontend/src/AppAutomaticReportAnnouncement.test.tsx`,
`frontend/src/AutomaticResearchReportExecutionState.test.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.tsx`,
`frontend/src/SteamBrowserHandoffWorkspace.test.tsx`, and
`frontend/src/styles/app-shell.module.css`. Every committed blob matched the
tested/browser-accepted worktree blob, and all seven files remained mode 100644,
strict UTF-8 without BOM, LF, and final-LF.

Automated verification passed frontend typecheck; focused 4-file / 39-test
Vitest; default-parallel 44-file / 755-test Vitest in 626.17 seconds; and a
607-module production build in 3.68 seconds. The unchanged WebExtension passed
typecheck, 12-file / 64-test Vitest, and production plus acceptance builds. Python
verification passed Ruff format over 252 files, Ruff lint, strict mypy over 161
source files, clean 1,524-test pytest in 107.71 seconds, and hostile-synthetic
1,524-test pytest in 100.86 seconds; both pytest runs emitted only the existing
Starlette/httpx deprecation warning. The API inventory remained exactly twenty
operations. Public export/synthesis schema hashes remained
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`;
private generic/G4/G9B/G10B hashes remained
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.

Corrected local-fake browser acceptance passed in Chrome and independently in
Edge with the real unpacked acceptance build and one explicit extension Send.
Chrome proved popup-open alone sent no capture; direct success followed by the
exact age gate; Prepare removed only the stale age error while retaining the
prior report; immediate receipt text, heading focus/scroll, prior tab/inspector,
failure continuity, success replacement, downloads, cancel, unsupported
assurance, and reduced-motion behavior. At 320/390/640 CSS pixels, client/scroll
widths were respectively 305/305, 375/375, and 625/625 with both controls and the
receipt chip visible. User-established real Chrome 200% passed keyboard-only
Generate/Prepare/Cancel, focus-visible heading placement, zero horizontal
overflow, and prior-result continuity; devicePixelRatio was 2.5 and client/scroll
widths were 760/760. Edge independently passed direct-success/age-gate/Prepare,
receipt/focus, completion, Report-tab, downloads, and zero-overflow checks.
Chrome and Edge page consoles had zero warning/error entries. URL, history,
localStorage, sessionStorage, and IndexedDB remained unchanged from their
pre-run snapshots.

The accepted browser network ledger contained only `127.0.0.1:8011` backend
traffic with Origin `http://127.0.0.1:5173`; all identity, report, Steam Store,
and Steam Reviews transports were in-memory fakes. No live-provider observation,
007 First Light rerun, Denshattack! rerun, raw review, raw capsule, credential,
Cookie, session, or account state was retained. Browser tabs/sessions, FastAPI,
Vite, fixture servers, generated WebExtension output, and task-owned temporary
files were removed; ports 4179, 5173, and 8011 were proved free.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `c6c76a2..e631612`; local `main`, the local-only feature head, fetched
`origin/main`, `FETCH_HEAD`, direct remote `main`, and GitHub connector commit and
seven-file comparison read-back aligned at the material commit with ahead/behind
zero/zero. This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively. The feature
branch remains local-only and unpushed. No pull request, tag, or GitHub Release
was created or changed.

### Phase 6G-G10B.3 — Steam-Bound Single Generate Report Action UX Alignment

This approved `frontend-only primary-action simplification / retained G9B
backend compatibility / no operation or contract expansion` slice was delivered
from exact pushed `main` `813a4404bca0720809a914478220e1ce6d814d3b`,
title `docs: record Phase 6G-G10B.2 push status`, tree
`5de409065a0466eb7a649188dbd8c397378132fe`, and sole parent
`abc9817b54f3922e92d104e42b5870d8c3d39f02`. Native fetch, local `main`,
`origin/main`, `FETCH_HEAD`, direct remote `main`, and connector repository/file
read-back aligned before implementation.

The normal React route now exposes no Generate action without an IGDB selection;
an IGDB-only selection retains `Generate profile report` and G4. Confirming a
Steam AppID/title binding still makes zero report request, performs no automatic
generation, hides the profile CTA, and focuses exactly one stable
`Generate report` action with id
`generate-steam-bound-report`. That action invokes only the existing G10B direct
player-feedback operation. It never calls G9B first, uses G9B as fallback, or
offers a report-scope selector. Full six-source, partial four-/two-source,
unavailable-review, failure, prior-result continuity, atomic replacement,
selection/binding invalidation, and G10B age-gate browser-continuation semantics
preserve the G10B.2 execution-state contract inside the existing G10B workflow.
G9B/G9B.2 routes, clients, schemas,
tests, operation 17/18 compatibility, and the production browser protocol remain
present as internal bounded diagnostic/API/regression capabilities.

Material commit `74dc2d98e1ff82056efd4128e585c2075ba16169`
(`feat: simplify Steam-bound report generation`) has sole parent
`813a4404bca0720809a914478220e1ce6d814d3b`, tree
`e3e21a290a84321202817a0f002b52e2e52a84b1`, and exact 10-file /
223-insertion / 234-deletion scope: `README.md`, `docs/architecture.md`,
`docs/demo_walkthrough.md`, `docs/project-positioning.md`, `frontend/src/App.tsx`,
`frontend/src/App.test.tsx`,
`frontend/src/AutomaticResearchReportExecutionState.test.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.tsx`,
`frontend/src/AutomaticResearchReportWorkspace.test.tsx`, and
`frontend/src/SteamBrowserHandoffWorkspace.test.tsx`. No CSS, backend, API,
schema, provider, source, retention, report-language, dependency, lockfile,
WebExtension, Environment, persistence, or history implementation changed. The
API remains exactly twenty operations, with G10B direct/user-page operations 19
and 20.

Automated verification passed frontend typecheck; focused 6-file / 54-test
Vitest; a 607-module production build; Ruff format over 252 files and lint;
strict mypy over 161 source files; and clean plus hostile-synthetic full pytest at
1,524 tests each. The first full frontend Vitest outer wait ended after 304
seconds without a Vitest failure or final result. Three exactly attributable
current-worktree processes were terminated, zero scoped residue was proved, and
the identical `npm test -- --run` command passed 44 files / 752 tests in 602.73
seconds with only a larger outer wait. Static checks proved the exact material
scope, retained G9B client/regression routes, no production legacy peer CTA, one
stable bound CTA, no selector/fallback, 100644/LF/no-BOM/final-LF files, zero
sensitive/private diff hits, and `git diff --check` success.

Browser verification contains one explicitly accepted protocol incident. The
initial local report fixture failed to replace its identity transports; one
Chrome search therefore made a live Wikidata request and reached the external
IGDB/Twitch authentication boundary with synthetic test credentials. The page
showed one live Wikidata candidate and an IGDB authentication rejection. No
`.env`, real credential value, provider dashboard, raw provider response, or
private artifact was accessed or retained. The service was stopped immediately;
the incident was excluded from acceptance, and the user explicitly accepted
truthful recording of the breach before delivery. It supplies no accepted
live-provider evidence, provider-quality conclusion, or live-provider acceptance.

The corrected browser backend replaced IGDB, Wikidata, report providers, Steam
Store, and Steam Reviews with in-memory fake services and was rerun completely.
Chrome passed IGDB-only, zero-request Review/Confirm with focus return, single
G10B Generate, running state, full and partial-language coverage, failure with
prior-result continuity, successful replacement, Clear/Change reset, four report
views, clean console, exact G10B-only request ledger, and the existing G10B
age-gate begin/cancel handoff. Deterministic 320/390/640 checks had no horizontal
overflow and kept the CTA visible. Because the slice changed only TSX/button/copy
and no CSS, typography, layout primitive, or complex dialog, real Chrome 200% was
recommended rather than mandatory and was not claimed. Edge independently passed
the IGDB-only/profile, bound single-action, G10B success/four-view, clear-reset,
and clean-console smoke. Test services, ports, browser tabs, and the exact external
temporary root were cleaned.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `813a440..74dc2d9`; local `main`, the local-only feature head, fetched
`origin/main`, `FETCH_HEAD`, direct remote `main`, and connector commit read-back
aligned at the material commit with ahead/behind zero/zero. This compact status
correction changes only this file and `docs/history/milestone_history.md`; its own
final pushed SHA is intentionally resolved after the second push rather than
recorded recursively. The feature branch remains local-only and unpushed. No pull
request, tag, or GitHub Release was created or changed.

### Phase 6G-G10B.2 — Automatic Report Execution-State and Failure Feedback UX Alignment

This approved `frontend-only execution-state and failure-feedback alignment /
current-response continuity hardening / no operation or contract expansion`
slice was delivered from exact pushed `main`
`acc1d76878be53c095d6fb8e8abcd4cfd38c9d38`, title
`docs: record Phase 6G-G10B.1.3 push status`, tree
`31403f5956ec9e18fe3a5f62f09c9f72a050eae5`, and sole parent
`98b8f9172459155bf0ab2b1bd36b3d8dd0ebfc2c`. Connector, native fetch,
local `main`, `origin/main`, and direct remote `main` aligned before the
pre-existing remote preservation branch
`codex/phase-6g-g10b-2-execution-state-ux-alignment` was used. No pull request
was created.

Automatic report presentation now suppresses the neutral empty-result card
during a first pending run, clears the stale profile-scope announcement when
any report run starts, and gives failures capability-aware recovery guidance.
A rerun keeps the previous successful report visible and explicitly distinguishes
it from the running or failed latest attempt. Failed reruns preserve the prior
Report/Evidence/Markdown/JSON tab and evidence-inspector continuity; a new
success atomically replaces the old result and resets presentation to Report.
Changing the confirmed selection or Steam binding invalidates failed-attempt
state and returns to the context-appropriate neutral `No completed automatic
report yet` guidance. Browser handoff behavior and the exact `Generate limited
report` / `Generate bilingual player-feedback report` controls remain unchanged.

Material commit `abc9817b54f3922e92d104e42b5870d8c3d39f02` (`fix: align
automatic report execution feedback`) has sole parent
`acc1d76878be53c095d6fb8e8abcd4cfd38c9d38`, tree
`b4ecb862ee74933cfd07d2327a8186e5b80e911d`, and exact 4-file /
347-insertion / 19-deletion scope: `frontend/src/App.tsx`,
`frontend/src/AppAutomaticReportAnnouncement.test.tsx`,
`frontend/src/AutomaticResearchReportExecutionState.test.tsx`, and
`frontend/src/AutomaticResearchReportWorkspace.tsx`. The API remains exactly
twenty operations; public/private schemas, backend, source/provider calls,
report bytes, dependencies, lockfiles, WebExtension, Environment, persistence,
history, privacy, and retention contracts are unchanged.

Pre-delivery gates passed frontend typecheck; focused 4-file / 44-test Vitest;
full default-parallel 44-file / 751-test Vitest; and a 607-module production
build. Backend regression gates passed Ruff format over 252 files and lint,
strict mypy over 161 sources, and clean plus hostile-synthetic full pytest at
1,524 tests each. Static checks confirmed exactly twenty FastAPI operations,
the exact 4-path material scope, 100644/LF/no-BOM/final-LF files, zero protected-
path changes, and zero sensitive-pattern hits. Public export/synthesis schema
hashes remain `15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671`
and `664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`;
private generic/G4/G9B/G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.

Synthetic local-browser acceptance covered first pending, first failure, prior-
result rerun, failed-rerun continuity, atomic replacement, selection/binding
invalidation, inspector close/focus return, keyboard tab navigation, and exact
320/390/640 CSS-width responsive checks. Real Chrome page zoom was set to 200%
by the user and visibly confirmed in browser UI; the coding agent then performed
the required in-page running/prior/failure, overflow, control, focus, keyboard,
and console checks. Edge independently passed the critical first-run/failure/
prior-rerun smoke. Browser observation found one expected loopback report POST,
no navigation or runtime exception, no warning/error console output, stable URL
and history, and no new session storage or IndexedDB. Local test services and 23
exact task-owned temporary artifacts were removed; ports 8011, 5173, and 8012
were released.

A user-confirmed manual Denshattack! G10B run after G10B.1.3 completed
successfully through final report generation; the supplied logs also showed v5
cross-language polarity-compliant extraction and a five-ID primary selection.
This is a single manual success observation, not provider-wide acceptance or a
real-provider quality checkpoint. No raw review text, reviewer identity,
credential, `.env` value, or private provider artifact was accessed or retained
for this slice.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main`; local `main`, fetched `origin/main`, `FETCH_HEAD`, direct remote `main`,
and connector commit read-back aligned at the material commit with ahead/behind
zero/zero. The pre-existing remote feature branch remains at the same material
commit. G10B.3 remained unimplemented and separately gated at that delivery.
This compact status
correction changes only this file and `docs/history/milestone_history.md`; its
own final pushed SHA is intentionally resolved after the second push rather than
recorded recursively. No pull request, tag, or GitHub Release was created or
changed.

### Phase 6G-G10B.1.3 — Cross-Language Support-Mode Polarity Distribution Hardening

This approved `backend-only bounded runtime correction / G10B cross-language
support-mode polarity-distribution alignment / extractor guidance hardening /
deterministic trust-contract regression closure / synthetic-offline verification /
zero new user story / no schema or API change` slice is delivered from exact
pushed `main` `7198532759e5c2d5875af94bd13388b582e1908c`, title
`docs: record Phase 6G-G10B.1.2 push status`, tree
`1ee0a058be680e812c2662bd3c0bf281b36fb0a1`, and sole parent
`763acf0645c1417a62016680480a6c2627d07ff3`. Connector, native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` aligned before the
local-only `codex/phase-6g-g10b-1-3-support-mode-polarity-hardening` branch was
created. The canonical correction contract is
[the G10B.1.3 contract](docs/phase_6g_g10b_1_3_cross_language_support_mode_polarity_distribution_hardening.md).

A synthetic private-schema-valid contested fact with two English-positive, one
Simplified-Chinese-positive, and one Simplified-Chinese-negative references met
the G10B.1.2 count/distribution and distinct-hash rules but reproduced the
provider-guidance gap. Existing deterministic Python rejected it with
`Contested support requires both polarities in each language.` The trust
validator remains byte-identical at blob
`0b16190f415e3135499323007ab08c88224ab6f5` and SHA-256
`93653a23886474cae781cad77487fdecb19cda39e0ae5bb5edf2a86b50d61ef6`;
no duplicate or replacement validator was added.

The G10B provider input now supplies one typed immutable cross-language support-
mode polarity matrix. `positive` requires only positive references in both
languages, `negative` only negative references in both, and `contested`
independently requires positive and negative references in English and in
Simplified Chinese. Only G10B advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v5`. Prompt v5
adds three invalid contested shapes, lawful contested/positive/negative shapes,
and explicit empty-slot/no-invention guidance. V1-v4 bytes remain unchanged;
their SHA-256 values remain
`e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`,
`1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`,
`536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`, and
`3a4d824450029188ce84bcc4c73812357770a0a44319408313d6085d728386ae`;
v5 is `6f7426ee4fc2db9ab0e9c03b5328ffac5909d36ac115c549d7514c3f0af369c8`.

Pre-delivery verification passed Ruff format over 252 files and lint, strict mypy
over 161 sources, 154 focused trust/provider/API tests, six exact static-contract
tests, and clean plus seven-variable hostile-synthetic full pytest at 1,524 tests
each. The scrubbed fixture-default CLI produced `mock/offline`, six Source
Records, twelve sections, sixteen claims/audits, four top findings, final-LF
Markdown/JSON, zero provider calls, and no history or Project Record. The zero-
network PEP 427 source-package probe contained 112 unique entries and exactly
fifteen prompt resources, with v1-v5 each exactly once.

Public export/synthesis schema hashes remain
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`;
private generic/G4/G9B/G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`, and
`538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.
The API remains exactly twenty operations. One extraction plus one selector is
still the maximum, both calls retain `store=False`, and no retry, repair,
fallback, second extractor, or third model call was added.

The unchanged frontend passed typecheck, a zero-overlap 42-file / 746-test Vitest
run, and a 607-module production build. The unchanged WebExtension passed offline
worktree-local dependency hydration, typecheck, a zero-overlap 12-file / 64-test
Vitest run, and 13-/15-module builds. Production frontend/WebExtension,
dependencies, lockfiles, Environment, `.env`, G4/G9B/G9B.2 behavior, source
transport, report language, public response, privacy, persistence, and history
remain unchanged. All evidence was sanitized and synthetic; no real review,
reviewer identity, raw provider content, credential, `.env` value, or live
provider artifact was accessed or retained.

Material commit `98b8f9172459155bf0ab2b1bd36b3d8dd0ebfc2c` (`fix: harden review
support-mode polarity`) has sole parent
`7198532759e5c2d5875af94bd13388b582e1908c`, tree
`42b6ac77556a255c82d18a0293bd9b12f9e19bd4`, and exact 7-file / 704-insertion /
8-deletion scope. Key blobs are `0103564c14e48961ded32624ac82fc8d7975cc65`
for the provider, `9fb481157cde05148de9d6b7a9215460b56eea7f` for prompt v5,
`59d0599e3fd8d839f809fcf960ff4d669da34413` for the contract, and the unchanged
validator blob above. Provider, prompt, and contract SHA-256 values are
`935ba64c83073b261b520de3c3294bbb3f06a50bc9520a8bff7322501aaaf080`,
`6f7426ee4fc2db9ab0e9c03b5328ffac5909d36ac115c549d7514c3f0af369c8`, and
`31877ddbb518ca2ade42ac05846a4b9dfbc01b3bad4410d91ab832bccd9fe939`.

Clean primary `main` fast-forwarded without a merge commit. Its own editable
interpreter, Ruff over 165 files, and 154 focused tests passed. The first push
advanced only `main` `7198532..98b8f91`; local `main`, fetched `origin/main`,
`FETCH_HEAD`, direct remote `main`, and GitHub connector read-back aligned at the
material commit with ahead/behind zero/zero. The feature branch remains local-
only, the remote feature branch and corresponding PR are absent, and local/remote
tag snapshot counts and hashes remain exact. The connector exposes no Release-
read operation and no Release write was attempted.

Real Chrome, Edge, 320/390/640 responsive acceptance, Chrome 200%, native Save
As, a real Denshattack report, live Steam, live IGDB, and intentional live OpenAI
acceptance were omitted—not passed because this correction changes no frontend,
browser, source-adapter, or public-response contract.

This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively. No remote
feature branch, pull request, tag, or GitHub Release was created or changed.
### Phase 6G-G10B.1.2 — Cross-Language Evidence Distribution Contract Hardening

This approved `backend-only bounded runtime correction / cross-language evidence-
distribution contract hardening / provider-guidance alignment / synthetic-offline
regression closure / zero new user story` slice is delivered from exact pushed
`main` `886d68d8d0cef8015a428a4af868550159612ae2`, title
`docs: record Phase 6G-G10B.1.1 push status`, tree
`5eb95e0c101df7a101c00961152a0496816770d4`, and sole parent
`74161d589a33ca8f3d725e897625af6b73905cb3`. Connector, native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` aligned before the
local-only `codex/phase-6g-g10b-1-2-cross-language-evidence-hardening` branch was
created. The canonical correction contract is
[the G10B.1.2 contract](docs/phase_6g_g10b_1_2_cross_language_evidence_distribution_contract_hardening.md).

A synthetic private-schema-valid cross-language fact with one English and three
Simplified-Chinese references reproduced the guidance gap: the sole fake
Structured Outputs parse succeeded, deterministic Python rejected the complete
extraction with the existing two-references-per-language rule, the fake output
was consumed, and no selector call occurred. No live provider, raw review,
reviewer identity, account/browser state, credential, provider payload, or live
artifact was used or retained.

The new frozen Python-owned
`STEAM_USER_REVIEW_CROSS_LANGUAGE_SUPPORT_POLICY` is the single distribution
authority. Cross-language `player_feedback_signal` facts retain the 4–8 unique
lawful-reference total, but now explicitly require both collected language
pairs, at least two English and two Simplified-Chinese references, and at least
four distinct normalized review hashes. Existing support mode, sample threshold,
source/locator binding, classification, scope prefix, G10B.1 wording, G10B.1.1
subject framing, PII, NFKC detection shadow, and quotation-overlap checks remain
additive. Violations reject the complete extraction before trusted IDs or
selection with no drop, repair, rewrite, retry, fallback, replacement fact, or
third call.

Only G10B advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v4`. The
existing provider input exposes `minimum_references_per_language` only on the
cross-language slot from the canonical policy as `english: 2` and `schinese: 2`;
no private Structured Outputs field changes. Player-feedback v1/v2/v3 SHA-256
values remain
`e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`,
`1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`, and
`536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`; v4 is
`3a4d824450029188ce84bcc4c73812357770a0a44319408313d6085d728386ae`.
The zero-network 111-entry PEP 427 probe contains exactly fourteen prompt
resources and each player-feedback version exactly once.

Pre-delivery verification passed Ruff format over 251 files and lint, strict
mypy over 161 production/test sources, 141 focused trust/provider/API tests, 38
exact route/schema/static tests, and clean plus seven-variable hostile-synthetic
full pytest at 1,511 tests each. The scrubbed fixture-default CLI produced
`mock/offline`, six Source Records, twelve sections, sixteen claims/audits, four
top findings, final-LF Markdown/JSON, and no history or Project Record. Public
export/synthesis hashes remain
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`;
private generic/G4/G9B/G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`, and
`538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.
The API remains exactly twenty operations.

Unchanged frontend compatibility passed typecheck, one successful default-
parallel 42-file / 746-test Vitest run, and a 607-module build. The first outer
wait expired with two positively attributed current-worktree Vitest processes
still active and no test failure; because its final result was no longer
observable, only that exact residual tree was stopped. Zero matching processes
preceded the exact-command rerun, whose only change was a larger external wait;
it passed in 617.2 seconds. Unchanged WebExtension compatibility passed typecheck,
one 12-file / 64-test Vitest run, and 13-/15-module builds after offline local-
cache hydration of ignored `node_modules`. Both final postflights found zero
matching processes. No worker, pool, timeout, retry, isolation, reporter,
assertion, dependency, lockfile, config, production frontend/WebExtension, or
Environment change occurred.

Material commit `763acf0645c1417a62016680480a6c2627d07ff3` (`fix: harden cross-
language review evidence`) has sole parent
`886d68d8d0cef8015a428a4af868550159612ae2`, tree
`04af49cfbdaa6f66eb292567ba1aa18324225f6c`, and exact 8-file / 628-insertion /
43-deletion scope. Key blobs are `0b16190f415e3135499323007ab08c88224ab6f5`
for the trust validator, `881fdcf7f07a6cd660c63f2029bf56f270ab8e0e` for the
provider, `c8ebdac53378b286cdeebd3cd25b48437fc9af5e` for v4, and
`97ce3e5880ee036afdfef44259ac7b280c12ead8` for the contract. Their SHA-256
values are respectively
`93653a23886474cae781cad77487fdecb19cda39e0ae5bb5edf2a86b50d61ef6`,
`b822ce01bf2ce55c1f78e756978fd19ea54781f4c5ce6601cdf53779aba81475`,
`3a4d824450029188ce84bcc4c73812357770a0a44319408313d6085d728386ae`, and
`04d682c94ee8e0785e81139b00b79b6c1bd9fd7f9846cee9bfd6369347fa6b6e`.

Clean primary `main` fast-forwarded without a merge commit. Its own verified
editable interpreter, Ruff over 165 files, and 141 owning tests passed. The first
push advanced only `main` `886d68d..763acf0`; local `main`, fetched
`origin/main`, `FETCH_HEAD`, direct remote `main`, and GitHub connector read-back
aligned at material with ahead/behind zero/zero. The remote feature branch and
corresponding PR are absent. All local and remote tag snapshots remained exact;
the connector exposes no Release-read operation and no Release write was
attempted. Real Chrome, Edge, responsive, Chrome 200%, native Save As, live
Steam, live IGDB, and live OpenAI gates were omitted—not passed.

This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively. The feature
branch remains local-only and unpushed. No pull request, tag, or GitHub Release
was created or changed.

### Phase 6G-G10B.1.1 — Bounded Player-Feedback Subject-Framing Trust Alignment and G10B Type Contract Correction

This approved `backend-only bounded runtime correction / G10B trust-validator
wording alignment / deterministic subject-framing policy correction / Python
typing contract hardening / synthetic-offline regression closure / zero new user
story` slice is delivered from exact pushed `main`
`010d82047d772bf4a5c930522792e7fdc649a922`, title
`docs: record Phase 6G-G10B.1 push status`, tree
`538237ce69d24fb1efd090c393bd15766c0b67f7`, and sole parent
`c25e23b441864ea9d379a5126872dbfcd35d0485`. Connector, native fetch, local
`main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` aligned before the
local-only `codex/phase-6g-g10b-1-1-subject-framing-typing-correction` branch was
created. The canonical correction contract is
[the G10B.1.1 contract](docs/phase_6g_g10b_1_1_bounded_player_feedback_subject_framing_trust_alignment_and_typing_correction.md).

G10B.1 remains the phrase-level population-wording authority. G10B.1.1 closes
the separate generalized actor-subject gap: the same frozen Python-owned
`STEAM_USER_REVIEW_WORDING_POLICY` now supplies an ordered
`forbidden_generalized_actor_subjects` field to both deterministic validation
and the provider-visible G10B input. Case-insensitive original-output and NFKC
detection-shadow checks reject configured player/user/reviewer/community
subjects after the exact scope prefix or a narrow clause boundary. They do not
ban actor words in object positions or turn preferred sample-centric subjects
into an allowlist. Invalid output still rejects the complete extraction before
trusted IDs, primary selection, or publication, with no rewrite, drop, retry,
repair, fallback, replacement fact, or third call.

Only G10B advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v3` and the new
v3 prompt. V1 remains SHA-256
`e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`, v2
remains `1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`,
and v3 is `536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`.
The zero-network 110-entry PEP 427 probe contains exactly thirteen prompt
resources and v3 exactly once. Generic, G4, G9B, selector, and synthesizer prompt
assets remain unchanged.

The two observed Pylance warnings shared one root cause: the selected-profile
constructor parameter was the narrow `SelectedProfilePresetId`, while its
unannotated instance field was widened to `str` before the serializer and
converter call sites. The field is now explicitly
`self._preset_id: SelectedProfilePresetId`; the alias still owns only G4/G9B
selected-profile presets and does not absorb the separate G10B preset. Strict
mypy passed over 161 source files, and no `Any`, `cast(Any, ...)`, `type: ignore`,
Pyright, or Pylance suppression was introduced.

One pre-delivery CLI attempt is invalid verification evidence: its subprocess
inherited ambient research-report OpenAI configuration and made exactly two live
OpenAI calls. `load_settings(env_file=None)` did not read `.env`; no dashboard,
Steam, IGDB, account, Cookie, browser session, raw provider payload, response ID,
or retained live report artifact was accessed or preserved. External output and
the original isolated temp root were deleted. The attempt supplies no accepted
live-provider, provider-quality, or checkpoint evidence.

Continuation recovery re-resolved the unchanged pushed authority and audited the
complete preserved feature worktree. Exactly the eight approved production,
test, prompt, and contract paths were present; there was no staged content,
generated report, provider dump, request log, model output, credential-derived
artifact, online metadata, or unexpected diagnostic. Source/test hashes exactly
matched the state that had passed the prior offline gates. The accepted CLI
replacement removed named OpenAI, IGDB, and storage variables from its child,
forced both provider selectors to `mock`, and loaded no `.env`; it produced
`provider=mock`, `mode=offline`, zero calls, six sources, twelve sections, and no
wording-policy, subject-policy, `support_mode`, history, Project Record, or
persistence leakage. Its external Markdown/JSON was then deleted.

Pre-delivery verification passed Ruff formatting over 250 files and lint, 129
focused trust/provider/API tests, 326 adjacent G2/G4/G9B/G9B.2/G10B tests, clean
and hostile-synthetic full pytest at 1,499 tests each, and nine exact
route/schema/prompt/mock/static contract tests with the one existing
Starlette/httpx warning. Public export/synthesis hashes remain
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`;
private generic/G4/G9B/G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.
The API remains exactly twenty operations.

Unchanged frontend compatibility passed typecheck, one default-parallel 42-file /
746-test Vitest run, and a 607-module build. Unchanged WebExtension compatibility
passed typecheck, one 12-file / 64-test Vitest run, and 13-module production plus
15-module acceptance builds after exact-lockfile offline cache hydration of its
ignored `node_modules`. Valid current-worktree process preflights and completion
read-backs found zero matching Vitest processes; there was no rerun, retry,
worker, pool, timeout, isolation, reporter, dependency, lockfile, or config
change. Frontend/WebExtension production trees, dependencies, locks, and the
Environment remain exact to baseline.

Material commit `74161d589a33ca8f3d725e897625af6b73905cb3` (`fix: bound
review subject framing`) has sole parent
`010d82047d772bf4a5c930522792e7fdc649a922`, tree
`8263db0e78622efee90aec5112fdaa3e07e35fa4`, and exact 8-file /
813-insertion / 31-deletion scope. Key blobs are
`a387c355151209deb24e91dcae0675c4aa25384c` for the trust validator,
`f327cebdb9249f6f6e092b1d9a480013db4eb44a` for the provider,
`b065da735fb71ad9079743c573b72b3ac432c5a5` for the v3 prompt, and
`d2d1d2ff09cce4f52e2d9e12115cc5a61f7a865e` for the contract. Their relevant
SHA-256 values are respectively
`9d748995af6ce88bb6b4866d378ded952d7ef99d5e29337af8ccad2932db5d44`,
`32b03ac8997895a6e1e48128eefafe4b908c2c24ceb2e00a5168c76e7c8ff9f6`,
`536629eab319cfa46c3217dd175189c4b8d7d4cccd099ac5e61b8f5b882fa811`,
and `c30ddfa971fb7250b58ef5e71bb1c673bd2cb5c9919a6561444ba2c10c25eedc`.

Clean primary `main` fast-forwarded without a merge commit. Merged-tree Ruff and
129 owning tests passed in the primary worktree with its own verified editable
interpreter. The first push advanced only `main`; local `main`, `origin/main`,
`FETCH_HEAD`, feature HEAD, direct remote `main`, and GitHub connector read-back
aligned at the material commit with ahead/behind zero/zero. The remote feature
branch and corresponding PR are absent, and all eight local/remote tag refs match
by exact ref/SHA. The connector exposes no Release-read operation, but no Release
write was attempted. Real Chrome, Edge, responsive, Chrome 200%, native Save As,
live Steam, live IGDB, and intentional live OpenAI gates were omitted—not passed;
the two accidental OpenAI calls are explicitly excluded from acceptance.

This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively. The feature
branch remains local-only and unpushed. No pull request, tag, or GitHub Release
was created or changed.

### Phase 6G-G10B.1 — Bilingual Player-Feedback Population-Wording Prompt and Trust-Validator Alignment Correction

This approved `backend-only bounded runtime contract correction / G10B
multilingual extractor prompt alignment / deterministic population-wording
policy alignment / synthetic-offline regression closure / zero new user story`
slice is delivered from exact pushed `main`
`cceb5dcdf4bf9cfe84a9b487db8a3c1fe2e8b69b`, title
`docs: record Vitest process hygiene push status`, tree
`3509e218076e943f0d2887c1faf48d3ab22670e9`, and sole parent
`547dcfd98fb79a56e75e481f05c63b6c26333e62`. GitHub connector, native fetch,
local `main`, `origin/main`, `FETCH_HEAD`, and direct remote `main` aligned before
the local-only `codex/phase-6g-g10b-1-population-wording-alignment` branch was
created. The canonical correction contract is
[the G10B.1 contract](docs/phase_6g_g10b_1_bilingual_player_feedback_population_wording_prompt_and_trust_validator_alignment_correction.md).

A schema-shaped G10B extraction contained a prohibited population phrase and
was rejected by deterministic trust validation before primary selection. The
definite sanitized trigger is `players generally`; no raw diagnostic payload,
review text, reviewer identity, source material, provider response, credential,
or live-provider data is retained. The correction makes the existing prohibited-
phrase tuple, numeric-percentage flag, and preferred sample-centric subjects one
immutable Python-owned wording policy. Both deterministic validation and the
G10B extractor serializer consume that same object in stable order.

Only the G10B player-feedback extractor advances to
`openai-research-selected-profile-player-feedback-fact-extractor-v2` and loads
the new v2 prompt. The v1 prompt remains byte-identical at SHA-256
`e0503e8ed7569ea34f998a6a52dac3c79344effa6dda2eebf94d14a6cfa82057`;
the v2 prompt SHA-256 is
`1f10dfc0de38008859b37225cc41986cf85212f48d08d605f9d21c36a7f3ddcd`.
The serializer adds review-only `review_wording_policy` metadata with no regex,
exception, secret, local-path, identity, or additional raw-review content. The
validator preserves exact case-fold, original/NFKC shadow, percentage, PII,
20/12-scalar overlap, research-title allowance, complete-rejection, and safe
public-error behavior. Individual actor words are not broadly prohibited.

Synthetic fake-client regression proves a schema-valid output containing the
trigger passes the fake parse boundary, then fails complete deterministic trust
validation with zero trusted ID and zero selector call. The API remains a safe
`provider_execution` error and publishes no report. An equivalent sample-centric
six-reference contested output passes ownership, language/polarity, reference,
support-mode, prefix, sample-threshold, wording, PII, overlap, budget, and generic-
conversion checks. There is no rewrite, substitution, repair, second extraction,
retry, fallback, silent emptying, partial acceptance, or third call.

Pre-delivery verification passed Ruff formatting over 249 files, Ruff lint,
strict mypy over 161 source files, 249 focused provider/trust/G2/G4/G9B/G9B.2/
G10B tests, and clean plus hostile-provider full pytest at 1,480 tests each with
the one existing Starlette/httpx warning. Fixture-default CLI retained six
sources, twelve sections, zero provider calls, and no history, Project Record,
support-mode, or wording-policy leakage. A zero-network 109-entry PEP 427
packaging probe over the declared package root contained exactly twelve prompts:
all prior prompts plus one v2 player-feedback prompt.

The public export/synthesis schema hashes remain
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671` and
`664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`.
Private generic/G4/G9B/G10B hashes remain
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`,
`5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`,
and `538988691986bd26f334fbb59b7a554d96ca69c9bef12a922af428153364ae3c`.
The API remains exactly twenty operations and both G10B paths remain present.

Unchanged frontend compatibility passed typecheck, one default-parallel 42-file /
746-test Vitest run, and a 607-module build. Unchanged WebExtension compatibility
passed typecheck, one 12-file / 64-test Vitest run, and 13-module production plus
15-module acceptance builds. The WebExtension worktree initially lacked its
ignored `node_modules`; exact lockfile dependencies were hydrated from the local
npm cache in offline mode with no tracked file, dependency declaration, lockfile,
configuration, or network change. The first command stopped at typecheck before
Vitest. Zero current-worktree Vitest processes were confirmed before the exact
successful command and after both frontend and WebExtension suites; no Vitest
test retry, worker, timeout, pool, isolation, reporter, or configuration changed.
Frontend/WebExtension production trees and package/config files remain exact to
the baseline.

Real Chrome, Edge, responsive, Chrome 200%, native Save As, live Steam, live IGDB,
and live OpenAI gates were omitted—not passed because this correction changes no
frontend, browser, extension, source-adapter, or public-response contract. No live
request, `.env`, credential, account, browser session, or provider dashboard was
accessed.

Material commit `c25e23b441864ea9d379a5126872dbfcd35d0485` (`fix: align
bilingual review population wording`) has sole parent
`cceb5dcdf4bf9cfe84a9b487db8a3c1fe2e8b69b`, tree
`ccd93abc2779962b22ab1b18c5119e3cf9b83ab1`, and exact 11-file /
761-insertion / 24-deletion scope. Key blobs are `dfe6c5f17e0d983ec81fabfe6d483160d1052ba6`
for the trust validator, `45e8adaef0a349049de6f9db7da4613be7230111`
for the provider, `bc9ffcc8d7e92c4484f1a4bffa8b88c8feea7345`
for the v2 prompt, and `4c0d77a7b3ac73a24b4d24d9e10dd93d6e4745ce`
for the correction contract. The v1 prompt retains baseline blob
`e261a42808fee8c642a71b8ea8a519d0b233163e`.

Clean primary `main` fast-forwarded without a merge commit. Merged-tree Ruff and
198 owning/adjacent tests passed with the existing warning. The first unprivileged
merged-tree check stopped before tests when Ruff could not write its normal cache
in the primary worktree; the escalated command passed Ruff, then a 10-second outer
tool wait interrupted pytest output before any complete test result. A precise
process check found zero residual primary-worktree pytest processes, and the exact
test command then passed with only the outer wait enlarged. These were environment
and orchestration interruptions, not test retries or assertion failures.

The first push advanced only `main` from the baseline to the material commit.
Local `main`, `origin/main`, `FETCH_HEAD`, direct remote `main`, and GitHub
connector read-back aligned at `c25e23b441864ea9d379a5126872dbfcd35d0485`;
baseline comparison was ahead one and behind zero. The feature branch remains
local-only, its remote ref and corresponding pull request are absent, and the
remote tag snapshot is unchanged. This compact correction changes only this file
and `docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively. No pull request,
tag, or GitHub Release was created or changed.

### Phase 6G-G10B — Steam User Reviews Bounded Bilingual Player-Feedback Source MVP

G10B implements the separately approved bounded player-feedback source over the
exact G10A/G10A.1 method. The feature branch
`codex/phase-6g-g10b-bilingual-steam-player-feedback` was created from exact pushed
`main` `01d0d34ad7741322e64fc708deb4bc0aab677539`. The canonical runtime contract is
[the G10B MVP contract](docs/phase_6g_g10b_steam_user_reviews_bounded_bilingual_player_feedback_source_mvp_contract.md).

The sole nineteenth operation is an explicit direct IGDB + Steam Store + bilingual
player-feedback report. The sole twentieth operation is a capability-isolated
player-feedback browser continuation after the existing exact same-AppID age-gate
classification. Both routes retain the same strict IGDB/Steam binding, current-
response presenter, one extraction plus one primary-selection maximum, `store=False`,
and atomic publication. G9B and G9B.2 remain separate unchanged operations; their
18-draft schema, direct/browser behavior, pairings, and outputs are not widened.
The production WebExtension package and permission boundary are unchanged.

The review source makes exactly four fixed, non-paginated requests in English-
positive, English-negative, Simplified-Chinese-positive, Simplified-Chinese-negative
order. It receives at most twenty reviews per stratum, projects at most four eligible
unique reviews per stratum, permits no quota borrowing, and treats each language's
positive/negative pair atomically. A successful report therefore has two, four, or
six ordered Source Records. The public review records contain bounded count/time-
scope metadata rather than review or author identity.

A capability-private 32-draft multi-reference schema exposes preset-specific owner
slots and maxima. Deterministic Python validates reference ownership, language
scope, distinct normalized-text hashes, cross-language thresholds, exact English
aggregate prefixes, PII/identity patterns through original and NFKC detection text,
and exact-overlap rejection before trusted IDs and before the primary selector.
Publication is aggregate English paraphrase only. Count-only coverage and fixed
limitations state that the recent bounded samples are not representative sentiment,
market prevalence, nationality, residence, sales region, or market evidence.

Raw responses, raw reviews, author identities, pairings, source material, and report
responses are request/process-memory scoped and are not persisted. G10B adds no
Project Record, report history, latest-five history, raw snapshot, public schema
migration, new browser permission, retry, repair, pagination, translation call,
fallback, discovery, or automatic matching. All implementation and verification
uses checked-in fixtures, fake transports, and fake providers; no live Steam,
Twitch, IGDB, OpenAI, Wikidata, credential, account, Cookie, or provider-dashboard
access is accepted by this slice.

Pre-delivery automated verification passed Ruff formatting over 248 files, Ruff
lint, strict mypy over 161 source files, 218 focused Python tests, and both the
clean and hostile-provider 1,457-test full pytest suites. Fixture-default CLI
compatibility retained six sources and twelve sections with no private
`support_mode` leakage; the Markdown and JSON SHA-256 values were respectively
`bc8585e4855cbc130f7af3395acd5d759fc5354761311169ddb951d921b8e3a3` and
`c706131ea7b67dfed5671fc717b72aebb08b1af8099b7056724a6b1d5d1be6a7`.
Frontend verification passed typecheck, the default-parallel 42-file / 746-test
suite, and the 607-module production build. The unchanged WebExtension passed
typecheck, its 12-file / 64-test suite, and both production and isolated offline-
acceptance builds. The isolated wheel retained the exact twelve-prompt package;
its SHA-256 was
`30e59873f6c28ab5675a0056de7cc80e6710b3e800e7c948b2ebb8add2ae3d86`.

Real local-only Chrome and Edge acceptance completed the direct full, direct
partial-language, and capability-specific age-gate/browser-continuation paths.
Full direct results published six ordered Source Records; partial results
published four, marked English source-unavailable and Simplified Chinese
collected, retained an available report section, and did not misclassify a
conflict. The two final browser-assisted reports both completed with six Source
Records. Their combined terminal ledger recorded eight review requests, two
extractor calls, two selector calls, and zero external requests. Both consoles
were clean, URLs stayed unchanged, and the visible report, Evidence, Markdown,
and JSON surfaces exposed no raw review, reviewer identity, token, hostile, or
offline sentinel. Download buttons were actually activated; automated tests own
the filename, MIME, and Blob-byte proof, while native Save As and disk read-back
are not claimed.

Responsive acceptance at 320, 390, and 640 CSS px had no page-level horizontal
overflow or duplicate IDs and kept actions and coverage cards readable. Real
Chrome page zoom changed from DPR 1.25 / 1,536 CSS px to DPR 2.5 / 768 CSS px,
proving 200 percent rather than a CSS transform or device-scale simulation. At
that zoom, keyboard opening focused the evidence-inspector heading visibly and
keyboard close returned visible focus to the exact trigger; download actions,
coverage cards, reflow, URL continuity, and the clean console remained intact.
User-visible Chrome and Edge extension detail pages confirmed the production
name, version `0.1.0`, unpacked production build, and service-worker form; the
built production manifest remains Manifest V3 with only `activeTab`, `scripting`,
and optional `http://127.0.0.1:5173/*`. Frontend tests prove no localStorage,
sessionStorage, or IndexedDB write. The browser-control sandbox did not expose a
native storage read-back API, so no separate native storage-inspector pass is
claimed.

Material commit `05853bce3eb42daea2007a130f44ef0f08304149` (`feat: add
bounded bilingual Steam review report`) has tree
`90fa5de043227caab7b48e7866d4ac5a7f0d30e4`, sole parent
`01d0d34ad7741322e64fc708deb4bc0aab677539`, and exact 46-file /
6,422-insertion / 164-deletion scope. Clean primary `main` fast-forwarded
`01d0d34..05853bc` without a merge commit, and the first push advanced only
`main`. Local `main`, fetched `origin/main`, `FETCH_HEAD`, direct remote `main`,
and GitHub connector commit read-back all aligned at the material SHA. The
approved feature branch remains local-only and unpushed; its remote ref is absent,
and connector search found no corresponding pull request.

The exact merged material tree again passed its worktree-local interpreter and
editable-install preflight, Ruff format/lint, strict mypy over 161 source files,
194 focused Python tests, and clean plus hostile-provider full pytest at
1,457/1,457 with the one existing Starlette/httpx warning. It also passed the
fixture-default CLI gate; frontend typecheck, default-parallel 42-file / 746-test
Vitest and 607-module build; WebExtension typecheck, 12-file / 64-test Vitest and
both builds; and isolated-wheel prompt inventory. The primary virtual environment
initially lacked the declared build backend, so `hatchling==1.31.0` and its
dependency were installed into that environment only before the successful wheel
rerun; repository dependencies and files did not change. Acceptance processes
were stopped, ports 4179, 5173, and 8011 were closed, bounded temporary acceptance
directories were removed, and both worktrees were clean before this correction.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. It changes
no runtime, test, API, schema, prompt, provider, frontend, WebExtension,
permission, dependency declaration, configuration, persistence, privacy, or
retention behavior. No remote feature branch, pull request, tag, or GitHub Release
was created or changed.

### Phase 6G-G11 — Provider-Neutral Game Match Aggregation and Report-Eligible Selection Planning

This completed `docs-only / planning-only / product-and-architecture contract /
no runtime implementation` slice started from exact pushed `main`
`a33ee3ad8045ca3c687756ad8b69c0867fcef6f0` (`docs: record command-runner
proxy governance status`), tree
`db9b982c0d7b06740074b448cdcb2cc9a75e1a67`, and sole parent
`a706c16080997e7b908e9293da2549660c8a59fd`. GitHub connector, native local
`main`, fetched `origin/main`, fresh `FETCH_HEAD`, and direct remote `main`
aligned at that baseline with ahead/behind zero/zero; the primary and task
worktrees were clean, and the target local and remote branch refs were absent.

The canonical future planning authority is
[the G11 game-match plan](docs/provider_neutral_game_match_aggregation_and_report_eligible_selection_planning.md).
G0 remains the overall product north star, G6 remains broader multi-source/
information-architecture planning authority, E5/G7.1 remains current identity-
search runtime authority, and G4/G9B/G10B remains current report runtime
authority. G11 plans only normalized `ProviderIdentityRecord` discovery rows,
non-destructive `GameIdentityMatch` grouping, volatile user-confirmed
`SelectedGameIdentity`, truthful report-capability projection, an exact-QID
Wikidata report-source seam, and a later conflict-visible IGDB + Wikidata report.

G11 selects backend-owned strict aggregation through the planned
`POST /api/game-identities/matches/resolve`, with React owning presentation,
original-record expansion, focus, and explicit selection. Deterministic Python
owns hard matches/conflicts, record preservation, game-likeness, selectability,
match IDs, and ordering. Title equality alone cannot create a strong match;
missing values are uncertainty; explicit hard conflict blocks aggregation; and
version, edition, remake, remaster, port, DLC, expansion, bundle, and franchise
relations remain same-game, related-but-distinct, or unresolved under explicit
rules rather than title similarity. Provider status may progress, but selectable
matches publish only after configured providers are terminal or the bounded
deadline expires. One provider's failure never erases another's valid records.

Initial G11A is a deterministic isolated technical preview with zero agent
calls. A separately approved G11A-family follow-through may use at most one
bounded no-tools/no-web/`store=False` structured ambiguity call over only the
deterministic ambiguous subset, with no retry or repair; failure leaves the
deterministic result unchanged. G11A adds no report source and does not replace
the current primary route. At G11 planning time, G11B separately planned exact-
QID deterministic Wikidata acquisition and a Wikidata-only profile report after
official property/transport review; that slice has since shipped as the bounded
runtime recorded below. G11C separately plans exact IGDB + Wikidata reacquisition,
ordered Source Records, visible source-local conflicts, explicit partial coverage,
optional revision-bound Steam continuity, compatibility with current G4/G9B/G10B,
and only then the provider-neutral primary-route cutover. All three require
separate runtime approval.

Material commit `c2561a7363f9a13734278d5e315de95f635e7ff3` (`docs: plan
provider-neutral game matching`) has tree
`385d366bc9fdfd44c38744aa5d131c40f666bc8b`, sole parent equal to the starting
baseline, and exact five-Markdown-file / 794-insertion / 1-deletion scope:
`AGENTS.md` 9/1, `README.md` 9/0, `docs/architecture.md` 52/0, the new canonical
plan 715/0, and `docs/provider_neutral_progressive_identity_search_contract.md`
9/0. The canonical blob is `586e66a2fd1ab20b3fcbf2835be7cfe1ab5ea0a7`.

Proportional verification passed exact approved scope; heading hierarchy and
uniqueness; balanced fences; table shape; relative-link targets; zero internal-
anchor references; 21 planning-completeness topics; eight current/future
coexistence checks; sensitive/private-pattern review; UTF-8 without BOM;
LF/final-LF; no trailing whitespace; mode `100644`; staged/worktree/committed
blob parity; and `git diff --check`. Preliminary validator-parser and over-strict
cross-line checks were excluded rather than counted as passes. Runtime,
frontend, backend, browser, provider, and WebExtension gates were omitted—not
passed—because this slice changes no executable behavior.

The command runner again had an unreachable process-scoped loopback proxy while
Windows User/Machine and Git system/global/local persistent proxy scopes remained
unset. The user-confirmed task endpoint was independently reachable and was used
only through exact-command Git configuration for fetch, direct remote read-back,
and push. The failed unoverridden direct attempt and sandbox-blocked fetch/
credential-helper attempts were excluded from authority evidence. No repository,
Windows, Git, Clash, DNS, `NO_PROXY`, or Environment persistence changed, and no
provider or live-source permission was implied.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `a33ee3a..c2561a7`. Post-push local `main`, fetched `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, GitHub connector latest-commit/commit/one-
commit comparison, exact five-file statistics, and canonical blob aligned at the
material commit with ahead/behind zero/zero. The feature branch remains local-
only and absent remotely, and connector search found no pull request.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. Current
G7.1 provider groups, current IGDB-only report eligibility, exactly twenty
operations, schemas, provider calls, sources, reports, prompts, report bytes,
WebExtension, history, and persistence remain unchanged. No Wikidata report
source, aggregation, deduplication, agent call, live-provider request, credential/
private-artifact access, remote feature branch, PR, tag, GitHub Release, or
Release-metadata action occurred.

### Tooling Governance — Git-Specific Proxy and SSH Command Environment Diagnostic Hardening

This completed `governance-only / stable coding-agent contract maintenance /
native-Git transport-environment diagnostic hardening / no runtime or
configuration change` slice started from exact pushed `main`
`7d78d7eb5bd3d8c8b4ffa296b9cfebc4c4b61408` (`docs: record Phase 6G-G11A
push status`), tree `9555fe85d41ac65c4acf44325f894c166f942517`, and sole parent
`8938c51bb00ffe4101af61244bf8b38d8386eea0`. GitHub connector, native local
`main`, `origin/main`, fresh `FETCH_HEAD`, and direct remote `main` aligned at
that baseline with ahead/behind zero/zero; the primary worktree was clean, and
the target local and remote feature refs were absent.

Material commit `a261b9519d0b063310abf2177adff43d6544970d` (`docs: harden git
transport environment diagnostics`) has tree
`0f2a1232c03468978769816edc66dcd9a312b4dd`, the starting baseline as its sole
parent, exact `AGENTS.md`-only / 79-insertion / 7-deletion scope, and final
`AGENTS.md` blob `2359f9faef9c18d9cf9d20d2fbb358b109b8ee92`.

The stable command-runner diagnosis now inspects an allowlist of generic proxy
variables plus Git-specific HTTP proxy, proxy-command, SSH-command, and SSH-
variant Process signals when present. It classifies HTTPS, SSH, `git://`, and
file/local remotes before attribution; makes the evidenced effective transport
path authoritative over variable presence; and adds origin-aware checks for
generic, URL-scoped, remote-scoped, and `git://` proxy configuration. Whole-
environment dumps, credential-bearing proxy URLs, private commands, keys, and
private paths are prohibited from diagnostic output.

Recovery remains command-scoped and non-persistent. An HTTPS proxy override is
allowed only for an evidenced HTTPS proxy-path failure under the existing
authorization conditions and cannot be reused for SSH, `git://`, package tools,
browsers, providers, or a general tunnel. SSH variables cannot be automatically
unset or overwritten; keys, SSH configuration, `known_hosts`, MFA, platform
denials, remote protocols, and sandbox policy cannot be changed or bypassed.

Proportional verification passed exact scope; heading hierarchy and uniqueness;
unchanged anchors; balanced fences; no-table applicability; resolved relative
links; list nesting; 88-column added-line wrapping; required-clause coverage;
forbidden-overclaim, hardcoding, credential, token, private-key, bearer, and
private-path checks; UTF-8 without BOM; LF and final LF; no trailing whitespace;
mode `100644`; `git diff --check`; and validated/staged/committed blob parity.
Runtime, frontend, backend, browser, provider, and WebExtension tests were
omitted—not passed, because no executable behavior changed.

The governance material first push completed over direct HTTPS. Later second-
push preflight and direct retries failed with reset, timeout, and port-443
conditions whose root cause was not proven. Generic and Git-specific Process
variables and persistent Git proxy configuration did not prove an effective
proxy path, and those failed attempts were excluded from authority evidence.

The user explicitly authorized one command-scoped, non-persistent alternate
HTTPS Git transport for the unfinished delivery. It was used only for the final
fresh fetch, direct read-back, second push, and post-push reconciliation; it was
not classified as a root-cause repair. No Windows, Git, repository, Clash, DNS,
`NO_PROXY`, SSH, or Environment persistence occurred. Clean primary `main`
fast-forwarded without a merge commit; the material first push was
`7d78d7e..a261b95`, and the two-file status commit
`2a907d1413284f69cc7ce955a90a13cd77dcabdb` completed the second push. Final
local `main`, fetched `origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and
GitHub connector read-back aligned at `2a907d1413284f69cc7ce955a90a13cd77dcabdb`
with ahead/behind zero/zero. The feature branch remained local-only and remote-
absent, and no pull request was created.

This slice changed no G11A runtime, twenty-one-operation API, test contract,
Environment, Git/Windows/Clash/DNS/SSH configuration, remote URL, dependency,
helper/script, provider traffic, credential/private artifact, tag, GitHub Release,
or Release metadata.

### Phase 6G-G11C.1 — Technical-Preview Report-Handoff and Selection-Invalidation Closure

This approved `frontend-only Advanced technical-preview runtime correction /
existing G4 handoff reuse / combined terminal selection lifecycle closure` slice
started from exact pushed `main` `d730c0a28f919d003e47dba3c1265ed6776fc9ce`,
tree `57b09fc05631761babdf4cba01f80e34862e5b54`, whose sole parent is
`fe76538f308e204fb78277cc8aaa43e02e6ff049`. It adds no backend operation or
production Python change.

An eligible explicit IGDB-only selected match now derives only the existing G4
ID/title/revision request and calls `POST /api/research-reports/igdb-game-profile`
through the existing client. Selection remains request-free. The shared automatic-
report presenter retains Report, Evidence, Markdown, JSON, inspector, focus, and
exact download ownership. Route/type-scoped compatibility keys plus the operation
discriminant prevent IGDB, Wikidata, and combined results from crossing selection
families.

Only a current combined envelope error category `source_identity_mismatch` now
invalidates the volatile selected identity, aggregate match result/envelope, prior
report/target/envelope, pending ownership, and open inspectors. Inputs remain,
late invalidated completions are ignored, a safe live-region message requires a
new Resolve/Select, and focus returns to **Resolve game matches**. Ordinary source,
provider, busy, network, or invalid-response failures preserve the selected match,
aggregate result, compatible report, inspector/tab continuity, and retry; combined
one-source partials remain successful replacement publications.

The runtime remains exactly twenty-three FastAPI operations and twenty-two health
capabilities. G7.1 remains the primary route and G11D remains separately gated.
The public schemas, analysis `3c.3`, model/source behavior, successful exactly-two-
call G4/G11B/G11C contracts, persistence/history, dependencies/lockfiles,
Environment configuration, and WebExtension production are unchanged.

Material commit `84a55cacdcdca821aa75c6286db19c1336c1f4b6` (`fix: close
G11C preview report handoff`) has exact tree
`da9d25dc38bf35bf91687e52f1a14e11142446d1`, the starting baseline as its sole
parent, and exact 13-file / 846-insertion / 34-deletion scope. Verification passed
Ruff format over 276 files, Ruff lint, strict mypy over 179 source files, 55
focused pytest tests, clean and seven-variable-hostile full pytest at 1,641/1,641,
frontend focused 3-file / 59-test and default-parallel 46-file / 793-test Vitest,
frontend typecheck and 610-module production build, and unchanged WebExtension
typecheck / 12-file / 64-test / production and acceptance builds. Static gates
confirmed 23 FastAPI method/path operations, 22 health capabilities, unchanged
production Python, unchanged WebExtension production/dependencies/locks, unchanged
project dependency/Environment files, clean diff/encoding/LF/final-LF/mode/secret
scans, and valid changed-document headings/fences/new links/history row.

Fake/offline Chrome acceptance covered IGDB-only selection, Generate, the shared
four views, both downloads, evidence-inspector focus return, combined 2-of-2
success with three unresolved-difference groups, ordinary-failure continuity,
terminal mismatch recovery, and a truthful one-source partial. Exact 320, 390,
and 640 CSS-pixel checks had no root overflow or visible-button overlap. Mandatory
real Chrome 200% acceptance measured DPR 2.5 at 768 CSS pixels, 760-pixel client
and scroll widths, zero overflow, and zero visible-button overlap; the IGDB-only
and combined success / ordinary failure / mismatch paths passed. Edge at DPR 1.25
independently passed the same critical IGDB-only and combined continuity/mismatch
smoke with clean console and no overflow. The loopback ledger confirmed one exact
IGDB source call plus exactly one extractor and one synthesizer call, and exactly
two OpenAI calls for successful combined publication; no live provider ran.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
material as `d730c0a..84a55ca`. Immediate native local, fetched `origin/main`,
fresh `FETCH_HEAD`, direct remote `main`, and GitHub connector read-back aligned at
the material commit with ahead/behind zero/zero, and no same-name pull request or
remote feature branch exists. The command-runner sandbox had generic plus Git-
specific HTTP(S) proxy variables injected to an unavailable loopback endpoint;
the approved non-sandbox process had those variables unset but direct HTTPS was
unreachable. Windows User/Machine and Git system/global/local persistent proxy
scopes remained unset/no-match, SSH overrides were irrelevant to the HTTPS remote,
and DNS resolved. The user-authorized listener check identified a user-controlled
loopback proxy; one exact command-scoped `ls-remote` proved it, and only required
native Git fetch/direct-read/push commands used it. Failed attempts were excluded.
No repository, Windows, Git, Clash/Mihomo, DNS, SSH, or Environment persistence
occurred, and no provider or live-source permission was implied. This compact
status correction changes exactly this file and
`docs/history/milestone_history.md`; its own pushed SHA is intentionally not
self-recorded. No remote feature branch, pull request, tag, GitHub Release, or
Release metadata was created.

### Phase 6G-G11C — Combined IGDB + Wikidata Conflict-Aware Report Foundation

This completed `Advanced-tools technical-preview runtime / exact-ID IGDB plus
exact-QID Wikidata source coordination / conflict-aware combined and truthful
partial publication` slice started from exact pushed `main`
`d54d10a044581599cac009a57741a9390944084f`, tree
`08220dd01ea028e9ba950c990cbee87acc5089bf`. Native local, fetched
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and GitHub read-back
aligned before implementation. Material commit
`fe76538f308e204fb78277cc8aaa43e02e6ff049` (`feat: add combined IGDB
Wikidata report`) has tree `bde951592a6320d687c8272877a9307377f047af`,
the starting baseline as its sole parent, and exact 43-file / 4,108-insertion /
192-deletion scope. It adds the sole twenty-third FastAPI operation,
`POST /api/research-reports/igdb-wikidata-game-profile`, and the sole twenty-
second health capability.

G11C is isolated under **Advanced tools** → **Examples and technical demos** →
**Game match technical preview**. One explicit combined selection is bound
statelessly to its selected match ID, aggregation revision, selection revision,
ordered Wikidata/IGDB member references, and selected title. A run preflights the
existing OpenAI report provider, freshly reacquires exact-ID IGDB and exact-QID
Wikidata source-local profiles under one bounded source stage, and classifies the
fresh cross-source relation as `revalidated`, `relation_unverified`, or
`contradicted`. Only source-local member drift or a contradicted strong relation
invalidates the whole selection. Ordinary single-source failure may publish an
`igdb_partial` or `wikidata_partial` report with explicit outer coverage and
`cross_source_relation_unverified`; two ordinary failures publish nothing.

Every successful publication uses the stable provider-neutral research object and
G11C-specific Source Records, time scopes, reuse notes, deterministic scope facts,
and foundation disclosure. The implementation deliberately removes the G4 one-
source and G11B no-second-provider language from combined and partial G11C source
content while leaving those original paths unchanged. Wikidata label resolution
retains the existing selector-private owner-key boundary. Deterministic Python may
compare only `release_date`, `platform`, and `game_mode`, in that order, and only
when the associated source-local facts completely represent the compared values.
Each unresolved group owns complete `SourceReference.locator` observations and is
created before fact IDs from a no-cycle selected-binding payload; conflict facts
migrate deterministically while the research object, collected source, and
unaffected fact IDs retain only their contracted conditional continuity.

The shared report core retains `available` → `conflicting_sources` → coverage
section-status precedence. Existing source-error and linked-label limitation codes
remain aligned. Runtime and report-generation reason codes and explanations are
identical across the Python API and TypeScript frontend. G11C owns one private
OpenAI preset, prompt, segment/slot registry, source-specific owner budgets, and
exactly two no-tools `store=False` Responses calls on every successful combined or
partial publication. The operation-specific Markdown/JSON wrapper owns coverage,
selection binding, relation status, warnings, and unresolved groups; the public
automatic-report schema and its twelve-section presenter remain unchanged.

Final static and automated gates passed `git diff --check`, Ruff format/check over
275 files, strict mypy over 179 source files, and the complete 1,641-test pytest
suite with only the existing Starlette deprecation warning. Frontend typecheck,
the default-parallel 46-file / 782-test Vitest suite, and the 610-module production
build passed with only the known chunk-size advisory. The unchanged WebExtension
passed typecheck, 12-file / 64-test Vitest, and both production and acceptance
builds. The first managed-sandbox Python attempts failed only while creating or
traversing temporary fixture directories; the valid identical full run outside
that filesystem restriction passed. The first full frontend attempt stopped at an
outer 244-second wait with no terminal result; its two exact residual Vitest
processes were removed, and the identical unchanged suite passed with a larger
outer wait. No assertion, worker, retry, timeout, pool, isolation, or configuration
contract was weakened.

Independent fake/offline Chrome acceptance passed combined success, the expected
synthetic provider failure, compatible-result continuity, recovery, 2/2 coverage,
`revalidated`, three deterministic unresolved groups, complete IGDB/Wikidata
locators, inspector close/focus return, Report/Evidence/Markdown/JSON presentation,
download actions, clean console, loopback-only page network, and exact 320/390/640
CSS-pixel containment. User-established real Chrome 200% was measured as DPR 2.5,
768 CSS-pixel inner width, and 760/760 document containment against the 1,536-
pixel outer width; the full combined path, report, difference inspector, complete
locators, downloads, clean console, zero root/body horizontal overflow, and zero
visible-button overlap passed. Browser automation could not reset that user-
established site zoom, so Chrome remains at the user-selected 200% rather than
claiming a false restoration. Independent Edge acceptance passed combined success,
an expected 502 with prior-compatible-report continuity, recovery, conflict
inspection, exact locator display, focus return, clean console, and loopback-only
network.

All source, OpenAI, identity, and browser-acceptance ledgers were synthetic or
fake. No live IGDB, Wikidata, Steam, Twitch, or OpenAI acceptance occurred; no
credential, `.env`, provider dashboard, raw private artifact, source snapshot,
Project Record, report history, or persistence was read or retained. G11C adds no
primary-route cutover, agent assistance, third source, Steam binding migration,
public automatic-report schema migration, analysis `3c.3` change, WebExtension
change, deployment, auth, remote feature branch, pull request, tag, or GitHub
Release. Clean `main` fast-forwarded without a merge commit and first-pushed only
`main` as `d54d10a..fe76538`; the push result and GitHub commit read-back confirmed
the material commit. Two immediate native/direct HTTPS read-back attempts then
failed transiently (connection reset, then port-443 unreachable) despite all
generic and Git-specific Process/User/Machine proxy variables, SSH overrides, and
Git system/global/local proxy configuration being unset/no-match and DNS resolving
independently. Those failed reads are excluded; no transport setting was changed.
The final native/direct read-back and second-push reconciliation are recorded by
the compact status commit. The feature branch remains local-only. Acceptance
services were stopped and their loopback ports released before delivery.

### Phase 6G-G11B.1.1 — Wikidata Composite-Request Docstring Terminology Correction

This completed `one-file comment-only source terminology correction / post-
G11B.1 internal authority alignment / non-runtime / zero new user story` slice
started from pushed `main` `6222547f8b1c0f9b255148dd93977af6f6d36761`
(`docs: record Phase 6G-G11B.1 push status`), tree
`a9a93bd91a348a4f8a964cd4d68275edad4a8e45`, with sole parent
`8b41e3b64ca6a458a97ce1709440ff06d69ce010`. Native local `main`, fetched
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and GitHub connector
read-back aligned at that baseline with ahead/behind zero/zero; primary and
feature worktrees were clean, and the local-only target branch, remote feature
branch, and matching pull request were absent before implementation.

Material commit `3600724e1d10cd3f78b182472fd8059bf87387fe` (`docs: align
Wikidata request docstrings`) has tree
`43ffbda246adfa85733d65c972e29e6c8ab7263f`, the starting baseline as its sole
parent, and exact one-file / 5-insertion / 5-deletion scope in
`src/game_market_intel/sources/wikidata_game_profile.py`. It changes exactly the
five approved transport/client/service docstrings from stale whole-client
single-request terminology to the bounded primary-entity plus optional
labels-only lifecycle. The module one-logical-source docstring, executable AST,
and all six ordinary `No retry was attempted` error strings are unchanged.

The exact worktree interpreter/editable-install preflight, `py_compile`, focused
Ruff format and lint, old/new/stale literal counts, non-docstring AST equality,
complete and word diffs, UTF-8-without-BOM/LF/final-LF/mode checks, and Git scope
checks passed. Repository-wide mypy, pytest, frontend typecheck/Vitest/build,
WebExtension, browser/reflow/real-zoom, and live-provider gates were omitted—not
passed because the material change is internal docstrings only.

After explicit user approval, governance follow-through commit
`6c9556ed09fa61bd85f5e19373da8b05f1e975df` (`docs: document loopback Git
proxy recovery`) has tree `7d69f3d522b66fe4b3526387918efecb663d7418`,
the docstring material as its sole parent, and exact `AGENTS.md`-only /
18-insertion scope. It permits a user-authorized read-only Windows loopback
listener-table query, treats a discovered listener only as a candidate, requires
one exact command-scoped native `ls-remote` proof, and limits the verified
endpoint to exact Git fetch/direct-read/push commands. It hardcodes no endpoint,
port, process name, username, or machine path. Required-clause, forbidden-
hardcode, wrapping, complete/word diff, UTF-8/LF/final-LF/mode, and Git static
checks passed; runtime gates were omitted—not passed.

Clean `main` fast-forwarded without a merge commit and first-pushed only `main`
as `6222547..6c9556e`. Post-push native local `main`, fetched `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, and GitHub read-back aligned at the governance
commit with ahead/behind zero/zero; GitHub compare independently returned the
same two commits and exact two-file / 23-insertion / 5-deletion scope. The
command runner had Process-only generic and Git HTTP(S) proxy injection through
an unavailable loopback endpoint; Windows User/Machine and Git persistent proxy
scopes remained unchanged. After user authorization, only a read-only listener
query and exact command-scoped Git recovery were used. No repository, Windows,
Git, Clash/Mihomo, DNS, SSH, or Environment persistence occurred; invalid failed
attempts were excluded, and no provider or live-source permission was implied.

This compact correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. There is
no runtime, API, schema, operation, capability, request, transport, user-facing
error, test-contract, product, G11C, persistence/history, live-provider,
dependency, remote feature branch, pull request, tag, GitHub Release, or Release
metadata change.

### Phase 6G-G11B.1 — Bounded Wikidata Linked-Item Label Resolution and Readability Hardening

This completed `backend/report-source bounded runtime hardening / G11B linked-
item readability correction / G11C prerequisite / zero new primary user story`
slice started from exact pushed `main`
`a316b4da1f364c4f878515724ec0d4f944077805` (`docs: record Phase 6G-G11B push
status`), tree `87224c04069416c4fa90792192c5f0378cb4381b`, with sole parent
`762eede8169b9759c852b38533b40f394658dc1d`. Native local `main`, fetched
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and GitHub read-back
aligned at that baseline before implementation; both primary and target
worktrees were clean, the feature branch was local-only, and no matching remote
feature branch or pull request existed.

The 2026-08-11 read-only official review covered current Wikimedia/Wikidata/
MediaWiki Action API and source-generated `wbgetentities` documentation,
Wikidata data access, API etiquette and User-Agent guidance, `maxlag`, and
language fallback. It confirmed pipe-separated multi-ID requests, the ordinary
50-entity ceiling, `props=labels`, `languages`, `languagefallback=1`, descriptive
User-Agent and gzip expectations, and `maxlag=5`. The review made no live entity,
search, SPARQL, GraphQL, REST, or provider request and found no change that
invalidated the approved one-batch design.

The existing exact-QID primary request remains unchanged and hard-failing. After
strict primary projection, deterministic Python now collects stable first-seen
linked QIDs in the fixed `P31`, `P178`, `P123`, `P400`, `P136`, `P179`, `P404`
family order, requests labels for at most the first 32 unique QIDs through one
optional labels-only `wbgetentities` GET, and reconstructs results in requested
order rather than response-object order. Selection is exact requested language,
then actual English, then exact QID. Every item retains its QID and entity URL;
missing, malformed, unsafe, oversized, timed-out, `429`, `maxlag`, retry-advised,
or otherwise unavailable optional label data fails soft to count-only typed
limitations without retry, pagination, fan-out, fallback request, or partial
trust of a malformed response. The label stage is bounded to 5 seconds and
262,144 decompressed bytes inside a 16-second composite lifecycle. Stable-prefix
content-bound degradation preserves an otherwise valid primary source.

The final private canonical projection remains one Wikidata source and includes
nullable label and actual-language keys in its digest, safe excerpt, locators,
and deterministic facts. Resolved facts render `"Label" (QID)` and unresolved
facts render the exact QID; conditional limitations replace the former
unconditional no-label-request note. The batch creates no second Source Record,
provider source, source family, triangulation, recursive expansion, or model
input. OpenAI still sees only the existing bounded description segment and a
successful run still makes exactly two `store=False`, no-tools, no-web Responses
calls. The exact 22-operation API, 21-capability health inventory, existing
request/result discriminant, public automatic-report and `3c.3` schemas, property
allowlist, G7.1 primary route, G11A selection ownership, G4/G9B/G9B.2/G10B paths,
and frontend/WebExtension production contracts remain unchanged.

Final automated verification passed Ruff format and lint over 179 files, strict
mypy over 175 source files, 519 focused Python tests, and clean plus hostile-
environment full pytest at 1,634/1,634 with the one existing Starlette warning.
The exact route/capability/schema hashes, two-call/no-third-call, source locator,
response-size, CLI, G4/G9B/G9B.2/G10B, G11A, static-forbidden-pattern, and
unchanged-contract gates passed. Frontend verification passed typecheck, focused
2-file / 14-test Vitest, default-parallel 46-file / 780-test Vitest, and the
610-module build with only the known chunk advisory. Unchanged WebExtension
verification passed typecheck, 12-file / 64-test Vitest, and 13-module production
plus 15-module acceptance builds.

Fake-backed Chrome covered all-label, partial-label, whole optional-stage
unavailable, primary-source failure, and compatible-prior-result continuity;
Edge covered success/failure continuity. Chrome proved Report/Evidence/Markdown/
JSON, one Source Record, exact linked QIDs/URLs/labels/languages, inspector focus
and close return, keyboard transitions, both exact browser-local downloads, clean
console, loopback-only network, and 320/390/640 containment. The user established
and explicitly confirmed real Chrome 200%; the coding agent then observed DPR
2.5 against the 1.25 baseline and completed report/evidence/inspector/download/
focus/reflow/console/network acceptance with zero root overflow, clipped relevant
label/QID text, or overlapping visible controls. Zoom restoration remains with
the user. No live Wikidata, IGDB, Twitch, Steam, or OpenAI call, credential, or
`.env` access occurred. Acceptance processes were precisely attributed and
stopped, ports 5173/8011 were released, and the bounded external temporary root
was removed and rechecked absent.

Material commit `8b41e3b64ca6a458a97ce1709440ff06d69ce010` (`feat: resolve
Wikidata linked item labels`) has tree
`0851306fe825ec15fe26918a6d4936398f313c48`, the starting baseline as its sole
parent, and exact 19-file / 2,074-insertion / 61-deletion scope. Clean primary
`main` fast-forwarded without a merge commit and first-pushed only `main` as
`a316b4d..8b41e3b`. Post-push local `main`, fetched `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, and GitHub connector read-back aligned at the
material SHA with ahead/behind zero/zero; GitHub compare independently returned
one commit and the same 19-file / 2,074-insertion / 61-deletion scope.

This compact correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. Final
local/fetched/direct/GitHub reconciliation is required to align at that status
commit with ahead/behind zero/zero. This slice adds no G11C combined report,
primary-route cutover, source scoring, new property, public schema migration,
persistence, history, Project Record, dependency, Environment, network/machine
configuration, remote feature branch, pull request, tag, GitHub Release, or
Release metadata.

### Phase 6G-G11B — Exact-QID Wikidata Profile Source and Wikidata-Only Report MVP

This completed `bounded backend/report-source/frontend runtime / exact-QID
Wikidata-only current-response report` slice started from exact pushed `main`
`2a907d1413284f69cc7ce955a90a13cd77dcabdb` (`docs: record git transport
environment governance status`), tree
`5c2965ab0ec663f075ae36a1eb80fcfc29b82ba9`, with sole parent
`a261b9519d0b063310abf2177adff43d6544970d`. Native local `main`, fetched
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and the GitHub connector
aligned at that baseline before implementation; the primary worktree was clean
and the target remote feature ref was absent.

Material commit `e5a50ddec95284b197952190cfa126d1b7507f32` (`feat: add
Wikidata profile report`) has tree
`7e529fe06f72c8abab6645b51761200ff0dce896`, the starting baseline as its sole
parent, and exact 49-file / 3,810-insertion / 121-deletion scope. Before runtime
editing, the 2026-08-11 official review covered the Wikibase Action API and
`wbgetentities` help; MediaWiki error, JSON v2, maxlag, etiquette, access-policy,
and rate-limit documentation; Wikibase JSON/data-model and statement-rank help;
Wikidata CC0/data-access documentation; and official pages for `P31`, `P577`,
`P178`, `P123`, `P400`, `P136`, `P179`, `P404`, `P856`, `P1476`, `P1733`, and
`P5794`. No live entity request was made.

The new strict source makes one credential-free exact-QID `wbgetentities` GET
with labels, descriptions, aliases, and claims; requested-language plus English
fallback; `maxlag=5`; `trust_env=False`; no redirects, retry, pagination,
fallback, or linked-item label request; and bounded time/body/projection limits.
Atomic projection accepts only the fixed property/datatype allowlist, keeps item
values as unresolved exact QIDs, records typed limitations, validates selected
title against returned label/alias/`P1476`, and discards raw bytes. Deterministic
Python owns structured facts, IDs, sections, claims, coverage, evidence, and
rendering. Only one bounded description segment can reach the selected extractor;
a successful run makes exactly two `store=False`, no-tools OpenAI Responses calls
(extractor plus primary-fact selector), with no web, repair, retry, fallback, or
partial publication.

The sole new operation is
`POST /api/research-reports/wikidata-game-profile`
(`research_report_wikidata_game_profile_run`), bringing the local inventory to
exactly 22 method/path operations. It returns the unchanged current report schema
with exactly one Wikidata Source Record and `Cache-Control: no-store`. The G11A
technical preview adds only the explicit **Generate Wikidata-only report** action
for a selected Wikidata-only match and reuses the current Report/Evidence/
Markdown/JSON presenter, evidence inspector, focus continuity, and browser-local
downloads. Selection alone makes no report request; IGDB-only behavior remains
unchanged, combined matches were unsupported at G11B delivery, and compatible
prior results are preserved on a failed rerun. G11C has since added only its
separate combined-match action under the contract recorded above.

Final automated verification passed Ruff formatting over 268 files and lint,
strict mypy over 174 source files, 155 focused Python tests, and clean plus
hostile-environment full pytest at 1,600/1,600 with the one existing Starlette
warning. Frontend verification passed the focused 8/8 G11B tests, typecheck, the
default-parallel 46-file / 780-test Vitest suite, and the 610-module build with
only the known chunk-size advisory. The first full Vitest command reached only an
outer shell wait limit at 184 seconds, with no assertion, test-timeout, Worker/RPC,
unhandled, or final-exit failure; the exact command then passed in 557.56 seconds
after only the outer wait was enlarged, with default pool, isolation, parallelism,
timeouts, retries, and reporter unchanged. The unchanged WebExtension passed
typecheck, 12-file / 64-test Vitest, and both production and acceptance builds.

Independent fake-backed Chrome acceptance covered explicit generation, success,
safe and stale failures, identity mismatch, combined/IGDB-only boundaries, one
Source Record, QID evidence and limitations, inspector focus/return, route
continuity, exact current-response downloads, clean console, loopback-only page
network, and 320/390/640 CSS-pixel containment. At user-confirmed real Chrome
200%, DPR was 2.5 with 551 CSS-pixel inner width against 1,116 outer width; report,
inspector, keyboard/focus, and no-root-overflow gates passed. After the user
restored 100%, DPR 1.25, 1,102/1,116 widths, clean console, and no overflow were
verified. Independent Edge acceptance proved success followed by an expected 502
while preserving the prior report, Report tab, and open inspector. All provider
and source ledgers were fake; no live Wikidata, IGDB, Twitch, Steam, or OpenAI
request, credential, `.env`, or provider dashboard was used.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `2a907d1..e5a50dd`. Post-push local `main`, fetched `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, and GitHub connector commit read-back aligned
at the material SHA with ahead/behind zero/zero. A restricted fetch unable to
write worktree metadata and a restricted direct read routed through an unreachable
loopback endpoint were excluded; the supported approved direct-HTTPS path
completed without using the separately authorized alternate endpoint. G11B made
no persistent network, Git, Windows, repository, Clash, DNS, `NO_PROXY`, SSH, or
Environment change.

The mandatory stale-authority audit then found that the current Future-boundaries
section in `docs/architecture.md` still omitted the shipped G10B/G11A/G11B source
and route boundaries and still said twenty operations. Because that file was not
inside the original two-file status scope, delivery stopped until the user
explicitly approved one architecture-only correction before final status closure.
Correction commit `762eede8169b9759c852b38533b40f394658dc1d`
(`docs: correct current G11B architecture boundary`) has tree
`00216e682f3a400c78e37a5de3cf89ad54f8662d`, sole parent equal to the material
commit, and exact one-file / 14-insertion / 11-deletion scope. It changes no
runtime or test contract; UTF-8/LF/final-LF, no-BOM, current-boundary wording,
exact scope, mode, and diff checks passed, while runtime gates were omitted—not
passed—because this correction is Markdown-only. Clean `main` fast-forwarded and
the second push advanced only `main` as `e5a50dd..762eede`; native local,
`origin/main`, fresh `FETCH_HEAD`, direct remote, and GitHub connector read-back
aligned at the correction with ahead/behind zero/zero.

Acceptance servers and fake providers were stopped, ports 5173 and 8011 were
released, current-worktree Vitest/Python residues and bounded task temporary roots
were removed, and browser sessions were finalized. This compact pushed-status
correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the final third push rather than recorded recursively here. The feature
branch remains local-only and remote-absent. G11B adds no G11C combined report,
primary-route cutover, search-transport change, second source, public schema
migration, persistence, history, Project Record, deployment, auth, pull request,
tag, GitHub Release, or Release metadata.

### Phase 6G-G11A — Provider-Neutral Game Match Aggregation and Selected-Identity Foundation

This completed `backend-and-frontend bounded runtime foundation / deterministic
provider-neutral identity aggregation / isolated technical preview` slice started
from exact pushed `main` `317f273a8e907dbaecfca34322b5f5cf6ab68118`
(`docs: record Phase 6G-G11 push status`), tree
`27cff2a32c0fc5384f62602f0082ce9893af0a28`, and sole parent
`c2561a7363f9a13734278d5e315de95f635e7ff3`. Native local `main`, fetched
`origin/main`, fresh `FETCH_HEAD`, direct remote `main`, and the GitHub connector
aligned at that baseline before implementation.

Material commit `8938c51bb00ffe4101af61244bf8b38d8386eea0` (`feat: add
provider-neutral game match preview`) has tree
`dcca2d6d20fd6f64a0099197f5b73a7cd2db20fa`, sole parent equal to the
starting baseline, and exact 40-file / 5,897-insertion / 121-deletion scope. It
adds the sole twenty-first FastAPI operation,
`POST /api/game-identities/matches/resolve`, over the unchanged current IGDB and
Wikidata identity services. Strict provider records are preserved exactly once;
deterministic Python owns game-likeness, strong/possible/single-source/unresolved
matching, hard conflicts, version/parent relations, fixed ordering, partial-
provider outcomes, IDs, validation, response bounds, and capability truth.

The React destination is isolated under `Advanced tools` → `Examples and
technical demos` → `Game match technical preview`. It owns only volatile
`SelectedGameIdentity` state, preserves valid demo-leaf round trips, exposes
original provider records and exact candidate links, and truthfully separates
identity selectability from current report support and generation readiness. It
does not mutate the G7.1 primary route, create report/evidence state, call an agent
or LLM, persist history, or hand a selection to any report operation. At G11A
delivery, neither later slice had shipped. G11B has since shipped only its
Wikidata-only action, and G11C has since shipped only its separate combined-match
conflict-aware action recorded above.

Final verification passed Ruff format over 261 files and lint, strict mypy over
168 source files, 44 focused backend tests, clean and hostile full Python runs at
1,579/1,579, 43 compatibility checks including all six frozen report-byte hashes,
frontend typecheck, the post-focus-fix default-parallel 46-file / 775-test suite,
and the 610-module production build. WebExtension typecheck, 12-file / 64-test
Vitest, and production/acceptance builds remained green. Eight observed slow-
machine frontend tests received only local per-test timeout increases; assertions,
global timeout, workers, parallelism, retries, and Vitest configuration remained
unchanged.

Independent Chrome acceptance covered strong, partial, conflict, fan-out,
single-source, cancellation/stale-response, selection, round-trip, focus, and
side-effect flows. Independent Edge acceptance covered the strong two-provider
and partial-provider paths. Exact CSS client/scroll widths were 320/320, 390/390,
and 640/640 with form, status, title, badges, capability rows, details, candidate
links, primary/secondary matches, selection, and Cancel controls contained. Real
Chrome UI was set to exact 200% through the verified native window; page device
scale measured `2.5` against Windows applied DPI `120`, yielding zoom factor
`2.0`. The keyboard-only Resolve/details/Select/Cancel/Back path, focus ring, and
760/760 containment passed, after which Chrome was restored to 100%. Both page
console ledgers were clean; page network was loopback-only; URL, history,
localStorage, sessionStorage, IndexedDB, Project Records, reports, and downloads
were unchanged. Browser-control-client telemetry outside the page ledger was
excluded from application evidence.

The command runner injected an unreachable process-scoped loopback proxy while
Windows User/Machine and Git system/global/local persistent proxy scopes remained
unset and DNS resolved independently. The user-confirmed task endpoint was
reachable and was used only through exact-command Git configuration for fetch,
direct remote read-back, and push. The unoverridden failed attempts were excluded
from authority evidence. No repository, Windows, Git, Clash, DNS, `NO_PROXY`, or
Environment persistence changed, and no provider or live-source permission was
implied.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `317f273..8938c51`. Post-push local `main`, fetched `origin/main`, fresh
`FETCH_HEAD`, direct remote `main`, and GitHub connector latest-commit read-back
aligned at the material commit with ahead/behind zero/zero. Acceptance servers,
generated builds/dependencies, and task temporary directories were removed. The
feature branch remains local-only and absent remotely. This compact pushed-status
correction changes exactly `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively here. No remote
feature branch, pull request, tag, GitHub Release, or Release metadata was created
or changed.

### Tooling Governance — Codex Command-Runner Network Proxy and Native-Git Recovery Contract

This completed `governance-only / stable coding-agent contract maintenance /
command-runner Process-proxy diagnosis / non-persistent native-Git remote
recovery policy / no runtime or configuration change` slice started from exact
pushed `main` `147f0eac1ae116baaf7feb8987d0bfc8319ae2dd`, title
`docs: record Phase 6G-G7.1 push status`, tree
`aa1e526dde48046a6ea7c5428e3a076db4de3117`, and sole parent
`d8921831f646d1913b381ca3308f1cf744850bc6`. GitHub connector, native local
`main`, `origin/main`, fresh `FETCH_HEAD`, and direct remote `main` aligned at
that baseline with ahead/behind zero/zero; the primary and task worktrees were
clean, and the target local and remote feature branch refs were absent.

The new stable `AGENTS.md` section **Command-runner network proxy diagnosis and
native-Git recovery** distinguishes the interactive terminal from the actual
command-runner Process environment; requires Process/User/Machine/Git-origin,
remote-URL, exact-error-path, proxy-endpoint, and separate DNS diagnosis; and
forbids unsupported DNS attribution or connector-only substitution for native
Git authority. It prohibits persistent Windows, Git, repository, Clash/Mihomo,
TUN, PAC, DNS, `NO_PROXY`, Environment, package-script, and runtime mutations.
Recovery first uses a supported network-authorized path and otherwise permits an
exact-command proxy override only after explicit slice authorization, read-only
diagnosis, a currently available user-confirmed endpoint, platform-policy
compatibility, and non-propagation proof. Endpoints must never be guessed,
port-scanned, hardcoded, or made shell-wide. Failure requires a stop before merge
or push; success requires fresh native/direct/GitHub authority revalidation.
Reporting and security clauses keep Git transport recovery separate from
provider/live-source, credential, private-artifact, login/MFA, permission,
sandbox-policy, and network-denial authority.

Material commit `a706c16080997e7b908e9293da2549660c8a59fd` (`docs: add
command-runner proxy recovery contract`) has tree
`e9005a1acfbe7b2b4acabf94702b83833dc21bc1`, sole parent
`147f0eac1ae116baaf7feb8987d0bfc8319ae2dd`, and exact `AGENTS.md`-only /
96-insertion / 0-deletion scope. Its committed `AGENTS.md` blob
`026fc03dd4cdff3d8e8ae5f2f73989769935ba4b` matched the validated and staged
blob. Scope, heading hierarchy and placement, duplicate-heading risk, balanced
fences, table integrity, all relative links, required-clause coverage, forbidden
hardcoding, strict UTF-8 without BOM, LF/final-LF, trailing whitespace, mode
100644, secret/private-path patterns, existing-governance preservation, staged
parity, and `git diff --check` gates passed. Runtime, frontend, backend, browser,
provider, and WebExtension tests were omitted—not passed, because no executable
or runtime behavior changed.

The current task observed an unreachable process-scoped loopback proxy in the
command runner while Windows User/Machine and Git system/global/local persistent
proxy scopes remained unset. The user-confirmed local endpoint was available and
was used only through exact-command native-Git configuration for fetch, direct
remote read-back, and push. The failed unoverridden remote attempt was excluded
from authority evidence. Sandboxed attempts that could not update the worktree
`FETCH_HEAD` or invoke the configured credential helper were also excluded;
their approved exact-command counterparts completed successfully. No persistent
Windows, Git, repository, Clash, DNS, or Environment change occurred, and no
provider or live-source request or permission was implied.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `147f0ea..a706c16`. Post-push local `main`, fetched `origin/main`,
`FETCH_HEAD`, direct remote `main`, GitHub connector commit/comparison read-back,
and exact one-file statistics aligned at the material commit with ahead/behind
zero/zero. The feature branch remained local-only and absent remotely, and
connector search found no pull request. This compact correction changes exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own final pushed
SHA is intentionally resolved after the second push rather than recorded
recursively.

This slice changes no runtime, product behavior, API, schema, provider, source,
report, report history, persistence, dependency, lockfile, Environment, Windows/
Git/Clash/DNS persistent state, test contract, package script, CI, browser,
WebExtension, or network configuration. It creates no network-healing script or
helper, accesses no credential or private artifact, makes no live-provider
request, and persists no machine-specific endpoint. No remote feature branch,
PR, tag, GitHub Release, or Release metadata was created or changed.

### Maintenance — Worktree-Scoped Vitest Residual-Process Preflight and Rerun Hygiene

This completed `governance / docs-only / verification-contract maintenance`
slice closes the repository-external wait-interruption process-lifecycle gap.
Before every frontend or WebExtension focused, owning-file, or full-suite Vitest
invocation, the coding agent now positively inspects for a current-worktree
Vitest process tree and permits only one such invocation at a time. An interrupted
run that remains observable must finish naturally without a duplicate; an
orphaned or no-longer-observable run may be cleaned up only as its exact positively
attributed process tree. A follow-up inspection must prove zero matching
current-worktree Vitest processes before the exact canonical command may be rerun
with only a larger repository-external outer wait.

Ambiguous ownership is a verification blocker, not authority for broad process
termination. Vite development and browser-acceptance servers, unrelated
WebExtension tooling, other worktrees, user-owned Node processes, and all other
unrelated processes remain protected. An outer wait without a final result remains
neither a pass nor a Vitest failure; one complete successful default-parallel full
suite remains sufficient for ordinary frontend runtime/test slices. Assertion,
Vitest-timeout, Worker/RPC, unhandled-error, and completed non-zero-exit failures
remain stop conditions. Residual cleanup is environment/process hygiene, not a
test retry.

The change adds no Vitest or per-test timeout, retry, worker, `maxWorkers`, pool,
isolation, file-parallelism, reporter, assertion, package-script, Vite/Vitest
configuration, Node-version, dependency, runtime, test-semantics, or tooling-
helper change. Pre-delivery and merged-tree verification passed the exact two-
Markdown-file scope, 17 targeted Vitest semantic checks, heading hierarchy, 22
balanced `AGENTS.md` fences, all 11 relative links, strict UTF-8 without BOM,
LF/final-LF/trailing-whitespace, unchanged modes, secret/private-path and broad-
cleanup negative checks, and Git diff checks. The history ledger increased from
223 to 224 data rows with every existing row byte-identical and ordered; all 23
tables and 263 table rows retained consistent column counts with no duplicate
data row.

Material commit `547dcfd98fb79a56e75e481f05c63b6c26333e62` (`docs: require
Vitest residual process preflight`) has tree
`15288c8a1f8f4e4258456f2b2956e46c54a18694`, sole parent
`b2694f906c22daead61cfb70f6af9acd34d863f8`, and exact two-file /
69-insertion / 9-deletion scope. Its `AGENTS.md` blob is
`15b29198299c3de0374d4582979a243e5c4b8fec`; its milestone-history blob is
`93d51f5e1ab1b56296b1f6429f45f5d91a4172a2`. Clean primary `main`
fast-forwarded without a merge commit and first-pushed only `main`. Local `main`,
`origin/main`, `FETCH_HEAD`, direct remote `main`, and GitHub connector read-back
all aligned at the material commit. The feature branch remains local-only, its
remote ref and corresponding pull request are absent, and the remote tag snapshot
is unchanged.

Ruff, mypy, pytest, frontend typecheck, Vitest, build, WebExtension, browser,
real Chrome `200%`, and provider gates were omitted—not passed because this was
a governance-only Markdown slice. G10B runtime and exactly twenty API operations,
public schemas, frontend, WebExtension, provider, report-history, persistence,
privacy, retention, dependency, and configuration boundaries remain unchanged.
This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than recorded recursively. No pull request,
tag, or GitHub Release was created or changed.

### Phase 6G-G10A — Bounded Player-Feedback Evidence Dimension Source Method and Trust Contract Planning

This is the historical G10A delivery record. Its method authority and the later
G10A.1 language/sampling amendment remain the planning base implemented by G10B.

This completed `docs-only / planning-only / product-and-source decision / UGC
sampling-and-trust contract` slice selects the Valve-documented Steam User Reviews
[`appreviews` Get List method](docs/phase_6g_g10a_bounded_player_feedback_evidence_dimension_source_method_and_trust_contract_planning.md)
for a future bounded player-feedback evidence dimension. It is planning authority
only and does not authorize G10B or any runtime source implementation.

Material commit `7f08bd764aeb0fcf735053d2d0bc5a24ad1495d7`, title
`docs: select bounded Steam review source method`, has tree
`05bdfa3ca0e55d6c219bd554fc44421109e7f1a4`, sole parent
`f95b243c90dc2eb837c1b4144eab3520e7ec4e35`, and exact six-Markdown-file /
1,210-insertion / 1-deletion scope. Clean `main` first-pushed only `main` as
`f95b243..7f08bd7`; local `main`, fetched `origin/main`, direct remote, and
GitHub connector read-back aligned at the material commit. No G10A feature
branch exists locally or remotely; no PR, tag, or Release was created.

The selected future direction binds one exact AppID/research object and samples
exactly two no-pagination, recent-English, all-purchase strata of at most 20
positive and 20 negative reviews. It requires explicit non-representativeness
disclosure, bounded duplicate/spam/review-bomb treatment, aggregate paraphrase
rather than individual quotation, no author SteamID/profile/permalink publication,
and no raw response or raw review-text retention. At planning level, one player-
feedback Source Record may support `strength_signal`, `weakness_signal`,
`player_feedback_signal`, and limitation facts in their fixed report roles.

Docs/static verification passed exact scope, `git diff --check`, strict UTF-8
without BOM, LF/final-LF, unchanged modes, heading progression, balanced fences,
table structure, relative links, and secret/private-path checks. Runtime, browser,
and provider gates were omitted—not passed, with zero live provider request. The
At G10A delivery, the API remained exactly eighteen method/path operations;
public schemas, automatic-
report runtime/provider calls, WebExtension, report history/reopen/refinement,
persistence, and current-analysis boundaries remained unchanged. G10B was eligible
for separate approval but remained unapproved.

### Phase 6G-G10A.1 — Bounded English and Simplified-Chinese Steam Review Language, Sampling, and Trust Contract Amendment

This is the historical G10A.1 delivery record. G10B now implements the bounded
method under the separate current contract recorded above this historical pair;
the delivery-time statements below remain unchanged as historical authority.

This explicitly approved `docs-only / planning-only / multilingual UGC contract
amendment / language-aware sampling and fact-support alignment` slice selects one
outcome: amend the future G10A player-feedback contract from two recent-English
strata to four independently bounded English and Simplified-Chinese language/
polarity strata before G10B. G10A remains the historical method-selection and base
UGC/trust authority; the
[G10A.1 amendment](docs/phase_6g_g10a_1_bounded_english_and_simplified_chinese_steam_review_language_sampling_and_trust_contract_amendment.md)
was then-current future language/sampling authority read with it. G10A.1 shipped
no runtime capability, and G10B was then unapproved and unimplemented.

Official first-party review on 2026-08-09 reconfirmed Valve's User Reviews Get
List endpoint and single `language` string accepting one Steam API language code
or `all`; the language catalogue continues to list distinct `english`, `schinese`,
and `tchinese` codes. `recent` remains creation-time order, `cursor=*` remains the
first batch, the default remains up to 20, off-topic activity remains excluded
unless explicitly enabled, returned `language` remains reviewer-indicated, and
`voted_up=true` remains a positive recommendation. Valve still says individual-
review marketing use requires reviewer permission. Python's official
`unicodedata.name(..., default)` and `str.isalnum()` documentation supports the
dependency-free Chinese eligibility predicate. No `/appreviews` request, product-
page request, real AppID, provider checkpoint, credential, account, Cookie, or
provider dashboard was used.

The fixed future request order is English positive, English negative, Simplified-
Chinese positive, and Simplified-Chinese negative. Each stratum receives at most
20 items and projects the first four eligible unique items in provider order, for
80 received and 16 model-visible maxima. No stratum borrows capacity. Each
language's positive/negative pair is atomic; pair failure publishes neither record
from that language, while the other preplanned pair may still collect. The source
stage permits at most four requests, ten seconds each, under a forty-second hard
deadline. Full success yields four ordered review Source Records after the IGDB
and Steam Store records. They remain four strata of one Valve endpoint/source
family, not independent providers or market triangulation.

The English meaningful-text gate is byte-semantically unchanged. A `schinese`
item passes when it has at least six Han scalars under Python Unicode names
starting `CJK UNIFIED IDEOGRAPH-` or `CJK COMPATIBILITY IDEOGRAPH-` and at least
eight `str.isalnum()` scalars, or when it passes the unchanged English whitespace-
token predicate. Provider language must exactly match the owning request. The gate
is not language identification, Simplified/Traditional classification, nationality,
region, market, or quality inference. Exact dedupe remains stratum-local; cross-
language facts additionally require at least four distinct normalized-text hashes,
and limitations disclose that translated or semantically equivalent reviews are
not detected.

The future private review result has seven required language-owned arrays: two
English strengths, two `schinese` strengths, two English weaknesses, two
`schinese` weaknesses, one English feedback signal, one `schinese` feedback
signal, and two cross-language feedback signals. That is 12 model-owned
`quotation_summary` drafts plus at most two deterministic limitation observations,
or 14 review additions and a future 32-draft total beside unchanged G9B's 18.
Cross-language themes require at least two English and two `schinese` locators and
four distinct hashes. The review preset is separately multi-reference and does not
change G8A.2/G8A.3 exact-one selected-profile schemas. Owner maxima, support mode,
reference bounds, sample thresholds, language scope prefixes, and absent-language
empty slots must be model-visible and deterministically validated before trusted
IDs. One extraction plus one primary selector remains the two-call maximum with
`store=False`, no retry, repair, fallback, translation call, or third stage.

Public facts remain English aggregate paraphrases. English facts begin “Within the
recent English Steam review sample,” Simplified-Chinese facts begin “Within the
recent Simplified Chinese Steam review sample,” and bilingual facts begin
“Observed in both the recent English and Simplified Chinese Steam review samples,”.
Language is never nationality, residence, sales region, prevalence, or market
representation; absence in one bounded sample is not disagreement. English output
uses a 20-scalar exact-overlap rejection threshold and Simplified-Chinese output a
12-scalar threshold against every cited review. Identity-pattern rejection runs
over original output plus an NFKC detection-only shadow. Aggregate paraphrase-only,
no author/review identity, no raw text, request-scoped retention, and explicit
non-representativeness remain exact.

The six-game future checkpoint ceiling becomes 24 review requests and remains
separately approval-gated. Traditional Chinese, `language=all`, other languages,
translation preprocessing, Chinese UI/Markdown, React i18n, live requests, runtime
adapters, API/schema/prompt/model changes, history, persistence, refinement, and
human acceptance remain unimplemented and separately gated. The current FastAPI
inventory is still exactly eighteen operations; G4, direct G9B, G9B.2, the
WebExtension, public schemas, selected presets, React, and current-response-only
behavior remain unchanged.

The local-only feature branch is
`codex/phase-6g-g10a-1-bilingual-steam-review-contract`, created from resolved
pushed `main` `4efb9271ebaf862a9551ec4d57a73b64c1cd5b77`. GitHub connector, local
`main`, fetched `origin/main`, `FETCH_HEAD`, and direct remote reconciled at that
commit before repository content changed; its title is `docs: record Phase
6G-G8A.3 push status`, tree `09ea9b918cd1ee6f7ddff2256c212b348e69bfaf`,
and sole parent `93fd575b36022d5ff6634d09e13f4258b0d7247e`. Nine existing
on-disk worktrees were clean; 198 prunable records point to absent paths and were
not modified. The target feature branch was absent locally and remotely, and no PR
with that branch existed.

Pre-delivery documentation/static verification passed the exact ten-Markdown-file
scope, complete diff review, Markdown heading/fence/table/link checks, intended
first-party external-link checks, strict UTF-8 without BOM, LF-only/final-LF and
trailing-whitespace checks, unchanged existing file modes, private-path and
secret-like-pattern checks, exact arithmetic and terminology checks, the static
eighteen-route recount, staged-tree/working-tree parity, and `git diff --check`.
The G8A.3 planning document remains byte-identical. Python runtime, Ruff, mypy,
pytest, frontend typecheck/Vitest/build, WebExtension, real-browser, and live-
provider gates were omitted—not passed because this is a documentation-only
planning amendment.

Material commit `8cd403a1e562d5f538bf8127e5d324bc64b12c60` (`docs: amend
Steam review language contract`) has sole parent
`4efb9271ebaf862a9551ec4d57a73b64c1cd5b77`, exact tree
`7802851ee228a873e6b33988aa145c75cdb56df8`, and exact ten-Markdown-file /
1,246-insertion / 46-deletion scope. The new canonical amendment blob is
`ed37b7fd0c97dba653e3e8b12b9606c4ab0fb752`, with file SHA-256
`473f161d54d3952e0608d33711eb818ed01bf8dbda152b72799706028bc97755`.
The original G10A planning blob at the resolved baseline was
`9ce1f19bbb65ad8332c249570466421575bef53f`; its amended blob is
`29dfaa3643ea187ebb92e708345291a4dcedab78`, produced only by the conspicuous
twelve-line leading relationship note while the historical body remains intact.
G8A.3 remains byte-identical at blob
`ccce69f4ab9dc28305ee7a45b237b703f9fd82bd`.

Clean local `main` fast-forwarded without a merge commit and first-pushed only to
remote `main` as `4efb927..8cd403a`. Post-push local `main`, fetched
`origin/main`, `FETCH_HEAD`, direct remote `main`, and GitHub connector all read
back `8cd403a1e562d5f538bf8127e5d324bc64b12c60`. The feature branch stayed
local-only; no remote feature branch, PR, tag, or GitHub Release was created or
modified. This compact correction changes only this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally
resolved after the second push rather than self-recorded.

### Phase 6G-G8A.2 — Selected Profile-Report Single-Segment Fact Extraction Contract Alignment

This approved backend-only runtime correction aligns the configured OpenAI
extractor used by G4, direct G9B, and the G9B.2 browser-handoff continuation with
the already-shipped selected-profile owner/locator contract. A new provider-private
strict result model requires exactly one `SourceReference` on every model-produced
draft. The selected-profile prompt requires one declared segment per draft and
forbids merged segments, cross-source corroboration, comparison, consensus,
contradiction, or inference. Valid private drafts are explicitly converted to the
unchanged generic `FactDraft` before the existing owner/locator/budget validator.

The checked-in G1/G2 generic OpenAI extractor, `FactExtractionResult`, public
automatic-report schemas, preset IDs and budgets, deterministic projectors,
trusted-ID rules, selector, API request/response bodies, exactly eighteen
operations, React, WebExtension, persistence, privacy, and retention remain
unchanged. Both configured stages retain `responses.parse`, one call maximum,
`store=False`, zero retries, and no repair/fallback. Invalid selected extraction
output maps to one safe provider error after the sole extraction call; the selector
is not called and no trusted fact ID or partial report is published.

Verification is synthetic and offline only; no Twitch, IGDB, Steam, OpenAI, or
other live provider request is authorized or accepted by this slice. Real browser,
responsive, download, native Save As, and real Chrome `200%` gates are omitted—not
passed because the frontend and WebExtension are unchanged. The later G10A.1
multilingual planning amendment was then current and added no runtime; G10B was
then unapproved and unimplemented. The Vampire
Crawlers Steam About-heading parser compatibility issue was later isolated by the
conversation-only G9B.3 diagnostic and corrected by the separately approved
G9B.3.1 runtime slice below.

Material commit `3239251fc4e9cc585bda9442bd83cb28f646a2f4` (`fix: align
selected profile fact extraction`) has sole parent
`f03ca59a20533fb7e0f37e6418ff951ac304fb02`, tree
`f85c0e91dc8bf30a1785be97316c0b66362806d5`, and exact 20-file /
1,227-insertion / 26-deletion scope. The selected prompt blob is
`158256f67ff3e9a69fd57701dd6f7bf3b69cb19e`, with SHA-256
`4c5b0013e872956dddb5a01038ab918cc42d567d83c66a3f87421c9b63c37ffb`.
The private selected extraction schema SHA-256 is
`d7ad6b934d4f9f15ff1803e3fcb7bcb5fb60b04c16b23ffee45a484180978356`;
the generic `FactExtractionResult`, `FactDraft`, and
`AutomaticResearchReportExport` schema hashes remain exact.

Verification passed Ruff format over 233 files, Ruff lint, strict mypy over 150
sources, 234 focused current tests, clean and seven-variable-hostile full pytest at
1,331 passed each, fixture-default CLI list/run and exact
`automatic_research_report_v1` output, exact 18-operation/schema/prompt/static
checks, and an isolated wheel build that contains the new prompt. Unchanged
frontend gates passed typecheck, 42-file / 742-test Vitest, and a 607-module build;
unchanged WebExtension gates passed typecheck, 12-file / 60-test Vitest, and 13-
module production plus 15-module acceptance builds. The only warning was the
existing Starlette/httpx deprecation. One exploratory direct run of the historical
non-collected G8A projection module reached its intentionally replaced pre-G8A.1
assertion; the current collected wrapper and both full suites passed, and no
projector/legacy file changed. External wait interruptions produced no test-layer
failure; 16 exactly worktree-scoped residual Vitest/npm processes were stopped,
the canonical single clean rerun passed, and final scoped Vitest/temp-root counts
were zero.

Clean primary `main` fast-forwarded `f03ca59..3239251` without a merge commit and
first-pushed only `main`. Local `main`, fetched `origin/main`, direct remote, and
GitHub connector read-back aligned at the material commit; the feature branch
remained local-only and unpushed. Real browser, responsive, download, native Save
As, real Chrome `200%`, and live-provider gates were omitted—not passed. This
compact status correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded. No PR, tag, or GitHub Release was created.

### Phase 6G-G9B.3.1 — Steam Store About Structural-Marker and Content-Heading Parser Compatibility Correction

This approved backend-only bounded runtime correction closes the exact false
negative isolated by the conversation-only G9B.3 diagnostic. The sanitized defect
input had one exact structural marker, four non-marker headings, one empty non-
marker heading, and all preceding identity/language/title/short/About-container
stages passing before the production heading-only failure. G9B.3 created no
standalone repository artifact or milestone and retained no HTML, Store copy,
screenshot, body hash, DOM dump, provider log, or private path.

The shared `html.parser.HTMLParser` authority now assigns each descendant About
heading a private DOM ordinal. Exactly one normalized, case-sensitive `About This
Game` heading must be the first nonempty heading. That structural marker is omitted
by capture identity; every later nonempty non-marker heading is projected as an
independent About block line at its DOM position, preserving order and duplicates.
Empty headings before or after the marker are inert. Missing marker, duplicate
marker, pre-marker nonempty content, nested ambiguity, or capture/ordinal mismatch
continues to fail closed with the exact existing safe category and message.

The production behavior diff is confined to
`src/game_market_intel/sources/steam_store_html.py`. The WebExtension capture,
manifest, permissions, version, capsule protocol, capsule validator, transport,
redirect, services, API, React/frontend, public schemas, dependencies, call
budgets, persistence, history, and retention remain unchanged. One file-backed
synthetic parity success case and three synthetic rejection cases prove exact
production-capture and raw/capsule convergence; direct G9B and G9B.2 integration
prove ordered content-heading segments, exact two-call success, pre-model rejection,
pairing consumption/replay behavior, atomic publication, and no raw retention.

The canonical contract is [the G9B.3.1 About-heading correction](docs/phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md).
G8A.2 remains closed. The successful 007 manual smoke remains valid and separate.
No Vampire Crawlers rerun, live provider call, provider-wide acceptance, or Steam
reliability/permission conclusion is part of this slice. The later G10A.1
multilingual planning amendment was then current and added no runtime; G10B was
then unapproved and unimplemented. Real Chrome/Edge, responsive, download,
native Save As, and real Chrome `200%` gates are omitted—not passed because all
browser/frontend production surfaces are byte-identical.

Verification passed 328 focused Python tests, Ruff format over 234 files, Ruff
lint, strict mypy over 150 sources, and clean plus seven-variable-hostile full
pytest at 1,357 passed each. Fixture-default CLI list/run remained zero-call and
created no history/Project Record. WebExtension passed typecheck, 12-file / 64-
test Vitest, and 13-module production plus 15-module acceptance builds. Frontend
passed typecheck, 42-file / 742-test Vitest, and a 607-module build. Exact eighteen-
operation/public-schema hashes, 20-path scope, sole production-parser diff,
protected blobs/trees, migration manifest, dependency/permission, encoding/mode,
link/privacy, and `git diff --check` gates passed. The only Python warning was the
existing Starlette/httpx deprecation; the frontend retained its existing chunk-
size warning.

Material commit `24568d1961f250faacac3e7cd2bb3183b0cbd792` (`fix: accept
Steam About content headings`) has sole parent
`d0eaf273913147c44b48f2abe978e161e26e437f`, tree
`b26f3f51a167cc4c684ae737bd55e067e0736d89`, and exact 20-file / 834-
insertion / 31-deletion scope. The parser blob is
`13f018555c754414b42e08c54f0e7618c2f06ab9`; the parity-manifest blob /
SHA-256 is `10806bdfeedfce26eeb5ffe56eae0ab061793fb3` /
`757dee6c071cb6dbd20385e622e91b3ef679106d130b18a88dbbe0be1ac8d5bd`.
The new source-fixture blob / SHA-256 is
`623563978f4e1a7496888fd8b8e047974236cd92` /
`012d90117af85b16260f8979a07c28da781cd8241df191e9ff586507603e8be7`,
and the new capsule-fixture blob / SHA-256 is
`7c1f5ae87bd10acb0bc4cda8d6b6b234e3007a0c` /
`09c340bc35c80fd6186f462d96d635b26b8b0bbb1990534d90e21dc052e97f62`.

Clean primary `main` fast-forwarded without a merge commit and the first push
advanced only `main` as `d0eaf27..24568d1`. Native local `main`, fetched
`origin/main`, direct remote `main`, and GitHub connector commit read-back aligned
at the material commit; connector comparison reported ahead one, behind zero, one
commit, and the exact 20-file scope. The feature branch remains local-only and
absent remotely. No PR, tag, or GitHub Release was created. This compact pushed-
status correction changes exactly this file and
`docs/history/milestone_history.md`; its own final pushed SHA is intentionally not
self-recorded.

### Phase 6G-G8A.3 — Selected-Profile Fact-Type Owner-Slot Extraction Contract Alignment

This approved backend runtime correction closes the selected-profile model-visible
owner-quota gap left after G8A.2. G4 and G9B/G9B.2 now bind distinct strict private
slot-object schemas. Every slot array is required; exact fact type,
`quotation_summary` classification, exact-one reference, source family/type,
source ID, registered locator, supplied segment, and current owner maximum are
validated before deterministic conversion to the unchanged generic `FactDraft`.
G4 summary is limited to `1 product_positioning + 1 core_experience`; Steam About
is limited to `2 product_positioning + 1 core_experience`. Same-type overflow,
wrong binding, a nonempty absent-segment slot, or schema/budget drift fails after
the sole extraction call with no repair, selector, truncation, trusted fact, or
partial report. The selected prompt advances to v2; the generic G1/G2 serializer
and v1 selected prompt bytes remain unchanged.

The later explicitly approved verification-harness stabilization changes only
`frontend/src/SteamBrowserHandoffWorkspace.test.tsx`. It replaces immediate focus
and pairing-readiness assumptions with deterministic waits and gives only the
two-full-run integration case a local ten-second budget. All assertions, the
global Vitest configuration, default parallelism, workers, retry count, and
production React remain unchanged. Two pre-fix canonical full runs failed only in
that unchanged file at 741/742 and 740/742; after authorization, the focused file
passed 3/3 and the exact canonical command passed 42 files / 742 tests. Final
worktree-scoped Vitest/npm/esbuild residue is zero.

Offline gates pass 147 owning Python tests, Ruff format/lint, strict mypy over 150
sources, and clean plus seven-variable-hostile full pytest at 1,377 tests each.
Fixture-default CLI output remains `automatic_research_report_v1`, LF-terminated,
and free of private-slot leakage. The isolated deterministic wheel contains the
exact 11-file prompt set. Frontend passes typecheck and a 607-module build;
WebExtension passes typecheck, 12-file / 64-test Vitest, and 13-module production
plus 15-module acceptance builds. The only Python warning is the existing
Starlette/httpx deprecation; the frontend retains its existing chunk-size warning.

The API remains exactly eighteen method/path operations. Generic
`FactExtractionResult`, `AutomaticResearchReportExport`, and public
`ReportSynthesisContent` schema SHA-256 values remain respectively
`1b13d73ab352b776e57b88624fec364b9464eedcf752b982b42f504253ac60ee`,
`15f673370e29f7248dc5ed8a393ccd7037129b0e9fe791b6aeb4da5055f28671`,
and `664221bd13a4d54ea8d89aa5c2dce9a07a08b58c097afb8017e90e59b24f3ecc`.
The private G4 and G9B/G9B.2 schemas are independently frozen at
`e92986688a6c22f679dcb1c9dc2d0f1d6642d6a25861abe2b57a26631a9f9e29`
and `5411e4cce291ddf4984c2d19c85547a3bad8a236b574e70b1727a1080367aa64`.
Both production OpenAI adapters retain `store=False`; fact budgets, public models,
projection, report/export, parser, transport, capsule, API, production frontend,
WebExtension, dependencies, locks, Environment, persistence, history, privacy, and
retention protected paths remain unchanged.

All verification is synthetic and offline. No credential or `.env` value was
read, and no Twitch, IGDB, Steam, OpenAI, Wikidata, browser-acceptance, or other
live-provider request occurred. The successful 007 and Vampire Crawlers manual
smokes remain bounded prior observations, not provider-wide acceptance. Real
browser, responsive, download, native Save As, and Chrome `200%` gates are
omitted—not passed. G8A.2 and G9B.3.1 remain closed; the later G10A.1 multilingual
planning amendment was then current and added no runtime; G10B was then unapproved
and unimplemented.

Material commit `93fd575b36022d5ff6634d09e13f4258b0d7247e` (`fix: align
selected fact owner slots`) has sole parent
`f9a4248b223fda8ec97c6e28c2b47a583cffe437`, tree
`09be9629ca4940336f6ba8c57c46e304edc2149c`, and exact 23-file / 1,725-
insertion / 149-deletion scope. Provider/factory blobs are
`d9885ffc7b5e35b78948abf92e5bbbb0daa8c54a` /
`71927c341cb06892aee38ce89d9a8851067aaa68`; unchanged selected prompt v1
and new v2 blobs are `158256f67ff3e9a69fd57701dd6f7bf3b69cb19e` /
`9f03f2aebc168ddd8f8c812f591211d58efbaf7d`, with v1/v2 SHA-256
`4c5b0013e872956dddb5a01038ab918cc42d567d83c66a3f87421c9b63c37ffb` /
`93685c61b5f401eab6333e4ff6ccbfac1c2755378bd30c0d2ae6679a39d13bf0`.
The stabilized frontend test blob is
`5ef169bd0e76e10686f2d2dfba97234088c17c67`.

Clean primary `main` fast-forwarded `f9a4248..93fd575` without a merge commit
and first-pushed only `main`. Local primary `main`, fetched `origin/main`,
`FETCH_HEAD`, direct remote `main`, and GitHub connector latest-commit read-back
aligned at the material commit. Connector comparison reported ahead one, behind
zero, one commit, and the exact 23-file / 1,725-insertion / 149-deletion scope.
The feature branch remains local-only and absent remotely. No PR, tag, or GitHub
Release was created. This compact pushed-status correction changes exactly this
file and `docs/history/milestone_history.md`; its own final pushed SHA is
intentionally not self-recorded.

### Maintenance — Canonical Single-Pass Default-Parallel Vitest Gate and Milestone Ledger Structure Repair

This completed `governance / docs-only / historical-ledger structure repair`
slice establishes one complete successful default-parallel Vitest full-suite run
with exit code 0 as sufficient for ordinary frontend runtime and test slices.
Repetition is required only for an explicitly approved infrastructure/timing
evaluation, diagnosis of a reproducible flaky, Worker/RPC, timeout, lifecycle, or
scheduling defect, or an explicit user/prompt requirement. Historical repeated-
run evidence remains unchanged and creates no standing future repetition rule.

A real Vitest assertion, Vitest-reported timeout, Worker/RPC, unhandled-error, or
completed non-zero-exit failure remains a stop condition and is not erased by an
incidental later pass. A repository-external Codex/shell/tool wait interruption
with no Vitest failure and no final exit result is instead an incomplete
environment execution: neither pass nor test failure. Recovery may clean up the
interrupted process, enlarge only the external wait allowance, and rerun the exact
canonical command without changing repository timeout, retry, worker, pool,
isolation, file-parallelism, or reporter settings. All other applicable quality
and browser gates remain independently required.

The milestone ledger now separates Phase 5A primary and prerequisite/test-
infrastructure rows, gives Phase 5B through Phase 6G independent ten-column
tables, and places generic maintenance rows in one cross-phase governance table.
All 177 pre-existing full rows remain byte-identical as a multiset, with zero
loss, duplication, or historical-cell change.

Material commit `578d3c4fd9c806853789470a20a05e51117917eb`
(`docs: clarify Vitest gate and repair milestone ledger`) has sole parent
`94d4f613f6d41ffc72877082700ce84c8079c450`, tree
`40a1fccbd0f3fb890e97563bdae262c253bfa2ad`, and exact two-file / 127-insertion /
11-deletion scope. Heading/table integrity, historical row and metadata
preservation, relative links, balanced fences, strict UTF-8 without BOM,
LF/final-LF/trailing-whitespace, unchanged modes, complete diff, staged-tree,
cached-diff, and `git diff --check` gates passed. Ruff, mypy, pytest, frontend
typecheck, Vitest, build, FastAPI, Streamlit, React, browser, real Chrome `200%`,
and provider gates were omitted—not passed because this was a pure Markdown
governance slice.

Clean primary `main` fast-forwarded `94d4f61..578d3c4` without a merge commit and
first-pushed only `main`. Native Git, direct remote, GitHub commit/file read-back,
and the connector's exact one-commit two-file comparison aligned. The feature
branch remains local-only and unpushed. This compact correction changes exactly
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own pushed SHA
is intentionally resolved after the second push rather than self-recorded. No
runtime, test, Environment, package, Vite/Vitest configuration, API, schema,
provider, analyzer, evidence, storage, privacy, retention, PR, tag, or GitHub
Release change occurred.

### Maintenance — Automatic Delivery Authorization for Approved Non-Runtime Slices

This completed governance-only, docs-only maintenance slice extends the stable
`AGENTS.md` automatic delivery model to explicitly approved bounded non-runtime
slices that permit repository changes. Qualifying docs-only, planning-only,
governance, test-only, diagnostic-only, checkpoint closure/reconciliation,
verification-contract maintenance, documentation alignment, and repository-
artifact review work now carry the complete selected Git delivery envelope
unless the user or prompt narrows it. Ordinary discussion, inspection, product
advice, and requests for next-step suggestions still authorize no repository
change.

Read-only and zero-repository-write instructions override the envelope. This
includes `read-only`, `no repository writes`, `no branch`, `no commit`,
`no merge`, `no push`, review-only work without an approved repository artifact,
conversation-only product-direction review, decision/recommendation-only
checkpoints, and discuss-first tasks awaiting later implementation approval.
Direct fast-forward and pull-request delivery remain mutually exclusive; direct
fast-forward is the default when no pull-request path is selected. Tag and
GitHub Release work remains Release-qualified and executable-specification-
gated for both runtime and non-runtime slices.

Docs/planning/governance work uses proportional Markdown/static gates and never
presents planning as shipped runtime. Test-only delivery cannot change production
behavior, weaken assertions, skip/retry tests, or relax worker/timeout/config
contracts. Diagnostic-only Git authority grants no credential, `.env`, provider-
console, live-request, external-upload, private-artifact, call-budget, or
retention authority, and its observations do not become accepted evidence.
Review-only remains read-only by default unless a repository review record,
decision formalization, or authority alignment is explicitly approved. The
separate Environment config-only validation-commit exception and all existing
stop conditions and tool boundaries remain intact.

Material commit `1e25c065207ebb3eea65ffe2b9a1556ce9a75d69` (`docs: authorize
automatic non-runtime delivery`) has sole parent
`1d29a789640f53cd30c8c12bc52da355ec153084`, exact tree
`da5369b4b26d53bc80b1c1953ca54923c0f225bb`, and exact `AGENTS.md`-only
173-insertion / 109-deletion scope. Heading hierarchy, 26 balanced code-fence
markers, four resolved relative links, strict UTF-8 without BOM, LF/final-LF,
trailing whitespace, file mode, secret/private-path scan, contradictory-
authorization search, targeted semantic assertions, complete diff review, and
`git diff --check` passed in the feature worktree and again on primary `main`
after a fast-forward merge.

Clean primary `main` first-pushed only `main` as `1d29a78..1e25c06`. Native Git,
direct remote, GitHub connector commit read-back, and default-branch `AGENTS.md`
blob `bf99fef6c73413b8d1cab696467c7b42d678e443` aligned. No runtime, test,
dependency, configuration, data, asset, API, schema, provider, analyzer, evidence,
storage, privacy, retention, or product behavior changed. Ruff, mypy, pytest,
frontend typecheck, Vitest, build, FastAPI, React browser and provider gates were
omitted—not passed because this was a pure Markdown governance slice.

The governance feature branch remains local-only and unpushed. No remote feature
branch, pull request, tag, or GitHub Release was created or changed. Fixed
`v0.8-evidence-to-decision` tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes only
this file and milestone history; its own pushed SHA is intentionally not self-
recorded.

### Maintenance — Runtime Slice Automatic Delivery Authorization Governance

This completed governance-only, docs-only maintenance slice makes
`AGENTS.md` the stable authority for automatic delivery authorization after a
user explicitly approves a runtime implementation slice. Unless the prompt
narrows authority, that runtime approval now includes the selected local branch,
scoped implementation commits, exactly one direct-fast-forward or pull-request
delivery path, normal compact status correction, applicable second push, and
connector/native-Git read-back. Granting the envelope does not require every
action and never removes verification, authority, scope, security, or browser
stop conditions.

Direct fast-forward and pull-request delivery are mutually exclusive for the
same material change. Tag and GitHub Release actions remain non-executable unless
the approved runtime slice is explicitly Release-qualified and supplies exact
tag, target, message/body-source, Release metadata/state, and read-back/authority-
sync instructions. Missing those details is an absent executable Release
contract, not absent user authorization. Non-runtime task classes remain limited
to their explicit prompt scope, and the separate Environment config-only
validation-commit rule remains intact.

Material commit `fe844d51d4036fdf8d7e2fd4b74ddb485331fe55` (`docs: authorize
automatic runtime delivery`) has sole parent
`2356ce021f5b5d9eda71f090b0614e8ce772e1a4`, exact tree
`63524f410c2bf32e047272193841d96281e7be20`, and exact `AGENTS.md`-only
206-insertion / 65-deletion scope. Heading hierarchy, 24 balanced code fences,
four resolved relative links, UTF-8 without BOM, LF/final-LF, trailing whitespace,
file mode, secret/private-path scan, contradictory-authorization search, targeted
semantic assertions, complete diff review, and `git diff --check` passed in the
feature worktree and again on primary `main` after a fast-forward merge.

Clean primary `main` first-pushed only `main` as `2356ce0..fe844d5`. Native Git,
direct remote, GitHub connector commit read-back, and the default-branch
`AGENTS.md` blob `e429e1b6c633f011e71d012a53fadbba04985562` aligned. No runtime,
test, dependency, configuration, data, asset, schema, provider, analyzer,
evidence, API, or product behavior changed. Ruff, mypy, pytest, frontend
typecheck, Vitest, build, FastAPI, React, browser, and provider gates were
omitted—not passed because this was pure Markdown governance.

The governance feature branch remains local-only and unpushed. No pull request,
tag, or GitHub Release was created or changed. Fixed
`v0.8-evidence-to-decision` tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes only
this file and milestone history; its own pushed SHA is intentionally not self-
recorded.

### Phase 6F-F3 — Identity-Scoped Manual Intake Workspace Guard and Explicit Rebind/Reset Checkpoint MVP

Phase 6F-F3 adds a frontend-only workspace-scope guard to the retained Manual
Intake candidate workflow. `ManualIntakeWorkspace` remains the sole owner of
competitor/feedback candidates, confirmed identity parent state, research
objective, and the new volatile workspace association. A workspace-local
monotonic confirmation epoch identifies each explicit non-null confirmation;
title equality and the identity panel revision cannot restore an association.

The first candidate commit into an empty workspace associates with the exact
identity current at commit time. A first commit without identity is Unbound, and
adding to any nonempty Unbound or stale workspace preserves that state. Removing
only some candidates preserves association; removing the final candidate clears
it. Identity invalidation, Change game, and applied handoff preserve candidate
work and prior association context. A later confirmation—including the same
title—therefore requires an explicit analyst association. Successful draft
Restore replaces candidates as Unbound; Save, Replace, Clear, objective edits,
and association actions do not mutate the association unexpectedly or add it to
draft dirty calculation.

The always-visible Send to analysis area now states Empty, Unbound, Current,
previous, or association-review-required scope and explains that association is
an analyst-controlled page-session decision, not game/source/mapping verification
or evidence. The explicit alertdialog revalidates candidate existence and the
exact current confirmation before changing only the volatile association; Cancel
returns focus without change and Confirm focuses the scope summary. Ordinary
title/objective-bearing handoff is blocked unless the association is Current.
`Continue file-only` remains explicit, builds the same approved-only Files, sends
empty title and business question through the unchanged App overwrite path, and
preserves current identity and association. Reset still clears all current Manual
Intake memory but does not change a saved browser draft.

F3 changes no FastAPI route, API model, handoff payload key, draft key/version/
schema, candidate persisted model, provider, analyzer, accepted-evidence path,
report/export, dependency, Streamlit, or CLI contract. Exactly thirteen backend
operations, public schema `3c.3`, normalized current-run `cmp-*` / `fb-*`
evidence, draft-v1 association exclusion, deterministic mock default, and fixed
v0.8 authority remain unchanged.

Feature-tree verification passed the current-worktree interpreter/editable-
install preflight, Ruff format over 141 files, Ruff lint, mypy over 49 source
files, the 3-test exact-route check, 736/736 offline pytest, frontend typecheck,
the focused 3-file / 103-test and canonical default-parallel 34-file / 646-test
Vitest suites, the 606-module production build, exact thirteen-operation recount,
and Git/static checks. Pytest emitted only the existing Starlette/httpx
deprecation warning; the build retained the existing greater-than-500-kB chunk
advisory. Test counts, default workers, timeouts, retries, assertions, and
configuration were not weakened.

Fake-backed local browser acceptance covered manual and provider confirmation,
same-title and changed-title reassociation, Cancel/Escape/Confirm focus behavior,
unbound and stale file-only handoff through overwrite confirmation, draft Save/
Restore isolation, Reset, batch entry, local file import, Steam News-derived
candidate creation, async import commit-time identity, Preview, deterministic mock
Run, and only `cmp-*` / `fb-*` accepted evidence. It also proved association
changes preserve candidate and presentation state, make zero network/storage
writes, and remain outside draft bytes. The console was clean, requests were
local-only, sessionStorage and IndexedDB remained empty, URL/history were stable,
and 320/390/640 CSS-pixel layouts had no page-level horizontal overflow. The user
set and confirmed real Chrome `200%`; the agent-observed association, handoff,
Preview/Run, Reset, keyboard/focus, containment, console, local-network, and
storage checks also passed at that exact zoom. No live provider or credential
action occurred.

Material commit `722ac6a6f8cb7dddc54240be36792af852fd0be1` (`feat: add
Manual Intake identity scope guard`) has sole parent
`80844369c473f89452b608b261bcf4d079bcb56e`, tree
`1f8aa8f26b4d2b2f8fc1bca849b0b9a8fa37d9bf`, and exact 15-file / 1,069-
insertion / 120-deletion scope. The exact changed paths are `AGENTS.md`,
`PROJECT_HANDOFF.md`, `README.md`, `docs/architecture.md`,
`docs/demo_walkthrough.md`,
`docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md`,
`docs/project-positioning.md`,
`docs/provider_neutral_progressive_identity_search_contract.md`,
`docs/source_intake_planning_index.md`,
`frontend/src/ManualIntakeSteamNewsLifecycle.test.tsx`,
`frontend/src/ManualIntakeWorkspace.test.tsx`,
`frontend/src/ManualIntakeWorkspace.tsx`,
`frontend/src/manualIntakeWorkspaceScope.test.ts`,
`frontend/src/manualIntakeWorkspaceScope.ts`, and
`frontend/src/styles/manual-intake-workspace.module.css`.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `8084436..722ac6a`. Native Git and GitHub connector read-back aligned
the material commit and relevant default-branch blobs. Independent post-merge
main-tree verification passed the primary-worktree interpreter/editable-install
preflight, the 3-test exact-thirteen-route gate, frontend typecheck, the focused
3-file / 103-test default-parallel Vitest suite, the 606-module production build,
and Git/static checks. The post-merge pytest warning and build advisory were the
same existing Starlette/httpx deprecation and greater-than-500-kB chunk advisory.

The feature branch remains local-only and unpushed. No pull request, tag, or
GitHub Release was created or changed. Fixed `v0.8-evidence-to-decision` tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes only
this file and milestone history; its own pushed SHA is intentionally not self-
recorded.

### Phase 6F-F1 — Search-First React Shell and Progressive Manual Intake Entry MVP

Phase 6F-F1 is the completed frontend-only presentation slice that, at its
delivery, made the search-first `Research Workspace` the default React
destination. That then-current shell presented `Game Market Intelligence`, the
bounded evidence-first slogan and trust line, compact independent backend health,
and the destination order Research Workspace, Custom Analysis, Project Records,
and Examples. G7 later supersedes only that shell information architecture.
Initial mount
requests only backend health. The Examples catalogue loads once on first explicit
entry—including `Explore example analyses`—and ordinary mode round trips preserve
the existing catalogue, result, result tabs, and current-response triage without
refetching or publishing Example run status as global product state.

`Find and confirm game` remains the sole E5 identity workflow and the first,
always-visible Manual Intake layer. Search-before-result presentation is compact;
one explicit `Search games` action retains independent Wikidata/configured-IGDB
requests, separate statuses, completion-ordered nonempty groups, provider-local
ordering, duplicate separation, explicit confirmation, manual-title fallback,
exact-ID-only IGDB lookup, and objective-only zero-request editing. Search does
not claim acquisition, evidence creation, analysis, or report generation.

The retained research workbench is progressively disclosed without moving its
authoritative candidate or mutation state. `Open manual research tools` reveals
Steam News, bounded imports, batch entry, and single-candidate entry. `Review
mappings` stays concise at zero candidates and reveals the existing find, filters,
sorts, density, selection, actions, and cards when work exists. `Save or recover
workspace` contains the unchanged explicit browser-draft lifecycle; a valid saved
draft may surface only the compact `Saved draft available — not restored` notice.
`Send to analysis` remains visible with exact readiness, blockers, blocker focus,
approved-only or file-only handoff, overwrite confirmation, Reset, and the fresh
Preview-before-Run boundary.

F1 changes no FastAPI route, API model, schema, provider, analyzer, accepted-
evidence, source acquisition, report/export, persistence, retention, dependency,
environment, Streamlit, or CLI contract. Exactly thirteen backend operations,
public schema `3c.3`, normalized current-run `cmp-*` / `fb-*` evidence, A1 as the
sole source-acquisition operation, identity-only IGDB/Wikidata, deterministic mock
default, and optional OpenAI competitor-summary-only scope remain unchanged.

Material commit `cff4dfd12e75146b35590d692f735d62290513b7` (`feat: add
search-first React workspace`) has sole parent
`ec458ab1c9c0c3c49275d9ba260ec415814c150a`, tree
`dd4dcedeae280ad93aa07f23ae7f94b3daa4e5a9`, and exact 23-file / 1,012-
insertion / 419-deletion scope. Feature-worktree verification passed the current-
worktree interpreter/editable-install preflight, Ruff format over 141 files, Ruff
lint, mypy over 49 source files, 8 focused and 736 full offline pytest tests,
frontend typecheck, default-parallel 33-file / 627-test Vitest, the 605-module
production build, the exact thirteen-operation recount, and Git/static checks.
The sole pytest warning was the existing Starlette `httpx` deprecation warning;
the build retained the existing greater-than-500-kB chunk advisory.

Fake-backed browser acceptance used only local FastAPI `8011` and Vite `5173`.
It covered default/lazy shell loading, both provider completion orders, isolated
failure/empty/cancel/stale paths, duplicate separation, manual and exact-ID paths,
objective independence, confirmation/focus, bounded file import, mapping review
controls, draft Save/Restore/Clear disclosure, approved and file-only handoff,
overwrite confirmation, Preview, deterministic mock Run, result/triage continuity,
clean console and local-only network, and 320/390/640 reflow without page overflow.
The user set and confirmed real Chrome `200%`; the same search, confirm, objective,
import, review, disclosure, privacy-dialog, handoff, Preview/Run, keyboard-navigation,
state-retention, focus, containment, console, and local-network checks passed at
that exact zoom. No live provider or credential action occurred.

Clean primary `main` fast-forwarded without a merge commit and first-pushed only
`main` as `ec458ab..cff4dfd`; local `main`, `origin/main`, and GitHub connector
read-back aligned. Independent post-merge main-tree typecheck, 605-module build,
3-file / 105-test focused Vitest, exact thirteen-operation recount, and Git/static
checks passed. The feature branch remains local-only and unpushed. No pull request,
tag, or GitHub Release was created or changed. Fixed `v0.8-evidence-to-decision`
tag object `a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes only
this file and milestone history; its own pushed SHA is intentionally not self-
recorded.

### Phase 6E-E5 — Provider-Neutral Progressive Multi-Source Identity Search MVP

Phase 6E-E5 remains the completed bounded runtime slice selected after two external
read-only inputs. Phase 6E-E3.1's real-response diagnostic selected **Result C —
No minimal hardening eligible**. Phase 6E-E4 was a web-only, read-only product
decision input and did not create a repository milestone, commit, or runtime
capability.

E5 keeps exactly thirteen FastAPI method/path operations. The existing
`POST /api/game-identities/wikidata/resolve` route now makes exactly one fixed
`wbsearchentities` request per explicit resolve, with `limit=5`, a 131,072-byte
decompressed response cap, stable first-QID deduplication, direct plain-text
label plus optional description projection, and at most five volatile
lightweight candidates. It makes no `wbgetentities` or related-label request,
retry, redirect, pagination, claims inference, official-site validation, or
Steam AppID validation. The independent guard, deadline, no-store response,
CC0 attribution, explicit confirmation, and safe error/warning boundaries remain.

React now presents one provider-neutral game-name Search that starts Wikidata
and configured IGDB independently. Nonempty provider groups append in completion
order, which is explicitly timing rather than quality; provider failures are
isolated, duplicates remain separate, and there is no merge, cross-provider
ranking, fallback, or automatic confirmation. The zero-request manual-title
fallback remains available, while preferred language, IGDB hints, and exact IGDB
ID remain inside Advanced options. Confirmed identity and research objective are
separate volatile Manual Intake values: objective edits never invalidate identity
or issue provider requests. Approved handoff combines only the confirmed title
and current trimmed objective with fresh approved Files; provider identity and
confirmation metadata remain excluded from Custom, Project Records, D1, evidence,
analysis, reports, exports, persistence, and the decision brief.

Material commit `9b58b00d3660e19b2d864d56c626a070a6482213` (`feat: add
progressive multi-source identity search`) has sole parent
`dd35e6520d8f3498f65a6e8a43037640bf3fba5a`, exact tree
`7085b5e08f8700cf285a21e2d3bb975129f28922`, and exact 36-file /
2,824-insertion / 1,643-deletion scope. Clean primary `main` fast-forwarded
without a merge commit and first-pushed only `main` as `dd35e65..9b58b00`.
Fetched `origin/main`, direct remote, and GitHub connector commit read-back all
aligned at the material SHA and tree.

Feature-tree and independent post-merge primary-tree verification passed their
worktree-local interpreter/editable-install preflights, Ruff format/lint, mypy
over 49 source files, 736/736 offline pytest, frontend typecheck, canonical
33-file / 626-test default-parallel Vitest suites, 605-module builds, exact
thirteen-operation recounts, and Git/static checks. Focused verification also
passed 32 backend tests, the 3-file / 32-test E5 frontend set, the retained
38-test historical identity panel set, and three independent exact-route tests.
Pytest emitted only the existing Starlette/httpx deprecation warning; builds
emitted only the existing chunk-size advisory. Test counts, default workers,
timeouts, retries, assertions, and governance were not weakened.

Repository-external fake-backend browser acceptance covered both provider
completion orders; isolated provider failure, unavailable, empty, partial, and
both-empty/fail states; duplicate Hades candidates in separate groups;
confirmation while the other provider was pending; manual-title and objective
zero-request behavior; exact-ID-only IGDB behavior; cancel, query/hint edits,
Clear, Reset, Restore, navigation/deactivation, and stale-response protection;
and approved-files handoff through Review Inputs and deterministic mock Run. The
result remained schema `3c.3` with only normalized `cmp-*` / `fb-*` accepted
evidence. Network, storage, IndexedDB, URL/history, and console inspections were
clean apart from the expected local requests and development information.
Responsive 320/390/640 CSS-pixel acceptance had no page-level overflow and kept
all controls, wrapped descriptions, and provider-group order intact.

The user set and confirmed exact Chrome 200% zoom. At that zoom the connected
Chrome acceptance verified responsive reflow, keyboard Enter/Tab behavior,
confirmation, repeated objective edits with zero provider calls, contained
controls, wrapped descriptions, stable provider-group order, unchanged browser
state, and no console warning/error. This is recorded as user-established exact
zoom plus agent-observed page behavior, not as a browser-automation zoom API
measurement.

The bounded real Hades compatibility acceptance consumed exactly two live
Wikidata requests: one direct local-route check and one connected-Chrome check.
Both were successful single `wbsearchentities` calls with 2,220 decompressed
bytes; upstream durations were 1,606 ms and 1,284 ms, and the direct route
returned HTTP 200 in 1,723 ms. Each projected five lightweight candidates;
`Q59756366` appeared and was explicitly confirmed in Chrome while an injected
local IGDB 503 remained isolated. The final live ledger is 2 started / 2
completed, exactly 2 `wbsearchentities`, and zero `wbgetentities`, related-label,
retry, pagination, credential read, or live IGDB/Twitch/Steam call. The temporary
harnesses, logs, and servers were removed or stopped. This narrow Hades
compatibility result does not establish broad provider, identity-search, or
ranking quality; any broader quality checkpoint remains separately gated.

The feature branch remains local-only and unpushed. No PR, tag, or GitHub Release
was created or changed. Public schema `3c.3`, accepted evidence, analyzers,
reports/exports, persistence, privacy/retention, D1/D1.9 closures, and C1's
experimental/optional status remain unchanged. Fixed
`v0.8-evidence-to-decision` tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes only
this file and milestone history; its own pushed SHA is intentionally not
self-recorded.

### Phase 6E-E3 — Bounded Wikidata Identity Fallback MVP

Phase 6E-E3 adds the separately explicit, credential-free
`POST /api/game-identities/wikidata/resolve` as the sole thirteenth FastAPI
method/path operation. IGDB name mode remains the default; Wikidata never runs as
an automatic fallback. One explicit action may make at most three serial fixed
Action API requests under one 16-second deadline and an independent process
guard, then publish at most five volatile CC0-attributed non-evidence candidates.
Every candidate requires local confirmation. Only confirmed title and research
objective may reuse the E1 handoff; QID and all provider fields remain outside
Custom, Project Records, D1, evidence, analysis, reports, exports, and persistence.

Material commit `8d6865e97c34dcf497fd9314af748d26a3fba5b0` (`feat: add
bounded Wikidata identity fallback`) has sole parent
`0046100c6c808dbf24bc79b272f156156c85c9ee`, exact tree
`425c4d0486cb0ab2ee5496cbb977a8e6c55728c4`, and exact 28-file /
3,631-insertion / 104-deletion scope. Clean primary `main` fast-forwarded
without a merge commit and first-pushed only `main` as
`0046100c6c808dbf24bc79b272f156156c85c9ee..8d6865e97c34dcf497fd9314af748d26a3fba5b0`.

Feature-tree and independent post-merge primary-tree verification passed their
worktree-local interpreter/editable-install preflights, Ruff format/lint, mypy
over 49 source files, 722/722 offline pytest, frontend typecheck, canonical
31-file / 605-test default-parallel Vitest suites, 604-module builds, exact
thirteen-operation recounts, and Git/static checks. Pytest emitted only the
existing Starlette/httpx deprecation warning; builds emitted only the existing
chunk-size advisory.

In-app browser acceptance used an injected fake backend on
`127.0.0.1:8011` and Vite on `127.0.0.1:5173`. It covered the explicit happy
path through confirmation, E1 handoff, Review, and deterministic mock Run;
empty/unsupported/partial projections; safe rate, maxlag, timeout, MIME, JSON,
body-cap, and unavailable-backend failures; cancellation and stale-response
protection across cancel, mode/query edits, navigation, reset, and unmount; zero
automatic fallback after IGDB failure; unchanged local/session storage and
IndexedDB; a clean console; and 320/390/640 CSS-pixel reflow without page-level
overflow. The browser review directly caused two fixes: explicit next-step
guidance after IGDB failure and cancellation when Manual Intake becomes inactive.
Real Chrome 200% zoom was not independently verified.

No live Wikidata entity request, live IGDB/Twitch/Steam call, credential read,
PR, remote feature-branch push, tag, or Release action occurred. No real-provider
Wikidata identity-quality conclusion was accepted. Public schema `3c.3`, accepted
evidence, analyzers, reports/exports, persistence, D1/D1.9 closures, C1
experimental/optional status, and the fixed v0.8 tag remain unchanged. This
compact correction changes only this file and milestone history; its own pushed
SHA is intentionally not self-recorded.

### Phase 6E-E1 — Provider-Independent Analyst-Confirmed Game Setup and Manual Intake Handoff MVP

At E1 delivery, Manual Intake gained a provider-independent credential-free setup
path inside `Game identity and research setup`. The analyst-confirmed mode
validates the existing bounded safe game-title contract plus an optional
500-JavaScript-code-unit research objective, requires an explicit confirmation,
and visibly states `Analyst-confirmed — not externally verified`. Name and
exact-ID modes remained the optional C1 IGDB helper. Confirming an IGDB candidate
freezes only its canonical title and current objective; objective edits issue no
request and require explicit reconfirmation.

Confirmed setup is volatile React state. Relevant edits, mode changes, successful
Restore, Reset, confirmed handoff, reset revision, and unmount clear or invalidate
it. Save, Replace, and Clear retain their existing browser-draft behavior and do
not serialize, restore, dirty, or otherwise mutate setup. Ordinary candidate,
review, filter, find, sort, density, and source-candidate activity does not change
it.

The approved-only Manual Intake handoff continues to use
`buildManualIntakeFiles()` for fresh `competitors.csv` and
`player_feedback.csv`. Its exact additional allowlist is title and business
question. A confirmed setup copies only those two values into Custom title and
`business_question`; confirmation classification and provider metadata stay
local. Without confirmed setup the same file-only handoff leaves both values
empty. Either path replaces prior Custom work under the existing confirmed
alertdialog flow, clears prior files/preview/result/download/save state, leaves
Preview idle and Run disabled, and requires an explicit fresh Review Inputs action
before Run.

Title and objective remain user-supplied scope, not external verification or
accepted evidence. E1 creates no backend/API operation, provider/source request,
storage key, Project Records behavior, schema, accepted-evidence path, analyzer,
report/export, or decision-brief change. The API remains exactly twelve
method/path operations and public schema remains `3c.3`. C1 remains experimental
or optional rather than primary; all D1/D1.9 closures remain unchanged. A possible
Phase 6E-E2 alternative identity/source feasibility review remains unapproved and
unimplemented.

#### Phase 6E-E1 material delivery and first-push status

Material commit `dd0d9812740ae4974daf8ba780f7b24229ab8460` (`feat: add
analyst-confirmed game setup handoff`) has sole parent
`67a8ce05c2e53b4c00a46e1505145a3cdf088d73`, tree
`af5ed192f700ebf22023452f9738a9a7f8bf1621`, and exact 21-file /
1,091-insertion / 249-deletion scope. Clean primary `main` fast-forwarded
`67a8ce05c2e53b4c00a46e1505145a3cdf088d73..dd0d9812740ae4974daf8ba780f7b24229ab8460`
without a merge commit and first-pushed only `main`; native Git, direct remote,
GitHub commit metadata, and eight relevant default-branch blob SHAs aligned.

Current-worktree and post-merge primary-worktree interpreter/editable-install
preflights passed. Ruff format/lint, mypy over 46 source files, 704/704 full
pytest, frontend typecheck, focused E1 regressions, the final feature 30-file /
588-test default-parallel Vitest suite, the independent post-merge 30-file /
588-test suite, both 603-module builds, exact twelve-operation recount, and Git
static checks passed. One earlier feature full-suite run stopped at 585/588 only
on three 30-second timeouts, including two unchanged Candidate Find tests; all
three targets then passed 3/3 focused and the unchanged canonical full suite
passed 588/588 without worker, retry, timeout, or configuration changes.

In-app browser acceptance used FastAPI on `127.0.0.1:8011` and Vite on
`127.0.0.1:5173`. It covered analyst confirmation, objective invalidation,
Correct/Clear focus, approved mappings, overwrite Cancel/Confirm, exact Custom
prefill, fresh Review and deterministic mock Run, Restore/Reset cleanup,
file-only fallback, and 320/390/640 CSS-pixel reflow with no page-level
horizontal overflow. Exactly two observed product requests were the expected
200 responses for Custom Preview and Run; there was no provider request, failed
request, console warning/error, or localStorage change. Real Chrome 200% zoom
was not independently verified or exercised.

The feature branch remains local-only and absent remotely. No PR, tag, or
GitHub Release was created or changed. Fixed `v0.8-evidence-to-decision` tag
object `a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. Exactly twelve operations, public
schema `3c.3`, backend/provider/source, accepted evidence, analyzers, reports/
exports, persistence, privacy/retention, D1/D1.9 closures, and C1 experimental/
optional status remain unchanged. Phase 6E-E2 remains separately gated,
unapproved, and unimplemented. This compact correction changes only this file
and milestone history; its own pushed SHA is intentionally not self-recorded.

### Phase 6D-D1.4 — Bounded Taxonomy Projection and Local Rerank Parity Hardening

Phase 6D-D1.4 is the current bounded vertical runtime / contract-hardening
follow-through to the frozen D1.3 **Alternative B+** decision. The backend now
owns authoritative public taxonomy projection and one exact, stable taxonomy
ambiguity note. Provider `Main Game` and generic `Game` publish as `unknown`;
missing, null, unrecognized, and intentionally unsupported provider types remain
`unknown`; and `Main Game` plus `version_parent`, `version_title`, or
`parent_game` publishes the fixed provider-metadata-conflict note without
inferring a child class. The current IGDB adapter therefore has no automatic
positive `main/base game` path.

A private typed backend projection retains only the frozen provider-native
entity rank needed for ordering: `Main Game` / `Game` (including relation
conflict) before recognized non-base classes before ordinary unknowns. That
private signal is discarded before publication. Current recognized non-base
mappings, status ranking, candidate availability, atomic failure behavior,
confirmation, fixed `IGDB_FIELDS`, Model D, one-query lifecycle, response cap,
maximum-five projection, exactly twelve operations, and every public
request/response key remain unchanged.

React local hint reranking now recomputes only selection-revision candidate IDs,
local hint ranks, and `match_reasons`. It preserves backend `ambiguity_notes`
item-for-item, including exact text, order, and cardinality. Three exact
repository-owned backend notes provide the private defensive main/game/conflict
rank signal; arbitrary prose cannot. Repeated local reranking is idempotent,
performs zero additional requests, writes no browser state, and leaves
confirmation semantics unchanged.

Synthetic/fake-only verification passed Ruff format/lint, mypy over 46 source
files, 175 focused and 649 full offline Python tests, and frontend typecheck.
The first default-parallel full Vitest acceptance stopped with 28/29 files and
579/580 tests passed because the existing `preserves completed decision triage
during input edits and clears it on reset` test exhausted its 15-second setup
budget (reported 18.391 seconds); there was no assertion failure, and no retry
occurred before separate authorization. The first authorized test-only correction
removed unrelated full-App setup from that one test while leaving every business
assertion intact. Three exact-test samples then passed on their first attempts
in 5.36/4.99/6.53 seconds total (1.49/1.45/2.06 seconds in-test); the owning
file passed 54/54, the focused D1.4 pair passed 86/86, the default-parallel
suite passed 29/29 files and 580/580 tests in 366.90 seconds, and the 603-module
build passed in 7.09 seconds with only the existing chunk-size advisory.

After that old local material tree was fast-forwarded to local `main`, its one
primary-worktree full-suite gate stopped at 28/29 files and 575/580 tests solely
because five existing Custom Analysis tests exceeded the unchanged 15-second
setup budget in 15.303–18.715 seconds; there was no assertion, Worker/RPC, or
unhandled error. Contract diagnosis classified metadata recovery, failed-rerun
triage preservation, and frozen decision-continuity save as workspace-only, while
saved-context and Manual Intake replacement remained genuine App-shell
integration. A continuation correctly stopped rather than weakening those two
cross-workspace contracts.

The later evidence-bound amendment moved only the three workspace-only setups to
the real `CustomAnalysisWorkspace` and kept real Preview, Run, Review, evidence,
triage, and save paths. The two App-shell bodies stayed byte-identical and alone
received exact per-test `25_000` ms budgets; the suite default stayed `15_000` ms.
Assertions, test count, default parallelism, retry, worker, Vitest configuration,
and production behavior did not change. One over-anchored selector invocation
selected zero tests (one file and 54 tests skipped, exit 0); it was neither a
pass, failure, nor stability sample and was not rerun before separate approval.

With approved suite-qualified selectors, the three workspace samples each passed
3/3 targets with test phases 3.70/3.90/4.15 seconds, and the three App-shell
samples each passed 2/2 targets with test phases 18.10/18.07/19.15 seconds. The
default reporter did not emit individual-test milliseconds; file-local serial
execution proves each target stayed below its applicable budget. The combined
five passed 5/5, the owning file passed 54/54, the D1.4 focused pair passed
86/86, typecheck passed, and the single final feature full suite passed 29/29
files and 580/580 tests in 372.40 seconds. The 603-module build passed in 12.46
seconds with only the existing chunk-size advisory.

The first Python metadata probe incorrectly used
`packages_distributions().get("game_market_intel", [])`; its empty reverse mapping
triggered an extra assertion but was not a completed preflight or evidence of an
environment defect. The corrected authoritative preflight resolved the declared
`game-market-intelligence-agent` distribution, current-worktree interpreter and
package import, venv-local metadata, editable `direct_url.json` root, and isolated
site paths. Ruff format/lint, mypy over 46 source files, and 649/649 pytest then
passed; pytest emitted only the existing Starlette/httpx deprecation warning.

Connected Chrome acceptance used a synthetic loopback backend on
`127.0.0.1:8011` and Vite on `127.0.0.1:5173`; it covered separate Main Game
and relation-conflict projection, platform-hint local reranking with confirmation
invalidation, exact-ID parity, keyboard workspace navigation, confirmation and
correction focus behavior, and local invalid-input handling. Exactly four
explicit lookup POSTs occurred; hint revision and invalid input added zero POSTs.
The URL and empty local/session storage stayed unchanged, the console was clean,
and exact 320/390/640 CSS-pixel reflow had no page-level horizontal overflow or
offscreen visible interactive controls. Real Chrome 200% zoom was not
independently verified. No credential or live IGDB/Twitch call was used.

#### Phase 6D-D1.4 material delivery and first-push status

Material commit `b6d27450fc43ec54afef1fef95d4ab47debe3b5d` (`fix: harden IGDB
taxonomy projection parity`) is a non-merge commit with sole parent and frozen
starting pushed `main` `1707fa8b942bdc7b8ba498c02919f0c69b272a85`, exact tree
`606dd886bb2310535318308ae17b6e28f02ec9a9`, and exact 14-file /
1,041-insertion / 246-deletion scope: `PROJECT_HANDOFF.md`,
`docs/architecture.md`, `docs/history/milestone_history.md`,
`docs/igdb_identity_only_resolver_runtime_approval_planning.md`,
`docs/igdb_identity_taxonomy_contract_decision.md`,
`docs/igdb_real_data_product_checkpoint_result.md`,
`docs/source_intake_planning_index.md`,
`frontend/src/CustomAnalysis.test.tsx`,
`frontend/src/ManualIntakeCandidateCards.test.tsx`,
`frontend/src/gameIdentity.ts`, `src/game_market_intel/identity/igdb.py`,
`tests/integration/test_backend_game_identity_api.py`,
`tests/unit/test_game_identity.py`, and
`tests/unit/test_game_identity_contract_fixture.py`.

Old commit `d870a20cf49c0801da15b237f033ccffcc99602c` was local-only,
never pushed, preserved temporarily by the local-only safety branch through
delivery, and superseded by the amended material commit. Clean local `main` was
reset from that old commit to the frozen remote baseline and fast-forwarded to
the amended material without a merge commit. The feature branch remains
local-only and was not pushed.

Final feature verification passed the corrected worktree-local distribution /
editable-root / site-isolation preflight, Ruff format/lint, mypy over 46 source
files, 649/649 pytest, typecheck, 29/29-file and 580/580-test default-parallel
Vitest in 372.40 seconds, and the 603-module build in 12.46 seconds. Final
primary-main verification independently passed the same corrected preflight,
Ruff format/lint, mypy over 46 source files, 649/649 pytest, typecheck, 29/29
files and 580/580 tests in 405.28 seconds, and the 603-module build in 5.20
seconds. Pytest emitted only the existing Starlette/httpx warning; both builds
emitted only the existing chunk-size advisory.

Every production blob was byte-identical to the already accepted old material
tree, so browser acceptance was not rerun after the evidence-bound test-only and
documentation amendments. No live Twitch/IGDB call or credential access occurred.
The amended material fast-forwarded remote `main` as `1707fa8..b6d2745`; local
and remote refs, GitHub commit/one-commit compare, and all 14 GitHub default-
branch blobs aligned. No PR, tag, or Release action occurred. Fixed
`v0.8-evidence-to-decision` remains annotated-tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact status
correction changes only this file and milestone history; its own pushed SHA is
not self-recorded.

### Phase 6D-D1.5.1 — Taxonomy Post-Hardening Contract Checkpoint Closure

Phase 6D-D1.5.1 closes the D1.3/D1.4 taxonomy contract as **Pass — Taxonomy
post-hardening contract accepted**. The canonical closure and the related D1.6
contract are in the [released-status contract decision](docs/igdb_identity_released_status_contract_decision.md).

The fresh synthetic/fake-only attempt is
`phase6d-d1-5-1-20260730T030220709Z`, contract
`igdb_taxonomy_post_hardening_contract_checkpoint_v2`, protocol SHA-256
`a36ec8e90ada45b1b4be74f6c593bdff0c229db02b964803e588fcf484f3ef0b`.
Its 32,784-byte repository-external artifact
`gmi_phase6d_d1_5_1_taxonomy_post_hardening_contract_checkpoint_result_v2.json`
has SHA-256
`db46b98e70d46bce4495211ba8d36eebb0993719fc4cc8eff00295bcfdf12ddc`.

Read-only reconciliation confirmed 21/21 passed and observed with zero incomplete,
16/16 taxonomy projections, 16/16 exact primary notes, zero silent unknown-to-
base conversion, zero provider-rank or raw-`game_type` leak, the fixed twelve
operations plus query/fields contract, exactly 2/2/2/2 fake token/validate/Games/
revoke calls, zero live call, credential read, or repository write, passed privacy
and cleanup, and zero v1 reuse. The checkpoint runner was not executed and the v1
artifact was not read.

This is a **bounded technical-contract closure**. It closes the taxonomy
projection track and React local-rerank parity track within the already selected
contract. It is not real IGDB quality, search-coverage, released-status
completeness, or provider-completeness acceptance, and it is not a D1 rerun or
recalculation.

### Phase 6D-D1.6 — Released-Status Completeness and Product-Semantic Normalization Contract

D1.6 selects **explicit-current-status authority + conservative released-only
fallback** at **medium** confidence. `entity_status` is a product-semantic
normalization, not provider string passthrough and not `entity_class` authority.
Exact recognized `game_status.status` is highest priority. No fuzzy, alias,
similar, case-folded, or guessed mapping is allowed.

Only when the `game_status` key is absent or its value is JSON `null` may a future
implementation infer `released`, and only from at least one structurally valid
`release_dates` row whose `status.name` exactly equals the repository-frozen value
`Full Release`, whose machine `date` is valid, and whose date is not later than
one UTC evaluation instant frozen at resolve-operation start and reused for the
whole candidate set. `Full Release` is not recorded as a permanent IGDB enum.
Explicit but unrecognized `game_status` remains `unknown` and cannot be
superseded by release history.

`first_release_date`, human date text, titles, exact-ID hits, one-result responses,
local hints, and human identity confirmation cannot independently imply
`released`. Release rows cannot derive alpha, beta, Early Access, offline,
cancelled, rumored, or delisted. Name and exact-ID modes share one contract, and
status normalization cannot become ordering or local-rerank input. A fallback
result requires the exact fixed safe provenance/ambiguity note in the canonical
D1.6 decision. Future tests must use an injected clock.

D1.6 is documentation authority only. No runtime fallback, exact-allowlist
hardening, clock injection, status-ordering removal, or test is implemented in
this slice. Query, fields, endpoint, exactly twelve operations, schema, provider,
ranking implementation, persistence, privacy, retention, evidence, reports,
exports, Model D, and fixed v0.8 remain unchanged. Any future status metric uses
its own prospective expected-known denominator and cannot recalculate D1's 23/27.

D1 remains **Valid Fail — quality thresholds failed** with all official metrics,
thresholds, and denominators unchanged. D1.2 remains **Result A — Both
compatibility corrections accepted**. C1 remains shipped only as an experimental
or optional bounded helper, not the primary game-name-first happy path. No D1
rerun or recalculation occurred. At D1.6 documentation closure, runtime
implementation of the fallback and all adjacent remediation remained gated. The
D1.7 follow-through below implements only that bounded status contract; search
coverage, localized/alternative/regional discovery, remaining-failure
diagnostics, provider completeness, and C1 primary-role restoration remain
separately gated.

### Phase 6D-D1.7 — Bounded Released-Status Projection and Frozen-Clock Hardening

D1.7 implements the previously selected D1.6 runtime contract on local-only
branch `codex/phase-6d-d1-7-released-status-frozen-clock`. The backend mapper now
recognizes only the exact, case-sensitive provider values `Released`, `Alpha`,
`Beta`, `Early Access`, `Offline`, `Cancelled`, `Rumored`, and `Delisted`. It
preserves key-absent, top-level JSON-null, and structurally valid explicit status
as separate internal states. Safe explicit values outside that allowlist remain
`unknown` and cannot be overridden by release history; malformed explicit status
still fails the whole candidate set closed.

Only absent or top-level-null status can use the conservative released-only
fallback. The adapter strictly validates every received release row, keeps
provider order and the unchanged first-twelve public projection, and qualifies
against all validated received rows up to the unchanged receive cap. A row
qualifies only when `status.name` is exactly `Full Release`, its positive machine
`date` is present, and `date` is at or before the operation's frozen UTC instant.
When fallback actually publishes `released`, it appends this exact note once,
after any D1.4 taxonomy note and before the existing confirmation and generic
ambiguity notes:

> IGDB did not supply a recognized game-level status; a dated Full Release record at or before the resolve operation's frozen UTC evaluation instant supports released status.

`IdentityResolverService` owns a new UTC epoch clock distinct from the existing
monotonic deadline clock. It reads and freezes the UTC instant exactly once at
the start of each credentialed resolve, before token acquisition, and passes it
explicitly into the deterministic `IgdbIdentityAdapter` projection for both name
and exact-ID modes. The adapter has no wall-clock access. Backend ranking and
React local reranking both remove the status-derived key component while
retaining title, hint, D1.4 entity-rank, stable source-game-ID, selection-ID,
revision, match-reason, and ambiguity-note behavior. There is no ranking
expansion or unrelated ordering redesign; the sole ordering effect is removal of
the forbidden status-derived sort-key component.

Verification is synthetic/fake-only, uses injected UTC clocks and fake
transports, and exercises the adapter, service, FastAPI safe envelope, and React
pure rerank contract without live Twitch/IGDB calls, credential reads, or D1
artifacts. Query text, `IGDB_FIELDS`, the one-Games-query Model D sequence, exactly
twelve API operations, request/response schemas, public candidate keys,
`EntityStatus`, provider count, persistence, evidence, reports, exports, and
schema `3c.3` remain unchanged. Accepted implementation commit
`c4cd94fadfc43982b8a1c248bd5904529bbf1689` (`fix: harden IGDB released status
projection`) is the non-merge child of
`f16bc1e760fb2bfe93c4820da34583a062319252`, with material tree
`b5e9d9bad6afc32987315238468f25385a674fff` and exact 16-file / 984-insertion /
101-deletion scope. Clean local `main` fast-forwarded to this material and native
Git first-pushed it to `origin/main`; GitHub connector, direct remote, fetched
`origin/main`, and local `main` read-back aligned. The local feature branch
remains at the implementation commit and absent remotely; no PR, tag, or Release
was created, and fixed v0.8 remains unchanged. D1.5.1 still closes only the
taxonomy projection and React parity tracks. D1 was not rerun, recalculated, or
reinterpreted and remains **Valid Fail — quality thresholds failed**; C1 remains
an experimental or optional bounded helper. This delivery used no live
Twitch/IGDB calls or credential access and did not expand schema, provider,
evidence, report/export, or persistence boundaries. The later D1.8 closure below
subsequently accepted only the separately approved synthetic/fake technical
contract.

### Phase 6D-D1.8 closure and Phase 6D-D1.9 protocol formalization history

Phase 6D-D1.8 is closed as **Pass — Released-status synthetic contract
accepted** at high confidence. Its classification is bounded synthetic/fake-only
technical-contract closure. It accepts the exact case-sensitive mapping,
absent/null-only released fallback, explicit-unrecognized and malformed
fail-closed behavior, validation through the 32-row receive cap, one service-
owned frozen UTC instant, exact note and ordering contracts, removal of status-
derived backend/React ranking, 48-case cross-language parity, and the unchanged
one-query, twelve-operation, Model D, and public boundaries. It does not provide
real-provider completeness, search, ranking, UX, human-user, latency, D1 Pass,
D1-rerun, or C1-primary-role evidence.

The historical v1 repository-external result is 64,190 bytes with SHA-256
`96382d3dbc02c1ef7481a647b8f9d6f49a851a95a867111f2cd1a6f42c80a316`,
attempt `phase6d-d1-8-20260730T081013933Z`, and terminal **Invalid — protocol or
evidence integrity breach**. It observed `0/51` cases; Vitest never ran; its fake
ledger was zero; and it used no live call, credential, or repository write. The
fresh v2 result is 72,996 bytes with SHA-256
`791530c45b71ae3935e25fdd44e30da105ab52531890aa9896636ef971eebec3`,
attempt `phase6d-d1-8-fresh-20260730T085223776Z`, preparation
`phase6d-d1-8-v2-preparation-20260730T084332523Z`, and terminal Pass. It passed
Python `230/230`, Vitest 2 files / 7 suites / 34 tests, all `51/51` cases, the
frozen group/projection denominators, a `8/8/8/8` fake ledger, and privacy,
cleanup, and repository-equality audits, with zero live/provider, credential,
environment-mutation, or repository-write counts.

Read-only reconciliation confirmed both exact byte streams, SHA sidecars, JSON,
UTF-8 without BOM, LF/final-LF form, identities, denominators, ledgers, terminal
results, and repository/release authority without rerunning either checkpoint.
The first sandboxed v2 result write was denied before bytes; the later permitted
serialization is the sole retained result and changed no checkpoint input or
outcome. A later in-process repository-object comparison raised a non-
reproducing exception; it is not called a pass. An independent terminal read-
only comparison aligned the artifacts, repository objects, refs, worktrees,
remote authority, and fixed tag without rerunning the checkpoint. Both facts are
non-blocking audit notes.

At D1.8/D1.9 protocol formalization, the canonical [D1.8 closure and D1.9
protocol](docs/igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
formalized D1.9 at moderate-high protocol confidence only. D1.9 was then a
future, separately approved, exact-ID-only, released-status-specific,
credential-controlled, repository-write-free, single-operator real-provider
checkpoint. Its evidence label was **single-operator real-provider released-
status product-proxy evidence**. Execution remained unapproved and required a
new official web review, explicit user approval, exact current pushed `main`,
user-controlled configured credentials, a frozen external inventory, and no
authority contradiction.

The protocol froze a future inventory contract of exactly 16 independent,
previously unused IDs: 12 released cases across six two-case families plus Early
Access, beta, cancelled, and delisted controls. It required independent grounding
and hashing before credential status or a live call, repository-external
retention, and no titles, IDs, URLs, or private rationales in the repository. It
also froze the unchanged exact-ID production path, 16 sequential operations, a
64-call maximum, no concurrency/retry/redirect/pagination/second query/title or
provider fallback, and terminal precedence Invalid → Hold → Valid Fail → Pass.

At that historical formalization point, D1 remained **Valid Fail — quality
thresholds failed** with `23/27` unexpected unknown and all original metrics
unchanged; D1.2 and D1.5.1 remained accepted only for their bounded tracks; C1
remained experimental/optional; and no D1.9 execution occurred in that earlier
docs-only slice. The exact historical next action was eligibility for a new
read-only authority review and separate explicit execution approval. The later
separately approved attempt and current Invalid closure are recorded in the next
section.

#### Phase 6D-D1.8/D1.9 material delivery and first-push status

Material commit `a18363514085964439861f03bc04649734614f49` (`docs: close
status checkpoint and formalize live protocol`) is the non-merge sole child of
starting pushed `main` `67acaf7281f2ea4f082ca37ad306662575327684`, with tree
`2e9bebdc55109f1b52d4d5a78b66aa9ee82479de` and exact 11-Markdown-file /
720-insertion / 21-deletion scope. Clean primary local `main` fast-forwarded
`67acaf7..a183635` without a merge commit and native Git first-pushed that exact
range to `origin/main`.

Local `main`, local `origin/main`, direct remote `main`, and GitHub connector
commit metadata all aligned to `a183635`. GitHub's one-commit compare reported
exactly 11 files, 720 insertions, and 21 deletions, and all 11 default-branch blob
SHAs matched the material tree. The feature branch remains local-only at the
material commit and is absent remotely. No PR, tag, or Release was created;
fixed v0.8 tag object `a31416ecc23af36a00400ca8157bc08d4630fc52`
still peels to `e9479b22df34756aa5e90702290fbe61b3efd5bb`.

That delivery was docs-only. Ruff, mypy, pytest, Vitest, typecheck, build,
FastAPI, React server, Streamlit, browser, live Twitch, live IGDB, and credential
checks were omitted—not passed. At that delivery, D1.8 remained only bounded
synthetic/fake technical-contract closure and D1.9 execution and real-provider
completeness were unapproved; D1 remained Valid Fail and C1 remained
experimental/optional. No runtime, test, config, API, schema, provider, analyzer,
evidence, persistence, privacy, retention, report, or export boundary changed.
That compact correction changed only this file and milestone history; its own
commit SHA was intentionally not self-recorded.

### Phase 6D-D1.9.1 — Invalid Attempt Closure and Execution-Artifact Authority Alignment

The later separately approved D1.9 repository-external attempt executed as
`phase6d-d1-9-20260730T165605304Z` and is now closed as:

> **Invalid — protocol or evidence integrity breach**

Its frozen read-only inventory
`gmi_phase6d_d1_9_ground_truth_inventory_v1.json` is 17,619 bytes with SHA-256
`9b6a0b5987baabbe803d4c9300c6d96751abecd887a0da015f33fe0c66659465`, schema
`igdb_released_status_real_provider_checkpoint_inventory_v1`, contract
`igdb_released_status_real_provider_checkpoint_v1`, and inventory identity
`gmi-phase-6d-d1-9-ground-truth-20260731-v1`. Its frozen result
`gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v1.json` is
20,420 bytes with SHA-256
`549a3e7d5235e2bcf932c23840d001b03ff26f14f9c4e13f39f4fed580ce04f1`, schema
and result contract identity
`igdb_released_status_real_provider_checkpoint_result_v1`. Exact bytes,
UTF-8/no-BOM, LF/final-LF form, JSON, canonical filenames, identities, and cross-
artifact references independently matched without artifact mutation.

The attempt-bound historical protocol is Git blob
`818e3144522e62f9a3e6fd61f45b7e27563a188c`, 25,253 raw bytes, with SHA-256
`ba2962e559e2591102806fcbb727992db88f7fedeafc5ce5849c57575e81c604`.
The frozen result self-reports **Valid Fail — real-provider released-status
thresholds failed**, but it contains only the canonical path and the 40-hex Git
blob SHA. It omits the separately required protocol identity, protocol SHA-256,
protocol byte count, and independent protocol-authority block. The Git blob SHA
is not the required 64-hex SHA-256. Artifact/protocol mismatch therefore triggers
Invalid ahead of the self-reported Valid Fail under Invalid → Hold → Valid Fail
→ Pass precedence.

Independent recomputation confirmed 16/16 safe completion and requested exact-ID
correctness, 0/16 multi-result, 6/12 released correctness, 4/4 controls, and 10/16
overall correctness. Paths were 4 explicit-recognized, 6 released-fallback, 6
absent-or-null-without-qualifying-release, and zero explicit-unrecognized-unknown
or safe-error. All six released misses were conservative `unknown`; there were
zero wrong concrete statuses, false-released controls, safe errors, missing
attribution, cleanup gaps, uncertainty latches, or self-reported deviations. All
six successful fallbacks had the exact note once and no generic unknown note.
Median latency was 8,613 ms and nearest-rank p95 was 9,511 ms. The reconciled
ledger was 16 token, 16 validate, 16 Games, and 16 revoke calls, 64 total, with
zero retry, redirect, pagination, second query, name/title fallback, automatic
provider fallback, concurrency, or budget breach.

> These observations are not an accepted D1.9 provider-quality result.

They remain invalid-attempt-only. There is no accepted provider-quality,
real-provider completeness, released-status-track closure, remediation
acceptance, or D1 recalculation. A secondary prospective evidence-strength
concern remains because one beta control used older first-party beta-state
authority plus the absence of a later first-party 1.0-exit statement; future
control evidence must instead be freeze-date-current, affirmative, first-party,
exact-product current-status authority. This concern is not a separate primary
Invalid trigger.

The closure reconciliation disclosed no private case value and made no live
provider call, credential access, artifact write, runtime/test/configuration
change, remediation, or D1/D1.8/D1.9 rerun. It copied no artifact into the
repository. D1 remains **Valid Fail — quality thresholds failed** with `23/27`
unexpected unknown and every original metric, threshold, denominator, and call-
ledger value unchanged. D1.2 remains Result A, D1.5.1 remains the taxonomy-
contract Pass, and D1.8 remains only the synthetic-contract Pass. C1 remains
experimental/optional, with exact IGDB ID, known Steam AppID, explicit manual
selection, and Manual Intake as user-controlled fallback or analyst-override
paths. No runtime, API, schema, provider, analyzer, evidence, report/export,
persistence, or fixed v0.8 boundary changed.

Any future result must carry a separately frozen `protocol_authority` block with
canonical path, Git blob SHA, exact byte count, exact byte-stream SHA-256, and
contract identity; missing or mismatch remains Invalid. D1.9.1 authorized no
fresh attempt or execution prompt.

### Phase 6D-D1.9.3 — Fresh-Attempt v2 Protocol and Artifact-Authority Formalization

A separately approved read-only Phase 6D-D1.9.2 review selected **Outcome 3 —
Protocol correction required** at high confidence. D1.9.3 closes that protocol-
authority gap as:

> **Outcome 1 — Fresh-attempt v2 protocol formalized; execution remains unapproved**

The sole active contract is
[`docs/igdb_released_status_fresh_attempt_v2_protocol.md`](docs/igdb_released_status_fresh_attempt_v2_protocol.md).
The historical closure/protocol file remains immutable D1.8 closure, D1.9 v1
protocol, D1.9 v1 Invalid closure, and D1.9.1 authority. Its v1 namespace,
artifacts, cases, attempt identity, terminal classification, and call ledger may
not be reused.

The exact v2 identities are distinct:

```text
protocol: igdb_released_status_real_provider_fresh_attempt_protocol_v2
inventory schema: igdb_released_status_real_provider_checkpoint_inventory_v2
inventory/checkpoint contract: igdb_released_status_real_provider_checkpoint_v2
result schema: igdb_released_status_real_provider_checkpoint_result_v2
result contract: igdb_released_status_real_provider_checkpoint_result_contract_v2
historical-overlap contract: igdb_released_status_historical_overlap_authority_v2
pre-live guard: igdb_released_status_pre_live_result_contract_guard_v2
```

All seven historical repository-external JSON authorities were exact-byte,
SHA-256, UTF-8/no-BOM, LF/final-LF, JSON-identity, and cross-artifact verified.
The private reconciliation recovered 48 earlier unique intended IDs plus 16
Invalid D1.9 v1 IDs: 64 unique historical IDs, zero duplicates, and zero cross-
set overlap. No title, ID, URL, rationale, or mapping enters repository authority.
Every future v2 case must also avoid the same title/product family, not only an
exact ID.

The only permitted future v2 namespace is:

```text
gmi_phase6d_d1_9_ground_truth_inventory_v2.json
gmi_phase6d_d1_9_ground_truth_inventory_v2.json.sha256
gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json
gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json.sha256
```

Historical sidecars are preferred but optional only when exact frozen authority
matches; historical artifacts and sidecars may not be regenerated. New v2
sidecars are mandatory immediately after JSON freeze, use lowercase SHA-256,
two ASCII spaces, canonical filename, and final LF, and may not be replaced after
freeze.

Exactly one fresh v2 attempt may only be considered for the unchanged D1.7
runtime. It must be new, not continue the prior Hold or Invalid v1, use the
`phase6d-d1-9-v2-` UTC identity prefix after all gates pass, and never restart or
resample. The fixed 16-case sample, six released families, four controls,
denominators, thresholds, terminal precedence, 64-call maximum, and zero-retry/
redirect/pagination/second-query/fallback contract remain unchanged.

Before credential configured/nonblank checking, attempt creation, or provider
calls, the zero-call in-memory guard must validate exact inventory/result keys,
protocol/repository/inventory/historical authority, v2 namespace and sidecars,
terminal coverage and precedence, privacy allowlist, and the immutable next-
action wording. Early Access and beta controls require freeze-date-current,
affirmative first-party exact-product current-status authority; cancellation and
delisting require affirmative first-party exact-scope authority. Stale, ambiguous,
inaccessible, contradictory, or product-mismatched proof blocks selection.

D1.9.3 creates no inventory, sidecar, case selection, credential check, attempt,
result, execution prompt, or Twitch/IGDB call. It changes no runtime, test,
configuration, API, schema, provider, analyzer, evidence, report/export,
persistence, privacy, or fixed v0.8 authority.

#### Phase 6D-D1.9.3 material delivery and first-push status

Material commit `ddd56575ef02f5c12f93e7bd9e71b7c4c64493d4` (`docs: formalize
D1.9 fresh-attempt v2 protocol`) has sole parent
`35062d1f03aa9f5cc112bcf2c94dd9eeb1d2e805`, tree
`14a7e26d83233b763b92963c96b08f6dbae64591`, and exact 12-Markdown-file /
862-insertion / 71-deletion scope. Clean primary `main` fast-forwarded and native
Git first-pushed `35062d1..ddd5657`; local `main`, refreshed `origin/main`, direct
remote, GitHub commit/compare metadata, exact per-file statistics, and all twelve
default-branch blob SHAs aligned. The feature branch remains local-only and
absent remotely.

The canonical protocol is
`docs/igdb_released_status_fresh_attempt_v2_protocol.md`, Git blob
`b541cb808a1f5a7786fd84a188b52bfd530366ae`, 29,941 exact bytes, and SHA-256
`d02f5d438cf993c2734bea7701689f3451d8d3ae95016be6e7a18dc5cbe5c20a`.
Read-only authority verified seven historical repository-external artifacts and
64 unique historical intended IDs with zero duplicates and zero cross-artifact
overlap. No inventory, case selection, sidecar, credential check, attempt, live
call, result, execution prompt, remediation, or D1 rerun occurred.

Runtime, Ruff, mypy, pytest, frontend, browser, Twitch, IGDB, and credential gates
were omitted—not passed and not required for this pure Markdown slice. No PR,
tag, or Release was created; fixed v0.8 tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes
only this file and milestone history; its own pushed SHA is intentionally not
self-recorded.

#### Phase 6D-D1.9.5 — Fresh-Attempt v2 Deterministic Selection and Pre-Live Contract Closure

The read-only D1.9.4 review selected its sole conclusion, **Outcome 2 — Protocol
correction required**. It found GitHub/protocol/seven-artifact/64-ID authority,
the v2 namespace and identities, status-specific ground truth, sidecar policy,
attempt lifecycle, credential governance, official sources, execution environment
in principle, and product-learning value satisfied. Its two material blockers
were underspecified selection independence and an underspecified pre-live guard
and exact result contract.

D1.9.5 closed only those gaps as:

> **Outcome 1 — Deterministic selection and pre-live v2 contract gaps closed; execution remains unapproved**

Protocol-integrity and deterministic-selection contract confidence are high.
Execution readiness is not assessed and real-provider completeness is not
established. The corrected canonical protocol freezes the sole selection method
`igdb_released_status_provider_blind_sha256_pool_selection_v2`: exact ten-pool
order, two released-family slots and one control slot, minimum three qualified
candidates per released pool and two per control pool, full adjudication before
hashing, LF-delimited protocol/repository/method seed material, lowercase SHA-256
candidate digests, digest-then-integer-ID ordering, no other tie-breaker, global
exact-ID/title/product-family uniqueness, fixed `V2-R01`–`V2-R12` and
`V2-C01`–`V2-C04` mapping, and fail-closed preparation outcomes. D1.9.5 performs
no research, creates no pool, and selects no case.

The inventory and result top-level and nested blocks are closed for exact keys,
types, nullability, enums, cardinality, ordering, fixed values, and forbidden
additional keys. This includes repository/protocol/historical/official-source
authority, qualified/disqualified private pools, selected cases, attempt and
inventory authority, sample design, projected cases with the unchanged runtime
safe-error allowlist, aggregate ratios, call ledger, credentials, privacy,
repository writes, cleanup, terminal authority, non-claims, and next action.
Canonical pool serialization and `candidate_pool_sha256` are exact; private case,
source, and disqualification data remain repository-external and absent from the
safe result.

The zero-call guard retains identity
`igdb_released_status_pre_live_result_contract_guard_v2` and must run before a
credential configured/nonblank check, attempt-ID creation, token acquisition, or
provider call. Its closed result block must accept in-memory, non-retained Pass,
Valid Fail, Hold, and Invalid fixtures, prove exact schemas and precedence, exact
terminal/trigger/next-action mapping, zero calls, and no v1 reuse or v2 overwrite.
Guard failure before attempt creation yields **Preparation blocked — no v2
attempt created**, with no credential check, call, result, or sidecar. The guard
is specified only; no harness is implemented or run.

Terminal triggers are closed machine-readable identities with exact precedence
Invalid → Hold → Valid Fail → Pass and no Mixed result. Per-terminal result and
next-action strings are exact. A pre-attempt blocker creates no result; a
contract-valid post-attempt terminal may publish only one result and mandatory
sidecar after independent recomputation; serialization failure is Invalid,
publishes no malformed bytes as authority, deletes provisional bytes, and
forbids manual repair, provider rerun, or replacement attempt.

D1.9.3's protocol blob/bytes/SHA-256 became historical prior authority when the
D1.9.5 protocol was committed and pushed. D1.9.5's exact protocol blob, bytes,
and SHA-256 now become historical prior authority after D1.9.7's corrected
protocol is committed and pushed. D1.9.6 reverified the D1.9.5 authority and
selected **Outcome 2 — Protocol correction required** solely because the
configured/nonblank credential gate had moved after attempt creation. D1.9.7
restores that pre-attempt boundary; its exact blob, bytes, and SHA-256 become
current only after they exist and are read back from pushed `main`, and D1.9.8
must reverify them. D1.9.7 creates no inventory, case, credential check, attempt,
live call, result, sidecar, harness, or execution prompt and changes no runtime,
test, dependency, configuration, provider, evidence, privacy, D1 metric, or fixed
v0.8 authority.

> Conduct a separately approved Phase 6D-D1.9.8 Fresh-Attempt v2 Execution Readiness Re-review against the restored pushed-main lifecycle authority.

#### Phase 6D-D1.9.5 material delivery and first-push status

Material commit `62400ca6d805b1e79f5720ecefcb47285512ad73` (`docs: close
D1.9 v2 protocol contract gaps`) has sole parent
`6658c80e50a6fc75f07efc536036c57c28ca2702`, tree
`373c7aa6317d875f16fe30fcadb245001b0c58c0`, and exact 12-Markdown-file /
1,035-insertion / 310-deletion scope. The corrected canonical protocol is
`docs/igdb_released_status_fresh_attempt_v2_protocol.md`, Git blob
`243b3a8956e2aea8d7b599c4ffc0a08e44da678b`, 70,887 exact raw Git bytes, and
SHA-256 `67bbcea6fa90180d9f99c24cef37c6f20e4260f7b59645c5f904b03520d3a0c3`.
The D1.9.3 blob/bytes/SHA-256 remain historical prior authority.

Complete diff and approved-scope review; exact closed key/order, pool/slot,
selection seed/digest, fixture, trigger, precedence, next-action, namespace,
sidecar, 64-ID, privacy, and non-claim checks; Markdown heading, fence, table,
and relative-link checks; UTF-8 without BOM, LF-only, final-LF, trailing-
whitespace and mode checks; current runtime enum read-back; staged-scope review;
and `git diff --check` passed. Runtime, Python, frontend, browser, Twitch, IGDB,
credential, and artifact-execution gates were omitted—not passed and not required
for this pure Markdown protocol-correction slice.

Clean local `main` fast-forwarded and first-pushed `6658c80..62400ca`. GitHub
connector read-back matched the implementation SHA/title, one-commit compare,
exact 12-file statistics, and canonical protocol blob. Local `main`, refreshed
`origin/main`, direct remote `main`, and GitHub aligned to the material commit.
The local feature branch remains unpushed. Fixed tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`; no PR, tag, or Release action
occurred.

No inventory, candidate pool, case selection, actual title/ID/source, credential
check, `.env` or provider-console access, attempt ID, Twitch/IGDB call, result,
sidecar, harness, execution prompt, runtime/test/dependency/configuration change,
remediation, or D1/D1.8/D1.9 rerun occurred. At that delivery only the separately
approved D1.9.6 read-only execution-readiness re-review was eligible. D1.9.6 later
selected **Outcome 2 — Protocol correction required**. This compact status
correction changed only this file and milestone history; its own pushed SHA is
intentionally not self-recorded.

#### Phase 6D-D1.9.7 — Credential Gate and One-Final-Attempt Lifecycle Authority Restoration

D1.9.6 retained D1.9.5's GitHub/protocol/seven-artifact/64-ID authority, v2
namespace and identities, status ground truth, deterministic selection, ten-pool
order, 3/2 minimums, seed/digest and tie-break, global uniqueness, fixed slots,
closed inventory/result schemas, four fixtures, terminal precedence and strings,
next actions, serialization/publication, sidecars, thresholds, call budget,
privacy, official sources, execution environment in principle, and product-
learning value. Its sole material blocker was that D1.9.5 temporarily placed the
configured/nonblank credential check after attempt-ID creation.

D1.9.7 closes only that blocker as:

> **Outcome 1 — Credential gate and one-final-attempt lifecycle authority restored; execution remains unapproved**

Lifecycle-contract and credential-governance confidence are high. Execution
readiness is not assessed and real-provider completeness is not established. The
only permitted transition is zero-call guard → configured/nonblank credential
gate → fresh v2 attempt ID → provider operations. No attempt exists before the
post-gate ID transition and no provider call exists before the attempt. A missing
or blank setting yields **Preparation blocked — no v2 attempt created**, no
result or sidecar, zero provider calls, no Hold, and no one-final-attempt
consumption. Credential values were not checked.

The closed attempt/result key sets remain unchanged. A created attempt implies the
credential gate passed; a failed gate has no result-level `credential_audit`.
`credential_configuration_unavailable` is removed from Hold, whose exhaustive
post-attempt triggers remain `authentication_uncertainty`,
`provider_or_network_uncertainty`, `cleanup_uncertainty`, and
`external_authority_uncertainty`. Invalid → Hold → Valid Fail → Pass precedence,
Pass/Valid Fail/Invalid mappings, no Mixed, no restart/replacement/third attempt,
no resampling, thresholds, denominators, 64-call maximum, sidecars, and privacy
remain unchanged.

D1.9.7 is docs-only and creates no inventory, pool, case, credential check,
`.env` or provider-console access, attempt, live call, result, sidecar, harness,
execution prompt, remediation, D1 rerun, runtime/test/dependency/configuration
change, PR, tag, or Release. Only a separately approved D1.9.8 read-only re-review
is eligible.

> Conduct a separately approved Phase 6D-D1.9.8 Fresh-Attempt v2 Execution Readiness Re-review against the restored pushed-main lifecycle authority.

#### Phase 6D-D1.9.7 material delivery and first-push status

Material commit `880052689960d6caedc34b354c8bab29af7add3d` (`docs: restore
D1.9 v2 credential gate ordering`) has sole parent
`a755e3c6131076a4af487ba134911a4abfca8d77`, tree
`d36a95f31e4a151ba419d80415f58a482eba7c5b`, and exact 12-Markdown-file /
241-insertion / 99-deletion scope. Clean local `main` fast-forwarded
`a755e3c6131076a4af487ba134911a4abfca8d77..880052689960d6caedc34b354c8bab29af7add3d`
and native Git first-pushed that range. GitHub connector SHA/title, one-commit
compare, all 12 per-file statistics, and canonical protocol blob read-back aligned
with local `main`, `origin/main`, and direct remote main.

Corrected canonical protocol
`docs/igdb_released_status_fresh_attempt_v2_protocol.md` is Git blob
`e8916657cd557a35929994835e7d96fddd7ba015`, 75,867 exact raw Git bytes, and
SHA-256 `cffb94cbfd45817436e015fa69a76181126829b233f10c9d703439c35f37be3b`.
D1.9.5's former blob/bytes/SHA-256 are historical prior authority. D1.9.6's sole
**Outcome 2 — Protocol correction required** blocker is closed by D1.9.7's
**Outcome 1 — Credential gate and one-final-attempt lifecycle authority restored;
execution remains unapproved**. Guard → configured/nonblank credential gate →
attempt ID → provider-call ordering is restored, and
`credential_configuration_unavailable` is removed from Hold. D1.9.5 selection,
closed-schema, four-fixture guard, thresholds, denominators, call-budget, privacy,
sidecar, and precedence authority remains unchanged.

Complete static Markdown, scope, encoding/EOL, file-mode, lifecycle, preserved-
contract, full-diff, staged-diff, and `git diff --check` gates passed. Runtime,
Python, frontend, browser, Twitch, IGDB, credential, and artifact-execution gates
were omitted—not passed and not required for this pure Markdown lifecycle-protocol
correction. Fixed `v0.8-evidence-to-decision` tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. The feature branch remained
local-only; no PR, tag, or Release was created or changed.

No inventory, candidate pool, case, credential check, `.env` or provider-console
access, attempt, provider call, result, sidecar, harness, or execution prompt
occurred. At that D1.9.7 delivery, only the separately approved D1.9.8 read-only
re-review was eligible. This compact status correction changed only this file and
milestone history; its own pushed SHA is intentionally not self-recorded.

#### Phase 6D-D1.9.8 through D1.9.11 — v2 execution, Invalid closure, and repository alignment

D1.9.8 completed the required read-only readiness re-review against D1.9.7's
restored pushed-main lifecycle authority. Under later separate approval, D1.9.9
performed the one-final v2 attempt. D1.9.10 then completed the separately approved
read-only artifact and terminal reconciliation, selecting:

> **Outcome 3 — Frozen v2 artifacts reconciled; self-reported Hold rejected and attempt closed as Invalid because historical product-family exclusion failed. Diagnostic eligibility not established.**

D1.9.11 formalizes the repository result as:

> **Outcome 1 — Fresh-attempt v2 Invalid closure formalized and repository authority aligned; self-reported Hold rejected; diagnostic eligibility remains not established.**

Closure-authority and artifact-identity confidence are high. Accepted provider-
quality evidence is none. Diagnostic eligibility is not established. Continuation
or replacement attempt is not authorized.

The attempt-bound repository authority is pushed `main`
`0acfd13728b468b97594d1f6914f7a10b28cf5c2` (`docs: record Phase 6D-D1.9.7
push status`), sole parent `880052689960d6caedc34b354c8bab29af7add3d`, tree
`f84a6cb3ff636a3b1f93ef34f3449c071afa191f`. D1.9.7 material authority remains
`880052689960d6caedc34b354c8bab29af7add3d`, sole parent
`a755e3c6131076a4af487ba134911a4abfca8d77`, tree
`d36a95f31e4a151ba419d80415f58a482eba7c5b`. The immutable artifact-bound
execution protocol is Git blob `e8916657cd557a35929994835e7d96fddd7ba015`,
75,867 bytes, SHA-256
`cffb94cbfd45817436e015fa69a76181126829b233f10c9d703439c35f37be3b`.
Fixed `v0.8-evidence-to-decision` remains annotated tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`.

The four frozen repository-external artifact identities are:

- `gmi_phase6d_d1_9_ground_truth_inventory_v2.json`: 65,479 bytes, SHA-256
  `21a3eb8f8f017c807ed5bd17a539a4436e4b207d3a17c60d8a28443fd736a576`;
- `gmi_phase6d_d1_9_ground_truth_inventory_v2.json.sha256`: exact sidecar
  verified;
- `gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json`:
  22,238 bytes, SHA-256
  `15d7cab478e3bc32d675a9e23713eff70b67fd8f70a6fe18d9933a7b58179517`;
- `gmi_phase6d_d1_9_released_status_real_provider_checkpoint_result_v2.json.sha256`:
  exact sidecar verified.

No artifact or sidecar was modified. Inventory
`gmi-phase-6d-d1-9-ground-truth-v2-20260731T040636635Z` froze at
`2026-07-31T04:06:36.635Z`. Attempt
`phase6d-d1-9-v2-20260731T040636645Z` ran from
`2026-07-31T04:06:36.645Z` through `2026-07-31T04:07:05.704Z`. Independent
verification reproduced all ten pool hashes, all 26 candidate selection digests,
pool ordering and slot mapping, within-v2 exact-ID/title/product-family uniqueness,
result metrics, and call-ledger arithmetic. These mechanical passes do not cure
the historical-exclusion breach.

The frozen result self-reported **Hold — external or cleanup uncertainty prevents
a complete conclusion**, selected `Hold`, and used trigger
`provider_or_network_uncertainty`. D1.9.10 independently recomputed triggered
categories `[Invalid, Hold]`, selected **Invalid — protocol or evidence integrity
breach**, and set primary trigger `historical_overlap_detected`. Additional
supported Invalid checks are `selection_integrity_breach`,
`post_attempt_guard_failure`, and `terminal_recomputation_mismatch`. Independent
reconciliation found zero new exact-ID overlap, zero new normalized-title overlap,
and **at least two selected-case historical product-family collisions**; it
rejected the frozen zero-overlap and passing-guard assertions. No private case,
title, ID, URL, family, mapping, or rationale is disclosed.

The attempt completed three operations and left 13 `not_started`. The invalid-
attempt-only call ledger is token `3`, validate `3`, games `3`, revoke `3`, total
`12`; retry, redirect, pagination, second query, name/title fallback, automatic
provider fallback, concurrency, and call-budget breach are all zero. Invalid-
attempt-only aggregates are safe completion `3/16`, requested exact-ID correctness
`2/16`, multi-result `0/16`, released correctness `1/12`, controls correctness
`0/4`, and overall correctness `1/16`; latency minimum/p50 nearest-rank/maximum is
`6469/7413/8397 ms`; projection paths are explicit status `1`, release-date
fallback `1`, and no published candidate `14`; `identity_response_invalid` is `1`
and every other safe-error category is zero. Artifact-reported protocol deviation
is zero.

Cleanup reports all trusted tokens revoked, backend/harness processes stopped,
temporary captures and raw provider content removed, repository clean confirmed,
and no cleanup uncertainty. Privacy and repository-write blocks report no retained
credentials, tokens, paths, raw provider content, screenshots/HAR, full output,
provider stack trace, copied private inventory fields, repository mutation,
runtime/test/configuration/dependency change, or retained repository artifact.

The inventory is an immutable invalid-attempt artifact; its sidecar proves its
exact bytes but not valid selection or historical-overlap authority. The result is
an immutable self-reported-Hold artifact from an Invalid attempt; its sidecar
proves its exact bytes but not its terminal. The attempt is consumed. Continuation
and resume are forbidden, and no case, result, ledger, or observation may be reused.
The recorded counts are not accepted provider-quality evidence, diagnostic input,
D1 Pass/Fail input, completeness evidence, or future selection authority.

D1.9.11 is docs-only. It performs no artifact mutation, credential check, `.env`
or provider-console access, provider call, diagnostic, runtime/test/configuration/
dependency change, continuation, replacement attempt, rerun, or remediation. D1
remains Valid Fail with `23/27` and all original metrics, thresholds, denominators,
and ledger unchanged; D1.2 remains Result A only; D1.5.1 taxonomy Pass only; D1.8
synthetic Pass only; D1.9 v1 and v2 Invalid and invalid-attempt-only; C1 remains
experimental or optional and not primary.

> **Stop. No diagnostic, remediation, continuation, replacement attempt, rerun, or further provider work is eligible without a separately approved read-only post-Invalid product-direction review.**

#### Phase 6D-D1.9.11 material delivery and first-push status

Material commit `2f9a42f08439469566df6627f620f1cab9b58b8f` (`docs: close
D1.9 v2 invalid attempt`) has sole parent
`0acfd13728b468b97594d1f6914f7a10b28cf5c2`, tree
`3103faa326ba0f369bd47c052f0a5e18faceb876`, and exact 12-Markdown-file /
407-insertion / 181-deletion scope. Clean local `main` fast-forwarded
`0acfd13728b468b97594d1f6914f7a10b28cf5c2..2f9a42f08439469566df6627f620f1cab9b58b8f`
and native Git first-pushed that range. GitHub connector SHA/title, one-commit
compare, all 12 per-file statistics, and appended protocol-history blob read-back
aligned with clean local `main`, refreshed `origin/main`, and direct remote main.

The immutable artifact-bound execution protocol remains Git blob
`e8916657cd557a35929994835e7d96fddd7ba015`, 75,867 bytes, SHA-256
`cffb94cbfd45817436e015fa69a76181126829b233f10c9d703439c35f37be3b`.
The appended current document is post-closure protocol-history authority only:
Git blob `6ae3419037d6c003696fdec8eb5b3c4278069a7b`, 80,596 bytes, SHA-256
`ffb800058d8e8bbaee8b13bceb7eb961e6f8e66afa2b8e0cd1e0f9184821bdd0`.
Its first 75,867 bytes remain exact-byte identical to the execution blob.

The frozen 65,479-byte inventory SHA-256
`21a3eb8f8f017c807ed5bd17a539a4436e4b207d3a17c60d8a28443fd736a576`,
22,238-byte result SHA-256
`15d7cab478e3bc32d675a9e23713eff70b67fd8f70a6fe18d9933a7b58179517`,
and both sidecars were verified and not modified. D1.9.10 Outcome 3 and D1.9.11
Outcome 1 remain authoritative: self-reported Hold is rejected, v2 is Invalid,
primary trigger is `historical_overlap_detected`, and the safe breach aggregate is
at least two selected-case historical product-family collisions. No private detail
was disclosed. Diagnostic eligibility is not established; no continuation,
replacement attempt, remediation, rerun, or further provider work is approved.

Exact Markdown scope, encoding/EOL/final-LF, headings, fences, tables, relative
links, modes, protocol-prefix, closure wording, full-diff, staged-diff, and
`git diff --check` gates passed. The staged private-leak scan checked 200 private
values against 407 additions and found zero matches. Python was used only for
repository-external exact-byte, JSON-contract, recomputation, and private-leak
verification; no runtime application or provider execution gate was run. Frontend,
browser, Twitch, IGDB, credential, diagnostic, and artifact-execution gates were
omitted—not passed and not required for this pure Markdown Invalid-closure slice.

Fixed `v0.8-evidence-to-decision` tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. The feature branch remained local-
only; no PR, tag, or Release was created or changed. No artifact mutation,
credential/provider/diagnostic work, continuation, replacement, or rerun occurred.
There is no automatic next technical slice. This compact status correction changes
only this file and milestone history; its own pushed SHA is intentionally not self-
recorded.

#### Phase 6D-D1.9.1 material delivery and first-push status

Material commit `297ff51eefd950f7a6019b7df03c5ed204367568` (`docs: close
Phase 6D-D1.9 invalid attempt`) has sole parent
`6021e756384126921b1eb01ce5117ea527059b02`, tree
`8bfea5a1e4feeb3e761940a0a1a901fb0b732234`, and exact 11-Markdown-file /
389-insertion / 131-deletion scope. Clean primary `main` fast-forwarded and native
Git first-pushed `6021e75..297ff51`; local `main`, refreshed `origin/main`, direct
remote ref, GitHub commit metadata, and the one-commit per-file comparison aligned
exactly. The feature branch remains local-only and absent remotely.

The two frozen artifact authorities remain repository-external and unmodified at
17,619 bytes / SHA-256
`9b6a0b5987baabbe803d4c9300c6d96751abecd887a0da015f33fe0c66659465` and
20,420 bytes / SHA-256
`549a3e7d5235e2bcf932c23840d001b03ff26f14f9c4e13f39f4fed580ce04f1`.
Closure remains **Invalid — protocol or evidence integrity breach**. Runtime and
provider gates were omitted—not passed; there was no live call, credential access,
artifact copy or rewrite, fresh attempt, remediation, or D1 rerun. No PR, tag, or
Release was created; fixed v0.8 tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` still peels to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. This compact correction changes
only this file and milestone history; its own pushed SHA is intentionally not
self-recorded.

#### Phase 6D-D1.6 material delivery and first-push status

Material commit `4861ea2fe6f5a0f63cda43e9f56574cdce7aee3a`
(`docs: close taxonomy checkpoint and formalize status contract`) is the non-merge
child of
`b27e6d0def89d4b559dad321c9ee351ac074f9b7`, with tree
`ce19414526e71cc539375aee0eef2e505e063211` and exact six-Markdown-file /
505-insertion / 33-deletion scope. Clean primary `main` fast-forwarded from
`b27e6d0` to `4861ea2` and native Git first-pushed `origin/main`.

GitHub connector read-back confirmed the one-commit compare, material metadata,
changed filenames and statistics, and all six default-branch blob SHAs. The R3
feature branch remains local-only and absent remotely; no PR, tag, or Release was
created, and fixed v0.8 remains unchanged. This compact status correction changes
only this file and milestone history; its own pushed SHA is intentionally not
self-recorded.

### Phase 6C-C1 — Bounded IGDB Identity-Only Resolver MVP

Phase 6C-C1 remains the current stable shipped identity runtime implementation;
the completed Phase 6D-D1 checkpoint does not support it as the primary game-
name-first happy path. C1.1, C1.3, and C1.4 change only token-validation,
bounded top-level games-response compatibility, and two diagnostic-backed
nested-collection compatibility boundaries respectively. C1 was implemented
from its verified GitHub `main` baseline on local-only branch
`codex/phase-6c-c1-bounded-igdb-identity-only-resolver`. The branch remains
absent from the remote. Fixed `v0.8-evidence-to-decision` remains unchanged at
tag object `a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled commit
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. No PR, tag, Release, credential
creation, or live IGDB/Twitch call occurred.

The local FastAPI surface remains exactly twelve method/path operations.
`POST /api/game-identities/resolve` remains the sole twelfth operation. Within the
Manual Intake Game identity and research setup section, C1 owns the optional strict
name and exact-IGDB-ID modes, local hint reranking that performs zero additional
requests, at most five plain-text `Optional source: IGDB` candidates, mandatory
explicit analyst confirmation, and local correction/revision behavior. E1 adds a
separate provider-independent analyst-confirmed mode without changing this route.
Abort, stale, unmount, successful restore, confirmed handoff, and reset paths clear
or invalidate the volatile setup/identity state.

Route B is implemented through provider-neutral `IdentityResolverService`, one
explicit `IgdbIdentityAdapter`, and dedicated fixed bounded Twitch/IGDB transport.
Model D performs one token acquisition, immediate validation, one IGDB `games`
query, successful revoke/discard, then atomic candidate publication. A process-
wide one-active-lookup guard and authentication-uncertainty latch fail closed.
The corrected sole frozen release-status field is
`release_dates.status.name`; no other frozen field or B4 boundary changes.

`GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET` are backend-only optional
settings. Missing values disable only the identity operation. Credentials, token
material, raw responses, candidates, provider metadata, confirmation
classification, and revision are never persisted. The browser draft excludes all
setup/identity state. After explicit analyst confirmation, only canonical title
and current objective may participate in E1's local setup and title/business-
question handoff; no candidate/provider identity object crosses that boundary.
Provider metadata remains excluded from Custom requests, Project Records, D1,
normalized evidence, analysis, report/export, public schema `3c.3`, decision
brief, and every retention path.

C1 adds no source acquisition, automatic Steam fallback, provider registry,
multi-provider aggregation, catalogue, index, cache, background job, auth,
deployment, or multi-user behavior. A1 remains the sole external source-
acquisition path; C1 is the sole second fixed external network path and is
identity-only. Automated verification is synthetic/fake-transport only and
cannot establish real IGDB search quality, field completeness, latency, or
revoke reliability. `docs/sample_report.md` remains unchanged because setup is
user-supplied context and provider identity metadata never enters report/export.

### Phase 6C-C1.1 — Twitch App-Token Validation Nullable-Scopes Compatibility Hardening

Phase 6C-C1.1 is a backend-only runtime compatibility hardening and regression
closure, not a new user story, operation, provider, or OAuth lifecycle. The first
bounded live diagnostic remains historical **Result D — Invalid** because the
current parser rejected the token-validation response before a valid product
checkpoint could begin. A later separately authorized live-safe diagnostic—not
this implementation slice—isolated only the sanitized response-shape fact that
Twitch app-token validation supplied the required `scopes` key with JSON `null`.
That fact is not evidence of a Twitch bug, a documentation violation, provider
quality, or a D1 checkpoint result.

The C1.1 parser now interprets `scopes: null` as an empty internal scope
collection only at the Twitch app-token validation boundary. It continues to
accept `scopes: []` and bounded string arrays. Missing `scopes`, every other
non-array type, non-string array items, more than 32 items, unsafe or out-of-bound
scope strings, unknown top-level keys, client mismatch, invalid expiry, non-null
`login`/`user_id`, non-object payloads, non-JSON media types, invalid UTF-8/JSON,
and responses over the unchanged 8 KiB cap still fail closed under the existing
safe error taxonomy.

Transport methods, URLs, headers, form bodies, response caps, stage/overall
timeouts, Model D order, cleanup-before-publish, the authentication-uncertainty
latch, safe API envelope, no-store behavior, and the exactly twelve-operation
surface are unchanged. Schema `3c.3`, providers, analyzers, accepted evidence,
storage, privacy, and retention are also unchanged. The implementation and all
automated regressions use only synthetic payloads and fake transports: zero live
Twitch or IGDB calls occur, and no credentials are accessed.

At C1.1 delivery, D1 had not been rerun and remained on Hold; C1.1 did not
perform live acceptance. The then-only eligible next action was a separately
approved validation-only live acceptance with at most one token acquisition, one
validate, one revoke, zero IGDB calls, and safe projection, followed by a new web
review before any D1 reapproval discussion.

#### Phase 6C-C1.1 material delivery and first-push status

Material commit `dcb83e3057fd707ff6acf082e4b69cdb36149fab`
(`fix: accept nullable Twitch app-token scopes`) has sole parent and verified
starting pushed `main` `df3fc759a7106442b19573ed148b9f295d74d7bf`, exact
tree `0d9a9d0e24227ec2fc98e827b502edca304b411c`, and exact seven-file /
354-insertion / 8-deletion scope. Runtime changes only
`src/game_market_intel/identity/service.py`; focused unit/API regressions change
only `tests/unit/test_game_identity.py` and
`tests/integration/test_backend_game_identity_api.py`; the remaining four files
are the necessary current-authority documentation above.

Current-worktree interpreter/editable-install preflight passed. Ruff format over
128 files, Ruff lint, mypy over 46 source files, the 70-test focused identity/API
suite, the complete 548-test offline backend suite, exact twelve-operation route
recount, complete diff/scope, strict UTF-8 without BOM, LF/final-LF/trailing-
whitespace, file-mode, staged-tree, and `git diff --check` gates passed. Transport
and API app blobs remained respectively
`e6049f07a311fc55aa7f03881a287af9857d0fc0` and
`953151ec565b71590be0a48a604638ac545617dd`. Frontend typecheck, Vitest, build,
browser acceptance, real Chrome 200%, native picker/download, and all live-
provider gates were omitted—not passed because this slice changes no frontend,
shared TypeScript contract, API shape/surface, or live-acceptance authority.

The implementation was fast-forward-only merged and first-pushed as
`df3fc75..dcb83e3`; native Git and GitHub commit/compare/file read-back aligned.
GitHub `main` returned identical to the implementation, with service blob
`471fcf667caccbc49d232e9a7aa5d80d915e2cf0` and unchanged transport/API blobs.
The feature branch remains local-only. No PR, tag, or Release action occurred,
and fixed `v0.8-evidence-to-decision` remains unchanged. Automated verification
made zero live Twitch/IGDB calls and used no live credentials or provider payload.
At that delivery, D1 remained not rerun and on Hold; live acceptance had not
been performed.

This compact correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is resolved after
the second push rather than recorded recursively here.

### Phase 6C-C1.3 — Bounded IGDB Games Response Compatibility Hardening

Phase 6C-C1.2 was a separately authorized diagnostic that ended at **Result A —
Compatibility gap isolated**; it was not a D1 rerun, provider-quality result, live
acceptance, commercial approval, or production-reliability claim. C1.3 is
classified as **backend-only runtime compatibility hardening / regression
closure** for that isolated gap.

Material commit `d8e6ece4e491ab77999a19d8d6ae5f3670043ca7` (`fix: harden
IGDB games response compatibility`) has sole parent
`5f190fbd54bcbd89e36055bba8acb2de6e1c5a7b`, exact tree
`9b7b7cf48ee4d12cb704ebd255a5e71cb638670a`, and exact three-file /
390-insertion / 10-deletion scope: `src/game_market_intel/identity/igdb.py` plus
focused unit and backend API regressions. Only the migrated taxonomy references
`game_type.id` and `game_status.id` accept strict non-negative integers, including
zero; booleans, floats, strings, and negative integers are rejected. Every other
identifier remains positive-only, and no numeric taxonomy ID enters the public
projection. `external_games` accepts at most 32 raw rows, validates all rows
before returning any result, preserves provider order, performs stable case-
insensitive first-occurrence deduplication, and projects at most 12 unique rows.
A malformed row in positions 13–32 fails atomically, 33 rows fail closed, and the
public candidate cap remains five.

Feature-worktree and post-merge main-worktree interpreter/editable-install
preflights, Ruff format and lint, mypy over 46 source files, 102 focused tests,
and 580 full offline backend tests passed; the only pytest warning was the
existing Starlette deprecation warning. Exact twelve-operation recount,
encoding/EOL/mode, staged-tree, and Git static gates also passed. Frontend
typecheck, Vitest, build, browser, real Chrome 200%, native picker/download, and
live-provider acceptance were omitted—not passed because no frontend or shared
TypeScript/API contract changed.

The frozen `IGDB_FIELDS`, 20-result query limit, one-query cap, exact twelve
method/path operations, and `POST /api/game-identities/resolve` as the sole
twelfth operation are unchanged. The `token → validate → one games query →
revoke` lifecycle, Model D cleanup-before-publish, timeouts, uncertainty latch,
and no-retry, no-pagination, and no-fallback rules are unchanged. Schema `3c.3`,
the deterministic mock default and optional OpenAI competitor-summary-only
boundary, provider-independent analyzers, accepted-evidence limits, persistence,
privacy, and retention are unchanged.

Automated verification used only synthetic payloads and fake transports: zero
live calls and no credential access. The implementation was fast-forward merged
and first-pushed as `5f190fb..d8e6ece`; native Git, direct-remote, and GitHub
connector read-back aligned. The feature branch remains local-only; fixed
`v0.8-evidence-to-decision` is unchanged; no one-case live acceptance or D1
rerun occurred, and no PR, tag, or Release action occurred. This compact
correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is not recorded
recursively.

### Phase 6C-C1.4 — Bounded IGDB Nested-Collection Compatibility Hardening

Phase 6C-C1.4 is a shipped diagnostic-evidence-bound backend-only compatibility
hardening and regression closure. The material implementation changed only two
independently diagnosed nested-response boundaries; it did not change query
fields, search syntax, taxonomy, ranking, candidate limits, endpoints, the
operation count, Model D, public models, or schema `3c.3`.

The repository-external R1 artifact is
`gmi_phase6d_d1_1_r1_projection_diagnostic_result.json`, 5,352 bytes, SHA-256
`89c09cedda503a745aa57cc34a87fcda1a069cf22a173a7f7d4e586f3b014e23`, contract
`igdb_projection_failure_path_diagnostic_v1`, attempt
`phase6d-d1-1-r1-20260729T072720066Z`. Its overall result remains **Hold — No
diagnostic conclusion** because its second case did not execute. Its valid
case-level `exact-01` finding reproduced the intended candidate's first failure
at `$[0].release_dates` as `array_cap_exceeded`, with 13 rows observed against
the former 12-row receive bound and cleanup confirmed before publish.

The repository-external R2 artifact is
`gmi_phase6d_d1_1_r2_name_projection_diagnostic_result.json`, 4,511 bytes,
SHA-256
`17add19d2760f93d0b65227bf3e5e2a161de82712fe70dcbcc8a48353b2b55a8`, contract
`igdb_name_projection_failure_path_diagnostic_v1`, attempt
`phase6d-d1-1-r2-20260729T081752377Z`. It records **Result A — Non-target
contamination confirmed**: `name-21` received 19 candidates and first failed on
non-target candidate index 1 at `$[1].game_localizations[0]` with
`missing_required_key`, one missing key, a distinct failure category from R1,
and cleanup confirmed before publish.

C1.4 separates `release_dates` receive validation from public projection. The
adapter receives at most 32 rows, validates every received row in provider order,
and publishes only the first 12 valid rows. Malformed rows 13–32 still fail the
whole candidate set, and 33 or more rows fail closed. `game_localizations` retains
the exact `id` / `name` / `region` allowlist while treating an absent `name` as
optional expansion metadata. Every present field remains strictly validated; an
empty row or a row without any validated safe member fails, and no candidate is
skipped or partially published.

The implementation and regression coverage are synthetic and fake-transport
only. They access no credentials and make zero Twitch or IGDB calls. At C1.4
delivery, D1 remained **Valid Fail — quality thresholds failed**; C1 remained an
experimental or optional bounded helper rather than the primary happy path; and
the two-case post-hardening live acceptance remained separately approval-gated.
C1.4 did not claim to fix all 23 `identity_response_invalid` outcomes, Name
Top-5, taxonomy, localized-title recall, or any remaining failure, and it did not
approve a D1 rerun. The later D1.2 closure is recorded below.

The material commit is `358cf9fbc8c91bd4831ba226d71383d01e80f926`
(`fix: harden IGDB nested collection compatibility`), with sole parent
`2740d1ef4aff48e721b57ae75d0223424af2ff36`, exact tree
`49ece315022633741b443de5c1a1060e2d1cf7ba`, and exact ten-file /
509-insertion / 37-deletion scope. Both repository-external artifacts passed
exact-byte/hash, UTF-8/BOM/EOL, JSON-contract, authority, privacy, and safe-field
reconciliation. Official IGDB/Twitch authority review found no change to the
frozen query, endpoint, headers, token, validation, or revocation lifecycle.

Ruff format/lint passed with 129 files formatted as expected; mypy passed over
46 source files; 132 focused and 610 full offline backend tests passed, plus two
explicit exact-twelve-operation contract tests. Frontend typecheck, Vitest,
build, browser/reflow, real Chrome 200%, native picker/download, live-provider,
and post-hardening live acceptance gates were omitted—not passed. The material
commit was fast-forward merged and first-pushed as `2740d1e..358cf9f`; native
Git, direct-remote, and GitHub connector read-back aligned. The feature branch
`codex/phase-6c-c1-4-igdb-nested-collection-compatibility` remains local-only;
fixed `v0.8-evidence-to-decision` is unchanged; no PR, tag, Release, credential,
live call, or D1 rerun occurred. This compact correction changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its own final
pushed SHA is not recorded recursively.

### Phase 6D-D1 — Bounded IGDB Real-Data Product Checkpoint Result

Phase 6D-D1 is complete. The canonical
[result and closure authority](docs/igdb_real_data_product_checkpoint_result.md)
records **Fail**, classified as **Valid Fail — quality thresholds failed**, with
**single-operator real-data product-proxy evidence**. This valid attempt is
`phase6d-d1-20260729T041629346Z`; the prior D1 Hold and prior C1.5 Invalid remain
separate historical attempts and are not combined with it.

The attempt is bound to pushed-main baseline
`7ec0f5c3c9926e6c922082d3ecc951cbd191aa45`, checkpoint contract
`igdb_real_data_checkpoint_v1`, and inventory
`gmi-phase-6d-d1-ground-truth-20260728-v2`. Its 78,364-byte artifact
`gmi_phase6d_d1_ground_truth_inventory_v2.json` has SHA-256
`8ae33c60c593a6d0b83dfa005d46b9a54b04ed3325711a9f5b50e25b3a0f3363`.
The remaining repository-external artifact authority is:

- checkpoint result: 77,672 bytes, SHA-256
  `7c77e1b0f2c33a40a305267a51df2f6650416cd26a18478dec9c6864aae3dfe9`;
- projected metrics: 75,771 bytes, SHA-256
  `f4f82ce38dd087c7b86bd5fa19a4b89c44acf08245a6fcbefb2db15ec06710d6`;
- operator worksheet: 3,913 bytes, SHA-256
  `d95017d87e6bbb3679a028245d6db498761715dd9e12a4aa3ad1a22ee4d4b7e2`;
  and
- cleanup checklist: 430 bytes, SHA-256
  `29539527bf7ade7a85594b4b9d1f5d4ca4d82d40bf1fa00d885d3c8bdf931ed3`.

Exact-byte, contract, and cross-file validation confirmed one attempt ID, 60
unique cases in frozen execution order, 48 name cases, 12 exact-ID cases, the
preselected 12-case operator subset, all 37 aggregate fields, the operator
worksheet, call ledger, privacy audit, and cleanup audit.

Safe aggregate results are:

- Name Top-1 22/48, Top-3 26/48, and Top-5 26/48;
- exact-ID safe-terminal completion 12/12, correct publication 8/12, wrong
  publication zero, and multi-result publication zero;
- two-or-more disambiguating groups 26/48;
- unexpected unknown 23/27 (85.2%) and silent unknown-to-base conversion 7;
- operator final correctness 7/12, manual identity fallback 5/12, known Steam
  AppID fallback 0/12, and safe no-match 2;
- `identity_response_invalid` 23;
- operational completion 60/60, median latency 7,014 ms, and nearest-rank P95
  latency 8,509 ms; and
- missing attribution, silent auto-confirm, cleanup unconfirmed, uncertainty
  latch, and protocol deviations all zero.

The call ledger is token 60, validate 60, Games 60, and revoke 60 for 240 total
upstream calls, with retry, redirect, pagination, second query, fallback,
concurrency, and protocol deviations all zero. The backend and frontend were
stopped; temporary harness and stdout/stderr captures were deleted; the
repository was clean. No credential or token value, raw provider data, browser
identity storage, raw request/response, candidate object, or candidate title was
retained in the artifacts.

Aggregate failure decomposition shows 23/60 atomic projection safe errors: 19/48
name and 4/12 exact-ID. Name operations further divide into 19 safe errors, two
safe no-match outcomes, and 27 non-empty successfully projected responses. The
intended identity was present in 26 of those 27; within those 26, Top-1 was 22/26
and Top-3 and Top-5 were 26/26. Current aggregate evidence therefore does not
support local candidate ranking as the primary root cause.

Seven operator cases had usable candidates and were 7/7 correct. Five lacked a
usable path: four safe projection errors and one safe no-match. The valid 7/12
Fail metric reflects availability failures, not observed wrong selections from
usable candidate cards, so operator-UX hardening is not justified by current
evidence.

Unexpected unknown is concentrated in release-status completeness or
normalization: entity-status unknown accounts for 23/27 and entity-class unknown
for 0/27. All seven successfully projected unknown-allowed cases became main/base
game, exposing a provider-native versus product-semantic taxonomy conflict that
is not safely repairable through a broad string map.

Projection compatibility hardening is necessary but insufficient. Current Name
Top-5 26/48 plus all 19 current name safe errors yields at most 45/48, below the
46/48 Pass threshold; at least one search-coverage miss and the taxonomy Fail
conditions would remain. The artifact's unexpected-unknown denominator is 27
successfully projected expected-known intended candidates. D0 wording can also
be read as every frozen expected-known case. That ambiguity requires prospective
clarification but does not change this Fail under the executed artifact contract.

The product decision is that C1 remains shipped and technically available but
must not be treated as the primary game-name-first happy-path foundation. Current
real-data evidence supports only an experimental or optional bounded-helper role.
Exact IGDB ID, known Steam AppID, explicit manual selection, and Manual Intake
remain user-controlled fallback and analyst-override paths.

At the original D1 closure, the remediation decision was **Outcome 2 — Decompose
before remediation**. P0 was atomic projection field-path isolation, name-mode
non-target-candidate contamination isolation, and a taxonomy-contract decision
for silent unknown-to-base conversion. P1 was released-status completeness or
normalization and localized, alternative, and regional search coverage. Ranking
and operator-UX changes, broad query-field expansion, second query, pagination,
automatic fallback, provider replacement or aggregation, remediation
implementation, and a full D1 rerun remained held.

The later R1 and R2 diagnostics completed the two projection-isolation items,
Phase 6C-C1.4 shipped only those two diagnosed compatibility corrections, and
Phase 6D-D1.2 subsequently accepted only those two frozen corrections. D1.2 did
not rerun D1, recalculate its metrics, or restore C1 as the primary happy path.
At the D1.2 closure, the remaining unfinished P0 item was a taxonomy-contract
decision for silent unknown-to-base conversion. Released-status completeness or
normalization, localized, alternative, and regional search coverage, remaining-
failure diagnostics, ranking or operator-UX changes, query-field expansion,
second query, pagination, retry, automatic fallback, provider replacement or
aggregation, a full D1 rerun, and C1 primary-role restoration remain separately
gated.

No runtime changed. Exactly twelve method/path operations, the sole twelfth
identity route, schema `3c.3`, mock/OpenAI boundary, deterministic analyzers,
current-run `cmp-*` / `fb-*` evidence, A1 source acquisition, Model D, no-store,
privacy, retention, report/export, Project Records, and fixed v0.8 authority
remain unchanged.

#### Phase 6D-D1 material delivery and first-push status

Material commit `c1ce688e87b0dd9fb6ac7a6a14e821dda424b445`
(`docs: record Phase 6D-D1 fail result`) has sole parent
`7ec0f5c3c9926e6c922082d3ecc951cbd191aa45`, exact tree
`d6f42003b6eaf5162ce38d2240ca8a5b99004fb0`, and exact twelve-document /
568-insertion / 73-deletion scope. Exact artifact reconciliation and static
Markdown, scope, encoding, line-ending, link, authority, privacy, staged-tree,
and `git diff --check` verification passed. Ruff, mypy, pytest, frontend,
browser, and live-provider gates were omitted—not passed.

The material commit was fast-forward merged into local `main` and first-pushed as
`7ec0f5c..c1ce688`; native Git, direct-remote, and GitHub connector read-back
aligned. The feature branch remains local-only. No PR, tag, or Release action
occurred, and fixed `v0.8-evidence-to-decision` remains unchanged. This compact
correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its own final pushed SHA is not recorded
recursively.

### Phase 6D-D1.2 — Two-Case Post-Hardening Live Acceptance Result

Phase 6D-D1.2 is closed as **Result A — Both compatibility corrections
accepted**, with high confidence for the exact two frozen compatibility shapes
only. It is a separate two-case post-hardening acceptance, not a D1 rerun or a
recalculation of D1 metrics.

The prior attempt `phase6d-d1-2-20260729T111213244Z` remains historical
**Invalid — Protocol breach** because an absolute repository path was emitted to
terminal stderr. Its artifact was exact-byte verified, but its results were not
reused and its call ledger was not combined with the fresh attempt.

The valid fresh attempt is
`phase6d-d1-2-fresh-20260729T115503773Z`, the second independent protocol-clean
D1.2 attempt. Its repository-external artifact is
`gmi_phase6d_d1_2_fresh_protocol_clean_acceptance_result.json`, 8,786 bytes,
SHA-256
`f18266f3ec35281ff9c60969eaa099155beaf4003145697e1bf44c5e60360e9a`, contract
`igdb_two_case_post_hardening_acceptance_v2`. It executed only `exact-01` and
then `name-21`: two product operations started and completed, with exactly two
token, two validate, two Games, and two revoke calls, eight upstream calls total,
and zero retry, redirect, pagination, second query, fallback, concurrency, or
additional-case activity.

`exact-01` completed safely as `compatibility_accepted_intended_correct`: one
intended correct candidate was published, the exact single-candidate condition
held, all 12 public release rows were present within the public cap, cleanup
completed before publication, and neither the uncertainty latch nor a protocol
deviation occurred. This accepts the C1.4 `release_dates` receive/projection
separation against the original live provider shape.

`name-21` completed safely as `compatibility_accepted_intended_present`: five
candidates were published with the intended identity present, cleanup completed
before publication, and neither the uncertainty latch nor a protocol deviation
occurred. This accepts the C1.4 optional `game_localizations.name` handling
against the original live non-target-candidate shape.

The zero-call probe recorded zero product operations and upstream calls, probe
and live stdout were empty, live stderr stayed within the probe baseline, no
terminal harness output or absolute repository path was visible, all four
captures were deleted, and no warning or capture content was retained. Cleanup
was confirmed for every acquired token. No raw provider data, private identity,
credential, or token value was retained. The acceptance changed no repository
file, `HEAD`, `origin/main`, index, or worktree inventory and performed no branch,
commit, merge, push, PR, tag, or Release write.

D1 remains **Valid Fail — quality thresholds failed**. C1 remains shipped and
technically available only as an experimental or optional bounded helper; the
primary game-name-first happy path is not restored. This result is not full C1
product acceptance, general IGDB quality validation, human-user validation,
production readiness, taxonomy or status-normalization acceptance, broad search-
coverage acceptance, ranking acceptance, or operator-UX acceptance. No third
D1.2 attempt is required or authorized.

At the D1.2 closure, the remaining unfinished P0 item was a taxonomy-contract
decision for silent unknown-to-base conversion. Released-status completeness or
normalization, localized-title, alternative-title, and regional search coverage,
remaining-failure diagnostics, ranking, operator UX, query-field expansion,
second query, pagination, retry, automatic fallback, provider replacement or
aggregation, a full D1 rerun, and C1 primary-role restoration remained separately
gated.

> At that historical D1.2 closure, a separately approved docs-only taxonomy-
> contract decision for silent unknown-to-base conversion was next eligible;
> D1.2 did not approve or implement that decision.

#### Phase 6D-D1.2 material delivery and first-push status

Material commit `7075ed216be2e46ed7a61eb7428398753f7a9abb` (`docs: close
Phase 6D-D1.2 Result A`) is a non-merge commit with sole parent and frozen
starting pushed `main` `c0433340ed461e64f940a5dafb00bef852df3e79`, exact tree
`189a0995e0753f8f9275967e9e8d42ab97238f03`, and exact six-Markdown-file /
259-insertion / 57-deletion scope: `PROJECT_HANDOFF.md`,
`docs/igdb_real_data_product_checkpoint_result.md`,
`docs/igdb_real_data_product_checkpoint_protocol_planning.md`,
`docs/igdb_identity_only_resolver_runtime_approval_planning.md`,
`docs/source_intake_planning_index.md`, and
`docs/history/milestone_history.md`.

The 8,786-byte repository-external v2 artifact passed exact-byte/hash, strict
UTF-8/LF/final-LF, JSON contract, authority, attempt-isolation, exact case-order,
2-operation / 8-call ledger, case-result, output-hygiene, cleanup, privacy, and
repository audits. Complete scope and diff review, Markdown heading, duplicate,
fence, table, relative-link, strict encoding/EOL/final-LF/trailing-whitespace,
file-mode, secret, private-value, local-path, stable-boundary, and
`git diff --check` checks passed. Ruff, mypy, pytest, frontend typecheck, Vitest,
build, FastAPI, Streamlit, browser, real Chrome 200%, picker, download, Twitch,
IGDB, and provider-call gates were omitted—not passed because this was a pure
Markdown/result-authority slice.

The material commit was fast-forward merged to `main` as `c043334..7075ed2` with
an identical tree and first-pushed successfully. Native `origin/main`, direct
remote `main`, GitHub commit/compare read-back, and all six GitHub default-branch
file blobs aligned to the material commit. The feature branch remains local-only
and absent remotely. No PR, tag, or GitHub Release action occurred; fixed
`v0.8-evidence-to-decision` remains unchanged. No runtime or provider call
occurred. D1 remains Valid Fail and C1 remains experimental or optional. At that
D1.2 first push, the separately approved taxonomy-contract review was only
eligible—not approved or started.

### Phase 6D-D1.3 — Silent Unknown-to-Base Taxonomy Contract Decision

Phase 6D-D1.3 is the completed `docs-only / taxonomy-contract decision /
repository-authority formalization` of the [canonical D1.3 contract](docs/igdb_identity_taxonomy_contract_decision.md).
It records **Alternative B+ — Conservative product-semantic unknown with
explicit provider-conflict ambiguity notes** at **moderate-high** confidence.
Provider-native `game_type` is an input signal, not final product-semantic
authority. Under that contract and the C1 query, fields, model, and identity-only
confirmation boundary, there is no valid automatic positive path to
`main/base game`.

The D1.3 contract requires `Main Game` and generic `Game` to remain `unknown`
without an independent, explicit, separately approved product-semantic base-game
assertion. Missing, null, unrecognized, unsupported, unverified-main, provider-
conflict, and insufficient-metadata ambiguity must remain visible through
distinct deterministic safe notes. Parent/version relations may veto base but
may not automatically select a precise child class. Taxonomy ambiguity alone
must preserve shape-valid candidate availability; human confirmation confirms
provider-record identity only; and the same provider record must receive the
same taxonomy projection and reason in name and exact-ID modes.

D1.3 itself changed documentation authority only. At its publication,
`_GAME_TYPE_MAP` still mapped provider `main game` and `game` to `main/base game`;
runtime, tests, public candidate model, React presentation, safe envelope,
ranking, and query remained unchanged. Its future-hardening gate required
unrelated candidate ordering to remain frozen or receive a separate decision.
D1.4 later implemented that gate as recorded in the current section above.

D1 remains **Valid Fail — quality thresholds failed** with all frozen metrics,
thresholds, denominators, worksheet, ledger, and seven silent conversions
unchanged. D1.2 remains **Result A — Both compatibility corrections accepted**
for only `exact-01` and `name-21`; it is not a D1 rerun and does not resolve
taxonomy. C1 remains shipped only as an experimental or optional bounded helper,
not the primary game-name-first happy path.

Exactly twelve method/path operations, `POST /api/game-identities/resolve` as the
sole twelfth operation, schema `3c.3`, deterministic mock default, optional
OpenAI competitor-summary-only scope, deterministic provider-independent
analyzers, current-run `cmp-*` / `fb-*` accepted evidence, Model D, provider,
source, report/export, persistence, privacy, retention, and fixed v0.8 boundaries
remain unchanged. D1.3 adds no endpoint, query field, provider, source
acquisition, evidence, persistence, live call, or credential access. No case-
level D1.3 artifact is required.

> At D1.3 delivery, one separately approved bounded backend-only taxonomy
> projection hardening candidate was the next eligible action. D1.3 itself did
> not approve or implement it, and no D1 rerun was approved. D1.4 is the later
> separately approved implementation follow-through recorded above.

#### Phase 6D-D1.3 material delivery and first-push status

Material commit `fdd26c79d7988157c59da5ebdd6dd4fe33079c31` (`docs: formalize
IGDB taxonomy contract`) is a non-merge commit with sole parent and frozen
starting pushed `main` `13501ed580ffe54ebad4c9256ab03a3e80be54ee`, exact tree
`348c85b2499018572748a8793d1a93a7cfb6d7a9`, and exact seven-Markdown-file /
712-insertion / 45-deletion scope: `PROJECT_HANDOFF.md`,
`docs/igdb_identity_taxonomy_contract_decision.md`,
`docs/igdb_real_data_product_checkpoint_result.md`,
`docs/igdb_real_data_product_checkpoint_protocol_planning.md`,
`docs/igdb_identity_only_resolver_runtime_approval_planning.md`,
`docs/source_intake_planning_index.md`, and
`docs/history/milestone_history.md`.

Complete seven-file diff and scope review, staged/working blob equality, Markdown
heading, duplicate, fence, table, relative-link, strict UTF-8 without BOM,
LF/final-LF/trailing-whitespace, file-mode, secret, private-value, local-path,
canonical-section, official-link, stable-boundary, public-authority, and
`git diff --check` checks passed. The identical material tree and proportional
checks were repeated after fast-forwarding `main`. Ruff, mypy, pytest, frontend
typecheck, Vitest, build, FastAPI, Streamlit, browser, real Chrome 200%, picker,
download, Twitch, IGDB, and provider-call gates were omitted—not passed because
this was a pure Markdown decision-authority slice. No live provider call or
credential access occurred.

The material commit was fast-forward merged to `main` as `13501ed..fdd26c7` with
an identical tree and first-pushed successfully. Local `main`, local
`origin/main`, direct remote `main`, GitHub commit/compare read-back, and all seven
GitHub default-branch file blobs aligned to the material commit. The feature
branch remains local-only and absent remotely, and GitHub PR search returned no
matching PR. No PR, tag, or GitHub Release action occurred. Fixed
`v0.8-evidence-to-decision` remains unchanged as annotated-tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`.

At D1.3 delivery, D1 remained Valid Fail, D1.2 remained the exact two-path Result
A, C1 remained an experimental or optional bounded helper, and runtime and
stable boundaries remained unchanged. The then-next eligible action was the
separately gated taxonomy hardening later implemented by D1.4. D1.5.1 later
closed the bounded taxonomy projection and React parity checkpoint; D1.6 then
formalized the prospective released-status contract, and D1.7 later implemented
that bounded runtime contract. Search coverage and adjacent tracks remain
separately gated, and no D1 rerun is approved.

### Phase 6D-D0 — Bounded IGDB Real-Data Product Checkpoint Protocol Planning

Phase 6D-D0 is the historical `docs-only / planning-only / product-checkpoint-
protocol-only / credential-governance-only / live-call-governance-only /
evaluation-and-result-taxonomy-only / retention-and-cleanup-policy-only / no-
runtime / no-live-call` authority. Its canonical subject is [the bounded IGDB
real-data product checkpoint protocol](docs/igdb_real_data_product_checkpoint_protocol_planning.md),
researched from current official IGDB and Twitch documentation on 2026-07-28.

D0 selects **Outcome 1 — Approve a Separately Gated Future Checkpoint-Execution
Slice** at **moderate-high** confidence. C1 remains the current shipped identity-
only runtime, while synthetic fixtures remain contract proof rather than real-
provider product evidence. D0 freezes a future 48-name plus 12-exact-ID design,
a preselected 12-case operator subset, an external manifest/hash contract, a
maximum 60-product-operation / 240-upstream-call budget, user-controlled backend-
only credential governance, projected-metrics-only retention, and exact Pass /
Mixed / Fail / Hold / Invalid rules.

At D0 delivery, the proposed **Phase 6D-D1 — Bounded IGDB Real-Data Product
Checkpoint Execution** remained future, separately approval-gated, and
unexecuted. D0 created no application, credential, token, manifest, real-data
case, live request, checkpoint result, runtime, endpoint, persistence, source,
evidence, provider, analyzer, schema, report/export, or UX change. Model D's
request-scoped token-session classification retained residual official-
interpretation uncertainty; D0 did not claim Twitch expressly requires immediate
validation of every newly issued request-scoped token. The later diagnostic and
C1.1/C1.3 status above do not constitute a D1 rerun or checkpoint result.

Current stable facts remain unchanged: exactly twelve local method/path
operations; `POST /api/game-identities/resolve` as the sole twelfth; schema
`3c.3`; mock default; optional OpenAI competitor-summary only; deterministic
provider-independent analyzers; current-run `cmp-*` / `fb-*` accepted evidence;
A1 as the sole source-acquisition request; C1 as the sole second fixed external
path and identity-only; and no identity, raw-input, or full-report retention.
The fixed `v0.8-evidence-to-decision` tag and Release are unchanged.

The historical only eligible next action immediately after D0 delivery was:

> Prepare a separately approved Phase 6D-D1 checkpoint-execution-only Codex
> prompt against the frozen D0 protocol.

That proposed action required separate user approval for credentials, application
lifecycle, live calls, repository-external execution artifacts, and cleanup. At
the later pre-D1 checkpoint, the post-C1.3 next action was the narrower
validation-only acceptance described above.

D0 material commit `bbea6347ff2bb3d19fdc44f78a072144e9114b97`
(`docs: plan bounded IGDB real-data checkpoint`) has sole parent
`8e7f37c4ff29c32955002cba42b30b61b01fe345`, exact tree
`93eed6340b9ec8c7ce10797e8f58ff5050a717f4`, and exact seven-Markdown-file /
803-insertion / 2-deletion scope. Official research date was 2026-07-28; zero
applications, credentials, tokens, token/validate/revoke/IGDB Games calls,
runtime, browser, or checkpoint execution occurred.

Complete diff/scope, Markdown headings/duplicates/fences/tables/links, canonical
sections, UTF-8/BOM/LF/final-LF/trailing-whitespace, mode, security/privacy,
authority wording, staged-tree, cached-diff, and `git diff --check` verification
passed. Ruff, mypy, pytest, frontend typecheck, Vitest, Vite build, FastAPI,
React, Streamlit, browser acceptance, Chrome 200%, and all live-provider gates
were omitted—not passed. The material commit was fast-forward-only merged and
first-pushed as `8e7f37c..bbea634`; native Git, direct-remote, GitHub commit /
compare, and canonical-file read-backs aligned.

The feature branch remains local-only and absent from the remote. No PR, tag, or
Release action occurred. Fixed `v0.8-evidence-to-decision` remains unchanged at
annotated-tag object `a31416ecc23af36a00400ca8157bc08d4630fc52` and peeled
target `e9479b22df34756aa5e90702290fbe61b3efd5bb`. The Phase 6D-D1 section above
records the later execution follow-through; D0's historical next action is no
longer current authority.

### Historical Phase 6B-B4 — IGDB Identity-Only Resolver Runtime Approval Authority Formalization

Phase 6B-B4 was the completed `docs-only / planning-authority-only / runtime-
approval-record-only / authentication-and-secret-lifecycle-contract-only /
repository-authority-formalization-only` decision. Its canonical historical
subject is [the B4 IGDB identity-only resolver runtime-approval contract](docs/igdb_identity_only_resolver_runtime_approval_planning.md),
researched from official IGDB and Twitch documentation on 2026-07-27.

B4 formalized **Outcome 1 — Approve a Bounded Future Implementation Slice** at
**moderate-high** confidence. At B4 completion, approval was future eligibility,
not implementation: runtime still had eleven operations, and only a later
separately approved implementation could add
`POST /api/game-identities/resolve`. Phase 6C-C1 is that later implementation;
this historical section records B4's state and does not override current C1 facts.

The selected authentication contract is **Model D — Strict request-scoped
acquire, validate, query, revoke**:

```text
explicit user action
→ acquire one app access token
→ immediately validate token
→ execute exactly one IGDB games query
→ successfully revoke token
→ discard all token material
→ atomically publish candidates
```

Immediate validation is the selected conservative contract, not a claim that
Twitch explicitly requires immediate validation of every newly issued token.
Official Twitch documentation does not expressly classify a token created, used,
revoked, and discarded inside one request as or outside a maintained OAuth
session; strict request scope is a mitigation, not Twitch support confirmation.

Route B keeps product semantics provider-neutral while using one explicit IGDB
adapter: Manual Intake owns a new conceptual `Game identity` section; FastAPI is
a strict no-store transport boundary; shared Python owns normalization,
deterministic reranking, one-query enforcement, cleanup-before-publish, and the
process-memory uncertainty latch. React receives no credentials. The exact
future environment names are `GMI_IGDB_CLIENT_ID` and
`GMI_IGDB_CLIENT_SECRET`, both backend-only. The slice permits no identity
persistence, raw-response retention, evidence, source acquisition, analysis,
public schema, provider/analyzer, C1, Project Records, D1, report/export,
catalogue/index/cache, generic framework, multi-provider, background, auth,
deployment, or multi-user expansion.

Phase 6B-B3 was a web-only, read-only review and external decision input. It had
no repository file, branch/worktree, commit, merge, push, PR, tag, Release,
runtime, credentials, token, or live request and is not a repository milestone.
B4 records only a sanitized **user-provided transcription of a written IGDB
response**. Original ticket metadata was not supplied for independent
verification; no ticket number, dates, responder identity, or private
correspondence is claimed or committed.

B4 completes and formalizes the IGDB identity-source review that B0 required and
that B2 selected as its external next step. B0's north star and confirmation
invariant remain unchanged, and B2 remains **Outcome 2 — Hold Steam HTML Runtime
Experiment**. No Steam HTML runtime is approved.

#### Phase 6B-B4 material delivery and first-push status

Material commit `61dd0fc62f3c55f9be93e47caa83fb5092fc9e24`
(`docs: formalize IGDB identity resolver runtime approval`) has sole parent
`a79db6e93d579732fd06e7f7d673bd668d7b985e`, tree
`e87cb68706ff7cb45b106389f236e5cdb90fd919`, and exact seven-Markdown-file /
1,226-insertion / 50-deletion scope. It is a non-merge, docs-only /
planning-authority / runtime-approval formalization commit.

Current official IGDB/Twitch documentation was reviewed on 2026-07-27. No token,
validate, revoke, or IGDB data endpoint was called; no application, credential,
token, live provider response, or private correspondence was created or retained.
Complete-diff, Markdown heading/fence/table/relative-link, UTF-8/BOM/EOL/trailing-
whitespace, file-mode, secret/private-path, terminology, API/schema/provider/
evidence, stale-authority, approved-scope, staged-tree, cached-diff, and
`git diff --check` verification passed. Runtime, frontend, browser, and provider
request gates were omitted—not passed because this was pure Markdown authority
formalization.

The material commit was fast-forward merged into clean local `main` and first-
pushed as `a79db6e..61dd0fc`. Local `main`, `origin/main`, direct-remote, GitHub
commit/compare, and canonical-file read-back aligned. The feature branch remains
local-only and absent from the remote. The fixed `v0.8-evidence-to-decision`
annotated-tag object `a31416ecc23af36a00400ca8157bc08d4630fc52` and peeled
commit `e9479b22df34756aa5e90702290fbe61b3efd5bb` remain unchanged; no pull
request, tag, or Release action occurred.

This delivery formalizes Outcome 1 at moderate-high confidence but implements no
runtime. The surface remains exactly eleven operations; schema `3c.3`, mock/
OpenAI boundary, deterministic analyzers, normalized `cmp-*` / `fb-*` accepted
evidence, A1, persistence, privacy, retention, C1, Project Records, D1, report/
export, tags, and Release remain unchanged. The compact correction changes only
this Handoff and milestone history; its own final SHA is resolved after the
second push rather than recursively written here.

#### Phase 6B-B4 public-authority alignment and first-push status

Starting authority was pushed `main`
`c4970bda40270ffc819f8174869247618352c21e`
(`docs: record Phase 6B-B4 push status`), with sole parent
`61dd0fc62f3c55f9be93e47caa83fb5092fc9e24` and tree
`0056251943fa9c0e3a9a71f8af6962e4e4ade495`.

Public-authority material commit
`121ff6a21bb0d59b2a34ba259dc22b6e6ffa016e`
(`docs: align Phase 6B-B4 public authority`) has that starting baseline as its
sole parent, tree `c6e6c1c3aacda8b9ea8c59e49b9f77ac92e2239b`, and exact
`README.md`, `docs/project-positioning.md`, and `docs/demo_walkthrough.md` scope:
83 insertions and 23 deletions. README no longer makes the identity-source review
a mandatory future gate; project positioning no longer says the first runtime is
pending that review; the walkthrough no longer calls that review the next gate.
All three now state that B4 completed the bounded approval review while approving
only one unimplemented future IGDB identity-only resolver slice in principle.

B4 remains **Outcome 1 — Approve a Bounded Future Implementation Slice** at
moderate-high confidence. B3 remains a web-only, read-only external decision
input and not a repository milestone. B0's historical stop-gate role and B2
**Outcome 2 — Hold Steam HTML Runtime Experiment** remain accurate. Runtime is
unchanged: the API remains exactly eleven operations; public schema `3c.3`, mock
default, OpenAI competitor-summary-only scope, provider-independent deterministic
analyzers, normalized current-run `cmp-*` / `fb-*` accepted evidence, Steam News
A1, persistence, privacy, and retention remain unchanged. No IGDB adapter,
credential, token, live request, identity persistence, or evidence expansion was
created.

Complete diff and Markdown heading/fence/table/relative-link, UTF-8/BOM/LF/final-
LF/trailing-whitespace, file-mode, secret/private-path/ticket-metadata, stale-
authority, exact-scope, staged-tree, cached-diff, static eleven-route recount,
and `git diff --check` verification passed. Ruff, mypy, pytest, frontend
typecheck, Vitest, build, FastAPI runtime, Streamlit, browser, and live IGDB/
Twitch request gates were omitted—not passed because this was a pure Markdown
three-file correction.

The material commit was verified as a one-commit fast-forward descendant and
first-pushed as `c4970bd..121ff6a` directly to `main`; `origin/main`, direct-
remote, GitHub commit/compare, and all three canonical-file read-backs aligned.
The feature branch remains local-only and absent from the remote. The fixed v0.8
tag is unchanged; no pull request, tag, or Release action occurred. This compact
status correction changes only this Handoff and milestone history; its own final
SHA is not recursively recorded.

Exact next action — unexecuted:

> Prepare a separately approved Codex implementation prompt for the exact bounded
> IGDB identity-only resolver slice, without creating credentials or making live
> IGDB/Twitch calls during automated verification.

That action remains unexecuted.

### Phase 6B-B2 — Steam Store HTML Name-Lookup Experimental Spike Contract Planning

Phase 6B-B2 remains the completed historical `docs-only / planning-only /
experimental-contract-only / compliance-and-architecture-boundary-only`
authority for the held Steam HTML route. Its canonical subject document is [the B2 experimental contract](docs/steam_store_html_name_lookup_experimental_spike_contract_planning.md).
Official Steam/Valve documentation, terms, `robots.txt`, and privacy authority
were researched on 2026-07-27 without a live Steam Store candidate/search,
product-page, Reviews, community, or candidate identity API request and without
an account, cookie, API key, token, client secret, or other credential.

B2 selects **Outcome 2 — Hold Steam HTML Runtime Experiment** at
**moderate-high** confidence. The Subscriber Agreement contains broad automation
restrictions, the exact accountless Store-page scope remains unresolved, the Web
API Terms do not license Store HTML, and `robots.txt` is not permission. No
explicit official public Store HTML automated-access license was found. The held
conceptual route is bounded HTML scraping, not an official API or officially
supported lookup, and commercial/public/multi-user/production use remains
prohibited. No live spike or runtime is approved.

Current runtime authority remains exactly eleven method/path operations, public
schema `3c.3`, deterministic mock default, optional OpenAI competitor-summary
only, deterministic provider-independent analyzers, and normalized current-run
`cmp-*` / `fb-*` accepted evidence. A1 remains the sole implemented external
source request and sole eleventh operation, retained as-is with expansion held
pending human validation. Provider, evidence, persistence, C1, Project Records,
D1, privacy, retention, and the fixed v0.8 Release authority remain unchanged.

B2's then-next action was to hold Steam Store HTML identity lookup and return to
a separately approved IGDB identity-source review while retaining manual AppID
and Manual Intake fallback. That external review was later completed outside the
repository and is first formalized by B4; B2's Outcome 2 remains unchanged.

#### Phase 6B-B2 material delivery and first-push status

The material documentation commit is
`1c3b9d579c9c202593311c7878471c273c05c59d` (`docs: plan bounded Steam Store
HTML name lookup spike`), with sole parent
`7aa214c86316e834e9825100657b2a430d44df1a`, tree
`cde9e97f8f5e879db2bc091030e51d29451f267c`, and exact six-Markdown-file /
846-insertion / 9-deletion scope. The scope is docs-only, planning-only, and
experimental-contract-only. It records Outcome 2 at moderate-high confidence and
the 2026-07-27 official-source research; no live Steam search, app-page,
Reviews, community, or candidate API request occurred, and no credential was
used.

Complete diff, Markdown heading hierarchy, duplicate-heading, code-fence, table,
relative-link, official-link, UTF-8/BOM/LF/final-LF/trailing-whitespace, file-mode,
secret/private-path, terminology, stable-boundary, approved/unapproved,
no-live-request, no-runtime, no-auto-confirm, no-catalogue/index/cache/background,
no-generic-framework, staged-tree, cached-diff, and `git diff --check` verification
completed. Ruff, mypy, pytest, frontend typecheck, Vitest, build, FastAPI,
Streamlit, browser, Steam live request, and provider request were omitted—not
passed because this is a pure Markdown planning slice.

The material commit was fast-forward-only merged into local `main` without a
merge commit and first-pushed as `7aa214c..1c3b9d5`. Native Git and GitHub
connector read-back aligned on SHA, title, ancestry, six changed files, stats,
and canonical content. Current FastAPI remains exactly eleven operations; schema
`3c.3`, mock default, OpenAI competitor-summary-only scope, deterministic
analyzers, normalized current-run `cmp-*` / `fb-*` evidence, Steam News A1,
persistence, C1, Project Records, D1, privacy, retention, and fixed v0.8 authority
remain unchanged. The feature branch remains local-only and absent from the
remote. No pull request, tag, or Release was created or changed.

Historical B2 next action: hold Steam Store HTML identity lookup and return to a
separately approved IGDB identity-source review while retaining manual AppID and
Manual Intake fallback. The review was later performed as the web-only B3 input
and is first recorded by B4; no B2 runtime decision changed.

### Phase 6B-B0 — Game-Name-First Product North Star and Autonomous Research Boundary Planning

Phase 6B-B0 is retained as approved historical `docs-only / planning-only /
product-and-architecture decision formalization` authority for its guided-autonomy
decomposition, review checkpoints, original identity-first rationale, baseline,
and time-scoped boundaries. Its canonical subject document is
[the B0 planning contract](docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md).
G0 supersedes B0 only for the current future product north star, default journey,
bounded LLM roles, generalized evidence direction, and recent-report history
planning. B0 formalized a game-name-first north star for the primary user, a game
publishing / portfolio market analyst, with the Job to Be Done of confirming the
intended game, preparing a bounded traceable source set, reviewing structured
fact proposals, and converting only explicitly accepted material through the
existing evidence and analysis path.

The selected workflow is guided autonomy: identity confirmation, material plan
confirmation, proposal review, evidence-path handoff, and final business
interpretation remain mandatory human checkpoints. B0 selected **Game Name →
Confirmed Canonical Game Identity MVP** as the future first-runtime candidate but
did not itself approve runtime. Its separately approved bounded identity-source
review was a mandatory stop gate; the later B3 external input and B4 formalization
now close that review and approve future implementation eligibility. The
At B0's frozen authority point, the resolver remained unimplemented, and B0
selected no identity provider, source method, endpoint, crawler, index, cache, or
persistence architecture.

At B0's frozen authority point, runtime authority remained exactly eleven
method/path operations, public schema `3c.3`, deterministic mock default, optional
OpenAI limited to competitor-summary generation, deterministic provider-
independent analyzers, and accepted evidence limited to normalized current-run
`cmp-*` / `fb-*`. A1 remains one
optional bounded official-source adapter, Steam News expansion remains held
pending human validation, and Manual Intake remains fallback, correction,
private-input, and analyst override. B0 changes no runtime, API, source,
evidence, provider, analyzer, C1, Project Records, D1, privacy, retention,
dependency, configuration, data, or asset boundary.

B0's sole then-next required action was a separately approved bounded identity-
source feasibility review before any runtime approval. The later web-only B3
input and B4 repository formalization fulfill that review gate without changing
B0's historical decision; implementation still requires separate authorization.

#### Phase 6B-B0 material delivery and first-push status

Material commit `7b575e12bfdac4e8d11a0f96d6b000931c6d08a9`
(`docs: formalize game-name-first research boundaries`) has sole parent
`a92d057d966856f1820c148298477e5397299b1b`, tree
`477aa57b6fc4a00bc05a1f85aea9f75ae1dd2232`, and exact nine-Markdown-file /
1,020-insertion / 41-deletion scope. It is a non-merge, docs-only/planning-only
commit. Complete diff, Markdown structure, duplicate-heading, code-fence, table,
relative-link, Mermaid, UTF-8/BOM/EOL/trailing-whitespace, file-mode,
secret/private-path, terminology, API/schema/provider/evidence, stale-authority,
approved-scope, staged-tree, cached-diff, and `git diff --check` verification
passed. Runtime, frontend, browser, and source-call gates were omitted—not passed
because this was a pure Markdown planning slice; no runtime, browser, provider, or
live source call occurred.

The material commit was fast-forward merged into local `main` and first-pushed as
`a92d057..7b575e1`. Local `main`, local `origin/main`, direct-remote, GitHub
commit/compare, and key-file read-back aligned to the material commit. The
feature branch remains local-only and absent from the remote. The fixed
`v0.8-evidence-to-decision` annotated-tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` and peeled commit
`e9479b22df34756aa5e90702290fbe61b3efd5bb` remain unchanged; no pull request,
tag, or GitHub Release action occurred.

This delivery changes no runtime, source, API, provider, analyzer, evidence,
persistence, C1, Project Records, D1, privacy, or retention boundary. The current
surface remains exactly eleven operations with schema `3c.3`, deterministic mock
default, optional OpenAI competitor-summary only, deterministic analyzers, and
normalized current-run `cmp-*` / `fb-*` accepted evidence. The identity-only
future candidate remains unimplemented. At B0 delivery the feasibility stop gate
remained mandatory; the later B3 input and B4 formalization completed that gate
without implementing runtime.

### Phase 6A-A1 — Product Checkpoint Result Closure and Authority Alignment

Phase 6A-A1 remains implemented and technically stable after A1.2. Its current
product checkpoint is **Result B — Mixed / Narrow Convenience Only**, supported
by **Codex-operated real-data product-proxy evidence** at **moderate-high**
confidence. Attempt 3 is the first valid completed six-game comparison and
supersedes the current product-decision authority; it does not erase or combine
the two earlier invalid attempts.

- Attempt 1 remains historical **Result D — Invalid Checkpoint** because the
  pre-A1.2 production response-validation compatibility blockers prevented a
  valid comparison.
- Attempt 2 remains historical **Result D — Invalid Checkpoint** because Codex
  browser tab control failed after **Open source**. It is blocker-discovery
  evidence only.
- Attempt 3 completed the frozen comparison independently: A1 completed **2 of 3
  tasks**; median search actions plus browser/app context switches fell from 10
  to 7, an **exactly 30%** reduction on that frozen workflow metric; and **2 of 3
  matched pairs favored A1** for candidate creation.

The valid result supports a real but limited provenance convenience for bounded
known-AppID tasks, especially source-metadata capture and metadata-only competitor
Candidate creation. It does not earn Result A: source relevance and provenance
strength were inconsistent, one A1 task did not complete, and no human user
performed or scored the study. It therefore does not prove human analyst
productivity, general research-time reduction, product-market fit, reliable
source quality across games, or broad automated research.

The product decision is to **retain the current Steam News implementation as-is**
as one optional bounded official-source adapter and Manual Intake provenance
helper, while **holding Steam News expansion pending human validation**. Human
validation is required before increased News count, pagination, source ranking,
source persistence, additional Steam News-specific workflow, automatic
extraction, promotion to a primary workflow, stronger human-efficiency claims,
or another Steam source family. That gate does not block broader product
north-star planning and does not approve Reviews, Store HTML, a crawler,
SteamKit, SteamDB, another connector, or a generic HTTP framework.

The primary product direction is game-name-first:

```text
game name
-> confirmed canonical game identity
-> bounded automated source acquisition
-> reviewable structured fact proposals
-> accepted evidence
-> analysis
-> decision-ready output
```

A1 is only one optional bounded official-source adapter inside that direction.
Manual Intake remains necessary as fallback, correction, private-input, and
analyst-override capability; it is not the final primary happy path.

This A1 closure selected **Phase 6B-B0 — Game-Name-First Product North Star and
Autonomous Research Boundary Planning** as the next product-decision review. B0
is now approved and formalized by the current planning authority above, without
choosing an identity provider, Steam search method, endpoint, crawler, runtime
extraction, persistence model, or schema change. The transition from historical
A1 recommendation to current B0 planning does not alter A1's result or runtime.

#### Material delivery and first-push status

The non-merge material commit is
`45cb9a70b925383acea7310cb2e50f4ab8e976d8` (`docs: record Phase 6A-A1
product checkpoint result`), with sole parent
`dac9e9232e1eaa8c15e0549bfc4cfaa09533fd25` and tree
`8eee07b28ffa2eab68609a90ddc87707ebee3304`. Its exact approved scope is seven
Markdown files, 198 insertions, and 37 deletions. Markdown structure, encoding,
links, tables, authority wording, boundaries, privacy paths, staged scope, and
`git diff --check` passed; runtime gates were omitted—not passed—because this is
a pure Markdown closure. The commit was fast-forward merged into the primary
local `main` and first-pushed as `dac9e923..45cb9a7`; local Git, direct-remote,
and GitHub commit, compare, and file read-back aligned to that material.

No runtime, API operation, schema, provider, analyzer, accepted-evidence,
persistence, privacy, retention, dependency, configuration, data, or asset
surface changed. Exactly eleven method/path operations and public schema `3c.3`
remain current. The feature branch remains local-only and absent from the remote;
the fixed `v0.8-evidence-to-decision` tag still resolves to annotated-tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52` and peeled commit
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. No pull request, tag, or GitHub
Release action occurred. At that closure point, Phase 6B-B0 was unapproved and
unstarted; the current B0 planning authority is recorded above.

### Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP implementation status

Phase 6A-A1 is the approved bounded `vertical runtime / experimental source
intake` slice prepared from exact pushed `main` baseline and sole parent
`92835faab1010475d818c7674b9a8fd5093f689f`. Its non-merge material commit is
`9046e4c515cca1b0cb7653c8335c1121b4b7baba` (`feat: add bounded Steam news
candidate intake`) with tree `46ec5e4e16c3662e6f9c7ad65c0c1e4016ace464`.
Its exact material scope is 28 files, 3,718 insertions, and 133 deletions. It was
fast-forward merged and first-pushed to `main`.

- Backend: adds only `POST /api/source-candidates/steam-news/fetch`, the sole
  eleventh method/path operation, and one dedicated source module over `httpx`.
  Input is strict 1–5 unique uint32 AppIDs with no extra/query fields. Each AppID
  uses only fixed public keyless
  `GET https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/` with ordered
  `appid`, `count=5`, and `maxlength=1200` parameters.
- Network safety: redirects, retries, auth, cookies, environment proxy trust,
  pagination, discovery, candidate-URL following, and arbitrary hosts/paths are
  absent. Per-AppID time, overall time, concurrency, response bytes, MIME,
  UTF-8/JSON/schema, field sizes/types, Unicode, timestamps, tags, URLs, and
  response AppID are bounded or validated fail-closed.
- Data safety: raw response bodies, headers, author, feed type, and unexpected
  fields are discarded. Output contains only fixed safe candidate fields, uses
  one response-local timestamp and ordinal ID scheme, and returns safe
  success/partial/empty/all-failed envelopes with `Cache-Control: no-store`.
- React: Manual Intake owns an explicit AppID form, race/cancellation-safe fetch,
  deterministic grouped Source Candidate cards, Candidate/Deferred/Excluded
  review, plain-text untrusted-content rendering, explicit source open/copy, and
  metadata-only unapproved competitor Candidate draft creation. Source content is
  never copied into evidence-bearing fields or analyst notes.
- Lifecycle: source results are process-memory-only; successful/partial/empty
  responses replace atomically, while invalid/failed/cancelled/stale/all-failed
  attempts preserve prior results. Successful draft Restore, Reset, and unmount
  clear sources. Ordinary edits, draft Save/Clear, mode changes, Custom handoff,
  and Custom run preserve mounted source state. C1 serialization excludes it.
- Boundaries: accepted evidence remains normalized current-run `cmp-*` / `fb-*`.
  Schema `3c.3`, reports/exports, mock default, optional OpenAI competitor-summary
  scope, deterministic analyzers, C1, Project Records, D1, decision brief,
  privacy, and retention do not expand.
- Automated verification makes zero live Steam requests and uses injected fake
  clients/transports. Official Steam authentication, ISteamNews, Web API Terms,
  and Reviews documentation was re-checked on 2026-07-26. One bounded authorized
  public-response reconnaissance confirmed the expected News envelope and fields;
  its raw body was not retained, logged, or committed; the live request was not
  repeated during browser acceptance.
- Pre-merge branch verification passed Ruff format over 114 files, Ruff lint,
  mypy over 41 source files, 185 focused backend tests, and the
  445-test full Python suite with two known warnings. Frontend verification
  passed typecheck, 50 focused tests across four files, the canonical
  default-parallel 29-file / 548-test suite, and
  the 600-module production build without a worker cap, retries, or configuration
  changes. Post-merge clean `main` independently passed Ruff format/lint, mypy over
  41 files, 445 pytest tests with one known warning, frontend typecheck, the same
  default-parallel 29-file / 548-test suite, and the same 600-module build.
- Connected Chrome acceptance used the injected fake upstream on backend port
  `8011` and frontend port `4173`. It passed strict/partial/empty/all-failed and
  cancellation flows; untrusted plain-text rendering; review, mapping, C1,
  handoff, normalized run, report/JSON/brief, Project Records, and D1 boundaries;
  exact 320/390/640 CSS-pixel reflow; clean console; and expected local network
  behavior. Real Chrome page zoom was set to 200% by the user and visibly
  confirmed in the browser UI; the coding agent then passed in-page reflow,
  clipping, interaction, keyboard, focus-return, dialog, console, and network
  acceptance under that user-established state. Chrome reported one completed
  3,308-byte decision-brief download; the native Save As dialog and native file
  picker were not exercised.
- The product proxy required zero copy/paste and zero page switches from fetched
  candidate to metadata-only competitor draft, but still required analyst entry
  of five evidence-bearing competitor fields plus an independent feedback row
  before the existing normalization/run path. Candidate facts still require an
  explicit source open or URL copy for validation. The browser fixture was
  synthetic and promotional by design, so this is continuation evidence rather
  than real-user validation or proof of reduced research burden.

This implementation review is not legal advice. Official documentation and terms must be re-checked again before any later connector expansion.

A1 closes as an experiment at a product checkpoint. An HTTP 200 or attractive
panel is not product success: the operator walkthrough must show fewer real
provenance-gathering steps before any next slice is considered. Phase 6A-A2,
Steam Reviews, crawlers, SteamKit, SteamDB, additional endpoints, source
persistence, and every broader acquisition expansion remain unapproved. The
feature branch remains local-only; no pull request, tag, or GitHub Release action
is part of this slice.

### Phase 6A-A1.2 — Bounded Steam News Response Validation Compatibility Hardening pushed status

Phase 6A-A1.2 is complete at material implementation
`e23a39931096f17a984faf973254c93baede7d6f` (`fix: harden Steam news response
compatibility`). The non-merge commit has sole parent and exact starting pushed
baseline `a9505cb50f65fdf839463464b4c309ec715fc6a7`, tree
`2cb38d8cbf68a677b3f235f53ad91188f5c52624`, and exact 16-file scope with 716
insertions and 96 deletions. It was fast-forward merged into clean primary
`main` and first-pushed as `a9505cb..e23a399  main -> main`; native remote and
GitHub commit/file read-back aligned to the implementation.

This `runtime compatibility hardening / regression closure` changes no user
story. The local API remains exactly eleven method/path operations, and the fixed
upstream request remains `count=5` / `maxlength=1200` with the existing
response-byte, transport, MIME, UTF-8, JSON, URL, timing, concurrency, no-retry,
no-auth, no-cookie, no-proxy, and no-pagination boundaries.

- Matching excerpts are normalized and fully safety-validated to an internal
  receive ceiling of 2,048 Unicode scalars / 8,192 UTF-8 bytes before
  deterministic projection to the longest exact prefix within the unchanged
  public 1,200-scalar / 4,800-byte cap. Unsafe content beyond the projection
  boundary still fails closed, and projection adds no ellipsis or other content.
- Every item still requires an exact valid uint32 `appid`. A valid mismatched item
  is omitted immediately without mapping or reading its other fields. Matching
  candidates preserve original response ordinals; duplicate GID validation is
  limited to returned matching candidates.
- At least one valid matching candidate can return with one aggregate count-only
  `source_partial` warning for mismatched omissions and excerpt projection.
  Nonempty all-mismatch responses and every other invalid matching response remain
  `source_response_invalid`; valid empty behavior remains `source_empty`.
- React accepts strictly increasing candidate-ordinal gaps through its existing
  warning, review, source action, and metadata-only draft workflow. No panel,
  action, layout, or lifecycle was added.
- Source Candidates remain process-memory-only non-evidence. Public schema `3c.3`,
  reports/exports, normalized `cmp-*` / `fb-*` evidence, providers, analyzers, C1,
  Project Records, D1, decision brief, persistence, privacy, and retention remain
  unchanged.

Focused verification passed 107 backend tests with one known warning and four
frontend files / 54 tests. Full verification passed Ruff format over 114 files,
Ruff lint, mypy over 41 source files, 467 pytest tests with one known warning,
frontend typecheck, the canonical default-parallel 29-file / 552-test Vitest
suite, the 600-module production build with the existing chunk-size advisory,
and complete diff/EOL/BOM/static checks.

Bounded production verification used exactly one product fetch for AppID 548430
and one for AppID 1091500 through backend port `8011` and frontend port `5173`,
with no retry. AppID 548430 returned HTTP 200, five candidates with ordinals 1–5,
four projected excerpts, zero omissions, and one count-only `source_partial`
warning. AppID 1091500 returned HTTP 200, three matching candidates with original
ordinals 2/4/5, two omissions, zero projected excerpts, and one count-only
`source_partial` warning. The UI rendered both warning/candidate results; the
second flow passed review-state change and metadata-only draft creation with only
source label/URL/type filled. The console was clean, exactly two distinct product
responses were observed, no raw response or full source content was retained or
reported, the test tab closed, ports were released, and temporary logs were
removed.

The fixed `v0.8-evidence-to-decision` tag object remains
`a31416ecc23af36a00400ca8157bc08d4630fc52` with peeled target
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. The feature branch remains local-only;
no pull request, tag, or GitHub Release action occurred.

At A1.2 closure, historical Attempt 1 remained **Result D — Invalid
Checkpoint** because the pre-A1.2 response-validation blockers had prevented a
valid comparison. A1.2 addressed runtime readiness only and did not itself prove
or disprove product value. Historical Attempt 2 later remained **Result D —
Invalid Checkpoint** because browser tab control failed after **Open source**.
Those blocker-discovery results remain separate; the valid Attempt 3 Result B
above now supersedes current product-decision authority. The edge/low-yield
failure remains a material product limitation. Steam Reviews, crawlers, SteamKit,
SteamDB, pagination, additional endpoints, source persistence, and every adjacent
acquisition implementation remain unapproved.

This compact pushed-status correction changes only this handoff and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA is resolved
from GitHub after the second push rather than recorded recursively here.

### Historical Phase 6A-A0 — External Source Acquisition Direction and Official Steam News Pilot Contract Planning pushed material status

Phase 6A-A0 is complete as the approved `docs-only / planning-only /
decision-only` slice. Its exact starting pushed baseline and sole material parent
is `d5b137aa3bb68772d1b98b75038f18ff4d96db4a` (`docs: record Phase 5F-F1 push
status`). The non-merge material commit is
`1ec0045a6482f692c9b7fa261dec44eded9ea8e1` (`docs: plan bounded official Steam
news source pilot`) with tree `02ad00ec9bf4fc39489358ba24de12cc578d7943`.
Its exact scope is four Markdown files, 884 insertions, and 23 deletions: the new
planning contract, `docs/source_intake_planning_index.md`, this handoff, and
`docs/history/milestone_history.md`.

- Decision: **Conditional Go** for controlled external source acquisition.
  Official public Steam News is selected only as the first future pilot candidate.
- Phase 6A-A1 — Bounded Official Steam News Candidate Intake MVP remains proposed
  only, unapproved, and unstarted. A0 approves no runtime or network call.
- The official Steam authentication, ISteamNews, Web API Terms, and Reviews pages
  were re-checked. The current public keyless method remains distinct from the
  authenticated publisher-key method; Reviews remain behind a separate UGC gate.
  This is not legal advice, and official sources must be re-checked before runtime
  implementation.
- Complete and staged diff/scope, headings, internal links, Markdown tables, code
  fences, UTF-8 without BOM, LF/final LF, trailing whitespace, secret/private-path
  patterns, targeted authority wording, file modes, and `git diff --check` were
  verified. Staged, commit, and fast-forward merge trees all matched
  `02ad00ec9bf4fc39489358ba24de12cc578d7943`.
- Local `main` fast-forwarded without a merge commit; the first push advanced
  remote `main` from the exact baseline to the material commit. Native Git direct
  remote read-back and GitHub commit/file read-back agreed with that material.
- Exactly ten API operations, public schema `3c.3`, mock-default and optional
  OpenAI competitor-summary-only behavior, deterministic analyzers, normalized
  current-run `cmp-*` / `fb-*` evidence, C1, Project Records, D1, reports/exports,
  the decision brief, privacy, retention, dependencies, configuration, data, and
  assets remain unchanged.
- No connector, Steam request, Steam API client, eleventh operation, Reviews,
  crawler, SteamKit, automatic mapping, evidence change, schema change, provider
  change, persistence expansion, remote feature branch, pull request, tag, or
  GitHub Release action was created. Fixed tag `v0.8-evidence-to-decision`
  remains unchanged.
- This compact correction is limited to this handoff and milestone history. Its
  own pushed-status SHA is resolved after the second push rather than recursively
  self-recorded.
- The planning authority is
  [docs/external_source_acquisition_steam_news_pilot_planning.md](docs/external_source_acquisition_steam_news_pilot_planning.md).

Runtime verification omitted as not applicable to a pure Markdown planning slice.

### Phase 5F-F1 — Current-Response Analyst Decision Brief Download MVP pushed status

Phase 5F-F1 is complete at implementation
`6194ce3399e34d6fb06b813bdc700fd4ee68aca9` (`feat: add analyst decision brief
download`). The approved `frontend-only runtime` non-merge commit has sole parent
and exact starting pushed baseline
`9bc2bd425c0db92176d0f0d984c0ec3dbbb2ab29` (`docs: record Phase 5F-F0 push
status`), tree `d7695a32ca7f82eb29fb187fe7a691314d28218b`, and exact primary scope of
12 files with 1,713 insertions and 66 deletions. It was fast-forward merged into
local `main` and first-pushed successfully on 2026-07-26. Local `main`, local
`origin/main`, direct remote `main`, GitHub commit read-back, and GitHub `main`
file read-back all resolved to the implementation commit and content.

- The feature branch `codex/phase-5f-f1-analyst-decision-brief-download` remains
  local-only and unpushed. No pull request, tag, GitHub Release, force push, or
  merge commit was created; fixed annotated tag `v0.8-evidence-to-decision` and
  its Release were unchanged.

- `CompletedResultPanel` remains the sole owner of the mounted completed response,
  live shortlist, decision triage, disclosure, response-identity binding, capture,
  and fixed `analyst-decision-brief.md` download. The artifact contract is
  `decision_brief_v1`, Markdown only, `text/markdown;charset=utf-8`, explicit
  current-response action only, zero request, and zero application persistence.
- New pure module `frontend/src/analystDecisionBrief.ts` validates all response,
  metadata, canonical decision-key, note, and referenced-evidence invariants;
  creates one deep immutable confirmation-time capture; and formats deterministic
  UTF-8/LF Markdown with the fixed H1 and eight fixed H2 sections. Dynamic content
  remains plain text rather than Markdown or HTML structure.
- The disclosure is shown on every attempt and explains supplied/generated
  content, normalized referenced evidence, external-file lifecycle, plaintext/no
  TTL/no secure-erase limits, exclusions, and bounded-evidence trust limits.
  Cancel, Escape, validation failure, and formatter/download failure create no
  partial artifact and return or move focus safely.
- Existing analysis Markdown, public JSON schema `3c.3`, six result tabs, D1
  optional private continuity, metadata-only save, and read-only historical
  Project Records remain independent and unchanged. Project Records provides no
  decision-brief action or export.
- Branch verification passed frontend typecheck; focused default-parallel 3-file /
  88-test Vitest in 132.54 seconds; canonical default-parallel 26-file / 504-test
  Vitest in 401.08 seconds; a 597-module production build; Ruff format and lint;
  mypy over 39 source files; and 360 pytest tests with one known Starlette
  deprecation warning.
- Post-merge verification on the identical implementation tree passed Ruff format
  and lint, mypy over 39 source files, 360 pytest tests in 111.29 seconds,
  frontend typecheck, canonical default-parallel 26-file / 504-test Vitest in
  388.42 seconds, and the 597-module production build in 4.60 seconds. Neither
  verification used a worker cap, retries, skips, or configuration changes.
- Static acceptance confirmed exactly ten FastAPI method/path operations, no
  backend/API/schema/provider/analyzer/evidence/storage/dependency/config/data or
  asset diff, no new storage key, no formatter network/DOM/storage/clock/random
  path, fixed filename/MIME, UTF-8 without BOM, LF, final LF, and clean
  `git diff --check`.
- Connected Chrome acceptance used FastAPI `127.0.0.1:8011` and Vite
  `127.0.0.1:5173` with checked-in competitor and feedback fixtures. It covered
  fresh Custom upload/preview/mock run, three-family mixed triage, empty,
  whitespace-only, multiline, Unicode/emoji and exact 500-unit note scenarios;
  disclosure on every attempt; Cancel/Escape/focus return; controlled failure;
  one Blob/click/revoke; deterministic artifact content; existing Markdown/JSON
  isolation; zero brief network, storage, IndexedDB, URL, or history mutation;
  metadata-only and D1 saves; Project Records/historical exclusion; failed and
  successful reruns; reset; and confirmed Manual Intake and saved-context
  handoffs. Native Save As and the native Windows file picker were not exercised.
- Deterministic reflow passed at actual 320, 390, and 640 CSS-pixel widths with
  equal document/body client and scroll widths, no page horizontal overflow,
  clipped content, overlap, or function loss, including dialog, controls, error,
  long-note, and source-URL checks.
- Real Chrome page zoom was set to 200% by the user and visibly confirmed in the
  browser UI. The coding agent then completed disclosure, focus trap/return,
  Escape, controlled error, content wrapping, horizontal-overflow, successful
  download, console, and network acceptance under that user-established zoom
  state. The successful attempt produced exactly one
  `analyst-decision-brief.md` browser event and one 6,846-byte Markdown Blob with
  the exact MIME, fixed eight-section order, `decision_brief_v1`, Unicode note,
  whitespace-only note, and completed download; console errors/warnings and brief
  network requests were zero. The coding agent did not change or restore zoom.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own pushed-status SHA is resolved from
  GitHub after the second push and is not recorded recursively here.

### Phase 5F-F0 — Current-Response Analyst Decision Brief Handoff Contract Planning pushed status

Phase 5F-F0 planning is complete at material implementation
`ba891458bce10d37e2ac26a47a618cacfcf04240` (`docs: plan analyst decision brief
handoff`). The `docs-only / planning-only` non-merge commit has sole parent and
exact starting pushed baseline
`2d3bd3a61b30e2f64c0dbe2652a67ea188945e5d` (`docs: sync v0.8 Release
authority`), tree `a6416319f92551875bf9aed6a5d6e2a405674e53`, and exact primary scope
`PROJECT_HANDOFF.md` plus new
`docs/analyst_decision_brief_handoff_planning.md` with 1,050 insertions and no
deletions. It was fast-forward merged into local `main` and first-pushed
successfully on 2026-07-26.

- The planning contract selected the current-response-only Analyst Decision
  Brief contract implemented by F1: `decision_brief_v1`, Markdown only, fixed
  filename `analyst-decision-brief.md`, exact
  `text/markdown;charset=utf-8`, explicit user action, zero request, and zero
  application persistence.
- `CompletedResultPanel` is the F1 action owner. Existing analysis Markdown/JSON,
  D1 optional private continuity, and the read-only historical Project Records
  view remain separate contracts.
- The approved planning tree passed complete diff and scope review; Markdown
  heading, fence, table, and relative-link checks; UTF-8 without BOM, LF, final-LF,
  trailing-whitespace, mode, secret, machine-path, exact-identifier, and
  `git diff --check` verification. Runtime gates were omitted — not passed because
  the slice changed only Markdown planning authority.
- At the F0 milestone, runtime and product behavior were unchanged. The API
  remained exactly ten method/path operations; public schema `3c.3`, storage,
  provider, analyzers, accepted evidence, privacy, retention, existing
  reports/exports, dependencies, configuration, data, and assets were unchanged.
- The later F1 runtime delivery is recorded above. F0 itself created no remote
  feature-branch push, pull request, tag, or GitHub Release action.
- This compact pushed-status correction changed only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own pushed-status SHA is resolved from
  GitHub after the second push and is not recorded recursively here.

### v0.8 Evidence-to-Decision Release publication and authority sync

Phase 5E-E4 remains complete at material implementation and fixed Release target
`e9479b22df34756aa5e90702290fbe61b3efd5bb`
(`docs: prepare v0.8 evidence-to-decision release`). The non-merge commit has
sole parent `cf4c6b525c78855b1cbec43928d545834b53ecbe`, tree
`935706eca496966b4a6493bab954499afa7806c3`, and exact primary scope
`PROJECT_HANDOFF.md` plus new
`docs/v0_8_evidence_to_decision_release_preparation.md` with 499 insertions and
no deletions. The later E4 pushed-status commit is
`4705ec6ee9429193581a3c01b43779a7b6805055` (`docs: record Phase 5E-E4 push
status`).

- Separately authorized Release follow-through created annotated tag
  `v0.8-evidence-to-decision`, tag object
  `a31416ecc23af36a00400ca8157bc08d4630fc52`, with peeled target exactly
  `e9479b22df34756aa5e90702290fbe61b3efd5bb`. The tag remains on the material
  commit while later documentation advances `main`.
- The published GitHub Release is
  [`v0.8 — Evidence-to-Decision Workflow`](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.8-evidence-to-decision),
  Release ID `359781791`, latest, non-draft, and non-prerelease, published at
  `2026-07-25T14:55:49Z`. Live edit-form read-back matched the canonical 5,460-
  character body exactly and reported `draft=false`, `prerelease=false`, and
  `make_latest=true`; the live Release page linked the tag and material commit.
- E4 exact-target acceptance remains the Release-quality evidence: worktree
  authority; Ruff format/lint, mypy, and 360/360 pytest tests; frontend
  typecheck, default-parallel 25-file / 478-test Vitest, and 596-module build;
  exact ten-operation/runtime boundaries; CLI, Streamlit, FastAPI/React service
  smoke; the decision-continuity trust path; 320/390/640 CSS-pixel reflow;
  reviewer-asset integrity/privacy; a 6:35 seven-beat dry run; and in-page
  acceptance under user-set and visibly confirmed real Chrome 200% zoom.
- The v0.7 annotated tag object
  `3f3cd510e66b5e23a8dc4311a8b10eee55d319d9` and peeled target
  `708caad3a40cf64ba0ba70d930e79aa153af55f2` remain fixed historical authority.
- This compact post-Release authority sync starts from pushed `main`
  `4705ec6ee9429193581a3c01b43779a7b6805055` and changes only current Markdown
  authority. Its own authority-sync SHA and the resulting current pushed `main`
  are intentionally resolved after commit and second push rather than recorded
  recursively inside the commit; neither changes the fixed Release target.
- No runtime, API, schema, provider, analyzer, evidence, storage, privacy,
  retention, report/export, dependency, configuration, or asset behavior
  changes. No pull request or remote feature branch is created. The feature
  branch remains local-only and unpushed, and the exact named preservation stash
  remains intentionally retained as a local recovery artifact.
- The canonical preparation, published Release notes, exclusions, target rule,
  acceptance record, and verified live Release facts are in
  [docs/v0_8_evidence_to_decision_release_preparation.md](docs/v0_8_evidence_to_decision_release_preparation.md).

### Maintenance — Browser Verification Current Authority Alignment pushed status

Maintenance — Browser Verification Current Authority Alignment is complete at
implementation `8a18297a054f6fe6e7f440a4ab861d4d866514a1` (`docs: align
browser verification authority`). The `docs-only authority / contract correction`
non-merge commit has sole parent and starting pushed baseline
`e4916af2bf6beb97ffe8cfd495df5457aed3258b`, changes exactly
`PROJECT_HANDOFF.md` with 6 insertions and 2 deletions, was fast-forward merged
into local `main`, and was first-pushed successfully on 2026-07-25.

- The current Handoff now matches the current AGENTS policy: real Chrome `200%`
  is a conditional real-browser acceptance requirement. Agent-automated
  verification is allowed only when automation can both set and authoritatively
  observe exact `200%`; otherwise the coding agent must pause for the user to
  set `200%` only on the approved test page, wait for explicit confirmation, and
  only then continue in-page acceptance. The `640 px` proxy and
  `devicePixelRatio` remain supporting evidence, not sole proof.
- The earlier Browser Zoom Governance pushed-status wording remains accurate
  historical evidence, and the Phase 5A-A4 result that real Chrome `200%` was not
  independently verified remains unchanged.
- No runtime, test, dependency, configuration, or product-behavior change
  occurred. The API remains exactly ten operations, public schema `3c.3` remains
  current, and provider, analyzers, evidence, storage, privacy, and retention
  boundaries are unchanged. Runtime and browser gates were omitted — not passed.
  `AGENTS.md` and `.codex/environments/environment.toml` are unchanged. The
  separate Environment Automatic Setup correction remains unapproved,
  unimplemented, and unstarted.
- No `gh`, Computer Use, pull request, remote feature-branch push, tag, GitHub
  Release action, Release-version selection, or adjacent-slice approval occurred.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own pushed status SHA is resolved from
  GitHub and is not recorded recursively here.

### Maintenance — Codex Execution and User-Assisted Browser Verification Governance pushed status

Maintenance — Codex Execution and User-Assisted Browser Verification Governance
is complete at implementation
`4ccfbe77dbebb80850d062ec6698127c73b22c77` (`docs: govern Codex execution
and browser verification`). The `governance / docs-only` non-merge commit has sole
parent and starting pushed baseline
`917cd14dba2541c524dd0e164ae230f61e604d74`, changed exactly `AGENTS.md` with
165 insertions and 28 deletions, was fast-forward merged into local `main`, and
was first-pushed successfully on 2026-07-25.

- Coding agents are prohibited from every `gh` command and must not ask the user
  to refresh sandbox `gh` authentication. Native Git owns repository Git objects,
  refs, ancestry, merge, push, and separately authorized annotated-tag authority;
  the available GitHub connector is preferred for the read-only platform state
  it supports. Computer Use is neither guaranteed nor authorized by default and
  may operate GitHub only when a specific platform action is available and
  explicitly authorized; unmet login, MFA, or permission requirements stop the
  action. Git writes, pull requests, tags, and each Release read-back, create,
  draft, edit, and publish action remain independent explicit authorization
  boundaries.
- Ordinary Codex Python execution must directly use the current-worktree
  `.venv\Scripts\python.exe` from the repository root, after verifying the
  interpreter, editable metadata and `direct_url.json`, package imports, and
  import roots all belong to that worktree. Bare or system Python, another
  worktree environment, manual virtual-environment creation, `pip install`, and
  other manual recovery are prohibited. Automatic Setup is a separate
  execution-affecting tracked-config surface.
- A mandatory real Chrome `200%` gate first checks whether automation can both
  set and authoritatively observe the exact value. If either capability is
  unavailable, the agent must pause, ask the user to set and visibly confirm
  `200%` only on the approved test page, and wait for the explicit reply before
  in-page acceptance. User-set zoom and agent-performed in-page checks are
  reported separately. `devicePixelRatio`, CSS viewport measurements, and the
  `640 px` proxy are supporting evidence only. Existing windows, unrelated tabs,
  private browser state, and the user-established zoom state remain protected.
- The read-only Environment audit kept
  `.codex/environments/environment.toml` byte-for-byte unchanged at Git blob
  `f62e84a8293e2ef732c240c5c8be03d21fa1462d` and SHA-256
  `ac0a9a2801d4b6ede79cc5f34f0ea5f212d282c1d4276e8752da87da85a5a378`.
  Python quality, Streamlit, and FastAPI Actions already invoke the worktree-local
  interpreter, while automatic Setup still contains a bare-Python bootstrap and
  dependency installation. A separate execution-affecting Environment config
  correction is recommended but was not approved, implemented, or started; it
  did not block this `AGENTS.md`-only governance slice.
- No runtime, test, dependency, configuration, or product-behavior change
  occurred. The API remains exactly ten operations, public schema `3c.3` remains
  current, and provider, analyzers, evidence, storage, privacy, and retention
  boundaries are unchanged. Runtime and browser gates were omitted — not passed.
  No Computer Use, `gh`, pull request, tag, GitHub Release action, Release-version
  selection, or adjacent-slice approval occurred.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own pushed status SHA is resolved from
  GitHub and is not recorded recursively here.

### Phase 5E-E1 — Current React Reviewer Story and Asset Refresh pushed status

Phase 5E-E1 is complete at implementation
`4da8ddd3daec273fbd166e264d2e3e771550f5f9` (`docs: refresh current React
reviewer story and asset`). The `docs-and-assets-only / release-readiness`
non-merge commit has sole parent and starting pushed baseline
`f68fa859b73b78ef082e2e68fbbe2f2606c24a98`, changes exactly `README.md`,
`docs/demo_walkthrough.md`, `docs/project-positioning.md`,
`docs/decision_continuity_planning.md`, `docs/post_v0_7_product_checkpoint.md`,
and `docs/assets/current/react-structured-review-decision-workflow.png`, was
fast-forward merged into local `main`, and was first-pushed successfully on
2026-07-25.

- The one new current React asset is a direct 1920 × 1440 Chrome content
  viewport capture at a natural scroll position, with SHA-256
  `801d8213c3498f0c607333166a48dad2c5c625ae44e598accb198fe620998264`.
  Its claim is limited to current Structured Review and analyst decision
  workflow evidence; it is not a complete four-mode workspace view. The shell
  and active Custom Analysis workflow were verified separately in browser
  acceptance.
- Existing `docs/assets/streamlit-demo.png`,
  `docs/assets/react-workspace.png`, and
  `docs/assets/releases/v0.7/react-manual-intake-workspace.png` are unchanged.
  Streamlit remains the current credential-free reference, v0.6 is historical
  comparison, and the fixed v0.7 asset is historical Release evidence.
- The core walkthrough is compressed from 19 steps to seven beats across
  bounded analyst intake, explicit human mapping, backend-owned normalization
  and evidence, Structured Review, live shortlist and decision triage, opt-in
  immutable continuity, and explicit read-only historical inspection. The
  timed dry run completed in 5:14, and the product-first 60-second pitch is
  approximately 166 English words. D0 is explicitly qualified as its
  completion-time state, and E0's local/uncommitted statement is explicitly
  limited to implementation-review time.
- Browser acceptance passed the four-mode shell, active Custom workflow, fresh
  Preview, deterministic mock Run, active Review, one exact normalized
  evidence inspector, shortlist-to-source and matching Back focus, preserved
  dispositions/note and URL/history, expected network, clean console,
  keyboard/focus, and 320/390/640 reflow. The user set and visibly confirmed
  real Chrome 200%; Codex completed the required in-page acceptance under that
  user-established zoom state.
- The exact implementation tree passed Ruff format over 107 files, Ruff lint,
  mypy over 39 source files, 355 pytest tests, frontend typecheck, the canonical
  25-file / 478-test Vitest suite, and the Vite build with only the existing
  non-blocking chunk-size advisory. PNG integrity, privacy, links, Markdown,
  UTF-8/LF, and Git checks passed. These results were inherited through Git
  delivery because staged, committed, merged, and first-pushed trees remained
  byte-for-byte identical.
- Runtime, frontend behavior, API, public schema `3c.3`, storage, provider,
  analyzers, evidence, privacy, retention, reports, exports, and downloads are
  unchanged. No dependency, interpreter, test, CSS, runtime, or configuration
  change occurred.
- No `gh` command was used; only native Git and the available GitHub connector
  established authority and delivery read-back. Python use remained limited to
  the existing E1 worktree-local `.venv`, with editable metadata and imports
  resolving to that worktree. No pull request, remote feature-branch push, tag,
  GitHub Release, Release-version selection, or adjacent slice approval
  occurred.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 5E-E0 — Post-v0.7 Product Checkpoint and Next Release Decision pushed status

Phase 5E-E0 is complete at implementation
`e9be0657f779151354913e9888bc83c1a9d35f70` (`docs: add post-v0.7 product
checkpoint`). The `docs-only / review-only / decision-only` non-merge commit has
sole parent and verified pushed baseline
`e2c28d30848bb791a65de04d90c7a00ef51a5b14`, changes exactly
`PROJECT_HANDOFF.md` and `docs/post_v0_7_product_checkpoint.md` with 551
insertions, was fast-forward merged into local `main`, and was first-pushed
successfully on 2026-07-25.

- The checkpoint compares fixed v0.7 peeled target
  `708caad3a40cf64ba0ba70d930e79aa153af55f2` with the pre-E0 pushed `main`
  baseline, a 92-commit post-v0.7 delta. E0 adds one docs-only decision commit
  without moving the fixed tag or changing runtime behavior.
- It selects **Complete one bounded release-readiness correction first**
  (Outcome 2) and Candidate D only. The primary analyst job is complete within
  the bounded product contract; no blocking Manual Intake, Structured Review,
  or historical-context runtime friction was found.
- Screenshot decision: **Screenshot refresh should be the next release-readiness
  slice**. Existing Streamlit and v0.6 assets remain accurate for their stated
  roles, while the fixed v0.7 image remains historical Release evidence.
- Streamlit decision: **Retain unchanged through the next Release**.
- The unique proposed next slice is **Phase 5E-E1 — Current React Reviewer Story
  and Asset Refresh**, `docs-and-assets-only / release-readiness`. It remains a
  proposal only and is not approved, implemented, or delivered by E0.
- Runtime, frontend, backend, tests, dependencies, configuration, API, public
  schema `3c.3`, private storage versions, provider, analyzers, evidence,
  privacy, retention, reports, exports, and downloads are unchanged. Exactly ten
  operations, metadata-only default save, one optional immutable private
  decision projection, one explicit sensitive read, and one C1 browser draft
  remain the stable boundary. E0 created or modified no screenshot or asset.
- Proportional Markdown/static verification passed. Ruff, mypy, pytest, frontend
  typecheck, Vitest, build, browser acceptance, real Chrome 200%, native picker,
  downloads, and Save As were omitted—not passed.
- Git and GitHub read-back confirmed the exact implementation SHA, title,
  sole-parent ancestry, two-file scope, fast-forward merge, and first push. The
  feature branch remains local-only and unpushed; no pull request, tag, or
  GitHub Release action occurred, no Release version was selected, and no
  adjacent implementation was approved or started.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 5B-B7 — Structured Review Shortlist-to-Origin Focus Continuity pushed status

Phase 5B-B7 is complete at implementation
`a8f0a73b3b7a80a56a66d653269db1329dc1a167` (`feat: add Structured Review
shortlist source navigation`). The non-merge commit has sole parent and verified
pushed baseline `e96301a5f3fa69c64c1ffe37688848cfae0674f7`, changes exactly eight
approved files with 692 insertions and 54 deletions, and was fast-forward merged
into `main`, post-merge verified, and first-pushed on 2026-07-24.

- Exact implementation scope is `PROJECT_HANDOFF.md`, `README.md`,
  `docs/architecture.md`, `docs/demo_walkthrough.md`,
  `docs/project-positioning.md`, `frontend/src/StructuredResultReview.test.tsx`,
  `frontend/src/StructuredResultReview.tsx`, and
  `frontend/src/styles/result-review.module.css`.
- Each selected opportunity, risk, or recommendation now has a native **Review
  source item** action and each selected source card derives one native **Back to
  shortlist decision** action. Stable family/index identity, semantic headings,
  fail-closed focus verification, and local polite status preserve mixed triage,
  notes, evidence detail, raw views, downloads, and save/capture contracts.
  `CompletedResultPanel` remains the authoritative live shortlist/triage owner;
  `StructuredResultReview` owns only presentation and local focus navigation.
- Post-merge gates passed typecheck; focused 1-file / 36-test and adjacent 2-file /
  44-test Vitest; the default-parallel 25-file / 478-test suite in 332.51 seconds;
  the 596-module build in 4.43 seconds with only the existing chunk-size advisory;
  Ruff format over 70 files; Ruff lint; mypy over 39 source files; 355/355 pytest
  in 72.74 seconds; and Git static/tree-identity checks. No worker cap, pool,
  isolation, file parallelism, retry, or timeout contract changed.
- Browser gates were not repeated after the exact-tree fast-forward; the previously
  completed same-tree browser evidence remains the acceptance record. That record
  covers opportunity/risk/recommendation Jump/Back, mixed dispositions and notes,
  open evidence preservation, native Enter/Space, raw Markdown round trip, zero
  added requests, unchanged storage/IndexedDB and URL/history, clean console, and
  exact 320/390/640 CSS-pixel reflow. Real Chrome 200% zoom, the native Windows
  picker, download completion, and Save As were not independently verified.
- Stable boundaries remain exactly ten local API operations including D1's sole
  run-scoped read, public schema `3c.3`, deterministic mock default, optional
  OpenAI competitor-summary only, deterministic analyzers, normalized current-run
  `cmp-*` / `fb-*` evidence, metadata-only default save, opt-in immutable private
  decision continuity, one C1 local draft, no raw/full datasets, and no full
  report snapshots. Project Records, Manual Intake, backend/API, storage,
  provider, analyzer, evidence, export/download, privacy, and retention behavior
  are unchanged; general history, edit/resave, comparison, replay, connectors,
  and auth remain outside scope.
- GitHub read-back confirmed the exact implementation SHA/title, sole-parent
  ancestry, eight-file scope, and statistics. The feature branch remains
  local-only and unpushed; no pull request, tag, or GitHub Release was created or
  changed, and no adjacent slice was approved or started.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 5A-A9 — Manual Intake Mapping Blocker-to-Field Navigation pushed status

Phase 5A-A9 is complete at implementation
`d22e36fc3838cb21e77aa11445651f5d2f1c4bb4` (`feat: add Manual Intake blocker
field navigation`). The non-merge commit has sole parent and verified pushed
baseline `c0003abea222cea88de9be561b88cc86a60446b4`, changes exactly 12 approved
runtime, test, style, and authority/documentation files with 1,113 insertions
and 22 deletions, and was fast-forward merged into `main`, post-merge verified,
and first-pushed on 2026-07-24.

- Aggregate approved-mapping blockers now re-resolve stable candidate identity,
  current original-array number, Approved state, and the canonical first missing
  field before minimally reconciling filter/find, expanding only the target, and
  focusing its existing field control. Selected-review blockers remain plain
  non-interactive text; stale or unavailable targets fail closed with rollback.
- Post-merge gates passed typecheck; focused 1-file / 12-test and 2-file / 57-test
  Vitest; the default-parallel 25-file / 464-test suite in 398.79 seconds; the
  596-module build; Ruff format over 70 files; Ruff lint; mypy over 39 source
  files; 355/355 pytest with one dependency deprecation warning; and Git static
  checks. No worker cap, retry, timeout, Worker/RPC, or unhandled-error contract
  changed.
- Same-tree connected Chrome evidence remains authoritative for native Enter and
  Space activation, exact 320/390/640 CSS-pixel reflow, focus and rollback,
  unchanged storage/network/URL/history behavior, and a clean page console. Real
  Chrome 200% zoom, the native Windows picker, and Save As were not independently
  verified; browser gates were not repeated after the exact-tree fast-forward.
- Candidate values, review state, sort state, authoritative order, draft/dirty
  state, generated File order, Preview/Run, storage, network, URL/history,
  backend/API, schema, provider, analyzer, evidence, report/export, privacy, and
  retention contracts remain unchanged.
- GitHub read-back confirmed the exact implementation SHA/title, one-commit
  ancestry, and 12-file statistics. The feature branch remains local-only and
  unpushed; no pull request, tag, or GitHub Release was created or changed.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Maintenance — Public Documentation Lifecycle Status Governance pushed status

Maintenance — Public Documentation Lifecycle Status Governance is complete at
implementation `35d50dca619733cc8ebc5a25b22f137a00473c48` (`docs: govern public
documentation lifecycle status`). This governance-only / docs-only
contributor-contract hardening has verified baseline and sole parent
`86c8e70133251ece719d9dadede6961fb4a53036`, is a non-merge commit, changes
exactly `AGENTS.md` in its primary implementation, and was fast-forward merged
and first-pushed successfully.

- Current public and reviewer documents now default to stable capability wording;
  precise transient Git lifecycle state belongs in the handoff, and historical or
  explicitly time-scoped state belongs in the milestone history or equivalent
  record.
- Historical facts remain preserved. Complete Git follow-through now ends with a
  classified public-authority stale audit, and a current contradiction blocks
  complete closure without silently expanding scope.
- The normal compact correction remains exactly `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; the audit creates neither a blanket public
  documentation update nor a routine Project Sources refresh requirement.
- Proportional static verification covered the complete one-file diff, governance
  contract checklist, heading hierarchy, 18 balanced code fences, four resolved
  relative links, strict UTF-8 without BOM, LF/final-LF, trailing whitespace,
  file mode, and `git diff --check`. Runtime gates were intentionally omitted—not
  passed because this is a pure Markdown governance-only slice.
- Runtime, tests, dependencies, configuration, API, schema, provider, analyzer,
  evidence, storage, privacy, retention, and report/export behavior are unchanged.
  The A8 material runtime implementation remains
  `b481774eacf3d2456753adbc718b08c97b4e94e3`.
- Phase 5B-B4 was neither approved nor started. No pull request, tag, or GitHub
  Release action occurred.

This compact status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub in the next session rather than recorded recursively here.

### Phase 5A-A5 — Manual Intake Bounded Candidate Find pushed status

Phase 5A-A5 is complete. Implementation commit
`27b1dc635a981e83181678f5638a09a293bd94ad` (`feat: add Manual Intake bounded
candidate find`) has sole parent `a316077d090d7fd019c1f088f685bb862407bf9a`,
was fast-forward merged into `main`, and was first-pushed successfully.

- The implementation changes 11 files with 986 insertions and 91 deletions.
- React Manual Intake now provides a bounded local find over competitor
  name/source label/source URL/source type and feedback source label/source
  URL/source type/feedback text. Matching is trimmed, case-insensitive substring
  search combined with the review-state filter by AND.
- The visible derivation preserves original arrays, IDs, numbering, order,
  full-array readiness and blockers, and approved-only handoff. Selection,
  focus recovery, Add/batch visibility announcements, collapse continuity, and
  Reset/Restore lifecycle behavior remain explicitly covered.
- The query is process-memory-only, adds zero network requests, does not enter
  the C1 browser draft, and leaves its contract, version, key, retention, and
  dirty calculation unchanged.
- Verification passed Ruff format/check, mypy over 37 source files, 318 pytest
  tests, frontend typecheck, 45 helper tests, 60 existing workspace tests, 9
  focused find tests, 187 compatibility tests, the canonical one-worker 16-file /
  338-test suite, and the 586-module production build.
- Browser acceptance passed against FastAPI `127.0.0.1:8011` and Vite
  `127.0.0.1:5173` at 320, 390, and 640 CSS pixels with interaction, focus,
  clean-console, and expected-network checks. Real Chrome 200% zoom was not
  independently verified.
- Public schema `3c.3`, exactly nine API operations, mock-default and optional
  OpenAI competitor-summary-only provider behavior, normalized current-run
  `cmp-*` / `fb-*` evidence, analyzers, reports/exports, persistence boundaries,
  dependencies, and configuration remain unchanged. No PR, tag, or Release
  action occurred.

This compact status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub in the next session rather than recorded recursively here.

### Phase 5A-A5.1 — Manual Intake Candidate Find Authority Alignment pushed status

Phase 5A-A5.1 is complete, fast-forward merged, and first-pushed. It is a
`docs-only authority / contract correction` and adds no runtime capability.

- verified pushed baseline `94c6d188800dccfdeec1197d80807778d674c763`
  advanced to implementation `6937290f2363f0c436ff1da95f3604143f55c81c`
  (`docs: align Manual Intake find authority`), with the baseline as its sole
  parent and no merge commit;
- the primary correction changed exactly `AGENTS.md` and `PROJECT_HANDOFF.md`;
- stable governance and current handoff now record A5 bounded local find as
  implemented, keep candidate sorting and broader/persistent/cross-workspace
  search deferred, include A5 in current Phase 5A status, and distinguish C1's
  single-draft approval from A5's later independent find implementation;
- complete two-file diff, stale-wording, Markdown heading/table/link/code-fence,
  UTF-8 without BOM, LF/final-LF/trailing-whitespace, file-mode, and Git static
  checks passed. Runtime gates were omitted—not passed because this is a pure
  Markdown authority / contract correction;
- runtime, tests, dependencies, configuration, API, schema, provider, analyzer,
  evidence, storage, privacy, retention, report/export, PR, tag, and Release
  behavior remain unchanged; and
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub in the next session rather than recorded recursively here.

### Phase 5A-A6 — Manual Intake Candidate File Import Contract Planning pushed status

Phase 5A-A6 is complete, fast-forward merged, and first-pushed. It is a
`docs-only / planning-only` slice and adds no runtime capability.

- verified pushed baseline `3fc6114057d5801154be3720dd12d38f085ea9d0`
  advanced to implementation `f6383dd727a7cfe50e127c5654273630f6f38ce6`
  (`docs: plan Manual Intake candidate file import`), with the baseline as its
  sole parent and no merge commit;
- the primary implementation changed exactly `PROJECT_HANDOFF.md`,
  `docs/assisted_manual_source_intake_review_workbench_planning.md`,
  `docs/history/milestone_history.md`, and
  `docs/manual_intake_candidate_file_import_planning.md`;
- the planning selects a dependency-free React-local TypeScript parser and a
  future narrow Manual Intake-only explicit local File-reading exception, while
  Custom continues not to read externally selected File contents;
- the contract accepts only competitor `.csv` and feedback `.txt` / `.csv`, with
  a 1 MiB limit, strict UTF-8 and one leading BOM, bounded CSV/TXT semantics,
  atomic append, Candidate defaults, fresh IDs, and preserved order/duplicates;
- import network remains zero. A future successful import may mark a loaded C1
  workspace dirty but cannot Save or change its saved revision, and current
  generated Manual Intake Files must support semantic round-trip;
- `Phase 5A-A7 — Manual Intake Bounded Candidate File Import MVP` remains
  proposed only — not approved and not implemented;
- complete four-file diff review and Markdown heading, table, link, code-fence,
  terminology, UTF-8 without BOM, LF/final-LF/trailing-whitespace, file-mode, and
  Git checks passed. Runtime gates were intentionally omitted—not passed because
  Phase 5A-A6 is a pure Markdown planning slice with no runtime, test, dependency,
  configuration, data, asset, command, schema, report/export, or product behavior
  change;
- runtime, tests, dependencies, configuration, exactly nine API operations,
  schema `3c.3`, provider, analyzer, evidence, storage, privacy and retention
  runtime, report/export, PR, tag, and Release behavior remain unchanged; and
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub in the next session rather than recorded recursively here.

### Test-only prerequisite — Manual Intake Candidate Find Test Decomposition pushed status

The test-only prerequisite is complete, fast-forward merged into `main`, and
first-pushed.

- verified pushed baseline `ed5d5b5b439ff851ce1403f40f761277a47b541f`
  advanced to implementation `182d6c27ca8d4a266e184828be9eb59f1b881e2a`
  (`test: decompose Manual Intake candidate find coverage`), with the baseline
  as its sole parent and no merge commit;
- the implementation changed exactly
  `frontend/src/ManualIntakeCandidateFind.test.tsx`, with 144 insertions and 37
  deletions. It split the former 33–36-second combined scenario into four
  independent All/collapse, complete-workspace badge-total, Candidate/approval,
  and Deferred/Excluded coverage units; the slowest isolated run was 9.014
  seconds;
- on the exact branch tree, all four new tests passed independently three times,
  the 12-test Candidate Find file passed three times, the four-file / 162-test
  adjacent suite passed twice, and the 16-file / 341-test full frontend suite
  passed twice. Frontend typecheck and the 586-module build, Ruff format/check,
  mypy over 37 source files, 318 pytest tests, and static checks also passed;
- after the fast-forward merge, the 12/12 Candidate Find file, four-file /
  162-test adjacent suite, 16-file / 341-test full frontend suite, 586-module
  build, Ruff format/check, mypy over 37 source files, 318/318 pytest tests, and
  final static checks passed once without retry, timeout, RPC, `onTaskUpdate`, or
  unhandled-error failure;
- runtime and Candidate behavior, exactly nine API operations, schema `3c.3`,
  storage/retention, mock-default and optional OpenAI competitor-summary-only
  provider behavior, analyzers, accepted evidence, dependencies, and
  configuration remain unchanged. The Vitest manifest, lockfile, and config are
  unchanged;
- the dirty `codex/phase-5a-a7-manual-intake-file-import` worktree remained
  branch-local and uncommitted at `ed5d5b5b439ff851ce1403f40f761277a47b541f`.
  Its six protected SHA-256 values remained unchanged:
  - `frontend/src/CustomAnalysis.test.tsx`:
    `e6d7af3e9a52a2aff136b08ce39a5f5b8846741b411e0afa560faa66afd54040`;
  - `frontend/src/ManualIntakeWorkspace.test.tsx`:
    `795dcb7b60abb14c87d5a6b42405ab58f9205ecf19aa746eac4742c94bac0818`;
  - `frontend/src/ManualIntakeWorkspace.tsx`:
    `3f3fcca21e65e434b5ca7e7970fe44a4aee745cf73c38bbed7d71290a0360d54`;
  - `frontend/src/styles/manual-intake-workspace.module.css`:
    `2b3190b0b28b8a1a6f5db418d9b6e90692f967903a93afe0289427145a11bd06`;
  - `frontend/src/manualIntakeFileImport.test.ts`:
    `db693e181ff3fc6c987b7bf0b7de565002142f9a85887fc3c300ebfd9ef5e97a`;
  - `frontend/src/manualIntakeFileImport.ts`:
    `62d7ab26a1d68f219ceca3170c36c7845fbcb2d9d494cc93a4bf758c1975725d`;
- At this prerequisite's completion, Phase 5A-A7 remained explicitly approved,
  branch-local, and uncommitted. Its next action at that time was to fast-forward
  to the new pushed `main` and resume its own verification. This prerequisite did
  not modify or test the A7 worktree; A7's later completion is recorded below; and
- no pull request, tag, or GitHub Release action occurred.

### Tooling Maintenance — Vitest 4.1.10 Migration and Default-Parallel Windows Test Execution pushed status

The tooling-maintenance / test-infrastructure implementation is completed,
fast-forward merged into `main`, post-merge verified, and first-pushed.

- implementation commit `f746a11cadc5542d66ca13b4fc17e7b35e058817`
  (`chore: migrate frontend tests to Vitest 4`) has sole parent
  `427fb115f51741ffdd401dada519077cbe8d38ec`, so no merge commit was created;
- GitHub commit read-back, local `HEAD`, `origin/main`, and `ls-remote`
  all resolved first-pushed `main` to the implementation commit;
- the exact implementation scope is `.codex/environments/environment.toml`,
  `AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`,
  `docs/history/milestone_history.md`, `frontend/package-lock.json`,
  `frontend/package.json`, and `frontend/src/manualIntakeDraft.test.ts`;
- post-merge verification passed a fresh 215-package install, dependency and
  version resolution, forced and ordinary typechecks, the two-file / 57-test
  adjacent suite in 73.43 seconds, the 16-file / 341-test default-parallel suite
  in 218.68 seconds, the 586-module build in 4.75 seconds, Ruff format over 64
  files, Ruff lint, mypy over 37 source files, and 318/318 pytest tests in 64.72
  seconds. The existing `whatwg-encoding` deprecation and greater-than-500-kB
  chunk advisory remain;
- all post-merge test commands exited zero with no assertion failure, timeout,
  Worker/RPC, `onTaskUpdate`, unhandled error, retry, or crash. Product runtime,
  production source, test behavior/assertions, Vite configuration, exactly nine
  API operations, schema `3c.3`, provider, analyzers, accepted evidence,
  storage, privacy, retention, and report/export behavior remain unchanged;
- the protected Phase 5A-A7 worktree remained at
  `427fb115f51741ffdd401dada519077cbe8d38ec` with its expected dirty status
  and all six protected SHA-256 values unchanged. Its next continuation must
  preserve those uncommitted files, repeat the authority/hash audit, and safely
  fast-forward its branch before further implementation;
- `codex/tooling-vitest-4-default-parallel-restart` remains local at the
  implementation commit and was not pushed; and
- no pull request, tag, GitHub Release, branch deletion, or worktree deletion
  occurred.

Browser acceptance was not applicable because this tooling-maintenance slice
changed no runtime or presentation behavior. The final status-correction SHA is
intentionally resolved from GitHub after its own push rather than recorded
recursively here.

### Test-only prerequisite — Candidate Find All-view Test Cost Reduction pushed status

The Candidate Find test-only prerequisite is complete, fast-forward merged into
`main`, post-merge verified, and first-pushed.

- baseline `4866d8755941be04d92013b0856f6c6deaf1ff94` advanced to implementation
  `d929bb436a7ba051d2df508cfae011fbc8445ca5`
  (`test: reduce Candidate Find All-view test cost`), with the baseline as its
  sole parent and no merge commit;
- the implementation changes only
  `frontend/src/ManualIntakeCandidateFind.test.tsx`. It replaces an unrelated
  five-competitor/two-feedback UI batch-entry setup with a deterministic saved
  draft fixture restored through the real UI, and splits one multi-responsibility
  All-view test into two tests, increasing that file from 12 to 13 tests without
  changing assertions, timeout, worker, configuration, or product behavior;
- on the exact A7 tree with Windows `availableParallelism = 8`, Candidate Find
  passed 3/3 at 13/13, the six-file A7 focused suite passed 2/2 at 253/253, and
  the 17-file / 383-test canonical default-parallel suite passed 3/3 with no
  worker cap;
- post-merge clean-main verification passed a fresh 215-package install,
  Vitest 4.1.10 / Vite 7.3.6 / jsdom 26.1.0 resolution, forced and ordinary
  typechecks, Candidate Find 3/3 at 13/13, the 16-file / 342-test canonical
  default-parallel suite 3/3, a 586-module build, Ruff format/check, mypy over
  37 source files, 318/318 pytest tests, and static checks. No assertion failure,
  timeout, Worker/RPC, `onTaskUpdate`, unhandled error, retry, or crash occurred;
- Vitest 4 default-parallel execution with no worker cap remains the current
  canonical policy;
- at this prerequisite's completion, the six Phase 5A-A7 implementation files
  remained branch-local, unchanged, and uncommitted, while A7 browser acceptance
  and runtime/current-authority documentation were still pending. A7's later
  completion is recorded below;
- no pull request, tag, or GitHub Release action occurred; and
- this compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub in the next session rather than recorded recursively here.

### Phase 5A-A7 — Manual Intake Bounded Candidate File Import MVP completed status

Phase 5A-A7 is complete, fast-forward merged into local `main`, and first-pushed.
Its implementation commit is
`1ee3de4b5955a085e7612bd130a7d1c282266a02` (`feat: add bounded Manual Intake
candidate file import`), with sole parent and exact pushed baseline
`be2829ef2a7bb1f1917d203c09a291931f7c7ec5`.

- The implementation changed exactly 17 approved files: six runtime/test/style
  files and eleven current-authority/planning/public documentation files. The six
  runtime/test/style files are `frontend/src/manualIntakeFileImport.ts`,
  `frontend/src/manualIntakeFileImport.test.ts`,
  `frontend/src/ManualIntakeWorkspace.tsx`,
  `frontend/src/ManualIntakeWorkspace.test.tsx`,
  `frontend/src/styles/manual-intake-workspace.module.css`, and
  `frontend/src/CustomAnalysis.test.tsx`.
- Two independent explicit import actions accept competitor CSV and feedback
  TXT/CSV through the approved dependency-free strict UTF-8 parser. Selection
  alone does not read, mutate candidates, write storage, or make requests. Import
  is atomic, preserves order and duplicates, allocates fresh contiguous IDs only
  at commit, and appends expanded, unselected, unapproved Candidate rows. Import
  creates no evidence and retains no File, raw snapshot, full path, or history.
- Post-merge automated gates on the exact clean implementation passed Node
  `22.20.0`, npm `10.9.3`, forced and ordinary TypeScript, the exact six-file
  253-test suite, the default-parallel 17-file / 383-test suite at Windows
  `availableParallelism = 8`, the 587-module build, Ruff over 64 files, mypy over
  37 source files, and 318/318 pytest tests. No retry, timeout, Worker/RPC,
  `onTaskUpdate`, assertion, unhandled-error, or crash occurred.
- Branch-level connected Chrome acceptance passed valid/invalid import matrices,
  strict parsing, atomicity, filenames, order/duplicates/IDs/defaults, filter/find,
  reset, C1 cancel, keyboard/focus, approved-only handoff, fresh Preview and
  deterministic Run, expected network, clean console, and actual 320/390/640 CSS
  px reflow without overflow, clipping, overlap, or functionality loss.
- An initial post-merge temporary feedback fixture used unsupported
  `responsive controls` wording and the unchanged deterministic analyzer returned
  the expected `input_validation`. This was a fixture/analyzer mismatch, not a
  product defect; no repository file changed. A repository-external replacement
  used the analyzer's exact combat/weapons, narrative/dialogue, upgrade-clarity,
  and repeated-room/repetition rules and passed service preflight.
- The aligned post-merge connected Chrome critical smoke then passed on FastAPI
  `127.0.0.1:8011` and Vite `127.0.0.1:5173`: explicit competitor and four-row
  feedback imports, duplicate/order/default behavior, a safe atomic invalid-row
  failure with zero ID consumption, approval and approved-only handoff, fresh
  Preview, and deterministic mock Run. Import made zero API or storage writes;
  only explicit existing Custom Preview/Run operations made requests, all 200.
- The successful run produced the four supported feedback themes and normalized
  current-run `cmp-*` / `fb-*` evidence only after backend normalization and
  analysis. Review, evidence detail, Sources, Audit, and Trace stayed scoped to
  that run; approval remained mapping permission rather than evidence acceptance.
- Combined connected-Chrome behavior, request evidence, production search, and
  existing tests confirmed the Custom boundary: file selection itself produced
  no analysis or request, and explicit Preview/Run remained the only Custom file
  operations. `File.arrayBuffer()` remains limited to explicit Manual Intake
  Import; Custom production uses neither it, `File.text()`, nor `FileReader`.
- The successful state passed an actual 390 CSS px check with page
  `clientWidth = scrollWidth = 390`, no clipped/overlapping importer, card,
  handoff, Custom, Review, or evidence controls, safe filename/error wrapping,
  and a visible 2.8 px keyboard focus outline. This viewport check is not proof
  of real browser zoom. Chrome `filechooser.setFiles(...)` exercised real browser
  uploads; the native Windows picker and real Chrome 200% zoom were not
  independently verified.
- Exactly nine API operations, schema `3c.3`, deterministic mock default,
  competitor-summary-only optional OpenAI scope, deterministic analyzers,
  accepted-evidence, report/export, metadata-only Project Records, dependency,
  configuration, storage, privacy, and retention boundaries remain unchanged.
  No implementation amendment, pull request, tag, or GitHub Release occurred.
  The next action is Phase 5A-A7 closure review and next product-slice decision.

### Phase 5A-A7 Docs-only Authority Alignment pushed status

Phase 5A-A7 Docs-only Authority Alignment is complete, fast-forward merged into
`main`, and first-pushed at implementation
`af44d38eb6f39c7d86ea80375db2a7fe4a1e35fa` (`docs: align Phase 5A-A7
authority`), with sole parent and pushed baseline
`f25b9250c0e16863397e8b4fb7f698bf301f0e04`.

- The correction changed exactly `README.md`, `docs/demo_walkthrough.md`,
  `docs/manual_intake_candidate_file_import_planning.md`,
  `docs/assisted_manual_source_intake_review_workbench_planning.md`, and
  `docs/source_intake_planning_index.md`.
- Complete diff review, stale-wording classification, Markdown hierarchy, tables,
  code fences, relative links, strict UTF-8 without BOM, LF/final-LF, trailing-
  whitespace, file-mode, and Git static checks passed.
- Runtime, frontend, typecheck, test, build, server, and browser gates were
  omitted—not passed—because both commits are Markdown-only authority updates.
- Runtime, API, schema `3c.3`, evidence, provider, analyzer, storage, privacy,
  retention, Project Records, delivery-surface, and fixed v0.7 tag/Release
  boundaries remain unchanged. No pull request, tag, or GitHub Release occurred.
- This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub in the next session rather than recorded recursively here.
  The next action requires a separately approved Phase 5A-A8 decision/planning
  prompt; Phase 5A-A8 is not started.

### Fixed historical v0.7 Release authority

The fixed historical v0.7 Release authority was established through direct
GitHub and remote-ref verification:

- annotated tag: `v0.7-intake-continuity`;
- annotated tag object: `3f3cd510e66b5e23a8dc4311a8b10eee55d319d9`;
- peeled Release target: `708caad3a40cf64ba0ba70d930e79aa153af55f2`;
- GitHub Release: `v0.7 — Analyst Intake and Continuity` (ID `354836133`);
- latest: yes; draft: false; prerelease: false;
- created: `2026-07-16T02:30:16Z`;
- published: `2026-07-16T02:41:14Z`.

At D6 start, pushed `main` equaled the fixed v0.7 peeled target. The D6
implementation commit and this docs/status-only correction follow that checkpoint
without moving, deleting, or recreating the tag. Current pushed `main` remains
the repository authority even though it is later than the fixed Release target.

Canonical Phase 4C-C11C and Phase 4C-C12 milestone numbering is present on
pushed `main`.

The final status-maintenance commit is reported in the completion handoff and
must be resolved from GitHub in the next session rather than self-recorded
inside its own commit.

Use [AGENTS.md](AGENTS.md) for stable contributor, approval, Windows editing,
Windows verification, Git, documentation-review, and GitHub-first Project
Sources policy. Completed milestones and original MVP planning history are in
[docs/history/milestone_history.md](docs/history/milestone_history.md).

### Phase 5C-C1 Docs-only Authority Correction first-push status

Phase 5C-C1 Docs-only Authority Correction is complete, fast-forward merged, and
first-pushed. It adds no runtime capability.

- verified pushed baseline
  `c0c6c33b91e81c435415c13bea9863c9bac5a81f` advanced to correction
  `72cff99422844c24cd40e7679b9b8af8a1b1b496`
  (`docs: align Manual Intake draft authority`), with the baseline as its sole
  parent and no merge commit; local `main`, local `origin/main`, and the direct
  remote ref all aligned to the correction after the first push;
- the primary correction changed exactly `AGENTS.md`, `PROJECT_HANDOFF.md`,
  `docs/manual_intake_draft_persistence_recovery_planning.md`, and
  `docs/assisted_manual_source_intake_review_workbench_planning.md`, with 157
  insertions and 102 deletions; no file was deleted, renamed, or moved;
- the correction records the implemented single explicitly saved browser-local
  Manual Intake draft and current-memory authority while preserving historical
  C0/C0.1 planning, the implemented C1 contract, and future broader source-
  candidate concepts as unapproved work;
- complete four-file diff review, targeted stale-wording review, scope review,
  `git diff --check`, UTF-8 without BOM, LF, final-LF, trailing-whitespace, and
  code-fence checks passed. Runtime, frontend, typecheck, build, and browser gates
  were omitted because this was a pure Markdown-only correction; they were not
  passed;
- README, architecture, positioning, walkthrough, runtime, tests, schemas, API,
  frontend/backend behavior, persistence implementation, dependencies,
  configuration, tags, and Releases were unchanged. No pull request was created;
  the v0.7 tag object, peeled target, and GitHub Release ID remain unchanged, the
  remote correction branch does not exist, and both primary and correction
  worktrees were clean at the first-push checkpoint; and
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own final pushed `main` SHA must be
  resolved from GitHub in the next session rather than recorded recursively here.

### Phase 5C-C1 — Manual Intake Saved Browser Draft MVP pushed status

Phase 5C-C1 is complete, fast-forward merged, and first-pushed.

- verified pushed baseline
  `b25c4b8d3da86952f348fcc9bb5597207d9414f9` advanced to implementation
  `98a815a7aa07ee0136932ac3b5a75386c2960013`
  (`feat: add Manual Intake saved browser draft`), with the baseline as its sole
  parent and no merge commit; local `main`, local `origin/main`, the remote ref,
  and GitHub read-back all aligned to the implementation after the first push;
- the implementation changed exactly 13 approved files, including new
  `frontend/src/manualIntakeDraft.ts` and
  `frontend/src/manualIntakeDraft.test.ts`, with 3,013 insertions and 297
  deletions; implementation tree
  `308f05736f31fdd925c8031ace2694667c46c341` matched the fast-forwarded
  `main` tree;
- current memory in `ManualIntakeWorkspace` remains authoritative; one explicit
  browser `localStorage` draft uses only `gmi.manual-intake-draft`, discriminator
  `gmi.manual_intake_draft`, version `1`, and a complete serialized UTF-8 cap of
  `524,288` bytes;
- strict whole-document parsing/serialization retains only allowlisted candidate
  fields, review states, analyst notes, order, sequences, and authority metadata
  while rejecting missing, unknown, coerced, invalid, unsupported, or oversized
  content without partial recovery;
- Save, Restore, Replace, Clear, cleared-authority Save as new, page-session
  privacy consent, storage-unavailable recovery, and best-effort exact-key
  two-tab conflict handling are explicit; there is no autosave, automatic
  restore, second key, draft network request, or Project Records reuse;
- Reset and approved-only Handoff preserve the saved value and revision; draft
  content remains planning material outside evidence and analysis input, and a
  fresh Preview plus explicit Run remains required before unchanged backend
  normalization can create accepted current-run `cmp-*` / `fb-*` evidence;
- the exact implementation tree passed Ruff format over 64 files, Ruff lint,
  mypy over 37 source files, 318/318 pytest tests, frontend typecheck, 105/105
  C1-focused tests, 59/59 compatibility-focused tests, the canonical one-worker
  15-file / 325-test suite, and the 586-module production build. The existing
  non-blocking single-chunk >500 kB warning remained;
- static review confirmed exactly nine FastAPI operations, Project Summary exact
  fields, manifest/run versions `1`/`1`, public schema `3c.3`, mock default,
  competitor-summary-only OpenAI, protected file hashes, one production storage
  key, external-style boundaries, UTF-8 without BOM, LF, final LF, and clean
  `git diff --check`;
- real Chrome acceptance passed the explicit lifecycle, real two-tab events and
  conflicts, malformed/unsupported/524,289-byte recovery, Reset, Handoff, fresh
  Preview and deterministic mock Run, zero draft network requests, clean console,
  keyboard/focus/dialog behavior, storage/process/port cleanup, and 320/390/640
  CSS-pixel reflow without overflow, clipping, overlap, or control loss. Real
  Chrome 200% page zoom was user-performed manual verification and passed; and
- no dependency, backend, API, Project Records, manifest/run, public-schema,
  provider, analyzer, accepted-evidence, report/export, PR, tag, or GitHub Release
  change occurred. The `v0.7-intake-continuity` target remains unchanged.

### Phase 5C-C0 — Manual Intake Draft Persistence and Recovery Planning pushed status

Phase 5C-C0 is complete, fast-forward merged, and first-pushed.

- verified pushed baseline `f4c59407fe3ff1fb0849d905304c85eeb5d6df26`
  advanced to implementation `146b087e563903b1524876389e41f57074a8bebc`
  (`docs: plan Manual Intake browser draft recovery`), with the baseline as its
  sole parent; local `main`, local `origin/main`, the remote ref, and GitHub
  read-back all resolved to the implementation after the first push;
- the implementation changed exactly `PROJECT_HANDOFF.md`,
  `docs/assisted_manual_source_intake_review_workbench_planning.md`,
  `docs/history/milestone_history.md`, and
  `docs/manual_intake_draft_persistence_recovery_planning.md`, with 636 insertions
  and 24 deletions;
- the docs-only decision selects for a separately approved future C1 one
  versioned browser `localStorage` draft per origin/profile at
  `gmi.manual-intake-draft`, explicit Save/Restore/Clear, no autosave or automatic
  restore, no backend request, no Project Records reuse, a strict allowlist,
  version `1`, a 524,288-byte serialized UTF-8 cap, and best-effort revision/
  `storage`-event conflict detection;
- Markdown hierarchy, code fences, tables, relative links, duplicate-heading,
  required/stale wording, targeted repository search, UTF-8 without BOM, LF,
  final-LF, trailing-whitespace, complete-diff, and Git static checks passed.
  Ruff, mypy, pytest, frontend typecheck/tests/build, browser acceptance, and real
  Chrome 200% were intentionally omitted—not passed for this Markdown-only slice;
  and
- no runtime, API, schema, provider, analyzer, evidence, Audit, Sources, storage,
  retention, report/export, dependency, configuration, PR, tag, or Release action
  occurred. At C0 completion, Manual Intake had no browser storage, exactly nine
  API operations and schema `3c.3` remained unchanged, and Phase 5C-C1 — Manual
  Intake Saved Browser Draft MVP remained unapproved runtime work.

### Phase 5C-C0.1 — Manual Intake Draft Conflict and Consent Contract Correction pushed status

Phase 5C-C0.1 is complete, fast-forward merged, and first-pushed.

- verified pushed baseline `54cb016644c0dd3bc760074bd276247443d39ff6`
  advanced to implementation `5d70f8bb21b4d8081c66273f3145e52f10362e87`
  (`docs: correct Manual Intake draft conflict contract`), with the baseline as
  its sole parent; local `main`, local `origin/main`, the remote ref, and GitHub
  read-back all resolved to the implementation after the first push;
- the implementation changed exactly `PROJECT_HANDOFF.md`,
  `docs/assisted_manual_source_intake_review_workbench_planning.md`,
  `docs/history/milestone_history.md`, and
  `docs/manual_intake_draft_persistence_recovery_planning.md`, with 566 insertions
  and 158 deletions;
- the docs-only/planning-only correction resolves the conflict/Replace metadata
  algorithm, page-session consent, and saved-versus-unsaved lifecycle while
  preserving the C0 browser-`localStorage` owner, one-draft cardinality, explicit
  Save/Restore/Clear, no autosave/automatic restore, no backend/Project Records
  reuse, and the `524,288`-byte complete serialized UTF-8 cap;
- Markdown hierarchy, code fences, tables, relative links, duplicate headings,
  required/stale wording, targeted searches, UTF-8 without BOM, LF, final-LF,
  trailing-whitespace, complete-diff, and Git static checks passed. Ruff, mypy,
  pytest, frontend typecheck/tests/build, browser acceptance, and real Chrome 200%
  were intentionally omitted—not passed for this Markdown-only slice; and
- no runtime, API, schema, provider, analyzer, evidence, Audit, Sources,
  storage-runtime, retention, report/export, dependency, configuration, PR, tag,
  or Release change occurred. At C0.1 completion, FastAPI still had exactly nine
  operations, schema `3c.3` and current-run `cmp-*` / `fb-*` accepted evidence
  were unchanged, Manual Intake had no browser-draft runtime, the peeled
  `v0.7-intake-continuity` target remained
  `708caad3a40cf64ba0ba70d930e79aa153af55f2`, and Phase 5C-C1 remained
  unapproved runtime work.

### Phase 5B-B3 — Structured Review Local Navigation and Focus Continuity pushed status

Phase 5B-B3 is complete, fast-forward merged, and first-pushed.

- verified pushed baseline `57af742493a1e61d2b86386e918b538505fbe269` advanced to
  implementation `319bb7e9488d8c8a0c739c6e197f762b12720c3b`
  (`feat: add structured review local navigation`), with the baseline as its sole
  parent; GitHub read-back confirmed exactly `README.md`, `docs/architecture.md`,
  `docs/demo_walkthrough.md`, `frontend/src/StructuredResultReview.test.tsx`,
  `frontend/src/StructuredResultReview.tsx`, and
  `frontend/src/styles/result-review.module.css`, with 304 insertions and 22
  deletions;
- the structured Review now has a non-sticky semantic six-control section index,
  deterministic heading focus and `auto`/`start` scrolling, and matching Back
  focus continuity. Static component-local ownership adds no current-section,
  scroll, URL, history, storage, or saved navigation state;
- Jump and Back preserve the single inline inspector in its evidence origin,
  including IDs and selection; Close still returns to the originating evidence
  trigger. Empty sections remain navigable, while strict-parser fallback excludes
  the index and Back controls;
- inherited unchanged-tree verification passed 17/17 focused, 80/80 four-file
  regression, the canonical one-worker 14-file / 268-test frontend suite,
  typecheck, 585-module production build, Ruff format/lint, mypy over 37 source
  files, 318 pytest tests, UTF-8/LF/static/diff checks, and Hades, Trails, and real
  Custom browser acceptance with keyboard/focus/inspector behavior, clean console,
  zero navigation requests, and mandatory 320/390/640 CSS-pixel reflow;
- all three real results contained only resolved evidence IDs, so the unresolved
  detail browser path was not independently exercised; focused regression passed.
  Markdown and JSON download buttons were triggered, but completion events were
  not captured and disk readback, native Save As, the native Windows picker, and
  real Chrome 200% zoom were not independently verified; and
- schema `3c.3`, exactly nine local API operations, deterministic mock default,
  competitor-summary-only OpenAI scope, normalized current-run `cmp-*` / `fb-*`
  accepted evidence, citation-coverage Audit, supplied-metadata Sources,
  metadata-only persistence, no generated snapshot retention, package/lockfile,
  global CSS/breakpoints/typography, Streamlit parity, PR, tag, and Release remain
  unchanged. No B3.1, B4, or next product slice is approved.

### Phase 5B-B2.1 — Evidence Detail Local Fail-Closed Contract Hardening pushed status

Phase 5B-B2.1 is complete, fast-forward merged, and first-pushed.

- verified pushed baseline `e439110314744c7d7ba55dc7d3ad111d06162039`
  advanced to implementation `f87dff92a1ec761b2817cae94e4c89568fe3d8f9`
  (`fix: harden evidence detail local fail-closed behavior`), with the baseline as
  its sole parent. The active one-worker Windows Vitest contract and prerequisite
  React Custom 320px maintenance at `d8d185b2a2f70b8e11c1d382025994c2e3525334`
  were integrated before verification;
- GitHub read-back confirmed exactly `frontend/src/resultReview.ts`,
  `frontend/src/resultReview.test.ts`, `frontend/src/StructuredResultReview.tsx`,
  and `frontend/src/StructuredResultReview.test.tsx`, with 260 insertions and 55
  deletions;
- strict whole-Review validation still requires schema `3c.3`, normalized core
  fields and arrays, and non-empty string evidence references. A shape-valid
  non-empty reference may now remain an interactive control even when it cannot
  resolve locally. The detail index admits only one unambiguous usable normalized
  `cmp-*` or `fb-*` row; missing, malformed, wrong-kind, and duplicate detail
  fail closed for that reference only while the remaining Review and raw tabs stay
  available. Raw counts continue to reflect the original response arrays;
- resolved detail retains the current-run normalized accepted-evidence statement.
  Unresolved detail does not assert evidence acceptance and explicitly keeps raw
  JSON, citation-coverage Audit, and supplied-metadata Sources separate; neither
  Audit nor Sources is presented as detail authority, validation, credibility,
  ranking, or freshness;
- the single inline inspector retains Enter/Space activation, canonical-reference
  switching, Close and focus return, zero interaction requests, and the existing
  completed-result lifecycle. No second evidence interpretation path was added;
- Ruff format/lint, mypy over 37 source files, all 318 pytest tests, frontend
  typecheck, 61 focused parser/renderer tests, and 124 five-file integration tests
  passed. Two consecutive canonical one-worker suites passed 14/14 files and
  264/264 tests in 172.37 and 166.55 seconds with exit 0 and no Worker/RPC,
  `onTaskUpdate`, unhandled, assertion, or timeout error. The production build and
  UTF-8/LF/mode/static/diff checks passed; the existing greater-than-500-kB build
  advisory remains informational;
- combined-tree browser acceptance used FastAPI on `127.0.0.1:8011` and Vite on
  `127.0.0.1:5173`. Hades, Trails, and real uploaded Custom results retained the
  six Review/Markdown/JSON/Trace/Audit/Sources views; competitor and feedback
  detail, canonical-reference switching, keyboard activation, focus return, new
  successful run, Start New, and the expected metadata-save 503 fail-closed path
  worked with one inspector and a clean console. Evidence and tab interaction
  added zero network requests;
- at 320/390/640 CSS pixels, document/body, Custom form, inspector, result tabs,
  download controls, and evidence controls stayed within their containers with no
  page horizontal overflow, clipping, overlap, or functionality loss. Chrome
  file-chooser upload was exercised, but the native Windows picker was not.
  Chrome completion events reported `custom-analysis-report.md` (15,359 bytes)
  and `custom-analysis-export.json` (35,112 bytes); disk-file readback and native
  Save As were not independently verified;
- Real Chrome 200% zoom was not independently verified. The mandatory 320/390/640
  CSS-pixel reflow and interaction gates were completed on the combined
  maintenance-plus-B2.1 tree; and
- public schema `3c.3`, exactly nine local API operations, Markdown/JSON report
  and export contracts, provider/analyzer behavior, normalized current-run
  accepted-evidence semantics, persistence/storage/retention, package/lockfile,
  Vite/Vitest configuration, dependency set, PR, tag, and Release remain
  unchanged. Phase 5B-B3 is unapproved and was not started.

### Maintenance — React Custom Form 320px Reflow Hardening pushed status

This frontend maintenance implementation is complete, fast-forward merged, and
first-pushed.

- verified pushed baseline `48fb38898c3b86c1faec6f84497ca3b79f6d027c`
  advanced to implementation `d8d185b2a2f70b8e11c1d382025994c2e3525334`
  (`fix: harden React Custom form 320px reflow`), with the baseline as its sole
  parent. GitHub read-back confirmed exactly `frontend/src/CustomAnalysis.test.tsx`
  and `frontend/src/styles.css`;
- the root cause was intrinsic grid sizing: at the 320 CSS-pixel acceptance
  viewport, `.form-grid` had about 239 CSS pixels available while its auto track
  expanded to about 286 CSS pixels. The scoped CSS now uses a shrinkable
  `minmax(0, 1fr)` track, explicit `min-width: 0`, bounded full-width native file
  inputs and textareas, and wrapping long file-summary names. It does not hide
  overflow;
- the regression test enforces that stable stylesheet contract and does not
  claim that jsdom proves browser scroll geometry;
- Ruff format and lint passed; mypy passed over 37 source files; all 318 Python
  tests passed; frontend typecheck passed; 58 focused App/Custom tests passed;
  the canonical one-worker suite passed 14/14 files and 247/247 tests in 188.37
  seconds with exit 0 and no worker/RPC, `onTaskUpdate`, unhandled, assertion, or
  timeout error; and the production build plus UTF-8/LF/mode/diff checks passed.
  The existing greater-than-500-kB build advisory remains informational;
- localhost browser acceptance used FastAPI on `127.0.0.1:8011` and Vite on
  `127.0.0.1:5173`. At 320 CSS pixels, document/body widths were 305/305 and the
  form grid and file inputs were 239/239; at 390 they were 375/375 and 310/310;
  at 640 they were 625/625 and 559/559. All three widths had no page horizontal
  overflow, clipped information, out-of-bounds controls, or overlaps;
- the Custom flow covered long-filename upload, remove/re-upload, preview, run,
  all six result views, keyboard tab navigation, one evidence inspector with
  focus return, reset, and local validation. Markdown and JSON browser download
  completion was observed through Chrome events as `custom-analysis-report.md`
  (15,487 bytes) and `custom-analysis-export.json` (35,388 bytes). The native
  Windows picker, disk-file readback, and native Save As dialog were not
  independently verified;
- adjacent Manual Intake, Project Records, and Hades example navigation remained
  usable at 320 CSS pixels. Project Records correctly failed closed with HTTP
  503 because no explicit `GMI_PROJECT_STORAGE_ROOT` was supplied. Browser
  console warnings/errors were empty, and network behavior was limited to the
  expected preview, Custom run, example run, and safe Project Records requests;
- Real Chrome 200% zoom was not independently verified. The mandatory
  320/390/640 CSS-pixel reflow and interaction gates were completed; and
- package/lockfile and Vite/Vitest configuration were unchanged. No hidden
  overflow, backend/API, schema/report/export, persistence/storage/retention,
  provider/analyzer, accepted-evidence, dependency, PR, tag, or Release change
  occurred. At that maintenance checkpoint, the separate Phase 5B-B2.1 dirty
  worktree was preserved byte-for-byte and remained unclosed; it was later
  independently integrated, verified, completed, and pushed as recorded above.

### Maintenance — Windows Canonical Vitest Worker Cap Recalibration pushed status

This verification-governance maintenance implementation is complete,
fast-forward merged, and first-pushed.

- verified baseline `808ee887e096075943e5ca39ff019899311281ac` advanced to
  implementation `54d0534479bd31ea27e51a6837e0e006d90bfb3b`
  (`chore: recalibrate Windows Vitest worker cap to one`), with the baseline as
  its sole parent. GitHub read-back confirmed exactly `AGENTS.md`,
  `.codex/environments/environment.toml`, and `README.md`;
- the preceding Worker/RPC investigation was Partially conclusive. The React
  Custom maintenance exact tree completed 14/14 files and 247/247 assertions in
  two direct canonical two-worker runs but exited 1 both times with the identical
  `onTaskUpdate` RPC timeout. The B2.1 263-test exact tree passed two-worker 2/2,
  so the local trigger remains intermittent and timing-sensitive rather than a
  simple suite-size threshold. No repository-local lifecycle defect was
  confirmed;
- one-worker evidence passed the maintenance exact tree 3/3, the B2.1 exact tree
  2/2, and this clean implementation tree 2/2. The clean tree passed 14/14 files
  and 246/246 tests with exit 0 in 168.97 and 163.19 seconds and produced no
  worker/RPC, `onTaskUpdate`, unhandled, assertion, or timeout error;
- TOML parsing and exact Frontend quality Action validation, frontend typecheck,
  both canonical one-worker suites, production build, UTF-8/LF/mode, and static
  diff checks passed. Lockfile-fixed `npm ci` populated only ignored dependencies
  and left package/lock blobs unchanged. Ruff, mypy, pytest, and browser
  acceptance were intentionally omitted—not passed;
- the active Windows canonical full-suite cap changed from two to one while the
  default forks pool, file-parallelism configuration, isolation, assertions,
  retry, timeout, focused-test behavior, and test semantics remain unchanged.
  This is not product runtime behavior or cross-platform Vitest configuration;
  and
- at that worker-contract checkpoint, both original dirty feature worktrees and
  all six dirty-file hashes were preserved, and React Custom 320px maintenance
  plus Phase 5B-B2.1 remained unclosed. Both were later independently completed
  and pushed. No test, Vite config, dependency, product runtime, backend/API,
  schema, provider, analyzer, accepted-evidence, storage, retention, PR, tag, or
  GitHub Release change occurred in the worker-contract slice.

### Phase 5B-B2 — Structured Review Evidence Trace Navigation pushed status

Phase 5B-B2 is complete, fast-forward merged, and first-pushed.

- implementation `bf3a012efbae265b2a2c7e6143b56183cdcdc248`
  (`feat: add structured review evidence trace navigation`) has sole parent
  `f8fc0e2b33464a633b9f5ee61fd26616291c2621`. GitHub read-back confirmed exactly
  the 14 approved frontend, test, style, and supporting documentation files;
- semantic evidence-ID buttons resolve one inline inspector only from normalized
  current-response competitors and player feedback. Enter, Space, reference
  switching, Close, and focus return are supported. Missing, duplicate, or
  malformed detail fails closed only for that ID; the other Review sections, raw
  tabs, and current-response downloads remain available;
- evidence interaction adds no request, navigation, persistence, scoring, source
  validation, or analysis. Pending/failed reruns and metadata save preserve the
  prior inspector; a new completed response, reset, or confirmed context handoff
  clears it;
- Ruff format/lint, mypy over 37 files, 318 pytest tests, frontend typecheck, 106
  focused tests, the canonical two-worker 14-file / 246-test suite, and production
  build passed. The existing >500 kB bundle advisory remains non-blocking;
- browser acceptance covered Hades, Trails, Custom Analysis, Project Records,
  Manual Intake handoff, malformed/unresolved fail-closed behavior, keyboard and
  focus behavior, clean console, zero evidence-interaction network requests, and
  deterministic 320/390/640 CSS px reflow. Real Chrome 200% zoom was not
  independently verified because the available automation surface could not
  observe browser chrome. Deterministic reflow, keyboard, focus, interaction,
  console, and network acceptance were completed instead. Chrome file chooser API
  upload was exercised, but the native Windows picker was not. Download buttons
  were triggered, but the browser download event, native download, and Save As
  were not verified; Blob contents, fixed names, and object URL revocation are
  covered by unit tests;
- README now records the canonical Windows two-worker command without making it a
  product or cross-platform Vitest contract, and the B1.1 ledger wording now
  records B1's later independent verification, commit, merge, and push without
  rewriting B1.1 history; and
- schema `3c.3`, deterministic mock default, optional OpenAI competitor-summary-
  only scope, deterministic analyzers, accepted-evidence semantics,
  `evidence_audit`, `source_register`, exactly nine local API operations,
  metadata-only persistence, and no-raw-input/generated-snapshot/browser-storage
  boundaries remain unchanged. No dependency, backend/API, report/export,
  provider, analyzer, storage, retention, Streamlit, PR, tag, or GitHub Release
  change occurred.

### Phase 5B-B1 — Structured Result Review Core pushed status

Phase 5B-B1 is complete, fast-forward merged, and first-pushed.

- implementation `ee79f886dc6a6876ec7c4305f883bf3d77d6e6a8`
  (`feat: add structured result review core`) has sole parent
  `d627635e89ef553c58bea9ade7390b17d410ddce`. GitHub read-back confirmed one
  commit and exactly the 17 approved docs, App/Completed Result/Custom/Manual
  test/component/style, and new Structured Review parser/component/test/style
  files;
- Hades, Trails, and successful Custom results default to Review before the five
  unchanged raw tabs. The pure non-mutating parser strictly consumes the required
  schema `3c.3` subset, permits unconsumed top-level fields, and fails closed.
  Raw tabs, current-response downloads, pending/failed reruns, and metadata-save
  behavior remain available and unchanged;
- the initial full suite failed 233/234 on one stale Markdown-default Manual
  Intake test assumption; focused diagnosis reproduced it. The test now selects
  Markdown before the unchanged sentinel, with no production defect or Manual
  Intake runtime change. Two later four-worker runs passed all 234 assertions
  but exited 1 only on the Vitest `onTaskUpdate` RPC timeout; after B1.1, the
  canonical two-worker run passed 14/14 files and 234/234 assertions with exit 0;
- the initial 320 CSS px raw JSON overflow came from existing raw `<pre>`
  containment, not Review parsing/runtime. Minimal `min-width: 0` containment on
  `.result-panel`, `.split-content`, and its section children fixed it. Review
  and all raw tabs passed at 320/390/640 CSS px, including long text and malformed
  safe fallback, without page overflow, clipping, overlap, or control loss;
- Ruff format/lint, mypy over 37 files, 318 pytest tests, typecheck, the full
  frontend suite, build, static audit, Hades/Trails/real Custom upload and run,
  metadata save, Project Records, Manual Intake handoff, fallback/download,
  keyboard/focus, clean console, and expected/zero-extra network checks passed.
  Real Chrome 200% was not independently verified and was non-blocking; and
- no dependency, backend/API/schema/report/export/persistence/provider/analyzer/
  evidence/storage/retention/PR/tag/Release change occurred. Exactly nine local
  API operations, schema `3c.3`, deterministic mock default, OpenAI competitor-
  summary-only scope, and current-run `cmp-*` / `fb-*` accepted evidence remain.

### Phase 5B-B1.1 — Windows Vitest Worker Contract Recalibration pushed status

Phase 5B-B1.1 is complete, fast-forward merged, and first-pushed.

- baseline: `ce9cb41c9e20b9cab6177047aa667d69150b3939`;
- implementation: `a757d8e742e2afb8bcf43cd6b246eec0d6df84c9`
  (`chore: recalibrate Windows Vitest worker cap`), with the baseline as its
  sole parent. GitHub read-back confirmed that `main` advanced by exactly this
  commit and changed only `.codex/environments/environment.toml` and
  `AGENTS.md`;
- on the expanded B1 14-file / 234-test suite, four workers produced the same
  `[vitest-worker]: Timeout calling "onTaskUpdate"` twice after all assertions
  passed, and three workers reproduced that exact result once. Two workers then
  completed twice with 14/14 files, 234/234 assertions, exit 0, and no
  worker/RPC or unhandled error, making two the highest stable tested cap;
- the clean-main hardening worktree passed frontend typecheck, the canonical
  two-worker baseline suite at 12 files / 198 tests with exit 0 in 95.39
  seconds, the production build, TOML/UTF-8/LF checks, and static diff checks.
  Lockfile-fixed `npm ci` populated only ignored dependencies and left the
  package-lock Git blob unchanged;
- the Windows full-suite verification contract now uses `--maxWorkers=2` while
  retaining the default pool, file parallelism, assertions, retry, timeout, and
  test semantics. Focused suites remain slice-specific; this is not product
  runtime behavior or cross-platform Vitest configuration;
- Ruff, mypy, pytest, and browser acceptance were intentionally omitted—not
  passed—because this implementation changes only contributor/environment
  verification governance; and
- B1 product work was deliberately left uncommitted during this hardening slice,
  then restored onto its pushed status baseline with all seven production-file
  hashes unchanged before separate canonical two-worker verification and the B1
  commit. B1.1 itself changed no test, dependency declaration, Vitest config,
  production behavior, API, schema, export, persistence, tag, or GitHub Release.
  Its compact correction changed only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own final pushed SHA was resolved from
  GitHub rather than recorded recursively here.

### Maintenance — Browser Zoom, Reflow, and Responsive Acceptance Governance pushed status

This docs-only governance slice is complete, fast-forward merged, and
first-pushed.

- starting baseline: `01636ee486f4a6f20fb36149bcc17f100aa9b973`
  (`docs: record Phase 5A-A4 push status`);
- implementation: `449f717e4493f37f80fde6f4e95c0f435eb1acfe`
  (`docs: govern browser zoom and reflow acceptance`), with the starting baseline
  as its sole parent;
- primary `main` fast-forwarded without a merge commit and the first push
  completed as `01636ee..449f717  main -> main`; local `main`, local
  `origin/main`, live remote `main`, and GitHub `main` then all resolved to the
  implementation commit;
- the stable policy makes deterministic `320` / `390` / `640 px` reflow and
  interaction acceptance mandatory, makes real browser `200%` a conditional
  manual gate, and prohibits proxy or emulation evidence from being claimed as
  real zoom proof;
- the implementation changed only `AGENTS.md` and `PROJECT_HANDOFF.md`. Complete
  Markdown diff, heading hierarchy, relative-link, zoom-wording, A4-history,
  UTF-8 without BOM, LF/final-LF, trailing-whitespace, and Git static checks
  passed. Ruff, mypy, pytest, frontend typecheck/tests/build, browser acceptance,
  A4 `320` / `390` / `640 px`, and real Chrome `200%` gates were intentionally
  omitted—not passed;
- schema `3c.3`, deterministic mock default, optional OpenAI competitor-summary-
  only scope, exactly nine local API operations, normalized current-run `cmp-*`
  / `fb-*` accepted evidence, and metadata-only persistence remain unchanged.
  No raw-input or generated-snapshot retention was added; and
- no product, runtime, test, config, API, schema, provider, analyzer, evidence,
  storage, privacy, tag, or GitHub Release change occurred. No pull request was
  created, and Phase 5B remains unapproved.

### Browser zoom, reflow, and responsive acceptance governance

The one-time Phase 5A-A4 browser criterion is now a stable contributor and
browser-acceptance policy. The authoritative full rule for future UI slices is
in [AGENTS.md](AGENTS.md): deterministic `320` / `390` / `640 px` reflow and
interaction acceptance is mandatory, while real Chrome `200%` page zoom is a
conditional real-browser acceptance requirement. When that gate is mandatory,
agent-automated verification is allowed only when automation can both set and
authoritatively observe exact `200%`; otherwise the coding agent must pause for
user-assisted manual setting and explicit confirmation before continuing
in-page acceptance. The `640 px` desktop zoom-pressure proxy is not proof of
real browser zoom. Phase 5A-A4's historical result remains unchanged: real
Chrome `200%` was not independently verified. This docs-only governance slice
changes no product, runtime, API, schema, provider, analyzer, evidence, storage,
privacy, or retention behavior.

### Phase 5A-A4 — Manual Intake Selected Review Actions pushed status

Phase 5A-A4 — Manual Intake Selected Review Actions is complete,
fast-forward merged, and first-pushed.

- baseline: `1d6ee8b43936f2eff61e289a5098eba414d23d11`
  (`docs: record Windows Vitest worker contract push status`);
- test-only prerequisite: `fbb04010ceb7562cb2fc39b25b995da968ba001c`
  (`test: stabilize frontend full-suite timing`). It changed only
  `frontend/src/App.test.tsx` and `frontend/src/CustomAnalysis.test.tsx`, split
  composite tests while retaining assertions, and set one suite-scoped
  15-second budget on each suite. It changed no global or per-test timeout,
  retry, skip, worker, pool, file-parallelism, or production behavior;
- implementation: `bfb423b16fd7c9b0899b2cb97095804a4465c514`
  (`feat: add Manual Intake selected review actions`);
- `main` fast-forwarded linearly as `1d6ee8b -> fbb0401 -> bfb423b`; the first
  push completed as `1d6ee8b..bfb423b  main -> main`, after which local
  `HEAD`, local `main`, local `origin/main`, and live remote `main` all resolved
  to the implementation commit. No merge commit was created;
- controlled ID-keyed visible-card selection now exposes checkboxes in both
  expanded and collapsed cards, Select all visible, Clear selection, and cleanup
  on filter change, removal, or a selected card leaving the active filter;
- one confirmed atomic action can target Candidate, Approved for mapping,
  Deferred, or Excluded. Bulk Approved fails closed for the whole selection and
  lists every blocker by candidate type, original card number, and exact missing
  fields; cancel and success restore focus without partial mutation;
- the 25-competitor plus 50-feedback boundary passed. Candidate arrays, fields,
  notes, IDs, order, density, readiness, serialization, and handoff remain
  authoritative; selection, target, confirmation, blockers, and action status
  remain React process-memory-only;
- post-merge frontend verification passed: typecheck; A4 focused 4 files / 108
  tests in 133.78 seconds, including selected-actions 10/10; App/Custom focused
  2 files / 55 tests in 50.38 seconds; and the one canonical four-worker full
  suite at 12 files / 198 tests in 139.21 seconds. There were no assertion
  failures, test timeouts, worker/RPC or `onTaskUpdate` errors, or unhandled
  errors;
- production build passed with 582 modules in 8.42 seconds: CSS 23.04 kB raw /
  4.91 kB gzip and JS 541.50 kB raw / 165.50 kB gzip. The existing single-
  chunk >500 kB warning was recorded and remained non-blocking;
- Ruff format checked 64 files and Ruff lint passed; mypy passed over 37 source
  files; pytest passed 318 tests in 84.08 seconds with only the existing
  Starlette/httpx warning. Static diff checks passed, the primary worktree
  remained clean, and package/lockfile hashes remained unchanged;
- same-hash browser evidence was reused rather than rerun: earlier closure had
  three consecutive canonical four-worker 198/198 suites; actual root usable
  widths 320/390/640 passed reflow and selected-review interactions; the 25/50/75
  boundary, Deferred, Excluded, Approved fail-closed zero-partial-mutation path,
  keyboard/focus, handoff -> Preview -> deterministic mock Run, and console/
  network checks passed;
- Real Chrome 200% page zoom was not independently verified because the
  available automation surface could not observe browser chrome. This was a
  user-approved A4-specific non-blocking criterion: 640 px is the project-defined
  layout-pressure proxy, not real zoom proof. The 390 px modal-body 1 px
  subpixel/CSSOM rounding produced no root overflow, clipping, horizontal
  scrolling, or functional loss;
- exactly nine local API operations, schema `3c.3`, deterministic mock default,
  OpenAI competitor-summary-only scope, deterministic analyzers, and normalized
  current-run `cmp-*` / `fb-*` accepted evidence remain unchanged. Persistence
  stays metadata-only with no raw-upload or generated-snapshot retention, no
  browser storage, and no connector, URL fetching, live research, or automatic
  approval. Package/lockfile and Vitest config are unchanged; the Windows
  canonical command remains `npm test -- --run --maxWorkers=4`;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. No pull request, tag, or GitHub Release
  action occurred. The correction commit and its second push are reported in
  the completion handoff rather than self-recorded before they exist.

### Phase 4C-D0 pushed status

Phase 4C-D0 Authority Truth Extraction and GitHub-First Sources Policy is
complete. Implementation commit
`2b6191a2f21418e3b0233ce62a092825e6c3122c` was fast-forward merged into
`main` and the first push to `origin/main` succeeded. Immediately after that
push, local `main`, local `origin/main`, and remote `main` all resolved to the
implementation commit.

The authority hierarchy and historical ledger are now the pushed design.
GitHub-first repository authority and the Project Sources fallback policy are
active. Runtime behavior, schema `3c.3`, mock-default, optional OpenAI
competitor-summary-only behavior, provider/analyzer/evidence/storage contracts,
and tag state did not change. Ruff, mypy, pytest, frontend typecheck, frontend
tests, and frontend build were intentionally omitted because this slice changed
only Markdown authority/history documentation and no runtime, tests,
dependencies, commands, report/export behavior, data, assets, or configuration.

The final status-maintenance commit SHA is reported in the completion response
and must be resolved from GitHub in the next session rather than self-recorded
inside this commit.

### Phase 4C-D1 pushed status

Phase 4C-D1 Current Public and Reviewer Documentation Consolidation is complete.
Implementation commit `199714d75c752bf548962a095ab98b8714b72139`
consolidated `README.md`, `docs/architecture.md`, `docs/demo_walkthrough.md`, and
`docs/project-positioning.md`, was fast-forward merged into `main`, and was
pushed to `origin/main`. After the first push, local `main`, local
`origin/main`, and remote `main` all resolved to the implementation commit.

The slice changed only those four Markdown files. Link, heading/anchor, Mermaid,
terminology, stale-phrase, encoding, EOL, compression, complete-diff, and
`git diff --check` reviews passed. Ruff, mypy, pytest, frontend typecheck/tests,
and frontend build were intentionally omitted because runtime, tests,
dependencies, command contracts, report/export behavior, data, assets, and
configuration did not change. Public schema `3c.3`, mock-default, optional
OpenAI competitor-summary-only behavior, provider/analyzer/evidence/storage
contracts, and tag state remain unchanged.

### Phase 4C-D2 pushed status

Phase 4C-D2 Reviewer Asset and v0.6 Release Readiness is complete.
Implementation commit `30117e96e9293464c4462b6766569bda84519013` added
a real-browser React workspace capture, aligned the Streamlit-first README, and
linked the asset from the demo walkthrough. It was fast-forward merged into
`main` and pushed to `origin/main`; after that first push, local `main`, local
`origin/main`, and remote `main` all resolved to the implementation commit.

The implementation changed only `README.md`, `docs/assets/react-workspace.png`,
and `docs/demo_walkthrough.md`. Real-browser Custom preview/run in deterministic
mock mode, screenshot privacy/visual review, Ruff format/lint, mypy, 271 Python
tests, frontend typecheck, 63 frontend tests, production build, and diff checks
passed. Runtime behavior, public schema `3c.3`, mock-default and optional OpenAI
competitor-summary-only behavior, provider/analyzer/evidence/storage contracts,
and the historical `v0.5-portfolio-demo` target remained unchanged. The D2
implementation itself created no tag or GitHub Release. A later, separately
authorized release action created the annotated `v0.6-local-workspace` tag and
GitHub Release `v0.6 — Local Analysis Workspace`, both anchored at
`c2b5c7c3293324b69b8ee983b43271b87d8f45b7` (`docs: record Phase 4C-D2
delivery`). The final status-maintenance commit SHA is reported in the completion
response rather than self-recorded here.

### Phase 4C-D3 pushed status

Phase 4C-D3 — Repository Line-Ending and Codex Worktree Governance is
complete. Implementation commit `0ce953ce82e63d127c5a8288f2b77dc4150e513e`
established repository LF normalization and Windows Codex exact-edit and
worktree governance, was fast-forward merged into `main`, and was pushed to
`origin/main`.

`git add --renormalize .` was a no-op because index blobs were already LF; it
created no second implementation commit. The remaining 140 status-only `.M`
entries came from stale file-size/stat metadata after the approved CRLF-to-LF
working-tree conversion: all 140 filtered and raw tracked hashes matched the
index. A guarded alternate-index `git add -u -- .` and the single authorized
real-index `git add -u -- .` preserved the exact tree, blob OIDs, paths, modes,
stage map, binary hashes, and empty semantic diff while revalidating tracked
files and stat metadata and clearing status.

Ruff format/lint, mypy over 37 source files, 318 Python tests, frontend
typecheck, 119 frontend tests across nine files, production build, EOL
classification, full-diff review, and diff checks passed. Browser smoke was
intentionally omitted because this governance slice changed no runtime
behavior. Public schema `3c.3`, mock-default and optional OpenAI
competitor-summary-only behavior, provider/analyzer/evidence/storage
contracts, and the historical `v0.5-portfolio-demo` target remain unchanged.
No tag or GitHub Release was created.

### Phase 4C-D4 — Release History and Anchor Reconciliation pushed status

Phase 4C-D4 is complete, fast-forward merged, and first-pushed.

- implementation commit:
  `12f05536b0daa0b8c19fc2e72df0b283b89531e4`;
- sole implementation parent:
  `aa19b6b01d3a229a5656d9fcc6aef44ae5fbc2c6`;
- `main` fast-forwarded as `aa19b6b..12f0553`; the first push completed as
  `aa19b6b..12f0553  main -> main`; afterward local `main`, local
  `origin/main`, `git ls-remote origin refs/heads/main`, and GitHub pushed
  `main` all resolved to the implementation commit;
- direct GitHub and remote-ref verification confirmed Release
  `v0.6 — Local Analysis Workspace`, annotated tag `v0.6-local-workspace`, tag
  object `bcb75b91980df63ec89f3ee7c669626cd379ad5f`, and peeled target
  `c2b5c7c3293324b69b8ee983b43271b87d8f45b7` (`docs: record Phase 4C-D2
  delivery`); the first-pushed implementation commit is 18 commits beyond that
  target;
- the implementation changed only `PROJECT_HANDOFF.md`, `README.md`, and
  `docs/history/milestone_history.md`; Release/tag, repository-wide wording,
  Markdown structure, relative links, tables, SHA, encoding, EOL, complete-diff,
  and Git checks passed;
- Ruff, mypy, pytest, frontend typecheck/tests/build, and browser acceptance were
  intentionally omitted because this was a pure Markdown governance slice with
  no runtime, tests, dependencies, configuration, data, assets, command, report,
  or export change;
- no tag or GitHub Release was created, edited, deleted, moved, overwritten, or
  rebuilt by Phase 4C-D4; at that time `v0.5-portfolio-demo` remained at
  `cadd587c563d4c0af7eabece190b13a1dcdec899`, `v0.6-local-workspace` remained at
  `c2b5c7c3293324b69b8ee983b43271b87d8f45b7`, and no v0.7 or new Release had
  been approved. A later separately authorized release action created the current
  v0.7 tag and GitHub Release described above;
- public schema `3c.3`, mock-default behavior, optional OpenAI
  competitor-summary-only scope, exactly nine API operations, accepted
  backend-normalized current-run `cmp-*` / `fb-*` evidence, and all runtime,
  provider, analyzer, storage, and retention/privacy boundaries remain unchanged;
- this compact correction is docs/status-only; its own final pushed `main` SHA
  must be resolved from GitHub rather than recursively recorded here.

### Phase 4C-D5 — v0.7 Release Preparation pushed status

Phase 4C-D5 is complete, fast-forward merged, and first-pushed.

- implementation commit
  `49bd123b2d952b0e3ea1d5f966edec1720560f31`, with sole parent
  `189256b2756f8c128af3fdcd3f4d285a6231af30`;
- `main` fast-forwarded and the first push completed as
  `189256b..49bd123  main -> main`; afterward local `main`, local
  `origin/main`, `git ls-remote origin refs/heads/main`, GitHub API, and the
  GitHub connector all resolved to the implementation commit;
- the implementation changed only `README.md`,
  `docs/assets/releases/v0.7/react-manual-intake-workspace.png`,
  `docs/demo_walkthrough.md`, and `docs/project-positioning.md`;
- the public story now leads with the current Manual Intake-to-Custom workflow
  and metadata-only continuity, while preserving Streamlit as the shortest
  credential-free evidence proof and the earlier React image as a historical
  v0.6-era checkpoint;
- at the time of Phase 4C-D5, the v0.7 tag and GitHub Release had not yet been
  created; D5 prepared the preferred identity but did not create or approve a
  tag, Release, or pull request. A later separately authorized release action
  created annotated tag `v0.7-intake-continuity` and GitHub Release
  `v0.7 — Analyst Intake and Continuity`;
- Ruff format/lint, mypy over 37 source files, 318 Python tests, frontend
  typecheck, a focused rerun of one transient timeout plus a clean 124-test full
  frontend rerun, production build, Connected Chrome acceptance on 8011/5173,
  console review, PNG/hash/dimensions, Markdown link/heading, UTF-8 without BOM,
  LF-only, complete-diff, and Git checks passed;
- browser acceptance covered a checked-in Example, Manual Intake batch/review/
  blocker/filter/density/handoff behavior, deterministic Custom preview/run,
  metadata-only save, Project Records detail/delete, cancel/confirm saved-context
  replacement, and fresh local-file upload plus new Preview/Run. Chrome
  `filechooser.setFiles(...)` proved real browser upload, not native Windows
  picker interaction; no native Save As dialog was exercised;
- runtime behavior, public schema `3c.3`, mock-default behavior, optional OpenAI
  competitor-summary-only scope, exactly nine API operations, backend-owned
  normalized `cmp-*` / `fb-*` evidence, and all provider, analyzer, storage,
  retention, and privacy boundaries remain unchanged;
- the final status-maintenance commit is docs/status-only and its own pushed
  `main` SHA must be resolved from GitHub rather than recorded recursively here.

### Phase 4C-D6 — Release Authority and Phase 4 Closure pushed status

The Phase 4C-D6 implementation is complete, fast-forward merged, and
first-pushed.

- implementation commit
  `50cf3f0bd3bbf77737919af53450c43895edcaea`, with sole parent
  `708caad3a40cf64ba0ba70d930e79aa153af55f2`;
- `main` fast-forwarded and the first push completed as
  `708caad..50cf3f0  main -> main`; afterward local `main`, local `origin/main`,
  and `git ls-remote origin refs/heads/main` all resolved to the implementation
  commit;
- the implementation changed only `AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`,
  `docs/demo_walkthrough.md`, `docs/history/milestone_history.md`, and
  `docs/project-positioning.md`;
- the documentation now records live v0.7 Release authority, Phase 4 closure,
  four-category capability status, the proposed but unapproved Phase 5 direction,
  and the React/Streamlit/CLI/FastAPI delivery-surface strategy;
- public schema `3c.3`, deterministic mock default, optional OpenAI
  competitor-summary-only scope, deterministic analyzers, exactly nine local API
  operations, normalized current-run `cmp-*` / `fb-*` evidence, metadata-only
  project records, and no raw-input or generated-snapshot retention remain
  unchanged;
- repository-wide stale-phrase review, relative-link, heading hierarchy, table
  structure, Release metadata, UTF-8 without BOM, LF-only, complete-diff,
  attribute, and Git checks passed;
- Ruff, mypy, pytest, frontend typecheck/tests/build, and browser acceptance were
  intentionally omitted because this was a pure Markdown governance slice with
  no runtime, tests, dependencies, configuration, data, assets, command, report,
  or export change;
- No tag or GitHub Release was created, edited, moved, deleted, recreated, or
  republished. No pull request was created;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 5A-A1 — React Design System Foundation pushed status

Phase 5A-A1 is complete, fast-forward merged, and first-pushed.

- clean-baseline `npm test -- --run` twice produced 123 passes and one Manual
  Intake timeout while the focused test passed in 2.77 seconds; diagnosis found
  three independent full user flows synchronously combined in one test, with no
  missing await, race, leak, retry, skip, or production defect;
- test-only prerequisite `cf20688d3398bd3e86ad449f76a52e14a8f4f298` split
  those flows into single-contract tests without weakening assertions or changing
  production behavior; the focused file passed 20/20, the split regressions passed
  ten consecutive repetitions, and the original full command passed 126/126 three
  consecutive times before MUI installation;
- implementation `98c8f2c588a7d7289629e8ae05b11e0b97aaa154`, with sole
  parent `cf20688d3398bd3e86ad449f76a52e14a8f4f298`, added MUI 9.2.0
  plus required Emotion peers, a typed theme/CSS-variable foundation, external
  CSS/CSS Modules, shared status/card/button/alert primitives, an accessible MUI
  overwrite dialog, and the representative Custom Title field;
- `main` fast-forwarded and the first push completed as
  `6dfd155..98c8f2c  main -> main`;
- final gates passed: Ruff format/lint, mypy over 37 source files, 318 Python
  tests, frontend typecheck, 128 frontend tests across ten files, production
  build, dependency/static-style/EOL/diff review, and localhost browser acceptance
  on backend 8011/frontend 5173;
- browser acceptance covered four workspaces, keyboard tabs/focus, example run,
  Manual Intake filters/density/readiness/approved-only handoff, deterministic
  Custom preview/run, overwrite cancel/confirm, metadata-only Project Records,
  responsive layouts, 200% page scale without horizontal overflow, and real
  Chrome `filechooser.setFiles(...)` upload of the checked-in Trails 2-competitor/
  4-feedback fixtures; both browser consoles were warning/error-free, and the
  native Windows picker dialog was not exercised;
- the final bundle is 505.74 kB JavaScript (155.90 kB gzip) and 17.22 kB CSS
  (4.07 kB gzip); JavaScript gzip increased 76.63 kB from the pre-MUI baseline,
  below the approximately 150 kB review threshold;
- public schema `3c.3`, deterministic mock default, optional OpenAI
  competitor-summary-only scope, deterministic analyzers, exactly nine local API
  operations, normalized current-run `cmp-*` / `fb-*` evidence, metadata-only
  storage, no raw-input/generated-snapshot retention, and the v0.7 tag/Release
  remain unchanged. No pull request, tag, or Release was created;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 5A-A2 — Bounded Competitor Batch Entry pushed status

Phase 5A-A2 — Bounded Competitor Batch Entry is complete. Implementation commit
`b6261adcf89773ee5968198a01173f8671372442`, whose sole parent is the verified
`7914fe81b5904ce538cc48a3d27a481047c4bc74` baseline, was fast-forward merged
into `main`. The first push to `origin/main` succeeded from `7914fe8` to
`b6261ad`; local `main`, local `origin/main`, `ls-remote`, the GitHub REST API,
and the GitHub connector all then resolved the implementation commit.

- React Manual Intake now accepts atomic batches of at most 25 non-empty
  competitor rows with strict 7/8-tab-column parsing, canonical-header rejection,
  positional aggregate errors, semicolon-only multi-value handling, stable
  Candidate numbering/focus/filter/reset behavior, and no automatic approval,
  Preview, or Run;
- the existing feedback batch flow retains its parser and behavior while sharing
  the accessible MUI panel/input/button/alert presentation and external CSS
  Modules foundation;
- Ruff format/lint, mypy over 37 source files, 318 Python tests, frontend
  typecheck, 58 focused and 145 full frontend tests across ten files, production
  build, dependency/static-style/link/EOL/encoding/complete-diff checks, and
  `git diff --check` passed;
- localhost browser acceptance used backend `127.0.0.1:8011` and frontend
  `127.0.0.1:5173`; it covered valid 7/8-column input, arbitrary non-URL source
  text, duplicates/order, atomic validation and repair, header/25/26 boundaries,
  feedback regression, hidden-filter focus, reset, approved-only Custom handoff,
  390 px and 640 px constrained responsive layouts, unique IDs/ARIA, and a clean
  console. Actual browser 200% zoom and the native Windows picker were not
  exercised;
- the production bundle is 511.13 kB JavaScript (157.36 kB gzip) and 17.50 kB
  CSS (4.12 kB gzip), an increase of 5.39 kB JavaScript (1.46 kB gzip) and
  0.28 kB CSS (0.05 kB gzip) from the Phase 5A-A1 baseline;
- public schema `3c.3`, deterministic mock default, optional OpenAI
  competitor-summary-only scope, deterministic analyzers, exactly nine local API
  operations, normalized current-run `cmp-*` / `fb-*` evidence, metadata-only
  storage, no raw-input/generated-snapshot retention, and the v0.7 tag/Release
  remain unchanged. No pull request, tag, or Release was created;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`; its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 5A-A3A — Manual Intake Candidate Card and Field Migration pushed status

Phase 5A-A3A — Manual Intake Candidate Card and Field Migration is complete,
fast-forward merged, and first-pushed.

- implementation commit
  `6892199ca611afc050ab027a463ab543c9b5edc4`, with sole parent
  `ef236cc275742260cb2e46b85789b6b0b4f9528f`;
- `main` fast-forwarded as `ef236cc..6892199`; the first push completed as
  `ef236cc..6892199  main -> main`; afterward local `main`, local
  `origin/main`, `git ls-remote origin refs/heads/main`, GitHub REST, and the
  GitHub connector all resolved to the implementation commit;
- competitor and feedback candidate cards, their fields, real MUI Select review
  controls, analyst-only notes, readiness guidance, collapse/summary/remove
  actions, and Add actions now use the A1 MUI/shared-primitives and external
  CSS Modules foundation;
- `ManualIntakeWorkspace` continues to own candidate and density state, review
  and filter behavior, focus recovery, batch parsing, full-array blockers and
  handoff, overwrite confirmation, Preview-before-Run, reset, and all workflow
  orchestration; the extracted candidate cards remain controlled presentation
  components;
- test decomposition directly protects the component migration while retaining
  default Vitest file parallelism and the default timeout, with no retry, skip,
  timeout, pool, sequence, or concurrency override. Coverage is 7 candidate-card
  tests, 49 workspace tests, and 33 pure-helper tests; the 89-test focused gate
  passed, the 176-test full frontend suite passed three consecutive times, and
  five critical regression groups passed ten consecutive focused repetitions;
- frontend typecheck and production build passed. Ruff format/lint, mypy over
  37 source files, and 318 Python tests passed. Browser acceptance and real
  200% browser zoom passed; the native Windows picker was not exercised;
- the production bundle is 520.55 kB JavaScript (160.46 kB gzip) and 18.11 kB
  CSS (4.25 kB gzip);
- exactly nine local API operations, public schema `3c.3`, deterministic mock
  default, optional OpenAI competitor-summary-only scope, deterministic
  analyzers, normalized current-run `cmp-*` / `fb-*` evidence, metadata-only
  storage, and all evidence/storage/retention/privacy contracts remain
  unchanged;
- annotated tag `v0.7-intake-continuity` remains fixed at peeled target
  `708caad3a40cf64ba0ba70d930e79aa153af55f2`, and its GitHub Release remains
  unchanged. No pull request, tag, or Release action occurred;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Runtime gates are intentionally omitted
  for this Markdown-only correction; the A3A implementation gates recorded
  above were completed on the implementation tree. The correction's own final
  pushed `main` SHA must be resolved from GitHub rather than recorded
  recursively here.

### Phase 5A-A3B — Manual Intake Workspace Chrome and Review Controls Migration pushed status

Phase 5A-A3B — Manual Intake Workspace Chrome and Review Controls Migration is
complete, fast-forward merged, and first-pushed.

- implementation commit
  `ded0d7e0d08d78d9f8f62ef50ddfe39a9f32502e`, with sole parent
  `b47e464b83f3605d89c3a8709e364ec6c47ace3e`;
- `main` fast-forwarded as `b47e464..ded0d7e`; the first push completed as
  `b47e464..ded0d7e  main -> main`; afterward local `main`, local
  `origin/main`, `git ls-remote origin refs/heads/main`, and GitHub REST all
  resolved to the implementation commit;
- the implementation changed exactly nine files: four current public/reviewer
  docs (`README.md`, `docs/architecture.md`, `docs/demo_walkthrough.md`, and
  `docs/project-positioning.md`), `frontend/src/ManualIntakeWorkspace.tsx`,
  `frontend/src/ManualIntakeWorkspace.test.tsx`,
  `frontend/src/CustomAnalysis.test.tsx`, `frontend/src/styles.css`, and the new
  `frontend/src/styles/manual-intake-workspace.module.css`;
- Manual Intake intro/boundary chrome, Memory-only status, pressed-button
  filters and counts, filter summary, section headings and counts, density
  controls, filtered empty states, readiness/blockers, handoff/reset actions,
  and workflow status now use MUI/shared primitives and an external CSS Module.
  Filters remain `aria-pressed` buttons rather than tabs or radios;
- `ManualIntakeWorkspace` continues to own state, focus recovery, readiness,
  serialization, handoff, reset, and workflow orchestration. Backend analysis
  ownership and every API, evidence, storage, and export boundary are unchanged;
- verification completed on the exact implementation tree: Custom Analysis
  45/45, Manual Intake Workspace 47/47, Candidate Cards 7/7, three consecutive
  exact-default-parallel frontend suites at 175/175, TypeScript typecheck, Vite
  production build, Ruff format/lint, mypy over 37 source files, 318/318 Python
  tests, and static/style/UTF-8/LF/final-LF/diff checks;
- actual Chrome page zoom 200% acceptance passed through user-performed manual
  review. Connected Chrome automation could not reliably set or read
  browser-level zoom, and the built-in browser surface was unavailable; this is
  not recorded as a Codex automated 200% pass;
- exactly nine local API operations, public schema `3c.3`, deterministic mock
  default, optional OpenAI competitor-summary-only scope, deterministic
  analyzers, normalized current-run `cmp-*` / `fb-*` accepted evidence,
  metadata-only persistence, and no raw-input or generated Markdown/JSON
  snapshot retention remain unchanged;
- `.codex/environments/environment.toml` did not change. The user-triggered
  Environment Action root-resolution issue remains a separate future slice
  requiring explicit approval;
- annotated tag `v0.7-intake-continuity` and its GitHub Release remain
  unchanged. No pull request, tag, or Release action occurred;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Runtime gates are intentionally omitted
  for the Markdown-only correction because no runtime, test, dependency,
  configuration, data, asset, command, schema, report/export, or product
  behavior changed. The correction's own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Maintenance — Manual Intake Suite Timing Stabilization pushed status

Maintenance — Manual Intake Suite Timing Stabilization is complete,
fast-forward merged, and first-pushed.

- implementation commit
  `f0107111299816335ce82bde8dc8ece567707ffe`, with sole parent
  `0cf99c5e28388943c66147be8ce2452ceda3f46c`; `main` fast-forwarded and
  the first push completed as `0cf99c5..f010711  main -> main`; afterward
  local `main`, local `origin/main`, and
  `git ls-remote origin refs/heads/main` all resolved to the implementation
  commit;
- the test-only implementation changed only
  `frontend/src/ManualIntakeWorkspace.test.tsx`: one combined filter-focus
  scenario was split into two independent tests, and the 48-test suite has
  one explicit `30_000` ms timeout with no per-test timeout, retry, or
  command-line timeout override;
- verification passed with `48/48 × 5` consecutive exact file runs,
  `176/176 × 3` consecutive default-parallel full frontend suites, frontend
  typecheck and production build, Ruff format and lint checks, mypy over 37
  source files, 318/318 Python tests, and static UTF-8/LF/final-LF/diff
  checks;
- no runtime, API, schema, provider, analyzer, evidence, storage,
  report/export, or Environment behavior changed. The public schema remains
  `3c.3`; the deterministic mock remains the default; optional OpenAI remains
  limited to competitor-summary generation; all nine API operations remain
  unchanged. No pull request, tag, or Release action occurred;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Runtime gates are intentionally omitted
  for the Markdown-only correction because it changes no runtime, test,
  dependency, configuration, data, asset, command, schema, report/export, or
  product behavior. The correction's own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Maintenance — Windows Vitest Four-Worker Verification Contract pushed status

Maintenance — Windows Vitest Four-Worker Verification Contract is complete,
fast-forward merged, and first-pushed.

- validation commit `9ba4b91fdf05656d42fa6dd1c30ad6156a203c00`, with sole
  parent/baseline `58577e73e9200030e72cbde586e03d0b17fa9006`; the first push
  completed as `58577e7..9ba4b91  main -> main`, after which local `HEAD`,
  local `main`, local `origin/main`, and live remote `main` all resolved to the
  validation commit;
- the Windows full-suite contributor contract is
  `npm test -- --run --maxWorkers=4`; the Frontend quality Action uses
  `npm.cmd test -- --run --maxWorkers=4`. The default pool, file parallelism,
  assertions, retry, and timeout behavior remain unchanged;
- validation before the primary-main closure passed three current-worktree
  `176/176` full suites in 87.61, 96.64, and 94.66 seconds, the exact Frontend
  quality Action body at `176/176` in 91.43 seconds, and an equivalent
  four-worker diagnostic sample at `5/5`;
- the first post-merge primary-main typecheck failed because local
  `node_modules` lacked lockfile-declared `@mui/material`. The existing
  lockfile was rehydrated with `npm ci --no-audit --no-fund`, adding 223
  packages without changing `package.json` or `package-lock.json`; the
  dependency remained `@mui/material@9.2.0`, and typecheck then passed;
- the first post-merge four-worker suite passed `175/176`: the sole failure was
  `CustomAnalysis.test.tsx:791`, which ran for 5.608 seconds and exceeded the
  existing default 5000 ms test timeout. It had no assertion, worker/RPC, or
  `onTaskUpdate` failure. The one authorized unchanged retry then passed all
  11 files and `176/176` tests in 95.17 seconds with exit code 0 and no
  assertion failure, test timeout, worker/RPC error, `onTaskUpdate`, or other
  unhandled error;
- after the retry, production build passed with 573 modules in 3.48 seconds;
  output was 0.42 kB HTML, 20.79 kB CSS (4.57 kB gzip), and 524.34 kB
  JavaScript (161.07 kB gzip), with only the existing over-500 kB chunk
  warning. Ruff format checked 64 files, Ruff lint passed, mypy passed over 37
  source files, and all 318 Python tests passed in 146.48 seconds with the
  existing Starlette/httpx deprecation warning. Git diff/static, dependency-
  tree, manifest-hash, process-hygiene, and worktree-isolation checks passed;
- the following five lifecycle surfaces were covered by the one-time governance
  exception and were not reported as passed: Fresh-worktree automatic Setup,
  Actual Action UI invocation, Action UI variable injection, UI-terminal
  Ctrl+C, and Task-end automatic Cleanup.
  Not independently verified due to Codex local-unpushed-commit worktree and
  Environment lifecycle limitations.
- package and lockfile contents and dependency versions did not change. Vitest
  config, pool, file parallelism, timeout, retry, skip, non-Windows behavior,
  product runtime, API, public schema `3c.3`, provider, analyzer, evidence,
  storage/privacy, and report/export contracts remain unchanged. A4 remains
  uncommitted and unmerged in its isolated worktree. No pull request, tag, or
  GitHub Release action occurred;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Runtime gates were not rerun solely for
  this Markdown-only correction; the implementation-tree results are recorded
  above. The correction's own final pushed `main` SHA must be resolved from
  GitHub rather than recorded recursively here.

### Maintenance — Codex Environment Manual Action Root Resolution Hardening pushed status

Maintenance — Codex Environment Manual Action Root Resolution Hardening is
complete, fast-forward merged, and first-pushed.

- implementation commit
  `ef998b8f7028c575cccc64392e7efdcee8f6b817`, with sole parent
  `8b4f7cf617dd16c2514586ff507d97ce862f8ce9`; `main` fast-forwarded from
  `8b4f7cf` to `ef998b8`, and the first push succeeded. Afterward local `main`,
  local `origin/main`, `git ls-remote origin refs/heads/main`, and GitHub all
  resolved to the implementation commit;
- the config-only implementation changed only
  `.codex/environments/environment.toml`. `Python quality checks`, `Frontend
  quality checks`, `Run Streamlit`, `Run FastAPI — Acceptance (No Reload)`,
  and `Run React` now use one fail-closed repository-root resolution contract:
  a nonblank `CODEX_WORKTREE_PATH` is authoritative; a blank or whitespace
  value falls back to the current PowerShell working directory; the selected
  path is resolved and checked as a filesystem directory with `.git`,
  `pyproject.toml`, and Action-specific markers;
- Setup, Cleanup, Action ordering, ports, and `Check local services` are
  unchanged. FastAPI remains no-reload on `127.0.0.1:8011`; React remains
  strict-port on `127.0.0.1:5173` with a process-local backend origin;
- complete diff, TOML parsing, UTF-8 without BOM, LF/final-LF, trailing-
  whitespace, secret/machine-path, and root-resolution matrix checks passed.
  Exact tracked Python and Frontend bodies passed Ruff format/lint, mypy over
  37 source files, 318/318 Python tests, frontend typecheck, 176/176 frontend
  tests, and production build. Exact FastAPI, React, Streamlit, local-services,
  service-health, proxy-health, and Cleanup bodies passed, and ports 8011,
  5173, and 8501 could be rebound after cleanup;
- the user explicitly approved a one-time validation exception. Automatic
  fresh-task Setup, actual Codex Action UI execution, real Action-terminal
  Ctrl+C graceful shutdown, and automatic task-end Cleanup were not
  independently verified. Codex App probes routed model workspace, terminal
  workspace, selected branch, and Environment lifecycle inconsistently;
  programmatic Windows `CTRL_C_EVENT` did not terminate the three process
  groups and is not equivalent to real Action-terminal Ctrl+C. These are
  client/lifecycle evidence blockers, not tracked command-body failures;
- public product behavior, exactly nine API operations, schema `3c.3`,
  deterministic mock default, optional OpenAI competitor-summary-only scope,
  providers, analyzers, evidence, storage/privacy, and report/export contracts
  remain unchanged. No pull request, tag, or GitHub Release action occurred;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Ruff, mypy, pytest, frontend
  typecheck/tests/build, and browser acceptance are intentionally omitted—not
  passed—for this Markdown-only correction. Its own final pushed `main` SHA
  must be resolved from GitHub rather than recorded recursively here.

### Codex Windows Environment Hardening pushed status

Codex Windows Environment Hardening is complete, fast-forward merged, and
first-pushed.

- implementation commit
  `5a85baa468b6451cee5ec3ff7269873ae55c77b3`, with sole parent
  `9015a4112215aac7e6a9ad710dd0adc7cdf19856`; `main` fast-forwarded as
  `9015a41..5a85baa` and the first push completed as
  `9015a41..5a85baa  main -> main`; local `main`, `origin/main`,
  `git ls-remote`, GitHub REST, and the GitHub connector all resolved to the
  implementation commit;
- the config-only implementation changed only
  `.codex/environments/environment.toml`. Setup now uses a worktree-local
  `.venv`, editable `.[dev]` installation, import smoke, and frontend
  `npm ci`;
- the Python quality Action uses the worktree `.venv` and unique `C:\tmp`
  mypy/pytest paths. FastAPI acceptance uses port `8011`, `--app-dir`, and
  no reload; React uses backend `8011`, port `5173`, and `--strictPort`.
  The Environment also provides a local-services check and generated-artifact
  Cleanup;
- clean-worktree validation proved pre-existing automatic Setup artifacts,
  editable distribution metadata, and imports from the current worktree.
  Ruff format/lint, mypy over 37 source files, 318 Python tests, frontend
  typecheck, 176 frontend tests, production build, FastAPI/React plus
  backend/frontend/proxy health, and Cleanup exact-body validation passed;
- runtime validation used exact Action command bodies with process-local
  `CODEX_WORKTREE_PATH` injection. Action UI clicking, Action UI variable
  injection, UI-terminal Ctrl+C behavior, and task-end automatic Cleanup were
  not independently validated;
- public product behavior, API, schema, providers, analyzers, evidence,
  storage/privacy, and Release state did not change. Public schema remains
  `3c.3`, deterministic mock remains default, and optional OpenAI remains
  competitor-summary only. No pull request, tag, or Release action occurred;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must
  be resolved from GitHub rather than recorded recursively here.

### Codex Environment Repository Workflow Governance pushed status

Codex Environment Repository Workflow Governance is complete, fast-forward
merged, and first-pushed.

- implementation commit
  `48e4e6bb005467b6f9f0ba51b1d68d672522ad79`, with sole parent
  `0194709c5cad3d2e1313490741bb3c923c7d14e8`; `main` fast-forwarded and the
  first push completed as `0194709..48e4e6b  main -> main`; local `main`,
  `origin/main`, `git ls-remote`, and GitHub all resolved to the implementation
  commit;
- the governance-only implementation changed only `AGENTS.md`, adding the
  tracked Codex Environment repository workflow for generated configuration,
  repository-shared versus personal-only settings, proportional verification,
  explicitly authorized config-only validation commits, fresh-worktree
  acceptance, detached validation worktrees, `CODEX_WORKTREE_PATH` evidence
  distinctions, and ordinary Git authorization and follow-through;
- complete diff, UTF-8 without BOM, LF/final-LF/trailing-whitespace, TOML
  parse, secret/machine-specific-path, and Git checks passed. Ruff, mypy,
  pytest, frontend typecheck/tests/build were intentionally omitted—not passed
  because the implementation was Markdown-only governance;
- public product behavior and current stable boundaries did not change:
  exactly nine API operations, schema `3c.3`, deterministic mock default,
  optional OpenAI competitor-summary-only scope, deterministic analyzers,
  normalized current-run `cmp-*` / `fb-*` accepted evidence, metadata-only
  storage/privacy, and no raw-input or generated-snapshot retention.
  `v0.7-intake-continuity` tag and GitHub Release state remain unchanged. No
  pull request, tag, or Release action occurred; A3B remains unapproved;
- this compact status correction changes only `PROJECT_HANDOFF.md` and
  `docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
  resolved from GitHub rather than recorded recursively here.

### Phase 4C-C12 — React Ephemeral Manual Mapping Workbench pushed status

Phase 4C-C12 — React Ephemeral Manual Mapping Workbench is complete. It was
previously recorded without a C-number as React Ephemeral Manual Mapping
Workbench. Implementation commit
`d7e71d2780f39169322dbd558503c44bfad6ba90` was fast-forward merged into
`main` and pushed to `origin/main`. After the first push, local `main`, local
`origin/main`, and GitHub pushed `main` all resolved to the implementation
commit.

The frontend-only runtime slice adds volatile competitor and feedback mapping
candidates, explicit human review states, approved-only deterministic in-memory
CSV File handoff into Custom Analysis, and a required fresh backend preview
before run. It adds no backend/API, persistence, browser storage, connector, URL
fetching or validation, scoring, automatic approval, schema, provider, analyzer,
evidence, report/export, tag, or GitHub Release behavior.

Ruff format/lint, mypy over 37 source files, 98 focused and 318 full Python
tests, frontend typecheck, 96 frontend tests, production build, complete diff
review, and diff checks passed. Connected Chrome core smoke and upload automation
passed; the user-performed real Chrome downloads passed. Connected-Chrome
automated download event/disk detection remained blocked, and no automated
download-to-disk or native Save As coverage is claimed.

### Phase 4C-C13 pushed status

Phase 4C-C13 — Manual Intake Feedback Batch Entry is complete. Implementation
commit `406f64aad38b319cd66edb510b4212fc4522dca0` was fast-forward merged into
`main` as `716bacd..406f64a`. The first push succeeded as
`716bacd..406f64a  main -> main`. After that push, local `main`, local
`origin/main`, remote `main`, and GitHub pushed `main` all resolved to the
implementation commit.

The frontend-only runtime slice adds atomic tab-separated feedback batch entry
to React Manual Intake. Each non-empty line maps to one feedback Candidate. The
parser splits on the first tab; trims label and feedback boundaries; preserves
subsequent tabs, input order, and duplicates; ignores blank lines; and accepts
at most 50 non-empty records. Malformed input returns all applicable
line-numbered errors with zero partial append. Successful rows append as
unapproved Candidate rows, with no automatic approval, Preview, or Run.

Batch entry makes no standalone backend request and adds no candidate
persistence, browser storage, filesystem storage, or API operation. The API
remains exactly nine operations, public schema remains `3c.3`, and storage
manifest/run versions remain `1`. Provider, analyzer, evidence, report, and
storage-version contracts are unchanged. Accepted evidence remains
backend-normalized current-run `cmp-*` / `fb-*`; Candidate, Approved for mapping,
Deferred, Excluded, and analyst notes remain non-evidence.

Ruff, mypy, 22 focused frontend tests, 107 full frontend tests, 318 Python
tests, frontend typecheck, production build, diff checks, and Connected Chrome
acceptance passed. Browser acceptance used backend `127.0.0.1:8011`. Download
controls were observed, but no download was triggered and no disk-download or
native Save As verification is claimed. No tag or GitHub Release action
occurred.

## Current product state

The approved future product direction is an automatic, evidence-backed market
research report from a selected game: **Select game → Generate report → Inspect
evidence → Download/reopen → optionally refine**. G1 ships the bounded offline
foundation for checked-in synthetic packets, deterministic
`src-*` → `fact-*` → `claim-*` traceability, and optional bounded LLM extraction
and primary selection. G4 ships one selected exact-ID IGDB current-response profile
report; G9B adds one separately invoked limited report over that reacquired profile
plus an explicitly reviewed fixed Steam Store product page. G9B.2 adds the exact
local Chrome/Edge user-completed age-gate continuation through a paired React
capsule without challenge automation or browser-session import. G9B.3.1 makes the
shared direct/capsule parser accept one exact first-nonempty About marker followed
by ordered content headings while retaining fail-closed structural rejection.
G11A adds an isolated provider-neutral identity-match technical preview, and G11B
adds its separately explicit exact-QID Wikidata-only current-response report for a
selected Wikidata-only match. G0 remains planning authority for broader controlled
live-source coverage, end-to-end multi-source orchestration, refinement, reopening,
and latest-five public report history; those broader capabilities are not current
runtime.

The shipped product is a portfolio-grade, productizable, evidence-backed game-
market intelligence assistant for bounded manually supplied inputs. It remains
an offline-default modular monolith, not a live research agent or production
platform. Manual Intake is the current preparation workflow and is planned to
become correction, refinement, private-input, and analyst override rather than
the future primary journey.

Current positioning:

- the G1 CLI turns one checked-in synthetic source packet into a separately
  validated, citation-complete automatic Markdown/JSON report foundation;
- the React primary route can generate the unchanged selected IGDB profile report
  or, after an explicit zero-request Steam binding, a separate limited two-source
  current response with no persistence or representative-market claim; an exact
  eligible age-gate outcome may continue only through the explicit paired local
  Chrome/Edge handoff and distinct browser-assisted result;
- a separate explicit G10B action can add bounded recent English and Simplified-
  Chinese player-feedback samples to that exact profile/store object; it publishes
  aggregate English paraphrases and count-only coverage, not representative-market
  evidence, and retains no raw review or report history;
- an isolated Advanced technical preview can aggregate current IGDB/Wikidata
  identity candidates, hold one volatile provider-neutral selection, explicitly
  generate a one-source Wikidata-only report when the match is Wikidata-only, or
  generate a conflict-aware combined/partial report from a combined match;
- small, traceable competitor and player-feedback inputs become a
  decision-ready brief;
- normalized evidence and citation validation make claims inspectable;
- deterministic analysis plus a narrow provider boundary keeps the workflow
  reproducible;
- Streamlit, CLI, FastAPI, and React are delivery layers over shared Python
  services rather than separate analysis implementations;
- current product usability is preferred over extra portfolio polish unless a
  slice explicitly selects reviewer/interview work.

## Current runtime surfaces

### Shared analysis paths

The checked-in Hades and Trails example packs and bounded custom inputs use the
same ingestion, normalization, analysis, citation-validation, report, and export
boundaries.

The workflow accepts:

- competitor CSV, including optional `source_type` metadata;
- player-feedback TXT or CSV, including optional supplied source metadata;
- title and optional target market, platforms, genre, audience, and business
  question;
- checked-in Hades and Trails example packs.

The shared pipeline:

1. validates and normalizes inputs into stable `cmp-*` and `fb-*` evidence;
2. derives the competitor comparison matrix;
3. invokes the selected competitor-summary provider;
4. derives deterministic player themes, opportunities/risks, recommendation
   candidates, and executive snapshot;
5. validates citations;
6. derives `evidence_audit` and `source_register`;
7. renders Markdown and serializes public JSON schema `3c.3`.

### Streamlit

Streamlit supports:

- Hades and Trails example-pack selection;
- bounded Custom upload analysis;
- display-safe Custom input preview/review;
- starter template downloads;
- current-result Markdown/JSON downloads;
- optional explicit-root metadata-only local project records for completed
  Custom runs;
- save, list, view, and delete of storage-owned records;
- display-safe C5 input review metadata when available;
- Streamlit-only C6 saved context restoration before required fresh re-link /
  re-upload and rerun through `run_custom_analysis()`.

Streamlit does not run analysis automatically from saved metadata and does not
retain raw uploads or generated snapshots.

### CLI

The CLI supports:

- `examples list`;
- `examples run hades`;
- `examples run trails-first-chapter`;
- backward-compatible `sample` and `custom`;
- `custom-preview` for display-safe factual review without analysis;
- optional explicit-root persistence for completed `custom` runs through
  `--save-project --project-storage-root <path>`;
- `projects list`, `projects show`, and `projects delete`.

The CLI does not provide project load/rerun or full project management.

### Local FastAPI wrapper

The local-only FastAPI wrapper exposes exactly twenty-three current method/path
operations:

- `GET /api/health`;
- `GET /api/examples`;
- `POST /api/examples/{example_id}/run`;
- `GET /api/research-report-examples`;
- `POST /api/research-report-examples/{example_id}/run`;
- `POST /api/research-reports/igdb-game-profile`;
- `POST /api/research-reports/igdb-steam-store-profile`;
- `POST /api/research-reports/igdb-steam-store-profile/user-page`;
- `POST /api/research-reports/igdb-steam-store-player-feedback`;
- `POST /api/research-reports/igdb-steam-store-player-feedback/user-page`;
- `POST /api/research-reports/wikidata-game-profile`;
- `POST /api/research-reports/igdb-wikidata-game-profile`;
- `POST /api/custom/preview`;
- `POST /api/custom/run`;
- `POST /api/source-candidates/steam-news/fetch`;
- `POST /api/game-identities/resolve`;
- `POST /api/game-identities/wikidata/resolve`;
- `POST /api/game-identities/matches/resolve`;
- `POST /api/projects`;
- `GET /api/projects`;
- `GET /api/projects/{project_id}`;
- `GET /api/projects/{project_id}/runs/{run_id}/decision-context`;
- `DELETE /api/projects/{project_id}`.

The original health, Examples, and Custom operations retain their existing
analysis contracts. G2 owns only the no-store checked-in research-report example
catalogue and explicit run operations; the run calls the existing G1 service and
returns one validated current response under the 1 MiB successful-envelope cap.
G4 owns only the no-store selected exact-ID IGDB game-profile report operation. It
preflights configured automatic-report OpenAI, reacquires and strictly projects one
bounded IGDB source through a token/validate/Games/revoke lifecycle, completes
cleanup before the shared G1 publication core and selected-profile extractor,
and returns one validated current response without source-snapshot, report-history,
or Project Record persistence. G9B owns only the no-store selected IGDB +
explicitly bound Steam Store limited-report operation. It completes the same IGDB
lifecycle and
cleanup first, then one fixed bounded Steam Store GET and strict title projection,
and invokes the generic core once over exactly two ordered Source Records under an
18-draft cap and required-Steam-fact rule. Failure is atomic and no HTML, source
snapshot, binding, Project Record, or report history is retained. G9B.2 owns only
the strict no-store user-page begin/submit/cancel operation, one app-instance grant/
pairing coordinator, and the local Chrome/Edge explicit active-tab bridge. Its
submit reuses the production Steam parser and the same generic core after request-
scoped capsule projection and exact-ID IGDB cleanup; it adds no source family,
schema, persistence, history, or provider-call budget.
G10B owns the separate no-store direct bilingual player-feedback operation and its
capability-isolated user-page continuation. The source makes four fixed recent
English/Simplified-Chinese positive/negative requests with pair-level atomicity;
valid responses contain two, four, or six ordered Source Records. Deterministic
projection and a private 32-draft multi-reference trust boundary publish only
aggregate English paraphrases and count-only coverage. G9B/G9B.2 and the production
WebExtension are unchanged; raw bodies, raw reviews, pairings, and reports remain
volatile, and there is no history, persistence, representative-market meaning, or
live-provider acceptance.
G11A owns only the strict provider-neutral identity-match aggregate operation and
Advanced technical preview with one volatile selection. G11B owns only the
separate no-store exact-QID Wikidata game-profile report operation for a selected
Wikidata-only match. G11C owns only the separate no-store combined IGDB +
Wikidata game-profile report operation for a selected combined match. It freshly
revalidates both exact source-local identities, permits truthful one-source
partial publication after an ordinary source failure, and publishes bounded
release-date, platform, and game-mode comparisons only when the associated
source-local facts completely represent the compared values. Neither operation
retains raw responses, source snapshots, report history, or Project Records.
The sole current-analysis Source Candidate acquisition operation is the fixed,
public, bounded, no-store A1
Steam News candidate fetch. The separate no-store C1 identity operation uses
strict request/response models, one explicit IGDB adapter, Model D cleanup-before-
publish, and a process guard/latch. E3 adds a separately explicit no-store
credential-free Wikidata identity operation with its own strict contract and
process guard; neither identity helper creates evidence or persists content. The
five project-related operations require an explicit backend startup
`GMI_PROJECT_STORAGE_ROOT` and
reuse `ProjectPersistenceService`. Create remains metadata-only when
`decision_continuity_capture` is absent. When it is present, completed Custom
context is canonicalized once before both manifest construction and private
projection; a legitimately omitted value uses the existing Custom-upload fallback.
The manifest, run, snapshot, and decision are validated as one complete bundle in
staging before atomic publication. A rejected new create leaves no published
record; the narrow post-publication response-mapping safeguard removes only the
exact newly created manifest/run bundle and never an idempotent replay.

Create remains one operation and is idempotent by one client-generated capture
UUID. Ordinary list/show remains display-safe, and its non-sensitive availability
flag is true only when the complete private bundle passes the same version,
identity, relationship, and semantic validation as the explicit read. The
explicit decision-context read is the sole sensitive read and sets
`Cache-Control: no-store`. There is no separate decision write operation,
history-list endpoint, snapshot URL, replay API, or comparison API. Project
responses retain the same `data` / `warnings` / `errors` envelope. Blank/unset
returns `persistence_root`; controlled record failures return `project_record`.

### React workspace

The Vite React + TypeScript workspace under `frontend/` now contains one
default continuous `Research a game` path and one secondary `Advanced
tools` area. Initial mount requests health only:

- the primary route keeps the sole E5/C1 identity owner, exact existing identity
  requests, explicit confirmation, the automatic-report-only volatile selected
  IGDB object, a zero-request reviewed Steam binding and monotonic composite
  revision, zero-request Continue focus, separate one-source/composite Generate
  actions, and only compatible selected current reports;
- Advanced opens with exactly Manual research, Custom analysis, Saved analysis
  records, and Examples and technical demos. Opening the overview or ordinary back
  navigation makes no request and writes no URL/history/browser-storage state;
- Manual research keeps the existing candidate, review, objective, draft, Steam
  News, mapping, and handoff owners. Draft discovery begins only on its first
  explicit entry, and its material feeds Custom Analysis rather than refining the
  automatic profile report;
- Custom Analysis preserves fresh-file preview/run, staleness, downloads, reset,
  completed-run save, and the existing metadata-default / explicit D1 continuity
  path across primary/Advanced round trips;
- Saved analysis records lazily mounts Project Records on first explicit entry and
  remains existing Custom Analysis metadata plus separately opened read-only D1
  decision context—not automatic-report history;
- Examples and technical demos exposes three explicit leaves. Analysis examples
  alone lazily loads Hades/Trails; Automatic report technical demo alone lazily
  loads the checked-in synthetic catalogue; Game match technical preview alone
  resolves provider-neutral matches and owns volatile selection. None auto-runs,
  selection alone sends no report request, and only an explicit eligible
  Wikidata-only Generate action invokes G11B;
- selected one-source, selected composite, selected Wikidata-only, and checked-in
  automatic-report results retain strict discriminated compatibility, while each
  surface displays only its applicable result. Same-object failure preserves the
  prior result; changed selection/composite revision aborts and clears stale work.
  Report/Evidence/Markdown/JSON, section/Top-finding/inspector focus, and current-
  response-only download contracts remain shared and storage-free;
- `CompletedResultPanel` remains the authoritative current-analysis live
  shortlist/triage owner, with its narrow current-state capture available only for
  an explicit save;
- Project Records retains refresh/list/show/delete for display-safe local metadata,
  a non-sensitive per-run decision-continuity availability flag, and explicit
  `Open saved decision` with no prefetch followed by a historical read-only
  renderer with no rerun, edit, resave, download, compare, or live-triage injection;
- safe context, reference labels/metadata, completed-run metadata, and C5 review
  metadata with an older metadata-only record fallback;
- explicit saved-context and Manual Intake handoffs that confirm overwrite of
  non-empty Custom state, clear prior files/preview/results, and require a new
  current preview before run;
- one frozen save mode, capture UUID, and payload per save attempt, duplicate-
  submit protection, and retry with the same frozen attempt after safe failure;
- save-pending edit/reset/handoff guards while completed results and current
  response downloads remain available;
- explicit deletion confirmation, post-delete refresh/selection cleanup, strict
  response guards, and project/run-switch plus create/list/show/decision-read/
  delete/handoff abort, late-response, and race protection.

Manual Intake keeps current candidates, review states, and analyst-only notes
authoritative in React process memory. C1 optionally retains one explicit,
strictly validated saved browser draft after page-session privacy consent without
autosave or automatic Restore. Phase 5A-A2 adds a pure 7/8-column tab-separated competitor
parser with a fixed field order, no-header guard, semicolon-only Platforms and
Differentiators splitting, aggregate atomic errors, and a 25-non-empty-record
maximum. Arbitrary non-empty Source URL text is copied without fetch or
validation. Phase 4C-C13 feedback parsing retains its first-tab
`<source label><TAB><feedback>` contract, order/duplicate preservation, atomic
validation, and 50-record maximum. Both paths append only unapproved Candidate
rows. Phase 5A-A7 adds independent explicit competitor CSV and feedback TXT/CSV
imports through a dependency-free strict UTF-8 parser. Selection alone does not
read. Import is atomic, preserves order and duplicates, allocates fresh IDs only
at commit, makes zero requests, and appends expanded, unselected Candidate rows
without retaining the File or import history. Phase 5A-A3A renders both candidate
types through controlled MUI cards,
fields, Select review controls, notes, readiness, summaries, and actions with
external CSS Modules while `ManualIntakeWorkspace` retains state, focus, and
workflow ownership. Phase 5A-A4 adds controlled visible-card selection and
confirmed atomic Candidate/Approved for mapping/Deferred/Excluded actions. Its
Approved planner fails closed with all exact missing-field blockers, and all
selection/action state remains process-memory-only. Phase 4C-C15 adds one shared
All/Candidate/Approved for
mapping/Approved with
blockers/Deferred/Excluded presentation filter across both candidate arrays.
Counts are combined; original candidate numbers remain stable; Approved with
blockers is derived only from incomplete Approved for mapping rows and is not a
fifth review state. Filtered rendering and hidden-new-row announcements do not
mutate candidate values, review decisions, readiness, blockers, or handoff input.
Draft actions perform zero backend requests and never Preview or Run. Only
complete rows later approved for mapping enter deterministic `competitors.csv`
and `player_feedback.csv` Files; notes and other review states are excluded, and
the handoff still requires a fresh successful Preview before Run. Manual Intake
performs no URL validation, scoring, or automatic approval. Its one browser-local
saved draft is explicit, isolated from Project Records, and remains planning
material rather than evidence or analysis input. Only existing backend ingestion
can create `cmp-*` or `fb-*` evidence.

React generally does not read externally selected File contents. The sole
exception is an explicit, bounded, Manual Intake-only local candidate import
action used to create non-evidence Candidate rows. Custom Analysis continues not
to read File contents and keeps request-scoped File references for backend
preview/run. The browser does not receive the configured root, full paths,
internal references, raw inputs, or generated outputs; backend ingestion and
analysis remain authoritative.

Metadata-only completed-run save sends only title/context, display-safe upload
labels, C5 review facts, and safe run metadata. With explicit D1 opt-in, save-time
capture additionally sends the validated public export and frozen current triage
so the backend can derive one private immutable shortlisted/reference-evidence
projection; it does not retain a full report snapshot. Neither handoff is project
load, saved-file recovery, automatic preview/run, rerun, or live snapshot restore.
Current files, preview, live result, and downloads are not restored through the
context handoff. React still cannot edit arbitrary records, retain Custom/result
browser snapshots, or recover/download saved outputs; the single Manual Intake
draft does not widen those boundaries.

## Current architecture boundaries

The Python application remains a modular monolith. Delivery layers call shared
service and ingestion boundaries:

```text
Streamlit / CLI / FastAPI
        -> example registry or custom preview/ingestion
        -> shared analysis service
        -> deterministic analyzers + narrow provider boundary
        -> citation validation
        -> Markdown renderer + JSON 3c.3 export

CLI / G2 FastAPI example run
        -> checked-in research-report registry
        -> shared G1 automatic-report service
        -> automatic_research_report_v1 Markdown/JSON current response

React
        -> current-memory Manual Intake + one explicit browser-local saved draft
        -> twenty-three current local FastAPI operations only
        -> G2 current-response report/evidence/download view with no storage edge
        -> G4 selected exact-ID IGDB one-source report with no storage edge
        -> G9B volatile Steam binding + limited two-source report with no storage edge
        -> G9B.2 explicit Chrome/Edge capsule -> React -> eighteenth route; no persistence edge
        -> G10B direct bilingual sample -> nineteenth route; no persistence edge
        -> G10B capability-matched browser continuation -> twentieth route; no persistence edge
        -> G11A provider-neutral match preview -> operation 21; no persistence edge
        -> G11B exact-QID Wikidata report -> operation 22; no persistence edge
        -> G11C IGDB + Wikidata combined/partial report -> operation 23; no persistence edge
        -> analysis paths or metadata-default project create + optional continuity
        -> display-safe list/show/delete + one explicit sensitive decision read
        -> no duplicated analysis, evidence interpretation, or backend storage path
```

Persistence ownership remains `ProjectPersistenceService -> LocalJsonStorage`.
CLI/Streamlit may write explicit-root metadata only. FastAPI/React project create
is metadata-only by default and may explicitly publish one private project/run/
snapshot/decision bundle; ordinary list/show/delete remains display-safe, and the
run-scoped decision-context operation is the sole sensitive read. D1 adds no
second analysis path and does not change public Markdown or JSON `3c.3` exports.
These boundaries are not raw input storage, general generated snapshot storage,
full report archival, or a project load engine.

See [docs/architecture.md](docs/architecture.md) for the current module and
execution flow.

## Evidence and output contracts

- Accepted evidence is limited to normalized `cmp-*` and `fb-*` records.
- Provider claims and all deterministic analysis outputs are citation-validated
  before render or export.
- User-supplied project context is scoping information, not observed evidence.
- Preview and saved-record review metadata is display-only and not analysis
  input.
- `analysis_trace` is safe reproducibility metadata, not evidence.
- `executive_snapshot` is derived from already validated analysis outputs.
- `evidence_audit` is citation coverage, not scoring or readiness assessment.
- `source_register` is supplied source-metadata grouping, not evidence,
  credibility scoring, ranking, or validation.
- Markdown labels player themes, opportunities/risks, recommendation candidates,
  and executive snapshot items as analysis/inference.
- Public JSON schema remains `3c.3` and includes normalized inputs, safe provider
  metadata, `analysis_trace`, `executive_snapshot`, `evidence_audit`,
  `source_register`, and rendered Markdown.
- Public contracts contain no credential, token, or secret fields.

## Persistence and privacy boundary

Implemented explicit-root project-record persistence is metadata-only by default:

- CLI save/list/show/delete and Streamlit Custom save/list/view/delete remain
  metadata-only;
- backend-configured create remains metadata-only when continuity is absent;
- React completed-run save defaults to metadata-only, with Project Records review
  and confirmed deletion;
- optional compact display-safe input review metadata remains display-only; and
- Streamlit saved context restoration still requires mandatory fresh re-upload.

An explicit React opt-in may instead publish one private immutable decision-context
projection with the initial project capture. Its sidecars contain only shortlisted
generated items, analyst decision data, safe scope/trace, and referenced normalized
`cmp-*` / `fb-*` evidence. They are plaintext JSON with no application-layer
encryption, automatic TTL, or secure-erase guarantee. Retention lasts until
explicit project or internal run deletion; backups and cloud-synced folders remain
outside application control. Ordinary list/show remains display-safe, and private
content is returned only through the explicit run-scoped decision-context read.

Separately, Manual Intake supports exactly one optional, explicitly user-saved
browser-local draft for limited recovery and continuity. The current in-memory
workspace remains authoritative; the draft is not Project Records storage,
evidence, or analysis input.

Project Records and D1 sidecars do not retain:

- raw uploaded bytes or copied input files;
- full local file paths;
- complete normalized datasets;
- complete public JSON or rendered Markdown;
- full report exports or unshortlisted items; or
- secrets or raw provider responses.

Saved review metadata remains display-only and cannot become analysis evidence.

## Provider behavior

1. Mock mode is the default and requires no credential or network call.
2. OpenAI mode must be explicitly selected and configured.
3. Missing configuration or provider failure produces an actionable error; the
   application does not silently fall back to mock.
4. OpenAI is limited to competitor-summary generation over bounded normalized
   competitor records.
5. Player themes, opportunities/risks, recommendation candidates, and executive
   snapshot remain deterministic and provider-independent.
6. Tests use fake clients and remain offline.

## Current verification state

Phase 6G-G11B.1 — Bounded Wikidata Linked-Item Label Resolution and Readability
Hardening is the current verified material runtime implementation; its automated
and Chrome/Edge results plus its material first-push read-back are recorded above.
The compact pushed-status correction completes final delivery reconciliation.

Phase 6C-C1 — Bounded IGDB Identity-Only Resolver MVP was the verified identity
runtime at its delivery from pushed baseline
`7510e5467656f11d30ba0588bfef59f68acf669a`:

- focused fake-transport and API verification passed 57 Python tests; the full
  offline backend suite passed 524 tests with two known dependency warnings;
- frontend typecheck and build passed; the unchanged Vitest 4 default-parallel
  contract passed all 29 files and 577 tests after identity-aware test isolation;
- Connected Chrome passed name and exact-ID lookup, one/five/zero-result states,
  invalid-input zero request, busy/cancel/stale behavior, hint reranking, explicit
  confirmation/correction, plain-text hostile content, Reset, draft Restore,
  Steam News regression, Manual Intake mapping, and Custom handoff exclusion;
- 320/390/640 CSS-pixel reflow had no page overflow, clipping, control overlap, or
  lost keyboard/focus behavior; the user established and visibly confirmed real
  Chrome 200%, then the coding agent completed in-page acceptance under that state;
- all browser application requests were localhost-only through Vite on
  `127.0.0.1:5174` and the fake-upstream FastAPI app on `127.0.0.1:8011`; a fresh
  exact-current-code page produced no application warning/error or runtime
  exception;
- exactly twelve local method/path operations were the stable API boundary at C1
  delivery, with C1 identity resolution as the sole twelfth and
  `release_dates.status.name` as the corrected sole frozen release-status field;
  and
- public schema `3c.3`, accepted evidence, providers/analyzers, reports/exports,
  persistence, privacy, and retention remain unchanged; and
- implementation commit `c18f5573685ff0c05b463790a672e3976f41f26e` was
  fast-forward merged and first-pushed to `main` as `7510e54..c18f557`; all
  native Git, direct-remote, GitHub commit/compare, and key-file read-backs passed.

Phase 5D-D1 remains the decision-continuity baseline; its implementation and
subsequent authority-alignment details remain recorded below.

### Phase 4C-C14 — Manual Intake Mapping Readiness Guidance pushed status

Phase 4C-C14 is complete and pushed.
Implementation commit `873ae5d59bc63a0b7014f117d0152d57a104a321`
(`feat: add manual intake mapping readiness guidance`) has sole parent
`a49e02a89bae4636aefdc75a25e8fb01b519a4fc`. It was fast-forward merged into
`main` as `a49e02a..873ae5d`; the first push completed as
`a49e02a..873ae5d  main -> main`. Immediately afterward, local `main`, local
`origin/main`, `git ls-remote`, and GitHub `main` all resolved to the
implementation commit.

- adds shared typed missing-field helpers reused by completeness checks and exact
  Candidate, Approved-ready, Approved-missing, Deferred, and Excluded guidance;
- adds aggregate blockers only for incomplete Approved rows, preserves the
  required/optional field wording and rules, states that competitor Source URL
  is not fetched or validated, and keeps analyst notes excluded from generated
  Files;
- changes no field requirement, C13 parser behavior, CSV headers, filenames,
  serialization, overwrite flow, Custom reset, fresh Preview-before-Run, or
  metadata-save contract;
- inherited verification covers 27 focused Manual Intake tests, 8 mandatory
  component tests, 112 frontend tests, 318 Python tests, Ruff format/lint, mypy
  over 37 files, TypeScript typecheck, production build, and diff checks;
- passed Connected Chrome acceptance with FastAPI on `127.0.0.1:8011` and Vite
  on `127.0.0.1:5173`; download and metadata-save controls were observed, but no
  download, Save As, or persistence action was performed;
- keeps exactly nine API operations, storage manifest/run versions `1` / `1`,
  public schema `3c.3`, mock-default behavior, and optional OpenAI
  competitor-summary-only behavior;
- accepted evidence remains backend-normalized current-run `cmp-*` / `fb-*`;
  candidates, notes, readiness guidance, and Preview facts remain volatile
  non-evidence and not analysis input;
- adds no runtime behavior beyond the approved frontend-only readiness guidance
  and changes no backend/API, storage, schema, provider, analyzer, evidence,
  report/export, deployment, tag, or Release behavior;
- no tag or GitHub Release action occurred.

### Phase 4C-C15 — Manual Intake Review-State Filtering pushed status

Phase 4C-C15 is the latest pushed material implementation and is complete.
Implementation commit `be2f2fa127396f3f066c7fc20cb70ccc4b30b232`
(`feat: add manual intake review-state filtering`) has sole parent
`77633b73d14004b5cfaa4b1ddc2897d8343a3fc2`. It was fast-forward merged into
`main` as `77633b7..be2f2fa`; the first push completed as
`77633b7..be2f2fa  main -> main`. Immediately afterward, local `main`, local
`origin/main`, `git ls-remote`, and GitHub `main` all resolved to the
implementation commit.

- adds one shared Manual Intake review-state filter over competitor and feedback
  cards: All, Candidate, Approved for mapping, Approved with blockers, Deferred,
  and Excluded;
- keeps Approved with blockers as a derived presentation view rather than a
  fifth review state, with combined counts, visible-of-total section counts,
  stable original candidate numbering, filtered empty states, and hidden-new-
  Candidate guidance;
- moves focus to the stable filter summary when a card leaves the active filter
  and keeps readiness, blockers, and approved-only CSV handoff on the complete
  underlying arrays regardless of current visibility;
- inherited C15 implementation verification covers 34 focused frontend tests,
  119 full frontend tests, frontend typecheck, production build, Ruff format/
  lint, mypy over 37 source files, 318 Python tests, diff checks, and Connected
  Chrome acceptance with FastAPI on `127.0.0.1:8011` and Vite on
  `127.0.0.1:5173`; these runtime gates were not rerun solely for this
  pointer-only follow-through;
- keeps exactly nine API operations, storage manifest/run versions `1` / `1`,
  public schema `3c.3`, mock-default behavior, optional OpenAI
  competitor-summary-only behavior, and unchanged provider/analyzer/report/
  export/storage boundaries;
- accepted evidence remains backend-normalized current-run `cmp-*` / `fb-*`;
  filters, candidates, notes, readiness guidance, and Preview facts remain
  volatile non-evidence and not analysis input;
- adds no browser/candidate persistence, raw-input or generated-snapshot
  retention, endpoint, storage, provider, analyzer, evidence, report/export,
  schema, tag, or Release change;
- no tag or GitHub Release action occurred;
- this compact correction is docs/status-only; its own final pushed `main` SHA
  must be resolved from GitHub rather than recursively recorded here.

### Phase 4C-C16 — Manual Intake Card Density Controls pushed status

Phase 4C-C16 is complete, fast-forward merged, and first-pushed.

- implementation commit:
  `86ba9fd858d4c56a6af6e7f1082ec575d20cdf2d`;
- sole implementation parent:
  `0f713292d8c2f493ba6fa73fe08bc0f98781d5fe`;
- `main` fast-forwarded as `0f71329..86ba9fd`; the first push completed as
  `0f71329..86ba9fd  main -> main`; afterward local `main`, local `origin/main`,
  `git ls-remote origin refs/heads/main`, and GitHub pushed `main` all resolved
  to the implementation commit;
- adds accessible per-card Collapse/Expand buttons and compact summaries with the
  original card number, candidate type, identifying label, review state, and
  unchanged C14 mapping readiness;
- adds separate competitor and feedback Collapse/Expand visible-card controls
  that affect only rows shown by the active C15 filter;
- owns collapse state as an ID-keyed, process-memory-only `Set<string>` in Manual
  Intake; add and batch rows start expanded, remove clears the matching entry,
  and reset clears all density state;
- preserves candidate values, analyst notes, review decisions, original numbering,
  C13 batch semantics, C14 readiness, C15 filter counts/focus recovery, CSV
  order, and full-array readiness and approved-only handoff;
- runtime verification was inherited from the identical verified pre-commit tree;
  Git-only operations did not alter the implementation tree. Passed gates were
  18 focused Manual Intake tests, 124 full frontend tests across nine files,
  frontend typecheck/build, Ruff format/lint, mypy over 37 source files, 318
  Python tests, `git diff --check`, and UTF-8 without BOM plus LF-only checks;
- Connected Chrome acceptance passed on FastAPI `127.0.0.1:8011` plus Vite
  `127.0.0.1:5173`, including mixed review states, per-card and visible-only
  controls, filtered/deferred rows, C15 focus recovery, hidden add/batch rows,
  full-array 2+2 handoff, successful Preview, and deterministic mock Run; no
  browser console warnings or errors were observed, and no persistence,
  metadata save, download, Save As, or native file-picker action was performed;
- keeps exactly nine API operations, public schema `3c.3`, deterministic mock
  default, optional OpenAI competitor-summary-only behavior, and accepted
  backend-normalized current-run `cmp-*` / `fb-*` evidence;
- adds no backend/API, storage, persistence, browser storage, automatic approval,
  mapping-semantics, schema, provider, analyzer, evidence, report/export,
  dependency, tag, or GitHub Release change;
- this compact correction is docs/status-only; its own final pushed `main` SHA
  must be resolved from GitHub rather than recursively recorded here.

Known tag anchors:

| Tag | Peeled target |
| --- | --- |
| `v0.1-mvp` | `dd349a2e718183c3444bbf7da50c491f7b80620b` |
| `v0.2-feedback-json` | `644946b81b75435f23bd5ebece150ba606c91220` |
| `v0.3-openai-provider` | `da027aa66e76ddd9d92c2784ca259ff6ab821b96` |
| `v0.4-opportunities-risks` | `886fa413717bf91669f968a94a0e4e5fc0edee5d` |
| `v0.5-portfolio-demo` | `cadd587c563d4c0af7eabece190b13a1dcdec899` |
| `v0.6-local-workspace` | `c2b5c7c3293324b69b8ee983b43271b87d8f45b7` |
| `v0.7-intake-continuity` | `708caad3a40cf64ba0ba70d930e79aa153af55f2` |
| `v0.8-evidence-to-decision` | `e9479b22df34756aa5e90702290fbe61b3efd5bb` |
| `v0.9-provider-neutral-game-research` | `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005` |

`v0.5-portfolio-demo` is the historical Phase 2 portfolio release and does not
contain Phase 4C or C10B. `v0.6-local-workspace` is the Local Analysis Workspace
Release checkpoint. Its target includes the D2-era Streamlit, CLI, local
FastAPI, React Examples and Custom Analysis, and metadata-only Project Records
workspace under schema `3c.3` and mock-default behavior, without raw-input or
generated-snapshot retention.

`v0.7-intake-continuity` remains the fixed historical Analyst Intake and
Continuity Release checkpoint at peeled target
`708caad3a40cf64ba0ba70d930e79aa153af55f2`. The v0.8 checkpoint remains fixed
historical Release evidence at peeled target
`e9479b22df34756aa5e90702290fbe61b3efd5bb`. The current/latest Release checkpoint
is `v0.9-provider-neutral-game-research`, fixed at Maintenance.7 material target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`; the later status and post-Release
authority-sync commits do not move that tag. Current pushed `main` remains the
authority for present repository state and is later than every fixed Release
anchor.

Verification must follow the mandatory Windows widened-execution policy in
[AGENTS.md](AGENTS.md).

## Capability status

Current planning and approval language uses four categories. G1 implements the
checked-in-packet `src-*` → `fact-*` → `claim-*` foundation and bounded optional
LLM roles. G0 remains future-product planning authority for live source
acquisition, game-name integration, refinement, and latest-five report history:

- **Current stable boundary:** implemented contracts that need an explicit
  contract slice to change, including schema `3c.3`, mock-default behavior,
  optional OpenAI competitor-summary-only scope, deterministic analyzers,
  exactly twenty local method/path operations, bounded Manual Intake identity,
  candidate find/import/sorting, the fixed A1 Steam News panel, normalized
  current-run `cmp-*` / `fb-*` evidence, no raw-input retention, G1's checked-in-
  packet automatic-report foundation with its separate schema and CLI, G2's
  example-only current-response API/React delivery, G4's selected one-source
  report, and G9B's explicitly bound limited two-source report. D1's read is the
  sole tenth, A1 Steam News fetch is the sole eleventh, C1 IGDB identity resolution
  is the sole twelfth, E3 Wikidata identity resolution is the sole thirteenth, G2's
  catalogue/run pair is the sole fourteenth/fifteenth, G4 is the sole sixteenth,
  direct G9B is the sole seventeenth, G9B.2 is the sole eighteenth, direct G10B is
  the sole nineteenth, and its capability-isolated browser continuation is the
  sole twentieth.
  `CompletedResultPanel`
  remains the live current-analysis shortlist/triage owner; both identity helpers
  remain volatile and outside every evidence, analysis, persistence, and export
  path; D1 remains one optional immutable snapshot-scoped private capture plus
  read-only historical inspection. G2, G4, G9B, G9B.2, and G10B add no storage or
  history edge.
- **Deferred but eligible:** unimplemented capabilities that may become bounded
  future work after a concrete user problem, required planning, and explicit
  approval, including broader, persistent, or cross-workspace sorting/search,
  candidate persistence, project editing, durable general run history, general
  generated or full report snapshots, decision logs, report comparison, replay,
  PDF, and visualization.
- **Deep-water / planning-required:** connectors, live search, crawling/scraping,
  source acquisition and extraction beyond the exact G4/G9B/G10B contracts, production
  API, auth/deployment, multi-user behavior, provider/analyzer/evidence expansion,
  and migration of an existing public schema. These
  are not prohibited, but require dedicated planning and explicit approval.
- **Rejected or permanent constraint:** reserved for an explicit user rejection
  or a conflict with the product's fundamental position. No current deferred
  capability receives this status merely by appearing in a non-goal list.

Current non-goals are outside the present baseline or approved slice; they are
not permanent rejections unless explicitly labeled that way.

## Current non-goals

The repository does not currently implement or approve runtime for:

- live research, scraping, source connectors/adapters or URL fetching beyond A1's
  fixed public Steam News method, G4/G9B/G10B exact-ID IGDB profile acquisition,
  G9B/G10B's fixed explicitly bound Steam Store product-page GET, and G10B's four
  fixed bounded Steam User Reviews requests, plus G11B.1's unchanged primary
  exact-QID Wikidata game-profile request and at most one same-source labels-only
  linked-item batch for the first 32 stable unique QIDs; Steam search,
  discovery, auto-match, fallback, crawlers, candidate-URL following/validation,
  freshness, or source scoring/ranking;
- React arbitrary project editing, append-to-existing-project behavior, saved-file
  recovery, automatic analysis from saved metadata, CLI load/rerun, full project
  management, multi-run append/browse or durable general history, decision edit/
  resave/revision/history, current-vs-historical comparison, cross-run identity or
  semantic matching, replay, or generated clients;
- broader browser persistence beyond the implemented single Manual Intake draft,
  multiple or named drafts, autosave, draft history or migration, IndexedDB,
  backend-owned draft persistence, Project Records draft reuse, or cross-device
  sync;
- copied raw input or raw source snapshot retention, full local path retention/
  display, Custom input/result, general generated snapshot or full report archive/
  export snapshot retention, or server persistence beyond the narrow D1 sidecars;
- backend/API behavior beyond the twenty-three current local operations;
- auth, Docker, deployment, queues, schedules, notifications, multi-user behavior,
  or stronger collaborative/distributed concurrency;
- provider, analyzer, accepted-evidence, or schema changes outside G1's isolated
  automatic-report contracts; changes to the existing schema `3c.3` Markdown or
  JSON remain outside the current boundary;
- input-quality, upload-diagnostic, validation, acceptance, source, or dataset
  readiness scoring;
- arbitrary packet upload or path input; G1 parses only registry-owned checked-in
  packets;
- GTM strategy, localization advice, market sizing, revenue forecasting, launch
  guidance, or statistically representative claims;
- automatic candidate approval, persistent or cross-workspace sorting, or
  candidate persistence;
- tag actions.

## Development and Git workflow

Before work:

1. read [AGENTS.md](AGENTS.md);
2. fetch and resolve the exact pushed `main` SHA;
3. verify the expected baseline and tag state when supplied;
4. inspect branch, worktree, and dirty-tree state;
5. state files to modify/create, design, risks, and verification;
6. preserve user-authored work and stop on overlap or authority mismatch.

Windows repository edits must follow the mandatory exact-edit protocol in
[AGENTS.md](AGENTS.md).

Verification must follow the mandatory Windows widened-execution policy in
[AGENTS.md](AGENTS.md).

An explicitly approved runtime implementation slice carries the automatic
delivery authorization envelope defined in [AGENTS.md](AGENTS.md), unless its
prompt narrows that authority. Every other task class remains limited to its
explicit prompt scope. Use exactly one direct-fast-forward or pull-request path,
never force push, and execute tag or Release work only for a Release-qualified
contract with the required exact specification. The canonical follow-through,
stop conditions, factual status, and Environment config-only exception are in
`AGENTS.md`.

The GitHub-first repository authority and Project Sources fallback policy is
also canonical in [AGENTS.md](AGENTS.md). Routine re-upload of repository
documents after every push is not required.

## Documentation map

Current public/runtime documentation:

- [README.md](README.md): public overview, setup, usage, and limitations.
- [docs/architecture.md](docs/architecture.md): current runtime architecture.
- [docs/sample_report.md](docs/sample_report.md): canonical mock report.
- [docs/demo_walkthrough.md](docs/demo_walkthrough.md): reviewer demo path.
- [docs/project-positioning.md](docs/project-positioning.md): interview framing.
- [docs/backend_api_boundary_planning.md](docs/backend_api_boundary_planning.md):
  backend wrapper boundary and narrow implemented subset.
- [docs/backend_api_react_contract_boundary_planning.md](docs/backend_api_react_contract_boundary_planning.md):
  React/backend boundary and C8-C11B evolution.
- [docs/phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md](docs/phase_6g_g9b_3_1_steam_store_about_structural_marker_and_content_heading_parser_compatibility_correction.md):
  shared direct/capsule Steam About structural-marker and content-heading parser
  correction.

Planning indexes and deep dives remain authority for their exact subjects, not
claims that unimplemented runtime already exists:

- [docs/igdb_identity_only_resolver_runtime_approval_planning.md](docs/igdb_identity_only_resolver_runtime_approval_planning.md):
  canonical historical B4 approval authority plus the time-scoped Phase 6C-C1
  implementation follow-through and corrected frozen field;
- [docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md](docs/game_name_to_automatic_research_report_north_star_rebaseline_planning.md):
  current Phase 6G-G0 future-product north star, bounded LLM/evidence direction,
  report-history planning, and G1 eligibility boundary;
- [docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md](docs/game_name_first_product_north_star_autonomous_research_boundary_planning.md):
  historical Phase 6B-B0 guided-autonomy decomposition, review checkpoints,
  original identity-first rationale, baseline, and time-scoped boundaries;
- [docs/structured_review_decision_workflow_planning.md](docs/structured_review_decision_workflow_planning.md);
- [docs/source_intake_planning_index.md](docs/source_intake_planning_index.md);
- [docs/source_candidate_lifecycle_evidence_review_planning.md](docs/source_candidate_lifecycle_evidence_review_planning.md);
- [docs/assisted_manual_source_intake_review_workbench_planning.md](docs/assisted_manual_source_intake_review_workbench_planning.md);
- [docs/manual_intake_candidate_file_import_planning.md](docs/manual_intake_candidate_file_import_planning.md);
- [docs/manual_intake_draft_persistence_recovery_planning.md](docs/manual_intake_draft_persistence_recovery_planning.md);
- [docs/post_c3_persistence_productization_decision.md](docs/post_c3_persistence_productization_decision.md);
- other source-family, persistence, packet, acceptance, and productionization
  planning documents under `docs/`.

## Current approval state and next decision

Phase 5A, Phase 5B, Phase 5C, and Phase 5D are parallel capability tracks. Their
letters indicate product-area ownership rather than a strict project-wide
completion order. Phase 5A owns Manual Intake input/review ergonomics, Phase 5B
owns Structured Review, Phase 5C owns Manual Intake persistence and recovery, and
Phase 5D owns decision continuity. Returning to an earlier letter after a completed
slice is not phase regression.

Phase 6G-G0 remains the approved future-product planning authority. Phase 6G-G1
is the delivered checked-in-packet offline foundation with deterministic
generalized evidence, fixed-section Markdown/JSON, fixture mock providers,
optional bounded OpenAI extraction/synthesis, and CLI list/run. G2 adds only the
checked-in example API/React current-response preview, evidence review, and
download. Neither G1 nor G2 implements G0's live game-name journey, source
acquisition, recent-report history, or Routes 2–5; those and every adjacent
runtime slice remain separately approval-gated.

Phase 5D-D1, Phase 5D-D1.3, Phase 5D-D2, Phase 6A-A1, Phase 6C-C1 and its
bounded hardenings, Phase 6E-E1, and Phase 6E-E3 are implemented, verified,
fast-forward merged, and pushed. A1 remains the sole eleventh operation, C1 the
sole twelfth, and E3 the sole thirteenth; E1 added no operation.

Phase 6C-C1 — Bounded IGDB Identity-Only Resolver MVP remains shipped at
`c18f5573685ff0c05b463790a672e3976f41f26e`, but it is experimental or optional
and is not the primary game-name-first path. Phase 6C-C1.1 is the earlier token-
validation compatibility hardening at
`dcb83e3057fd707ff6acf082e4b69cdb36149fab`; Phase 6C-C1.3 is the later runtime
compatibility hardening at `d8e6ece4e491ab77999a19d8d6ae5f3670043ca7`.
E3 is the separate explicit credential-free Wikidata alternative at
`8d6865e97c34dcf497fd9314af748d26a3fba5b0`; it has no accepted live-provider
quality conclusion and does not restore any helper as the primary path.

Phase 6A-A0/A1 remain the bounded Steam News contract and implementation. B0
historically formalized the game-name-first guided-autonomy direction; G0 now owns
the future automatic-report north star. B3/B4 completed the IGDB identity-source
review, and B4 recorded Outcome 1 at moderate-high confidence. C1 implements that
bounded IGDB path. E2 was a web-only external Conditional Go input, and E3 is its
separately approved bounded Wikidata follow-through. Both identity helpers return
volatile non-evidence and require mandatory local confirmation. Neither adds
accepted evidence, analysis, schema, persistence, analyzer, Project Records, D1,
report/export, tag, or Release behavior. G2 separately owns only the checked-in
example operations fourteen and fifteen. G4 separately owns only the selected
exact-ID IGDB game-profile report operation sixteen and its volatile current
response. G9B separately owns the explicitly bound IGDB + Steam Store limited-
report operation seventeen and its volatile current response. Historical G9B.1
and G9B.1.1 add no operation; G9B.2 now owns the sole eighteenth strict user-page
route and exact local Chrome/Edge WebExtension-assisted handoff. Manual HTML remains
an unimplemented separately gated optional fallback. G9B.3 was conversation-only;
G9B.3.1 changes only the shared parser and adds no operation, request, permission,
provider call, schema, or retention authority. G10B separately owns the direct
bilingual player-feedback operation nineteen and the capability-isolated user-page
operation twenty. Its four fixed recent English/Simplified-Chinese strata, pair-
atomic projection, aggregate English paraphrases, and count-only coverage add no
raw-review/report retention, persistence, history, representative-market claim, or
live-provider acceptance. G11A owns the isolated provider-neutral identity-match
operation twenty-one and volatile Advanced preview; G11B owns only the exact-QID
Wikidata-only report operation twenty-two for an explicitly selected Wikidata-only
match. G11C owns only the conflict-aware combined/partial IGDB + Wikidata report
operation twenty-three for an explicitly selected combined match. Primary-route
cutover and history remain unimplemented. A2, broader Reviews ingestion, crawlers,
SteamKit,
identity persistence, additional source families, broader provider/API behavior,
and every operation beyond the current twenty-three remain unapproved. No live
Wikidata/IGDB/Twitch provider verification is accepted from E3 or C1 delivery,
and no live credentialed G4, G9B, G10B, G11B, or G11C provider verification was
performed.

D1.5.1 remains closed only as the synthetic/fake-only bounded taxonomy technical
contract Pass. D1.6 remains the canonical decision authority for explicit current
status plus a conservative released-only fallback, and D1.7 implements that
bounded runtime contract with a frozen service-owned UTC instant and no status-
derived ordering signal. D1.8 remains only the released-status synthetic-contract
Pass. The D1.9 v1 attempt remains **Invalid — protocol or evidence integrity
breach** and supplies no accepted provider-quality conclusion.

D1.9.3 through D1.9.7 formalized and corrected the separate v2 authority; D1.9.8
completed its read-only readiness review; and the separately approved D1.9.9 one-
final attempt occurred. D1.9.10 selected **Outcome 3 — Frozen v2 artifacts
reconciled; self-reported Hold rejected and attempt closed as Invalid because
historical product-family exclusion failed. Diagnostic eligibility not
established.** D1.9.11 records **Outcome 1 — Fresh-attempt v2 Invalid closure
formalized and repository authority aligned; self-reported Hold rejected;
diagnostic eligibility remains not established.** V2 is **Invalid — protocol or
evidence integrity breach**, primary trigger `historical_overlap_detected`; its
inventory, result, ledger, and observations are immutable invalid-attempt-only
authority. The attempt is consumed and supplies no accepted provider-quality or
completeness conclusion.

D1 remains Valid Fail with `23/27` and all original facts unchanged. C1 remains
experimental or optional and not primary. Search coverage, provider completeness,
real quality, diagnostic, remediation, and every adjacent track remain separately
gated; diagnostic eligibility is not established, and no continuation, replacement
attempt, rerun, or further provider work is authorized.

> **Stop. No diagnostic, remediation, continuation, replacement attempt, rerun, or further provider work is eligible without a separately approved read-only post-Invalid product-direction review.**

### Phase 5D-D1.3 — Decision Continuity Rejected-Save Atomicity and Optional-Context Read-Back Hardening pushed status

Phase 5D-D1.3 is a completed `vertical runtime / contract hardening` slice:

- implementation commit
  `b68ef60ab8b26e0ce694182c12c90869f3164df1`
  (`fix: harden decision continuity save atomicity`) is non-merge with sole
  parent and starting pushed `main`
  `bd2fdc08567f7e78bac29f15eb67d11e1917f075`;
- the exact implementation scope is 12 files / 530 insertions / 100 deletions:
  runtime `src/game_market_intel/api/app.py`,
  `src/game_market_intel/api/project_records.py`,
  `src/game_market_intel/services/projects.py`, and
  `src/game_market_intel/storage/local_json.py`; tests
  `tests/integration/test_backend_decision_continuity_api.py`,
  `tests/integration/test_backend_project_records_api.py`,
  `tests/unit/test_decision_continuity_storage.py`,
  `frontend/src/CustomAnalysis.test.tsx`, and
  `frontend/src/ProjectRecordsWorkspace.test.tsx`; and documentation
  `PROJECT_HANDOFF.md`, `docs/architecture.md`, and
  `docs/decision_continuity_planning.md`;
- the E4-discovered omitted-context regression began when the manifest used the
  generic persistence fallback while the private continuity projection used the
  established Custom-upload fallback. Local storage published the four-object
  directory before deterministic read/semantic validation, so the later context
  mismatch returned `422` after a durable record existed. Availability also
  treated sidecar filename presence as sufficient. Existing tests exercised
  normal context and read failures separately, not this post-publication mismatch
  and its required non-success/zero-state invariant;
- completed Custom context is now canonicalized once before both manifest and
  private projection construction. The complete staged JSON bundle is read back,
  compared, and semantically validated before publication; incomplete
  post-publication failures can remove only the exact newly created bundle,
  while exact replay remains successful and conflicts are never rolled back;
- a valid create with omitted optional context now succeeds and its explicit
  `no-store` read returns the same canonical context. A rejected create leaves no
  published record, sidecar, staging directory, or deletion tombstone.
  `decision_context_available` now fails closed through the same complete-bundle
  validation as the explicit read, rather than reflecting filenames;
- verification passed Ruff format over 107 files, Ruff lint, mypy over 39 source
  files, focused 105/105 pytest, full 360/360 pytest, frontend typecheck, focused
  3-file / 73-test Vitest, canonical default-parallel 25-file / 478-test Vitest,
  596-module production build, exact ten-operation regression, static integrity,
  documentation, scope, encoding, newline, and diff checks;
- Connected Chrome used FastAPI on `127.0.0.1:8011` and Vite on
  `127.0.0.1:5173`. It passed the real omitted-context save/read flow, one
  explicit `200` decision-context read with `Cache-Control: no-store`, controlled
  rejected `422` and retry `409` flows with identical frozen payload and no
  phantom Project Record, metadata-only save, fail-closed corrupt-sidecar
  availability, keyboard/focus behavior, clean console and expected network, and
  exact 320/390/640 CSS-pixel reflow without page overflow or clipped controls.
  Real Chrome 200% zoom was not independently verified because browser chrome
  was not observable; the Chrome file chooser used only checked-in localhost
  fixtures, while the native Windows picker and Save As dialog were not exercised;
- the implementation was fast-forward merged and first-pushed as
  `bd2fdc0..b68ef60  main -> main`. Exactly ten API operations, public schema
  `3c.3`, mock default, optional OpenAI competitor-summary-only behavior,
  deterministic analyzers, normalized current-run `cmp-*` / `fb-*` evidence,
  metadata-only default, bounded opt-in private projection, sole explicit
  run-scoped sensitive read, and the existing plaintext privacy/retention limits
  remain unchanged. No raw uploads or full report snapshots are retained, and no
  broader history, edit, rerun, or comparison capability was added; and
- E4 was not resumed. Its protected local branch
  `codex/phase-5e-e4-v08-release-preparation` still contains only its uncommitted
  `PROJECT_HANDOFF.md` draft (SHA-256
  `0907FE7B45597930382F92D8A8A431BCC9E716BDCDAF9D1AA5DB88F3969BF39A`) and
  untracked `docs/v0_8_evidence_to_decision_release_preparation.md` draft
  (SHA-256
  `FE7286CB3C56877C139E9C63C41FDDB8675EC42B881EF306210C4A7D0051173E`), unchanged
  before and after D1.3. E4 remains blocked pending a fresh exact-tree acceptance
  rerun. No remote feature branch, pull request, tag, or GitHub Release was
  created or changed.

The next action, only under a new prompt and separate continuation approval or
that prompt's explicit E4 authority, is to safely update the protected E4 branch
to the new pushed `main` and rerun its complete exact-tree acceptance from the
beginning. This compact post-push status correction changes only
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`; its exact final
pushed `main` SHA must be resolved non-recursively from GitHub rather than
recorded here.

### Phase 5D-D2 — Historical Decision Context Scanability MVP pushed status

Phase 5D-D2 is a completed `frontend-only runtime` slice:

- implementation commit
  `2cd1f84535e3bb320360ee3ac0fec3aee790060b`
  (`feat: add historical decision context scanability`) is non-merge with sole
  parent and starting pushed `main`
  `1699f08a3edd7e7118faa45b9c2cdc1c1e039715`;
- the exact implementation scope is 11 files: `README.md`,
  `docs/architecture.md`, `docs/demo_walkthrough.md`,
  `docs/project-positioning.md`, `frontend/src/App.test.tsx`,
  `frontend/src/HistoricalDecisionContextView.module.css`,
  `frontend/src/HistoricalDecisionContextView.test.tsx`,
  `frontend/src/HistoricalDecisionContextView.tsx`,
  `frontend/src/ProjectRecordsWorkspace.test.tsx`,
  `frontend/src/historicalDecisionContext.test.ts`, and
  `frontend/src/historicalDecisionContext.ts`, with 1,087 insertions and 65
  deletions;
- the already-open historical decision view now owns one raw controlled query,
  derives trimmed case-insensitive substring matching locally, filters saved
  decision and referenced evidence cards independently in stable order, and
  reports matching-card counts rather than string occurrences;
- matching covers the displayed decision title, family, disposition label,
  analyst note, generated analysis/rationale/caveat/derived-from value, evidence
  ID, competitor metadata, feedback metadata/text, and source URL. Clear restores
  full totals and input focus; the non-sticky four-section index and matching Back
  controls move deterministic focus without URL or history writes;
- the query is component/process-memory-only and resets on historical-view close
  and reopen, mode exit, project change, and run change. Find, Clear, index, and
  Back issue no requests, persist no state, and add no highlighting, sorting,
  ranking, editing, rerun, restore, or general Project Records search/history;
- verification passed frontend typecheck, 4 focused files / 36 tests, the
  canonical default-parallel 24-file / 452-test suite, production build, Ruff
  format/check over 70 files, mypy over 39 source files, 355/355 pytest tests,
  exact-scope and static integrity checks, and package/lock/config protection.
  One initial full frontend run timed out only in an unchanged Custom Analysis
  test; the unchanged focused diagnostic passed, bounded D2 test-cost reduction
  followed, and the canonical full suite then passed without worker, retry,
  timeout, dependency, or configuration changes;
- Connected Chrome passed the explicit saved-decision read, all required matching
  fields and count states, Clear/index/Back focus, close/reopen and mode/project/
  run reset, zero additional interaction requests or history writes, clean
  console and expected network behavior, and 320/390/640 CSS-pixel reflow. Real
  Chrome 200% zoom was not independently verified because the automation surface
  could not observe browser chrome; the native Windows picker and Save As dialog
  were not exercised;
- exactly ten API operations, public schema `3c.3`, private continuity contracts,
  metadata-only default, mock-default and optional OpenAI competitor-summary-only
  provider behavior, deterministic analyzers, normalized current-run `cmp-*` /
  `fb-*` evidence, storage, plaintext privacy/retention limits, Streamlit, CLI,
  reports, and exports remain unchanged. No raw uploads or full report snapshots
  are retained; and
- the implementation was fast-forward merged and first-pushed as
  `1699f08..2cd1f84  main -> main`. The classified seven-document public-authority
  audit found no current D2 contradiction; stable public capability wording was
  already in the approved implementation scope. The feature branch remains
  local-only, and no pull request, tag, or GitHub Release was created or changed.

Phase 5D-D2 is formally closed. No adjacent product slice is approved. This
compact post-push status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`; its exact final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here.

### Phase 5D-D1.2 — Decision Continuity Current-Main Pointer Historical Qualification pushed status

Phase 5D-D1.2 is a completed docs-only authority / contract correction:

- implementation commit
  `432defc3672f9a0a6ef2f11107fd2d3f6076648a`
  (`docs: qualify D1 current-main pointer`) is non-merge with sole parent
  `2c47d301301d440c6c67cbde6af09adb80a263f3`;
- the exact implementation scope is `PROJECT_HANDOFF.md`, with 3 insertions and
  3 deletions;
- it historically qualifies
  `1e89c8b6a4a7d788b35960e9c074eaa8546c64a9` as the D1 pushed-status
  correction before the later D1.1 authority-alignment commits, rather than a
  permanent current-main pointer;
- complete one-file diff review, targeted current-main authority classification,
  Markdown heading/fence/table/relative-link checks, strict UTF-8 without BOM,
  LF/final-LF/trailing-whitespace, file-mode, secret/machine-path, and Git static
  checks passed;
- runtime, Python, frontend, build, and browser gates were omitted—not passed
  because this was a pure Markdown-only authority correction;
- the implementation was fast-forward merged into `main` as
  `2c47d301..432defc3` and first-pushed as
  `2c47d30..432defc  main -> main`;
- local `main`, local `origin/main`, GitHub commit/compare read-back, and GitHub
  `main` file read-back aligned to the implementation;
- the feature branch remains local-only, and no PR, tag, or GitHub Release was
  created or modified; and
- no runtime, API, storage, history, comparison, replay, schema, provider,
  analyzer, evidence, privacy, retention, or product capability changed.

This compact post-push status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its exact final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here. This correction does
not approve D2 or another product slice.

### Phase 5D-D1.1 — Decision Continuity Stable Authority Alignment pushed status

Phase 5D-D1.1 is a completed docs-only authority / contract correction:

- implementation commit
  `34aee97b580e04062ae5b324ed86832f6d98fad2`
  (`docs: align decision continuity authority`) is non-merge with sole parent
  `1e89c8b6a4a7d788b35960e9c074eaa8546c64a9`;
- the exact implementation scope is `AGENTS.md`, `PROJECT_HANDOFF.md`, and
  `docs/project-positioning.md`, with 179 insertions and 129 deletions;
- complete diff review, exact-scope review, Markdown heading/duplicate/fence/table/
  relative-link checks, stale-wording classification, strict UTF-8 without BOM,
  LF/final-LF/trailing-whitespace, file-mode, secret/machine-path, and Git static
  checks passed;
- runtime, Python, frontend, build, and browser gates were omitted—not passed
  because this was a pure Markdown authority correction;
- the implementation was fast-forward merged into `main` as
  `1e89c8b6..34aee97` and first-pushed as
  `1e89c8b..34aee97  main -> main`;
- local `main`, local `origin/main`, the direct remote ref, GitHub commit/compare
  read-back, and GitHub `main` file read-back aligned to the implementation;
- the feature branch remains local-only, and no PR, tag, or GitHub Release was
  created or modified; and
- no adjacent runtime, API, storage, history, comparison, replay, schema,
  provider, analyzer, evidence, privacy, retention, or product capability changed.

This compact post-push status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its exact final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here. Phase 5D-D1.1 is
closed; this status correction does not approve a further product slice.

### Phase 5D-D0 — Decision Continuity Planning first-pushed status

The verified starting GitHub pushed `main` was
`d78bf11c633bedcd5d14430514eb5b464f48260a` (`docs: record Phase 5B-B6.1 push
status`) with sole parent `0aba8026c9604097b5a87d12cb0b9c6f6a7588cf`.
Primary implementation `2b48e75d9209dc3fa42d64dce17d753bccd2577c`
(`docs: plan decision continuity`) is a non-merge commit with sole parent the
starting baseline and exact four-file scope. It was fast-forward merged into
primary `main` as `d78bf11..2b48e75` and first-pushed as
`d78bf11..2b48e75  main -> main`. Local `main`, local `origin/main`, the direct
remote ref, GitHub commit read-back, and GitHub `main` file read-back all aligned
to the primary implementation.

Phase 5D-D0 is an approved `docs-only`, `planning-only` contract delivery. Its
canonical authority is
[docs/decision_continuity_planning.md](docs/decision_continuity_planning.md).

D0 records one bounded future continuity model: Project `1 -> 1..N` Run, Run
`1 -> 0..1` private immutable decision-context projection, one decision record
per projection, and one or more snapshot-scoped decision items. It selects
backend-generated deterministic snapshot/decision identity, shortlisted items
and only their referenced normalized evidence, `ProjectPersistenceService` over
`LocalJsonStorage`, private snapshot/decision sidecars, atomic four-object initial
capture, strict replay/conflict behavior, plaintext local retention disclosure,
cascade-deletion planning, and compatibility with metadata-only records.

D0 changes no runtime. Project Records remains metadata-only; the current B6
shortlist/disposition/note state remains mounted-response-only and volatile;
public schema `3c.3`, Markdown/JSON exports, the analysis pipeline, provider,
analyzers, accepted-evidence semantics, storage behavior, raw-input retention,
and generated-snapshot retention remain unchanged. The local FastAPI wrapper
still has exactly nine operations.

At D0 completion, the unique future runtime candidate was **Phase 5D-D1 —
Snapshot-Scoped Decision Continuity Capture and Read-Only Restore MVP**. It was
then proposed only, not approved, and not implemented. The optional continuity
extension to `POST /api/projects` and the run-scoped read-only tenth `GET` were
planning contracts with no D0 runtime effect. The later D1 branch status is
recorded below.

The exact primary documentation scope is four files:
`docs/decision_continuity_planning.md`,
`docs/structured_review_decision_workflow_planning.md`, `PROJECT_HANDOFF.md`, and
`docs/history/milestone_history.md`. Primary static validation passed complete
four-file diff review, Markdown heading/fence/table/link checks, strict UTF-8
without BOM, LF/final-LF/trailing-whitespace checks, unchanged existing file
modes, new `100644` mode, and `git diff --check`.

No source, frontend, test, dependency, configuration, data, or asset file changed.
Because this is a pure Markdown slice, Ruff format, Ruff lint, mypy, pytest,
frontend typecheck, Vitest, frontend build, and browser acceptance were
omitted—not passed. No runtime, API, schema, provider, analyzer, evidence,
report/export, storage, retention, raw-input, generated-snapshot, or browser-
persistence behavior changed. No pull request, tag, or GitHub Release action
occurred.

This compact status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here.

### Phase 5D-D1 — Snapshot-Scoped Decision Continuity Capture and Read-Only Restore MVP pushed status

Phase 5D-D1 is complete at implementation
`1e3b6bdf2ad85668f1ac6b92bd5ef5d9b2857bb7` (`feat: add snapshot-scoped
decision continuity`). Its sole parent and verified pushed baseline is
`76e26ee27ffb1200568d06c60066a9fe544ff70e` (`docs: record Phase 5D-D0 push
status`); it is a non-merge commit, was fast-forward merged into `main`, and was
first-pushed successfully. Local `main`, local `origin/main`, the direct remote
ref, and GitHub commit/branch read-back aligned to the implementation before this
compact correction.

This compact post-push status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its exact final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here. The feature branch
remains local-only; no pull request, tag, or GitHub Release was created.

The delivered vertical slice covers the complete approved story: a successful
Custom result can opt into save-time capture of the current authoritative
shortlist, four-value dispositions, and untrimmed bounded notes; the backend
projects the validated public schema `3c.3` export into private snapshot version
`1` and decision version `1` sidecars; manifest, run, snapshot, and decision are
published through one project-directory staging/rename path; Project Records
exposes only a non-sensitive availability flag until an explicit run-scoped read;
and a separate React process-memory historical view renders the saved context and
referenced normalized evidence without rerun, edit, resave, comparison, download,
or live-triage injection.

`CompletedResultPanel` remains the only live shortlist/triage owner. Its narrow
imperative capture reads current state only for an explicit save, rejects
unavailable/replaced results and zero-shortlist capture, and does not create a
parent mirror. Save mode, capture ID, and payload freeze on first attempt; cancel,
abort, failure, `409`, and success preserve current triage, while retry reuses the
same frozen attempt. Metadata-only save remains the unchecked compatible default.
The separate C1 Manual Intake draft is unchanged and is never reused.

`ProjectPersistenceService -> LocalJsonStorage` remains the only persistence
owner. D1 adds deterministic snapshot/decision IDs, strict private frozen models,
shortlisted-only projection, unique referenced `cmp-*` / `fb-*` evidence,
complete-bundle replay/conflict checks, fail-closed sidecar reads, old-record
compatibility, internal run-deletion cascade, and root-contained project-deletion
tombstones. List and ordinary show never include notes, generated item content,
evidence, source URLs, private IDs, or paths. The sole new method/path operation
is `GET /api/projects/{project_id}/runs/{run_id}/decision-context`, so the local
FastAPI wrapper now has exactly ten operations; successful reads set
`Cache-Control: no-store`.

Private sidecars are plaintext JSON with no application-layer encryption. They
may contain sensitive analyst judgment, generated analysis, feedback text,
source URLs, and referenced normalized evidence. Retention lasts until explicit
project or internal run deletion; there is no automatic TTL or secure-erase
guarantee, and backups/cloud-synced folders remain outside application control.
Raw uploads, complete normalized datasets, unshortlisted items, complete public
JSON, rendered Markdown, full report exports, full paths, provider raw responses,
and secrets are not stored.

Verification on the D1 source tree passed Ruff format and lint, mypy, focused and
adjacent Python suites, and the full 349-test pytest suite before the test-cost
audit. The audit changed only three existing frontend test files
(`CustomAnalysis.test.tsx`, `ManualIntakeCandidateFind.test.tsx`, and
`ManualIntakeCandidateSorting.test.tsx`); 145 protected non-test SHA-256 values
matched byte-for-byte, and the default-parallel 22-file / 440-test frontend suite
passed three consecutive runs with no timeout, Worker/RPC, retry, or configuration
change. Browser acceptance then found and corrected a replacement-result
availability publication race, historical-heading focus timing, deletion focus,
and a 320-pixel Project Records intrinsic-width issue. Post-correction typecheck,
the 15-test Project Records suite, the full default-parallel 22-file / 441-test
suite in 300.38 seconds under clean verification resources, and the 594-module
production build passed. One concurrent-services full-suite run reached 439/441
with two timeouts; after the acceptance FastAPI/Vite processes were stopped, the
clean-resource default-parallel rerun passed without governance changes. Final
contract review added regression assertions only for both private sidecar
versions, missing/relationship sidecars, missing-run reads, title/context/count
mismatches, and final publication failure. The affected focused Python suite
passed 27/27 in 7.42 seconds, the final full suite passed 355/355 in 123.49
seconds, and the final full Ruff checks passed; non-test Python source was
unchanged.

Connected Chrome acceptance used FastAPI `127.0.0.1:8011`, strict-port Vite
`127.0.0.1:4173`, fresh repository-external fixtures, and an isolated temporary
storage root. It covered metadata-only and continuity saves, three-family mixed
triage with blank/whitespace/exact-500-UTF-16 notes, explicit privacy disclosure,
triage preservation, no sensitive list/show content, no decision prefetch,
exactly one explicit decision read with `no-store`, complete read-only historical
content, no restore analysis request, project switching, deletion/no orphan,
metadata-only compatibility, keyboard/focus behavior, clean final console, and
320/390/640 CSS-pixel reflow without page overflow or clipping. Controlled tests
cover cancel/abort/failure/409 frozen retry and late-response races. Real Chrome
200% zoom was not independently verified; the native Windows picker, download
completion, and native Save As were not exercised.

Public JSON schema `3c.3`, Markdown/JSON exports, provider behavior, analyzers,
accepted-evidence semantics, analysis inputs, current-response downloads,
Streamlit/CLI behavior, dependencies, package/lockfiles, and Vitest/Vite
configuration are unchanged.

### Phase 5B-B4 — Structured Review Analyst Shortlist pushed status

Phase 5B-B4 is complete at implementation
`f6ecccaf96a70839f2428a0ba572176ba147629a` (`feat: add structured review
analyst shortlist`). Its sole parent and verified pushed baseline is
`6656db3aff020266606a7a1c2f9d935d4fe0fdc2`; it is a non-merge commit, was
fast-forward merged into `main`, and was first-pushed successfully. Local
`main`, local `origin/main`, the direct remote ref, and GitHub read-back
temporarily aligned to the implementation before this separate correction.

- The exact 14-file scope is `AGENTS.md`, `README.md`,
  `docs/architecture.md`, `docs/demo_walkthrough.md`,
  `docs/project-positioning.md`, `frontend/src/App.test.tsx`,
  `frontend/src/CompletedResultPanel.test.tsx`,
  `frontend/src/CompletedResultPanel.tsx`,
  `frontend/src/CustomAnalysis.test.tsx`,
  `frontend/src/StructuredResultReview.test.tsx`,
  `frontend/src/StructuredResultReview.tsx`,
  `frontend/src/resultShortlist.test.ts`, `frontend/src/resultShortlist.ts`,
  and `frontend/src/styles/result-review.module.css`: 894 insertions and 53
  deletions.
- `CompletedResultPanel` owns one volatile current-response shortlist keyed by
  canonical family/index identity. Only opportunity, risk, and recommendation
  cards are eligible, and the summary preserves fixed family and source-array
  order without collapsing duplicate titles or evidence.
- The shortlist is an analyst-owned review aid, not analyzer output, a new
  recommendation, evidence, source validation, ranking, freshness claim, manual
  approval, final strategy, or guaranteed recommendation. It never enters
  analysis, preview/run/save payloads, Markdown/JSON, downloads, Project Records,
  or browser/backend persistence.
- Selection survives raw-tab round trips, ordinary app-mode changes,
  pending/failed reruns, save attempts, and cancelled context handoffs while the
  same presenter and response remain mounted. It clears on successful response
  identity replacement, unavailable structured Review, Start New, and confirmed
  Project Records or Manual Intake context handoff. Example and Custom
  presenters remain isolated.
- Native controlled checkboxes have unique prefixed IDs and family/title
  accessible names. The selected-count announcement is polite, toggle focus is
  retained, per-item Remove returns focus to the originating toggle, Clear all
  returns focus to the summary heading, and repository-authored visuals remain
  in the scoped CSS Module.
- Verification passed frontend typecheck; 30/30 shortlist-focused tests; 61/61
  adjacent App/Custom tests; the canonical Vitest 4 default-parallel 20-file /
  414-test suite with no worker, retry, or timeout override; the 589-module
  production build; Ruff format and lint; mypy over 37 source files; 318/318
  offline pytest tests; and complete static diff/encoding/EOL checks. The existing
  Vite chunk-size advisory remains informational.
- Connected Chrome used FastAPI without reload on `127.0.0.1:8011` and
  strict-port Vite on `127.0.0.1:5173`. Hades and real uploaded Custom runs
  covered family selection, ordering, duplicate-safe identity, raw-tab
  round-trips, evidence/index focus continuity, mode changes, pending/cancelled/
  failed/successful reruns, metadata-save success/failure, Project Records and
  Manual Intake handoffs, Start New, zero shortlist storage/network/payload
  effects, clean console, and expected requests only.
- Deterministic reflow passed at actual 320, 390, and 640 CSS-pixel widths with no
  page overflow, clipping, out-of-bounds control, overlap, or loss of function.
  Real Chrome 200% zoom was not independently verified because the available
  automation surface could not observe browser chrome. Deterministic reflow,
  keyboard, focus, interaction, console, and network acceptance were completed
  instead.
- Public schema `3c.3`, exactly nine local API operations, provider behavior,
  deterministic analyzers, normalized current-run accepted evidence, Trace,
  Audit, Sources, Markdown/JSON reports and downloads, Project Records, the C1
  draft, Manual Intake, Streamlit, CLI, dependencies, storage, privacy, and
  retention remain unchanged. No pull request, tag, or GitHub Release action
  occurred.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here.

### Phase 5B-B5 — Structured Review Decision Workflow Planning first-pushed status

Phase 5B-B5 implementation commit
`2d5363de78d91fa14dacf61fecd52e0a46a34958` (`docs: plan structured review
decision workflow`) has sole parent and verified pushed baseline
`e8a71a11d61ed309cef8be119ad13e5164e16349`, is non-merge, was fast-forward
merged into primary `main`, and was first-pushed successfully. Local `main`,
local `origin/main`, the direct remote ref, and GitHub read-back all resolved to
the implementation commit after the first push.

The exact implementation scope is three approved Markdown files:
`PROJECT_HANDOFF.md`, `docs/history/milestone_history.md`, and
`docs/structured_review_decision_workflow_planning.md`; 654 insertions and 1
deletion. Markdown hierarchy, code fences, tables, relative links, duplicate
headings, required terminology, UTF-8 without BOM, LF/final-LF/trailing
whitespace, complete diff, and Git static checks passed. Runtime gates were
intentionally omitted—not passed.

The planning authority is
[docs/structured_review_decision_workflow_planning.md](docs/structured_review_decision_workflow_planning.md).
B5 remains `docs-only` and `planning-only`; it adds no runtime capability and
changes none of the current stable runtime, test, dependency, configuration,
API, schema, storage, provider, analyzer, evidence, privacy, retention, report,
export, or Project Records boundaries.

B5 selects the exact contract for the proposed future **Phase 5B-B6 — Structured
Review Current-Response Decision Triage MVP**:

- the only dispositions are `not_assessed`, `advance`, `hold`, and
  `no_current_follow_up`;
- each newly shortlisted item starts at `not_assessed`, and no disposition is
  inferred, ranked, scored, or produced by an analyzer;
- an optional analyst note is bounded to 500 characters, current-response-only,
  not saved, and not part of the analysis;
- `CompletedResultPanel` remains the authoritative owner and
  `StructuredResultReview` remains controlled presentation;
- identity remains response-local `family:index`, with no content hashing or
  cross-response restoration;
- state exists only for shortlisted opportunities, risks, and recommendation
  candidates and follows the existing same-response preserve/clear lifecycle;
- removing or clearing selection also discards its disposition and note;
- persistence remains none, Project Records remains metadata-only, and the local
  FastAPI wrapper remains exactly nine operations; and
- Markdown, public JSON schema `3c.3`, raw views, Trace, Audit, Sources,
  downloads, analysis, evidence, and metadata-save payloads remain unchanged.

At the B5 pushed milestone, Phase 5B-B6 was proposed only, unapproved, and not
implemented. That statement is historical: B6 was later explicitly approved as a
bounded runtime slice and is recorded below. No adjacent runtime slice is approved.

Durable decision records, restoration, stable
cross-run identity, history, snapshots, retention/deletion, conflicts, and API
expansion belong to future **Phase 5D — Analysis History / Decision Continuity**,
whose preferred first planning candidate is **Phase 5D-D0 — Decision Continuity
Planning**.

This compact post-push status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here.

### Phase 5B-B6 — Structured Review Current-Response Decision Triage MVP pushed status

Phase 5B-B6 is complete. Implementation commit
`1fbe03b60379356a3540f224f84352d4f8e142e0` (`feat: add structured review
decision triage`) has sole parent
`5a202b170e1e997fd5415ed8571ac029f4753859`. It was fast-forward merged into
`main` and first-pushed. Post-merge typecheck, default-parallel 21-file /
427-test Vitest, 590-module build, Ruff format/lint, mypy over 37 files,
318-test pytest, `git diff --check`, and clean status passed; the existing Vite
chunk-size advisory remained informational. After the first push, local
`main`, local `origin/main`, direct remote `main`, and GitHub read-back all
resolved to the implementation commit. No pull request, tag, or GitHub Release
was created.

- The final 18-file local scope is the approved governance/documentation set;
  `frontend/src/App.test.tsx`, `CompletedResultPanel.tsx` and its test,
  `CustomAnalysis.test.tsx`, `StructuredResultReview.tsx` and its test; new
  `resultDecisionTriage.ts` and its test; the scoped Review CSS Module; and one
  narrow `styles.css` reflow correction found during confirmed-handoff
  acceptance. Package/lockfile and Vite/Vitest configuration are unchanged.
- `CompletedResultPanel` owns one atomic response-local shortlist/disposition/note
  state. The only dispositions are `not_assessed`, `advance`, `hold`, and
  `no_current_follow_up`; new selections default to `not_assessed`; notes are
  optional, capped at 500 characters, and keyed only by canonical `family:index`.
- Same-response tab, mode, pending/failed rerun, save, and cancelled-handoff
  continuity preserves triage. Successful response replacement, Start New,
  unavailable Review, confirmed Project Records or Manual Intake handoff, item
  removal, and Clear all discard the applicable state atomically with explicit
  focus return and destructive wording when a meaningful decision or note exists.
- Decision triage is analyst-owned presentation state only. It does not enter
  preview/run/save payloads, analysis, accepted evidence, Trace, Audit, Sources,
  Markdown/JSON, downloads, Project Records, browser/backend persistence,
  provider/analyzer behavior, or public schema `3c.3`; the local API remains
  exactly nine operations.
- Final automated verification passed frontend typecheck; 11 helper tests; 28
  Structured Review/presenter tests; 61 App/Custom lifecycle tests; Ruff format
  and lint; mypy over 37 source files; 318/318 pytest tests; and the 590-module
  production build. A pre-CSS canonical full suite passed 427/427. After the
  reflow correction, the first full rerun passed 426/427 but one existing
  metadata-save race test exceeded its 15-second budget at 15.774 seconds; its
  unchanged exact focused rerun passed in 5.51 seconds, and the unchanged
  default-parallel full rerun then passed 21/21 files and 427/427 tests in
  283.22 seconds with no Worker/RPC or assertion failure. The existing Vite
  chunk-size advisory remains informational.
- Connected Chrome used FastAPI without reload on `127.0.0.1:8011` and strict-
  port Vite on `127.0.0.1:5173`. Hades and a real fixture upload covered mixed
  dispositions, whitespace and 500-character note semantics, removal/Clear
  focus, raw/evidence isolation, pending/failed/successful reruns, metadata save,
  Project Records and Manual Intake cancel/confirm handoffs, Start New, zero
  decision-interaction requests, zero new browser storage, clean console, and
  expected preview/run traffic only. A controlled backend stop/restart proved
  failed-rerun preservation.
- Confirmed Project Records handoff exposed one 320px overflow from the existing
  long saved-reference project ID. The exact one-rule `min-width: 0` and
  `overflow-wrap: anywhere` correction passed fresh 320, 390, and 640 CSS-pixel
  checks with no page overflow or clipped triage controls; select, note, Clear
  all, and focus return remained usable at 320px.
- The Chrome integration performed real fixture uploads, but the native Windows
  picker was not exercised. Markdown/JSON download buttons and raw outputs were
  regression-covered, but the Chrome download event timed out, so browser
  download completion, disk readback, and native Save As are not independently
  claimed. Real Chrome 200% zoom was not independently verified because the
  available automation surface could not observe browser chrome. Deterministic
  reflow, keyboard, focus, interaction, console, and network acceptance were
  completed instead.

No adjacent runtime slice is approved. Durable decision records, restoration,
cross-run identity, history, snapshots, retention/deletion, conflict handling,
and API expansion remain future Phase 5D planning territory.

### Phase 5B-B6.1 — Structured Review Decision Workflow Authority Alignment pushed status

Phase 5B-B6.1 is a `docs-only authority / contract correction`. Starting GitHub
pushed `main` was `4d8de6817182497fc95bf9de8e48c89884c63ef4` (`docs: record
Phase 5B-B6 push status`). Primary implementation
`0aba8026c9604097b5a87d12cb0b9c6f6a7588cf` (`docs: align Phase 5B-B6
planning authority`) is a non-merge commit with sole parent `4d8de6817182497fc95bf9de8e48c89884c63ef4`
and changes exactly `docs/structured_review_decision_workflow_planning.md`. It
was fast-forward merged into `main` and first-pushed; local `main`, local
`origin/main`, direct remote `main`, and GitHub read-back aligned to the
implementation commit.

The planning authority now distinguishes the historical B5 state, the current
implemented/committed/fast-forward-merged/pushed/status-corrected B6 state, and
the future Phase 5D boundary. B5 still records B6 as proposed only, unapproved,
and not implemented at B5 completion. B6 remains frontend-only,
current-response-only, and non-persistent, with `CompletedResultPanel` ownership,
controlled `StructuredResultReview` presentation, `family:index` identity, four
exact dispositions, and the optional 500-character analyst note unchanged.

Markdown heading hierarchy, duplicate headings, code fences, the disposition
table, relative links, exact SHA/status terminology, UTF-8 without BOM,
LF/final-LF/trailing-whitespace, file mode, secret/machine-path review, complete
one-file diff, and `git diff --check` passed. Runtime gates were omitted—not
passed—because the primary implementation and this correction are pure Markdown.

Runtime, tests, dependencies, configuration, API, schema, provider, analyzer,
evidence, storage, privacy, retention, and report/export behavior are unchanged.
The FastAPI wrapper remains exactly nine operations; public schema remains
`3c.3`; Project Records remains metadata-only; decision triage remains
current-response-only; and no raw-input or generated-snapshot retention was
added. No pull request, tag, or GitHub Release action occurred.

This compact status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here.

### Phase 5A-A8 — Manual Intake Bounded Candidate Sorting pushed status

Phase 5A-A8 is complete. Implementation commit
`b481774eacf3d2456753adbc718b08c97b4e94e3` (`feat: add bounded Manual Intake
candidate sorting`) has sole parent and verified pushed baseline
`67b537e4fa82694a7c3eac2c386d615ecbca75b0`, was fast-forward merged into
primary `main`, and was first-pushed successfully. Local `main`, local
`origin/main`, the direct remote ref, and GitHub read-back all temporarily
aligned to `b481774eacf3d2456753adbc718b08c97b4e94e3` before this separate docs-only
authority correction.

- Competitor and feedback sections own independent process-memory sort modes:
  Original order, Review state, Mapping readiness, and Primary label A–Z.
- The render path is authoritative indexed rows, then review filter, find, stable
  section-local sort, and render. Comparators use authoritative index as the sole
  final tie-breaker and never mutate candidate arrays, generated File order, or
  approved-only handoff.
- Successful Restore and Reset return both modes to Original order. Ordinary
  candidate, import, review, draft, handoff, and React mode-switch actions retain
  the active modes; sort state is absent from dirty calculation and C1 storage.
- Timeout follow-through classified the failures as **C — reproducible test-cost
  defect**, not a runtime performance defect. The original timeout identities were
  the Custom Analysis cancel/replace case at 16.910 seconds and the Strict Mode
  handoff case at 15.416 seconds against unchanged 15-second budgets. The first
  reproduced 2/3 and the second 3/3 in isolation; a pre-fix full-suite matrix later
  reproduced only timeout exits, with no assertion, Worker/RPC, `onTaskUpdate`, or
  unhandled error.
- The follow-through changed tests only. It reduced redundant Custom result-view
  rerenders and replaced expensive Manual Intake UI setup with equivalent bounded
  draft fixtures where that setup was not the behavior under test. A final focused
  run exposed the A8 ID-keyed selection/collapse/focus case at 34.157 seconds versus
  its unchanged 30-second budget; removing its unnecessary third card retained all
  assertions and reduced the exact test to 6.38–8.30 seconds across 3/3 runs.
  During final closure, an existing import-error boundary test asserted focus
  synchronously ahead of its `useEffect` under related-suite load. Changing only
  that assertion to await the existing `waitFor` closed the race, and its exact
  regression passed 1/1. No runtime, CSS, dependency, configuration, worker, retry,
  or timeout setting changed.
- Before that final assertion hardening, the 2-file focused A8 pair passed 21/21 in
  3/3 runs at 56.21, 49.65, and 47.66 seconds, while the canonical default-parallel
  full frontend suite passed 19/19 files and 404/404 tests in 3/3 runs at 302.21,
  284.45, and 295.21 seconds. On the final commit candidate, typecheck passed; the
  focused pair passed 21/21 in 62.83 seconds; the related boundary group passed
  218/218 in 262.55 seconds; and the canonical full suite passed 19/19 files and
  404/404 tests in 284.31 seconds. Default pool, isolation, file parallelism,
  retry, and timeout remained unchanged. The 588-module production build passed;
  its existing Vite chunk-size warning remains informational.
- Ruff format and lint passed, mypy reported no issues in 37 source files, and the
  full offline pytest suite passed 318/318 in 59.66 seconds. Final
  `git diff --check`, UTF-8-without-BOM/LF/final-LF review, filename/mode review,
  and complete diff review passed.
- Connected Chrome on FastAPI `127.0.0.1:8011` without reload and strict-port Vite
  on `127.0.0.1:5173` exercised all four exact sort modes in both sections, stable
  equal-label ties, empty labels and missing mappings last, independent section
  modes, batch/manual creation, competitor CSV plus feedback TXT/CSV import,
  duplicates, atomic invalid import, review movement, selection/filter clearing,
  collapse/expand, deletion, keyboard/focus continuity, find composition, and
  preserved sort modes across handoff.
- The Chrome handoff proved hidden approved rows were included in authoritative
  original order even while the visible cards used A–Z order. Fresh Preview and a
  deterministic mock Run produced schema `3c.3`, two normalized `cmp-*` and two
  normalized `fb-*` records, Review evidence detail with supplied provenance,
  Markdown/JSON views, and no Manual Intake candidate IDs in the public JSON. The
  Markdown download control was activated, but the automation surface did not
  expose a download event, so actual download completion and native Save As are not
  independently reported as passed.
- CDP observation recorded zero requests for sort, import, invalid-import, find,
  review, and handoff actions. Only the expected two `/api/custom/preview` and two
  `/api/custom/run` requests occurred after handoff; the first Run returned the
  expected deterministic input-validation message before corrected feedback enabled
  the successful fresh Preview/Run. The browser warning/error console was clean.
  Connected Chrome `setFiles(...)` proved real browser upload of exact local fixtures
  but did not exercise the native Windows file-picker dialog.
- The same A8 runtime/CSS tree had already passed deterministic 320, 390, and 640
  CSS-pixel reflow with no root overflow or out-of-bounds controls; follow-through
  changed tests only. Real Chrome 200% zoom was not independently verified because
  the available automation surface could not observe browser chrome. Deterministic
  reflow, keyboard, focus, interaction, console, and network acceptance were
  completed instead.
- Public schema `3c.3`, exactly nine API operations, provider/analyzer/evidence,
  report/export, Project Records, dependency/configuration, storage/privacy, and
  fixed v0.7 tag/Release boundaries are unchanged. No pull request, tag, or
  GitHub Release action occurred.

This compact pushed-status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub rather than recorded recursively here.

### Phase 5A-A8 Docs-only Public Authority Alignment pushed status

Phase 5A-A8 Docs-only Public Authority Alignment is complete. Docs-only
implementation `b2e8df3ae72c82af59310e582fc7576294e125cb` (`docs: align Phase
5A-A8 public authority`) is a non-merge commit with sole parent and verified
baseline `66312e5b2def4c6db76a05022248c86aab072156`, changes exactly `README.md`
and `docs/demo_walkthrough.md`, and was fast-forward merged and first-pushed.
Those public/reviewer documents now describe A8 as complete, fast-forward
merged, and pushed. The last pushed runtime implementation remains
`b481774eacf3d2456753adbc718b08c97b4e94e3`.

Runtime, tests, dependencies, configuration, API, schema, provider, analyzer,
evidence, storage, privacy, retention, and report/export behavior are unchanged.
Runtime gates were intentionally omitted—not passed because the implementation
and status correction are pure Markdown. No pull request, tag, or GitHub Release
action occurred. Phase 5B-B4 and adjacent runtime capabilities were neither
approved nor started by this slice.

This compact status correction changes only `PROJECT_HANDOFF.md` and
`docs/history/milestone_history.md`. Its own final pushed `main` SHA must be
resolved from GitHub in the next session rather than recorded recursively here.

Phase 4 is complete at the fixed v0.7 Analyst Intake and Continuity checkpoint.
Phase 5 now includes the bounded `Phase 5A-A1 — React Design System Foundation`,
`Phase 5A-A2 — Bounded Competitor Batch Entry`, `Phase 5A-A3A — Manual Intake
Candidate Card and Field Migration`, `Phase 5A-A3B — Manual Intake
Workspace Chrome and Review Controls Migration`, `Phase 5A-A4 — Manual Intake
Selected Review Actions`, and `Phase 5A-A5 — Manual Intake Bounded Candidate
Find`. A1, A2, A3A, A3B, A4, and A5 are complete and pushed. A4 adds volatile
visible-card selection and confirmed atomic review-state actions. A5 adds only a
bounded local presentation find with process-memory query state and unchanged
candidate arrays, readiness, serialization, handoff, backend, evidence, storage,
and retention contracts.

Phase 5A-A6 — Manual Intake Candidate File Import Contract Planning is complete,
fast-forward merged, and first-pushed as a docs-only / planning-only slice. It
selected the bounded dependency-free React-local parser contract. Phase 5A-A7 —
Manual Intake Bounded Candidate File Import MVP is complete, fast-forward merged,
and first-pushed at implementation
`1ee3de4b5955a085e7612bd130a7d1c282266a02`, with sole parent and baseline
`be2829ef2a7bb1f1917d203c09a291931f7c7ec5` and exactly 17 approved files. Phase
5A-A8 — Manual Intake Bounded Candidate Sorting is complete, fast-forward merged,
and first-pushed at implementation
`b481774eacf3d2456753adbc718b08c97b4e94e3`, with sole parent and baseline
`67b537e4fa82694a7c3eac2c386d615ecbca75b0` and exactly 15 implementation,
test, style, and authority/documentation files.

Phase 5B-B1.1, Phase 5B-B1 — Structured Result Review Core, Phase 5B-B2 —
Structured Review Evidence Trace Navigation, Phase 5B-B2.1 — Evidence Detail
Local Fail-Closed Contract Hardening, Phase 5B-B3 — Structured Review Local
Navigation and Focus Continuity, Phase 5B-B4 — Structured Review Analyst
Shortlist, and Phase 5B-B5 — Structured Review Decision Workflow Planning are
complete and pushed. B1 adds the shared strict structured Review; B2/B2.1 add
and harden local evidence trace; B3 adds local navigation/focus; B4 adds the
volatile current-response shortlist; and B5 selected the bounded decision-triage
contract. Phase 5B-B6 — Structured Review Current-Response Decision Triage MVP
is complete and first-pushed at implementation commit
`1fbe03b60379356a3540f224f84352d4f8e142e0` after a fast-forward merge. B6
adds only response-local dispositions and optional notes for shortlisted items,
with no effect on analyzer output, evidence, reports, downloads, persistence,
or backend contracts.

Phase 5C-C0 is complete and pushed as the docs-only Manual Intake draft
persistence and recovery planning decision. Phase 5C-C0.1 is complete and pushed
as the contract correction for conflict/Replace metadata, page-session privacy
consent, and the saved-versus-unsaved lifecycle. Phase 5C-C1 is complete,
fast-forward merged, and pushed at material implementation
`98a815a7aa07ee0136932ac3b5a75386c2960013`, with pushed-status baseline
`c0c6c33b91e81c435415c13bea9863c9bac5a81f`; it implements one explicit
browser-local saved draft, no autosave or automatic Restore, zero draft network
requests, no Project Records reuse, and no evidence change.

Tooling Maintenance — Vitest 4.1.10 Migration and Default-Parallel Windows Test
Execution is complete and pushed. The active Windows canonical full-suite contract
uses Vitest 4 default parallelism with no repository worker cap; A7 verified that
contract at `availableParallelism = 8`. Maintenance — React Custom Form 320px
Reflow Hardening remains the narrow-layout prerequisite. No Phase 4C-C17, Phase
5A-A3C, Phase 5B-B3.1, or other adjacent runtime capability beyond the completed
C1/A5/A7/A8/A9/B4 pushed slices is approved or started. Deferred capabilities are
not permanently excluded; each still requires a concrete user problem, a bounded
slice, and explicit approval. The Codex Environment Manual Action Root Resolution
Hardening issue was not implemented by A3B and still requires a separately
approved configuration/governance slice. C1 granted only its explicit
single-draft browser-local recovery contract. A5 later separately implemented
bounded local find, A7 implements bounded Manual Intake candidate file import,
A8 implements independent bounded process-memory competitor/feedback display
sorting, and A9 implements fail-closed local navigation from aggregate mapping
blockers to current first-missing-field controls on the pushed current baseline.
The validation results and limitations are recorded above.
Broader browser persistence, multiple or named drafts, autosave, draft history,
IndexedDB, backend-owned draft persistence, Project Records draft reuse,
cross-device sync, broader/persistent/cross-workspace sorting/search,
source-acquisition connectors/crawlers beyond A1, identity providers beyond C1
and E3, API expansion beyond the current sixteen operations, schema, provider,
analyzer, accepted-evidence expansion, general history, full report snapshots,
decision edit/resave/inheritance/comparison/replay, and broader retention remain
unapproved. D1 adds only explicit snapshot-scoped capture and read-only historical
inspection; B6 remains the authoritative live current-response triage owner.

### Delivery-surface strategy

React remains the primary product-evolution surface and carries the A1 MUI
theme/shared-primitives foundation, A2 bounded competitor/feedback batch panels,
A3A controlled candidate-card and field presentation, A3B Manual Intake
workspace chrome and review-controls presentation, A4 visible-card selection
plus confirmed atomic review actions, A5 bounded local process-memory candidate
find, completed A7 bounded explicit candidate file import, and A8 independent
bounded process-memory competitor/feedback candidate sorting. Later Manual Intake
ergonomics, decision/reporting workflow, durable workspace/source workflow, and
broader browser interaction remain unapproved candidates.

Streamlit remains the stable credential-free demo and reference analysis
surface. It continues to prove Hades/Trails Examples, bounded Custom uploads,
factual Preview, shared analysis results, evidence/trace/audit/source-register
inspection, current-response Markdown/JSON downloads, existing metadata-only
local records, and bug/compatibility/contract maintenance.

React-first capability does not require Streamlit feature parity by default.
Parity is considered only when a shared analysis contract changes, lack of parity
would make Streamlit incorrect or misleading, Streamlit is the target surface
for that user story, or the user separately approves a parity slice. The MUI
foundation and A2 competitor batch entry are React-first. Advanced browser
interaction, decision review/brief, and source-candidate UI may also be delivered
React-first if separately approved.

CLI remains the headless, shared-service, automation-friendly analysis proof; it
does not need every browser-workspace feature. FastAPI remains a local delivery
wrapper with exactly twenty operations, not a production API platform. D1's
explicit read is the sole tenth operation, A1's fixed Steam News fetch is the sole
eleventh, C1's fixed IGDB identity resolver is the sole twelfth, E3's fixed
Wikidata identity resolver is the sole thirteenth, G2's checked-in report
catalogue/run pair is the sole fourteenth/fifteenth, G4's selected exact-ID IGDB
game-profile report is the sole sixteenth, direct G9B's explicitly bound IGDB +
Steam Store limited-report operation is the sole seventeenth, G9B.2's strict user-
page begin/submit/cancel route is the sole eighteenth, G10B's direct bilingual
player-feedback report is the sole nineteenth, and its capability-isolated browser
continuation is the sole twentieth. No further API expansion is implied.

The retention decision is: preserve Streamlit through any separately approved
Phase 5A and Phase 5B work, freeze feature expansion by default, and re-evaluate
it at the next major product checkpoint. Streamlit is not being removed now, and
this policy is not a permanent-retention promise. Its low-friction credential-
free proof, Python-only setup, shared-core independence from React, and value as
a migration reference outweigh removal cost today; removing it would not solve
Manual Intake burden and would add immediate docs/tests/dependency migration
cost without direct user value.

Future retirement requires separate planning and explicit approval. Minimum
criteria include stable React coverage of Examples, Custom Preview/Run, evidence
inspection, and downloads; simple reliable React demo setup; no unique valuable
Streamlit user story; sufficient React plus CLI primary-UI/headless proof; a
material reduction in dependency, test, documentation, or duplicated
presentation burden; a migration/deprecation notice; and no change to analysis,
evidence, schema, or export contracts. If approved, the preferred sequence is
planning, maintenance-only/deprecation, default-demo/setup update, at least one
Release checkpoint of overlap, then a separate runtime/dependency removal slice.

## History

For the complete milestone and original planning history, see:
[docs/history/milestone_history.md](docs/history/milestone_history.md).
