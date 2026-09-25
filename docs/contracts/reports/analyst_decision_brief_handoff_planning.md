# Phase 5F-F0 — Current-Response Analyst Decision Brief Handoff Contract Planning

## 1. Purpose, status, and authority

Phase 5F-F0 is an approved `docs-only / planning-only` slice. It freezes the
contract for one separately approved future capability without implementing a
button, dialog, formatter, download, runtime behavior, API operation, schema,
storage record, provider path, analyzer, or evidence rule.

The selected phase identity is **Phase 5F-F0 — Current-Response Analyst Decision
Brief Handoff Contract Planning**. Phase 5E is the v0.8 Release/readiness track;
Phase 5F begins a distinct stakeholder-handoff family. `F0` identifies this
planning contract and does not imply that a runtime implementation is approved.
Repository search found no existing Phase 5F or Phase 5F-F0 identity, no
`decision_brief_v1` contract, and no conflicting approved phase allocation.

This document is the canonical planning authority for the proposed capability.
It is subordinate to pushed `main`, [AGENTS.md](../../../AGENTS.md), and the current
[project handoff](../../../PROJECT_HANDOFF.md). Historical planning does not grant
runtime approval.

The verified starting authority is:

| Fact | Verified value |
| --- | --- |
| Repository | `Josh-Gamer/game-market-intelligence-agent` |
| Pushed `main` | `2d3bd3a61b30e2f64c0dbe2652a67ea188945e5d` |
| `main` title | `docs: sync v0.8 Release authority` |
| Direct parent | `4705ec6ee9429193581a3c01b43779a7b6805055` |
| Parent title | `docs: record Phase 5E-E4 push status` |
| Fixed v0.8 material target | `e9479b22df34756aa5e90702290fbe61b3efd5bb` |
| Material title | `docs: prepare v0.8 evidence-to-decision release` |
| Annotated tag | `v0.8-evidence-to-decision` |
| Tag object | `a31416ecc23af36a00400ca8157bc08d4630fc52` |
| Peeled target | `e9479b22df34756aa5e90702290fbe61b3efd5bb` |
| Current Release identity | `v0.8 — Evidence-to-Decision Workflow` |
| Local planning branch | `codex/phase-5f-f0-analyst-decision-brief-handoff-planning` |

The GitHub connector confirmed that the repository default branch is `main`,
that `main` is identical to the expected SHA, and that the expected commit and
parent titles exist. Connector comparison also resolved the annotated tag ref to
the fixed material commit. Native Git after fetch independently aligned `HEAD`
and `origin/main`, resolved the exact parent, tag object, and peeled target, and
confirmed that the planning branch was absent locally, remotely, and from all
other worktrees before local creation. The connector exposes no live Release
metadata operation; the exact Release identity and ID remain current pushed-main
authority, while the tag identity and target were independently read back.

This slice authorizes only this new planning document and the compact current
pointer in `PROJECT_HANDOFF.md`. It does not authorize staging, commit, merge,
push, pull request, tag, Release, runtime implementation, or a future
implementation prompt.

## 2. Verified baseline and current ownership

### Current code ownership

The current implementation establishes these boundaries:

| Concern | Current authority and observed behavior |
| --- | --- |
| Live shortlist and decision triage | `CompletedResultPanel` alone owns `shortlistSelection` and `decisionByKey`. `StructuredResultReview` is controlled presentation. There is no parent-owned triage mirror. |
| Eligible live items | Opportunities, risks, and recommendation candidates only, identified by current-response `family:index`. |
| Existing Markdown download | `CompletedResultPanel` passes the active response's `data.rendered_markdown` directly to `downloadText()`. |
| Existing JSON download | `CompletedResultPanel` formats the active response's `data.json_export` and passes it directly to `downloadText()`. |
| Existing raw views | Markdown, JSON, Trace, Audit, and Sources consume active response fields only; analyst disposition and note never enter those fields. |
| D1 capture | `captureDecisionContinuity()` is exposed through a narrow presenter ref and is invoked only during an explicit opt-in initial Custom save. It returns schema `3c.3` JSON plus canonical live triage for backend projection; it is not a stakeholder export. |
| Custom result lifecycle | `CustomAnalysisWorkspace` owns the retained completed response, preview/run state, reset, handoffs, and metadata or continuity save lifecycle. |
| Project Records | Ordinary list/show is display-safe. Sensitive private context is fetched only after `Open saved decision`, through the run-scoped tenth operation with `Cache-Control: no-store`, and is rendered in a separate read-only view. |
| Persistence | Metadata-only save remains the default. D1 sidecars are an explicit immutable private exception; the C1 browser draft is separate. Current downloads are not retained by the application. |

The requested inspection path `frontend/src/CustomAnalysis.tsx` does not exist on
the verified baseline. The current file is
`frontend/src/CustomAnalysisWorkspace.tsx`; that actual owner and its tests were
reviewed instead. This filename difference does not change the contract or
require a scope expansion.

### Current lifecycle facts

| Event | Current live response and triage behavior |
| --- | --- |
| Review to raw tab and back | Same mounted response and triage are preserved. |
| Ordinary mode round trip | Preserved while the same presenter remains mounted. |
| Input edit or fresh Preview over retained response | Completed response and triage remain mounted. |
| Pending, cancelled, or failed rerun | Retained response, active tab, downloads, shortlist, dispositions, and notes remain available. |
| Metadata-save pending, success, cancellation, or failure | Retained response and triage remain authoritative; save state is independent. |
| D1 capture pending, retry, conflict, or failure | The frozen save payload is independent from live triage; current response remains available. |
| Successful new run | New `CompletedRunData` replaces the prior response; prior live triage clears before it can be presented for the replacement. |
| Structured Review unavailable | Raw views and existing downloads remain, but live shortlist and triage clear and continuity capture becomes unavailable. |
| Start new analysis / reset | Completed response, downloads, save state, and triage clear. |
| Confirmed Manual Intake or Project Records handoff | The replaced completed response, downloads, save state, and triage clear. |
| Cancelled handoff | Same mounted response and triage remain. |
| Presenter destruction, app remount, refresh, or tab close | Process-memory triage is lost. |

### Current helper and test evidence

Repository inspection found one generic text Blob helper, `downloadText()`, and
separate safe display-filename helpers. The existing Python `_escape_markdown`
helper in `src/game_market_intel/analysis/report.py` belongs to the existing
backend/report renderer; it is not a reusable frontend `decision_brief_v1`
formatter or shared TypeScript encoder. Current inspection found no reusable
frontend decision-brief formatter, brief filename helper, newline normalizer, or
Markdown encoder that can directly satisfy this artifact contract. A future
formatter therefore needs a new pure, contract-specific frontend module; it must
not modify, repurpose, or otherwise alter the existing analysis-report contract
merely because the Python helper exists.

The checked-in tests were read, not executed in this planning slice. Their
assertions currently cover:

