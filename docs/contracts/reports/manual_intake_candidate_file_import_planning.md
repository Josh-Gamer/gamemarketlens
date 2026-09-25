# Manual Intake candidate file import planning

## Decision record

Phase 5A-A6 was a docs-only / planning-only slice. It selected the contract and
did not itself implement or approve runtime behavior. Phase 5A-A7 — Manual
Intake Bounded Candidate File Import MVP was later separately approved,
implemented, verified, fast-forward merged, and pushed. Its material
implementation is `1ee3de4b5955a085e7612bd130a7d1c282266a02`, with sole parent
and baseline `be2829ef2a7bb1f1917d203c09a291931f7c7ec5`; current pushed `main`
after the compact status correction is
`f25b9250c0e16863397e8b4fb7f698bf301f0e04`.

**Selected outcome:** Outcome 1 — bounded runtime owned by a dependency-free
React-local TypeScript parser.

**Implementation status:** Phase 5A-A7 is complete and pushed at material
implementation `1ee3de4b5955a085e7612bd130a7d1c282266a02`; current pushed
`main` is `f25b9250c0e16863397e8b4fb7f698bf301f0e04`.

The implemented importer solves one narrow problem: a user who already has a
competitor CSV or player-feedback TXT/CSV compatible with the current Custom
input contract cannot put those rows directly into the Manual Intake review
workbench. The recommended flow is:

```text
existing canonical Custom files
-> explicit bounded browser-local import
-> unapproved Manual Intake Candidate rows
-> explicit human review
-> optional explicit browser-draft Save or Replace
-> approved-only in-memory File handoff
-> fresh successful Custom Preview
-> explicit Run
-> backend normalization
-> current-run cmp-* / fb-* accepted evidence
```

The implemented A7 runtime now provides the second step under the exact bounded
contract below. Imported rows remain non-evidence Candidates until explicit human
approval, handoff, fresh Preview, Run, and backend normalization.

## Repository evidence and current boundary

This decision is grounded in the current implementation rather than in the
historical workbench concept alone.

| Repository evidence | Current fact | Planning consequence |
| --- | --- | --- |
| [`loaders.py`](../../../backend/src/game_market_intel/ingestion/loaders.py) | Custom ingestion accepts a competitor CSV and feedback TXT or CSV, enforces a 1 MiB per-file limit, decodes strict UTF-8 with an optional leading BOM, and parses CSV with `csv.DictReader(..., strict=True)`. | The importer reuses the same file families, byte ceiling, encoding boundary, required field names, and core quoting behavior. |
| [`manualIntake.ts`](../../../frontend/src/manualIntake.ts) | Manual Intake maps competitor 7/8-column headerless tab-separated text and feedback first-tab text into Candidate rows; it serializes only approved complete rows into canonical CSV Files. | The existing textarea parsers are not CSV parsers and must not be reused or described as canonical CSV support. Their Candidate defaults, order, duplicate, ID, and serialization behavior remain useful integration authority. |
| [`ManualIntakeWorkspace.tsx`](../../../frontend/src/ManualIntakeWorkspace.tsx) | Candidate arrays are authoritative; Add and batch actions allocate safe IDs only after validation, append atomically, preserve filter/find, start new rows expanded, focus the first visible row, and focus the stable visibility summary when every new row is hidden. | File import enters the same mutation path and preserves those interaction contracts. |
| [`manualIntakeDraft.ts`](../../../frontend/src/manualIntakeDraft.ts) | C1 stores exactly one validated candidate-field draft under `gmi.manual-intake-draft`, contract `gmi.manual_intake_draft`, version `1`; the loaded draft becomes dirty only after an allowlisted candidate mutation. | Import must not add a key or persist a File. Appended candidate fields may enter the existing draft only after the user later invokes explicit Save or Replace under the existing consent contract. |
| [`CustomAnalysisWorkspace.tsx`](../../../frontend/src/CustomAnalysisWorkspace.tsx) | Custom keeps selected File references, validates name/size, and sends request-scoped multipart data; it does not read File contents in React. | Manual Intake file reading is the deliberate narrow implemented exception. Custom remains outside that exception. |
| Current tests | A7 pure tests cover the approved byte, UTF-8/BOM, CSV/TXT, field/count, atomicity, mapping, duplicate/order, ID/default, and semantic-round-trip contracts; workspace and Custom tests cover lifecycle, C1, find/filter, focus, handoff, and the narrowed File-reading boundary. | The full conformance and browser matrices passed; a simplified `split(",")` implementation remains unacceptable. |

