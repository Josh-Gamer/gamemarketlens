# Phase 6B-B0 — Game-Name-First Product North Star and Autonomous Research Boundary Planning

## 1. Purpose and status

> **Historical authority notice:** Phase 6G-G0 now supersedes B0 only for the
> future product north star, default product journey, bounded LLM roles,
> generalized evidence direction, and recent-report history planning. See the
> [current G0 north-star rebaseline](game_name_to_automatic_research_report_north_star_rebaseline_planning.md).
> B0 remains authoritative for its historical guided-autonomy decomposition,
> review checkpoints, original identity-first rationale, baseline, and time-
> scoped boundaries. Neither document grants runtime implementation approval.

Phase 6B-B0 is an approved `docs-only / planning-only / product-and-architecture
decision formalization` slice. Its outcome is **Outcome 1 — Approve B0
Formalization**. At B0's authority point, it selected the future product direction
and recorded conceptual control contracts, human review boundaries, architecture
ownership, evaluation, and stop gates. It changed no runtime behavior.

The confidence levels are deliberately different:

- **B0 product and architecture formalization: high confidence.**
- **First runtime candidate feasibility: moderate confidence pending a bounded
  identity-source feasibility review.**

This document is the canonical subject authority for B0. It distinguishes the
current runtime, the approved planning decision, the selected future candidate,
unapproved future implementation, and time-scoped historical milestones.

B0 does not approve a runtime, endpoint, identity source, connector, provider
change, evidence change, schema change, persistence change, or deployment.

### Current E5/F3 implementation relationship

Phase 6E-E5 and Phase 6F-F3 are later, separately approved implementation slices;
they do not retroactively change B0's historical authority. The current Manual
Intake path uses one game name and one explicit Search to start the existing
Wikidata and configured IGDB routes independently. React appends nonempty source
groups in completion order without backend aggregation, provider fallback,
reconciliation, cross-provider ranking, or automatic confirmation. Wikidata
initial discovery is one fixed lightweight `wbsearchentities` call. Confirmed
identity and research objective are separate volatile state. F3 preserves candidate
work across identity changes but guards title/objective reuse with a whole-workspace,
analyst-controlled page-session association keyed by a monotonic local confirmation
epoch. A new confirmation, including the same title, requires fresh association;
Unbound/stale work may instead continue explicitly file-only or be Reset. The
association is absent from draft v1 and is neither verification nor evidence. The
exact current authority is the
[E5/F3 runtime contract](../reports/provider_neutral_progressive_identity_search_contract.md).

## 2. Repository authority and baseline

B0 was prepared against GitHub pushed `main` at
`a92d057d966856f1820c148298477e5397299b1b` (`docs: record Phase 6A-A1
checkpoint closure push status`), whose sole parent is
`45cb9a70b925383acea7310cb2e50f4ab8e976d8`. The authority order is pushed
`main`, [AGENTS.md](../../../AGENTS.md), [PROJECT_HANDOFF.md](../../../PROJECT_HANDOFF.md),
[the milestone history](../../history/milestone_history.md), and then the current
subject documents.

At that authority boundary:

- Phase 6A-A1 and A1.2 are ancestors of pushed `main`;
- the local FastAPI wrapper has exactly eleven method/path operations;
- public Markdown/JSON schema remains `3c.3`;
- deterministic mock remains the default provider;
- optional OpenAI remains limited to competitor-summary generation;
- the other analyzers remain deterministic and provider-independent;
- accepted evidence remains normalized current-run `cmp-*` / `fb-*` records;
- A1 Steam News results remain volatile non-evidence Source Candidates;
- C1, Project Records, D1, privacy, and retention retain their current bounds;
- no raw-input or full generated-report retention is added; and
- `v0.8-evidence-to-decision` remains fixed at peeled commit
  `e9479b22df34756aa5e90702290fbe61b3efd5bb`.

These were the runtime facts at B0's frozen authority point, not B0 deliverables.

## 3. B0 outcome and decision summary

B0 formalized the following decisions at its authority point:

1. The product north star is game-name-first and identity-first.
2. The primary user is a game publishing / portfolio market analyst.
3. The workflow uses guided autonomy with mandatory review checkpoints.
4. One internal canonical identity may bind zero or more source-specific IDs.
5. Name-only identity resolution never silently confirms a game.
6. Research execution is bounded by a visible plan, allowlisted source families,
   fixed budgets, and fail-closed cancellation and invalidation rules.
7. Source Candidate, Structured Fact Proposal, Accepted Evidence, and Analysis /
   Recommendation are four distinct layers.
8. Every early proposal requires explicit human acceptance.
9. Accepted proposals should reuse the existing competitor/feedback ingestion,
   normalization, evidence, analysis, citation, and export path when semantically
   honest.
10. Manual Intake remains fallback, correction, private-input, and analyst
    override.
11. Shared Python services would own orchestration; React and FastAPI would
    remain thin delivery layers.
12. The selected future first-runtime candidate is identity-only: **Game Name →
    Confirmed Canonical Game Identity MVP**.
13. A separately approved identity-source feasibility review is mandatory before
    any runtime approval.

At its authority point, B0 did not reopen the selected primary user,
guided-autonomy direction, or identity-first route. G0 now owns the current
future-product north star described in the supersession notice above.

## 4. Current product truth and A1 checkpoint

Phase 6A-A1 remains implemented and technically stable after A1.2. The current
checkpoint result is **Result B — Mixed / Narrow Convenience Only**, with
**moderate-high** confidence and the evidence label **Codex-operated real-data
product-proxy evidence**.

Attempt 3 completed the frozen comparison independently:

- A1 completed **2 of 3 tasks**;
- median search actions plus browser/app context switches moved from **10 to 7**,
  exactly **30% lower on that frozen workflow metric**; and
- **2 of 3** matched candidate-creation pairs favored A1.

This is not human-user validation, proof that general research time falls by
30%, proof of product-market fit, proof of stable source relevance, or proof of
broad autonomous research. Attempts 1 and 2 remain separate historical Result D
invalid checkpoints and are never combined with Attempt 3.

The product decision remains to retain A1 as-is as:

