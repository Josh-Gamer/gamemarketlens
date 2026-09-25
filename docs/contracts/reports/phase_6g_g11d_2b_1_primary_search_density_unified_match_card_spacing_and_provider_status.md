# Phase 6G-G11D.2B.1 — Primary Search Density, Unified-Match Card Spacing, and Provider-Status Alignment Hardening

## Classification and starting authority

This approved slice is frontend-only bounded presentation hardening: CSS-led, with zero backend production, API operation/capability, request, state, workflow, schema, source, provider, model, storage, history, dependency, lockfile, or Vite-configuration change. It starts from pushed `main` commit `80b550d165a5e49b508e724c0f484a861b65d88b` (`docs: record Phase 6G-G10B.1.5 push status`), tree `582d74c2a98de78bc42416aa31738aaf9bb22cad`, with sole parent `6a34c65ff92179e0e90a777ebeaeb33097fcdefa`.

The delivery path is the approved direct fast-forward path through local-only branch `codex/phase-6g-g11d-2b-1-primary-search-density-hardening`, followed by the separately bounded compact status correction. No pull request, remote feature branch, merge commit, force push, tag, GitHub Release, or repository-metadata action belongs to this slice.

Runtime inventory remains exactly 26 FastAPI method/path operations and 26 health capabilities. The fixed `v0.9-provider-neutral-game-research` annotated tag object `3146118e5184a0ed50e0f26ab17e54443a47faa1`, peeled target `6f0f503a7367d5b3b5ccaf8d12fa8e583872c005`, and latest published asset-free GitHub Release `370723421` remain unchanged.

## Approved visual problems and root causes

The original approval covered three Chrome 100% presentation problems:

1. The Search form's two-column grid stretched the compact language column to the height of its long helper while retaining inherited top margins on direct disclosures and actions. That produced a large empty band below the game-name control and detached the action row from the field group.
2. Unified-match cards relied on a mixture of browser/default child margins and local component margins. The title/badge/action group, explanations, capabilities, and retained-record disclosure therefore did not share one explicit vertical-rhythm authority; long Select labels could also compete with the title region.
3. Provider-status rows shared a generic definition-list rule instead of owning a provider label column plus a chip/message content grid. The small provider label line box, chip, and optional message did not form one stable visual first line.

During real-Chrome acceptance the user explicitly approved one additional issue inside the same bounded presentation slice: the shared header action cluster was visually awkward at 200% when closed, while an open `Backend details` disclosure at 100% made its tall right column bottom-align against the lead and left a large blank header area. This approval added only the existing shared header CSS owner; it did not add content, semantics, state, or workflow.

## Implemented CSS ownership

`frontend/src/GameMatchTechnicalPreviewWorkspace.module.css` now:

- top-aligns the primary fields, gives the language field a readable bounded width, and removes inherited top margins only from direct Search-form actions and disclosures;
- gives Provider status its own fixed label column and chip/message grid, with a 24 px centered label line box on wide layouts and the existing narrow stacking behavior;
- gives every unified-match card an explicit 16 px child rhythm, removes the retained-record double margin, suppresses only an empty explanation list, and bounds the long Select action to 28 rem on wide layouts while retaining the narrow full-width rule.

`frontend/src/styles/app-shell.module.css` now gives the existing header a state-aware single-column layout while `Backend details` is open. The action cluster and detail panel use the full header width; alignment remains end-oriented on wide screens and start-oriented at the existing constrained breakpoint. The constrained closed header also uses one coherent action column. No TSX wrapper, DOM measurement, JavaScript viewport branch, new breakpoint, inline style, `sx`, `styled()`, generated MUI selector, `display: contents`, or `!important` was required.

Visible wording, DOM order, headings, labels, helper text, button text/order, `dl`/`dt`/`dd`, `details`/`summary`, `role="status"`, `aria-live="polite"`, provider and match ordering, eligibility, capability truth, request ownership, selection, report dispatch, URL, and volatile browser-state behavior are unchanged.

## Browser, responsive, focus, and request evidence

The final synthetic loopback tree passed the exact 320, 390, 640, 768, 1024, 1280, and 1440 CSS-pixel matrix for selectable two-source, non-selectable ambiguity, and one-provider-partial results. At every width there was zero root overflow, zero duplicate ID, no critical clipping, stable 16 px match-card gaps, contained long titles/messages/actions, and a usable retained-provider disclosure. Provider labels stack above status content at 640 px and below; at 768 px and above their 24 px line boxes share the status-chip first-line top. The header was separately exercised closed and open at all seven widths with the lead before the action/detail column and the panel contained horizontally.