Stable accepted evidence remains backend-normalized current-run `cmp-*` and
`fb-*`. Imported rows are review candidates, not observed facts, accepted
evidence, citations, source-register entries, or evidence-audit entries.

## Parser ownership decision

### Options compared

| Option | Correctness and contract duplication | API and privacy impact | Testing and reversibility | User value | Decision |
| --- | --- | --- | --- | --- | --- |
| A — React-local TypeScript parser | Duplicates a bounded CSV/TXT lexical contract, but the required subset can be implemented as a small deterministic state machine with no third-party dependency and locked to cross-contract fixtures. | Reads only the explicitly selected Manual Intake File in the browser; zero fetch; exactly nine FastAPI operations remain unchanged; parsed fields never need to travel to a new endpoint. | Pure parser tests can exhaust the bounded grammar. The helper and controls are isolated and removable; no persisted import metadata requires migration. | Immediate local conversion into reviewable Candidate rows. | **Selected in A6 and implemented by approved A7.** |
| B — backend-owned parser reuse | Reuses Python parsing, but the existing preview response exposes display-safe facts rather than parsed raw rows. | Would require a new operation or a response-contract expansion that returns supplied row content, widening the exactly-nine-operation and privacy boundary. | Backend/API/frontend contract tests and security review would be required; reversal would leave an API compatibility concern. | Similar visible result with extra request latency and failure modes. | Rejected for this narrow capability. |
| C — defer runtime | Avoids parser duplication and all new File reading. | No boundary change. | No new tests, but the user problem remains. | Users must manually convert or paste files row by row. | Not selected because the bounded parser is feasible without a dependency or API change. |

### Selected owner and implementation discipline

The implemented parser owner is a new pure TypeScript module in `frontend/src/`.
It uses `File.arrayBuffer()` and a fatal UTF-8 `TextDecoder`, not `File.text()`,
because the contract rejects invalid UTF-8 rather than silently replacing
invalid bytes.
It must not use `FileReader`, `split(",")`, a line-only CSV parser, content
sniffing, or a new package.

A small state machine is proportionate because the grammar below is bounded and
explicit. It must be tested against repository-generated Files and shared
canonical fixtures. If implementation cannot pass that matrix without a new
dependency, API change, weakened parsing, or ambiguous behavior, A7 must stop
and return to planning rather than ship a partial parser.

## Exact accepted file contract

### Common file rules

- Competitor import accepts exactly one selected `.csv` File per explicit action.
- Feedback import accepts exactly one selected `.txt` or `.csv` File per explicit
  action.
- Extension checks use the final filename suffix, case-insensitively. A feedback
  `.csv` uses CSV parsing; a feedback `.txt` uses TXT parsing. There is no content
  sniffing or fallback from one parser to the other.
- MIME type is advisory only and does not override the extension. Browser-supplied
  empty, generic, or incorrect MIME values do not reject an otherwise valid File.
- Each File may contain at most 1,048,576 bytes (1 MiB), inclusive, matching the
  current Custom upload ceiling. `File.size` is checked before reading; zero-byte
  and oversized Files are rejected without decoding.
- Competitor CSV may contain at most 25 nonblank data records. Feedback TXT/CSV
  may contain at most 50 nonblank data records. These per-action ceilings match
  the current bounded Manual Intake batch surfaces even though Python Custom
  ingestion is bounded only by bytes.
- Bytes must decode as strict UTF-8. One UTF-8 BOM at byte zero is accepted and
  removed. Invalid byte sequences are rejected; there is no locale fallback,
  encoding guess, lossy replacement, or second decoding attempt.
- CSV and TXT record boundaries accept CRLF, LF, and CR. CSV CR/LF inside a
  properly quoted field is field data rather than a record boundary.
- Unsupported extensions, an empty safe filename, a failed local read, and a
  decoded file with no accepted records are controlled per-file errors.
- UI display uses only a safe leaf filename: convert backslashes to slashes, keep
  the final segment, collapse whitespace, trim, and fall back to `Selected file`.
  No full path is available or persisted.
- XLSX, JSON, ZIP, directories, multi-file packets, drag-directory import,
  non-UTF-8 fallback, and encoding guessing are out of scope.

The two import actions are independent. Selecting or importing one candidate
family never selects, reads, validates, or mutates the other family.

## CSV lexical and structural contract

The target is **compatible with the current repository-generated and canonical
Custom CSV contract**. This is a defined subset, not an unqualified claim of RFC
4180 compliance.

