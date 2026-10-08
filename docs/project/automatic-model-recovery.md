# Bounded automatic model-cost recovery

Role: Phase6G R1/R4/R6 implementation and synthetic acceptance evidence.
Observed October7, 2026; base25544ca815b8238da4753a005fd3e27a17696446.
Delivery uses codex/bounded-model-recovery and direct fast-forward main.
The handoff and short ledger own actual Git, CI and deployment receipts.
This record is not production adoption or permission to query retained responses.

## Behavior and financial boundary

SC20/r1ar0051 adds an application-owned recovery worker for already isolated
root research, translation, strategic synthesis and strategic review. It
requires the local execution slot to have been released, plus a durable isolation
or verified execution-release receipt. It neither resumes an old executor nor
creates a new model response. Existing saved reports and language versions remain
immutable; successful cost recovery does not publish a previously failed report.

A job has one fixed24-hour horizon from isolation and at most four stored-response
GET leases, scheduled at absolute isolation ages60,300,1800 and7200 seconds.
Missed schedule points do not generate catch-up bursts. A restart retains the
attempt count. Every GET needs a committed, single-use60-second lease; an unknown
claim commit or crashed worker consumes that attempt rather than replaying it.
Only one GET lease can be active globally, independent of the shared model slots.
This does not reduce or expand the existing two model execution slots.

A missing response ID creates no GET. Wrong task/model/stage/request binding,
404, transport failure, pending status, malformed or missing usage never means
zero cost or remote termination. A binding mismatch stops further checks until
the disposition deadline. Terminal status without verifiable usage remains
unsettled. Strict frozen-policy calculation includes the provider's actual usage
and cache fields; neither old policies nor old receipts are rewritten.

Verified terminal usage settles through a narrowly granted internal function
while unrelated admitted work can remain active. The transaction validates the
operation's released-slot proof, response ID, canonical request digest, status,
evidence and current state. Exact replay is idempotent; altered replay is denied.
It cannot release someone else's slot or create an additional model permit.

At the horizon, the job becomes provisioned for its **entire existing hold**.
Provisioned amount/time and actual settlement are separate fields. The original
operation and platform held balance retain that liability; provision does not
increase spent usage, invent termination, erase debt or restore money budget.
Historical unresolved counts cease to be execution occupancy under the already
implemented SC18 rules. Finite account cooldown and actual active capacity remain
separate from platform monetary protection. Exhausted platform budget can still
refuse new work: removing that protection would require additional authority.

Later operator-confirmed settlement moves the job to settled while retaining its
prior provision amount/time and consumed check count. A settled isolation no longer
contributes to either side of the ordinary three-event cooldown calculation.
Its original timestamp is preserved. Long-term designated accounts keep their
personal-limit exemption; shared cost, supplier and concurrency guards remain.

## Transport, lifecycle and data minimization

The worker owns a separate, lazily created SDK client. Its origin is fixed to
https://api.openai.com/v1/ and SDK retries are zero. It issues only a stored
response GET, with a generated client-request ID; it never requests input-items,
new generation, cancellation, deletion or output publication.

The HTTP body is streamed with a2MiB cap, strict JSON duplicate/nonfinite rejection
and a5-second per-phase timeout. A20-second elapsed deadline is checked between
chunks; this is not a hard20-second wall-clock guarantee for every transport phase.
The durable60-second lease independently refuses late storage. Errors expose only
finite classifications; full provider errors, prompts and outputs are not logged.
Response contents exist transiently in memory for validation and hashing; only
the bounded binding/status/usage evidence is persisted.

The worker holds no database connection during HTTP or waiting. Each repository
transaction uses250ms lock and2s statement limits. Queue deadlines and committed
queue entry/cancellation or execution registration/completion wake the worker.
Normal model polling does not wake it on every observation. Failed commits do not
send a wake notification. Storage failures use bounded60/300/1800/3600-second
backoff; idle reconciliation is six-hourly to retain database suspend opportunity.
No idle or disabled cycle creates a provider client. Actual Neon suspend and
production latency acceptance are NOT RUN for this mechanism.

Shutdown joins the worker before closing its client and database engines; an
incomplete shutdown is reported, not described as complete. A replacement worker
cannot reuse an active durable lease. Multiple service processes still share the
same database claim limit.

## Schema, permissions and adoption

Migration r1ar0051 follows the exact SC19/r1ci0050 catalog, requires closed/drained
admission, installs four FORCE-RLS tables and six functions, changes five existing
definitions and advances gml-security-v20-auto-recovery. It preserves all previous
rows and starts with automatic recovery disabled. There is no startup migration,
automatic enablement or destructive downgrade.

Exact catalog SHA256:
9c448c9f6dc2df440903dddae0fecb8a355f88bb06ae9f1ca3ca6148f4128f7d.

The authenticated runtime receives claim/finish/next only. Enqueue and bound
reconciliation are internal. Configuration is operator-only, records the actor
digest and immutable request receipt, uses expected-state comparison and rejects
a changed replay. PUBLIC has no table/function grants. All application,
pre-authentication, authentication, password, operator and catalog consumers admit
the exact successor while preserving predecessor profiles.

