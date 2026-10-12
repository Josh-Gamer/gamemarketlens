# Game Market Intelligence Agent

Research an explicitly selected game, inspect source-backed facts and analysis, and reopen immutable saved reports with their evidence and limitations.

The current launch scope is a noncommercial personal portfolio demo for the author and a few controlled reviewers. Hosted public registration and research are closed at the last recorded observation. Local report development and explicit-root held-data maintenance are separate paths; the old workbench and its generation/capture backend and CLI are retired.

## Start here

| You want to… | Read |
| --- | --- |
| Understand the product and report limits | [Report workflow](docs/guides/report-workflow.md) and [source support](docs/product/source-support.md) |
| Run an offline example or develop locally | [Local development](docs/guides/local-development.md) |
| Read or delete retained local Project/D1 records | [Local data maintenance guide](docs/guides/legacy/README.md) |
| Inspect architecture and contracts | [Architecture](docs/architecture/overview.md) and [contracts](docs/contracts/README.md) |
| Maintain or continue repository work | [AGENTS](AGENTS.md), [current handoff](PROJECT_HANDOFF.md) and [documentation index](docs/README.md) |
| Review exact historical evidence | [History](docs/history/milestone_history.md) |

## Protected administration

The optional management center separates active-account search and daily allowance
adjustments from incident, execution and fee inspection. Changes require current
server-side authority, recent sign-in confirmation and an audited idempotent
receipt; reading does not generate research or settle unknown fees. Management
is disabled by default. Its dedicated database role, stable administrator binding
and production configuration require separate adoption. With the SC29 notification
capability, page/all read actions capture exact observed versions; concurrent
updates remain unread. Routine progress stays in the timeline, and unread is
separate from work needing review. See [notification behavior and acceptance](docs/project/administration-notifications.md).
Ordinary daily limits,
product cooldown and manual response review have an audited operator activation
and restoration boundary; deployment alone never enables them. Public registration
remains closed. See the [management record](docs/project/protected-administration-policy.md),
[controlled policy adoption](docs/project/controlled-policy-activation.md) and
[adopted runtime baseline](docs/project/runtime-baseline.md).

## The report workflow

Search a game, explicitly confirm its identity and available source bindings, then use the single **Generate report** entry when the configured profile permits it. The report distinguishes observed facts, cited analysis and recommendations. Evidence and limitations stay visible alongside the result.

A generated response and a saved report are different states. Recent reports reopens owner-scoped immutable originals. The reading page opens directly on the report, with a return to Library; list management remains in Library. Library dates use the browser time zone and interface language, with the exact stored UTC timestamp available on each date. Same-scope regeneration creates a linked child; changed inputs create a new root. Canonical JSON and Markdown downloads preserve the saved bytes.

The SC21 [product coordinator](docs/project/daily-product-admission.md) binds
required stages to one request and counts complete success only after validation,
saving and reopening. Interrupted browser requests recover through read-only
status checks; partial saved results remain explicit. Schema adoption is separate
from this implemented capability. The [queue budget successor](docs/project/model-queue-deadline.md)
uses a finite 330-second wait and checks the complete remaining plan before stage
admission. It preserves two execution slots, cancellation, fee protection and
session deadlines. The adopted runtime baseline records its SC22 activation.

The [source scheduler](docs/project/source-acquisition-fairness.md) separates
provider lifecycles across accounts, with at most two source turns and one per
provider. A slow source does not occupy the whole search/report entry. Waiting
is finite and preserves enough time for the provider operation; busy or expired
sources have distinct explanations. This capability activates with SC23 or a
compatible admitted successor; SC22 deployment retains the preceding source gate.

A saved private joint report supports English, Simplified Chinese and Traditional
Chinese versions of the same research. Generate saves the original, then the server
runs its initially selected language through independent queue and cost admission.
Once root model work has dispatched, an observed browser disconnect does not
cancel this bounded continuation while the server process remains alive. A failed
language stage preserves the saved original; reopening only reads its state.
Explicitly add a missing language, retry a known failure or retranslate into a
new saved revision. The SC18 profile also
supports an explicitly admitted new translation after verified finite isolation,
while retaining the old unknown cost; [adoption and limits](docs/project/finite-model-risk-admission.md)
remain separate. A failed or unknown attempt
keeps earlier complete versions readable. Each translation is independently
admitted and recorded; web disclosures and PDF appendix links preserve the exact
originals. Comments with verified source-language metadata matching the target
are copied exactly without a model translation; saved Web/PDF reading also shows
them as originals. Unknown-language content and Simplified/Traditional conversion
keep their existing translation path. Language versions share one report slot. Switching saved versions,
reopening and export never start translation. Its dedicated admission and actual
acceptance are recorded in
[report language](docs/project/report-language-translations.md) and the runtime baseline.

Ordinary accounts default to **five shared active slots across applicable families**
for protected roots and children. The eight explicitly designated
[test accounts](docs/project/test-account-product-policy.md) have long-term
eligibility and are exempt from current and future public-account product limits,
including saved-report capacity. There is no automatic eviction. In the
[private-access profile](docs/project/activated-feature-access.md), reports remain
until manual deletion. Public signup stays closed; identity checks, owner isolation,
actual usage accounting and supplier/service limits still apply. Deletion does
not mean full account closure or secure erase.

## What is implemented and what has been accepted

The code defines ten report families; that does not mean ten suppliers. Earlier `combined` is IGDB + Wikidata only. Browser variants change acquisition, not supplier identity.

