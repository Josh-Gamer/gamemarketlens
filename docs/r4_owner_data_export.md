# R4 - Author-Assisted Owner-Scoped Data Export and Custody Manifest

2026-09-16 UTC. This tool exports one explicitly identified owner's retained GMI
projection and original report bytes. It is an author-local tool, with no BFF
route, Web entry, account enumeration, upload, import/replay/restore or deletion.
Git/CI/deployment authority is recorded in [PROJECT_HANDOFF](../PROJECT_HANDOFF.md).
Its bounded acceptance does not close all R4, R5, legal compliance or public v1.0.

## Authorization and private custody

An owner UUID is an operator target, not authentication. Before any real run the
author must independently confirm requester identity, target owner, authorization
basis, purpose, recipient, delivery method, private/encrypted local custody and
UTC deadline. Actual production access, a suitable existing complete reader and
real export require separate approval. No production database or real account was
read during this implementation. Synthetic reader admission does not establish
Neon reader admission; remote TLS was not exercised.

The ZIP is plaintext. Its custody deadline is an instruction, not encryption,
automatic deletion or secure erasure. Existing report/backup/download deadlines
are not extended. Any conflict with those deadlines must be resolved before a
future approved real export. No reminder, TTL, cleanup job or background task is
created. Supplier copies and preexisting private evidence are not disposed of.

## Author entry and request format

From the current worktree's `backend/`, use its verified absolute interpreter:

```powershell
$exportPython = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $exportPython -m tools.account_export --help
& $exportPython -m tools.account_export --request C:\Private\GMI\request.json
```

The path above is a synthetic example, not an actual private location. Supply an
existing private output directory on a local Windows NTFS volume. POSIX, network
volumes, non-NTFS filesystems, junction/reparse components and parent traversal
are unsupported and fail closed. No destination is automatically created.

Example private request (all identities/endpoints below are synthetic):

```json
{
  "request_id": "11111111-1111-4111-8111-111111111111",
  "owner": "22222222-2222-4222-8222-222222222222",
  "target": {
    "host": "direct.example.invalid",
    "port": 5432,
    "database": "synthetic_database",
    "reader": "synthetic_reader",
    "ca_file": "C:/Private/GMI/trusted-ca.pem"
  },
  "output_directory": "C:/Private/GMI/output",
  "authorization_basis": "Synthetic independently verified request and purpose",
  "recipient": "Synthetic confirmed recipient",
  "delivery_method": "Synthetic separately approved private delivery",
  "custodian": "Synthetic responsible author",
  "retain_until": "2030-01-02T00:00:00Z"
}
```

The example date is not a default or a real retention authorization. A real
request must supply its own future UTC deadline. Missing, naive, expired or
malformed deadlines fail before reading the database. Requests are strict,
limited to 16 KiB, reject duplicate/unknown keys and are themselves private files;
never commit them. Database/reader identifiers use a conservative ASCII identifier
profile. The remote host must be an explicit DNS endpoint, not a pooler or a
loopback/no-TLS switch. Port, database, reader and trusted CA are mandatory.

The CLI requests the password only through `getpass` on a secure interactive
terminal. Noninteractive/warning fallback fails. There is no password/DSN flag,
`.env`, `GMI_DATABASE_URL`, BFF, keyring, service or other-worktree discovery.
Ambient `PG*` variables are rejected by presence without inspecting their values.
Remote transport uses explicit credentials, `verify-full`, trusted CA, disabled
client certificate/GSS authentication and required channel binding; no reconnect,
retry or TLS downgrade. The synthetic verifier injects its own loopback connector;
that test seam is not a public CLI option.

Normal output is a bounded JSON receipt: outcome, generated export ID, record
count, ZIP bytes/hash and cleanup-pending boolean. It excludes owner, identity,
connection parameters, data and absolute paths. Exit 0 means publication and
receipt completed; 2 means failure without confirmed publication of this run;
3 means the complete ZIP was confirmed published but subsequent handling or the
normal receipt did not complete. Exit 2 does not prove the directory is empty or
that an existing file belongs to this run. For exit 3, preserve the file and
resolve delivery manually; never retry, re-export, overwrite or delete it
automatically. The CLI attempts a safe `published_receipt_incomplete` receipt on
stderr and still returns 3 if both output streams fail. Import and `--help` do not
connect to a database or provider.