```text
one optional bounded official-source adapter
+
auxiliary Manual Intake provenance helper
```

Steam News expansion is held pending human validation. That gate applies before
count expansion, pagination, ranking, source persistence, additional Steam News
workflow, automatic extraction, promotion to a primary workflow, another Steam
source family, or stronger human-efficiency claims. It does not block B0,
canonical identity planning, an identity-source feasibility review, or the
selected game-name-first direction.

## 5. Product north star

B0's historical north-star decomposition was:

```text
game name
→ confirmed canonical game identity
→ bounded automated source acquisition
→ reviewable structured fact proposals
→ accepted evidence
→ analysis
→ decision-ready output
```

This complete path was not implemented. At B0's authority point, it was the
selected future product direction. G0 now owns the current future-product north
star. A1 remains only one optional bounded adapter, while Manual Intake remains
the current fallback and analyst override rather than the future primary journey.

The intended primary happy path should not require the analyst to know an AppID
or another source-specific identifier before beginning. Automation means bounded,
allowlisted, reviewable progress to the next mandatory checkpoint. It does not
mean an unbounded crawler, arbitrary tool selection, or “enter a name, scrape the
web, and let an LLM write a report.”

## 6. Primary user, JTBD, inputs, and outputs

### Primary user

The primary user is a **game publishing / portfolio market analyst** responsible
for early research, diligence, and decision preparation for existing games,
potential publishing projects, or competitor sets.

Adjacent users include publishing managers, game product managers,
business-development analysts, portfolio analysts, indie publishers, studio
strategy analysts, and market-intelligence analysts. They are adjacent, not
co-equal primary users.

### Primary Job to Be Done

> Given a game name and a bounded research objective, identify the intended
> canonical game, prepare a small traceable source set, propose structured facts
> for review, convert only explicitly accepted material into the existing
> evidence path, and produce a decision-ready brief without requiring the analyst
> to assemble every source and input file manually.

### Input classification

The primary happy-path starting input is a game name. Before source acquisition,
the workflow must also have a confirmed canonical identity and a bounded research
objective.

| Class | Inputs |
| --- | --- |
| Required | Game name; confirmed canonical identity; a research question or an approved bounded preset. |
| Optional refinement | Platform; region; language; release/version/edition; target market; comparison scope; time window; desired output type. |
| Advanced analyst control | Allowed source families; per-family budgets; freshness window; excluded sources; retention restrictions; quote/reuse restrictions. |
| Fallback / override | AppID or another source-specific identifier; explicit manual identity selection; Manual Intake; analyst-uploaded CSV/TXT; private, paid, or internal sources. |

Approved bounded presets may include a competitor-positioning brief, a
player-feedback brief, or a publishing-diligence brief. Platform, region, or
edition may temporarily become necessary clarification when identity is
ambiguous, but they are not default required inputs.

### Product output

The north-star output is a linked, inspectable set of artifacts:

```text
confirmed identity
+
bounded research plan
+
source coverage and limitations
+
reviewable structured fact proposals
+
accepted cmp-* / fb-* evidence
+
citation-valid analysis
+
decision-ready output
```

The analyst remains responsible for final identity confirmation, plan
acceptability, proposal accept/edit/reject/defer decisions, the scope of
conflicting facts, whether to supplement Manual Intake, and the final business
judgment and follow-up action.

The system must never silently select a possibly wrong game, silently switch
source families, call a Source Candidate evidence, call a proposal a verified
fact, fill missing facts, present inference as observation, or make the final
investment, publishing, launch, or product decision.

### Completion definition

A future complete workflow requires identity confirmation, applicable plan
review, visible acquisition outcomes and limits, proposal review, accepted
material through current normalization, stable evidence IDs, passed citation
validation, and disclosed output scope and limitations.

**Insufficient evidence** is a valid completion state. It is never a reason to
fabricate material.

## 7. Guided-autonomy workflow

B0 selects a **reviewable staged autonomous workflow with guided autonomy** and
rejects an early black-box name-to-report workflow.

The target conceptual stages are:

1. Enter game name and bounded research objective.
2. Resolve bounded candidate identities.
3. Explicitly confirm the canonical game.
4. Generate a bounded research-plan preview.
5. Confirm the plan when required.
6. Acquire only allowlisted source families within fixed budgets.
7. Review source coverage, failures, duplicates, freshness, and limitations.
8. Generate structured fact proposals.
9. Accept, edit, reject, or defer proposals.
10. Convert accepted proposals through the existing input/normalization path.
11. Run the existing analysis and citation-validation path.
12. Produce a decision-ready output or explicit insufficient-evidence result.

The system may resolve bounded candidates, prepare a plan, execute an approved
bounded plan, deduplicate and summarize coverage, prepare proposals, and run
existing analysis only after evidence acceptance.

Mandatory human checkpoints are canonical identity confirmation, material plan
confirmation, proposal review, evidence-path handoff, and final business
interpretation. Future “one click” means one action to the next mandatory review
point, never one action to an opaque final report.

Cancel must be available during identity lookup, plan preview, acquisition,
proposal extraction, proposal review, before evidence normalization, and before
analysis Run. Cancellation returns to the most recent confirmed checkpoint and
commits no partial downstream state.

## 8. Canonical game identity contract

This is a conceptual control-plane contract. It is not a current runtime model,
public JSON `3c.3` field, database/storage schema, or implemented API response.

### Conceptual identity groups

| Group | Conceptual fields |
| --- | --- |
| Internal identity | Request/workspace-local identity key; identity revision. |
| Display identity | Canonical title; normalized aliases; localized titles. |
| Entity classification | Base game; sequel; remake; remaster; edition; DLC/expansion; demo/prologue; tool/server/test app; soundtrack/bonus content; franchise-only result. |
| Relationships | Parent/base game; edition-of; remake-of; sequel-of; franchise; related release. |
| Ownership | Developer; publisher. |
| Release context | Release status; Early Access/full release; release window; delisted status. |
| Platform and market context | Platform/storefront; platform-specific listing; region; language; regional edition. |
| External identifiers | Source family → source-specific identifier. |
| Provenance | Identity source; retrieval method; retrieval time; matching basis. |
| Resolution state | Unresolved; candidates shown; confirmed; corrected; invalidated. |
| Ambiguity record | Ambiguity class; why confirmation is required; unresolved conflicts. |

