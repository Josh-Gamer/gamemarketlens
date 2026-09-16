# Phase 6G — R4: Author-Assisted Single-Account Disablement and Session Revocation with Data Preservation

Release Roadmap group R4; no new independent phase or G18N designation.
2026-09-17. This bounded implementation closes the author-local use case and its
offline/synthetic PostgreSQL acceptance. Production migration and real account
operations remain separately authorized work. Actual Git, CI and existing Render
automatic-deployment read-back belong in [PROJECT_HANDOFF](../PROJECT_HANDOFF.md).

Starting pushed main: `2e0209d8788298b0d90d8cc5965686200ac8ede2`, tree
`3e3288901a1c4551cbfd46e2a6edd6f7496dc6ee`, sole parent
`00bc0709fd4aebfcf30c4809da95dd949b749948`. Native fresh fetch, local refs,
direct remote and GitHub agreed; assigned worktree and branch ownership were
checked before editing. No old migration bytes changed.

## Author entry and private request

From the assigned worktree's `backend/`, use its own verified interpreter:

```powershell
& .\.venv\Scripts\python.exe -m tools.account_disablement --help
& .\.venv\Scripts\python.exe -m tools.account_disablement disable --request C:\Private\GMI\disable.json
& .\.venv\Scripts\python.exe -m tools.account_disablement inspect --request C:\Private\GMI\disable.json
```

All values below are synthetic examples, not defaults or real authorization:

```json
{
  "operation_id": "11111111-1111-4111-8111-111111111111",
  "owner": "22222222-2222-4222-8222-222222222222",
  "target": {
    "host": "direct.example.invalid",
    "port": 5432,
    "database": "synthetic_database",
    "operator": "synthetic_operator",
    "ca_file": "C:/Private/GMI/trusted-ca.pem"
  },
  "action": "disable_preserve_data",
  "reason": "author_verified_request",
  "authorization_basis": "Synthetic independently verified owner and purpose",
  "valid_from": "2030-01-01T00:00:00Z",
  "valid_until": "2030-01-01T00:15:00Z"
}
```

The strict JSON is at most 16 KiB, rejects unknown/duplicate keys, accepts exactly
one owner and requires a current UTC window of at most 30 minutes. Database,
operator, direct host and absolute trusted CA are explicit. The UUID identifies
the target; the authenticated database principal supplies operator authority.
A future real operation must separately approve the actual operator, owner,
database, purpose, window and credential handling. Do not commit the request.

Password entry uses secure interactive `getpass`; no argv/JSON password or DSN,
.env/BFF/keyring discovery, batch, enable, arbitrary SQL, provider or Web endpoint.
Only the export tool's explicit TLS transport is reused (verify-full, trusted CA,
required channel binding, no ambient libpq credential fallback); its read-only
reader admission is not reused. Import and help perform no database/provider IO.
Real remote TLS and real credentials were not exercised here.

## Atomic state and preservation

Only `role=user` with active/disabled status and NULL deleted_at is eligible.
Active becomes disabled with a legal updated_at; already disabled keeps that
business timestamp. Revoke every retained unrevoked session, including expired
ones, with fixed `author_account_disabled`; original revoked timestamps/reasons
remain. An existing cost owner becomes ineligible; an absent row remains absent.
More than 10,000 retained sessions rejects the whole transaction before mutation.

Outcomes distinguish `disabled`, `repaired`, `already_disabled`, `not_found` and
`rejected`. Missing/admin/deletion_pending/deleted targets have zero business
changes; a minimal operation result is still recorded. Same operation ID binds
owner, actual principal hash, fixed action and reason. Identical requests replay
the stored historical result; conflicting or concurrent duplicates cannot replace
it. No account reactivation or lifecycle repair exists.

IDs, role/creation/deletion fields, identity issuer/sub/email/binding, session token
hashes/rotation/creation/expiry, reports, artifact bytes, lineage and tombstones
are preserved. No global cost switch/policy/limit or owner financial/concurrency
value changes. Existing operation policy/stages/spent/reservations/closed/slot
state remain byte-for-byte unchanged by disablement: no refund, close, cancellation
or release of uncertain occupancy. Already permitted external requests may still
finish; no HTTP cancellation is promised. Subsequent reserve/dispatch is refused;
legal existing settle/close remains possible through its existing settlement owner,
without reopening Web guards, login or research.

This is retained-data access disablement, not deletion, Auth0 SSO logout, remote
browser/file erasure or cross-device instant clearing. The existing protected
identity checks reject disabled users and old sessions on subsequent checks.

## Database authority, locks and finite versions

Additive Alembic `r4ad0015` has sole predecessor `g18m0014`. It adds only
`account_disablement_operations` (owner relationship, operation PK, actor SHA-256,
fixed action/reason, outcome/times/counts) and two exact SECURITY DEFINER functions:

- `gmi.disable_account(uuid,uuid,text,text,timestamptz,timestamptz)`;
- `gmi.inspect_account_disablement(uuid,uuid,text,text)`.

Both are owned by `gmi_operator_function_owner`, with fixed
`pg_catalog,gmi,pg_temp` search_path, fixed SQL, no dynamic identifiers, PUBLIC
execute revoked and execute granted only to `gmi_operator_runtime`. The principal
must be a nonprivileged login with exactly its existing direct inherited operator
membership, no SET/admin option or capability parent membership. UUID/name spelling
cannot satisfy admission. Ordinary authenticated/preauth/auth logins gain neither
these functions nor direct account mutation permission; migration impersonation
fails. No runtime SET ROLE, DDL or BYPASSRLS is introduced.

The audit table has FORCE RLS and function-owner SELECT/INSERT policies/grants.
Function-owner column SELECT/UPDATE grants and matching fixed SELECT/UPDATE
policies cover: users read ID/role/status/created/updated/deleted, write status and
updated_at; sessions read ID/owner/created/revoked, write revoked_at/reason; cost
control read/update singleton solely to take FOR UPDATE; cost owners read owner/
eligible, write eligible. The fixed body never changes the control row. Operator
runtime additionally executes the existing restricted revision reader. No broad
runtime DML grant is added; existing cost function arithmetic/bodies are unchanged.

Lock order is request advisory -> existing cost-configuration advisory -> global
cost control -> owner cost -> user -> sessions ordered by ID. Request hash
collisions only serialize; the full UUID and PK determine idempotency. Existing
cost/user/session locks linearize admission, login, rotation/touch and report
publication. No lock spans network, input or file IO. Transactions use 5-second
statement/idle limits and a 2-second lock timeout, with no automatic retry.

Application startup retains the exact original `g18m0014` profile and a separate
exact `r4ad0015` profile; earlier explicitly accepted g17aj structural compatibility
is unchanged. Startup never migrates, grants or seeds. The new author command
returns `schema_not_ready` on g18m0014 without direct-SQL fallback. Unknown or mixed
versions, altered definitions/ACLs and partial new catalogs fail closed.
The original cost fingerprint remains
`c8a4779ac4b7c459b2cd6cf9138d23dcd572bb3a43245f6d392420494839e433`;
new cost fingerprint is
`498f0da6fabe01373dad029b2128f8d94d5e275d45cbf0dac1f88d29984ed2fb`;
new disablement fingerprint is
`ae2a025f808546bfdf88a4c0151e9288177300688b1d89886a9849b435076bc8`.
Constants are reviewed migration expectations, never learned at startup.

The new export profile retains original data/bytes and includes target-owned
`account_disablement_operations.json` plus manifest counts and actual revision.
It still requires a separately admitted complete maintenance reader; temporary
synthetic reader grants are revoked before ordinary startup re-admission.
Future real reader provisioning and new audit data custody/deletion require
separate approval. There is no automatic TTL or audit deletion. Downgrade refuses
any retained operation history; an empty audit table permits exact object/grant
removal without touching business data, reactivating users or restoring sessions.

## Outcomes and explicit reconciliation

A precommit failure with confirmed rollback is `rolled_back`; inability to confirm
rollback is `rollback_unconfirmed`. Failure to obtain a connection is `unavailable`,
not a claimed rollback. Once commit starts, any error is `commit_uncertain`, even
when a later rollback succeeds. Confirmed commit followed by close/output failure
is `committed_receipt_incomplete`. No retry, new ID, compensating enable or audit
backfill is automatic. Normal receipts contain only operation ID, safe outcome,
times, confirmed change flags and necessary counts; no owner, tokens, connection
settings, raw exceptions or private paths.

CLI exit 0 returns the operation/inspection result (inspect may still explicitly
say historical `uncertain` or `conflict`); 2 is a safe failure without confirmed
commit, 3 is confirmed commit with incomplete handling/receipt, 4 is commit
uncertainty. Preserve the same operation/target/action when investigating.

`inspect` opens a new REPEATABLE READ/READ ONLY transaction and executes only
bounded metadata and stable SELECTs, then rolls back. It reports historical
outcome separately from current invariants; current disabled state alone does not
prove the original call succeeded. Missing history stays uncertain; conflicts and
read failures do not mutate or invent success. If the original window has expired,
obtain a newly authorized finite inspection window while preserving operation ID
and target; that is not authority to repeat disablement.

## Local acceptance and preserved failures

Owners: strict request/domain and author CLI; PostgreSQL operator adapter/catalog
and additive migration; finite BFF/export compatibility; focused unit/migration
regressions; two bounded verifier modules reusing existing foundation primitives.
No frontend, CI classifier/workflow, Render filter or old migration edit.

