# Manual research packet workflow

## Purpose

This document defines the Phase 3D-A1 manual research packet workflow. It is a
planning/workflow artifact for real, human-gathered research material before it
enters the current app.

It is not current runtime behavior. It does not add packet import, packet
parsing, packet validation, Streamlit packet upload, CLI packet commands, report
sections, JSON fields, scoring, diagnostics, live collection, source adapters,
or crawler behavior.

## Status

Phase 3D-A1 is docs-only workflow consolidation. The current runtime remains the
bounded offline workflow that accepts custom competitor CSV plus player-feedback
TXT or feedback CSV, assigns normalized evidence IDs, and renders Markdown plus
JSON schema `3c.3`.

There is no packet importer, parser, validator, CLI command, Streamlit flow,
report section, JSON export field, source credibility scoring, source ranking,
input quality scoring, upload diagnostics, validation scoring, dataset
readiness scoring, URL fetching, URL validation, source freshness tracking, or
live data collection in this slice.

## Why this workflow exists

Before any future live source collection or connector work exists, the project
needs a safe evidence intake process for manually gathered research material.
The workflow makes the handoff from human research to current runtime inputs
explicit, reviewable, and bounded.

The main risk this workflow prevents is mixing source-unclear material, analyst
notes, source metadata, user-supplied project context, and generated
analysis/inference into one evidence bucket. Only observed source facts and
bounded source-backed excerpts should become current runtime evidence after
human review and conversion.

## End-to-end manual workflow

```text
gather bounded source material manually
  -> create research packet
  -> classify packet fields
  -> human review
  -> convert approved observed facts/excerpts into current inputs
  -> run current Streamlit Custom upload or CLI custom path
  -> review source register, evidence audit, evidence register, and report boundaries
  -> apply report acceptance review
```

Expanded workflow:

1. Gather real research material manually from bounded, known sources.
2. Create a human-prepared research packet using source-labeled fields.
3. Classify each packet field as observed source fact, source metadata,
   user-supplied project context, analyst note, or analysis/inference output.
4. Review the packet before conversion; exclude unclear, unsupported, private,
   sensitive, or out-of-scope material.
5. Convert only approved observed competitor facts and feedback excerpts into
   the current competitor CSV and player-feedback TXT/CSV inputs.
6. Run the current bounded runtime through Streamlit **Custom upload** or CLI
   `custom`.
7. Review the generated Source register, Evidence audit, Evidence register,
   Markdown report, and JSON export.
8. Use the Phase 3 acceptance framework as report-level review context.

## Roles and responsibilities

| Role | Responsibility |
| --- | --- |
| Analyst / preparer | Gathers bounded source material manually, creates the packet, labels sources, separates notes from observed facts, and proposes conversion into current input files. |
| Reviewer | Checks packet boundaries before conversion, confirms analyst notes are not treated as evidence, and reviews the app output after the current runtime runs. |
| Current app runtime | Accepts only the current competitor CSV plus feedback TXT/CSV and optional project context; assigns `cmp-*` and `fb-*`; renders source register, evidence audit, evidence register, Markdown, and JSON. |
| Future approved runtime slice | May implement new packet or connector behavior only after separate approval, architecture review, compliance-boundary review, tests, and documentation updates. |

## Boundary classification

| Category | Meaning | Current mapping | Evidence treatment |
| --- | --- | --- | --- |
| Observed source facts | Source-backed competitor facts or bounded player-feedback excerpts. | May map into competitor CSV fields or feedback TXT/CSV rows after human review. | Can become cited evidence only after normalization assigns `cmp-*` or `fb-*` IDs. |
| Source metadata | Labels, supplied URLs, source types, and source-handling notes that describe where material came from. | `source_label`, `source_url`, and `source_type` may map to current CSV fields; review notes do not. | Metadata helps group sources in the Source register but is not evidence by itself. |
| User-supplied project context | Target game, target market, platforms, genre, audience, and business question used to scope the run. | May map into existing title/context fields. | Scopes analysis only; it is not observed market evidence. |
| Analyst notes | Human interpretation, mapping notes, caveats, exclusions, reuse notes, and open questions. | Review-only unless rewritten into a source-backed observed field. | Not cited as evidence. |
| Analysis/inference outputs | Themes, sentiment labels, opportunities, risks, recommendation candidates, executive snapshot items, and other generated analysis. | Generated only after current inputs are processed. | Must remain labeled as analysis/inference and cited to resolved evidence where substantive. |

