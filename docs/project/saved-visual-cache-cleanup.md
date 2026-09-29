# Exact private-image cache cleanup and readback

Status: implementation and offline acceptance, September29,2026 UTC. This is the
primary record for the author's request to implement cleanup while retaining
the original cutoff. It is not a production cleanup receipt or a scheduled job.
The [durable-cache record](durable-saved-report-visual-cache.md) owns the preceding
real adoption, restart, images, PDFs, author custody and retained limitations.

## Authority and retained target

Started from native/GitHub main21886e871a8498ae8bc6fefad9900e6b18b36678,
treebea7a251fffa7251873bf7f20aa06ea55bbf0228, sole parent3dacd49, clean0/0.
The existing assigned worktree/feature codex/durable-saved-visuals owns this
continuation. Normal direct FF/main-only delivery applies; actual CI and
automatic deployment observations belong to the handoff. No PR, remote feature,
tag or Release, production SQL, credentials, provider/account requests or cloud
configuration change is part of this implementation acceptance.

Fresh UTC2026-09-29T03:41:39Z preceded the author's explicit decision:
keep the original cutoff and implement cleanup/readback first. Therefore the
successful exact admission c53071bf-2059-4158-838e-e5b049049093 for original A's
Hollow Knight report-39872cccfe7c remains authorized only through
**2026-10-02T16:00:00Z**, Beijing October3 at00:00. The acquisition window already
ends September29T03:57:40Z and both preparation claims are consumed. Neither
date nor budget is extended. Four prior closed admissions remain separate.

Owner UUID is supplied only through the exact private selector/known identity
relationship, never guessed or published. The reference JSON SHA256 remains
6ce89de67ab933bd1105fe5ce16363a4b75aace4dc96db1aa14061a409e0a07f.
This cleanup does not delete the saved report, canonical artifacts, downloaded
PDFs, local evidence files, long-lived security records, or shared credentials.
Their original custody obligations remain; expiry alone is not deletion.

## Executable operator path

From the current worktree's managed backend environment,
`python -m tools.saved_visual_cleanup` has two explicit modes: `close` and
`readback`. Both require a strict existing v2 selector, a separately fixed UTC
execution window of at most60 minutes beginning at/after display_ends_at, a
fresh exact database host/name, migration/operator login names and an absolute
new private receipt path. No DSN/password command-line argument, arbitrary SQL,
broad selector, force-early flag, repeat loop or background scheduling is accepted.

The CLI reads at most2049 bytes from the explicitly named selector and retains
the existing2048-byte scalar/duplicate/unknown-field checks. It rejects a future,
expired, overlong or premature cleanup window before credentials or connectivity.
Passwords use non-echoing interactive input with no noninteractive fallback.
TLS verify-full, installed certifi CA, required channel binding and NullPool
remain fixed. Connection timeout defaults to15 seconds; an explicitly selected
`--connect-timeout` of20,25 or30 seconds is allowed before credential input when
measured transport conditions justify it. Every connection is refused if its
selected timeout cannot fit the remaining fixed execution window. This does not
extend the window or SQL/lock limits. No .env/old helper/credential discovery,
TLS downgrade, retry, pooled session reuse or parameter logging is performed.

The caller must run this only under an applicable exact production execution
authorization. An executable tool and a UUID do not themselves grant access.
Example argument shape, with all placeholders resolved privately at execution:

```powershell
.\.venv\Scripts\python.exe -m tools.saved_visual_cleanup close `
  --selector <absolute-private-selector.json> `
  --window-start <approved-UTC-start-at-or-after-cutoff> `
  --window-end <approved-fixed-UTC-end> `
  --host <exact-database-host> --database <exact-database-name> `
  --migration-user <migration-login> --operator-user <operator-login> `
  --receipt <absolute-new-private-receipt.jsonl>
```

For a failed/interrupted close, inspect the retained receipt and use `readback`
with a new receipt path before deciding any further mutation. Readback never
prompts for the operator password or calls the mutation. Do not automatically
rerun close or renew its window to turn an unknown result green.

## Exact sequence and evidence

1. Reserve a new receipt with exclusive creation; fsync a start marker before
   credential input. An existing file is never overwritten.
2. Open a migration connection in READ ONLY. Check frozen gml-security-v1 and
   exact durable visual catalog2354ec8e95c6ed3525e588d64dfb87a19698657d95e52826ea72c7d44e83f664.
   Read only the named admission's exact configuration equality, explicit
   owner/report/start/end/cutoff equality, closed/null flags, payload lengths,
   claims digest and database observation time. No image bytes or report body.
3. Recheck database time/window and target database at dispatch. Make at most
   one existing operator configure_saved_report_visual('close', exact UUID)
   call, under1-second statement/250ms lock limits. Commit explicitly through
   the transaction context. This sets closed=true and both payloads NULL,
   retaining configuration, claims, report and security history.
