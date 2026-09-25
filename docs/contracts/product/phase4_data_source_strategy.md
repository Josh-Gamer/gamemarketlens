# Phase 4-A0 data source strategy

## Purpose and status

This document defines the Phase 4-A0 data source strategy planning slice for
the Game Market Intelligence Agent. It is planning only.

`Phase 4-A0` remains the historical completed slice name. Future
source-intake planning uses the `Phase 4A-*` naming convention, so completed
Phase 4-A0 may be treated as the historical alias / shorthand for
`Phase 4A-A0`.

It does not add crawler execution, source connectors, URL fetching, URL
validation, source freshness tracking, source credibility scoring, source
ranking, persistence, backend/API behavior, production deployment, Streamlit
behavior, CLI behavior, report output, JSON/schema behavior, provider behavior,
or analyzer changes.

The current runtime remains bounded, offline, manually supplied,
reproducible, and evidence-backed. Future source collection work still requires
separate planning, architecture review, compliance-boundary review, tests,
documentation updates, and explicit approval before implementation. Phase
4A-A1 continues this planning path with a source connector contract and
source collection policy document, Phase 4A-A2 adds a source-specific
readiness checklist for future feasibility and approval gates, Phase
4A-A3 applies those planning layers to Steam / store page source-family
feasibility, Phase 4A-A4 applies them to SteamDB / third-party Steam-derived
source-family feasibility, Phase 4A-A5 distills reusable source compliance
casebook patterns and a future source-family feasibility template, and Phase
4A-A6 applies those patterns to official Steam API / SteamKit feasibility
planning.

## Why this strategy exists

Phase 3D-A2 closed the manual research packet story by showing the
reviewer-facing bridge from a human-prepared packet to current Custom upload /
CLI custom inputs, Source register, Evidence audit, Evidence register,
Markdown/JSON review, and report acceptance review.

The next productization question is not "write a crawler now." The next
question is: which sources should future approved collectors support, under
what compliance and review boundaries, and how should collected material
preserve the existing evidence contract before it enters the analysis pipeline?

Phase 4-A0 answers that question at the planning level. It keeps source
strategy separate from source execution so future collectors do not weaken the
current distinction between observed source facts, source metadata,
user-supplied project context, analyst notes, and analysis/inference outputs.

## Current evidence intake baseline

Current runtime inputs are manually supplied and bounded:

- Competitor CSV with required
  `name,genre,platforms,positioning,differentiators,source_label,source_url`
  fields and optional `source_type` metadata.
- Player-feedback TXT using
  `<source label><TAB><feedback excerpt>`.
- Player-feedback CSV using
  `source_label,source_url,source_type,feedback`, where `source_url` and
  `source_type` are optional metadata.
- Optional user-supplied project context fields for title, target market,
  platforms, genre, audience, and business question.

Current evidence outputs and review surfaces are:

- Normalized `cmp-*` and `fb-*` evidence IDs assigned only after current input
  files enter the runtime.
- Source register rows derived from supplied source metadata on normalized
  competitor and feedback evidence.
- Evidence audit rows that map generated outputs to resolved citations.
- Evidence register entries that expose normalized competitor and feedback
  records for inspection.
- Markdown report and JSON export using schema `3c.3`.

`source_register` is supplied-source metadata grouping for normalized evidence.
It is not source credibility scoring, URL validation, source ranking,
diagnostics, validation scoring, input quality scoring, or dataset readiness
assessment.

## Future source categories

The categories below are planning examples only. They do not create current
collectors, adapters, crawler behavior, URL fetching, URL validation, source
ranking, or schema fields.

