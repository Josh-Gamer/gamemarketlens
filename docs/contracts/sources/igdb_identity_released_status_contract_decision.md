# Phase 6D-D1.5.1 Closure and Phase 6D-D1.6 Released-Status Contract Decision

## Purpose, status, decision, and confidence

This document is the canonical repository authority for two bounded, related
outcomes:

1. Phase 6D-D1.5.1 closes the post-D1.4 taxonomy contract checkpoint as a
   synthetic/fake-only technical-contract Pass.
2. Phase 6D-D1.6 formalizes the prospective product-semantic normalization
   contract for `entity_status`, including one conservative released-only
   fallback.

D1.5.1 terminal result: **Pass — Taxonomy post-hardening contract accepted**.

D1.6 decision: **explicit-current-status authority + conservative released-only
fallback**.

D1.6 confidence: **medium**.

This is a `docs-only / result-closure / product-semantic-contract /
repository-authority-formalization` slice. It changes no runtime or test and does
not authorize a live provider call, credential access, D1 rerun, or future
implementation.

## Repository and Release authority

This formalization starts from verified GitHub pushed `main`
`b27e6d0def89d4b559dad321c9ee351ac074f9b7` (`docs: record Phase 6D-D1.4 push
status`), with sole parent `b6d27450fc43ec54afef1fef95d4ab47debe3b5d` and
tree `3cc897c52015fdb4f456570d8cb0737c864deb88`.

The D1.4 material authority is
`b6d27450fc43ec54afef1fef95d4ab47debe3b5d` (`fix: harden IGDB taxonomy
projection parity`), with sole parent
`1707fa8b942bdc7b8ba498c02919f0c69b272a85` and tree
`606dd886bb2310535318308ae17b6e28f02ec9a9`.

