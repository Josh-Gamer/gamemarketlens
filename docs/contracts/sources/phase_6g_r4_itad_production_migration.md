# Phase 6G — R4: ITAD Production Constraint Migration, Existing-Data Preservation and Closed Application Re-admission

## Verified outcome — 2026-09-19 17:42 UTC

**COMMITTED_VERIFIED. Same-material new startup is closed. ITAD live NOT RUN.**
The author explicitly requested diagnosis and correction after the connection
stop. The approved r4ad0015 → r4it0016 transition is now complete; this adds
production structure, bounded data preservation and actual-principal admission,
not acceptance of real ITAD information or public Minimum closure.

### Fresh authority and connection correction

Starting main `26a4852bdf1c8b92602b858a3e05e4d61932e43e`, tree
`c3d463501ee8580f5c2b6134d7012d102c5ed546`, sole parent
`efa5de50c3d93df5f4dddae7868b5cc194592e6b`, title
`docs: record R4 connection-stop delivery and docs CI`.
Native fetch/FETCH_HEAD/main/origin/direct and GitHub agreed, clean 0/0.
Assigned/main worktree remained the primary checkout; other worktrees and their
occupied branches were untouched, with no ongoing Git operation. Before recovery
creation, migration and documentation, MOVED MAIN remained clear. The progression
from the original d49f80d consists of this slice's own documented checkpoints.

A fresh reproduction at17:09:49.984055Z exposed the previously suppressed error:
libpq could not open the root CA file at the worktree's non-ASCII path, although
Python could read it. Changing only this task's CA path to an ASCII temporary
copy with identical bytes/SHA-256 restored the audit connection at17:11:41.122822Z.
The identical bundle SHA-256 was
`9cc2a774b5198dcff14d9be1e66091f538975d867ce029a96bce15a55dfd730f`.
This is evidence for the reproduced path-loading failure; the original16:50 raw
exception was not retained and is not retroactively reconstructed. No certificate
content, trust store, TLS verification, password, grant, Windows/Git/proxy/DNS or
Environment setting changed. verify-full, installed CA, required channel binding,
no pooling and no automatic retry remained. PostgreSQL returned18.6 (6569466).

Two task-only preflight corrections preceded all production writes. Audit lacks
EXECUTE on research_cost_revision; its check now reads the version table directly
and compares the shipped fixed catalog fingerprint, without granting EXECUTE.
The report set also contains the older user-deleted child report-5e0ac2c0bf74,
already documented in [real recovery acceptance](../data/r4_real_report_recovery.md).
It was included in preservation, not removed or treated as unexplained new data.
Neither correction was a migration attempt or verified migration rollback.

### Pre-write admission and one recovery branch

The exact Neon project spring-water-72485860, production br-square-heart-armkku0s,
endpoint ep-restless-night-arv3aoeu and database gmi_portfolio were reverified.
The direct host came from that endpoint's masked, pooling-off connection entry.
Free showed4/10 branches,5.22/100 CU-hours,0.03/0.5GB storage and0.08/5GB transfer;
metrics may lag one hour. No purchase or upgrade occurred. Render Free still ran
accepted8368612 at dep-dan54d0jo6nc739762h0 with no observed queued/in-progress
deployment. Its latest pre-write startup was09:15:21.544070Z, closed/null/null.

Preflight completed17:23:21.450110Z. The version table had exactly r4ad0015;
both old CHECKs were validated and matched the source-defined fingerprint.
The complete applicable cost/disablement catalogs matched their fixed source
expectations. All12 application tables had expected schema ownership, RLS and
FORCE RLS. Existing audit SELECT visibility was complete and row_security_active
was false; its existing BYPASSRLS and membership were observed, never enabled by
this task. The actual migration login was nonsuperuser with no create-role,
create-database, replication or bypass privilege, and only the expected
non-inherited SET membership in gmi_schema_owner. It owned the version table.
No privileged audit connection substituted for migration or application logins.