- fixed filenames, MIME types, active-response Blob content, and immediate object
  URL revocation for existing downloads;
- six-tab isolation and absence of analyst disposition/note text from Markdown,
  JSON, Trace, Audit, and Sources;
- raw-tab preservation and replacement-response clearing;
- canonical family and source-array ordering with position-only identity;
- all four dispositions, immutable triage, 500 JavaScript UTF-16-code-unit note
  limits, and preservation of stored whitespace;
- unavailable Review, zero shortlist, triage mismatch, invalid note length, and
  malformed surrogate fail-closed behavior for D1 capture;
- zero `localStorage` and `sessionStorage` writes from D1 capture;
- pending/failed rerun preservation, new-success/reset/handoff clearing, and
  metadata-save independence; and
- per-ID evidence-detail failure for missing, malformed, duplicate, or wrong-kind
  normalized evidence without making the whole existing Review unavailable.

The last point is intentionally narrower than this brief contract. Existing
Review may remain available with a locally unavailable evidence detail. The
proposed brief must fail the whole generation when any evidence referenced by a
shortlisted item cannot resolve uniquely and to the correct family.

## 3. Primary user problem and evidence

The implemented v0.8 workflow lets an analyst shortlist generated items, assign
a disposition, and record an optional note. D1 can privately preserve that
bounded context for later read-only historical continuity. Neither existing
analysis download includes analyst-owned decisions, and D1 is local historical
storage rather than a deliberate file for an external stakeholder.

The missing job is:

> After completing current-response triage, an analyst needs one deliberate,
> evidence-linked artifact that communicates the selected generated context,
> dispositions, and notes outside the application without changing the analysis
> report, public JSON, or private Project Records history.

The repository contains no usage telemetry, support log, or explicit user
complaint proving demand. This is a product inference from the current
job-to-be-done and the gap between the live decision affordance, private
continuity, and current analysis-only downloads. The future runtime must be
small enough to test that inference without turning it into a broad export or
sharing platform.

The artifact has independent value because it answers **what the analyst chose
and why**, while the existing report answers **what the bounded analysis
produced** and D1 answers **whether selected context should be preserved
privately for later inspection**.

## 4. Selected product direction

The selected direction is one explicit current-response-only analyst decision
brief.

| Decision | Contract |
| --- | --- |
| Artifact name | Analyst Decision Brief |
| Contract identifier | `decision_brief_v1` |
| First format | Markdown only |
| Filename | `analyst-decision-brief.md` |
| MIME | `text/markdown;charset=utf-8` |
| Lifecycle | Current-response-only |
| Generation | Explicit user action only |
| Network | Zero requests |
| Application persistence | None |
| Public schema impact | None; `3c.3` remains unchanged |
| Existing report impact | None; existing Markdown and JSON are byte-for-byte outside this contract |
| Preferred future class | `frontend-only runtime slice` |

The filename is fixed and never derived from project title, market, provider,
item title, or another input. This avoids filename sanitization, title/path
privacy leakage, cross-platform differences, and unnecessary scope.

The shared `CompletedResultPanel` is the future action owner. A current Example
or Custom response may use the action when every availability invariant passes.
Example and Custom presenters remain isolated. The required browser acceptance
focuses on a real current Custom result because it exercises rerun, metadata
save, and handoff compatibility, but the formatter contract is presenter-neutral.

## 5. Artifact identity and format

### Fixed section order

The Markdown document uses exactly this order:

1. `# Analyst Decision Brief`
2. `## Artifact and analysis metadata`
3. `## Supplied project scope`
4. `## Decision summary`
5. `## Opportunity decisions`
6. `## Risk decisions`
7. `## Recommendation decisions`
8. `## Referenced evidence appendix`
9. `## Trust, privacy, and limitations`

Only trusted formatter literals may become headings. Untrusted titles, labels,
notes, generated text, evidence text, and URLs are always field values, never
headings, link targets, image targets, list markers, or raw HTML.

| Section | Authoritative source | Status and ordering | Empty state and omission rule |
| --- | --- | --- | --- |
| Analyst Decision Brief | Formatter literal | Required H1; always first | Never omitted. |
| Artifact and analysis metadata | Frozen `CompletedRunData.run_metadata`, cross-checked against the current schema `3c.3` export | Required; fixed field order | Missing, null, blank, malformed, or inconsistent required metadata fails generation. |
| Supplied project scope | Parsed current response `normalized_inputs.game` and normalized array counts | Required; fixed field order | Schema-required scope fields are never omitted. A current response value such as `Not supplied by custom upload` is rendered honestly and never replaced with an invented value. |
| Decision summary | Frozen canonical shortlist and validated decision map | Required; totals first, then family counts, then disposition counts | Zero total shortlist makes the action unavailable; no zero-artifact is generated. |
| Opportunity decisions | Parsed opportunity array plus canonical live triage | Required section; item order is source-array order | If none are shortlisted, render the trusted sentence `No shortlisted opportunity decisions.` |
| Risk decisions | Parsed risk array plus canonical live triage | Required section; item order is source-array order | If none are shortlisted, render the trusted sentence `No shortlisted risk decisions.` |
| Recommendation decisions | Parsed recommendation array plus canonical live triage | Required section; item order is source-array order | If none are shortlisted, render the trusted sentence `No shortlisted recommendation decisions.` |
| Referenced evidence appendix | Only uniquely resolved `normalized_inputs` evidence referenced by shortlisted items | Required; unique first-reference order | No toggle and no partial appendix. Any unresolved required reference fails the whole artifact. |
| Trust, privacy, and limitations | Versioned formatter literals plus counts from the frozen capture | Required; always last | Never omitted or replaced by user text. |

Each decision item uses a trusted ordinal H3 such as
`### Opportunity decision 1`; the dynamic item title remains a field. Each
appendix record uses a trusted ordinal H3 such as
`### Evidence appendix item 1`. This prevents untrusted text from controlling
artifact hierarchy.

### Determinism and bytes

`decision_brief_v1` adds no click-time `brief_generated_at` or export timestamp.
`analysis_generated_at` already identifies the analysis response. A new clock
would not improve the first user story and would make repeated downloads differ.

For the same current response and the same live triage state, the formatter must
produce the same Unicode string and the same UTF-8 bytes. Output uses UTF-8
without BOM, LF newlines only, no trailing whitespace, and exactly one final LF.
The formatter must not depend on locale, current time, object-key enumeration,
browser timezone, random values, or title-derived filenames.

## 6. Field-level content contract

### Artifact and analysis metadata

