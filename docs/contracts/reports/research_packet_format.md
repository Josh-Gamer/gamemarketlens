# Manual research packet format contract

## Purpose

This document is the Phase 3B-A1 manual research packet format contract. It is
a planning and template artifact only. It does not implement a packet importer,
parser, validator, Streamlit flow, CLI command, report section, JSON field, or
provider behavior.

The current runtime behavior remains a bounded input workflow: competitor CSV
records, player-feedback TXT lines or feedback CSV rows, optional project
context fields, deterministic analysis, Markdown output, and JSON schema
`3c.3`.

The goal of this packet format is to make future manually gathered inputs
easier to inspect, reuse, and review before a human converts them into the
existing bounded competitor CSV and feedback TXT/CSV inputs. It is not live
scraping, automated market
research, representative market data, input quality scoring, upload diagnostics,
validation scoring, or dataset readiness scoring.

For future slice review criteria, use the
[Phase 3 acceptance framework](../product/phase3_acceptance_framework.md). It is a
planning/review-only checklist for preserving evidence, boundary, report/export,
runtime, and documentation contracts; it does not add packet import, parsing,
validation, diagnostics, scoring, or dataset readiness assessment.

## Relationship to manual workflow

This format contract defines recommended packet sections and fields. The
[manual research packet workflow](../../guides/legacy/research_packet_workflow.md) explains the
end-to-end human process around the format: manually gathered research material,
human-prepared packet, packet review, conversion into current competitor CSV and
feedback TXT/CSV inputs, current bounded runtime execution, and report
acceptance review.

For a compact reviewer-facing closure example, use the
[manual research packet showcase](../../guides/legacy/manual_research_packet_showcase.md). It shows
how a synthetic packet can move through human review, conversion into current
inputs, current runtime output review, and acceptance review without adding
runtime behavior.

Neither document adds packet import, parsing, validation, Streamlit packet
upload, CLI packet commands, scoring, diagnostics, source adapters, crawler
behavior, report output changes, JSON/schema changes, or other runtime behavior.

## Packet principles

- Keep the packet human-prepared, bounded, offline, source-labeled, and
  reviewable.
- Preserve where each excerpt or source note came from before it is mapped into
  the current input files.
- Separate observed source facts, user-supplied project context, analyst notes,
  and analysis/inference outputs.
- Treat small packets as illustrative supplied inputs, not representative
  market research.
- Keep analyst notes outside observed facts unless a note is backed by a
  specific source label and excerpt.
- Do not add runtime capability by documenting the packet. A future approved
  implementation slice would be required before any importer or UI/CLI support
  exists.

## Recommended packet sections

### 1. Packet header

Use the header for basic review metadata, not market evidence.

Recommended fields:

| Field | Classification | Notes |
| --- | --- | --- |
| `packet_title` | analyst note | Short working title for the packet. |
| `prepared_by` | analyst note | Human owner or reviewer. |
| `prepared_on` | analyst note | Date the packet was assembled. |
| `packet_scope` | analyst note | What the packet is meant to cover and what it excludes. |
| `intended_runtime_path` | analyst note | For example, existing custom competitor CSV plus feedback TXT/CSV upload or CLI `custom`; this is not a new runtime path. |

### 2. Project context supplied by user

These fields describe the user's analysis frame. They are not observed market
facts and should not be cited as evidence for competitor or player claims.

Recommended fields:

| Field | Classification | Current mapping |
| --- | --- | --- |
| `target_game_or_concept` | user-supplied project context | Existing custom title / `GameInput` title. |
| `target_market` | user-supplied project context | Existing optional target market field. |
| `platforms` | user-supplied project context | Existing optional platforms field. |
| `genre` | user-supplied project context | Existing optional genre field. |
| `audience` | user-supplied project context | Existing optional audience field. |
| `business_question` | user-supplied project context | Existing optional business question field. |
| `context_notes` | analyst note | Review-only notes; do not map as observed facts. |