## Field handling rules

| Field | Classification | Current handling |
| --- | --- | --- |
| `source_label` | Source metadata | Required for current feedback TXT/CSV and competitor CSV. Keep stable and human-readable. |
| `source_url` | Source metadata | Maps to competitor CSV `source_url` or feedback CSV `source_url` when available. Do not place URLs into feedback TXT as a hidden URL field. |
| `source_type` | Source metadata | Maps to optional competitor CSV or feedback CSV `source_type`. It remains metadata, not source scoring or evidence by itself. |
| `excerpt` | Observed source fact when it is quoted, excerpted, or tightly paraphrased from a source | Maps to feedback TXT after the tab or feedback CSV `feedback`; competitor excerpts can support reviewed CSV fields but are not a separate current competitor CSV field. |
| `analyst_notes` | Analyst note | Review-only. Do not map as evidence, sentiment, source fact, or generated analysis. |
| `note_type` | Analyst note | Use for human labels such as `included_reason`, `excluded_reason`, `normalization_note`, or `open_question`; not a current runtime field. |
| `accessed_or_recorded_on` | Analyst note / review metadata | Useful for human review. It is not current source freshness tracking and does not map to current runtime fields. |
| `reuse_notes` | Analyst note | Review-only notes about whether material should be reused or excluded. Not evidence and not dataset readiness scoring. |
| `open_question` | Analyst note | Follow-up question for future human research. Not evidence, not report output, and not an app diagnostic. |

## Conversion to current runtime inputs

The research packet is a preparation layer. Current runtime inputs remain:

Competitor CSV:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