### Lexical grammar

- The delimiter is comma and the quote character is double quote.
- A quoted field begins with a double quote at the start of the field. Commas,
  CR, LF, and CRLF inside it are preserved as field content.
- Two consecutive double quotes inside a quoted field decode to one literal
  double quote.
- After a closing quote, only a comma, a record boundary, or end of file is
  valid. An unclosed quote, a stray quote in an unquoted field, or other content
  after a closing quote is malformed.
- A final record need not end with a newline. CRLF counts as one record boundary;
  isolated LF and isolated CR also count as one boundary.
- The parser records one-based physical line and column positions while retaining
  the data-record number. Embedded line breaks advance physical line positions
  without ending the quoted record.

### Header and record rules

| Concern | Proposed importer rule |
| --- | --- |
| Header | The first CSV record after BOM removal is the header. Header names are case-sensitive and are not trimmed. |
| Competitor required columns | `name`, `genre`, `platforms`, `positioning`, `differentiators`, `source_label`, `source_url`. |
| Competitor optional column | `source_type`. |
| Feedback required columns | `source_label`, `feedback`. |
| Feedback optional columns | `source_url`, `source_type`. |
| Column order | Any order is accepted because values map by unique header name. Repository-generated order remains the canonical fixture order. |
| Unknown named columns | Accepted for compatibility with current Python ingestion, ignored when mapping, and listed in a nonblocking warning. Their values are never copied into notes or persistence. |
| Duplicate headers | Rejected atomically, including duplicate unknown headers. There is no last-column-wins rule. |
| Blank header cells | Empty or whitespace-only header cells are rejected atomically. Other header names are not trimmed before required-name matching. |
| Field counts | Every nonblank data record must contain exactly the header field count. Missing and extra fields are errors. |
| Blank records | Records whose parsed fields are all whitespace-only are skipped and do not count toward the 25/50 cap. A structurally nonblank row with empty required fields is an error. |
| Trailing blank lines | Ignored under the blank-record rule. |
| Header only | Rejected as containing no records. |
| Malformed quoting | Rejected with physical line/column location; no partial rows are returned. |
| Required values | Each mapped row is validated after trimming as defined below; any missing required value rejects the whole File. |
| Atomicity | Lexing, header validation, row validation, record cap, and safe ID allocation must all succeed before any Candidate or ID mutation. |

Validation errors must identify the safe filename, candidate family, data-record
number, physical start line, and field name where applicable. Lexical failures
add the physical line and column. Error text must not echo raw row values,
feedback text, source URLs, or other supplied content. A UI may display the
first 20 detailed errors plus the total remaining error count; truncating the
error display must not make validation partial.

### Relationship to Python `csv.DictReader(..., strict=True)`

The common behavior is delimiter/quote handling, quoted commas, doubled quotes,
embedded quoted newlines, CRLF/LF/CR record boundaries, case-sensitive header
lookup, required-header presence, blank-record skipping, and whole-operation
failure before downstream analysis.

The implemented browser subset is intentionally stricter in three ambiguous areas:
it rejects duplicate or blank header cells and requires an exact field count.
Current `DictReader` can overwrite duplicate header names, represent surplus
fields under a `None` key, or supply `None` for missing fields. Those permissive
edge behaviors are not emitted by repository-generated Files and could silently
lose data in Candidate mapping. Unknown unique named columns remain accepted and
ignored, matching current Python's known-field projection, but the browser must
announce that they were ignored.

The browser importer is intentionally less authoritative than backend
normalization for URL semantics: it treats supplied source URLs as inert strings.
A later Custom Preview remains the canonical place where current ingestion may
reject a URL or other mapped value.

## Competitor Candidate mapping

Each valid data record creates one current `CompetitorMappingCandidate` only
after the whole File and the complete ID range succeed.

| CSV column | Candidate field rule |
| --- | --- |
| `name` | Trim outer whitespace; nonempty required. |
| `genre` | Trim outer whitespace; nonempty required. |
| `platforms` | Split on semicolon, trim each item, discard empty items, require at least one item, and store items joined by `\n` in card state. |
| `positioning` | Trim outer whitespace; nonempty required. Embedded quoted line breaks remain internal content after outer trimming. |
| `differentiators` | Split on semicolon, trim each item, discard empty items, require at least one item, and store items joined by `\n` in card state. |
| `source_label` | Trim outer whitespace; nonempty required. |
| `source_url` | Trim outer whitespace; nonempty required for current Manual Intake readiness, but keep as inert supplied text with no fetch, DNS access, scoring, or browser-side URL validation. |
| `source_type` | If present, trim outer whitespace; otherwise store the empty string. It remains optional. |

