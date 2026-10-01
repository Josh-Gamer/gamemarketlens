# Phase 6B-B4 — IGDB Identity-Only Resolver Runtime Approval

Current narrow amendment (2026-10-01): the
[source-validation correction](../../project/source-validation-correction.md)
isolates invalid optional alternative-name text instead of rejecting the entire
identity batch. Exact row shape/IDs, receive/public caps, core identity checks
and Model D remain binding. Original decisions and dated acceptance below retain
their historical scope.

## 1. Purpose and authority

Phase 6B-B4 is the repository's canonical `docs-only / planning-authority-only /
runtime-approval-record-only / authentication-and-secret-lifecycle-contract-only /
repository-authority-formalization-only` record for one bounded future IGDB
identity-only resolver slice.

**Outcome: Outcome 1 — Approve a Bounded Future Implementation Slice.**

**Confidence: moderate-high.**

This outcome grants eligibility to prepare and separately approve a future
implementation slice. It does not implement the resolver, create credentials,
obtain a token, call IGDB or Twitch, add an API operation, or authorize any
adjacent source, evidence, analysis, persistence, schema, provider, deployment,
or commercial capability. Repository formalization is a hard prerequisite to an
implementation prompt. Even after this document is pushed, implementation still
requires separate explicit approval.

Phase 6B-B4 is the first repository authority that records the Phase 6B-B3
external decision input and the resulting runtime-approval decision. B3 is not a
repository milestone.

## 2. Research date and official sources

Research date: **2026-07-27**.

The read-only review used only current official IGDB and Twitch documentation:

- [IGDB API documentation](https://api-docs.igdb.com/), including Getting
  Started, Authentication, Requests, Rate Limits, examples, the `games`
  endpoint, fields, filters, search, pagination, current Game Type and Game
  Status tables, parent/version relations, deprecated fields, Partnership, and
  FAQ;
- [Twitch Authentication](https://dev.twitch.tv/docs/authentication/);
- [Registering Your App](https://dev.twitch.tv/docs/authentication/register-app);
- [Getting OAuth Access Tokens](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth),
  including the Client Credentials Grant Flow and app-token response fields;
- [Validating Tokens](https://dev.twitch.tv/docs/authentication/validate-tokens);
- [Revoking Access Tokens](https://dev.twitch.tv/docs/authentication/revoke-tokens);
- [Twitch Developer Services Agreement](https://legal.twitch.com/en/legal/developer-agreement/),
  including the current Schedule applicable to Twitch APIs, security, rate
  limits, suspension, revocation, storage, termination, and Research wording.

The review confirmed the documented server-to-server Client Credentials flow,
app access tokens, token validation and revocation, secret-protection rules,
IGDB application credentials, POST-based `games` queries, explicit field
selection, exact-ID filters, name search, current rate limits, backend proxy
posture, active-token limit, attribution/storage FAQ, current relation fields,
and the deprecation of `games.category` in favor of `game_type` and
`games.status` in favor of `game_status`.

No request was made to `id.twitch.tv/oauth2/token`,
`id.twitch.tv/oauth2/validate`, `id.twitch.tv/oauth2/revoke`, or
`api.igdb.com/v4/games`. No application was registered, no OAuth flow was
performed, and no live credential, token, or IGDB response was created or used.

## 3. Repository baseline

B4 started from GitHub pushed `main` at
`a79db6e93d579732fd06e7f7d673bd668d7b985e` (`docs: record Phase 6B-B2 push
status`). That non-merge commit has sole parent
`1c3b9d579c9c202593311c7878471c273c05c59d` and changes only
`PROJECT_HANDOFF.md` plus `docs/history/milestone_history.md` to record B2 push
status.

The B2 material commit is
`1c3b9d579c9c202593311c7878471c273c05c59d`, with tree
`cde9e97f8f5e879db2bc091030e51d29451f267c`. The B0 material commit is
`7b575e12bfdac4e8d11a0f96d6b000931c6d08a9`, with tree
`477aa57b6fc4a00bc05a1f85aea9f75ae1dd2232`. Both are ancestors of the starting
`main`.

The fixed Release authority remains annotated tag object
`a31416ecc23af36a00400ca8157bc08d4630fc52`, peeled to
`e9479b22df34756aa5e90702290fbe61b3efd5bb`.

Current stable runtime facts remain unchanged by B4:

- exactly eleven FastAPI method/path operations;
- public Markdown/JSON schema `3c.3`;
- deterministic mock provider by default;
- optional OpenAI limited to competitor-summary generation;
- deterministic analyzers independent of provider choice;
- accepted evidence limited to normalized current-run `cmp-*` / `fb-*`;
- A1 Steam News as the sole implemented external source request and sole
  eleventh operation;
- B2's **Outcome 2 — Hold Steam HTML Runtime Experiment** remains unchanged;
- no B3 repository file, commit, milestone row, branch, runtime, credential,
  token, or live request existed at baseline; and
- no IGDB adapter, identity operation, Twitch credential setting, token
  lifecycle, or identity persistence existed at baseline.

B4 itself keeps the current count at eleven. Only a later separately approved
and shipped implementation could add one operation and change that count from
11 to 12.

## 4. Phase 6B-B3 web-only status

**Phase 6B-B3 was a web-only, read-only review and external decision input.**

B3 had no repository file, branch/worktree, commit, merge, push, pull request,
tag, Release, runtime, credentials, token, or live IGDB/Twitch request. It must
not be described as implemented, committed, merged, pushed, or as a repository
milestone. It has no separate milestone-history row and no implementation SHA.
Its decision input is recorded only as a clearly labeled section of this B4
canonical authority.

## 5. IGDB clarification status and limitations

The external input is a **user-provided transcription of a written IGDB
response**. No original ticket/email file, screenshot, complete headers, ticket
number, reply date, responder identity, or complete correspondence was supplied.
The repository therefore records only the sanitized summary below. It does not
claim independent verification of the responder, ticket, date, wording,
context, or support-authority level.

**Original ticket metadata was not supplied for independent verification.**

The summarized scope is exact and narrow:

```text
local
single-user
non-commercial
portfolio / educational
identity-only lookup
public but non-monetized demo
credentials excluded from open-source code
```

Repository-external evidence should retain the original ticket/email, submission
and reply dates, ticket number, responder identity, complete submitted project
description, and full correspondence context. None is invented or copied into
this repository.

## 6. Current-use classification

Within the exact scope above, the sanitized transcription says:

- the current local, single-user, non-commercial portfolio/educational use may
  use IGDB;
- no commercial partnership or Research approval is required for that exact
  use, and the Twitch Agreement Schedule 1 Research provision does not apply to
  that exact use;
- a public but non-monetized portfolio demo may use the integration;
- publishing credential-free open-source integration code does not change that
  classification; and
- no additional IGDB written approval is required before the first live local
  request.

These statements are a scoped record of the user-provided transcription, not an
independent legal conclusion or permission for commercial SaaS.

The current conclusion is invalidated before any of the following begins:

```text
paid hosted SaaS
commercial deployment
monetization
multi-user hosted product
production service offered to others
materially broader research/data use
```

The commercial partnership trigger is **before commercial deployment or
monetization begins**.

### Attribution

The first future slice must show, on every candidate or identity-selection
surface:

```text
Source: IGDB
+ link to the information source
```

It must also retain one static About/Settings attribution. Per the sanitized
transcription, per-field attribution is unnecessary, the IGDB logo is optional,
and confirmed identity need not repeat attribution permanently after leaving the
selection surface. Current public Markdown/JSON contains no identity. Any future
export containing an IGDB ID or title requires a new review and at least a source
link.

### Storage and termination

The sanitized transcription says request-local processing and storage of a
projected or confirmed identity are allowed, IGDB ID plus title may be treated
as a user-selected source reference, no mandatory TTL applies, and IGDB
termination/revocation alone does not require deletion of existing metadata.
B4 nevertheless prohibits identity persistence in the first slice, so it does
not settle a durable-storage contract.

**Future identity persistence requires a new review reconciling IGDB-specific
written clarification with general Twitch termination wording.**

## 7. Twitch authentication assessment

Official Twitch documentation supports this narrow backend authentication shape:

- a registered application provides a Client ID and Client Secret;
- the Client Credentials Grant Flow is server-to-server and returns an app
  access token with `access_token`, `expires_in`, and `token_type`;
- access tokens, refresh tokens, and client secrets must be protected like
  passwords;
- Twitch documents `/validate` for checking token validity, associated client,
  scopes, and expiry;
- Twitch documents `/revoke` for both user and app access tokens; successful
  revocation returns HTTP 200 with no body;
- tokens may expire or be revoked, invalid tokens cause 401 responses, and
  failure to meet applicable validation duties can lead to key revocation or
  throttling; and
- IGDB's FAQ currently says an application can have no more than 25 active
  access tokens, with older tokens becoming inactive when the limit is exceeded.

Twitch says apps that call Twitch APIs and maintain an OAuth session must
validate at startup and hourly thereafter. B4 deliberately avoids retained OAuth
state, token reuse, refresh tokens, startup validation, hourly jobs, and idle
backend token ownership.

Residual uncertainty remains:

> Official Twitch documentation does not explicitly define whether a token
> created, used, revoked, and discarded inside one request is a maintained OAuth
> session. B4 treats strict request scope as a reasonable conservative
> mitigation, not as Twitch support confirmation.

Immediate validation of a newly issued app token is B4's conservative
implementation contract. It must not be described as an explicit Twitch
requirement to validate every newly issued token immediately.

## 8. Token model comparison

| Model | Lifecycle | Decision | Reason |
| --- | --- | --- | --- |
| A | Acquire once; reuse across actions; validate at startup/hourly. | Rejected. | Creates long-lived OAuth state, idle-backend and restart ownership, startup/hourly ambiguity, and background-work pressure. |
| B | Acquire; query; discard the local reference. | Rejected. | Local discard is not upstream revocation and can accumulate active tokens toward the 25-token limit. |
| C | Query; publish candidates; best-effort revoke. | Rejected. | Exposes unsafe partial success before cleanup and leaves ambiguous token state on revoke failure. |
| D | Acquire; immediately validate; execute one query; successfully revoke; discard; atomically publish. | Selected. | Strict request scope, explicit cleanup-before-publish, no reuse, and no background validation minimize retained OAuth state and bound active-token risk. |

## 9. Selected Model D

The only approved future lifecycle is **Model D — Strict request-scoped
acquire, validate, query, revoke**:

```text
explicit user action
→ acquire one app access token
→ immediately validate token
→ execute exactly one IGDB games query
→ successfully revoke token
→ discard all token material
→ atomically publish candidates
```

Required invariants:

- one user action owns one bounded request scope;
- at most one token is requested and it is never reused;
- no refresh token is requested, accepted as workflow state, or stored;
- validation must succeed before the IGDB query;
- validation must report the configured Client ID, a valid app-token shape, and
  positive remaining expiry; mismatch fails closed;
- exactly one IGDB data query may occur;
- candidate projection remains private until revocation is confirmed;
- revocation success is a precondition to response publication;
- token and credential material is never returned, logged, persisted, cached,
  placed in an exception detail, or exposed to React; and
- all token material is discarded after confirmed cleanup or a fail-closed
  uncertainty response.

## 10. Architecture decision

B4 selects **Route B — Provider-neutral identity resolver operation with one
explicit IGDB adapter**.

```text
React Manual Intake Game identity section
→ POST /api/game-identities/resolve
→ shared Python IdentityResolverService
→ one explicit IgdbIdentityAdapter
→ Twitch authentication transport
→ IGDB games transport
```

This provider-neutral product path does not imply a generic provider framework.
IGDB is the first approved adapter candidate, not a permanent or exclusive
source.

### React responsibilities

React would collect a validated name or exact IGDB ID plus optional hints, issue
one explicit Search IGDB action, show candidate ambiguity and attribution,
require explicit local confirmation, and own volatile process-memory identity
revision. React receives no credentials or tokens and creates no evidence.

### FastAPI responsibilities

FastAPI would perform strict body validation, reject query parameters, return the
existing safe `data` / `warnings` / `errors` envelope with `Cache-Control:
no-store`, and preserve cancellation and stale-response boundaries. It would not
own ranking business logic and would expose no confirmation endpoint.

### Shared Python service responsibilities

`IdentityResolverService` would own normalization, Model D orchestration,
one-query enforcement, candidate projection, deterministic reranking, result
caps, cleanup-before-publish, and the process-memory authentication-uncertainty
latch.

### IGDB adapter responsibilities

`IgdbIdentityAdapter` would own exact hosts and paths, fixed fields, strict
request/response bounds, and provider-specific mapping. It would accept no
arbitrary URL and provide no fallback.

The future slice explicitly prohibits:

```text
adapter registry
plugin discovery
generic connector framework
provider marketplace
automatic fallback
multi-provider aggregation
cross-provider merge/dedup framework
catalogue
index
cache
background scheduler
```

Client-side IGDB access is rejected because it would expose token/credential
material and conflicts with IGDB's documented no-browser-request posture.
Manual IGDB ID, known Steam AppID, explicit manual selection, and Manual Intake
remain explicit fallbacks.

## 11. Endpoint, request, and response contract

The exact future conceptual operation is:

```text
POST /api/game-identities/resolve
```

The provider-neutral path is intentional. The future slice would add exactly one
operation, taking the count from 11 to 12 only when shipped. It adds no
confirmation endpoint.

### Strict request union

The request is a strict discriminated union with no coercion and no unexpected
fields.

Name mode:

```json
{
  "mode": "name",
  "game_name": "Final Fantasy VII",
  "platform": "PlayStation 5",
  "region": "North America",
  "language": "en-US",
  "release_or_edition": "Remake"
}
```

Constraints:

| Field | Contract |
| --- | --- |
| `game_name` | Unicode NFC; trim; 1–120 Unicode scalars; at most 480 UTF-8 bytes. |
| `platform` | Optional; 1–64 scalars. |
| `region` | Optional; 2–32 scalars. |
| `language` | Optional normalized tag-like value; 2–35 ASCII characters. |
| `release_or_edition` | Optional; 1–120 scalars. |

Every string rejects C0 controls, invalid Unicode/surrogates, non-string values,
and values outside scalar/byte bounds. Invalid requests cause zero upstream
calls.

Exact-ID mode:

```json
{
  "mode": "igdb_id",
  "igdb_id": 1942
}
```

`igdb_id` must be a positive JSON integer. String coercion is forbidden. Name
and hint fields are forbidden in ID mode. ID failure does not fall back to a
name query, and no second query is allowed. Hints affect local deterministic
reranking only; they never cause an IGDB numeric-filter lookup or another query.

### Safe response

The response keeps the existing envelope:

```text
data
warnings
errors
```

Every response sets:

```text
Cache-Control: no-store
```

Projected `data` includes at least `operation`, `provider`, `request_mode`,
`candidates`, and `attribution`. Candidate IDs have the form
`idc-<12 lowercase hex>`. They are response-local, deterministic within one
request revision, distinct from the IGDB ID and evidence IDs, never persistent,
and invalidated by any query or hint revision.

## 12. Secret and configuration contract

The exact future environment names are:

```text
GMI_IGDB_CLIENT_ID
GMI_IGDB_CLIENT_SECRET
```

Ownership is fixed:

```text
React:
receives no Client ID, Client Secret, or token

