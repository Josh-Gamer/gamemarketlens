# Model response waits and paid-work disconnect preservation

Role: implementation/evidence and precise contract amendment, observed October7,
2026 UTC. Pushed/deployed status belongs to the current handoff. This record does
not complete hosted three-account acceptance or the active A–D Goal.

## Approved boundary

The user authorized diagnosis of the60-poll failure, its correction, another
bounded three-account attempt, and explicitly required an interrupted browser
connection to preserve generation and Library saving. Native Git and connector
agreed on main4c7678f849796f292e1c02064ea71e6ea256b249 before this slice.
Implementation uses codex/model-response-wait-recovery in the existing
sekiro-source-binding worktree; its previously separately authorized manual Setup
and current exact interpreter/editable metadata were verified. No dependency,
schema, configuration, queue capacity, fee limit or hosting-plan change occurs.

This supersedes G18D section4's treatment of **observed HTTP disconnection after
durably admitted model dispatch** as cancellation before capture. It does not
supersede explicit task cancellation, pre-dispatch disconnect handling, source
cleanup, completion authorization, owner/session/credential/policy checks,
capacity locking, evidence validation or immutable publication. An in-memory
request marker records dispatch only; it grants no authorization or durable
restart recovery. Unrelated requests cannot inherit it.

## Fifth hosted attempt: bounded result, not three-account acceptance

The separately authorized08:29:01–08:59:01Z window used three existing independent
browser logins, one submission per account, English Sekiro, existing six streams,
automatic images and GPT-6-luna with the USD3 ceiling. Actual submissions were
08:36:50.779,08:36:51.398,08:36:51.982Z. Preparation matched all six streams.

- B/gmltest3 saved report-09b3f2750eca, Library0→1; English presentation, exact
  saved reopen and Evidence source/time/citation navigation passed.
- C/gmltest4 saved report-509c2a359edf, Library1→2; the same English/reopen/Evidence
  checks passed. B and C were already finished, not still generating.
- A saved no new root, Library7→7. Chrome observed ERR_SSL_PROTOCOL_ERROR and
  diagnostic6cce7359-1301-4185-97b6-613c96efa6af. Server extraction observation
  stopped after60 GETs/133995ms at08:39:32.860Z while its last status was still
  nonterminal. The request recorded disconnect=true/status400. TLS root cause
  remains UNKNOWN; the early polling cap does not establish that cause.

The exact A OpenAI response UI had extraction output and8329 input/1332 output
tokens (9661 total), with matching operation/request binding. This is not a full
report: synthesis/publication did not run. Exact terminal time, cache counters
and authoritative fee reconciliation were not established; no hold was released
or unknown cost declared zero. Older B unknown fees remain independent.

External live-attempt05-result.json is54926 bytes, SHA256
46efe910394b7632f286a735afd000a74c846a9adfdbb8432e11037f9492305a.
It retains bounded request/provider metadata and UI observations, not report
bodies, raw source responses or credentials. The three-account outcome is
**NOT ACCEPTED**; B's actual new protected generation after SC18 is established.

## Runtime behavior

One model POST is followed only by GETs for that exact response. Observation now
has a240-second per-response budget within a270-second operation budget shared
by its stages, rather than an accidental60×2-second ceiling. A135-poll secondary
bound also ends observation if the clock stalls. Each live transport timeout is
capped at30 seconds and the remaining budget. These are bounded client controls,
not a hard process-kill or end-to-end latency guarantee. Existing300-second SQL
execution leases and all cost/fencing rules remain independent and unchanged.
An expired operation cannot dispatch a fresh stage.

A local observation deadline records wait_expired/model_response_wait_expired
and the last allowlisted provider status. It does not assert remote cancellation,
completion or zero usage, and never creates a replacement response automatically.
[Official OpenAI background documentation](https://developers.openai.com/api/docs/guides/background),
read October7, describes asynchronous execution and polling queued/in_progress
responses until terminal status. It does not prescribe this application's bounds.

Once a model dispatch has been durably admitted and registered, an observed
browser disconnection no longer cancels that owned report/translation/strategy
worker. It continues within its existing authorization and execution bounds.
A complete valid result publishes once and is available through ordinary
owner-protected Library reads. Explicit task cancellation still drains owned
work and prevents pre-publication capture; logout/rotation still refuse release.

This does not reconstruct A's incomplete report, recover work after a server
process restart, manufacture a result after provider failure, or launch an
unrequested translation. A selected language presentation still has its existing
separate persisted execution; an already dispatched translation is preserved.
Unified report orchestration remains in the active Goal.

## Verification and retained limitations

Changed owners: cost provider, finite request diagnostics, direct/continuation
disconnect wrapper, translation/strategy request wrappers and request-local
dispatch marker. Focused offline tests cover:
- success at100 polls/200 synthetic seconds, shared/per-response expiry, clock
  stall, one POST/exact response binding, no zero settlement and no post-expiry POST;
- actual ASGI disconnect during model execution, one saved root, owner Library
  listing/reopen and released local occupancy; logout/rotation refuse publication;
- translation/strategy paid-vs-pre-dispatch disconnect, explicit cancellation,
  context isolation, and prior cancellation/settlement/diagnostic regressions.

First focused run:162 passed. After correcting new-test imports, the affected
tests plus translation/strategy regressions passed26. Nine changed Python files
pass Ruff/format and focused strict typing. Initial lint found two line lengths;
initial typing found11 test import/export errors. Literal formatting/import
corrections resolved them; no runtime assertion was weakened or retried unchanged.
The final pre-POST deadline guard passed all6 budget regressions. A two-file
focused typing command omitted the integration fixture module roots and reported
two import-not-found errors; restoring the full nine-file changed-owner command
passed strict typing without altering those fixtures or suppressing errors.
Actual material CI37600012206/job112721805032 on3fcdfe8 failed six assertions:
two transport fixtures still asserted the former60-poll/180-second bounds, and
four exact diagnostic comparisons omitted the new allowlisted completed status.
The other11753 tests passed with two existing skips; full Ruff/format and dual
typing passed, while guarded CLI was skipped after pytest failed. The failed
gate was retained and Render still showed the prior e83e5e3 deployment.
Correction updates those exact expectations, preserves one-POST/binding/fee/
privacy assertions, and adds12 malformed/private status cases. All39 focused
transport/diagnostic/budget cases pass. The two changed tests pass Ruff/format.
A tests-only typing command omitted source package roots and returned37
import-untyped/cascading errors; the corrected eleven-file source-and-test
command passes strict typing without suppressions or environment changes.
Complete backend, dual-platform typing and guarded CLI remain CI-owned; a fresh
successful full gate on the corrected bytes is required, not waived.
Frontend/extension code and render contracts are unchanged. Fresh native
downloads, three-language PDF layout and real200% are NOT RERUN for this repair.
No new actual provider task was started during implementation.

Reviewed unchanged: AGENTS, README, product positioning, walkthrough, source
support, runtime baseline, account/custody and existing report-language contracts.
SC18/r4fr0049/max2/Render USD7 and private admission remain. The affected G18D
clause and architecture link are amended narrowly; handoff/history receive the
normal compact delivery correction. Remaining long-unknown disposition, budget
calibration/admin, unified strategy and A–D acceptance are not closed here.
