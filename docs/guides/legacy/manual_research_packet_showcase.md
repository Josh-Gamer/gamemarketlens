# Manual research packet showcase

## Purpose and status

This document is the Phase 3D-A2 manual research packet showcase closure. It is
a docs-only reviewer guide that demonstrates how the existing Phase 3 manual
research packet format and workflow can be reviewed end to end before and after
the current runtime runs.

It is not runtime behavior. It does not add packet import, a packet parser, a
packet validator, a CLI packet command, Streamlit packet upload, a JSON field, a
report section, scoring, diagnostics, crawler behavior, source adapters, URL
fetching, URL validation, source freshness tracking, persistence, a backend/API,
or production deployment.

Use this guide after reading the [manual research packet format contract](../../contracts/reports/research_packet_format.md),
the [manual research packet workflow](research_packet_workflow.md), and the
[Phase 3 acceptance framework](../../contracts/product/phase3_acceptance_framework.md). Those documents
define the packet shape, human workflow, and review criteria. This showcase ties
them together as a compact reviewer-facing example.

## Showcase flow

```text
manually gathered source material
  -> human-prepared research packet
  -> packet-level human review
  -> converted competitor CSV and feedback TXT/CSV
  -> current runtime through Streamlit Custom upload or CLI custom
  -> review Source register, Evidence audit, Evidence register, Markdown, JSON
  -> report acceptance review
```

The packet is a preparation and review layer. The current app still runs only
after a human converts approved observed facts and excerpts into the existing
custom competitor CSV plus feedback TXT/CSV inputs.

## Example packet skeleton

The example below is synthetic, compact, and illustrative. It is not a
representative market dataset, does not use long copyrighted excerpts, and does
not include private or sensitive data.

```yaml
packet_header:
  packet_title: "Synthetic action RPG positioning packet"
  prepared_by: "Analyst"
  prepared_on: "2026-07-03"
  packet_scope: "Small manually gathered packet for current custom upload demo"
  intended_runtime_path: "Current Streamlit Custom upload or CLI custom"

user_supplied_project_context:
  target_game_or_concept: "Mythic Forge"
  target_market: "North America"
  platforms: "PC; PlayStation; Xbox"
  genre: "Action RPG"
  audience: "Players interested in replayable combat and progression"
  business_question: "Which supplied positioning signals and risks should be reviewed?"
  context_notes: "User-provided scope only; not observed market evidence."

competitor_source_notes:
  - competitor_name: "Example Rival A"
    genre: "Action RPG"
    platforms: "PC; PlayStation"
    positioning: "Replayable dungeon combat with build experimentation"
    differentiators: "Weapon crafting; rotating challenge rooms"
    source_label: "Synthetic competitor page A"
    source_url: "https://example.invalid/rival-a"
    source_type: "official page"
    excerpt: "Short synthetic paraphrase of the supplied positioning."
    analyst_notes: "Keep concise before conversion; do not add unsupported metrics."

player_feedback_excerpts:
  - source_label: "Synthetic review excerpt 1"
    source_url: "https://example.invalid/review-1"
    source_type: "review excerpt"
    excerpt: "Combat variety made repeated runs feel different."
    excerpt_context: "Bounded synthetic excerpt for review only."
    analyst_notes: "Potential run-variety signal; do not pre-label sentiment."

source_label_register:
  - source_label: "Synthetic competitor page A"
    source_type: "official page"
    source_url: "https://example.invalid/rival-a"
    accessed_or_recorded_on: "2026-07-03"
    reuse_notes: "Can support one competitor CSV row after review."
  - source_label: "Synthetic review excerpt 1"
    source_type: "review excerpt"
    source_url: "https://example.invalid/review-1"
    accessed_or_recorded_on: "2026-07-03"
    reuse_notes: "Can map to feedback CSV if metadata should be preserved."

analyst_notes_and_exclusions:
  - note_type: "excluded_reason"
    note: "Excluded an unsupported pricing claim because no source-backed value was supplied."
  - note_type: "open_question"
    note: "Gather more source-backed feedback before making any launch decision."
```

## Boundary classification

| Category | What it means in the packet | Current runtime treatment |
| --- | --- | --- |
| Observed source facts | Source-backed competitor facts and bounded player-feedback excerpts. | Can become cited evidence only after conversion and normalization assigns `cmp-*` or `fb-*` IDs. |
| Source metadata | Source labels, supplied URLs, and source types. | Can be preserved in current CSV fields and grouped in the Source register; not evidence by itself. |
| User-supplied project context | Target game, market, platforms, genre, audience, and business question. | Scopes the run through existing context fields; not observed market evidence. |
| Analyst notes | Human caveats, mapping notes, exclusions, reuse notes, `open_question`, and `accessed_or_recorded_on`. | Human review metadata only; not runtime evidence, not freshness tracking, not scoring, and not diagnostics. |
| Analysis/inference outputs | Themes, sentiment, opportunities, risks, recommendation candidates, and executive snapshot items generated by the app. | Created only after current inputs run; must remain labeled as analysis/inference and cited where substantive. |

