# Phase 6G-G12.1 — Immutable Automatic-Report History Storage Foundation

## Classification and authority

This approved slice is a `backend-only storage/service foundation` with
offline-only tests, zero API, zero React, zero provider request, and zero
configuration wiring. Its starting pushed `main` authority is commit
`f83d61c565d9b90b16bf2ccdbaf8f1e4b26a5bff`, tree
`a499df90420e46753f2028a3b84cf5ab5bb50c16`, with sole parent
`a270d41085030d80db6b68890383927766fef00e`.

The exact approved problem is to give successful selected-game automatic-report
public results a separate, explicit-root, immutable, recoverable backend history
foundation. G12.1 does not capture generation-route responses and does not make
history reachable over HTTP or in the frontend.

## Ownership boundary

The two persistence domains remain deliberately separate:

```text
ProjectPersistenceService
    -> LocalJsonStorage
    -> Project Records only

AutomaticReportHistoryService
    -> AutomaticReportHistoryStorage
    -> Automatic Report History only
```

Automatic-report history has its own typed publication boundary, storage models,
errors, storage class, service, layout, transaction protocol, reconciliation, and
tests. It does not add history methods to `LocalJsonStorage`, reuse Project Record
models or error meanings, write to `/api/projects`, or migrate Project Records.

## Explicit root and layout

Both service and storage require an explicit backend `Path` constructor argument.
There is no default root, environment read, `AppSettings` field, home/repository/CWD
fallback, browser-selected root, or frontend-visible root. Paths and roots are not
persisted in index, manifest, metadata, result, or errors.

The owned layout is:

```text
<explicit_root>/
└─ automatic-reports/
   ├─ index.json
   ├─ reports/
   │  └─ <report_id>/
   │     ├─ manifest.json
   │     ├─ result-metadata.json
   │     ├─ report.md
   │     └─ report.json
   ├─ .transactions/
   └─ .deletions/
```

Every bundle contains exactly those four files; missing or unknown files fail
closed. A wholly absent history directory is a valid empty store. An existing
history directory with no index is valid only when its three known internal
directories are empty. `list()` returns an empty result without writing. The first
successful save creates the structure and index. Any report, transaction, deletion,
or unknown artifact without an index is invalid.

## Eligible successful publications

The typed allowlist contains exactly:

```text
research_report_igdb_game_profile_run
research_report_wikidata_game_profile_run
research_report_igdb_wikidata_game_profile_run
research_report_igdb_steam_store_profile_run
research_report_igdb_steam_store_browser_page_run
research_report_igdb_steam_store_player_feedback_run
research_report_igdb_steam_store_player_feedback_browser_page_run
```

These map respectively to the seven storage-only report families
`igdb_game_profile`, `wikidata_game_profile`, `igdb_wikidata_game_profile`,
`igdb_steam_store_profile`, `igdb_steam_store_browser_profile`,
`igdb_steam_player_feedback`, and `igdb_steam_player_feedback_browser`. A lawful
one-source G11C partial publication remains part of the combined operation.

Examples, technical demos, Custom Analysis, Manual Intake, Project Records,
pairing operations, failed/cancelled/partial failure responses, raw provider or
review bodies, reviewer identity, browser material, pairing secrets, credentials,
prompts, raw OpenAI traffic, stack traces, environment files, storage roots, and
absolute paths are not eligible.

## Typed publication and safe metadata boundary

`research_reports.published_results` is the second defensive authority after the
existing operation-specific public projection. It accepts no untyped payload or
arbitrary metadata after validation. Strict frozen models use `extra="forbid"` for
the operation, run metadata, lineage request, and discriminated operation-specific
safe metadata.

For the six ordinary families, the top level is strictly
`AutomaticResearchReportExport`, with schema
`automatic_research_report_v1` and report contract `general_game_report_v1`.
Report ID, generated time, schema/contract, provider identity and mode, model and
prompt-version labels, provider-call count, run metadata, and exact Markdown must
agree.

The combined family preserves the
`selected_igdb_wikidata_research_report_v1` outer object containing
`selection_binding`, `source_coverage`, `conflict_groups`, nested `report`, and
outer `markdown`. The shared outer model and deterministic renderer now live in a
pure `research_reports` module; the existing API module imports and re-exports the
model. The wrapper is never flattened. Its outer Markdown is re-rendered and must
match exactly, while the nested automatic report is independently validated.

`result-metadata.json` contains only bounded storage-owned summaries: version,
identity, operation/family, saved/generated times, public schema versions,
research-object identity, source identity fields, fixed five-state section counts,
safe provider metadata, a discriminated operation summary, lineage, and plaintext
retention policy. It contains no generic dictionary, prompt body, raw source text,
raw review, private browser state, secret, root, or path.

## Versions, bounds, and canonical bytes