Exactly one current-data-and-schema branch was created from production:

| Recovery fact | Observed value |
| --- | --- |
| Name | r4itad-pre-migration-20260919t1725z |
| Branch | br-odd-union-arko08d4 |
| Parent | br-square-heart-armkku0s |
| Console creation time | 2026-09-19T17:30:03Z, displayed second precision |
| Creation receipt | Branch created successfully; forked in1.76 seconds |
| Automatically attached endpoint | ep-withered-hat-ar0vii28, verified on this new branch and deleted once |
| Final compute state | No compute; Add a compute shown |
| Manual custody deadline | **2026-09-22T16:29:28.551199Z** |

The console offered a parent-LSN copy control, but no LSN value was collected;
no LSN or microsecond precision is invented. No connection or restore drill ran
against this copy. Production and older endpoints/copies were not changed.
Automatic approval review initially rejected selecting Auto-delete=Never as a
retention-setting action. The author then explicitly approved that exact form
selection; it succeeded before the sole Create action. No automatic TTL/reminder
was established, and Never does not extend the manual deadline or promise future
automatic deletion. This is neither off-site/WORM nor enterprise recovery acceptance.

### One transaction and independent committed evidence

The unchanged delivered env.py and r4it0016 migration used
config.attributes["connection"] and one caller-owned outer transaction.
The exact target was r4it0016, never head/stamp or copied ALTER SQL. Fixed local
search_path resolved the existing public version table; its unique predecessor
and old fingerprint were rechecked and its row locked before upgrade. The
migration's SET LOCAL ROLE and ACCESS EXCLUSIVE lock remained transaction-local.

Budgets: connect5s, lock2s, statement30s, idle-in-transaction60s, total write120s
(the latter also enforced by PostgreSQL18 transaction_timeout). Six focused
synthetic checks passed for exact target, one outer transaction/commit, pre-upgrade
and pre-commit failures, commit-response loss and rejection of a second attempt;
Alembic's external-transaction context left the caller transaction active without
an implicit commit. No full13-gate PG/product/Auth0/capacity suite was rerun.

| Execution result | Actual |
| --- | --- |
| Write start | 2026-09-19T17:34:07.693045Z |
| Upgrade / commit attempts | **1 / 1** |
| Commit acknowledgement | 2026-09-19T17:34:24.340494Z |
| Write transaction elapsed | **16.637 seconds** |
| Migration rollback / retry / downgrade / restore | **0 / 0 / 0 / 0** |
| Independent committed acceptance | 2026-09-19T17:36:15.986312Z; **COMMITTED_VERIFIED** |
| Final closed/data recheck | 2026-09-19T17:42:09.049129Z; equal |

New read-only connections confirmed exactly one r4it0016 row, both complete
validated CHECK definitions and old-seven-plus-exact-ITAD combinations. The fixed
old/new CHECK fingerprints remain the two source constants recorded below.
Full cost fingerprint remained
`9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d`;
full disablement fingerprint remained
`ae2a025f808546bfdf88a4c0151e9288177300688b1d89886a9849b435076bc8`.
Other table/column/constraint/index/policy/function/role/membership/schema/version-
table ownership and ACL projections were equal; the aggregate structural digest,
excluding only the two authorized CHECK definitions, stayed
`f0cedb63072cb67a916e7154da0bcf94da664ec3934839c746bb1579aaf14ae6`.
All six actual logins retained equal effective table/column/function privileges.
Authenticated, pre_auth and auth independently passed the shipped read-only
application admission before and after, recognizing r4it0016 afterward.
Operator/audit performed applicable catalog checks only; no disable/export probe.

### Preserved data and hosted closed re-admission

All12 finite stable-field count/hash projections matched before, independently
after commit and after startup. Hashes were computed inside PostgreSQL; report
bodies, original bytes, identity values, token/hash/PKCE/key material were not
output or saved. Actual artifact bytes were hashed in the database and checked
against stored lengths/hashes. Secret fields were excluded from projections.

