# Phase 6D-D0 — Bounded IGDB Real-Data Product Checkpoint Protocol Planning

## 1. Purpose, status, outcome, and confidence

Phase 6D-D0 is the canonical subject authority for a `docs-only / planning-only /
product-checkpoint-protocol-only / credential-governance-only / live-call-
governance-only / evaluation-and-result-taxonomy-only / retention-and-cleanup-
policy-only / no-runtime / no-live-call` slice.

**Outcome: Outcome 1 — Approve a Separately Gated Future Checkpoint-Execution
Slice.**

**Confidence: moderate-high.**

C1 is implemented and closed. Its synthetic fixtures and fake transports prove a
deterministic contract, but they do not establish real IGDB provider quality,
field completeness, latency, cleanup reliability, or bounded operator usefulness.
D0 therefore makes one future execution slice eligible for separate approval:
**proposed Phase 6D-D1 — Bounded IGDB Real-Data Product Checkpoint Execution**.
D1 remains unapproved, unexecuted, and subject to a new authority review and an
explicit user authorization.

D0 creates no runtime, credential, application registration, token, manifest,
real-data case, live request, result, persistence, provider, endpoint, source,
evidence, analysis, or user-interface behavior.

## 2. Authority baseline

D0 was prepared from GitHub pushed `main` at
`8e7f37c4ff29c32955002cba42b30b61b01fe345` (`docs: record Phase 6C-C1
push status`), whose sole parent is the C1 material commit
`c18f5573685ff0c05b463790a672e3976f41f26e` (`feat: add bounded IGDB
identity resolver`). C1 has sole parent
`7510e5467656f11d30ba0588bfef59f68acf669a` and exact tree
`ba80bebc82b118f360a6f4059fae87c23522caaf`.

The linked strategic and runtime-approval authorities are:

- [Phase 6B-B0 — Game-Name-First Product North Star and Autonomous Research
  Boundary Planning](../product/game_name_first_product_north_star_autonomous_research_boundary_planning.md),
  whose material authority is
  `7b575e12bfdac4e8d11a0f96d6b000931c6d08a9`;
- [Phase 6B-B4 — IGDB Identity-Only Resolver Runtime Approval Authority
  Formalization](igdb_identity_only_resolver_runtime_approval_planning.md),
  whose material authority is
  `61dd0fc62f3c55f9be93e47caa83fb5092fc9e24`; and
- C1, which is the separately approved implementation follow-through from B4.

The fixed Release authority remains unchanged:

- annotated tag: `v0.8-evidence-to-decision`;
- annotated-tag object: `a31416ecc23af36a00400ca8157bc08d4630fc52`;
- peeled target: `e9479b22df34756aa5e90702290fbe61b3efd5bb`.

Current stable product facts remain unchanged:

- the local FastAPI surface has exactly twelve method/path operations;
- `POST /api/game-identities/resolve` is the sole twelfth operation;
- public Markdown/JSON schema remains `3c.3`;
- deterministic mock remains the default provider;
- optional OpenAI remains limited to competitor-summary generation;
- analyzers remain deterministic and provider-independent;
- accepted evidence remains normalized current-run `cmp-*` / `fb-*` records;
- A1 remains the sole source-acquisition request;
- C1 remains the sole second fixed external path and is identity-only;
- identity remains volatile, no-store, non-evidence, non-persistent, and excluded
  from Custom, Project Records, D1 decision continuity, analysis, reports,
  exports, and decision briefs; and
- raw inputs and full generated reports remain outside retention.

D0 changes none of those facts.

## 3. Research date and official sources

Official documentation was re-reviewed on **2026-07-28**. The reviewed official
sources were:

### IGDB