Interior whitespace is preserved for scalar candidate fields. List-item order and
duplicate list items are preserved. The importer does not collapse whitespace,
canonicalize URLs, or infer source type.

Every imported competitor row has:

```text
review_state = candidate
provenance_note = ""
boundary_reuse_note = ""
review_note = ""
decision_reason = ""
```

IDs are fresh current-workspace `competitor-N` values allocated from the current
safe next sequence. No file-provided ID is read. Existing candidates remain
before imported rows; imported rows follow file order; byte-identical rows and
same-label rows remain distinct. No row is automatically approved.

## Feedback Candidate mapping

### Feedback TXT

The exact record shape is:

```text
<source label><TAB><feedback>
```

- Split each nonblank physical record on the first tab only. Later tabs remain in
  feedback text.
- Ignore CRLF/LF/CR blank and whitespace-only records; other Unicode line
  separators are not record boundaries.
- Trim outer whitespace from source label and feedback after the first-tab split.
  Both must remain nonempty.
- Multiline TXT feedback is unsupported. A newline ends the record, so every
  continuation line would need its own source label and first tab.
- `source_url` and `source_type` enter Candidate state as empty strings.
- At most 50 nonblank records are accepted; any malformed or excess record
  rejects the entire File.

This matches the current first-tab behavior while making the accepted newline
set explicit. It does not reinterpret a `.txt` File as CSV because it happens to
contain commas or quotes.

### Feedback CSV

Required headers are:

```text
source_label
feedback
```

Optional headers are:

```text
source_url
source_type
```

`source_label` and `feedback` are outer-trimmed and required. Optional metadata
is outer-trimmed when present and otherwise becomes an empty string. Quoted
embedded newlines are supported in `feedback`. `source_url` remains inert
supplied text: it is copied into the existing Candidate field without fetching,
validation, scoring, or interpretation. Optional URL/type metadata therefore
survives import and does not need to be re-entered card by card.

Every imported feedback row has `review_state = candidate` and all four analyst
note fields empty, receives a fresh `feedback-N` ID, preserves file order and
duplicates, and receives no automatic approval.

## Import mutation, atomicity, and workspace state

### Independent append actions

The future UI has two independent explicit actions:

- `Import competitor candidates`
- `Import feedback candidates`

Each action operates on one selected File and appends on success. There is no
paired transaction, replace mode, overwrite dialog, or automatic import on file
selection. A successful competitor import remains committed if a later,
separate feedback import fails.

Append is consistent with current Add and batch behavior and avoids a destructive
replacement confirmation. It also creates accidental re-import risk, so the UI
must state before import and in every success summary that imports append and
duplicates are not removed. That is a standing policy notice, not a claim that
the app detected duplicates.

### Commit point and failure behavior

The import commit point is after all of the following succeed:

1. extension, safe filename, nonzero size, and inclusive 1 MiB limit;
2. local byte read and fatal UTF-8/BOM decoding;
3. complete lexical parse;
4. header and exact field-count validation for CSV;
5. every mapped-field and 25/50 record-cap validation;
6. safe allocation of the complete required ID range from the latest current
   sequence.

Only then may one functional state update append all parsed candidates and one
ref update advance the relevant sequence. A failed import performs zero
Candidate, ID, selection, collapse, filter, find, draft, Custom, Project Records,
or handoff mutation. Existing candidate values and the input error summary stay
available. The selected raw `File` reference is released after every terminal
success or failure.

A logical request token must prevent a late `arrayBuffer()` result from mutating
state after unmount, Reset, or successful Restore. Those existing lifecycle
actions invalidate an in-flight import even if the underlying local read cannot
be physically aborted.

### Visibility, selection, collapse, and focus

On success:

- active review-state filter, find query, and section sort mode remain unchanged;
- existing selected IDs remain selected because append does not make an existing
  row leave the view; imported rows start unselected;
- existing collapse state remains unchanged and all imported rows start expanded;
- the current arrays remain authority; no displayed filter/find/sort derivation is
  written back, and active display sorting does not alter import or source order;
- if at least one imported row is visible under the current filter AND find,
  focus moves to the first visible imported row's first mapped field;
- if none is visible, focus moves to the existing stable filter/find summary;
- the live summary reports imported total, visible total, and counts hidden by
  filter, find, or both, using the current visibility wording contract;
