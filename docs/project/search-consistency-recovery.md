# Cross-language identity consistency and interrupted-search recovery

Role: implementation work in progress and dated diagnostic evidence for approved
item26. Observed: 2026-10-02. Starting pushed authority:
ccdf386aa582206bf1546f01595f0dd1f25ab8b6.

## Requested outcome

English, Simplified and Traditional names and aliases must identify the same
game without making the interface language a search restriction. Spaces around
digits and localized aliases must not unnecessarily remove independently
verifiable source associations. Resolve missing associations using bounded
source names and exact cross-identifiers, never a title-only automatic merge.
Preserve conflicts and provenance. Once selected, equivalent identities should
offer the same verifiable Wikidata, IGDB and OpenCritic coverage.

The author's example is Clair Obscur: Expedition 33 / 33号远征队 / 33 号远征队.
A Chinese search returned one IGDB identity; the English search also returned
a Wikidata identity with an exact IGDB cross-ID. The author's missing OpenCritic
observation is not yet independently reproduced. Verification must include
Traditional input, whitespace variants, wrong same-name games and an unavailable
secondary source.

Track three parts under item26, with no new item27:26A is alias and cross-source
consistency;26B is interruption prevention and actionable errors;26C is recovery
of the existing production block and readback. Recovery preserves original failed
receipts and the diagnostic ID. Removing failure history is not acceptance.

## Later composition correction

The [SC8 alias/native regression record](discovery-alias-native-regression.md)
owns the bounded26A fallback and the later Undertale discovery-permission
regression. It preserves the recovery below while restoring native behavior
lost by SC7 composition. Selection/search UI state also belongs to26; manual
Steam and optional extension interactions belong to24. No item27 is added.

## Exact live failure evidence

The filtered existing Render Application logs for request
fc97d3cd-3050-4107-85aa-5166fe70f5d4 show identity_search beginning at
2026-10-02T09:53:25.273291Z, then research_boundary_failed / dispatch_unknown at
09:53:25.612936Z and HTTP503 at09:53:25.613478Z. The failure location is the
durable discovery begin command, before new provider requests.

An earlier visible request4311c057-2dfb-49ee-80db-031e1178a865 started at
09:51:33.789554Z, dispatched twitch.token at09:51:35.160040Z and ended with
dispatch_unknown at09:51:35.220052Z, HTTP400 and disconnect_observed=true.
Later searches failed during discovery begin. This establishes a disconnected
token-stage operation followed by a persistent discovery block. It does not
prove whether an upstream token was issued or revoked.

The source confirms that a failed or unclosed discovery operation blocks later
begin commands. The request-scoped IGDB resolver deliberately treats interrupted
token issuance as unknown, while the protected search previously propagated
browser cancellation into that resolver. Restarting a process does not prove
revocation and cannot repair a durable discovery receipt.

## Implementation and recovery boundaries

First prevent ordinary browser disconnects from abandoning an admitted bounded
search: retain request ownership until provider cleanup and durable close finish,
then deliver cancellation to the disconnected caller. Do not retry providers,
generate reports, save results, or suppress true timeout/cleanup uncertainty.

Existing uncertain production receipts remain unchanged. Recovery requires an
explicit, verifiable operator procedure; do not erase failures, reset usage,
silently clear quarantine, rotate credentials, or claim that restart proves
cleanup. Complete the preventive fix and reviewable recovery procedure before
requesting any human-only operation.

Local26B prevention now drains the admitted search through the existing await_owned
boundary before propagating caller cancellation. All24 focused cases passed across
new cancellation regressions and existing private provider-failure tests. They cover
repeated disconnects during token/validate/games/revoke, cancellation before dispatch,
next explicit search, and unchanged terminal handling for genuine uncertainty.
Ruff/format and focused strict typing passed. Initial Ruff line-wrap failures were
corrected literally; two focused mypy invocations lacked test import roots, then
both unit/integration roots resolved the four fixture-import errors. Complete
material CI remains NOT RUN; this is local prevention, not deployed recovery.