### Ambiguity classes

The contract must distinguish same-name games; sequel versus original;
remake/remaster; definitive, complete, or deluxe edition; DLC/expansion;
demo/prologue; playtest/test server; dedicated server/tool;
soundtrack/artbook/bonus content; regional edition; platform-specific listing;
delisted title; Early Access versus full release; franchise versus individual
title; bundle/package versus individual application; and localized versus
canonical title.

### Auto-resolution and candidate ordering

For the first name-only runtime candidate:

```text
name-only resolution
→ never silently confirm
→ always show bounded candidate identity
→ require explicit confirmation
```

Confirmation remains required even when only one candidate appears. An exact
source-specific identifier or reuse of a just-confirmed identity revision in the
same request/workspace may avoid a new selection interaction only conceptually;
the UI must still show the identity summary and revalidate identifier and entity
classification.

B0 does not approve name-only auto-confirmation, an opaque confidence threshold,
a source credibility score, or automatic wrong-game recovery.

Future candidates may use deterministic ordering with visible match reasons:
exact canonical-title match; alias/localized-title match; developer/publisher
match; platform/edition match; base-game classification; and release-context
match. Those reasons are not an opaque scoring system.

### Identity correction and invalidation

When identity changes, the future control plane must:

1. cancel active acquisition/extraction;
2. increment identity revision;
3. invalidate the old research plan;
4. clear identity-bound Source Candidates;
5. clear identity-bound proposals;
6. clear pending acceptance;
7. avoid carrying active-run accepted evidence into the new identity;
8. preserve completed/saved output only as explicit old-identity history;
9. move private/manual material to `unbound / remap required` when appropriate;
   and
10. retain the research question only as a draft and regenerate the plan.

The fail-closed invariant is:

```text
identity revision changed
→ no downstream identity-bound state remains active
```

Cross-source identity uses one internal canonical identity with zero or more
source-specific identifiers. Source adapters must not create unrelated,
competing “game entities.”

## 9. Research-plan contract

The bounded research plan is a conceptual future control contract, not a current
API or storage object. It includes:

```text
plan identity revision
confirmed canonical identity
bounded research objective
selected source families
per-family request/item/time/byte budgets
expected fact classes
excluded source families
language / region / platform scope
freshness or historical window
retention mode
key / cost / compliance notices
known limitations
confirmation requirement and reason
```

A future plan preview would prevent acquisition under the wrong identity, prevent
silent scope expansion, explain source-family selection, make budgets and
privacy/compliance/key/cost implications visible, make partial or failed outcomes
interpretable, and permit cancellation.

The confirmation policy is:

```text
first source-enabled MVP:
always require plan confirmation

long-term:
conditionally require confirmation
```

Long-term acquisition may start after identity confirmation without an
additional plan interaction only if the source family is separately approved;
no private, paid, or UGC source is involved; no new key or material cost exists;
there is no retention; budgets are unchanged; no source family expands; human
validation is complete; and immediate cancel is available. UGC, private, paid,
new-key, new-retention, new-source-family, or expanded-scope work always requires
fresh confirmation.

## 10. Source-family strategy

B0 does not reduce source strategy to “add a crawler.” No provider, method,
endpoint, key, cache, index, persistence architecture, or source API fact is
selected here.

| Source family | Expected analyst value | Identity dependency | Provenance quality | Factual coverage | Noise / duplication | Freshness | Availability / rate concerns | Compliance / terms uncertainty | Retention sensitivity | Extraction difficulty | Likely evidence role | Human validation | First autonomous slice eligibility |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Official store metadata | High identity and baseline-positioning potential. | Very high; listing/entity type must match. | Usually strong when source-specific provenance is visible. | Title, ownership, release and storefront facts. | Bundles, editions and duplicate listings create ambiguity. | Store-dependent and mutable. | Method and rate behavior require feasibility review. | Provider and method must be reviewed. | Raw response should remain volatile. | Moderate due to classification and regional variants. | Direct observation or metadata after review. | Always for early proposals. | Identity feasibility candidate only; no provider selected. |
| Official store news / patch notes | Useful chronology and provenance assistance. | High; AppID/listing must bind to confirmed identity. | Strong official-source provenance, uneven relevance. | Announcements, patches and release notes. | Marketing noise and repeated posts. | Often current but not complete. | A1 is bounded; expansion needs validation. | Existing A1 terms boundary does not authorize expansion. | Volatile candidate only under current policy. | Moderate; safe excerpts and relevance matter. | Proposal source, never automatic evidence. | Required. | Not a new first slice; A1 remains optional and unchanged. |
| Official developer / publisher website | Useful product, release and positioning facts. | High; ownership and title relationships matter. | Strong when the page is clearly official. | Announcements, product pages and corporate facts. | Cross-posting and site redesign create duplicates. | Variable. | Site-specific availability and robots behavior. | Separate site-specific review required. | URLs/excerpts may be sensitive to reuse rules. | High because pages differ. | Later direct-observation proposal source. | Required. | Later source-specific candidate only. |
| Official community announcements | Timely community-facing updates. | High; account/channel authenticity matters. | Potentially strong but platform-bound. | Events, patches, operations and notices. | High repetition and thread noise. | Often high. | Platform API, login and rate limits vary. | Separate platform-specific review required. | User/account and excerpt sensitivity may apply. | High. | Later proposal source. | Required. | Not eligible without separate review. |
| Player reviews | Direct player-language signal. | High; app, edition, language and time matter. | User-generated and heterogeneous. | Experience, friction, sentiment and context. | Very high noise, duplication and manipulation risk. | Window-dependent. | Volume, pagination and rate limits matter. | Requires a separate UGC gate. | High due to user text and quote/reuse concerns. | High; sampling and context are difficult. | Feedback proposal source after explicit review. | Mandatory UGC-specific validation. | Not eligible for the first autonomous slice. |
| User-supplied private or paid sources | High value for licensed diligence. | Analyst-controlled mapping required. | Depends on the supplied source and license. | May include otherwise unavailable facts. | Unknown. | Source-dependent. | Access and key/cost ownership are user-specific. | License and redistribution terms are central. | Very high. | Variable. | Manual Intake only unless separately approved. | Explicit analyst control required. | Not eligible. |
| Analyst-uploaded CSV/TXT | Current dependable fallback and override. | Analyst maps it to the intended identity. | Traceable to supplied labels, not externally verified. | Existing competitor and feedback models. | Analyst-managed. | Analyst-declared. | Offline and bounded. | Existing input contract applies. | Existing no-raw-retention boundary applies. | Low to moderate due to current schemas. | Existing accepted-evidence route after normalization. | Existing explicit review. | Already current fallback; not autonomous acquisition. |
| Future third-party market databases | Potential market, portfolio and commercial context. | High; vendor entity mapping is critical. | Methodology and license dependent. | Potentially broad and proprietary. | Vendor-specific. | Vendor-specific. | Key, quota, price and availability concerns. | Source-by-source license and methodology review required. | Very high. | High. | Separate evidence-kind or proposal planning may be needed. | Mandatory. | Not eligible without dedicated feasibility and contract work. |

