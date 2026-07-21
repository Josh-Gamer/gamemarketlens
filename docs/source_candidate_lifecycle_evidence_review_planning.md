# Source candidate lifecycle / evidence review planning

## Purpose and status

This document is Phase 4C-B1: Source Candidate Lifecycle / Evidence Review
Planning.

It is docs-only product / architecture planning. It defines the conceptual
lifecycle for source-candidate material before it can become accepted evidence.
It does not change runtime behavior, Python source, tests, CLI behavior,
Streamlit behavior, Markdown report output, public JSON export shape/schema,
provider behavior, analyzer behavior, storage behavior, connector behavior,
backend/API behavior, deployment behavior, or tags.

Phase 4C-B1 follows the Phase 4C-B0 Source Intake / Evidence Review Layer
productization decision checkpoint. B0 selected this area as the next planning
track; B1 narrows that track to the candidate-to-evidence review boundary.
Phase 4C-B2 built on this boundary with docs-only Assisted Manual Source Intake
/ Review Workbench Planning. Phase 4C-C12, implemented after that original
planning slice, delivers only an ephemeral candidate-to-CSV mapping subset.
Phase 4C-C13 adds bounded frontend-only feedback batch entry from explicit
tab-separated textarea text. Phase 5A-A2 later adds a separate bounded
frontend-only competitor batch surface with strict fixed-column parsing. Phase
5A-A7 adds explicit bounded competitor CSV and feedback TXT/CSV import into the
same Manual Intake review workspace. These paths validate atomically and create
only unapproved Candidate rows. None changes the B1 accepted-evidence rule:
review state is non-evidence mapping state, and only existing backend
normalization creates `cmp-*` or `fb-*` evidence.

## Current baseline

The current runtime still starts from bounded, manually supplied inputs:

- Competitor CSV rows normalize into stable `cmp-*` evidence IDs.
- Player-feedback TXT/CSV rows normalize into stable `fb-*` evidence IDs.
- Manual Intake may explicitly import bounded local competitor CSV or feedback
  TXT/CSV into non-evidence Candidate rows; explicit approval and the existing
  handoff, Preview, Run, and normalization path remain required.
- Markdown and JSON exports use public schema `3c.3`.
- Mock remains the default provider.
- Optional OpenAI remains limited to the competitor-summary boundary.
- `source_register` groups supplied source metadata on already normalized
  `cmp-*` / `fb-*` evidence records.
- `evidence_audit` maps already validated analysis outputs back to normalized
  evidence citations.

Phase 4C-B1 does not add a candidate registry, runtime review queue, source
connector, crawler, URL fetcher, backend/API route, new schema field, or scoring
system.

## Conceptual lifecycle

Future source material must not automatically become evidence. The planning
boundary is:

```text
source candidate
-> provenance captured
-> compliance / boundary check
-> human review state
-> excluded / deferred / approved for mapping
-> competitor / feedback evidence path
-> accepted cmp-* / fb-* evidence
-> current analysis / report / export
```

This lifecycle is a product and architecture planning model only. It is not a
runtime workflow, UI state machine, persistence model, enum, validator, or
export contract.

## Definitions

### Source candidate

A source candidate is raw or analyst-collected material that may be useful but
is not yet accepted evidence.

Examples include a store-visible fact, a bounded public review excerpt, a
third-party estimate, a ranking observation, or an analyst note gathered during
research planning. A candidate may carry provenance and review notes, but those
notes do not make it a fact, evidence ID, citation, score, or accepted input.

### Accepted evidence

Accepted evidence is material that has entered the current approved input path,
been normalized, and received a stable `cmp-*` or `fb-*` evidence ID.

Today that means competitor CSV rows or player-feedback TXT/CSV records after
the existing ingestion and normalization path accepts them. Accepted evidence is
what downstream citation validation, report rendering, JSON export,
`source_register`, and `evidence_audit` operate on.

### Provenance captured

Provenance capture is the planning expectation that a candidate has enough
source context for review, such as source label, source URL or origin when
available, source method, access constraints, date, region, language, and any
known reuse caveats.

Candidate provenance is review context. It is not an evidence ID and does not
turn a candidate into accepted evidence.

### Compliance / boundary check

The compliance / boundary check asks whether the material is allowed, reusable,
bounded, and compatible with current project constraints. This includes access
method, terms, robots or license concerns, privacy, account gates, quote/excerpt
reuse, attribution, retention, dynamic values, and whether the material should
stay outside runtime.

This is not automated compliance approval, URL validation, source scoring, or
dataset readiness scoring.

### Human review state

These broader B1 review-state names remain planning vocabulary. The current
Manual Intake workspace implements only its separately approved bounded subset
as React-local, non-evidence mapping state; it is not a backend enum, public
schema field, database record, source score, validation score, acceptance score,
or dataset readiness signal.

Suggested broader planning-only review states:

- `candidate`: material has been identified but not reviewed.
- `needs_boundary_review`: provenance, access, terms, privacy, quote reuse, or
  retention boundaries need review.
- `needs_mapping_review`: the material appears usable in principle, but the
  manual mapping path is not yet decided.
- `approved_for_competitor_mapping`: a reviewer may manually convert the
  material into the current competitor CSV path or a later approved equivalent.
- `approved_for_feedback_mapping`: a reviewer may manually convert the material
  into the current feedback TXT/CSV path or a later approved equivalent.
