# Assisted manual source intake / review workbench planning

## Purpose and status

This document records the historical Phase 4C-B2 Assisted Manual Source Intake
/ Review Workbench Planning decision. B2 itself was docs-only and described a
broader future concept for organizing manually observed or pasted candidates
before accepted evidence.

Phase 4C-C12 — React Ephemeral Manual Mapping Workbench, previously recorded
without a C-number as React Ephemeral Manual Mapping Workbench, later implemented
only an ephemeral manual mapping subset: volatile structured candidate forms,
explicit human `approved for mapping` state, and approved-only in-memory CSV File
handoff into the existing Custom preview/run path. Phase 4C-C13 added bounded
feedback batch entry from explicit tab-separated textarea text, atomic validation,
a 50-record per-batch-submission maximum, and unapproved Candidate defaults.
Phase 4C-C14 through C16 added derived readiness guidance, a shared presentation
filter, and volatile card-density controls. Phase 5A-A2 added the separate strict
7/8-column competitor surface with a 25-record per-batch-submission maximum;
A3A/A3B migrated controlled card/workspace presentation; A4 added volatile
visible-card selection and confirmed review-state actions. A5 later added a
bounded process-memory-only candidate find without changing arrays, readiness,
handoff, draft, evidence, or retention. At the completion of the pre-C1 runtime
slices, candidate arrays, notes, IDs, review decisions, selection, and
presentation state were React-process-memory-only.

Phase 5C-C0 later selected a future narrow browser-local contract: one versioned
`localStorage` draft per origin/profile, explicit Save/Restore/Clear, no autosave
or automatic restore, no backend request, and no Project Records reuse. Phase
5C-C0.1 corrected only its conflict/Replace metadata algorithm, page-session
privacy-consent lifetime, and saved-versus-unsaved workspace lifecycle. Both C0
and C0.1 were planning-only and added no runtime behavior. Phase 5C-C1 — Manual
Intake Saved Browser Draft MVP later implemented exactly one explicitly saved
browser-local draft for limited recovery and continuity while keeping the active
in-memory workspace authoritative. C1 was committed as
`98a815a7aa07ee0136932ac3b5a75386c2960013`, fast-forward merged, and pushed; its
pushed-status baseline is `c0c6c33b91e81c435415c13bea9863c9bac5a81f`.

Phase 5A-A6 — Manual Intake Candidate File Import Contract Planning was the
historical docs-only / planning-only decision. Its subject authority is
[`manual_intake_candidate_file_import_planning.md`](../reports/manual_intake_candidate_file_import_planning.md).
Phase 5A-A7 — Manual Intake Bounded Candidate File Import MVP was later approved
and now implements that no-dependency React-local bounded importer for canonical
competitor CSV and feedback TXT/CSV, with atomic unapproved Candidate append and
an explicit Manual Intake-only File-reading exception. A7 was completed,
verified, fast-forward merged, and pushed at material implementation
`1ee3de4b5955a085e7612bd130a7d1c282266a02`.

The broader B2 candidate registry, durable review queue or backend queue,
connectors, scoring, provenance enrichment, broader lifecycle management, and
accepted-evidence expansion remain future, unapproved, and outside the current
runtime boundary.

Phase 4C-B2 preserves the Phase 4C-B1 boundary: source candidates are not
accepted evidence. Accepted evidence still means records that enter the current
approved input path and are normalized into stable `cmp-*` or `fb-*` evidence
IDs.

## Current baseline

The core trust, API, provider, analyzer, and export baseline remains unchanged;
the React delivery layer now includes the narrow manual mapping subset, the C1
single-draft recovery exception, and the A7 bounded Candidate file importer:

- Inputs are bounded, offline, and manually supplied.
- The active Manual Intake in-memory workspace remains the current work state.
  Unsaved changes after the latest explicit Save are lost on refresh, remount,
  tab/browser close, or crash; Reset changes current memory without clearing the
  saved draft.
- A user may explicitly save exactly one versioned browser-local Manual Intake
  draft for limited recovery and continuity. There is no autosave or automatic
  Restore.
- That single draft is not a complete source registry, queue, history, sync,
  project-persistence system, or durable evidence store.
- Only complete rows explicitly approved for mapping enter deterministic fresh
  Files; analyst notes and other review states are excluded.