- no handoff, Preview, Run, Save, Replace, or approval occurs.

On failure, focus moves to the per-file error summary and the current filter,
find, selection, and collapse state do not change. Imported rows are never
selected merely because focus moves to one of them.

## Duplicate policy

All duplicate categories are preserved as separate rows:

| Duplicate category | Rule |
| --- | --- |
| Byte-identical data records in one File | Preserve in file order with distinct fresh IDs. |
| Same identifying label with different metadata | Preserve; the human reviewer decides whether either row should be approved, deferred, excluded, edited, or removed. |
| Match with an existing workspace row | Preserve after existing rows with a distinct fresh ID. |
| Re-import of the same File or generated output | Append again and preserve every row with new IDs. |
| Duplicate platform/differentiator list items | Preserve item order and repetition. |

There is no duplicate scan, warning tied to inferred identity, reject rule,
deduplicate option, fuzzy matching, merge, source scoring, identity inference, or
silent coalescing. The standing append/duplicates notice is the only duplicate
warning in A7. Any future deduplication assistance would require its own product
problem, identity contract, privacy review, and approval.

## IDs, numbering, and order

- Imported files cannot supply Candidate IDs, card numbers, evidence IDs, or
  draft sequences.
- Competitor and feedback IDs come from their independent current safe next
  sequences through the existing atomic sequence planner.
- The complete allocation must fit within JavaScript safe integers. Failure
  rejects the whole File and consumes no number.
- Existing rows remain before appended imports. Imported Candidate array order
  equals valid nonblank file-record order.
- Duplicate rows receive distinct IDs.
- Card numbers continue to derive from complete authoritative array positions,
  including rows hidden by filter/find.
- Removing, filtering, finding, selecting, or collapsing does not renumber IDs or
  reorder arrays. Filtering/find remain presentation derivations.
- File data-record number, displayed card number, Candidate ID, draft sequence,
  and eventual `cmp-*` / `fb-*` evidence ID are separate concepts.

## Browser File-reading, privacy, and retention boundary

### Explicit narrow implemented boundary change

React generally does not read externally selected File contents. The sole
exception is an explicit, bounded, Manual Intake-only local candidate import
action used to create non-evidence Candidate rows. Custom Analysis continues not
to read File contents.

Only the explicit Manual Intake Import action calls `File.arrayBuffer()`; file
selection alone does not read. Custom Analysis does not call `File.text()`,
`File.arrayBuffer()`, or `FileReader` for externally selected uploads. It keeps
request-scoped File references and the backend remains its ingestion authority.

### Temporary read versus persisted candidate fields

The temporary local read and the C1 browser draft are different lifecycles:

- Import itself writes no browser storage, IndexedDB, cache, filesystem, backend
  draft, Project Record, analytics event, log payload, public export, or network
  request.
- No File, Blob, ArrayBuffer, decoded raw file snapshot, full path, safe filename,
  import warning, import error, import history, or import metadata enters the C1
  draft.
- After a terminal attempt, the component clears its `File` state and native
  input value. It may keep only a process-memory safe filename in the visible
  terminal status until the next action or lifecycle reset.
- Mapped candidate field values become ordinary current-memory Candidate fields.
  If the user later explicitly invokes Save or Replace, those fields may enter
  the one existing C1 draft under its existing page-session consent.
- Existing C1 disclosure already enumerates candidate IDs/order, review states,
  analyst notes, source labels/URLs/types, competitor descriptions, and raw
  feedback text, so no new consent type, storage key, contract, or version is
  required. A7 adds adjacent import-specific wording that the local read is not
  saved automatically and that a later explicit Save/Replace retains mapped
  fields under that disclosure.
- Import never increments a saved revision. A successful append marks a loaded
  draft dirty through the existing allowlisted Candidate mutation path, while
  leaving the saved value and revision unchanged.
- If no draft is loaded, imported rows are ordinary unsaved current memory. There
  is still no autosave.
- Source URLs remain inert supplied strings throughout Manual Intake. Import does
  not fetch, validate, rank, score, or mark them fresh.

Save/Replace serializes candidate fields only. A selected-but-not-imported File
is excluded. Successful Restore continues to replace current candidate memory,
clear find and transient presentation state, restore safe sequences, and set the
loaded draft clean; A7 also clears import selections/status and invalidates
pending reads. Reset likewise clears import transients and invalidates reads
while leaving any saved draft unchanged. Clear saved draft preserves current
imported Candidate rows just as it preserves other current memory.

