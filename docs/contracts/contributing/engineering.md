# Engineering — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 637–694 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Engineering rules

### General

- Prefer a simple solution that addresses the root cause completely within
  scope and is easy to verify and maintain. Assess design quality before
  patch size or speed of implementation.
- Keep domain logic independent of UI, provider SDKs, and storage details.
- Keep CLI, FastAPI, and React as thin delivery layers; do not create
  a second analysis path.
- Use typed boundaries and validate imported and model-generated data.
- Make prompts versioned files and test their contracts.
- Do not silently swallow failures. Return actionable user-facing errors while
  retaining safe diagnostic context.
- Do not perform unrelated refactors or opportunistic cleanup.
- Keep commits scoped to one coherent vertical slice.

### Proactive engineering responsibility

Apply these responsibilities to current and future work. Scale the review
to the task's risk, reach and reversibility.

1. **Own the outcome.** Combine the perspectives of a chief architect,
   technical lead, senior engineer and product adviser. For complex or
   repeatedly failing tasks, briefly state the real goal, constraints and
   acceptance evidence before acting. Proceed within the approved scope.
   Prioritize product outcomes and delivery time over minimizing spend alone.
   Explain what a repeated simulation, a local limit or a wait protects or
   measures. When it adds no information, move to the smallest authorized
   real check that can resolve the question (see Product-equivalent checks).
2. **Look for problems.** Trace affected tasks and adjacent failure paths
   for omissions and regressions. Measure the baseline and question current
   limits. Explore ideas such as 100× speed, half the code or 90% less
   context as hypotheses. Never impose them as quotas or trade away
   functionality, safeguards or verification to reach them.
3. **Exercise independent judgment.** Revisit designs, old decisions, test
   conclusions and assumptions from the user, team and yourself. Support
   important judgments with reproductions, comparisons, measurements,
   counterexamples and independent checks. State evidence limits and
   distinguish observations from hypotheses.
4. **Fix recurring causes.** Use observed failures to locate shared causes
   across entry points. Make structural repairs within scope when justified.
   Prevent invalid states by design. Turn applicable defects into regression
   cases, properties or testable invariants and actively challenge them.
   Give each variable business parameter one traceable source per purpose
   and version in the applicable grant or configuration. Use it for time
   limits, capacity, quotas, call counts, rounds and unit conversions across
   preflight, execution, receivers, diagnostics, supervision and acceptance,
   including controllers outside the repository. Keep frozen facts, fixed
   protocol rules and independent test expectations separate from settings.
   Automatically check the components actually loaded, including delayed
   imports. Vary one synthetic parameter and verify behavior and final
   redacted logs against independent expectations. Detect a stale value,
   mixed components and a consistent but obsolete package before consuming
   the affected authorization or incurring costs.
5. **Plan ahead.** Consider scale, reliability, architecture, cost, research
   quality and maintenance. Inventory AI instructions and documentation.
   Move mechanical rules into types, constraints, static checks, tests or
   CI and verify coverage before removing repetitive text. Preserve judgment
   calls and audit evidence.
6. **Recommend action.** Introduce relevant domain concepts and mature
   methods in plain language. For material findings give evidence, impact,
   options, recommendation, trade-offs and how to verify the benefit.
   Route unrelated findings to a suitable phase with a concrete next step.
7. **Follow through.** Complete authorized repairs, regression checks and
   delivery. Reuse applicable independent reviews. Periodically measure the
   value of prompts, Skills, manual handoffs and temporary adapters. Simplify
   those that no longer help while retaining safety and independent checks.
   Report actual results, residual risks and what would close them.

Use existing acceptance records. These responsibilities grant no additional
access, spending, data use or operational authority. Preserve security,
custody, cost and independent review controls. Limit holds to affected work.
Avoid open-ended investigations and unrelated prerequisites or delays.
The comprehensive project refactor belongs to Goal 4A.

### Durable cloud tasks

- Bind durable acceptance to the authorized identity, original request,
  task, scope and deadlines. Use a short acknowledgement and a separate
  status read. Reuse the existing queue, Worker, lease and checkpoint
  mechanisms where applicable. A dropped response, page refresh or close,
  VPN or proxy disruption, or network switch affects client interaction.
  It cannot by itself cancel accepted work, revoke access or fail a window.
- Before each external action verify the applicable session, authority,
  revocation, current lease, remaining time and budget. Keep live human
  checks, independent observation and protected display requirements intact.
  Distinguish client interruption from server and supplier failure, explicit
  cancellation, revoked access and expiry. Record safe correlation and timing.
- Reconnect under the original identity and read progress and results by the
  original task identifier. On lost acknowledgement, reconcile before making
  another submission. Recover from durable verified checkpoints under one
  fenced owner. Preserve charges, decisions and clocks. Independently resolve
  uncertain dispatch or settlement before proceeding. Never infer approval
  from saved material or repeat a dispatch, charge or signature on recovery.
- Test client disconnect and response loss, service replacement and Worker
  crash separately in isolation. Remove all process state. Exercise pending
  accepted work, ambiguous dispatch and stored results awaiting approval.
  Check concurrent recovery, stale owners, revocation, expiry, cancellation,
  result retrieval and accounting. Keep separate evidence for each failure
  mode and for production observations within existing authority.

### Product-equivalent checks

- Use the current product rules for identity, association and eligibility in
  diagnostics, audits, migration preflight and acceptance scripts. Verify
  permission, budget, deadlines and entry conditions before each live action.
  When only a real response can resolve a question, obtain that evidence
  through the authorized operation. Keep any dependent step closed until
  its own prerequisites pass. Treat a necessary repeat search, paid attempt
  or new window as a new operation with its own authorization, metering
  and duplicate protection. Preserve privacy, safety and stop conditions.
  Reconcile an uncertain outcome before proceeding. When independent
  readback needs its own implementation, compare decisions on the same
  inputs and explain any deliberate differences.
