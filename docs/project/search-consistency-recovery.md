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
References inspected October2: https://dev.twitch.tv/docs/authentication/revoke-tokens/
and https://dev.twitch.tv/docs/authentication/register-app/.