There is no second key, File/Blob persistence, raw upload retention, generated
snapshot retention, filename persistence, import history, Project Records reuse,
backend draft, cross-device sync, or automatic expiry added by A7.

## Semantic round trip

Current Manual Intake generated `competitors.csv` and `player_feedback.csv`
Files must be valid A7 import fixtures.

A semantic re-import must preserve:

- candidate-family row count and row order;
- scalar field values after the declared outer-trim normalization;
- platform and differentiator item values and order through semicolon CSV to
  newline card-state conversion;
- optional source URL/type metadata;
- commas, doubled quotes, and embedded quoted CR/LF content;
- the generated CRLF record form.

Re-import appends new Candidate rows. It does not preserve Candidate IDs, review
states, analyst notes, selection, collapse, filter/find state, draft identity or
revision, file metadata, or evidence IDs. The promise is semantic, not
byte-for-byte. A generated File may serialize newline card lists as semicolon
lists and normalized CSV quoting, so bytes are not an identity boundary.

## Relationship to Custom Preview, Run, and evidence

Import changes only Manual Intake candidate memory. It does not:

- call `/api/custom/preview` or any other API operation;
- call Run or a provider;
- mutate Custom form/File/preview/result state;
- create a Project Record;
- create normalized evidence, analysis, source-register rows, evidence-audit
  rows, report content, or export content.

After explicit human review, the existing approved-only handoff still builds new
in-memory `competitors.csv` and `player_feedback.csv` Files. Custom must treat
that handoff as a new draft, clear stale preview/run state, and require a fresh
successful Preview before Run. Only backend ingestion and normalization during
the current analysis path may create `cmp-*` / `fb-*` accepted evidence.

## Accessibility and responsive interaction contract

Each candidate family needs one labelled native file input, accepted-extension
and 1 MiB/25-or-50-record guidance, a safe selected-file summary, an explicit
Import button, and a Remove-selected-file action. The action names are `Import
competitor candidates` and `Import feedback candidates`; labels and descriptions
must have unique stable IDs and programmatic relationships.

The interaction contract is:

- File selection alone does not parse or mutate candidates.
- Import is disabled with no selected File and while another import is active.
  Both import controls expose the local busy state; the relevant region uses
  `aria-busy` and a polite status.
- Remove clears component File state and the native input value and returns focus
  to the relevant input or stable control.
- Every success or failure also clears the native value so the same File can be
  selected and retried without choosing a different File first.
- A failed attempt exposes a concise field error and a focusable assertive error
  summary; keyboard focus moves to that summary. Raw record content is not
  echoed.
- Success uses the visibility focus/announcement contract above. It does not open
  a dialog because append is non-destructive and explicitly disclosed.
- A pending local read uses a request token. Inputs and Import/Remove controls are
  guarded against concurrent imports; Reset, successful Restore, and unmount
  invalidate any late completion.
- Keyboard-only users can select, remove, reselect, import, reach the first
  visible imported card, review it, change state, and continue to handoff.
- Long safe filenames and long controlled errors wrap inside the importer; they
  cannot cause page-level horizontal scrolling or cover controls.

Future browser acceptance must exercise 320, 390, and 640 CSS-pixel widths with
no page-level horizontal overflow, overlap, clipping, or loss of information or
functionality. It must verify keyboard and focus behavior, malformed recovery,
same-file retry, a clean console, and zero import network requests. Connected
Chrome may set real local Files for automated browser upload. Native Windows
picker automation is not a baseline acceptance requirement and must be reported
separately if it is or is not exercised. Real Chrome 200% status follows the
conditional rules in [`AGENTS.md`](../../../AGENTS.md); a viewport proxy is not proof
of browser zoom.

## Implemented runtime acceptance matrix

### Pure parser tests