The strategy is therefore: official store metadata has high potential but no
source is selected; official News remains one optional A1 adapter;
developer/publisher sites are later source-specific candidates; community
announcements require platform-specific review; player reviews require a UGC
gate; private/paid/internal material stays analyst-controlled through Manual
Intake; CSV/TXT remains the dependable fallback; and third-party databases need
source-by-source license and methodology review.

## 11. Structured fact proposal contract

The four layers are distinct:

```text
Source Candidate
≠ Structured Fact Proposal
≠ Accepted Evidence
≠ Analysis / Recommendation
```

A future proposal concept includes:

```text
proposal_id
identity_revision
source_candidate_ref
source_locator
fact_class
mapping_target
transformation_kind
original_suggestion
analyst_value
edit_state
provenance
review_state
limitations
```

`transformation_kind` includes `direct_observation`, `metadata`,
`quotation_summary`, and `inference`. In an early proposal MVP, inference cannot
enter accepted evidence directly; it remains an analyst note or later analysis
candidate.

Proposal review states are `pending`, `accepted`, `rejected`, `deferred`, and
`invalidated`. A proposal is not a verified fact, evidence, analyst approval,
source credibility, confidence score, or final recommendation. Explainable hints
such as exact title match, platform mismatch, out-of-window source, or identity
revision mismatch may be shown, but they are not scores.

When an analyst edits a proposal, the system must retain the original suggestion,
store the analyst value separately, retain source candidate and locator,
identify the modification, avoid describing the edited value as verbatim source
fact, and invalidate it on identity mismatch.

The early acceptance rule is explicit:

```text
early product requires explicit human acceptance for every proposal
```

B0 approves no auto-accept class, including canonical title, AppID, publisher
metadata, or official-store facts. Any future auto-accept decision requires a
separate contract for error cost, undo, provenance, audit, identity revision,
silent-wrong-game protection, and evidence semantics.

## 12. Proposal-to-evidence transition

The intended reusable path is:

```text
accepted proposal
→ existing competitor or feedback input model
→ current ingestion
→ current normalization
→ stable cmp-* / fb-* evidence
→ existing analysis
→ citation validation
→ Markdown / JSON schema 3c.3
```

A first proposal-enabled MVP should reuse current competitor/feedback models,
add no evidence kind, avoid treating source documents as accepted-evidence
entities, and avoid changing public schema. React must not create a second
analysis path. Backend normalization remains the sole accepted-evidence creation
authority. `source_register` remains supplied source-metadata grouping and
`evidence_audit` remains citation coverage.

If a future fact type cannot be represented honestly as a competitor or feedback
record—such as release chronology, store rankings, market estimates, patch
history, or unsupported commercial metrics—the work must stop for a separate
evidence-kind/schema contract slice. It must not force the fact into an unrelated
field.

## 13. Manual Intake and human-review role

Manual Intake is the future workflow's **fallback, correction, private-input,
and analyst override** surface. It serves zero identity match, unresolved
ambiguity, acquisition failure, unsupported platform/region/language, identity
correction, private/paid/internal sources, missing competitor fields, missing
feedback, compliance/network limits, offline work, and analyst overrides.

A future proposal may enter Manual Intake only through an explicit action such as
`Send proposal to Manual Intake`. It must not write Candidate fields silently.
The handoff should preserve original automated value, current analyst value,
difference, source reference, identity revision, and proposal status.

On identity change, automated candidates and proposals clear, source-bound
mapping drafts invalidate, and private/manual values become `unbound / requires
remap` where appropriate. There is no silent deletion or inheritance.

The first identity/source/proposal slices do not expand C1. The C1 browser draft
must not contain identity candidates, research plans, automated Source
Candidates, automated proposals, acquisition results, or proposal history.

They also do not expand Project Records. Identity candidates, research plans,
Source Candidates, rejected proposals, raw source text, and proposal history are
not saved by default. Only material that becomes normalized evidence through a
current Run may participate in the existing narrow D1 referenced-evidence
continuity contract.

## 14. Architecture and orchestration ownership

The direction remains a Python modular monolith with thin delivery layers.
Conceptual future ownership is:

| Component | Future conceptual responsibility |
| --- | --- |
| React | Collect name/question/hints; display candidates, plan, coverage and proposals; explicit confirm/cancel/accept/edit/reject; never create accepted evidence. |
| FastAPI route | Strict transport mapping, safe envelope, request/cancellation boundary; no orchestration logic. |
| Shared research orchestration service/module | Coordinate identity → plan → source adapters → proposals; enforce budgets, state transitions and fail-closed invalidation. |
| Identity resolver | Obtain and normalize bounded candidates; classify ambiguity; show match reasons; never silently confirm. |
| Source adapters | Own source-specific allowlists, transport, bounds, provenance and safe projection; never accept evidence. |
| Proposal extractor | Produce typed proposals from validated candidate material; never create accepted evidence. |
| Evidence acceptance service | Validate explicit acceptance, map to current input models, and call existing ingestion/normalization. |
| Existing analysis service | Remain the sole citation-valid analysis and output path. |
| Existing provider | Mock default; optional OpenAI remains competitor-summary-only. |
| Existing analyzers | Remain deterministic and provider-independent. |
| Persistence | No new persistence in the first slices. |

