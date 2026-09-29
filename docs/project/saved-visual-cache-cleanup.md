# Exact private-image cache cleanup and readback

Status: implementation, offline acceptance and separately approved early closure,
September29,2026 UTC. This primary record preserves the author's initial request
to retain the cutoff and the later explicit decision to end this one cache now.
The operator tool's post-cutoff guard remains; no scheduled job was created.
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
Hollow Knight report-39872cccfe7c was initially retained only through
**2026-10-02T16:00:00Z**, Beijing October3 at00:00. The later early-closure
approval and real readback below supersede only that retained-cache decision.
The acquisition window ended September29T03:57:40Z, with both preparation claims
consumed. Neither date nor budget is extended. Four prior closed admissions
remain separate historical observations.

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

## Separately approved early termination and actual receipt

After implementation/CI, the author asked to clear the real cache now, explicitly
changed the earlier retention decision, and approved one exact execution table.
It allowed at most three readonly preflights, one operator close connection,
two independent readbacks and one removal/Save and deploy of only
GMI_BFF_SAVED_REPORT_VISUAL. No author login, report/image-body read, PDF,
Auth0/IGDB/Twitch/CDN/model/research request, migration, DDL, grant or new fee.
Original report/download/security custody is not early-deletion authority.

Fresh native/GitHub main3ce70668b53975dc2be2ebb5df9dbbd8e63feb90,
tree72bcf1f948352b9119ce50ce257c416b0f315838, sole parent8174b6b, clean0/0,
preceded live action. The newly written task executor uses the already adopted
operator close function under this explicit early-revocation authority; it does
not forge a past cutoff, change the selector, weaken the post-cutoff CLI or reuse
old credentials/helpers. Offline checks proved the exact single mutation,
repeat denial, independent readback, changed-claims refusal and finite budgets.

Fresh migration/operator URLs were entered in a local masked window and kept
only in the new process. Host/database binding, verify-full/certifi/channel
binding and15-second connection limits applied. Failed inputs would have been
retained in RAM within the approved window; no live failure/retry occurred.
The fixed window was2026-09-29T04:39:18.768826Z–05:39:18.768826Z.

| Step | Actual UTC/result |
| --- | --- |
| Readonly preflight |04:39:34.873326Z server observation; admitted frozen security/visual catalogs, exact existing owner/report/hash/game/window binding, both claims consumed, closed=false |
| Before bytes | Web332161/SHA5ecc6cc8c328750026d1c8ec614d3a5adcf81cd46c468420db0d0f048244abd1; PDF332161/SHA67595aa318514f045ac8d94cccf165027176a5fc77c7ea51c468ab6ef2a2c88b; both match prior accepted envelopes |
| Exact close | One existing configure_saved_report_visual('close', exact admission_id) call; commit confirmed04:39:58.153279Z;1s statement/250ms lock |
| Independent readback |04:40:24.963153Z server observation; new connection/PID, same target/database/configuration; closed=true; both payloads NULL,0 bytes; both claims remain consumed |
| Unchanged claims | SHA25659bab6a2d18d41029d423f0297dcaf379bd2a57a068625d3a751e6f81b7a2980 before/after |
| Actual connections | Preflight1/close1/readback1; no additional diagnostic or mutation attempt |
| Process release | Fresh RAM-only input/execution process exited04:42:31.074924Z and released credentials |
| Private receipt | Six fsynced JSONL records,2318 bytes, SHA2560f26b5c91c46a54706d55f313ea0c7619a9063962ff27b0ecceac4259f5710ea; new file, no overwrite |

Render editing showed exactly40 keys before and39 after; the sole removed key
was GMI_BFF_SAVED_REPORT_VISUAL, with no added key and both shared IGDB key names
retained. The selected Save and deploy option submitted once; no repeat submission
followed the control change. Configuration deployment dep-datk341srm7s73916qqg,
source3ce7066, Environment updated,31.3s, was independently observed Deploy
succeeded/Live. Research-closed startup04:42:20.259885Z and service-live log
04:42:25Z belong to that deployment. The earlier list view lagged as In progress;
the deployment detail confirmed the terminal state without another submission.
Fresh Environment navigation independently read back39 key names, the target
absent, both shared IGDB keys present, no added key and the sole approved removal.

The database readback establishes active-table removal for this exact admission.
It is an early-close receipt, not a claim that the original October2 deadline has
arrived. Configuration retains that original deadline and canonical binding.
No fresh canonical body/hash recomputation was performed; the approved mutation
only touches the visual row, and prior actual canonical byte/hash proof remains
dated. Missing rows would have failed rather than being called cleaned.

The receipt is held in the previously approved private derived directory through
October2T16:00:00Z or an earlier applicable limit. No local PDF/image/old receipt
was deleted, no shared secret was removed, and no WAL/backup/replica secure erasure
is claimed. The author is already signed out from the preceding accepted flow;
this closure made no new account request. No reminder, scheduled thread or
credential-holding background process remains.

All independent performance/human/source-use/owner-export/recovery/Release duties,
G17AH authority, G17AG OMITTED BY USER — NOT PASSED and generic proof scheduled=0
remain unchanged. This does not close full R4/R5/R6 or public launch.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
