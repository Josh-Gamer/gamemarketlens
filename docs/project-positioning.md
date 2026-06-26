# Interview Positioning

## One-line description

An evidence-backed game-market analysis MVP that demonstrates how bounded
inputs, typed AI boundaries, deterministic analysis, and inspectable citations
can support a practical research workflow.

## What this project demonstrates

- Product judgment: the scope targets a concrete game publishing and market
  analysis job instead of a general chatbot.
- Workflow design: users can compare the reproducible Hades demo with a bounded
  custom-upload path that reuses the same validation and evidence contracts.
- AI application design: a mock-default provider boundary supports an optional
  OpenAI competitor summary without making credentials or network access a
  requirement.
- Trust and traceability: stable evidence IDs, citation validation, explicit
  `analysis/inference` labels, and schema-versioned exports make claims
  inspectable.
- Delivery discipline: the project was built as small vertical slices with
  offline tests, typed contracts, code review, and explicit exclusions.

## Key trade-off to explain

The workflow deliberately uses plain Python orchestration and deterministic
feedback rules. This keeps the current system easy to test and explain while
validating the business workflow first. Frameworks, scraping, persistence, and
production infrastructure would add complexity without improving the portfolio
question this phase is meant to answer.

## 60-second pitch

I built a Game Market Intelligence Agent MVP to explore how AI can support game
publishing and market research. The Streamlit demo accepts either bounded
Hades sample data or a custom title, competitor CSV, and player-feedback TXT.
Both paths normalize records into stable evidence IDs and produce a cited
Markdown and JSON brief. Mock mode is deterministic
and offline by default; an optional OpenAI provider handles only the
competitor-summary step behind the same typed interface. Player-feedback themes
remain deterministic and are clearly labeled as analysis/inference. I used
Codex to accelerate implementation, while I controlled product scope,
architecture constraints, acceptance criteria, review, testing, and delivery.

## Accurate ownership statement

Describe the work as **AI-assisted development**, not as manually authored line
by line. The portfolio value is the product framing, bounded architecture,
evidence contract, verification discipline, and ability to explain the design
trade-offs.
