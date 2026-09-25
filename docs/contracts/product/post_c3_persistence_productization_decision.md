# Post-C3 persistence/productization decision checkpoint

## Purpose and status

This document is the Phase 4B-D0 post-C3 persistence/productization decision
checkpoint.

It is a docs-only decision and checkpoint planning slice after the Phase 4B-C2
CLI-first local persistence UX and the Phase 4B-C3 CLI persistence contract
hardening tests.

It changes no runtime behavior, Python source, tests, CLI behavior, Streamlit
behavior, report output, JSON export shape, JSON schema, provider behavior,
analyzer behavior, source connectors, backend/API behavior, deployment, or tags.

Phase 4B-D0 records the post-C3 baseline, compares reasonable next directions,
and preserves the approval gate. D0 did not itself approve Phase 4B-D1 or any
runtime implementation slice.

Phase 4B-D1 was later chosen as a docs-only follow-up after D0. It consolidates
source-intake planning references and codifies ChatGPT Project Sources budget
policy. It does not change the D0 recommendation against proceeding directly to
runtime implementation, and it does not approve Streamlit load/rerun, CLI
load/rerun, backend/API behavior, source connectors, deployment, schema
changes, or other runtime work.

Phase 4B-D2 selects the D0 Option C path after D1 as docs-only CLI persistence
reviewer polish. It improves discovery of the existing C2/C3 CLI persistence
commands without changing runtime behavior or approving Streamlit load/rerun,
CLI load/rerun, backend/API behavior, source connectors, deployment, schema
changes, or any runtime implementation slice.

Phase 4B-D3 selects the Route 3 stop/consolidate path after D2 as docs-only
reviewer baseline consolidation. It is compatible with D0's recommendation not
to proceed directly to runtime implementation. It reduces repeated planning-doc
links, keeps detailed docs as deep-dive references, and freezes further
source-intake and persistence planning expansion until a separately approved
backend/API planning slice or source connector pre-approval slice is selected.
It does not approve runtime behavior, backend/API behavior, source connectors,
Streamlit load/rerun, CLI load/rerun, deployment, schema changes, or any other
implementation slice.

After D3, the user selected the source connector pre-approval path for
Steam/store planning as Phase 4C-A0. That selection does not expand persistence
planning and does not approve runtime source connector implementation.

Phase 4C-A1 later adds only docs-only governance / workflow clarification for
future ChatGPT web Git follow-through prompts. Phase 4C-A2 later adds a
docs-only scope-boundary / runtime-gate audit after Phase 4C-A0 and Phase
4C-A1. It pauses Steam/store planning at the source connector pre-approval level
for now and does not approve runtime source connector implementation.

Phase 4C-A3 later selects the D0 Option D path as docs-only backend/API boundary
planning. It remains separate from persistence implementation, source connectors,
FastAPI, Docker, auth, deployment, schema changes, and runtime work. Phase
4C-A4 later selects docs-only reviewer/demo/portfolio polish after A3; it does
not change the D0 recommendation against proceeding directly to runtime
implementation.

Phase 4C-B0 later records the final A4 authority sync and selects Source Intake
/ Evidence Review Layer as the next productization direction. B0 is compatible
with D0's recommendation not to proceed directly to runtime implementation. It
does not approve persistence expansion, Streamlit load/rerun, CLI load/rerun,
backend/API runtime, source connectors, deployment, schema changes, or tags.

Phase 4C-B1 later adds docs-only Source Candidate Lifecycle / Evidence Review
Planning. It clarifies that source candidates are not accepted evidence, accepted
evidence still means normalized `cmp-*` / `fb-*` records, human review state is
conceptual only, candidate mapping is manual / planning-level only, and current
`source_register` and `evidence_audit` meanings remain unchanged.

Phase 4C-C1 later approves and implements only the first narrow Streamlit local
project records subset: Custom upload-only, explicit-root save/list/view/delete
metadata for completed runs through the existing project persistence service. It
does not approve Streamlit load/rerun, full project management, generated
snapshots, copied raw inputs, backend/API behavior, source connectors, report
changes, public JSON export changes, schema changes, or tags. Phase 4C-C2 later
hardens Streamlit/CLI local-records wording and tests over the existing C1/C2
metadata-only surfaces without expanding persistence behavior.

## Current post-C3 baseline

Phase 4B-B1 provides the internal reference-only filesystem JSON storage
foundation. It stores explicit-root project manifests and storage-internal run
records for local single-user persistence infrastructure. It is not a Streamlit
or CLI project management surface.

Phase 4B-B2 provides the internal `ProjectPersistenceService` facade over the
B1 storage foundation. It gives code one internal boundary for project manifest
and run-record CRUD. It does not add user-facing project save/load UX, durable
generated snapshot management, copied raw input retention, or public export
fields.

Phase 4B-C0 provides docs-only local project persistence UX contract planning.
It defines how future separately approved Streamlit or CLI persistence UX could
expose the B1/B2 foundation while preserving reference-only retention,
path-safe errors, and schema/export boundaries.