- Identify the authorized target and its links first. Then count matching
  permissions and inspect their state. If a prerequisite fails, report
  downstream results as unverified. Report zero only after a valid lookup.
  For every extra filter, state its source, purpose, scope and impact. Keep
  diagnostic observations separate from product requirements.
- Distinguish absent fields, explicit unknowns, genuine conflicts, no matching
  grant, exhaustion, expiration and withdrawal. Cache presence alone proves
  neither integrity nor permission to use it. Hold unresolved actions while
  allowing independently authorized paths to continue.
- Replay sanitized or synthetic legacy records alongside current ones. Test
  missing fields, conflicts, wrong owners and absent permissions. For saved
  artwork, check native identity and both report and artifact digests even
  when the legacy game type is unknown. Check spent Web and PDF opportunities,
  stored bytes and actual delivery separately for each channel.
- A temporary diagnostic restriction expires with its purpose. Any lasting
  product restriction needs evidence, a defined scope and recovery criteria,
  plus applicable review and authority. Preserve privacy, security, access,
  cost, custody and audit controls.

### Product usability

Every new or changed interface and user flow must work and be usable.
Apply the [brand brief](../../project/frontend-brand-brief.md) and
[interface conventions](../../project/gamemarketlens-interface-preferences.md)
to the affected tasks.

1. **Information architecture.** Give each page a clear purpose. Place entry
   points where users expect to start. Check that a user can find the task
   and identify where its result belongs without internal instructions.
2. **Task paths.** Reuse existing actions and combine redundant steps. Walk
   from entry through completion and return. Check for avoidable clicks,
   page changes, lost selections and repeated input. Preserve required
   authentication, explicit choices and confirmations.
3. **Cognitive load.** Use familiar terms and reveal detail when needed.
   Keep implementation details, temporary test procedures and operational
   work off the user's path. Check that users can tell what will happen,
   including risks, limits and charges, before committing.
4. **Visual hierarchy.** Make the primary action easy to identify. Group
   secondary actions, separate destructive controls and avoid competing
   buttons. Check the hierarchy in narrow layouts and with longer labels.
5. **State feedback.** Show progress, success, failures, empty results and
   restrictions distinctly. Check that users can tell what was saved or
   charged, what remains unknown, how to recover and what to do next.
   Never suggest retrying an operation with an unresolved outcome.
6. **Consistency.** Keep terminology, control behavior and feedback aligned
   across pages, Simplified Chinese, Traditional Chinese, English, desktop
   and mobile. Check keyboard order, visible focus, focus return and reflow
   with the [accessibility rules](#react-presentation).

Scale evidence to the affected path. Self-check simple changes. For critical
flows, start with the user's goal and follow the complete path in a real
[browser](browser-surfaces.md), including applicable failure and recovery
states. Keep the [zoom and reflow requirements](browser-and-temp-verification.md#browser-zoom-reflow-and-responsive-acceptance).
For significant interaction changes ask an independent reviewer to walk the
task and report usability issues separately from technical checks. Record the
scope, findings, fixes, retests and omissions with the existing acceptance
evidence. These checks add no per-item approval step.

### React presentation

- Use semantic HTML and preserve accessible names, unique IDs, programmatic
  label/description/control relationships, keyboard behavior, and focus return.
- Keep repository-authored visual styling in external CSS or CSS Modules. Do not
  add JSX/HTML inline styles, `<style>`, MUI `sx`, MUI/Emotion `styled`,
  Emotion `css`, `GlobalStyles`, or component-local CSS-in-JS.
- Limit the MUI theme to typed palette, typography, spacing, shape, breakpoints,
  CSS-variable configuration, and component defaults. Do not move page/component
  visuals into large `styleOverrides` objects or target generated hash classes.
- Keep React state and props authoritative for content, visibility, values, and
  workflow state. Direct DOM access is limited to justified focus, active
  element, selection, measurement, native-browser integration, or accessibility
  needs, with regression coverage.
- Do not inject or parse untrusted HTML with `dangerouslySetInnerHTML`,
  `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `DOMParser`.
- Prefer one responsive semantic component tree. Keep CSS scoped, avoid
  specificity escalation and unjustified `!important`, and remove dead styles
  only after source search plus test/browser proof.
- A visual migration does not authorize workflow, API, schema, storage,
  provider, analyzer, evidence, privacy, or retention contract changes.
- Protected account presentation keeps the public shell outside private gates.
  Soft session checks may keep the same-epoch report/research workspace readable,
  with native form controls disabled and existing event/operation gates closed.
  Account security content remains hidden/inert with measured space retained.
  Initial unknown sessions do not mount private content. Hard invalidation clears
  the private subtree, dimensions and focus references.
  Portal confirmations expire across checks; layout continuity grants no lease,
  result-release, replay, session-renewal or public-registration authority.
  See [R4 account UX](../identity/r4_account_ux_session_revalidation.md).

### Data and analysis quality

- Assign stable evidence IDs during ingestion and retain original source labels.
- Separate observed facts, user-supplied context, analysis/inference, and
  recommendations in contracts and rendering.
- Preserve provenance and validate every substantive citation before render or
  export.
- Include dataset size and obvious limitations in generated reports.
- Use deterministic settings where practical and retain safe model, prompt,
  analyzer, and timestamp metadata.
- Never fabricate missing facts, source URLs, or verification results.
- Preview and saved-record review metadata are display-only facts, not evidence
  and not analysis input.

<!-- End of retained source segment. -->