| Output field | Authoritative source | Required | Exact rule |
| --- | --- | --- | --- |
| `artifact_contract` | Formatter literal | Yes | Always `decision_brief_v1`. |
| `source_public_schema` | `run_metadata.schema_version`, cross-checked with `json_export.schema_version` | Yes | Both must equal `3c.3`; mismatch fails closed. |
| `analysis_generated_at` | `run_metadata.generated_at`, cross-checked with `json_export.generated_at` | Yes | Preserve the exact validated response value; do not reformat or convert timezone. |
| `provider` | `run_metadata.provider`, cross-checked with current export provider metadata | Yes | Exact validated value, currently `mock` or `openai`. |
| `model` | `run_metadata.model`, cross-checked with current export provider and trace metadata | Yes | Exact non-empty current analysis value. |
| `prompt_version` | `run_metadata.prompt_version`, cross-checked with current export provider and trace metadata | Yes | Exact non-empty current analysis value. |
| `provider_mode` | `run_metadata.provider_mode`, cross-checked with current export provider metadata | Yes | Exact validated value, currently `offline` or `online`. |

Metadata is descriptive context, not evidence. The formatter must not add a
browser timestamp, user identity, local timezone, filesystem path, storage root,
record ID, capture ID, token, or hidden metadata.

### Supplied project scope

| Output field | Authoritative source | Required | Exact rule |
| --- | --- | --- | --- |
| `title` | Parsed `normalized_inputs.game.name` | Yes | Label as user-supplied project scope, not observed evidence. |
| `target_market` | Parsed `normalized_inputs.game.target_market` | Yes | Preserve exact current response text. |
| `platforms` | Parsed `normalized_inputs.game.platforms` | Yes | Preserve array order; do not sort or deduplicate. |
| `genre` | Parsed `normalized_inputs.game.genre` | Yes | Preserve exact current response text. |
| `audience` | Parsed `normalized_inputs.game.audience` | Yes | Preserve exact current response text. |
| `business_question` | Parsed `normalized_inputs.game.business_question` | Yes | Preserve exact current response text. |
| `competitor_count` | Length of current `normalized_inputs.competitors` | Yes | Decimal integer; do not trust a display-only preview count. |
| `feedback_count` | Length of current `normalized_inputs.player_feedback` | Yes | Decimal integer; do not trust a display-only preview count. |

The first artifact does not include preview facts, saved-record review metadata,
file names, raw paths, game source label, or a claim that the scope was observed
or verified. An omitted optional Custom context field is represented only by the
current normalized response value. The formatter never guesses what the user
intended or silently removes a schema-required scope field.

### Decision summary

The summary fields are required and use this fixed order:

1. total shortlisted items;
2. shortlisted opportunities;
3. shortlisted risks;
4. shortlisted recommendation candidates;
5. `not_assessed` count;
6. `advance` count;
7. `hold` count; and
8. `no_current_follow_up` count.

Counts derive from the frozen canonical item list. They are descriptive counts,
not scores, priorities, completion percentages, acceptance, approval, or
validation.

### Decision items

| Output field | Opportunity | Risk | Recommendation | Rule |
| --- | --- | --- | --- | --- |
| `family` | Required | Required | Required | Exact value `opportunity`, `risk`, or `recommendation`, with a trusted display label. |
| `item_key` | Required | Required | Required | Canonical `family:index`; preserve the zero-based authoritative identity. |
| `original_index` | Required | Required | Required | Decimal zero-based source-array index; must agree with `item_key`. |
| `title` | Required | Required | Required | Exact generated title as untrusted plain text. |
| `disposition` | Required | Required | Required | Exact stored value plus the fixed display label. `not_assessed` is valid. |
| `analyst_note` | Required representation | Required representation | Required representation | Preserve the exact string under the note rules in Section 8. |
| `generated_analysis` | Required | Required | Omitted | Exact `analysis` field, visibly labeled generated analysis/inference. |
| `recommendation_type` | Omitted | Omitted | Required | Exact current recommendation type; it is not a final strategy label. |
| `generated_rationale` | Omitted | Omitted | Required | Exact `rationale`, visibly labeled generated analysis/inference. |
| `caveat` | Omitted | Omitted | Required | Exact current caveat. |
| `derived_from` | Omitted | Omitted | Required | Preserve generated array order; label as generated context, not evidence identity. |
| `referenced_evidence_ids` | Required | Required | Required | Use `evidence_ids` or `supporting_evidence_ids` as applicable; preserve item-array order and repeated citations. |

The exact dispositions and labels are:

| Value | Display label |
| --- | --- |
| `not_assessed` | Not assessed |
| `advance` | Advance for follow-up |
| `hold` | Hold for later review |
| `no_current_follow_up` | No current follow-up |

A decision brief may contain only `not_assessed` items. The artifact communicates
analyst-owned current treatment; it does not require every shortlisted item to be
assessed.

### Referenced competitor evidence

| Field | Required | Rule |
| --- | --- | --- |
| `evidence_id` | Yes | Exact valid unique `cmp-*` ID. |
| `name` | Yes | Exact normalized competitor name. |
| `genre` | Yes | Exact normalized genre. |
| `platforms` | Yes | Preserve normalized array order. |
| `positioning` | Yes | Exact normalized positioning text. |
| `differentiators` | Yes | Preserve normalized array order and duplicates. |
| `source_label` | Yes | Supplied metadata; not validation or credibility. |
| `source_type` | No | When absent, render trusted `Not supplied`; do not omit the label. |
| `source_url` | Yes under current `3c.3` competitor contract | Render as untrusted plain text; never create a link or fetch it. |

### Referenced feedback evidence

| Field | Required | Rule |
| --- | --- | --- |
| `evidence_id` | Yes | Exact valid unique `fb-*` ID. |
| `feedback_text` | Yes | Exact normalized feedback text; potentially sensitive. |
| `source_label` | Yes | Supplied metadata; not validation or credibility. |
| `source_type` | No | When absent, render trusted `Not supplied`; do not omit the label. |
| `source_url` | No | When absent, render trusted `Not supplied`; when present, render as untrusted plain text and never create a link or fetch it. |

The appendix is sourced only from current response `normalized_inputs`.
`evidence_audit` is citation coverage and `source_register` is supplied metadata
grouping; neither may supply or repair evidence detail. Source labels, types, and
URLs are supplied metadata and do not imply verification, credibility, ranking,
URL validity, accessibility, ownership, or freshness.

### Trust, privacy, and limitations

This required static section states all of the following:

- the brief is an analyst-owned decision handoff derived from one validated
  schema `3c.3` response plus current live triage;
- generated analysis, rationale, caveat, and `derived_from` remain
  analysis/inference rather than verified market truth or final strategy;
- project context is user-supplied scope, not observed evidence;
- evidence is limited to the normalized current-run records referenced by the
  shortlisted items;
- source metadata is supplied metadata, not validation, scoring, ranking, URL
  verification, or freshness assessment;
- the bounded dataset is small, manually supplied, and not representative market
  research;
- the file may contain sensitive analyst notes, feedback text, source labels,
  source URLs, and generated text;
- the application does not persist the brief and the download causes no request;
- after download the file is outside application control, with no
  application-layer encryption, automatic TTL, or secure-erase guarantee; and
