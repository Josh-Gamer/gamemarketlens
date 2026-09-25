# Documentation Review — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 1939–2056 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Documentation review policy

Every implementation slice must review at least:

- `AGENTS.md`;
- `PROJECT_HANDOFF.md`;
- `README.md`;
- `docs/architecture.md`;
- `docs/sample_report.md`;
- `docs/project-positioning.md`;
- `docs/demo_walkthrough.md`.

Only affected documentation needs modification. Update docs in the same slice
when behavior, CLI usage, delivery-surface ownership, FastAPI, React, report/export contracts,
schema, providers, architecture, positioning, run commands, quality checks, or
material milestone state changes.

### Public documentation lifecycle status

Current public and reviewer documentation should describe shipped capability
behavior, current user workflows, stable product boundaries, current
architecture contracts, and reviewer or demo instructions. This applies at
least to `README.md`, `docs/architecture.md`, `docs/project-positioning.md`, and
`docs/demo_walkthrough.md`.

Use stable capability wording such as `Phase X adds ...`, `The current workspace
supports ...`, or `This capability preserves ...`. These documents must not
normally present short-lived Git delivery state as current product truth,
including `branch-local`, `approved feature branch`, `uncommitted`, `unmerged`,
`unpushed`, `Git integration pending`, `push pending`, `pushed-main authority
alignment pending`, `approved local implementation`, or `local status`. Stable
material implementation SHAs may remain when useful; the restriction is on
transient branch, merge, and push state presented as current truth.

Precise branch, worktree, commit, merge, and push state belongs by default in
`PROJECT_HANDOFF.md`. Historical delivery state belongs in
`docs/history/milestone_history.md` or an explicitly time-scoped historical
planning or decision record.

Do not blindly replace transient-looking wording found by a targeted search.
Classify each relevant hit as current contradictory wording, historical or
explicitly time-scoped wording, already-correct current wording, or unrelated
wording. Legitimate history includes milestone ledger entries, facts explicitly
qualified with `at the time`, `historical`, or equivalent language, preserved
planning decisions, an operational handoff that is still in progress, and
accurate descriptions of earlier commits, branches, tags, or Releases. Do not
rewrite Git history, commit messages, Release history, milestone chronology, or
correct historical facts merely to remove a search term.

After complete Git follow-through under the automatic delivery envelope for an
explicitly approved slice or under separately explicit Git delivery, and after
every selected push and compact status correction succeeds, perform a read-only
or static public-authority stale-wording audit before reporting complete
closure. At minimum, inspect:

- `AGENTS.md`;
- `PROJECT_HANDOFF.md`;
- `README.md`;
- `docs/architecture.md`;
- `docs/project-positioning.md`;
- `docs/demo_walkthrough.md`;
- `docs/history/milestone_history.md`.

At minimum, search for `branch-local`, `approved feature branch`, `uncommitted`,
`unmerged`, `unpushed`, `not yet pushed`, `Git integration`, `integration
pending`, `push pending`, `pushed-main authority alignment`, `authority
alignment pending`, `local status`, `approved local`, `remain pending`, and
`remains pending`. Search commands are audit tools only and do not authorize
regex, fuzzy, or bulk repository replacement; the Windows exact-edit protocol
continues to govern every edit.

The audit must classify its hits, compare current public wording with the final
GitHub pushed state, confirm that no merged and pushed capability is still
presented as pending, preserve legitimate historical or time-scoped wording,
and state the result in the final report. It is a closure gate, not a blanket
documentation-update requirement; unaffected files remain unchanged.

If the final audit finds current public or reviewer wording that contradicts the
final pushed authority:

- do not report complete closure or dismiss the contradiction as immaterial;
- do not silently add public documents to the default compact two-file status
  correction or otherwise expand the approved scope;
- preserve successful commits, merges, and pushes;
- report partial completion accurately; and
- request a separately approved, bounded docs-only public-authority alignment
  scope decision. This is approval for expanded documentation content, not a
  second request for the runtime slice's already-authorized Git delivery.

Use this standard report sentence: `Git delivery succeeded, but public authority
documentation remains unsynchronized.` If the approved primary implementation
scope already includes an affected public document, use stable wording there
before its implementation commit; do not knowingly leave transient wording for
a later status commit to repair.

The normal compact post-push status correction remains limited to
`PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`. This audit does not
make `README.md`, architecture, positioning, or walkthrough updates mandatory;
those files may change only when already in the approved primary scope or when
the user separately approves a bounded authority-alignment slice.

This audit applies to GitHub pushed repository documents and creates no routine
Project Sources refresh or re-upload requirement. The existing GitHub-first and
Project Sources fallback policy remains unchanged.

Final reports must state:

- documentation changed;
- documentation reviewed without changes and why;
- current schema and provider boundary;
- verification performed or intentionally omitted;
- selected delivery path and branch, commit, merge, push, pull-request, tag,
  Release, and status-correction state.

For a pure docs-only slice, runtime gates may be omitted only under the
conditions in `Tests and quality gates`. Do not describe omitted gates as
passed.

<!-- End of retained source segment. -->