Phase 4B-C2 provides the first narrow user-facing persistence surface: CLI,
explicit opt-in persistence for completed `custom` runs through
`--save-project --project-storage-root <path>`, plus `projects list`,
`projects show`, and `projects delete` over the same explicit storage root.

Phase 4B-C3 provides test-only CLI persistence contract hardening over the C2
surface. It confirms the explicit opt-in behavior, explicit storage-root
requirement, public Markdown/JSON export isolation, reference-only stored
records, path-safe privacy expectations, and non-goal guards.

Phase 4C-C1 provides the first narrow Streamlit metadata persistence surface: a Custom
upload-only optional local project records panel for explicit-root
save/list/view/delete metadata after a completed run. Phase 4C-C2 provides a
small UX/parity hardening pass over C1 Streamlit wording and C2 CLI terminology
for the same metadata-only records.

Project load/rerun, full project management, generated Markdown/JSON snapshot
retention, copied raw input retention, backend/API behavior,
crawlers/source connectors, source freshness tracking, source scoring, provider
expansion, analyzer expansion, deployment, and public JSON/schema changes remain
unimplemented.

The current public JSON schema remains `3c.3`. Mock remains the default
provider.

## What C2/C3 now prove

- CLI persistence is explicit opt-in behavior for completed `custom` runs.
- CLI persistence requires an explicit `--project-storage-root <path>`.
- Stored project records retain input references and display-safe metadata
  rather than copied raw input bytes.
- Project and run metadata can be displayed without exposing private raw
  payloads, raw provider responses, complete prompts, credentials, or public
  export fields.
- Public Markdown and JSON exports remain isolated from storage-internal project
  manifests and run records.
- Path-safe and privacy-boundary expectations are part of the contract for
  storage roots, project IDs, input references, errors, and displayed metadata.
- Offline contract coverage protects the C2 CLI persistence surface and its
  non-goals without live providers, network calls, source connectors, or
  deployment.

Phase 4C-C1 later proves the same metadata-retention principle can be exposed in
Streamlit Custom upload mode without creating a second analysis path, retaining
raw uploads, storing generated exports, or changing public report/JSON output.
Phase 4C-C2 later tightens the user-facing language and offline tests around
that boundary; it remains metadata-only hardening rather than load/rerun or
snapshot retention.

## What remains intentionally unapproved

- Streamlit project load/rerun or full project management beyond the C1 metadata panel.
- CLI project load/rerun or full project management beyond the C2 metadata commands.
- Generated Markdown or JSON snapshot retention.
- Copied raw input retention.
- Review-state or exclusion-state workflows.
- Backend/API behavior.
- Source connectors, crawlers, scraping, source APIs, or third-party data
  integrations.
- Deployment, Docker, FastAPI, background jobs, multi-user auth, or production
  operations.
- Provider expansion or analyzer expansion.
- Public Markdown report output changes.
- Public JSON export shape or schema changes.
- Tag creation, movement, deletion, recreation, or push.

## Candidate next directions

| Option | Benefit | Risk | Recommended decision |
| --- | --- | --- | --- |
| A: stop persistence work for now and do documentation/demo polish | Preserves the safe C2/C3/C1 checkpoint and improves reviewer clarity without broadening runtime scope. | Does not advance project persistence UX beyond the approved metadata subsets. | Acceptable if the next goal is portfolio clarity rather than productization depth. |
| B: Streamlit local persistence UX feasibility refinement, docs-only | Clarifies whether Streamlit should expose project save/list/load concepts before any UI code exists. | Could blur C0 planning with implementation unless kept explicitly feasibility-only. | Safest next persistence-track planning slice if persistence continues. |
| C: CLI persistence demo/readme polish, docs-only | Makes the shipped C2 CLI persistence surface easier for reviewers to discover and try. | Can overemphasize persistence relative to the bounded demo if wording is too broad. | Good small docs-only alternative when the goal is reviewer usability. |
| D: backend/API boundary planning, docs-only | Separates future API contracts from current CLI/Streamlit delivery before any FastAPI or service split is proposed. | Too broad if combined with persistence implementation or source connectors. | Plausible later, but should remain separate from persistence implementation. |
| E: source connector runtime pre-planning, docs-only | Prepares source-family/runtime approval questions without implementing collectors. | Higher risk of implying live collection, URL fetching, freshness tracking, or source scoring. | Defer unless the next track is source-intake planning rather than persistence. |
| F: runtime implementation such as Streamlit load/rerun or broader project management | Would increase local project UX depth. | Highest risk: could add new retention, privacy, schema/export, UI, and test obligations before the checkpoint is fully reviewed. | Do not proceed directly from the approved metadata subsets without a separately approved, tightly scoped slice. |

## Recommended decision

Do not proceed directly from C3 to runtime implementation.

If the persistence track continues beyond C1, the safest next step is a small
scoping slice that evaluates whether Streamlit load/rerun or broader project
management is worth implementing, what it would and would not expose, how it
would preserve the existing analysis path, and what runtime tests and
documentation updates would be needed if implementation is later approved.