The request ledger remained health-only on mount; editing the name/language fields and opening presentation disclosures sent no request. One explicit Search sent exactly one aggregate `POST /api/game-identities/matches/resolve` with `{"game_name":"Strong Match","language":"en"}`. React emitted no provider-specific identity POST. Disclosure, selection, and clearing sent no request. Pending cancellation retained the prior result and returned focus to Search; all-provider failure remained bounded and safe.

The user visibly established real Chrome page zoom at exactly 100% and later exactly 200%. At 100%, browser evidence was DPR 1.25 and a 1536 CSS-pixel viewport: the closed header was 161.2 px high, the open header 504 px, the 1392 px detail region was contained, and Provider labels/chips shared exact 24 px first-line boxes. At 200%, browser evidence was DPR 2.5, 768 CSS pixels, and a screen/CSS ratio of 2: fields stacked in logical order, the closed header was 334 px, the open header 668.8 px, the 728.4 px detail region was contained, and there was no horizontal overflow. Keyboard Enter opened the native detail disclosure and retained a visible `:focus-visible` outline. Selection focused `Selected game identity`; Clear returned focus to `Search games`. The final console had no error or warning. URL, local storage, session storage, and IndexedDB remained unchanged and empty.

## Verification and bundle preservation

The final frontend tree passed TypeScript typecheck; 39 focused owner/App tests; the canonical default-parallel full Vitest run at 52 files and 858 tests; and a 636-module production build. The interrupted full run against an obsolete intermediate tree is excluded and is not represented as passed.

Programmatic in-memory bundle inspection measured the exact baseline and candidate:

| Metric | Baseline | Candidate |
|---|---:|---:|
| Unique Rollup modules | 398 | 398 |
| Initial static-closure modules | 326 | 326 |
| Dynamic-import edges | 12 | 12 |
| Eager entry raw | 611398 B | 611398 B |
| Eager entry gzip | 181016 B | 181030 B |
| Total JS raw | 930769 B | 930769 B |
| Total JS gzip | 269338 B | 269365 B |
| Total CSS raw | 65926 B | 67868 B |
| Total CSS gzip | 13751 B | 13992 B |

Saved work, Recent reports, Project Records, Advanced tools, and other secondary entries remain lazy, with zero secondary entry leakage into the primary closure and exactly one visible unsuppressed existing primary/vendor greater-than-500-kB advisory. No new dynamic-import edge or greater-than-500-kB chunk exists.

Backend production remained byte-identical while Ruff format/lint, strict mypy, 131 focused tests, clean and exact seven-variable-hostile full pytest at 1961/1961, and clean/hostile canonical CLI verification passed. WebExtension production/config/manifest remained byte-identical while typecheck, 12-file/69-test Vitest, production build, acceptance build, and reproduced production tree checks passed.

## Screenshot and privacy

`docs/assets/current/react-provider-neutral-research-route.png` was refreshed from the final production frontend tree at visible Chrome 100% against the injected synthetic loopback backend. It is 1765 × 1500, 261950 bytes, SHA-256 `1fbdfff47bfa921e0253f8da748bb050c0dfa863339c4ee320a0a73d3b0b339b`, and contains only `IHDR`, `IDAT`, and `IEND` PNG chunks. It contains no local path, credential, account/session state, real game/provider response, raw review/model output, or private data.

The other current screenshots remain byte-identical: `react-profile-and-steam-result-families.png` is `eab84e7cb48ba8cc620642ceff2300daa43b7a3e37c98130593037ce427d3ff4`, and `react-structured-review-decision-workflow.png` is `a01740a07609cf1d2f5d9d8f61fef226605975d30e5808fec2196fd88d24d34b`.

## Environment, non-goals, and omitted gates

Automatic Codex Environment Setup owned the verified worktree-local Python and Node dependencies. No dependency installation, Environment change, persistent proxy/configuration change, live provider/model request, credential, `.env`, Cookie, browser account, or private artifact was used. The prior task-owned external cache root was exactly identified and already absent. All new test, browser, and screenshot artifacts are confined to one GUID-scoped repository-external task root and must be deleted after final reconciliation.

This slice adds no G12.4/G12.5 work, source expansion, new field/filter/sort, translation, persistence, telemetry, deployment, authentication, Docker, multi-user support, tag, or Release. Native Windows Save As and live-provider acceptance remain `OMITTED — NOT PASSED`; downloads and providers were not changed by this presentation-only slice.

Exact material and final pushed-main identities are recorded only in the compact post-push correction to `PROJECT_HANDOFF.md` and `docs/history/milestone_history.md`.