If future proposal extraction uses an LLM, that is a new provider scope requiring
separate approval for provider contract, prompt/schema, untrusted-content
handling, cost/privacy, deterministic fallback, and offline tests. Current OpenAI
competitor-summary authority does not cover it.

The selected execution direction is a bounded synchronous first identity MVP,
with an early one-source-family acquisition potentially synchronous only when
bounded. Background jobs require separately justified long-running or resumable
needs and are not approved.

The workflow is a typed, finite, reviewable state machine. It does not currently
need LangChain, LangGraph, LlamaIndex, RAG, a vector database, or autonomous
general tool selection. Those frameworks do not solve identity correctness,
terms, proposal/evidence separation, retention, or citation validation.

## 15. Conceptual API direction

The current runtime remains exactly eleven method/path operations. B0 compares
future conceptual candidates only:

| Option | Conceptual operation | Assessment |
| --- | --- | --- |
| A — Identity only | `POST /api/game-identities/resolve` | Smallest coherent first candidate; isolates identity value and risk. |
| B — Research-plan preview | `POST /api/research-plans/preview` | Requires a confirmed identity and source-family planning inputs. |
| C — One bounded research run | `POST /api/research-runs` | Adds source, cancellation, coverage and lifecycle risk. |
| D — Large name-to-report operation | One opaque operation | Too large for an early slice and conflicts with guided autonomy. |

B0 selects the **identity-only operation family** as the future first-runtime
candidate. The illustrative conceptual operation is:

```text
POST /api/game-identities/resolve
```

It is not approved for runtime, is not implemented, and is not a current
endpoint. A later separately approved identity-only operation would increase the
current count only when shipped; B0 itself adds none and the current surface
remains exactly eleven operations. Exact endpoint naming remains subject to that
later implementation planning.

A conceptual request requires `game_name` and may accept `platform`, `region`,
`language`, `release_or_edition`, and `source_specific_id` hints. A conceptual
response contains at most five candidates. Each would include a request-local
candidate identity, canonical title, aliases/localized title, entity
classification, developer/publisher when available, platform/release context,
source-specific identifiers, identity provenance, match reasons, ambiguity
notes, and `requires_confirmation: true`.

## 16. Selected first runtime candidate

The selected future first-runtime candidate is:

> **Game Name → Confirmed Canonical Game Identity MVP**

It includes bounded identity candidate resolution and explicit confirmation only.
It excludes research-source acquisition, Steam News calls, Reviews, Store HTML,
crawlers, proposal extraction, accepted evidence, analysis, reports,
persistence, background jobs, provider calls, schema changes, Project Records
writes, C1 expansion, identity cache, bulk app index, and automatic confirmation.

Selection is planning authority, not runtime approval.

## 17. Mandatory identity-source feasibility stop gate

Before any identity runtime may be approved, a separately approved, bounded,
read-only feasibility review must determine whether an official or properly
licensed source can support:

```text
game name
→ bounded identity candidates
→ visible provenance
→ explicit confirmation
```

That review must examine provider availability, name lookup, entity
classification, game/DLC/demo/tool distinctions, platform/region/language
coverage, ambiguity, API keys, terms, rate limits, privacy, result caps,
freshness, persistence/indexing requirements, and request-local synchronous
feasibility.

Stop and re-review if feasibility requires an undocumented endpoint, Store HTML
scraping, search-engine scraping, a generic crawler, persistent bulk index,
scheduled refresh, background indexing, large cache, user-owned API key, new
secret-handling contract, new storage, cross-device sync, or unbounded result
collection.

B0 performs no feasibility review and selects no provider. Steam News human
validation is not a prerequisite for the identity-source feasibility review
because identity resolution is a separate product problem.

## 18. Privacy, retention, and compliance

The default early-MVP posture is:

| Data | Default posture |
| --- | --- |
| Game-name query | Request/workspace memory; not general logs. |
| Raw identity response | Request memory only; validate, allowlist, discard. |
| Identity candidates | Process memory. |
| Research plan | Process memory. |
| Raw source response | Request memory only. |
| Source URL / source ID | Volatile provenance metadata. |
| Selected excerpt | Bounded volatile candidate material only. |
| Proposals | Process memory. |
| Rejected proposals | Process memory only. |
| Accepted proposal values | Enter only through the current normalization path. |
| Provenance audit | Current workspace only. |
| Full source snapshot | Not retained. |
| Full generated report snapshot | Not retained. |

Project Records defaults remain: no identity-candidate, source-candidate,
research-plan, proposal, raw-source-snapshot, or full-report-snapshot
persistence.

Any future retention expansion requires separate approval for an exact allowlist,
opt-in, TTL, delete semantics, encryption, backup/cloud-sync disclosure,
secure-erase limitations, private/paid-source licensing, and quote/excerpt
retention.

Each source family requires a fresh review of official API or site terms,
robots/crawling policy, keys, rate limits, redistribution, quotation/excerpt
limits, attribution, retention, update/delete behavior, private/paid licensing,
and regional privacy requirements.

**This planning document is not legal advice and grants no source-family legal
approval.**

## 19. Failure and recovery

The invariants are: no silent identity switch; no silent source-family fallback;
no partial evidence acceptance; no analysis over invalidated identity state; and
no fabricated fact to complete a workflow.