Fixed `v0.8-evidence-to-decision` authority remains annotated-tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`.

Linked repository authorities are:

- [Phase 6D-D1 result](../../history/records/acceptance/igdb_real_data_product_checkpoint_result.md);
- [Phase 6D-D1.3 taxonomy decision](igdb_identity_taxonomy_contract_decision.md);
- [Phase 6B-B4 identity resolver approval and implementation follow-through](igdb_identity_only_resolver_runtime_approval_planning.md);
- [source-intake planning index](../../source_intake_planning_index.md); and
- [project handoff](../../../PROJECT_HANDOFF.md).

## Phase 6D-D1.5.1 artifact authority

The repository-external result was reviewed read-only. The checkpoint runner was
not executed, and no v1 artifact was read or reused.

| Authority item | Frozen value |
| --- | --- |
| Attempt | `phase6d-d1-5-1-20260730T030220709Z` |
| Contract | `igdb_taxonomy_post_hardening_contract_checkpoint_v2` |
| Protocol SHA-256 | `a36ec8e90ada45b1b4be74f6c593bdff0c229db02b964803e588fcf484f3ef0b` |
| Artifact | `gmi_phase6d_d1_5_1_taxonomy_post_hardening_contract_checkpoint_result_v2.json` |
| Bytes | 32,784 |
| Artifact SHA-256 | `db46b98e70d46bce4495211ba8d36eebb0993719fc4cc8eff00295bcfdf12ddc` |
| Terminal result | **Pass — Taxonomy post-hardening contract accepted** |

Exact JSON reconciliation confirmed:

- 21/21 cases passed, all 21 were observed, and zero were incomplete;
- all 16/16 taxonomy projections published and all 16/16 exact primary notes
  matched;
- zero silent unknown-to-base conversion, zero private provider-rank leak, and
  zero raw `game_type` leak;
- the exact twelve method/path operations, fixed query contract, and fixed
  `IGDB_FIELDS` contract remained unchanged;
- the fake ledger was exactly two token, two validate, two Games, and two revoke
  calls, eight calls total;
- external network, live Twitch, live IGDB, credential read, real token, retry,
  redirect, pagination, second query, fallback, concurrency, and background-call
  counts were all zero;
- repository writes were zero, privacy passed, cleanup passed, and temporary
  runner and Vitest artifacts were deleted; and
- v1 artifact, observation, ledger, result, and runner reuse count was zero.

## D1.5.1 closure classification

D1.5.1 is a **bounded technical-contract closure**. Within the already selected
D1.3 contract and the shipped D1.4 implementation, it closes both of these
tracks:

- taxonomy projection; and
- React local-rerank parity.

The closure proves the frozen synthetic/fake-only contract. It is not:

- real IGDB quality acceptance;
- search-coverage acceptance;
- released-status completeness acceptance;
- provider completeness acceptance;
- a D1 rerun; or
- a recalculation of any D1 metric, threshold, denominator, worksheet, or call
  ledger.

D1 remains **Valid Fail — quality thresholds failed**. C1 remains shipped only as
an experimental or optional bounded helper, not the primary game-name-first
happy path.

## Official static source findings

The official static source review used only:

- [IGDB Game Status](https://api-docs.igdb.com/#game-status); and
- [IGDB Release Date](https://api-docs.igdb.com/#release-date).

The official documentation describes `games.game_status` as game-level release-
status metadata. It describes `release_dates.status` as the status of an
individual release record and `release_dates.date` as that release's machine
readable date. These provider fields are related but are not automatically
interchangeable product semantics.

The exact string `Full Release` below is only the current repository contract's
frozen provider value for `release_dates.status.name`. It is not a claim that
IGDB exposes a permanent enum, that the provider value can never change, or that
any other provider value has equivalent meaning.

No live IGDB or Twitch request was made for this review.

## Product-semantic status boundary

`entity_status` is the product-facing normalized status. It is not a provider
string passthrough and MUST NOT change `entity_class`. The class and status
contracts remain independent dimensions.

A future implementation of this decision MUST evaluate status in this order:

1. explicit current `game_status.status` authority; then
2. only when the `game_status` key is absent or its value is JSON `null`, the
   conservative released-only fallback defined below; otherwise
3. `unknown`.

No fuzzy, alias, similar, case-folded, localized, historical, or guessed mapping
is allowed.

## Frozen explicit `game_status.status` allowlist

An explicit, structurally valid `game_status.status` string is recognized only
when it exactly equals one value in this frozen allowlist:

| Exact provider value | Product `entity_status` |
| --- | --- |
| `Released` | `released` |
| `Alpha` | `alpha` |
| `Beta` | `beta` |
| `Early Access` | `Early Access` |
| `Offline` | `offline` |
| `Cancelled` | `cancelled` |
| `Rumored` | `rumored` |
| `Delisted` | `delisted` |

The comparison is exact and case-sensitive. Spelling aliases, including
`Canceled`, are not recognized. An explicit but unrecognized safe value MUST
publish `unknown` and MUST NOT be overwritten by release history. A malformed or
unsafe explicit value remains a fail-closed response-validation error under the
existing strict provider boundary; it is not fallback eligibility.

The explicit allowlist has the highest status-normalization priority. It does
not become entity-class authority.

## Conservative released-only fallback

The fallback MAY produce only `released`. It is eligible only when the
`game_status` key is absent or the key's value is JSON `null`.

At least one `release_dates` row MUST satisfy every condition below:

1. the row is structurally valid under the unchanged current strict release-row
   contract;
2. `status.name` exists and exactly equals `Full Release`;
3. `date` exists as a valid machine timestamp; and
4. that timestamp is not later than the resolve operation's frozen UTC
   evaluation instant.

All received release rows remain subject to the current strict validation,
receive cap, provider order, and public projection cap. The fallback does not
skip or forgive a malformed row and does not weaken candidate-set atomicity.

If no row meets all four conditions, `entity_status` remains `unknown`.

When the fallback produces `released`, the candidate MUST append exactly this
safe deterministic provenance/ambiguity note once:

> IGDB did not supply a recognized game-level status; a dated Full Release record
> at or before the resolve operation's frozen UTC evaluation instant supports
> released status.

The note states the bounded product inference and does not claim provider-level
game-status equivalence.

## Frozen UTC evaluation instant

A future runtime implementation MUST freeze one UTC evaluation instant at the
start of each resolve operation. It MUST:

- use one UTC epoch instant;
- reuse that instant for the entire candidate-set projection;
- never reread wall clock time per candidate or per release row; and
- accept an injected clock in automated tests.

Name and exact-ID modes MUST use the same rule. Evaluation-time handling MUST be
deterministic for one operation and MUST NOT add persistence or telemetry.

## Prohibited status inference

None of the following can independently produce `released`:

- `first_release_date`;
- a release row's `human` text;
- canonical, alternative, or localized title text;
- exact title match;
- an exact-ID hit;
- one-result response;
- explicit human identity confirmation;
- local platform, region, language, release, or edition hints; or
- common-sense or LLM judgment.

Release rows MUST NOT derive `alpha`, `beta`, `Early Access`, `offline`,
`cancelled`, `rumored`, or `delisted`. Those statuses require an exact recognized
explicit `game_status.status` value. An explicit but unrecognized
`game_status.status` remains `unknown`, even when a past `Full Release` row exists.

Status normalization MUST NOT become an ordering, provider-rank, or local-rerank
signal. Local hints may continue to explain identity matching only. The same
provider record MUST receive the same product status and fallback note in name
and exact-ID modes.

## Prospective metric contract

Any future status-completeness checkpoint MUST use its own prospective
entity-status expected-known denominator. The recommended denominator is
successfully projected intended candidates whose frozen manifest specifies a
concrete expected product status for that dimension.

A future metric MUST distinguish at least:

- recognized explicit current status;
- released-only fallback;
- explicit unrecognized status retained as unknown;
- eligible fallback with no qualifying release row; and
- status absent or null with no qualifying release row.

These definitions MUST NOT recalculate or reinterpret D1's recorded 23/27
unexpected-unknown result. D1's original metrics, thresholds, denominators,
worksheet, and call ledger remain unchanged.

## Public/runtime impact

This decision changes documentation authority only. It does not implement the
fallback, clock injection, exact allowlist enforcement, provenance note, status-
ordering removal, or any related test.

No query, field, endpoint, operation, request/response schema, public enum,
provider, adapter count, candidate cap, ranking implementation, persistence,
privacy, retention, accepted-evidence, analyzer, report, export, credential, or
live-call boundary changes. The FastAPI surface remains exactly twelve method/
path operations, with identity resolution the sole twelfth. Model D remains
token → validate → one Games query → revoke before publication. Public schema
`3c.3` and fixed v0.8 authority remain unchanged.

Any runtime or test implementation of D1.6 requires a separate explicit approved
slice. Search coverage, localized/alternative/regional discovery, remaining-
failure diagnostics, provider completeness, ranking or operator UX, second query,
pagination, retry, automatic provider fallback, provider replacement or
aggregation, D1 rerun, and C1 primary-role restoration remain separately gated.

## Approved and unapproved boundaries

| Approved by this formalization | Not approved by this formalization |
| --- | --- |
| D1.5.1 bounded technical-contract closure | Real IGDB quality or provider-completeness acceptance |
| Closure of taxonomy projection and React local-rerank parity tracks | Search-coverage acceptance or remediation |
| D1.6 explicit-current-status authority | Runtime mapper or test implementation |
| Conservative released-only fallback contract | Query, field, endpoint, schema, provider, or persistence expansion |
| One operation-frozen UTC evaluation instant contract | Live call, credential access, telemetry, or time persistence |
| Prospective independent status metric denominator | D1 rerun, recalculation, or retrospective metric |

## Phase 6D-D1.7 implementation follow-through

Phase 6D-D1.7 subsequently implements this selected contract as a bounded
backend-led runtime/contract-hardening slice. It does not rewrite the historical
D1.6 decision above. Source ownership is fixed as follows:

- `IdentityResolverService` owns one injected UTC epoch clock distinct from its
  monotonic deadline clock, freezes the instant once before token acquisition,
  and passes it explicitly through both name and exact-ID resolves;
- `IgdbIdentityAdapter` owns the exact case-sensitive allowlist, absent/null/
  explicit internal state, full validation of all received release rows, the
  private released-only qualification signal, and the exact fallback note;
- backend sorting removes its status-derived key while retaining every other
  rank dimension and the numeric IGDB ID tie-break; and
- React local reranking removes its status-derived key, preserves backend
  ambiguity notes item-for-item, and does not reproduce provider status or clock
  logic.

The runtime recognizes only the eight exact values frozen above. Safe explicit
unrecognized values remain `unknown` and are ineligible for fallback; malformed
explicit status remains atomic fail-closed. Only key-absent or top-level JSON-
null status may use a strictly validated exact `Full Release` row with a positive
machine date at or before the frozen instant. Qualification examines all received
rows up to the unchanged receive cap. The original public output showed the
first 12 rows in provider order. For the current retention limit and separate
Windows qualification use [source support](../../product/source-support.md#windows-release-evidence).
A successful fallback emits the frozen note exactly once
in the specified ambiguity-note position.

Verification is synthetic/fake-only. Unit tests use fixed injected UTC clocks and
fake transports to cover the exact mapping matrix, absent/null distinction,
malformed and explicit-unrecognized behavior, boundary/future dates, qualifying
rows after the public cap, one-clock-read ownership, Model D cleanup, mode parity,
exact note placement, and no status ordering. FastAPI tests use the existing
`identity_service=` injection; React tests exercise the pure rerank and unchanged
response guard. They provide no live/provider evidence and access no credentials
or D1 artifacts.

Query text, `IGDB_FIELDS`, one Games query, exactly twelve API operations,
request/response schemas, public candidate keys, `EntityStatus`, candidate caps,
provider count, Model D, persistence, evidence, analyzers, reports, exports,
schema `3c.3`, and fixed v0.8 authority remain unchanged. There is no ranking
expansion or unrelated ordering redesign; the sole ordering effect is removal of
the forbidden status-derived sort-key component. D1 is not rerun, recalculated,
or reinterpreted, and its 23/27 unexpected-unknown result is unchanged. D1.7 does
not prove real IGDB released-status completeness, search coverage, provider
completeness, or C1 primary-role fitness.

## D1.8 closure and D1.9 relationship

Phase 6D-D1.8 subsequently accepted this bounded synthetic/fake-only technical
contract as **Pass — Released-status synthetic contract accepted**. That closure
confirms the frozen D1.6 semantics and D1.7 implementation invariants only; it
does not rewrite either decision, supply real-provider completeness, recalculate
D1, or restore C1 as primary. D1.6 remains the selected contract and D1.7 remains
the shipped implementation.

The canonical [D1.8 closure and historical D1.9 v1 protocol](igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
records the later separately approved 16-case exact-ID-only real-provider status
attempt. Its closure remains **Invalid — protocol or evidence integrity breach**
because the frozen result omitted required protocol identity and protocol
SHA-256 authority. This is artifact/protocol invalidity, not evidence that D1.7
crashed or failed its shipped technical contract. The attempt produced no
accepted real-provider closure, and its invalid-attempt observations cannot
approve remediation, reopen taxonomy, recalculate D1, or change any runtime or
public contract.

Phase 6D-D1.9.3 separately formalized the [fresh-attempt v2 protocol
history](igdb_released_status_fresh_attempt_v2_protocol.md), and D1.9.4 through
D1.9.8 completed its bounded pre-execution authority path. The separately approved
D1.9.9 attempt occurred, but D1.9.10 rejected its self-reported Hold and closed it
as **Invalid — protocol or evidence integrity breach** because historical product-
family exclusion failed. That failure is at the evidence-selection and pre-live
guard-authority level: it neither validates nor invalidates the D1.7 runtime
contract, supplies no accepted real-provider completeness conclusion, and implies
no D1.7 remediation. The frozen v2 inventory, result, ledger, and observations are
invalid-attempt-only; diagnostic eligibility is not established, and no
continuation, replacement attempt, rerun, remediation, or further provider work is
approved. D1.6 semantics and shipped D1.7 behavior remain unchanged.

## Authority limitation

This is a bounded product-semantic decision based on the frozen D1 evidence,
D1.4 implementation, D1.5.1 synthetic/fake-only artifact, current repository
behavior, and official IGDB static documentation reviewed on 2026-07-30. It is
not legal advice, a universal release taxonomy, a statement that IGDB's provider
semantics are defective, a quality acceptance, or permission for broader live or
commercial use. Changed provider documentation, fields, values, commercial
scope, runtime design, or persistence requires fresh review and separate
approval.