- raw uploads, the complete normalized dataset, unshortlisted generated items,
  the complete report, raw provider response, paths, and secrets are excluded.

## 7. Ordering, identity, and evidence appendix

### Decision ordering and identity

Ordering is fixed and must not depend on insertion order in a `Set` or `Map`:

1. family order is opportunity, risk, recommendation;
2. within each family, item order is current parsed source-array order;
3. identity is `family:index`;
4. item headings use the resulting one-based display ordinal, while the exact
   zero-based `item_key` and `original_index` remain visible fields; and
5. title, disposition, note, evidence ID, or another content field never changes
   order.

The capture must prove that every shortlist key is canonical, in range, and has
exactly one decision draft. Duplicate titles remain independent. No title,
content, evidence, `derived_from`, semantic, or hash matching is allowed. The
artifact creates no cross-run identity and cannot survive successful response
replacement.

### Evidence ordering

The formatter scans decisions in canonical item order and each item's reference
array in its existing order. The first occurrence of each evidence ID defines
appendix order. Later occurrences do not add another appendix record. This is
**unique first-reference order**, not normalized dataset order, alphabetical
order, evidence-ID order, source order, or family regrouping.

Repeated citations are distinct from ambiguous evidence rows:

- the same valid evidence ID may appear repeatedly within or across item
  reference arrays; item reference lists preserve those occurrences, while the
  appendix contains one record at first occurrence;
- two normalized evidence rows with the same ID are ambiguous; if that ID is
  referenced, the whole generation fails;
- duplicate shortlist keys or duplicate decision entries are invalid and fail;
  and
- an unreferenced malformed or duplicate normalized row does not enter the
  appendix and does not by itself widen the artifact scope. Any referenced row
  must still resolve uniquely and completely.

### Fail-closed evidence rules

The entire generation returns one safe unavailable/error result and creates no
Blob when any shortlisted reference is:

- blank or malformed;
- not a canonical `cmp-*` or `fb-*` ID;
- missing from current `normalized_inputs`;
- duplicated across normalized evidence rows;
- attached to a malformed normalized row;
- a `cmp-*` ID that does not resolve to competitor evidence;
- an `fb-*` ID that does not resolve to feedback evidence; or
- otherwise inconsistent with the frozen parsed item.

No partial item, partial appendix, `IDs only` fallback, or repaired reference is
allowed. Generation must not consult Audit, Sources, Trace, historical sidecars,
or backend interpretation to fill a gap.

### Why the appendix is embedded

| Alternative | First-version decision | Reason |
| --- | --- | --- |
| Evidence IDs only | Deferred | A file outside the application would lose the evidence detail required to interpret the decision. |
| Complete normalized dataset | Deferred | It exposes unrelated supplied material, increases privacy risk, and approaches a full input snapshot. |
| Optional evidence toggle | Deferred | It creates two trust and privacy contracts, weakens deterministic completeness, and complicates disclosure and tests. |
| Separate evidence file | Deferred | Multiple-file atomicity, naming, missing-file, and sharing problems add scope without improving the first handoff job. |
| Unique referenced evidence in the same Markdown file | Selected | It preserves evidence linkage while limiting disclosure to what the analyst shortlisted. |

## 8. Analyst-note and plain-text safety contract

### Note semantics

The analyst note remains:

```text
analyst-owned
optional
untrimmed
maximum 500 JavaScript UTF-16 code units
empty string distinct from whitespace-only string
```

Classification is normative and uses JavaScript `String.prototype.trim()`
semantics exactly:

```text
empty:
note === ""

whitespace-only:
note !== "" && note.trim().length === 0

ordinary non-empty:
note.trim().length > 0
```

Future tests freeze at least these source literals:

```text
""
" "
"\t"
"\n"
"\r"
"\r\n"
" \t\r\n "
"\u00A0"
"\uFEFF"
" note "
"\tmeaningful note\n"
```

`""` is empty. Every non-empty value whose JavaScript `trim()` result is empty
is whitespace-only. Every value whose JavaScript `trim()` result is non-empty is
an ordinary non-empty note. A whitespace-only note must not be normalized into
the empty-string state.

The formatter validates `note.length <= 500` using JavaScript UTF-16 code units
and rejects an unpaired high or low surrogate. A valid surrogate pair counts as
two code units, matching the current runtime. Classification may inspect
`trim()`, but the original note string remains authoritative and untrimmed. The
capture and artifact generator must not replace it with the trimmed value. Its
leading whitespace, trailing whitespace, internal whitespace, line breaks,
tabs, and Unicode content remain governed by the plain-text encoding contract.
The formatter must not collapse, Unicode-normalize, case-normalize, translate,
summarize, or otherwise reinterpret the note.

The exact Markdown representation is:

- empty string: `Analyst note: No analyst note supplied (empty string).` with no
  following value block;
- whitespace-only string: `Analyst note: Whitespace-only analyst note preserved
  (<N> UTF-16 code units, <L> logical lines).` followed by the exact line-value
  encoding below; and
- ordinary non-empty string: `Analyst note: Supplied analyst note (<N> UTF-16
  code units, <L> logical lines).` followed by the same encoding.

The line-value encoding splits only on LF. Each logical line is serialized as a
JSON string literal and emitted on one indented literal-block line with a
one-based ordinal. CR, tab, quotes, backslashes, control characters, leading
spaces, trailing spaces, and empty logical lines therefore remain distinguishable
without becoming Markdown syntax. CR is encoded as `\r`; it is not converted to
an output newline. Output structural newlines remain LF.

Examples:

```text
Analyst note: No analyst note supplied (empty string).
```

```text
Analyst note: Whitespace-only analyst note preserved (3 UTF-16 code units, 2 logical lines).

    1: " "
    2: "\t"
```

```text
Analyst note: Supplied analyst note (56 UTF-16 code units, 2 logical lines).

    1: "Validate with a second cohort."
    2: "Keep the scope bounded.  "
```

The examples define representation, not new runtime code. Counts in an actual
artifact always derive from the original string. Whitespace-only content can
never disappear or look identical to an empty note.

### Plain-text Markdown safety

Every dynamic string is untrusted plain text, including project scope, analyst
notes, generated/provider text, evidence text, source metadata, competitor
fields, and URLs. The future formatter uses one pure safety boundary with these
rules:

1. validate the complete included string for valid UTF-16 before formatting;
2. never parse input as Markdown or HTML;
3. never emit a dynamic string as a heading, list marker, link destination,
   image destination, table cell syntax, code-fence delimiter, or raw HTML;
4. for single-line scalar display, encode `&`, `<`, and `>` as text entities and
   backslash-escape Markdown punctuation, including backslash, backtick,
   asterisk, underscore, braces, brackets, parentheses, hash, plus, minus,
   period, exclamation mark, pipe, greater-than, less-than, and tilde;