| Preserved scope | Count / result |
| --- | --- |
| Reports / active / user-deleted tombstones | 8 / **5** /3, including the separately documented older child |
| Original artifacts | 10, total564057 bytes, length/hash mismatches0 |
| Users / identity bindings / sessions | 2 /2 /15 |
| Cost control / owners / operations | 1 /1 /21 |
| OIDC attempts / security audit / disablement records | 31 /200 /1 |
| Authentication control | 1 |
| ITAD report rows | **0** |

The five named active reports and two recently named deleted reports exactly
matched; the third tombstone has the historical explanation above. Global was
enabled=false, A eligible=false and active, B disabled. Global/A spent each
**29045550 usd_nano**, limit each**2150006630**, max_active each1, held/active each0;
active operations0 and unknown/dispatched0. The two scopes are not summed or reset.
Stable projections include report lifecycle/lineage and all finite cost states.
Identity last_seen and session last_seen/idle expiry were excluded from stable
hashes; their separate counts/min/max also matched. This does not claim every
excluded dynamic or secret field equal at every moment or freeze ordinary traffic.

Only after COMMITTED_VERIFIED, one Restart service was issued. Events recorded
Service restarted by you at17:37 UTC, displayed minute precision. A Live tail
selection was rejected by automatic approval review as a monitoring stream; it
never started. A finite Last hour startup query was used instead. With no new
startup initially present, the sole approved cookieless root GET started at
17:39:31.012184Z and returned TimeoutError at17:40:01.334395Z. The async request
budget was30s; measured30.322s includes TLS-context preparation/cleanup. No HTTP
status/200, response body, redirect follow or second request is claimed.

The subsequent static log showed new boot125df49f9ca54409b85ee80f4d1ea151,
instance k5h8j, sequence1 at**2026-09-19T17:40:39.684216Z**: **closed**, policy and
ends_at null, SDK2.54.0, followed by Application startup complete. It differs from
the pre-write boot. Final service read-back retained exact accepted material
83686126752a573907865f5138fef27068813e49 and dep-dan54d0jo6nc739762h0; no new deployment
ID is invented. No Deploy latest/specific/cache-clear or configuration/key/mode
change occurred. Logs do not contain a schema field: independent DB evidence,
new startup and the timed-out HTTP observation remain distinct. No long-term
availability or ITAD live acceptance is inferred.

The credential process exited17:42:54.436264Z. This task's three temporary scripts
and identical public CA path copy were removed; no credential file or private
receipt was retained. Conversation/tool-call retention remains as explicitly
accepted, without an erasure promise. All old objects and deadlines below remain
unchanged; their disposition is not established by this migration. The new copy
has its own same-or-earlier deadline and must be handled by the author by then.
The only next candidate is separately bounded personal ITAD live acceptance once
the seven concrete execution inputs below are settled. No ITAD live, report deletion,
children, third-game or R5 work was performed. All three task-owned console tabs
were closed after evidence collection; unrelated browser state was preserved.

### Documentation manifest and chronological CI correction

The seven-file material manifest is this operations record, PROJECT_HANDOFF.md,
docs/history/milestone_history.md, docs/v1_source_support_matrix.md,
docs/phase_6g_r4_itad_price_snapshot.md, README.md and docs/architecture.md.
README received only the newly contradicted production-status correction; the
architecture paragraph was separately approved by the author. No runtime code,
migration, test, dependency, workflow or Environment file changed. AGENTS.md,
docs/sample_report.md, docs/project-positioning.md and docs/demo_walkthrough.md
were reviewed unchanged: operating rules, sample content, product scope and user
workflow did not change in this production-operations slice.

