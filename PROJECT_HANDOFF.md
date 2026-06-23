# Game Market Intelligence Agent - Project Handoff

## Purpose of this file

This file is a compact handoff document for continuing the Game Market Intelligence Agent project in future ChatGPT or Codex conversations.

It summarizes the project goal, current status, technical decisions, GitHub state, development workflow, interview positioning, and next steps.

This file is intended for:

* ChatGPT Project Sources
* Personal project context
* Future Codex / Cursor / AI-assisted development sessions

It does not need to be pushed to GitHub unless explicitly desired.

---

## Project goal

Build a portfolio-grade AI Agent project for game market intelligence.

The product helps game product, publishing, marketing, market research, and strategy teams turn bounded game-market inputs into an evidence-backed brief.

The project is designed to demonstrate:

* AI product thinking
* game market and publishing understanding
* structured data ingestion
* evidence-backed report generation
* deterministic and testable AI workflow design
* practical AI-assisted software delivery
* clean Git / GitHub workflow
* interview-ready project storytelling

This is not meant to be a generic chatbot demo. The goal is to productize a realistic game market analysis workflow.

---

## Target roles

This project can support applications for:

* AI Product Manager
* AI Application Product Manager
* Game Product Manager
* Game Publishing / Marketing
* Game Operations
* Market Research Analyst
* Strategy Analyst
* Business Analyst
* Data Analyst
* PMO / Project Management roles

The strongest positioning is:

**AI product + game market intelligence + evidence-backed business analysis.**

---

## Current project status

Phase 1 MVP, Phase 2A, and Phase 2B have been completed, tested, merged into
`main`, and pushed to GitHub. Phase 1 and Phase 2A are tagged releases.

Current GitHub status:

* Phase 1 MVP tag: `v0.1-mvp`
* Phase 2A tag: `v0.2-feedback-json`
* Latest completed phase: **Phase 2B**
* Primary branch: `main`

---

## Completed Phase 1 features

Phase 1 delivered the first runnable vertical slice:

* Bundled sample data for a Hades market analysis demo
* Competitor CSV ingestion
* Player feedback TXT ingestion
* Stable evidence ID generation
* Mock LLM provider
* Cited Markdown report generation
* Streamlit UI
* Markdown report export
* Unit tests
* Integration tests
* Streamlit smoke test
* Demo screenshot added
* Sample Markdown report added
* README updated for portfolio display
* Code pushed to GitHub

Phase 1 workflow:

```text
Bundled sample data
→ Competitor CSV ingestion
→ Player feedback TXT ingestion
→ Normalization
→ Stable evidence ID generation
→ Mock LLM provider
→ Cited Markdown report generation
→ Streamlit rendering
→ Markdown export
```

---

## Completed Phase 2A features

Phase 2A upgraded the project while keeping it fully offline and deterministic.

Completed Phase 2A features:

* Deterministic player feedback theme analysis
* Rule-based theme extraction from bundled sample feedback
* Explicit theme and sentiment labels marked as analysis / inference
* Valid `fb-*` evidence citations for player feedback themes
* Markdown export retained
* Schema-versioned JSON export added
* Streamlit UI updated to show player feedback themes
* Streamlit UI updated to provide both Markdown and JSON download options
* JSON export includes normalized inputs, competitor summary, player feedback themes, provider metadata, generation timestamp, and rendered Markdown
* JSON export does not include API keys, `.env` values, secrets, or tokens
* README updated to Phase 2A scope
* `docs/sample_report.md` updated to show Phase 2A output
* Additional unit and integration tests added
* Full local checks passed before merge
* Code pushed to GitHub
* Tag `v0.2-feedback-json` pushed to GitHub

Phase 2A workflow:

```text
Bundled sample data
→ Competitor CSV ingestion
→ Player feedback TXT ingestion
→ Normalization
→ Stable evidence ID generation
→ Mock competitor summary
→ Deterministic player feedback theme analysis
→ Cited Markdown report generation
→ Schema-versioned JSON export
→ Streamlit rendering
→ Markdown + JSON download
```

---

## Completed Phase 2B implementation

Phase 2B added an optional real OpenAI competitor-summary provider while keeping
the existing deterministic mock provider as the credential-free default.

* Typed provider configuration from environment variables or local `.env`
* Provider factory with no silent fallback from OpenAI to mock
* OpenAI Responses API adapter with structured Pydantic output
* Versioned prompt that treats imported content as untrusted data
* Fake-client OpenAI tests with no live API calls
* JSON export schema version advanced to `2b.1`
* Provider metadata limited to provider, model, prompt contract, and mode
* Minimal Streamlit provider status and actionable configuration errors
* Ruff, mypy, pytest, and default Streamlit startup checks passed