5. for multiline text, analyst notes, source URLs, and any value whose exact
   whitespace matters, use the indented line-value encoding defined above;
6. preserve LF line boundaries and encode CR and other control characters rather
   than silently normalizing them;
7. use LF for formatter-owned newlines, UTF-8 without BOM, no trailing
   whitespace, and one final LF; and
8. fail closed if any included value cannot satisfy the encoding contract.

Indented line-value blocks are the Markdown escape context for headings, lists,
links, images, blockquotes, tables, code fences, and HTML-like input. Dynamic
triple backticks therefore remain string data and cannot open or close a fence.
The runtime must not use `dangerouslySetInnerHTML`, `innerHTML`, `outerHTML`,
`insertAdjacentHTML`, or `DOMParser`.

Source URLs are displayed only as plain line-value text. The formatter performs
no fetch, DNS resolution, validation, normalization, link verification,
freshness check, or navigation. No hidden metadata, token, API key, local path,
storage root, raw upload, or raw provider response may enter the file.

## 9. Availability, capture, and lifecycle

### Availability invariants

`Download analyst decision brief` is available only when all conditions hold at
the same time:

- a current completed result exists;
- that exact `CompletedRunData` object remains the authoritative mounted response;
- Structured Review parsing is available for it;
- at least one current item is shortlisted;
- every shortlist key resolves in range to the same parsed response;
- shortlist and decision-map cardinality and keys agree exactly;
- every item has one valid disposition, including valid `not_assessed`;
- every note is at most 500 JavaScript UTF-16 code units and contains no invalid
  UTF-16 sequence;
- every included untrusted string passes the plain-text safety contract;
- every referenced evidence ID resolves uniquely, completely, and to the correct
  evidence family; and
- no response replacement race is present.

The action remains visible but disabled with an associated plain-language reason
when a completed response exists and the contract is unavailable. It is absent
when no completed response presenter exists. Existing Markdown/JSON downloads
retain their current independent availability, including when Structured Review
is unavailable.

### Immutable confirmation-time capture

Opening the disclosure records only the current response object identity; it does
not create a file or cache artifact bytes. On Confirm, the presenter:

1. rechecks that the same response identity is still authoritative;
2. synchronously derives and validates one deep-copied immutable capture from
   that response and the current local triage;
3. formats only from that frozen capture;
4. creates a Blob only after complete formatting succeeds; and
5. triggers exactly one download event.

If the response changed after disclosure opened, if a required value changed to
an invalid state, or if any capture/format step fails, generation stops with a
safe actionable error and creates no Blob, anchor click, partial file, cached
artifact, persistence write, or fallback artifact. The error must not include
note text, evidence text, URL values, paths, or raw diagnostics.

The capture is a sibling contract to D1 capture, not a reuse of D1 persistence.
A future implementation may reuse pure validation primitives such as UTF-16
checking, but it must not call Project Records, read sidecars, publish the D1
request, or change `captureDecisionContinuity()` semantics. The parent continues
to receive availability only; it does not gain a triage mirror.

### Lifecycle matrix

| Event | Future brief eligibility and state contract |
| --- | --- |
| Review/raw-tab round trip | Preserved for the same mounted response. No cached artifact is retained. |
| Ordinary mode round trip | Preserved while the presenter remains mounted. |
| Input edit or fresh Preview over retained response | Preserved because the prior completed response remains authoritative. |
| Pending, cancelled, or failed rerun | Preserved for the retained response; `busy` does not consume eligibility. |
| Successful new response | Prior eligibility and disclosure identity clear; the new response starts with zero shortlist. |
| Metadata-only save pending, success, cancellation, or failure | Independent; does not consume, alter, or freeze brief eligibility. |
| D1 continuity selection, capture, pending, retry, conflict, failure, or success | Independent; does not consume or alter brief eligibility or live triage. |
| Cancelled replacement handoff | Preserved. |
| Confirmed Manual Intake or Project Records handoff | Replaced result and brief eligibility clear. |
| Start new analysis / reset | Eligibility clears with the completed result. |
| Structured Review becomes unavailable | Eligibility clears immediately; no stale capture remains. |
| Shortlist, disposition, or note edit | Eligibility is recomputed from current state; no previous artifact string is reused. |
| Shortlist becomes empty | Action becomes unavailable; no empty brief is generated. |
| Presenter destruction, remount, refresh, or tab close | Eligibility and live triage are lost. |
| Download cancel | Zero file, Blob, object URL, request, write, and state change. |
| Download confirm success | Exactly one file event; no triage, save, capture, response, or tab state changes. |
| Download generation failure | Safe actionable error, no partial file, and no triage/save/capture mutation. |

Artifact generation is read-only with respect to React state. It does not mark an
item assessed, change disposition or note, clear the shortlist, select a tab,
change D1 opt-in, freeze the project-save payload, create a Project Record, or
write browser storage, URL, or history state.

## 10. Disclosure, privacy, and external-file boundary

The exact action name is:

```text
Download analyst decision brief
```

Every activation opens disclosure/confirmation. Consent is not remembered for
the page session, browser profile, project, or response. The action never starts
an automatic download.

The canonical disclosure copy is:

> **Download analyst decision brief?**
>
> This file contains your supplied project title and scope/business context,
> analyst dispositions and notes, generated analysis, rationale, and caveats, and
> normalized competitor or feedback evidence referenced by shortlisted items.
> Referenced evidence may include feedback text and supplied source labels, source
> types, and source URLs when present. After download, the file leaves application
> control and may be copied by your download folder, email, messaging tools,
> backups, or cloud sync. The file has no application-layer encryption,
> automatic TTL, or secure-erase guarantee. It excludes raw uploads, the complete
> normalized dataset, unshortlisted generated items, and the full generated
> analysis report. It is an analyst-owned decision handoff based on bounded
> supplied inputs, not verified market truth or final strategy. Cancel creates no
> file or state change.

The dialog actions are exactly `Cancel` and `Download brief`. Escape and the
standard close action behave as Cancel and return focus to
`Download analyst decision brief`. Confirm also returns focus to the originating
action after the browser download event or to the safe generation error when an
error must be announced. Ordinary keyboard traversal remains native and trapped
inside the modal while it is open.

The disclosure is required even when notes are empty or source URLs are absent,
because generated analysis and feedback evidence can still be sensitive. The
application must not claim encryption, access control, confidentiality after
download, automatic expiry, or secure deletion.

### Privacy and data classification

