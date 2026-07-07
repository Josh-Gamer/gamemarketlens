# Steam/store source connector pre-approval

## Purpose and status

This document records Phase 4C-A0: Steam/store source connector pre-approval
planning for the Game Market Intelligence Agent.

This is a docs-only source connector pre-approval and planning review slice. It
does not add Steam support, source connector behavior, live scraping, URL
fetching, URL validation, source freshness tracking, source scoring, backend/API
behavior, CLI behavior, Streamlit behavior, storage behavior, report output, or
any runtime behavior.

Phase 4C-A2 later audits this boundary and pauses Steam/store planning at this
source connector pre-approval level for now. The selected public Steam / store
app pages path remains intact, but no Steam support or source connector is
approved or implemented.

The current public JSON schema remains `3c.3`. The mock provider remains the
default provider. Optional OpenAI behavior remains limited to the existing
competitor-summary boundary.

## Baseline

The baseline for this pre-approval review is the latest pushed `origin/main`
after the Phase 4B-D3 status-authority sync:
`3df8d7591fc3406f285f4b866ad5550333d2fee6`.

Related Phase 4B-D3 anchors:

- Phase 4B-D3 implementation/docs commit:
  `0709f592d4986b5590c9c2a1297fa3dca3fd05da`.
- D3 post-push status correction / final D3 follow-through state before sync:
  `92b87a315bd22ed47386147ca160f1e85db6830e`.

No runtime implementation slice is approved after D3. This document records only
the selected source family for a Productization-first source connector
pre-approval review.

Phase 4C-A1 later adds only docs-only governance / workflow clarification for
future ChatGPT web Git follow-through prompts. Phase 4C-A2 later adds only a
docs-only scope-boundary / runtime-gate audit after Phase 4C-A0 and Phase
4C-A1.

## Why This Slice Is Allowed

Phase 4B-D3 froze further source-intake and persistence planning expansion
until a separately approved backend/API planning slice or source connector
pre-approval slice was selected.

The user selected the source connector pre-approval path for Steam/store
planning. That selection allows this docs-only Phase 4C-A0 review. It does not
approve runtime connector implementation, source collection, crawler execution,
URL fetching or validation, source scoring, backend/API behavior, schema
changes, or any other runtime behavior.

## Recommended Source Family

Steam / store app pages are the selected first source family for source
connector pre-approval planning.

This source family is safer than SteamDB / third-party Steam-derived sources for
the first Productization-first pre-approval slice because it can focus on
public store-visible app metadata and positioning fields rather than third-party
estimates, paid dashboards, derived chart/ranking values, price/history
observations, or methodology-dependent signals.

This source family is also safer than official Steam API / SteamKit candidates
for the first pre-approval slice because it does not require API keys, SDK
dependencies, account/session handling, partner authorization, secrets design,
or network-interoperability review just to define the planning boundary.

SteamDB / third-party Steam-derived sources remain comparison-only in this
slice. Official Steam API / SteamKit candidates also remain comparison-only.
Neither comparison path is selected for implementation or runtime approval.

## Phase 4C-A2 Audit Note

Phase 4C-A2 confirms that this Steam/store source-family planning is complete
enough at the pre-approval level and is paused for now. This document should not
be expanded into additional Steam/store planning by default.

The next likely strategic directions are:

- Backend/API boundary planning as a separate future docs-only slice.
- Demo / reviewer / portfolio polish as a separate future docs-only slice.

Backend/API planning must remain separate from FastAPI, Docker, auth,
deployment, source connector implementation, Streamlit persistence, CLI
load/rerun, schema changes, and runtime implementation.

Demo / reviewer / portfolio polish must not claim capabilities that are not
implemented. The current runtime remains bounded offline manual inputs,
Hades/Trails example packs, custom competitor CSV and feedback TXT/CSV, optional
project context, mock default, optional OpenAI competitor-summary only,
Markdown/JSON schema `3c.3`, `analysis_trace`,
`executive_snapshot`, `evidence_audit`,
and `source_register`.

## Scope

In scope for this pre-approval planning review:

- Public Steam store app pages.
- Public store-visible app metadata.

Allowed planning material is limited to:

- App title.
- App ID.
- Developer/publisher labels.
- Genres, tags, and categories.
- Supported platforms.
- Release date or release status.
- Short description.
- Feature bullets.
- Region, language, and date caveats as review metadata.

Public review bodies and review snippets are excluded from this first
pre-approval slice by default. Bounded allowed public review snippets may be
considered only in a later separately approved review path, after source-specific
compliance, excerpt reuse, human review, and evidence mapping questions are
answered.

## Explicit Exclusions

This pre-approval slice excludes:

- Price and price history.
- Charts and rankings.
- Screenshots, videos, trailers, capsule art, and other media assets.
- Community discussions.
- Community profiles.
- Workshop pages and Workshop contributions.
- News posts.
- Logged-in, account, wishlist, library, cart, purchase, and billing pages.
- Age-gated, moderation-gated, and login-gated material.
- Personalized recommendations.
- Full review bodies at scale.
- Automated scraping or crawling.

