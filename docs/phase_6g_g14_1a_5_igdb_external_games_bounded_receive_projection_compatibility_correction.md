# Phase 6G-G14.1A.5 — IGDB External-Games Bounded Receive/Projection Compatibility Correction

## Classification and starting authority

This approved slice is a backend-only bounded runtime correction derived from
sanitized diagnostic evidence. It starts from GitHub pushed `main`
`df9e2db5d271c7d5a1b1a42855bf9c6d82ce11d3`
(`docs: record Phase 6G-G14.1A.3 push status`), tree
`048736d2d8ecb7f38ee00f2d43bffcb8afd21121`, with sole parent
`bcbd877ef5828c07f075c7e4407686ac9526ee7b`.

The slice corrects one diagnosed nested-collection compatibility boundary. Its
only production change is one private integer constant in
`backend/src/game_market_intel/identity/igdb.py`. Owning synthetic unit,
service, direct-API, and provider-neutral aggregate regressions close the
offline contract. The slice adds no primary user story, source family, provider
request, transport method, API operation, health capability, public field,
schema, report behavior, persistence behavior, frontend behavior, WebExtension
behavior, or live-provider authority.

## Predecessor and diagnostic authority

Phase 6G-G14.1A.3 is closed. It delivered the bounded offline Wikidata
game-likeness classifier correction. Phase 6G-G14.1A remains **Valid Fail —
product threshold failed**: accepted identity evidence remains reusable, while
the Wikidata-targeted and full-combined targeted live re-executions remain
pending. Phase 6G-G14.1B remains blocked and not eligible.

Phase 6G-G14.1A.4 supplied only this sanitized implementation authority:

| Field | Safe value |
| --- | --- |
| Protocol | `phase_6g_g14_1a_4_resident_evil_4_igdb_bounded_response_shape_diagnostic` |
| Protocol version | `1` |
| Protocol SHA-256 | `5a5192e6e0429b10ea5d4e813cf53c3e0879f4f922373f992ad8d31ce678eb24` |
| Provider lifecycle | token 1, validate 1, Games 1, revoke 1 |
| Games response | bounded valid 2xx JSON array with 18 candidates |
| First failing zero-based candidate ordinal | `3` |
| Projection stage | `external_games` |
| Failure class | `collection_over_receive_cap` |
| Received nested rows | `40` |
| Prior private receive cap | `32` |
| Cleanup | revoke confirmed |
| Offline reproduction | sufficient |

No raw response, raw field value, credential, token, provider-native identifier,
source URL, or private evidence location was read, retained, or added to the
repository. G14.1A.4 remains predecessor diagnostic evidence; it is not a live
gate newly executed by this slice.

## Root cause and exact correction

The IGDB transport response satisfied its existing byte, declared-length,
content-type, strict UTF-8, JSON, and root-array contracts. Candidate projection
then rejected the complete response because candidate ordinal 3 contained 40
`external_games` rows while the private receive ceiling was 32.

The exact production correction is:

```python
_EXTERNAL_GAMES_RECEIVE_CAP = 32
```

to:

```python
_EXTERNAL_GAMES_RECEIVE_CAP = 64
```

The fixed ceiling of 64 covers the diagnosed 40-row shape while remaining
bounded. It is not dynamic, is not derived from response length or the public
limit, and is not a provider-wide completeness guarantee. A 65-row collection
still fails closed. The generic `_RECEIVE_ARRAY_CAP`, the separate
`_RELEASE_DATES_RECEIVE_CAP`, transport byte limits, and final response byte
limits remain unchanged.

## Frozen receive and public-projection semantics

The private receive boundary and public projection remain intentionally
separate:

- zero through 64 received `external_games` rows are accepted for strict
  row-by-row validation;
- public `IdentityCandidate.external_ids` remains capped at
  `MAX_EXTERNAL_IDS = 12`;
- rows 13 through 64 are validated fully even though they are not publicly
  projected;
- 65 or more received rows fail the complete candidate set closed;
- a malformed row at any position from 0 through 63 fails the complete
  candidate set closed;
- candidate skipping and partial candidate-set publication remain forbidden;
- stable first-occurrence order and case-insensitive normalized
  `(source, uid)` uniqueness remain unchanged;
- optional row IDs, required `uid` and `external_game_source`, exact allowed
  keys, strict source name, strict UID, and optional name validation remain
  unchanged;
- duplicate rows are fully validated before the existing deduplication check.

## Synthetic regression matrix

All regression inputs are synthetic and fake-transport-owned.

