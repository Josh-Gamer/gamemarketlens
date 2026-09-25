# Hades market intelligence brief

> Generated fully offline; no live research or external API call was performed.

This remains the canonical current-analysis schema `3c.3` sample. It is not the
separate G1 contract. See the
[synthetic automatic-report sample](../../sample_automatic_research_report.md) for the
isolated `automatic_research_report_v1` output.

## Analysis trace

- Generated: 2026-07-03T04:08:53.027671+00:00
- Provider: `mock`
- Model: `deterministic-mock-v1`
- Prompt contract: `mock-competitor-summary-v1`
- Feedback analyzer: `deterministic-keyword-rules-v1`
- Opportunity/risk analyzer: `deterministic-opportunity-risk-rules-v1`
- Recommendation-candidate analyzer: `deterministic-recommendation-candidate-rules-v1`
- Executive snapshot analyzer: `deterministic-executive-snapshot-v1`

## Project context (user-supplied)

> These fields are supplied project context for scoping the analysis; they are not observed market facts or external research.

- Target market: North America and Western Europe
- Platforms: PC, Nintendo Switch, PlayStation, Xbox
- Genre: Action roguelike
- Audience: Players who value action combat and story progression
- Business question: How does Hades differ from adjacent action roguelikes in the supplied competitor set?

## Scope and limitations

- Competitor records: 2
- Player-feedback records analyzed: 4
- Player-feedback themes generated: 4
- Opportunity/risk findings generated: 4
- Recommendation candidates generated: 4
- Executive snapshot items generated: 3
- Theme, sentiment, opportunity, risk, recommendation-candidate, and executive-snapshot labels are deterministic analysis/inference from supplied inputs and validated evidence, not observed facts or representative measurements.
- Bundled inputs are illustrative and are not statistically representative.

## Executive snapshot (analysis/inference)

> This snapshot is deterministically derived from already validated analysis outputs and supporting evidence. It is not GTM strategy, localization advice, market sizing, or a guaranteed business recommendation.

- Primary opportunity signal: Combat feel as a replayability signal - Supported opportunity signal derived from supplied evidence in the bounded input set: The supplied feedback links responsive combat and weapon experimentation with repeat-run interest. Supplied competitor records also emphasize combat, weapons, or run variation, making combat feel and build variety a supported opportunity signal. [fb-ba08e6b46b18], [cmp-bf1fe3c8c0bb], [cmp-9cb70b26e018]
- Primary risk signal: Upgrade clarity friction - Supported risk signal derived from supplied evidence in the bounded input set: The supplied feedback identifies difficulty understanding upgrade choices in early runs, making onboarding clarity a supported risk signal. [fb-00717ad2b683]
- Candidate follow-up signal: Investigate run variety and repetition tolerance further - Candidate follow-up signal for further validation, derived from supplied evidence: Supplied feedback describes room familiarity as repetition, while supplied competitor evidence includes route or run variation. This makes run variety and repetition tolerance a supported follow-up research candidate. [fb-77922043cc5c], [cmp-bf1fe3c8c0bb]
- Evidence coverage: 3 snapshot items cite resolved normalized evidence IDs from the bounded input set.

## Competitor comparison matrix

| Competitor | Genre | Platforms | Positioning | Differentiators | Evidence ID |
| --- | --- | --- | --- | --- | --- |
| Dead Cells | Roguevania action platformer | PC, Nintendo Switch, PlayStation, Xbox, Mobile | a fast action platformer that combines roguelite runs with interconnected exploration | 2D side-scrolling combat, unlockable weapons, route variation | [cmp-bf1fe3c8c0bb] |
| Curse of the Dead Gods | Isometric action roguelike | PC, Nintendo Switch, PlayStation, Xbox | a skill-focused temple expedition built around greed curses and risk management | light and darkness mechanic, curse tradeoffs, stamina-based combat | [cmp-9cb70b26e018] |

## Mock cited competitor summary

The supplied set contains 2 competitors for comparison with Hades. This mock output only restates the bounded competitor records.

- Dead Cells is positioned as a fast action platformer that combines roguelite runs with interconnected exploration. Its supplied differentiators are 2D side-scrolling combat, unlockable weapons, route variation. [cmp-bf1fe3c8c0bb]
- Curse of the Dead Gods is positioned as a skill-focused temple expedition built around greed curses and risk management. Its supplied differentiators are light and darkness mechanic, curse tradeoffs, stamina-based combat. [cmp-9cb70b26e018]

## Player feedback themes (analysis/inference)

> Themes and sentiment labels below are inferred from the bounded feedback records; they are not directly observed facts.

### Combat feel and build variety

- Classification: `analysis/inference`
- Inferred sentiment: `positive`
- Analysis: The supplied feedback suggests that responsive combat and weapon experimentation support repeat-run variety. [fb-ba08e6b46b18]

### Narrative as run-to-run motivation

- Classification: `analysis/inference`
- Inferred sentiment: `positive`
- Analysis: The supplied feedback suggests that changing conversations and story progress help maintain motivation across repeated runs. [fb-1adf2ac544e9], [fb-77922043cc5c]