## Fixed projection and attribution

The canonical SELECT and serialization field lists are in
[`account_export_projection.py`](../backend/src/game_market_intel/account_export_projection.py).
The manifest copies those lists and the nested allowlists. SQL never uses
`SELECT *` or a broad JSON object followed by secret removal.

| Category | Included retained fields |
| --- | --- |
| User | user ID, role, status, created/updated/deleted UTC times; active, disabled, deletion_pending and deleted rows are eligible. An absent owner fails. |
| External identity | identity ID, user linkage, issuer, subject, normalized email, verification flag, created/last-seen times. These are private package data. |
| Sessions | ID/user linkage, created/last-seen, idle/absolute expiry, revocation time/reason and rotation counter, including expired/revoked sessions. Nested metadata is restricted to client_kind/browser_family/operating_system_family and their finite values. No token/hash or derived validity claim. |
| Reports | existing validated metadata, v1/v2 and lineage, lifecycle/retirement data, artifact metadata and exact retained BYTEA. Active reports retain both original Markdown and JSON; retired rows remain minimal tombstones. No v2 descriptor is invented for v1. |
| Owner costs | eligible/limit/spent/held/active/max-active, all retained operations, stage state/reserved/spent, closed/slot-released and validated finite operation policy fields. Integers and unknown/dispatched state are preserved. No cost-owner row is represented as null/unconfigured, never seeded or fabricated as zero balance. |
| OIDC attempts | ID, provider issuer, intent/return destination, business timestamps, failure category, activation/sign-in user/identity/session links. No handle/state/nonce/replay digest, PKCE, key material, client configuration or raw response. |
| Security audit | event ID/time/name/outcome/reason, provider alias/intent and explicit attempt/user/identity/session links. No raw log, exception text or correlation-based attribution. |

Attempts are selected only by direct user linkage or existing identity/session
linkage. Audit rows additionally follow their fixed authorization-attempt relation.
Every participating non-null link must resolve consistently to this owner. Missing
referents or cross-owner contradictions fail the entire export. PK-based left
joins preserve missing relations and avoid event duplication. Email, IP, time,
correlation IDs, log text and browser identity never infer ownership.
Unattributable pre-authentication/failed events are explicitly excluded, without
scanning/counting other users' events. Exclusion does not claim deletion or absence.

Other exclusions: external Auth0 accounts/passwords/logs/configuration; Render/Neon
control planes/retained copies; global administration/registration/cost controls;
retired report bodies no longer retained; previously downloaded/synchronized
copies; local legacy Projects/Manual/Custom data; other owners and all credentials.

## Reader admission and consistency

The dedicated psycopg connection establishes and verifies `REPEATABLE READ`,
`READ ONLY`, `row_security=on`, UTC and a fixed catalog search path before business
reads. All attribution, records, artifacts and costs use that one snapshot.
The receipt reports observation/read-completion times, not an exact LSN/PITR point.

Admission verifies exact database/current/session identity, revision `g18m0014`,
fixed table/field types and SELECT privileges, expected table owner, existing
RLS/FORCE RLS and `pg_catalog.row_security_active`. **Any active RLS on an included
table rejects the export**, even when SELECT exists. The tool does not parse
arbitrary policies or infer complete visibility from zero rows.

The actual migration login is identified by version-table ownership. It, ordinary
capability roles and inherited/SET-capable paths to them are rejected. ADMIN-only
membership is not misclassified as SET/INHERIT. Superuser, create-role/create-db
and replication logins are also rejected. No grant, SET ROLE, RLS change, schema
change or fallback identity is attempted. A future complete reader needs separate
approval; this tool grants no production BYPASSRLS or administrative permission.