The preceding status head 26a4852bdf1c8b92602b858a3e05e4d61932e43e has successful
[docs CI 35456661266](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35456661266),
job 105933048606; its 19 product steps were skipped, not passed. The older product
CI 35433157342 / job 105871199462 at 8368612 and docs CI 35433304976 /
job 105873734314 at d49f80d remain separately recorded below. The original 08:55
pending observation remains valid for its time; later deployment/closed evidence
and this successful migration are subsequent observations, not retroactive claims.
Git delivery and this material's exact automatic docs CI are recorded in the
handoff and milestone ledger after the push actually occurs.

## Earlier resumed outcome — 2026-09-19 16:51 UTC

**NOT_STARTED: the first audit connection could not be established.**
The author subsequently chose conversation-based credential input and explicitly
accepted chat/tool-call retention, replacing the earlier input-only restriction.
Six existing database login credentials were supplied. They were sent to the
task process through non-echoing standard input, not command-line arguments,
environment variables, a credential file, Git, or a report. No memory-only,
transcript deletion or secure-erasure guarantee is claimed. No password or grant
was changed. The former missing-input blocker is resolved; connection admission
is now the blocker.

Fresh resumed authority: `4688f31ff46d8674d389b5d7339898b2f02d2a6f`, tree
`06e55534f7665f43dd241f41a594e3908c27b6b9`, sole parent
`db5cf83d4b3af44cc01b9168ffda3295c60ca2f0`, title
`docs: record R4 migration blocker delivery and docs CI`.
Native fetch/FETCH_HEAD/main/origin/direct and GitHub agreed, clean 0/0.
Assigned and main worktree are the primary checkout; the existing local docs
branch was fast-forwarded to this baseline. Other worktrees were untouched.
MOVED MAIN checks before resumed execution and documentation agreed; the change
from the original d49f80d is this slice's own previously delivered documentation.

The same exact Neon project/production branch/database/direct endpoint were
matched again in Chrome. Pooling was off; the masked connection entry exposed
the same direct host listed below. Free project usage showed **4/10 branches**,
**5.22/100 CU-hours**, **0.03/0.5 GB storage**, **0.08/5 GB transfer**, with the
console's one-hour-lag qualification. Only the four previously recorded branches
were present. No recovery branch or compute was created. Render still identified
the accepted8368612 material and dep-dan54d0jo6nc739762h0. The latest observed
startup remained09:15:21.544070Z, boot4b1762ef6484400a843a7699803af70d,
closed/null/null and startup complete; later09:30 shutdown lines are consistent
with the Free instance sleeping. No later boot or post-migration admission is
claimed, and no application root request was made.

Current-worktree Python/import/editable ownership and declared dependency
requirements passed; the schema-2 Setup marker remains present, with no Setup
refresh or Environment change. An initial probe used the wrong distribution
name; the corrected probe read the name from pyproject.toml and passed. This was
a local probe correction, not a dependency repair. A credential-free synthetic
getpass probe verified no terminal echo. The new thin task script imported the
delivered catalog and actual-principal admission owners; it was syntax-checked.
No new transaction-ownership, PostgreSQL or product acceptance is claimed.

| Resumed execution item | Actual result |
| --- | --- |
| Credentials loaded in task process | 2026-09-19T16:50:11.942589Z |
| First audit connection attempt | SQLAlchemy engine.connect did not return an admitted connection |
| Failure receipt | 2026-09-19T16:50:18.880182Z; OperationalError, no SQLSTATE |
| Failure detail limit | Raw exception detail was suppressed and not retained; password/network/TLS/server-wakeup cause is unestablished |
| Successfully returned audit connections / task SQL snapshots | 0 / 0 |
| Other actual principal connections/admissions | NOT RUN |
| Recovery creations / upgrade / commit / migration rollback | 0 / 0 / 0 / 0 |
| Render restart / public-root GET | 0 / 0 |
| Credential process exit | 2026-09-19T16:51:19.474042Z |

