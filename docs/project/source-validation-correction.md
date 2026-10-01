# Search alias and Chinese Wikidata request validation

Role: implementation evidence and narrow current source-validation amendment.
Observation date: 2026-10-01. Base2339f11f0356808d3affdbd9a4392c5629daac4a.
This is the correction for the author's Unity generation503 and Genshin search
failure after unified trilingual search. Delivery/CI/deployment receipts belong
to the current handoff and its one ledger entry.

## Diagnosis and exact behavior

Read-only Render logs matched the supplied Unity diagnostic: Wikidata collection
stopped with internal_contract about three seconds into generation. The source
service lowercases language tags, producing zh-cn|en or zh-tw|en; the independent
joint request guard expected zh-CN|en or zh-TW|en. English was unaffected.
The guard now expects the collector's exact lowercase wire form. Scope.locale,
its canonical hash and persisted identity remain unchanged. Wrong languages,
extra language fallbacks/parameters, wrong entity IDs and duplicate linked IDs
remain rejected. No provider dispatch, permit, retry or byte ceiling is expanded.

Two user-triggered Genshin searches produced the finite IGDB projection code
alternative_name_text. This locates rejection in optional alias text validation,
not absent game coverage. The exact offending supplier value was not collected,
logged or inferred; empty/non-string/control/oversized values remain possible.

Only invalid alternative_names.name text in an otherwise structurally valid
bounded row is now omitted. It is never repaired, retained, used for ranking or
treated as identity proof. The candidate receives one fixed omission note.
Valid aliases retain normalization, stable deduplication and the first12 public
limit. Every one of at most32 received rows is still checked, including beyond
the public limit. Invalid/missing row shape, invalid optional positive ID,
oversized collection and malformed core identity still fail the batch. Main
identity, cross-source matching, explicit selection, token revoke-before-publish
and provider-isolated failures retain their prior rules.

This narrowly supersedes the prior whole-batch failure on optional alias text
in the IGDB resolver. It changes no API/schema, provider family, collection
query/count, DB schema, membership, source-use permission or stored report.
Current production remains r5ic0031/SC3. Item19 provider-neutral preparation,
item14 report translation and item16 initial-JS work remain separate open work.

## Verification and retained failures

The current-worktree Python/editable-install/Setup and sibling dependencies were
verified. A fresh external GUID temp root passed path, write/read and cleanup
probes. No install or dependency repair ran; the user owns artifact retention.

The pre-fix regression run reproduced the two Chinese internal_contract failures
and20 invalid-alias batch failures. Its additional English assertion failure
was test-fixture incompleteness: the fixture had no linked-label evidence.
Adding an explicit synthetic platform statement exercises both actual entity and
linked-label collectors through the joint transport and synthesis pipeline.

After correction,334 focused tests passed across identity, source boundaries and
the new regression file; four added structural-alias cases also passed. Tests
cover en/CN/TW report generation, scope hashes,14 chapters, model-stage count,
admission closure, wrong-language/ID/parameter rejection,10 malformed optional
text classes with/without valid aliases, other-candidate survival, bounds and
post-public-limit validation. No network or real model/provider calls occurred.
The previous invalid-text assertions now assert omission plus disclosure;
structural failures and hostile values retain explicit rejection coverage.

Ruff initially reported new-test formatting issues, corrected by literal edits.
The first focused mypy invocation could not resolve three existing cross-test
imports; process-local test source paths fixed resolution without ignoring
errors. Focused strict typing then passed four changed owners. Full offline
backend, both platform typing targets and CLI are NOT RERUN locally - CI-owned.
This backend-only slice does not change UI layout, so no new browser reflow,
native PNG, real200%, frontend or extension acceptance is claimed.

Read-only browser navigation initially timed out and was recovered by selecting
the created tabs. The public IGDB page supplied no exact bad-alias value.
Read-only path/glob mistakes and an unserializable helper-store attempt caused
no repository/production mutation. No credential, database, new live search,
report generation/deletion or export operation was performed.

## Documentation review and delivery

AGENTS, handoff, README, architecture/positioning compatibility and maintained
guides, report walkthrough and relocated legacy sample were reviewed. Their
general boundaries remain unchanged. Only the affected source-support guide
and resolver amendment pointer change alongside this primary record. Historical
failures, live-acceptance limits and public-use restrictions remain intact.

The approved path is native feature/fast-forward/main on
codex/source-validation-fixes. Actual CI and normal existing automatic deployment
must be observed before claiming delivery. No PR, tag or executable Release
specification is part of this slice. Exact live Unity generation and Genshin
search acceptance are not inferred from synthetic regression results.