| Area | Required cases |
| --- | --- |
| File gate | `.csv` competitor; `.txt`/`.csv` feedback; case-insensitive final suffix; unsupported suffix; empty File; exactly 1 MiB; 1 MiB plus one byte; safe filename; MIME ignored. |
| Decode | Plain UTF-8; one leading UTF-8 BOM; invalid UTF-8; no fallback; CRLF, LF, and CR. |
| Competitor CSV | Canonical header and generated order; reordered header; optional `source_type`; unknown unique column warning; missing required header; duplicate header; blank header; quoted comma; doubled quote; embedded CR/LF; blank records; trailing blanks; header only; malformed/unclosed quote; content after closing quote; fewer/more fields; whitespace-required failure; semicolon lists; empty list; 25 accepted and 26 rejected. |
| Feedback TXT | First-tab split; later tabs preserved; blank records; missing tab; empty label/text; multiline unsupported; order; duplicates; 50 accepted and 51 rejected. |
| Feedback CSV | Required and optional headers; optional metadata preserved; unknown column warning; quoted comma/quote/newline; field-count and required-value errors; 50/51 boundary. |
| Mapping | Candidate state; empty notes; inert URL text; newline card lists; fresh-ID input records contain no IDs; file order and duplicate preservation. |
| Atomic result | Any lexical, structural, row, cap, decode, read, or ID-allocation failure returns no candidate subset. Error locations are stable and supplied values are absent from messages. |
| Round trip | Exact current generated competitor and feedback Files, including CRLF, semicolon lists, quoting, doubled quotes, and embedded newlines, re-import semantically. |

Pure tests should use shared byte fixtures or fixture builders that assert both
expected parsed Candidate values and documented intentional differences from
Python. They must not invoke the network, backend, provider, or browser storage.

### Workspace integration

- Independent competitor and feedback imports append without changing existing
  rows, notes, review states, or the other candidate family.
- Success allocates contiguous fresh safe IDs at commit time, starts Candidate
  and expanded/unselected, preserves order/duplicates, and advances only the
  relevant sequence once.
- Every failure and stale async completion leaves both arrays and sequences
  unchanged; a later success uses the next unconsumed ID.
- Active filter/find stay unchanged. Tests cover all visible, all hidden by
  filter, all hidden by find, hidden by both, and mixed visibility, including
  exact focus and announcements.
- Existing selection and collapse remain; imported rows start unselected and
  expanded. Imported rows never become array-authority through a filtered view.
- A successful import marks a loaded draft dirty but performs zero storage
  writes. Save/Replace later includes candidate fields under the unchanged C1
  key/contract/version; saved revision changes only on that explicit action.
- Selected File, filename, raw bytes/text, warnings, and import status are absent
  from serialized draft data. Save with only a selected, unimported File stores
  no File material.
- Reset and successful Restore clear import transients and invalidate pending
  completion; Restore still clears find under the existing contract. Clear saved
  draft leaves current imported rows unchanged.
- Handoff excludes every imported row until it is explicitly approved and
  complete. Approved imported rows serialize in full-array order; non-approved
  rows and notes remain excluded.
- Generated Files re-import semantically as new Candidate rows, never as restored
  IDs/review states/notes.
- Import never triggers handoff, Preview, Run, provider, Custom state, Project
  Records, or evidence creation.

### Boundary regression

The implemented React-local ownership regression tests prove:

- the FastAPI route inventory remains exactly nine operations;
- an import performs zero `fetch` calls;
- Custom React still does not read externally selected File contents;
- only the explicit Manual Intake import calls `arrayBuffer()`;
- C1 still uses only `gmi.manual-intake-draft`, contract
  `gmi.manual_intake_draft`, version `1`, with no autosave or automatic Restore;
- no IndexedDB, second storage key, Project Records mutation/reuse, import
  history, or File/Blob/raw snapshot retention appears;
- fresh successful Preview remains required before Run after approved-only
  handoff;
- public schema `3c.3`, mock default, OpenAI competitor-summary-only boundary,
  deterministic analyzers, accepted-evidence semantics, reports, and exports are
  unchanged.

### Browser acceptance

Connected Chrome acceptance should use real local test Files for competitor CSV,
feedback TXT, and feedback CSV, plus malformed and same-file retry cases. It must
cover keyboard/focus, 320/390/640 reflow, long safe filenames/errors, clean
console, and import request count zero. One critical flow must exercise:

```text
import Candidate
-> explicit review and approval
-> approved-only handoff
-> fresh Preview
-> explicit deterministic mock Run
```

Representative capacity acceptance should include 25 competitor rows and 50
feedback rows. The native Windows picker and real Chrome 200% result must be
reported according to the repository verification policy without substituting
viewport emulation for either.

## Approved Phase 5A-A7 runtime slice

**Name:** Phase 5A-A7 — Manual Intake Bounded Candidate File Import MVP

**Class:** frontend-only runtime

**User story:** As an analyst with an existing canonical competitor CSV or
feedback TXT/CSV, I can explicitly import bounded rows into Manual Intake as
unapproved Candidates, review them, and use only approved complete mappings in
the existing Preview-before-Run flow.

### In scope

- one pure no-dependency TypeScript UTF-8 CSV/TXT parser implementing this exact
  subset;
