# Hades market intelligence brief

> Generated fully offline; no live research or external API call was performed.

## How to read this sample

This is the canonical offline mock report for the bundled Hades demo. The
bracketed `cmp-*` and `fb-*` citations resolve to the evidence register at the
end of the report, so each claim can be inspected against the supplied
competitor or feedback record. The Phase 2G competitor matrix is derived from
those same normalized competitor records. Phase 2E opportunities and risks are
bounded analysis signals from the supplied evidence; they are not
recommendations, GTM strategy, localization advice, or market sizing.

## Analysis trace

- Generated: 2026-06-26T15:23:48.871960+00:00
- Provider: `mock`
- Model: `deterministic-mock-v1`
- Prompt contract: `mock-competitor-summary-v1`
- Feedback analyzer: `deterministic-keyword-rules-v1`
- Opportunity/risk analyzer: `deterministic-opportunity-risk-rules-v1`

## Scope and limitations

- Competitor records: 2
- Player-feedback records analyzed: 4
- Player-feedback themes generated: 4
- Opportunity/risk findings generated: 4
- Theme, sentiment, opportunity, and risk labels are deterministic analysis/inference from supplied text, not observed facts or representative measurements.
- Bundled inputs are illustrative and are not statistically representative.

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