Local26B now maps search-only dispatch_unknown to search_recovery_required with
closed English/Simplified/Traditional messages explaining that repeated searches
cannot recover the service and that the diagnostic ID is needed by the operator.
Other identity conflicts and report uncertainty retain their own classifications.
Four synthetic HTTP cases,30 frontend wire/translation cases and five-file strict
typing passed. The first HTTP test incorrectly expected the legacy field member;
ResearchError owns only code/message. The corrected test verifies the exact closed
shape and keeps assertions outside the resource-lifecycle wrapper so failures
remain visible. Five-file Ruff/format passed before that assertion-only correction.

Delivery-scope feedback after preserving the unpublished items14/25 drafts:
all28 backend cancellation/provider-failure/HTTP cases passed, five-file Ruff/format
and strict typing passed, and frontend TypeScript passed. The30 frontend cases
remain applicable unchanged. Full backend, Linux/win32 typing, CLI, frontend,
extension and build gates are CI-owned and NOT RERUN locally. There is no layout,
typography, breakpoint or interaction change; native download and real200% were
NOT RUN for this error-classification/prevention slice. No migration is included.
Documentation review updated the backlog count/navigation and this record;
AGENTS, source-support, runtime baseline, product/public limits, PDF and extension
guides remain accurate and unchanged. No public opening or deployed recovery is
claimed. Existing26A/26C and item14/25 acceptance remain open.

The alias/cross-ID repair, current production recovery and live language-matrix
acceptance remain open. Items14 and25 retain their existing in-progress changes.
No production state or credentials were changed. Official Twitch revocation requires
the exact token; its app-registration documentation confirms that a new secret
invalidates the previous secret but does not establish revocation of every previously
issued app token. Do not infer that an unknown token was revoked by rotation.
References inspected on October2: https://dev.twitch.tv/docs/authentication/revoke-tokens/
and https://dev.twitch.tv/docs/authentication/register-app/.

## October2 operator recovery and persistence hardening

Role: implementation and synthetic verification, not production recovery.
This supersedes only the earlier26B pending-delivery status: material5754cc3
passed complete CI36995957661 and deployed through dep-davol8avcj2c738g78tg.
The existing production quarantine remains unresolved. This successor started
from pushed aa87e05031e0ded26bac99b35d1392cdcd7c306a without new credentials,
tokens, provider responses or private rows being read.

### Exact recovery and preserved uncertainty

Append-only r7dr0036 follows r6pv0035 with profile
gml-security-v7-discovery-recovery. One receipt table and three bounded functions
list pending operation IDs, inspect a minimal receipt and recover the reviewed
operation. The receipt keeps operation/diagnostic identity, minimal snapshot,
SHA256, acknowledged residual and database time. No token, session proof,
provider body or report text is stored. This is durable security evidence;
report deletion and task credential expiry do not delete or extend it.

Only the existing restricted migration principal can use these functions under
schema-owner. Web/auth/pre-auth/operator/receiver/checker have no execution or
table access. Forced RLS remains; the function owner has SELECT/INSERT only.
The operator helper admits the frozen catalog and leaves commit to its caller.
There is no runtime recovery endpoint, automatic grant or scheduled clearing.

Recovery requires service quiescence, disabled global admission, no active/held
cost operation, no unclosed discovery operation or unfinished source permit in
the trial, and an exact closed failed record with completed dispatch receipts
beyond its cleanup window. Review/confirmation expires after five minutes.
Locks recheck the snapshot; exact replay is readback. Changed diagnostic,
snapshot, residual or later active operations refuse. One receipt exempts only
that operation in discovery admission and private-member configuration.

Observed revoke bytes do not prove successful token revocation. Every token
dispatch retains token_cleanup_unproven and requires explicit acknowledgement.
Elapsed time, secret rotation and restart are not revocation evidence. Recovery
does not reset used requests/bytes, rewrite failed/completed flags, grant members,
alter accounts/reports or open public access. Unfinished operations remain blocked.

### Local acceptance and failures

Changed owners: pure review, restricted PostgreSQL migration/functions, frozen
profile admissions and migration-graph tests. The repository verifier
tools.verification.discovery_recovery_pg uses fresh labelled PostgreSQL18.6,
offline provider/model guards and real restricted synthetic roles.
Reviewed catalog SHA256:
cea7802490046650e2920726de39a79e01a1e7abfa91c140af28887e4dfb62b2.
One table, six columns, thirteen constraints, one index, one forced-RLS policy,
three functions. Existing catalog changes are only the version marker, three
password-adoption marker checks and two exact recovery predicates; existing
privileges remain unchanged.

