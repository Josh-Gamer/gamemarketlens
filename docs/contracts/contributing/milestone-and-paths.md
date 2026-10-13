# Milestone And Paths — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 526–555 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

### Milestone numbering convention

- When creating a material milestone, pair its phase number with a descriptive
  name. This numbering convention does not require a new milestone, ledger row
  or document for each edit; [documentation maintenance](documentation-review.md)
  owns those criteria under the October 13, 2026 approved amendment.
- Use the next integer C-number for a new primary user-facing capability, such
  as C12, C13, or C14.
- Use a letter suffix for tightly related backend, frontend, or continuity
  deliveries in one capability family, such as C10A/C10B or C11A/C11B/C11C.
- Use `.1` only for hardening, contract correction, or regression closure that
  adds no new primary user story.
- A number does not grant approval; only an explicitly authorized slice may be
  implemented.
- Historical aliases may be normalized in documentation but must not rewrite
  Git history, commit messages, tags, or GitHub Releases.
- Always pair the number with its descriptive name rather than using a bare
  number as the milestone name.
- Do not describe an unapproved future number as an implemented capability.

### Phase-authority filename portability

Starting after G17A.1, every newly created phase-authority Markdown file under
`docs/` must use an ASCII repository-relative path of at most 120 characters
and an ASCII final filename component of at most 100 characters. Keep the full
descriptive English title in the Markdown H1; use a compact phase-and-subject
slug for the ASCII filename. A longer new path requires a separately approved
portability review.

This rule is prospective only. It does not claim that every historical path
already satisfies these limits, does not automatically authorize renaming any
historical authority, and is not a universal operating-system guarantee.

<!-- End of retained source segment. -->