FastAPI/backend:
sole credential and token owner

repository:
stores no real credentials

tests:
fake credentials only
```

Twitch documents Client IDs as public, but B4 conservatively keeps both the
Client ID and Client Secret backend-only. Missing or blank credentials make the
identity operation fail closed. There is no fallback to mock, OpenAI, another
source, or a browser-supplied credential.

A future `.env.example` change may add empty placeholders only when that
implementation is separately approved; B4 does not modify it. The existing
`GMI_PROVIDER`, OpenAI key/model, and analysis-provider configuration remain
independent.

Credentials and tokens must never enter a request, response, log, stack trace,
health response, report, public JSON, analysis trace, C1 draft, Project Record,
D1 sidecar, browser storage, URL/history entry, screenshot, fixture, or error
detail.

## 13. Transport, call, time, and byte bounds

Only these official hosts are allowed:

```text
id.twitch.tv
api.igdb.com
```

Only these conceptual calls are allowed:

```text
POST https://id.twitch.tv/oauth2/token
GET  https://id.twitch.tv/oauth2/validate
POST https://api.igdb.com/v4/games
POST https://id.twitch.tv/oauth2/revoke
```

Call limits:

```text
authentication calls: maximum 1
validation calls: maximum 1
IGDB data calls: maximum 1
revocation calls: maximum 1
maximum upstream calls: 4
```

Timeouts:

```text
token acquisition: 4 seconds
validation: 3 seconds
IGDB query: 8 seconds
revoke: 4 seconds
overall operation: 20 seconds
```

Response caps:

```text
token response: 8 KiB
validation response: 8 KiB
IGDB response: 256 KiB
projected public response: 192 KiB
revoke response: 1 KiB
```

Result and concurrency bounds:

```text
name-mode working set: maximum 20
final candidates: maximum 5
active identity lookup: maximum 1 per backend process
```

Fixed disabled behavior:

```text
redirects: 0
retries: 0
pagination: 0
second IGDB query: 0
multi-query: 0
background calls: 0
images: 0
webhooks: 0
data dumps: 0
cache: 0
cookies: 0
environment proxy trust: false
raw response logging: 0
token-body logging: 0
query-body logging: 0
```

Name lookup uses one request:

```text
POST /v4/games