Connection budget is 5 seconds; per-statement maximum 5 seconds, explicit-lock
wait budget 2 seconds, idle-in-transaction budget 5 seconds, and total read budget
60 seconds. Remaining time reduces later statement budgets. Fixed SELECTs use
remaining-records + 1 and libpq single-row streaming, without pagination,
reconnection or mixed snapshots. Timeouts, schema/permission failures, interruption
or corruption terminate the run. All opened connections roll back and close;
release failures prevent publication. Ordinary SELECT internal locks still exist:
this is not a zero-lock claim. There is no business DML, explicit write/table lock,
mutation function, session touch, audit write, cost command (including inspect),
configuration command or commit in the exporter.

## Bundle and complete publication

Format is `gmi_owner_data_export_v1`. Each logical database row counts once,
including artifacts; catalog rows and duplicated manifest descriptions do not.
Limits are **one owner, 10,000 records and 33,554,432 uncompressed member bytes**.
The final manifest itself counts toward the byte limit. UTF-8 bytes, not character
counts, are measured. Exceeding a limit fails; no truncation, volumes or background
continuation exists. Five active reports does not limit historical tombstones.

ZIP members are fixed UTF-8 JSON documents:
`manifest.json`, `account.json`, `sessions.json`, `reports.json`, `cost.json`,
`authentication_attempts.json`, `security_audit_events.json`, plus
`artifacts/<validated-report-id>/report.md` and `report.json`.
Reports include a nested artifact metadata inventory. Existing report validation
checks bytes/count/hash/metadata and v1/v2; cross-record parent/root/owner/scope
relations are checked too. Missing/corrupt/extra artifacts and tombstone bodies
fail. Original artifacts are not rerendered, regenerated or heuristically redacted.

Manifest includes export/request IDs, owner, schema revision, observed source-file
SHA-256 identities (no invented running Git SHA), UTC times, scope/field lists,
record counts, all other member bytes/hashes, exclusions, custody and limitations.
It contains no connection host, password, absolute output path or other owner.
It does not self-hash; final ZIP bytes/hash belong in the separate receipt.

After rollback/close, staging creates an exclusively owned file beside the final
ZIP. Native Windows handles prevent directory rename/reparse redirection during
publication. Archive members, exact bytes and disk hashes are verified before a
same-volume no-clobber rename publishes `gmi-export-<generated-id>.zip`. Existing
staging/final files are preserved. Only this invocation's exact temporary file is
eligible for cleanup; cleanup failure is reported as pending. No recursive cleanup,
secure erase, malicious administrator resistance, power-loss durability or
cross-filesystem atomicity is promised.

## R4.1 - Owner Export Post-Publication Outcome Propagation and Material Acceptance Completion

The original publisher could complete rename and then fail before returning its
receipt. It raised an ordinary `ExportError`, so a CLI-local null receipt produced
exit 2 despite a confirmed publication. The original
`test_receipt_failure_never_reexports` covered only output failure after the
service had already returned a mocked receipt; it did not exercise this boundary.

The publisher now prepares the immutable verified receipt and a dedicated
`PublishedExportError` before rename. Only a successful rename return records
that structured published result. Catchable failures after that point preserve
its receipt through the service's existing `ExportError` propagation and reach
the CLI's exit-3 path. Neither exception text nor arbitrary path existence proves
publication. Verified size/hash are never filled with placeholders. The receipt
contains only export ID, count, bytes/hash, cleanup status and outcome/category;
no request, owner, connection details, private path or original exception text
is emitted. Pre-publication cleanup retains its existing exact-owned-file rules.

Windows focused acceptance: **61 passed**, using this worktree's verified Python
3.13.11, editable install and schema-2 Setup marker. Ruff format/check and focused
strict mypy passed for the five affected Python files. Initial formatting/line
length findings and one test import-attribute typing error were corrected before
acceptance; these initial failed checks are not passes. No dependency, worker,
assertion, retry or Environment change was made.

The new 12-case CLI -> service -> build -> real publisher matrix uses synthetic
reader snapshots and original synthetic report bytes. It verifies exit 0, ordinary
exit 2, post-publication exit 3, exact ZIP members/bytes/hash, one export ID, one
read/build/publish attempt and no rename retry. Real Windows NTFS guard, staging,
rename, disk read-back and same-name no-clobber are exercised; existing actual
junction and parent-traversal rejection remain covered. Injected write/verify/
rename failures, guard-exit RuntimeError/KeyboardInterrupt after real publication,
stdout write/flush failures and simultaneous stderr failure are **fault injection**,
not naturally observed OS failures. Published ZIPs and unrelated files remain
intact, own staging is absent, and synthetic secret/owner/request/path values
never appear in receipts or exception str/repr. A separate service regression
proves the same typed error and frozen receipt propagate unchanged; category
text alone still cannot establish publication. POSIX protocol tests bypass only
their Windows guard and are not Windows filesystem acceptance.