4. Open a separate unpooled migration connection after the transaction. Require
   another admitted catalog, exact target, closed=true, both columns NULL,
   unchanged claims digest, matching database, different backend PID and a
   nondecreasing observation time inside the fixed execution window.
5. Append/fsync the minimal final JSONL receipt. No owner UUID, host, database
   name, password, local path, image bytes, private body or raw exception is in
   the emitted receipt. The destination directory remains author-private.

The receipt separates transaction=`commit_confirmed`, `outcome_unknown`,
`guard_denied` or `not_attempted` from `verified_cleared`. A lost commit response
can still be reconciled by actual independent readback, without falsely claiming
the commit acknowledgment was received. A readback/permission/catalog/target
failure never claims verified cleanup. A file-write failure returns nonzero
while preserving the last known SQL state in minimized output.

Already closed/empty rows are verified without another mutation. Missing rows
are not silently called cleaned. If the application timer has already nulled
bytes but left the admission open, the operator closes that same exact admission
and verifies both NULLs. Object reconstruction cannot reopen a closed admission;
the tool's in-process attempt guard is not advertised as a durable global quota.
Each new manual invocation is explicit and independently gated.

No migration/table/function/grant was added. Physical r6sc0028, frozen security
contract, visual catalog, research permissions/ledger and application runtime
are unchanged. The prior exact one-shot application expiry remains: release
denies at the cutoff even if the application is down; successful physical
nulling still needs observed readback. NULL does not prove secure erasure from
WAL, provider backups, replicas or downloaded copies. Removing the Render
selector is a separate configuration action, never evidence of database purge.

## Offline verification and retained failures

Changed owners are two operator-only modules, one focused unit-test file and
one dedicated synthetic PG verifier. Local acceptance owns strict focused typing,
Ruff,42 unit regressions and real role-separated PostgreSQL18.6. Actual material
CI owns the complete backend/Linux+win32 typing/CLI and applicable classified
gates; full local suites and unchanged browser/PDF acceptance are NOT RERUN.

Initial32 unit tests passed in0.22s. The final42 passed in0.18s, including
commit/readback interruption and each connection's remaining-window guard.
They cover selectable finite transport limits and deadline/no-connection cases,
malformed/duplicate/oversized inputs, wrong/absent targets, both payload flags,
catalog/read failures, commit uncertainty, claims/connection/time mismatch,
readback-only and already-closed zero writes, finite attempts, TLS configuration,
private password behavior and durable/non-overwriting receipt output.
Focused strict typing passed three files; Ruff formatting/lint passed all four
changed Python files. Both dedicated synthetic containers were stopped after
acceptance/failure respectively; their bounded synthetic artifacts are retained.

Dedicated PG passed the real database cutoff guard, wrong owner and absent
admission, one exact close and independent connection readback. The other
owner's row/cache, target configuration/claims, canonical report/artifact bytes
and complete synthetic cost/operation snapshot were unchanged. Reconstructing
the tool and readback-only mode both produced verified receipts with zero writes.
No provider, model or production connection occurred.

Initial Docker Engine was unavailable; the author confirmed it running before
task-PG execution. The first PG fixture attempted legacy visual installation
after advancing Alembic and correctly failed its exact-base guard. Only fixture
ordering was corrected; the guard/assertions were retained, and a fresh labelled
cluster passed. Initial Ruff formatting/one overlong line and focused typing
import-root/test-narrowing issues were corrected without changing global gates.
An exact-edit append retained its old anchor inside the new text and failed the
postcondition after writing; immediate readback/full diff confirmed the intended
bytes, then a narrow literal correction satisfied the postcondition. No fuzzy
rewrite or environment repair occurred. Final rule review identified that the
first material commit lacked the remaining-connection-window guard and a bounded
transport-timeout selection. Both were corrected with ten additional unit cases;
SQL and the accepted PG behavior were unchanged, so PG was not rerun for that
transport-only correction. The first material CI passed; corrected material CI
is independently required and recorded in the current handoff.

## Remaining actual cutoff action

The author chose implementation now, with the original deadline preserved.
No production cleanup/readback receipt exists for this follow-up yet. At/after
the cutoff, fresh authority, target/selector metadata, a valid finite execution
window and fresh safe operator/migration input are required for the actual
close/readback. Do not restore expired private copies to obtain missing inputs.
No reminder, scheduled thread, additional TTL worker or credential-holding
background process was created. The next concrete result is the real exact
admission-close/two-NULL readback receipt, followed by separately observed
selector removal if included in the applicable execution scope.

All independent performance/human/source-use/owner-export/recovery/Release duties,
G17AH authority, G17AG OMITTED BY USER — NOT PASSED and generic proof scheduled=0
remain unchanged. This does not close full R4/R5/R6 or public launch.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
