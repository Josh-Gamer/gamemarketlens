# Engineering — Complete Segment

Normative contributor rules, relocated without removing conditions or exceptions. MUST READ when the root AGENTS task-domain table applies. Source: AGENTS.md lines 637–694 at `59c3ae5e5e6b532471ec951025f677d2f2bf13e7`.

## Engineering rules

### General

- Prefer the smallest implementation that satisfies the approved slice.
- Keep domain logic independent of UI, provider SDKs, and storage details.
- Keep CLI, FastAPI, and React as thin delivery layers; do not create
  a second analysis path.
- Use typed boundaries and validate imported and model-generated data.
- Make prompts versioned files and test their contracts.
- Do not silently swallow failures. Return actionable user-facing errors while
  retaining safe diagnostic context.
- Do not perform unrelated refactors or opportunistic cleanup.
- Keep commits scoped to one coherent vertical slice.

### Product-equivalent checks

- Use the current product rules for identity, association and eligibility in
  diagnostics, audits, migration preflight and acceptance scripts. Never invoke
  live business operations to check eligibility. When independent readback
  needs its own implementation, compare decisions on the same inputs and
  explain any deliberate differences.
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