| Failure | What the user sees | Preserved state | Cleared state | Safe retry | Manual Intake | May analysis continue? |
| --- | --- | --- | --- | --- | --- | --- |
| Zero identity matches | No confirmed identity and bounded next steps. | Name, objective and hints as draft. | Candidate selection and all downstream state. | Yes, with refined hints or a source-specific ID. | Offer manual identity selection. | No. |
| Multiple plausible identities | Bounded candidates and ambiguity reasons. | Query, objective and candidate list. | Downstream identity-bound state. | Yes after clarification. | Offer explicit manual selection. | No. |
| Wrong confirmed identity | Correction warning and invalidation summary. | Research question as draft; old completed history labeled old identity. | Active plan, candidates, proposals, acceptance and active evidence. | Yes after reconfirmation. | Offer remap. | No. |
| Identity changed mid-run | Cancellation and revision change notice. | New identity and draft objective. | All old identity-bound active state. | Yes after new confirmation. | Offer remap for manual/private material. | No. |
| Source unavailable | Family-specific unavailable result. | Confirmed identity, plan and other completed family outcomes. | No valid prior result for that family. | Yes when allowed by plan. | Offer. | Only with sufficient accepted evidence and visible limitation. |
| Source timeout | Timeout with budget shown. | Confirmed checkpoints and prior atomic results. | Partial in-flight family result. | Yes within approved retry policy. | Offer. | Only with sufficient accepted evidence. |
| Source rate-limited | Rate-limit category without hidden fallback. | Confirmed checkpoints. | Partial in-flight family result. | Later, if plan permits. | Offer. | Only with sufficient accepted evidence. |
| Source empty | Valid empty result and scope. | Identity, plan and empty outcome. | Prior family result only on atomic success policy. | Yes with a changed, confirmed plan. | Offer. | Only with sufficient accepted evidence. |
| Partial source-family failure | Per-family coverage and failures. | Atomic valid family results. | Invalid/partial records for failed families. | Yes per failed family when approved. | Offer. | Only with sufficient accepted evidence and disclosure. |
| Duplicate sources | Deduplication explanation and retained provenance. | Canonical source references. | Duplicate candidate copies. | Not normally needed. | Optional. | Yes after proposal/evidence review. |
| Conflicting facts | Conflict group with sources and scope. | All valid conflicting proposals. | Nothing silently. | Retry only for approved additional scope. | Offer analyst resolution. | Only after explicit resolution or limitation. |
| Outdated source | Freshness warning and plan-window mismatch. | Candidate and provenance for review. | Nothing silently. | Yes with a confirmed new window/source. | Offer. | Only if accepted with limitation or excluded. |
| Unsupported language | Unsupported-language outcome. | Identity, plan and source reference. | Unsafe extraction output. | Yes with approved language support. | Offer analyst-supplied material. | No from unsafe proposals. |
| Unsupported platform | Platform mismatch notice. | Query and objective. | Mismatched identity-bound downstream state. | Yes with corrected identity/platform. | Offer. | No until corrected. |
| Extraction cannot safely propose facts | Explicit no-proposal result. | Source Candidates and provenance within volatile bounds. | Invalid partial proposals. | Yes only with an approved method change. | Offer explicit mapping. | Only from other accepted evidence. |
| Proposals rejected | Review outcome and counts. | Rejection decisions in current process memory. | Nothing accepted from rejected proposals. | Not required; new plan needs confirmation. | Optional. | Only with remaining accepted evidence. |
| Insufficient accepted evidence | Explicit insufficient-evidence completion. | Reviewed decisions, scope and limitations. | No fabricated evidence. | Yes after approved supplementation. | Offer. | No decision-ready analysis; return insufficient evidence. |
| User cancel | Return to last confirmed checkpoint. | Last confirmed identity or plan as applicable. | In-flight and partial downstream state. | Yes from that checkpoint. | Available. | Only if a prior valid accepted-evidence state exists and user explicitly runs. |
| Network disconnect | Connection failure with no implied success. | Last confirmed local checkpoint. | In-flight request results. | Yes with idempotent request policy. | Offer offline workflow. | Only from prior valid evidence. |
| Provider failure | Proposal step unavailable; no silent provider expansion/fallback. | Candidates and confirmed checkpoints. | Partial provider output. | Yes under approved provider contract. | Offer explicit mapping. | Only if proposals/evidence are otherwise valid. |
| Citation-validation failure | Analysis blocked with actionable citation category. | Accepted evidence and safe diagnostic context. | Invalid generated output. | Yes after correcting the cited state. | Not a substitute for citation repair. | No. |

## 20. Evaluation framework

Evaluation separates technical metrics, product-proxy metrics, human-user
metrics, and trust/safety guardrails.

### Identity metrics

Correct canonical identity rate; top-k candidate recall; silent wrong-game rate;
explicit-confirmation rate; time to confirmed identity; ambiguity recovery rate;
and correction rate.

### Acquisition metrics

Tasks with at least one useful source; source-family coverage; duplicate/noise
burden; ordinary-search fallback rate; partial/failure rate; provenance
correctness; and freshness-window compliance.

### Proposal and evidence metrics

Proposal acceptance, edit and rejection rates; provenance retained after edit;
accepted-evidence creation rate; unsupported/fabricated-fact rate; and
citation-validation pass rate.

### End-to-end metrics

Game-name-to-reviewable-output completion; time to first useful evidence; Manual
Intake fallback use; analyst correction burden; human task completion; analyst
confidence; report usefulness; and recovery success.

### Proposed identity-MVP acceptance targets

These are future targets, not current results or product-market-fit proof:

1. frozen evaluation set of at least 40 identity cases;
2. intended identity in the top five at least 95%;
3. game-name-only silent wrong-game confirmation exactly zero;
4. at least five primary-user participants;
5. at least three tasks per participant;
6. human correct confirmation at least 95%;
7. ambiguity recovery at least 90%;
8. ordinary web search required for no more than 20% of tasks;
9. identity-candidate provenance display completeness 100%;
10. identity correction/invalidation contract tests 100% pass; and
11. zero source-acquisition, evidence, schema, or persistence leakage.

A1's 30% frozen workflow result is not an identity-MVP success target.

## 21. Staged roadmap