The index, manifest, metadata, transaction, and lineage versions are all `1`.
Storage models are strict, frozen, extra-forbidden, bounded, and UTC-only. Report
IDs retain the current `^report-[0-9a-f]{12}$` authority.

Artifact bounds are:

| Artifact | Maximum bytes |
|---|---:|
| `manifest.json` | 64 KiB |
| `result-metadata.json` | 256 KiB |
| `report.md` | 1 MiB |
| `report.json` | 1 MiB |
| active records | 5 |

Reads use stat-before-open, bounded `limit + 1` reads, open-handle identity and
size checks, stat-after-read identity checks, strict UTF-8, no BOM, exact byte
counts and SHA-256, then typed parsing and cross-file validation. Arbitrarily large
text is never decoded before its bound is enforced.

`report.md` is the exact published `rendered_markdown`: UTF-8 without BOM,
canonical LF, exactly one required final LF, no trim, repair, CRLF conversion,
storage header, or re-render for ordinary reports. For combined reports it is the
outer deterministic Markdown, not the nested report Markdown.

`report.json` is backend-canonical UTF-8 without BOM using `ensure_ascii=false`,
two-space indentation, model/public-object field order, `sort_keys=false`,
`allow_nan=false`, and one final LF. This matches the current browser
`JSON.stringify(data.json_export, null, 2) + "\n"` download contract. Storage-owned
JSON uses the same encoding/indent/final-LF rules with `sort_keys=true`.

The manifest describes `result-metadata.json`, `report.md`, and `report.json` with
filename, media type, SHA-256, and byte count, plus a digest over their canonical
descriptor tuple. It does not hash itself. The index stores the manifest SHA-256
and byte count.

## Index, retention, and idempotency

`index.json` is the sole active-record authority, never a cache. The storage does
not scan bundles to rebuild or activate records. It enforces version `1`, retention
limit `5`, zero-to-five unique records, exact referenced bundles, and ordering by
`saved_at DESC`, then `report_id ASC` for an exact deterministic tie.

Retention is the global latest five across games, providers, operations, families,
and lineage roots. A sixth save fully validates and publishes its inactive bundle,
atomically commits a five-record candidate index, and only then hides and cleans the
evicted bundle. A cleanup failure cannot restore a six-record index or remove the
new active report.

An exact replay of an active report ID compares canonical report bytes, safe
metadata, operation, scope, and lineage request without a newly generated time. It
is a no-op that preserves saved time and order, writes no bundle/index/transaction,
and causes no eviction. Different content under the same active ID raises
`AutomaticReportHistoryConflictError`. There is no permanent historical-ID ledger;
an ID whose bundle was completely deleted or evicted may later be saved anew with a
new saved time.

## Atomic mutation and recovery

All operations acquire a canonical-root-keyed process-local `RLock`. Save performs:

```text
reconcile
-> validate normalized candidate
-> allocate saved time and lineage
-> build canonical bundle and immutable transaction
-> write and read back staging
-> rename new bundle to inactive final location
-> atomically replace index.json                 # sole active commit point
-> hide/tombstone evicted bundle
-> clean exact transaction-owned residue
```

The transaction owns an immutable `transaction.json`, `candidate-index.json`, and
save staging bundle. Its bounded manifest records kind, transaction/report IDs,
pre-index and candidate-index hashes, exact new/old manifest hashes, and only
canonical relative paths. The recovery authority is published only after its
candidate bytes exist. Index file publication uses a flushed/fsynced same-directory
temporary file and `os.replace`; bundle and tombstone publication use directory
rename to a nonexistent same-root target.

Before the index commit, failure preserves the old index and rollback may remove
only exact transaction-owned staging or a newly published inactive bundle whose
report ID and manifest hash match while the index still equals the pre-index.
Rollback never scans or guesses. A changed or pre-existing identity fails closed.

After the index commit, committed state is never rolled back. Mutation results can
return `committed=true, cleanup_pending=true`. A recognized pending committed
transaction permits read-only `list()` and `read()` with `cleanup_pending=true` and
no writes. The next save/delete explicitly reconciles first and cannot begin if
cleanup still fails.

Explicit `reconcile()` compares the current index hash with the immutable pre-index
and candidate-index hashes. A pre-index match removes only proven uncommitted task
state. A candidate-index match preserves the committed state and completes exact
hide/tombstone/cleanup. Any other hash, version, path, manifest identity, candidate
hash, extra target, orphan bundle, unknown transaction, or unknown deletion
tombstone fails closed. No state is silently repaired by `list()`.

Delete validates an active target, commits an index without it, then moves the exact
bundle into `.deletions` and performs best-effort recursive cleanup. The index
replacement is the delete commit point. Cleanup failure is pending committed work,
not a delete rollback. Inactive/nonexistent IDs raise the independent history
not-found error.

## Lineage

G12.1 accepts only `initial` and `rerun_same_scope`.