| Data | Classification | Included in `decision_brief_v1` |
| --- | --- | --- |
| Artifact and safe analysis metadata | Low-sensitivity reproducibility metadata | Required |
| User-supplied project scope | Potentially sensitive business context | Required |
| Shortlisted generated item title and analysis | Private generated decision context | Required |
| Disposition | Sensitive commercial judgment | Required |
| Analyst note | Sensitive commercial judgment | Required representation, including empty/whitespace state |
| Referenced competitor evidence | Potentially sensitive supplied material | Included only when referenced |
| Referenced feedback text | Potentially sensitive supplied material | Included only when referenced |
| Source labels, types, and URLs | Potentially sensitive supplied metadata | Included only with referenced evidence |
| Unshortlisted generated items | Outside analyst handoff scope | Excluded |
| Unreferenced normalized evidence | Supplied private material outside decision scope | Excluded |
| Complete normalized dataset | Full supplied input projection | Excluded |
| Raw uploads or upload bytes | Raw supplied material | Excluded |
| Complete generated Markdown/JSON report | Full generated result | Excluded |
| Trace, Audit, and Sources objects | Separate report inspection contracts | Excluded as complete objects |
| D1 IDs, storage paths, or sidecar metadata | Private persistence implementation | Excluded |
| Provider raw response, tokens, secrets, and environment values | Secret/private provider material | Never included |

The application does not retain, index, or remember the generated brief. Browser
and operating-system download behavior is outside the application persistence
contract and must be described as an external-file boundary, not as application
storage.

## 11. Relationship to reports, schema, and D1 continuity

`decision_brief_v1` is derived from a validated public schema `3c.3` response plus
the authoritative current live triage. It is evidence-linked but is not evidence,
analyzer output, a final strategy, a public JSON schema, or a full report
snapshot.

| Surface or contract | Purpose | Decision ownership | Evidence detail | Lifecycle and storage |
| --- | --- | --- | --- | --- |
| Existing analysis Markdown | Complete generated analysis report | Analyzer/provider output only; no analyst decisions | Full report evidence register under existing contract | Current-response download; application retains no full snapshot |
| Existing public JSON | Machine-inspectable schema `3c.3` analysis export | Analyzer/provider output only; no analyst decisions | Complete normalized public export under existing schema | Current-response download; public schema unchanged |
| Analyst Decision Brief | Deliberate stakeholder handoff of current analyst judgment | Live `CompletedResultPanel` triage | Unique normalized evidence referenced by shortlisted items only | Explicit current-response Markdown download; no application persistence |
| D1 private decision continuity | Optional bounded historical continuity | Save-time frozen projection of live triage | Referenced evidence projected into private sidecars | Immutable plaintext JSON under explicit backend root; read-only historical open |
| Historical Project Records view | Inspect one already-saved D1 context | Historical record only; no live edit or restore | Private saved projection after explicit `no-store` read | React process-memory view; no export, replay, or resave |

The proposed brief is not:

- a replacement for either current analysis download;
- a change to current report rendering;
- a new field in public JSON;
- a private schema migration;
- a stored Project Record or sidecar;
- a read from D1 history;
- a way to export an old record;
- a replayable result;
- a durable decision log;
- a source-validation artifact; or
- an analysis input.

The following compatibility invariants remain fixed:

```text
public schema 3c.3 unchanged
existing analysis Markdown unchanged
existing JSON download unchanged
exactly ten API method/path operations
metadata-only project save by default
D1 opt-in private continuity unchanged
one C1 browser draft unchanged
no raw-upload retention
no full report retention
```

## 12. Compatibility contract

| Existing contract | Future implementation requirement |
| --- | --- |
| Six result tabs | Keep Review, Markdown, JSON, Trace, Audit, and Sources count, order, IDs, keyboard behavior, and content contracts unchanged. |
| Existing Markdown and JSON actions | Keep filenames, MIME types, content, availability, and current-response behavior unchanged. |
| Live triage owner | Keep `CompletedResultPanel` authoritative; no parent/global/store mirror. |
| Review fail-closed behavior | Existing raw views/downloads stay available; decision brief alone becomes unavailable. |
| Result lifecycle | Preserve pending/failed behavior and existing clearing events exactly. |
| D1 capture | Keep save-time opt-in, frozen retry behavior, private projector, and historical read unchanged. |
| Metadata-only save | Remains default and independent of brief generation. |
| Project Records | No brief action, saved-output export, new prefetch, or historical export. |
| FastAPI | Exactly ten method/path operations; no brief endpoint. |
| Public output | Schema `3c.3`, Markdown report, JSON export, Trace, Audit, and Sources unchanged. |
| Provider and analyzers | Mock default, optional OpenAI competitor-summary only, and deterministic analyzers unchanged. |
| Evidence | Accepted evidence remains normalized current-run `cmp-*` and `fb-*`; no new interpretation path. |
| Browser persistence | C1 remains the sole bounded draft; brief capture writes no localStorage, sessionStorage, IndexedDB, URL, or history state. |
| Backend persistence | No decision-brief file, manifest/run field, snapshot change, or retention change. |
| Streamlit and CLI | No parity or behavior change in the first slice. |

## 13. Deferred alternatives

| Alternative | Decision | Product, privacy, scope, or architecture reason |
| --- | --- | --- |
| Modify existing generated Markdown report | Deferred | It would mix analyst-owned post-analysis judgment into analyzer output, change a stable cross-surface report contract, and threaten Markdown parity. |
| Add analyst decisions to public JSON schema `3c.3` | Deferred | It would require a public schema change, redefine current-response volatile state as export data, and affect every delivery surface. |
| JSON decision export | Deferred | A second machine contract adds versioning and consumer expectations before the first human handoff is validated. |
| PDF export | Deferred | Pagination, rendering, fonts, accessibility, and binary verification are disproportionate to the first bounded user story. |
| Clipboard copy | Deferred | Clipboard permissions, silent overwrite, partial selection, and weaker external-boundary disclosure add behavior without a durable file contract. |
| Email or share integration | Deferred | External services, recipients, auth, network, audit, and privacy obligations are deep-water scope. |
| Project Records historical decision export | Deferred | It crosses the current-response boundary, requires private sidecar export semantics, and risks creating general history/export behavior. |
| Bulk or multi-record export | Deferred | It requires record selection, ordering, packaging, identity, and historical data aggregation not present in the product. |
| Full report snapshot | Deferred | It conflicts with the no-full-report-retention boundary and duplicates existing analysis downloads. |
| Custom templates, branding, or user-selected sections | Deferred | They fragment one deterministic contract, increase injection and omission risk, and postpone learning from a fixed first artifact. |

The first version also defers filename customization, project-title-derived
filenames, a source-evidence toggle, a separate evidence attachment, a download
history, and a page-session consent preference.

## 14. Proposed future frontend-only runtime slice

The recommended separately approved implementation class is:

```text
frontend-only runtime slice
```

Current code supports that classification because all required sources already
coexist in the mounted `CompletedResultPanel`: validated `CompletedRunData`, the
parsed schema `3c.3` review model, and authoritative live triage. The browser
already has a current-response text Blob download path. No backend generation,
Project Records read, persistence, schema, provider, analyzer, or evidence
expansion is required.

A future bounded implementation should separate responsibilities as follows:

| Future responsibility | Preferred owner |
| --- | --- |
| Validate current response, triage, note, and referenced evidence as one capture | New pure frontend decision-brief module |
| Deep-copy immutable capture and canonicalize ordering | Same pure module |
| Format deterministic safe Markdown | Same pure module |
| Own action availability, per-download disclosure, response identity, and focus return | `CompletedResultPanel` |
| Reuse successful text Blob delivery | Existing narrow browser download helper after formatting succeeds |
| Preserve Custom rerun/save/handoff lifecycle | Existing `CustomAnalysisWorkspace` without triage mirror |
| Preserve D1 capture and Project Records | Existing modules unchanged except regression tests if needed |

The future slice may add focused TypeScript, component tests, and external CSS
for the disclosure. It must remain one shared response path rather than a Custom-
only copy of analysis or a second evidence parser. It must not implement from
this planning document without separate explicit approval.

Planning must stop rather than force frontend-only implementation if later code
changes make a complete immutable capture impossible without public schema,
backend interpretation, a new API operation, historical reads, or persistence.
This document does not pre-approve any such expansion.

## 15. Verification and browser acceptance matrix

This section freezes future runtime acceptance. None of these runtime gates is
executed or passed by Phase 5F-F0.

### Pure formatter and capture tests

| Area | Required future assertions |
| --- | --- |
| Determinism and file contract | Byte-stable Markdown for identical response/triage; fixed `analyst-decision-brief.md`; exact `text/markdown;charset=utf-8`; UTF-8 without BOM; LF only; one final LF; no clock or locale variance. |
| Structure | Exact H1/H2 order; trusted ordinal H3s; required metadata, scope, summary, all three decision-family sections, appendix, and trust section. |
| Ordering and identity | Opportunity/risk/recommendation family order; source-array item order; `family:index`; duplicate titles independent; no title/disposition/evidence sorting. |
| Dispositions | All four values and exact display labels; `not_assessed` alone remains eligible; invalid value rejects. |
| Empty note | `note === ""`; exact empty-string sentence with no value block. |
| Whitespace-only note | `note !== "" && note.trim().length === 0` under JavaScript `String.prototype.trim()` semantics; freeze `" "`, `"\t"`, `"\n"`, `"\r"`, `"\r\n"`, `" \t\r\n "`, `"\u00A0"`, and `"\uFEFF"`; exact honest status plus line-value encoding; distinguish from empty without trim or collapse. |
| Ordinary non-empty note | `note.trim().length > 0`; freeze `" note "` and `"\tmeaningful note\n"` as ordinary while preserving the original untrimmed string. |
| Multiline note | Preserve LF logical lines, CR escapes, leading/trailing spaces, tabs, quotes, and backslashes through deterministic line-value encoding. |
| 500-unit boundary | Exact 500 JavaScript UTF-16 code units accepted; 501 rejected without truncation. |
| Surrogates | Valid pair accepted and counted as two units; unpaired high or low surrogate rejects. |
| Injection safety | Headings, lists, links, images, blockquotes, tables, code fences, raw HTML, entity-like input, and Markdown controls remain plain text. |
| Unicode | Non-ASCII text and valid emoji preserve exact Unicode and deterministic UTF-8 bytes. |
| Optional scope | Omitted Custom context remains the exact normalized current response value; no invented or silently omitted scope. |
| Optional source metadata | Present values preserved; absent source type or feedback URL renders trusted `Not supplied`. |
| Evidence repetition | Repeated valid citations remain in item reference lists; appendix deduplicates by unique first-reference order. |
| Evidence failures | Malformed, blank, missing, duplicate-row, incomplete-row, or wrong-kind referenced evidence rejects the complete capture. |
| Shortlist failures | Zero shortlist, stale/out-of-range key, duplicate key, triage cardinality mismatch, or missing decision rejects. |
| Review failure | Unavailable Structured Review rejects the brief while leaving existing downloads outside the helper untouched. |
| Response replacement | Frozen response identity mismatch rejects; old triage cannot format against new response. |
| Immutability | Capture and format do not mutate response objects, parsed arrays, evidence arrays, shortlist Set, decision Map, or note strings. |
| Metadata consistency | Schema, generated timestamp, provider, model, prompt, and mode mismatches fail closed. |
| Omission boundaries | No unshortlisted item, unreferenced evidence, full dataset, report Markdown, raw provider response, path, secret, Trace, Audit, Sources object, or D1 identifier enters output. |

### Component tests

| Area | Required future assertions |
| --- | --- |
| Action availability | Visible only with a completed presenter; enabled only when every invariant passes; clear associated reason when disabled; `not_assessed` remains valid. |
| Exact disclosure | Exact canonical title, body, Cancel, and Download brief actions appear on every activation; the body explicitly covers supplied project title and scope/business context, dispositions, notes, analysis/rationale/caveats, referenced evidence plus feedback and supplied source metadata when present, external-copy/encryption/TTL/erase limits, exclusions, and the trust disclaimer; no remembered consent. |
| Cancel | Escape, close, or Cancel returns focus and creates zero Blob, object URL, click, request, write, or state change. |
| Confirm success | One immutable confirmation-time capture, one Blob, one object URL/click, fixed filename/MIME, object URL revocation, and focus return. |
| Generation failure | Safe error, no partial Blob/download, no sensitive error text, and retained current triage. |
| Raw tabs | Same-response round trips preserve eligibility and triage; no cached artifact survives a later triage edit. |
| Rerun lifecycle | Pending/cancelled/failed rerun preserves retained-response eligibility; successful new result clears prior eligibility and starts at zero shortlist. |
| Reset and handoff | Reset and confirmed Manual Intake/Project Records handoff clear; cancelled handoff preserves. |
| Save independence | Metadata save and D1 opt-in/capture/retry/success/failure neither consume nor modify brief eligibility. |
| Triage isolation | No parent/global mirror; brief capture reads presenter authority only. |
| Existing output isolation | Analyst note and decision remain absent from existing Markdown, JSON, Trace, Audit, Sources, and their downloads. |
| Existing download regression | Existing filenames, MIME, content, availability, and unavailable-Review behavior remain unchanged. |
| Example/Custom isolation | A brief action and triage in one presenter cannot read or change another presenter. |
| Persistence and network | Zero brief API request; zero localStorage, sessionStorage, IndexedDB, URL, history, Project Records, or analytics write. |
| Accessibility | Programmatic name/description, modal semantics, keyboard traversal, Escape, Cancel/Confirm focus return, error focus, and duplicate-title control uniqueness. |

### Browser acceptance

A future implementation must exercise a real current Custom result with at least
one shortlisted opportunity, risk, and recommendation candidate, mixed
dispositions, and empty, whitespace-only, multiline, exact-boundary, and valid
Unicode note behavior across focused scenarios.