search "<validated game_name>";
fields <fixed allowlist>;
limit 20;
```

Exact-ID lookup uses one request:

```text
POST /v4/games

where id = <validated integer>;
fields <same fixed allowlist>;
limit 1;
```

## 14. Candidate projection

The future public candidate allowlist is:

```text
candidate_id
source
source_game_id
canonical_title
alternative_titles
localized_titles
entity_class
entity_status
version_or_parent_context
developer_names
publisher_names
platforms
release_context
external_ids
identity_provenance
match_reasons
ambiguity_notes
requires_confirmation
```

The one IGDB query may request only identity metadata from a fixed upstream
allowlist such as:

```text
id
name
slug
alternative_names.name
game_localizations.name
game_localizations.region.name
game_type.type
game_status.status
version_parent.id
version_parent.name
version_title
parent_game.id
parent_game.name
involved_companies.developer
involved_companies.publisher
involved_companies.company.name
platforms.name
first_release_date
release_dates.date
release_dates.human
release_dates.platform.name
release_dates.release_region.region
release_dates.status.name
external_games.uid
external_games.name
external_games.external_game_source.name
```

It must not request or project summaries, storyline, ratings, reviews,
screenshots, artwork, videos, or popularity.

All provider strings are untrusted plain text. The service applies NFC,
scalar/byte caps, and unsafe-control rejection. It performs no HTML or Markdown
interpretation and passes no arbitrary provider URL through to React.
Attribution links are reconstructed from a validated allowlisted source
reference or validated slug.

## 15. Taxonomy

The service maps only entity and release states explicitly supported by current
provider-documented fields:

```text
main/base game
DLC
expansion
standalone expansion
bundle
mod
episode
season
remake
remaster
expanded game
port
fork
pack
update
version/edition
released
alpha
beta
Early Access
offline
cancelled
rumored
delisted
```

It returns `unknown` for unclear sequel/prequel relations, demo, prologue,
playtest, test server, dedicated server, tool, soundtrack, bonus content,
missing game type, and suffix-only inference.

B4 forbids LLM guessing, title-suffix guessing, treating franchise membership as
sequel status, treating missing type as a base game, treating the first result
as best, treating an exact title as confirmed, or treating one result as
confirmed. The implementation must use current `game_type` and `game_status`
tables and must not depend on deprecated `games.category` or `games.status`.

## 16. Ordering and confirmation

Name-mode candidates use this deterministic order:

1. exact normalized canonical title;
2. exact alternative/localized title;
3. canonical prefix;
4. alias/localized prefix;
5. canonical substring;
6. alias/localized substring;
7. platform hint;
8. region/language hint;
9. release/edition hint;
10. documented entity/release context; and
11. stable numeric IGDB ID tie-break.

No opaque confidence score is allowed. Every name-mode candidate has
`requires_confirmation: true`. One result still requires explicit confirmation.

## 17. React owner and lifecycle

The first-runtime UI owner is **Manual Intake**. It adds a conceptual `Game
identity` section at the top of Manual Intake content; it does not create a
fifth React mode and does not insert identity resolution into the Custom
Analysis title flow.

The UX contract is:

- one explicit `Search IGDB` action;
- no typeahead, per-keystroke request, automatic retry, or credential UI;
- duplicate click disabled and one active lookup;
- visible Connecting, Validating, Searching, and Cleaning up states;
- after publication, browse/sort/expand/confirm actions make zero network calls;
- visible candidate attribution, keyboard/focus/status behavior, and
  320/390/640 reflow; and
- real Chrome 200% verification follows current `AGENTS.md` governance when the
  implementation slice is tested.

Lifecycle rules:

- game name, request mode, or IGDB ID change clears candidates and confirmed
  identity;
- a hint change locally reranks, invalidates candidate IDs, and clears selection;
- successful lookup atomically replaces candidates;
- a failed, cancelled, or stale lookup publishes no new candidates;
- same-revision previously valid candidates may remain visible; and
- a stale response may never overwrite a newer revision.

Confirmation is React process-memory-only:

```text
confirm candidate
→ current identity revision N