Initial reports have no parent, root equal to their own report ID, generation zero,
no parent snapshot, and a deterministic safe scope hash. Same-scope reruns require a
different active, fully validated parent; inherited root; generation exactly parent
plus one; identical scope hash; and an exact bounded parent snapshot containing only
identity, lineage, times, operation/family, research-object identity/title, and
scope hash.

The scope projection contains family, research-object identity/revision, and typed
operation-specific public source/selection/language/browser distinctions. It omits
report ID, generated time, raw material, secret, capsule, and path. These invariants
reject self-parent and cycles. A child may evict its parent during the same global
latest-five commit. Later parent deletion/eviction does not cascade, mutate the
child, resurrect the parent, or require recursive chain reads.

## Concurrency and Windows filesystem boundary

Every storage instance resolving to the same canonical root shares one process-local
writer guard. Save, list, read, delete, and reconcile use that guard. Exact same-ID
concurrency becomes one create plus one no-op; conflicting same-ID concurrency
becomes first commit plus conflict; simultaneous sixth writes re-read serialized
state and finish with five; save/delete and reads/mutations cannot observe a partial
index transition.

Cross-process locking, multi-worker guarantees, network filesystems, and distributed
concurrency are explicit non-goals.

All paths are contained below the normalized explicit root. Report and transaction
IDs are strict; relative paths reject traversal, absolute, drive, UNC, device, and
extended-namespace forms. Existing path components and tree entries are checked
with `lstat`; symbolic links and Windows reparse points/junctions fail closed.
Containment and link/reparse state are rechecked around reads, writes, renames, and
deletes. Staging, index temporary files, final bundles, and tombstones stay on the
same explicit root/volume. Open file handles are closed before directory rename.
The contract does not claim POSIX directory fsync or absolute power-loss durability;
the transaction manifest owns process-crash recovery.

## Error and retention contract

The independent error family is:

```text
AutomaticReportHistoryError
├─ AutomaticReportHistoryNotFoundError
├─ AutomaticReportHistoryValidationError
│  ├─ AutomaticReportHistoryVersionError
│  └─ AutomaticReportHistoryConflictError
└─ AutomaticReportHistoryWriteError
   └─ AutomaticReportHistoryCleanupError
```

It does not inherit Project Records `StorageError` and has no FastAPI mapping in
this slice. Messages are bounded and actionable without roots, paths, payloads,
report content, provider details, credentials, or stacks.

History is plaintext local filesystem storage. There is no application-layer
encryption, automatic TTL, or secure-erase guarantee. Delete is best-effort
filesystem deletion; backup and cloud-sync retention are outside application
control. G12.1 has no automatic capture, history API, environment/configuration
wiring, browser-selected root, or frontend root exposure.

## Verification matrix

Offline tests cover the seven eligible families, ordinary and combined browser-byte
goldens, lawful combined partials, strict run/outer/inner/Markdown parity, safe
metadata, empty and first-save behavior, exact replay/conflict, global latest-five,
eviction/delete/reinsert, lineage and parent independence, version/corruption/bounds,
UTF-8/BOM/LF/cross-file failures, containment/link checks, exact rollback,
pre/post-commit restart reconciliation, cleanup-pending behavior, orphan/unknown
state, two-instance concurrency, race serialization, and privacy allowlists.

Preservation gates cover the existing Project Records storage/service behavior,
selected-report public projections, G11C outer/API parity, schema versions, exactly
23 FastAPI operations, exactly 22 health capabilities, full clean and hostile
offline backend suites, and the clean/hostile canonical offline CLI verifier.

The following gates are **OMITTED — NOT PASSED** because this is backend-only:
frontend typecheck/tests/build, WebExtension tests/build, browser acceptance, real
Chrome at 200%, screenshots, native Save As, live provider requests, and
Docker/deployment.

## Non-goals and delivery

This slice does not implement `GMI_REPORT_HISTORY_ROOT`, an API route, generation
capture or response `history_capture`, React/Saved work runtime, reopen/download/
delete UI, refinement intent, provider rerun, source/competitor editors, analyst
private material, live providers, Project Records migration, dependencies,
containers, deployment, authentication, multi-user behavior, tags, or Releases.
G12.2, G12.3, G12.4, and G12.5 are not implemented here.

Delivery uses a local-only feature branch/worktree, material commit, fresh moved-main
check, direct fast-forward of local `main`, first push of `main`, compact pushed-
status correction, second push of `main`, and native/direct/GitHub reconciliation.
There is no PR, remote feature branch, merge commit, force push, tag move, or Release
change.

The fixed Release authority remains annotated tag
`v0.9-provider-neutral-game-research`, tag object
`3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target
`6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and GitHub Release ID `370723421`,
title `v0.9 — Provider-Neutral Game Research`, published/latest, non-draft,
non-prerelease, with zero custom assets.

Delivery was authorized, but no executable tag or Release contract was part of
this slice.