Optional competitor metadata:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url,source_type
```

Feedback TXT:

```text
<source label><TAB><feedback excerpt>
```

Feedback CSV:

```text
source_label,source_url,source_type,feedback
```

Do:

- Do map only source-backed competitor facts into competitor CSV.
- Do map bounded feedback excerpts into feedback TXT or feedback CSV.
- Do use feedback CSV when `source_url` or `source_type` should be preserved.
- Do use optional competitor `source_type` only when source-type metadata should
  be preserved for the Source register.
- Do keep packet notes and conversion decisions available for human review
  outside the current runtime inputs.

Do not:

- Do not put source URLs into feedback TXT as if TXT has a URL field.
- Do not map analyst notes as evidence.
- Do not pre-label sentiment as an observed fact.
- Do not treat source metadata as evidence by itself.
- Do not convert open questions, exclusions, or reuse notes into report facts.
- Do not imply that conversion creates packet validation, scoring, diagnostics,
  or dataset readiness assessment.

## Review gates

### Packet-level review before conversion

The reviewer checks that the packet is bounded, source-labeled, offline,
human-prepared, and separated by boundary classification. Unsupported material,
private or sensitive material, unclear source labels, and analyst-only notes
should be excluded before conversion.

This is a human review step, not runtime scoring, packet validation, upload
diagnostics, or dataset readiness assessment.

### Converted-input review before running current app

The reviewer checks the actual competitor CSV and feedback TXT/CSV that will be
uploaded or passed to CLI `custom`. Current format rules should be visible:
competitor CSV fields, optional competitor `source_type`, feedback TXT tab
separation, or feedback CSV source metadata.

This is a human review step, not automated validation scoring.

### Report-level review after app output

The reviewer checks whether the generated report keeps source-backed evidence,
source metadata, project context, analyst notes, and analysis/inference
separate. Review the Source register, Evidence audit, Evidence register,
Markdown report, and JSON export against the Phase 3 acceptance framework.

This is a human acceptance review step, not runtime acceptance scoring.

## How current runtime uses converted inputs

After a human converts approved packet material into current inputs:

- Normalization assigns stable `cmp-*` IDs to competitor records and `fb-*` IDs
  to player-feedback records.
- The Source register groups supplied source metadata and resolved evidence IDs
  from normalized competitor and feedback records.
- The Evidence audit maps generated outputs to resolved evidence citations. It
  is citation coverage, not scoring or diagnostics.
- The Evidence register exposes normalized source-backed competitor and
  feedback records for inspection.
- `analysis_trace` records safe reproducibility metadata such as provider,
  model, prompt contract, deterministic analyzer versions, and generation time.
  It is not evidence.
- Markdown and JSON outputs remain schema `3c.3` unless a future approved slice
  explicitly changes the export contract.

## Relationship to Phase 3 acceptance framework

Use [the Phase 3 acceptance framework](../../contracts/product/phase3_acceptance_framework.md) to review
whether future packet-related or source-related slices preserve evidence,
boundary, report/export, runtime, and documentation contracts.

This workflow document should not duplicate every acceptance detail. It links
the manual review gates to the framework: packet-level review before
conversion, converted-input review before app execution, and report-level review
after output.

The acceptance framework and this workflow are planning/review artifacts. They
do not add runtime scoring, diagnostics, packet validation, acceptance scoring,
or dataset readiness assessment.

## Relationship to Phase 3D-A2 manual research packet showcase

Use the [manual research packet showcase](manual_research_packet_showcase.md) as
an optional reviewer-facing closure for this workflow. It shows a compact
synthetic packet skeleton, boundary table, conversion examples, current Custom
upload / CLI custom run template, and output-review checklist.

The showcase is docs-only planning/showcase context. It does not add packet
import, parsing, validation, Streamlit packet support, CLI packet commands,
report output changes, JSON/schema changes, scoring, diagnostics, source
adapters, crawler behavior, URL fetching, URL validation, source freshness
tracking, persistence, backend/API behavior, or production deployment.

## Relationship to future Phase 4 / source connectors

This workflow prepares the evidence model for future data source strategy and
connector contracts by clarifying how real research material should be
classified, reviewed, and converted before it reaches the current runtime.

Use the [Phase 4-A0 data source strategy](../../contracts/product/phase4_data_source_strategy.md) as the
next planning bridge from manual packet workflow to future source category,
collection-mode, lifecycle, compliance, and connector-contract decisions. Use
the [Phase 4A-A1 source connector contract and collection policy](../../contracts/sources/source_connector_contract.md)
as the follow-on planning layer for future connector/review fields, source
collection policy, human review states, exclusion states, and evidence mapping.

Neither document implements source connectors, crawler behavior, source adapters, URL
fetching, URL validation, source freshness tracking, persistence, backend/API
separation, production deployment, or live data collection. Source adapter and
crawler architecture remain future planning topics after this manual workflow
layer is clear and after a separate approved runtime slice exists.

## Explicit non-goals

This workflow does not add or approve:

- Packet import.
- Packet parser.
- Packet validator.
- Streamlit packet upload.
- CLI packet command.
- Report output changes.
- JSON export shape changes.
- JSON schema changes.
- Source credibility scoring.
- Source ranking.
- Input quality scoring.
- Upload diagnostics.
- Validation scoring.
- Dataset readiness scoring.
- Live scraping.
- Crawler execution.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source adapters.
- Provider expansion.
- Analyzer changes.
- Persistence.
- Background jobs.
- FastAPI.
- Docker.
- Production deployment.
- GTM strategy.
- Localization advice.
- Market sizing.
- Revenue forecasting.
- Launch guidance.
- Full strategy recommendations.