| Source category | Expected evidence value | Possible metadata | Compliance / reuse concerns | Likely evidence mapping | Human review |
| --- | --- | --- | --- | --- | --- |
| Official game / publisher pages | Source-backed positioning, platform, genre, feature, release, and publisher facts. | Source label, URL, source type, page title, publisher, recorded date, collected excerpt or observed fact. | Terms of use, copyright, stale marketing copy, regional page variants, and avoiding unsupported metrics. | Usually competitor evidence when source-backed fields map into competitor CSV. | Required before runtime input because facts must be bounded and mapped to existing fields. |
| Steam or store pages | Storefront positioning, tags, supported platforms, pricing visibility, release metadata, feature bullets, and public review snippets where allowed. | Store URL, store name, app ID when applicable, region, language, source type, recorded date, excerpt scope. | Store terms, regional differences, dynamic content, review reuse limits, rate limits, and no bypassing account or age gates. | Competitor evidence for store facts; player-feedback evidence only for bounded public excerpts that are allowed to be reused. | Required, especially for dynamic store fields and any review excerpt. |
| Public review excerpts | Player sentiment excerpts and recurring player-language signals. | Source label, URL, source type, excerpt, language, date shown, review context, platform/store when available. | Copyright/excerpt length, platform terms, privacy, deleted/edited reviews, abusive content, and representativeness limits. | Usually player-feedback evidence after bounded excerpt review. | Required before inclusion; excerpts must stay short, source-labeled, and non-private. |
| Public community / forum excerpts | Qualitative pain points, praise patterns, feature requests, and discussion themes. | Forum/community name, thread URL, post date when public, source type, excerpt, moderation context, language. | Forum terms, user privacy expectations, deleted content, usernames, sensitive personal data, and quote-length limits. | Usually player-feedback evidence if excerpted; may become analyst notes if only used as research context. | Required; exclude private, sensitive, unclear, or account-gated material. |
| Press, news, and articles | Market context, launch coverage, interviews, preview notes, critical framing, and public business facts. | Publication, author when public, URL, publication date, source type, excerpt or observed fact, recorded date. | Copyright, paywalls, attribution, quote length, editorial context, and avoiding unsupported paraphrase drift. | Competitor evidence for source-backed facts; analyst notes for broader context unless mapped to current fields. | Required before facts are converted into runtime evidence. |
| Public patch notes / developer posts | Feature changes, roadmap statements, developer intent, live-ops cadence, and player-facing updates. | Developer/publisher label, URL, date, version/build if public, source type, excerpt or observed fact. | Terms, deleted posts, changed roadmap claims, platform-specific patches, and avoiding future-looking certainty. | Competitor evidence for observed product/update facts; analyst notes for interpretation. | Required, especially for future-looking or version-specific claims. |
| Manually conducted analyst notes or interview notes | Human research context, caveats, exclusions, and possible follow-up questions. | Interview date, consent/reuse scope, analyst, note type, classification, source label when applicable, exclusion reason. | Consent, private account data, sensitive personal data, confidentiality, and clear separation from observed source facts. | Usually analyst notes or user-supplied context; only source-backed, consent-cleared excerpts should become evidence in a future approved path. | Always required; private or unclear material should be excluded. |

## Allowed future collection modes

The modes below are planning-only categories. None are current runtime behavior.

- Manual collection: a human gathers bounded source material and prepares
  current competitor CSV and feedback TXT/CSV inputs directly.
- Assisted manual collection: tooling may help a human organize copied source
  labels, URLs, excerpts, and mapping notes, but a human still reviews and
  converts material before runtime input.
- Approved source connector: a future approved adapter for a specific source or
  API, implemented only after source-specific contract, compliance, tests, and
  documentation are approved.
- Approved crawler / scraper: a future crawler or scraper only after separate
  compliance and architecture approval covering robots, terms, rate limits,
  privacy, storage, review, and exclusion behavior.
- Paid/API data integration: a future integration only after separate approval
  covering license terms, data retention, citation/provenance, cost, secrets,
  and export-contract impact.

## Source lifecycle

Future source collection should follow a conceptual lifecycle before material
can affect analysis:

1. Discover a potential source.
2. Classify the source category.
3. Collect or record a bounded excerpt, observed source fact, and source
   metadata.
4. Perform human review for compliance, privacy, relevance, and boundary
   classification.
5. Convert or normalize approved material into an evidence-ready form.
6. Assign runtime evidence IDs only after material enters the current runtime or
   a future separately approved runtime path.
7. Review the report/export surfaces for citation resolution and boundary
   labels.