---

## GitHub repository

Repository:

https://github.com/Josh-Gamer/game-market-intelligence-agent

Primary branch:

`main`

Current tags:

* `v0.1-mvp`
* `v0.2-feedback-json`

The repository currently contains:

* `README.md`
* `AGENTS.md`
* `pyproject.toml`
* `data/sample/`
* `src/game_market_intel/`
* `tests/`
* `docs/`
* `docs/assets/streamlit-demo.png`
* `docs/sample_report.md`

---

## Local-only notes

The project is developed locally on Windows.

Current local path on the main Windows machine:

`D:\Transfer\文档\Game Market Intelligence Agent`

This path is for personal reference only. ChatGPT web cannot access this path directly.

When continuing work in a new ChatGPT conversation, use the GitHub repository, uploaded project files, ChatGPT Project Sources, or pasted terminal output as the source of truth.

Do not store or share:

* API keys
* GitHub tokens
* `.env` contents
* passwords
* private credentials
* private course repository secrets

---

## Current tech stack

* Python
* Streamlit
* Pydantic
* Mock LLM provider (default)
* Optional OpenAI provider
* Pydantic Settings
* Official OpenAI Python SDK
* Deterministic rule-based player feedback analysis
* Markdown report generation
* JSON export
* pytest
* ruff
* mypy
* Git
* GitHub
* Codex Desktop App with worktree-based workflow

The project currently does not use:

* LangGraph
* LangChain
* LlamaIndex
* vector database
* FastAPI
* Docker
* live scraping
* production deployment
* CLI
* scheduled jobs
* multi-user authentication

---

## Local run commands

From the project root:

```powershell
cd "D:\Transfer\文档\Game Market Intelligence Agent"
```

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

If dependencies need to be installed:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run the Streamlit app:

```powershell
python -m streamlit run src/game_market_intel/ui/streamlit_app.py
```

Using `python -m streamlit` is preferred on Windows because it avoids accidentally launching Anaconda or another global Streamlit installation.

In the Streamlit UI, use:

`Run sample analysis`

The app should show:

* cited competitor summary
* deterministic player feedback themes
* normalized evidence
* Markdown download button
* JSON download button
* offline mock provider metadata

---

## Quality check commands

Run these before merging implementation changes:

```powershell
python -m ruff format --check .
python -m ruff check .
python -m mypy src
python -m pytest
```

Phase 1 verification passed:

* `ruff format --check .` passed
* `ruff check .` passed
* `mypy` passed
* `pytest` passed
* Streamlit app launched successfully

Phase 2A verification passed:

* `ruff format --check .` passed
* `ruff check .` passed
* `mypy src` passed
* `pytest` passed
* Streamlit app launched successfully
* Markdown export manually checked
* JSON export manually checked
* Player feedback themes manually checked
* `v0.2-feedback-json` tag pushed

Phase 2B verification passed:

* `ruff format --check .` passed
* `ruff check .` passed
* `mypy src` passed
* `pytest` passed: 20 tests
* Default Streamlit server startup returned HTTP 200

---

## Important design decisions

1. Mock mode remains the default.
2. The app must run without `.env`, API keys, or external network calls.
3. Phase 2A uses deterministic rule-based player feedback theme analysis.
4. Player feedback themes and sentiment are labeled as analysis / inference, not observed facts.
5. Each player feedback theme must cite valid `fb-*` evidence IDs.
6. Markdown and JSON exports are both supported.
7. JSON export is schema-versioned and built from an explicit validated contract.
8. JSON export must not include API keys, `.env` values, secrets, or tokens.
9. Imported text is treated as untrusted data, not instructions.
10. Evidence IDs are stable and used to support cited report generation.
11. Tests must not call live APIs.
12. The project should remain small, runnable, explainable, and business-oriented.
13. Do not add LangGraph, FastAPI, Docker, vector databases, live scraping, or production deployment unless explicitly approved.
14. Phase 2B keeps OpenAI manually enabled, uses fake clients in tests, and never exports provider credentials.


---

## Current mental model

The project is currently a portfolio-grade MVP with Phase 2B completed.

It is not a production product.

It is also not a generic chatbot.

It is best understood as a small, traceable game-market intelligence workflow:

```text
Bounded inputs
→ Normalization
→ Evidence IDs
→ Provider-selected competitor summary (mock default; OpenAI optional)
→ Rule-based player feedback themes
→ Cited Markdown report
→ Schema-versioned JSON export
→ Streamlit demo
```

The project’s value is in being:

* clear
* traceable
* evidence-backed
* offline-runnable
* easy to test
* easy to explain in interviews
* relevant to AI product / game market analysis roles

---

## Codex development workflow

Codex is used as an AI coding assistant, not as an unsupervised black box.