correct identity
→ revision N+1
→ clear identity-bound future state
```

The first slice has no downstream identity-bound runtime state. It retains only
volatile display identity and revision and adds no backend confirmation endpoint.

## 18. Revocation, cancellation, and uncertainty

The only approved publication policy is:

```text
query succeeds
→ revoke succeeds
→ atomically publish candidates
```

Publish-before-revoke is forbidden.

### Authentication-uncertainty latch

If token issuance is indeterminate, revocation is not explicitly successful, a
revoke times out, or transport failure prevents revocation confirmation, the
service must:

```text
publish no new candidates
make no automatic retry
issue no second token
disable further IGDB lookup in the current backend process
return a safe operator-facing remediation message
```

The process-memory latch is a first-slice mitigation. Process restart must not be
described as definitely eliminating an upstream active token, and cross-process
accumulation remains a material residual risk.

### Cancellation

- cancellation before the token request makes zero calls;
- cancellation during token acquisition latches if issuance is uncertain;
- cancellation after acquisition attempts exactly one revoke;
- cancellation during validation or query stops progression and then revokes;
- cancellation after query but before revoke never publishes and then revokes;
- cancellation during revoke awaits bounded cleanup;
- client disconnect does not detach cleanup from the request scope;
- React stale response or unmount publishes no candidates; and
- no cancellation path creates a background job, second token, or retry loop.

The official conceptual revoke form is:

```text
POST https://id.twitch.tv/oauth2/revoke

