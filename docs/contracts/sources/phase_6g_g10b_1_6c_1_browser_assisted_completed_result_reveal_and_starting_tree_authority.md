# Phase 6G-G10B.1.6C.1 — Browser-Assisted Completed-Result Reveal and Starting-Tree Authority Correction

Status: Approved bounded implementation slice.

## Classification

This slice is frontend-led focus-and-scroll continuity hardening plus one exact repository-authority correction. It changes no backend production behavior, API operation, health capability, source, provider, model, report contract, history contract, schema, WebExtension production behavior, dependency, lockfile, Environment configuration, or frontend CSS.

## Starting authority

The implementation starts from pushed `main` commit `774cd6f6679cae35d5fa803e82a28a7f224e9305` (`docs: record Phase 6G-G10B.1.6C push status`), tree `504d6f3f47309d2833414d85632c749b551ac61c`, with sole parent `9b1361e3e275ccb231a7407e0d7c24dcbca8cf61`.

The parent material commit has sole parent `c3512c2a85c7870baa1eca784597b4bf5a401c3c`. Native Git proves that starting commit has tree `99aacd86cb596ab2f85a2abeadaf4addf49c872d`; the previously recorded `99aacd86b9258da49f58f676eb591d7771d6f695` value is erroneous and is not an alias or abbreviation.

## Sanitized visual defect

After a successful browser-assisted player-feedback report, the report DOM and warning cards are present and the result heading receives keyboard focus. The current completion path relies on implicit browser focus scrolling, however, so at the bounded `921 × 608` viewport the result eyebrow and wrapped title can remain at the lower viewport edge instead of being completely revealed. Browser or DevTools resize controls are not application UI and are outside this correction.

No screenshot, real review text, real response, provider-derived identifier, report identifier, locator, or model input or output is repository evidence for this slice.

## Root cause

The browser-submit success path waits for the newly rendered result and then focuses the result `h2` without an explicit result reveal target. The browser therefore performs only its minimum implicit focus scroll. By contrast, the accepted-page pending path and existing report navigation already scroll an owned target with `behavior: "auto"` and `block: "start"`, then focus with `preventScroll: true`.

## Completed-result reveal contract

One private workspace helper owns successful direct and browser-assisted player-feedback completion:

1. preserve the existing render-wait sequencing;
2. resolve the stable `${idPrefix}-result-surface` target;
3. resolve the existing `${idPrefix}-result-heading` focus target;
4. reject a missing, detached, or `[hidden]` target;
5. call `scrollIntoView({ behavior: "auto", block: "start" })` once on the result surface;
6. call `focus({ preventScroll: true })` once on the result `h2`.

The main research route supplies the presenter-owned `primary-game-research-report` prefix; the standalone workspace retains `automatic-report-workspace`. Parent completion callbacks do not perform a second focus or scroll.

The helper adds no delay, timer, polling, observer, smooth animation, browser sniffing, or viewport-specific branch. Later warning, history-status, tab, or unrelated state updates do not repeat the reveal.

## Pending and failure preservation

The accepted-page pending state continues to scroll the handoff heading to the start and focus it with `preventScroll: true`. Genuine handoff failure and downstream report failure continue to focus the handoff/report status heading. Neither failure path reveals or focuses a stale prior result as a new success. Compatible prior result tabs and inspector state remain reviewable.

## Warning continuity

Synthetic success coverage includes ordered `steam_review_item_contract_omission` and `review_fact_trust_filtering` warnings. The completed-result reveal does not remove, reorder, rewrite, or duplicate those warnings; alter completed report data; or issue another request. History-owned warnings remain governed by the existing current-response contract.

## Responsive and accessibility acceptance

Acceptance covers widths `320`, `390`, `640`, `768`, `921`, `1024`, `1280`, and `1440`, plus the exact `921 × 608` CSS viewport in visible Chrome at `100%` and `200%` browser zoom. At each gate the full focused heading and eyebrow remain visible, the title wraps lawfully, focus indication remains available, and root `clientWidth` equals `scrollWidth`.

The acceptance ledger also proves no reveal-owned network request, URL mutation, history mutation, local-storage mutation, session-storage mutation, or IndexedDB mutation. Existing Report, Evidence, Markdown, and JSON tabs; twelve-section navigation; top-finding round trips; evidence inspector focus return; and download actions remain unchanged.

## Synthetic browser acceptance

The loopback acceptance app uses injected fake identity, product-page, review, and report services. Steam AppID `1145367` is reserved in that harness for the successful two-warning browser-assisted path; it exercises one item-local synthetic review omission and deterministic trust filtering. This harness correction is test-only and grants no live-provider permission.

The controlled direct `source_age_gate_required` response remains the eligibility boundary. The final browser submit continues through the existing operation and succeeds without changing backend production code.

## Repository-authority correction

The material commit does not modify `PROJECT_HANDOFF.md`. After the first pushed material commit is reconciled, the compact status correction replaces exactly one occurrence:

```text
99aacd86b9258da49f58f676eb591d7771d6f695
→
99aacd86cb596ab2f85a2abeadaf4addf49c872d
```

The correction is limited to the G10B.1.6C starting-authority record in `PROJECT_HANDOFF.md`; milestone history records delivery status without duplicating the erroneous value.

## Privacy and preservation

All browser fixtures are newly authored and synthetic. Task screenshots, traces, caches, and network ledgers remain outside the repository and are deleted with the task root. Backend production, frontend CSS, packages and lockfiles, Environment files, WebExtension production/config/manifest files, and checked-in screenshots remain byte-identical.

The slice preserves 26 FastAPI operations, 26 health capabilities, public report schemas, review sampling and trust thresholds, G10B.1.5, G10B.1.6A/B.1/C, G12.4A metadata and lineage v2, automatic-report history, Project Records, Maintenance.10B lazy boundaries, and fixed v0.9 tag authority.

## Verification contract

Mandatory verification includes focused workspace and browser-handoff tests, all AutomaticResearchReport owner tests, TypeScript typecheck, canonical default-parallel full Vitest, production build, bundle/lazy-owner checks, backend formatting/lint/mypy and focused/full/hostile offline suites, clean and hostile canonical CLI, WebExtension typecheck/tests/build/offline build, static inventory/privacy checks, responsive geometry, and visible Chrome acceptance at both required zoom levels.

Native Windows Save As and live-provider execution are omitted and are not passed gates.

## Delivery

Delivery uses one local-only feature branch, one material commit, a direct fast-forward of local `main`, the first push of `main`, one compact status-correction commit, the second push of `main`, and final native/direct/GitHub reconciliation. It creates no pull request, remote feature branch, merge commit, force push, tag, Release, asset, or repository metadata change.

## Non-goals

This slice does not implement Steam source changes, additional mismatch handling, new warning or public field, API expansion, history configuration, regeneration, G12.4B, G12.5, retry, CSS layout workarounds, routing or storage state, WebExtension changes, dependencies, Docker, deployment, authentication, or multi-user support.