Recommended workflow:

1. Keep `AGENTS.md` updated.

2. Use Codex Desktop App with `New worktree`.

3. Ask Codex to read `AGENTS.md` first.

4. Ask Codex to list files it will create or modify before editing.

5. Implement only one vertical slice at a time.

6. Review the diff.

7. Run local checks:

   * `python -m ruff format --check .`
   * `python -m ruff check .`
   * `python -m mypy src`
   * `python -m pytest`
   * Streamlit manual test

8. Commit the Codex worktree branch.

9. Merge into `main`.

10. Push to GitHub.

11. Optionally tag stable milestones.

The user controls:

* product direction
* MVP scope
* acceptance criteria
* architecture constraints
* code review
* testing
* Git workflow
* final delivery decisions

Codex accelerates implementation but does not define the project independently.

---

## How to start a future ChatGPT conversation

Use this prompt in a new ChatGPT conversation inside the project:

```text
请先阅读项目 Sources 中的 PROJECT_HANDOFF.md、AGENTS.md、README.md、sample_report.md 和 streamlit-demo.png。

我们继续 Game Market Intelligence Agent 项目。当前项目不是从零开始：

- Phase 1 MVP 已完成并 push 到 GitHub。
- Phase 2A 已完成并 push 到 GitHub。
- Phase 2B 已完成并 push 到 GitHub。
- 当前 tag 包括 v0.1-mvp 和 v0.2-feedback-json。
- 项目当前支持默认 offline mock mode，以及显式配置后可用的 optional OpenAI provider。
- Phase 2B 已加入 typed provider settings、provider factory、schema version 2b.1 和 fake-client tests。
- 默认运行不需要 .env、API key 或外部网络调用。
- 当前没有已批准的下一实现切片；如果讨论下一步，请只做规划，并等待单独审批后再实现。

请基于项目 Sources 和我后续粘贴的 terminal / Codex 输出回答，不要假设我要从零开始。

回答要求：
- 用中文回答。
- 命令、代码、文件名、commit message 保持英文。
- 不要建议我一上来加 LangGraph、FastAPI、Docker、vector database、live scraping 或复杂生产部署。
- 每次开发建议都要保持 vertical slice、小步实现、可测试、可解释。
- 如果涉及 Codex，请继续使用 worktree → review → ruff/mypy/pytest/Streamlit 验收 → commit → merge main → push 的流程。
```

---

## How to start a future Codex task

Use this prompt in Codex Desktop App:

```text
Read AGENTS.md first.

We have completed and pushed:
- Phase 1 MVP
- Phase 2A feedback themes and JSON export
- Phase 2B typed provider configuration, provider factory, optional OpenAI provider, schema version `2b.1`, and fake-client tests

Do not implement immediately.

First propose the next vertical slice with:
1. files to modify
2. files to create
3. design approach
4. risks
5. verification commands

Keep the project runnable after every slice.
Keep mock mode as the default.
No additional implementation slice is currently approved. Propose planning only and wait for explicit approval before implementation.
Do not add recommendations, localization, CLI, LangGraph, LangChain, LlamaIndex, vector databases, FastAPI, Docker, live scraping, production deployment, background jobs, or multi-user auth unless explicitly approved.
Respond in Simplified Chinese.
```

---

## Phase 2B implementation status

Phase 2B is complete. The mock provider remains the default, and the OpenAI
provider requires explicit local configuration.

Verified scope:

* `.env.example` and typed settings
* provider factory and OpenAI adapter
* structured output and evidence validation
* schema-versioned `2b.1` JSON export
* fake-client tests with no network calls

---

## Next development gate

No additional implementation slice is approved. Any work after Phase 2B needs
separate scope review and explicit approval.

---

## Interview positioning

This project should be described as an AI-assisted development project.

Do not claim that every line of code was manually written.

Recommended wording:

> I built a Game Market Intelligence Agent MVP to explore how AI can support game publishing and market research workflows. The project uses Python and Streamlit, loads bundled Hades-related sample data, ingests competitor records and player feedback, normalizes them into stable evidence IDs, and generates a cited Markdown and JSON market brief. It runs in offline mock mode by default and also supports an optional configured OpenAI provider.
>
> Phase 1 validated the core vertical slice: sample data to evidence IDs to mock analysis to Streamlit report to Markdown export. Phase 2A added deterministic player feedback theme analysis and schema-versioned JSON export while keeping the app fully offline and testable.
>
> Phase 2B added typed provider settings, a provider factory, an optional OpenAI provider, schema version `2b.1`, and fake-client tests that keep automated quality checks offline.
>
> I used Codex as an AI coding assistant, but I controlled the project scope, architecture rules, acceptance criteria, code review, local testing, Git worktree workflow, and final GitHub delivery.