`analyst_notes`, `reuse_notes`, `open_question`, and
`accessed_or_recorded_on` help humans review the packet. They are not runtime
evidence, source freshness tracking, source credibility scoring, input quality
scoring, upload diagnostics, validation scoring, or dataset readiness
assessment.

## Conversion examples

Current competitor CSV fields:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url,source_type
Example Rival A,Action RPG,PC; PlayStation,Replayable dungeon combat with build experimentation,Weapon crafting; rotating challenge rooms,Synthetic competitor page A,https://example.invalid/rival-a,official page
```

Feedback TXT keeps only the source label and excerpt. Do not place `source_url`
inside feedback TXT as a hidden URL field.

```text
Synthetic review excerpt 1<TAB>Combat variety made repeated runs feel different.
```

Feedback CSV should be used when feedback source metadata should be preserved:

```text
source_label,source_url,source_type,feedback
Synthetic review excerpt 1,https://example.invalid/review-1,review excerpt,Combat variety made repeated runs feel different.
```

`source_type` is optional metadata. It is not an evidence ID, source score,
diagnostic, ranking, or readiness signal. Runtime evidence IDs are still the
normalized `cmp-*` and `fb-*` IDs assigned after conversion.

## Review checklist

### Packet-level human review before conversion

- Confirm the packet is bounded, source-labeled, offline, and human-prepared.
- Confirm observed source facts, source metadata, project context, analyst
  notes, and possible future analysis ideas are separated.
- Exclude unsupported, private, sensitive, unclear, or out-of-scope material.
- Confirm the packet does not claim representative market coverage.

This gate is human review only. It is not runtime scoring, diagnostics, packet
validation, or dataset readiness assessment.

### Converted-input human review before current app run

- Check that competitor CSV fields match the current format, including optional
  `source_type` only when metadata should be preserved.
- Check that feedback TXT uses `<source label><TAB><feedback excerpt>`.
- Check that feedback CSV uses `source_label,source_url,source_type,feedback`
  when feedback metadata should be preserved.
- Keep analyst notes, exclusions, reuse notes, and open questions outside the
  current runtime inputs.

This gate is human review only. It is not automated validation scoring, upload
diagnostics, packet validation, or dataset readiness assessment.

### Report-level human review after output

- Inspect the Source register for supplied source metadata grouping, not source
  credibility scoring.
- Inspect the Evidence audit for citation coverage, not diagnostics or
  readiness scoring.
- Inspect the Evidence register for normalized source-backed records.
- Inspect Markdown and JSON for boundary labels and resolved `cmp-*` / `fb-*`
  citations.
- Use the Phase 3 acceptance framework for final reviewer decision context.

This gate is human acceptance review only. It is not runtime acceptance scoring,
diagnostics, packet validation, or dataset readiness assessment.

## How to run the current runtime after conversion

After a human converts approved packet material into the current input files,
run the existing Streamlit **Custom upload** path or CLI `custom` path. This
showcase document is not imported by the app.

From the repository root, enter `backend/` before using the CLI template:

```powershell
cd backend
python -m game_market_intel.cli custom --title "Mythic Forge" --target-market "North America" --platforms "PC; PlayStation; Xbox" --genre "Action RPG" --audience "Players interested in replayable combat and progression" --business-question "Which supplied positioning signals and risks should be reviewed?" --competitors converted-competitors.csv --feedback converted-feedback.csv --markdown-out packet-showcase-report.md --json-out packet-showcase-report.json
```

Use `converted-feedback.txt` instead of `converted-feedback.csv` when feedback
source URLs and source types do not need to be preserved.

## What reviewers inspect in output

- Source register: supplied source metadata grouping for normalized evidence
  IDs, not source credibility scoring, source ranking, diagnostics, validation
  scoring, or readiness assessment.
- Evidence audit: citation coverage map for generated outputs, not diagnostics,
  acceptance scoring, or dataset readiness scoring.
- Evidence register: normalized source-backed competitor and feedback records
  with inspectable `cmp-*` and `fb-*` IDs.
- `analysis_trace`: safe reproducibility metadata, not evidence and not part of
  the evidence audit.
- Markdown: boundary labels that distinguish supplied context, source-backed
  records, and analysis/inference outputs.
- JSON: schema `3c.3` unless a future approved slice changes the export
  contract and explicitly discusses a schema update.

## Relationship to future productization

This showcase is a bridge before future Phase 4 data source strategy and source
connector contracts. It demonstrates workflow discipline from manual research
material to current evidence-backed output without changing the current
runtime.

The [Phase 4-A0 data source strategy](../../contracts/product/phase4_data_source_strategy.md) continues
that bridge as docs-only planning for future source categories, collection
modes, source lifecycle, compliance boundaries, and connector contract
prerequisites. The [Phase 4A-A1 source connector contract and collection policy](../../contracts/sources/source_connector_contract.md)
continues it with planning-only connector/review fields, source collection
policy, human review states, exclusion states, and evidence mapping policy.
Neither document is source collection or runtime behavior.

Crawler architecture, source adapters, URL fetching, URL validation, source
freshness tracking, persistence, backend/API separation, and production
deployment remain future planning topics. They require separate planning,
architecture review, compliance-boundary review, and a separately approved
implementation slice before any runtime work begins.