### Upgrade onboarding clarity

- Classification: `analysis/inference`
- Inferred sentiment: `negative`
- Analysis: The supplied feedback indicates a possible early-run clarity issue around upgrade choices. [fb-00717ad2b683]

### Room repetition

- Classification: `analysis/inference`
- Inferred sentiment: `mixed`
- Analysis: The supplied feedback suggests that room familiarity may create repetition, while other changing elements can partially offset it. [fb-77922043cc5c]

## Opportunities and risks (analysis/inference)

> Findings below are deterministic analysis/inference from supplied competitor and feedback evidence; they are not recommendations, market sizing, or GTM/localization advice.

### Opportunity: Combat feel as a replayability signal

- Classification: `analysis/inference`
- Analysis: The supplied feedback links responsive combat and weapon experimentation with repeat-run interest. Supplied competitor records also emphasize combat, weapons, or run variation, making combat feel and build variety a supported opportunity signal. [fb-ba08e6b46b18], [cmp-bf1fe3c8c0bb], [cmp-9cb70b26e018]

### Opportunity: Narrative progress as a run-motivation signal

- Classification: `analysis/inference`
- Analysis: The supplied feedback suggests conversations and story progress can make failed runs feel productive, making narrative continuity a supported opportunity signal. [fb-1adf2ac544e9], [fb-77922043cc5c]

### Risk: Upgrade clarity friction

- Classification: `analysis/inference`
- Analysis: The supplied feedback identifies difficulty understanding upgrade choices in early runs, making onboarding clarity a supported risk signal. [fb-00717ad2b683]

### Risk: Room repetition fatigue

- Classification: `analysis/inference`
- Analysis: The supplied feedback describes room familiarity as repetition. At least one supplied competitor record also foregrounds route or run variation, making room repetition a supported risk signal. [fb-77922043cc5c], [cmp-bf1fe3c8c0bb]

## Recommendation candidates (analysis/inference)

> These candidates are deterministic analysis/inference from supplied evidence. They are not GTM strategy, localization advice, market sizing, or guaranteed business recommendations.

### Candidate: Use combat feel and build variety as a product focus candidate

- Classification: `analysis/inference`
- Type: `product_focus_candidate`
- Rationale: Supplied feedback links responsive combat and weapon experimentation with repeat-run interest, while supplied competitor evidence foregrounds combat, weapons, or run variation. This makes combat feel and build variety a supported signal for further product focus.
- Caveat: This candidate comes from bounded supplied evidence and needs further validation before any product decision.
- Supporting evidence: [fb-ba08e6b46b18], [cmp-bf1fe3c8c0bb], [cmp-9cb70b26e018]

### Candidate: Frame narrative progress as a replay motivation candidate

- Classification: `analysis/inference`
- Type: `positioning_candidate`
- Rationale: Supplied feedback connects changing conversations and story progress with motivation across repeated runs. This makes narrative progress a supported signal for a bounded positioning candidate.
- Caveat: This candidate is based on a small supplied input set and should be validated with additional research before use.
- Supporting evidence: [fb-1adf2ac544e9], [fb-77922043cc5c]

### Candidate: Validate upgrade clarity as an onboarding risk mitigation candidate

- Classification: `analysis/inference`
- Type: `risk_mitigation_candidate`
- Rationale: Supplied feedback identifies difficulty understanding upgrade choices during early runs. This makes upgrade clarity a supported risk signal for mitigation exploration.
- Caveat: This candidate identifies a supported risk signal; it is not a designed tutorial solution or product mandate.
- Supporting evidence: [fb-00717ad2b683]

### Candidate: Investigate run variety and repetition tolerance further

- Classification: `analysis/inference`
- Type: `research_followup_candidate`
- Rationale: Supplied feedback describes room familiarity as repetition, while supplied competitor evidence includes route or run variation. This makes run variety and repetition tolerance a supported follow-up research candidate.
- Caveat: This candidate suggests a follow-up question for the bounded input; it is not a broad audience measurement.
- Supporting evidence: [fb-77922043cc5c], [cmp-bf1fe3c8c0bb]

## Evidence audit / citation coverage map

This map is derived from already validated analysis outputs; it adds no new claims beyond showing which evidence IDs each output cites.