| Browser area | Required future evidence |
| --- | --- |
| Successful download | Exactly one decision-brief download event after confirmation; inspect Blob text or downloaded file content when safely available. |
| Content | Fixed structure, metadata, supplied scope, three decision families, exact note representations, unique first-reference appendix, and trust section. |
| Cancel and error | Cancel creates no file; a controlled validation/generation failure creates no partial file and retains state. |
| Network | Brief generation causes no API request; expected existing localhost traffic only. |
| Browser state | No localStorage, sessionStorage, IndexedDB, URL, or history write. |
| Backend state | No `POST /api/projects`, no decision-context read, and no Project Records write caused by brief generation. |
| Existing surfaces | Six tabs and existing Markdown/JSON downloads remain correct; metadata-only save and D1 continuity still behave independently. |
| Lifecycle | Pending/failed rerun preserves; successful replacement, reset, confirmed handoff, unavailable Review, and presenter destruction clear. |
| Keyboard and focus | Action, disclosure, Cancel, Confirm, error, Escape, and focus return work without loss of functionality. |
| Console | Clean console with no unhandled error or unsafe content interpretation. |
| Reflow | Actual 320, 390, and 640 CSS-pixel widths; no page horizontal overflow, clipping, overlap, or loss of content or function. |

Real Chrome `200%` is required only if the future runtime introduces a qualifying
complex dialog or its acceptance explicitly requires real zoom. It must be
reported separately from deterministic 320/390/640 reflow. The 640 px proxy,
Device Toolbar, CSS zoom, screenshot scaling, or device-pixel ratio is never
proof of real Chrome `200%`.

Native file picker and native Save As dialogs are outside the future first slice
unless a separate approval explicitly requires them. Browser download-event or
safe Blob/file inspection must be reported exactly and must not imply native
Save As coverage.

### Compatibility regression

| Contract | Required future gate |
| --- | --- |
| Existing result UI | Six-tab component tests and browser flow. |
| Existing downloads | Focused and full regressions for Markdown/JSON content and events. |
| Live shortlist/triage | Helper, component, lifecycle, source/Back focus, and isolation regressions. |
| Decision continuity | Existing frontend capture tests and backend private projection tests unchanged and passing. |
| Metadata-only save | Existing create, cancel, retry, conflict, and compatibility tests unchanged and passing. |
| Project Records | Explicit `no-store` read and read-only historical view regressions unchanged and passing. |
| API surface | Static and backend test proof of exactly ten method/path operations. |
| Public output | Schema `3c.3`, report/export equality, and no analyst fields in existing output. |
| Python | Ruff format, Ruff lint, mypy, and complete offline pytest. |
| Frontend | Typecheck, focused Vitest, canonical full default-parallel Vitest, and production build. |
| Static | Complete diff, `git diff --check`, UTF-8/LF/final-LF, file modes, scope, dependency/config, secret, and private-path review. |

## 16. Risks and stop conditions

### Principal risks and controls

| Risk | Control selected by this contract |
| --- | --- |
| Confusing analyst judgment with generated truth | Separate artifact identity, explicit labels, fixed trust section, and no report/schema mutation. |
| Sensitive external file | Per-download disclosure, referenced-only evidence, fixed exclusions, and explicit external-file boundary. |
| Markdown or HTML injection | Trusted headings only, one plain-text encoder, line-value blocks, no raw HTML or input parsing. |
| Stale response or triage race | Response identity binding, confirmation-time recheck, one immutable deep capture, and no cache. |
| Broken evidence linkage | Unique resolution and correct-kind validation; whole-artifact fail closed. |
| Accidental persistence expansion | Frontend-only Blob generation with zero browser/backend storage and no Project Records integration. |
| Contract drift with D1 | Separate purpose, no sidecar read/export, shared live owner, and compatibility regressions. |
| Duplicate value with existing report | Decision-only scope and analyst-owned note/disposition content absent from the report. |
| Scope creep into sharing platform | Fixed Markdown file only; email, clipboard, templates, PDF, and historical export deferred. |

Planning or future implementation must stop rather than fabricate a workable
contract if any of these becomes necessary:

1. modify public schema `3c.3`;
2. change existing analysis Markdown;
3. add a backend/API method-path operation;
4. export from Project Records or historical sidecars;
5. persist the decision brief in application storage;
6. retain raw uploads, the complete normalized dataset, or the full generated
   report;
7. expand provider, analyzer, or accepted evidence behavior;
8. construct an incomplete or mutable capture because current response and live
   triage cannot be frozen together;
9. resolve evidence only through new backend interpretation;
10. provide a privacy disclosure that cannot honestly cover notes, feedback, and
    source URLs;
11. fail to demonstrate independent user value from the existing analysis
    report; or
12. conflict with a higher-authority Phase 5F-F0 identity or numbering decision.

If a stop condition appears after implementation work begins, the future slice
must remove its branch-local changes and report clean status unless separately
authorized to preserve a diagnostic diff.

## 17. Explicit non-goals

Phase 5F-F0 does not approve or implement:

- any runtime source, test, dependency, configuration, data, or asset change;
- the download action, disclosure dialog, formatter, capture, Blob, or file;
- change to current report Markdown, JSON, Trace, Audit, Sources, or their
  downloads;
- a public schema version after `3c.3`;
- a backend endpoint or an eleventh method/path operation;
- decision-brief persistence, history, registry, search, revision, or deletion;
- Project Records export, old-record export, replay, rerun, comparison, or
  current-versus-historical view;
- raw-upload, complete-dataset, complete-result, or full-report retention;
- a new browser-storage key or reuse of the C1 draft;
- a change to D1 private versions, capture, sidecars, availability, read, or
  retention;
- JSON, PDF, clipboard, email, message, cloud, package, or multi-file export;
- filename customization, custom templates, branding, or section selection;
- source fetching, validation, freshness, credibility, scoring, or ranking;
- provider, analyzer, or accepted-evidence expansion;
- Streamlit or CLI parity;
- auth, deployment, collaboration, or multi-user behavior;
- staging, commit, merge, push, pull request, tag, or GitHub Release; or
- a prompt for the future runtime implementation.

## 18. Planning conclusion and approval boundary

A complete `decision_brief_v1` can be formed safely from the current mounted
schema `3c.3` response and authoritative live triage. The selected first artifact
is a fixed-name, Markdown-only, explicit current-response download with one
referenced-only evidence appendix, deterministic bytes, strict plain-text
encoding, per-download disclosure, no request, and no application persistence.

The capability is distinct from the existing analysis report, public JSON, D1
private continuity, and historical Project Records view. Current code inspection
supports a future `frontend-only runtime slice`; no stop condition requires API,
schema, storage, provider, analyzer, or evidence expansion.

Phase 5F-F0 ends at planning review. Future runtime remains unapproved. The next
step is user review of the exact two-file unstaged planning diff, followed only
by whatever separate Git or implementation authorization the user chooses to
grant.