---

## 60-second interview pitch

I built a Game Market Intelligence Agent MVP to explore how AI can support game publishing and market research workflows.

The project uses Python and Streamlit. It loads bundled Hades-related sample data, ingests competitor records and player feedback, normalizes them into stable evidence IDs, and generates a cited market brief. Offline mock mode remains the default, with an optional configured OpenAI provider for competitor summaries.

In Phase 1, I validated a clean vertical slice: sample data to evidence IDs to mock analysis to Streamlit report to Markdown export. In Phase 2A, I added deterministic player feedback theme analysis and schema-versioned JSON export, while keeping the app fully offline, testable, and runnable without API credentials.

In Phase 2B, I added typed provider settings, a provider factory, an optional OpenAI provider, schema version `2b.1`, and fake-client tests. The default run still needs no `.env`, API key, or network call.

I intentionally kept scraping, vector databases, LangGraph, FastAPI, Docker, and production infrastructure outside the approved scope because the goal was to validate the business workflow without unnecessary complexity.

I used Codex as an AI coding assistant, but I led the product positioning, MVP scope, architecture constraints, review process, local quality checks, Git worktree workflow, and final GitHub delivery.

For me, the project demonstrates both AI product thinking and practical AI-assisted software delivery.

---

## Common interview questions and answers

### Q1. Is this just a chatbot?

No. The project is not a general chatbot. It has structured inputs, deterministic normalization, stable evidence IDs, a provider boundary with default mock and optional OpenAI modes, player feedback theme analysis, report rendering, JSON export, and automated tests. The goal is to turn bounded game-market inputs into a traceable business brief.

### Q2. Why use a mock provider?

The mock provider keeps the default workflow deterministic, credential-free, and offline so the data flow, evidence mapping, UI, and export contracts remain reproducible. Phase 2B added an optional configured OpenAI provider behind the same interface, while fake-client tests keep automated checks offline.

### Q3. Why use deterministic player feedback analysis in Phase 2A?

Because Phase 2A was focused on traceability and reproducibility. The rule-based analysis is limited but predictable, easy to test, and helps demonstrate how player feedback can be linked back to evidence IDs before adding model-based interpretation.

### Q4. Why not use LangGraph?

The current workflow is short and explicit. A plain Python service is easier to test, explain, and maintain, so LangGraph is outside the approved scope. Any architecture expansion would require separate scoping and approval.

### Q5. What was your personal contribution if Codex helped implement it?

I led the product direction, MVP scope, project rules, architecture constraints, task breakdown, review process, local testing, Git workflow, and final delivery. Codex accelerated implementation, but it did not decide what to build, what to exclude, or whether the output was acceptable.

### Q6. What would you build next?

Phase 2B is complete. No additional implementation slice is currently approved. I would first scope and review a bounded next slice, keep the default offline mock mode and offline automated tests, and wait for explicit approval before implementation.

---

## Resume bullet draft

Designed and delivered a Game Market Intelligence Agent MVP using Python, Streamlit, typed provider settings, and a provider factory with default offline mock and optional OpenAI modes; implemented stable evidence IDs, deterministic player themes, cited Markdown reporting, schema-versioned `2b.1` JSON export, fake-client provider tests, and local quality validation with ruff, mypy, and pytest.

Alternative AI-assisted wording:

Led the design and AI-assisted implementation of a Game Market Intelligence Agent MVP, defining product scope, architecture constraints, evidence-backed report workflow, and Codex worktree review process; delivered a Streamlit demo with typed provider settings, a default mock and optional OpenAI provider factory, stable evidence IDs, deterministic feedback themes, Markdown export, schema-versioned `2b.1` JSON export, and offline fake-client testing.

---

## Recommended project Sources for ChatGPT

Place these files in ChatGPT Project Sources:

1. `PROJECT_HANDOFF.md`
2. `AGENTS.md`
3. `README.md`
4. `docs/sample_report.md`
5. `docs/assets/streamlit-demo.png`

The most important file is `PROJECT_HANDOFF.md`.

It tells future ChatGPT conversations that the project is already in Phase 2B completed state and should not be treated as a new project from scratch.

---

## Notes on what not to include in Sources

Do not include:

* API keys
* GitHub tokens
* `.env`
* private credentials
* passwords
* private course repository secrets
* sensitive personal information

The goal is to provide project context, not expose secrets.

---

## What to update after future phases

After each major phase, update this file with:

* new completed features
* new Git tags
* updated run commands
* updated quality checks
* current architecture
* current approval gate and separately scoped planning options
* updated interview pitch
* updated resume bullet points

Keep this file concise enough for future ChatGPT conversations to quickly understand the project state.
