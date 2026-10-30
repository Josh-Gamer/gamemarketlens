# GameMarketLens

[English](README.md) · **简体中文（当前）** · [繁體中文](README.zh-TW.md)

以证据为基础的游戏市场研究，提供可核查的来源、多语言报告和已保存的研究历史。

GameMarketLens 将游戏事实、抽样玩家反馈、专业媒体评价和价格信息汇集到一份报告中。
读者可以追溯来源、区分观察与分析，并了解现有证据的缺口。

[打开 GameMarketLens](https://gamemarketlens.com/) ·
[报告使用指南](docs/guides/report-workflow.md) ·
[来源与限制](docs/product/source-support.md)

## 主要功能

- 搜索游戏，并在开始研究前确认具体对象。
- 阅读包含十四个章节的报告，查看来源、覆盖范围和限制。
- 保存研究，从报告库重新打开，无需重复模型工作。
- 阅读同一研究的英文、简体中文和繁体中文版本，下载带精简附录及受保护的已保存证据链接的 PDF。
  添加或重试语言版本是需要明确发起的独立模型操作；切换已保存版本不会调用模型。
- 使用可选的浏览器扩展，提交获准的同一游戏 Steam 页面。
- 获得单独管理员权限后，可检查事件与费用、管理账户额度，以及将通知标为已读；
  已读操作不会改变执行或费用状态。

界面支持 English / 简体中文 / 繁體中文，以及浅色、深色和跟随系统主题。
报告库日期跟随浏览器时区，仍可查看底层保存的精确 UTC 值。
报告证据和 PDF 日期保留明确的 UTC。

## 访问与证据限制

这是面向作者及获准评审者的**受控访问、非商业作品集项目**。
公开注册和面向任意用户的研究尚未开放。身份验证、账户隔离、来源许可、服务容量
和费用控制仍然适用。当前私人访问模式下，报告保留至用户手动删除；
删除不等于安全擦除或完整注销账户。

证据覆盖不完整的报告也可能有参考价值。抽样评论不等于代表性调查，引用数量不代表
真实性评分，价格也不等于销量或收入。已接入某个数据提供方，不代表已获得不受限的
公开或商业用途许可。更广泛的质量、人工、无障碍、恢复及发布验收仍有未完成事项，
详见[责任与验收范围](docs/project/responsibilities.md)。

## 架构与部署

网站使用 React/TypeScript。Python/FastAPI 模块化单体负责身份、来源采集、证据、
报告生成和发布。受保护的部署通过 Auth0 登录，以 PostgreSQL 保存按账户隔离的
报告、权限、记账及恢复记录。数据提供方和模型调用受有界准入控制。
读取已保存内容和导出不会生成新研究。

Render 一并提供构建后的前端与 API。正常 main 分支交付先运行 GitHub Actions，
通过检查的业务改动再由服务自动部署。线上配置由 Dashboard/API 管理；
render.yaml 仅作重建参考，不会自动应用生产配置。
[配置运维指南](docs/project/deployment-documentation-maintenance.md#independent-render-configuration--current)
记录独立配置管理边界与核验依据。
[运行基线](docs/project/runtime-baseline.md)维护已采用的生产事实；
[架构文档](docs/architecture/overview.md)提供代码导航。

## 从这里开始

下列详细文档目前为英文。

| 你想要…… | 阅读入口 |
| --- | --- |
| 使用和理解报告 | [报告使用指南](docs/guides/report-workflow.md)、[来源支持](docs/product/source-support.md)、[示例](docs/guides/samples-and-screenshots.md) |
| 本地开发 | 下方快速开始及[本地开发指南](docs/guides/local-development.md) |
| 查找功能对应的代码和测试 | [架构与功能导航](docs/architecture/overview.md) |
| 维护或继续开发 | [AGENTS](AGENTS.md)、[当前交接](PROJECT_HANDOFF.md)、[文档索引](docs/README.md) |
| 运维或恢复保留数据 | [运维](docs/operations/README.md)、[数据保管](docs/project/custody.md)、[本地数据维护](docs/guides/legacy/README.md) |
| 查看某次决策或发布 | [历史记录](docs/history/milestone_history.md)；既有 [v0.9 发布](https://github.com/Josh-Gamer/gamemarketlens/releases/tag/v0.9-provider-neutral-game-research)仍保留其原有证据范围 |

## 本地快速开始

支持 Python 3.12 或 3.13。backend、frontend 和 WebExtension 是并列工作区；
请在指定的工作目录中运行命令。

人工准备全新检出时，从仓库根目录运行：

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Codex 工作树改用自动 Environment Setup。代理须遵循 [AGENTS](AGENTS.md)，
不得自行修复依赖。

本地应用开发时，从 `backend/` 运行：

```powershell
.venv\Scripts\python.exe -m uvicorn game_market_intel.api.app:app --reload
```

应用工厂不会自动加载 `.env`。人工开发若有意使用未跟踪的本地文件，须在
`backend/` 显式添加 `--env-file .env`。切勿提交或展示该文件。

另开终端，从仓库根目录运行：

```powershell
cd frontend
npm ci
npm run dev
```

Vite 使用 `127.0.0.1:5173`，后端默认使用 `127.0.0.1:8000`。

开发、离线验证与历史本地数据维护，请参阅[开发文档（英文）](docs/guides/local-development.md)。