- Generated Files still require the existing backend Preview before Run.
- Accepted evidence is normalized `cmp-*` / `fb-*` evidence.
- Current accepted input paths are competitor CSV and feedback TXT/CSV.
- React generally does not read externally selected File contents. The sole
  exception is the explicit bounded Manual Intake import action, which reads one
  local competitor CSV or feedback TXT/CSV only to create non-evidence Candidate
  rows. Custom Analysis continues not to read File contents.
- Public JSON schema remains `3c.3`.
- Mock remains the default provider.
- Optional OpenAI remains limited to the competitor-summary boundary.
- `source_register` remains supplied source metadata grouped on already
  normalized `cmp-*` / `fb-*` evidence.
- `evidence_audit` remains citation coverage for already validated analysis
  outputs.

Phase 4C-B2 does not change source collection, ingestion, normalization,
analysis, report rendering, export, provider behavior, storage behavior, CLI
behavior, or Streamlit behavior.

## Product goal

The future workbench concept would help a human analyst organize source
candidates before they become evidence.

Planning goals:

- Capture provenance, boundary notes, reuse / quote notes, and analyst review
  notes.
- Help an analyst decide whether candidate material is excluded, deferred,
  approved for competitor mapping, or approved for feedback mapping.
- Keep approval for mapping separate from accepted evidence.
- Preserve the current requirement that evidence acceptance happens only after
  explicit human review, approved-only mapping through the current input path,
  and backend normalization into stable `cmp-*` or `fb-*` evidence IDs.

Approval for mapping is not accepted evidence. In the current narrow React
workbench, complete approved mappings may be serialized into fresh in-memory CSV
Files for explicit Custom handoff; they become accepted evidence only after a
fresh Preview, explicit Run, and backend normalization. The implemented bounded
A7 import creates only upstream unapproved Candidates.

## Conceptual workbench flow

The conceptual future flow is:

```text
human analyst observes or pastes source material
-> create source candidate note/card
-> capture provenance context
-> add boundary / reuse / quote notes
-> assign planning-only review state
-> decide exclusion, deferral, competitor mapping, or feedback mapping
-> complete approved mappings serialize into fresh current competitor/feedback Files
-> explicit Custom handoff, fresh Preview, and explicit Run
-> backend normalization creates current-run cmp-* / fb-* evidence
-> existing analysis / source_register / evidence_audit / report / JSON export
```

This diagram combines the implemented narrow mapping/handoff path with the
unimplemented broader source-candidate concept. It does not approve a broader UI
state machine, persistence model, enum, validator, import runtime, or export
contract.

## Conceptual candidate card / row attributes

These are planning-level candidate attributes only. They are not a runtime
schema, database model, import format, validator, UI form, report section, or
JSON export shape.

Possible planning-level attributes:

- Source label / source origin.
- Optional source URL or location.
- Source type / source family.
- Observed material summary.
- Bounded copied excerpt only when allowed.
- Date observed.
- Region / language caveat.
- Access method note.
- Reuse / quote caveat.
- Analyst review note.
- Planning-only review state.
- Mapping decision.
- Exclusion or deferral reason.

Candidate attributes can help a human reviewer understand provenance and
boundaries. They do not create an evidence ID, score, citation, accepted fact,
source-register row, evidence-audit row, report output, or JSON export field by
themselves.

## Review decisions

Phase 4C-B2 reuses the Phase 4C-B1 planning-only review vocabulary:

- `candidate`
- `needs_boundary_review`
- `needs_mapping_review`
- `approved_for_competitor_mapping`
- `approved_for_feedback_mapping`
- `deferred`
- `excluded`

These are not runtime enums, schema fields, UI states, database records, source
scores, validation scores, acceptance scores, or dataset readiness signals.

## Mapping rules

Mapping must preserve the current accepted-evidence boundary:

- Store-visible competitor facts may be mapped into current competitor Candidate
  fields for explicit review and approved-only serialization.
- Bounded allowed public review excerpts may be mapped into current feedback
  Candidate fields for the same review and serialization path.
- Third-party estimates, rankings, methodology-dependent metrics, or
  paid-source observations should usually remain analyst notes or be deferred
  unless a later approved slice defines safe handling.