### 3. Competitor source notes

Use one row per competitor source note or curated competitor record. A human can
later summarize these notes into the current competitor CSV format.

Recommended fields:

| Field | Classification | Current mapping |
| --- | --- | --- |
| `competitor_name` | observed source fact when source-backed | Maps to CSV `name`. |
| `genre` | observed source fact when source-backed | Maps to CSV `genre`. |
| `platforms` | observed source fact when source-backed | Maps to CSV `platforms`, with semicolons between values. |
| `positioning` | observed source fact when source-backed | Maps to CSV `positioning`; should be concise and source-backed. |
| `differentiators` | observed source fact when source-backed | Maps to CSV `differentiators`, with semicolons between values. |
| `source_label` | source metadata | Maps to CSV `source_label`; keep it stable and human-readable. |
| `source_url` | source metadata | Maps to CSV `source_url` when available. |
| `source_type` | source metadata | Maps to optional CSV `source_type` when available; optional metadata only. |
| `excerpt` | observed source fact when quoted or tightly paraphrased | Review support for the CSV row; not a separate current CSV field. |
| `analyst_notes` | analyst note | Keep separate from observed fields; not evidence by itself. |

Do not use analyst notes to fill missing competitor facts. If a source does not
support a field, leave the future CSV value empty only if the current runtime
path allows it, or exclude the row until a source-backed value exists.

### 4. Player feedback and review excerpts

Use one row per bounded excerpt. A human can later convert reviewed excerpts
into either the current player-feedback TXT format:

```text
<source label><TAB><feedback excerpt>
```

or the current player-feedback CSV metadata format:

```text
source_label,source_url,source_type,feedback
```

Recommended fields:

| Field | Classification | Current mapping |
| --- | --- | --- |
| `source_label` | source metadata | Maps to the TXT source label before the tab or CSV `source_label`; required for both formats. |
| `source_url` | source metadata | Maps to CSV `source_url` when available; optional metadata only. |
| `source_type` | source metadata | Maps to CSV `source_type` when available; optional metadata only. |
| `excerpt` | observed source fact | Maps to TXT feedback excerpt after the tab or CSV `feedback`; required for both formats. |
| `excerpt_context` | analyst note | Optional short context for human review; do not mix into the excerpt unless it was source text. |
| `analyst_notes` | analyst note | Review-only interpretation or caveat; not observed feedback. |

Do not pre-label feedback sentiment as a runtime fact. The current product's
theme and sentiment labels are deterministic `analysis/inference` outputs
created after ingestion. Competitor `source_type` values and feedback
`source_url` / `source_type` values remain metadata; they do not become evidence
IDs or evidence-audit rows.

### 5. Source label register

Keep a simple register of labels used in the packet. Labels should be stable,
human-readable, and unique within the packet.

Recommended fields:

| Field | Classification | Notes |
| --- | --- | --- |
| `source_label` | source metadata | The label used in competitor rows or feedback rows. |
| `source_type` | source metadata | For example, official page, store page, review excerpt, forum note, analyst interview note. |
| `source_url` | source metadata | Supplied URL when available. |
| `accessed_or_recorded_on` | analyst note | Useful for human review; not used by current runtime. |
| `reuse_notes` | analyst note | Any reason the source should or should not be converted into current input files. |

The runtime will still generate normalized `cmp-*` and `fb-*` IDs after the
current competitor CSV and feedback TXT/CSV inputs are loaded. The current
runtime Source register groups those normalized evidence IDs by supplied source
metadata after conversion into current input files; packet source labels remain
review metadata, not runtime evidence IDs.

### 6. Analyst notes and exclusions

Analyst notes can explain human judgment, uncertainty, rejected rows, or
follow-up questions. They must not be treated as observed market facts unless
they are tied to a specific source label and source-backed excerpt.

Useful note types:

- `included_reason`: why a source or excerpt is useful for the bounded packet.
- `excluded_reason`: why a source or excerpt should not be converted into
  current inputs.