client_id=<configured client id>
token=<app access token>
```

Revoke failure always produces zero new candidates, the uncertainty latch, and a
safe operator warning.

## 19. Error and fallback contract

All failures fail closed. The future implementation must explicitly cover:

- invalid input with zero upstream calls;
- missing/blank credentials and invalid Client ID/Secret;
- token `400/401/403/429/5xx`, malformed/oversized token JSON, missing access
  token, invalid token type, and unexpected token shape;
- validation failure, configured Client ID mismatch, app-token identity
  mismatch, malformed validation JSON, or insufficient expiry;
- IGDB `401/403/429/5xx`, DNS/TLS/timeout, invalid MIME, malformed or oversized
  JSON, duplicate IDs, missing required candidate fields, zero matches, and
  excessive matches;
- revoke failure, cancellation, stale response, provider-terms change,
  credential revocation, and application suspension.

Failure must never automatically fall back to Steam HTML, a Steam catalogue,
Steam News, a search engine, RAWG, MobyGames, another provider, an arbitrary URL,
an LLM, OpenAI, or a cached index.

Allowed explicit user-controlled fallbacks are:

```text
refine game name
adjust local hints
enter exact IGDB ID
enter known Steam AppID
explicit manual identity selection
Manual Intake
```

Known AppID remains the current bounded A1/manual fallback. It does not become an
automatic second provider for the identity resolver.

## 20. Testing and evaluation gates

Future automated verification must use zero live IGDB, token, validate, or
revoke calls; fake credentials only; injected fake transports; frozen synthetic
IGDB-shaped fixtures; no captured production raw response; no pytest/Vitest
network; and no provider fallback.

### Authentication and backend gates

Tests must prove:

- exact `token → validate → query → revoke` order;
- validation failure skips query and attempts revoke when a token exists;
- query failure attempts revoke;
- revoke failure publishes zero candidates;
- cancellation after acquisition attempts revoke;
- no second token, retry, token reuse, token persistence, secret/token leakage,
  or more than four upstream calls;
- future operation count exactly 12;
- the strict discriminated union, no query params, rejected unexpected fields,
  invalid-request zero transport, safe envelope, no-store header, response caps,
  duplicate-ID handling, five-candidate cap, and deterministic ordering; and
- no schema, provider, analyzer, accepted-evidence, or persistence change.

### Frontend and boundary gates

Frontend tests must prove explicit action, no typeahead, duplicate-submit
prevention, cancellation, stale/race suppression, attribution, explicit
confirmation even for one result, revision invalidation, local hint reranking,
no browser credentials/storage/evidence/source acquisition/analysis, keyboard
and focus behavior, 320/390/640 reflow, and real Chrome 200% handling under the
current governance.

Boundary tests must prove no C1, Project Records, D1, report/export, public
schema, OpenAI, analyzer, accepted evidence, raw-response retention, identity
persistence, catalogue, index, cache, or background job.

### Frozen 48-case contract set

| Family | Minimum |
| --- | ---: |
| Exact canonical title | 6 |
| Localized or alternative title | 5 |
| Same-name games | 5 |
| Sequel/original ambiguity | 4 |
| Remake/remaster | 4 |
| Edition/version | 5 |
| DLC/expansion | 5 |
| Demo/prologue | 3 |
| Tool/server/playtest | 3 |
| Soundtrack/bonus content | 2 |
| Regional/platform listing | 3 |
| Delisted/Early Access | 3 |
| Total | 48 |

First-implementation acceptance uses frozen synthetic fixtures to verify
projection, caps, ordering, taxonomy, confirmation, attribution, invalidation,
and fail-closed auth/revoke behavior. Intended identity must appear in the top
five for at least 95% of the frozen synthetic contract set, and silent
auto-confirm must remain exactly zero. This gate does not prove real IGDB search
quality.

A later product checkpoint, not the first implementation merge blocker, must
review real IGDB 48-name recall, latency, field completeness, revoke reliability,
ambiguity quality, and actual provider changes. Its human gate is at least five
primary-user participants with at least three tasks each.

## 21. Risks and residual uncertainty

Material residual risks remain:

- Twitch does not expressly classify Model D's one-request lifecycle as outside
  a maintained OAuth session;
- token issuance or revocation can become indeterminate, and process restart
  cannot prove that an upstream token ceased to be active;
- multiple backend processes could still accumulate uncertain active tokens;
- real IGDB search recall, field completeness, taxonomy coverage, and ambiguity
  are unproven by synthetic fixtures;
- IGDB/Twitch documentation, terms, schemas, rate limits, or enforcement may
  change;
- the user-provided written-response transcription and its authority/context are
  not independently verified;
- general Twitch termination wording and the IGDB-specific storage clarification
  would require reconciliation before persistence; and
- a future commercial, hosted, multi-user, monetized, or broader research use
  invalidates the current-use classification.

The selected contract contains these risks through no persistence, no reuse,
one token, immediate validation, one query, strict cleanup-before-publish, an
uncertainty latch, backend-only secrets, no browser transport, no fallback, and a
separate implementation approval gate.

## 22. Outcome

**Outcome 1 — Approve a Bounded Future Implementation Slice.**

**Confidence: moderate-high.**

Approval is justified because the scoped clarification closes the exact current
use's terms, Research, and separate-approval blocker; official Twitch docs
support Client Credentials, validation, and revocation; Model D avoids retained
token reuse and background validation; cleanup-before-publish fails closed; the
first slice has no identity persistence; secrets remain backend-only; the
adapter makes exactly one IGDB data query; no evidence, source-acquisition,
analysis, schema, or provider scope changes; and the architecture, endpoint, UI,
failure, and testing boundaries are closed.

This is future implementation eligibility only. B4 is not runtime
implementation. It leaves the repository at eleven current operations, and a
later implementation still requires separate explicit approval.

## 23. Approved and unapproved boundaries

| Approved by B4 authority | Not approved by B4 |
| --- | --- |
| Eligibility for one later separately approved identity-only implementation slice. | Runtime implementation in B4. |
| Route B with one explicit IGDB adapter behind a provider-neutral operation. | Adapter registry, plugin discovery, generic connector framework, or multiple providers. |
| Model D request-scoped token lifecycle and uncertainty latch. | Token reuse, refresh-token state, startup/hourly validation jobs, or background cleanup. |
| Backend-only `GMI_IGDB_CLIENT_ID` and `GMI_IGDB_CLIENT_SECRET` contract. | Credential creation, registration, setup UI, browser credentials, or repository secrets. |
| One explicit user action, one token, one validation, one IGDB query, one revoke. | Retry, redirects, pagination, multi-query, fallback, catalogue, index, or cache. |
| Manual Intake `Game identity` owner and mandatory local confirmation. | Fifth React mode, Custom Analysis integration, typeahead, or auto-confirmation. |
| Volatile response-local candidates, attribution, and deterministic ordering. | Identity persistence, raw-response retention, Project Records, C1, D1, or exports. |
| Future operation path `POST /api/game-identities/resolve`. | Confirmation endpoint or any other backend/API expansion. |
| Frozen synthetic offline tests and later real/human checkpoint. | Live IGDB/Twitch calls during automated verification. |
| Current manual AppID, exact IGDB ID, manual selection, and Manual Intake fallbacks. | Silent Steam HTML, Steam News, search-engine, LLM, or other-provider fallback. |

B4 grants no source acquisition, accepted evidence, analysis, OpenAI/provider,
analyzer, public schema, report/export, persistence, privacy/retention,
commercial/deployment, multi-user, tag, or Release authority.

## 24. Recommendation invalidation conditions

B4 approval is invalid and requires a new review if any of the following occurs:

```text
official IGDB/Twitch terms materially change
commercial or monetized use begins
paid hosted SaaS
multi-user/deployed product
identity persistence is proposed
raw IGDB response retention is proposed
token reuse is proposed
background validation becomes necessary
strict revoke-before-publish cannot be guaranteed
active-token risk cannot remain bounded
attribution cannot be satisfied
second query or pagination is required
catalogue/index/cache is proposed
multi-provider aggregation is proposed
generic connector framework is proposed
accepted-evidence or source-acquisition scope is proposed
public schema/provider/analyzer scope changes
IGDB game type/status schema materially changes
repository authority materially changes before implementation
```

## 25. Repository formalization and next action

B4 is complete as repository authority only after this canonical document and
its linked Handoff, B0, B2, source-intake index, architecture, and milestone
history updates are committed, fast-forward merged, pushed, status-corrected,
pushed again, and read back from GitHub `main`.

The material implementation SHA is intentionally **pending until the first push**
to avoid a recursive self-reference. The compact post-push correction records
the actual material SHA and delivery facts without changing the B4 contract.

After formalization, runtime remains unimplemented. The exact next action is:

> Prepare a separately approved Codex implementation prompt for the exact bounded
> IGDB identity-only resolver slice, without creating credentials or making live
> IGDB/Twitch calls during automated verification.

B4 does not execute that action.

## 26. Phase 6C-C1 implementation follow-through

Phase 6C-C1 is the later, separately approved implementation of B4's exact
identity-only slice. It adds the sole twelfth operation, provider-neutral
`IdentityResolverService`, one `IgdbIdentityAdapter`, fixed bounded Twitch/IGDB
transport, Model D cleanup-before-publish, the one-active-lookup guard and
uncertainty latch, strict candidate projection, and the volatile Manual Intake
confirmation surface. Backend-only credentials remain optional; missing values
disable only this operation.

The implementation re-read the current official field reference and corrected the
sole frozen release-status allowlist field to `release_dates.status.name`. That
name is now frozen in this canonical allowlist, adapter query, and regression
tests. No other frozen field or B4 boundary changes.

C1 creates no source acquisition, accepted evidence, analysis, report/export,
public schema, provider/analyzer, C1 draft, Project Records, D1, identity
persistence, raw-response retention, fallback, registry, catalogue, index, cache,
background job, or additional operation. Automated verification uses only fully
synthetic fixtures and fake transports. It creates no credential, token, validate,
revoke, or live IGDB request and therefore does not establish real IGDB search
quality, field completeness, latency, or revoke reliability.

## 27. Legal-advice limitation

This document records a bounded product, architecture, authentication, secret,
and repository-authority decision based on current official documentation and a
sanitized user-provided transcription of a written IGDB response. It is not
legal advice, does not independently authenticate the correspondence, and does
not authorize use outside the exact recorded scope. Terms, provider schema,
commercial direction, deployment, persistence, or token-lifecycle changes
continue to require fresh review.

## 28. Phase 6D-D0 real-data checkpoint protocol relationship

[Phase 6D-D0 — Bounded IGDB Real-Data Product Checkpoint Protocol
Planning](igdb_real_data_product_checkpoint_protocol_planning.md) is the later
post-C1 planning authority for the real-provider question that B4 and C1 left
unproven. C1 is implemented and closed as the sole twelfth operation; D0 neither
reopens B4's historical eleven-operation baseline nor rewrites B4's original
future-implementation approval wording.

D0 selects **Outcome 1 — Approve a Separately Gated Future Checkpoint-Execution
Slice** at **moderate-high** confidence. It freezes a 48-name plus 12-exact-ID
design, a preselected 12-case operator subset, one external manifest/hash,
maximum 60 product operations and 240 upstream calls, user-controlled backend-
only credential governance, projected-metrics-only retention, and Pass / Mixed /
Fail / Hold / Invalid rules. This is checkpoint-protocol eligibility only.

At D0 delivery, proposed **Phase 6D-D1 — Bounded IGDB Real-Data Product
Checkpoint Execution** remained future, separately approval-gated, and
unexecuted. D0 created no app, credential, token, live request, real-data result,
runtime, endpoint, source, evidence, analysis, persistence, schema, provider/
analyzer, fallback, second provider, UX, tag, or Release change. Model D's
request-scoped token-session classification retained residual official-
interpretation uncertainty, and D0 did not state that Twitch expressly requires
immediate validation of every new request-scoped token.

## 29. Phase 6C-C1.1 Nullable-Scopes Compatibility Hardening

Phase 6C-C1.1 is the later, separately approved compatibility hardening of C1's
existing Twitch app-token validation parser. The first bounded live diagnostic
remains historical **Result D — Invalid**; it did not establish a D1 product
checkpoint result. A later separately authorized live-safe diagnostic isolated
only the sanitized fact that the required `scopes` field was present with JSON
`null`. This record does not characterize that shape as a Twitch bug or a
violation of provider documentation.

The corrected parser accepts `scopes: null` only at the app-token validation
boundary and normalizes it to an empty internal scope collection. Existing empty
and bounded-string-array cases remain accepted under the same 32-item, 128-scalar,
512-byte, and unsafe-character checks. Missing scopes, wrong types, non-string
items, excess items, unsafe/out-of-bound strings, unknown keys, client mismatch,
invalid expiry, non-null `login`/`user_id`, non-object payloads, MIME/UTF-8/JSON
failures, and the unchanged 8 KiB response cap remain fail-closed.

C1.1 changed no token parser, transport request, endpoint, method, header, form
body, timeout, byte cap, Model D order, cleanup-before-publish behavior, latch,
API envelope, operation count, schema, provider, analyzer, evidence, storage,
privacy, or retention contract. Implementation and regression verification were
fully synthetic and offline, made zero Twitch/IGDB calls, and accessed no
credentials. At C1.1 delivery, D1 had not been rerun and remained on Hold. The
then-next eligible action was a separately approved validation-only live
acceptance with at most one token, one validate, one revoke, zero IGDB calls, and
safe projection, followed by a new web review before any D1 reapproval discussion.

## 30. Post-B4 D1 relationship

The C1.1-time state above remains historical. Phase 6D-D1 was later separately
approved and executed. Its canonical [result authority](../../history/records/acceptance/igdb_real_data_product_checkpoint_result.md)
records **Valid Fail — quality thresholds failed** and the evidence label
**single-operator real-data product-proxy evidence**. The valid result is distinct
from the prior D1 Hold and the first bounded live diagnostic's historical Invalid
classification.

The completed checkpoint does not support C1 as the primary game-name-first
happy-path foundation. C1 remains shipped as an experimental or optional bounded
helper, with exact IGDB ID, known Steam AppID, explicit manual selection, and
Manual Intake retained as user-controlled fallback and analyst-override paths.
Outcome 2 is **Decompose before remediation**. Ranking and operator-UX changes,
broad query expansion, second query, pagination, automatic fallback, provider
replacement or aggregation, remediation implementation, and D1 rerun remain
held. At that time, a separately approved minimal diagnostic was the only
next eligible review.

This later result changes no B4 authentication, secret-lifecycle, no-store,
operation-count, schema, provider/analyzer, evidence, privacy, retention, tag, or
Release contract. B4's original planning facts remain historically correct for
that delivery time.

## 31. Phase 6C-C1.4 nested-collection compatibility follow-through

Phase 6C-C1.4 is a later post-D1, diagnostic-driven hardening of the shipped C1
adapter. It does not change B4's original Outcome 1 decision or retroactively
alter the approval facts above. R1 and R2 isolated two compatibility paths; they
were not a D1 rerun and do not supersede D1's Valid Fail.

C1.4 treats `game_localizations.name` as optional expansion metadata only when
the key is absent. A present `name`, optional positive `id`, and optional nested
`region` remain strictly validated, and an empty or otherwise safeless row still
fails closed. It also separates the bounded raw `release_dates` receive ceiling
of 32 from the unchanged public projection maximum of 12, validating every
received row before bounding the public tuple.

No query field, search syntax, query count, candidate limit, ranking rule, public
model, endpoint, schema, transport request, Model D lifecycle, operation count,
provider, analyzer, evidence, privacy, or retention contract expands. Automated
proof is synthetic and fake-transport only, with zero credential access and zero
Twitch or IGDB calls. At C1.4 delivery, two-case post-hardening live acceptance
remained a separate approval gate, and a full D1 rerun remained unapproved. The
later D1.2 acceptance is recorded below.

## 32. Phase 6D-D1.2 bounded live-acceptance follow-through

B4's historical **Outcome 1 — Approve a Bounded Future Implementation Slice**
remains unchanged. C1, D1, R1/R2, C1.4, and D1.2 remain distinct authorities:
C1 shipped the bounded volatile resolver; D1 closed as **Valid Fail — quality
thresholds failed**; R1/R2 diagnosed two compatibility paths; C1.4 repaired only
those paths; and D1.2 separately accepted both shipped corrections for the exact
two frozen shapes.

The fresh D1.2 attempt completed exactly two product operations in `exact-01`,
then `name-21` order. Model D cleanup-before-publication completed for both. The
ledger was exactly two token, two validate, two Games, and two revoke calls,
eight upstream calls total, with zero retry, redirect, pagination, fallback,
second query, concurrency, additional case, uncertainty latch, or protocol
deviation. `exact-01` published one intended correct candidate with 12 public
release rows; `name-21` published five candidates with the intended identity
present.

This bounded acceptance does not generalize to every IGDB schema shape or to
real-search quality. Identity remains volatile, confirmation-required, no-store,
and non-evidence. No operation, method/path endpoint, model, query, provider,
analyzer, accepted-evidence boundary, persistence path, public schema, privacy,
or retention contract changed. The local FastAPI wrapper remains exactly twelve
method/path operations and the identity resolver remains the sole twelfth.

The Model D interpretation uncertainty also remains: immediate validation is the
project's conservative request-scoped contract. Official Twitch documentation
does not expressly classify every one-shot request-scoped app token as inside or
outside a maintained OAuth session. D1.2 does not turn that uncertainty into a
new blocker or a broader authorization.

After D1.2, taxonomy, released-status completeness or normalization, broader
search coverage, remaining-failure diagnostics, ranking, operator UX, query-
field expansion, second query, pagination, retry, automatic fallback, provider
replacement or aggregation, a full D1 rerun, and C1 primary-role restoration
remained separately gated. C1 remained an experimental or optional bounded
helper rather than the primary game-name-first happy path.

## 33. Phase 6D-D1.3 taxonomy-contract follow-through

B4's historical **Outcome 1 — Approve a Bounded Future Implementation Slice**
remains unchanged. Its original provider-taxonomy mapping wording is historical
approval input and must not be rewritten as if B4 already knew the later D1
result.

The later D1 evidence showed that provider `Main Game` and generic `Game` cannot
independently support product-facing `main/base game`: all seven successfully
projected unknown-allowed cases silently became base, and any one such conversion
was sufficient for D1 Fail. D1.3 became the later authority for a prospective
taxonomy hardening and selected **Alternative B+ — Conservative product-semantic
unknown with explicit provider-conflict ambiguity notes** at **moderate-high**
confidence.

Under that D1.3 contract, provider-native `game_type` is an input signal rather
than final product-semantic authority. C1 has no independent, explicit,
separately approved positive base-game assertion, so there is no valid automatic
positive `main/base game` path. Missing, null, generic, unrecognized,
unsupported, unverified-main, provider-conflict, and insufficient metadata must
remain `unknown` with deterministic safe reasons. Parent/version relations may
veto base but may not guess a precise child class. Taxonomy-unknown candidates
remain available, confirmation remains identity-only, name and exact-ID
projection must remain semantically equal, and unrelated ranking must remain
unchanged or receive a separate decision.

D1.3 itself was documentation authority only. At its publication, the mapper,
tests, endpoint, query, operation count, public candidate model and response
shape, schema `3c.3`, provider, analyzer, accepted-evidence, report/export,
persistence, privacy, retention, and Model D token → validate → one Games query
→ revoke lifecycle remained unchanged. The local API remained exactly twelve
method/path operations with the identity resolver as the sole twelfth operation.
No credential was accessed and no Twitch or IGDB call occurred.

## 34. Phase 6D-D1.4 bounded taxonomy implementation follow-through

D1.4 is the later separately approved implementation of that projection
contract. Backend taxonomy publication now maps provider `Main Game`, generic
`Game`, missing/null/unrecognized/unsupported types, and Main Game with version
or parent conflict to `unknown` with fixed bounded notes; no current IGDB input
automatically publishes `main/base game`. A private provider-native rank preserves
the frozen order and is discarded before publication. React local reranking
matches only exact owned main/game/conflict notes for private ordering and
preserves backend `ambiguity_notes` exactly while recomputing local match reasons
and revision IDs.

D1.4 does not change B4's authentication interpretation or Model D. It adds no
query field, second query, retry, pagination, automatic fallback, endpoint,
operation, provider, public field, schema, evidence, analyzer, report/export, or
persistence path. The API remains exactly twelve operations with identity as the
sole twelfth; automated and browser verification used only synthetic/fake
transport, accessed no credentials, and made no live Twitch or IGDB call.

D1 remains **Valid Fail — quality thresholds failed**, D1.2 remains **Result A —
Both compatibility corrections accepted**, and C1 remains an experimental or
optional bounded helper rather than the primary game-name-first happy path. No D1
rerun or primary-role restoration is approved. The next eligible action is only
a separately approved bounded post-hardening checkpoint decision.
