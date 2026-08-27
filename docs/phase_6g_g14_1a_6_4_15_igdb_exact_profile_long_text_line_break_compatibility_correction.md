# Phase 6G-G14.1A.6.4.15 — IGDB Exact-Profile Long-Text Line-Break Compatibility Correction

## 1. Status and scope

This explicitly user-approved backend runtime correction starts from clean pushed
`main` `d47696060ed60f84ea5de332ba6af1a2220a0cb3`, tree
`703827466ccdc93dc7eee7091b93081c15d5efe7`, sole parent
`375eaf8a842ae4c8653af730d7418c7e6400b897`. Local `main`, tracking,
native direct-remote, and GitHub connector authority agreed at that commit before
local-only feature branch
`codex/phase-6g-g14-1a-6-4-15-igdb-long-text-line-breaks` was created.

The slice changes only the private exact-profile IGDB projection of `summary` and
`storyline`. It accepts ordinary paragraph line breaks, canonicalizes their
representation, and retains every other existing text-safety and size boundary.

No request, endpoint, provider query, credential lifecycle, call budget, retry,
public schema, Source Record schema, report schema, matching rule, persistence,
frontend, WebExtension, operation, or health capability changes. Inventory
remains exactly 30 FastAPI method/path operations and 30 health capabilities.

## 2. Diagnostic basis

The separately approved repository-write-free post-G14.1A.6.4.13 acceptance
completed one aggregate search and one combined-report attempt for the explicitly
selected 2023 remake. Identity search returned both Wikidata and IGDB members,
but report-time IGDB exact-profile revalidation failed with the existing safe
`source_response_invalid` result. Wikidata and the two bounded OpenAI calls
completed, so the truthful terminal result was `wikidata_partial` with one
Wikidata Source Record. G14-E03 and G14.1A therefore remained **Valid Fail**.

A separately approved read-only live diagnosis localized the failure after the
IGDB token, validation, and exact Games response stages and before exact-profile
publication. The exact target and all nested collections projected when only
`summary` was absent. The received summary was an otherwise valid bounded string
whose sole unsafe class under the existing projector was one LF paragraph break.
Deleting only that field made the complete projection pass.

The diagnosis retained no raw provider payload, summary text, credential, token,
provider identifier, private exception, download, or machine-specific path in
the repository. Checked-in regressions use synthetic values only.

## 3. Private long-text normalization contract

Only `_project_long_text` for IGDB `summary` and `storyline` uses the new private
normalizer. It performs these operations in order:

1. require an exact JSON string;
2. reject NUL, Tab, every C0 control other than CR and LF, DEL, and UTF-16
   surrogate code points without removing them;
3. canonicalize CRLF and lone CR to LF;
4. apply NFC and trim only outer whitespace;
5. reject empty normalized text and recheck the unsafe-character boundary;
6. retain the existing 6,000-scalar and 24,000-byte receive bounds; and
7. retain the existing 2,000-scalar projected bound and typed truncation event.

Internal LF paragraph boundaries are preserved in the typed projection. The
canonical JSON serializer escapes them deterministically. All ordinary IGDB text
fields continue to use the global strict `normalize_bounded_text` contract, and
that global authority is unchanged.

## 4. Publication and failure behavior

The correction removes one false-negative projection failure. It does not turn
malformed text into partial source material: a forbidden control, surrogate,
wrong type, empty normalized string, or bound violation still invalidates the
whole exact-profile response and maps through the existing safe error path.

When both exact providers otherwise succeed, a lawful multi-paragraph IGDB
summary or storyline can now reach the existing bounded extraction segments and
the existing `igdb_game_profile` Source Record beside the existing
`wikidata_game_profile` Source Record. No raw text field is added to the public
Source Record contract, and no source is treated as a fallback or truth winner.

## 5. Offline regression contract

Synthetic coverage proves:

- LF is accepted and preserved for both `summary` and `storyline`;
- CRLF and lone CR normalize to LF for both fields;
- canonical JSON contains escaped LF and no raw CR or LF;
- NUL, Tab, other representative C0 controls, DEL, and surrogates still fail
  atomically for both fields;
- line-break-only content remains invalid after normalization;
- the existing exact query, token/validate/Games/revoke lifecycle, receive caps,
  projection cap, and typed truncation events remain unchanged; and
- the combined API path carries normalized IGDB summary/storyline segments into
  the bounded extractor and publishes both existing source types.

The two directly owning test files pass 104/104. Ruff format and lint pass over
200 backend files, strict mypy passes over 200 source and test files, and clean
plus exact seven-variable-hostile full pytest each pass 2,339/2,339. The hostile
full run emitted one non-failing Pydantic schema-generation warning from the
unrelated concurrent Project Records test; an exact hostile warning-as-error
rerun of that test passed 1/1 without a warning. Neither run triggered the
network nor OpenAI construction guard. The exact inventory gate passes 2/2 at
30 operations / 30 capabilities.

Frontend, WebExtension, browser/real-Chrome, native-download, Steam,
live-provider, model, and live post-correction acceptance gates are omitted—not
passed. This implementation makes no provider or model call and does not use a
credential or repository `.env`.

## 6. Gate effect

This offline correction does not predetermine the live gate. G14.1A remains
**Valid Fail** pending a separately approved post-delivery live acceptance on
final pushed `main`. Profile/Identity Gate 1 and Overall Gate 1 remain not
accepted; G14.1B remains blocked, not eligible, and not started.

## 7. Documentation review

`AGENTS.md`, `PROJECT_HANDOFF.md`, `README.md`, architecture, sample report,
positioning, and demo walkthrough are reviewed. Architecture changes only to
record private IGDB long-text ownership. This subject contract, the handoff, and
milestone history record the slice. README, sample report, positioning, and demo
walkthrough require no change because user workflow, public schema, report
presentation, and runtime inventory remain fixed.

## 8. Delivery

Delivery uses the default direct fast-forward path: local feature branch,
verified material commit, fresh moved-main guard, fast-forward of local `main`,
push of `main`, compact pushed-status correction, and second push. No pull
request, remote feature branch, merge commit, force push, tag, GitHub Release,
asset, or repository-metadata action is part of the slice.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