After D0, the approved Phase 4B-D1 was instead selected as docs-only
source-intake planning index and ChatGPT Project Sources budget policy work.
That D1 choice is compatible with the D0 recommendation because it does not
proceed directly to runtime implementation.

After D1, Phase 4B-D2 selects Option C as a small docs-only reviewer-polish
slice for the existing CLI persistence path. That D2 choice is also compatible
with the D0 recommendation because it documents how to try the existing C2/C3
surface and does not add or approve new runtime behavior.

After D2, Phase 4B-D3 selects Route 3: stop and consolidate. That D3 choice is
compatible with the D0 recommendation because it improves reviewer clarity and
freezes further source-intake and persistence planning expansion instead of
proceeding to runtime implementation. Likely future priorities may be a
backend/API boundary planning slice or a source connector pre-approval slice, but
neither is approved by D3.

After D3, Phase 4C-A0 selects source connector pre-approval planning for public
Steam / store app pages. It remains docs-only planning and does not approve
source connector runtime behavior, backend/API behavior, or persistence
expansion.

After Phase 4C-A1, Phase 4C-A2 audits the 4C boundary and pauses Steam/store
planning at the pre-approval level. Public Steam / store app pages remain the
selected first source family for pre-approval planning, but no Steam support,
source connector, source adapter, crawler, URL fetching/validation, source
freshness tracking, or source scoring exists.

Phase 4C-A3 selects the D0 Option D path as docs-only backend/API boundary
planning. It records that a future backend/API, if separately approved later,
should wrap existing shared service concepts rather than create a second
analysis path. It remains separate from FastAPI, Docker, auth, deployment,
Streamlit load/rerun, CLI load/rerun, source connectors, schema changes, and
any runtime implementation. Phase 4C-A4 selects docs-only demo / reviewer /
portfolio polish after A3, and it must not claim capabilities that are not
implemented.

Phase 4C-B0 selects Source Intake / Evidence Review Layer as the next
productization direction after A4. Phase 4C-B1 narrows that direction to the
source-candidate lifecycle before accepted evidence. This remains planning-only
work, not persistence expansion or backend/API runtime implementation.

## Approval gate after D0

Phase 4B-D0 did not itself approve Phase 4B-D1, Phase 4B-D2, or Phase
4B-D3 and does not approve any runtime work. Phase 4B-D1 is approved only as a
docs-only source-intake planning index and ChatGPT Project Sources budget policy
follow-up. Phase 4B-D2 is approved only as docs-only CLI persistence reviewer
polish over the existing C2/C3 surface. Phase 4B-D3 is approved only as
docs-only reviewer baseline consolidation over the existing docs and runtime
surface.

Phase 4C-A0 is approved only as docs-only Steam/store source connector
pre-approval planning. Phase 4C-A1 is approved only as docs-only governance /
workflow clarification. Phase 4C-A2 is approved only as docs-only
scope-boundary / runtime-gate audit and does not approve runtime source
connector implementation, backend/API behavior, or any runtime implementation.
Phase 4C-A3 is approved only as docs-only backend/API boundary planning and does
not approve FastAPI, Docker, auth, deployment, routes, concrete API endpoints,
API request/response schemas, source connectors, Streamlit load/rerun, CLI
load/rerun, schema changes, backend/API runtime behavior, or any runtime
implementation. Phase 4C-A4 is approved only as docs-only
reviewer/demo/portfolio polish and does not approve runtime behavior, source
connectors, backend/API runtime behavior, schema changes, Streamlit
load/rerun, CLI load/rerun, provider expansion, analyzer changes, or tag
actions. Phase 4C-B0 is approved only as docs-only A4 authority sync and Source
Intake / Evidence Review Layer productization decision checkpoint work. It does
not approve runtime source collection, connectors, backend/API runtime,
persistence expansion, schema changes, provider expansion, analyzer changes, or
tag actions. Phase 4C-B1 is approved only as docs-only Source Candidate
Lifecycle / Evidence Review Planning. It does not approve runtime source
collection, connectors, crawlers, URL fetching/validation, source scoring,
backend/API runtime, persistence expansion beyond C1/C2 metadata surfaces,
schema changes, provider expansion, analyzer changes, report output changes,
public JSON export changes, or tag actions.

Any future runtime or implementation slice requires explicit user approval and
a bounded scope. Implementation slices additionally require offline tests, docs
updates, privacy review, export/schema review, and the standard quality gates.

Future work must continue to keep internal storage records, user-facing
metadata persistence surfaces, public Markdown/JSON exports, and future-only
productization planning separate. Phase 4C-C2 does not change that separation;
it only makes the existing metadata-only surfaces clearer and better tested.

## Documentation and verification expectations

Documentation that references Phase 4B-D0 must keep current runtime behavior
separate from planning and future-only behavior. It may describe C2/C3/C1 as
safe metadata persistence checkpoints, but it must not claim project load/rerun,
generated snapshot retention, copied raw input retention, backend/API behavior,
source connectors, deployment, or schema changes.

The standard quality gate remains:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
git diff --check
```