Current-worktree Setup/interpreter/editable/import/dependency health and pip check
passed without installation. Final affected Ruff format/lint: 25 Python files;
strict source/test mypy: 21 files; strict CLI/verifier mypy: 3 files. Focused offline
run: **222 passed**, covering request/privacy/outcomes, exact warning scope, export,
BFF admission and affected migration history. CLI help passed with no IO; actual
synthetic CLI disable/replay/inspect and broken receipt paths passed in the PG run.
Complete local suites: NOT RERUN — CI-owned under G18L.3 backend-only scope.

Actual PostgreSQL 18.6 run `2ab2eb2d380f`: **12/12 groups passed**, including 12
explicit two-connection races (both orders for login/issuance, rotation, touch,
report publication, reserve and dispatch) plus concurrent same-ID replay.
`pg_blocking_pids` established the actual wait dependency before commit; no arbitrary
sleep, retry or production timeout expansion. Final states checked disabled and
zero unrevoked sessions. A/B raw-field/byte comparisons, B re-login and real BFF
services with synthetic HTTPS TestClient/PG proved application guards; this is not
real browser/Auth0 evidence. Preexisting spent and dispatched/unknown reservations
were retained, then legitimate settlement/close was tested independently.

All four mutation/audit fault points rolled back. Real SQL followed by precommit,
commit-before, real-commit-after, close and output failures preserved their distinct
outcomes; explicit read-only inspection never made a second mutation. Existing
business rows and artifact bytes survived upgrade/downgrade/upgrade, old/new three
runtime admissions passed, new audit exports matched, and nonempty-audit downgrade
refused with all state unchanged. Wrong principals/database/window/revision,
missing table/execute permission, extra write grant and conflicting inspect were
rejected without business writes.

Earlier failures are excluded from acceptance: initial race fixture expected
`signed_in` instead of the existing `issued`/touch `available` contract; an added B
login fixture used a different synthetic subject seed; both were corrected and
rerun on fresh task databases. Initial Ruff/typing invocation/format issues and
one focused run's unwritable temporary directory plus old metadata-limit assertions
were corrected. That focused run was 139 passed/3 failed/80 setup errors, not a pass.
No assertion, test gate, worker contract or timeout was weakened; no automatic retry.
Prior completed PG runs are supporting history, not substitutes for the final run.
Task-only synthetic containers/artifacts are retained; their processes are stopped
at completion. No production credential, database, account, provider or original
custody object was accessed.

## Dependency warning and unchanged responsibilities

The finite upstream check found Starlette issue
[#3497](https://github.com/Kludex/starlette/issues/3497) closed, while
[release notes](https://starlette.dev/release-notes/) still list 1.6.0 as the latest
applicable stable release. Starlette 1.6.0 references the deprecated AnyIO 4.15.1
BlockingPortal alias. Pytest filters only the anchored complete message,
DeprecationWarning category and anchored `starlette.testclient` module. Six cases
prove other module/message/category and suffix warnings remain visible. Remove the
filter after adopting an applicable stable upstream fix. No dependency upgrade,
site-packages change, blanket warning suppression or SDK/model change occurred.
已精确处理测试期已知弃用警告；上游正式版本修复待采用。

Production remains on g18m0014; this slice does not authorize migrating it or
using the new CLI on real accounts. Existing automatic deployment is an actual
production side effect, distinct from zero real database/account/provider actions.
Research remains closed, gpt-5.6-luna/openai==2.54.0 and existing unknown costs remain.
Seven report families, English UI/report, original artifacts/latest-five/v1-v2/
lineage and G18F.1/F.2 dispatch/settlement boundaries are preserved.

On 2026-09-17 the existing September 22 UTC custody deadlines have not arrived.
R2: `2026-09-22T00:13:59.317150Z`; parent report/R4 backup:
`2026-09-22T16:29:28.551199Z`; original/collision JSON:
`2026-09-22T16:32:25.113694Z`; Markdown:
`2026-09-22T16:33:15.021781Z`. No read, deletion, extension, reminder or cleanup job
occurred; actual disposal is unverified. Disablement never replaces these duties.

R4 real export/scoped deletion/full closure/Auth0-PG-cost-backup coordination,
reviewer usability, included families/hosted Steam bridge and continued controlled
research remain open. R5 public registration/verification/recovery/mail/default no
paid access; R6 real feedback/support/security/dependency/browser/operating acceptance;
R7 exact release evidence/migration/rollback plus separate visibility/tag/Release;
R8 bounded ongoing operations remain separate. Public v1.0 is not replaced by a
permanent controlled-account goal. G17AH remains sole 34-row authority; G17AG remains
OMITTED BY USER — NOT PASSED; the 30-second session fault cause remains unresolved.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