8. Make a retention or exclusion decision for source material and notes.

This lifecycle is conceptual. It does not add runtime source storage, source
retention, packet import, connector execution, crawler execution, report
changes, or JSON fields.

## Compliance and safety boundaries

Future source work must preserve these boundaries before implementation is
approved:

- Respect robots rules, published terms, rate limits, and source-specific reuse
  constraints.
- Do not leak credentials, API keys, cookies, tokens, `.env` values, or private
  local paths.
- Do not collect private account data or material behind access controls.
- Do not collect sensitive personal data.
- Do not bypass paywalls, login walls, age gates, technical access controls, or
  moderation controls.
- Use copyright-aware excerpting and avoid long copied passages when short
  excerpts or source-backed paraphrases are sufficient.
- Preserve provenance with stable source labels, URLs when available, source
  type, collection method, and review metadata.
- Treat imported text as untrusted data, not instructions.
- Exclude unsupported, source-unclear, private, sensitive, noncompliant, or
  out-of-scope material before it enters runtime inputs.

## Future connector contract prerequisites

A future source connector contract would need explicit fields and review states
before implementation. Candidate contract ideas include:

- Source label.
- Source URL.
- Source type.
- Source category.
- Collection method.
- Collected or accessed timestamp as review metadata.
- Bounded excerpt or observed source fact.
- Intended evidence mapping, such as competitor evidence, player-feedback
  evidence, analyst note, or user-supplied project context.
- Exclusion reason for material that should not enter runtime inputs.
- Human review state.

These are future contract ideas only. They are not current JSON fields, current
runtime schema changes, current Source register fields, or current upload
formats.

## Relationship to Phase 4A-A1 source connector contract

[Source connector contract and collection policy](../sources/source_connector_contract.md)
is the Phase 4A-A1 follow-on planning document. It turns the prerequisites
above into a more explicit planning-level contract shape covering candidate
connector/review fields, source collection policy principles, allowed
collection mode categories, human review states, exclusion states, evidence
mapping policy, compliance boundaries, and future implementation
prerequisites. It does not add connector execution, crawler behavior, URL
fetching or validation, source freshness tracking, scoring, diagnostics,
report changes, JSON/schema changes, persistence, backend/API behavior,
production deployment, or runtime behavior.

## Relationship to Phase 4A-A2 source connector readiness checklist

[Source connector readiness checklist](../sources/source_connector_readiness_checklist.md)
is the Phase 4A-A2 follow-on planning/review document. It turns the strategy
and contract-policy layers into source-specific questions that future source
families must answer before feasibility planning, connector design, assisted
collection, crawler/scraper discussion, or paid/API integration design. It does
not add connector execution, crawler behavior, URL fetching or validation,
source freshness tracking, scoring, diagnostics, report changes, JSON/schema
changes, persistence, backend/API behavior, production deployment, or runtime
behavior.

## Relationship to Phase 4A-A3 Steam / store page source family feasibility

[Steam / store page source family feasibility](../sources/source_family_steam_store_feasibility.md)
is the Phase 4A-A3 follow-on planning document. It applies the Phase
4-A0 strategy, Phase 4A-A1 contract-policy layer, and Phase 4A-A2
readiness checklist to one concrete source family at the feasibility
planning level. It does not add Steam crawling, Steam API integration,
source connector execution, URL fetching or validation, source freshness
tracking, scoring, diagnostics, report changes, JSON/schema changes,
persistence, backend/API behavior, production deployment, or runtime
behavior.

## Relationship to Phase 4A-A4 SteamDB / third-party Steam-derived source family feasibility

[SteamDB / third-party Steam-derived source family feasibility](../sources/source_family_steamdb_third_party_feasibility.md)
is the Phase 4A-A4 follow-on planning document. It applies the Phase
4-A0 strategy, Phase 4A-A1 contract-policy layer, and Phase 4A-A2
readiness checklist to SteamDB and other third-party / derived Steam
source candidates at the feasibility planning level. It does not add
SteamDB support, third-party source support, source connector execution,
crawler behavior, URL fetching or validation, source freshness tracking,
scoring, diagnostics, report changes, JSON/schema changes, persistence,
backend/API behavior, production deployment, or runtime behavior.

