# Source intake productization decision checkpoint

## Purpose and status

This document is Phase 4C-B0: A4 authority sync and Source Intake
productization decision.

It is docs-only. It records the final Phase 4C-A4 authority sync and selects
Source Intake / Evidence Review Layer as the next productization direction after
Phase 4C-A4.

It changes no runtime behavior, Python source, tests, dependencies, CLI
behavior, Streamlit behavior, Markdown report output, JSON export shape/schema,
provider behavior, analyzer behavior, source connector/crawler behavior,
backend/API behavior, deployment behavior, persistence behavior, or tags.

Phase 4C-B2 follows B1 as docs-only Assisted Manual Source Intake / Review
Workbench Planning. It keeps B0/B1 boundaries intact and does not approve
runtime workbench behavior, source collection, connectors, backend/API runtime,
schema changes, report/export changes, provider expansion, analyzer changes, or
tags.

## Baseline

Phase 4C-A4 completed on 2026-07-07 in branch
`codex/phase-4c-a4-reviewer-demo-polish` as docs-only reviewer/demo/portfolio
polish after Phase 4C-A3.

Final A4 pushed state:

- Latest pushed `origin/main`:
  `311434663f8d757ae1b2714105a40774bb44586c`.
- Phase 4C-A4 implementation/docs commit:
  `40e02b3abc2b9cab9bd9af734155b37031f360df`.
- Phase 4C-A4 post-push status correction / latest main:
  `311434663f8d757ae1b2714105a40774bb44586c`.
- Phase 4C-A4 fast-forward merge:
  `Updating 0f2323d..40e02b3` / `Fast-forward`.
- First push: `0f2323d..40e02b3 main -> main`.
- Second push: `40e02b3..3114346 main -> main`.
- Final local `main`, local `origin/main`, and remote `origin/main` all point
  to `311434663f8d757ae1b2714105a40774bb44586c`.

Current public JSON schema remains `3c.3`. Mock remains the default provider.

`v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

No tag was created, moved, deleted, recreated, or pushed.

## Phase 4C-B0 final pushed baseline

Phase 4C-B0 final pushed state:

- Latest pushed `origin/main`:
  `58be55c3f2df718cfed11c49aeebeac17e92937a`.
- Phase 4C-B0 implementation/docs commit:
  `b644b284d6bbabbf996bd4e86e1e9d4f1bb45cc4`.
- Phase 4C-B0 post-push status correction / latest main:
  `58be55c3f2df718cfed11c49aeebeac17e92937a`.
- Phase 4C-B0 fast-forward merge:
  `Updating 3114346..b644b28` / `Fast-forward`.
- First push: `3114346..b644b28 main -> main`.
- Second push: `b644b28..58be55c main -> main`.
- Final local `main`, local `origin/main`, and remote `origin/main` all point to
  `58be55c3f2df718cfed11c49aeebeac17e92937a`.

Current public JSON schema remains `3c.3`. Mock remains the default provider.

`v0.5-portfolio-demo` was not moved and still peels to
`cadd587c563d4c0af7eabece190b13a1dcdec899`.

No tag was created, moved, deleted, recreated, or pushed.

## Decision

Select Source Intake / Evidence Review Layer as the next productization track
after Phase 4C-A4.

The project is not limited to portfolio or interview use. The long-term
direction remains a real Game Market Intelligence / Research Agent, developed
through separately approved, bounded slices.

The next productization bottleneck is not a backend/API wrapper or persistence
expansion. The next bottleneck is the safe lifecycle for source-candidate
material before it becomes accepted evidence.

## Rationale

The current runtime already has a strong evidence contract:

- Stable `cmp-*` and `fb-*` IDs.
- Citation validation.
- Evidence audit.
- Source register.
- `analysis_trace`.
- `executive_snapshot`.
- JSON schema `3c.3`.

Future source material must not automatically become evidence.

Source candidates need provenance, compliance/boundary checks, human review
states, exclusion handling, and approved mapping before entering current
competitor CSV / feedback TXT/CSV inputs or a future approved equivalent.

Backend/API remains future service-wrapper planning. It should not be the next
implementation focus before the source-candidate lifecycle is clearer.

Streamlit load/rerun or broader persistence beyond the C1 metadata panel, CLI
load/rerun beyond the C2 metadata commands, generated snapshots, and copied raw
input retention remain unapproved.

## Explicit non-goals

Phase 4C-B0 does not add or approve:

- Runtime source collection.
- Source adapters/connectors.
- Crawlers or scraping.
- Steam support.
- SteamDB support.
- Official Steam API support.
- SteamKit support.
- API key handling or SDK dependencies.
- Network behavior.
- URL fetching or URL validation.
- Source freshness tracking.
- Source credibility scoring, source ranking, upload diagnostics, validation
  scoring, or dataset readiness scoring.
- Backend/API runtime behavior.
- FastAPI, Docker, auth, deployment, background jobs, routes, endpoints, or
  concrete API request/response schemas.
- Streamlit load/rerun or broader persistence beyond the C1 metadata panel.
- CLI load/rerun beyond the C2 metadata commands.
- Generated snapshot retention.
- Copied raw input retention.
- Provider expansion.
- Analyzer changes.
- Markdown report output changes.
- Public JSON export shape/schema changes.
- Tag creation, movement, deletion, recreation, or push.

## Phase 4C-B1 follow-up

Phase 4C-B1 has been added as docs-only Source Candidate Lifecycle / Evidence
Review Planning in
`docs/source_candidate_lifecycle_evidence_review_planning.md`.

B1 defines the conceptual lifecycle only:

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

B1 clarifies that source candidates are not accepted evidence. Accepted evidence
still means normalized current-pipeline `cmp-*` / `fb-*` evidence. Human review
state is conceptual planning vocabulary only, candidate mapping is manual /
planning-level only, and current `source_register` and `evidence_audit` meanings
remain unchanged.

B1 does not implement connectors, URL fetching, Steam support, schema changes,
backend/API runtime, persistence expansion, provider expansion, analyzer changes,
report output changes, public JSON export changes, or tags.

## Phase 4C-B2 follow-up

Phase 4C-B2 has been added as docs-only Assisted Manual Source Intake / Review
Workbench Planning in
`docs/assisted_manual_source_intake_review_workbench_planning.md`.

B2 defines a future assisted manual workbench concept only:

```text
human analyst observes or pastes source material
-> create source candidate note/card
-> capture provenance context
-> add boundary / reuse / quote notes
-> assign planning-only review state
-> decide exclusion, deferral, competitor mapping, or feedback mapping
-> manually convert approved material into current competitor CSV or feedback TXT/CSV
-> current pipeline normalizes records into cmp-* / fb-* evidence
-> existing analysis / source_register / evidence_audit / report / JSON export
```

B2 preserves the B1 rule that source candidates are not accepted evidence.
Approval for mapping is not evidence acceptance, candidate attributes are not a
runtime schema, and current `source_register` and `evidence_audit` meanings
remain unchanged.

B2 does not implement a runtime workbench, candidate registry, review queue,
persistence layer, connectors, URL fetching, Steam support, schema changes,
backend/API runtime, provider expansion, analyzer changes, report output
changes, public JSON export changes, or tags.