- two independent labelled file selectors and explicit append actions;
- 1 MiB and 25/50 limits, atomic validation, safe errors, and safe filenames;
- exact competitor/feedback mapping, Candidate/empty-note defaults, fresh IDs,
  duplicate/order preservation, and expanded/unselected state;
- filter/find visibility announcements, keyboard/focus, retry, Reset/Restore
  invalidation, and responsive behavior;
- loaded-draft dirty integration with no automatic storage write;
- current generated-File semantic round trip;
- focused, compatibility, full offline, and Connected Chrome acceptance required
  by the current repository policy;
- narrow documentation updates after runtime/browser acceptance, with
  delivery status stated accurately at each authority checkpoint.

### Approved implementation and authority files

The exact six runtime/test/style files are:

- new `frontend/src/manualIntakeFileImport.ts`;
- new `frontend/src/manualIntakeFileImport.test.ts`;
- `frontend/src/ManualIntakeWorkspace.tsx`;
- `frontend/src/ManualIntakeWorkspace.test.tsx`;
- `frontend/src/styles/manual-intake-workspace.module.css`;
- `frontend/src/CustomAnalysis.test.tsx` for the narrowed File-reading boundary
  regression.

`frontend/src/ManualIntakeCandidateFind.test.tsx` is not an A7 change. After all
runtime/browser gates passed, the approved current-authority update added exactly
`AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`, `docs/architecture.md`,
`docs/project-positioning.md`, `docs/demo_walkthrough.md`,
`docs/history/milestone_history.md`, this file,
`docs/assisted_manual_source_intake_review_workbench_planning.md`,
`docs/source_candidate_lifecycle_evidence_review_planning.md`, and
`docs/source_intake_planning_index.md`.

### Out of scope

- backend/API changes or a tenth FastAPI operation;
- Python ingestion, model, schema, provider, analyzer, evidence, report, or export
  changes;
- dependencies, XLSX/JSON/ZIP, packets, directories, multiple simultaneous
  Files, drag-directory import, encoding guessing, or non-UTF-8 fallback;
- replace import, paired import, automatic import, approval, Preview, Run, Save,
  Restore, handoff, or Project Record creation;
- duplicate detection, fuzzy matching, merging, source scoring, ranking,
  freshness, URL fetch/validation, connectors, scraping, or live research;
- new storage keys, draft version migration, raw File/snapshot retention, import
  history, backend draft, Project Records reuse, or sync;
- Streamlit or CLI parity.

### A7 stop conditions

Stop before implementation or during verification if:

- the parser cannot satisfy the exact grammar and fixtures without a new package
  or weakened correctness;
- canonical generated Files cannot semantically re-import;
- implementation requires an API/response change or changes the exactly-nine
  operation inventory;
- File bytes, decoded text, filename, or import history would need persistence,
  logging, analytics, or network transfer;
- C1 needs a new key, contract/version, consent type, or File/Blob field;
- atomic Candidate/ID mutation, async invalidation, filter/find focus, or
  Preview-before-Run cannot be preserved;
- runtime scope reaches Python, schema, provider, analyzer, evidence,
  report/export, Project Records, non-UTF-8, richer file types, deduplication, or
  automatic actions;
- required frontend/offline/browser verification is unavailable or fails.

## Stable invariants and approval status

A6 historically changed documentation only. The separately approved A7 changes
only the Manual Intake File-reading exception and bounded Candidate import under
the invariants above. It does not change public schema `3c.3`, deterministic mock
default, optional OpenAI competitor-summary-only behavior, deterministic
analyzers, exactly nine local FastAPI operations, normalized current-run `cmp-*`
/ `fb-*` accepted evidence, `source_register`, `evidence_audit`, Custom
File-reading behavior, fresh Preview-before-Run, metadata-only Project Records,
raw-input/generated-snapshot retention, C1's one key/contract/version,
autosave/Restore rules, find lifecycle, or delivery-surface strategy.

**Conclusion:** Phase 5A-A7 — Manual Intake Bounded Candidate File Import MVP was
implemented, verified, fast-forward merged, and pushed at material implementation
`1ee3de4b5955a085e7612bd130a7d1c282266a02`, with sole parent and baseline
`be2829ef2a7bb1f1917d203c09a291931f7c7ec5`; current pushed `main` after the
compact status correction is `f25b9250c0e16863397e8b4fb7f698bf301f0e04`.
No A7 pull request, tag, or Release action occurred. This completed status does
not authorize adjacent runtime expansion.