| Shape | Required result |
| --- | --- |
| 0, 1, 12, 27, or 32 valid rows | Existing bounded behavior remains unchanged |
| 40 valid unique rows | Projection succeeds; the exact first 12 stable unique pairs are public |
| 64 valid unique rows | Projection succeeds at the private maximum; the exact first 12 remain public |
| 65 otherwise valid rows | `IgdbProjectionError`; zero candidate publication |
| 40 rows with malformed row 39 | Complete projection fails; the first 12 are not partially published |
| 40 rows with stable duplicates | First occurrence wins without reordering; public output remains the first 12 stable unique pairs |
| Late malformed duplicate row | Complete projection fails, proving validation precedes deduplication |
| 18 candidates with ordinal 3 containing 40 valid rows | Projection completes atomically and the existing public candidate maximum remains intact |

## Service, API, and aggregate coverage

The actual `IdentityResolverService` owns the service-level compatibility
regressions. The successful 18-candidate shape preserves exact Model D order:

```text
token
→ validate
→ query
→ revoke
→ publish
```

Revoke completes before publication, with one query, no retry, and no extra
provider invocation. A late-malformed or over-cap shape follows the same cleanup
order and then exposes only the existing safe `identity_response_invalid`
classification with zero candidate publication.

The direct identity API retains the existing no-store envelope and exact public
keys. A 40-row input succeeds with exactly 12 public external identifiers.
Late-malformed input retains the existing safe error envelope, contains no
internal detail, and publishes no partial data.

The provider-neutral aggregate regression injects a real IGDB identity service
over a fake transport and a fake Wikidata dependency. On the 40-row shape, both
provider states complete, provider records remain separately preserved, and the
IGDB record remains available without cross-provider repair, merge, or ranking
expansion. On the 65-row shape, IGDB retains its existing safe failed projection
while the valid Wikidata record remains truthfully usable through the existing
partial-provider contract. Existing warning order, keys, and meanings remain
unchanged.

## Unchanged public and runtime contracts

The correction preserves:

- `MAX_EXTERNAL_IDS = 12` and the public `external_ids` maximum of 12;
- byte-identical `IGDB_FIELDS`;
- name search as `search` plus fixed fields plus `limit 20`;
- exact-ID lookup as `where id` plus fixed fields plus `limit 1`;
- token, validation, one Games request, and revoke lifecycle;
- transport endpoints, methods, timeouts, redirect policy, disabled cookies,
  ambient credential/proxy policy, byte caps, and response validation;
- zero retry, zero fallback, zero candidate skipping, and zero partial
  candidate-set publication;
- ranking, selection IDs, public reason/error categories, API response keys,
  report schemas, history, and regeneration;
- current-analysis schema `3c.3`;
- exactly 30 FastAPI method/path operations and 30 health capabilities;
- byte-identical frontend production and tests;
- byte-identical WebExtension production, tests, configuration, manifest,
  permissions, and protocol;
- byte-identical package manifests, lockfiles, Environment configuration,
  prompts, checked-in samples, and screenshots.

## Verification and privacy

Mandatory verification is credential-free and offline: Ruff format/lint, strict
mypy over backend source and tests, focused owning tests, clean and exact
seven-variable-hostile full pytest, inventory/provider-isolation assertions,
canonical offline CLI checks, frontend typecheck/focused/default-parallel
Vitest/build, WebExtension typecheck/Vitest/production and acceptance builds,
complete diff/static/privacy review, and exact byte-boundary review.

No Twitch, IGDB, Wikidata, Steam, OpenAI, or other provider request is permitted.
No environment credential file, provider dashboard, private evidence package,
raw diagnostic artifact, credential value, token, Cookie, session, account, or
payment state is read. Browser, real-Chrome 100%/200%, screenshot, native
download, native Save As, and live-provider gates are **OMITTED — NOT PASSED**:
the corrected behavior is backend-private and owned by synthetic/fake-transport
regression.

## Non-goals

This slice does not add a provider call, query field, second IGDB query,
pagination, retry, fallback, dynamic cap, candidate skipping, malformed-row
suppression, partial candidate publication, public external-ID expansion, API
operation, health capability, schema migration, source, report change,
history/regeneration change, frontend change, WebExtension change, database,
deployment, authentication, multi-user behavior, public transition, version
bump, tag, or Release. It does not run another diagnostic, perform a targeted
live re-execution, begin the next G14.1A closure slice, or begin G14.1B.

G14.1A.5 does not convert G14.1A to Pass. A targeted live re-execution is still
required. G14.1B remains blocked.

## Delivery path

The approved path is direct fast-forward delivery through one isolated,
local-only feature branch:

```text
resolved pushed main
→ bounded correction and offline verification
→ material commit
→ fresh moved-main check
→ fast-forward local main
→ first push of main
→ native/direct/GitHub material read-back
→ compact two-file pushed-status correction
→ second push of main
→ final reconciliation
```

No remote feature branch, pull request, merge commit, force push, tag, GitHub
Release, Release asset, or repository-metadata action is authorized.