The rejected connection did not establish current_database/session_user, actual
server version, predecessor, unfiltered audit visibility, either CHECK profile,
controls, report set or data-preservation digests. Credentials were received but
not validated. No successful connection, rollback verification, SQL change or
data equality is inferred from the exception. The process disposed its engine
and exited; it did not automatically retry or relax TLS. The script explicitly
selected verify-full, installed CA, required channel binding, no pool/retry,
5s connection and connection-local 2s lock/30s statement/60s idle budgets.
The120s write budget was not entered.

No report body, original bytes, identity binding, session token/hash, PKCE or
ledger left PostgreSQL because no task SQL snapshot ran. The five active and
two user-deleted reports, fees and A/B/global state remain archived expectations,
not fresh results. No existing data/copy/download was deleted, restored or
extended. Fresh16:51:24Z preceded all deadlines listed below; disposition remains
unverified. The prospective new copy still has deadline
2026-09-22T16:29:28.551199Z, but **no new copy exists**.

The bounded execution stops here. **Unique next candidate: authorize a finite
diagnostic of the same direct database connection**, preserving redacted failure
classification before any repeat attempt; then resume this same R4 migration
only after its connection and fresh preconditions are established. This is not
an automatic retry, a new product phase, ITAD live or report deletion.
The original attempt and its chronological evidence remain below. Current
Git/CI/cleanup read-back belongs in the handoff; only the five approved Markdown
status paths change. No full product/13-gate PG/Auth0/capacity suite is rerun.

## Initial attempt — 2026-09-19 10:14 UTC

**NOT_STARTED. Production migration and its acceptance remain incomplete.**
The author approved this bounded production-operations slice. Fresh repository,
platform and source-contract reads completed. A local masked input page was made
available for the five necessary existing database logins: migration, audit,
authenticated, pre_auth and auth. No credentials were submitted; the input
process reported `credentials_pending` and exited at the 10:14:52Z closing check.
The local listener and three task-created Chrome pages were closed; task-owned
input/orchestration scripts and their generated bytecode were removed. No
credential file, retained private receipt or new data copy was created.
No old private credential/script directory, environment secret or supplier key
was read. Missing input is not revocation of the author's approval, a failed
migration, a verified rollback, or a database data-preservation pass.

No production database connection was opened. Recovery branches created: **0**;
forward upgrade attempts: **0**; migration commit attempts: **0**; migration
rollback attempts: **0**; Render restarts: **0**; public-root GETs: **0**.
No new copy or compute endpoint exists as a result of this attempt. The original
r4ad0015 production baseline was not queried and is therefore not freshly verified.
The intended r4ad0015 → r4it0016 transition has not been performed by this slice.

## Fresh authority and approved resources

Start UTC: `2026-09-19T09:45:07Z`. Starting pushed main:
`d49f80dc76fb808744d196ab2be0d8e80bf608e1`, tree
`fbe0c939722dbcfdaeb34dbecb5fd6d03f4a1e78`, sole parent
`83686126752a573907865f5138fef27068813e49`, title
`docs: record R4 ITAD bounded delivery and CI status`.
Fresh native fetch/FETCH_HEAD/local main/origin/main/direct remote and GitHub
SHA/tree/parent/title agreed. The assigned primary checkout was clean, 0/0, with
no merge, cherry-pick, revert, rebase, bisect or index-lock marker. Other registered
worktrees and their occupied branches were left unchanged. The local docs branch
is `codex/phase-6g-r4-itad-production-migration`; no remote feature is authorized.

MOVED MAIN was checked at the start, during preparation and before documentation
work: the expected starting main remained unchanged. No recovery-creation or
migration boundary was crossed, so their immediately-before-write checks did not
run. Delivery and final authority are recorded in the handoff after they happen;
this slice's own authorized documentation progression is distinct from external
drift. No force operation, divergent merge or transport reconfiguration occurred.