- `deferred`: the material may be useful later, but is not safe or necessary for
  the current approved runtime path.
- `excluded`: the material should not enter accepted evidence for the reviewed
  purpose.

### Mapping

Mapping is the decision that a reviewed candidate may be manually converted into
the current competitor CSV path, the current feedback TXT/CSV path, or kept out
of runtime as an analyst note / planning reference.

Mapping is not automatic ingestion. It is not connector behavior, a crawler
output, URL fetching, schema inference, source ranking, or evidence acceptance
by metadata alone.

## Exclusion and deferral reasons

Suggested planning-only reason categories:

- Private, logged-in, account-gated, or personalized material.
- Unclear terms, robots, license, or reuse boundary.
- Unclear provenance or source method.
- Quote / excerpt reuse risk.
- Dynamic value without date, region, or language context.
- Estimate or proxy that should not be treated as observed fact.
- Material better kept as an analyst note instead of accepted evidence.
- Outside current runtime boundary.

These categories are vocabulary for review notes. They are not runtime fields,
scores, diagnostics, or export categories.

## Mapping policy

Mapping must preserve the current runtime boundaries:

- Store-visible competitor facts may be candidates for future manual competitor
  CSV mapping after provenance and boundary review.
- Bounded allowed public review excerpts may be candidates for feedback TXT/CSV
  mapping after provenance, quote/excerpt, and reuse review.
- Third-party estimates, rankings, methodology-dependent metrics, or paid-source
  observations usually remain analyst notes unless a later approved slice
  explicitly defines safe handling.
- Candidate metadata may inform provenance review, but it does not become an
  evidence ID, score, citation, or accepted fact by itself.
- Current `source_register` remains a grouping of supplied source metadata on
  already normalized `cmp-*` / `fb-*` evidence. It is not a candidate registry.
- Current `evidence_audit` remains citation coverage for already validated
  analysis outputs. It is not input quality scoring, upload diagnostics,
  validation scoring, source credibility scoring, source ranking, acceptance
  scoring, or dataset readiness scoring.

## Manual transition guardrails

A candidate can move toward accepted evidence only when all of these planning
conditions hold:

- It has sufficient provenance for a reviewer to understand where it came from.
- The access, reuse, retention, and quote/excerpt boundaries are acceptable for
  the intended use.
- A human reviewer has decided whether it belongs in competitor mapping,
  feedback mapping, deferred notes, or exclusion.
- Any conversion into runtime input happens through the current approved manual
  input path or a future separately approved equivalent.
- The normalized runtime record receives a stable `cmp-*` or `fb-*` evidence ID
  before downstream analysis can cite it.

Until that happens, the material remains a source candidate or analyst note, not
accepted evidence.

## Forward reference: assisted manual workbench planning

Phase 4C-B2 is documented in
`docs/assisted_manual_source_intake_review_workbench_planning.md`.

B2 describes a broader assisted manual workbench concept for organizing source
candidate notes/cards, provenance context, boundary / reuse / quote notes,
review states, mapping decisions, and exclusion / deferral reasons.

That broader concept is not a backend workflow, persistence model, candidate
registry, durable review queue, scoring system, report section, or JSON export
contract. Separately approved bounded React subsets implement ephemeral review,
mapping, batch entry, find, one explicit browser-local draft, and A7 local file
import; none lets candidate material bypass the competitor CSV or feedback
TXT/CSV paths or makes approval for mapping equivalent to accepted evidence.

## Explicit non-goals

Phase 4C-B1 does not implement or approve:

- Runtime source collection.
- Source adapters or connectors.
- Crawlers, scraping, or live research.
- Steam support, SteamDB support, official Steam API support, or SteamKit
  support.
- API keys, SDK dependencies, or network behavior.
- URL fetching, URL validation, or source freshness tracking.
- Source credibility scoring, source ranking, upload diagnostics, validation
  scoring, acceptance scoring, or dataset readiness scoring.
- Backend/API runtime, FastAPI, Docker, auth, routes, endpoints, or API schemas.
- Streamlit load/rerun or broader persistence beyond the C1 metadata panel.
- CLI load/rerun beyond the C2 metadata commands.
- Generated snapshot retention.
- Copied raw input retention.
- Provider expansion.
- Analyzer changes.
- Markdown report output changes.
- Public JSON export shape/schema changes.
- Tag actions.

## Acceptance criteria for future references

Docs that cite Phase 4C-B1 should preserve these facts:

1. Source candidates are not accepted evidence.
2. Accepted evidence still means normalized `cmp-*` / `fb-*` evidence in the
   current pipeline.
3. Human review state may exist as a separately approved bounded React-local
   mapping state, but it remains non-evidence and is not a backend/API or export
   contract.
4. Candidate mapping remains explicit and human-controlled; A7 import creates
   only unapproved Candidates.
5. Current `source_register` and `evidence_audit` meanings remain unchanged.
6. JSON schema remains `3c.3`.
7. Mock remains the default provider.
8. No runtime connector, crawler, URL fetching, backend/API runtime, persistence
   expansion, provider expansion, analyzer change, schema change, or tag action
   is approved.
9. Phase 4C-B2's broader assisted-workbench plan does not approve behavior beyond
   the separately implemented bounded subsets, and none creates accepted
   evidence, report sections, or JSON export fields.