Excluded material must not enter runtime inputs, report claims, JSON fields,
`source_register` rows, `evidence_audit` rows, or generated analysis.

## Human Review and Evidence Mapping

This slice reuses the existing planning concepts:

- `candidate`
- `needs_review`
- `approved_for_competitor_mapping`
- `approved_for_feedback_mapping`
- `approved_as_analyst_note`
- `approved_as_project_context`
- `excluded`

Source-backed store facts may map to current competitor CSV fields only after
human review. Reviewers should preserve source label, store URL, app ID, source
type, region/language caveats, and recorded or accessed date where relevant.

Runtime `cmp-*` IDs are assigned only after reviewed material enters the current
runtime competitor CSV input path or a separately approved future runtime path.
Runtime `fb-*` IDs are assigned only after reviewed feedback material enters the
current runtime feedback TXT/CSV input path or a separately approved future
runtime path.

Store URL, app ID, and source type remain metadata. They do not become evidence
by themselves and do not prove source quality, source freshness, source
credibility, source ranking, or mapping approval.

## Compliance / Legal / Terms Questions

This document is not legal advice and does not make legal conclusions. The
observations below are questions / observations requiring current verification,
not legal approval.

Current public-source checks during this planning slice:

- Steam Store `robots.txt`
  (`https://store.steampowered.com/robots.txt`) exists and contains disallow
  rules for multiple store paths, including account/login-adjacent and widget
  paths. Future runtime work must re-check the exact current robots rules before
  any collection mode is considered.
- The Steam Subscriber Agreement
  (`https://store.steampowered.com/subscriber_agreement/`) is a current
  terms source to re-check for account, service-use, automation, content,
  privacy, and no-bypass constraints before any runtime work.
- The Steam Web API Terms of Use
  (`https://steamcommunity.com/dev/apiterms`) matter if API use is later
  considered. This slice does not select API use, API keys, SDK dependencies, or
  network behavior.
- Valve Site Terms of Use (`https://www.valvesoftware.com/en/legal`) are a
  current source to re-check for material reuse, copying, attribution, and
  retention questions.

Future runtime work must re-check current Steam/Valve terms, Steam Store robots
rules, Steam Web API terms if API use is considered, rate limits, privacy,
copyright and excerpt reuse, retention, attribution, and no-bypass constraints.
If compliance is unclear, the source family should be deferred or rescoped.

## Future Runtime Connector Approval Gates

Any future Steam/store runtime connector path requires all of the following
before implementation:

- Separate explicit runtime approval.
- Source-specific compliance review.
- Architecture boundary review.
- Offline fake-client or fixture tests.
- Export/schema review.
- Explicit CLI, Streamlit, report, and schema decisions.
- Documentation updates in the same approved runtime slice.
- Privacy and secrets review.

These gates apply even if this source family remains the recommended first
source family.

## Future Test / Readiness Expectations

This Phase 4C-A0 slice adds no tests because it is docs-only planning and
changes no runtime behavior.

Any future runtime connector must use offline fake-client or fixture tests and
must not call live Steam or live network resources in tests.

Future regression expectations should cover:

- Hades example-pack behavior.
- Trails example-pack behavior.
- Custom upload behavior.
- CLI sample, example, custom, and project persistence boundaries.
- Mock provider default behavior.
- Optional OpenAI competitor-summary boundary.
- `source_register` meaning and grouping.
- `evidence_audit` citation coverage boundaries.
- `analysis_trace` safe reproducibility metadata boundaries.
- Public JSON schema `3c.3`, unless a separately approved future slice changes
  the export contract.

No future source connector, crawler, scraper, API integration, or assisted
collection path should be accepted without an offline fake-client or fixture
test plan.

## Documentation Impact

This new pre-approval document should be linked from
`docs/source_intake_planning_index.md`.

`AGENTS.md` and `PROJECT_HANDOFF.md` should record Phase 4C-A0 as docs-only
Steam/store source connector pre-approval planning.

This slice should not update `README.md`, `docs/architecture.md`,
`docs/demo_walkthrough.md`, or `docs/sample_report.md` unless a future approved
slice changes runtime behavior or public reviewer instructions. Documentation
must not imply public runtime Steam support.

## Approval Decision

Decision: `Accept for source connector pre-approval planning only`.

Phase 4C-A0 is explicitly not accepted for runtime implementation. Phase 4C-A2
does not change that decision; it pauses Steam/store planning at the
pre-approval level for now. Neither Phase 4C-A0 nor Phase 4C-A2 approves Steam
support, connector behavior, live scraping, URL fetching, URL validation, source
freshness tracking, source scoring, backend/API behavior, CLI behavior,
Streamlit behavior, storage behavior, report changes, public JSON schema
changes, provider changes, analyzer changes, or tags.