| Resource | Fresh console observation |
| --- | --- |
| Neon project | `spring-water-72485860`, gmi-portfolio, Free |
| Production branch | `br-square-heart-armkku0s`, production/default |
| Production endpoint | `ep-restless-night-arv3aoeu`, primary, suspended at inspection |
| Database | `gmi_portfolio` in that endpoint's connection entry |
| Direct host | `ep-restless-night-arv3aoeu.c-4.us-west-2.aws.neon.tech`, obtained from the same connection entry with pooling off |
| PostgreSQL | Console major version 18; actual SQL server version NOT VERIFIED |
| Render service | `srv-daj0dkm7bikc73aac6g0`, gmi-portfolio, Free |
| Application origin | <https://gmi-portfolio.onrender.com>; no application request issued |

Current Neon Free billing UI showed 100 compute hours, 10 branches and 0.5 GB
storage per project. The project's branch page showed **4/10**, **5.2/100 CU-hours**,
**0.03/0.5 GB storage** and **0.08/5 GB transfer**. Its metrics explicitly may lag
by an hour and do not update for inactive projects. These are dated observations,
not permanent entitlements. The four listed branches were production and the
three already archived R2/R4 copies; no ITAD migration copy was present. No plan,
payment, quota, compute, role, password or grant was changed.

## Previous pending results: later observations, not rewritten history

The 08:55 status commit's pending statements were valid at that time. This later
read-back adds the following completed evidence without claiming it was known
when that commit was authored:

| Evidence | Exact observed result |
| --- | --- |
| Product [CI 35433157342](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35433157342), job 105871199462 | Push on `83686126752a573907865f5138fef27068813e49`; completed success, updated `2026-09-19T09:13:21Z`; every required product step succeeded |
| Status [CI 35433304976](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35433304976), job 105873734314 | Push on `d49f80dc76fb808744d196ab2be0d8e80bf608e1`; completed success, updated `2026-09-19T09:13:34Z`; scope/final gate succeeded, product steps skipped, not passed |
| Render [deployment dep-dan54d0jo6nc739762h0](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dan54d0jo6nc739762h0) | Auto-Deploy, succeeded/Live, exact source `83686126752a573907865f5138fef27068813e49`; no newer queued/in-progress entry appeared in the inspected deploy list |
| Associated safe startup | `2026-09-19T09:15:21.544070Z`, instance `zwfmp`, boot `4b1762ef6484400a843a7699803af70d`, sequence 1, mode `closed`, policy/end `null/null`, SDK 2.54.0; application startup complete followed |

The accepted product material has tree `e5ec04c2718ad9f96f6af8a5075dd1ebe5597e51`,
sole parent `d8f94d0086175f9c66714b75a4ac40e5f136cbe2`, and title
`test: correct R4 ITAD history acceptance expectations`. Native object metadata
and the exact CI head/tree were checked. Documentation successors do not justify
a new deployment. The startup above predates any migration in this task; it is
**not post-migration re-admission** and does not prove a database revision or
long-term HTTP availability. No unrelated application logs or report bodies were
exported. Earlier failed product CI runs remain failed historical evidence.

## Read contracts, local preparation and acceptance limits

Read the current AGENTS/handoff/relevant milestone entries, ITAD implementation,
source matrix, prior disablement production migration and capacity record, plus
the unchanged Alembic environment/migration, report/cost/disablement catalogs and
application database/resource admission owners. The current source confirms:

- Sole target `r4it0016`, predecessor `r4ad0015`; only the two report CHECKs and
  Alembic's normal version-row update belong to the intended write.
- `ck_automatic_reports_operation_family` and
  `ck_automatic_reports_public_contract` retain the old seven exact pairs and
  add the exact ITAD operation/family/outer with metadata/lineage v2.
- Old CHECK fingerprint:
  `9130ac0662990e653641c426c4f5f3ee0d54af59846608f241bc4b004b094fa3`.
  New CHECK fingerprint:
  `e1be4d2bc09df1a48c8edf7b62cdf0ec23f7878fab1652424162835681a8659e`.
