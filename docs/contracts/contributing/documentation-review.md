# Documentation Review — Complete Segment

Normative contributor rules. MUST READ when the root AGENTS task-domain table applies.
Originally relocated from AGENTS.md lines 1939–2056 at
`59c3ae5e5e6b532471ec951025f677d2f2bf13e7`. The October 13, 2026 user-approved
[maintenance amendments](../../project/deployment-documentation-maintenance.md#rule-amendment-map)
supersede only the named delivery/documentation obligations; independent safety,
authority and evidence requirements remain binding.

## Documentation review policy

Read AGENTS for common boundaries and operation triggers. Read handoff's current
work when continuing a task; use the docs index when navigation is needed.
Read only triggered rule owners and affected topics. This replaces the former
universal three-entry reading sequence. Privacy, authority and truthful-evidence
duties always apply; their detailed procedures are consulted when relevant.
Historical constraints, failures, custody and provenance are read on demand.
A contracts path is neither a waiver of applicable rules nor a universal reading
assignment. Recommendations remain distinct from mandatory conditions.

Only affected documentation needs modification. Review public guides when their
behavior, run commands, architecture, product boundaries or acceptance claims
could change. The [sample guide](../../guides/samples-and-screenshots.md) replaces
the obsolete docs/sample_report.md review pointer.

### Single-owner maintenance

These requirements supersede the previous per-slice record/ledger and fixed
post-push correction rules, as explicitly approved on October13,2026:

1. Each current fact has one principal maintained location. Runtime adoption
   belongs to the runtime baseline; source support to its matrix; work/blockers
   to handoff; tests and adoption receipts to the affected topic. Link elsewhere.
2. Update an existing topic first. A routine small fix does not automatically
   create a document. A new record needs an explicit purpose and maintenance
   owner, and a reason an existing topic cannot reasonably hold it. Change docs
   for changed behavior, interfaces, configuration, work or evidence, not as
   mandatory companion edits.
3. Replace handoff's current state. Completed work leaves the active snapshot
   for its topic/history link; do not append complete delivery narratives.
4. Ledger records material milestones, adoptions and decisions, not every edit.
5. Keep each evidence set together, including failures and unknowns. Other
   entries use short conclusions and links. Precise observation times, SHAs,
   CI/deployment IDs and recovery receipts remain valid in their owning records.
6. Determine must-read scope by task relevance. Historical approvals never
   grant current operations.
7. Use Git provenance for superseded committed prose instead of repeatedly
   copying large files into archives. Independently retained evidence, fixed
   proof inputs, custody and usable recovery manuals keep their own contracts.
8. Review README above 200 lines and the docs index above 80 for duplication
   and stale content. Aim for 100–120 readable lines in the AGENTS core.
   For PROJECT_HANDOFF.md, aim for 150–250 readable body lines. A shorter
   complete handoff needs no padding. At 251–300, flag growth automatically
   and inspect the change for repetition and stale guidance. At 301–400,
   review why the handoff grew, what must stay and how to simplify it.
   Above 400, prioritize consolidating duplication,
   retiring obsolete instructions and correcting ownership, then review again.
   Count necessary compatibility appendices separately and report full size.
   Inspect character count and actual task reading scope, too.
   For a topic above 600 lines or 48 KiB, or one mixing current instructions with
   repeated delivery history, review the affected sections for separate roles
   and duplicate ownership before adding another long record. This does not
   make unrelated large topics mandatory reading for every task.
   These are review triggers, not hard limits. Choose a short current summary,
   an existing topic section or a link to external execution evidence before
   appending detail. Merge duplication before splitting another file; do not
   concatenate long lines or hide repeated rules to meet a count. Preserve valid
   constraints, unique evidence, unknowns and unfinished obligations.
9. Do not create records of records or recursive status commits. Meaningful
   later evidence corrections are allowed; never preclaim a future CI, deploy,
   merge, push or acceptance result to avoid such a correction.

Keep document roles explicit: current guide, normative rule, implementation
evidence, history or proposal. State exactly which portion is superseded.
Safety, privacy, data, fees, authorization, truthful evidence and failed/unrun/
user-omitted acceptance remain mandatory. Engineering and verification modules
apply to their affected tasks; optional recommendations and dated reference
material do not silently become new gates.

Replace obsolete current text or label it historical. Avoid parallel current
versions; at batch closure, check for duplicated facts, navigation and unnecessary
records.

The root README set has one maintained English source (`README.md`) and two
localized entry points (`README.zh-CN.md`, `README.zh-TW.md`). For changes to
features, limits, links or key run instructions, check and update all three in
the same slice. Keep their core structure and facts aligned; preserve product
names, commands, variables and paths. Verify the relative language switch links
and reuse existing images and detailed guides. This synchronization requirement
does not extend translation to the rest of docs.

When consolidating or deleting, first identify the replacement owner, unique
evidence, inbound references and test/tool dependencies. Check changed relative
paths/anchors, known callers and current-state consistency. Separate inherited broken links from newly
introduced defects; do not turn a bounded cleanup into a repository-wide rewrite.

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

After the selected Git delivery and actual verification, review the changed
documents and known affected entry summaries for stale current claims. Inspect
only relevant unchanged guides and linked owners. Compare delivery statements
with actual pushed authority and CI/deployment observations; Git delivery alone
does not prove business acceptance. Terms such as unmerged, unpushed, pending or
local status are useful search clues, not automatic defects.

This audit remains mandatory for affected current claims, with task-relevant
scope instead of a fixed seven-file reading list. Search authorizes no fuzzy,
regex or bulk replacement; the Windows exact-edit protocol still applies.

The audit must classify its hits, compare current public wording with the final
GitHub pushed state, confirm that no merged and pushed capability is still
presented as pending, preserve legitimate historical or time-scoped wording,
and state the result in the final report. It is a closure gate, not a blanket
documentation-update requirement; unaffected files remain unchanged.

If the final audit finds current public or reviewer wording that contradicts the
final pushed authority:

- do not report complete closure or dismiss the contradiction as immaterial;
- correct affected documents within existing authorization; ask only if the
  necessary change would materially expand it;
- preserve successful commits, merges and pushes; and
- report partial completion accurately until the contradiction is resolved.

Use this standard report sentence: `Git delivery succeeded, but public authority
documentation remains unsynchronized.` If the approved primary implementation
scope already includes an affected public document, use stable wording there
before its implementation commit; do not knowingly leave transient wording for
a later status commit to repair.

There is no default two-file post-push correction. Update a fact at its owning
topic and link it from current entries when needed. Unaffected public documents
and the ledger do not need edits merely because a push completed.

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