Final restricted-operator-catalog-flow passed: all pre-migration rows survive;
application/password/operator consumers admit SC7; two synthetic accounts share
quarantine then resume after one receipt; all old rows and occupied8192 bytes/
one request remain identical; pending IDs disappear after recovery; wrong-trial,
malformed, expired, understated, different-replay and active decisions refuse;
all six runtime families remain denied. Production SQL/provider/model calls:0.
Recovery rules and ten migration-graph files passed95 pytest cases. Ruff/format
passed28 changed Python files. Focused strict typing passed tracked20 and new5
file groups. Complete backend/platform typing/CLI/builds are CI-owned and
NOT RERUN locally. No layout, browser/PDF/extension behavior changes;
native browser/download/real200% are NOT RUN for this database slice.

Retained synthetic failures: restricted-flow expected a result where the adapter
correctly raises JointStop; restricted-flow-corrected attempted a forbidden role
switch instead of using real runtime principals; restricted-operator-flow
incorrectly invoked the marker under schema-owner. Each correction preceded a
fresh database run. The final helper checks the frozen marker definition via
catalog access and does not expand EXECUTE. Initial lint/import/tuple wrapping
and no-write literal-edit precondition failures were corrected.
Material CI37007689735/job110839725551 failed three parametrizations of the
base-profile metadata test because its table-query bound still asserted LIMIT40
instead of the implemented LIMIT42. The remaining10,347 backend cases passed,
with two existing skips; Ruff and both complete typing targets passed. CLI was
skipped after the failure. The exact table-bound assertion was updated, retaining
all readonly, privilege, column and function checks; its complete affected file
passed59 cases locally with Ruff/format. Corrected material CI is still required.
External catalogs and fixtures remain in
gml-discovery-recovery-e734b02a-4b38-4151-b617-a1c28bc53aec; unrelated containers
and earlier custody objects were not removed.

### Production procedure and remaining work

After material CI/deployment, prepare a fresh bounded credential process.
Inspect only pending IDs and minimal projections for the exact private trial.
Match timestamps to retained diagnostics, keeping unproved mappings unknown.
Quiesce service; verify disabled admission, drained work and unchanged catalog.
Present the eligible operation and residual for explicit recovery, commit once,
verify the receipt and preserved usage, resume, then test an explicit search.
No old credential process or approval window may be reused.

Browser-disconnect prevention is deployed. Repeated cancellation, real cleanup
uncertainty, stale confirmation, shared quarantine and replay have regressions.
Abrupt termination with unfinished permits, genuine upstream uncertainty,
concurrent live recovery and the production language matrix remain open; no
automatic release is implied.26A,26C production readback and remaining26-item
exits are not complete.

This primary record owns detail; handoff/ledger own compact delivery status.
Runtime baseline stays r6pv0035/SC6 until actual adoption. Source-support,
public limits, AGENTS, PDF and extension guides remain accurate and unchanged.
Item14's seven-file draft is separately preserved.
Git delivery was authorized; no executable tag or Release specification applies.

## October2 production recovery adoption

Role: bounded live migration/recovery evidence, observed2026-10-02. This
supersedes the earlier pending26C adoption status only.26A and the remaining
backlog exits stay open. Corrected material1544237 passed full CI37009643152;
the docs-only980a3c5 deployment was independently observed Live before cutover.

The fresh migration-role credential process began13:16:43.938085Z with a
30-minute maximum. Read-only preflight verified the exact role, membership,
r6pv0035/SC6 and existing native/preparation/durable-image catalogs. Render
service srv-daj0dkm7bikc73aac6g0 was suspended at13:20Z. One transactional
r7dr0036/SC7 migration committed13:22:05.330230Z; independent catalog readback
passed13:23:26.923193Z with the frozen SHA above. No account, report or
membership rows were selected or modified; no provider/model requests were made
by this procedure.

Minimal inventory found one eligible closed failed operation, admitted
09:51:34.077434Z, with three completed permits. Its timing is consistent with
the retained09:51:33.789554Z request; that is correlation, not an original
request-to-operation trace. The operator associated the author's later blocked
diagnostic fc97d3cd-3050-4107-85aa-5166fe70f5d4 with the recovery decision.
After reviewing this actual record, the author explicitly approved releasing
only its quarantine while retaining token_cleanup_unproven.

