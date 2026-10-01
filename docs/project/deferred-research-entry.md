# Deferred research entry

Role: implementation evidence for backlog item16. Observation: 2026-10-01.
Base: b6ff95c3368c508a0ec831c14a2641326d17539d.

## Behavior and limits

Overview, Methodology, Account and Login initially load public/application code.
The research workspace and shared report-capacity/workflow module load on the
first private route; saved history retains its separate entry. Once visited,
research remains mounted but hidden on other routes, preserving its draft,
selection and current report. Existing hard account-epoch boundaries still reset
private state. Lazy failure focuses a readable message with a keyboard-accessible
return path; its three-language copy no longer claims research always loaded.

No validator, source permission, evidence, generation, API or account contract is
removed or relaxed. No dependency, worker, retry or chunk warning threshold changed.
This reduces the initial bundle; it is not a measured production latency claim.

## Verification

The protected production build and typecheck passed. Baseline main JS measured
1174.12 kB / gzip351.10 kB; final protected entry is946.97 / gzip295.21,
about19.3% raw and15.9% compressed reduction. Initial CSS fell from162.99 to129.90 kB.
Deferred entries are Research76.71, Capacity1.25, shared workflow28.91,
joint reader122.15 and saved history43.64 kB. The existing >500 kB warning remains.

Focused App lazy/default/report-only/routes/library/error-boundary tests passed
12 cases in five files after the changes; the corrected new test independently
passed once after its type fix. Protected StrictMode owned deep links, explicit
library management, hard invalidation and real report/draft preservation are covered.
Complete frontend and backend suites are NOT RERUN locally — material CI owns them.

Chrome tested the same production source with the explicit local profile against
a loopback-only synthetic server (ports16250 and62794). Raw responses were200,
exact URLs/no redirects, HTML UTF-8, bounded Content-Length, no disposition and
no-store. No production session, provider/model or database was used by this fixture.
Protected browser startup requires HTTPS; protected admission is covered by the
focused account route tests, not claimed from this local-profile browser fixture.

Server request observation showed only initial JS and health on Overview.
Research/Capacity/shared workflow/joint-reader modules arrived only on entering
Research; saved history arrived on Library. Synthetic input survived Methodology
and Library navigation; keyboard navigation focused the research/library headings.
Chrome console was clean in the normal case. The separate503 research-chunk fixture
focused its error heading and Enter returned successfully to Library without
generating. Its expected chunk-load errors are deliberate, not a clean-console claim.

Actual inner widths320,390,640 CSS px had document scroll width equal to client
width, with visible controls and keyboard focus. Existing loopback page scaling meant
an initial physical320 override measured183 CSS px; it was calibrated to the required
actual widths without changing page zoom. The too-narrow preliminary observation
is not a320 pass. Temporary viewport override was reset. Real Chrome200% was not
independently verified; no global font/scaling/breakpoint/sticky/dialog change
triggers that conditional gate. No native upload/download/PDF change is involved.

## Failures and review

The first focused run passed9/failed3: two tests queried search controls synchronously
after health, before the new lazy component resolved; they now await those actual
controls. The initial owned deep-link announcement wait also failed; the complete
unchanged route test passed in the subsequent affected run, retaining its3000 ms
budget and all assertions. This remains recorded, not erased or called a code fix.
The new test initially used unsupported Testing Library role-query exact options;
typecheck failed. Removing those redundant options preserved exact string-name
matching; typecheck/build and the affected test then passed. A PowerShell edit
assembly parse error made no write; a prematurely launched build repeated that
known type error, then the literal correction succeeded. No test retries or budgets
changed. One prospective old-span guard also rejected an edit before writing.
The editable-install preflight first named the wrong distribution; the actual
pyproject distribution passed exact worktree authority without environment repair.

AGENTS, handoff, README, architecture, positioning, walkthrough and maintained
legacy sample were reviewed. Their stable public descriptions need no change.
No raw provider bodies, credentials or private report content are in this record.
Git/CI/deployment receipts belong to the rolling handoff and one compact ledger entry.
