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

Phase 1 MVP and Phase 2A have both been completed, tested, merged into `main`, pushed to GitHub, and tagged.

Current GitHub status:

* Phase 1 MVP tag: `v0.1-mvp`
* Phase 2A tag: `v0.2-feedback-json`
* Latest completed phase: **Phase 2A**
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
* Mock LLM provider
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
* real LLM API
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

---

## Current mental model

The project is currently a portfolio-grade MVP with Phase 2A completed.

It is not a production product.

It is also not a generic chatbot.

It is best understood as a small, traceable game-market intelligence workflow:

```text
Bounded inputs
→ Normalization
→ Evidence IDs
→ Mock competitor summary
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
- 当前 tag 包括 v0.1-mvp 和 v0.2-feedback-json。
- Phase 2A 已支持 offline mock mode、deterministic player feedback theme analysis、Markdown + JSON 双导出、Streamlit UI 展示和离线测试。
- 默认不需要 .env、API key 或外部网络调用。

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

Do not implement immediately.

First propose the next vertical slice with:
1. files to modify
2. files to create
3. design approach
4. risks
5. verification commands

Keep the project runnable after every slice.
Keep mock mode as the default.
Do not add LangGraph, vector databases, FastAPI, Docker, live scraping, production deployment, or multi-user auth unless explicitly approved.
Respond in Simplified Chinese.
```

---

## Recommended Phase 2B direction

Phase 2B should focus on adding a configurable real LLM provider while keeping mock mode as the default.

Recommended Phase 2B goal:

**Configurable OpenAI Provider behind the existing provider interface**

Suggested scope:

* Add `.env.example`
* Add typed config loading
* Add provider factory
* Add OpenAI provider adapter
* Keep mock provider as default
* Do not require API credentials for normal demo use
* Ensure all automated tests remain offline
* Add fake-client tests for OpenAI provider behavior
* Make real API smoke test manual and optional
* Ensure API key is never written to logs, reports, JSON, or screenshots

Phase 2B should not add:

* LangGraph
* LangChain
* LlamaIndex
* vector database
* FastAPI
* Docker
* live scraping
* production deployment
* CLI
* recommendations
* localization

---

## Recommended Phase 2B Codex prompt

```text
Read AGENTS.md first.

We have completed and pushed Phase 1 MVP and Phase 2A.

Now plan Phase 2B only. Do not implement yet.

Phase 2B goal:
Add a configurable real OpenAI provider behind the existing provider interface while keeping mock provider as the default offline mode.

Requirements:
1. Mock mode must remain the default.
2. The app must run without `.env` and without API credentials.
3. Real API calls must be optional and manually enabled.
4. API key must be read only from environment variables or `.env`.
5. API key must never appear in logs, reports, JSON exports, screenshots, or tests.
6. Automated tests must remain offline and use fake clients or mocks.
7. Do not add LangGraph, LangChain, LlamaIndex, vector database, FastAPI, Docker, live scraping, CLI, recommendations, localization, or production deployment.

Before editing files, list:
- files to modify
- files to create
- design approach
- risks
- verification commands

Respond in Simplified Chinese.
```

---

## Interview positioning

This project should be described as an AI-assisted development project.

Do not claim that every line of code was manually written.

Recommended wording:

> I built a Game Market Intelligence Agent MVP to explore how AI can support game publishing and market research workflows. The project uses Python and Streamlit, loads bundled Hades-related sample data, ingests competitor records and player feedback, normalizes them into stable evidence IDs, and generates a cited Markdown and JSON market brief through an offline mock workflow.
>
> Phase 1 validated the core vertical slice: sample data to evidence IDs to mock analysis to Streamlit report to Markdown export. Phase 2A added deterministic player feedback theme analysis and schema-versioned JSON export while keeping the app fully offline and testable.
>
> I used Codex as an AI coding assistant, but I controlled the project scope, architecture rules, acceptance criteria, code review, local testing, Git worktree workflow, and final GitHub delivery.