Joint reports have fourteen sections, six evidence streams and five provider groups, including first-class professional-critic and pricing sections. Joint, persistent source grants/permits and C17 are implemented. One controlled Hollow Knight joint root was saved with all six streams and partial coverage; its original generation response was not completely captured. [Bounded live evidence](docs/project/joint-live-acceptance.md) does not establish public source-use approval.

Bounded personal IGDB, Wikidata/combined, Steam Store/Reviews, ITAD and OpenCritic results exist with game-specific and evidence-specific limits. OpenCritic is implemented and has one accepted personal Hollow Knight root with partial coverage. This is not unrestricted public/commercial or long-term source-use approval.

Use the [source support matrix](docs/product/source-support.md) for the precise per-family distinction. Current operational facts and their observation dates have one owner: [runtime baseline](docs/project/runtime-baseline.md). Documentation changes are not new live observations.

## Reading evidence

- Follow Source → Fact → Claim references for substantive statements.
- Treat missing, partial, limited and unknown coverage as meaningful information.
- Keep publisher descriptions, sampled player opinions, professional criticism and price offers distinct.
- A citation/coverage indicator does not score source truth or representative quality.
- Prices are not sales/revenue; third-party estimates are not official performance.
- Old twelve-section reports retain their own schemas and originals; they are not rewritten into joint reports.

The [sample guide](docs/guides/samples-and-screenshots.md) labels offline mocks, synthetic fixtures, historical screenshots and bounded personal evidence separately. No live joint sample or current screenshot is fabricated.

## Local quick start

Python3.12 or3.13 is supported. The backend, frontend and WebExtension are sibling workspaces; run commands from the stated working directory.

For a human's fresh checkout, from repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Codex worktrees use automatic Environment Setup instead; agents must follow [AGENTS](AGENTS.md) rather than manually repairing dependencies.

For a credential-free verification path from `backend/`, supply a new empty external directory:

```powershell
.venv\Scripts\python.exe -m tools.verification.offline_cli_smoke --output-root <new-external-task-owned-directory>
```

Replace the placeholder with a real repository-external task-owned path. The verifier runs two isolated formal-report CLI paths and creates one mock Markdown/JSON pair, with network/provider isolation. Ordinary product commands under ambient provider configuration are not automatically offline.

For local application development, from `backend/`:

```powershell
.venv\Scripts\python.exe -m uvicorn game_market_intel.api.app:app --reload
```

The factory does not automatically load `.env`. A human who intentionally uses an untracked local file must opt in explicitly with `--env-file .env` from `backend/`. Never commit or display that file.

In another terminal from repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Vite uses127.0.0.1:5173 and the backend defaults to127.0.0.1:8000. See [local development](docs/guides/local-development.md) for port/profile/history settings. These commands were statically checked for this documentation update; no server or provider was run to validate them.

## Delivery surfaces

| Surface | Scope |
| --- | --- |
| Controlled hosted application | Explicit protected identity, owner-isolated history and bounded admission; public registration/research closed |
| Default local app | Filesystem report-only16/16 composition; separate provider/history settings |
| Local data maintenance backend/CLI | Explicit-root read/delete only; five HTTP operations/four data capabilities, with old-format and custody duties retained |
| CLI | Headless shared services; canonical offline verification remains separate from normal configured execution |
| Optional extension | Explicit same-game Steam page supplement, exact target permission and user-controlled Send |

The formal extension, offline test package, old Render-origin hosted acceptance and current canonical-domain implementation have different evidence scopes. Advanced: local development remains the first local-target entry. See [extension documentation](webextension/README.md).

## Current limits and next work

Wider joint quality and complete generation-response evidence, sustainable research policy, public source use, real complete owner export, full account closure, current recovery, broader browser/native/accessibility support and real human/release acceptance remain open. The one-game personal result is partial and does not grant future operations.

[Joint readiness](docs/project/joint-live-readiness.md) is a non-executing preparation package. [Responsibilities](docs/project/responsibilities.md) retains the full A–I, seven-workstream and R1–R8 obligations; [custody](docs/project/custody.md) preserves exact object deadlines.

GameMarketLens is the adopted public brand. The R6 implementation adds an original site and identity system across Research, Library, reports/Evidence, Methodology and Account using React, Tailwind and Base UI. Every successfully saved current joint report supports a complete PDF, including partial coverage and a no-image edition; canonical JSON/Markdown remain unchanged. The [design brief](docs/project/frontend-brand-brief.md) owns current decisions, and the [R6 record](docs/project/gamemarketlens-website-redesign.md) separates implementation, synthetic acceptance and remaining delivery. Public registration/research remain closed at the last adopted observation; historical screenshots keep their original scope.

The main interface also offers English / 简体中文 / 繁體中文 and Light / Dark / Follow system.
Language initially follows the browser's first preference and can be changed
manually. Hosted sign-in follows that website choice through the supported
English, Simplified Chinese and Traditional Chinese Auth0 locales; report language
remains separate. See [login language](docs/project/auth0-login-languages.md).
Chinese uses self-hosted regional Source Han Sans CN/TW variable fonts
with real400/500/600/700 weights; Latin text retains the fixed English fonts,
and GameMarketLens branding remains English. Interface preferences
do not translate report originals or repeat research. See the
[interface record](docs/project/gamemarketlens-interface-preferences.md) and
[Traditional typography record](docs/project/traditional-interface-typography.md).

The existing fixed v0.9 release remains [v0.9-provider-neutral-game-research](https://github.com/Josh-Gamer/game-market-intelligence-agent/releases/tag/v0.9-provider-neutral-game-research). Its evidence belongs to that version. This documentation slice creates no tag or Release.