| Route | Immediate user value | Learning value | Technical risk | Product risk | Compliance risk | Architecture impact | API impact | Evidence impact | Testability | Rollback | Human-validation dependency | One-slice fit |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Route 1 — identity-first | Removes AppID-first starting burden after confirmation. | Highest learning on identity correctness and ambiguity. | Moderate pending source feasibility. | Bounded wrong-game risk with explicit confirmation. | Source-specific feasibility still required. | Adds one conceptual resolver/service boundary only. | One future operation family. | None. | Strong with frozen identity cases and fake source. | Simple; no downstream state. | Identity MVP validation required. | Best. |
| Route 2 — identity plus plan preview | Makes future scope visible before acquisition. | Learns plan comprehension and confirmation burden. | Moderate. | Plan complexity may exceed early value. | Would make source-family compliance visible without executing. | Adds planning service/state. | Another future operation family. | None. | Strong with deterministic plans. | Good. | Identity validation first. | Good after Route 1. |
| Route 3 — one source-enabled slice | Produces volatile candidate material. | Learns usefulness and source-family failures. | Higher network and lifecycle risk. | Relevance may remain narrow. | Source-specific terms/rates become active. | Adds adapter/orchestration. | Adds at least one operation beyond plan. | Candidates remain non-evidence. | Requires fake transport plus bounded acceptance. | Moderate. | Plan and source-family validation required. | Only after separate approval. |
| Route 4 — end-to-end proposal MVP | Closest to the north-star output. | Broad but confounded learning. | High across identity, source, proposal and evidence handoff. | High black-box and trust risk. | Multiple source/provider concerns. | Multiple operation/state families. | Multiple future operation families. | Directly touches evidence transition. | Complex. | Difficult. | Requires every prior validation. | Too large now. |

The formalized sequence is:

```text
Route 1
→ mandatory identity-source feasibility review
→ identity MVP human validation
→ Route 2 plan preview
→ one separately approved source family
→ structured proposal layer
→ existing evidence and analysis path
```

Route 4 is not the next implementation.

## 22. Approved and unapproved boundaries

| Approved by B0 planning | Not approved by B0 |
| --- | --- |
| Game-name-first north star. | Runtime implementation or a new operation. |
| Primary user and JTBD. | An actual endpoint or identity provider. |
| Guided autonomy and mandatory checkpoints. | Steam search method, Store API, SteamKit, SteamDB, crawler, scraper, or generic fetcher. |
| Canonical identity conceptual contract and revision invalidation. | Reviews or another source-family runtime. |
| Explicit name-only identity confirmation. | Source persistence, cache, bulk index, or background jobs. |
| Bounded research-plan model and source-family strategy. | Proposal-extraction runtime or any auto-accept class. |
| Structured proposal conceptual layer and explicit acceptance. | New evidence kind, schema change, provider expansion, or analyzer change. |
| Reuse of the current evidence/analysis path when semantically honest. | Project Records, C1, D1, privacy, or retention expansion. |
| Manual Intake fallback/correction/private-input/override role. | Auth, deployment, multi-user capability, tag, or Release work. |
| Shared-service orchestration ownership and no new early persistence. | Any claim that autonomous research is already shipped. |
| Identity-only first-runtime candidate selection. | Identity-source feasibility findings or provider selection. |
| Mandatory feasibility stop gate, evaluation, and staged roadmap. | A pull request or remote feature branch. |

## 23. Stop and review conditions

A future slice must stop and return for explicit review if it requires:

- silent identity confirmation or an opaque matching threshold;
- undocumented endpoints, Store HTML scraping, search-engine scraping, or a
  generic crawler;
- bulk indexing, large cache, scheduled refresh, background work, or new storage;
- user-owned keys, new secret handling, material cost, or unbounded collection;
- private, paid, internal, or UGC source automation;
- source-family, budget, retention, or terms expansion;
- automatic proposal acceptance;
- a new evidence kind or dishonest mapping into competitor/feedback fields;
- public Markdown/JSON schema change;
- provider/analyzer expansion;
- C1, Project Records, D1, privacy, or retention expansion; or
- any architecture that creates a second analysis/evidence path in React.

## 24. Explicit non-goals

B0 does not implement or approve a game-name resolver, identity lookup, identity
API, research-plan API, research run, source connector/adapter, Store metadata
fetch, Steam News expansion, Steam Reviews, Store HTML, crawler, search-engine
scraping, arbitrary URL fetch, automatic extraction, proposal runtime,
evidence-acceptance runtime, background job, provider expansion, analyzer change,
schema migration, persistence expansion, browser-storage expansion, Project
Records expansion, deployment, auth, or multi-user behavior.

B0 also does not add LangGraph, LangChain, LlamaIndex, RAG, a vector store, or
autonomous general tool selection. It does not alter prompts, tests, fixtures,
dependencies, configuration, data, assets, report/export output, or runtime
behavior.

## 25. Next required review

The sole next required action is:

> Perform a separately approved bounded identity-source feasibility review before
> any Game Name → Confirmed Canonical Game Identity runtime implementation is
> considered.

That review remains read-only, source-specific, bounded, and separately
approved; it is not performed here, and this document contains no implementation
prompt for it.

## 26. Post-B0 relationship: Phase 6B-B2

[Phase 6B-B2 — Steam Store HTML Name-Lookup Experimental Spike Contract
Planning](../sources/steam_store_html_name_lookup_experimental_spike_contract_planning.md)
performs one later, Steam-specific, read-only compliance and architecture review
without changing this document's original outcome, north star, primary user,
guided-autonomy strategy, identity-first direction, or explicit-confirmation
invariant.

B2 selects **Outcome 2 — Hold Steam HTML Runtime Experiment** at
**moderate-high** confidence because current official authority does not support
an acceptable Store HTML automation risk posture. Its disabled one-request /
five-candidate contract is planning reference only. Steam HTML does not replace
IGDB as the strongest current formal cross-platform provider candidate, does not
make IGDB permanent or exclusive, does not approve multiple adapters, and does
not replace or expand current Steam News A1. Manual AppID and Manual Intake
remain control/fallback paths. Current exactly eleven operations, schema `3c.3`,
provider, analyzer, evidence, persistence, privacy, and retention boundaries
remain unchanged by B2.

## 27. Post-B0 relationship: Phase 6B-B4