This correction covers catchable in-process failures. It does not promise an
exit code after power loss, forced termination, interpreter crash or asynchronous
termination between arbitrary machine instructions, and adds no recovery system.

Initial material `30df910b4fa2fc3ee50e732b9754d6713edc80de` /
[CI 35107512718](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35107512718)
failed complete mypy; its selected frontend-all steps did not run. The one-file
test import correction `3d0fb57c89b66af0a2e86600f46d88f5852f6d92` /
[CI 35108332516](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35108332516)
passed backend gates with frontend-none and extension-false. Status
`74554736dd8538d0cfbdcc683a1ff44cafd59fd3` /
[CI 35109674006](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35109674006)
was docs exclusion only. Neither later run completed the original frontend scope.

Final material `9deee5a1e0eddb352f9ad21244845f54dde573b5`, tree
`cc3aef089e58547399defe60dd16dafb9d4ab42c`, sole parent
`74554736dd8538d0cfbdcc683a1ff44cafd59fd3`, was fast-forwarded and pushed
main-only. Its [CI 35115809912](https://github.com/Josh-Gamer/game-market-intelligence-agent/actions/runs/35115809912)
/ job 104860814730 **passed** on that exact SHA. The actual seven-file correction
and the fourteen-file range from original baseline
`491643229ae815a9a9e30f7f257fd08f87996e38` both selected business /
frontend-all / extension-false with the unchanged classifier. Ruff, complete
Linux/win32 mypy (405 files each), backend **7518 passed / 2 skipped / 1 dependency
deprecation warning**, canonical **7 CLI paths / 8 files / zero provider calls /
outbound guard active**, frontend **65 files / 1087 passed**, protected same-origin
build, production bundle loader and final required-step gate succeeded.
All six FRONTEND_STEPS actually ran; extension was legitimately excluded.
The new Linux-only skip is native Windows no-clobber, which passed locally.
This completes the original material's missing frontend acceptance at the final
candidate; it does not change the three historical runs' outcomes.
Full local suites are NOT RERUN - CI-owned; no workflow_dispatch was needed.

Existing Render service automatically deployed that exact material as
[dep-dalbjugae00c739eu090](https://dashboard.render.com/web/srv-daj0dkm7bikc73aac6g0/deploys/dep-dalbjugae00c739eu090),
observed **Live**, Auto-Deploy, 1m42s. The safe startup receipt at
`2026-09-16T15:48:44.913604+00:00` reports closed, policy/ends_at null and
SDK 2.54.0. Read-back used the existing deployment page, without secret/environment
access, product login, research request or manual deployment. Material CI,
deployment and subsequent documentation exclusion checks remain separate facts.

The PostgreSQL reader and projection source files are unchanged. The original
nine synthetic PostgreSQL groups, 22 connections/rollbacks/closes and zero
exporter commits below remain historical evidence, **not rerun at R4.1**.
Changed source fingerprints do not imply changed SQL/RLS semantics. One owner,
10,000 records, 33,554,432 uncompressed member bytes including manifest, complete
reader admission, active-RLS rejection, original artifacts/tombstones and no
exporter commit/business DML/cost-command remain unchanged. Real owner export
and all existing private custody duties remain outside this correction.

## Original R4 execution evidence and limitations

The original starting authority was `491643229ae815a9a9e30f7f257fd08f87996e38`, tree
`f49c27a82c8346d80918426ce2634e96db543d75`, sole parent
`d93910c32838c08bc8567520cebaa4aab680812c`. Fresh native fetch, local/direct/GitHub
reads agreed, and the assigned worktree was clean. Local branch:
`codex/r4-owner-data-export`. Current-worktree Python/editable/import/site roots
and schema-2 Setup marker passed; no dependency/environment repair occurred.
An initial probe used the wrong distribution name, then the checked-in package
name passed. Initial sandbox Git-metadata/Docker permissions and a sandbox HTTPS
failure were excluded environment incidents; standard approved execution worked.
Proxy variables/configuration were absent; no proxy, DNS or persistent setting was
changed. DNS observation alone did not establish a cause for that sandbox failure.

Local checks use the current-worktree absolute Python, from `backend/`:

```text
-m ruff format --check <the eight affected Python files>
-m ruff check <the eight affected Python files>
-m mypy --explicit-package-bases <the eight affected Python files>
-m pytest tests/unit/test_account_export.py tests/unit/test_account_export_files.py
-m tools.verification.account_export_postgresql --container <fresh-task-container> --output <new-private-synthetic-directory>
```

Focused mypy supplies only this worktree's `src` as its child-process MYPYPATH.
Initial static findings (five production typing issues, fixture typing/import
issues and formatting) were corrected; two incorrectly scoped focused-mypy
invocations are not passes. No assertion, worker, retry or production timeout was
weakened. Full offline/backend/platform typing/canonical CLI and classifier-selected
frontend/extension gates are owned by actual material CI, not duplicated locally.

Windows focused acceptance passed 45 tests, including exact 10,000/10,001 limits,
32 MiB including the final manifest, multibyte UTF-8, source secrets/owner isolation,
original v1/v2 artifacts, tombstone/lineage corruption, deadlines, safe CLI errors,
rollback/close, native NTFS publication/no-clobber and actual Windows junction
rejection. Injected write/verify/publish/interruption/cleanup/receipt failures are
reported separately from native OS operations; Linux type checking is not Windows
filesystem proof.

Two fresh task-labelled PostgreSQL 18.6 containers were used serially. The first
accepted the initial snapshot/projection implementation. The final run accepted
nine bounded groups: two-owner complete fixture; original bytes/source unchanged;
reader/RLS/migration/identity/database/revision rejection; inactive/missing users
and cost absence; contradictory links; missing/corrupt/tombstone artifacts;
actual 10,001-session streaming overflow; two real connections with an explicit
synchronization point; and fixed exporter reads/rollback/close. Final run:
**22 connections, 22 rollbacks, 22 closes, zero exporter commits**.
Fixture provisioning/migrations/writes and the synchronized writer did write to
these synthetic databases; the entire test process is not described as read-only.
Final synthetic ZIP: 38,953 bytes, SHA-256
`df0a0f83bdfd091c5c082b4dcda94105458abd4976746b4ec4b2d02c0532f220`.
Both task containers and their anonymous synthetic data volumes were removed
following exact-label checks. The two synthetic ZIP/evidence directories remain
in task-owned local temporary storage; they contain no real user data. Final
focused regression also included 63 adjacent report/owner repository cases:
108 passed in total. Ruff format/lint and affected strict mypy passed for eight
Python files. Synthetic files are test artifacts, not real user exports.

NOT RUN / OUT OF SCOPE: production DB/export/permissions, remote TLS, Auth0,
source/model/SDK, browser/login/download/Chrome 200%, hosted Steam bridge, old R2/R3
or private recovery harnesses. Existing app/provider/public schemas, migration,
BFF/frontend, gpt-5.6-luna/OpenAI 2.54.0 and default closed research are unchanged.

Original R2, Hades parent/R4 backup and JSON/Markdown copy deadlines remain:
2026-09-22T00:13:59.317150Z; 2026-09-22T16:29:28.551199Z;
2026-09-22T16:32:25.113694Z; 2026-09-22T16:33:15.021781Z respectively.
Actual disposition was not verified; no real object/private evidence was read.
G17AG remains OMITTED BY USER - NOT PASSED; the 30-second session failure is
unresolved, G17AH is the sole 34-row authority, and other DA/6a/6b/W8 duties remain.
Public registration stays on the R5/public-v1.0 path. Real export acceptance,
scoped deletion/account closure, provider/cost/backup coordination, retained-object
disposal, remaining families/bridge, human feedback and R6-R8 duties remain open.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