- `open_question`: a follow-up question for future research.
- `normalization_note`: how a human plans to map source text into the existing
  competitor CSV or feedback TXT/CSV shape.

These notes are review aids only. They are not validation scoring, input quality
scoring, upload diagnostics, or dataset readiness assessment.

## Boundary classification

| Category | Meaning | Can map to current inputs? | Can be cited as observed fact? |
| --- | --- | --- | --- |
| Observed source facts | Source-backed competitor facts or player-feedback excerpts. | Yes, through competitor CSV rows or feedback TXT/CSV rows. | Yes, after normalization assigns `cmp-*` or `fb-*` evidence IDs. |
| User-supplied project context | The user's target market, platforms, genre, audience, and business question. | Yes, through existing project context fields. | No. It scopes analysis but is not market evidence. |
| Analyst notes | Human comments, caveats, mapping decisions, exclusions, and follow-up questions. | No direct current mapping. | No, unless rewritten as a source-backed observed field. |
| Analysis/inference outputs | Themes, sentiment labels, opportunities, risks, recommendation candidates, and executive snapshot items produced by the app. | No. These are generated after current inputs are processed. | No. They remain labeled `analysis/inference`. |

## Mapping to the existing bounded input workflow

The packet is a preparation layer for humans. The current app still accepts only
the existing input surfaces:

- Competitor CSV with:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url
```

It may also include optional source type metadata:

```text
name,genre,platforms,positioning,differentiators,source_label,source_url,source_type
```

- Player-feedback TXT with one feedback excerpt per line:

```text
<source label><TAB><feedback excerpt>
```

- Player-feedback CSV when source metadata is available:

```text
source_label,source_url,source_type,feedback
```

Recommended conversion rules:

- Map only source-backed competitor facts into CSV fields.
- Map bounded player-feedback excerpts into TXT lines, or into feedback CSV rows
  when `source_url` or `source_type` metadata should be preserved.
- Use competitor CSV `source_type` only when competitor source-type metadata
  should be preserved; it remains optional source metadata.
- Keep source labels stable enough for human review, even though runtime
  evidence IDs are generated separately.
- Keep analyst notes, review decisions, and open questions outside the current
  input files unless a future approved slice defines a new importer or schema.
- Do not add source URLs to the feedback TXT format as if a separate TXT URL
  field exists. Use feedback CSV when URL/type metadata should be supplied.
- Do not claim the packet itself changes Markdown report output or JSON schema
  behavior. The current runtime schema after Phase 3C-A4 is `3c.3`.

## Human review checklist

Use this checklist before converting a packet into current competitor CSV and feedback TXT/CSV inputs.

- The packet is small enough to inspect manually.
- Every competitor record has a source label and, where available, a supplied
  URL.
- Every player-feedback excerpt has a source label and a bounded excerpt.
- Source-backed facts are separated from user-supplied project context.
- Analyst notes are separated from observed facts and feedback excerpts.
- No analyst note is treated as observed market evidence.
- Any excluded source or excerpt has a short human-readable reason.
- The packet does not claim representative market coverage.
- The packet does not include live scraping results presented as automatic
  collection by the app.
- The packet does not include credentials, private account data, or sensitive
  personal data.
- The packet checklist is used for human review only, not input quality scoring,
  upload diagnostics, validation scoring, or dataset readiness scoring.
- The converted files still follow the current custom upload formats.

## Explicit non-goals

This format contract does not add or approve:

- Packet import in Streamlit or CLI.
- Parser, importer, validator, diagnostics, readiness scoring, or quality
  scoring.
- Live scraping or automated market research.
- Representative market sizing or revenue forecasting.
- GTM strategy, localization advice, launch guidance, or full strategy
  recommendations.
- Project persistence or production deployment.
- LangGraph, LangChain, LlamaIndex, vector database, FastAPI, or Docker.