One recovery committed13:27:58.776527Z. Independent readback13:29:35.421859Z
confirmed the append-only receipt recorded at13:27:58.538630Z, identical original
snapshot SHA and absence from pending quarantine. The locked cost-control row
was restored byte-for-byte, including admission and usage; no allowance was
reset. The original operation/permit rows remain unchanged. No claim is made
that an unknown token was revoked. Full private rows were not exported.

The credential process closed13:30:21.527969Z. Render resume triggered
dep-davr43mgekts73f557bg from980a3c5 at13:30:54Z; its dashboard reported
Deploy succeeded / Live, duration1m27s. Native PNG evidence of suspension and
resume was saved outside the repository and verified by signature. The
migration, minimal-review and recovery/readback receipts likewise remain
external; they contain no credential or provider-response body.
After the author's account A sign-in, one real search for "33 号远征队"
completed normally, observed by13:47Z: both sources returned no match and the
result region announced zero records, without SERVICE_UNAVAILABLE. This proves
post-recovery admission and terminal handling for that query, not26A language
consistency. A remained3/5; no report was generated or deleted. Native
search-restored.png is268537 bytes, SHA256
7af8be9f7c4a6a8f9d551d33bc543c13468ad770eb8c59401b236f8997e5aa9b,
in the same external adoption directory.

The helper also passed restricted synthetic rollback and lost-commit-acknowledgement
cases before this window: independent readback confirms a committed decision
without replay. Production recovery was attempted once; no failed production SQL or
out-of-catalog permissions were needed. Earlier CI, helper and browser failures
remain historical evidence.

The user-facing phrase "permanently retain the failure" meant that this recovery
does not erase or rewrite the original audit evidence. The implementation is
append-only with no automatic deletion. It does not establish a new universal
retention period, retain credentials, occupy report slots or keep the operational
block active. Future audit disposition requires its own defined custody decision.

Unfinished permits after abrupt process termination and genuinely unknown
upstream outcomes still refuse automatic release. Browser-disconnect cleanup,
exact recovery review, replay protection and preserved usage are hardened;
unconditional self-healing, token-revocation proof and full public acceptance
are not claimed.26A's bounded cross-language source association and the other
unfinished approved items continue separately.

## October2 query spacing correction (26A, first part)

The post-recovery follow-up reproduced a second bounded result: "33号远征队"
returned IGDB305152, its English title and both Chinese aliases, while Wikidata
remained empty. The preceding spaced query had returned zero results. Neither
attempt generated/deleted a report or used a model; A stayed3/5. This establishes
the query-spacing issue separately from missing cross-source association.

Provider queries now normalize ordinary/full-width spacing at Han/Han and
Han/decimal boundaries, plus bounded Unicode compatibility forms. English word
boundaries and separated numeric tokens remain distinct. Compatibility expansion
cannot invalidate the existing120-scalar/480-byte name limit. The aggregate keeps
the original validated request and supplier titles/aliases unchanged. Discovery
ranking and exact verified source-ID narrowing use the same normalized query
form; this does not introduce a title-only merge or additional source request.

Local143 focused cases passed across spacing, discovery priority and game
aggregation. Four-file Ruff format/lint and focused strict typing passed.
The first interpreter metadata probe used an incorrect distribution name; reading
pyproject and rerunning with the declared name confirmed the exact worktree
editable install. No dependency repair occurred. Two read-only rg commands used
Windows wildcard paths that were unsupported; exact paths resolved the reads.
The unrelated legacy sample path was resolved through the disposition manifest.

Full backend, Linux/win32 typing and guarded CLI are CI-owned and not rerun
locally. There is no layout, input-control, provider permission, schema or report
change; new native-download/200% gates are omitted for this query-only slice.
Material delivery/CI and post-deployment search readback are pending.
Source-name fallback and consistent Wikidata/OpenCritic association remain open.
The existing single-use provider permits must not be bypassed by an unaccounted
second request. The preserved item14 draft remains separate.
AGENTS, README, architecture/positioning/workflow compatibility guides and the
relocated legacy sample were reviewed without changes: their source, evidence,
private-access and report limits remain accurate. Runtime baseline remains SC7.