- Candidate metadata may inform review, but it does not become an evidence ID,
  score, citation, accepted fact, source-register row, or evidence-audit row by
  itself.
- Current `source_register` remains supplied source metadata grouped on already
  normalized `cmp-*` / `fb-*` evidence.
- Current `evidence_audit` remains citation coverage for already validated
  analysis outputs.

Approved-for-mapping material still requires explicit human review and the
current approved-only File handoff before runtime ingestion can normalize it into
accepted evidence. The implemented A7 import stops upstream at unapproved
Candidate creation.

## Relationship to current competitor CSV / feedback TXT/CSV

The implemented narrow workbench feeds current input Files only through explicit
human review and approved-only serialization. The A7 importer feeds that
workbench only by appending unapproved Candidates; it does not bypass review,
handoff, Preview, Run, ingestion, or normalization.

It should not:

- Bypass ingestion or normalization.
- Create accepted evidence directly.
- Change the competitor CSV shape in this slice.
- Change the feedback TXT/CSV shape in this slice.
- Change runtime templates in this slice.
- Change report output.
- Change JSON export.

The workbench concept is an upstream planning aid. The current runtime remains
the authority for accepted evidence, citation validation, source-register rows,
evidence-audit rows, report rendering, and JSON export.

## Future implementation gates

Any broader runtime implementation of this future workbench concept would need
separate approval before work begins. That approval should decide at least:

- Exact surface: external spreadsheet/docs workflow, repo template, Streamlit
  helper, CLI helper, or deferred.
- Retention policy and whether candidate material is stored at all.
- Whether raw candidate text may be retained.
- Whether outputs are temporary helper exports or current CSV/TXT/CSV files.
- Tests and docs impact.
- Schema/export review.
- Privacy and source reuse review.

Future implementation approval would also need to preserve the Phase 4C-B1
accepted-evidence boundary unless a separate approved slice explicitly changes
that boundary and updates the export contract.

## Explicit non-goals

Phase 4C-B2 does not implement or approve:

- Live source collection.
- Source adapters/connectors.
- Crawlers or scraping.
- Steam support.
- SteamDB support.
- Official Steam API support.
- SteamKit support.
- API key handling.
- SDK dependencies.
- Network behavior.
- Broader candidate file-import runtime beyond the implemented bounded A7
  Manual Intake import.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source credibility scoring.
- Source ranking.
- Upload diagnostics.
- Validation scoring.
- Acceptance scoring.
- Dataset readiness scoring.
- Backend/API runtime.
- FastAPI, Docker, auth, routes, endpoints, or API schemas.
- Streamlit load/rerun or broader persistence beyond the implemented single C1
  browser-local Manual Intake draft.
- CLI load/rerun beyond the C2 metadata commands.
- Generated snapshot retention.
- Copied raw input retention.
- Provider expansion.
- Analyzer changes.
- Markdown report output changes.
- Public JSON export shape/schema changes.
- Tag actions.

## Recommended conclusion

At the close of Phase 4C-B2, the safest next step was a separate implementation-
scope decision rather than immediate runtime work. Later decisions implemented
the narrow React mapping subset documented above, and A5 independently added
bounded process-memory candidate find. Phase 5C-C0 selected a separate narrow
browser-local single-draft contract, and Phase 5C-C0.1 corrected its conflict,
consent, and saved/unsaved lifecycle details. Those two historical planning
slices added no runtime behavior. Phase 5C-C1 later implemented, fast-forward
merged, and pushed only that single-draft contract.

A6 selected the exact contract in
[`manual_intake_candidate_file_import_planning.md`](../reports/manual_intake_candidate_file_import_planning.md),
and the later approved A7 implemented, verified, fast-forward merged, and pushed
that bounded React-local file importer at material implementation
`1ee3de4b5955a085e7612bd130a7d1c282266a02`. This completed status does not
approve adjacent runtime work.

Neither the volatile-workbench approvals, Phase 5C-C0/C0.1 planning, nor the
implemented C1 single draft approve the broader candidate lifecycle, durable
registry or backend queue, connectors, URL handling, scoring, provenance
enrichment, backend/API work, Project Records reuse, history, sync, accepted-
evidence expansion, export changes, or broader lifecycle management described as
future possibilities in this plan. Each still requires its own bounded approval.