---

## 60-second interview pitch

I built a Game Market Intelligence Agent MVP to explore how AI can support game publishing and market research workflows.

The project uses Python and Streamlit. It loads bundled Hades-related sample data, ingests competitor records and player feedback, normalizes them into stable evidence IDs, and generates a cited market brief through an offline mock workflow.

In Phase 1, I validated a clean vertical slice: sample data to evidence IDs to mock analysis to Streamlit report to Markdown export. In Phase 2A, I added deterministic player feedback theme analysis and schema-versioned JSON export, while keeping the app fully offline, testable, and runnable without API credentials.

I intentionally avoided scraping, vector databases, LangGraph, FastAPI, Docker, and external API dependencies at this stage because the goal was to validate the business workflow before adding infrastructure complexity.

I used Codex as an AI coding assistant, but I led the product positioning, MVP scope, architecture constraints, review process, local quality checks, Git worktree workflow, and final GitHub delivery.

For me, the project demonstrates both AI product thinking and practical AI-assisted software delivery.

---

## Common interview questions and answers

### Q1. Is this just a chatbot?

No. The project is not a general chatbot. It has structured inputs, deterministic normalization, stable evidence IDs, a mock provider boundary, player feedback theme analysis, report rendering, JSON export, and automated tests. The goal is to turn bounded game-market inputs into a traceable business brief.

### Q2. Why use a mock provider?

The initial goal was to validate the data flow, evidence mapping, report structure, UI, and export contracts without depending on API keys or unstable model outputs. A real LLM provider can be added behind the same provider interface later.

### Q3. Why use deterministic player feedback analysis in Phase 2A?

Because Phase 2A was focused on traceability and reproducibility. The rule-based analysis is limited but predictable, easy to test, and helps demonstrate how player feedback can be linked back to evidence IDs before adding model-based interpretation.

### Q4. Why not use LangGraph?

The current workflow is still short and deterministic. A plain Python service is easier to test, explain, and maintain at this stage. LangGraph may become useful later if the workflow requires multi-agent state management, handoffs, or human-in-the-loop review.

### Q5. What was your personal contribution if Codex helped implement it?

I led the product direction, MVP scope, project rules, architecture constraints, task breakdown, review process, local testing, Git workflow, and final delivery. Codex accelerated implementation, but it did not decide what to build, what to exclude, or whether the output was acceptable.

### Q6. What would you build next?

The next step is Phase 2B: adding a configurable real OpenAI provider behind the existing provider interface while keeping mock mode as the default fallback. I would keep automated tests offline and make real API testing optional and manual.

---

## Resume bullet draft

Designed and delivered a Game Market Intelligence Agent MVP using Python, Streamlit, and a modular provider-oriented architecture, enabling sample competitor ingestion, player feedback normalization, stable evidence ID generation, deterministic player theme analysis, cited Markdown reporting, schema-versioned JSON export, and local quality validation with ruff, mypy, and pytest.

Alternative AI-assisted wording:

Led the design and AI-assisted implementation of a Game Market Intelligence Agent MVP, defining product scope, architecture constraints, evidence-backed report workflow, Codex worktree review process, and local verification pipeline; delivered a Streamlit demo with sample data ingestion, stable evidence IDs, deterministic feedback themes, mock provider output, Markdown export, and JSON export.

---

## Recommended project Sources for ChatGPT

Place these files in ChatGPT Project Sources:

1. `PROJECT_HANDOFF.md`
2. `AGENTS.md`
3. `README.md`
4. `docs/sample_report.md`
5. `docs/assets/streamlit-demo.png`

The most important file is `PROJECT_HANDOFF.md`.

It tells future ChatGPT conversations that the project is already in Phase 2A completed state and should not be treated as a new project from scratch.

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
* next recommended phase
* updated interview pitch
* updated resume bullet points

Keep this file concise enough for future ChatGPT conversations to quickly understand the project state.