- Full applicable cost fingerprint:
  `9ceca0d41d3f71befea4a4d3ac55244d751cee14761c2cfe2beab7355a0c447d`;
  disablement fingerprint:
  `ae2a025f808546bfdf88a4c0151e9288177300688b1d89886a9849b435076bc8`.
  These are source expectations, not observed production results.
- The application records `_itad_schema` during actual authenticated admission.
  An old boot cannot establish recognition of a later schema change.

Worktree-owned Python 3.13.11, imports, editable metadata and site ownership passed;
SQLAlchemy 2.0.53, psycopg 3.3.5 and Alembic 1.19.2 were present. `pip check` and
all current declared runtime dependency constraints passed. The schema-2 Setup
marker matches this worktree. A supplementary all-file hash assertion failed:
its backend pyproject/README hashes predate later changes. Native history proved
the pyproject difference was the existing test-warning filter; its predecessor
matches the marker, and dependency requirements remain satisfied. No new Setup
run, dependency repair, install, Environment edit or marker rewrite is claimed.

A task-owned temporary orchestration layer imported the shipped catalog/admission
owners and would call `command.upgrade(config, "r4it0016")` with the supplied
caller connection. It did not copy migration ALTER SQL. Six credential-free local
probes passed: actual env.py caller ownership on success/error using SQLite, and
injected single-attempt success, precommit upgrade failure, precommit check failure
and lost-commit-response cases. These prove bounded wrapper control flow only;
they are not new PostgreSQL, production or complete product acceptance. The masked
input served five password fields with no-store/self-only form protection; a
foreign-Origin synthetic submission was rejected without retaining credentials.

Intended budgets remain connection 5s, lock 2s, statement 30s, idle transaction
60s and total write transaction 120s, connection-local only. No production budget
was exercised. TLS remains verify-full, trusted installed CA and required channel
binding; no connection failure prompted weaker validation or any retry.

| Required production gate | This attempt |
| --- | --- |
| SQL database identity/version; actual migration principal and memberships | NOT RUN |
| Exactly one r4ad0015 row, old exact catalog, validated CHECKs, RLS/FORCE RLS, effective privileges | NOT RUN |
| Global disabled; A ineligible/active; B disabled; held/active/unknown zero | NOT RUN; archived values are not fresh facts |
| Five active and two user-deleted reports, bytes/hash/metadata/lifecycle/lineage summaries | NOT RUN; no original opened or downloaded |
| Current-data/schema recovery copy with no compute | NOT CREATED |
| Exact forward upgrade and at most one commit | NOT STARTED: 0/0 attempts |
| Independent committed structure/data/permission checks | NOT RUN |
| Three actual application principal admissions | NOT RUN; no privileged SET ROLE substitute |
| Same-material new boot/restart and optional one cookieless root GET | NOT RUN; conditional authority was not activated |
| Final SQL closure and business-data preservation | NOT RUN |
| ITAD live | NOT RUN |

The finite intended comparison excludes normal last_seen and session idle-expiry
changes from stable digests; attempt/audit fields or counts must be separately
qualified. No digest was collected here, so there is no claimed equality over
any interval. The high-privilege audit login, if provided, would need lawful
unfiltered visibility in enforced read-only transactions; invisibility is not
zero data. Nothing is stamped, seeded, reset, retried, downgraded or restored.

## Custody and unchanged data duties

No report, original download, existing branch, identity, session or ledger was
read through a production database connection, copied, deleted, restored or
extended. The expected archived active set remains `report-5535f7c1f7df`,
`report-b168612ef89f`, `report-5dee1e54b2fb`, `report-dc91b20c3512`,
`report-f9a32bce6da6`; archived user-deleted IDs are `report-20e565687637` and
`report-194c5761fc2c`. **They were not freshly recounted.** The prior global/A
29,045,550 usd_nano spent and 2,150,006,630 caps are archived values, not fresh
query results; the two scopes are never added or reset.

