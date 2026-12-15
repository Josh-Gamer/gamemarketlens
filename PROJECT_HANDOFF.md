# GameMarketLens — Current Handoff

## Read this first

Read [task rules](AGENTS.md) and current work. Use the [docs index](docs/README.md) by topic.

## Current work

### Acceptance by workstream

Keep the [adopted runtime](docs/project/runtime-baseline.md#code-deployment-and-observation-are-separate).
Study intake, execution and publication stay closed. Decide defaults separately.

- **IGDB (§6.1.12).** [SC128](docs/project/runtime-baseline.md#sc128-production-adoption) restored and verified.
  [R2-Q](docs/product/source-support.md#controlled-igdb-lookup) spent. Retain boot and connection failures.
  [SC129](docs/product/source-support.md#standing-discovery-authority) stopped before commit.
  Keep the [recovery evidence](docs/contracts/contributing/environment.md#migration-timing-and-interrupted-upgrades) and full item 17 unknown.
  Verify [each entry](docs/product/source-support.md#sc129-acceptance-by-entry), accounting,
  [custody](docs/project/evidence-grounded-strategic-research.md#single-lookup-custody) and admin health.
  Require independent review and authorization before new business. No repeat log sweeps.
- **Isolation (§6.1.11).** Preserve limited ordinary reports. Require complete
  [fixed inputs](docs/project/evidence-grounded-strategic-research.md#source-capabilities-and-fixed-pairs).
  Steam-only excludes historical IGDB. A2 retains it. Seven metadata pins matched. Recollection changes paid inputs.
  Review two of six nominees, rights, retention, price cutoff and shared evidence.
  Exclude expired plans and material. [Reconcile both charges once](docs/project/evidence-grounded-strategic-research.md#pricing-an-interrupted-study-with-settled-research).
- **PAIR-02 (§6.1.5–10).** Keep [five windows](https://github.com/Josh-Gamer/gamemarketlens/blob/c93245d486d89832503df1a8e592048e750f6181/PROJECT_HANDOFF.md#L30-L44) closed.
  Preserve restricted lineage and egress records. Two 503s, identity loss,
  unknown release and a 302 with unknown target preceded the fifth run.
  Keep the 21 contacts, six exhausted checks and [release evidence](docs/project/evidence-grounded-strategic-research.md#independent-release-eligibility).
  Four review strata, five projections and 16 successful contacts preceded item 17.
  Retain the full cycle, two answers, three ledgers and verified shutdown. No profile.
  Distinguish [findings](docs/project/evidence-grounded-strategic-research.md#reviewing-an-unobserved-app-grant)
  from [risk acceptance](docs/project/evidence-grounded-strategic-research.md#independent-risk-acceptance).
  Prior retry counts were superseded. No probing, substitution or replay.
- **Evidence.** Keep [isolated results](docs/project/evidence-grounded-strategic-research.md#fixed-input-experiments-in-isolation)
  and [dynamic intake](docs/project/evidence-grounded-strategic-research.md#dynamic-sample-registration-and-closed-deployment)
  corrections. Apply the [candidate](docs/project/evidence-grounded-strategic-research.md#closed-candidate-and-predeclared-comparison).
  Historical inputs remain incomplete after 14 matches and a verified
  earlier partial English edition following timeout and interruption. Retain versions,
  digests and charges. No GETs remain. The replacement pair passed metadata checks.
  Neither has frozen inputs, both deliveries or [blind votes](docs/project/evidence-grounded-strategic-research.md#independent-review-rounds).
  Preserve the untouched second game. Apply the [freeze](docs/project/evidence-grounded-strategic-research.md#fresh-controls-and-common-inputs)
  and [rubric](docs/project/evidence-grounded-strategic-research.md#evaluation-rules-for-the-next-decision).
  No tuning or baseline rebuild. Separate first delivery, gaps, repairs, checks, votes and arbitration.
  Verify Web, Evidence and downloaded PDF per language. Preserve failures and costs.
- Use [Windows credential manager](docs/contracts/contributing/environment.md#local-windows-credentials)
  with reviewed plans. Keep receipts, mappings and access details outside Git.
  Check [deployment](docs/project/evidence-grounded-strategic-research.md#binding-a-study-to-a-deployment)
  before [account controls](docs/project/evidence-grounded-strategic-research.md#controlled-comparison-on-the-account-page)
  or [restricted reading](docs/project/evidence-grounded-strategic-research.md#reading-the-first-delivery).

### Goal 4 — Strategic Research Product Completion

Goal 3 keeps both arms, shared inputs, three languages, independent review
and at most three references per game. Stop until Goal 4 is authorized.
First refactor overlapping responsibilities across modules and remove redundant
code. Audit capacity by use across transport, parsing, storage, queues, grants
and cumulative budgets. Check for downstream truncation and duplicate metering.
Preserve old grants and versions. Track usable calls, actual cost, latency,
response sizes, peaks, P95/P99, overflows and alerts by use. Test equivalent
behavior, isolated faults, complex multilingual and multiplatform games, bundles,
exact limits and overflow. Track evidence use, languages and omissions.

| Future capacity, never a fill target | Current → Goal 4 |
| --- | --- |
| Candidates / comparisons / subjects incl. target | 20/5/6 → 50/12/13 across selection, profiles, histories, plans, metering and delivery |
| Games per response, configured separately | Joint 256 KiB, name search and language/play v2 512 KiB each → 1 MiB (1,048,576 bytes) each |
| Joint facts / claims | 64/64 → 128/128 |
| Facts by IGDB, Wikidata, Steam Store, Steam Reviews, OpenCritic, ITAD | 12/8/8/16/14/6 → 24/12/16/40/24/12 |
| Steam reviews, EN/ZH-CN × positive/negative | Keep 4 → 10 of ≤20 each, 16 → 40 total. Deduplicate, protect privacy, disclose sampling limits |
| IGDB list / synopsis / story | 12 → 24 per list, 2,000 → 4,000 characters per text |
| Steam descriptions / OpenCritic reviews | 4,000 → 8,000 characters combined, check component limits. 10 → 20 reviews |
| Steam Store / Reviews page / OpenCritic detail and review responses | 1 → 2 MiB / 512 KiB → 1 MiB / 256 KiB → 1 MiB each |
| Steam News / IGDB image metadata | Each 256 → 512 KiB |
| Steam News defaults / IGDB final search results | 5 → 10 each. Keep news and search working limits of 20 |

Keep cost, concurrency, provider rate, image file, Wikidata entity and model
output token limits unchanged.
Then expand research. With permission, reconcile identity, edition and platform
across sources. Deduplicate and document conflicts, exclusions and uncertainty.
Test 15–30 candidates and 6–12 comparisons per game for relevance, evidence
and diversity. Allow overlap among 3–5 rivals, 2–3 substitutes or adjacent
games, 2–3 pricing or business references and 1–2 counterexamples. Report gaps.
Use permitted price histories, player feedback and commercial evidence to distinguish similarity from market competition.

## Current state and next steps

Check latest user scope, native objective, assigned tree, unfinished changes,
material SHA, actual CI and deployment. Check inputs, authority, version,
environment, coverage and time before reuse. Never replay an unknown write.
Preserve failures and resolve pending outcomes independently.

- [Runtime](docs/project/runtime-baseline.md) and [Render runbook](docs/project/deployment-documentation-maintenance.md#independent-render-configuration--current) own
  platform facts and deployment. See [Custody](docs/project/custody.md) for retention and recovery,
  [Operations](docs/operations/README.md) and [cost recovery](docs/project/model-cost-recovery.md) for reconciliation.
- [Source support](docs/product/source-support.md), [Responsibilities](docs/project/responsibilities.md)
  and the [feature map](docs/architecture/overview.md) cover suppliers, continuing duties and code.
- The [preceding workstream record](https://github.com/Josh-Gamer/gamemarketlens/blob/b7997b218d6c4d58ecd9f4dd87f3c1b9e82add1d/PROJECT_HANDOFF.md#L7-L1059)
  preserves matrices, failures and protected drafts. Ignore stale instructions.
  Use [repository fallback](docs/contracts/contributing/repository-sources.md) for unavailable sources.

## Open constraints and historical evidence

Keep unresolved dates, platforms, missing originals and credential incidents. Expiry permits neither deletion nor extension.
See the [exact preceding handoff](https://github.com/Josh-Gamer/gamemarketlens/blob/71820c2e7063d675266f4ac2cfee7da0694d5243/PROJECT_HANDOFF.md).
G17AH owns all 34 rows and DA. G17AG amended-byte final regression remains
**OMITTED BY USER — NOT PASSED**. Generic proof scheduled=0. No sixth proof.
Public, joint, human, recovery and [Release gates](docs/project/responsibilities.md) remain open.

## Historical navigation and compatibility

[Short ledger](docs/history/milestone_history.md), [bounded section indexes](docs/history/records/README.md), [original handoff](docs/archive/pre-reorganization-2026-09-25/handoff/README.md) and [original milestones](docs/archive/pre-reorganization-2026-09-25/milestones/README.md) preserve earlier facts/failures/windows. No old task authority is inherited.

The following anchors cover known repository inbound links; unknown external deep-link compatibility is not guaranteed.

<a id="phase-6g-g18f---react-accountsession-and-protected-report-workflow-integration"></a>
[Preserved phase 6g g18f   react accountsession and protected report workflow integration](docs/contracts/reports/phase_6g_g18f_react_protected_reports.md)

<a id="phase-6g-g18f1---non-destructive-foreground-session-revalidation-and-report-continuity"></a>
[Preserved phase 6g g18f1   non destructive foreground session revalidation and report continuity](docs/contracts/reports/phase_6g_g18f_1_foreground_continuity.md)

<a id="phase-6g-g18f2---initial-browser-handoff-submission-settlement-and-session-gate-styling-correction"></a>
[Preserved phase 6g g18f2   initial browser handoff submission settlement and session gate styling correction](docs/contracts/reports/phase_6g_g18f_2_handoff_settlement.md)

<a id="phase-6g-g18g---configured-protected-bff-application-entry-and-owned-resource-composition"></a>
[Preserved phase 6g g18g   configured protected bff application entry and owned resource composition](docs/contracts/operations/phase_6g_g18g_configured_bff_entry.md)

<a id="phase-6g-g18h---same-origin-protected-web-delivery-and-build-artifact-binding"></a>
[Preserved phase 6g g18h   same origin protected web delivery and build artifact binding](docs/contracts/operations/phase_6g_g18h_protected_web_delivery.md)

<a id="phase-6g-g18i---portfolio-first-scope-rebaseline-and-minimal-free-tier-deployment-preparation"></a>
[Preserved phase 6g g18i   portfolio first scope rebaseline and minimal free tier deployment preparation](docs/contracts/operations/phase_6g_g18i_portfolio_free_deploy.md)

<a id="phase-6g-g18j---free-tier-cloud-deployment-and-controlled-identity-acceptance"></a>
[Preserved phase 6g g18j   free tier cloud deployment and controlled identity acceptance](docs/contracts/operations/phase_6g_g18i_portfolio_free_deploy.md)

<a id="phase-6g-r2---real-neon-migration-and-recovery-completion"></a>
[Preserved phase 6g r2   real neon migration and recovery completion](docs/history/records/README.md)

<a id="phase-6g-r3---bounded-first-live-hades-igdb-report-implementation-and-acceptance"></a>
[Preserved phase 6g r3   bounded first live hades igdb report implementation and acceptance](docs/history/records/README.md)

<a id="r3-saved-report-download-evidence-correction-and-bounded-re-acceptance"></a>
[Preserved r3 saved report download evidence correction and bounded re acceptance](docs/history/records/README.md)

<a id="r4---account-ux-and-layout-stable-session-revalidation"></a>
[Preserved r4   account ux and layout stable session revalidation](docs/contracts/identity/r4_account_ux_session_revalidation.md)

<a id="r4---live-cross-account-saved-report-isolation-acceptance"></a>
[Preserved r4   live cross account saved report isolation acceptance](docs/history/records/README.md)