| Analysis output | Item | Evidence scope | Resolved evidence IDs |
| --- | --- | --- | --- |
| Competitor matrix row | Dead Cells | competitor evidence | [cmp-bf1fe3c8c0bb] |
| Competitor matrix row | Curse of the Dead Gods | competitor evidence | [cmp-9cb70b26e018] |
| Competitor summary claim | Claim 1: Dead Cells is positioned as a fast action platformer that combines roguelite runs with interconnected exploration. Its supplied differentiators are 2D side-scrolling combat, unlockable weapons, route variation. | competitor evidence | [cmp-bf1fe3c8c0bb] |
| Competitor summary claim | Claim 2: Curse of the Dead Gods is positioned as a skill-focused temple expedition built around greed curses and risk management. Its supplied differentiators are light and darkness mechanic, curse tradeoffs, stamina-based combat. | competitor evidence | [cmp-9cb70b26e018] |
| Player-feedback theme | Combat feel and build variety | player-feedback evidence | [fb-ba08e6b46b18] |
| Player-feedback theme | Narrative as run-to-run motivation | player-feedback evidence | [fb-1adf2ac544e9], [fb-77922043cc5c] |
| Player-feedback theme | Upgrade onboarding clarity | player-feedback evidence | [fb-00717ad2b683] |
| Player-feedback theme | Room repetition | player-feedback evidence | [fb-77922043cc5c] |
| Opportunity finding | Combat feel as a replayability signal | competitor + player-feedback evidence | [fb-ba08e6b46b18], [cmp-bf1fe3c8c0bb], [cmp-9cb70b26e018] |
| Opportunity finding | Narrative progress as a run-motivation signal | player-feedback evidence | [fb-1adf2ac544e9], [fb-77922043cc5c] |
| Risk finding | Upgrade clarity friction | player-feedback evidence | [fb-00717ad2b683] |
| Risk finding | Room repetition fatigue | competitor + player-feedback evidence | [fb-77922043cc5c], [cmp-bf1fe3c8c0bb] |
| Recommendation candidate | Use combat feel and build variety as a product focus candidate | competitor + player-feedback evidence | [fb-ba08e6b46b18], [cmp-bf1fe3c8c0bb], [cmp-9cb70b26e018] |
| Recommendation candidate | Frame narrative progress as a replay motivation candidate | player-feedback evidence | [fb-1adf2ac544e9], [fb-77922043cc5c] |
| Recommendation candidate | Validate upgrade clarity as an onboarding risk mitigation candidate | player-feedback evidence | [fb-00717ad2b683] |
| Recommendation candidate | Investigate run variety and repetition tolerance further | competitor + player-feedback evidence | [fb-77922043cc5c], [cmp-bf1fe3c8c0bb] |
| Executive snapshot | Primary opportunity signal: Combat feel as a replayability signal | competitor + player-feedback evidence | [fb-ba08e6b46b18], [cmp-bf1fe3c8c0bb], [cmp-9cb70b26e018] |
| Executive snapshot | Primary risk signal: Upgrade clarity friction | player-feedback evidence | [fb-00717ad2b683] |
| Executive snapshot | Candidate follow-up signal: Investigate run variety and repetition tolerance further | competitor + player-feedback evidence | [fb-77922043cc5c], [cmp-bf1fe3c8c0bb] |

## Source register

This register is derived from supplied source metadata on normalized evidence records. It is not source credibility scoring, input quality scoring, upload diagnostics, validation scoring, or dataset readiness assessment.

| Source label | Source type | Source URL | Evidence scope | Evidence IDs |
| --- | --- | --- | --- | --- |
| Bundled demo record: Dead Cells | Not supplied | https://dead-cells.com/ | competitor evidence | [cmp-bf1fe3c8c0bb] |
| Bundled demo record: Curse of the Dead Gods | Not supplied | https://www.focus-entmt.com/en/games/curse-of-the-dead-gods | competitor evidence | [cmp-9cb70b26e018] |
| Synthetic demo feedback row 1 | Not supplied | Not supplied | player-feedback evidence | [fb-ba08e6b46b18] |
| Synthetic demo feedback row 2 | Not supplied | Not supplied | player-feedback evidence | [fb-1adf2ac544e9] |
| Synthetic demo feedback row 3 | Not supplied | Not supplied | player-feedback evidence | [fb-00717ad2b683] |
| Synthetic demo feedback row 4 | Not supplied | Not supplied | player-feedback evidence | [fb-77922043cc5c] |

## Evidence register

### Competitor evidence

#### [cmp-bf1fe3c8c0bb] Dead Cells

Source: [Bundled demo record: Dead Cells](https://dead-cells.com/)

> Genre: Roguevania action platformer
>
> Platforms: PC, Nintendo Switch, PlayStation, Xbox, Mobile
>
> Positioning: a fast action platformer that combines roguelite runs with interconnected exploration
>
> Differentiators: 2D side-scrolling combat, unlockable weapons, route variation

#### [cmp-9cb70b26e018] Curse of the Dead Gods

Source: [Bundled demo record: Curse of the Dead Gods](https://www.focus-entmt.com/en/games/curse-of-the-dead-gods)

> Genre: Isometric action roguelike
>
> Platforms: PC, Nintendo Switch, PlayStation, Xbox
>
> Positioning: a skill-focused temple expedition built around greed curses and risk management
>
> Differentiators: light and darkness mechanic, curse tradeoffs, stamina-based combat

### Player-feedback evidence

#### [fb-ba08e6b46b18] Synthetic demo feedback row 1

> The combat feels responsive, and experimenting with different weapons keeps repeat runs interesting.

#### [fb-1adf2ac544e9] Synthetic demo feedback row 2

> Character conversations make failed runs feel like story progress instead of a complete reset.

#### [fb-00717ad2b683] Synthetic demo feedback row 3

> Some upgrade choices were difficult to understand during the first few runs.

#### [fb-77922043cc5c] Synthetic demo feedback row 4

> The repeated rooms became familiar, but the changing dialogue helped maintain momentum.
