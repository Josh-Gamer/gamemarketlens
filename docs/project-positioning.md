# Interview Positioning

## One-line description

An evidence-backed game-market analysis MVP that demonstrates how bounded
inputs, typed AI boundaries, deterministic analysis, recommendation candidates,
and inspectable citations can support a practical research workflow.

## What this project demonstrates

- Product judgment: the scope targets a concrete game publishing and market
  analysis job instead of a general chatbot.
- Workflow design: users can compare the reproducible Hades demo with a bounded
  custom-upload path that includes optional project context while reusing the
  same validation, competitor matrix, recommendation-candidate, and evidence
  contracts.
- AI application design: a mock-default provider boundary supports an optional
  OpenAI competitor summary without making credentials or network access a
  requirement.
- Trust and traceability: stable evidence IDs, citation validation, explicit
  `analysis/inference` labels, deterministic recommendation candidates, a
  citation coverage map, and schema-versioned exports make claims inspectable.
- Delivery discipline: the project was built as small vertical slices with
  offline tests, typed contracts, code review, and explicit exclusions.

## Key trade-off to explain

The workflow deliberately uses plain Python orchestration and deterministic
analysis rules. This keeps the current system easy to test and explain while
validating the business workflow first. Frameworks, scraping, persistence, and
production infrastructure would add complexity without improving the portfolio
question this phase is meant to answer. Recommendation candidates stay bounded:
they are evidence-backed analysis/inference outputs, not GTM strategy,
localization advice, market sizing, or guaranteed business recommendations.

## 60-second pitch

I built a Game Market Intelligence Agent MVP to explore how AI can support game
publishing and market research without turning the workflow into a generic
chatbot. The Streamlit demo accepts either bounded Hades sample data or a custom
title, optional project context, competitor CSV, and player-feedback TXT. Both
paths normalize records into stable evidence IDs and produce a cited Markdown
and JSON brief. Mock mode is deterministic and offline by default; an optional
OpenAI provider handles only the competitor-summary step behind the same typed
interface. A deterministic competitor comparison matrix is derived from
normalized records, and an evidence audit maps matrix rows and analysis outputs
back to resolved citations. Player-feedback themes, opportunity/risk signals,
and recommendation candidates remain deterministic, cited, and clearly labeled
as analysis/inference rather than observed facts, GTM strategy, localization
advice, or market sizing. I used Codex to accelerate implementation, while I
controlled product scope, architecture constraints, acceptance criteria, review,
testing, and delivery.

## Chinese interview pitch

这是一个面向游戏发行和市场分析场景的 AI 产品 MVP。它不是通用聊天机器人，也不做实时爬取；用户提供有限的竞品和玩家反馈输入后，系统会把资料标准化成可追踪的 `cmp-*` 和 `fb-*` evidence IDs，并生成带引用的 Markdown 和 JSON brief。我的重点不是堆 AI 框架，而是验证一个可信的研究工作流：mock 模式默认离线可运行，OpenAI 只作为可选的 competitor-summary provider，玩家反馈主题、机会/风险信号和 Phase 2J 的 recommendation candidates 都保持确定性，并明确标注为 `analysis/inference`。这些 candidates 是基于已验证证据的候选分析输出，不是 GTM strategy、localization advice、market sizing 或保证性的商业建议。这个项目体现的是 AI 产品判断、游戏市场理解、证据链设计、类型边界、离线测试和分阶段交付能力。Codex 帮助我加速实现，但产品方向、范围控制、架构约束、验收标准、代码审查、测试和交付决策都由我负责。

## Interview FAQ

### Why not LangChain, LangGraph, or LlamaIndex?

The current workflow is a short, explicit pipeline: ingest bounded inputs,
normalize evidence, call one optional provider boundary, validate citations,
derive deterministic analysis outputs, render/export the result. A broad agent
or RAG framework would add conceptual and operational weight that the current
evidence-backed workflow does not need.

### Why not live scraping?

The project is designed around traceable, user-supplied inputs. Avoiding live
scraping keeps the demo reproducible, offline-testable, and honest about the
small dataset. It also avoids implying representative market coverage from a
bounded sample.

### Why mock-default?

Mock-default execution lets any reviewer run the demo without credentials,
network access, or cost. It also makes tests deterministic. The optional OpenAI
path proves the provider boundary exists without making the whole product depend
on a live API.

### Are recommendation candidates the same as strategy recommendations?

No. Phase 2J recommendation candidates are bounded `analysis/inference` outputs
that cite supplied `cmp-*` or `fb-*` evidence IDs. They identify supported
signals for further evaluation. They are not GTM strategy, localization advice,
market sizing, launch guidance, revenue forecasting, or representative market
claims.

### How should AI-assisted development ownership be explained?

Describe the project as AI-assisted development. Codex accelerated coding and
iteration, but the product framing, scope boundaries, architecture constraints,
acceptance criteria, review decisions, testing, and release workflow were owned
by the developer.

### How is this different from a generic chatbot?

The app does not hold an open-ended conversation. It runs a bounded analysis
workflow with structured inputs, typed data contracts, citation validation,
explicit analysis/inference labels, and exportable Markdown/JSON outputs.

## Accurate ownership statement

Describe the work as **AI-assisted development**, not as manually authored line
by line. The portfolio value is the product framing, bounded architecture,
evidence contract, verification discipline, and ability to explain the design
trade-offs.