| Existing object / approved prospective copy | Unchanged UTC deadline |
| --- | --- |
| R2 `br-empty-cloud-ardwji9z` | 2026-09-22T00:13:59.317150Z |
| Three old active reports; `br-snowy-credit-arlislu6`; `br-old-paper-ar7pfas0` | 2026-09-22T16:29:28.551199Z |
| Original and (1) JSON | 2026-09-22T16:32:25.113694Z |
| Original and (1) Markdown | 2026-09-22T16:33:15.021781Z |
| Two Reviews roots and that live's necessary private receipts | 2026-09-25T16:00:00Z |
| This slice's approved new recovery branch / necessary private receipt, if created | 2026-09-22T16:29:28.551199Z; no branch was created here |

Start and preparation checks preceded all deadlines; the final fresh UTC belongs
in the handoff/closing report. Disposition is unverified. No TTL, reminder,
monitor, keepalive, cleanup promise or deadline extension was established.
Capacity protection and personal source permission do not discharge custody.

## Delivery scope and the next bounded action

Manifest: this new record, PROJECT_HANDOFF.md, milestone history,
v1_source_support_matrix.md and the necessary dated status link in the ITAD
implementation record. README/architecture/positioning/walkthrough/sample report
were reviewed without edits: no production migration occurred to overturn their
schema/acceptance wording. No production source, migration, test, dependency,
workflow, Environment or configuration file changed. Only applicable document
checks run; the 13-gate ITAD PG suite, complete product, Auth0 and capacity suites
are NOT RERUN. Normal push CI is allowed; no dispatch or manual rerun is issued.
Main-only fast-forward delivery and its compact correction are reported only
when independently read back. No PR, remote feature, tag/Release, visibility or
metadata change, Sources upload or supplier request belongs to this attempt.

**Unique next candidate: resume this same already-approved R4 migration slice**
with the five actual credentials supplied through fresh supported masked/local
input, then recheck current authority/resources/closed state before any copy or
DDL. Do not infer that a historical Free quota, boot or preflight remains current.
No new G18N/R4.2, countdown, source selection or personal-permission application.

A later personal ITAD live still needs server-side key and actual quota/charging
conditions; exact game/IGDB/AppID and runtime-obtained ITAD UUID; US Steam61/GOG35
comparable availability (one shop is partial, no game-hopping retries); a new UTC
window plus source/model request and currency budgets; an explicitly deletable
report ID or lawful available-capacity evidence; report/receipt custody deadline;
and exact save/reopen/byte-hash/closure scope. No old value, report deletion,
USD2.14 budget or window is reused. These missing live details do not bar the
approved migration once its own necessary database input is available.

R1–R3 and prior R4 metadata/Store/Reviews/capacity/ITAD synthetic acceptance remain.
R4 personal ITAD live, children/multi-game quality, real owner export, scoped
removal/full closure, sustained research/author controls/cost/source abuse and
custody/recovery coordination remain open. R5 public signup/verification/recovery/
necessary mail/abuse/support stays before public v1; R6 seven-workstream/human
value; R7 exact scope/version/main/tree/build/deployment/evidence/migration/
rollback and independent release; R8 bounded maintenance remain intact.
Minimum one independently accepted OpenCritic/ITAD/Gamalytic dimension, Preferred
all three; >=3 nondevelopers and 4 games; combined IGDB+Wikidata only; local/Render
use, server-side keys/no BYOK, legacy opt-in and unscheduled ProjectPG remain.
G17AH alone owns 34-row/DA; DA/6a/6b/W8 are not collectively closed.
G17AG amended-byte regression: **OMITTED BY USER — NOT PASSED**.
No FullL3/generic proof/enterprise HA prerequisite or existing v0.9 change.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