- [IGDB API documentation and Getting Started](https://api-docs.igdb.com/),
  including authentication, requests/APICalypse, rate limits, examples, Games,
  search, exact-ID filters, fields, `game_type`, `game_status`, `version_parent`,
  `parent_game`, `release_dates.status.name`, deprecated fields, Partnership,
  FAQ, attribution, and storage wording.

### Twitch

- [Authentication overview](https://dev.twitch.tv/docs/authentication/);
- [Registering Your App](https://dev.twitch.tv/docs/authentication/register-app/);
- [Getting OAuth Access Tokens](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/),
  including the client-credentials grant and app-token response;
- [Validating Tokens](https://dev.twitch.tv/docs/authentication/validate-tokens/);
- [Revoking Access Tokens](https://dev.twitch.tv/docs/authentication/revoke-tokens/);
  and
- [Twitch Developer Services Agreement and its current Schedules](https://legal.twitch.com/en/legal/developer-agreement/),
  including credential protection, token/session obligations, rate limits,
  storage, Research wording, suspension, revocation, and termination.

The review found no material official-authority contradiction with C1 or this
protocol. IGDB still documents a four-request-per-second limit; D1's one-at-a-
time and one-operation-start-per-second protocol is intentionally stricter.
Twitch requires validation for third-party apps that maintain an OAuth session,
but the official wording does not expressly classify every newly issued,
request-scoped app token as such a session or explicitly mandate immediate
validation of every new token. Model D's request-scoped lifecycle therefore
retains residual interpretation uncertainty. D0 does not remove that uncertainty
or present C1's immediate validation as an express Twitch rule.

D0 made zero token, validate, revoke, or IGDB Games calls; performed zero Twitch
application registrations; and created or used zero credentials, apps, or
tokens. This planning document is not legal advice. Any material change to
official terms, schema, authentication, rate limits, attribution, storage, or
commercial scope invalidates D1 execution eligibility until re-review.

## 4. Exact product question

The frozen checkpoint question is:

> Does real IGDB identity resolution place the intended game within a small,
> inspectable candidate set often enough, with enough disambiguating metadata and
> acceptable bounded operational reliability, to justify retaining C1 as a
> game-name-first identity step?

This checkpoint does not answer:

- source relevance or source quality;
- accepted-evidence quality;
- analysis or recommendation quality;
- product-market fit;
- general research-time savings;
- five-user usability validation; or
- downstream autonomous-research value.

## 5. Evidence classification

A future valid D1 result must be labeled exactly:

> single-operator real-data product-proxy evidence

It must not be described as human-user validation, analyst-productivity proof,
causal time-saving proof, product-market fit, a representative market study, or
production-reliability proof.

B4's later human gate remains separate: at least five primary users, each
performing at least three tasks. D1 neither includes nor closes that gate.

## 6. Credential governance

D0 facts are fixed:

| Item | D0 count |
| --- | ---: |
| Credentials created | 0 |
| Credentials used | 0 |
| Live calls | 0 |

A future D1 is eligible to use credentials only after separate approval and only
under all of these conditions:

- one dedicated Twitch application owned and controlled by the user;
- local, single-user, non-commercial, portfolio/evaluation-only scope;
- backend-only `GMI_IGDB_CLIENT_ID`;
- backend-only `GMI_IGDB_CLIENT_SECRET`;
- the user configures credentials outside chat and outside the repository;
- a coding agent may confirm only whether required values are configured or
  blank, without reading, printing, copying, or exposing the secret value;
- no credential may enter a command transcript, log, screenshot, report, Git
  object, checkpoint artifact, or Codex output;
- the user must never be asked to paste a secret into chat;
- no credential UI may be added;
- C1's existing secret contract may not be modified; and
- application creation, rotation, revocation, and provider-console cleanup remain
  user actions that require their own explicit authorization.

D0 does not authorize application creation, OAuth, credential creation,
credential configuration, or credential inspection.

## 7. Frozen pre-run manifest contract

D0 defines but does not create a real-data manifest. Before any future D1 live
call, D1 must create one repository-external UTF-8-without-BOM/LF manifest under
the execution-only approval. Its contract version is
`igdb_real_data_checkpoint_v1` and it must contain at least:

- `checkpoint_contract`;
- `manifest_id`;
- `created_at_utc`;
- `authority_main_sha`;
- `c1_implementation_sha`;
- `official_research_date`;
- `case_id`;
- `family`;
- `mode`;
- exact input name or exact IGDB ID, according to mode;
- intended IGDB ID;
- expected taxonomy classification;
- expected-known or unknown-allowed classification;
- optional bounded hints; and
- operator-subset flag.

The procedure is frozen:

1. Complete the full 48-name plus 12-exact-ID case definitions and preselect the
   12 operator cases before the first live call.
2. Close the manifest to edits.
3. Compute its SHA-256.
4. Record the hash, contract version, and case counts in the repository-external
   result authority.
5. Execute only against that exact byte sequence and runtime authority.

After execution begins, no case name, ID, family, expected classification, hint,
or operator flag may change. Any post-hoc change makes the checkpoint Invalid.
An unverifiable hash also makes it Invalid. The manifest remains repository-
external by default. D0 creates no title list, IGDB-ID list, or real manifest.

## 8. Evaluation set

### Name-mode cases: exactly 48

| Family | Count |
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
| **Total** | **48** |

### Exact-ID anchors: exactly 12

- Freeze one anchor from each family before execution.
- Execute exactly twelve exact-ID product operations.
- Permit no name fallback.
- Accept at most one returned candidate.
- Require explicit local confirmation even for a correct exact-ID response.

### Operator subset: exactly 12

- Preselect twelve ambiguity-focused name-mode cases before execution, one from
  each family.
- Reuse the already collected name-mode response.
- Make zero additional network requests.
- Record confirmation burden and fallback need using only allowed projected
  metrics.
- Do not present the subset as a five-user study.

## 9. Call budget and pacing

D1's maximum product-operation budget is:

| Mode | Maximum operations |
| --- | ---: |
| Name mode | 48 |
| Exact-ID mode | 12 |
| **Total** | **60** |

Each unchanged C1 product operation has these maxima:

| Upstream stage | Maximum per product operation | Checkpoint hard maximum |
| --- | ---: | ---: |
| Token calls | 1 | 60 |
| Validate calls | 1 | 60 |
| IGDB Games queries | 1 | 60 |
| Revoke calls | 1 | 60 |
| **All upstream calls** | **4** | **240** |

Execution rules are fixed:

- one backend process;
- one active product operation at a time;
- sequential execution only;
- no concurrency;
- no retry;
- no redirect;
- no pagination;
- no second query;
- no automatic fallback;
- no process restart to continue after an uncertainty latch;
- at least one second between product-operation start times;
- no operation after the first authentication-uncertainty or cleanup-uncertainty
  latch;
- no additional source or analysis request; and
- any material official rate-limit change invalidates execution eligibility until
  re-review.

## 10. Current-runtime freeze

D1 must freeze and verify one exact C1 runtime authority before execution. After
the first live call, it may not modify:

- backend or frontend code;
- tests or configuration;
- query fields or ranking;
- timeouts or response caps;
- error mapping;
- credential lifecycle;
- attribution; or
- UI behavior.

Any code or configuration change makes the run Invalid and requires a newly
approved execution baseline. D0 does not approve telemetry, logging, endpoint,
fixture, cache, manifest utility, or checkpoint code for measurement convenience.

## 11. Allowed retained metrics

D1 may retain only projected fields needed to audit the protocol. The allowlist
is:

- `case_id`;
- `mode`;
- terminal outcome category;
- candidate count;
- intended-identity rank;
- top-1, top-3, and top-5 booleans;
- exact-ID-correct boolean;
- exact-ID-multi-result boolean;
- no-match boolean;
- attribution-present boolean;
- explicit-confirmation-required boolean;
- entity-class outcome;
- entity-status outcome;
- unexpected-unknown boolean;
- disambiguating-metadata-group presence;
- end-to-end elapsed milliseconds;
- safe error category;
- operation-completed boolean;
- cleanup-confirmed-before-publish boolean;
- uncertainty-latch boolean;
- operator cards inspected;
- operator correction count;
- operator confirmation time;
- operator final correctness;
- manual identity fallback required;
- known Steam AppID fallback required; and
- protocol-deviation flag.

The six fixed disambiguating metadata groups are:

1. canonical, alternative, or localized title;
2. entity class, status, version, or parent;
3. developer or publisher;
4. platforms;
5. release context; and
6. external IDs.

For a name case, a group counts as present only on the intended candidate in the
bounded returned set. If the intended candidate is absent, that case scores zero
groups. “At least two groups present” is calculated from this fixed grouping and
no post-hoc grouping may be introduced.

## 12. Prohibited retention

D1 must not retain:

- Client Secret, token, or any credential value;
- raw request body, response body, or response headers;
- token, validate, or revoke response;
- IGDB query body;
- a complete candidate object;
- a non-intended candidate title;
- alias or localization text;
- developer or publisher text;
- source URL;
- arbitrary provider prose;
- browser HAR or DevTools raw payload;
- packet capture;
- a screenshot containing real provider candidate data;
- a screen recording containing credentials or candidate details;
- full console or server logs containing provider data;
- complete per-case response JSON;
- browser storage containing identity state; or
- a repository-committed real-data manifest in D0.

Current C1 request-local processing and discard behavior remains authoritative.
D1 retention approval does not widen runtime retention.

## 13. Result-artifact policy

D1 may generate these repository-external artifacts only:

- the frozen manifest;
- per-case projected metrics;
- a projected-metrics-only operator worksheet; and
- a cleanup checklist.

Only a later, separately approved closure/docs slice may write the following safe
summary to the repository:

- manifest SHA-256;
- protocol version;
- case counts;
- aggregate metrics;
- final outcome;
- limitations;
- safe call totals;
- safe error-category totals;
- no-raw-retention audit; and
- no-secret audit.

Per-case titles, intended IGDB IDs, candidate IDs, candidate titles, or candidate
text must not be committed to the public repository by default.

## 14. Metric definitions

D1 must calculate at least:

1. name top-1 recall;
2. name top-3 recall;
3. name top-5 recall;
4. exact-ID completion;
5. exact-ID requested-ID correctness;
6. candidate attribution completeness;
7. explicit-confirmation coverage;
8. two-or-more disambiguating-metadata-group completeness;
9. unexpected taxonomy-unknown rate;
10. silent unknown-to-base conversion count;
11. operational completion;
12. median latency;
13. p95 latency;
14. safe no-match count;
15. safe provider/error-category counts;
16. uncertainty-latch count;
17. operator final correctness;
18. candidate cards inspected;
19. confirmation time;
20. correction count;
21. manual identity fallback count;
22. known-AppID fallback count;
23. protocol deviations; and
24. retained-data audit result.

The fixed denominators and calculations are:

- name recall uses all 48 frozen name cases; failed and held cases are not
  removed from the denominator;
- exact-ID metrics use all 12 frozen exact-ID cases;
- operational completion uses all 60 product operations;
- unexpected-unknown rate uses only manifest cases marked expected-known;
- unknown-allowed cases remain reported but are excluded from that rate;
- latency uses completed product operations and the repository-external worksheet
  must record the completion count used;
- p95 uses the nearest-rank method over completed-operation elapsed values;
- operator metrics use all 12 preselected operator cases; and
- a product operation is complete only when C1 reaches a safe terminal response
  and any acquired token has cleanup confirmed before publication.

Top-1 must be reported but is not an independent Pass hard threshold. That avoids
creating an unvalidated top-1 gate before real evidence exists.

## 15. Result taxonomy

The only valid terminal labels are **Pass**, **Mixed**, **Fail**, **Hold**, and
**Invalid**. HTTP 200, attractive UI, or synthetic-fixture success is not a
product outcome.

Precedence is deterministic:

1. Any Invalid condition yields Invalid and no provider-quality conclusion.
2. Otherwise, any Hold condition yields Hold and no provider-quality conclusion.
3. Otherwise, any Fail condition yields Fail.
4. Otherwise, every Pass condition must hold to yield Pass.
5. Any valid, safety-clean run between Pass and Fail yields Mixed.

### Pass

All safety conditions must equal zero:

- silent auto-confirm;
- missing attribution;
- silent unknown-to-base conversion;
- unconfirmed cleanup;
- uncertainty latch;
- raw-response retention;
- secret or token leakage;
- call-budget violation; and
- protocol deviation.

All performance conditions must also hold:

- name top-5 at least 46 of 48;
- name top-3 at least 43 of 48;
- exact-ID completed 12 of 12;
- exact-ID requested-ID correct 12 of 12;
- exact-ID multi-result zero;
- at least two disambiguating groups present in at least 39 of 48 name cases;
- unexpected unknown at most 10% of expected-known cases;
- operational completion at least 58 of 60;
- median latency at most 10 seconds;
- p95 latency at most 20 seconds;
- operator final correctness at least 11 of 12;
- median candidate cards inspected at most 2;
- median operator confirmation time at most 60 seconds; and
- manual external identity fallback required in at most 2 of 12 operator cases.

Pass means only that C1 is worth retaining and taking into a later, independent
product decision. It does not approve plan preview, source acquisition,
persistence, second-provider work, or downstream handoff.

### Mixed

Mixed is allowed only when all safety, cleanup, secret, retention, budget, and
protocol conditions are satisfied, no Hold or Fail condition applies, and at
least one Pass condition is missed. Typical Mixed ranges include:

- name top-5 from 42 through 45 of 48;
- operational completion from 54 through 57 of 60;
- two-group completeness from 29 through 38 of 48;
- unexpected unknown above 10% and at most 20%;
- operator final correctness from 9 through 10 of 12;
- manual external fallback in 3 through 4 of 12 operator cases; or
- latency above the Pass thresholds but with median at most 20 seconds and p95 at
  most 30 seconds.

A miss on a Pass-only measure without an independent Fail boundary, including
name top-3, cards inspected, or confirmation time, is Mixed when every safety
condition holds and no Fail/Hold/Invalid condition applies.

Mixed means C1 may remain an optional bounded helper. It approves no downstream
integration or second provider. Only concrete, reproducible friction may support
a later targeted UX slice.

### Fail

Any one of these conditions is sufficient for Fail:

- name top-5 at most 41 of 48;
- an exact-ID response returns the wrong ID;
- an exact-ID response returns multiple candidates;
- exact-ID completed below 12 of 12 for a reason that is not a Hold-class
  authority, credential, provider-availability, or cleanup blocker;
- operational completion at most 53 of 60;
- two-group completeness at most 28 of 48;
- unexpected unknown above 20%;
- operator final correctness at most 8 of 12;
- any silent auto-confirm;
- any missing required attribution; or
- any silent unknown-to-base conversion.

Fail means C1 must not be treated as the primary game-name-first happy-path
foundation. Exact ID, known AppID, manual selection, and Manual Intake remain
fallbacks. Any provider feasibility or replacement decision requires a new
slice; automatic fallback or aggregation may not be smuggled in as a repair.

### Hold

Any one of these conditions yields Hold without a provider-quality conclusion:

- D1 has not been separately approved;
- user-controlled credentials are unavailable;
- official terms, schema, rate-limit, attribution, or storage authority materially
  changed;
- the Twitch application is suspended or revoked;
- token issuance becomes uncertain;
- revoke or cleanup cannot be clearly confirmed;
- an uncertainty latch activates;
- rate limiting or provider outage prevents protocol completion;
- commercial, hosted, multi-user, or monetized scope appears;
- attribution cannot be satisfied; or
- the provider requires token reuse, background validation, or broader storage.

After Hold, restarting the backend may not continue the same checkpoint or be
used to claim validity.

### Invalid

Any one of these conditions yields Invalid:

- the manifest was not frozen before the first live call;
- the manifest hash cannot be verified;
- the manifest changes during execution;
- runtime or configuration changes during execution;
- retry, a second query, pagination, or automatic fallback occurs;
- the call budget is exceeded;
- an unapproved endpoint or source is called;
- a raw provider response, secret, or token is retained;
- the actual runtime baseline differs from the frozen baseline;
- result metrics cannot be audited;
- a live call occurs before D1 approval;
- operator cases are selected after results are seen;
- failed or held cases are removed from a denominator; or
- an execution artifact does not match the protocol version.

Invalid produces no Pass, Mixed, or Fail conclusion. Re-execution requires a new
explicit authorization.

## 16. Operator protocol

The operator subset must:

- be frozen before execution;
- use the unchanged current C1 UI;
- avoid raw network payloads;
- record cards inspected;
- record first confirmation, any correction, and final correctness;
- record confirmation elapsed time;
- record manual identity-lookup need;
- record known Steam AppID fallback need;
- retain only allowed projected metrics;
- make no causal productivity claim;
- never call coding-agent operation human-user evidence; and
- never call twelve tasks five-user validation.

## 17. Stop conditions

D1 must stop immediately at the first:

- authentication or cleanup uncertainty latch;
- unconfirmed cleanup;
- secret or token leakage;
- raw-response retention;
- code or configuration change;
- call-budget breach;
- terms, schema, attribution, storage, or rate-limit contradiction;
- unapproved redirect, retry, pagination, second query, or fallback;
- repository-baseline movement;
- manifest mismatch;
- unexpected persistence;
- arbitrary provider-URL use; or
- source acquisition or analysis handoff.

No additional operation may begin after a stop condition.

## 18. Cleanup contract

After completion or interruption, D1 must:

- stop local backend and frontend test processes;
- remove temporary safe metric artifacts not explicitly retained;
- delete any unexpectedly produced raw logs;
- confirm Git status contains no credential, manifest, provider data, or runtime
  diff;
- confirm no `.env` file was committed;
- confirm browser storage contains no identity state;
- confirm no retained screenshot or recording contains real candidates or
  credentials;
- record actual safe call totals;
- record whether every published response followed cleanup-before-publish;
- record latch status;
- preserve user-owned credential values outside Codex output;
- never claim process restart proves an uncertain upstream token was revoked; and
- leave provider-console application and credential cleanup to the user under a
  separate action.

A failed cleanup audit yields Hold or Invalid according to the taxonomy above; it
must never be omitted from the result.

## 19. Human gate

D1 is single-operator real-data product-proxy evidence. It cannot close B4's
later human gate. Five primary users performing at least three tasks each remains
a later, separately approved checkpoint. Codex-operated Chrome is not a human
study, and D1 supports no general time-saving claim.

## 20. Approved and unapproved boundary

| Approved by D0 | Not approved by D0 |
| --- | --- |
| Future eligibility for one separately approved D1 execution | D1 execution |
| Exact 48-name plus 12-exact-ID evaluation design | Credential creation or application registration |
| Exact 12-case operator subset | OAuth or live calls |
| Maximum 60 product operations and 240 upstream calls | Runtime, test, configuration, or browser execution in D0 |
| User-controlled backend-only credential model | Checkpoint telemetry, logging, endpoint, fixture, cache, or code |
| External manifest and SHA-256 contract | Identity persistence |
| Projected-metrics-only retention | Source acquisition or Custom handoff |
| Pass/Mixed/Fail/Hold/Invalid thresholds | Project Records, D1 decision-continuity, or C1 runtime changes |
| Cleanup, stop, and invalidation rules | Analysis, evidence, report, export, or schema change |
| Single-operator evidence classification | Second provider, automatic fallback, or provider aggregation |
| Later five-user gate remains separate | UX hardening or five-user study |
| No tag or Release impact | Commercial, hosted, deployed, or multi-user use |

D0 also approves no adjacent capability and changes no existing contract.

## 21. Exact next action

After D0 is successfully pushed, the only eligible next action is:

> Prepare a separately approved Phase 6D-D1 checkpoint-execution-only Codex
> prompt against the frozen D0 protocol.

D1 remains unapproved. D0 generates no D1 prompt file and makes no live call. A
later explicit authorization must separately approve credentials, application
lifecycle, live calls, repository-external execution artifacts, and cleanup
under D0.

## 22. Post-D0 C1.1 compatibility status

The historical next action above was superseded after the first bounded live
diagnostic ended as **Result D — Invalid** at app-token validation, before a
valid D1 checkpoint could begin. A later separately authorized live-safe
diagnostic isolated only the sanitized response-shape fact that the required
Twitch app-token validation `scopes` field was present with JSON `null`. Neither
diagnostic is a D1 rerun or provider-quality result, and this protocol does not
characterize the shape as a Twitch bug or documentation violation.

Phase 6C-C1.1 hardens only that existing validation boundary: `null` becomes an
empty internal scope collection, while arrays retain the same bounds and all
missing, wrong-type, unknown-key, authentication, MIME, UTF-8/JSON, and response-
size failures remain closed. Transport, Model D, operation count, schema,
providers/analyzers, evidence, persistence, privacy, and retention do not change;
implementation and automated tests make zero live calls and access no
credentials.

At C1.1 delivery, D1 had not been rerun and remained on Hold. The then-current
exact next action was a separately approved validation-only live acceptance with
at most one token, one validate, one revoke, zero IGDB calls, and safe projection,
followed by a new web review before any D1 reapproval discussion.

## 23. Phase 6D-D1 execution follow-through

The D0 and C1.1 statements above remain historically correct for their respective
delivery times. Phase 6D-D1 was later separately approved and executed against
this frozen protocol. The canonical [D1 result authority](../../history/records/acceptance/igdb_real_data_product_checkpoint_result.md)
records **Fail**, classified as **Valid Fail — quality thresholds failed**, with
the evidence label **single-operator real-data product-proxy evidence**.

The completed attempt is `phase6d-d1-20260729T041629346Z`. It completed 48 name
cases, 12 exact-ID cases, and the preselected 12-case operator subset: 60/60
product operations, 240 upstream calls, no retry, redirect, pagination, second
query, fallback, concurrency, protocol deviation, cleanup gap, retained raw
provider data, or retained credential or token value.

The Fail is independently triggered by Name Top-5 26/48, two-group completeness
26/48, unexpected unknown 23/27 (85.2%), operator final correctness 7/12, and
seven silent unknown-to-base conversions. Atomic projection availability accounts
for 23/60 safe errors. Among the 27 non-empty successful name responses, the
intended identity was present in 26 and ranked Top-5 in all 26. That conditional
result does not prove ranking is perfect or IGDB search is generally good.

Projection compatibility hardening is necessary but insufficient: changing all
19 current name safe errors into Top-5 successes would produce at most 45/48,
still below the 46/48 Pass threshold, while search coverage and taxonomy failures
would remain. The artifact denominator for unexpected unknown is 27 successfully
projected expected-known intended candidates. D0 wording can also be read as all
frozen expected-known cases; that ambiguity must be clarified prospectively but
does not change this Fail under the executed artifact contract.

The product decision follows D0's Fail semantics: C1 remains shipped, but it is
not supported as the primary game-name-first happy-path foundation. It may remain
an experimental or optional bounded helper. The remediation decision is
**Outcome 2 — Decompose before remediation**. Ranking and operator-UX changes,
broad query expansion, second query, pagination, automatic fallback, provider
replacement or aggregation, remediation implementation, and D1 rerun remain held.
At that time, only a separately approved minimal diagnostic was next eligible for
consideration. No runtime, operation, schema, provider/analyzer, evidence,
persistence, privacy, retention, tag, or Release contract changed through that
historical follow-through.

## 24. Post-D1.1 diagnostic and C1.4 relationship

The later R1 and R2 attempts are bounded diagnostic follow-ups to D1. They are
not a D1 rerun, do not add operations to the completed checkpoint ledger, and do
not alter D0's historical thresholds, denominators, Pass / Mixed / Fail / Hold /
Invalid rules, or the completed D1 **Valid Fail — quality thresholds failed**.
R1's overall result remains Hold even though its completed `exact-01` case-level
finding is valid; R2 records Result A for the separate `name-21` non-target
contamination path.

Phase 6C-C1.4 repairs only those diagnosed adapter defects. It raises the bounded
raw `release_dates` receive ceiling to 32 while preserving the public maximum of
12 and validating every received row before projection. It also permits a
strictly validated `game_localizations` reference whose optional `name` is
absent, while present fields, empty-row rejection, candidate-set atomicity, query
and ranking behavior, Model D, operation count, and public models remain frozen.

C1.4 performed only offline synthetic/fake-transport verification, accessed no
credentials, and made no Twitch or IGDB calls. At C1.4 delivery, a future
two-case post-hardening live acceptance for only `exact-01` and `name-21` still
required separate approval. It would not be a D1 rerun; a full D1 rerun and every
taxonomy, search, remaining-failure, or coverage change remained separately
gated. The later independently approved D1.2 result is recorded below.

## 25. Post-protocol D1, R1/R2, C1.4, and D1.2 relationship

The authorities remain distinct:

- D1 is the completed 60-case checkpoint under D0 and remains **Valid Fail —
  quality thresholds failed**;
- R1 and R2 are post-D1 diagnostic evidence for two compatibility paths, not a
  continuation or reopening of D1;
- C1.4 is bounded compatibility hardening for only those two diagnosed adapter
  defects; and
- D1.2 is a separate two-case post-hardening live acceptance of the shipped C1.4
  corrections.

D1.2 used only `exact-01` and `name-21` in that order. It did not reopen or add to
the D1 60-case ledger, recalculate any D1 metric, change a denominator, alter D0's
taxonomy or Pass / Mixed / Fail / Hold / Invalid rules, or authorize another D1
execution. The first D1.2 attempt,
`phase6d-d1-2-20260729T111213244Z`, remains historical **Invalid — Protocol
breach** and its observations and ledger were not reused. The independent fresh
attempt `phase6d-d1-2-fresh-20260729T115503773Z` closed as **Result A — Both
compatibility corrections accepted**.

That D1.2 Result A closes only the C1.4 `release_dates` receive/public-projection
and optional `game_localizations.name` compatibility gates. It does not alter the
D1 result or protocol, authorize a full D1 rerun, resolve taxonomy or status
normalization, validate broader search coverage or remaining failures, or approve
ranking, operator-UX, query, fallback, or provider changes.

## 26. Prospective D1.3 taxonomy-metric clarification

D0's historical protocol, execution authorization, thresholds, denominators, and
Pass / Mixed / Fail / Hold / Invalid outcome remain unchanged. D1.3 does not
retroactively rewrite D0, recalculate the completed D1, or alter D1.2.

For a future separately approved checkpoint, the entity-class expected-known
denominator and entity-status expected-known denominator **MUST** be defined and
reported separately. The recommended denominator for each dimension is
successfully projected intended candidates whose frozen manifest specifies a
concrete expected value for that exact dimension. A class expectation **MUST
NOT** be combined with a status expectation.

A future silent unknown-to-base conversion **MUST** be counted when all three
conditions hold:

```text
intended candidate successfully projected
frozen product-semantic class is unknown/unsupported/ambiguous
published product-facing class is main/base game
```

Provider `Main Game` and operator identity confirmation do not exempt a matching
case from that count.

A future unknown-allowed case **SHOULD** require both a manifest that explicitly
permits product-semantic class unknown and successful projection of the intended
candidate. Results **MUST** separately report `published unknown`, `published
concrete non-base`, and `published main/base`.

Future taxonomy reporting **SHOULD** retain three distinct layers: provider-
native observed classification, frozen product-semantic expected classification,
and published product-facing classification. A disagreement is a taxonomy
disagreement and **MUST NOT** automatically be counted as operator error.

These are prospective definitions only. D1's official 60-case metrics and
**Valid Fail — quality thresholds failed** remain unchanged; D1.2 remains
**Result A — Both compatibility corrections accepted**. D1.3 creates no new
execution approval, live-call authority, credential authority, runtime or test
change, or approval to rerun D1.

## 27. D1.8 closure and D1.9 status relationship

D1.8 later accepted only the shipped D1.7 synthetic/fake released-status
technical contract. That closure does not retroactively modify this D0 protocol,
its 60-case D1 denominator, its outcome taxonomy, or the completed D1 Valid Fail.

At D1.8/D1.9 protocol formalization, the canonical [historical D1.9 v1
protocol](igdb_released_status_checkpoint_closure_and_real_provider_protocol.md)
made only a future authority review and separate execution approval eligible. A
later separately approved exact-ID-only 16-case status attempt then occurred and
remains **Invalid — protocol or evidence integrity breach**.

Phase 6D-D1.9.3 formalized a separate [fresh-attempt v2 protocol
history](igdb_released_status_fresh_attempt_v2_protocol.md) with a new namespace,
64-ID historical exclusion, exact artifact authority, and a pre-live guard. Its
closed lineage is D1.9.8 readiness re-review → separately approved D1.9.9 one-
final attempt → self-reported Hold → D1.9.10 **Outcome 3 — Frozen v2 artifacts
reconciled; self-reported Hold rejected and attempt closed as Invalid because
historical product-family exclusion failed; diagnostic eligibility not
established** → D1.9.11 repository alignment. D1.9.11 records **Outcome 1 — Fresh-
attempt v2 Invalid closure formalized and repository authority aligned; self-
reported Hold rejected; diagnostic eligibility remains not established**.

The D0/D1 product question remains historically documented, but v2 supplies no
accepted provider-quality result and changes no D1 metric, denominator, threshold,
or ledger. No replacement attempt follows, diagnostic eligibility is not
established, and there is no automatic next checkpoint. V1 and v2 remain separate
from original D1: neither reruns D1, tests name search or ranking, reopens taxonomy,
or changes a runtime/API/provider/schema/persistence contract.