At this October7 implementation checkpoint, production remained SC18. The later
[October8 production adoption](cost-recovery-production-adoption.md) verified SC20,
calibrated policy and enabled recovery under separate explicit authority.
Normal code deployment alone does not migrate, calibrate fees, enable recovery
or read OpenAI responses.
A separately approved adoption must identify the recovery point, closed/drained
state, exact SC18→SC19→SC20 steps, any separately selected SC19 policy transition,
the recovery configuration UUID and independent post-commit readback. Schema,
policy and enablement steps are distinct transactions. Preserve prior admission,
spent/held balances, old liabilities and max2; ambiguous outcomes stop execution.

Enabling the worker also needs explicit scope for bounded stored-response reads.
No new OpenAI key or credential inspection is implied by this repository change.
The existing Render USD7 tier, accounts, source/image grants, public-registration
closure and all retained custody/recovery/Release responsibilities remain.

## Verification and retained failures

Changed owners are recovery policy/transport/worker, post-commit wakeups,
restricted SQL/catalog admission and the Alembic successor graph.

- Final49 new policy/transport/lifecycle unit cases passed after typing edits.
  The earlier159-test affected regression batch and seven lifecycle cases passed;
  the49 overlap those runs and are not added as distinct coverage.
- Focused strict mypy passed all34 changed src/test files. Ruff/check and format
  passed39 changed Python files; the final native-verifier edit passed separately.
- Fresh task PostgreSQL18.6 native11 passed rollback, exact catalog, unchanged old
  rows, disabled default, configuration CAS/idempotence, restricted role denial,
  all startup consumers, concurrent single-flight claims, restart attempt bounds,
  settlement alongside another active owner and duplicate/altered settlement.
- Native11 also passed translation and both strategic stage mappings, expired
  lease rejection, wrong binding, original-byte preservation, four-check exhaustion,
  no-ID zero checks, full-hold provision, late manual settlement, unchanged active
  counts, budget refusal, six-hour idle scheduling, early ordinary cooldown
  recovery and PUBLIC/RLS tamper rejection.
- Synthetic provider/source/image calls and production SQL: zero. Native fixture
  timestamps and balances are changed only by the disposable task administrator.
  No private report/provider payload is part of the repository evidence.
- Complete offline backend, Linux/win32 src/tests typing and canonical CLI are
  NOT RERUN locally: actual material CI owns those gates. Frontend/extension,
  browser/real200%, trilingual PDF, production migration/worker enablement and
  paid three-account generation are NOT RUN in this backend-only slice.

External task evidence is under the chat's automatic-model-recovery directory:
native11.log, native11/catalog.json and native11/acceptance.json are the final
native evidence; previous numbered logs and failed synthetic databases remain.

Actual material CI37698789008 at5a81983 passed Ruff and complete Linux/win32
typing but failed three parameterizations of the bounded catalog-read assertion:
the test still expected SC17's61-row bound after SC20 added four tables.
The other11971 cases passed and two were skipped; canonical CLI did not run.
The assertion is corrected to the exact65-row bound without weakening the guard.
The owning test file passed all59 cases locally, with focused Ruff/check and
format passing. Corrected material CI must pass before acceptance or automatic
deployment. The failed run remains evidence.

Earlier failures retained rather than reclassified as passes:
the first editable preflight used a wrong distribution name; the corrected
worktree-local identity passed. An unsupported synthetic price policy was rejected
and replaced with the actual frozen policy. Initial log-parent absence prevented
a verifier process launch. Native02 correctly refused still-open fixture admission;
native03 queried an invalid counter column; native07 omitted the prior strategic
attempt; native09 set a budget below spent plus held and was correctly rejected.
Each fixture was corrected without changing product protection; subsequent fresh
native runs passed. Initial native catalog hashes are superseded only by the
final9c448c9f catalog above.

Initial focused typing exposed a missing Final annotation and a local name
collision, both corrected. A later wrongly rooted Git path selection supplied
no mypy targets and exposed inconsistent test imports. The final command asserts
a nonempty exact target set; test imports now follow the repository's
TYPE_CHECKING convention and strict declarations. Ruff formatting findings were
fixed by literal edits, never by rewriting with an autoformatter. An earlier
insertion helper did not enforce old-text absence on retained-prefix insertions;
their readback/diffs were reviewed, and subsequent edits used all strict
old1/new1/old0 postconditions. This is not claimed as perfect procedural evidence.

## Documentation and remaining Goal

The primary record, architecture guide, docs index, rolling handoff and one short
ledger entry change. AGENTS, root README, compatibility architecture/positioning/
walkthrough, maintained positioning and sample classification were reviewed.
The old docs/sample_report.md path is absent; its maintained sample navigation
resolves through guides/samples-and-screenshots.md. Their public workflow and
evidence boundaries do not need modification. Runtime baseline remains unchanged
because no production adoption occurred.

This supersedes only the absence of an implemented finite automatic cost check
and the inclusion of resolved events in SC18's repeated-unknown trigger. It does
not close production adoption, public daily budget/attempt parameters, sustained
fairness/capacity, stable loading/footer/admin work or unified-report A–D.
E and the full Phase6G remain separate. Goal active.

Delivery was authorized, but no executable tag or Release contract was part of this slice.