[Phase 6B-B4 — IGDB Identity-Only Resolver Runtime Approval](../sources/igdb_identity_only_resolver_runtime_approval_planning.md)
completes the bounded identity-source review and approval decision that B0 made a
mandatory stop gate. B4 first records the web-only B3 external input and
formalizes **Outcome 1 — Approve a Bounded Future Implementation Slice** at
**moderate-high** confidence.

B4 does not rewrite B0's historical decision, north star, primary user,
guided-autonomy sequence, identity-correction rules, or mandatory explicit
confirmation invariant. It approves one future provider-neutral
`POST /api/game-identities/resolve` operation with one explicit IGDB adapter and
strict request-scoped Model D token cleanup in principle, but the resolver
remains unimplemented and still requires a separately approved implementation
slice.

No source acquisition, accepted evidence, analysis, provider/analyzer, public
schema, report/export, identity persistence, C1, Project Records, D1, generic
connector framework, catalogue/index/cache, or background behavior is approved.
The current runtime remains exactly eleven operations.

Exact next action:

> Prepare a separately approved Codex implementation prompt for the exact bounded
> IGDB identity-only resolver slice, without creating credentials or making live
> IGDB/Twitch calls during automated verification.

The action above was not executed by B4 formalization. This remains a historical
B4-time statement and is not current runtime authority.

## 28. Post-C1 relationship: Phase 6D-D0

Phase 6C-C1 is the later, separately approved implementation follow-through from
B4. It now ships the bounded IGDB identity-only resolver as the sole twelfth
operation while preserving B0's primary user, game-name-first direction, guided
autonomy, mandatory explicit confirmation, correction paths, and separation of
identity from source acquisition, accepted evidence, and analysis.

[Phase 6D-D0 — Bounded IGDB Real-Data Product Checkpoint Protocol
Planning](../sources/igdb_real_data_product_checkpoint_protocol_planning.md) follows C1
without rewriting B0's historical baseline or earlier unimplemented-runtime
statements. D0 formalizes only a protocol for testing C1's still-unproven real
provider quality and bounded operator usefulness. It selects **Outcome 1 —
Approve a Separately Gated Future Checkpoint-Execution Slice** at
**moderate-high** confidence.

At D0 delivery, D0 added no runtime or live request. Proposed Phase 6D-D1
remained future, unapproved, and unexecuted. The then-current surface remained
exactly twelve operations; `POST /api/game-identities/resolve` remained the sole
twelfth; schema `3c.3`, providers/analyzers, accepted evidence, source
acquisition, persistence, privacy, retention, reports/exports, and fixed v0.8
authority remained unchanged. Identity persistence, automatic fallback, a second
provider, downstream handoff, UX hardening, and five-user validation remained
outside D0.

## 29. Post-B0 D1 relationship

The wording above records the D0-time state and remains historically correct.
Phase 6D-D1 was later separately approved and executed against the frozen
protocol. Its canonical [result authority](../../history/records/acceptance/igdb_real_data_product_checkpoint_result.md)
records **Valid Fail — quality thresholds failed** with the evidence label
**single-operator real-data product-proxy evidence**.

C1 remains the shipped sole twelfth operation, but the completed checkpoint does
not support it as the primary game-name-first happy-path foundation. Its current
supported role is experimental or optional bounded identity assistance. Exact
IGDB ID, known Steam AppID, explicit manual selection, and Manual Intake remain
user-controlled fallback and analyst-override paths.

The D1 result does not rewrite B0's north star, primary-user decision, guided-
autonomy boundaries, or historical planning facts. It approves no automatic
fallback, second provider, provider aggregation, ranking or operator-UX change,
remediation, or D1 rerun. Later D1.9 closure authority remains separate and
unchanged.

## 30. Post-D1 relationship: Phase 6E-E1

Phase 6E-E1 later ships the provider-independent credential-free setup and
continuity path without rewriting this document's historical identity-source
sequence. Manual Intake now permits a bounded analyst-supplied game title and
optional research objective, requires explicit confirmation, and visibly states
that the setup is not externally verified. Existing IGDB name/exact-ID modes
remain as the optional C1 helper; confirming a candidate freezes only its
canonical title plus the current objective for local setup wording.

A confirmed setup may accompany approved-only fresh Files into a new Custom draft
as title and business question. The same handoff remains valid with empty title
and question, and Custom still requires a fresh successful Preview before Run.
Setup is process-memory user-supplied context, not identity persistence, provider
metadata, source acquisition, accepted evidence, or automatic research. Phase
6E-E1 adds no operation, backend behavior, source/provider, browser storage,
Project Records, schema, analysis, report, export, or decision-brief capability.

At E1 delivery, a possible Phase 6E-E2 alternative identity/source feasibility
review was unapproved and unimplemented. E1 did not prepare an adapter, fallback,
provider registry, aggregation path, crawler, fetcher, or research-plan API for
it. This remains an accurate E1-time historical statement.

## 31. Post-E1 relationship: Phase 6E-E2/E3

Phase 6E-E2 later occurred only as a web-only external decision input and selected
a Conditional Go for one explicit credential-free Wikidata alternative. It was
not a repository commit or runtime. Phase 6E-E3 is the separately approved bounded
implementation follow-through and adds only
`POST /api/game-identities/wikidata/resolve` as the sole thirteenth operation.

E3 preserves the default IGDB name mode and the durable analyst-confirmed setup
path. A user must explicitly select Wikidata name mode and activate **Search
Wikidata**; an IGDB error never changes mode or triggers a second provider. At
most five volatile CC0-attributed candidates require analyst confirmation. Only
confirmed title and research objective may reuse the E1 handoff. QID and every
provider field remain outside Custom requests, browser draft, Project Records,
D1, source acquisition, accepted evidence, analysis, reports, exports, and the
decision brief.

E3 is credential-free but not a quality-validation result. Its implementation
and browser acceptance use fake/injected data and make no live Wikidata entity
request. Any identity-quality checkpoint remains separately gated. RAWG,
MobyGames, Steam catalogue/index work, aggregation, automatic fallback, broader
research orchestration, and all downstream source/proposal/evidence steps remain
unimplemented. The exact E2/E3 authority is the
[Wikidata runtime contract](../sources/wikidata_identity_fallback_feasibility_and_runtime_contract.md).