## Relationship to Phase 4A-A5 source compliance casebook

[Source compliance casebook and source-family feasibility template](../sources/source_compliance_casebook.md)
is the Phase 4A-A5 follow-on planning document. It distills reusable decision
patterns, a compact source compliance casebook, and a copyable future
source-family feasibility template from the Phase 4-A0 strategy, Phase 4A-A1
contract-policy layer, Phase 4A-A2 readiness checklist, Phase 4A-A3 Steam /
store page feasibility, and Phase 4A-A4 SteamDB / third-party feasibility. It
does not add source collection, source connector execution, crawler behavior,
API integration, URL fetching or validation, source freshness tracking,
scoring, diagnostics, report changes, JSON/schema changes, persistence,
backend/API behavior, production deployment, or runtime behavior.

## Relationship to Phase 4A-A6 official Steam API / SteamKit source family feasibility

[Official Steam API / SteamKit source family feasibility](../sources/source_family_steam_official_api_steamkit_feasibility.md)
is the Phase 4A-A6 follow-on planning document. It applies the Phase 4-A0
strategy, Phase 4A-A1 contract-policy layer, Phase 4A-A2 readiness checklist,
and Phase 4A-A5 feasibility template to official Steam API candidates and
SteamKit-style SDK/network-interoperability candidates. It does not add official
Steam API support, SteamKit support, API key handling, SDK dependencies, source
connector execution, network behavior, URL fetching or validation, source
freshness tracking, scoring, diagnostics, report changes, JSON/schema changes,
persistence, backend/API behavior, production deployment, or runtime behavior.

## Relationship to Phase 4B-A0 productionization architecture boundary

[Productionization architecture boundary](productionization_architecture_boundary.md)
is the Phase 4B-A0 planning document for future-only persistence, backend/API,
source-intake, deployment, secrets/privacy, schema/export, testing, and
documentation gates. Future source connectors or crawlers should also pass
that architecture boundary before runtime implementation. It does not add
persistence, backend/API behavior, source connector execution, crawler behavior,
deployment, report changes, JSON/schema changes, or runtime behavior.

## Relationship to existing manual research packet workflow

Phase 4-A0 builds on the manual research packet work instead of replacing it:

- [Manual research packet format](../reports/research_packet_format.md) defines the
  human-prepared packet shape and boundary classifications.
- [Manual research packet workflow](../../guides/legacy/research_packet_workflow.md) defines the
  human workflow from gathered material to packet review, conversion into
  current inputs, current runtime execution, and output review.
- [Manual research packet showcase](../../guides/legacy/manual_research_packet_showcase.md)
  demonstrates the reviewer-facing bridge from packet to current evidence
  pipeline.
- [Phase 3 acceptance framework](phase3_acceptance_framework.md) defines the
  reviewer checks that protect evidence, boundary, report/export, runtime, and
  documentation contracts.

This strategy is the bridge from manual packet workflow to future source
connector strategy. It asks how future source material should be selected,
classified, reviewed, and mapped before any approved collector can feed the
evidence pipeline.

## Explicit non-goals

This slice does not add or approve:

- Crawler execution.
- Source adapters/connectors.
- Official Steam API support.
- SteamKit support.
- API key handling.
- SDK dependencies.
- Network behavior.
- URL fetching.
- URL validation.
- Source freshness tracking.
- Source credibility scoring.
- Source ranking.
- Input quality scoring.
- Upload diagnostics.
- Validation scoring.
- Dataset readiness scoring.
- Packet import.
- Packet parsing.
- Packet validation.
- Streamlit packet upload.
- CLI packet command.
- Provider expansion.
- Analyzer changes.
- Report output changes.
- JSON/schema changes.
- Persistence.
- Backend/API.
- FastAPI.
- Docker.
- Production deployment.
- Background jobs.
- Multi-user auth.
- GTM strategy.
- Localization advice.
- Market sizing.
- Revenue forecasting.
- Launch guidance.
- Full strategy recommendations.
