# Product Scope — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 556–636 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

### Productization operating principles

When web review has already approved source/public evidence, scope and
parameters, Codex implements the approved slice, performs necessary local checks,
delivers through its authorized Git path, and confirms execution-only local/cloud
facts. Briefly identify actual owners, the material manifest and verification
owners, then execute. Do not insert another read-only proposal and approval loop.
Ask for author help only for concrete scope, permission, environment, budget,
external-change or required private-input/browser blockers. Existing approvals
continue to authorize their exact actions; normal implementation records this
division without a separate maintenance phase.

The project may continue toward a usable product through small, approved,
verifiable runtime slices. Approval gates prevent scope creep; they are not a
default preference for docs-only work.

Recommendations should include at least one plausible runtime candidate unless
the user explicitly asks for docs-only discussion. Reserve docs-only slices for
blocking uncertainty such as compliance, public schema/export semantics,
retention/privacy, or unclear architecture ownership.

Risk framing:

- Low risk: UI/CLI usability, import experience, local persistence UX, and
  template/error/report review improvements.
- Medium risk: load/relink/rerun, generated snapshot retention, and assisted
  manual workbench helpers.
- High risk: source connectors, URL fetching, crawlers, backend/API expansion,
  source freshness, API keys, schema/report/provider/analyzer changes, auth,
  deployment, and production infrastructure.

High-risk work may be discussed for user judgment but must not be hidden inside
a smaller slice. Real product usability is preferred over portfolio polish
unless the user explicitly selects reviewer/interview polish.

### Capability-status vocabulary

Use these four status categories in stable governance and current roadmap
language:

The detailed phase and capability context is preserved in
[PROJECT_PHASE_CONTEXT.md](../../../PROJECT_PHASE_CONTEXT.md#detailed-capability-status-context).
Apply the current authority hierarchy and task scope when using those checkpoints.

- **Current stable boundary** means an implemented default or contract that
  requires an explicit contract slice to change. Its detailed checkpoint
  examples and applicable constraints are retained in
  [PROJECT_PHASE_CONTEXT.md](../../../PROJECT_PHASE_CONTEXT.md#detailed-current-stable-boundary-checkpoint).

- **Deferred but eligible** means unimplemented today but eligible for a future
  bounded implementation when it addresses a concrete user problem, completes
  necessary planning, and receives explicit approval. Examples include broader,
  persistent, or cross-workspace sorting/search, candidate persistence, project
  editing, durable general run history, general generated or full report
  snapshots, decision logs, report comparison, replay, PDF, and visualization.
- **Deep-water / planning-required** means not prohibited, but too risky to
  implement without dedicated planning and explicit approval. Examples include
  source connectors, live search, crawling/scraping, automatic evidence
  extraction, production API, auth/deployment, multi-user behavior, provider or
  analyzer expansion, accepted-evidence expansion, and schema migration.
- **Rejected or permanent constraint** is reserved for a user decision not to
  build a capability or for a capability that clearly conflicts with the
  product's fundamental position. Do not infer this status from omission or a
  current scope boundary.

`Current non-goals` means outside the current baseline or current approved
slice. Unless an item is explicitly marked rejected or a permanent constraint,
it remains eligible after a concrete user problem, required planning, and
separate approval.

## Stable scope boundaries

The detailed runtime and legacy scope contracts are preserved in
[PROJECT_PHASE_CONTEXT.md](../../../PROJECT_PHASE_CONTEXT.md#stable-scope-boundaries).
Consult the affected contracts before changing a source, provider, report,
persistence, import, browser handoff or legacy surface. Their constraints remain
binding within the current phase hierarchy; historical inventory counts do not
supersede G17AK or later explicitly approved BFF composition.

Current phase and approval details belong in `PROJECT_HANDOFF.md`, not here.

<!-- End of retained source segment. -->
